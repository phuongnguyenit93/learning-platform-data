# Key ID Format: Formatting Key Identifiers in HTTP Request Authentication with HMAC

## 1. What Is Key ID and Why Does It Need a Clear Format?

In an HTTP request authentication system using **HMAC**, each client or integrated application is issued a **shared secret**. The client computes a signature over **canonical request bytes** using that secret; the server must locate the **exact right secret** to recompute the MAC and verify it. When a system has thousands of clients, multiple tenants, or ongoing key rotation, the server cannot guess which secret to use.

A **Key identifier (Key ID, commonly written `kid`)** is an **identifier used to select a credential** in the server-side key store. The client sends the Key ID along with the signed request, and the server uses it to look up the corresponding secret and policy. Key ID is **not a secret** and **not proof of authentication**.

The lesson **Key ID format** belongs to the **Key identifier** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Module scope: designing HTTP request authentication with **HMAC using a shared secret**, constructing canonical requests from method, URI, signed headers, or body per signing contract; verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**. Therefore, designing a Key ID format must account for **syntax, HTTP transport, impact on canonical HMAC, exact lookup, key lifecycle, and verifier security**.

Example request:

```http
POST /v1/orders?draft=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-keyid-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64-lowercase-hex-chars-of-HMAC>

{"orderId":"O-42","amount":90000}
```

The `A` characters in the Key ID and nonce above are **merely dummy values to illustrate syntax, not sufficiently random values for deployment**. In practice, Key IDs and nonces must be generated according to the dedicated rules in later sections.

The server performs:

```text
HTTP X-Key-Id
    |
    v
strict parse + validate format
    |
    v
lookup exact credential in server-side store
    |
    +--> secret bytes + allowed signature versions
    +--> principal / tenant / audience / route scope
    +--> active / not-before / expires / revoked status
    |
    v
HmacSHA256(secret, canonicalRequestBytes)
    |
    v
constant-time compare + timestamp + nonce + authorization
```

### What Key ID **Is** and **Is Not**

| Concept | Is it a Key ID? | Meaning |
| --- | --- | --- |
| Key ID | **Yes** | Identifier used to look up a credential/secret by exact match. |
| Shared secret | **No** | Secret key bytes passed to `Mac.init(key)` and HMAC; never sent in the request. |
| HMAC signature | **No** | MAC computed from secret and canonical request; changes when signed fields change. |
| Principal ID / tenant ID | **Not necessarily** | Identity/scope **verified by the server** and mapped from the credential; never inferred from the Key ID string alone. |
| Signature version | **No** | Specifies allowed signing schema and algorithm, e.g., `hmac-keyid-v1`; can be managed independently of Key ID. |
| Nonce | **No** | Fresh value per HTTP attempt to prevent replay, not a long-lived credential identifier. |
| Request ID | **No** | Tracing/debugging identifier, should not be used to look up secrets. |
| Idempotency key | **No** | Identifier stable across retries for a logical business operation, distinct from Key ID and nonce. |

A serious mistake is:

```java
// WRONG: Key ID is a public identifier, not a secret.
new javax.crypto.spec.SecretKeySpec(
        keyId.getBytes(java.nio.charset.StandardCharsets.UTF_8),
        "HmacSHA256");
```

The server must retrieve **secret bytes** from the credential store using the parsed key ID, never using the characters of the key ID itself as the HMAC key.

## 2. Design Goals for a Safe Key ID Format

There is no **single universal HMAC Key ID syntax** that every HTTP API must use. Each product needs a versioned signing contract with unified parsing rules across client, gateway, verifier, and key store. A good format should be:

1. **Unambiguous:** one input string corresponds to at most **one credential record** in the chosen namespace.
2. **Length-bounded:** prevents oversized headers, cache-key amplification, and lookup/index attacks.
3. **HTTP-safe characters only:** avoids encoding quirks, whitespace, CR/LF, and parser-confusing delimiters.
4. **Stable across a credential's lifecycle:** the same secret/version is managed by a record with a fixed Key ID unless rotated to another record.
5. **Free of sensitive information:** avoid embedding API secrets, passwords, tokens, PII, or internal tenant details into the Key ID.
6. **Supportive of multiple keys and rotation:** new records get new Key IDs; old keys can be revoked or expired without colliding records.
7. **Exact-match lookup and auditable:** the system finds records by exact key with indexes/unique constraints, avoiding prefix searches or trying secrets sequentially.
8. **Clear separation between format and permissions:** valid syntax only means the field is **well-formed**, not that the caller is authenticated or authorized for an action.
9. **Proxy/gateway-safe:** does not rely on preserving delicate delimiters or undocumented automatic lowercasing/trimming.
10. **Extensible:** if the format must evolve, use a published registry/format version rather than assuming every key gets ad-hoc "smart" parsing.

### Why Usually Choose an Opaque Key ID?

A human-readable format like:

```text
tenant-017-production-hmacsha256-202611-key3
```

is convenient for operators, but can **leak tenant names, environments, rotation schedules, algorithm strategies, or internal details**. It also tempts servers or gateways to "decode" business semantics from the Key ID string instead of relying on trusted credential metadata.

An **opaque** Key ID fits many public APIs better:

```text
kid_<22 unpadded Base64URL characters encoded from 16 CSPRNG bytes>
```

Structural example (do not use in production):

```text
kid_AAAAAAAAAAAAAAAAAAAAAA
```

**The `kid_` prefix only identifies the identifier type**; it does not prove the HMAC algorithm, key state, tenant, or permissions. The 16-byte payload is randomly generated and Base64URL-encoded. A public Key ID **does not need to be secret**, yet randomness reduces collision risks, customer name guessing, and accidental metadata embedding.

## 3. Concrete Format Profile: `kid_` + 16-Byte Base64URL

To allow exact coding and testing, this lesson uses the **illustrative profile `KEY-ID-FORMAT-V1`**:

```text
keyId = "kid_" + BASE64URL_NO_PADDING(random16Bytes)
```

A 16-byte (128-bit) sequence encoded with unpadded Base64URL produces **22 characters**. Thus, the full Key ID is always exactly **26 ASCII characters**:

```text
4 chars prefix + 22 chars Base64URL = 26 chars total
```

**Exact grammar:**

```regex
^kid_[A-Za-z0-9_-]{22}$
```

After the regex, perform a **decode and re-encode** check to verify the string is a canonical Base64URL representation of exact **16 bytes**, because a regex alone does not constrain unused padding bits in the final character.

| Rule | Profile `KEY-ID-FORMAT-V1` |
| --- | --- |
| Prefix | Exact lowercase `kid_`. |
| Opaque part | 16 random bytes from CSPRNG, **unpadded** Base64URL. |
| String length | 26 ASCII characters, no internal spaces. |
| Alphabet | `A-Z`, `a-z`, `0-9`, `_`, `-` for the data part. |
| Padding | `=` disallowed. |
| URL/percent encoding | `%xx` or URL-decoding disallowed for header value. |
| Case | **Case-sensitive across entire Key ID**; do not lowercase/uppercase value. |
| Unicode | Non-ASCII disallowed; no NFKC/NFC to "fix" input. |
| Byte representation | ASCII header value; place the exact validated value into canonical UTF-8 bytes. |
| Lookup | Exact match by Key ID in registry, no prefix search. |
| Uniqueness | Unique within credential registry scope; regenerate on collision. |
| Lifecycle | Never reuse an ID for a different secret, especially while old credentials remain in audit/replay windows. |

**Note:** The 16 random bytes here provide entropy for the **identifier**, not the HMAC secret requirement. In HMAC-SHA256 examples, the secret should be provisioned separately from a CSPRNG/secret manager—with an illustrative policy of **32 random bytes**—and never derived from the Key ID.

### Why Check Canonical Base64URL?

With 16-byte Base64URL, the final Base64URL character uses only a subset of its bits; some decoder variants ignore **non-zero pad bits**. Different text strings can then decode to the exact same bytes. If one layer uses the **Key ID string**, another uses **decoded bytes**, and a third re-normalizes text, multiple representations arise for the same identifier, causing lookup errors, key confusion, or canonical request mismatches.

Therefore verify:

```text
parse candidate
  -> exact prefix, 22 alphabet characters
  -> Base64URL decode to exactly 16 bytes
  -> Base64URL encode back without padding
  -> must match the ORIGINAL encoded part character-for-character
  -> use the canonical Key ID string verbatim for lookup and signing
```

This check **does not prove the Key ID exists**. A well-formed string that was never issued is still merely syntactically valid input; credential lookup will return "not found."

## 4. Separating Format Concerns Across Client, HTTP Adapter, and Key Store

Key ID typically appears in **three places**:

```text
Credential provisioning:
    server issues Key ID + secret over a secure channel
              |
              v
Client credential configuration:
    stores Key ID (public) and secret (protected) paired together
              |
              v
HTTP request:
    X-Key-Id: kid_...
              |
              v
Gateway + backend:
    parse single field line, validate grammar
              |
              v
Server credential store:
    exact lookup keyId -> secret + principal + policy
```

**The client** should not invent a Key ID and assume the server knows it. Under this lesson's contract, **the server/provisioning service generates and registers** both the Key ID and the secret; the client holds that pair until rotation. Clients may generate their own **nonce** and **idempotency key**, whereas **Key ID must point to a server-issued record**.

### Two Common Carrier Choices

```http
# Option A: dedicated header
X-Key-Id: kid_...
```

```http
# Option B: parameter inside Authorization under a custom API scheme
Authorization: HMAC keyId="kid_...",version="hmac-keyid-v1",signature="..."
```

These are **two distinct designs**, not defaults that must be supported simultaneously. The `hmac-keyid-v1` profile in this lesson chooses **A: exactly one `X-Key-Id`**. Any product using `Authorization` must publish its own **scheme, grammar, quoting/escaping, and signing rules**, never reusing A's parser to handle B.

### Header Name Is Case-Insensitive; Key ID Value Is Case-Sensitive

```http
X-Key-Id: kid_AbCd...
x-key-id: kid_AbCd...
```

Both field names refer to **one HTTP header name**, yet if both appear in **the same request**, that is a **duplicate**. This profile requires **exactly one field line**, so reject even when both values are equal.

Conversely, **`kid_AbCd...` and `kid_aBcD...` are two distinct Key ID strings**. Do not lowercase values on lookup, do not compare keyIds case-insensitively, and do not try case variants to find a credential.

An HTTP adapter may strip **optional whitespace (SP/HTAB) outside the field value** per contract—such as spaces after `:`—but must then enforce **exact grammar**. Never strip internal whitespace, remove quotes, URL-decode, or transliterate Unicode to ASCII to make a Key ID "look valid."

## 5. Key IDs That Should Be Accepted vs. Rejected

In the table below, `kid_AAAAAAAAAAAAAAAAAAAAAA` is a **dummy sample** with 22 valid Base64URL characters that decodes to 16 all-zero bytes. It is not a real ID and should not be issued to customers:

| Client-sent Key ID | Valid **format**? | Explanation |
| --- | --- | --- |
| `kid_AAAAAAAAAAAAAAAAAAAAAA` | Yes | Valid prefix, 22 Base64URL chars, canonical; **not guaranteed to exist** in store. |
| `kid_aaaaaaaaaaaaaaaaaaaaaa` | Depends on canonical decode | Must pass decode/re-encode round-trip, not just regex. |
| `kid_AAAAAAAAAAAAAAAAAAAAA=` | No | Contains `=` padding, disallowed by grammar. |
| `kid_AAAAAAAAAAAAAAAAAAAAA` | No | Only 21 data characters. |
| `kid_AAAAAAAAAAAAAAAAAAAAAAA` | No | 23 data characters. |
| `KID_AAAAAAAAAAAAAAAAAAAAAA` | No | `kid_` prefix is case-sensitive. |
| `kid_AAAAAAAAAAAAAAAAAAAAAA ` | Valid only if the space is **outer OWS** stripped by the adapter per contract. | The canonical Key ID value itself has no SP; never auto-fix internal whitespace. |
| `kid_+AAAAAAAAAAAAAAAAAAAAA` | No | `+` is not in Base64URL; prevents standard Base64 confusion. |
| `kid_/AAAAAAAAAAAAAAAAAAAAA` | No | `/` is not in Base64URL. |
| `kid_%41AAAAAAAAAAAAAAAAAAAA` | No | Percent-encoding is never implicitly decoded. |
| `kid_ÁAAAAAAAAAAAAAAAAAAAA` | No | Non-ASCII Unicode character outside alphabet. |
| `kid_..../../secret` | No | Violates grammar; never pass to filesystem paths or SQL. |
| `kid_` or `null` | No | Empty/non-ID; never fall back to a default secret. |

**How to read the table:** **OWS** immediately outside the HTTP field value may be trimmed by the HTTP adapter per published rules; after that step, **only values matching the exact grammar may be used**. Never mutate the parsed Key ID after building the canonical request or after lookup.

### Valid Format Does Not Mean Key ID Exists

Suppose the client sends cleanly:

```http
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
```

The server must run two independent checks:

```text
1) FORMAT:
   Exact "kid_" + canonical Base64URL(16 bytes)?
   If no -> reject.

2) CREDENTIAL LOOKUP:
   Does registry hold this exact key ID?
   If missing, expired, revoked, or out of scope -> reject.
```

Separating these two steps keeps malformed Key IDs from hitting the database and blocks branches like "if lookup fails, use default credential." **Never mark a request authenticated just because the Key ID matches a regex.**

## 6. Choosing Opaque vs. Structured Key IDs

Some systems want human-readable Key IDs:

```text
merchant-a-prod-2026-11-hmac-02
```

Other systems choose opaque IDs:

```text
kid_<opaque random data>
```

Both can be implemented securely **if grammar, namespace, and lookup are right**. The main differences lie in metadata exposed by the string and the risk of layers parsing the ID to make authorization decisions.

| Criterion | Structured ID | Opaque random ID |
| --- | --- | --- |
| Log readability | Easy to identify key/tenant/date visually. | Requires looking up metadata via internal tooling. |
| Metadata leakage | May expose tenant, env, rotation schedule. | Minimal structural metadata exposure. |
| Namespace confusion | Risk of splitting on `-` with mismatched rules. | Treated as an atomic immutable string. |
| Length | Typically variable, requires caps. | Can be fixed length, e.g., 26 chars in profile. |
| Key rotation | Must not infer from suffix/date to skip lookup. | Issue new ID and metadata record in registry. |
| DB collation/case | Risky if token segments are case-sensitive. | Equal risk; requires exact/binary match. |
| Key lookup | Exact match on full ID. | Exact match on full ID. |

**Recommendation for new APIs:** prefer opaque Key IDs with a clear prefix; keep environment, tenant, principal, issuance time, algorithm, and status in **server-side metadata**. If compatibility mandates structured IDs, strictly specify delimiters, character classes, max length, escaping, version migration, and exact lookup; never let a "prefix looking like `admin`" drive permission decisions.

### Prefix and Version: Do Not Guess the Algorithm

`kid_` is an **identifier format** prefix, not a signature version. A platform might later introduce:

```text
kid2_<another canonical token>
```

in the future, but only when **registering a new format** and designing an explicit migration. Never write a verifier like:

```java
// WRONG: inferring MAC algorithm from client-sent prefix.
String algorithm = keyId.startsWith("sha1") ? "HmacSHA1" : "HmacSHA256";
```

**Algorithm and canonicalization** must come from the **server-side signature profile registry** and credential policy—for example an allowlisted `X-Signature-Version: hmac-keyid-v1`; requests must never "select a weak algorithm" by renaming the Key ID.

## 7. Key ID and the Server-Side Credential Registry

A credential record holds more than just Key ID:

```text
credential_record:
  key_id:             "kid_<opaque>"
  internal_id:        "cred-00042"         # immutable, local to registry
  principal_id:       "merchant-a"         # verified identity mapping
  secret_ref:         "vault://..."        # reference, not raw secret in logs
  active:             true
  allowed_audience:   "https://api.example.test"
  allowed_targets:    ["/v1/orders?draft=false"]
  allowed_versions:   ["hmac-keyid-v1"]
  created_at:         ...
  not_before:         ...
  expires_at:         ...
  revoked_at:         ...
```

The values above are an **illustrative record model**, not a mandatory YAML schema. Real deployments must check key validity at verification time, protect secret manager/KMS/HSM access, audit operations, and enforce access control.

### Invariants the Registry Must Maintain

1. **Unique exact key ID** across the scope used by the verifier for lookup. If a multi-tenant registry makes Key ID unique only per tenant, lookup must add a **server-verified scope** or switch to globally unique identifiers. Avoid using a client-asserted `X-Tenant` to select a secret without policy enforcement.
2. **One ID must never point to an unrelated secret** after rotation. When replacing a secret, issue a new Key ID, store a new record, and update active/revoked status on the old record.
3. **Look up exactly one candidate**, never trying all secret keys on signature mismatch; looping across keys risks accidental matches, slows processing, or opens downgrade paths.
4. **Check status before authenticating:** expired, revoked, or not-yet-valid credentials must never yield a verified identity, even if an HMAC computed with the old secret produces matching bytes.
5. **Check scope:** a Key ID is not automatically valid across all methods, endpoints, audiences, tenants, signature versions, and resources.
6. **Never expose secrets in client-facing records:** the server uses the secret solely internally to compute HMAC. Credential provisioning over a trusted channel is a separate process.
7. **Stable principal where appropriate:** real user/tenant identity typically binds to the principal; multiple Key IDs may map to the same principal during rotation, while authorization must always be evaluated.

### Database Collation: Case-Insensitivity Can Break Exactness

Java's `HashMap<String,Credential>` compares strings case-sensitively. However, some databases or `VARCHAR` column collations perform **case-insensitive comparisons**. Two strings `kid_A...` and `kid_a...` are distinct under the profile yet may be treated as equal by a misconfigured DB collation.

Risk example:

```sql
-- Conceptual example: Key ID query must match
-- the exact case-sensitive semantics of the signature profile.
SELECT credential_id, secret_ref, status
FROM credentials
WHERE key_id = :validated_key_id;
```

**This SQL alone does not guarantee exact matching.** Configure an appropriate binary/case-sensitive collation, enforce a unique index on the canonical key representation, and test **two Key IDs differing only in case**. Never "work around" this by lowercasing the input Key ID—that changes the protocol, aliases two credentials, and alters the canonical HMAC.

### Secret Lookup Must Never Pull Key Material Directly from Client Input

```text
Client supplies:     keyId = "kid_..."
Trusted store maps:  keyId -> credential -> secretBytes
HMAC computation:    HmacSHA256(secretBytes, canonicalRequestBytes)
```

`Key ID` is simply a **non-secret index**. An attacker can supply any well-formed Key ID; what stops impersonation is **not knowing the corresponding shared secret** and thus failing to produce a valid MAC over the canonical request.

## 8. Including Key ID in the Canonical Request to Prevent Credential Swapping

Suppose a request carries:

```http
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-keyid-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
```

Key ID is caller-sent data, so in this profile it **must be HMAC-signed**. If Key ID is omitted from signing, an attacker can swap the header to another ID, causing the server to look up a different secret; in complex systems with key aliases or misconfigured scopes, this causes **key confusion**. Binding Key ID into the canonical message ensures the signature validates only for that exact selected ID.

Canonical request profile `hmac-keyid-v1`:

```text
HMAC-KEYID-V1
POST
https://api.example.test
/v1/orders?draft=false
content-type:application/json
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-keyid-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<lowercaseHex(SHA-256(bodyBytes))>
```

Rules:

- **Domain separator:** `HMAC-KEYID-V1` on the first line.
- **Method:** exact `POST`.
- **Audience:** `https://api.example.test`, from trusted route/ingress config, **not** solely from `Host` or `X-Forwarded-Host` asserted by an Internet caller.
- **Raw request target:** `/v1/orders?draft=false`, without auto-decoding/reordering query parameters or rewriting between signing and verification.
- **Signed header values:** Content-Type, Key ID, signature version, timestamp, nonce; all single-valued and grammar-valid.
- **Body:** SHA-256 over the **actual body bytes the handler will process**, after removing HTTP transfer framing; the example disallows `Content-Encoding`.
- **Framing:** lines joined by LF (`0A`), UTF-8 encoded, **no trailing LF**; canonical header names are lowercase.
- **MAC:** `HmacSHA256` with the credential record's shared secret, 32-byte output encoded as **64 lowercase hex characters**.
- **Signature carrier:** `X-Signature` is the output and is **not** in the canonical request (avoids self-referential cycle).

**The final line above is a placeholder**—replace it with the real digest (64 lowercase hex characters) before signing; do not include `<` and `>`.

```text
bodyDigest = SHA-256(bodyBytes)
canonicalBytes = UTF8(canonical message with lowercaseHex(bodyDigest))
expectedMac = HMAC-SHA256(secretForExactKeyId, canonicalBytes)
valid = constantTimeEqual(expectedMac, strictHexDecode(X-Signature))
```

### What Risks Does Key ID Format Not Solve?

Even when Key ID syntax and MAC are valid:

- **Expired or far-future timestamps** must still be rejected by freshness policy.
- **Reused nonces** must still be rejected by a replay cache using atomic insert-if-absent and an appropriate TTL.
- **Revoked credentials** must still be rejected even when the old secret computes a valid MAC.
- **Callers lacking order/merchant permissions** must still be denied by authorization.
- **A valid POST retried with a fresh nonce** still requires idempotency per logical operation to prevent creating duplicate orders.
- **Opaque Key IDs do not encrypt traffic**; you still need HTTPS/TLS, secret management, and logging policies.

Key ID format is **one link** in the overall authentication chain—not a substitute for canonicalization, HMAC, replay protection, or authorization.

## 9. Java 17+: Generating, Validating, and Issuing Canonical Key IDs

For profile `KEY-ID-FORMAT-V1`, Java 17 already includes the required APIs:

- `SecureRandom` generates 16 bytes for the **public identifier** and a **separate** byte sequence for the shared secret.
- `Base64.getUrlEncoder().withoutPadding()` encodes the Key ID in a URL-safe alphabet.
- `Base64.getUrlDecoder()` decodes the opaque part, then re-encodes to check canonical form.
- `Pattern` validates exact prefix/length/alphabet.
- `ConcurrentHashMap.putIfAbsent` demonstrates a non-overwriting Key ID registry **within one JVM**. Production must use a **unique constraint or atomic conditional insert in the credential database**.

Identifier generator example:

```java
import java.security.SecureRandom;
import java.util.Base64;

static String generateKeyId(SecureRandom random) {
    byte[] opaque = new byte[16];
    random.nextBytes(opaque);
    return "kid_" + Base64.getUrlEncoder()
            .withoutPadding().encodeToString(opaque);
}
```

Each generation must verify the **ID does not already exist in the registry**, handling collisions by issuing a new ID (never overwriting). With 128 properly generated random bits, collision probability is negligible at normal scale; the **CSPRNG** must still be securely configured/seeded and tested per environment. Do not assume a random Key ID protects the request: the shared secret is **separate data**.

Validation function:

```java
import java.util.Base64;
import java.util.regex.Pattern;

private static final Pattern KEY_ID =
        Pattern.compile("kid_[A-Za-z0-9_-]{22}");

static boolean canonicalKeyId(String candidate) {
    if (candidate == null || !KEY_ID.matcher(candidate).matches()) {
        return false;
    }
    String encoded = candidate.substring(4);
    try {
        byte[] decoded = Base64.getUrlDecoder().decode(encoded);
        return decoded.length == 16
                && encoded.equals(Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(decoded));
    } catch (IllegalArgumentException invalidBase64) {
        return false;
    }
}
```

**Why not call `candidate.trim().toLowerCase()` inside the validator?** Because it alters the client-sent identity, introduces undocumented aliases, and can make signer and verifier compute **different canonical bytes**. Only the **HTTP adapter** may strip OWS outside the field value per contract, **before** passing the string to the validator. The validator itself inspects an **already-canonical** Key ID.

### Protecting Secrets and Mappings During Key Issuance

Illustrative issuance flow:

```text
server provisioning authority:
  keyId = generateKeyId(SecureRandom)       # public ID
  secret = randomBytes(32)                  # independent secret
  credential = (keyId, principalId, secretRef, scope, active...)
  atomic registry insertion with UNIQUE keyId
  deliver keyId + secret through protected provisioning channel

client:
  store (keyId, secret) as a pair
  never derive secret from keyId
  sign each HTTP request using secret
  send keyId, NOT secret, in X-Key-Id
```

Never send secrets over regular HTTP headers, logs, URLs/queries, or telemetry. If credentials originate from a KMS/HSM that forbids exporting key bytes, use an appropriate JCA/cryptographic provider integration; exporting raw secret bytes to the JVM is unnecessary if security policy forbids it.

## 10. Complete Java 17: HTTP Key ID, Registry, and HMAC Verifier

The following example is a Java 17 class named `KeyIdFormatHmacDemo.java`. It has **three goals**:

1. **Provision:** the server generates a canonical Key ID via `SecureRandom`, creates an independent secret, and registers a `Credential` with a verified principal and policy.
2. **Sign:** the client uses the provisioned Key ID/secret pair, builds signed headers, fresh nonce/timestamp, and HMAC over the canonical request containing the **exact Key ID text**.
3. **Verify:** the server enforces single-valued headers, strict Key ID format, **exact** lookup, key status/scope, HMAC, freshness/nonce, and only then outputs an authenticated identity for the authorization layer.

In `main`, the program tests tampered Key ID, duplicate headers, replayed requests, key rotation, and credential revocation.

**Example boundary:** `RequestSnapshot` is built by a **trusted HTTP adapter**, carrying the raw target and body bytes after removing transfer framing; a real adapter must block request smuggling, duplicate field lines before framework merging, out-of-contract body transforms/Content-Encoding, untrusted forwarded headers, and parser ambiguity. The example's registry and replay cache are **in-memory, single-JVM only**; they provide no durability, TTL cleanup, or distributed consistency, so **do not use them as a production credential store or replay cache**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyIdFormatHmacDemo {
    private static final String VERSION = "hmac-keyid-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/orders?draft=false";
    private static final String TYPE = "application/json";
    private static final HexFormat HEX = HexFormat.of();
    private static final Pattern KEY_ID =
            Pattern.compile("kid_[A-Za-z0-9_-]{22}");
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    private static final Duration NONCE_TTL = Duration.ofSeconds(360);
    private static final Set<String> REQUIRED_HEADERS = Set.of(
            "content-type", "x-key-id", "x-signature-version",
            "x-timestamp", "x-nonce", "x-signature");

    public record HeaderLine(String name, String value) {}

    public record RequestSnapshot(
            String method, String rawTarget, String trustedOrigin,
            List<HeaderLine> headers, byte[] body) {
        public RequestSnapshot {
            if (headers == null
                    || headers.stream().anyMatch(Objects::isNull)) {
                throw new IllegalArgumentException("Missing header lines");
            }
            headers = List.copyOf(headers);
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    // Credential received by the client after provisioning.
    public record ClientKey(String keyId, byte[] secret) {
        public ClientKey {
            secret = secret == null ? null : secret.clone();
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    // Server-side credential; NEVER send this record to HTTP callers.
    public record Credential(
            String keyId, String immutableCredentialId,
            String principalId, byte[] secret, String audience,
            Set<String> allowedTargets, Set<String> allowedVersions,
            Instant notBefore, Instant expiresAt) {
        public Credential {
            secret = secret == null ? null : secret.clone();
            allowedTargets = Set.copyOf(allowedTargets);
            allowedVersions = Set.copyOf(allowedVersions);
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    public static String issueKeyId(SecureRandom random) {
        byte[] randomId = new byte[16];
        random.nextBytes(randomId);
        return "kid_" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(randomId);
    }

    public static boolean isCanonicalKeyId(String candidate) {
        if (candidate == null || !KEY_ID.matcher(candidate).matches()) {
            return false;
        }
        String encoded = candidate.substring(4);
        try {
            byte[] raw = Base64.getUrlDecoder().decode(encoded);
            return raw.length == 16 && encoded.equals(
                    Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(raw));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    public static final class CredentialRegistry {
        private final ConcurrentHashMap<String, Credential> records =
                new ConcurrentHashMap<>();
        private final Set<String> revoked =
                ConcurrentHashMap.newKeySet();

        // Provisioning/test only; never call from HTTP request verifier.
        public ClientKey provision(
                String principalId, SecureRandom random,
                Instant start, Instant end) {
            Objects.requireNonNull(principalId);
            for (int attempt = 0; attempt < 5; attempt++) {
                String id = issueKeyId(random);
                byte[] secret = new byte[32];
                random.nextBytes(secret);
                Credential record = new Credential(
                        id, id, principalId, secret, ORIGIN,
                        Set.of(TARGET), Set.of(VERSION), start, end);
                if (records.putIfAbsent(id, record) == null) {
                    return new ClientKey(id, secret);
                }
            }
            throw new IllegalStateException(
                    "Failed to issue a unique Key ID");
        }

        public Credential findExact(String id) {
            return records.get(id); // Java String exact, case-sensitive.
        }

        public boolean revoked(String id) {
            return revoked.contains(id);
        }

        public void revoke(String id) {
            if (records.containsKey(id)) revoked.add(id);
        }
    }

    public record Authenticated(
            String principalId, String credentialId,
            byte[] verifiedBody) {
        public Authenticated {
            verifiedBody = verifiedBody.clone();
        }
        @Override public byte[] verifiedBody() {
            return verifiedBody.clone();
        }
    }

    private record NonceKey(
            String audience, String credentialId, String nonce) {}

    // Simulates atomic nonce claim ONLY WITHIN ONE JVM.
    public static final class InMemoryReplayCache {
        private final ConcurrentHashMap<NonceKey, Instant> used =
                new ConcurrentHashMap<>();

        public boolean claim(
                String audience, String credentialId, String nonce,
                Instant now, Duration ttl) {
            NonceKey key = new NonceKey(
                    audience, credentialId, nonce);
            AtomicBoolean fresh = new AtomicBoolean(false);
            used.compute(key, (k, priorExpiry) -> {
                if (priorExpiry == null
                        || !priorExpiry.isAfter(now)) {
                    fresh.set(true);
                    return now.plus(ttl);
                }
                return priorExpiry;
            });
            return fresh.get();
        }
    }

    private static String stripOws(String value) {
        int start = 0, end = value.length();
        while (start < end
                && (value.charAt(start) == ' '
                    || value.charAt(start) == '\t')) start++;
        while (end > start
                && (value.charAt(end - 1) == ' '
                    || value.charAt(end - 1) == '\t')) end--;
        return value.substring(start, end);
    }

    // Input: individual field lines from HTTP adapter before merging.
    // Never use getHeader/firstValue to "prove" a header is single-valued.
    private static Map<String, String> parseRequiredHeaders(
            List<HeaderLine> rawLines) {
        Map<String, String> values = new HashMap<>();
        for (HeaderLine line : rawLines) {
            if (line == null || line.name() == null
                    || !line.name().matches("[A-Za-z0-9-]{1,128}")
                    || line.value() == null) {
                throw new IllegalArgumentException("Malformed header");
            }
            String name = line.name().toLowerCase(Locale.ROOT);
            if ("content-encoding".equals(name)) {
                throw new IllegalArgumentException("Unexpected encoding");
            }
            String value = stripOws(line.value());
            for (int i = 0; i < value.length(); i++) {
                char ch = value.charAt(i);
                if (ch < 0x20 || ch > 0x7E) {
                    throw new IllegalArgumentException(
                            "Non-ASCII/control header value");
                }
            }
            if (REQUIRED_HEADERS.contains(name)
                    && values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Duplicate signed header");
            }
        }
        if (!values.keySet().equals(REQUIRED_HEADERS)) {
            throw new IllegalArgumentException(
                    "Missing signed header");
        }
        return Map.copyOf(values);
    }

    private static boolean canonicalNonce(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{32}")) {
            return false;
        }
        try {
            byte[] raw = Base64.getUrlDecoder().decode(value);
            return raw.length == 24 && value.equals(
                    Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(raw));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static Instant parseTimestamp(String value) {
        if (value == null || !value.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp syntax");
        }
        try {
            Instant time = Instant.parse(value);
            if (time.getNano() != 0 || !time.toString().equals(value)) {
                throw new IllegalArgumentException(
                        "Noncanonical UTC timestamp");
            }
            return time;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException(
                    "Invalid UTC timestamp", invalid);
        }
    }

    private static byte[] canonicalBytes(
            RequestSnapshot r, Map<String, String> values)
            throws GeneralSecurityException {
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-KEYID-V1",
                r.method(),
                ORIGIN,
                r.rawTarget(),
                "content-type:" + values.get("content-type"),
                "x-key-id:" + values.get("x-key-id"),
                "x-signature-version:"
                        + values.get("x-signature-version"),
                "x-timestamp:" + values.get("x-timestamp"),
                "x-nonce:" + values.get("x-nonce"),
                bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] macSha256(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    // Client received Key ID and matching secret over a secure channel.
    public static RequestSnapshot sign(
            ClientKey client, byte[] serializedBody,
            Instant now, SecureRandom random)
            throws GeneralSecurityException {
        if (client == null || !isCanonicalKeyId(client.keyId())
                || client.secret() == null
                || client.secret().length < 32
                || serializedBody == null
                || serializedBody.length == 0
                || serializedBody.length > 1_048_576) {
            throw new IllegalArgumentException("Invalid signer input");
        }
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = now.truncatedTo(
                ChronoUnit.SECONDS).toString();

        List<HeaderLine> headers = new ArrayList<>(List.of(
                new HeaderLine("Content-Type", TYPE),
                new HeaderLine("X-Key-Id", client.keyId()),
                new HeaderLine("X-Signature-Version", VERSION),
                new HeaderLine("X-Timestamp", timestamp),
                new HeaderLine("X-Nonce", nonce)));

        RequestSnapshot unsigned = new RequestSnapshot(
                "POST", TARGET, ORIGIN, headers, serializedBody);
        Map<String, String> fields = Map.of(
                "content-type", TYPE,
                "x-key-id", client.keyId(),
                "x-signature-version", VERSION,
                "x-timestamp", timestamp,
                "x-nonce", nonce);
        String signature = HEX.formatHex(macSha256(
                client.secret(), canonicalBytes(unsigned, fields)));
        headers.add(new HeaderLine("X-Signature", signature));
        return new RequestSnapshot(
                "POST", TARGET, ORIGIN, headers, serializedBody);
    }

    public static Optional<Authenticated> verify(
            RequestSnapshot request, CredentialRegistry registry,
            InMemoryReplayCache replay, Clock clock)
            throws GeneralSecurityException {
        if (request == null || registry == null
                || replay == null || clock == null
                || request.method() == null
                || request.rawTarget() == null
                || request.trustedOrigin() == null
                || request.body() == null) {
            return Optional.empty();
        }
        if (!"POST".equals(request.method())
                || !TARGET.equals(request.rawTarget())
                || !ORIGIN.equals(request.trustedOrigin())
                || request.body().length == 0
                || request.body().length > 1_048_576) {
            return Optional.empty();
        }

        Map<String, String> fields;
        Instant issuedAt;
        try {
            fields = parseRequiredHeaders(request.headers());
            if (!TYPE.equals(fields.get("content-type"))
                    || !VERSION.equals(
                            fields.get("x-signature-version"))
                    || !isCanonicalKeyId(fields.get("x-key-id"))
                    || !canonicalNonce(fields.get("x-nonce"))
                    || !fields.get("x-signature")
                            .matches("[0-9a-f]{64}")) {
                return Optional.empty();
            }
            issuedAt = parseTimestamp(fields.get("x-timestamp"));
        } catch (IllegalArgumentException invalid) {
            return Optional.empty();
        }

        String selectedId = fields.get("x-key-id");
        Credential credential = registry.findExact(selectedId);
        Instant serverNow = clock.instant();
        if (credential == null
                || registry.revoked(selectedId)
                || !selectedId.equals(credential.keyId())
                || credential.principalId() == null
                || credential.immutableCredentialId() == null
                || !ORIGIN.equals(credential.audience())
                || !credential.allowedTargets().contains(TARGET)
                || !credential.allowedVersions().contains(VERSION)
                || credential.notBefore() == null
                || credential.expiresAt() == null
                || serverNow.isBefore(credential.notBefore())
                || !serverNow.isBefore(credential.expiresAt())) {
            return Optional.empty();
        }
        byte[] secret = credential.secret();
        if (secret == null || secret.length < 32) {
            return Optional.empty();
        }

        byte[] expectedMac = macSha256(
                secret, canonicalBytes(request, fields));
        byte[] submittedMac = HEX.parseHex(
                fields.get("x-signature"));
        if (expectedMac.length != 32 || submittedMac.length != 32
                || !MessageDigest.isEqual(
                        expectedMac, submittedMac)) {
            return Optional.empty();
        }

        // Valid HMAC is not enough: request may be stale or replayed.
        if (issuedAt.isBefore(serverNow.minus(MAX_AGE))
                || issuedAt.isAfter(serverNow.plus(FUTURE_SKEW))) {
            return Optional.empty();
        }

        // Production must use an atomic shared nonce store + TTL
        // and fail closed on storage errors.
        if (!replay.claim(ORIGIN,
                credential.immutableCredentialId(),
                fields.get("x-nonce"), serverNow, NONCE_TTL)) {
            return Optional.empty();
        }

        // Only now construct verified identity.
        // Business handler must still perform authorization and idempotency.
        return Optional.of(new Authenticated(
                credential.principalId(),
                credential.immutableCredentialId(), request.body()));
    }

    private static RequestSnapshot withChangedHeader(
            RequestSnapshot source, String name, String newValue) {
        List<HeaderLine> changed = new ArrayList<>();
        for (HeaderLine h : source.headers()) {
            if (h.name().equalsIgnoreCase(name)) {
                changed.add(new HeaderLine(h.name(), newValue));
            } else {
                changed.add(h);
            }
        }
        return new RequestSnapshot(
                source.method(), source.rawTarget(),
                source.trustedOrigin(), changed, source.body());
    }

    private static void require(
            boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        Instant t0 = Instant.parse("2026-11-28T10:00:00Z");
        Clock clock = Clock.fixed(t0, ZoneOffset.UTC);
        CredentialRegistry registry = new CredentialRegistry();
        InMemoryReplayCache replay = new InMemoryReplayCache();

        // Provision two distinct Key IDs and secrets for the same principal.
        ClientKey oldKey = registry.provision(
                "merchant-a", rng,
                Instant.parse("2026-01-01T00:00:00Z"),
                Instant.parse("2027-01-01T00:00:00Z"));
        ClientKey newKey = registry.provision(
                "merchant-a", rng,
                Instant.parse("2026-01-01T00:00:00Z"),
                Instant.parse("2027-01-01T00:00:00Z"));

        require(isCanonicalKeyId(oldKey.keyId()),
                "Issued ID must be canonical");
        require(isCanonicalKeyId(newKey.keyId()),
                "Second issued ID must be canonical");
        require(!oldKey.keyId().equals(newKey.keyId()),
                "Two independent credentials must have different IDs");
        require(!isCanonicalKeyId(oldKey.keyId() + "="),
                "Padded/wrong-length Key ID must fail");
        require(!isCanonicalKeyId(
                "KID_" + oldKey.keyId().substring(4)),
                "Uppercase prefix must fail");

        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":90000}")
                .getBytes(StandardCharsets.UTF_8);
        RequestSnapshot first = sign(oldKey, body, t0, rng);

        require(verify(first, registry, replay, clock).isPresent(),
                "First signed request should authenticate");
        require(verify(first, registry, replay, clock).isEmpty(),
                "Same HMAC nonce must be rejected as replay");

        // Attacker swaps X-Key-Id while keeping old MAC.
        RequestSnapshot swapped = withChangedHeader(
                first, "X-Key-Id", newKey.keyId());
        require(verify(swapped, registry, replay, clock).isEmpty(),
                "Swapping Key ID without re-signing must fail");

        // Well-formed Key ID that was never provisioned.
        String otherId = issueKeyId(rng);
        RequestSnapshot unknown = withChangedHeader(
                first, "X-Key-Id", otherId);
        require(verify(unknown, registry, replay, clock).isEmpty(),
                "Well-formed but unknown Key ID must fail");

        // Duplicate X-Key-Id, even with different casing and same value.
        List<HeaderLine> doubled = new ArrayList<>(first.headers());
        doubled.add(new HeaderLine("x-key-id", oldKey.keyId()));
        RequestSnapshot duplicate = new RequestSnapshot(
                first.method(), first.rawTarget(),
                first.trustedOrigin(), doubled, first.body());
        require(verify(duplicate, registry, replay, clock).isEmpty(),
                "Duplicate Key ID header must fail");

        // Rotation: new Key ID, new secret, same principal.
        RequestSnapshot rotated = sign(
                newKey, body, t0.plusSeconds(2), rng);
        Clock later = Clock.fixed(
                t0.plusSeconds(2), ZoneOffset.UTC);
        Authenticated auth = verify(
                rotated, registry, replay, later).orElseThrow();
        require("merchant-a".equals(auth.principalId()),
                "Rotation keeps mapped principal");

        registry.revoke(oldKey.keyId());
        RequestSnapshot revoked = sign(
                oldKey, body, t0.plusSeconds(3), rng);
        require(verify(revoked, registry, replay,
                        Clock.fixed(t0.plusSeconds(3), ZoneOffset.UTC))
                        .isEmpty(),
                "Revoked Key ID must not authenticate");

        System.out.println("Canonical Key ID validation: PASS");
        System.out.println("Exact lookup, HMAC, replay checks: PASS");
        System.out.println("Duplicate and unknown Key IDs: REJECTED");
        System.out.println("Rotation and revocation checks: PASS");
    }
}
```

### Interpreting the Example Output

| Scenario | Expectation |
| --- | --- |
| Provisioning-generated Key ID | Regex, canonical Base64URL decode/re-encode, and 16 bytes all valid. |
| ID with `=` or `KID_` prefix | Format rejected. |
| First request with provisioned Key ID/secret | Valid HMAC, fresh timestamp, unused nonce → authentication PASS. |
| Exact request replayed | HMAC still valid, but nonce already claimed → replay FAIL. |
| `X-Key-Id` replaced with new ID while keeping old MAC | Looks up different secret, HMAC mismatch → FAIL. |
| Well-formed but unprovisioned Key ID | Exact lookup finds no record → authentication FAIL. |
| Two `X-Key-Id` headers with different casing | Header parser rejects duplicate rather than picking either arbitrarily. |
| Rotate to another Key ID/secret for same principal | Newly signed request passes; server-mapped principal stays `merchant-a`. |
| Revoke old Key ID | Request signed with old secret is rejected per key status. |

**Not all logic is included in the example:** HTTP adapter, durable credential store, authentication error responses, rate limiting, business authorization, idempotency, TLS/mTLS, and shared replay cache must be designed and implemented separately. The code's purpose is to demonstrate **format -> exact lookup -> HMAC -> anti-replay -> verified identity**, not a production-ready framework.

## 11. Rotation: Key ID and Secret Must Change Together Per Record

In HMAC shared-secret authentication, **key rotation** is the process of issuing a new secret, delivering it securely to the client, updating the verifier, and invalidating the old secret on a schedule or upon an event.

With an opaque Key ID profile, the simple rule is **one new secret gets one new Key ID**:

```text
Credential record #1:
  keyId         = kid_<random-id-1>
  secretRef     = K1
  principal     = merchant-a
  state         = ACTIVE / RETIRING / REVOKED

Credential record #2:
  keyId         = kid_<random-id-2>
  secretRef     = K2
  principal     = merchant-a
  state         = ACTIVE
```

Key ID is not a "generic label for every secret of a merchant." Using a single Key ID and overwriting secret K1 with K2 in place causes in-flight requests to fail unpredictably and destroys visibility into which record a client used. Designing **one ID per credential** enables:

- Keeping **two active records** simultaneously during a transition window when policy permits.
- Having the client switch to K2 and send the **new Key ID** in requests.
- Retiring K1 by changing record #1's status without disturbing secret K2.
- Auditing, rate-limiting, and alerting on requests still using record #1.
- Avoiding "try K1, if wrong try K2" loops in the verifier since the Key ID points to one exact credential.

### Illustrative Lifecycle

```mermaid
flowchart TD
    A["Provision ID1 + secret K1"] --> B["ACTIVE ID1"]
    B --> C["Provision ID2 + secret K2"]
    C --> D["ACTIVE ID1 and ID2 per transition policy"]
    D --> E["Client switches signing to ID2"]
    E --> F["REVOKE/EXPIRE ID1"]
    F --> G["ID1 rejected, ID2 remains active"]
    G --> H["Retain audit metadata, DO NOT reuse ID1"]
```

**Do not delete audits and replay caches prematurely just because a key rotated.** Requests already accepted under ID1 have nonces that must stay protected for the time window, while key policy dictates whether the old credential remains valid or is revoked. The HMAC nonce store may be scoped by **immutable credential ID**; business operation idempotency is usually scoped by **stable verified principal**, since one logical operation may be retried across rotation.

### Avoiding Cache Bugs During Credential Revocation

Backends often cache `keyId -> credential metadata/secret handle` to cut latency. If a record is revoked while a cache still holds `active=true` for too long, a node may accept requests forbidden by policy. Ensure:

- TTL and cache invalidation match revocation requirements; measure revocation propagation across all instances and regions.
- Include a **record version/epoch** or authoritative status check when near-real-time revocation is needed.
- Never allow fallback to "last known good key" when policy requires immediate revocation.
- Never leak **raw secrets** into logs or debug output on cache misses.
- When changing signature algorithm or canonical schema, enforce the per-credential allowlist; never assume ID2 automatically allows every profile.

A Key ID with valid grammar whose secret record is revoked **must be rejected**, even if the request computes a valid HMAC with the old secret and an unexpired timestamp.

## 12. Security of the Key ID Lookup Process

### Untrusted Input That Must Query Internal Data

Before MAC verification, the server receives `X-Key-Id` from the Internet. It is an **unauthenticated lookup hint**. Using the hint to locate a candidate key is acceptable, provided every step on the result is enforced:

```text
untrusted X-Key-Id
    |
    +--> validate grammar, length, canonical encoding
    |
    +--> exact lookup in fixed server-side registry
    |
    +--> check policy (active, audience, version, route)
    |
    +--> HMAC verification
    |
    +--> authenticated principal (only after MAC)
```

**Never** use a client-sent key ID to construct an arbitrary URL for fetching secrets. A pattern like this is dangerous:

```java
// DO NOT: client-controlled key ID determines remote host/path.
String secretEndpoint = "https://" + untrustedKeyId
        + "/secret";
```

This creates **SSRF, URL/path injection, or uncontrolled secret retrieval** surfaces. Instead, the server must look up the Key ID via a **parameterized exact lookup** in a fixed-backend registry and retrieve the secret using a **registered secret reference in metadata**. Even though this lesson's profile permits only safe Base64URL characters, valid input must never choose the backend or secret store.

### Never Use Key ID Directly in Authorization Conditions

```java
// WRONG: a Key ID string prefix never proves role or tenant.
if (requestKeyId.startsWith("admin-")) {
    allowAdminOperation();
}
```

Key ID can be freely asserted by an attacker prior to HMAC. Authentication completes only when **the server holds the right credential record and the MAC matches**. Authorization must then rely on **verified principal + server-side scopes/roles + resource ownership**, never string formatting.

### Key ID Enumeration and Response Timing

An attacker can send thousands of well-formed Key IDs to observe whether the system returns:

```text
unknown keyId -> fast 401
known keyId   -> attempts HMAC, slower 401
```

Differences in timing or error messages can reveal **which IDs actually exist**. Since Key ID is a public identifier, learning of its existence is not always as catastrophic as leaking a secret, yet it can help attackers enumerate clients or trigger DoS.

Mitigations:

1. Return a **consistent external authentication failure message** for unknown, revoked, and bad-signature cases per API contract.
2. Rate-limit lookups and malformed requests by IP/client/network with safe internal logging/metrics.
3. Use registry indexes/caches with reasonably consistent latency; never scan all secrets.
4. If the threat model demands strong anti-enumeration, consider **dummy HMAC computation or response-timing design**; treat that as an end-to-end pipeline measurement problem—adding dummy work alone gives **no overall constant-time guarantee**.
5. Once you have a 32-byte expected MAC and a format-valid 32-byte supplied MAC, use `MessageDigest.isEqual(expected, supplied)` to avoid leaking MAC prefix bytes via comparison.

Do not run HMAC to compare against a null, invalid-alphabet, or multi-megabyte signature: those are **public properties of the input** and can be rejected early per policy. Never skip validation out of a desire to make "every error take the same time."

### Protecting Observability Data and Logs

Key ID is **not a secret**, so it can appear in requests and some logs. Still, it can expose sensitive metadata about tenants, versions, or customer integrations. Recommendations:

- Never log **secret bytes, expected MACs, raw full signatures**, authorization headers, or bodies containing PII/payment data.
- For investigation, record **error codes, routes, request IDs, signature versions, anonymized internal credential IDs**, or a truncated hash per policy.
- Only authorized internal tools should map a Key ID back to tenant, principal, and key lifecycle.
- Never place Key IDs or secrets in URL queries, bookmarks, public analytics, or shareable error messages.
- During credential issuance, protect the delivery channel and require admin/customer authentication before displaying a new secret.

## 13. HTTP Proxies/Gateways: Headers Are Not Arbitrary Strings

In HTTP, **field names are case-insensitive**, whereas application-defined values can be **case-sensitive**. Across multiple network hops, Key ID risks modification before reaching the MAC verifier:

```mermaid
sequenceDiagram
    participant C as Client signer
    participant G as Gateway / reverse proxy
    participant V as HMAC verifier
    participant R as Credential registry

    C->>G: Request + X-Key-Id + HMAC
    G->>G: Check HTTP framing + duplicate signed fields
    Note over G: Do not lowercase value / rewrite signed target
    G->>V: Trusted route + signed header/body snapshot
    V->>V: Strict Key ID canonical format
    V->>R: Exact key ID lookup
    R-->>V: Secret handle + principal + scope + status
    V->>V: HMAC compare, time window, nonce claim
    V-->>G: Authentication verdict
```

| Gateway / HTTP case | Possible bug | Mitigation |
| --- | --- | --- |
| HTTP/2 uses lowercase header name `x-key-id`. | Case-sensitive `Map.get("X-Key-Id")` sees it as missing. | Adapter looks up field names case-insensitively while preserving **value**. |
| Request sends both `X-Key-Id` and `x-key-id`. | One layer picks first, another picks last. | Reject **duplicates** before merging. |
| Proxy auto-lowercases `X-Key-Id` value. | Wrong exact lookup or canonical MAC mismatch. | Never normalize opaque values; test with end-to-end golden fixtures. |
| Proxy truncates long headers or comma-joins values. | Malformed ID, signature fails verification. | Enforce size limits at ingress and reject out-of-contract representations. |
| Proxy strips `X-Key-Id` and backend uses a "default key." | Wrong secret selected or auth bypass on broken fallback. | Reject missing header; no default credential. |
| CDN caches responses before authentication. | Serves private data without calling verifier. | Enforce cache policy at edge; never cache private responses on shared URLs. |
| Gateway rewrites URI/query after client signed. | MAC differs due to inconsistent signed target. | Verify before rewrite or define logical canonical target with trusted metadata. |
| Reverse proxy alters `Host`/`:authority`. | Wrong audience read from untrusted headers. | Derive audience from trusted routing/ingress config. |
| Gateway decompresses/re-serializes body. | Client and backend body digests differ. | Verify over the exact defined body snapshot, preventing TOCTOU. |
| HTTP middleware translates `X-Key-Id` into a different `kid` parameter format. | Client and backend speak two different signing protocols. | Enforce explicit schema conversion/version and verify at proper trust boundary; don't auto-support "all formats." |
| Gateway verifies, yet backend accepts client-sent `X-Verified-Principal`. | Identity bypass if asserted header isn't stripped. | Protect verified metadata over an authenticated channel and block direct backend access. |
| Putting Key ID in `Proxy-Authorization`. | Intended for proxies, not origin HMAC contracts. | Use only the specified carrier and separate proxy vs. origin authentication. |

### HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 represent field names in lowercase and use pseudo-headers (`:method`, `:path`, `:authority`) according to HTTP version rules. Within this profile, Key ID remains the **value of a field** and must never change case across protocol translation. The HTTP adapter should construct **trusted logical method/target/authority** per contract and sign/verify those, not transport framing details like HTTP/1.1 chunk boundaries or raw wire bytes.

If `Authorization` is used instead of `X-Key-Id`, validate the dedicated scheme and auth-param grammar, duplicate Authorization headers, and Key ID extraction; **do not assume an HTTP framework parses a custom HMAC scheme properly for you**.

### Authenticated Gateways and Backends Must Agree on Key ID Semantics

If the gateway verifies HMAC directly:

- The gateway uses the **authoritative registry and Key ID format**, never guessing tenants from prefixes.
- Once MAC/time/nonce pass, the gateway forwards verified principal, credential scope, and trusted route to the backend over **mTLS or an equivalent protected channel**.
- The backend **never trusts `X-Verified-Principal` asserted from the Internet**, and blocks direct bypass traffic.
- Backend authorization still checks permissions for action/resource; a verified credential does not unlock every route.

If the backend verifies HMAC itself:

- The gateway preserves a single `X-Key-Id` along with all signed headers, target, and body per contract.
- If original target metadata must be passed, trust only metadata **generated by the gateway after stripping forged client headers**, never an untrusted `X-Original-URI`.
- Both gateway and backend test Key ID **case-sensitivity**, duplicates, OWS, and canonical Base64URL; neither layer "fixes" input before verification.

## 14. Troubleshooting When Key ID Looks "Right" Yet HMAC Fails

A rejected request does not automatically mean the Key ID was wrong. Distinguish pipeline stages to diagnose without leaking secrets to clients:

| Failure stage | Symptom in tests | Common causes | Remediation |
| --- | --- | --- | --- |
| Missing header | Parser finds no `X-Key-Id`. | Gateway stripped header; client used another carrier. | Agree on carrier/profile; test hop-by-hop. |
| Duplicate field | Two `X-Key-Id` lines or differing case. | HTTP library sent header twice; proxy merged values. | Reject duplicates at ingress; fix client to send one value. |
| Invalid Key ID format | Regex or canonical Base64URL fails. | `=` padding, wrong prefix, Unicode, percent-encoding. | Use provisioned format verbatim; never auto-fix in verifier. |
| Valid format, lookup miss | Key ID passes grammar but no registry record exists. | Staging client calling prod, unissued key, typo, wrong namespace. | Check provisioning/scope; never fall back to another key. |
| Wrong record looked up | Two Key IDs differing only in case return the same row. | Case-insensitive DB collation or misconfigured index. | Use binary/exact index; add case-sensitivity regression test. |
| Key revoked/expired | Secret still exists and HMAC may compute, but policy rejects. | Unsynchronized rotation/sunset; client using old key. | Switch to new key, propagate state, never relax revocation to "save" requests. |
| Signature version mismatch | `X-Signature-Version` outside allowlist. | Client/server picked different canonical schemas or attempted algorithm change. | Clear version negotiation/provisioning; no downgrade. |
| HMAC mismatch | Key ID lookup matches, but expected MAC differs. | Client used secret of another ID, mismatched method/path/query/headers/body, confused Base64 vs. raw secret bytes. | Compare canonical bytes using a **test-secret fixture**; verify ID/secret pairing, UTF-8, and body snapshot. |
| Proxy/gateway rewrite | Client signed target A, server verifies target B. | URI/query rewrite, header normalization, decompression. | Establish trusted verification boundary and preserve canonical inputs consistently. |
| Valid MAC, invalid timestamp | Request too old or too far ahead of server. | Clock drift, retry reusing old timestamp. | Sync UTC, re-sign retries with a fresh timestamp. |
| Valid MAC, nonce claimed | Replayed request or client reused nonce. | SDK failed to generate fresh nonce per attempt; retries kept old signature. | Fresh nonce and signature per retry while keeping business idempotency key unchanged. |
| Valid MAC, unauthorized | Authentication succeeds, action forbidden. | Credential lacks route/resource scope. | Keep authorization separate; never "unlock" permissions by swapping Key IDs. |

### Debugging with Golden Fixtures Instead of Logging Secrets

When client and server disagree on signatures, use a **non-sensitive test dataset** containing:

```text
signatureProfile = "hmac-keyid-v1"
keyId            = "kid_<valid test ID>"
testSecretHex    = "..."                     # test fixture only
method           = "POST"
trustedAudience  = "https://api.example.test"
rawTarget        = "/v1/orders?draft=false"
signedHeaders    = {Content-Type, X-Key-Id, X-Signature-Version, X-Timestamp, X-Nonce}
bodyBytesHex     = "..."                     # exact bytes of test payload
canonicalBytesHex= "..."
expectedHmacHex  = "..."
```

If an **independent HMAC-SHA256 test vector** passes while the HTTP fixture still fails, inspect **canonical bytes one by one** (LF, charset, value casing, query encoding, body SHA-256) before doubting `Mac.init`. Use **test secrets only**—never log customer payloads or production secrets for debugging.

## 15. Test Matrix for Key ID Format and Credential Selection

To separate **format**, **lookup**, **HMAC**, and **authorization** failures, design tests asserting expected outcomes at **each layer**:

| Test case | Expected result |
| --- | --- |
| Key ID generated from 16 random bytes. | Starts with `kid_`, 26 ASCII chars long, canonical Base64URL decodes to 16 bytes. |
| Thousands of Key IDs generated in test. | Zero duplicate IDs in sample; **production also enforces unique constraint**. |
| Mock RNG collides twice on the same ID. | Registry **never overwrites existing record**, retries a new ID or errors out. |
| Key ID with uppercase `KID_` prefix. | Reject format; do not lowercase to rescue. |
| Opaque part has `+`, `/`, or `=`. | Reject format; do not fall back to standard Base64. |
| Opaque part has 21 or 23 characters. | Reject length. |
| 22 Base64URL chars with noncanonical pad bits. | Reject when decode/re-encode round-trip differs. |
| Key ID contains U+00E9, emoji, internal space, or newline. | Reject per ASCII/header grammar; never normalize Unicode. |
| Key ID is literal `null` or header is missing. | Reject; do not use a default credential. |
| HTTP adapter sees single `X-Key-Id` with valid edge OWS. | Strip OWS per contract then validate canonical value; never alter opaque part. |
| Two `X-Key-Id` headers with same value but differing header-name case. | Reject duplicate. |
| Two `X-Key-Id` headers with different values. | Reject duplicate; do not pick first/last. |
| Request sends `Authorization: HMAC ...` when profile mandates `X-Key-Id`. | Reject missing carrier; do not auto-guess protocol. |
| Well-formed Key ID never provisioned. | Exact lookup miss; authentication fails. |
| Two Key IDs differing only by case. | Registry distinguishes both; test binary DB collation. |
| Old Key ID revoked while client still holds secret. | Reject per policy; return no verified identity. |
| Key ID `notBefore` is in the future. | Reject credential status. |
| Key ID expired despite mathematically valid HMAC. | Reject credential status. |
| Valid active Key ID used against different service audience. | Reject scope; deny secret reuse across services. |
| Valid Key ID used on disallowed route/target. | Reject scope and/or canonical MAC mismatch. |
| Valid Key ID with signature version outside allowlist. | Reject; no fallback. |
| Swapping `X-Key-Id` to new ID while keeping old MAC. | Reject; Key ID is a signed canonical field and looks up a different secret. |
| Matching Key ID, secret, and all signed bytes. | HMAC PASS; proceed to timestamp, replay, authorization. |
| Valid Key ID, client uses Base64 **text bytes** of secret instead of decoded bytes. | HMAC mismatch. |
| Valid Key ID, signature altered at first or last byte. | Reject via `MessageDigest.isEqual` over full-length MAC bytes. |
| Signature header null, empty, 63 hex chars, or Base64 when hex expected. | Reject signature encoding; valid Key ID alone is insufficient. |
| Client mutates method, query, or body while keeping Key ID/signature. | Reject via canonical mismatch/policy. |
| Same signed request resent with reused nonce. | HMAC may match, but **replay cache rejects**. |
| HTTP retry generates fresh nonce/timestamp for same business operation. | HMAC/replay can PASS; separate idempotency key prevents duplicate orders. |
| Key rotation: K1/ID1 and K2/ID2 share principal. | Each ID looks up its own secret; server maps same `merchant-a` principal on auth PASS. |
| Old key revoked, new key active. | ID1 FAIL, ID2 can PASS; never try K2 for a request claiming ID1. |
| Stale credential cache has not received revocation. | Tests catch state discrepancy and enforce propagation/fail-closed policy. |
| Gateway lowercases `X-Key-Id` value. | Format or exact lookup/HMAC rejects; E2E test pinpoints offending hop. |
| HTTP/2 lowercases header name to `x-key-id`. | Adapter reads value case-insensitively by field name. |
| Request carries Internet-asserted `X-Verified-Principal`. | Header grants no identity; only verified credential mapping is trusted. |
| Flood of unknown Key IDs. | Rate limiting/lookup protection; no full-secret scan or key-detail leak. |
| Client signs sensitive body; logger writes full secret/expected MAC. | Security test catches leak and mandates redaction. |
| Valid MAC, yet principal lacks permission to update another tenant's order. | **Authentication PASS, authorization FAIL**. |

### Small Grammar Unit Test

In Java 17 unit tests, using the example class:

```java
import java.security.SecureRandom;

String issued = KeyIdFormatHmacDemo.issueKeyId(new SecureRandom());
assert KeyIdFormatHmacDemo.isCanonicalKeyId(issued);
assert issued.startsWith("kid_");
assert issued.length() == 26;

assert !KeyIdFormatHmacDemo.isCanonicalKeyId(null);
assert !KeyIdFormatHmacDemo.isCanonicalKeyId("");
assert !KeyIdFormatHmacDemo.isCanonicalKeyId("null");
assert !KeyIdFormatHmacDemo.isCanonicalKeyId("KID_" + issued.substring(4));
assert !KeyIdFormatHmacDemo.isCanonicalKeyId(issued + "=");
assert !KeyIdFormatHmacDemo.isCanonicalKeyId(
        "kid_AAAAAAAAAAAAAAAAAAAAA");
```

When running Java with `assert`, enable assertions via `-ea` or use JUnit/an assertion framework. **Format assertions do not replace integration tests** checking credential DB binary collation, registry uniqueness, proxy duplicate-header handling, canonical HMAC bytes, and distributed replay caches.

## 16. Practice Exercises

### Exercise 1 — Choosing a Key ID Grammar

Analyze three formats:

```text
A = "merchant_42_2026_11"
B = "kid_" + Base64URL(noPadding, 16 random bytes)
C = unbounded user-controlled string from HTTP request
```

Compare length, alphabet, readability, metadata leakage, uniqueness, normalization risks, and lookup capability. Explain why C must never be accepted as a Key ID format; for A, describe how to prohibit parsing the ID into roles/permissions; for B, write both a regex validator **and** a canonical Base64URL round-trip check.

### Exercise 2 — Case-Sensitive Lookup

Create two key strings differing only in letter case within the opaque section and store them as two records in your test environment. Inspect how Java's `HashMap` and your database handle them. If the database uses a case-insensitive collation, describe how to fix the column/index so **one Key ID maps to exactly one record**.

### Exercise 3 — Well-Formed Key ID That Does Not Exist

Generate a 26-character ID matching the profile **without registering it**. Send a request carrying this ID and an arbitrary signature. Write out the steps the server must execute and explain why passing regex is not authentication PASS, as well as why the verifier **must not try all shared secrets** when lookup finds no record.

### Exercise 4 — Key Rotation

Provision `ID1/K1` and `ID2/K2` for the same principal. Sign request R1 with ID1/K1 and R2 with ID2/K2, then revoke ID1. Verify:

- New R2 authenticates via exact record ID2.
- New requests using ID1/K1 are rejected per revoked state.
- The server does not silently remap ID1 to secret K2 or fall back on MAC mismatch.
- A retry of the same logical order/payment across rotation still needs **idempotency** keyed by principal, not Key ID.

### Exercise 5 — Tampering and Canonical Bytes

Take a golden fixture with a test secret and valid Key ID. Change exactly **one character** in `X-Key-Id` without changing the MAC and observe HMAC verification fail. Try mutating `Content-Type`, path/query, nonce, or body to demonstrate Key ID is just **one** among several signed fields.

### Exercise 6 — Gateway/Header Differential

Have a client send two `X-Key-Id` lines with the same name in different casing. Use both HTTP/1.1 and HTTP/2 in a test environment and observe how the gateway/backend handles duplicates. Design an **early rejection step right at ingress while individual field lines are still visible**, rather than relying on a backend `Map<String,String>` that has already lost that information.

### Exercise 7 — Credential Enumeration and Safe Errors

Send a well-formed non-existent Key ID, an existing revoked Key ID, and an active Key ID with a bad MAC. Compare **public responses** and internal metrics. Propose ways to throttle enumeration/rate-limit without turning unknown Key IDs into a default credential or skipping validation/HMAC.

### Exercise 8 — Enforcing HTTPS + Replay + Authorization

A client with a valid credential sends a POST creating an order for another merchant, using a fresh nonce and valid MAC. Explain why:

1. Key ID lookup and HMAC can succeed.
2. Timestamp/nonce can pass.
3. Authorization based on verified principal and merchant ownership still denies the request.
4. HTTPS remains necessary to protect secrets/sessions and prevent eavesdropping or unintended replay.

## 17. Key ID Format Implementation Checklist

- [ ] Define **one explicit Key ID grammar** with a version/migration policy; never assume all HMAC APIs share a format.
- [ ] Specify exact **prefix, alphabet, length, case-sensitivity, and canonical encoding**; in this example `kid_` + 22 Base64URL chars from 16 bytes.
- [ ] Validate Base64URL via **16-byte decode + unpadded re-encode round-trip**, not regex alone.
- [ ] Key IDs are **issued and registered by a provisioning authority**; clients never invent unregistered IDs and treat them as valid credentials.
- [ ] Key ID is a **public opaque identifier**, embedding no raw shared secrets, tokens, passwords, or PII; secrets are provisioned/isolated separately.
- [ ] Shared HMAC secrets are fetched from the **server-side credential registry/secret manager**; never use `keyId.getBytes()` as a secret.
- [ ] Credential store enforces **unique exact key lookup** and case-sensitive collation/indexing; no prefix matching, lowercasing, URL-decoding, or brute-force secret scanning.
- [ ] Key ID is included in the **signed canonical request**, along with method, raw target, trusted audience, signed headers, timestamp/nonce, and body digest per contract.
- [ ] `X-Key-Id` or auth-param carrier has **exactly one published representation**; block duplicate, null, empty, or malformed headers before proxy/parser merging.
- [ ] Signature version is never inferred from user-controlled Key ID; the server enforces an algorithm and canonical schema **registry/allowlist**.
- [ ] Credential status (active/not-before/expiry/revoked), audience, tenant/service, route, and allowed versions are verified; valid format alone never authenticates.
- [ ] **Every new secret gets a new Key ID**; never reuse old IDs or swap secrets behind an ID without an explicit lifecycle policy.
- [ ] During rotation, enforce policy-bounded overlap, propagate revocations, invalidate credential caches, and retain required audit metadata.
- [ ] Principal/tenant/permissions come from the **verified credential mapping**, never inferred from Key ID prefixes or client-asserted headers.
- [ ] When comparing well-formed 32-byte MACs, use `MessageDigest.isEqual(expected, supplied)`, never `String.equals`.
- [ ] Timestamp falls within the time window and nonce is claimed **atomically in a shared replay store** with sufficient TTL; Key ID does not replace replay protection.
- [ ] Business idempotency (when needed) is scoped by verified principal and logical operation, never mixed into Key ID/nonce.
- [ ] Enforce request-size limits, rate limits, safe error mapping, and timeouts/fail-closed behavior for credential store, replay cache, and JCA provider.
- [ ] Gateway preserves **value casing** of Key ID and signed method/target/headers/body; prevent parser differentials across HTTP/1.1, HTTP/2, and HTTP/3.
- [ ] Trust gateway-verified metadata only over a protected channel; never trust client-asserted forwarded identity headers.
- [ ] Logs/traces redact secrets, expected MACs, full signatures, and sensitive bodies; restrict access to Key ID → principal mappings.
- [ ] Unit tests cover grammar, canonical Base64URL, and case sensitivity; integration tests cover DB uniqueness/collation, rotation, revocation, proxy rewrites, key enumeration, and negative HMAC cases.
- [ ] Still enforce HTTPS/TLS to authenticate the server and protect transport; HMAC authentication **does not replace resource-level authorization**.

## 18. Summary

**Key ID format** is the specification for a **public credential identifier** that enables the server to **select the right shared secret** when verifying an HMAC signature. In this lesson's illustrative profile, Key ID takes the form:

```text
kid_ + canonical Base64URL(no padding, 16 CSPRNG bytes)
```

The server must validate exact **prefix, length, alphabet, Base64URL canonical round-trip, and case-sensitivity**, then look up **one unique record** in an authoritative registry. Key ID must be a **signed field** of the canonical HTTP request, yet a syntactically valid string **carries neither a secret nor access privileges**.

**Key takeaway:** **Key ID selects the key, shared secret creates the HMAC, the verifier validates credential and request, and authorization decides permissions.** A safe Key ID format must be single-valued, bounded, and handled consistently from client through proxy to server; rotation issues new IDs for new keys, while timestamp/nonce, replay caches, and business idempotency address distinct risks that Key ID alone cannot solve.

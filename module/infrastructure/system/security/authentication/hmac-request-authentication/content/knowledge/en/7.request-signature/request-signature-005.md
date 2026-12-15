# Signature Prefix

> **Chapter:** Request signature  
> **Topic:** Prefixes (*prefix*) in HTTP request HMAC signature values: meaning, formatting, validation, version management, and common security pitfalls.  
> **Context:** HTTP request authentication using a shared secret and a canonical request containing method, URI, headers, or body per the signing contract. This lesson uses Java 17 and connects to timestamp/nonce replay protection, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. What Is a Signature Prefix?

When a client sends an HMAC authentication code in an HTTP header, APIs typically do not send raw binary MAC bytes directly. Instead, the client **encodes the MAC** into a string (such as hex or Base64URL) and may prepend a **prefix** before that string to indicate the format or signing protocol version.

Example illustrative contract:

```http
POST /v1/orders?mode=commit HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: jGQxAvUBWtpDx4qxKJiZ4Q
X-Request-Signature: hmac-sha256-v1=<64-lowercase-hex-chars>

{"orderId":"ORD-1024","amount":200000}
```

The `X-Request-Signature` field is defined as:

```text
signature-value = "hmac-sha256-v1=" + lowercase_hex(hmac_tag)
hmac_tag        = HMAC_SHA256(shared_secret, canonical_request_bytes)
```

Where:

- **`hmac-sha256-v1=`** is the *signature prefix*, a fixed ASCII string containing the algorithm/version identifier and the `=` delimiter.
- **The 64 lowercase hex characters following it** represent the full **32-byte** HMAC-SHA256 tag.
- **`X-Request-Signature`** is the header name chosen by the API contract; header name and prefix are two different concepts.
- **`X-Key-Id`** locates the secret per client and rotation policy; key ID is **not** a signature prefix.

These names and formats are **an example of a custom protocol**, not an HTTP format applied across all APIs. In another system, a prefix might look like `sha256=`, `v1=`, `HMAC-SHA256 `, or sit inside a more structured field. Never mix such formats unless the contract specifies it.

**Objective:** Learners need to know precisely what a prefix denotes, parse prefixes without letting the sender dictate the verification algorithm, bind versions to the canonical request and key policy, and write and test Java 17 code suitable as a verification core.

## 2. Why Is a Signature Prefix Needed?

Prefixes assist with **format description** and **protocol handling dispatch**, reducing ambiguity when multiple parties exchange signatures.

| Purpose | How a prefix helps | Limits to keep in mind |
| --- | --- | --- |
| Identifying tag type | `hmac-sha256-v1=` indicates lowercase hex of HMAC-SHA256 v1 follows | Does not prove the tag is valid |
| Identifying version | `v1=` distinguishes one signature structure from another | Version is only trustworthy when permitted by **server policy** and properly verified |
| Avoiding encoding confusion | Contract specifies 64 hex chars rather than 43-char Base64URL | Parser must check length, alphabet, and casing |
| Supporting protocol upgrades | Allows v1/v2 coexistence during controlled migration windows | Never accept old versions indefinitely; disallow arbitrary downgrade |
| Operational observability | Allows logging allowed protocol versions without logging the tag | Never log full signatures or secrets |

Key point: **a prefix is sender-asserted data**, which can be tampered with. If the server trusts the prefix and executes whatever algorithm the client requests, it introduces *algorithm confusion* or *downgrade* risks.

Example of a weak design:

```text
if signature startsWith("sha1="):
    verify_with_HMAC_SHA1(...)
else if signature startsWith("sha256="):
    verify_with_HMAC_SHA256(...)
else:
    accept_legacy_unsigned_request(...)   // VULNERABILITY
```

Even without a branch accepting unsigned requests, continuing to permit unapproved algorithms or legacy formats can break security policy. **The server contract** must decide which version a client/key/endpoint may use; the prefix is merely input checked **for conformance** against that contract.

## 3. Distinguishing Three Commonly Confused Prefixes

### 3.1 Prefix in the signature header value

Example:

```text
X-Request-Signature: hmac-sha256-v1=<hex-tag>
                         └── prefix ──┘  └─ tag ─┘
```

This is a *format prefix*, appearing **outside the binary HMAC output**. The verifier must strip the prefix per exact syntax and decode the hex tag into bytes for comparison.

Strip only the exact registered prefix. Never strip arbitrary text before `=` and try to guess the algorithm from tag length.

### 3.2 Domain/version prefix inside the canonical request

A protocol may also specify a **first line** inside the signed data:

```text
request-hmac-v1
orders-api-prod
POST
/v1/orders?mode=commit
...
```

`request-hmac-v1` is a version/context label **inside the bytes protected by HMAC**. It binds the tag to a specific contract; this also acts as protocol-level *domain separation* when defined consistently by both parties.

**The two prefixes are not synonymous:**

- `hmac-sha256-v1=` in the header helps the parser recognize the received signature format.
- `request-hmac-v1` in the canonical bytes becomes HMAC input; a party lacking the secret cannot forge a valid tag for modified canonical bytes.

A label inside the canonical request does not replace checking audience, key, path, or authorization. Whenever keys are reused across protocols (which should be avoided in practice), domain separation becomes even more critical to restrict cross-context tag replay.

### 3.3 A signature prefix is not a credential, secret, or key ID

| Field | Role | Who may know it? |
| --- | --- | --- |
| Prefix like `hmac-sha256-v1=` | Signature format/version | Public |
| `X-Key-Id: key-2026-11` | Locate permitted secret version | Usually public in request |
| Shared secret | Key used to compute HMAC | Only authorized parties |
| MAC/tag | Verification code computed from secret and canonical bytes | Transmissible via HTTP header; avoid broad logging |
| Timestamp and nonce | Anti-replay context | Transmissible publicly, **must be signed** |

Never treat a prefix as a secret token. HMAC provides secret-based authentication; the prefix only describes presentation and verification contract selection.

## 4. Defining a Strict Prefix Contract

An API should clearly document **grammar**, encoding, canonical request construction, algorithm, key policy, and rejection rules. Suppose endpoint `POST /v1/orders` permits exclusively the `HMAC-SHA256 v1` profile.

### 4.1 Signature header grammar

Contract example:

```text
HEADER_NAME  = "X-Request-Signature"
PREFIX       = "hmac-sha256-v1="
TAG_ENCODING = 64 lowercase hex chars [0-9a-f]
VALUE        = PREFIX + TAG_ENCODING
TAG_BYTES    = 32
```

Decisions to document explicitly:

1. **Header name** is case-insensitive per HTTP rules; **prefix value** is matched **character-for-character** per contract.
2. Accept only **one** signature header value. Reject duplicate headers, comma-merged list values, or ambiguous formats prior to verification.
3. Disallow internal whitespace, extra `=` signs, characters outside `[0-9a-f]`, oversized strings, newlines, or trailing data after the tag. If a framework normalizes optional whitespace at the HTTP boundary, stay consistent on that rule; never `trim()` arbitrarily across multiple layers.
4. Permit only **lowercase hex**. If Base64URL is needed, specify it as **a separate profile** with exact alphabet, padding, and length rather than accepting both by guessing.
5. Reject truncated tags if the protocol mandates a full tag; reject unknown prefixes.

**Syntax note:** `<64-lowercase-hex-chars>` in the HTTP example is a placeholder, not a verifiable signature. An actual signature must contain exactly 64 hex characters corresponding to a 32-byte tag.

### 4.2 Signed bytes contract

For the `hmac-sha256-v1=` prefix to have meaning, both sides must know which data HMAC signs. Example:

```text
canonical-v1 = UTF8(
    "request-hmac-v1" + LF +
    "orders-api-prod" + LF +
    METHOD + LF +
    RAW_TARGET + LF +
    CONTENT_TYPE + LF +
    CLIENT_ID + LF +
    KEY_ID + LF +
    TIMESTAMP + LF +
    NONCE + LF +
    BODY_SHA256_HEX
)
```

Where:

- `METHOD` is the HTTP method per contract, e.g., `POST`.
- `RAW_TARGET` is path plus query at **the trusted verification boundary**, e.g., `/v1/orders?mode=commit`; percent-encoding, path, and duplicate query rules must be clearly defined.
- `CONTENT_TYPE` in the example is fixed to `application/json`; supporting additional types requires exact rules.
- `CLIENT_ID`, `KEY_ID`, and audience bind the request to the proper key/policy; never treat client-claimed values as authenticated before the MAC matches.
- `TIMESTAMP` and `NONCE` reside in the signed data to be checked against replay.
- `BODY_SHA256_HEX` is the lowercase hex SHA-256 of the **actually received body bytes** per contract, not the hash of parsed and re-serialized JSON.

The string uses LF byte `0x0A` between lines and **no** trailing LF. Fields must be restricted to valid characters; if they contain CR/LF they must not break line structure. Other headers/metadata affecting routing, tenant, encoding, or business logic must also be signed or reliably bound at the gateway.

Final formula:

```text
tag_bytes = HMAC_SHA256(shared_secret, canonical-v1)
signature_header = "hmac-sha256-v1=" + lowercase_hex(tag_bytes)
```

HMAC cannot infer which HTTP method, URI, query, or headers must be signed; the **canonical contract** determines that.

### 4.3 Safely binding prefix to version

Suppose the system supports an upgrade path. Never let the client pick v2 simply by sending a v2 prefix; the server must check:

```text
(clientId, keyId, audience, endpoint)
    -> allowed signing profiles
    -> allowed canonical format
    -> allowed MAC algorithm
    -> active key for that profile
```

After selecting/validating the profile, MAC verification must use the canonical bytes **carrying the matching version label**. If a new profile alters the algorithm, encoding, or signed fields, publish a new version and test vector suite. Isolate secrets by protocol/audience whenever feasible.

Changing the prefix `hmac-sha256-v1=` to `hmac-sha256-v2=` does not create a v2 signature: the server must have a v2 specification and enforce key policy; differing v2 canonical bytes must be re-signed. Never silently accept v1 when v2 verification fails.

## 5. Signature Prefix Verification Workflow

```mermaid
flowchart TD
    A["HTTP request reaches verifier"] --> B{"Single signature header, valid structure?"}
    B -->|No| R["Reject"]
    B -->|Yes| C["Resolve allowed profile from endpoint / client / key policy"]
    C --> D{"Prefix and encoding match profile?"}
    D -->|No| R
    D -->|Yes| E["Decode tag into bytes, validate length"]
    E --> F["Build version-specific canonical request"]
    F --> G["Look up active key"]
    G --> H["HMAC-SHA256 with that key"]
    H --> I{"Compare tag bytes"}
    I -->|Mismatch| R
    I -->|Match| J{"Is signed timestamp still valid?"}
    J -->|No| R
    J -->|Yes| K["Atomically claim signed nonce"]
    K --> L{"Nonce fresh and store healthy?"}
    L -->|"Duplicate / store error"| R
    L -->|Yes| M["Check authorization"]
    M --> N["Execute business logic and idempotency"]
```

**Safe ordering invariants:** malformed prefixes must be rejected; the key must belong to the proper client/endpoint; the MAC must match; timestamp/nonce must be signed and verified; authorization belongs to a subsequent layer. Checking format before vs. after key lookup can be optimized per architecture, yet no request may proceed to business execution if any mandatory check fails.

### 5.1 Common parsing errors

| Incoming input | Issue | Outcome under example contract |
| --- | --- | --- |
| `hmac-sha256-v1=<64hex>` | Valid prefix, valid alphabet/length | Proceed to MAC check; not yet valid |
| `<64hex>` | Missing prefix | Reject |
| `HMAC-SHA256-V1=<64hex>` | Wrong casing | Reject |
| `hmac-sha256-v2=<64hex>` | Version not permitted by endpoint | Reject |
| `hmac-sha1-v1=<40hex>` | Disallowed algorithm | Reject |
| `hmac-sha256-v1=<63hex>` | Tag short by one char | Reject |
| `hmac-sha256-v1=<64HEX>` | Uppercase hex violates profile | Reject |
| `hmac-sha256-v1=<64hex>, hmac-sha256-v1=<64hex>` | Merged/multi-value header | Reject |
| `hmac-sha256-v1= <64hex>` | Extra whitespace in value | Reject |
| `hmac-sha256-v1=<64hex>extra` | Trailing data after tag | Reject |
| Two `X-Request-Signature` headers | Ambiguity that may vary by parser | Reject before parsing tag |

In the table, character groups inside `<...>` illustrate size and shape only, not real tags. Do not use partial-matching regex like `find()` over strings with arbitrary prefixes/suffixes; require a **full-string match**.

## 6. Java 17 Example: Signing, Parsing, and Verifying Prefixes

The example focuses on `Signature prefix`; it uses **a single profile**, with no algorithm fallback. Each signing call uses a fresh `Mac` instance. The tag is lowercase hex-encoded and parsed back into bytes before comparison.

Save the code below as `SignaturePrefixDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignaturePrefixDemo {
    private static final String PREFIX = "hmac-sha256-v1=";
    private static final String MAC_ALGORITHM = "HmacSHA256";
    private static final String HASH_ALGORITHM = "SHA-256";
    private static final String AUDIENCE = "orders-api-prod";
    private static final int TAG_SIZE = 32;
    private static final int TAG_HEX_LENGTH = TAG_SIZE * 2;

    private SignaturePrefixDemo() {}

    private static byte[] canonicalBytes(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody)
            throws GeneralSecurityException {

        // Minimal example: restrict fields per contract.
        // Production must also enforce duplicate headers, size limits,
        // percent-encoding, query, body encoding, and trust boundary.
        if (!"POST".equals(method)
                || !"application/json".equals(contentType)
                || rawBody == null) {
            throw new IllegalArgumentException("Invalid contract");
        }

        for (String field : new String[] {
                method, rawTarget, contentType, clientId, keyId,
                timestamp, nonce }) {
            if (field == null || field.contains("\r")
                    || field.contains("\n")) {
                throw new IllegalArgumentException("Invalid signed field");
            }
        }

        String bodyDigest = HexFormat.of().formatHex(
                MessageDigest.getInstance(HASH_ALGORITHM)
                        .digest(rawBody));

        String canonical = String.join("\n",
                "request-hmac-v1",
                AUDIENCE,
                method,
                rawTarget,
                contentType,
                clientId,
                keyId,
                timestamp,
                nonce,
                bodyDigest);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(message);
    }

    private static String sign(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        byte[] tag = hmac(secret, canonical);
        return PREFIX + HexFormat.of().formatHex(tag);
    }

    private static boolean validSignatureFormat(String value) {
        if (value == null
                || value.length() != PREFIX.length() + TAG_HEX_LENGTH
                || !value.startsWith(PREFIX)) {
            return false;
        }

        // Contract accepts only lowercase hex, exact 64 chars.
        for (int i = PREFIX.length(); i < value.length(); i++) {
            char c = value.charAt(i);
            if (!((c >= '0' && c <= '9')
                    || (c >= 'a' && c <= 'f'))) {
                return false;
            }
        }
        return true;
    }

    private static boolean verify(
            byte[] secret, byte[] canonical, String headerValue)
            throws GeneralSecurityException {
        if (!validSignatureFormat(headerValue)) return false;

        String hex = headerValue.substring(PREFIX.length());
        byte[] supplied = HexFormat.of().parseHex(hex);
        byte[] expected = hmac(secret, canonical);

        // Compare tag bytes; avoid hand-rolled early-exit loops.
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        byte[] demoSecret = new byte[32];
        new SecureRandom().nextBytes(demoSecret);

        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp =
                Long.toString(Instant.now().getEpochSecond());

        byte[] body = (
                "{\"orderId\":\"ORD-1024\",\"amount\":200000}"
        ).getBytes(StandardCharsets.UTF_8);

        byte[] canonical = canonicalBytes(
                "POST", "/v1/orders?mode=commit",
                "application/json", "partner-01",
                "key-2026-11", timestamp, nonce, body);

        String signatureHeader = sign(demoSecret, canonical);

        System.out.println("Original valid: "
                + verify(demoSecret, canonical, signatureHeader));
        System.out.println("No prefix valid: "
                + verify(demoSecret, canonical,
                        signatureHeader.substring(PREFIX.length())));
        System.out.println("Wrong prefix valid: "
                + verify(demoSecret, canonical,
                        signatureHeader.replace(PREFIX,
                                "hmac-sha1-v1=")));

        byte[] changed = canonicalBytes(
                "POST", "/v1/orders?mode=preview",
                "application/json", "partner-01",
                "key-2026-11", timestamp, nonce, body);
        System.out.println("Tampered target valid: "
                + verify(demoSecret, changed, signatureHeader));

        // HMAC alone: re-sending exact request still has valid MAC.
        System.out.println("Exact replay MAC valid: "
                + verify(demoSecret, canonical, signatureHeader));
    }
}
```

Run with JDK 17:

```bash
javac SignaturePrefixDemo.java
java SignaturePrefixDemo
```

Expected output:

```text
Original valid: true
No prefix valid: false
Wrong prefix valid: false
Tampered target valid: false
Exact replay MAC valid: true
```

Interpretation:

- **Original valid:** Prefix is syntactically valid, tag matches key and canonical bytes.
- **No prefix / Wrong prefix:** Even if the tag portion is the valid original tag, the header value violates the profile and is rejected immediately.
- **Tampered target:** Changing the query alters canonical bytes, so the old tag is no longer valid.
- **Exact replay MAC valid:** HMAC does not know whether the request was used earlier. Timestamp and a nonce store must be added.

**Limitations of the example:** `demoSecret` is for testing only; a real application must fetch the active secret for the client/key ID. `verify` processes only a **single** header value already checked for uniqueness by the HTTP adapter; it does not detect duplicate headers, validate timestamp/nonce, prevent replay, enforce authorization, or normalize proxies. In production, downstream processing must consume the exact verified body/target.

### 6.1 Why avoid equals or loose parsing?

Do not use:

```java
// Wrong: checks only prefix, skips tag.
if (signatureHeader.startsWith("hmac-sha256-v1=")) {
    allowRequest();
}

// Wrong: strips any prefix and compares tag.
String rawTag = signatureHeader.substring(
        signatureHeader.indexOf('=') + 1);
```

A prefix is not authentication proof; the MAC must be recomputed using the secret. Hex encoding is merely a presentation layer; parse strictly and compare bytes with an appropriate API like `MessageDigest.isEqual`. Never write a custom comparison loop that returns early on the first mismatched byte, as it can leak timing differences.

### 6.2 Distinguishing format errors from MAC mismatches

A request with a malformed prefix can be blocked **before** spending HMAC resources, though public responses must not leak too many authentication details. Standardize external errors as `401 Unauthorized` or `400 Bad Request` per API contract; log internal reason codes: `SIGNATURE_FORMAT_INVALID`, `SIGNING_PROFILE_NOT_ALLOWED`, `KEY_NOT_FOUND`, `MAC_MISMATCH`, `REPLAY_DETECTED`, or `REPLAY_STORE_UNAVAILABLE`.

Never log shared secrets, expected tags, full received tags, or sensitive bodies for debugging. Controlled logs may include client ID, key ID, selected profile, correlation ID, and processing duration.

## 7. Signature Prefix During Protocol Upgrades and Key Rotation

Two activities often happen around the same time yet differ in nature:

- **Key rotation:** replacing the secret, usually updating `X-Key-Id` at the same time; if the canonical format/algorithm does not change, the prefix can stay `hmac-sha256-v1=`.
- **Signature profile migration:** changing canonical request structure, tag encoding, or HMAC algorithm; usually requires a new version/prefix, time-bounded parallel acceptance policy, and test vectors.

| Scenario | Prefix | Key ID | What must be done? |
| --- | --- | --- | --- |
| Rotate secret while keeping HMAC-SHA256 v1 | Unchanged | Changed | Server looks up exact key ID, accepts only active keys |
| Migrate canonical v1 to v2 | Changes to v2 | May keep or change per policy | Re-sign v2 canonical bytes; disallow automatic fallback |
| Change hex to Base64URL | Should version format | May keep | Re-specify parser, length, alphabet, and test vectors |
| Change algorithm to HMAC-SHA3-256 | Needs new profile | Per policy | Choose allowed provider/algorithm and clear migration |
| Revoked key | Even with valid prefix | Old key | Reject authentication; prefix does not override key policy |

When supporting v1/v2 concurrently, never write "try every version, try every secret until a MAC matches." Fetch the **allowed** profiles/keys for the client and endpoint server-side, set explicit bounds, track sunset dates, and ensure the header format matches exactly one profile. Signatures generated under an old profile must never be silently reused under a new profile.

## 8. Prefixes, Anti-Replay, Proxy/Gateway, and Authorization

### 8.1 Prefix is not anti-replay

An attacker replaying an identical signed request with the same `hmac-sha256-v1=...` preserves a valid MAC. The prefix holds no "used" state and does not prove freshness.

You must **sign** timestamp and nonce, check freshness, and atomically claim a unique nonce in a shared replay store. With a ±300-second timestamp window, nonce TTL must cover the duration the request can remain acceptable (in the worst case nearly 600 seconds from earliest receipt), plus an appropriate margin.

If the replay store times out, returns an indeterminate state, or cannot persist nonces, **fail closed** before running business logic. A valid format/prefix check must never serve as an excuse to skip the replay gate.

### 8.2 Gateways can transform headers

Some architectures place the verifier at ingress; others verify in services behind a proxy. Both setups must align:

- The gateway **must not strip** the signature header or alter `hmac-sha256-v1=...` if downstream services still verify it.
- HTTP header names are case-insensitive per protocol; **header values** must be preserved strictly per profile rules. Never let proxies uppercase/lowercase the prefix to "normalize."
- Gateways may merge duplicate headers or translate HTTP/2 to HTTP/1.1; the verifier must reject multiple signatures or ambiguous headers rather than arbitrarily picking one value.
- Canonical requests can diverge due to path rewrites, query encoding, header rewrites, body compression, or URL decoding, even when the prefix remains identical. A valid prefix **does not prove** consistent canonical bytes.
- Headers like `X-Original-URI` and `X-Forwarded-*` must be sanitized/re-generated by a trusted proxy if used to build canonical requests; clients must never inject untrusted data into the verification context.

Test both direct-to-service and through-gateway paths, including HTTP/1.1 and HTTP/2, without logging secrets or raw signatures for comparison. Use fixed test vectors with test-only secrets isolated from production and controlled diagnostic digests.

### 8.3 Authentication does not equal authorization

A client knowing a valid secret can craft a valid prefix and valid HMAC for a request they are **not permitted** to execute, such as accessing another tenant's resources. Therefore, the verifier must pass only the authenticated identity to the authorization layer; the API must still check action, resource, tenant, quotas, and business policies.

For side-effecting operations like payment creation, a client can sign a new request with a fresh nonce for the same transaction. Add an **idempotency key** or transaction ID bound into the request and store outcomes durably to avoid double execution. HMAC/prefix and nonce do not by themselves guarantee exactly-once execution.

## 9. Signature Prefix Test Matrix

| Test case | Input | Expected |
| --- | --- | --- |
| Valid profile | Valid v1 prefix, full tag, valid key | Passes format and MAC; proceeds to timestamp/nonce |
| Missing header | Absent `X-Request-Signature` | Reject |
| Stripped prefix | Only 64 hex chars | Reject |
| Casing changed | `HMAC-SHA256-V1=...` | Reject per grammar |
| Missing `=` | `hmac-sha256-v1...` | Reject |
| Unknown version | `hmac-sha256-v9=...` | Reject |
| Downgrade | `hmac-sha1-v1=...` | Reject even if key exists |
| Uppercase hex | 64 chars `A-F/0-9` | Reject if contract allows lowercase only |
| Short/long tag | 63 or 65 hex chars | Reject |
| Invalid chars | Contains `g`, space, comma, or newline | Reject |
| Duplicate header | Two `X-Request-Signature` headers or merged header | Reject |
| Wrong tag | Valid prefix/length, wrong MAC | Reject authentication |
| Signed method/URI/body modified | Keep original tag | MAC fails |
| Swapped client/key ID | Disallowed key or different mapping | Reject key lookup or MAC |
| Version/algorithm mismatch | Client signs v1, server allows only v2 | Reject, no fallback |
| Verbatim replay | Valid tag/prefix, already-used nonce | Anti-replay rejects |
| Replay store failure | Cannot claim nonce | Fail closed, do not run business logic |
| Proxy protocol translation | HTTP/1.1 ↔ HTTP/2, preserves/translates headers | Prefix and canonical semantics hold; reject if ambiguous |
| Reverse proxy path rewrite | Client/server raw targets differ from contract | MAC fails or request rejected consistently |
| Valid signature, unauthorized | Client lacks permission on resource | Authorization denies |

### 9.1 Guided hands-on steps

**Step 1:** Change `PREFIX` in `SignaturePrefixDemo` to `sha256=`, keeping MAC as HMAC-SHA256. Observe that the signature has the same tag portion yet a **different complete header value**. Sender and receiver contracts must be updated together.

**Step 2:** Keep the v1 prefix but switch `HexFormat.of().formatHex(tag)` to Base64URL. Trace why the parser rejects it: it locked encoding and length to v1. To support it, create a new profile/version and test vectors.

**Step 3:** Add duplicate header checks in the HTTP adapter before calling `verify`. Test cases where the framework supplies a list of values or comma-merges them.

**Step 4:** Design a v2 profile that additionally signs header `X-Tenant-Id`. Verify that v1 prefix/headers are never permitted to verify v2, even when the client uses the same secret. Design a server-side allowed-profile mapping rather than reading arbitrary algorithms from the request.

**Step 5:** Add a timestamp window and atomic replay store. Resend the same request and observe: prefix and HMAC still pass, yet the nonce must be rejected on the second attempt.

## 10. Self-Check Questions

1. Is a prefix like `hmac-sha256-v1=` a secret, an HMAC tag, or merely protocol presentation?
2. Why should the server not use a client-sent prefix to dynamically pick arbitrary MAC algorithms?
3. What is the difference between the prefix in `X-Request-Signature` and the label `request-hmac-v1` inside canonical bytes?
4. For a full 32-byte HMAC-SHA256 tag, why does hex encoding require exactly 64 characters?
5. If a client omits the prefix while keeping the exact same tag, why must the example contract reject it?
6. During key rotation, is it mandatory to change the signature prefix every time the secret changes?
7. If a gateway rewrites the path while keeping `X-Request-Signature` intact, why can the MAC mismatch?
8. Are a valid prefix and valid HMAC enough to stop verbatim request replay?
9. Why do duplicate signature headers or a parser taking only the first header create security risk?
10. After verifying prefix, HMAC, timestamp, and nonce, what permissions must the server still check?

**Key thing to remember:** A signature prefix is **part of the authentication code's transport format**, useful for profile identification and syntax checks; by itself it proves nothing about request validity. Keep the server in control of allowed algorithms/versions, parse prefix and tag strictly, bind version to the canonical request, verify MAC with the proper secret, and then enforce anti-replay and authorization independently.

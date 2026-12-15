# Compatibility testing during HMAC algorithm migration: secure across versions

## 1. Context and lesson objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to compute HMAC signatures for HTTP requests. Signed data is constructed into a **canonical request** per contract including HTTP method, URI/query, signed headers, and/or body digest. The verifier must validate the signature, prevent replay with timestamp/nonce, manage key lifecycle/rotation, handle proxies/gateways, and finally separate **authentication** from **authorization**.

Initially, a system may support only HMAC-SHA256. Later, the team wants to add HMAC-SHA512, change cryptographic providers, or retire an older algorithm. This need is **algorithm agility**: the ability to select, replace, and remove algorithms under **controlled policy**, never the ability for arbitrary requests to dictate an algorithm the server blindly trusts.

Transition challenges:

- Old clients only sign `HS256`, while new clients already support `HS512`.
- Some backend instances recognize `HS512`, while others have not yet updated.
- A gateway preserves the signature yet modifies the algorithm header or canonical target.
- The key registry has an ACTIVE key, yet the key's or endpoint's policy does not yet permit the new algorithm.
- Clients receive `401` and retry with a weaker algorithm, causing unwanted **downgrade**.
- A nonce already spent under the old algorithm gets accepted upon switching to the new algorithm.
- Both sides use the right algorithm yet differ in output encoding, signed headers, or canonical bytes.

**Compatibility testing in Algorithm agility** must prove two things simultaneously: **supported algorithm/version combinations work cleanly** and **disallowed combinations always fail safely**. Seeing one request return 200 is not enough; evidence must prove HMAC, timestamp/nonce, key policy, and authorization all ran.

Learning objectives:

1. Distinguish the axes of change: HMAC algorithm, canonicalization version, key version, and policy revision.
2. Define allowlists, algorithm codes, binding algorithms into signatures, and the **no-fallback** rule.
3. Build consumer–provider matrices and independent **known-answer vectors** for HMAC-SHA256/HMAC-SHA512.
4. Write Java/JUnit tests checking algorithms, canonical bytes, MAC lengths, encodings, and single-byte mutations.
5. Test migration, key rotation, replay, multi-instance behavior, proxies/gateways, Spring MVC/WebFlux, and 401/403 separation.
6. Design CI/CD gates, telemetry, and deadline-bound legacy retirement workflows.

> **Scope:** This lesson illustrates an internal HMAC contract using `HS256` and `HS512` as two allowlisted algorithm codes. These codes share spelling often seen in JWS, yet this is **not** a claim that the application implements JWS/JWT or inherits JWS rules. All canonical request details and header formats must be specified by the project's HTTP HMAC protocol.

## 2. What is algorithm agility, and what is it not?

**Algorithm agility** is the capacity to manage cryptographic algorithm lifecycles without rewriting the entire system, through an explicit policy and protocol layer:

```mermaid
flowchart TD
    A["HTTP request + declared alg/version"] --> B["Strict parse, check allowlist"]
    B --> C["Select one canonicalizer + algorithm"]
    C --> D["Lookup key version / trusted metadata"]
    D --> E{"Is alg permitted by key/client/route policy?"}
    E -- "No" --> R["Reject, no downgrade/fallback"]
    E -- "Yes" --> F["Build canonical bytes binding alg/version"]
    F --> G["Compute HMAC with matching key"]
    G --> H{"MAC bytes match?"}
    H -- "No" --> R
    H -- "Yes" --> I["Verify signed timestamp + atomic nonce"]
    I --> J{"Fresh and nonce unused?"}
    J -- "No" --> R
    J -- "Yes" --> K["Authentication from registry"]
    K --> L["Authorization by role/tenant/resource"]
```

A **non-agile** system hardcodes `Mac.getInstance("HmacSHA256")` everywhere, lacks policy versions and test vectors, and forces modifying every client whenever changing algorithms.

An **agile yet insecure** system trusts `X-Hmac-Alg` directly and lets clients select `none`, arbitrary algorithm names, or banned algorithms. That is **not** the desired outcome.

### 2.1. Four independent axes of change

| Axis | Example | What does it decide? |
| --- | --- | --- |
| **MAC algorithm** | `HS256` → `HS512` | HMAC primitive and MAC length |
| **Canonicalization version** | `HMAC-ALG-V1` → `HMAC-ALG-V2` | Which bytes are signed, field order/encoding |
| **Key version** | `client-A-key-3` → `client-A-key-4` | Which shared secret is fetched and ACTIVE/REVOKED state |
| **Policy/config revision** | `revision 117` → `118` | Which clients/endpoints may use which algorithm/key/version at verification time |

Changing algorithms **does not necessarily** change canonical format if the contract already contains a signed algorithm identifier. Rotating keys also **does not automatically** mean changing algorithms. Conversely, if the v1 format originally omitted binding the algorithm and policy cannot enforce it safely, a new protocol version **may be mandatory** when introducing agility.

### 2.2. Invariants that must survive upgrades

A request is accepted only when:

1. The parser identifies exactly **one** algorithm identifier in the allowlist.
2. Both algorithm identifier and protocol version are **bound in the signed data** or via an equivalently effective, tested binding mechanism.
3. The key version is valid, matches client/tenant/scope, and is **permitted by policy to use that algorithm**.
4. Client and server canonicalize the exact same bytes; the signature matches the algorithm's exact length/encoding.
5. MAC comparison operates on **byte arrays** safely, never short-circuiting custom string comparisons.
6. Timestamp/nonce are signed and anti-replay executes atomically.
7. `Authentication` derives from verified metadata; `Authorization` checks permissions independently.

If any condition is indeterminate due to dependency outage or metadata stale beyond policy, never **fail open** by letting another algorithm pass.

## 3. Defining an explicit HMAC algorithm contract

### 3.1. Concrete allowlist and JCA mapping

An illustrative algorithm registry:

| Wire code | JCA algorithm | Full digest/MAC | Lowercase hex output | Example status |
| --- | --- | --- | --- | --- |
| `HS256` | `HmacSHA256` | 32 bytes | 64 chars | ACTIVE |
| `HS512` | `HmacSHA512` | 64 bytes | 128 chars | ACTIVE or PREPARING |
| `none`, arbitrary string, unknown algorithm | None | Undefined | Unaccepted | **REJECT** |

`HmacSHA256` and `HmacSHA512` are standard names typically supported by Java JCA providers. Verify actual runtime providers and deployment policy; never construct algorithm names from raw HTTP headers passed straight into `Mac.getInstance(...)`.

**HMAC-SHA512 does not automatically improve every system's security** if shared secrets are weak, canonicalization is flawed, the nonce store is non-atomic, or permissions are overly broad. Select algorithms based on security policy and measured performance, not because "512" looks stronger.

### 3.2. HMAC keys are bytes, not algorithm names

These values differ:

```text
key bytes (hex) : 0b0b0b0b...
key text (UTF-8): "0b0b0b0b..."
```

In RFC 4231 test vectors, `0b` is **a repeated byte `0x0b`**, not the two characters `'0'` and `'b'`. Likewise, Base64 of a secret is a **transport/encoding representation**, not the secret bytes until decoded.

In production, shared secrets should be generated by a CSPRNG with adequate entropy, managed in a secret store/vault, scoped to the right client, and protected wherever MAC computation occurs. Never treat short human-chosen secrets as safe just because the algorithm uses SHA-512.

### 3.3. Never arbitrarily truncate MACs

Some HMAC protocols specify truncated MACs. However:

- Accept truncation only when **protocol version, length, and security policy** explicitly specify it.
- Never chop 32 bytes down to 16 bytes simply to support an old client.
- Never accept varying lengths via prefix matching.
- Never let a 32-byte `HS256` signature enter an `HS512` branch expecting 64 bytes.

In this lesson, the contract specifies **full-length HMAC**, i.e., `HS256 = 32 bytes` and `HS512 = 64 bytes`. When transmitted in lowercase hex, decoders must demand exactly **64 or 128 characters** respectively.

### 3.4. Body digest is distinct from HMAC algorithm

An HMAC request can use:

```text
bodyDigest = SHA-256(rawBodyBytes)
canonical = method + URI + signed headers + bodyDigest
signature = HMAC-SHA512(sharedSecret, UTF8(canonical))
```

This is **not contradictory**: SHA-256 of the body is a digest folding raw body bytes into canonical data, while HMAC-SHA512 is the outer MAC algorithm. Switching the body digest to SHA-512 as well introduces **another axis of contract change** requiring its own versioning and tests—never infer it from `HS512`.

## 4. Binding algorithm into the signature: preventing swaps

### 4.1. Algorithm header is only an untrusted selector

A request in the illustrative protocol:

```http
POST /internal/orders?include=items&tenant=t1 HTTP/1.1
Content-Type: application/json
X-Hmac-Alg: HS256
X-Hmac-Key-Id: test-key-01
X-Hmac-Timestamp: 2026-11-28T00:00:00Z
X-Hmac-Nonce: nonce-algo-001
X-Hmac-Signature: <hex-mac>

{"orderId":"ORD-1","amount":100}
```

`X-Hmac-Alg` comes from the client, so it is **untrusted** prior to MAC verification. It only selects **one allowlisted algorithm implementation**. If the header appears twice, violates format, or says `HS1024` or `none`, the verifier must reject; never take the first value or fall back to a default.

### 4.2. Algorithm identifier must be inside canonical bytes

Example `HMAC-ALG-V1` lines:

```text
HMAC-ALG-V1
POST
/internal/orders?include=items&tenant=t1
content-type:application/json
x-hmac-alg:HS256
x-hmac-key-id:test-key-01
x-hmac-nonce:nonce-algo-001
x-hmac-timestamp:2026-11-28T00:00:00Z
<sha256-of-raw-body-hex>
```

In this version, changing `x-hmac-alg:HS256` to `x-hmac-alg:HS512` **alters the canonical message**. Combined with key policy and MAC length, the server cannot accept a previously signed HMAC-SHA256 by swapping the alg label and switching to HMAC-SHA512.

Conceptually, the `HMAC-ALG-V1` prefix acts as a **domain separator** for the signing version. It avoids accidentally reusing identical byte sequences as another protocol's message, without replacing full checks on signed content.

**Never sign `X-Hmac-Signature` inside itself**, as it is the MAC output. The server must enforce a defined signed-header set; header lists must never be dictated by arbitrary client inputs to skip security-critical fields.

### 4.3. Why not "try every algorithm until one matches"?

Dangerous design:

```java
// DO NOT USE:
for (String candidate : List.of("HmacSHA512", "HmacSHA256")) {
    if (verifyWith(candidate, request)) {
        return authenticatedPrincipal;
    }
}
```

Trying algorithms sequentially ignores algorithm policy and can create downgrade paths, timing leaks, or acceptance of requests lacking algorithm binding. Correct order:

1. Parse selector **once** against allowlist and version contract.
2. Select **one** implementation with an immutable mapping.
3. Look up key metadata via the key ID selector and check permitted algorithms for key/client/route.
4. Verify MAC over canonical bytes **with bound alg/version**.
5. If signature fails, **reject** without trying any other algorithm/secret/version.

If a legacy protocol **lacks an algorithm header**, allow only a **single pre-defined choice per endpoint/client policy** during the migration window; never guess algorithms from attacker-controlled signature lengths.

## 5. Compatibility matrix: consumer, provider, and security policy

### 5.1. Defining participants in a migration

Suppose:

- **C1**: old SDK that only signs `HS256` and does not send `X-Hmac-Alg`.
- **C2**: new SDK that sends `X-Hmac-Alg`, defaults to `HS512`, and can sign `HS256` when policy explicitly allows.
- **S1**: old verifier understanding only the deployed legacy format.
- **S2**: new verifier understanding the new format with allowlists and route/client/key policies, plus scoped legacy support.
- **G0**: gateway preserving all contract fields/target/body verbatim.
- **G1**: gateway altering signed target/headers/body or stripping the alg header.

This is a **deployment compatibility model**, not an assumption that every old client can hit new endpoints.

### 5.2. Expected matrix

| Client | Verifier | Gateway/Policy | Expected |
| --- | --- | --- | --- |
| C1 legacy HS256 | S1 | G0 and key ACTIVE | PASS if HMAC/freshness/nonce/authorization all valid |
| C1 legacy HS256 | S2 | Legacy route within migration window | May PASS per approved policy |
| C1 legacy HS256 | S2 | Past legacy cutoff | **REJECT** |
| C2 HS512 | S2 | Alg/key/route all permit HS512, G0 | PASS if MAC, freshness, nonce, permissions valid |
| C2 HS512 | S1 | Does not support HS512 | **REJECT**; never force old server to guess alg |
| C2 explicit HS256 | S2 | Route/client permits HS256 | May PASS; **never as a fallback after 401** |
| C2 HS512 | S2 | Alg HS512 is `PREPARING` or forbidden | **REJECT** even if MAC is valid |
| C2 HS512 | S2 | G1 strips `X-Hmac-Alg` | **REJECT**, no default |
| C2 HS512 | S2 | G1 modifies raw body/path violating contract | **REJECT** signature |
| C2 HS512 | S2 | Key REVOKED or wrong tenant/scope | **REJECT**, never skip key policy |
| Any | S2 | Alg `none`/unknown/duplicate | **REJECT** before creating `Authentication` |

On S2, **legacy HS256** and **new explicit HS256** can have different canonical representations (e.g., legacy omits `x-hmac-alg`, new format includes it). Never assume "both use SHA-256" means their signatures match. Protocol format and algorithm must be tested as two independent axes.

### 5.3. A multi-dimensional matrix without blindly running every combination

Variables can include:

```text
client SDK version
× verifier version
× algorithm identifier
× canonicalization version
× key version + lifecycle state
× gateway profile
× timestamp/nonce state
× route/tenant/authority
```

Do not build an unmaintainable test explosion. Prioritize:

1. **Golden vectors** for every supported algorithm/version.
2. **Positive pairs** and **unsupported pairs** published in the compatibility contract.
3. **Security negative tests** (alg mismatch, downgrade, truncation, duplicate headers).
4. **Boundary cases** (cutoff time, rotation overlap, timestamp window edges).
5. **Representative gateway/HTTP profiles** covering transforms on signed bytes.
6. **Multi-instance tests** for shared nonce store and key/algorithm policy propagation.

## 6. Independent known-answer vectors for HMAC-SHA256 and HMAC-SHA512

### 6.1. Verify primitives before HTTP

The HMAC test vectors in **RFC 4231** provide examples for HMAC-SHA-256 and HMAC-SHA-512. Test case 1 uses:

```text
Key bytes (20 bytes) : 0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
Message bytes (UTF-8 / ASCII): Hi There
Message hex         : 4869205468657265
```

Expected MACs for this case:

```text
HMAC-SHA256:
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7

HMAC-SHA512:
87aa7cdea5ef619d4ff0b4241a1d6cb02379f4e2ce4ec2787ad0b30545e17cdedaa833b7d6b8a702038b274eaea3f4e4be9d914eeb61f1702e696c203a126854
```

These are **fixed expected literals** from a standard vector suite; never compute expected values using the signer function under test. They prove the JCA provider, key bytes, and algorithm operate properly on baseline inputs, yet **do not prove HTTP canonicalization is correct**.

### 6.2. JUnit 5 test for both algorithms

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacAlgorithmKnownAnswerTest {

    private static byte[] sign(
        String jcaAlgorithm, byte[] key, byte[] message
    ) throws Exception {
        Mac mac = Mac.getInstance(jcaAlgorithm);
        mac.init(new SecretKeySpec(key, jcaAlgorithm));
        return mac.doFinal(message);
    }

    @Test
    void rfc4231Case1_SHA256() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] data = "Hi There".getBytes(StandardCharsets.US_ASCII);
        assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7",
            HexFormat.of().formatHex(sign("HmacSHA256", key, data))
        );
    }

    @Test
    void rfc4231Case1_SHA512() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] data = "Hi There".getBytes(StandardCharsets.US_ASCII);
        assertEquals(
            "87aa7cdea5ef619d4ff0b4241a1d6cb02379f4e2ce4ec2787ad0b30545e17cdedaa833b7d6b8a702038b274eaea3f4e4be9d914eeb61f1702e696c203a126854",
            HexFormat.of().formatHex(sign("HmacSHA512", key, data))
        );
    }
}
```

`Mac` is a mutable cryptographic object; never share a non-thread-safe instance across HTTP requests. Acquire/create instances safely per provider guidance for each verification. Never use `new String(macBytes)` to represent binary MACs.

### 6.3. Testing byte conversions and encodings

Once case 1 passes, add cases for:

| Input / representation | Bug to catch |
| --- | --- |
| Hex key vs. UTF-8 text key | `"0b"` text differs from byte `0x0b` |
| Base64URL vs. standard Base64 | Different alphabet/padding |
| Upper/lowercase hex | Parser behavior must follow contract, not guess |
| Unicode / UTF-8 characters | Avoid relying on default platform charset |
| LF vs. CRLF, trailing LF | Canonical bytes change |
| Bytes containing `0x00` | Never treat messages as C-style strings |
| 32/64-byte arrays | Reject non-contract lengths |

Passing primitive HMAC with ASCII is just step one; it does not yet confirm JavaScript/Go/Java clients produce identical bytes from HTTP requests containing Unicode or complex queries.

## 7. One HTTP golden fixture for both algorithms

To separate **algorithm bugs** from **canonical HTTP representation bugs**, use an internal fixture sharing the **exact same body, method, URI, and key** while varying the alg header. Both expected MACs are computed independently with HMAC-SHA256 and HMAC-SHA512, never captured from the Java app under test.

### 7.1. Fixed fixture values

| Component | Exact value |
| --- | --- |
| Contract | `HMAC-ALG-V1` |
| Key text | `test-only-alg-agility-shared-secret-v1` (UTF-8) |
| Key ID | `test-key-01` |
| Method | `POST` |
| Raw target | `/internal/orders?include=items&tenant=t1` |
| Content-Type | `application/json` |
| Nonce | `nonce-algo-001` |
| Timestamp | `2026-11-28T00:00:00Z` |
| Body UTF-8 | `{"orderId":"ORD-1","amount":100}` |
| Body length | **32 bytes**, no BOM or trailing newline |
| Body digest | SHA-256 over raw bytes, lowercase hex |
| Canonical separator | `LF` (byte `0A`), no trailing LF |
| Signature encoding | Lowercase hex, full MAC |

Expected SHA-256 body digest:

```text
24b3a5af42846c4025baec29f9ed62eb269ee8ed1ac6be97402162add7712bd5
```

### 7.2. Canonical bytes for HS256

Exactly **9 lines**, joined by 8 LFs with no trailing LF:

```text
HMAC-ALG-V1
POST
/internal/orders?include=items&tenant=t1
content-type:application/json
x-hmac-alg:HS256
x-hmac-key-id:test-key-01
x-hmac-nonce:nonce-algo-001
x-hmac-timestamp:2026-11-28T00:00:00Z
24b3a5af42846c4025baec29f9ed62eb269ee8ed1ac6be97402162add7712bd5
```

In UTF-8, the canonical message is **262 bytes**, expected full HMAC-SHA256:

```text
9156eafe0d25883d5f8ffd70a1da950b034523e5ca13ed9e38d336b3613a8193
```

### 7.3. Canonical bytes for HS512

The canonical message remains **262 bytes**, with `x-hmac-alg:HS256` replaced **strictly** by `x-hmac-alg:HS512`; all other lines are unchanged. Expected full HMAC-SHA512:

```text
69aca205e03e88941f2aaaddaf353d74b60759d52fbe39ec628d42d4bfe3d891635bb8a22c594b5740c8cdc7b55253f45a00de89e588cfbc57a962335c2c32d4
```

**Fixture limitation:** Using the same test secret for both algorithms here is purely to **compare behavior in this lesson**. In production, when policy requires separate key material per algorithm/key version, each key gets its own secret and fresh golden vectors. Never embed real shared secrets in test resources.

### 7.4. Testing canonical bytes and HMAC in Java

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HttpAlgorithmCompatibilityVectorTest {

    private static final String KEY =
        "test-only-alg-agility-shared-secret-v1";
    private static final String RAW_BODY =
        "{\"orderId\":\"ORD-1\",\"amount\":100}";
    private static final String BODY_SHA256 =
        "24b3a5af42846c4025baec29f9ed62eb269ee8ed1ac6be97402162add7712bd5";

    private static String canonical(String alg) {
        return String.join("\n",
            "HMAC-ALG-V1",
            "POST",
            "/internal/orders?include=items&tenant=t1",
            "content-type:application/json",
            "x-hmac-alg:" + alg,
            "x-hmac-key-id:test-key-01",
            "x-hmac-nonce:nonce-algo-001",
            "x-hmac-timestamp:2026-11-28T00:00:00Z",
            BODY_SHA256
        );
    }

    private static String signHex(String alg, byte[] canonical)
        throws Exception {
        String jcaName = switch (alg) {
            case "HS256" -> "HmacSHA256";
            case "HS512" -> "HmacSHA512";
            default -> throw new IllegalArgumentException("Unsupported");
        };
        Mac mac = Mac.getInstance(jcaName);
        mac.init(new SecretKeySpec(
            KEY.getBytes(StandardCharsets.UTF_8), jcaName
        ));
        return HexFormat.of().formatHex(mac.doFinal(canonical));
    }

    @Test
    void bodyDigestIsIndependentOfMacAlgorithm() throws Exception {
        byte[] body = RAW_BODY.getBytes(StandardCharsets.UTF_8);
        assertEquals(32, body.length);
        String actual = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );
        assertEquals(BODY_SHA256, actual);
    }

    @Test
    void hs256CanonicalAndMacMatchKnownVector() throws Exception {
        byte[] bytes = canonical("HS256")
            .getBytes(StandardCharsets.UTF_8);
        assertEquals(262, bytes.length);
        assertEquals(
            "9156eafe0d25883d5f8ffd70a1da950b034523e5ca13ed9e38d336b3613a8193",
            signHex("HS256", bytes)
        );
    }

    @Test
    void hs512CanonicalAndMacMatchKnownVector() throws Exception {
        byte[] bytes = canonical("HS512")
            .getBytes(StandardCharsets.UTF_8);
        assertEquals(262, bytes.length);
        assertEquals(
            "69aca205e03e88941f2aaaddaf353d74b60759d52fbe39ec628d42d4bfe3d891635bb8a22c594b5740c8cdc7b55253f45a00de89e588cfbc57a962335c2c32d4",
            signHex("HS512", bytes)
        );
    }
}
```

This is a **fixture to understand and cross-check the contract**. In a real project, the most important test also **calls the application's actual canonicalizer** and checks `assertArrayEquals(expectedCanonicalBytes, actualCanonicalBytes)`. A test running only an inline `canonical(...)` helper written inside the test does not prove production code serializes signed headers/queries/bodies properly.

### 7.5. Single mutations that break the KAT

Test these mutations individually:

- Change `x-hmac-alg:HS256` to `x-hmac-alg:HS512` while keeping the HS256 signature.
- Add whitespace after `content-type:`.
- Reorder query `include=items&tenant=t1` to `tenant=t1&include=items` when the contract signs the raw query.
- Append a newline to the raw JSON body or reorder JSON fields.
- Change `nonce-algo-001` or timestamp while keeping the old MAC.

If a modified field belongs to signed bytes, the verifier must reject. If an **unsigned** header still influences tenant/authorization decisions, that is a contract design flaw to fix, not an excuse to "accept it for compatibility".

## 8. Java: implementing algorithm policy with an immutable allowlist

### 8.1. Enum managing algorithms instead of request strings

```java
import java.util.Arrays;
import java.util.Optional;

public enum HmacAlgorithm {
    HS256("HmacSHA256", 32),
    HS512("HmacSHA512", 64);

    private final String jcaName;
    private final int macLengthBytes;

    HmacAlgorithm(String jcaName, int macLengthBytes) {
        this.jcaName = jcaName;
        this.macLengthBytes = macLengthBytes;
    }

    public String jcaName() { return jcaName; }
    public int macLengthBytes() { return macLengthBytes; }

    public static Optional<HmacAlgorithm> fromWire(String raw) {
        return Arrays.stream(values())
            .filter(alg -> alg.name().equals(raw))
            .findFirst();
    }
}
```

In this example, `HS256` and `HS512` must match as **case-sensitive tokens**. Reject `hs256` or `HS256,HS512` unless the contract **explicitly defines otherwise**. Before calling `fromWire`, the HTTP parser must reject duplicate algorithm headers and unexpected lengths/formats.

### 8.2. Length-enforced verification primitive

```java
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacMacVerifier {

    boolean matches(
        HmacAlgorithm algorithm,
        byte[] sharedSecret,
        byte[] canonicalBytes,
        String signatureHex
    ) throws Exception {
        if (algorithm == null || sharedSecret == null ||
            sharedSecret.length == 0 || canonicalBytes == null ||
            signatureHex == null) {
            return false;
        }

        int expectedCharacters = algorithm.macLengthBytes() * 2;
        if (signatureHex.length() != expectedCharacters ||
            !signatureHex.matches("[0-9a-f]+")) {
            return false;
        }

        byte[] supplied = HexFormat.of().parseHex(signatureHex);
        Mac mac = Mac.getInstance(algorithm.jcaName());
        mac.init(new SecretKeySpec(
            sharedSecret, algorithm.jcaName()
        ));
        byte[] computed = mac.doFinal(canonicalBytes);
        return MessageDigest.isEqual(computed, supplied);
    }
}
```

This function covers only **MAC verification** and format; the application must still check key/algorithm policy, method/route, timestamp, nonce, canonicalization, and permissions. Never collapse every JCA/key-store `Exception` into `BadCredentialsException` returning 401: provider misconfiguration or an unavailable registry is a technical failure that must be classified properly and **fail closed**.

`MessageDigest.isEqual` mitigates risks from naive early-exit byte-array comparison loops. Rejecting wrong lengths early is permitted by contract; it **does not guarantee** the overall verifier timing reveals zero information about keys or algorithms.

### 8.3. Selector and policy backed by trusted key metadata

```java
// Pseudocode inside an HMAC authentication service; not a built-in
// Spring Security API.
HmacAlgorithm algorithm = HmacAlgorithm
    .fromWire(request.singleAlgorithmHeader())
    .orElseThrow(() -> invalidCredentials());

KeyMetadata key = keyRegistry.findByCandidateId(
    request.singleKeyIdHeader()
);
// Request Key ID is a selector, not yet a client identity.
keyPolicy.requireActive(key);
keyPolicy.requireAlgorithmAllowed(key, algorithm, routePolicy);
keyPolicy.requireClientAndTenantScope(key, routePolicy);

byte[] canonical = canonicalBuilder
    .forProtocolVersion(request.protocolVersion())
    .buildWithSignedAlgorithm(request, algorithm.name());

boolean ok = macVerifier.matches(
    algorithm, key.secretBytes(), canonical,
    request.singleSignatureHeader()
);
if (!ok) {
    throw invalidCredentials();
}

freshnessPolicy.verifySignedTimestamp(request.timestamp());
nonceStore.reserveAtomicallyOrReject(
    key.trustedClientRef(), request.nonce()
);
Authentication authenticated = principalFactory.fromRegistry(key);
// AuthorizationFilter/method security checks authorities afterward.
```

In production, a key version may carry **a set of allowed algorithms** or strictly one algorithm. If a key is permitted only `HS256`, a request claiming `HS512` must be rejected **even when** the client knows the secret and computes a valid HMAC-SHA512. This check is **security policy**, not just cryptographic correctness.

If the backend accepts legacy requests lacking `X-Hmac-Alg`, use a **dedicated** legacy branch with explicit route/client policy and deadline; never pass `null` through `orElse(HS256)` on every endpoint.

## 9. Negative tests: algorithm confusion and downgrade

### 9.1. Mutation matrix

| ID | Test input/configuration | Invariant and expected |
| --- | --- | --- |
| ALG-01 | Valid `HS256` format/MAC, permitted by policy | PASS to freshness/nonce |
| ALG-02 | Valid `HS512` format/MAC, permitted by policy | PASS to freshness/nonce |
| ALG-03 | Recognized `HS512`, yet route allows only `HS256` | **REJECT** even with valid MAC |
| ALG-04 | `HS256` disabled on new route | **REJECT** per policy |
| ALG-05 | `X-Hmac-Alg: none` | **REJECT**, no unsigned mode |
| ALG-06 | Unlisted `X-Hmac-Alg: HmacSHA1` | **REJECT**, caller cannot select raw JCA name |
| ALG-07 | Missing `X-Hmac-Alg` on new-format-only route | **REJECT**, no default |
| ALG-08 | Alg header appears twice, even with identical value | **REJECT** per single-value contract |
| ALG-09 | `HS256` changed to `HS512` while keeping HS256 MAC | **REJECT** via length/alg binding |
| ALG-10 | Only first 32 bytes of HS512 MAC | **REJECT** because length != 64 |
| ALG-11 | 63/65-character hex HS256 MAC | **REJECT** |
| ALG-12 | Valid MAC yet key policy forbids algorithm | **REJECT** |
| ALG-13 | Valid MAC yet key is REVOKED | **REJECT** |
| ALG-14 | Wrong signature, server tries another algorithm | **Never fall back** |
| ALG-15 | Alg selector with off-spec casing or control chars | **REJECT** or normalize *only* per explicit contract |
| ALG-16 | Mutate signed method/path/header/body keeping old MAC | **REJECT** |
| ALG-17 | Valid alg, nonce already spent under other alg for same client | **REJECT** if nonce scope is per-client |
| ALG-18 | Valid alg, valid HMAC, missing authority | **403**, not alg mismatch |
| ALG-19 | Valid MAC, provider/key registry fails before conclusion | **FAIL CLOSED**, classify 5xx per policy |
| ALG-20 | Gateway deletes/overwrites alg header | **REJECT** or blocked at edge |

Every negative test should verify **both HTTP status and internal cause**. A `401` caused by an expired timestamp does not prove a disallowed algorithm was rejected by policy.

### 9.2. Never infer algorithm from signature length

Wrong example:

```java
// DO NOT USE:
HmacAlgorithm alg = signatureHex.length() == 128
    ? HmacAlgorithm.HS512
    : HmacAlgorithm.HS256;
```

The signature string is untrusted input. An attacker can change its length to steer the server down a different branch. Select the algorithm from the **specified selector and policy**, then **validate the matching signature length**.

### 9.3. Algorithm substitution despite a valid shared secret

Possessing a shared secret **does not entitle** a client to pick any algorithm. For instance, a new endpoint requires HS512 and binds the tenant via the new version; a client holding the secret could compute a valid HMAC-SHA256 under another canonical form, yet must not bypass those rules.

Test:

1. Use a test secret with key registry metadata permitting only HS512.
2. Send a valid HS512 request: PASS if freshness and permissions match.
3. Send an HS256 request **validly signed with the exact same test secret**: REJECT due to algorithm policy, not bad MAC.
4. Send a bad HS512 signature: REJECT and **never** try HS256.
5. Send an HS512 signature with header altered to HS256: REJECT via binding/length.

Testing only case 4 misses the critical case of a **cryptographically correct** MAC that is **forbidden by policy**.

## 10. Key rotation and algorithm migration are two separate workflows

### 10.1. Planning key/algorithm states

A registry table may contain:

| Key version | Lifecycle | Allowed alg(s) | Client scope | Example usage |
| --- | --- | --- | --- | --- |
| `key-A1` | RETIRING | `HS256` | Client A | Legacy client during overlap |
| `key-A2` | ACTIVE | `HS512` | Client A | New SDK |
| `key-A3` | STAGED | `HS512` | Client A | Before effective time |
| `key-A0` | REVOKED | `HS256` | Client A | Disallowed |

This is an illustrative model. A system may separate keys per algorithm to reduce confusion and ease revocation, or allow the same key bytes during a short overlap per reviewed policy. **Sharing the same secret never permits skipping allowed-algorithm checks**, key state, or client scope.

### 10.2. Two deprecation clocks need not coincide

```text
T0: Server starts supporting HS512
T1: Client receives new key and new SDK
T2: Client A defaults to HS512
T3: Stop accepting HS256 on target route
T4: Revoke key A1 per key lifecycle policy
```

These milestones need not share the same date; specify explicitly:

- `algorithm_cutoff`: past this point the endpoint/client can no longer use the old algorithm.
- `key_accept_until`: past this point the old key is rejected, even if its algorithm stays supported on another route.
- `canonicalization_cutoff`: when the legacy byte-building version is retired.
- `policy_revision`: revision of policy currently enforced by gateway/verifier nodes.

Never revive a REVOKED key merely due to an algorithm rollback. Nor keep HS256 open indefinitely for one lagging client without risk assessment and explicit approval.

### 10.3. Key caches and provider caches can go stale

During rollout:

- Key metadata caches may still list `allowedAlg=HS256` after the control plane updated policy.
- Some verifier instances have the HS512 allowlist while others have not refreshed yet.
- A gateway might verify HMAC locally while the backend/policy enforces a different algorithm.

Compatibility tests must run **across each instance group/gateway profile**, confirming they enforce the right policy revision and reject banned keys/algorithms **within freshness guarantees**. Cache TTL is not a guarantee of instant revocation. If policy requires strict freshness and the registry is unreachable, fail closed.

## 11. Replay protection must remain continuous across both algorithms

### 11.1. A different MAC does not mean a fresh request

A client could take the exact same logical request, keep nonce N, and sign:

```text
Request A: HS256, nonce=N, MAC256
Request B: HS512, nonce=N, MAC512
```

The two MACs differ because both the algorithm and the `x-hmac-alg` line differ. If the nonce store partitions by `(client, algorithm, nonce)`, Request B looks "fresh" even though nonce N was already consumed.

Under a **verified-client** nonce scope policy:

```text
nonce namespace = (trustedClientRef, nonce)
```

both requests contend for the same reservation; once A succeeds, B must be rejected as `NONCE_REPLAY` within the freshness window. If the architecture intentionally scopes nonces per key/algorithm, document it in the threat model and test idempotency separately—never let it happen by accident during rollout.

### 11.2. Do not weaken verification ordering

Flow:

1. Parse and validate algorithm, key ID, timestamp, and nonce.
2. Look up key and enforce algorithm/key policy.
3. Compute MAC over canonical bytes binding alg/version.
4. Compare signature and check freshness.
5. **Atomically reserve nonce** under the trusted scope in a shared consistency domain.
6. Only upon success create `Authentication`.

**Never reserve a nonce from a bad-MAC request** if that lets attackers burn valid clients' nonces. **Never delete a nonce after 403 or business errors** to "make retries easier": a request that used credentials has still been seen. Business idempotency handles valid retries carrying fresh nonces for the same business effect.

### 11.3. Multi-instance replay tests

| Test case | Expected |
| --- | --- |
| HS256, nonce N accepted first time | PASS if permitted by policy |
| Re-send exact HS256 request | Reject `NONCE_REPLAY` |
| Newly signed HS512, same client/nonce N | Reject per client-scoped nonce policy |
| HS512, nonce N2 and matching key/alg | Can PASS |
| Concurrent nonce N3 to two backends | At most one atomic reservation succeeds |
| Nonce store timeout/failover lacking consistency | Fail closed or per published guarantee; never bypass |
| Key rotation between two requests | Does not reset nonce cache against policy |

Test against a real shared store (e.g., Redis `SET ... NX PX` with atomic expiry) or an equivalent consistency primitive; two objects sharing one in-JVM `ConcurrentHashMap` **do not prove** multi-instance anti-replay.

## 12. Spring Security Servlet and WebFlux: test the full security chain

### 12.1. Why isn't testing `Mac.doFinal` alone enough?

A primitive unit test still passes when:

- `SecurityFilterChain` skips the HMAC-protected route.
- The authentication filter issues `Authentication` right after key lookup before checking the MAC.
- `AuthorizationFilter` grants roles from a client-supplied `X-Role` header.
- The gateway verifies one request while the backend reads a modified body.
- The nonce store is not shared across nodes.

Therefore integration tests must exercise the **real filter chain**, not inject mock users with `@WithMockUser`.

### 12.2. Spring MVC test matrix with MockMvc

Assuming the project provides `fixtures`, `testClock`, `testKeyRegistry`, `mockMvc`, and `auditSink`. This is **contract test pseudocode**:

```java
@Test
void hs512AcceptedAfterAlgorithmActivation() throws Exception {
    testKeyRegistry.allow("client-a", "HS512");
    SignedRequest req = fixtures.freshHs512Order();

    mockMvc.perform(req.toMockMvcRequest())
        .andExpect(status().isCreated());

    assertThat(auditSink.outcomeFor(req.requestId()))
        .isEqualTo("SUCCEEDED");
}

@Test
void validHs256MacRejectedByHs512OnlyPolicy() throws Exception {
    testKeyRegistry.allowOnly("client-a", "HS512");
    SignedRequest req = fixtures.freshHs256OrderWithCorrectMac();

    mockMvc.perform(req.toMockMvcRequest())
        .andExpect(status().isUnauthorized());

    assertThat(orderRepository.countForRequest(req.requestId()))
        .isZero();
}

@Test
void invalidHs512MustNotFallBackToHs256() throws Exception {
    SignedRequest req = fixtures.invalidHs512WithHs256Candidate();

    mockMvc.perform(req.toMockMvcRequest())
        .andExpect(status().isUnauthorized());

    assertThat(auditSink.reasonFor(req.requestId()))
        .isIn("SIGNATURE_INVALID", "ALGORITHM_NOT_ALLOWED");
}
```

`SignedRequest` and helpers above are **not built-in Spring APIs**; implement them from reviewed golden fixtures with properly scoped test secrets, clocks, and nonce stores. The final test allows either reason only if the **check order between algorithm policy and MAC** is left open by contract; lock down a single exact reason once check ordering is fixed.

Seeing a 401 alone does not prove algorithm rejection worked; the request might have failed for an expired timestamp. Use `Clock.fixed` and fresh nonces, asserting the allowlisted internal reason code.

### 12.3. Separating 401 and 403

| Scenario | Authentication | Authorization | Typical HTTP |
| --- | --- | --- | --- |
| Unknown/policy-disallowed algorithm | FAIL | Not evaluated | 401 per contract or 400 if malformed header |
| Bad MAC or wrong length | FAIL | Not evaluated | 401 |
| Key REVOKED or timestamp/nonce fails | FAIL | Not evaluated | 401 |
| Key registry/nonce store unavailable | Indeterminate | Not evaluated | 503/5xx; **fail closed** |
| HMAC, algorithm, key, and replay all valid; lacks authority | PASS | DENIED | **403** |
| Valid authn and authz | PASS | GRANTED | Business response |

Never label 403s as `ALGORITHM_DOWNGRADE`; missing authority is an independent **authorization failure** requiring separate audits/metrics.

### 12.4. Spring WebFlux: reactive pipeline and body lifecycle

With WebFlux:

- `SecurityWebFilterChain` owns protected paths, and `ReactiveSecurityContextHolder` propagates the principal via Reactor Context.
- Non-blocking key lookups and nonce reservations compose within the reactive stream; **never `block()` on the Netty event loop**.
- `Flux<DataBuffer>` signing the body must follow contract and replay cleanly to downstream handlers if needed, with size bounds and buffer release.
- Never `subscribe()` to a secondary publisher to "try HS256 then HS512" or reserve nonces out-of-band.
- Test client cancellation/retries to verify no `Authentication` is produced before verifier and nonce checks conclude.

Illustrative snippet:

```java
// Pseudocode at the reactive filter boundary.
return versionedHmacVerifier.verifyExactlyOneAllowedAlgorithm(exchange)
    .flatMap(verified -> reactiveNonceGuard
        .reserveAfterMacAndFreshness(verified)
        .thenReturn(verified))
    .flatMap(verified ->
        chain.filter(verified.replayableExchange())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    verified.authentication()
                )
            )
    );
```

Only once `verifyExactlyOneAllowedAlgorithm(...)` has verified both algorithm policy and HMAC does execution enter the nonce guard. Helpers are project-defined; this example does not claim they are built-in Spring Security methods.

### 12.5. Testing provider/JCA interoperability

An algorithm can be supported by JCA in a developer's JDK yet **disabled** in another provider or deployment environment. Tests must run:

- On the **actual runtimes/JDKs/providers** used in deployment.
- With identical known-answer vectors and HTTP vectors across Java, Go, JavaScript, etc.
- Under real configuration policies (e.g., compliance-permitted algorithm sets).
- Under concurrency (confirming mutable `Mac` instances are never improperly shared).

`NoSuchAlgorithmException` or provider misconfiguration is not evidence of bad client credentials; detect it pre-deploy/canary and fail closed with a technical error if encountered at runtime.

## 13. Gateway and HTTP/1.1–HTTP/2 compatibility

### 13.1. Proxy mutations to test

| Mutation | Risk to HMAC algorithm agility | Test |
| --- | --- | --- |
| Gateway strips `X-Hmac-Alg` | Backend might fall back to HS256 | Must reject in new format |
| Gateway folds two `X-Hmac-Alg` headers | Parsers pick different first/last values | Reject ambiguity |
| Gateway rewrites public URI→internal | Canonical target mismatch | Sign public or internal strictly per contract |
| Header names lowercased over HTTP/2 | Case-sensitive parser breaks | Lowercase canonical names per spec |
| Proxy appends `charset` to `Content-Type` | Signed header value altered | Preserve or canonicalize per version |
| Body decompressed or JSON re-serialized | Raw body digest mismatch | Verify pre-transform or use dedicated contract |
| Gateway verifies HS256, backend trusts `X-Verified-Client` | Assertion header could be spoofed | Strip/overwrite, authenticate gateway→backend |
| Gateway HS512-ready yet backend policy stale | Cluster inconsistency | Check policy revisions and cutover |

HTTP/1.1 and HTTP/2 need not preserve **identical raw wire bytes**; field naming, framing, and pseudo-headers differ. What must remain invariant is the **contract-compliant canonical representation** at the verification point.

### 13.2. Testing "alg stripping" and version confusion

In a lab with a real gateway:

1. Send a valid HS512 request as a passing baseline.
2. Send the same request missing the alg header while keeping the signature: must reject.
3. Send duplicate `X-Hmac-Alg: HS256` and `X-Hmac-Alg: HS512`: must reject.
4. Send alg header HS256 yet keep the HS512 MAC: must reject.
5. Send HS512 with signed body modified downstream of the gateway: must reject.

Each case must use a fresh request with valid nonce/timestamp (or reset/isolate the test nonce store) so replay rejection isn't mistaken for an algorithm error.

### 13.3. Two verification points must not establish conflicting identities

An application may verify HMAC at the gateway, backend, or both. If both verify, clarify:

- Are two separate sets of credentials/hop-specific signatures used?
- Is nonce reservation mistakenly executed twice against the same namespace?
- Is verified identity metadata from the gateway sent over a trusted link, and does the backend authenticate the gateway?
- When the gateway/edge supports HS512 while the backend does not yet, where is the request rejected and with what reason?

Never trust raw `X-Verified-Client` injected by an Internet client as valid `Authentication`. Any path bypassing the gateway straight to the backend (if one exists) must enforce its own protective policy.

## 14. Safe migration: expand → migrate → contract

### 14.1. Expand phase

1. Define target policy, allowed algorithms, and canonicalization binding.
2. Create HS256/HS512 golden vectors and negative downgrade tests.
3. Deploy verifier S2 understanding both algorithms **while keeping legacy policy scoped**.
4. Verify JCA/provider availability across every runtime.
5. Verify gateway/ingress preserves alg headers, path/query, and body per contract.
6. Ensure nonce store and key registry can serve both request types.

Server capability to **parse HS512** does not mean every client may **use HS512**: policy may wait for approval or new key activation before effective dates.

### 14.2. Migrate phase

1. Provision new keys and new SDKs over secure channels; never expose secrets in logs/CI artifacts.
2. Start with canary clients/test tenants, watching algorithm acceptance/rejection.
3. Once permitted by policy, clients switch to HS512 via controlled configuration/capabilities.
4. Keep HS256 strictly within the **scope and deadline** needed for legacy support.
5. Upon receiving 401, SDKs **never automatically retry HS256** because 401 can stem from MAC, timestamp, nonce, key, or authority policy.
6. Verify multi-instance nonce and key-revision propagation across regions.

### 14.3. Contract phase

1. Announce HS256 cutoff per approved route/client cohort.
2. Reject HS256 past cutoff, **even with a valid MAC**.
3. Mark old keys RETIRING/REVOKED per key lifecycle; do not conflate algorithm cutoff with key revocation.
4. Remove legacy parsers once zero consumers remain, retaining regression tests for unsupported pairs.
5. Audit algorithm policy changes and watch for true/false incidents during canary hours.

### 14.4. Rollback must not create downgrade

If the HS512 rollout hits issues, roll back only if **invariants still hold**. Never re-enable a banned algorithm/key merely to reduce 401s. A safer choice can be temporarily **taking the endpoint offline** per policy, investigating provider/canonicalization issues, and shipping a fix rather than accepting requests with weaker integrity.

When a key is suspected compromised, emergency revocation may force ending overlap immediately; never extend a legacy window without formal approval and clear audit trails.

## 15. Observability and performance during multi-algorithm operation

### 15.1. Separating metrics by purpose

| Illustrative metric | Question answered | Suitable labels |
| --- | --- | --- |
| `hmac_verification_total` | How many requests verified/rejected? | `algorithm=HS256/HS512`, `outcome`, `reason_code` |
| `hmac_verification_duration_seconds` | HMAC CPU/verification latency | `algorithm`, `outcome`, fixed route template |
| `hmac_algorithm_not_allowed_total` | Clients sending policy-rejected algorithms | Allowlisted `algorithm` or `unknown` |
| `hmac_key_lookup_total` | Key registry/cache found/not_found/error | `stage`, `outcome` |
| `hmac_nonce_replay_total` | Replays during overlap and across APIs | `algorithm`, bounded `route_id` |
| `hmac_key_policy_revision_applied` | Which revision each gateway/verifier enforces | `region`, `component` |
| `hmac_authorization_denied_total` | HMAC succeeded yet lacked permissions | `policy_id`, `route_id` |

These are **suggested metric names**, not built-in Micrometer or Spring Security names. Never use raw algorithm strings from HTTP as Prometheus labels: normalize to an enum or `unknown`, preventing attackers from sending unbounded strings to cause cardinality explosions. Never attach key ID, nonce, signature, raw URI, or shared secret to metrics/logs.

### 15.2. Comparing latency with proper data

HS256 and HS512 differ in CPU cost and MAC length, yet total HTTP authentication time includes:

```text
T_authn =
  T_parse_and_canonicalize
  + T_key_lookup
  + T_HMAC
  + T_timestamp
  + T_nonce_reservation
  + T_context_setup
```

If key lookup takes 10 ms and HMAC CPU is tiny, microbenchmarking `Mac.doFinal` alone will not reflect end-to-end p95. Measure across realistic payload sizes, concurrency, JDKs/providers, and gateway profiles, and **never relax security policies** solely to hit benchmark targets.

### 15.3. Key alerts

- HS256 still authenticating **past cutoff**.
- HS512 signature failures spiking after gateway/SDK deployments.
- A region failing to apply the required policy revision.
- Sudden surge in `unknown_algorithm`, indicating buggy clients or probing.
- `KEY_NOT_ACCEPTED` spikes during key rotation.
- Unusual `NONCE_REPLAY` surges while switching algorithms.
- High HMAC success paired with rising `AUTHZ_DENIED` from broken authority/tenant mappings.

Alerts must never treat every 401 as "HMAC-SHA512 incompatible". Inspect internal reason codes and correlate timelines of deployments, gateways, keys, and algorithm policies.

## 16. Compatibility test suite in CI/CD

### 16.1. Layers and gates

```mermaid
flowchart TD
    A["PR changing algorithm / SDK / verifier"] --> B["RFC 4231 primitive KAT HS256 + HS512"]
    B --> C["HTTP golden canonical bytes + MAC fixtures"]
    C --> D{"Both PASS?"}
    D -- "No" --> X["Block merge"]
    D -- "Yes" --> E["Supported / unsupported compatibility matrix"]
    E --> F["Negative alg confusion + policy tests"]
    F --> G["Spring MVC/WebFlux security chain"]
    G --> H["Gateway / multi-node / replay / rotation tests"]
    H --> I{"Security invariants PASS?"}
    I -- "No" --> X
    I -- "Yes" --> J["Canary, monitor, policy cutoff"]
```

| Test group | When to run | Mandatory evidence |
| --- | --- | --- |
| RFC HMAC KAT (SHA256/SHA512) | Every crypto/provider PR | Fixed expected bytes |
| Canonical HTTP golden fixtures | Every signer/parser PR | Raw bytes and expected MAC match |
| Algorithm allowlist/downgrade/length | Every security PR | Unsupported alg never accepted |
| Key metadata allowed algorithm + lifecycle | Every key registry/policy PR | Bad key/alg issues no `Authentication` |
| Cross-algorithm replay | Every verifier/nonce PR | Same verified client+nonce cannot repeat |
| Spring MVC/WebFlux filters/authorization | Every security flow PR | Accurate 401/403, no controller bypass |
| HTTP/1.1/HTTP/2 + gateway rewrite | Before gateway/canonical releases | Consistent signed representation |
| JDK/provider matrix | When changing runtime/provider | KAT PASS, disabled algs fail closed |
| Multi-instance rotation & cache staleness | Before key/policy releases | Policy cutoff holds cluster-wide |
| Canary telemetry/audit | At deploy time | Zero banned algorithms accepted |

### 16.2. How should fixtures be managed?

An illustrative manifest:

```yaml
testCaseId: hmac-alg-agility-v1-hs512-001
protocolVersion: HMAC-ALG-V1
algorithm: HS512
key:
  encoding: utf8
  testValue: test-only-alg-agility-shared-secret-v1
request:
  method: POST
  rawTarget: /internal/orders?include=items&tenant=t1
  contentType: application/json
  keyId: test-key-01
  timestamp: '2026-11-28T00:00:00Z'
  nonce: nonce-algo-001
  bodyUtf8: '{"orderId":"ORD-1","amount":100}'
canonical:
  encoding: utf8
  lineEnding: LF
  trailingNewline: false
  byteLength: 262
expected:
  rawBodySha256Hex: 24b3a5af42846c4025baec29f9ed62eb269ee8ed1ac6be97402162add7712bd5
  fullMacHex: 69aca205e03e88941f2aaaddaf353d74b60759d52fbe39ec628d42d4bfe3d891635bb8a22c594b5740c8cdc7b55253f45a00de89e588cfbc57a962335c2c32d4
policy:
  allowedAlgorithms: [HS512]
  keyState: ACTIVE
  expectedAuthn: SUCCESS_IF_FRESH_AND_NONCE_UNUSED
```

The manifest is only one way to express fixtures; to verify actual **canonical bytes**, tests must compare raw canonical byte arrays against a reviewed oracle rather than trusting `byteLength` alone or generating expected bytes with the production canonicalizer. When storing in YAML/JSON, ensure formatters never alter newlines, Unicode, body spacing, or encodings.

Never auto-update expected MACs after code edits just to "turn CI green". If the protocol genuinely changes, create a new version, review independent vectors, define a migration window, and keep negative tests for the old format.

### 16.3. Must every test run on every pull request?

Heavy multi-region chaos/failover tests need not run on every PR. However, unit KATs, canonical fixtures, allowlists, anti-downgrade, and `SecurityFilterChain` tests should act as **early gates**. Real-network gateway and distributed nonce/key lifecycle tests can run in controlled release pipelines—especially when changes touch HTTP proxies, algorithm policies, or replay logic.

## 17. Pitfalls leading to "false compatibility"

### 17.1. "Both HS256 and HS512 compute MACs, so migration is done"

Primitive KATs test only the algorithm. They skip signed algorithm headers, key ownership, timestamps/nonces, endpoint rules, and gateway rewrites. HTTP/gateway integration and negative policy tests are required.

### 17.2. "HS512 is longer so all security issues are solved"

False. Weak keys, duplicate signed headers, ambiguous canonical requests, missing nonces, or broken 403 authorization can all persist alongside HMAC-SHA512.

### 17.3. "When a signature fails, try HS256 so old clients don't break"

False. That is dangerous fallback/downgrade. Legacy mode must be selected **by contract/route policy before verification**, never after a MAC mismatch.

### 17.4. "No need to sign the alg header because the server uses it to pick the algorithm"

False. The server may use the alg header as an **untrusted pre-verify selector**, yet the identifier must be **bound into signed bytes/policy** to stop algorithm swapping.

### 17.5. "With the same key and body, HS256 and HS512 signatures differ only in length"

False. HMAC-SHA256 and HMAC-SHA512 are distinct functions; outputs are not prefixes of one another. Moreover, in this lesson's fixture, **the canonical bytes themselves differ** because the signed algorithm line changed.

### 17.6. "A 64-character signature is definitely HS256"

False. Length is a property to **validate after choosing the algorithm**, not a negotiation mechanism. Never infer algorithms from length or from unbound headers.

### 17.7. "An ACTIVE key may use any algorithm"

False. Key lifecycle state and allowed algorithms are two distinct checks. Even a valid MAC must be rejected when policy permits only another algorithm.

### 17.8. "Per-algorithm nonce stores are naturally fine"

Not necessarily. If policy demands nonces unique per verified client, splitting HS256/HS512 namespaces can allow nonce reuse during migration.

### 17.9. "A 401 proves algorithm downgrade is blocked"

False. Requests can fail for spent nonces, expired timestamps, missing keys, or proxy body mutations. Freeze clocks, use fresh nonces, and assert internal reason codes.

### 17.10. "Gateway returning 200 means the backend verified everything"

False if gateway/bypass/forwarded assertion trust is broken. Assert the verified principal comes from the right trust boundary and authorization checks resource/tenant; a 200 status never proves HMAC ran.

## 18. Algorithm agility compatibility testing checklist

1. **Define migration targets clearly:** HS256→HS512 algorithm, canonical version, key lifecycle, and policy revision—never collapse into one flag.
2. **Lock down the algorithm allowlist:** map `HS256→HmacSHA256` and `HS512→HmacSHA512`; reject raw JCA names/`none` from clients.
3. **Bind alg/version into the MAC:** signed header/domain separation, single-value parser, consistent canonical bytes.
4. **Zero downgrade fallback:** bad signature rejects without trying another algorithm; legacy mode has explicit scope and deadline.
5. **Enforce full MAC lengths:** 32/64 bytes for this contract; reject other lengths without arbitrary truncation.
6. **Use independent oracles:** RFC 4231 primitive vectors and HTTP golden canonical/MAC fixtures for both algorithms.
7. **Check signed fields:** method, raw URI/query, Content-Type, body digest, timestamp, nonce, key ID, algorithm selector.
8. **Check key/policy:** permitted algorithms per key/client/route, ACTIVE/RETIRING/REVOKED lifecycles, and effective times.
9. **Keep replay continuous across migration:** authoritative nonce scope, atomic store, TTL/freshness, never reset across algorithm/key swaps.
10. **Exercise real MVC/WebFlux security chains:** never rely on `@WithMockUser` as signature verification proof; separate 401 from 403.
11. **Run real-network gateway/proxy tests:** HTTP/1.1–HTTP/2, duplicate headers, public path rewrites, body preservation, and trusted identity assertions.
12. **Verify JCA/provider/runtime:** KATs, concurrency, unsupported provider handling, deployment-disabled algorithms fail closed.
13. **Keep telemetry private and low-cardinality:** alg/outcome enums only; zero secrets, signatures, nonces, key IDs, or raw URIs.
14. **Migrate under control:** expand → migrate → contract, audited cutoff, canaries, and non-downgrading rollback capability.
15. **Gate on negative assertions:** unsupported/disabled algorithms must **create no `Authentication`** and zero business side effects.
16. **Do not confuse technical test passes with security certification:** PASS means only that the tested versions, boundaries, and fixtures upheld the declared invariants.

**Key takeaway:** **Compatibility testing in algorithm agility** does more than prove HMAC-SHA256 and HMAC-SHA512 both compute valid MACs. It must prove **the right algorithm was selected, the right key/policy applied, exact canonical bytes matched, freshness/nonce held, and permissions enforced**, while every unsupported, disallowed, or downgrade-prone path **fails safely**. Golden vectors, consumer–provider matrices, gateway integration tests, and deadline-driven rollouts enable upgrading HMAC algorithms without leaving authentication holes.

# Algorithm Strength: Evaluating Algorithm Strength in HMAC HTTP Request Authentication

**Algorithm strength** describes how well a cryptographic algorithm resists attacks under explicitly stated assumptions. For **HMAC request authentication**, the question is not merely "is SHA-256 strong enough?" but also: how many bits of entropy does the shared secret have, how many bits is the transmitted signature tag, which exact bytes does the verifier check, how many guesses can an attacker make, and is replay protection in place?

This lesson belongs to the **Hash algorithm** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The system is designed so clients sign a **canonical HTTP request** containing method, URI, headers, and/or body per a signing contract; the server uses a shared secret to verify the signature, validate timestamp/nonce, support key rotation, and control behavior across proxies/gateways. This lesson focuses on **cryptographic strength** and turning theoretical numbers into safe implementation choices.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish digest length, collision resistance, preimage resistance, and HMAC forgery resistance.
2. Explain why **HMAC-SHA256 does not automatically have only "128 bits of security"** merely because generic collision search against SHA-256 has complexity around \(2^{128}\).
3. Evaluate the impact of weak secrets, truncated tags, legacy algorithms, algorithm downgrades, and forgery attempt counts.
4. Apply policies for selecting HMAC-SHA256, generating high-entropy keys, enforcing exact tag lengths, and using Java JCA/JCE APIs.
5. Combine HMAC strength with canonical requests, replay protection, key rotation, proxy/gateway validation, and authorization.

## 2. First, Define the Protection Goal

Suppose a client uses HMAC-SHA256 to send a payment request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: {epoch-seconds}
X-Nonce: {128-bit-random-hex}
X-Content-SHA256: {sha256-of-body}
X-Signature: {base64-of-hmac}

{"orderId":"ord-123","amount":50000}
~~~

Values in curly braces are **placeholders**. The desired goal is that an attacker **who does not know the shared secret** cannot craft a validly signed request to alter the method, resource, amount, client ID, or any field covered by the signing contract.

Do not collapse distinct security goals into a single metric:

| Property | Right question | Does HMAC provide it alone? |
| --- | --- | --- |
| Authenticated integrity | Can **signed** bytes be altered and the signature still accepted? | HMAC supports this when keys are secure, the algorithm is strong enough, and canonicalization is consistent. |
| Key-holder authentication | Could the request be created by a party unauthorized to use the secret? | HMAC proves **ability to use the secret**, not human identity. |
| Replay protection | Can a validly signed request be resent verbatim? | **No**; requires server-validated/stored timestamp and nonce. |
| Data confidentiality | Can a proxy seeing plaintext read the body? | **No**; requires TLS and appropriate connection architecture. |
| Authorization | Is the client allowed to delete another tenant's resource? | **No**; requires authorization after authentication. |
| Availability | Can a proxy block or delay requests? | **No**; requires timeouts, rate limits, and monitoring. |

Even a very strong HMAC cannot prevent **modifying unsigned request parts**, verbatim replay, or an overly permissive backend.

## 3. Hash Strength and HMAC Strength Are Two Different Stories

For a cryptographic hash function \(H\), the input is an arbitrary byte sequence and the output is a fixed \(n\)-bit digest. Common concepts:

- **Preimage resistance:** given digest \(h\), it is hard to find a message \(m\) such that \(H(m)=h\).
- **Second-preimage resistance:** given message \(m\), it is hard to find a distinct message with the same digest.
- **Collision resistance:** it is hard to find **any two** distinct messages with the same digest.
- **Avalanche effect:** changing a few input bytes typically flips many digest bits; a helpful trait, not sufficient proof of security on its own.

For an ideal \(n\)-bit hash function, standard generic estimates used to build intuition are:

| Problem type | Approximate complexity in an ideal model |
| --- | --- |
| Finding a preimage of a chosen digest | About \(2^n\) trials |
| Finding a second preimage | Typically about \(2^n\) in simple generic settings |
| Finding any colliding pair | About \(2^{n/2}\) trials due to the birthday effect |

These are **idealized estimates**, not guarantees that every real hash achieves those bounds. Structural attacks can make a concrete algorithm significantly weaker.

### 3.1. Example with SHA-256

SHA-256 has a **256-bit = 32-byte** digest, representable as **64 hex characters** or **44 padded Base64 characters**. In an ideal generic model, finding a collision costs around \(2^{128}\) while finding a preimage costs around \(2^{256}\).

~~~text
SHA256(UTF8("abc")) =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

SHA256(empty body) =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

The two strings above are **public test vectors**, not secrets. SHA-256(body) only describes the body bytes. Anyone can compute it, so an X-Content-SHA256 header **is not an authentication signature** unless bound into the HMAC.

### 3.2. Why Not Take \(2^{128}\) as the Difficulty of Forging HMAC-SHA256?

HMAC uses a secret key and a structured construction; an adversary seeking to **forge an HMAC tag for a new message** does not merely need two messages with the same unkeyed SHA-256 hash. Finding a collision in an unkeyed hash **does not mean** finding a valid HMAC signature for a target request.

Assuming a sound primitive and proper key, if the system uses the full \(t=256\)-bit HMAC tag, a single **independent random tag guess** succeeds with probability roughly \(2^{-256}\). Yet **overall security does not reduce simply to 256 bits**: it also depends on key entropy and secrecy, the number of request/tag pairs observed, online attempt limits, HMAC structure, replay exposure, key policies, and verifier implementation.

A more accurate rule of thumb:

> Digest length and hash collision thresholds do not uniquely represent HMAC forgery resistance. Evaluate the **keyed MAC** under its own attack model.

## 4. Comparing Common Hash Algorithms

| Underlying hash | Digest | Ideal generic collision complexity | Use in new HMAC request auth designs |
| --- | --- | --- | --- |
| MD5 | 128 bits | Ideal estimate \(2^{64}\), though MD5 has far stronger practical collision attacks | **Avoid** for new protocols. |
| SHA-1 | 160 bits | Ideal estimate \(2^{80}\), though practical collision attacks exist | **Avoid** for new deployments; consider only for controlled legacy with a migration plan. |
| SHA-256 | 256 bits | About \(2^{128}\) | **Reasonable default** for HMAC request authentication. |
| SHA-384 | 384 bits | About \(2^{192}\) | Suitable when policy or compatibility requires it. |
| SHA-512 | 512 bits | About \(2^{256}\) | Suitable when both sides agree for policy/performance reasons. |

Important note: known collision attacks on **SHA-1** do not automatically yield a matching-cost forgery against **HMAC-SHA1**. HMAC uses a keyed construction requiring separate analysis. Even so, new designs should avoid depending on SHA-1/MD5 to simplify security policy and maintenance; if legacy interoperability is required, isolate scope and schedule replacement.

In Java, **HmacSHA256**, **HmacSHA384**, and **HmacSHA512** denote **MAC algorithms**, distinct from hash names **SHA-256**, **SHA-384**, and **SHA-512** used by MessageDigest. HMAC-SHA512 produces a full 64-byte tag; longer output alone does not make an application safer if the secret is guessable, the tag is overly truncated, or the request omits critical fields from signing.

When choosing another algorithm, verify support across **client, verifier, and cryptographic provider**, benchmark in the real environment, and state it clearly in the signing contract. Never assume similarly named algorithms are identical: for instance, **HMAC-SHA512/256** uses the SHA-512/256 hash variant and is not automatically identical to truncating HMAC-SHA512 to 256 bits.

## 5. Three Parameters That Often Determine Deployment Strength

### 5.1. Shared Secret Entropy

For HMAC, the secret is a key that must be **unguessable**. String length is not entropy: a 40-character guessable string built from a company name and birthdate can be far weaker than 16 random bytes.

| Secret type | Assessment |
| --- | --- |
| `password123`, service name, fixed predictable UUID, or publicly copied secret | Unsuitable; at risk of guessing or exposure. |
| Short password hashed with SHA-256 | **Does not create new entropy**; the key remains searchable over the password space. |
| 16 CSPRNG bytes (128 bits of entropy if uniform) | May satisfy some 128-bit security policies; check protection targets/lifetimes. |
| **32 CSPRNG bytes (256 bits of entropy if uniform)** | Practical default for new HMAC-SHA256 deployments alongside secure key management. |
| Very long secret following a pattern or stored in source code | Still weak/exposed; length alone never guarantees security. |

In Java, use **SecureRandom** or a key management system to generate secrets. Encoding keys to Base64 for storage/config changes only the **representation**, adding zero entropy. Clients must decode Base64 back to raw bytes before `Mac.init`; never pass raw Base64 characters directly as the key.

HMAC-SHA256 uses a 64-byte internal block. For keys longer than the block size, the algorithm hashes the key per the HMAC specification before padding; increasing key length indefinitely yields no linear security gain. A 32-byte random secret is well sized, while **read access control, secure distribution, revocation, and key rotation** matter just as much as bit count.

### 5.2. Transmitted Tag Length

HMAC-SHA256 outputs a full **32 bytes = 256 bits**. Some protocols transmit only a **prefix of the tag** (truncation) to save bandwidth, but this must be an **explicit signing contract decision** applied identically by client and verifier.

Suppose a protocol fixes the tag length at \(t\) bits. Under independent random guessing with \(q\) valid verification attempts, a simple intuition for the probability of guessing correctly at least once is roughly:

\[
P(\text{forgery by guessing}) \approx \frac{q}{2^t}
\]

when \(q\) is much smaller than \(2^t\). This is only an **intuitive bound for random guessing**, not a substitute for full HMAC analysis, and excludes secret compromise or replay.

| HMAC-SHA256 tag | Length | Design notes |
| --- | --- | --- |
| Full tag | **256 bits, 32 bytes** | Simplest default, best interoperability, avoids truncation ambiguity. |
| Truncated tag | **128 bits, 16 bytes** | Acceptable when the protocol **strictly fixes** length for good reason; still needs key secrecy and attempt limits. |
| Truncated tag | 64 bits, 8 bytes | Avoid as default for new APIs, especially public or high-volume verification endpoints. |
| Client-chosen tag length | Unfixed | **Unacceptable**; creates a downgrade path to tiny tags. |

A 16-byte tag encodes as **32 hex characters** or **24 padded Base64 characters**, not 16 Base64 characters. The verifier must enforce the **exact configured tag length** before comparing. Never accept an arbitrary prefix of the full tag because a client sent a "tag length" parameter.

Unless special compatibility or size constraints dictate otherwise, **keep the full 32-byte HMAC-SHA256 tag**. Signature header overhead is tiny compared to typical HTTP payloads and avoids misconfigurable truncation surface.

### 5.3. Attempt Volume and Exposure Window

An online attacker can send many requests to guess forged tags. **Rate limits, quotas, alert logging, and abuse blocking** reduce online guessing attempts, though they do not replace an adequately long tag. Timestamps bound signed-request lifetimes and nonce stores block replay, yet **do not increase the cryptographic bit strength** of HMAC.

When evaluating security, account for verified traffic volume, number of clients/keys, secret lifetime, timestamp acceptance window, gateways, and replicas. Upgrading SHA-256 to SHA-512 will not rescue a leaked secret or a route where the verifier skips signature checks.

## 6. Algorithm Selection and Preventing Algorithm Downgrade

A secure design needs a **server-controlled algorithm policy** rather than letting callers pick weak algorithms arbitrarily.

**Recommended configuration for a new API:**

1. Choose **HMAC-SHA256** as the default algorithm, full 32-byte tags, and securely distributed 32-byte random secrets.
2. Bind **client ID, key ID, algorithm/version, and audience** to an explicit key policy record; the verifier checks that the key is active and authorized for the target service/route.
3. Define a canonical request with a **version marker** covering sensitive fields such as method, raw path/query, body digest, timestamp/nonce, and idempotency key where needed.
4. Reject algorithms outside the allowlist, unknown key IDs, revoked keys, wrong tag lengths, and requests missing mandatory fields. **Never fall back** to MD5/SHA-1 when HMAC-SHA256 fails.
5. When upgrading algorithms, roll out a new contract version via server policy; allow the old version only during a bounded, monitored migration window with a scheduled retirement.

Unsafe example:

~~~text
Client sends:
  X-Algorithm: HMAC-SHA256

Server check fails and retries HMAC-SHA1 or "none" for compatibility.
=> Attackers can trigger downgrades or bypass checks via misconfiguration.
~~~

Instead, the server can enforce:

~~~text
(clientId, keyId) -> {
    algorithm: HmacSHA256,
    tagBytes: 32,
    allowedAudience: payments-api,
    status: ACTIVE,
    validityWindow: ...
}
~~~

This is a **configuration record model**, not a standard wire syntax. Using the key ID, the verifier picks the exact algorithm and secret, checks policy, and computes the MAC; if the request declares an algorithm, that declaration must also be covered by signed data and **match server policy**. Rotating a key ID while keeping the old secret usually breaks policy separation; changing algorithms must be coordinated across both sides.

## 7. Strong HMAC Still Requires a Strict Canonical Request

An illustrative custom signing contract:

~~~text
HMAC-V1
alg:hmac-sha256
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

This contract specifies **LF (byte 0A)** between lines, **no trailing LF**, all lines UTF-8 encoded, and a lowercase hex SHA-256 body hash over the **actual transmitted body bytes**. **alg:hmac-sha256** is a contract field/literal, while the verifier determines the permitted algorithm from key configuration; it is not a mechanism for clients to choose algorithms freely.

Key principles:

- **Method and URI:** raw path + raw query must match the actual processed request, preserving percent-encoding, query order, and duplicate parameters per contract; reject ambiguities.
- **Headers:** specify header names, ordering, whitespace, and duplicate handling. Values containing CR/LF or multiple interpretations must never pass verification to be loosely processed downstream.
- **Body:** serialize JSON once to a byte array, hash those exact bytes, and send those exact bytes; if proxies compress/decompress, the contract specifies hashing before or after content encoding.
- **Identity/audience:** never trust X-Forwarded-Host, X-Authenticated-User, or X-Verified from untrusted proxies; the verifier uses metadata collected at the trust boundary and service configuration.
- **Replay metadata:** timestamp and nonce must appear in the HMAC; the server must validate the time window and atomically store used nonces. Valid signatures can be replayed **verbatim** if this step is skipped.

Example: if the canonical string covers only the **body hash**, a proxy or attacker can alter the query **currency=VND** to **currency=USD** without breaking the HMAC. That is a **signing scope bug**, not a SHA-256 weakness. If a gateway rewrites paths between signing and verification, place the verifier at a trusted point before rewriting or pass authenticated original inputs—never drop the path from the signature.

## 8. Java 17 Example: Selecting HMAC-SHA256 and Verifying Full Tags

The self-contained Java snippet below creates a **random 32-byte test secret** to demonstrate client and verifier sharing a key inside one program. It **does not send HTTP requests** and **does not establish production keys**. In real systems, keys are provisioned through a secret manager and bound to client/key IDs; client and server must never independently invent random keys and expect signatures to match.

The program demonstrates three things: a public HMAC-SHA256 test vector, signing a sample canonical request, and rejecting modified canonical inputs or truncated tags.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAlgorithmStrengthExample {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int FULL_TAG_BYTES = 32;
    private static final SecureRandom RANDOM = new SecureRandom();

    public static void main(String[] args) throws Exception {
        verifyPublicTestVector();

        // Secret used only for this single-process example; production uses a key store.
        byte[] sharedSecret = new byte[32];
        RANDOM.nextBytes(sharedSecret);

        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );

        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(Instant.now().getEpochSecond());

        // Lines and LF delimiter are part of the example contract.
        String canonical = String.join("\n",
            "HMAC-V1",
            "alg:hmac-sha256",
            "POST",
            "/v1/payments?currency=VND",
            "audience:payments-api",
            "x-client-id:partner-42",
            "x-key-id:key-2026-11",
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:application/json",
            "x-content-sha256:" + bodyHash
        );

        String signatureBase64 = Base64.getEncoder().encodeToString(
            hmacSha256(sharedSecret, canonical.getBytes(StandardCharsets.UTF_8))
        );

        if (!verifyFullTag(sharedSecret, canonical, signatureBase64)) {
            throw new AssertionError("Valid request must verify");
        }
        String tampered = canonical.replace("POST", "DELETE");
        if (verifyFullTag(sharedSecret, tampered, signatureBase64)) {
            throw new AssertionError("Modified method must be rejected");
        }

        byte[] shortened = Arrays.copyOf(
            Base64.getDecoder().decode(signatureBase64), 8
        );
        if (verifyFullTag(sharedSecret, canonical,
                Base64.getEncoder().encodeToString(shortened))) {
            throw new AssertionError("8-byte truncated tag must be rejected");
        }

        System.out.println("PASS: test vector, valid signing, tamper rejection, and tag length");
        // Never log production secrets or request signatures.
    }

    static byte[] hmacSha256(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(message);
    }

    static boolean verifyFullTag(byte[] secret, String canonical,
            String suppliedBase64) throws GeneralSecurityException {
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }

        // Contract enforces full HMAC-SHA256; reject shortened tags.
        if (supplied.length != FULL_TAG_BYTES) {
            return false;
        }
        byte[] expected = hmacSha256(
            secret, canonical.getBytes(StandardCharsets.UTF_8)
        );
        return MessageDigest.isEqual(expected, supplied);
    }

    static void verifyPublicTestVector() throws GeneralSecurityException {
        // RFC 4231, test case 1 (20 bytes of 0x0b, message "Hi There").
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);
        String expected = "b0344c61d8db38535ca8afceaf0bf12b"
            + "881dc200c9833da726e9376c2e32cff7";
        String actual = HexFormat.of().formatHex(hmacSha256(key, message));
        if (!expected.equals(actual)) {
            throw new AssertionError("RFC 4231 test vector mismatch");
        }
    }
}
~~~

**Notes for production readiness:**

- `hmacSha256` is a primitive: it computes HMAC with the provided key. **Key policy** (sufficient entropy, key ID, audience, validity, rotation) must be enforced by the caller. The 20-byte `0x0b` **test vector** key is not a guideline for production secret generation.
- A real verifier must **reconstruct canonical data from the received HTTP request** and resolve the secret from client ID + key ID and server policy; never trust a caller-supplied canonical string.
- `MessageDigest.isEqual` compares MAC bytes in relatively constant time; the code also **enforces exact 32-byte length** so shortened tags are rejected. You still need handling for invalid Base64, malformed requests, rate limits, and clean error reporting.
- `Mac.getInstance("HmacSHA256")` does not enable timestamp/nonce validation, authorization, or anti-spoofing for forwarded headers. That is application logic.
- Testing a tampered canonical string demonstrates only **integrity of signed data**. It is not a full test for URL parsers, HTTP request smuggling, or gateway rewrites.

## 9. Assessing Weaknesses Layer by Layer

| Symptom | Direct cause | Would switching SHA-256 to SHA-512 fix it? |
| --- | --- | --- |
| Secret is a guessable dictionary word | Low key entropy; offline brute-force possible given message/tag pairs | **Does not solve root cause.** Generate random secrets, distribute securely, rotate. |
| Verifier accepts first 4 bytes of tag | Tag too short; guessing tags is much easier | **No.** Fix an adequately long tag length. |
| Proxy alters URI yet signature passes | URI omitted from canonical data or server verifies wrong representation | **No.** Sign URI properly and verify at trust boundary. |
| Valid POST replayed | Missing timestamp/nonce policy or non-atomic nonce store | **No.** Enforce replay protection and idempotency. |
| Server falls back to HMAC-SHA1 when HMAC-SHA256 fails | Algorithm downgrade | **No.** Strict allowlist and version/key policy. |
| Old key leaked or unrevoked | Poor key lifecycle management | **No.** Revoke, rotate keys, restrict audience, monitor. |
| Verifier bypassed via internal backend endpoint | Misconfigured trust boundary/routing | **No.** Close bypass paths; authenticate gateway→backend hop. |
| Client has valid signature yet accesses another's resource | Missing authorization | **No.** Enforce scope, tenant, and resource checks. |
| Client/server compute different HMACs despite same key | Differing canonical bytes, charset, newlines, body encoding, or proxy | **No.** Align exact bytes and contract across both sides. |

Algorithm strength is **one layer** in security design. Switching to a longer digest can be useful for policy, long lifetimes, or special requirements, but cannot fix API logic flaws.

## 10. Hands-On Test Suite

Build a signing client and verifier in a test environment using dedicated test secrets never reused in production. You can start from `HmacAlgorithmStrengthExample` and expand to real HTTP requests.

| Test case | Change / input | Expected result |
| --- | --- | --- |
| RFC 4231 test vector | 20-byte `0x0b` key, message "Hi There" | HMAC-SHA256 matches the example hex string. |
| SHA-256 digest | Body "abc", empty body | Matches both vectors in section 3. |
| Same key/canonical | Computed multiple times with identical bytes | HMAC is always identical. |
| Single-byte difference | Modify method, query, body hash, or signed header | Old signature is rejected. |
| Full tag | Base64 of 32-byte HMAC-SHA256 | Accepted for verification per contract. |
| Unauthorized truncated tag | Base64 of first 8 bytes, first 16 bytes, empty tag | Rejected because length violates full-tag policy. |
| Malformed Base64 | Contains invalid characters | Rejected without running business logic. |
| Algorithm swap | Header claims HMAC-SHA1/none while key record is HmacSHA256 | Rejected or strict policy enforced; never fall back weakly. |
| Key rotation | Active key, permitted overlap key, revoked key | Only valid keys matching audience are accepted. |
| Replay | Resend identical request twice within time window | Second attempt rejected because nonce is already used. |
| Concurrent replay | Two replicas receive same nonce | At most one nonce claim succeeds. |
| Proxy rewrite | Modify path, raw query, Content-Type, or body encoding after signing | Requests with altered signed fields are rejected. |
| Parser discrepancy | Duplicate query params, `%2F`, `+`/`%20`, duplicate headers, HTTP/2→HTTP/1.1 | Verifier and router share one interpretation, or ambiguous requests are rejected. |
| Missing permission | Valid HMAC yet client acts on another tenant | Authentication PASS, authorization DENY. |

### Analysis Exercises

**Exercise 1 — Choosing configuration.** Two APIs both use HMAC-SHA256; API A has a 32-byte random key, full 32-byte tags, and strict verification. API B uses the secret "my-company-password" and full tags. Which API faces higher forgery risk and why? Would migrating API B to HMAC-SHA512 fix the primary issue?

**Exercise 2 — Tag length.** A team wants to truncate HMAC-SHA256 to 8 bytes to shrink request size. Analyze guessing probability via \(q/2^t\), decide how attempt limits would need to be enforced, and explain why full 32 bytes usually suits HTTP APIs better.

**Exercise 3 — Downgrade.** A verifier reads X-Algorithm and tries multiple algorithms until a signature matches. Propose a policy selecting the algorithm by client ID/key ID, binding version into canonical data, and retiring legacy algorithms.

**Exercise 4 — Proxy.** Client computes HMAC correctly over the body, server verifies HMAC over the body, yet a proxy alters `currency` in the query string and the request still passes. Is this a SHA-256 flaw or a signing contract flaw? What must be fixed on both client and verifier?

**Exercise 5 — Replay and authorization.** Why can a payment POST with a valid HMAC still trigger duplicate transactions? If a client successfully signs a DELETE on another tenant's order, should HMAC allow the operation?

## 11. Checklist for Selecting Strength in HMAC Request Authentication

- [ ] Maintain a threat model and security goals appropriate to the request/resource type.
- [ ] Use an approved MAC algorithm consistently supported by client and verifier; for new APIs, prefer **HMAC-SHA256**.
- [ ] Generate secrets with a CSPRNG or key manager; ensure sufficient entropy (32 random bytes as practical default); never hardcode or use guessable passwords.
- [ ] **Fix tag length by policy**; default to full **32-byte** HMAC-SHA256, Base64-decode, and compare bytes using a suitable function.
- [ ] Maintain a version/algorithm allowlist; algorithm and key ID must match server configuration; never fall back to weak algorithms on verification failure.
- [ ] Canonical request protects method, URI, audience, signed headers, and body bytes/hash per contract; reject ambiguous bytes/parses.
- [ ] Timestamp and nonce are signed and server checks replay with an atomic nonce store; idempotency protects side effects.
- [ ] Implement key rotation, validity windows, revocation, and key isolation per client/audience.
- [ ] Gateways/proxies do not alter signed semantics, or verification occurs at a trusted boundary prior to rewrites.
- [ ] Backend enforces authorization after authentication; HTTPS, rate limiting, and safe logging are deployed separately.

**Key takeaway:** Choosing **HMAC-SHA256 with a high-entropy secret and full tags** is a solid foundation, yet **actual security strength is a property of the entire protocol**. A strong hash cannot rescue weak keys, arbitrary tag truncation, algorithm downgrades, omitted URI/body canonical fields, replayed requests, or missing backend authorization.

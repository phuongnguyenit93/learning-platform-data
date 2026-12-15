# Designing Signed Messages with Unified Context in Java

> **Java 15+ Hands-on**: build digitally signed inter-service messages that bind the same **context** between signer and verifier, preventing signatures from being reused across different purposes, tenants, or receiving services. The example uses Ed25519 in the Java Cryptography Architecture (JCA), available since JDK 15 (JEP 339) and still supported in current Java. The program runs standalone without external libraries.

## 1. The Problem: Same Payload, Different Context

Suppose a service creates the message `order=42;amount=100` for an **order approval** action. If only the raw payload is signed, another system could interpret those exact same bytes as an **order cancellation** request or send them to a different tenant. A valid signature on a payload does not by itself state where that message is authorized to be used.

A **unified context** is a shared contract between signer and verifier explicitly stating which **protocol, version, purpose, tenant, issuer, and audience** a message belongs to. The context must become **part of the signed data**, and the verifier must compare it against a value **configured/trusted at the processing point**.

Example business context:

| Property | Illustrative Value | Protective Meaning |
| --- | --- | --- |
| Protocol/format | `signed-message/v1` | Distinguishes from other signature formats; acts as domain separation |
| Algorithm | `Ed25519` | Pins signing/verification algorithm; never let sender pick arbitrary algorithms |
| `purpose` | `orders.approve.v1` | Valid only for the approval operation |
| `tenant` | `tenant-42` | Scopes message to a single data space |
| `issuer` | `orders-service` | Authorized issuing principal name |
| `audience` | `fulfillment-service` | Only the intended target service may process it |
| `keyId` | `orders-2026-11` | Identifies which public key to fetch from the **trusted** keystore |

The exact same payload and signature **must not** be accepted when `purpose` shifts from `orders.approve.v1` to `orders.cancel.v1`; changing `tenant`, `issuer`, or `audience` must also be rejected. Altering any signed field causes signature verification to fail unless an attacker possesses the valid private key.

**Terminology note:** "context" here means **cryptographically bound business context**, not `ThreadLocal`, logging MDC, or environment variables. We use standard JCA **Ed25519** over all context-bearing data. This is domain separation **at the application message-format layer**, not a claim of using the cryptographic `Ed25519ctx` algorithm variant.

## 2. Guarantees a Signature Actually Provides

With asymmetric digital signatures:

1. The issuer signs a deterministic byte sequence with its **private key**.
2. The recipient looks up the **trusted public key** for `keyId`, reconstructs the **exact same byte sequence**, and verifies the signature.
3. On success, there is evidence that the signed data was not modified and the signature was produced by the private key matching the trusted public key, under cryptographic and key-security assumptions.
4. The recipient must still evaluate **authorization**, context, expiration, replay protection, and business-data validity **before execution**.

Signatures **do not encrypt** data: a signed payload can still be read in transit. Over a network, use TLS/HTTPS or another appropriate secure transport. Signatures also **do not inherently prevent replay**: an attacker capturing a valid message can re-send it verbatim unless the receiver blocks duplicate nonces or enforces idempotency.

Distinction from HMAC: HMAC uses a **shared secret key** (e.g., `HmacSHA256`); any party holding the key can forge a MAC. Asymmetric signatures allow recipients to hold only the public key, limiting signing-key exposure. Choose based on your trust model; this exercise uses Ed25519 so verifiers never need the private key.

## 3. Message Contract: What Must Be Included in the Signature

A signed message (envelope) should define its fields explicitly:

| Component | How It Is Protected | Rules |
| --- | --- | --- |
| `format/version` | Included in signed bytes | Format changes must bump version with clear compatibility rules |
| `algorithm` | Fixed by policy and bound in frame | Reject disallowed algorithms; especially never accept `"none"` from external data |
| `keyId` | Included in signed bytes; looked up in trusted keyring | Never fetch public keys from untrusted URLs inside the envelope |
| `purpose,tenant,issuer,audience` | Included in signed bytes; matched against trusted context | Reject messages with wrong purpose, tenant space, or recipient |
| `issuedAt` | Included in signed bytes | UTC epoch seconds; enforce allowable clock skew |
| `expiresAt` | Included in signed bytes | Reject expired messages; cap maximum TTL |
| `nonce` | Included in signed bytes | Cryptographically random and unique per message |
| `payload` | Sign the **exact bytes** the app will process | Do not normalize or alter payload after verification |
| `signature` | Signature over all fields above | Never include the signature inside the signed data itself |

In this exercise: `format = signed-message/v1`, algorithm fixed to `Ed25519`, nonce is 16 bytes from `SecureRandom`, sample lifetime is 120 seconds, and the verifier's maximum allowed TTL is 300 seconds. These are **illustrative policy numbers**, not universal lifetimes for all systems.

### Safe Processing Order

```text
Signer:
Canonical context + keyId + timestamps + nonce + payload bytes
    -> single deterministic encoder
    -> Ed25519 sign with private key
    -> send envelope with signature

Verifier:
Read envelope with size limits
    -> obtain expectedContext from trusted route/config
    -> check context, keyId, timestamps, sizes
    -> look up trusted public key
    -> re-encode the exact same frame
    -> Ed25519 verify signature
    -> atomically check/record nonce
    -> validate schema & business permissions
    -> execute once, with idempotency where needed
```

Never copy `expectedContext` directly from the sender's `context` field and consider the context verified. The sender declares context so it gets signed; **the receiver knows which context is permitted** at its endpoint/job/handler and compares against that signed declaration.

## 4. "Signing the Same Message" Means Signing the Exact Same Byte Sequence

Two programs cannot verify each other's signatures if they concatenate fields differently. Common pitfalls:

- Concatenating `"tenant=" + tenant + "|purpose=" + purpose + payload` without framing: delimiters inside values create ambiguity.
- Relying on `Map.toString()`, nondeterministic JSON key order, `Object.hashCode()`, or default object representations.
- Calling `String.getBytes()` without specifying a charset: varies by environment.
- Signing JSON and then parsing/re-serializing before verification without identical canonicalization rules.
- Signing a trimmed string while processing the untrimmed string; two components see different data.

### Deterministic Binary Format Used Here

Each string field is encoded to UTF-8 via `StandardCharsets.UTF_8`; the encoder writes a **4-byte length** (`DataOutputStream.writeInt`, big-endian) followed by the exact content bytes. Both timestamps are 8-byte big-endian `long` values (UTC epoch seconds); nonce and payload also carry 4-byte length prefixes.

The field order in `signedBytes` is **fixed**:

```text
len("signed-message/v1") + bytes("signed-message/v1")
len("Ed25519")          + bytes("Ed25519")
len(keyId)              + bytes(keyId)
len(purpose)            + bytes(purpose)
len(tenant)             + bytes(tenant)
len(issuer)             + bytes(issuer)
len(audience)           + bytes(audience)
issuedAt: 8 bytes big-endian
expiresAt: 8 bytes big-endian
len(nonce)              + nonce bytes
len(payload)            + payload bytes
```

`len` here is always the count of **UTF-8 bytes** or binary bytes, never `String.length()`. Length-prefixed framing eliminates ambiguity between `("ab","c")` and `("a","bc")`. Do not use `DataOutputStream.writeUTF()` for this protocol because it uses **modified UTF-8**, not standard UTF-8.

**The wire transport format** may be JSON/CBOR/Protobuf carrying the envelope fields and Base64url signature. That is only the transport layer: **the bytes signed must still be the output of the encoder specified above**, not arbitrary serializer JSON. When implementing an external parser, validate total byte limits, non-negative lengths, valid UTF-8, required fields, duplicate fields, and format version **before allocating/copying**. The Java example below models the envelope **in memory to focus on signature design**, not as a full wire-protocol parsing library.

If you need to sign textual JSON across systems, adopt a formal canonicalization standard (e.g., JSON Canonicalization Scheme, RFC 8785) or sign the exact wire body bytes and process **those exact bytes**; never invent custom canonicalization without cross-language testing. Unicode normalization must also be an explicit part of the contract, never silently applied on only one side.

## 5. Complete Example: Signing, Verification, and Ten Checks

Create **`SignedContextDemo.java`**. The program uses only standard APIs available since Java 15; compiling on Java 17+ also works. Its goal is to demonstrate **consistent, independent context between signer and verifier**, deterministic byte framing, key/algorithm allowlisting, and protection against field tampering and replay.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Base64;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class SignedContextDemo {
    private static final String ALG = "Ed25519";
    private static final String KEY_ID = "orders-2026-11";
    private static final int MAX_PAYLOAD = 4096;

    static final class Context {
        final String purpose, tenant, issuer, audience;

        Context(String purpose, String tenant, String issuer, String audience) {
            this.purpose = purpose;
            this.tenant = tenant;
            this.issuer = issuer;
            this.audience = audience;
        }
    }

    static final class Envelope {
        final Context context;
        final String keyId;
        final long issuedAt, expiresAt;
        final byte[] nonce, payload, signature;

        Envelope(Context context, String keyId, long issuedAt, long expiresAt,
                 byte[] nonce, byte[] payload, byte[] signature) {
            this.context = context;
            this.keyId = keyId;
            this.issuedAt = issuedAt;
            this.expiresAt = expiresAt;
            this.nonce = nonce.clone();
            this.payload = payload.clone();
            this.signature = signature.clone();
        }
    }

    static void writePart(DataOutputStream out, byte[] data) throws IOException {
        out.writeInt(data.length);
        out.write(data);
    }

    static void writeString(DataOutputStream out, String value) throws IOException {
        writePart(out, value.getBytes(StandardCharsets.UTF_8));
    }

    static byte[] signedBytes(Envelope msg) throws IOException {
        ByteArrayOutputStream raw = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(raw);
        writeString(out, "signed-message/v1");
        writeString(out, ALG);
        writeString(out, msg.keyId);
        writeString(out, msg.context.purpose);
        writeString(out, msg.context.tenant);
        writeString(out, msg.context.issuer);
        writeString(out, msg.context.audience);
        out.writeLong(msg.issuedAt);
        out.writeLong(msg.expiresAt);
        writePart(out, msg.nonce);
        writePart(out, msg.payload);
        out.flush();
        return raw.toByteArray();
    }

    static Envelope sign(Context context, byte[] payload, long now,
                         PrivateKey privateKey) throws Exception {
        byte[] nonce = new byte[16];
        new SecureRandom().nextBytes(nonce);

        Envelope draft = new Envelope(
                context, KEY_ID, now, now + 120, nonce, payload, new byte[0]);

        Signature signer = Signature.getInstance(ALG);
        signer.initSign(privateKey);
        signer.update(signedBytes(draft));

        return new Envelope(context, KEY_ID, now, now + 120,
                nonce, payload, signer.sign());
    }

    static boolean same(Context a, Context b) {
        return a.purpose.equals(b.purpose)
                && a.tenant.equals(b.tenant)
                && a.issuer.equals(b.issuer)
                && a.audience.equals(b.audience);
    }

    static boolean verify(Envelope msg, Context expected,
                          Map<String, PublicKey> trustedKeys, long now,
                          Set<String> usedNonces) throws Exception {
        if (!same(msg.context, expected)) return false;

        PublicKey key = trustedKeys.get(msg.keyId);
        if (key == null || msg.nonce.length != 16
                || msg.signature.length != 64 || msg.payload.length > MAX_PAYLOAD) {
            return false;
        }

        long ttl;
        try {
            ttl = Math.subtractExact(msg.expiresAt, msg.issuedAt);
        } catch (ArithmeticException ex) {
            return false;
        }

        if (ttl < 1 || ttl > 300 || msg.issuedAt > now + 60
                || now >= msg.expiresAt) return false;

        Signature verifier = Signature.getInstance(ALG);
        verifier.initVerify(key);
        verifier.update(signedBytes(msg));
        if (!verifier.verify(msg.signature)) return false;

        String replayKey = msg.keyId + ":" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(msg.nonce);
        return usedNonces.add(replayKey);
    }

    static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println("PASS " + name);
    }

    public static void main(String[] args) throws Exception {
        long now = 1_800_000_000L; // Fixed clock for repeatable tests.
        KeyPair pair = KeyPairGenerator.getInstance(ALG).generateKeyPair();
        Map<String, PublicKey> trusted = Map.of(KEY_ID, pair.getPublic());

        Context approval = new Context(
                "orders.approve.v1", "tenant-42",
                "orders-service", "fulfillment-service");
        Context cancellation = new Context(
                "orders.cancel.v1", "tenant-42",
                "orders-service", "fulfillment-service");

        byte[] payload = "order=42;amount=100"
                .getBytes(StandardCharsets.UTF_8);
        Envelope msg = sign(approval, payload, now, pair.getPrivate());
        Set<String> seen = new HashSet<>();

        check("valid", verify(msg, approval, trusted, now, seen));
        check("replay-rejected", !verify(msg, approval, trusted, now, seen));
        check("wrong-expected-context-rejected", !verify(
                msg, cancellation, trusted, now, new HashSet<>()));

        Envelope retagged = new Envelope(
                cancellation, msg.keyId, msg.issuedAt, msg.expiresAt,
                msg.nonce, msg.payload, msg.signature);
        check("retagged-context-rejected", !verify(
                retagged, cancellation, trusted, now, new HashSet<>()));

        Envelope tampered = new Envelope(
                msg.context, msg.keyId, msg.issuedAt, msg.expiresAt,
                msg.nonce, "order=42;amount=999"
                .getBytes(StandardCharsets.UTF_8), msg.signature);
        check("tampered-payload-rejected", !verify(
                tampered, approval, trusted, now, new HashSet<>()));

        Envelope changedExpiry = new Envelope(
                msg.context, msg.keyId, msg.issuedAt, msg.expiresAt + 1,
                msg.nonce, msg.payload, msg.signature);
        check("changed-expiry-rejected", !verify(
                changedExpiry, approval, trusted, now, new HashSet<>()));

        check("expired-rejected", !verify(
                msg, approval, trusted, now + 121, new HashSet<>()));

        Envelope badKid = new Envelope(
                msg.context, "unknown-key", msg.issuedAt, msg.expiresAt,
                msg.nonce, msg.payload, msg.signature);
        check("unknown-key-rejected", !verify(
                badKid, approval, trusted, now, new HashSet<>()));

        PublicKey incorrectKey = KeyPairGenerator.getInstance(ALG)
                .generateKeyPair().getPublic();
        check("wrong-public-key-rejected", !verify(
                msg, approval, Map.of(KEY_ID, incorrectKey),
                now, new HashSet<>()));

        Envelope changedNonce = new Envelope(
                msg.context, msg.keyId, msg.issuedAt, msg.expiresAt,
                new byte[16], msg.payload, msg.signature);
        check("changed-nonce-rejected", !verify(
                changedNonce, approval, trusted, now, new HashSet<>()));

        System.out.println("All 10 checks passed.");
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 SignedContextDemo.java
java SignedContextDemo
```

**Exact output** of the checks (keys and nonces are random, so they are not printed):

```text
PASS valid
PASS replay-rejected
PASS wrong-expected-context-rejected
PASS retagged-context-rejected
PASS tampered-payload-rejected
PASS changed-expiry-rejected
PASS expired-rejected
PASS unknown-key-rejected
PASS wrong-public-key-rejected
PASS changed-nonce-rejected
All 10 checks passed.
```

The program was verified on OpenJDK 24. All expected positive checks passed, and all negative checks were confirmed to **return false**. On failure, `check` throws `AssertionError` instead of printing `PASS`.

**Explanation of key code decisions:**

1. `KeyPairGenerator.getInstance("Ed25519")` generates keys for the demo; only the signer uses the private key, while the receiver keeps the public key in `trusted`. In production, two processes should never generate ad-hoc key pairs on each run and blindly trust arbitrary keys.
2. `signedBytes` is the **single** canonical definition across all protocol participants. It signs `ALG`, `keyId`, all four context fields, both timestamps, the nonce, and the payload. `signature` is excluded from the signed input.
3. `same(msg.context, expected)` enforces that **the message's context** matches **the receiver's expected context**. `expected` must come from configuration/endpoints/routes controlled by the receiver.
4. Even if an attacker mutates `msg.context` to match another endpoint (`retagged-context`), verification still fails because `signedBytes` changed. This prevents **cross-purpose** signature reuse.
5. `trustedKeys.get(msg.keyId)` fetches the key from a **trusted keyring**; `keyId` is merely a lookup key, not proof of trust. Any key absent from the map is rejected.
6. Checking `issuedAt`, `expiresAt`, and `ttl` blocks expired messages or absurd lifetimes. The demo fixes `now` for repeatability; production must read a reliable UTC clock like `Instant.now().getEpochSecond()` and define a clock-skew policy.
7. `SecureRandom` generates the nonce, which is signed and used for replay protection. `usedNonces.add` returns `false` if already seen: the demo uses a single **in-JVM** `HashSet`, which does not prevent replay across multiple instances or restarts.
8. Byte arrays are `clone()`d when constructing `Envelope` so external callers cannot mutate contents through input arrays after signing. A real parser/wire adapter must also validate nulls, types, lengths, and UTF-8 before building an envelope.

### Why Must Signer and Verifier Share the Same Context and Encoder?

If the signer uses `purpose = orders.approve.v1` while the verifier expects `orders.cancel.v1`, then even for identical payloads, **the values being verified must differ**. If two apps sign JSON with different field orderings or one converts UTF-8 to another encoding, signatures will not match even when data looks identical visually. Therefore, establish a **versioned format contract**, shared code/tests, or cross-language golden vectors.

Never "fix" mismatched signatures by dropping context from `signedBytes`; doing so opens the door to cross-purpose signature reuse.

## 6. Negative Testing Against a Threat Matrix

| Scenario | Change vs. Signed Message | Expected Result | Reason |
| --- | --- | --- | --- |
| Valid | Unchanged; matching context/key | Accepted first time | Byte frame and signature match |
| Replay | Exact message re-sent | Rejected | Nonce already recorded |
| Wrong endpoint/purpose | Verifier expects different context | Rejected | Received context != trusted context |
| Context retagging | Mutate purpose in envelope and send to new endpoint | Rejected | Signed bytes changed; signature fails |
| Amount tampering | Modify payload while keeping signature | Rejected | Integrity violated |
| Unauthorized extension | Modify `expiresAt` | Rejected | Timestamp is signed |
| Expired packet | Signature intact, current time past expiry | Rejected | Time policy independent of signature validity |
| Unknown key | `keyId` not in keyring | Rejected | No trust anchor |
| Wrong key | Valid `keyId` with wrong public key | Rejected | Signature fails verification |
| Modified nonce | Replace nonce while keeping signature | Rejected | Nonce is inside signed data |

Additional tests can mutate `tenant`, `issuer`, `audience`, version, field order, accented Unicode strings, null bytes, empty payloads, oversized payloads, and key rotation. For any **post-signing** mutation of a protected field, verification must fail unless a new message is created and validly re-signed.

Cross-language testing should maintain golden vectors: fixed context, fixed test key, nonce, timestamps, and payloads containing Vietnamese Unicode and binary bytes; all implementations must produce the **exact same framed byte array**. With Ed25519 on the same key and message, the signature is also deterministic; never ship test private keys to production. Golden vectors catch framing and UTF-8 bugs before production incidents occur.

## 7. Proper Replay Prevention in Multi-Instance Systems

A `HashSet` is only for demonstration. In real deployments:

1. Generate nonces from `SecureRandom` with sufficient length; 16 bytes gives 128 bits of entropy here. Never substitute `Random` or timestamps alone for a nonce.
2. On receipt, verify signature, context, and timestamps before accepting the nonce. Scope nonce lookups by an appropriate trust namespace, such as `issuer`/`tenant`/`keyId` plus the verified nonce.
3. Use an **atomic insert-if-absent** operation in shared storage (e.g., Redis set-if-not-exists with expiration, or a database unique constraint). Separate `contains` followed by `add` introduces a race condition.
4. Retain nonce records at least long enough that valid messages cannot be replayed; account for clock skew, timeouts, retries, and system behavior.
5. For legitimate client retries, define an idempotency key and policy to return the same business result or block duplicates. **Replay prevention** and **business idempotency** are related but not identical.
6. Enforce a reasonably short TTL; do not accumulate nonces indefinitely. If the nonce store is unavailable for sensitive operations, define explicit fail-closed handling or a designed safety strategy.

Never rely solely on `issuedAt` for replay protection. The same signed message could still be replayed hundreds of times within its validity window.

## 8. Managing Keys and Context Across the System

**Lifecycle of a `keyId`:**

- Keep Ed25519 private keys in a secure secret store/KMS/HSM as required, restricting signing permissions by role; never store them in source code, public configs, logs, query strings, or shared files.
- Publish public keys over an authenticated channel bound to permitted `issuer`/`tenant`/`purpose`/`audience`. Simply seeing a `keyId` in a packet never makes that key trustworthy.
- During key rotation, publish the new `keyId` and public key to verifiers first, switch signers to the new key, keep old keys only while unexpired messages remain valid, and maintain an emergency revocation procedure.
- Separate signing keys across test, staging, and production environments. Even when a public key is permitted for multiple use cases, **signed context and expected context** must still be enforced at every handler.
- When certificates or trust hierarchies are required, validate certificate chains, validity periods, key usage, and trust anchors; a payload signature itself does not replace verifying key provenance.

**Lifecycle of a context:**

- Name purposes with stable namespaces and versions (e.g., `orders.approve.v1`) rather than mutable human-language descriptions.
- Both producer and consumer share one specification for algorithm, encoding, field order, charset, time policy, and context rules; each side may implement independently while honoring the same contract.
- Verifiers maintain a route/job -> expected context mapping from trusted configuration rather than letting callers select all permissions.
- When business semantics change, bump the purpose/version and run a time-bounded compatibility window instead of silently reusing an old version with new semantics.
- Sign any additional fields affecting decisions: HTTP method, path, content-type, resource ID, scopes, or schema version when they govern handling. For HTTP signatures, consider the current RFC 9421 standard rather than inventing an ad-hoc HTTP signing scheme.

## 9. Payload Validation and Processing Order

A valid signature **does not mean the payload is safe**. After verification:

- Parse the payload against a versioned schema, validating size, types, required fields, and value bounds.
- Verify the issuer's business authorization for the signed tenant/resource/action. Holding a valid private key does not grant access to every order or tenant.
- Confirm that resources referenced in the payload belong to the valid tenant and entity, preventing cross-tenant/confused-deputy bugs.
- Parse and process **the exact verified payload bytes**; never re-fetch payload from an external URL or use another copy altered after verification.
- Design message handling with transactions/idempotency so a network error on response does not execute sensitive operations twice.
- Do not expose details like "signature failed at byte X" or leak key material in errors/logs. Log sufficient diagnostics such as reason codes, request IDs, sanitized issuer/kid, and failure counts; avoid logging secrets or sensitive payloads.

The demo's text `order=42;amount=100` is purely **sample payload bytes**. Real systems should use a defined schema rather than semicolon-delimited strings, enforcing allowlists and object validation after verification.

## 10. Common Mistakes and Fixes

| Implementation Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Signing only payload, omitting purpose/tenant/audience | Valid signature reused on another endpoint or tenant | Include context in frame; verifier supplies trusted expected context |
| Signature omits keyId/timestamp/nonce | Metadata can be altered without invalidating signature | Sign every field influencing processing |
| Verifier trusts public-key URL or algorithm from message | Key substitution / algorithm confusion | Look up `kid` in trusted keyring; allowlist algorithm by policy |
| Joining strings with unescaped delimiters | Ambiguous framing | Use length-prefixes, deterministic encoding, or canonicalization |
| Using default charset, altering line endings, mismatched normalization | Signer and verifier see different bytes | Mandate UTF-8 and sign exact bytes |
| Treating valid signature as authorization for action | Confused deputy / unauthorized action | Check issuer, audience, tenant, resource, and permissions |
| Not checking nonces | Valid messages can be replayed | Signed random nonce + atomic replay store with TTL |
| Caching nonces locally in a cluster | Cross-instance replay | Shared store with unique keys and atomicity |
| No cap on TTL or clock skew | Old messages or far-future expiries accepted | Sign timestamps; enforce max TTL + clock skew |
| Using `MessageDigest` to "sign" | Hashes do not prove origin | Use `Signature` or HMAC appropriate to the trust model |
| Using legacy RSA padding/MD5/SHA-1 from old snippets | Technical risks and violates current security policy | Use approved modern algorithms/modes like Ed25519 or appropriate RSASSA-PSS |
| Signing an object then re-serializing differently before sending | Verifier fails or processes different data | Specify wire format; reconstruct single canonical frame |
| Rolling custom HTTP auth when a standard exists | Poor interoperability and missing signed components | Review RFC 9421 (HTTP Message Signatures) and protocol standards |

Another cryptography rule: never invent schemes like `SHA-256(payload + secret)` instead of signatures/HMAC; never use `hashCode()` as a signature. Never use `Random` in place of `SecureRandom`. Do not assume signatures provide confidentiality or prevent a compromised key holder from sending maliciously valid business messages.

## 11. Self-Check and Hands-on Extensions

**Q1.** Two endpoints `orders.approve.v1` and `orders.cancel.v1` both accept `order=42`. What goes wrong if only the payload is signed?  
**Answer:** A signature from the first endpoint remains cryptographically valid at the second if the same key is trusted. You must sign the purpose and verify expected context.

**Q2.** Why sign both `expiresAt` and `nonce`?  
**Answer:** So expiry cannot be extended and nonces cannot be swapped without invalidating the signature. Verifiers enforce expiration and use the nonce against replay.

**Q3.** Does `keyId` inside an envelope prove that the public key is valid?  
**Answer:** No. It is only a lookup label; the verifier needs a trusted key source and issuer/audience/purpose policy.

**Q4.** Why do `"ab" + "c"` and `"a" + "bc"` illustrate a serialization risk?  
**Answer:** Both unframed concatenations yield `"abc"` despite representing different field tuples. Length-prefixing eliminates that ambiguity.

**Q5.** A validly signed payload arrives twice within 5 seconds. Why might the second delivery need rejection?  
**Answer:** The signature is still valid, yet business side effects could run twice. Use a nonce replay store combined with idempotency/transactions as needed.

**Extension exercises:**

1. Add tests mutating `tenant`, `issuer`, `audience`, and `keyId` after signing; all must be rejected.
2. Write a decoder for the length-prefixed frame that rejects negative lengths, oversized fields, invalid UTF-8, and missing/extra fields; test round-trip across two processes.
3. Build byte-level golden vectors for Vietnamese UTF-8 and binary payloads; verify parity between Java and another language.
4. Replace `HashSet` with an atomic insert-if-absent store with TTL and test two concurrent requests carrying the same nonce so only one succeeds.
5. Implement key rotation with two coexisting public keys for a short window; reject a revoked key even when its prior signature is mathematically valid.
6. Wire signed context into a real handler, ensuring resource ID, action, tenant, audience, expiry, and application-layer authorization are enforced.

## 12. Official and Current References

- [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): EdDSA/Ed25519 in JDK 15.
- [Oracle Java SE 25 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names for `KeyPairGenerator`, `Signature`, and JCA.
- [Oracle Java SE 25 — Signature API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `initSign`, `initVerify`, `update`, `sign`, and `verify`.
- [Oracle Java SE 25 — KeyPairGenerator API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html): generating key pairs with configured providers.
- [Oracle Java SE 25 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): overview of engine classes and JCA providers.
- [IETF RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421.html): covers decision-affecting fields, HTTP signing, replay protection, nonces, and timestamps for standard HTTP signing.
- [IETF RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): example of deterministic JSON canonicalization for signing structured content.

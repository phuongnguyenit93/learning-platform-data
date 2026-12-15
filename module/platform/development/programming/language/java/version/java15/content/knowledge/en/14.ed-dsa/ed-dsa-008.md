# The Security Boundary Between a Valid Signature and a Trusted Identity (EdDSA, Java 15+)

> **Parent topic: EdDSA.** Java 15 added EdDSA support under JEP 339, including Ed25519 and Ed448. When `Signature.verify(...)` returns `true`, the cryptographic conclusion is strictly: **the signature matches the exact message and the public key used for verification** (under the selected algorithm and provider). It **does not by itself answer** whom that public key belongs to, what permissions the signer has, whether the message fits the intended context, or whether it is still valid. The boundary between these two concerns is one of the most critical points in designing digital signature systems.

This lesson focuses on APIs and principles still applicable in modern Java. The standalone programs below compile with `javac --release 17` using standard JCA/JDK APIs with no third-party libraries.

## Objectives

After this lesson, you will be able to:

1. Distinguish **cryptographic validity**, **trusted public-key binding**, **authenticated identity**, and **authorization**.
2. Explain why a message stating `issuer=admin` with a mathematically valid Ed25519 signature could still have been **self-signed by an attacker** using their own private key.
3. Use `KeyPairGenerator` and `Signature` to sign and verify data with Ed25519/Ed448 without mistaking a sender-supplied public key for a trusted key.
4. Understand public key pinning, out-of-band key registries provisioned via trusted channels, or PKIX/X.509 certificate chain validation, avoiding "self-asserted" identity.
5. Bind purpose, protocol version, issuer, audience, action, expiry, and nonce into the **signed bytes**.
6. Defend against key substitution, algorithm confusion, replay, context confusion, over-privileged signers, and canonicalization ambiguity.
7. Build tests distinguishing **a valid signature from an untrusted key**, **a valid signature from a trusted signer lacking permission**, and **a valid signature that is expired or replayed**.

## 1. Four Layers That Must Not Be Equated

Consider a deployment service receiving a request:

~~~text
issuer=release-service
audience=deploy-api
action=publish
artifact=build-42
~~~

The sender attaches a public key, a signature, and claims "I am release-service." If the server executes:

~~~java
// Illustrative snippet showing untrusted logic; not a standalone program.
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKeyFromRequest);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureFromRequest);
~~~

then `valid == true` may only prove **the sender holds the private key matching the very public key they just supplied**. An attacker can equally generate a key pair, sign the message, and send their own public key.

Separate the concerns:

| Layer | Question to answer | Guaranteed by `Signature.verify` alone? |
| --- | --- | --- |
| **1. Integrity / cryptographic signature** | Do these exact message bytes and signature match this public key? | **Yes**, given the right algorithm and completed verification |
| **2. Trusted key provenance** | Did the public key come from a trust store, pin, or validated certificate chain, or arbitrarily from the attacker? | **No** |
| **3. Identity bound to the key** | Which service, user, tenant, or hostname did a trusted authority bind this key to? | **No** |
| **4. Application policy** | Is that identity authorized to perform this action, for this audience, at this time, with an unused nonce? | **No** |

**Mental model:**

~~~text
Valid signature under public key K
              ≠
K is trusted by the application
              ≠
K is bound to identity X
              ≠
X is authorized to perform action A

Acceptance decision =
  valid signature under a trusted key
  + key bound to the appropriate identity
  + valid signed context/content
  + policy, expiration, and anti-replay satisfied
~~~

EdDSA signatures do not encrypt data: a valid signature **does not guarantee confidentiality**. Nor does it automatically prove a specific human saw and approved the content: if a private key is stolen, shared, or used by an automated signer, messages can still carry valid signatures.

## 2. Current EdDSA APIs in Java

Java provides standard JCA algorithms:

| Purpose | API | Algorithm names used in this lesson |
| --- | --- | --- |
| Generate key pairs | `KeyPairGenerator.getInstance(...)` | `"Ed25519"` or `"Ed448"` |
| Sign and verify signatures | `Signature.getInstance(...)` | `"Ed25519"` or `"Ed448"` |
| Parse public keys from SubjectPublicKeyInfo bytes | `KeyFactory.getInstance(...)` | `"Ed25519"` / `"Ed448"` |
| Represent public keys in code | `PublicKey`, `X509EncodedKeySpec` | `getEncoded()` holds SPKI-encoded bytes |
| Algorithm family name | `"EdDSA"` | Do not let the sender choose arbitrarily |

**Ed25519 and Ed448 are distinct signature algorithms**, not interchangeable aliases; keys and signatures must use the matching variant. Accept only algorithms configured in the application's **trust policy**.

### 2.1. Signing and Verification Flow

~~~text
Signer (provisioned with a key per policy):
  (private key, message bytes)
          |
  Signature("Ed25519").initSign(privateKey)
  update(messageBytes)
  sign()
          |
       signature

Verifier:
  authoritative key registry / trusted certificate
          |
       trusted public key K
          |
  Signature("Ed25519").initVerify(K)
  update(EXACT same message bytes)
  verify(signature)
          |
       true / false
          |
  Only if true AND trust/identity/policy checks ALL PASS:
       accept request
~~~

`Signature.verify()` may return `false` for a mismatched signature or throw an exception on invalid keys, malformed signatures, or engine failures. **Fail closed**: never turn an exception into `true`, and never ignore errors to retry another algorithm specified by the request.

### 2.2. Do Not Alter Data Before or After Verification

Signatures are computed over a **byte sequence**, not the abstract meaning of JSON, XML, or an object. Transformations such as changing encoding, replacing newlines, reordering JSON fields, normalizing Unicode, or stripping whitespace can alter bytes and break verification.

If a protocol signs structured content, it must define explicitly:
- Encoding, typically UTF-8.
- Representation/canonical serialization (or signing raw payload bytes).
- Lengths, field ordering, field types, and size limits.
- Whether any fields fall outside the signature. Pay special attention to `issuer`, `kid`, `audience`, `action`, `expires`, and `nonce`.
- Message version and purpose/domain.

Never use `Map.toString()`, `HashMap` iteration order, or unescaped/unlength-prefixed concatenation as canonical serialization.

## 3. Example 1: Valid Signature, Forged Identity

We generate **two Ed25519 key pairs**:
- `trusted`: the private/public keys of `release-service`, assuming its public key was provisioned from a **trusted out-of-band source**.
- `attacker`: an entirely separate key pair generated by an attacker.

Both can sign the same message claiming `issuer=release-service`. Verification under the attacker's key succeeds cryptographically, yet grants no right to claim the `release-service` identity.

### 3.1. Standalone Code — `Ed25519IdentityBoundaryDemo.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class Ed25519IdentityBoundaryDemo {
    static byte[] sign(PrivateKey privateKey, byte[] data) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(data);
        return signer.sign();
    }

    static boolean verify(PublicKey key, byte[] data, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPair trusted = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        KeyPair attacker = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();

        byte[] claim = ("domain=release-approval/v1\n"
                + "issuer=release-service\n"
                + "audience=deploy-api\n"
                + "action=publish\n").getBytes(StandardCharsets.UTF_8);

        byte[] attackerSignature = sign(attacker.getPrivate(), claim);
        byte[] trustedSignature = sign(trusted.getPrivate(), claim);

        System.out.println("attackerKeyVerifies=" +
                verify(attacker.getPublic(), claim, attackerSignature));
        System.out.println("trustedKeyRejectsAttackerSignature=" +
                !verify(trusted.getPublic(), claim, attackerSignature));
        System.out.println("trustedSignatureVerifies=" +
                verify(trusted.getPublic(), claim, trustedSignature));

        byte[] changed = claim.clone();
        changed[changed.length - 2] = (byte) 'X';
        System.out.println("changedBytesRejected=" +
                !verify(trusted.getPublic(), changed, trustedSignature));

        byte[] transportedSpki = attacker.getPublic().getEncoded();
        PublicKey decoded = KeyFactory.getInstance("Ed25519")
                .generatePublic(new X509EncodedKeySpec(transportedSpki));

        System.out.println("decodedUntrustedKeyStillVerifies=" +
                verify(decoded, claim, attackerSignature));
        System.out.println("decodedKeyEqualsPinned=" +
                Arrays.equals(decoded.getEncoded(),
                        trusted.getPublic().getEncoded()));
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac --release 17 -encoding UTF-8 Ed25519IdentityBoundaryDemo.java
java Ed25519IdentityBoundaryDemo
~~~

**Exact stdout** (verified on JDK 24):

~~~text
attackerKeyVerifies=true
trustedKeyRejectsAttackerSignature=true
trustedSignatureVerifies=true
changedBytesRejected=true
decodedUntrustedKeyStillVerifies=true
decodedKeyEqualsPinned=false
~~~

### 3.2. Interpreting the Results Correctly

**`attackerKeyVerifies=true`:** The attacker knows their own private key and created a valid signature. Nothing is surprising here: anyone can generate an Ed25519 key pair and sign whatever they want.

**`trustedKeyRejectsAttackerSignature=true`:** When the same message and attacker signature are checked against the **pinned public key of `release-service`**, verification fails. That is the trust boundary.

**`trustedSignatureVerifies=true`:** The signature created by the private key paired with the pinned public key verifies cleanly. Still, **authorization** must be checked separately; never grant privileges solely from this `true`.

**`changedBytesRejected=true`:** Altering a single payload byte invalidates the signature. A signature protects the **signed byte representation**; if business logic parses or transforms content, the application must enforce consistent rules.

**`decodedUntrustedKeyStillVerifies=true`:** An attacker-supplied public key in SubjectPublicKeyInfo bytes can be parsed by `KeyFactory` into a `PublicKey` and still verify the attacker's signature. **Parsing or deserializing a key does not make it a trusted key.**

**`decodedKeyEqualsPinned=false`:** The attacker's SPKI bytes do not match the pinned key. In the demo, `Arrays.equals` suffices to show the two public keys differ; in security-critical code, compare key material/identifiers against trusted records, and when comparing secrets use constant-time comparisons against timing leakage. Preventing key substitution relies primarily on a **trusted key source**, not the comparison function itself.

> In the demo, `trusted` and `attacker` are generated fresh on each run purely for illustration. In a real system, `release-service`'s trusted key must be **provisioned and distributed through a trusted process**, never minted on the fly per request.

## 4. Why Attaching a Public Key or Certificate Does Not Prove Identity

### 4.1. Request-Supplied Public Keys Are Untrusted Input

This design is vulnerable to key substitution:

~~~text
Request:
  claimed_issuer = "release-service"
  public_key = <attacker's Ed25519 public key>
  payload = <attacker-chosen bytes>
  signature = Sign(attacker_private, payload)

Server:
  Verify(public_key FROM REQUEST, payload, signature) == true
  => (WRONG) authenticated_issuer = "release-service"
~~~

The server merely proved the attacker holds the private key matching the public key the attacker sent. **There is no trusted link between that public key and `release-service`.**

**Correct design:** The server retrieves the public key from a **trusted registry** provisioned out-of-band, or bound to a certificate chain validated up to a trusted trust anchor. A payload may carry `kid` as a **lookup hint** inside that registry, but `kid` alone does not confer trust.

### 4.2. Key Pinning / Registry per Service or Tenant

An internal system might store:

~~~text
trusted signer registry (securely configured/provisioned):
  kid: "prod-key-1"
  algorithm: Ed25519
  principal: "release-service"
  permitted_actions: ["publish"]
  audiences: ["deploy-api"]
  status: active
  public_key: <known Ed25519 public key/SPKI>
  rotation_policy: <managed out-of-band>
~~~

Trust flow:

~~~text
Untrusted request --kid--> look up in trusted registry
                               |
                   not found: REJECT
                               |
                          trusted public key
                               |
                 verify(signature, exact signed bytes)
                               |
                  map key -> trusted principal
                               |
        validate audience / action / expiration / nonce
                               |
                       ALLOW or REJECT
~~~

**Never** take `kid` and automatically register a new trust entry from the request's `public_key`. If `kid` is used to query a URL or read a file, constrain lookups to an allowed list or namespace—never concatenate it blindly into file paths or network requests.

Registry updates must be strictly authorized; key rotation, revocation/disabling, and tenant isolation must occur through a trusted control plane. Who **has write access to the registry** matters just as much as the signature algorithm itself.

### 4.3. X.509/PKIX: Validate the Chain and Purpose, Not Just Parsing

In a PKI model:
1. The sender may include an **end-entity certificate** and intermediate certificates.
2. The verifier builds and validates the certificate path using `CertPathValidator.getInstance("PKIX")` against trust anchors **trusted by the verifier itself**.
3. Check validity periods, CA/path constraints, application-specific key usage / extended key usage, revocation policies as required, and the **certified identity** (DNS name, URI, service identity, or subject claim per profile).
4. Only then bind the public key in the end-entity certificate to a specific principal, and verify the EdDSA signature on the payload using that key.
5. Finally, apply **authorization** and context checks.

A certificate **successfully parsed** by `CertificateFactory` has not been validated. A **self-signed** certificate whose signature verifies under its own public key does not become trusted either; trust anchors must be established independently. Even a valid PKIX path is **insufficient** if the certificate attests an identity or key usage **different** from what the application requires.

**Distinguish two common uses of "X.509":**

- `X509EncodedKeySpec` reads a public key from **SubjectPublicKeyInfo** encoded bytes; this is **not** an X.509 certificate and carries no trusted PKIX chain.
- `X509Certificate` is a certificate with issuer, subject, validity, extensions, and signature. It still requires trust path and identity policy validation.

Never mistake `certificate.verify(certificate.getPublicKey())` for "verified by a trusted CA": for a self-signed certificate, that call only proves the self-signature matches the key inside the certificate itself.

## 5. Binding Signed Data to Its Exact Purpose and Context

An Ed25519 signature does not inherently know that `"publish"` means "a deployment command in system A," or that `"admin"` is a trusted principal. Include all **security-relevant fields** inside the signed bytes.

| Field | Why include it in signed bytes? | Additional non-crypto checks |
| --- | --- | --- |
| Protocol / domain / version | Prevents reusing a signature across different protocols | Accept only configured versions/purposes |
| `kid` | Prevents altering key routing metadata without invalidating the signature | Select keys only from a trusted allowlist |
| `issuer` / tenant | Binds claims to the signer's context | Match claim against the identity mapped from the trusted key |
| `audience` / recipient | Blocks replaying a token from service A against service B | Compare against the local audience; never trust arbitrary claims |
| `action` / scope | Prevents tampering with the action in transit | Enforce principal permissions from policy |
| `resource` | Prevents applying the signature to another resource | Check authorization on that exact resource |
| `expiresAt` and, if needed, `notBefore` | Bounds validity lifetime | Use a trusted clock and controlled skew policy |
| `nonce` / request ID / sequence | Reduces replay risk | Persist used state and check atomically |
| Canonical payload / body / hash | Protects the exact approved data | Validate schema, size, and semantics |

**Signing these fields alone is not enough.** If a signer was issued a key without `delete` permission, it can still **sign a message containing `action=delete`** with a valid signature. The server must enforce allowed actions from a verifier-trusted policy rather than trusting roles or scopes declared by the signer.

### 5.1. Application-Layer Domain Separation

`Signature.getInstance("Ed25519")` signs whatever bytes the application passes to `update(...)`. In the example, we prepend `release-approval/protocol-v1` to the signed data, preventing a signature meant for another context from being accepted as a deployment command.

Do not confuse this application-layer domain separation with RFC 8032's Ed25519ctx/Ed25519ph modes. Those variants have distinct semantics; **signing a SHA-256 digest with standard Ed25519 does not turn it into Ed25519ph**. When integrating with an established protocol, implement the exact standardized algorithm and parameters of that protocol.

### 5.2. Canonical Encoding and Ambiguity

With ambiguous concatenation:

~~~text
tenant = "ab"  action = "c"  -> "abc"
tenant = "a"   action = "bc" -> "abc"
~~~

two distinct sets of fields produce identical bytes. Use an **unambiguous** representation: length prefixes, typed framing, or a protocol-defined canonical serialization. Both sides must agree on UTF-8, field ordering, integer endianness, null/empty handling, Unicode normalization, timestamps, number encoding, and unknown fields.

When signing JSON, two common approaches exist:
- Sign the **exact raw bytes** of an opaque payload without re-serializing between signing and verification, while ensuring consumers read those exact bytes without semantic ambiguity.
- Sign **canonical JSON/CBOR** per an agreed standard/protocol; do not invent ad-hoc key sorting and whitespace stripping simply because outputs "look alike."

Never let the signature verifier inspect one form while authorization parses another (a parser differential), because the signature could verify over bytes whose parsed policy interpretation differs from what was approved.

## 6. Example 2: A Valid Signature Must Still Pass Trust, Authorization, and Replay Checks

This program builds a **verifier-held** registry: `prod-key-1` is `release-service`'s public key, permitted only to `publish` to `deploy-api`. Requests carry fields signed with Ed25519. To avoid relying on canonical JSON in a lesson focused on identity trust, the demo uses a **length-prefixed binary format** via `DataOutputStream`:

~~~text
field(domain = "release-approval/protocol-v1")
field(kid)
field(issuer)
field(audience)
field(action)
int64(expiresAt)       // big-endian
field(nonce)

field(s) = int32(byteLengthOfUtf8(s)) || UTF8(s)
~~~

Every critical field is covered by the signature. This code is a **learning model**, not a standard wire protocol. Production systems need schema versioning, total size limits, length-checking parsers, and fail-closed exception handling.

### 6.1. Standalone Code — `TrustedEd25519EnvelopeDemo.java`

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class TrustedEd25519EnvelopeDemo {
    record Envelope(String kid, String issuer, String audience,
                    String action, long expiresAt, String nonce) {}
    record TrustedKey(PublicKey key, String issuer, Set<String> allowedActions) {}

    static void field(DataOutputStream out, String value) throws IOException {
        if (value == null || value.length() > 128) {
            throw new IllegalArgumentException("Invalid field");
        }
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    static byte[] canonical(Envelope e) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            field(out, "release-approval/protocol-v1");
            field(out, e.kid());
            field(out, e.issuer());
            field(out, e.audience());
            field(out, e.action());
            out.writeLong(e.expiresAt());
            field(out, e.nonce());
        }
        return bytes.toByteArray();
    }

    static byte[] sign(PrivateKey key, Envelope e) throws Exception {
        Signature s = Signature.getInstance("Ed25519");
        s.initSign(key);
        s.update(canonical(e));
        return s.sign();
    }

    static boolean verify(PublicKey key, Envelope e, byte[] sig)
            throws Exception {
        Signature s = Signature.getInstance("Ed25519");
        s.initVerify(key);
        s.update(canonical(e));
        return s.verify(sig);
    }

    static boolean accept(Envelope e, byte[] sig, Map<String, TrustedKey> keys,
                          String requiredAudience, long now, Set<String> seen)
            throws Exception {
        TrustedKey trusted = keys.get(e.kid());
        if (trusted == null) return false;
        if (!trusted.issuer().equals(e.issuer())) return false;
        if (!requiredAudience.equals(e.audience())) return false;
        if (!trusted.allowedActions().contains(e.action())) return false;
        if (e.nonce() == null || e.nonce().isBlank()) return false;
        if (e.expiresAt() <= now || e.expiresAt() > now + 300) return false;
        if (!verify(trusted.key(), e, sig)) return false;

        // Atomic only in this single-threaded example.
        return seen.add(e.kid() + ":" + e.nonce());
    }

    public static void main(String[] args) throws Exception {
        KeyPair service = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        KeyPair attacker = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        Map<String, TrustedKey> trusted = Map.of(
                "prod-key-1", new TrustedKey(
                        service.getPublic(), "release-service",
                        Set.of("publish")));
        long now = 1_800_000_000L;
        Set<String> seen = new HashSet<>();

        Envelope good = new Envelope(
                "prod-key-1", "release-service", "deploy-api",
                "publish", now + 60, "nonce-001");
        byte[] validSig = sign(service.getPrivate(), good);
        System.out.println("acceptedFirst=" +
                accept(good, validSig, trusted, "deploy-api", now, seen));
        System.out.println("replayRejected=" +
                !accept(good, validSig, trusted, "deploy-api", now, seen));

        Envelope wrongAudience = new Envelope(
                "prod-key-1", "release-service", "other-api",
                "publish", now + 60, "nonce-002");
        System.out.println("wrongAudienceRejected=" +
                !accept(wrongAudience, sign(service.getPrivate(), wrongAudience),
                        trusted, "deploy-api", now, seen));

        Envelope unauthorized = new Envelope(
                "prod-key-1", "release-service", "deploy-api",
                "delete", now + 60, "nonce-003");
        System.out.println("validButUnauthorizedSignature=" +
                verify(service.getPublic(), unauthorized,
                        sign(service.getPrivate(), unauthorized)));
        System.out.println("unauthorizedRejected=" +
                !accept(unauthorized, sign(service.getPrivate(), unauthorized),
                        trusted, "deploy-api", now, seen));

        Envelope wrongIssuer = new Envelope(
                "prod-key-1", "finance-admin", "deploy-api",
                "publish", now + 60, "nonce-004");
        System.out.println("issuerMismatchRejected=" +
                !accept(wrongIssuer, sign(service.getPrivate(), wrongIssuer),
                        trusted, "deploy-api", now, seen));

        Envelope expired = new Envelope(
                "prod-key-1", "release-service", "deploy-api",
                "publish", now - 1, "nonce-005");
        System.out.println("expiredRejected=" +
                !accept(expired, sign(service.getPrivate(), expired),
                        trusted, "deploy-api", now, seen));

        Envelope forged = new Envelope(
                "attacker-key", "release-service", "deploy-api",
                "publish", now + 60, "nonce-006");
        byte[] forgedSig = sign(attacker.getPrivate(), forged);
        System.out.println("forgedSignatureIsValidUnderAttackerKey=" +
                verify(attacker.getPublic(), forged, forgedSig));
        System.out.println("untrustedKidRejected=" +
                !accept(forged, forgedSig, trusted, "deploy-api", now, seen));

        Envelope edited = new Envelope(
                "prod-key-1", "release-service", "deploy-api",
                "delete", now + 60, "nonce-001");
        System.out.println("editedPayloadFailsCrypto=" +
                !verify(service.getPublic(), edited, validSig));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 TrustedEd25519EnvelopeDemo.java
java TrustedEd25519EnvelopeDemo
~~~

**Exact stdout** (verified on JDK 24):

~~~text
acceptedFirst=true
replayRejected=true
wrongAudienceRejected=true
validButUnauthorizedSignature=true
unauthorizedRejected=true
issuerMismatchRejected=true
expiredRejected=true
forgedSignatureIsValidUnderAttackerKey=true
untrustedKidRejected=true
editedPayloadFailsCrypto=true
~~~

### 6.2. What Does This Prove?

- `acceptedFirst=true`: key exists in registry, principal matches, audience matches, action is permitted, not expired, and nonce was not previously seen.
- `replayRejected=true`: the exact same message and signature **still verify cryptographically**, yet are rejected the second time.
- `wrongAudienceRejected=true`: even though the legitimate service signed it, a request meant for `other-api` is rejected by `deploy-api`.
- `validButUnauthorizedSignature=true` alongside `unauthorizedRejected=true`: a **trusted** signer can still sign a `delete` command disallowed by policy. This is the **authentication → authorization** boundary.
- `issuerMismatchRejected=true`: a key pinned to `release-service` cannot impersonate `finance-admin` merely because the `issuer` field says so.
- `expiredRejected=true`: signatures do not expire on their own; expiration is a constraint **enforced by the protocol and verifier**.
- `forgedSignatureIsValidUnderAttackerKey=true` yet `untrustedKidRejected=true`: an attacker can sign with their own key; the registry **lacks that key**, so the request is rejected.
- `editedPayloadFailsCrypto=true`: changing `action` after signing causes verification with the same signature to fail on the new message bytes.

**There is no "decryption" step that extracts identity from signature bytes.** Trusted identity comes solely from the `trustedKey → principal` mapping controlled by the verifier.

### 6.3. Demo Limitations to Avoid Misuse in Production

- `Map.of(...)` simulates a trusted registry initialized in code for testing. Real systems must **provision keys from a trusted source** (such as signed configuration, key distribution, or certificate policies) with rotation and revocation.
- `now = 1_800_000_000L` is a **fixed test clock**. In production, use the verifier's trusted clock (`Instant.now()`/`Clock`) with clear time rules. Never let the client dictate "what time it is now."
- `now + 300` illustrates a simple max lifetime. Production code must handle overflow, clock skew, `notBefore`/`issuedAt` bounds, and proper `expiresAt` policies.
- `HashSet` in the demo is single-threaded. Under concurrent requests, `nonce`/request ID must be **checked and inserted atomically**, with an appropriate TTL and shared state across nodes in distributed apps; never separate `contains` and `add` under concurrency.
- `kid` + `nonce` is an illustrative replay-cache key. In real systems, choose an appropriate scope (principal, tenant, audience, key rotation) and ensure nonces cannot be reused after cache expiration or restarts while still within validity.
- The encoding includes a field-length cap, yet is not a complete parser and lacks full transport schema hardening. Production should use a well-specified protocol/serialization with strict message size limits.
- Demo methods use `throws Exception` for API clarity. Real services must classify malformed inputs, unsupported algorithms, invalid keys, exceptions, and key revocation, then **reject** without ignoring errors.
- Checking some policies in `accept(...)` before `verify` is merely a **non-privileged rejection shortcut**. Any privilege-granting or request-acceptance action must happen **only after** all signature, trust, and policy checks succeed.
- `Signature` holds state across `initSign/initVerify/update/sign/verify`; the demo creates a fresh engine each time. Never share a single `Signature` instance across threads without proper synchronization.

## 7. Ed448 Shares the Same Trust Boundaries

Ed448 is another EdDSA variant supported via `KeyPairGenerator.getInstance("Ed448")` and `Signature.getInstance("Ed448")` when available in the JDK's JCA provider. Signature verification **does not self-authenticate identity** in Ed448 any more than in Ed25519.

### 7.1. Standalone Ed448 Program

**File `Ed448SmokeTest.java`:**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class Ed448SmokeTest {
    public static void main(String[] args) throws Exception {
        KeyPair keys = KeyPairGenerator.getInstance("Ed448").generateKeyPair();
        byte[] message = "Ed448 signature verification demo"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed448");
        signer.initSign(keys.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed448");
        verifier.initVerify(keys.getPublic());
        verifier.update(message);
        System.out.println("ed448Valid=" + verifier.verify(signature));
        System.out.println("signatureBytes=" + signature.length);

        Signature altered = Signature.getInstance("Ed448");
        altered.initVerify(keys.getPublic());
        altered.update("a different message".getBytes(StandardCharsets.UTF_8));
        System.out.println("changedMessageRejected=" +
                !altered.verify(signature));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 Ed448SmokeTest.java
java Ed448SmokeTest
~~~

Output on JDK 24:

~~~text
ed448Valid=true
signatureBytes=114
changedMessageRejected=true
~~~

In RFC 8032, Ed448 produces **114-byte** signatures; Ed25519 produces **64-byte** signatures. Signature size is a format property, **not proof that a key belongs to any identity**. Nor does it replace checking key provenance, certificate chains, issuers, audiences, or permissions.

## 8. Attack Scenarios and Correct Responses

### 8.1. Key Substitution

**Attack:** An API accepts an inline `public_key` in the request, uses it directly to verify, and trusts the identity claimed in `issuer`.

**Result:** An attacker generates a key, self-signs, and impersonates another identity; `verify==true`.

**Defense:** Retrieve the public key from a trusted mapping or policy-compliant PKIX path/identity validation; never treat a request-supplied public key as a trust anchor.

### 8.2. Self-Signed Certificate Masquerading

**Attack:** A request attaches a self-signed certificate; code only verifies the certificate's signature using the certificate's own public key and trusts its subject name.

**Result:** An attacker creates a certificate with `CN=release-service` and self-signs it; signing the certificate does not make it a trusted CA.

**Defense:** Trust only out-of-band provisioned trust anchors; validate the PKIX path and identity/usage; never enable "trust on first use" unless the protocol explicitly specifies and accepts a TOFU policy.

### 8.3. Algorithm Confusion / Untrusted `alg`

**Attack:** A payload specifies `alg=none` or another algorithm name, and the application picks a verifier from the attacker-controlled value without strict policy enforcement.

**Defense:** Bind the algorithm to the provisioned key record and a protocol allowlist; reject weak or disallowed algorithms, and never silently fall back on verification failure. `kid` selects only an **existing trusted record**, never conferring trust on its own.

### 8.4. Cross-Protocol / Cross-Service Replay

**Attack:** A valid signature intended for `service-A` is forwarded to `service-B`; both happen to parse the same bytes and share the same key.

**Defense:** Include each protocol's domain/purpose/version and audience in the signed bytes; each verifier checks against its **locally expected** values.

### 8.5. Valid Signer, Unauthorized Action

**Attack:** A service holding a valid Ed25519 key authorized only for `publish` signs a payload containing `action=delete`. If the server treats the signed action field as authorization, unintended privilege escalation occurs.

**Defense:** `Signature.verify` confirms the key signed **those exact bytes**, not authorization. Enforce ACL/RBAC/ABAC/tenant/resource policies independently based on the trusted principal.

### 8.6. Replay Despite a Valid Signature

**Attack:** An attacker copies a validly signed request and resends it multiple times.

**Defense:** Sign a nonce, idempotency key, or monotonic sequence number, enforce short lifetimes, and use a replay cache with atomic check-and-insert. `Signature.verify` will continue returning `true` for the same signature and bytes—that is how signatures work, not a bug.

### 8.7. Key Compromise and Revocation Status

**Scenario:** A legitimate private key leaks. An attacker signs messages using the key pinned by the system.

**Result:** Cryptography still returns `true`, and the key mapping still identifies `release-service` until the registry is updated. Signatures cannot detect compromised keys by themselves.

**Defense:** Protect private keys using key management / HSM / KMS where feasible, restrict signing access, monitor usage, maintain revocation/rotation workflows, update trust registries, and check certificate revocation per policy. Explicitly define how historical signatures, timestamps, and effective times are handled.

### 8.8. Canonicalization and Parser Disagreement

**Scenario:** One component verifies the signature over raw JSON, while a downstream component parses JSON with different rules (duplicate keys, number representations, Unicode). If components interpret data differently, authorization decisions can be wrong even though the signature matched the bytes.

**Defense:** Enforce consistent canonical encoding, duplicate-key rejection, and schema validation; ensure a single interpretation across components; use standardized serializations/protocols for interoperability.

## 9. Deployment in Real Systems

### 9.1. Server Verification Checklist

- [ ] **Trust source:** Public keys are securely provisioned or obtained through a PKIX path validated to a trusted anchor.
- [ ] **Principal binding:** Keys map to issuer/tenant/service/subject identities via policy, not inferred from self-asserted claims.
- [ ] **Algorithm binding:** Ed25519/Ed448 is mandated by the trusted key record/protocol; reject key/algorithm mismatches without downgrades.
- [ ] **Exact signed bytes:** Verify the signature over the exact bytes consumed by business logic, using unambiguous canonicalization.
- [ ] **Context binding:** Domain/purpose/version, key ID, issuer, audience, action/resource, expiry, and nonce are included in signed bytes where applicable.
- [ ] **Validation:** Field types, max sizes, allowed values, protocol versions, and input data are validated; malformed inputs are rejected.
- [ ] **Authorization:** The trusted principal is authorized for the action on this resource/tenant; signatures do not replace permission checks.
- [ ] **Freshness:** Check clocks, expiration, and nonce/replay cache/sequence numbers; handle races across multi-node deployments.
- [ ] **Key lifecycle:** Rotate, disable, and revoke keys; never accept revoked keys; synchronize updates across all verifiers.
- [ ] **Errors and observability:** Signature/trust/policy failures never allow requests through; log sufficient diagnostic details without logging private keys or secrets.
- [ ] **Negative tests:** Test valid attacker keys, modified bytes, swapped audience/issuer, replay, expired tokens, unprovisioned keys, and valid signers lacking permission.

### 9.2. Automated Tests to Include

| Test case | Crypto verify | Trusted identity / policy | Final outcome |
| --- | --- | --- | --- |
| Pinned service key, valid message and policy | `true` | Valid | **ALLOW** |
| Attacker self-signs, supplies attacker's public key | `true` **if using attacker key** | Key absent from trust registry | **REJECT** |
| Attacker signs, verifier uses pinned service key | `false` | Authorization not reached | **REJECT** |
| Legitimate service signs `action=delete` with only `publish` permission | `true` | Unauthorized | **REJECT** |
| Legitimate service signs for a different audience | `true` | Audience mismatch | **REJECT** |
| Valid request sent a second time | `true` | Replayed nonce/sequence | **REJECT** |
| Valid signature but expired | `true` | Freshness failure | **REJECT** |
| Message modified by one byte after signing | `false` | Authorization not reached | **REJECT** |
| Non-existent or revoked `kid` | Crypto may be skipped | Untrusted key | **REJECT** |
| Untrusted self-signed certificate | May pass self-signature | No trusted path | **REJECT** |

### 9.3. Rules for Checking Certificates/Paths with PKIX

This lesson avoids constructing a synthetic CA/certificate chain so as not to present an incomplete PKI workflow. In applications using X.509, consult the Java PKI Programmer's Guide and APIs:
- `CertificateFactory.getInstance("X.509")` to parse certificates/chains.
- `CertPathBuilder.getInstance("PKIX")` if path building is required.
- `CertPathValidator.getInstance("PKIX")` to validate paths against `PKIXParameters`/`TrustAnchor` supplied from an **independent trust store**.
- Check identity/`subjectAltName`/`ExtendedKeyUsage`/`KeyUsage` per certificate type and protocol, along with validity, appropriate revocation policies, and custom constraints.
- `endEntityCert.getPublicKey()` is merely a public key to verify with **after** trust and identity are established; returning non-null does not confer trust.

Never take a public key from a sender-supplied certificate and use it directly as a `TrustAnchor`. Doing so erases the trust boundary.

## 10. Self-Check Questions

**Q1.** An attacker generates an Ed25519 key pair, signs `issuer=admin`, and the server verifies it using the attacker-supplied public key. What does `verify==true` prove?

**Answer:** It proves the signature matches the message and the attacker-supplied public key; it does not prove the attacker is `admin` or holds admin privileges.

**Q2.** An Ed25519 key is registered in the trust registry for `report-service`, yet the signed message states `issuer=payment-service`. Should it be accepted?

**Answer:** No. Cross-check the signed issuer against the principal bound to that trusted key in the registry; a valid signature does not override identity bindings.

**Q3.** A service with a valid key is authorized only for `publish`, yet it signs a `delete` request and verification succeeds. Should `delete` be executed?

**Answer:** No. Authentication / a valid signature does not replace authorization checks on actions and resources.

**Q4.** Can the signature of a previously accepted request still verify as `true` on a second submission?

**Answer:** Yes. That is why independent replay protection—such as signed nonces/sequences and expiration—is required.

**Q5.** Does succeeding with `new X509EncodedKeySpec(bytes)` and `KeyFactory.generatePublic(...)` prove the key belongs to `release-service`?

**Answer:** No. That merely decodes an SPKI-formatted public key; it performs no certificate/chain validation or identity binding.

**Q6.** A self-signed certificate has `CN=release-service` and `cert.verify(cert.getPublicKey())` succeeds. Can it be used as a trust anchor by default?

**Answer:** No. Anyone can self-sign a certificate. Trust anchors must come from a source independently trusted by the verifier, followed by path, identity, and usage validation.

**Q7.** If you sign JSON and the recipient reorders the fields, what happens?

**Answer:** Byte representations can differ and verification will fail, or parsers could interpret the data differently. Establish a contract to sign raw bytes or a consistent canonical serialization with schema validation.

**Q8.** How does including `purpose=release-approval/v1` in the signed bytes help?

**Answer:** It binds the signature to a specific purpose and version, reducing the risk of a valid signature from another protocol being accepted out of context. The verifier must still check `purpose` against what the protocol expects.

**Q9.** If a private key has been compromised, does `verify==true` guarantee the original key owner signed the message?

**Answer:** No. A signature only proves the creator had access to the corresponding private key. Key protection, revocation/rotation, incident response, and monitoring are required.

## Key Takeaways

- **`Signature.verify()==true` does not equal "trusted identity."** It only proves cryptographic consistency among the signature, message bytes, and public key.
- **Public keys require trusted provenance:** pinning/registries or certificates with validated PKIX paths and identities. Public keys attached to requests do not establish trust.
- **Identity does not equal authorization:** a key issued to a principal does not grant that principal permission for every action.
- **Bind context and freshness:** include domain/version, issuer, audience, action, resource, expiry, and nonce in signed data, and enforce them in verifier policy.
- **Replay protection and key compromise require separate defenses:** valid signatures can be replayed or forged using leaked keys.
- **Use JCA Ed25519/Ed448 per protocol:** instantiate `Signature` with a trusted configured algorithm, verify exact bytes, reject on failure, and never let attackers supply trust anchors.
- **Always write negative tests:** valid attacker keys, under-privileged trusted signers, wrong audiences, replays, expired requests, modified payloads, unknown/revoked kids, and untrusted certificates.

## Current References

- [OpenJDK — JEP 339: Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339)
- [Oracle Java SE 25 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html)
- [Oracle Java SE 25 — `Signature` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html)
- [Oracle Java SE 25 — `KeyPairGenerator` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html)
- [Oracle Java SE 25 — `X509EncodedKeySpec` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html)
- [Oracle Java SE 25 — Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/25/security/java-pki-programmers-guide.html)
- [Oracle Java SE 25 — `CertPathValidator` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/CertPathValidator.html)
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032)
- [RFC 5280 — X.509 PKIX Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)

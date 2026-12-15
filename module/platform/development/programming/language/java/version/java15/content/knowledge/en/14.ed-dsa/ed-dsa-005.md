# EdDSA: Roles of the Private Key, Public Key, and Message in Java Digital Signatures

> **Scope:** This lesson belongs to the **EdDSA** topic of the Java 15 module and focuses precisely on the three components—**private key**, **public key**, and **message**—in **signing** and **verifying digital signatures**. Java has supported EdDSA since **Java 15** (JEP 339); `Ed25519` and `Ed448` remain official algorithm names in modern JDKs. The examples use **JDK 17+**, the standard `java.security` API, and avoid deprecated algorithms, JDK internals, or preview features.

## 1. The Big Picture: Three Components, Two Operations

EdDSA (*Edwards-curve Digital Signature Algorithm*) is a family of **asymmetric digital signature algorithms** standardized in RFC 8032. To understand EdDSA signatures, distinguish:

1. **Private key:** a secret usable only by the signing principal; grants the ability to **produce valid signatures**.
2. **Public key:** mathematically paired with the private key; distributed to parties that need to **verify signatures**.
3. **Message:** the **exact sequence of bytes** whose origin and integrity are being attested. It is not a key.

A fourth artifact produced by signing is the **signature**: binary data that the recipient uses alongside the **public key** and **message** to verify.

Flow diagram:

```text
Signer                                       Verifier

private key [SECRET]                         public key [TRUSTED]
       |                                            |
       |     message bytes                          |       message bytes
       |          |                                 |            |
       v          v                                 v            v
        Ed25519.sign(...)                             Ed25519.verify(...)
               |                                          ^
               v                                          |
          signature bytes -------------------------------+
                                                          |
                                             true / false / input error
```

Fundamental relationship:

```text
signature = Sign(privateKey, messageBytes)
valid     = Verify(publicKey, messageBytes, signature)
```

**Key point:** the verifier **does not need the private key**. The signature is created with the **private key**, while verification uses the **corresponding public key** and the **exact same message byte sequence**. Looking at a signature alone without the message and public key cannot perform full verification.

A valid signature indicates the data matches the public key used in verification. However, to conclude that it belongs to a **specific person or organization**, the system must also have a **trust mechanism binding the public key to an identity**.

## 2. Private Key: Authority to Sign, Must Be Kept Secret

A private key belongs to a key pair generated with `KeyPairGenerator`. In Java:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = generator.generateKeyPair();

PrivateKey privateKey = pair.getPrivate();
```

This is a **snippet** requiring `java.security.*` imports and placement inside a method that handles `NoSuchAlgorithmException`. The complete program is in Section 6.

### Exact Role

- The signer supplies the **private key** to `Signature.initSign(privateKey)`.
- It then calls `Signature.update(messageBytes)` to feed the content to sign and `Signature.sign()` to produce the **`byte[]` signature**.
- The private key must **never** be sent alongside the signature to the recipient, printed in logs, embedded in web/mobile clients, or stored in public source code.
- The recipient never needs to know the private key: it only needs the **trusted public key**, message, and signature.
- If the private key is compromised, an attacker can **forge new signatures** that will still verify against the corresponding public key. In that event, you must **revoke/rotate the key, update trust stores, and investigate the scope of impact**.

### Key Initialization and Randomness

`KeyPairGenerator.generateKeyPair()` generates a new key pair using a cryptographic random source configured for the provider by the JDK. Rely on a **supported security provider** to generate keys; never intentionally use a predictable seed or `java.util.Random` to recreate private keys in production systems.

**Distinguish two things:** generating a private key requires secure random material; meanwhile, **Ed25519 signing per RFC 8032 is deterministic** for the same private key and same message. Thus, re-signing the same message with the same key yields the same signature; that does **not** mean key pair generation can skip randomness.

### Storage and Protection

- Use a keystore, secret manager, HSM, or key management service suited to the system's capabilities; restrict permissions to **read, export, and use keys**.
- With providers supporting **non-exportable** keys, `PrivateKey.getEncoded()` may return `null`. Never assume every private key is a portable byte array.
- `EdECPrivateKey.getBytes()` returns `Optional<byte[]>` and may be empty when the provider refuses to expose key material; do **not** treat that state as an error.
- When storing exportable private keys is unavoidable, explicitly define the format, encryption at rest, access controls, backups, rotation, and incident response procedures. **Never** write private keys into logs or send them with messages to a verifier.
- Do not generate a brand-new key pair **on every signing call** if recipients verify against a published public key without a key-change management mechanism; design a clear **key lifecycle**.

## 3. Public Key: Verifies Signatures, but You Must Know Whose Key It Is

The public key is paired with the private key:

```java
PublicKey publicKey = pair.getPublic();
```

During verification:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
```

This snippet assumes `publicKey`, `messageBytes`, and `signatureBytes` are already prepared; these operations declare checked exceptions and are shown in a runnable program in Section 6.

### Public Keys Can Be Public, but Cannot Be Trusted Blindly

The verifier **does not need to keep the public key secret**, but it must be certain the received public key is the **right, already-trusted key**. If an attacker is allowed to replace both the **public key** and the **signature**, they can generate their own key pair and send a signature that verifies cleanly under that forged key.

Example:

- System A signs a notification using A's private key.
- System B knows A's **authenticated** public key and uses it to verify.
- If an attacker replaces A's public key with the attacker's own public key and re-signs the content, mathematical verification **will succeed against the fake public key**. Yet that **does not prove** the message came from A.

Therefore, bind public keys to identities and authorizations using an appropriate trust mechanism: controlled configuration, certificates/PKI where suitable, key pinning, keys distributed over an authenticated channel, or a trusted identity management system.

**Conclusion:** `verify(...) == true` is only a **cryptographic verification** check. To make a business decision (approving a transaction, updating an account, accepting a command), the system must still check the **authorized principal, permission scope, key validity, and transaction policy**.

### Updating Public Keys When Private Keys Change

Each key pair consists of two linked components. A signature created with a new private key will **not** verify under an old public key, barring an unrealistic case where they represent the same key pair.

When rotating keys:

1. Generate the new key pair securely.
2. Distribute the new public key into the trust system via an authenticated channel.
3. Define when the new private key begins signing.
4. Retain or revoke the old public key according to historical signature verification policy.
5. Define how a **key identifier** or key version is attached to messages and how key ID substitution is prevented.

Public keys should be managed by **identity and version**. Never let a system blindly accept an arbitrary public key embedded in an incoming payload as trusted.

## 4. Message: The Exact Byte Sequence Is What Gets Signed

In Java, `Signature.update(...)` accepts **`byte[]`** or binary buffers via other overloads—it does **not** accept a `String` and choose an encoding for you. If the message is text, the program must explicitly choose the encoding.

Common example:

```java
byte[] messageBytes =
        "order=314;amount=100000;currency=VND"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

- The signer passes **these exact bytes** to `update(...)`.
- The verifier must pass the **exact same byte sequence**, in the exact same order.
- If a single byte in the message changes, a valid signature for the original message will **no longer verify** for the modified message.
- The signature is transmitted **alongside or next to** the message; the signature **does not replace the message** or let the recipient recover the signed content.

### Why Specify UTF-8 Explicitly?

`String.getBytes()` without a charset argument uses the default charset; data sent across a network or saved to files can break if the signer and verifier use different representations. Always use `StandardCharsets.UTF_8` or a protocol-specified serialization/encoding.

Strings that look identical can have **different bytes**:

- `"\n"` (LF) differs from `"\r\n"` (CRLF).
- `"A B"` differs from `"A  B"` (two spaces).
- An accented Unicode character can be encoded using composed or decomposed code points.
- JSON with different property ordering or whitespace can differ in bytes despite having the same structural meaning.

If the protocol specifies **canonicalization**, both sides must apply the **same official normalization and serialization rules before signing and before verifying**. Never arbitrarily call `strip()`, replace newlines, or reorder JSON fields just to make a signature pass: doing so can alter contract semantics or introduce semantic vulnerabilities.

### Messages Are Not Automatically Secret

EdDSA creates **digital signatures**, not message encryption. Signed content may be public or private depending on the application, but **the signature itself does not keep content confidential**.

If content confidentiality is required in transit, use an appropriate security mechanism (such as TLS over the network, or encryption at rest if needed). If both integrity and confidentiality are required, design both **signature verification** and **channel/data encryption** according to your threat model.

## 5. EdDSA, Ed25519, Ed448, and Java's Signature API

**EdDSA** is the algorithm family name. **Ed25519** and **Ed448** are two common variants based on their respective curves and parameters per RFC 8032.

| Component | Ed25519 | Ed448 |
| --- | --- | --- |
| Part of the EdDSA family | Yes | Yes |
| Explicit `KeyPairGenerator`/`Signature` name | `"Ed25519"` | `"Ed448"` |
| Standard signature length | **64 bytes** | **114 bytes** |
| Interchangeable keys between variants | No | No |
| Role of private/public/message | Sign with private, verify with public over the same message bytes | Same |
| Status in Java | Official API introduced in Java 15; still supported in modern JDKs per provider | Same |

In practice exercises, use the **specific name `"Ed25519"`** in `KeyPairGenerator`, `Signature`, and `KeyFactory`. The name `"EdDSA"` is also in Java's standard algorithm names list; choosing the family name without specifying parameters can make the application depend on provider defaults. For learning examples and protocols with explicit contracts, naming the **exact variant** is transparent and unambiguous.

Relevant `java.security` classes:

- `KeyPairGenerator`: generates key pairs.
- `KeyPair`: holds references to `PrivateKey` and `PublicKey`.
- `Signature`: supports the `initSign → update → sign` or `initVerify → update → verify` sequence.
- `KeyFactory` and `X509EncodedKeySpec`: reconstructs a standard-encoded public key transmitted across systems, when supported by the provider.
- `Base64`: only **encodes byte representations** into transmissible characters; it is **not** cryptographic encryption and not a signature.

### Lifecycle of a `Signature` Object

**Signer:**

```text
Signature.getInstance("Ed25519")
     → initSign(privateKey)
     → update(messageBytes)
     → sign()
     → signatureBytes
```

**Verifier:**

```text
Signature.getInstance("Ed25519")
     → initVerify(publicKey)
     → update(theSameMessageBytes)
     → verify(signatureBytes)
     → true or false
```

Both `sign()` and `verify()` process the data supplied via `update(...)` since the respective initialization call. Do not confuse calling `sign()` with calling `verify()`; they use **different keys** and return **different types**.

`sign()` returns `byte[]`. `verify(...)` returns `boolean` when the signature is parsed and checked normally, though it can throw `SignatureException` if the signature bytes are malformed or the signature engine cannot process the input.

## 6. Complete Java Program: Three Factors in One Signing Flow

Create the file **`EdDsaRolesDemo.java`**. The example does not print random private keys, public keys, or signatures; it only prints deterministic properties so stdout can be verified consistently.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Arrays;

public class EdDsaRolesDemo {
    private static final String ALGORITHM = "Ed25519";

    private static byte[] sign(PrivateKey privateKey, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance(ALGORITHM);
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(
            PublicKey publicKey, byte[] message, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance(ALGORITHM);
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance(ALGORITHM);
        KeyPair owner = generator.generateKeyPair();
        KeyPair other = generator.generateKeyPair();

        byte[] message = "invoice=314;amount=100000;currency=VND"
                .getBytes(StandardCharsets.UTF_8);

        // Change only the amount value, keeping everything else intact.
        byte[] changed = "invoice=314;amount=900000;currency=VND"
                .getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(owner.getPrivate(), message);

        System.out.println("privateKey.present="
                + (owner.getPrivate() != null));
        System.out.println("publicKey.present="
                + (owner.getPublic() != null));
        System.out.println("original.valid="
                + verify(owner.getPublic(), message, signature));
        System.out.println("changed.valid="
                + verify(owner.getPublic(), changed, signature));
        System.out.println("otherPublic.valid="
                + verify(other.getPublic(), message, signature));
        System.out.println("repeat.equal="
                + Arrays.equals(signature,
                        sign(owner.getPrivate(), message)));
        System.out.println("signature.length=" + signature.length);
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 EdDsaRolesDemo.java
java EdDsaRolesDemo
```

**Stdout:**

```text
privateKey.present=true
publicKey.present=true
original.valid=true
changed.valid=false
otherPublic.valid=false
repeat.equal=true
signature.length=64
```

Explanation of each output:

1. `privateKey.present=true`: the generator created a private key for signing. The program **does not expose the key contents**.
2. `publicKey.present=true`: the matching public key was generated in the same pair.
3. `original.valid=true`: the signature created by `owner.getPrivate()` over `message` verifies under `owner.getPublic()` with the **exact message bytes**.
4. `changed.valid=false`: the amount changed, so the signature for the old message **no longer matches** the new message.
5. `otherPublic.valid=false`: a public key from a **different key pair** cannot verify a signature produced by the original private key.
6. `repeat.equal=true`: Ed25519 per RFC 8032 generates **deterministic** signatures for the same private key and message bytes; re-signing the same content yields identical signature bytes.
7. `signature.length=64`: standard Ed25519 signatures are 64 bytes long. Do **not** confuse this length with the X.509-encoded public key or PKCS#8-encoded private key length.

Because a new key pair is generated on each run, the **key and signature bytes change between runs**, while the checks above yield the expected results shown. The sample avoids printing key or signature bytes to prevent confusion and avoid leaking sensitive material in logs.

### Why Does This Test Prove the Roles of All Three Components?

| Test | Signing private key | Verifying public key | Verified message | Result |
| --- | --- | --- | --- | --- |
| Matching key pair, matching message | Owner | Owner | Original message | `true` |
| Matching key pair, modified message | Owner | Owner | Message with changed amount | `false` |
| Mismatched public key | Owner | Other | Original message | `false` |
| Re-signing the same message | Owner | Owner | Original message | Identical signature bytes per Ed25519 |

Thus we can isolate each role: **the private key governs signing ability**, **the public key governs verification**, and **the message bytes determine the protected content**.

## 7. Transmitting Public Keys and Signatures Between Two Systems

In real applications, the signer typically sends:

- **The message** as bytes or a precisely defined representation.
- **The signature** as bytes or Base64 (encoded for transport).
- **A Key ID** or reference metadata so the verifier can select the corresponding **trusted public key**.

Normally the private key is never sent. The public key can be published via a trusted channel or bound to a certificate. If a protocol allows sending a public key inside the same payload, the verifier must still **verify its trustworthiness** from an independent source.

### Program Demonstrating Public Key Encode/Decode

With standard providers that allow public key export (such as OpenJDK's built-in Ed25519 provider), `getEncoded()` typically returns **X.509 SubjectPublicKeyInfo (SPKI)** format. This is **not** the 32-byte "raw Ed25519 public key" used in some other protocols. Use `X509EncodedKeySpec` to re-import it properly.

Create **`EdDsaTransportDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;

public class EdDsaTransportDemo {
    private static boolean verify(
            PublicKey key, byte[] data, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        KeyPair pair =
                KeyPairGenerator.getInstance("Ed25519").generateKeyPair();

        byte[] message = "CONTRACT-V1\nid=42\namount=100\n"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // Encode representations for transport over a text-based channel.
        String publicB64 = Base64.getEncoder()
                .encodeToString(pair.getPublic().getEncoded());
        String signatureB64 = Base64.getEncoder()
                .encodeToString(signature);

        // Recipient decodes Base64 and reconstructs the SPKI public key.
        byte[] receivedPublic = Base64.getDecoder().decode(publicB64);
        byte[] receivedSignature =
                Base64.getDecoder().decode(signatureB64);

        PublicKey trustedPublic = KeyFactory.getInstance("Ed25519")
                .generatePublic(new X509EncodedKeySpec(receivedPublic));

        System.out.println("imported.valid="
                + verify(trustedPublic, message, receivedSignature));

        byte[] changed = "CONTRACT-V1\nid=42\namount=200\n"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("changed.valid="
                + verify(trustedPublic, changed, receivedSignature));

        System.out.println("signature.length="
                + receivedSignature.length);
    }
}
```

Run:

```bash
javac -encoding UTF-8 EdDsaTransportDemo.java
java EdDsaTransportDemo
```

**Stdout:**

```text
imported.valid=true
changed.valid=false
signature.length=64
```

**Example limitation:** the variable `trustedPublic` is named to illustrate API usage, yet the data in this demo simply went through a local loopback; the example **does not implement sender identity verification**. In a real system, you must verify the public key against a trusted channel or store **before** using it to accept messages.

If a provider issues a non-exportable public key (`getEncoded() == null`), the SPKI flow in this example does not apply directly; use a supported API, provider, or verification service. Never try to force a non-exportable key into bytes using internal APIs.

**Base64 is neither a signature nor cryptographic encryption.** It merely helps transport `byte[]` over JSON or text; anyone holding the Base64 string can decode it back to bytes.

## 8. What `verify()` Tells You — and What It Does Not

When `Signature.verify(signatureBytes)` returns `true`, the cryptographic operation has proven that the **signature is valid for the checked message bytes and the supplied public key**, within the chosen algorithm and provider.

Signatures support:

- **Integrity:** the verified bytes are the bytes that were signed, assuming algorithm security and an uncompromised private key.
- **Key-based origin authentication:** the signature corresponds to the key pair of the chosen public key. To tie it to a person or organization, you must verify the public key → principal relationship.
- **Unforgeability:** anyone lacking the private key cannot practically create a valid signature for arbitrary data with non-negligible probability when the algorithm is used properly.

However, a signature **does not automatically guarantee**:

- **Content confidentiality:** signatures do not encrypt messages.
- **Freshness:** a message with a valid signature from yesterday **can be replayed** today.
- **Authorization:** knowing a public key belongs to A does not mean A is authorized to perform every operation.
- **Trusted identity:** anyone can generate a new key pair; trust binding is required.
- **Business validity:** a valid signature does not confirm that an amount, quota, or order rule is legitimate.

### Replay Attack Example

Suppose a command `"transfer 100000 VND"` is validly signed. An observer can resend **the exact same message and signature** to request a second execution. `verify` will still return `true` because the bytes and public key **have not changed**.

To mitigate replay, applications must sign **request-binding fields**—message ID/nonce, timestamp/expiry, operation type, recipient, amount—and then **check and record used nonces/message IDs** per policy. Including a timestamp in signed data **without checking** expiration or duplicates does not stop replays.

### Application Domain Context

If the same key signs multiple message types, use a message format containing a **protocol label and version** inside the signed bytes, for example:

```text
PAYMENT_APPROVAL_V1
transactionId=314
amount=100000
currency=VND
```

This is illustrative protocol text, not a canonicalization rule safe for arbitrary inputs. When embedding untrusted data in a message, use a strictly defined serialization (field lengths, escaping, field order, version, charset) so two distinct structures cannot produce the same byte sequence or be parsed inconsistently.

## 9. Distinguishing EdDSA from Encryption, HMAC, and Hashing

| Mechanism | Keys used | Primary goal | Key takeaway |
| --- | --- | --- | --- |
| **EdDSA digital signature** | Private key to sign; public key to verify | Verify message signature and key-based origin | Public key can be shared with many verifiers |
| **Symmetric MAC/HMAC** | **Same secret key** creates and verifies MAC | Authenticate messages among parties sharing the secret | A verifier holding the secret can also forge new MACs, unlike private/public keys |
| **Hash/digest** | No secret key in standard hashing | Produce a fixed-size data digest | Hashing alone does not prove who created the data |
| **Encryption** | Encryption/decryption keys per cipher scheme | Protect data confidentiality | Never equate "encrypting with a private key" with EdDSA signing |

EdDSA is not encrypting data with a private key for recipients to "decrypt with the public key." That is an inaccurate description of how Ed25519 signatures work.

**Do not manually pre-hash a message** and sign the digest with `Signature.getInstance("Ed25519")` thinking that produces `Ed25519ph`. Prehash EdDSA is a distinct variant defined in RFC 8032; passing `SHA-512(message)` into `update(...)` of plain `Ed25519` simply signs the **digest bytes as a different message**, and does not turn the algorithm into Ed25519ph.

For the goals of this lesson, sign the **exact protocol message bytes** with `Ed25519`, and use an API/provider with explicit parameter contracts if the protocol requires a different variant.

## 10. Common Mistakes in Java Code

| Symptom | Cause | Fix |
| --- | --- | --- |
| `verify` always returns `false` | Signer and verifier use different message bytes, even a trailing newline | Specify encoding/serialization; compare exact bytes before calling the API |
| `verify` returns `false` on an unchanged message | Public key comes from a **different** pair or signature was altered | Manage key IDs, retrieve the right trusted key version, check Base64 decoding |
| `InvalidKeyException` on `initSign`/`initVerify` | Wrong key type or key incompatible with algorithm/provider | Use private key to sign, public key to verify; match Ed25519/Ed448 |
| `NoSuchAlgorithmException` | Available providers lack the requested algorithm | Check the running JDK/providers; choose a modern provider supporting EdDSA |
| `SignatureException` | Malformed signature, invalid `Signature` state, or unprocessable data | Check `init...`, `update`, signature bytes, and algorithm type |
| Bytes change across JSON | Serializer alters newlines, escaping, field order, or Unicode | Sign a canonical byte format specified by the contract |
| Assuming anyone can supply the public key | Public key origin is unauthenticated | Distribute/pin public keys via a trusted channel; never accept arbitrary keys from requests |
| Sending private key with signature | Misconception that verifier needs the private key | Send only the message, signature, and key reference / trusted public key |
| Assuming `verify=true` authorizes execution | Conflating signature verification with authorization | Check permissions, expiration, nonce, account state, and policy |
| Assuming signature is an encrypted message | Confusing signatures with encryption | Transmit/store message per protocol; use TLS/encryption separately when secrecy is needed |
| Hardcoding a fixed seed for production key pairs | Makes private keys predictable or reproducible | Use the provider's secure key generation |
| Trying to convert every private key to raw bytes | HSMs/providers may disallow key export | Sign via the key provider's API; keep keys in managed storage |
| Signing text on one JVM and failing verification on another | Different default charsets or normalization | Lock in UTF-8 and versioned serialization |
| Generating an Ed448 key but calling `Signature("Ed25519")` | Mismatched algorithm variants | Use consistent specific algorithm names |

### Exceptions Mean Something Different from an Invalid Signature

These two outcomes are not the same:

- `verify(...) == false`: the signature is **invalid** for the supplied key and message during a normal verification run.
- An exception such as `SignatureException` or `InvalidKeyException`: indicates an issue with **format, input preconditions, or engine state**, which must be handled and logged separately.

Never catch all exceptions and return `true` or silently accept a request. In authentication systems, always **fail closed (reject)** when verification returns false or throws an error, while emitting diagnostic logs that omit private keys and sensitive data.

## 11. Secure Implementation Workflow for Signing/Verification

### Signer Side

1. Determine the signature's **purpose** and schema/serialization version.
2. Identify the owner identity and the **valid private key** to use.
3. Canonicalize/serialize the data into a **well-defined byte sequence**, including action type, ID, values, and expiration/nonce if business logic requires.
4. Use `Signature.getInstance("Ed25519")`, `initSign(privateKey)`, `update(messageBytes)`, `sign()`.
5. Send the message, signature (optionally Base64), and key ID/key reference. Never expose the private key.
6. Log the transaction ID, algorithm, key ID, and signing status, but **never log the private key**.

### Verifier Side

1. Decode the message/signature from the protocol according to the specified format; enforce length limits before processing.
2. Select the **trusted public key** by authenticated identity/key ID; check validity and revocation status.
3. Use the matching `Ed25519` algorithm, `initVerify(publicKey)`, `update(messageBytes)`, `verify(signatureBytes)`.
4. If `false` or an exception occurs: **reject** and distinguish error categories for diagnostics.
5. If `true`: still verify **authorization**, business rules, timestamp/expiry, nonce, replay protection, and key usage scope.
6. Only when every check passes should the transaction or action be executed.

### Application Logic Example (Pseudocode)

```text
publicKey = trustedKeyStore.findById(request.keyId)
if publicKey not trusted or revoked:
    reject

messageBytes = canonicalSerializer.encode(request.signedFields)
if !Ed25519.verify(publicKey, messageBytes, request.signature):
    reject

if request.expired or nonceAlreadyUsed(request.nonce):
    reject

if !authorizationPolicy.allows(request.identity, request.action):
    reject

markNonceAsUsedAtomically(request.nonce)
performAuthorizedOperation()
```

This is **pseudocode**, not compilable Java. Ordering and atomicity of replay prevention depend on your transaction model; in concurrent systems, never split "check nonce unused" and "record nonce used" into two unsynchronized steps, as two parallel requests could both pass the check.

A valid signature is **necessary** for the chosen protocol, but it does not replace trust and authorization checks.

## 12. Self-Check Exercises and Answers

**Exercise 1.** You sign the bytes of `"A\nB"` with private key K. The recipient uses the matching public key but verifies `"A\r\nB"`. What is the expected result?

**Answer:** `false`, because the two byte sequences differ. Both sides must agree on the exact representation before signing and verifying if normalization is permitted by the protocol.

**Exercise 2.** Given only the public key and message, can you produce a valid Ed25519 signature?

**Answer:** No, under the algorithm's security assumptions. The private key is required to create a signature; the public key is used to verify.

**Exercise 3.** Two users generate two distinct Ed25519 key pairs. Can the second user's public key verify a signature created by the first user's private key for a fixed message?

**Answer:** No in normal standards-compliant operation. The wrong-public-key check in Section 6 demonstrates `false`.

**Exercise 4.** Why must a recipient not trust a public key embedded inside an unauthenticated request?

**Answer:** A sender could generate their own key pair, sign a message, and include their own public key in the request. Verification would pass with that key, yet it would not prove the sender is a registered or authorized principal.

**Exercise 5.** What do `Signature.sign()` and `Signature.verify(...)` return?

**Answer:** `sign()` returns a `byte[]` signature. `verify(...)` returns a `boolean` when verification completes normally, and may throw a checked exception on invalid data or engine state.

**Exercise 6.** Does an Ed25519 signature keep a transaction's monetary amount confidential?

**Answer:** No. Signatures protect integrity and key-based authenticity, **without encrypting the message**. Separate channel or data encryption is required for confidentiality.

**Exercise 7.** Does re-signing the same message with the same Ed25519 private key require a fresh random nonce for the signature algorithm?

**Answer:** Standard RFC 8032 Ed25519 uses a deterministic signing process for the same private key and message; you do not supply a fresh random nonce for the signature algorithm itself. However, a **transaction anti-replay nonce** is a separate concept and may still be needed inside the **business message**.

**Exercise 8.** If a message is transmitted in Base64, should you sign the Base64 characters or the decoded bytes?

**Answer:** It depends on the **protocol contract**. You must explicitly specify what constitutes the signed message bytes and use the **exact same choice** during verification. Never switch arbitrarily between Base64 text and raw bytes.

**Exercise 9.** When adding support for Ed448, can you keep `Signature.getInstance("Ed25519")` and only swap the key file name?

**Answer:** No. You must use the same algorithm variant for both keys and operations, e.g., `KeyPairGenerator.getInstance("Ed448")` and `Signature.getInstance("Ed448")` with a supporting provider.

**Exercise 10.** Why is `verify(...) == true` not sufficient to execute a payment transaction?

**Answer:** You must still verify that the public key belongs to the right principal, check key validity, authorize the transaction, validate business rules, and prevent replays.

### Checklist

- [ ] I distinguish **signing private keys** from **verifying public keys**, and never share private keys with verifiers.
- [ ] I understand a message is **exact bytes**, not merely text that "looks the same."
- [ ] I understand signatures are produced from private key + message and checked with public key + the same message.
- [ ] I use `KeyPairGenerator`, `Signature.initSign`, `update`, `sign`, `initVerify`, and `verify` in the proper order.
- [ ] I understand the differences among EdDSA, Ed25519, and Ed448, and do not mix variants.
- [ ] I know `verify=true` only proves validity against the chosen public key and requires identity trust binding.
- [ ] I do not confuse signatures with encryption, HMAC, or plain hashing.
- [ ] I explicitly specify UTF-8 and a consistent message representation across systems.
- [ ] I never expose private keys and never confuse Base64 with security.
- [ ] I enforce key ID checks, authorization, timestamps, and replay protection where business logic requires.
- [ ] I distinguish invalid signatures (`false`) from malformed input or errors (exceptions).
- [ ] I can compile, run both Java programs, and explain their stdout.

## Official Documentation Still Applicable

1. [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): EdDSA introduced in Java 15, APIs, and algorithm variants.
2. [Java SE 25 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names `EdDSA`, `Ed25519`, `Ed448` for `Signature`, `KeyPairGenerator`, and `KeyFactory`.
3. [Java SE 25 — `Signature`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `initSign`, `initVerify`, `update`, `sign`, `verify`, states, and exceptions.
4. [Java SE 25 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html): provider-backed key pair generation.
5. [Java SE 25 — `KeyFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyFactory.html) and [`X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html): standard public key representation and import.
6. [Java SE 25 — `EdECPrivateKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html): private key representation and conditions under which key material may be non-exportable.
7. [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032): Ed25519/Ed448 rules, signed data, and signature lengths.

**Key takeaway:** The **private key** creates signatures and must remain secret; the **public key** verifies signatures but must be bound to a trusted principal; the **message** is the **exact bytes protected**. An EdDSA signature verifies the consistency of those three elements—it does **not** encrypt data, prevent replay, or grant permission to perform arbitrary actions.

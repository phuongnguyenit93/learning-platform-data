# initVerify, update, verify in Java — Verifying EdDSA Digital Signatures

To check a digital signature, Java provides the **`java.security.Signature`** class in the Java Cryptography Architecture (JCA). The three main steps are **`initVerify(...) → update(...) → verify(...)`**: set the signer's **public key**, supply the exact **signed data** as bytes, and check the attached signature.

In Java 15, **EdDSA** was added under **JEP 339**, including the **Ed25519** and **Ed448** variants. The `Signature` verification mechanism existed beforehand and **is still used in modern Java**; EdDSA is a new algorithm family brought into the JCA ecosystem at the Java 15 milestone. This lesson focuses on the verification workflow, `Signature` state, API usage conditions, exceptions, key/data compatibility, and common security mistakes.

## 1. What Does Digital Signature Verification Confirm?

Suppose party A has an asymmetric key pair:

- **Private key**: kept secret by party A and used for signing.
- **Public key**: used by recipient B to verify. This key can be published, but B must have a **trustworthy basis** to determine it truly belongs to A.

Party A signs the bytes of message `M` and produces signature `S`. Party B receives `M`, `S`, and the authenticated public key, then calls `verify`.

```text
                 SIGNER (A)                          VERIFIER (B)

    data M --------> update(M)           data M ----------> update(M)
    private key ---> initSign(key)       public key ------> initVerify(key)
                       |                                     |
                       v                                     v
                     sign() -------- signature S --------> verify(S)
                                                             |
                                                      true / false
```

A `true` result indicates the signature matches the **byte data**, algorithm/parameters, and public key used. This result **does not by itself prove the sender's identity** if the public key was supplied by an attacker or was not authenticated.

Digital signatures aim to protect **integrity** and support **origin authentication** when the public key is trusted. They **do not encrypt** the message; signed data remains readable unless a separate encryption mechanism is used.

## 2. Exact Roles of the Three Methods

| Method | Role | Points to Note |
| --- | --- | --- |
| `initVerify(PublicKey key)` | Puts `Signature` into verification state with the public key | Key must be compatible with the algorithm/provider |
| `initVerify(Certificate cert)` | Uses the public key extracted from the certificate | Does not replace chain/trust verification of the certificate |
| `update(byte[] message)` | Supplies the signed data bytes | Pass **original data**, not the signature |
| `update(byte[] data, int off, int len)` | Supplies a slice of bytes by offset and length | Can be called multiple times in exact order |
| `update(byte b)` | Supplies a single byte | Used when byte-by-byte processing is needed |
| `update(ByteBuffer data)` | Supplies the remaining bytes of the buffer | Consumes from `position` to `limit`; position advances to limit |
| `verify(byte[] signature)` | Checks the given signature, returning `boolean` | `false` means invalid signature; malformed data may throw an error |
| `verify(byte[] signature, int offset, int length)` | Checks a slice containing the signature inside a byte array | `length` is byte count, not end index |

Simple usage pattern:

```java
import java.security.Signature;
import java.security.PublicKey;

static boolean verifyEd25519(
        PublicKey publicKey, byte[] message, byte[] signatureBytes)
        throws Exception {

    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(publicKey);
    verifier.update(message);
    return verifier.verify(signatureBytes);
}
```

This is an **illustrative method that must be placed inside a class**, assuming the byte arrays and `PublicKey` are passed in. A complete runnable example is in Section 6.

A crucial distinction: **`update(...)` receives the signed content; `verify(...)` receives the signature bytes**. If you pass the signature into `update`, you are asking to check the signature against the *wrong content*.

## 3. State of a Signature Object

The `Signature` API operates around these primary states:

```text
                         getInstance("Ed25519")
                                  |
                                  v
                            UNINITIALIZED
                             /          \
           initSign(privateKey)        initVerify(publicKey)
                  |                            |
                  v                            v
                SIGN                         VERIFY
                  |                            |
            update(message)              update(message)
                  |                            |
                sign()                      verify(sig)
                  |                            |
                  v                            v
           SIGN (reset)                 VERIFY (reset)
```

`Signature.getInstance("Ed25519")` creates a `Signature` object, but it **cannot verify yet**. Before calling `update`/`verify` for verification, you must call `initVerify` with an appropriate public key.

Example of wrong ordering:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.update(message); // SignatureException: initVerify not called yet
```

The snippet above **only illustrates a state error**; `message` is assumed to be a `byte[]`. The fix is to place `verifier.initVerify(publicKey)` before `update`.

### What Happens After `verify()`?

Per Javadoc, after a call to `verify(...)`, the `Signature` object is **reset to the state right after the preceding `initVerify(...)` call**. You can feed a **new** message via `update(...)` and verify another signature **with the same public key**.

```java
verifier.initVerify(publicKey);
verifier.update(firstMessage);
boolean a = verifier.verify(firstSignature);

verifier.update(secondMessage);
boolean b = verifier.verify(secondSignature);
```

This is an API illustration requiring appropriate `publicKey`, `firstMessage`, `secondMessage`, and signature variables. **Do not concatenate** two `update` calls for two separate messages if the goal is to verify each independently: you must end the first pass with `verify` before updating the next message.

To **switch keys** from A to B, call `initVerify(publicKeyB)` again before supplying B's data. Do not use a verifier currently bound to key A to verify B's signature.

In concurrent code, do not share one mutable `Signature` object across multiple requests/threads without protecting state. The clearest, least error-prone approach is **creating a separate instance per operation/request** or explicitly managing lifecycle and synchronization.

## 4. `update(...)` Byte Processing and Chunk Order

Signatures are computed over an **exact sequence of bytes**. You can supply them all at once:

```java
verifier.update(messageBytes);
```

Or split them into consecutive chunks **without changing order, adding, or dropping bytes**:

```java
int middle = messageBytes.length / 2;
verifier.update(messageBytes, 0, middle);
verifier.update(messageBytes, middle, messageBytes.length - middle);
```

Both ways have the same logical meaning when the overall byte sequence passed in is identical. In these APIs, `off` is the **starting index** in the array and `len` is the **number of bytes to process**, not the ending index.

When data is in a `ByteBuffer`:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.wrap(messageBytes);
verifier.update(buffer);
```

`update(ByteBuffer)` processes the remaining bytes from `position()` to `limit()`. Upon return, the buffer position moves to `limit`, and limit remains unchanged. If reusing the buffer for another verification, you must reset the readable range properly. Avoid calling `update(buffer)` a second time after the buffer has no remaining data and assuming the content was supplied twice.

**Performance note:** The API allows chunked `update` calls, but **does not guarantee an EdDSA provider runs with constant memory**. Some implementations may buffer data to satisfy the signing/verification algorithm. When verifying very large files, measure and control the provider's actual resource usage.

## 5. Which Bytes Must Match Between Both Sides?

If the signer signed:

```java
byte[] original =
        "invoice=123|currency=VND".getBytes(StandardCharsets.UTF_8);
```

then the verifier must feed **the exact bytes of that string** into `update`. Even tiny changes alter the verification input:

- Using `"invoice=999|currency=VND"` instead of `"invoice=123|currency=VND"`.
- Adding or removing spaces, tabs, `\n`, `\r\n`, or trailing line endings.
- Changing letter case or field order.
- Encoding text with something other than UTF-8, or calling `String.getBytes()` without specifying a charset.
- Changing Unicode normalization (for example, signing a decomposed string and verifying after converting to NFC) when the protocol does not specify it.
- Parsing JSON and re-serializing with different field order or whitespace.
- Changing number formatting, date/time formatting, commas/periods, or escape sequences.

**Signing/verification does not normalize data automatically.** For JSON/XML protocols, both sides must agree on the exact bytes signed: **canonical serialization**, a predefined message format, or transmitting the raw original bytes intact. Never call `.trim()`, `.strip()`, or convert line endings before verification unless the protocol specifies it.

When the original content is Java text, always specify the charset:

```java
import java.nio.charset.StandardCharsets;

byte[] messageBytes = messageText.getBytes(StandardCharsets.UTF_8);
```

A signature in **Base64** form is text representing the signature bytes, not the raw signature bytes themselves. You must Base64-decode it before passing it to `verify(...)`.

## 6. Complete Java 17+ Program with Verifiable Results

The program creates two Ed25519 key pairs, uses the owner's private key to sign, and verifies:

- The original message can be fed using **two `update` calls**.
- The object can be **reused** after `verify` with the same public key.
- Modifying the message makes `verify` return `false`.
- Using someone else's public key makes `verify` return `false`.
- A signature located inside a **slice of a larger byte array** can be verified.
- Calling `update` before `initVerify` triggers `SignatureException`.
- Base64 encoding/decoding the signature is a representation conversion that does not alter bytes.
- An Ed25519 signature per RFC 8032 is **64 bytes** long.

Save the file **`EdVerifyFlowDemo.java`** with UTF-8 encoding:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

public class EdVerifyFlowDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator keygen = KeyPairGenerator.getInstance("Ed25519");
        KeyPair owner = keygen.generateKeyPair();
        KeyPair outsider = keygen.generateKeyPair();

        byte[] original = "invoice=123|currency=VND"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(owner.getPrivate());
        signer.update(original);
        byte[] signed = signer.sign();

        // Restore public key from SubjectPublicKeyInfo/X.509.
        byte[] encoded = owner.getPublic().getEncoded();
        PublicKey publicKey = KeyFactory.getInstance("Ed25519")
                .generatePublic(new X509EncodedKeySpec(encoded));

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);

        int middle = original.length / 2;
        verifier.update(original, 0, middle);
        verifier.update(original, middle, original.length - middle);
        System.out.println("valid=" + verifier.verify(signed));

        // verify(...) resets back to the initVerify state.
        verifier.update(original);
        System.out.println("reused=" + verifier.verify(signed));

        // Change data while keeping the same signature and public key.
        verifier.update("invoice=999|currency=VND"
                .getBytes(StandardCharsets.UTF_8));
        System.out.println("changedMessage=" + verifier.verify(signed));

        // Switch to a public key not matching the signing private key.
        verifier.initVerify(outsider.getPublic());
        verifier.update(original);
        System.out.println("wrongPublicKey=" + verifier.verify(signed));

        // Verify a slice inside a byte array.
        verifier.initVerify(publicKey);
        byte[] framed = new byte[signed.length + 2];
        System.arraycopy(signed, 0, framed, 1, signed.length);
        verifier.update(original);
        System.out.println("offsetLength=" +
                verifier.verify(framed, 1, signed.length));

        // Attempt an invalid-state operation.
        Signature notInitialized = Signature.getInstance("Ed25519");
        try {
            notInitialized.update(original);
            System.out.println("updateBeforeInit=accepted");
        } catch (SignatureException e) {
            System.out.println("updateBeforeInit=SignatureException");
        }

        String base64 = Base64.getEncoder().encodeToString(signed);
        byte[] decoded = Base64.getDecoder().decode(base64);
        System.out.println("base64RoundTrip=" +
                Arrays.equals(signed, decoded));
        System.out.println("signatureBytes=" + signed.length);
    }
}
```

Compile and run with a JDK 17+ that has an Ed25519 provider supporting the engines used:

```bash
javac -encoding UTF-8 EdVerifyFlowDemo.java
java EdVerifyFlowDemo
```

**Output verified on JDK 24:**

```text
valid=true
reused=true
changedMessage=false
wrongPublicKey=false
offsetLength=true
updateBeforeInit=SignatureException
base64RoundTrip=true
signatureBytes=64
```

In this example, key pairs are randomly generated on each run, but the stdout lines represent the logical outcomes corresponding to those scenarios. The program **does not print the private key** or raw signature. Ed25519 signature size is 64 bytes, distinct from X.509 or PKCS#8 key representation sizes.

**Environment limits:** If a custom JDK/runtime lacks `Ed25519` in `KeyPairGenerator`, `Signature`, or `KeyFactory`, the program may throw `NoSuchAlgorithmException`. That is a provider capability issue and does not alter the rules of `initVerify/update/verify`. If a provider uses non-exportable keys, such as an HSM, reconstructing `PublicKey` from `getEncoded()` must be adjusted per the provider's protocol and capabilities.

## 7. Where Can the Public Key Come From?

### From an Existing `PublicKey` Object

This is the simplest case:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
```

The snippet above is **illustrative code inside a method**. `publicKey` must be an Ed25519-compatible public key object and must be reliably linked to the identity or entity being verified.

### From an X.509 SubjectPublicKeyInfo Encoded Public Key

If the application receives public key bytes in **X.509 SubjectPublicKeyInfo (SPKI)** format:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

PublicKey publicKey = KeyFactory.getInstance("Ed25519")
        .generatePublic(new X509EncodedKeySpec(publicKeyDer));
```

This example requires an existing `byte[] publicKeyDer`. **SPKI is not the 32 raw bytes of an Ed25519 public key**. Do not pass a raw key directly into `X509EncodedKeySpec` assuming JCA will interpret the format properly.

If the public key is transported via Base64, Base64-decode it into SPKI bytes, then use `KeyFactory`, and only then call `initVerify`. Successfully parsing a public key **does not prove the key is trusted**.

### From a Certificate

`Signature` supports the overload:

```java
verifier.initVerify(certificate);
```

This overload accepts a `java.security.cert.Certificate` and uses the certificate's public key. For an **X.509 certificate** with a critical `KeyUsage` extension that disallows digital signatures, the API may throw `InvalidKeyException`.

**Very important:** `initVerify(certificate)` does not automatically perform full verification of the **certificate chain, trust anchor, validity period, revocation, hostname, or identity binding**. PKIX/trust checks must be performed separately by the certificate system or application logic depending on the protocol. Merely having a certificate or public key object does not make it a trusted source.

## 8. Ed25519, Ed448, and JCA Providers

In Java 15, **JEP 339** introduced EdDSA into the JDK, and standard JCA names include **`EdDSA`, `Ed25519`, and `Ed448`**.

| Algorithm | Usage Target | Verification Notes |
| --- | --- | --- |
| `Ed25519` | EdDSA signatures using the edwards25519 variant | Must use matching Ed25519 public key/message/signature; raw signature is 64 bytes |
| `Ed448` | EdDSA signatures using the edwards448 variant | Uses matching Ed448 key; raw signature is 114 bytes |
| `EdDSA` | Generic name for the EdDSA family | Must control the actual variant via keys/parameters and provider |

**Do not mix:**

- `Ed25519` and `Ed448`: keys/signatures of the two variants are not directly interchangeable.
- `ECDSA`: a different signature family from EdDSA.
- `X25519` and `X448`: **key agreement** algorithms, not digital signatures.

For protocols specifying Ed25519, explicitly use `Signature.getInstance("Ed25519")` rather than choosing the generic name and hoping the provider uses the right default. Systems using **Ed25519ctx, Ed25519ph, or context/prehash parameters under another profile** must ensure the API/provider supports the exact profile and all parties agree on parameters. Do not substitute by pre-hashing the message yourself unless the protocol defines it that way.

JCA allows multiple **security providers**. A reference JDK build typically includes the **SunEC** provider supporting Ed25519/Ed448, though custom runtimes, trimmed modules, or HSMs may provide different service sets. When `NoSuchAlgorithmException` occurs, check the algorithm name, registered providers, and deployment environment.

You can inspect the verifier's provider after initialization with a key:

```java
String name = verifier.getProvider().getName();
```

This snippet requires an already created/initialized `verifier` object. Do not hard-code provider names in stdout or use the provider name as a condition to accept a signature. **The selected provider does not make a signature trustworthy if the public key is wrong.**

## 9. How Does Returning `false` from `verify()` Differ from Throwing an Exception?

`verify(...)` has two outcome types to distinguish:

**Valid execution where the signature does not match:**

```java
boolean valid = verifier.verify(signatureBytes);
// valid == false → signature could not be verified for the current key+message.
```

The application must **reject the message** in this case. Never allow a sensitive operation to proceed simply because the method did not throw an exception.

**Cases where the API or signature data cannot be processed normally:**

- `NoSuchAlgorithmException`: no provider/engine found for the algorithm name when calling `Signature.getInstance(...)`.
- `InvalidKeyException`: `initVerify(...)` received an unsuitable key or one rejected by the provider.
- `SignatureException`: called in an invalid state, signature has invalid type/encoding, or provider cannot process the operation. **Not every malformed signature is guaranteed to return `false`.**
- `IllegalArgumentException`: invalid offset/length in `verify(byte[], int, int)` or `update(byte[], int, int)`.
- `NullPointerException` or other input errors may be raised depending on the API when required data is missing.
- `ProviderException`: may report runtime implementation/provider failures, such as token or HSM errors.

When designing applications, **fail closed**: accept content only when verification completes and returns `true`. On either an exception or `false`, reject the data requiring authentication while logging appropriately (never logging private keys or secrets).

| Situation | Outcome / Action |
| --- | --- |
| Right public key, right data, right signature | Normally `true` |
| Data modified while signature kept intact | Normally `false` |
| Public key belongs to another party | Normally `false` if key is still valid Ed25519 |
| Malformed encoding/structure in signature | May throw `SignatureException`, not only `false` |
| `update` before `initVerify` | `SignatureException` |
| Wrong key type/unsupported by provider | `InvalidKeyException` |
| Runtime does not provide `Ed25519` | `NoSuchAlgorithmException` from `getInstance` |

## 10. What Does `verify(byte[], offset, length)` Mean?

The overload:

```java
boolean valid = verifier.verify(signatureArray, offset, length);
```

extracts the signature slice starting at **`signatureArray[offset]`** for exact **`length` bytes**. It does not treat `length` as an ending index. For example, if an Ed25519 signature sits inside a larger buffer:

```java
byte[] framed = new byte[signatureBytes.length + 2];
System.arraycopy(signatureBytes, 0, framed, 1, signatureBytes.length);

verifier.initVerify(publicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(framed, 1, signatureBytes.length);
```

This is illustrative code with prepared variables. The result is `true` if the public key and message match. Passing `length = framed.length` when offset is 1 would exceed the array bounds and throw `IllegalArgumentException`.

This overload **cannot parse a wire protocol on its own**. The application must still validate frame structure, sizes, positions, and data bounds before calling JCA. Avoid letting untrusted input specify unchecked offset/length byte regions.

## 11. Easy-to-Miss Security Design Mistakes

1. **Trusting a public key from the very payload being verified.** If an attacker can replace the message, signature, and public key, they can self-sign and get `true`. The system must bind public keys to trusted identities via a separate control channel or verification workflow.
2. **Letting data enter business logic before verification.** For messages requiring authentication, complete verification before performing sensitive state changes.
3. **Allowing algorithm downgrade when verification fails.** Do not switch from Ed25519 to another algorithm just to retry until `true`; the protocol must specify permitted algorithms.
4. **Lacking replay protection.** A valid signature of an old message can still be replayed. If business logic needs replay protection, include message ID/nonce/timestamp/sequence inside the **signed data itself** and validate time windows/used state.
5. **Omitting protocol context binding.** If the same key signs multiple action types, message design should identify the signed purpose/version/domain to prevent a valid signature for one function from being reused in another.
6. **Failing to guarantee identical bytes across systems.** Before signing, agree on serialization/encoding; when verifying, do not inadvertently normalize, trim, or re-parse/serialize in ways that alter bytes.
7. **Using the wrong API to display/store signatures.** Signatures are byte data, not arbitrary UTF-8 text. Use `Base64` or hex for text transport; decode before verifying.
8. **Reusing a `Signature` across threads without controlling state.** It is a mutable object holding message/key state; use a separate instance per operation or manage synchronization explicitly.
9. **Assuming `verify=true` proves a certificate chain is valid.** A separate public key/certificate trust mechanism is required.
10. **Logging private keys or sensitive data.** Verification results and algorithm/provider names can aid debugging; never expose secret keys.

## 12. Practical Implementation Checklist

- [ ] **Select the exact algorithm** specified by the protocol: Ed25519 or Ed448.
- [ ] Verify the deployment provider/JDK supports `Signature` and operations with the corresponding keys.
- [ ] Obtain a **trusted public key**, not merely a key carried by an unauthenticated payload.
- [ ] Confirm the public key format (SPKI, certificate, or keystore/HSM API).
- [ ] Extract the **exact message bytes** the sender signed, preserving order, byte encoding, and serialization.
- [ ] Call `initVerify(publicKey)` before any `update`.
- [ ] Feed the message into one or more `update` calls without missing, duplicating, or altering bytes.
- [ ] Call `verify(signatureBytes)`; proceed only when the result is strictly `true`.
- [ ] Handle provider/key/state/format exceptions and `false` verification results separately, but **reject unauthenticated messages** in all cases.
- [ ] If reusing the same verifier, understand that `verify` resets to the `initVerify` state; **reinitialize** when switching keys.
- [ ] Write tests for: valid message, tampered message, wrong public key, malformed signature, null/empty data, boundary offsets, and large messages.
- [ ] If replay protection is required, validate the signed nonce/timestamp/sequence and server-side state.
- [ ] Never log private keys or store private keys in source code or insecure config files.

## 13. Self-Check Exercises

**Question 1.** Given `Signature verifier = Signature.getInstance("Ed25519");`, you immediately call `verifier.verify(signatureBytes)`. Is that valid? Why?

**Question 2.** The signer sent `"hello\n"` (with a trailing newline), while the verifier used `"hello"` in `update`. Even with the same public key, will verification succeed?

**Question 3.** Before calling `verify`, you call `update(firstHalf)` and `update(secondHalf)` of the same message. Is this valid?

**Question 4.** After calling `verify(sigA)`, can the verifier be reused with the **same public key** to verify `sigB`? What must be done first?

**Question 5.** An attacker sends a message, a signature, and a **public key they generated themselves**. If `verify` returns `true`, does that mean the attacker is definitely a registered user?

**Question 6.** A signature is placed in a 70-byte buffer at offset=3, length=64. How many bytes does `verify(buffer, 3, 64)` inspect and from which index?

**Answers:**

1. Not yet. The object is not in VERIFY state; you need `initVerify(publicKey)` first, then `update(messageBytes)`, and finally `verify(signatureBytes)`.
2. No. The newline is also a signed byte; changing the message makes the signature mismatch.
3. Yes, provided the order is right and total bytes match the **exact single message** that was signed.
4. Yes, because `verify` resets to the state right after `initVerify`. You must call `update(messageB)` to supply the new data before `verify(sigB)`. If changing public keys, you must call `initVerify` again.
5. No. You must **authenticate the public key origin and identity** via an independent mechanism; a valid signature only proves the signer corresponds to the public key used for verification.
6. Inspects **64 bytes starting at index 3**. `length` is the number of bytes, not the ending index.

## Official, Currently Applicable References

- [Oracle Java SE 26 — Signature API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html): `initVerify(...)`, `update(...)` overloads, `verify(...)`, states, and exceptions.
- [Oracle Java SE 26 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/26/security/): Java Cryptography Architecture, digital signatures, and JCA providers.
- [Oracle Java SE 26 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): `Ed25519`, `Ed448`, and `EdDSA` names.
- [OpenJDK — JEP 339: Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): adds EdDSA to Java 15.
- [RFC 8032 — EdDSA](https://www.rfc-editor.org/rfc/rfc8032): Ed25519/Ed448 specification and signature format.

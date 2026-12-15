# Encapsulation, Decapsulation, and Shared Secret Verification with `javax.crypto.KEM`

> **Current status — November 29, 2026.** **ML-KEM** (*Module-Lattice-Based Key-Encapsulation Mechanism*) is standardized in **NIST FIPS 203** and officially supported in Java since **JDK 24 via [JEP 496](https://openjdk.org/jeps/496)**. The generic `javax.crypto.KEM` API has been official since **JDK 21 via [JEP 452](https://openjdk.org/jeps/452)**; ML-KEM is **not a preview feature** in JDK 24, 25, 26, or 27. This lesson favors **JDK 25 LTS and later** for current examples without `--enable-preview`. The code running on JDK 25+ uses **standard APIs**, yet real cryptographic deployments must still follow a reviewed protocol, key management practices, and security policy.

## 1. Goal: two parties obtain the same secret without transmitting the secret

Imagine **Receiver (Bob)** needs to communicate securely with **Sender (Alice)**:

- Bob generates an **ML-KEM key pair**: the public key (*encapsulation key*) may be shared; the private key (*decapsulation key*) must stay secret.
- Alice obtains **Bob's trusted public key**, then invokes **encapsulation**. This produces a **shared secret** and an **encapsulation/ciphertext** message.
- Alice sends **only the ciphertext** to Bob, never the secret.
- Bob uses his **private key** to **decapsulate** the ciphertext, obtaining a second shared secret.
- Both sides verify that the derived secrets match (in this demo). In a real protocol, confirm the key securely **without sending or printing raw secrets**.

```text
              BOB / RECEIVER                        ALICE / SENDER
       ┌──────────────────────────┐
       │ Generate ML-KEM key pair │
       │ publicKey, privateKey    │
       └─────────────┬────────────┘
                     │ publish publicKey
                     ├───────────────────────────────────────►
                     │                         KEM.newEncapsulator(publicKey)
                     │                                  .encapsulate()
                     │                              ┌──────────┴─────────┐
                     │                              ▼                    ▼
                     │                          shared_A             ciphertext
                     │                                                   │
                     ◄────────────── send ciphertext only ───────────────┘
                     │
       KEM.newDecapsulator(privateKey)
                    .decapsulate(ciphertext)
                     │
                     ▼
                  shared_B
                     │
                     └──── shared_B == shared_A (with overwhelming probability)
```

**Core point:** ML-KEM is a **shared-secret establishment mechanism**—it is **not** an API for directly encrypting files, not a digital signature, not a certificate, and does not automatically authenticate sender or receiver identities. In protocol design, the secret is normally passed through a **KDF/HKDF** to derive keys for an AEAD cipher such as AES-GCM, supplemented by **public key authentication and key confirmation** per product requirements.

### After this lesson, you will be able to

1. Generate key pairs for **ML-KEM-512 / 768 / 1024** using `KeyPairGenerator`.
2. Use `KEM.getInstance("ML-KEM")` to obtain `KEM.Encapsulator` / `KEM.Decapsulator`.
3. Distinguish `KEM.Encapsulated.key()` (the secret) from `.encapsulation()` (the transmissible ciphertext).
4. Compare two `SecretKey` instances appropriately in a **software-provider demo** without printing raw key material.
5. Understand `DecapsulateException` on wrong-length ciphertexts and **implicit rejection** on valid-length tampered ciphertexts.
6. Choose parameter sets properly, test interop/providers, and avoid confusing ML-KEM with ML-DSA or KDF.

## 2. The three FIPS 203 algorithms mapped to Java

Per [NIST FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), ML-KEM defines three operations:

| FIPS 203 | Java API | Role |
|---|---|---|
| `ML-KEM.KeyGen` | `KeyPairGenerator.getInstance(...).generateKeyPair()` | Bob generates a public/private key pair for a parameter set. |
| `ML-KEM.Encaps` | `KEM.newEncapsulator(publicKey).encapsulate()` | Alice uses the public key to produce a shared secret and ciphertext. |
| `ML-KEM.Decaps` | `KEM.newDecapsulator(privateKey).decapsulate(ciphertext)` | Bob uses the matching private key to recover the same shared secret. |

`javax.crypto.KEM` is a general **JCA/JCE engine** supporting multiple KEM algorithms, including `DHKEM` and `ML-KEM` (provider-dependent). `KEM` does not generate public/private key pairs; that belongs to `KeyPairGenerator`. Conversely, `KeyPairGenerator` does not provide `encapsulate()`.

### Easily confused algorithm names

```java
// Generate an ML-KEM-768 key pair
KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM-768");

// Obtain a KEM engine compatible with valid ML-KEM parameter sets
KEM kem = KEM.getInstance("ML-KEM");
```

You can also call `KEM.getInstance("ML-KEM-768")` to request a specific parameter set, as long as **the key pair and KEM match**. Per **Java Security Standard Algorithm Names**:

- `ML-KEM` is the **family name**; it supports all three parameter sets.
- `ML-KEM-512`, `ML-KEM-768`, and `ML-KEM-1024` are **specific names** selecting a parameter set.
- A key generated by `KeyPairGenerator.getInstance("ML-KEM-768")` may report `key.getAlgorithm() == "ML-KEM"`, **not necessarily** `"ML-KEM-768"`. A key's algorithm name alone does not uniquely identify its parameter set.
- `KEM.Encapsulated.key()` defaults to returning a `SecretKey` named **`"Generic"`**, not `"AES"` or `"ML-KEM"`; it is a **shared secret** intended as input to a KDF/protocol.

Never use `Cipher.getInstance("ML-KEM")` because **ML-KEM is not a cipher transformation** for encrypting application data. Never use `KeyAgreement.getInstance("ML-KEM")` in place of `KEM`.

## 3. The three parameter sets and official sizes

FIPS 203 specifies exact sizes for all three parameter sets and a **32-byte shared secret** across all three:

| Parameter Set | NIST Security Category | Raw Encapsulation / Public Key | Raw Decapsulation / Private Key | Ciphertext | Shared Secret |
|---|---:|---:|---:|---:|---:|
| **ML-KEM-512** | 1 | 800 bytes | 1,632 bytes | 768 bytes | **32 bytes** |
| **ML-KEM-768** | 3 | 1,184 bytes | 2,400 bytes | 1,088 bytes | **32 bytes** |
| **ML-KEM-1024** | 5 | 1,568 bytes | 3,168 bytes | 1,568 bytes | **32 bytes** |

**This table lists *raw* FIPS 203 encoding sizes**, not a promise about the length of `getPublic().getEncoded()` or `getPrivate().getEncoded()` in Java. Those methods typically return **X.509 SubjectPublicKeyInfo** or **PKCS#8** with additional wrappers/metadata, and HSMs may not even allow private key export.

### Which parameter set should you pick?

- **ML-KEM-768** is **NIST's recommended default** in FIPS 203, balancing cost and security margin.
- **ML-KEM-512** has shorter public keys and ciphertexts, at a lower nominal protection level; use only when permitted by your threat model and policy.
- **ML-KEM-1024** provides a larger security margin at the cost of larger keys/ciphertexts and potentially higher computation.
- **Security category** is not the bit length of `SecretKey`. All three emit a **32-byte** secret; categories 1/3/5 reflect estimated difficulty of breaking ML-KEM under NIST's attack models, not `512`- or `1024`-bit shared secrets.

**Conclusion:** avoid relying on implicit defaults merely because code compiles and runs. The main example explicitly selects **ML-KEM-768** so both sides agree on the parameter set and upgrades remain controlled.

## 4. Key lifecycle and `javax.crypto.KEM` objects

| Object | Who Holds It? | Transmissible Over Network? | How Should It Be Handled? |
|---|---|---|---|
| `KeyPair.getPublic()` | Published by Bob to Alice | **Yes**, but requires **authenticating key correctness**. | Package/encode per the chosen protocol. |
| `KeyPair.getPrivate()` | **Bob only** | **No** | Keep secret, protect/rotate; consider a keystore or HSM. |
| `KEM.Encapsulator` | Alice | No need to send Java object | Used with Bob's public key; every `encapsulate()` produces fresh output. |
| `KEM.Encapsulated.key()` | **Alice only** | **No** | Shared secret; never print/log; derive session keys when needed. |
| `KEM.Encapsulated.encapsulation()` | Created by Alice, received by Bob | **Yes** | ML-KEM ciphertext; validate length/format and bound input size. |
| `KEM.Encapsulated.params()` | Depends on KEM algorithm | If required by protocol | May be `null`; **never** assume it always holds ciphertext or must always be sent. |
| `KEM.Decapsulator` | Bob | Never send Java object | Used with private key of matching parameter set. |
| `KEM.Decapsulator.decapsulate(...)` | Output obtained by Bob | **Never transmit shared secret** | Returns `SecretKey` for key derivation. |

`KEM`, `Encapsulator`, and `Decapsulator` are immutable objects; the Java API permits concurrent calls on their methods. However, each new `encapsulate()` call generates a **fresh ciphertext and shared secret**, so never pair the secret from call A with the ciphertext from call B.

### Correct sequence in code

```text
Bob:
   KeyPairGenerator -> KeyPair(public, private)
   public -> publish over an authenticated channel

Alice:
   KEM.getInstance("ML-KEM")
   newEncapsulator(public)
   encapsulate() -> { sharedSecret_A, encapsulationBytes }
   Send encapsulationBytes to Bob

Bob:
   KEM.getInstance("ML-KEM")
   newDecapsulator(private)
   decapsulate(encapsulationBytes) -> sharedSecret_B

Demo/test:
   Verify sharedSecret_A and sharedSecret_B match

Real protocol:
   KDF + context authentication + key confirmation + AEAD
```

**Not symmetric Diffie–Hellman:** in a KEM, the party holding the public key **encapsulates**, and the party holding the private key **decapsulates**. Both sides do not have to generate key pairs for a single KEM exchange.

## 5. Complete example: encapsulate, decapsulate, and compare secrets

Create **`MLKemRoundTrip.java`** in your own study directory. Uses **JDK 25 LTS or later**, no external libraries, no preview flags:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MLKemRoundTrip {
    // For tests on software providers that allow exporting the shared secret.
    // Do NOT require getEncoded() for HSM / non-extractable keys.
    private static boolean sameBytes(SecretKey a, SecretKey b) {
        byte[] left = a.getEncoded();
        byte[] right = b.getEncoded();
        if (left == null || right == null) {
            throw new IllegalStateException(
                    "This test requires extractable software secret keys");
        }
        try {
            return MessageDigest.isEqual(left, right);
        } finally {
            Arrays.fill(left, (byte) 0);
            Arrays.fill(right, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // 1. Bob generates a key pair for an explicit parameter set.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM-768");
        KeyPair bob = generator.generateKeyPair();

        // 2. Alice: receives Bob's public key over a trusted channel.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulator alice = kem.newEncapsulator(bob.getPublic());
        KEM.Encapsulated message = alice.encapsulate();
        SecretKey aliceSecret = message.key();
        byte[] ciphertext = message.encapsulation();

        // 3. Bob: uses his private key and the received ciphertext.
        KEM.Decapsulator bobDecapsulator =
                kem.newDecapsulator(bob.getPrivate());
        SecretKey bobSecret = bobDecapsulator.decapsulate(ciphertext);

        // 4. Print status and lengths only; never print secrets or ciphertexts.
        System.out.println("Parameter set: ML-KEM-768");
        System.out.println("Ciphertext bytes: " + ciphertext.length);
        System.out.println("Secret bytes: " + alice.secretSize());
        System.out.println("Same shared secret: "
                + sameBytes(aliceSecret, bobSecret));

        if (!sameBytes(aliceSecret, bobSecret)) {
            throw new AssertionError("KEM round trip failed");
        }
        if (ciphertext.length != 1088
                || alice.secretSize() != 32
                || bobDecapsulator.encapsulationSize() != 1088
                || bobDecapsulator.secretSize() != 32) {
            throw new AssertionError("Unexpected ML-KEM-768 sizes");
        }

        // 5a. Wrong-length ciphertext: must be rejected at the API boundary.
        byte[] truncated = Arrays.copyOf(
                ciphertext, ciphertext.length - 1);
        try {
            bobDecapsulator.decapsulate(truncated);
            throw new AssertionError("Expected DecapsulateException");
        } catch (DecapsulateException expected) {
            System.out.println("Truncated ciphertext rejected: true");
        }

        // 5b. Valid-length ciphertext with 1 bit flipped.
        // FIPS 203 uses implicit rejection: typically returns a DIFFERENT secret;
        // do NOT expect it to always throw DecapsulateException.
        byte[] tampered = ciphertext.clone();
        tampered[tampered.length / 2] ^= 1;
        SecretKey alteredSecret = bobDecapsulator.decapsulate(tampered);
        System.out.println("Tampered secret still matches: "
                + sameBytes(aliceSecret, alteredSecret));

        // Zero directly held byte arrays.
        Arrays.fill(ciphertext, (byte) 0);
        Arrays.fill(truncated, (byte) 0);
        Arrays.fill(tampered, (byte) 0);
    }
}
```

Run on **JDK 25 or newer**:

**Bash (Linux/macOS):**

```bash
java -version
javac --release 25 MLKemRoundTrip.java
java MLKemRoundTrip
```

**PowerShell (Windows):**

```powershell
java -version
javac --release 25 MLKemRoundTrip.java
java MLKemRoundTrip
```

Example output when run with the JDK's ML-KEM provider:

```text
Parameter set: ML-KEM-768
Ciphertext bytes: 1088
Secret bytes: 32
Same shared secret: true
Truncated ciphertext rejected: true
Tampered secret still matches: false
```

**Meaning of each step:**

1. **`KeyPairGenerator.getInstance("ML-KEM-768")`** picks the parameter set explicitly. No need to implement Module-LWE math or Kyber coding manually.
2. **`KEM.getInstance("ML-KEM")`** obtains the KEM engine. **`newEncapsulator(publicKey)`** accepts the matching public key type.
3. **`encapsulate()`** produces `KEM.Encapsulated` containing `key()` and `encapsulation()`. Only the ciphertext is simulated as sent to the receiver.
4. **`newDecapsulator(privateKey).decapsulate(ciphertext)`** returns Bob's computed shared `SecretKey`.
5. **`sameBytes(...)`** verifies *both sides hold the same secret* **solely inside this same test process** with a software provider allowing `getEncoded()`. Real protocols never print raw keys or transmit both secrets to compare them.
6. Negative tests separate **wrong length** from **wrong content with valid length**, because the two cases behave differently.

`Arrays.fill` is **best-effort** to shorten the lifetime of application-managed `byte[]` copies; it cannot guarantee the JVM/provider holds no internal copies or that private keys, `SecretKey` objects, heap dumps, or HSM memory are wiped. Never treat it as a proven key-destruction mechanism.

### Can you generate multiple ciphertexts from the same encapsulator?

**Yes.** Per the `KEM.Encapsulator` Javadoc, every `encapsulate()` call generates a **fresh shared secret and encapsulation message**. This supports multiple independent sessions, **provided you pair them properly**: never transmit `ciphertext_A` while using `secret_B`. If session binding is needed, maintain a **session ID / protocol transcript** per protocol design; never use the raw secret itself as a session ID.

## 6. Checking lengths accurately: `encapsulationSize()` and `secretSize()`

Two important methods exist on **both Encapsulator and Decapsulator**:

```java
KEM.Encapsulator alice = kem.newEncapsulator(bob.getPublic());
int expectedMessageBytes = alice.encapsulationSize();
int expectedSecretBytes = alice.secretSize();

KEM.Decapsulator receiver = kem.newDecapsulator(bob.getPrivate());
if (receiver.encapsulationSize() != expectedMessageBytes
        || receiver.secretSize() != expectedSecretBytes) {
    throw new IllegalStateException("KEM parameter mismatch");
}
```

This snippet illustrates an additional check; `kem` and `bob` come from Section 5's example. **Do not hardcode 1088 for all ML-KEM**: ML-KEM-512 uses 768-byte ciphertexts and ML-KEM-1024 uses 1,568-byte ciphertexts. Use `encapsulationSize()` metadata and a protocol identifier to know exactly which level is active.

### Distinguishing raw ML-KEM ciphertext from Java key encodings

```java
byte[] rawCiphertext = message.encapsulation();
byte[] publicKeyEncoding = bob.getPublic().getEncoded();
```

`rawCiphertext.length` per FIPS 203 is 768, 1,088, or 1,568 bytes. `publicKeyEncoding` in a JDK software provider is typically **X.509 SubjectPublicKeyInfo**, which contains **ASN.1 metadata** and therefore has a length **different from** 800, 1,184, or 1,568 bytes of a **raw FIPS public key**. A protocol must select **one standard public key format** rather than passing an X.509 blob directly to a consumer expecting raw ML-KEM key bytes.

To test importing a public key with JCA:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// publicKeyEncoding obtained from bob.getPublic().getEncoded()
PublicKey imported = KeyFactory.getInstance("ML-KEM")
        .generatePublic(new X509EncodedKeySpec(publicKeyEncoding));
KEM.Encapsulator remoteSender = KEM.getInstance("ML-KEM")
        .newEncapsulator(imported);
```

This is an **excerpt**, requiring context and exception handling as in Section 5's program. It illustrates the **public key export/import boundary**; **never** export the private key to the sender. The consumer must verify that the public key comes from the intended peer via certificates/trust store or an equivalent authentication mechanism, since `KeyFactory` only parses the key format and **does not authenticate identity**.

## 7. `Encapsulated`: its three components and how to transmit properly

After calling:

```java
KEM.Encapsulated message = alice.encapsulate();
```

the returned object contains:

| Component | Type | Meaning | How to Use |
|---|---|---|---|
| `message.key()` | `SecretKey` | Shared secret computed by the sender. | **Keep secret**; feed into KDF/protocol or key-confirmation step. |
| `message.encapsulation()` | `byte[]` | ML-KEM ciphertext. | **Send to receiver** per protocol, validating length. |
| `message.params()` | `byte[]` or `null` | Auxiliary KEM parameters if required by the algorithm/provider. | For standard ML-KEM **no extra spec is required**, usually `null`; do not assume this for other KEMs. |

Java's `KEM.Encapsulated` returns **defensive copies of `byte[]`** from `encapsulation()`/`params()` so callers cannot accidentally mutate internal state. However, **copying does not turn ciphertext into a secret**: the ciphertext may be public per the KEM model, whereas the shared secret must be protected.

In a protocol, include at least metadata specifying the **algorithm/parameter set**, **session**, **public key format**, **payload size**, and **field encoding**. Never trust a length field from untrusted network input to allocate arbitrary buffers: strictly bound sizes against the allowlisted algorithms and expected dimensions.

## 8. Two distinct failure modes: wrong length vs. implicit rejection

This is the most common source of confusion when testing ML-KEM: **not every corrupted ciphertext makes `decapsulate` throw an exception**.

### 8.1. Wrong length: rejected with `DecapsulateException`

Per the JDK `KEM.Decapsulator.decapsulate(byte[])` contract, a ciphertext whose length **differs from** `decapsulator.encapsulationSize()` is rejected with `DecapsulateException`.

```java
// ML-KEM-768 expects exactly 1,088 bytes.
byte[] tooShort = Arrays.copyOf(ciphertext, ciphertext.length - 1);
try {
    decapsulator.decapsulate(tooShort);
    throw new AssertionError("Expected invalid-length failure");
} catch (DecapsulateException expected) {
    System.out.println("Invalid ciphertext length rejected");
}
```

This is an **excerpt** from Section 5's program; it requires valid `ciphertext` and `decapsulator` variables along with `import java.util.Arrays` and `import javax.crypto.DecapsulateException`. When reading from the network, **validate maximum length and framing before allocating or parsing** to prevent resource exhaustion.

### 8.2. Valid length but modified: may return a different secret

FIPS 203 uses **implicit rejection** during decapsulation. Given a **valid-length** ciphertext that does not correspond to the original encapsulation, an implementation can **derive and return an alternate shared secret** instead of signaling an error. The goal is to avoid exposing an oracle indicating whether decryption succeeded or failed via the return behavior.

```text
Original ciphertext c:
  Alice -> Encaps(c) => shared_A
  Bob   -> Decaps(c) => shared_B     (normally shared_A == shared_B)

Modified ciphertext c' of the same length:
  Alice -> still holds shared_A
  Bob   -> Decaps(c') => shared_B'   (normally shared_B' != shared_A)
                                 |
                           may NOT throw an exception
```

**Do not** write tests like:

```java
// WRONG: not every modified ciphertext throws DecapsulateException!
// assertThrows(DecapsulateException.class,
//         () -> decapsulator.decapsulate(mutatedCiphertext));
```

Instead, negative tests should distinguish:

- **Wrong length** → API must reject.
- **Valid length but wrong content** → do not assume an exception; in software-provider tests, assert that the output **does not match** the original shared secret with overwhelming probability, or test against controlled reference vectors.
- **Wrong private key** of the same parameter set → normally produces a different secret for the same ciphertext; never treat this as an identity check.
- **Non-extractable `SecretKey.getEncoded()`** (HSM) → shift tests to **key confirmation via a provider-supported primitive**, rather than forcing secret export.

**Never expose an "implicit rejection happened" status** over the network to the peer. FIPS 203 intentionally handles malformed inputs uniformly to reduce information leakage. The protocol should rely on **session keys + authentication checks**, not on whether `decapsulate()` threw an exception.

### Why is the absence of an exception insufficient to prove protocol success?

A `decapsulate(ciphertext)` call returning a `SecretKey` only indicates the API computed a secret value from the input. **It does not confirm the sender's identity**, prove the ciphertext was unmodified, or prove both sides share the same key without **key confirmation**.

When keys mismatch, message authentication (*authentication tag*) in an AEAD layer such as **AES-GCM** or a standardized key-confirmation check must catch the disagreement. Never send raw keys to "verify a match," as that defeats key exchange.

## 9. Testing all three parameter sets

To avoid hardcoding `1088`/`32` everywhere, create a standalone test **`MLKemParameterMatrix.java`**. It runs on JDK 25+ and verifies:

- Each parameter set generates a valid key pair.
- Encapsulation and decapsulation yield the same secret.
- `encapsulationSize`/`secretSize` on both sender and receiver match the standard.
- Each encapsulation produces fresh output; the test does not compare ciphertexts across **two separate runs** against a golden string.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MLKemParameterMatrix {
    private record Case(String algorithm, int ciphertextBytes) { }

    private static boolean equalSecrets(SecretKey a, SecretKey b) {
        byte[] x = a.getEncoded();
        byte[] y = b.getEncoded();
        if (x == null || y == null) {
            throw new IllegalStateException(
                    "This matrix test needs extractable software keys");
        }
        try {
            return MessageDigest.isEqual(x, y);
        } finally {
            Arrays.fill(x, (byte) 0);
            Arrays.fill(y, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        Case[] cases = {
                new Case("ML-KEM-512", 768),
                new Case("ML-KEM-768", 1088),
                new Case("ML-KEM-1024", 1568)
        };

        for (Case test : cases) {
            KeyPair pair = KeyPairGenerator
                    .getInstance(test.algorithm())
                    .generateKeyPair();

            // All three parameter sets can use the "ML-KEM" KEM family.
            KEM kem = KEM.getInstance("ML-KEM");
            KEM.Encapsulator enc = kem.newEncapsulator(pair.getPublic());
            KEM.Decapsulator dec = kem.newDecapsulator(pair.getPrivate());

            if (enc.encapsulationSize() != test.ciphertextBytes()
                    || dec.encapsulationSize() != test.ciphertextBytes()
                    || enc.secretSize() != 32
                    || dec.secretSize() != 32) {
                throw new AssertionError("Unexpected KEM parameters: "
                        + test.algorithm());
            }

            for (int i = 0; i < 3; i++) {
                KEM.Encapsulated output = enc.encapsulate();
                byte[] ciphertext = output.encapsulation();
                if (ciphertext.length != test.ciphertextBytes()) {
                    throw new AssertionError("Wrong ciphertext length");
                }
                SecretKey recovered = dec.decapsulate(ciphertext);
                if (!equalSecrets(output.key(), recovered)) {
                    throw new AssertionError("Secret mismatch: "
                            + test.algorithm());
                }
                Arrays.fill(ciphertext, (byte) 0);
            }

            System.out.printf("%s: PASS (ciphertext=%d, secret=%d)%n",
                    test.algorithm(), test.ciphertextBytes(), 32);
        }
    }
}
```

Run:

```bash
javac --release 25 MLKemParameterMatrix.java
java MLKemParameterMatrix
```

Output when all checks pass:

```text
ML-KEM-512: PASS (ciphertext=768, secret=32)
ML-KEM-768: PASS (ciphertext=1088, secret=32)
ML-KEM-1024: PASS (ciphertext=1568, secret=32)
```

**Testing alone does not prove comprehensive cryptographic security.** This program verifies only round-trips and sizes on the active provider; it does not replace standard **Known Answer Tests (KAT)**, constant-time/side-channel evaluation, RNG auditing, or FIPS validation. Always test on the exact target environment when upgrading JDKs or providers.

## 10. Is `SecretKey` immediately an AES key after encapsulation?

When calling:

```java
KEM.Encapsulated output = encapsulator.encapsulate();
SecretKey kemSecret = output.key(); // typically algorithm name "Generic"
```

`kemSecret` is a **32-byte shared secret** from ML-KEM—not an AES key already separated by role and bound to a protocol transcript. KEM provides keying material; deriving **encryption keys**, **MAC keys**, **IVs/nonces**, **key confirmation**, or **key separation** requires protocol design.

On **JDK 25 LTS and later**, `javax.crypto.KDF` is official per **[JEP 510](https://openjdk.org/jeps/510)** and supports HKDF:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

// kemSecret is the "Generic" SecretKey returned by KEM.
// sessionSalt: byte[] agreed upon between both parties by the protocol.
static SecretKey deriveTrafficKey(
        SecretKey kemSecret, byte[] sessionSalt) throws Exception {
    byte[] info = "example-protocol:v1:client-to-server:aes-gcm"
            .getBytes(StandardCharsets.UTF_8);

    var spec = HKDFParameterSpec.ofExtract()
            .addIKM(kemSecret)
            .addSalt(sessionSalt)
            .thenExpand(info, 32);

    return KDF.getInstance("HKDF-SHA256").deriveKey("AES", spec);
}
```

This is a **method snippet**, not a complete protocol. It demonstrates passing a `SecretKey` as IKM to KDF without **requiring `kemSecret.getEncoded()`**, which helps when providers handle non-extractable secrets. There is **no guarantee** that every KEM/KDF/HSM provider combination supports this; verify actual compatibility in tests.

Both sides must supply **identical IKM (from KEM), salt, info, and output length** to derive the same AES key. In a real protocol, `info` must carry the protocol identifier, version, direction, and session context per specification; never randomize those labels. **AES-GCM nonces/IVs are separate encryption parameters**—never pick one value and reuse it across messages just because a KDF was used.

### Proper comparison in demos vs. proper confirmation in production

| Purpose | How to Do It | What Not to Do |
|---|---|---|
| **Software-provider unit test** | `MessageDigest.isEqual(a.getEncoded(), b.getEncoded())` without logging secrets. | Print or log secret bytes to compare manually. |
| **HSM interop test** | Ensure the provider offers **key confirmation or a crypto operation** over non-exportable keys. | Force key export just to keep the test unchanged. |
| **Production key confirmation** | Protocol verifies an **HMAC/AEAD tag** over an authenticated transcript/context using properly derived keys. | Send raw shared secrets or compare bare secret hashes out of context without security analysis. |
| **Post-quantum security assessment** | Pick ML-KEM parameters per policy, authenticate identities, and use a reviewed protocol. | Assume any use of `KEM` prevents MITM or carries FIPS certification. |

Per **NIST SP 800-227 (final September 2025)**, **key confirmation** is a valuable component of key establishment, especially for catching mismatches from tampered ciphertexts or transmission faults. Successful AES-GCM decryption/verification **can serve as key confirmation in certain protocols**, provided it properly binds **context, algorithms, identities, and transcript**; merely seeing a decrypted "hello" does not by itself prove peer authentication.

## 11. Providers and algorithm support in newer JDKs

According to Java 25/27 standard algorithm names, **KEM** algorithm names include:

- `ML-KEM`: family name supporting ML-KEM-512/768/1024 where offered by the provider.
- `ML-KEM-512`, `ML-KEM-768`, `ML-KEM-1024`: KEM with a specific parameter set.
- `DHKEM`: a **different KEM**, based on Diffie–Hellman, not post-quantum ML-KEM.

**SunJCE** in OpenJDK/Oracle JDK 25 supports **ML-KEM KEM**, **KeyFactory**, and **KeyPairGenerator**. Because JCA allows external providers (including hardware providers), **never assume a custom runtime image or alternate distribution has the exact same provider set**.

### Checking the provider after key-based selection

```java
KEM kem = KEM.getInstance("ML-KEM");
KEM.Encapsulator enc = kem.newEncapsulator(pair.getPublic());
KEM.Decapsulator dec = kem.newDecapsulator(pair.getPrivate());

System.out.println("Encapsulator provider: " + enc.providerName());
System.out.println("Decapsulator provider: " + dec.providerName());
```

This is an **excerpt** requiring `pair` from `KeyPairGenerator` and matching imports. Per the Javadoc, `KEM.getInstance` can perform **delayed provider selection** based on key type and parameters when creating encapsulators/decapsulators. Calling `enc.providerName()` or `dec.providerName()` is therefore more reliable than guessing the provider from `"ML-KEM"` alone.

**Concurrency note:** `KEM`, `Encapsulator`, and `Decapsulator` are immutable per the Javadoc and their methods are safe for concurrent calls; **every `encapsulate()` call produces fresh output**. This differs from Java 25's `KDF` engine, which **is not guaranteed thread-safe by default**. Never extrapolate thread-safety guarantees from one cryptographic class to others like `Cipher` or `KDF`.

### When to select a provider explicitly

```java
// Syntax illustration only, when policy genuinely requires a specific provider.
KEM fixed = KEM.getInstance("ML-KEM", "SunJCE");
```

Naming a provider explicitly can be appropriate when adhering to an evaluated policy or hardware device, but **avoid hardcoding `"SunJCE"` in general-purpose libraries** unnecessarily. On HSMs, private keys may be **non-exportable**, requiring a provider that handles that exact key representation. A key created by provider A will not necessarily work with decapsulation on provider B if handles or formats are incompatible.

**Using a standard algorithm ≠ FIPS certification:** FIPS 203 defines ML-KEM; the fact that a Java runtime ships ML-KEM **does not prove** the overall cryptographic module or system is FIPS 140 validated, does not prove your key-establishment protocol is secure, and does not replace side-channel or HSM reviews.

## 12. Common mistakes in ML-KEM programs

| Mistake / Assumption | Why Is It Wrong? | How to Fix It |
|---|---|---|
| "`javax.crypto.KEM` was newly added in Java 24." | **The KEM API arrived in Java 21 (JEP 452)**; Java 24 added the **ML-KEM implementation** per JEP 496. | Distinguish the **API engine** from **provider/algorithm support**. |
| "ML-KEM in Java 24 is still preview." | JEP 496 is an **official** feature requiring no preview flags. | Use standard JDK 24+ APIs, preferring JDK 25 LTS for new systems. |
| "`KEM.getInstance("AES")` creates an AES session key." | AES is a symmetric cipher, not a KEM algorithm name. | Use `KEM.getInstance("ML-KEM")`, then KDF/AES separately. |
| "`KeyPairGenerator` directly returns the shared secret." | It only creates a public/private key pair. | Use encapsulation on the sender and decapsulation on the receiver. |
| "`encapsulation()` is a secret to keep private." | It is the **ciphertext** sent over a public channel. | **Keep `key()` secret**; transmit only the ciphertext. |
| "Any wrong valid-length ciphertext always makes decapsulation throw." | **Implicit rejection** can return a different secret. | Authenticate via key confirmation/AEAD; never treat lack of an exception as success. |
| "Wrong-length ciphertexts should still be passed to decapsulate to see what happens." | The API specifies `DecapsulateException` on wrong size; network inputs must be bounded. | Validate framing/size early, handle exceptions, and limit allocations. |
| "`getPublic().getEncoded().length` must be 1184 for ML-KEM-768." | That is typically **X.509 encoding**, not a raw FIPS key. | Distinguish key encoding wrappers from raw dimensions. |
| "`SecretKey.getAlgorithm()` must be `AES` right after `encapsulate()`." | The default secret algorithm name is **`Generic`**. | Use a KDF and labels to derive AES keys per protocol. |
| "Running `MessageDigest.isEqual` across two machines completes authentication." | Comparing secrets that way would expose them; it is insecure. | Use only in local unit tests; over the network use protocol key confirmation. |
| "Every provider supports `SecretKey.getEncoded()`." | HSMs/private handles may prohibit exporting key bytes. | Use key handles + compatible provider primitives and test interop. |
| "Bob's public key can be fetched over plain HTTP." | An attacker can swap the public key for a **MITM/key-substitution** attack. | Authenticate public keys/certs and transcripts with a reviewed protocol. |
| "Reusing AES-GCM nonces is safe because ML-KEM is post-quantum." | ML-KEM does not change **per-AES-key nonce uniqueness** requirements. | Manage AEAD nonces properly under a key-separated protocol. |
| "Calling `encapsulate()` twice yields the same ciphertext." | Every encapsulation generates a fresh secret and ciphertext. | Keep each `(secret, ciphertext)` pair matched together. |

### Exceptions to distinguish

| API | Main Error Class | Appropriate Handling |
|---|---|---|
| `KeyPairGenerator.getInstance("ML-KEM-768")` | `NoSuchAlgorithmException` if provider/algorithm is missing. | Check JDK/provider; fail with an unsupported-environment error. |
| `KEM.getInstance("ML-KEM")` | `NoSuchAlgorithmException`. | Never silently downgrade to a weaker algorithm. |
| `KEM.newEncapsulator(publicKey)` | `InvalidKeyException` if key is invalid or incompatible. | Reject the public key; do not arbitrarily interpret it under another algorithm. |
| `KEM.newDecapsulator(privateKey)` | `InvalidKeyException` if private key is unsuitable. | Verify key provenance and provider configuration. |
| `Decapsulator.decapsulate(ciphertext)` | `DecapsulateException` for invalid inputs such as **wrong length**. | Reject the message; log a non-sensitive error code. |
| `Decapsulator.decapsulate` with valid-length tampered ciphertext | May **return a different secret** due to implicit rejection. | Let key confirmation / AEAD tag detect the mismatch; do not expose an internal-state oracle. |

**Warning:** never catch `GeneralSecurityException` and continue with a hardcoded default key just to keep a connection alive; that is a **fail-open** key-establishment bug. When key establishment fails, abort the session or execute a **protocol-negotiated, downgrade-protected** fallback—never downgrade silently.

## 13. Protocol security: ML-KEM alone does not authenticate peers

### Public key authentication is a prerequisite

In the two-party ciphertext-exchange model, Alice must **authenticate Bob's public key**. If an attacker can swap the public key in transit:

1. Alice thinks she received Bob's public key, when she actually received the attacker's key.
2. Alice encapsulates to the attacker's key, creating a secret the attacker can decapsulate with their own private key.
3. Without authentication/key binding, `KEM` succeeding without error does not mean Alice is talking to Bob.

Real protocols must therefore authenticate public keys via **certificate/trust chains, signatures, or a designed authentication mechanism**. ML-KEM itself is not ML-DSA; **ML-DSA** (FIPS 204) is the post-quantum digital signature scheme for that role.

### Defending against ciphertext tampering and downgrades

Even when the public key is authenticated, an attacker can modify the KEM ciphertext. With **implicit rejection**, Bob can end up with a **different shared secret** without an exception being thrown. If that raw secret is used unconfirmed, both sides will hold different keys, or poor protocol design could accidentally leak information.

A secure protocol must specify:

- Authenticated **algorithm/parameter-set negotiation**, preventing downgrades from ML-KEM-768 to policy-prohibited sets.
- **Protocol version, identities, context, and transcript binding** during key derivation.
- **Key confirmation** protected with an appropriate cryptographic primitive using the derived keys (e.g., an AEAD-authenticated message), where required by the protocol.
- **Never send raw shared secrets** and never put key bytes in logs, exceptions, URLs, or metrics.
- **Resource limits** (payload size, decapsulation count, rate limits) to mitigate DoS from untrusted input.
- **Private key lifetimes and key rotation**, provider availability and auditing, and controlled data-recovery plans.

**Never build a custom TLS replacement from this example alone.** For network connections, use **TLS 1.3, HPKE, or another standardized, battle-tested protocol** supporting the required PQ/hybrid mechanisms.

### Hybrid key establishment

Many modern protocols combine **ML-KEM** with a **classical** component such as X25519 to avoid relying solely on one primitive family during the post-quantum transition. This does **not** mean you can arbitrarily concatenate the raw shared secrets of the two primitives and use the result as an AES key:

```text
ML-KEM secret ─────┐
                   ├─► protocol-defined hybrid combiner / KDF
X25519 secret ─────┘             │
                                └─► symmetric traffic keys
```

Ordering, encoding, KDF labels, transcripts, and downgrade protection must follow the specification of the **exact hybrid protocol**. Never take standalone `KEM.getInstance("ML-KEM")` and claim an application has authenticated hybrid TLS.

## 14. Operational testing on JDK 25/27

| Test Case | Evaluation Method | Pass Criteria |
|---|---|---|
| **ML-KEM-768 round trip** | Run `MLKemRoundTrip` with software provider. | Both `SecretKey` instances match; ciphertext 1,088 bytes, secret 32 bytes. |
| **Parameter matrix** | Run `MLKemParameterMatrix` on 512/768/1024. | All 3 PASS; ciphertext sizes match FIPS 203. |
| **Wrong-length input** | Truncate by one byte. | `DecapsulateException` caught; no session established. |
| **Valid-length tampered input** | Flip one bit in ciphertext. | Do not require an exception; verify secret mismatch or key-confirmation failure. |
| **Wrong key pair** | Decapsulate ciphertext with a different private key of the same parameter set. | Derived secret must not establish a session; key confirmation / AEAD fails. |
| **Alternate provider** | Run on a supported JDK/distribution or HSM. | Algorithm/key formats interoperate; `SecretKey` need not be exportable. |
| **Minimal `jlink` runtime image** | Run test via `image/bin/java`. | Provider and `java.base` module work; hardware support verified if needed. |
| **Authentication** | Attempt to swap a valid public key for another during distribution. | Trust/identity validation **rejects** before establishing a session. |
| **KDF + AEAD integration** | Derive matching traffic keys; encrypt/decrypt with tag. | Valid ciphertext and tag pass; modified ciphertext/KDF context/tag are rejected. |
| **DoS / rate limiting** | Send bursts of wrong-length messages, oversized inputs, and excessive requests. | Bounded allocations, no CPU/heap exhaustion, no secret leaks in errors. |

### When upgrading the JDK or changing providers

Follow a **JDK 25 LTS → newer JDK** progression:

1. Record the exact **vendor, JDK/build version, OS/CPU**, security providers, and their order.
2. Verify `KEM.getInstance("ML-KEM")`, `KeyPairGenerator.getInstance("ML-KEM-768")`, and `KeyFactory.getInstance("ML-KEM")` remain available.
3. Run the matrix test across all three parameter sets and negative tests (especially length checks and implicit rejection).
4. Test **X.509 public key** import/export and private key/certificate formats **only within permitted boundaries**, never logging or saving raw private keys.
5. Run **interop** across two endpoints/providers and test real protocol key confirmation, not just two sides in one JVM.
6. Benchmark **key generation**, **encapsulate**, **decapsulate**, heap/RSS, and request p95/p99; larger ciphertexts than classical algorithms can affect bandwidth and handshakes.
7. Verify **FIPS/crypto validation** policies against the actual provider and configuration; never equate algorithm support with compliance certification.
8. Maintain a rollback plan that does not alter cryptography for established sessions unauthenticatedly; **never introduce silent downgrade paths**.

**Never measure speed with a 10-iteration loop and treat it as a production guarantee.** RNG/JIT/GC overhead, hardware acceleration, HSMs, networking, and traffic volume all have major effects. Use warm-ups, sufficient samples, versioned inputs, and recorded code.

## 15. Self-check questions and exercises

1. In which JDK did `javax.crypto.KEM` become official? In which JDK and JEP did Java add official ML-KEM support? Is `--enable-preview` required?
2. In the Alice/Bob model, who holds the private key, who calls `newEncapsulator`, and who calls `newDecapsulator`?
3. How do `KEM.Encapsulated.key()` and `KEM.Encapsulated.encapsulation()` differ? Which component may be sent to the receiver?
4. Why are `KeyPairGenerator.getInstance("ML-KEM-768")` and `KEM.getInstance("ML-KEM")` different calls yet usable together?
5. State the raw ciphertext and shared secret sizes for ML-KEM-512, ML-KEM-768, and ML-KEM-1024. Why does `publicKey.getEncoded().length` not necessarily equal the raw FIPS 203 public key length?
6. What is `SecretKey.getAlgorithm()` typically right after `encapsulate()`? Should that value be passed directly to `Cipher.getInstance("AES/GCM/NoPadding")` without defining a key derivation protocol?
7. If a 1,087-byte ciphertext is given to ML-KEM-768, what should `decapsulate` do? What if the ciphertext is 1,088 bytes but has one bit flipped?
8. Why can local tests use `MessageDigest.isEqual(a.getEncoded(), b.getEncoded())`, whereas network code cannot simply send `a.getEncoded()` over the wire?
9. If both sides obtain different secrets after encapsulate/decapsulate without an exception, what mechanism should the protocol rely on to detect it?
10. If you add `KDF.getInstance("HKDF-SHA256")` on Java 24, what is the status of the KDF API there? How does that differ on JDK 25+?
11. Why **must** an ML-KEM public key be authenticated before use? Does ML-KEM replace ML-DSA digital signatures or TLS certificates?
12. An application needs hybrid ML-KEM+X25519. Why not simply concatenate the two raw secret arrays and slice the first 32 bytes as an AES key?
13. When `SecretKey.getEncoded() == null` due to an HSM, how must an equal-secret test be adapted?
14. Write a test for `ML-KEM-1024` verifying a 1,568-byte ciphertext and 32-byte secret. What is the advantage of calling `encapsulationSize()`/`secretSize()` instead of hardcoding?
15. A minimal runtime image with only `java.base` runs `KEM` on OpenJDK, but HSM integration fails. Which provider, module, and configuration checks should you inspect before concluding the algorithm is unsupported?

## 16. Standards and official references

- [OpenJDK — JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452): **`javax.crypto.KEM` official since Java 21**, distinguishing the generic API from the ML-KEM algorithm.
- [OpenJDK — JEP 496: Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496): **official FIPS 203 ML-KEM support in Java 24**.
- [NIST — FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://doi.org/10.6028/NIST.FIPS.203): **KeyGen/Encaps/Decaps**, three parameter sets, ciphertext/shared secret sizes, input validation, and implicit rejection.
- [NIST — SP 800-227: Recommendations for Key-Encapsulation Mechanisms (Final, September 2025)](https://csrc.nist.gov/pubs/sp/800/227/final): secure KEM usage, authentication, key confirmation, protocol requirements, and key management.
- [Oracle — `javax.crypto.KEM`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.html): `getInstance`, `newEncapsulator`, `newDecapsulator`, provider selection, and thread-safety.
- [Oracle — `KEM.Encapsulator`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.Encapsulator.html): `encapsulate`, `encapsulationSize`, `secretSize`, and `providerName`.
- [Oracle — `KEM.Decapsulator`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): `decapsulate`, parameters/exceptions, ordering, and key material lengths.
- [Oracle — `KEM.Encapsulated`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.Encapsulated.html): `key`, `encapsulation`, and `params`.
- [Oracle — `javax.crypto.KEM`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.html): verify the API continues to apply on current JDKs.
- [Oracle — `NamedParameterSpec`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
- [Oracle — Java Security Standard Algorithm Names, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): `ML-KEM`, `ML-KEM-512/768/1024` names for KEM and key pairs, plus `Key.getAlgorithm()` rules.
- [Oracle — JDK Providers Documentation, JDK 25](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): ML-KEM support via SunJCE and other JCA providers/algorithms.
- [Oracle — Java Cryptography Architecture (JCA) Reference Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): KEM examples, key import/export, and engine/provider management.
- [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): **`javax.crypto.KDF` official from Java 25**, convenient for HKDF after ML-KEM.
- [Oracle — `HKDFParameterSpec`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): using `SecretKey` IKM, salt, and info.
- [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497): **ML-DSA is for digital signatures**, not KEM.

**Remember:** `javax.crypto.KEM` has been an **official API since Java 21**, and **ML-KEM has been supported since Java 24** via JEP 496 and continues in JDK 25–27. Bob generates the key pair, Alice **encapsulates using the public key** to receive `(sharedSecret, ciphertext)`, and Bob **decapsulates using the private key** to obtain the matching shared secret. Only the **ciphertext** travels over the network; never transmit raw secrets. **Wrong lengths** normally throw `DecapsulateException`, while **valid-length tampered content** can trigger **implicit rejection and yield a different secret**. For real security, authenticate public keys, use KDF/key confirmation per a standard protocol, and test interoperability with your deployed provider and JDK.

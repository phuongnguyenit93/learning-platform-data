# Distinguishing Protocol Prehash from Manual Message Hashing in EdDSA (Java 15+)

## 1. Goal: Two Things That Sound Similar but Are **Different Algorithms**

With EdDSA digital signatures, the phrase "hash the data then sign" is very easy to misunderstand. **Ed25519ph** and **Ed448ph** are **complete modes defined by RFC 8032**, encompassing both how prehashing (*prehash*) **and** *domain separation* work inside the signature algorithm. They are **not equivalent** to a developer manually calling `MessageDigest` and passing the digest into standard **Ed25519/Ed448** mode.

Here is the distinction to keep in mind:

```text
Correct for Ed25519ph:
    Ed25519ph_sign(privateKey, message M, context C)

Not equivalent to Ed25519ph:
    Ed25519_sign(privateKey, SHA-512(M))
```

Both cases use a hash function somewhere, yet the hashing method, **mode flag**, **context**, and inputs to nonce/challenge generation differ. If the sender signs one way while the receiver verifies the other way, the signature normally **fails verification** even when using the same key and the same original message.

**Lesson objectives:**

1. Understand **PureEdDSA** (`Ed25519`, `Ed448`) and **HashEdDSA/prehash** (`Ed25519ph`, `Ed448ph`) per RFC 8032.
2. Distinguish **algorithm-level `PH(M)`** from a **manually computed digest before calling `Signature.update`**.
3. Use `java.security.spec.EdDSAParameterSpec` (`prehash` and `context`) in Java 15+.
4. Write runnable Java code proving `Ed25519ph(M)` **does not verify as** `Ed25519(SHA-512(M))`.
5. Understand Ed25519ctx, context bytes, mode mismatches, keys/curves, signature sizes, and cross-platform interoperability.
6. Choose modes based on the **protocol contract**, rather than enabling prehash assuming it is automatically faster or more secure.

`EdDSAParameterSpec` and `Signature.setParameter(AlgorithmParameterSpec)` are official Java SE APIs still supported in modern Java. No preview APIs or superseded internal solutions are needed.

## 2. Explaining via M, PH(M), H, and Signature

Notation:

- `M`: **the entire message bytes** defined by the protocol to be signed. For example, UTF-8 bytes of a string, or a serialized payload canonicalized by rule.
- `PH(M)`: the **prehash function at the EdDSA variant level**. For pure variants, `PH(M) = M`; for prehash variants, `PH` is the hash function specified by the RFC.
- `H`: the hash function used by the **EdDSA signature mechanism itself** when computing nonces/challenges along with domain separation parameters. It is not an operation the application inserts arbitrarily.
- `C`: **context bytes** (when allowed by the mode); they are part of variant selection and must match between signing and verification.
- `F`: the **prehash mode flag**, e.g., `0` for non-prehash variants and `1` for prehash variants per RFC 8032.

### 2.1. PureEdDSA Does Not Mean "No Hash Used"

In **pure Ed25519** mode, the library still uses **SHA-512 internally** during signature generation. "Pure" simply means there is **no separate `PH(M)` step on the input**: the `PH` operator is the identity function, i.e., `PH(M) = M`.

For **pure Ed448**, the algorithm uses SHAKE256 inside its signature generation steps, yet also has no separate `PH(M)` step on the message.

Thus, the following statements are **wrong**:

- "Pure Ed25519 does not hash the message."
- "To make Ed25519 secure, you must manually SHA-512 before signing."
- "Ed25519ph is just Ed25519 called with a 64-byte message."
- "Pre-hashing manually is compatible with Ed25519ph."

What is true is that **within the same algorithm family, each mode has its own exact rules**.

### 2.2. Pure vs. Prehash at the Protocol Level

| Variant per RFC 8032 | Curve | `PH(M)` | Domain separation | Data the application should feed into Java `Signature.update` |
| --- | --- | --- | --- | --- |
| **Ed25519** | edwards25519 | `M` | No `dom2` in pure variant, no context | **Original M** |
| **Ed25519ctx** | edwards25519 | `M` | `dom2`, with context mode | **Original M**, set context via spec |
| **Ed25519ph** | edwards25519 | `SHA-512(M)` (64 bytes) | `dom2` with `phflag = 1` and context | **Original M**, set `prehash = true` |
| **Ed448** | edwards448 | `M` | `dom4`, supports context | **Original M**, `prehash = false` mode |
| **Ed448ph** | edwards448 | `SHAKE256(M, 64)` (64 bytes) | `dom4` with `phflag = 1` and context | **Original M**, set `prehash = true` |

**Special point for Ed448ph:** the prehash function is **SHAKE256 with an exact 64-byte output**, **not SHA-512**. Never substitute `MessageDigest.getInstance("SHA-512")`. Also do not infer whether a provider supports `SHAKE256` in `MessageDigest` merely because it supports `Signature("Ed448")`: those are separate services.

Prehash mode can help certain protocols/signatures process messages in specific ways, yet it **does not change** the signature length for a curve: Ed25519/Ed25519ph are both 64 bytes, and Ed448/Ed448ph are both 114 bytes. **You cannot identify the mode solely from signature length.**

## 3. Why Does `Ed25519ph(M)` Differ from `Ed25519(SHA-512(M))`?

Distinguish the two paths:

```text
                        MESSAGE M
                            |
           +----------------+----------------+
           |                                 |
    CORRECT: Ed25519ph               DIFFERENT: manual hash
           |                                 |
     RFC 8032 selects                application computes
     PH(M) = SHA-512(M)                D = SHA-512(M)
           |                                 |
     RFC 8032 applies                 Pure Ed25519
     phflag=1, dom2                   signs D itself
     and matching context                    |
           |                                 |
      signature S_ph                  signature S_plainD
           |                                 |
     Verify Ed25519ph(M)              Verify Ed25519(D)
```

`dom2` is RFC 8032's domain separation mechanism for Ed25519ctx/Ed25519ph. It injects **mode** and **context** into internal hash steps involved in computing the nonce/challenge. Pure Ed25519 **does not** turn into Ed25519ph simply because the input bytes happen to be 64 bytes long.

Conceptually (showing **structure**, not complete implementation code):

```text
Ed25519ph:
    D = SHA-512(M)
    r = SHA-512(dom2(1, C) || secretPrefix || D)
    R = r * B
    k = SHA-512(dom2(1, C) || R || publicKey || D)
    S = (r + k * secretScalar) mod groupOrder
    signature = Encode(R) || Encode(S)

Pure Ed25519 given a digest as "message":
    D = SHA-512(M)
    r2 = SHA-512(secretPrefix || D)
    R2 = r2 * B
    k2 = SHA-512(R2 || publicKey || D)
    S2 = (r2 + k2 * secretScalar) mod groupOrder
    signature2 = Encode(R2) || Encode(S2)
```

These **conceptual** formulas highlight that **`dom2(1, C)` appears in prehash mode but not in pure Ed25519**; RFC 8032 is the authoritative source for byte order, encoding, and all validation checks. Never write your own cryptographic implementation from this diagram: scalar handling, point validation, endianness, constant-time execution, and edge cases must be handled by a trusted provider.

With the same private key and M, `Ed25519ph(M)` and `Ed25519(SHA-512(M))` signatures have different definitions; in the Java example in section 7, the two results actually **differ**, and cross-verification **fails**.

### 3.1. When Is "Hash Manually Then Sign" Actually Right?

There are **other protocols** that explicitly specify the signed object is a **digest D**, e.g., `D = SHA-256(serialize(document))`, which is then signed by a specific algorithm over the **bytes D**. In that case, the application is genuinely signing **D as the message** according to that protocol.

That can be valid for a carefully designed protocol, yet **do not call it Ed25519ph/Ed448ph** if it does not follow RFC 8032's variant rules. The verifier must know **exactly what is signed**: whether it is M, D, prefix || D, or a structure containing version, domain, algorithm ID, and key ID.

If your project has no contract specifying digest signing, **do not insert a manual `MessageDigest` step** before `Signature.update(...)`.

## 4. `EdDSAParameterSpec` in Java 15+: The Right API for Mode and Context

The `java.security.spec.EdDSAParameterSpec` class has existed since **Java 15**:

```java
new EdDSAParameterSpec(false);               // pure mode
new EdDSAParameterSpec(true);                // prehash mode
new EdDSAParameterSpec(false, contextBytes); // context mode
new EdDSAParameterSpec(true, contextBytes);  // prehash + context
```

These are **illustrative expressions**; the `contextBytes` lines require a valid byte array. The boolean value has **nothing** to do with "already prehashed manually on the client"; it **instructs the engine to use the corresponding variant**.

Per the Javadoc, modes are determined by the combination:

1. `prehash = true` → `Ed25519ph` or `Ed448ph` (depending on curve/key), with context if supplied.
2. `prehash = false`, **with context** → `Ed25519ctx` or `Ed448` with context.
3. `prehash = false`, **no context supplied** → default `Ed25519` or `Ed448`.

`EdDSAParameterSpec(boolean prehash)` represents **context not specified**. `EdDSAParameterSpec(boolean prehash, byte[] context)` represents **context supplied**, even an empty array. The Javadoc warns that a **present empty context may not be equivalent to an absent context**. Specifically for Ed25519, context mode is a distinct variant from pure Ed25519.

### 4.1. Context Length and Encoding

Context is supplied as a **`byte[]`**, not the character count of a Java String:

- **Maximum length 255 bytes**, not 255 Unicode code points.
- The two-parameter constructor **copies** the context data into the spec; `getContext()` returns an `Optional<byte[]>` containing a copy when context is present.
- Passing `null` to the context constructor throws `NullPointerException`; exceeding 255 bytes throws `InvalidParameterException`.
- To represent context as text, pick a stable encoding (such as `StandardCharsets.UTF_8`), version explicitly, and agree across sides on the **byte sequence**. An accented character may take multiple UTF-8 bytes; never apply different Unicode normalizations on different sides.
- Do not treat context as a password or secret. Its primary purpose is **domain separation**, separating distinct message classes/applications sharing a signature system.
- A context differing by a single byte causes signature verification to fail; never "fix" it by guessing among countless contexts in production.

Context example:

```java
byte[] context = "invoice-v1"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

EdDSAParameterSpec spec = new EdDSAParameterSpec(true, context);
```

This snippet belongs inside a method. Both signing and verifying sides must use the **same curve, mode, context bytes, message bytes, and matching public key**.

### 4.2. Calling `Signature` Properly

For a message M to be signed with **Ed25519ph**:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(true));
signer.initSign(privateKey);
signer.update(messageBytes); // Pass ORIGINAL M, not SHA-512(M)
byte[] signature = signer.sign();
```

This is an **illustrative snippet** requiring a valid `privateKey` and `messageBytes`, plus imports `java.security.*` and `java.security.spec.EdDSAParameterSpec`. In the complete example below, `setParameter(...)` is called **before `initSign` or `initVerify`**, followed by `update` and `sign/verify`.

Corresponding verification:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.setParameter(new EdDSAParameterSpec(true));
verifier.initVerify(publicKey);
verifier.update(messageBytes); // Still ORIGINAL M
boolean valid = verifier.verify(signature);
```

**Do not** do this if your goal is Ed25519ph:

```java
// WRONG for the Ed25519ph protocol:
byte[] digest = MessageDigest.getInstance("SHA-512")
        .digest(messageBytes);
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(digest);
byte[] notAnEd25519phSignature = signer.sign();
```

This is a **counterexample**. It can create a valid signature for the message **D = SHA-512(M)** under **pure Ed25519**, yet it does **not** produce an Ed25519ph signature of M.

### 4.3. Choose Standard Algorithm Names, Do Not Invent `"Ed25519ph"`

In modern **Java Security Standard Algorithm Names**, `Signature` has the standard names:

- `"Ed25519"`
- `"Ed448"`
- `"EdDSA"`

To select **prehash mode** on Java SE, use `setParameter(new EdDSAParameterSpec(true))`; do not assume `Signature.getInstance("Ed25519ph")` or `"Ed448ph"` is supported by every provider as a **standard JCA name**.

If the protocol fixes Ed25519, prefer the specific curve name `"Ed25519"`. With the generic `"EdDSA"`, an engine can handle different curves depending on keys/params; you must ensure the actual curve is enforced by the contract. **Algorithm name, mode, and curve are separate dimensions of information**.

A **standard name** does not guarantee every provider supports all parameters. When a provider lacks or rejects prehash/context, `setParameter` can throw `InvalidAlgorithmParameterException`. Never silently fall back to pure mode: that **changes the protocol and the signature output**.

## 5. Ed25519, Ed25519ctx, and Ed25519ph: Distinguishing Three Modes

All three modes use the edwards25519 curve and produce 64-byte signatures, yet their rules differ:

| Condition | Ed25519 | Ed25519ctx | Ed25519ph |
| --- | --- | --- | --- |
| Curve | edwards25519 | edwards25519 | edwards25519 |
| `PH(M)` | M | M | SHA-512(M), 64 bytes |
| `phflag` | Does not use `dom2` | 0 | 1 |
| Context | No context mode | Context present, RFC advises non-empty | Context per RFC, may be empty |
| Java `EdDSAParameterSpec` | `new EdDSAParameterSpec(false)` | `new EdDSAParameterSpec(false, C)` | `new EdDSAParameterSpec(true)` or `(true, C)` |
| Signature size | 64 bytes | 64 bytes | 64 bytes |
| Cross-verify as another mode | Should not / invalid by definition | No | No |

Common point of confusion: **`Ed25519ctx` has no prehash**, yet still uses **`dom2`** to separate domains. **`Ed25519ph` has both prehash and domain separation**. You cannot turn one mode into another simply by attaching or stripping context bytes after signing.

### Why Is Context Useful?

For instance, one service signs both "purchase orders" and "receipts." If the protocol specifies separately:

```text
Context A: orders-v1
Context B: receipts-v1
```

then a signature created under context A will **not verify as a context B signature** for the same M and same key. This is signature-level domain separation, reducing confusion when different message types share a signing mechanism.

**Context does not replace authorization.** If an attacker is allowed to use the private key and freely pick the context, they can still sign unauthorized data. Signing permissions per message type must be enforced by system design.

## 6. Ed448 and Ed448ph: Prehash Is **Not** SHA-512

For the edwards448 curve:

- **Pure Ed448**: `PH(M) = M`; per RFC 8032, the algorithm uses `dom4` even in non-prehash mode.
- **Ed448ph**: `PH(M) = SHAKE256(M, 64)`; that is, **SHAKE256 with a 64-byte output length**, with `phflag = 1` and corresponding `dom4`.
- Both have **114-byte** signatures, indistinguishable by size alone.
- `Ed448` can use context. Sender and receiver must agree on **context bytes** and absent-vs-empty handling if frameworks/APIs distinguish them.
- In Java, use `Signature.getInstance("Ed448")` and `EdDSAParameterSpec(true)` for **Ed448ph**; still feed **original M** into `update`.

```java
Signature signer = Signature.getInstance("Ed448");
signer.setParameter(new EdDSAParameterSpec(true));
signer.initSign(privateKeyEd448);
signer.update(messageBytes); // ORIGINAL M
byte[] signature = signer.sign();
```

This is an **illustrative snippet**, valid only when `privateKeyEd448` matches the curve and the provider supports the mode. Do not replace SHAKE256 with SHA-512, nor assume the runtime's `MessageDigest` provides SHAKE256 merely because Ed448ph is implemented in `Signature`.

**Interoperability note:** a non-Java library may offer a function named `sign_prehashed(...)` requiring the caller to supply an already-computed 64-byte digest, while Java's `Signature` with `EdDSAParameterSpec(true)` accepts **original M** and performs prehash internally. Two interfaces may both implement Ed25519ph/Ed448ph while having **different input contracts**. Read the peer API's documentation rather than guessing from the word "prehash."

## 7. Complete Java 15+ Example: Proper Signing/Verification and Proving Non-Equivalence

The example below **actually compiles and runs**, using Java SE's `KeyPairGenerator`, `Signature`, `EdDSAParameterSpec`, and `MessageDigest`. It tests:

1. `Ed25519(M)` (pure) verifies under **pure mode**.
2. `Ed25519ph(M)` verifies under **prehash mode**.
3. Signature `Ed25519(SHA-512(M))` **differs** from `Ed25519ph(M)`, and cross-verification fails.
4. An Ed25519ph signature is invalid if **message M** changes.
5. Ed25519ctx requires **matching context bytes**.
6. Ed448ph works with a **114-byte signature**; pure Ed448 cannot verify an Ed448ph signature.

### 7.1. File `EdDsaPrehashDemo.java`

Create the file with this exact name:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class EdDsaPrehashDemo {
    static byte[] sign(PrivateKey key, String algorithm,
            EdDSAParameterSpec spec, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance(algorithm);
        signer.setParameter(spec);
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(PublicKey key, String algorithm,
            EdDSAParameterSpec spec, byte[] message, byte[] sig)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.setParameter(spec);
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(sig);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        byte[] message = "Signed message 42".getBytes(StandardCharsets.UTF_8);
        byte[] other = "Signed message 43".getBytes(StandardCharsets.UTF_8);
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
        EdDSAParameterSpec ph = new EdDSAParameterSpec(true);

        byte[] pureSig = sign(pair.getPrivate(), "Ed25519", pure, message);
        byte[] phSig = sign(pair.getPrivate(), "Ed25519", ph, message);
        byte[] digest = MessageDigest.getInstance("SHA-512").digest(message);
        byte[] manualSig = sign(pair.getPrivate(), "Ed25519", pure, digest);

        System.out.println("Ed25519 pure verifies="
                + verify(pair.getPublic(), "Ed25519", pure, message, pureSig));
        System.out.println("Ed25519ph verifies="
                + verify(pair.getPublic(), "Ed25519", ph, message, phSig));
        System.out.println("ph equals pure(SHA-512(M))="
                + Arrays.equals(phSig, manualSig));
        System.out.println("ph verifies manual signature="
                + verify(pair.getPublic(), "Ed25519", ph, message, manualSig));
        System.out.println("pure verifies ph signature="
                + verify(pair.getPublic(), "Ed25519", pure, message, phSig));
        System.out.println("ph verifies other message="
                + verify(pair.getPublic(), "Ed25519", ph, other, phSig));

        byte[] context = "orders-v1".getBytes(StandardCharsets.UTF_8);
        byte[] wrongContext = "orders-v2".getBytes(StandardCharsets.UTF_8);
        EdDSAParameterSpec ctx = new EdDSAParameterSpec(false, context);
        byte[] ctxSig = sign(pair.getPrivate(), "Ed25519", ctx, message);
        System.out.println("Ed25519ctx verifies="
                + verify(pair.getPublic(), "Ed25519", ctx, message, ctxSig));
        System.out.println("context mismatch verifies="
                + verify(pair.getPublic(), "Ed25519",
                    new EdDSAParameterSpec(false, wrongContext), message, ctxSig));

        KeyPair pair448 = KeyPairGenerator.getInstance("Ed448")
                .generateKeyPair();
        byte[] ph448 = sign(pair448.getPrivate(), "Ed448", ph, message);
        System.out.println("Ed448ph length=" + ph448.length);
        System.out.println("Ed448ph verifies="
                + verify(pair448.getPublic(), "Ed448", ph, message, ph448));
        System.out.println("Ed448 pure verifies ph="
                + verify(pair448.getPublic(), "Ed448", pure, message, ph448));
    }
}
```

### 7.2. Compile / Run

Use a modern supported JDK whose `javac` accepts `--release 15` (e.g., JDK 21). Run in the directory containing the file:

```bash
javac --release 15 -encoding UTF-8 EdDsaPrehashDemo.java
java EdDsaPrehashDemo
```

The example was **compiled with `javac --release 15` and run successfully on a modern JDK (JDK 24)**, verifying Ed25519, Ed25519ph, Ed25519ctx, and Ed448ph. It simply requires JCA providers in the runtime to support the respective algorithm names and modes (the standard JDK `SunEC` provider does). A custom JRE/provider is not guaranteed to support all capabilities.

**Exact stdout of the example when services are supported:**

```text
Ed25519 pure verifies=true
Ed25519ph verifies=true
ph equals pure(SHA-512(M))=false
ph verifies manual signature=false
pure verifies ph signature=false
ph verifies other message=false
Ed25519ctx verifies=true
context mismatch verifies=false
Ed448ph length=114
Ed448ph verifies=true
Ed448 pure verifies ph=false
```

Because key pairs are generated randomly, private key, public key, or signature bytes **cannot** be hardcoded as output. In contrast, output based on `boolean` values, corresponding modes, and signature length is **deterministic** per EdDSA/RFC 8032, making it suitable for learning and testing.

### 7.3. Explaining Important Points in the Code

- Both `sign`/`verify` methods accept **`EdDSAParameterSpec`** as part of the **signature contract**, not merely the curve name. `setParameter` sets the mode before initializing the key.
- `pure` is created via `new EdDSAParameterSpec(false)`, and `ph` via `new EdDSAParameterSpec(true)`. Both use the **same** Ed25519 key pair and **same** original M inside `sign`.
- `pureSig` verifies properly when the recipient uses `pure`; `phSig` verifies properly when the recipient uses `ph`.
- `digest` is manually computed from M via `MessageDigest("SHA-512")` **solely to illustrate the counterexample**. `manualSig` signs digest D with **pure Ed25519**, not Ed25519ph(M).
- `Arrays.equals(phSig, manualSig)` returns `false`. In security systems, **never use byte comparison like this in place of `Signature.verify`**; it is only here to show the difference in the demo.
- `verify(... ph, message, manualSig)` returns `false`: a signature of pure(D) does **not** verify as ph(M).
- `verify(... pure, message, phSig)` returns `false`: a signature of ph(M) does **not** verify as pure(M).
- `verify(... ph, other, phSig)` returns `false`: changing message M invalidates the old signature.
- `ctx` carries context bytes `"orders-v1"`, so Ed25519ctx signs/verifies properly with that context; `"orders-v2"` yields `false` even with the same key and M.
- `pair448` is a **separate key pair belonging to Ed448**; it signs `ph448` using `EdDSAParameterSpec(true)`. The signature is **114 bytes** long, verifies under Ed448ph, and fails verification under pure Ed448.
- The program uses `StandardCharsets.UTF_8` to fix the byte encoding. Two visually identical strings with different encodings or Unicode normalizations are **two different messages** to a digital signature.

**Do not promote the `manualSig` example into production code merely because it still produces a valid signature.** If the protocol requires Ed25519ph, remove the manual `SHA-512` step and enable `EdDSAParameterSpec(true)` like the rest of the demo.

## 8. When an External Protocol Specifies Prehash: How to Read It Correctly

A technical specification may phrase this in one of several ways:

| Phrase in specification | Possible meaning | Mandatory clarifying questions |
| --- | --- | --- |
| "Sign with Ed25519" | Pure Ed25519 per RFC 8032 | Is there a context or special mode? What is the byte serialization? |
| "Sign with Ed25519ph" | Prehash variant **defined by RFC 8032** | Do signer and verifier support `phflag=1`, domain separation, and context? |
| "Sign with Ed448ph" | SHAKE256(M,64) per RFC and `dom4` | Are Ed448 curve, context bytes, and protocol version agreed upon? |
| "Hash the data and sign" | **Ambiguous**: could mean Ed25519ph, or signing a digest under pure Ed25519 | Which hash, who runs it, which mode, which bytes go into the signing API, which fields are verified? |
| "Sign SHA-256(payload) using Ed25519" | Likely a **custom protocol** signing digest `SHA-256(payload)` with pure Ed25519 | Are there explicit test vectors and canonicalization specs? Do not call this Ed25519ph |
| "The signing API accepts a precomputed digest" | The digest receiver may complete the rest of prehash mode, **or** sign the digest as a message | Does the API document `Ed25519ph` or `Ed25519`? How was the digest computed? |

### 8.1. Two Processing Layers Must Be Defined Separately

**The application protocol layer** decides which bytes constitute the message M to be signed: for instance, canonical JSON, a versioned binary structure, or file bytes. Meanwhile, the **cryptographic layer** decides Ed25519 vs. Ed25519ph vs. Ed448ph and how `PH` is computed.

For example, a system defines:

```text
M = UTF8("invoice-v1") || lengthPrefix || canonicalInvoiceBytes
signature = Ed25519ph(privateKey, M, context="orders-v1")
```

This is **illustrative protocol notation**, not Java source. In Java, construct the **complete M** per protocol and call `Signature.update(M)` with `EdDSAParameterSpec(true, contextBytes)`. Do not compute SHA-512(M) manually before calling `update`.

If the protocol **actually** specifies:

```text
D = SHA-256(canonicalInvoiceBytes)
signature = Ed25519(privateKey, D)
```

then this is **pure Ed25519 over D**, not Ed25519ph. The verifier must reconstruct the **same D** and use pure mode. Ideally, the protocol includes a version, algorithm ID, application-layer domain separation, and test vectors to reduce the risk of signing an ambiguous structure.

### 8.2. Signer and Verifier Must Agree on All Metadata

A signed payload should define all of these properties:

- **Curve**: Ed25519 or Ed448.
- **Signature mode**: pure, ctx, or prehash.
- **Context**: absent/present, byte length, and exact bytes.
- **Key ID/public key**: version, trust source, and mapping to the signing person/service.
- **Message serialization**: encoding, canonicalization, field ordering, line endings, normalization, byte order, delimiters, and prefix/length rules.
- **Signature encoding**: raw RFC 8032 bytes or custom wrapper; ensure the recipient knows clearly.
- **Version/protocol ID**: prevent interpreting the same byte array under different rules.
- **Signed data**: which fields belong in M and which do not; never trust unauthenticated metadata when it can alter signature meaning.

**Never infer mode from signature length**: Ed25519ph and pure Ed25519 are both 64 bytes; Ed448ph and pure Ed448 are both 114 bytes. **Never try modes sequentially until verify returns true** as a default mechanism: accepting a mode outside the contract opens the door to algorithm-confusion/downgrade attacks.

## 9. When Should Prehash Be Chosen?

RFC 8032 distinguishes PureEdDSA from HashEdDSA and notes that prehash modes **should not be used by default** just to increase security; they are primarily useful in certain protocol/API integration cases. Reason: collision resistance and the security assumptions of the prehash choice must be analyzed, rather than assuming "adding a hash automatically makes it stronger."

### Practical Recommendations

1. **When there is no special requirement**, choose **pure Ed25519** mode (or pure Ed448 per policy) supported by all parties.
2. **When the protocol standard requires exact Ed25519ph or Ed448ph**, use `EdDSAParameterSpec(true)`/appropriate context and standard test vectors — **do not** hash manually and use pure mode.
3. **When an external API only accepts a digest**, read its contract carefully: it may expect **PH(M)** to finish Ed25519ph, or simply sign the digest as the message. Those two behaviors differ.
4. **When considering prehash for very large messages**, do not assume enabling prehash automatically solves all memory/streaming concerns. Buffering behavior and data-size limits of `Signature` depend on the provider; benchmark in practice. Messages can be fed in chunks via `update(byte[], off, len)` or `update(ByteBuffer)`, while the mode is **still determined by `EdDSAParameterSpec`**.
5. **When domain separation by context is needed**, use RFC context and ensure signer/verifier agree on the exact rules. Context is not a replacement for authorization or key separation when required.
6. **When interoperability is needed**, prefer a test vector suite from the protocol itself, including negative tests (mismatched mode/context/message) rather than only a single `verify=true` sample.

### 9.1. Streaming via `update` Does Not Mean Manual Prehashing

`Signature` permits multiple `update` calls:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(true));
signer.initSign(privateKey);
signer.update(part1);
signer.update(part2);
byte[] signature = signer.sign();
```

This is an illustrative snippet with existing `privateKey`, `part1`, and `part2`. It signs **M = part1 || part2** in **prehash mode**. A system can stream parts of a message without manually computing `SHA-512(part1 || part2)`.

This **does not guarantee** the provider processes the message using constant memory; internally a provider might buffer. To verify memory/performance, measure and test on the exact target JDK/provider rather than relying on the mode name.

### 9.2. Do Not Unintentionally Hash Twice

A common mistake caught in code review:

```java
byte[] digest = MessageDigest.getInstance("SHA-512").digest(message);
Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(true));
signer.initSign(privateKey);
signer.update(digest); // NOT Ed25519ph(M)
byte[] signature = signer.sign();
```

This is a **counterexample**: `EdDSAParameterSpec(true)` makes the engine compute **`PH(digest)`**, which for Ed25519ph is **`SHA-512(SHA-512(M))`** (over the 64-byte digest bytes), and then apply `Ed25519ph` domain separation. The result is **Ed25519ph(digest)**, not Ed25519ph of the original M.

A method taking a `byte[]` cannot tell whether you already hashed the data. Preserving the exact meaning of **M** is the responsibility of protocol design and the developer.

## 10. Interacting with Other Libraries/Providers

### 10.1. Standard Names and Provider Support

Java SE standardizes the names `"EdDSA"`, `"Ed25519"`, and `"Ed448"` for `Signature`, `KeyPairGenerator`, and `KeyFactory`. However, whether each provider supports every mode and parameter spec still depends on the implementation.

Errors to know:

| API / error | Common cause | Resolution |
| --- | --- | --- |
| `Signature.getInstance("Ed25519")` → `NoSuchAlgorithmException` | No provider supplies the service | Check JDK/provider/security policy; do not silently switch to another algorithm |
| `signer.setParameter(new EdDSAParameterSpec(true))` → `InvalidAlgorithmParameterException` | Provider does not support prehash mode or parameters are invalid | Use a provider supporting standard mode or report clear config error; **do not fall back to pure** |
| `signer.initSign(key)` → `InvalidKeyException` | Wrong curve key, incompatible key format, or provider disallows usage | Verify Ed25519/Ed448 curve and key provenance/format |
| `verifier.initVerify(key)` → `InvalidKeyException` | Wrong public key type or incompatible | Choose public key matching the curve and provider |
| `signer.update(...)` / `signer.sign()` → `SignatureException` | Invalid engine state/mode or data, engine error | Check init → update → sign ordering and provider configuration |
| `verifier.verify(sig) == false` | Wrong message, mode, context, or public key | Check exact M/context/curve/key; do not guess/fix signature |
| `verify(sig)` throws `SignatureException` | Corrupted signature encoding/length or provider cannot process it | Distinguish malformed signature from valid-format mismatched signature |
| Context longer than 255 bytes | RFC/Javadoc limit | Check byte count before constructing `EdDSAParameterSpec` |
| `MessageDigest("SHAKE256")` unavailable | Provider lacks that digest name | Do not substitute SHA-512 for Ed448ph; use `Signature` with `EdDSAParameterSpec(true)` |

A signature must be treated as **invalid** if it fails verification under the **exact** chosen contract. In production, do not automatically re-run verification in pure mode when prehash fails, because that relaxes acceptance criteria outside the specification.

### 10.2. Pure, ctx, and ph Variants Across Libraries

A library may expose:

- `sign(message)`: takes M and performs signing itself.
- `signPrehashed(digest)`: expects input already as `PH(M)`, meaning the **caller** must compute the mode-specific digest.
- `signWithContext(message, context)`: takes M and context, though not necessarily prehash.
- `signPrehashMode(message)`: takes M, computes PH(M) internally, and applies domain separation.

You cannot tell from method names alone. You must compare **input assumptions**, **mode flags**, **domain separation**, **curve**, and **RFC 8032 test vector** results. If one system signs in Java and another verifies in a native library, test signatures produced by both sides and ensure identical byte serialization.

### 10.3. Digital Signatures Do Not Self-Authenticate Public Key Identity

`Signature.verify(...) == true` verifies **the signature is valid for the public key you supplied**. It does not by itself prove the public key belongs to the right organization or service. Public key distribution requires a trust mechanism (certificate validation, pinning, authenticated registry, etc.).

Prehash/domain separation modes **do not replace** keeping private keys secret, controlling who may call Sign, or verifying key IDs. Do not log private keys, hardcode them in source, or use an Ed25519 key as an X25519 key.

## 11. Tests Required for an EdDSA Protocol

To ensure modes are implemented accurately, besides successful sign/verify cases you also need **negative tests**:

| Case | Signing config | Verifying config | Expectation |
| --- | --- | --- | --- |
| Valid pure Ed25519 | Pure, M, C absent | Pure, M, C absent | `true` |
| Valid Ed25519ph | Prehash, M | Prehash, M | `true` |
| Mode mismatch | Prehash, M | Pure, M | `false` |
| Mode mismatch, external digest | Pure, `SHA-512(M)` | Prehash, M | `false` |
| Changed message | Prehash, M | Prehash, different M | `false` |
| Matching context | Ed25519ctx, C1 | Ed25519ctx, C1 | `true` |
| Different context | Ed25519ctx, C1 | Ed25519ctx, C2 | `false` |
| Valid Ed448ph | Prehash, Ed448, M | Prehash, Ed448, M | `true` |
| Ed448ph vs. pure Ed448 | Prehash, Ed448, M | Pure, Ed448, M | `false` |
| Wrong public key | Ph, key A | Ph, key B | `false` |
| Different M encoding | Sign UTF-8 of M | Verify UTF-16/different canonicalization | `false` |
| Provider lacks mode support | Requests prehash | Provider rejects `setParameter` | Throws clear error, does not switch mode |

The table describes expected behavior for valid-format signatures and keys in the protocol model. If signature bytes are malformed, a JCA provider may throw `SignatureException` instead of returning `false`. Treat both as "not authenticated," log diagnostics safely, and never let untrusted data cause the application to accept the result.

In cross-language tests, use **non-production test key fixtures**, official **RFC 8032 test vectors**, and explicitly specified context/PH. Relying on `signature.length` is insufficient to distinguish modes.

## 12. Common Mistakes and Fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| "Pure Ed25519 uses no hash" | Ed25519 uses hashing **internally**, just no separate `PH(M)` prehash | Distinguish PH(M) from hashes used to derive nonces/challenges |
| Manual `SHA-512(M)` + Ed25519 called Ed25519ph | Missing `dom2(phflag=1, C)` from RFC 8032 | Use `EdDSAParameterSpec(true)` and pass original M |
| Manual `SHA-512(M)` + Ed25519ph | **Prehashes the message digest a second time** | Remove the MessageDigest step; pass original M to `update` |
| Using SHA-512 as `PH` for Ed448ph | RFC specifies `SHAKE256(M, 64)` | Use Ed448 engine + prehash flag, do not substitute digests |
| Thinking `"Ed25519ph"` is a standard `Signature.getInstance` name | Standard JCA names are `Ed25519`/`Ed448`/`EdDSA` | Use `EdDSAParameterSpec` to choose the mode |
| Enabling prehash thinking it is stronger | Prehash has trade-offs and RFC advises against defaulting to it | Use pure unless protocol/interoperability needs ph |
| Using `new EdDSAParameterSpec(false, emptyContext)` as pure Ed25519 | A **present** context may select Ed25519ctx, differing from absent context | For pure Ed25519 use the one-parameter `(false)` constructor |
| Using String length for context limit | Limit is **255 bytes** | Encode UTF-8 and check `byte[].length` |
| Not storing/exchanging mode and context in protocol | Verifier cannot reproduce the exact same conditions | Define curve/mode/context in a versioned contract |
| Automatically trying all modes on verify failure | Relaxes the contract and increases algorithm-confusion risk | Select mode from trusted policy and verify exactly that configuration |
| Assuming prehash always uses less memory | Providers may still buffer | Measure on the specific provider; streaming `update` does not imply bounded memory |
| Relying on `verify(true)` without verifying key identity | Verify confirms signature–public key relationship, not identity binding | Validate origin/key ID/certificate per trust model |
| Signing one JSON and verifying differently serialized JSON | Even with identical JSON semantics, bytes M differ | Use a unified canonical byte encoding |
| Logging private keys/production test signatures | Can leak secrets or sensitive data | Use test fixtures, avoid logging secrets and sensitive payloads |

## 13. Quick Rules to Remember

**If the contract says "Ed25519" or "Ed448" without prehash/context**, use the pure variant and pass **original M** to `Signature.update(...)`.

**If the contract says "Ed25519ph"**, use `Signature("Ed25519")` + `EdDSAParameterSpec(true)` and pass **original M** to `update`. **Do not** run SHA-512 first.

**If the contract says "Ed448ph"**, use `Signature("Ed448")` + `EdDSAParameterSpec(true)` and pass **original M** to `update`. Do not manually use SHA-512 because Ed448ph's prehash standard uses SHAKE256.

**If a protocol says "hash then sign" without stating mode, algorithm ID, and exact input bytes**, ask for clarification and check specifications/test vectors before implementing. That is critical cryptographic information, not a detail to guess.

**If using context**, exact context bytes, absent/present state, curve, mode, and serialized message must match on both sides.

## 14. Official, Currently Applicable Documentation

- **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)**, Sections 3–5, Ed25519/Ed25519ctx/Ed25519ph, Ed448/Ed448ph, `PH`, and domain separation: https://www.rfc-editor.org/rfc/rfc8032.html
- **Java SE 15 — `EdDSAParameterSpec`**: constructors, `isPrehash()`, `getContext()`, 255-byte limit, and mode mapping: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html
- **Modern Java SE — `EdDSAParameterSpec`**, actively maintained API: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html
- **Java SE 15 — `Signature`**, `setParameter(AlgorithmParameterSpec)`, `initSign/initVerify`, `update`, and `verify`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/Signature.html
- **Java Security Standard Algorithm Names** — `EdDSA`, `Ed25519`, `Ed448` names: https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html
- **OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (Java 15)**: https://openjdk.org/jeps/339
- **RFC 8032, Section 8** — security considerations regarding prehash variants, context, and mode selection: https://www.rfc-editor.org/rfc/rfc8032.html#section-8

**Conclusion:** prehash per RFC 8032 is **selecting an algorithm variant**, not an interchangeable "application-side manual pre-hashing" operation. In Java 15+, use **`EdDSAParameterSpec` to specify mode/context**, feed the **original message bytes** into the engine, and test signatures with **both matching and mismatched modes/contexts** to ensure interoperability and security.
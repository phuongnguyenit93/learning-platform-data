# EdDSA: Coordinating Matching Parameters on Both Sides in Java 15+

## 1. Objective: Matching Signatures Alone Are Not Enough—Configuration Must Match

A digital signature system can sign with **Ed25519** on machine A yet fail verification on machine B even though:
- Both A and B call Java's `Signature` API.
- The public key held by B genuinely corresponds to the private key used by A to sign.
- The signature is not truncated and was transmitted intact.

The common reason is that **the two sides do not sign and verify with the same parameter combination**: one side uses pure Ed25519 while the other uses **Ed25519ctx**; one side enables **prehash** mode while the other does not; or both use the same textual context label whose bytes differ due to encoding. EdDSA does not automatically transmit all those parameters inside `byte[] signature`. The protocol must specify and convey the configuration reliably.

In Java, **`java.security.spec.EdDSAParameterSpec`** was added in **Java 15** (JEP 339) and continues to be documented in the current Java Javadoc. It specifies:
- **`prehash`:** selects the standard prehashed mode prior to the EdDSA signing step.
- **`context`:** a **byte** sequence for domain separation when permitted by the algorithm variant; it may be *absent* or *present*.

The signing side and verifying side must coordinate simultaneously on **(a) algorithm/curve, (b) corresponding private/public keys, (c) prehash mode, (d) context bytes and context presence/absence, and (e) exact message bytes**.

After this lesson, you will know how to configure parameters using `Signature.setParameter(EdDSAParameterSpec)`, distinguish RFC 8032 variants, test valid and invalid configurations, and design a secure protocol without blind fallbacks.

## 2. Four Security Conditions and One Data Condition

| Element to align | Signing side | Verifying side | If mismatched |
| --- | --- | --- | --- |
| Algorithm & curve | `Ed25519` or `Ed448` | Matching algorithm, public key on same curve | May throw `InvalidKeyException` or invalid signature |
| Key identity | Private signing key A | Authenticated **matching** public verification key A | Wrong public key → `verify` rejects |
| Prehash mode | `EdDSAParameterSpec(true/false)` | Same boolean value | Wrong mode → signature mismatch |
| Context | Exact byte array, **including presence/absence** | Same bytes and same mode | Wrong context → signature mismatch |
| Message | `byte[]` passed to `Signature.update` | **Exact same bytes** | Different data → verification fails |

**Key takeaway:** View an EdDSA signature as the output of a function depending on **key + algorithm + mode + context + message bytes**, rather than merely the human-readable text of the message.

EdDSA provides digital signatures, **not message encryption**. A signature verifying successfully with a public key does not establish identity unless that key is bound to the sender through a trusted source. Context helps separate signature usage scopes, yet **does not replace** public key authentication, replay protection, or confidentiality protection.

## 3. EdDSA Modes and `EdDSAParameterSpec`

Java SE 15 introduced `EdDSAParameterSpec` with two constructors:

```java
import java.security.spec.EdDSAParameterSpec;

// Context absent (Optional.empty):
EdDSAParameterSpec noContext = new EdDSAParameterSpec(false);

// Context present (copied into spec):
byte[] label = "example/order/v1"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);
EdDSAParameterSpec withContext = new EdDSAParameterSpec(false, label);

// Prehash mode with the same context:
EdDSAParameterSpec prehashed = new EdDSAParameterSpec(true, label);
```

These snippets are illustrative code inside a method or initializer; a complete Java program is in section 8.

Per the `EdDSAParameterSpec` Javadoc and RFC 8032:

| Curve | `prehash` | Context | Mode / meaning |
| --- | --- | --- | --- |
| Ed25519 | `false` | **Absent** | **Ed25519** (pure) |
| Ed25519 | `false` | **Present** (including empty array per API) | **Ed25519ctx** |
| Ed25519 | `true` | Present or absent, per mode contract | **Ed25519ph** |
| Ed448 | `false` | Present or absent, default context per standard | **Ed448** |
| Ed448 | `true` | Present or absent, context per standard | **Ed448ph** |

The name `Signature.getInstance("Ed25519")` selects the **curve/algorithm family**, while `EdDSAParameterSpec` selects the pure/context/prehash variant applied to that curve. Never assume `Signature.getInstance("Ed25519")` can infer the mode from the signature itself.

### 3.1. Absent Context Differs from Empty Context

The Javadoc clearly states:
- `new EdDSAParameterSpec(false)` → **no context**, `getContext()` is `Optional.empty()`.
- `new EdDSAParameterSpec(false, new byte[0])` → **context present** with length 0, `getContext().isPresent() == true`.

The two states **can represent two different modes**. For **Ed25519**, they actually produce the difference between pure Ed25519 and Ed25519ctx with an empty context. The test suite in section 8 confirms a pure signature does **not** verify when switched to a mode with an empty context array.

Therefore, do not encode configuration as just a single text string and freely interchange `null` and `""`. You can define an enum/protocol field distinguishing **ABSENT** and **PRESENT**. In real applications, RFC 8032 recommends Ed25519ctx context **should not be empty**; empty-context mode is mentioned for boundary testing, not as a recommended default.

### 3.2. Context Has a Maximum Length of 255 **Bytes**, Not 255 Characters

The constructor `new EdDSAParameterSpec(prehash, contextBytes)` accepts a non-null byte array, yet **throws `InvalidParameterException` if the array exceeds 255 bytes**. Passing `null` to the two-parameter constructor throws `NullPointerException`.

Example:

```java
byte[] tooLong = new byte[256];
// new EdDSAParameterSpec(false, tooLong);
// The line above intentionally causes InvalidParameterException.
```

When context is written with Vietnamese diacritics, `"đơn-hàng/v1"` can have more **UTF-8 bytes** than visible characters. Check `label.getBytes(StandardCharsets.UTF_8).length`, not just `label.length()`. You must also specify the byte conversion rules (UTF-8, normalization, casing, whitespace...) for both sides.

### 3.3. Context Is Copied, Not a Live Reference

An `EdDSAParameterSpec` object copies the context upon construction, and `getContext()` returns a copied byte array inside an `Optional`. Thus, mutating the input array after building the spec **does not change the context bound in the spec**, and mutating the array returned from the getter **does not change the internal context**.

This is an important behavior to avoid bugs from shared mutable byte arrays. The test suite in section 8 covers tests for both copy directions.

## 4. Prehash Is an EdDSA Mode, Not "Manually Hashing First for Convenience"

**Prehash** mode is separately defined by RFC 8032:
- **Ed25519ph:** uses SHA-512 prehash per the Ed25519ph procedure with appropriate domain separation.
- **Ed448ph:** uses SHAKE256 prehash per the Ed448ph procedure.
- **Pure Ed25519** and **pure Ed448** process messages in non-prehash mode.

When using Java JCA:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(true, contextBytes));
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signature = signer.sign();
```

This snippet assumes `contextBytes`, `privateKey`, `messageBytes`, and JCA imports are present.

**Do not do this as a substitute for Ed25519ph:**

```java
// Wrong for the goal if you need the standard Ed25519ph variant.
byte[] digest = java.security.MessageDigest
        .getInstance("SHA-512").digest(messageBytes);
Signature s = Signature.getInstance("Ed25519");
s.initSign(privateKey);
s.update(digest);
byte[] nonEquivalentSignature = s.sign();
```

The counterexample above signs a **pure Ed25519 signature of the digest**; it is **not equivalent** to an RFC 8032 Ed25519ph signature, which also includes dedicated domain separation and mode-specific message processing rules. With JCA, pass the **original message** into `update` and set `new EdDSAParameterSpec(true, ...)` so the provider executes the proper prehash.

Also do not use made-up algorithm names like `SHA512withEd25519` or `Ed25519ph` in `Signature.getInstance(...)` without an explicit provider contract. The standard approach illustrated here is **`Signature.getInstance("Ed25519")` + `EdDSAParameterSpec`**.

## 5. Context Separates Purpose, but Does Not Replace Metadata

Context is **bytes defining the usage domain** (*domain separation*). A label like `"example/order/v1"` can prevent a signature made in the "approve order v1" feature from verifying in another EdDSA mode/context feature, even if both features share the same private key and message bytes.

However, understand its limits:

- Context is **not secret** and is not a password/nonce.
- Context **does not authenticate identity** or grant authorization; the key in use must still be trusted.
- Context **does not prevent replay automatically**: the same previously signed message and context can still be replayed if the application does not add a nonce, bounded timestamp, sequence number, or proper workflow state.
- **Context must be designed clearly and consistently:** role/application ID, protocol version, purpose, and contract encoding should be documented in the specification rather than relying on an ambiguous descriptive string.
- Never take a Unicode context where one side uses NFC and the other NFD and assume the bytes match. If normalization is needed, apply the agreed canonical form **before UTF-8 encoding**.
- Never vary context arbitrarily based on an unauthenticated request. An attacker must not be able to choose a mode or context that forces the application to bypass required policy.

### Example of Defining Protocol Metadata

A protocol can define an explicit structure accompanying a signature:

```text
signature_algorithm = Ed25519
signature_mode      = Ed25519ctx
prehash             = false
context_encoding    = UTF-8
context             = example/order/v1
message_format      = canonical JSON bytes, UTF-8
key_id              = tenantA-key-2026-01
signature_encoding  = base64url
```

These fields are solely an **illustration of a contract**, not an international standard JSON schema. `key_id` must resolve to a trusted public key; `signature_mode` and `context` must be permitted by policy, not dynamic options blindly trusted from input.

The protocol must also decide whether metadata such as key ID, sequence number, timestamp, and algorithm ID are **included in the signed message bytes themselves**. EdDSA context **does not automatically sign all HTTP headers, JSON fields, or metadata you assume**. Package/canonicalize and sign the exact data that needs protection.

## 6. Symmetric Signing and Verification Pipeline

The pipeline can be illustrated as:

```text
AGREED / TRUSTED CONFIGURATION
   algorithm = Ed25519
   prehash = false
   context = UTF8("example/order/v1")
   message serialization = UTF-8 canonical bytes
                         |
            +------------+------------+
            |                         |
       SIGNING SIDE             VERIFYING SIDE
  Ed25519 private key         Ed25519 public key
  Signature.getInstance       Signature.getInstance
  setParameter(spec)          setParameter(spec)
  initSign(privateKey)        initVerify(publicKey)
  update(messageBytes)        update(sameMessageBytes)
  sign() -> signature         verify(signature) -> true/false
            |                         ^
            +------ signature -------+
```

The API sequence should be explicit:

1. Obtain the right algorithm, e.g., `Signature.getInstance("Ed25519")`.
2. Configure `EdDSAParameterSpec` on **both** `Signature` instances via `setParameter(AlgorithmParameterSpec)`. Set it **before** `initSign`/`initVerify` and `update` in the example to avoid state ambiguity.
3. The signing side uses the matching **Ed25519 private key**; the verifying side uses a **public key** bound to a trusted identity.
4. Pass the exact bytes from the same canonical serialization into `update`.
5. Only treat `verify(signature) == true` as success. A `false` result or an exception from invalid data must result in rejection, never falling back across other modes until one "passes."

**`Signature` is a stateful object**. Create a separate `Signature` instance per operation/thread or manage lifecycle and synchronization explicitly; never share an instance and interleave `update` calls from multiple threads.

### Short Sign/Verify Code Snippet

```java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.EdDSAParameterSpec;

byte[] context = "example/order/v1"
        .getBytes(StandardCharsets.UTF_8);
byte[] message = "Hop dong: 42"
        .getBytes(StandardCharsets.UTF_8);

// Signing side, private key protected:
Signature a = Signature.getInstance("Ed25519");
a.setParameter(new EdDSAParameterSpec(false, context));
a.initSign(privateKey);
a.update(message);
byte[] signature = a.sign();

// Verifying side, public key authenticated:
Signature b = Signature.getInstance("Ed25519");
b.setParameter(new EdDSAParameterSpec(false, context));
b.initVerify(publicKey);
b.update(message);
boolean valid = b.verify(signature);
```

This snippet is **not a standalone program**: `privateKey` and `publicKey` are an existing key pair, and exceptions are handled by an enclosing method. Section 8 provides a complete, immediately runnable program.

## 7. Negative Test Matrix to Prove Parameters Are Truly Enforced

Once `"Hop dong: 42"` is signed with Ed25519ctx, `prehash=false`, and context `"example/order/v1"`, the following changes must cause verification to fail:

| What does the verifier change? | Expectation | Why |
| --- | --- | --- |
| Nothing changed | **True** | Curve, public key, mode, context, message match |
| Context changed from `v1` to `v2` | **False** | Different context bytes |
| Context omitted completely | **False** | Ed25519ctx differs from pure Ed25519 |
| Enable `prehash=true` | **False** | Ed25519ph is not equivalent to Ed25519ctx |
| Message changed from `42` to `43` | **False** | Signed bytes changed |
| Ed25519 public key from another pair | **False** | No longer the signer's matching public key |
| Switched to Ed448 public key while keeping `Signature("Ed25519")` | **Key rejected** | Wrong curve / key type |
| Truncated/corrupted signature | **False or `SignatureException`** | Signature damaged / mismatched |

In addition, **positive tests** are needed:
- Pure Ed25519 signs and verifies using pure mode.
- Ed25519ph signs and verifies using `prehash=true`.
- Ed448 signs and verifies with matching context.
- Context input copy and getter copy prevent bugs from mutated arrays.
- Context >255 bytes is rejected per API.

Testing Ed25519 **pure vs. present empty context** is especially necessary because many people mistake "empty byte array" and "no context" for the same thing. They are two distinct API states and can produce different modes.

## 8. Standalone Java 15 Program: Verifying All Parameter Coordination

The program uses standard JCA, generates keys at runtime, and **does not print private keys or seeds**. It has no external library dependencies. It intentionally prints boolean outcomes instead of random signature bytes so stdout remains deterministic.

Save with exact filename **`EdDsaParametersDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;
import java.security.interfaces.EdECPublicKey;

public final class EdDsaParametersDemo {
    static final byte[] MESSAGE =
            "Hop dong: 42".getBytes(StandardCharsets.UTF_8);
    static final byte[] CTX =
            "example/order/v1".getBytes(StandardCharsets.UTF_8);
    static final byte[] OTHER =
            "example/order/v2".getBytes(StandardCharsets.UTF_8);

    private static byte[] sign(
            String alg, KeyPair key, EdDSAParameterSpec params, byte[] msg)
            throws Exception {
        Signature s = Signature.getInstance(alg);
        if (params != null) {
            s.setParameter(params);
        }
        s.initSign(key.getPrivate());
        s.update(msg);
        return s.sign();
    }

    private static boolean verify(
            String alg, PublicKey pub, EdDSAParameterSpec params,
            byte[] msg, byte[] sig) throws Exception {
        Signature v = Signature.getInstance(alg);
        if (params != null) {
            v.setParameter(params);
        }
        v.initVerify(pub);
        v.update(msg);
        try {
            return v.verify(sig);
        } catch (SignatureException malformed) {
            // Malformed signature must never be considered verified.
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPair ed25519 = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        KeyPair other = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        KeyPair ed448 = KeyPairGenerator.getInstance("Ed448")
                .generateKeyPair();

        EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
        EdDSAParameterSpec withCtx =
                new EdDSAParameterSpec(false, CTX);
        EdDSAParameterSpec withOtherCtx =
                new EdDSAParameterSpec(false, OTHER);
        EdDSAParameterSpec ph =
                new EdDSAParameterSpec(true, CTX);
        EdDSAParameterSpec emptyCtx =
                new EdDSAParameterSpec(false, new byte[0]);

        byte[] sig = sign("Ed25519", ed25519, withCtx, MESSAGE);

        System.out.println("curve: " +
                ((EdECPublicKey) ed25519.getPublic())
                        .getParams().getName());
        System.out.println("context signature verified: " +
                verify("Ed25519", ed25519.getPublic(),
                        withCtx, MESSAGE, sig));
        System.out.println("wrong context verified: " +
                verify("Ed25519", ed25519.getPublic(),
                        withOtherCtx, MESSAGE, sig));
        System.out.println("context omitted verified: " +
                verify("Ed25519", ed25519.getPublic(),
                        pure, MESSAGE, sig));
        System.out.println("wrong prehash verified: " +
                verify("Ed25519", ed25519.getPublic(),
                        ph, MESSAGE, sig));
        System.out.println("wrong bytes verified: " +
                verify("Ed25519", ed25519.getPublic(), withCtx,
                        "Hop dong: 43".getBytes(StandardCharsets.UTF_8), sig));
        System.out.println("wrong public key verified: " +
                verify("Ed25519", other.getPublic(),
                        withCtx, MESSAGE, sig));

        byte[] pureSig = sign("Ed25519", ed25519, pure, MESSAGE);
        System.out.println("pure verified as pure: " +
                verify("Ed25519", ed25519.getPublic(),
                        pure, MESSAGE, pureSig));
        System.out.println("pure verified with empty ctx: " +
                verify("Ed25519", ed25519.getPublic(),
                        emptyCtx, MESSAGE, pureSig));

        byte[] phSig = sign("Ed25519", ed25519, ph, MESSAGE);
        System.out.println("prehash verified with prehash: " +
                verify("Ed25519", ed25519.getPublic(),
                        ph, MESSAGE, phSig));
        System.out.println("prehash verified as normal ctx: " +
                verify("Ed25519", ed25519.getPublic(),
                        withCtx, MESSAGE, phSig));

        EdDSAParameterSpec ed448Ctx =
                new EdDSAParameterSpec(false, CTX);
        byte[] ed448Sig =
                sign("Ed448", ed448, ed448Ctx, MESSAGE);
        System.out.println("Ed448 context verified: " +
                verify("Ed448", ed448.getPublic(),
                        ed448Ctx, MESSAGE, ed448Sig));
        System.out.println("Ed448 wrong context verified: " +
                verify("Ed448", ed448.getPublic(),
                        withOtherCtx, MESSAGE, ed448Sig));
        System.out.println("Ed448 wrong prehash verified: " +
                verify("Ed448", ed448.getPublic(),
                        new EdDSAParameterSpec(true, CTX),
                        MESSAGE, ed448Sig));

        try {
            Signature.getInstance("Ed25519")
                    .initVerify(ed448.getPublic());
            System.out.println("wrong curve rejected: false");
        } catch (InvalidKeyException expected) {
            System.out.println("wrong curve rejected: true");
        }

        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("long context rejected: false");
        } catch (InvalidParameterException expected) {
            System.out.println("long context rejected: true");
        }

        byte[] mutableCtx = CTX.clone();
        EdDSAParameterSpec copy =
                new EdDSAParameterSpec(false, mutableCtx);
        mutableCtx[0] ^= 1;
        System.out.println("context input copied: " +
                Arrays.equals(copy.getContext().orElseThrow(), CTX));

        byte[] returned = copy.getContext().orElseThrow();
        returned[0] ^= 1;
        System.out.println("context getter copied: " +
                Arrays.equals(copy.getContext().orElseThrow(), CTX));

        System.out.println("context absent: " +
                !pure.getContext().isPresent());
        System.out.println("empty context present: " +
                emptyCtx.getContext().isPresent());
    }
}
```

Compile and run on a JDK supporting the Java 15 target:

```bash
javac --release 15 EdDsaParametersDemo.java
java EdDsaParametersDemo
```

**Exact stdout** (verified via `javac --release 15` and run on modern JDK with SunEC):

```text
curve: Ed25519
context signature verified: true
wrong context verified: false
context omitted verified: false
wrong prehash verified: false
wrong bytes verified: false
wrong public key verified: false
pure verified as pure: true
pure verified with empty ctx: false
prehash verified with prehash: true
prehash verified as normal ctx: false
Ed448 context verified: true
Ed448 wrong context verified: false
Ed448 wrong prehash verified: false
wrong curve rejected: true
long context rejected: true
context input copied: true
context getter copied: true
context absent: true
empty context present: true
```

The program produces **20 stdout lines**, using Ed25519 and Ed448 with the official Java 15 parameters. Results were obtained by compiling with `--release 15` and actually running; signature lengths, random bytes, or key prefixes are not guessed.

**Provider dependency:** Different operating systems, Java runtimes, or HSMs with varying JCA policies might lack Ed448 or not support a specific EdDSA variant, even though the Javadoc describes the API. In that case you may encounter `NoSuchAlgorithmException`, `InvalidAlgorithmParameterException`, or `InvalidKeyException`. Never switch from Ed25519ph to pure Ed25519 or drop context just to "get it working." You must use a provider supporting the right mode or surface a configuration error.

### 8.1. Why Does `withCtx` Produce a Different Signature from Pure?

`withCtx = new EdDSAParameterSpec(false, CTX)` runs Ed25519 in **Ed25519ctx** variant. The verifying side with `pure = new EdDSAParameterSpec(false)` uses standard Ed25519 mode. The two domain separation calculations differ, so the first side's signature is invalid for the second side despite using the exact same public key and MESSAGE.

Similarly, `emptyCtx = new EdDSAParameterSpec(false, new byte[0])` still carries the **context present** state. That distinguishes it from `pure`, even though the context byte sequence is 0 bytes long.

### 8.2. Why Is `ph` Not Equivalent to `withCtx`?

`new EdDSAParameterSpec(true, CTX)` selects Ed25519ph; `new EdDSAParameterSpec(false, CTX)` selects Ed25519ctx. Keeping the same curve, key, context, and message while toggling the prehash flag switches to a different signing variant. The outputs "wrong prehash verified: false" and "prehash verified as normal ctx: false" demonstrate that boundary.

**Do not call `MessageDigest.digest(...)` externally and sign with Ed25519ctx** as a substitute for setting the prehash flag. Let the provider execute the RFC 8032 mode.

### 8.3. Why Must Ed448 Also Use the Same Context?

For Ed448, `EdDSAParameterSpec(false, CTX)` defines the context bytes used in the signature. Keeping the Ed448 public key and message while changing context from `v1` to `v2` fails verification. Switching `prehash` to `true` also fails because Ed448ph differs from Ed448.

Thus the principle of **parameter coordination** applies to both Ed25519 and Ed448, without assuming all default context details of both curves are identical. Follow the corresponding Javadoc and RFC.

### 8.4. Context Copy Checks to Prevent Bugs in Multi-Component Code

Both the constructor and getter of `EdDSAParameterSpec` handle context via **copies**. The demo confirms:
- Mutating `mutableCtx[0]` after creating the spec does not alter the internal context.
- Mutating bytes returned from `copy.getContext().orElseThrow()` does not alter subsequent getter calls.
- `getContext().isPresent()` still distinguishes an absent-context spec from an empty-array spec.

If an application builds context from shared configuration, take an immutable snapshot at the start of each operation and record the policy version; never let other threads alter the meaning of context in external config concurrently with signing.

## 9. Message Encoding: Agree on Bytes, Not Just String

EdDSA signs **bytes**, not "human-readable content" in an abstract sense. Both sides can use the right Ed25519ctx, right context, and right public key yet still fail verification if they construct different bytes:

```java
String text = "Hợp đồng số 42";
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
byte[] utf16le = text.getBytes(StandardCharsets.UTF_16LE);
// These two byte arrays are NOT identical.
```

This is illustrative code inside a method with `java.nio.charset.StandardCharsets` imported.

Typical sources of divergence:
- UTF-8 vs. UTF-16LE, with or without BOM.
- Signing `"\n"` while verifying `"\r\n"`; trailing spaces/tabs.
- Unicode normalization NFC vs. NFD; e.g., accented characters can be encoded as different Unicode code sequences that render identically.
- JSON field order, whitespace, escaping, newlines, or number formatting; objects with identical business semantics serialize to different bytes.
- Casing normalization, `trim()`/`strip()`, or URL decoding applied on only one side.
- Signing a partial payload while verifying the full payload or vice versa.

**Right approach:** Define canonical serialization; sign and verify **the exact same byte array of the message standardized by the protocol**. If the protocol has no canonicalization, sign the raw uploaded bytes and verify the exact raw bytes transmitted or stored.

Never use `new String(bytes)` or `text.getBytes()` without specifying a charset for data needing cross-environment accuracy. Never "try multiple charsets until verify returns true," as doing so erodes format and policy boundaries.

## 10. Ensuring Interoperability Between Two Systems

If the signing side runs Java and the verifying side runs a library in another language, a signature package must be understood by both sides under a clear **contract**.

Example of an envelope carrying metadata (not a built-in standard):

```json
{
  "version": 1,
  "algorithm": "Ed25519",
  "variant": "Ed25519ctx",
  "prehash": false,
  "context_encoding": "UTF-8",
  "context": "example/order/v1",
  "message_format": "canonical-protocol-bytes-v1",
  "key_id": "signing-key-2026-01",
  "signature_encoding": "base64url"
}
```

In practice, there must also be a field carrying the signature and a reference to the signed bytes. When an envelope brings these fields from an untrusted source, **do not blindly apply arbitrary field values**. Instead:
1. **Validate version, algorithm, and variant against a policy allowlist.**
2. Resolve `key_id` to a **trusted public key**.
3. Apply the same `prehash` and context bytes per contract; check context length.
4. Reconstruct the exact message bytes according to the specified message format.
5. Decode the signature per the defined format and call `verify`.
6. Proceed with business logic only when the signature is valid **and** authorization, time validity, and replay-protection rules are satisfied.

If a protocol upgrades from version 1 to version 2, separate context labels and key scopes/roles to avoid accepting a signature from one feature in another. Never build a fallback "try pure, try ctx, try ph, try all keys" if the protocol specifies a single mode; that can turn a misconfiguration into unintended signature acceptance.

### What Information Lives Inside the Signature?

An RFC 8032 raw Ed25519 signature is **64 bytes** long; Ed448 is **114 bytes** long. A raw signature does not self-bundle:
- The signer's name or public key owner.
- A trusted Key ID.
- Which algorithm/variant/context the verifier should select.
- The message's encoding.
- Timestamps, nonces, sequence numbers, or business permissions.

Deployment policy must supply that information over an authenticated channel or trusted configuration. If you want metadata protected by the signature, format and **include the protected metadata inside the signed message**, or use a signing envelope/protocol designed to bind metadata.

## 11. Common Errors, Error Types, and Handling

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `verify=false` despite right key pair | Context/prehash/message bytes differ | Log **non-sensitive** metadata on mode/context encoding, verify exact bytes per contract |
| `verify=false` when one side omits context | Pure vs. ctx mode differ | Explicitly configure ABSENT or PRESENT; never equate `null` = `byte[0]` |
| `verify=false` after changing `prehash` | Ed25519ph/Ed448ph differ from pure/ctx | Use the same `EdDSAParameterSpec` per protocol |
| `InvalidKeyException` at `initVerify` | Public key has wrong curve/type, e.g., Ed448 on Ed25519 verifier | Use the right EdEC public key and check `getParams().getName()` |
| `InvalidAlgorithmParameterException` at `setParameter` | Provider does not support spec/mode or spec is unsuitable | Check provider, policy, API, and config; **do not silently drop mode** |
| `InvalidParameterException` in constructor | Context exceeds 255 bytes | Check byte length after UTF-8 encoding |
| `NullPointerException` in context constructor | Passed null for byte-array parameter | Use one-parameter constructor when absent context is desired |
| `SignatureException` at `verify` | Malformed signature or provider cannot process input | Reject; never treat an exception as successful verification |
| `NoSuchAlgorithmException` | JCA provider does not supply the algorithm name | Configure an appropriate JDK/provider; do not silently downgrade |
| Identical text yet verify fails | Charset, JSON serialization, newline, or normalization differs | Compare **canonical byte representations** on both sides |
| One side uses another library supporting only pure Ed25519 | Other side picked Ed25519ctx/Ed25519ph | Agree on a mode supported by both sides **before deployment**; never switch mode on verify failure |

**Distinguishing syntax/key-type errors from signature mismatches:** a wrong key type may be rejected immediately at `initVerify`; a key with the right algorithm from the wrong pair usually yields `false`. Truncated/corrupted signature bytes may yield `false` or `SignatureException` depending on the provider. The system's goal is to **fail closed**, not force every error into the same exception class.

Do not log private keys, seeds, sensitive messages, or raw signatures of sensitive data merely for debugging. Safe logs can include algorithm/variant, validated key-id, protocol version, and generic error codes in compliance with data protection policies.

## 12. Multi-Party Interoperability Testing Checklist

### 12.1. Cases Required in CI

- **Ed25519 happy path:** pure mode, right key + bytes → true.
- **Ed25519ctx happy path:** right (non-empty) context, right key + bytes → true.
- **Ed25519ph happy path:** `prehash=true` on both sign and verify → true.
- **Ed448 happy path:** matching context and prehash → true; also test Ed448ph if policy supports that mode.
- **Wrong context:** flip 1 byte or change version label → verify fails.
- **Wrong mode:** sign ctx → verify pure; sign ph → verify ctx → fails.
- **ABSENT vs. empty:** pure Ed25519 signature must not be accepted when verifier selects Ed25519ctx(empty).
- **Wrong message bytes:** change 1 character, whitespace, charset, JSON canonicalization → fails.
- **Wrong EdEC key:** different Ed25519 keypair, Ed448 key in Ed25519 verifier → fails/exception.
- **Truncated signature:** must be rejected; accept `verify=false` or `SignatureException` per provider contract.
- **Context >255 bytes:** rejected when creating spec.
- **Context mutation:** constructor/getter use copies per Javadoc.
- **Cross-runtime interoperability:** generate signatures in Java, verify in another environment and vice versa using **official RFC 8032 test vectors** with complete key, message, mode, and context.

A test suite that only checks `Signature.getInstance("Ed25519")` runs is **insufficient**; it will not catch mode or canonicalization mismatches. Negative tests for context/prehash are a mandatory part of parameter coordination.

### 12.2. Test Vectors and Testing on Other Systems

Signature values in section 8's program change with random key pairs on every run, yet **verification pass/fail outcomes are deterministic**. When writing tests across multiple languages or libraries, use **test vectors with known key, mode, context, and message** from RFC 8032. This is especially crucial when:
- One SDK calls a mode "Ed25519ph" while another SDK only provides manual prehashing.
- One SDK uses a null context while another uses an empty byte array.
- One side uses raw public keys while the other uses X.509 SPKI envelopes.
- One side signs canonicalized bytes while the other only signs displayed text.

You must distinguish **public key encoding** (raw EdEC point, SPKI, PKCS#8 private key), **wire signature encoding** (raw, Base64/Base64URL), and **signed payload bytes** (canonical UTF-8 or binary). Bugs at each layer have their own checks; matching parameters only work once all layers agree.

## 13. Deployment Security and Known Limitations

1. **Select curve/variant from trusted policy.** Never use a user-supplied `algorithm` field to make the application unboundedly try every mode until verify returns true.
2. **Never turn an Ed25519 signing key into an X25519 key-agreement key by renaming the algorithm.** EdDSA signing differs from XDH key agreement.
3. **Never treat context as a secret.** It provides domain separation in supporting modes, yet does not replace authorization and key management.
4. **Enforce context length in bytes**, up to 255; for Unicode, agree on encoding and normalization rules.
5. **Do not prehash manually if the goal is Ed25519ph/Ed448ph.** Use `EdDSAParameterSpec(true, ...)` so the provider executes RFC 8032 properly.
6. **Do not reuse `Signature` state across threads or business operations** without explicit lifecycle management; instantiate fresh objects as in the sample programs.
7. **Never trust `verify=true` with a public key self-declared by an attacker.** A trust anchor, registry, or pre-verified certificate is required.
8. **Bind business data needing protection** into the signed bytes: version, purpose, subject, scope/role, and nonce/timestamp when replay protection is required.
9. **Manage private keys:** keep private signing keys in a keystore/HSM where appropriate, restrict access, rotate/revoke keys, and avoid logging secrets.
10. **When communicating over a network, prefer standard protocols** like TLS 1.3 for transport. EdDSA signatures do not encrypt data, and context does not provide channel security.
11. **Verify provider compatibility:** test Ed25519ctx, Ed25519ph, Ed448, and Ed448ph directly on the target runtime; do not infer from support for the name Ed25519 that every mode is configured.
12. **Include test vectors in CI and contracts at API boundaries.** If one team changes a version or context without updating consumers, verification must fail loudly; never "fix" it by relaxing policy.

## 14. Practice Exercises with Answers

**Question 1.** Machine A signs with Ed25519 using `new EdDSAParameterSpec(false, contextA)`. Machine B uses the right public key and message, but `new EdDSAParameterSpec(false)`. Will it verify?

**Answer:** **No**, in the case where A used Ed25519ctx and B used pure Ed25519. A *present* context changes the mode; both mode and context bytes must match.

**Question 2.** Are `new EdDSAParameterSpec(false)` and `new EdDSAParameterSpec(false, new byte[0])` completely identical?

**Answer:** **No.** The first object has an **absent** context, while the second has a **present but empty** context. Pure Ed25519 differs from Ed25519ctx(empty), as confirmed by the negative test in this lesson.

**Question 3.** With a 200-character Vietnamese context string, is it guaranteed to fit the 255-byte limit?

**Answer:** **Not guaranteed.** Unicode characters can use multiple UTF-8 bytes. Use `context.getBytes(StandardCharsets.UTF_8).length` and check the byte limit.

**Question 4.** Can you perform Ed25519ph by calling `SHA-512(message)` and then `Signature.getInstance("Ed25519")` in pure mode?

**Answer:** **Not equivalent to RFC 8032 Ed25519ph.** You must use `EdDSAParameterSpec(true, ...)` so the provider executes prehash and domain separation for the proper mode.

**Question 5.** An Ed448 signature is created with context `v1` and mode `prehash=false`. The verifier changes to `v2` or `prehash=true`. What happens?

**Answer:** **Verification fails** with the same message/key; mode or context changed.

**Question 6.** Why should a key ID not simply be taken from a self-declared request and `verify=true` treated as confirming the right signer?

**Answer:** An untrusted sender can supply their own public key along with a matching signature. You must resolve the key ID to a **trusted verification key** and check permissions/identity.

**Question 7.** Machine A and B both use Ed25519ctx with the same visible context string, but A uses UTF-8 and B uses UTF-16LE. What happens?

**Answer:** **The context bytes differ**, so verification fails. Specify both encoding and Unicode normalization for context, not merely the displayed string.

**Question 8.** If the verifier tries pure, ctx, ph, all contexts, and all public keys until it sees `true`, is that a valid compatibility strategy?

**Answer:** **No.** It bypasses policy, introduces ambiguity, and risks accepting a signature from an unintended purpose or key. Configure a specific set of allowed modes per protocol version and trusted key identities; reject on mismatch.

**Question 9.** Does `EdDSAParameterSpec(false, contextBytes)` keep a reference to the input array?

**Answer:** **No.** The constructor copies the array; `getContext()` also returns a copied array in `Optional`. Each sign/verify operation should have deterministic configuration and message bytes to avoid mutation elsewhere.

**Question 10.** A system uses the right context/prehash, but the signing side's JSON serialization orders fields differently from the verifying side. Is verification guaranteed to succeed?

**Answer:** **No.** EdDSA signs bytes, not "JSON objects with the same meaning." Use an agreed canonical serialization or transmit the exact signed bytes.

**Completion criteria:** you can write two compatible `Signature` calls on both sides, interpret `EdDSAParameterSpec` accurately, distinguish absent/empty context, test negative contexts and prehash, handle exceptions fail-closed, and design contracts with clear metadata and bytes.

## 15. Applicable Standard References

- [Java SE 15 Javadoc – EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): constructors, RFC 8032 modes, `isPrehash()`, `getContext()`, 255-byte limit, and copy semantics (**Since 15**).
- [Java SE 25 Javadoc – EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): confirms the API remains supported with current descriptions.
- [Java SE 15 Javadoc – Signature](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/Signature.html): `setParameter(AlgorithmParameterSpec)`, `initSign`, `initVerify`, `update`, `sign`, `verify`.
- [Java SE 25 Javadoc – Signature](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): maintained state and exception contracts.
- [Java SE 25 Javadoc – NamedParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html): curve names `ED25519` and `ED448` describing key parameters.
- [Java SE 25 Javadoc – EdECPublicKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPublicKey.html): reading `getParams()` to inspect curve when needed.
- [OpenJDK JEP 339 – EdDSA](https://openjdk.org/jeps/339): support for Ed25519/Ed448 and variants in Java 15.
- [RFC 8032 – Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): pure/context/prehash modes, domain separation rules, max 255-octet context, and official test vectors.
- [Oracle Java 15 Security Developer’s Guide](https://docs.oracle.com/en/java/javase/15/security/): provider configuration, SunEC, and support for EdDSA variants.

**Takeaway:** To verify EdDSA across two parties, you must align **algorithm/curve + trusted public key + prehash + context presence/bytes + message bytes**. Simply "both using Ed25519" is not enough; a signature does not carry all parameters inside itself. On mismatch, you must **reject**, never loop through modes or alter input until `true` is returned.
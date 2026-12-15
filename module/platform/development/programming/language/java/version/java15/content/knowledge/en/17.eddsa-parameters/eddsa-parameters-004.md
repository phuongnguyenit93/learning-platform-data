# Ed448, Ed448ph, and Context Rules in Java 15+

## 1. Goal: Three Values Must Match, Not Just One Algorithm Name

Within the **EdDSA (Edwards-curve Digital Signature Algorithm)** digital signature family, **Ed448** and **Ed448ph** are two modes defined in RFC 8032. Java 15 added EdDSA support to `Signature` alongside the `java.security.spec.EdDSAParameterSpec` class; they remain supported APIs in current Java.

When using Ed448, correctness depends not only on the public/private key pair. Both the **signing side** and **verifying side** must agree on three factors:

1. **Curve and algorithm**: using Ed448 keys and a suitable EdDSA implementation.
2. **`prehash` mode**: `false` is *pure* Ed448; `true` is **Ed448ph**. The two signatures cannot substitute for one another.
3. **Context**: a **byte** sequence identifying the signature's usage domain. Context must match byte-for-byte; maximum length is **255 octets (bytes)**.

Beyond these three factors, the message content must also be verified as an **identical `byte[]`** to the data that was signed. A valid signature **does not by itself prove the identity of the public key holder**, does not by itself prevent replay, and does not encrypt the message.

**Early takeaway:** in Java, `Signature.getInstance("Ed448")` plus `EdDSAParameterSpec` is the clear way to select pure Ed448, Ed448 with context, or Ed448ph. Do not assume the standard Java name must be `"Ed448ph"`: `Ed448ph` is the **mode name in the RFC**, whereas standard Java JCA publishes `"Ed448"`/`"EdDSA"` and parameters to select the mode.

## 2. Ed448 and Ed448ph per RFC 8032

Ed448 is based on the Edwards448 curve. According to RFC 8032, the Ed448 variant has roughly **224 bits** of nominal classical cryptographic security, raw public key / private seed size of **57 bytes**, and signature size of **114 bytes**. Both Ed448 and Ed448ph modes use the **same curve/signature structure**, but message processing and domain separation differ.

| Property | **Ed448 (pure)** | **Ed448ph (prehash)** |
|---|---|---|
| Curve | Edwards448 | Edwards448 |
| `phflag` per RFC 8032 | `0` | `1` |
| Message transformation `PH(M)` | **Message `M` itself** | **`SHAKE256(M, 64)`**, 64-byte result |
| Internal hashing during signature procedure | `SHAKE256` with 114-byte output for required steps | `SHAKE256` with 114-byte output for required steps, over prehashed `PH(M)` |
| `context` | 0–255 bytes | 0–255 bytes |
| Signature size | **114 bytes** | **114 bytes** |
| Signing with same key + message + context but different mode | Signature differs from Ed448ph | Signature differs from Ed448 |
| Java usage in examples | `Signature("Ed448")`, `EdDSAParameterSpec(false, ...)` | `Signature("Ed448")`, `EdDSAParameterSpec(true, ...)` |

**Do not infer "ph is faster" or "ph is more secure" in all scenarios.** `ph` is a **protocol-defined mode**, not a higher security tier. Use it only when the protocol requires it or all parties have explicitly agreed; pure mode is typically sufficient for ordinary workflows when frameworks support incremental data updates.

### Distinguishing `SHAKE256(M,64)` and `SHAKE256(...,114)`

`SHAKE256` is an *extendable-output function* (XOF) capable of producing output of a requested length. In Ed448ph:

- The **prehash** of the message is **`SHAKE256(M, 64)`**, producing **64 bytes**, exactly per RFC 8032 Section 5.2.
- Internal `H` steps of Ed448 use a **114-byte output**, incorporating domain separation data and algorithm values.
- The **signature** remains **114 bytes** long; it does **not** become a 64-byte signature just because the prehash is 64 bytes.

Do not manually compute `SHA-256`, `SHA-512`, or an application-side `SHAKE256` output and then set `prehash=true`: doing so alters the message the provider actually prehashes and can cause incompatible **double hashing**.

## 3. Ed448 Context: What Is Domain Separation?

Context is a short byte sequence chosen by the protocol to **separate signature usage domains**. For example, the same private key may sign two different types of data, while policy requires that a signature from one domain cannot be reused as a signature in the other domain.

```text
Ed448 PrivateKey
    |
    +-- message bytes = "invoice=42;amount=100"
    |
    +-- prehash=false/true
    |
    +-- context = UTF8("billing:v1")  -> billing domain
                  UTF8("shipping:v1") -> shipping domain
    |
    v
Signature bytes (114 bytes)
```

If the signer chooses `context="billing:v1"`, the verifier must choose **those exact bytes**. Using `"shipping:v1"`, an empty context, or no context will cause verification of this signature **to fail**.

**Context is not a secret key**; the domain name can be public in protocol metadata. It is not a random number/nonce that must differ per signature; it is typically a stable constant determined by **purpose, version, and message interpretation**.

### 3.1. The 255-**Byte** Limit, Not 255 Java Characters

RFC 8032 permits Ed448 and Ed448ph to use a context of **0 to 255 octets**. In Java, a `String` must be converted to `byte[]`, for instance:

```java
byte[] contextBytes = "billing:v1".getBytes(java.nio.charset.StandardCharsets.UTF_8);
EdDSAParameterSpec params = new EdDSAParameterSpec(false, contextBytes);
```

This is an illustrative snippet inside a method with `import java.security.spec.EdDSAParameterSpec;`, not a standalone program. The evaluated length is **`contextBytes.length`**, not `contextString.length()`. For instance, the string `"ký"` has **2 UTF-16 characters** but is **3 UTF-8 bytes** long (`k` takes 1, `ý` takes 2).

With `EdDSAParameterSpec(false, new byte[256])`, the constructor throws **`InvalidParameterException`**; `255` bytes is valid regarding the length limit. That **does not mean arbitrary byte contents conform to business policy**: applications still need an allowlist of valid contexts.

### 3.2. Context Must Match *Octet by Octet*

Two visually identical strings can have different bytes due to:

- UTF-8 versus another charset, including relying on a default charset in one application.
- Different Unicode normalization (NFC/NFD).
- Trailing whitespace, letter case, spaces, colons, or newline characters.
- A domain description string having an added version/prefix on one side.
- Protocol transmitting `Base64` of the context while the other side uses the Base64 characters directly as context instead of decoding them.

**Rule:** define context as a **deterministic byte string**, e.g., UTF-8 of a fixed ASCII identifier: `"billing:invoice:v1"`. Document where it lives in the protocol and whether it travels with each message or is configured per service/version. Never call `String.getBytes()` without specifying a charset in code requiring interoperability.

### 3.3. `dom4` Is the RFC's Domain Separation Mechanism

RFC 8032 defines the domain prefix `dom4(F, C)` as:

```text
dom4(F, C) =
    ASCII("SigEd448") || OCTET(F) || OCTET(length(C)) || C
```

Here `F=0` for Ed448, `F=1` for Ed448ph, `C` is the 0–255 **context bytes**, `||` is byte concatenation, and `OCTET` is a single byte representing the value. This prefix is part of the **cryptographic algorithm**, not a string the application should manually prepend to the message.

**Do not manually construct** `sign(prefix + context + message)` to "simulate `EdDSAParameterSpec`." Doing so merely signs a different message in the current mode and is **not equivalent** to the RFC's domain separation. Let the provider implement `dom4`.

### 3.4. Context Does Not Replace Authentication and Replay Protection

A signature with `billing:v1` can prove the message was signed under that context if the public key is trusted and parameters match. It does **not** by itself prevent an adversary from replaying the **exact same signature and message within the same context**. The application still needs to validate nonces, request IDs, timestamps, expiration times, sequence numbers, or other anti-replay mechanisms if required by the protocol.

Likewise, the same private key should not be reused across unrelated purposes when key management policy calls for **key separation**. Domain separation lowers the risk of misinterpreting signatures across domains, but it does not replace key ID management, rotation, and signing authorization.

## 4. Absent Context vs. Empty Context: Same or Different?

This is a common point of confusion in Java `EdDSAParameterSpec`.

```java
new EdDSAParameterSpec(false);                // context absent (null in spec semantics)
new EdDSAParameterSpec(false, new byte[0]); // context present with length 0 bytes
```

The two configurations **differ in API state**:

- **One-parameter** constructor: no context supplied; `getContext()` returns **`Optional.empty()`**.
- **Two-parameter** constructor: context is present; the byte array may be **empty**; `getContext()` returns an `Optional` holding an empty array.

The Javadoc explicitly notes these cases **may select different modes**, especially when comparing **pure Ed25519** against **Ed25519ctx**. Therefore, you must not adopt a blanket rule that "null context and empty context are always identical" for **all of EdDSA**.

**Specifically for Ed448 per RFC 8032**, the default context is the empty string. Ed448 always applies `dom4`; thus **supplying no context and supplying an empty context** for the same mode **both resolve to the same 0-byte context**, and in the OpenJDK SunEC example the two signatures are **identical**. However, the `Optional` distinction still exists. Do not lose the ability to represent "absent" and "present-empty" in an API supporting **multiple curves** and assume all modes behave identically.

Lookup table:

| Constructor/spec | `isPrehash()` | `getContext().isPresent()` | Mode on **Ed448** keys |
|---|---:|---:|---|
| No `EdDSAParameterSpec` set on `Signature("Ed448")` | Per provider default | N/A | Default pure Ed448 in the illustrated JDK |
| `new EdDSAParameterSpec(false)` | `false` | `false` | Pure Ed448, default empty context |
| `new EdDSAParameterSpec(false, new byte[0])` | `false` | `true` | Pure Ed448, empty context |
| `new EdDSAParameterSpec(false, contextBytes)` | `false` | `true` | Pure Ed448, supplied context |
| `new EdDSAParameterSpec(true)` | `true` | `false` | Ed448ph, default empty context |
| `new EdDSAParameterSpec(true, contextBytes)` | `true` | `true` | Ed448ph, supplied context |

In production, **set mode and context explicitly** on both signing and verifying sides, unless the protocol standard explicitly specifies default pure Ed448 / empty context. Do not rely on `Signature.getParameters()` to reliably infer `EdDSAParameterSpec`: JCA allows this method to return `null` when the provider cannot represent parameters as `AlgorithmParameters`.

## 5. Java API Since Java 15: `EdDSAParameterSpec`

The class resides in package `java.security.spec`:

```java
import java.security.spec.EdDSAParameterSpec;
```

Two primary constructors:

```java
new EdDSAParameterSpec(boolean prehash)
new EdDSAParameterSpec(boolean prehash, byte[] context)
```

`EdDSAParameterSpec` implements `AlgorithmParameterSpec`; it is a **signature parameter set**, holds no private/public key, and does not alter the curve. The Ed448 curve is determined by **key type + Signature algorithm**—for instance, `KeyPairGenerator` initialized with `NamedParameterSpec.ED448`, while `Signature.getInstance("Ed448")` processes the matching algorithm.

Query methods:

- `isPrehash()`: returns `true` if prehash mode Ed448ph/Ed25519ph is selected.
- `getContext()`: returns `Optional<byte[]>`. `Optional.empty()` means context **was not supplied**; if context is present, the API returns a **copy** of the array.
- The two-parameter constructor copies the input context. Passing `null` as `context` to the two-parameter constructor throws **`NullPointerException`**, rather than meaning "no context."
- A context longer than **255 bytes** throws **`InvalidParameterException`** in the constructor.

Safe example when reading:

```java
EdDSAParameterSpec spec =
        new EdDSAParameterSpec(true, "billing:v1".getBytes(StandardCharsets.UTF_8));

boolean prehash = spec.isPrehash();
byte[] context = spec.getContext().orElseThrow();
```

This snippet **illustrates usage inside a method with matching imports**; it is not a standalone program. In practice, storing/publishing context must also tie into a stable **protocol version**; do not call `Optional.get()` if you have not checked context presence.

**Defensive copying is not a secret-key security feature**: context is not secret, but copying prevents mutating the context after configuration. If the source `byte[]` is modified elsewhere, the spec still uses its originally copied context; if `getContext()` returns an array and that array is modified, the spec keeps its original value.

## 6. `Signature` and How to Apply `EdDSAParameterSpec`

For Ed448, use JCA:

```java
KeyPairGenerator keyGen = KeyPairGenerator.getInstance("EdDSA");
keyGen.initialize(NamedParameterSpec.ED448);
KeyPair pair = keyGen.generateKeyPair();
```

Then sign with the selected context and mode:

```java
Signature signer = Signature.getInstance("Ed448");
signer.initSign(pair.getPrivate());
signer.setParameter(new EdDSAParameterSpec(true, "billing:v1".getBytes(StandardCharsets.UTF_8)));
signer.update(messageBytes);
byte[] signatureBytes = signer.sign();
```

Here:
- `NamedParameterSpec.ED448` chooses the **curve during key generation**, not the context.
- `Signature.getInstance("Ed448")` chooses the **signature algorithm**, where prehash/context mode can be set via `setParameter(AlgorithmParameterSpec)`.
- `new EdDSAParameterSpec(true, ...)` chooses **Ed448ph and context**, for **both the signing and verifying sides**.
- `update(messageBytes)` feeds the **original message** into the provider. When `prehash=true`, the provider performs the RFC prehash; the application **does not pre-feed `SHAKE256(M,64)`** unless a separate API explicitly states it takes a prehash digest.

These snippets are **illustrations inside a method** assuming `messageBytes` exists and valid imports are present; the complete example in section 7 runs standalone.

When verifying:

```java
Signature verifier = Signature.getInstance("Ed448");
verifier.initVerify(pair.getPublic());
verifier.setParameter(new EdDSAParameterSpec(true, "billing:v1".getBytes(StandardCharsets.UTF_8)));
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
```

Parameters must be set before feeding the message via `update` and before calling `sign` or `verify`. The example uses **`initSign/initVerify` followed by `setParameter`**, which was tested with SunEC, though if another provider has specific ordering rules you should verify that provider's API. `setParameter` can throw `InvalidAlgorithmParameterException` if the provider rejects the configuration.

Do not use the legacy `Signature.setParameter(String, Object)` API — it is **deprecated**. Use the `AlgorithmParameterSpec` overload as shown above.

### Is `Signature.getInstance("Ed448ph")` a Standard API?

Current Java Security Standard Algorithm Names publish `"EdDSA"`, `"Ed25519"`, and `"Ed448"` for `Signature`. The name `"Ed448ph"` is **not listed as a standalone standard name**. A third-party provider might support its own alias, but portable code should select **`"Ed448"` + `EdDSAParameterSpec(true, ...)`** and verify the actual provider rather than relying on an `"Ed448ph"` alias.

## 7. Complete Java Program: Comparing Context and Mode

The example uses **JDK 17 or newer** (EdDSA APIs exist since Java 15), requiring no external libraries on JDKs with an Ed448 provider (such as OpenJDK/Oracle JDK's SunEC). The program generates a new random key pair, yet **stdout is deterministic** because it prints only verification status, signature length, and context consistency.

Create the file **`Ed448ContextDemo.java`** in UTF-8:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.InvalidParameterException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class Ed448ContextDemo {
    private static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(PrivateKey privateKey, byte[] message,
            EdDSAParameterSpec params) throws GeneralSecurityException {
        Signature signer = Signature.getInstance("Ed448");
        signer.initSign(privateKey);
        if (params != null) {
            signer.setParameter(params);
        }
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(PublicKey publicKey, byte[] message,
            byte[] signature, EdDSAParameterSpec params)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed448");
        verifier.initVerify(publicKey);
        if (params != null) {
            verifier.setParameter(params);
        }
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(NamedParameterSpec.ED448);
        KeyPair keys = generator.generateKeyPair();

        byte[] message = bytes("invoice=42;amount=100");
        byte[] modified = bytes("invoice=42;amount=900");

        EdDSAParameterSpec empty = new EdDSAParameterSpec(false, new byte[0]);
        EdDSAParameterSpec context = new EdDSAParameterSpec(false, bytes("billing:v1"));
        EdDSAParameterSpec otherContext = new EdDSAParameterSpec(false, bytes("shipping:v1"));
        EdDSAParameterSpec prehashContext = new EdDSAParameterSpec(true, bytes("billing:v1"));

        byte[] pure = sign(keys.getPrivate(), message, null);
        byte[] explicitEmpty = sign(keys.getPrivate(), message, empty);
        byte[] scoped = sign(keys.getPrivate(), message, context);
        byte[] prehashed = sign(keys.getPrivate(), message, prehashContext);

        System.out.println("curve=Ed448");
        System.out.println("signatureBytes=" + pure.length);
        System.out.println("pureValid=" + verify(keys.getPublic(), message, pure, null));
        System.out.println("emptyEqualsAbsent=" + Arrays.equals(pure, explicitEmpty));
        System.out.println("contextValid=" + verify(keys.getPublic(), message, scoped, context));
        System.out.println("otherContextValid=" + verify(keys.getPublic(), message, scoped, otherContext));
        System.out.println("omittedContextValid=" + verify(keys.getPublic(), message, scoped, null));
        System.out.println("modifiedMessageValid=" + verify(keys.getPublic(), modified, scoped, context));
        System.out.println("prehashValid=" + verify(keys.getPublic(), message, prehashed, prehashContext));
        System.out.println("pureAsPrehashValid=" + verify(keys.getPublic(), message, pure,
                new EdDSAParameterSpec(true)));
        System.out.println("prehashAsPureValid=" + verify(keys.getPublic(), message, prehashed, context));
        System.out.println("sameSettingsDeterministic=" + Arrays.equals(scoped,
                sign(keys.getPrivate(), message, context)));
        System.out.println("absentContextPresent="
                + new EdDSAParameterSpec(false).getContext().isPresent());
        System.out.println("emptyContextPresent=" + empty.getContext().isPresent());
        System.out.println("maxContextBytes="
                + new EdDSAParameterSpec(false, new byte[255]).getContext().orElseThrow().length);
        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("overlongContext=accepted");
        } catch (InvalidParameterException exception) {
            System.out.println("overlongContext=InvalidParameterException");
        }

        byte[] source = bytes("billing:v1");
        EdDSAParameterSpec copied = new EdDSAParameterSpec(false, source);
        source[0] = (byte) 'X';
        byte[] retrieved = copied.getContext().orElseThrow();
        retrieved[0] = (byte) 'Y';
        System.out.println("contextDefensiveCopy="
                + Arrays.equals(bytes("billing:v1"), copied.getContext().orElseThrow()));
        System.out.println("utf8ContextBytes=" + bytes("ký").length);
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 Ed448ContextDemo.java
java -cp . Ed448ContextDemo
```

**Exact verified stdout:**

```text
curve=Ed448
signatureBytes=114
pureValid=true
emptyEqualsAbsent=true
contextValid=true
otherContextValid=false
omittedContextValid=false
modifiedMessageValid=false
prehashValid=true
pureAsPrehashValid=false
prehashAsPureValid=false
sameSettingsDeterministic=true
absentContextPresent=false
emptyContextPresent=true
maxContextBytes=255
overlongContext=InvalidParameterException
contextDefensiveCopy=true
utf8ContextBytes=3
```

The program does not print public/private keys or random signatures; the output lines measure algorithmic/mode invariants. `emptyEqualsAbsent=true` here is verified **specifically for Ed448** with SunEC, and must not be carried over to pure Ed25519 and Ed25519ctx as a general rule.

## 8. Full Interpretation of the Example's Results

### 8.1. Signature Length and Normal Verification

`signatureBytes=114` matches RFC 8032: both Ed448 and Ed448ph signatures have the same size of 114 bytes. `pureValid=true` proves a signature on `message` verifies under the right public key.

**Size does not identify the mode.** When receiving a 114-byte signature over the network, you cannot tell from size alone whether it is pure Ed448 or Ed448ph; authenticated metadata/protocol contract is required.

### 8.2. Correct, Wrong, or Missing Context

- `contextValid=true`: signing and verifying sides used the same `bytes("billing:v1")`, `prehash=false`, and the same message.
- `otherContextValid=false`: same key and message, but the verifier's context is `bytes("shipping:v1")`. Result is invalid.
- `omittedContextValid=false`: signature was bound to a non-empty context, yet the verifier used Ed448 without context. It cannot be treated as a default pure signature.
- `modifiedMessageValid=false`: changing only `amount=100` to `amount=900` invalidates the signature over the original data.

All verification calls above used properly formatted 114-byte signatures; when passing malformed signature bytes, `verify` may throw `SignatureException` instead of merely returning `false`.

### 8.3. Correct/Incorrect Prehash

- `prehashValid=true`: signing/verifying both use `prehash=true` and the same context.
- `pureAsPrehashValid=false`: a pure Ed448 signature is not accepted as Ed448ph, even when the default contexts are both empty.
- `prehashAsPureValid=false`: an Ed448ph signature with context `billing:v1` is not accepted as pure Ed448 with the same context.
- `sameSettingsDeterministic=true`: pure Ed448 is a **deterministic signature**: using the same private key, same message bytes, and same context/mode yields identical repeated signatures. This does not mean signatures match across **two different random key pairs**.

Do not "fix" `prehashValid=false` by trying every mode/context until one verifies. That is **algorithm/mode confusion**. Mode must be determined by a trusted protocol/policy, not guessed from the signature.

### 8.4. Absent vs. Empty in Java

`absentContextPresent=false` and `emptyContextPresent=true` show the two constructors differ in **parameter structure**. `emptyEqualsAbsent=true` shows that for pure Ed448 in use here, both reduce to the same empty context. For a general API supporting Ed25519 as well, do not ignore the difference between **no context supplied** and **an empty context supplied**.

### 8.5. Limits and Defensive Copying

- `maxContextBytes=255` confirms the constructor accepts a 255-byte context.
- `overlongContext=InvalidParameterException` confirms 256 bytes is rejected right at spec creation.
- `contextDefensiveCopy=true` confirms mutating `source` after construction and mutating the array from `getContext()` does not affect the context retained by the spec.
- `utf8ContextBytes=3` confirms the byte length of `"ký"` differs from the displayed Java character count.

These are useful invariants for testing input validation of an API accepting context as a string.

## 9. Why Is Ed448ph Not "Hash Manually Then Call Ed448"?

A common mistake is:

```java
// WRONG illustration if the goal is an Ed448ph signature of the original message:
byte[] digest = someDigestOf(message);
Signature signer = Signature.getInstance("Ed448");
signer.initSign(privateKey);
signer.update(digest);
byte[] signature = signer.sign();
```

The snippet above is **not standalone** because `someDigestOf`, `message`, and `privateKey` are undeclared. It illustrates a flawed mental model, not recommended code:

- Ed448ph has **`PH(M)=SHAKE256(M,64)`** and **`phflag=1`** in `dom4`.
- Pure Ed448 signing an arbitrary `digest` still has **`phflag=0`**, so it cannot stand in for Ed448ph.
- If you compute `SHAKE256(M,64)` and then call `Signature` with `EdDSAParameterSpec(true)`, the provider may **prehash a second time** (since the API expects the original message), yielding a non-standard result.
- `SHA256withEd448` is not a standard JCA name to select prehash; Ed448 uses SHAKE256 internally per RFC 8032.

**Right approach:** feed the **original message** into `update(message)` and configure `EdDSAParameterSpec(true, context)`. To interoperate with a library that takes a **prehashed digest** under its own API, read that library's exact contract; never assume APIs are automatically equivalent.

### 9.1. Does Prehash Always Reduce Memory?

No guarantee. `Signature.update` accepts multiple byte chunks, but how a provider handles buffering and prehashing is an implementation detail. Prehash can help in certain large-data/streaming signing designs, yet **you should not choose Ed448ph just because a file is large** or assume every implementation streams in the same way. Choose based on protocol, provider, and benchmark/test results for the exact mode.

### 9.2. Determinism of Signatures Does Not Replace Key Protection

Ed448/Ed448ph does not require the application layer to generate a fresh random nonce per signature, yet **`KeyPairGenerator` must still use a cryptographically secure random source**, private keys must be protected, and the provider must meet side-channel protections. Being deterministic does not reduce key management responsibilities, anti-replay needs, or signing authorization checks.

## 10. Protocol Standardization When Transmitting Context-Bearing Signatures

A protocol using Ed448/Ed448ph needs **clear metadata**, for example conceptually:

```text
version:          1
algorithm:        Ed448
mode:             pure | prehash
context-encoding: UTF-8
context:          billing:v1
key-id:           signing-key-2026-01
message:          bytes per specified canonicalization
signature:        114 bytes (often Base64-encoded in JSON)
```

This is a **case illustration**, not a built-in JCA format standard. Fields must be bound by a protocol contract, and critical version/algorithm/context/key-id data should be **authenticated/bound** to prevent metadata tampering and purpose confusion. When needed, include purpose/version in the **signed bytes themselves**, while also using context as the prescribed cryptographic domain.

**Never let the recipient accept an unchecked arbitrary mode:** if receiving `mode` from JSON, validate it against the endpoint's allowlist/policy. Never fall back from Ed448ph to Ed448 when the first signature fails just to "improve compatibility."

### 10.1. How Should Context Be Chosen?

Good contexts are usually:

- Short, stable, and unique per **usage purpose**.
- Composed only of clearly specified bytes, such as ASCII tokens or normalized UTF-8.
- Versioned when semantics change, e.g., `billing:invoice:v1`.
- Configured consistently on both signer and verifier.
- Not used to store the whole message or secrets; the message must still be signed separately.
- Governed by versioning, key revocation, and domain-misuse policies.

If one side has context `"billing:v1"` and the other has `"billing:v1\n"`, the two contexts are **different**. The recipient should not automatically `trim` a context from an untrusted message unless the protocol explicitly specifies canonicalization rules.

### 10.2. Does Context Solve Replay?

No. If a request signed under `billing:v1` is resent verbatim to the **same endpoint with the same context**, the signature can still verify. Replay protection requires request IDs/nonces, timestamps, expirations, sequence numbers, idempotency keys, or recipient state. Context only bounds the **domain** of the signature.

### 10.3. Does Context Allow Reusing an Ed448 Key Across Many Systems?

Sharing a key across multiple domains with distinct contexts is possible if the protocol/policy allows it and all parties apply it properly, but it is **not** a default recommendation to share private keys across every system. Separating keys by service, purpose, environment, or privilege tier remains an important risk-management measure, especially since a private key compromise in one domain affects the other domains.

## 11. Special Notes When Also Working with Ed25519

This lesson focuses on **Ed448**, but a generic library supporting Ed25519 as well must understand that **absent context vs. empty context** carries significantly different semantics.

Per RFC 8032 and Java `EdDSAParameterSpec`:

- **Pure Ed25519**: `prehash=false`, **no context provided**.
- **Ed25519ctx**: `prehash=false`, **context provided** (RFC recommends non-empty context); passing an empty context array still should not be assumed to be pure Ed25519.
- **Ed25519ph**: `prehash=true` and context if specified by the protocol.
- **Pure Ed448**: `prehash=false` and context may be empty.
- **Ed448ph**: `prehash=true` and context may be empty.

**Do not write a generic helper** that turns every `null` context into `new byte[0]` without preserving whether context was present/absent: for Ed25519 it can silently alter the mode requested by the caller. On Ed448 both states resolve to an empty context per the RFC, yet a multi-algorithm API must still represent the distinction clearly.

## 12. Runtime Provider Checks and Exceptions

JCA uses **security providers**. Oracle/OpenJDK normally includes `SunEC` supporting Ed448 with `EdDSAParameterSpec`; however, FIPS environments, HSMs/KMSs, minimal `jlink` images, or other vendor JVMs may not support every mode/context.

Errors to distinguish:

| Symptom | Cause to check | Handling |
|---|---|---|
| `NoSuchAlgorithmException` for `"Ed448"` | Provider lacks Ed448 Signature or KeyPairGenerator | Check JDK version, actual modules/providers, pick a policy-compliant solution |
| `InvalidAlgorithmParameterException` in `Signature.setParameter` | Provider rejects `EdDSAParameterSpec` or unsupported mode/context | Check algorithm name, provider, and mode; do not downgrade |
| `InvalidParameterException` from `EdDSAParameterSpec` constructor | Context longer than **255 bytes** | Enforce `bytes.length <= 255`, never use `String.length()` |
| `NullPointerException` in two-parameter constructor | Passing `null` as `byte[] context` | Use the one-parameter constructor when **not supplying context** |
| `InvalidKeyException` on `initSign/initVerify` | Wrong key/curve or rejected by provider | Check Ed448 private/public key, key origin, key usage |
| `verify` returns `false` | Message/context/prehash/key mismatch or tampered signature | Check **exact bytes**, mode, key ID, do not try arbitrary fallbacks |
| `SignatureException` | Malformed signature input, invalid Signature state/operation, or provider error | Distinguish processing errors from normal `false` verification |
| `"Ed448ph"` not recognized | Not a standalone standard `Signature` algorithm name | Use `Signature("Ed448")` + `EdDSAParameterSpec(true, ...)` |
| Incompatible with non-Java library | Different protocol profile, context byte encoding, mode, or wire format | Use RFC 8032 test vectors / cross-language tests, document context explicitly |
| Valid signature but wrong signer | Public key source not authenticated | Check trust store, certificate/key registry, key ID, and permission policies |

**Limitation of `verify(...)`:** a `true` return only proves the signature is valid for the algorithm/key/data/parameters. The application itself must verify the **public key's origin**, business validity, nonces, permissions, and anti-replay.

### FIPS and Post-Quantum Considerations

The name `Ed448` in JCA **does not by itself prove** that a provider or deployment meets FIPS/compliance requirements. You must verify the exact **certified module/provider**, operating mode, and applicable algorithm policies.

Ed448 and Ed448ph are ECC-based signatures and are **not post-quantum**. If a system needs security against adversaries with sufficiently large quantum computers, evaluate post-quantum signature algorithms / migration paths according to current standards and support—do not treat Ed448ph as a "post-quantum variant."

## 13. Comprehensive Testing Plan

A test suite should not merely sign and verify inside the same function—that can miss context or mode selection bugs.

**Deterministic test group:**

1. **Valid Ed448, empty context**: sign/verify same key, same message → `true`.
2. **No context supplied vs. empty context**: for pure Ed448 on an RFC-compliant provider → identical signature result, while `getContext().isPresent()` differs.
3. **Matching context**: `billing:v1` on both sides → `true`.
4. **Wrong context**: signed with `billing:v1`, verified with `shipping:v1` → `false`.
5. **Omitted context**: signed with `billing:v1`, verified with empty context → `false`.
6. **Modified message**: keep key/context, flip one byte of message → fails verification.
7. **Valid Ed448ph**: `prehash=true` on both sides, identical context → `true`.
8. **Wrong mode**: sign pure, verify prehash or vice versa → fails verification.
9. **Context bounds**: `255` bytes accepted, `256` bytes throws `InvalidParameterException`.
10. **Defensive copy**: mutating the byte array passed to constructor or returned from `getContext()` does not alter the original spec.
11. **UTF-8**: context containing Vietnamese characters checks **byte** length, not character length.
12. **Wrong public key**: generate two Ed448 pairs, sign with A's private key and verify with B's public key → invalid.
13. **Protocol interop**: use RFC 8032 test vectors for Ed448, Ed448ph, and non-empty context; test a non-Java implementation when integration is required.

**Business boundary test group:** validate key registry, key rotation, context aliases, message canonicalization version, replay protection, signature encoding, and metadata. Never accept "try every mode/context" as a fallback strategy.

### RFC 8032 Test Vectors

RFC 8032 Section 7 provides **fixed test vectors** for Ed448 and Ed448ph, including context fields in applicable cases. When deeper interoperability testing beyond same-JVM sign/verify is required, use vectors with defined **private seed, public key, message, context, and signature**, but never use test-vector seeds as production keys.

## 14. Checklist for Secure Ed448/Ed448ph Design

- [ ] Select **Ed448** per policy and verify provider support.
- [ ] Define **pure vs. prehash** at the protocol level, never guess from signature bytes.
- [ ] Document **context encoding**, context value, and version; enforce the **255-byte** limit.
- [ ] Explicitly select `EdDSAParameterSpec(false/true, context)` when context is used.
- [ ] When no context is used, distinguish the **one-parameter constructor** from a **two-parameter empty array**, especially in APIs supporting Ed25519.
- [ ] Signer and verifier use the exact same `prehash`, context bytes, and message bytes.
- [ ] Do not prehash the message manually and let `Signature` prehash again.
- [ ] Do not manually prepend `dom4` or context to the message to mimic RFC 8032.
- [ ] Do not treat context as a nonce, secret key, or anti-replay mechanism.
- [ ] Protect private keys and verify public key trust, key ID, and signing permissions.
- [ ] Reject disallowed algorithms/modes/contexts; do not auto-fallback when verification fails.
- [ ] Test against real JDK/provider, RFC test vectors, and real recipients.

## 15. Conclusion and Official References

**Ed448** and **Ed448ph** use the same curve and 114-byte signature, but differ in **`phflag` and prehash**: pure uses the original message `PH(M)=M`, while Ed448ph uses `SHAKE256(M,64)` prior to internal cryptographic processing. **Context** binds the signature to its usage domain, up to **255 bytes**, and must match byte-for-byte during verification.

In **Java 15+**, use **`Signature("Ed448")`** and **`EdDSAParameterSpec(prehash, context)`**, pass the **original message** to the provider, and use matching parameters on both sides. Specifically for Ed448 per the RFC, default empty context and explicit empty context are cryptographically equivalent, yet **`Optional.empty()` and `Optional.of(new byte[0])` remain distinct at the API level**. Do not blindly extend that equivalence rule to Ed25519ctx.

Applicable standards and documentation:

- [RFC 8032 — Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032.html): Section 2 (`dom4`), Section 5.2 (Ed448 and Ed448ph), Section 7 (test vectors).
- [Oracle Java SE 26 — `EdDSAParameterSpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): constructors, prehash, context, and 255-byte limit.
- [Oracle Java SE 26 — `Signature`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html), [`NamedParameterSpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/NamedParameterSpec.html).
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): standard names EdDSA, Ed25519, Ed448.
- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): feature introduced in Java 15; the API remains an active component of JCA.
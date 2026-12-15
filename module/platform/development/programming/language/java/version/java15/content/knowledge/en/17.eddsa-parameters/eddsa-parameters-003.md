# Ed25519, Ed25519ctx, and Ed25519ph by Parameters in Java

> **Topic:** Java 15 → **EdDSA Parameters**. This lesson explains the three signature modes **Ed25519**, **Ed25519ctx**, and **Ed25519ph** per **RFC 8032** and how to select them properly using `java.security.spec.EdDSAParameterSpec` and `java.security.Signature`. These APIs have been **stable since Java 15** and remain supported in modern JDKs, including Java 17, 21, and 25. Examples target **Java 17+**, using compatible Oracle/OpenJDK EdDSA providers without internal APIs or obsolete techniques.

## 1. One Ed25519 Curve, Three Distinct Signature Modes

EdDSA (*Edwards-curve Digital Signature Algorithm*) is a family of asymmetric-key digital signature algorithms. For the Ed25519 curve, RFC 8032 describes three related modes:

1. **Ed25519 (pure):** signs the message directly using the standard Ed25519 procedure, **without** a *context* and **without** a separate prehash mode.
2. **Ed25519ctx:** still uses Ed25519, but includes **context bytes** for *domain separation*. Per RFC 8032, the context for this mode **should not be empty**; at the API level, an empty byte array can be passed as context, but that is **not** the "no context" state.
3. **Ed25519ph:** uses **prehash** per RFC 8032; the message value is processed through SHA-512 inside the signature mode, combined with domain separation containing mode info and context. Context may be specified or absent (common configurations use an empty effective context per standard).

All three modes use Ed25519 keys and produce standard **64-byte** signatures. However, **having the same private key and same message is not enough for signatures from the three modes to be interchangeable**: domain separation markers and/or prehash make the mathematical procedure different.

| Property | Ed25519 | Ed25519ctx | Ed25519ph |
| --- | --- | --- | --- |
| Curve | Ed25519 | Ed25519 | Ed25519 |
| Prehash per RFC 8032 | No | No | **Yes** (SHA-512) |
| Context | **Absent** | **Present**; should be non-empty | May be absent or supplied |
| RFC 8032 `phflag` | Does not use `dom2` | `0` | `1` |
| `dom2` domain separation | **No** | **Yes** | **Yes** |
| Signature length | 64 bytes | 64 bytes | 64 bytes |
| Can a signature from another mode be verified as the same mode? | No | No | No |
| Selection in Java | Default or `EdDSAParameterSpec(false)` | `EdDSAParameterSpec(false, context)` | `EdDSAParameterSpec(true)` or with context |

**Key point:** the name `"Ed25519"` in `Signature.getInstance("Ed25519")` identifies the **underlying curve/algorithm**, whereas `EdDSAParameterSpec` specifies the **prehash and context mode**. Do not assume dedicated JCA algorithm names `"Ed25519ctx"` or `"Ed25519ph"` exist on every provider.

Choosing the right mode is not just an implementation detail: two systems wanting to interoperate must **agree on mode, algorithm, context bytes, keys, and message bytes**.

## 2. How Java Describes Modes: `EdDSAParameterSpec`

Official class:

```java
import java.security.spec.EdDSAParameterSpec;
```

Two constructors:

```java
new EdDSAParameterSpec(boolean prehash)
new EdDSAParameterSpec(boolean prehash, byte[] context)
```

Two accessor methods:

```java
boolean isPrehash()
java.util.Optional<byte[]> getContext()
```

Where:

- `prehash=false`: does not enable prehash mode; when **context is absent**, this is pure Ed25519; when **context is present**, this is Ed25519ctx.
- `prehash=true`: selects Ed25519ph mode (or Ed448ph if using the Ed448 curve algorithm). Context remains a domain-separation parameter when supplied.
- `context` is a **byte array**, not a `String`. If you want to use a text label, encode it explicitly, e.g., `"payment:v1".getBytes(StandardCharsets.UTF_8)`.
- The context constructor **copies the byte array** passed in. `getContext()` also returns a copy, preventing external code from accidentally mutating the context inside an existing `EdDSAParameterSpec`.
- `getContext()` returns `Optional.empty()` when there is no context, or `Optional.of(byte[])` if context was passed, even when that array is **0 bytes** long.
- The constructor `new EdDSAParameterSpec(prehash, context)` does not accept `null`; use the **one-parameter** constructor when no context is desired.
- Contexts longer than **255 bytes** are rejected with `InvalidParameterException` right in the constructor.

### Mode Selection Table by Constructor

| Java Code | Prehash | Context state | Meaning for Ed25519 |
| --- | --- | --- | --- |
| `new EdDSAParameterSpec(false)` | `false` | **Absent** (`null` in API semantics) | **Pure Ed25519** |
| `new EdDSAParameterSpec(false, bytes)`, `bytes.length > 0` | `false` | Present | **Ed25519ctx** with that context |
| `new EdDSAParameterSpec(false, new byte[0])` | `false` | **Present, length 0** | Context-bearing mode; **not treated as pure Ed25519** |
| `new EdDSAParameterSpec(true)` | `true` | Not supplied | **Ed25519ph** configured without supplying context |
| `new EdDSAParameterSpec(true, bytes)` | `true` | Present | **Ed25519ph** with given context |
| `new EdDSAParameterSpec(true, new byte[0])` | `true` | Present, length 0 | Prehash mode with explicitly supplied empty context |

**Special distinction:** `new EdDSAParameterSpec(false)` and `new EdDSAParameterSpec(false, new byte[0])` are **not equivalent**. The Oracle Javadoc explicitly warns that **absent context** and **empty context array** can select two different modes. For Ed25519, that corresponds to pure Ed25519 versus Ed25519ctx with an empty context.

In RFC 8032, Ed25519ctx context **SHOULD NOT** be empty; therefore, for new applications, **choose a meaningful, non-empty context** if the real goal is Ed25519ctx.

### Why Does `Optional<byte[]>` Matter?

Try:

```java
EdDSAParameterSpec plain = new EdDSAParameterSpec(false);
EdDSAParameterSpec contextual =
        new EdDSAParameterSpec(false, new byte[0]);

System.out.println(plain.getContext().isPresent());
System.out.println(contextual.getContext().isPresent());
```

Output:

```text
false
true
```

This is a snippet to place inside a Java program with appropriate imports. The output above does **not** mean an empty context is a good choice for Ed25519ctx; it only clarifies the API contract. Do not call `getContext().orElse(new byte[0])` and treat `Optional.empty()` and `Optional.of(empty)` as the same mode.

## 3. Theory: Context and `dom2` Protect the Usage Domain

In cryptography, **domain separation** ensures signatures intended for different **protocol contexts** cannot be interpreted interchangeably, even if an application reuses the same key pair.

For example, a system has two request types:

- Confirming a document: context bytes `"document:v1"`.
- Approving a payment: context bytes `"payment:v1"`.

With Ed25519ctx, if the signer creates a signature under `"document:v1"`, a verifier using context `"payment:v1"` will not successfully verify the signature for the same message and key, save for cryptographically negligible probabilities. Thus, **context is part of the cryptographic configuration**, not a decorative label for logging.

RFC 8032 defines a domain-separation component called `dom2` for Ed25519ctx and Ed25519ph, containing:

1. A fixed domain tag string specified by the standard.
2. The `phflag` indicating prehash mode.
3. The context length (in **bytes**).
4. The exact chosen **context bytes**.

In **pure** Ed25519, `dom2` is treated as empty under this mode's specific rule. Consequently, **Ed25519ctx with an empty context** still invokes the domain separation mechanism and is not pure Ed25519.

### Context Is Not a Private Key or Random Salt

Context has the following characteristics:

- **Not a secret:** the verifier must know the exact context bytes.
- **Not a second key:** context does not replace the private/public key.
- **Not a mandatory random nonce:** context is usually a stable label representing a protocol version or signature purpose.
- **Does not prevent replay by itself:** the same valid message + signature can still be replayed; the application still needs nonces/request IDs/timestamps/expiry per business logic.
- **Not the entirety of the signed data:** message bytes must still contain the important business fields. Context only separates the cryptographic interpretation of the signature.

A good context choice should be stable, clear, and unlikely to collide across request types. When context serves as domain separation for a protocol, both parties must agree on the **exact bytes**, not merely the linguistic meaning of a label.

### Context Must Be Distributed and Verified per Protocol

An Ed25519ctx signature **does not carry context metadata** inside the 64 bytes of the signature. The recipient needs to know:

- Algorithm/curve: Ed25519.
- Mode: context-bearing (non-prehash) or prehash.
- Exact context bytes.
- Signed message bytes.
- Trusted public key.

If data sent to the recipient includes a `context` field, do not blindly accept whatever value the request supplies without binding it to business policy. The verifier must choose a **mode/context allowed for the intended purpose**, and only then perform verification.

## 4. Prehash Mode: Ed25519ph Actually Differs from Pure Ed25519

A common mistake is thinking:

```text
Ed25519ph(message) == Ed25519(SHA-512(message))
```

**Incorrect.** Per RFC 8032, Ed25519ph uses a **SHA-512 prehash** inside the signing procedure **and** a dedicated **domain-separation flag** (`phflag=1`). Signing a digest with pure Ed25519 omits Ed25519ph's domain separation and is therefore a **different mode** signature.

Conceptually:

```text
Ed25519 pure:
    message bytes ----------> pure Ed25519 signing --> signature

Ed25519ctx:
    message bytes --+
                    +--> Ed25519 signing with dom2(ph=0, context)
    context bytes --+

Ed25519ph:
    message bytes --> internal SHA-512 prehash --+
                                                  +--> Ed25519 signing with dom2(ph=1, context)
    context (optional) --------------------------+
```

**Do not pre-hash manually before calling `Signature.update(...)`** when using `EdDSAParameterSpec(true)`. Instead, supply the **original message** to `update`. An RFC 8032-compliant provider must perform the prehash according to the chosen mode.

If you manually call `MessageDigest.getInstance("SHA-512").digest(message)` and pass the 64-byte digest to an Ed25519ph signature, you are asking to **prehash the digest again**. That is **not** an Ed25519ph signature of the original message.

If you only call pure Ed25519 on the digest, you still do not produce Ed25519ph because the specialized domain separation is missing.

### When Should Ed25519ph Be Chosen?

- When the **protocol is explicitly defined** as Ed25519ph, including context selection if any.
- When interoperability is needed with a non-Java system/format that **specifies RFC 8032 prehash mode**.
- When implementation requirements mandate prehash mode per specification.

**Do not switch to Ed25519ph on your own** just because the message is long; protocol alignment and the security model come first. Pure Ed25519 inherently supports arbitrary-length messages at the API level. Prehash mode can be useful in certain designs, but the specific API/provider dictates buffering and memory streaming behavior; it is not guaranteed that every implementation uses constant memory.

**Both the signing and verifying sides** must agree on the mode. An Ed25519ph signature will normally fail to verify if the verifier uses pure Ed25519 on the same message bytes and public key.

## 5. Java API Workflow: Setting Parameters Before Initialization and Update

Declare parameters and pass them via the current `Signature.setParameter(AlgorithmParameterSpec)` overload:

```java
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.nio.charset.StandardCharsets;

// Pure Ed25519.
Signature pure = Signature.getInstance("Ed25519");

// Ed25519ctx, context present and no prehash.
Signature ctx = Signature.getInstance("Ed25519");
ctx.setParameter(new EdDSAParameterSpec(
        false,
        "document:v1".getBytes(StandardCharsets.UTF_8)));

// Ed25519ph, prehash true and no context provided.
Signature ph = Signature.getInstance("Ed25519");
ph.setParameter(new EdDSAParameterSpec(true));
```

This is a **snippet creating engines**, not signing/verifying yet; handle appropriate checked exceptions when placing it inside a method.

**Consistent recommended sequence** when using a provider that supports EdDSA parameters:

1. `Signature.getInstance("Ed25519")`.
2. `setParameter(spec)` **if** a specific mode is required; for pure mode this step may be omitted.
3. `initSign(privateKey)` or `initVerify(publicKey)`.
4. `update(messageBytes)` (may be called in multiple chunks while **preserving byte order**).
5. `sign()` or `verify(signatureBytes)`.

**Configure both sides:** Both signer and verifier must create engines with the **same mode/context**. It will not work if the signer uses `EdDSAParameterSpec(false, context)` while the verifier only calls `Signature.getInstance("Ed25519")` and defaults to pure.

Why set `setParameter` **before** `initSign`/`initVerify`? It ensures the provider has the full mode configuration from initialization time. Some providers restrict changing parameters after initialization or after calling `update`. Do not rely on switching modes mid-way on the same `Signature` instance.

### Distinguishing Mode Parameters from Key Generation Parameters

`EdDSAParameterSpec` **does not select the Ed25519 or Ed448 curve**. It selects **prehash/context** for the signing/verification process. The curve is determined by the algorithm name and/or key type, for example:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = generator.generateKeyPair();

Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(false,
        "document:v1".getBytes(StandardCharsets.UTF_8)));
signer.initSign(pair.getPrivate());
```

The snippet requires `java.security.*` imports and must be placed inside a method handling checked exceptions. Changing `EdDSAParameterSpec(false, ...)` **does not turn** an Ed25519 key pair into Ed448.

### Why Use a Fresh `Signature` Instance?

A `Signature` object maintains internal state. For each individual operation, creating a new instance helps:

- Avoid accidentally retaining the previous mode/context.
- Avoid reusing a partially updated signature state.
- Avoid sharing a mutable instance across threads without synchronization rules.
- Avoid confusion over a locked-in provider selection.
- Keep mode configuration explicit in code and compatibility tests.

## 6. Complete Example: Signing/Verifying Three Modes and Testing Wrong Modes

The example uses **a single Ed25519 key pair** to isolate **mode differences**, avoiding mixing in key differences. It signs the same message in multiple ways and then cross-verifies.

### 6.1. File `Ed25519ModesDemo.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class Ed25519ModesDemo {
    private static byte[] sign(
            PrivateKey key, byte[] message, EdDSAParameterSpec spec)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("Ed25519");
        if (spec != null) {
            signer.setParameter(spec);
        }
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(
            PublicKey key, byte[] message, byte[] signature,
            EdDSAParameterSpec spec)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed25519");
        if (spec != null) {
            verifier.setParameter(spec);
        }
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        KeyPair keys = KeyPairGenerator
                .getInstance("Ed25519").generateKeyPair();
        byte[] message = "invoice=42;amount=100"
                .getBytes(StandardCharsets.UTF_8);

        byte[] domain = "payment:v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] otherDomain = "payment:v2"
                .getBytes(StandardCharsets.UTF_8);

        EdDSAParameterSpec ctx =
                new EdDSAParameterSpec(false, domain);
        EdDSAParameterSpec wrongCtx =
                new EdDSAParameterSpec(false, otherDomain);
        EdDSAParameterSpec ph =
                new EdDSAParameterSpec(true);
        EdDSAParameterSpec phCtx =
                new EdDSAParameterSpec(true, domain);
        EdDSAParameterSpec emptyCtx =
                new EdDSAParameterSpec(false, new byte[0]);

        // Same key + message but 5 different configurations.
        byte[] pureSig = sign(keys.getPrivate(), message, null);
        byte[] ctxSig = sign(keys.getPrivate(), message, ctx);
        byte[] phSig = sign(keys.getPrivate(), message, ph);
        byte[] phCtxSig = sign(keys.getPrivate(), message, phCtx);
        byte[] emptyCtxSig =
                sign(keys.getPrivate(), message, emptyCtx);

        System.out.println("pure.valid="
                + verify(keys.getPublic(), message, pureSig, null));
        System.out.println("ctx.valid="
                + verify(keys.getPublic(), message, ctxSig, ctx));
        System.out.println("ph.valid="
                + verify(keys.getPublic(), message, phSig, ph));
        System.out.println("phCtx.valid="
                + verify(keys.getPublic(), message,
                        phCtxSig, phCtx));

        System.out.println("ctx.wrongContext="
                + verify(keys.getPublic(), message, ctxSig, wrongCtx));
        System.out.println("ctx.asPure="
                + verify(keys.getPublic(), message, ctxSig, null));
        System.out.println("ph.asPure="
                + verify(keys.getPublic(), message, phSig, null));
        System.out.println("phCtx.asPhNoContext="
                + verify(keys.getPublic(), message, phCtxSig, ph));

        System.out.println("emptyCtx.differsFromPure="
                + !Arrays.equals(emptyCtxSig, pureSig));

        System.out.println("lengths="
                + pureSig.length + "," + ctxSig.length + ","
                + phSig.length + "," + phCtxSig.length);
    }
}
```

### 6.2. Compiling and Running

Use JDK 17+ with a provider supporting RFC 8032 modes, such as `SunEC` in standard Oracle/OpenJDK distributions:

```bash
javac -encoding UTF-8 Ed25519ModesDemo.java
java Ed25519ModesDemo
```

**Expected stdout under a compatible provider's EdDSA mode:**

```text
pure.valid=true
ctx.valid=true
ph.valid=true
phCtx.valid=true
ctx.wrongContext=false
ctx.asPure=false
ph.asPure=false
phCtx.asPhNoContext=false
emptyCtx.differsFromPure=true
lengths=64,64,64,64
```

### 6.3. Explanation of Each Result

**`pure.valid=true`**: no context specified, no prehash; verification uses pure Ed25519 with the same public key and message bytes.

**`ctx.valid=true`**: signer/verifier both use `EdDSAParameterSpec(false, domain)`, meaning prehash off and context present. This is Ed25519ctx.

**`ph.valid=true`**: signer/verifier use `new EdDSAParameterSpec(true)`, i.e., Ed25519ph mode.

**`phCtx.valid=true`**: prehash remains enabled while including a context. This **is still Ed25519ph**, not Ed25519ctx, because `prehash=true`.

**`ctx.wrongContext=false`**: different context despite identical message/key causes verification to fail. Mode/context must be coordinated.

**`ctx.asPure=false`**: an Ed25519ctx signature cannot be verified as a pure Ed25519 signature.

**`ph.asPure=false`**: an Ed25519ph signature cannot be verified as a pure Ed25519 signature, even when the verifier has the same message bytes.

**`phCtx.asPhNoContext=false`**: same prehash mode, but one side has a context while the other does not—not interoperable.

**`emptyCtx.differsFromPure=true`**: a **present** empty context is a different choice from having no context in Ed25519. That is why `Optional.empty()` must never silently become `new byte[0]`.

**`lengths=64,64,64,64`**: all four signatures are 64 bytes long per the Ed25519 specification. **Signature length does not indicate which mode a signature belongs to**; protocol metadata is required.

Although a key pair is randomly generated on each run, these true/false assertions are deterministic per RFC 8032 and standard-compliant implementations. The example does **not** print key/signature bytes because they vary across key generation runs.

### 6.4. Why Not Pass the Name `Ed25519ctx` to `getInstance`?

In Java, choosing **context and prehash** is expressed using `EdDSAParameterSpec`. `Signature.getInstance("Ed25519")` returns the Ed25519 engine; `setParameter(...)` then requests the specific mode. This is the stable API standardized since Java 15 and documented in Java 25's `EdDSAParameterSpec`.

Do not assume non-standard names such as `"Ed25519ctx"` will be understood by all providers. Another library might name modes separately, but when writing Java JCA code, check the exact algorithm **and** parameter specifications under the current API.

## 7. Second Example: Ed25519ph Is Not Pure Ed25519 over SHA-512

Create the file **`Ed25519PrehashDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class Ed25519PrehashDemo {
    public static void main(String[] args)
            throws GeneralSecurityException {
        KeyPair keys = KeyPairGenerator
                .getInstance("Ed25519").generateKeyPair();
        byte[] message = "Hello from RFC 8032"
                .getBytes(StandardCharsets.UTF_8);

        // CORRECT: request Ed25519ph and supply the ORIGINAL message.
        Signature phSigner = Signature.getInstance("Ed25519");
        phSigner.setParameter(new EdDSAParameterSpec(true));
        phSigner.initSign(keys.getPrivate());
        phSigner.update(message);
        byte[] phSignature = phSigner.sign();

        // DIFFERENT MODE: compute SHA-512 manually, then sign digest with PURE Ed25519.
        byte[] digest = MessageDigest
                .getInstance("SHA-512").digest(message);
        Signature pureSigner = Signature.getInstance("Ed25519");
        pureSigner.initSign(keys.getPrivate());
        pureSigner.update(digest);
        byte[] pureOfDigest = pureSigner.sign();

        Signature phVerifier = Signature.getInstance("Ed25519");
        phVerifier.setParameter(new EdDSAParameterSpec(true));
        phVerifier.initVerify(keys.getPublic());
        phVerifier.update(message);

        System.out.println("ph.valid="
                + phVerifier.verify(phSignature));
        System.out.println("sameAsPureOfDigest="
                + Arrays.equals(phSignature, pureOfDigest));
        System.out.println("message.length=" + message.length);
        System.out.println("digest.length=" + digest.length);
        System.out.println("signature.length=" + phSignature.length);
    }
}
```

Run:

```bash
javac -encoding UTF-8 Ed25519PrehashDemo.java
java Ed25519PrehashDemo
```

**Expected stdout:**

```text
ph.valid=true
sameAsPureOfDigest=false
message.length=19
digest.length=64
signature.length=64
```

**Explanation:** `"Hello from RFC 8032"` consists of 19 ASCII characters, so in UTF-8 it is 19 bytes. SHA-512 produces a 64-byte digest. Ed25519ph still produces a 64-byte Ed25519 signature; having the same output length does **not** make it equivalent to signing the digest with pure Ed25519.

Both procedures can yield valid cryptographic signatures **for their respective modes and messages**, yet only the first matches the **Ed25519ph(original message)** contract. Comparing the two modes' signatures with `Arrays.equals` yields `false` in the example. For deterministic cryptographic properties, do not hardcode random signature byte values from one run as fixed output.

**Avoid double hashing:** once you use `new EdDSAParameterSpec(true)`, do not pass a digest into `update` unless your protocol genuinely intends to sign the digest **as a new message**. Those are two different goals.

## 8. Context Limit: At Most 255 **Bytes**, Not 255 Characters

`EdDSAParameterSpec(boolean, byte[])` permits context lengths from **0 to 255 bytes**, though modes and standard recommendations may attach different meanings to an empty context.

Example:

```java
byte[] shortContext =
        "invoice:v1".getBytes(StandardCharsets.UTF_8);

EdDSAParameterSpec ok =
        new EdDSAParameterSpec(false, shortContext);
```

This is a snippet assuming `StandardCharsets` and `EdDSAParameterSpec` imports. Meanwhile:

```java
byte[] tooLong = new byte[256];
new EdDSAParameterSpec(false, tooLong);
```

The constructor in the second snippet **throws `InvalidParameterException`** (unchecked) because it exceeds 255 bytes.

### Why Must Bytes Be Counted?

- Context is **bytes**; `context.length` is the byte count.
- If the source is a Java `String`, `text.length()` counts **UTF-16 code units**, not UTF-8 bytes.
- Non-ASCII characters can occupy **multiple bytes**; a context name appearing shorter than 255 characters can still exceed the limit.
- If the signing side uses UTF-8 while the verifying side uses another charset, differing context bytes cause verification to fail.

It is best to use contexts that are short domain codes in ASCII/UTF-8 with stable rules and versioning, such as `"myapp:invoice:v1"`. Do **not** use arbitrary user content or long descriptions as context without clear normalization and bounds.

### Defensive Copying

`EdDSAParameterSpec` copies the context passed at object creation, and `getContext()` returns a **copy**. Thus, mutating the original array **after** creating the parameters does not change the context inside the spec.

Create **`EdDsaSpecDemo.java`** to verify:

```java
import java.nio.charset.StandardCharsets;
import java.security.InvalidParameterException;
import java.security.spec.EdDSAParameterSpec;

public class EdDsaSpecDemo {
    public static void main(String[] args) {
        byte[] original = "v1".getBytes(StandardCharsets.UTF_8);
        EdDSAParameterSpec spec =
                new EdDSAParameterSpec(false, original);

        // Mutate original array after constructor has copied it.
        original[0] = 'X';
        String inside = new String(
                spec.getContext().orElseThrow(),
                StandardCharsets.UTF_8);
        System.out.println("storedContext=" + inside);

        // Copy returned by getter can be mutated without changing the spec.
        byte[] extracted = spec.getContext().orElseThrow();
        extracted[0] = 'Y';
        System.out.println("getterIsCopy="
                + (spec.getContext().orElseThrow()[0] == 'v'));

        System.out.println("pure.hasContext="
                + new EdDSAParameterSpec(false)
                        .getContext().isPresent());

        System.out.println("empty.hasContext="
                + new EdDSAParameterSpec(false, new byte[0])
                        .getContext().isPresent());

        System.out.println("prehash="
                + new EdDSAParameterSpec(true).isPrehash());

        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("longContext=accepted");
        } catch (InvalidParameterException ex) {
            System.out.println("longContext=rejected");
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 EdDsaSpecDemo.java
java EdDsaSpecDemo
```

Stdout:

```text
storedContext=v1
getterIsCopy=true
pure.hasContext=false
empty.hasContext=true
prehash=true
longContext=rejected
```

**Meaning:** the spec's context is configuration data belonging to the parameter object and cannot be silently mutated after mode selection. If you need to change context, create a new `EdDSAParameterSpec` and a new `Signature` instance.

## 9. What Must Signer and Verifier Agree On?

A verifier checking an EdDSA signature needs at least:

1. **Algorithm/curve:** `Ed25519`, not silently switched to `Ed448`.
2. **Mode:** pure, context mode, or prehash mode.
3. **Context:** presence/absence status and **exact bytes** if present; especially important for Ed25519ctx.
4. **Message bytes:** identical serialization, charset, and field ordering.
5. **Correct public key:** bound to a trusted subject, corresponding to the signing private key.
6. **Signature bytes:** intact and matching the protocol's encoding.

An example contract description:

```text
signatureProfile: ed25519ctx
curve: Ed25519
prehash: false
contextEncoding: UTF-8
context: myapp:invoice:v1
messageEncoding: canonical-binary-v1
signatureEncoding: raw-64-byte
trustedKeyId: issuer-2026-01
```

This is an **example contract description**, not a built-in Java-generated format. Proper data types, lengths, and bounds must be designed and validated.

**Note:** a transmission packet containing algorithm, context, key ID, and signature is not necessarily trustworthy. The verifier must enforce **profiles permitted by the system**. Allowing the sender to freely pick a weaker mode or context can break the application's domain-separation requirements. Metadata must be bound by protocol policy and, where appropriate, included in the signed message.

### Common Mismatch Pairs

| Signing side | Verifying side | Expected result |
| --- | --- | --- |
| Pure Ed25519 | Pure Ed25519, right message/key | `true` |
| Ed25519ctx context `A` | Ed25519ctx same `A`, right message/key | `true` |
| Ed25519ctx `A` | Ed25519ctx `B` | `false` |
| Ed25519ctx `A` | Pure Ed25519 | `false` |
| Ed25519ph | Ed25519ph, same context policy/message/key | `true` |
| Ed25519ph | Pure Ed25519 | `false` |
| Ed25519ph context `A` | Ed25519ph context `B` | `false` |
| Ed25519ctx **empty** context | Pure Ed25519 **absent** context | `false` |
| Ed25519ctx right context | Ed25519ctx with different message bytes | `false` |
| Ed25519ph right mode | Ed25519ph with public key from another pair | `false` |

The rows above assume **standard-valid signatures and well-formed inputs**. If a provider does not accept the mode/parameters or signature bytes are malformed, the API may throw an exception rather than returning `false`; that is a separate configuration/input error.

## 10. Ed25519 vs. Ed448: Same Parameter Class, Curve-Dependent Modes

`EdDSAParameterSpec` is designed for **EdDSA**, not only Ed25519. Per the Java API:

- `prehash=true` with Ed448 selects **Ed448ph**.
- `prehash=false` with Ed448 and a context selects the context-enabled Ed448 mode.
- `prehash=false` with Ed448 and no context supplied is non-prehash Ed448 under the corresponding default configuration.

However, Ed448 has its own domain separation rules in RFC 8032 and **Ed448's context mode should not be called "Ed25519ctx."** Key values and signature lengths also differ: Ed448 produces standard **114-byte** signatures.

Example selecting the right curve:

```java
KeyPairGenerator gen =
        KeyPairGenerator.getInstance("Ed448");
KeyPair keys = gen.generateKeyPair();

Signature signer = Signature.getInstance("Ed448");
signer.setParameter(new EdDSAParameterSpec(true));
signer.initSign(keys.getPrivate());
```

This is a snippet, not a standalone runnable program. It shows that the same `EdDSAParameterSpec(true)` means **prehash for the Ed448 curve** when the engine and key are Ed448.

**Do not** use an Ed25519 private key inside `Signature("Ed448")`; do not switch curves merely by changing context/prehash. Algorithm, parameters, and key type must all align.

## 11. API Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `verify(...) == false` | Wrong mode, context, message bytes, public key, or signature | Compare profile, message bytes, key ID, and `EdDSAParameterSpec` on both sides |
| `InvalidAlgorithmParameterException` on `setParameter` | Provider rejects parameter set or timing of parameter setting | Check provider support for RFC 8032 modes; set parameters before `init...` |
| `UnsupportedOperationException` in provider | Provider does not implement required parameter method/configuration | Choose a supporting provider under valid policy; do not assume all providers are identical |
| `InvalidParameterException` creating spec | Context longer than 255 bytes | Restrict context `byte[].length <= 255` |
| `NullPointerException` in two-parameter constructor | Passing `null` as context | To omit context, use `new EdDSAParameterSpec(prehash)` |
| `InvalidKeyException` | Private/public key incompatible with curve/provider | Use matching Ed25519 or Ed448 key pair and algorithm |
| `SignatureException` | Wrong engine state, malformed signature format, provider cannot process input | Check `initSign`/`initVerify`, `update`, and signature data |
| ctx signatures differ despite same message/key | Context bytes differ or charset changed | Use a single encoding standard and versioned domain string |
| Pure Ed25519 cannot verify `ctx(new byte[0])` signature | Absent context and empty context have **different modes** | Preserve the distinction between the two constructors |
| Ed25519ph does not match Ed25519(SHA-512(message)) | Prehash mode has dedicated **domain separation** | Use `EdDSAParameterSpec(true)` and pass the raw message |
| `getContext()` holds `Optional.empty()` | No context passed via one-parameter constructor | Do not reinterpret as an empty context array |
| Signing/verifying with mismatched curve algorithms | E.g., Ed25519 vs. Ed448 | Explicitly specify curve and validate key metadata |
| Using algorithm name `Ed25519ctx` and provider lacks it | Not a mandatory standard JCA name | Use `"Ed25519"` + `EdDSAParameterSpec(false, context)` |
| Recording context profile in metadata without checking it | Recipient picks wrong mode/context or sender manipulates it | Verifier must maintain an allowlist of permitted profiles and authenticate key source |
| Changing context after signing | Context participates in signature calculation | If a new context is needed, generate a **new signature** under the new mode |

### Distinguishing Invalid Signatures from Invalid Input/Config

- **`false` from `verify`:** the signature is invalid for the **exact (public key, message, mode, context)** tuple supplied.
- **Exception:** the algorithm/provider/key/parameter/state/data is erroneous or unsupported.

In a system processing signed requests, both outcomes must normally **reject the action** and log the reason at an appropriate level—never treat a failed verification as valid just to get through a workflow.

## 12. Security Considerations When Using Context/Prehash

### 12.1. Domain Separation Reduces Purpose Confusion, Not Replace Authorization

Context helps distinguish a "contract approval" signature from a "payment approval" signature. Yet the system still needs to:

- Verify which person/organization owns the public key.
- Check whether the signer has authority to perform the corresponding action.
- Confirm the message bytes include all fields needing protection.
- Check protocol version, expiration, and nonce/message ID if replay protection is needed.

Do not rely solely on context to replace all business checks.

### 12.2. Fixed and Versioned Context

A good policy:

```text
context = "myapp:payment:approval:v1"
message = canonicalized(serialized request)
```

This illustrates the concept of a stable domain. Both sides must be defined at the byte level. If the protocol later changes so that the mode or message structure differs, create a new profile/version instead of reusing an old context with ambiguous semantics.

### 12.3. Do Not Mix In Extra External Prehashing

There is no normal reason to compute SHA-512 manually and also enable `prehash=true` on the same **original message**. Let the provider perform RFC 8032 prehash. If the recipient uses a non-Java library, confirm that library supports **true Ed25519ph** and uses the same context rules; do not rely on similar-sounding names.

### 12.4. Signatures Do Not Encrypt Content

All three Ed25519 modes are **digital signatures**, not encryption. Context is typically public; the message may be public or confidential depending on the application, but a signature does not hide the message. Protect transmission and storage if the data is sensitive.

### 12.5. Key-Related Differences

Private keys must be kept secret. Public keys must be bound to a trusted entity. Choosing `ctx` or `ph` **does not fix a system** that accepts any public key supplied by the sender without verifying identity. To obtain security assurances, protect private keys and control public key trust alongside mode selection.

## 13. Integration Testing Checklist Between Two Systems

For cases where one system signs in Java and another system verifies in Java or another library:

1. **Lock down the profile** first: `Ed25519` / `Ed25519ctx` / `Ed25519ph`; if ctx or ph, context bytes must be declared and versioned.
2. **Lock down charset/serialization**: for text explicitly pick UTF-8; for structured data choose the protocol's canonical byte format.
3. **Lock down public key format**: e.g., X.509 SPKI versus raw public key per a specific standard; they are **not** the same byte string.
4. **Lock down signature format**: standard raw 64-byte Ed25519 signature, optionally Base64-encoded solely for transport.
5. **Align modes**: ensure both ends use the same prehash flag and context presence state.
6. **Test RFC 8032 standard vectors** for the exact mode/context/curve when implementing a new protocol or writing a library.
7. **Positive tests**: right key, right mode, right context, right message → `true`.
8. **Negative tests**: flip one byte of the message, change context, change mode, use a different key → must reject.
9. **Test empty vs. absent context** to catch bugs converting `Optional.empty()` into `new byte[0]`.
10. **Test in the real environment**: JDK/provider, security policies, and key storage systems. Never assume every provider supports the same set of modes just because `Signature.Ed25519` exists.

**Do not** use a protocol lacking defined context/curve to guess modes on the receiving side. Trying "pure, then ctx, then ph, and accepting whichever verifies" can undermine domain separation if the verifier bypasses protocol policy. Know and enforce the **permitted mode upfront**.

### Example Transport Contract Data

```text
protocolVersion: 1
signatureAlgorithm: Ed25519
signatureMode: Ed25519ctx
contextBytesUtf8: "myapp:invoice:v1"
keyId: "seller-key-2026"
messageSerialization: "canonical-v1"
signature: 64 raw bytes (or Base64 of 64 bytes)
```

This is solely an illustrative structure for design documentation. In production, field serialization must be determined by an explicit specification, rather than letting the sender choose an arbitrary algorithm/mode and asking the recipient to trust it. When signing a large payload, `update(byte[], off, len)` may be called multiple times, while **all bytes in the exact same order** still constitute a single message.

## 14. Practice Exercises with Answers

**Exercise 1.** With `Signature.getInstance("Ed25519")` and no `setParameter` call, what is the usual mode?

**Answer:** Pure Ed25519 per the default mode of a compatible Ed25519 provider. If an explicit profile is required, you can use `new EdDSAParameterSpec(false)` and verify provider acceptance; do not attach an unnecessary context.

**Exercise 2.** Are these two constructors equivalent for Ed25519?

```java
new EdDSAParameterSpec(false);
new EdDSAParameterSpec(false, new byte[0]);
```

**Answer:** No. The first line **does not provide a context**, selecting pure Ed25519; the second **provides an empty context**, selecting a context-bearing mode with different domain separation. For Ed25519ctx, RFC 8032 further recommends that context should be non-empty.

**Exercise 3.** If `new EdDSAParameterSpec(true, context)` is used with `Signature("Ed25519")`, is this Ed25519ctx or Ed25519ph?

**Answer:** **Ed25519ph** with context, because `prehash=true`. Supplying a context does not turn prehash off.

**Exercise 4.** Are contexts `"a"` and `"A"` (both UTF-8) the same context?

**Answer:** No. Contexts are compared by **bytes**; different letter case yields different bytes. Do not apply `toLowerCase` unless specified by the protocol.

**Exercise 5.** Is a 200-character Vietnamese context always valid under the 255 limit?

**Answer:** Impossible to tell from character count alone. Java limits context to **255 bytes**, and UTF-8-encoded Unicode characters can take multiple bytes each. You must check `contextBytes.length`.

**Exercise 6.** The signer enabled `prehash=true`. Should a SHA-512 digest be passed instead of the original message to `update`?

**Answer:** No, if the goal is Ed25519ph of the **original message**. The provider prehashes automatically; feeding a digest to `update` makes ph mode treat that digest as **a new message**.

**Exercise 7.** Can pure Ed25519 sign a SHA-512 digest and be treated as Ed25519ph?

**Answer:** No. Ed25519ph has different domain separation/`phflag` than pure mode. The program in section 7 demonstrates the signatures differ.

**Exercise 8.** Can Ed25519ctx with `context="payment:v1"` be verified using `context="payment:v2"` if the message/key are right?

**Answer:** No. Context bytes are part of the signature profile; changing context causes verification to fail.

**Exercise 9.** When is `new EdDSAParameterSpec(true)` used with `Signature("Ed448")`?

**Answer:** When selecting RFC 8032 **Ed448ph** mode, not Ed25519ph. The curve is determined by the engine/key; the spec selects prehash/context.

**Exercise 10.** What does `EdDSAParameterSpec(false, new byte[256])` do?

**Answer:** Throws `InvalidParameterException`, because the context exceeds **255 bytes**.

**Exercise 11.** Two signatures are both 64 bytes long. Can we conclude they share the same Ed25519 mode?

**Answer:** No. Ed25519, Ed25519ctx, and Ed25519ph all produce 64-byte signatures; mode/context metadata is required to verify properly.

**Exercise 12.** A verifier allows requests to choose any context and mode freely. Is relying solely on `verify==true` enough to ensure authorization in the right domain?

**Answer:** No. You must verify that the profile/mode/context is **permitted by policy**, check the trusted public key source, identity, and permission to perform the action. `verify == true` only proves cryptographic consistency under the chosen configuration.

### Knowledge Checklist

- [ ] I distinguish **pure Ed25519**, **Ed25519ctx**, and **Ed25519ph** per RFC 8032.
- [ ] I understand `EdDSAParameterSpec(prehash, context)` selects the mode, not the curve.
- [ ] I know an **absent** context differs from an **empty array** context in Ed25519.
- [ ] I know context is measured in bytes and limited to **255 bytes**.
- [ ] I know `EdDSAParameterSpec.getContext()` returns `Optional<byte[]>` and returns a copy of the bytes.
- [ ] I call `Signature.setParameter(spec)` before `initSign`/`initVerify`.
- [ ] I understand `prehash=true` instructs the provider to **perform prehash per RFC 8032**, not double SHA-512 manually.
- [ ] I do not confuse Ed25519ph with pure Ed25519 signing a digest.
- [ ] I ensure the verifier uses the **exact mode, context, public key, and message bytes**.
- [ ] I do not use context as a substitute for authentication, authorization, or replay protection.
- [ ] I do not infer mode from signature length (64 bytes).
- [ ] I know to verify parameter support on the actual provider.
- [ ] I can run the Java 17+ programs and explain the true/false outputs.

## 15. Official, Currently Applicable References

1. [Java SE 25 — `EdDSAParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): two constructors, prehash, present/absent context, 255-byte limit, and defensive copying. **API since Java 15**.
2. [Java SE 25 — `Signature`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `getInstance`, `setParameter(AlgorithmParameterSpec)`, `initSign`, `initVerify`, `update`, `sign`, `verify`.
3. [Java SE 25 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html): generating Ed25519/Ed448 key pairs as supported by providers.
4. [Java SE 25 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names `EdDSA`, `Ed25519`, and `Ed448` for JCA engines.
5. [Java SE 25 — Oracle Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): algorithms supplied by the `SunEC` provider in Oracle JDK.
6. [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032.html): `5.1 Ed25519ph, Ed25519ctx, Ed25519`; `7 Test Vectors`.
7. [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): introduction of EdDSA in Java 15 and standardization of Java APIs.

**Practical takeaway:** `Signature.getInstance("Ed25519")` selects the Ed25519 foundation; `EdDSAParameterSpec` specifies **prehash** and **context**. No context and no prehash is **pure Ed25519**; with context and no prehash is **Ed25519ctx**; enabling prehash is **Ed25519ph** (context optional by configuration). Signer and verifier must agree completely on **mode, context bytes, message bytes, and key**. An empty context is **not** identical to an absent context in pure Ed25519, and Ed25519ph is **not** equivalent to manually hashing the message and signing with pure Ed25519.
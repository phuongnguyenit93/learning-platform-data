# Avoiding Sharing a Mutable `Signature` Across Multiple Threads in Java

## 1. Why Is This a Security Issue, Not Just a Performance Optimization?

`java.security.Signature` is the Java Cryptography Architecture (JCA) API for **digital signing** with a private key and **signature verification** with a public key. It is a **mutable, stateful** object, because `initSign`, `initVerify`, `update`, `setParameter`, `sign`, and `verify` all mutate the same computation session.

When a web application or service processes multiple requests concurrently, a dangerous mistake is **reusing the same `Signature` instance across parallel requests**. The consequences can include:

- Bytes from one request getting appended to another request's signing stream.
- One thread reinitializing the key or switching from SIGN to VERIFY while another thread is mid-operation.
- Issuing a signature for a **different message** than the one business logic intended to authenticate.
- Failed verifications, `SignatureException`/provider errors, or intermittent bugs that are hard to reproduce.
- In multi-tenant setups, **cross-mixing data between transactions/identities**, causing security and business correctness failures.

**Default rule:** **each independent signing or verification operation should use its own dedicated `Signature` instance**, created/initialized/updated/finished entirely within the operation's scope. A key pair may be managed centrally per policy/provider, yet **never share a mutable `Signature` session** across tasks.

This lesson uses **Ed25519 and Ed448**, officially supported by Java since Java 15 under **JEP 339**, and `Signature` state-management rules remain valid in modern Java. The `Signature` API predates Java 15; **EdDSA** is the part tied to the Java 15 module. Similar principles apply to other modern JCA signatures when an application uses them.

## 2. What State Does `Signature` Actually Store?

Per Java SE documentation, each `Signature` session has three conceptual states:

| State | How Entered | Expected Operations |
| --- | --- | --- |
| **UNINITIALIZED** | Fresh `Signature.getInstance(...)` | Cannot yet `update` to sign/verify properly |
| **SIGN** | `initSign(PrivateKey)` | `update(...)` then `sign()` |
| **VERIFY** | `initVerify(PublicKey)` | `update(...)` then `verify(signatureBytes)` |

Signing pipeline:

~~~text
Signature.getInstance("Ed25519")
       │
       ▼
initSign(privateKey)     selects private key and SIGN mode
       │
       ▼
update(bytes1)
update(bytes2)          feeds data into the SAME signing session
       │
       ▼
sign()                  returns signature bytes over all updated data
       │
       ▼
returns to state after initSign (can be reused sequentially)
~~~

Verification pipeline:

~~~text
Signature.getInstance("Ed25519")
       │
       ▼
initVerify(publicKey)   selects public key and VERIFY mode
       │
       ▼
update(messageBytes)    feeds the exact message bytes to check
       │
       ▼
verify(signatureBytes)  true/false or exception depending on case
       │
       ▼
returns to state after initVerify (can be reused sequentially)
~~~

**Two crucial details:**

1. `update` **accumulates bytes** for the current signing/verification pass. Multiple `update` calls within the same session are valid **if they are consecutive parts of a single message**. It becomes a bug when those calls come from different requests without isolation.
2. `sign()` and `verify(...)` are specified to **reset the session back to the state after the corresponding initialization**, allowing **sequential** reuse with the same key. **Resetting after completion does not guarantee thread safety while two threads operate concurrently.**

This is the difference between **sequential reuse** and **concurrent sharing**: the former is supported by the API under certain conditions; the latter must never be assumed safe.

## 3. Race Condition: Bytes from Two Requests Get Mixed

Suppose a service holds a `Signature shared`:

~~~java
// SNIPPET ILLUSTRATING A FLAWED DESIGN, not a standalone program.
class BadSigner {
    private final Signature shared;

    BadSigner() throws GeneralSecurityException {
        shared = Signature.getInstance("Ed25519");
    }

    byte[] sign(PrivateKey key, byte[] data) throws GeneralSecurityException {
        shared.initSign(key);
        shared.update(data);
        return shared.sign();
    }
}
~~~

If one `BadSigner` instance is shared by a singleton service across Thread A and Thread B, the three calls inside `sign(...)` are **not an atomic transaction**.

An execution schedule can occur like this:

~~~text
Thread A                           Thread B
--------                           --------
shared.initSign(privateKey)
shared.update("message-A")
                                    shared.update("message-B")
shared.sign()
       │
       ▼
Signature covers "message-Amessage-B"
instead of only "message-A"
~~~

The concrete example in Section 9 reproduces this exact ordering in **a single thread** for easy verification. This is neither a benchmark nor a probabilistic test; it proves **logically** that simply interleaving two tasks' `update` calls causes the signing session to cover **unintentionally concatenated data**.

The same issue occurs when one task calls `initSign(keyB)` or `initVerify(pubB)` while another task is running. They are mutating **the same state**; key, mode, and accumulated data may no longer correspond to the request.

**Do not write a "spawn many threads and wait for a failure" test as sole proof:** a race might not trigger on a given machine or run, and exact behavior varies by scheduling/provider. **Absence of observed failure does not prove a shared design is correct.**

## 4. API Thread Safety vs. Atomicity of the Whole Operation

Java SE specifies `Signature` states, post-`sign/verify` reset behavior, and individual method contracts. **There is no general guarantee** that a single `Signature` instance can be called concurrently by multiple threads to sign independent messages.

Even if some provider had an internal lock so **each individual method call** did not corrupt data structures, the problem would still remain unsolved:

~~~text
initSign → update → [more update calls] → sign
~~~

The entire sequence above must belong to **the same request**. Method-level thread safety **does not turn the whole sequence into an atomic transaction**.

Distinguish clearly:

- **`Signature` instance:** carries computation session state; avoid concurrent sharing.
- **`KeyPair` / `PublicKey` / `PrivateKey`:** represent key material or handles; multiple operations may use the same key when permitted by the provider, security policy, and environment. That is **not** a reason to share a `Signature`.
- **Message byte array:** `byte[]` is **also mutable**. Do not let another thread mutate the array during `update`/signing/verification; create an immutable snapshot per the application's data management when needed.
- **Provider/HSM objects:** may have session quotas, concurrency rules, and other limits. Follow the provider's documentation; creating a separate `Signature` per call does not replace hardware-device concurrency control.

**Sharing public/private keys under an appropriate policy does not imply sharing a signing session.** Those are two separate design axes.

## 5. Right Pattern: One `Signature` per Operation

### 5.1. Ed25519 Signing Helper

~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.Signature;

static byte[] signEd25519(PrivateKey privateKey, byte[] message)
        throws GeneralSecurityException {
    Signature signer = Signature.getInstance("Ed25519");
    signer.initSign(privateKey);
    signer.update(message);
    return signer.sign();
}
~~~

This is an **illustrative member method snippet**, to be placed inside an appropriate class. Every call creates its own instance; the caller receives only the **signature byte array**, never an internal stateful object.

### 5.2. Ed25519 Verification Helper

~~~java
import java.security.GeneralSecurityException;
import java.security.PublicKey;
import java.security.Signature;

static boolean verifyEd25519(
        PublicKey publicKey, byte[] message, byte[] signatureBytes)
        throws GeneralSecurityException {
    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(publicKey);
    verifier.update(message);
    return verifier.verify(signatureBytes);
}
~~~

Both functions keep the entire session *lifecycle* inside a single call, preventing the `Signature` object from escaping where it might be used concurrently.

**Note:** `verify(...)` returns `false` when the signature mismatches, yet can also **throw `SignatureException`** if the signature is structurally malformed or the provider cannot process the input. Never collapse all provider operational failures into "invalid signature" without distinguishing and logging them.

### 5.3. Isolate by Request, Not Only by Thread

In a request-handling server, keep an organization such as:

~~~text
Request A ─→ sign(privateKey, bytesA) ─→ dedicated Signature A ─→ sigA
Request B ─→ sign(privateKey, bytesB) ─→ dedicated Signature B ─→ sigB
Request C ─→ verify(pubKey, bytesC, sigC) ─→ dedicated Signature C ─→ true/false
~~~

Tasks may execute on the same thread or different threads; ownership here belongs to **one operation**, independent of how a thread pool later reuses threads.

In asynchronous/`CompletableFuture`/reactive pipelines, **do not hold a shared `Signature` as a field and scatter `update` calls across multiple callbacks**. Either turn signing into a self-contained call or assign per-request owned state with strict coordination that forbids interleaved updates.

## 6. Sequential Reuse: Valid, Yet Different from Multi-Thread Sharing

The `Signature.sign()` documentation specifies that the object resets to the state after `initSign` once signing finishes. Similarly, `verify(...)` resets to the state after `initVerify`. For instance, one thread running sequentially:

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);

signer.update(messageA);
byte[] signatureA = signer.sign(); // ends session A

signer.update(messageB);
byte[] signatureB = signer.sign(); // ends session B
~~~

This is **illustrative code**, where `privateKey`, `messageA`, and `messageB` are known inputs. It is completely different from another thread updating `messageB` **before** session A calls `sign()`.

Similarly:

~~~java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);

verifier.update(messageA);
boolean aOK = verifier.verify(signatureA);

verifier.update(messageB);
boolean bOK = verifier.verify(signatureB);
~~~

This too should only be a **single-owner sequential** workflow; never hand `verifier` off to another thread mid-flight. If you must change keys, algorithms, or context, **initialize/configure for the exact operation** rather than relying on leftover state.

### Why Still Prefer a New Instance per Request?

- Easy to prove data never mixes across requests/tenants.
- Reduces logic bugs from forgetting `initSign/initVerify`, context setup, or `update` steps.
- Easier unit testing and provider swapping.
- Clear behavior when code later evolves from sequential to parallel.

Creating a new instance incurs provider initialization cost, yet **that is not sufficient reason to sacrifice signature correctness**. If optimization is needed, benchmark real performance, monitor provider/HSM pressure, and choose a controlled solution after proving safety.

## 7. Design Options and Risks

| Approach | Assessment | Notes |
| --- | --- | --- |
| **Create a new `Signature` per operation** | **Default recommendation** | Simple, state-isolated, easy to audit |
| **One instance per request** | Good if the request is the sole owner | Never pass that state across uncontrolled parallel flows |
| **One instance per thread via `ThreadLocal`** | Usable after profiling and under strict management | Thread pools reuse threads; must reset/reinit right key/params and `remove` per lifecycle |
| **Shared singleton with `synchronized`** | Safe only if locking the entire *init → update → sign/verify* | Creates a bottleneck, error-prone, risks leaking state |
| **Only `synchronized(update)`** | **Insufficient** | Operations from two requests can still interleave between `update` calls |
| **Only `synchronized(sign)`** | **Insufficient** | Data/key can still be altered before `sign` |
| **Clone `Signature` per thread** | Not a universal solution | `clone()` depends on provider and may be unsupported; still needs independent configuration |
| **Use one instance across threads because EdDSA is deterministic** | **Wrong** | Determinism describes output for identical key/message/mode, not thread safety |

### 7.1. If Forced to Use `synchronized`

You must lock across the **entire** session:

~~~java
// Illustrates a last-resort option, NOT the default pattern.
synchronized (sharedSignature) {
    sharedSignature.initSign(privateKey);
    sharedSignature.update(message);
    return sharedSignature.sign();
}
~~~

This snippet sits **inside a method returning `byte[]`**, not a complete program. Every code path touching `sharedSignature` must consistently use the exact same synchronization lock. If other code calls `setParameter`, `initVerify`, `update`, or `sign` **outside the same lock**, a race still exists. Furthermore, serializing signing under a lock eliminates worker-pool parallelism.

**Never synchronize individual methods separately** and assume the signing session is safe: the sequence of operations itself is the unit requiring protection.

### 7.2. `ThreadLocal` Is Not Always a Good Answer

`ThreadLocal<Signature>` creates one session per thread, yet thread pools can outlive requests. Common failure modes:

- Previous task used private key A, next task needs private key B and forgets `initSign(keyB)`.
- Previous task used Ed25519ctx context, next task needs pure mode and forgets proper reconfiguration.
- Thread pool is reused across tenants with stale configuration.
- Failing to call `ThreadLocal.remove()` at the right boundary retains unnecessary references.
- Async apps move one request across **multiple threads**; thread-local is not request-local.

Hence `ThreadLocal` should be viewed only as a **post-benchmark optimization**, paired with strict reset/reinit/cleanup policy and provider-specific testing.

## 8. Java 15+: EdDSA with Context/Prehash Needs State Isolation Even More

Java 15 introduced `EdDSAParameterSpec` to select RFC 8032 signing modes such as pure Ed25519, Ed25519ctx, or Ed25519ph. These parameters are **configuration of the `Signature`**, which also must not mix across requests.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;

byte[] context = "invoice:v1".getBytes(StandardCharsets.UTF_8);
Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(false, context));
signer.initSign(privateKey);
signer.update(message);
byte[] signed = signer.sign();
~~~

This is an **illustrative snippet**, assuming valid `privateKey` and `message`. The verifier must configure **the exact same mode and context bytes** on a **separate** `Signature`:

~~~java
Signature verifier = Signature.getInstance("Ed25519");
verifier.setParameter(new EdDSAParameterSpec(false, context));
verifier.initVerify(publicKey);
verifier.update(message);
boolean valid = verifier.verify(signed);
~~~

**Never coordinate configuration by mutating `setParameter` on a singleton** when requests need varying contexts; calls from another task can overwrite the active session's state.

Security-related notes:

- `Ed25519` uses signing keys; `Ed448` is also EdDSA with a different signature size. Pick the exact algorithm per protocol.
- **Pure**, **ctx**, and **ph** modes must agree between signer and verifier. Prehash must never be simulated by hashing externally and calling pure mode.
- **Deterministic EdDSA** does not mean a `Signature` can be shared across threads.
- Both message and context are processed as **bytes**; use consistent encoding/canonicalization rather than inferring from `String` rendering.
- Never log private keys, private seeds, or sensitive payloads to "debug races."

## 9. Complete Java Program with Concurrency Test and Failure Control

This example intentionally **does not rely on a nondeterministic race** to demonstrate failure: it constructs a deterministic interleaving on one thread showing that one `Signature` interleaved by two `update` calls signs the wrong target. It then submits **24 tasks on a four-thread pool**, each operation creating a fresh `Signature` while sharing the Ed25519 key pair to sign/verify. Finally, it demonstrates Ed448.

Save as **`SignatureThreadSafetyDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

public class SignatureThreadSafetyDemo {
    static byte[] sign(String algorithm, PrivateKey privateKey, byte[] data)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(privateKey);
        signer.update(data);
        return signer.sign();
    }

    static boolean verify(String algorithm, PublicKey publicKey,
                          byte[] data, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(publicKey);
        verifier.update(data);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        byte[] first = "message-A".getBytes(StandardCharsets.UTF_8);
        byte[] second = "message-B".getBytes(StandardCharsets.UTF_8);

        // WRONG simulation: request B updates the same Signature before A calls sign().
        Signature shared = Signature.getInstance("Ed25519");
        shared.initSign(pair.getPrivate());
        shared.update(first);   // Request A has started.
        shared.update(second);  // Request B interleaves before A signs.
        byte[] mixedSignature = shared.sign();

        byte[] combined = new byte[first.length + second.length];
        System.arraycopy(first, 0, combined, 0, first.length);
        System.arraycopy(second, 0, combined, first.length, second.length);

        System.out.println("mixedVerifiesFirst=" +
                verify("Ed25519", pair.getPublic(), first, mixedSignature));
        System.out.println("mixedVerifiesSecond=" +
                verify("Ed25519", pair.getPublic(), second, mixedSignature));
        System.out.println("mixedVerifiesConcatenation=" +
                verify("Ed25519", pair.getPublic(), combined, mixedSignature));

        // RIGHT: sequential reuse, non-interleaved, with the same key.
        Signature sequentialSigner = Signature.getInstance("Ed25519");
        sequentialSigner.initSign(pair.getPrivate());
        sequentialSigner.update(first);
        byte[] firstSignature = sequentialSigner.sign();
        sequentialSigner.update(second);
        byte[] secondSignature = sequentialSigner.sign();
        System.out.println("sequentialSignaturesValid=" +
                (verify("Ed25519", pair.getPublic(), first, firstSignature)
                 && verify("Ed25519", pair.getPublic(), second, secondSignature)));

        Signature sequentialVerifier = Signature.getInstance("Ed25519");
        sequentialVerifier.initVerify(pair.getPublic());
        sequentialVerifier.update(first);
        boolean firstValid = sequentialVerifier.verify(firstSignature);
        sequentialVerifier.update(second);
        boolean secondValid = sequentialVerifier.verify(secondSignature);
        System.out.println("sequentialVerifyReusable=" + (firstValid && secondValid));

        // RIGHT: concurrent tasks create their own Signature per operation.
        final int taskCount = 24;
        ExecutorService pool = Executors.newFixedThreadPool(4);
        List<Future<Boolean>> futures = new ArrayList<>();
        try {
            for (int id = 0; id < taskCount; id++) {
                final int requestId = id;
                futures.add(pool.submit(() -> {
                    byte[] request = ("request-" + requestId)
                            .getBytes(StandardCharsets.UTF_8);
                    byte[] signature = sign("Ed25519", pair.getPrivate(), request);
                    boolean valid = verify(
                            "Ed25519", pair.getPublic(), request, signature);
                    request[0] ^= 1;
                    boolean tamperedValid = verify(
                            "Ed25519", pair.getPublic(), request, signature);
                    return valid && !tamperedValid && signature.length == 64;
                }));
            }
            int passed = 0;
            for (Future<Boolean> future : futures) {
                if (future.get()) passed++;
            }
            System.out.println("concurrentTasks=" + taskCount);
            System.out.println("concurrentPassed=" + passed);
        } finally {
            pool.shutdown();
        }

        KeyPair ed448 = KeyPairGenerator.getInstance("Ed448").generateKeyPair();
        byte[] ed448Signature = sign("Ed448", ed448.getPrivate(), first);
        System.out.println("ed448SignatureBytes=" + ed448Signature.length);
        System.out.println("ed448Valid=" +
                verify("Ed448", ed448.getPublic(), first, ed448Signature));

        System.out.println("checks=" +
                (!verify("Ed25519", pair.getPublic(), first, mixedSignature)
                 && verify("Ed25519", pair.getPublic(), combined, mixedSignature)
                 && firstValid && secondValid
                 && verify("Ed25519", pair.getPublic(), first, firstSignature)
                 && verify("Ed25519", pair.getPublic(), second, secondSignature)
                 && ed448Signature.length == 114
                 && verify("Ed448", ed448.getPublic(), first, ed448Signature)));
    }
}
~~~

### Compile and Run

~~~bash
javac --release 17 -encoding UTF-8 SignatureThreadSafetyDemo.java
java SignatureThreadSafetyDemo
~~~

The program uses APIs available since Java 15, so it also compiles with `javac --release 15`. Verified with `--release 15` and `--release 17`, executing on JDK 24 with the JDK's EdDSA provider. **Actual output:**

~~~text
mixedVerifiesFirst=false
mixedVerifiesSecond=false
mixedVerifiesConcatenation=true
sequentialSignaturesValid=true
sequentialVerifyReusable=true
concurrentTasks=24
concurrentPassed=24
ed448SignatureBytes=114
ed448Valid=true
checks=true
~~~

### Analysis of Key Output

- `mixedVerifiesFirst=false`: signature "A" was contaminated with B's data, so it no longer matches message A.
- `mixedVerifiesSecond=false`: that signature does not match B alone either.
- `mixedVerifiesConcatenation=true`: the signature actually matches **A concatenated with B**. This is the clearest proof of interleaved `update` corruption, independent of JVM scheduling.
- `sequentialSignaturesValid=true`: **sequential** reuse with the same private key remains valid after `sign()` resets the session.
- `sequentialVerifyReusable=true`: likewise, `verify(...)` can be used sequentially on an initialized verifier object.
- `concurrentTasks=24` and `concurrentPassed=24`: independent concurrent operations succeed; each task creates its own `Signature` signer and `Signature` verifier.
- `ed448SignatureBytes=114`, `ed448Valid=true`: the same design pattern applies to Ed448. Ed25519 has a 64-byte raw signature.
- `checks=true`: the program cross-checks the primary signing/verification assertions.

This example **does not use fixed private keys**; key pairs are newly generated at runtime. Signature bytes vary with the key pair, so output prints only stable properties and boolean outcomes. In the example, request data is each task's own array, with no other thread mutating it.

**Scope of verification:** the 24-task test demonstrates the *illustrative setup* works properly on the cited provider/JDK; it does not prove every provider/HSM supports unlimited concurrent sessions. Application design must isolate state and respect provider documentation.

## 10. Handling Large Data: Multiple `update` Calls Are Right Within One Request

Do not confuse calling `Signature.update(...)` multiple times with a bug. For a large file, you can stream chunks **within the same dedicated operation**:

~~~java
// Illustrative snippet; path/privateKey are determined by the application.
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
try (var in = java.nio.file.Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n > 0) signer.update(buffer, 0, n);
    }
}
byte[] signature = signer.sign();
~~~

It is still the same session, so it is valid: chunk bytes preserve the exact order of **one file**. What must be avoided is another request concurrently calling `update` on `signer`.

When handling asynchronous streaming, two reliable options:

1. Ensure **one task controls the entire update sequence** and never expose `Signature` to parallel callbacks.
2. Or build an explicitly ordered byte collector/stream feeding into **one dedicated signer per message**.

Never take chunks from two different files and interleave updates into the same `Signature` unless **the message format genuinely specifies a combined payload and the verifier signs those exact bytes**.

## 11. Common Mistakes in Production Deployments

### 11.1. Singleton `Signature` in a Dependency Injection Container

~~~java
// WRONG in a concurrent service: mutable field shared by every request.
private final Signature signature = Signature.getInstance("Ed25519");
~~~

This is an **illustrative snippet inside a class**; aside from checked-exception handling on field initialization in real apps, the main flaw is that the **`Signature` lifetime matches the singleton service**, not the operation.

**Better practice:** a singleton service holds only configuration, identifiers, provider policy, and key access; inside each method call, create/initialize a fresh `Signature`.

### 11.2. Locking Only `sign`, Forgetting `update` and `initSign`

Even if `sign()` is called inside `synchronized`, `update` data can still interleave beforehand. You must protect the **entire pipeline** if choosing a shared instance.

### 11.3. Passing a `Signature` Across Thread-Pool Tasks

A `Future` or callback may run on another thread. If an entire `Signature` is shared across multiple callbacks without a single owner, requests easily lose control. **Never use thread names as signing transaction identifiers.**

### 11.4. Reusing a Verifier When Switching Public Keys

A verifier that called `initVerify(keyA)` remains configured for key A after `verify(...)`. If the next request needs key B, never simply call `update` and `verify` with signature B. Creating a fresh instance and calling `initVerify(keyB)` for request B avoids bugs.

### 11.5. Ignoring `EdDSAParameterSpec`

Even when two requests share the same Ed25519 private key, different contexts produce different signatures. Sharing an instance and interleaving `setParameter` calls can bind signatures to the wrong domain. **Each session should hold the complete algorithm, key, mode, context, and message bytes of that request.**

### 11.6. Mixing `String` and Bytes Without Specifying Encoding

Signatures check **bytes**. If request A encodes UTF-8 and request B alters normalization/canonical JSON, signatures may mismatch even when content looks identical. Explicitly define encoding, signed data format, and canonicalization version; this bug is independent of races and must also be tested.

### 11.7. Sharing `Signature` Concurrently Because Ed25519 Is "Deterministic"

Deterministic EdDSA means **same key + same message bytes + same variant/context → same signature**; it does not make a `Signature` instance immutable or thread-safe. Only rely on determinism for appropriate verification/troubleshooting.

### 11.8. Treating Every `verify=false` as a Race Bug

`verify=false` can stem from modified messages, wrong public keys, wrong contexts, wrong encoding, algorithm mismatch, or simply an invalid signature. **Do not diagnose a race from `false` alone.** Confirm session isolation, inspect input bytes, and check protocol components. Also never print private keys or secret data to logs while debugging.

## 12. Testing Multi-Threaded Designs and Observability

**Recommended test suite:**

| Test Group | Expectation |
| --- | --- |
| Sign/verify single request | Returns `true` with the matching public key |
| Modify one message byte | `verify` returns `false` (or provider format error handling) |
| Wrong public key | Does not verify successfully |
| Sign multiple requests **in parallel** | Each signature verifies only against its own request's data |
| Simulate interleaved `update` on a **shared instance** | Proves concatenated data can produce a signature for the wrong target |
| Sign then sign again **sequentially** | Valid when using proper reset/reinit |
| Verify then verify again **sequentially** | Valid with same key and each message updated separately |
| Switch algorithm, key, mode, context | No stale state leaks into the new operation |
| HSM/provider session limits | Queueing, backpressure, timeout, and error-handling policies in place |
| Multi-byte Unicode messages | Encoding and signed bytes are deterministic |

**Useful observability signals:** non-sensitive request ID, *non-secret* key ID, algorithm, mode/context ID, message byte count, error type/latency, provider name. Never store private seeds, sensitive payloads, or full signatures by default without an appropriate policy.

If a race is suspected, add **controlled** interleaving tests at the business layer (latch/barrier solely to establish ordering), yet **do not** write tests relying on a provider to produce corrupted output during a live race: Java SE makes no such guarantee and behavior can vary across machines.

## 13. Self-Check Questions

**Question 1.** Two tasks share one `Signature`, each sequentially calling `initSign → update → sign`. Is this safe if the tasks execute concurrently?  
**Answer:** **cannot be assumed safe**. Calls from the two tasks can interleave; the full sequence is not atomic.

**Question 2.** Can one `Signature` be used to sign multiple messages?  
**Answer:** **yes, sequentially and with proper state management**. `sign()` resets the session back to the state after `initSign`, after which you can `update` a new message. This **does not permit concurrent sharing**.

**Question 3.** Is adding `synchronized` around `sign()` alone sufficient?  
**Answer:** **no**. You must protect `initSign`, all `update` calls, configuration, and `sign` as **a single transaction**, if still sharing an instance.

**Question 4.** Does `ThreadLocal<Signature>` automatically prevent context leakage between two requests?  
**Answer:** **no**. Thread pools reuse threads; you must reinitialize/reset and handle all parameters/cleanup properly.

**Question 5.** Can an Ed25519 key pair be shared across parallel operations while creating a separate `Signature` per operation?  
**Answer:** **yes in environments/providers that support it**, which is the pattern used in the example. For specialized HSMs/providers, follow their concurrency policies.

**Question 6.** Why did the example print `mixedVerifiesConcatenation=true` while both A and B individually printed `false`?  
**Answer:** both `update` passes accumulated into **the same `Signature` before `sign` was called**, so the signature covers bytes `A||B`, not A or B alone.

## Official, Currently Applicable References

- **Oracle Java SE 26 — `java.security.Signature`**: UNINITIALIZED/SIGN/VERIFY states; `initSign`, `initVerify`, `update`, `sign`, `verify`, and reset after sign/verify. https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html
- **Oracle Java SE 25 — Security Developer's Guide**, `Signature` object state mechanism and signing/verification workflow: https://docs.oracle.com/en/java/javase/25/security/security-developer-guide.pdf
- **OpenJDK JEP 339 — EdDSA**, `Ed25519`/`Ed448` support introduced in Java 15: https://openjdk.org/jeps/339
- **Oracle Java SE 26 — `EdDSAParameterSpec`**, prehash/context configuration per RFC 8032: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html
- **Oracle Java SE 26 — `ExecutorService`**, parallel task execution patterns: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- **RFC 8032**, Ed25519/Ed448 specification, deterministic signatures, and context/prehash variants: https://www.rfc-editor.org/rfc/rfc8032

# Error Handling Without Bypassing Signature Verification in Java 15+

## 1. Goal: Fail Closed in Digital Signature Integration

In an application receiving signed messages, documents, or API requests, "no exception thrown" **is not enough to trust the data**. The application must accept cryptographic authenticity only after actually invoking the verifier, using a **trusted public key**, checking the **exact message bytes**, and receiving `Signature.verify(...) == true`.

Since Java 15, JCA officially supports EdDSA with `Ed25519` and `Ed448`. This lesson uses **Ed25519** as a concrete example on Java 17+, while the *fail-closed* rule applies broadly to digital signatures in general:

- **Valid signature:** the verifier returns `true`, and all remaining business conditions must still be checked.
- **Invalid signature:** `verify` returns `false` → **reject**.
- **Malformed signature/input data:** do not proceed as verified → **reject**.
- **Missing trusted public key or misconfiguration:** **reject**, and treat as a configuration incident.
- **Algorithm, provider, key, or signature-processing error:** **reject**, and report a technical error for investigation.

Most importantly: **every path that fails to prove a valid signature must deny authorization**. Never replace `verify=false` with `true` on an exception, never skip verification when a key is missing, and never enable a "bypass verification mode" in production.

## 2. Secure Processing Pipeline Model

An integrated signature-handling pipeline in Java should be separated into clear stages:

```text
External request:
  - payload (byte[] or exact byte representation)
  - signature (e.g., Base64)
  - keyId / protocol metadata if present
                |
                v
[1] Enforce size limits and required fields
                |-- error --------> REJECT: INVALID_INPUT
                v
[2] Select public key from TRUSTED store per policy
                |-- missing/err --> REJECT: CONFIG_ERROR
                v
[3] Decode signature matching exact encoding and structure
                |-- error --------> REJECT: INVALID_INPUT
                v
[4] Signature.initVerify + update + verify
                |-- false --------> REJECT: INVALID_SIGNATURE
                |-- exception ----> REJECT: VERIFICATION_ERROR
                v
          VALID (cryptographically)
                |
                v
[5] Check expiry, keyId, nonce, permissions, audience,
    replay protection, and business policy if applicable
                |-- failed -------> REJECT: POLICY_FAILURE
                v
        Allow business processing
```

**Important:** `VALID` at step 4 means the signature matches the **chosen public key** and **the exact bytes fed to the verifier**; it does not mean the sender holds every privilege. Only after step 5 succeeds should transactions execute, state mutate, or access be granted.

### 2.1. Three failure categories to separate

| Category | Examples | Security outcome | Operational handling |
| --- | --- | --- | --- |
| **Invalid input or signature** | Bad Base64, wrong length, `verify=false` | Reject | Return invalid input/signature response per API contract |
| **No trusted configuration** | Key ID absent from trusted registry, trusted key not loaded, expired key | Reject | Check configuration, key lifecycle, rotation, deployment |
| **Technical verification error** | Algorithm missing from provider, `InvalidKeyException`, `SignatureException` | Reject | Log internally with controls, alert/investigate, never ignore |

Client-facing error responses can be tailored to the protocol, yet **never alter the security decision**: unless verification succeeds and business conditions pass, the request is never approved.

## 3. Understanding the `java.security.Signature` Contract

The `Signature` class follows a standard sequence:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(trustedPublicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
```

This is a **snippet inside a method** with appropriate imports, variables, and `GeneralSecurityException` handling. It has three outcomes to distinguish:

1. `valid == true`: signature verified successfully for the algorithm, key, and message bytes used.
2. `valid == false`: signature did not verify (a cryptographic domain outcome, **not an exception**).
3. A security exception such as `NoSuchAlgorithmException`, `InvalidKeyException`, or `SignatureException`: **verification could not complete successfully**; reject and classify the error.

Per the Java API specification, `Signature.verify(byte[])` returns `boolean` and **may throw `SignatureException`** if the signature is improperly encoded, the engine is uninitialized, or the provider cannot process the data. Therefore, claiming "a bad signature always returns `false`" is **incorrect**. Corrupted input may return `false` or throw an exception depending on the flaw and provider; **both must be rejected**.

`Signature` is stateful. If reusing an instance, strictly obey `initVerify`, `update`, `verify`; for cleaner auditing, create a separate instance per verification. Never share a single `Signature` instance across concurrent threads without explicit synchronization.

## 4. Designing Explicit Outcome Statuses

Instead of returning a bare `boolean` for every failure, services should distinguish states clearly:

| Status | Meaning | Permitted to accept? |
| --- | --- | --- |
| `VALID` | Verifier returned `true` | **Yes**, subject to business policy checks |
| `INVALID_SIGNATURE` | `verify` returned `false` | **No** |
| `INVALID_INPUT` | Missing/unreadable payload or signature, bad encoding, size limit exceeded | **No** |
| `CONFIG_ERROR` | No trusted public key or missing policy/key mapping | **No** |
| `VERIFICATION_ERROR` | JCA could not complete verification due to algorithm/key/provider/engine error | **No** |

These statuses support metrics, alerting, and remediation workflows. **Never turn an internal error into `VALID` just to make the system "more fault-tolerant".** Availability and authentication correctness are separate concerns; in security systems, *fail closed* takes precedence over letting unverified requests through.

A simple, testable rule:

```java
boolean accepted() {
    return status == Status.VALID;
}
```

This is an illustrative method on a status-holding class; the full example in Section 6 defines `enum Status` and `record Result`.

## 5. Which Inputs Must Be Controlled?

### 5.1. Payload must be the exact signed byte sequence

Digital signatures verify **bytes**, not the "approximate meaning" of a Java object. For example, two strings:

```text
payment:100:v1
payment:100:v1\n
```

differ by a trailing newline byte; if the signer signs the first and the verifier verifies the second, the signature no longer matches.

With JSON, differences in property order, whitespace, escaping, Unicode normalization, or number formatting produce different bytes. If the protocol signs the **raw HTTP body**, preserve the exact bytes prior to any content-altering serialization/deserialization. If the protocol signs **canonical JSON**, both sides must agree on and execute the exact defined canonicalization procedure. Never use `object.toString()` as a substitute for signed bytes.

### 5.2. Base64 signatures must be decoded properly

Many protocols transmit signatures in Base64 or Base64URL. In Java:

```java
byte[] signatureBytes = Base64.getDecoder().decode(signatureBase64);
```

`Base64.getDecoder()` uses the standard Base64 alphabet; `Base64.getUrlDecoder()` handles the URL-safe variant. **Never try multiple decoders in sequence and accept whichever succeeds** when the protocol specifies a single format.

When input is not valid Base64, the decoder throws `IllegalArgumentException`. That is an **input data error**, never evidence of validity. Never ignore the exception and pass an empty array or `null` to the verifier.

### 5.3. Enforce size limits before decoding

Network-facing applications should enforce **payload and signature size limits at the API boundary** before allocating large buffers or parsing. The Section 6 example uses 1 MiB for payloads and up to 128 characters for Base64 signatures. Those numbers are merely **example policy**, not universal JCA limits: choose production bounds based on protocol specification, upload limits, and system capacity.

For **RFC 8032 Ed25519**, standard signatures are **64 bytes**; the example checks length after Base64 decoding. For **Ed448**, standard signatures are **114 bytes**. Never copy an `== 64` check to Ed448, ECDSA, or RSA: their encodings and signature lengths differ.

### 5.4. Public keys must come from a trusted source

Never take an arbitrary `PublicKey` sent in the request itself and declare the request "authenticated": a sender can generate their own key pair, self-sign, and attach their public key to pass the cryptographic check. That proves only that **the sender holds the corresponding private key**, not that the key belongs to an authorized identity.

The demo generates key pairs locally for test convenience. **In production**, obtain public keys from a verified registry/keystore/certificate, map `keyId` to trusted keys, and check key rotation state and protocol constraints. A client-sent `keyId` must serve only as a **lookup hint in a trusted key store**, never authorization to import arbitrary public keys.

## 6. Complete Java 17+ Program: Fail-Closed Ed25519 Verification

This program intentionally separates **five statuses** and proves that only `VALID` is accepted. It generates a test Ed25519 signature, then exercises wrong signatures, modified messages, bad encodings, missing keys, wrong key types, and oversized inputs.

Create **`SignatureFailClosedDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Arrays;
import java.util.Base64;

public class SignatureFailClosedDemo {
    private static final int MAX_MESSAGE_BYTES = 1_048_576;
    private static final int MAX_SIGNATURE_TEXT_CHARS = 128;

    enum Status {
        VALID, INVALID_SIGNATURE, INVALID_INPUT, CONFIG_ERROR, VERIFICATION_ERROR
    }

    record Result(Status status) {
        boolean accepted() {
            return status == Status.VALID;
        }
    }

    static Result verify(byte[] message, String signatureBase64, PublicKey trustedKey) {
        if (trustedKey == null) {
            return new Result(Status.CONFIG_ERROR);
        }
        if (message == null || signatureBase64 == null || signatureBase64.isBlank()) {
            return new Result(Status.INVALID_INPUT);
        }
        if (message.length > MAX_MESSAGE_BYTES
                || signatureBase64.length() > MAX_SIGNATURE_TEXT_CHARS) {
            return new Result(Status.INVALID_INPUT);
        }

        byte[] signatureBytes;
        try {
            signatureBytes = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            return new Result(Status.INVALID_INPUT);
        }
        if (signatureBytes.length != 64) {
            return new Result(Status.INVALID_INPUT);
        }

        try {
            Signature verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(trustedKey);
            verifier.update(message);
            return new Result(verifier.verify(signatureBytes)
                    ? Status.VALID : Status.INVALID_SIGNATURE);
        } catch (GeneralSecurityException ex) {
            return new Result(Status.VERIFICATION_ERROR);
        }
    }

    static void show(String label, Result result) {
        System.out.println(label + "=" + result.status()
                + " accepted=" + result.accepted());
    }

    public static void main(String[] args) throws GeneralSecurityException {
        KeyPair keys = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        KeyPair otherKeys = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        KeyPair wrongCurve = KeyPairGenerator.getInstance("Ed448").generateKeyPair();

        byte[] message = "payment:100:v1".getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keys.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();
        String base64Signature = Base64.getEncoder().encodeToString(signature);

        show("valid", verify(message, base64Signature, keys.getPublic()));
        show("changedMessage", verify("payment:999:v1".getBytes(StandardCharsets.UTF_8),
                base64Signature, keys.getPublic()));
        show("wrongPublicKey", verify(message, base64Signature, otherKeys.getPublic()));
        show("malformedBase64", verify(message, "***bad***", keys.getPublic()));
        show("shortSignature", verify(message,
                Base64.getEncoder().encodeToString(Arrays.copyOf(signature, 10)),
                keys.getPublic()));
        show("missingMessage", verify(null, base64Signature, keys.getPublic()));
        show("missingTrustedKey", verify(message, base64Signature, null));
        show("wrongKeyType", verify(message, base64Signature, wrongCurve.getPublic()));
        show("oversizedMessage", verify(new byte[MAX_MESSAGE_BYTES + 1],
                base64Signature, keys.getPublic()));
        show("oversizedSignatureText", verify(message,
                "A".repeat(MAX_SIGNATURE_TEXT_CHARS + 1), keys.getPublic()));
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac --release 17 SignatureFailClosedDemo.java
java SignatureFailClosedDemo
```

**Exact stdout**, compiled with `--release 17` and verified on JDK 24:

```text
valid=VALID accepted=true
changedMessage=INVALID_SIGNATURE accepted=false
wrongPublicKey=INVALID_SIGNATURE accepted=false
malformedBase64=INVALID_INPUT accepted=false
shortSignature=INVALID_INPUT accepted=false
missingMessage=INVALID_INPUT accepted=false
missingTrustedKey=CONFIG_ERROR accepted=false
wrongKeyType=VERIFICATION_ERROR accepted=false
oversizedMessage=INVALID_INPUT accepted=false
oversizedSignatureText=INVALID_INPUT accepted=false
```

### 6.1. Explanation of results

1. **`valid=VALID`**: the signature was created by the private key matching the demo's trusted public key, and the verifier received the exact message bytes.
2. **`changedMessage=INVALID_SIGNATURE`**: changing characters in the payment payload invalidates the signature.
3. **`wrongPublicKey=INVALID_SIGNATURE`**: using another Ed25519 public key fails verification.
4. **`malformedBase64=INVALID_INPUT`**: the decoder rejects `***bad***`.
5. **`shortSignature=INVALID_INPUT`**: decoded bytes are only 10 bytes instead of Ed25519's 64 bytes.
6. **`missingMessage=INVALID_INPUT`**: `null` represents missing input, distinct from a valid empty message when permitted by the protocol.
7. **`missingTrustedKey=CONFIG_ERROR`**: no trusted key is available, so the system strictly refuses to proceed.
8. **`wrongKeyType=VERIFICATION_ERROR`**: passing an Ed448 key to an Ed25519 verifier raises a JCA key error, which is classified and rejected.
9. **`oversizedMessage`** and **`oversizedSignatureText`**: the application rejects inputs exceeding limits before decoding or verifying, matching the example bounds.

**Key invariant to verify in code:** `accepted()` returns `true` exclusively for `VALID`. Every error branch returns a status **other than** `VALID`. There is no hidden fallback returning `true` when an error occurs.

In production, add **internal logs/metrics** for `CONFIG_ERROR` and `VERIFICATION_ERROR`: the demo demonstrates status classification only, without printing stack traces or sensitive data. If a real provider classifies a corrupted signature with `SignatureException` instead of `false`, the program still **rejects** it; the specific failure status may vary while the security principle remains unchanged.

## 7. Distinguishing `verify(false)`, Invalid Inputs, and JCA Exceptions

| Situation | Java API behavior | Safe handling |
| --- | --- | --- |
| Valid signature | `Signature.verify(bytes)` returns `true` | Mark signature valid; continue policy checks |
| Invalid signature | `verify` returns `false` | Reject; never allow bypass |
| Malformed Base64 | `Base64.Decoder.decode` throws `IllegalArgumentException` | Reject input |
| Malformed signature bytes | `verify` may return `false` or throw `SignatureException` | Reject in both cases |
| Incompatible public key | `initVerify` may throw `InvalidKeyException` | Reject and check configuration |
| Algorithm unsupported by provider | `getInstance` throws `NoSuchAlgorithmException` | Reject and alert deployment issue |
| Engine unable to process | `SignatureException` | Reject; internal log/alert |
| Trusted key absent | Do not invoke verification with `null` | Reject and investigate key registry issue |

For finer-grained error mapping, catch `InvalidKeyException`, `NoSuchAlgorithmException`, and `SignatureException` individually to emit meaningful internal error codes. Even **with separate `catch` blocks, never turn any exception branch into verification success**.

`GeneralSecurityException` is the base class for many recoverable/reportable errors at JCA boundaries. The example catches it to map to `VERIFICATION_ERROR` without bypassing the security decision. It does **not** catch `RuntimeException` or `Error`; production code needs separate request error and infrastructure handling, never a `catch (Throwable)` that defaults to acceptance.

## 8. Dangerous Anti-Patterns: Strictly Avoid

### 8.1. "Catch and allow"

```java
// WRONG: Never do this.
try {
    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(key);
    verifier.update(message);
    return verifier.verify(signature);
} catch (GeneralSecurityException ex) {
    return true; // VULNERABILITY: every verification error turns into acceptance.
}
```

This is a **counter-example**: variables are assumed and the block belongs inside a method. The core bug is `return true` in the error branch, defeating the entire purpose of digital signatures.

### 8.2. "No key means skip verification"

```java
// WRONG: Never do this.
if (trustedKey == null) {
    return true;
}
```

A missing trusted key is a **configuration or policy failure**, never a signal to skip verification. During key rotation, the system must pick a key **still allowed by policy** from the registry, or reject when no valid key exists.

### 8.3. "If verify fails, disable checks"

```text
verify=false -> try arbitrary key from request -> allow
verify throws -> log warning only -> execute transaction
signature missing -> treat as authenticated=true
unknown algorithm -> automatically fall back to unsigned mode
```

All of the above are **fail-open** behaviors and must never exist in paths handling requests that require signatures.

When a protocol permits multiple algorithms or overlapping keys during rotation, define explicit **allowlists and policies**. Never let the verifier probe weaker algorithms or keys just to find a way to "succeed".

## 9. Managing Algorithms, `keyId`, and EdDSA Variants

### 9.1. Fix algorithms by policy

In the demo, the application explicitly selects:

```java
Signature verifier = Signature.getInstance("Ed25519");
```

This is appropriate when the protocol specifies Ed25519. Never take an arbitrary `algorithm` string from a request and pass it straight to `Signature.getInstance(algorithm)` without an allowlist; doing so risks *algorithm confusion* or makes verification depend on untrusted input.

If the system genuinely supports both Ed25519 and Ed448, declare an **algorithm allowlist**, bind each registered key to its own algorithm, and select the verifier by policy. Standard Ed25519 signatures are 64 bytes; standard Ed448 signatures are 114 bytes; never apply a single length check across all algorithms.

### 9.2. Context and prehash must match the protocol

EdDSA includes variants such as **pure Ed25519**, **Ed25519ctx**, **Ed25519ph**, **Ed448**, and **Ed448ph**. Java provides `EdDSAParameterSpec` to configure `prehash` and `context` when required by the protocol:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(trustedKey);
verifier.setParameter(
        new java.security.spec.EdDSAParameterSpec(false, contextBytes));
verifier.update(messageBytes);
boolean verified = verifier.verify(signatureBytes);
```

This illustrates **context-mode usage** (requiring proper variables, imports, and exception handling), not the default configuration for all Ed25519 signatures. `contextBytes` must come from a **trusted protocol definition**; never "try all contexts" or toggle prehash when verification fails. If the protocol uses pure Ed25519, never enable `ctx` or `ph` to "work around an error".

**Note:** when the protocol defines a specific mode, both signer and verifier must follow the exact same rule. Never hash the message externally and call it Ed25519ph; RFC 8032 prehash must be performed properly via the matching parameter and implementation.

### 9.3. Key rotation must not become a bypass

During key rollover, a `keyId` may refer either to an older key still inside its acceptance window or to the new key. Policy must specify clearly:

- The lifecycle status and validity bounds of each trusted public key.
- The algorithm bound to the key and its permitted scope (tenant, service, audience, transaction type).
- Handling when `keyId` does not exist: **reject**, never accept an arbitrary client-supplied key.
- Which metadata must reside inside the **signed content** to prevent moving a valid signature into an unintended context.

Do not equate "previously trusted" with "currently authorized to verify this request".

## 10. Error Classification at the API and Operational Layers

A service can respond differently to callers while remaining fail closed:

| Internal status | External behavior (illustrative) | Internal behavior |
| --- | --- | --- |
| `INVALID_INPUT` | Input/signature error per protocol, typically 4xx | Increment input error counter, apply rate limits |
| `INVALID_SIGNATURE` | Authentication failure response, typically 4xx | Optionally record signature failure metrics |
| `CONFIG_ERROR` | Do not execute action; report service unable to verify if appropriate | Alert configuration, key registry, and on-call |
| `VERIFICATION_ERROR` | Do not execute action; generic verification failure | Record JCA/provider error and investigate |
| `VALID` | Proceed to authorization, expiry, replay, and business checks | Record verification outcome with safe audit data |

Exact HTTP status codes depend on your API contract and threat model; the table above **does not** mandate that every `INVALID_SIGNATURE` must be 401 or 403. Never expose provider details, stack traces, or private key information to clients. Also avoid overly specific error messages that help attackers probe the key registry.

**Safe logging:**

- Include event code, timestamp, correlation ID, validated key identifier, selected algorithm, status, and latency.
- Never log private keys, seeds, raw signatures, or confidential payload contents just for debugging.
- For `CONFIG_ERROR` and `VERIFICATION_ERROR`, write exception details to access-controlled internal logs and trigger alerts while still rejecting the request.
- Tracking failure metrics helps catch provider issues after JDK upgrades, misconfigurations, tampered data, and API abuse.

**Controlled retries:** infrastructure errors may be retried at the operational layer when allowed by policy, yet **never execute signature-protected business actions while awaiting retry**. A successful retry must actually run verification and reach `VALID`, never assuming success because a prior attempt errored.

## 11. A Valid Signature Is Not Enough: Replay Protection and Business Binding

A signature can be valid while **the request is no longer permitted**. For example, an attacker captures a valid payment request and replays it later. If the system checks only the signature without checking uniqueness/freshness, a validly signed message can still be replayed.

For protocols requiring anti-replay, consider enforcing:

- **Time window:** `issuedAt`, `expiresAt`, or an appropriate timestamp (included inside the signed data).
- **Nonce or event ID:** unique identifier recorded to reject duplicates.
- **Audience, tenant, resource, operation:** ensure the message was signed for the intended service and purpose.
- **Authorization:** is the principal bound to this public key permitted to perform that action?
- **Metadata integrity:** security-relevant metadata must be inside the signed content or cryptographically bound by the protocol.

**Execution order:** read and bound inputs → resolve trusted key → verify signature → enforce anti-replay/authorization policies → execute business logic. Unverified input data must never trigger sensitive side effects.

An endpoint may pass cryptographic verification as `VALID` yet fail at the **authorization** layer because the request expired, was already processed, or lacks permissions. That is not a `Signature.verify` failure; keep those two layers distinct rather than collapsing them into an ambiguous result.

## 12. Automated Tests for Mandatory Rejection Paths

A minimum test suite for signature-verification middleware should cover:

| Test case | Expected result |
| --- | --- |
| Valid payload, signature, trusted key | Verifies as `VALID` |
| Modify 1 payload byte | Not accepted |
| Wrong public key | Not accepted |
| Invalid Base64 data | `INVALID_INPUT`, not accepted |
| Truncated signature | `INVALID_INPUT` or matching rejection |
| Right-length but wrong signature | `INVALID_SIGNATURE` or verify failure, not accepted |
| Missing signature payload | `INVALID_INPUT`, not accepted |
| Missing trusted public key | `CONFIG_ERROR`, not accepted |
| Wrong key algorithm/curve | `VERIFICATION_ERROR` or matching key error, not accepted |
| Algorithm unsupported by runtime | Rejected with internal alert |
| Protocol context/prehash mismatch | Verification fails, no fallback |
| Input exceeds size limits | Rejected before heavy resource allocation |
| Cryptographically valid but expired/replayed | Rejected by policy/authorization |

**Crucially:** negative tests must assert that **no side effect occurred** (no balance update, no order persisted, no permission granted) when verification fails. Asserting only "an exception was thrown" is insufficient if downstream code still executes the transaction.

Include integration tests using keys/documents from external systems and official RFC 8032 test vectors to confirm compatibility of encodings, keys, signatures, and EdDSA variants. Avoid testing solely with key pairs generated inside the same process if cross-implementation interoperability is a goal.

## 13. Common Programming Mistakes

1. **`catch (Exception) { return true; }`:** turns failures into acceptance; strictly avoid.
2. **Skipping `verify(...)` when a request lacks a signature:** unauthenticated data must be rejected.
3. **Accepting an arbitrary public key from the request:** verifies self-signed attacker messages; require a trusted registry/chain.
4. **Using a request-supplied algorithm without an allowlist:** introduces algorithm confusion and downgrade risks.
5. **Hardcoding a 64-byte length check for all algorithms:** breaks on Ed448 (114 bytes) and many other signature schemes.
6. **Hashing or re-serializing payloads contrary to the protocol:** verifier receives different bytes from the signer.
7. **Trying multiple decoders, keys, or modes sequentially when verification fails:** masks protocol errors; select strictly by trusted policy.
8. **Ignoring `SignatureException` and continuing:** an exception means verification did not succeed.
9. **Confusing `VALID` with "authorized to transact":** still check permissions, expiration, and nonce/replay.
10. **Exposing stack traces or private-key bytes in responses/logs:** leaks technical details and secrets; log safely.
11. **Relying on expired keys for backward compatibility:** rotation policies must enforce clear windows and scopes.
12. **Treating missing keys or providers as "temporarily acceptable":** fail closed and alert, never bypass via an easily abused config flag.

## 14. Production Readiness Checklist

- [ ] Public keys come solely from a policy-checked trusted registry, keystore, or certificate chain.
- [ ] Signature algorithm and variant are selected from a protocol allowlist, never freely from the request.
- [ ] Message bytes match the exact signed content; UTF-8/canonicalization rules are agreed upon where needed.
- [ ] Signatures are decoded strictly per the specified protocol format without ignoring Base64 errors.
- [ ] Request and signature size limits are enforced prior to expensive processing.
- [ ] **Both** `verify=false` and JCA exceptions result in rejection.
- [ ] Any status other than `VALID` prevents all side effects.
- [ ] Missing/expired keys or provider failures create no bypass path.
- [ ] If using Ed25519ctx/ph or Ed448, mode/context and signature lengths match the protocol.
- [ ] Expiry, nonce/replay, audience, scope, and authorization checks run after verification.
- [ ] Internal logs/alerts suffice for investigation without leaking private keys, secret payloads, or technical internals to clients.
- [ ] Automated negative tests exist and are verified against the production JDK/provider.

**Conclusion:** secure signature integration takes more than calling `Signature.verify`. It requires a **fail-closed** pipeline with clear error classification, trusted keys, intact bytes, and authorization policy checks. Only `Signature.verify(...) == true` with valid inputs, allowed algorithms, and trusted public keys allows **proceeding** to business checks—never treat exceptions or configuration errors as reasons to skip verification.

## Official Documentation and Current Standards

- [Oracle Java SE 27 — Signature](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html): `initVerify`, `update`, `verify`, boolean return value, and `SignatureException`.
- [Oracle Java SE 27 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html): generating public/private key pairs for digital signatures.
- [Oracle Java SE 27 — Base64.Decoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Base64.Decoder.html): Base64 decoding and `IllegalArgumentException` on invalid input.
- [Oracle Java SE 27 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): JCA architecture, providers, `Signature`, `KeyStore`, and keys.
- [OpenJDK JEP 339 — EdDSA in Java 15](https://openjdk.org/jeps/339): Ed25519/Ed448 officially supported since Java 15.
- [RFC 8032 — EdDSA](https://www.rfc-editor.org/rfc/rfc8032): Ed25519, Ed448, 64/114-byte signatures, and test vectors.

This lesson uses only security principles and APIs still applicable in modern Java, without legacy techniques or expired preview features.
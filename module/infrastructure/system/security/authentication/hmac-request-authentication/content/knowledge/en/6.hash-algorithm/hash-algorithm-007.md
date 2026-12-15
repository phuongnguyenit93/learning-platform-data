# Provider Support: Checking Hash and HMAC Algorithms in Java

> **Chapter:** Hash algorithm  
> **Lesson:** Provider support  
> **Context:** Designing HTTP request authentication with **HMAC** and a shared secret. Both parties build a canonical request from method, URI, headers, and/or body per a signing contract. This lesson focuses on: **in a real Java environment, which providers support SHA-256 and HmacSHA256, how providers are selected, and how to catch configuration errors before serving traffic?**

## 1. What Does Provider Support Mean?

Java features an extensible cryptographic architecture called **Java Cryptography Architecture (JCA)**. Applications typically use standard APIs such as:

- `java.security.MessageDigest`: computes an **unkeyed hash**, e.g., SHA-256 of raw HTTP body bytes.
- `javax.crypto.Mac`: computes a **keyed Message Authentication Code**, e.g., HMAC-SHA256 over the byte sequence to sign.
- `java.security.Security`: queries providers registered in the runtime environment.
- `java.security.Provider`: describes a provider supplying implementations of cryptographic services/algorithms.

A **provider** supplies the actual implementation of an algorithm for JCA/JCE APIs. Your application calls `MessageDigest.getInstance("SHA-256")`, and a concrete provider executes the hash. Likewise, `Mac.getInstance("HmacSHA256")` obtains a MAC implementation supplied by a provider.

**Support** should not be read merely as "the algorithm name appears in docs." Distinguish four levels:

1. **API support:** Java exposes `MessageDigest` and `Mac` APIs to request computations.
2. **Algorithm registration:** a provider has registered `MessageDigest.SHA-256` or `Mac.HmacSHA256`.
3. **Operational support:** the provider actually allows instantiating the engine, initializing it with the appropriate key/parameters, and computing results in the current runtime configuration.
4. **Policy/compliance support:** the algorithm, key, mode, and provider are permitted by environmental policy, such as FIPS configuration if enforced by the organization.

A provider may **advertise** an algorithm yet reject a specific key type or fail when security policies are unmet. Therefore, you must both **discover** registrations and **exercise real operations**.

## 2. Distinguishing `MessageDigest` Support from `Mac` Support

HMAC-SHA256 uses SHA-256 internally, yet the two JCA services have **different names and purposes**.

| Task | Service type | Standard algorithm name | Required API | Input / output |
| --- | --- | --- | --- | --- |
| Hash raw body | `MessageDigest` | `SHA-256` | `MessageDigest.getInstance("SHA-256")` | Body bytes → 32-byte digest. |
| Compute HMAC over signing input | `Mac` | `HmacSHA256` | `Mac.getInstance("HmacSHA256")` | Secret bytes + signing bytes → 32-byte tag. |
| Verify HMAC signature | `Mac` | `HmacSHA256` | `Mac.init(key)`, `Mac.doFinal(...)` | Compute expected tag and compare against received tag. |
| Encode tag for header | Not a hash/MAC service | Base64URL / hex | `java.util.Base64` or `HexFormat` | Tag bytes → text on the wire. |

**Do not conflate `SHA-256` with `HmacSHA256`.** A provider supporting `MessageDigest/SHA-256` does not necessarily register `Mac/HmacSHA256`. They can even come from **two separate providers**. Never infer "SHA-256 is available, so HMAC will surely work" and skip checking MAC support.

Java's standard algorithm names are specific conventions. Use exact `SHA-256` for `MessageDigest` and `HmacSHA256` for `Mac`. Variants like `HMAC-SHA256`, `SHA256`, or vendor-added aliases may **not be registered consistently**; rely on aliases only after verifying them in the target deployment environment.

### Hash vs. HMAC Security Semantics

```text
bodyDigest  = SHA-256(rawBodyBytes)
tag         = HMAC-SHA256(sharedSecretBytes, bytesToSign)

bytesToSign = canonical request and metadata per signing contract,
              which may include bodyDigest and critical HTTP fields.
```

`bodyDigest` is an **unkeyed** byte fingerprint: anyone with the body can recompute it. `tag` uses the secret to authenticate **the exact signed bytes**. HMAC does not encrypt the HTTP body and does not prevent replay on its own; HTTPS/TLS, signed timestamps/nonces, and post-auth authorization are still required.

## 3. How Does the Runtime Select a Provider?

Java applications commonly write:

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
Mac mac = Mac.getInstance("HmacSHA256");
```

When no provider is specified, JCA/JCE searches for a matching implementation across the **effective registered provider list and priority rules of the runtime**. Registered providers, preference order, JDK/distribution, security policies, and startup flags all affect which provider is chosen.

Never assume every JVM uses a specifically named provider like `SUN` or `SunJCE`. Those names belong to certain distributions/configurations; other environments, especially those with hardware security modules (HSM) or FIPS mode, can differ.

```mermaid
flowchart TD
    A["App calls getInstance(algorithm)"] --> B["JCA/JCE checks effective provider configuration"]
    B --> C{"Provider supports service + algorithm?"}
    C -->|No| X["NoSuchAlgorithmException"]
    C -->|Yes| D["Create engine instance"]
    D --> E{"Key / parameters / policy valid?"}
    E -->|No| F["Init / provider / policy error"]
    E -->|Yes| G["Compute digest or MAC"]
    G --> H["Verify result via known-answer test"]
```

**Special behavior of `Mac`:** some JCE implementations **defer final provider selection until `init(key)`** so they can pick an implementation accepting the supplied key type. Thus, to log the actual provider used, read `mac.getProvider()` **after calling `mac.init(key)`**. Calling `getProvider()` too early in some runtimes can even alter provider resolution.

## 4. APIs for Discovering Provider Support

| API | Meaning | Limitations to know |
| --- | --- | --- |
| `Security.getProviders()` | Lists registered providers in runtime preference order. | Does not prove a specific algorithm works with your application's keys. |
| `Security.getAlgorithms("MessageDigest")` | Lists advertised digest algorithm names. | Discovery only; does not replace executing a real calculation. |
| `Security.getAlgorithms("Mac")` | Lists advertised MAC names. | Name list does not indicate which key/parameter types are accepted. |
| `provider.getService("MessageDigest", "SHA-256")` | Checks whether the provider registers the digest service. | Provider may still be restricted by runtime config/policy. |
| `provider.getService("Mac", "HmacSHA256")` | Checks registration of the MAC service. | Must call `init(secret)` and compute a real HMAC to verify operation. |
| `MessageDigest.getInstance("SHA-256")` | Obtains default digest engine. | Can throw `NoSuchAlgorithmException`. |
| `Mac.getInstance("HmacSHA256")` | Obtains default MAC engine. | Having an instance isn't enough; must still call `init(key)`. |
| `getInstance(algorithm, provider)` | Pins a provider by name or `Provider` object. | Provider must be present and support the algorithm; reduces portability. |
| `engine.getProvider()` | Returns the provider bound to an instance. | For `Mac`, inspect after `init(key)` to see the actually chosen provider. |

Example querying algorithm names:

```java
import java.security.Security;
import java.util.Set;

Set<String> digests = Security.getAlgorithms("MessageDigest");
Set<String> macs = Security.getAlgorithms("Mac");

System.out.println("MessageDigest algorithms: " + digests);
System.out.println("Mac algorithms: " + macs);
```

This snippet is for **diagnostics**, not a sole gate for "deployment ready." Lists can be long and contain algorithms disallowed by security policy; **never automatically pick the first algorithm** supported by the runtime.

## 5. Java 17+ Program to Verify Real Provider Support

The standalone program below uses only the Java standard library. It:

1. Lists providers registering `SHA-256` (MessageDigest) and `HmacSHA256` (Mac).
2. Computes SHA-256 on ASCII string `abc` and checks against the standard value.
3. Initializes HmacSHA256 with a **test-only** key and computes the published RFC 4231 test vector.
4. Prints each engine's actual provider **after MAC initialization**.
5. Fails if an algorithm is missing, initialization fails, or outputs mismatch.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.Provider;
import java.security.Security;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class JcaProviderSupportProbe {
    private static final HexFormat HEX = HexFormat.of();

    private JcaProviderSupportProbe() {}

    public static void main(String[] args) throws GeneralSecurityException {
        System.out.println("Providers advertising required algorithms:");
        for (Provider p : Security.getProviders()) {
            boolean sha256 = p.getService("MessageDigest", "SHA-256") != null;
            boolean hmacSha256 = p.getService("Mac", "HmacSHA256") != null;
            if (sha256 || hmacSha256) {
                System.out.printf(
                    "  %s (version %s): SHA-256=%s, HmacSHA256=%s%n",
                    p.getName(), p.getVersionStr(), sha256, hmacSha256
                );
            }
        }

        // Known-answer test: SHA-256("abc").
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] hash = digest.digest(
                "abc".getBytes(StandardCharsets.US_ASCII));
        String actualHash = HEX.formatHex(hash);
        String expectedHash =
                "ba7816bf8f01cfea414140de5dae2223" +
                "b00361a396177a9cb410ff61f20015ad";
        if (!expectedHash.equals(actualHash)) {
            throw new IllegalStateException("SHA-256 known-answer test failed");
        }

        // RFC 4231, test case 1: key = 20 bytes of 0x0b,
        // message = ASCII "Hi There". Public test vector only.
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
        String actualTag = HEX.formatHex(mac.doFinal(
                "Hi There".getBytes(StandardCharsets.US_ASCII)));
        String expectedTag =
                "b0344c61d8db38535ca8afceaf0bf12b" +
                "881dc200c9833da726e9376c2e32cff7";
        if (!expectedTag.equals(actualTag)) {
            throw new IllegalStateException(
                    "HmacSHA256 known-answer test failed");
        }

        System.out.println("SHA-256 provider: "
                + digest.getProvider().getName());
        System.out.println("HmacSHA256 provider: "
                + mac.getProvider().getName());
        System.out.println("PASS: algorithms available and test vectors match");
    }
}
```

How to run on Java 17+ once saved to the corresponding class file:

```bash
javac JcaProviderSupportProbe.java
java JcaProviderSupportProbe
```

**Interpreting results:**

- `PASS` printed: both chosen engines passed both known-answer tests. This confirms the algorithms **fundamentally work** for those tests; it does not replace HTTP/gateway integration tests.
- `NoSuchAlgorithmException`: current runtime configuration cannot find a matching implementation for the requested name and service.
- `InvalidKeyException` or init error: provider rejects the key or initialization conditions used.
- `IllegalStateException` on comparison: output mismatched the test vector; do not serve HMAC traffic until investigated.
- `ProviderException` or environment-dependent failure: provider encountered issues in runtime config, HSM device, or security policy.

**Never use the example's `testKey` as a real secret.** This test uses a fixed public key solely to prove algorithm computation. Production keys need high entropy, explicit scope, and dedicated lifecycle management.

### Why Checking Registration Is Not Enough

A provider may return `getService("Mac", "HmacSHA256") != null`, yet reject `init` with your application's key type due to policy or hardware restrictions. Conversely, a provider may need specific configuration/registration before JCA selects it. Test on **the exact artifact/JDK/container/config intended for production** using realistic key types, while avoiding secret exposure.

## 6. When Should You Pin a Provider?

There are two ways to resolve a provider:

```java
// Runtime-configured resolution: portable across environments.
Mac defaultMac = Mac.getInstance("HmacSHA256");

// Explicit pinning: providerName comes from trusted config,
// NEVER from an algorithm header sent by an HTTP client.
String providerName = configuredProviderName;
Provider selected = Security.getProvider(providerName);
if (selected == null) {
    throw new IllegalStateException(
            "Configured provider not installed: " + providerName);
}
Mac pinnedMac = Mac.getInstance("HmacSHA256", selected);
```

This snippet assumes `configuredProviderName` comes from validated application config; it illustrates the pattern rather than forming a standalone program. If the pinned provider **does not exist** or **does not support HmacSHA256**, fail with a configuration error. **Never silently fall back to an arbitrary provider** when system policy mandates an approved provider.

| Strategy | Pros | Trade-offs / conditions |
| --- | --- | --- |
| **Do not pin provider** | Portable code across many JDKs. | Must track and audit actual runtime provider; retest on every runtime change. |
| **Pin provider via trusted config** | Enforces exact implementation per operational/compliance policy. | Provider must be installed, registered, and support the key/algorithm; environment changes need config updates. |
| **Use dedicated HSM/KMS provider** | Keeps raw key material inaccessible and meets hardware compliance. | Keys may be non-exportable handles; raw-byte `SecretKeySpec` may fail; test real `init` behavior. |

In multi-environment applications, **do not hardcode a specific JDK's provider name** unless technically required. Conversely, when provider control is required, **do not leave selection unpinned** or silently switch providers on failure without explicit operational approval.

### HMAC and Digest Can Use Different Providers

For example, `MessageDigest.getInstance("SHA-256")` might resolve to provider X while `Mac.getInstance("HmacSHA256")` resolves to provider Y. This is not automatically a bug: the two services operate independently. What matters is that both compute the right algorithm, accept keys/bytes per contract, and comply with policy.

**HMAC-SHA256 output must be byte-identical** given the same secret, signing input, and compliant algorithm implementation regardless of provider. When client and server produce differing tags, inspect **canonical request bytes, key material, encoding, signed headers, and body digest** before blaming the provider.

## 7. Common Provider Errors in HTTP Request Authentication

| Symptom | Common cause | Check / resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException: HmacSHA256` | MAC service not registered or restricted in runtime. | Check `Security.getAlgorithms("Mac")`, provider list, and active security properties; probe `Mac.getInstance(...)`. |
| `NoSuchAlgorithmException: SHA-256` | Required digest service unavailable. | Check runtime, `MessageDigest` providers, and exact algorithm name. |
| `NoSuchProviderException` when pinning a provider | Configured provider name absent from provider list. | Verify actual provider name, registration config, and container image. |
| `InvalidKeyException` at `mac.init(key)` | Wrong key format/type/length, provider requires special key object, or policy rejects it. | Check key from registry/secret store and provider compatibility. |
| `InvalidAlgorithmParameterException` (when using parameterized overload) | Parameters unsupported by algorithm/provider. | Pass only contract- and provider-supported parameters; standard HmacSHA256 typically requires none. |
| `IllegalStateException` on `update` or `doFinal` | `Mac` not initialized or misused lifecycle state. | Initialize with the proper key before feeding signing input. |
| Tags differ across two JVMs | Different signing bytes, key decoding, canonicalization, body encoding, or mismatched config/algorithm. | Compare component bytes using **non-sensitive** fixtures; run known-answer tests and check active providers. |
| Fails only in staging/production | Differing JDK image, security properties, HSM, FIPS mode, or key type. | Run probe on exact target image/runtime, verify providers, and test real key types. |
| HMAC passes in unit tests but fails through gateway | Gateway rewrites URI/query/headers/body; signing contract mismatch. | Test across real ingress path; lock down signing/verification point and protected bytes. |
| Requests with new key fail after rotation | Registry selects wrong secret, server caches stale key, or provider rejects new key type. | Verify `keyId → secretRef`, key status, `mac.init(newKey)`, and provider support. |
| Intermittent failures under concurrency | Sharing one mutable `Mac` across threads/requests, interleaving `update/doFinal/reset`. | Use a dedicated initialized `Mac` **per computation** or strict thread ownership. |

**Never "fix" `NoSuchAlgorithmException` by switching to SHA-1, MD5, or signing fewer fields.** That alters protocol security and weakens guarantees. Fix the runtime/provider setup or intentionally design an **approved new signing contract version**.

## 8. How Provider Support Interacts with the Signing Contract

Distinguish **Java algorithm names** from **HTTP protocol labels**:

- **Java names:** `"SHA-256"` for `MessageDigest`, `"HmacSHA256"` for `Mac`.
- **Example protocol label:** `HMAC-SHA256/v1` identifying a signing contract between client and server.
- **Body digest on wire/canonical request:** typically hex or Base64 SHA-256 per agreed rules.
- **HMAC tag on wire:** typically Base64URL/hex, decoded back to bytes before comparison.

Illustrative signing contract:

```text
bodyDigest = HEX_LOWER(SHA256(rawBodyBytes))
canonicalRequest =
    UPPERCASE(method) + "\n"
    + canonicalPath + "\n"
    + canonicalQuery + "\n"
    + canonicalSignedHeaders + "\n"
    + signedHeaderNames + "\n"
    + bodyDigest
stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest
tagBytes = HMAC_SHA256(secretBytes, UTF8(stringToSign))
signatureHeader = "v1=" + BASE64URL_NO_PADDING(tagBytes)
```

This is a **teaching structure**, not a complete canonicalization specification for every URI. Before deployment, specify path/query encoding, duplicate query/headers, whitespace, charset, LF handling, and empty bodies.

```mermaid
flowchart LR
    A["HTTP request: method, URI, headers, body"] --> B["Canonicalization per signing contract"]
    A --> D["MessageDigest / SHA-256 provider"]
    D --> E["32-byte body digest"]
    B --> F["Canonical request"]
    E --> F
    F --> G["String-to-sign bytes"]
    K["Shared secret by keyId"] --> H["Mac / HmacSHA256 provider"]
    G --> H
    H --> I["32-byte HMAC tag"]
    I --> J["Encode tag, send/verify X-Signature"]
```

Bugs in `canonicalPath` or `canonicalQuery` **cannot be fixed by the provider**. Providers only process **the bytes handed to them**. HMAC authenticates only fields included in the signing input; omitting the tenant query or amount body lets signatures remain valid despite tampering in those fields.

### Server Verification: The Provider Is One Step Among Many

1. **Receive and bound request:** validate syntax, size, version, key ID, timestamp/nonce, and signature format.
2. **Trusted credential lookup:** fetch key ID, secret or key handle, principal, status, validity window, and permitted algorithm version.
3. **Time freshness:** verify signed timestamp lies inside the freshness window.
4. **Reconstruct canonical request:** hash raw body with `MessageDigest` and normalize HTTP parts per contract.
5. **Compute expected tag:** initialize `Mac` with the credential's secret/key, compute HMAC over signing input, and compare tag bytes in a timing-safe manner such as `MessageDigest.isEqual`.
6. **Replay protection:** only after valid HMAC verification, record `(keyId, nonce)` in a shared nonce store atomically with a TTL covering the validity window.
7. **Authorization:** establish the principal from the verified credential and check permissions on endpoint, tenant, and resource; a valid signature **does not grant access automatically**.

**Provider support** handles only the hash/MAC computation in steps 4 and 5. It **does not handle** credential policies, key rotation, timestamps, nonces, proxies/gateways, or authorization.

## 9. Relationship Between Provider, Key Material, and Rotation

An HMAC key is typically provisioned as **32 random bytes** from a CSPRNG for HMAC-SHA256. The client receives the secret over a secure channel; the server links `keyId` to a principal and secret reference. Never transmit the shared secret in requests.

When using standard providers with accessible key bytes, Java constructs:

```java
SecretKeySpec key = new SecretKeySpec(sharedSecretBytes, "HmacSHA256");
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(key);
byte[] expectedTag = mac.doFinal(bytesToSign);
```

With HSM/KMS providers, `sharedSecretBytes` may **never exist in application memory**. Instead, the provider returns a specialized `SecretKey`/handle, and the application initializes `Mac` through that provider's supported interface. `SecretKeySpec` working on one provider does not guarantee it works on every provider.

**Rotation must select the right key before computing MAC:**

```text
X-Key-Id: merchant-42-k1  -> credential k1 -> key k1 (possibly VERIFY_ONLY)
X-Key-Id: merchant-42-k2  -> credential k2 -> key k2 (ACTIVE)
```

- Server checks credential status and validity; revoked/expired keys must be rejected even if the HMAC matches the old key.
- Every verification needs `mac.init(selectedKey)` or a fresh `Mac` initialized with the right key. `mac.reset()` **retains the previous key** and never switches k1 to k2.
- When upgrading providers or changing key types (e.g., raw byte keys to HSM handles), test initialization and MAC calculation before shifting traffic.
- When key compromise is suspected, revoke/rotate and investigate; swapping providers does not make a leaked secret safe again.

## 10. FIPS Environments and Security Compliance Requirements

Some systems permit only approved providers/devices and cryptographic algorithms. In those environments, **provider support** also encompasses operational and compliance constraints:

| Question | Why verify? |
| --- | --- |
| Which provider/version/module is approved? | The algorithm name "HmacSHA256" alone does not prove compliance with a given standard. |
| Is the provider running in the required **mode**? | A module being capable of compliant operation does not mean every configuration mode qualifies. |
| Are HMAC keys generated and used along approved paths? | Raw keys in application memory vs. HSM handles may carry distinct compliance rules. |
| Does the provider support identical services and key types in test/staging/production? | Runtime differences can cause `getInstance` or `init` failures. |
| Does upgrading the provider or JDK alter selection policy? | Rerun probes and integration tests after image/runtime changes. |

**Never claim "FIPS compliant" merely because `Security.getProvider(...)` returns a recognized provider name or HmacSHA256 runs without errors.** Verify certification scope against the exact module version, configuration/mode, algorithms, and key-management architecture.

## 11. Testing Provider Support Before Enabling HMAC Auth

Test across **unit**, **startup/smoke**, and **HTTP integration through the gateway**. Use public test vectors for algorithm checks and dedicated test credentials for authentication lifecycle tests.

| # | Test | Expected result |
| --- | --- | --- |
| 1 | `MessageDigest.getInstance("SHA-256")` on target runtime. | Engine available; computes `SHA-256("abc")` accurately. |
| 2 | `Mac.getInstance("HmacSHA256")` and `init(testKey)`. | Engine accepts key and matches RFC 4231 test vector. |
| 3 | Enumerate providers via `Security.getProviders()` and `getService(...)`. | Know which providers register digest/MAC; never equate "registered" with "usable." |
| 4 | Inspect actual provider via `getProvider()` after `mac.init`. | Matches configured policy/provider. |
| 5 | Configure a nonexistent provider. | System surfaces configuration error and **never silently falls back** when pinning is required. |
| 6 | Request an algorithm unsupported by the provider. | `NoSuchAlgorithmException` handled cleanly; never drops to a weaker algorithm. |
| 7 | Initialize `Mac` with a key type rejected by the provider. | Reports init error cleanly; never marks request authenticated. |
| 8 | Same secret and signing bytes across two valid providers. | HMAC-SHA256 tags are **byte-identical**. |
| 9 | Alter one body byte while keeping old tag. | Body digest and signing input change; verification fails. |
| 10 | Alter method, canonical URI, signed header, or timestamp/nonce. | HMAC fails when field is covered by signing contract. |
| 11 | Replay identical request with an already-used nonce. | Replay store rejects even though provider computes valid HMAC. |
| 12 | Two instances simultaneously receive the same nonce. | At most one request passes atomic nonce claim. |
| 13 | Rotate from k1 to k2, then revoke k1. | k2 succeeds; k1 is rejected even with valid tag under old key. |
| 14 | Route through gateway rewriting path/query or body representation. | Both sides agree on signed bytes; mismatches are never ignored. |
| 15 | Gateway receives spoofed principal header from the Internet. | Header stripped/overwritten from verified auth; backend blocks bypass. |
| 16 | Client A's signature is valid yet targets client B's resource. | Authentication may pass; **authorization denies**. |
| 17 | Update JDK distribution, container image, or FIPS/HSM config. | Re-run discovery, known-answer tests, key-type init, and integration tests. |
| 18 | Provider fails during request verification. | Fail closed: reject requests when MAC cannot be reliably verified. |

### Diagnostic Guide When Two Environments Yield Different Signatures

Before switching providers, use a fixture containing no production secrets and compare step by step:

```text
1. Signing contract version / approved algorithm
2. Key bytes or key handle for the test credential
3. Normalized HTTP method
4. Raw path, canonical path, and canonical query
5. Signed header list + values
6. Raw body bytes and SHA-256 body digest
7. UTF-8 bytes of string-to-sign, LF/CRLF, delimiters
8. Raw HmacSHA256 tag bytes before encoding
9. Base64URL/hex on the wire
10. Active provider and key type initialized at runtime
```

If SHA-256 and HmacSHA256 known-answer tests pass yet HTTP signatures diverge, the root cause almost always lies in **inputs, keys, signing contract, or HTTP transformations**, not providers legally producing different HMAC-SHA256 results.

## 12. Self-Check Questions

**Question 1.** Does a provider supporting `MessageDigest/SHA-256` guarantee `Mac/HmacSHA256` works?

*Answer:* No. They are distinct service types. You must check registration and exercise `Mac.getInstance("HmacSHA256")`, `init(key)`, and `doFinal(...)` on the target runtime.

**Question 2.** Why inspect `mac.getProvider()` after `init(key)`?

*Answer:* Some JCE implementations delay provider selection until the key is known. Reading it early may misrepresent the post-init provider or influence selection.

**Question 3.** Why is `Security.getAlgorithms("Mac")` insufficient to prove production readiness?

*Answer:* It returns advertised algorithm names. It does not prove the provider accepts your key type, initializes successfully, computes exact tags, or meets operational policy.

**Question 4.** Can an application fall back to `HmacSHA1` when the runtime lacks `HmacSHA256`?

*Answer:* Never automatically. That changes the algorithm/signing contract and can weaken security. Fix environment/provider configuration or design a controlled new protocol version.

**Question 5.** If the provider and HMAC are correct yet a request reusing an old nonce is processed, where is the bug?

*Answer:* In **replay prevention**, not provider support. You need signed timestamps and nonces, freshness checks, and an atomic nonce store with an adequate TTL.

**Question 6.** When a client sends `X-Algorithm: SHA1`, should the server use the header-specified algorithm?

*Answer:* No. The server must enforce the accepted algorithm/version per credential and signing contract; untrusted client headers cannot override cryptographic policy.

**Question 7.** With the same secret and signing input, two providers output different HMAC-SHA256 tags—is that normal?

*Answer:* No. Under a compliant algorithm implementation, tag bytes must be identical. Inspect test vectors, key bytes, signing input/encoding, key types, and provider configuration before drawing conclusions.

**Question 8.** When rotating to key k2, is calling `Mac.reset()` enough to switch to k2?

*Answer:* No. `reset()` keeps the initialized key; you must select the right credential and call `init(k2)` or instantiate a new `Mac` for that verification.

**Question 9.** Does using a provider marketed as "FIPS" automatically make the whole HMAC auth system compliant?

*Answer:* No. You must still verify the module version/scope/operating mode, key management, algorithms, and actual usage against the applicable policy.

---

## References for Implementation

- [Oracle Java SE 17 – `Security`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Security.html): methods for discovering providers and algorithms.
- [Oracle Java SE 17 – `Provider`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Provider.html): service/algorithm registration model.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): initialization and digest computation.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): initialization, `getProvider`, `update`, `doFinal`, and `reset`.
- [Oracle Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html): standard service and algorithm names.
- [RFC 4231 – HMAC-SHA-224, HMAC-SHA-256, HMAC-SHA-384, HMAC-SHA-512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): test vectors verifying HMAC-SHA256 implementations.

**Key takeaway:** `Provider support` is the **actual capability of the JVM** to supply and operate `MessageDigest/SHA-256` and `Mac/HmacSHA256` under the required keys, policies, and deployment environment. Checking registration is only the first step; **you must test initialization and known-answer test vectors**, verify runtime providers/keys, and test signatures across canonical requests, timestamps/nonces, key rotation, proxies/gateways, and authorization. The provider performs the cryptography; **the signing contract and trust boundaries** determine whether the overall system authenticates HTTP requests securely.

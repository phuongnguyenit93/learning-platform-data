# NoSuchAlgorithmException in the JCA Mac API

## 1. Problem to Understand

In the Java Cryptography Architecture (JCA), `javax.crypto.Mac` generates a **Message Authentication Code (MAC)**, commonly used to compute HMAC-SHA256 for HTTP request authentication. Client and server hold a shared secret and agree on how to construct a canonical request from method, URI, headers, and body; the client computes the HMAC, and the server recomputes and compares it.

When initializing:

```java
Mac mac = Mac.getInstance("HmacSHA256");
```

JCA must locate a **security provider** supplying an implementation of the `HmacSHA256` algorithm for the `Mac` engine. If no suitable implementation is found, `getInstance` throws **`java.security.NoSuchAlgorithmException`**. This is a **cryptographic algorithm availability** error in the Java runtime, completely distinct from a client sending an invalid HMAC signature.

This lesson belongs to the **JCA Mac API** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` and focuses on diagnosing and handling this exception safely. After this lesson, you should be able to determine whether an error stems from the algorithm name, provider, or environment; distinguish it from `InvalidKeyException` and signature mismatches; and design **fail-fast startup and fail-closed request handling**, including across gateways and multi-instance deployments.

## 2. JCA and the Origin of NoSuchAlgorithmException

JCA organizes cryptographic capabilities into two roles:

- **Engine class:** `Mac` defines the API for working with MACs, such as `getInstance`, `init`, `update`, and `doFinal`.
- **Security provider:** implements one or more algorithms for engines. For example, one provider may supply `Mac/HmacSHA256` while another does not.

```mermaid
flowchart TD
    A["Mac.getInstance('HmacSHA256')"] --> B["JCA searches registered providers"]
    B --> C{"Implementation for Mac/HmacSHA256 found?"}
    C -- "No" --> D["NoSuchAlgorithmException"]
    C -- "Yes" --> E["Instantiate Mac"]
    E --> F["mac.init(secretKey)"]
    F --> G{"Key valid for provider?"}
    G -- "No" --> H["InvalidKeyException"]
    G -- "Yes" --> I["update / doFinal -> MAC bytes"]
```

In many mainstream JDKs, `HmacSHA256` is included out of the box. Still, the list of available providers and algorithms **depends on the runtime, security configuration, selected provider, and deployment environment**. Never treat “works on a developer laptop” as proof that a production image or container will also work.

### Three Overloads to Distinguish

| Call | Implementation Search Scope | Errors to Watch |
| --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | Searches across registered providers | `NoSuchAlgorithmException` if no implementation is found |
| `Mac.getInstance("HmacSHA256", "ProviderName")` | Only the named provider | `NoSuchProviderException` if provider does not exist; `NoSuchAlgorithmException` if provider exists but lacks the algorithm |
| `Mac.getInstance("HmacSHA256", providerObject)` | Only the passed provider object | `NoSuchAlgorithmException` if algorithm unsupported; `IllegalArgumentException` if provider object is null |

Pinning a provider may be mandatory when integrating an HSM or specific compliance environments. However, if that pinned provider lacks `HmacSHA256`, the call fails **even if another provider in the JVM supports it**.

### Do Not Confuse Algorithm Names and Engines

```java
// Typically valid on JDKs with an HMAC-SHA-256 provider:
Mac mac = Mac.getInstance("HmacSHA256");

// Invented name purely to demonstrate failure:
Mac missing = Mac.getInstance("UnknownHmacAlgorithmForDemo");

// SHA-256 is a hash, not the matching Mac algorithm name:
java.security.MessageDigest digest =
        java.security.MessageDigest.getInstance("SHA-256");
```

`"SHA-256"` is a digest algorithm; `"SHA256withRSA"` is a digital signature algorithm for the `Signature` engine. You cannot pass those strings to `Mac.getInstance` and expect it to infer HMAC. HMAC must use a standardized keyed primitive; **never replace it with `SHA256(secret || message)`**.

## 3. Classifying Errors Properly: Algorithm, Provider, Key, or Signature?

| Symptom | Where It Occurs | Cause | Operational Meaning |
| --- | --- | --- | --- |
| **`NoSuchAlgorithmException`** | `Mac.getInstance` | Wrong algorithm name, unsupported by provider, or missing runtime/provider config | Application/environment error; cannot verify HMAC per contract |
| **`NoSuchProviderException`** | `getInstance(algorithm, providerName)` | Named provider is not registered | Check provider configuration |
| **`InvalidKeyException`** | `mac.init(key)` | Key rejected by implementation/provider | Check key material, key type, and policy |
| **`InvalidAlgorithmParameterException`** | `mac.init(key, params)` | Invalid algorithm parameters | Check provider/algorithm requirements |
| Malformed Base64url signature | Header decoding | Invalid client input | Reject authentication; not a JCA algorithm error |
| HMAC signature **mismatch** | Comparing expected tag vs. supplied tag | Different secret, different canonical request, or tampered request | Reject authentication |
| Expired timestamp / used nonce | Replay check | Stale or replayed request | Reject authentication |
| Valid credential lacking permission | Post-auth authorization | Principal lacks required scope/resource | Reject authorization (typically HTTP 403) |

Two key observations:

1. `Mac.getInstance(...)` can fail **before any request MAC is computed**. Never label this error “client sent an invalid signature.”
2. `mac.doFinal(...)` computes the tag for the supplied canonical bytes; **a tag differing from the received signature** never causes `NoSuchAlgorithmException`. It is a verification failure that must be handled separately.

Frameworks may wrap exceptions inside `IllegalStateException` or another exception. When diagnosing, inspect the **cause chain** and exact failure site while avoiding logging shared secrets, sensitive bodies, or full requests.

## 4. Diagnosing JCA Providers on the Actual Runtime

The following Java 17 example lists registered providers, inspects advertised `Mac` algorithms, and attempts to instantiate a required algorithm:

```java
import java.security.NoSuchAlgorithmException;
import java.security.Provider;
import java.security.Security;
import java.util.Set;
import javax.crypto.Mac;

public final class MacDiagnostics {
    private static final String REQUIRED = "HmacSHA256";

    public static void main(String[] args) {
        System.out.println("Java version: "
                + System.getProperty("java.version"));

        for (Provider p : Security.getProviders()) {
            Provider.Service s = p.getService("Mac", REQUIRED);
            System.out.println(p.getName()
                    + " provides " + REQUIRED + ": " + (s != null));
        }

        Set<String> macNames = Security.getAlgorithms("Mac");
        System.out.println("Advertised Mac algorithms: "
                + macNames.stream().sorted().toList());

        try {
            Mac mac = Mac.getInstance(REQUIRED);
            System.out.println("Selected provider: "
                    + mac.getProvider().getName());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Required JCA MAC algorithm unavailable: " + REQUIRED, e);
        }
    }
}
```

**How to use the output:** `Security.getProviders()` reflects the actual running JVM; `provider.getService("Mac", ...)` shows which services/aliases a provider advertises; `Mac.getInstance` is the real instantiation check. `mac.getProvider()` reports the selected provider. `Security.getAlgorithms("Mac")` is a diagnostic list, **not a menu of algorithms for clients to choose from**.

When errors occur only in production, compare the exact **JDK version, runtime image, provider registration, security configuration, algorithm name, and overload**. Never diagnose solely on a local workstation when servers run different containers. Also never expose full provider details or stack traces in HTTP responses; write them only to access-restricted internal logs.

Diagnostic flow:

```mermaid
flowchart TD
    A["NoSuchAlgorithmException"] --> B["Confirm failure site is Mac.getInstance"]
    B --> C["Verify JCA algorithm name"]
    C --> D{"Provider pinned?"}
    D -- "Yes" --> E["Does provider exist and offer matching Mac service?"]
    D -- "No" --> F["Do registered providers offer that service?"]
    E --> G["Test instantiation on actual runtime"]
    F --> G
    G --> H{"Succeeded?"}
    H -- "No" --> I["Fix config/provider; never skip checks"]
    H -- "Yes" --> J["Inspect mac.init, canonical bytes, and signature separately"]
```

## 5. Writing a Java 17 Verifier with Proper Error Handling

The following code handles a **fixed `HmacSHA256`** algorithm. It checks only the primitive and signature over pre-canonicalized bytes. Credential lookup, timestamp/nonce, key rotation, and authorization belong in the HTTP layer.

```java
import java.nio.charset.StandardCharsets;
import java.security.InvalidKeyException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Verifier {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_LENGTH = 32;

    public HmacSha256Verifier() {
        // Fail-fast: detect broken JCA config at startup.
        try {
            Mac.getInstance(ALGORITHM);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Mandatory HMAC algorithm unavailable", e);
        }
    }

    // Call only after credential, canonicalization, and
    // key status are resolved using server-trusted data.
    public boolean verify(
            byte[] canonicalBytes, byte[] secret, String encodedTag)
            throws InvalidKeyException {
        if (canonicalBytes == null || secret == null
                || secret.length < 32) {
            throw new IllegalArgumentException(
                    "Invalid canonical bytes or configured secret");
        }
        if (encodedTag == null || encodedTag.length() > 128) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encodedTag);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (supplied.length != TAG_LENGTH) return false;

        final Mac mac;
        try {
            // Mac is stateful; never share instances across threads.
            mac = Mac.getInstance(ALGORITHM);
        } catch (NoSuchAlgorithmException e) {
            // Never turn a runtime config failure into accepted authentication.
            throw new IllegalStateException(
                    "HMAC runtime unavailable; reject request", e);
        }
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        byte[] expected = mac.doFinal(canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        HmacSha256Verifier verifier = new HmacSha256Verifier();

        byte[] testSecret = new byte[32];
        new SecureRandom().nextBytes(testSecret);
        byte[] message = "POST\n/v1/orders\n..."
                .getBytes(StandardCharsets.UTF_8);

        Mac signer = Mac.getInstance(ALGORITHM);
        signer.init(new SecretKeySpec(testSecret, ALGORITHM));
        String signature = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(signer.doFinal(message));

        if (!verifier.verify(message, testSecret, signature)) {
            throw new AssertionError("Valid HMAC must verify");
        }

        byte[] changed = "POST\n/v1/orders-edited\n..."
                .getBytes(StandardCharsets.UTF_8);
        if (verifier.verify(changed, testSecret, signature)) {
            throw new AssertionError("Modified message must fail");
        }
    }
}
```

Explanation of each case:

- **Algorithm/provider unavailable:** `NoSuchAlgorithmException` is wrapped in `IllegalStateException`. At startup, the app can abort or fail readiness probes; while serving requests, it never grants a principal or executes business logic.
- **Bad signature:** invalid Base64url, wrong tag length, or `MessageDigest.isEqual` returning `false` all cause authentication to fail. None indicate a missing JCA algorithm.
- **Invalid key:** `InvalidKeyException` from `mac.init` is kept separate so the caller can record a credential/config failure; never log secrets.
- **Thread-safety:** `Mac` stores state across `init`, `update`, and `doFinal`. Here, each verification creates its own instance. Never share a single `static Mac` across concurrent requests.
- **Fail-fast does not replace runtime protection:** even if startup checks succeed, providers can still change or fail at runtime; the request-serving path must handle failures safely.

When handling large bodies, you can call `mac.update(bytes)` multiple times followed by `doFinal()` if the input already matches the exact byte sequence defined by the signing contract. Never stream fields in arbitrary order or hash JSON re-serialized differently from the client.

## 6. HTTP Request HMAC: Where Do JCA Errors Occur?

Suppose a partner sends:

```http
POST /v1/orders?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <unique-random-nonce>
X-Signature: <base64url-hmac>

{"orderId":"ord-91","amount":250000}
```

Angle-bracketed values are illustrative placeholders. The server must look up the credential matching `(X-Client-Id, X-Key-Id)` from a trusted store; verify owner, `ACTIVE` status, environment, expiration, and registered `HmacSHA256` algorithm. The client-sent header pair is only **initial lookup data**, not yet an authenticated identity.

Example canonical request per **this lesson's custom contract**, LF-delimited, no trailing LF, UTF-8 encoded:

```text
POST
/v1/orders
dryRun=false
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<unique-random-nonce>
<lowercase-hex-sha256-of-body-bytes>
```

The final hash line must hold the SHA-256 hex of the **exact agreed body bytes**, typically after HTTP transfer decoding but before middleware mutates content. Path and raw query must be captured at the published verification boundary; if a gateway rewrites `/public/v1/orders` to `/v1/orders`, client and verifier must agree on which form is signed.

A production contract must clearly specify duplicate headers, missing headers, whitespace, casing, encoding, percent-encoding, duplicate query parameter names, trailing slashes, empty bodies, content coding, and `Host`/authority if they affect routing or permissions. **`NoSuchAlgorithmException` cannot be fixed by canonicalization**, and conversely canonicalization bugs cannot be fixed by adding providers.

### Never Let Clients Pick an Arbitrary Algorithm

```java
// UNSAFE if algorithm name comes directly from an external header:
String algorithm = request.getHeader("X-Algorithm");
Mac mac = Mac.getInstance(algorithm);
```

This path lets callers influence the verifier's algorithm and creates *algorithm confusion/downgrade* risks. The algorithm must be **pinned by server policy and the credential store**; an algorithm header, if present, should only be accepted if it matches policy and is included in the signed data. Never catch `NoSuchAlgorithmException` and fall back to `HmacSHA1` or a weaker algorithm.

### Authentication and Authorization Pipeline

```mermaid
flowchart TD
    A["Receive HTTPS request"] --> B["Enforce size limits, format, and duplicate headers"]
    B --> C["Lookup credential by client ID + key ID"]
    C --> D{"Correct owner, active,\nnot revoked?"}
    D -- "No" --> R["401: unauthenticated"]
    D -- "Yes" --> E["Build canonical bytes"]
    E --> F{"Mac.getInstance(HmacSHA256)"}
    F -- "NoSuchAlgorithmException" --> O["System error, fail-closed; alert/readiness"]
    F -- "Got Mac" --> G["init secret + doFinal"]
    G --> H{"Signature valid?"}
    H -- "No" --> R
    H -- "Yes" --> I{"Timestamp within window?"}
    I -- "No" --> R
    I -- "Yes" --> J{"Atomic nonce claim succeeds?"}
    J -- "No" --> R
    J -- "Yes" --> K["Bind verified principal"]
    K --> L{"Authorization by scope/resource?"}
    L -- "No" --> Z["403 Forbidden"]
    L -- "Yes" --> M["Idempotency + business logic"]
```

**Replay protection:** timestamp and nonce must be signed. The server claims the nonce **only after the HMAC validates**, using an atomic operation on a cross-instance shared store with a TTL covering the entire acceptance window. If the nonce store or revocation state is unavailable, sensitive endpoints must **fail closed**. HMAC does not prevent replay on its own, and timestamp/nonce cannot stop someone who has stolen the shared secret from signing fresh requests: when a key is compromised, **revoke and issue a new key**.

**Authentication vs. authorization:** a valid HMAC only confirms the request used a client's credential; permissions for orders/resources/operations must be checked separately. An authenticated client lacking scope receives `403`. A caller with a bad signature receives `401`. A server missing a required HMAC algorithm is an **infrastructure failure** and should return an appropriate service error, such as `503 Service Unavailable` when the verifier is unready, rather than claiming every client signed incorrectly.

## 7. Production Error Handling: Fail-Fast and Fail-Closed

### 7.1. Fail-Fast at Startup

A service relying on HMAC-SHA256 should test `Mac.getInstance("HmacSHA256")` during startup or readiness initialization. If the primitive is missing, the service must not report ready to accept HMAC-authenticated traffic. When using a specialized provider, test **the exact overload with the configured provider**.

### 7.2. Fail-Closed During Request Processing

```java
// WRONG: a system error becomes an authentication bypass.
try {
    Mac.getInstance("HmacSHA256");
    // ... verify ...
} catch (java.security.NoSuchAlgorithmException ex) {
    allowRequest(); // Never do this.
}
```

Instead, reject business execution, record an `AUTH_CRYPTO_UNAVAILABLE` metric, and alert monitoring. Never log secrets, canonical requests holding sensitive data, or full signatures alongside bodies; HTTP responses must not leak stack traces or provider details.

### 7.3. Do Not Mix Input Errors with Configuration Errors

```java
// AVOID: every failure gets collapsed into "bad signature".
try {
    return verifyHmacRequest(request);
} catch (Exception ex) {
    return false;
}
```

The security invariant is **never execute a request when it cannot be verified**; operationally, you must **classify the root cause** to fix it properly: invalid signature, key revoked, invalid timestamp/nonce, `InvalidKeyException`, or `NoSuchAlgorithmException`. You can return uniform HTTP responses for invalid credentials to prevent oracle leaks, while internal logs and metrics must distinguish server errors.

### 7.4. Never Dynamically Swap Providers or Algorithms Per Request

Provider registration is an application-wide JVM setting. Never mutate the global provider list just because a caller sends an unfamiliar algorithm name. Manage providers at startup/deployment and test in the exact production runtime. Changing algorithms is a **security contract and protocol version change** requiring an approved policy, not a fallback statement inside a `catch` block.

## 8. Gateways, Key Rotation, and Multiple Instances

### Proxies/Gateways Can Make Failures Look Similar on the Surface

```text
Client signs HMAC-SHA256
        |
        | HTTPS + X-Signature
        v
API Gateway (JVM / provider A)
        | verify before rewrite?
        v
Backend Service (JVM / provider B)
        | re-verify or accept verified principal?
        v
Authorization + business logic
```

Cases to separate cleanly:

- **Gateway has HmacSHA256, service does not:** if the backend service runs HMAC verification, `Mac.getInstance` fails due to the **service's** provider, not the client's signature.
- **Both have the algorithm, but rewrites differ:** HMAC mismatches because method/URI/query/headers/body produce different canonical bytes; no `NoSuchAlgorithmException` occurs.
- **Both layers claim the same nonce:** a legitimate request gets flagged as a replay at the second layer. Designate one layer as the owner of replay checks; if the gateway authenticates first, pass the verified principal over an authenticated internal channel.
- **Spoofed principal headers:** the service must never trust `X-Verified-Client` or `X-Forwarded-*` set by external callers. The gateway must strip/overwrite such metadata, protect the gateway–service link (e.g., mTLS), or use a verifiable internal assertion.
- **Providers differ across instances:** if one deployment mixes different JDKs/providers, requests may succeed intermittently. Readiness/diagnostics must run on **every image/instance** before receiving traffic.

### Key Rotation Cannot Fix a Missing Provider Algorithm

When rotating a secret from `key-2026-11` to `key-2027-01`, the algorithm likely remains `HmacSHA256`. Rotating keys **will not make a missing JVM implementation appear**. Distinguish:

- **Scheduled rotation:** a new key is provisioned over a secure channel with a distinct key ID; the old key may be accepted during a **bounded and still-safe transition period**.
- **Emergency revocation:** if a secret is compromised, the old key must be marked `REVOKED` and rejected at every verifier; never keep a grace period for a suspected compromised credential.
- **Algorithm change:** a protocol/policy change requiring provider-support evaluation and versioned rollout, not handled like a secret swap.
- **Caches:** all instances must pick up revoked key status; if revocation state cannot be verified, sensitive endpoints should reject.

## 9. Practice Lab and Test Matrix

Set up Java 17, a random 32-byte test secret, and a simulated client → gateway → service environment. Avoid production credentials. Use `MacDiagnostics` to inspect providers and `HmacSha256Verifier` to compare signatures over canonical bytes.

| Test Case | Execution | Expected |
| --- | --- | --- |
| T1. Valid algorithm | `Mac.getInstance("HmacSHA256")` | Succeeds if runtime supports it; records provider |
| T2. Missing algorithm | `Mac.getInstance("UnknownHmacAlgorithmForDemo")` | `NoSuchAlgorithmException` |
| T3. Missing provider | Call overload with unregistered provider name | `NoSuchProviderException` |
| T4. Provider exists but lacks algorithm | Pin a provider that does not supply `Mac/HmacSHA256` | `NoSuchAlgorithmException` |
| T5. Unacceptable key | Initialize with incompatible key/provider | `InvalidKeyException`, not confused with algorithm error |
| T6. Valid HMAC | Sign and verify identical canonical bytes + secret | Verify returns `true` |
| T7. Altered body/path | Keep old tag, edit a byte in a signed field | Verify returns `false`, no algorithm exception |
| T8. Invalid Base64url signature | Send malformed header or tag shorter than 32 bytes | Auth rejects; server stays ready |
| T9. Expired timestamp | Send request with valid HMAC but stale timestamp | Rejected due to freshness |
| T10. Multi-instance replay | Send same nonce to two replicas concurrently | At most one nonce claim succeeds |
| T11. Revoked key | Valid HMAC using secret for a `REVOKED` key ID | Rejected even though algorithm is available |
| T12. Gateway rewrite | Client signs external path; backend uses post-rewrite path | Distinguishes canonicalization mismatch from missing provider |
| T13. Insufficient permissions | Client signs valid request without required scope | Auth passes; authorization returns `403` |
| T14. Missing primitive on instance | Simulate provider config lacking mandatory HMAC | Startup/readiness fails or requests blocked with service error |
| T15. Rotation and caching | Switch key ID, revoke old key; hit all replicas | New key works per permissions; old key rejected everywhere |

### Scenario A — Wrong Engine

A developer calls `Mac.getInstance("SHA-256")` and gets `NoSuchAlgorithmException`, while `MessageDigest.getInstance("SHA-256")` succeeds.

**Answer:** `Mac` and `MessageDigest` are different engines. SHA-256 is a hash; SHA-256-based HMAC uses the standard JCA name `HmacSHA256`. Use the right primitive and never substitute plain SHA-256.

### Scenario B — Fails Only When Pinning a Provider

`Mac.getInstance("HmacSHA256")` works, but `Mac.getInstance("HmacSHA256", "CustomProvider")` fails.

**Answer:** The first call may be picking another provider. If the pinned provider is **unregistered**, it throws `NoSuchProviderException`; if registered but **lacks the algorithm**, it throws `NoSuchAlgorithmException`. Check runtime and provider-pinning policy rather than silently falling back.

### Scenario C — API Returns 401 to All Requests After Deploy

Every client gets `401 Invalid signature` after a base image update. Logs show `NoSuchAlgorithmException` at `Mac.getInstance`.

**Answer:** This is a **server inability to initialize the algorithm**, not proof that all clients are signing badly. Inspect JDK/providers on the new image, drain traffic from unhealthy instances, and return an appropriate service error while fixing; never bypass HMAC to let requests through.

### Scenario D — Signature Fails Through Gateway

Both gateway and backend can instantiate `HmacSHA256`, yet the client signs `/public/v1/orders` while the backend verifies `/v1/orders` after rewrite.

**Answer:** The bug is in the **canonical request contract** or verification point. Align raw path/query/headers/body across both sides or verify before rewrite. Installing more providers will not help.

### Scenario E — Falling Back to HmacSHA1

When `Mac.getInstance("HmacSHA256")` fails, the service switches to `HmacSHA1`.

**Answer:** This violates the signing contract and introduces a downgrade risk. The algorithm must be governed by server policy tied to credential/protocol version. If mandatory HMAC-SHA256 is missing, **fail-fast/fail-closed** and fix the environment.

## 10. Retention Checklist

- [ ] `NoSuchAlgorithmException` from `Mac.getInstance` is a **JCA algorithm/provider** error, not a bad HMAC signature result.
- [ ] Distinguish engine name `Mac`, algorithm `HmacSHA256`, and registered providers on the actual JVM.
- [ ] Read the cause chain and failure location; separate `NoSuchProviderException`, `InvalidKeyException`, malformed signature, and mismatch.
- [ ] Verify the algorithm at startup and readiness; if the runtime cannot instantiate mandatory HMAC, do not accept authenticated traffic.
- [ ] Never skip authentication on exception catch, downgrade algorithms, or take algorithm names directly from client headers.
- [ ] Use sufficiently random secrets stored in a secret manager; bind client ID/key ID, algorithm, key state, and scope to trusted credentials.
- [ ] Canonical request includes all security-relevant method, URI/query, selected headers, and body per the signing contract.
- [ ] Enforce TLS, signed timestamp/nonce, atomic nonce storage, and key rotation/revocation checks.
- [ ] Pass verified principal across a secure internal boundary; authorize principal/resource/action separately.
- [ ] Test providers across gateway/backend/replicas, proxy rewrites, replay, revoked keys, malformed signatures, and infrastructure failures.

**Core takeaway:** `NoSuchAlgorithmException` when calling `Mac.getInstance(...)` means the JVM **cannot find a MAC implementation matching the requested algorithm**. Fix the algorithm name, provider, or runtime, and enforce **fail-fast/fail-closed** policies. Never turn a cryptographic infrastructure outage into an HTTP request authentication bypass.

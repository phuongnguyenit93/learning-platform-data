# Secret-Guessing Attacker

> **Chapter:** Threat Model  
> **Context:** HTTP request authentication using HMAC with a shared secret. Both sides sign and verify a canonical request consisting of method, URI, headers, and/or body under an agreed contract. This lesson analyzes how an attacker guesses a secret and the impact on authentication, anti-replay, key rotation, proxies/gateways, and authorization.

## 1. Security Problem to Identify

HMAC-SHA-256 is a widely studied message authentication algorithm. However, **using HMAC properly does not guarantee security if the HMAC key can be guessed**. A system can have flawless canonicalization, use HTTPS, and check timestamps and nonces, yet still allow request forgery if the secret is set to `secret123`, a dictionary word, or a string generated from a predictable pattern.

In HMAC request authentication, client and server share a secret `K`. The client signs message `M`, the canonical representation of the HTTP request:

\[
T = \operatorname{HMAC\text{-}SHA256}(K, M).
\]

The client sends the request with `T`; the server looks up the secret bound to the identity/key ID, reconstructs `M`, and verifies the HMAC. If verification succeeds, the server confirms the sender **knows the corresponding key**, and the signed components remain intact.

The weakness emerges when an attacker can find `K` from a small candidate space. The attacker can then construct **completely new requests**, with fresh timestamps and fresh nonces, and generate valid signatures. Replay protection only detects resending old requests; it cannot stop someone who knows the secret from crafting new ones.

After this lesson, learners should be able to:

1. Distinguish **key guessing** from **key theft**, **random signature guessing**, and **request replay**.
2. Clearly describe assets, attacker capabilities, trust boundaries, and conditions for **offline/online** secret guessing.
3. Explain why secret strength depends on **entropy**, not on the encoded string length.
4. Select appropriate defenses across key generation, provisioning, storage, verification, key rotation, and monitoring.
5. Design test cases proving controls hold across an API gateway/proxy and do not conflate authentication with authorization.

## 2. What Role Does the Secret Play in the HMAC Signing Contract?

Consider a transaction creation request:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: payments.example
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: HNeiUCs4uf4IT7rbF9HUJQ
X-Signature: <base64url-hmac-tag>

{"source":"acct-01","destination":"acct-02","amount":150000}
~~~

An illustrative contract might sign components in order:

~~~text
hmac-v1
POST
/v1/transfers?currency=VND
application/json
partner-17
key-2026-11
1795824000
HNeiUCs4uf4IT7rbF9HUJQ
<sha256-hex-of-raw-body>
~~~

In the example, `<...>` values are illustrative placeholders, not computed signatures/digests. A real contract must specify UTF-8 encoding, line delimiters, field ordering, header normalization, raw URI, body, algorithm, and tag encoding.

**What an attacker can commonly know:**

- Method, URI, body, or copies of these components when observing a valid request in logs/network captures/client devices.
- Headers `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature` if they possess a copy of a signed request.
- Canonicalization rules and the HMAC algorithm: systems **must never rely on hiding the algorithm or field order** as a security foundation.

**What the attacker lacks in the key-guessing problem:** the actual secret bytes managed by client and server. `clientId` and `keyId` are identifiers, not secrets. Timestamps and nonces are not secrets either; they protect request freshness.

If an attacker knows one valid `(M, T)` pair, they can test candidate secrets and compare the resulting HMAC against `T` locally on their own machine. **No interaction with the API server is needed per candidate**, because HMAC can be computed independently once the message and tag are known.

## 3. Threat Model: Assets, Adversary, Boundaries

### 3.1. Assets to Protect

| Asset | Consequence if Compromised |
|---|---|
| Per-client HMAC secret | Client identity spoofing and signing new requests |
| Binding `clientId → keyId → secret → audience` | Key confusion across partners, environments, or services |
| Canonical request and signature | Detecting modified or forged requests |
| Timestamp, nonce, and anti-replay store | Preventing reuse of a valid request within the time window |
| API permissions and business data | Constraining actions of an authenticated principal |
| Logs, metrics, key provisioning channels | Preventing leaks sufficient to recover or seize the secret |

### 3.2. Attacker Capabilities and Assumptions

The baseline model assumes the attacker **does not initially know the secret**, yet can:

- Read API documentation and signing formats; call public APIs or send numerous invalid requests.
- Observe one valid request along with its HMAC tag, e.g., from improperly shared logs, a monitoring system, or an attacker-controlled integration component.
- Generate candidate secrets, compute HMACs offline, and send forged requests once they believe they found the secret.
- Exploit weak patterns in key provisioning: environment-wide static keys, keys derived from customer names, creation timestamps, sequence numbers, or memorable passphrases.

Capabilities like stealing secrets from a vault, dumping memory, compromising CI/CD, or reading client configurations are **related threat branches distinct from secret guessing**. When controls fail due to direct leakage, the attacker needs no brute force; incident response still shares many controls such as key revocation and auditing.

### 3.3. Trust Boundaries

~~~mermaid
flowchart LR
    C["Legitimate client<br/>holds secret"] -->|"HTTPS + signed request"| G["API gateway<br/>ingress boundary"]
    G -->|"raw/canonical request per contract"| V["HMAC verifier<br/>checks signature"]
    V --> K[("Key store<br/>clientId + keyId")]
    V --> N[("Nonce store<br/>atomic + TTL")]
    V --> A["Authorization<br/>principal + resource"]
    X["Attacker<br/>knows request + tag"] -->|"Tests HMAC offline"| D["Candidate secret space"]
    D -->|"If key guessed"| F["Signs new requests"]
    F -->|"Sends forged requests"| G
~~~

The signing contract specifies **where** the request is protected: at the gateway edge or at the downstream service. If a proxy transforms path, query, headers, or body before verification, both client and verifier must apply consistent rules; otherwise, signatures fail even with strong secrets. Canonicalization risk is a separate failure branch, yet it can neutralize anti-forgery defenses.

### 3.4. Attacker Goals

1. **Spoofing:** being recognized by the system as `partner-17` without holding legitimate authority for that partner.
2. **Tampering:** changing method, URI, amount, or beneficiary and producing a valid HMAC using the guessed key.
3. **Abusing granted permissions:** requesting transactions or reading data permitted to that partner account, causing financial loss or data leakage.
4. **Obscuring attribution:** causing logs to attribute actions to the impersonated client. Because HMAC uses a shared secret, it does not inherently provide asymmetric non-repudiation.

Post-authentication authorization can limit blast radius; it cannot fix a compromised client identity caused by a weak secret.

## 4. Two Secret-Guessing Mechanisms to Distinguish

### 4.1. Offline Guessing with a Known Valid Request and HMAC

Suppose a system issues secrets using an internal convention `merchant-<partner-code>-<year>`. This is organizationally confidential yet has a **small candidate space** because the format, partner code, and year are predictable.

Once an attacker obtains one validly signed request pair, the attack conceptually proceeds as:

~~~text
Known information:
    M = canonical bytes of a valid request
    T = valid HMAC tag bound to M

For each candidate secret Ki from the small candidate set:
    compute Ti = HMAC-SHA256(Ki, M)
    compare Ti with T
    if equal: identified a candidate matching the observation

After recovering the secret:
    craft new request M2 with fresh timestamp/nonce
    compute tag T2 = HMAC-SHA256(secret, M2)
~~~

Because the `Ti == T` check happens **outside the system**, the following controls **cannot stop an offline guessing loop**:

- Rate limiting requests or `401` errors at the gateway.
- Bounding the timestamp window of the observed request.
- Anti-replay nonce stores; a spent nonce does not prevent testing key candidates on the attacker's machine.
- Suppressing server error details (though still good practice against online attacks).

HTTPS limits external eavesdropping in transit, yet it does not replace key entropy. A client issued a weak secret that can observe its own requests can test keys offline regardless of HTTPS.

With full 256-bit HMAC-SHA-256 and a sufficiently random secret, no practical method is known to guess the secret by enumerating the key space. The primary risk is **weak secrets stemming from generation or operational practices**, rather than a general break of HMAC-SHA-256.

### 4.2. Online Guessing with API Call Access Only

If an attacker **does not yet have** a valid `(M, T)` pair to test candidates offline, they can craft requests, sign them with guessed keys, and send them to the server. The server accepts or rejects. Each attempt requires interacting with the system:

~~~text
attacker -> API: request + HMAC guessed with candidate secret
API -> attacker: accept / reject
~~~

On this path, per-client/source rate limiting, quotas, WAF, authentication failure monitoring, and uniform error responses **help slow attempts and detect anomalies**. However, if a `(M, T)` pair is later exposed, the attacker can immediately switch to offline guessing.

### 4.3. Do Not Confuse Secret Guessing with Other Attack Types

| Attack Type | What Does the Attacker Need? | Why Is It Different? |
|---|---|---|
| **Secret guessing** | Small enough key space, offline/online candidate oracle | Recovers or identifies the secret from candidates |
| **Secret theft** | Read access to vault, env vars, files, memory, logs, or client device | Extracts the secret directly rather than brute-forcing |
| **Random tag guessing** | Trying an arbitrary MAC value | With long tags, each independent guess has negligible success probability; does not recover the key |
| **Replay** | Copy of a previously valid request + tag | Resends old bytes; timestamp/nonce and idempotency are separate defenses |
| **Canonicalization bugs** | Parsing discrepancies between client, gateway, and verifier | Exploits inconsistency in what gets signed |
| **Authorization flaws** | Authenticated principal with misconfigured permissions | Can happen even with strong secrets and proper HMAC verification |

## 5. Entropy Determines Key Resistance to Guessing

**Secret entropy** reflects how unpredictable a secret is prior to issuance, not merely its character count. If there are `N` possible keys with roughly uniform probability, uncertainty is approximately:

\[
H = \log_2(N)\ \text{bits}.
\]

For instance, a six-digit PIN offers roughly `10^6` choices, equivalent to about 19.9 bits. If humans favor familiar patterns, effective entropy drops further. A 40-character string repeating a predictable pattern still has low entropy.

| Key Material Example | Ideal Guessing Space | Assessment as HMAC Shared Secret |
|---|---|---|
| 4-digit PIN | `10^4 ≈ 2^13.3` | Very weak |
| 6-digit PIN | `10^6 ≈ 2^19.9` | Very weak |
| User-chosen passphrase | Depends on behavior and real dictionaries | No entropy guarantee; generally unsuitable |
| 16 bytes generated independently and uniformly via CSPRNG | `2^128` | Strong for most current security targets |
| **32 bytes generated independently and uniformly via CSPRNG** | **`2^256`** | **Practical standard choice for HMAC-SHA-256** |
| 32 zero bytes (`00`) | Only one value if pattern is known | Extremely weak despite 32-byte length |

Figures like `2^128` or `2^256` hold only when every bit is generated with proper randomness and the secret remains unexposed. **Base64/Base64URL and hex are merely byte encodings**, adding zero entropy: encoding 32 random bytes into a 43-character Base64URL string still holds at most 256 bits of entropy; a 43-character string built from a fixed pattern does not magically become a 256-bit key.

### 5.1. Illustration of Key-Testing Cost

Suppose an attacker can compute and compare **one million HMACs per second** in an illustrative environment. Ignoring setup overhead and assuming uniform candidate probability:

| Candidate Space | Max Attempts | Max Time at Illustrative Rate |
|---|---:|---:|
| 4 digits | `10^4` | `0.01` seconds |
| 6 digits | `10^6` | `1` second |
| 8 digits | `10^8` | `100` seconds |
| 128 random bits | `2^128` | Roughly `1.1 × 10^25` years |
| 256 random bits | `2^256` | Roughly `3.7 × 10^63` years |

This is an **order-of-magnitude calculation**, not a benchmark or attack-time prediction against a specific system. Hardware, parallelism, effective entropy, and candidate prioritization strongly alter times for weak keys. Do not try to “slow down HMAC” to fix a weak secret: HMAC is designed to be fast, so the sustainable fix is **generating random keys with high entropy**.

### 5.2. Tag Length Differs from Secret Strength

If the server checks the full 256-bit HMAC-SHA-256 tag and an attacker guesses tags randomly, ideal per-attempt success probability is roughly `2^-256`. Yet if the secret actually has only about `2^20` possibilities, the attacker can test **keys** via an `(M,T)` pair first, rather than guessing a 256-bit tag directly. Therefore:

> A 256-bit MAC **cannot compensate** for a secret with only 20 bits of entropy.

Do not arbitrarily truncate tags without explicit contract specification and security review. Truncated tags increase direct forgery probability and can make distinguishing false key candidates harder. The illustrative setup in this lesson uses the **full 32 bytes of HMAC-SHA-256**.

## 6. Sources of Guessable Secrets

### 6.1. Pattern-Based Key Generation

Patterns to eliminate:

~~~text
secret = "merchant-" + clientId
secret = environment + "-" + currentYear
secret = sha256(clientId)
secret = md5(username + timestamp)
secret = "CHANGE_ME"
secret = randomFromPredictableSeed(System.currentTimeMillis())
~~~

Hashing predictable inputs does not add entropy to those inputs. An attacker simply applies the same formula across candidates. Never use `java.util.Random`, timestamps, or counters as a randomness source for provisioning security keys.

### 6.2. Long Keys with Fixed Patterns

A secret like `AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA` is 32 characters long yet immediately guessable. A version-4 UUID typically contains about 122 random bits; do not use it as a default substitute for **32 CSPRNG bytes** when policy mandates a 256-bit HMAC-SHA-256 key.

### 6.3. Key Reuse or Derivation from Sample Environments

Sharing a secret across multiple clients or reusing keys between staging and production widens blast radius. Leaking a key in a sandbox, sample code, Docker image, pipeline, or test account can open a path to signing requests for critical environments. That is **key leakage**, yet it often stems from weak key-provisioning and rotation policies.

### 6.4. Human-Chosen Secrets

Passwords and passphrases are far more predictable than random keys. If a problem forces human-chosen input, a salted, compute-intensive password KDF (like Argon2id) makes offline guessing more expensive, yet **does not turn a weak password into a high-entropy key**. For machine-to-machine HMAC APIs, the preferred solution is provisioning random secrets over a secure channel.

## 7. Defenses Across the Key Lifecycle

### 7.1. Generate Keys with a CSPRNG, Ensuring Entropy Sources

- Generate at least **32 random bytes** per HMAC-SHA-256 secret under the example policy; use Java `SecureRandom` or a dedicated KMS/secret manager API.
- Provision **independent keys per client, service/audience, and environment**; never derive from `clientId`, email, creation date, hostname, or tenant name.
- If subkeys must be derived from a **high-entropy master secret**, use a context-separating KDF (such as HKDF per RFC 5869 with distinct `info` per audience) and strictly guard the master key. HKDF does not strengthen a guessable password.
- Bind key records to `clientId`, `keyId`, algorithm, permitted usage, validity window, and status. `keyId` is merely a lookup label, not part of the secret.

**Java 17+ Example:**

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacKeyExample {
    private static final SecureRandom RNG = new SecureRandom();

    private HmacKeyExample() {}

    /** Generates a new secret via CSPRNG. Caller places it straight into secret storage. */
    public static byte[] generateSecret() {
        byte[] key = new byte[32]; // 256 bits
        RNG.nextBytes(key);
        return key;
    }

    /** Base64URL is only an encoding for the provisioning channel; adds no entropy. */
    public static String encodeForProvisioning(byte[] secret) {
        if (secret == null || secret.length != 32) {
            throw new IllegalArgumentException("Secret must be 32 bytes");
        }
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(secret);
    }

    public static byte[] hmac(byte[] secret, byte[] canonicalRequest)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32
                || canonicalRequest == null) {
            throw new IllegalArgumentException("Invalid key or request");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalRequest);
    }

    /** Compares a 32-byte tag decoded from the signature header. */
    public static boolean verify(byte[] secret, byte[] canonicalRequest,
                                 byte[] receivedTag)
            throws GeneralSecurityException {
        if (receivedTag == null || receivedTag.length != 32) return false;
        byte[] expectedTag = hmac(secret, canonicalRequest);
        return MessageDigest.isEqual(expectedTag, receivedTag);
    }

    // Example call during internal provisioning (never print secret to console/logs):
    public static void exampleProvisioning() {
        byte[] key = generateSecret();
        try {
            String encoded = encodeForProvisioning(key);
            // Deliver "encoded" to secret manager over a protected, access-controlled channel.
            // Do not record in source code, URLs, telemetry, or public documentation.
            // Strings cannot be guaranteed to be wiped from the heap.
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }
}
~~~

This snippet illustrates **pure key generation and MAC verification**, not a complete HTTP authentication filter. Before calling `verify`, the system must still look up the right key by `(clientId, keyId)`, build the canonical request, verify timestamp/nonce, enforce input size bounds, and check authorization. For Base64URL signatures, the verifier must check syntax, byte length, and canonical encoding before comparing. Zeroing byte arrays after use reduces retention of copies, though it cannot guarantee every JVM copy is cleared.

### 7.2. Secure Secret Provisioning and Storage

Secrets must be delivered over authenticated/encrypted channels, typically via controlled provisioning workflows or a secret manager. Never put secrets in shared API docs, URLs, query strings, browser JavaScript, untrusted apps, repositories, plain email, logs, or screenshots.

Only components responsible for signing or verifying should read the key; restrict service account permissions and audit read/update actions. Encrypt secrets at rest, keep each client's secret isolated, and prefer a KMS/vault with clear rotation/revocation mechanisms. Key IDs and metadata may appear in sanitized logs; **secret values must never appear**.

### 7.3. Verifier Must Bind Keys to Identity and Audience

~~~text
clientId, keyId -> pre-provisioned key record
record -> validity status + audience + algorithm + secret
raw request -> canonicalRequest per signing contract
expectedTag -> HMAC-SHA256(secret, canonicalRequest)
tag comparison -> authenticated principal
principal + action + resource -> authorization decision
~~~

Never read a secret from client-supplied headers, body, or query parameters. Never fall back to a default secret when `keyId` lookup fails. Never “try every client's key until one matches” to infer the principal: that risks identity confusion, complicates revocation, and widens the failure surface. If overlap is needed during rotation, try only **key versions properly bound to that principal and scope**, per contract and policy.

After building the canonical request, compare tags using a timing-leak-resistant primitive like `MessageDigest.isEqual` over length-checked byte arrays. Never log expected tags; never reveal which key the server picked through overly detailed error responses. These steps prevent implementation flaws and leaks; they **do not replace high-entropy secrets**.

### 7.4. Timestamp, Nonce, and Replay Protection Remain Mandatory

Strong secrets do not stop an attacker from replaying captured requests. Conversely, timestamps and nonces **cannot block an attacker who has guessed the secret**, because that attacker can generate fresh signatures for fresh timestamps and nonces.

An illustrative policy:

~~~text
Check signed timestamp:  |serverTime - signedTime| <= 300 seconds
Check HMAC:              expectedTag == receivedTag (safe byte comparison)
Store nonce after valid HMAC: SET unique(clientId, keyId, nonce) NX EX 600
Require absent nonce:    only the first request proceeds
~~~

The TTL must cover the entire period the request could remain valid; with a ±300-second window, a TTL of roughly 600 seconds from initial receipt is an illustrative choice. The nonce store must be shared across nodes, support atomic writes, and fail closed when freshness cannot be verified. For state-mutating operations with lasting effects, add a business-layer `Idempotency-Key` to prevent duplicate transactions; sign this key if it affects request behavior.

### 7.5. Authorization Limits Blast Radius

A valid HMAC means only that the client knows the corresponding key. The system must still verify whether the client has permission for `POST /v1/transfers`, the source account, and the specific amount. If an attacker guesses merchant A's key, they must not be able to act on merchant B's resources. Least-privilege authorization and resource ownership checks limit damage when a secret is leaked or guessed.

## 8. Key Rotation and Responding to Suspected Weak Keys

Suppose a system currently uses secrets following a predictable pattern. **Merely adding timestamps, changing nonces, changing hash algorithms, or renaming key IDs does not fix a weak key.** You must replace it with a CSPRNG-generated key and revoke verification for the old key.

| Key Status | Purpose | Verifier Handling |
|---|---|---|
| `ACTIVE` | Current key for client signing | Accept for verification if client/audience match and valid |
| `VERIFY_ONLY` | Short transition period for in-flight requests | Verify only within a bounded time window; never allow indefinite continuation |
| `REVOKED` | Revoked or suspected compromised key | Reject outright, even if HMAC is valid |

**Controlled periodic rotation:** issue a new `keyId` and independent secret; update the client; allow a brief overlap strictly per principal; monitor cutover; revoke the old version upon expiry. Because holders of the old key can still sign new requests during overlap, enforce strict expiry limits, quotas, and monitoring; `VERIFY_ONLY` is not a cryptographic barrier against someone possessing the key.

**When key guessing/exposure is suspected:**

1. Assess affected clients/key IDs and disable or revoke compromised keys according to urgency; do not extend standard overlap periods when compromise risk exists.
2. Provision a new independent secret via CSPRNG over an authenticated channel; update the key store and client.
3. Audit requests, transactions, and audit trails across the potential exposure window; inspect anomalous cross-merchant activity.
4. Investigate root cause: key generation formula, config leaks, logs, pipelines, secret access permissions, cross-environment key reuse.
5. Fix key generation/provisioning sources, purge sample keys, and re-test rotation/revocation flows; add alerts and re-issuance procedures.

Never assume all offline guessing attempts are detectable: an attacker can test millions of candidates on private hardware without generating a single server error log. Signals around source, timing, volume, or business anomalies typically appear only once they use a recovered key against the API.

## 9. Testing the Threat Model on a Real System

Testing should distinguish two objectives: **preventing creation of guessable keys** and **ensuring other layers do not amplify damage if a key is exposed**.

| Test Case | How to Test | Expected Result |
|---|---|---|
| Key generation flow | Inspect code/entropy source and provisioning policy | Secret created via CSPRNG; not derived from predictable data |
| Default/sample secrets | Attempt provisioning with `CHANGE_ME`, short keys, or static keys | Provisioning rejects or forbids per policy |
| Right key, intact request | Sign exact canonical bytes with provisioned secret | Authentication succeeds, then authorization runs |
| Wrong secret | Sign identical canonical request with another key | `401`; never leak expected MAC or secret |
| Mismatched client ID/key ID | Sign with client A's key while claiming client B | Rejected; never resolve wrong principal |
| Altered method, path, query, body | Mutate one signed component after signing | MAC mismatch, rejected |
| Duplicate or non-canonical headers | Send two `X-Key-Id` or multiple `X-Signature` headers | Ambiguous format rejected |
| Replay with same nonce | Resend valid request within window | Only the first reserves the nonce |
| Attacker knows old secret | Sign fresh request using a `REVOKED` key ID | Rejected even though HMAC signature is valid |
| Staging key on production | Use test environment secret to sign production request | Rejected via environment/audience isolation |
| Valid auth, wrong scope | Access another merchant's resource | `403` or authorization denial code per contract |
| Online rate limiting | Send many invalid MACs from a test source | Appropriate throttling/alerting; no secret leakage |
| Proxy path rewrite | Send request through URI-transforming gateway | Client and verifier agree on canonical form or reject consistently |
| Nonce store outage | Temporarily disconnect nonce store in test env | Fail closed; never silently skip replay check |

**Limits of entropy testing:** Running a few statistical tests on generated secret strings is insufficient to prove CSPRNG safety. You must audit the **generation source, configuration, provisioning workflow, and lack of key reuse**. Seeing a long Base64 string or not finding a key in a wordlist does not prove sufficient entropy either.

### 9.1. Testing Across Gateway and Multiple Nodes

A sample integration test:

1. Client builds byte-for-byte body, canonical method + raw URI + signed headers + body digest; signs with an isolated strong test key.
2. Send request through the exact gateway/WAF/proxy chain as production; compare results against direct ingress if available.
3. Test `%2F` vs. `/`, reordered queries, duplicate query parameters, altered `Content-Type`, signed headers with varied whitespace, and JSON bodies with varied whitespace.
4. Send two requests sharing the same nonce to **two verifier nodes** concurrently; ensure only one passes the replay check.
5. Rotate the active `keyId`, allow brief overlap, then revoke; verify validation tracks key lifecycle states accurately.
6. Verify authenticated identity traverses internal network boundaries via a trusted mechanism; client identity headers cannot be overwritten externally.

If the gateway rewrites requests, verify HMAC at the edge **prior to** transformation or use an original raw target preserved by a trusted proxy. Never trust `X-Forwarded-*`/`X-Original-URI` self-supplied by external internet requests.

### 9.2. Observability and Alerting

Track signature failure rates grouped by sanitized client/key ID, sudden `401` spikes, duplicate nonces, unusual timestamp skew, attempts using revoked keys, nonce store error rates, and transactions deviating from baseline behavior. Alert thresholds can be set on failures per minute or relative to real baseline rates; no single threshold fits every system.

Logs should contain only request ID, non-sensitive principal/key ID, categorized error reason codes, and minimal metadata. **Never log raw shared secrets, key provisioning payloads, expected HMACs, sensitive authorization headers, or bodies with personal data**. Keep clear: server monitoring catches online guessing and post-compromise behavior, yet is nearly blind to **offline** guessing.

## 10. Common Misconceptions

**“With a 256-bit HMAC tag, a short secret is still safe?”** No. An attacker holding a canonical request/tag pair can test all possible secrets offline. MAC length does not add entropy to the secret.

**“We use HTTPS so nobody can guess the key?”** HTTPS limits eavesdropping in transit; it does not change how keys were generated and does not protect keys sitting in logs or misconfigured clients.

**“We have random nonces so requests can't be forged?”** Nonces protect against replay. Someone knowing the key can generate fresh nonces and sign fresh requests. A nonce is not a key.

**“Limiting each IP to 10 requests/minute stops brute force?”** It only slows online attempts via the server and can be bypassed by distributing sources. It cannot stop offline checks against a known request/tag.

**“Making a secret longer by hashing it multiple times is enough?”** No if the source input is predictable. Hashing adds zero entropy; password KDFs only raise guessing cost, whereas API HMAC secrets should be randomly generated.

**“Rotation resolves weak secrets completely?”** Rotation is only safe when the new key has strong entropy, the old key expires promptly, and weak key generation is eliminated. Changing key ID while keeping the same secret solves nothing.

**“Valid HMAC means the transaction is authorized?”** No. HMAC handles **authentication** and protects signed parts; **authorization** verifies whether the principal may perform the action on the specific resource.

## 11. Scenario Analysis Exercises

**Scenario A — Structured key:** A payment service issues secrets via `"pay-" + merchantId + "-" + year`. A support dashboard displays the request and `X-Signature` of a successful payment. Determine whether an attacker can guess offline or online, which assets are compromised, and the top three priority changes to reduce risk.

**Hint:** This is a small candidate space; the message and tag pair enables offline checking. Prioritize switching key generation to a CSPRNG, rotating/revoking old keys, and removing display/logging of sensitive values.

**Scenario B — Gateway and nonce:** The client signs `POST /api/v1/orders`, while the gateway strips the prefix to `/v1/orders` before forwarding to the verifier. In addition, each node stores nonces in local memory. Analyze two independent bugs that can occur and propose corresponding integration tests.

**Hint:** Canonicalization can mismatch when paths are rewritten; replays across two nodes can slip through. Verify prior to rewriting or design a consistent contract; use a shared atomic nonce store.

**Scenario C — Unrevoked old key:** A merchant rotated their secret, yet the server kept accepting the old `keyId` indefinitely for “compatibility”. An attacker guessed the old secret and crafted requests with fresh timestamps/nonces. Why don't replay controls help? How should key states and authorization be adjusted?

**Hint:** The attacker is not replaying; they are signing fresh requests. Old keys must have a short verification window and be revoked; the principal must still be bound to allowed actions/resources.

## 12. Key Takeaways

The crux of the **“secret-guessing attacker”** threat is a **small or predictable key space**. Given a valid request and tag, an attacker can test candidates completely offline. HMAC-SHA-256, HTTPS, timestamps, nonces, and rate limits cannot compensate for a weak shared secret. A trustworthy design requires **CSPRNG-generated keys, narrow key scoping, secure storage, key rotation/revocation, deterministic canonical requests, distributed anti-replay, authorization checks, and monitoring for residual risks**.

**Reference guidance:** [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104); [RFC 4231 — HMAC-SHA-256 test vectors](https://www.rfc-editor.org/rfc/rfc4231); [RFC 5869 — HKDF](https://www.rfc-editor.org/rfc/rfc5869); [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421). The `hmac-v1` contract in the examples exists solely to illustrate key-guessing risk; it is not automatically an RFC 9421 implementation.

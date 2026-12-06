# HMAC, Hashing, and Distinct Use Cases in Vault Transit

In the **Transit Encryption** chapter, we approached HashiCorp Vault as a cryptographic service that Java applications can call through Spring Vault. Transit does more than encrypt and decrypt: it also **computes cryptographic hashes**, **generates HMAC message authentication codes**, and **verifies HMACs**. These three operations often appear side by side, yet they solve different security problems.

For example, a payment service receives a message "order 123 paid 500,000 VND". If you only need a fingerprint to detect changes when compared against a trusted value, SHA-256 can work. If you need to verify the message came from a component authorized to generate authentication tags, use HMAC. If you need to hide the order contents from unauthorized readers, you must **encrypt**, because neither a hash nor an HMAC conceals the original data.

After this lesson, you will be able to:

- Distinguish hashing, HMAC, encryption, and digital signatures by security goal.
- Properly call `transit/hash`, `transit/hmac`, and `transit/verify`.
- Generate HMACs using `VaultTemplate`/`VaultOperations` in a Spring application and verify data via Vault.
- Design inputs, authorization, and tests to avoid common mistakes such as request replay or mistaking hashes for authentication.

## 1. How Do Hashing and HMAC Work?

### Cryptographic Hash Functions

A hash function takes an arbitrary-length byte sequence and produces a fixed-length value. For instance, SHA-256 outputs 256 bits, or 32 bytes. Notation:

\[
h = \operatorname{SHA256}(m)
\]

Where `m` is the input data and `h` is the digest. Given the same algorithm and **exact same byte sequence**, the output is always identical. Even a tiny change in the data typically changes the digest dramatically.

A good cryptographic hash aims for properties making it infeasible to invert the input, find another input producing a target digest, or find any two colliding inputs. Nevertheless, **you cannot prove the creator's identity from a hash alone**: anyone who knows the data can recompute SHA-256, including an attacker who just modified the content.

For example, the SHA-256 of the UTF-8 string `hello` is:

~~~text
2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
~~~

If you download a file together with a checksum from an **independently authenticated** source, a hash can detect tampering during transit. If an attacker can modify both the file and the checksum, that mechanism provides no authenticity guarantee.

### HMAC (Hash-based Message Authentication Code)

HMAC combines a **secret key** with a cryptographic hash function. With HMAC-SHA256, only parties permitted to use the corresponding key can produce a valid authentication tag:

\[
t = \operatorname{HMAC}_{K,\mathrm{SHA256}}(m)
\]

Here `K` is the secret key, `m` is the message, and `t` is the HMAC tag. A verifier can check whether the message and HMAC tag match that key.

HMAC provides **authenticated integrity**: as long as the key is protected and properly scoped, modified data will fail verification. HMAC still **does not encrypt** the message; recipients still see the data if the message is sent in the clear. HMAC also does not provide non-repudiation like asymmetric digital signatures, because multiple parties can share the same secret key.

### Quick Decision Table

| Mechanism | Requires Secret Key? | Output | Suitable Purpose | What It Does Not Guarantee |
| --- | --- | --- | --- | --- |
| SHA-256 / SHA-3 | No | Fixed-size digest | File fingerprints, comparing data against a trusted digest, duplicate detection | Sender identity, tamper resistance when the digest itself can also be replaced |
| HMAC-SHA256 | Yes | Keyed authentication tag | Authenticating webhooks, inter-service commands, stored values needing authenticated integrity checks | Content confidentiality, replay protection without timestamp/nonce |
| Transit Encryption | Yes | Ciphertext decryptable by authorized parties | Keeping information confidential from untrusted storage or transport | Automatic sender authentication or business-layer replay prevention |
| Digital Signatures | Yes, private/public key pair | Signature verifiable with public key | Authenticating a signer across multiple independent verifiers | Content confidentiality |

**Selection rule:** Need content confidentiality → encrypt; need a keyless fingerprint → hash; need proof data was processed by a party authorized for a shared key → HMAC; need independent verifiers using a public key → consider digital signatures.

## 2. How Vault Transit Performs Hashing and HMAC

Assume Transit is mounted at `transit/`. Key endpoints:

| Vault API | Notable Input | Notable Output | Requires Named Transit Key? |
| --- | --- | --- | --- |
| `POST /v1/transit/hash/sha2-256` | `input` is Base64 of data; can set `format=hex` | `data.sum` | No |
| `POST /v1/transit/hmac/orders-mac/sha2-256` | `input` is Base64 of data | `data.hmac`, e.g., `vault:v1:...` | Yes |
| `POST /v1/transit/verify/orders-mac/sha2-256` | `input` and received `hmac` tag | `data.valid` as `true` or `false` | Yes |

**Base64 is merely a byte representation for JSON transport**, not security encryption. For instance, the UTF-8 string `hello` has Base64 `aGVsbG8=`. You must use identical input bytes when creating and verifying an HMAC: whitespace, newlines, casing, and character encoding all affect the output.

Transit hash supports the SHA-2 and SHA-3 families; when unspecified, the default algorithm is usually `sha2-256`. The default hash output format is `hex`, with `base64` as an option. HMAC also defaults to `sha2-256`; the returned HMAC carries **key version** metadata, so store the exact string Vault provides.

Transit offers a dedicated `hmac` key type for HMACs. Other Transit key types can also compute HMACs because Vault manages separate HMAC key material per Transit key version. The secret key used for HMAC stays inside Vault; the Java application sends data to Vault and receives the authentication tag without ever downloading the raw key.

### Quick Test with Vault CLI

The mount and key creation commands below are for **administrators/test environments**; production applications only need permissions to use the granted endpoints.

~~~bash
# Run once if the transit mount does not exist yet.
vault secrets enable transit

# Initialize an HMAC key; do not grant key-creation permission to applications.
vault write transit/keys/orders-mac type=hmac

# "hello" (without trailing newline) -> aGVsbG8=
vault write transit/hash/sha2-256 input=aGVsbG8= format=hex

# Receive data.hmac, e.g. vault:v1:<string-generated-by-Vault>
vault write transit/hmac/orders-mac/sha2-256 input=aGVsbG8=

# Replace <RECEIVED_HMAC> with the full actual data.hmac string.
vault write transit/verify/orders-mac/sha2-256 \
  input=aGVsbG8= \
  hmac='<RECEIVED_HMAC>'
~~~

The hash command above should output `data.sum` equal to the SHA-256 digest of `hello` shown in section 1. With a matching HMAC and data, `data.valid=true`; keeping the same HMAC while changing the input yields `false`. Never compare against a static sample HMAC: output depends on the actual key managed by Vault.

## 3. Spring Vault Integration in Java

In Spring Vault, `VaultTemplate` implements `VaultOperations`. We can invoke high-level APIs via `opsForTransit().getHmac(...)` and use `write(...)` to access verify/hash endpoints. This suits applications already configured with a Vault endpoint, TLS, and workload authentication (e.g., Kubernetes auth or AppRole) providing a working `VaultOperations` bean.

The following example uses a fixed `orders-mac` key and **`byte[]`** inputs to avoid depending on the JVM's default charset. Key creation and policy provisioning occur prior to application deployment.

~~~java
import java.util.Base64;
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Plaintext;
import org.springframework.vault.support.VaultResponse;

@Service
public class TransitIntegrityService {

    private static final String KEY_NAME = "orders-mac";
    private final VaultOperations vault;

    public TransitIntegrityService(VaultOperations vault) {
        this.vault = vault;
    }

    // Generate HMAC-SHA256 using Spring Vault's high-level API.
    public String createHmac(byte[] message) {
        Objects.requireNonNull(message, "message");
        return vault.opsForTransit()
                .getHmac(KEY_NAME, Plaintext.of(message))
                .getHmac();
    }

    // Send HMAC to Vault for verification; never recompute/compare strings manually.
    public boolean verifyHmac(byte[] message, String hmac) {
        Objects.requireNonNull(message, "message");
        Objects.requireNonNull(hmac, "hmac");

        VaultResponse response = vault.write(
                "transit/verify/" + KEY_NAME + "/sha2-256",
                Map.of("input", base64(message), "hmac", hmac));

        Object valid = data(response).get("valid");
        if (!(valid instanceof Boolean)) {
            throw new IllegalStateException("Vault response missing data.valid");
        }
        return Boolean.TRUE.equals(valid);
    }

    // Keyless SHA-256 hash returning a hex string.
    public String sha256Hex(byte[] message) {
        Objects.requireNonNull(message, "message");

        VaultResponse response = vault.write(
                "transit/hash/sha2-256",
                Map.of("input", base64(message), "format", "hex"));

        Object sum = data(response).get("sum");
        if (!(sum instanceof String)) {
            throw new IllegalStateException("Vault response missing data.sum");
        }
        return (String) sum;
    }

    private static String base64(byte[] bytes) {
        return Base64.getEncoder().encodeToString(bytes);
    }

    private static Map<String, Object> data(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no data");
        }
        return response.getData();
    }
}
~~~

Calling from another service:

~~~java
import java.nio.charset.StandardCharsets;

byte[] payload = "order=123|amount=500000"
        .getBytes(StandardCharsets.UTF_8);

String mac = transitIntegrityService.createHmac(payload);
boolean accepted = transitIntegrityService.verifyHmac(payload, mac);
String digest = transitIntegrityService.sha256Hex(payload);
~~~

Here `accepted` must be `true` if Vault still retains the key version that produced `mac` and policy allows verification. Changing one byte in `payload` must return `false`. Conversely, network errors, expired tokens, or missing Vault permissions are **not** "invalid signature": Spring Vault may throw exceptions and the application must handle that error path separately.

If Transit is mounted under another name, such as `crypto/`, use `vault.opsForTransit("crypto")` for HMAC and update the `write(...)` paths accordingly. For HMAC algorithms other than SHA-256, ensure the verify endpoint uses the exact algorithm used during creation.

### Do You Need to Call Vault to Compute SHA-256?

Not necessarily. SHA-256 is a public operation, and Java provides `MessageDigest`:

~~~java
import java.security.MessageDigest;

byte[] digest = MessageDigest.getInstance("SHA-256").digest(payload);
~~~

Choose `transit/hash` when you want to standardize operations through Vault or have specific operational requirements; choose local `MessageDigest` if you simply need a standard digest without a network round trip. **Vault-managed keyed HMACs carry different security value**, because the application never holds the HMAC key in its own config or memory.

## 4. Business Example: Authenticating Payment Messages

Suppose service A sends payment results to service B. A minimal design:

1. A constructs the message following a canonical byte rule, including format version, order ID, amount, timestamp, and nonce.
2. A asks Transit to generate an HMAC over those exact bytes, then sends the message and HMAC to B over HTTPS.
3. B checks that the timestamp is within an acceptable window, the nonce has not been used yet, and the format is valid.
4. B calls `transit/verify` with the **exact received message bytes** and HMAC; only process the transaction if `valid=true`.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant V as Vault Transit
    participant B as Service B
    A->>V: HMAC(canonicalPayload)
    V-->>A: vault:vN:...
    A->>B: payload + HMAC over HTTPS
    B->>B: Validate timestamp, nonce, format
    B->>V: Verify(payload, HMAC)
    V-->>B: valid=true/false
    B->>B: Accept or reject
~~~

Example of a clearly specified message format:

~~~text
v1
orderId=123
amountMinor=50000000
currency=VND
timestamp=2026-11-25T12:30:00Z
nonce=70fe15e7-9d4b-49cf-8500-9e6f30ae00c1
~~~

In this example, `amountMinor` uses an agreed smallest currency unit to avoid floating-point and separator inconsistencies. Timestamps use ISO-8601 UTC, field order is fixed, line endings are LF, and content is UTF-8 encoded. If sending JSON, define an explicit canonicalization rule; the same JSON object can serialize to different bytes due to property ordering or whitespace.

**HMAC alone does not prevent replay.** An attacker can resend a captured message and the HMAC remains valid. Timestamps only bound the replay window; a unique nonce backed by deduplication state is what blocks repeated requests. Service B must also verify business permissions, order state, and ensure idempotent processing.

## 5. Least-Privilege Vault Access

Operations creates mounts/keys and assigns distinct policies per workload. Example HCL policy for a service **generating** HMACs:

~~~hcl
path "transit/hmac/orders-mac/sha2-256" {
  capabilities = ["update"]
}
~~~

Policy for a service **verifying** HMACs:

~~~hcl
path "transit/verify/orders-mac/sha2-256" {
  capabilities = ["update"]
}
~~~

If a workload genuinely needs to compute hashes via Vault, also grant:

~~~hcl
path "transit/hash/sha2-256" {
  capabilities = ["update"]
}
~~~

These APIs use HTTP `POST` and in Vault ACLs normally require the `update` capability. Never grant `transit/keys/*`, key export, creation, deletion, or rotation permissions to services that only generate/verify HMACs. If a single service performs all three operations in `TransitIntegrityService`, that service's token must carry all three permissions; in multi-service architectures, issue narrow policies tailored to each service's role.

Spring Vault obtains tokens via configured workload authentication and session managers. Never place Vault tokens directly in source code, logs, or user requests. Connections to Vault require TLS with server identity verification.

### HMAC Key Lifecycle and Versioning

- Vault HMACs normally have the format `vault:v<key-version>:<digest>`. Keep the **entire string**, including the version prefix, when storing alongside records or sending to verifiers.
- When rotating a Transit key, Vault uses the new version for new HMAC requests. Verifying older data depends on retaining the corresponding key version and keeping it allowed by version policy.
- Never strip the `vault:vN:` prefix, never silently recompute old HMACs under the current key to compare, and never retire old versions before verifiable data reaches its retention expiry.
- Establish dedicated admin procedures for creating/rotating/retiring keys, restrict which users and apps may generate HMACs, and monitor authentication, authorization, and anomalous access errors.

HMAC is deterministic for the same data, algorithm, and key version. Therefore, misusing HMAC as an index over low-cardinality domains can leak equality; anyone permitted to call the HMAC endpoint could also brute-force candidates to infer values. Weigh authorization, rate limits, and input-protection needs accordingly.

## 6. Design Mistakes to Avoid

| Misconception | Consequence | Fix |
| --- | --- | --- |
| Using keyless SHA-256 as a webhook "signature" | Anyone tampering with data recomputes a valid digest | Use HMAC or digital signatures; manage keys and sender identity |
| Using hash/HMAC to "encrypt" account numbers | Original data cannot be decrypted; hashes can be guessed on predictable inputs | Use Transit encrypt/decrypt when confidentiality and data recovery are needed |
| Using fast SHA-256 to store passwords | Vulnerable to high-speed brute force if the database leaks | Use dedicated password hashing such as Argon2id, scrypt, or bcrypt with proper cost parameters |
| Verifying HMAC by comparing a newly computed string against the old one | Breaks on key rotation; prone to format bugs and timing side channels | Use `transit/verify` with the exact received HMAC |
| Computing HMAC over uncanonicalized JSON | Equivalent objects produce different tags | Canonicalize input bytes, encoding, field order, and number/date formatting |
| Relying solely on HMAC to block replay | Valid old requests can still be replayed | Combine timestamps, nonces, replay cache, state checks, and idempotency |
| Treating Vault 403/timeout as `valid=false` | Masks authorization/infra failures and corrupts control flow | Separate verification results from system errors; fail closed and track metrics |

When receiving HTTP 400 from Vault, inspect Base64, the `hmac` parameter, algorithm name, and request format. On 403, inspect policies and token/workload auth state; on 404, inspect mount, key, and path. Timeouts, 429s, or 5xxs require monitoring and bounded retries where appropriate without overwhelming Vault. Never write sensitive payloads, tokens, or HMACs into application logs.

## 7. Integration Testing Suggestions

An exercise can use Vault Dev or a test Vault instance with Transit mounted and `orders-mac` pre-created. Secret keys never need to leave Vault.

1. **Deterministic hash:** calling `transit/hash/sha2-256` twice with `hello` bytes must return the same digest; cross-check against Java `MessageDigest` SHA-256.
2. **Valid HMAC:** calling `createHmac(payload)` then `verifyHmac(payload, hmac)` must return `true`.
3. **Modified data:** flip one byte of `payload` and verify against the old HMAC—must return `false`.
4. **Tampered HMAC:** alter one character in a valid HMAC; request must be rejected with `valid=false` or invalid-request error depending on corruption.
5. **Missing permission:** use a token permitted only for `transit/hash/sha2-256` to call `transit/hmac/orders-mac/sha2-256`; must receive a permission error rather than treating it as a normal verification failure.
6. **Key rotation:** generate HMACs before and after rotation; confirm output version changes, then verify old tags remain verifiable per configured version retention policy.
7. **Business scenario:** replay a request with a valid HMAC but an already-used nonce; the business layer must block it even though Vault may return `valid=true`.

In CI, initialize mounts and keys via a setup step with separate admin permissions; application workloads run with restricted tokens/policies. Tests should cover Vault unreachability and application recovery when tokens expire, alongside valid/invalid HMAC cases.

## 8. Key Takeaways

Hashing creates a **keyless** data fingerprint; HMAC creates a **secret-keyed** authentication tag; encryption protects data **confidentiality**. Vault Transit lets Spring Vault applications use HMACs without pulling keys out of Vault, supporting key versions and API-level access control. Real security still depends on consistent input bytes, workload authorization, key management, and business-layer replay controls.

### Self-Check Questions

1. Why is `SHA256(message)` insufficient to authenticate a webhook from a partner?
2. When B receives a message with a valid HMAC and timestamp, yet the nonce has already been processed, what must B do and why?
3. When a Transit key rotates, what difficulty arises if you stored only the digest and stripped the version prefix?
4. Should you use the `transit/hash` endpoint to hash user passwords? Explain.
5. In Java, what is the difference between `data.valid=false` and an exception caused by Vault returning 403 or timing out?

### References

- [HashiCorp Vault — Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — Transit HTTP API: Hash, HMAC, Verify](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [Spring Vault — Vault secrets engines, Transit](https://docs.spring.io/spring-vault/reference/4.0/vault/vault-secret-engines.html)
- [Spring Vault — VaultTransitOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html)

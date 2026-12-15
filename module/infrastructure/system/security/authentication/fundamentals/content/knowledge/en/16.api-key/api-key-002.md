# Key generation (Generating API keys)

> **Chapter:** API key  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners know how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Generating API keys as high-entropy secret credentials that are practically unguessable; binding keys to the right principal and usage scope; protecting secrets during creation, display, storage, and distribution to avoid turning API keys into unauthorized access paths.

## Learning Objectives

After this lesson, learners can:

1. Explain what an API key is, what it proves, and why it typically acts as a **bearer credential**.
2. Distinguish a key's identifier/selector portion from its random secret portion; distinguish keys from user IDs, API endpoints, claim-bearing tokens, and access permissions.
3. Choose a cryptographically secure random number generator (CSPRNG), entropy length, and key representation encoding.
4. Design an API key format that is easy to recognize, look up, distinguish by environment, and revoke without exposing the secret.
5. Write a Java example using **SecureRandom** to generate secrets; understand why **Random**, timestamps, homemade UUIDs, or predictable strings are unsuitable.
6. Design key storage and verification, including hash/HMAC, constant-time comparison, show-once display, and secret management.
7. Identify requirements for scope, expiry, rotation, revocation, audit, rate limiting, and testing across the API key lifecycle.

## 1. What is an API key?

An **API key** is a credential a client presents to an API so the system can identify an application, integration, workload, or key-issued principal. In many designs, whoever possesses the key can use it within the granted scope; therefore, an API key is typically a **bearer secret**.

For example, a reporting service is issued a key to call an endpoint that reads report data. When a request sends a valid key, the API can look up the key record, identify the owning principal, and check the corresponding permissions.

API keys are typically useful for:

- Simple server-to-server integrations.
- Identifying an application client or workload in an API.
- Managing rate limits, quotas, and auditing per integration.
- Issuing/revoking separate credentials per environment or application.
- Avoiding sharing a single administrative password across multiple services.

An API key **does not prove the human identity** sitting in front of an application. Nor does it automatically identify the end user on whose behalf the request is made, provide MFA on its own, or implicitly grant broad privileges. If an API needs to authenticate users, a separate mechanism such as OAuth/OIDC or an appropriate authorization model may be required.

### How is an API key different from other values?

| Value | Purpose | Is it an authentication secret? |
| --- | --- | --- |
| **User ID / client ID** | References an account or client. | Usually no; can be public if it grants no privileges. |
| **API endpoint** | Address to call the service. | No. |
| **API key secret** | Bearer proof that a client presents to be identified/authorized. | Yes; must be protected like a password or secret token. |
| **Access token** | Credential that can carry audience, scope, expiration, and authorization context. | Yes; must be verified according to protocol and policy. |
| **Certificate private key** | Cryptographic key used for signing or proving possession in a protocol. | Yes; never sent to the server. |
| **Request signature** | Cryptographic proof binding a request to a key and potentially to time/body. | Is a proof generated from a secret/private key; differs from sending a bearer key directly. |

A string named **apiKey** in JSON does not automatically become a secure API key. The system needs processes for generation, storage, lookup, verification, authorization, expiration, and revocation.

## 2. Core principles when generating keys

An API key used as a secret must meet four requirements:

1. **Practically unguessable:** the secret value is generated from a cryptographic randomness source with sufficient entropy.
2. **Practically unique:** never generate keys using counters, timestamps, sequential IDs, or predictable data.
3. **Undisclosed during creation and use:** display only when necessary, never log, never place in URLs or messages.
4. **Lifecycle-manageable:** has an owner, purpose, environment, scope, expiration, status, rotation history, and revocation capability.

### Identifiers and secrets should be separated

A key can be represented in two parts:

- **Selector / public identifier:** helps the system locate the key record. This part grants no permissions on its own.
- **Secret:** a random string that the client must protect and present when calling the API.

Example display structure:

~~~text
ak_live_<selector>_<secret>
~~~

Where:

- **ak** indicates the credential type.
- **live** suggests the production environment.
- **selector** helps locate the key record or version.
- **secret** is the random secret part.

This is an illustrative format, not a universal standard. Prefixes help detect keys in logs or repositories and help distinguish environments; prefixes are **not** a security mechanism and do not replace secret verification.

If a key is just a single random string, the server can still look it up by hash, but separating selector and secret usually speeds up lookup and avoids storing plaintext secrets. The selector should be sufficiently unique within the system scope and contain no personal data or sensitive permissions.

## 3. Entropy and secret length

**Entropy** expresses how unpredictable a secret is. If a secret has \(n\) bits of entropy and is uniformly generated without predictable structure, the space has \(2^n\) possibilities.

For example:

| Entropy | Possible Values | Notes |
| --- | ---: | --- |
| 32 bits | \(2^{32}\) | Too small for a valuable bearer credential. |
| 64 bits | \(2^{64}\) | Should not be used as a target for API keys with important access privileges. |
| 128 bits | \(2^{128}\) | Very large space if properly generated using a CSPRNG. |
| 256 bits | \(2^{256}\) | Common choice with ample margin for new API key secrets. |

A practical design can use **32 random bytes = 256 bits** for the secret portion. When encoded in URL-safe Base64 without padding, 32 bytes produce a string of about 43 characters. If using hex, 32 bytes become 64 characters. Choose an encoding that is easy to transmit and less prone to truncation/escaping errors.

**Character length does not equal entropy.** A 40-character string concatenated from a timestamp, application name, and sequence number can be more predictable than a shorter string uniformly generated from a CSPRNG.

### Collision probability

When generating independently and randomly in a space \(N=2^n\), the probability of at least one collision after \(k\) generations is approximated by the birthday bound:

\[
P(\text{collision}) \approx \frac{k(k-1)}{2N}
\]

With a 256-bit secret, the practical number of keys generated is tiny relative to the space, so collision probability is extremely low. Even so, the database should have a uniqueness constraint on the selector or appropriate fingerprint to handle errors, misconfigurations, or anomalous situations.

## 4. Must use a CSPRNG

A **Cryptographically Secure Pseudo-Random Number Generator (CSPRNG)** is a pseudo-random generator designed so outputs are difficult to predict even if an attacker knows part of the output or related state within the bounds of the security model.

When generating API keys, use the trusted CSPRNG of the operating system or runtime:

- Java: **java.security.SecureRandom**.
- Other runtimes: the platform-recommended cryptographic random API.
- Dedicated secret generation services or HSMs may suit special governance requirements.

Do not use:

- **java.util.Random** or **ThreadLocalRandom**.
- Timestamps, sequence numbers, usernames, emails, or hashes of public data.
- Homemade UUIDs built by concatenating strings, truncating timestamps, or taking sequential IDs.
- A hash of a predictable string disguised as a secret.
- Custom-written generators or encryption algorithms of unclear origin.

**Hashing does not add entropy.** If the input is the current time, `SHA-256(timestamp)` can still be guessed by trying plausible timestamps.

### Java example: generating a 32-byte secret

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class ApiKeyGenerator {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    private ApiKeyGenerator() {
    }

    public static String generateSecret() {
        byte[] secretBytes = new byte[32]; // 256 bits
        SECURE_RANDOM.nextBytes(secretBytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secretBytes);
    }

    public static void main(String[] args) {
        String secret = generateSecret();
        System.out.println(secret);
    }
}
~~~

This is an example illustrating secret generation and encoding. In real applications:

- Do not print secrets to the console or logs as in the demo example if the environment collects logs.
- Only deliver the secret to a protected response channel for the administrator to save.
- Never reuse the same secret across multiple clients or environments.
- Do not manually seed **SecureRandom** with timestamps or user data; let the runtime initialize and manage entropy sources.
- Do not retain unnecessary copies of the secret in memory longer than required.

### Example generating the full format

~~~java
String selector = createRandomSelector();
String secret = ApiKeyGenerator.generateSecret();

String presentedKey = "ak_live_" + selector + "_" + secret;

// Only the selector and fingerprint/hash are stored in the record.
// presentedKey is returned to the creator once.
~~~

**createRandomSelector()** should also use an appropriate randomness source or a random ID with a sufficiently large space. Do not use sequential selectors if they expose scale, key issuance order, or internal information; if sequential IDs are used for lookup, ensure the ID grants no permissions on its own and the independent secret still has high entropy.

## 5. Encoding secret representations

A CSPRNG outputs bytes. Applications need to convert bytes into a form that can be displayed and transmitted over protocols.

| Representation | Characteristics | Notes |
| --- | --- | --- |
| **Base64 URL-safe** | More compact than hex; avoids plus and slash characters when using the URL-safe alphabet. | Must standardize padding/no-padding and handle parsing accurately. |
| **Hex** | Easy to read and debug, using only 0-9 and a-f. | Twice the byte length. |
| **Base32** | Can be convenient for some manual-entry channels. | Longer; must handle case sensitivity and ambiguous characters. |
| **Custom strings** | Can be optimized for user experience. | Does not create entropy itself; must encode random bytes and avoid shrinking the space. |

Do not use encoding as a substitute for protecting secrets. Base64, hex, and Base32 are only **encoding**, not encryption. Anyone who sees the encoded string can still use it if that string is a bearer key.

### Can the secret be truncated for display?

A masked portion such as **ak_live_ab12••••••••** can be displayed in the management UI after creation. However, the masked part is not the value used for authentication. The server needs to store a selector/fingerprint to locate the record, and only display the full secret once upon issuance. The full secret cannot be recovered from the last few characters.

## 6. Secure storage: never store plaintext secrets

If a server stores API keys in plaintext, anyone who reads database backups, replicas, logs, or admin tables can take the key and use it. With high-entropy randomly generated secrets, the server usually does not need to keep plaintext after issuance.

### Storage model

A record can include:

| Field | Purpose |
| --- | --- |
| **keyId / selector** | Look up the key record. |
| **secretHash or secretHmac** | Verification value instead of the plaintext secret. |
| **ownerSubjectId** | Principal or account that owns the key. |
| **environment** | `test`, `staging`, `production`, or a defined environment. |
| **scopes** | Permissions/actions the key is allowed to perform. |
| **createdAt, expiresAt** | Issuance and expiration timestamps if applicable. |
| **lastUsedAt** | Activity tracking, if needed and with privacy controls. |
| **status** | Active, revoked, expired, suspended. |
| **description** | Purpose recorded by the creator, containing no secrets. |

Example:

~~~text
ApiKeyRecord
  keyId: "key_7f2a..."
  secretHash: <hash-or-HMAC>
  ownerSubjectId: "service-reporting"
  environment: "production"
  scopes: ["reports:read"]
  createdAt: ...
  expiresAt: ...
  status: "active"
~~~

### Hash or HMAC?

For user-chosen passwords, dedicated slow hashing algorithms are needed because passwords typically have low entropy. Randomly generated API keys with sufficient entropy differ here:

- **SHA-256** can be used to store the fingerprint/hash of the secret portion because the secret has a very large search space if the CSPRNG and length are chosen properly.
- **HMAC-SHA-256 with a server-side pepper/key** stored in a secret manager or HSM can be used to increase protection when the database alone is leaked.
- Do not use fast hashes for weak passwords; do not equate password hash storage requirements with hashing random API keys.

If using HMAC, manage HMAC key versions, a key rotation plan, and the ability to verify older keys during transition periods. Do not place the pepper next to the database table containing fingerprints.

### Key verification

A verification flow can be:

1. Parse prefix/selector and secret per supported format.
2. Look up the record by selector; if absent, reject safely.
3. Check status, environment, expiration, and constraints.
4. Compute the hash/HMAC of the received secret using the right configuration.
5. Compare using an appropriate **constant-time comparison** function, avoiding custom comparisons that stop at the first differing byte.
6. If the secret matches, identify the key owner and check scopes/permissions on the request.
7. Log necessary events without logging the key or secret.

Avoid returning overly distinct responses that reveal valid selectors or key states to unauthorized callers. If the API needs diagnostics, provide generic error codes and internal auditing.

## 7. Secure key display and distribution

A new API key should usually only be displayed in full **once** immediately after creation.

Recommended workflow:

1. A person authorized to manage integrations requests key creation for the appropriate owner and environment.
2. The server checks credential creation permissions, allowed scopes, and key count limits.
3. The server generates the secret via CSPRNG, creates a selector, and stores the hash/HMAC along with metadata.
4. The server returns the full key over a protected response, only within the key creation flow.
5. The UI warns the user to save the key in a secret manager or approved secret store.
6. When returning to the management page, display only the prefix, selector, and a masked portion; never re-provide the full secret.
7. If a key is lost, the administrator creates a new key and revokes the old key after transitioning.

Do not send keys via email, chat, issue trackers, tickets, screenshots, or public documents. If transmission between an administrator and a workload is necessary, use a controlled secret distribution channel with restricted read permissions.

**“Show once” does not mean the key is single-use.** It means the server does not store the plaintext secret to show again; the key can still operate until it expires or is revoked per policy.

## 8. Binding keys to principal, environment, and permissions

Generating a random secret only answers whether **the key is hard to guess**. It does not yet answer:

- Who owns the key?
- Which environment is the key used in?
- Which APIs is the key allowed to call?
- Can the key perform read or write operations?
- Is the key allowed to be used on behalf of end users?

This information must be managed via server-side metadata and policies.

### Environment separation

Do not share the same key across development, staging, and production. If a secret in a test environment is leaked, an attacker should have no path to use it to access production data.

### Least-privilege scopes

| Example Scope | Action |
| --- | --- |
| `reports:read` | Read reports. |
| `reports:export` | Export report data. |
| `billing:read` | View permitted billing information. |
| `billing:write` | Modify billing operations as permitted. |
| `users:admin` | User administration; requires special controls. |

Do not grant **`admin:*`** simply because an integration needs to call a single endpoint. Scope checks must be enforced at the resource server/API, combining owner, resource, action, and context.

### API keys and end users

If a backend uses an API key to call an API on behalf of a user, the key identifies the **backend/client**. The system still needs a separate mechanism to carry the end user's identity and permissions, such as an access token with an appropriate audience/scope or signed and verified authorization claims. Never embed a self-declared client `userId` in a request and treat it as an authenticated identity.

## 9. Transmitting keys in requests

A common approach is sending the API key in a dedicated header:

~~~http
GET /v1/reports HTTP/1.1
Host: api.example.test
X-API-Key: ak_live_<selector>_<secret>
Accept: application/json
~~~

This is an example illustrating header format; the actual header name depends on the API contract.

Principles:

- Transmit only over HTTPS/TLS.
- Avoid putting keys in URL query strings because URLs can appear in access logs, browser history, proxy logs, analytics, and referrers.
- Do not store keys in cookies unless the architecture explicitly accounts for cookie/CSRF risks and has a specific reason.
- Do not place keys in public frontend/mobile source code if confidentiality cannot be kept; any secret embedded in a user-distributed client can be extracted.
- Do not send keys to unauthorized domains or arbitrary redirects.
- Strip keys from logs, traces, error reports, crash dumps, and telemetry.
- Restrict scope, TTL, audience, quota, and request rate per key.

If a browser-based application needs to call an API, do not embed a privileged server API key into JavaScript. Instead, use an intermediary backend/BFF or an appropriate client authorization mechanism; treat any secret distributed in a public application as extractable by users.

## 10. API key lifecycle: creation, rotation, and revocation

A secure key must be managed from issuance until expiration or invalidation.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Active: Check permissions and generate key
    Active --> RotationPending: Prepare replacement key
    RotationPending --> ActiveNew: Client switches to new key
    ActiveNew --> RevokedOld: Revoke old key
    Active --> Suspended: Risk detected / pause
    Suspended --> Active: Verify and restore per policy
    Suspended --> Revoked: Confirmed leak
    Active --> Expired: Expired
    Active --> Revoked: Proactive revocation
    Expired --> [*]
    Revoked --> [*]
~~~

### 10.1 Zero-downtime rotation

A controlled way to rotate keys:

1. Create a new key for the same workload/owner with reviewed scopes.
2. Distribute the new key via a secret manager or approved channel.
3. Update the workload and verify new requests use the new key.
4. Monitor usage of the old key during a bounded transition period.
5. Revoke the old key once clients have migrated.
6. Check logs and confirm no legitimate requests still use the old key.

Do not keep multiple old keys active indefinitely “just in case.” Every active key is an access path that must be protected.

### 10.2 Revocation

When a key is leaked or no longer needed:

- Mark the key revoked at the authoritative source.
- Ensure APIs/gateways check status promptly enough according to risk requirements.
- Account for in-flight requests, authentication caches, and replicas.
- Revoke or replace credentials in the relevant secret manager/workload.
- Search logs to determine timing, source, and scope of suspicious usage.
- If the key had broad permissions, audit the data and actions it may have accessed.

If the system caches verification results for a long time, revoked status may not take effect immediately. Cache TTL, invalidation mechanisms, or introspection must match the desired response time.

## 11. Java example: generation, fingerprinting, and verification

The example below illustrates generating a 32-byte secret, creating a URL-safe Base64 string, and computing a SHA-256 fingerprint for storage. In a real system, add selector management, metadata, authorization, error handling, transactions, and secret management.

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class ApiKeySupport {
    private static final SecureRandom RANDOM = new SecureRandom();

    private ApiKeySupport() {
    }

    public static byte[] newSecretBytes() {
        byte[] secret = new byte[32]; // 256 bits
        RANDOM.nextBytes(secret);
        return secret;
    }

    public static String encodeSecret(byte[] secret) {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);
    }

    public static byte[] fingerprint(byte[] secret) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return digest.digest(secret);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    public static boolean matches(byte[] presented, byte[] storedFingerprint) {
        byte[] candidate = fingerprint(presented);
        return MessageDigest.isEqual(candidate, storedFingerprint);
    }
}
~~~

Points to understand:

- **SecureRandom** generates secret bytes; do not use **Random**.
- 32 bytes correspond to 256 bits before encoding.
- URL-safe Base64 only represents bytes; it does not encrypt the secret.
- A SHA-256 fingerprint suits high-entropy random secrets; if using HMAC, the HMAC key must be managed separately.
- **MessageDigest.isEqual** is used to compare byte arrays in a way that reduces comparison timing leaks; use the runtime's appropriate API and do not write your own early-exit loop.
- A **byte[]** containing a secret can still linger in memory; Java does not guarantee absolute erasure of all copies. Minimize lifetime, avoid logging, and limit copying.
- This example does not replace protecting databases, backups, secret managers, TLS, scopes, and revocation.

### Note on storing string-encoded secrets

If the server receives keys as strings, parse/validate the format consistently, decode with the exact alphabet and padding policy, bound length before allocating resources, and compute the fingerprint on the **canonicalized secret bytes**. Avoid multiple equivalent representations causing one key to have multiple fingerprints or inconsistent checks.

## 12. Common key generation mistakes

| Mistake | Why it is dangerous | Remediation |
| --- | --- | --- |
| Generating keys from timestamps or incrementing IDs | Attackers can guess the value range. | Use a CSPRNG for secrets. |
| Using **java.util.Random** | Not designed for cryptographic secrets. | Use **SecureRandom**. |
| Hashing public data to create keys | Hashing adds no entropy to predictable inputs. | Generate random bytes directly. |
| Secret too short | Small guessing space; brute force becomes more feasible. | Choose high length/entropy, e.g., 32 random bytes. |
| Storing plaintext keys in the database | Database leaks immediately expose usable credentials. | Store hash/HMAC and metadata. |
| Logging request headers containing keys | Logs become a repository of bearer secrets. | Redact headers, filter traces and error reports. |
| Embedding keys in frontend | Users can extract them from bundles or runtime. | Move secrets to backend; use appropriate client mechanisms. |
| Sharing one key across all environments | Test incidents can open paths into production. | Separate keys per environment and workload. |
| Granting overly broad scopes | A leaked key has a large blast radius. | Least privilege and permissions per endpoint/action. |
| Lacking expiry/rotation/revocation | Old keys persist long and are hard to control. | Manage lifecycle, reviews, and revocation. |
| Redisplaying the secret after creation | Forces storing plaintext secrets or risks UI exposure. | Display once; create a new key if lost. |
| Using an API key to represent end users | Fails to distinguish client and user, causing permission confusion. | Use a separate authorization/identity model. |

## 13. Testing generator quality and key systems

Do not merely check whether “the string has 43 characters.” A proper generator needs checks on both randomness properties and storage/operational processes.

### 13.1 Design checks

- [ ] Secrets are generated from a CSPRNG provided by the runtime/OS.
- [ ] Byte length and entropy are explicitly defined; encoding does not lose entropy.
- [ ] No timestamps, sequential IDs, personal data, or non-cryptographic PRNGs are used.
- [ ] Selector and secret are clearly separated; the selector grants no privileges on its own.
- [ ] Format identifies key type and environment without disclosing sensitive details.
- [ ] New keys do not collide with issued keys within system scope; appropriate uniqueness constraints exist.
- [ ] The server stores a fingerprint/hash/HMAC instead of the plaintext secret after issuance.
- [ ] Secrets are displayed only once and do not appear in logs/traces/URLs.
- [ ] Owner, environment, scope, expiry, status, and metadata are stored.
- [ ] Rotation, revocation, auditing, and cache handling exist.
- [ ] APIs verify key validity before checking permissions and executing actions.
- [ ] Public frontends contain no server secrets.

### 13.2 Test scenarios

| Scenario | Expected Result |
| --- | --- |
| Generate a large batch of test keys | No duplicates in the test set; do not rely on statistical results alone to prove CSPRNG security. |
| Random secret encoded in URL-safe Base64 | Decoding returns the exact expected byte count; no padding/alphabet errors. |
| Valid selector but wrong secret | Request is rejected. |
| Valid secret but key revoked/expired | Request is rejected according to current status. |
| Staging key used in production | Rejected due to environment/owner policy mismatch. |
| Valid key but insufficient scope | Permission denied, not merely verifying the key and letting it pass. |
| Key revoked while cache still holds stale data | Revocation behavior meets published SLA and cache policy. |
| Key appears in test logs | Check redaction; no plaintext secrets present. |
| User returns to management page after creation | Sees only metadata/masked prefix, cannot retrieve full secret. |
| Issued key lost | Able to create new key, migrate workload, and revoke old key. |
| Frontend client attempts to use server key | Architecture does not distribute privileged secrets into public bundles. |
| Payload self-declares another owner or role | Server ignores untrusted data and takes owner/scope from the key record. |

Statistical tests can help catch obvious implementation bugs like empty or duplicate keys, but **do not prove** a CSPRNG is cryptographically sound. Randomness source quality must rely on trusted runtime/platform APIs and usage reviews.

## 14. Brief threat model for API key generation

### Assets

- Active key secrets.
- Selector/fingerprint records and owner/scope metadata.
- API access rights represented by keys.
- Secret managers, databases, backups, logs, and deployment pipelines.

### Threat actors and threats

| Actor | Attack Path | Countermeasures |
| --- | --- | --- |
| Outsider | Guessing/brute-forcing secrets, probing selectors, exploiting key issuance endpoints. | High entropy, rate limiting, safe responses, authorization for create/revoke. |
| Log reader | Extracting keys from headers, traces, or error reports. | Redaction, no secret logging, access controls and log retention limits. |
| Read-only database user | Extracting keys if stored in plaintext. | Store hash/HMAC; keep pepper separate from the database. |
| Insider with key creation access | Issuing overly broad scopes or to the wrong owner. | Least privilege, approvals, auditing, scope policies. |
| Workload compromise | Reading secrets from environment variables/files/configs. | Secret manager, least-privilege workload permissions, rotation, access detection. |
| Pipeline compromise | Injecting keys into build artifacts or logs. | Secret scanning, CI/CD permissions, masked variables, release controls. |

### Protection points diagram

~~~mermaid
flowchart TD
    A["Admin / key issuance API"] --> B["Check permissions and policy"]
    B --> C["CSPRNG generates secret"]
    C --> D["Create selector + fingerprint"]
    D --> E[("Store hash/HMAC + metadata")]
    C --> F["Return secret once over protected channel"]
    F --> G["Workload's secret manager"]
    G --> H["Client sends key over TLS"]
    H --> I["API looks up selector and verifies secret"]
    I --> J["Check status, environment, scope"]
    J --> K["Allow authorized action"]
    E --> I
~~~

Every arrow carries its own risk. Secrets can leak in the key creation response, clipboard, secret manager, environment variables, process dumps, request headers, proxies, or logs. Therefore, reviews should not stop at the **SecureRandom** call.

## 15. Self-check

**Q1.** Why must API keys be generated using **SecureRandom** instead of **java.util.Random**?

**A:** An API key is a secret granting access. `SecureRandom` is designed for cryptographic purposes and produces unpredictable output; `Random` lacks that guarantee and can be deduced if an attacker knows related state or outputs.

**Q2.** A 50-character string is concatenated from application name, creation date, and sequence number. Is it guaranteed to be more secure than a 43-character random Base64 key?

**A:** No. Character length does not equal entropy. A 43-character Base64 string from 32 CSPRNG bytes has 256 bits of entropy; a long string with predictable structure can have far lower entropy.

**Q3.** Why separate selector and secret?

**A:** The selector helps locate the record without storing plaintext secrets. The secret remains the confidential part that must be verified. If the selector is exposed alone, it cannot grant access.

**Q4.** Can the SHA-256 hash of an API key be stored instead of the plaintext secret?

**A:** Yes, when the secret is randomly generated with high entropy, because the brute-force space is enormous. HMAC with a separately managed server-side key can be used for extra database protection; this differs from password hashing for low-entropy user passwords.

**Q5.** Why doesn't Base64 protect confidentiality?

**A:** Base64 is an encoding and can be decoded directly back to the original bytes. Anyone holding the Base64 string still has the secret and can use the key.

**Q6.** A valid API key with scope `reports:read` sends a data write request. How should the API handle it?

**A:** Key verification succeeds, but the request is rejected due to insufficient scope. Client authentication and action authorization are two separate steps.

**Q7.** Why shouldn't API keys be sent in query strings?

**A:** URLs can be recorded in access logs, browser history, proxies, analytics, and referrers; keys are easily copied unintentionally. Use headers over TLS and proper redaction.

**Q8.** When a user loses a key that was displayed once, should the system retrieve the secret from the database?

**A:** No. The system should issue a new key, distribute it via a protected channel, migrate clients, and revoke the old key. Not storing plaintext secrets reduces impact if the database is read.

**Q9.** If a production key is leaked, is changing the key in the database enough?

**A:** Consider caches, workloads, secret managers, replicas, and in-flight requests; revoke the old key at the authoritative source, issue a new key, update clients, review logs, and audit performed actions.

**Q10.** A backend uses an API key to call a service on behalf of an end user. Whose identity does the API key prove?

**A:** Typically it proves the client/workload issued the key. Identifying the end user requires separate authentication/authorization context, not a self-declared `userId` from the client.

## Takeaways

**Key generation** is the step of creating a bearer credential whose secret is hard enough to guess that brute force is practically infeasible. Use the platform's CSPRNG, choose explicit entropy (e.g., 32 bytes / 256 bits), encode bytes with URL-safe Base64 or hex, separate selector from secret, and never derive secrets from timestamps, IDs, or public data.

A secure API key must also be bound to the right owner, environment, and scope; the server stores only an appropriate fingerprint/hash or HMAC, displays the secret once, transmits over TLS, avoids logging, and maintains expiry, rotation, revocation, auditing, and rate limiting. **Generating a good random string is a necessary condition; managing and verifying the key across its entire lifecycle determines whether it is used securely.**

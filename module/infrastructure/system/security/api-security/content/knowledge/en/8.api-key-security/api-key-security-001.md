# Generating Keys with Sufficient Entropy and Identifying Clients

## 1. An API key is an application or service credential

An API key is a credential issued by a system for an application, service, or client to prove that it is calling the API with registered authentication credentials. In server-to-server integrations, a key typically helps the system identify a client, enforce access policies and limits, and track the activity of that integration.

Example of a request sending a key in an HTTP header:

```http
GET /v1/reports HTTP/1.1
Host: api.example.com
X-API-Key: ak_live_<key-id>.<secret>
Accept: application/json
```

This is an illustrative format; the actual secret must be generated from a cryptographic random source. Requests must go over HTTPS/TLS, and the key must not be written to logs.

An API key is typically a *bearer credential*: whoever possesses the secret value and sends it properly can use the key. Therefore, leaking a key usually means someone else can impersonate the corresponding client until the key is revoked or expires.

Within the scope of **SECURITY_API_SECURITY**, key generation needs to go hand in hand with authentication, authorization, validation, data protection, resource limits, testing, and monitoring. An unpredictable string only solves the credential-guessing part. The system must also determine which client the key belongs to, which environment it is for, what permissions it has, whether it is still valid, and how it can be revoked.

After this lesson, learners will be able to:

1. Explain entropy and why API keys must be generated from a cryptographic random source.
2. Choose an appropriate key length and calculate the bits of entropy from the value space.
3. Generate secure API keys using Java `SecureRandom`.
4. Distinguish between key ID, secret, client ID, and user identity.
5. Map a key to a client identity and configure permissions following the principle of least privilege.
6. Store, verify, rotate, revoke, and monitor API keys securely.

## 2. Distinguishing API key, key ID, client ID, and user identity

These concepts are related to one another but cannot be used interchangeably.

| Component | Meaning | Is it a secret? |
|---|---|---|
| API key secret | The secret part proving the caller possesses the credential | Yes |
| Key ID (kid) | Identifies a key record for lookup and revocation | Usually no |
| Client ID | Stable identifier of the integrating application or service | Usually no |
| User ID | Identifies an end user | Not a credential |
| Tenant ID | Identifies an organization or data boundary | Not a credential |
| Scope/permission | The range of actions granted to the client | Not a secret; integrity must be protected |
| Key record | Record managing the state, client, permissions, and metadata of the key | Security data; access must be restricted |

A single client can have multiple API keys. For example, the `billing-worker` service has one key for staging and one key for production; during rotation, it may temporarily have two active production keys at the same time. Keys have different `key_id` values but map to the same `client_id`.

```mermaid
flowchart TD
    A["Request with API key"] --> B["Parse prefix and key ID"]
    B --> C["Look up key record"]
    C --> D["Verify secret"]
    D --> E["Identify client identity"]
    E --> F["Load status, tenant, and permissions"]
    F --> G["Authorization by operation and object"]
    G --> H["Process request and record audit"]
```

### 2.1. An API key identifies the client, not automatically the end user

An API key typically answers the question: "Which application or service is calling the API?". It does not necessarily answer: "Which user is performing the action?".

For example, a partner application sends a request to create an order using the partner's key. The system can identify the client as `partner-order-sync`. If the action is performed on behalf of a user, the user identity needs to be authenticated using an appropriate mechanism, such as OAuth 2.0/OIDC or a verifiable delegation token.

You should not trust an arbitrary header such as `X-User-Id` to conclude who the user is. The client can modify that value on its own. If the business logic needs to record the user who initiated the action, there must be clear proof of identity and delegation relationship.

### 2.2. Client identity does not equal permission to access all data

Successful authentication indicates that the credential is valid and bound to a client. Authorization must still check:

- Is the client allowed to call this operation?
- Is the client allowed to access the specific object or tenant?
- Is the client allowed to read or modify the specific properties?
- Does the current business state allow the action?
- Are there any additional limits, time windows, or conditions?

A key with the `orders:read` scope does not mean the client is allowed to read every order. The server must still check whether the object falls within the scope assigned to the client. This is an important point to prevent BOLA/IDOR and cross-tenant access.

## 3. Entropy: the unpredictability of an API key

Entropy expresses the uncertainty of a random value. For an API key generated uniformly from a space of N values, the maximum entropy is:

\[
H = \log_2(N)
\]

If each character is chosen independently and uniformly from an alphabet of A characters and the key has L characters:

\[
H = L \times \log_2(A)
\]

The greater the entropy, the larger the search space and the harder it is to guess the key, assuming the generation source is truly random and not exposed.

### 3.1. Examples of bits of entropy

| Representation | Length | Entropy when uniformly generated |
|---|---:|---:|
| Hexadecimal | 32 characters | 128 bits |
| Hexadecimal | 64 characters | 256 bits |
| Base64url of 16 bytes | 22 characters, no padding | 128 bits |
| Base64url of 32 bytes | 43 characters, no padding | 256 bits |
| Digits only | 20 digits | About 66.4 bits |
| Lowercase letters only | 32 characters | About 150.4 bits |

String length alone does not determine entropy. A 64-character string constructed from a timestamp, client name, and sequence number can have almost no secret entropy. Conversely, 32 bytes generated independently by a CSPRNG contain 256 bits of entropy before being encoded into a string.

### 3.2. Length recommendations

For an API key acting as a bearer secret, at least 128 bits of entropy from a cryptographic random source should be used. In new designs, using 256 bits of entropy is usually a simple choice with a large safety margin and low storage/transmission overhead.

For example, generating 32 random bytes:

\[
32 \text{ bytes} \times 8 = 256 \text{ bits}
\]

When encoded in unpadded Base64url, 32 bytes are typically represented as 43 characters. Prefix characters such as `ak_live_` or the key ID part help with classification and lookup; they do not count toward the entropy of the secret.

Do not arbitrarily increase length while ignoring the quality of the random source. A 256-bit secret taken from `java.util.Random` does not become secure just because it is long.

### 3.3. Guessing probability and collisions

If a secret has b bits of entropy and an attacker tries q independent values, the probability of guessing correctly when q is much smaller than the search space can be approximated as:

\[
P \approx \frac{q}{2^b}
\]

With a 256-bit secret, brute-force guessing is impractical. However, high entropy does not help if the key is obtained from logs, source code, leaked environment variables, or a compromised server.

If the system has many keys, the possibility of duplicates must also be considered. With n values chosen randomly from a space of \(2^b\), the collision probability is approximated by the birthday bound:

\[
P_{\text{collision}} \approx \frac{n(n-1)}{2^{b+1}}
\]

With a 256-bit secret, the risk of random collision is negligible at normal scale. The key ID should also be generated randomly with sufficient length and have a unique constraint in the database; if a duplicate ID is detected, regenerate it before saving.

## 4. Using a CSPRNG to generate keys

A CSPRNG (Cryptographically Secure Pseudorandom Number Generator) produces values that are hard to predict even if an attacker knows part of the output. The generator needs to be seeded and managed by the runtime or operating system through a secure mechanism.

In Java, use `java.security.SecureRandom`. Do not use the following sources to create secrets:

- `java.util.Random`.
- `Math.random()`.
- Timestamps, sequence numbers, or auto-incrementing IDs.
- Concatenating application name, email, tenant ID, or user data.
- Hashes of public data or a fixed string.
- Self-constructed UUIDs from predictable fields.

`UUID.randomUUID()` in Java uses the platform's secure random source, and UUIDv4 has 122 random bits. However, when designing API keys, explicitly generating the number of entropy bytes with `SecureRandom` provides clearer control over the length and purpose of the secret.

### 4.1. Generating a 256-bit secret in Java

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class ApiKeyGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private ApiKeyGenerator() {
    }

    public static String generateSecret() {
        byte[] secretBytes = new byte[32]; // 32 bytes = 256 bits
        RANDOM.nextBytes(secretBytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secretBytes);
    }
}
```

`SecureRandom` generates random bytes; Base64url is simply a representation of those bytes into a string safe for headers and transport systems. Base64 encoding does not increase entropy.

You should create a shared `SecureRandom` instance according to platform guidelines rather than seeding it manually with a timestamp. Do not call `setSeed()` with an application-generated value to replace secure seeding. If FIPS compliance or a specific crypto provider is required, configure and verify the provider according to the deployment environment standards.

### 4.2. Generating a separate key ID

The key ID is used to look up the record, not as a secret. You can generate 12 random bytes and Base64url-encode them:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class KeyIdGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private KeyIdGenerator() {
    }

    public static String generateKeyId() {
        byte[] idBytes = new byte[12]; // 96 bits
        RANDOM.nextBytes(idBytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(idBytes);
    }
}
```

You should not use `client_id` or `tenant_id` as a secret. Business IDs can be public in logs or requests, are structured, and can be predictable. A random key ID helps locate the right key record without disclosing internal information.

### 4.3. Creating an identifiable key format

An operationally convenient format can be:

```text
ak_live_<key-id>.<secret>
ak_test_<key-id>.<secret>
```

Where:

- `ak`: credential type is API key.
- `live` or `test`: environment label to help detect mix-ups.
- `key-id`: public identifier to look up the key record.
- `secret`: 256-bit random secret value.

The prefix and key ID do not replace status checks. The server must determine the actual environment and policy from trusted configuration. Do not allow callers to change `test` to `live` and be granted production permissions.

Do not put customer names, emails, tenants, scopes, or permissions into the secret. That information belongs in server-side metadata and needs to change independently of the credential.

### 4.4. Do not design your own random generator

Do not write a custom PRNG algorithm, and do not use string concatenation or simple hashing to "obfuscate" a predictable value. Use the language's standard crypto APIs and platform-supported providers.

If keys are generated across multiple nodes, each node must use the environment's secure entropy source. Do not clone PRNG state or snapshot VMs/containers in a way that causes multiple instances to produce the same random sequence, and do not initialize generators with the same seed via deployment configuration.

## 5. API key format and transmission

### 5.1. Transmitting via header

Typically, an API key is sent via a custom header such as `X-API-Key`. Some systems use `Authorization: Bearer ...`. A clear convention should be chosen to avoid confusing API keys with OAuth access tokens or other bearer credentials.

Whichever header is chosen, requests must travel over HTTPS/TLS. Do not send API keys in query strings because URLs often appear in access logs, proxy logs, browser history, analytics, traces, and the `Referer` header.

Do not transmit keys via:

- Query parameters or URL fragments.
- Error contents or exception messages.
- Filenames, branch names, or commit messages.
- Unprotected metadata fields.
- API request bodies without a clear business reason.
- Cookies if the system has not designed appropriate CSRF protection and cookie management.

### 5.2. API keys in browser and mobile applications

A secret embedded in a JavaScript bundle, mobile binary, source map, or configuration file distributed to clients cannot be considered a long-term secret. Users can download the application, inspect the bundle, or observe requests to extract the key.

If it is necessary to identify a public application, a publishable key with very restricted permissions and clear limits may be issued. A publishable key must not be used as the sole proof to allow privileged operations, reading private data, or accessing internal systems.

For operations requiring user identity, browser/mobile apps should use appropriate login mechanisms and short-lived tokens. Backend secrets need to be kept on the server or in a secret manager.

### 5.3. Do not confuse encoding with security

Base64url only encodes representation. It does not encrypt the secret and does not prevent readers from recovering the value. A prefix is not a protection mechanism either. The secret needs to be protected by TLS in transit, stored securely, and not displayed again after issuance.

## 6. Storing API keys and verifying secrets

### 6.1. Display the secret only once

When creating a key, the system needs to:

1. Generate the key ID and secret using a CSPRNG.
2. Create a key record bound to the client and policy.
3. Compute the verifier for storage.
4. Save the metadata and verifier in a consistent transaction.
5. Display the full key exactly once to the user authorized to create it.
6. Prompt the user to store the key in a secret manager or approved storage location.
7. Not provide a function to read the secret back after closing the key-issuance screen.

If a user loses the secret, create a new key and revoke the old key according to procedure. Plaintext cannot be recovered from a one-way verifier, and that is intentional for security.

### 6.2. Store a verifier instead of plaintext

Because an API key is randomly generated with high entropy, a one-way digest can be stored for verification. For example, store the SHA-256 of the secret or HMAC-SHA-256 with a server-side secret key managed in a KMS/secret manager.

The weak-password storage model should not be applied directly to API keys. User passwords typically have low entropy and require slow password hashing such as Argon2id, scrypt, or bcrypt. An API key generated uniformly with 256 bits of entropy has different characteristics: brute-forcing is impractical; SHA-256 or HMAC-SHA-256 can be suitable for creating the verifier. The specific decision should be based on the threat model and key management requirements.

Example HMAC verifier:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;

public final class ApiKeyVerifier {
    private ApiKeyVerifier() {
    }

    public static byte[] calculateVerifier(
            byte[] serverPepper,
            String secret
    ) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        SecretKeySpec key = new SecretKeySpec(
                serverPepper,
                "HmacSHA256"
        );
        mac.init(key);

        return mac.doFinal(secret.getBytes(StandardCharsets.US_ASCII));
    }
}
```

`serverPepper` is the system's dedicated HMAC key, not stored in the same database as the key records. This key must be managed in a KMS or secret manager, have restricted access permissions, and have a rotation procedure. If a pepper is not used, SHA-256 of a random secret with sufficient entropy remains a verifier option to consider.

Do not use two-way encryption to store keys merely to display them again to users. If the system strictly must be able to recover credentials for a special integration, that is a separate secret-storage design with different risks and controls, not a default reason to store plaintext API keys.

### 6.3. Verification using key ID and constant-time comparison

With the `ak_live_<key-id>.<secret>` format, the server can:

1. Validate structure, prefix, and length.
2. Extract the key ID and secret.
3. Look up the key record by key ID.
4. Check that the key exists, is active, matches the environment, and is not expired.
5. Compute the verifier from the received secret.
6. Compare the verifier using constant-time comparison.
7. If valid, load the client identity and permissions.
8. Record the authentication event in a way that does not log the secret.

Example byte array comparison:

```java
import java.security.MessageDigest;

boolean valid = MessageDigest.isEqual(
        storedVerifier,
        candidateVerifier
);
```

Do not use normal string comparison or a hand-written loop that stops at the first differing byte for secret verifiers. Standard crypto libraries provide appropriate comparison functions. Avoid overly detailed error responses that reveal whether a key ID exists, especially on public endpoints.

### 6.4. Parsing the key before verification

The parser needs to reject malformed formats, overly long strings, or invalid characters before performing deep queries. Do not accept multiple different representations unless necessary; a canonical format helps reduce parsing errors and ambiguity.

Whether the key ID does not exist, the secret is wrong, or the key is expired or revoked, the public response should follow a uniform convention. Internal logs can categorize the reason for investigation without logging the secret, and log read permissions should be restricted.

## 7. Key records and mapping to client identity

A key record can be designed with the following conceptual structure:

| Field | Purpose |
|---|---|
| `key_id` | Random, unique identifier of the key |
| `client_id` | Client/service principal owning the key |
| `environment` | `test`, `staging`, or `live` according to policy |
| `secret_verifier` | Digest or HMAC verifier of the secret |
| `verifier_version` | Version of the algorithm or pepper key used for verification |
| `status` | `active`, `expired`, `revoked`, `pending` |
| `scopes` | Functional permissions granted |
| `tenant_binding` | Tenant or data scope the client is allowed to use |
| `created_at` | Creation timestamp |
| `expires_at` | Expiration timestamp, if any |
| `revoked_at` | Revocation timestamp |
| `last_used_at` | Most recent usage timestamp |
| `created_by` | Principal authorized to create the key |
| `description` | Integration purpose, containing no secret |

A separate client record can contain `client_id`, integration name, owner, contact, status, tenant, allowed API groups, and quota policy. Multiple key records can reference the same client record.

### 7.1. Do not embed permissions in the key

Permissions and status should live in server-side metadata, not be inferred from the secret string. If a key is granted the wrong scope or a client changes permissions, the system can update metadata or revoke the key without redesigning the credential format.

Avoid embedding information such as roles, admin privileges, tenant lists, financial limits, client-declared expiration times, or client-controlled active/revoked status.

The environment prefix only helps classify and reduce mix-ups; the server must still check the environment from configuration and the key record.

### 7.2. Each client can have multiple keys

Allowing multiple keys to belong to the same client helps:

- Rotate without interrupting integrations.
- Separate keys by environment or workload.
- Separate permissions by API group.
- Revoke a leaked key without affecting all of the client's integrations.
- Track which key is being used and by which component.

Avoid using a single shared key across multiple independent applications. During an incident, a shared key makes the blast radius hard to determine, and revocation can disrupt multiple parties.

### 7.3. Do not trust client-submitted client IDs

If a request contains `X-Client-Id`, the server must not use this value as an independent authentication source. The trusted client ID must be derived from the verified key record or an equivalent machine identity mechanism.

If the client sends `tenantId`, the server must check whether that tenant is within the scope granted to the client. For many systems, the tenant context should be taken from verified metadata and propagated internally in a controlled manner.

## 8. Authorization after client identification

After verifying the key, the system has a client principal. The next step is checking permissions on the operation and resource.

### 8.1. Functional authorization

Examples:

| Client | Permissions |
|---|---|
| `invoice-exporter` | `invoices:read`, `invoices:export` |
| `order-sync` | `orders:read`, `orders:create` |
| `refund-worker` | `refunds:create`, `refunds:read` |

Do not grant `admin:*` just to make an integration work. Each client should only have the permissions necessary for its registered task.

### 8.2. Object and tenant authorization

Functional scope is not sufficient to determine object access. A client with `invoices:read` permission may still only be allowed to read invoices for one tenant, one customer group, or a specific set of objects.

The server needs to check the relationship between the client principal, the tenant bound to the client, the requested object, the action being performed, and business states/conditions.

Do not rely on hard-to-guess UUIDs as a substitute for authorization. An object ID is not proof of ownership.

### 8.3. Combining API keys with OAuth, mTLS, or HMAC

API keys fit many simple integrations, but they are not the only solution:

- **OAuth 2.0 client credentials:** suitable when time-limited access tokens, scopes, and centralized authorization issuance are needed.
- **mTLS:** authenticates the client using certificates at the TLS layer, suitable for service connections with certificate identity requirements.
- **HMAC request signing:** verifies request integrity and origin using a signature, timestamp, and nonce; requires anti-replay design.
- **OIDC/user token:** suitable when actions need to be tied to user identity or delegated permissions.

API keys can be combined with other mechanisms based on risk level. For example, an API key identifies the integration, while an OAuth access token identifies short-lived access or user delegation. Avoid creating multiple credentials without clearly defining the responsibility of each type.

## 9. API key lifecycle

An API key must have a clear management lifecycle from request to revocation.

### 9.1. Key issuance

The issuance process should determine:

1. Who is authorized to request and approve the integration?
2. Which client will own the key?
3. Which environment is the key for?
4. Which endpoints and scopes are needed?
5. Which tenant or data is allowed to be accessed?
6. What are the quotas and expiration date?
7. Who is responsible for storing the secret and handling leaks?

Key creation must be audited. A user authorized to create keys does not necessarily have permission to grant every scope or create production keys.

### 9.2. Display and distribution

The secret should only be displayed once after creation. Send the key through an approved channel and restrict who can view it. Do not paste keys into tickets, public chats, broad distribution emails, or configuration files committed to a repository.

Encourage consumers to store keys in a secret manager or the deployment platform's secret store. Secret read permissions should only be granted to workloads that need to use them.

### 9.3. Zero-downtime rotation

A rotation process typically includes:

1. Create a new key for the same client with appropriate permissions and environment.
2. Distribute the new key via a secret manager.
3. Update the workload to use the new key.
4. Confirm successful requests using the new key and monitor for errors.
5. Keep the old key for a short, predetermined transition window.
6. Revoke the old key.
7. Verify the old key is no longer used.
8. Record the rotation outcome.

Do not keep two keys active indefinitely just because the consumer has not switched over. Have a deadline and an owner for each rotation cycle.

### 9.4. Emergency revocation

When a key is leaked or shows signs of abuse:

- Mark the key as `revoked` and reject authentication as soon as the policy takes effect.
- Identify the client, tenant, scopes, and endpoints that were accessed.
- Inspect logs and audit events to estimate the blast radius.
- Issue a new key if the integration still needs to operate.
- Investigate the leak path and remove the secret from the exposure source if possible.
- Review related credentials, accessed data, and executed transactions.
- Record the decision, handler, and revocation timestamp.

If a key is leaked in Git history, deleting the file in a new commit does not invalidate the old secret. You must revoke or rotate the key, then handle history and copies according to the organization's procedure.

### 9.5. Expiration and inactive keys

Keys should have an expiration date or re-verification policy appropriate to the risk level. Keys unused for a long time need to be reviewed, because they can be forgotten credentials that still retain permissions.

Do not automatically revoke a key based solely on a short period of inactivity if doing so could disrupt business operations. There should be alerts, owner confirmation, and an advance notification process.

## 10. Protecting keys in systems and pipelines

API keys can leak in many places beyond application code. The entire path of the credential must be examined.

### 10.1. Common leak sources

- Public repositories or internal repositories with overly broad read access.
- `.env` files, YAML, deployment configs, or Docker images.
- CI/CD logs, build output, test reports, and artifacts.
- Shell history, command-line arguments, and process listings.
- Access logs, reverse proxies, API gateways, and distributed tracing.
- Error reports, crash dumps, analytics, or support tickets.
- Browser local storage, JavaScript bundles, and source maps.
- Screenshots, onboarding docs, or code examples.
- Backups and database exports containing plaintext secrets.

### 10.2. Protection rules

- Store secrets in a secret manager or approved credential management system.
- Inject secrets into workloads via appropriate mechanisms; avoid baking them into images or source control.
- Mask sensitive values in CI/CD and check logs after pipeline changes.
- Do not log API keys; if correlation is needed, only log the key ID or a safely designed fingerprint.
- Restrict secret read permissions by workload identity and least privilege.
- Encrypt backups and restrict access permissions.
- Scan for secrets in repositories and pipelines.
- Revoke keys immediately when there is evidence of exposure.

### 10.3. Do not log full request headers

Logging middleware often logs headers for troubleshooting. Configure it to strip or mask `X-API-Key`, `Authorization`, and other sensitive headers. Check logs at gateways, load balancers, applications, tracing agents, and third-party systems as well.

If you need to know which key was used, log `key_id`, `client_id`, endpoint, authentication result, and correlation ID. Do not log the secret or verifier.

## 11. Rate limits, quotas, and abuse prevention

API keys help distinguish clients to apply resource policies. However, a key does not prevent DoS or abuse by itself.

Limits should exist across multiple dimensions:

- Key ID to detect abuse of a single credential.
- Client ID to enforce overall limits for an integration.
- Tenant to protect fairness across organizations.
- Endpoint or operation group to limit expensive operations.
- Source IP or network as an additional signal, not as the sole identity.

For example, `invoice-exporter` may be allowed to call the invoice-reading API frequently but only export up to a certain number of batches within a period. A leaked key must not be allowed to consume unlimited resources or incur unbounded third-party service costs.

Rate limits must be enforced on the server/gateway with appropriate consistent state. Do not trust a client-sent header like `X-RateLimit-Remaining` to decide limits. A `429 Too Many Requests` response can include `Retry-After` so the consumer knows when to retry.

## 12. Authentication errors and API responses

Error behavior needs to be consistent and must not disclose internal information.

| Situation | Common response | Notes |
|---|---|---|
| Missing key | `401 Unauthorized` | No valid credential provided |
| Wrong or nonexistent key | `401 Unauthorized` | Do not disclose whether the key ID exists |
| Expired or revoked key | `401 Unauthorized` | Record the reason in internal audit logs |
| Valid key but insufficient permissions | `403 Forbidden` | Client is authenticated but not permitted |
| Limit exceeded | `429 Too Many Requests` | May return `Retry-After` |
| Malformed request schema | `400 Bad Request` or equivalent convention | Do not include the secret in error messages |
| Structurally valid data violating business rules | `409` or `422` depending on semantics | Keep error codes stable |

Do not echo back the API key, secret verifier, header contents, or details of how the system looks up keys. Do not distinguish too granularly between "valid key ID but wrong secret" and "nonexistent key ID" in public responses if doing so helps enumerate credentials.

## 13. Testing API key security

Testing needs to cover key generation, verification, client mapping, and authorization.

### 13.1. Testing the key generator

- Verify the secret has exactly 32 random bytes before encoding.
- Verify output matches the format and contains no characters outside the allowed alphabet.
- Verify key IDs have a unique constraint.
- Verify it is not seeded with a timestamp or fixed value.
- Verify two generations do not produce the same secret across test runs.
- Review code to confirm `SecureRandom` is used, not an insecure PRNG.

Entropy cannot be proven simply by generating a few thousand keys and observing that they look different. The important evidence is the algorithm, crypto API, provider configuration, and seed management.

### 13.2. Testing verification

- Valid keys are authenticated.
- A secret altered by one character is rejected.
- A nonexistent key ID is rejected.
- Expired and revoked keys are rejected.
- Test-environment keys cannot be used in production.
- A key belonging to client A is not mistakenly mapped to client B.
- Missing, duplicate, overly long, or malformed headers are handled consistently.
- Verifier comparison uses an appropriate constant-time function.

### 13.3. Testing authorization

- A client without the scope cannot call the operation.
- A client with the scope is still denied for objects outside its tenant.
- A client cannot modify owner, tenant, role, or system state.
- A client cannot escalate privileges by sending another client ID.
- Sensitive actions follow workflow and approval rules.
- A workload's key cannot be used in place of a user identity.

### 13.4. Testing operations

- Rotation allows controlled transition.
- Key revocation takes effect within the defined target time.
- Secrets do not appear in logs, traces, errors, or artifacts.
- Rate limits apply properly by key, client, tenant, and endpoint.
- Audit events are sufficient to identify which key/client called the API.
- The system handles temporary unavailability of the key store or KMS safely.

## 14. Monitoring and abuse detection

After issuing keys, how keys are used needs to be monitored. Useful signals include:

**Authentication:**

- Sudden spikes in failed authentication attempts.
- One key ID being used from multiple unusual locations or networks.
- Expired or revoked keys continuing to be tried repeatedly.
- A client suddenly changing user agent, IP, or request patterns.

**Authorization:**

- A client frequently calling operations outside its scope.
- Accessing objects outside its tenant or many unrelated IDs.
- Many requests rejected due to invalid workflows or properties.

**Resources:**

- Request rate, concurrency, p95/p99 latency, and `429` rate.
- Number of exports, batches, uploads, or high-cost operations.
- Downstream service costs and quota consumption per client.

**Key lifecycle:**

- Keys approaching expiration.
- Keys inactive for a long period.
- Overdue rotations.
- Keys created or revoked outside expected schedules.
- Multiple keys for the same client having overly broad permissions.

Logs should record `key_id`, `client_id`, endpoint, timestamp, authentication result, authorization result, correlation ID, and network information at the necessary level. Do not log secrets, sensitive headers, or full payloads unless necessary.

Alerts need owners and handling procedures. An alert that a key is used from multiple network regions may require checking deployment schedules or NAT before concluding the credential was leaked.

## 15. Example API key authentication flow in Java

A conceptual processing flow can be organized into steps:

1. Middleware receives the `X-API-Key` header.
2. Parser validates the format and extracts `key_id` along with `secret`.
3. Repository looks up the key record using `key_id`.
4. Service verifies `secret` against the stored verifier.
5. Service checks status, environment, expiration date, and client.
6. System creates a trusted client principal.
7. Security layer checks functional and object permissions.
8. Controller/service handles business logic.
9. Audit records the client, key ID, endpoint, and result.

Example pseudocode:

```java
public Authentication authenticateApiKey(String presentedKey) {
    ParsedApiKey parsed = parser.parse(presentedKey);

    ApiKeyRecord record = repository
            .findByKeyId(parsed.keyId())
            .orElseThrow(InvalidApiKeyException::new);

    if (!record.isActiveAt(clock.instant())) {
        throw new InvalidApiKeyException();
    }

    byte[] candidate = verifier.calculate(parsed.secret());
    if (!MessageDigest.isEqual(record.secretVerifier(), candidate)) {
        throw new InvalidApiKeyException();
    }

    ClientRecord client = clientRepository
            .findActiveById(record.clientId())
            .orElseThrow(InvalidApiKeyException::new);

    return clientAuthenticationFactory.create(client, record);
}
```

This is pseudocode to explain the responsibilities of each layer, not a complete implementation. In a real application, it is necessary to handle provider/KMS errors, short-lived caching of key status with revocation capability, protection against timing/lookup enumeration, environment checks, authentication rate limiting, and auditing. Do not let exceptions contain `presentedKey` or the secret.

### 15.1. Creating a principal instead of passing the key string across the application

After authentication, create a strongly typed principal, such as `ClientPrincipal`, containing `clientId`, `keyId`, `tenantBindings`, `scopes`, and necessary metadata. Controllers or services receive the principal from the security context.

Do not pass the raw API key into business services. This reduces the risk of the secret accidentally being logged, thrown in exceptions, or traced, and ensures authorization uses verified data.

### 15.2. Caching and revocation

If verification results are cached, the cache needs an appropriate TTL and an invalidation mechanism when a key is revoked or permissions change. Caching for too long lets revoked keys continue working after the database has been updated.

For systems requiring rapid revocation, short caches, event invalidation, or centralized status checks can be used. When the key store or KMS fails, a fail-closed policy should be defined for credential authentication; do not automatically allow requests just because the key could not be checked.

## 16. Design and operations checklist

Before deploying API keys to production, verify:

- [ ] Secrets are generated using a CSPRNG such as Java `SecureRandom`.
- [ ] Secrets have at least 128 bits of entropy; new designs prefer 256 bits.
- [ ] Key ID and secret are separated; key ID is used only for lookup.
- [ ] Client ID is derived from the verified key record, not trusted from client-sent values.
- [ ] API keys are bound to a clear client, environment, and owner.
- [ ] Functional, object, property, and tenant permissions are checked separately.
- [ ] Secrets are displayed only once and not stored in plaintext.
- [ ] Verifiers are stored using hash/HMAC appropriate to the threat model.
- [ ] Verifier comparison uses a constant-time primitive.
- [ ] Requests travel over TLS and keys are not placed in URLs.
- [ ] Secrets are not embedded in browser bundles, mobile binaries, or repositories.
- [ ] Logs, traces, CI/CD, and error reports mask credentials.
- [ ] Expiration, rotation, revocation, and a responsible owner are in place.
- [ ] Rate limits exist per key/client/tenant/endpoint.
- [ ] Audit events and alerts for anomalous behavior are in place.
- [ ] Tests exist for invalid keys, revoked keys, wrong environments, wrong scopes, and cross-tenant access.
- [ ] An incident response procedure exists for leaked keys.

## 17. Conclusion

API keys need to be generated from a cryptographic random source with sufficient entropy, represented in a consistent format, and managed as a bearer secret. Using `SecureRandom` to generate the secret, separating the key ID from the secret portion, and storing only the verifier helps reduce the risk of key guessing or credential database exposure.

The key ID assists with record lookup; the client ID identifies the application or service owning the key; user identity is a separate identity layer. After verifying the secret, the server must map the key to a trusted client principal and then continue checking permissions by operation, object, tenant, property, and business state.

A secure API key also requires a clear lifecycle: controlled issuance, one-time display, proper storage, rotation, expiration, revocation, auditing, and monitoring. Only when these steps are combined with TLS, authorization, resource limits, testing, and monitoring does an API key become a client identification mechanism that can be operated safely in an API system.

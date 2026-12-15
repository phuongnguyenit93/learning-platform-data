# Credential Creation

## 1. What Is a Credential in HMAC Request Authentication?

When a partner calls an HTTP API using **HMAC request authentication**, both parties need a **credential** to bind the client identity to the ability to generate and verify signatures. A credential is not merely an "API secret" string: it is a **lifecycle record** consisting of client identity, key version, algorithm, secret material or secret reference, state, and usage policy.

Example of an HTTP request from a client:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: k-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

This is a **test request**: a fixed timestamp and nonce are unsuitable for production, and the signature here is a placeholder. In a real system, the client sends the **client ID and key ID** so the server selects the corresponding secret, reconstructs the canonical request from the HTTP method, URI, signed headers, and body bytes, and then computes the expected HMAC.

The **"Credential Creation"** lesson belongs to the **Credential lifecycle** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. This module designs HTTP request authentication using HMAC with a shared secret and a canonical request containing the method, URI, headers, or body; signature verification, replay prevention using timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Lesson objectives:**

- Correctly identify the components of an **HMAC credential** and distinguish public identifiers from secret keys.
- Generate a **shared secret with sufficient entropy** using a CSPRNG; generate a unique key ID and never use the key ID as a secret.
- Create metadata and key material securely following **a stateful provisioning workflow**.
- Design **secret storage, one-time delivery, proof-of-possession confirmation, activation, auditing, and rollback capability**.
- Use **Java 17** to generate credentials, encode/decode key bytes in the exact format, and test HMAC against golden vectors.
- Handle client registration, tenant isolation, key rotation, revocation, failures between two storage systems, and race conditions during concurrent credential creation.
- Distinguish **credential creation**, **HMAC authentication**, **replay prevention**, **authorization**, and **idempotency**.

**Guiding rule:** credential creation must produce **an authentication capability with a well-defined scope**, and must never automatically grant access to all resources.

## 2. Components That Make Up an HMAC Credential

A credential for the **HMAC-SHA256-CREDENTIAL-V1** example can be described by:

| Component | Example | Secret? | Role |
| --- | --- | --- | --- |
| `principalId` | `partner-42` | Not a secret; still metadata that must be protected | Internal identity after authentication |
| `clientId` | `client-42` | No | Server-registered ID for the client |
| `keyId` | `k-2026-11-A` | No | Selects the key version for rotation |
| `algorithm` | `HmacSHA256` | No | Fixed MAC algorithm per the contract |
| `sharedSecret` | 32 random bytes | **Yes** | Symmetric HMAC key |
| `secretFormat` | `BASE64URL_NOPAD_256` | No | Key representation upon provisioning |
| `secretLocator` | `vault://hmac/client-42/...` | Reference, not the raw key | Protected location of the key |
| `status` | `PENDING / ACTIVE / REVOKED` | No | Lifecycle state |
| `verifyFrom` | UTC timestamp | No | Start time for accepting signatures |
| `verifyUntil` | UTC timestamp | No | Expiration time for verification eligibility |
| `createdBy` | Workload identity of the provisioning service | Sensitive metadata | Auditing |
| `scopes` | `payments:create` | Not a secret | Permission policy, not automatically granted by HMAC |

**Distinguish two categories of data:**

```text
Public / metadata:
  clientId, keyId, algorithm, lifecycle state, timestamps

Secret material:
  raw HMAC shared secret bytes

Operational identity:
  principalId, tenantId, scopes, key ownership
```

An attacker who knows `clientId` and `keyId` generally **cannot compute an HMAC** without the secret. However, if they know the client's raw secret, the attacker can craft requests with a fresh timestamp/nonce and a valid signature until the credential is invalidated.

### 2.1. A Credential Does Not Equal Access Permissions

`client-42` can sign a valid request to:

```http
POST /v1/payments?merchantId=m-99 HTTP/1.1
```

A valid HMAC only authenticates **the party holding `client-42`'s secret**. The authorization layer must still check **whether `client-42` is permitted to create a payment for merchant `m-99`**. You must not grant `admin` or access to all tenant resources simply because provisioning created a credential successfully.

### 2.2. One Client Can Have Multiple Credentials

A client must be able to use multiple key versions during rotation:

```text
client-42
  ├── k-2026-10 : VERIFY_ONLY
  └── k-2026-11 : ACTIVE

client-99
  └── k-2026-11 : ACTIVE (a different key, same keyId text if policy allows)
```

If key IDs are not globally unique, the resolver must look up by the **tuple `(clientId, keyId)`**. Never take a bare `keyId` from HTTP and infer the principal if multiple clients can share the same ID.

## 3. Threat Model of Credential Creation

Creating a credential is a high-privilege operation: it can produce a key that a partner uses to sign new requests.

| Risk | Example | Critical Control |
| --- | --- | --- |
| **Weak secret generation** | Timestamp or `Random` used as key | CSPRNG and length policy |
| **Client chooses a predictable secret** | `password123` or merchant name | Server-side generation/entropy policy |
| **Creating a credential for the wrong tenant** | Admin API attaches the wrong principal | Authorization on target client before creation |
| **Key ID collision** | Two key records share `clientId,keyId` | Database unique constraint and generation retry |
| **Writing secrets to logs** | Provisioning service prints response/exception | Redaction, avoid logging secrets |
| **Leaving secrets in source/container images** | Hardcoding `application.yml` | Secret manager and identity-based delivery |
| **Partial provisioning success** | Metadata is ACTIVE while key is not written | PENDING workflow and compensation |
| **Secret exposure during client delivery** | URL query, chat, ticket, public email | Authenticated channel + TLS + one-time delivery |
| **Activation before the client receives the key** | Client fails to sign, production downtime | Proof-of-possession/enrollment validation |
| **Key creation API lacks authorization checks** | Caller creates keys for another client | RBAC/ABAC, approval, and audit |
| **Rotation accidentally overwrites the old key** | Replacing bytes while keeping the same key ID | Immutable key material per version |
| **Revocation fails to propagate to caches** | An API pod keeps accepting the old key | Revocation propagation and cache invalidation |
| **Creating multiple credentials on request retry** | Provision endpoint returns timeout | Idempotency on credential creation |
| **One secret shared across multiple clients** | Compromising one client compromises the whole system | Separate keysets, limit blast radius |

In the design, you must decide **who has permission to create**, **for which principal**, **where the secret appears**, **which state is authoritative after failure**, and **how to revoke**.

## 4. Credential Creation Contract: Inputs and Outputs

A provisioning API should accept only **necessary metadata**, and not allow callers to arbitrarily supply key material or lifecycle state unless authorized.

Example request from an operator authorized to administer the client:

```http
POST /internal/clients/client-42/credentials HTTP/1.1
Content-Type: application/json
Authorization: <short-lived-admin-credential>
Idempotency-Key: provision-client-42-2026-11

{
  "algorithm": "HMAC-SHA256",
  "purpose": "HTTP_REQUEST_AUTH",
  "requestedActivation": "AFTER_PROOF_OF_POSSESSION"
}
```

This is an **illustrative internal API**, not an HTTP-standardized endpoint. The caller **does not choose** the secret, `principalId`, target secret store path, or `ACTIVE` status without going through policy.

A metadata response after creation (without returning the secret through ordinary read endpoints) could be:

```json
{
  "clientId": "client-42",
  "keyId": "k-JU9Tk9jv7N5aNpdB7k-7TA",
  "algorithm": "HmacSHA256",
  "secretFormat": "BASE64URL_NOPAD_256",
  "status": "PENDING_DELIVERY",
  "deliveryMethod": "ONE_TIME_PROTECTED_CHANNEL"
}
```

The key ID here is **an example**, not a guaranteed output of the algorithm in the code below. In a real implementation, the ID must conform to the published grammar.

### 4.1. Never Return Secrets in GET/List APIs

`GET /clients/client-42/credentials` should return only **key ID, state, validity, owner, and audit metadata**, never the raw secret or Base64 secret.

When the client needs to receive the secret, use **a separate authenticated, time-bounded delivery flow**, and avoid storing plaintext in response caches, browser history, URL queries, or debug logs. There must be a plan for handling cases where the response carrying the secret is lost in transit.

### 4.2. Creation and Activation Are Two Distinct Milestones

A credential **created in storage** is not necessarily **allowed to verify requests yet**:

```text
requested -> generated -> stored -> delivered -> confirmed -> ACTIVE
```

If activation occurs before the recipient receives the key, the client may be unable to use the API and operators will struggle to diagnose which step failed.

When secure registration assurance is needed, the client can be required to perform **proof-of-possession** with a fresh challenge before transitioning to `ACTIVE`. A later section clarifies the limits of this step.

## 5. Credential Lifecycle State Machine at Creation Time

Do not rely solely on a boolean `enabled=true/false`. Use states that clearly describe provisioning progress and signing/verification eligibility:

```mermaid
flowchart TD
    A[REQUESTED] --> B[PENDING_GENERATION]
    B --> C[STORED]
    C --> D[PENDING_DELIVERY]
    D --> E[PENDING_ACTIVATION]
    E --> F[ACTIVE / SIGN_AND_VERIFY]
    F --> G[VERIFY_ONLY]
    G --> H[REVOKED / EXPIRED]
    B -- Failure --> X[FAILED / cleanup]
    C -- Failure --> X
    D -- Delivery lost --> Y[Reissue workflow or revoke and recreate]
    E -- Enrollment timeout --> Y
    F -- Compromise --> H
```

Illustrative state definitions:

| State | Secret in storage? | Client allowed to sign business requests? | Server verifies business requests? |
| --- | --- | --- | --- |
| `REQUESTED` | Not yet certain | No | No |
| `PENDING_GENERATION` | Not yet / generating | No | No |
| `STORED` | Yes | No | No |
| `PENDING_DELIVERY` | Yes | Not yet | No |
| `PENDING_ACTIVATION` | Yes, client may have received it | Only proof-of-possession per flow | No, except enrollment endpoint |
| `ACTIVE` | Yes | Yes | Yes |
| `VERIFY_ONLY` | Yes | Per policy client must stop new signing | Yes during grace window |
| `REVOKED / EXPIRED` | May remain in backups per retention | No | No |
| `FAILED` | May require orphan cleanup | No | No |

**`VERIFY_ONLY` is a server policy**: the server can hardly prove the client deleted the old secret. It only determines whether the verifier still accepts those signatures within the grace period.

### 5.1. Every State Transition Requires Controls

Transitions must require **caller identity and appropriate permissions**. For example:

- `REQUESTED → STORED`: provisioning workload authorized to generate keys and write secrets.
- `PENDING_ACTIVATION → ACTIVE`: after enrollment/challenge verification plus approval depending on the environment.
- `ACTIVE → VERIFY_ONLY`: planned rotation.
- `ACTIVE / VERIFY_ONLY → REVOKED`: incident response and revocation policy.
- `REVOKED → ACTIVE`: normally **never allow automatic resurrection** of a key revoked due to compromise.

If the system uses audit logs, record **who performed it, timestamp, reason, and key ID**, without logging the secret.

## 6. Generating Shared Secrets with a CSPRNG

For `HmacSHA256`, the straightforward choice for a new system is **32 cryptographically random bytes** (256 bits). This secret is a **byte array**, not a memorable password.

```text
SecureRandom.nextBytes(byte[32])
          |
          +--> raw key bytes for HmacSHA256
          |
          +--> Base64URL no-padding (43 chars) for delivery/storage text
```

Do not generate keys like this:

```java
// BAD: low entropy, predictable, or not using a CSPRNG.
String secret = "my-company-hmac-key";
String secret2 = clientId + "-" + System.currentTimeMillis();
byte[] secret3 = Long.toString(System.nanoTime())
        .getBytes(java.nio.charset.StandardCharsets.US_ASCII);
```

Do not use `Math.random()` or `java.util.Random` to generate shared secrets. Use `java.security.SecureRandom`, or an equivalent key generation source inside an HSM/KMS with appropriate CSPRNG properties.

### 6.1. Why a 32-Byte Key?

HMAC-SHA-256 produces a **32-byte full tag**. Using 32 random bytes as the key is an easy-to-implement baseline with high entropy. However, **tag length does not always equal key length**: do not take `key.length` as the tag length. The full HMAC-SHA-256 tag remains 32 bytes even if key material has a different length under a policy.

A long but low-entropy string, such as company name + year, is **not equivalent** to 32 bytes generated by a CSPRNG.

### 6.2. Base64URL Is Encoding, Not Confidentiality Protection

A **public lesson-only** raw key example:

```text
Hex (32 bytes):
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

Base64URL, no padding (43 chars):
ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8
```

The same key can be represented in hex or Base64URL. **Anyone who can read the encoded text can decode the raw key**; Base64 cannot be called encryption or hashing.

Common mistake example:

```java
String encoded = "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8";

// WRONG: 43 UTF-8 bytes from the Base64URL text.
byte[] wrong = encoded.getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

// CORRECT: 32 raw bytes from the Base64URL decoder.
byte[] rawKey = java.util.Base64.getUrlDecoder().decode(encoded);
```

Those two approaches produce **two different HMAC keys**, causing client/server signature mismatches.

## 7. Generating Key ID and Client ID with Proper Roles

**Client ID** identifies the registered caller; **key ID** identifies the key version. Both are usually **not secret**, because HMAC requests must send them so the verifier can look up the key.

### 7.1. Client ID Should Be Issued During Principal Registration

In the example, `client-42` is a system-issued identifier for an onboarded and authorized client. Creating a new credential **does not imply automatically creating a new principal** if an administrator is adding a key to an existing client.

The server must check:

- The target client actually exists and is allowed to receive keys.
- The caller is authorized to **create keys for that specific client/tenant**.
- Limit on the number of active/pending keys per client.
- Approval policy when creating production credentials.
- Prevent attackers from self-assigning `clientId=admin` to hijack an identity.

### 7.2. Key ID Can Be Public but Must Prevent Collisions

One design is an **opaque** key ID consisting of 16 random bytes encoded in Base64URL no-padding into 22 characters, prefixed with version marker `k-`:

```text
k-<22 base64url characters>
```

The key ID is **not a secret** and does not replace HMAC. The advantage of a random ID is low collision probability, not leaking customer volume, and not relying on timestamps for naming. However, a **unique constraint** in the catalog is still mandatory; never skip checks just because "collision probability is low."

Using key IDs like `k-2026-11` is also fine as long as namespace, uniqueness, and lookup semantics are well-defined; predictable IDs **do not leak the secret** if the system manages permissions properly.

## 8. Stateful Provisioning Workflow and Transaction Boundaries

The hard part is not a single call to `SecureRandom.nextBytes`, but writing the **metadata database**, **secret store**, and **delivery state** such that a credential never ends up **`ACTIVE` without a secret** or leaves an uncontrolled orphaned secret.

```mermaid
sequenceDiagram
    autonumber
    participant O as Authorized operator / onboarding
    participant P as Provisioning service
    participant DB as Key catalog DB
    participant V as Secret manager
    participant C as Client secure channel
    O->>P: Create credential for client-42
    P->>P: AuthZ target client; validate policy
    P->>DB: Insert PENDING record, unique clientId/keyId
    DB-->>P: Claim succeeded
    P->>P: Generate 32-byte raw key via CSPRNG
    P->>V: Store key at trusted secret locator
    V-->>P: Secret reference / version
    P->>DB: Mark STORED/PENDING_DELIVERY
    P->>C: Deliver secret over authenticated channel
    C-->>P: Enrollment proof-of-possession
    P->>DB: Mark ACTIVE if policy permits
    P-->>O: keyId + state, do not log secret
```

### 8.1. Why Can't One SQL Transaction Cover Every Step?

The database and secret manager usually **do not share a transaction coordinator**. If the system crashes after writing the `PENDING` catalog entry but before writing to the secret manager, the record exists while the key is not ready.

If the secret manager write succeeds but updating the catalog fails, there is an **orphan secret** that needs cleanup.

Practical solution:

1. Catalog creates a **non-verifiable** `PENDING` record.
2. Write the secret using a **server-defined locator**, never one arbitrarily sent by the HTTP client.
3. Update to `STORED/PENDING_DELIVERY` once secret material existence is confirmed.
4. Perform delivery and activation in separate workflows.
5. Run a **reconciliation job** that inspects records stuck in `PENDING` too long, checks artifacts, retries idempotent steps, or cleans up/revokes.
6. **Never** treat catalog/store errors as success and automatically flip to `ACTIVE`.

### 8.2. Provisioning Endpoint Retries Require Separate Idempotency

If a caller invokes `POST /internal/clients/client-42/credentials` and the connection drops after the system created the key, the caller does not know whether it was created. If retries blindly generate a new key each time, one client could end up with dozens of credentials.

You need a stable **provisioning operation ID / idempotency key** and a durable record so retries look up the status of **the same operation** instead of generating new keys. However, **do not replay the raw secret in the response of a standard GET/status API**.

Handling delivery when a response is lost requires its own policy: **time-bounded one-time escrow, authenticated re-delivery** if still safe, or revoking that credential and creating a new one. Do not promise "guaranteed single-time delivery to the client" solely via a server-side `delivered=true` flag.

### 8.3. Use Unique Constraints and Optimistic State Transitions

Illustrative schema:

```sql
CREATE TABLE hmac_credential_catalog (
    client_id            VARCHAR(100) NOT NULL,
    key_id               VARCHAR(100) NOT NULL,
    principal_id          VARCHAR(100) NOT NULL,
    algorithm             VARCHAR(30)  NOT NULL,
    state                 VARCHAR(40)  NOT NULL,
    secret_locator        VARCHAR(500),
    verify_from           TIMESTAMP,
    verify_until          TIMESTAMP,
    created_at            TIMESTAMP NOT NULL,
    version               BIGINT NOT NULL,
    PRIMARY KEY (client_id, key_id)
);
```

**Note:** this is a conceptual schema, not specifying SQL dialect, migrations, timezone columns, KMS encryption policy, or transaction isolation of a real database.

A state update should be conditional, for example:

```sql
UPDATE hmac_credential_catalog
SET state = 'PENDING_DELIVERY',
    version = version + 1
WHERE client_id = :client_id
  AND key_id = :key_id
  AND state = 'STORED'
  AND version = :expected_version;
```

If the updated row count is 0, the worker must not blindly overwrite the current state. The credential may have been revoked during onboarding; retries must **re-read and reconcile** before proceeding.

## 9. Protecting Secrets at Rest: Vault/KMS/HSM/File/Env

Where secrets live depends on architecture, but it must **protect confidentiality, identity, audit, and lifecycle**.

| Option | When Appropriate | Review Points |
| --- | --- | --- |
| **Secret manager/Vault** | Production needing per-client keys, audit, rotation | IAM, scoped locator, encryption at rest, policy, cache |
| **KMS/HSM with MAC API** | Wanting to minimize raw keys in application memory | MAC algorithm support, provisioning/import, quota, latency |
| **Envelope-encrypted database** | Catalog/secret in same domain but wanting key encryption separation | DEK/KEK, IAM decrypt, audit/backup/recovery |
| **Protected file mount** | Workloads receiving secrets via agent/CSI/file delivery | OS permissions, rotation propagation, cleanup |
| **Environment variable** | Bootstrap/development or platform delivery fitting policy | Process inspection/logging/dumps/child inheritance |
| **Kubernetes Secret** | Clusters with RBAC/secret encryption/sync policy | Base64 is not encryption, protect etcd and service accounts |
| **Hardcoded in repository/image** | **Not suitable for production** | Git history, image layers, and artifact leakage |

When using a **non-exportable KMS/HSM key**, you must explain **how the client obtains the same secret**. If the server generates a key inside an HSM and cannot export it, an external client **cannot automatically know** the secret to compute HMAC signatures. You may need a workflow to import the same securely provisioned key, or choose another model supported by the provider.

An HSM can **compute/verify MACs** without exporting raw keys to the JVM; however, not every KMS/HSM API provides HMAC for every algorithm/key type. You must verify the capabilities and policies of the specific service.

### 9.1. Storing Base64 Secrets Is Not Encryption

```yaml
# Structural illustration only; do not commit production secrets.
hmac:
  key-id: k-demo-01
  key-format: BASE64URL_NOPAD_256
  secret: ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8
```

The value here is a **public test key**. In production, anyone who can read a Base64 secret string knows the raw bytes. Do not treat `data:` Base64 in a Kubernetes Secret or an encoded JSON field as sufficient confidentiality protection.

### 9.2. Least-Privilege Access

- **Provisioning service** has permission to create secrets for authorized clients.
- **HMAC verifier workload** has permission to read/use only the secrets needed to verify by tenant.
- **Client backend** receives only its own secret.
- **Analytics/support/UI** must not have permission to export raw secrets.
- **CI tests** use public test keys, never production credentials.
- **Emergency operator** has permission to revoke under policy and audit; never use a shared admin password.

Do not let raw `clientId/keyId` directly become a secret manager path. Use a trusted server-side key catalog to map to an authorized locator.

## 10. Delivery: How to Provision Secrets to Partners Safely?

Secrets used in HMAC must reach both **sender** and **verifier**. For external clients, this is a **sensitive trust boundary**.

### 10.1. Delivery Workflow

A typical workflow:

1. Onboarding admin verifies the partner's identity/authorization.
2. Provisioning service generates the key and stores it in the secret manager.
3. Client receives **key ID + secret** over an authenticated, transport-encrypted channel with appropriate expiry/one-time semantics.
4. Client stores the key in a **client-side secret store**, never in source code, frontend JavaScript, or public mobile binaries.
5. Client confirms it can generate HMACs using an enrollment challenge or a test request.
6. Server transitions the credential to `ACTIVE` after all policy requirements are met.

### 10.2. Never Send Raw Keys via URL Queries or Public Email/Chat

Leak-prone channels:

```text
# BAD: secret in query URL -> browser/proxy access logs.
https://api.example.test/credentials?secret=PRODUCTION_SECRET

# BAD: CLI args can appear in process list/history.
java -Dhmac.secret=PRODUCTION_SECRET -jar app.jar
```

Avoid logging responses containing secrets, never cache sensitive responses, and do not emit keys into telemetry/tracing. If the system allows one-time secret viewing via a portal, require reauthentication/MFA if appropriate per policy, short-lived sessions, server-side authorization, and protections against browser/storage leakage.

### 10.3. What Are the Limitations of "Display Once"?

A UI rendering a secret **only once** does not prove no copies exist:

- The secret may have existed in memory, network intermediaries, or browser devtools.
- The response may have been lost after the backend marked `delivered`.
- The client may copy it into a password manager or secret store, which is expected behavior when permitted.
- Support agents may need a workflow to handle **lost secrets** without allowing arbitrary re-reads.

If a partner loses a key, a safe policy is to **revoke the unactivated key and issue a new key**, rather than adding an unbounded `GET /secret` endpoint.

## 11. Enrollment Proof-of-Possession: Proving the Client Actually Has the Key

Once a secret is provisioned, the server can verify that the client **possesses the exact bytes** before activating business request signing privileges.

A simple flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Authorized client backend
    participant E as Enrollment server
    participant S as Secret manager
    C->>E: Request challenge for clientId/keyId
    E->>E: Generate random challenge + expiry + single-use state
    E-->>C: challengeId + random challenge
    C->>C: HMAC(secret, context || clientId || keyId || challenge)
    C->>E: challengeId + MAC
    E->>S: Fetch matching pending/eligible secret
    E->>E: Verify HMAC, expiry, single-use, attempts
    E-->>C: Confirm ownership or reject
    E->>E: Activate per policy/approval
```

A challenge message could look like:

```text
HMAC-ENROLLMENT-V1
client-id:client-42
key-id:k-demo-01
challenge-id:<server-issued-id>
challenge:<base64url-random-bytes>
```

**Note:** This is a **dedicated enrollment protocol**, not a canonical HTTP payment request. It requires binding the challenge to client/key, a random challenge with sufficient entropy, short TTL, limited attempts, single-use/atomic consumption, and rate limiting.

### 11.1. What Does Proof-of-Possession Prove?

It proves the responder **can use the secret** associated with the key ID. It **does not prove**:

- That the secret is unknown to another attacker.
- That the client has permissions for every merchant/resource.
- That future requests will not be replayed.
- That the credential was stored securely on the client side.
- That the server can skip TLS or identity verification during key issuance.

If the secret was just leaked, an attacker can also compute the enrollment MAC. Therefore, proof-of-possession is just **one step** in the credential lifecycle.

### 11.2. Do Not Activate Merely Because the Endpoint Was Called

Wrong:

```text
POST /credentials/enroll
-> mark ACTIVE immediately upon receiving request
```

Better: validate authenticated client identity, challenge freshness/one-time state, expected HMAC against the pending key, full tag comparison, policy checks, and **perform a conditional state transition**.

## 12. Java 17: Generating Credential IDs and 32-Byte Secrets

The example below performs **generation only**, without saving the secret to a database or Vault. It uses `SecureRandom` and returns an object owning the raw bytes, supporting close for best-effort clearing.

```java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;

public final class HmacCredentialGeneratorV1 {
    private static final SecureRandom RNG = new SecureRandom();

    private HmacCredentialGeneratorV1() {}

    public static final class Generated
            implements AutoCloseable {

        private final String clientId;
        private final String keyId;
        private byte[] rawSecret;

        private Generated(String clientId, String keyId,
                          byte[] rawSecret) {
            this.clientId = clientId;
            this.keyId = keyId;
            this.rawSecret = rawSecret.clone();
        }

        public String clientId() { return clientId; }
        public String keyId() { return keyId; }

        // Caller receives a new copy and must zeroize it after use.
        public synchronized byte[] copyRawSecret() {
            if (rawSecret == null) {
                throw new IllegalStateException(
                        "Credential material closed");
            }
            return rawSecret.clone();
        }

        // Only for transmission over a protected provisioning/delivery
        // channel; never log or cache the result.
        public synchronized String exportBase64Url() {
            if (rawSecret == null) {
                throw new IllegalStateException(
                        "Credential material closed");
            }
            return Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(rawSecret);
        }

        @Override
        public synchronized void close() {
            if (rawSecret != null) {
                Arrays.fill(rawSecret, (byte) 0);
                rawSecret = null;
            }
        }
    }

    public static Generated generate(String clientId) {
        Objects.requireNonNull(clientId, "clientId");
        if (!clientId.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException(
                    "Invalid registered client ID");
        }

        byte[] keyIdBytes = new byte[16];
        byte[] secretBytes = new byte[32];

        try {
            RNG.nextBytes(keyIdBytes);
            RNG.nextBytes(secretBytes);
            String keyId = "k-" + Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(keyIdBytes);

            return new Generated(clientId, keyId, secretBytes);
        } finally {
            Arrays.fill(keyIdBytes, (byte) 0);
            Arrays.fill(secretBytes, (byte) 0);
        }
    }
}
```

### 12.1. Safer Usage in Provisioning

```java
import java.util.Arrays;

try (var generated =
        HmacCredentialGeneratorV1.generate("client-42")) {

    byte[] raw = generated.copyRawSecret();
    try {
        // Adapter pseudocode:
        // secretStore.putNewImmutableKey(trustedLocator, raw);
        // catalog writes PENDING state, never ACTIVE immediately.
        storeInTrustedSecretManager(
                generated.clientId(),
                generated.keyId(),
                raw);
    } finally {
        Arrays.fill(raw, (byte) 0);
    }

    // If the delivery contract requires Base64URL, export only via
    // a secure-delivery sink; never print to console or logs.
}
```

The code uses `storeInTrustedSecretManager` to illustrate the adapter, **without defining an implementation**. It is not a complete deployable application; production requires connecting to a real secret manager and catalog.

### 12.2. Limitations to Understand

- `Generated` does not guarantee only one copy of the secret exists: `clone`, `SecretKeySpec`, providers, and the JVM may create additional copies.
- `Arrays.fill` is only **best-effort memory hygiene**; it does not guarantee erasing all memory regions, heap dumps, or swap.
- The `String` returned by `exportBase64Url` is immutable; the JVM does not guarantee string zeroization.
- A 16-byte random key ID is practically collision-free in normal operation, yet a **database unique constraint** remains mandatory.
- Do not use this generator for **browser frontends** or public mobile binaries containing production shared secrets; sign requests on a trusted backend.
- **Do not** call the generator every time the application sends an HTTP request. It creates **a new credential for onboarding/rotation**, whereas normal requests use a provisioned credential and generate a **fresh timestamp/nonce**.

## 13. Java 17: Strict Base64URL Codec for Secret Provisioning

This lesson's contract selects `BASE64URL_NOPAD_256`: **32 raw bytes** ↔ **43 ASCII chars**, without padding.

```java
import java.util.Base64;
import java.util.regex.Pattern;

public final class CredentialSecretCodecV1 {
    private static final Pattern B64URL =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private CredentialSecretCodecV1() {}

    public static byte[] decode32(String encoded) {
        if (encoded == null
                || !B64URL.matcher(encoded).matches()) {
            throw new IllegalArgumentException(
                    "Invalid encoded HMAC secret");
        }

        byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                    "Invalid encoded HMAC secret", invalid);
        }

        if (decoded.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(decoded).equals(encoded)) {
            java.util.Arrays.fill(decoded, (byte) 0);
            throw new IllegalArgumentException(
                    "Noncanonical HMAC secret");
        }
        return decoded;
    }
}
```

**Do not guess encodings** by sequentially trying hex, standard Base64, Base64URL, and literal UTF-8. Once a profile is locked, wrongly encoded input must be rejected rather than allowing secrets to be interpreted differently by client and verifier.

### 13.1. Noncanonical Pad Bits

Some Base64 decoders accept strings with **noncanonical pad bits** or omitted padding. Re-encoding equality ensures a **single unique representation** for the same raw bytes.

That is a **format** check, not a secret-protection mechanism. Even with canonical encoding, anyone holding a production Base64 string can decode the secret.

## 14. Java 17: Provisioning Contract with Key Catalog and Secret Store

Generation is only the first step; the system must perform **registration under transaction boundaries**.

Example interfaces:

```java
import java.time.Instant;
import java.util.Optional;

public final class CredentialProvisioningContracts {
    private CredentialProvisioningContracts() {}

    public enum State {
        PENDING, STORED, PENDING_DELIVERY,
        PENDING_ACTIVATION, ACTIVE,
        VERIFY_ONLY, REVOKED, FAILED
    }

    public record Descriptor(
            String clientId,
            String principalId,
            String keyId,
            String algorithm,
            String trustedSecretLocator,
            State state,
            Instant createdAt,
            long version) {}

    public interface CredentialCatalog {
        // Atomic claim under unique(clientId,keyId).
        // Operation-level idempotency must be implemented separately.
        boolean insertPending(Descriptor descriptor);

        // CAS: transition only if state/version match.
        boolean compareAndSetState(
                String clientId, String keyId,
                State expectedState, long expectedVersion,
                State newState);

        Optional<Descriptor> find(
                String clientId, String keyId);
    }

    @FunctionalInterface
    public interface SecretStore {
        // Path must be generated from server-side trusted catalog,
        // never using arbitrary client-supplied URLs.
        void putNewImmutable(String trustedLocator, byte[] rawKey);
    }

    public interface DeliveryChannel {
        // Authenticated encrypted delivery; logging secrets forbidden.
        // Uncertain outcomes require a reconciliation protocol.
        void deliverOnce(
                String clientId, String keyId,
                byte[] ownedRawKey);
    }
}
```

### 14.1. Why Can't This Be "Simplified" into One `save` Function?

Logically wrong:

```java
catalog.insertActive(clientId, keyId);
store.put(secret); // If store fails, catalog is already ACTIVE.
deliver(secret);   // If delivery fails, client has no key.
```

A reliable workflow requires **`PENDING`**, idempotent steps, conditional state transitions, retry/cleanup mechanisms, audit trails, and not starting production verification before the key is usable.

### 14.2. Separating Credential Creation Rights from Raw Secret Read Rights

Many systems allow a service to **submit a creation request** without letting that service read every production secret. The provisioning workflow can run under a dedicated workload identity with scoped read/write permissions, and secret delivery is then controlled per tenant.

If an operator needs to revoke a key, they do not necessarily need to view the raw key. RBAC should separate **create, activate, rotate, revoke, inspect metadata, and export material**.

## 15. Credential Activation and Binding to the Canonical Request

After the credential becomes `ACTIVE`, the client uses the secret to sign a real HTTP request.

Example **HMAC-CREDENTIAL-V1** contract using these lines:

```text
HMAC-CREDENTIAL-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
<lowercase-hex-SHA256-of-raw-body>
```

The canonical request above has **10 lines**, separated by LF, **with no trailing LF**. In a real implementation, fields must be built from the **actually received** method, path, query, headers, and body bytes per contract; never hardcode one string for all endpoints.

### 15.1. Why Sign Both `clientId` and `keyId`?

The client sends `clientId/keyId` prior to HMAC verification so the server can locate the candidate secret. Those two values are **untrusted**. Including them in the canonical bytes protects **key-selection and identity metadata** from being modified after the client signed.

If an attacker changes `X-Key-Id` from `k-demo-01` to `k-demo-02` while keeping the old signature, a proper verifier must **reject** because the key resolver or canonical/HMAC no longer matches.

### 15.2. HMAC Is Computed Using the Secret, Without Transmitting the Secret

```text
canonicalBytes = UTF8(version || method || target || signed headers ||
                      SHA-256(raw request body bytes))

expectedTag = HMAC-SHA-256(rawSharedSecret, canonicalBytes)
wireSignature = Base64.Basic.Padded(expectedTag)
```

The client sends only `wireSignature`, key ID, timestamp, nonce, and request payload. The shared secret is provisioned ahead of time and never appears in HTTP headers, query strings, or body.

## 16. Independent Golden Vector: Credential Bytes and HMAC Signature

A golden vector allows testing **key material encoding**, **canonicalization**, and **HMAC output** together. The following values are **test-only**, public, and must never be used as production credentials.

Key:

```text
Secret raw bytes, hex (32 bytes):
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

Secret Base64URL no-padding (43 chars):
ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8
```

Exact HTTP body, **51 UTF-8 bytes with no trailing newline**:

```json
{"orderId":"O-42","amount":250000,"currency":"VND"}
```

SHA-256 of the body, lowercase hex:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Canonical request **10 lines**, **238 UTF-8 bytes**, no trailing LF:

```text
HMAC-CREDENTIAL-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Full 32-byte HMAC-SHA-256 output:

```text
Expected tag, lowercase hex:
8db8bd29d4ae9216f043cc18ff6fe7e86282673aa682ae21178355a1cb7c69cb

Expected Base64 Basic padded (44 chars):
jbi9KdSukhbwQ8wY/2/n6GKCZzqmgq4hF4NVoct8acs=
```

**Test changing only the key ID** to `k-demo-02` in the canonical request, still using **the same test secret** to isolate the effect of signed metadata:

```text
key-id:k-demo-02

Expected new tag Base64:
ATNYttFEwZbEExtm5UBA1pWDyTo6u8k4wkOY5EvPjPo=
```

The two tags differ. In a real system, a different key ID also normally points to a **different secret**, so the resolver must enforce both key ownership and status policy.

**Note:** using **the same secret for two key IDs** in this differential check is strictly to demonstrate that `keyId` must be part of the canonical input. In production provisioning, each key version should have its own key material and never "alias" multiple key IDs to the same raw secret without an evaluated justification.

## 17. Java 17 + JUnit 5: Testing Key Generation, Codec, and Golden HMAC

The examples below verify the fixture key material and compute HMAC using JCA. Unit tests contain no production secrets and do not require access to a real Vault.

### 17.1. Testing Key Format and Generation

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class HmacCredentialGeneratorV1Test {
    private static final String TEST_KEY =
            "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8";

    @Test
    void fixtureDecodesIntoExactly32RawBytes() {
        byte[] key = CredentialSecretCodecV1.decode32(TEST_KEY);
        try {
            assertEquals(32, key.length);
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }

    @Test
    void createsDistinctOpaqueIdsAndRandomKeys() {
        try (var first =
                HmacCredentialGeneratorV1.generate("client-42");
             var second =
                HmacCredentialGeneratorV1.generate("client-42")) {

            assertTrue(first.keyId().matches(
                    "k-[A-Za-z0-9_-]{22}"));
            assertTrue(second.keyId().matches(
                    "k-[A-Za-z0-9_-]{22}"));

            byte[] a = first.copyRawSecret();
            byte[] b = second.copyRawSecret();
            try {
                assertEquals(32, a.length);
                assertEquals(32, b.length);

                // Probabilistic sanity check, not a proof
                // of entropy/CSPRNG quality.
                assertFalse(Arrays.equals(a, b));
                assertNotEquals(first.keyId(), second.keyId());
            } finally {
                Arrays.fill(a, (byte) 0);
                Arrays.fill(b, (byte) 0);
            }
        }
    }

    @Test
    void rejectsMalformedEncodedSecret() {
        assertThrows(IllegalArgumentException.class,
                () -> CredentialSecretCodecV1.decode32(
                        TEST_KEY + "="));
        assertThrows(IllegalArgumentException.class,
                () -> CredentialSecretCodecV1.decode32(
                        "short"));
        assertThrows(IllegalArgumentException.class,
                () -> CredentialSecretCodecV1.decode32(
                        TEST_KEY + "\n"));
    }
}
```

**Limitation:** it is mathematically extremely improbable for two random keys to collide, yet `assertFalse(Arrays.equals(a,b))` is not a proof of 256-bit entropy. Randomness quality depends on the CSPRNG, platform, and provisioning controls.

### 17.2. Testing HMAC Against an Independently Computed Golden Vector

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class CredentialHmacGoldenVectorTest {
    private static final String TEST_KEY =
            "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8";

    private static String canonical(String keyId, String hash) {
        return String.join("\n",
                "HMAC-CREDENTIAL-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "client-id:client-42",
                "key-id:" + keyId,
                "x-timestamp:1795856400",
                "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
                hash);
    }

    @Test
    void exactSecretBytesProduceExpectedTag() throws Exception {
        byte[] key = CredentialSecretCodecV1.decode32(TEST_KEY);
        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":250000,"
              + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        try {
            assertEquals(51, body.length);
            String digest = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(body));

            assertEquals(
                    "ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9",
                    digest);

            byte[] bytes = canonical("k-demo-01", digest)
                    .getBytes(StandardCharsets.UTF_8);
            assertEquals(238, bytes.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            byte[] tag = mac.doFinal(bytes);

            assertEquals(
                    "8db8bd29d4ae9216f043cc18ff6fe7e86282673aa682ae21178355a1cb7c69cb",
                    HexFormat.of().formatHex(tag));

            assertEquals(
                    "jbi9KdSukhbwQ8wY/2/n6GKCZzqmgq4hF4NVoct8acs=",
                    Base64.getEncoder().encodeToString(tag));
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }

    @Test
    void keyIdIsBoundIntoSignedCanonicalData() throws Exception {
        byte[] key = CredentialSecretCodecV1.decode32(TEST_KEY);
        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":250000,"
              + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        try {
            Mac mac1 = Mac.getInstance("HmacSHA256");
            mac1.init(new SecretKeySpec(key, "HmacSHA256"));

            Mac mac2 = Mac.getInstance("HmacSHA256");
            mac2.init(new SecretKeySpec(key, "HmacSHA256"));

            String first = Base64.getEncoder().encodeToString(
                    mac1.doFinal(canonical("k-demo-01", digest)
                            .getBytes(StandardCharsets.UTF_8)));
            String changed = Base64.getEncoder().encodeToString(
                    mac2.doFinal(canonical("k-demo-02", digest)
                            .getBytes(StandardCharsets.UTF_8)));

            assertEquals(
                    "jbi9KdSukhbwQ8wY/2/n6GKCZzqmgq4hF4NVoct8acs=",
                    first);
            assertEquals(
                    "ATNYttFEwZbEExtm5UBA1pWDyTo6u8k4wkOY5EvPjPo=",
                    changed);
            assertNotEquals(first, changed);
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }
}
```

**STEP 4 lesson** provides code as illustrations; Gradle/JUnit builds or specialized Content QA are not executed in this step. STEP 6 will evaluate details thoroughly once downstream learning content is generated.

## 18. Authentication After Activation: From Credential to Verified Request

To help learners see how a newly created credential is used, it must be connected to the **verify pipeline**, rather than stopping at generation.

```mermaid
flowchart TD
    A[HTTP request + clientId + keyId + signature] --> B[Parse header, reject duplicates]
    B --> C[Validate ID/format/size]
    C --> D[Resolve key descriptor from trusted catalog]
    D --> E{Correct client, still verify-allowed?}
    E -- No --> X[Reject]
    E -- Yes --> F[Get secret or HSM VerifyMac]
    F --> G[Canonicalize method/URI/signed headers/body]
    G --> H[HMAC-SHA256, compare full 32-byte tag]
    H --> I{MAC matches?}
    I -- No --> X
    I -- Yes --> J[Check timestamp within time window]
    J --> K[Atomic reserve nonce by authenticated principal]
    K --> L{Nonce fresh?}
    L -- No --> X
    L -- Yes --> M[Authorization merchant/tenant/scope]
    M --> N[Business operation/idempotency]
```

**Trust boundaries:**

- `clientId`/`keyId` in the request are **unauthenticated lookup hints**.
- The principal is trusted **only after the MAC matches a valid key belonging to the right client**.
- Timestamp and nonce must **be inside the signed canonical request**, not merely headers read independently.
- The replay store must support **atomic insert-if-absent**, shared across API instances per the threat model.
- Authorization is an independent layer from HMAC: a client holding a secret does not automatically have permissions for every merchant.

### 18.1. When Are Timestamp and Nonce Generated?

The **credential shared secret** is generated **at onboarding or rotation**, typically with a policy-defined long lifetime.

**Timestamp and nonce** are generated **for each HTTP attempt**:

```text
Provisioning time:
  clientId, keyId, sharedSecret  -> stable per key version

Every signed request:
  timestamp -> fresh near send time
  nonce     -> fresh CSPRNG per attempt
  MAC tag   -> recomputed over the attempt's canonical bytes
```

Do not generate a new secret for every request. Do not reuse nonces across retries when the system enforces replay protection.

### 18.2. Replay Store TTL Differs from Credential Lifetime

A key may be valid for weeks or months; a nonce protects a single request for **a few minutes**. With a 300-second past window and 60-second future skew, the nonce TTL must cover **the entire period during which the signed timestamp remains acceptable**, including the future bound and operational margin.

Example formula with signed timestamp `s`, server now `n`, and margin `M`:

\[
\text{TTL} = \max(1, (s + 300 - n) + M)
\]

Invoke the formula only after the timestamp is validated within the window and guard against overflow. **Never** set the nonce TTL equal to the credential lifetime or vice versa.

## 19. Rotation, Revocation, and New Credentials

Creating a new credential typically happens during **onboarding** or **rotation**.

```text
Existing client:
  key A = ACTIVE

Provision:
  key B = PENDING -> STORED -> PENDING_ACTIVATION

Activate B:
  key A = VERIFY_ONLY
  key B = ACTIVE

Complete:
  key A = REVOKED
  key B = ACTIVE
```

Some systems allow multiple keys to be `ACTIVE` simultaneously, but there must be a clear policy for client signing selection and grace windows; never blindly try an unbounded set of secrets when a key ID fails.

### 19.1. Do Not Replace the Secret Under the Same Key ID

Overwriting `key A`'s secret with new bytes while keeping the same key ID causes un-updated clients to sign with old bytes while the server uses new bytes. This leads to HMAC mismatches, downtime, and hard-to-debug failures.

Use a **different** key ID for version B. The catalog binds the key ID to an immutable secret locator/version so caches never confuse A and B.

### 19.2. Emergency Compromise Is Not Planned Rotation

If key A **has been leaked**, you cannot keep accepting it merely to give clients time to switch to B if the threat model requires blocking forgery immediately. You must **revoke, invalidate caches, investigate requests, and reconcile business effects**, then issue a new key via a protected channel.

Nonces signed with the old key may still reside in the replay store; scoping by **authenticated principal** prevents reusing the same nonce when the client switches keys, if single-use policy is client-wide.

### 19.3. Key Material and Secret Store Caches

When creating key B, a verifier node might cache unactivated metadata or keep caching a revoked key A. You need a **versioned cache**, invalidation or short TTLs, a revocation SLA, auditing, and multi-node tests.

Do not promise "immediate revocation effect" if the system allows nodes to use a 30-minute cache without checking for updates.

## 20. Test Matrix and Failure Injection for Credential Creation

Creation tests must exercise both **pure logic** and **stateful workflows**. Testing `SecureRandom.nextBytes` alone is insufficient.

### 20.1. Unit Tests — Generation, Format, State

| ID | Scenario | Expected |
| --- | --- | --- |
| C01 | Generate credential for valid client | Key ID matches grammar, 32-byte raw secret |
| C02 | Generate two key versions for the same client | Two distinct key IDs; unique constraint still enforced |
| C03 | Client ID contains CRLF/slash/control chars | Rejected |
| C04 | Canonical Base64URL no-pad secret | Decodes to exact 32 bytes |
| C05 | Base64URL with extra `=` | Rejected per V1 |
| C06 | Basic Base64 using `+`/`/` | Rejected per V1 |
| C07 | Encoded secret contains newline/whitespace | Rejected |
| C08 | Decodes to 16/31/33 raw bytes | Rejected |
| C09 | Using encoded text bytes as HMAC key | Does not match golden vector |
| C10 | Using exact raw key | Matches golden HMAC |
| C11 | Change key ID without changing secret in fixture | HMAC changes because key ID is signed |
| C12 | Change signed body/method/URI | HMAC changes |
| C13 | Metadata state `PENDING` | Does not verify business requests |
| C14 | Metadata state `ACTIVE`, within verify window | Verifies if MAC matches |
| C15 | Metadata `REVOKED`, request still within window | Does not verify |
| C16 | Valid timestamp but nonce already used | Replay rejected |
| C17 | Generated secret holder is closed | Cannot retrieve raw bytes again |
| C18 | Generator returns key with valid ID alphabet | String format verified |
| C19 | Key ID collision caused by fake generator | Unique constraint handles it, does not overwrite |
| C20 | Lifecycle CAS with wrong expected version | No transition |

### 20.2. Integration/Security Tests — Provisioning Workflow

| ID | Scenario | Expected |
| --- | --- | --- |
| I01 | Operator lacks permissions for `client-99` | Cannot create credential for another tenant |
| I02 | Provisioning service authorized for exact secret path | Writes key successfully with audit |
| I03 | Analytics workload reads raw key | IAM denies |
| I04 | Secret store fails after `PENDING` catalog insert | Key is not `ACTIVE`, reconciliation runs |
| I05 | Secret store write succeeds but catalog update fails | Orphan cleaned up/reconciled, not `ACTIVE` |
| I06 | Crash after secret store write | Provisioning retry does not arbitrarily create new keys |
| I07 | HTTP response lost after create | Operation idempotency reads status, does not create dozens of keys |
| I08 | Secret delivery lost in transit | Does not allow unlimited re-reads; reissue/rotate per policy |
| I09 | Enrollment proof-of-possession succeeds | Eligible for activation per approval policy |
| I10 | Wrong enrollment HMAC | Does not activate, rate limited |
| I11 | Challenge expired/already used | Rejected |
| I12 | Key created but client has not received it | Remains `PENDING_DELIVERY` |
| I13 | Client supplies custom secret locator | Rejected, trusted catalog decides |
| I14 | Key scope belongs to another tenant | Secret not returned / not used |
| I15 | Key B `ACTIVE`, key A `VERIFY_ONLY` | Per transition policy, verifier selects exact key |
| I16 | Key A emergency revoked | All verifier nodes reject within revocation SLA |
| I17 | Secret manager unavailable on verify cache miss | Fail closed, no default secret used |
| I18 | Audit/logs during credential creation | Contains no raw/encoded secret |
| I19 | Backup restores a revoked key | Does not accidentally re-enable old key as `ACTIVE` |
| I20 | Two regions create credentials concurrently | Uniqueness/lifecycle enforced per consistency policy |
| I21 | Gateway rewrites URI or body after signing | HMAC mismatch unless valid canonical contract applies |
| I22 | Valid HMAC but principal lacks merchant permission | Authorization denies |
| I23 | HTTP retries use fresh nonces | Anti-replay allows valid retry; idempotency blocks duplicate business action |
| I24 | CI/source secret scan | Leaked production test key detected and incident triggered |

### 20.3. Fault Injection Must Also Evaluate Cleanup

To test credential creation after **a failure between two systems**, inject faults at multiple points:

```text
1. Before catalog PENDING insert
2. After catalog PENDING, before secret store write
3. After secret store write, before catalog STORED update
4. After STORED, before delivery
5. After delivery response sent, before receipt confirmation
6. After client proof, before ACTIVE state update
7. During emergency revoke/cache propagation
```

At each point, test: **is the credential allowed to verify**, whether **raw keys leak**, whether retries generate duplicate credentials, and whether **orphan material** requires cleanup.

## 21. Code Review and Practice Checklist

A PR implementing credential creation should be approved only with evidence for the following:

- [ ] Only authorized services/operators can create keys for the right principal/tenant.
- [ ] Requests cannot supply weak secrets, target secret locators, or policy-violating `ACTIVE` states.
- [ ] New secret is raw **32 CSPRNG bytes** per the published profile.
- [ ] Key ID has a clear namespace/grammar and is protected by a unique constraint.
- [ ] Catalog stores the exact tuple `(clientId,keyId)` with principal, algorithm, state, and secret reference.
- [ ] Raw secrets never appear in Git, container images, URLs, logs, traces, command lines, or support bundles.
- [ ] Secret manager/HSM/KMS enforces workload identity, least-privilege IAM, and auditing.
- [ ] Base64URL no-pad is an **encoding**, decoded to exact 32 bytes before use as an HMAC key.
- [ ] Workflow uses `PENDING`/`STORED`/`PENDING_ACTIVATION`/`ACTIVE` states, never `ACTIVE` before conditions are met.
- [ ] Partial failures between metadata/catalog and secret manager have reconciliation/compensation.
- [ ] Provisioning endpoint implements operation idempotency and handles lost responses.
- [ ] Secret delivery uses a protected channel with a reissue policy if keys are lost.
- [ ] Proof-of-possession, when used, enforces fresh challenge, binding, expiry, single-use, and rate limits.
- [ ] Enrollment is not confused with business authorization.
- [ ] Key B is created with a new key ID and new material, never overwriting key A.
- [ ] Revocation/rotation is enforced across all nodes with explicit cache invalidation.
- [ ] HMAC canonical request signs client ID/key ID and components affecting request semantics.
- [ ] MAC verification uses the full 32-byte tag; timestamp/nonce prevent replay; authorization is separate.
- [ ] Key compromise has a revoke/rotate/audit playbook, not just config edits.
- [ ] Unit/golden tests, IAM/secret manager integration, multi-node failures, and business authz all have coverage.

## 22. Practical Exercise: Designing a Credential Creation Flow for 500 Partners

A payment API runs across **two regions**, serving **500 partners**, each using HMAC-SHA-256 to sign requests. Production uses a secret manager, key catalog database, API gateway, replay store, and payment processing service.

**Analysis questions:**

1. What components make up an HMAC credential? Which component is the raw secret?
2. If the client ID already exists, should creating a new credential automatically create a new principal?
3. Why should `clientId + timestamp` not be used as the secret?
4. Which Java 17 API generates 32 random bytes?
5. How many characters does encoding 32 raw bytes in Base64URL without padding produce?
6. Why is `encoded.getBytes(UTF_8)` not equivalent to the raw secret?
7. Does the key ID need to be secret? Why is a unique constraint still required?
8. If two partners both use the text key ID `k-demo-01`, which fields must the resolver look up by?
9. An operator tries to create a key for another tenant without permission: at which step must the system stop?
10. If the catalog wrote `PENDING` but the secret manager timed out, what should the operational state be?
11. The secret manager wrote the key but the catalog update failed: how do you detect/clean up the orphan?
12. A provisioning request timed out after creating a key: why must retries not blindly generate new keys?
13. An API uses `GET /credentials/{keyId}` returning the raw secret every time. What is the risk?
14. How do you build a secure one-time delivery flow and handle cases where the client misses the response?
15. What does proof-of-possession prove alone? Does it prove merchant authorization?
16. Key A is `ACTIVE`, and you want to create key B for zero-downtime rotation. In what order should the steps happen?
17. If key A leaks, should you keep a long grace period? Why or why not?
18. Can the HMAC verification server treat `X-Client-Id` as an authenticated principal before comparing the MAC?
19. If an attacker changes the key ID in a signed request without re-signing, what must happen?
20. The secret manager is in an outage and the verifier has no cached key: may HMAC be skipped to preserve availability?
21. Why must timestamp/nonce be freshly generated **per HTTP attempt**, while the shared secret is not regenerated per attempt?
22. Does the nonce replay store stop an attacker who already knows the secret from crafting new requests?
23. When a client has a valid HMAC but lacks permission for the target merchant, which layer rejects it?
24. Which tests run as Java/JUnit unit tests; which tests require real Vault/DB/HTTP gateway?
25. After discovering a production shared secret in a CI log, what actions must be taken beyond deleting the log?

### Suggested Answers

1. Client ID, key ID, algorithm, secret/reference, principal, state, validity; the **raw secret** is the confidential material.
2. No, add a key version under the existing verified principal.
3. Low entropy and predictable; a CSPRNG is required.
4. `SecureRandom.nextBytes(new byte[32])`.
5. **43 characters**.
6. It produces the bytes of the Base64 text, not the original raw bytes.
7. No; uniqueness is still needed to prevent collisions and ambiguous lookups.
8. `(clientId,keyId)` or a stricter scope per the data model.
9. Authorization on the target tenant/client **before generation**.
10. `PENDING`/`FAILED` for reconciliation; not `ACTIVE`.
11. Reconciliation workflow and cleanup/revocation via the trusted locator.
12. Use operation idempotency and durable state.
13. Allows long-term key retrieval, expanding the leak surface; requires a dedicated, restricted channel.
14. Authenticated encrypted delivery + receipt/proof, reissue or revoke/recreate on loss.
15. Proves only the ability to use the secret in the challenge, not full permissions.
16. Create new B, store/deliver, enroll, activate, switch signing, set A to verify-only, then revoke.
17. No if compromised; emergency revoke to prevent forgery.
18. No, IDs are merely lookup hints before the MAC validates.
19. Expected HMAC differs or the key resolver rejects.
20. No; fail closed.
21. Keys represent credential versions; timestamps/nonces represent individual attempts.
22. No, an attacker with the secret can sign new requests with new nonces.
23. Authorization.
24. Generator/codec/HMAC vectors are unit tests; IAM/secret manager/DB failures/multi-node/gateway require integration tests.
25. Revoke/rotate, audit exposure scope, check artifacts/caches/backups, and investigate forged requests.

## 23. Summary

**Credential creation** in HMAC request authentication is the process of **registering a request-signing capability for the right client**, encompassing **client ID, key ID, shared secret, ownership metadata, and lifecycle state**. Choose a **32-byte CSPRNG** secret per the profile, store key material in a protected source, use Base64URL strictly as an encoding for provisioning, and decode exact raw bytes before computing HMACs.

The harder parts beyond key generation are **creation and provisioning permissions, transaction boundaries between catalog and secret store, one-time delivery, controlled activation, idempotency on provisioning retries, and rollback/reconciliation capability**. Never mark `ACTIVE` right after generating bytes, never allow unlimited secret retrieval, and never overwrite bytes under the same key ID during rotation.

Once a credential is activated, the client uses **the same secret within the key version** while generating a **fresh timestamp, nonce, and signature for each HTTP attempt**. The server selects the key by unauthenticated `(clientId,keyId)`, builds the canonical method/URI/headers/body, verifies the full HMAC-SHA-256 tag, prevents replay via atomic timestamp/nonce checks, and then enforces independent authorization.

A credential is truly trustworthy only when **the randomness source, secret protection, registration workflow, delivery, key lifecycle, verifier, gateway, and failure testing** all adhere to one clear contract.

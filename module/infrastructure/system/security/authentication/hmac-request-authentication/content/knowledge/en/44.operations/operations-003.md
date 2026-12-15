# Secret Provisioning: Operational Process for Issuing HMAC Shared Secrets

## 1. The Operational Problem: A Secret Is More Than a Config String

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server share a **secret key** to create and verify HMAC signatures over a **canonical HTTP request**. The signing contract may bind the method, URI/query, signed headers, timestamp, nonce, and digest of the raw body. The verifier uses the right secret based on key ID, validates the HMAC, key state, and anti-replay; then separate **authorization** determines whether the client has access to the tenant/action/resource.

The **Secret Provisioning** lesson, part of the **Operations** chapter, focuses on the **HMAC credential provisioning workflow** before the first request is ever accepted. With poor operations, even a strong HMAC primitive can fail: secrets sent over email, multiple partners sharing one key, unspecified key versions, staging using production keys, secrets printed in logs, or clients never proving they received the right secret.

Questions that must be answered:

- Who may request a secret, and who approves it?
- How does the server generate the secret, how long is it, and is it unique per client/environment?
- How does key ID differ from the secret, and how is it bound to identity/tenant/scopes?
- How do we deliver the secret to the right client without exposing it in logs, tickets, or URLs?
- Once a secret is issued, should production requests be allowed immediately?
- Where are secrets stored on the server side and client side?
- How do we activate, rotate, revoke, audit, and handle lost secrets?
- How do we test the gateway, timestamp/nonce, and authorization after provisioning?

**Principle:** successful secret provisioning only means the credential was created/exchanged securely. It **does not prove the client signs correctly, does not grant tenant permissions**, and does not replace anti-replay controls.

## 2. Threat Model of the Secret Provisioning Process

The provisioning pipeline is an attack surface independent of request signing.

| Actor or Mistake | Risk | Operational Control |
|---|---|---|
| Unauthorized requester claiming to represent partner | Issuing keys to someone outside the client | Verify identity and proper approver sign-off |
| Insider reading tickets/chat/email | Shared secret leaked before use | Never put secrets in tickets/email; one-time secure retrieval |
| Admin issuing same secret to multiple clients | Loss of isolation, inability to revoke one party | Generate unique secret per credential/client |
| Generating secrets from time, UUID, or weak PRNG | Predictable keys | CSPRNG, sufficient entropy |
| CI/CD printing env vars/commands | Exposure via logs, traces, artifacts | Secrets manager, masking, secret scanning |
| Gateway/backend selecting wrong key ID | Cross-client authentication/confusion | Exact key lookup, owner identity binding |
| Secret copied to staging | Production data exposure, blast radius | Independent keys per environment |
| Cache missing `REVOKED` status | Old key continues authenticating | Freshness bound, invalidation, emergency disable |
| Onboarding blindly trusts client headers | Wrong principal/tenant assigned | Bootstrap identity over an authenticated channel |
| Client stores secret in mobile/web frontend | Exposed to end users | Place HMAC shared secrets only where confidentiality can be kept |

**Shared secrets require both parties to keep the secret confidential.** If the client is public browser JavaScript or a mobile app whose code/device is user-controlled, embedding a shared secret in the app typically **cannot be protected long-term**. For public clients, consider OAuth/PKCE or asymmetric keys and a different threat model. Shared-secret HMAC is better suited for server-to-server, webhook providers, or workloads with trusted secret storage.

## 3. Distinguishing Key ID, Secret, Credential, Principal, and Authorization

| Component | Is It Secret? | Role |
|---|---|---|
| `clientId` | Usually no | Identifies the requesting application/partner |
| `keyId` | Usually no | Selects the exact key/version on the server |
| `secretBytes` | **Yes** | Cryptographic material to compute/verify HMAC |
| `credentialId` | Internal metadata | Key record ID, state, audit |
| `principal` | Authenticated identity | Created **after HMAC/timestamp/nonce pass** |
| `ownerTenant` | Trusted registry metadata | Owner of the credential |
| `requestedTenant` | Claim from HTTP | Must be signed and checked against grants |
| `authority/scope` | Policy-bound permissions | Drives separate authorization decisions |
| `nonce` | Not secret, but must be unique | Prevents an HMAC proof from being replayed |
| `signingSuite` | Contract metadata | MAC algorithm, canonicalization, digest, encoding |

A credential record may look like:

~~~yaml
credentialId: cred-7f31
clientId: partner-a
ownerTenant: tenant-a
keyId: partner-a-prod-k004
environment: production
signingSuite: hmac-v1-sha256
secretRef: vault://hmac/prod/cred-7f31/key
status: PENDING_ACTIVATION
createdAt: 2026-11-28T04:00:00Z
notBefore: 2026-11-28T04:10:00Z
notAfter: 2027-05-28T00:00:00Z
approvedBy: approver-identified-in-audit
~~~

This is an **illustrative schema**. `secretRef` is merely a logical reference; it does not mean the secret is present in YAML nor is it a vendor-specific vault path format. Configuration files in source control must contain only safe **references**, never raw secrets.

**A key ID should never be reused for a different secret.** When rotating, create a new key ID/version and update the registry and audit trail. This makes request signing unambiguous, enables per-version revocation, and supports access investigation.

## 4. End-to-End Workflow: From Request to Activation

~~~mermaid
flowchart TD
    A["Client owner requests HMAC credential"] --> B["Verify identity + intended use"]
    B --> C{"Approval and entitlement valid?"}
    C -->|No| Z["Reject, audit reason"]
    C -->|Yes| D["Create credential metadata in PENDING state"]
    D --> E["Generate secret via CSPRNG / KMS"]
    E --> F["Store secret in environment vault/HSM"]
    F --> G["Issue key ID + one-time retrieval claim"]
    G --> H["Partner retrieves secret via trusted channel"]
    H --> I["Proof of possession via HMAC-signed challenge"]
    I --> J{"Challenge HMAC + owner binding valid?"}
    J -->|No| K["Do not activate; optionally revoke"]
    J -->|Yes| L["Activate per notBefore/policy"]
    L --> M["Client signs requests with timestamp + nonce"]
    M --> N["Verifier exact key lookup, MAC, and anti-replay"]
    N --> O["Authorization for tenant/action/resource"]
~~~

Each step has an actor and an audit trail. **Do not** treat inserting a database row as complete provisioning. A credential may remain `PENDING_ACTIVATION` because the client has not retrieved the secret or proof of possession has not passed.

### Minimum Provisioning Runbook

1. **Request:** who, which environment, which routes, purpose, expected traffic, and owner.
2. **Approval:** verify identity and requester authority, preventing self-approval where separation of duties is required.
3. **Generate:** independent, random secret with proper entropy and suite.
4. **Register:** create new key ID, link client/tenant, initial status locked.
5. **Deliver:** send secret via one-time secure channel to the designated recipient.
6. **Confirm:** client proves possession of the secret without sending the raw secret back.
7. **Activate:** only when identity binding, contract, and policy pass.
8. **Test:** sign sandbox requests, test replay, proxy, and 403 tenant isolation.
9. **Audit:** record actor/time/policy revision/outcome; **never store secret values in audit logs**.
10. **Operate:** monitor, rotate, recover, and revoke.

## 5. Verifying Authority to Request a Secret: Bootstrap Trust

Provisioning a secret creates **new identity proof**, so it must rely on a previously established trusted channel (*bootstrap trust*). You cannot issue a production secret simply because a request contains `X-Client-Id: partner-a`: that value is unsigned and anyone can declare it.

Options depending on infrastructure:

- Admin portal with SSO/MFA, with `CREDENTIAL_CREATE` permission scoped to organization/client.
- Admin API protected by mTLS workload identity or OAuth access tokens with dedicated audience and scopes.
- Partner onboarding verifying legal entity/representative and official contact channels.
- Two-person approval for privileged or production credentials.
- Automated provisioning from an IAM/controller with signed workload identity, never using shared admin accounts.

**Do not use a non-existent HMAC credential to authenticate the first credential issuance request.** For rotation, a client holding an `ACTIVE` credential can use it to request rotation, but policy controls, current identity proof, and emergency handling when the old key is compromised are still required.

### Pre-Issuance Policy

| Decision | Required |
|---|---|
| Owner | Trusted client and tenant from IAM system |
| Environment | Dev/staging/production, no shared secrets across envs |
| Scope | Minimal route group/API product/scope |
| Suite | An enabled signing suite supported by both sides |
| Lifetime | notBefore/notAfter, rotation cadence, overlap policy |
| Capacity | Appropriate quota/rate limit/size limit |
| Custodians | Owner, security contact, on-call |
| Revocation | Who can revoke, effective latency |
| Audit | Ticket/approval ID, immutable audit event |

Default to **least privilege**; do not grant wildcard tenants or global admin scopes just for faster integration.

## 6. Secret Generation: Entropy and CSPRNG

HMAC is designed to use a secret key as a **byte sequence**. A practical choice for server-to-server HMAC-SHA256 is **32 random bytes (256 bits)** from a CSPRNG, aligned with the system's security policy and key-generation requirements. HMAC-SHA512 may use longer keys per policy, though **using SHA-512 does not strictly mandate 64 bytes**; what matters is entropy source and key protection.

**Do not use:**

- `UUID.randomUUID().toString()` as a default HMAC key (UUIDs have fixed structure and are not equivalent to a 256-bit random key).
- `System.currentTimeMillis()`, sequential numbers, emails, tenant IDs, or guessable passwords.
- `java.util.Random` or a hash of the current time as an entropy source.
- Sample secrets from documentation or copy-pasted across customers.
- The same secret for `dev`, `staging`, and `production`.

### Java 17: Generating Key Bytes With SecureRandom

~~~java
import java.security.SecureRandom;
import java.util.Base64;

final class HmacSecretGenerator {
    private final SecureRandom random;

    HmacSecretGenerator(SecureRandom random) {
        this.random = random;
    }

    byte[] generate256BitKey() {
        byte[] raw = new byte[32];  // 256 bits
        random.nextBytes(raw);
        return raw;
    }

    String encodeForOneTimeDelivery(byte[] raw) {
        // Base64 is encoding, NOT encryption.
        if (raw == null || raw.length != 32) {
            throw new IllegalArgumentException("Invalid key length");
        }
        return Base64.getEncoder().encodeToString(raw);
    }
}
~~~

This example uses `SecureRandom` with the configured provider; in production, a cloud KMS/HSM generate API or FIPS-approved DRBG may be used for compliance. Evaluate `SecureRandom` thread safety and provider lifecycle per deployment, and never construct a custom-seeded PRNG.

When using Base64, **32 bytes become 44 padded Base64 characters**. The encoded string length is not its entropy; do not conclude 44 characters contain 44 bytes of entropy. **Base64 is not encryption**: anyone who reads the Base64 string recovers the full secret.

### Key-Generation Tests

- Every generation call must return the exact specified length.
- Base64 decoding must yield the exact original bytes.
- Never return a hardcoded secret from source config.
- Never expose the secret in logs, metrics, or exceptions.
- Different credentials must not share identical bytes (a uniqueness check is a smoke test, not a proof of entropy).
- KMS/HSM generation failures must halt provisioning, never falling back to a weak source.

## 7. Key Material, Key ID, and Naming

A key ID may be an opaque random identifier or a prefixed name that aids operations:

~~~text
partner-a-prod-k004
partner-a-stg-k002
partner-b-prod-k001
~~~

These examples are **not security boundaries**. Do not trust prefixes like `partner-a` or `prod` in a header as proof of owner/environment; the server must query the registry and inspect true metadata.

Recommendations:

- Key IDs must be unique; never reuse after revocation.
- Never embed the secret inside the key ID.
- Never infer permissions from key ID string patterns.
- Bind each exact key ID to **one credential record** containing secret reference, suite, client owner, and status.
- Maintain an internal key fingerprint if reconciliation is needed, though fingerprints **never substitute for the secret** or HMAC verification.
- In multi-region systems, synchronize key IDs and policy revisions consistently within acceptable bounds.

### Secret per Client, Environment, and Purpose

| Organization Model | Impact |
|---|---|
| One secret for all clients | **Avoid:** breaks isolation and complicates audit/revocation |
| One secret per client + environment | Suitable for many server-to-server APIs |
| One secret per credential/key version | Supports clean rotation/overlap |
| One secret per signing suite/key version | Prevents algorithm/key confusion |
| One secret shared across microservices | Requires threat modeling; large blast radius |
| Secrets separated by API audience | Helps limit cross-service replay |

A model may allow multiple credentials per client for rotation, provided there is a **cap on simultaneous `ACTIVE` keys** and overlap deadlines are tracked.

## 8. Server-Side Secret Storage: No Source Files or Plain Databases

The server needs access to the HMAC key material to recompute expected MACs (unless verifying via an appropriate HSM/key handle). Therefore, **you cannot simply store a one-way hash of the secret like a password** and compute HMAC with it, unless the protocol itself changed so the client also uses that hash as its key (making the hash the new secret).

A common deployment pattern:

~~~text
Credential Registry (metadata)
  keyId: partner-a-prod-k004
  clientId: partner-a
  ownerTenant: tenant-a
  status: PENDING_ACTIVATION
  suite: hmac-v1-sha256
  secretRef: secret-manager://prod/hmac/cred-7f31
  revision: 17

Secret Manager / KMS / HSM
  encrypted key material or non-exportable key handle
  least-privilege IAM policy
  access audit, rotation control, high availability
~~~

Protect secret storage **at rest** and **in transit**; prevent raw secrets from leaking into caches/snapshots/logs. The secret manager must grant the server workload read access solely to the required credential's secret, rather than granting list/read permissions over the entire vault to every service.

### Common Mistakes

- Storing raw secrets in `application.yml` or Git.
- Sharing secrets or vault namespaces across environments.
- Allowing operators to inspect any client's secret via a debug API.
- Copying secrets into unencrypted/no-TTL local Redis caches.
- Disabling encryption/TLS in the secret-manager client.
- Using a global `static final String HMAC_SECRET` across all tenants.
- Logging `SecretKeySpec`, env values, or configuration dumps.

In Java, secrets that pass through `String` may remain in heap memory until GC. `byte[]` arrays can be cleared after use with `Arrays.fill(raw, (byte) 0)`, though this **does not guarantee** all copies in the JVM, JCA provider, TLS buffers, or secret manager SDK are wiped. Lifecycle management and minimizing copies matter more than claiming "complete zeroization" on a managed runtime.

## 9. Securely Distributing Secrets to the Right Client

A shared secret must reach both the client and server over an authenticated, confidential channel.

**Do not send via** group chat, plain email, ticket text, public attachments, URL query parameters, or monitoring dashboards. These are easily retained in history, access logs, backups, browser sync, or screenshots.

One pattern:

1. An authenticated admin requests credential creation for the client.
2. The server creates `PENDING` metadata and the raw secret inside the secure key manager.
3. The system issues a **one-time retrieval capability** bound to the designated client/recipient, with a short TTL and restricted scope.
4. The recipient signs into the authenticated channel and opens the retrieval endpoint over TLS, with MFA/mTLS if required by policy.
5. The secret is displayed **once** or delivered directly over an encrypted channel into the client's secret manager.
6. After retrieval or expiration, the retrieval token is revoked and cannot be reused.
7. The client confirms possession via an HMAC challenge; the server activates per policy.

**One-time tokens must not be passed freely in URLs.** If the token is a bearer secret exposed in query strings, referrers, or access logs, an attacker could claim the one-time retrieval first. Prefer tokens over authenticated channels, short-lived, bound to user/session/workload, and passed in the body/authorization header per design; enforce anti-replay on the retrieval token itself.

### What If the Client Generates Its Own Secret?

Some integrations opt for a **client-generated shared secret** submitted to the server over an authenticated management channel. This is acceptable only with entropy-checking policies, generation-source controls, and a trusted transport channel. Usually **server-generated** secrets are easier to standardize and audit. Never accept an arbitrary user-entered password as an HMAC secret.

### Client-Side Receiving Channel

- Server-to-server clients store secrets in their own vault/secret manager, never in repositories.
- If using deployment environment variables, control who can inspect process environments/containers, CI variables, and logs; do not treat env vars as a fully secure secret manager.
- The secret must reach the right production workload via a trusted IAM identity.
- Never embed secrets in SDK binaries, browser JS bundles, mobile APKs, or static web content.

## 10. Credential States and Activation Timing

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_APPROVAL
    PENDING_APPROVAL --> PENDING_DELIVERY: approved
    PENDING_DELIVERY --> PENDING_ACTIVATION: delivered/retrieved
    PENDING_ACTIVATION --> ACTIVE: proof of possession + policy
    PENDING_ACTIVATION --> REVOKED: timeout/abort
    ACTIVE --> GRACE: planned rotation overlap
    GRACE --> REVOKED: overlap ended
    ACTIVE --> REVOKED: emergency revoke
    ACTIVE --> EXPIRED: notAfter
    GRACE --> EXPIRED: notAfter
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

This is an **illustrative state machine**. Applications may use `PENDING`/`ACTIVE`/`DISABLED`/`REVOKED`/`EXPIRED`/`GRACE`, provided they clearly define **which states the verifier permits to accept requests**.

| Status | Permitted to Verify Business Requests? | Notes |
|---|---|---|
| REQUESTED / PENDING_APPROVAL | No | Credential not yet issued |
| PENDING_DELIVERY | No | Secret created but not yet delivered to recipient |
| PENDING_ACTIVATION | No | Possession not yet proven |
| ACTIVE | Conditionally | Still requires MAC/timestamp/nonce/authz |
| GRACE | Conditionally, until overlap ends | Only for old key within scope |
| REVOKED | No | Never auto-reactivated |
| EXPIRED | No | Valid MAC is still rejected |

**Do not auto-activate** merely because the secret was created. Some systems omit a separate proof-of-possession step and activate via a verified administrative procedure; in that case, document the risk and approval criteria explicitly instead of claiming the server proved client key possession.

## 11. Proof of Possession: Confirming the Recipient Has the Secret

After the client retrieves key K4, it may be required to sign a **non-business challenge**:

~~~text
challengeId: activate-7f31
credentialId: cred-7f31
keyId: partner-a-prod-k004
audience: hmac-activation-service
expiresAt: 2026-11-28T04:15:00Z
serverNonce: 9d5b14ee-32bf-4289-94e0-7f7319a6d1c4
~~~

The server generates a single-use challenge bound to the exact credential/client/activation session and channel. The client computes the HMAC over the **specified challenge bytes** and sends the key ID and MAC, without returning the raw secret.

~~~mermaid
sequenceDiagram
    participant C as Client Workload
    participant M as Management API
    participant V as Secret Manager
    C->>M: Authenticated enrollment + retrieve K4
    M->>V: Secure one-time access to secret
    V-->>C: Secret via trusted retrieval channel
    C->>M: Request activation challenge
    M-->>C: challengeId + nonce + audience + expiry
    C->>C: HMAC(K4, canonical challenge)
    C->>M: challengeId + proof signature
    M->>M: Verify exact K4, one-time challenge, owner grant
    M-->>C: Activation accepted / rejected
~~~

When designing challenges, guard against:

- Replaying the activation proof itself.
- Cross-environment challenges: `staging` must not activate `production`.
- Cross-client challenges: credential A must not activate B.
- Cross-service challenges: activation proofs must not be valid business request MACs.
- Suite/algorithm downgrade between challenge issuance and verification.
- Timing attacks, logging raw proofs/secrets, and expiry bypasses.

**Do not treat proof-of-possession as granting tenant permissions.** It only proves the sender holds K4 at challenge time; authorization still comes from the provisioning policy/registry.

## 12. Provisioning Failures Must Fail Closed

If the secret manager, RNG/KMS, credential registry, or audit infrastructure fails, provisioning must not "partially succeed" in a way that leaves a credential `ACTIVE` without a secret or missing audit records.

| Failure | Recommended Behavior |
|---|---|
| SecureRandom/KMS generate failure | Abort issuance; do not fall back to weak PRNG |
| Vault write failure | Keep credential inactive; clean up temporary metadata/secret |
| Registry write fails after secret creation | Reconcile/orphan cleanup; do not leave orphaned keys issued |
| One-time retrieval token expired | Revoke token, reissue token or regenerate key per policy |
| Client fails to confirm PoP | Do not activate; expire into revoke/cleanup |
| Audit log unavailable when audit is mandatory | Fail provisioning or use an evaluated durable queue |
| Secret manager returns stale version | Do not mark ACTIVE while metadata and key version mismatch |
| Policy cache not yet updated | Do not advertise key readiness until verifiers receive state |
| Approval revoked | Halt issuance/activation |

An **idempotent provisioning workflow** is needed so retried requests do not inadvertently create multiple `ACTIVE` keys. An operation ID/approval ID identifies retries of the **admin command**, though it never replaces HTTP HMAC client nonces.

### Practical Atomicity

Storing metadata in a relational DB and secrets in a vault usually **cannot share a single ACID transaction**. Use a stateful workflow:

~~~text
PENDING_REQUEST
  -> APPROVED
  -> KEY_MATERIAL_CREATED
  -> VAULT_STORED
  -> RETRIEVAL_READY
  -> ACKNOWLEDGED
  -> ACTIVE
~~~

A reconciler can handle incomplete operations, revoke retrieval tokens, clean up orphaned vault entries, or safely resume. **Never set ACTIVE prematurely** to mask distributed transaction errors.

## 13. Java 17: Credential Issuance Service Separating Metadata From Secrets

An implementation model should separate **credential metadata**, **secret storage**, and **delivery authorization**. The class below illustrates the architecture of key creation and is not a complete endpoint.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import java.util.UUID;

record CredentialRequest(
    String clientId,
    String ownerTenant,
    String environment,
    String signingSuite,
    String approvalId
) {}

record ProvisioningReceipt(
    String credentialId,
    String keyId,
    String state,
    Instant createdAt
) {}

interface CredentialRegistry {
    // Write inactive record with explicit revision/ownership.
    void createPending(
        String credentialId, String keyId,
        CredentialRequest request,
        String secretRef, Instant createdAt);

    void markDeliveryReady(String credentialId);
}

interface ProtectedSecretStore {
    // Store with encryption, least privilege, and audit.
    // Do not log or return secret in exceptions.
    String putNew(String credentialId, byte[] secret);

    void revokeOrDeleteOrphan(String secretRef);
}

final class CredentialProvisioningService {
    private final HmacSecretGenerator generator;
    private final ProtectedSecretStore secretStore;
    private final CredentialRegistry registry;
    private final Clock clock;

    CredentialProvisioningService(
            HmacSecretGenerator generator,
            ProtectedSecretStore secretStore,
            CredentialRegistry registry,
            Clock clock) {
        this.generator = Objects.requireNonNull(generator);
        this.secretStore = Objects.requireNonNull(secretStore);
        this.registry = Objects.requireNonNull(registry);
        this.clock = Objects.requireNonNull(clock);
    }

    ProvisioningReceipt prepare(
            CredentialRequest req) {
        // Prerequisites enforced at the admin layer:
        // - authenticated admin/workload, approved request
        // - authorized owner tenant, environment, suite
        // - idempotency/transaction/recovery policy

        String credentialId = UUID.randomUUID().toString();
        String keyId = "hmac-" + UUID.randomUUID();
        byte[] raw = generator.generate256BitKey();
        String ref = null;

        try {
            ref = secretStore.putNew(credentialId, raw);
            registry.createPending(
                credentialId, keyId, req, ref, clock.instant());

            // Never return raw secret in the receipt.
            registry.markDeliveryReady(credentialId);
            return new ProvisioningReceipt(
                credentialId, keyId,
                "PENDING_DELIVERY", clock.instant());
        } catch (RuntimeException failure) {
            // Illustrative compensation only; do not delete blindly.
            // Production requires workflow state and a reconciler.
            if (ref != null) {
                try {
                    secretStore.revokeOrDeleteOrphan(ref);
                } catch (RuntimeException cleanupFailure) {
                    // Durable audit/reconciliation instead of
                    // swallowing an orphaned secret.
                    failure.addSuppressed(cleanupFailure);
                }
            }
            throw failure;
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }
}
~~~

**Correctness analysis:**

- `CredentialRequest` is assumed to have **already passed admin-layer approval** in this example. Never expose `prepare` publicly to unauthenticated callers.
- The receipt contains only metadata: `keyId` **is not a secret**.
- The secret is kept separately in `ProtectedSecretStore`. If the store retains the byte array beyond the call, it must make a controlled copy; the example assumes `putNew` processes it synchronously.
- `UUID` is used solely for **opaque IDs**, while the secret itself is generated via `SecureRandom`, **not** UUID.
- `Arrays.fill` shortens retention of the raw buffer but does not guarantee all copies in JCA or the vault client are cleared.
- Compensation deletion on registry write failure can race if the backend already uses the same reference; production must implement a tightly designed **idempotent workflow, orphan state, and reconciler**. Do not treat this snippet as a self-sufficient atomic distributed transaction.
- One-time delivery, proof-of-possession, optimistic locking, policy revision, audit events, and operation idempotency are omitted here and must be added before production.

### Records Must Not Contain Dangerous Fields

~~~java
// Do not put raw secret into a record's toString()
// which controllers, loggers, or debuggers might print automatically:
record UnsafeCredential(String keyId, String rawSecret) {}

// Separate metadata responses from the one-time retrieval channel.
record PublicCredentialInfo(
    String keyId,
    String signingSuite,
    String status,
    String notAfter
) {}
~~~

For admin APIs, default to **never serializing the secret** in standard responses. One-time retrieval endpoints need dedicated types, `no-store`, and strict access control; never allow a generic `GET /credentials/{id}` to return key material.

## 14. Spring Security: Protecting the Issuance API

Administrative paths for provisioning secrets must be protected **using existing identity**, separate from client HMAC routes. Example with Spring Security 6 Servlet:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain credentialAdminChain(HttpSecurity http)
        throws Exception {
    http
        .securityMatcher("/admin/hmac-credentials/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.POST,
                "/admin/hmac-credentials/**")
            .hasAuthority("HMAC_CREDENTIAL_ADMIN")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

This is an **illustrative configuration snippet**; you still need filter-chain ordering for other routes, deployment-appropriate CSRF policy, scope/audience/issuer checks, approval/workflow enforcement, outbound security headers, and access auditing. `hasAuthority` alone does not replace **owner tenant/client authorization** inside the service.

### Management Endpoint Design

| Action | Example HTTP | Who Is Permitted? |
|---|---|---|
| Request credential | `POST /admin/hmac-credentials` | Client owner or delegated credential admin |
| Approve | `POST /admin/hmac-credentials/{id}/approve` | Independent approver per policy |
| One-time retrieve secret | `POST /admin/hmac-credentials/{id}/retrieve` | Authenticated/designated recipient |
| Start PoP | `POST /admin/hmac-credentials/{id}/challenge` | Designated recipient and pending credential |
| Submit PoP | `POST /admin/hmac-credentials/{id}/activate` | Holder of key and session |
| Initiate rotation | `POST /admin/hmac-credentials/{id}/rotate` | Authorized owner/admin |
| Revoke | `POST /admin/hmac-credentials/{id}/revoke` | Security admin or emergency responder |
| View metadata | `GET /admin/hmac-credentials/{id}` | Owner/authorized admin, excluding secret |

These routes are **design examples**, not default Spring Boot endpoints. Enforce **record-level authorization** to prevent IDOR: an admin with `HMAC_CREDENTIAL_ADMIN` for one tenant must not manage credentials of another tenant without explicit grants.

**Do not** use `GET` for one-time retrieval if browsers/proxies might preload or cache it. Even with `POST`, responses require `Cache-Control: no-store`, HTTPS, no raw secret logging, and CSRF protection if using cookie sessions.

## 15. Once the Secret Is Issued: Requests Must Authenticate Under the Canonical Contract

Provisioning a secret only enables running the protocol. An illustrative signing contract:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/orders?currency=VND
application/json
partner-a
partner-a-prod-k004
2026-11-28T04:20:00Z
4ebf5e86-7378-4e4c-b59c-bdbcbf1956b3
<sha256-hex-of-raw-body>
~~~

Lines use LF/UTF-8 with no trailing LF; the final digest is a **placeholder**, not yet a golden vector. A real contract must specify method, raw URI/query, signed header duplication/normalization, body bytes, timestamp/nonce, signature encoding, and key ID.

After the client retrieves K4, a valid HTTP request must satisfy:

1. `X-Key-Id` selects exactly credential K4; never "try every secret until one matches."
2. Credential state is `ACTIVE` and matches environment/API audience.
3. Server computes `SHA-256(rawBodyBytes)` per contract, without parsing and re-serializing JSON.
4. Server constructs canonical bytes **identical to the client** across proxies/gateways.
5. HMAC-SHA256 matches under **secret K4**; MAC compared via an appropriate constant-time API.
6. Timestamp falls within the acceptance window; nonce is unclaimed.
7. Replay store performs an **atomic claim after MAC succeeds**.
8. Principal is built from the **trusted registry**, never from self-declared client headers.
9. Authorization checks tenant/action/resource permissions independently.

### Java 17: Reference HMAC Primitive

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacRequestCrypto {
    static byte[] compute(byte[] secret, byte[] canonical) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                secret, "HmacSHA256"));
            return mac.doFinal(canonical);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HMAC-SHA256 unavailable", ex);
        }
    }

    static boolean matches(
            byte[] secret,
            byte[] canonical,
            String signatureBase64) {
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(
                signatureBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32) return false;

        // Demo profile: requires standard padded Base64.
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(signatureBase64)) {
            return false;
        }

        return MessageDigest.isEqual(
            compute(secret, canonical), supplied);
    }
}
~~~

This is solely a **MAC helper**, not a complete verifier; it does not check key status, signed bytes, replay, timeouts, or authorization. Secrets should be retrieved from the secret manager using the credential's reference and never printed to logs. In non-exportable HSM gateway scenarios, `compute` will need a provider-specific key handle rather than a byte array.

### Key Material and MAC Output Must Not Be Confused

`X-Signature` is the HMAC output, not the shared secret. While signatures appearing in HTTP logs do not reveal the secret if the algorithm/key is strong, you should still **avoid logging full signatures** because a signature paired with timestamp/nonce/body can become a replayable signed request.

## 16. Provisioning a New Secret on Rotation: Never Overwrite the Old Key

**Rotation** creates a **new** key/version, delivers it to the client, and shifts traffic over a controlled overlap window.

~~~mermaid
sequenceDiagram
    participant A as Credential Admin
    participant V as Vault / Registry
    participant C as Client Workload
    participant S as HMAC Server
    A->>V: Create K5, secret S5, status PENDING
    V-->>A: K5 metadata; secure retrieval ready
    C->>V: Authenticated one-time retrieval K5
    C->>S: Activation challenge signed with S5
    S-->>C: K5 ACTIVE / cutover allowed
    C->>S: API request signed with K5
    S-->>C: 2xx when authz allowed
    A->>V: End overlap, revoke K4
    C->>S: Stale request signed with K4
    S-->>C: Authentication failed
~~~

**Do not overwrite K4's secret in place** while clients still send `X-Key-Id: K4`. If K4 points to S4 at one moment and S5 at another, clients cannot tell which key is live, requests fail sporadically with 401, and verifiers are tempted to try multiple secrets.

### Scheduling the Cutover

| Phase | Server | Client | Verification |
|---|---|---|---|
| Prepare | Create K5 `PENDING`, vault stores S5 | No change | Approval + retrieval test |
| Exchange | Secure K5 delivery | Store S5 in client vault | K5 PoP challenge passes |
| Dual-key | K4 `ACTIVE`, K5 `ACTIVE` | Canary uses K5, falls back to K4 if policy allows | Negative tamper/replay + authz |
| Preferred new | K5 preferred, K4 `GRACE` | Majority of traffic uses K5 | Metrics by internal key version |
| Cutover | K4 `REVOKED`, K5 `ACTIVE` | K5 only | Valid K4 MAC still rejected |
| Cleanup | Delete/restrict raw S4 per retention policy | Remove S4 from client secret manager | Audit proves no remaining usage |

If an incident shows **K4 was exposed**, do not keep a long K4 overlap as in routine rotation. You may need to **revoke immediately** and accept downtime for clients that have not yet received K5, depending on the threat model.

### When Two Keys Are ACTIVE Simultaneously

The verifier uses only the **declared key ID**; it must not try K4 if a request declares K5 with an invalid MAC. During credential rotation, principal mapping and authorization scopes must remain consistent; do not give K5 a wildcard tenant while K4 only had `tenant-a`.

## 17. Lost or Exposed Secrets: Revocation and Recovery

Suspicious events include:

- Secret appearing in a Git commit, CI log, stack trace, support ticket, or chat.
- Unauthorized access to a cloud/secret manager account.
- Partner owner loses control of a server/CI environment holding the secret.
- Multiple unexpected clients using the same key ID/secret.
- Signed requests arriving from unusual IPs/regions with the credential.
- Secret appearing in a public browser/mobile bundle.

### Incident Response Runbook

1. **Triage:** identify key ID/credential/client/tenant/environment and impact; never paste the secret value into incident tickets.
2. **Contain:** lock the affected credential in the verifier/registry; if risk is ongoing, **revoke immediately**.
3. **Invalidate:** refresh credential state/policy caches across gateways/backends; verify freshness and fail closed if state cannot be determined.
4. **Replace:** generate a **new** secret and new key ID using the trusted provisioning workflow; never reuse old secrets.
5. **Redis/nonce:** ensure replay protection stays active for re-sent requests; never wipe the nonce store as an arbitrary "key reset" step.
6. **Audit:** investigate access logs, provisioning approvals, retrieval events, credential usage, and side effects using safe metadata.
7. **Test:** a valid K4 MAC under the old secret must be **rejected** on every gateway/node; new K5 passes if activated.
8. **Close:** purge secret from exposed locations, tighten permissions, improve runbooks, and monitor for anomalies.

**Do not** consider removing a secret from Git history as complete remediation: if a secret was ever exposed, **revoke/rotate** even after rewriting commits. Similarly, do not just hide `X-Key-Id` from a discovery/portal UI; the verifier itself must reject the key.

### If the Secret Manager Itself Was Compromised

Multiple credentials may need rotation based on blast radius, along with locking IAM access, rotating encryption/KMS keys, reviewing audit logs, and checking for unauthorized creations/retrievals before re-opening provisioning.

## 18. Timestamps, Nonces, and Replay on Day One of Operations

Provisioning does not end when a secret exists. New clients frequently cause errors due to **clock drift**, nonce reuse, or canonical URL mismatches.

**Request integration checklist:**

- Sync NTP/trusted clock; standard UTC timestamp format.
- Timestamp and nonce **included in signed bytes**.
- Each HTTP attempt uses a fresh nonce with sufficient entropy; never use the timestamp as a nonce.
- Replay store uses `SET NX + TTL` or equivalent atomic primitive.
- Claim nonce only **after a valid MAC**; invalid MACs must not occupy nonces.
- TTL covers the full freshness window, including timestamps at the future boundary.
- Multi-instance/gateway setups share the same replay store scope per contract.
- Secret/key ID rotation does not create a replay namespace that inadvertently permits reuse.
- Retries after timeouts use a fresh nonce and a separate **business idempotency key**.

Redis example:

~~~redis
SET hmac:nonce:v1:<scope-digest> 1 NX PX 660000
~~~

With a symmetric `±5 minute` freshness window, an **11-minute** TTL is an example providing margin when a request is claimed at the future timestamp boundary, assuming the corresponding clock policy. Do not treat `660000` as a universal standard for all APIs; derive TTL from the real contract's acceptance window and clock skew.

**Do not** implement `GET nonce` followed by `SET nonce`—two concurrent requests can both pass. Redis timeouts/lost ACKs must be treated as **UNKNOWN** and fail closed, not treated as first-use.

### Retries and Idempotency

A request signed with K4/nonce N1 may be accepted and create a payment before the client times out. The client **must not resend the exact N1 signature** expecting the replay guard to let it through. Re-sign a new request with nonce N2 and the same business idempotency key so the server avoids creating a duplicate payment. The nonce protects **authentication evidence**, whereas idempotency protects **business intent**.

## 19. Gateway/Proxy: Where Does the Secret Live?

There are two primary architectures.

### A. Gateway Verifies HMAC

The gateway accesses the client's secret and validates canonical request/timestamp/nonce. The backend does not necessarily need the client's raw secret. However, the gateway becomes a **trust boundary**:

- The gateway must load secrets via appropriate IAM/vault; never hardcode keys into config files.
- The gateway issues a trusted identity assertion only after auth passes.
- The backend verifies the gateway peer via mTLS/workload identity or a signed internal assertion with issuer/audience/expiry/method/target/body bindings.
- Never allow clients to send `X-Authenticated-Client` or `X-Original-URI` and have the backend trust them.
- Once the gateway claims the client nonce, the backend must not claim **the exact same client nonce** on the same replay key; use a separate internal assertion `jti`/anti-replay if needed.

### B. Backend Verifies HMAC

The gateway forwards signed headers/body and raw request target per contract; the backend reads secret K4 from trusted storage and verifies. The gateway must not rewrite/gzip/normalize signed fields outside the contract.

| Proxy Transformation | Mandatory Question When Provisioning Client |
|---|---|
| Public path → internal path | Which URI does the client sign, and which does the verifier see? |
| HTTP/2 → HTTP/1.1 | Are headers and canonical request preserved? |
| Duplicate signed headers | Does the proxy reject ambiguity? |
| Query sorting or percent-encoding | Does raw query change after signing? |
| JSON transformation | Does the body digest still match the bytes? |
| gzip decompression | Does the contract sign compressed or decompressed bytes? |
| TLS termination | What is the trust boundary of forwarded metadata? |

**Operational conclusion:** secret issuance documentation should ship with a **versioned signing contract**, public endpoints, signing suite, header names, timestamp/nonce policy, and proxy handling rules. Never just hand over a Base64 string and leave the client to guess how to sign.

## 20. Multi-Tenant: Provision Secrets by Principal, Enforce Permissions by Policy

A client may hold key K4 for `tenant-a` yet attempt to call an endpoint targeting `tenant-b`. A valid HMAC proves the client holds secret K4; **it does not prove permission for `tenant-b`**.

~~~mermaid
flowchart TD
    A["Request with K4 and signed tenant=b"] --> B["Lookup K4 from registry"]
    B --> C["Owner principal=partner-a, ownerTenant=a"]
    C --> D{"MAC, key state, timestamp, nonce valid?"}
    D -->|No| X["401 authentication"]
    D -->|Yes| E["Trusted principal partner-a"]
    E --> F{"Grant for tenant-b and resource/action?"}
    F -->|No| Y["403/404 authorization"]
    F -->|Yes| G["Business request processed"]
~~~

**Anti-pattern:** registering a credential under a `tenantId` from a self-declared client header and placing that `tenantId` straight into `SecurityContext` as the effective tenant. Even when the tenant header is covered by HMAC, that only protects the integrity of the **client-requested claim**, not authorization.

### Provisioning Affects Authorization

- Credential records bind owner client/tenant from IAM.
- Granted scopes come from approvals, not self-declared request payloads.
- Activation does not automatically grant access to all tenants.
- When a credential is revoked, new requests fail authentication.
- When a tenant grant is removed, HMAC may remain mathematically valid, yet authorization must deny.
- Auditing distinguishes **credential created/activated** from **grant created/removed**.

Key rotation must preserve the client's scope under current policy without accidentally expanding permissions during migration.

## 21. Observability and Auditing Without Exposing Secrets

An audit event may include:

~~~json
{
  "event": "HMAC_CREDENTIAL_ISSUED",
  "credentialId": "cred-7f31",
  "clientId": "partner-a",
  "environment": "production",
  "keyVersion": "k004",
  "suite": "hmac-v1-sha256",
  "approvalId": "approval-981",
  "actor": "authenticated-admin-id",
  "result": "PENDING_DELIVERY",
  "occurredAt": "2026-11-28T04:00:00Z"
}
~~~

**Never** place `secretBytes`, one-time retrieval tokens, expected MACs, vault ciphertext, raw bodies, or sensitive canonical requests into audit events.

Events to record under access control:

1. `CREDENTIAL_REQUESTED`/`APPROVED`/`DENIED`.
2. `SECRET_GENERATED`, `VAULT_STORED`, without values.
3. `ONE_TIME_RETRIEVAL_CREATED`/`CONSUMED`/`EXPIRED`, without bearer tokens.
4. `PROOF_OF_POSSESSION_PASSED`/`FAILED`.
5. `CREDENTIAL_ACTIVATED`/`ROTATED`/`GRACE_STARTED`.
6. `CREDENTIAL_REVOKED`/`EXPIRED`.
7. `CREDENTIAL_ACCESS_POLICY_CHANGED`.
8. `PROVISIONING_FAILED`/`ORPHAN_RECOVERED`.
9. `SECRET_ACCESS_DENIED`/`UNUSUAL_READ_PATTERN`.

### Low-Cardinality Metrics

| Logical Metric | Suggested Labels | Goal |
|---|---|---|
| `hmac.provisioning.requests` | env, result, step | Provisioning success rate |
| `hmac.provisioning.duration` | env, step | Per-step latency |
| `hmac.credential.state` | env, state, suite | Credential count by state |
| `hmac.secret.retrieval.attempts` | env, result | Detect anomalous retrievals |
| `hmac.credential.rotation.overlap` | env, suite | Track keys still in GRACE |
| `hmac.authentication.attempts` | route, suite, result, reason | Track post-activation errors |
| `hmac.replay.claims` | result | Monitor anti-replay |
| `hmac.secretmanager.errors` | dependency, reason | Availability incidents |

All labels must belong to a finite allowlist. **Do not use** raw secrets, key IDs, client IDs, tenant IDs, nonces, signatures, retrieval tokens, or request IDs as Prometheus labels due to cardinality/PII and leakage risks.

### Actionable Alerts

- Unusual rise in `PENDING_DELIVERY` credentials or backlog exceeding SLA.
- Increase in one-time retrieval failures.
- Secret manager/registry unavailable on critical routes.
- `REVOKED` key still yielding **authentication accepted** on any node.
- `GRACE` key still receiving traffic near cutover time.
- Secret reads outside expected workload/service identities.
- Newly `ACTIVE` credential consistently getting 401 on positive synthetic HMAC requests.
- Replay rate spiking after rollout (possibly client nonce reuse or double-registered filter).

Alerts must link to a runbook, on-call owner, and **secret-free** investigation queries.

## 22. Daily Operations Runbook: Mandatory Checkpoints

| Milestone | Responsible Party | Completion Evidence |
|---|---|---|
| Approval | Client owner + policy approver | Approval ID, environment, scope |
| Key generation | Credential service/KMS | Entropy source, key length, unique key ID |
| Vault storage | Secret manager operator | Secret ref, access policy, revision |
| Secure delivery | Client owner/management portal | Retrieval consumed, actor, TTL |
| Activation | HMAC verifier + registry | PoP passed or equivalent policy criteria |
| Integration smoke | Client + security test harness | Valid HMAC, wrong MAC, replay, authz |
| Rollout | Service on-call | Gateway/backend parity, cache freshness |
| Rotation | Credential owner | K5 passes, K4 grace → revoked |
| Emergency revoke | Security responder | Old key rejected across all regions |
| Cleanup | Key-management service | Token/secret retention, orphan reconciliation |

**All steps must use test/sandbox data when testing before production.** Never "re-test" by printing production secrets into a terminal or CI output.

### Partner Onboarding Checklist

1. Verify partner, environment, official contact, and owner.
2. Select signing contract `HMAC-REQUEST-V1` or live suite; freeze test vectors.
3. Lock canonical method/URI/query/signed headers/body digest and signature encoding.
4. Issue environment-specific **separate** key ID and secret.
5. Exchange key material via secure retrieval; never send secrets in tickets.
6. Confirm partner stored key in their vault and completed PoP.
7. Activate credential per policy with least-privilege scope, TTL/expiry, and rate limits.
8. Run positive signed request; server uses exact key ID and verifier.
9. Run wrong-secret, body-tamper, and replay negatives; zero side effects.
10. Run separate tenant authorization negative; do not infer permissions from valid MAC.
11. Test public gateway/forwarded headers and body transformations.
12. Record rotation schedule, revocation contact, and incident procedure.

## 23. Secret Provisioning Operational Test Matrix

| ID | Condition | Expectation |
|---|---|---|
| OPS-01 | Request lacks admin identity | Do not issue |
| OPS-02 | Admin wrong tenant/owner | Deny; do not leak credential |
| OPS-03 | Missing/expired approval | Do not create ACTIVE key |
| OPS-04 | Valid client/tenant and approval | Create PENDING metadata |
| OPS-05 | Generate 32-byte secret via CSPRNG | Exact length/encoding |
| OPS-06 | Two key-generation requests | No secret/key ID reuse |
| OPS-07 | KMS RNG fails | Fail closed; no weak PRNG |
| OPS-08 | Vault write fails | Not ACTIVE; reconcile orphan |
| OPS-09 | Registry write fails after vault put | Compensation/audit; no orphaned issuance |
| OPS-10 | Retrieval token expired | Do not return secret |
| OPS-11 | Retrieval token reused | Deny; do not reveal a second time |
| OPS-12 | Wrong client recipient | Deny; do not leak key existence |
| OPS-13 | Retrieval over HTTP/no TLS | Reject at ingress |
| OPS-14 | Retrieval response cacheable | Test FAIL; must be no-store |
| OPS-15 | Secret appears in log/ticket/audit | Test FAIL |
| OPS-16 | Valid activation PoP | Activate if approval still valid |
| OPS-17 | PoP with wrong secret | Do not activate |
| OPS-18 | PoP challenge reused | Reject replay |
| OPS-19 | PoP challenge wrong environment/audience | Reject |
| OPS-20 | PENDING key used to call API | 401/deny |
| OPS-21 | ACTIVE key, valid signed request | Auth passes with fresh nonce |
| OPS-22 | ACTIVE key, wrong MAC | 401, nonce not claimed |
| OPS-23 | Same signed request replayed | Reject; no business side effect |
| OPS-24 | Body/URI/header altered after signing | Reject canonical mismatch |
| OPS-25 | Valid key but wrong tenant permission | 403/404; no tenant data leak |
| OPS-26 | K4 and K5 rotation overlap | Exact key ID lookup per version |
| OPS-27 | Client declares K5 but signs with K4 secret | Reject; no fallback |
| OPS-28 | K4 REVOKED, MAC still valid | Reject across all nodes |
| OPS-29 | Stale cache after revocation | Fail revocation freshness test |
| OPS-30 | Secret manager timeout | Fail closed; no default secret |
| OPS-31 | Gateway rewrites external/internal URI | Verify per signing contract |
| OPS-32 | Client spoofs `X-Authenticated-Client` | No HMAC bypass |
| OPS-33 | Multi-node nonce store | Atomic claim, first-use only |
| OPS-34 | Two admin retries with same operation ID | Do not create 2 ACTIVE credentials |
| OPS-35 | Metadata GET returns raw secret | Test FAIL |
| OPS-36 | Key ID reused on rotation | Test FAIL |
| OPS-37 | Staging secret used in production | Reject |
| OPS-38 | Public browser/mobile code contains HMAC secret | Test FAIL |
| OPS-39 | K5 cutover complete, K4 still GRACE past deadline | Alert and revoke per policy |
| OPS-40 | One-time token in URL query/log | Test FAIL |
| OPS-41 | Rotation rollback after emergency revoke | Do not auto-reactivate old key |
| OPS-42 | Authorization grant removed, MAC still valid | Authn may pass, authz denies |
| OPS-43 | Audit service unavailable | Per audit policy, fail/durable queue, never silent |
| OPS-44 | ACTIVE key whose secretRef points to wrong version | Reject/reconcile key state |
| OPS-45 | Signed request via HTTP/2 proxy | Header/URI/body parity |
| OPS-46 | Attacker probes non-existent key IDs | Public error creates no enumeration oracle |
| OPS-47 | Credential issued but client never retrieves | Keep PENDING, expire/clean up |
| OPS-48 | Incident revokes K4, provisions K5 | K4 denied at all verifiers; K5 passes only after activation |

**Do not use a single HTTP 401 as proof everything works.** Tests with positive controls must verify the credential is genuinely `ACTIVE` and validly signed, then vary **one variable at a time**. Provisioning tests are separate from HMAC verifier and authorization tests, though E2E flows must connect them all.

## 24. JUnit 5: Testing Key Generation, Policy, and Receipt Non-Disclosure

Example key-generation tests without comparing against hardcoded literals:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class HmacSecretGeneratorTest {

    private final HmacSecretGenerator generator =
        new HmacSecretGenerator(new SecureRandom());

    @Test
    void generatesThirtyTwoRandomBytes() {
        byte[] key = generator.generate256BitKey();
        assertEquals(32, key.length);

        String encoded = generator.encodeForOneTimeDelivery(key);
        assertArrayEquals(
            key, Base64.getDecoder().decode(encoded));

        Arrays.fill(key, (byte) 0);
    }

    @Test
    void generatesDistinctKeysForIndependentCredentials() {
        byte[] a = generator.generate256BitKey();
        byte[] b = generator.generate256BitKey();

        assertFalse(Arrays.equals(a, b));
        Arrays.fill(a, (byte) 0);
        Arrays.fill(b, (byte) 0);
    }

    @Test
    void rejectsKeyOfWrongLengthForDelivery() {
        assertThrows(IllegalArgumentException.class,
            () -> generator.encodeForOneTimeDelivery(
                new byte[31]));
    }
}
~~~

**Limitation:** randomness tests here only catch obvious bugs like constant keys or wrong lengths. They **do not prove cryptographic entropy**; review the RNG/provider source, FIPS compliance, and key-generation policy.

### Testing That Receipts Do Not Return Secrets

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class ProvisioningReceiptTest {

    @Test
    void receiptContainsNoSecretField() {
        ProvisioningReceipt receipt =
            new ProvisioningReceipt(
                "cred-7f31", "partner-a-prod-k004",
                "PENDING_DELIVERY", Instant.EPOCH);

        assertEquals("PENDING_DELIVERY", receipt.state());
        assertEquals("partner-a-prod-k004", receipt.keyId());
        assertEquals(4,
            ProvisioningReceipt.class.getRecordComponents().length);
    }
}
~~~

In production, also test **HTTP response serialization** and automatic access logs rather than only the Java record structure. A custom serializer or exception message could still expose the secret.

### Integration Test Skeleton for Activation

~~~java
// Pseudocode: fixtures/approvalService/provisioningClient
// must be implemented by the project.
@Test
void wrongProofNeverActivatesCredential() {
    var req = fixtures.approvedRequest("partner-a", "production");
    var issued = provisioningClient.prepare(req);

    assertEquals("PENDING_DELIVERY", issued.state());

    var challenge = fixtures.activationChallenge(issued.keyId());
    byte[] wrongKey = fixtures.generateOtherSecret();
    byte[] proof = fixtures.signChallenge(challenge, wrongKey);

    assertThrows(AuthenticationException.class,
        () -> provisioningClient.activate(
            issued.credentialId(), challenge.id(), proof));

    assertEquals("PENDING_ACTIVATION",
        registry.find(issued.credentialId()).status());
}
~~~

This is a **test skeleton**, not standalone compilable code. Add tests for concurrency, atomic single-use token consumption, vault errors, and recovery workflows. E2E environments should use a mock secret manager or isolated vault tenant; never access real partner secrets.

## 25. Common Operational Mistakes and Fixes

### 25.1. Provisioning Secrets by Copy-Pasting Wiki Samples

**Wrong:** every client uses `change-me-please` or `test-secret`. **Right:** CSPRNG generates unique secrets per credential/environment with zero reuse.

### 25.2. Using an "Admin Password" as an HMAC Shared Secret

**Wrong:** passwords have low entropy and get reused across systems. **Right:** random byte keys compliant with key-generation policy, managed by vault/HSM.

### 25.3. Returning Secrets in Metadata GET Responses

**Wrong:** UI, browser caches, reverse proxies, or logs can retain them. **Right:** one-time retrieval over a trusted authenticated channel, `no-store` response, no body logging.

### 25.4. Assuming a Provisioned Secret Automatically Grants All-Tenant Access

**Wrong:** conflating authentication with authorization. **Right:** owner principal/tenant from registry, least-privilege scopes, grant/resource policy checked per request.

### 25.5. Putting Secrets in `application.yml` and Committing

**Wrong:** source control and CI artifacts retain secrets indefinitely. **Right:** `secretRef`/IAM and secret store; if a real secret was committed, revoke/rotate it.

### 25.6. Changing the Secret While Keeping the Same Key ID

**Wrong:** neither side knows which secret belongs to that ID, tempting multi-key trial. **Right:** new key ID/version with bounded overlap.

### 25.7. Lacking an Emergency Revocation Mechanism

**Wrong:** relying solely on scheduled rotation while leaked secrets stay usable. **Right:** security admins have a revocation runbook and verify state updates across all gateways/verifiers.

### 25.8. Storing One Global `HMAC_SECRET` for Everyone

**Wrong:** no client isolation and no independent key lifecycle. **Right:** exact credential/key ID lookup and isolated secret material.

### 25.9. Claiming Nonces Before Verifying MAC

**Wrong:** an unauthenticated attacker can exhaust valid users' nonces. **Right:** valid MAC first, then atomic claim.

### 25.10. Letting the Gateway Trust Client-Sent Identity Headers

**Wrong:** enables verifier bypass or principal spoofing. **Right:** strip untrusted headers; backend verifies gateway mTLS/signed assertions.

### 25.11. Failing to Check Client-Side Secret Storage

**Wrong:** client embeds the key in public JavaScript/mobile bundles. **Right:** provision shared secrets only to workloads capable of keeping them confidential.

### 25.12. Leaving Old Keys `ACTIVE` Indefinitely

**Wrong:** increases blast radius and undermines rotation guarantees. **Right:** bounded overlap, deadlines, monitoring, and policy-driven revocation.

### 25.13. Failing to Separate Key Delivery From Activation

**Wrong:** a key that has not reached the intended client can already authenticate requests. **Right:** `PENDING`/PoP or equivalent approved verification procedure with auditing.

### 25.14. Falling Back to a Default Secret on Vault Failure

**Wrong:** creates uncontrolled credentials and bypasses authentication. **Right:** fail closed and reconcile.

### 25.15. Debugging by Printing Full Canonical Requests and Signatures

**Wrong:** canonical requests may hold sensitive queries/bodies; signatures plus requests can be replayed. **Right:** log route group, protected internal key reference, reason enum, and correlation ID—never secrets or raw payloads.

## 26. Practical Scenario: Partner Received the Secret, Yet Requests Return 401

A production integration team provisions a credential for `partner-a`:

~~~text
clientId: partner-a
keyId: partner-a-prod-k004
suite: hmac-v1-sha256
ownerTenant: tenant-a
status: PENDING_ACTIVATION

Client is currently using:
  secret from staging
  signed URI: /public/v1/orders
  URI seen by backend: /internal/orders
  timestamp: local time, not UTC
  nonce: timestamp in seconds
  body: JSON parsed and re-serialized by signer
  retry: reuses nonce/signature
~~~

An engineer suggests: "Flip it to ACTIVE first, drop the body hash and nonce, and email the raw secret to debug together."

Explain:

1. Which bugs belong to **provisioning** rather than the MAC primitive?
2. Why is a staging secret rejected in production?
3. Should it be activated without PoP? If PoP is unavailable, what approved procedure replaces it?
4. When the client signs the external URI while the backend verifies the internal URI, what proxy contract is needed?
5. Why can re-serializing JSON in the signer alter the digest?
6. What risks arise from non-UTC timestamps and using timestamps as nonces?
7. Why must retries of the same signed request be blocked by anti-replay?
8. How can the same business idempotency key be used with a fresh nonce?
9. Why will temporarily flipping status to `ACTIVE` not solve canonical mismatches?
10. Why does sending the secret via email/ticket expand the blast radius?
11. What test proves K4 is properly activated without exposing the secret?
12. When HMAC is valid yet `tenant-b` is requested, why should `403` still be returned?

**Resolution path:** complete owner verification, secure delivery, proof of possession, and policy-compliant activation; client must switch to the real production K4 secret, raw URI/body contract, UTC timestamps, and unique nonces. Keep body digest and replay protection intact, and never print keys to logs. Verify with independent signed vectors, gateway E2E tests, and tenant authorization checks.

## 27. Pre-Production Secret Provisioning Checklist

- [ ] Issuance request specifies client identity, tenant owner, environment, scope, suite, and clear contacts.
- [ ] Approval comes from authorized actor/role; production or high-risk credentials follow separation-of-duties policy.
- [ ] Secret is generated by a trusted CSPRNG/KMS/HSM with sufficient entropy, never derived from time/UUID/passwords.
- [ ] Secrets are independent per client/credential/environment/suite as required; zero reuse.
- [ ] Key ID is unique and never reused on rotation; contains no secret.
- [ ] Credential metadata binds owner principal/tenant, status, `notBefore`/`notAfter`, `secretRef`, suite, and revision.
- [ ] Raw secrets reside solely in secret manager/KMS/HSM with encryption, least-privilege IAM, auditing, and availability planning.
- [ ] No secrets committed to Git, config, images, tickets, logs, APM, or public client code.
- [ ] One-time retrieval authenticates the exact recipient, enforces TTL, sets `no-store`, and consumes atomically.
- [ ] Retrieval tokens never appear in URL queries, referrers, or access logs.
- [ ] Secret delivered to client over a trusted channel; client stores it in its own vault/secret manager.
- [ ] Credential defaults to `PENDING` and cannot authenticate business requests before activation.
- [ ] Proof-of-possession/challenge includes audience, expiry, single-use nonce, and credential binding.
- [ ] Issuance workflow supports retry idempotency, compensation/reconciler, and orphan cleanup.
- [ ] Provisioning failures in RNG/vault/registry/audit fail closed; never use a default secret.
- [ ] Canonical HMAC request contract explicitly defines method, URI/query, signed headers/body digest, and encoding.
- [ ] HTTP verifier looks up exact key ID/secret/state; never tries all secrets or accepts revoked keys.
- [ ] UTC timestamp/nonce are signed; replay claim runs atomically after valid MAC on a shared store across instances.
- [ ] Gateway/proxy preserves signed bytes/target; backend never trusts self-declared forwarded identity headers.
- [ ] Authenticated principal comes from the registry, while tenant/action/resource authorization runs independently.
- [ ] Client retries generate fresh nonces and maintain a separate business idempotency key.
- [ ] Rotation creates a new key ID+secret, enforces bounded overlap, cuts over, and revokes the old key.
- [ ] Emergency revocation has a runbook, cache invalidation, and conformance checks across all nodes/regions.
- [ ] Audit events capture actor/time/credential/suite/outcome while **containing zero secrets**.
- [ ] Metrics have bounded cardinality, alerting on overdue `GRACE` keys, vault failures, and revoked-key acceptance.
- [ ] JUnit/integration/E2E tests cover issuance, delivery, activation, MAC/tampering, nonce/replay, key rotation, and tenant authz.
- [ ] All testing and drills use sandbox/test credentials, never feeding production secrets into debug tools.
- [ ] Credential custodians know expiration dates, revocation procedures, emergency contacts, and retention/revocation policies.

**HMAC secret provisioning is a stateful operational process with identity and accountability controls**, not merely generating a Base64 string. Provisioning is complete only when the secret is securely generated, stored and delivered to the right party over a trusted channel, activated per policy, and verified with complete HMAC requests. Thereafter, every request must remain bound to canonical method/URI/header/body, timestamp/nonce anti-replay, key rotation/revocation, and independent authorization.

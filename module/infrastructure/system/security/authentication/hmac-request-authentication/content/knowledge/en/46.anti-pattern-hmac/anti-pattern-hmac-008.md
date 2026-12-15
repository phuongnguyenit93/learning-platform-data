# Hard-Coding Secrets: A Dangerous Anti-Pattern in HMAC HTTP Request Authentication

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client and server use a **shared secret** to create and verify the HMAC of a **canonical request**. The signing contract can protect the HTTP method, URI/query, selected headers, and body or body digest. The server also checks timestamp/nonce for replay protection, key ID and secret lifecycle for rotation, handles gateway/proxy transformations, and only then uses the verified identity for **authorization**.

A common mistake is **hard-coding the secret**: placing the shared secret directly in Java source code, config files committed to Git, Dockerfiles, build scripts, or client apps shipped to users. The system can pass every HMAC unit test yet lose all protection once someone reads the secret. With a shared secret, anyone holding the secret can generate a **fresh signature** for any request of their choosing; they do not need to find SHA-256 collisions or modify an existing signature.

The **Hard-Coding Secrets** lesson in the **HMAC Anti-patterns** chapter examines causes, risks, detection, and remediation in Java/Spring systems. Learners must distinguish **keeping secrets out of source code** from **truly managing the secret lifecycle securely**.

After this lesson, you will be able to:

- Identify hard-coded secrets in Java, Spring configs, test fixtures, build/CI, container images, logs, and distributed SDKs.
- Explain the attack path when an attacker reads JARs, Git history, or mobile/web clients and extracts the HMAC secret.
- Choose how to provision/load secrets from a protected managed source bound to the right key ID, client/tenant, and key state.
- Write a verifier using JCA `Mac`, a registry, and a secret provider **without putting production secrets in source**.
- Execute **revoke/rotate** when a secret leaks; never mistake deleting a line of code for resolving an incident.
- Design unit/integration/CI security tests, observability, and runbooks to prevent hard-coded secrets from returning.

## 2. What Is a Hard-Coded Secret, and How Does It Differ from a Hard-Coded Key ID?

A secret is **hard-coded** when a value capable of real authentication is statically embedded in an artifact or configuration not managed as a secret. This is not limited to `static final String`.

| Value | Example | Should it be in source? | Why |
| --- | --- | --- | --- |
| **Production** HMAC shared secret | 32 random bytes used to sign live requests | **No** | Anyone knowing the secret can sign new requests |
| **Real sandbox** HMAC shared secret with access to sensitive data | Test-env credential connected to real services | **No** | Sandbox permissions can still be abused |
| Key ID | `partner-orders-2026b` | Can live in config/metadata per policy, **not proof of identity** | Key ID is a lookup key, not a secret |
| Algorithm allowlist | `HmacSHA256` | Yes | Algorithm selection, not key material |
| Canonical contract version | `HMAC-REQ-V2` | Yes | Defines how signed bytes are constructed |
| Secret reference | `vault://integrations/partner-a/key-v2` | Possible, if merely an identifier exposing no access token | Never put vault access credentials inside the URL |
| Explicitly dummy test-only secret | Algorithm vector or `new byte[32]` in pure tests | Yes, **test-only** scope, reviewed | Must never be granted access in real systems |
| Public API key not used for HMAC authentication | App name, public client ID | Depends on contract | Never grant permissions solely from a public value |

Core point: **a key ID is not a shared secret**. Clients may send the key ID publicly in `X-Key-Id`, while the server still uses a trusted registry to find the right secret, verify the MAC, check freshness, and only then build the principal.

A value that is "Base64-encoded," hashed, or concatenated in code **is still a hard-coded secret** if the application can reconstruct it to compute HMAC. Obfuscation does not turn a static credential into a secret.

## 3. Common Manifestations in Java/Spring

### 3.1. `static final` Constants in Code

**Insecure:**

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class BadHmacSigner {
    // Dummy placeholder string illustrating the anti-pattern, not a real secret.
    private static final String SHARED_SECRET =
            "DO_NOT_USE_STATIC_DEMO_SECRET_IN_REAL_SYSTEMS";

    public static byte[] sign(byte[] canonicalRequest) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
                SHARED_SECRET.getBytes(StandardCharsets.UTF_8),
                "HmacSHA256"));
        return mac.doFinal(canonicalRequest);
    }
}
```

The issue is not how `Mac.getInstance` is called, but that `SHARED_SECRET` is embedded inside the class file/JAR. `private`, `final`, or Java modules do not stop anyone holding the artifact from reading the constant via disassembler, decompiler, or `strings`.

### 3.2. Spring Configuration with Default Secrets

**Insecure:**

```java
// Never place a real credential as the defaultValue of @Value.
@Value("${integration.hmac.secret:my-production-secret}")
private String sharedSecret;
```

Above, `my-production-secret` is just a placeholder simulating a misconfiguration. If a real secret is put into the default value, any environment missing configuration can boot using that same fixed credential.

A similar mistake:

```yaml
# application-prod.yml committed to repository: DO NOT DO THIS.
integration:
  hmac:
    keyId: partner-orders-v2
    secret: "DO_NOT_USE_EXAMPLE_AS_CREDENTIAL"
```

Naming the file `application-prod.yml`, using a private repo, or hiding it in a UI does not make it safe secret storage.

### 3.3. Hard-Coded in Tests and Docs, Then Reused in Production

Test-only vectors are valid when the secret is completely fake and rejected by real registries. Risk arises when:

- Production code imports a test fixture containing `TEST_SECRET` as a fallback default.
- A test secret is granted permissions in a sandbox connected to real data.
- Examples in a README are copied verbatim into a new service.
- Test pipelines share one secret across all environments.
- Snapshot logs or docs contain real secrets even if source code does not.

**Distinction:** a golden HMAC vector with a dummy key is not an anti-pattern. The anti-pattern is letting a key with real permissions live inside docs, fixtures, or broadly readable artifacts.

## 4. Secrets Leak Through Many Artifacts, Not Just `.java` Files

```mermaid
flowchart TD
    S["Secret written in source/config"] --> G["Git commits + history"]
    S --> B["Build pipeline / unit test logs"]
    S --> J["JAR / class files / fat JAR"]
    S --> I["Container image layers"]
    S --> D["Docs, tickets, screenshots"]
    G --> A["Anyone reading repo, clones, backups"]
    J --> A
    I --> A
    B --> A
    D --> A
    A --> F["Obtains shared secret"]
    F --> H["Generates fresh MACs for arbitrary requests"]
    H --> V["Verifier accepts while key is valid\nand freshness/authz permit"]
```

Places to audit:

| Potential leak location | Anti-pattern | Required control |
| --- | --- | --- |
| Git repository/history | Commit secret then delete in a later commit | Secret scanning + rotate/revoke + history/clone management |
| JAR/WAR/class files | `static final` or resource properties holding keys | Inject secrets outside artifacts; scan artifacts before release |
| Dockerfile | `ARG HMAC_SECRET=...` or `ENV HMAC_SECRET=...` | Never put secrets in Dockerfiles/build arguments/image layers |
| CI/CD | Printing secrets via `echo`, verbose CLI, exception logs | Secret masking, least privilege, never print env/command lines |
| Helm/Terraform | Real secrets in values, plans, state, user data | Dedicated secret store; protect state/plans and RBAC |
| Kubernetes manifests | Committing Base64 `Secret.data` or literal secrets | Base64 is not encryption; control source and RBAC |
| Logs/APM/traces | Logging `X-Signature`, key material, full canonical requests | Redaction + controlled audit schemas |
| Client SDK/mobile/web | Embedding shared secret inside publicly shipped artifacts | Never design fixed shared secrets inside public clients |
| Backups/caches | Old secrets lingering in images, snapshots, caches | Retention, encryption, access reviews, and revocation |

**Docker build arguments are not a secret store.** Values passed via `ARG`/`ENV` can appear in metadata, logs, build history, or image layers depending on build mechanics. When secrets are needed at build time, use proper **build-time secret mounts** and verify they never enter the final artifact. However, HMAC request-signing systems generally need secrets **at runtime**, so real credentials should never be embedded at build time.

## 5. Why Leaking an HMAC Secret Is Far Worse Than Leaking a Key ID

HMAC relies on the assumption that only authorized parties know the secret to compute valid MACs. If an attacker reads `partner-a`'s secret:

1. They can craft new canonical requests with method, URI/query, and body of their choice.
2. They can generate fresh timestamps/nonces and compute valid HMACs.
3. While the key is unrevoked and requests match the contract, the verifier may authenticate requests as **client A**.
4. Authorization then restricts the attacker only to **permissions client A already holds**; if A has `PAYMENT_CREATE`, impact can be severe.
5. Rotation/revocation and historical key-usage investigation become mandatory.

To **replay an already-signed request**, an attacker does not necessarily need the secret: they need the message, signature, and ability to submit within the freshness window; timestamps and atomic nonce stores defend against replay. Yet when **the secret leaks**, an attacker can sign new requests with fresh nonces. Thus, anti-replay **never replaces** secret management.

HMAC also **does not grant permissions itself**. If an authenticated client lacks `ORDER_CREATE` or lacks access to another tenant, `403`/`404` per policy must still happen. Hard-coded secrets do not erase the authorization layer, but let attackers impersonate an already-authorized client.

## 6. Anti-Pattern: "Renaming, Encoding, or Splitting the Secret into Pieces"

The following techniques **do not fix** hard-coded secrets:

```java
// WRONG SECRET MANAGEMENT MODEL, despite different representation:
String keyA = "first-" + "half-" + "second-half";
byte[] keyB = java.util.Base64.getDecoder()
        .decode("RE9fTk9UX1VTRV9BU19TRUFMS0VZ"); // demo string
String keyC = System.getProperty(
        "hmac.secret", "shared-default-for-all-clients");
```

In all three cases, anyone reading the code/artifact can recover or infer the credential; a shared default also turns a misconfigured production deployment missing its secret into one running silently on a weak, unknown key.

**"Hash the secret and store the hash" cannot simply be applied to HMAC verification**: the server needs usable material to recompute the HMAC or a cryptographic provider holding the key. You cannot drop in password hashing without redesigning the protocol.

**Encryption at rest** is a supplementary control, insufficient if the same artifact holds both ciphertext and decryption key. Secrets may be stored encrypted and decrypted at runtime via a KMS/secret manager with separate permissions; that requires independent management of the decryption key, access policies, and auditing.

## 7. The Right Approach: Inject Credentials by Environment and Identity

```mermaid
flowchart LR
    C["Trusted client / partner SDK"] -->|"Signed HTTP request"| G["Gateway / API"]
    G --> H["Spring HMAC verifier"]
    H --> R["Trusted key registry\nkeyId → client, tenant, status, secretRef"]
    H --> P["Secret manager / HSM adapter\nload key per permissions"]
    H --> N["Atomic nonce store"]
    H --> A["Authorization + business handler"]
    O["Credential administrator\napproval + audit"] --> R
    O --> P
```

**Separation of responsibilities:**

1. **Key registry** stores key ID, verified client/tenant mapping, algorithm suite, validity, status, and **secret reference**, never treating client-supplied metadata as truth.
2. **Secret manager/KMS/HSM adapter** fetches or uses secrets under a least-privilege workload identity. Never store hard-coded vault access credentials in application config.
3. **HMAC verifier** looks up **exactly one key ID**, validates status, builds canonical request from the real request, computes MAC, and compares safely.
4. **Freshness guard** verifies the signed timestamp and **atomically** claims the nonce under the verified client scope.
5. **Authorization** derives principal/authorities from server policy, never trusting self-asserted `X-Client-Id`/`X-Tenant-Id`.
6. **Audit/metrics** record outcomes, failure reasons, and controlled request correlation—never logging secrets or raw signatures.

A secret may reside transiently in process memory to compute HMAC; this is **not** equivalent to embedding the secret in source, yet still demands access controls, lifecycles, and bounded retention. When providers support non-exportable keys, the app can use a `SecretKey`/crypto provider without ever receiving raw bytes; actual support depends on the service and JCA provider.

## 8. Choosing Secret Management: Environment, File Mount, or Secret Manager?

| Delivery method | Benefits | Limitations/risks to manage | Best suited when |
| --- | --- | --- | --- |
| Runtime environment variables | Easy integration, no literal committed in code | Exposed via process env, diagnostics, crash reports, or host access; hard to rotate | Tightly controlled envs, constrained transitional setup |
| Runtime-mounted secret files | Filesystem permissions, independent of image | File permissions, refresh timing, avoid logs/copies, some pods need restart | Orchestrators supporting secret injection |
| Secret manager via workload identity | RBAC, audit, versioned rotation, centralized management | Dependency availability, network, caching, permissions, and cost | Production services with many clients/keys |
| KMS/HSM or non-exportable crypto provider | Restricts key material from leaving protective boundary | Provider integration, throughput, latency, supported algorithms, provisioning | High key-protection requirements |
| Secret committed in `application.yml` | Simplest initially | **Credential leaked via repo/artifacts** | **Never use in production** |
| Hard-coded in `static final String` | Zero external dependencies | **No lifecycle/rotation and easily extracted** | **Never use for real credentials** |

**Environment variables are not a security silver bullet.** They are generally safer than hard-coding because they decouple credentials from artifacts, yet can still leak if the host process is compromised or logs/diagnostics dump the environment. Never print `System.getenv()`, avoid putting secrets into JVM system properties/CLI flags indiscriminately, and restrict who can inspect containers/pods/env.

In orchestrators, a resource named "Secret" does not automatically guarantee encryption or proper access control; configure encryption at rest where needed, RBAC, auditing, service account scopes, namespace isolation, and actual refresh mechanics.

## 9. Generating Shared Secrets with Sufficient Entropy

For `HmacSHA256`, a shared secret of **32 CSPRNG-generated random bytes** is a standard choice. Each client/key version's secret must be independent material; never derive keys from tenant names, dates, predictable UUIDs, or concatenations like `clientId + "secret"`.

Illustrative Java example:

```java
import java.security.SecureRandom;
import java.util.Arrays;

byte[] candidate = new byte[32];
new SecureRandom().nextBytes(candidate);

try {
    // Secret provisioning system abstraction, not a JDK API.
    provisioningWorkflow.storeNewSecretVersion(
            "partner-orders-2026b", candidate);
} finally {
    // Wipe temporary copy; does not guarantee wiping all copies in JVM/provider.
    Arrays.fill(candidate, (byte) 0);
}
```

In practice, prefer generating secrets directly inside the **secret management system** if supported, with full authorization and auditing. `provisioningWorkflow` above is a hypothetical interface. Never run code that generates a fresh secret on every service startup: client and server must share **one stable key version** during its validity window; having each pod generate its own random key causes chaotic `MAC_MISMATCH` errors.

A secret should be distributed to **only the trusted parties that genuinely need to sign/verify**, via an authenticated, protected channel. Never send secrets via public links, uncontrolled emails/tickets, or URL query parameters.

## 10. Java/Spring: Verifier Without Hard-Coded Secrets

The example below is an architectural skeleton for Java 17 + Spring Security. Interfaces `KeyRegistry`, `ManagedKeyProvider`, `CanonicalEncoder`, and `NonceGuard` are application-implemented components; **this is not a full production-ready drop-in application**.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import org.springframework.security.authentication.BadCredentialsException;

public final class ManagedHmacAuthentication {
    public enum KeyState { PREPARED, ACTIVE, RETIRING, REVOKED }

    public record KeyRecord(
            String keyId,
            String verifiedClientId,
            String tenantId,
            String secretRef,
            String algorithm,
            KeyState state,
            Instant notBefore,
            Instant acceptedUntil) {

        public boolean canVerifyAt(Instant now) {
            boolean allowedState =
                    state == KeyState.ACTIVE || state == KeyState.RETIRING;
            return allowedState
                    && !now.isBefore(notBefore)
                    && now.isBefore(acceptedUntil);
        }
    }

    public record SignedRequest(
            String keyId,
            String signatureBase64,
            Instant timestamp,
            String nonce,
            String method,
            String rawTarget,
            String contentType,
            byte[] body) {
        public SignedRequest {
            body = body.clone();
        }
        @Override
        public byte[] body() { return body.clone(); }
    }

    public record VerifiedClient(String clientId, String tenantId) {}

    public interface KeyRegistry {
        Optional<KeyRecord> findByKeyId(String keyId);
    }

    public interface ManagedKeyProvider {
        // May return key from vault/secret mount or non-exportable provider.
        SecretKey loadMacKey(String secretRef)
                throws GeneralSecurityException;
    }

    public interface CanonicalEncoder {
        // Contract must sign keyId, timestamp, nonce, method,
        // raw URI/query, signed headers, and digest of body bytes.
        byte[] encode(SignedRequest request);
    }

    public interface NonceGuard {
        // Call only after valid MAC. Claim must be atomic and fail closed.
        void validateAndClaim(
                String verifiedClientId,
                Instant signedTimestamp,
                String signedNonce,
                Instant serverNow);
    }

    public static final class HmacDependencyException
            extends RuntimeException {
        public HmacDependencyException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }

    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

    private final KeyRegistry registry;
    private final ManagedKeyProvider keyProvider;
    private final CanonicalEncoder canonical;
    private final NonceGuard nonces;
    private final Clock clock;

    public ManagedHmacAuthentication(
            KeyRegistry registry,
            ManagedKeyProvider keyProvider,
            CanonicalEncoder canonical,
            NonceGuard nonces,
            Clock clock) {
        this.registry = registry;
        this.keyProvider = keyProvider;
        this.canonical = canonical;
        this.nonces = nonces;
        this.clock = clock;
    }

    public VerifiedClient verify(SignedRequest request) {
        // HTTP parser has already checked duplicate/malformed headers,
        // body size, request-target, timestamp, and nonce syntax.
        if (request.keyId() == null
                || !KEY_ID.matcher(request.keyId()).matches()
                || request.signatureBase64() == null
                || request.signatureBase64().length() > 256) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        Instant now = clock.instant();
        KeyRecord key = registry.findByKeyId(request.keyId())
                .orElseThrow(() -> new BadCredentialsException(
                        "Invalid HMAC credentials"));

        if (!key.canVerifyAt(now)
                || !"HmacSHA256".equals(key.algorithm())) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        final byte[] received;
        try {
            received = Base64.getDecoder()
                    .decode(request.signatureBase64());
        } catch (IllegalArgumentException ex) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }
        if (received.length != 32) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        // Encoder must take data parsed from the actual request,
        // never accepting client-asserted canonical input.
        byte[] canonicalBytes = canonical.encode(request);
        byte[] expected;
        try {
            SecretKey secretKey =
                    keyProvider.loadMacKey(key.secretRef());
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secretKey);
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException ex) {
            // Provider/key-access error differs from MAC mismatch.
            throw new HmacDependencyException(
                    "HMAC key/provider unavailable", ex);
        }
        if (!MessageDigest.isEqual(expected, received)) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        // Freshness must run before handlers/side effects;
        // if nonce store infra fails, do not create principal.
        nonces.validateAndClaim(
                key.verifiedClientId(),
                request.timestamp(),
                request.nonce(),
                now);

        return new VerifiedClient(
                key.verifiedClientId(), key.tenantId());
    }
}
```

### 10.1. What Distinguishes This Example from Hard-Coding?

**Zero production secrets in source**. `key.secretRef()` references a registered secret version, while `ManagedKeyProvider` loads or uses the `SecretKey` at runtime per workload identity/policy. The registry stores trusted key-ID-to-client/tenant mappings and lifecycle state, **never** blindly reading and trusting client ID from headers.

**No fallback**: if a request claims key ID B yet signs with key A, the verifier must return `401`; never try A to "make it work." If a key is `REVOKED`, a mathematically valid MAC under the old secret is still rejected.

**No shared mutable `Mac` singleton**: every verification creates a local `Mac` instance. `Mac` is stateful and unsafe to share arbitrarily; long-lived keyed `Mac` caches also risk retaining stale secrets past rotation.

**Never omit freshness**: timestamp/nonce fields must be signed and atomically claimed. `NonceGuard` must use an atomic store with a TTL covering the permitted window and handle dependency errors **fail-closed**.

**Never conflate `BadCredentialsException` with infrastructure outages**: bad MACs or nonexistent/revoked keys normally return `401`; vault/KMS/nonce-store unavailability must return an appropriate server error, typically `503`, never silently letting requests pass or falling back to a hard-coded secret.

### 10.2. Production Constraints Still Required

This example does not yet implement HTTP parsing, duplicate header detection, nonce storage, request body replay, proxy-aware URI trust, secret cache invalidation, audit redaction, or risk-based rate limiting. Production must enforce these and test with **real evidence**; a simple verifier helper does not replace security-chain design.

`ManagedKeyProvider.loadMacKey` must distinguish "key unusable" decided by the registry from "provider unresponsive"; key-access failures must never turn into "use a temporary test key." If the provider returns `null` or abnormal data, treat it as an infrastructure failure/fail-closed—never call `Mac.init` with a default key.

Key caches can cut latency yet require explicit versioning, TTL, invalidation, and consistency so revoked keys are never accepted. When compromise is suspected, stale caches can be far worse than an availability blip.

## 11. Spring Boot: Runtime Secret Injection, Zero Default Secrets

In Spring Boot, configure **references** or connection info to the secret provider, letting workload identity grant runtime read access.

```yaml
# application.yml: non-sensitive metadata; CONTAINS NO shared secrets.
integration:
  hmac:
    algorithm: HmacSHA256
    required: true
    keyRegistryRef: integrations/hmac/key-registry
    maxClockSkewSeconds: 300
    rejectUnknownKeys: true
    failClosedOnDependencyError: true
```

This is an illustrative custom application config, **not a built-in Spring Security auto-configuration**. Enforce startup validation: a missing registry, secret provider, or policy must never silently switch to a default secret, anonymous authentication, or "test" mode. A process should fail to start, or protected endpoints should fail explicitly, rather than accepting unauthenticated requests.

Pattern **never to use**:

```java
// No fallback secrets; this pattern is dangerous when used with real keys.
@Value("${hmac.secret:default-key-shared-with-all-partners}")
String secret;

// Never dump all environment variables for debugging:
// log.info("Environment: {}", System.getenv());
```

For runtime injection:

- Use distinct service identities per environment/namespace and grant least-privilege `read` access strictly to required secret references.
- Ensure secrets never surface in `/actuator/env`, `/actuator/configprops`, error pages, diagnostic dumps, logs, tracing spans, or broadly accessible crash snapshots.
- When mounted secrets change, verify **how the application refreshes**; never assume Spring singletons or client libraries automatically reload files.
- With HSM/KMS providers, benchmark latency/availability and define controlled caching/retries; provider errors must surface accurately.
- Avoid letting `@RefreshScope` or restarts cause unapproved policy changes; registry state and key versions remain the source of truth.

**Avoiding hard-coded secrets is still insufficient if all services share one secret.** Every client/key version should have its own secret so one client's leak does not automatically compromise all partners.

## 12. Java Web Clients and SDKs: Never Package Shared Secrets in Public Apps

A **trusted** HMAC client may be a backend service-to-service caller or an agent running on partner-controlled infrastructure. Even there, secrets still require secure provisioning, storage, and rotation—never source literals.

Conversely, **publicly distributed mobile/desktop apps or browser JavaScript** cannot keep an embedded shared secret confidential: users can inspect files, decompile binaries, debug memory, or observe requests. Obfuscation slows casual inspection yet **creates no security boundary** for a shared secret distributed to every device.

| Client type | Approach |
| --- | --- |
| Partner-managed backend-to-backend | HMAC with per-client key, secret manager, and credential provisioning |
| Public web frontend | Never embed server HMAC secrets; use a trusted backend as the signer or protocols built for public clients |
| Public mobile app | Never use a shared HMAC secret embedded in the app as proof of trust; consider user-bound tokens, OAuth 2.0/PKCE, or another suitable model |
| Agent deployed in partner environment | Provision isolated credentials, narrow permissions, rotation/revocation, and host-compromise assessment |
| Internal server calling a single service | May use workload identity/mTLS or externally managed HMAC keys per threat model |

**If a secret has been shipped to millions of mobile app installs**, "hiding the string in Base64" solves nothing. Revisit the authentication protocol and trust boundary. Never embed one global secret across all installations and rely on public key IDs to identify users.

## 13. Secret Rotation: Replace the Actual Credential, Not Just Variable Names

A key version should follow a lifecycle:

```mermaid
flowchart LR
    A["PREPARED\nissue new secret"] --> B["ACTIVE\npermitted to sign/verify"]
    B --> C["RETIRING\nbounded overlap"]
    C --> D["REVOKED\nno longer verifies"]
    A -. "Cancel" .-> D
    B -. "Compromise" .-> D
```

Example:

```text
partner-orders:
  partner-orders-2026a → secret_A → RETIRING until cutoff T
  partner-orders-2026b → secret_B → ACTIVE

secret_A != secret_B
keyId_A  != keyId_B
verifiedClientId_A == verifiedClientId_B
```

During overlap:

1. Server accepts A only when policy permits and before cutoff; B is already active for the client.
2. Each request states **one key ID**, and the verifier tries only that secret/version.
3. Client switches primary signer to B, generating fresh timestamps/nonces/MACs.
4. Never wipe nonce history before the freshness window ends, and never mis-scope nonces across key versions.
5. At cutoff, A becomes `REVOKED`; requests with a **valid** MAC under A must still return `401`.
6. Verify every gateway/backend/region applies the policy; stale caches must not keep A valid.

**Planned rotation** can have an overlap period to minimize disruption. **Emergency rotation** due to suspected secret exposure may require immediate revocation, denying attackers continued signing during a grace period. Decisions must follow the threat model, approvals, and incident response requirements.

Never reuse the same secret under a new key ID and claim rotation happened. Never reuse an old key ID with a new secret in a way that leaves audits and caches unable to distinguish versions.

## 14. When a Secret Was Committed or Leaked: Respond as a Credential Incident

A Git commit containing a production secret is an **incident requiring assessment and response**, even if the commit is deleted minutes later. The secret may have been cloned, cached, mirrored, or stored in CI artifacts, image layers, logs, or backups.

### 14.1. Response Sequence

| Step | Action | Required outcome |
| --- | --- | --- |
| 1. Triage | Identify which secret, client/tenant, permissions, and repositories/artifacts hold it | Credential scope and blast radius |
| 2. Containment | Restrict access to artifacts, block sensitive endpoints as needed | Reduce further abuse window |
| 3. Revoke/rotate | **Invalidate the exposed key** per policy and issue a **genuinely different new** secret | Old key can no longer sign validly |
| 4. Propagate | Refresh registries/caches/gateways across all regions | No verifier still accepts the revoked key |
| 5. Remediate sources | Remove literals from source/configs/CI/images and handle history per process | Prevent continued exposure in artifacts |
| 6. Investigate | Audit auth logs, anomalous valid requests, high-privilege clients, downstream side effects | Assess whether abuse occurred |
| 7. Verify | Test with a **valid** MAC using old key → must `401`; new key works properly | Evidence of remediation, not just verbal confirmation |
| 8. Prevent | Add scanning, policy reviews, owners, and runbooks | Reduce recurrence risk |

**Critical point:** deleting the secret from the latest commit, force-pushing Git history, or deleting an image **does not make an exposed key secret again**. Any key accessible to unauthorized readers must be treated as potentially copied. You must **revoke/rotate** before declaring closure, aligned with risk severity and recovery plans.

### 14.2. Incident Timeline and Privacy

During investigation, record when the secret appeared, access scope, when revocation took effect, affected clients/routes/regions, E2E verification, and business impact. Never paste real secrets into incident tickets so "everyone can check." Use **secret references/key versions** and metadata trails while handling credentials through dedicated audited tools.

Key exposure **does not automatically prove** forged requests happened. Conversely, seeing no anomalous requests in logs **does not prove** the key is safe. Assess windows, data retention, audit coverage, client permissions, and downstream side effects.

### 14.3. Keep Replay Protection Intact After Rotation

The old key may have signed requests still within the timestamp window; the new key may be used to retry the same business intent. Nonce scoping by **verified client** should not "reset" merely because the key ID changed if the contract mandates cross-version uniqueness. Keep atomic nonce stores and idempotency ledgers serving their distinct roles.

If the nonce store fails, never disable replay defense to troubleshoot a secret leak. That can expand replay opportunities for messages already observed by attackers.

## 15. CI/CD: Catching Secrets Before They Enter Artifacts

A defense-in-depth pipeline can include:

1. **Pre-commit scans** for credential patterns and high-entropy content in code/configs, with reviewed allowlists for dummy golden test vectors.
2. **Server-side repository scans** on every commit/pull request, plus full Git history upon onboarding repositories.
3. **Build artifact scans** across JAR/WARs, resources, container images/layers, and configuration bundles.
4. **IaC/config scans** for Helm/Kubernetes/Terraform to catch literal secrets and exposed state artifacts.
5. **CI log redaction tests** checking that verbose builds, crash dumps, and failure traces never print credentials.
6. **Policy gates** mandating secret references/provisioning via approved channels and reviewer sign-off that no real credentials exist.
7. **Incident procedures** when scanners flag potentially real secrets: never copy literals into issues; route directly to triage/rotation.

Regex and entropy scanners have false positives and false negatives. An odd Base64 string might just be a test vector; a static secret shaped like "normal words" can slip past scanners. Scanning must therefore pair with code review, artifact inspection, and access controls.

### 15.1. Example Scan Policy for Java/Spring

Heuristic rules might flag:

```text
private static final String ...SECRET... = "..."
@Value("${hmac.secret:...}")
integration.hmac.secret: ...
ENV HMAC_SECRET=...
ARG HMAC_SECRET=...
System.out.println(System.getenv(...))
log.info("secret={}", ...)
```

These rules are **insufficient** alone to judge whether every match is a real secret; scanners need context awareness, reviewed allowlists, and alert handling that never copies keys onto dashboards. Never rely solely on variable names: a literal key might be named `payloadSalt` or `clientConfig`.

**Never run a CI job that fetches real secrets and prints hex/Base64 just to test detection.** Use clearly marked dummy data and verify policies against unprivileged fixtures.

## 16. Java/JUnit Testing for Secret Lifecycle and Verifier

To avoid "false green" tests, use **dedicated test secrets**, a fixed `Clock`, and a test registry containing valid key versions. Never use production keys or disable security filters because tests are inconvenient to set up.

### 16.1. Simple State Test Independent of Vault

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class KeyLifecyclePolicyTest {
    private static final Instant START =
            Instant.parse("2026-11-01T00:00:00Z");
    private static final Instant CUTOFF =
            Instant.parse("2026-12-01T00:00:00Z");

    private ManagedHmacAuthentication.KeyRecord key(
            ManagedHmacAuthentication.KeyState state) {
        return new ManagedHmacAuthentication.KeyRecord(
                "partner-orders-2026a",
                "partner-orders",
                "tenant-a",
                "vault://test/partner-orders-2026a",
                "HmacSHA256",
                state, START, CUTOFF);
    }

    @Test
    void activeOrRetiringMustStillRespectCutoff() {
        assertTrue(key(ManagedHmacAuthentication.KeyState.ACTIVE)
                .canVerifyAt(CUTOFF.minusSeconds(1)));
        assertFalse(key(ManagedHmacAuthentication.KeyState.ACTIVE)
                .canVerifyAt(CUTOFF));
        assertTrue(key(ManagedHmacAuthentication.KeyState.RETIRING)
                .canVerifyAt(CUTOFF.minusSeconds(1)));
    }

    @Test
    void revokedMustNeverVerifyEvenBeforeCutoff() {
        assertFalse(key(ManagedHmacAuthentication.KeyState.REVOKED)
                .canVerifyAt(CUTOFF.minusSeconds(10)));
        assertFalse(key(ManagedHmacAuthentication.KeyState.PREPARED)
                .canVerifyAt(CUTOFF.minusSeconds(10)));
    }
}
```

This test validates **time/state policy**; it does not yet prove the secret provider is non-hard-coded and MAC verification passes properly. `vault://test/...` is purely a dummy reference, not a connection to an actual vault.

### 16.2. Testing That Revoked Keys Never Reach the Provider

With Mockito:

```java
@Test
void revokedKeyRejectedBeforeSecretProviderCall() {
    Instant now = Instant.parse("2026-11-28T00:00:00Z");
    ManagedHmacAuthentication.KeyRecord revoked =
            new ManagedHmacAuthentication.KeyRecord(
                    "partner-orders-2026a",
                    "partner-orders", "tenant-a",
                    "vault://test/key-a",
                    "HmacSHA256",
                    ManagedHmacAuthentication.KeyState.REVOKED,
                    now.minusSeconds(3600),
                    now.plusSeconds(3600));

    ManagedHmacAuthentication.KeyRegistry registry =
            keyId -> java.util.Optional.of(revoked);
    ManagedHmacAuthentication.ManagedKeyProvider provider =
            org.mockito.Mockito.mock(
                    ManagedHmacAuthentication.ManagedKeyProvider.class);
    ManagedHmacAuthentication.CanonicalEncoder encoder =
            request -> new byte[0];
    ManagedHmacAuthentication.NonceGuard nonceGuard =
            (client, ts, nonce, serverNow) -> {};

    var verifier = new ManagedHmacAuthentication(
            registry, provider, encoder, nonceGuard,
            java.time.Clock.fixed(now, java.time.ZoneOffset.UTC));
    var request = new ManagedHmacAuthentication.SignedRequest(
            "partner-orders-2026a",
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            now, "nonce-test-0001", "POST",
            "/integrations/orders", "application/json",
            "{}".getBytes(java.nio.charset.StandardCharsets.UTF_8));

    org.junit.jupiter.api.Assertions.assertThrows(
            org.springframework.security.authentication.BadCredentialsException.class,
            () -> verifier.verify(request));
    org.mockito.Mockito.verifyNoInteractions(provider);
}
```

The test uses a **dummy** literal signature because the `REVOKED` branch must reject **before loading the secret and comparing MACs**. To prove cutoff genuinely rejects a valid MAC, generate a valid signature with a test secret, set key state to `REVOKED`, and assert `401` with zero side effects in an integration test.

### 16.3. Provider-Unavailable Tests Must Fail Closed

With a mock `ManagedKeyProvider` throwing `GeneralSecurityException`, an ACTIVE key, and a syntactically valid signature, verify the verifier never returns `VerifiedClient`; the infrastructure exception maps to `503` per HTTP contract. Never use `catch (Exception) { return true; }`, never try `DEFAULT_SECRET`, and never populate `SecurityContext` as authenticated.

**Limitations of these examples:** mocked verifier unit tests do not verify real header parsing, canonical bytes, HTTP status mapping, nonce atomicity, or gateway behavior. Those require integration and E2E tests.

## 17. Spring MVC/WebFlux and End-to-End Testing

### 17.1. Spring MVC

With `OncePerRequestFilter`/`AuthenticationProvider`, the pipeline must:

1. Parse strictly one `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and signed headers per contract; reject duplicates.
2. Look up the registry and accept only active key states.
3. Load/use the secret from the provider via workload identity, never reading a production constant.
4. Build canonical bytes from the real request, compute HMAC-SHA-256, and compare the full MAC using `MessageDigest.isEqual`.
5. Validate timestamp/nonce and claim atomically before invoking the controller.
6. Build `Authentication` from verified client/tenant and server-policy authorities.

Test with `@SpringBootTest` + `@AutoConfigureMockMvc(addFilters = true)`, never using `@WithMockUser` on HMAC endpoints. Assert a **positive control** with an ACTIVE test key and valid MAC/nonce, then negative tests for wrong key ID, revoked key, missing secret provider, replay, body tampering, and cross-tenant access.

### 17.2. Spring WebFlux

With `AuthenticationWebFilter`/`ReactiveAuthenticationManager`, secret providers and nonce stores should expose non-blocking APIs or offload blocking calls safely. Never call `block()` or manually `subscribe()` inside `WebFilter`; only allow downstream execution after MAC verification + nonce claim complete.

Test with `WebTestClient` and the real `SecurityWebFilterChain`, including concurrent requests, vault/nonce-store errors, `DataBuffer` body release/replay, and authorization policies. The system must never skip HMAC when the provider times out in a reactive pipeline.

### 17.3. Gateways/Proxies Require Dedicated Verification

If a gateway rewrites `/public-api/orders` to `/integrations/orders`, client and verifier must agree whether the canonical request protects the **external or internal request-target** per trust boundary. Never drop URI from MAC to "fix" a mismatch. Never trust external `X-Verified-Client` headers, and never leave a direct backend path using a legacy hard-coded secret.

When the gateway verifies HMAC, identity assertions to the backend must be protected via mTLS/signed internal assertions or equivalent. If the backend verifies, signed headers/body bytes must be preserved per contract across HTTP/1.1, HTTP/2, and HTTP/3 where supported.

## 18. Error Semantics and System Observability

| Case | Typical HTTP | Correct behavior |
| --- | --- | --- |
| Unknown key ID, revoked key, wrong MAC | `401 Unauthorized` | No principal created, no fallback secret used |
| Missing/duplicate HMAC credentials | `401` or `400` per parser/contract | Reject, never arbitrarily pick first/last |
| Bad timestamp, nonce replay | `401` | Never drop freshness |
| Vault/KMS/secret provider unavailable | Appropriate server error, typically `503` | Fail closed, never fall back to hard-coded secret |
| Nonce store unavailable | `503` or appropriate infra error | Controller not invoked |
| Valid MAC yet missing authority | `403 Forbidden` | Authentication does not replace authorization |
| Client with valid MAC accessing another tenant | `403` or `404` per policy | Never expose another tenant's resources |
| Rate limit when probing key IDs | `429 Too Many Requests` | Never reveal key state |

For `401`, the HTTP `WWW-Authenticate` challenge must match the published scheme; if the system defines a custom HMAC scheme, specify it instead of returning `Bearer` on endpoints that do not support Bearer tokens.

Recommended metrics:

- `hmac_auth_attempts_total` broken down by outcome and route template.
- `hmac_auth_failures_total` with reason `mac_mismatch`, `key_unusable`, `timestamp_invalid`, `nonce_replay`.
- `hmac_auth_dependency_errors_total` separating key store and nonce store.
- `hmac_auth_verification_seconds` to detect provider latency after moving off hard-coded keys.
- Audit `hmac.auth.success` attached to a controlled **verified client reference**, key version, and policy version.

Never put raw secrets, signatures, nonces, request IDs, raw URIs/queries, or high-cardinality client IDs into Prometheus labels. "Key not found" logs must never reveal a list of existing keys to callers. A failed attempt does not verify client identity solely because a key ID header was present.

### 18.1. Watching Availability After Moving to a Secret Manager

The secret provider becomes a managed runtime dependency. You need:

- Alerts for key store unavailability, permission denied, quota/timeouts, and stale caches.
- p95/p99 verification latency tracking and bounded caching aligned with revocation semantics.
- Assurance that a failing provider API never causes the verifier to use a default key or skip MAC checks.
- Confirmed propagation of secret rotations across all regions and apps using the right key version.
- Alerts if any pod still authenticates with a revoked key past cutoff.

Good secret management does not require calling vault over the network on **every request** under heavy load; controlled caching or suitable crypto providers can be used while preserving access bounds, expirations, refreshes, and revocation.

## 19. Anti-Pattern Test Matrix for "Hard-Coding Secrets"

| # | Test | Expected |
| --- | --- | --- |
| 1 | Scan Java source/config/CI/images | No production shared secrets in artifacts |
| 2 | Remove/omit mandatory secret config | Startup fails or endpoint fails closed; no default used |
| 3 | Valid key ID, provider returns right test secret | Positive HMAC control succeeds |
| 4 | Key ID missing from registry | `401`, no other secret loaded |
| 5 | Key A exists yet MAC signed with key B | `401`, no fallback |
| 6 | Key `REVOKED`, mathematically valid MAC | `401`, business logic not called |
| 7 | Secret provider timeout | `503` or appropriate server error, fail closed |
| 8 | Secret provider returns null/invalid key | Fail closed, never falls back to test/default key |
| 9 | New key `ACTIVE`, old key `RETIRING` | Accepts only declared version within window |
| 10 | Old key past cutoff | `401` across all ingresses, even with warm caches |
| 11 | Timestamp outside allowed skew | `401` despite valid MAC |
| 12 | Replay identical signed request/nonce | `401` on subsequent attempt, no duplicate side effects |
| 13 | Nonce store unavailable | Fail closed, never succeeds |
| 14 | Sign v2 then alter method/URI | `401` if protected fields changed |
| 15 | Sign body then flip a body byte | `401`, digest/MAC mismatch |
| 16 | Two `X-Key-Id` or signature headers | Ambiguity rejected |
| 17 | Signed request through gateway rewrite | HMAC matches contract or rejects, no dropped signed fields |
| 18 | Valid MAC yet client lacks `ORDER_CREATE` | `403`, zero side effects |
| 19 | Valid MAC, client accesses another tenant's resource | `403`/`404` per policy |
| 20 | CI logs or failure stack traces | No raw shared secret/expected MAC leaked |
| 21 | Distributed public/mobile client | Contains no shared server secret |
| 22 | Deploy new region after rotation | Does not revert to hard-coded default secret |
| 23 | Redis/key-store failover | Accepts neither revoked keys nor off-policy nonce replays |
| 24 | Hard-coded secret found in Git history | Incident/rotation triggered; not just commit deletion |

**Passing tests mean more than "the scanner found no SECRET string."** Require positive HMAC tests through the real security chain, revoked-key and provider-outage tests, build-artifact plus runtime-config inspections, and proof that no authentication path remains for the leaked key.

## 20. Runbook to Replace Hard-Coded Secrets in Live Systems

A safe migration sequence:

| Phase | Tasks | Completion evidence |
| --- | --- | --- |
| 1. Inventory | Locate hard-coded secrets, artifacts/repos, owners, clients, scopes | Affected key/client/route list |
| 2. Risk triage | Assess whether secret leaked vs. stayed in controlled store, permissions, and data | Rotation vs. emergency revocation decision |
| 3. Prepare provider | Set up secret manager/workload identity, RBAC/audit | App reads proper keys without hard-coding |
| 4. New key version | Generate **new** secret distinct from old one, new key ID | Valid provisioning and registry metadata |
| 5. Deploy verifier | Select right keyRef/key ID, MAC/freshness/authorization | Unit/integration/gateway tests PASS |
| 6. Migrate clients | Switch signers by cohort or urgently per risk | Verified new-key traffic measured |
| 7. Cutoff old key | Revoke old key; invalidate caches, gateways, regions | Valid old MAC returns `401` everywhere |
| 8. Remove exposure | Strip hard-coding from source/config/images/CI, handle Git history/backups | Scanner and artifact reviews PASS |
| 9. Verify recovery | Zero ongoing abuse, business side effects reconciled | Incident/change record with evidence |
| 10. Prevent regression | Policy gates, owners, alerts, secure onboarding | Anti-pattern cannot recur |

### 20.1. Rollback Does Not Mean Re-Enabling a Leaked Secret

In a planned non-compromise migration, old keys can remain active until the approved cutoff. However, if the old secret leaked, rolling back by re-enabling it **undoes containment**. You may roll back provider deployment code only if the policy banning the old key remains enforced; if no safe signing profile exists, sensitive endpoints must fail closed or pause per incident plan.

Never replace one hard-coded secret with **a new hard-coded secret**. That merely schedules the next incident.

## 21. Hands-on Exercise: Finding and Fixing Hard-Coded Secrets in Spring HMAC

Simulate two APIs:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.

Two clients:

- `partner-reporting` in `tenant-a`, granted `ORDER_READ`.
- `partner-fulfillment` in `tenant-b`, granted `ORDER_READ` and `ORDER_CREATE`.

Exercise scope:

1. **Create an isolated test project** with a `BadHmacSigner` class hard-coding a dummy secret, an `application-test.yml` with a dummy literal, and a config scanner to detect them.
2. **Explain the exploit path**: anyone reading the JAR/Git can use the dummy key to forge MACs for new requests in the test environment; never use production secrets.
3. **Replace literals** with a key registry returning `secretRef` and a `ManagedKeyProvider` backed by a test secret manager or bounded stub.
4. **Write an HMAC verifier** selecting exact key ID, lifecycle, allowlisted algorithm; canonical signs method, URI/query, key ID, timestamp, nonce, signed headers, and body hash.
5. **Create golden HMAC vectors** with independent test keys; verify `HmacSHA256` yields the right MAC for canonical bytes.
6. **Test missing config/provider outage**: must not start with a default secret; must not grant principal when provider is unavailable.
7. **Test post-signing key ID swap** and wrong secret: `401`, zero fallback to other versions.
8. **Simulate rotation**: key A `RETIRING`, key B `ACTIVE`; post-cutoff A `REVOKED`; valid-MAC request under A still returns `401`.
9. **Use `MockMvc` or `WebTestClient`** to test the real security chain, valid MAC, nonce replay, `403` on missing authority, and cross-tenant denial.
10. **Run E2E through gateway**: verify path rewrite, header forwarding, body bytes, and ensure no legacy route still uses hard-coded secrets.
11. **Scan build artifacts**: class/JAR, container images, configs, and CI logs contain no secret test literals outside intentional test fixtures.
12. **Draft a simulated secret-leak runbook**: inventory, containment, revoke/rotate, propagation, audit, and post-verification.

### Self-Check Questions

**1. Why is `private static final String SECRET` still hard-coding?** Because `private` restricts access only at the Java source level; it does not hide the literal from anyone inspecting class files, JARs, or source.

**2. Is storing the secret in Base64 in code safer?** No. Base64 is encoding, not secret management. Anyone reading the artifact can decode it.

**3. Are environment variables automatically completely safe?** No. They separate credentials from artifacts, yet can still leak via host/process access, logs, crash dumps, or misconfiguration; RBAC and redaction are still needed.

**4. Does leaking a key ID mean the secret leaked?** No. Key ID is a lookup hint. Just never let client-asserted key IDs build a principal before HMAC verification.

**5. Does deleting a commit containing a secret make the secret safe again?** No. The secret may already have been cloned/cached in artifacts; assess risk, revoke/rotate, and reconcile.

**6. If the key manager fails, can we use `DEFAULT_SECRET` for all clients?** No. That introduces a bypass and shared credential; fail closed and handle the dependency outage.

**7. When a key is revoked, may valid old MACs still authenticate?** No. Lifecycle policy must reject before any business side effects.

**8. Can a single shared HMAC secret be embedded in a public mobile app?** Not if confidentiality is expected. Redesign trust boundaries and use an authentication mechanism suited for public clients.

**9. Does a nonce store replace secret management?** No. Nonces stop replay of old messages; anyone holding the secret can sign new messages with fresh nonces.

**10. Does a valid HMAC grant access to all tenants?** No. Post-authentication, check authorities/tenant ownership per server policy.

## 22. Key Takeaways

**Hard-coding secrets undermines HMAC's foundational security assumption: the shared secret is known only to authorized parties.** Never hide real credentials in `static final` constants, Spring default values, Git, Dockerfiles, CI logs, mobile/web clients, or Base64 strings. Generate high-entropy random secrets, store them in a secret manager, inject them via workload identity, and look them up through a registry binding key ID/client/tenant/lifecycle.

When a secret leaks, **deleting a line of code is never enough**: assess impact, issue new credentials, revoke the old key, update all ingresses/caches, and actively prove **MACs under the old key are rejected**. Throughout every stage, continue protecting canonical method/URI/signed headers/body, timestamp/nonce replay defense, key rotation, and independent **authorization**. A sound design **fails closed** when credentials cannot be verified, rather than keeping a fallback hard-coded secret so requests always "succeed."

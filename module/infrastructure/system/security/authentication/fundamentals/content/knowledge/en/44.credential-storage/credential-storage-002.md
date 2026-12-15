# Secret manager — Securely managing secret lifecycles and provisioning

A backend needs a database password, a webhook signing key, and credentials to call a payment service. The development team initially places these values in configuration files, then moves them to environment variables. When a debug log accidentally prints the entire configuration at startup, the credentials are exposed. The team changes the database password but forgets to update a running batch worker; several requests begin failing. They then create a new credential shared across multiple services as a quick fix, widening the blast radius.

A **secret manager** is a centralized system for storing, controlling access to, provisioning, rotating, revoking, and auditing secrets that applications or workloads need to use. Secrets can include passwords, API keys, access tokens, private keys, signing keys, database credentials, or certificate material. A secret manager enables controlled lifecycle management and distribution; it does not verify callers on its own, does not automatically make an application secure, and does not eliminate the need to protect secrets during use.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects credential storage with workload identity, authentication, key management, and trust boundaries. Learners will learn how to classify secrets, design least-privilege access, use KMS/HSM and envelope encryption, issue leased dynamic secrets, implement rotation/revocation, choose how to inject secrets into workloads, and respond when secrets are compromised. The goal is for the right workload to receive the right secret for the right purpose for only as long as needed, with clear auditing and revocation capabilities.

## 1. What problems does a secret manager solve?

A secret manager provides a controlled place to store and distribute secrets. Rather than embedding credentials inside source code or images, a workload authenticates using its identity and then requests the secrets it is authorized to access.

Common capabilities include:

- Encrypted secret storage and version management.
- Caller authentication via workload identity, client certificates, or controlled bootstrap mechanisms.
- Authorization by principal, secret path, namespace, environment, and operation.
- Issuing static secrets or generating dynamic credentials on demand.
- Leases, TTLs, renewals, and revocation.
- Rotation coordinated with consumers.
- Auditing who read, created, updated, rotated, or revoked a secret.
- Replication, backup, recovery, and high availability.
- KMS/HSM integration to protect encryption or signing keys.

A secret manager does not replace:

- **Identity providers:** verifying the identity of users or workloads.
- **Authorization policies:** deciding which principal can perform which actions on which secrets.
- **KMS/HSM:** managing and protecting encryption/signing keys at the cryptographic level.
- **Application security:** preventing secret logging, securing memory, dependencies, and data access.
- **Incident response:** detecting and handling credential compromises.

A misconfigured secret manager can become a centralized vault holding every secret with overly broad access. Therefore, designing trust boundaries and policies is just as important as choosing the product.

## 2. Distinguishing secrets, keys, certificates, and configuration

Not every configuration value is a secret. Proper classification helps select appropriate protection and rotation mechanisms.

| Data type | Examples | Needs secrecy? | How to manage |
| --- | --- | --- | --- |
| Configuration | Hostname, non-sensitive feature flags, timeouts | Usually no | Config service or version control |
| Password/credential | Database password, API key, client secret | Yes | Secret manager, or hash if used for password verification |
| Access token | Bearer token, refresh token | Yes | Token service/secret manager depending on lifecycle and workload |
| Cryptographic key | AES key, HMAC key, private signing key | Yes, high protection | KMS/HSM or key vault |
| Certificate | Public X.509 certificate | Usually no; paired private key is secret | PKI/certificate manager |
| Recovery material | Recovery codes, reset tokens | Yes, typically one-time | Store hashes or secret store with TTL |
| Identity metadata | Workload ID, issuer, audience | Not necessarily secret | Identity system/configuration; still requires integrity |

### 2.1. Passwords stored for user verification

User passwords should not be stored as plaintext in a secret manager or database. Password verification systems should store salted password hashes created with a dedicated password hashing function such as Argon2id, scrypt, or bcrypt per policy. A secret manager can store a pepper or additional protection keys if used by the architecture, but does not replace password hashing.

### 2.2. Private keys and symmetric keys

Digital signing private keys or symmetric encryption keys are high-value assets. Whenever possible, keep signing/encryption operations inside a KMS/HSM so the application only calls APIs using a key reference. Do not export private keys to files or environments merely for convenience if unnecessary.

### 2.3. Certificates are not private keys

An X.509 certificate typically contains a public key, subject/SAN, issuer, and validity period. Public certificates can be distributed widely; the corresponding private key must be protected. Secret inventories should distinguish certificates, private keys, serial numbers, fingerprints, and trust bundles to ensure accurate rotation and revocation.

## 3. Threat model for secret storage

Assets to protect include raw secrets, encryption keys, metadata mapping secrets to workloads, audit logs, backups, and secret manager administrative privileges.

Attackers may:

- Read source code, container images, build artifacts, or repository history.
- Access environment variables, process memory, crash dumps, or debug endpoints.
- Compromise a workload authorized to read secrets.
- Abuse service accounts, CI/CD runners, or developer credentials.
- Send requests to the secret manager over unprotected network paths.
- Exploit policy wildcards or namespace/path traversal.
- Read snapshots/backups or the storage backend.
- Abuse admin permissions to export numerous secrets.
- Monitor logs, traces, metrics, or exceptions containing credentials.

### 3.1. Trust boundaries

~~~mermaid
flowchart LR
    W[Workload identity] -->|Authenticated request| S[Secret manager]
    S -->|Authorization policy| P[Policy engine]
    S -->|Decrypt via key reference| K[KMS / HSM]
    S -->|Secret value over TLS| W
    S --> L[Audit log]
    K --> L
    A[Administrator / CI operator] -->|Privileged access| S
~~~

Boundaries to define:

1. **Workload-to-secret-manager:** is the caller verified by a trusted identity?
2. **Policy boundary:** can the workload only read secrets matching its exact namespace/path/version and operation?
3. **Storage boundary:** is data encrypted at rest and are backups protected?
4. **Key boundary:** who has permission to use or manage encryption keys?
5. **Operator boundary:** are admin privileges separated among managing policies, secret values, and audits?
6. **Runtime boundary:** once provisioned, does the secret reside in memory, files, environment variables, or a sidecar?
7. **Observability boundary:** can logs/traces accidentally copy secrets to less trusted systems?

Do not protect only the secret manager's database. If a workload is allowed to read every secret, an attacker who compromises that workload can bypass storage encryption simply by calling valid APIs.

## 4. Storage architecture and envelope encryption

Secret managers typically encrypt secrets before writing them to the storage backend. A common design uses **envelope encryption**:

1. Generate a Data Encryption Key (DEK) to encrypt the secret with an AEAD algorithm.
2. Use a Key Encryption Key (KEK) protected by a KMS/HSM to wrap/encrypt the DEK.
3. Store the ciphertext, wrapped DEK, nonce/IV, and necessary metadata.
4. When an authorized workload reads the secret, the secret manager asks the KMS to unwrap the DEK per policy.
5. Use the DEK to decrypt the secret in memory and return it over TLS to the authenticated caller.

~~~mermaid
flowchart TB
    V[Secret plaintext] --> E[AEAD encryption with DEK]
    D[DEK] --> W[Wrap DEK with KEK]
    K[KEK in KMS/HSM] --> W
    E --> C[Ciphertext]
    W --> WD[Wrapped DEK]
    C --> ST[(Encrypted storage)]
    WD --> ST
    ST --> R[Authorized read]
    R --> KMS[KMS unwrap]
    KMS --> D2[DEK in protected memory]
    D2 --> P[Plaintext returned over TLS]
~~~

### 4.1. Why use envelope encryption?

- The secret manager can encrypt secrets using individual or grouped DEKs.
- The KEK never needs to leave the KMS/HSM.
- KEK rotation can rewrap DEKs without re-encrypting all plaintext values.
- KMS policies and auditing help control unwrap operations.
- Storage backups contain only ciphertexts and wrapped DEKs.

Envelope encryption does not stop an attacker authorized to call the secret manager from retrieving plaintext. It primarily mitigates unauthorized reading of storage or backups and separates data access from master key usage privileges.

### 4.2. AEAD and metadata

Use authenticated encryption modes such as AES-GCM or ChaCha20-Poly1305 via approved platform libraries. Nonces/IVs must be generated and managed according to algorithm requirements; never reuse a nonce with the same key in modes requiring uniqueness. Include secret ID, version, tenant, or schema version in Additional Authenticated Data (AAD) to prevent ciphertexts from being swapped across records or contexts.

Never design custom encryption algorithms, KDFs, or key-wrapping formats. Use maintained KMS/crypto libraries configured to platform standards.

### 4.3. KMS and HSM

- **KMS:** manages keys, policies, rotation, auditing, and cryptographic operations via API.
- **HSM:** hardware protecting keys and performing cryptographic operations within a controlled boundary.
- **Secret manager:** manages secret values, paths/versions, access policies, leases, and delivery.

These three components can integrate, but they are not synonymous. A secret manager uses a KMS to encrypt storage; an HSM can protect the KMS's root/signing keys or PKI. Choose a model based on assurance, compliance, availability, and operational capability.

## 5. Bootstrapping trust: how to get the first secret?

A workload must authenticate to the secret manager before reading secrets. If it must contain a long-lived static secret to fetch other secrets, the system suffers from the **secret zero** problem: the bootstrap secret becomes a high-value single point of weakness.

Prefer platform-provided identity sources:

- Cloud workload/instance identities.
- Kubernetes projected service account tokens with bounded audiences and TTLs.
- SPIFFE/SPIRE workload attestation.
- OIDC federation from CI/CD identity providers.
- Bootstrap mTLS certificates provisioned through a trusted workflow.
- Hardware-backed identity/attestation when required by the threat model.

The secret manager verifies the issuer, subject, audience, attestation, and policy before creating a session or issuing secrets.

### 5.1. Kubernetes workload identity

Kubernetes service account tokens can be projected into pods with appropriate audiences and expirations. The secret manager must validate issuer/audience and workload details against trust configuration. Avoid using long-lived default service account tokens or mounting them into every container unnecessarily.

Kubernetes RBAC must restrict who can create pods using sensitive service accounts, read secret objects, exec into pods, or modify workload specs. Anyone permitted to create pods in a namespace may be able to assume that pod's service account; RBAC must account for this indirect path.

### 5.2. CI/CD federation

CI runners can obtain OIDC identity assertions from the pipeline platform and exchange them for short-lived credentials. Trust policies should bind:

- Exact issuer.
- Specific subject/repository/project.
- Permitted branch, tag, environment, or workflow.
- Audience dedicated to the secret manager or STS.
- Assertion lifetime.
- Permissions per deployment environment.

Do not allow every workflow in an organization to read production secrets merely because they share the same issuer. A pull request from a fork or untrusted branch must never receive production deployment credentials.

### 5.3. Bootstrap fallback

If the platform does not yet support workload identity, bootstrap secrets must:

- Be provisioned individually per workload/environment.
- Have least privilege, TTL/rotation, and revocation.
- Be stored in a secret store or controlled provisioning mechanism.
- Never reside in source code, images, or artifacts.
- Have an owner and a migration plan toward federation/attestation.

Never share a single bootstrap key across an entire cluster or among all developers.

## 6. Authentication and authorization when reading secrets

The secret manager must verify callers and evaluate policies before returning plaintext.

### 6.1. Authentication

Callers can authenticate via:

- Workload identity tokens.
- mTLS client certificates.
- Cloud instance identities.
- OIDC/JWT assertions.
- Human identities via SSO/MFA for administrative actions.

Never trust self-asserted headers like `X-Service-Name` or pod names sent by the caller as identity proof. Identity must be verified using configured issuers, signatures, certificate chains, or attestations.

### 6.2. Authorization

Policies should bind:

- Principal/workload identity.
- Secret path or resource ID.
- Namespace, tenant, and environment.
- Operations: read, create, update, delete, rotate, list metadata.
- Version or version stage.
- TTL, lease, or time-based conditions.
- Network/device/attestation conditions when needed.

Illustrative policy example:

~~~text
principal: spiffe://prod.example.org/ns/billing/sa/invoice-api
allow:
  - secret: kv/prod/billing/database
    actions: [read]
  - secret: kv/prod/billing/payment-client
    actions: [read]
deny:
  - secret: kv/prod/payroll/*
    actions: [read, write, list]
  - secret: kv/prod/platform/root/*
    actions: [all]
~~~

Real policies require exact syntax and semantics matching the product; the example above only illustrates the principle. Never grant broad wildcards like `kv/prod/*` to a service that only needs a few secrets.

### 6.3. Separating administrative privileges

Separate roles into:

- Secret consumer: only reads specific secrets.
- Secret owner: proposes/creates/updates secrets within their ownership scope.
- Security administrator: manages policies and trust configurations.
- KMS administrator: manages key lifecycles, without necessarily reading plaintext secrets.
- Auditor: reads audit metadata, without reading secret values.
- Break-glass operator: emergency privileges with approval, TTL, and post-incident review.

Separation of duties reduces the risk that a single compromised account can modify policies, read secrets, and delete audit logs simultaneously.

## 7. Static secrets vs. dynamic secrets

### 7.1. Static secrets

Static secrets are created ahead of time and exist until rotated or revoked, such as a fixed database user password. The secret manager stores versions and distributes the value to consumers.

Advantages:

- Easy to integrate with legacy systems.
- Simple to understand and usable when upstream systems do not support dynamic credential issuance.

Limitations:

- Long-lived secrets can be copied.
- Rotation requires coordinating consumers and target services.
- Multiple workloads may share a secret, making abuse attribution difficult.

### 7.2. Dynamic secrets

Dynamic secrets are generated on demand, typically bound to a lease and TTL. For example, a secret manager creates a dedicated database user for a service instance, grants read-only access to one schema, and automatically revokes it when the lease expires.

Benefits:

- Credentials have bounded lifetimes and explicit scopes.
- Each workload/session can receive distinct credentials.
- Lease-based revocation reduces secret sharing.
- Audits can map credentials to specific requests/workloads.

Trade-offs:

- Both the secret manager and backend must be available during issuance/renewal.
- Systems must handle lease renewal, expiration, and connection pools.
- If a backend does not support dynamic credential creation/revocation, an adapter or alternative workflow is needed.

### 7.3. Lease lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Issued
    Issued --> Active: Consumer receives secret
    Active --> Renewed: Valid renewal before expiry
    Renewed --> Active
    Active --> Revoked: Explicit revoke
    Active --> Expired: TTL reached
    Revoked --> [*]
    Expired --> [*]
~~~

Lease records typically include lease ID, principal, secret reference, issued time, expiry, renewal limit, and revoke status. Do not treat a lease ID as the secret value; however, it remains sensitive metadata whose logging should be restricted.

## 8. Zero-downtime rotation and versioning

Rotation replaces an old credential with a new one and ensures all consumers transition to the new credential before the old one is invalidated.

### 8.1. Two-phase rotation

1. **Prepare:** generate a new secret version or credential; allow the upstream system to accept both old and new during an overlap window.
2. **Deploy:** consumers fetch the new version, update connections/clients, and confirm health.
3. **Verify:** observe traffic, authentication failures, and consumer adoption.
4. **Retire:** revoke the old credential once all consumers have transitioned and the rollback window closes.
5. **Audit:** record owner, version, timestamp, and rotation outcome.

Never rotate a secret by overwriting a value and immediately revoking the old one while consumers are still running. For database passwords, you can create a parallel user, migrate workloads, and then disable the old user.

### 8.2. Secret versioning

A secret manager should support versions or immutable revisions. Consumers can reference:

- Latest/current: convenient, but requires refreshing and handling changes.
- Pinned version: reproducible deployments, but requires an update workflow.
- Version stages such as pending/current/previous: supports controlled rotation and rollback.

Do not let applications stay on an old version forever due to infinite caching. Also do not automatically fetch `latest` on every request if secret changes require tested rollouts.

### 8.3. Rotating different key types

- **Database passwords:** create new credentials, update consumers, verify new connections, then revoke the old ones.
- **API keys:** support two active keys briefly, transition consumers, and disable the old key.
- **HMAC signing keys:** support key IDs and verification overlap; signers switch to the new key while verifiers accept the old key during the transition period.
- **JWT signing keys:** publish the new JWKS public key before signing with it; retain the old public key until old tokens expire or are revoked.
- **TLS certificates:** provision the new certificate, update trust/connections, then revoke or let the old certificate expire per policy.
- **Encryption KEKs:** use KMS to rewrap DEKs according to schedule; there is no need to expose plaintext secrets outside just to rotate a KEK.

Rotation is not always fully automatic. Distinguish key rotation from secret value rotation and certificate renewal; each has different dependencies.

## 9. Revocation, expiration, and emergency response

Expiration ends validity based on time; revocation invalidates a credential prior to expiry. A secret manager needs revocation paths for static secrets, dynamic leases, sessions, and workload identities.

Upon revocation:

- Deny subsequent reads/new issuances.
- Revoke leases or credentials upstream if supported.
- Invalidate caches and refresh tokens/connections per policy.
- Block compromised workload identities from requesting new secrets.
- Record audits and notify owners/incident response.

A secret manager cannot remotely erase every plaintext copy already handed to consumers. A service may still hold a secret in memory or a connection pool. Therefore, emergency response must coordinate across the secret manager, upstream systems, workload platform, and applications.

### 9.1. When a secret is compromised

1. Identify the secret ID/version, principal, workload, timestamp, and potential exposure scope.
2. Block the access path or disable the workload identity if compromised.
3. Revoke the secret/lease in the secret manager and target systems.
4. Generate new credentials from a trusted source; rotate any downstream credentials that may have been exposed.
5. Update consumers and verify health.
6. Inspect audits, database access, API activity, CI/CD logs, images, and repository history.
7. Remove the secret from logs/artifacts where safe to purge; preserve evidence for investigation per procedure.
8. Identify the root cause and add policies/tests to prevent recurrence.

Never merely delete a secret from source code and assume the issue is resolved. Git history, build artifacts, container registries, caches, and logs may still retain old copies; credentials must be rotated/revoked.

## 10. Delivering secrets to workloads

There are several ways to distribute secrets. Choose based on runtime, threat model, refresh capability, and integration complexity.

| Delivery method | Advantages | Risks/considerations |
| --- | --- | --- |
| Direct SDK/API | Workload authenticates and fetches secrets just-in-time | Secret resides in memory; code must handle retries/caching/logging |
| Agent/sidecar | Decouples auth/refresh logic from app; can write files to tmpfs | Adds process/network boundary; file permissions and lifecycle |
| CSI/volume mount | Secret appears as a file, easy integration for file-reading apps | Requires controlling mounts, nodes, file permissions, and rotation propagation |
| Environment variables | Easy integration with legacy apps | Can leak via process inspection, diagnostics, crash dumps, or logs |
| Kubernetes Secret volume | Native pod integration | Requires encryption at rest, RBAC, node security, and mount scoping |
| Build-time injection | Easy packaging | High risk: secrets can persist inside images/layers/artifacts |

### 10.1. Environment variables

Environment variables are not automatically wrong in every context, but they are hard to rotate and can leak through process diagnostics, child processes, crash dumps, debug tooling, or logging configurations. Never place secrets in build arguments or Docker image layers. If environment variables must be used for a legacy app, restrict process access, avoid dumping the environment, and maintain a rotation/restart strategy.

### 10.2. File mounts and tmpfs

Mounting secrets as files can reduce certain leak vectors compared to environment variables, especially when using `tmpfs` and strict file permissions. However, any authorized process can still read the file; node/root access or container escapes can still expose it. File update semantics must also be handled: applications must safely reload when contents change.

### 10.3. Kubernetes Secrets

Kubernetes Secret objects are typically base64-encoded in manifests/API representations; base64 is not encryption. You must:

- Enable encryption at rest for etcd per cluster configuration.
- Restrict RBAC for get/list/watch on secrets.
- Restrict permissions to create pods using service accounts with secret read access.
- Mount secrets only into containers that need them.
- Avoid passing secrets as command-line arguments or printing them in logs.
- Protect etcd backups, nodes, kubelets, and the control plane.
- Consider an external secret manager/CSI driver with workload identity.

External secret operators/CSI drivers also hold access to secrets; review controller identities, namespace scopes, sync behavior, and how secrets are deleted from Kubernetes when revoked at the source.

## 11. Caching and using secrets at runtime

Applications often cache secrets to reduce latency and avoid calling the secret manager on every request. Caches require expiration, versioning, and invalidation policies.

### 11.1. Cache policy

- Cache keyed by secret ID, version, and workload identity; never share a single variable across tenants.
- Set TTLs aligned with rotation/revocation SLAs.
- Never cache indefinitely.
- Use single-flight deduplication to prevent multiple threads from concurrently fetching the same secret.
- Refresh ahead of expiry with jitter if the secret has a lease.
- Invalidate the cache upon receiving revoke/rotation events if supported.
- If the secret manager is unavailable, only use still-valid cached values per policy; do not arbitrarily extend TTLs.

### 11.2. Memory hygiene

Java/JVM does not guarantee immediate erasure of all secret string copies once an application stops using them. Minimize lifetimes, copy counts, and access scopes. Never log secrets or include them in exception messages, tracing attributes, metrics labels, or widely shared thread dumps.

Whenever possible, use KMS/HSM cryptographic APIs to operate via key references rather than loading plaintext private keys into the heap. For passwords or tokens needed in a request, keep them in memory as briefly as possible and never serialize them to persistent caches.

### 11.3. Connection pools

Database credential rotation may not affect already-open connections; pools keep using old connections while new connections fail. A rotation plan must account for:

- When the pool creates new connections.
- How credentials are refreshed and new pools/clients constructed.
- Draining old connections once health checks pass.
- Revoking the old user once no valid connections remain.
- Retries/backoff to avoid connection storms.

Never merely swap a secret value in cache while overlooking connection pools holding old authentication state.

## 12. Java/Spring: reading secrets via abstraction

Applications should depend on an interface that provides authorized secrets, while concrete implementations integrate with Vault, a cloud secret manager, or an internal platform. Never hardcode secret values or write custom encryption protocols in business code.

~~~java
public interface SecretProvider {
    SecretValue read(SecretReference reference);
}

public record SecretReference(
    String name,
    String version,
    String purpose
) {}

public record SecretValue(
    char[] value,
    Instant expiresAt,
    String version
) {}

public final class PaymentClientFactory {
    private final SecretProvider secrets;
    private final Clock clock;

    public PaymentClientFactory(SecretProvider secrets, Clock clock) {
        this.secrets = secrets;
        this.clock = clock;
    }

    public PaymentClient createClient() {
        SecretValue credential = secrets.read(
            new SecretReference(
                "prod/billing/payment-client",
                "current",
                "outbound-payment-api"
            )
        );

        if (credential.expiresAt() != null &&
                !clock.instant().isBefore(credential.expiresAt())) {
            throw new IllegalStateException("Credential is expired");
        }

        try {
            return PaymentClient.connectWithCredential(credential.value());
        } finally {
            Arrays.fill(credential.value(), '\0');
        }
    }
}
~~~

This is pseudocode. A `char[]` can be zeroed out by the application after use, but this does not guarantee erasing copies made by libraries, the JVM, or clients. A real factory must manage client lifecycles, refreshes, connection pools, and credential versions. Do not construct a new client per request if the library relies on connection pooling.

### 12.1. Workload identity before reading secrets

~~~java
public final class VaultSecretProvider implements SecretProvider {
    private final WorkloadIdentity identity;
    private final SecretManagerClient client;

    @Override
    public SecretValue read(SecretReference reference) {
        WorkloadAssertion assertion = identity.createAssertion(
            "secret-manager"
        );

        SecretManagerSession session = client.authenticate(assertion);
        AccessDecision decision = session.authorize(
            reference.name(),
            "read"
        );
        if (!decision.allowed()) {
            throw new SecurityException("Secret access denied");
        }

        return session.read(reference);
    }
}
~~~

This is also pseudocode. In production, official SDKs usually handle authentication, TLS, token renewal, retries, and policy errors. Never send assertions to user-supplied endpoints; audiences and issuers must be statically configured. The secret manager must enforce authorization server-side; never rely solely on client-side checks.

### 12.2. Spring configuration

Spring Boot can integrate with a secret manager via config imports, SDKs, or dedicated providers. Illustrative configuration should contain only endpoints/secret references and identity mechanisms, never raw credentials:

~~~yaml
app:
  credentials:
    payment:
      secret-reference: prod/billing/payment-client
      refresh-before: 2m
      max-cache-age: 5m
~~~

Property names and binding vary by application. Never commit secret values in YAML. Ensure config dumps, Actuator endpoints, startup logs, and exceptions never print credentials. Expose only necessary health/metrics endpoints; never enable env/config endpoints for unauthorized users.

## 13. Auditing, monitoring, and governance

A secret manager must record sufficient metadata for investigation without logging plaintext.

| Event | Audit metadata |
| --- | --- |
| Secret read | Principal, secret reference, version, timestamp, source, outcome |
| Secret write/update | Actor, owner, version, change reference, approval |
| Secret rotation | Old/new version references, rotation job, result |
| Lease issue/renew/revoke | Lease ID, principal, TTL, backend role, result |
| Policy change | Actor, policy version, diff/reference, approval |
| KMS unwrap/sign/decrypt | Key ID, caller, operation, context, result |
| Failed access | Principal, requested path, reason code, source |
| Break-glass | Operator, ticket/incident, approval, expiry, actions |

Never log secret plaintext, passwords, API keys, access tokens, private keys, or sensitive request bodies. Secret references themselves can reveal architecture; apply appropriate audit access controls and pseudonymization.

### 13.1. Metrics and alerting

- Secret read counts by principal/path/environment.
- Access denied events and enumeration/list attempts.
- Secrets/leases nearing expiration, renewal failures, and rotation lag.
- Secret manager/KMS latency, errors, and availability.
- Number of workloads authorized to read production secrets.
- Secrets without an owner or unused for extended periods.
- Anomalous access by time, region, workload version, or environment.
- Wildcard policies, admin grants, or break-glass usage.
- Secrets appearing in repository, image, log, or artifact scans.

Alerts need context and rate thresholds to avoid false positives. Never include raw secrets in alert payloads or tickets.

## 14. Backups, replication, and disaster recovery

The secret manager is a critical dependency; losing the service can prevent workloads from starting, refreshing credentials, or rotating secrets.

Design requirements:

- Replication matching appropriate topology and consistency models.
- Backups of ciphertexts, wrapped DEKs, metadata, policies, and audits as required.
- Protecting backups with independent key management and access controls.
- Periodic restore testing in an isolated environment.
- Recovery procedures for KMS/HSM keys or required key material.
- Restricting export/restore permissions so a single operator cannot both pull backups and unlock all secrets.
- Defining RTO/RPO and application behavior when the secret manager is temporarily unavailable.

Backing up ciphertext is useless if the KEK or metadata needed to unwrap is lost. Conversely, backing up plaintext secrets and keys together defeats envelope encryption. Recovery plans must test the entire chain.

### 14.1. Fail-open or fail-closed?

For unverified new secrets or expired leases, default to denying access rather than allowing it simply because the secret manager/KMS is failing. Applications may continue using currently held secrets if still valid and permitted by policy. Never extend leases indefinitely or use expired credentials to mask an outage.

Some workloads may require an approved degraded mode, such as reading non-sensitive caches briefly. Permitted operations, maximum TTL, auditing, and criteria for returning to normal mode must be pre-defined.

## 15. Incident response when a secret is exposed

A practical playbook requires coordinating multiple layers:

1. **Triage:** identify the secret, version, principal, workload, environment, permissions, and timeframe.
2. **Contain:** block the compromised workload/session; disable abused identities or policy paths.
3. **Revoke:** revoke the secret/lease in the secret manager and upstream credentials.
4. **Rotate:** issue new credentials and update consumers in a safe order.
5. **Verify:** confirm requests succeed with new credentials, old credentials are rejected, and service health is stable.
6. **Hunt:** search for the secret in source history, images, CI artifacts, logs, traces, dumps, and backups.
7. **Audit:** check who read the secret and whether anomalous exports/lists or policy changes occurred.
8. **Recover:** redeploy clean workloads, update identities/policies, and monitor.
9. **Learn:** add scanning, tests, ownership, rotation automation, and tighten permissions.

If a private key or KEK is compromised, the response scope is broader than a single secret value: evaluate encrypted/signed data, issued certificates/tokens, key versions, and trust bundles. Rotating the key hierarchy or re-encrypting/re-signing per the incident plan may be necessary.

## 16. Common design mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Secrets in source code/Git | Exposed via history, forks, and clones | Secret manager, scanning, and immediate rotation upon detection |
| Secrets in container images | Every image copy carries credentials | Runtime injection using workload identity |
| One secret shared across services | Large blast radius, hard to audit | Dedicated secrets per principal/environment |
| Wildcard policy reading all paths | Compromised workload steals all secrets | Least privilege by path/version/action |
| Long-lived bootstrap secrets | Secret zero becomes root credential | Federation/attestation and bootstrap rotation |
| Treating base64 Kubernetes Secrets as encryption | Secrets readable from API/etcd backups | Encryption at rest, RBAC, external secret manager |
| Logging configs or environment variables | Secrets appear in logs/traces | Redaction, config allowlists, and testing |
| Rotation overwrites and revokes immediately | Existing consumers lose connectivity | Two-phase rotation and overlap windows |
| Caching secrets indefinitely | Revoked credentials remain in use | TTL, versioning, and invalidation |
| Failing to revoke upstream credentials | Secret manager blocks new reads, old credentials still work | Revoke at target systems |
| KMS admin also a secret consumer | One account holds excessive privilege | Separation of duties |
| Not backing up key metadata | Ciphertexts become unrecoverable | Recovery tests covering full key hierarchy |
| Secrets in command-line arguments | Exposed via process lists/diagnostics | Files/SDKs/secure injection |
| Storing user passwords in plaintext | Database compromise exposes passwords directly | Argon2id/scrypt/bcrypt with salts |
| No owner or expiration | Secrets live forever and are forgotten | Inventory, ownership, reviews, and lifecycle policies |
| Debug endpoints exposing config | Secrets leak via Actuator/admin endpoints | Disable/secure endpoints and redact output |

## 17. Secret manager test matrix

| Scenario | Expected outcome |
| --- | --- |
| Valid workload identity reads authorized secret | Allowed and audit metadata recorded |
| Workload self-asserts another principal | Assumed identity denied |
| Incorrect audience/issuer on bootstrap assertion | Authentication rejected |
| Workload reads secret outside path policy | Access denied |
| Workload lists entire namespace | Denied unless explicitly permitted |
| Read-only workload writes/rotates secret | Access denied |
| Developer environment reads production secret | Denied at environment boundary |
| Secret storage snapshot read | Contains only ciphertexts/wrapped DEKs, no plaintext |
| KMS unwrap from unauthorized principal | Denied and audited |
| Secret ciphertext tampered with | AEAD authentication fails |
| Ciphertext swapped to another secret ID/version | AAD/context validation rejects |
| Dynamic credential lease expires | Upstream credential revoked and unusable |
| Lease renewal exceeds limit | Rejected |
| Secret rotation with running consumers | Consumers transition to new version before old version is revoked |
| One consumer fails to refresh | Alerting/rotation health checks detect it |
| Secret manager unavailable | No new secrets issued; valid cached secrets used only per policy |
| Cache holds revoked secret | Invalidation/TTL prevents use beyond SLA |
| Secret appears in startup logs | Redaction test fails |
| Secret appears in environment dump | Diagnostic policy blocks or redacts |
| Kubernetes Secret read from another namespace | RBAC denies |
| User can create pods with privileged service account | RBAC review flags indirect secret access |
| CI workflow from fork requests production secret | Federation trust policy rejects |
| Break-glass used | Full approval, TTL, audit, and post-review recorded |
| Backup restore | Ciphertexts, metadata, policies, and key hierarchy restored within RTO/RPO |
| Git/image/log scan finds rotated credential | Old credential revoked; finding remediated |
| Secret owner leaves organization | Ownership transferred and access reviewed |

### Practical scenario

A system has 40 services sharing one database password stored in a common configuration file. The file sits inside a private image registry; a CI pipeline has permissions to pull all images. A secret manager was deployed, but all services have a policy granting read access to `prod/*`. Passwords are cached indefinitely. When it is discovered that images were downloaded by a compromised CI account, the team only changes the password in the database without updating running connection pools.

**Task:** redesign storage and rotation.

**Analysis approach:**

1. Split database identities/credentials by service or workload role; grant permissions scoped to exact schemas/operations.
2. Authenticate workloads via platform identity or federation; eliminate shared bootstrap secrets where possible.
3. Restrict secret manager policies so each principal reads only its specific secret path; eliminate `prod/*`.
4. Encrypt storage with envelope encryption using a KEK in KMS/HSM; restrict unwrap permissions and audit.
5. Prefer leased dynamic database credentials if supported by the database and adapters.
6. If using static passwords, create new versions and parallel users/credentials; roll out consumers and pools, verify health, then revoke old credentials.
7. Cache by version with TTLs; implement refresh and invalidation instead of infinite caching.
8. Revoke the old password at the database, inspect CI/images/logs/history, rotate other potentially exposed secrets, and investigate audits.

## 18. Self-check questions

1. **What does a secret manager do?** Stores, controls access to, provisions, versions, rotates, revokes, and audits secrets.
2. **Does a secret manager replace an identity provider?** No. It must verify workloads/users via a trusted identity source.
3. **How does envelope encryption work?** A DEK encrypts the secret; a KEK inside KMS/HSM wraps the DEK; storage holds the ciphertext and wrapped DEK.
4. **How do KMS and a secret manager differ?** KMS manages cryptographic keys/operations; a secret manager manages secret values, policies, leases, and delivery.
5. **Why does workload identity solve the secret zero problem?** Workloads can prove their identity to the platform to retrieve their first secret without needing a long-lived static shared secret.
6. **What benefits do dynamic secrets provide?** Distinct credentials, explicit TTLs/leases, and per-workload/session revocation.
7. **Why does rotation need an overlap window?** Running consumers need time to switch to the new credential before the old credential is invalidated.
8. **Are base64 Kubernetes Secrets encrypted?** Base64 is only encoding; encryption at rest and proper RBAC are still required.
9. **Does revoking in a secret manager erase all distributed plaintext copies?** No. You must coordinate upstream revocation, cache invalidation, and runtime credential cleanup.
10. **Should secrets be cached indefinitely to maximize availability?** No. Caches must enforce TTLs, versioning, and revocation SLAs; use only valid cached credentials per policy.

**Takeaway:** A secret manager is only one link in the credential lifecycle. Verify workload identity before issuing secrets, restrict access by principal/path/action, encrypt storage with envelope encryption, and protect KEKs in a KMS/HSM. Prefer leased dynamic credentials, two-phase rotation, TTL-bounded caches, plaintext-free audits, and playbooks that revoke at both the secret manager and target systems. Never let bootstrap secrets, logs, images, or caches become uncontrolled long-term copies.

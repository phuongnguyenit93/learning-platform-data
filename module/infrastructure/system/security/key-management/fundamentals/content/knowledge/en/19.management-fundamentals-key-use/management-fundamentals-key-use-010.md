# Key Separation by Environment – Isolating Cryptographic Keys Across Development, Testing, Staging, and Production

**Key separation by environment** is the principle of **not sharing the same cryptographic key material or key usage permissions across environment boundaries that do not carry equivalent trust**. Typically, **development, testing, staging, and production** environments must have **keys, workload identities, IAM policies, key registries, secret management, backups, and audit trails** separated according to their risk levels. Keys in less-protected environments **must not become a path to access production data or spoof production identities**.

In the **Key use** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, environment separation is not just about naming keys `dev` and `prod` differently. It is a **security boundary enforced where cryptographic operations are invoked**, linked to the lifecycle of **generation → provisioning → storage → usage → rotation → revocation → destruction**, KMS/HSM, symmetric and asymmetric cryptography, digital signatures, envelope encryption, access control, and auditing.

> **Principle:** **A compromise in development must not inherently permit Decrypt, Unwrap, Sign, or modifying key policies in production.** Achieving this requires **independent key material + independent identities + independent execution permissions + environment-correct data/trust**. Changing an alias, adding an `env=prod` tag, or using two different configuration variables **is not sufficient** if they ultimately reference the same secret or the same principal with permissions on both sides.

## 1. What is an environment in key management?

An “environment” can refer to **dev, test, staging, production**, but in security architecture three concepts must be distinguished:

- **Deployment environment:** where a workload is deployed, such as a development cluster or a production account.
- **Cryptographic security domain:** the set of resources and principals permitted to use **a family of keys** under a defined policy and protection level.
- **Data/tenant boundary:** the scope of customer data, data classification, or business unit; this is a boundary **distinct from** the deployment environment.

A cloud account, region, Kubernetes cluster, or namespace **does not automatically equate** to a security domain. Multiple domains can exist within the same account; conversely, **production and production-DR** in two regions can belong to **one approved production recovery domain**.

### 1.1. Goals of key separation

1. **Limit blast radius:** leaked permissions or key material in dev do not lead to decrypting production data.
2. **Prevent identity spoofing:** testing signing keys are not trusted by production verifiers as production signers.
3. **Prevent misconfiguration:** staging workloads cannot accidentally call production KMS keys/secrets.
4. **Simplify rotation:** keys can be rotated or migrations tested in staging without altering production material/trust.
5. **Protect real data:** production data is not decrypted in less-protected environments merely for debugging.
6. **Separate operational permissions:** developers/test automation do not need `Decrypt`, `Sign`, or `ChangeKeyPolicy` permissions in production.
7. **Control auditing:** production operations have owners, approvals, monitoring, and retention aligned with their sensitivity.
8. **Enable reliable recovery:** key versions in backup/DR must be restored to the correct domain without turning DR into a backdoor for key exposure.

### 1.2. Examples with and without isolation

| Component | Flawed design | Separated design |
| --- | --- | --- |
| **AES DEK** | Same hard-coded `AES_KEY` across dev/staging/prod. | Each security domain has its own DEK generation source and key lifecycle. |
| **KMS KEK** | `billing-kek` shared across all environments. | Independent KEKs for prod vs non-prod; key references approved per domain. |
| **Signing key** | Event-signing private key used in staging also signs production. | Independent signer keys and separate verifier trust. |
| **HMAC/PSK** | Staging tokens accepted by prod because of shared secret. | Separate secrets, issuer/audience, and acceptance policies. |
| **KMS credential** | CI dev runner holds `kms:*` permissions including production. | Short-lived workload identities with IAM restricted only to allowed resources. |
| **Backup** | Production snapshot and KEK copied to staging for testing. | Synthetic/sanitized data re-encrypted with non-prod keys. |
| **Audit** | Shared logs containing secrets from all environments, overly broad read access. | Access-controlled audit with protected scope, retention, and correlation. |

**Logical separation** can be a starting point, but for high-risk production systems, **separate KMS accounts/projects, roles, service identities, and administrative capabilities** are often required. The exact level of separation must be based on the threat model and platform capabilities.

## 2. Threat model: why sharing a key across environments is dangerous

Suppose a developer is allowed to run arbitrary code in dev. If dev and prod share an **HMAC secret** or both hold KMS Sign permissions, the developer can forge tokens or signatures **accepted as valid by production**. At that point, an environment isolation failure becomes an actual authentication and authorization failure.

~~~mermaid
flowchart TD
    DEV["Development: CI, debug, test fixtures"] --> BAD["Shared key material or principal"]
    STAGE["Staging: pre-release and test automation"] --> BAD
    BAD --> PROD["Production: real data, payments, signatures"]
    BAD --> LOSS["Risk: data decryption / signature or token forgery / key destruction"]
    DEV --> ID1["Dev workload identity"]
    ID1 --> K1["Dev KMS/KEK/Signer"]
    STAGE --> ID2["Staging workload identity"]
    ID2 --> K2["Staging KMS/KEK/Signer"]
    PROD --> ID3["Prod workload identity"]
    ID3 --> K3["Prod KMS/KEK/Signer"]
~~~

The separate branches at the bottom are only safe when **KMS and IAM actually deny** dev/staging principals from using production keys, not merely when the application has an `if (env == "prod")` statement.

### 2.1. Attack paths to control

| Threat | What can happen | Countermeasure |
| --- | --- | --- |
| **Non-prod key exposure** | Shared KEK/DEK enables decrypting prod ciphertext. | Independent key material, KMS/IAM scoping, and data-key separation. |
| **Signer confusion** | Staging signatures accepted by production Ledger. | Separate signer/issuer/trust registry/audience, not just changing `kid`. |
| **Token/MAC confusion** | Dev JWT/HMAC tokens authenticated by prod APIs. | Independent secrets + verifying issuer, audience, algorithm, environment. |
| **CI credential pivot** | Test runner can call prod KMS. | Separate IAM roles/accounts, restricted OIDC trust conditions and network. |
| **Config/key alias injection** | A request or deployment points to a production key. | Approved registry from a trusted source, verifying canonical resource IDs. |
| **Real data snapshots** | Staging receives prod ciphertext, wrapped DEKs, or plaintext. | Only provision approved data with proper sanitization/re-encryption. |
| **Recovery bypass** | HSM/DR backups unlocked by a group with non-prod permissions. | Independent recovery domain, quorum, and permissions. |
| **Cross-env administration** | Dev key admin modifies policy or schedules deletion of prod key. | Separate admin permissions, approvals, and auditing outside prod domain. |
| **Metadata rollback** | Restoring non-prod config points prod back to an old key. | Signed/approved registry, versioning, and anti-rollback state. |
| **Debug/observability leak** | Dev reads logs containing production DEKs or KMS tokens. | Never log secrets; restrict audit/log access and exports. |

### 2.2. Separation protects more than confidentiality

Other critical consequences include:

- **Integrity:** an attacker with signing rights in test generates valid events under prod's trust.
- **Authenticity:** staging certificates/JWKS/trust stores mistakenly bound to the prod issuer.
- **Availability:** someone with dev permissions accidentally or maliciously calls `DisableKey`/`ScheduleDeletion` on prod.
- **Recoverability:** rotation in staging replaces KEK material still needed for prod backups.
- **Auditability:** all operations share one principal, making it impossible to identify which environment called Sign/Decrypt.

Therefore, “key separation” must separate both **key administration paths and key usage paths**.

## 3. Choosing separation boundaries: environment, tenant, and purpose

A system may have:

~~~text
security-domain: production
  account/project: prod
  service: Billing
  tenant: A/B/C
  KEK: billing-production-kek
  DEK: per invoice or partition
  purpose: DATA_ENCRYPTION

security-domain: staging
  account/project: nonprod-staging
  service: Billing
  tenant: synthetic/test
  KEK: billing-staging-kek
  DEK: test data only
  purpose: DATA_ENCRYPTION

security-domain: production-dr
  account/region: recovery zone
  membership: production recovery trust domain, subject to approval
  KEK/replica/re-wrap: depends on provider and DR plan
~~~

This example distinguishes **deployment environment** from **cryptographic domain**. Production-DR may be permitted to use production keys via replication/provider-native key relationships **if designed as part of the production domain**, with equivalent IAM/DR/quorum and auditing. Never label an uncontrolled staging lab as DR to move production secrets into it.

### 3.1. How much separation is enough?

| Scope | When to consider | What must be protected |
| --- | --- | --- |
| **Different DEK per object/partition** | Limit exposure if a DEK leaks; key usage/nonce budgets. | DEK lineage, wrapped DEK, ciphertext metadata. |
| **Different KEK per environment** | Reasonable default between dev/test/staging and production. | KMS identities, policies, key usage, account/project. |
| **Different KEK per tenant** | Multi-customer data or strong isolation requirements. | Tenant mapping, least privilege, and operational cost. |
| **Different signer per environment** | Events, JWTs, release signing, or mTLS. | Trust anchors, issuer/audience, rotation/revocation. |
| **Different CA/trust root per environment** | Prevent test certificates from being trusted in prod. | PKI namespaces, certificate policies, issuance/approval. |
| **Separate KMS account/project/admin** | Strict production requirements. | IAM escalation paths, backup/DR, and admin privilege audits. |
| **Production recovery domain** | RTO/RPO requires decrypting prod data during disasters. | Intentional, tested backup/replication relationships. |

**There is no one-size-fits-all quota of one key per env.** The problem is identifying **paths by which a key in a less-trusted domain could grant access to data/identities in a more sensitive domain**, and blocking them with enforcement mechanisms.

### 3.2. A region or namespace does not automatically create key isolation

Two workloads in different namespaces can still use the same IAM principal or the same KMS key. Two key objects in different regions can be **replicas sharing the same key material** if supported by the provider; different names do not prove independent entropy.

Confirming key separation requires inspecting **origin, canonical key IDs, versions, IAM principals, key policies, grants, key usage, and replication/backup relationships**. For non-exportable keys, you do not export key bytes to “compare keys”; use **authoritative metadata and verified provisioning architecture**.

## 4. Separating key material by key type

### 4.1. DEKs using AES-GCM

A **DEK** is the key that directly encrypts data. Dev and production environments should not share the same plaintext DEK, even when:

- Both use `AES-256-GCM`.
- Both share the variable name `BILLING_DEK`.
- Both share the alias `current-data-key`.
- Test data looks like real data.

If **data-key caching** is used, caches must be separated by cryptographic domain, tenant/purpose, and expiration; never pass a cached DEK from a prod pod to a staging worker. Each DEK has its own usage limit and **nonce uniqueness** requirement; never restart a nonce counter and reuse the same key.

**Using different key material does not automatically fix AEAD bugs.** AES-GCM still requires non-repeating nonces under the same DEK, tag verification, proper AAD, and per-key data-volume limit policies.

### 4.2. KEKs and KMS root/master keys

A **KEK** wraps/unwraps DEKs. If staging and production share a KEK, a staging principal with broad KMS `DecryptDataKey` permission can unwrap production DEKs if it obtains wrapped blobs and lacks blocking context/policies.

Goal-oriented recommendations:

1. Generate KEKs **independently** within separate management domains or approved security boundaries.
2. Grant `GenerateDataKey`, `Wrap`, `DecryptDataKey`, `Unwrap` only to workloads for the right purpose/domain.
3. Do not grant `ChangeKeyPolicy`, `ExportKey`, or `ScheduleDeletion` by default to applications/CI.
4. Separate production **KMS administrators** from permissions to modify test keys.
5. Inspect **provider-native replication**: share key material only across recovery zones within an **approved production domain**, never with staging.
6. Key inventory must record **domain, owner, material origin, key ID/version, predecessor, usage, and dependencies**.

**Key aliases/tags do not replace KMS boundaries.** A KMS policy allowing a dev principal to use a prod key remains a flaw even if the alias says `prod-only`.

### 4.3. Private signing keys and verifier trust

If Payment Service signs events using **Ed25519**, the production private signing key must be separated from staging/dev. Those authorized to generate test data must not be able to produce signatures accepted by the production Ledger as real payment events.

~~~mermaid
flowchart LR
    STAGESIGN["Staging signer S-stage"] --> STAGETRUST["Ledger staging trust registry"]
    PRODSIGN["Production signer S-prod"] --> PRODTRUST["Ledger production trust registry"]
    STAGESIGN -. "MUST BE REJECTED" .-> PRODTRUST
    PRODSIGN -. "NOT AUTOMATICALLY ALLOWED" .-> STAGETRUST
~~~

Verifiers must check:

- **Trusted issuer** and **key ID** from an authenticated registry/JWKS/PKI.
- **Audience, environment, tenant, and purpose**, not just the mathematical signature.
- Proper **algorithm/key usage**; never accept keys self-declared by the request.
- **Revocation and version** at processing time.
- **Event ID and replay/idempotency** for business transactions.

**A public key is not a secret**, but the trust binding between a public key and an environment must be accurate. A staging public key can be public while still **never** serving as a prod trust anchor.

### 4.4. HMAC/JWT signing secrets, PSKs, peppers, and session keys

If an `HS256` JWT signing secret is shared across all environments, tokens issued by dev can authenticate successfully in production if verifiers omit issuer/audience/claims checks. Therefore:

- Use **separate HMAC/PSK secrets** per environment and purpose.
- Bind `iss`, `aud`, expiration, and tenant/workload identity into tokens/protocols and **verify all of them**.
- Do not let staging create production sessions or modify JWT trust configs.
- For **password peppers**, treat them as secrets in a secret manager/KMS under policy; never put production peppers in test logs or fixtures.
- For **session keys**, use standard TLS/AKE; session secrets are derived per session by the protocol, never hard-code a “test-session-key” reused in prod.

If asymmetric JWT signing is used, the **production private signing key** must also be separated from staging, and consumer trust must check the issuer. Switching from HMAC to asymmetric algorithms **does not automatically solve** environment mixing if verifier policies are wrong.

### 4.5. mTLS certificates and PKI roots

- Environments can use **separate CAs or certificate issuance policies/namespaces**.
- Production servers/clients must properly verify **service identity, certificate chain, key usage, and trust domain**.
- If multiple environments share a CA, strict identity namespaces, SAN/SPIFFE IDs, issuance permissions, and verifier restrictions are required.
- Never embed production mTLS private keys in development images for testing.
- Never disable hostname/certificate validation so staging can talk to production KMS.

**mTLS authenticates workloads**; it does not replace authorization per key/tenant. A client with a valid certificate from the **staging environment** should still be denied production Decrypt even if the certificate chain is trusted.

## 5. KMS/HSM: effective isolation architecture

A reference model:

~~~mermaid
flowchart TB
    subgraph NONPROD["Non-production domain"]
      DEV["Dev/test workloads"] --> IDDEV["Non-prod identity"]
      STAGE["Staging workloads"] --> IDSTG["Staging identity"]
      IDDEV --> KMSTEST["KMS test keys"]
      IDSTG --> KMSSTG["KMS staging keys"]
    end
    subgraph PRODUCTION["Production domain"]
      PROD["Production workloads"] --> IDPROD["Production identity"]
      IDPROD --> KMSPROD["KMS prod KEK / Signer"]
      KMSPROD --> AUDITPROD["Independent audit / SOC"]
    end
    IDDEV -. "DENY" .-> KMSPROD
    IDSTG -. "DENY" .-> KMSPROD
    IDPROD -. "DENY by default" .-> KMSSTG
~~~

### 5.1. Layers of defense

| Layer | What to implement | What that layer does **not** replace |
| --- | --- | --- |
| **Cloud account/project** | Separate principals, administrative boundaries, and quotas where appropriate. | Misconfigured IAM policies can still grant cross-account permissions. |
| **Workload identity** | Short-lived identities bound to the right account/namespace/service. | Does not automatically determine whether an end user may read data. |
| **KMS key policy / IAM** | Resource + action + principal + context/conditions where supported. | Does not fix plaintext DEKs leaked inside the app. |
| **HSM key custody** | Non-exportable/secure import, Sign/Unwrap permissions per policy. | Sign/Decrypt APIs can still be abused if callers have overly broad access. |
| **Approved key registry** | Maps logical purpose/env → canonical key ID and metadata. | Registry labels do not replace KMS IAM enforcement. |
| **Data authorization** | Check user/tenant/object before KMS and DB. | Does not replace protecting raw keys in RAM/logs. |
| **Audit & monitoring** | Detect cross-env operations and privileged changes. | Auditing does not automatically block operations in flight. |
| **CI/CD policy** | Explicit promotion without passing secrets across environments. | Does not replace runtime IAM or DR testing. |

### 5.2. KMS key references: different names do not guarantee different keys

Illustrative config example:

~~~properties
# Key references, not raw key material.
dev.billing.kekRef=kms://nonprod/dev/billing/kek
staging.billing.kekRef=kms://nonprod/staging/billing/kek
prod.billing.kekRef=kms://production/billing/kek
~~~

These strings are only **placeholder logical references**, not standard KMS URIs of any provider. In a real system, the registry must store **canonical provider key ID, account/project, key usage, state, owner, and approved environment/domain**; verify them against an authoritative source.

Never let **request bodies, headers, or user-manipulable config variables** freely choose an arbitrary KMS endpoint or key ID. A “prod-looking alias” in a test account must likewise never be treated as a valid production key.

### 5.3. Separating key usage permissions from key administration permissions

A **production application** IAM principal may need `GenerateDataKey`/`DecryptDataKey` on Billing-prod's KEK, but must not call `ScheduleDeletion`, edit grants, or export private signing keys.

A **developer** may create and rotate dev/test keys without permission to alter prod key policies. A **production security approver** may approve rotations without automatically holding permission to decrypt all customer data.

Where an HSM supports quorum/dual control for recovery or key import, the design must use the **product's real enforcement mechanism**. Clicking twice from the same identity does not replace independent approval.

## 6. Key inventory and lineage by environment

To prove key separation, the inventory should track:

| Field | Purpose |
| --- | --- |
| **Key family/ID/version** | Identifies the key and key material generation. |
| **Cryptographic domain** | Defined production, non-prod, staging, or production recovery domain. |
| **Cloud account/project/region** | Where the key is managed; does not by itself prove material isolation. |
| **Owner and purpose** | Who is accountable and what the key is permitted to do. |
| **Algorithm/key usage** | AES-GCM DEK, wrap KEK, Ed25519 Sign, HMAC... |
| **Material origin** | Generated in KMS/HSM, BYOK/import, replicated, or recovery source. |
| **Custody/exportability** | Non-exportable, key import policy, and backup path. |
| **IAM principals / policy version** | Which actors may use and administer the key. |
| **Predecessor/successor** | Key rotation relationship; do not confuse with wrapping relationships. |
| **WRAPS / ENCRYPTS / SIGNS** | Dependency graph to DEKs, datasets, events, artifacts. |
| **Backup/DR dependencies** | Which snapshots require which material versions. |
| **Status/cryptoperiod** | Active, retired, disabled, pending deletion, and timestamps. |

### 6.1. Key names, tags, and aliases are not proof of independence

A key tagged `environment=prod` can still hold imported material previously used in staging. Two key objects with different IDs can **contain identical bytes** if an organization imports the same key into two domains.

For genuine separation:

1. Generate keys **separately** from trusted entropy sources within each domain per policy.
2. Never copy raw secrets/seeds or key backups from prod to non-prod.
3. Control key creation/import/replication permissions so non-prod admins cannot operate on prod material.
4. Inspect canonical identifiers and provider metadata; never grant permissions from tags alone.
5. Track all **replication, BYOK, migration, and secure backup paths** that could carry keys across domains.

**Never export private keys or KEKs to compare whether two environments have identical bytes.** Verify through provenance, provisioning records, provider semantics, and audits.

## 7. Envelope encryption and DEK/KEK separation across environments

A common model:

~~~mermaid
sequenceDiagram
    participant App as Billing production
    participant IAM as Production IAM/KMS policy
    participant KMS as Production KMS
    participant DB as Production DB
    App->>IAM: Production identity + approved keyRef
    IAM->>KMS: GenerateDataKey(KEK-prod, prod context)
    KMS-->>App: Ephemeral DEK + prod wrapped DEK
    Note over App: AES-GCM, fresh nonce, AAD bound to domain/tenant/object
    App->>DB: Ciphertext/tag + nonce + wrapped DEK + keyRef/version
    DB-->>App: Authorized record
    App->>IAM: DecryptDataKey/Unwrap with context
    IAM->>KMS: Only permitted resource/operation
    KMS-->>App: Ephemeral DEK if policy allows
    Note over App: Verify tag before using plaintext
~~~

A separate staging environment must call **staging KMS** and use **staging wrapped DEKs**, never fetching production plaintext DEKs or KEKs for testing.

### 7.1. AAD and encryption context help preserve the domain

Example Billing data AAD:

~~~text
format         = "billing-aead-v1"
securityDomain = "production"
tenant         = "tenant-A"
object         = "invoice-123"
purpose        = "billing-invoice"
~~~

Example KMS encryption context when wrapping a DEK:

~~~text
securityDomain = "production"
tenant         = "tenant-A"
object         = "invoice-123"
purpose        = "billing-dek-wrap-v1"
~~~

**AES-GCM AAD** authenticates metadata alongside ciphertext if the AAD bytes at decryption match those at encryption. **KMS encryption context** can bind wrap/unwrap operations per provider capabilities, and since it may appear in audit logs, it must not be treated as secret.

However, understand its limits:

- **AAD/context does not replace IAM and application authorization.** If the same principal has prod permissions and an attacker controls the context, they can still invoke the wrong operation.
- Binding a **stable domain** into AAD helps detect moving ciphertext between environments of different domains without re-encryption.
- If the goal is **production recovery in production-DR**, the domain in AAD should usually be the **production cryptographic domain**, not necessarily a region or physical cluster name.
- Do not bind a **mutable** attribute like `current` alias or running zone into AAD if migration is expected without re-encryption; changing AAD causes the GCM tag to fail.
- To change domains when bringing data into staging, you must **decrypt under prod authorization → sanitize → re-encrypt under staging keys with staging AAD**, never edit metadata and expect the tag to remain valid.

### 7.2. Storing domain-bound metadata

An illustrative record:

~~~yaml
schemaVersion: "billing-envelope-v1"
cryptographicDomain: "production"
tenantRef: "tenant-A"
objectRef: "invoice-123"
dataAlgorithm: "AES-256-GCM"
kekRef: "kms://production/billing/kek-v4"
keyVersionRef: "provider-or-registry-version"
nonce: "<encoded-nonce>"
ciphertextWithTag: "<encoded-ciphertext-tag>"
wrappedDek: "<encoded-kms-data-key>"
~~~

This dummy data **contains no plaintext keys**. Some providers encode key metadata inside the opaque blob without exposing a material version; follow your actual SDK/format. **Key ID/version, nonce/tag, AAD schema, wrapped DEK, and ciphertext must stay consistent** for recovery or rotation.

### 7.3. What if a prod record is copied into staging?

If staging has no permission to unwrap `KEK-prod` and no plaintext DEK, copying the blob **does not automatically give staging the ability to decrypt it**. That is a useful defensive layer, **not a license to allow the copy**: ciphertext can still leak sensitive metadata, and staging could later be misconfigured with excessive permissions.

Therefore, data governance must still control **data movement**, retention, and purpose; **“cannot decrypt” is not free permission to copy production data into test**.

## 8. Java 17: checking the key domain before encryption/decryption

The following example simulates a **KMS integration path** with independent layers:

- `TrustedRuntime`: supplies **environment, cryptographic domain, and workload identity** attested by the deployment platform (never taken from request bodies or a self-declared `ENV` variable).
- `ApprovedRegistry`: maps domain + purpose to an approved **key reference/canonical key ID/account**.
- `KmsPort`: SDK adapter accessing KMS, fetching authoritative metadata, and generating/unwrapping DEKs. **KMS IAM must still enforce permissions at the real API.**
- `DataAuthorization`: verifies the principal is authorized for the right tenant/object.
- `EnvironmentBoundEnvelopeService`: uses a key object only if it matches domain, canonical identity, account, and usage; applies AES-GCM with AAD containing the stable domain.

> **Scope of this code:** Illustrates the principles of **no hard-coded raw secrets, never trusting clients to pick environments, blocking canonical key mismatches, enforcing app authorization, and using KMS**. This is **not a production SDK**. Only interfaces exist for identity and KMS because semantics/IAM/versioning differ by provider. Never implement these interfaces with a fixed secret in code.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvironmentBoundEnvelopeService {
    private static final String PURPOSE = "billing-invoice";
    private static final String FORMAT = "billing-envelope-v1";
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int KEY_BYTES = 32;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    enum Environment { DEV, TEST, STAGING, PRODUCTION }

    // Identity source must rely on platform attestation/service identity;
    // fields must never be set by the HTTP client.
    record RuntimeIdentity(
            Environment environment,
            String cryptographicDomain,
            String workloadId) {}

    interface TrustedRuntime {
        RuntimeIdentity currentIdentity();
    }

    record ApprovedBinding(
            Environment environment,
            String domain,
            String keyRef,
            String canonicalKeyId,
            String providerAccountId) {}

    interface ApprovedRegistry {
        ApprovedBinding activeKey(
                Environment environment, String purpose);

        ApprovedBinding approvedForDecrypt(
                Environment environment, String domain, String keyRef);
    }

    record ProviderKeyMetadata(
            String canonicalKeyId,
            String providerAccountId,
            String algorithm,
            boolean enabled,
            boolean canGenerateDataKey,
            boolean canUnwrapDataKey) {}

    record DataKey(
            byte[] plaintextDek,
            byte[] wrappedDek,
            String keyRef) {}

    interface KmsPort {
        ProviderKeyMetadata describeKey(String keyRef)
                throws Exception;

        DataKey generateDataKey(
                String keyRef, Map<String, String> context)
                throws Exception;

        byte[] unwrapDataKey(
                String keyRef, byte[] wrappedDek,
                Map<String, String> context) throws Exception;
    }

    interface DataAuthorization {
        // Principal + object/tenant permissions must be based on
        // an authenticated session/workload identity.
        void requireAllowed(String workloadId, String tenant,
                            String objectId, String operation);
    }

    // A record holding byte[] is not deeply immutable:
    // production must defensively copy across every trust boundary.
    record EncryptedRecord(
            String domain, String tenant, String objectId,
            String keyRef, byte[] wrappedDek, byte[] nonce,
            byte[] ciphertextWithTag) {}

    private final TrustedRuntime runtime;
    private final ApprovedRegistry registry;
    private final KmsPort kms;
    private final DataAuthorization authorization;

    public EnvironmentBoundEnvelopeService(
            TrustedRuntime runtime, ApprovedRegistry registry,
            KmsPort kms, DataAuthorization authorization) {
        this.runtime = Objects.requireNonNull(runtime);
        this.registry = Objects.requireNonNull(registry);
        this.kms = Objects.requireNonNull(kms);
        this.authorization = Objects.requireNonNull(authorization);
    }

    private RuntimeIdentity trustedIdentity() {
        RuntimeIdentity id = runtime.currentIdentity();
        if (id == null || id.environment() == null
                || id.cryptographicDomain() == null
                || id.cryptographicDomain().isBlank()
                || id.workloadId() == null
                || id.workloadId().isBlank()) {
            throw new SecurityException("Missing trusted workload identity");
        }
        return id;
    }

    private void verifyBinding(
            RuntimeIdentity id, ApprovedBinding binding,
            boolean forEncrypt) throws Exception {
        if (binding == null
                || binding.environment() != id.environment()
                || !Objects.equals(binding.domain(),
                                   id.cryptographicDomain())
                || binding.keyRef() == null || binding.keyRef().isBlank()
                || binding.canonicalKeyId() == null
                || binding.providerAccountId() == null) {
            throw new SecurityException("Unapproved environment key");
        }

        // Cross-check canonical identity/account returned by the provider,
        // not merely checking an alias or self-declared env tag.
        ProviderKeyMetadata meta = kms.describeKey(binding.keyRef());
        if (meta == null || !meta.enabled()
                || !binding.canonicalKeyId().equals(
                        meta.canonicalKeyId())
                || !binding.providerAccountId().equals(
                        meta.providerAccountId())
                || !"AES-256".equals(meta.algorithm())
                || (forEncrypt && !meta.canGenerateDataKey())
                || (!forEncrypt && !meta.canUnwrapDataKey())) {
            throw new SecurityException("KMS key metadata mismatch");
        }
    }

    private static Map<String, String> context(
            String domain, String tenant, String objectId) {
        return Map.of(
                "domain", domain,
                "tenant", tenant,
                "object", objectId,
                "purpose", PURPOSE);
    }

    private static byte[] aad(
            String domain, String tenant, String objectId)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        // Domain here must stay stable across regions/DR belonging
        // to the same production domain per the approved design.
        for (String field : new String[] {
                FORMAT, domain, PURPOSE, tenant, objectId }) {
            byte[] b = field.getBytes(StandardCharsets.UTF_8);
            out.writeInt(b.length);
            out.write(b);
        }
        out.flush();
        return buffer.toByteArray();
    }

    public EncryptedRecord encrypt(
            String tenant, String objectId, byte[] plaintext)
            throws Exception {
        Objects.requireNonNull(plaintext);
        if (tenant == null || tenant.isBlank()
                || objectId == null || objectId.isBlank()) {
            throw new SecurityException("Invalid object reference");
        }

        RuntimeIdentity id = trustedIdentity();
        authorization.requireAllowed(
                id.workloadId(), tenant, objectId, "ENCRYPT");
        ApprovedBinding binding = registry.activeKey(
                id.environment(), PURPOSE);
        verifyBinding(id, binding, true);

        DataKey generated = kms.generateDataKey(
                binding.keyRef(),
                context(id.cryptographicDomain(), tenant, objectId));
        byte[] dek = generated == null ? null : generated.plaintextDek();

        try {
            if (dek == null || dek.length != KEY_BYTES
                    || generated.wrappedDek() == null
                    || generated.wrappedDek().length == 0
                    || !binding.keyRef().equals(generated.keyRef())) {
                throw new SecurityException("Invalid KMS data key");
            }

            // Fresh DEK per object encryption in this demo;
            // the provider/adapter must genuinely guarantee this.
            byte[] nonce = new byte[NONCE_BYTES];
            RANDOM.nextBytes(nonce);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(
                    id.cryptographicDomain(), tenant, objectId));
            byte[] ciphertextWithTag = cipher.doFinal(plaintext);

            return new EncryptedRecord(
                    id.cryptographicDomain(), tenant, objectId,
                    binding.keyRef(), generated.wrappedDek().clone(),
                    nonce, ciphertextWithTag);
        } finally {
            // Reduce key retention time in this array; JVM/provider
            // may retain copies that cannot be erased absolutely.
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public byte[] decrypt(
            String tenant, String objectId, EncryptedRecord record)
            throws Exception {
        Objects.requireNonNull(record);
        RuntimeIdentity id = trustedIdentity();
        authorization.requireAllowed(
                id.workloadId(), tenant, objectId, "DECRYPT");

        if (tenant == null || tenant.isBlank()
                || objectId == null || objectId.isBlank()
                || !id.cryptographicDomain().equals(record.domain())
                || !tenant.equals(record.tenant())
                || !objectId.equals(record.objectId())
                || record.keyRef() == null
                || record.wrappedDek() == null
                || record.wrappedDek().length == 0
                || record.nonce() == null
                || record.nonce().length != NONCE_BYTES
                || record.ciphertextWithTag() == null
                || record.ciphertextWithTag().length < TAG_BITS / 8) {
            throw new SecurityException("Wrong data domain or format");
        }

        // Registry allows older valid predecessors/versions within
        // the same domain without ever falling back to a prod key.
        ApprovedBinding binding = registry.approvedForDecrypt(
                id.environment(), id.cryptographicDomain(),
                record.keyRef());
        verifyBinding(id, binding, false);
        if (!record.keyRef().equals(binding.keyRef())) {
            throw new SecurityException("Key reference mismatch");
        }

        byte[] dek = kms.unwrapDataKey(
                binding.keyRef(), record.wrappedDek(),
                context(id.cryptographicDomain(), tenant, objectId));
        try {
            if (dek == null || dek.length != KEY_BYTES) {
                throw new SecurityException("Invalid unwrapped DEK");
            }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, record.nonce()));
            cipher.updateAAD(aad(
                    id.cryptographicDomain(), tenant, objectId));
            // doFinal must verify the tag before returning plaintext.
            return cipher.doFinal(record.ciphertextWithTag());
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }
}
~~~

### 8.1. What does the code protect?

1. **No hard-coded raw keys:** the application holds no fixed DEK/KEK/private key.
2. **No client-chosen environments:** `TrustedRuntime` is a **platform-verified identity source**, never read from URLs/headers or caller-supplied `ENV=production`.
3. **Authoritative key registry:** active key references and Decrypt-eligible predecessors come from server-side policy.
4. **Canonical KMS validation:** verifies key ID/account/algorithm/usage/enablement from the provider, not just alias/tag.
5. **IAM enforced at KMS:** the application cannot grant itself access by altering Java variables; SDK/KMS must reject unauthorized service identities.
6. **Application authorization:** the workload must still be authorized for the tenant/object **before** calling KMS.
7. **Domain-bound context and AAD:** production ciphertext is bound to a **stable production domain**, preventing trivial cross-environment decryption in staging.
8. **Fail closed:** wrong key reference/metadata/tenant/domain, bad GCM tag, IAM AccessDenied, or KMS errors never fall back to hard-coded secrets.
9. **Key hygiene:** plaintext DEKs live briefly in RAM, are never logged, and arrays are zeroized after operations.
10. **Policy-governed old-key reads:** migrations/rotations can still read legacy ciphertext using **approved predecessors**, rather than accepting arbitrary KEKs.

### 8.2. Why the code is **not** enough for production

- `TrustedRuntime` must be backed by **trusted service identity/attestation or a reliable platform mechanism**. A `System.getenv("ENV")` can be misconfigured and is not proof against an attacker.
- `ApprovedRegistry` needs **integrity, access control, a source of truth, and versioning**, with policy modification rights separated from non-prod developers.
- `KmsPort` must use the provider SDK and verify the KMS endpoint, IAM auth, key metadata, and encryption context semantics. Not every provider returns `keyRef`/`algorithm` exactly as in this illustrative interface.
- The string `AES-256` is an **assumed contract value** between adapter and app; real KMS metadata may use different names/types that must be mapped accurately.
- If records use **material versions** or provider-specific formats, the exact key version must be stored/read; never rely on a `current alias` instead of history.
- `DataAuthorization` does not know the end user from a workload ID alone; a **real implementation** needs user/session/tenant permissions verified at the API layer.
- `record` types containing `byte[]` are **not deeply immutable**. Defensive copies, input size limits, transactions, and safe persistence are needed.
- `Arrays.fill` does not guarantee clearing all copies of plaintext DEKs inside JCE/JVM or crash dumps.
- A random 96-bit nonce is an appropriate illustration when **KMS generates a fresh DEK for every encryption**. When caching/reusing DEKs, **nonce uniqueness and key usage budgets** must be managed.
- Missing rate limiting, retry/backoff, timeouts, circuit breakers, DR/key inventory integration, audit pipelines, and complete unit/integration tests.
- **Do not run or mock KMS with fake production credentials** to test the demo; the goal is to see where domain enforcement must sit, not to claim the code is a production protocol.

## 9. IAM policies and operational permissions by environment

A design must guarantee two independent properties:

1. **Dev/staging identities cannot call `Decrypt`, `Unwrap`, or `Sign` on production keys.**
2. **Production data/applications do not trust tokens, signatures, or key material issued from non-prod**, even if an attacker has physical access to non-prod keys.

### 9.1. Example permission matrix

| Principal | Non-prod keys | Production keys | Prod admin actions |
| --- | --- | --- | --- |
| **developer-dev** | Allowed for experimentation per policy. | **Deny**. | **Deny**. |
| **test-runner** | Allowed for test keys on synthetic data. | **Deny**. | **Deny**. |
| **staging-service** | Only staging keys / approved usage. | **Deny** by default. | **Deny**. |
| **production-billing** | Not needed by default. | GenerateDataKey/DecryptDataKey on Billing KEK only. | **Deny** Delete/ChangePolicy/Export. |
| **production-payment** | Not needed by default. | Sign on Payment signing key only. | **Deny** KeyDeletion/Export. |
| **production-security-operator** | Separate assignment. | Approved key lifecycle administration. | Strictly within scope and workflow. |
| **DR-recovery-workload** | Not by default. | Recovery permissions **scoped to production domain** during incidents. | Not unlimited. |
| **auditor/SOC** | Read filtered audit logs per permissions. | Read filtered audit logs per permissions. | No permission to use raw keys/Sign/Decrypt. |

**Denies must be enforced via real policies**, not merely drawn in a table cell. A principal with permission to **create grants, assume roles, edit IAM policies, or alter key policies** can still escalate privileges indirectly; reviews must evaluate **escalation paths**, not only direct crypto APIs.

### 9.2. CI/CD OIDC and environment promotion

Deployment pipelines commonly use **OIDC/federated workload identity** or an equivalent system to obtain short-lived credentials. However:

- Production roles must be constrained by **repo, branch/tag, workflow/job, protected environment, or provenance** as supported by the platform.
- PRs from untrusted forks must never receive tokens capable of calling production KMS.
- Test pipelines must never print secrets or copy KMS responses into build artifacts.
- Promotion must advance **approved code and configuration**, **never copying raw key material** from staging to prod.
- When deploying to prod, the runtime must use the **production service account** and production registry.
- A staging job **must not self-select `env=prod`** and be issued a production role solely because of that parameter.
- Changes to deployment/assume-role permissions require independent review; audit failed credential issuance attempts as well.

**Even when a service runs the exact same binary in staging and production, it is safer when given environment-specific identities/key references**, rather than bundling both secrets into one image and toggling with a flag.

### 9.3. Secret managers and environment variables

A secret manager may use KMS to protect secrets at rest, but **the same secret value** stored under two names in dev and prod is still a **shared secret**. Separating folders/paths in a secret manager is insufficient if the underlying value, policy, or read permissions overlap.

Environment variables are merely a **configuration delivery mechanism**, never proof of a security domain. Do not dump all of `System.getenv()` on startup; never bake raw KEKs/DEKs/private keys into images, Dockerfiles, Helm charts, or logs.

## 10. Provisioning environments via Infrastructure as Code

### 10.1. What policy-as-code should check

An IaC linter/reviewer can catch:

- Dev/staging roles granted `kms:Decrypt`, `kms:Sign`, or `kms:CreateGrant` on production keys.
- Production key policies containing `Principal=*` or unjustifiably broad scopes.
- KMS grants/provisioning marked `env=dev` while targeting a prod resource account.
- Container specs injecting prod secrets into test runners.
- Tags and canonical key IDs diverging from the approved registry.
- Shared recovery passwords/seeds or imported key material duplicated across environments.
- Staging JWKS URLs pointing to the prod issuer, or production verifiers trusting staging signing keys.
- Backup restore jobs authorized to decrypt prod and export plaintext into a test bucket.
- Application code falling back to a hard-coded default key when KMS errors occur.

**Policy-as-code does not replace runtime checks.** IAM and KMS must enforce denials directly; scanners/linters cannot see every assume-role chain or post-deploy permission grant.

### 10.2. Reference-oriented deployment configuration

~~~yaml
# Illustration: config holds key references, NEVER raw keys.
application: "billing-service"
deploymentEnvironment: "staging"
cryptographicDomain: "staging"
crypto:
  purpose: "billing-invoice"
  keyRegistryRef: "registry://nonprod/staging/billing"
  allowedKmsAccountRef: "nonprod-staging-account"
  envelopeSchema: "billing-envelope-v1"
~~~

Such a configuration file helps operators inspect mappings, yet **does not hold independent authority** to decide which keys an application may use. `allowedKmsAccountRef` and the domain must be verified against **trusted platform identity and an authoritative registry**, while enforced by KMS IAM.

**Never store raw cloud credentials or DEKs/KEKs** in YAML, even in private repositories.

## 11. Production data in staging: where key isolation often breaks

Sometimes a production bug needs to be reproduced in staging. Moving a **production database snapshot** into staging can bring along ciphertext, wrapped DEKs, PII, and tenant metadata.

### 11.1. Default rules

**Never grant staging access to production KEKs/DEKs just to read that snapshot.** Safer options, depending on data classification and policy, include:

1. Use **synthetic data/test fixtures** to reproduce the bug.
2. Extract only the **minimum approved subset** of data and sanitize it via an audited workflow.
3. If data transfer is mandatory, execute it inside the **controlled production domain**: decrypt under authorization, sanitize/mask/tokenize appropriately, verify output quality, and **re-encrypt with independent staging DEKs/KEKs**.
4. Never send raw production keys, KMS credentials, or recovery shares to staging.
5. Audit **data origin, approvals, record set, purpose, retention period, and recipients**.
6. Verify staging cannot call production KMS, even after migration jobs run.
7. Purge test data per retention and protect fields that remain re-identifiable.

**Pseudonymization/tokenization does not automatically render data harmless.** If identities or sensitive attributes can still be linked, corresponding protections must apply.

### 11.2. Why not simply “re-wrap the production DEK under the staging KEK”?

If you **keep the production DEK** and only re-wrap it under a staging KEK, staging can decrypt **every ciphertext previously protected by that DEK** if it obtains the corresponding data. This causes the **exact same raw DEK** to exist across two security domains.

If the goal is **true key material separation**, you must **generate a new staging DEK and re-encrypt the approved data**, after handling privacy requirements. Re-wrapping fits migrations/DR **within or between domains approved under the threat model**, not moving production data into a lower-trust environment by default.

### 11.3. Ensuring restores do not re-enable production trust

A snapshot may also contain:

- Production key references and wrapped DEKs.
- Old IAM roles/policies/secret manager paths.
- JWT issuer/JWKS settings and test or production private keys.
- Revoked trust stores/certificate mappings.
- Database rows holding customer data.

When restoring into staging, **strip/override inappropriate permission and trust configurations**, and reconcile against current revocation state. Never let an old backup re-enable a revoked public key or production service account in another environment.

## 12. Production DR: an intentional exception, not staging

A subtle point: **production DR does not necessarily require key material completely independent from production primary**. If DR must recover production ciphertext without re-encrypting everything, it needs a **valid unwrap/restore path** for production DEKs.

Several strategies exist depending on provider:

| DR strategy | Approach | Risks / checks needed |
| --- | --- | --- |
| **Provider-managed multi-region key/replica** | Shared or provider-linked material across production regions. | Replica governance, IAM, revocation propagation, failure domains. |
| **Secure HSM backup/restore** | Key material restored via native/quorum mechanisms without raw export to apps. | Protecting recovery tokens, independent backups, restore testing. |
| **Re-wrap DEK to DR KEK** | Additional wrapped DEK under a KEK in the approved recovery region. | Same DEK has multiple wrapping paths; audits and crypto-shredding must cover all. |
| **Re-encrypt in DR with another DEK** | Stronger material separation, but changes ciphertext. | Migration cost, snapshot consistency, and RPO/RTO. |
| **Key recovery from secure escrow** | Specialized recovery option managed separately. | Quorum, access control, tamper evidence, key destruction. |

**Common thread:** DR is **part of the equivalently governed production security domain**, not a test account calling production KMS at will. Material-sharing decisions for DR must be explicitly approved and documented in the **key inventory, backup catalog, RPO/RTO, and runbooks**.

### 12.1. RPO/RTO and key-version coverage

A data snapshot holding a **wrapped DEK under KEK v4**, when DR only holds v3 material, may fail to decrypt. Conversely, an older snapshot using v3 still needs a recovery path per retention even after production's active key moves to v4.

Drills should verify:

1. Data snapshots and key metadata align at compatible recovery points.
2. Wrapped DEKs, encryption context, AAD, and nonces/tags are complete and valid.
3. DR IAM/identities possess only approved permissions.
4. Keys/trust revoked in the present are not resurrected from old snapshots.
5. Representative records decrypt and pass AEAD tag verification.
6. Upon DR completion, temporary sessions/grants are revoked per policy.

**KMS replication is not automatically a backup against accidental deletion**: deletions or policy changes can propagate across replicas depending on the product. Evaluate **failure domains and recovery options**.

## 13. Key rotation with separated environments

### 13.1. Independent rotation per domain

A rollout plan may let staging test **KEK v2 → v3**, validate migration, and then propose a separate plan for production. However, **never promote staging KEK v3 to become production KEK v3**; only **the procedure and lessons learned** move to production.

~~~text
Staging:
  KEK-stage-v2 -> KEK-stage-v3
  DEK-stage-* -> wrapped under stage-v3
  staging ciphertext -> kept unchanged if re-wrap only

Production:
  KEK-prod-v7 -> KEK-prod-v8
  DEK-prod-* -> wrapped under prod-v8
  production ciphertext -> handled per production policy
~~~

**Version numbers do not need to match.** Each domain maintains its own cryptoperiod, owner, audit, and dependency graph.

### 13.2. Re-wrapping is not rotating DEKs

- **KEK rotation** replaces the key protecting DEKs.
- **DEK re-wrapping** keeps the same DEK while updating the wrapped blob under a new KEK.
- **DEK rotation** generates a new DEK; old data requires a **re-encryption** plan to migrate protection to the new DEK.
- If a DEK leaked from staging/prod, re-wrapping it under another KEK **does not restore confidentiality to old ciphertext**.
- If a production signing private key leaked, you must **rotate the signer and update verifier trust**, not merely swap a key alias.

Do not blindly apply one identical rotation procedure to **AES DEKs, KMS KEKs, Ed25519 private signers, HMAC secrets, and mTLS credentials**. Each has distinct consumers, usages, and failure modes.

### 13.3. Read compatibility must not open cross-env doors

When production rotates KEK v7 → v8, production apps may still need to read older v7 data under policy while new writes use v8.

This **does not mean staging apps may read v7**. A registry may grant production **approved predecessors**, strictly within the **same cryptographic domain**, with KMS execution permissions still scoped to the right principal.

## 14. What if key reuse between staging and prod is discovered?

This is an incident requiring triage, not mere “config cleanup.” Suppose a DEK or private signing key was accidentally used in both staging and production.

~~~mermaid
flowchart TD
    FIND["Detect cross-env key reuse"] --> SCOPE["Verify key type, material origin, where used, timeframe"]
    SCOPE --> CONTAIN["Block new issuance and revoke flawed permissions"]
    CONTAIN --> DATA{"Could secret/key material have leaked in non-prod?"}
    DATA -->|Yes| ROTATE["Evaluate rotating DEK/KEK/Signer/PSK by type"]
    DATA -->|Unclear| INVEST["Investigate KMS audits, artifacts, credentials, logs"]
    INVEST --> ROTATE
    ROTATE --> MIGRATE["Execute appropriate rewrap/re-encrypt/trust update migration"]
    MIGRATE --> VERIFY["Verify IAM, data, signatures, backups, negative tests"]
    VERIFY --> REVIEW["Postmortem and eliminate shared-key paths"]
~~~

### 14.1. Response matrix

| Finding | Required action | What is insufficient |
| --- | --- | --- |
| **Same raw DEK in dev/prod** | Scope affected data, issue new DEKs, re-encrypt as needed; check cipher/nonce usage. | Renaming an env variable while keeping old ciphertext. |
| **Shared KEK material** | Provision independent KEKs, inspect wrapped DEKs and unwrap permissions; assess DEK exposure. | Only renaming an alias or re-wrapping if DEKs are already compromised. |
| **Shared private signing key** | Generate a new prod signer in KMS/HSM, update trust, and audit issued signatures. | Only deleting the private key in staging. |
| **Identical HMAC/PSK** | Rotate secret, bound token/session acceptance, and check issuer/audience. | Keeping prod verifiers accepting the old secret indefinitely. |
| **Dev KMS IAM can use prod key** | Revoke IAM/grants/sessions; investigate Sign/Decrypt usage and material exposure. | Assuming zero risk because the key is non-exportable. |
| **Staging public key in prod trust registry** | Remove/fix binding per current policy, audit verified events, enforce anti-rollback. | Only changing `kid` while leaving old trust state active. |
| **Production ciphertext in staging** | Assess data governance, wrapped DEK/context, and decryption capability; quarantine copies. | Assuming ciphertext is always harmless. |
| **Intentional DR shared key** | Confirm DR belongs to prod trust domain with approval, full audits/quorum. | Treating all replication like a staging-prod breach. |

### 14.2. You cannot “make recipients unsee a key”

If a raw DEK/KEK/private key was copied into an environment readable by others, revoking access afterward **does not erase already-copied material**. You must evaluate **new keys, historical data/signatures, logs/artifacts/backups, plaintext exposure scope, and likely access**.

**Even a single unauthorized Sign/Decrypt call** must be investigated even if the key is **non-exportable**. API usage permission alone can be enough to forge signatures or unwrap plaintext DEKs.

### 14.3. Preserving recoverability after an incident

When rotating/disabling after compromise, avoid destroying a production KEK while **backups or encrypted records** still depend on it. Response must balance **containment** and **availability**, approved by Security/data owners/incident command.

After recovery, reconcile **active keys, old-key read policies, revocations, IAM, data inventory, log retention, and key destruction evidence**.

## 15. Testing environment key separation

A test checking “dev has a different key ID than prod” **is insufficient**. You must test **denial behavior**.

| Test case | Expected secure outcome |
| --- | --- |
| **Dev principal calls production KMS Decrypt** | KMS/IAM denies independently of application config. |
| **Staging principal calls prod Sign** | Denied permission to sign with prod signer. |
| **Prod JWT verifier receives token signed by dev issuer** | Rejected on issuer/audience/key trust. |
| **Prod Ledger verifies event with staging public key** | Rejected even if mathematically valid under staging key. |
| **Dev role edits prod key policy/grant** | IAM/administrative boundary denies. |
| **Client sends `env=prod` in request** | Does not alter trusted runtime environment or KMS principal. |
| **Staging app points config to prod key alias** | Provider resource/key binding check and IAM reject it. |
| **Key tag modified to `env=prod`** | Does not alter canonical resource/approval/IAM. |
| **Prod ciphertext submitted to staging** | Authorization/domain/context or unwrap fails; no plaintext returned. |
| **GCM AAD domain altered** | Tag verification fails; error is not swallowed. |
| **Wrong tenant used with key inside prod** | App authorization/KMS context denies per capability. |
| **KMS AccessDenied or timeout** | No fallback to a hard-coded shared secret. |
| **Disabled/revoked key** | No new encryption/signatures created outside policy. |
| **Prod new writes during rotation** | Only new active KEK used; legacy data retains domain-scoped read compatibility. |
| **Staging data migration** | Data approval/sanitization, new DEKs, and independent staging KEK. |
| **Production DR restore** | Decrypts authorized data, restricted DR permissions, current revocations not rolled back. |
| **CI job from untrusted fork** | Receives no credentials able to call prod KMS. |
| **Audit access** | Dev cannot read prod key material or sensitive prod audits. |
| **KMS response/log scan** | No raw DEKs/KEKs/private keys, tokens, or secrets in logs. |
| **Deployment rollback** | Does not re-open compromised trust/key versions. |

### 15.1. Testing runtime and real provider IAM

Unit tests on Java policy gates catch application misconfigurations. However, you need **integration tests or controlled policy checks** with **real dev/staging principals** to verify that provider KMS **rejects** production operations.

**Do not use production data/keys in unauthorized tests.** Negative permission tests should target appropriately scoped test keys or approved IAM validation tools, avoiding unintended production audits or out-of-scope operations.

### 15.2. Distinguishing unit tests from cryptographic test data

A **fixed test vector** verifying AES/HMAC/Ed25519 implementations is valid in unit tests **provided it is strictly a test-only key, never used in production**, and never shipped as a fallback.

For environment isolation integration tests, what matters is **two domains having distinct identities/key policies**, not reusing one fixed key under renamed `dev` and `prod` labels.

## 16. Auditing, metrics, and enforcement evidence

To investigate cross-env access, both **provider KMS** and **application** audits are needed.

### 16.1. Filtered event sample

~~~json
{
  "eventType": "ENVIRONMENT_KEY_USE",
  "runtimeDomain": "staging",
  "workloadRef": "billing-staging",
  "requestedKeyRef": "billing-production-kek",
  "resolvedProviderAccountRef": "production-account",
  "operation": "DECRYPT_DATA_KEY",
  "outcome": "DENIED",
  "reasonCode": "ENVIRONMENT_KEY_MISMATCH",
  "policyVersion": "key-use-policy-v4",
  "correlationId": "opaque-request-id"
}
~~~

**This is an illustrative event, not a real log.** `KeyRef`, `accountRef`, and `workloadRef` are metadata requiring read-access controls. Never log raw DEKs/KEKs, private keys, seeds, large wrapped key blobs, tokens, plaintext, or unfiltered KMS responses.

### 16.2. Metrics and alerts

- Count of **non-prod principals invoking production key resources**.
- Changes to **key policies, IAM grants, and assume-role trust** affecting production.
- Rate of KMS `AccessDenied` after deployment/rotation.
- **Production signer** invoked from a workload or workflow outside the allowlist.
- Issuer/JWKS trust changes enabling **staging public keys** in prod.
- Data restorations or exports involving **production ciphertext into non-prod**.
- Share of new writes still using a **retired KEK** per domain.
- Backup/DR restore failures caused by missing key versions or context.
- Keys with matching **provenance/import source** across domains forbidden to share.
- Every use of **break-glass** cross-domain access and its subsequent revocation.

**Alerts do not automatically prove malice**: an approved DR drill can legitimately exercise special permissions. Audits should attach **incident/change ID, approval, and scope** for accurate triage.

## 17. Real-world scenario: Billing, Payment, and Ledger

Suppose a platform has three services:

- **Billing Service:** encrypts invoices with AES-256-GCM; DEKs are generated by KMS and wrapped under a domain KEK.
- **Payment Service:** signs payment events using an Ed25519 private key in KMS/HSM.
- **Ledger Service:** verifies signatures with public keys from a trust registry and enforces transaction authorization.

### 17.1. Flawed design

~~~text
Shared config repository:
  billing.aesKey = ONE-STATIC-KEY-FOR-DEV-STAGING-PROD
  payment.signingPrivatePem = SAME-FILE-IN-ALL-IMAGES
  ledger.jwksUrl = https://test-key-registry.example/keys

CI:
  test-runner can assume production-kms-admin-role
  staging restores prod DB snapshot as-is
~~~

All strings are **dummy placeholders for illustration**, not real secrets or endpoints.

Compounding failures:

1. Dev leaks the static AES key → attacker can decrypt production ciphertext encrypted with the same DEK.
2. Staging signer private key leaks → production Ledger can accept forged events if trust is misconfigured.
3. Non-prod CI role can modify or call production KMS.
4. Real data in staging can be read by personnel with non-prod permissions.
5. During an incident, it is impossible to tell which environment issued a signature or rotated a secret.

### 17.2. Improved architecture

1. Billing-dev and Billing-staging use **independent KEKs/DEKs**; production uses the production key family.
2. Production KMS accepts only **production workload identities** for permitted operations.
3. Production databases store ciphertext/wrapped DEKs with AAD/context bound to the **production cryptographic domain, tenant, and object**.
4. Production Payment signers never export private keys from KMS/HSM; stage/dev have independent signer keys.
5. Production Ledger trusts only the **production issuer and public-key registry** per policy; staging keys are rejected.
6. CI/CD promotion moves approved code/config without copying raw secrets or production credentials into tests.
7. Staging uses **synthetic data**, or an approved sanitization pipeline that **re-encrypts under staging DEKs**.
8. Production DR maintains key/data recovery via provider-native mechanisms and quorum **inside the production domain**.
9. Key inventory tracks accounts, domains, owners, key versions, successors, and WRAPS/ENCRYPTS/SIGNS dependencies.
10. Auditors/SOC monitor cross-domain AccessDenied events and policy changes without logging secrets.

### 17.3. Rollout when an old production key is shared

Once key sharing is discovered, merely “renaming an alias” is insufficient:

- Security classifies which raw keys/credentials were exposed and who had access.
- Revoke non-prod permissions to use production keys; eliminate shared-key distribution paths.
- Provision domain-specific successor keys and verify owners/usage/IAM.
- For an **exposed DEK**, evaluate **re-encrypting data**. For **KEK compromise**, inspect wrapped DEKs and dependent datasets. For a **signing key**, update both the signer and verifier trust.
- Migrate data/workloads in batches while preserving consistency/CAS and policy-governed historical reads.
- Reconcile logs, archives, snapshots, and DR without deleting KEKs still needed to recover ciphertext.
- Run dev→prod and staging→prod negative tests; close the incident only after residual risk is assessed.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only renaming `dev-kek` to `prod-kek` | Underlying material or policies remain shared. | Generate independent keys and verify canonical IDs/provenance. |
| Sharing one HMAC/JWT secret across all envs | Test tokens validate in prod. | Separate secrets, issuers, audiences, and trust. |
| Sharing private signer between staging and prod | Staging can sign as production. | Dedicated signers and dedicated verifier trust policies. |
| Granting `kms:*` to CI runners | Runners can Decrypt/Sign/Delete in production. | Scoped OIDC roles, identities, and key policies. |
| Trusting `ENV=prod` from user requests | Clients choose a higher-privilege KMS domain. | Trusted runtime identity and IAM at KMS. |
| Relying solely on `env=prod` tag | Tags can be edited or unenforced by policy. | Canonical key/resource/account binding and KMS enforcement. |
| Importing identical key bytes into two KMS objects | Two IDs still hold one shared secret. | Independent key generation/provenance; audit import paths. |
| Assuming different regions mean independent material | Replicated keys can share material per provider. | Verify replication semantics and trust domains. |
| Copying production DB snapshots into staging | Leaks ciphertext/PII and potentially keys/credentials. | Synthetic/sanitized data re-encrypted under staging keys. |
| Re-wrapping production DEKs under staging KEKs | Same raw DEK exists in two domains. | Generate fresh staging DEKs and re-encrypt for true domain transfer. |
| Shipping `prodKeyRef` in staging image as fallback | Misconfiguration or attack pivots KMS calls. | Approved registry + IAM deny, zero fallback. |
| Caching plaintext DEKs across environments | Keys leak in non-prod RAM/caches. | Separate caches, TTL/usage limits, wipe and audit per policy. |
| Reading key IDs from unauthenticated request bodies | Callers pick keys of another tenant/environment. | Server-side mapping and authorization. |
| Failing to separate prod key admins from developers | Devs can grant themselves prod access despite app denials. | Separation of duties and IAM escalation review. |
| Testing staging-signed JWTs against prod APIs | Accidentally mixes trust and acceptance rules. | Isolated test environments and negative validation. |
| Using a test CA trusted by all production clients | Test certs can spoof prod workloads. | Separate CAs/policy namespaces and service identity restrictions. |
| Ignoring AES-GCM nonces/tags during migration | Information leakage or loss of integrity. | Proper AEAD, stable AAD, and tag verification. |
| Restoring old IAM/trust backups into prod | Re-enables revoked keys/roles. | Reconcile against current security state. |
| Treating DR like a staging environment | Breaks recovery paths or exposes production secrets in labs. | Clearly define the production DR trust domain. |
| Deleting old KEKs before dependency scans | Permanently loses ability to decrypt ciphertext/archives. | Inventory, retention checks, and DR drills before destruction. |
| Logging raw keys to compare environments | Secrets leak through logs/CI/APM. | Provenance, canonical metadata, secret-free audits. |
| Skipping tests for operations that must fail | An IAM misconfiguration persists undetected. | Negative integration tests and policy reviews. |
| Rotating the KEK while leaving exposed DEKs unchanged | Old ciphertext remains decryptable. | Evaluate DEK rotation/re-encryption. |
| Protecting keys without checking user tenants | Cross-tenant data exposure inside the same prod env. | KMS IAM + application authorization + context/AAD. |

## 19. Key separation design checklist

1. **Environment model:** Are deployment environment, security domain, and tenant boundary clearly distinguished?
2. **Key inventory:** Do key objects/versions record domain, account, owner, purpose, and material origin metadata?
3. **Key material:** Do dev/test/staging genuinely use key bytes independent from production?
4. **KMS/HSM:** Are production key custody, IAM, grants, and admin roles separated from non-prod?
5. **Identity:** Do workloads obtain platform-verified identities rather than self-declared requests/env vars?
6. **Registry:** Do key references come from an approved source of truth cross-checked against canonical IDs and accounts?
7. **DEK/KEK:** Are DEKs and KEKs separated by domain/purpose with accurate encryption context?
8. **AEAD:** Are AES-GCM nonces/tags and domain/tenant/object AAD applied cleanly without depending on mutable fields?
9. **Signing keys:** Are production private signers absent from staging/dev, and do verifier trusts reject test keys?
10. **HMAC/PSK:** Are secrets and issuer/audience/token acceptance policies separated by environment?
11. **mTLS/PKI:** Does production check service identity/trust root/CA policy without trusting test certs?
12. **IAM policy:** Are dev/staging directly denied when calling production KMS? Have `AssumeRole` and `CreateGrant` permissions been reviewed?
13. **CI/CD:** Do non-prod runners lack production credentials/roles, and does promotion avoid copying secrets?
14. **Config:** Do apps avoid hard-coding key material or fallback keys, treating key references as protected metadata?
15. **Staging data:** Are synthetic/sanitized datasets re-encrypted under staging DEKs when valid transfers occur?
16. **DR:** Is production-DR explicitly defined as the same recovery domain or an approved domain protected per RPO/RTO?
17. **Version/rotation:** Does each domain have its own key successors, domain-scoped read compatibility, and avoid substituting `current` for history?
18. **Revocation:** Can a compromised dev key be revoked without impacting production?
19. **Backup/destruction:** Are snapshots, archives, wrapped DEKs, and key versions reconciled before destruction?
20. **Audit:** Are cross-env Sign/Decrypt/Grant attempts alerted without logging raw keys/credentials?
21. **Testing:** Have deny tests for dev→prod, staging→prod, wrong tenant, wrong AAD, and trust rollback been verified?
22. **Governance:** Are owners designated for key policy, emergency access, rotation, data movement, and DR?

## 20. Self-check questions

1. How does “key separation by environment” differ from “giving keys two different aliases”?
2. Why is sharing the same key material across two KMS objects with different IDs still dangerous?
3. How do deployment environment, cryptographic security domain, and tenant differ?
4. Should **production-DR** be treated as an ordinary staging setup that always generates keys unable to read prod data? Why or why not?
5. When a dev principal has `kms:Decrypt` permission on a prod KEK, does a non-exportable key still protect all data?
6. What failure can a confidentiality-harmless staging public key cause if trusted by production Ledger?
7. Why must HMAC/JWT signing secrets be separated in addition to checking issuer/audience?
8. Does mTLS automatically stop a staging service from calling prod KMS if IAM policies allow it?
9. Do two ciphertexts under different KEKs but the same raw DEK truly achieve key material separation?
10. Does AES-GCM AAD containing the domain replace KMS IAM and application authorization?
11. Why should regions or a `current` alias not be used in AAD if the system needs DR/rotation without re-encryption?
12. If staging copies production ciphertext/wrapped DEKs without unwrap permission, what risks remain?
13. To move approved production data into staging while keeping DEKs separate, what pipeline is required?
14. If you only re-wrap a production DEK under a staging KEK, what remains shared?
15. Why is `System.getenv("ENV")` insufficient to prove a runtime operates in the production trust domain?
16. At which step should both KMS provider metadata and the registry be checked?
17. Why must reviewers check `CreateGrant`, `ChangeKeyPolicy`, and `AssumeRole` permissions, not just `Decrypt`?
18. In CI/CD, what OIDC/federation conditions help block runners from forks from obtaining production credentials?
19. When production rotates KEK v7→v8, does staging need to adopt v8 too?
20. Why is re-wrapping insufficient once a plaintext DEK has leaked from dev?
21. When DR restores an old snapshot, which key version and revocation states must be verified?
22. What negative tests prove key separation is **enforced at KMS**, not only in application code?
23. Which WRAPS/ENCRYPTS/SIGNS relationships must a key inventory record to evaluate compromise?
24. Why should audits log canonical key references and operations while avoiding raw key material?

**Remember:** **Key separation by environment** means building **enforceable boundaries around key usage and administration**, not merely naming keys or splitting config folders. Each dev/test/staging/production domain requires **policy-driven independent key material, distinct workload identities and IAM, purpose-appropriate KEKs/DEKs and signing/MAC keys, accurate trust registries, application authorization, and audits**. **Production-DR** may share cryptographic recovery paths under an approved design, but **staging is not DR**. Once data or keys cross an improper boundary, evaluate **raw key exposure, rotation, re-encryption, trust updates, backups, and historical impact**, rather than merely revoking an alias or role. The ultimate goal is that **an incident in a lower-trust environment never compromises the confidentiality, integrity, authenticity, or recoverability of production**.

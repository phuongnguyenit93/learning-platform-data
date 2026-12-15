# KMS and HSM

## 1. From key protection requirements to trust boundaries

"Data must be encrypted" does not answer who can decrypt it, where keys live, or how the system keeps operating when key access fails. If an application reads keys from the same database as ciphertexts, an attacker compromising the database gets both. If keys move into a dedicated service yet every operations account holds decryption rights, unauthorized access risk persists.

In security requirements design, **Key Management Service/System — KMS** and **Hardware Security Module — HSM** establish distinct boundaries for managing and using keys. The design destination is verifiable statements: which key types are protected, which operations are permitted, which principals may use them, and what evidence proves requirements are enforced.

Consider an invoice storage service containing customer information. An attacker might steal copies of the database and object storage, compromise a workload identity, or abuse administrative rights. These three scenarios demand different controls. Placing keys inside an HSM can reduce direct key material extraction, yet a compromised application can still request decryption if service invocation permissions are too broad.

After this lesson, learners should be able to:

- Distinguish KMS key management functions from HSM cryptographic execution boundaries.
- Trace the paths of KEKs, DEKs, and plaintext data in a concrete design.
- Specify requirements for usage permissions, key protection levels, lifecycle, availability, and operational evidence.
- Identify limits of claims such as "keys never leave the HSM" or "the system already uses KMS."

## 2. Which responsibilities do KMS and HSM handle?

### 2.1. KMS: managing key resources and operation permissions

A KMS typically provides interfaces to create or import keys, identify key resources, manage states and versions, attach usage policies, execute certain cryptographic operations, and log activity. Exact scope depends on product and configuration. Never assume every KMS shares identical authorization models, rotation styles, or recovery capabilities.

A KMS may be a provider-managed service or an organization-operated system. Applications typically use APIs to send authenticated requests and receive results. For certain key types, applications request operations via key references rather than downloading key material locally.

The name "KMS" does not specify where every operation executes. For example, Google Cloud KMS distinguishes software, HSM, and single-tenant HSM protection levels. Designs must explicitly specify required protection levels per resource rather than merely naming the service. [Google Cloud protection levels documentation](https://docs.cloud.google.com/kms/docs/protection-levels).

### 2.2. HSM: hardware boundary for key material and cryptographic execution

An HSM is a hardware module designed to protect keys and execute cryptographic operations inside the module boundary. Applications may connect to on-premises appliances, networked devices, or managed HSM services. Tamper resistance, partitioning, authentication, and redundancy depend on module type and deployment.

A key can be generated inside an HSM and configured so applications use it solely via permitted operations. However, owning an HSM appliance does not automatically create a complete key management system. The organization still must design authorization policies, key provisioning, backups, recovery, monitoring, identity management, and incident response.

A KMS may use an HSM to protect keys. Thus, a useful architectural question is: **What does the KMS manage, which keys does the HSM protect, and which data forms does the application receive?**

| Aspect | KMS | HSM |
|---|---|---|
| Focus | Managing key resources, policies, lifecycle, and usage APIs | Protecting key material and executing cryptography inside the module |
| Common interfaces | Service APIs, SDKs, admin consoles | PKCS#11, vendor interfaces, or service APIs |
| Identities and permissions | Integrates with service identity/policy systems | Logins, roles, and policies of the module or management layer |
| Remaining organizational duties | Data classification, app authorization, key scoping, operations | Left-column duties plus any key/service management unprovided by the product |
| Required evidence | Resource configs, policies, audits, states, and call paths | Exact module, configuration, key attributes, and actual execution paths |

### 2.3. Concepts easily conflated

**Secret managers** store and distribute secrets such as passwords or API tokens. When applications retrieve plaintext secrets to use, the boundary differs from a service allowing only operations with non-exportable keys. Both service types may work together in one design, yet should not be treated as providing identical protection properties.

**Java KeyStore** is an abstract API for accessing key and certificate entries. A `KeyStore` may be backed by a file or a token. Declaring a `KeyStore` object in Java does not prove keys reside in hardware; store type, provider, key origin, and deployment config must be known.

**Module certifications** also carry specific scope. FIPS 140-3 defines cryptographic module requirements; CMVP binds validation to tested module versions and environments. A system using a FIPS-labeled product is insufficient to conclude the whole application meets a compliance requirement. [NIST FIPS 140-3](https://csrc.nist.gov/pubs/fips/140-3/final), [CMVP process](https://csrc.nist.gov/projects/cryptographic-module-validation-program/cmvp-flow).

## 3. State explicitly which key is protected against which threat

### 3.1. Distinguish KEKs, DEKs, and signing keys

In envelope encryption:

- **DEK — Data Encryption Key** encrypts business data.
- **KEK — Key Encryption Key**, which may carry service-specific names, protects DEKs.
- **Wrapped DEK** is a DEK encrypted or wrapped per chosen mechanism. It can be stored alongside ciphertext when protocols and permissions are designed properly.

Signing keys are a different case. Applications may send protocol-appropriate data or digests to a signing service and receive signatures. Key type, signing mechanism, message format, and signing permissions must be specified; never extrapolate DEK-protection flows straight to signing flows.

AWS describes data keys generated inside HSMs that may be returned to authorized principals in both plaintext and encrypted forms. This shows that "using an HSM-backed KMS" can still coincide with applications receiving plaintext DEKs. [AWS KMS cryptographic details: basic concepts](https://docs.aws.amazon.com/kms/latest/cryptographic-details/basic-concepts.html).

### 3.2. "Never leaves the HSM" must bind to concrete key material

The following two requirements mean very different things:

> Invoice profile KEKs must never be exported in plaintext through application interfaces; KEK usage permissions are granted strictly to identified workloads.

> No data encryption key may ever appear in plaintext outside an approved cryptographic module.

The first requirement can fit envelope encryption where DEKs operate in application memory. The second fails that exact flow; architecture must alter encryption/decryption paths to meet the stricter boundary.

Never replace a strong requirement with vague wording just to validate an existing design. Define data types, boundary rationale, where plaintext is processed, and accepted risk before picking mechanisms.

AWS documentation clearly separates KMS key material from data keys and describes HSM boundaries for KMS key material. A statement for one key type in one service is not a guarantee for all keys, APIs, or systems called "KMS." [AWS KMS: data protection](https://docs.aws.amazon.com/kms/latest/developerguide/data-protection.html).

### 3.3. Enumerate protection capabilities and limits

| Threat scenario | Helpful mechanism | Limit to record in design |
|---|---|---|
| Object storage copy stolen | Ciphertexts and DEKs wrapped by KEK with separate access | Attackers also holding valid decryption identities can still read data |
| Database copy stolen | Separate stored data from KEK usage permissions | Metadata and unencrypted fields can still leak |
| Plaintext-processing process compromised | Restrict permissions, data scope, and DEK lifetime | HSM does not stop a process from reading plaintext it is authorized to process |
| Operator holds policy-edit rights | Separation of duties, approvals, and permission-change audits | Placing keys in hardware alone does not prevent bad permission grants |
| Node or deployment region lost | Redundancy, dependency design, and recovery plans | Ciphertext backups do not replace key backups/accessibility |
| Signing service abused | Limit identities, purposes, message types, and signing rates | Non-exportable keys can still be abused to sign unauthorized messages |

A sound threat model avoids over-claiming: HSMs reduce certain key extraction paths, yet misusing keys out of purpose still depends on permissions and application checks.

## 4. Envelope encryption: paths of keys and data

Suppose an invoice is identified as belonging to tenant A. The service must store large documents while KEKs remain centrally managed. A design may generate a DEK per document, encrypt locally with the DEK, and store the wrapped DEK alongside ciphertext.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Invoice Service
    participant R as Trusted Key Registry
    participant K as KMS with chosen protection level
    participant S as Object Storage
    U->>A: Request to store invoice
    A->>A: Authenticate and check invoice permission
    A->>R: Select KEK by tenant and purpose
    R-->>A: Approved key reference
    A->>K: Request DEK and wrapped copy, with matching context
    K-->>A: Plaintext DEK and wrapped DEK
    A->>A: Encrypt data with DEK per chosen profile
    A->>S: Ciphertext, wrapped DEK, required metadata
    A->>A: End DEK usage and release per design
```

The diagram shows one envelope encryption variant; exact API names and DEK generation/wrapping steps depend on the service. Never assume all KMS providers offer an API returning both DEK forms at once. Another variant generates DEKs via an approved randomness source and calls the service to wrap them.

When reading documents, the security sequence must include business authorization:

1. Authenticate requester and verify read permission on that exact invoice.
2. Obtain tenant, purpose, and profile from verified sources; inspect stored object metadata.
3. Select or verify the KEK reference via a trusted registry.
4. Request unwrapping of the wrapped DEK with matching context and permissions.
5. Decrypt per defined profile, verifying integrity before releasing data per protocol.
6. Bound lifetimes of DEKs, plaintext, and intermediate copies.

Applications must never treat step 4 as an invoice read permission check. KMS may recognize only a service account granted KEK access; it does not automatically know whether end users may view specific invoices.

### Metadata must suffice for readback and resist tampering

An envelope record may contain:

```text
formatVersion       = 1
cryptoProfile       = invoice-aead-v1
keyReference        = system-approved KEK reference
wrappedDataKey      = bytes per service format
nonceOrHeader       = public data per profile
ciphertextAndTag    = bytes per specified format
contextSchema       = invoice-context-v1
```

This is an illustrative data model, not a standard interoperability format. Profiles must define algorithms, nonce handling, tags, size limits, and metadata authentication. Where chunked encryption is used, also define chunk indices, ordering, and prevention of missing or swapped chunks. A single KMS call does not resolve these requirements.

Fields retrieved from storage are inputs requiring validation. Never let a record's `keyReference` redirect the application to keys outside tenant, environment, or purpose scope. References can assist routing, yet trust decisions must come from system-controlled policies and registries.

## 5. Bind key usage permissions to identity and purpose

### 5.1. Grant permissions to concrete workloads

Express permissions using the tuple **principal — operation — resource — condition**, for instance:

```text
Principal: production invoice-processing workload
Operations: generate/wrap DEKs and unwrap DEKs for invoice storage
Resources: registered production KEK set
Conditions: matching tenant, matching purpose, and permitted call path
Excluded: editing policies, exporting keys, deleting keys, or using signing keys
```

This is a design requirement, not generic IAM syntax. Map each piece to real platform capabilities: key policies, identity policies, grants, token permissions, or other control layers. Conditions the KMS cannot express must be enforced in appropriate components with trust boundaries documented explicitly.

Prefer workload identity mechanisms and appropriately bounded credentials. If KMS invocation rights rely on a long-lived secret sitting next to the application, that secret becomes the primary entry point to defend. Moving KEKs out of config files does not eliminate identity bootstrapping issues.

### 5.2. Separate key managers from data users

A role model might include:

| Role | Valid needs | Permissions not bundled by default |
|---|---|---|
| Key resource administrator | Create resources and configure lifecycle per workflow | Decrypt business data |
| Data-processing workload | Execute cryptographic operations within assigned scope | Edit policies or delete keys |
| Sensitive change approver | Review grants, disabling, and deletion | Self-execute and self-approve the same change |
| Auditor | Read evidence and reconcile changes | Retrieve plaintext or use keys |
| Incident response team | Time-bounded emergency rights, logged and reviewed | Standing, unscoped special privileges |

Separation must be verified via effective permissions. Someone lacking `Decrypt` who can edit policies to add `Decrypt` still holds a path to data. Threat models must inspect both direct permissions and permissions capable of minting new permissions.

### 5.3. Context/AAD helps bind data, yet requires trusted sources

With mechanisms supporting authenticated encryption, identifiers like tenant, object, and purpose can bind to protected data. For example:

```text
tenant-id     = tenant identifier from authenticated context
object-id     = permission-checked document identifier
purpose       = invoice-storage
schema        = invoice-context-v1
```

Values must follow deterministic canonical encoding rules. Never accept full client-sent context and treat it as authenticated. A self-asserted tenant ID does not prove the caller belongs to that tenant.

In AWS KMS, encryption context on eligible symmetric operations binds to ciphertext, is not secret, and can appear in CloudTrail. Therefore, place only policy-permitted non-secret identifiers in context; never include passwords, tokens, document numbers, or invoice contents. Do not assume this capability applies to every key type. [AWS KMS: encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html).

DEK-wrapping context and local data-encryption AAD are two distinct binding points. Profiles must specify which data enters each step and how it is reconciled on read. Wrapping a DEK with context does not automatically authenticate all metadata placed next to ciphertext by the application.

## 6. Java integration: using key references via PKCS#11

One HSM integration approach in Java uses a module-matching PKCS#11 provider. Oracle documents accessing tokens via a `PKCS11` `KeyStore` and passing a PIN via the `load` password parameter. This is a token integration model; networked KMS offerings typically expose dedicated SDKs or APIs. [Oracle Java 21: PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/21/security/pkcs11-reference-guide1.html).

The example below illustrates only the boundary: choosing an approved provider, opening the token store, and fetching a key object by configured alias. It does not generate new keys or configure export policies.

```java
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.KeyStore;
import java.security.KeyStoreException;
import java.security.Provider;
import java.util.Objects;
import javax.crypto.SecretKey;

public final class TokenKeyAccess {
    private TokenKeyAccess() {
    }

    public static SecretKey loadConfiguredKey(
            Provider approvedProvider,
            String configuredAlias,
            char[] loginPin)
            throws GeneralSecurityException, IOException {

        Objects.requireNonNull(approvedProvider, "approvedProvider");
        Objects.requireNonNull(configuredAlias, "configuredAlias");
        Objects.requireNonNull(loginPin, "loginPin");

        KeyStore tokenStore = KeyStore.getInstance(
                "PKCS11", approvedProvider);
        tokenStore.load(null, loginPin);

        Key key = tokenStore.getKey(configuredAlias, null);
        if (!(key instanceof SecretKey secretKey)) {
            throw new KeyStoreException(
                    "Configured secret key is unavailable");
        }
        return secretKey;
    }
}
```

`approvedProvider` and `configuredAlias` must come from controlled configuration, never arbitrary request parameters. Callers must retrieve the PIN from an appropriate bootstrap mechanism, avoid logging, and clear the character array once no longer needed. Login lifecycle, sessions, connections, and concurrency must be designed per provider docs; never reload tokens on every request by default.

The `SecretKey` object may represent a token-resident key. Business code can pass it to compatible operations/providers without calling `getEncoded()` to convert it into `byte[]`. Still, a Java type and `getEncoded() == null` do not prove the whole system lacks key export paths. Key attributes, token permissions, generation/import origin, and other interfaces all require control.

If the provider is unavailable, never switch to a file key or software provider to keep running when requirements mandate HSM-resident keys. Failure handling must preserve established protection requirements. Any allowed fallback path must be pre-specified with matching protection levels and compliance evidence.

For managed KMS, do not force every key into a local `SecretKey` abstraction. Storing an approved resource reference and invoking corresponding APIs is fine. What matters is the call path's security contract and returned result forms, not which Java class name is used.

## 7. Key lifecycle: generation, import, rotation, and end of use

### 7.1. Generation and import follow paths with different histories

Where requirements mandate "key material never existed in plaintext outside an HSM," inspect key generation origin and the entire path from start. Importing a key from a file into an HSM and marking it non-exportable does not erase copies that existed on the generating host, conversion tools, or backup systems.

For imported keys, specs must answer: who generated the key, which randomness source was used, how it was protected in transit, who holds the original copy, its retention period, and whether losing the original affects recovery. Do not conflate "the organization owns the key" with "the key exists nowhere else."

For instance, AWS requires users to manage copies outside AWS for imported key material to re-import when needed. This shows provenance and backup policies form part of the protection boundary even when the service offers no API to export imported material. [AWS KMS: considerations for imported key material](https://docs.aws.amazon.com/kms/latest/developerguide/importing-keys-considerations.html).

### 7.2. Versions, aliases, and rotation require separate specification

Designs must separate at least four actions:

- Creating new key material or key resources.
- Switching new write paths to the new key/version.
- Rewrapping DEKs under another KEK, if supported.
- Decrypting and re-encrypting data under a fresh DEK.

These actions are not equivalent. Changing an alias may alter only subsequent write targets; old data retains its relationship with old keys. Rewrapping a DEK does not replace the DEK used to encrypt data. If a DEK leaked, rotating only the KEK does not remove an attacker's ability to read ciphertexts with the DEK they already have.

AWS states that rotating KMS key material does not rotate data keys or re-encrypt protected data. When writing requirements for other platforms, verify exact rotation semantics on those platforms too. [AWS KMS: rotate keys](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html).

Storage formats must enable locating the right key on readback. Some services manage versions internally inside ciphertexts, while others expose versions via resource interfaces. Requirements should describe the desired outcome: old data decrypts via approved read paths, metadata cannot redirect decryption to out-of-scope keys, and reads never blindly depend on the current alias.

### 7.3. Disabling, revoking permissions, and deleting have distinct impacts

Revoking permissions prevents a principal from executing controlled operations after mechanism propagation delay. Disabling a key blocks new operations using that key. Deleting key material can render data unrecoverable. Inspect exact platform states, propagation latencies, and reversibility.

These actions do not erase DEKs already resident in process memory or plaintext read beforehand. Nor do they recall stolen key copies. For well-behaved applications, caches can be required to stop and wrap up within a time bound; for compromised processes, isolation, identity termination, and broader incident response are needed.

Before deleting keys, inventory live data, copies, backups, mandatory-retention records, and dependent systems. "Switched keys for new writes" does not prove old backups no longer need the old key. Crypto-erasure policies must define both key-copy scope and conditions truly rendering data unrecoverable.

## 8. Availability, performance, and caching must not break protection requirements

### 8.1. Choose call paths by operation type

Remote calls per data block can increase latency and request volume. Envelope encryption decouples protecting DEKs from bulk data processing. In exchange, DEKs and plaintext appear at the local encryption/decryption component. That trust-boundary trade-off must be documented in design.

For each call path, define size limits, supported algorithms, quotas, latency targets, timeouts, retry policies, and ambiguous-outcome handling. Never copy limit numbers from one KMS to another. Operational docs must bind to the exact service, region, configuration, and SDK version in use.

Retries must be bounded, use backoff, and handle operations that succeeded while the client missed the response. For example, generating a DEK and then losing connectivity must never let the application store ciphertext missing its corresponding wrapped DEK. Storage flows must avoid "reported success yet data is undecryptable."

### 8.2. DEK caching is a security decision

Caching cuts remote calls yet extends how long key material lives inside applications. Valid caches require explicit scope and must never serve keys by a short alias skipping tenant or purpose.

| Attribute to specify | Rationale |
|---|---|
| Tenant, purpose, and profile | Prevents misusing key material across data domains |
| Matching key identity/binding | Never reuse cache entries for unrelated references |
| Maximum lifetime | Bounds exposure window of retrieved material |
| Message count and byte volume limits on encryption reuse | Respects limits of chosen cryptographic construction |
| Eviction mechanism on permission change or incident | Supports committed usage-halt deadlines |
| Storage location and copyability | Avoids turning memory caches into undesigned on-disk key stores |

The AWS Encryption SDK illustrates managing caches via age, message count, and data volume thresholds. This exemplifies needed controls, not instructions to roll your own cache or reuse DEKs across every algorithm. Choose library-supported, profile-compatible caching mechanisms. [AWS Encryption SDK: cache security thresholds](https://docs.aws.amazon.com/encryption-sdk/latest/developer-guide/thresholds.html).

Suppose a business requirement sets a **120-second** deadline for legitimate workloads to stop decrypting post-revocation. That number is merely a lesson example. Designs must factor in policy propagation, caches across all instances, and in-flight operations. If caches live up to 10 minutes without invalidation meeting the deadline, the design fails the 120-second requirement.

This deadline does not guarantee recalling plaintext already delivered to users or disabling a stolen DEK. State scope accurately: preventing compliant systems from executing further operations past the defined cutoff.

### 8.3. Designing failure states and recovery

When KMS/HSM is unavailable, applications must never store plaintext, use hardcoded keys, or downgrade protection to report success. Returning transient errors or queuing per design is acceptable; queued data must also satisfy protection requirements.

Separate failure modes: lost connectivity, denied permissions, inactive keys, quota exceeded, module errors, and invalid ciphertexts. External responses avoid leaking sensitive details, while internal observability suffices to tell causes apart and pick remediation.

Availability plans must include identities, DNS/networking, credentials, policies, HSM sessions, and related audit systems. Two hardware units do not prove recoverability if both depend on one expired account or backups decrypt only with a lost key.

For backup and recovery, define:

1. Which material or resources are backed up, by which mechanism, and under whose control.
2. Which resources, permissions, and states must be re-established to read old ciphertexts.
3. How key-export limits are maintained across backup, replication, and recovery.
4. Recovery time objectives and acceptable data loss for that exact business flow.
5. Recovery evidence in representative environments, including data under legacy keys.

Never assume one vendor's HSM backup imports into another vendor's HSM, or that holding a key copy automatically decrypts every service ciphertext format. Compatibility must be verified at the chosen protocol and product level.

## 9. Translating architecture into verifiable security requirements

Useful requirements state asset, scope, mandatory behavior, and evidence. The codes below illustrate an invoice service, not verbatim rules for every system.

| Code | Illustrative requirement | Acceptance evidence/criteria |
|---|---|---|
| KM-HSM-01 | Production KEKs use approved HSM protection levels; applications never export plaintext KEKs | Resource config, key attributes, and rejection of unauthorized export paths |
| KM-HSM-02 | Invoice-processing identities may only use keys and operations serving production invoices | Effective policies and deny tests for out-of-scope keys, ops, and environments |
| KM-HSM-03 | Invoice read permission is checked before calling unwrap or reading DEK caches | Processing flow and proof unauthorized users receive no plaintext |
| KM-HSM-04 | Tenant, object, and purpose bind per defined context/profile | Changing tenant, object, or purpose causes denial or verification failure |
| KM-HSM-05 | Key references from ciphertexts never select resources outside trusted registries | Forged metadata cannot invoke arbitrary keys |
| KM-HSM-06 | Legitimate workloads halt operations within revoked scope in 120 seconds per example assumptions | Multi-instance observations across policy propagation, caches, and running tasks |
| KM-HSM-07 | KMS/HSM outages never store plaintext or use out-of-policy fallback keys | Storage state and response evidence across representative failure branches |
| KM-HSM-08 | Key administrators hold no default data-read rights; sensitive permission edits require workflow approval | Permission matrices, indirect paths, audits, and approval records |
| KM-HSM-09 | Rotation preserves readability of data still within retention | Pre/post-change data reads and representative backup restores |
| KM-HSM-10 | Keys, DEKs, PINs, and plaintext never appear in app logs, traces, or error records | Log/trace inspection across success, denial, and timeout paths |
| KM-HSM-11 | Required key admin and usage operations produce audits linked to workload and request | Events carrying principal, resource, operation, outcome, timestamp, and correlation |
| KM-HSM-12 | Where module validation is required, deployment matches exact certificate and operating conditions | Certificates, security policies, versions, and environment configs reconciled |

Never pick requirement codes by product name and treat them as complete. For example, KM-HSM-01 may protect only KEKs, while other requirements still must govern DEKs sitting on the Java heap. Both scopes must appear clearly in design records.

For quantitative requirements, define measurement methodology. "Low-latency KMS" gives no threshold, load, or percentile. "Fast recovery" gives neither start clock nor which operations must recover. Thresholds must derive from business flow needs and be verified in representative environments.

## 10. Acceptance scenarios to specify in design

The scenarios below are proposals for project verification. They clarify requirements; writing a list does not mean the system has been tested or meets requirements.

| Scenario | Expected outcome |
|---|---|
| Valid workload, right invoice, right key | Saves/reads cleanly per profile, with required audit |
| User lacks invoice permission while workload holds KMS rights | Blocked at business check; receives no plaintext |
| Another workload's credential used to call directly | KMS or corresponding control rejects per policy |
| Tenant A's wrapped DEK moved to tenant B's record | Rejected by scope checks or context/profile verification |
| Metadata holds another key, test-env alias, or arbitrary URI | Never routes outside approved resource set |
| Bound ciphertext, tag, or metadata altered | Never returns data as valid; leaks no sensitive details |
| Key or provider has lower protection level than required | Detected and blocked from using non-compliant paths |
| HSM disconnected or KMS timeout | Fails per design; no fallback plaintext storage or hardcoded keys |
| Service returns permission, quota, or inactive-key error | Bounded retries; accurate operational error signals |
| Permission revoked while multiple instances cache DEKs | Compliant instances stop within specified window |
| Switch write key then read old data | Still locates right read path for data requiring retention |
| Restore backup under node or config loss | Meets recovery objectives while keeping required protection level |
| Admin lacking data rights tries granting self permission | Blocked or routed through specified change controls |
| Error during token login or SDK initialization | Logs no PINs, credentials, or key material |

For "non-exportable KEK," specify which interfaces must reject and how permitted backup/replication works. One failed export API call does not prove no other path exists; evidence dossiers also need key attributes, admin permissions, provenance, and product boundaries.

Where keys were imported, verification scenarios must cover off-module copy history. Where using HSM via PKCS#11, verify production deployments actually use the chosen provider and token. Where KMS offers multiple protection levels, verify the exact resources serving production requests.

## 11. Audit: observing key usage and data access

Administrative audits should show who created, imported, altered policy, transitioned state, or requested key deletion. Usage audits should trace workload identity, operation, key reference, outcome, and timestamp. These logs require access controls and tamper resistance matching the threat model.

However, total data reads cannot be inferred solely from KMS call counts. If one DEK unwrap serves subsequent reads via cache, many local decryptions emit zero new KMS calls. This follows from cache design: combine application audits with key audits to see both business behavior and cryptographic operations.

For the invoice service, correlate:

```text
Business request
  -> user identity and invoice authorization decision
  -> workload identity and selected key reference
  -> DEK unwrap operation or cache-use decision
  -> data delivery outcome
```

Correlation IDs do not replace authentication; they connect evidence. Control their length, format, and origin to avoid log injection or arbitrary fields. Never put plaintext, DEKs, PINs, or full sensitive messages into events for investigation convenience.

Alert signals may include anomalous policy edits, spikes in permission denials, decryption outside expected operating patterns, provider/token outages, and out-of-process disable/delete requests. Thresholds must reflect system characteristics so legitimate traffic spikes are not misclassified as security incidents.

## 12. Applying to a multi-tenant invoice service

Suppose the team initially proposed: "Each invoice stores ciphertext and wrapped DEK; KEK sits in HSM-backed KMS; backend has permission to decrypt everything." That design resists raw storage copy theft, yet blast radius upon backend compromise remains huge.

One way to clarify requirements defines three boundaries:

**User-to-data boundary.** Every invoice read requires object-level authorization. Backend permissions at KMS never replace this check. Tenant comes from authenticated context and verified ownership, never a self-asserted header.

**Workload-to-key-resource boundary.** A registry maps tenant/purpose/environment to valid key sets. Workloads cannot unwrap DEKs for out-of-scope purposes. Higher-isolation systems may partition workloads and permissions per data domain; that choice trades off scale, operations, and threat model.

**Cryptographic-module-to-application boundary.** KEKs stay at the specified protection level. Plaintext DEKs are allowed inside the invoice-processing component per envelope profile, with time bounds and memory/log controls. Where data classification forbids that, pick another processing path before implementation.

The team then adds operational requirements: old data remains readable post-rotation, KMS failures never trigger plaintext storage, permission revocation meets the defined window, and recovery covers key accessibility. These requirements tie threat model to architecture and concrete acceptance criteria.

Upon workload compromise, response measures may include isolating processes, revoking identities, inspecting caches and accessed data scope, and rotating keys or re-encrypting based on exposed material. Never conclude rotating KEKs alone resolves all impact.

## 13. Conclusions to state accurately

- **Using KMS** must specify protection levels, permissions, and usage paths for each key type.
- **Using HSM** must specify key origin, attributes, interfaces, operations, and module scope.
- **Non-exportable keys** cut one material-extraction vector; decrypt or sign invocation rights still require bounds.
- **KEKs never leaving modules in plaintext** does not mean DEKs or plaintext never appear in applications.
- **Rotation, permission revocation, and key deletion** are distinct actions with different effects on ciphertexts, caches, and recoverability.
- **Security evidence** must cover actual deployed configurations and behavior alongside limits of what was verified.

A KMS/HSM design clear enough for implementers and verifiers must answer: which key, where, who may use it, for what purpose, when rights end, and how to recover while preserving committed protection boundaries.

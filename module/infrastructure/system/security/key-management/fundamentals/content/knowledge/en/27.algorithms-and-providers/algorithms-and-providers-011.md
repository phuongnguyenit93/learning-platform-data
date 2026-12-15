# Algorithm Agility

**Algorithm agility** is the ability to change cryptographic algorithms, key sizes, parameters, or implementations when security requirements, standards, platforms, or risks evolve, while maintaining data accessibility, service continuity, and interoperability along a controlled path.

In key management, algorithms rarely exist in isolation. A single system may concurrently use AES to encrypt data, RSA or ECDSA to sign, ECDH for secret agreement, HKDF for key derivation, PBKDF2 for passwords, and a JCA provider for execution. When an algorithm or provider requires replacement, the system must know which keys, datasets, protocols, and components depend on it.

Algorithm agility is therefore both an architectural and operational capability. It demands a queryable cryptographic inventory, unambiguous algorithm identifiers, allowlist policies, versioned data formats, transition mechanisms, compatibility tests, and retirement workflows. The goal is deliberate adaptability when needed while preventing the system from downgrading to weaker choices.

## 1. Why Do Systems Need Algorithm Agility?

An algorithm accepted today may not remain viable throughout the entire lifetime data requires protection. Drivers include:

- **Cryptanalytic advances:** newly discovered weaknesses in an algorithm, mode, or implementation pattern.
- **Changing compute capacity:** older key sizes or parameters no longer deliver the required protection margin.
- **Evolving standards and policies:** organizations, industries, or regulators update permitted algorithm lists.
- **Implementation vulnerabilities:** providers, libraries, firmware, or HSMs have bugs requiring patched versions or replacement implementations.
- **Interoperability requirements:** systems must communicate with new partners, devices, or platforms running different algorithm suites.
- **Shifting threat models:** data needing long-term secrecy faces future computing threats, including quantum computing risks.
- **Operational demands:** switching vendors, replacing HSMs, changing providers, or deploying onto new platforms.

When algorithms are hardcoded across source code, data formats, configs, and protocols, changes can require simultaneous edits across numerous services. Systems lacking metadata may not even know which algorithm or key encrypted historical ciphertexts. Under those conditions, teams delay upgrades or execute rushed emergency migrations risking data loss.

## 2. Distinguishing Algorithm Agility, Crypto Agility, and Provider Agility

These concepts are related but span different scopes:

| Concept | Scope | Example |
|---|---|---|
| Algorithm agility | Changing algorithms, modes, parameters, or key sizes | Moving from a legacy signature config to a newly policy-approved signature algorithm |
| Provider agility | Changing the cryptographic service implementation or vendor | Migrating from a software provider to an HSM-connected PKCS#11 provider |
| Key agility | Changing keys, key versions, key types, or key management boundaries | Generating a new DEK, rewrapping a DEK under a new KEK, or rotating signing key pairs |
| Crypto agility | Broader capability combining changes to algorithms, keys, providers, protocols, and data formats | Transitioning an entire service from an old cryptographic suite to a new suite under a roadmap |

Algorithm agility is one pillar of crypto agility. Swapping providers does not necessarily change algorithms; rotating keys does not necessarily change algorithms. When planning changes, state clearly which layer changes so no dependencies are missed.

## 3. Design Principles

### 3.1. Decouple Policy from Business Logic

Business logic should not scatter transformation names or key sizes across arbitrary files. Centralize cryptographic configuration inside a governed component, such as a crypto policy service or internal registry, mapping a business purpose to an approved parameter bundle.

For instance, business code can request "current storage encryption profile"; policy configuration determines the transformation, key length, provider, tag length, and version identifier. Applications receive verified configurations and never permit arbitrary algorithm strings from external requests.

### 3.2. Enforce Allowlists and Reject Invalid Selections

Agility does not mean accepting every algorithm supported by the runtime. Systems require allowlists scoped by purpose, environment, data classification, and time. For example, digital signature algorithms differ from data encryption algorithms; an algorithm still permitted to verify legacy signatures may be forbidden for creating new signatures.

If the active choice is unavailable, the application must raise an error or switch only to a pre-approved backup option offering equivalent protection. Never automatically drop key sizes, omit authentication, fall back to weak modes, or accept forbidden algorithms just to keep processing.

### 3.3. Use Explicit, Versioned Algorithm Identifiers

Never store ambiguous labels like `AES` or `RSA`. Persist enough detail to reproduce processing identically: algorithm, mode, padding, key size, specific parameters, data format, provider constraints if applicable, and policy version.

Identifiers should be stable and namespaced. If using standard names, OIDs, or protocol identifiers, define exact representations and mappings to implementations. Never use a provider name as an algorithm identifier, as multiple providers can implement the same algorithm.

### 3.4. Time-Bounded Backward Compatibility

Systems often must read legacy data while writing new records with updated algorithms. Maintain dual-format support for a transition period, but set firm retirement dates and track remaining legacy record counts. Without retirement schedules, backward compatibility turns into perpetual support for weak algorithms.

### 3.5. Separate Read and Write Capabilities

An algorithm may remain necessary to decrypt or verify historical data while being barred from encrypting or signing new data. Policies should distinguish:

- `writeAllowed`: may new data be created with this algorithm?
- `readAllowed`: may legacy data be read or verified with this algorithm?
- `deprecatedAt`: timestamp when deprecation starts.
- `disableWriteAt`: timestamp when creating new data stops.
- `disableReadAt`: timestamp when accepting legacy data stops, where applicable.

Separating these permissions enables phased rollouts without keeping obsolete algorithms open for new writes.

## 4. Building a Crypto Inventory

You cannot change what you do not know exists. A crypto inventory catalogs active cryptographic assets and their dependency relationships.

At minimum, record:

| Information group | Suggested fields |
|---|---|
| Identification | Crypto asset ID, system, service, environment, owner |
| Purpose | Data-at-rest encryption, transport encryption, signing, authentication, key exchange, key derivation |
| Algorithm | Standard name, mode, padding, curve, hash, KDF, and relevant parameters |
| Keys | Key ID, version, key type, key size, creation date, status, storage location, and exportability |
| Implementation | JDK, provider, library version, HSM model/firmware, or KMS service |
| Dependent data | Tables, buckets, file formats, backups, certificates, tokens, or protocols |
| Lifecycle | Deployment date, expiration, support status, transition schedule, and retirement date |
| Risk | Criticality, exposure, required confidentiality lifetime, and approved exceptions |

Automate inventory updates wherever possible by scanning configs, source code, manifests, keystores, KMS/HSMs, and runtime logs. Source scanning alone misses dynamically chosen keys or algorithms; manual spreadsheets rapidly go stale. Cross-check multiple sources and assign clear owners to every asset.

Never store secret key values inside an inventory. Store only identifiers, metadata, and references to access-controlled key management systems.

## 5. Designing Migratable Data Formats

Ciphertexts must carry or link to metadata sufficient for decryption. Metadata typically includes:

- `formatVersion`: data format version.
- `algorithmId`: algorithm and configuration identifier.
- `keyId` and `keyVersion`: identifier and version of the key used to encrypt or wrap.
- `nonce` or `iv`: required encryption mode parameter.
- `tag` or authentication details: per AEAD format.
- `kdfId`, `salt`, and cost parameters if derived from a password.
- `wrappedDek` or reference to the DEK in envelope encryption.

Illustrative metadata example:

```json
{
  "formatVersion": 2,
  "algorithmId": "AES-256-GCM",
  "keyReference": {
    "keyId": "kms://records/data-key",
    "keyVersion": "v4"
  },
  "nonce": "base64-encoded-nonce",
  "ciphertext": "base64-encoded-ciphertext-and-tag"
}
```

Values above illustrate format structure only, not production keys or payloads. Metadata driving decryption must be authenticated. With AEAD, include canonicalized headers in associated data (AAD) to detect tampering with `algorithmId`, `keyVersion`, or format fields. Unauthenticated metadata lets attackers alter how the system interprets data or force downgrades.

Parsers must validate version, algorithm, and parameters against an allowlist before allocating resources or invoking providers. Never pass an untrusted client-supplied `algorithmId` directly into `Cipher.getInstance` without authentication and policy validation.

## 6. Algorithm Transition Workflow

A transition should execute in observable, controlled phases.

1. **Initiate assessment:** define the driver for change, deadline, affected data and services, target standards, and compatibility needs.
2. **Inventory:** locate every usage of the relevant algorithm, key, provider, format, or protocol; classify data by criticality and protection lifetime.
3. **Select target:** approve the new algorithm, parameters, provider, metadata format, and key management policy.
4. **Prepare reading capability:** deploy parsers and verifiers supporting the new format while retaining legacy read support for the transition window.
5. **Switch new writes:** emit new data with the target algorithm; write unambiguous metadata and monitor success rates.
6. **Migrate legacy data:** re-encrypt, rewrap, or re-sign as appropriate; run batched jobs with checkpoints, safe retries, and count reconciliation.
7. **Verify:** sample-read converted records, check hashes/checksums or business invariants, validate signatures, and verify in-scope backups.
8. **Disable legacy writes:** block new data creation under the old algorithm; alert if any component attempts to use it.
9. **Retire legacy support:** only once data, replicas, backups, partners, and retention mandates are satisfied; decommission old keys and providers under separate procedures.
10. **Archive evidence:** preserve decisions, approvals, policy versions, migration metrics, exceptions, and audit results.

```mermaid
flowchart TD
    A[Identify need for change] --> B[Inventory algorithms and dependencies]
    B --> C[Approve target algorithm and policy]
    C --> D[Deploy readers for new format]
    D --> E[Switch writes to new algorithm]
    E --> F[Migrate legacy data and keys]
    F --> G[Verify data, backups, and partners]
    G --> H{Legacy dependencies remain?}
    H -- Yes --> I[Resolve exceptions and continue migration]
    I --> F
    H -- No --> J[Disable legacy writes/reads per policy]
    J --> K[Retire old assets and store evidence]
```

Not all assets migrate identically. Ciphertexts usually need decryption and re-encryption; wrapped DEKs may only need rewrapping; digital signatures may require re-signing or retaining historical verification flows; certificates and network protocols may require dual-stack windows aligned with partners.

## 7. Key and Algorithm Transitions in Envelope Encryption

Envelope encryption separates Data Encryption Keys (DEKs) from Key Encryption Keys (KEKs). This unlocks distinct transition options:

| Change | Typical action |
|---|---|
| Rotate KEK only | Rewrap DEKs with the new KEK, verify records and backups, then retire old wrapped blobs/KEKs per policy |
| Change DEK wrapping algorithm | Unwrap DEK with legacy mechanism and wrap with new mechanism; tightly bound DEK exposure in memory |
| Change data encryption algorithm | Decrypt legacy ciphertext with legacy DEK/mechanism and re-encrypt with new DEK or algorithm |
| Replace both DEK and KEK | Generate new DEK, re-encrypt data, wrap new DEK with current KEK, and verify all copies |

Rewrapping updates only the DEK's protection envelope; it does not alter the algorithm used to encrypt payload data. If the payload encryption algorithm is weak or needs a mode change, rewrapping the DEK alone is insufficient. Conversely, if only the KEK needs rotation and the payload cipher remains compliant, rewrapping avoids costly bulk re-encryption.

In all cases, never destroy old keys before verifying data, backups, replicas, and recovery paths work with the new keys. When aiming for crypto-erasure, inventory every copy of the old key and confirm no alternate decryption paths remain.

## 8. Digital Signature and Certificate Transitions

Digital signatures carry unique requirements: signed artifacts may need verification years after a new signing algorithm rolls out. Stopping new signature creation with an old algorithm does not mean you can immediately delete historical verification capabilities.

A roadmap may include:

- Stop issuing new signatures with the legacy algorithm at an announced cutoff.
- Generate new signatures with the target algorithm; if required, apply dual signatures during transition under an approved protocol.
- Retain algorithm metadata, certificates, certificate chains, signing timestamps, and revocation status data per retention rules.
- Verify legacy signatures under a historical policy and defined trust model.
- Consider archival re-signing or timestamping when long-term integrity proof is required.
- Preserve keys and materials needed for historical verification within policy scope; manage legacy private keys under a dedicated lifecycle.

Dual signatures or multi-algorithm bundles work only when protocols specify exact verification rules and downgrade defenses. Never automatically accept a document as valid if one signature is unbound to the exact same content and context.

## 9. Algorithm Negotiation and Anti-Downgrade

In multi-party protocols, peers may need to negotiate an algorithm suite. Negotiation requires strict rules:

- Allowed algorithm lists must be dictated by each party's policy.
- Negotiation outcomes must be authenticated or bound to the protocol transcript.
- Both sides must agree on failure handling when no intersection exists; the safe option is rejecting the connection.
- Prevent intermediaries from stripping stronger options to force peers onto legacy algorithms.
- Define cutoffs and conditions for dropping legacy algorithms to prevent config drift across nodes.

A preference list sent by a client is not a trusted policy. The server must enforce its allowlist, authenticate the transcript, and reject forbidden choices. When updating protocols, test compatibility against older versions and ensure negotiation errors never cause insecure fallbacks.

## 10. Java: Moving Algorithm Selection into Policy

JCA retrieves engines by transformation name. To enable agility, applications can map an approved profile to a transformation and provider. The example below shows an allowlist in config code; production systems may load signed configurations or governed registries.

```java
import java.security.GeneralSecurityException;
import java.security.Provider;
import javax.crypto.Cipher;

enum CryptoProfile {
    STORAGE_V2
}

final class CryptoPolicy {
    private CryptoPolicy() {}

    static Cipher createCipher(CryptoProfile profile, Provider approvedProvider)
            throws GeneralSecurityException {
        if (approvedProvider == null) {
            throw new GeneralSecurityException("Approved provider is unavailable");
        }

        String transformation;
        switch (profile) {
            case STORAGE_V2:
                transformation = "AES/GCM/NoPadding";
                break;
            default:
                throw new GeneralSecurityException("Unsupported crypto profile");
        }
        return Cipher.getInstance(transformation, approvedProvider);
    }
}
```

This snippet maps a stable profile name to a transformation using a startup-initialized and policy-checked provider. The classic `switch` syntax preserves compatibility with older Java versions. It omits nonce, tag, key management, AAD, and data version checks, which belong in a complete encryption design. Never accept arbitrary `transformation` strings from clients, and never use a `catch` block to switch to weaker algorithms when a provider is absent.

Data metadata should persist the profile identifier or exact algorithm alongside a version, e.g., `formatVersion=2` and `algorithmId=AES-256-GCM`. On reads, the parser authenticates metadata, verifies read permission in policy, then instantiates the engine. Profile names here are internal; manage their mappings and lifecycles as part of the data schema.

## 11. Testing Algorithm Agility

A system is agile only when it proves it can transition, read legacy data, and reject invalid choices.

Required test categories:

1. **New algorithm tests:** generate keys, encrypt, decrypt, sign, and verify under the new profile with target environment providers.
2. **Compatibility tests:** read legacy data, validating formats, metadata, aliases, certificates, and supported protocol versions.
3. **Migration tests:** exercise batch conversion, checkpoints, retries, idempotency, and mid-run failure recovery.
4. **Downgrade tests:** submit metadata or negotiation messages proposing forbidden algorithms; confirm rejection without weak fallbacks.
5. **Rollback tests:** verify whether previous application builds can roll back safely after new data is written; never roll back by re-enabling forbidden algorithms.
6. **Performance tests:** measure CPU, memory, latency, throughput, and HSM load under the new algorithm or dual-generation operation.
7. **Recovery tests:** restore backups into a clean environment and confirm required providers and keys still read data within permitted windows.
8. **Audit tests:** confirm logs capture profile, algorithm, key version, provider, and result without logging key material.

Run tests against synthetic data or approved copies—never destroy production keys or mutate live data outside planned migrations. Save test results alongside code, policy, provider, and environment versions for reproducibility.

## 12. Managing Deprecation and Exceptions

Retirement workflows need clear ownership, milestones, and completion criteria. Policies may define statuses such as:

| Status | Meaning |
|---|---|
| `APPROVED` | Permitted for both creation and reading per policy scope |
| `DEPRECATED` | Functional but discouraged for new data; replacement planned |
| `READ_ONLY` | Forbidden for new data; allowed only to read/verify legacy data within scope |
| `BLOCKED` | Disallowed; every request must be rejected |
| `RETIRED` | Transition complete and support closed per policy |

Status names here are internal examples; what matters is well-defined semantics enforced consistently. Exceptions require an owner, justification, affected systems, compensating controls, expiration date, and approver. Never allow open-ended exceptions or use exceptions to re-enable forbidden algorithms system-wide.

## 13. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Hardcoding algorithms across modules | Changes are hard to synchronize and easy to miss | Centralize versioned profiles and policies |
| Storing only `AES` or `RSA` | Missing mode, padding, parameters, or version used | Store complete algorithm identifiers and required metadata |
| Accepting client-chosen algorithms | Attackers can force weak or disallowed algorithms | Server-side allowlists and authenticated negotiation |
| Backward compatibility with no end date | Legacy algorithms persist indefinitely | Enforce write-disable, read-disable, and retirement dates |
| Rotating KEKs while forgetting ciphertexts | DEKs are rewrapped while payload data stays on a weak cipher | Distinguish rewrap from re-encrypt and plan per layer |
| Destroying old keys before checking backups | Data recovery fails permanently | Verify backups/DR and every copy prior to destruction |
| Migrating data without checkpoints | Mid-run crashes leave partial or inconsistent records | Use checkpointed batches, idempotent retries, and count reconciliation |
| Testing only new execution paths | Legacy data or legacy partners silently break | Test legacy reads, new writes, downgrades, and recovery |
| Falling back on provider errors | Security degrades silently without visibility | Allow only approved fallbacks with explicit logging |
| Failing to inventory running algorithms | No visibility into migration completion | Combine inventory, telemetry, and migration reporting |

## 14. Implementation Checklist

Before deploying a system to production, confirm:

- [ ] An inventory exists covering algorithms, keys, providers, protocols, and dependent data.
- [ ] Every cryptographic purpose has an approved profile and allowlist.
- [ ] Data metadata records algorithm ID, key ID/version, and parameters needed for reading.
- [ ] Critical metadata is authenticated or bound into AAD/transcripts.
- [ ] Systems separate new creation permissions from legacy read/verify permissions.
- [ ] Migration procedures cover checkpoints, retries, reconciliation, and safe rollbacks.
- [ ] Separate transition plans exist for ciphertexts, wrapped DEKs, signatures, certificates, and protocols.
- [ ] No fallback or negotiation can weaken protection outside policy.
- [ ] Clear milestones exist for deprecation, write-disable, read-disable, and retirement.
- [ ] Compatibility, downgrade, performance, backup/DR, and auditing have been tested.
- [ ] Exceptions specify owners, compensating controls, and expiration dates.

Algorithm agility enables systems to keep protecting data as algorithms, providers, standards, and threat models evolve. This capability stems from maintaining visibility over cryptographic assets, identifying and versioning choices, separating read/write controls, migrating data under verification, and retiring legacy algorithms on schedule. An agile system proves it can adopt new selections cleanly while reliably rejecting retired ones.

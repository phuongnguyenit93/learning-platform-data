# Field-Level Encryption: Encrypting Specific Fields Aligned with Data Classification and Minimization

**Field-level encryption** is the practice of encrypting **the values of selected data fields**—such as identification numbers, account numbers, or contact details—rather than relying solely on full-disk, table, or network connection encryption. The goal is to establish an additional **protection boundary between where data is stored and where original values are genuinely permitted to be used**: someone authorized to read a database copy or backup does not necessarily gain the ability to read sensitive contents if they lack decryption permissions and key access.

This lesson belongs to the **Encryption** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module scope covers designing **classification and data minimization** policies from inventory, sensitivity labels, processing purposes, and sharing scopes through **masking, collection limits, retention, data deletion, and protecting logs, copies, and test data** across the lifecycle. Within that scope, field-level encryption is **a safeguard for data that must exist**, not an excuse to collect more, retain longer, grant broader access, or bypass user rights.

> **Core takeaway:** **Collect and keep only necessary fields; when storing sensitive fields is mandatory, protect them with appropriate access controls and encryption; decrypt only for an authorized action, purpose, recipient, and scope.** Encryption does not equal anonymization, does not automatically prevent leaks inside decrypting applications, and does not replace a lawful basis for processing.

**Learning objectives:** Distinguish field-level encryption from TLS, TDE, masking, tokenization, and hashing; select fields to encrypt using threat models; understand AEAD/AES-GCM, nonces, and AAD; design envelope encryption and KMS; implement service-layer encryption/decryption with authorization checks; manage searching, key rotation, migrations, logs, caches, backups, retention, and deletion; test technical failures and misuse; and build deployment policies by record type, classification, and purpose.

## 1. Why Does an Encrypted Database Still Need Extra Protection?

Different encryption layers protect **different boundaries**:

| Layer | When Does It Protect? | What Does It Not Protect Automatically? |
| --- | --- | --- |
| **TLS in transit** | Data moving over securely configured connections. | Plaintext after the server receives/decrypts it. |
| **Disk/volume encryption** | Storage device is stolen or disk bytes are read outside valid mechanisms. | Principals authorized to read via the running OS/database still see content. |
| **Transparent Data Encryption (TDE)** | Data files and certain backups/pages per DB mechanics. | Valid DB queries normally return plaintext to authorized principals. |
| **Backup encryption** | Backup files or snapshots outside recovery sessions. | Users authorized to decrypt/restore and query the DB can see data. |
| **Field-level encryption** | Selected columns/attributes remain ciphertext in storage and on non-decrypting paths. | Applications authorized to decrypt, plaintext logs, XSS, or misauthorized endpoints. |
| **Client-side/end-to-end encryption** | Can narrow which intermediaries ever see plaintext, depending on key ownership. | Decrypted clients and compromised endpoints remain exposed. |

Example: a `customers` table stores `email` and `national_identifier`. TDE protects the DB files on disk. Yet an SQL dump captured from a privileged DB session may still hold plaintext. If the application encrypts `national_identifier` **before INSERT**, a DB dump may show only ciphertext for that field—provided **decryption keys do not sit in the same compromised boundary** and attackers cannot call the decrypting service.

**Never promise that field-level encryption stops every DBA or app-compromising attacker.** A DBA may not read ciphertext without keys, yet can alter data or create exploit paths; an attacker executing code inside a decrypt-authorized service can retrieve plaintext. Define realistic threat models.

## 2. Threat Model Before Choosing Algorithms

Do not start with "encrypt every column with AES." Map assets, adversaries, plaintext paths, and access permissions.

| Question | Examples to Record |
| --- | --- |
| **Which assets?** | Identification numbers, payout accounts, addresses, integration secrets, case contents. |
| **Where do they reside?** | Source DB, replicas, warehouse, indexes, events, logs, backups, caches, exports. |
| **Who needs the raw value?** | Payment service, staff performing a specific action, an approved connector. |
| **Who does not need the raw value?** | Analytics, testers, dashboard viewers, DB readers lacking decrypt rights. |
| **What can adversaries do?** | Grab DB snapshots, read logs, exploit SQL injection, compromise services, access cloud IAM. |
| **Where are the keys?** | KMS/HSM, authorized services, clients; who can unwrap/decrypt? |
| **Which outputs can leak?** | JSON responses, stack traces, tracing, caches, BI exports, logs, clipboards. |
| **Which operations on ciphertext are needed?** | Readback, exact matching, joins, prefix search, sorting, aggregation. |
| **How must deletion/rotation work?** | Deleting by record, tenant, key version, and backups. |

### Three Common Threat Models

1. **Database/backup exposed without keys**: application-layer field encryption substantially reduces readability of selected fields.
2. **User holds wrong API permissions or bypasses object-level authorization**: encryption **does not help** if the API decrypts and returns plaintext; enforce RBAC/ABAC, PEPs, field projections, and testing.
3. **Application or KMS identity compromised**: attackers can abuse decryption rights, requiring limits on key usage, actions, volumes, networks, and alerting; never treat encryption as "still safe" in this scenario.

Measure each goal against **concrete attack paths**. "Database is encrypted" describes configuration, not proof that data is minimized or leak-proof.

## 3. Distinguishing Encryption, Hashing, Masking, Tokenization, and Anonymization

| Technique | Is Original Data Recoverable? | Common Use | Limitations |
| --- | --- | --- | --- |
| **Encryption** | Yes, with keys and permissions. | Storing sensitive values needing readback. | Plaintext still exists during decryption; requires key management. |
| **One-way cryptographic hash** | Designed not to invert directly; low-entropy inputs can be brute-forced. | Integrity checks or approved matching designs. | Never use fast general hashes for passwords; use dedicated password hashing/KDFs. |
| **HMAC/blind index** | Not decrypted from the index, yet subject to frequency analysis and oracle probing. | Approved exact-match lookups. | Leaks equality; struggles with small domains; needs separate keys. |
| **Masking/redaction** | Shows partial text or strips content from outputs. | Support views, reduced exports. | UI masking never stops APIs from sending plaintext; masking is not anonymization. |
| **Tokenization** | Design-dependent; vaults may map tokens back to originals. | Replacing payment IDs or references in services needing no raw values. | Mappings/vaults still need protection and access control. |
| **Pseudonymization** | Re-linkable via mappings or auxiliary data. | Controlled individual-level analytics. | Does not automatically render data anonymous. |
| **Evaluated anonymization** | Aims to eliminate identifiability under context and criteria. | Reports/datasets no longer needing identity. | Hashing or encrypting one field alone does not prove anonymity. |

**Encryption does not delete data.** An individual's ciphertext, alongside keys or decryption paths, often remains personal data requiring purpose, permissions, and retention. If a task only needs daily order counts, **omit emails/ID numbers from the dataset**, rather than "encrypting them in case they're useful later."

### Passwords and Secrets Are Not One-Size-Fits-All Encryption Problems

Standard user login passwords require **salted password hashing with strong work factors**, not reversible AES so the app can "read passwords back." For API keys/credentials that truly must be reused, use secret managers/vaults with dedicated access policies rather than turning customer tables into secret stores.

## 4. Selecting Fields by Classification, Purpose, and Usability

Field-level encryption carries real costs: key management, monitoring, migrations, harder search, and plaintext remaining in authorized services. Choose fields based on **actual risk and need**.

| Illustrative Field | Purpose Potentially Requiring It | Suggested Design | Notes |
| --- | --- | --- | --- |
| `national_identifier` | Approved verification records. | Encrypt if storing and reading back is mandatory; separate decrypt rights. | Exclude from analytics/logs. |
| `bank_account_number` | Executing refunds or payouts. | FLE/tokenization with narrow permissions. | Use provider vaults when fitting; avoid storing extra copies if unneeded. |
| `delivery_phone` | Contacting during delivery. | Encrypt or use tokens/managed contacts; decrypt only inside delivery flow. | Post-delivery purpose may expire; assign dedicated retention. |
| `delivery_address` | Delivering the right order. | Encrypt sensitive fields when threat model requires; project per carrier. | Addresses can leak via manifests/shipping labels if uncontrolled. |
| `support_note` | Resolving a specific ticket. | Minimize content, strip secrets, consider encrypted payloads. | Free text hides unexpected PII; search/indexing needs dedicated design. |
| `payment_reference` | Transaction reconciliation. | Token/reference or encrypt per assessment; expose only to Finance. | Do not automatically treat identical to payment card data. |
| `aggregate_daily_count` | Approved dashboards. | May not need FLE if assessed non-sensitive. | Small groups can still pose inference risks. |
| `session_token` | Session authentication. | Govern via dedicated token/credential design. | Never log plaintext; encryption does not replace revocation. |

**Labels like `CONFIDENTIAL` or `RESTRICTED` signal protection needs**, not an algorithm choice. Some fields are better **deleted outright** than encrypted. In multi-purpose records, invoices, delivery contacts, and debug traces may each hold **different retention periods**.

## 5. Choosing Encryption Placement and Plaintext Boundaries

Assets can still leak if encrypted too late or decrypted too early.

### Encrypting at the Application Before Storage

```mermaid
flowchart LR
    INPUT["Controlled input source"] --> VALID["Validate, minimize, authorize collection"]
    VALID --> ENC["App service: encrypt sensitive field"]
    KMS[("KMS / key policy")] --> ENC
    ENC --> DB[("DB: ciphertext + safe metadata")]
    DB --> READ["Authorized service read"]
    KMS --> READ
    READ --> PDP["Purpose + record + field permission"]
    PDP --> DEC["Decrypt inside trusted boundary"]
    DEC --> OUT["Minimal approved response"]
```

This flow is illustrative; **permissions must be verified before using keys or returning data**, and decryption must never be treated as unconditional. Write paths must also avoid saving plaintext in ORM caches, audit tables, queues, or exceptions prior to encryption.

### Common Placement Options

| Encryption Placement | Strengths | Cautions |
| --- | --- | --- |
| Client/device before sending | Intermediary servers may never see plaintext if key ownership fits. | Recovery, sharing, search, and key management are harder; compromised clients still leak. |
| Application/service | Controls fields and purposes; ciphertext stored in DB. | Service can decrypt; logs, memory dumps, APIs, and search indexes must be protected. |
| ORM converter/interceptor | Increases consistency across repositories. | Easily bypassed via raw queries/ETL or auto-decrypted for unauthorized callers. |
| Database column encryption function | SQL-integrated, convenient for some workflows. | DB may see keys/plaintext; superusers, UDFs, backups/logs, and roles need tight review. |
| TDE/disk | Protects storage/backups per product capability. | Cannot replace FLE when DB readers must see only ciphertext. |

**TDE + FLE + TLS** can coexist because they guard different boundaries. Yet multiple encryption layers **cannot fix** `GET /customers/{id}` lacking object authorization or services logging plaintext.

## 6. Envelope Encryption and KMS Architecture

**Envelope encryption** commonly uses:

- **Data Encryption Key (DEK):** symmetric key encrypting values/sets of values.
- **Key Encryption Key (KEK):** key protecting/wrapping DEKs, typically governed by KMS/HSM.
- **Encrypted DEK (wrapped DEK):** stored alongside ciphertext without storing plaintext DEKs.
- **Key ID/version:** reference to the key/version needed to unwrap or decrypt.
- **Policy/IAM:** determines which workloads may call `GenerateDataKey`, `Decrypt`/unwrap, rotate, disable, or audit.

```mermaid
flowchart TD
    A["Authorized application"] --> B["KMS: obtain plaintext DEK + wrapped DEK per policy"]
    B --> C["AES-GCM encrypt field values with DEK"]
    C --> D[("DB: ciphertext + nonce + wrapped DEK + key ref")]
    D --> E["Authorized reader"]
    E --> F["KMS unwrap DEK per IAM"]
    F --> G["AES-GCM decrypt + verify tag/AAD"]
    G --> H["Return permitted fields only"]
```

The diagram **does not imply every encryption requires a KMS call**; implementations may cache DEKs inside controlled scopes/durations or use DEKs per record, field, tenant, or batch. Decisions depend on scale, KMS API limits, blast radius, rotation, and trust models.

### Privilege Separation

- Writers may hold **encrypt** capability without decrypting all fields.
- Readers must verify **action + purpose + tenant/record/field scope** before exercising decrypt rights.
- DBAs with DB query permissions do not automatically hold KMS unwrap rights.
- KMS administrators do not automatically gain rights to read business records.
- Backup restore operators do not automatically gain rights to restore into dev or export plaintext.

**Never store plaintext DEKs alongside ciphertext in unprotected locations.** If master keys sit in shared environment variables across all services or inside source repositories, boundary separation breaks down severely.

## 7. AEAD: Confidentiality and Authenticity of Encrypted Content

A widely suitable primitive for encrypting values is **authenticated encryption with associated data (AEAD)**, such as **AES-GCM** via vetted cryptographic libraries.

Properly used AEAD provides two properties:

1. **Confidentiality:** plaintext cannot be read without the key.
2. **Ciphertext and AAD integrity/authenticity:** tampering with ciphertext/AAD causes authentication to fail with negligible bypass probability under proper settings.

**GCM does not prevent replay on its own**: a valid ciphertext from an older record version can still be re-attached unless the system verifies record versions, lifecycle states, or anti-replay controls. Nor does GCM prove the decrypting subject is authorized.

### Payload Structure

```text
encrypted_field = {
  format_version,
  algorithm_id,           # e.g. AES-256-GCM
  key_reference,          # not the plaintext key
  nonce_or_iv,            # may be stored publicly; must obey uniqueness rules
  ciphertext_with_tag,    # auth tag usually appended to AEAD output
  optional_wrapped_dek,
  metadata_for_aad_rebuild
}
```

Algorithms, format versions, and key references must be **validated against allowlists**; never let clients pick "no encryption." For AES-GCM, typical configurations use a **96-bit (12-byte) nonce** and **128-bit tag**. Nonces need not be secret, yet **must never be reused with the same key**; reuse catastrophically breaks security.

Never design new cryptographic primitives or alter parameters by guesswork; select libraries, providers, and modes per your system's cryptographic policy.

## 8. AAD: Binding Ciphertext to Trusted Context

**Associated Authenticated Data (AAD)** is data **authenticated but not encrypted**. Using AAD ensures ciphertext cannot be transplanted to another record, tenant, or field and still decrypt validly under verified context.

Example AAD for a stored value:

```text
aad_v1 = canonical_encode({
  tenant_ref: "tenant_demo",
  stable_record_ref: "customer_demo_027",
  field_id: "bank_account_number",
  field_schema_version: 3,
  encryption_domain: "customer_payout"
})
```

**Critical conditions:**

- AAD must be built from **trusted server-side metadata**, never arbitrary `tenant_id` values from HTTP bodies.
- Encoding must be **canonical and unambiguous**, e.g., length-prefixed or canonical CBOR; never concatenate strings without safe delimiters.
- AAD must be **stable**: if record ID/tenant/field names change, old ciphertext fails decryption under new AAD; controlled migration is needed.
- Never pack full sensitive values into AAD because **AAD is not confidential**.
- Never use AAD in place of record-level authorization: AAD binds ciphertext to context, **not deciding who may view it**.
- If anti-replay or anti-rollback is required, check **versions/sequences at a trusted source of truth**; a valid GCM tag alone is insufficient.

### Nonce Uniqueness and Key Usage Limits

A 96-bit random nonce from a CSPRNG suits workloads with bounded scale/key partitioning, yet **collision risk rises with encryption count under the same key**. At high throughput or multi-writer setups, enforce per-key encryption caps, sound nonce allocation, and rotation plans per library/policy guidance. **Never claim "12 random bytes are infinitely safe."**

Nonces **are not passwords or secrets**; they must remain intact for decryption. Never use timestamps, record IDs, or unsynchronized local counters unless **uniqueness across the entire key usage domain** is proven.

## 9. Designing Schemas for Storing Field Ciphertext

Source tables should not merely add `encrypted=true`. Each sensitive field needs metadata enabling decryption, rotation, and traceability without storing plaintext.

Example JSON for a field:

```json
{
  "enc_version": 1,
  "algorithm": "AES-256-GCM",
  "key_ref": "kms_key_ref_demo_v4",
  "nonce_b64": "BASE64_RANDOM_NONCE_PLACEHOLDER",
  "ciphertext_tag_b64": "BASE64_CIPHERTEXT_PLACEHOLDER",
  "aad_schema": "customer_payout_aad_v1"
}
```

**Base64 strings are placeholders, not valid ciphertexts.** Production systems must also manage wrapped DEKs/DEK references for envelope encryption. Key IDs are not keys. Avoid storing sensitive raw AAD inside payloads if it exposes unneeded metadata; store only how to reconstruct AAD from trusted sources.

### Illustrative PostgreSQL Schema

```sql
CREATE TABLE protected_customer_fields (
    tenant_ref TEXT NOT NULL,
    customer_ref TEXT NOT NULL,
    field_id TEXT NOT NULL,
    record_version BIGINT NOT NULL,
    encryption_format SMALLINT NOT NULL,
    algorithm_id TEXT NOT NULL,
    key_ref TEXT NOT NULL,
    wrapped_dek BYTEA,
    nonce BYTEA NOT NULL,
    ciphertext_and_tag BYTEA NOT NULL,
    aad_schema TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_ref, customer_ref, field_id),
    CHECK (octet_length(nonce) = 12),
    CHECK (octet_length(ciphertext_and_tag) >= 16)
);
```

This is an **illustrative schema**, incomplete for production: foreign keys, tenant/RLS policies, algorithm/key-state validation, rotation, idempotency, source binding, ACLs, backups, encrypted search, and version concurrency must be added. `ciphertext_and_tag` expands beyond plaintext due to the tag; plan column/index sizing accordingly.

**Never treat `CHECK (octet_length(nonce)=12)` as proof nonces don't collide.** Uniqueness depends on the entire nonce-generation process under each DEK, not just table constraints.

## 10. Key Scope: Keys by Service, Tenant, Record, or Field?

| Granularity | Advantages | Disadvantages and Trade-Offs |
| --- | --- | --- |
| One DEK across many fields/records | Minimal metadata and KMS calls. | Huge blast radius; requires very tight nonce/rotation controls. |
| Per-tenant DEK | Separates customer domains; simplifies some governance. | Large tenants generate high volume; key compromise affects many records. |
| Per-record DEK | Isolates blast radius per DEK; supports per-record lifecycles. | Larger metadata/wrapping and lifecycle overhead. |
| Per-field/record DEK | Smallest blast radius; supports narrow key disposal. | Massive key/reference counts; complex operations. |
| Separated by purpose/domain | Distinguishes fulfillment, finance, identity verification. | Requires coordinated key policies, identities, and migrations. |

No single choice fits every project. **Key granularity must match access models, throughput, KMS costs, deletion plans, backups, and rotation**, never sensitivity tier alone.

### What Metadata Should Be Kept?

- Allowlisted `encryption_format_version` and `algorithm_id`.
- `key_ref` and wrapped DEK if used.
- `nonce`, ciphertext, and tag.
- `aad_schema_version` and trusted record/field references.
- `rotation_state` or migration version where needed.
- `retention/source lineage`, owner, and purpose references.
- **Never** store raw DEKs, plaintext, HMAC secrets, or KMS credentials next to ciphertext.

### Field-Linked Policy Metadata

Rather than letting developers individually decide which fields get decrypted, maintain a **field-protection registry** linking classification, purpose, key domain, AAD schema, and actions. This **design-oriented YAML** is illustrative, not live config for KMS or Spring Boot:

```yaml
field_protection_policy:
  id: customer_payout_fields_v3
  owner: finance_data_governance
  status: APPROVED
  asset_ref: customer_payout
  classification: RESTRICTED
  field_id: bank_account_number
  purpose_refs:
    - PAYOUT_EXECUTION
    - APPROVED_PAYOUT_INVESTIGATION
  storage:
    format_version: 1
    algorithm: AES-256-GCM
    envelope_key_domain: payout_customer_domain
    aad_schema: customer_payout_aad_v1
    nonce_policy_ref: approved_unique_nonce_strategy
  permissions:
    encrypt_workload_refs:
      - payout_write_service
    decrypt_actions:
      - EXECUTE_APPROVED_PAYOUT
      - VIEW_PAYOUT_ACCOUNT_EXCEPTION
    default_disclosure: OMIT
    raw_export_allowed: false
  indexing:
    equality_lookup: DISABLED
  lifecycle:
    retention_policy_ref: payout_record_retention_v2
    crypto_erasure_review_required: true
  review_triggers:
    - purpose_change
    - field_or_schema_change
    - key_policy_change
    - data_recipient_change
```

**Never treat client-submitted YAML as authoritative.** Registries require owners, approvers, versions, and edit permissions; services verify references against trusted sources. `nonce_policy_ref` means nothing without an enforced, verified nonce strategy; `algorithm` must come from an allowlist. A highly labeled field that **doesn't need storing** should still be dropped during minimization rather than allowed merely because it's encrypted.

## 11. Java JCE Encryption and Decryption: An Illustrative Primitive

This snippet illustrates **AES-GCM with a 12-byte nonce, 128-bit tag, and AAD**. It is an **isolated cryptographic primitive**, not a full business flow: callers still must fetch `SecretKey` securely from key services, build **canonical AAD** from trusted metadata, verify permissions, and avoid logging plaintext.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class FieldAead {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    public record EncryptedField(
            String algorithm, String keyRef,
            String nonceB64, String ciphertextTagB64) {}

    public static EncryptedField encrypt(
            byte[] plaintext, byte[] trustedCanonicalAad,
            SecretKey dek, String trustedKeyRef
    ) throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce); // uniqueness under same key must be managed

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(trustedCanonicalAad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedField(
                "AES-256-GCM",
                trustedKeyRef,
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextAndTag)
        );
    }

    public static byte[] decrypt(
            EncryptedField field, byte[] trustedCanonicalAad,
            SecretKey authorizedDek
    ) throws GeneralSecurityException {
        if (!"AES-256-GCM".equals(field.algorithm())) {
            throw new GeneralSecurityException("Unsupported format");
        }
        byte[] nonce = Base64.getDecoder().decode(field.nonceB64());
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce");
        }

        byte[] encrypted = Base64.getDecoder()
                .decode(field.ciphertextTagB64());
        if (encrypted.length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Invalid payload");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, authorizedDek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(trustedCanonicalAad);
        return cipher.doFinal(encrypted); // verifies authentication tag
    }
}
```

**Mandatory limitations and additions:**

1. `SecretKey` must be an **AES-256 key** per policy; code does not check `dek.getEncoded().length` (some providers disallow key export).
2. `trustedKeyRef` must link to the true DEK/KEK, never chosen arbitrarily by clients. Unwrapping/authorization are **omitted from this snippet**.
3. `trustedCanonicalAad` must verify matching record/tenant/field via canonical structure, never self-declared HTTP data.
4. Random nonces are **just one strategy**; usage/key caps and cross-writer uniqueness policies remain required.
5. On tag mismatch, `doFinal` throws an authentication exception (e.g., `AEADBadTagException`). Never return partial plaintext or fall back to plaintext.
6. `Base64.getDecoder()` can throw `IllegalArgumentException` on malformed input; callers must handle format errors without **exposing payload contents**.
7. Enforce input size caps and validate payload version/algorithm/key state to prevent resource exhaustion.
8. Plaintext sits in buffers/heap during processing; Java `byte[]` can be cleared best-effort afterward, yet JVM/GC copies aren't guaranteed erased. Avoid keeping plaintext in entities/caches/traces longer than needed.
9. Avoid `String` for ultra-sensitive secrets where byte buffers work; still address crash dumps, heap snapshots, and session lifecycle.
10. Never derive keys directly from passwords via `new SecretKeySpec(password.getBytes(), "AES")`. Use dedicated key management, and proper KDFs if password-derived keys are specifically required.

**Key lesson:** Correct cryptographic primitives are a **small fraction** of field-level encryption; end-to-end correctness depends on plaintext boundaries, decryption rights, key management, data flows, and disposal.

## 12. Decrypt Permission Differs from Ciphertext Read Permission

Someone holding `SELECT` on a ciphertext column does not necessarily hold decryption rights. Conversely, if a service decrypts and hands data to everyone holding `READ`, field-level encryption **fails to guard against API flaws**.

### Two-Decision Model

1. **Read ciphertext permission:** may the service access the stored record?
2. **Decrypt and disclose permission:** which subject/action/purpose/field may view or receive plaintext?

| Subject | Read Ciphertext | Use DEK/KMS Decrypt | Receive Plaintext |
| --- | --- | --- | --- |
| DB backup operator | May need backup access. | Not by default. | Not by default. |
| Shipping adapter | Assigned shipments only. | May need contacts in workflow. | Only fields/contacts needed for delivery. |
| Finance report worker | Scoped reconciliation data. | Only fields strictly needed for task. | No full customer profile by default. |
| Analytics aggregator | Typically needs no encrypted PII fields. | Should not be granted by default. | No. |
| Support view summary | API fetching summary fields. | No contact decrypt needed if viewing status only. | No. |
| Support exception action | Specific approved record/ticket. | Can grant decrypt through controlled service. | Only exact field, duration, and recipient. |
| KMS administrator | Administer policies/key lifecycles. | No automatic data-plane read rights. | Not by default. |

**Separating IAM/KMS from application authorization:** App rules can check tenant, assignment, and purpose; KMS IAM checks service principals, keys, and encryption contexts per provider support. If KMS sees only a `service_role` unaware of end users, **the application must enforce authorization before invoking decryption**, monitor decrypt counts, and keep plaintext out of out-of-scope channels.

### Why Should Masking Happen Before Decryption When Possible?

If the UI needs only the last four digits of an account number, maintain a **separately designed and classified hint** where valid, instead of decrypting the full value on every request. Hints remain personal/linkable data requiring purpose and retention; never create hints unnecessarily.

## 13. Service Decryption in Spring Boot: Authorize Before Exposing Values

A sound flow:

- Verify **actor identity, tenant, and record assignment**.
- PDP evaluates action `VIEW_PAYOUT_ACCOUNT` or `CONTACT_CARRIER`, purpose, key domain, and field.
- PEP allows decryption only when decision is `PERMIT` and obligations are satisfied.
- Decrypt inside a narrowly scoped service; avoid serializing `Entity` objects holding plaintext.
- Build a **permitted-fields-only DTO**; exclude plaintext from logs/events/caches.
- Re-check grant/record versions immediately before disclosure when TOCTOU protection is needed.

Spring Boot pseudocode:

```java
PayoutAccountView getPayoutAccount(
        AuthenticatedActor actor, String payoutRef) {

    PayoutMetadata meta = payoutRepository.loadAuthorizedMetadata(
        actor.verifiedTenant(), payoutRef
    );

    if (meta == null ||
        !recordAuthorization.canViewPayout(actor, meta)) {
        throw new AccessDeniedException("Resource unavailable");
    }

    PolicyDecision decision = pdp.evaluate(
        DataUseRequest.forField(
            actor.subjectRef(),
            actor.verifiedTenant(),
            meta.recordRef(),
            meta.recordVersion(),
            "VIEW_PAYOUT_ACCOUNT",
            "APPROVED_PAYOUT_WORKFLOW",
            "bank_account_number"
        )
    );

    if (!decision.permitsAction() ||
        !decision.allMandatoryObligationsSupported()) {
        throw new AccessDeniedException("Action denied");
    }

    EncryptedFieldValue stored = payoutRepository.loadEncryptedField(
        meta.recordRef(), meta.recordVersion(), "bank_account_number"
    );

    // Key reference is verified against trusted encryption metadata.
    // AAD is rebuilt from stable server-side record/tenant/field metadata.
    byte[] plaintext = authorizedFieldCrypto.decryptForDecision(
        stored, meta, decision
    );

    try {
        return payoutViewFactory.minimumApprovedView(plaintext, decision);
    } finally {
        java.util.Arrays.fill(plaintext, (byte) 0); // best effort only
    }
}
```

**This example is permission-flow pseudocode**, not a complete Spring component. `minimumApprovedView` must not retain buffer references after clearing, and returned strings/DTOs remain sensitive at clients. Never describe `Arrays.fill` as guaranteeing every byte in the JVM is erased; restrict crash dumps and heap access.

### Preventing Decrypt Privilege Abuse

- Enforce **rates/quotas** on decryption per action/tenant/subject where suitable.
- Distinguish `VIEW_MASKED`, `VIEW_FULL`, `EXPORT`, and `DECRYPT_BULK`.
- Re-evaluate whenever roles, tickets, record owners, labels, or retention states change.
- Never let clients specify `key_ref` or `aad` to create a "decrypt oracle."
- Audit metadata, reason codes, and decision IDs; never log plaintext, DEKs, or sensitive encryption contexts.
- For ultra-sensitive actions, consider step-up authentication, dual control, or reviewers per policy.
- If KMS/permission services fail, **never fall back to returning cached plaintext**.

## 14. Database and API Limitations of Field-Level Encryption

Field-level encryption prevents standard SQL operations directly on plaintext.

| Need | Why Is It Hard? | Design Options |
| --- | --- | --- |
| `WHERE email = ?` | AES-GCM nonces yield distinct ciphertexts for identical plaintext. | Dedicated blind index/token if equality lookup is genuinely required. |
| `LIKE '%abc%'` / prefix | Ciphertext preserves no substring structure. | Separate authorized/minimized search index, or drop the query feature. |
| `ORDER BY encrypted_field` | Encrypted bytes do not preserve plaintext sort order. | Sort on a less sensitive field or use a reviewed specialized query design. |
| `SUM/AVG` | DB cannot read underlying numbers to aggregate. | Compute aggregates in an authorized pipeline and store minimal outputs. |
| `JOIN ON encrypted_field` | Randomized ciphertext lacks deterministic equality. | Use internal surrogate references/tokens. |
| Unique email/phone | DB cannot detect duplicates across randomized ciphertexts. | Uniqueness on a blind index after evaluating leakage risks. |
| Search in documents | Plaintext OCR/indexes can expose source-protected data. | Search schemas/ACLs, minimal redacted indexes, or skip indexing that field. |
| Bulk export | Requires decrypting many records at once. | Separate actions + approvals, quotas, per-record authz, and export controls. |

**Never rebuild plaintext in a search table to "restore features"** without governing permissions, classification, and retention; doing so defeats encryption isolation.

## 15. Blind Indexes for Equality Search: Benefits and Risks

A **blind index** is a deterministic value enabling exact-match lookups over encrypted fields, usually via **HMAC with a dedicated index key** over normalized input.

Conceptual example:

```text
encrypted_email = AEAD_Encrypt(enc_key, email, trusted_aad)
normalized_email = approved_normalize(email)
email_lookup = HMAC(index_key, domain || normalized_email)

Store:
  encrypted_email, email_lookup, encryption_key_ref, index_key_version
```

This is a **logical pattern**, not a single universal function:

- **Index keys must be separate from encryption keys**, with domain separation and secret-grade governance.
- Normalization (case, Unicode, whitespace, international phone format) is a **business decision**; flawed normalization causes false collisions or missed matches.
- HMAC output can serve as an index with appropriate length and collision policies; never truncate to a few bytes to "save space" without risk analysis.
- Identical inputs yield identical indexes, leaking **equality and frequency**. Never treat blind indexes as anonymous.
- For **small/guessable domains** (gender, region codes, booleans, small status sets), equality/frequency leakage is especially severe and cannot be justified merely by using HMAC.
- Anyone able to use HMAC/decrypt as an **oracle** can probe values; restrict query capabilities and request rates.
- Rotating blind index keys can require **rebuilding indexes** across many records with transition windows.

**Prefer internal surrogate IDs** whenever possible. To join orders to customers, use a scoped `customer_ref` rather than joining on encrypted emails. If business needs no PII equality lookups, **do not create blind indexes**.

## 16. Why Deterministic Encryption Is Not Simply "Turn It On to Query"

Some technologies support **deterministic** encryption so identical plaintext produces identical ciphertext. This enables equality queries yet:

- Leaks **which two ciphertexts share identical values**.
- Over small domains or skewed distributions, leaks info via frequency/inference.
- Is vulnerable if attackers supply chosen inputs and observe resulting ciphertexts.
- Does not safely support prefix/range/sort queries.
- Requires primitives and modes specifically vetted for the use case; **never force AES-GCM into deterministic mode with a fixed nonce**.

**Reusing AES-GCM nonces is dangerous and is not valid deterministic encryption.** For equality searches, try surrogate references, tokenizers/vaults, or blind indexes with clear threat models first; use purpose-built deterministic encryption only after leakage review and approval.

### Do Not Treat "Order-Preserving Encryption" as a Free Solution

Techniques preserving ordering/comparisons can leak substantial data structure and carry complex security trade-offs. For reporting/analytics, it is usually better to **process within an authorized boundary and output minimal aggregated results**, rather than forcing ciphertexts to support arbitrary SQL operators.

## 17. Designing Events, APIs, and Service Boundaries Against Indiscriminate Decryption

A `customer_updated` event should not broadcast raw `national_identifier` simply because the source service holds decrypt rights. Statistical consumers typically need different metadata.

```mermaid
flowchart TD
    SRC[("DB: encrypted identity field")] --> CORE["Identity service with narrow decrypt rights"]
    CORE -->|"Scoped authorized use"| OPS["Approved business operation"]
    CORE -->|"Minimal reference event"| BUS["Event bus"]
    BUS --> ANA["Analytics consumer: no raw PII"]
    CORE --> AUD[("Audit: ref + outcome only")]
    CORE --> IDX[("Optional controlled lookup index")]
    SRC --> BK[("Encrypted backup / replica")]
```

**Checkpoints to review**:

1. Web/API responses: do they return plaintext or out-of-scope hints?
2. Message brokers: do events carry raw fields, or linkable ciphertexts/metadata?
3. Dead-letter queues: do error handlers attach plaintext alongside encrypted payloads?
4. Retries/replays: can unapproved new consumers decrypt messages?
5. Search/warehouses: are plaintext copies built in staging tables or indexes?
6. Tracing: are fields injected into span baggage or query parameters?
7. Data exports/backups: are decrypted values accidentally written to CSV/Excel?
8. Non-production: are keys or ciphertexts alongside IAM key rights copied to staging?

**Encrypt once at write** does not make downstream steps safe; whenever a service can decrypt, every **egress path** must be controlled.

## 18. Unstructured Data: JSON, Documents, and Nested Fields

A JSON column may hold nested structures and fields with different classifications. "Encrypting the entire document" vs. "encrypting one field" yields different trade-offs.

| Scenario | Design Approach | Notes |
| --- | --- | --- |
| JSON with email, phone, preferences | Encrypt selected sensitive fields or split tables by purpose. | Schema version and canonical paths matter for AAD. |
| Free-text support notes | Minimize input, filter/flag secrets, consider encrypting whole note if needed. | No fixed field taxonomy; full-text search is complex. |
| Contract PDF | Encrypt object or components per file architecture; generate redacted copies for sharing. | PDF metadata, text layers, and previews can still leak PII. |
| XLSX export | Avoid generating raw workbooks when projections suffice. | Hidden sheets, pivot caches, external links, and comments. |
| OCR and thumbnails | Derived from protected documents. | Must carry dedicated classifications, ACLs, retention, and deletion. |
| Vector embeddings | Represent source text numerically. | Not anonymous by default; indexing/retrieval can disclose information. |

If full file contents are encrypted in object storage, preview/OCR workers may need to decrypt; outputs must receive **equivalent or review-verified protection matching classification**. **Encrypting source files while leaving previews/OCR public is a severe anti-pattern.**

### AAD for Nested Fields

Avoid binding AAD to volatile JSON paths if schemas rename/move fields; use **stable semantic field IDs** and schema versions. When splitting documents or moving tenants, **validly decrypt under old AAD, verify permissions, and re-encrypt under new AAD**. Never copy ciphertext and alter external metadata to "move a field" bypassing tag checks.

## 19. Data Minimization Remains the Step Before Encryption

Principled workflow:

1. **Define purposes** requiring each field at each stage.
2. **Minimize collection** and avoid unneeded copies.
3. **Classify data categories/labels**, assigning owners and sharing channels.
4. **Assess threat models** for data that must be stored.
5. **Encrypt at appropriate boundaries** with key/purpose/tenant bindings.
6. **Verify decryption permissions per action**, returning projections/aggregates/hints.
7. **Manage retention, deletion, copies, and key lifecycles**.
8. **Test** that no out-of-scope plaintext storage or egress path exists.

### Business Example

Analytics wants weekly refund rates. Instead of copying and encrypting `customer_name`, `bank_account`, and `support_notes`:

- Use a data contract containing only `week`, `refund_count`, `paid_count`, `amount_minor`, `currency` with reviewed scope and aggregation.
- If a transaction needs inspection, use an authorized per-record **drill-down action**.
- Do not grant warehouse or BI query roles decrypt keys by default.
- Never store emails/phones "for easy future joins" once the purpose excludes them.

**Not collecting data carries lower risk than collecting and encrypting it** when unnecessary. Field-level encryption supplements controls for data that cannot be omitted.

## 20. KMS/HSM: Key Governance and Usage Rights

Mandatory governance controls:

| Control | Goal |
| --- | --- |
| Key generation | Strong keys from trusted randomness matching provider/algorithm. |
| Key storage | Never hardcode or commit keys to Git/configs; avoid co-locating with ciphertext. |
| IAM/key policy | Limit `encrypt`, `decrypt/unwrap`, `rotate`, `disable`, `delete` per service/role. |
| Environment isolation | Separate key domains/identities across prod, staging, test; never copy prod keys to dev. |
| Key purpose/domain | Identity-verification keys must not automatically serve analytics. |
| Key rotation | Versioning, migration/read-compatibility, rollbacks, and telemetry. |
| Key backup/recovery | Key recovery plans avoiding loss of data still required. |
| Deletion/destruction | Approval workflows, legal/DR checks, and evidence; no arbitrary destruction. |
| Auditing | Log minimal key ref/action/subject/result; no plaintext/keys/tokens. |
| Alerting | Sudden decrypt spikes, new grants, KMS policy drift, unexpected disabled keys. |

**KMS access rights differ from data read rights:** KMS evaluates principals and key policies; the application checks users/tenants/records/purposes. To counter "service allowed to decrypt everything," apply key granularity, domain-isolated services, and provider encryption-context constraints where supported.

### When Keys Are Unavailable

If KMS times out, never:

- Skip encryption and write plaintext to DB.
- Fall back to a hardcoded key in source code.
- Bypass authorization and serve from a plaintext cache.
- Push raw sensitive inputs into DLQs for retry.

Instead, classify errors and apply **bounded retries/backoff**, pending/quarantine jobs, and clear ops procedures; fail closed for sensitive tasks, measure availability, and avoid data loss or unprotected writes.

## 21. Key Rotation: Rewrap and Re-Encryption Differ

**Key rotation** involves at least two distinct cases:

1. **Rotating KEK/wrapping keys**: encrypted DEKs can be **rewrapped** without re-encrypting every field, if supported by KMS/provider and policy.
2. **Rotating DEKs/data keys**: ciphertexts must be **decrypted and re-encrypted** with new DEKs, new nonces, and suitable AAD—a more sensitive operation.

A system may also use provider-versioned KMS keys and keep decrypting old ciphertexts with matching key material until migration runs. Never assume "clicking Rotate in the console re-encrypts every row"—that depends on primitives and DEK management.

### Versioned DEK Rotation Workflow

```mermaid
flowchart TD
    A["Inventory records by key_ref/version"] --> B["Approve rotation policy & risk"]
    B --> C["Dry run / subset / backup recovery plan"]
    C --> D["Read old ciphertext + trusted AAD"]
    D --> E["Authorized decrypt with old DEK"]
    E --> F["Encrypt under new DEK + fresh unique nonce"]
    F --> G["Atomic/conditional update expected record version"]
    G --> H["Verify decrypt, tag, AAD and payload invariants"]
    H --> I{"All records & copies migrated?"}
    I -- "No" --> J["Track pending / retry / reconcile"]
    J --> D
    I -- "Yes" --> K["Confirm retention & recovery dependencies"]
    K --> L["Retire old key only after authorized review"]
```

**Never destroy old keys as soon as write configs switch to new keys**, since legacy records, queues, caches, exports, or backups still need decryption for obligations/recoverability. Nor keep legacy keys forever lacking owners, scopes, and reviews.

### Dual Read / Single Write

A common migration pattern **writes new data under the new key version** while **reading permitted historical versions** during transition. Readers rely on trusted `key_ref` metadata to select keys—**never brute-forcing all keys** or relaxing format validation on failure.

Monitor record percentages by version, tag/AAD errors, KMS throughput, latency, records still requiring old keys, and restore tests for legacy snapshots.

## 22. Changing AAD, Tenant/Record IDs, and Schema Migrations

AAD binds ciphertext to context. When changing:

- `field_id` or field names.
- Stable record identifiers.
- Tenants during an authorized data migration.
- AAD structure/format versions.
- Encryption domains and key policies.

…you **cannot simply update metadata** and expect decryption to succeed. Run a **controlled migration**:

1. Verify user/service authorization on source and target.
2. Read ciphertext with **trusted old AAD** and old key ref.
3. Decrypt inside an authorized boundary.
4. Re-encrypt with **new AAD** and policy-compliant keys/nonces.
5. Write atomically with expected versions or transactions.
6. Verify decryption, integrity, and new format version without logging plaintext.
7. Reconcile indexes, search, backup/read compatibility, and versions.
8. Retire legacy AAD/formats only after assessing data and recovery obligations.

**Never bind AAD to mutable fields like display names** if renaming breaks decryption for millions of records. Use **stable lifecycle-managed IDs**, and design formal workflows for genuine ID changes.

## 23. Pitfalls When Migrating Plaintext to Encrypted Fields

Legacy systems often hold columns like `bank_account_number_plain`; rolling out FLE in production requires planning to avoid leaks or data loss.

### Illustrative Backfill Workflow

1. **Inventory**: identify all fields/sources/replicas/exports/logs/indexes containing plaintext.
2. **Threat model and permissions**: grant migration workers dedicated scoped, time-bound identities.
3. **Prepare schema** for encrypted fields and versions; ensure DB migrations don't copy plaintext into audits.
4. **Controlled dual-write** or transaction strategies preventing skew between old and new values.
5. **Batched backfill** with rate limits, key usage caps, nonce correctness, and idempotency.
6. **Compare** via verification checks strictly inside authorized boundaries; never export plaintext dumps for external diffing.
7. **Switch reads** to ciphertext and guard against legacy plaintext reads.
8. **Drop plaintext columns** and legacy write paths after verifying cutover.
9. **Reconcile copies**: caches, indexes, events, search, warehouses, ETL, exports, staging, and logs.
10. **Backup/restore plan**: recognize pre-cutover snapshots **still hold plaintext** and govern them via schedules/restore isolation.
11. **Key/version monitoring**: track decryption failures, backlogs, and safe rollback plans.

**Never drop plaintext columns before verifying encrypted data reads cleanly**, yet do not keep them indefinitely "just in case." Set clear overlap windows, owners, access restrictions, and migration completion criteria.

### Idempotency on Retries

If a migration worker retries the same record, never encrypt ciphertext a second time and overwrite incompatibly. Use **state/version markers** and conditional updates; if the record changed mid-migration, re-read and re-evaluate rather than overwriting fresh values with stale data.

## 24. Plaintext in Memory, Caches, Logs, Traces, and Crash Dumps

Fields encrypted in the DB can still appear elsewhere after decryption:

| Location | Leak Example | Control |
| --- | --- | --- |
| JVM heap / crash dumps | `String` or DTOs holding full data in snapshots. | Limit lifetimes, heap dump permissions, crash artifact policies, and retention. |
| Application logs | `logger.debug("customer={}", entity)`. | Never log raw entities; minimal structured metadata. |
| Exception handlers | Stack traces printing request bodies/ciphertexts/key refs in excess detail. | Safe error codes; keep content out of client responses and logs. |
| Tracing/APM | Span attributes carrying phone, email, URL keys. | Filter/redact sensitive attributes; avoid payload tracing. |
| Caches | Plaintext values serialized into Redis/shared caches. | Avoid caching plaintext; where needed enforce scoping, TTL, permissions, and encryption. |
| Messages/events | Producers pushing decrypted fields onto analytics topics. | Schema allowlists, consumer purposes, and permissions. |
| Exports | Out-of-scope CSV/XLSX/PDF holding raw values. | Produce only needed derivatives for verified recipients with retention. |
| Search/OCR | Indexes built from raw plaintext. | Omit fields or govern indexes with proper ACLs/retention. |
| Test/staging | Production encryption cloned with identical keys to dev. | Separate environments, keys/IAM; prefer synthetic data. |
| CI/build artifacts | Fixtures, console logs, failure snapshots. | Use synthetic test data; control logs and artifact retention. |

**Structured audit example** (plaintext-free):

```json
{
  "event": "sensitive_field_decrypt_denied",
  "actor_ref": "support_demo_8",
  "tenant_ref": "tenant_demo",
  "record_ref": "customer_demo_027",
  "field_id": "bank_account_number",
  "action": "VIEW_PAYOUT_ACCOUNT",
  "decision_ref": "decision_demo_91",
  "reason_code": "PURPOSE_NOT_APPROVED",
  "outcome": "DENIED"
}
```

IDs can still link to individuals; audits maintain separate classification and retention. Never log raw key material, PII-laden encryption contexts, tokens, leading/trailing digits beyond need, or full `encrypted_field` payloads just for debugging. Logging algorithms, versions, operation IDs, latency, and classified error types is acceptable.

### Tag Verification Failures Must Be Handled as Data Incidents

When an AES-GCM authentication tag fails, causes include tampered ciphertext, wrong AAD, wrong key, corruption, or migration bugs. **Never ignore failures or return empty strings as valid values**, never fall back to ECB/CBC, and never skip tag checks. Fail securely, record metadata, quarantine affected records, and monitor data integrity operationally.

## 25. Backups, Replicas, and DR: Does Field Encryption Solve Everything?

Field-level encryption keeps ciphertext protected in **replicas, dumps, backups, or object exports** when those paths do not decrypt. Still, risks remain if:

- **Pre-migration backups** still hold plaintext.
- **Key-service/config backups** hold credentials or unwrap permissions.
- Replicas/warehouses are populated by ETL pipelines that **decrypt prior to syncing**.
- KMS keys are disabled or unrecoverable while snapshots still need reading.
- DR environments receive overly broad decrypt permissions "to restore quickly."
- Event replays reintroduce raw plaintext or old permission states post-recovery.
- Search indexes and previews hold plaintext rather than being encrypted like DB fields.

### Restore Reconciliation

Suppose at day D0 a snapshot captures ciphertext under key v1; at D1 a user validly requests deletion and the record is disposed; at D2 the system restores from D0. If APIs open immediately, the record **resurrects** and services holding key v1 can decrypt it again.

Procedures must:

1. Restore into an **isolated environment**, restricting IAM/KMS decrypt per DR plan.
2. Verify key versions and decrypt rights needed to validate integrity/restore.
3. Reapply the **deletion/restriction ledger** and post-snapshot policy/role/label changes.
4. Reconcile search, indexes, caches, events, exports, and derived data.
5. Run restore drills simulating invalid AES-GCM tags, disabled keys, and deleted records.
6. Open serving traffic only once **data integrity, permissions, retention, and encryption** all pass.

**Never destroy legacy keys merely because new writes use new keys** while valid data in recovery windows still requires decryption. Conversely, never keep unneeded keys indefinitely without owners/retention or privilege separation.

## 26. Retention, Deletion, and Crypto-Erasure

When a record's purpose expires, ciphertext **must not be considered "deleted"** merely because content is unreadable. Retention covers **ciphertexts, key references, token mappings, search indexes, exports, logs, backups, and copies** according to lawful basis, record type, and linkability.

### Distinct Actions

| Action | What Happens | Limitations |
| --- | --- | --- |
| Delete record/field ciphertext | Ciphertext leaves active serving storage. | Copies/backups/indexes may remain. |
| Revoke decrypt permission | Principal can no longer call KMS/app decrypt. | Keys remain; other authorized principals can still decrypt. |
| Disable key | Blocks operations per provider/policy. | May be reversible; not equivalent to destruction. |
| Destroy DEK/KEK | Aims to render data under that key undecryptable (crypto-erasure). | Depends on **all key/material copies**, backups/escrow, and key scope. |
| Remove blind index/token mapping | Reduces value lookup/linkability. | Other copies may still link records. |
| Restrict access | Retains record while halting unauthorized processing purposes. | Not deletion. |
| Delete export/derived copy | Purges a copy within governed scope. | Recipients who downloaded files may still hold them. |

**Crypto-erasure (erasure by key destruction)** can help if key scope is narrow and **all decryptable key material copies are proven gone**, including backups, wrapped DEKs, caches, escrow, and recovery mechanisms. **Destroying a shared KEK can wipe an entire tenant/dataset**; never use it to erase one person when valid records share the key. Key destruction can also violate preservation holds, DR needs, and investigative obligations.

A strategy may combine **record deletion, derived-copy disposal, and per-record DEK destruction** when approved, while evaluating data sources and applicable legal requirements. Never declare "crypto-shredding always equals legal erasure across all jurisdictions" or "ciphertext is no longer personal data."

### Copy Governance Diagram

```mermaid
flowchart TD
    S["Source encrypted field"] --> REP[("Replica / backup / snapshot")]
    S --> IDX[("Controlled index / blind index")]
    S --> APP["Authorized decrypt at service"]
    APP --> EXP[("Minimal export artifact")]
    APP --> LOG[("Audit metadata only")]
    APP --> CACHE[("Avoid plaintext cache")]
    S --> DELETE["Retention/disposition coordinator"]
    DELETE --> IDX
    DELETE --> REP
    DELETE --> EXP
    DELETE --> AUD["Verification and restore reconciliation"]
```

The diagram shows **potential copy locations**, not that immutable backups allow instant per-record purging. When immutable snapshots cannot be edited, apply approved retention and **reapply deletions/restrictions post-restore** before serving.

## 27. Protecting Export Files and Post-Decryption Sharing

A user permitted to decrypt a field in the app is not automatically authorized to **export files containing that field**. Export permissions require independent evaluation:

| Factor | Question |
| --- | --- |
| Action | Are `VIEW_HINT`, `VIEW_FULL`, `EXPORT_SUBSET`, and `SHARE_EXTERNAL` distinct? |
| Recipient | Is identity/channel approved, and can download links be forwarded? |
| Rows | Strictly records within which tenant/case/period? |
| Fields | Can account/phone numbers be omitted or replaced with tokens/hints? |
| Version | Is the export verified against exact artifact versions post-decrypt? |
| Format | Do CSV/PDF/XLSX files contain hidden fields, formula injection, or out-of-scope metadata? |
| Storage | Are files created private by default with encryption/ACLs/retention? |
| Links | Are expiry, revocation, and grant vs. artifact deletion semantics clear? |
| Copies | Have caches, CDNs, downloads, recipient copies, and backups been assessed? |

**A system using DB FLE that generates plaintext `full-customers.csv` behind long-lived bearer links undermines its protections.** If partners only need transaction references to confirm payments, send approved tokens/references instead of raw bank account numbers.

## 28. Performance and Operational Impacts

Field-level encryption adds overhead across **CPU, payload metadata, KMS calls, queries/indexing, key lifecycles, and support/debugging**. Measure performance on realistic workloads:

| Component | Possible Impact | Controls |
| --- | --- | --- |
| Encrypt/decrypt | CPU, memory, and buffer-copy overhead. | Benchmark by field size and throughput; skip decrypt when aggregates suffice. |
| KMS calls | Network latency, throttling, cost, availability dependencies. | Envelope encryption, controlled DEK caching, TTL limits, policy quotas. |
| DB storage | Nonces/tags/versions and wrapped DEKs expand rows. | Pick balanced key granularity and clean schemas. |
| Index/search | Randomized ciphertext breaks plain equality/range queries. | Redesign queries, surrogate IDs, or threat-modeled indexes. |
| Backup/DR | Must preserve key versions and restore metadata. | Runbooks, restore drills, separated rights, and retention. |
| Rotation | Backfills, dual reads, large migrations, and verification. | Canaries, idempotency, throughput caps, monitoring. |
| Incident response | Harder diagnosis with ciphertext alone. | Audit metadata and synthetic repros; never log raw data. |

**Never chase lower latency by pre-decrypting all fields and caching plaintext app-wide.** Optimize by **minimizing decrypted data, redesigning projections, using tokens/references, batching properly**, and sizing KMS calls against risk.

### Availability and Consistency

KMS unavailability can break workflows. Plan recovery, KMS quotas, backoffs, and clear error responses. Yet **availability never justifies turning off encryption or skipping tag checks**. If records can encrypt yet fail decryption due to missing keys, quarantine/review them per business criticality—never overwrite data with nulls.

## 29. Threat Detection and Auditing for Encrypted Data

KPIs counting only "how many fields are encrypted" **are insufficient**. Track permissions, decryption paths, and actual plaintext exposure.

| Metric / Signal | Meaning | When to Investigate |
| --- | --- | --- |
| `encrypted_field_coverage` | Ratio of mandatory fields/assets encrypted at sources and new copies. | Sensitive fields remain plaintext or use invalid formats. |
| `plaintext_copy_inventory_coverage` | Are events/logs/exports/indexes inventoried? | New copies lacking owners, encryption, or ACLs. |
| `kms_decrypt_by_service_purpose` | Operation counts by domain/identity. | Decrypt spikes outside business schedules. |
| `raw_field_view_attempts` | Frequency of full-value view requests. | Support roles requesting raw contacts without tickets. |
| `aead_authentication_failures` | Tag/AAD/key mismatches and corruption. | Spikes during migrations or signs of data tampering. |
| `nonce_reuse_or_generation_errors` | Failures in nonce strategies/key usage caps. | Critical incident; halt key reuse pending review. |
| `key_version_distribution` | Ciphertext shares across key/format versions. | Unexpected legacy-key dependencies or stalled migrations. |
| `kms_policy_drift` | Key policies/IAM changed outside approvals. | New principals holding broad decrypt rights. |
| `field_scope_violations` | APIs/exports emitting fields outside obligations. | Mapper/DTO/schema edits introducing leaks. |
| `decrypt_denied_rate` | Requests failing purpose/tenant/action checks. | Abuse attempts or misconfigured policies. |
| `plaintext_log_findings` | Synthetic markers detected in logs/traces. | DB encrypted yet raw payloads logged. |
| `restore_integrity_failure` | Snapshots/keys/record states mismatch post-restore. | Halt serving until resolved. |
| `expired_sensitive_artifacts` | Files/derived copies surviving past retention. | Cleanup and key deletion/reconciliation. |

**Minimal audit example:**

```json
{
  "event": "field_decryption_enforced",
  "actor_ref": "payment_service_demo",
  "asset_ref": "customer_payout",
  "record_ref": "customer_demo_027",
  "field_id": "bank_account_number",
  "purpose_ref": "PAYOUT_EXECUTION",
  "policy_version": 12,
  "key_ref": "payout_key_domain_v4",
  "outcome": "PERMIT"
}
```

Never log plaintext, raw DEKs, tokens, bearer URLs, or full ciphertexts in audits. Key refs and record refs still leak metadata; enforce dedicated access/retention and narrow audit reader scopes.

## 30. Testing: Positive, Negative, Tamper, and Lifecycle

Tests must verify **encrypt/decrypt primitives, usage permissions, and all storage/output paths**. Use clearly marked synthetic data instead of real records.

| Test Case | Input / Behavior | Expected Outcome |
| --- | --- | --- |
| **AEAD roundtrip** | Encrypt and decrypt with matching key/AAD. | Recovers exact original bytes. |
| **Ciphertext tamper** | Flip one ciphertext byte. | Tag verification fails; returns no data. |
| **Tag tamper** | Flip trailing tag byte. | Decryption rejected. |
| **AAD tenant mismatch** | Decrypt tenant A ciphertext with tenant B AAD. | Decryption fails. |
| **AAD field mismatch** | Copy `bank_account` ciphertext to `phone`. | Decryption fails under proper AAD binding. |
| **AAD schema migration** | Read with legacy AAD after schema change. | Proper versioned/migration handling; never use wrong AAD. |
| **Nonce uniqueness** | Stress/multi-writer tests per key usage design. | Strategy obeys uniqueness constraints and key caps. |
| **Unsupported algorithm** | Client/DB record holds `algorithm=NONE`. | Fails securely; zero plaintext fallback. |
| **Key disabled/missing** | Reader cannot fetch DEK. | Controlled error/quarantine; never wipes data arbitrarily. |
| **Key role isolation** | DB reader lacks KMS permission. | Cannot decrypt sensitive content. |
| **Authorized yet wrong purpose** | Actor allowed status requests raw account decrypt. | Denied. |
| **Cross-tenant API** | Tenant A user requests tenant B record. | Rejected before disclosure; leaks no resource existence. |
| **Stale approval** | Policy/label/assignment changed post-grant. | Re-evaluated; stale permissions cannot decrypt. |
| **Masking obligation fail** | DTO projection fails to execute. | Never returns raw full field. |
| **Blind index frequency** | Predictable/heavily duplicated dataset. | Leakage risk reviewed; never declared anonymous. |
| **Blind index key rotation** | Index key rotated. | Versioned rebuild/migration; equality queries remain consistent. |
| **Key rotation while reading** | Concurrent access during migration. | Version-aware/idempotent; no loss of fresh updates. |
| **Partial backfill** | Job fails mid-batch. | Safe retry; no double encryption or unbounded plaintext retention. |
| **Raw export attempt** | User with summary view tries `EXPORT_ALL`. | Denied/reviewed; generates no file. |
| **Event/log leak** | Synthetic marker in input payload. | Absent from logs, DLQs, tracers, and out-of-scope events. |
| **Object metadata** | Export file holds hidden text layers/comments. | Blocked from release if holding out-of-scope data. |
| **Pre-migration backup** | Restoring snapshot still carrying plaintext columns. | Isolated env; controlled cleanup/migration prior to serving. |
| **Restore deleted record** | Snapshot holds validly deleted data. | Reapplies deletions/restrictions before serving. |
| **Crypto-erasure key scope** | Attempting to destroy a shared DEK. | Guard detects impact on retained records. |
| **KMS unavailable** | Network timeout during encrypt/decrypt. | Never writes plaintext or falls back to hardcoded keys. |
| **Malformed Base64** | Undecodable field input. | Safe format error leaking no contents. |
| **Data minimization** | Analytics job needs revenue totals only. | Never decrypts PII or stores raw customer fields. |

### Security Invariants

```text
A. Sensitive field plaintext never reaches unapproved storage or consumer.
B. Encrypt operations use approved AEAD mode and unique nonce per key.
C. Decrypt succeeds only with valid key, tag, trusted AAD and authorization.
D. Approval of VIEW_SUMMARY never implies VIEW_RAW or EXPORT.
E. No mandatory field or tenant scope is bypassed by DB/ORM/worker shortcuts.
F. KMS failure never triggers plaintext fallback or hardcoded emergency key.
G. Rotation/migration preserve integrity, versions and recovery dependencies.
H. Deletion/restriction propagate to controllable derived copies and restores.
I. Logging, tracing and audit do not contain plaintext or usable secrets.
J. Field-level encryption never justifies unnecessary collection or retention.
```

**Note:** Testing nonce uniqueness via random sampling cannot **prove zero collisions mathematically**; pair tests with formal reviews of nonce strategies, entropy, volume caps, parallel writers, and key limits.

## 31. Common Anti-Patterns and Misconceptions

**"Enabling TDE gives us field-level encryption."** TDE protects storage files, while authorized DB queries still return plaintext.

**"Data is AES-encrypted in the DB, so any API can return the full record."** If services decrypt and serve unauthorized users, FLE does not stop data leaks.

**"Encrypting everything equals data minimization."** Unneeded data should never be collected, transmitted, or stored rather than merely encrypted.

**"Use a fixed AES-GCM nonce per account so we can search it."** Reusing nonces under the same key destroys security; it is not a search mechanism.

**"Skip tag checks when load spikes."** Disabling AEAD verification destroys authenticity guarantees.

**"AAD is secret, so storing phone numbers in AAD is fine."** AAD is authenticated, **not encrypted**.

**"Putting keys in env vars separates them enough from ciphertext."** If services, CI logs, or backups hold both env vars and DB dumps, boundaries weaken; prefer controlled key services/IAM.

**"Since fields are encrypted, blind indexes leak nothing."** Equality, frequency, and query oracles still leak information.

**"Hashing phone numbers with SHA-256 anonymizes them."** Phone numbers are easily brute-forced or linked; fast unkeyed hashes do not protect small domains or anonymize.

**"KMS admins hold master keys so they should view all customers."** Key administration and data-plane access must stay separated.

**"AES-256 is secure, so key rotation and backup keys aren't needed."** Key lifecycles, nonce management, and DR remain mandatory.

**"Rotating a key in KMS automatically re-encrypts all rows."** KEK rotation, rewrapping, and DEK re-encryption are distinct operations.

**"Deleting a key always equals deleting a record."** Depends on key granularity, key copies, and retained obligation data.

**"Ciphertext in events/embeddings needs no governance."** Metadata, linkability, and decryption rights still require control over derived copies.

**"DB is encrypted, so logging phones for debugging is okay."** Logs create new plaintext copies defeating the protection goal.

**"If KMS fails, temporarily save plaintext and encrypt later."** Creates exposure windows and uninventoried copies; design fail-secure handling.

**"Encrypting via ORM converters covers every egress path."** Raw SQL, ETL, batch jobs, entity serialization, logs, and indexes can bypass converters.

**"Moving a tenant only requires updating the tenant ID next to ciphertext."** AAD binding will fail; perform controlled migrations.

## 32. Case Study: Encrypting Refund Payout Accounts and Delivery Contacts

**Hypothetical scenario:** An e-commerce platform stores `orders`, `customer_profiles`, `refund_payouts`, `shipments`, `support_tickets`, and `analytics_events`. Portions copy into a warehouse and test environments. Databases have TDE and TLS. Current state:

- `refund_payouts.bank_account_number` is stored plaintext, appearing in backups and error dumps.
- `GET /customers/{id}` serializes full entities while Support hides account digits only via CSS.
- Finance periodically exports full refund-recipient CSVs for reconciliation despite needing only payment references, amounts, and statuses.
- Shipping partners receive manifest files carrying phones/addresses for **many unassigned orders**.
- Warehouse and DLQs hold full customer update payloads.
- Developers propose encrypting all columns with AES-GCM using a fixed nonce derived from `customer_id` for searchability, storing keys in shared environment variables copied to staging.
- Some records carry retention obligations; some delivery contacts are past delivery purpose; backups must serve DR.

### Tasks

1. Write a **threat model** covering database dumps, insiders, app takeovers, and exports.
2. Determine **which fields to keep/drop**, choosing among omission, tokenization, masking, and FLE.
3. Design key granularity by purpose/tenant/record, identifying who holds decrypt rights.
4. Propose a ciphertext schema with `algorithm`, `key_ref`, `nonce`, `tag`, and AAD.
5. Explain why **customer-ID-fixed nonces** under a DEK cause dangerous reuse.
6. Design authorization for `VIEW_PAYOUT_ACCOUNT` and `GET_ASSIGNED_SHIPMENT` across tenant/record/field/action.
7. Propose equality search for Finance looking up specific accounts, evaluating blind index leakage.
8. Plan plaintext-to-ciphertext migration including backfill, dual-write, cutover, and legacy backups.
9. Identify remaining **plaintext leak paths** post-FLE: CSS masking, APIs, CSVs, DLQs, warehouse, logs, test clones.
10. Write a rotation/recovery plan for DEK or KMS policy changes.
11. Distinguish deleting ciphertext records from key revocation, crypto-erasure, and backup retention.
12. Define at least eight negative tests and five KPIs proving effectiveness without breaking operations.

### Reference Solution Guidance

| Issue | Proper Design | Rationale |
| --- | --- | --- |
| Refund payout account | If reading back is required, AEAD FLE with KMS; only payout service decrypts. | DB dumps hold neither plaintext nor keys; purpose-scoped rights. |
| Finance reconciliation | Export `payment_ref`, `amount_minor`, `currency`, `status` per period. | Raw account numbers unneeded in routine reconciliation reports. |
| Support UI | Server-side API projections; return approved summaries/hints only. | CSS hiding never stops network payload leaks. |
| Carrier | Return contacts/addresses strictly for assigned shipments via scoped APIs. | Never distribute full manifests of unrelated customers. |
| Analytics | Aggregates/field allowlists; strip phones/accounts and raw notes. | FLE never legitimizes excess data copies. |
| Non-production | Synthetic fixtures and isolated prod/staging key domains. | Never copy ciphertext alongside decrypt rights into test. |
| Account search | Prefer surrogate tokens/references; if blind index needed, use dedicated HMAC key and review leakage. | Randomized AEAD does not support equality queries. |
| Key rotation | Versioned ciphertexts/DEKs, new writes use new keys, verified migrations. | Avoid losing records/backups still under obligations. |
| Retention/erasure | Handle sources/derived copies, preserve obligated records, DR reconciliation. | Destroying shared KEKs cannot selectively erase single customers. |

**Minimum negative tests:** Tampered tag; cross-tenant AAD; nonce strategy breaking uniqueness; Support requesting raw account; unauthorized bulk export; new schema field leaking into DTOs; KMS timeout triggering plaintext fallback; DLQ retaining phone marker; legacy snapshot serving deleted record; migration misreading v1/new keys; key deletion wiping obligated invoices.

**Success criteria:** Field-level encryption must prove **protection of storage boundaries and copies**, while decrypt-capable services remain constrained by action, purpose, and record. Minimizing excess data, governing logs/exports, and enabling safe recovery/deletion are co-equal criteria alongside choosing AES-GCM.

## 33. Field-Level Encryption Implementation Checklist

- [ ] Data inventory, field taxonomy, classifications, and purposes exist for all fields in scope.
- [ ] Unneeded fields removed before deciding to encrypt.
- [ ] Threat model covers DB dumps, backups, DBAs, APIs, app compromise, KMS, and egress.
- [ ] TLS/TDE/storage encryption clearly distinguished from app-level FLE and client-side encryption.
- [ ] For data needing readback, approved AEAD primitives/libraries chosen; zero custom crypto.
- [ ] Strategy guarantees **nonce uniqueness under same key**, key usage limits, and multi-writer testing.
- [ ] AAD is canonically built from trusted tenant/record/field/context, omitting secrets and excess data.
- [ ] Format/algorithm/key/AAD versions and metadata suffice for decryption/migration.
- [ ] Key references are not raw keys; encrypted DEKs/KEKs managed via KMS/HSM or suitable services.
- [ ] Key domains separated by purpose/tenant/record matching threat model and operational capacity.
- [ ] IAM/KMS separates encrypt, decrypt/unwrap, rotation, disable/delete, and audit rights.
- [ ] Application authorization checks subject/action/purpose/tenant/record/field before decrypting.
- [ ] PEPs enforced in APIs/DBs/exports, not merely CSS masks or hidden UI buttons.
- [ ] Unneeded fields omitted; masked hints generated only when tasks require them.
- [ ] Bulk decryption, raw/export rights, and usage anomalies are bounded and monitored.
- [ ] AES-GCM authentication failures fail securely without skipping tags or falling back.
- [ ] Blind indexes use separate keys/domains with reviewed equality/frequency leakage; never declared anonymous.
- [ ] Zero fixed-nonce GCM or custom deterministic/range-preserving crypto.
- [ ] Search/analytics/ML architectures minimize data without creating out-of-purpose plaintext mirrors.
- [ ] Events, CDC, DLQs, caches, search, OCR, previews, exports, and tracing checked for plaintext paths.
- [ ] Java/ORM code never logs raw entities, keys, sensitive `String`s, or exposes crash artifacts.
- [ ] Prod/staging/test isolate IAM, key domains, and networks; synthetic data preferred.
- [ ] Migrations/backfills implement canaries, idempotency, version guards, rollbacks, and plaintext removal.
- [ ] Rotation distinguishes KEK rewrapping from DEK re-encryption; old keys retired only once no valid dependencies remain.
- [ ] Key failures never write plaintext or use hardcoded fallbacks.
- [ ] Key backups/recovery and restore drills preserve availability/RPO/RTO.
- [ ] Retention governs ciphertexts, token mappings, blind indexes, and derived assets—not just plaintext.
- [ ] Crypto-erasure claimed only after assessing key/material scopes and all copies.
- [ ] Snapshot restores reapply deletions/restrictions, labels, authorizations, and key states before serving.
- [ ] Audits/metrics record minimal references and outcomes; never raw payloads/keys/tokens.
- [ ] Negative tests cover tampering, AAD mismatches, stale versions, cross-tenant, disabled keys, log leaks, legacy backups, and bulk exports.
- [ ] Owners accountable for key lifecycles, access reviews, retention, incident response, and periodic verification.

## 34. Summary

**Field-level encryption** establishes an additional protection boundary for **specific values that must be stored and used**. When applied at the proper boundary, databases, replicas, or backups retain ciphertext instead of plaintext; however, decrypt-capable components remain bound by **subject, action, purpose, tenant/record/field scope, and time**.

Quality designs combine **threat modeling, data minimization, AEAD/nonces/AAD, key hierarchies and KMS, versioned ciphertexts, PEP authorization, leakage-reviewed queries/indexes, rotation/migrations, plaintext controls in logs/caches/exports, retention, and restore reconciliation**. No AES algorithm guarantees safety if applications serve raw fields unlawfully or retain excess copies across the system.

**The end goal is not "encrypt as much as possible,"** but **keeping only needed data, encrypting the right parts requiring protection, decrypting only for authorized purposes and actors, and governing keys, copies, and lifecycles so neither leaks nor accidental data loss occur**.

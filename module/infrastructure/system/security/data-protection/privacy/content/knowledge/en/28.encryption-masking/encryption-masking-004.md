# Field-Level Encryption: Encrypting Data at the Field Level

## 1. Context and Learning Objectives

In personal data processing systems, a customer record may contain both public and sensitive information: customer ID, display name, phone number, address, national ID number, or payment details. **Field-level encryption** is the practice of selectively encrypting individual data fields before storage while decrypting only the fields required for an authorized business operation.

This topic belongs to the **Encryption and Data Masking** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Field-level encryption contributes to protecting privacy throughout the data lifecycle: specifying usage purposes, minimizing collected information, restricting who can read data, controlling sharing, retention periods, and deletion once the purpose ends. It is a technical measure under the **Privacy by Design** approach, which must be combined with authorization, transparent notice, data lifecycle governance, and privacy impact assessments.

After this lesson, learners will be able to:

- Explain field-level encryption and distinguish it from disk encryption, database encryption, TLS, masking, hashing, and tokenization.
- Select the right fields to encrypt based on sensitivity, processing purpose, and threat model.
- Design encryption/decryption flows with **authenticated encryption**, centralized key management, and least-privilege access.
- Recognize limitations regarding searching, indexing, logging, data analytics, backups, key rotation, and data deletion.
- Incorporate security requirements into product design and privacy impact assessments.

## 2. What Is Field-Level Encryption?

**Field-level encryption** is a technique that encrypts the value of one or more selected fields before writing to storage, and decrypts them only when the processing principal passes permission checks and has a legitimate purpose. A record may contain encrypted fields and unencrypted fields side by side.

Example of a `customers` table:

| Field | Example raw value | Suggested storage method | Reason |
|---|---|---|---|
| `customer_id` | `cus_2048` | Keep as technical identifier, control access | Supports data relations and routing; can still link to an individual |
| `display_name` | `Customer A` | Consider encryption by purpose and sensitivity | Do not assume every display name carries the same risk |
| `phone` | `+84901234567` | Encrypt at field level | Contact data, can be abused if exposed |
| `national_id` | `012345678901` | Encrypt at field level, strictly restrict reads | Sensitive identifier, easily leads to fraud |
| `email_lookup` | Keyed lookup token | Create only when exact search is genuinely needed | Supports lookup without storing plaintext for indexing |
| `created_at` | Creation timestamp | Depends on need; not necessarily encrypted | Needed for retention limits, though can still reveal behavior |

Values in the table are illustrative only; actual classification must rely on business context and re-identification risk when combining multiple fields.

An encrypted value is typically accompanied by **metadata**: format version, algorithm, key identifier (`key_id`), nonce/IV, and ciphertext with authentication tag. This metadata is usually not secret, yet still needs protection against unauthorized tampering and must not inadvertently contain plaintext personal data.

### 2.1. How Does It Differ from Other Protection Layers?

| Measure | Primary protection scope | Limitations to remember |
|---|---|---|
| TLS/HTTPS | Data in transit between connection endpoints | Does not protect plaintext after the app receives it or before the app sends it |
| Full-disk encryption / TDE | Files, disks, physical copies, and data at the storage layer | Legitimate queries via DB usually still see clear data; compromised DB accounts can read content |
| **Field-level encryption** | Values of selected fields, including across multiple stored data copies | Applications or services with decryption permissions can still expose data |
| Masking / redaction | How data is displayed or exported, such as `******4567` | If plaintext exists in the DB or logs, UI masking does not protect the underlying source |
| Hashing | Generates a one-way digest, suitable for verification or matching in certain tasks | Values cannot be recovered; unkeyed hashes of low-entropy data can be guessed |
| Tokenization | Replaces sensitive values with tokens, mapped through a controlled token vault | The mapping vault/token service becomes a critical component requiring protection |

These layers **complement one another**. Field-level encryption does not replace TLS, authorization, data export controls, or masking on display.

## 3. Starting from Processing Purpose and Threat Model

You should not encrypt every field simply because a system holds personal data. Sound decisions must first answer: **why is the data needed, who can use it, for how long, and what happens if it is exposed?**

### 3.1. Key Design Questions

1. **Purpose:** Is it genuinely necessary to collect national ID numbers or detailed addresses? If only age verification is needed, can the verification result be stored instead of an ID document copy?
2. **Classification:** Which fields are identifying, contact, financial, health, or particularly sensitive data in the product's context? Which fields create re-identification risk when combined?
3. **Data consumers:** Which services need plaintext? Do support agents need the full phone number or only the last four digits? Can analytics use aggregated statistics?
4. **Outputs:** Do data fields enter logs, queues, caches, search indexes, export files, analytics warehouses, or third-party systems?
5. **Retention:** When the purpose ends or a valid deletion request arrives, which systems and copies hold the data?

The **data minimization** principle remains the top priority: data not collected will never have to be encrypted, shared, or deleted later. Encryption mitigates the impact when necessary data must be stored and processed.

### 3.2. Threat Model and Limitations

| Scenario | Field-level encryption can help | Mandatory accompanying controls |
|---|---|---|
| Attacker reads data tables via a compromised DB account | Encrypted fields do not show plaintext if keys lie outside DB permissions | Restrict DB permissions, isolate keys, monitor, and respond to incidents |
| Backups or stored data copies are leaked | Ciphertext limits disclosure of sensitive fields | Encrypt backups, control copying, and enforce copy retention limits |
| Staff have DB query access but no decryption permission | Cannot read encrypted fields via queries alone | Least privilege, separation of duties, auditing |
| Attacker compromises a service capable of calling decryption APIs | Protection is degraded or may be lost completely | Service authentication, purpose-based authorization, rate limiting, bulk-decryption detection |
| Application logs plaintext or sends it to a third party | Offers virtually no help once plaintext leaves the decryption point | Scrub sensitive data from logs, masking, egress and sharing controls |
| Both keys and encrypted data are compromised together | Data can be decrypted | KMS/HSM, permission separation, key governance, and incident response |

Thus, the protective scope of field-level encryption depends directly on **where decryption happens**, **where keys are held**, and **who is permitted to invoke decryption**. If an application holds both the data and static keys in source code or broadly accessible config variables, the protective benefit against application compromise narrows substantially.

## 4. Reference Architecture

```mermaid
flowchart LR
    U[User / data source] --> A[API: authenticate, check purpose, minimize data]
    A --> P[Personal data processing service]
    P -->|Request key per service permission| K[KMS / HSM]
    K -->|Data key or authorized operation| P
    P -->|Encrypt fields before writing| D[(Database: ciphertext + metadata)]
    D -->|Read encrypted value| P
    P -->|Check permission, decrypt needed fields| O[Purpose-specific output]
    O --> M[Masking or display minimization]
    P --> T[Plaintext-free audit log]
```

Write and read flows do not necessarily share permissions. A data-intake service may be allowed to **encrypt for storage** without being allowed to **arbitrarily decrypt**; a lookup service may see only masked values. In multi-tenant setups, ensure permissions and encryption contexts bind accurately to the tenant to reduce cross-access risk.

### 4.1. Write Flow

1. Verify the processing basis and stated purpose; collect only genuinely necessary fields.
2. Authenticate, validate input, and identify fields needing encryption per classification policy.
3. Obtain appropriate encryption capability or data keys from the key management system; never retrieve keys from the same data table being protected.
4. Encrypt the value using an authenticated algorithm, generate a fresh nonce per algorithm requirements, and bind the record context.
5. Write ciphertext, metadata, and timestamp/retention deadline; avoid writing plaintext into exceptions, logs, tracing, queues, or caches.

### 4.2. Read Flow

1. Authenticate the caller and verify **field-level permissions**, usage purpose, tenant, and target record.
2. Read the ciphertext; only authorized services may request decryption.
3. Verify integrity upon decryption. If authentication checks fail, reject returning data and log a security event; never attempt to auto-repair ciphertext.
4. Return minimal information: for example, support staff see `*******4567` while an SMS-sending workflow is permitted to use the full number briefly.
5. Record audit logs including which actor/service, which field, purpose, timestamp, and allow/deny result; **never log plaintext or keys**.

## 5. Choosing Algorithms and Using Keys Properly

### 5.1. Authenticated Encryption (AEAD)

For fields requiring plaintext recovery, common choices are **AES-GCM** or an AEAD algorithm supported by a trusted security library. AEAD provides two properties: keeping content confidential and detecting tampered data or mismatched contexts.

Inputs to an encryption operation typically include:

- **Plaintext:** the original value, such as a normalized phone number.
- **Data Encryption Key (DEK):** the data encryption key with restricted access permissions.
- **Nonce/IV:** a value that must satisfy the non-reuse requirement under the same key in AES-GCM; typically a 96-bit nonce generated by a secure random number generator, coupled with governance limiting encryption operation counts.
- **Additional Authenticated Data (AAD):** contextual data that is authenticated but not encrypted, e.g., `tenant_id`, `record_id`, field name, schema version, and `key_id`.

The output is **ciphertext and an authentication tag**; many libraries append the tag to the end of the ciphertext. During decryption, AAD must match the exact value used during encryption. Do not build your own encryption algorithms, do not use ECB, do not reuse AES-GCM nonces with the same key, and do not pick deterministic encryption merely for search convenience without assessing data pattern leakage.

For example, encrypting the same phone number twice with different nonces produces different ciphertexts. This is desirable behavior because it prevents someone reading the DB from recognizing two identical values via ciphertext. If exact search is required, a separate keyed index can be added as described in section 7.

### 5.2. Key Management and Envelope Encryption

Designs typically use **envelope encryption**:

1. The DEK encrypts field data at the application layer or a dedicated encryption service.
2. A **Key Encryption Key (KEK)** managed by KMS/HSM wraps the DEK; only the wrapped DEK is stored with metadata if the architecture requires storing it.
3. Only authorized services can unwrap the DEK or request KMS to execute appropriate encryption/decryption operations.

Distinguish **KEK rotation** (which may only require re-wrapping the DEK) from **DEK replacement** (which typically requires decrypting and re-encrypting the data). Key policy must define owners, scope by environment/tenant/data group, usage permissions, auditing, rotation, revocation, and legitimate recovery procedures. Do not use the same key for all purposes such as field encryption, index HMAC, and token signing.

If a system has multiple services, avoid distributing long-lived DEKs to all services. Prefer separated permissions for encryption and decryption, short usage sessions, minimizing memory holding plaintext, and mechanisms to monitor decryption volumes.

## 6. Implementation Example: Encrypting Customer Phone Numbers

Suppose a service stores phone numbers to send transaction notifications. Customer support only views the last four digits, the messaging service has permission to access the full number when a valid notification occurs, and the analytics team has no access to plaintext.

A stored record might look like the following (base64 values are **illustrative placeholders**, not active ciphertext):

```json
{
  "customer_id": "cus_2048",
  "tenant_id": "tenant_07",
  "phone_encrypted": {
    "v": 1,
    "alg": "AES-256-GCM",
    "kid": "kms-key-ref-03",
    "nonce_b64": "<base64 nonce>",
    "ciphertext_and_tag_b64": "<base64 ciphertext + tag>"
  },
  "phone_last4": "4567",
  "retention_until": "<policy-defined timestamp>"
}
```

`phone_last4` remains derived data that can aid identification in some contexts; store it only if needed for display and with an appropriate access policy. The last four digits can be derived in memory after decryption instead of stored long-term.

### 6.1. Python Code Illustrating AEAD Operations

The snippet below uses the `cryptography` library to encrypt and decrypt **a single value**. It assumes a 256-bit AES key has been provisioned by the key management system according to permissions; it does **not** model KMS authorization, key storage, or DB queries. In production products, those parts must be designed alongside security and operational testing.

```python
import base64
import json
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def make_aad(tenant_id: str, record_id: str, field: str,
             key_id: str) -> bytes:
    # Context components must remain stable from write time to read time.
    context = {
        "field": field,
        "key_id": key_id,
        "record_id": record_id,
        "schema_version": 1,
        "tenant_id": tenant_id,
    }
    return json.dumps(
        context, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def encrypt_field(value: str, *, key: bytes, key_id: str,
                  tenant_id: str, record_id: str, field: str) -> dict:
    if len(key) != 32:
        raise ValueError("AES-256 requires a 32-byte key")
    nonce = secrets.token_bytes(12)  # 96-bit; never reuse with the same key
    aad = make_aad(tenant_id, record_id, field, key_id)
    ciphertext_with_tag = AESGCM(key).encrypt(
        nonce, value.encode("utf-8"), aad
    )
    return {
        "v": 1,
        "alg": "AES-256-GCM",
        "kid": key_id,
        "nonce_b64": b64(nonce),
        "ciphertext_and_tag_b64": b64(ciphertext_with_tag),
    }


def decrypt_field(payload: dict, *, key: bytes, tenant_id: str,
                  record_id: str, field: str) -> str:
    # Decryption permission must be checked BEFORE calling this function.
    if payload["v"] != 1 or payload["alg"] != "AES-256-GCM":
        raise ValueError("Unsupported version or algorithm")
    if len(key) != 32:
        raise ValueError("AES-256 requires a 32-byte key")
    nonce = base64.b64decode(payload["nonce_b64"], validate=True)
    ciphertext_with_tag = base64.b64decode(
        payload["ciphertext_and_tag_b64"], validate=True
    )
    aad = make_aad(tenant_id, record_id, field, payload["kid"])
    plaintext = AESGCM(key).decrypt(nonce, ciphertext_with_tag, aad)
    return plaintext.decode("utf-8")
```

In production code, the key management system must select the exact DEK by `kid` and authenticate service identity/permissions before granting decryption access. Disallowed `kid`s or algorithms must be rejected, payload sizes bounded, authentication exceptions handled without logging plaintext, and nonces guaranteed not to collide under the same DEK at operational scale. For example, do not store plaintext or keys in long-lived global variables.

**Why is AAD needed?** If an attacker copies the ciphertext of `tenant_07/cus_2048/phone` to another record, tenant, or field, decryption with the target's AAD will fail. This binds data to its context, reducing the risk of ciphertext swapping between records. At the same time, if `record_id`, tenant, or field names change, a migration/decrypt-and-re-encrypt workflow is required; never modify metadata directly in a way that breaks AAD matching.

### 6.2. Access Control in Business Logic

A reference policy:

| Role / service | Full `phone` | Masked value | Accompanying rules |
|---|---|---|---|
| SMS sending service | Only during valid send turns | Possible | Verify send command, limit purpose and rate |
| Support staff | No by default | Yes, if job requires | Authorize by assigned customer, audit logs |
| Analytics system | No | Preferably use aggregated metrics | Grant only necessary de-identified attributes |
| DB admin account | No key permissions | No by default | Cannot decrypt using plain SQL statements |
| Data subject export service | Per valid basis and workflow | As requested | Verify requester, limit content and download link expiry |

In particular, a simple RBAC check like `role == "support"` is insufficient when permissions depend on **tenant, active case/record, usage purpose, and request context**. Attribute-based policies (ABAC) combined with purpose control can be used; decryption permission must never be inferred merely because the caller has record read permissions.

## 7. Searching and Indexing on Encrypted Fields

Randomized-nonce encryption makes `WHERE phone_encrypted = ...`, sorting, or substring searches **fail to work as they do on plaintext**. Never solve this by storing an extra `phone_plaintext` column or logging plaintext.

Some options and trade-offs:

| Need | Option to consider | Risk / limitation |
|---|---|---|
| Exact match for a phone number | **Blind index:** HMAC-SHA-256 over normalized value using a separate index key | Identical values produce identical tags; can reveal duplicate patterns and frequency |
| Prefix / fuzzy search | Design a dedicated lookup feature, restricted index, or authorized search service | Easily increases information leakage; threat model assessment needed before adopting |
| Regional statistics | Store less sensitive derived attributes or compute aggregates with authorization | Derived attributes can still constitute personal data when combined |
| Sorting by sensitive values | Consider dropping the requirement or processing inside a trusted zone after access checks | Confidentiality-preserving encryption generally does not support direct sorting |

Blind index example for phone numbers:

```text
phone_normalized = E.164(phone_input)
phone_lookup = HMAC_SHA256(index_key,
                           UTF8("phone:v1|" + phone_normalized))
```

The `index_key` must be kept separate from the DEK and governed by a KMS-like policy. HMAC prevents someone with read-only DB access from building a simple lookup table without the key; however, it **does not hide equality** between indexed values. Normalize consistently (e.g., E.164 for phone numbers) before computing HMAC, and assess risks when input data has a small value domain. Rotating an index key generally requires recomputing the index from a controlled decrypted data source.

Do not treat deterministic encryption, format-preserving encryption, or searchable encryption as default substitutes. They can leak patterns, relationships, or data structures; use them only after analyzing specific requirements and risks.

## 8. Privacy by Design Across the Data Lifecycle

Field-level encryption should be built into personal data processing design from the outset, rather than retrofitted after a database is already filled with sensitive data.

| Stage | Privacy decision | Role of field-level encryption |
|---|---|---|
| Purpose specification and collection | Clearly inform of purpose, processing basis, mandatory vs. optional fields; minimize collection | Encrypt only fields genuinely needed to be stored; never view encryption as an excuse to collect more |
| Design and storage | Classify, choose storage locations, separate environments and tenants | Encrypt before writing, manage keys independently, prevent plaintext from leaking into logs/caches |
| Access and usage | Permissions tied to specific tasks and purposes, monitor decryption | Decrypt minimally, on demand, mask when displaying |
| Sharing with partners | Identify recipients, processing basis, contracts, and purpose limits | Provide only necessary fields, use secure channels, appropriate keys/permissions per party |
| Data subject rights | Processes for access, rectification, withdrawing consent if applicable, objection, and deletion under relevant laws | Controlled decryption to fulfill rights; rectify by re-encrypting and updating indexes |
| Retention and end of life | Retention schedules, deleting data across copies when eligible | Delete ciphertexts, indexes, copies, and handle key lifecycles per policy |
| Auditing and impact assessment | Identify risks, mitigating controls, roles, incident response workflows | Document decryption flows, key risks, and locations where data still exists in plaintext |

### 8.1. Transparent Notice and Subject Rights

Encrypting a field **does not eliminate** obligations for transparency regarding collection purposes, recipients, retention periods, or how to exercise rights guaranteed by applicable law. Encrypted values can still constitute personal data if the organization can decrypt or link them back to a person.

If a subject requests to review their data, the application must verify identity and provide exact information within the permitted scope through an appropriate channel. If a phone number needs updating, update the ciphertext **and** associated blind index within a controlled transaction. If a valid deletion request arrives, trace the primary data, derived indexes, replicas, integrated systems, and backup purge schedules.

### 8.2. Data Deletion and Cryptographic Erasure

Destroying a key can render encrypted data undecryptable (**cryptographic erasure**) **only if** the key is sufficiently isolated and no copies of the key or plaintext remain elsewhere. If multiple records share one DEK, destroying the key affects other records; conversely, deleting a single record cannot be achieved merely by destroying a shared key. Key scope and backup policies must be designed accordingly.

To achieve real data deletion, manage all locations that may retain traces: primary DB, replicas, caches, queues, export files, analytics warehouses, logs, HMAC indexes, backups, and partner systems. Backups may be handled via published expiration cycles and isolation/suppression measures preventing restoration of deleted data except where permitted. Never claim data is completely deleted while plaintext or accessible keys remain in uncontrolled locations.

## 9. Operational Design and Common Mistakes

### 9.1. Mistakes to Avoid

| Design mistake | Consequence | Remediation |
|---|---|---|
| Storing keys in the same DB, putting keys in repos or logs | Lose keys and ciphertext in a single incident | KMS/HSM, secrets management, permission separation, secret scanning |
| Using unauthenticated encryption modes or reusing AES-GCM nonces with the same key | Can expose content or allow undetected tampering | Use standard AEAD and safe nonce generation / encryption count limits |
| Decrypting all fields immediately upon reading a record | Expands where plaintext exists and exposure risk via app bugs | Decrypt only fields needed, after permission checks |
| Storing `phone_plaintext` to support search | Defeats protection on that field | Design a keyed blind index or adjust search requirements |
| Returning plaintext via API and masking only on the frontend | Plaintext has reached the browser and can be logged/copied | Mask or minimize directly in the controlled backend |
| Encrypting only the primary DB | Plaintext may still reside in logs, backups, queues, and analytics | Map data flows, scan copies, and sanitize paths |
| Granting broad decryption permissions across the entire app | One compromised account can bulk decrypt | Permissions per service and purpose, anomaly monitoring, quotas |
| Rotating keys without storing versions or trying to decrypt with all keys | Old data becomes unreadable, expands attack surface | Attach `kid`/version, design audited migration and rollback |
| Treating encryption as anonymization or a substitute for legal requirements | Misjudging personal data processing responsibilities | Continue managing permissions, retention limits, sharing, and impact assessments |

### 9.2. Minimum Testing and Monitoring

- **Functional correctness:** Decryption restores UTF-8 values accurately; empty strings and Vietnamese characters are handled per policy; re-encrypting the same plaintext yields different outputs due to fresh nonces.
- **Tamper detection:** Modifying a single byte of ciphertext/tag, `tenant_id`, `record_id`, `field`, or `key_id` must cause decryption to fail without returning corrupted data or partial plaintext.
- **Authorization:** Unauthorized services cannot invoke decryption; users from another tenant cannot read plaintext; allow/deny policies are checked before key access.
- **Key lifecycle:** Test rotation, revoked keys, legitimate recovery, legacy data, and version migrations.
- **Indirect leaks:** Verify logs, traces, exceptions, message queues, caches, export files, DB replicas, and BI reports contain no plaintext outside approved design.
- **Operations:** Monitor AEAD authentication errors, anomalous decryption counts, spikes by tenant/role, service limits, and KMS latency. Alerts need context without copying sensitive values.

When field-level encryption increases latency or KMS cost, consider short-lived key caching with clear permission and time bounds, or controlled envelope encryption. Never trade this off by writing keys/plaintext to logs or caching keys indefinitely.

## 10. End-to-End Design Scenario

**Problem:** A booking platform needs phone numbers to send confirmations and assist with rescheduling. Analytics only needs booking counts by region; the SMS provider only needs the recipient number and message content for a single send.

**Appropriate design:**

1. **Minimize collection:** Do not collect national ID numbers if booking does not require them. Clearly communicate phone number usage and how to manage related rights.
2. **Encrypt on write:** Normalize the phone number, encrypt using AES-GCM with AAD bound to tenant, booking or customer ID, field name, and `key_id`; store `nonce`, ciphertext, and metadata.
3. **Lookup:** If exact phone lookup is needed, use an HMAC blind index with a separate key; do not supply the index to analytics when unnecessary.
4. **Display:** Support staff see only `*******4567` unless a special procedure requires reading the full number and is approved.
5. **Sharing:** The SMS sending service decrypts only immediately before sending; the SMS provider receives minimal data over a secure connection under defined sharing conditions and retention limits.
6. **Analytics:** Store or aggregate booking counts by region without feeding plaintext phone numbers into the BI pipeline.
7. **Expiration and deletion:** When data is no longer needed and eligible for deletion, purge records, indexes, caches, exports, and handle copies/backups per policy; track progress on fulfilling data subject requests.

During a privacy impact assessment (PIA/DPIA, depending on the applicable framework), the design team must describe purposes, data categories, recipients, decryption flows, processing bases, and retention periods; analyze consequences if the DB leaks, KMS is abused, or staff bulk-decrypt; and verify whether authorization, masking, encryption, and monitoring measures reduce risks to an acceptable level.

## 11. Pre-Production Review Checklist

- [ ] Processing purposes, mandatory data, and retention limits are defined; unnecessary fields are not collected.
- [ ] Fields to protect are classified; the threat model identifies adversaries, decryption points, and data copies.
- [ ] Vetted AEAD library is used; nonces are managed per algorithm requirements; AAD is bound to immutable context.
- [ ] Data keys, wrapping keys, and blind index keys are managed separately with least privilege and audit logs.
- [ ] Decryption permissions are checked by caller, tenant, record, field, and purpose; UI receives minimal data.
- [ ] No plaintext/keys exist in logs, traces, DB shadows, caches, queues, search indexes, reports, or export files outside approved scope.
- [ ] Search and statistics requirements are designed alongside leakage assessments of derived indexes.
- [ ] Procedures exist for key rotation and revocation, authorized data recovery, rectification, export, and deletion per subject rights.
- [ ] Sharing flows with vendors/third parties are purpose-limited and recipient retention is controlled.
- [ ] Tampering with ciphertext/AAD, cross-tenant access, decryption permissions, and residual data in copies have been tested.
- [ ] Privacy impact assessment has been conducted where needed, documenting residual risks and control owners.

## 12. Takeaways

**Field-level encryption protects a data field requiring confidentiality even when the stored record is read without authorization**, provided keys and decryption permissions are properly separated and controlled. It is especially useful for high-risk personal fields that must still be processed in specific business workflows. Good practice pairs encryption with **collection minimization, purpose limitation, least-privilege access, masking, key governance, auditing, and lifecycle-aligned deletion**. If plaintext is still scattered through logs, APIs, exports, or broadly authorized decryptors, field-level encryption alone is insufficient to protect privacy.

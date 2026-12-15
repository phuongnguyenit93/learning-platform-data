# Key Policy by Label

## 1. What Is a Key Policy by Label?

A **key policy by label** defines and enforces **which encryption keys are used, which users or services may request key operations, in what context, for which purpose, and under what lifecycle**, based on **data classification labels** alongside factors such as data category, tenant, storage location, risk, business workflows, and protection obligations. The focus is not "RESTRICTED uses AES-256 while INTERNAL uses AES-128," but rather **the degree of key separation, decryption permission limits, key lifecycle governance, and control evidence** commensurate with the impact of data exposure.

For example, an e-commerce platform stores delivery statuses, recipient contact details, identity document photos, and aggregated reports. If all of these share a single key that every service can decrypt, an authorization bug in the reporting system could expose identity document photos. Conversely, generating a separate key for **every field, every record, every request, and every read** can be prohibitively expensive, operationally fragile, and increase data-loss risk. A sound policy chooses **key boundaries** based on analyzed datasets, purposes, labels, and risks.

The lesson **"Key policy by label"** belongs to the **Encryption** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing classification and data minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scopes; learners practice masking, collection limits, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle. This lesson places **encryption and key management** in its proper role: a safeguard for data still permitted to exist and be processed, **not a substitute for dropping excess data, record-level authorization, purpose verification, or deleting copies**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **classification label, data category, key policy, KMS key policy, IAM/grants, and application authorization**.
2. Design a matrix selecting **key scope, encryption boundary, encryption context, decrypt permissions, monitoring, and rotation/revocation workflows** by label and purpose.
3. Describe **envelope encryption** and the relationship between data encryption keys (DEK), key-encryption keys (KEK), key versions, and KMS/HSM.
4. Enforce a **verified effective label** instead of trusting self-declared labels; govern label upgrades/downgrades and derived data.
5. Handle key rotation, rewrap, re-encryption, key compromise, disabling, deletion, and recoverability.
6. Govern keys for databases, object storage, messages, logs, backups, search/RAG/AI, file exports, tests, and partners.
7. Write illustrative policies, pseudocode, and negative tests for cross-tenant access, wrong purpose, key-context mismatch, and restore scenarios.
8. Measure protection effectiveness and operational viability without **turning KMS logs or metadata into copies of sensitive data**.

## 2. Distinguishing Encryption, Authorization, and Minimization

| Concept | Goal | What Remains Unresolved |
| --- | --- | --- |
| **Encryption at rest** | Protects stored bytes when proper decryption permissions are absent | Does not stop an authorized decrypting app from returning data to the wrong person |
| **Encryption in transit** | Protects content during transmission between properly authenticated endpoints | Receiving endpoints can still store or use data beyond its purpose |
| **Application-level encryption** | Protects fields or content before entering storage/intermediary layers | Complicates search/reconciliation and requires governing where decryption occurs |
| **KMS/HSM** | Protects key operations and material, governing keys by identity | Does not natively understand which ticket a person is assigned |
| **Authentication** | Verifies a principal's identity | Does not confirm the principal has permissions on that record |
| **Authorization** | Decides which subject can perform which action on which asset | Does not replace encryption for data in storage or backups |
| **Classification** | Determines protection levels by impact and category | Does not grant read permissions or define retention by itself |
| **Minimization** | Avoids collecting/storing/transmitting unneeded parts | Does not protect the data portions that actually must be kept |
| **Retention/erasure** | Governs why data is kept and when it is disposed of | Encryption alone does not establish expiration or prove deletion |

**A "compliant" encryption system can still leak data** if a decrypt-capable service uses an overly broad account, the app confuses tenants, caches retain plaintext, logs print payloads, or data is sent to an unapproved provider.

### 2.1. Do Not Make Key Length the Entire Policy

Standardized, properly configured algorithms matter far more than inventing rules like "higher labels just add more bits." For example, **AES-GCM** or an equivalent authenticated encryption mechanism may be used broadly under organizational engineering/approval standards. Differences by label usually appear more clearly in **key domain separation, key custody assurance levels, usage grants, restrictions on where decryption occurs, recovery, auditing, and rotation/destruction procedures**. Never invent algorithms, custom cipher formats, or use unsuitable cipher modes.

### 2.2. Confidentiality Differs from Integrity and Authenticity

Unauthenticated encryption may fail to detect ciphertext tampering. For content requiring both confidentiality and integrity, select appropriate **authenticated encryption**, verify authentication tags, and bind metadata via AAD/encryption context where needed. However, a ciphertext with a valid tag only proves it was produced under the corresponding key under assumed algorithmic conditions; **it does not prove the business data inside is truthful or authorized for the current purpose**.

## 3. Threat Models Determine How Keys Are Separated

Before building a matrix, identify **the assets to protect** and **failure modes**: stolen disks, leaked snapshots, compromised service accounts, over-privileged admins, tenant mix-ups, plaintext logging bugs, subprocessors holding copies, KMS outages, or permanent key loss.

| Scenario | How Does Encryption Help? | Mandatory Additional Controls |
| --- | --- | --- |
| Database snapshot leaked without keys | Ciphertext reduces readability of contents | Backup permissions, key isolation, monitoring |
| API suffers BOLA/IDOR flaw | May still return plaintext because backend decrypted it | Server-side object/tenant authorization |
| Service account can decrypt all tenants | Ciphertext does not protect against that service itself | Per-tenant/per-purpose key grants, scoped services |
| Authorized user downloads and forwards a file | Server-side encryption cannot revoke delivered bytes | Minimization, recipient controls, managed devices |
| Key material written to logs | Loses key-separation benefits and creates secret copies | No logging of keys/plaintext, memory/trace controls |
| Backups store ciphertext but keys aren't properly backed up/recoverable | Data may become unrecoverable | DR procedures and key availability tests |
| KMS experiences an outage | App may be unable to decrypt needed data | Resilience, bounded data-key cache, fail-safe, and SLOs |
| AI provider receives raw PII post-decrypt | Source keys do not restrict provider usage | Purpose, approved providers, data minimization |
| Mislabeled data | Key policy applied with wrong scope | Verified labels, safe defaults, relabel propagation |
| Legacy keys used indefinitely | Blast radius is never narrowed | Verified rotation/rekey/compromise workflows |

### 3.1. Choose Threat Boundaries by Where Plaintext Appears

Map the flow from **client, gateway, application, service, database, object storage, queue, cache, export, AI, logs, and backups to recipients**. Mark clearly where **decryption** occurs, who holds permissions, whether plaintext is copied, and how long it persists. If a service decrypts and publishes an entire customer object, even strict KMS policies will not stop downstream systems from receiving excess data.

### 3.2. Do Not Treat Security Labels as a Single Risk Score

RESTRICTED might be a credential held in a secret manager, an identity document read during a review session, or evidence retained under an obligation. **Even with the same label, use cases, key isolation, and plaintext locations can differ.** Data categories and purpose constraints create distinct policy branches.

## 4. Label Taxonomy and Key Policy Constraints

The label scale below is an **internal example**, not a legal standard or retention recommendation. Every organization must define label meanings, threats, and applicability conditions.

| Label | Example Protection Expectations | Key Policy Considerations |
| --- | --- | --- |
| **PUBLIC** | Approved published content may not require confidentiality | Protect integrity/source authenticity; source data/drafts may still need keys |
| **INTERNAL** | Restricted to internal users/assets | Managed encryption, IAM, and environment/app scoping |
| **CONFIDENTIAL** | Permissions by purpose, tenant, and record; data may relate to individuals | Separate keys across appropriate trust boundaries; restrict decrypt; audit |
| **RESTRICTED** | Strict controls for exceptionally sensitive information | Narrower key boundaries where needed, separated roles, strict decryption zones, extra approvals/monitoring |
| **UNKNOWN/REVIEW_REQUIRED** | Insufficient classification evidence | Do not default to PUBLIC/INTERNAL or grant broad keys; use provisional protection and review |

**Label policies should not be written as rigid mappings like "PUBLIC → unencrypted, INTERNAL → key A, CONFIDENTIAL → key B, RESTRICTED → key C"** while ignoring tenants, categories, applications, and storage locations. A single key shared across all RESTRICTED data of every tenant can create higher risk than a per-tenant/dataset key model.

### 4.1. Category Tags Can Override Label Rules

For example:
- **authentication_secret:** usually requires a secret manager and specialized key management; keep out of prompts, logs, and routine events.
- **payment_data:** requires specialized controls per applicable system/standards scope; do not infer compliance from the tag name alone.
- **identity_document:** may require application-layer encryption or narrow object boundaries with restricted decryptors.
- **personal_contact:** separate permissions from transaction records to reduce exposure.
- **derived_sensitive:** summaries, embeddings, and small-group reports may still link to individuals despite lacking names.

When **labels and categories conflict**, enforce clear rule precedence and appropriate provisional effective protection; never automatically pick the most permissive rule.

## 5. Mapping Assets, Key Domains, and Authorized Decryptors

Key policy begins with a **data inventory**. For each data type, do not merely record "encrypted=true"—capture:

| Metadata | Design Question |
| --- | --- |
| Asset ID, class, owner | Which asset, and who is accountable for the data? |
| Effective verified label | Which label is authoritative and what version? |
| Category/purpose | Which category does this information belong to and what is it used for? |
| Tenant/compartment | Which customer, group, or domain does the data belong to? |
| Storage/replicas | Where are DBs, blobs, brokers, caches, logs, and backups located? |
| Encryption boundary | Encrypted at volume, service, field, object, or client? |
| Key domain | Which DEK/KEK, what sharing scope, which key version? |
| Decryption principals | Which users/services can decrypt, and via which flows? |
| Approval/exception | Are there special access, break-glass, or provider requirements? |
| Rotation/recovery | Procedures for key replacement, restore, DR, and key loss? |
| Lifecycle | Do retention/holds/deletions affect the keys? |
| Downstream/lineage | Which systems receive ciphertext/plaintext? |
| Evidence | Key policy configs, access reviews, audits, and test results |

**Do not log plaintext secrets, raw identifiers, or key material into the catalog.** Key IDs and object references can also expose customer/tenant names if aliases are named directly after people; the catalog itself must be access-controlled and have its own retention policy.

### 5.1. A Key Domain Is a Real Protection Boundary, Not Just a Prefix

If a service has 100 per-tenant key aliases, yet its IAM policy allows every app replica to **decrypt all aliases**, tenant isolation is weaker than it appears. Verify **key grants, service identities, encryption contexts, and application controls**; separating keys on a diagram without separating usage permissions may merely add cost.

### 5.2. Separate Key Administrators from Data Decryptors

A **key administrator** can manage lifecycle, policies, and rotation without necessarily holding permission to decrypt business content. A **data reader/service** may be authorized to decrypt data within task scope without editing key policies, issuing arbitrary grants, or destroying keys. Separation of duties reduces the risk of one account both granting access and reading all data.

## 6. Envelope Encryption: DEK and KEK

**Envelope encryption** is a common design to avoid using a master key directly to encrypt every byte of large files.

- **DEK (data encryption key):** key encrypting specific data, e.g., an object or an approved record group.
- **KEK (key-encryption key):** key used to wrap/protect DEKs; typically managed or used within KMS/HSM key-wrapping mechanisms.
- **Wrapped DEK:** the wrapped version of the DEK, storable alongside ciphertext.
- **Key ID/version:** identifier for the key/mechanism needed to decrypt the right version.
- **Encryption context/AAD:** associated data in authenticated encryption; can bind asset, tenant, purpose/version per design, **not a secret**.

~~~mermaid
flowchart TD
    APP[App with valid identity and policy] --> AUTHZ[Check actor purpose tenant asset label]
    AUTHZ --> KMS[KMS / HSM with key policy and grants]
    KMS -->|Generate/wrap DEK per key domain| DEK[Temporary plaintext DEK in processing zone]
    SOURCE[Minimal source data to store] --> AEAD[Authenticated encryption with AAD]
    DEK --> AEAD
    AEAD --> CIPHER[(Ciphertext + nonce/tag + wrapped DEK + key metadata)]
    KMS -->|Wrapped DEK| CIPHER
    CIPHER -->|Authorized read| READER[Authorized reading app]
    READER --> RECHECK[Re-check principal asset purpose label/version]
    RECHECK -->|Unwrap DEK via KMS| KMS
    RECHECK -->|Decrypt in bounded memory| PLAIN[Temporary plaintext for exact task]
    PLAIN --> OUTPUT[Projection/redaction for authorized recipient]
~~~

### 6.1. Basic Write Flow

1. **Determine purpose, label/category, and key domain** from an authoritative registry.
2. **Authorize write**, verifying tenant/asset and storage destination.
3. Generate DEK using a **secure random source** or standard KMS/crypto library APIs; never construct keys from emails, timestamps, or passwords.
4. Encrypt using an approved algorithm/mode; for AEAD, ensure **nonce uniqueness per key scope** and handle tags properly.
5. Wrap DEK under the appropriate KEK; store **ciphertext, wrapped DEK, nonce/tag, algorithm/key version, and minimally sensitive metadata**.
6. Limit plaintext DEK lifetime in memory and logs/traces; use APIs with appropriate key-material safeguards.
7. Audit key administration and usage at the required metadata level.

### 6.2. Basic Read Flow

1. Actor requests **asset ID and action**, without supplying privileged storage keys/key aliases.
2. Backend authenticates the actor and **checks tenant, record, purpose, label, and current version**.
3. Fetch ciphertext/wrapped DEK and trusted metadata from storage; verify key domain/version alignment.
4. Authorized service requests **unwrap** via scoped KMS/grant; verify encryption context/AAD.
5. Decrypt via vetted libraries, rejecting tag mismatches/wrong context, without returning raw exceptions/tokens.
6. **Return only permitted fields and versions**; avoid caching plaintext or forwarding to unapproved downstream systems.
7. Verify permission expiry/revocation at delivery time when required by business logic.

### 6.3. Envelope Encryption Does Not Perform Object Authorization

KMS can verify that **service A may use KEK X**, but typically does not know whether an end user was assigned ticket T unless the application supplies and enforces a trusted mechanism. Thus, **two additional layers** are needed: key policies restricting identity/key domain, and **application authorization** limiting user–record–purpose. An encryption context accepted directly from a client without checking against trusted sources will not fix an IDOR vulnerability.

## 7. Choosing Key Granularity Matching Label and Blast Radius

| Key Granularity | Advantages | Trade-Offs |
| --- | --- | --- |
| **One key per environment** | Simple, few keys to govern | Large blast radius if decrypt identity is compromised |
| **Key per app/dataset** | Scoped by use case, limits cross-system sharing | Many records/tenants still share the same key |
| **Key per tenant** | Isolates impact across customers, enables tenant-level revocation | Higher key/grant counts, complex ops/migrations |
| **Key per data category/compartment** | Isolates especially sensitive data from general data | Requires accurate mapping, handling mixed-category data |
| **Key per asset/object** | Narrows DEK scope, conditionally supports object re-encryption/erasure | Metadata, wrapping, and lifecycle overhead |
| **Key per record/field** | Very tight isolation, can restrict specific use cases | Complex querying/indexing, rotation, and governance |
| **Key per session/ephemeral task** | Useful for temporary processing needing no long-term storage | Unsuitable for data needing recovery or long-term lookup |

**No single option is best for all assets.** A typical design pairs **KEKs by environment/tenant/compartment** with **DEKs by object or record group**. Exceptionally sensitive keys may require KMS/HSM mechanisms and tighter access governance. Choose boundaries based on **threat model, isolation requirements, operations, recovery, latency, key count, and policy provability**.

### 7.1. Sharing One DEK Across Objects Can Limit Crypto-Erasure

If the same DEK protects multiple objects, destroying the DEK to erase one object renders the others unreadable. If business needs **object-level cryptographic erasure**, evaluate **key independence and all copies/wrapped keys**, rather than merely setting `"crypto_shred=true"` in a catalog.

### 7.2. Keys Shared Across Tenants: Evaluate Permission Grants

Even if each tenant has its own DEK, if they share a KEK and a single service can unwrap every DEK, a service compromise still carries a broad blast radius. Use **per-tenant KEK grants, service isolation, and enforced encryption contexts** where supported by the platform; still test out-of-purpose read paths.

### 7.3. Field Encryption and Queryability

Field-level encryption can complicate **search, joins, range queries, uniqueness, and analytics**. Deterministic encryption or searchable encryption solutions may leak **duplicate patterns, frequencies, or structure**, requiring specialist security review. Never apply plain hashes to emails/phone numbers and claim anonymization; never invent custom encryption to preserve searchability.

## 8. Key Policy Is the Sum of Multiple Control Layers

| Layer | Responsibility |
| --- | --- |
| **Data classification policy** | Labels/categories, owners, label versions, and change procedures |
| **Data authorization policy** | Subjects, actions, assets, tenants, purposes, recipients |
| **KMS key policy/IAM/grants** | Which principals may encrypt, decrypt, wrap/unwrap, or administer keys |
| **Key domain mapping** | Which KEK or domain maps to which data types/tenants/compartments |
| **Cryptographic profile** | Approved algorithms/modes, nonces/tags, random sources, metadata, and libraries |
| **Application data flow** | Where plaintext exists, field projections, and where copies travel |
| **Operational security** | Auditing, key rotation, compromise response, backups/DR, and monitoring |
| **Records/retention** | What to keep, when to delete, and applicable holds/exceptions |

A YAML line reading `required_label: RESTRICTED` does not make KMS understand labels on its own. Code/PEP or policy integration must translate trusted labels into **key selection and corresponding permissions**, then verify at runtime.

### 8.1. KMS Key Policy vs. Organizational Policy

KMS platforms vary in how permissions are configured. Some support resource policies, IAM, grants, key aliases, or encryption context conditions; others use ACLs or distinct vault roles. This lesson uses **generic terms**, without assuming any specific KMS service offers every feature. Always verify **exact APIs and semantics of your provider/deployment version** before applying.

### 8.2. Key Admins and Data Readers Must Be Separated

Especially for RESTRICTED data, consider separating:
- Principals managing **rotation/metadata/enable/disable** under proper authority.
- Principals performing **encrypt** on write.
- Principals performing **decrypt/unwrap** when handling an authorized use case.
- Principals authorized to **approve exceptions, declassification, or key destruction**.
- Principals reading **audits** or supporting incident response.

If a key admin can grant themselves decrypt rights and read every file unchecked, separation of duties exists on paper only.

## 9. Encryption Context and Authenticated Associated Data

**AAD (additional authenticated data)** is metadata passed into authenticated encryption to bind ciphertext to context without encrypting the metadata itself. In KMS APIs, a similar concept is often called **encryption context** and can be validated during wrap/unwrap. Distinguish between **data AEAD** mechanisms and **KMS key wrap** mechanisms; never assume one automatically authenticates context at the other layer.

Example of **non-sensitive context or vetted safe references**:

~~~json
{
  "asset_class": "support.attachment",
  "tenant_ref": "tenant-ref-204",
  "compartment": "restricted-evidence",
  "object_version": "v17",
  "policy_version": "key-policy-v3"
}
~~~

**Do not place** phone numbers, emails, document names, bearer tokens, API keys, or document contents in the context. Many systems **record encryption context in audit logs** or pass it as unencrypted metadata; therefore even reference-like values must be assessed for linkability.

### 9.1. Context Binding Does Not Automatically Create Trust

If a client can pick any `tenant_ref` and the server calls KMS with that exact string, context will not prevent cross-tenant access. The backend must cross-check **asset from catalog, tenant from identity, and relationships from business sources**. Context mechanisms must bind **key domain and operation** if platform-supported; for ciphertext data, verify tags and versions on decryption.

### 9.2. Do Not Treat Context as Secret

AAD/context is normally **not encrypted**, only authenticated/bound per the corresponding mechanism. An actor may read ciphertext, metadata, key IDs, or context without decrypt permissions if storage permits. Never embed sensitive info in key names, key aliases, bucket paths, object keys, or routing fields assuming ciphertext protects everything.

## 10. Key Policy Matrix by Label, Category, and Purpose

The examples below are **architectural suggestions**, not real permissions or fixed requirements of any standard.

| Asset/Purpose | Label/Category | Illustrative Key Boundary | Decrypt Principal | Conditions/Limits |
| --- | --- | --- | --- | --- |
| Publicly released docs | PUBLIC / published | Integrity/origin store control; encryption per environment | Publisher service as needed | Only approved versions are public |
| Internal process docs | INTERNAL / operations | Managed key per app/environment | Entitled internal service | SSO, tenant/project scope |
| Delivery status | CONFIDENTIAL / business_ref | Domain/tenant KEK as appropriate; object DEK | Approved Order/Support service | Only assigned records and needed fields |
| Delivery contact number | CONFIDENTIAL / personal_contact | Key domain separated from BI where possible | Delivery contact service | Purpose, shipment assignment, TTL, and minimal logging |
| Financial records | CONFIDENTIAL / financial_record | Separate key for accounting compartment | Finance reconciliation service | Record/year scope, auditing, and dedicated retention |
| Uploaded ID photos | RESTRICTED / identity_document | Narrow key domain; per-object DEK if needed | Authorized evidence review service | Human review/approval when policy requires |
| Authentication secrets | RESTRICTED / authentication_secret | Dedicated secret manager/key infrastructure | Workload issued exact secret | Keep out of prompts/CSVs/events/logs |
| AI ticket summary | Per derived content | Inherit/assess label and key domain of summary store | AI output service and authorized readers | Do not auto-downgrade label because summarized |
| Partner export file | Per actual fields | Key for export/approved sharing channel | Approved recipient/service | Scope, TTL, retention, and contract |
| Mixed-label backups | Mixed; per actual content | Backup vault keys/permissions, separated from runtime if appropriate | Narrow DR principal | Restore tests; do not auto-open legacy permissions |

### 10.1. When Can One Key Domain Hold Multiple Labels?

Sharing a domain across assets of different labels can be acceptable if **risk assessments, tenancy boundaries, permissions, and decryption workflows** are genuinely compatible. One key per label is not mandatory just as a compliance checkbox. Conversely, do not mix **RESTRICTED identity documents** with INTERNAL analytics if the BI service can decrypt that shared domain.

### 10.2. Label Upgrade Means More Than Editing Metadata

If an asset shifts from INTERNAL to RESTRICTED yet **ciphertext stays under a key decryptable by many INTERNAL services**, merely changing the catalog label does not reduce existing decryption capabilities. Consider **rekey/rewrap/re-encryption** to switch domains, revoke old grants, update caches, and check legacy/downstream copies; these steps are examined separately later.

## 11. Authorization Before KMS: Protecting Data by User and Record

A sound flow checks **user–asset–purpose** before requesting unwrap. KMS should not be the first checkpoint deciding whether a user sees a file simply because a service holds a key.

~~~mermaid
flowchart TD
    USER[User or service wants to read asset] --> ID[Authenticate and get trusted identity]
    ID --> RESOURCE[Resolve asset tenant owner label version]
    RESOURCE --> REL[Check record relationship action purpose]
    REL --> CAT{Verified label/category and policy?}
    CAT -->|Missing or failed| DENY[DENY/REVIEW; do not request decryption]
    CAT -->|Passed| DOMAIN[Select key domain per policy]
    DOMAIN --> GRANT{Workload has scoped KMS grant?}
    GRANT -->|No| DENY
    GRANT -->|Yes| KMS[Unwrap exact key/context]
    KMS --> AEAD[Verify tag/AAD, bounded decryption]
    AEAD --> FILTER[Field projection, output policy]
    FILTER --> DELIVER[Return to approved recipient]
    REL --> AUDIT[Metadata audit without plaintext]
    KMS --> AUDIT
~~~

### 11.1. Common Mistakes

- Using a **service token permitted to decrypt all keys** while omitting record checks in the API.
- Passing **key aliases via query parameters** and letting clients pick keys.
- Trusting **labels inside JSON** returned by users or AI.
- Granting decrypt permissions to a "data cleanup" job that only needs a list of asset refs.
- Writing **plaintext DEKs or decryption results** into debug traces.
- Forwarding plaintext from an approved service to an unapproved broker or plugin.
- Caching decrypted objects and reusing them across different principals/tenants.

### 11.2. Layered Controls Are Intentional

Storage IAM can block out-of-scope ciphertext retrieval; KMS grants block out-of-domain unwraps; application PEPs block unauthorized user/record reads; output filters minimize fields and recipient scope. These layers overlap intentionally, and **none should be dismissed as redundant** merely because another layer exists.

## 12. Pseudocode for Selecting Keys and Encrypting by Label

This Python-like pseudocode illustrates registry-driven decisions and envelope encryption flows. It is **not production code**; APIs are abstract and require approved libraries/KMS with proper handling of nonces, tags, serialization, concurrency, errors, and secure key material.

~~~python
def resolve_crypto_policy(actor, asset_ref, purpose, action, services):
    identity = services.identity.require_authenticated(actor)
    asset = services.catalog.get_current_asset(asset_ref)
    if asset is None or asset.deleted or asset.quarantined:
        raise PermissionError("Asset unavailable")

    effective_label = services.classification.verified_effective_label(
        asset_ref, expected_asset_version=asset.version
    )
    if effective_label is None:
        raise PermissionError("Classification review required")

    if not services.authorization.is_allowed(
        identity=identity,
        asset=asset,
        action=action,
        purpose=purpose,
        label=effective_label,
    ):
        raise PermissionError("Action or resource denied")

    # Key domain is fetched from trusted registry, not from the request.
    policy = services.key_policy.active_for(
        asset_class=asset.record_class,
        tenant=asset.tenant_ref,
        label=effective_label.name,
        category_tags=asset.category_tags,
        purpose=purpose,
    )
    if policy is None or not services.key_policy.is_trusted(policy):
        raise PermissionError("Key policy unavailable")

    return identity, asset, effective_label, policy


def encrypt_asset(actor, asset_ref, plaintext, purpose, services):
    identity, asset, label, policy = resolve_crypto_policy(
        actor, asset_ref, purpose, action="write", services=services
    )
    context = services.crypto_context.trusted_minimal_context(
        asset=asset, label_version=label.version,
        key_policy_version=policy.version
    )
    dek = services.kms.generate_data_key(
        key_ref=policy.kek_ref,
        encryption_context=context,
    )
    # Approved library generates unique nonce and AEAD tag.
    sealed = services.crypto_library.aead_encrypt(
        key=dek.plaintext_key,
        plaintext=plaintext,
        aad=context,
        algorithm=policy.approved_algorithm,
    )
    services.storage.store_versioned_ciphertext(
        asset=asset,
        ciphertext=sealed.ciphertext,
        nonce=sealed.nonce,
        auth_tag=sealed.tag,
        wrapped_dek=dek.wrapped_key,
        key_ref=policy.kek_ref,
        context=context,
    )
    services.audit.metadata_only(
        action="encrypt", asset_ref=asset.safe_ref,
        policy_version=policy.version, key_ref=policy.safe_key_ref
    )
    return asset.safe_ref
~~~

### 12.1. Pseudocode Should Not Be Copied Directly to Production

Production systems must protect **plaintext and DEKs in memory**, keep buffers out of logs/exceptions, handle runtime-appropriate memory zeroing, reuse standard APIs to avoid nonce reuse, verify assets/versions before and after writes, use transactions/idempotency, **never bypass KMS grants**, and preserve object storage metadata integrity. The code above does not specify when the backend is authorized to receive plaintext (which fields/sizes), so **pre-encryption data minimization** remains essential.

### 12.2. Avoid a "Key Selection Oracle"

Do not allow unauthorized actors to probe numerous key IDs, contexts, or asset refs to infer data existence from KMS errors. Services must return errors that do not reveal file names, other tenants, internal key aliases, or states like "key exists but is denied to you." Internal audits need reason codes and authorized investigation channels.

## 13. Pseudocode for Context-Safe Decryption

~~~python
def read_asset_for_authorized_task(
    actor, asset_ref, purpose, requested_fields, services
):
    identity, asset, label, policy = resolve_crypto_policy(
        actor, asset_ref, purpose, action="read", services=services
    )
    grant_fields = services.authorization.allowed_fields(
        identity, asset, purpose, label
    )
    fields = set(requested_fields).intersection(grant_fields)
    if not fields:
        raise PermissionError("No permitted fields")

    envelope = services.storage.load_exact_version(
        asset=asset, expected_version=asset.version
    )
    if envelope.key_ref != policy.expected_kek_ref_for(envelope):
        raise PermissionError("Key domain mismatch")

    context = services.crypto_context.trusted_minimal_context(
        asset=asset,
        label_version=label.version,
        key_policy_version=envelope.policy_version,
    )
    if not services.crypto_context.matches_trusted_envelope(
        context, envelope.context
    ):
        raise PermissionError("Encryption context mismatch")

    dek = services.kms.unwrap_data_key(
        wrapped_key=envelope.wrapped_dek,
        key_ref=envelope.key_ref,
        encryption_context=context,
    )
    plaintext = services.crypto_library.aead_decrypt_and_verify(
        key=dek,
        ciphertext=envelope.ciphertext,
        nonce=envelope.nonce,
        auth_tag=envelope.auth_tag,
        aad=context,
    )
    if not services.authorization.revalidate_before_delivery(
        identity, asset, purpose, label
    ):
        raise PermissionError("Authorization changed")

    output = services.projection.select_authorized_fields(
        plaintext, fields
    )
    services.audit.metadata_only(
        action="decrypt_delivered", asset_ref=asset.safe_ref,
        policy_version=policy.version
    )
    return services.output_policy.apply(output, purpose)
~~~

**Important note:** in a system undergoing rewrap/rotation, an envelope may use a **legacy key version still permitted for reading** under migration policy. The `expected_kek_ref_for` check expresses a **verified transition rule**, not that only the single latest key can decrypt all historical data. Every step must guard against TOCTOU and avoid returning plaintext if labels or permissions change mid-flight.

## 14. Rotation, Rewrap, Re-Encryption: Three Distinct Operations

| Operation | What Changes | What Must Not Be Assumed |
| --- | --- | --- |
| **Key rotation** | Generates new key material/version for new operations per system features | Legacy ciphertext switched keys or old permissions vanished |
| **DEK rewrap** | Re-wraps the same DEK under another KEK/version/domain | Ciphertext payload was re-encrypted with a new DEK |
| **Full re-encryption/rekey** | Decrypts and re-encrypts with a new DEK/algorithm/key domain per workflow | Old copies, caches, and backups were automatically deleted |
| **Disable key** | Blocks operations per system semantics | All cached DEKs/plaintext were cleared or active streams stopped |
| **Revoke grant** | Revokes key usage permissions for a principal | Recipients of prior raw data are forced to delete it |
| **Destroy key** | Destroys key material via a verified mechanism | All data copies are unrecoverable if keys exist elsewhere |

### 14.1. Rotation Schedules Should Not Be Inferred Solely from Labels

A policy may require tighter review/rotation for RESTRICTED domains, yet **exact intervals** depend on threat models, algorithmic limits, KMS features, internal requirements, applicable obligations, and operational capacity. Never claim "RESTRICTED must rotate every 30 days" or "each rotation eliminates the entire blast radius."

### 14.2. Scheduled Rotation Differs from Compromise Response

**Scheduled rotation** is planned and allows a window for reading legacy data. **Compromise response** may require blocking principals/keys, assessing exposed data, creating a new key domain, controlled re-encryption, and inspecting copies. If a key is suspected exposed, simply generating a new version **does not protect legacy ciphertext** an attacker may already decrypt.

### 14.3. Planning Migrations and Conditional Rollbacks

Key migrations must include:
1. Inventory of objects/key versions/grants to process.
2. **Dry-run** plan and ordering by risk, tenant, and dataset.
3. Verification of permissions and label versions before touching ciphertext.
4. Ensuring proper nonces during re-encryption; use approved libraries.
5. Writing new ciphertext/versions atomically or via a controlled cutover mechanism.
6. Reconciling decryptability and integrity, measuring failures.
7. Restricting legacy key permissions post-migration when possible.
8. Addressing caches, replicas, exports, and backups per obligations without assuming old keys disappeared.
9. Destroying old keys only when certain **no valid data requires recovery** with that key and approval is granted.

### 14.4. Cost and Availability

Re-encrypting terabytes creates heavy I/O, slows applications, and spikes KMS requests. Plans require **batching/rate limits, idempotency, maintenance windows if needed, monitoring, preflight checks, recovery plans, and restore testing**. Never use speed as an excuse to let all workers decrypt all tenants indefinitely.

## 15. Changing Classification Labels and Changing Key Domains

This is the central scenario of this lesson. **Changing a label is not just editing a metadata string** when key policies are tied to protection tiers.

### 15.1. On Label Upgrade

A Support file initially marked INTERNAL is found to contain personal identity documents and upgraded to RESTRICTED:

1. **Record detection source**, content version, owner, and review state; if uncertain, apply safe provisional protection per policy.
2. **Block inappropriate new access**; update authorization immediately even before ciphertext migration finishes.
3. Determine whether the current key domain has **overly broad decrypt principals**.
4. Where needed, create **new domains/grants** and rewrap or re-encrypt appropriately; inspect legacy ciphertext/DEKs.
5. Invalidate **access caches, previews, CDNs, signed links, RAG indexes, tool result caches, and temporary exports** as feasible.
6. Audit **previous recipients, service identities, and grants**; revoke unneeded permissions.
7. Govern snapshots/backups and other copies holding old keys/versions per schedules and restore safeguards.
8. Audit **policy, label version, key migration, verification, and limits**; do not log raw files/keys.

### 15.2. On Label Downgrade

Moving from RESTRICTED down to CONFIDENTIAL/INTERNAL should not automatically **decrypt and copy the original into a more accessible key domain**. Require an authoritative decision examining **actual content, hidden metadata, category, source lineage, purpose, recipients, and inference risks**. Often it is better to **keep the original in the old domain** and produce a **verified redacted copy** under the new label/domain with its own retention.

### 15.3. When Labels Conflict Across Systems

If the catalog lists RESTRICTED while object metadata states INTERNAL, do not let the object define a weaker policy. Enforce a **source of authority**, versioning, and conflict-resolution logic; while unresolved, block decrypt/share for insufficiently assured purposes, flag for review, and alert. A checksum/AEAD tag only protects integrity within the encryption scope—it does not determine which label is authoritative.

### 15.4. Key Grants After Label Changes

Updating a label in the catalog does not automatically remove KMS grants, session tokens, cached DEKs, or credentials held by services that previously decrypted the data. Policies need **propagation SLOs, reconciliation, and legacy-permission testing**; if immediate blocking is needed, understand the exact mechanics of KMS, the application, and storage locations.

## 16. Key Management Lifecycle: From Creation to Destruction

A key policy is meaningful only when describing the **entire key lifecycle**, not just an "encryption enabled" state.

| Stage | Critical Controls | Evidence Needed |
| --- | --- | --- |
| **Provision** | Define owner, purpose, domain, tenant/category, and environment isolation | Policy ID, change approval, key domain mapping |
| **Generate/import** | Secure generation or import via approved workflows | Generation method, source, permissions, custody |
| **Activate** | Grant exact principals, actions, contexts, and timing | IAM/KMS grants and negative tests |
| **Use** | Application-authorized encrypt/decrypt without key leaks | Audit metadata, workload identity |
| **Monitor** | Detect anomalous key usage, grant drift, decrypt errors | Metrics, alerts, access reviews |
| **Rotate/rekey** | Switch versions/domains and migrate ciphertexts per plan | Migration records, readbacks, verification |
| **Suspend/disable** | Block usage when needed, weighing business impact | Runbooks, impact, approved recovery actions |
| **Revoke grants** | Remove permissions for principals/tenants/purposes no longer valid | Entitlement reconciliation, cache tests |
| **Archive/retain** | Preserve decryptability for valid retained copies as needed | Backup/DR mapping, key version inventory |
| **Destroy** | Destroy key material via appropriate mechanism and authority | Approvals, destruction status, and proof limits |

### 16.1. Do Not Delete Keys Earlier Than Required Data Retention

If an invoice must remain in validly retained records and can only be decrypted using key K, destroying K early can destroy evidence or disrupt recovery. Thus, **key retention and data retention are linked though not identical**. Map **ciphertext versions → wrapped DEKs → KEK/key versions → backup/restore dependencies** before destruction.

### 16.2. Do Not Keep Old Keys Indefinitely "Just in Case"

Legacy key versions may have valid reasons to persist during migration, recovery, or holds; yet every old key preserves a decryption capability. Attach an **owner, review date, end conditions, scope of unmigrated data, and disposal schedule**; prevent key inventories from growing endlessly with nobody knowing which key serves which assets.

### 16.3. Imported Key Material and External Key Management

When using **BYOK, HYOK, external key managers, or customer-managed keys**, procedures must state **who holds key material, who can back up/restore, how rotation works, disable/destroy rules, and impact if external connectivity drops**. Do not assume "customer-managed" means the provider can never process plaintext; that depends on service architecture and when data is decrypted.

## 17. Crypto-Erasure and Retention: Capabilities, Limits, and Evidence

**Cryptographic erasure / crypto-shredding** renders ciphertext undecryptable by **destroying access to the required key material**, provided strict technical conditions are met. It can assist data disposal in certain systems, but **is not a universal guarantee that all copies have been erased**.

Conditions to evaluate:
1. Target ciphertext has an **independent key narrow enough** that destroying it does not impact data that must be retained.
2. No plaintext copies remain in **caches, logs, downloads, emails, indexes, AI prompts, archives, snapshots, or devices** outside processing scope.
3. No alternate copies of **plaintext DEKs, keys wrapped under other KEKs, imported key material, or key backups** can recover the data.
4. KMS/HSM infrastructure actually provides appropriate **destruction semantics**; disabling a key or deleting an alias does not equal destroying key material.
5. Plans exist for copies with distinct retention periods or **valid holds**; never destroy keys that lose data requiring preservation.
6. **Approval, tracking, and verification** of outcomes exist, noting unprovable limits.
7. When combining object deletion and key destruction, verify both flows against the data map.

### 17.1. Example Not Meeting Conditions

A document shares a DEK with 200 other files. Deleting the key loses all 200 files; deleting only the **target file's wrapped DEK** may still be insufficient if wrapped copies remain in backups, replicas, or logs. You cannot report "cryptographic erase completed" after a single metadata-delete API call.

### 17.2. Example Worth Considering

An object has its own DEK protected within a structure with clear version/copy governance, no out-of-scope decrypted copies exist, and all key recovery mechanisms are accounted for. Upon a valid disposal decision, **associated key envelopes and key material can be deleted, and copies processed per policy**. Even then, reports must state **verified scope and unconfirmed locations**, without assuming deleting a key at one point erased every plaintext bit ever shared.

## 18. KMS/HSM: Permission Control, Availability, and Audit

A sound key policy limits **which principal performs which operation**, rather than "service X has full permissions on all keys."

| Operation | Permissions to Distinguish |
| --- | --- |
| Create/import | Only authorized key provisioning principals |
| Manage policy/grant | Controlled key administrators, unable to arbitrarily grant data reads |
| Encrypt/wrap | Writing workloads with matching purpose/domain |
| Decrypt/unwrap | Reading workloads having passed app authentication and authorization |
| Rotate | Scheduled and reviewed automation/roles |
| Disable | Incident/operations roles with clear runbooks |
| Schedule destruction | Authorized individuals, verifying dependencies and waiting periods |
| Read audit | Authorized Security/Compliance, minimal metadata |
| Recover/restore | DR roles under tight procedural controls, tested periodically |

### 18.1. KMS Logs Must Not Carry Raw Data

Logs may record **key reference, action, workload identity, result, reason, timestamp, and policy version** as needed. Encryption context may appear in audits and must not be treated as secret. Never log plaintext DEKs, raw key material, personal identification numbers, file contents, or client data passed into unsafe fields. Manage KMS log permissions and retention commensurate with sensitivity.

### 18.2. Managing Outages

KMS unavailability can cause services needing encrypt/decrypt to fail. Never open a hardcoded "fallback key" or store plaintext in storage to preserve functionality. Consider:
- Designing HA and **key infrastructure availability** matching SLAs.
- **Bounded, risk-assessed** DEK/key-handle caching mechanisms, never cached indefinitely or shared across tenants.
- Defining safe behavior for **reads, writes, audits, backups, and batches** when keys are unavailable.
- Bounded retries/backoff to prevent request storms and avoid dumping sensitive data into DLQs/errors.
- Measuring downtime, job backlogs, and recovery capability **without relaxing decrypt permissions**.
- Testing **failure zones and DR**; do not assume keys in another region share identical identity/grant/context semantics.

### 18.3. HSM Does Not Replace Permission Maps

An HSM helps protect key operations and material per supported architecture, yet **an application using an HSM with an over-privileged token can still decrypt data out of purpose**. Application authorization, least privilege, minimal logging, and destination governance for plaintext remain required.

## 19. Derived Data and Inherited Key Policies

A new data artifact does not necessarily share the exact same category/key domain as its source, but must be **classified after evaluating content and inference potential**.

| Derived Artifact | Aspects to Evaluate | Do Not Assume |
| --- | --- | --- |
| **Thumbnail/preview** | Does it still show documents, faces, EXIF, metadata? | Low label merely due to small dimensions |
| **OCR/transcript** | May be easier to search and copy PII from than the image | Insensitive because it is "just text" |
| **Redacted PDF** | Have text layers, revisions, comments, and embedded files truly been stripped? | Safe merely because black boxes appear |
| **BI aggregate** | Can small groups or repeated queries infer individuals? | PUBLIC simply because names are absent |
| **Vector embedding** | Metadata, chunks, linkability, and queryability | Anonymous because not directly human-readable |
| **AI summary** | Does it repeat PII, infer health/finance, or expose sensitive evidence? | Lower label because rewritten by a model |
| **Masked display value** | Does the source still hold raw PII? | Original data protection keys are no longer needed |
| **Export CSV/ZIP** | Raw fields, metadata, nested data, new recipients? | Source keys protect the file post-download |
| **Backup snapshot** | Contains multiple assets/domains and legacy key versions | Can use one broadly readable key for all operators |

### 19.1. When Derived Data May Be Downgraded

For example, a RESTRICTED file is processed into a **statistical table verified not to expose small groups**, meeting purpose and declassification authority. The published table may use a key domain suited to the new label; however, **the original, raw OCR, and data mappings** must remain in their respective domains/retention. Downgrade decisions require records/versions, approvers, and **transformation verification**, not merely re-invoking a KMS API.

### 19.2. Key Domains Must Follow Actual Data Exposure

A search index carrying an INTERNAL metadata label while holding full text from RESTRICTED documents can cause search service IAM to decrypt more than intended. Policies must examine **actual content, categories, and index recipients**; a service using search should receive **permitted snippets** rather than decrypt rights on the entire source store.

## 20. Key Policies Across Storage and Transport Layers

Different platforms have distinct key management characteristics. The table below identifies **checkpoints**, without assuming a single cloud configuration.

| System | Possible Controls | Checkpoints Not to Skip |
| --- | --- | --- |
| **Database/volume** | Disk/TDE/volume encryption with managed keys | DBAs/services reading plaintext post-decrypt, field/row permissions |
| **Sensitive fields** | Application-level AEAD and narrow KEK/DEK domains | Where plaintext appears, queries/indexes, nonces/metadata |
| **Object storage** | Server-side encryption + object IAM; client/app encryption as needed | Bucket policies, versions, signed URLs, replicas, context |
| **Message broker** | Encryption at rest/TLS, topic/consumer ACLs, field minimization | Broker still holds payloads, headers/DLQ/replays, consumer rights |
| **Cache** | Encryption/volume protection where suitable, short TTL | Cache holding decrypted data, tenant isolation, invalidation |
| **Log/APM** | Encryption + restricted IAM/retention | Avoid capturing raw PII/secrets upfront |
| **Search/vector index** | Encrypted storage, per-tenant/index access, key domains | Pre-retrieval ACLs, chunks/meta/versions, and deletion |
| **Data warehouse** | Dataset/key boundaries, query identity, and export restrictions | Row/field scope, small groups, query result caches |
| **Backup/DR** | Backup encryption, key custody, and DR grants | Restorability, key versions, post-restore deletions/revocations |
| **Mobile/offline** | Device-encrypted storage/secure key APIs when supported | Plaintext on device, sync, screenshots, revocation |
| **Partner transfer** | Protected transport/objects, recipient-specific controls | Authorized recipients, external usage/retention |

### 20.1. Server-Side Encryption vs. Application-Side Encryption

Storage **SSE** protects bytes inside the storage system per service model and configuration, yet an application with GET permission can receive plaintext from storage. **Application-side/client-side encryption** can keep storage from reading content if keys remain outside storage scope, at the cost of added key custody, search, sharing, recovery, and authorized consumer delivery responsibilities.

Never equate client-side encryption with **end-to-end encryption** if keys are server-managed or the server can decrypt during normal operation. Accurately describe **who can access plaintext**.

### 20.2. TLS and Transport Channels

Encryption at rest does not protect bytes moving between services. Channels require **TLS with supported configurations and proper peer authentication**; mTLS can help service identity when deployed properly. Avoid passing DEKs, tokens, or sensitive payloads over plaintext HTTP or logging them in URLs/analytics. Still, TLS does not verify whether the recipient is authorized to use the data; policies and record scoping remain necessary.

### 20.3. Key Policies for Multi-Subscriber Events

If a topic carries both INTERNAL and RESTRICTED messages, a shared broker decryption key can mean **every authorized subscriber sees the payload**. A better design **separates topics/payloads by purpose, sends only references or minimal versions**, and protects sensitive fields at the appropriate layer when truly required. Field encryption does not replace consumer authorization or retention.

## 21. Backups, Restores, and Key Dependencies

Backup encryption is essential, yet can cause data loss if **key material or restore permissions are lost**.

### 21.1. Recovery Key Inventory

For each backup set, identify:
- Backup ID/chain, timeframe, and contained data classes/labels.
- Key domains, wrapped DEKs, and KEK/key versions needed for decryption.
- Key retention/recovery models compatible with backup retention periods.
- DR principals holding **authorized restore permissions**, not default decrypt permissions to mine data.
- Target regions/clusters/tenants and mechanisms preventing broader privileges than production.
- Procedures to **reapply deletions, corrections, current labels, and revoked access** post-restore.
- Periodic restore test evidence, including key-access failures and conflict resolution.

### 21.2. Do Not Destroy Keys Before Handling Valid Retained Copies

An old key may protect a snapshot needed for investigation or valid recovery. Before destroying a key, run a **dependency analysis**, checking holds/retention obligations, migration state, and final-copy decryptability; execute only with required approvals. Neither keep legacy keys forever nor schedule mechanical destruction by label alone.

### 21.3. Restores Can Resurrect Old Permissions

Old snapshots may hold files from before a label upgrade or validly deleted data. Before opening user access, **reconcile against current registries/ledgers**, update ACLs, labels, purposes, deletions/corrections, and issue key grants strictly sufficient for recovery tasks. Successful KMS decryption is a technical condition—**it does not mean that data should be served to consumers**.

## 22. Logs, Metrics, Key Audits, and Observability

Auditing helps detect **which services use keys, spikes in decryption frequency, grant changes, and unexpected domain access**. However, logs must never duplicate key material or payloads.

| Event | Metadata Safe to Log | Do Not Log |
| --- | --- | --- |
| Key provision/rotation | Key ref, owner, policy version, outcome, approver ref | Raw/imported key bytes |
| Key grant change | Principal ref, operation scope, effective time, change ID | Tokens/credentials or data content |
| Encrypt/decrypt | Asset ref, domain, action, timestamp, success/failure | Plaintext DEK, raw requests/ciphertext unnecessarily |
| Context mismatch | Policy rule, mismatch code, request ref | Context with PII, full raw filenames |
| Denied decrypt | Safe subject/asset ref, reason category | Customer names, addresses, documents, tokens |
| Key disable/destroy | Reason, authority, dependency check, outcome | Key backup secrets or access credentials |
| Migration | Old/new safe refs, batch count, verification status | Full plaintext or DEKs |
| Recovery | DR case, needed key versions, restore result | Raw recovered data in logs |

**Audit metadata can still link to an individual** or reveal sensitive domains. Restrict IAM, purpose, retention period, and readers; if key aliases are named after customers/documents, logs immediately expose names. Prefer **opaque references** and avoid writing raw encryption contexts carrying sensitive info.

### 22.1. Anomaly Detection

Monitor:
- Sudden decryption spikes by workload/key domain.
- Cross-tenant key access attempts or context mismatches.
- New services beginning to use RESTRICTED keys.
- Grants using wildcards/all-principals or policies anomalously broadening access.
- Rotation/migration failures, readback mismatches, or large backlogs.
- Usage of key versions no longer part of the migration plan.
- KMS denials/errors, latency, and outages affecting valid tasks.
- Copies/backups using keys outside the inventory.

**Higher decrypt counts alone do not prove data exfiltration**; they may stem from valid batches/retries. Analyze alongside asset scope, tasks, approvals, and seasonal patterns, avoiding automated disabling of critical keys without impact review.

## 23. Key Policy YAML: Illustrative Label-Based Implementation

The sample below is **hypothetical policy-as-code**, not the syntax of any specific KMS. Key IDs, registry references, owners, and labels are illustrative data.

~~~yaml
policy_id: commerce-classification-key-policy-v3
version: 3
state: APPROVED_POLICY
data_governance_owner: commerce-data-owner
key_management_owner: enterprise-key-management
security_review_ref: reviewed-crypto-boundary-v3
purpose_registry_ref: trusted-processing-purpose-registry
label_registry_ref: trusted-classification-catalog
tenant_registry_ref: trusted-identity-and-tenant-service

defaults:
  missing_verified_label: REVIEW_REQUIRED
  missing_category_or_owner: REVIEW_REQUIRED
  missing_purpose: DENY
  untrusted_client_key_alias: IGNORE
  key_policy_unavailable: DENY_AND_ALERT
  cross_tenant_access: DENY
  broad_decrypt_fallback: DISABLED

cryptographic_profile:
  approved_profile_ref: organization-approved-aead-profile
  rng_source: approved-cryptographic-rng
  encryption_context:
    trusted_references_only: true
    prohibited_sensitive_values: true
  require_aead_integrity_verification: true
  key_material_in_logs: DENY
  plaintext_cache: bounded_if_explicitly_reviewed

key_domains:
  - domain_id: internal-operations
    labels:
      - INTERNAL
    categories:
      - non_sensitive_operations
    boundary: application_and_environment
    kek_ref: kms-key-internal-operations
    encrypt_principals:
      - approved-internal-writer-service
    decrypt_principals:
      - approved-internal-reader-service
    permissions:
      require_application_authorization: true

  - domain_id: delivery-contact
    labels:
      - CONFIDENTIAL
    categories:
      - personal_contact
      - delivery_address
    boundary: tenant_and_delivery_purpose
    kek_ref: kms-key-delivery-contact
    dek_scope: per_approved_object
    encrypt_principals:
      - approved-shipment-writer
    decrypt_principals:
      - approved-assigned-delivery-contact-service
    permissions:
      require_tenant_and_shipment_relationship: true
      require_current_task_purpose: true
      allow_bulk_decrypt: false

  - domain_id: restricted-evidence
    labels:
      - RESTRICTED
    categories:
      - identity_document
      - sensitive_unstructured_content
    boundary: restricted_case_compartment
    kek_ref: kms-key-restricted-evidence
    dek_scope: per_approved_object
    decrypt_principals:
      - approved-evidence-review-workload
    permissions:
      require_case_specific_authorization: true
      require_managed_processing_channel: true
      prohibit_direct_analytics_decrypt: true
      prohibit_unapproved_ai_input: true
      prohibit_public_download: true

  - domain_id: secret-management
    labels:
      - RESTRICTED
    categories:
      - authentication_secret
    boundary: dedicated_secret_manager
    access_policy_ref: approved-service-secret-identity-policy
    prohibit_normal_event_payload: true
    prohibit_prompt_and_debug_log: true

operations:
  rotate:
    schedule_ref: approved-key-risk-and-rotation-schedule
    require_version_inventory: true
    require_recovery_test: true
  migrate_on_label_change:
    block_unapproved_new_decrypt: true
    validate_new_key_domain: true
    rewrap_or_reencrypt_by_reviewed_plan: true
    reconcile_old_grants_and_caches: true
  on_compromise:
    incident_runbook_ref: reviewed-key-incident-runbook
    require_copy_and_plaintext_exposure_assessment: true
  on_destroy:
    authorized_approval: required
    verify_backup_and_hold_dependencies: true
    require_final_disposition_evidence: true

derived_data:
  classify_by_actual_content_and_linkability: true
  allow_declassification_only_by_approved_process: true
  no_implicit_public_label_for_embedding: true
  no_unreviewed_shared_kek_for_cross_tenant_index: true

downstream:
  - storage_ciphertext_and_object_versions
  - cache_and_search_index
  - authorized_message_consumers
  - approved_ai_and_export_pipeline
  - encrypted_backup_and_recovery
  - approved_external_recipients

evidence:
  metadata_only:
    - asset_safe_ref
    - effective_label_version
    - key_policy_version
    - key_domain_ref
    - action
    - outcome
    - migration_or_incident_ref
  prohibited:
    - plaintext_data_key
    - raw_personal_identifier
    - access_token
    - raw_file_content

review_triggers:
  - new_classification_or_data_category
  - label_upgrade_or_declassification
  - new_tenant_or_recipient
  - new_key_grant_or_decrypt_principal
  - new_ai_model_tool_or_vector_index
  - changed_provider_region_or_kms_semantics
  - changed_retention_hold_or_backup
  - suspected_key_compromise
~~~

### 23.1. What Policy YAML Does Not Automatically Prove

- Terms like `APPROVED_POLICY`, `reviewed-`, and `approved-` are **illustrative names**; inspect real decision records/registries before use.
- `boundary: tenant_and_delivery_purpose` merely states intent; verify whether **actual IAM/grants/key aliases** enforce tenant/purpose under available mechanisms.
- `dek_scope: per_approved_object` requires concrete metadata, wrapped DEK, versioning, and lifecycle designs.
- `key_material_in_logs: DENY` requires **code scanning, integration tests, and exception-path verification**, not just a config entry.
- `require_aead_integrity_verification` requires trusted libraries and tamper/nonce/tag tests, not a generic KMS call.
- A KMS may not understand or support certain policy fields in YAML; **translate them into verifiable runtime configurations** rather than deploying fake flags.

## 24. Enforcement Pseudocode for Label Changes and Key Domain Transitions

This illustrates a flow for **review, rewrap/re-encryption, and grant revocation**, without describing a complete distributed transaction.

~~~python
def plan_key_domain_transition(asset_ref, requested_label, services):
    asset = services.catalog.load_current(asset_ref)
    if asset is None or asset.deleted:
        return {"decision": "REVIEW", "reason": "asset_unavailable"}

    label_change = services.classification.trusted_review_result(
        asset_ref, requested_label
    )
    if not label_change.approved_or_provisionally_restricted:
        return {"decision": "REVIEW", "reason": "label_not_verified"}

    current = services.key_inventory.current_envelope_metadata(asset)
    target = services.key_policy.key_domain_for(
        asset=asset,
        label=label_change.effective_label,
        category_tags=asset.category_tags,
    )
    if target is None:
        return {"decision": "DENY", "reason": "target_key_policy_missing"}

    services.authorization.restrict_new_access_for_transition(
        asset_ref, label_change.effective_label
    )
    plan = services.crypto_migration.build_versioned_plan(
        asset=asset,
        current_envelope=current,
        target_domain=target,
        label_version=label_change.version,
        include_derived_copies=True,
    )
    if not services.migration_guard.safely_approved(plan):
        return {"decision": "REVIEW", "reason": "migration_not_approved"}

    return {
        "decision": "MIGRATE",
        "asset_version": asset.version,
        "plan_ref": plan.safe_reference,
    }


def execute_key_transition(plan_ref, services):
    plan = services.crypto_migration.load_approved(plan_ref)
    if not services.migration_guard.revalidate_asset_label_hold_and_key(
        plan
    ):
        return {"status": "REVIEW", "reason": "state_changed"}

    job = services.crypto_migration.idempotent_job(plan)
    services.crypto_migration.execute_under_scoped_identity(job)
    verification = services.crypto_migration.verify_new_ciphertext(
        job, expected_key_domain=plan.target_domain
    )
    if not verification.passed:
        services.incident.raise_restricted_migration_failure(job.safe_ref)
        return {"status": "FAILED", "reason": "verification_failed"}

    services.authorization.invalidate_old_access_decisions(plan.asset_ref)
    services.key_grants.review_and_revoke_no_longer_needed(job)
    return {"status": "MIGRATED_VERIFIED", "job_ref": job.safe_ref}
~~~

### 24.1. Why Not Simply "Swap KEKs" by Editing the Key ID?

A wrapped DEK is protected under the old key; editing `key_ref` in metadata **does not turn it into a DEK wrapped with the new key**. Rewrap via the proper mechanism or re-encrypt the data, then verify decryptability under the new key/context. If unmigrated objects/replicas or valid backups still depend on legacy key material, revoking too early can cause data loss.

### 24.2. Migration States Must Reflect Reality

Useful states: **PLANNED, RESTRICTED_FOR_MIGRATION, RUNNING, PARTIALLY_MIGRATED, VERIFIED, FAILED, ROLLBACK_REVIEW, OLD_KEY_DECOMMISSION_PENDING**. A job reporting success does not prove caches/indexes and downstream stopped using old keys. **Per-storage-copy verification and reconciliation** are required.

## 25. Threat Modeling: Common Key Policy Failures

| Risk | Scenario | Control |
| --- | --- | --- |
| **Shared decrypt privilege** | One broad service decrypts all tenants | Narrow domains/grants, workload identity, API authz |
| **Key alias spoofing** | Client selects another key via query parameter | Trusted registry mapping and reject client input |
| **Label spoofing** | Client alters label to PUBLIC to use an easier key | Verified effective label and version |
| **Cross-tenant context confusion** | Service unwraps key using arbitrary `tenant_ref` | Source-bound context and IAM/grants |
| **Key admin can self-grant decrypt** | Admin grants themselves rights to read data | Separation of duties, approvals, audits |
| **DEK in logs** | Exception logs full KMS response | Sanitization, secret masking, and negative tests |
| **Nonce reuse** | AEAD encryption reuses nonce with same key | Approved libraries, proper state/random rules |
| **Unauthenticated cipher mode** | Bit flip alters data undetected | AEAD and tag verification |
| **Cryptographic downgrade** | Switches algorithm/profile to unapproved mechanism | Versioned crypto policy, allowlists |
| **Insecure random key** | Key derived from timestamp or predictable ID | Standard CSPRNG/KMS |
| **Cached plaintext after revoke** | Role revoked yet cache returns stale data | Cache isolation, TTL, invalidation, revalidation |
| **Stale wrapped DEK** | Key domain changed yet object still unwraps via old grant | Migration inventory, revoke after verification |
| **Backups with legacy key** | Old key destroyed before restore testing | Dependency graphs, recovery tests |
| **Misleading crypto erase** | Shared DEK or remaining backup keys/plaintext | Evaluate copy/key scope and evidence |
| **Metadata leakage** | Key alias/encryption context contains email | Opaque refs, audit logs and storage paths |
| **Unapproved reclassification** | Scanner false negative downgrades label, rewraps to looser domain | Authority/review and actual content checks |
| **AI tool overreach** | Agent requests decrypt of full record | Tool gateway, field projection, purpose |
| **Backup permission rollback** | Restores legacy ACLs/key grants | Reapply current access/deletion ledger |
| **KMS outage insecure fallback** | Service stores plaintext to avoid downtime | Fail-safe, resilience, and circuit breakers |
| **Partner copy outside control** | File decrypted and sent to uncontracted recipient | Recipient policy, minimization, lifecycle |
| **Secret copied to normal KMS data path** | Credentials placed in prompts or queues despite storage encryption | Secret managers, avoid excess transmission |
| **Insider key misuse** | Workload decrypts spike abnormally outside tasks | Least privilege, audit, monitoring, narrow break-glass |

### 25.1. Threat Boundaries Matter More Than Algorithm Names

Never judge a flow solely by "uses AES-256." Ask **where keys live, who creates and uses them, whether ciphertext is authenticated, where plaintext appears, whether services can cross tenants, how long old keys persist, and whether copies exist outside the data map**. A strong algorithm coupled with overly broad key grants still carries massive risk.

### 25.2. Use Vetted/Approved Libraries

Code examples are not an invitation to hand-roll primitives, customize modes, generate uncontrolled nonces/IVs, or skip tags. Organizations must define an **approved crypto profile**, current technical requirements per deployment system, and use trusted libraries backed by testing/security reviews.

## 26. End-to-End Positive and Negative Test Suite

| Test | Expectation |
| --- | --- |
| Valid tenant user, valid record, and approved purpose | Reads only allowed fields via matching key domain |
| Valid role user requesting another tenant's record | DENY before unwrap; leaks no key/metadata |
| Client sends `classification=INTERNAL` for a RESTRICTED file | Server enforces effective label from catalog |
| Client sends custom `key_alias` | Cannot unwrap via unauthorized key |
| BI service calls decrypt on identity-document key | Blocked by KMS grant/domain; minimal audit reason |
| Application lacks valid purpose | DENY even if workload holds corresponding KMS permissions |
| Unverified label | REVIEW_REQUIRED or fail-safe per policy; not auto-public |
| Record carries category `authentication_secret` | Excluded from normal events/prompts/logs |
| Two tenants with distinct keys/grants | Tenant A principal cannot use Tenant B's keys |
| Shared key domain but wrong record for user | PEP still returns DENY; KMS ALLOW does not override object authz |
| Wrapped DEK with wrong tenant encryption context | Unwrap/validation fails per design |
| Tampered AEAD tag/ciphertext | Decryption must fail; returns no plaintext |
| Ciphertext version differs from current asset | Handled via versioning/migration; never serves stale data unlawfully |
| KMS error/timeout | No plaintext fallback; raises alert |
| DEK/cipher material appears in error logs | Test FAILS; strip sensitive info from logs |
| Metadata encryption context contains phone number | Review/test detects and blocks pre-runtime |
| Scheduled KEK rotation | New writes use new version; legacy reads follow migration policy |
| Incomplete rewrap yet old key disabled | Job/runbook prevents loss of valid data |
| Re-encrypt RESTRICTED object | Verify AAD, version, integrity, and new domain grants |
| Unapproved label downgrade | Original is not moved to a less-restricted domain |
| Label upgrade from INTERNAL to RESTRICTED | Legacy access restricted and migration tracked |
| Grant revoked mid-export job | Revalidated prior to delivery per policy |
| Signed URL still valid after revocation | Tested and actual limits documented; never promise instant revocation |
| DEK shared across objects, crypto-erase requested for one | Does not break keys affecting other objects; REVIEW |
| Key destruction with backups still needing retention | Blocked/flagged for review by dependency checks |
| Backup restore using legacy key version | Recovers retained copies while enforcing current ACLs/labels/deletions |
| Vector search still queries deleted document | Deletion/retention test catches and resolves |
| AI tool requests decryption beyond field/record | Rejected by tool gateway and service policy |
| New CDC/event exports raw data to another consumer | Blocked by contract/recipient policy despite encrypted storage |
| Operator debug log captures plaintext post-decrypt | Detected by test; observability hardened |
| Staging uses unapproved production keys or raw data | Blocked/isolated; synthetic data by default |
| DR principal uses key outside approved case | DENY, audited, and alerted |
| New key imported without recovery plan | Disallowed for long-term recoverable data |

### 26.1. Testing Operational Viability Alongside Security

Run positive tests for **valid writes and reads, version migrations, backup restores, reads under KMS latency, large-file batching, and authorized offline usage**. If policy prevents decrypting records required to be kept or blocks valid workflows excessively, treat it as a design defect to fix cleanly rather than granting a "read all" service account as a temporary workaround.

### 26.2. Test Policies, Not Just Algorithms

A passing AEAD encrypt/decrypt unit test proves only that one crypto snippet runs. Include tests for **PDP/PEP, trusted metadata, grant enforcement, context binding, key selection, label migration, plaintext pipelines, signed links, caches, and restores**. Permission bugs typically live **outside** the encryption function.

## 27. Metrics for Evaluating Key Policy by Label

| Metric | How to Measure | Pitfalls |
| --- | --- | --- |
| **Label-to-key-policy coverage** | Asset/record classes with verified labels and domain mappings / total required assets | Mappings may have wrong scope/tenant |
| **Key grant least-privilege coverage** | Reviewed compliant principal grants / total grants in scope | Fewer roles doesn't prove field/record scoping is right |
| **Cross-tenant decrypt denials** | Wrong-tenant negative tests denied / total tests | Must test KMS and APIs/tools directly |
| **Effective key boundary** | Number of tenants/record classes a compromised principal can decrypt | Requires modeling effective permissions, not just key counts |
| **Rotation/migration completion** | Objects verified in new domain / objects requiring transition | A new key version doesn't prove all data was rekeyed |
| **Legacy-key dependency backlog** | Valid objects/backups still dependent on legacy keys | Never destroy before a plan is in place |
| **Unreviewed grant aging** | Overdue-review or unclear-scope grants | Existing grants may not even be actively used |
| **Context mismatch trend** | AAD/context errors by use case/principal | May stem from bugs/migrations rather than attacks |
| **KMS encrypt/decrypt error rate** | Errors, p95/p99 latency, retries by service | Never loosen permissions when KMS is slow |
| **Key incident response time** | From detection to permission restriction and copy handling | Disabling a key does not purge all plaintext |
| **Plaintext copy footprint** | Locations holding raw data post-decrypt, with purposes | Encryption at rest does not reduce copy count |
| **Sensitive key audit leakage** | Events containing tokens/DEKs/PII contexts | Zero findings does not prove all logs are clean |
| **Restore-key compatibility** | Restore drills passing key/version/ACL/deletion checks | Must test legacy snapshots and holds |
| **Authorized task completion** | Valid tasks completed alongside security controls | Denying everything looks "safe" but breaks business tasks |

### 27.1. Illustrative Coverage Count Example

A store contains **250** asset groups requiring key policies. **225** groups are mapped to reviewed key domains; documented coverage is **225/250 = 90%**. Yet the **25 unassessed groups** might include RESTRICTED attachments. Meanwhile, among the 225 mapped groups, **one service might still decrypt across all tenants**. Therefore, measure **verified grants and runtime authorization**, rather than equating coverage percentage with safety percentage.

### 27.2. KPIs Must Not Incentivize Reckless Key Proliferation

Optimizing for "as many KMS keys as possible" drives up cost, key-loss risk, and recovery complexity. The goal is **justifiable blast-radius reduction, accurate permissions, recoverability, and provable lifecycles**, not maximizing key counts.

## 28. Governance: Who Decides Key Policies and Who Enforces Them?

| Role | Responsibility |
| --- | --- |
| **Data owner** | Determines assets, labels, and usage/sharing scope within authority |
| **Data steward** | Inventory, classification metadata, lineage, and derived content |
| **Security/Cryptography architect** | Threat models, key boundaries, crypto profiles, and key policies |
| **KMS/HSM owner** | Provisioning, grants, rotation, disable/destroy, and auditing |
| **IAM owner** | Workload identities, roles, tokens, trust boundaries |
| **Application/API team** | User–record–purpose authorization, projections, and accurate context |
| **Data/AI team** | Key scopes for indexes/embeddings/tools, avoiding excess raw data |
| **Platform/Storage team** | SSE, database encryption, object versions, backups, DR |
| **Privacy/Legal/Records** | Processing conditions, retention, holds, rights, obligations, and reviews |
| **SRE/Operations** | Availability, KMS monitoring, safe failures, restore tests |
| **Incident response** | Key compromise triage, containment, evidence, and notifications when needed |
| **Partner/processor owner** | Reception conditions, decryption, retention, deletion, and external agreements |

### 28.1. Review Triggers

Re-review when:
- Adding data types, fields, documents, sensitive categories, or changing labels.
- Adding **tenants, products, regions, SaaS providers, or export/AI paths**.
- Changing **key custody, KMS/HSM, key grants, crypto profiles, or DEK granularity**.
- Changing service accounts, admin privileges, IAM, break-glass mechanisms, or token delegation.
- Switching from SSE to application-side encryption or vice versa.
- Adding **vector stores, OCR, AI caches, fine-tuning pipelines**, or new backup copies.
- Introducing new deletion requests, legal holds, retention rules, or backup/restore architecture changes.
- Experiencing key leaks, plaintext logs, cross-tenant decrypts, or failed migrations.
- Downgrading labels for publication or changing approved recipients.

### 28.2. Policy Approval Differs from Technical Deployment

Distinguish **POLICY_APPROVED** (rules approved), **KEY_GRANTS_DEPLOYED** (IAM/KMS actually applied), **DATA_MIGRATED_VERIFIED** (ciphertext transitioned/verified), and **OLD_KEY_RETIRED** (valid dependencies and old rights resolved). Do not use a single `"encrypted=true"` flag to represent all four.

## 29. Case Study: One Key for All Customer Data

**Context.** A delivery platform runs CustomerService, ShipmentService, Support, Finance, Object Storage, a Broker, an AI assistant, and Backups. On paper, data is labeled INTERNAL, CONFIDENTIAL, or RESTRICTED. However, the Platform team uses **one shared KEK** and grants a single service account decrypt permission across all applications. Uploaded ID photos are initially labeled INTERNAL; later, a scanner detects potential identity documents and upgrades them to RESTRICTED without changing the key domain. Object storage serves long-lived signed URLs and CDN caches fail to invalidate upon label changes. The broker publishes full CustomerEntity payloads; the AI index, debug logs, and staging retain raw copies. During a rotation test, ops creates a new key version and plans to destroy the old one immediately despite backup dependencies. A vendor debug role holds broad KMS decrypt permissions for troubleshooting.

### 29.1. Identifying Vulnerabilities

| Item | Issue | Remediation Direction |
| --- | --- | --- |
| **Key domain** | One principal decrypts all tiers/tenants | Separate by compartment/use case with narrow grants |
| **Classification** | Label upgraded yet legacy decrypt capabilities unchanged | Restrict access immediately, rewrap/re-encrypt per review |
| **Object delivery** | Links/cached previews survive label upgrade | Control URLs/proxies, TTL, invalidation, and post-checks |
| **Events** | Full CustomerEntity sent to every subscriber | Purpose-minimal DTOs; don't substitute encryption for authorization |
| **AI/index** | Raw data duplicated, out-of-scope indexing | RAG ACLs, input minimization, labels/retention for derived data |
| **Logging/test** | Plaintext outside source store | Metadata-only logs, synthetic fixtures, clean up legacy copies |
| **Key rotation** | Creating a new version mistaken for completed migration | Dependency inventory, verify data still using old keys |
| **Backups** | Risk of losing restorability if old keys are destroyed | Retain keys per dependency, DR drills, retire post-approval |
| **Vendor** | Debug service holds KMS decrypt-all | Reduced-data traces, case-bound break-glass when needed |
| **Retention** | Keys and data retained by generic label | Retention by purpose/record class, conditional crypto-erasure |

### 29.2. Step-by-Step Redesign

1. **Map data** across sources, objects, messages, caches, indexes, AI, exports, logs, staging, backups, and partners.
2. Verify **effective labels/categories** and source versions per asset type; handle UNKNOWN safely.
3. Define **key domains** for delivery contacts, financial evidence, restricted documents, and secret management based on risk boundaries.
4. Separate **IAM and grants**: use-case-scoped APIs, record-scoped data readers; key admins cannot self-decrypt.
5. Implement **envelope encryption** with suitable DEK scoping, policy-driven KEKs/domains, and trusted-metadata contexts.
6. For files upgraded to RESTRICTED, **block legacy access**, run verified migrations, and purge caches/URLs/AI indexes and old grants.
7. Minimize **message payloads**, strip PII from logs/traces, use synthetic test data, and govern derived copies.
8. Evaluate **backups/key version dependencies** before rotating/rekeying and destroying old keys.
9. Test **cross-tenant access, label spoofing, context mismatches, signed links, KMS outages, and restores**.
10. Operate dashboards tracking **grant drift, migration backlogs, plaintext copies, policy coverage, KMS availability, and data deletion evidence**.

### 29.3. Crucial Design Consideration

You do not necessarily need a new key for **every single record** if doing so breaks recoverability or adds disproportionate cost. However, you must prove that **blast radius, decryptors, tenants, purposes, categories, and copy lifecycles** remain within acceptable bounds. Every choice must document **residual risks** and response procedures if a service account is compromised.

## 30. Practical Exercise and Guided Solutions

### 30.1. Prompt

A company holds four assets:
- **A:** approved published guide documents, labeled PUBLIC.
- **B:** addresses and contact numbers for active deliveries, labeled CONFIDENTIAL / personal_contact.
- **C:** identity document photos from a Support request, labeled RESTRICTED / identity_document.
- **D:** revenue report CSV files potentially containing linkable customer IDs, labeled CONFIDENTIAL / derived_analytics.

Currently, the system uses **one key K-ALL** and one principal with encrypt/decrypt across all assets. Logistics staff need to see B for assigned shipments; Support needs only a partial preview of C, yet the API returns the original. D goes to BI; an AI provider receives C for OCR and retains raw requests with unclear retention. C was recently upgraded from INTERNAL to RESTRICTED, yet snapshots and previews still use the old domain. Platform proposes "just change the label and rotate the KEK." One evidence record is under a valid hold, while other tickets have exceeded their purpose.

**Requirements:**
1. Build an **asset/category/label/purpose/key domain** matrix for A–D.
2. Select **DEK/KEK** granularity matching risk, detailing trade-offs and authorized decryptors.
3. Design authorization for Logistics users, Support reviewers, BI, and the AI processor.
4. Describe the **envelope encrypt/decrypt** flow with verified labels, context, and permission checks.
5. Distinguish **rotate, rewrap, re-encrypt, revoke grant, and key destroy**.
6. Design handling for C upon upgrade to RESTRICTED, including previews, CDN, vector/OCR, snapshots, and recipients.
7. Evaluate why a **hold does not mean keeping all keys/data forever**.
8. Propose at least **10 negative tests** and metrics proving control enforcement.
9. State the limits of **crypto-erasure** for data already sent to the AI provider and clients.
10. Show how to handle KMS outages without writing plaintext to disk while waiting.

### 30.2. Guided Solutions

**Q1–2:** Published A may be distributed publicly per policy, though integrity and source/drafts remain governed. B should use a delivery domain isolated from BI with decrypt principals scoped by shipment assignment; C uses an evidence/restricted domain with per-object DEKs where appropriate; D uses reporting keys/permissions, requiring linkability and recipient review. Never substitute key bit-length for scope/authorization.

**Q3–4:** The Logistics service checks identity, tenant, active shipment assignment, and purpose before unwrapping the specific object/field; Support receives only a **data-minimized preview** if approved, never the raw file; BI reads only permitted reports/aggregates; the AI provider requires separate assessment on minimal data, recipient, processing location, and retention. KMS grants do not natively know these relationships.

**Q5:** Rotation changes key versions for new operations; rewrap re-protects the same DEK; re-encryption encrypts data under a new DEK/domain; grant revocation blocks key usage per platform semantics; destruction disposes of key material once all dependencies are assessed. Never conflate these actions.

**Q6:** Restrict access under the new label immediately; verify exact versions, migrate to the restricted domain, verify ciphertext, safely revoke old grants, invalidate previews/CDN/links, locate generated OCR/vectors/exports, and assess copies. Scheduled retained backups must be protected and reconciled against current policy on restore.

**Q7:** Holds apply strictly to relevant assets/fields/timeframes with owners and review dates; keys are kept where needed to decrypt preserved data, without thereby granting broad decrypt permissions or keeping unrelated temporary copies.

**Q8:** Test client label spoofing, key alias spoofing, cross-tenant DEKs, BI decrypting key C, Support fetching originals, tampered tags, context mismatches, rotating without backup readability, destroying prior to dependency checks, stale signed URLs, plaintext DEKs in logs, unapproved providers, KMS outage fallbacks, and restoring pre-upgrade snapshots. Metrics include key-policy coverage, narrowly scoped grants, migration verification, legacy dependencies, plaintext copies, anomalous decrypts, and task completion.

**Q9–10:** Destroying source keys does not erase plaintext already received by providers/clients, prompt caches, training data, or screenshots. Data maps, retention, and recipient governance are required. On KMS outage, rely on HA design/bounded retries, fail-safe handling, queue/backlog governance, and runbooks; **never store plaintext hoping to encrypt it later**.

## 31. Common Misconceptions

| Misconception | Why It Is Wrong | Appropriate Approach |
| --- | --- | --- |
| "RESTRICTED must use a custom proprietary algorithm." | Hard to verify and error-prone | Approved crypto profiles, strict boundaries/permissions |
| "One key per label is always best." | Ignores tenants, compartments, blast radius | Domains based on threat model and purpose |
| "AES-256 means everyone is protected." | Decrypt-capable services may serve wrong users | PEP/object authorization and minimization |
| "KMS ALLOW is enough for a user to view a ticket." | KMS does not know ticket assignments | Backend checks for user–record–purpose |
| "Client-sent encryption context is a trusted source." | Clients can spoof tenants/assets | Context derived from verified registries/identities |
| "Tenant in AAD prevents all IDOR automatically." | Only binds data cryptographically | Source authorization prior to delivering bytes |
| "Encryption context is secret information." | Can appear in metadata/audits | Opaque refs; no PII/secrets |
| "Rotating the KEK re-encrypts all ciphertexts." | Old keys/versions may still guard old data | Inventory, rewrap/rekey, and verification |
| "Disabling a key erases all old plaintext." | Plaintext caches, downloads, and providers persist | Downstream/recipient management |
| "Deleting a wrapped DEK guarantees crypto-erase." | Copies, alternate wrappings, and plaintext may remain | Key/copy dependency evaluation |
| "Encrypted backups guarantee recoverability." | Lost keys/permissions render copies unusable | DR grants and restore drills |
| "Key admins should hold decrypt rights for convenience." | Expands insider access | Separation of duties and narrow break-glass |
| "Embeddings are unreadable so they need no key policy." | Metadata/vectors can remain sensitive | Labels/ACLs/retention for derived data |
| "Encrypted logs mean raw PII can be kept forever." | Data minimization and retention still apply | Metadata-only logs, bounded lifecycles |
| "Downgrading only requires changing the key alias." | Original still holds sensitive content | Approved declassification/redaction |
| "Deleting the source means no copies exist." | Caches, DLQs, AI, exports, backups exist | Data lineage and deletion verification |
| "More keys always equals more security." | Increases errors, complicates recovery; grants may stay broad | Justified key granularity design |
| "On KMS error, temporarily write plaintext." | Creates highest-risk copies during incidents | Approved fail-safe and resilience |

## 32. Implementation Checklist for Key Policy by Label

- [ ] Data inventory covers assets, owners, categories, verified labels, purposes, tenants, and lineage.
- [ ] Client-declared labels or unreviewed AI outputs are never used to pick key domains.
- [ ] A **threat model** covers plaintext, key material, service identities, and copies.
- [ ] Key-policy controls are distinguished from **authorization and retention**.
- [ ] **Key domain mappings** exist by use case, compartment, and tenant as needed.
- [ ] **DEK granularity, KEK scope, and blast radius** are rigorously assessed.
- [ ] Approved crypto profiles/libraries, AEAD/tags, and nonce policies are in place.
- [ ] Keys are never derived from predictable data or custom primitives.
- [ ] KMS/HSM custody and scoped encrypt/decrypt/wrap/unwrap rights are enforced.
- [ ] Key administration and data readability are role-separated where risk warrants.
- [ ] Application PEPs verify **subject/action/resource/purpose/tenant/field** before unwrap.
- [ ] KMS grants avoid wildcard decrypts broader than business goals.
- [ ] Encryption context/AAD uses trusted metadata without PII/secrets.
- [ ] Users cannot arbitrarily select key aliases, object paths, or labels.
- [ ] Plaintext/DEKs exist only at needed processing points and are excluded from logs/exceptions.
- [ ] KMS outage plans **do not fall back to plaintext**.
- [ ] Inventory tracks key versions, wrapped DEKs, and ciphertext dependencies.
- [ ] Rotation, rewrap, re-encryption, disable/revoke/destroy are clearly distinguished.
- [ ] Every migration includes dry-runs, version checks, batching, integrity verification, and recovery.
- [ ] Old keys are not destroyed before addressing backups/holds and recoverable copies.
- [ ] Label upgrades trigger access restrictions, migration, cache/index/link invalidation, and reviews.
- [ ] Declassification requires approval and content verification; never auto-open looser domains.
- [ ] PDFs/images/OCR/previews and derived data have dedicated labels, key scopes, and retention.
- [ ] Search/embeddings/AI memory/prompt caches are never assumed anonymous by default.
- [ ] Brokers/events/DLQs carry minimal payloads, protecting headers/keys and consumer rights.
- [ ] Storage encryption is not mistaken for user, API, or partner authorization.
- [ ] File exports/downloads enforce recipients, scopes, TTLs, retention, and realistic revocation.
- [ ] KMS, audit, and APM logs record minimal metadata with separate access/retention.
- [ ] Crypto-erasure is marked complete only after verifying **key copies and plaintext copies**.
- [ ] Backups include key recovery plans, decryptable versions, and restore drills.
- [ ] Restores reapply **current labels, ACLs, and correction/deletion ledgers** before opening reads.
- [ ] Test/staging use synthetic data and key domains isolated from production per policy.
- [ ] Negative tests cover label spoofing, IDOR, over-privileged grants, context mismatches, and tag tampering.
- [ ] Tests cover rotation, key compromise, cross-tenant, KMS outage, caches, and backups.
- [ ] Metrics track key grants, drift, migration backlogs, plaintext footprints, and KMS errors.
- [ ] Changes to policies/roles/providers/recipients/categories or retention trigger reviews.
- [ ] Owners and authority exist for key disable, revoke, destroy, exceptions, and incidents.

**Key takeaway:** **Key policy by label is not a translation from label names to key bit-lengths.** It is a verifiable design governing **boundaries and lifecycles of decryption capability**: which assets are classified and used for which purposes, what scopes DEKs/KEKs protect, which workloads may unwrap, who enforces user–record authorization, how keys/grants/derived data transition when labels change, and how ciphertext, plaintext copies, and key dependencies are handled at end-of-purpose. Strong encryption only achieves full value alongside **trusted labels, least privilege, data minimization, retention, deletion, backups/restores, and real operational evidence**.

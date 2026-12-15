# Classification and encryption

## 1. Lesson objectives

**Classification** answers: *How sensitive is this data, who needs to use it, for what purpose may it be used, and under what standards must it be protected?*

**Encryption** answers: *How can data be transformed into a form unreadable without the appropriate decryption key?*

The two activities are closely related but not synonymous. **Classification is a decision about risk and policy; encryption is one of the technical measures to enforce policy.** Within data protection and minimization, classification labels also guide collection limits, masking, authorization, retention, deletion, and copy protection.

After this lesson, learners can:

- Explain why data must be classified before selecting encryption scope, placement, and mechanisms.
- Build a matrix from data labels to encryption requirements in transit, at rest, and in use, factoring in the threat model.
- Distinguish TLS, disk/database-level encryption, application-layer field encryption, tokenization, masking, and hashing.
- Design encryption and decryption flows with **key management, authentication, purpose-based authorization, and auditing**.
- Handle sensitive data in copies, backups, logs, test environments, analytics warehouses, and upon retention expiration.
- Identify encryption's limitations, especially when authorized applications can still decrypt data and when data is over-collected.

This lesson uses an e-commerce system example with customer, order, and payment tables. Illustrative classification levels and encryption policies must be tailored by the organization to its risk model, deployment architecture, and applicable requirements.

## 2. Causal relationship between classification and encryption

A system usually needs to answer four questions in order:

1. **What is this data?** Personal identifiers, purchase history, system config, payment tokens, or public documentation?
2. **How critical is the data?** What damage could occur if it is read, altered, lost, or shared outside its purpose?
3. **Where does the data flow and who can access it?** Browsers, APIs, internal services, DBs, ETL, analytics warehouses, admin machines, backups?
4. **Which controls are needed at each point?** Transport encryption, storage encryption, field encryption, access control, masking, export restrictions, or removing redundant data?

For example, `customer.email` is classified as **Restricted** because it can directly link to an individual. That yields verifiable requirements:

- Do not put emails in routine logs or test datasets.
- Protect transport channels and backups.
- Only notification/transaction services and approved tasks may receive plaintext emails.
- If unauthorized reading at the database layer is in the threat model, consider **application-layer field encryption**, with keys kept outside the database read permission boundary.
- Store emails only while a valid purpose remains; revenue analysts do not need to receive emails.

Simply recording a `Restricted` label in a data catalog without tying it to access permissions and deployment configuration means classification is not enforced. Conversely, encrypting the entire disk while letting every service run `SELECT email` does not satisfy purpose limitation.

### 2.1. What classification decides and what encryption does not solve

| Classification determines | Encryption supports | What encryption alone does not solve |
|---|---|---|
| Sensitivity level of each field/dataset | Protection requirements for data at rest or in transit | Whether the data truly needs to be collected |
| Permitted sharing boundaries | Reduces readability across compromised boundaries | Whether legitimate users view data for the right purpose |
| Access conditions for sensitive values | Only entities with keys/decryption capability see plaintext | Access control for services already granted decryption rights |
| Lifecycle retention, deletion, and copies | Backup encryption; supports key destruction under right conditions | Plaintext existing in logs, caches, exports, screenshots, or recipient machines |
| Impact when data is modified | Authenticated encryption can help detect ciphertext tampering | Business validation, authorization controls, and data correctness |

**Principle:** unnecessary data should **not be collected or should be deleted**, rather than collected and justified for retention via encryption.

## 3. Classification matrix and encryption requirements

A four-tier reference model consists of **Public → Internal → Confidential → Restricted**. These are internal labels; protection levels are determined by impact, combined data, purpose, and identifiability—not by column names or SQL data types.

| Label | Example | Encryption in transit | Encryption at rest | Accompanying measures |
|---|---|---|---|---|
| **Public** | Published product descriptions | TLS per general service standard | Apply platform storage protection policy | Integrity controls, publishing workflow |
| **Internal** | Operational metrics, internal plans | TLS for connections across trust boundaries | Disk/volume or storage service encryption per org standard | Authentication, role limits, access logs |
| **Confidential** | Customer-linked transaction history, internal pricing | TLS for all flows carrying data | Storage encryption; consider separate keys and protection zones | Least privilege, export limits, audit, output masking |
| **Restricted** | Email, phone, delivery address, authentication secrets, usable tokens | TLS with appropriate mutual authentication; limit intermediaries | Storage encryption; **application-layer field encryption when required by threat model** | Separate decryption permissions, key management, task-based control, no plaintext logs, strict retention |

The matrix does not mean every `Restricted` column must use the same algorithm or have its own separate key. Design must rest on the **threats to mitigate** and impact on querying, availability, recovery, and operability.

An ordinary-looking field can gain sensitivity when combined. For example, `order_total` and `ordered_at` do not directly name a person; joined with `customer_id` and `email`, the result forms a personal transaction history. Post-join tables/projections must be reclassified; do not assume labels can be downgraded because some columns are encrypted.

### 3.1. Do not derive encryption requirements from labels alone

The same `Confidential` label can be implemented differently:

- Internal table data on centrally managed servers may fit volume encryption and DB permission controls.
- Data shared with partners may require recipient-specific encryption, transfer channels, and usage terms.
- Data that database administrators **should not view in plaintext** may need application-layer encryption with keys managed by a separate service.

Thus, a complete rule typically takes the form **label + data type + location + purpose + accessor + threat model → protection controls**.

## 4. Choosing the right encryption layer for the threat model

### 4.1. Encryption in transit

TLS protects information traversing network links between components, such as browser ↔ API, API ↔ database, service ↔ message broker, pipeline ↔ object storage. For internal service-to-service communication, mTLS can authenticate both ends when architecture requires.

TLS **does not protect plaintext after the receiver decrypts it**. If a gateway terminates TLS and logs the raw `Authorization` header or JSON request, data still leaks via logs. If an intermediary terminates and re-establishes TLS, trust boundaries at that intermediary must be evaluated.

### 4.2. Encryption at rest

Full disk/volume encryption, database transparent data encryption (TDE), or object storage encryption reduces impact when disks, storage files, or snapshots are obtained outside authorized access paths.

Crucial limitation: an authorized SQL query typically receives **plaintext data** because the database or storage layer decrypts automatically. Therefore, TDE is insufficient to stop an over-privileged database account from reading sensitive columns.

### 4.3. Application-layer / field-level encryption

The application encrypts `email` or `delivery_address` before writing to the DB. The DB stores ciphertext; only services authorized to decrypt can restore plaintext. This separates the protection boundary from storage and database read permissions.

Trade-offs to weigh:

- Standard `LIKE`, sorting, or indexing cannot run on plaintext content that the DB lacks.
- Proper randomized encryption yields different ciphertexts for identical values, preventing direct equality lookups.
- Legitimate decrypting applications can still be compromised or abused; authorization policies, auditing, and access volume limits remain necessary.
- Key management, key rotation, incident recovery, and performance become part of data design.

For columns needing equality lookup, consider a **derived HMAC index with a separate key**, though an index still reveals equality relationships, frequency distribution, and may enable guessing attacks based on data distribution. This option requires separate evaluation; never use unkeyed hashes of emails/phone numbers as a safe anonymization solution.

### 4.4. End-to-end encryption

When only defined endpoints hold keys and decrypt, intermediaries cannot read encrypted content. This model suits certain messaging or document types, yet is difficult for workflows requiring server-side search, payment processing, user support, or content inspection.

Do not call HTTPS transport "end-to-end encryption" if the application server or proxy can decrypt and process the data.

### 4.5. Brief comparison by risk type

| Risk | TLS | TDE/volume encryption | Application field encryption |
|---|---|---|---|
| Network eavesdropper | Protects properly configured TLS channel | Does not directly address | Protects ciphertext in transit; metadata still needs protection |
| Stolen encrypted disk or snapshot | Does not directly address | Helpful | Helpful for encrypted fields |
| Reading DB storage files outside DBMS | Does not directly address | Helpful | Helpful |
| SQL account with column read privilege | Does not block | Does not block plaintext results | Can block plaintext reads if account lacks key/decryption gate |
| Legitimate app abused to decrypt | Does not block | Does not block | Insufficient alone; needs authorization and monitoring |
| Plaintext written to application logs | Does not block | Protects logs only at rest | Does not block if app decrypts then logs |
| Data collection beyond purpose | Does not block | Does not block | Does not block |

## 5. Linking labels to technical policies

Design data policies that can be checked at points of use, rather than leaving labels in a data catalog as standalone descriptive notes.

Example of an **illustrative** data dictionary, not ready-made config for a specific KMS or framework:

~~~yaml
dataset: commerce.customer_profiles
owner: customer_operations
classification: restricted
fields:
  - name: customer_id
    classification: confidential
    category: indirect_identifier
    purposes: [order_fulfillment, customer_support]
    encryption:
      in_transit: tls
      at_rest: platform_encryption
  - name: email
    classification: restricted
    category: direct_identifier
    purposes: [login, transactional_notifications]
    access:
      plaintext_readers: [identity_service, notification_service]
      bulk_export: denied_by_default
    encryption:
      in_transit: tls
      at_rest: platform_encryption
      field_level: envelope_aead
      key_scope: customer_identity_domain
    logging: redact
  - name: delivery_address
    classification: restricted
    category: contact_location
    purposes: [order_delivery]
    access:
      plaintext_readers: [delivery_service]
    encryption:
      field_level: envelope_aead
      key_scope: order_delivery_domain
    logging: omit
retention:
  policy_ref: customer-data-retention-policy
  reevaluate_on: [purpose_complete, account_closed, deletion_request]
change_control:
  review_on: [new_field, new_purpose, new_recipient, new_export]
~~~

Names like `envelope_aead`, `customer_identity_domain`, and `policy_ref` are descriptive conventions only. Implementation requires a unified catalog and policy enforcement mechanism: which data source, schema, roles may decrypt, which tasks may use it, and which events trigger deletion.

Example condensed enforcement table:

| Data | Label | Plaintext readers | Encryption layers | Exportable data |
|---|---|---|---|---|
| `product_catalog.title` | Public | Product users | TLS and platform policy | Approved product titles |
| `orders.order_total` | Confidential | Order service and authorized roles | TLS + storage encryption | Aggregated metrics for reports |
| `customer_profiles.email` | Restricted | Identity/notification services by purpose | TLS + storage encryption + field encryption if needed | No bulk export; approved outputs only |
| `orders.delivery_address` | Restricted | Delivery service during order handling | TLS + field encryption when DB isolation needed | Minimal fields for shipping partner |
| `payment_methods.payment_token` | Restricted | Authorized payment service | Encryption per token architecture and provider | Restrict taking tokens outside payment boundary |

Distinguish `payment_token` from payment card numbers: token risk depends on usability, reversibility, and permitted scope; never assume it is automatically safe merely because it is not the raw card number.

## 6. Designing field encryption and key management

A common pattern is **envelope encryption**:

- **DEK (Data Encryption Key):** key used directly to encrypt a value or data group.
- **KEK (Key Encryption Key):** key protected by a key management system (KMS/HSM), used to wrap the DEK.
- **Ciphertext:** encrypted content, accompanied by nonce/IV, authentication tag, and metadata needed to determine decryption.
- **AAD (Additional Authenticated Data):** associated data that is authenticated but unencrypted, such as tenant ID, field type, and format version.

### 6.1. Data flow diagram

~~~mermaid
flowchart LR
    U["Authenticated user"] --> S["Business service<br/>verifies access and purpose"]
    S --> P["Classification + policy<br/>authorizes decryption"]
    P --> K["KMS / HSM<br/>grants KEK usage"]
    S --> E["Field encryption<br/>DEK + AEAD"]
    K --> E
    E --> D[("DB<br/>ciphertext + wrapped DEK")]
    D --> S
    S --> A["Minimal output<br/>and masking"]
    S --> L["Audit metadata<br/>without plaintext"]
~~~

General flow:

1. The service receives data over a protected connection; checks identity, tenant, purpose, and processing rights.
2. For labeled fields where policy requires application-layer encryption, the service obtains or generates a DEK per the key management design.
3. Use a suitable authenticated encryption algorithm, such as **AES-GCM**, with a nonce never reused under the same key.
4. Store ciphertext along with necessary decryption metadata and the wrapped DEK; never write plaintext secret keys to the database or logs.
5. On a view request, authenticate and authorize **before** allowing decryption; limit output to genuinely needed fields.
6. Audit caller, purpose, record, allow/deny outcome, and key used, while avoiding logging plaintext or key material.

### 6.2. Pseudocode example

This is **design-descriptive pseudocode**, not a custom cryptographic library to implement from scratch:

~~~text
function saveDeliveryAddress(actor, orderId, tenantId, address):
    assertAuthorized(actor, "write_delivery_address", orderId, tenantId)
    assertPurpose(actor, "order_delivery")

    dek = keyManager.generateDataKey(keyScope = tenantId + "/delivery")
    nonce = secureRandomNonceForAead()
    aad = encodeCanonical(tenantId, orderId, "delivery_address", schemaVersion)
    ciphertextWithTag = AEAD.encrypt(dek.plaintext, nonce, address, aad)

    database.store({
        order_id: orderId,
        delivery_address_ciphertext: ciphertextWithTag,
        delivery_address_nonce: nonce,
        encrypted_dek: dek.wrapped,
        key_reference: dek.keyReference,
        schema_version: schemaVersion
    })

    securelyDiscardTemporaryPlaintext(dek.plaintext)
    auditWithoutSensitiveValues(actor, "write_delivery_address", orderId)
~~~

In real implementations, vetted security libraries and KMS determine nonce generation, ciphertext format, key lifecycle management, and memory cleanup. Do not invent custom algorithms or key distribution schemes. AES-GCM strictly requires **nonce uniqueness per key**. AAD must be reconstructed identically during decryption; use a structured/canonical encoding to avoid ambiguity from arbitrary string concatenation.

For instance, AAD containing `tenantId` and `orderId` detects if ciphertext is swapped onto another record or tenant. AAD does not conceal metadata, so never put secrets needing confidentiality into AAD.

### 6.3. Key management is part of classification

Higher labels generally require clearer decisions on **who controls keys** and **who may invoke decryption**:

| Decision | Question to answer |
|---|---|
| Key scope | Key per whole system, domain, tenant, dataset, or record? |
| Key usage permissions | Which roles can encrypt, decrypt, wrap, unwrap, and administer config? |
| Separation of duties | Can DB administrators also use decryption keys? |
| Rotation | Does changing a KEK only re-wrap DEKs, or must data be re-encrypted with new DEKs? |
| Recovery | If a key is lost, is there an approved, audited recovery mechanism? |
| Incident | Upon suspected key exposure, can we isolate, revoke permissions, and re-encrypt affected scope? |
| Deletion | Do key copies or DEKs persist beyond retention policy? |

**Do not place keys in the same store under the same permission domain that encryption is meant to protect against.** Keeping keys in environment variables or config files also requires strict controls; for sensitive data, prefer dedicated KMS and service/task-scoped permissions.

**Rotating a KEK does not mean ciphertext has been re-encrypted.** Re-wrapping DEKs leaves underlying data encrypted under the old DEKs. When a DEK is compromised, generating a new DEK and re-encrypting data may be required, along with a format migration plan and old-key revocation.

## 7. Encryption must go hand in hand with access control and masking

Consider a support agent needing to check whether an order was delivered. The order service can decrypt the shipping address for logistics, yet the support UI **does not need to return the full address**.

Example reasonable API response:

~~~json
{
  "orderId": "ORD-1258",
  "status": "DELIVERED",
  "deliveryArea": "District 3",
  "contactHint": "***1234"
}
~~~

The API should enforce order- and tenant-level permissions and return only permitted fields. Avoid `decrypt all fields → serialize full object → mask in UI`, as plaintext already appears in network responses, caches, or debugging tools before masking.

Comparing related techniques:

| Technique | Primary goal | Recoverable? | Limitations |
|---|---|---|---|
| **Encryption** | Keep secret from actors lacking keys | Yes, with appropriate key and authorization | Does not stop authorized decryptors from misusing data |
| **Masking** | Limit portion of value displayed/exposed | Depends on implementation and permissions to original | Late UI masking still leaks data via API |
| **Tokenization** | Replace value with reference or surrogate token | Possible via vault/mapping or defined mechanism | Tokens can still be used or linked |
| **Hashing** | Produce one-way digest for matching/checking | Not decryptable in the normal sense | Low-entropy values are guessable; never use simple hashes to anonymize PII |
| **Minimization** | Avoid collecting or processing excess fields | Not applicable | Requires decisions on purpose and business needs |
| **Access control** | Restrict who may view/do what and with which data | Not applicable | Must be checked on all access paths; error-prone if UI-only |

These techniques complement each other. For example, **encrypted email in the DB** must still be restricted when decrypted for notifications; a revenue report needs only aggregated metrics and does not need to carry encrypted emails along.

## 8. When encryption affects queries and analytics

### 8.1. Searching by email

If each email is randomly encrypted with a distinct nonce, two identical emails produce different ciphertexts. Therefore, the following statement **no longer equates to plaintext search**:

~~~sql
SELECT customer_id
FROM customer_profiles
WHERE email_ciphertext = :encrypted_input;
~~~

A design may use a separate HMAC index over normalized values:

~~~text
email_normalized = normalizeEmailAccordingToProductRules(email)
email_lookup_tag = HMAC(lookupKey, email_normalized)

STORE(email_ciphertext, email_lookup_tag)

LOOKUP:
  tag = HMAC(lookupKey, normalizeEmailAccordingToProductRules(input))
  candidates = queryByLookupTag(tag)
  authorizeAndDecryptOnlyRequiredCandidates(candidates)
~~~

**An HMAC index is not anonymization** and does not replace permission limits: the index reveals which records share the same value, is vulnerable to frequency analysis, and depends on key protection quality. You must decide normalization rules, key collision/rotation handling, and ensure lookup logic does not leak account existence information.

### 8.2. Data analytics

If the BI team only needs monthly/regional revenue, build a field-minimized dataset directly in the pipeline:

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS month,
    delivery_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue
FROM authorized_orders_for_analytics
GROUP BY DATE_TRUNC('month', placed_at), delivery_region;
~~~

`authorized_orders_for_analytics` is a purpose- and scope-controlled view/source, not a pre-existing table name. Aggregated results must still be checked for **small groups, differencing across queries, and joinability with external sources**. Encryption at the source does not mean data decrypted for analytics may be freely shared.

### 8.3. A control selection flowchart

~~~mermaid
flowchart TD
    A["Is data truly needed for purpose?"] -->|No| X["Do not collect / remove"]
    A -->|Yes| B["Classify data and assess risk"]
    B --> C["Apply TLS + standard storage encryption"]
    C --> D{"Who needs plaintext?<br/>Isolate permissions from DB?"}
    D -->|Isolation required| E["App-layer field encryption<br/>KMS + decryption authz"]
    D -->|Not yet needed| F["DB/API controls<br/>least privilege"]
    E --> G["Return only needed data<br/>masking / aggregation"]
    F --> G
    G --> H["Attach retention and handle copies"]
~~~

## 9. Classification and encryption across the full lifecycle

### 9.1. Data in use and logs

Storage encryption does not stop plaintext from appearing in RAM, traces, application errors, request logs, core dumps, query results, caches, or dashboards. For `Restricted` fields:

- Decrypt only in authorized tasks and within necessary scope.
- Avoid storing plaintext in logs, analytics events, error messages, metric labels, URL query strings, and third-party monitoring systems.
- Prefer non-sensitive metadata (event codes, error codes, managed correlation IDs) for monitoring.
- Set log retention periods and restrict re-exporting data.
- Check exception-handling paths: stack traces or debug dumps must not reveal keys, secrets, or sensitive payloads.

### 9.2. Backups, replicas, exports, and test environments

Every copy inherits risks from the source data:

| Where data goes | Minimum controls to consider |
|---|---|
| Backups/snapshots | Encrypt copies, restrict restore rights, key management, retention, and controlled recovery tests |
| Read replicas | TLS during replication if needed, storage encryption, restrict SQL accounts, monitor access |
| ETL/warehouse | Preserve lineage and column labels; carry only needed fields, prevent plaintext in staging/logs |
| CSV/Parquet exports | Limit fields/recipients, appropriate encryption in transit and at rest, expiration or deletion schedules |
| Test environments | Prefer synthetic/artificial data; if real data is mandatory, require approval, controls, and appropriate transformation |
| Logs/queues/caches | Exclude plaintext where possible; if needed for processing, attach authorization, TTL, encryption, and corresponding deletion policy |

A CSV file containing emails exported out of the system is no longer protected solely by **the source database's TDE**. Classification must evaluate the **output data** and recipient boundaries.

### 9.3. Retention, data deletion, and crypto-shredding

Classification identifies which information needs stricter retention schedules, yet actual duration depends on **usage purpose, retention obligations, and approved procedures**. Encryption is not a substitute for retention.

**Crypto-shredding** renders encrypted data undecryptable by destroying the appropriate keys. However, it supports effective deletion only when these conditions hold:

- The destroyed key has **no remaining recovery/escrow copies**, accounting for key persistence in caches, backups, or management systems.
- Key scope is narrow enough not to accidentally destroy data that must still be retained.
- No plaintext remains in logs, exports, caches, decrypted backups, receiving systems, or derived data outside control scope.
- Processes can verify no decryption path remains and identify copies still awaiting lifecycle expiration.

**Deleting a KEK does not always delete data**, as plaintext DEKs or DEKs wrapped under other KEKs may still exist. Likewise, destroying a shared key to delete one individual can destroy everyone else's data.

For example, when the shipping purpose ends, the system must verify deletion of `delivery_address` from the orders table, staging tables, shipping files, indexes, and related logs per policy. If an isolated key is used for that dataset, key destruction can be **part** of the deletion process; outcomes must be assessed across the entire data path and copy responsibilities.

## 10. Common mistakes and how to prevent them

| Mistake | Consequence | Remedy |
|---|---|---|
| "TDE is enabled so DB admins cannot see customer info" | Authorized queries still return plaintext | Enforce access control and consider field encryption with keys outside DB permission domain |
| "Encryption makes data non-sensitive" | Labels are wrongly downgraded; plaintext appears where decrypted | Keep labels per content/purpose; inspect outputs |
| "Encrypting everything suffices; no need to reduce collection" | Increases data to protect and retention liability | Eliminate unneeded fields from design |
| Using one key for all tenants and data types | Key incidents spread widely; hard to run scoped deletion | Scope keys by domain/tenant/purpose based on risk |
| Putting decryption keys in repositories or logs | Code/log readers can decrypt data | Use KMS/HSM or proper secrets management; enforce permissions and audit |
| Implementing custom encryption schemes | Nonce, IV, padding, MAC, or format bugs leak data | Use vetted libraries and appropriate AEAD primitives |
| Deterministic encryption for easy search without review | Leaks equality/frequency and increases inference | Assess threat model; consider managed HMAC lookup tokens |
| Masking only in the browser | APIs and logs already hold plaintext | Trim fields and mask before leaving trust boundary |
| Encrypting only production | Backups, tests, and exports become leakage paths | Propagate labels and policies to all copies |
| Deleting a key and declaring "all data deleted" | Plaintext, backup keys, or copies remain elsewhere | Inventory all destinations, verify crypto-shredding and deletion workflows |
| Rotating KEK without evaluating exposed DEK | Ciphertext remains protected by old data key | Distinguish rewrap from reencrypt and scope incident response |
| Letting any service call decrypt because TLS exists | Abusing decryption rights through apps | Verify identity, task, tenant, purpose, rate limits, and audit |

## 11. Practice scenario: three parties needing different data

A sales platform has the following tables:

~~~text
customers(
  customer_id, full_name, email, phone,
  birth_date, marketing_consent
)

orders(
  order_id, customer_id, delivery_address,
  order_total, order_status, placed_at
)

payment_methods(
  customer_id, payment_token
)
~~~

Three parties need to use the data:

1. **Shipping service:** needs address and contact phone for in-transit orders.
2. **Analyst:** needs monthly, regional revenue.
3. **Support agent:** needs to view an order's status after verifying access rights.

### Tasks

- Specify proposed labels for each field group and explain why `customer_id` is not automatically anonymous data.
- Draw boundaries for where TLS, storage encryption, and potential field encryption apply.
- Specify which service may decrypt `delivery_address` and `phone`, and whether purpose, tenant, and order checks are required.
- Design outputs for the three parties with as little data as possible.
- Explain retention and deletion workflows upon order completion; note backups, logs, and partner data.
- State two limitations of the chosen encryption model and how to mitigate the risks.

### Solution hints

| Consumer | Minimal output | Controls |
|---|---|---|
| Shipping service | Order ID, delivery/contact details needed for active order | Permitted to decrypt fields for delivery purpose; time- and scope-limited; control partner sharing |
| Analyst | Month, appropriate region, order count, gross revenue | Aggregated data; check small groups and re-identification risk; no email, phone, or exact address needed |
| Support agent | Order ID, status, masked verification hint if needed | Query with proper per-order permission; never return payment tokens or full identifiers |

`email`, `phone`, and `delivery_address` typically require **Restricted**; `customer_id` is an indirect identifier capable of joining data; `order_total` and `placed_at` linked to individuals may be **Confidential** or higher depending on context; `payment_token` must be evaluated by usability/reversibility. If the system only needs to know whether a customer meets an age requirement, consider replacing `birth_date` with an age-verification confirmation result when verification methods and purpose allow.

One approach uses TLS on all sensitive flows, storage encryption for DB/copies, and field encryption for `delivery_address` and `phone` when isolation from DB permissions is needed. Only authorized task services decrypt. Explicitly list **which data need not be decrypted**: revenue reports, status dashboards, operational logs, and test datasets.

Further points to assess: key operational overhead, latency, and recovery; searchability of encrypted columns; decryption privilege limits; handling exported copies; and misuse risk by authorized actors. Determining retention periods must follow valid organizational policies rather than arbitrarily assigning a fixed day count.

## 12. Checklist when deploying policy

- [ ] Every sensitive dataset/column has a label, owner, purpose, and sharing destinations.
- [ ] Threat model explicitly states where data must be protected from reading (network, storage, DB, or application).
- [ ] Encryption decisions map from **label + context + threat**, with approved exceptions.
- [ ] Transport channels are protected at every hop, and TLS termination points are inspected.
- [ ] Storage encryption covers snapshots, backups, and exports per protection needs.
- [ ] Application-encrypted fields use vetted libraries with properly managed AEAD format, nonces, and AAD.
- [ ] KMS/HSM, key permissions, logging, recovery, and rotation are designed and tested.
- [ ] APIs verify task, tenant, record, and purpose permissions **before** decryption.
- [ ] Outputs are minimized; masking/aggregation apply before data leaves trust boundaries.
- [ ] Logs, traces, queues, caches, tests, and warehouses do not expose plaintext outside permitted scope.
- [ ] Retention and deletion follow purpose; crypto-shredding is used only when key and copy conditions are met.
- [ ] Changes to schema, recipients, use cases, or data sinks trigger re-evaluation of labels and encryption controls.

**Key takeaway:** Classification determines **which data to protect, against which risks, and under what circumstances**; encryption provides a verifiable protective mechanism. Design value comes from combining **classification, minimization, access control, encryption, key management, masking, and retention/deletion lifecycles** into a cohesive operational policy from source table to final copy.

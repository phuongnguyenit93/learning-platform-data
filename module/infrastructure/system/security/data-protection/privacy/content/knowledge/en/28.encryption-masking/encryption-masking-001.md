# Encryption as a Privacy Protection Measure

> **Chapter:** Encryption and Data Masking  
> **Scope:** Protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, and transparent notice to sharing, retention, data deletion, and privacy impact assessment.

## 1. Why Does Encryption Matter for Privacy?

When a system collects full names, addresses, phone numbers, transaction histories, or health information, the organization must restrict the ability of unauthorized parties to read that data. **Encryption** transforms readable data into an unintelligible form without the appropriate decryption key. It is a core technical measure to reduce the risk of data exposure when transmission channels are eavesdropped on, storage devices are lost, or backups are stolen.

However, **encryption does not automatically equate to complete privacy protection**. An application granted access to a key can still decrypt data and misuse it; an organization can still collect too much data, retain it for too long, or share it non-transparently even when the entire database is encrypted. Therefore, encryption must be placed within the **Privacy by Design** model: defining a legitimate processing purpose, minimizing data, limiting access permissions, controlling sharing, defining retention periods, and supporting data subject rights.

After this lesson, learners will be able to:

- Explain the mechanism of encryption and the privacy risks that encryption can mitigate.
- Distinguish between encryption in transit, encryption at rest, end-to-end encryption, and the limitations of encryption when data is in use.
- Distinguish encryption from hashing, masking, tokenization, and pseudonymization.
- Choose an appropriate encryption layer for personal data flows and plan key management.
- Assess residual risks and combine encryption with Privacy by Design measures.

## 2. How Does Encryption Work?

The basic components include:

| Component | Meaning in a personal data processing system |
| --- | --- |
| **Plaintext** | The original readable data, such as a shipping address. |
| **Encryption key** | The cryptographic key used in the encryption operation; must be managed independently from the data being protected. |
| **Ciphertext** | The data after encryption; unreadable through ordinary means without the key. |
| **Nonce/IV** | A value used alongside the key in many encryption mechanisms; must satisfy the algorithm's uniqueness or randomness requirements. |
| **Authentication tag** | A component that verifies integrity and authenticates the ciphertext in an authenticated encryption (AEAD) algorithm. |
| **Decryption** | The process of decrypting ciphertext back into plaintext when the processing party has the appropriate key and permissions. |

Illustrative example (not real ciphertext):

```text
Plaintext:           "12 Street A, District B"
Secret key:          [accessible only to authorized services]
Encryption + nonce:  ciphertext = [unreadable bytes]
Decrypt right key:   "12 Street A, District B"
Decrypt wrong key:   fails
```

Two common groups of mechanisms are:

- **Symmetric encryption:** The same secret key (or directly related keys) is used for both encryption and decryption. This is usually the choice for application data and stored data due to good performance. Common examples are **AES-GCM** or **ChaCha20-Poly1305**.
- **Public-key cryptography:** Uses a pair of public and private keys. Systems such as TLS typically use public-key cryptography to authenticate or establish a shared secret, and then use symmetric encryption for session data. One should not assume that all data transmitted over HTTPS is directly encrypted with the public key.

For personal data that requires both confidentiality and the ability to detect unauthorized modification, **authenticated encryption (AEAD)** should be used. For example, AES-GCM produces ciphertext and an authentication tag; if the ciphertext or associated authenticated data (AAD) is altered, the decryption step must fail. Encryption only hides content if an unauthenticated mode is used; it does not automatically guarantee integrity.

**Design note:** Do not roll your own cryptographic algorithms, do not use ECB for personal data, and do not reuse a nonce in violation of algorithm requirements (especially when using GCM). Use vetted cryptographic libraries and your platform's key management mechanisms.

## 3. At Which Stages Does Encryption Protect Data?

Personal data passes through multiple states. Each state has its own risks and protective measures.

| State | Typical solution | Risk mitigated | Limitations to remember |
| --- | --- | --- | --- |
| **Data in transit** | HTTPS/TLS for applications, APIs, and inter-service connections | Eavesdropping or tampering with network traffic | Data can be decrypted at endpoints or TLS termination points; TLS does not dictate what the recipient uses the data for. |
| **Data at rest** | Disk, database, object storage, and backup encryption | Reading data from stolen disks, snapshots, or backups | Authorized application or database accounts may still read plaintext. |
| **Application/field-level** | Encrypting addresses, ID numbers, or sensitive fields before writing to the database | Limits plaintext exposure via some direct database access paths | Services holding decryption permissions and log records can still expose data. |
| **End-to-end encryption (E2EE)** | Encrypted on the sending device, decrypted only by the intended receiving devices | Intermediary servers cannot read protected content when properly implemented | Key management, account recovery, endpoint devices, and metadata remain issues. |
| **Data in use** | Privilege restriction, process isolation; in some cases confidential computing | Reduces visibility of data during computation | Most conventional applications must decrypt into memory to process; encryption at rest/in transit does not protect plaintext in memory. |

### 3.1. Encryption in Transit: HTTPS/TLS

When users submit a registration form, the browser and server should communicate over HTTPS with securely configured TLS. This prevents others on the network from easily reading passwords, addresses, or exchanged content. Internal API calls, application-to-database connections, or connections to third-party services also need risk-appropriate protection; do not assume internal networks are trustworthy by default.

Items to verify include endpoint certificate validation, modern protocol and cipher suite configuration, handling HTTP-to-HTTPS redirects, and TLS termination points at proxies, gateways, or load balancers. **TLS may terminate at an intermediate point**: the subsequent segment of the data flow must be examined separately.

### 3.2. Encryption at Rest: Disks, Databases, and Individual Fields

**Disk encryption or Transparent Data Encryption (TDE) in databases** is useful when disks and storage files are removed from the system. However, if a valid database account executes a `SELECT address` query, the result may still be plaintext. In a threat model where someone has database access but must not view the contents of certain fields, **application-layer encryption** with keys stored outside the database may be necessary.

Field-level encryption requires considering search and analytics functionality. For example, if email addresses are properly randomized during encryption, two ciphertexts of the same email will typically differ, making direct ciphertext comparison search impossible. A **blind index** can be designed using HMAC with a separate secret key for exact-match lookups, though this index can still reveal equality/duplicates and requires strict access controls and inference risk assessment. Avoid arbitrarily trading off for deterministic encryption without analyzing data pattern leakage.

### 3.3. End-to-End Encryption: Who Actually Holds the Keys?

With true E2EE, content is encrypted before leaving the sending device and only designated endpoints retain the ability to decrypt it. Relay servers typically see only ciphertext and some metadata. If the server still holds a key to read user content, that mechanism cannot legitimately be marketed as E2EE in the standard sense.

E2EE can be suitable for private messaging, but requires careful design for device verification, adding participants, changing devices, and key recovery. E2EE also does not inherently hide the sender, recipient, communication timestamps, or data exposed from an unlocked device.

## 4. How Does Encryption Differ from Hashing, Masking, Tokenization, and Pseudonymization?

These are tools serving different purposes; choosing the wrong tool can create a false sense of security.

| Technique | Key characteristic | Suitable example | Privacy limitation |
| --- | --- | --- | --- |
| **Encryption** | Plaintext can be recovered if the decryption key is available | Storing shipping addresses that need to be reused | If the key or an authorized account is compromised, the content can be read. |
| **Hashing** | One-way function, not designed for decryption | Storing passwords using a password hashing algorithm with salt and appropriate computational cost | Hashes of emails or phone numbers with predictable value domains can be brute-forced/probed; hashing alone does not make data anonymous. |
| **Masking** | Displays only part of or replaces data upon presentation | Displaying `***-***-1234` to support staff | The original value may still exist in the database and logs. |
| **Tokenization** | Replaces real data with a token, using a separate system or mapping vault for retrieval | Passing a token into the payment workflow instead of the raw card number | The mapping vault or detokenization service must still be protected. |
| **Pseudonymization** | Replaces direct identifiers with a code or other value while retaining the ability to re-link | Using participant codes in an analytics dataset | Still potentially personal data if it remains linkable to a real person. |
| **Anonymization** | Removes identifiability based on a context-appropriate re-identification risk assessment | Publishing aggregated statistics that meet safety thresholds | You cannot simply rename columns, hash IDs, or encrypt IDs and call it anonymous by default. |

**Base64, URL encoding, and data compression are not security encryption.** They change how data is represented and do not rely on a secret key to prevent others from reading it.

In principle, **encrypted personal data remains personal data** if the organization or relevant parties still retain the ability to decrypt it or identify individuals through the data and auxiliary information. Obligations regarding purpose management, retention periods, sharing, and data subject rights must still be fulfilled under applicable regulations.

## 5. Example: Protecting Shipping Addresses in an E-Commerce System

Suppose a platform only needs the recipient's name, phone number, and address to deliver an order. The platform does not need to collect date of birth just to fulfill a delivery order. This is the **data collection minimization** step before even thinking about encryption.

A design could follow this flow:

```mermaid
flowchart LR
    A[Customer] -->|HTTPS/TLS| B[Order Intake API]
    B --> C[Purpose and processing permission check]
    C --> D[Encrypt sensitive fields with data key]
    K[KMS/HSM: key management] <--> D
    D --> E[(Database: ciphertext + metadata)]
    E --> F[Read back on valid request]
    K <--> F
    F --> G[Permission check and decrypt only required fields]
    G --> H[Authorized delivery carrier receives necessary data]
```

1. **Purpose-bound collection:** The form requests only information needed for delivery; the privacy notice explains the purpose, recipients, and how to exercise related rights.
2. **Secure transmission:** The browser submits data over HTTPS; connections from the API to internal services, storage, or delivery partners are appropriately protected.
3. **Encryption at rest:** The application uses authenticated encryption to protect address and phone number fields; the database stores ciphertext, nonce, key version info, and values needed for decryption.
4. **Decryption control:** Only services and roles with a business need are permitted to perform decryption. Analysts can view order numbers and shipping status without needing to see full addresses.
5. **Minimal sharing:** Delivery partners receive only the fields genuinely needed to carry out delivery, over a secure channel and under corresponding data processing agreements. Data being encrypted in transit does not control how the partner uses it after receipt.
6. **End of lifecycle:** When the appropriate retention period expires, the system deletes or anonymizes data according to established procedures; backups, exported data, caches, and logs must also be included in the handling plan.

### 5.1. Pseudocode Example: Field Encryption Using Envelope Encryption

**Envelope encryption** is a technique that encrypts data with a **data encryption key (DEK)** and then protects the DEK with a **key encryption key (KEK)** managed by a key management system (KMS/HSM). This separates ciphertext from key access permissions and enables more flexible key version management.

```text
function saveAddress(tenantId, userId, address):
    requirePurpose("delivery")
    requirePermission("order.address.write")

    # KMS generates a new DEK and returns both the transient plaintext DEK and wrapped DEK.
    dek, wrappedDek, keyVersion = KMS.generateDataKey("pii-address")
    nonce = CSPRNG.generateNonceFor(AES_GCM)  # meets uniqueness requirement for DEK
    aad = encode(tenantId, userId, "shipping_address", schemaVersion=1)

    ciphertext, tag = AES_GCM.encrypt(dek, nonce, utf8(address), aad)
    database.save(tenantId, userId, ciphertext, tag, nonce,
                  wrappedDek, keyVersion, schemaVersion=1)
    disposeSensitiveMaterial(dek)

function loadAddress(tenantId, userId, currentActor):
    requirePurpose("delivery")
    requirePermission(currentActor, "order.address.read", tenantId, userId)

    record = database.find(tenantId, userId)
    aad = encode(tenantId, userId, "shipping_address", record.schemaVersion)
    dek = KMS.unwrap(record.wrappedDek, record.keyVersion)
    address = AES_GCM.decryptAndVerify(dek, record.nonce,
                                      record.ciphertext, record.tag, aad)
    disposeSensitiveMaterial(dek)
    auditAccess(currentActor, "shipping_address", userId)  # do not log address
    return address
```

This is **pseudocode to illustrate the architecture**, not complete production code. When building for real, use vetted SDKs and libraries, service identity mechanisms, error limits, authorization, and the platform's in-memory data protection mechanisms. Generating a new DEK per record as in the example helps avoid key-nonce pair reuse and supports record isolation, but increases metadata management needs and KMS interaction frequency. AAD binds the ciphertext to its context to detect record swapping across tenants or data fields; AAD is **not encrypted** and should not contain secrets.

### 5.2. Where Data Can Still Be Exposed

Addresses can still appear in request logs, traces, error messages, processing queues, caches, CSV exports, confirmation emails, or employee screens. A compromised service can abuse decryption permissions if KMS permissions are overly broad. Therefore, risk checks must follow the **actual data flow**, not stop at the encrypted column in the database.

## 6. Key Management: Where Protection Effectiveness Is Decided

Strong encryption means little if keys are stored right next to the data, committed in source code, or readable by every account. The key management process must cover the entire lifecycle:

| Phase | Good practice | Common mistake |
| --- | --- | --- |
| **Key generation** | Use a cryptographically secure random number generator; choose algorithms and key lengths per current standards | Self-chosen keys, using short passwords directly as keys. |
| **Key storage & protection** | Use an appropriate KMS/HSM or secret-management tool; separate permissions on keys from permissions on data | Placing keys in repositories, public config variables, images, or logs. |
| **Usage authorization** | Tie permissions to service identity, role, purpose, and environment; apply least privilege | All applications and staff sharing a single full-access key. |
| **Usage** | Use vetted cryptographic APIs; avoid outputting plaintext/keys to logs; limit lifetime in memory | Bulk decryption just to display a few fields. |
| **Key rotation** | Maintain versions, plan re-encryption or re-wrapping of data keys; ensure old records remain readable during transition | Changing keys and losing the ability to decrypt data that still needs to be retained. |
| **Revocation & response** | Compromised keys must be isolated, replaced, and at-risk data assessed; review granted permissions | Assuming rotating the key today automatically protects all previously exposed ciphertext. |
| **Key destruction** | Controlled destruction when data is no longer needed and no retention obligation applies; check copies and shared-key relationships | Deleting a shared key, rendering many users' valid data unrecoverable. |

In particular, **rotation is not deletion**: the new key protects new operations, but old ciphertexts still require the old key until they are re-encrypted or resolved per the retention lifecycle. Rotating keys also does not revoke plaintext that an attacker previously obtained.

The **crypto-shredding** technique (destroying keys to render ciphertext practically undecryptable) can be useful in data deletion designs. However, its effectiveness depends on whether the key is truly independent for the scope to be deleted, whether copies of the key or plaintext exist elsewhere, and applicable retention requirements. Do not treat deleting a shared key as a way to delete an individual user.

## 7. Combining Encryption with Privacy by Design Across the Lifecycle

Encryption is one layer of protection. Each processing stage requires additional privacy decisions:

| Stage | Privacy decision | Role of encryption |
| --- | --- | --- |
| **Purpose specification** | Clearly state why data is needed, the applicable processing basis, and permitted purposes | Does not legitimize an inappropriate collection purpose. |
| **Collection & notice** | Collect only necessary fields; provide transparent notice of processing and recipients | TLS protects data in transit entering the system. |
| **Use & access** | Verify identity, authorize by role/context, monitor access | Field encryption restricts certain data read paths; decryption occurs only after permission checks. |
| **Sharing** | Identify exact recipients, purposes, data fields, responsibilities, and usage limits | Channel or content encryption reduces risk during transfer, but recipients still require governance. |
| **Retention** | Define periods by purpose and obligation; inventory all copies | Encrypt databases, files, snapshots, and backups; manage keys and permissions separately. |
| **Data subject rights** | Ability to locate, retrieve, rectify, restrict, or delete data per applicable rights and conditions | Design indexes, keys, and decryption flows to fulfill valid requests; encryption is not an excuse to deny rights. |
| **End of processing** | Delete or anonymize per procedure, handling copies and recipients where applicable | Key destruction can serve as a supplementary measure once conditions are carefully assessed. |

A system can have strong encryption yet violate the data minimization principle if it retains users' entire location history indefinitely. Conversely, a system collecting minimal data is still at risk of exposure if transmitted over HTTP or stored in unprotected backups. **Privacy by Design requires both data processing design and technical security controls.**

### 7.1. Data Subjects Must Still Be Supported in Exercising Rights

Suppose someone requests to view or correct their address. The system must authenticate the request, locate the exact record, decrypt within the necessary scope, perform the modification, and log the action without leaking additional plaintext. If that person requests deletion of data eligible for deletion, caches, backups, analytics systems, and recipients must also be checked; backup deletion schedules may differ from live data and must be managed and explained appropriately.

If data is E2EE encrypted and only the user holds the key, the system must clearly state technical limitations regarding recovery or content retrieval features. This must be considered from the experience design and transparent notice stages.

### 7.2. Privacy Impact Assessment

An impact assessment or similar risk analysis activity should answer the following questions:

1. What data, belonging to whom, is processed for what purpose? Are there any types that do not need to be collected?
2. Which systems, vendors, storage regions, and copies does the data pass through?
3. Who can access ciphertext, who can request decryption, and who administers keys?
4. What threats must be defended against: disk loss, backup exposure, eavesdropping, insider abuse, compromised application accounts, or log leakage?
5. If data or keys are compromised, what is the impact on affected individuals and what is the response plan?
6. Have decryption mechanisms, retention periods, data deletion, and support for data subject rights been verified?

Technical decisions should be documented alongside **residual risks**. For example, disk encryption reduces the impact of lost storage media, but may offer little help when an attacker compromises an application account capable of bulk decryption.

## 8. Choosing Encryption Measures by Scenario

| Scenario | Typically suitable choice | Necessary additional controls |
| --- | --- | --- |
| Customer submits a form containing personal info | HTTPS/TLS across all relevant hops | Minimize collected fields, server authentication, limit data logged. |
| Attacker steals disks or snapshot files | Disk/database and backup encryption | Independent key management, backup repository access permissions, restore testing. |
| Users with DB read permissions must not view addresses | Application-layer address encryption | Separate key-holding service, decryption API controls, audit logs. |
| Analytics service only needs buyer counts by region | Minimization, aggregation, or appropriately transformed data | Avoid sending detailed addresses and relying solely on encryption to restrict usage. |
| Sharing private content through an intermediary server | E2EE if requirements and functionality allow | Endpoint protection, key management and recovery design, metadata handling. |
| Support staff only need the last four digits of a phone number | UI masking combined with access controls | Restrict APIs returning full data and monitor access. |
| Deleting a record whose retention period has expired | Controlled deletion; can combine with crypto-shredding when architecture permits | Handle copies, shared keys, backups, logs, and retention obligations. |

## 9. Common Mistakes and How to Avoid Them

**"The database has encryption at rest enabled, so PII cannot be leaked."** This feature primarily reduces risk from unauthorized access to storage media. Queries using valid accounts, in-memory data, logs, and exports may still be in plaintext. Access controls, auditing, and potentially application-layer encryption are needed.

**"Using HTTPS means we already have E2EE."** HTTPS/TLS typically protects the connection between two ends of each transmission hop; the server or proxy where TLS terminates can view the content. E2EE has a different key-holding model and must be substantiated by system design.

**"Hashing emails or encrypting IDs means the data is anonymous."** These values can be re-linked, guessed, or combined with other data to identify individuals. Re-identification risk must be assessed before claiming anonymity.

**"Storing encryption keys in the same repository as the application is secure enough."** When source code, images, or configurations are exposed, keys can be exposed along with them. Keys must be managed and provisioned via dedicated mechanisms; production environments should not share keys with test environments.

**"Encryption always prevents insiders from misusing data."** Authorized people or services capable of decrypting can still abuse their permissions. Purpose-based authorization, query limits, anomaly monitoring, approval workflows for sensitive operations, and operational accountability are needed.

**"Deleting the key guarantees all user information is deleted."** This only holds under specific conditions regarding key scope, data copies, plaintext, backups, and recoverability. Deletion processes must be designed, executed, and verified across the entire data lifecycle.

## 10. Implementation and Verification Checklist

Before putting a personal data processing feature into production, product, engineering, and privacy teams can jointly review:

- [ ] Processing purposes, genuinely needed data types, retention periods, and recipients have been defined.
- [ ] Data flows have been mapped, including logs, caches, queues, backups, export files, and third-party services.
- [ ] HTTPS/TLS and appropriate endpoint authentication have been applied to connections carrying personal data.
- [ ] At-rest encryption layers have been selected corresponding to the threat actor to defend against; not relying merely on an "encrypted" label.
- [ ] Trusted algorithms and libraries are used, with data authentication where appropriate; nonces/IVs are managed per requirements.
- [ ] Keys are managed by KMS/HSM or an equivalent mechanism with least privilege, never placed in source code or logs.
- [ ] Key versioning, rotation, revocation, backup/restore, and key-compromise response are designed.
- [ ] Only authorized services can decrypt; each sensitive access can be audited without logging plaintext.
- [ ] Users receive transparent notice, processes exist for handling applicable rights; data is deleted when no longer needed or no retention basis remains.
- [ ] Unauthorized access scenarios have been tested, logs and exports inspected, backup restoration tested, and residual risks reviewed in the impact assessment.

### Short Applied Exercise

An application stores customer emails, purchase histories, and addresses; the entire database has disk encryption enabled. The analytics team is granted database query access to build sales reports, while the shipping partner receives a list of addresses as a CSV via a shared link.

Answer three questions for yourself: (1) Which types of risk does disk encryption reduce, and which does it not? (2) How can sales reports be generated without the analytics team needing to see addresses? (3) How should CSV export and sharing be adjusted to reduce privacy risks?

**Reference solution:** Disk encryption reduces the risk of direct reading from stolen storage media or backups, but does not stop authorized accounts from reading data. Analytics should be given aggregated datasets or only necessary fields, combined with access controls and risk-appropriate masking/pseudonymization. For shipping, limit exports to orders requiring delivery, grant access only to the exact partner, transmit over a secure channel, set access and deletion expiration times, restrict re-downloads, and audit sharing. If file encryption is required, the decryption key must be exchanged over an independently managed channel, not sent alongside the file.

## 11. Takeaways

**Encryption protects data confidentiality by controlling who can turn ciphertext back into plaintext.** Actual effectiveness depends on where the encryption layer is placed, algorithm quality, key management, decryption authorization, and where data exists outside the database. For privacy, a good solution must simultaneously reduce unnecessary collection, prevent out-of-purpose use and sharing, limit retention, support data subject rights, and assess residual risks. Encryption is an essential part of Privacy by Design, but reaches full effectiveness only when paired with personal data lifecycle governance.

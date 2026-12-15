# Encryption in Transit and at Rest

> **Chapter:** Encryption and Data Masking  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and exercising data subject rights to Privacy by Design, sharing management, retention, data deletion, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between **encryption in transit**, **encryption at rest**, and the **data in use** stage.
2. Select appropriate protection layers for APIs, internal communications, databases, files, backups, and external data exports.
3. Explain the roles of TLS, authenticated encryption (AEAD), KMS/HSM, and the envelope encryption model.
4. Identify vulnerabilities that still exist even when the system has encryption enabled.
5. Tie encryption controls to Privacy by Design, purpose limitation, data minimization, authorization, retention periods, and the right to erasure.

## 1. Why Must Data Be Protected in Both States?

Personal data may travel through browsers or mobile apps, load balancers, services, queues, databases, file stores, and backup systems. Along that journey, the same record exists in multiple states and multiple parties have opportunities to access it.

| State | Example | Typical threat | Primary protection |
| --- | --- | --- | --- |
| **In transit** | Device sends registration info to API; app queries database | Eavesdropping, tampering in transit, endpoint spoofing | TLS channel with appropriate identity verification; mTLS can be used between services |
| **At rest** | Database records; ID document photos in object storage; snapshots and backups | Storage device theft, exposed backup files, direct access to data stores | Disk encryption, database-layer encryption, field encryption, backup encryption, and key management |
| **In use** | Service decrypts address for delivery; support agent views authorized info | Compromised app account, data exposure via memory, logs, screens, or legitimate APIs | Authorization, authentication, reducing processed data, restricting display, auditing; encryption in transit/at rest does not solve this stage on its own |

A common data flow model:

~~~mermaid
flowchart LR
    U["User"] -->|"HTTPS / TLS"| G["API Gateway"]
    G -->|"TLS or mTLS"| A["Application Service"]
    A -->|"TLS + server verification"| D[("Database")]
    A -->|"TLS"| O[("File / Object Store")]
    D -->|"Encrypted snapshot / backup"| B[("Backups")]
    K["KMS / HSM"] -.->|"Key management and usage authorization"| A
    K -.->|"Protects storage keys"| D
    K -.->|"Protects storage keys"| O
~~~

**Each trust boundary must be identified.** If TLS terminates at the gateway but the gateway sends plaintext over an unprotected internal network, the path behind the gateway remains a weak point. If the database is encrypted but the application writes full personal information into logs, data can still be exposed.

Encryption focuses on protecting **confidentiality** and, when using an appropriate mechanism, **integrity**. It does not itself prove that data was lawfully collected, used for the intended purpose, or deleted on time. Therefore, encryption is one control within a privacy protection program, not a replacement for data governance.

## 2. Encryption in Transit: Protecting Connections

### 2.1. What Does TLS Solve?

**Transport Layer Security (TLS)** establishes an encrypted channel and protects integrity between two connection endpoints. With HTTPS, the browser or application must also **verify the certificate and hostname** to know it is connecting to the right service. If certificate verification is skipped, an attacker can spoof the endpoint even when traffic appears encrypted.

For new systems, prefer **TLS 1.3**; support **TLS 1.2** only when compatibility requires it and with secure cryptographic configuration. Reject legacy SSL, TLS 1.0/1.1, and weak cipher suites. Certificates must be valid, match the domain name, have an appropriate trust chain, and be renewed before expiration.

On websites, redirecting HTTP to HTTPS and configuring **HSTS** helps browsers use HTTPS for subsequent visits; enable long-term HSTS policies only when the domain and related services are fully ready to operate over HTTPS. For session cookies, the **Secure** attribute prevents sending cookies over HTTP; **HttpOnly** and **SameSite** add further layers of protection.

**mTLS (mutual TLS)** requires both sides to authenticate using certificates. It is useful for service-to-service communication or connections between systems across different administrative domains. mTLS does not replace access control checks at the user, API method, and record levels.

### 2.2. Hops Commonly Overlooked

| Data hop | Control to review | Note |
| --- | --- | --- |
| Browser/mobile → API | HTTPS; verify certificate, hostname, proper HTTP redirect | Do not disable certificate verification in production releases |
| Gateway/load balancer → backend | TLS or mTLS on the hop behind the gateway | External TLS certificates do not inherently protect internal hops |
| Service → database | Enable TLS **and verify server identity** | Simply enabling an "encryption enabled" flag does not ensure the client verifies the right server |
| Service → message broker/cache | TLS connections; separate authentication and authorization per client | Avoid plaintext internal connections on the assumption that private networks are always safe |
| System → partner/vendor | HTTPS/TLS; partner authentication; API secret management | Also control data copies after the partner receives them |
| Backup/replication across regions | TLS channel in transit; encrypt copies at destination | Transferring data over TLS does not make the destination file encrypted |

Example PostgreSQL connection configuration from a libpq-supporting client:

~~~text
host=db.privacy.internal
port=5432
dbname=privacy
sslmode=verify-full
sslrootcert=/path/to/trusted-ca.pem
~~~

In this example, **verify-full** requires TLS and checks the server certificate against the hostname. The CA path and hostname must be configured appropriately for the real environment. Avoid downgrading to verification-skipping modes when encountering certificate errors; fix the root cause in the certificate, CA, or hostname instead.

A preliminary check of an HTTPS endpoint can be performed with the following command (replace the illustrative domain with your system's test domain):

~~~bash
openssl s_client -connect api.example.test:443 -servername api.example.test -verify_hostname api.example.test -verify_return_error
~~~

TLS test results should accompany end-to-end testing: verify every hop, including internal traffic, file uploads, webhooks, background jobs, and fallback paths. Never include private keys, access tokens, or real personal data in example commands or test logs.

### 2.3. How Far Does TLS Protect?

TLS protects data **over the established connection hop**. Once an endpoint decrypts it, the data can be accessed by authorized applications, personnel, or processes. TLS also does not prevent authorization flaws, token leaks, endpoint attacks, sensitive data logged in URLs, or partners misusing data.

If the problem requires that only the sender and final recipient can read the content, **end-to-end encryption (E2EE)** should be evaluated additionally. That mechanism carries its own trade-offs: difficulty searching, analyzing, supporting customers, and recovering data when keys are lost.

## 3. Encryption at Rest: Protecting Stored Data

There is no single encryption flag that protects every copy. It is necessary to map where data is stored: disks, databases, object storage, persistent caches, temporary files, exported reports, logs, snapshots, analytics environments, and backups.

### 3.1. Encryption Layers and Limitations

| Layer | How it works | Primary effect | Limitations to understand |
| --- | --- | --- | --- |
| **Full-disk / volume encryption** | Data is encrypted at the device or volume layer | Reduces risk from lost/stolen drives or raw device backups | Users with access to the running system can still read data through applications or the filesystem |
| **Provider-managed storage encryption / TDE** | Database service encrypts data, files, and potentially logs at the storage layer | Protects data files or media copied out-of-band | Legitimate queries by authorized accounts usually return decrypted data |
| **Application / field-level encryption** | Application encrypts sensitive fields before sending to the store | Increases isolation if DB files, copies, or certain store admin roles are exposed | Applications permitted to decrypt remain a concentration of risk; searching and indexing are harder |
| **Object, snapshot, and backup encryption** | Each copy/file is encrypted with appropriate policies and keys | Protects data copied, exported, or restored elsewhere | Must verify actual copies, access permissions, key lifecycles, and recovery environments |
| **Client-side / end-to-end encryption** | Data is encrypted before reaching the server | Restricts the storage provider's ability to read content | Complexities around key recovery, sharing, and handling business requests |

Example: enabling volume encryption for a server holding customer data is necessary, but if a service account can read the entire customer table, an attacker who compromises that account can still obtain plaintext. For particularly sensitive fields, application-level encryption can be added and decryption permissions restricted by function.

### 3.2. Algorithms and Data Accompanying Ciphertext

For application data, use vetted cryptographic libraries and **authenticated encryption (AEAD)** mechanisms, such as **AES-GCM** or **ChaCha20-Poly1305**, according to standards approved by the organization. AEAD protects both confidentiality and integrity: unauthorized modifications to data will fail authentication checks.

An encrypted record typically needs these components:

- **Ciphertext**: the encrypted content; depending on the library, the authentication tag is appended or stored separately.
- **Nonce/IV**: a value used for each encryption operation; with AES-GCM, a nonce must never be reused under the same key.
- **Key ID, format version, and algorithm**: helps the service know how to decrypt, rotate keys, and migrate data.
- **AAD (additional authenticated data)** where appropriate: can bind the ciphertext to a tenant, data type, or record ID to prevent context swapping. **AAD is authenticated but not encrypted**, so do not put secrets in it.

Do not design your own cryptographic algorithms, do not use ECB, do not use fixed keys/nonces, do not reuse nonces with AES-GCM, and do not store keys in the same place with the same access permissions as all the ciphertexts they protect. **Login passwords** are a different problem: they should be stored as one-way derivations using dedicated mechanisms like **Argon2id** with salt and appropriate parameters, rather than symmetric encryption that allows decryption.

## 4. Key Management: The Condition for Encryption to Be Meaningful

If an attacker obtains both the ciphertext and the decryption key, the benefit of encryption drops sharply. Therefore, key protection must be designed as part of the system.

A **KMS (Key Management Service)** or **HSM (Hardware Security Module)** helps centralize key generation, management, usage, and auditing according to policy. Keys can be separated into:

- **DEK (Data Encryption Key):** the key used directly to encrypt records/files.
- **KEK (Key Encryption Key):** the key that protects or wraps the DEK; usage permissions are typically controlled by the KMS/HSM.

The **envelope encryption** model illustrates the workflow conceptually:

~~~text
WHEN WRITING DATA
1. The application receives a new DEK and a version of the DEK wrapped by the KEK from KMS.
2. The application uses the plaintext DEK in memory to encrypt data with AEAD,
   using a unique nonce and AAD bound to the record context.
3. Store ciphertext, nonce, tag, key ID, encrypted DEK, and format version.
4. Limit the lifetime of the plaintext DEK in memory.

WHEN READING DATA
1. Authenticate the user and check record access permissions.
2. Only authorized service identities may request KMS to unwrap the DEK.
3. Decrypt with AEAD; reject the result if ciphertext/AAD authentication fails.
4. Return only the fields permitted by the usage purpose and permissions.
~~~

This is a conceptual diagram, not directly runnable API or source code. How DEKs are stored, DEK generation frequency, key usage scope, and clearing keys from memory must comply with the KMS SDK and the actual system's security policy.

Key management principles to apply:

1. **Least privilege:** deployment accounts, storage administrators, operational applications, and support personnel should not inherently share the same key usage permissions; separate key administration permissions from decryption permissions when feasible.
2. **Do not store keys in source code, images, logs, or repositories:** retrieve secrets/keys through secret management mechanisms and workload identities; restrict access, copying, and caching.
3. **Separate environments and risk scopes:** avoid sharing keys between development and production; consider dedicated keys per data type, tenant, or purpose when the threat model demands it.
4. **Rotation and incident response:** define procedures for key compromise, key replacement, permission revocation, auditing decryption operations, and handling previously encrypted data. **Rewrapping a DEK with a new KEK** differs from **re-encrypting data with a new DEK**; choose the approach matching the rotation objective.
5. **Recovery and availability:** test restoring data along with necessary keys from backups; avoid situations where key deletion/locking accidentally causes loss of data under retention obligations.

**Deletion by key destruction (crypto-erasure)** is only reliable when no usable key copies remain, the key has an isolated scope corresponding to the data to be deleted, and no plaintext or data copies exist under another key. If a single DEK is shared across millions of records, destroying it to delete one user will destroy everyone else's data; in that case, appropriate record-level deletion and copy management mechanisms must be in place.

## 5. Placing Encryption in the Personal Data Lifecycle

Under the **Privacy by Design** approach, encryption decisions must stem from genuinely needed data, defined purposes, and risks at each stage:

| Stage | Privacy question | Protection practice |
| --- | --- | --- |
| **Purpose specification and collection** | Is this information truly needed? Has the user been transparently notified? | Collect only necessary data; use HTTPS right from the input point; do not treat encryption as a reason to collect more |
| **Processing and access** | Who can view plaintext, which fields, and for what task? | Authorize by role/purpose, enforce permissions at every API, decrypt minimally, mask information when displayed |
| **Retention** | How many stores/copies hold the data, and for how long? | Encrypt stores, keys, and snapshots; inventory backups, exports, and logs; set retention limits and review periodically |
| **Sharing** | Which fields can partners receive, and are there legal/purpose bases and usage limits? | Share only needed fields over authenticated channels; govern recipient storage, keys, and retention via organizational/technical measures |
| **Exercising data subject rights** | Can copies be located when access, rectification, portability, or deletion is needed? | Design controlled indexes and retrieval workflows; decrypt per permissions; update/delete eligible copies |
| **Deletion or expiration** | Has data been deleted from primary systems, exports, caches, and backups per policy? | Delete records, apply backup and key lifecycles; prevent deleted data from reappearing after restoration |
| **Privacy impact assessment** | What residual risks could affect data subjects? | Document trust boundaries, keys, recipients, retention periods, data-in-use risks, and compensating controls |

**Encrypted data can still be personal data** if the organization has the means to link, decrypt, or identify individuals. Encryption does not eliminate requirements for notice, purpose limitation, authorization, retention, deletion, or impact assessment.

### How Do Encryption, Masking, Hashing, and Tokenization Differ?

| Measure | Characteristic | Proper use example |
| --- | --- | --- |
| **Encryption** | Plaintext can be recovered with the appropriate key | Encrypting contact addresses or backup files |
| **Masking** | Reduces the portion of information shown in a UI or dataset | Displaying phone number as `09******21` to support staff |
| **Password hashing** | One-way derivation with a dedicated mechanism, not intended for decryption | Storing Argon2id verifiers instead of passwords |
| **Tokenization** | Replaces sensitive values with tokens, with mapping info in a controlled system | Business systems using tokens instead of original payment identifiers |

Screen masking does not guarantee the underlying data is encrypted in the database. Standard hashing is unsuitable for protecting low-entropy values like emails/phone numbers against dictionary attacks. Each measure addresses a different threat and often needs to be combined.

## 6. End-to-End Example: Shipping Address and Contact Information

Suppose a platform needs an email, phone number, and address to process an order. Users must know what purposes the data is used for; the system should collect only the fields genuinely required for that process.

**Recommended design:**

1. **At the entry point:** the application submits forms over HTTPS/TLS. Do not place addresses, phone numbers, or sensitive tokens in URL parameters that could be written to logs, access histories, and monitoring systems.
2. **On internal paths:** the gateway forwards data over TLS/mTLS channels; database connections require server verification. Every service receiving plaintext must have a business reason and specific permissions.
3. **In storage:** enable volume/database encryption; consider encrypting address and phone fields at the application layer depending on risk level. Exports and backups have their own encryption, access permissions, and lifecycles.
4. **In customer support:** the UI masks most of the phone number; only eligible roles and sessions see full information. Log access events without writing plaintext content to audit logs.
5. **When exchanging with shipping carriers:** send only the exact fields needed for delivery over an authenticated channel; restrict the recipient's usage, access, and retention per agreement/procedure.
6. **After expiration:** execute deletion/anonymization policies aligned with retention obligations, handling copies, logs, and backup mechanisms; verify that deleted data is not unintentionally resurrected during restore.

If the business needs exact-match email searches across ciphertexts, do not solve it by storing an extra plaintext email column. A **keyed search index** (e.g., HMAC with an independent key) can be evaluated alongside its risks of revealing duplicates, authorization requirements, and operations. Fuzzy search, sorting, and statistics on encrypted fields may require different designs or reduced functionality.

### A Scenario Requiring a Decision

The engineering team says: "The database already has encryption at rest enabled, so we just need to grant admin permissions to the whole support team for fast lookups." This approach **fails privacy objectives**: legitimate read permissions can still return plaintext. The right solution is to keep storage encryption while enforcing role-based access control, restricting displayed fields, using masking, auditing access, and using special authorization workflows when needed.

## 7. Testing, Operations, and Common Pitfalls

Turning on encryption in an admin console is only one configuration step. Testing evidence is needed across transmission hops, backups, and decryption operations.

### Acceptance Checklist

- [ ] A data flow diagram and inventory exist showing where personal data is stored/transmitted, including background jobs, message brokers, persistent caches, logs, reports, and backups.
- [ ] External connections use secure TLS; clients verify certificates, hostnames, and trust chains; no verification-bypass exceptions exist in production.
- [ ] All post-gateway hops, database connections, and partner sharing channels are protected according to the threat model.
- [ ] Primary stores, snapshots, object storage, exports, and backups have verified encryption policies; restoration has been tested.
- [ ] Keys are controlled by KMS/HSM or an approved management mechanism; decryption and key admin permissions are restricted and auditable.
- [ ] Encryption algorithms/SDKs are vetted; nonces are never reused; modifying ciphertext or AAD causes decryption to fail.
- [ ] APIs, UIs, logs, and monitoring systems do not expose plaintext outside permitted purposes.
- [ ] Key rotation, handling suspected key compromise, and key management during backup/restore are in place.
- [ ] Retention limits, copy deletion, and post-restore data handling exist; data subject requests are executed per procedure.
- [ ] Residual risks have been documented during design and privacy impact assessment.

### Signs of Misconfiguration

| Misconception or error | Why it is dangerous | Remediation |
| --- | --- | --- |
| "HTTPS at the gateway is enough" | Gateway → service or service → database hops may transmit plaintext | Inspect and protect every hop |
| "TLS is enabled so certificate verification can be skipped" | Could accept a spoofed server | Verify CA and hostname; fix the actual certificate issue |
| "Database encryption protects against any compromised account" | Accounts with read access still obtain plaintext | Reduce privileges, enforce application access controls, and use field encryption where appropriate |
| "Backups are inside a private network so they don't need encryption" | Copies can be moved, replicated, or mispermissioned | Encrypt backups, control keys, and test restores |
| "Data is masked on the UI so it is safe" | APIs, DBs, or logs may still contain full data | Pair masking with access controls, encryption, and log restrictions |
| "Rotating the KEK means data is using a new DEK" | Rewrapping may only change how the DEK is protected | Define rotation goals; re-encrypt data when a new DEK is needed |
| "Deleting a shared key is enough to delete one person" | Could inadvertently wipe other data while plaintext/copies still remain | Design key scope and per-record/copy deletion workflows |

In operations, monitor TLS coverage, expiring certificates, percentage of encrypted stores/backups, anomalous KMS access, AEAD authentication failures, authorization exceptions, and restore test results. These signals help detect configuration drift or data leaks before they turn into major incidents.

## 8. Takeaways and Application

**Encryption in transit** protects each connection hop via TLS and endpoint verification; **encryption at rest** protects stored data copies via storage-layer encryption, field encryption, and tightly managed keys. Both are necessary, yet insufficient once data is decrypted for use.

When reviewing a personal data flow, ask sequentially: **Why is it collected? Where does it travel? Where does it reside and for how long? Who can decrypt it? Which parties receive it? How is it deleted, including after restoration?** The answers determine the appropriate encryption scope and level while ensuring technical measures directly serve privacy protection goals.

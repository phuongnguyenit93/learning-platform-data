# Differences Between Secrets and Keys

In a system, database passwords, API tokens, encryption keys, and signing keys all require protection. Because they are often collectively referred to as "confidential information", development teams sometimes store all of them in the same place and apply the same management process. This approach easily creates vulnerabilities: user passwords need to be hashed for verification, API tokens need to be revoked when exposed, and encryption keys must be managed according to a cryptographic lifecycle so that encrypted data can still be decrypted when needed.

**Secret** and **key** are related but not synonymous. Secret describes the property of a value that must be kept confidential. Key describes the role of cryptographic material in an algorithm or protocol. A key can be a secret, but not every secret is a key, and not every key needs to be kept secret.

## 1. Secrets and Keys Answer Two Different Questions

### What Is a Secret?

A secret is information that a system must restrict from unauthorized people or components, because its disclosure could enable an attacker to impersonate an entity, bypass access control, access data, or perform unauthorized actions.

A secret is typically used to prove identity or access rights. For example:

- User passwords.
- API tokens or bearer tokens.
- Service account passwords.
- Database connection strings containing authentication credentials.
- Client secrets used in an authentication flow.
- Private keys used for signing or decryption.
- Symmetric keys used for encrypting data.

A secret is defined primarily by its sensitivity and the consequences of disclosure. That value can be a character string, a file, a configuration, or cryptographic material.

Not every component in a configuration is a secret. For instance, server addresses, database names, and port numbers typically do not need to be kept confidential. The password or token inside the same connection string is the secret part. Field-level classification avoids over-hiding non-sensitive data while properly protecting the parts that can grant access.

### What Is a Key?

A key, within the scope of cryptographic key management, is a value or cryptographic material used by an algorithm to perform an operation such as encryption, decryption, signature generation, signature verification, or shared secret establishment.

For example:

- An AES key used to encrypt and decrypt data.
- An RSA private key usable for digital signing or decryption depending on the scheme; an EC private key usable for digital signing or shared secret establishment depending on the algorithm and protocol.
- A public key used to verify signatures or encrypt data for the private key owner.
- A Data Encryption Key (DEK) used to encrypt data.
- A Key Encryption Key (KEK) used to protect or wrap DEKs.
- A key used in a MAC or a key derivation mechanism.

A key derives its meaning from its algorithm, intended usage, length, format, and associated parameters. A key is not simply a string to be hidden. Systems must manage how keys are generated, distributed, used, versioned, expired, revoked, backed up, and destroyed.

### Relationship Between the Two Concepts

They can be distinguished by two questions:

1. Does this value need to be kept confidential to prevent unauthorized access? If yes, does it belong to the secret category?
2. Is this value used by a cryptographic algorithm as key material? If yes, is it a key?

An AES key typically answers "yes" to both questions: it is a key and also a secret. A typical API token is a secret, not a cryptographic key. A public key is a key, but does not need to be kept secret; what matters is verifying its origin and integrity.

## 2. Common Cases

| Object | Is a Secret? | Is a Cryptographic Key? | What Needs Protection |
|---|---|---|---|
| User password | Yes | No | Do not expose the password; store a verifier using a salted password hashing function |
| Bearer API token | Yes | Typically no | Keep token confidential, restrict privileges, expiration, and revocation capability |
| Service account password | Yes | No | Secure storage, controlled distribution, and rotation |
| AES key | Yes | Yes | Key confidentiality, operation restrictions, version management, and recoverability |
| Private signing key | Yes | Yes | Key confidentiality, signing permission controls, auditing, and integrity protection |
| Public verification key | Not necessarily | Yes | Authenticate the right principal, distribution source, and trust status |
| Digital certificate | Typically no | Not a key | Verify certificate signature, identity, validity period, and revocation status |
| DEK wrapped by a KEK | Plaintext is a secret | Yes | Protect plaintext; protect ciphertext and access to the KEK |
| Configuration file with DB password | Yes, for the credential fields | Not necessarily | Separate and protect sensitive fields; avoid logging the entire configuration |

This table shows that application naming does not determine nature. An API token may be a long random string, but simply having high entropy does not make it an encryption key. Conversely, a public key remains a key even though it can be published widely.

### Why Is a Public Key Still a Key Even If Not Secret?

In asymmetric cryptography, a key pair consists of a public key and a private key that are mathematically related, yet serve different functions:

- The private key is protected by the owner. It can be used to sign data, decrypt, or participate in establishing a shared secret, depending on the algorithm and protocol.
- The public key is shared with other parties. It can be used to verify signatures or encrypt data sent to the owner.

A public key does not need secrecy, but it must be bound correctly to an identity or principal. If an attacker replaces a legitimate public key with their own, senders may encrypt data for the wrong party or receivers may verify signatures under the wrong identity. Therefore, for public keys, the primary requirement is authenticity and integrity, not confidentiality.

A digital certificate typically contains a public key along with identifying information and the signature of a certificate authority. The certificate is not a private key and usually does not need to be kept confidential. The corresponding private key must be stored separately with strict access controls.

## 3. Why Shouldn't All Secrets and Keys Be Managed the Same Way?

Both secrets and keys require access control, encryption at rest, controlled distribution, and activity logging. However, their usage and lifecycles differ.

### User Passwords Should Be Hashed, While Application Credentials Often Need to Be Retrieved

When a system verifies a login password, it does not need to recover the original password. The system should store a verifier generated by a dedicated password hashing algorithm with a unique salt per password and appropriate cost parameters. When a user logs in, the system computes and compares the verification result.

For API tokens or service account passwords, applications often need to retrieve the original value to send to a target service. Such secrets must be stored in a controlled secret store, typically encrypted at rest and issued only to authorized workloads. You cannot replace retrievable credential storage by storing only a hash if the application must send that exact credential for authentication.

Do not confuse password hashing with key encryption. Password hashing is a one-way way to store a verifier; encrypting data with a key is a reversible transformation when the appropriate key is available.

### Keys Need to Be Managed by Cryptographic Purpose

Keys must be generated using an appropriate randomness source and approved algorithm. The system must clearly define what the key is used for, which algorithms are permitted, which components may invoke operations, and which data depends on the key.

For critical keys, a KMS (Key Management Service) or HSM (Hardware Security Module) can handle generation, storage, and cryptographic operations inside a controlled environment. Some designs allow applications to call a KMS to encrypt, decrypt, or sign without exporting raw key material outside the protection boundary.

When a key protects long-lived data, disabling or destroying the key can render the data undecryptable. Therefore, key management must account for backups, key versions, data retention periods, and recovery requirements.

## 4. What Needs Do Secret Managers, KMS, and HSMs Solve?

Products may name and divide features differently, but their common roles can be understood as follows:

| Component | Primary Role | Example Data or Operations |
|---|---|---|
| Secret Manager | Stores, distributes, and rotates secrets that applications need to retrieve | API tokens, DB passwords, client secrets |
| KMS | Manages key lifecycles and provides APIs to perform cryptographic operations | Key creation, encryption/decryption, DEK wrapping/unwrapping, signing/verification |
| HSM | Protects key material and performs cryptographic operations in dedicated hardware | Generating and holding private keys, digital signing, operations with sensitive keys |

A Secret Manager is suitable when an application needs to retrieve a secret value to connect or authenticate to another service. A KMS is suitable when the system needs to manage keys and perform cryptographic operations under policy. An HSM can serve as the underlying hardware backing a KMS or be used directly by applications when higher key protection is required.

Product boundaries are not always absolute. Some Secret Managers allow storing PEM strings or key material; some KMS platforms allow importing key material or managing multiple key types. Therefore, examine the actual capabilities of the service, how it protects data, and operational responsibilities rather than relying solely on product names.

A useful design principle is to have applications retrieve credentials from a Secret Manager when authentication is needed, while offloading encryption or signing requests to a KMS/HSM whenever possible. This limits the number of components capable of reading raw key material.

## 5. Differences in Lifecycle and Operations

| Activity | Secret | Key |
|---|---|---|
| Generation | Generate tokens, issue credentials, or create authentication info | Generate keys according to appropriate algorithm, length, and randomness source |
| Storage | Store retrievable values in a protected secret store; user passwords typically store hashed verifiers | Store in KMS/HSM or protected key store; consider non-exportable keys |
| Access Granting | Allow authorized workloads or users to read the secret | Allow invoking specific operations on the key; restrict reading or exporting key material |
| Usage | Send credential to a service for authentication or authorization | Feed key into an algorithm to encrypt, decrypt, sign, verify, or derive |
| Rotation | Issue new credential, update consumers, verify operation, then invalidate old credential | Create new key version; determine which key new data uses and which key old data needs for decryption or verification |
| Revocation | Invalidate the token, password, or associated account | Disable the key or restrict operations; assess impact on existing data and signatures |
| Destruction | Delete value and copies per retention policy | Destroy key material via controlled procedure; confirm impact on decryption or verification capability |
| Auditing | Track who or which workload read which secret and when | Track who invoked which operation on which key, resource, and version |

### Rotating a Secret Often Involves Changing Credentials at Both Ends

Suppose an application uses a service account password to connect to a database. During rotation, the system must provision a new password, update the secret store, ensure the application uses the new value, and then invalidate the old password. If invalidated too early, running applications may drop connections. If the old credential is kept too long, the exposure window if compromised is extended.

API tokens require a similar workflow: issue a new token with appropriate scopes, update consuming workloads, verify operation, and revoke the old token. For tokens supporting multiple concurrent versions, a phased cutover can be deployed.

### Rotating a Key Must Account for Already Protected Data

Suppose a system uses a DEK to encrypt files. When a new DEK is generated, data written after the cutover can use the new key. However, older files still require the old key to decrypt, unless the system decrypts and re-encrypts the data using the new key.

If DEKs are wrapped by a KEK, the KEK can be rotated and the DEKs re-wrapped without re-encrypting large datasets, depending on the architecture and KMS capabilities. This typically reduces transition overhead, but the system must still retain access to the required KEK version for as long as older data exists.

Therefore, "key rotation" may mean only switching to a new key version for new data, or it may include re-encrypting existing data. These two operations have different costs and impacts; policies should clearly state which type the system performs.

### Key Revocation and Destruction Can Affect Data Availability

When an API token is exposed, revoking the token typically prevents its use in subsequent requests. When an encryption key is suspected of compromise, operations teams must evaluate which data was encrypted with that key, whether re-encryption is needed, and how a new key will be deployed.

Key destruction can be irreversible. If backups contain only ciphertext and the required key has been destroyed, the data may be unrecoverable. If a signing key is destroyed, previously generated signatures can still be verified if the public key and trust information persist; however, the system will no longer be able to create new signatures with the destroyed private key. Distinguish between retirement, temporary disabling, revocation, and destruction of key material.

## 6. Example: Application Using a Secret to Connect and a Key to Encrypt

An order-processing service may require two groups of protected resources:

- A password or token to connect to the database.
- A key to encrypt sensitive data before storage.

The application retrieves the credential from a Secret Manager when it needs to connect. When encrypting data, the application calls the KMS to obtain a new DEK for the data object or asks the KMS to perform cryptographic operations. In an envelope encryption model, the KMS protects the DEK with a KEK. The application uses the plaintext DEK within the required scope to encrypt the data, while the wrapped DEK is stored alongside the ciphertext.

~~~mermaid
flowchart TD
    A[Application] -->|Authorized credential read| B[Secret Manager]
    B -->|DB password or API token| A
    A -->|Request to generate or use DEK| C[KMS]
    C -->|Plaintext DEK and wrapped DEK| A
    A -->|Encrypt data with DEK| D[Ciphertext]
    A -->|Store wrapped DEK| E[Data store]
    D --> E
    C --- F[KEK protected in KMS or HSM]
~~~

In this flow, the credential and the key serve different purposes:

1. The credential allows the application to prove access rights to the database or API.
2. The DEK performs the data encryption operation.
3. The KEK protects the DEK so the DEK can be stored or transmitted in wrapped form.
4. The KMS controls permissions to use the KEK and audits related operations.

Never log credentials, plaintext DEKs, or key material. Whenever possible, the application should release the plaintext DEK after completing the work and minimize the time and scope it remains in memory. Note that clearing data from memory in runtime environments can be affected by memory copies, garbage collectors, dumps, and OS mechanisms; exposure-minimization designs must still be paired with dump controls, host access restrictions, and incident response procedures.

## 7. Confusions That Easily Create Risk

**Treating every random string as a key.** A random token may be hard to guess, but if the target service uses it as a bearer credential, it is an authentication secret. Do not use that token directly as an encryption key without proper cryptographic design and key derivation.

**Treating every key as needing confidentiality.** Public keys are designed to be shared. You must protect the authenticity and integrity of public keys, such as via digital certificates or a trusted distribution channel.

**Storing user passwords using reversible encryption.** Standard login only requires verifying the password. Storing verifiers using a dedicated password hashing algorithm reduces impact if the authentication database is leaked. This differs from storing service passwords that an application must retrieve to connect.

**Placing encryption keys in the same credential store readable by every application.** This can increase the number of workloads capable of extracting key material. Restrict key usage via KMS/HSM and allow only the specific operations required.

**Rotating keys without preserving the ability to read old data.** If legacy data still depends on a previous key version, deleting or destroying that version can cause loss of decryption capability. Map dependencies across ciphertext, DEKs, KEKs, key versions, and retention periods.

**Writing secrets or keys into logs during error handling.** Logs are often replicated across many systems and accessed by many people. Log only the secret/key identifier, version, error code, and necessary audit details; do not log secret values, key material, or sensitive plaintext.

**Confusing a digital certificate with a private key.** Certificates can typically be distributed publicly. The corresponding private key must be protected separately. Copying a certificate file does not mean copying the private key, although a bundle format such as PKCS#12 can contain both a certificate and a password-protected private key.

## 8. How to Decide Whether to Manage a Value as a Secret or a Key

When designing a system, you can follow this sequence:

1. Determine what the value is used for. Does it prove access rights, or does it participate directly in a cryptographic operation?
2. If it is a credential, determine whether the application needs to read back the original value or only verify it. User passwords typically require hashed verifiers; API tokens and service passwords typically require controlled retrieval.
3. If it is a key, determine the algorithm, purpose, owner, version, lifetime, permitted privileges, and data depending on the key.
4. Choose the management location based on the required operations. Secret Managers serve secret distribution; KMS/HSM serve key management and cryptographic operations. If a service supports both roles, evaluate specific access permissions and protection boundaries.
5. Build generation, provisioning, usage, rotation, revocation, backup, and destruction workflows corresponding to the asset type.
6. Inspect logs, backups, environment variables, configuration files, memory, and deployment pipelines to identify places where sensitive values could be exposed.

A quick classification can be applied as follows:

- If a value grants access when presented to a service, treat it as an authentication secret.
- If a value is used by a cryptographic algorithm as key material, treat it as a key.
- If a value both grants access and participates in a cryptographic operation, apply the protection requirements of both roles simultaneously.
- If a value is a public key or public certificate, focus on authenticating origin, integrity, and trust status.

## 9. Conclusion

Secret is a broad concept for information that must be kept confidential; key is material with a specific role in a cryptographic algorithm. A symmetric key or private key is usually both a key and a secret. API tokens and service passwords are usually secrets, not keys. A public key is a key, not a secret; it must be authenticated to prevent substitution.

Properly distinguishing the two concepts helps select appropriate storage and controls: hash user passwords for verification, use a secret store to distribute credentials, and use KMS/HSM to manage keys and cryptographic operations. By establishing distinct lifecycles for each resource type, systems reduce the risk of credential exposure, restrict key usage privileges, and maintain decryption or verification capabilities for as long as the data requires protection.

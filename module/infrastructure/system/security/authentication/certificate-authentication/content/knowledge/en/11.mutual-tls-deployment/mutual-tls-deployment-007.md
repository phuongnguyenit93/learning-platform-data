# Configuring the Client Certificate to Send and Private Key Usage Permissions

In mutual TLS (mTLS), the server requires the client to present a certificate to prove its identity. The client sends its public certificate and the necessary intermediate certificates; the corresponding private key remains on the client side. During the handshake, the client uses the private key to generate cryptographic proof that it controls that key. The server verifies using the public key in the certificate and checks the certificate against its trust policy.

For mTLS to work securely, the client certificate must fit the client authentication purpose, be properly selected for the server's request, and bind to an identity the server can verify. At the same time, the client process must have permission to use the right private key, while that permission must be restricted to the exact authorized account or component. Proper certificate configuration without protecting the private key can still lead to impersonation; strong private key protection while sending the wrong certificate also causes authentication to fail.

This lesson presents mTLS deployment principles at a general security level, independent of programming language and deployment platform.

## 1. Role of the Client Certificate in mTLS

In standard TLS with server authentication, the client verifies the server's certificate to be sure it is connecting to the intended service. With mTLS, the server also requires the client to prove its identity using a certificate. Both parties verify certificates according to their respective policies and trust stores.

The two authentication directions have separate roles:

| Authentication Direction | Certificate Presenter | Verifying Party | Purpose |
| --- | --- | --- | --- |
| Server | Server | Client | Verify the service the client is connecting to. |
| Client | Client | Server | Verify the user, device, or workload connecting. |

The trust store used to verify the server on the client side may differ from the trust store used to verify the client on the server side. For example, a client may trust public CAs to verify external services, whereas a server only accepts client certificates issued by an internal CA or an approved group of CAs.

A client certificate does not automatically grant access to all resources. It provides a cryptographic identity under certificate policy. After verification succeeds, the server still must map the identity to an account, device, or workload and apply authorization rules for each operation.

## 2. Selecting a Suitable Client Certificate

When a server wants to authenticate the client, it sends a certificate request message (`CertificateRequest`) during the handshake. Depending on the TLS version and configuration, the request may indicate information to help the client select a certificate, such as:

- Signature algorithms accepted by the server.
- CAs or issuer names accepted for client certificates.
- Required certificate types or identifiers per the protocol.
- Certificate-related filters or policies, if supported by the version and configuration.

The client must select a certificate matching the server's request and local policy. Selection can be based on key type, signature algorithm, CA chain, validity period, intended usage, identity, and permissions of the connecting process.

Do not send an arbitrary certificate merely because it exists in the certificate store. The certificate must represent the exact client identity in the current context and have a private key that the process is permitted to use.

### 2.1. Attributes to Check When Selecting a Certificate

| Attribute | What to Confirm |
| --- | --- |
| Subject or SAN | The certificate represents the exact user, device, or workload needing to connect. |
| Issuer and chain | The chain can be built by the server to a CA the server accepts. |
| Validity | The certificate is within its validity period. |
| Extended Key Usage | If the extension is present and the profile requires it, contains the `clientAuth` purpose. |
| Key Usage | Permits the cryptographic operation used by the auth type; for signature-based auth, usually needs `digitalSignature` if KU is specified. |
| Algorithm and key | Meets signature algorithm, key type, and security level accepted by both sides. |
| Corresponding private key | The client can use the private key matching the public key in the certificate. |
| Status | The certificate is not revoked and satisfies the server's status policy. |

The `clientAuth` EKU has OID `1.3.6.1.5.5.7.3.2`. If the certificate has an EKU, the verifier must enforce the purpose restriction recorded in the extension. A certificate restricted to `serverAuth` should not be used as a client certificate if policy requires `clientAuth`.

### 2.2. One Identity, One Certificate or Multiple Certificates?

A subject can have multiple certificates for different purposes, such as a server certificate, a client certificate, and a data-signing certificate. Separating certificates by role helps bound usage scope and limit impact if one key is compromised.

Do not reuse the same private key across multiple roles just to reduce the number of keys to manage. If a client key is also used to sign documents or authenticate servers, revocation and investigation become more complex. Separate profiles help clearly define SAN, KU, EKU, validity, and policy for each purpose.

## 3. How Is the Client Certificate Chain Sent?

The client typically sends its end-entity certificate along with the intermediate CA certificates needed for the server to build a path. The client must never send the private key. Root CAs are generally managed in the server's trust store and do not become trusted merely because the client includes them.

Example chain sent:

```text
Client certificate
        |
        v
Issuing intermediate CA
        |
        v
Trust anchor in server's store
```

The server checks signatures, validity, CA limits, intended usage, and other policies. If the client omits an intermediate certificate, the server may be unable to build a path even if the end-entity certificate is valid. If the client sends an unknown root CA, the server must not automatically add that root to its trust store.

The server must also verify the identity inside the certificate. A chain linking to a trusted CA does not mean every identity issued by that CA is permitted to access a given service.

## 4. Proving the Client Controls the Private Key

A certificate contains the public key, not the private key. Anyone who receives a certificate can copy its public portion; therefore, sending a certificate alone does not prove the sender controls the private key.

In signature-based client authentication, the client uses its private key to sign handshake data according to TLS rules. In TLS 1.3, the `CertificateVerify` message contains a signature bound to the transcript and the sender's role context. The server uses the public key in the client certificate to verify the signature. In signature-based certificate authentication types of TLS 1.2, the `CertificateVerify` message also provides proof of private key control per that version's rules.

Conceptual workflow:

1. Server sends `CertificateRequest`.
2. Client selects an appropriate certificate and sends the certificate along with the needed chain.
3. Client uses the corresponding private key to generate a signature over the handshake context per the protocol.
4. Server verifies the signature using the public key in the certificate.
5. Server continues checking chain, identity, purpose, validity, and certificate status.

The private key is never transmitted over the network in this process. Only the signature proof is sent. If the client lacks permission to use the private key, valid proof cannot be generated and client authentication handshake fails.

### 4.1. Distinguishing Proof of Possession from Business Access Permissions

The `CertificateVerify` signature proves the client controls the corresponding private key in the session. It does not by itself prove the user has permission to read data, call administrative APIs, or execute financial transactions.

The server must map the verified identity to an authorization policy. For example, a certificate may identify a `payments-worker` workload, yet permission to call a specific operation still depends on role, scope, workload status, and service policy.

## 5. Where Should the Client's Private Key Be Protected?

The private key can be stored in a protected file, a system-managed keystore, a smart card, a secure element, or a hardware security module (HSM). Storage choices affect how usage permissions are granted, backup capabilities, and risk of key copying.

A design must determine:

- Who or which process is the owner of the key?
- Can the key be exported from storage, or is it usable only through cryptographic operations?
- Which processes are permitted to sign with the key?
- Is user presence or approval required before usage?
- How is the key backed up, recovered, rotated, and revoked?
- How is off-purpose or out-of-hours key usage detected?

Not every client certificate requires an HSM. However, keys with broad access permissions, representing critical services, or used over long periods require protection commensurate with the consequences of exposure.

## 6. Private Key Usage Permissions by Process Identity

In automated environments, a service typically runs under a process identity or service account. This identity must be granted permission to use the exact client key.

For example, a process calling an internal API may need to use the workload's key for mTLS authentication. A logging process, monitoring process, or another service does not need to read or use that key.

The principle of least privilege applies as follows:

1. Only the designated account or process has permission to use the key.
2. If the key is stored as a file, read permissions must be restricted; write, delete, and replace permissions must be restricted separately.
3. Permissions on the key's directory and parent directories must also be controlled.
4. Service accounts should not receive system-wide administrative privileges just to read a key.
5. Do not share a single account with key-usage permissions across multiple unrelated services.
6. Stale permissions must be revoked when processes, services, or personnel leave their duties.

### 6.1. Distinguishing File Read Permissions from Key Usage Permissions

If a key is stored as an exportable file, file read permission usually equates to the ability to obtain key material and copy it. With secure keystores or hardware security devices, the system can allow a process to invoke signing operations without permitting reading or exporting the private key.

The two models differ:

| Model | Permission Granted | Risk to Control |
| --- | --- | --- |
| File-based private key | Read file to retrieve or load key into process | File or copies can be duplicated if the account is compromised. |
| Non-exportable key in secure store | Invoke signing or authentication operations per policy | Authorized process can still be abused to sign unauthorized data. |

Non-exportable keys reduce the risk of stealing key material, but do not eliminate the risk of abusing signing rights. Content being signed, process identity, intended usage, and operation frequency must still be controlled.

### 6.2. Avoid Embedding Private Keys in Distribution Packages

Do not bundle a shared private key inside client software, deployment images, or installer packages distributed to many devices. Recipients can copy the package and extract the secret, compromising all installations sharing that identity.

Each device or workload should generate or be issued its own private key matching its distinct identity. If one key is used for multiple subjects, attributing actions to a specific subject and revoking individually becomes difficult.

## 7. Key Usage Permissions in User and Service Environments

A client certificate can represent an interactive user or an automated service. The two cases require different key-usage policies.

### 7.1. Client Representing a User

For personal certificates, the key may reside in a hardware token or keystore tied to the user profile. Policy may require user confirmation, an unlock PIN, a presence factor, or a security device before signing.

Other user accounts or unrelated background processes must not be allowed to use personal keys. When a user leaves the organization, loses a device, or has an identity locked, usage permissions and certificates must go through revocation workflows.

### 7.2. Client Representing a Service or Workload

For automated workloads, the key is usually used by a process without a direct user. Permissions must tie to the workload identity and specific deployment scope. If multiple replicas of the same service need to authenticate, decide between per-instance identities or a controlled shared service identity.

A shared identity can simplify operations but reduces accountability and increases blast radius if one replica is compromised. Individual identities make revoking or isolating a single instance easier, though they require suitable issuance and inventory mechanisms.

Automated processes must not read keys from locations that other users or workloads can replace. Directory permissions, inherited permissions, paths, and key provisioning sources must be audited alongside process identity.

## 8. Client Certificates and Server-Side Policy

An mTLS server must explicitly configure CAs authorized to issue client certificates. Upon receiving a certificate, the server should check:

- The certificate chain terminates at a trust anchor accepted by the server.
- The certificate is valid at the time of verification.
- Revocation status is checked per policy.
- EKU and KU align with client authentication and signature operations.
- Algorithms and key strength meet policy.
- Identity in Subject or SAN maps to a managed subject.
- The certificate does not belong to a prohibited environment, group, or namespace.

The server should not accept every certificate from every public CA if the goal is to authenticate an internal set of devices or workloads. Trust stores for client authentication should be scoped by administrative domain and accepted identity types.

### 8.1. Identity Mapping After Verification

After verifying the certificate, the server must decide which entity in the system that identity corresponds to. It can use SAN, URI identifier, device ID, or an attribute verified by the CA. Mapping should avoid relying on fields the subject can self-assert without verification.

If two different certificates map to the same account due to loose configuration, one compromised certificate could grant privileges belonging to another identity. Mapping rules must be unambiguous, unique within the required scope, and tested against spoofed certificates, expired certificates, unauthorized-CA certificates, and lookalike identifiers.

### 8.2. Authentication Differs from Authorization

mTLS answers "who is the connecting peer under certificate policy?" Authorization answers "what is that peer allowed to do?" These two steps should be kept separate.

For example, a valid certificate for `inventory-agent` may allow connecting to the service gateway, yet that does not mean it is permitted to read billing data or manage accounts. The server must check permissions by role and resource on each appropriate operation.

## 9. Client Certificate Configuration and Deployment Workflow

A general workflow can include:

1. Identify the client identity: user, device, or workload.
2. Select an appropriate certificate profile, including SAN, EKU, KU, algorithm, and validity.
3. Generate the private key where it will be used; prefer locations with proper protection and access control.
4. Create a certificate request containing the public key and proposed identifiers.
5. Verify authority to request those identifiers and issue the certificate per profile.
6. Distribute the certificate along with required intermediate chains; keep the private key on the client side.
7. Grant key-usage permissions to the exact account or process.
8. Configure the client to select a certificate matching the server's request.
9. Configure the server trust store, verification policy, and identity mapping.
10. Test the mTLS handshake, inspect logs, and confirm unrelated processes cannot use the key.
11. Monitor validity, revocation status, permission changes, and key usages.

The deployment process should be repeatable and auditable. Private keys must never pass through ordinary distribution channels or be recorded in configs, logs, or support bundles.

## 10. Rotation, Renewal, and Revocation of Client Keys

Client certificates have finite lifetimes and may need replacement before expiration. Private keys may also need replacement when compromise is suspected, hardware changes, or policy requires periodic rotation.

A rotation workflow should:

- Re-verify the subject's identity and permissions before reissuance.
- Generate a new key under current algorithms and policies.
- Issue a new certificate with the right identity and purpose.
- Confirm the new private key matches the public key in the certificate.
- Update the client process to use the new key pair.
- Revoke or retire the old certificate according to plan.
- Delete or disable copies of the old key per appropriate procedures.
- Review access permissions and update inventories.

If a private key is compromised, merely issuing a new certificate without revoking the old certificate is insufficient. Verifiers may continue accepting the old certificate until revocation status is updated and properly checked. Assess the scope of systems that accepted the affected certificate and execute corresponding incident response.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Sending server certificate instead of client certificate | EKU or identity mismatches client authentication requirements. | Use a profile with `clientAuth` purpose per policy. |
| Selecting an arbitrary certificate from the store | Server may reject due to CA, algorithm, identity, or purpose mismatch. | Filter by `CertificateRequest` requirements and local policy. |
| Sending missing intermediate certificates | Server cannot build trust chain. | Send end-entity certificate and required intermediates. |
| Sending unknown root expecting server to trust it | Recipient may reject, or misconfigure trust if roots are auto-imported. | Manage trust anchors independently on the server side. |
| Failing to grant key-usage permission to the process | Client cannot generate key-control proof signature. | Grant least-privilege access to the right process identity. |
| Granting key read/write permissions to overly broad groups | Key can be copied or replaced. | Restrict ACLs and control parent directories too. |
| Sharing one key across multiple clients | Hard to attribute actions and hard to revoke individually. | Use separate keys per identity or controlled scope. |
| Embedding private key in installation packages | Everyone receiving the package can extract the key. | Generate or provision unique keys per subject in protected storage. |
| Authenticating certificate while skipping authorization | Valid identities can perform over-privileged operations. | Map identity and check permissions at the service layer. |
| Not revoking certificate when key is compromised | Old certificate can continue to be accepted. | Revoke, update status, and re-check the full impact scope. |

## 12. Diagnosing mTLS Failures

When client authentication fails, classify causes step by step:

1. **No certificate request received:** the server has not enabled or applied a client-authentication request policy to that connection.
2. **No suitable certificate found:** the certificate store lacks a certificate with the right CA, EKU, algorithm, or identity.
3. **Cannot access private key:** the process account lacks permissions, the key is unavailable, or the protection mechanism requires additional confirmation.
4. **Cannot generate signature proof:** the key does not match the certificate, the algorithm is incompatible, or the signing operation was denied.
5. **Server cannot build chain:** missing intermediate, unaccepted trust anchor, or inappropriate CA policy.
6. **Server rejects certificate:** certificate expired, revoked, wrong EKU/KU, weak algorithm, or unmapped identity.
7. **Authentication succeeds but operation is denied:** identity was verified, yet lacks necessary business permissions.

Logs should record the failure stage, error code, certificate identifier or fingerprint, issuing CA, and relevant process identity. Never log private key contents, passphrases, or unlock secrets. Never disable certificate verification or broaden key permissions recklessly just to make connections succeed.

## 13. Example: Workload Calling an Internal Service via mTLS

A `report-worker` workload needs to call an internal API. The organization issues a client certificate with a URI SAN representing the workload, `clientAuth` EKU, and KU suitable for TLS signature operations. The private key is generated and stored in a protected area that only the `report-worker` process is allowed to use.

The process unfolds as follows:

1. The workload connects to the API and verifies the server certificate against its trust store.
2. The API sends a client certificate request specifying accepted algorithms and CAs.
3. The workload chooses the certificate with matching URI SAN, a chain trusted by the API, and an available private key.
4. The workload sends the certificate along with required intermediates.
5. The workload signs handshake data with the private key; the key never leaves protected storage.
6. The API verifies the signature, certificate chain, validity, EKU/KU, status, and workload identity.
7. The API maps the URI SAN to the `report-worker` record and checks permission to call the requested endpoint.
8. If all conditions pass, the mTLS connection completes and the API permits operations within the granted permission scope.

If another process in the same environment tries to use the key, access must be denied. If the certificate is valid yet the URI SAN maps to a workload lacking permission to call the API, the server still denies the operation at the authorization step.

## 14. Deployment Checklist

Before putting mTLS client authentication into operation, confirm:

1. Subject type and client identity are clearly defined.
2. Certificate has a SAN or identity attribute matching mapping rules.
3. EKU permits `clientAuth` when required by profile; KU permits actual cryptographic operations.
4. Algorithms, keys, and validity comply with policy.
5. Client selects the right certificate per `CertificateRequest` and local policy.
6. Client sends the required chain without sending the private key.
7. Server manages its own trust anchors and checks chain, status, identity, and purpose.
8. Client proves private key control via the TLS signature mechanism.
9. Only the exact authorized account or process is permitted to use the key.
10. Read, write, delete, replace, and directory permissions are restricted; backups are also protected.
11. Keys are not embedded in distribution packages or shared unnecessarily across subjects.
12. Certificate identity is mapped to separate business permissions.
13. Processes exist for issuance, renewal, rotation, revocation, and compromised-key handling.
14. Logs support diagnostics without containing private keys or unlock secrets.
15. Success cases, wrong certificates, inaccessible keys, missing chains, and unauthorized identities have all been tested.

The client certificate defines the cryptographic identity presented in mTLS; the signature proof confirms the client controls the corresponding private key. For authentication to be meaningful, the certificate must fit the intended purpose and chain to a server-trusted CA, while the private key must be usable only by the authorized subject. Combining proper certificate selection, least-privilege key permissions, identity verification, and separate authorization allows mTLS to authenticate devices or services consistently while containing impact if a component is compromised.

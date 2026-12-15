# Private Key — Protecting and Using Private Keys in Certificate Authentication

In certificate authentication, digital certificates are commonly shared publicly so others can verify identity and signatures. The **private key** is the secret part that allows the subject to generate signatures or perform cryptographic operations corresponding to the public key in the certificate. If a private key is copied or misused, an attacker can impersonate the subject within the scope of any relying parties that trust that certificate.

The private key is therefore one of the most critical assets in an authentication system. Protecting it is not just a matter of putting a file in a restricted directory: you must control how keys are generated, where they are stored, who is allowed to request their use, how certificates are issued, lifetimes, rotation, revocation, and incident response when a key is compromised.

This lesson belongs to the **Certificate authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Its content relates private keys to credentials, certificates, TLS/mTLS, tokens, sessions, MFA, and identity lifecycles. Learners will model trust boundaries and design key protection to reduce the risk of impersonation, phishing, replay, and authentication abuse.

## 1. Learning outcomes

After this lesson, learners will be able to:

- Explain the relationship between a private key, public key, digital certificate, and verified identity.
- Distinguish digital signing, signature verification, encryption, and key agreement; avoid assuming private keys are always used to decrypt data.
- Describe the key lifecycle: generation, storage, usage, backup (if appropriate), certificate renewal, rotation, revocation, and destruction.
- Choose an appropriate key storage location such as an OS keystore, TPM, secure element, HSM, or KMS.
- Understand CSRs, CAs, certificate chains, key usage, extended key usage, and certificate validation in TLS/mTLS.
- Identify attack paths when keys are extracted, used with improper permissions, leaked through backups, or abused as a signing oracle.
- Write acceptance and test criteria for key management, client/server authentication, revocation, and incident response.

## 2. What is a private key?

In public-key cryptography, a key pair has a mathematical relationship:

- **Private key:** secret, usable only by the authorized subject. The key may reside inside hardware and never be exported as a file.
- **Public key:** shared so others can verify signatures or perform corresponding cryptographic operations.

In a certificate system, a CA (Certificate Authority) signs a certificate containing the public key along with identifying information and intended usage. The verifier checks the CA signature, trust chain, validity period, name/identifier, and certificate status. **A certificate does not contain the private key.** It is CA-signed evidence binding a public key to an identity/attributes under an issuance policy.

Conceptual example:

```text
Subject / workload
    ├── Private key (secret, protected)
    └── Public key
          │
          ▼
    Certificate Signing Request (CSR)
          │  CA verifies identity and policy
          ▼
    X.509 certificate
    ├── Subject / Subject Alternative Name
    ├── Public key
    ├── Validity
    ├── Key Usage / Extended Key Usage
    └── CA signature
```

A certificate may be published to peers. The corresponding private key must remain under the subject's control. If a private key is lost, the certificate can still be read, but the subject can no longer prove control of the key; if a private key is stolen, an attacker can produce valid signature proofs until relying parties stop trusting that certificate/key.

### Does a private key prove identity on its own?

No. A private key only proves that the party performing an operation has the ability to use the corresponding key. Mapping a public key to a person, device, or workload depends on the certificate, provisioning process, CA, and verification policy. A self-generated key does not prove its creator is an organization's employee or the server for a specific domain.

## 3. What are private keys used for?

### 3.1. Creating and verifying digital signatures

The subject uses the private key to sign data or a hash digest according to a signature algorithm. The recipient uses the corresponding public key to verify the signature. If verification succeeds, the recipient has evidence that the data was signed by a party controlling the corresponding private key and has not been altered since signing, assuming sound cryptography and key management.

A signature does not automatically prove a specific person is sitting in front of the device. If a private key is shared, exported, or an application signs automatically without requiring user confirmation, the signature only proves that the key was used.

### 3.2. Key agreement and establishing secure channels

In some protocols, the private key participates in key exchange or authenticating handshake parameters. Modern TLS typically uses ephemeral key exchange to derive session keys; the private key in a server certificate is primarily used to sign/authenticate the handshake, not by default to decrypt all application data.

### 3.3. Encryption and decryption

Some public-key cryptosystems support asymmetric encryption: the sender encrypts with the public key and the private key holder decrypts. However, this is neither the only nor the default mechanism for certificate authentication. In many modern systems, bulk data encryption uses symmetric algorithms, while public keys support key exchange or signatures.

| Operation | Key typically used | Goal |
| --- | --- | --- |
| Digital signing | Private key | Create cryptographic proof bound to the key |
| Signature verification | Public key | Verify signature and integrity |
| Encrypting for recipient | Recipient's public key (in a suitable cryptosystem) | Only the holder of the corresponding private key can decrypt |
| Decryption | Private key | Recover data encrypted for the key pair |
| TLS authentication | Endpoint's private key signs handshake data | Prove ability to control the key corresponding to the certificate |

Never design your own cryptographic algorithms or protocols. Use vetted libraries, protocols, and configurations; algorithm choices must follow current policies and system compatibility requirements.

## 4. Private keys in TLS and mTLS

### 4.1. TLS server authentication

When a browser connects over HTTPS:

1. The server sends its certificate containing its public key and server identity.
2. The client verifies the certificate chain up to an accepted trust anchor, validity period, hostname (SAN), intended usage, signature, and status per policy.
3. During the TLS handshake, the server proves control of the corresponding private key, for example by signing handshake data according to the TLS version/cipher suite.
4. Both parties establish session keys to protect exchanged data.

If a server sends a valid certificate but cannot prove control of the corresponding private key, the handshake cannot complete as an authenticated endpoint. Conversely, having only a private key without a valid or client-trusted certificate is also insufficient to authenticate a domain.

### 4.2. Mutual TLS (mTLS)

With mTLS, the client also presents a certificate and proves control of its private key. The server verifies the client's certificate chain and policy; simultaneously, the client verifies the server as in standard TLS.

```mermaid
sequenceDiagram
    participant C as Client / Workload
    participant S as Server / API
    C->>S: ClientHello
    S-->>C: Server certificate + handshake proof
    C->>C: Verify chain, SAN, validity, usage
    C->>S: Client certificate (if requested)
    S->>S: Verify chain, identity, policy
    C->>S: Client handshake proof with private key
    S->>S: Verify client controls private key
    S-->>C: Handshake complete
    C->>S: API request over TLS channel
    S->>S: Map certificate identity and check permissions
```

**mTLS is not automatically human authentication.** In service-to-service communication, certificates typically represent workloads or clients. If a certificate is issued to a machine, proving the machine controls the key does not tell you which employee is operating that machine. The system must map the certificate identity to a principal and enforce authorization by resource/tenant.

### 4.3. Channel binding and relay resistance

Client certificates can improve impersonation resistance, but you must examine the protocol and how proofs are bound. If a private key is only used to authenticate a TLS connection, the proof is bound to that handshake/channel; one cannot simply copy a password/OTP to use at another verifier. However, delegated proxies, compromised endpoints, exportable private keys, or auto-signing applications can weaken that protection.

Never claim that "using mTLS is completely phishing-proof." You must inspect where the private key is held, how the user/workload authorizes signing, the certificate issuance process, endpoints, and authorization policies.

## 5. Secure private key generation

Weak keys or keys generated from poor randomness can be guessed or recovered. Principles:

- Use a CSPRNG and standard platform cryptographic libraries to generate keys.
- Choose algorithms and key sizes according to current profiles, expected lifetime, compatibility requirements, and organizational guidance.
- Never manually seed from time, hostname, email, serial numbers, or predictable values.
- Do not reuse the same private key across multiple purposes, environments, or identities unless explicitly permitted by policy.
- Separate CA/root keys, code-signing keys, TLS server keys, client authentication keys, and data encryption keys.
- Prefer generating keys directly inside a TPM, secure element, smart card, or HSM when restricting private key exportability is required.
- Record non-secret metadata: key ID, algorithm, owner, purpose, creation date, storage location, and status.

### Algorithm selection

Common options include RSA, ECDSA, and EdDSA (e.g., Ed25519) depending on the ecosystem/protocol. Each has different parameter requirements, key formats, library support, and compatibility. Do not choose based solely on speed or small size; follow TLS/PKI profiles and environmental standards. Legacy algorithms or weak configurations may be deprecated by policy.

Keys must be strong enough for their intended usage window. Plan for crypto agility: the ability to swap algorithms/certificates/keys when standards evolve without rewriting the entire system.

## 6. Private key storage and usage controls

The level of protection depends on where the key resides and who can request its use.

| Storage location | Characteristics | Suitable use cases and notes |
| --- | --- | --- |
| File protected by OS permissions | Easy to deploy, can be encrypted with a passphrase | Suitable for simple/legacy environments; privileged processes or admins can still read/steal the key |
| OS keystore / credential store | Platform manages access permissions and may integrate hardware | Suitable for desktop/mobile apps; check backup, export, and app permissions |
| TPM / Secure Enclave / Secure Element | Can hold keys in hardware and perform operations without exporting the key | Suitable for device/user authentication; depends on hardware and manageability |
| Smart card / security token | Key resides on removable hardware, with PIN or user confirmation | Suitable for employee/admin authentication; requires lost-device and reissuance workflows |
| HSM | Dedicated appliance managing and executing key operations | Suitable for CAs, critical signing keys, high-volume workloads; requires permission management, HA, backup, and ops |
| KMS / cloud key service | Manages key policies, auditing, and cryptographic operations via API | Suitable for cloud workloads; requires protecting IAM, policies, roles, and API endpoints |

### 6.1. Do not export keys unnecessarily

If a system only needs to sign, consider signing APIs in an HSM/KMS rather than loading the private key into application memory. The application sends the data or digest to be signed via an allowed API; the device returns the signature. This reduces key extraction risk, though it does not stop an application from being abused as a **signing oracle** if an attacker gains permission to call the signing API.

### 6.2. Least privilege and separation of duties

- Only necessary processes/services may request key usage.
- Separate key policy administration, key usage permissions, and certificate issuance permissions.
- CA/root keys should be strictly protected, typically offline or in an HSM with approval workflows.
- Workload accounts may only use keys belonging to their own workload and environment.
- Creation, export, backup, rotation, disabling, and destruction operations must be audited.
- Administrators should not have permission to both self-approve and execute sensitive changes without additional controls.

### 6.3. Encrypting key files does not solve every risk

Encrypting a private key with a passphrase protects it when the file is copied at rest. However, if the application must decrypt the key itself to use it, malware can read the key from memory or steal the passphrase. Consider the entire usage path: where the passphrase is entered, process memory, crash dumps, backups, CI/CD, logs, and admin privileges.

## 7. CSRs, CAs, and the certificate lifecycle

### 7.1. Certificate Signing Request

A CSR typically contains the public key, requested subject/SAN details, and a signature created with the corresponding private key. The CSR signature proves the sender can use the private key at request creation time; **it does not prove that the sender owns the domain, is an employee, or has authority to represent the organization**.

The CA must perform identity/authority verification per issuance policy (such as validating control over the domain, organization, device, or workload) before issuing the certificate. Never issue a certificate merely because a CSR has a valid signature.

### 7.2. Certificate chain and validation

A certificate is typically verified through a chain:

```text
Leaf certificate (server/client/workload)
        │ signed by
        ▼
Intermediate CA
        │ signed by
        ▼
Root CA / Trust anchor
```

The verifier must check:

- Signatures of each certificate in the chain and path leading to a configured trust anchor.
- `Not Before`/`Not After` validity periods and the system clock.
- Subject Alternative Name (SAN) matching the requested hostname or identity; do not rely solely on the legacy Common Name.
- Basic Constraints, Key Usage, and Extended Key Usage matching the intended purpose (serverAuth, clientAuth, codeSigning...).
- CA policies, path length, name constraints, and relevant extensions.
- Revocation status via OCSP, CRL, or other management mechanisms per profile and system requirements.

A valid certificate chain does not mean the subject is allowed to access every API. After validation, the application must map the certificate identity to a principal and enforce authorization.

### 7.3. Key/certificate lifecycle

| Stage | Required actions | Risk if skipped |
| --- | --- | --- |
| Key generation | Generate with CSPRNG, select algorithm/profile, assign owner and purpose | Weak keys, misuse, or lack of traceability |
| Issuance request | Create CSR, verify identity and request authority | Mis-issuing certificates to attackers |
| Issuance | CA signs certificate, records serial, validity, SAN, and usage | Over-privileged or misidentified certificates |
| Deployment | Install certificate and private key in the right environment, protect permissions | Key leakage via images, backups, or configs |
| Operations | Monitor expiration, handshake errors, key access, and revocation status | Unexpected outages or prolonged unauthorized use |
| Renewal/rotation | Generate new keys when needed, issue new certificates, transition services | Using a key too long or inability to migrate off deprecated algorithms |
| Revocation | Revoke certificate/key, update verifiers, and distribute status | Compromised certificates remain accepted |
| Destruction | Delete copies/backups per policy, confirm no remaining usage | Old keys continue to be abused or restored unintentionally |

Not every certificate renewal needs to keep the same private key. When key compromise is suspected or policy requires it, generate a new key pair and issue a new certificate. Renewing with the same key merely extends the lifetime of an old key and does not remediate a compromise.

## 8. Revocation, rotation, and handling compromised keys

A private key usually cannot be "revoked" directly once it has been copied; the system must render the corresponding public key/certificate untrusted and prevent continued use of the key.

### When is rotation or revocation required?

- Private key is exposed, device is lost, or malware access is suspected.
- Employee/workload leaves the organization or changes permissions.
- Certificate is nearing expiration or identity/SAN information is no longer accurate.
- Algorithm/key length no longer satisfies policy.
- Anomalous key usage or signing oracle abuse is detected.
- HSM/KMS, CA, or issuance pipeline is compromised.

### Handling suspected private key compromise

1. Identify key ID, certificate serial, owner, environment, purpose, and all copies/backups.
2. Prevent further use: disable the key or HSM/KMS calling permissions, lock the device, isolate the workload depending on the situation.
3. Revoke the certificate and update CRL/OCSP or trust distribution systems; confirm verifiers actually check status.
4. Generate a new key pair in a trusted environment, issue a new certificate after verifying identity and remediating root cause.
5. Deploy the new certificate, confirm handshakes and operations work, then purge the old key from the system.
6. Inspect signing, TLS, API, certificate issuance, and secret access logs to assess activity during the exposure window.
7. Review tokens/sessions issued during the compromise window; certificate revocation does not automatically revoke already-issued access tokens or cookies.
8. Preserve evidence, notify stakeholders, and update playbooks.

### Limitations of revocation

Not all clients check OCSP/CRL the same way; some may cache results or apply a soft-fail policy when the status service is unreachable. For internal workloads, a denylist/identity registry or centralized revocation mechanism outside PKI may be necessary. You must test the time from revocation until all APIs/endpoints stop trusting the old key.

## 9. Threats to private keys

| Threat | Attack path | Control |
| --- | --- | --- |
| **Key extraction** | Reading files, backups, process memory, container images, or keystores | HSM/TPM/secure enclave, least privilege, non-exportable keys, backup and endpoint protection |
| **Weak key generation** | Weak RNG, predictable seed, or outdated algorithms/parameters | CSPRNG, standard libraries, approved algorithm profiles, inventory, and crypto agility |
| **Signing oracle** | Attacker gains permission to call signing API and signs arbitrary data | Policies by data type, caller identity, authorization, rate limits, approvals, and auditing |
| **Privilege escalation** | Admin accounts or unnecessary processes gain permission to use keys | Separation of duties, least privilege, IAM policies, and periodic reviews |
| **Supply-chain compromise** | Dependencies/pipelines steal keys or request signatures during builds | Secret scanning, build isolation, workload identity, provenance, and short-lived permissions |
| **Backup/replica exposure** | Keys copied to backups, staging, or DR without equivalent protection | Encryption, access controls, auditing, environment separation, and restore testing |
| **Certificate mis-issuance** | CA issues certificate with wrong identity or wrong SAN/usage | Domain/organization/workload verification, CA policy, approvals, and issuance monitoring |
| **Stale trust** | Verifier continues accepting revoked/expired certificates | Chain validation, validity checks, revocation, and policy-compliant caching |
| **Key reuse** | Reusing the same key for TLS, code signing, and multiple environments | Separate keys by purpose, identity, environment, and policy |
| **Insider misuse** | Authorized user uses key to sign or impersonate outside intended purpose | Auditing, dual control, operation limits, alerting, and investigation |

### What is a signing oracle?

If a private key resides in an HSM and cannot be exported, yet an API lets any caller submit data to be signed, an attacker may not need to steal the key at all. They only need to compromise permission to call that API. Therefore, protecting a key must encompass **key usage permissions**, not just physical secrecy of the key material.

## 10. Practical example: mTLS between two services

An e-commerce platform has `orders-service` calling `payments-service` over mTLS. Each workload has its own certificate:

- The internal CA verifies workload identity and issues a certificate with the appropriate SAN.
- Each workload's private key is generated/stored in a managed environment; the workload only has permission to use its own key.
- `payments-service` verifies the chain, validity period, `clientAuth` EKU, SAN/identity, and revocation status.
- After the TLS handshake, the service maps the certificate identity to a principal such as `spiffe://prod.example/orders-service` or an equivalent internal identifier.
- The API checks which payment operations and on which tenant/resources the principal is authorized to call.

**Bad practice:** allowing every certificate issued by the internal CA to call every endpoint. When a low-privilege workload is compromised, an attacker can use its valid certificate to call the payments API. This is a post-authentication authorization failure.

**Another pitfall:** bundling the private key inside a container image. Anyone authorized to pull the image can extract the key and impersonate the workload elsewhere. Use a secret/key service or workload identity instead of embedding long-lived private keys in images.

**When a workload is compromised:** disable the identity/key, revoke the certificate, reissue the key/certificate after cleanup, inspect access logs, and confirm all verifiers stop accepting the old certificate within the committed SLA.

## 11. Pseudocode: validating a client certificate

The snippet below represents a service's responsibilities; function names are conceptual, not specific library APIs:

```ts
async function authorizeMutualTlsRequest(tlsPeerCertificate, request) {
  const result = await certificateVerifier.validate({
    certificate: tlsPeerCertificate,
    trustedRoots: configuredWorkloadTrustAnchors,
    requiredExtendedKeyUsage: "clientAuth",
    checkValidity: true,
    checkRevocation: true,
    expectedIdentityPolicy: configuredWorkloadIdentityPolicy
  });

  if (!result.valid) return unauthorized();

  const principal = mapCertificateIdentity(result.san, result.issuer);
  if (!principal || !principal.isActive) return unauthorized();

  if (!authorizationPolicy.mayCall(
    principal,
    request.method,
    request.path,
    request.tenant
  )) {
    return forbidden();
  }

  return continueRequestAs(principal);
}
```

A real implementation must also ensure the certificate comes from **TLS peer state verified by the server/network stack**, rather than accepting a certificate chain self-supplied by the client in an arbitrary header. Proxy termination must be handled explicitly: if TLS terminates at a proxy, the backend needs to trust the right proxy, protect forwarded metadata, and prevent clients from spoofing identity headers. SANs must be checked against allowed namespaces alongside chain policy, revocation, and independent API authorization.

## 12. Testing and acceptance criteria

| Scenario | Expected result |
| --- | --- |
| CSR has a valid signature, but requester fails to prove ownership of domain/identity | CA does not issue certificate |
| Certificate has a valid signature, but wrong SAN/hostname | Client rejects endpoint |
| Certificate is expired or not yet valid | Verifier rejects per policy |
| Certificate has EKU for wrong purpose | Certificate is not used for TLS client/server authentication outside its usage |
| Private key does not match public key in certificate | Handshake/signature verification fails |
| Certificate is revoked | Verifier rejects within committed revocation window |
| Workload A uses workload B's certificate | Rejected or mapped to identity B then checked for permissions; never impersonates A |
| Unauthorized caller requests signing via HSM/KMS | Signing operation rejected and audited |
| Key backup restored in unauthorized environment | Cannot be used without required permissions/controls |
| Key rotation | New certificate works; old certificate stops being trusted within SLA |
| Private key disabled/revoked | New authentication requests using old key/certificate fail |
| Proxy forwards client identity | Backend trusts metadata only from authenticated proxy; client cannot spoof headers |
| Valid certificate, but principal lacks API permissions | API returns authorization denial |

### Operational metrics

Track the number of certificates expiring soon, certificates with unknown owners, issuance/renewal time, effective revocation time, key access counts, anomalous signing operations, handshake errors by reason, overdue key rotations, and workloads using static keys. Never log private keys, passphrases, or secret data to measure these metrics.

## 13. Self-check exercise

A company operates three systems: a public web server, an internal API using mTLS, and a software signing pipeline. The web server has a TLS certificate; each API workload has a client certificate; the pipeline uses a private key to sign artifacts.

Answer the following:

1. How do the three private keys differ in purpose and risk level? Why should a single key not be shared?
2. For each key, select an appropriate storage location (OS keystore, TPM, HSM/KMS, or security hardware) and explain usage permissions.
3. What does a CSR prove, and what does it not prove? What additional information must the CA verify?
4. In what order should the mTLS API verify the certificate chain, SAN, EKU, and authorization?
5. If the pipeline private key is compromised, what steps must be taken for revocation, rotation, checking signed artifacts, and incident response?
6. List three ways an attacker can abuse an HSM signing API without extracting the private key.

**Assessment hints:** strong answers distinguish the secret private key from the public certificate, key possession proof from CA-verified identity, clearly specify storage/who may use the key, and describe a realistic revocation workflow across all verifiers.

---

**Key takeaway:** certificates bind a public key to an identity under a CA's signature and policy; **the private key is the secret asset that enables the subject to produce cryptographic proof**. Protecting keys requires secure generation, appropriate storage, restricted usage permissions, purpose separation, lifecycle management, and tested revocation. Even when a private key cannot be exported from an HSM, signing API permissions and certificate trust remain critical security boundaries that must be enforced.

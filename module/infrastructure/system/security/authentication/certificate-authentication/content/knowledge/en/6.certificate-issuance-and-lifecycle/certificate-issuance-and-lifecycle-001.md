# Creating a CSR and Checking Proof of Possession of the Requested Key

## Objectives

When an organization issues a digital certificate, the requester needs to provide a public key and identity information for the CA to review. A common approach is to submit a **Certificate Signing Request (CSR)**. A CSR carries the public key, Subject, and proposed attributes or extensions; it is typically signed with the corresponding private key to prove that the creator controls that key.

However, the CSR signature solves only part of the process. It does not by itself prove who the sender is, whether they are authorized to request a certificate for the domain or organization listed in the request, or whether they are permitted to receive that type of certificate. The CA must separately verify proof of possession of the key, the identity of the requesting account or entity, authority over each identifier, and the issuance policy.

This lesson falls within the scope of SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: understanding digital certificate authentication and related factors. The content presents general security principles independent of any programming language or deployment platform. After this lesson, you will be able to:

- Explain what a CSR is and the main components of a PKCS#10 request.
- Describe how a CSR signature proves control of the corresponding private key.
- Distinguish proof of possession from identity verification and identifier authorization.
- Describe the steps a CA must perform before issuing a certificate.
- Identify errors in signatures, algorithms, keys, Subject, SAN, and requested extensions.
- Protect the private key during certificate creation, submission, storage, and renewal.
- Design workflows for request handling, rejection, reissuance, key rotation, and revocation.

## 1. What Problem Does a CSR Solve?

A CSR is a message that a requesting party sends to a CA or registration system to apply for a certificate. It allows the requester to submit a public key and desired identity information while providing cryptographic evidence that the request creator controls the corresponding private key.

A CSR typically contains:

- **Subject:** the requested name or Distinguished Name to be placed in the certificate.
- **Subject Public Key Info:** the public key along with algorithm information.
- **Attributes:** attributes of the request; may contain proposed extensions such as Subject Alternative Name (SAN).
- **CSR signature:** a signature over the request information, created using the private key corresponding to the public key in the CSR.

A CSR is not a certificate. It has not been signed by a CA and does not establish trust in the requested Subject or SAN. It is an input to the verification and issuance workflow.

### A CSR Does Not Contain the Private Key

The private key must not be sent with the CSR. The requester keeps the private key in a device, keystore, or security hardware; the CSR contains only the public key and the signature. The CA receiving the CSR can verify the signature using the public key embedded in the request.

If the private key is sent to the CA or transmitted over an insecure channel, the security boundary has been broken. The CA only needs the public key and appropriate proof; there is no normal reason to receive the requester's private key.

### A CSR Does Not Grant Authorization by Itself

A requester can put any name into the Subject or SAN, depending on the request generation tool. That does not prove they have the right to use that name.

For example, someone can generate their own private key, create a CSR with a SAN of **payments.example.test**, and sign the CSR successfully. A valid signature only indicates that the person controls the corresponding private key. The CA still must verify that the requester is authorized to request a certificate for **payments.example.test**.

## 2. Basic Structure of a PKCS#10 Request

PKCS#10 is a widely used CSR format. At a high level, the request has the following ASN.1 structure:

~~~text
CertificationRequest ::= SEQUENCE {
    certificationRequestInfo  CertificationRequestInfo,
    signatureAlgorithm        AlgorithmIdentifier,
    signature                 BIT STRING
}

CertificationRequestInfo ::= SEQUENCE {
    version                   INTEGER,
    subject                   Name,
    subjectPKInfo             SubjectPublicKeyInfo,
    attributes                [0] Attributes
}
~~~

Each component serves a distinct role:

- **certificationRequestInfo** contains the content that the requester wants the CA to review.
- **version** specifies the structure version.
- **subject** contains the requested DN.
- **subjectPKInfo** contains the public key and key algorithm.
- **attributes** contains additional attributes, which may include extension requests.
- **signatureAlgorithm** indicates the algorithm used to sign the CSR.
- **signature** is the signature over the DER-encoded `certificationRequestInfo` portion.

The signature is generated over the request content, not just over a single Subject name alone. If any byte in the signed information changes, the signature will no longer verify under the corresponding algorithm and encoding.

### Proposed Extensions

In PKCS#10, extensions are typically proposed via the `extensionRequest` attribute. For example, a CSR may propose:

- A SAN containing one or more DNS names.
- Key Usage appropriate for the intended role.
- Extended Key Usage such as server authentication or client authentication.
- Other extensions permitted by the certificate issuance profile.

Extensions in a CSR are only requests. The CA may accept, remove, or replace them according to policy. An extension submitted by the requester must never be treated as already approved by the CA.

### Subject and SAN in a CSR

The Subject may contain an organization name, organizational unit, or Common Name. The SAN may contain DNS, IP, email, URI, or other identifier types per the profile. The CA needs to check each requested value and issue only verified identifiers.

A CSR can be syntactically valid yet request a SAN with the wrong type, duplicates, out-of-namespace entries, or entries exceeding the submitting account's permissions. Structural checks do not replace policy checks.

## 3. Private Key Control and Proof of Possession

**Proof of Possession (PoP)** is evidence showing that the requesting party is able to use the private key corresponding to the public key included in a CSR or certificate request.

For a PKCS#10 CSR using a signing-capable key, PoP is commonly demonstrated by the CSR signature:

1. The requester generates a key pair.
2. The requester places the public key into the CSR.
3. The requester signs the request info with the private key.
4. The CA extracts the public key from the CSR.
5. The CA verifies the signature according to accepted algorithms and parameters.
6. If the signature is valid, the CA has evidence that the creator of the request was able to use the corresponding private key at the time of signing.

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant K as Private Key
    participant CA as CA

    R->>K: Request signature over CSR content
    K-->>R: CSR signature
    R->>CA: Submit CSR and signature
    CA->>CA: Read public key from CSR
    CA->>CA: Verify signature over request content
    CA-->>R: PoP result and request processing
~~~

A CSR signature is a common way to prove PoP, but not every key type can be used directly for signing. If the requested public key only supports encryption operations or another type of mathematical operation, the workflow needs a PoP mechanism suitable for the algorithm and profile. It must not be assumed that every key can produce a PKCS#10 signature in the same way.

### What Does PoP Prove?

When a CSR signature verifies successfully, the CA has evidence that the signature was created using the private key corresponding to the public key in the CSR, assuming the chosen algorithm and key are secure.

PoP does not by itself prove:

- The legal identity of the sender.
- That the sender has authority to represent the organization listed in the Subject.
- That the sender controls the DNS name, mailbox, or URI namespace in the SAN.
- That the private key is stored securely.
- That the sender is the only party able to use the private key.
- That the private key has not been compromised after the CSR was created.
- That the current request is fresh rather than a replayed old request.

Therefore, the CA needs multiple verification layers. PoP answers the question of private key usability; account, organization, and identifier verification steps answer the other questions.

## 4. Distinguishing Three Types of Proof

The following three concepts are often confused:

| Type of proof | Question answered | Examples |
|---|---|---|
| Requester authentication | Who is submitting the request? | Logged-in account, service identity, or approval workflow |
| Identifier control verification | Does the requester have the right to request a certificate for this name? | DNS challenge, email challenge, organization verification, or device enrollment |
| Proof of possession | Does the requester control the private key corresponding to the public key in the CSR? | Valid CSR signature or appropriate cryptographic challenge |

A proper certificate issuance workflow must establish all three requirements at a level appropriate for the certificate type.

For example:

- Someone with a valid account in the CA portal can log in successfully but may not be authorized to request certificates for every domain.
- A DNS administrator can complete a challenge for a domain but still needs to ensure the private key is generated and held by the proper host.
- A CSR with a valid signature proves PoP but does not verify that the sender is authorized to represent the organization.

### Example of Two Different Requests

**Request A:** an approved account submits a CSR with a valid signature, the SAN is within a namespace managed by that account, and identifier proofs are still valid. The CA can proceed to evaluate the profile and issue if all other policies pass.

**Request B:** an account submits a CSR with a valid signature, but the requested SAN belongs to another organization's domain. Successful PoP does not remedy the lack of authorization for that domain; the CA must reject the request or require additional evidence.

## 5. Secure CSR Creation and Submission Workflow

A general workflow can be divided into the following steps:

### Step 1: Determine Certificate Purpose

Before generating a key, determine whether the certificate is for a server, client, device, user, or workload. The purpose affects:

- Accepted algorithms and key strength.
- Required Subject and SAN types.
- Key Usage and Extended Key Usage.
- Certificate validity period.
- Level of identity verification.
- Private key protection requirements and key rotation capability.

A single generic CSR should not be created and reused across multiple purposes with different policies without evaluating the risks.

### Step 2: Generate the Key Pair

The key must be generated using a sufficiently strong random source and a policy-approved algorithm. The requester needs to determine where the private key is stored:

- An access-controlled keystore.
- A device or security hardware.
- A protected execution environment.
- A centralized key management system suited to the trust model.

When possible, generate the key directly on the device that will use the certificate and restrict private key exportability. Never send the private key via email, ticket, chat, CSR, or support channels.

### Step 3: Build the Request Content

The requester builds the CSR with:

- A Subject permitted by the profile.
- The exact public key of the newly generated key pair.
- Necessary and confirmed SANs.
- Proposed attributes or extensions if permitted by the profile.

Include only the necessary identifiers. Every additional SAN expands the scope the certificate represents; do not add hostnames, IPs, or URIs merely for convenience if the subject does not need to use them.

### Step 4: Sign the CSR

The CSR is signed with the private key corresponding to the public key in the request, using the appropriate algorithm and parameters. Binding the signature to the request content helps detect tampering with the Subject, public key, or signed attributes.

### Step 5: Submit the Request Over a Protected Channel

A CSR does not contain the private key, yet it can still contain identity information and operational data. Submit the request over an authenticated and appropriately secured channel. Bind the CSR to a specific requesting account or transaction so the CA knows who is requesting and which workflow the request belongs to.

Do not send the private key along with the CSR. Do not place the private key in logs, attachments, or support records.

### Step 6: Retain Request Traceability

The requester should retain the transaction ID, CSR fingerprint, or request identifier to reconcile the result. Traceability records should avoid logging secret data. If a CSR can be resubmitted, the workflow needs to distinguish whether it is a retry of the same transaction or a new request.

## 6. How Does a CA Validate a CSR?

A CA should not issue a certificate immediately upon receiving a CSR file that appears valid. The validation process should include multiple layers.

### Structural and Parsing Checks

The CA needs to confirm:

- Whether the CSR is in a supported format.
- Whether the ASN.1 structure and encoding are valid.
- Whether required fields are present with the proper data types.
- That there are no redundant or ambiguous structures that different parsers might interpret differently.
- Whether proposed extensions can be read and processed according to the profile.

If a CSR cannot be parsed unambiguously, the CA should reject it rather than attempting an inconsistent interpretation.

### CSR Signature Verification

The CA extracts the public key and algorithm from the request and verifies the signature over the `CertificationRequestInfo` section. The CA needs to check:

- Whether the signature is valid over the exact request content.
- Whether the signature algorithm is on the allowed list.
- Whether the key size, curve, or parameters meet requirements.
- Whether the hash algorithm and signature parameters comply with policy.
- Whether the key is prohibited or weak under current policy.

An invalid signature, unsupported key, or weak algorithm is grounds to reject the request. Signature failures must never be bypassed to issue a certificate based solely on the parsed Subject or SAN.

### Public Key Checks

The CA needs to evaluate the public key before signing the certificate:

- Is the algorithm accepted for the intended purpose?
- Are the key size or parameters sufficiently strong?
- Is the key of a type prohibited by policy?
- Are the parameter values valid and secure?
- Does the key show signs of anomaly or match a revoked key within the managed system's scope?

A CSR with a valid signature can still request a weak key or one unsuitable for the purpose. PoP does not replace key quality checks.

### Subject and SAN Checks

The CA needs to reconcile each identifier against verification evidence and account permissions:

- Is the Subject within the scope the requester is authorized to represent?
- Has each DNS SAN been verified using an accepted method?
- Do IP SANs belong to managed resources or address ranges?
- Are email SANs verified according to policy?
- Do URI SANs belong to a namespace controlled by the organization?
- Are wildcards allowed and properly scoped?
- Do the names violate Name Constraints or the profile?

If a CSR contains multiple SANs, one must not infer that verifying one name proves authorization for all remaining names.

### Extension and Profile Checks

The CA determines the final content of the certificate according to the managed profile. The CA needs to inspect or set:

- Basic Constraints.
- Key Usage.
- Extended Key Usage.
- Subject Alternative Name.
- Validity period.
- Certificate policies.
- Name constraints or issuance scope limits.
- Required critical extensions.

Extension values must not be trusted simply because they appear in the CSR. A requester-controlled CSR cannot grant itself CA privileges, certificate-signing rights, or out-of-policy usages.

## 7. PoP and Different Key Types

A PKCS#10 CSR signature is the common way to prove private key control when the key can generate signatures. However, not every key pair is designed for signing data.

For example, some keys are used primarily for encryption operations or key agreement. If the private key does not support signing, the CA needs a PoP method appropriate for the key type and provisioning protocol. That method must prove the requester controls the corresponding key without disclosing the private key.

PoP methods may be based on:

- A cryptographic challenge generated by the CA, bound to the request transaction.
- Evidence from a device or security hardware.
- A certificate enrollment protocol with an appropriate key-proof mechanism.
- A verification mechanism per the specific profile of the device or key management system.

PoP should not be replaced by a requester merely asserting they own the key. The proof must be cryptographic or bound to an appropriate trusted source.

### Attestation and PoP

In some environments, a device can provide attestation to prove that a key was generated inside hardware or a managed environment. Attestation can provide additional information about key provenance, device state, or key generation environment.

Attestation and PoP answer related but distinct questions:

- PoP indicates the requester can use the corresponding private key.
- Attestation can provide evidence about where or how the key was created, and attributes of the device or environment.

A valid attestation still needs to be verified against the root of trust, policy, validity period, and status of the attestation system. Attestation must not be trusted merely because it was submitted with the CSR.

## 8. Replay Risks and Request Binding

A signed CSR can be saved and resubmitted. A CSR signature does not usually guarantee transaction freshness on its own. If a CA only verifies the signature without binding the request to the current account, transaction, and policy, an old CSR can be reused outside its original context.

To reduce risk:

- Bind the CSR to an authenticated account or entity.
- Bind the request to a specific transaction ID or enrollment session.
- Set expiration times on requests and verification evidence.
- Record processed status to prevent unintended duplicate issuance.
- Re-check authorization for the Subject and SAN when a request is resubmitted.
- Never treat a previously valid CSR as perpetual proof of identifier authorization.

In challenge-response PoP protocols, the challenge should be sufficiently random, short-lived, bound to the specific key and transaction, and accepted only once. If a challenge can be replayed or transferred to another request, it no longer proves the intended transaction.

## 9. Handling Issuance Outcomes

After validation, the CA can:

- **Approve:** all structural, PoP, identity, identifier, and profile checks pass.
- **Reject:** invalid signature, weak key, unverified identifier, insufficient account permissions, or policy violation.
- **Request additional information:** more evidence is needed regarding the organization, domain, device, or approval.
- **Hold:** the workflow requires manual verification or awaits confirmation from a governance system.

Upon issuance, the CA creates a new certificate containing the public key and approved identifiers, signs the certificate with the CA key, and returns the certificate along with the information needed for the requester to install it or build the path.

The requester needs to verify that the issued certificate matches the CSR and expected transaction:

- Does the public key in the certificate match the one submitted?
- Do the Subject and SAN contain the exact approved identifiers?
- Are Key Usage, EKU, validity period, and profile correct?
- Are the Issuer and certificate chain suitable for the consuming system?
- Was the certificate returned over the right channel and linked to the right request?

If the CA issues the wrong key or wrong identifiers, the certificate must not be silently used. Deployment should be halted, the error reported per procedure, and reissuance or revocation requested.

## 10. Protecting the Private Key After CSR Creation

Creating a CSR securely is insufficient if the private key is exposed afterward. The private key must be protected throughout its entire lifecycle.

### Storage and Access Control

- Restrict read and usage permissions to the necessary principal or service.
- Avoid storing private keys in widely shared locations, temporary directories, or source code repositories.
- Use key protection mechanisms commensurate with sensitivity.
- Encrypt backups and manage the encryption keys separately.
- Log key usage without logging key material.
- Delete temporary copies and intermediate artifacts after completing the workflow per policy.

### Security Hardware

TPMs, HSMs, secure elements, or protected keystores can help restrict private key exportability. Some devices allow generating keys inside hardware and returning only the public key or signed CSR.

These measures reduce key extraction risk, though they do not eliminate all risks. A privileged process might still ask the hardware to sign data. Key usage permissions, administrative authentication, activity monitoring, and revocation policies are still required.

### Backups

Not every private key should be backed up. For some device keys or hardware-bound keys, a safer workflow may be to generate a new key and issue a new certificate when the device is replaced.

If backups are needed, define who is authorized to restore, how backups are protected, and how to prevent restoration from creating unintended additional copies of the key. Private key backups are part of the trust boundary and must be controlled like active keys.

## 11. Renewal, Key Rotation, and Reissuance

When a certificate nears expiration, the requester can submit a new CSR. There are two different scenarios:

**Renewal with the same key:** creating a new CSR using the existing key. This reduces key-replacement effort across dependent systems, but extends the usage lifetime of the same key. It should only be used if policy permits, the key remains secure, and there are no signs of compromise.

**Renewal with a new key:** generating a new key pair and a new CSR. This supports periodic key rotation and reduces accumulated risk when a key is used for a long time. Systems using the certificate must be updated and the transition managed to avoid outages.

In both cases, the CA needs to verify PoP for the requested key and re-verify identifiers according to policy. It must not be assumed that a previously issued certificate is enough to automatically approve every new CSR.

If the old key is compromised, handle it as an incident: stop using the key, revoke related certificates per policy, issue a new key, and assess which systems may have trusted the old certificate.

## 12. Common Mistakes When Handling CSRs

**Checking only whether the CSR is parseable.** A syntactically valid CSR can still have an invalid signature, weak key, or out-of-scope Subject/SAN.

**Confusing a CSR signature with identity verification.** The signature only proves the ability to use the corresponding private key; it does not verify the sender or authorization over identifiers.

**Sending the private key with the CSR.** This is a critical mistake. The CA needs the public key and appropriate proof, not the private key.

**Trusting all extensions in the CSR.** The CA must apply its profile and issue only permitted extensions.

**Ignoring weak algorithms.** Successful PoP does not make a weak algorithm or key secure.

**Reusing old challenges.** A challenge must be bound to a specific transaction and have an expiration; otherwise, it can be replayed.

**Failing to re-check authorization at renewal.** Control over a domain, account, or device may have changed since the previous issuance.

**Failing to verify the returned certificate.** The requester needs to verify the public key, Subject, SAN, purpose, and issuer before deployment.

**Using one key for too many purposes.** Separating keys by role and scope helps limit impact if a key is compromised or misused.

## 13. Analysis Exercise

An operations team submits a CSR to request a certificate for **api.example.test**. The CSR has an appropriate Subject, a valid DNS SAN, a compliant public key, and a CSR signature that verifies successfully. However, the submitting account has not been approved to manage that domain.

Answer the following:

1. What evidence has the CA obtained from the CSR signature?
2. What evidence is the CA still missing in order to issue a certificate for the requested SAN?
3. If the sender completes a DNS challenge, yet the private key was generated and stored on a different host, what else needs to be checked?
4. If the CSR is resubmitted several days later, should the CA reuse the old verification evidence?
5. If the key in the CSR only supports encryption and cannot generate signatures, what PoP approach should be chosen?
6. If the CSR requests an EKU or Basic Constraints outside the profile, how should the CA handle it?
7. If the issued certificate has a different public key from the CSR, what should the requester do?
8. If the private key is compromised after the certificate is issued, which workflow needs to be triggered?

**Self-check hints:**

- A valid CSR signature provides PoP evidence for the public key in the request, under the algorithm used.
- Control over the DNS name and account authorization must be verified separately.
- The key must be bound to the exact device or subject that will use the certificate; do not rely solely on assertions.
- Old evidence may have expired or no longer be bound to the current transaction; apply expiration policy and re-verify.
- A key that does not support signing requires a PoP mechanism suitable for the algorithm and profile.
- The CA applies its own profile and ignores or rejects disallowed extensions.
- A certificate that does not match the CSR key must be treated as an issuance error; do not deploy before resolving it.
- Key compromise requires triggering incident response, revoking or disabling per policy, rotating the key, and issuing a new certificate.

## 14. CSR and Proof of Possession Review Checklist

Before the CA issues a certificate, check:

- [ ] Is the CSR properly formatted and parsed unambiguously?
- [ ] Does the CSR signature verify successfully over the exact request content?
- [ ] Are the algorithm, parameters, and key size accepted by policy?
- [ ] Is the public key suitable for the certificate purpose and profile?
- [ ] Have the Subject and each SAN been verified and confirmed within the requester's authorized scope?
- [ ] Has the submitting account or entity been authenticated and authorized to request this type of certificate?
- [ ] Is PoP verified using a method suitable for the key type?
- [ ] Have proposed extensions been checked by the CA against the profile rather than copied blindly?
- [ ] Is the request bound to a specific transaction with anti-replay protections?
- [ ] Was the private key withheld from the CSR and given a protected storage location?
- [ ] Has the issuance result been reconciled against the CSR and approved identifiers?
- [ ] Are workflows in place for renewal, key rotation, reissuance, and revocation when needed?

A CSR is a signed request, not a trusted certificate. The CSR signature helps the CA verify proof of possession of the private key corresponding to the public key in the request. The CA still must authenticate the sender, verify authorization for the Subject and SAN, evaluate key quality, and enforce the issuance profile. When these steps are kept distinct, the issued certificate will bind the right key to the right identity and usage permitted by policy.

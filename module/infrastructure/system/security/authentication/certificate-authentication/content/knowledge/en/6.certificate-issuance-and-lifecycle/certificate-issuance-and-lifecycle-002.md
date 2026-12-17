# Establishing Initial Trust During Certificate Enrollment

Certificate enrollment is the process by which a subject requests a certificate, proves its identity or right to represent it, receives the certificate from the issuing authority, and puts the certificate into service. This process has a foundational challenge: before receiving its first certificate, the requester needs to know it is communicating with the legitimate CA or enrollment service; at the same time, the CA needs to know the request comes from the claimed subject and that the public key in the request is under that subject's control.

This problem is called initial trust establishment (or trust bootstrap). If both parties only exchange certificates and verification details over the same unauthenticated channel, an attacker can substitute either side. Therefore, the workflow must have an independently established initial trust basis, such as a pre-installed trust anchor, a fingerprint verified over an out-of-band channel, a controlled device provisioning workflow, or an already authenticated administrative identity.

This lesson presents how to establish initial trust during certificate enrollment, from identifying the CA, authenticating the requester, and proving key possession to verifying the issued certificate. The content falls within general security and PKI scope, independent of programming language or deployment platform.

## 1. Certificate Enrollment and Initial Trust Establishment

Certificate enrollment is the process of delivering a certificate request from a subject to a CA or an authorized registration service. The subject may be a user, server, device, service, or workload. The CA is responsible for issuing certificates according to policy; a Registration Authority (RA) may perform part of the identity verification and request approval work on behalf of the CA.

Initial trust establishment is the step that creates the basis for parties to trust the right entities before exchanging sensitive information or accepting a new certificate. It answers questions such as:

- Is the requester connecting to the legitimate enrollment service or CA?
- Is the CA receiving the request from the declared person, device, or organization?
- Is the public key in the request bound to a private key controlled by the subject?
- Is the request authorized to be issued a certificate for the stated identity and purpose?
- Was the received certificate actually issued for the request just submitted?

Two trust directions must be considered separately:

| Trust direction | Party to verify | Objective |
|---|---|---|
| Subject trusts enrollment service | CA, RA, or enrollment service | Avoid sending public keys, identity details, or requests to an impostor |
| Enrollment service trusts subject | Requesting user, device, or service | Prevent issuing certificates for unauthenticated or unauthorized identities |

A workflow that authenticates only the enrollment server without authenticating the requester can issue a certificate to the wrong subject. Conversely, if the CA authenticates the requester but the subject cannot verify the CA, the subject may send its request to an attacker and receive a forged certificate. Both directions must be designed.

## 2. Roles in the Enrollment Workflow

Depending on the PKI model, one or more roles may be fulfilled by the same organization or service.

| Role | Responsibilities |
|---|---|
| Requesting subject (requester/subject) | Initiates the request, provides identity info and public key, proves key control |
| Registration Authority (RA) | Verifies identity, checks eligibility, and approves requests per authority |
| Certificate Authority (CA) | Issues, signs, and manages certificates according to policy |
| Enrollment service | Receives requests, coordinates authentication, approval, and returns results |
| Administrator or approver | Confirms requests requiring manual approval or exceptions |
| Relying party | Validates certificates and enforces policy when authenticating a subject |

In a small PKI, the CA may verify and issue certificates directly. In a large organization, an RA may perform identity checks, a device management system may confirm device status, and the CA only issues when it receives an approved request.

Separation of roles helps limit privilege. Someone verifying identity does not necessarily have permission to access the CA private key; a CA operator does not necessarily have authority to self-approve every request. Permissions must be defined by policy and recorded.

## 3. The Circular Problem When Establishing Trust for the First Time

A common situation is that a subject needs a certificate to authenticate the CA, yet must connect to the CA to request its first certificate. If the CA certificate is downloaded only from that same unauthenticated connection, the workflow can fall into a circular trap:

1. The subject needs to trust the CA certificate to authenticate the enrollment service.
2. The subject does not yet have the CA certificate or trust anchor.
3. The subject downloads the CA certificate from the unauthenticated enrollment service.
4. An attacker can replace the CA certificate with their own key.
5. The subject uses the forged key to verify subsequent certificates and trusts the wrong identity.

The fact that a self-signed CA certificate has a valid signature does not break this circularity. An attacker can create their own self-signed CA as well. What is needed is an independent way to verify the CA's public key or identity before trusting it.

Key principle:

`An unauthenticated channel cannot be used to prove on its own that the channel itself is trustworthy.`

The bootstrap workflow must introduce a pre-existing trust basis or a controlled out-of-band verification method.

## 4. Ways to Establish Initial Trust Anchors

There are several ways to supply initial trust information. The choice depends on scale, device control, risk, and operational capability.

### 4.1. Pre-installing the Trust Anchor

The device or system is provisioned with the root certificate or public key of the organization-approved CA. The trust anchor can be installed during manufacturing, device staging, system installation, or internal provisioning.

This approach fits when the organization controls the supply chain or device provisioning workflow. System image creation, configuration repositories, and permission to modify the trust store must be protected. A pre-installed trust anchor that can be replaced by an unauthorized party does not provide a solid trust foundation.

### 4.2. Verifying the Fingerprint Over an Independent Channel

The subject retrieves the CA certificate from the enrollment service, then compares the certificate or public key fingerprint against a value received over an independent, authenticated channel.

For example, an administrator can provide the fingerprint via a signed management system, an in-person handover procedure, or an identity-verified communication channel. Both sides must agree on whether the fingerprint is computed over the entire certificate or over the Subject Public Key Info (SPKI), as well as the hash algorithm used.

If both the certificate and the fingerprint are downloaded from the same untrusted source, an attacker can substitute both. The comparison then fails to verify provenance.

### 4.3. Provisioning Through an Already Trusted Management System

An organization can use an authenticated device or identity management system to distribute the trust anchor. For example, a device enrolled in a controlled provisioning workflow receives CA configuration over a protected management channel.

Trust then rests on the management system and the device identification workflow. Administrative identity, distribution permissions, configuration integrity, and auditability must be assured.

### 4.4. Authenticating Through an Existing Trust Anchor

A subject may already hold a certificate or trust information for a higher-level CA. The new enrollment service can be authenticated via a certification path ending at the existing trust anchor.

This allows transitioning from an old trust domain to a new trust domain, though the transition must be approved and bounded. A new CA should not be trusted automatically merely because it is introduced by a service without verification.

### 4.5. Device Pairing with Confirmation

A new device can be paired with a management system via a one-time code, controlled physical channel, activation details, or an approval workflow by an authorized person. Pairing codes must be short-lived, scope-limited, and protected against reuse.

A pairing code establishes trust only when its distribution and verification are protected. A public code printed on a device that can be copied does not necessarily prove the enrolling party is the legitimate owner.

## 5. Authenticating the Enrollment Service Before Submitting a Request

Before sending enrollment data, the subject needs to verify the service it is contacting. Depending on the protocol, this may rely on a server certificate, internal trust anchor, pinning, or an equivalent channel authentication mechanism.

General workflow:

1. Determine the exact address or identifier of the enrollment service from trusted configuration.
2. Establish a protected communication channel.
3. Verify the server certificate or authentication credentials of the service.
4. Check the certification path, validity period, identity, and intended usage.
5. Verify that the service is authorized to accept the type of request being made.
6. Send enrollment data only after service authentication succeeds.

When using a server certificate, match the service name or identifier according to protocol rules. A certificate with a valid signature but the wrong service name still fails to authenticate the intended endpoint. When using a private CA, the corresponding trust anchor must be distributed and configured beforehand.

Certificate validation should never be disabled to bypass enrollment errors. If the service certificate is invalid, identify the cause—such as name mismatch, expiration, missing CA chain, uninstalled trust anchor, or unknown revocation status—and handle it per policy.

## 6. Verifying the Requester's Identity

The CA or RA needs to know who is requesting the certificate and whether the subject is authorized to claim that identity. Verification depends on the subject type and the certificate's sensitivity.

Evidence that may be used includes:

- An authenticated organizational account with enrollment privileges.
- User identity verified under identity proofing policy.
- A device record created during a controlled provisioning workflow.
- Control over the domain or resource to be certified.
- Identity information provided by a trusted management system.
- Approval from an authorized person or dual-control workflow.
- Proof of device possession or security attributes confirmed via a trusted mechanism.

Distinguish **authentication** from **authorization**:

- Authentication answers: who is the requester or what identity do they control?
- Authorization answers: is that party permitted to request a certificate for this identity, purpose, and scope?

A validly logged-in user does not mean they are authorized to request certificates for any hostname or administrative role. The CA must check authorization against the issuance profile.

### Identity Verification by Subject Type

| Subject | Example evidence | What to avoid |
|---|---|---|
| Individual | Verified identity, approved account, organizational confirmation workflow | Relying solely on a self-declared email address |
| Server or service | Domain control, asset inventory record, managed configuration | Relying solely on the hostname sent by the requester |
| Device | Provisioning record, hardware identifier, confirmation from management system | Accepting any device that knows the enrollment endpoint |
| Workload | Workload identity confirmed by orchestration system or trusted platform | Allowing a workload to self-declare its namespace or service identity |
| Organization | Legal records or mandated verification workflow | Relying solely on the organization name in the request |

Verification rigor must be proportional to risk and certificate type. A certificate for a device with access to sensitive data requires a stronger workflow than a certificate used in an isolated test environment.

## 7. Certificate Signing Request and Proof of Possession

After generating a key pair, the subject typically submits a Certificate Signing Request (CSR) containing the public key and requested details. The CSR can be signed with the corresponding private key to prove key control (proof of possession, PoP).

High-level workflow:

`Generate key pair → Create CSR → Sign CSR with private key → Submit CSR → CA/RA validates → Issue certificate`

PoP helps the CA confirm that the requester can perform a signing operation using the private key corresponding to the public key in the CSR. It does not prove the requester is the person or organization named in the Subject, nor does it prove authority over the requested DNS names or resources.

For example, someone can generate their own key, put the name `payroll.example.invalid` into the request, and produce a valid CSR signature. The CSR signature proves key control, but does not prove that person controls the domain or is authorized by the organization to run the payroll service.

Therefore, the CA needs to verify both types of proof:

| Proof | What does it confirm? |
|---|---|
| Proof of possession | The requester controls the private key corresponding to the public key in the request |
| Identity/authorization proof | The requester is verified as the subject or authorized to request that identity |

### Who Should Generate the Private Key?

In many cases, the subject generates the private key where it will be used and sends only the public key in the CSR. This reduces the need to transmit the private key over the network or store it at the certificate issuer.

Some workflows may allow the CA or a key management system to generate keys on behalf of the subject. If using this model, dedicated security controls must govern private key generation, distribution, storage, and handover. The private key must never be sent in a CSR or over ordinary enrollment channels.

The private key must be protected in proportion to the certificate's value. Controlled keystores, security hardware, or dedicated key management mechanisms may be used. Access permissions, backup, recovery, and rotation must be defined.

## 8. Validating Request Content and Issuance Profiles

Information in a CSR or enrollment request is largely supplied by the requester. The CA must not assume those fields are verified merely because the CSR has a valid signature.

Before issuance, check:

- Do the Subject and SAN names match the verified identity?
- Is the requester authorized to request each of those identifiers?
- Do the public key's algorithm, parameters, and size meet acceptance criteria?
- Is the intended usage appropriate for the subject type and policy?
- Are Key Usage, Extended Key Usage, Basic Constraints, and extensions configured per the profile?
- Is the certificate validity period within policy limits?
- Is manual approval or dual control required?
- Are duplicate checks, replacement, or revocation of old certificates required?

CAs typically use a certificate profile to specify which fields are allowed, which fields the CA sets itself, and which values the requester cannot freely choose. This profile prevents requesters from self-asserting privileges, such as requesting `CA:TRUE` or adding EKUs beyond their granted permissions.

### Do Not Trust Self-Asserted Fields

A CSR may contain organization names, hostnames, or other attributes. Those values are input data, not evidence. The RA/CA needs to compare them against verified identity sources and permissions.

If a requester applies for a certificate with multiple SANs, each identifier must be checked per policy. Proving control over one name does not automatically grant permission for all remaining names.

## 9. Anti-Replay and Binding Requests to Enrollment Sessions

An attacker can record a valid enrollment request and replay it later to trigger duplicate issuance, alter state, or exploit an old enrollment session. The workflow must bind the request to a specific session, time, or challenge.

Common measures:

- A nonce or challenge that is random, short-lived, and single-use.
- A unique transaction ID or request identifier.
- Expiration times and message freshness checks.
- A signature or MAC binding data to the challenge and enrollment context.
- Server-side state to detect requests that have already been processed.
- Explicitly designed idempotency mechanisms for safe retries.

A challenge used to prove key possession must be linked to the public key or enrollment session under evaluation. If a challenge can be reused, an attacker can replay old proof.

Anti-replay does not replace identity authentication. A fresh request with a valid signature can still come from an unauthorized requester. The CA must check freshness, PoP, identity, and authorization.

## 10. Approval and Certificate Issuance

After authenticating the service, verifying the requester, and checking the CSR and policy, the request can proceed to the approval step. The approval level depends on certificate type and risk.

Some requests can be issued automatically if identity is verified via a trusted system and the profile permits it. Sensitive requests may require an approver, dual control, or additional confirmation.

Before issuing, the CA must ensure:

1. The request has been authenticated and authorized.
2. Proof of possession is valid.
3. The public key complies with policy.
4. Certificate attributes are generated according to the approved profile.
5. Validity period, serial number, signing algorithm, and extensions are properly set.
6. The issuance decision is logged with necessary audit details.

The CA signs the certificate body using an accepted algorithm. The CA private key must be separately protected, since compromise of a CA key can affect many certificates and many subjects.

## 11. Verifying the Certificate After Receipt

Receiving a certificate file does not mean enrollment is complete. The subject needs to verify whether the returned certificate matches the request and can be used according to policy.

Checks should include:

- **Public key match:** the public key in the certificate must correspond to the key the requester intends to use.
- **Identity match:** Subject and SAN must reflect the approved identity.
- **Purpose match:** Key Usage and EKU must fit the enrollment purpose.
- **Certification path:** the CA signature and intermediate certificates must chain to an accepted trust anchor.
- **Validity period:** `notBefore` and `notAfter` must align with current time and policy.
- **Status:** the certificate is not revoked or marked invalid under policy.
- **Security attributes:** algorithm, key size, profile, and critical extensions must be acceptable.

If the returned certificate contains a different public key from the one in the request, the subject must not install it as the certificate for the original key. The error must be identified or reissuance requested over an authenticated workflow.

The subject should also verify that the certificate was issued by the expected CA. A self-signed certificate or a certificate from a CA outside the trust domain cannot be accepted merely because it was returned in an enrollment response.

## 12. Enrollment Protocols and Their Limitations

Several protocols support certificate enrollment, such as ACME, EST, and SCEP. They provide mechanisms for exchanging requests, challenges, authentication, or certificate distribution in different environments.

| Protocol | Common purpose | Trust bootstrap considerations |
|---|---|---|
| ACME | Automating certificate issuance and renewal, often used for domain control validation | Challenges prove identifier control according to challenge type; ACME endpoints and accounts still need authentication by design |
| EST | Enrollment over a protected channel, often tied to client and CA authentication | Requires bootstrapping the CA certificate and client credentials per profile |
| SCEP | Certificate enrollment and management in certain device environments | Requires verifying the CA certificate and protecting challenge/enrollment information per policy |

A protocol name does not solve all trust problems on its own. Weak configuration, incomplete endpoint verification, replayable challenges, or overly broad enrollment permissions can still make the workflow insecure.

When selecting a protocol, evaluate the identity model, mutual authentication approach, key-control proof method, anti-replay mechanism, trust anchor distribution method, and revocation capability. The protocol must be deployed using an organization-approved profile and version.

## 13. Initial Trust Establishment for New Devices

A new device is a common bootstrap scenario because it may not yet hold an organizational certificate or internal PKI trust anchor.

A controlled provisioning workflow may include:

1. The organization creates a device record and binds the device to a managed identifier.
2. The device receives activation details or an initial identity through a protected supply chain or handover workflow.
3. The device authenticates the enrollment system using a pre-installed trust anchor or independently verified information.
4. The enrollment system verifies the device based on the provisioning record and accepted evidence.
5. The device generates a private key in protected storage and creates a CSR.
6. The RA checks identity, device state, profile, and enrollment permissions.
7. The CA issues the certificate and returns it over an authenticated channel.
8. The device verifies the certificate, installs it, and tests usability.
9. The system records the serial number, subject, key, validity period, and issuance status.

If attestation or hardware evidence is used, clearly define the trust anchor verifying the attestation, which properties are guaranteed, and how incomplete evidence is handled. A self-reported hardware identifier value is not equivalent to authenticated attestation.

## 14. Managing Activation Information and Enrollment Secrets

Some enrollment workflows use activation codes, one-time passwords, shared secrets, or tokens to link a requester to an approved record. If leaked, this information can become a key allowing an attacker to enroll for certificates.

Apply the following principles:

- Generate activation information with sufficient unpredictability and a bounded lifetime.
- Bind activation information to a specific subject, device, profile, and purpose.
- Limit retry attempts and detect guessing behavior.
- Do not reuse codes after completion or expiration.
- Transmit information over protected channels and avoid logging in plaintext.
- Revoke or disable immediately upon suspected compromise.
- Do not share the same enrollment secret across multiple devices or subjects unless permitted by policy.
- Log token issuance, usage, and cancellation for audit purposes.

A valid token only proves the requester possesses the token. It does not by itself prove human identity or authority over every attribute in the CSR. The token must be bound to a verified record.

## 15. Common Mistakes in Trust Bootstrap

| Mistake | Risk | Remediation |
|---|---|---|
| Downloading the CA certificate over an unauthenticated channel and trusting it immediately | An attacker can substitute the CA | Verify the trust anchor via an independent source |
| Authenticating only the enrollment server | An attacker can submit requests under a forged identity | Authenticate and authorize the requester |
| Checking only the CSR signature | Proves key control but not identity | Perform separate identity proofing |
| Trusting all Subject/SAN fields in the CSR | Issuing certificates for unauthorized identifiers | Reconcile against verified identity sources and profiles |
| Allowing requesters to freely choose EKU or CA:TRUE | Over-privileged certificate issuance | CA sets extensions per profile |
| Using long-lived or shared activation tokens | Leaked tokens can be reused | Limit lifetime, scope, and usage count |
| Lacking anti-replay protection | Old requests or challenges can be replayed | Use nonces, transaction IDs, and one-time state |
| Disabling certificate validation so enrollment succeeds | Opens the door to spoofed endpoints | Fix trust bootstrap configuration and handle errors properly |
| Not checking the returned certificate | May install the wrong key, identity, or CA | Reconcile the certificate with the CSR and policy |
| Failing to log issuance decisions | Hard to investigate and revoke during incidents | Maintain an integrity-protected audit trail |

## 16. Testing the Enrollment Workflow

Testing must cover both success and failure cases. The goal is to confirm the system issues certificates only when all required trust conditions are met.

| Test case | Expected result |
|---|---|
| Valid trust anchor and valid endpoint | Subject can authenticate the enrollment service |
| Endpoint certificate has a mismatched name | Reject connection or enrollment |
| CA fingerprint does not match independent value | Do not install or trust the CA |
| CSR has valid signature but unverified identity | Do not issue certificate |
| CSR contains weak key or prohibited algorithm | Reject per profile |
| Requester lacks authorization for stated SAN | Do not issue that identifier |
| Challenge is expired or already used | Reject request |
| Activation token is wrong or revoked | Reject and log event |
| Returned certificate has different public key from CSR | Do not install certificate |
| Returned certificate has wrong EKU or SAN | Refuse to use and handle per workflow |
| Intermediate CA does not chain to an accepted trust anchor | Reject path |
| System cannot reach revocation checking service | Handle per unknown-status policy |

Beyond functional testing, test operational workflows: who can approve, how trust anchors are rotated, how tokens are revoked, how outages of the RA or CA are handled, and how enrollment is recovered after an incident.

## 17. Auditing and Evidence of the Issuance Process

Enrollment is a security decision. The system needs to retain sufficient evidence to answer who requested, who verified, which request was approved, and which certificate was issued.

Audit information may include:

- Transaction ID or request identifier.
- Requester identity and authentication method.
- Identity of the enrollment service and handling CA/RA.
- Fingerprint or identifier of the trust anchor used.
- Identity verification and proof of possession results.
- Issuance profile, SAN, EKU, and approved attributes.
- Approving person or system.
- Serial number, certificate fingerprint, and issuance timestamp.
- Certificate delivery result and post-receipt verification result.
- Reasons for rejection, errors, or approved exceptions.

Logs must have integrity protection and restricted access. Never log private keys, passwords, activation tokens, or enrollment secrets in plaintext. If sensitive evidence must be retained, apply dedicated storage and access policies.

## 18. Initial Trust Establishment Checklist

Before operating enrollment, check:

- Through what trusted source is the CA trust anchor obtained and verified?
- Does the subject authenticate the legitimate enrollment service before sending a request?
- Does the enrollment service verify the requester's identity and authorization?
- Is identity proofing distinguished from proof of possession?
- Where is the private key generated and protected?
- Are the CSR and Subject/SAN fields checked against the profile?
- Do challenges, nonces, or tokens have lifetimes, scopes, and anti-replay protections?
- Do sensitive requests have an appropriate approval workflow?
- Is the returned certificate reconciled against the CSR, identity, and approved purpose?
- Are the trust store and activation info administered under least privilege?
- Are workflows in place to revoke, rotate, and replace trust anchors?
- Is there an audit trail sufficient to investigate and reconstruct issuance decisions?

## 19. Practice Scenarios

**Scenario 1: CA certificate downloaded from the enrollment endpoint**

A new device connects to the enrollment service and downloads the CA certificate. The device automatically installs that certificate as a trust anchor because its self-signature is valid. Is this safe?

No. A self-signature only verifies the cryptographic binding to the key inside the certificate. The device needs to verify the CA fingerprint or key via an independent channel or an existing trust anchor before installation.

**Scenario 2: Validly signed CSR requesting someone else's domain**

A requester generates a key pair, submits a CSR with a SAN of `admin.example.invalid`, and signs the CSR with their own private key. Is this sufficient to issue a certificate?

No. The CSR signature proves control of the corresponding private key, not control of the domain or authority to claim that identity. The RA/CA must verify authorization for the SAN.

**Scenario 3: Logged-in user not authorized to request administrative certificates**

An employee logs into the enrollment portal successfully but requests a certificate with an EKU and usage reserved for system administration. Should the CA issue it?

No, unless policy defines that person as authorized for this purpose. Account authentication does not replace issuance permission and profile checks.

**Scenario 4: Previously used challenge**

A requester resubmits a CSR with a valid signature along with a challenge already completed in a prior transaction. Can the system process it as a new request?

It should not. Challenges must be single-use or bound to a transaction ID and state. Replayed requests must be detected and handled per policy.

**Scenario 5: Issued certificate does not match the key in the CSR**

The CA returns a certificate with the correct Subject but a public key different from the one in the CSR. Can the subject install the certificate?

No. The certificate does not correspond to the private key the subject intends to use. Stop installation, verify the transaction, and request reprocessing over an authenticated enrollment channel.

**Scenario 6: Replacing a trust anchor during a new provisioning wave**

An organization transitions from an old CA to a new CA. Some devices have not yet received the new trust anchor but are instructed to enroll with the new CA. How should this be handled?

Devices must receive and verify the new trust anchor through an approved distribution workflow before trusting the new enrollment service or new certificates. A transition period with both trust anchors may be maintained per policy, but it must have an end date and a plan to phase out the old CA.

## 20. Decision Workflow

An initial trust establishment workflow during certificate enrollment can be organized into the following steps:

1. **Prepare the trust domain:** define the CA, RA, trust anchor, and issuance policy.
2. **Distribute the trust anchor:** pre-install or verify the key/fingerprint over an independent authenticated channel.
3. **Authenticate the enrollment service:** verify the endpoint, identity, and intended usage before submitting a request.
4. **Authenticate the requester:** verify the person, device, or service against accepted identity sources.
5. **Authorize the request:** check permissions for Subject, SAN, profile, and certificate purpose.
6. **Generate and prove key ownership:** protect the private key and verify proof of possession.
7. **Validate the request:** enforce the profile, challenges, anti-replay, and approval rules.
8. **Issue:** the CA signs the certificate per policy and logs the decision.
9. **Post-receipt verification:** reconcile the key, identity, purpose, certification path, validity period, and status.
10. **Manage the lifecycle:** monitor, renew, revoke, rotate trust anchors, and retain audit evidence.

Initial trust establishment is the foundation of the entire certificate lifecycle. The subject must verify the legitimate issuance service; the CA/RA must verify the legitimate requester and their authorization; the CSR must prove key control; and the issued certificate must be reconciled against the approved request. Only when each step has a clear trust source and verifiable evidence does enrollment create a trustworthy binding between identity, public key, and intended usage.

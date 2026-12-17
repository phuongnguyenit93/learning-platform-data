# Roles of CA, RA, Repository, and Relying Party

Public Key Infrastructure (PKI) is a set of roles, policies, processes, and technical components that enable the creation, distribution, verification, and revocation of digital certificates. PKI is not merely a CA or a directory holding certificate files. A trust system must define who verifies subscriber identities, who issues certificates, where certificate information is published, who decides trust, and under what policy.

Four common roles are the Certificate Authority (CA), Registration Authority (RA), repository, and verifier or relying party. These roles may be performed by different organizations or systems. In small deployments, one organization may hold multiple roles, but responsibilities and trust boundaries still need to be clearly distinguished.

This lesson presents PKI at a general security conceptual level, independent of programming languages, libraries, operating systems, or deployment platforms.

## The Four Roles in a PKI

| Role | Primary Responsibilities | Question the Role Answers |
|---|---|---|
| CA | Issues, signs, renews, suspends, or revokes certificates according to policy | Which certificates are attested by the CA, and how is the CA accountable for issuance? |
| RA | Receives requests, verifies identity and enrollment eligibility, and recommends or approves requests per authority | Is the requesting person or system eligible to receive this certificate? |
| Repository | Stores and distributes public certificates, CRLs, and related information | Where can a relying party retrieve certificate data and status? |
| Relying party | Verifies the certificate chain, identity, purpose, status, and policy before relying on the certificate | Is there sufficient basis to accept the identity and proceed with the transaction? |

These roles are not interchangeable. The RA verifies registration records but typically does not sign certificates using the CA's private key. The repository provides data but does not decide whether that data is trustworthy. The relying party must apply its own trust policy; successfully downloading a certificate from a published location does not mean the certificate is valid.

## Certificate Authority (CA): Certificate Issuing Organization

The CA is the entity responsible for issuing and signing digital certificates. The CA uses its private key to sign certificates so other parties can verify the signature using the corresponding public key. The CA must operate according to a certification policy, control issuance authority, and protect its signing key at a level commensurate with the trust the certificates represent.

Responsibilities typically belonging to a CA include:

- Defining and maintaining certificate issuance policies, including subject types, intended usage, validity periods, and evidence requirements.
- Checking approved requests and the attributes to be included in the certificate.
- Signing and issuing certificates strictly in accordance with records, policies, and authority.
- Managing renewal, replacement, suspension, or revocation of certificates.
- Publishing the information needed for other parties to build certification paths and check status.
- Logging issuance activities, configuration changes, key usage, and incident handling.

The CA private key is of exceptionally high value. If a CA signing key is compromised, an attacker can forge certificates that relying parties trusting that CA may accept. Therefore, CA keys are typically protected with strict access controls, separation of duties, multi-person approval workflows, and appropriate key protection devices. Measures such as HSMs may be used depending on the risk model, but hardware protection does not replace key governance procedures and operational controls.

### Root CA and Intermediate CA

PKIs often organize CAs hierarchically. The root CA sits at the top of the trust path. Its public key is distributed and configured as a trust anchor at relying parties through a trusted process. The root CA can sign certificates for intermediate CAs; intermediate CAs in turn sign certificates for servers, clients, devices, or other subjects.

```mermaid
flowchart TD
    R[Root CA / Trust anchor] --> I1[Intermediate CA: servers]
    R --> I2[Intermediate CA: devices and workloads]
    I1 --> S[Server certificate]
    I2 --> C[Client or device certificate]
    S --> V[Relying party]
    C --> V
```

Intermediate CAs help limit the scope of signing keys and separate issuance domains. For example, one intermediate CA may issue only server certificates within a specific domain namespace, while another CA issues device certificates. If an intermediate CA key is compromised, the blast radius can be constrained by the hierarchy, policies, and path constraints, though remediation can still affect many downstream certificates.

A trust anchor is trust data configured by the relying party; it is not trusted merely because a certificate is self-signed or appears in a repository. Adding, replacing, or removing a trust anchor is a change to the trust boundary and must be managed in a controlled manner.

## Registration Authority (RA): Registration and Subject Verification

The RA is the role that receives and verifies certificate requests before the CA issues them. The RA separates identity and registration eligibility verification from the signing operation using the CA's private key. In some models, the RA may approve requests; in other models, the RA provides verification results for the CA or an authorized workflow to decide.

Depending on the certificate type and policy, the RA may need to verify:

- The identity of the enrolling individual, organization, device, or workload.
- The authority or representation rights of the requester.
- Control over the requested identifiers, such as a domain name or a resource identifier.
- The validity of the Certificate Signing Request (CSR), including the public key and permitted attributes.
- The intended certificate purpose and whether the request complies with issuance policy.
- The verification evidence collected, timestamp, verifier identity, and approval outcome.

An RA should not merely check that a form has been completely filled out. Evidence must match the risk level of the certificate. For example, a certificate for a domain name requires verifying domain control through an appropriate process; a certificate representing an organization may require verifying legal status and the representative's authority. A certificate for an internal device may rely on an organization-controlled device enrollment process.

### Separating the RA and CA

One benefit of separating the RA from the CA is reducing the number of people or systems with access to the CA signing key. The RA can inspect records and forward approved results to the CA over a protected channel. The CA issues only when the request meets criteria and carries valid approval evidence.

Role separation must be backed by practical controls:

- Identities and permissions of RA personnel must be authenticated and restricted to their duties.
- Approval decisions must be recorded and auditable.
- After approval, sensitive attributes in a request must not be modified without a corresponding re-approval step.
- The CA must verify the origin and integrity of requests approved by the RA.
- One person should not be able to self-create a request, self-approve it, and use the CA key if policy requires separation of duties.

In small systems, the RA and CA may be operated by the same organization or even integrated into the same service. Even then, verification steps, permissions, and audit logs must be clearly delineated to prevent an uncontrolled enrollment action from leading directly to certificate signing.

## Repository: PKI Data Distribution Point

The repository is the place that provides public data that PKI participants need to look up. Contents typically include CA certificates, intermediate certificates, end-entity certificates, Certificate Revocation Lists (CRLs), and policy documents or status access information.

A repository can help participants:

- Retrieve missing intermediate CA certificates to build a certification path.
- Look up a subject's public certificate when needed.
- Retrieve CRLs to determine which certificates within the CRL scope have been revoked.
- Find information about certificate status access points or applicable policies.
- Retrieve CP/CPS documents and related operational information if published by the organization.

In X.509 certificates, Authority Information Access (AIA) may indicate where to fetch the issuing CA certificate or OCSP access point; CRL Distribution Points (CDP) may indicate where to fetch the CRL. These are resource locator hints, not proof that downloaded data is automatically trustworthy. The relying party must still verify the signature, chain, applicability scope, and policy of the received data.

### A Repository Is Not a Trust Anchor

A repository primarily addresses availability and data distribution. An attacker can replace, intercept, or disrupt data transmitted through an unprotected repository. Signatures on certificates and CRLs allow the relying party to verify integrity and issuing origin; configuring a trust anchor through a trusted administrative channel is what establishes the starting point of the trust path.

Therefore, it is necessary to distinguish:

| Component | Function | What Cannot Be Inferred |
|---|---|---|
| Relying party's trust store | Holds configured, accepted trust anchors | Does not prove every certificate in the repository is valid |
| Repository | Distributes certificates and status data | Does not itself decide which CA is trusted |
| CA signature on certificate | Attests certificate content under the CA's signing key | Does not itself prove the certificate is still valid or fits the intended purpose |
| CRL/OCSP | Provides revocation status information | Does not replace path, identity, and usage authorization checks |

The repository requires availability, integrity, and appropriate update procedures. If an outdated CRL is not replaced on time, relying parties may lack the latest status information. If the repository experiences an outage, revocation checking policy must clearly define behavior when status sources are unreachable.

## Relying Party: The Entity That Decides Whether to Trust

The relying party is the user, device, service, or system that relies on a certificate to make a decision. In a TLS connection, the client is typically the relying party for the server certificate; when using mTLS, the server is also a relying party for the client certificate. A document-signing or signature-verification application can also be a relying party.

The relying party does more than check the CA signature. A verification workflow typically includes:

1. **Building the certificate path:** finding a chain from the end-entity certificate through intermediate CAs to an accepted trust anchor.
2. **Verifying signatures and constraints:** checking each level's signature, Basic Constraints, CA limits, and path constraints.
3. **Checking validity period:** determining that the certificate is already effective and not yet expired at the evaluation time.
4. **Checking identity:** matching the name or identifier in the SAN against the subject expected by the relying party.
5. **Checking purpose:** verifying Key Usage, EKU, certificate policies, and usage context.
6. **Checking status:** evaluating revocation information according to policy, such as CRL or OCSP.
7. **Applying local policy:** deciding which CAs, certificate types, algorithms, key strengths, and identities are accepted.
8. **Mapping and authorization:** if the certificate is used for authentication, mapping the identity to a principal and checking permissions for the specific action.

Having a valid signature chain on a certificate is not enough to accept it in every context. A certificate may be validly issued yet not intended for server authentication, its SAN name may not match the service being accessed, or the certificate may have been revoked. The relying party must validate against the specific purpose rather than merely checking "whether a CA signed the certificate."

### CRL and OCSP in the Relying Party's Decision

A CRL is a list signed by a CA or an authorized CRL issuer containing serial numbers of revoked certificates within a defined scope. The relying party downloads the CRL and verifies its signature, the issuer's authority, freshness/update window, and applicability scope before using information from the list. CRLs can be large and are not always updated instantaneously.

OCSP (Online Certificate Status Protocol) allows querying the status of a specific certificate. An OCSP responder returns a status such as `good`, `revoked`, or `unknown`, along with timestamp information and a response signature. The relying party must verify the responder's signature and authority, validity window, and whether the response applies to the certificate under evaluation. A `good` response only states that the responder does not report the certificate as revoked according to the data and policy it knows; it does not replace certificate verification or prove the identity is correct.

Policy for when CRL or OCSP is unreachable must be defined in advance. Accepting when status cannot be checked (soft fail) can improve availability but increases the risk of accepting a revoked certificate. Rejecting when status cannot be checked (hard fail) reduces that risk but can cause outages if status infrastructure fails. The choice must be based on threat model, transaction type, and availability requirements.

## Coordination Flow Across Roles

A typical certificate lifecycle workflow can be described as follows:

```mermaid
sequenceDiagram
    participant A as Subscriber
    participant R as RA
    participant C as CA
    participant P as Repository
    participant V as Relying party
    A->>R: Submit request and identity evidence
    R->>R: Verify identity, eligibility, and attributes
    R-->>C: Forward approved request
    C->>C: Verify approval and issuance policy
    C->>C: Sign and issue certificate
    C-->>A: Return certificate to subscriber
    C-->>P: Publish certificate and related info
    V->>P: Fetch intermediate CA or status when needed
    P-->>V: Return published data
    V->>V: Verify path, identity, purpose, and status
    V-->>V: Accept or reject per policy
```

The diagram illustrates logical responsibilities; in practice, steps may be automated, combined, or distributed across multiple systems. The subscriber may generate its own key pair and submit a CSR containing the public key, while the private key remains under the subscriber's control. Some workflows may generate keys in a controlled environment on the subscriber's behalf, but require clear policies for private key protection and handover.

The CA may publish certificates and status data directly or through another service. The relying party may retrieve intermediate certificates from the repository, cache data, or use already available information. Regardless of how data travels, the trust decision still belongs to the relying party and relies on the trust anchors and policies it has configured.

## Certification Policy and Operational Responsibilities

A Certificate Policy (CP) describes the requirements and conditions that a certificate type or PKI domain commits to enforcing. A Certification Practice Statement (CPS) describes how the CA implements those requirements in practice. A CP/CPS may cover:

- Identity and enrollment eligibility verification procedures.
- Conditions for issuance, renewal, suspension, and revocation.
- Requirements for key generation, storage, backup, and usage.
- Personnel controls, separation of duties, and approvals.
- Auditing, logging, incident response, and operational recovery.
- Certificate lifetimes, algorithms, and intended usage.
- Mechanisms for publishing certificates, CRLs, OCSP, and incident notifications.

CP/CPS helps relying parties and stakeholders understand the assurance level a CA claims to provide. However, the existence of a policy document does not by itself prove the CA is executing it properly. Audits, operational evidence, change management, and violation enforcement mechanisms are required.

## Separation of Responsibilities and Risks to Consider

| Risk | Affected Role or Boundary | Typical Control Measures |
|---|---|---|
| Issuing a certificate to the wrong subject | RA and CA | Independent identity verification, request authorization checks, approvals, and evidence retention |
| Misuse of CA signing key | CA | Key protection, separation of duties, access control, monitoring, and incident response procedures |
| Modifying attributes after approval | RA to CA | Binding approval to the full request content, verifying integrity during handoff |
| Distributing stale certificates or CRLs | Repository | Tracking issuance timestamps, validity windows, update monitoring, and caching |
| Replacing data at the repository | Repository and relying party | Verifying signatures, issuer, scope, and trust anchor; protecting distribution channels |
| Overly broad trusted CA configuration | Relying party | Restricting accepted trust anchors, EKUs, SANs, policies, and domain namespaces |
| Failing to check revocation | Relying party | Clearly defining CRL/OCSP rules, soft fail/hard fail behavior, and monitoring status sources |
| Incorrectly mapping identity to permissions | Relying party and application | Explicit principal mapping, separate per-resource and per-action authorization |

Separation of duties is not just dividing users into multiple groups. Steps must have technical boundaries and auditable evidence: which request was approved, who approved it, what content was signed, which key was used, and which certificates were published or revoked.

## Example of Evaluating a Trust Decision

Suppose an internal service receives a connection from a workload. The workload presents a client certificate. The relying party should not merely ask "does the certificate have a valid signature?" but walk through questions by role:

1. Which CA issued the certificate, and is that CA within the trust domain accepted by this service?
2. Did the RA or equivalent workflow verify the workload's eligibility to enroll that identifier?
3. Does the certificate have a valid chain, remain within its validity period, match the client authentication purpose, and pass revocation checks per policy?
4. Does the SAN or specified identifier match the workload expected by the service?
5. Did the workload prove possession of the corresponding private key?
6. Does the authenticated principal have permission to perform the requested action?

The repository can supply intermediate CAs and revocation information, but it cannot answer questions about the workload's permissions. The CA attests keys and identifiers per issuance policy, but it does not decide business permissions on individual APIs. The application or authorization layer is responsible for the final access decision.

## PKI Testing and Review Criteria

When evaluating a PKI or a certificate integration, verify at least the following:

1. Are the responsibilities of the CA, RA, repository, and relying party clearly defined?
2. Can a request be traced from verification evidence and approval through to the signed certificate?
3. How is the CA private key protected and how is issuance authority separated?
4. Through what process are trust anchors distributed and changed? Can the relying party accept unexpected CAs?
5. Does the repository provide the correct intermediate certificates and latest status data per policy?
6. Does the relying party verify chain, validity period, SAN, EKU, algorithms, policies, and revocation status?
7. When CRL/OCSP is unreachable, does the system handle it according to the approved soft fail or hard fail policy?
8. Are valid certificates with the wrong identity or wrong purpose rejected?
9. Is successful authentication decoupled from authorization decisions?
10. Are there procedures for revocation, key replacement, certificate rotation, and incident response if a CA or private key is compromised?

Testing should cover valid certificates, expired certificates, wrong SANs, wrong EKUs, missing intermediate CAs, untrusted CAs, revoked certificates, stale status data, and scenarios where the repository is unreachable. Confirm that the system rejects appropriately, logs enough information for investigation, and does not automatically downgrade policy when a PKI component fails.

## Conclusion

The CA is responsible for issuing and signing certificates; the RA verifies identity and enrollment eligibility; the repository distributes certificates and status information; the relying party builds the trust path, checks identity, purpose, and status, and decides whether to rely on the certificate. A robust PKI clearly defines responsibilities, protects CA keys, binds approvals to signed content, maintains published data, and lets relying parties enforce their own policies. A downloaded certificate or one with a valid signature is only one part of a trust decision; identity, usage context, and access permissions must still be verified separately.

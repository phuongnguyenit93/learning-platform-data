# Identity Proofing and Certificate Enrollment Authorization

Before a CA issues a certificate, the system must determine who or what entity the certificate will represent, whether the requester is authorized to enroll on behalf of that subject, and whether the requested identifiers have appropriate supporting evidence. This work is known as identity proofing and enrollment authorization.

These two questions are related but not identical. A person may prove their personal identity yet lack authority to request a certificate representing the organization. An administrator may have authority to enroll devices within the organization yet still must prove that a specific device falls within management scope. If either step is skipped, a CA may issue a certificate with a valid signature that binds the wrong key to the wrong subject or grants a certificate to an unauthorized party.

This lesson presents identity proofing and certificate issuance principles at a general security level, independent of programming languages, libraries, operating systems, or deployment platforms.

## Distinguishing Identity, Enrollment Authority, and Usage Permissions

The certificate issuance process needs to distinguish at least three types of decisions:

| Decision | Question to Answer | Example |
|---|---|---|
| Identity proofing | Who is the subject really? | The applicant is a verified employee; the device has a registered asset identifier |
| Enrollment authorization | Is the requesting person or system permitted to request a certificate for this subject and identifier? | A device administrator is permitted to enroll certificates for a group of devices in their unit |
| Post-authentication authorization | What is the certificate-holding subject permitted to do in the receiving service? | The workload is authenticated but is only permitted to call a specific set of APIs |

Identity proofing forms the basis for associating an identifier with evidence. Enrollment authorization controls who can ask the CA to create that binding. Post-authentication authorization is the decision made by the relying party when the certificate is used. Passing enrollment should not be treated as permanent access permission to every service.

## Accurately Defining the Subject and Identifiers to Certify

Before collecting evidence, the certificate issuance policy must define what kind of entity the subject is and which identifiers will be placed in the certificate. Depending on the purpose, the subject may be:

- **Individual:** a user, employee, contractor, or representative.
- **Organization:** a legal entity, unit, department, or organizational representative role.
- **Domain name or service:** a DNS name, service address, or service identifier.
- **Device:** a computer, network device, industrial device, or specialized appliance.
- **Workload:** a service, process, system component, or machine identity in an infrastructure environment.

A single subject may have multiple identifiers, but not every identifier is automatically accepted. Policy must specify authoritative data sources, normalization rules, uniqueness scope, and relationships among identifiers. For instance, an individual's display name may change or collide; a DNS name may have multiple aliases; a device name may be reused after an old device is retired.

Identifiers recorded in a certificate must reflect its intended purpose. For server authentication, relying parties typically check DNS names or IP addresses in SAN. For client or workload authentication, an organization may use a URI or a SAN identifier following a published convention. A mutable name field should not be used as the sole basis for identity and access rights.

## Identity Proofing by Subject Type

No single type of evidence fits every entity. Verification rigor and methods must be based on the risk if a certificate is misissued.

| Subject | Evidence That May Be Required | Points to Verify |
|---|---|---|
| Individual | Identity documents, HR records, or authoritative identity sources | Document belongs to the right person, is valid, and is checked against a trusted source |
| Organization | Legal records, organizational registration data, representation evidence | Organization exists, legal name is accurate, and representative has authority |
| Domain name | Challenge proving domain control or equivalent verification process | Requester controls the exact domain and requested name scope |
| Device | Asset records, enrollment code, device attestation, or handover process | Device belongs to the organization, has valid management status, and has not been replaced |
| Workload/service | Deployment records, service catalog, ownership relationship, and evidence from management environment | Workload exists, belongs to the right environment, and requester has authority to represent it |

Evidence is only valuable when its issuing source, scope, and timestamp are verified. A file self-uploaded by the requester does not automatically prove its contents are accurate. Whenever possible, the RA should verify directly against an authoritative source or use a proof-of-control challenge that is difficult for third parties to spoof.

### Proofing Individuals and Organizations

For individuals, the process may verify identity through a trusted source, cross-check dossier information against enrollment details, and verify the submitter has the right to execute the transaction. For certificates representing an organization, additional verification is needed to confirm the named organization exists and the requester holds authority or authorization to represent it for that purpose.

Representation authority should not be inferred solely from an email address, a self-declared title, or the requester's ability to access an internal system. Such factors may serve as supporting signals, but must be corroborated against an appropriate authoritative source. When representation authority is constrained by time, department, or action, those limits must be enforced in the issuance decision.

### Verifying Domain Control

Server certificates typically require proving that the requester controls the DNS names included in SAN. A workflow may issue a unique challenge value and require the subscriber to place that value at a location modifiable only by whoever controls the domain or corresponding infrastructure, such as a DNS record or a designated resource.

The workflow must ensure the challenge:

- Is bound to the exact domain name and certificate type being requested.
- Has an unpredictable value, a limited lifetime, and is accepted only once.
- Is verified from an appropriate independent vantage point, avoiding trusting results self-reported by the requester.
- Does not allow evidence for one domain or enrollment attempt to prove control over another domain.
- Is refreshed upon expiration or when request contents change.

Control over a parent domain does not always mean the requester is entitled to certificates for all subdomains under every policy. Permitted name scope must be clearly defined, including wildcard handling and identifier limits. Control over a single web server or a single email account also does not necessarily prove control over the entire domain.

### Device and Workload Enrollment

For devices and workloads, identity is often tied to a lifecycle management process: creation, commissioning, ownership transfer, replacement, decommissioning, and deletion from the system. Asset tags or machine names may be reused; therefore, identifiers must be bound to management records with status and timestamps.

A device may prove key possession through a key generated in protected hardware or an organization-accepted attestation mechanism. However, evidence that a key was generated in hardware speaks only to the key or key-generation environment within the scope of that attestation mechanism; it does not automatically prove the device is under organizational management. The RA still needs to cross-check against the enrollment process and device management policy.

For ephemeral or autoscaling workloads, the workflow must clearly identify the authoritative source creating the workload, permitted identifiers, and how revocation occurs when the workload is deleted. If a service identity is shared across multiple workloads, the risk that one compromised component could impersonate the entire group must be evaluated.

## Checking Requester Authority

The requester is not necessarily the subject named in the certificate. An administrator may enroll a device on behalf of the organization; an automated system may submit requests for a workload; a representative may request a certificate for an organization. Therefore, the workflow must verify both the requester's identity and the requester's authority over the specific subject and identifiers.

Authorization policy should define:

1. Who is permitted to submit requests: individuals, operations teams, automated systems, or partner organizations.
2. Who is permitted to approve: managers, resource owners, RAs, or independent workflows.
3. Which subjects the requester may represent: individuals, organizations, domains, devices, or workloads.
4. Which certificate types and purposes may be requested: server, client, document signing, or other purposes.
5. Which identifiers and attributes may be requested: SAN, Subject, validity period, algorithms, or related constraints.
6. How delegation authority is time-bounded, revocable, and recorded.

Authority to submit a request does not imply authority to self-approve that request. For high-impact certificates, multi-party approval or separation between requester and approver may be needed. The system must also prevent the requester from modifying critical contents after approval has been granted.

## Role of the CSR and Proof of Key Possession

A Certificate Signing Request (CSR) typically contains a public key and attributes the requester proposes to include in the certificate. CSRs in standard formats carry a signature created with the private key corresponding to the public key in the request. Verifying the CSR signature proves that the creator of the request was able to use the private key at the time the request was generated.

However, a CSR signature does not verify the subject's real identity and does not prove the requester has authority to request every name or attribute written in the CSR. For instance, a requester can generate their own key pair and sign a CSR proposing a certificate for another organization's domain. The CSR signature will still verify, yet the request must be rejected lacking domain control evidence and corresponding enrollment authorization.

The RA/CA workflow needs to check separately:

- The CSR signature is valid and tied to the exact requested public key.
- Algorithm and key strength meet policy.
- Attributes in the CSR fall within what the requester is permitted to request.
- Subject and SAN are verified against identity and control evidence.
- Key Usage, EKU, validity period, and certificate type align with the intended purpose.
- Final contents signed by the CA match the approved contents exactly.

All attributes supplied by a requester should not be copied verbatim into the certificate by default. The CA must apply templates and issuance policies to include only permitted attributes, preventing the requester from self-assigning roles, service names, or special privileges.

## Binding Evidence to the Issued Certificate Contents

A major risk is collecting evidence for one set of contents while the CA signs a different set. For example, the RA approves the name `service-a.example`, but the request is altered to `admin.example` before CA issuance. If the workflow records only an "approved" status without binding that approval to the full request payload, the modification may go undetected.

To protect integrity between proofing and issuance:

- Record the version or cryptographic digest of the approved request contents.
- Bind the approval to the public key, Subject, SAN, purpose, validity period, and sensitive attributes.
- Re-verify integrity and authority before the CA signs.
- Reject or require re-approval if contents change after verification.
- Retain evidence of the approver, timestamp, verification source, and outcome.

The CA bears ultimate responsibility for the contents of certificates signed by the CA key. RA approval does not eliminate the CA's responsibility to enforce issuance policy checks.

## Certificate Issuance Workflow from Request to Issuance

A certificate issuance flow can be organized into the following steps:

```mermaid
flowchart TD
    A[Receive request and target identifier] --> B[Authenticate requester]
    B --> C[Check representation authority and request scope]
    C --> D[Proof subject identity and identifier control]
    D --> E[Validate CSR, public key, and attributes]
    E --> F[Approve request contents]
    F --> G[CA re-checks policy and integrity]
    G --> H[Sign and issue certificate]
    H --> I[Distribute, publish, and log]
    I --> J[Monitor, renew, or revoke]
```

Steps may be automated or combined based on risk level, but core decisions must not be dropped. For low-risk requests, certain checks may run automatically against authoritative data sources. For certificates with broad representation rights or high impact, additional approvals, independent verification, or manual review may be required.

### Example: Requesting a Certificate for a Service

An operations team requests a server certificate for `payments.example`. A sound workflow needs to verify:

1. The requester logs in with an authenticated identity belonging to a group permitted to request service certificates.
2. The system confirms that group is responsible for the payment service and is allowed to request the exact name `payments.example`.
3. Domain control proof is executed using a fresh challenge bound to the exact name and current request.
4. The CSR has a valid signature; public key, algorithm, and attributes comply with policy.
5. The RA approves specific contents including identifiers, purpose, validity period, and public key.
6. The CA verifies the approval and signs the exact approved contents.
7. The certificate is distributed to the subject and published per policy; logs record request source and result.

If the requester merely controls an Internet-reachable server without proving domain control, or the operations team is unauthorized for the payment service, the request must be rejected even if the CSR signature is valid.

## Certificate Issuance Policy and Assurance Levels

A certificate issuance policy needs to describe acceptable subject types, evidence types, verification methods, requester permissions, certificate purposes, and approval conditions. The assurance level of the workflow must be commensurate with the consequences of misissuance.

Elements to define include:

- Subject types and authoritative data sources for each type.
- Required verification rigor, including in-person checks, independent source corroboration, or device attestation.
- Conditions under which a requester may represent a subject and limits on requester authority.
- Identifiers permitted in Subject and SAN; rules for wildcards, aliases, and subdomains.
- Permitted algorithms, key strengths, Key Usage, EKU, and validity periods.
- Approval stages, separation of duties requirements, and cases requiring enhanced verification.
- Evidence and logs to retain, retention periods, and record access permissions.
- Conditions for rejection, appeals, remediation, renewal, replacement, and revocation.

The same lightweight workflow should not be used for every certificate type. A certificate for a narrow-scope testing service may follow a different workflow than a certificate representing a CA, an administrative system, or a service accessing sensitive data. Assurance levels must be clearly documented so relying parties know what type of evidence they are relying upon.

## Renewal, Changes, and Revocation

Proofing does not necessarily end at initial issuance. Identity, representation authority, and resource control can change over time. When renewing or reissuing, the system must determine which evidence remains valid and which evidence must be re-verified.

| Event | Checks to Consider |
|---|---|
| Certificate renewal | Are subject identity and requester authority still valid; is a new key required; have identifiers or purpose changed? |
| SAN or Subject change | Re-verify control and request authority for every new identifier; re-approve contents |
| Device or service owner change | Revoke or replace old certificate; verify new owner and management authority |
| Employee departure or role change | Revoke requester authority and evaluate certificates issued under that representation authority |
| Workload deletion or replacement | Retire old identity, revoke when needed, and enroll new identifier per policy |
| Fraud or invalid evidence detected | Suspend/revoke affected certificates, preserve logs, and investigate scope of impact |

A certificate still within its validity period does not necessarily reflect the current state of the subject. If domain control transfers to another organization, the former administrator should not continue using the certificate merely because it has not expired. Policy must define which events trigger revocation and how relying parties are notified.

## Protecting Data and Proofing Records

Proofing dossiers may contain personal data, legal documents, device information, or resource control evidence. Collect only what is strictly necessary, restrict access, and protect data during transmission, storage, and deletion.

Audit logs should capture essential details such as:

- Request ID and certificate type.
- Identities of the requester, intended subject, and approver.
- Requested identifiers and intended purpose.
- Evidence type, verification source, timestamp, and outcome.
- Digest/trace of approved contents and issued certificate contents.
- Decisions to approve, reject, request additional information, or revoke, along with rationale.

Authentication secrets, private keys, or unnecessary sensitive data should not be written into logs. Evidence may be stored as references, verification results, or audit trails rather than duplicating entire sensitive documents. Retention periods must meet audit requirements and applicable data protection obligations.

## Common Proofing and Issuance Mistakes

| Mistake | Consequence | Control Measure |
|---|---|---|
| Verifying only the requester, not the subject | Valid submitter can request certificates for entities outside their management | Separately verify requester, subject, and representation relationship |
| Verifying only the subject, not checking the requester | Unauthorized person can enroll certificates on the subject's behalf | Check role, scope, and delegation validity period |
| Treating CSR signature as identity proof | Anyone holding a key can request someone else's name | Separate proof of possession from identity proofing and authorization |
| Trusting CSR attributes without filtering | Requester can self-assign unauthorized names or purposes | Apply issuance templates and allowlists of permitted attributes |
| Approving status instead of contents | Request can be altered after RA approval | Bind approval to all critical attributes |
| Using expired or reused evidence | Stale authority can be used to issue new certificates | Fresh challenges, lifetimes, and single-use controls |
| Not re-checking on renewal | Certificate continues representing changed identity or authority | Define re-proofing conditions by event and risk level |
| Retaining overly broad or unprotected records | Exposure of personal data and enrollment evidence | Data minimization, access control, and retention limits |
| Lacking revocation workflow when authority changes | Certificate remains accepted after subject loses authority | Connect HR/asset management to revocation and notification workflows |

## Testing and Review Criteria

When reviewing a certificate enrollment workflow, test both valid cases and cases that must be rejected:

1. Validly verified subject and requester authorized within assigned scope.
2. Authenticated requester lacking authority to represent the subject is rejected.
3. Valid subject identity but invalid domain or resource control evidence is rejected.
4. CSR with valid signature containing out-of-scope SAN or attributes is rejected or requires correction and re-approval.
5. Invalid CSR signature, non-compliant key, or mismatched certificate purpose is rejected.
6. Expired, already-used, or cross-request verification challenges are not accepted.
7. Content modification after approval invalidates the prior approval.
8. Approver cannot self-grant authority exceeding their own role.
9. Renewal after changes to requester authority, owner, or identifiers performs required re-proofing.
10. Logs are sufficient to trace who requested, who verified, who approved, and what contents the CA signed without exposing secrets.

A sound workflow must be able to explain why a request was approved or rejected. Outcomes must not depend on an operator remembering an undocumented exception. Exceptions require a clear owner, rationale, scope, expiration, and explicit approval.

## Conclusion

Identity proofing determines who the certificate will represent; enrollment authorization determines who is permitted to request a certificate for a specific subject and identifier; and post-authentication authorization decides what the certificate may be used to do. A signed CSR proves only the ability to use a private key, not identity or authority. A trustworthy certificate issuance workflow must verify evidence by subject type, bind approval to the exact signed contents, protect records, and re-evaluate when authority or identifiers change. These principles apply to individuals, organizations, domains, devices, and workloads across every platform.

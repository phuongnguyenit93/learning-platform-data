# Identifying Owner, Purpose, and Identity Verification Source Before Issuance

A digital certificate binds a public key to the identity or attributes of a subject. A CA signature signifies that the CA issued the certificate under its policy; it does not automatically prove every piece of information in the certificate request is accurate. If a CA fails to clearly establish the subject, accountable party, intended purpose, and identity verification source, a technically valid certificate can still bind a key to the wrong person, wrong device, or wrong scope of authority.

Before issuing a certificate, an organization must answer four questions: **to whom or what is the certificate issued, who is accountable for that subject, what will the certificate be used for, and which source has authority to confirm the requested information?** This is the foundation of identity and issuance policy in PKI.

This lesson explains how to identify subjects and owners, classify purposes, evaluate identity verification sources, collect evidence, approve requests, and maintain accuracy throughout the certificate lifecycle. The principles apply to individuals, organizations, devices, and services, independent of programming languages and deployment platforms.

## 1. Distinguishing Subject, Owner, Requester, and Approver

A certificate request may involve multiple roles. They should not be collapsed into a single "owner" field because each role answers a different question.

| Role | Responsibility | Example |
|---|---|---|
| Subject | Identity or entity that the certificate represents | Employee, server, device, service |
| Business owner | Accountable for business need and operational validity | System manager or unit lead |
| Requester | Initiates the request and supplies details and evidence | Employee, device administrator, operations team |
| Identity verifier | Checks identity sources and evidence per procedure | HR department, asset management team, registration unit |
| Approver | Authorizes certificate issuance per authority | Service owner or authorized approver |
| CA / RA | Unit or function receiving, verifying, and issuing per policy | Registration Authority and Certification Authority |
| Relying party | Uses the certificate to verify identity or attributes | Applications, partners, authentication systems |

**The subject is not necessarily the requester.** An administrator may request a certificate for a server, yet the subject in the certificate is that server. A service provider may submit a request for an employee, yet that does not automatically prove the employee consented or is authorized to represent the organization.

**The business owner is not necessarily the subject.** A system manager may be accountable for a service's certificate, yet the certificate represents the service rather than the manager personally.

These roles may be combined by a few individuals in small environments, but authorities must still be clearly defined. For high-impact certificates, separate the requester, verifier, and approver to reduce the risk of self-approving erroneous or fraudulent requests.

## 2. Identifying Subject Type Before Collecting Evidence

Verification methods depend on the type of identity being certified. A workflow suitable for employees may not fit servers or legal entities.

| Subject Type | Information to Determine | Potentially Suitable Verification Sources |
|---|---|---|
| Individual | Legal or internal identity, relationship status, role, and representation authority | HR records, accepted identity documents, competent registration unit |
| Organization / legal entity | Legal name, registration ID, address or existence status, authorized representative | Official registries, legal filings, verified representative |
| Device | Asset tag, device type, managing unit, enrollment status, and key control | Asset management system, handover records, device enrollment workflow |
| Service / workload | Service name, owning unit, operational scope, environment, and accountable person | Service catalog, architecture records, business owner, change workflow |
| Server or endpoint | Identifier name, managing domain, connection purpose, and operations unit | Asset inventory, domain management, provisioning records, and control confirmation |

Identity must never be inferred solely from a mutable attribute such as a network address, display name, self-declared hostname, or unverified email address. Every attribute requires an authoritative source compliant with policy.

### Legal Identity and Internal Identity

One person may have a legal identity, an employee ID, a login account, and a business role. These identifiers may be linked, yet they are not synonymous.

For example, a certificate for internal employees may use the employee ID as the primary identifier in governance systems, while the legal name resides in HR records. If the certificate is used outside the organization, policy may require another identifier format and a higher level of verification.

Organizations must specify which identifiers go into certificates, which remain stored only in management systems, and how updates occur when names, roles, or employment relationships change.

## 3. Identifying the Owner and Certificate Request Authority

Before verifying evidence, determine which person or unit has authority to request a certificate for that subject. This is especially important for device, server, and service certificates because the requester is often an administrator or provider acting on the subject's behalf.

An ownership identification process should clarify:

1. Which unit or individual does the subject belong to?
2. Who holds business accountability for certificate usage?
3. Is the requester authorized by the owner?
4. Who holds authority to confirm identity details?
5. Who holds authority to approve purpose, validity period, and usage scope?
6. Who receives renewal, revocation, or incident notifications?

For devices, the business owner may be the asset management unit. For services, it may be the service owner or operations lead. For individuals, the organization must establish the relationship between that person and the issuing organization.

One should not conclude that a requester has authority to represent a subject merely because they have access to a management system. Technical access and business authority are two distinct things.

## 4. Defining Intended Purpose Before Selecting Certificate Type

Intended purpose dictates which attributes and constraints belong in a certificate. A certificate for server authentication has different requirements from a document-signing or client-authentication certificate.

Common purposes include:

- **Server authentication:** enables connecting clients to verify the communicating endpoint or service.
- **Client authentication:** enables servers to verify devices, applications, or client components per policy.
- **User authentication:** binds a key to an individual under an appropriate user verification workflow.
- **Digital signing:** produces signatures to verify origin and integrity of data.
- **Encryption or data protection:** uses keys under defined cryptographic mechanisms and policies.
- **Code or software component signing:** attests release origin and integrity of software artifacts.
- **Service authentication:** represents a service or workload within a trust domain.

A certificate may carry multiple purposes under policy, but should not grant broader usage rights than actually needed. Key Usage and Extended Key Usage (EKU) fields enforce purpose constraints. Certificate Policies can indicate the applicable issuance policy. Verifiers must check these fields according to protocol and system rules.

For example, a request needing only client authentication should not automatically receive a certificate capable of document signing or server authentication without separate justification and approval.

### Technical Purpose and Business Purpose

Technical purpose describes how the key is used, such as client authentication or data signing. Business purpose explains why the subject needs the certificate, which systems depend on it, and the consequences if the certificate is misused.

A sound request needs both. "Need a certificate to connect" is insufficient without specifying where it connects, which service it belongs to, who is accountable, and what permissions will be granted based on the certificate.

## 5. Evaluating Identity Verification Sources

A verification source provides information or evidence to verify a subject. A trustworthy source must hold authority over the attribute being verified, stay current, and have appropriate controls.

No single source fits every subject type. For example:

- HR records can confirm an individual has active employment, but do not necessarily confirm that person controls a domain name.
- A corporate registry can confirm an organization exists and its legal name, but does not necessarily confirm a specific person has authority to request certificates on the organization's behalf.
- An asset management system can confirm a device is registered, provided data is current and cannot be arbitrarily altered by the requester themselves.
- Domain management records can assist in verifying name control, but do not independently prove trademark ownership or legal representation authority.

Evaluate a source against these criteria:

| Criterion | Question to Answer |
|---|---|
| Authority | Does the source have authority to confirm this exact attribute? |
| Independence | Is the source sufficiently independent from the requester? |
| Freshness | Is data updated when identities or privileges change? |
| Integrity | Can unauthorized edits or data tampering be detected? |
| Traceability | Are verifier identity, timestamp, and outcome recorded? |
| Scope | What does the source confirm and what does it not confirm? |
| Availability | When the source is unreachable, does the workflow halt or use an approved fallback source? |

### Do Not Infer Beyond the Source's Scope

A source may be trustworthy yet confirm only partial information. For instance, verifying control of an email address proves only that the requester can receive messages at that address at the time of check. It does not prove legal identity, employment status, or organizational representation authority.

Similarly, a domain-control challenge proves ability to control the domain via the challenge mechanism. It does not prove the subject is a specific legal entity or holds rights to use a trademark.

Verification results must state explicitly which attributes were confirmed, which source was used, and the limits of the conclusion.

## 6. Collecting and Checking Identity Evidence

Evidence must match the subject type, certificate purpose, and risk level. Workflows should predefine acceptable evidence types, inspection methods, and rejection conditions.

A workflow may include:

1. **Request intake:** record subject, requester, business owner, purpose, and desired certificate type.
2. **Authority check:** verify the requester has authority to represent the subject or holds delegation.
3. **Source cross-check:** verify subject attributes against authoritative sources, independent of self-declared input where needed.
4. **Control verification:** if the certificate contains domains, endpoints, or controllable identifiers, execute an appropriate challenge to prove control.
5. **Conflict resolution:** resolve mismatches in names, identifiers, status, or authority across sources.
6. **Outcome logging:** retain minimal evidence, source, verifier, timestamp, and conclusion.
7. **Approval:** route the request to the appropriate authority per policy.

A document uploaded by the requester or a self-declared identifier must not be treated as verified evidence. Authenticity, issuing source, and linkage between the evidence and the exact subject must be verified.

### Verification via Independent Channels

When risk requires it, verify through a channel independent of contact details supplied in the request. For example, do not use only the phone number written in the same request to call and confirm that request. Cross-check against pre-established records or contact pre-registered points of contact.

Independent channels reduce the risk that an attacker controls both the request and the confirmation channel. Verification rigor must match the consequences of misissuing a certificate.

## 7. Applying Risk-Based Verification Levels

Not every certificate requires the same verification rigor. Verification levels should reflect subject type, purpose, potential impact, and the trust scope the certificate opens.

| Risk Level | Example | Typical Controls Needed |
|---|---|---|
| Low | Test certificate in an isolated environment, representing no external identity | Owner confirmation, clear scope, short validity |
| Medium | Certificate for internal device or service handling non-sensitive data | Cross-check asset/service catalog, verify requester, and approve |
| High | User certificate accessing sensitive data or critical service certificate | Authoritative identity source, independent verification, separated approval, key controls, and periodic review |
| Very High | CA certificate, legally binding signing, or identities with special administrative privileges | Enhanced identity proofing, multi-party control, evidence retention, auditing, and high-grade key protection |

The table above is only a reference framework. Organizations must define risk levels and controls according to laws, industry standards, threat models, and real-world impact.

A key principle is that verification rigor must match **the assurance level relying parties will infer**. If a certificate grants very high privileges, weak verification sources or non-independent approvals create a trust gap.

## 8. From Verification Results to Certificate Attributes

After verification, the CA or registration function must decide which attributes belong in the certificate. Not every piece of dossier information should appear publicly.

Relevant fields may include:

- **Subject:** subject name or identifier per policy.
- **Subject Alternative Name (SAN):** additional identifiers such as DNS names, URIs, email addresses, or others by certificate type.
- **Key Usage:** permitted cryptographic operations.
- **Extended Key Usage:** permitted application or protocol usage purposes.
- **Certificate Policies:** reference to applicable issuance policy and assurance level.
- **Validity:** validity period aligned with risk and subject lifecycle.
- **Basic Constraints:** specifies CA role if issued to a CA.

Data must flow from verification results into the certificate under explicit rules. Fields submitted by the requester must never be copied unchecked into Subject or SAN. If domain names were verified, issue only names within the scope where control was proven and policy permits.

### Data Minimization

Certificates are typically distributed more widely than enrollment records. Therefore, place in the certificate only attributes needed by verifiers. Sensitive details like national ID numbers, home addresses, or internal codes should not be placed in certificates absent clear need and proper legal basis.

Detailed evidence can reside in the enrollment system with restricted access and defined retention limits. Public certificates should not become copies of personal dossiers.

## 9. Controlled Certificate Issuance Workflow

An overall workflow can be divided into decision gates. Each gate must have passing criteria, an accountable person, and retained evidence.

```mermaid
flowchart TD
    A[Receive certificate request] --> B[Identify subject and requester]
    B --> C{Authorized to request?}
    C -- No --> X[Reject and log rationale]
    C -- Yes --> D[Identify owner and purpose]
    D --> E[Select appropriate verification source]
    E --> F[Check evidence and proof of control]
    F --> G{Identity sufficiently trusted?}
    G -- No --> X
    G -- Yes --> H[Approve per risk level]
    H --> I{Approved?}
    I -- No --> X
    I -- Yes --> J[Apply profile and issue]
    J --> K[Notify, log, and monitor lifecycle]
```

These gates prevent a CA from issuing immediately upon receiving a syntactically valid request. A technically well-formed request may still lack an owner, valid purpose, or sufficient identity evidence.

### Separation of Duties

For critical certificates, separate functions:

- Requesters do not self-approve their own requests.
- Evidence verifiers do not unilaterally alter issuance profiles.
- CA operators issue only when conditions and approvals are recorded.
- Changes to policies, certificate templates, or CA permissions require a separate change management workflow.

Separation of duties lowers risks of insider fraud and operational errors. If a small organization cannot fully separate roles, compensating controls such as dual approval, post-issuance review, and tamper-resistant logs are needed.

## 10. Practical Examples by Subject Type

### 10.1. Issuing a Certificate to an Employee

An employee needs a certificate to authenticate to an internal service.

- Subject: individual with an employee ID.
- Requester: the employee or an authorized support team.
- Business owner: account management unit or direct manager per policy.
- Verification source: HR record with active status and appropriate identity verification workflow.
- Purpose: user authentication within a defined service scope.
- Approval: per identity management unit regulations.

If the employee leaves the organization, the HR source must reflect that status and workflows must block new issuance or revoke associated certificates. An unexpired certificate does not keep an employment relationship valid.

### 10.2. Issuing a Certificate to a Server

An operations team requests a server authentication certificate for an internal service.

- Subject: identified endpoint or service.
- Requester: operations administrator.
- Business owner: service owner.
- Verification source: service catalog, asset inventory, and identifier control proof mechanism.
- Purpose: server authentication within a defined communication scope.
- Approval: service owner and change management workflow.

If the requester holds server admin rights yet lacks authorization from the service owner, the request must still be held to verify authority.

### 10.3. Issuing a Certificate to a Device

An endpoint device is enrolled to connect to the organization's network or services.

- Subject: device with a registered identifier.
- Requester: provisioning unit or device enrollment system.
- Owner: asset management unit.
- Verification source: procurement, handover records, and device management system.
- Purpose: device authentication; does not automatically represent the person currently using it.
- Approval: per endpoint management policy.

If the device is lost or decommissioned, the owner must trigger certificate revocation and disable corresponding connectivity privileges.

### 10.4. Issuing a Certificate to an Organization

A legal entity needs a signing or authentication certificate for partner transactions.

- Subject: organization by legal name and accepted identifier.
- Requester: representative or authorized delegate.
- Verification source: corporate registry and documents proving representation authority.
- Purpose: signing or authentication per agreement.
- Approval: competent authority per organizational charter.

Confirming an organization exists does not automatically confirm the submitter has authority to represent the organization. Both layers must be checked.

## 11. Handling Identity Changes and Lifecycle Events

Information accurate at issuance can become stale. Certificates do not update automatically when a subject changes names, transfers units, loses privileges, or ceases to exist.

Organizations must define which events trigger re-evaluation, renewal, reissuance, or revocation:

| Event | Questions to Consider | Actions Potentially Needed |
|---|---|---|
| Individual changes name | Are identifiers in the certificate still accurate and policy-compliant? | Update records; reissue if certificate attributes change |
| Employee transfers units | Have purpose and access permissions changed? | Review owner, permissions, and profile |
| Employee leaves organization | Is the individual still permitted to use the certificate? | Lock account, revoke certificate, or disable per policy |
| Device changes owner or is decommissioned | Are old keys and identifiers still permitted? | Revoke, wipe key material per procedure, and re-enroll if needed |
| Service transfers owner | Who is currently accountable for name, keys, and operations? | Confirm new owner and re-evaluate requirements |
| Domain control expires | Does the subject still hold rights to use names in the certificate? | Revoke or replace certificate |
| Organization dissolves or changes legal name | Is the certified identity still accurate? | Verify new records and handle circulating certificates |
| Usage purpose changes | Are Key Usage/EKU and policies still appropriate? | Issue new certificate under the appropriate profile |

Renewal should never be merely extending the expiration date. If identity, owner, purpose, or verification source has changed, re-evaluation is required before renewal.

## 12. Verification Records, Data Protection, and Auditability

Issuance records must suffice to prove decisions followed policy. Yet retaining excessive personal data introduces its own risks.

A record may capture:

- Request ID and intake timestamp.
- Subject type, verified identifiers, and purpose.
- Requester, business owner, and approver.
- Verification source and confirmed source attributes.
- Evidence type, check outcome, and verification timestamp.
- Decision to issue, reject, or request additional information.
- Applied profile, policy, and certificate validity period.
- Post-issuance certificate identifier linked to the request record.

Do not store private keys, authentication secrets, or unnecessary excess data. Sensitive identity documents must be protected with least-privilege access, appropriate encryption at rest, retention limits, and deletion workflows. Audit logs should suffice to trace who performed each step without exposing confidential data.

If a verification source is unreachable, records must clearly note that the workflow halted or used an approved fallback source. Verification must never be marked successful merely because the system received no error response.

## 13. Common Mistakes During Certificate Issuance

| Mistake | Consequence | Control Needed |
|---|---|---|
| Using self-declared info as sole proof | Certificates may be issued to spoofed identities | Cross-check authoritative sources |
| Confusing requester with subject | Certificate represents the wrong person or device | Explicitly record roles and representation authority |
| Verifying organization without verifying representative | Unauthorized individuals may obtain certificates | Check standing and delegation |
| Issuing certificates without specific purpose | Broad usage scope and hard to govern | Require both business and technical purpose |
| Treating domain control as legal entity verification | False inference of ownership or representation | Explicitly state which attributes a challenge confirms |
| Issuing overly broad EKU or Key Usage | Certificates can be used beyond actual need | Apply minimal profile per purpose |
| Requester self-approval | Increases fraud and error risk | Separation of duties or compensating controls |
| Failing to review upon subject changes | Certificates carry stale information | Tie to lifecycle events |
| Retaining excessive dossiers | Increases personal data exposure risk | Minimize and bound retention periods |
| Auto-renewing without re-evaluation | Maintains certificates for invalid subjects | Re-verify status, owner, and purpose |

## 14. Issuance Policy Testing Matrix

A certificate issuance workflow must be tested for both valid cases and cases requiring rejection.

| Case | Setup | Expected Result |
|---|---|---|
| Valid subject and verification source | Info matches authoritative source, valid purpose, approved | Permitted to issue per profile |
| Unauthorized requester | No delegation or not in permitted role | Reject or require additional verification |
| Unauthoritative verification source | Uses info from a source lacking authority for target attribute | Do not mark verification successful |
| Conflicting information | Name or identifier differs across sources | Pause, investigate, and resolve discrepancy |
| Failed proof of name control | Subject requests identifier outside control scope | Do not issue that identifier |
| Unclear purpose | Service or action needing certificate is unspecified | Request clarification; do not pick profile arbitrarily |
| Profile exceeds need | EKU or Key Usage broader than approved purpose | Reject or narrow profile |
| Requester self-approval | Same role requests and approves against policy | Block or require compensating control |
| Terminated subject | Account, device, or legal entity no longer in valid status | Reject new issuance or process revocation |
| Verification source unavailable | Cannot query primary source and no approved fallback exists | Fail closed safely; do not skip verification |
| Record contains excess data | Collects data unnecessary for decision | Purge unnecessary data and review storage permissions |
| Renewal after role change | Subject or purpose changed since previous issuance | Re-verify and select appropriate profile |

Beyond issuance outcomes, verify traceability: do records show who requested, who verified, which source was used, who approved, and which profile was applied?

## 15. Pre-Issuance Checklist

Before forwarding a request to the CA for issuance, the accountable party should confirm:

1. Subject is clearly identified with the right identity type.
2. Requester holds request authority or valid delegation.
3. Business owner is identified.
4. Business and technical purposes are specifically described.
5. Verification sources hold authority for each attribute to be checked.
6. Evidence is verified with no unresolved conflicts.
7. Control over names or identifiers is proven where required.
8. Verification rigor matches risk and the trust level relying parties will depend upon.
9. Profile, Subject, SAN, Key Usage, EKU, and Certificate Policies align with purpose.
10. Approver holds authority and does not violate separation of duties.
11. Records and logs are retained only as necessary, protecting sensitive data.
12. Post-issuance owner, validity period, renewal, change, and revocation workflows exist.

If an essential condition is unmet, the request should be held or rejected per policy. Schedule pressure is never a reason to skip identity verification.

## Conclusion

Secure certificate issuance begins by accurately identifying the subject, owner, requester, and intended purpose. Every certified attribute must have a verification source commensurate with authority and risk level. Workflows must separate verification, approval, and issuance while recording sufficient audit evidence and protecting data.

A CA does not merely sign a syntactically valid request. The CA and registration function must ensure certified identities are substantiated, purposes are authorized, and certificate scope is appropriate. Only when these decisions are maintained across the entire lifecycle does a certificate become a meaningful trust basis for relying parties.

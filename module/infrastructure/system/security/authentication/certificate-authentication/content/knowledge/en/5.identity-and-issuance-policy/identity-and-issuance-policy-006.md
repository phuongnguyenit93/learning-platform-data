# Approval Workflows, Separation of Duties, and Audit Evidence

A digital certificate is trustworthy only when the issuance process can demonstrate three things: **the right subject was verified**, **the right authorized person approved**, and **the certificate was issued according to published policy**. A CA signature protects the certificate's contents, but does not by itself prove that the upstream process was executed properly. Therefore, a PKI requires approval workflows, separation of duties, and audit evidence across the entire certificate lifecycle.

This lesson explains how to organize certificate issuance governance for users, devices, servers, and services. The content focuses on information security and governance principles, independent of programming languages, operating systems, or deployment platforms.

After this lesson, you will be able to:

- Describe the steps from certificate request to approval, issuance, and evidence retention.
- Distinguish the responsibilities of the requester, verifier, approver, RA, CA, and auditor.
- Apply separation of duties, least privilege, and multi-level approval based on risk.
- Identify the evidence that must be retained to reconstruct a certificate issuance decision.
- Design controls for renewal, replacement, revocation, exceptions, and incidents.

## 1. Why Is an Approval Workflow Needed?

A certificate binds an identity or attributes to a public key. If a certificate is issued to the wrong person, wrong device, or wrong service, relying parties may trust the wrong identity. A weak issuance workflow can undermine the cryptographic checks that follow.

For example, a server certificate request may contain a domain name the requester does not own. A CSR with a valid signature shows only that the submitter can use the private key corresponding to the public key in the CSR; it does not prove the submitter has the right to request a certificate for the domain. Organizations must separately verify control or representation authority over the identity before approving.

An approval workflow helps answer:

1. Who requested the certificate and on whose behalf?
2. With what evidence was identity or representation authority verified?
3. Who confirmed the intended usage and requested attributes?
4. Who holds approval authority, who holds issuance authority, and are those roles separated?
5. Later on, can an auditor determine who did what, when, and based on what evidence?

## 2. Roles and Responsibilities

Job titles may vary across organizations. What matters is that responsibilities and authorities are clearly defined, preventing any single individual from self-requesting, self-verifying, self-approving, and self-issuing a sensitive certificate.

| Role | Primary Responsibility | Evidence or Output Produced |
|---|---|---|
| Subject or requester | Proposes certificate issuance, states purpose, scope, and identifying details | Request containing submitter identity, certificate type, purpose, and timestamp |
| Service/asset owner | Confirms business need and representation authority for a server, device, or service | Confirmation of ownership or management responsibility |
| Identity verifier/RA | Verifies identity, representation authority, and information in the request | Verification result, evidence source, and conclusion |
| Approver | Approves or rejects the request per policy and risk level | Decision, rationale, approver identity, and timestamp |
| CA operator | Executes issuance per approved request and CA policy | Issuance record, serial number, fingerprint, and issuing CA |
| PKI policy administrator | Defines certificate types, attributes, validity periods, and approval requirements | Version-controlled certificate policy and operating procedures |
| Key custodian | Protects CA keys or oversees key protection mechanisms per responsibility | Access control, usage, and key management records |
| Auditor | Independently evaluates policy compliance and completeness of evidence | Findings, conclusions, recommendations, and audit records |

The RA typically assists with identity or authority verification prior to CA issuance. In a small organization, one person may hold multiple operational roles, but role conflicts must be identified and mitigated with compensating controls. For high-impact operations, an approver independent of both the requester and the person directly issuing the certificate should be required.

## 3. Separation of Duties and Least Privilege

Separation of duties reduces the risk that a single individual can abuse privileges or conceal errors. Least privilege restricts each role to the actions necessary for its job.

Principles to apply:

- A requester must not self-approve their own request.
- An identity verifier must not unilaterally modify CA policies.
- A CA operator issues only against a valid approved request; they do not decide identities or purposes outside their authority.
- A CA key administrator should not simultaneously hold arbitrary authority to create and approve certificate requests for any subject.
- Auditors need read access to required records without permission to alter requests, decisions, or logs being audited.
- Special access permissions must have a justification, expiration, and periodic review.

For high-impact certificates, such as CA certificates, critical system certificates, or certificates with special authentication privileges, two-person control or multi-level approval may be applied. One person initiates the action; another independently confirms before the action takes effect.

### Reference Responsibility Matrix

| Task | Requester | RA/Verifier | Approver | CA Operator | Auditor |
|---|---|---|---|---|---|
| Create request | Executes | No | No | No | Read when needed |
| Verify identity/representation authority | Provides evidence | Executes | Reviews result | Does not substitute | Samples/inspects |
| Approve issuance | Does not self-approve | Recommends result | Decides | No | Independent check |
| Issue certificate | No | Forwards valid request | Does not issue | Executes | Cross-checks records |
| Emergency revocation | Reports or requests | Verifies event per workflow | Approves per urgency level | Executes per authority | Post-event review |

This matrix is a design example, not a mandatory job-title structure. Organizations should adapt it based on size, sensitivity, and ability to separate roles; if full separation is infeasible, independent approval or post-issuance review is required.

## 4. End-to-End Certificate Issuance Workflow

A workflow can be divided into the following steps. Steps may be automated or executed manually, but evidence of decisions and accountability must be recorded consistently.

### Step 1: Identify Certificate Type and Applicable Policy

Before accepting a request, determine whether the certificate is for a user, device, server, or service. Each type has different verification rules. Policy must specify:

- Which identifiers are permitted in Subject or SAN.
- Accepted usage purposes and Key Usage/EKU.
- Maximum validity period and private key protection requirements.
- Required evidence to verify identity or representation authority.
- Approval level, authorized approvers, and additional control requirements.

### Step 2: Submit Request

The request must record the submitter, represented subject, certificate type, purpose, proposed identifiers, desired validity, and responsible contact details. If a CSR is included, the request should reference the CSR or public key fingerprint without placing private keys into the record.

### Step 3: Verify Identity and Representation Authority

The verifier checks whether the subject is real and whether the requester has authority to act on the subject's behalf. Evidence depends on certificate type:

- **User:** account identifier, relationship with the organization, and account status.
- **Device:** asset tag, enrollment record, ownership, and device management status.
- **Server:** domain control or authority to manage the requested service name.
- **Service:** workload owner, deployment scope, and organization-approved service identifier.

One must not rely solely on a display name or the requester's assertion. Evidence source, verification method, result, and operator must be logged.

### Step 4: Validate Key and Request Contents

Validate the public key, algorithm, parameters, and CSR signature if present. A CSR signature can prove the ability to use the corresponding private key at the time the request was created, but does not replace identity verification or authority over domains, accounts, devices, or services.

Cross-check requested attributes against policy: Subject/SAN, Key Usage, EKU, validity period, constraints, and intended CA. Requests with attributes exceeding permitted scope must be rejected or returned for correction.

### Step 5: Approval

The competent authority reviews verification evidence, purpose, blast radius, and risk level. The decision must clearly state approval, rejection, or request for additional information. For sensitive cases, a second independent approval is required.

### Step 6: Issuance and Distribution

The CA operator issues the certificate strictly according to the approved request. Post-issuance, records must link the request, decision, certificate, issuing CA, serial number, fingerprint, and validity period. The certificate is distributed to the subject via an appropriate channel; private keys must never be sent alongside or written into audit records.

### Step 7: Confirmation and Record Retention

Confirm the certificate was received and used by the right subject, if required by workflow. Retain records per retention policy, restrict read permissions, and protect integrity. Records must suffice to reconstruct the decision later without containing cryptographic secrets.

## 5. Evidence Required in Issuance Records

Audit evidence is data allowing others to verify that an action occurred, who performed it, and the basis for the decision. Records need more than just an "issued" outcome; there must be a link among the request, verification, approval, and actual certificate.

| Evidence Group | Information to Record | Purpose |
|---|---|---|
| Request | Request ID, submitter, timestamp, certificate type, purpose | Identify source and scope of request |
| Identity | Subject, verified identifiers, evidence source, result | Prove the subject was checked |
| Authority | Asset/service owner, representative, approval basis | Prove requester held authority |
| Public key | Algorithm, required parameters, public key fingerprint, or CSR reference | Link request to the certified key |
| Policy check | Certificate type, SAN, Key Usage/EKU, validity, and comparison result | Prove request complied with policy |
| Decision | Approval/rejection, approver, timestamp, rationale, and approval level | Trace decision accountability |
| Issuance | CA/issuer, serial number, certificate fingerprint, validity, issuance timestamp | Pinpoint the exact certificate issued |
| Operations | Renewal, replacement, revocation, incidents, and rationale | Track lifecycle and status changes |

Records should use unique identifiers to link steps. For instance, the request ID is referenced in the verification record, approval decision, and issuance record. During an audit, one can trace backward from a specific certificate to the request and evidence that led to the issuance decision.

### Data That Must Not Be Placed in Audit Records

- Private keys or copies of private keys.
- Passwords, secret codes, recovery codes, or credentials that could be used to access systems.
- Sensitive content unnecessary to substantiate the decision.
- Challenge data or session secrets if storage is not permitted by protocol and policy.

Certificate fingerprints, public keys, or CSR references may be recorded to identify objects. Private key contents are never needed to prove issuance took place.

## 6. Protecting Log Integrity and Traceability

A record is useful only if it can be trusted not to have been tampered with and is retained long enough to support investigations or audits. Organizations should consider:

- Recording timestamps from a trusted synchronized source and storing time zone or standardized time format.
- Binding each event to an individual identity or executing role; avoiding unattributable shared accounts.
- Restricting permissions to create, read, modify, and delete logs by role.
- Protecting logs against unauthorized modification/deletion via access controls, append-only storage, signatures, integrity checksums, or equivalent mechanisms.
- Backing up and testing record restoration capabilities.
- Setting retention periods based on legal, contractual, internal policy, and investigative needs.
- Monitoring anomalous events such as off-hours issuance, bulk requests, sensitive attribute changes, or repeated failed approvals.

Audit logs must not become a secret store. Protecting log integrity and protecting private key confidentiality are two separate requirements; separate controls are needed for each data type.

## 7. Approval by Subject Type and Risk Level

Not every certificate needs the same approval level. Classification can be based on the impact of identity spoofing, privilege scope enabled by the certificate, and recoverability during an incident.

| Request Type | Core Verification Evidence | Reference Approval Control |
|---|---|---|
| Standard user certificate | Account identity, HR status, request authority | Independent verification and approval per manager role or policy |
| Privileged user certificate | Identity, business justification, usage scope, and key protection | Multi-level approval, shorter validity where appropriate, periodic review |
| Device certificate | Asset record, device enrollment, management status | Confirmation from asset owner or device management unit |
| Server certificate | Domain control or service management authority | Independent identifier verification and service owner approval |
| Service certificate | Workload identity, owner, communication scope | Service owner approval and privilege scope check |
| CA or intermediate CA certificate | Issuance authority, scope, key protection plan | Multi-person control, executive/senior approval, and dedicated audit |

The tiers above are design suggestions. Concrete policies must rely on identity assurance levels, trust scope, and consequences of misissuance. Requests must not be auto-approved simply because they originate from an internal system or account.

## 8. Renewal, Replacement, and Revocation Also Require Control

Approval does not end at initial issuance. Every significant change in a certificate's lifecycle requires justification and corresponding evidence.

### Renewal

Renewal may be streamlined when identity, representation authority, and purpose have not changed. However, subject status, ownership, and ongoing business need must still be re-verified at appropriate intervals. Certificates must not be renewed indefinitely merely because the prior certificate was valid.

### Replacement or Reissuance

When rotating keys, changing identifiers, transferring ownership, or altering purpose, determine whether this constitutes a new request or a controlled change. Records must link the old and new certificates, replacement rationale, approval decision, and status of the old certificate.

### Revocation

Revocation may be requested when a private key is compromised, a device is lost, an account is locked, a subject leaves the organization, a service is decommissioned, or a certificate was misissued. The workflow must define:

- Who is authorized to request revocation and what evidence is required.
- Who can approve or execute emergency revocation.
- How certificate status is updated and communicated to relevant parties.
- How rationale, timestamp, executor, and outcome are logged.
- How to handle situations where status publication mechanisms or issuance systems are temporarily unavailable.

For ongoing key compromise or impersonation threats, an emergency workflow may allow rapid action before completing standard review. Nevertheless, rationale, decision-maker, scope of impact, and an independent post-action review within a defined timeframe must be recorded.

## 9. Exceptions and Emergency Situations

Exceptions may be necessary when a critical service must recover quickly or standard evidence temporarily cannot be collected. Exceptions must never become a default path to bypass controls.

An exception request should clearly record:

1. Which control cannot be met and why.
2. Affected resources, subjects, and duration.
3. Resulting risks and compensating controls.
4. Requester, independent approver, and expiration time.
5. Conditions to close the exception and follow-up post-audit evidence required.

Indefinite exceptions or requester self-approval must not be permitted. If identity or representation authority cannot be verified at the minimum required level, issuance must be rejected and routed to an appropriate identity recovery workflow.

## 10. Auditing and Continuous Monitoring

PKI audits evaluate both policy design and execution against actual records. An audit may inspect a sample of issued certificates, cross-check requests against decisions, and verify certificates were issued with the exact approved contents.

Common audit questions:

- Was any certificate issued without a corresponding request or approval decision?
- Did the approver hold sufficient authority and remain independent from the requester?
- Do identifiers and purposes in the certificate match approved contents?
- Is there evidence that the RA or verifier properly executed verification steps?
- Are expired, revoked, or inactive-subject certificates handled properly?
- Are CA operator, key administration, and approval privileges reviewed periodically?
- Are logs complete, retrievable, and protected against unauthorized modification?
- Do exceptions have expiration dates, accountable owners, and timely closure?

Continuous monitoring helps detect drift between audit cycles. Alerts can trigger on issuance exceeding quotas, unapproved policy changes, anomalous privileged account usage, or certificates appearing with non-standard attributes.

## 11. Example: Approving a Certificate for an Internal Service

Suppose an operations team wants to issue a certificate for the `billing-api` service so it can authenticate to another service. The governance workflow may proceed as follows:

1. The service lead submits a request stating the service identifier, target environment, connection purpose, and required validity period.
2. The asset management system or service owner confirms the workload exists and the submitter is authorized to manage it.
3. The RA checks the requested identifier, representation authority, and public key/CSR; logs the evidence source and outcome.
4. The approver checks service scope, purpose, validity period, and usage policy; requests for elevated privileges or broad scope are routed for additional approval.
5. The CA operator issues the certificate with the exact approved attributes.
6. Records retain request ID, verifier, approver, CA, serial number, fingerprint, validity period, and issuance timestamp.
7. When the service is decommissioned or the private key shows signs of compromise, the owner submits a revocation request; actions and outcomes are logged in the same lifecycle record.

In this example, the CA signature confirms the certificate was issued under the CA key. Approval records prove governance permitted issuing the certificate for `billing-api`. During usage, relying parties must still verify the certificate, identifier, status, and proof of private key possession. No single step replaces all the others.

## 12. Pre-Completion Checklist for Issuance Workflows

### Policy and Roles

- [ ] Certificate types, purposes, and risk levels are defined.
- [ ] Responsibilities of requester, RA/verifier, approver, and CA operator are documented.
- [ ] Separation of duties and least privilege are enforced; role conflicts have compensating controls.
- [ ] Multi-level approval requirements are applied to sensitive cases.

### Verification and Decision

- [ ] Identity and representation authority are verified from appropriate sources.
- [ ] CSR/public key is validated without exposing private keys.
- [ ] Subject/SAN, purpose, validity, and constraints match policy.
- [ ] Approval/rejection decisions include accountable person, timestamp, and rationale.

### Issuance and Evidence

- [ ] Only approved requests are issued.
- [ ] Records link request, verification, approval, and the actual certificate.
- [ ] Logs have appropriate integrity, access controls, and retention periods.
- [ ] Private keys, passwords, or unnecessary secrets are not stored in records.

### Lifecycle and Audit

- [ ] Renewal, replacement, revocation, and emergency handling have clear workflows.
- [ ] Exceptions include rationale, approver, expiration, and post-action review.
- [ ] Any certificate can be traced back to its issuance request and decision.
- [ ] Privileged access, logs, and issued certificate samples undergo periodic review.

## 13. Conclusion

A trustworthy certificate issuance workflow must accurately verify identity and representation authority, separate duties, approve based on risk level, and retain sufficient audit evidence. The CA should issue only against valid, verified, and approved requests; CA operators do not substitute for identity verification or access authorization decisions.

Audit evidence must connect the request, verification sources, approver, certificate attributes, and issuance or revocation events. When responsibilities are clearly assigned, logs are protected, and the entire lifecycle is governed, an organization can explain and prove why a certificate was issued, who is accountable, and whether the certificate remains permitted for use.

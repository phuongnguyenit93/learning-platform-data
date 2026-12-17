# Distinguishing Identity Request Authority from Proof of Key Possession

In digital certificate issuance workflows, two conditions are frequently confused: **being permitted to request a certificate for an identity** and **proving control of the private key corresponding to the public key proposed for the certificate**. These are two independent checks. Someone can generate a key pair and prove private key control yet lack authority to request a certificate bearing another organization's identity. Conversely, an employee permitted by an organization to request a work certificate must still prove private key control if issuance policy requires it.

A secure issuance workflow must answer three distinct questions:

1. **Who is submitting the request and are they authorized to request?** This is requester authentication and enrollment or representation authorization checking.
2. **Is the identity written in the certificate accurate and verified?** This is subject verification, such as individual name, organization, device, or service name.
3. **Is there proof of control over the private key corresponding to the public key requested for certification?** This is proof of possession (PoP).

Steps may occur in different orders depending on policy and protocol, yet the outcome of one step must never substitute for another. This content applies to PKI in general, independent of programming languages and deployment platforms.

## 1. Roles in the Certificate Issuance Workflow

Before analyzing authority and key proofs, identify who participates in the workflow:

- **Requester:** person, organization, or service submitting the certificate request. The requester may be the subject named in the certificate or an authorized representative.
- **Subject:** person, device, service, or organization described by the certificate. The subject does not necessarily match the submitter.
- **Registration Authority (RA):** person or component performing or coordinating verification of identity, representation authority, and issuance conditions per policy.
- **Certification Authority (CA):** decides issuance and signs certificates under its authority, policy, and workflows.
- **Relying party:** party verifying and using the certificate after issuance.

For example, an administrator may submit a certificate request for an organization-managed server. The administrator is the requester; the server or service is the subject; the organization may verify the administrator's authority; the CA issues the certificate; other services are relying parties. The private key may be generated and stored on the server or a key-protection device, not necessarily held directly by the administrator.

Distinguishing these roles avoids assuming that the requester, certificate subject, and key controller are always the same entity.

## 2. Authority to Request a Certificate for an Identity

Enrollment authorization determines whether a requester is permitted to request a certificate with specific subject details, certificate type, and intended purpose. This is a governance and policy decision, not a cryptographic check on the public key.

Policy may constrain request authority by:

- Identity and role of the requester.
- Requester's relationship to the subject, such as device owner, authorized administrator, or HR team.
- Requested certificate type and usage purpose.
- Permitted subject names or namespaces, such as domains, device IDs, or organizational units.
- Management scope, unit, environment, or resource group.
- Additional approval workflows for high-privilege certificates or sensitive identities.

An authenticated requester may still lack permission to request every certificate type. For instance, an employee with a valid corporate account may be permitted to request their own user certificate, but not a CA certificate or a certificate for the organization's payment domain.

Request authority must also be checked when one person represents another. An administrator having permission to manage devices does not necessarily allow them to request certificates bearing the identity of any arbitrary device or service. Policy must specify delegation scope and how that scope is verified.

## 3. Verifying the Subject's Identity

Subject information in a certificate request does not become true simply because the requester filled out a form or submitted a validly signed request. The CA or RA must verify proposed certificate attributes using appropriate sources and procedures.

Examples of identity verification:

- **Individual:** cross-check identity against organization-verified records, check employment relationship, and confirm ongoing eligibility.
- **Organization:** verify legal name, representative standing, and right to use the organization name per policy.
- **Domain or service:** verify the requester controls or is authorized to manage the corresponding domain, service name, or resource.
- **Device:** verify the device belongs in the managed inventory, has valid provenance, and is permitted to join the system.

Verification methods depend on identity type and risk level. A domain-control challenge may fit a server certificate, but does not prove an individual's legal identity. HR records may support verifying an employee, but do not prove which private key a specific device controls.

Identity verification results must tie to the exact attributes appearing in the certificate. For instance, verifying control over one domain does not automatically verify every subdomain, organization name, or individual identity included in the same request.

## 4. Proof of Possession: Proving Private Key Control

Proof of possession (PoP) is evidence showing that the requesting party or designated subject can use the private key corresponding to the public key submitted in the request. Its goal is to prevent one party from placing someone else's public key into a request and obtaining a certificate without having the right to use that private key.

A common approach is creating a digitally signed Certificate Signing Request (CSR). The CSR contains the public key, proposed subject details, and a signature generated with the corresponding private key. The CA or RA verifies the CSR signature using the public key inside the request. If valid, it provides evidence that the CSR creator could use the private key when creating the request.

PoP can be performed via other mechanisms depending on the issuance protocol. For example, the requester may sign a unique challenge value supplied by the verifier. The verifier checks the signature using the public key being requested for certification. The challenge value must bind to the specific session or request, have an appropriate lifetime, and not be reusable in a replayable manner.

PoP does **not** prove any of the following:

- That the signature creator is the person named in the Subject field.
- That the signature creator has authority to represent the organization or domain listed in the certificate.
- That the private key is controlled by only one person or has never been copied.
- That the private key is securely protected or uncompromised.
- That the requested certificate has a policy-compliant usage purpose.

PoP proves only the ability to control the private key corresponding to the public key within the scope of the test. Determining who is entitled to use the key and whether the key is secure still requires separate policies and management controls.

## 5. A Valid CSR Does Not Mean Identity Is Verified

A CSR can contain an arbitrary subject name and be signed by the private key corresponding to the public key in the CSR. A valid signature checks request integrity and key control evidence, yet does not confirm subject names or attributes are accurate.

For example, someone can generate their own key, build a CSR proposing a certificate for `secure.example`, and sign the CSR with their own private key. A valid CSR signature proves only that the person controls that key. If that person fails to prove control or valid representation authority over `secure.example`, the CA must not issue a certificate bearing that name.

Conversely, an administrator may be authorized by the organization to request a certificate for `secure.example`, yet the submitted CSR contains a public key the administrator does not control and lacks valid PoP. Authority over the domain does not replace key evidence. The CA must require a valid PoP or reject the request.

| Condition | Evidence That May Be Used | What That Condition Does Not Prove |
| --- | --- | --- |
| Request authority | Requester identity, role, approval, or delegation | Requester controls the private key |
| Subject identity | HR records, asset records, domain verification, or policy documents | Subject controls the private key in the CSR |
| Proof of Possession | CSR signature or signature over a unique challenge | Identity in certificate is true or requester has right to request that identity |
| Right to use certificate | Issuance policy, role, and approval | Certificate was properly issued or key is uncompromised |

## 6. Issuance Flow Combining Authority Checks and PoP

A general workflow may proceed as follows:

1. Requester authenticates to the enrollment system.
2. System checks whether the requester is authorized to request the proposed certificate type and identity.
3. RA or CA verifies subject identity attributes using appropriate sources.
4. Requesting party submits public key and PoP evidence, such as a validly signed CSR.
5. System checks that PoP binds to the exact public key and current request.
6. CA enforces issuance policy: purpose, KU/EKU, validity, subject names, constraints, and other attributes.
7. CA issues and signs the certificate if all mandatory conditions pass.
8. Certificate is distributed to the subject or authorized manager; private key remains protected where key control resides.

```text
Requester          RA / Enrollment System              CA
    |                         |                        |
    |--- authenticate ------->|                        |
    |                         |                        |
    |--- request identity --->|                        |
    |                         |--- check authority     |
    |                         |--- verify subject      |
    |                         |                        |
    |--- CSR / PoP ---------->|                        |
    |                         |--- verify PoP          |
    |                         |--- check policy ------>|
    |                         |                        |
    |                         |<--- issuance decision -|
    |<--- certificate if ok --|                        |
```

In practice, RA and CA may be separate roles or organized within the same system. Regardless of allocation, decisions regarding request authority, identity verification, and PoP must remain distinct and auditable.

## 7. Scenarios to Analyze

### User Requesting a Certificate for Themselves

A user logs into the enrollment workflow and requests a personal certificate. The system checks the account, HR status, and permission to request that certificate type. The user or authorized device generates a key pair and provides a validly signed CSR. The organization has verified user identity; PoP confirms the requester controls the corresponding private key. Both conditions are necessary if policy requires them.

### Administrator Requesting a Certificate for a Server

An administrator assigned to manage a service may hold permission to submit requests on the service's behalf. The system must verify delegation scope for the exact hostname or resource. The service or device generates the key and provides PoP. If the administrator holds request authority yet lacks proof of key control, the request still fails eligibility for issuance.

### Requester Controls Key but Lacks Rights to Identity

Someone generates a private key, signs a valid CSR, and requests a certificate for an organization name they do not represent. PoP succeeds, while request authority and identity verification fail. The CA must reject the request for that identity.

### Key Generated and Stored by a Dedicated Device

An organization allows devices to generate keys inside a protected boundary without exporting the private key. An administrative subject may submit a CSR or request on the device's behalf. PoP proves the device can use the corresponding key, while asset records and management authority verify identity and request authority. There is no need to assume an operator directly knows or copies the private key.

### Representative Requesting a Certificate for Another Subject

An identity management unit submits certificate requests for employees or devices. The system must verify requester identity, delegation scope, subject identity, and PoP for the key to be certified. A requester having representation authority does not mean they automatically control the subject's private key.

## 8. Risks of Conflating Request Authority and PoP

If only request authority is checked while skipping PoP, a requester can embed a public key they do not control into a certificate. This can result in a certificate being issued where the legitimate subject does not control the key, or another party can use the key in unintended ways.

If only PoP is checked while skipping request authority and identity verification, anyone able to generate a key can request certificates for someone else's identity or resource names outside their management. A CSR signature does not confirm the requester has authority to represent the Subject.

If the distinction between requester and subject is ignored, delegation workflows can be abused. An administrator authorized to submit requests could obtain certificates outside their area of responsibility if the system does not check each specific identity and purpose.

If PoP checks only an old signature or a replayable challenge, the evidence may not bind to the current request. PoP must bind to the public key, request contents, transaction session, and an appropriate challenge value.

## 9. Secure Controls and Operations

**For request authority:**

- Authenticate requesters using mechanisms commensurate with risk level.
- Enforce least privilege by certificate type, subject, domain, asset group, and intended usage.
- Verify authority to represent the subject separately from login permission into the enrollment system.
- Require additional approval for CA certificates, privileged identities, or sensitive namespaces.
- Revoke request authority when roles or management relationships end.

**For identity verification:**

- Select verification sources appropriate for the subject type.
- Check every attribute to be written into the certificate, without generalizing from a single verified attribute.
- Log source, timestamp, approving person or unit, and verification outcome per audit policy.
- Re-verify when identity, ownership, or representation relationships change.

**For proof of possession:**

- Verify the signature using the exact public key proposed in the certificate.
- Bind challenges to the exact request and prevent reuse or replay.
- Do not require sending private keys to the RA or CA.
- Protect keys where generated and used; PoP does not replace storage, access, and rotation controls.
- When signs of key compromise appear, handle the incident, rotate the key, and revoke associated certificates per policy.

**For issuance and auditing:**

- Issue only when request authority, identity verification, PoP, and relevant certificate policies all pass.
- Record each check's outcome separately so rejection or issuance reasons can be determined.
- Separate duties for sensitive requests, avoiding a single person self-requesting, self-approving, and self-issuing high-privilege certificates.
- Monitor anomalous requests, bulk requests, or requests exceeding management scope.

## 10. Test Cases That Should Exist

| Case | Request Authority / Identity | PoP | Expected Result |
| --- | --- | --- | --- |
| Authorized requester, verified subject, validly signed CSR | Pass | Pass | May proceed to policy checks and issuance |
| Requester lacks authority for that identity | Fail | Pass | Reject despite valid PoP |
| Authorized requester but CSR lacks valid signature | Pass | Fail | Reject or require valid PoP |
| Valid CSR but unverified subject | Fail | Pass | Reject certificate issuance for that subject |
| Authorized representative but PoP does not bind to requested key | Pass | Fail | Reject |
| Valid PoP but challenge expired or reused | May pass | Fail per session check | Reject stale evidence |
| Requester has rights to one domain but requests another | Fail within name scope | Pass | Reject out-of-scope identity |
| Key generated inside device and device signs challenge validly | Pass if requester and device are authorized | Pass | May proceed under issuance policy |
| Requester authority revoked while account can still log in | Fail | May pass | Reject request due to lost authority |
| Both request authority and PoP pass, but EKU or validity violates policy | Pass | Pass | Reject per certificate policy |

Test cases should vary each condition individually. When PoP fails, results must indicate a key-evidence error; when request authority fails, results must indicate the requester or subject is out of scope. A generic message preventing operators from distinguishing authority errors from key errors should not be used.

## Key Takeaways

- Certificate request authority determines whether a requester is permitted to request a specific identity, certificate type, and purpose.
- Identity verification checks subject attributes against appropriate sources; data in a CSR is not automatically treated as verified.
- Proof of Possession proves the ability to use the private key corresponding to the public key in the request.
- A valid CSR signature does not prove the requester has rights to the identity in Subject.
- Authority to represent a subject does not automatically prove the requester or device controls the private key.
- Issue only when request authority, identity verification, PoP, and relevant policy conditions all pass.

# Checking SAN, EKU, and Usage Policies Before Signing a CSR

Before a Certificate Authority (CA) signs and issues a certificate, it must inspect not only the signature of the Certificate Signing Request (CSR), but also the requested identity, intended usage, and certificate constraints. Three especially critical items are **Subject Alternative Name (SAN)**, **Extended Key Usage (EKU)**, and certificate usage policy.

A CSR is input data created by the requesting party. A valid signature on the CSR can prove that the sender controlled the private key corresponding to the proposed public key at request creation time. That signature does not prove the sender has rights over every name in the SAN, nor does it compel the CA to accept EKU, Key Usage, or extensions proposed by the sender. The CA must verify independently and build the certificate according to an approved issuance profile.

This lesson explains how to review SAN, EKU, Key Usage, and related attributes prior to signing a CSR. The scope is general information security, independent of programming language, operating system, and deployment platform.

After this lesson, you will be able to:

- Explain the roles of SAN, EKU, and Key Usage in a certificate.
- Verify each SAN identifier based on subject type and proof of control.
- Select EKU and Key Usage appropriate for the approved purpose.
- Distinguish extensions requested in a CSR from extensions actually issued by the CA.
- Define conditions for approving, rejecting, or requesting CSR fixes prior to signing.
- Retain audit evidence of policy checks and issued certificate contents.

## 1. A CSR Is a Request, Not an Issuance Policy

A CSR typically contains a public key, subject info, and optionally proposed extensions. The requester signs the CSR with the corresponding private key. The CA verifies the CSR signature to check request integrity and proof of key control at submission time.

However, a CSR is not a command forcing the CA to issue the exact requested content. Values such as DNS names, IP addresses, URIs, EKU, Key Usage, validity periods, or other extensions all must be reconciled against policy and independent evidence.

For example, a CSR might propose the following identifiers:

```text
Subject: CN=service.example.invalid
SAN:
  DNS: service.example.invalid
  DNS: admin.example.invalid
  URI: urn:example:service:billing
EKU requested:
  serverAuth
  clientAuth
```

A valid CSR signature does not prove the requester has rights to both DNS names, the URI, or permission to use the certificate for both server and client authentication. The CA must check each value and determine certificate contents per the issuance profile.

A sound workflow separates three questions:

1. **Key:** Does the CSR have a valid signature, and does the public key meet cryptographic requirements?
2. **Identity:** Is the requester authorized for every identifier proposed in the SAN?
3. **Purpose:** Do certificate type, EKU, Key Usage, and validity period comply with approved policy?

Only when all three check groups pass does the CA have grounds to issue the certificate.

## 2. SAN Defines Which Identities a Certificate Represents

Subject Alternative Name is a certificate extension used to represent one or more subject identifiers. A SAN can hold multiple name types, each requiring an appropriate verification method.

| SAN type | Example form | What to verify |
|---|---|---|
| `dNSName` | `api.example.invalid` | Control of the DNS name or authority to manage the corresponding service |
| `iPAddress` | Specific IP address | Management or allocation rights for that IP address |
| `uniformResourceIdentifier` | URI identifying a workload or service | Rights to use the identifier domain and organizational naming rules |
| `rfc822Name` | Email address | Control of the email address or account per policy |
| `otherName` | Identifier under a specific namespace | Naming rules and verification mechanism corresponding to the namespace |

A SAN can hold multiple identifiers, yet every identifier expands the scope the certificate can represent. One valid SAN must never be treated as proof that all remaining SANs in the same CSR are also valid.

### Verifying DNS SANs

For DNS names, the CA needs to verify that the requester controls the name or is authorized by the name's owner. Evidence may come from a domain control validation workflow, a controlled DNS management system, or an organization-accepted authorization mechanism.

Points to check:

- Is the requested name spelled accurately and within the scope managed by the requester?
- Does each DNS name have separate verification proof or clear coverage by valid evidence?
- Does the name cross outside permitted domains, such as requesting another organization's name?
- If a wildcard is present, does wildcard scope comply with policy and stay no broader than needed?
- Does the requested name match the actual service identity the certificate will represent?

A wildcard typically represents only one subdomain label per applicable domain validation rules; it must not be assumed that a wildcard covers every label depth or all related names. CA policy must clearly specify how wildcards and high-risk names are handled.

### Verifying IP SANs

IP addresses in a SAN must be verified based on management or allocation authority. An IP address should not be accepted merely because the requester submitted a CSR containing it. For shared, changing, or dynamically allocated addresses, clearly identify the accountable subject and the validity scope of the proof.

### Verifying URI SANs and Service Identifiers

URI SANs are often used to represent a workload or service identity within an administrative domain. The CA must check namespace, naming rules, ownership, and the link between the identifier and the actual workload. A syntactically valid URI can still fall outside the requester's authority.

### Verifying Email SANs and Other Identifier Types

For email SANs, verify control of the address or account per policy. For `otherName`, know the namespace and corresponding verification rules; meaning and ownership cannot be inferred from the data string alone.

## 3. Subject and SAN Must Be Consistent with Purpose

The Subject may contain a distinguished name or other identifying attributes. In many modern authentication cases, SAN is where relying parties inspect identifiers, particularly for hostnames. The CA needs to define which field serves as the authoritative identifier source for each certificate type.

Review principles:

- Do not automatically copy all Subject fields from the CSR into the certificate.
- Do not rely on Common Name (CN) instead of verifying SAN when policy requires identifiers in SAN.
- Ensure Subject/SAN reflect the exact approved subject.
- Do not add secondary names, aliases, or administrative identifiers without grounds and authority.
- Avoid issuing a single certificate with too many unrelated identifiers, as that expands blast radius if the key is exposed.

If a request contains multiple names belonging to different owners, split them into separate requests or certificates unless a clear authorization workflow covers all identifiers. Bundling many names into one certificate complicates renewal, revocation, and incident investigation.

## 4. EKU Restricts Certificate Usage Purpose

Extended Key Usage specifies the purposes for which the certificate is intended to be used. EKU is typically expressed using one or more Object Identifiers (OIDs). A relying party may reject a certificate if the session's purpose is not permitted by EKU.

Common EKU purposes include:

| EKU | High-level meaning | Example context |
|---|---|---|
| `serverAuth` | Server authentication | An endpoint proves server identity in an appropriate protocol |
| `clientAuth` | Client authentication | A user, device, or service authenticates to a server |
| `codeSigning` | Code or software signing | Verifying publisher provenance and software integrity |
| `emailProtection` | Email protection | Signing or encrypting email per corresponding mechanisms |
| `timeStamping` | Timestamping service | Signing timestamp responses |
| `OCSPSigning` | OCSP response signing | Authenticating certificate status responses issued by a responder |

This list is not exhaustive. Organizations may define custom EKUs per policy, provided their meaning is clearly specified and relying parties know how to process them.

### Choosing EKU Based on Actual Role

A CA should not grant every EKU merely to avoid compatibility errors. Identify the role in which the certificate is used and grant only necessary purposes. For example:

- A certificate representing only a service-providing server usually needs only server authentication per the corresponding policy.
- A certificate used for client authentication may need `clientAuth`.
- A workload serving two independent roles should be considered for separate certificates or have an issuance profile explicitly covering both roles.
- Certificates for code signing, email protection, or status response signing should not be granted TLS EKUs merely because they use public keys as well.

If EKU is absent, interpretation depends on PKI and relying-party rules. In X.509, omitting EKU does not equate to an empty purpose list; it may be interpreted as imposing no extension-level purpose restriction. Therefore, if the organization wants to restrict usage, explicitly include EKU in the certificate and ensure relying parties enforce that policy.

## 5. Key Usage and EKU Complement Each Other

Key Usage defines the cryptographic operations that the key in the certificate is permitted to perform. EKU defines the usage purpose or context of the certificate. These two extensions are related but do not replace each other.

Common Key Usage values include:

| Key Usage | High-level meaning |
|---|---|
| `digitalSignature` | Key may be used to generate digital signatures |
| `contentCommitment` | Signatures intended to support content commitment per applicable policy |
| `keyEncipherment` | Key is used to encrypt other keys in appropriate mechanisms |
| `dataEncipherment` | Key is used to encrypt data directly; less common in many modern designs |
| `keyAgreement` | Key is used in key agreement |
| `keyCertSign` | Key is used to sign CA certificates |
| `cRLSign` | Key is used to sign certificate revocation lists |

Not every algorithm or protocol uses the same Key Usage set. For example, several modern handshakes rely on digital signatures and ephemeral key agreement mechanisms; a legacy `keyEncipherment` requirement should not be applied mechanically to every server certificate. The issuance profile must reflect the algorithm, protocol, and current policy.

### Example Combinations

| Certificate role | Typically considered EKU | Key Usage to evaluate |
|---|---|---|
| Server authenticating in a session | `serverAuth` | Typically needs `digitalSignature` for handshake signing; other bits depend on protocol and algorithm |
| Client authenticating in a session | `clientAuth` | Typically needs `digitalSignature` for key-proof mechanisms |
| Certificate-issuing CA | `keyCertSign` belongs in Key Usage; CA EKU considered per policy | `keyCertSign`, and `cRLSign` if the CA signs CRLs |
| Code signing certificate | `codeSigning` | Typically needs `digitalSignature` |
| Timestamping certificate | `timeStamping` | Typically needs `digitalSignature` |

This is high-level guidance, not a universal configuration template. The CA must check protocol, key type, and specific certificate profile requirements. A certificate with the right EKU whose Key Usage forbids the required operation can still be unusable; conversely, a Key Usage permitting signing does not mean the certificate is authorized for every purpose.

## 6. Checking Other Extensions Before Signing

Beyond SAN, EKU, and Key Usage, the CA must review extensions affecting certificate role and constraints.

| Extension | Review questions |
|---|---|
| Basic Constraints | Is the certificate a CA? If not, was `CA=TRUE` requested against policy? If a CA, are path length and issuance scope valid? |
| Name Constraints | Is an intermediate CA restricted in permitted domain scopes? Do SANs fall within that scope? |
| Certificate Policies | Which policies/OIDs are attached and do they match the certificate type? |
| Authority Information Access (AIA) | Are issuer info or status services configured per policy? |
| CRL Distribution Points | Are status distribution addresses or info appropriate? |
| Subject Key Identifier / Authority Key Identifier | Are key identifiers consistent with the issuance chain? |
| Validity period | Does the validity period exceed profile or CA policy limits? |

In particular, a CA must never allow an end-entity's CSR to turn an end-entity certificate into a CA by requesting `Basic Constraints: CA=TRUE` or `keyCertSign`. Only an approved CA profile is eligible to receive CA attributes, and only an authorized CA operator may issue under the corresponding workflow.

## 7. Certificate Profiles and Issuance Policy

A certificate profile is a set of rules specifying the certificate issued for a specific role. Profiles help the CA issue consistently and help relying parties know how to validate.

A profile should specify at minimum:

- Subject type and certificate purpose.
- Permitted Subject format and SAN types.
- Verification method for each identifier type.
- Permitted EKU and Key Usage.
- Mandatory, optional, and prohibited extensions.
- Minimum cryptographic algorithms, key sizes, or parameters.
- Maximum validity period and renewal rules.
- Approval requirements and evidence to retain.
- Error, exception, and revocation handling.

Profiles must be version-controlled. When policy changes, assess impact on circulating certificates, relying parties, and renewal workflows. Never silently alter an active profile if that change could invalidate older certificates.

## 8. CSR Review Workflow Before Signing

The workflow below is a general check sequence. Organizations may automate steps, provided decisions and evidence remain traceable.

1. **Identify request:** record request ID, sender, subject, certificate type, and purpose.
2. **Verify CSR signature:** validate the CSR signature and confirm the public key bound to the request.
3. **Evaluate key:** check algorithm, parameters, and security level against current policy.
4. **Verify identity:** check rights for Subject and each SAN value; log evidence source and timestamp.
5. **Select certificate profile:** choose the profile matching the user, device, server, service, or other role.
6. **Reconcile EKU/Key Usage:** determine permitted purposes and cryptographic operations; strip out-of-scope requests.
7. **Review extensions:** check Basic Constraints, Name Constraints, Certificate Policies, and related attributes.
8. **Approve:** forward verified attributes and evidence dossier to the authorized approver; request edits or reject if discrepancies exist.
9. **Build certificate content:** the CA constructs the certificate per the profile and approved decision rather than blindly copying extensions from the CSR.
10. **Pre-issuance check:** verify proposed certificate content matches the decision, then sign with the CA key.
11. **Retain evidence:** log certificate fingerprint, serial number, profile, decision, validation results, and performer.

### Illustrating Per-SAN Decisions

Suppose a request proposes three SANs:

| Proposed SAN | Verification outcome | Decision |
|---|---|---|
| `api.example.invalid` | Requester proved management control of the name | Can be included in the certificate per profile |
| `admin.other.invalid` | No proof of control or authorization | Remove or reject request; do not include in certificate |
| `urn:org:service:billing` | Service owner confirms identifier under internal namespace | Include only if profile permits URI SANs and approval covers this identifier |

Do not automatically drop an invalid SAN and issue the remainder if policy requires the entire request to be approved as a single unit. Workflows must clearly define when partial modification is allowed and when the requester must resubmit or obtain re-approval.

## 9. When Should a CSR Be Rejected or Returned for Correction?

A CA should reject or pause processing when any of the following occurs:

- CSR signature is invalid or fails to prove private key control.
- Public key or algorithm fails cryptographic policy.
- Requester fails to prove rights over one or more SANs.
- SAN is syntactically invalid, outside permitted namespaces, or exceeds authorization scope.
- Proposed EKU does not fit the approved purpose.
- Key Usage is incompatible with the key type, protocol, or profile.
- CSR requests unapproved CA attributes, Name Constraints, or certificate-signing privileges.
- Validity period, Subject, or other extensions exceed policy limits.
- Identity evidence is conflicting, expired, or unverifiable.
- Approver lacks authority or mandatory approval is missing.

When rejecting, clearly state the reason and items needing correction without disclosing sensitive information. Even if only one attribute is wrong, the CA must follow modification and approval workflows; never arbitrarily alter critical content and sign without justification.

## 10. Checking the Certificate After Construction and Before Issuance

After constructing the certificate body but prior to signing, the CA needs to reconcile the draft against the approved request. This control layer catches data transformation bugs, profile misconfigurations, or operator mistakes.

Pre-signing checklist:

- [ ] Public key in the certificate matches the key verified in the CSR.
- [ ] Subject and every SAN match the verified and approved identity.
- [ ] No out-of-scope SANs or unproven identifiers are present.
- [ ] EKU accurately reflects the approved purpose.
- [ ] Key Usage is compatible with key type and intended operations.
- [ ] Basic Constraints and CA limits match the role.
- [ ] Validity period does not exceed profile or policy.
- [ ] Certificate Policies and other extensions match the approved configuration.
- [ ] Issuer and issuance path belong to the expected trust domain.
- [ ] Decision record and verification evidence are linked to the request.

After signing, verify the issued certificate again: CA signature is valid, contents are unchanged from the approved draft, serial number and fingerprint are stored, and the certificate can be validated under expected policy.

## 11. Retaining Evidence and Managing Changes

Issuance records should retain enough information to reconstruct the decision:

- Request ID and sender identity.
- CSR or secure reference to the CSR; never store private keys.
- Public key or public key fingerprint used.
- Each SAN, identifier type, evidence source, and verification outcome.
- Certificate profile and policy version applied.
- Approved EKU, Key Usage, validity period, and extensions.
- Verifier, approver, issuer, and execution timestamps.
- Issued certificate, CA/issuer, serial number, fingerprint, and post-signing check results.
- Reasons for rejection, modification, exceptions, or reissuance if any.

Records must be protected against unauthorized alteration and access-controlled by role. Never log private keys, passwords, or session secrets. When changing SAN, EKU, or Key Usage, evaluate whether the change alters identity or intended usage; if so, re-request and re-approval are typically required.

## 12. Renewal and Revocation Related to SAN/EKU

Renewal should never be just extending the expiration date. Before issuing a new certificate, verify that identity and rights over SANs remain valid, intended usage remains appropriate, and current profiles still allow the proposed EKU/Key Usage.

Cases requiring re-evaluation:

- A DNS name changed owners or is no longer under the subject's management.
- An IP address was reassigned to another organization or asset.
- A service changed roles, such as from server-only to requiring client authentication.
- The old certificate had broader EKU or Key Usage than current policy allows.
- Private key is suspected of compromise or the subject is no longer permitted to use the certificate.

When a certificate was issued with the wrong SAN or usage rights exceeding policy, evaluate revocation and reissuance. Fixing configuration only on the service side without addressing the misissued certificate leaves risk for other relying parties that still trust that certificate.

## 13. Self-Assessment Scenarios

**Scenario 1: A CSR has a valid signature and proposes two DNS names, yet the requester proved control over only one.** Can both names be issued?

No. A CSR signature proves only control over the corresponding key; every SAN must have proof of control or authorization. The unverified name must be excluded from issuance or the request resubmitted per workflow.

**Scenario 2: A server certificate needs only server authentication, yet the CSR proposes both `serverAuth` and `clientAuth`.** Should the CA automatically grant both?

No. The CA must select EKU according to the approved purpose. Grant `clientAuth` additionally only when need, identity, and policy have been verified and approved.

**Scenario 3: A CSR requests `Basic Constraints: CA=TRUE` and `keyCertSign` for an end-entity service.** Should that extension be kept?

No. Those are CA privileges, not privileges an end-entity subject can self-request. The CA must issue under an end-entity profile and reject disallowed CA attributes.

**Scenario 4: A certificate has EKU `serverAuth`, yet Key Usage forbids the signing operation required by the protocol.** Will the certificate definitely work properly?

No. EKU and Key Usage must be compatible with each other, the key type, and the protocol. Certificates must be built against the right profile rather than checking only one of the two extensions.

**Scenario 5: A certificate is due for renewal, yet one SAN no longer belongs to the subject.** Can it be renewed verbatim?

No. Re-verify each SAN and issue the new certificate with only still-permitted identifiers. If the old certificate is no longer safe, evaluate revocation.

## 14. Conclusion

Before signing a CSR, the CA must verify identity and authorization for every SAN, select EKU and Key Usage per the approved purpose, and check other profile constraints and extensions. A valid CSR signature is only proof of key control at the request step; it neither confers rights over identifier names nor dictates certificate usage policy.

Secure workflows must independently validate requests, construct certificates from approved profiles rather than blindly copying CSR extensions, verify contents before and after signing, and retain auditable evidence. Clarifying which identities SAN attests and which operations EKU/Key Usage permit keeps certificates scoped to their intended purpose and reduces over-privileged issuance risk.

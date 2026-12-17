# Certificate Profiles by Purpose and Trust Scope

A digital certificate should not be issued merely because a subject has proven its identity. The issuer must also determine what the certificate will be used for, which identifiers are permitted to appear in the certificate, what key characteristics are acceptable, and which relying parties may trust that certificate. These decisions are captured in a **certificate profile** and issuance policy, and must be enforced by relying parties during verification.

A certificate profile is a set of rules defining the structure, data fields, extensions, algorithms, validity period, and usage constraints for a class of certificates. Trust scope defines which identities, purposes, organizations, and environments a relying party accepts. The two concepts are closely related but not identical: the profile guides how certificates are issued; trust policy decides whether a certificate is accepted in a specific context.

This lesson presents general PKI principles, independent of programming languages and deployment platforms. Certificate fields and extensions are described conceptually so they can apply to server, user, device, service, and other subject identities.

## 1. What Problem Does a Certificate Profile Solve?

If every subject were issued a certificate with the same set of rights and attributes, systems would struggle to distinguish a certificate intended for server authentication from one intended for user authentication, document signing, or device authentication. A certificate may hold a valid key and a valid CA signature yet still be inappropriate for the purpose a relying party requires.

A certificate profile solves this problem by standardizing requirements for each certificate type. A profile answers:

- Which subjects are eligible for this type of certificate?
- Which identities must be verified prior to issuance?
- Which identifier fields are allowed to appear and what do they mean?
- Which public keys and algorithms are accepted?
- For which purposes may the certificate be used?
- What are the validity period and renewal requirements?
- Are there limits on the CA, namespace, or issuance scope?
- What information must be published so relying parties can check status?
- Who approves, issues, monitors, and revokes certificates?

A good profile ensures certificates of the same type have consistent structure and meaning. Relying parties can depend on defined attributes rather than guessing from the subject name or merely from the fact that the certificate has a valid signature.

### A Profile Is Not Just a Descriptive Label

Labeling a certificate as "server", "user", or "internal" creates no cryptographic boundary. Constraints must be expressed in the certificate contents, CA rules, and relying party policies. If a profile states one purpose but the CA issues certificates with broader extensions, or relying parties ignore extensions, the profile name will not prevent misuse.

Profiles must be enforced on both sides:

1. **Issuing side:** issue certificates only when they satisfy the profile's conditions after checking the request and identity.
2. **Verifying side:** accept certificates only if contents, trust chain, and context satisfy that party's policy.

## 2. Components Commonly Defined in a Profile

A certificate profile may specify multiple fields and extensions. Specific components depend on the identity type, applicable standards, and organizational policy.

| Component | Role in Profile | Policy Question |
|---|---|---|
| Subject and identifiers | Identify the person, device, service, or organization represented by the certificate | Which identities have been verified and permitted to be recorded in the certificate? |
| Public key | Bind the certificate to the key for which the subject will prove control | Which key types and strengths are accepted? |
| Signature algorithm | Specify the mechanism the CA uses to sign the certificate | Does the algorithm comply with current policy? |
| Subject Alternative Name (SAN) | Hold DNS names, IP addresses, URIs, or other identifiers by subject type | Which attribute is the primary identity to verify? |
| Key Usage (KU) | Constrain cryptographic operations permitted with the key | Is the key permitted for signing, verification, or which specific operation? |
| Extended Key Usage (EKU) | State certificate usage purpose at the application or protocol level | Is the certificate intended for server authentication, client authentication, or another purpose? |
| Basic Constraints | Distinguish CA from end-entity certificates and optionally constrain path depth | Is this certificate permitted to issue other certificates? |
| Name Constraints | Restrict name namespaces for which an intermediate CA may issue | Which name scope is the CA permitted to issue certificates for? |
| Certificate Policies | Reference the issuance policy or applicable assurance level | Under which policy was the certificate issued and does the relying party accept it? |
| Validity and status | Specify validity period and revocation checking method | How long is the certificate valid and how is revocation published? |

Not every profile needs every extension. What matters is that every included field has a defined meaning, is populated accurately by the CA, and is interpreted by relying parties per policy.

## 3. Distinguishing Key Usage and Extended Key Usage

Key Usage (KU) and Extended Key Usage (EKU) both constrain certificate purpose, but they express different aspects.

**Key Usage** describes the cryptographic operations the key is permitted to perform. Depending on key type and profile, values may relate to digital signing, signature verification, key encipherment, or data protection. KU must match the key's capabilities and role; all values should not be enabled just so a certificate can be used in many situations.

**Extended Key Usage** describes certificate usage purposes in higher-level contexts, such as server authentication, client authentication, code signing, or email protection. EKU helps relying parties know what type of activity the certificate was issued for. A certificate issued solely for server authentication is not inherently suitable for client authentication.

These two extensions must be evaluated together and under the applicable profile. A certificate may have a KU permitting signing operations while its EKU restricts the certificate to a different purpose. Relying parties must verify the entire requirement set, not just match a single value and accept.

| Example Certificate Type | KU/EKU Direction | Additional Checks |
|---|---|---|
| Server | KU and EKU matching the server authentication mechanism used | Hostname in SAN must match connection target |
| Client or workload | KU and EKU matching client-side authentication | Client identity must belong to permitted namespace and account |
| Document signing | KU matching signing operations; EKU or policy clearly stating signing purpose | Signer verification process, timestamp, and document integrity |
| Intermediate CA | Basic Constraints asserting CA role; KU permitting certificate signing per policy | Issuance constraints, path length, and name scope |

A single multipurpose certificate should not be used merely for key management convenience. Separating profiles by purpose reduces the risk that a key is accepted in a broader context than intended.

## 4. Designing Identifiers and Namespaces

A profile must clearly specify who or what entity the certificate represents. A display name in a certificate is not necessarily a unique identifier. Multiple people, devices, or services may have similar names; aliases can change; and the same name may appear across different organizations or tenants.

### Choosing Appropriate Identifier Attributes

- For servers, the identifier is typically a DNS name or IP address placed in SAN.
- For services or workloads, the identifier may be a URI or an identifier within an organization-managed namespace.
- For users, the identifier may link to an HR record, account, or verified attribute per policy.
- For devices, the identifier should tie to the device's enrollment record and management status.
- For CAs, identifiers and issuance scope must clearly separate the CA role from end-entity subjects.

The profile must specify authoritative data sources for verifying these attributes. A requester should not be allowed to self-declare an arbitrary name and receive a certificate without verifying control or authority over that name.

### Constraining Namespaces

A namespace is the scope of names owned and governed by an organization or administrative domain. For example, an internal CA may be permitted to issue certificates for workloads in `service.internal`, but must not issue identities in a partner's namespace or public domains.

Constraints can be enforced across multiple layers:

1. Enrollment policy verifies the subject requests only names belonging to its assigned namespace.
2. Profile defines permitted SAN types, name patterns, and identifier attributes.
3. Intermediate CAs are restricted in issuance scope via appropriate constraints.
4. Relying parties match expected identities and check namespaces per their own policies.
5. Access rights map to the right organization, tenant, environment, and subject.

A constraint at issuance does not replace checks at verification. If a relying party checks only the CA signature without checking names or namespaces, a certificate can be accepted for the wrong target.

## 5. Trust Scope and Its Relationship to Certificate Profiles

Trust scope determines which certificates a relying party accepts for a specific purpose. This scope is shaped by trust anchors, certificate paths, CA policies, identities, intended usage, and connection context.

Certificate profiles and trust scope relate as follows:

| Layer | Responsibility | Example Decision |
|---|---|---|
| Issuance profile | Define with which attributes and constraints a certificate is created | Workload certificate must have a URI in the internal namespace and appropriate EKU |
| CA policy | Define which certificate types a CA may issue and to whom | Workload CA issues only to registered services |
| Trust anchor and path | Define which issuing authorities a relying party accepts | Accept only chains leading to the approved internal CA |
| Relying party policy | Define whether a certificate is accepted in a specific context | Accept tenant A's workload when calling a service belonging to tenant A |
| Authorization policy | Define which actions an authenticated identity is allowed to perform | Workload is permitted only to read a specific set of resources |

A trusted CA does not mean every certificate issued by that CA is accepted for every purpose. Likewise, a certificate having an appropriate EKU does not mean its issuing CA falls within the trust domain. Path, profile, identity, and relying party policy must be evaluated together.

### Separating Trust Domains

When identity groups carry different risk levels or management workflows, CAs, profiles, or policies can be separated by domain. For example:

- A CA for public servers.
- An internal CA for workloads and services.
- A CA for registered device identities.
- A separate CA or signing workflow for documents and release artifacts.

Separation reduces blast radius when one CA or issuance workflow is compromised. However, separation must have clear justification and consistent governance; too many CAs or nearly identical profiles can increase operational errors and make rotation and revocation harder to control.

## 6. Examples of Purpose-Based Profiles

The following examples illustrate design approaches. They are not configurations to copy verbatim for every PKI; organizations must adapt them to standards and risk models.

### Server Authentication Profile

The goal is to help connecting clients verify the exact server they intend to access. The profile may require:

- Subject is a registered service or server.
- SAN contains DNS names or IP addresses to verify under defined rules.
- KU and EKU match server authentication in the intended protocol.
- Keys and algorithms meet cryptographic policy.
- Validity period is short enough to limit exposure time of a compromised certificate, yet compatible with renewal capabilities.
- Mechanisms exist to publish and check revocation status.

Relying parties must still verify the actual target name being connected to, the chain to an accepted CA, validity period, purpose, and status. A server certificate valid for one name is not automatically valid for another name.

### Client or Workload Authentication Profile

The goal is to verify a service, device, or workload requesting access. The profile may require:

- Subject is registered in the identity management system.
- SAN contains a stable identifier, such as a URI within a permitted namespace.
- EKU matches client authentication.
- Private key is protected according to the workload's risk level.
- Validity period and renewal workflow align with workload lifecycle.
- Issuance information enables mapping to the right tenant, environment, and account.

Successful authentication confirms only identity according to the certificate. The receiving party must still evaluate whether the workload has permission to call the API or access the requested resource.

### User Certificate Profile

The goal is to bind a key to a verified user. The profile must specify:

- Identity proofing workflow prior to issuance.
- Permitted identifier attributes and how personal information changes are handled.
- Usage purpose, validity period, and key constraints.
- How private keys are protected, including when a device is lost or a user leaves the organization.
- How certificates are revoked when an account is locked or issuance conditions no longer hold.

A display name or contact address alone should not be used as the basis for high privileges if it is not verified and bound to a unique identity.

### Device Certificate Profile

The goal is to verify that a device is managed by the organization or a specific trust domain. The profile may bind the certificate to a registered device identifier, require protected keys, and restrict usage based on management posture. When a device is lost, decommissioned, or no longer compliant with policy, associated certificates and permissions must be revoked or disabled per workflow.

## 7. Profiles for CAs and Issuance Constraints

An intermediate CA profile differs from an end-entity certificate profile. A CA holds authority to sign other certificates and therefore must be tightly constrained.

A CA profile typically needs to specify:

- CA role and whether issuing certificates is permitted.
- Permitted name scope or namespace.
- Permitted certificate types and purposes to issue.
- Permitted CA path depth.
- Keys, algorithms, and validity period of the CA certificate.
- Processes for protecting CA signing keys, approving issuance, and auditing.
- How to revoke or withdraw trust if the CA is compromised.

Basic Constraints is a critical extension indicating whether a certificate is a CA and allowing path length constraints. Name Constraints can restrict namespaces for which an intermediate CA is permitted to issue. These constraints must be supported and enforced by relying parties per relevant standards; one should not assume every certificate-processing component interprets every constraint identically without verifying compatibility.

A root CA is typically governed with higher protection and control than an intermediate CA because it can serve as the trust basis for multiple issuance branches. The root CA should be used per defined policy, with strictly protected private keys and restricted issuance operations. Separating the root CA from day-to-day certificate issuance generally reduces direct exposure of the root key.

## 8. Profile-Driven Issuance Workflow

An issuance workflow needs to turn a profile into enforceable and auditable verification steps.

```text
Certificate request
        |
        v
Determine subject type and purpose
        |
        v
Select approved certificate profile
        |
        v
Verify identity and request authority
        |
        v
Validate key, identifiers, and scope
        |
        v
Approve per policy
        |
        v
CA issues certificate per profile
        |
        v
Inspect issued certificate
        |
        v
Distribute and record lifecycle
```

### Steps Requiring Control

1. **Request intake:** identify the requesting person or system, target identity, and intended purpose.
2. **Profile selection:** permit selecting only profiles matching the subject type and administrative scope.
3. **Identity verification:** check evidence of name control, organizational relationship, device management authority, or account ownership per policy.
4. **Key requirement checks:** verify public key, algorithm, and attributes comply with the profile.
5. **Identifier checks:** confirm SAN and other attributes belong to permitted namespaces and contain no out-of-scope identifiers.
6. **Approval:** require additional approval for certificates with sensitive privileges or scope.
7. **Issuance:** the CA constructs the certificate with the exact specified fields, extensions, and validity period.
8. **Post-issuance inspection:** verify actual contents match the profile and approved request.
9. **Distribution:** deliver the certificate and related data over a protected channel without exposing the private key.
10. **Recording:** retain necessary information for renewal, auditing, monitoring, and revocation.

Post-issuance inspection is vital. A profile may be defined accurately while a CA misconfiguration or request processing error produces wrong output. Comparing the actual certificate against the profile catches discrepancies before the certificate is placed into service.

## 9. Profile and Certificate Lifecycle

A certificate profile must be managed as a versioned security policy. When changes are needed, assess the impact on already-issued certificates and the parties verifying them.

| Phase | Activity | Required Controls |
|---|---|---|
| Design | Define subjects, purposes, attributes, and scope | Threat model, owners, and approval |
| Version release | Publish profile and enforcement rules | Version, effective date, change history |
| Issuance | Verify requests and create certificates per profile | Automated checks, approvals, and logs |
| Monitoring | Track certificates, keys, verification errors, and anomalies | Inventory, alerts, and reporting |
| Renewal or key rotation | Issue new certificates and transition users | Migration plan, compatibility testing |
| Revocation | Stop accepting certificates no longer eligible | CRL, OCSP, or suitable status mechanism |
| Profile retirement | Stop issuing under old version | Assess remaining certificates and transition deadline |

### When a Profile Changes

If a change is purely editorial or documentation, impact may be minor. If a change narrows or expands purpose, namespace, algorithms, or validity period, determine whether existing certificates remain valid or must be reissued. The meaning of a profile should not be silently altered while old certificates remain accepted.

A transition process may include:

1. Publishing the new profile version and defining an effective date.
2. Identifying which old certificates fail to meet the new rules.
3. Issuing new certificates to eligible subjects.
4. Updating relying parties to interpret the new profile accurately.
5. Tracking active legacy certificates.
6. Revoking or stopping acceptance of legacy certificates by the transition deadline.

### When Keys or Identities Change

If a private key is compromised, identity changes, a device is lost, or a workload is deleted, the certificate may no longer reflect actual state. Processes must specify who can request revocation, how events are verified, and the maximum timeframe for the new status to take effect. Certificate renewal should not automatically retain all old attributes if permissions or identities have changed.

## 10. Verifying Profiles on the Relying Party Side

Relying parties must enforce their own policies even when a certificate is issued by a trusted CA. Typical checks include:

- Certificate path terminates at a trust anchor permitted for the current purpose.
- Signatures, validity period, CA constraints, and algorithms meet policy.
- KU and EKU match the operation being performed.
- SAN or identifier attributes match the expected identity.
- Namespace, tenant, environment, and issuance scope are permitted.
- Revocation status is handled per policy.
- Proof of private key control is verified in the current session if required by the protocol.
- Authenticated identity is mapped to appropriate permissions following least privilege.

Not all profile information is embedded inside the certificate. Some conditions may reside in CA policy or internal registries. Therefore, relying parties must know which profile and policy apply, and avoid accepting certificates based merely on a label string or self-declared profile name from the sender.

### Certificate Policies and Assurance Levels

Certificate Policies can reference the issuance policy or assurance level under which a certificate was issued. Relying parties can use this information to decide whether a certificate satisfies a resource's requirements. However, a policy identifier inside a certificate does not by itself prove the issuance workflow was executed properly. Organizations must maintain policy documentation, evaluation processes, and audits to substantiate that identifier's meaning.

If a resource requires a high level of identity proofing, the relying party must verify that the profile and issuance workflow actually satisfy that level. Assurance level should not be inferred merely from a CA name, certificate name, or descriptive field.

## 11. Common Profile Design Mistakes

| Mistake | Consequence | Control Direction |
|---|---|---|
| One profile for every purpose | Certificates can be used more broadly than needed | Separate profiles by role and purpose |
| Overly broad KU/EKU | Certificates accepted in unintended contexts | Issue only needed values and enforce on verifying side |
| Self-declared identifiers from requester | Certificates can represent other subjects | Verify authority over names and namespaces |
| Unconstrained intermediate CAs | CAs can issue out of scope | Enforce Basic Constraints, Name Constraints, and issuance policies |
| Trusting CA while ignoring purpose | Certificates with valid chains but wrong function get accepted | Verify profile and purpose on verifying side |
| Overly long validity periods | Compromised certificates or keys can be used for a long time | Choose validity based on risk and renewal capability |
| No post-issuance inspection | Discrepancies between profile and actual certificate go undetected | Automated comparison and result logging |
| Unversioned profiles | Parties interpret certificate meaning differently | Versioning, change notifications, and transition plans |
| No revocation workflow | Disqualified identities continue being accepted | Link issuance to lifecycle workflows and revocation status |
| Using policy OID as sole proof | Relying parties trust an unproven assurance level | Audit issuance workflows and enforce matching policies |

Overly broad profiles often stem from a desire to reduce operational effort. Yet when multiple subject types and purposes share one certificate, incident investigation, privilege revocation, and blast-radius containment become harder. Profile design must balance a manageable number of certificate types against the degree of separation genuinely needed.

## 12. Example Organizational Profile Suite

An organization manages three identity groups: public-facing servers, internal workloads, and managed devices. The organization can define three distinct profiles:

| Attribute | Public Server | Internal Workload | Managed Device |
|---|---|---|---|
| Subject | Service with verified DNS name | Registered workload | Device with management record |
| Identifier | SAN containing DNS or IP per policy | SAN containing URI in internal namespace | Stable device identifier |
| Purpose | Server authentication | Client or workload authentication | Device authentication per applicable protocol |
| Issuing CA | CA authorized for public domains | Internal CA restricted to workload namespace | CA or issuance branch dedicated to devices |
| Key | Meets algorithm and key protection policy | Protected within workload operating domain | Protected per device management tier |
| Lifecycle | Tied to domain control and service state | Tied to workload lifecycle | Tied to enrollment, compliance, and device decommissioning |
| Relying party | Services or users accessing the server | Internal services receiving connections | Management systems or services onboarding devices |

These profiles do not necessarily require three different root CAs. Distinctly constrained intermediate CAs under an appropriate PKI hierarchy can be used, provided relying parties enforce the constraints and policies accurately. If the impact of compromising one issuance workflow is very high, separating CAs and signing keys can help isolate risk more effectively.

Before deployment, the organization must test both valid certificates and out-of-scope certificates: names outside the namespace, wrong EKU, unauthorized CA, expired certificates, revoked certificates, and inactive identities. A profile suite is effective only when both the issuing side and verifying side accurately enforce its conditions.

## 13. Profile Design and Approval Checklist

When proposing a new profile or modifying an existing one, answer:

1. Which subject type will receive certificates?
2. From which source is identity verified and who holds approval authority?
3. Which identifier attributes are mandatory, and what is the permitted namespace?
4. Which purposes are allowed? How must KU and EKU reflect them?
5. Which keys and algorithms are accepted, and who controls the private key?
6. Which CA is permitted to issue? What name or path depth constraints apply to intermediate CAs?
7. How are validity period, renewal, and revocation status managed?
8. How do relying parties verify the profile, identity, and trust scope?
9. Does the profile have a version, owner, approver, and review schedule?
10. If the profile or CA is changed or compromised, how are existing certificates handled?

Profiles should be approved by those responsible for PKI and the business owners of the associated identities or resources. Changes that expand trust scope must be evaluated as significant security changes, controlled and auditable.

## 14. Key Takeaways

A certificate profile defines how a class of certificates is constructed: subject, identifiers, keys, algorithms, extensions, validity period, and issuance constraints. Trust scope defines which certificates relying parties accept for specific purposes, identities, and environments. Both layers must work together: the CA issues according to the profile, while relying parties check the path, purpose, identity, and their own policy.

KU and EKU constrain certificate usage; SAN and namespaces define identity; Basic Constraints and Name Constraints limit CA role and scope; Certificate Policies reference issuance policies. None of these fields replaces identity verification, private key protection, revocation checking, or authorization.

Sound design begins with purpose and threat modeling, applies least privilege, separates domains where needed, and manages profiles throughout their lifecycle. When issuance requests, actual certificates, and verification policies are checked consistently, PKI can support clear trust decisions and keep identities within their proper boundaries.

# Identity Models for Users, Devices, and Workloads

Certificate-based authentication requires a clear answer to one question: who or what component does this certificate represent? In a system, an identity can belong to a human user, a physical device, or a workload such as a service, processing job, or automated agent. These identity types differ in their lifecycle, how enrollment authority is proven, and their scope of use.

A sound identity model clearly defines the represented subject, naming conventions, evidence used for issuance, the issuing authority, and revocation procedures when state changes. If these concepts are unclear, a certificate may be cryptographically valid yet represent the wrong entity or be used outside its intended scope.

This lesson belongs to the `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION` module, chapter `Identity and Issuance Policy`. The content presents general security and PKI principles, independent of programming languages and deployment platforms.

After this lesson, learners will be able to:

- Distinguish user, device, and workload identities in an authentication system.
- Identify appropriate identity attributes to include in a certificate.
- Explain how enrollment, verification, and binding an identity to a public key are organized.
- Design certificate issuance scopes by role, purpose, and administrative domain.
- Evaluate identity lifecycles, misissuance risks, and revocation requirements.
- Distinguish identity authentication from authorization decisions.

## 1. Identity in Digital Certificate Systems

An identity is a set of attributes that distinguishes one subject from other subjects within a defined scope. In PKI, a certificate binds a public key to identifying information and constraints attested by a Certificate Authority (CA).

A certificate does not create an identity on its own, nor does it automatically verify every attribute of the subject. The CA or Registration Authority (RA) must have a verification process prior to issuance. The level of verification depends on the subject type and intended purpose.

The following layers of information can be distinguished:

| Information Layer | Example | Role |
|---|---|---|
| Represented subject | User, computer, sensor device, payment service | Answers which entity the certificate represents. |
| Identifying attributes | Employee ID, device name, service name, identifying URI | Distinguishes the subject within an administrative domain. |
| Public key | RSA, EC key, or accepted signature algorithm | Enables verification of cryptographic proof from the private key holder. |
| Issuing authority | Internal CA, public CA, or dedicated CA | Attests the binding between attributes and key under the issuance policy. |
| Intended purpose | User, device, or service authentication | Constrains the context in which the certificate is permitted to be used. |
| Lifecycle status | Active, suspended, expired, revoked | Indicates whether the identity-certificate binding is still accepted. |

Crucially, an identity must be understood within a specific namespace. The string `gateway-01` may be unique within a single data center but not across the entire organization. The service name `payments` may appear in both testing and production environments. If a certificate contains only a short name without an administrative domain or context, relying parties may confuse subjects.

Therefore, an identity typically requires a stable, clearly scoped identifier, such as a fully qualified name, a URI, an organizational identifier, or a unique identifier issued by a governing authority.

## 2. Three Primary Identity Groups

### 2.1. User Identity

A user identity represents an individual or an account tied to an individual. A certificate may be used to authenticate a user when logging in, accessing internal systems, signing documents, or performing a transaction requiring cryptographic confirmation.

Potentially relevant attributes:

- A unique user identifier within the organization.
- Display name or legal name, if required by policy.
- Managing unit or organization.
- Verified email address, if used as an identifier.
- Role or purpose for which the certificate is issued.
- Validity period and contact information for lifecycle management.

A display name is not always a good identifier. Multiple people may share the same name; names may change upon marriage or organizational transfer. A unique user ID issued by the management system is usually better suited for linking to accounts and logs. Personal attributes should be included in a certificate only when necessary, as certificates may be shared with many parties and retained for a long time.

Before issuing a user certificate, the organization needs to verify that the subscriber actually controls the account or has the right to request a certificate for that identity. The process may rely on in-person verification, identity verification already performed by the organization, manager approval, or a multi-step enrollment mechanism. The level of verification must be commensurate with the consequences if a certificate is misissued.

A user certificate does not itself prove that the person is directly operating the keyboard at the moment of connection. It proves the right to use the corresponding private key. If the key is stored on a shared device, copied, or used by an intermediary service, appropriate additional controls are needed to attribute actions to the individual.

### 2.2. Device Identity

A device identity represents a managed asset or piece of hardware, such as a computer, server, work phone, network device, sensor, or industrial controller.

Identifying attributes may include:

- Asset tag or device ID managed by the organization.
- Device type and administrative group.
- Device name within the management domain.
- Manufacturer or product line, if needed.
- Hardware identifier or device enrollment information.
- Management status, logical location, or permitted operating environment.

Not all hardware attributes are suitable as long-term identifiers. IP addresses, network addresses, or hostnames can change. Serial numbers can be cloned or unprotected. A stable identifier issued by the device management system, linked to the asset record and trustworthy enrollment evidence, is usually easier to govern.

A device certificate issuance process may require the device to prove control of a private key generated in a protected environment. The organization may combine enrollment information, device posture verification, asset inventory checks, or hardware attestation according to policy. However, a device holding a valid certificate does not mean the device is in a secure state, up to date, or uncompromised. Those states must be evaluated by separate management and monitoring mechanisms.

When a device is lost, decommissioned, transferred in ownership, or leaves management scope, the certificate needs to be revoked or no longer accepted per process. Merely renaming a device or deleting its management record without handling its certificate can leave behind a credential still trusted by other parties.

### 2.3. Workload Identity

A workload is a component that performs work in a system, such as a payment processing service, scheduler, synchronization job, automated task, background service, or a component communicating across systems. A workload identity represents the function or deployment instance of that component, not necessarily the physical host running it.

Identifying attributes typically reflect:

- The organization or administrative domain owning the workload.
- The service or function name.
- The environment, such as development, testing, or production.
- The namespace, service group, or deployment domain.
- The communication role, such as calling service or receiving service.
- Version or deployment scope when differentiation is needed.

An identifier like `service-payments` may be insufficient. The system needs to distinguish the payment service in a testing environment from the production service, or distinguish two workloads with the same name belonging to different administrative groups. A URI-formatted identifier or structured namespace can help express the scope clearly, for example:

```text
urn:example:org:finance:prod:service:payments
urn:example:org:finance:test:service:payments
```

This is an illustrative example of how to structure names; organizations should use their own namespace conventions or an appropriate workload identity standard.

Workloads are often created, scaled, replaced, or terminated automatically. Consequently, the certificate lifecycle must support automated issuance, appropriately short validity periods, key rotation, and rapid revocation. A certificate tied to a fixed host may be unsuitable if the workload continuously moves across nodes or is deployed in clusters.

It is also important to distinguish a workload identity from the identity of the host running the workload. A single host may run multiple workloads, each with different permissions and access scopes. If all workloads share the host's certificate, relying parties cannot distinguish which component made a request, and revoking one workload's access could affect the entire host.

## 3. Comparing the Three Identity Models

| Criterion | User | Device | Workload |
|---|---|---|---|
| Represented entity | Individual or personal account | Managed asset/hardware | Service or execution component |
| Initial verification source | HR records, accounts, subscriber verification process | Asset inventory, device enrollment, hardware attestation | Service catalog, orchestration system, workload owner |
| Stability | May change when user changes roles or leaves organization | Tied to asset lifecycle; hardware may be replaced | May change frequently with deployments and scaling |
| Typical usage | Login, signing, or transaction confirmation | Device authentication, network or service access | Service-to-service authentication and automated communication |
| Notable risks | Misissuance to wrong person, key copying, account compromise | Lost device, tampering, spoofed hardware identifier | Shared identity, cross-environment misissuance, keys persisting after workload termination |
| Lifecycle management | Following user status changes | Following enrollment, inventory, and asset condition | Following deployments, versions, jobs, and service state |

A system may require all three identity types within the same flow. For example, a user accesses from a registered device to call an internal workload. Each entity may need its own certificate and be authenticated under its corresponding policy. A valid user certificate does not automatically make the device a managed device; nor does a device certificate automatically grant permissions to every workload running on it.

## 4. Binding Identity to a Public Key

To issue a certificate, a CA must have grounds to bind a verified identity to a public key. A general process may include the following steps:

1. **Subject enrollment.** A user, device, or workload owner submits a certificate request through an authorized workflow.
2. **Identity verification.** The RA or competent authority checks evidence showing the subject is indeed the entity for which issuance is requested.
3. **Public key generation or submission.** The key is generated by the subject or a key management environment. The private key must be protected and must not be sent to the CA.
4. **Proof of possession.** The enrollment process may require cryptographic proof confirming the requester can use the corresponding private key.
5. **Issuance policy enforcement.** The system checks namespace, subject type, purpose, validity period, algorithms, and other conditions.
6. **Certificate issuance.** The CA constructs the certificate containing the public key, identity attributes, and appropriate extensions, then signs the certificate.
7. **Recording and management.** The issuance record is linked to the subject, key, certificate, validity period, and lifecycle status.

Proof of possession of the private key during enrollment and proof of possession during an authentication session are related but serve different moments in time. A party may prove the right to use a key at enrollment, yet the system must still authenticate the connecting party in each session under the appropriate protocol.

A CA should not infer identity solely from a name submitted by the requester. If someone can self-assert `administrator` or a workload can self-assert a sensitive service name without enrollment authorization checks, the CA could issue a certificate to the wrong entity. Issuance must be based on verified authority within the corresponding namespace.

## 5. Representing Identity in X.509 Certificates

X.509 provides multiple fields and extensions to represent subject information. Field selection depends on the identity type, certificate profile, and relying party policies.

### Subject Distinguished Name

The Subject field contains a Distinguished Name (DN), which may include attributes such as Common Name (CN), Organization (O), Organizational Unit (OU), Country (C), and other components. A DN can be useful in internal PKI environments with clear naming rules.

However, CN should not be treated as the sole identifier source for all purposes. Names can collide, change, or be interpreted differently across systems. For hostname verification, modern rules rely on Subject Alternative Name (SAN) rather than CN alone.

### Subject Alternative Name

SAN can contain multiple GeneralName types, for example:

- `dNSName`: DNS name.
- `iPAddress`: IP address.
- `uniformResourceIdentifier`: URI.
- `rfc822Name`: email address.
- `directoryName`: distinguished name.
- `otherName`: custom-typed identifier.

For users, SAN may carry an email address or an identifier conforming to the profile. For devices and workloads, a DNS name, URI, or otherName may be more appropriate, provided there are clear namespace and verification rules. An email address should not be used as the sole identifier if the address can be reassigned to another person or change over time.

### Purpose-Constraining Extensions

Key Usage and Extended Key Usage restrict how a certificate may be used. Basic Constraints specifies whether the certificate may act as a CA. Certificate Policies can represent issuance policies. Name Constraints restricts the namespaces for which a subordinate CA is permitted to certify subjects.

These extensions do not verify initial identity on their own. They describe constraints and purposes that relying parties must enforce after the certificate is issued. The CA must set them according to a profile appropriate for the subject type.

Examples of identifier mapping:

| Subject Type | Attributes That May Be Represented | What Must Be Verified |
|---|---|---|
| User | Stable identifier, verified email, or DN per policy | Does the enrolling subject control the account and have permission to request the certificate? |
| Device | Asset tag, DNS name, or device identifier in a URI | Is the device in the managed inventory and does it have appropriate enrollment evidence? |
| Workload | Service identifier URI, namespace, and environment | Was the workload deployed by an administrative domain authorized to issue that identity? |

Include only necessary attributes in a certificate. Certificates can be sent to many parties and stored in logs or audit systems. Including excessive personal information, internal codes, or data that enables cross-system subject correlation increases privacy risks.

## 6. Namespace, Uniqueness, and Enrollment Authorization

A namespace defines the scope within which an identifier has meaning and must be unique. An organization can partition namespaces by unit, environment, subject type, or administrative domain.

A namespace design should answer:

- Who has authority to create identifiers?
- Which identifiers must be unique and within what scope?
- Can an identifier be reused after a subject is deleted?
- Does the name change when the subject moves units or environments?
- How are testing and production environments distinguished?
- May a single CA issue certificates for all namespaces or only a subset?

Uniqueness must be controlled at issuance time and throughout the lifecycle. If a former employee's identifier is reassigned to a new hire, still-valid old certificates can cause confusion or allow the former party to continue being recognized as the new person. For workload identifiers, reusing a service name without managing versions and owners can allow an old or unauthorized workload to keep using the identity.

Enrollment authorization is just as important as uniqueness. A user must not be allowed to request a certificate for another administrative account; a device must not self-declare membership in a privileged asset group; a testing workload must not enroll for a production identity. The issuance process must verify that the requesting person or component is authorized to create an identifier in the corresponding namespace.

## 7. Identity and Certificate Lifecycle

Identities are not static. Users may join, transfer units, or leave the organization; devices may be repaired, transferred, or decommissioned; workloads may be deployed, scaled, replaced, or terminated. Certificates must keep pace with those changes.

```text
Subject enrollment
      |
      v
Verify identity and enrollment authority
      |
      v
Bind public key to identity
      |
      v
Issue certificate
      |
      v
Usage and monitoring
      |
      +------> Renew / rotate key
      |
      +------> Suspend when investigation is needed
      |
      +------> Revoke when no longer trusted
      |
      v
End of lifecycle / retain audit records
```

### Issuance

Issue certificates only after verifying identity, enrollment authority, and proof of key control in accordance with policy. Records must capture the subject, CA, purpose, validity period, public key or fingerprint, approver, and issuance timestamp.

### Renewal and Key Rotation

Renewal should not merely extend the validity of an old certificate automatically. Subject status, purpose, and policy should be re-evaluated. Key rotation helps limit the impact when a key is at risk of compromise or when algorithms must be changed. For short-lived workloads, automatically issuing new certificates and retiring old identities may be more suitable than manual renewal.

### Suspension and Revocation

When a user leaves the organization, a device is lost, a workload terminates, or a private key is suspected of compromise, the organization needs to stop accepting the associated certificate. Depending on the system, it may suspend enrollment rights, revoke the certificate, update status in the identity system, or perform multiple actions concurrently.

Certificate revocation is a change in the trust status of the certificate. It does not delete already-distributed copies of the certificate, nor does it automatically erase the private key from a device. If a key is compromised, the key must be handled, a new key issued, and prior usage investigated.

### Recordkeeping and Auditing

Issuance and revocation records help trace who requested, who approved, which identity the certificate was issued for, and why status changed. Logs should avoid containing private keys, authentication secrets, or personal data beyond audit needs. Retention periods must align with applicable policies and obligations.

## 8. From Authenticated Identity to Authorization

Certificate authentication and authorization are two distinct decisions.

- Authentication verifies the certificate, trust chain, identity, intended purpose, and proof of key possession according to the protocol.
- Authorization evaluates whether the authenticated subject is permitted to perform a specific action on a specific resource.

For example, two workloads may both hold valid certificates issued by the same CA. One workload is permitted only to read data; the other is permitted to submit transactions. Being authenticated by the same CA does not give both workloads the same permissions.

An access policy may evaluate attributes such as:

- Authenticated subject identifier.
- Subject type: user, device, or workload.
- Roles, groups, or permissions granted by the governance system.
- Environment and resource scope.
- Device or workload posture/status.
- Purpose and context of the request.
- Time, risk level, or additional approval requirements.

All access permissions should not be embedded into certificates if permissions change frequently or depend on context. Certificates are generally suited to carrying relatively stable identifiers and constraints; permissions can be managed in a separate policy system and evaluated at access time.

## 9. Identity Misissuance Scenarios

### A User Receives Another Person's Certificate

A request is submitted from a compromised account or the verification workflow fails to check the subscriber. The certificate is structurally valid but binds the key to the wrong individual. Consequently, logs and access decisions may attribute actions to the wrong person.

Mitigation: verify the requester via a trusted identity source, enforce approval controls for sensitive certificates, record the approver, and revoke immediately upon detecting misissuance.

### An Old Device Continues to Be Trusted

A device is decommissioned, yet its certificate has not expired and has not been revoked. A copy of the private key or the old device can still produce valid authentication proof.

Mitigation: link certificates to asset records, automate revocation events when a device leaves management scope, and check certificate status at verification points.

### Workloads Sharing an Identity

Multiple independent workloads share a single certificate or key. When one workload is compromised, its access cannot be revoked individually without affecting the remaining workloads; logs also make it difficult to determine which component executed a request.

Mitigation: issue distinct identities per workload or per required deployment scope, restrict enrollment and key usage permissions, and rotate with the deployment lifecycle.

### Identifier Reuse

An old employee ID or service name is reassigned to a new subject while the old certificate remains valid. Two subjects may appear under the same identifier during the transition period.

Mitigation: do not reuse sensitive identifiers without a clear handover process; if reuse is unavoidable, ensure old certificates have expired or been revoked and all relying parties have updated their status.

## 10. Testing Identity Models and Issuance Policies

Testing should cover certificate issuance, verification, and lifecycle changes. A certificate with a valid CA signature is insufficient to prove that the issuance process verified the right subject.

| Test Case | Scenario | Expected Result |
|---|---|---|
| Valid user | Account is verified and subscriber has authority to request | Issue certificate with correct identifier and purpose |
| Unauthorized user | Subscriber requests a certificate for another account | Reject |
| Duplicate identifier | Two requests use the same identifier within a namespace | Reject or require controlled collision handling workflow |
| Enrolled device | Device has matching record and enrollment evidence | Issue certificate under device profile |
| Unmanaged device | Device is not in inventory or fails conditions | Reject |
| Workload in valid namespace | Workload is enrolled by an authorized owner | Issue identity in the correct environment |
| Workload in wrong environment | Testing workload requests a production identity | Reject |
| Wrong key | Proof of possession does not match requested public key | Reject |
| Wrong purpose | Certificate lacks appropriate Key Usage/EKU | Do not accept for that role |
| Name reuse | New subject requests an identifier tied to a still-valid certificate | Reject or handle under controlled handover workflow |
| User leaves organization | Account transitions to a disallowed state | Revoke or stop accepting certificate per policy |
| Lost device | Device record transitions to lost or compromised state | Revoke certificate and handle associated key |
| Workload terminated | Deployment or job has been deleted | Revoke or invalidate workload identity |
| Revocation unavailable | Certificate status check endpoint is temporarily unreachable | Apply defined fallback policy accurately |
| Authentication succeeds but lacks permission | Valid identity requests an out-of-scope action | Deny action |

Beyond the test cases above, verify that:

- Each subject type has a clear namespace and naming rules.
- Enrollment authority is restricted by role and administrative domain.
- Attributes in the certificate are sufficient for identification without unnecessary personal data.
- Certificates are issued with proper validity periods and purposes.
- Private keys are protected and not written to records or logs.
- Identity change events are propagated to the issuance system and verification points.
- Revocation and key rotation are tested end to end.
- Logs can trace issuance, usage, and revocation without exposing secrets.

## 11. Identity Model Design Checklist

Before building a certificate issuance policy, answer:

1. Does the certificate represent a user, device, or workload?
2. Which data source is considered authoritative for that identity?
3. Who is permitted to enroll or request a certificate?
4. What evidence verifies the subject and the right to use the key?
5. Within which namespace must the identifier be unique?
6. Which attributes belong in Subject or SAN, and which should remain in a separate management system?
7. Which Key Usage, EKU, and Certificate Policies fit the purpose?
8. How should certificate validity align with the subject's lifecycle?
9. Which events trigger suspension, revocation, or key rotation?
10. How do relying parties obtain updated revocation status?
11. Where are access permissions decided after identity is authenticated?
12. Are there tests for misissuance, duplicate identifiers, name reuse, and end-of-lifecycle subjects?

## Conclusion

An identity model defines who or what component a certificate represents, which namespace it belongs to, and what evidence governs its issuance. Users, devices, and workloads have distinct characteristics, verification sources, and lifecycles; they should not be collapsed into a single shared identity when accountability and access permissions must be separated.

A CA should bind a public key to an identity only after verifying enrollment authority and applying the proper certificate profile. Subject, SAN, and extensions must express appropriate identifiers, purposes, and constraints. When a subject's state changes, certificates and keys must be renewed, rotated, or revoked according to lifecycle rules. Finally, authentication proves identity under a trust policy; authorization must still decide separately which actions the subject is permitted to perform.

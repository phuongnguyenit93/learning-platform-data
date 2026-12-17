# Rules for Setting Subject, SAN, and Verifying Identifier Ownership

## Objectives

A digital certificate binds a public key to one or more identifiers. For a server certificate, the identifier may be a DNS name or an IP address. For a user certificate, the identifier may be an account name or an email address. For devices and services, the identifier may be a URI or a value belonging to an organization-managed namespace.

Writing a name into a certificate request does not prove the requester has the right to use that name. If a CA issues certificates based solely on self-declared content from the requesting party, someone could obtain a certificate for another party's domain, organization, or device. Therefore, the certificate issuance policy must clearly specify which identifiers are allowed in Subject and Subject Alternative Name (SAN), what evidence is used to verify identifier control, and who is authorized to request certificate issuance or renewal.

This lesson falls within the scope of SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: understanding digital certificate authentication and related factors. The content presents general security principles, independent of programming languages or deployment platforms. After this lesson, you will be able to:

- Distinguish Subject Distinguished Name and Subject Alternative Name.
- Select the appropriate SAN identifier type for hosts, IPs, emails, URIs, users, or devices.
- Understand why Common Name should not be used as a substitute for SAN in modern hostname verification.
- Distinguish proving identifier control from proving possession of a private key.
- Determine the evidence that must be collected before a CA issues a certificate.
- Evaluate CSRs, verification workflows, name normalization rules, and certificate misissuance risks.
- Design appropriate renewal, identifier change, and revocation policies.

## 1. What Do Subject and SAN Represent?

In an X.509 certificate, Subject describes the entity to which the certificate is issued. Subject is typically represented as a Distinguished Name (DN), consisting of one or more attributes such as Common Name (CN), Organization (O), Organizational Unit (OU), Country (C), and other naming attributes.

SAN is the Subject Alternative Name extension. It contains alternative or primary identifiers that relying parties need to verify, such as:

- Host DNS names.
- IP addresses.
- Email addresses.
- URIs identifying a service or subject.
- Other identifier forms represented using otherName under the applicable profile.

Subject and SAN are not self-verifying evidence. They are identifying data placed in the certificate contents and signed by the CA. The receiving party must verify the signature, trust chain, intended usage, and match identifiers according to the corresponding protocol or policy.

### Subject Distinguished Name

A DN may contain multiple attributes, for example:

~~~text
C = VN
O = Example Organization
OU = Platform Operations
CN = api.example.test
~~~

DN attributes help describe a subject within an administrative context. However, they do not inherently guarantee global uniqueness. Two organizations can share the same name; a CN string may be insufficient to uniquely identify a host; OU typically carries meaning only within internal naming systems.

When a CA places an organization or unit name in Subject, the CA must verify that information according to its issuance policy. A requester writing an organization name into a CSR is not evidence that the requester represents the organization.

### Subject Alternative Name

SAN is used to represent the identifiers that applications or protocols must inspect. A server certificate may contain multiple DNS names if the server serves multiple valid names. A device certificate may use a URI or otherName according to an agreed identifier profile.

Illustrative example:

~~~text
Subject:
  O = Example Organization
  CN = api.example.test

Subject Alternative Name:
  DNS: api.example.test
  DNS: api.internal.example.test
  IP Address: 192.0.2.20
  URI: spiffe://example.test/ns/payments/sa/api
~~~

This is an example of representation format. Placing a name in SAN is valid only when the CA has verified that the requester has authority to request a certificate for that identifier and the identifier matches the intended purpose.

### Can Subject Be Empty?

In the X.509 PKIX profile, Subject may be empty if the certificate uses SAN to carry the subject identifier and SAN is marked critical per the corresponding rules. If Subject is non-empty, DN attributes and SAN may appear together. Representation must follow the certificate profile and CA policy.

One should not assume that an empty Subject means a certificate lacks an identity. Certain certificate types specify identity primarily via SAN or a dedicated extension.

## 2. Choosing the Appropriate SAN Type for an Identifier

Each SAN type has its own representation and verification rules. A name string should not simply be placed into any SAN type just because it looks convenient.

| SAN Type | Used to Represent | Example | Typical Matching Method |
|---|---|---|---|
| dNSName | DNS name | api.example.test | Match against the DNS name the client intends to access |
| iPAddress | IP address | 192.0.2.20 | Match IP address as address bytes/value, not as a DNS string |
| rfc822Name | Email address | operator@example.test | Match email address per verification policy |
| uniformResourceIdentifier | URI | spiffe://example.test/ns/payments/sa/api | Match scheme, authority, and components per URI profile |
| otherName | Extensible typed identifier | Device identifier under an agreed OID | Apply rules specific to the identifier profile |

### DNS Name

SAN of type dNSName is commonly used for server certificates. If a client connects to api.example.test, it needs to verify the certificate has a matching DNS identifier according to protocol rules.

A certificate with CN equal to api.example.test but without a matching DNS SAN may be rejected by clients following modern hostname verification rules. Accordingly, server certificate issuance policies should place verifiable DNS names in SAN.

### IP Address

If a client connects by IP address, the certificate needs a corresponding SAN of type iPAddress. An IP value written as text inside dNSName or CN is not equivalent to an IP-address-typed SAN.

For example, a client connecting directly to 192.0.2.20 needs to match the iPAddress SAN. If the client connects via api.example.test, it matches the DNS name. The same server may require both SAN types if both access methods are supported.

### Email Address

SAN of type rfc822Name may be used to represent an email address. The CA must verify the requester controls the mailbox or holds authority to request a certificate for that address under policy. Controlling a mailbox does not automatically prove an individual's legal identity or authority to represent an organization.

### URI and Service Identifiers

URI SANs can represent workload, service, or entity identifiers in a system with clear naming rules. The issuing party and verifying party must agree on:

- Which schemes are permitted.
- Which namespaces or authorities are managed.
- Who holds authority to issue identifiers in that namespace.
- How URIs are normalized and matched.
- Which components carry security meaning and which are purely descriptive.

Two URIs should not be treated as equivalent simply because they share a substring. Matching rules must follow the specific identifier profile; arbitrary string comparison can cause confusion regarding namespace or ownership.

## 3. Common Name Does Not Replace SAN in Hostname Verification

Common Name is an attribute in Subject DN. In older systems, some clients used CN to look up the hostname when SAN was absent. Modern TLS service verification rules rely on matching identifiers in SAN; new systems should not be designed around falling back to CN.

Key reasons:

- Subject DN may contain numerous administrative attributes, not all of which are host identifiers.
- CN lacks an explicit identifier-type structure like dNSName or iPAddress.
- A single certificate can represent multiple DNS names, IPs, or URIs.
- Legacy clients and libraries may handle CN differently, leading to inconsistent verification results.
- Using CN instead of SAN blurs the boundary between subject description and the service identifier to match.

Server certificate issuance policies should require appropriate SANs and not rely on CN to compensate for missing or incorrect SANs.

### Wildcard DNS Names

Wildcards may be used in some server certificate profiles, for example *.example.test. However, a wildcard does not mean every name at every depth underneath is matched. Hostname verification rules typically restrict wildcards to the leftmost label and apply protocol-specific conditions.

For example, *.example.test may match api.example.test under applicable rules, but should not be assumed to match v1.api.example.test. Overly broad wildcards such as *.test or patterns spanning multiple distinct administrative boundaries should also not be permitted.

Wildcards expand the scope of names a single key can represent. If the private key is compromised, the impact can spread across many hostnames. Therefore, issue wildcards only when the need is clear, the scope is tightly governed, and key protection processes are sufficiently strong.

## 4. Verifying Identifier Control

When a party requests a certificate, the CA must verify they have the right to request a certificate for the identifiers in Subject and SAN. Verification methods depend on the identifier type and required assurance level.

Crucial point: **identifier control is not the same as private key possession**. These two must be proven separately.

- Verifying identifier control answers: does the requester have the right to use this DNS name, email address, organization identity, or device identifier?
- Proof of Possession (PoP) answers: does the requester control the private key corresponding to the public key included in the request?

Someone can generate a key pair and sign a CSR successfully yet lack authority to request a certificate for api.example.test. Conversely, an administrator may control a domain name yet must still ensure the private key is generated and stored by the exact system or device that will use the certificate.

### Verifying DNS Name Control

Common methods include:

**DNS challenge:** The CA asks the subscriber to create a TXT record or verification value under the domain name. The CA queries DNS to verify the challenge value is published correctly. This method fits when the subscriber has authority to manage the DNS zone.

**HTTP challenge:** The CA asks the subscriber to place a challenge payload at a specified path on the domain's server. The CA accesses the corresponding URL and verifies the content. This method proves control of the endpoint serving the domain under the challenge conditions; it must be protected against unintended redirects or misconfiguration.

**Verification via administrative channel:** An organization may use a domain management system or internal approval workflow to confirm the requester is permitted to obtain a certificate for that name.

These methods prove control over the domain or corresponding infrastructure at the time of verification. They do not necessarily prove legal ownership of the domain, the individual identity behind the request, or permanent control.

### Verifying Email Addresses

To issue a certificate for an email address, the CA may send a verification code or require a response to that mailbox. The requester must complete the challenge within a specified timeframe.

Mailbox verification proves access to the mailbox at the time of the challenge. If the certificate needs to assert individual identity or organizational role, the CA needs additional identity verification or representation authority verification as appropriate. Legal identity should not be inferred solely from the ability to receive email.

### Verifying Organizations and Individuals

For certificates whose Subject contains an organization name or individual identifier, the CA may need to verify:

- The existence of the organization via authoritative data sources.
- Legal name, address, or organization registration code.
- Whether the requester has representation authority or delegation.
- The relationship between the requester, organization, and domain or service listed in the certificate.
- Whether supporting documents or approvals remain valid at issuance time.

Verification depth depends on the certificate profile and the assurance level required by the system. Not every certificate bearing an Organization field should be assumed to have undergone organizational identity verification at the same level.

### Verifying Devices and Workloads

For devices or workloads, identifiers may be generated by an asset management system, device provisioning platform, workload identity system, or internal governing authority.

The workflow should verify:

- The device or workload is already registered in the management system.
- The person or service requesting the certificate is permitted to represent that device.
- The requested identifier belongs to an organization-controlled namespace.
- The public key is bound to the correct device or workload.
- Device revocation and replacement update certificate status accordingly.

If a device is provisioned automatically, one must not rely solely on a serial value self-reported by the device. There must be a root of trust for that information, such as a secure enrollment workflow, hardware attestation, or provisioning data signed by the management system.

## 5. A CSR Is a Request, Not Proof of Rights to Every Name

A Certificate Signing Request (CSR) is a certificate signing request created by the requesting party. A CSR typically contains a public key, a proposed Subject, and possibly proposed extensions such as SAN. The CSR is signed with the corresponding private key to prove the creator controlled that key at the time the request was created.

A typical workflow:

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant CA as CA / Enrollment System
    participant V as Identifier Verifier

    R->>R: Generate key pair
    R->>CA: Submit signed CSR
    CA->>CA: Validate CSR structure and signature
    CA->>V: Request Subject and SAN verification
    V-->>CA: Return verification result and verified scope
    CA->>CA: Enforce issuance policy
    CA-->>R: Issue or reject certificate
~~~

The CA must distinguish three questions:

1. Is the CSR structurally valid and properly signed?
2. Is the requester authorized to request a certificate for each identifier?
3. Are the requested identifiers, purpose, and attributes permitted by CA policy?

The CSR signature supports only the first question regarding private key control. It does not prove the requester controls the domain name or represents the organization listed in Subject.

### Do Not Blindly Copy Subject and SAN from a CSR

A CSR is requester-supplied data. A CA must not automatically sign all proposed Subject, SAN, Key Usage, or EKU fields without checking policy.

A secure certificate issuance workflow should:

- Authenticate the identity of the submitting account or entity.
- Verify each requested identifier.
- Confirm the requester has authority to request that certificate type and purpose.
- Include in the certificate only verified names permitted by policy.
- Apply Key Usage, EKU, Basic Constraints, and validity period per the CA's profile.
- Record the issuance decision and necessary verification evidence.

The CA may ignore or overwrite CSR-proposed extensions with profile-defined values. Being able to sign a CSR does not allow a requester to grant themselves CA authority, choose arbitrary EKUs, or add third-party names.

## 6. Identifier Normalization and Matching

Identifiers can be represented in multiple forms. If the certificate issuance system and verification system normalize differently, they may interpret one string in two different ways. This creates risks of false verification or allowing a lookalike name to be treated as valid.

### DNS and Internationalized Names

DNS names may appear in Unicode form or DNS-compatible ASCII form via IDNA rules. Systems must agree on how to convert, validate, and store names before issuance.

Issues to consider:

- Convert internationalized names to A-label form per appropriate rules.
- Normalize DNS name casing.
- Handle trailing dots denoting fully qualified domain names.
- Do not strip or arbitrarily transform DNS labels.
- Detect visually similar characters (homoglyphs) that could cause confusion.
- Apply consistent wildcard rules on both the issuing and verifying sides.

Do not write custom name-matching algorithms based on stripping characters or arbitrary string comparisons. Use normalization and verification rules defined by protocol profiles or trusted libraries.

### IP Addresses

IPv4 and IPv6 addresses have multiple textual representations. SAN iPAddress holds the address value in address data form, not as a DNS string. Verifying parties should compare address values per protocol rules, avoiding comparing two text strings that may represent the same address differently.

### URI

URIs have components such as scheme, authority, path, query, and fragment. The identifier profile must define which components are significant and how matching works. Do not arbitrarily change casing, percent-decode, or normalize paths because those operations can change the meaning of an identifier within a specific namespace.

### Distinguished Name

A DN may contain multiple Relative Distinguished Names and attributes. The textual representation of the same DN may vary depending on display and normalization rules. When comparing DNs, do not simply compare displayed strings visually; use X.509/LDAP comparison rules appropriate for the context.

## 7. Name Constraints and CA Scope Limits

In addition to verifying each requested name, a PKI may enforce Name Constraints to restrict the namespaces for which an intermediate CA is permitted to issue certificates.

For example, an internal CA may be constrained to issue certificates only for names under example.test or a defined URI namespace. When a path contains Name Constraints, the relying party must check whether identifiers in the end-entity certificate fall within the permitted scope.

Name Constraints and verifying identifier control address two different layers:

- The CA checks whether the requester is authorized to request specific identifiers.
- Name Constraints restricts which identifiers that CA or PKI branch is allowed to represent in a trust path.

Name Constraints does not replace checking identifier control. A name falling within a CA's permitted scope does not mean every CSR submitter has the right to request that name.

Similarly, a certificate with syntactically valid SANs may still be rejected if a name falls outside Name Constraints, fails EKU requirements, or violates trust anchor policies.

## 8. Renewal, Identifier Changes, and Revocation

Control over an identifier can change over time. A domain may transfer to another managing entity, an employee may leave the organization, a device may be lost, or a workload may be deleted. An issued certificate must not be treated as permanent proof that the current subject still holds rights to the identifier.

### Renewal

Upon renewal, the CA must determine whether policy requires re-verifying identifiers. One should not assume that previously issued certificates mean the current requester is still entitled to renew.

Depending on identifier type and certificate validity period, it may be necessary to:

- Re-execute DNS or email control challenges.
- Confirm the account or organizational relationship remains active.
- Check that the device or workload is still registered.
- Check whether the old key continues to be used or has been rotated.
- Confirm the requester still holds issuance authority within that namespace.

### Changing SAN

If SAN entries need to be added, removed, or changed, that alters the identifier scope represented by the certificate. The CA must verify the new identifiers and check request authority for each name. One verified SAN must not be treated as proof for other SANs in the same certificate.

For example, control of api.example.test does not prove control of admin.example.test or a name in another domain. Each name must be checked per policy.

### Revocation

A certificate may need to be revoked when:

- The private key is compromised or suspected of unauthorized use.
- The domain or account is no longer under the subject's control.
- The device is lost, replaced, or decommissioned from the system.
- The requester is no longer authorized to represent the organization.
- The certificate was issued with wrong identifiers or wrong purpose.
- The CA discovers invalid verification evidence or fraudulent behavior.

The revocation workflow must define who has authority to request revocation, how requests are verified, how status is updated, and how relying parties are notified.

## 9. Risks of Inadequate Identifier Verification

### Domain Misissuance

If a CA checks only the CSR signature without verifying DNS name control, a requester can obtain a certificate for someone else's domain. Then, if the attacker's private key is used on a spoofed endpoint and clients trust that CA, the certificate can facilitate a server impersonation attack.

### DNS or Verification Infrastructure Compromise

A party temporarily controlling DNS can complete a domain verification challenge. Therefore, CAs and organizations must protect DNS accounts, restrict record modification permissions, log changes, and detect anomalous modifications. HTTP challenges also require protecting servers, paths, and the mechanism deploying challenge content.

### Lookalike Name Confusion

Unicode names or domains with homoglyph characters can deceive administrators or users. Enrollment workflows should display identifiers in normalized form and may add warnings for confusable names.

### Over-Privileged CSR Requests

A CSR may request multiple SANs, wildcards, EKUs, or CA attributes. If a CA signs verbatim without checking, the certificate may carry broader privileges than the requester is allowed. The CA must enforce appropriate profiles and allowlists.

### Reusing Verification Evidence

A replayed old challenge can be misused to prove control at a new point in time. Challenges should be random, bound to a specific request, short-lived, and accepted only once per workflow. The system must prevent an old response from being used for another name or account.

### Confusing Identity with Access Permissions

A certificate proves a key is bound to an identifier under issuance policy. It does not automatically grant access to every resource. Applications must map the authenticated identifier to corresponding roles, groups, tenants, or authorization policies.

## 10. Example Certificate Issuance Policy Design

Suppose an organization operates the following services:

- api.example.test is a public API.
- billing.example.test is an internal payment service.
- A workload has a URI identifier within the organization's namespace.
- Employees may be issued client authentication certificates.

A policy can be designed as follows:

| Certificate Type | Permitted Subject / SAN | Evidence to Verify | Additional Rules |
|---|---|---|---|
| Public server | DNS SAN for registered hostname | DNS control or accepted domain verification method | EKU serverAuth; validity period per profile |
| Internal server | DNS SAN in internal namespace | Name administration rights and service owner approval | Limit CA and name scope |
| Workload | URI SAN in managed namespace | Workload is registered and authorized to request identifier | Bind key to workload; revoke when workload is deleted |
| Employee | Email SAN or user identifier per profile | Identity proofing and relationship with organization | EKU clientAuth if appropriate; revoke upon loss of status |

This is only a design example. Actual verification levels and SAN types must comply with organizational standards, regulations, and policies. Not every certificate needs a Subject containing an individual or organization name; some systems rely primarily on SAN or internal identifiers.

### Certificate Issuance Decision Flow

~~~mermaid
flowchart TD
    Start["Receive request / CSR"]
    Parse["Check CSR structure and signature"]
    Identity["Verify account and request authority"]
    Names["Verify each Subject / SAN"]
    Policy["Check profile, purpose, and scope"]
    Issue["Issue certificate"]
    Reject["Reject or request additional info"]
    Start --> Parse
    Parse -->|"Invalid"| Reject
    Parse -->|"Valid"| Identity
    Identity -->|"Insufficient authority"| Reject
    Identity -->|"Authorized"| Names
    Names -->|"Unverified name present"| Reject
    Names -->|"Valid names"| Policy
    Policy -->|"Policy violation"| Reject
    Policy -->|"Meets requirements"| Issue
~~~

The workflow shows that the CSR signature is only one step. The CA must check request authority, each identifier, and the profile before issuance.

## 11. Checklist for Reviewing Subject, SAN, and Identifier Control

Before issuing or accepting a certificate, check:

- [ ] What is Subject used for and does it need to contain a DN?
- [ ] Are verifiable identifiers placed in the right SAN types?
- [ ] Are DNS names, IP addresses, emails, URIs, or otherNames represented using the right type?
- [ ] Does hostname verification rely on appropriate SANs without depending on CN fallback?
- [ ] Are wildcards scoped tightly without covering unintended namespaces?
- [ ] Is the requester authorized to request each specific SAN?
- [ ] Is evidence of control over DNS, email, organization, device, or workload still valid?
- [ ] Does the CSR have a valid signature proving control of the corresponding private key?
- [ ] Does the CA enforce its own profile rather than blindly copying extensions from the CSR?
- [ ] Are names normalized per appropriate rules and checked against Unicode confusion?
- [ ] Do Name Constraints and CA policies restrict the right namespaces?
- [ ] Do renewals or SAN changes require re-verification?
- [ ] Is there a revocation workflow when identifier control or private key control is lost?
- [ ] Do applications separate identity authentication from authorization decisions?

## 12. Analysis Exercise

An operations team requests certificate issuance for the following identifiers:

1. api.example.test
2. 192.0.2.40
3. operator@example.test
4. spiffe://example.test/ns/finance/sa/settlement
5. *.example.test

Determine:

- Which SAN type should each identifier be placed into?
- What evidence proves the requester is entitled to request each identifier?
- Who manages the namespace or resource the identifier represents?
- If the CSR has a valid signature but the submitter does not control the domain, how should the CA decide?
- If the requester controls the domain but the private key was generated by another system, what must be verified to bind the right key to the right subject?
- Does the wildcard expand representation scope unnecessarily?
- When a domain or workload is transferred to another subject, how should the current certificate be handled?

**Self-check hints:**

- DNS names use dNSName; IP addresses use iPAddress; email addresses use rfc822Name; URIs use uniformResourceIdentifier; wildcards are DNS patterns subject to hostname verification rules.
- A CSR signature proves private key control, not DNS name, mailbox, or URI namespace control.
- The CA must verify authority to request each identifier and issue only approved SANs.
- When identifier control changes, evaluate revoking or issuing a new certificate rather than letting the old certificate continue representing the previous subject.

Subject and SAN define the identifiers a certificate claims to represent. The CA must verify the requester has the right to use each identifier and authority to request a certificate for that purpose. A CSR signature proves only control of the corresponding private key; it does not replace DNS, email, organization, device, or namespace verification. When these steps are kept distinct, certificates bind the right key to the right identifiers and the trust scope intended by the system.

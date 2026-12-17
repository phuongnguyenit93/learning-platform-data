# Public PKI, Internal PKI, and Self-Signed Certificates

Public Key Infrastructure (PKI) provides an organized way to bind public keys to identities, distribute certificates, and maintain trust throughout the key lifecycle. There are multiple PKI deployment models. Three common choices are public PKI, internal PKI, and self-signed certificates.

These models differ in who manages the CA, how relying parties recognize a trust anchor, the scope of identities certified, operational workflows, and revocation mechanisms. One cannot conclude that one model is always more secure than the others from its name alone. Actual security depends on how trust is established, CA key protection, identity verification, purpose constraints, and lifecycle management.

This lesson presents the models at the conceptual level, independent of programming languages, operating systems, and deployment platforms. After this lesson, you will be able to:

- Explain the roles of PKI and trust anchors in certificate authentication.
- Distinguish public PKI, internal PKI, and self-signed certificates.
- Distinguish self-signed root CA certificates from self-signed end-entity certificates.
- Evaluate trust distribution, key management, issuance, renewal, and revocation.
- Select an appropriate model for a system's usage scope and risk profile.

## 1. PKI and Trust Models

PKI is a collection of roles, policies, processes, and cryptographic components supporting the creation, issuance, verification, and management of digital certificates. A PKI is more than a CA. It may also include:

- **Certificate Authority (CA):** verifies requests per policy and signs certificates.
- **Registration Authority (RA):** assists with verifying identity or authority before the CA issues a certificate. The RA may be a separate role or integrated into the CA workflow.
- **Subject:** the user, device, server, service, or organization represented by a certificate.
- **Relying party:** the party inspecting the certificate and deciding whether to accept the presented identity.
- **Trust store:** the location holding trust anchors accepted by a relying party.
- **Certificate status mechanisms:** such as Certificate Revocation Lists (CRLs) or the Online Certificate Status Protocol (OCSP), depending on policy.
- **Lifecycle processes:** key generation, enrollment, issuance, distribution, renewal, replacement, revocation, and record retention.

A certificate typically binds identifying information to a public key. The CA signs the certificate to protect its content and attest issuance under CA policy. When verifying, the relying party builds a certification path from the subject certificate to a trust anchor that it has already accepted.

**A trust anchor is a pre-established starting point of trust.** In a hierarchical PKI, the trust anchor is typically a root CA certificate or root CA public key information configured in the trust store. A root certificate's self-signed signature does not make it trustworthy on its own. Trust originates from the relying party receiving and accepting the trust anchor through a trustworthy process.

```text
             Trust anchor (Root CA)
                       |
                Intermediate CA
                       |
                Subject certificate
                       |
              Relying party
        builds and validates the path
```

Hierarchical models are common, but PKI can also use cross-certification between CAs, multiple trust domains, or federation mechanisms. Regardless of the model chosen, the relying party must know exactly which trust anchors are accepted and within what scope.

## 2. Public PKI

Public PKI is a model in which CAs provide certificates to subjects outside any single organization, under publicly disclosed or published issuance policies and terms. In web environments, public CAs may issue server certificates so browsers and applications can verify domain names.

### How Trust Is Established

Public CA trust anchors are included in trust stores controlled by software vendors, device makers, service providers, or administrators. When an application verifies a server certificate, it builds a path from the server certificate through intermediate CAs to a trust anchor accepted by the application.

Public CAs typically follow procedures to verify domain control or requested attributes. The level of identity verification depends on the certificate type and issuance policy. For instance, Domain Validation (DV) certificates verify domain control under the relevant procedure; this does not mean the CA has comprehensively verified the legal identity or trustworthiness of the organization operating the website.

### Advantages

- Enables authenticating services facing external users or partners without requiring each party to install a separate custom CA.
- Common trust stores already have mechanisms to distribute trust anchors across many environments.
- CA issuance procedures, technical requirements, and policies are usually published for users to evaluate.
- Suitable for public services needing to interact with large numbers of relying parties that have no direct administrative relationship.

### Limitations and Risks

- Certificate issuers may sit outside the direct administrative control of the relying user.
- A certificate signed by a public CA does not mean every piece of subject information was verified to the same level.
- A broad trust store scope may exceed the needs of a specific system.
- Misissuance, CA key compromise, or misconfiguration in the public ecosystem can affect many relying parties.
- Organizations must still manage their own private keys, renewals, revocations, and service configurations.

Public PKI is well suited when a server identity must be verified by many independent parties, especially for public services. It does not replace checking SAN, intended usage, certificate status, or proof of private key possession.

## 3. Internal PKI

Internal PKI is a PKI established by an organization or administrative domain to issue certificates for subjects within a controlled scope, such as employees, devices, servers, and internal services. An organization may operate the CA itself or contract a provider operating under the organization's policy and control.

### How Trust Is Established

The organization defines an internal trust anchor and distributes it to relying parties authorized to verify internal certificates. Distribution must occur over a trusted administrative channel with integrity verification and change control. If a party receives a forged trust anchor, it may accept certificates issued by an unintended CA.

A common architecture uses a strictly protected root CA—which may be kept offline—to sign one or more intermediate CAs. Intermediate CAs are segmented by purpose, environment, or administrative domain. This structure restricts issuance authority and reduces the need to use the root key in routine operations.

```text
                  Internal Root CA
                  (trust anchor)
                         |
             +-----------+-----------+
             |                       |
       Intermediate CA           Intermediate CA
       for devices               for services
             |                       |
       Device certificates       Service certificates
```

### Advantages

- Allows tailoring identities, approval workflows, and certificate purposes to specific requirements.
- Can issue certificates for internal names, devices, users, and services not present on the public Internet.
- Integrates with organizational personnel, asset, identity, and configuration management processes.
- Allows setting lifetimes, constraints, and revocation policies aligned with internal risk levels.

### Limitations and Risks

- The organization bears responsibility for protecting CA keys, distributing trust anchors, and operating the issuance system.
- Relying parties must be configured to trust the internal CA; without this step, certificates will not be accepted.
- Overly broad CA configuration can allow internal certificates to be accepted in unintended places.
- Compromise of an internal CA can affect many systems trusting that CA.
- Clear procedures are needed for departing personnel, decommissioned devices, replaced services, and compromised keys.

Internal PKI fits systems with clear administrative domains and internal subject certification needs. However, running your own CA does not automatically produce high security. Identity verification quality, key protection, role separation, and revocation capability determine real-world trustworthiness.

## 4. Self-Signed Certificates

A self-signed certificate is a certificate whose signature is created using the private key corresponding to the public key inside that same certificate. Self-signed certificates appear in two very different contexts: root CA certificates and self-signed end-entity certificates.

### Self-Signed Root CA

In a hierarchical PKI, root CA certificates are typically self-signed. This is normal: the root CA is the root of the certification path, and its signature can be checked using the public key in the certificate itself. However, relying parties trust the root CA only after the trust anchor is installed or accepted through a trustworthy channel.

Thus, a self-signed root certificate can serve as a valid trust anchor within an established policy scope. It is not trusted merely because it is self-signed.

### Self-Signed End-Entity Certificate

A self-signed end-entity certificate directly represents a user, device, server, or service and is signed using that subject's own private key. It typically lacks a path to a public CA or a pre-trusted internal CA.

To accept this certificate, the relying party must establish trust by another means, such as distributing the certificate or its fingerprint via an independent verified channel, configuring a dedicated trust anchor for the exact purpose, or using a carefully designed and operated key pinning mechanism.

Simply downloading a certificate from the very connection being verified and automatically trusting it does not solve the identity problem. An attacker can substitute their own certificate during a man-in-the-middle attack; the recipient has no independent basis to distinguish a genuine certificate from a forged one.

### Advantages and Limitations

- Can be simple for testing, isolated environments, or select cases with a small, tightly managed set of trusting parties.
- Requires no external issuing CA per certificate.
- Trust distribution and changes typically must be managed directly between parties.
- Revocation, key rotation, and scaling to more relying parties can become complex without centralized processes.
- As the number of subjects and verifying parties grows, distributing fingerprints and managing individual certificates creates operational burden.

Self-signed certificates are not inherently insecure. The core question is how relying parties establish trust, verify fingerprints, constrain usage scope, and handle key rotation and revocation.

## 5. Distinguishing Self-Signed Root CA Certificates from Self-Signed End-Entity Certificates

Both types may carry a self-signed signature, but their roles and usage differ.

| Criterion | Self-Signed Root CA Certificate | Self-Signed End-Entity Certificate |
|---|---|---|
| Role | Root point of a PKI domain | Directly represents an end subject |
| Authority to sign other certificates | May be permitted if Basic Constraints and policy allow | Must not be treated as a CA merely for being self-signed |
| Position in path | Usually the trust anchor or path root | Usually the leaf of a dedicated path or trusted directly |
| How trust is established | Distributed and accepted as a trust anchor | Verified and accepted directly under dedicated policy |
| Management | Protect root key, restrict issuance, manage intermediate CAs | Protect subject key, distribute trust, rotate keys, and revoke |

CA authority must not be inferred solely from a certificate being self-signed. The CA role must be expressed via appropriate certificate constraints and policies, and relying parties must validate paths according to verification rules.

## 6. Comparing the Three Options

| Criterion | Public PKI | Internal PKI | Self-Signed End-Entity Certificate |
|---|---|---|---|
| Who manages issuance? | Public CA under its policies | Organization or provider operating under internal policy | Subject or direct operator generates and distributes |
| Trust anchor | Distributed via public trust stores | Distributed within internal administrative domain | Certificate/key trusted directly or pinned per policy |
| Suitable scope | Public services, many independent verifying parties | Users, devices, and services within an organization | Testing or narrow environments with dedicated trust management |
| Process control | Dependent on CA policy and issuance rules | More direct organizational control | Subject/operator directly responsible |
| Trust distribution | Typically pre-present in common trust stores | Must be deployed to internal relying parties | Must be distributed and verified separately |
| Revocation and replacement | Via CA services and status mechanisms | Organization must operate its own processes | Requires mechanisms to update trust or block old certificates/keys |
| Key risk focus | CA trust, issuance procedures, relying party config | Protecting internal CA, trust anchor distribution, operations | Out-of-band verification, key rotation, revocation, and scaling |

Public PKI and internal PKI can often coexist. An organization may use public certificates for Internet services and internal PKI for devices or services on a private network. What matters is not mixing trust domains: each certificate type must be accepted in the right place, for the right purpose, and under defined policy.

## 7. How to Choose a Trust Model

Do not start with the question "which model is best?". Start with scope and verification needs.

### Relying Party Scope

- If many independent parties on the Internet need to verify the same server identity, public PKI is usually more convenient because common trust anchors are already distributed.
- If only subjects within an organization or administrative domain need mutual verification, internal PKI can provide better control over policies and identifiers.
- If very few parties are involved and a reliable independent channel exists to verify keys, self-signed end-entity certificates may serve narrow cases.

### Operational Capability

Assess whether the unit can protect CA keys, control approvers, distribute trust anchors, monitor expirations, revoke certificates, and respond if keys are compromised. If it cannot sustain those processes, operating a self-built PKI may introduce risk rather than reduce it.

### Sensitivity and Spoofing Impact

For high-sensitivity resources, strictly limit which CAs are trusted, which identifier types are accepted, which usage purposes are permitted, and how to handle unreachable certificate status. Also assess the impact if a subject private key or CA key is compromised.

### Scalability and Change

As the number of subjects or relying parties grows, manually distributing individual self-signed certificates becomes difficult to manage. A hierarchical PKI or certificate management service can reduce operational burden, provided issuance authority and trust anchors are well controlled.

## 8. Certificate Lifecycle and Operational Responsibilities

Whether choosing public PKI, internal PKI, or self-signed certificates, certificates must still be managed from creation through retirement.

1. **Key generation:** generate keys compliant with cryptographic policy; protect private keys and restrict usage permissions.
2. **Enrollment:** verify subject identity or representation authority; check request and certificate purpose.
3. **Issuance:** CA signs the certificate or subject generates a self-signed certificate under the chosen model.
4. **Distribution:** deliver certificate and needed chain to subject; distribute trust anchors to relying parties via a trusted channel.
5. **Verification:** verify trust chain, signatures, validity period, identifiers, intended usage, and proof of private key control.
6. **Renewal or replacement:** perform before expiration; optionally generate a new key pair per policy.
7. **Revocation or invalidation:** handle compromised keys, invalid subjects, lost devices, or misissued certificates.
8. **Termination:** remove old trust anchors or certificates from places no longer authorized to trust them, following a controlled transition plan.

Revoking a certificate and removing a trust anchor are two distinct actions. Revoking one subject certificate does not necessarily invalidate trust in the entire CA. Conversely, if a CA key is compromised, it may be necessary to remove or replace the trust anchor and re-evaluate all certificates issued by that CA.

## 9. Common Configuration Errors and Misconceptions

| Misconception or Error | Consequence | Prevention |
|---|---|---|
| Assuming every certificate signed by a public CA verifies organizational identity at a high assurance level | Overestimating what the certificate type attests | Check verification level and issued attributes |
| Automatically trusting any self-signed certificate received over a connection | Risk of accepting a man-in-the-middle attacker's certificate | Verify via an independent channel before trusting |
| Treating a self-signed signature as sufficient proof to trust a root CA | Risk of installing a forged trust anchor | Verify fingerprint/key via a trusted administrative channel |
| Installing internal trust anchors on too many parties | Expands CA blast radius beyond necessity | Restrict trust stores by domain, role, and purpose |
| Sharing one CA key across unrelated roles | One incident can impact multiple certificate domains | Separate CAs, issuance authority, and keys by scope |
| Lacking revocation and key rotation processes | Compromised certificates or keys continue to be accepted | Establish revocation, replacement, and status checking processes |
| Checking only CA chain while ignoring SAN/EKU | Accepting certificates with wrong identity or wrong purpose | Verify identity and purpose in context |
| Leaving old trust anchors active after migration | System continues accepting a retired trust domain | Plan removal, track, and verify trust store updates |

## 10. PKI Design Checklist

Before putting a PKI model into operation, confirm:

### Trust Model

- [ ] Scope of subjects and relying parties is clearly defined.
- [ ] Trust anchors are selected and distributed over trusted channels.
- [ ] Trusted CA scope is restricted by purpose and administrative domain.
- [ ] Self-signed root CAs are distinguished from self-signed end-entity certificates.

### Issuance and Key Protection

- [ ] Identity/authority verification procedures before certificate issuance are clear.
- [ ] CA private keys and subject private keys are protected according to their respective roles.
- [ ] CA issuance, approval, and administration privileges are appropriately separated.
- [ ] Subject/SAN, validity lifetime, Key Usage, and EKU match intended usage.

### Verification and Lifecycle

- [ ] Relying parties validate path, signatures, validity periods, and certificate status.
- [ ] Identifiers and intended usage are verified in real context.
- [ ] Processes exist for renewal, replacement, revocation, and compromised key handling.
- [ ] A plan exists to replace trust anchors or CAs during migration.
- [ ] Adequate logging and monitoring exist for incident investigation.

## 11. Self-Assessment Scenarios

**Scenario 1: A public service must be verified by many browsers and applications not under the organization's administrative control.** Which model is typically convenient?

Public PKI is typically appropriate because public CA trust anchors are already distributed across common trust stores. The service must still properly configure its certificate, identifiers, and private key.

**Scenario 2: An organization wants to issue certificates for devices and services operating solely within its private administrative domain.** Must it use a public CA?

No. Internal PKI may be a better fit if the organization can protect the CA, verify device/service identities, and securely distribute the trust anchor to verifying parties.

**Scenario 3: A root CA certificate is self-signed.** Is this certificate untrustworthy because it is not signed by another CA?

No. Root CAs are typically self-signed and can serve as trust anchors. What decides trust is whether relying parties have verified and accepted that trust anchor through a trustworthy process.

**Scenario 4: A server sends a self-signed end-entity certificate and asks the recipient to trust it immediately.** Is the self-signed signature sufficient?

No. The recipient needs an independent verification method, such as matching a fingerprint over an authenticated channel or a pre-established trust mechanism. Trusting data received solely from the unverified connection itself allows an attacker to substitute the certificate.

**Scenario 5: An internal CA's private key is suspected of compromise.** Is revoking a single server certificate enough?

Not necessarily. A CA key incident can affect all certificates signed with that key. It is necessary to assess scope, halt or constrain issuance, rotate the key/CA, distribute the new trust anchor, and re-process dependent certificates per the incident response plan.

## 12. Conclusion

Public PKI fits scenarios where many independent parties must verify a public identity; internal PKI fits scenarios where an organization must manage identities and policies within a private domain; self-signed end-entity certificates can be used within narrow scopes when trust is established and verified independently. Self-signed root CA certificates are a different case: they can serve as trust anchors if accepted by relying parties through a trusted channel.

A trust model is meaningful only when fully operated. Protecting CA keys, verifying issuance requests, distributing trust anchors, validating certification paths, restricting purposes, and managing revocation are all integral parts of PKI. Choosing the right model depends on who needs to trust whom, within what scope, with what operational capability, and under what risk consequences.

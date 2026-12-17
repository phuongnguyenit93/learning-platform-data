# Choosing Stable Identifiers and Avoiding Subject Mis-Mapping

When authenticating with digital certificates, the verifier must translate information in the certificate into an identity the system can manage. This process is called identity mapping. Choosing a mutable, non-unique, or improperly sourced attribute can cause one subject's certificate to map erroneously to another subject's account.

An identical display name does not prove two certificates belong to the same person or service. Conversely, the same subject may hold multiple certificates across renewals, key rotations, or CA migrations. Therefore, it is necessary to distinguish certificate identifiers, key identifiers, and subject identifiers; select an attribute with clear semantics; verify the issuing source; and only then link it to an internal record.

This lesson covers how to select and manage identifiers in certificate systems at a general security level, independent of programming language and deployment platform.

## Objectives

After this lesson, you will be able to:

- Distinguish certificate identifiers, key identifiers, and subject identifiers.
- Explain why Subject DN, Common Name, email, or a standalone fingerprint may not be a stable subject identifier.
- Choose SAN attributes or immutable identifiers aligned with issuance profiles and organizational policy.
- Design mapping keys that account for issuing CA, name type, and trust scope.
- Avoid ambiguous mapping, improper normalization, or using another subject's certificate to access an account.
- Handle renewals, key rotation, revocation, CA migration, and identity changes without losing traceability.

## 1. Three Types of Identifiers to Distinguish

An X.509 certificate contains many attributes. They do not necessarily represent the same concept.

### Certificate Identifier

A certificate identifier identifies a specific certificate issuance. Attributes that can identify it include:

- Issuer and serial number.
- Fingerprint of the entire certificate.

Issuer combined with serial number identifies a certificate within the scope of the issuing CA. The fingerprint identifies the exact hashed certificate content. When a certificate is renewed or reissued, these values typically change even though the subject remains the same.

Therefore, they are suitable for tracking, revocation, auditing, or referencing a specific certificate; they are generally unsuitable as a stable subject identifier across multiple certificate issuances.

### Key Identifier

A key identifier describes a public key, such as Subject Public Key Info (SPKI) or the public key's fingerprint. Subject Key Identifier (SKI) can also assist in referencing keys within certificate systems.

If a certificate is renewed while keeping the same key pair, the key identifier can remain unchanged. However, upon key rotation, the key identifier changes even though the subject remains the same person or service. Additionally, a single key could be used across multiple certificates if policy allows.

Key identifiers are useful when recognizing a key across different certificates, but do not by themselves prove that the key belongs to the same business subject in every context.

### Subject Identifier

A subject identifier answers which user, device, service, or organization the certificate represents. This is typically the value the system must map to an internal record and use as input for authorization.

A stable subject identifier should:

- Have unique meaning within a defined scope.
- Be issued or confirmed by an authoritative source.
- Have clear lifecycle and reuse rules.
- Not change merely because display name, contact address, or cryptographic key changes.
- Be consistently verifiable across certificate renewals.

### Comparison

| Identifier Type | Examples | Changes on Certificate Renewal? | Changes on Key Rotation? | Appropriate Purpose |
|---|---|---|---|---|
| Certificate | Issuer + serial, certificate fingerprint | Usually yes | Yes | Identifying, revoking, and auditing a single certificate |
| Key | SPKI fingerprint, SKI | May remain unchanged if key is reused | Yes | Identifying a public key |
| Subject | Immutable subject ID per managed record | Should remain unchanged if same subject | Not necessarily | Mapping to internal identity and policy |

No single field fits every system. You must determine whether the system intends to identify the certificate, the key, or the subject before choosing the mapping attribute.

## 2. Selecting a Stable Subject Identifier

A good identifier usually comes from an authoritative enrollment process and is placed into the certificate under a consistent issuance profile.

For example, an organization may assign an immutable subject ID to each employee, device, or service. That ID can be represented in the Subject Alternative Name (SAN) as a URI under an organization-managed namespace, in a name form specified by the certificate profile, or in a well-defined extension attribute.

Illustrative examples:

~~~text
URI SAN: urn:example:identity:employee:8f31a2
URI SAN: urn:example:identity:device:dev-2048
URI SAN: urn:example:identity:service:billing-api
~~~

The strings above merely illustrate how a namespaced identifier is represented. In a real system, the namespace, ID generation rules, issuance authority, and revocation procedures must be governed by the organization. Do not copy an example and assume the string becomes naturally unique.

### Properties of a Stable Identifier

- **Immutable across the subject lifecycle:** changing display name or contact address does not change the subject ID.
- **No arbitrary reuse:** when an account closes, old IDs are not immediately issued to new parties.
- **Scoped:** the identifier must be tied to a specific namespace, organization, or administrative domain.
- **Authoritative:** only an authorized CA or issuance workflow may place that value into a certificate.
- **Cross-checkable:** the organization maintains a source-of-truth record to determine which subject owns the ID and whether it is active.
- **Contains no secrets:** identifiers may appear in certificates and are generally not considered secret credentials.

### Distinguishing Names from Identifiers

Usernames, device names, or service names are typically used for display and communication. They may change with organization, department, function, or naming plans. A stable identifier is a reference key to a record, not necessarily a human-readable name.

For instance, an employee might change their full name or email address when personal details change. If the system uses email as the account key, changing emails or reusing addresses can cause old certificates to be mis-mapped. An immutable subject ID preserves the link to the same record while display attributes are updated separately.

## 3. Evaluating Common Attributes

### Subject Distinguished Name (Subject DN)

Subject DN contains X.500 structured name components, such as organization, organizational unit, country, or Common Name. It can be helpful for describing the subject and aiding lookups, but it is not inherently a unique or immutable identifier.

Common issues:

- Multiple subjects can share the same Common Name.
- Organization or organizational unit names can change.
- Different CAs can issue certificates with identical Subject DNs.
- DN representation and normalization can differ across systems.
- A DN might be reissued to another subject if CA policy does not prohibit reuse.

If Subject DN is used, it must be combined with trusted CA scope, X.500 normalization rules, and uniqueness controls. Do not compare displayed DN strings arbitrarily and treat them as the same identity.

### Common Name (CN)

CN is a component that may appear in Subject DN. It is often a display name, person's name, or hostname per the issuance profile. CN is not guaranteed unique across the system and can be set identically by different CAs or organizations.

Do not map accounts solely by CN. If two certificates from two different CAs both contain CN `gateway`, using CN as a key could cause a certificate from a fake or unrelated gateway to map to the valid gateway's record.

For hostname verification, follow service identity verification rules based on SAN and current TLS profiles; do not use CN as a general-purpose subject identifier.

### Subject Alternative Name (SAN)

SAN contains alternative name forms of the subject, such as DNS name, IP address, email address, URI, or directoryName. SAN is often the right place to represent service or device identities under a well-defined issuance profile.

However, SAN is just a container for name values. It does not by itself guarantee values are unique, immutable, or semantically identical across GeneralName types. You must define:

- Which SAN type serves as the official identifier for that subject type.
- Which namespaces or domains are permitted.
- Who has authority to request values from the CA.
- Whether multiple SANs of the same type are allowed.
- If multiple values exist, which value is used for mapping.
- Rules for handling certificates with missing, duplicate, or conflicting SANs.

A certificate may contain multiple SANs for multiple service names. Do not pick the first element or an arbitrary SAN as the identity unless the issuance profile defines a priority rule.

### Email Address

Email is convenient for users and commonly used for contact, but email addresses can change, be transferred, or be reused. An address may belong to a new user after the previous user leaves the organization.

Therefore, email is usually better suited as a contact attribute or alias than an immutable subject key. If email must be used for mapping, verify ownership at issuance time, restrict which CAs can issue it, and maintain policies for handling email changes or reuse.

Do not assume every part of an email address can be safely lowercased for comparison. Comparison rules must match the identity system and issuance profile.

### DNS Name and IP Address

A DNS name usually represents a service name or endpoint, not necessarily a long-term owner. Names can transfer from one operations team to another or point to new infrastructure. IP addresses can be reallocated or changed even more frequently.

They are suitable for verifying the service being accessed by the requested name or address. If mapping to a stable business subject is required, maintain an organization-managed identifier and link it to DNS/IP via records.

### Issuer + Serial Number

Issuer combined with serial number identifies a certificate within the issuing CA's scope. This pair is useful for certificate inventories, revocation lookups, and auditing.

When a certificate is renewed or reissued, the serial typically changes. If the system uses issuer + serial as the subject identifier, the same person will appear as multiple different subjects after each renewal. Therefore, use this pair to identify the specific certificate, then link that certificate to a stable subject ID.

### Fingerprint and Subject Key Identifier

The full certificate fingerprint changes whenever certificate content changes. SPKI fingerprint identifies the public key and may stay the same across a renewal that reuses the key. SKI is a key identifier value recorded in the certificate according to its generation rules.

These values are useful for identifying a certificate or key, but do not by themselves confirm business ownership. If two subjects share a key, or a key is copied, relying solely on the key fingerprint can merge two identities into one. Sharing private keys across multiple subjects should generally be avoided; if exceptions exist, a separate identity and accountability model is required.

### Evaluation Table

| Attribute | Strengths | Risks as a Subject Identifier |
|---|---|---|
| Subject DN | Contains structured organization and name info | Can change, collide, or vary in representation |
| CN | Easy to read and search | Not guaranteed unique, often a display name |
| SAN URI or profile-defined identifier | Can carry a subject ID in a clear namespace | Stable only if CA and issuance workflow enforce uniqueness |
| Email SAN | Convenient for contact and user recognition | Can change or be reused |
| DNS SAN | Suitable for service name verification | Service names can change owners or shift |
| Issuer + serial | Uniquely identifies a certificate within issuer scope | Changes on new certificate issuance |
| Certificate fingerprint | Accurately identifies a single certificate | Changes when certificate is reissued |
| SPKI fingerprint/SKI | Identifies a public key | Changes on key rotation; does not by itself prove subject |

## 4. Building a Clearly Scoped Mapping Key

A name value only has meaning within the scope in which it is managed. For example, `service-01` may appear in multiple organizations or multiple CAs. Using that value alone can cause the system to mis-map a certificate from another trust domain.

A mapping key should combine:

1. **Trust source:** approved CA, trust domain, or issuance profile.
2. **Identifier type:** URI SAN, directoryName, OID-based identifier, or profile-specified name form.
3. **Identifier value:** subject ID unique within the corresponding namespace.
4. **Record status:** whether the subject is active and allowed to authenticate.

Conceptual example:

~~~text
Trust domain: ca.corp.example
Identifier type: URI SAN
Identifier value: urn:example:identity:service:billing-api
Mapped principal: principal-7842
~~~

Here, `principal-7842` is the internal ID of a managed record. The system should not auto-create a new record merely upon encountering an unseen URI SAN, unless an explicit enrollment and approval process exists.

### Why Bind to Issuer or Trust Domain?

Two independent CAs may issue the same URI, Subject DN, or CN. If the system trusts both CAs but maps solely on the name value, a certificate from a less-trusted CA could assume the same identity as a valid certificate.

Combining the trust source with identifier type and value avoids cross-domain collisions. If an organization wants two different CAs to issue certificates for one subject, that relationship must be declared in the trust configuration and approved mapping profiles.

### Do Not Extend Trust Merely Because Names Match

A certificate from a CA not authorized to issue internal service identities cannot become valid simply because its SAN matches a service name. Before mapping, verify the certification path to the right set of CAs, intended usage, and issuance constraints.

## 5. Secure Identity Mapping Workflow

Mapping should occur after the certificate has passed necessary validation checks:

~~~text
Receive certificate and in-session proof
                |
                v
Check signature, trust chain, and validity period
                |
                v
Check purpose, revocation status, and constraints
                |
                v
Verify presenter controls private key
                |
                v
Extract identifier per approved profile
                |
                v
Combine trust domain + name type + value
                |
                v
Look up exactly one active subject?
          /                 \
        Yes                  No / Ambiguous
        |                         |
        v                         v
Map to registered            Reject or require
principal                    controlled enrollment handling
        |
        v
Apply separate authorization
~~~

### Detailed Steps

**Step 1: Verify the certificate**

Check the signature and path to an allowed trust anchor, validity period, revocation status, service or subject identity, Key Usage, Extended Key Usage, Name Constraints, and critical extensions. Do not extract a name string and map it before verifying the certificate.

**Step 2: Verify proof of key possession**

In TLS or the corresponding authentication protocol, verify that the subject controls the private key associated with the public key. Public certificates can be copied; only proving key possession binds the current session to the key in the certificate.

**Step 3: Select the right attribute**

Apply the issuance profile to determine the primary identifier field. If the profile specifies URI SAN as the primary identifier, do not automatically fall back to CN or email when URI SAN is missing. Undefined fallbacks can create an unintended mapping path.

**Step 4: Normalize by name type**

Normalization must be defined per GeneralName type and profile. Do not apply a single generic transformation to all values. For example, DNS names have specific comparison rules; URIs have scheme, authority, path, and specific encoding rules; DNs require processing per X.500 semantics. Do not arbitrarily strip characters, decode, or change case to force two values to match.

**Step 5: Unique lookup**

Combine trust domain, identifier type, and normalized value for lookup. The result must be exactly one active subject record. If no match exists, reject or route to an approved enrollment workflow. If multiple matches exist, reject the mapping and resolve the conflict.

**Step 6: Authorization**

Once the principal is mapped, apply permission policies based on role, resource, action, and context. Do not infer permissions solely from CN, OU, or CA name without an approved authorization rule.

**Step 7: Logging**

Record which certificate was mapped to which principal, under which trust domain and profile, along with verification results. Do not log private keys or session secrets.

## 6. Avoiding Ambiguous and Duplicate Mapping

Ambiguous mapping occurs when one certificate contains multiple usable identifier values, one value matches multiple records, or multiple trust sources issue the same name without a distinguishing rule.

### A Certificate with Multiple SANs

A server certificate may contain multiple DNS SANs or URI SANs. Those values may represent multiple valid service names, but not necessarily multiple subject identities. The issuance profile must specify:

- Is there one primary SAN, or do multiple SANs together represent one subject?
- Which SAN types are permitted for mapping?
- If multiple URI SANs exist, must they all map to the same principal?
- If SANs point to different principals, must the certificate be rejected?

Do not choose the first SAN, last SAN, or an arbitrary SAN based on encoding order. Order inside a certificate is not an authorization rule.

### One Value Mapping to Multiple Records

If the same mapping key already exists for multiple principals, that is a data conflict or design flaw. Do not pick the first returned record, pick the highest-privileged record, or automatically merge accounts.

The system should reject and generate an event for the identity owner to resolve. Investigate root causes such as duplicate CA issuance, ID reuse, wrong namespace, or unsynchronized registration data.

### Multiple Certificates for the Same Subject

A principal may have multiple valid certificates: old and new certificates during a transition window, certificates for different devices, or certificates for different purposes. This is not necessarily a conflict if the profile allows multiple certificates to map to one subject.

Each certificate must still be verified independently and maintain its own lifecycle status. Revoking one certificate does not necessarily mean the principal must be disabled if the subject holds another valid certificate. Conversely, disabling a principal may require blocking all certificates currently mapping to that principal.

### Do Not Automatically Merge Two Identities

Two certificates sharing the same email or CN are insufficient grounds to merge two accounts. Merging principals must rely on an independent, auditable identity verification and approval workflow.

## 7. Normalizing Values Without Altering Meaning

Normalization avoids lookup failures caused by different representations of the same identifier. However, over-normalization can cause two distinct values to be treated as identical.

### Rules by Name Type

| Name Type | What Must Be Defined | Risks of Arbitrary Normalization |
|---|---|---|
| DNS name | Case rules, IDNA, trailing dot, and wildcards per verification profile | May treat different names as identical or widen wildcard scope |
| URI | Scheme, host, port, path, percent-encoding, and namespace | Two distinct URIs may collapse or a URI may be misinterpreted |
| DirectoryName/DN | Structural comparison per X.500 rules | Different display strings may be the same DN or vice versa |
| Email | Domain and local-part rules per the system in use | Lowercasing the entire string may alter semantics |
| IP address | Binary form and address scope | Different text strings can represent the same or wrong address |

Do not write ad-hoc normalization rules by intuition. Use standard rules for the name form and document the profile jointly enforced by the CA, issuer, and verifier.

### Preserve Raw Values for Auditing

When mapping, store a reference to the certificate and the original identifier value read from the certificate alongside the normalized value used for lookup. This helps investigate when two parties interpret values differently.

Do not modify certificate contents or alter raw values to fit internal records. If a certificate contains an incorrect value, address it in the issuance or revocation workflow.

## 8. Identifier Lifecycle Across Renewals and Key Rotation

A stable subject identifier allows different certificates to map to the same principal over a valid lifecycle.

### Certificate Renewal, Reusing Key

The new certificate has a different serial and fingerprint, but may keep the same SPKI and subject identifier. The system should verify the new certificate and map it to the same principal per the approved subject identifier. Do not create a new principal merely because the serial changed.

### Key Rotation

When rotating keys, the SPKI fingerprint changes. If the subject identifier does not change and the issuance workflow confirms the subject remains the same, the new certificate can map to the same principal. Verify that the key rotation was approved and the new certificate was issued to the right subject.

Do not rely solely on a matching SAN name to automatically trust a new key if the issuing source or CA is not authorized to issue that identifier.

### Revoking One Certificate

Revoking a certificate disables use of that certificate per policy. It does not necessarily delete the principal. The system must separate individual certificate status from subject status:

- Revoked certificate: must not be used for authentication.
- Locked principal: all certificates mapping to the principal must be rejected per policy.
- Active principal with one expired certificate: subject may continue using another valid certificate.

### Name or Attribute Changes

If a user changes name or email, the immutable subject ID can remain intact. A new certificate reflecting the updated attribute should be issued while maintaining the link to the same principal. Do not use old values already reassigned to someone else to identify the current user.

### CA Migration

When migrating from an old CA to a new CA, the same SAN identifier may appear under two trust domains. Do not automatically treat two certificates as equivalent merely because the names match. Approve the relationship between the old and new CA, verify issuance workflows, and update mapping tables in a controlled manner.

## 9. Preventing Spoofing and Identity Takeover

Mapping flaws can turn a cryptographically valid certificate into access for the wrong subject. Several scenarios must be prevented:

### Unauthorized CA Issuing a Sensitive Identifier

If the system trusts multiple CAs but only one CA is authorized to issue internal subject IDs, the issuing source must be restricted. A certificate from another CA bearing the same SAN or CN must not automatically receive the same permissions.

### Identifier Reuse

If an old subject ID is issued to a new person, lingering certificates of the old owner could map to the new profile. Prohibit ID reuse or establish explicit namespaces/generations and clear identity retirement procedures.

### Certificate Containing Another Subject's Name

The CA must verify authorization to request SAN names prior to issuance. The verifier must also inspect the CA, policy, and name scope. Do not trust a name merely because it appears in a signed certificate.

### Unsafe Fallback

If the primary URI SAN is missing, the system should not automatically fall back to CN or email unless the profile permits it. An attacker may exploit a more easily controlled secondary field to achieve an unintended mapping.

### Shared Keys

If multiple devices or users share a single private key, the system cannot easily determine who actually generated the in-session proof. Issue private keys per subject or device per policy, restrict access, and avoid copying keys across subjects.

## 10. Decision Rules When Mapping Fails

The system needs explicit outcomes for abnormal cases:

| Situation | Safe Handling |
|---|---|
| Missing profile-required identifier field | Reject mapping; require reissuance of an appropriate certificate |
| Identifier does not exist in directory | Reject or route to an approved enrollment workflow |
| One identifier matches multiple principals | Reject and resolve conflict |
| Multiple primary identifiers in one certificate unspecified by profile | Reject due to ambiguity |
| CA outside scope authorized to issue identifier | Reject |
| Principal locked or terminated | Reject all certificates mapping to that principal |
| Certificate revoked or invalid | Reject prior to mapping |
| Unable to normalize value per defined rules | Reject; do not alter value automatically |

The rule is to map only when there is exactly one valid, trust-grounded result. Missing or multiple results are never grounds for choosing an approximate match.

## 11. Managing Mapping Configuration and Logs

The identity mapping table is critical security data. If an unauthorized party can modify mappings, they can redirect a valid certificate to a higher-privileged principal.

### Protecting Configuration

- Only authorized roles or processes may create, edit, or delete mappings.
- Require independent approval for changes to CA sources, namespaces, or privileged principals.
- Check for conflicts before activating new mappings.
- Maintain version history and change traceability.
- Synchronize configuration to verifiers over integrity-protected channels.
- Never allow clients to self-declare principals or send arbitrary headers to override mapping results.

### Information to Log

Logs can capture:

- Certificate reference, issuer, serial, or fingerprint.
- Verified trust domain and CA.
- Selected identifier type and normalized value.
- Mapped principal or rejection reason.
- Mapping rule version and evaluation timestamp.
- Certificate verification and key-possession proof results.
- Person or workflow approving mapping changes.

Do not log private keys, session secrets, or unnecessary sensitive data. Logs must be tamper-protected and retained for an appropriate period.

## 12. Comprehensive Examples

### Example A: Using CN Causes Mis-Mapping

Two trusted CAs both issue certificates with CN `gateway`. The first CA is authorized to issue certificates for the internal payment system; the second CA is used for the test environment.

If the system maps solely by CN, a test certificate could be bound to the real payment service principal.

**Resolution:** restrict permitted trust domains, use a namespaced profile identifier, and map to a specific principal. Do not use CN as a unique key.

### Example B: Renewal Creates a New Certificate

A service is issued a new certificate with a different serial and fingerprint while retaining the same subject ID in the URI SAN. The issuing CA belongs to the same trust domain and the renewal workflow was verified.

**Resolution:** verify the new certificate, then map the same subject ID to the existing principal. Store both old and new certificate references for auditing; do not create a second principal merely because the serial changed.

### Example C: Key Rotation

A device keeps its identity intact while rotating its key pair after a security cycle. The new certificate has a different SPKI fingerprint, while the subject identifier in SAN remains unchanged.

**Resolution:** verify that the key change was approved, the CA is authorized to issue the identifier, and the new certificate is valid. Map to the same principal if records confirm the subject did not change; revoke or retire the old certificate as planned.

### Example D: CA Migration

A new CA issues a certificate containing the same URI SAN as the old CA. Both CAs appear in some trust stores, but the new CA has not yet been approved to issue identifiers for that service.

**Resolution:** reject mapping from the new CA until the trust relationship and issuance authority are approved. Identical URI values do not by themselves prove two certificates share the same trusted origin.

### Example E: Ambiguous Identifiers

A certificate has two URI SANs belonging to two different namespaces, and each URI maps to a different principal. The issuance profile does not specify these two values as aliases of the same subject.

**Resolution:** reject mapping and require the CA or certificate owner to fix the profile. Do not pick one URI by order of appearance.

## 13. Common Mistakes

- **Using CN as an account key:** CN can collide and change; a clearly scoped profile identifier is needed.
- **Using email as an immutable identifier:** email can change or be reused; separate subject ID from contact attributes.
- **Using serial as a subject identifier:** serial identifies a specific certificate and usually changes upon renewal.
- **Using key fingerprint as a user identity:** key rotation changes the fingerprint; shared keys can merge multiple subjects.
- **Ignoring the issuing CA:** the same name from two trust domains does not necessarily hold the same authority.
- **Picking the first SAN:** SAN order is not a principal selection rule.
- **Normalizing all names the same way:** can merge two distinct identifiers or alter meaning.
- **Falling back to secondary fields automatically:** creates a mapping path outside the approved profile.
- **Auto-creating accounts when mapping misses:** unknown certificates can receive access without enrollment.
- **Not separating certificate status from principal status:** revoking one certificate may not mean locking the entire subject; locking a principal may require blocking all certificates of that subject.
- **Automatically trusting a new CA during migration:** issuing sources must be approved and mappings updated under control.

## 14. Self-Check Exercises

1. Distinguish issuer + serial, certificate fingerprint, SPKI fingerprint, and immutable subject ID. Which values are suitable for identifying a certificate, a key, and a subject?
2. Two certificates from two different CAs both have CN `gateway`. Why is mapping solely by CN dangerous? Propose a clearly scoped mapping key.
3. An employee changes email but remains the same person. Design how to preserve the principal while updating the certificate and contact attributes.
4. A service renews its certificate with a new serial while keeping the same URI SAN. List the checks required before mapping the new certificate to the old principal.
5. A device rotates its key while keeping its subject ID. Why does a changed SPKI fingerprint not necessarily mean the device is a new subject?
6. A certificate contains multiple URI SANs pointing to two different principals. How should the system handle this if the issuance profile does not define a relationship between them?
7. A new CA is added to the trust store but has not been approved to issue internal subject IDs. A certificate from the new CA has the same SAN as an old certificate. Should it map to the same principal? Explain.
8. Construct a mapping workflow from receiving a certificate to authorization, specifying when to check trust chain, proof of key possession, identifier, uniqueness, and principal status.

## Conclusion

Secure identity mapping requires distinguishing certificate, key, and subject. Issuer + serial or fingerprint identifies the certificate; SPKI fingerprint and SKI identify the key; and the principal needs a stable identifier issued under an authoritative profile. SAN can carry subject identifiers if namespace, name type, uniqueness, and lifecycle are governed. Subject DN, CN, email, DNS name, or IP are not automatically immutable subject keys. Before mapping, verify the certificate, CA source, and key possession; lookup results must be unique. When no result or ambiguity occurs, reject rather than pick an approximate match. This approach ensures renewals, key rotations, and CA migrations do not confuse identities or grant access to the wrong subject.

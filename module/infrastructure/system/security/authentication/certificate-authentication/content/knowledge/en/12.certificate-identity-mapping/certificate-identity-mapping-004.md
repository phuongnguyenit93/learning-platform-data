# Choosing Governed SAN Attributes as Stable Identifiers

## Objectives

Subject Alternative Name (SAN) in an X.509 certificate can carry multiple types of names and identifiers. A single certificate may contain a DNS name, IP address, email address, URI, or a custom typed identifier. These values do not share the same meaning and do not share the same lifecycle. A DNS name may change when a service moves hosts; an IP address may be reallocated; a mailbox may change owners; whereas a workload identifier issued within an organization-managed namespace can remain stable across multiple key rotations.

When a system uses certificates to map to an account, device, workload, or service, it must choose a SAN attribute with clear governance provenance and consistent usage rules. Choosing a mutable attribute or matching without respecting type can cause the same certificate to map to multiple different subjects, or two different subjects to be treated as one.

This lesson falls under `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`: understanding digital certificate authentication and related factors. It presents general PKI and security principles, independent of programming language or deployment platform. After this lesson, you will be able to:

- Distinguish common GeneralName types in SAN and their intended purposes.
- Choose a primary identifier based on governed namespace, uniqueness, and lifecycle.
- Distinguish routing or display names from identifiers used to identify subjects.
- Build type-specific normalization and matching rules for each SAN type.
- Prevent collisions, namespace confusion, identifier reuse, and cross-tenant mapping.
- Design a workflow to map verified certificates to internal principals.
- Test key rotation, renewal, renaming, revocation, and changes in issuing authority.

## 1. SAN Represents Many Different Name Types

SAN is an X.509 certificate extension used to carry subject identifiers. Each SAN value has a data type (`GeneralName`). This type matters: the exact same character string encoded under two different SAN types does not inherently carry the same meaning.

Common types:

| SAN Type | Typical Meaning | Illustrative Example | Lifecycle Characteristics |
|---|---|---|---|
| dNSName | DNS name of a host or service | **api.example.test** | May change, transfer administrative owner, or point to other infrastructure |
| iPAddress | IP address of an endpoint | **192.0.2.25** | May be reallocated or change across networks or environments |
| rfc822Name | Email address | **operator@example.test** | Aliases, mailboxes, and ownership may change |
| uniformResourceIdentifier | URI-form identifier within a defined namespace | **urn:example:workload:payments:prod:api-042** | Can be stable if namespace and issuance rules are governed |
| otherName | Custom typed identifier identified by an OID | Device identifier per organizational profile | Can be stable if OID, structure, and issuing authority are governed |
| directoryName | Distinguished Name | **CN=Device 042,O=Example** | May change with organizational structure and naming rules |
| registeredID | OID-form identifier | OID of a type or namespace | Usually identifies a type/namespace; not automatically a unique ID of one subject |

Examples are merely illustrative of format. A value only becomes a security-meaningful identifier when the certificate profile specifies who is permitted to issue that value, how request rights are verified, and how the recipient interprets it.

### Not Every SAN Is a Stable Identifier

A SAN attribute may be very useful for one purpose yet unsuitable as a long-term recognition key.

- A DNS name usually fits verifying the server name a client intends to connect to. It may not represent a unique workload if the hostname moves between machines.
- An IP address describes a network location at a point in time. It frequently changes when resources are reallocated.
- Email may represent a mailbox, yet mailboxes can be transferred or aliases can point to someone else.
- A URI or otherName can carry a stable identifier if the namespace is controlled and not arbitrarily reused.
- A DN may describe an organization or subject, yet display names and unit structures can change over time.

Determine upfront what the system wants to identify: an individual, an account, a physical device, a workload, a logical service, or a specific endpoint. No SAN type is automatically the best choice for every subject type.

## 2. Distinguishing Identifiers from Routing Names and Display Names

A system may use multiple names for the same entity:

- A DNS name to locate the endpoint.
- An IP address to route packets.
- A display name for easy operator recognition.
- A URI or identifier for stable reference to the subject.
- An email for contact or mailbox identification.

These names can coexist inside SAN, but should not be treated interchangeably in every security decision.

For example, a server certificate contains:

~~~text
Subject Alternative Name:
  DNS: api.payments.example.test
  IP Address: 192.0.2.25
  URI: urn:example:service:payments:production:api
~~~

In this example:

- The DNS name is used to match the hostname the client accesses.
- The IP address describes a network endpoint that may change.
- The URI is chosen as the logical service identifier within an organization-managed namespace.

If the application needs to map the certificate to principal **payments-api-production**, it should take the identifier from the attribute specified by the profile. Never pick the first SAN, pick the longest value, or fall back to IP when the URI is missing.

### Hostname Verification and Principal Mapping Are Two Separate Decisions

When establishing a TLS connection to **api.payments.example.test**, the client verifies the DNS SAN matches the expected hostname. This verifies the certificate represents the endpoint under hostname rules.

A system receiving a client certificate may need to map a URI SAN or otherName to a workload identity. A workload having a valid hostname does not by itself prove which principal or application privileges that workload holds.

Specify explicitly in the profile:

- Which SAN is used to verify endpoint names.
- Which SAN serves as the subject's primary identifier.
- Which SANs are solely aliases or supplemental metadata.
- Which attributes must not be used for access-rights mapping.

## 3. Criteria for Choosing a Stable SAN Identifier

A SAN attribute suitable as a primary identifier should satisfy the following criteria.

### Clear Governance Authority

Define who has authority to create, issue, modify, and revoke identifiers. The governing authority may be the organization, device management team, identity management unit, or workload registration system.

Do not let requesters pick an arbitrary string and treat that string as a verified identity. The CA or Registration Authority (RA) must verify the request per policy before signing the certificate.

### Unique Within a Defined Scope

An identifier must be unique within its published namespace and trust domain. Answer:

- Is it unique organization-wide, within a tenant, or only within an environment?
- Can two independent organizations issue the exact same value?
- Are production and test separated?
- Are individuals separated from workloads?
- When a subject is renamed or deleted, is the old value reissued?

A string that is unique only in a local database is not necessarily unique when compared across multiple CAs or tenants.

### Stable Across the Subject Lifecycle

The primary identifier should persist across changes that do not alter logical identity, such as:

- Certificate renewal.
- Private and public key rotation.
- Moving a workload to another host.
- Changing IP addresses.
- Changing operational hostnames while keeping the same logical service.
- Planned CA rotation within the same trust domain.

If every host change or key change unintentionally creates a new principal, the identifier is reflecting temporary infrastructure rather than the subject being identified.

### No Reuse Causing Identity Confusion

When a principal is deleted or deactivated, the old identifier should be kept in a retired state or blocked from reuse. If the organization needs to issue a new identifier to another subject, generate a new value.

Reusing **device-042** for another device can cause old certificates, old logs, or mapping caches to be interpreted as the new identity. If reuse is strictly required, add a generation, effective timestamp, or clearly defined distinguishing mechanism; never reuse silently.

### Safely Verifiable and Normalizable

The value must have clear syntax, normalization rules, and unambiguous matching. Systems must preserve the SAN type and interpret it according to that type's profile. Never convert all GeneralNames into text strings and compare arbitrarily.

### Appropriate Privacy Level

Emails, personal names, and DNs can contain personal or organizational data. If a dedicated identifier meets the requirement, avoid placing personal data in SAN merely for lookup convenience. Identifiers should disclose only the minimum information needed by the verifier.

## 4. Choosing SAN Type by Subject Type

The following table provides selection guidance. Final choices must align with the certificate profile and identity governance system.

| Subject to Identify | Typically Suitable SAN | Conditions for Use as Primary Identifier | Caution Needed |
|---|---|---|---|
| Host by public hostname | dNSName | Managed DNS, verified right to issue certificate for name, mapping has ownership-transfer rules | Hostnames can change owners or point to different endpoints |
| Endpoint accessed by IP | iPAddress | Managed address tied to a resource with clear lifecycle | IPs are usually locators, not durable identities |
| Mailbox or email identity | rfc822Name | Controlled mailbox rights and governed address reassignment rules | Aliases, mailbox reassignment, and privacy |
| Logical service or workload | URI | Organization-governed scheme, authority, and namespace; non-reused identifiers | Requires scheme-specific matching rules |
| Device or subject per custom profile | otherName | Standardized OID, data structure, issuing authority, and verification rules | Verifier must understand the exact OID and ASN.1 type |
| Subject in organizational directory | directoryName | Managed DN rules, namespace, and lifecycle | Organization/unit names can change |
| Identifier type or organization by OID | registeredID | Profile explicitly defines how the OID binds to a specific principal | OIDs usually identify a type or namespace, not necessarily an individual ID |

### Guidance for Workloads and Services

For workloads, a URI SAN with a governed namespace is often a useful choice for representing logical identity. The URI can carry components such as trust domain, environment, service group, and subject ID.

Illustrative example:

~~~text
urn:example:identity:workload:payments:production:api-042
~~~

The profile must define:

- Which governance authority owns the illustrative namespace **example**.
- Whether **payments** is a tenant, business domain, or service group.
- That **production** is the environment and how it is separated from test.
- Whether **api-042** is a logical service ID or a specific instance ID.
- Who is authorized to be issued this URI and what evidence confirms request authority.
- When the workload is deleted, whether the URI is retired or permitted for reissue.

If individual instances must be identified separately, use instance IDs with separate lifecycles. Do not use the same URI for both a logical service and all instances if policy needs to distinguish them.

## 5. Namespace Governance and Identifier Issuance Authority

A stable identifier is only meaningful when the namespace is managed. The namespace defines the scope within which an authority is empowered to issue and interpret values.

### Defining Namespace Owners

Every namespace needs:

- An owner responsible for issuance policy.
- Organizational, tenant, environment, or subject-type scope.
- A mechanism to verify the requesting person or system.
- Formatting and normalization rules.
- Uniqueness and anti-reuse rules.
- Rename, revocation, retirement, and recovery procedures.
- A list of CAs/profiles permitted to issue identifiers within the namespace.

Do not let multiple teams issue IDs in the same namespace without partitioning rules. If delegating across teams, reserve separate name ranges or prefixes and define who has authority to create values in each range.

### Separating Registration Authority and Issuance Authority

Requesters may submit a CSR containing proposed SANs, yet the CA must not sign it verbatim simply because the CSR has a valid signature. The workflow must verify:

1. The requesting account or workload has been authenticated.
2. The subject is authorized to request identifiers in the corresponding namespace.
3. The identifier has not already been issued to another principal.
4. The certificate profile permits the requested SAN type and purpose.
5. The public key and proof of possession meet requirements.
6. Approval outcomes are logged and linked to the certificate issuance transaction.

A CSR signature proves ability to use the corresponding private key; it does not prove authority to be issued or use a URI, DNS name, email, or device ID.

### Do Not Let the CA Invent SAN Semantics

The CA is responsible for enforcing profiles and signing certificates. The business meaning of an identifier must be agreed upon by the registration authority, CA, verification systems, and consuming applications.

If a CA issues URI SAN **urn:example:identity:workload:payments:production:api-042**, every stakeholder must understand the exact same namespace, parsing method, and mapping rule. One party must not interpret that value as a user while another interprets it as a service.

## 6. Trust Domain Scope Must Be in the Mapping Rule

Do not map solely on a SAN string. Two independent CAs can issue the same URI or DNS name to different subjects. Even when strings are identical, identity and assurance levels may differ.

A mapping key should consider at least:

- Configured trust domain or namespace authority.
- Certificate profile and intended usage.
- SAN type.
- SAN value after normalization per that type's rules.
- Tenant or environment if they represent security boundaries.

A general lookup key can be expressed as:

~~~text
(trust-domain, certificate-profile, SAN-type, canonical-SAN-value)
    -> internal-principal
~~~

The trust domain should represent a governed trust scope, not necessarily the fingerprint of a single CA certificate. If a CA is rotated within the same PKI, logical identities can remain stable under the approved trust domain and profile.

### Why Not Use SAN Value Alone?

Suppose two independent organizations both issue the URI **urn:example:service:billing**. If the system only looks up the URI string, a certificate from the unauthorized organization could map to the other organization's principal.

Trust domain binding prevents a valid name in one namespace from being used to claim an identity in another namespace.

### Distinguishing Environments and Tenants

A test certificate must not map to a production principal merely because the SAN contains the same string. Likewise, one tenant must not use another tenant's identifier.

Namespaces can be separated directly in the URI, yet applications must still verify trust domain and profile. Never rely on a single string component if it is not verified by the CA and protected by issuance policy.

## 7. Normalization and Matching by SAN Type

Normalization avoids having different representations of the same identifier treated as multiple principals. However, over-normalization can collapse two distinct values into one. Therefore, each SAN type must have its own rules.

### dNSName

DNS names are case-insensitive per DNS rules. Internationalized names must be handled per an appropriate IDNA profile. Systems must explicitly define handling of trailing dots and wildcards.

- Convert names to canonical form per the chosen IDNA rules.
- Match DNS names per hostname rules; do not use arbitrary string comparisons.
- Do not strip labels or characters to force two names to match.
- Accept wildcards only if the profile allows them and strictly bound their scope.
- Never treat a wildcard as a unique identifier of a single instance.

For example, **API.EXAMPLE.TEST** and **api.example.test** may represent the same DNS name after proper normalization. Yet **api.example.test** and **api.other.test** must never be merged merely because they share a substring.

### iPAddress

SAN type `iPAddress` holds IP address data, not a textual DNS name. Systems should compare address values in canonical data form rather than comparing two display strings that might format the same address differently.

Do not convert a string **192.0.2.25** inside `dNSName` into an `iPAddress` by guessing. The SAN type must be checked strictly as encoded in the certificate.

### rfc822Name

Emails have a local-part and a domain with different comparison rules. Do not automatically lowercase the entire address, as some systems treat the local-part case-sensitively.

Profiles must define domain normalization, handling of internationalized addresses if supported, and alias handling. If emails can be reassigned to other people, do not use them as durable identifiers for individuals without lifecycle governance.

### uniformResourceIdentifier

URIs have scheme, authority, path, and potentially query or fragment. No single generic string normalization is safe across all schemes and namespaces.

Profiles must define:

- Permitted schemes.
- Governed authority or trust domain.
- Path structure and which components carry the identifier.
- Whether query or fragment is allowed.
- Case sensitivity rules for each component.
- Percent-encoding and Unicode character rules.
- Whether to match the whole URI or a schema-parsed identifier.

Do not arbitrarily lowercase the entire URI, decode all characters, or strip separators. Those operations can change semantics or create collisions.

### otherName

`otherName` is a typed identifier specified via an OID and accompanying value. Profiles must define the OID, ASN.1 type, data structure, encoding, comparison rules, and authorized issuing authority.

Verifiers must check the exact OID and exact data type. Never treat two `otherName` entries with different OIDs as the same type merely because their displayed text looks alike.

### directoryName and registeredID

If `directoryName` is used, apply proper Distinguished Name comparison rules rather than display string comparison. Control renames of organization, OU, or DN attributes.

`registeredID` is an OID. An OID usually indicates a type or namespace. If used to identify a specific subject, the profile must specify how the OID combines with another identifier value; never treat a certificate-type OID alone as an individual ID.

## 8. Selecting the Primary Identifier When a Certificate Has Multiple SANs

A certificate may hold multiple SANs to support different purposes. The system must have rules determining which attribute serves as the primary identifier in each context.

Example:

~~~text
Subject Alternative Name:
  DNS: api.payments.example.test
  IP Address: 192.0.2.25
  URI: urn:example:identity:workload:payments:production:api-042
~~~

A profile may specify:

- DNS SAN is used for service hostname verification.
- IP SAN is used for direct IP connections when supported.
- URI SAN is the workload identifier used for principal mapping.
- Do not fall back to DNS or IP if the primary URI SAN is missing or invalid.

This rule prevents the same certificate from mapping to different principals depending on SAN order or how an application picks fields.

### Avoid Picking SANs by Order of Appearance

Do not:

- Take the first SAN in the extension.
- Pick whichever SAN can be parsed as a string.
- Use DNS when URI is absent without a fallback policy.
- Concatenate all SANs into one common string.
- Pick whichever SAN looks close to an account name.

GeneralName order in SAN must not carry principal priority unless the profile explicitly defines it. Selection rules must be configured and tested independently of encoding order.

### Handling Multiple Primary Identifiers

If the profile permits multiple SANs of the same type, choose one of the following models:

- All values are aliases mapping to the same principal.
- Each value represents a separate principal and the certificate may only be used in the corresponding context.
- One value is designated the primary identifier, with remaining values solely for endpoint verification.
- Multiple values are disallowed and the certificate must be rejected if present.

If multiple distinct mapping results appear, the system must treat the case as ambiguous and reject or route to an approved resolution workflow. Never arbitrarily pick one result to continue.

## 9. Workflow for Mapping a Certificate to a Principal

Mapping should occur only after the certificate has passed PKI verification. A reference flow:

~~~mermaid
flowchart TD
    Cert["Receive certificate"]
    Path["Verify chain and trust anchor"]
    Policy["Check validity, revocation, KU, EKU, and profile"]
    Select["Select primary SAN type per profile"]
    Canon["Parse and normalize exact SAN type"]
    Scope["Bind trust domain, tenant, and environment"]
    Lookup["Look up in namespace registry"]
    Unique{"One active principal?"}
    Principal["Identify principal"]
    Authz["Apply authorization policy"]
    Reject["Reject or handle via error workflow"]

    Cert --> Path --> Policy --> Select --> Canon --> Scope --> Lookup --> Unique
    Unique -->|"Yes, unique"| Principal --> Authz
    Unique -->|"None or ambiguous"| Reject
    Path -->|"Invalid"| Reject
    Policy -->|"Failed"| Reject
~~~

### Steps to Execute

1. Verify certificate signature and path to a permitted trust anchor.
2. Check validity period, revocation status, Basic Constraints, Key Usage, EKU, and mandatory extensions.
3. Identify the certificate profile and expected role: server, client, device, or workload.
4. Select the exact SAN type designated by the profile as the primary identifier.
5. Parse and normalize the value according to the SAN type's rules.
6. Combine with trust domain, namespace authority, tenant, and environment.
7. Look up in the registry to find an active principal.
8. Reject if not found, multiple matches exist, or the mapping has been revoked.
9. Apply authorization policies only after the principal is established.

### Do Not Turn Mapping into a Replacement for PKI Verification

A record in the registry does not make a certificate with an invalid signature valid. Similarly, a SAN matching a principal does not cure an expired, revoked, wrong-EKU, or untrusted-chain certificate.

Mapping answers the question: "Which principal in the system does this valid certificate represent?". PKI verification answers the question: "Is this certificate permitted to be trusted per chain and policy?". The two steps must remain separate.

## 10. Identifier and Certificate Lifecycle

Stable identifiers must be managed throughout the subject's lifecycle.

### Renewal and Key Rotation

When a certificate is renewed or keys are rotated, the logical identifier can remain the same if the subject has not changed and request rights remain valid.

Example:

- Old certificate has a URI SAN identifying workload **api-042**.
- Workload generates a new key pair.
- CA verifies authority to request that URI again and issues a new certificate.
- System continues mapping the URI to the same principal, while checking the new key and certificate independently.

Do not use the certificate's serial number as the workload's long-term identifier because serials change per issuance. Serials are suitable for identifying a specific certificate in auditing and revocation.

### Renaming and Infrastructure Migration

If DNS name or IP changes while the logical service remains the same principal, primary mapping can stay intact while endpoint aliases are updated via workflow.

If the primary URI or otherName changes, decide whether this is an attribute change for the same principal or creation of a new principal. The decision must be recorded in the registry with an explicit effective timestamp.

### Subject Deletion and Identifier Retirement

When a user, device, or workload ceases to exist:

- Disable the principal.
- Revoke active certificates if needed.
- Remove associated access permissions and aliases.
- Mark the identifier as retired.
- Clear or expire mapping caches.
- Retain audit records per policy.

Do not immediately reissue the old identifier to a new subject. An old certificate or old backup may still carry that value; reuse can cause old certificates to be mistaken for the new identity.

### CA Rotation

When a CA is replaced, principals do not necessarily change. Mapping should rely on the approved trust domain and profile, while the trusted CA list is updated via a transition workflow.

Do not use the CA certificate's fingerprint as the sole namespace identifier if doing so causes every principal to change identity merely because the CA received a new certificate. However, the system must still verify that the current issuer belongs to the permitted trust domain.

## 11. Risks When Choosing or Mapping SAN Incorrectly

### Identifier Collision

Two different subjects can share the same SAN string if the namespace lacks uniqueness rules or the system fails to bind trust domains. A string-only lookup can map to the wrong principal.

**Mitigation:** combine trust domain, profile, SAN type, and normalized value; maintain a unique registry; reject ambiguous results.

### Identifier Reuse

An email, DNS name, or device ID can be issued to another subject after the previous subject leaves the system. Old certificates still carry that value.

**Mitigation:** manage retired states, avoid reusing sensitive values, verify rights at issuance time, and revoke certificates when rights change.

### SAN Type Confusion

The same display string can appear under `dNSName`, `URI`, or `otherName`. If the system drops the type and compares strings, distinct namespaces can collapse.

**Mitigation:** retain GeneralName type in mapping data; check OID and encoding; compare only under the exact type's profile.

### Canonicalization Collision

Two distinct values can become the exact same value after the system strips characters, changes case, or decodes improperly.

**Mitigation:** use standard, type-specific normalization rules; avoid writing generic transformations; test Unicode, delimiters, and encoding edge cases.

### Wildcard Used as Unique Identity

A DNS wildcard can match multiple hostnames within verification rules. It does not uniquely identify a specific instance.

**Mitigation:** use wildcards only for hostname purposes if permitted by profile; never map a wildcard to a unique principal of a machine or workload.

### Cross-Tenant or Cross-Environment Mapping

A test certificate may contain a string identical to a production identifier. If the system does not bind environment and trust domain, the test certificate can be accepted as a production principal.

**Mitigation:** separate trust domains, CAs, or profiles; include tenant/environment in namespaces; check issuance source prior to mapping.

### Namespace Hijacking

If an attacker can register a SAN in a valid namespace or a CA mis-issues, mapping can recognize the attacker's certificate as a real principal.

**Mitigation:** enforce registration permissions, approve changes, protect namespace admin accounts, check issuance evidence, and monitor anomalous requests.

### Stale Mapping Cache

A principal is deleted or changes permissions, yet a cache still maps the old SAN to that principal.

**Mitigation:** set appropriate cache TTLs, invalidation mechanisms, mapping versions, and check principal status before sensitive operations.

## 12. Designing an Identity Registry

A registry supporting SAN mapping should store attributes needed to explain and audit decisions.

| Data Field | Purpose |
|---|---|
| Trust domain | Identifies accepted PKI scope |
| Certificate profile | Identifies certificate type and role |
| SAN type | Distinguishes dNSName, URI, otherName, and other types |
| Canonical value | Value after normalization per profile |
| Principal ID | Stable internal ID of the subject |
| Namespace owner | Unit responsible for issuing and managing values |
| Tenant/environment | Isolation boundary if applicable |
| Status | Active, suspended, retired, or equivalent state |
| Valid from / until | Time window during which the mapping is valid |
| Created / changed by | Origin of record creation and modification |
| Approval reference | Approval evidence or registration transaction |
| Version | Supports cache invalidation and change auditing |

The registry should not store private keys. Certificate serials, fingerprints, or references may be stored for auditing, yet those values identify specific certificates rather than replacing principal identifiers.

### Change Control

Any mapping change can alter identity or access rights. Therefore:

- Only authorized roles may add or modify mappings.
- Primary identifier changes require risk-based approval.
- Never overwrite change history without leaving a trail.
- Provide emergency mapping revocation capability.
- Check active certificates before retiring an identifier.
- Synchronize changes to consuming systems and caches.

## 13. Example Mapping Policy Design

An organization has three subject groups: service hosts, internal workloads, and managed devices. The organization decides:

- DNS SAN is used for server hostname verification.
- URI SAN serves as the primary identifier for workloads.
- `otherName` under an internal OID serves as the primary identifier for devices.
- Email SAN is used only when a mailbox verification profile requires it, not as a durable employee ID.
- IP SAN is used only for endpoint verification when clients connect by IP.

Mapping table:

| Profile | Primary SAN | Trust Domain | Mapped Principal |
|---|---|---|---|
| Server TLS | dNSName for endpoint verification | Public server PKI | Service by registered hostname |
| Workload client | URI | Production workload PKI | Workload ID in registry |
| Device client | otherName with governed OID | Device PKI | Device ID in asset management system |
| Email identity | rfc822Name | Email PKI | Active mailbox per policy |

When workload **api-042** rotates keys, the primary URI remains unchanged if the logical workload does not change. When the workload is deleted, the URI is marked retired and related certificates are revoked per policy. When a new workload is created, it receives a new URI; never reuse an old URI merely because the service name is the same.

### Mapping Decision Example

A certificate has a valid chain and a URI SAN within the production workload namespace. The registry returns exactly one active principal. The system can establish that principal after checking profile, purpose, and status.

If the same URI appears in a certificate from the test trust domain, the system must reject mapping to the production principal. If the registry returns two principals due to duplicate data, the system must handle the mapping error rather than pick one record.

## 14. Testing SAN and Identity Mapping Rules

Testing must cover valid values as well as error-prone edge cases.

### Type and Syntax Tests

- Does the SAN match the exact type required by the profile?
- Is an IP encoded under `iPAddress` or merely a string in `dNSName`?
- Does the URI have proper scheme, authority, and structure?
- Does `otherName` have the right OID and ASN.1 type?
- Is DN compared per proper rules?
- Are malformed values rejected?

### Namespace and Uniqueness Tests

- Same SAN value across two different trust domains.
- Same value across two tenants.
- Same value between production and test.
- Retired identifier requested again.
- Two principals mapped by the same value.
- One principal with multiple approved aliases.

### Canonicalization Tests

- Uppercase and lowercase DNS names.
- Internationalized DNS names and A-label forms.
- DNS with or without trailing dot per profile.
- IPv6 with multiple textual representations.
- Email with local-part and domain requiring distinct handling.
- URI with percent-encoding, casing, and path components.
- `otherName` with non-canonical encoding or different OIDs.

### Lifecycle Tests

- Certificate renewal with the same identifier and new key.
- Moving an endpoint while preserving the logical principal.
- Changing primary identifier via an approval workflow.
- Revoking a certificate while mapping remains.
- Deleting a principal and invalidating caches.
- Rotating a CA within the same trust domain.
- Restoring registry data from backups.

Test results must demonstrate that the system maps a verified certificate strictly to the right principal, within the right trust domain, and under the right profile. Missing, duplicate, or ambiguous cases must yield explicit rejections.

## 15. SAN Selection Review Checklist

Before using SAN as a principal identifier, verify:

- [ ] Is it clearly defined whether the system needs to identify an individual, device, workload, logical service, or endpoint?
- [ ] Does the primary SAN have a clear namespace governance authority?
- [ ] Are SAN request rights verified before CA issuance?
- [ ] Is the identifier unique within the corresponding trust domain, tenant, and environment?
- [ ] Is the identifier stable across key rotation, renewal, and infrastructure changes that do not affect logical identity?
- [ ] Is there an identifier retirement and anti-reuse policy?
- [ ] Are SANs used for hostname verification distinguished from SANs used for principal mapping?
- [ ] Does the profile specify the exact GeneralName type used as the primary identifier?
- [ ] Are canonicalization rules defined separately for each SAN type?
- [ ] Does the URI have a governed scheme, authority, and namespace structure?
- [ ] Does `otherName` have a published OID, encoding, and comparison rules?
- [ ] Is mapping bound to trust domain and certificate profile?
- [ ] Are multiple SANs or ambiguous multiple mapping results rejected?
- [ ] Does the mapping cache have expiration and invalidation mechanisms?
- [ ] Are SAN changes, CA changes, revocation, and principal deletion controlled?
- [ ] Are certificate verification and principal mapping separated from application authorization?
- [ ] Can mapping decisions be audited without logging secrets?

## 16. Analysis Exercise

A service receives client certificates from two PKIs: production PKI and test PKI. Both can issue URI SANs with the exact same textual structure. A workload certificate contains:

~~~text
Subject Alternative Name:
  DNS: api.example.test
  IP Address: 192.0.2.25
  URI: urn:example:identity:workload:payments:production:api-042
~~~

The registry has a record mapping this URI to principal **payments-api-042**. Another certificate from the test PKI also contains that exact URI. Additionally, the workload's hostname is changed in a new deployment, while the logical service remains the same subject.

Analyze:

1. Why can you not look up solely by the URI string while ignoring the trust domain?
2. Which decision should the DNS SAN be used for in this example?
3. Is the IP SAN a stable identifier for the workload? Why?
4. When the hostname changes while the primary URI remains governed and unchanged, should the principal change?
5. May the certificate from the test PKI map to the production principal?
6. If the registry returns two principals for the same mapping key, how should the system handle it?
7. If the workload is deleted, what must be done with the URI, old certificates, and caches?
8. If the workload rotates keys while remaining the same logical service, what workflow keeps mapping stable?
9. When the production CA is rotated within the same trust domain, what needs to change and what can stay the same?
10. If SAN contains a wildcard DNS, can it be used as a unique ID of a single instance?

**Self-Check Hints:**

- Trust domain and profile are part of mapping scope; identical strings do not mean identical subjects.
- DNS SAN supports hostname verification; the URI is chosen by the profile as the workload identifier in the example.
- IP is a network address and can be reallocated.
- Changing hostname does not necessarily change the logical principal if the primary identifier remains valid.
- Certificates from test PKI must not be accepted as production principals.
- Ambiguous mappings must be rejected or handled through a controlled registry remediation workflow.
- Upon deleting a workload, retire the URI, revoke related certificates, and invalidate caches.
- Key rotation requires a new CSR and certificate, yet can keep the URI if logical identity is unchanged and request authority is re-verified.
- CA rotation requires updating trust configuration; principals can stay unchanged if trust domain and profile remain approved.
- A wildcard DNS represents a scope of names and does not uniquely identify a single instance.

SAN becomes a stable identifier only when data type, namespace, issuance authority, normalization rules, and lifecycle are governed. Choose attributes that accurately reflect the subject to identify, bind mapping to trust domain and profile, and separate routing names from principal identifiers. Only after a certificate passes PKI verification should the system map the selected SAN to a principal and apply separate authorization. This practice enables key rotation, renewal, or infrastructure migration without identity confusion, while preventing old identifiers or other namespaces from being used to gain the current subject's privileges.

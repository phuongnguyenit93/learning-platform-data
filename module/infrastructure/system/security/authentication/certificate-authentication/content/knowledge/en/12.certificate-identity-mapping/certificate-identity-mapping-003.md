# Acceptance Policies by CA, Identity Domain, and Certificate Purpose

A certificate with a valid signature is not inherently accepted in every system. A CA can issue certificates for many different organizations, environments, and subject types; a certificate properly issued for a test environment may still not be permitted in production. Similarly, a server authentication certificate is not automatically suitable for user authentication or code signing.

A certificate acceptance policy must combine at least three factors: the authorized issuing CA or trust anchor, the identity domain to which the subject must belong, and the intended purpose for which the certificate was issued. These factors must be evaluated alongside the certificate path, target identity, validity period, revocation status, and algorithm policy. Checking only the CA or only matching a name can cause the system to accept a certificate that is cryptographically sound yet outside the intended trust scope.

This lesson belongs to module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chapter `Identity Mapping`. The content presents certificate acceptance policies in PKI at a general security level, independent of programming language and deployment platform.

After this lesson, you will be able to:

- Explain why trusting a CA does not mean accepting every certificate issued by that CA.
- Identify permitted identity domains and namespaces for each subject type.
- Apply Key Usage, Extended Key Usage, and Certificate Policies according to purpose.
- Design policies separated by CA, environment, subject type, and service.
- Evaluate cross-certified paths, intermediate CAs, and name constraints in acceptance decisions.
- Distinguish certificate authentication from access authorization.
- Build a decision workflow and test suite for certificates with the right CA but wrong identity or purpose.

## 1. Why Is a Multi-Condition Acceptance Policy Needed?

A PKI may serve multiple business domains within one organization or across multiple organizations. A single CA may issue certificates for employees, devices, internal services, and public servers. If every application only checks signatures and the CA's presence in a trust store, a certificate issued for one purpose could be used for another.

Examples:

- An internal CA issues certificates for both test servers and production servers.
- A partner CA issues certificates for a data exchange system, but is not permitted to authenticate internal users.
- A device CA issues certificates for sensors, but is not permitted to issue workload identities for a payment service.
- A certificate carrying an EKU for client authentication must not be used as a server authentication certificate unless the profile permits it.
- A certificate belonging to domain `test.example` must not be accepted when the service requires an identity in domain `prod.example`.

An acceptance policy answers the question: **is this certificate permitted to represent this subject in the current role and context?**

An acceptance decision is not merely the outcome of a cryptographic check. It is the result of multiple conditions:

| Condition | Question |
|---|---|
| Trust path | Does the certificate have a valid path to a configured trust anchor? |
| Authorized CA | Is that CA authorized to issue the type of identity under consideration? |
| Identity domain | Does the subject belong to an allowed namespace or administrative domain? |
| Specific identity | Does the SAN or identifier in the certificate match the expected target? |
| Purpose | Do Key Usage, EKU, and profile fit the role? |
| Certificate policy | Do Policy OIDs and path constraints meet requirements? |
| Status | Is the certificate within validity and unrevoked per policy? |
| Algorithms | Are keys, signatures, and parameters acceptable? |

Each condition addresses a distinct aspect. For example, a trusted CA does not confirm that the name in the certificate matches the service being connected to. A matching EKU does not prove the subject belongs to the right tenant. A matching DNS name does not by itself prove the CA has authority to issue certificates for that namespace.

## 2. Trusting a CA Is Not Accepting All Its Certificates

A trust anchor is the starting point of trust configured or governed by the relying party. When a certificate path terminates at a trust anchor, the relying party has a basis to trust the signatures of issuers along the path according to policy. However, the scope of acceptance also depends on how the application uses the certificate.

Distinguish between:

- **Trusting a CA:** accepting the CA or CA key as a trust point for a defined scope.
- **Authorizing a CA to issue:** specifying which subject types or namespaces the CA is permitted to certify.
- **Accepting a certificate:** deciding whether a specific certificate fits the identity, purpose, and current context.
- **Authorization:** deciding which actions an authenticated subject may perform on which resources.

A trust store containing a CA does not necessarily mean every application must accept every certificate from that CA. For example, an operating system may trust a public CA to authenticate Internet servers, while an internal service accepts only a set of internal CAs for workload identities.

Similarly, an internal CA may issue server certificates, client certificates, and document-signing certificates. Each application must restrict accepted certificate types using profiles, EKU, namespaces, and dedicated policies.

### Example: Same CA, Different Scope

Suppose `Corporate Issuing CA` issues two certificates:

- `api.prod.example`, server authentication EKU, belonging to the production domain.
- `analyst-test`, client authentication EKU, belonging to the test domain.

Both can build a path to the same trust anchor. A production API service should accept only the first certificate if all other conditions pass. It must reject the second certificate for wrong identity and purpose, even though the CA signature is valid.

Do not use a naive rule like "accept if the issuer is in the trust store." Specify which CA is permitted to issue for which namespace and in which role a certificate may be used.

## 3. Defining Identity Domains and Namespaces

An identity domain is an administrative scope in which an identifier has meaning and is managed by an authoritative body. Namespaces distinguish subjects, prevent name collisions, and bound the scope a CA is authorized to certify.

Examples of distinct domains:

- User domain: employees, contractors, or partners.
- Device domain: workstations, servers, network gear, or sensors.
- Workload domain: services, automated jobs, or service mesh components.
- Public server domain: DNS names controlled by the organization.
- Environment domain: development, test, staging, and production.
- Organizational domain: specific company, unit, tenant, or partner.

A short identifier like `payments` is ambiguous if it appears across multiple environments or units. A namespaced identifier can represent this more clearly, for example:

```text
urn:example:finance:prod:workload:payments
urn:example:finance:test:workload:payments
urn:example:devices:branch-12:sensor:temperature-07
```

The strings above merely illustrate namespace separation. The organization must govern identifier syntax, issuance sources, uniqueness, registration authority, and lifecycle.

### Namespace Design Principles

**Clear ownership.** Every namespace must have an organizational unit or authority responsible for issuing and revoking identifiers.

**Uniqueness within scope.** Define whether identifiers are unique organization-wide or unique only within a tenant, environment, or subject type.

**No arbitrary reuse.** If an old identifier is given to a new subject, old certificates or historical logs can cause confusion. Define transfer procedures and quarantine periods if reuse occurs.

**Environment isolation.** Test identities must not automatically hold validity in production. Separate namespaces, CAs, trust anchors, or profiles can enforce this boundary.

**Restricted registration rights.** A subject may only request certificates within namespaces it is authorized to manage. Never allow self-asserting another service's or user's name without verification.

**Minimal identity data.** Include only necessary attributes in certificates; sensitive or frequently changing details can be managed in a separate identity system.

## 4. Mapping Identity Domains to X.509 Fields and Extensions

X.509 provides fields and extensions for representing identities, but an attribute's presence in a certificate does not by itself prove that attribute is true. The CA must verify before issuance, and the relying party must match according to profile.

| Field or Extension | Function | Use in Policy |
|---|---|---|
| Subject Distinguished Name | Represents the subject's distinguished name | May hold organizational info or identifiers per convention; avoid relying on non-unique display names |
| Subject Alternative Name (SAN) | Holds DNS names, IP addresses, URIs, emails, and other name types | Match against target identifier by exact GeneralName type and rules |
| Basic Constraints | Indicates whether the certificate is a CA and limits path length | Verify CA issuance authority along the path |
| Name Constraints | Restricts namespaces that subordinate CAs may certify | Prevent CAs from issuing certificates outside authorized name domains |
| Key Usage | Restricts cryptographic key operations such as digitalSignature or keyCertSign | Verify cryptographic capability matches the role |
| Extended Key Usage | States intended application purposes such as serverAuth or clientAuth | Restrict the certificate to its issued role |
| Certificate Policies | Holds policy OIDs and related qualifiers | Map to governed issuance profiles or policies |
| Policy Constraints / Inhibit Any Policy | Controls policy processing across the path | Enforce policy constraints during chain verification |

### Subject and SAN

Subject may contain Common Name, Organization, Organizational Unit, and other DN components. These attributes are useful in some administrative domains, yet display names can collide or change. Do not use CN as a general rule to replace SAN verification for hostnames.

SAN may contain multiple identifier types. The verifier must compare matching types: DNS name with DNS name, IP address with iPAddress, URI with URI according to profile rules. Do not arbitrarily convert between types merely because character strings look similar.

For example, a certificate containing `dNSName=api.prod.example` does not automatically represent a workload with a separate URI identifier. If the application requires a URI-form workload identity, it must check the exact URI or the identifier mechanism defined by the profile.

### Name Constraints

Name Constraints can restrict the names a subordinate CA is allowed to certify. This is an important mechanism for narrowing issuance scope within a path. However, it does not replace application policy: the verifier still needs to check whether the end-entity certificate matches the expected identity.

A CA constrained to `prod.example` must not issue certificates for `test.example`. If a path contains a Name Constraints violation, reject it according to verification rules.

## 5. Policies by CA and Issuance Role

An organization should explicitly specify which CA is permitted to issue which certificate types. A CA-role matrix helps limit the use of certificates that have valid signatures but wrong purposes.

Example:

| CA or Issuance Domain | Permitted Identities | Permitted Purposes | Example Acceptance Scope |
|---|---|---|---|
| Public server CA | Verified DNS names | Server authentication | Clients accessing Internet services |
| Internal user CA | Users in organizational directory | Client auth or signing per profile | Internal access portal |
| Device CA | Devices registered in management system | Device authentication | Device network or gateway |
| Production workload CA | Workloads in production namespace | Service authentication or mTLS | Production service mesh |
| Test CA | Identities in test environment | Testing in dedicated domain | Development/test environments |
| Partner CA | Agreed partner identities | Data exchange per agreement | Partner integration gateway |

This is a design example. Actual CA names and scopes must be defined in organizational policy.

### Separating CAs by Environment

Separating CAs or trust anchors by environment reduces the risk of test certificates being accepted in production. If a single CA is shared, strong additional constraints must exist, such as namespaces, policy OIDs, EKU, Name Constraints, and application identity checks.

Do not rely solely on a naming prefix like `test-` to distinguish environments if that rule is not enforced at both the CA and verifier. A subject could self-assert a production-like name if the issuance system does not verify permissions.

### Separating CAs by Subject Type

Separate CAs or profiles can be used for users, devices, workloads, and servers. This helps restrict issuance authority and simplifies acceptance policies. However, separating CAs does not replace checking specific identities, EKU, and access permissions.

If a CA is shared across multiple subject types, applications must inspect attributes and purpose so a device certificate is not mistakenly accepted as a user certificate.

## 6. Purpose Policies: Key Usage and Extended Key Usage

Certificate usage purpose must be checked independently of identity and CA. A certificate may represent the right subject yet still be disallowed for the current operation.

### Key Usage

Key Usage restricts permitted cryptographic operations on the certificate's public key. Common bits include:

- `digitalSignature`: used for appropriate digital signature purposes.
- `keyEncipherment`: used in key encryption mechanisms permitted by profile.
- `keyAgreement`: used in key agreement.
- `keyCertSign`: used for signing CA certificates.
- `cRLSign`: used for signing CRLs.
- `contentCommitment` (historically known as nonRepudiation): tied to specific signing purposes with special requirements.

Verifiers must check bits appropriate to how the key is used. Do not infer that having `digitalSignature` permits the certificate for every signing purpose or every protocol.

### Extended Key Usage

EKU describes intended application purposes. Some common OIDs:

| EKU | General Purpose |
|---|---|
| `serverAuth` | TLS server authentication |
| `clientAuth` | TLS client authentication |
| `codeSigning` | Code signing |
| `emailProtection` | Email protection |
| `timeStamping` | Timestamping service |
| `OCSPSigning` | Signing OCSP responses |

When EKU is present, applications must enforce rules matching the profile and requested purpose. A certificate carrying only `clientAuth` must not be accepted as a `serverAuth` certificate under policies requiring separation of the two roles.

Absence of EKU or presence of `anyExtendedKeyUsage` must be handled per applicable standards and profiles. Never assume missing EKU always means "all purposes permitted"; nor invent local rules contradicting the profile. Policy must explicitly state permitted behavior for each certificate type.

Key Usage and EKU may appear together. When both are present, usage must comply with relevant constraints of both. Having matching bits or EKU does not by itself grant resource access rights.

## 7. Certificate Policies and Mapping to Internal Profiles

Certificate Policies can contain one or more Policy OIDs indicating the policy under which the certificate was issued. An organization can use OIDs to distinguish certificate profiles, identity verification assurance levels, or usage conditions.

Examples of internal profiles that may be defined:

- Public server authentication profile.
- Internal workload authentication profile.
- Managed device profile.
- Privileged user authentication profile.
- Approved document signing profile.

An OID is merely a policy identifier. Its meaning and assurance level must be defined, governed, and published by the organization to stakeholders. Do not treat the presence of an unfamiliar OID as proof of high security assurance.

When a verifier uses Certificate Policies, it must:

1. Specify which OIDs are accepted for the application or transaction.
2. Map OIDs to documented profiles with clear owners.
3. Verify how policies are processed across the path, including policy constraints if present.
4. Define behavior when policies are absent, unrecognized, or fail requirements.
5. Never automatically accept `anyPolicy` or unknown policies when policy requires a specific profile.

Policy OIDs do not replace EKU. EKU describes application purpose; Certificate Policies describe issuance or usage policy per profile. Both may be required simultaneously while answering different questions.

## 8. Combining CA, Identity Domain, and Purpose

A sound acceptance policy combines conditions explicitly. A matrix can define which certificate types are allowed in each context.

| Authentication Context | Accepted CA/Domain | Required Identity Match | Required Purpose |
|---|---|---|---|
| Client accessing public API | Configured public CA | Target DNS name | serverAuth and appropriate Key Usage |
| Gateway authenticating internal workload | Production workload CA | Expected workload URI or namespace | Workload peer EKU/profile |
| Device accessing internal network | Governed device CA | Registered device ID | clientAuth or corresponding device profile |
| User accessing privileged portal | Designated internal user CA | User ID from directory | clientAuth and user auth profile |
| Test service | Test CA and namespace | Test environment identity | Purpose restricted to testing |
| Partner integration gateway | Approved partner CA | Registered partner identity | Purpose and policy per agreement |

A certificate is accepted only if it meets all mandatory conditions in the corresponding policy row. For instance, a certificate from the right CA but belonging to a test namespace must still be rejected in production. A certificate in the right namespace carrying only `clientAuth` EKU must not serve as a server certificate if policy requires `serverAuth`.

### Decision Example

Suppose a production backend requires a workload certificate with identity `urn:example:finance:prod:workload:payments`.

The presented certificate has these attributes:

- Path terminates at the configured production workload CA.
- SAN contains the exact URI identifier.
- EKU matches workload authentication per profile.
- Key Usage matches the TLS mechanism in use.
- Certificate Policy OID belongs to the production workload profile.
- Certificate is within validity, unrevoked, and uses accepted algorithms.

If all path and policy checks pass, the backend can authenticate the peer as the registered workload. Afterward, the backend must still apply authorization to decide whether the workload is permitted to call the specific API.

If even one critical condition fails—such as the URI belonging to a test namespace or an unacceptable policy OID—the backend must reject the certificate for the production context.

## 9. Cross-Certified Paths and Intermediate CAs

An intermediate CA may hold multiple certificates cross-signed by different higher-level CAs. Consequently, the same end-entity certificate can sometimes build multiple paths to different trust anchors.

Each path may carry different trust scopes and policies. The verifier should not merely pick the first path found. Evaluate each candidate path by checking:

- Is the trust anchor authorized for the application and identity domain?
- Is the intermediate CA permitted to issue for that namespace?
- Are Name Constraints respected?
- Are Policy OIDs accepted along the entire path?
- Are algorithms and validity periods of every certificate valid?
- Is the revocation status of certificates acceptable?

For example, an intermediate CA is cross-signed by both an enterprise CA and a partner CA. An internal application is only permitted to terminate paths at the enterprise CA. A path terminating at the partner CA is unacceptable for that application, even if signatures and certificate structures are valid.

Never expand the trust store automatically to pick an easier-to-verify path. Trust anchors are a governance decision, not an artifact of path-building algorithms.

## 10. Mapping Identity to Access Rights

Accepting a certificate only establishes a proven identity within a trust scope. It does not by itself decide what the subject is allowed to do.

A decision flow may include:

1. Verify path and trust anchor.
2. Determine authorized CA and profile.
3. Map SAN or certificate identifier to a subject record.
4. Check namespace, status, and purpose.
5. Establish authenticated identity.
6. Apply authorization policy for resource and action.

For example, two workloads both hold valid certificates from the production workload CA. Workload A is only permitted to read reporting data; workload B is permitted to create transactions. Certificates authenticate each workload's identity, while specific permissions come from access policies.

Do not embed all frequently changing access rights into certificates. Certificates are typically suited to carrying relatively stable identities and constraints. Permissions vary by role, resource, time, risk, and business state, so they should be evaluated at request time.

### Do Not Use Self-Asserted Attributes as Permissions

A Subject or SAN field is only trustworthy within the verified CA and acceptance policy scope. Never grant administrative rights merely because a certificate contains the strings `admin`, `root`, or a privileged group name. Map the identifier to an authoritative identity source and apply separate authorization.

## 11. Acceptance Decision Workflow

A workflow can be structured as follows:

```text
Receive certificate and request context
              |
              v
Build and verify certification path
              |
              v
Is trust anchor / CA permitted?
              |
              v
Check namespace and target identity
              |
              v
Check Key Usage, EKU, and policy OID
              |
              v
Check validity, revocation, algorithms
              |
              v
All mandatory conditions met?
          /             \
        Yes              No
        |                  |
        v                  v
Authenticate identity   Reject and log
        |               safely-handled reason
        v
Resource-based authorization
        |
        v
Allow or deny action
```

Steps may execute in different orders depending on the validator, but every mandatory condition must be checked prior to acceptance. Never skip a condition merely because another step succeeded.

A simple logical expression:

```text
ACCEPT =
    trusted_path
    AND issuer_allowed_for_context
    AND identity_matches_expected_domain
    AND purpose_allowed
    AND policy_profile_accepted
    AND validity_and_status_acceptable
    AND algorithms_acceptable
```

This expression merely illustrates combined logic. Real policies must explicitly define mandatory conditions, valid exceptions, and handling when a condition cannot be checked.

### Default Behavior

If the authorized CA, namespace, or purpose cannot be determined, do not guess from display names or valid signatures. Reject per policy and require governance updates if a legitimate need exists.

If the revocation status service is unavailable, apply the defined policy for unknown status. Never turn an infrastructure outage into certificate acceptance.

If multiple paths exist, pick only a path satisfying the application's trust domain and policy. Never switch to a broader trust anchor to avoid errors.

## 12. Common Misconfigurations and Risks

### Trusting Every Certificate from a CA

A single CA may issue many certificate types. If an application accepts all of them, device or test certificates might be used in a production server role.

Countermeasure: restrict CAs by role, namespace, EKU, and profile; verify the specific identity.

### Using CN Instead of the Required Identifier

Display names can collide, change, or lack namespaces. Relying solely on CN can lead to subject mis-mapping.

Countermeasure: use the profile-defined SAN type or identifier and match strictly by rule.

### Ignoring EKU or Key Usage

A certificate issued for one purpose can be used for another if the verifier ignores extensions.

Countermeasure: explicitly define required purposes and verify corresponding constraints.

### Using Undefined Policy OIDs

An OID appearing in a certificate without documentation or an owner provides no verifiable assurance.

Countermeasure: govern OIDs, profiles, verification procedures, and acceptance policies as part of PKI governance.

### Sharing a CA for Test and Production Without Boundaries

Without enforced namespaces or profiles, test certificates can be accepted in production.

Countermeasure: separate CAs/trust anchors or enforce strict identity, policy, and authorization boundaries; test across environments.

### Trusting the First Cross-Certified Path

A path builder might find a cryptographically valid chain ending at an inappropriate trust anchor.

Countermeasure: bind trust anchors per application and evaluate each path against policy.

### Confusing Authentication with Authorization

A valid certificate only proves identity within policy scope. It does not grant access to all resources.

Countermeasure: separate identity authentication from authorization decisions and test both.

### Automatically Relaxing Checks on Errors

Bypassing CA, EKU, revocation status, or hostname checks to keep connections alive can unintentionally widen trust domains.

Countermeasure: fail-secure; every exception must be approved, scope-limited, time-bound, and audited.

## 13. Practical Scenarios

### Scenario A: Right CA but Wrong Environment Domain

A certificate is issued by the enterprise CA, has a valid signature, and is within validity. SAN contains `service.test.example`, while the application expects identity `service.prod.example`.

Result: reject. The CA may be trusted, yet the identity does not belong to the environment domain expected by the application.

### Scenario B: Right Identity but Wrong Purpose

The certificate belongs to the right workload namespace and was issued by the production workload CA, but EKU allows only client authentication while the service requires a server authentication certificate per profile.

Result: reject for the server role. Do not ignore EKU because the workload name matches.

### Scenario C: Partner CA Trusted for One Service, Not All Services

A gateway is configured to trust a partner CA to accept certificates from a data exchange system. A certificate issued by that CA is used to access an internal administrative portal.

Result: reject if the administrative portal policy does not permit the partner CA or that namespace. Trust anchors must be scoped by context, not propagated into system-wide trust.

### Scenario D: Right CA and EKU, Wrong Policy OID

An application requires certificates issued under a profile with a specific OID. The certificate has the right CA and EKU but lacks the required policy OID.

Result: reject if the profile mandates that policy. Never infer assurance levels from CA or EKU in place of policy.

### Scenario E: Same Subject, Different Issuer

Two CAs issue certificates with identical Subjects for two subjects in different administrative domains. An application is only permitted to accept certificates from a designated internal CA.

Result: only the certificate with the matching path and CA is considered; matching Subject names do not make two identities equivalent.

### Scenario F: Workload Authenticates Successfully but Lacks API Permission

A workload holds a valid certificate, belongs to the production namespace, and has the right EKU. However, authorization policy does not grant permission to call an administrative endpoint.

Result: identity authentication succeeds, yet the action is denied. Never broaden permissions solely because a certificate is valid.

## 14. Testing Acceptance Policies

Testing must verify independent conditions as well as their combinations. Include cases with the right CA but wrong domain, right identity but wrong purpose, and valid certificate attributes without access permissions.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Valid CA and identity | Path to permitted CA, SAN in right namespace | Proceed to purpose and policy checks |
| Unauthorized CA | Valid signature but issuer outside allowlist for context | Reject |
| Right CA, wrong namespace | Trusted CA but SAN/URI belongs to test domain instead of prod | Reject |
| Wrong identity | SAN does not match expected subject or target name | Reject |
| Duplicate Subject, different issuer | Two CAs issue certificates with identical names | Accept only the authorized CA |
| Unsuitable EKU | clientAuth certificate used for serverAuth role | Reject |
| Unsuitable Key Usage | Required bit for purpose missing or invalid | Reject |
| Missing EKU | Profile specifies explicit handling for absence | Apply profile strictly; do not infer |
| Valid Policy OID | OID in accepted profile list | Proceed if other conditions pass |
| Unknown Policy OID | Undefined OID or unaccepted by policy | Reject if policy is mandatory |
| Name Constraints violated | Subordinate CA issues name outside scope | Reject path |
| Path length violated | Chain has too many subordinate CAs | Reject |
| Cross-certified path | Multiple paths exist, only one ends at permitted trust anchor | Select path matching policy |
| Test CA in production | Broad trust store yet environment policy mandates domain isolation | Reject test certificate |
| Expired certificate | notAfter has passed | Reject |
| Revoked certificate | CRL/OCSP reports revoked | Reject per policy |
| Unknown status | Insufficient status data | Apply unknown policy; do not treat as good |
| Prohibited algorithm | Key or signature outside permitted list | Reject |
| Authentication succeeds, lacks privilege | Valid certificate yet no permission on resource | Authorization denies |
| Self-asserted identity header | Subject sends forged identity metadata | Never use unverified metadata as acceptance basis |
| Unapproved new CA | Trust anchor added outside governance workflow | Prevent or detect and alert |

Test at both single-certificate and path levels. An extension may look valid in isolation yet fail in path context due to Name Constraints or policy constraints. Also verify that different components enforce the exact same policy for the same context.

## 15. Policy Governance Checklist

Before placing an acceptance policy into operation, answer:

1. Which CA is authorized to issue for each subject type and purpose?
2. Through what workflow are trust anchors distributed and modified?
3. Which namespaces represent users, devices, workloads, partners, and environments?
4. Who has authority to register identifiers within each namespace?
5. Which SAN or attributes are used for identity mapping?
6. Are there rules preventing duplicate and reused identifiers?
7. Which Key Usage and EKU values are mandatory for each role?
8. Which Policy OIDs are accepted and who governs their meaning?
9. How are Name Constraints and path length enforced?
10. Under which trust anchors and policies are cross-certified paths evaluated?
11. Are validity, revocation, and algorithms checked consistently?
12. Are CAs/trust stores separated across test, staging, and production?
13. How is certificate authentication separated from authorization?
14. When information is missing or errors occur, does the system fail securely?
15. Are changes to CAs, namespaces, profiles, and policies approved, logged, and tested?

## Conclusion

A certificate acceptance policy must combine authorized CA, identity domain, and intended usage within the proper context. Trusting a CA merely enables path building; it does not mean every certificate issued by that CA is suitable. Verifiers must check namespaces, SANs, Name Constraints, Key Usage, EKU, Certificate Policies, validity periods, revocation status, and algorithms against the profile.

A sound decision clearly distinguishes path validation, identity mapping, and authorization. Certificates with the right CA but wrong environment, wrong identity, or wrong purpose must be rejected. Authenticated certificates must still pass through authorization before performing actions. Explicit governance of CAs, namespaces, and profiles limits trust domains, reduces the risk of certificate misuse, and keeps authentication decisions consistent across systems.

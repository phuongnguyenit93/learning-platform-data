# Binding Certificate Profiles to SAN, Key Usage, and Extended Key Usage

A digital certificate does more than bind a public key to an identity. It also describes the contexts in which that key and identity are permitted to be used. In an X.509 certificate, Subject Alternative Name (SAN), Key Usage (KU), and Extended Key Usage (EKU) are key fields for establishing identity and constraining usage purpose. A certificate profile combines these fields with identity verification policies, subject types, validity periods, and other constraints.

If a certificate is issued with the wrong SAN, recipients may authenticate the wrong service name. If Key Usage or Extended Key Usage is overly broad, a key may be accepted for unintended purposes. If the fields conflict with one another, the certificate may be rejected or produce inconsistent interpretations across verifiers.

This lesson presents certificate profile principles at a general security level, independent of programming languages and deployment platforms.

## 1. What Is a Certificate Profile?

A certificate profile defines a set of rules for a specific type of certificate. A profile typically specifies:

- Eligible subject types: server, user, device, service, CA, or specialized purpose.
- Identity information that must be verified and how it is represented in Subject or SAN.
- Accepted algorithms, key types, and minimum strength levels.
- Mandatory, optional, or prohibited extensions, including Basic Constraints, Key Usage, and Extended Key Usage.
- Validity period, renewal policy, revocation, and key management requirements.
- Evidence to collect before issuance and how recipients verify the certificate.

Profiles help the CA issue certificates consistently and help relying parties understand clearly which identity the certificate represents and within what scope. A certificate with a valid signature can still be unfit for a connection's purpose if the profile, SAN, KU, or EKU does not align.

For example, a server certificate for `payments.example.org` needs to present the exact service name in SAN and be permitted for server authentication. A CA certificate needs the CA constraint in Basic Constraints and certificate-signing rights in Key Usage. These two certificate types should not share one profile merely because both contain a public key.

## 2. Subject and Subject Alternative Name

In X.509, the Subject field describes the certificate's subject via a Distinguished Name (DN). SAN is an extension allowing one or more alternative names or other identifiers bound to the subject. For many modern certificate types, SAN is the critical place to represent the names verifiers actually need to match.

SAN can hold multiple value types within the `GeneralName` structure, for example:

| SAN Type | Represented Data | Conceptual Example |
| --- | --- | --- |
| `dNSName` | DNS name | `api.example.org` |
| `iPAddress` | IP address | `192.0.2.15` or an IPv6 address |
| `uniformResourceIdentifier` | URI | `spiffe://example.org/service/payments` |
| `rfc822Name` | Email address | `operator@example.org` |
| `directoryName` | X.500 Distinguished Name | Organizational or subject identity in DN structure |
| `otherName` | Extensible typed identifier | A workload identifier under an agreed convention |

SAN types are not arbitrarily interchangeable. If a DNS name must be verified, the verifier must match against `dNSName`; a domain-like string in `commonName` or a URI does not automatically substitute for a DNS SAN. If connecting by IP address, the certificate needs an appropriate `iPAddress` value per verification policy.

### 2.1. SAN for Server Certificates

Suppose a service is accessed using the names:

- `api.example.org`
- `payments.example.org`

If the same certificate is permitted to represent both names, the profile may require both `dNSName` values in SAN. When a verifier connects to `payments.example.org`, it must check that the target name matches a certified DNS name under applicable matching rules.

Illustrative SAN content example:

```text
Subject:
  CN = Example Service

Subject Alternative Name:
  DNS:api.example.org
  DNS:payments.example.org
```

Subject in the example provides only a descriptive name. Hostname verification relies on SAN and protocol/application rules. CN should not be relied upon as a default fallback when SAN is missing or does not match.

### 2.2. Wildcard Names and Name Scope

A SAN may use wildcards per the rules of the application type and verification policy. For example, `*.example.org` is commonly used to represent one immediate child label, but should not be assumed to represent every level of names or every name sharing the suffix. Matching must follow applicable name verification rules; issuance profiles should constrain wildcards to avoid granting overly broad representation authority.

Wildcards should not be issued merely for operational convenience. Determine who controls the entire name scope covered by the wildcard, whether services share the same trust level, and the consequences if the private key is compromised. A wildcard certificate can widen impersonation scope if multiple systems share the key.

### 2.3. SAN for Users, Devices, and Workloads

SAN is not solely for DNS. An organization may use `rfc822Name`, URI, `directoryName`, or `otherName` to represent user, device, or workload identities. The vital condition is that the issuing and verifying sides agree on identifier type, normalization rules, and trusted data sources.

For instance, a workload-identifying URI needs a controlled namespace and issuance rules. If any subject can request a URI in a sensitive system's namespace, SAN ceases to reflect a trustworthy identity. The CA must verify ownership or assignment authority before issuance.

## 3. Key Usage: Constraining Cryptographic Operations

Key Usage is an X.509 extension indicating which cryptographic operations the public key in the certificate is permitted to serve. Verifiers must check KU when deciding whether to accept a certificate for a specific operation.

Common Key Usage bits include:

| Bit | General Meaning |
| --- | --- |
| `digitalSignature` | Use key to verify digital signatures for appropriate purposes. |
| `contentCommitment` (formerly often called `nonRepudiation`) | Indicates content commitment purpose per applicable policy and context. |
| `keyEncipherment` | Use key to protect or encrypt another key in supported mechanisms. |
| `dataEncipherment` | Use key directly for data encryption; rarely an appropriate choice in many modern architectures. |
| `keyAgreement` | Participate in key agreement. |
| `keyCertSign` | Used to verify signatures on CA-issued certificates. |
| `cRLSign` | Used to verify signatures on CRLs. |
| `encipherOnly` | One-way restriction for certain key agreement mechanisms; meaningful only when `keyAgreement` is set. |
| `decipherOnly` | Corresponding one-way restriction; meaningful only when `keyAgreement` is set. |

KU is the set of key permissions per certificate, not a list of business resource access rights. For example, `digitalSignature` does not mean the subject is permitted to sign every document in the organization; it only states the key may be used for signature operations under the appropriate profile and policy.

### 3.1. Key Usage Examples by Certificate Type

| Certificate Type | Common Key Usage | Rationale |
| --- | --- | --- |
| Modern TLS server using signatures in handshake | `digitalSignature` | Private key proves key control during authentication. |
| Certificate-issuing CA | `keyCertSign`, often also `cRLSign` if CA signs CRLs | CA key verifies certificate and/or CRL signatures. |
| User signing documents | `digitalSignature`, possibly `contentCommitment` per policy | Signing purpose is clearly constrained in profile. |
| Legacy mechanism using RSA key transport | May need `keyEncipherment` | Applies only when protocol and algorithm actually use that operation. |
| Key establishment via agreement mechanism | `keyAgreement` | Key participates in establishing a shared secret. |

The values in the table are directional examples, not mandatory configurations for every system. Cross-check protocols, algorithms, and applicable standards. All bits should not be enabled merely to avoid compatibility errors; overly broad KU undermines the effectiveness of usage restriction.

## 4. Extended Key Usage: Constraining Usage Purpose

Extended Key Usage (EKU) adds a higher-level classification of usage purpose. While KU describes cryptographic operations, EKU generally specifies which role or service the certificate is used for.

Several common EKU purposes:

| Purpose Name | OID | Common Role |
| --- | --- | --- |
| `serverAuth` | `1.3.6.1.5.5.7.3.1` | TLS server authentication. |
| `clientAuth` | `1.3.6.1.5.5.7.3.2` | TLS client authentication. |
| `codeSigning` | `1.3.6.1.5.5.7.3.3` | Code or software signature verification. |
| `emailProtection` | `1.3.6.1.5.5.7.3.4` | Email protection under appropriate mechanisms. |
| `timeStamping` | `1.3.6.1.5.5.7.3.8` | Signing timestamp tokens. |
| `OCSPSigning` | `1.3.6.1.5.5.7.3.9` | Signing OCSP responses per protocol conditions. |

EKU may contain one or more purposes. If this extension is present, the certificate should be accepted only for the indicated purposes permitted by the verifier's policy. If EKU is absent, lack of EKU restriction does not mean the certificate is permitted for every purpose; other constraints and policies still apply.

OID `anyExtendedKeyUsage` should not be interpreted as permission to bypass any policy. A verifier may require a specific EKU or reject certificates bearing only a generic EKU. Profiles should specify the exact required purposes rather than granting unnecessary broad scope.

## 5. Combining SAN, Key Usage, and Extended Key Usage

These three components answer different questions:

| Component | Core Question |
| --- | --- |
| SAN | Which names or identifiers does the certificate represent? |
| Key Usage | Which types of cryptographic operations is the key in the certificate permitted to perform? |
| Extended Key Usage | For which purpose or role is the certificate designated? |

Verifiers must combine these conditions. A server certificate needs a SAN matching the service name, KU permitting the signature or key mechanism required by the protocol, and EKU permitting `serverAuth` if the profile requires that EKU. If SAN matches yet EKU allows only `clientAuth`, the certificate is unfit for server authentication under the corresponding profile.

Likewise, a CA certificate must be checked for Basic Constraints to confirm `CA=TRUE`, while KU must include `keyCertSign` when the CA is used to sign certificates. Having `keyCertSign` alone without proper CA constraints is insufficient to turn an end-entity certificate into a CA.

### 5.1. Example Profile for a Server

An illustrative profile for an API server might specify:

```text
Certificate type: TLS server
Subject: organization name or descriptive identifier per policy
SAN:
  DNS: api.example.org
  DNS: payments.example.org
Basic Constraints:
  CA: FALSE
Key Usage:
  digitalSignature
Extended Key Usage:
  serverAuth
```

If the protocol or key type requires different operations, the profile must adjust KU per the corresponding standard. Do not copy this exact profile for every server certificate, as requirements may vary by algorithm, protocol, and verification policy.

### 5.2. Example Profile for an Intermediate CA

An intermediate CA may have the following profile:

```text
Certificate type: Intermediate CA
Basic Constraints:
  CA: TRUE
  pathLenConstraint: per hierarchy policy
Key Usage:
  keyCertSign
  cRLSign (if CA signs CRLs)
Extended Key Usage:
  per CA policy and system constraints
```

`pathLenConstraint` limits how many intermediate CAs may appear beneath that CA in the path. If the CA is scoped to a specific domain or certificate type, profiles and related name/policy constraints must also be considered. EKU on a CA can restrict the purposes of certificates in the path per verification rules; careful design and testing are needed to avoid inadvertently expanding or blocking purposes.

## 6. Consistency Between Key Usage and Extended Key Usage

KU and EKU must be designed so they do not conflict. For instance, a certificate with EKU `serverAuth` whose KU disallows the cryptographic operation required by the protocol will fail to work for that purpose. Conversely, KU with `digitalSignature` but EKU containing only `codeSigning` should not be accepted as a TLS server certificate if verifiers enforce EKU constraints.

Rules to remember:

- When both KU and EKU are present, both must permit the operation being performed.
- If KU is present, verifiers must check the relevant bits; do not infer permissions solely from key algorithm.
- If EKU is present, verifiers must match the intended purpose against listed OIDs and their own policies.
- Do not set unnecessary KU bits simply to make a certificate work across multiple contexts.
- Do not add unrelated EKUs to turn one certificate into a universal certificate for every role.
- For extensions marked critical, a verifier that does not understand or support the extension must handle it per X.509 rules and policy; never silently ignore a critical constraint.

RFC 5280 recommends marking Key Usage critical when present and recommends EKU generally remain non-critical. However, issuers must follow specific profiles and protocol requirements. Criticality does not replace checking extension contents.

## 7. Verifying Identity Before Placing Into SAN

SAN is meaningful only when the CA has verified the requester's right to that identifier. Issuance workflows must pair each SAN type with an appropriate verification source.

Example:

| Identifier Type | Evidence or Checks Potentially Needed |
| --- | --- |
| Public DNS name | DNS control, challenge response, or name verification process per CA policy. |
| Internal DNS name | Internal name management records, service owner, and administrative unit approval. |
| IP address | Proof of administrative authority or address allocation within the certified scope. |
| Email address | Mailbox control or user identity verification workflow. |
| Device identifier | Asset records, device ownership, and approved enrollment workflow. |
| Workload URI | Authority to issue identifiers in namespace and evidence workload falls within management scope. |

The CA should not trust self-declared SAN strings from the requester alone. Independent sources must verify, request authority must be bounded by role, and approvers must be logged. If a service changes owners or a DNS name transfers to another organization, existing certificates must be evaluated and may require revocation.

## 8. Role-Based Issuance Profiles

Organizations typically have multiple subject types. Using separate profiles avoids issuing overly broad certificates:

| Role | SAN or Identity | Directional KU / EKU |
| --- | --- | --- |
| Service server | DNS SAN or service identifier | KU per protocol; EKU `serverAuth`. |
| Client or workload | URI, DNS, or device identifier per policy | KU per protocol; EKU `clientAuth` for TLS client authentication. |
| Document signer | Verified individual/organizational identity | KU `digitalSignature`, EKU per accepted signing purpose. |
| Intermediate CA | CA identity | Basic Constraints `CA=TRUE`; KU `keyCertSign`, optionally `cRLSign`. |
| OCSP Responder | Responder identity | EKU `OCSPSigning` alongside appropriate authorization conditions. |

Not every user certificate needs the same EKU, and not every service should share one certificate for both server and client authentication. If one key serves multiple roles, revocation, authorization, investigation, and blast-radius containment when a key is compromised become harder.

## 9. Consequences of Overly Broad or Inconsistent Profiles

A profile granting too many SANs, KU bits, or EKUs can widen impersonation or key misuse scope:

- SAN containing names the subject does not control allows the certificate to impersonate the wrong service.
- Overly broad wildcards can cover services with different owners and sensitivity levels.
- KU with unnecessary bits allows keys to be used for operations beyond intended purpose.
- EKU listing `serverAuth`, `clientAuth`, and `codeSigning` without clear need lets one certificate be accepted across multiple roles.
- Missing Basic Constraints or improper CA configuration can cause mishandling of certificates in the path.
- Profile misalignment between CA and verifiers can cause one side to issue certificates that the other interprets differently or rejects.

The design principle is to issue the exact identity, exact purpose, and minimal scope. A dedicated certificate is generally easier to manage and revoke than a multipurpose certificate carrying unnecessary permissions.

## 10. Profile Lifecycle and Changes

Profiles are not static configurations forever. When service names, owners, algorithms, or business requirements change, CAs and verifiers must re-evaluate profiles.

A change management workflow should include:

1. Identifying rationale for change and scope of affected certificates.
2. Checking SAN verification sources and identifier request authority.
3. Re-evaluating KU, EKU, Basic Constraints, and related extensions.
4. Confirming protocols and verifiers interpret the new profile identically.
5. Issuing new certificates per approved profile; revoking old certificates if no longer fit or risky.
6. Monitoring verification errors and lingering usage of old certificates.
7. Recording profile version, approvers, and effective timestamp.

If a certificate was previously issued with an overly broad EKU, updating the profile for new issuances alone does not alter existing certificates. Determine whether old certificates must be revoked and reissued.

## 11. Checklist for Issuance and Verification

Before issuing or accepting a certificate, check:

1. Does the profile clearly define subject type and certificate purpose?
2. Is every SAN value verified via appropriate sources and within the subject's scope of control?
3. Are DNS names, IP addresses, URIs, or other identifiers placed in the correct GeneralName type?
4. Do verifiers match target identity against SAN using appropriate rules?
5. Does Key Usage include only cryptographic operations required for the role?
6. Does Extended Key Usage specify exact purposes without unnecessary expansion?
7. If both KU and EKU are present, are they consistent with each other and the protocol?
8. Are Basic Constraints and CA limits appropriate for the role?
9. Are policies on critical extensions, algorithms, validity, and revocation followed?
10. Do profile changes follow versioning, approval, reissuance, and legacy certificate revocation workflows?

SAN specifies the names or identifiers a certificate represents; Key Usage constrains key operations; Extended Key Usage constrains certificate usage purpose. A certificate profile combines these three components with identity verification workflows and trust policies. When the CA issues within proper bounds and verifiers check thoroughly, certificates clearly demonstrate who or which service is being authenticated, what the key is used for, and which purposes must be rejected.

# Subject Alternative Name and the Limitations of Common Name

In an X.509 digital certificate, subject identification information can appear in the Subject Distinguished Name (Subject DN) and in the Subject Alternative Name (SAN) extension. For service identity authentication—such as verifying the server serving a domain name—SAN is where identifiers checked under protocol rules reside. Common Name (CN) is an attribute inside the Subject DN that was historically widely used to record hostnames, but it is no longer an appropriate fallback source for modern service name verification.

Crucially, the verifier must compare the expected identity against the right identifier type in SAN. Seeing a certificate with a valid signature or a matching CN is not sufficient. The verifier must also check the trust chain, validity period, intended usage, revocation status, and proof that the subject controls the corresponding private key.

## 1. What Are Subject DN and Common Name?

Subject DN is the Distinguished Name describing the certificate's subject. It is a naming structure consisting of attributes such as organization, organizational unit, country, and Common Name. CN has attribute OID `2.5.4.3`; its value may record a person's name, organization name, device name, or a label specified by issuance policy.

In older server certificates, CN was commonly populated with a domain name, such as `portal.example.org`. Some legacy software read CN to decide whether a certificate matched the server being connected to. This practice created several unsafe assumptions:

- CN was designed as an attribute of a Distinguished Name, not a dedicated field for listing all service names represented by a certificate.
- A Subject DN can contain multiple attributes and name representations vary by issuance policy; CN is not a globally unique identifier.
- CN cannot flexibly and explicitly type multiple identifier kinds such as DNS names, IP addresses, email addresses, or URIs.
- Treating CN as a hostname varied across products, leading to inconsistent behavior.

Therefore, distinguish two questions: how Subject DN describes the subject in the X.509 naming structure, versus which alternative identifiers SAN lists for specific authentication purposes.

## 2. What Is Subject Alternative Name?

Subject Alternative Name is an X.509 version 3 certificate extension with Object Identifier (OID) `2.5.29.17`. SAN enables binding one or more typed identifiers to the same public key and subject. Because it is an extension signed by the CA alongside the certificate content, SAN values are protected by the certificate signature: altering a SAN value after issuance causes certificate signature verification to fail.

SAN uses the `GeneralName` structure, which can hold several identifier types. Common types include:

| Identifier Type | Meaning | Illustrative Example |
|---|---|---|
| `dNSName` | DNS name, typically used to authenticate a hostname or domain-based service | `portal.example.org` |
| `iPAddress` | IPv4 or IPv6 address | `192.0.2.10`, `2001:db8::10` |
| `rfc822Name` | Email address | `ops@example.org` |
| `uniformResourceIdentifier` | URI identifier per application policy | `spiffe://example.org/service/catalog` |
| `otherName` | Typed identifier defined by a specific profile or application | A custom-formatted service identifier |
| `directoryName` | Another X.509 Distinguished Name | A full Subject DN |
| `registeredID` | An Object Identifier (OID) | An identifier registered under a relevant convention |

SAN can contain multiple `dNSName` entries, multiple IP addresses, or a combination of multiple identifier types. This enables one certificate to represent multiple service names sharing key control, provided the CA verified them and issuance policy permits it. Each value must be evaluated according to its exact type; a string looking like an IP address inside `dNSName` does not become an `iPAddress`.

## 3. Why Is SAN Used to Verify Service Identity?

SAN explicitly distinguishes the identifier type declared by the certificate. The verifier knows whether it is checking a DNS name, an IP address, or another identifier type, and then applies the matching rules accordingly. This representation also lets a certificate list multiple names without cramming them into a single CN attribute.

For example, a certificate might contain:

```text
Subject:
  CN = portal.example.org

Subject Alternative Name:
  DNS: portal.example.org
  DNS: portal.example.net
  IP: 192.0.2.10
```

In this example, SAN declares two DNS names and one IP address. The verifier must match the identifier type to how the connection is actually made:

- When accessing `portal.example.org` by DNS name, compare against a matching `dNSName` entry.
- When accessing by IP address `192.0.2.10`, compare against a matching `iPAddress` entry.
- Do not infer that the certificate is valid for every subdomain of `example.org` merely because one SAN name belongs to that domain.

The expected service name must come from the trusted context of the connection, such as the target name requested by the user or an administratively configured service setting. Never pull the name from the certificate itself and treat it as the expected name; doing so turns the check into comparing a value against itself.

## 4. Limitations of Common Name in Hostname Verification

In modern service identity verification guidelines, Common Name is no longer used as a substitute identifier for hostnames. RFC 9525 specifies not using CN-ID to identify service identity; hostname verification relies on appropriate identifiers in SAN. This means:

- If SAN has no matching DNS name, a matching CN does not make the certificate valid for that host.
- If SAN has DNS names that do not match, do not ignore that failure and fall back to searching CN for a match.
- If SAN has other identifiers, use them only for their intended purpose and according to the rules of the corresponding identifier type.
- CN may still appear in Subject DN to describe the subject or support legacy systems, but should not be used as a fallback for modern hostname verification.

Examples:

| Subject CN | SAN DNS | Service Name to Verify | Name Verification Result |
|---|---|---|---|
| `portal.example.org` | None | `portal.example.org` | Fails under modern SAN rules; CN does not replace SAN |
| `portal.example.org` | `api.example.org` | `portal.example.org` | Fails; SAN does not match even though CN matches |
| `legacy.example.org` | `portal.example.org` | `portal.example.org` | Passes DNS matching step if other certificate and session checks also pass |
| `portal.example.org` | `portal.example.org` | `portal.example.org` | Passes DNS matching step; must still verify trust chain, validity, usage, and key control |

Not relying on CN reduces ambiguity between descriptive subject names and the service identity being verified. It also prevents situations where different verifiers accept the same certificate due to inconsistent CN fallback behaviors.

## 5. DNS Name Matching Workflow in SAN

When authenticating a service by DNS name, the relying party needs a reference identity prior to checking the certificate. The high-level workflow is as follows:

1. Determine the DNS name that the user or trusted configuration requested to connect to.
2. Build and validate the certification path to an accepted trust anchor.
3. Verify validity period, intended usage, CA constraints, revocation status, and cryptographic policy.
4. Read the `dNSName` entries in the subject certificate's SAN.
5. Normalize and match the reference name according to domain-name rules and the applicable protocol profile.
6. Pass name verification only if a matching SAN entry exists; never use CN to compensate for a missing or mismatched SAN.
7. Complete protocol authentication, including proof that the subject controls the private key corresponding to the certificate.

DNS name matching is not arbitrary string comparison. DNS names are case-insensitive, yet systems must handle IDNA rules for internationalized domain names, delimiters, canonical representations, and protocol rules accurately. Do not write ad-hoc normalization by stripping characters or performing partial matches; use a verification mechanism compliant with the protocol profile.

Never accept a name simply because it is a suffix or substring of a SAN. For example, a SAN of `portal.example.org` does not authenticate `evilportal.example.org`, `portal.example.org.attacker.invalid`, or `example.org`.

## 6. Wildcards in dNSName and Matching Scope

Some certificates use wildcards to represent a group of DNS names. For example, `*.example.org` can match `portal.example.org` if policy and validation rules permit. Wildcards reduce the number of certificates to manage, yet broaden the range of identities a single private key can represent.

Principles to apply when evaluating wildcards:

- Under modern verification rules, a wildcard may only appear in the leftmost label; do not treat `*` in arbitrary positions as valid.
- A wildcard represents a single DNS label and does not implicitly span multiple domain levels.
- `*.example.org` does not cover the apex `example.org` and does not cover `api.portal.example.org` under single-label rules.
- Partial wildcards such as `api*.example.org` should not be accepted in modern service identity verification.
- Organizational policy may prohibit wildcards altogether on sensitive domains or require narrower issuance scopes.

| Wildcard SAN | Reference Name | Result Under Single-Label Wildcard Rules |
|---|---|---|
| `*.example.org` | `portal.example.org` | Match |
| `*.example.org` | `example.org` | No match |
| `*.example.org` | `api.portal.example.org` | No match |
| `*.example.org` | `portal.example.net` | No match |
| `api*.example.org` | `api1.example.org` | Not accepted under modern wildcard rules |

Wildcards do not replace the duty to verify domain control during certificate issuance. If the private key of a wildcard certificate is compromised, an attacker can impersonate many services within the wildcard's scope. Therefore, carefully weigh name scope, validity lifetime, key storage, and revocation capabilities.

## 7. Verifying IP Addresses and Other SAN Types

IP addresses must be verified using SAN entries of type `iPAddress`. For IPv4, the value is represented as 4 octets; for IPv6, as 16 octets. Verifiers should convert the target address into its canonical binary representation and compare it against the SAN entry, rather than comparing text strings that may have multiple formatting variants.

For instance, if a service is accessed directly by IP address, the certificate needs a matching IP-type SAN entry. A `dNSName` entry containing the string `192.0.2.10` does not substitute for an `iPAddress` entry. A DNS name may resolve to an IP address, yet verification by DNS name and verification by IP address are two distinct identity checks.

For `rfc822Name`, `uniformResourceIdentifier`, and `otherName`, the relying party must understand the application profile governing how identifiers are constructed and matched. DNS matching rules cannot be applied to URIs, email addresses, or custom-typed identifiers. If an application has no explicit verification rule for a SAN type, do not guess its semantics.

## 8. Multi-Valued SANs and Trust Boundaries

A certificate can contain multiple SANs when a subject needs to be recognized via multiple names or identifier types. While useful when a service has multiple domain names, this also creates trust boundaries that must be managed:

- Every name added to SAN must be verified by the CA using procedures appropriate to that identifier type.
- Each new name in SAN expands the scope the certificate can represent; do not add names merely for deployment convenience without a clear need and verified control.
- Domains belonging to different organizations or environments should not be bundled into the same certificate if doing so creates unintended trust relationships.
- When a name is no longer under the subject's control, replace or revoke the appropriate certificate rather than continuing to rely on the stale SAN.
- The verifier checks only against the current reference name; the presence of other names in SAN does not make a non-matching name valid.

SAN can also disclose internal hostnames, unpublished service names, or system topology. Certificates are commonly distributed broadly to connecting clients and may be archived in public repositories or Certificate Transparency logs. Accordingly, include in SAN only identifiers that are necessary and cleared for exposure under the deployment model.

## 9. Structural and Issuance Rules Related to SAN

SAN is an X.509 v3 extension. The CA must construct properly typed values, encode them in the right format, and sign the certificate after verifying the requested identifiers. Important structural rules:

- SAN can contain one or more `GeneralName` entries; each entry has its own type and encoding.
- When the Subject DN is empty, the X.509 profile requires the Subject Alternative Name extension to be marked critical. This rule ensures certificate processors cannot ignore the extension carrying the alternative identity.
- The CA must verify control over every name or identifier placed in SAN, rather than verifying one name and automatically allowing additional names.
- Relying parties must handle critical extensions according to X.509 rules; if an unrecognized critical extension is encountered, it must not be silently ignored.
- SAN contents are protected by the certificate signature, yet a valid signature does not replace verifying identity, purpose, validity period, or revocation status.

Subject DN and SAN can coexist. If the CN in Subject DN differs from SAN, modern service name verification must rely on SAN according to the corresponding identifier type. A mismatch between the two fields is not a reason to fall back to CN.

## 10. Testing and Reviewing Verification Policies

A solid test suite should include both valid cases and cases that must be rejected. Use the scenario table below to audit verification logic independently of any specific language or platform:

| Scenario | Expected Result |
|---|---|
| SAN has `dNSName` matching the reference name exactly | Passes DNS matching step, provided other checks also pass |
| CN matches but SAN has no DNS name | Reject service name verification |
| CN matches but SAN DNS contains a different name | Reject; do not fall back to CN |
| SAN has matching IP type and address | Passes IP matching step, provided other checks also pass |
| SAN only has numeric DNS entry while connecting via IP literal | Reject IP match |
| SAN has a valid single-label wildcard | Accept if policy and protocol rules allow |
| Wildcard must match multiple name levels | Reject |
| Name is only a substring or suffix of SAN | Reject |
| SAN has multiple names and one matches the reference name | Passes that name match; chain, validity, and key control checks remain mandatory |
| SAN contains a URI but the application has no URI verification rule | Do not infer that the URI authenticates another identity |
| Certificate has valid SAN but is expired or revoked | Reject certificate per verification policy |
| Certificate has valid SAN but does not chain to a trust anchor | Reject certificate |

When auditing an existing system, review both issuance and verification processes:

1. From what source does the CA or registration authority obtain the SAN list, and how does it verify control?
2. Are there limits on the count, types, and scope of names permitted in SAN?
3. Where does the verifier obtain the reference name? Is that value independent of the certificate contents?
4. Does verifying DNS names and IP addresses use the right SAN types?
5. Does the system still use CN fallback or partial name matching?
6. Are wildcard rules overly permissive or inconsistent across components?
7. Are trust chains, validity periods, usage purposes, revocation, and proof of private key possession fully checked?
8. When a service name changes or leaves the subject's control, how is the certificate replaced and revoked?

## 11. Pitfalls to Avoid

- **"A matching CN is enough":** CN does not replace SAN in modern service identity verification.
- **"Having a SAN makes the certificate automatically trusted":** SAN only provides identifiers; signature, trust chain, validity, usage, revocation, and key control still require verification.
- **"All SANs are domain names":** SAN contains multiple `GeneralName` types; rules specific to each type must be used.
- **"An IP address can be placed in a DNS SAN":** Literal IPs must be checked via an `iPAddress` entry.
- **"Wildcards cover all subdomains":** Wildcards have restricted matching scope, typically a single label under modern verification rules.
- **"A name in SAN means the CA verified everything about the service":** The CA verifies control or information per issuance policy; that does not prove the service is uncompromised or always safe.
- **"Add extra names to SAN to avoid connection errors":** Every name widens the certificate's identity scope and requires verification, approval, and lifecycle management.

## 12. Summary of Design Principles

Subject DN describes the subject under the X.509 naming structure; CN is an attribute inside that structure and may still appear for descriptive or compatibility reasons. SAN is the extension designed to carry typed alternative identifiers, such as DNS, IP, email, URI, or application identifiers. In modern service identity verification, the relying party must compare the reference name against the appropriate SAN and never use CN as a fallback.

A complete authentication decision combines SAN matching with validating the certification path to a trust anchor, validity period, intended usage, revocation status, cryptographic policy, and proof of private key possession. When issuance and verification rules are clearly specified, SAN enables consistent representation of service identity and eliminates ambiguities caused by divergent CN interpretations.

## Standard References

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 9525 — Service Identity in TLS.

# Identity Forms in SAN: DNS, IP, URI, and Email Address

Subject Alternative Name (SAN) is an X.509 certificate extension used to record one or more identifiers bound to the subject. In practice, a certificate may represent a service accessed via a DNS name, a device identified by an IP address, an entity identified by a URI, or an email mailbox. SAN provides a standard structure to express these name types without cramming everything into the Subject Distinguished Name field.

Reading SAN goes beyond recognizing name strings. The verifier must know which identifier type is used, how that value is encoded, which rules the application applies to authenticate identity, and whether the certificate is trusted. A DNS name cannot be treated like an IP address; a URI is not automatically equivalent to a hostname; an email address must also be matched according to its proper context.

This material covers SAN under the X.509 standard and general identity verification principles, independent of programming language or deployment platform.

## 1. What Problem Does SAN Solve?

The `Subject` field in an X.509 certificate describes the subject using a Distinguished Name (DN). However, a single subject can be accessed or recognized through multiple different names. For example, a service might have the primary name `api.example.invalid`, while also being called via `api.internal.example.invalid` or an IP address. A certificate serving multiple names needs a clear way to represent those identifiers.

SAN is an extension with Object Identifier (OID) `2.5.29.17`. It holds a list of `GeneralName` values. Each entry has a defined type, such as DNS name, IP address, or email address. As a result, the verifier knows which rules to apply when interpreting and matching the value.

SAN is commonly used to describe:

- DNS names of servers or services.
- IPv4 or IPv6 addresses.
- Email addresses.
- URIs identifying a service or entity.
- Other identifier types supported by X.509, such as DN or OID.

A single certificate can carry multiple SAN entries and multiple `GeneralName` types simultaneously. For example, a service certificate may contain two DNS names and one IP address. That does not mean every application may treat all names interchangeably; each application must select the identifier type matching its authentication purpose.

## 2. GeneralName Structure in SAN

In X.509, SAN has ASN.1 type `GeneralNames`, which is a list of one or more `GeneralName` values. High-level structure:

```
SubjectAltName ::= GeneralNames

GeneralNames ::= SEQUENCE SIZE (1..MAX) OF GeneralName

GeneralName ::= CHOICE {
    otherName                 [0] OtherName,
    rfc822Name                [1] IA5String,
    dNSName                   [2] IA5String,
    x400Address               [3] ORAddress,
    directoryName             [4] Name,
    ediPartyName              [5] EDIPartyName,
    uniformResourceIdentifier [6] IA5String,
    iPAddress                 [7] OCTET STRING,
    registeredID              [8] OBJECT IDENTIFIER
}
```

This is a structural summary for reading. The `GeneralName` choices use distinct ASN.1 tags to denote data types. Four types common in Internet applications are:

| GeneralName Type | Tag | Contained Data | Illustrative Meaning Example |
|---|---:|---|---|
| `rfc822Name` | [1] | Email address string per valid syntax | `security@example.invalid` |
| `dNSName` | [2] | DNS domain name | `service.example.invalid` |
| `uniformResourceIdentifier` | [6] | Absolute URI | `spiffe://example.invalid/service/api` |
| `iPAddress` | [7] | IP address in raw bytes | IPv4 or IPv6 |

The remaining types also serve roles in specialized systems:

- `directoryName` contains a `Name` in DN structure.
- `registeredID` contains an Object Identifier used as an identifier.
- `otherName` allows expressing identifier types defined by a specific profile or application, such as certain service identifiers.
- `x400Address` and `ediPartyName` support specialized addressing models.

Never guess a `GeneralName` type solely by looking at a displayed string. A string resembling a domain name might actually sit inside a URI, an email, or another identifier type. The tag determines interpretation and matching rules.

## 3. dNSName: DNS Name Identity

`dNSName` represents a DNS domain name or hostname. This is the primary SAN type when authenticating a server by name, such as when a user accesses a service over a domain name.

Illustrative example:

```
Subject Alternative Name:
    DNS: api.example.invalid
    DNS: api.internal.example.invalid
    DNS: portal.example.invalid
```

The values above are three separate DNS identifiers. When an application needs to authenticate a host named `api.example.invalid`, it must find a `dNSName` matching the reference name the application is verifying according to protocol rules.

### DNS Interpretation Rules

- DNS names are case-insensitive under DNS rules.
- Internationalized domain names are typically represented in ASCII-compatible encoding (A-label) inside `dNSName` after conversion under appropriate IDNA rules.
- A trailing dot indicates an absolute DNS name in some contexts; normalization and matching must stay consistent with application rules.
- Subdomains are separate identifiers. A certificate for `api.example.invalid` does not automatically cover `admin.example.invalid`.
- DNS names are not IP addresses. Never compare a `dNSName` directly against an IP address string simply because the DNS name resolves to that IP.

### Wildcards in DNS Names

Some server authentication profiles permit DNS wildcards in SAN, such as `*.example.invalid`. Wildcards are typically restricted to the leftmost label and substitute for a single DNS label. Under applicable service rules, `*.example.invalid` can match `api.example.invalid`, yet should not be stretched to match `example.invalid` or `v2.api.example.invalid`.

Not all applications or policies allow wildcards. Some systems limit or prohibit wildcards based on risk level. Avoid partial wildcards like `api*.example.invalid`, multiple wildcards, or overly broad wildcards if the authentication profile forbids them. Matching rules must come from the protocol profile and policy, never invented from how a tool formats output.

### SAN and Common Name

In modern server authentication profiles, DNS names must be checked through SAN. Do not rely on Common Name (CN) inside `Subject` as a fallback when `dNSName` is absent or mismatches. RFC 9525 deprecates using CN-ID as a valid service identifier for TLS service authentication. Consequently, a certificate with an accurate-looking CN but no matching SAN may still need to be rejected.

## 4. iPAddress: IP Address Identity

`iPAddress` represents an IP address directly. Unlike `dNSName` which is an `IA5String`, the `iPAddress` value is encoded as an `OCTET STRING`:

- IPv4 uses 4 bytes.
- IPv6 uses 16 bytes.

Display example:

```
Subject Alternative Name:
    IP Address: 192.0.2.10
    IP Address: 2001:db8::10
```

The addresses in the example belong to documentation and illustration ranges. In an actual certificate, the data is stored as the binary bytes of the address, not a dot- or colon-delimited text string.

### How to Match IP Addresses

When a user or application connects directly to an IP address, the reference identifier is that IP address. The verifier must compare it against an `iPAddress` in SAN using the appropriate address representation. A `dNSName` cannot substitute simply because that DNS name resolves to the same address.

For example:

- If a user visits `https://192.0.2.10/`, the certificate needs a matching IP SAN for that address per the authentication profile.
- If a user visits `https://api.example.invalid/`, the application authenticates the reference DNS name using `dNSName`. That the name resolves to `192.0.2.10` does not turn the check into IP SAN verification.

A certificate with an IP SAN for IPv4 does not automatically cover the corresponding IPv6 address, or vice versa. Nor should an IP address displayed in `Subject` or inside a URI be confused with an `iPAddress` entry in SAN.

## 5. uniformResourceIdentifier: URI Identity

`uniformResourceIdentifier` represents a URI. By definition in the X.509 profile, a URI SAN value is an absolute URI—meaning it includes a scheme and valid URI structure under the corresponding syntax.

Example:

```
Subject Alternative Name:
    URI: spiffe://example.invalid/ns/production/sa/payment-api
    URI: urn:example:device:device-2048
```

A URI can identify a service, workload, resource, or entity within a specific identity domain. The meaning of the URI depends on the scheme and application profile. For instance, a scheme may specify how to interpret trust domain, namespace, or resource identifier components.

### URI SAN Is Not Equivalent to DNS SAN

A URI can contain a host, yet the full URI and a DNS name are two different identifier types. For example:

`https://api.example.invalid/v1/status`

is a URI; `api.example.invalid` is a DNS name. When an application authenticates the server in an HTTPS connection, it typically verifies a DNS-ID or IP-ID matching the URI's host according to service authentication rules. The presence of an arbitrary URI SAN does not automatically prove the server holds that DNS name.

For applications using URIs as primary identities, a profile must define exact rules for building reference URIs, normalizing, and matching. Some applications match the entire URI; some identity profiles designate specific meaningful components. Never arbitrarily strip the scheme, change case, percent-decode, or drop paths without a published rule.

### What to Check for URIs

- The URI must have valid syntax per the standard and application profile.
- The scheme must be permitted in the usage context.
- If the URI contains an authority or host, understand which portion serves as the identifier.
- Normalization and matching rules must be consistent between certificate issuer and verifier.
- Never infer access rights merely because a URI appears in SAN; the application must still enforce separate authorization policies.

## 6. rfc822Name: Email Address Identity

`rfc822Name` represents an email address following mailbox syntax. It is an `IA5String` inside SAN.

Example:

```
Subject Alternative Name:
    email: security@example.invalid
    email: certificate-owner@example.invalid
```

This type is useful when a certificate represents an email address or is used in an authentication, signing, or messaging protection workflow tied to a mailbox.

### Matching Email Addresses

An email address typically consists of a local-part and a domain part separated by `@`. These two parts obey different rules:

- The domain part follows domain-name rules and is generally case-insensitive.
- The local-part can be case-sensitive under email rules, although many practical systems treat it case-insensitively.
- Address forms with parentheses, comments, quoted strings, or special canonicalization must be handled per application syntax and policy.

Accordingly, do not lowercase an entire email address and assume two addresses are identical. Use matching rules defined by the authentication profile or identity management system. A certificate carrying an email SAN also does not independently prove that the mailbox still exists, is controlled by the same individual, or is authorized for every workflow.

## 7. One Certificate Can Contain Multiple SAN Types

A certificate can hold multiple `GeneralName` entries, including multiple values of the same type and values across different types.

Illustrative example:

```
X509v3 Subject Alternative Name:
    DNS: api.example.invalid
    DNS: api.internal.example.invalid
    IP Address: 192.0.2.10
    URI: spiffe://example.invalid/ns/prod/sa/api
    email: platform-security@example.invalid
```

This demonstrates that one certificate can express multiple ways to identify a subject. However, the verifier must not arbitrarily accept just any entry. The application must determine beforehand which identity type needs verification and where the reference value originates.

| Authentication Context | Identifier Type Typically Checked | Reference Example |
|---|---|---|
| Accessing a server via domain name | `dNSName` | `api.example.invalid` |
| Connecting directly via IP address | `iPAddress` | `192.0.2.10` |
| Authenticating a workload via URI per profile | `uniformResourceIdentifier` | `spiffe://example.invalid/ns/prod/sa/api` |
| Authenticating an identity tied to a mailbox | `rfc822Name` | `security@example.invalid` |

A certificate carrying multiple SANs does not imply all of them represent the same permissions or purposes. Key Usage, Extended Key Usage, certificate policies, and application rules must still be verified.

## 8. Relationship Between SAN and Subject

`Subject` is the DN describing the subject in `TBSCertificate`. SAN is the extension adding alternative names or identifiers. Both can appear together and complement each other.

Example:

```
Subject:
    O  = Example Services
    CN = Example Service

Subject Alternative Name:
    DNS: api.example.invalid
    DNS: api.internal.example.invalid
```

`Subject` provides organizational info or a subject name as a DN. SAN lists specific identifiers usable by authentication profiles. For modern server hostname verification, SAN holds the DNS or IP identifiers to match.

In some Internet certificate profiles, `Subject` DN can be empty if SAN supplies all required identity information. When `Subject` is empty, RFC 5280 requires SAN to be present and marked critical. That is a rule of the applicable profile, not a reason to assume every certificate with SAN must mark it critical.

Do not conclude that SAN is valid merely because `Subject` has a plausible name, or vice versa. Each field must be analyzed and verified according to its role.

## 9. SAN and Name Constraints in Certification Paths

Name Constraints is an extension that can appear in intermediate CA certificates to restrict the namespace for which that CA is allowed to issue child certificates. During certification path building, the verifier must confirm that names in subordinate certificates lie within permitted subtrees and outside excluded subtrees.

Name Constraints can apply to multiple `GeneralName` forms, including DNS names, email addresses, URIs, and IP addresses, according to rules specific to each type.

Conceptual policy examples:

- An intermediate CA is only allowed to issue certificates for DNS names under `services.example.invalid`.
- Another CA is prohibited from issuing certificates for a specific DNS domain.
- A CA is restricted to an IP address range or URI domain per policy profile.

These are path-level constraints, not filters an end application may ignore. If a subordinate certificate contains a name outside the permitted scope, the certification path may be invalid even when the cryptographic signature on the subordinate certificate verifies.

For URIs, Name Constraints rules have specific interpretation semantics, including checking the URI's host portion per defined syntax. Never apply DNS rules directly to an entire URI string. For IPs, values and constraint ranges are represented in binary form matching the address family.

## 10. Identity Verification Workflow from SAN

A verification workflow should start from the identity the application expects, not by reading a SAN and guessing whom to authenticate.

1. **Identify purpose:** are we authenticating a server, device, workload, user, or mailbox?
2. **Obtain reference identifier:** pull the DNS name, IP address, URI, or email from communication context and trust policy.
3. **Parse certificate:** decode the certificate and read SAN along with related fields.
4. **Select the matching GeneralName type:** DNS against `dNSName`, IP against `iPAddress`, URI against `uniformResourceIdentifier`, email against `rfc822Name`.
5. **Normalize under applicable rules:** handle internationalized DNS names, IP formats, or URIs per the exact profile; never normalize ad-hoc.
6. **Match identifier:** compare the reference against SAN per protocol or application rules.
7. **Validate certification path:** verify certificate signatures to an accepted trust anchor.
8. **Check validity and revocation:** evaluate `notBefore`, `notAfter`, and revocation status per policy.
9. **Check usage and constraints:** inspect Key Usage, EKU, Basic Constraints, Name Constraints, and critical extensions.
10. **Decide:** accept only when the identity matches and all required trust conditions pass.

For server authentication, the reference name is typically taken from the hostname the user or application intends to connect to. Do not replace it with a name self-declared by the certificate, a reverse DNS lookup, or an IP address obtained after DNS resolution unless specified by the protocol. This prevents attackers from altering how identity is determined prior to checking the certificate.

## 11. Normalization and Matching: Avoid Inventing Rules

The same identity can have multiple display forms. Normalization must adhere to the standard for each data type and application profile.

| SAN Type | Matching Considerations |
|---|---|
| `dNSName` | Match DNS names per DNS rules and authentication profile; handle IDNA and wildcards per policy |
| `iPAddress` | Compare 4-byte or 16-byte binary addresses, never raw display strings |
| `URI` | Validate absolute URI syntax and apply identifier rules specified by the scheme/application profile |
| `rfc822Name` | Parse mailbox and handle local-part/domain per email rules and policy |

Normalization errors that produce faulty outcomes include:

- Stripping all dots in DNS names or URIs.
- Comparing unnormalized IPv6 strings via text comparison.
- Lowercasing an entire email address without considering local-part rules.
- Treating URIs with the same host as the same identity even when scheme or path carries security meaning.
- Percent-decoding or percent-encoding URIs differently from the certificate issuer.
- Using DNS wildcards to authenticate IP addresses.

Use standards-compliant libraries and validators instead of hand-rolling matching logic for complex formats. Policy must explicitly state identifier types, sources of reference values, and mismatch handling.

## 12. Common Mistakes When Reading and Using SAN

| Mistake | Why It Is Dangerous | Mitigation |
|---|---|---|
| Reading only CN and ignoring SAN | May miss or misverify server identity | Use SAN per modern authentication profiles |
| Using `dNSName` to match an IP | Two `GeneralName` types have distinct types and semantics | Use `iPAddress` when reference is an IP address |
| Treating a URI SAN's host as a DNS SAN | URI and DNS are two distinct identifier types | Apply the exact URI or DNS profile |
| Treating an email SAN as proof an inbox is active | Certificates only record identifiers per issuance vetting | Verify mailbox control per policy |
| Accepting any wildcard | Broad wildcards can cover beyond intended scope | Restrict per authentication profile and policy |
| Not inspecting all SAN entries | Could overlook an important identifier or constraint | Parse all `GeneralNames` |
| Checking only SAN without verifying the CA | Attacker can self-generate a certificate with desired names | Verify signatures and chain to a trust anchor |
| Ignoring Name Constraints | Accepting subordinate certificates outside a CA's permitted scope | Enforce constraints during path building |
| Ignoring critical extensions | Might fail to enforce a mandatory security condition | Reject if unable to process a critical extension |

## 13. Practice Scenarios

**Scenario 1: DNS name missing from SAN**

A user visits `api.example.invalid`. The certificate has CN `api.example.invalid`, while SAN contains only `portal.example.invalid`. Can the certificate be accepted for a modern server connection?

No. CN does not replace DNS identifiers in SAN under modern TLS service verification rules. `dNSName` does not match, so it must be rejected.

**Scenario 2: DNS resolves to an IP present in SAN**

A user connects using `api.example.invalid`. DNS resolves that name to `192.0.2.10`. The certificate contains only IP SAN `192.0.2.10` and no matching `dNSName`. Can it be accepted?

You cannot rely solely on the resolved IP address. The connection's reference identity is the DNS name used by the client, so a matching `dNSName` must be checked under the authentication profile.

**Scenario 3: Connecting directly by IP address**

A user enters `192.0.2.10` directly. The certificate has `dNSName` `api.example.invalid`, and that name resolves to the IP address above. Is that sufficient for IP verification?

No. When the reference is an IP address, a matching `iPAddress` SAN is required. `dNSName` does not substitute for `iPAddress`.

**Scenario 4: URI SAN has matching host but different scheme**

An application expects URI `spiffe://example.invalid/service/api`, whereas the certificate contains `https://example.invalid/service/api`. Can the two values be treated as identical because host and path match?

Do not draw that conclusion automatically. The scheme may carry significance within the identity domain. Apply the matching rules of the URI profile in use; if the profile requires exact URI matching, the two values do not match.

**Scenario 5: Email SAN differs in local-part**

An application needs to authenticate `Admin@example.invalid`, whereas the certificate contains only `support@example.invalid`. Can it be accepted because the domain matches?

No. The two mailboxes have different local-parts. Email identity must be matched per policy, not merely by domain.

**Scenario 6: SAN contains multiple names**

A certificate contains three `dNSName` entries. The application connects to the second name in the list. Does that name need to appear first?

There is no general rule requiring the verified name to appear first in the SAN list. The verifier must find a matching entry by type and matching rules, while still checking the full certificate and trust policy.

## 14. Checklist When Designing and Checking SAN

Before accepting a certificate with SAN, answer these questions:

- Is SAN present and properly decoded under the `GeneralNames` structure?
- Does the authentication purpose require DNS, IP, URI, email, or another `GeneralName` type?
- From which trusted context is the reference value obtained?
- Is matching performed against the right `GeneralName` type?
- Are IDNA, wildcard, IP format, URI syntax, or mailbox rules applied consistently?
- Do you avoid falling back to CN as a substitute for SAN in modern server authentication?
- If Subject DN is empty, does SAN satisfy criticality requirements of the applicable certificate profile?
- Are Name Constraints along the CA chain enforced?
- Have signatures, certification path, validity period, revocation, Key Usage, and EKU been verified?
- Are critical extensions fully supported and processed?
- When no matching SAN exists, does the system reject authentication instead of guessing identity?

## 15. Decision Workflow

When reading or designing a certificate with SAN, proceed in order:

1. **Identify the entity:** clarify whether verifying a server, IP, URI, email, or another identifier type.
2. **Determine reference value:** obtain from the connection request, registered identity, or transaction context.
3. **Read GeneralName:** recognize the exact tag and data of each SAN entry.
4. **Apply matching rules:** use the corresponding standard and authentication profile without ad-hoc normalization.
5. **Check path and policy:** verify CA, validity period, revocation, usage, Name Constraints, and critical extensions.
6. **Reject on insufficient evidence:** never swap identifier types or lower verification standards just to make a connection succeed.
7. **Record necessary audit trail:** log the reference identifier, evaluated certificate, and check outcome per audit policy.

SAN allows one certificate to express multiple structured identity forms. `dNSName` is for DNS names, `iPAddress` for IP addresses, `uniformResourceIdentifier` for URIs, and `rfc822Name` for email addresses. Authentication is trustworthy only when the recipient picks the right identifier type, takes the reference value from an appropriate context, matches per published rules, and validates the complete certification path and related policies.

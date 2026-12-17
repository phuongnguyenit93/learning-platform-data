# Checking Name Constraints and Organizational Identity Constraints

In PKI, an intermediate CA is typically authorized to issue certificates for a specific subject scope. For example, a CA serving internal services may only issue certificates for names belonging to the organization's domain; a CA for one business unit may only issue certificates for identifiers belonging to that unit. If the verifier checks only the CA signature and certificate validity period, a validly signed certificate containing a name outside the authorized scope could still be accepted.

X.509 provides the **Name Constraints** extension to restrict the namespaces that certificates below a CA are permitted to use. Constraints can apply to DNS, email addresses, URIs, IP addresses, and Distinguished Names (DNs), along with other name forms defined in the standard. When combined with certificate chain validation, Name Constraints limits the scope of identities an intermediate CA can attest to.

This lesson presents certificate verification and organizational identity constraints at a general security level, independent of programming language, library, operating system, or deployment platform.

## What Problem Does Name Constraints Solve?

Suppose an organization has an intermediate CA tasked with issuing certificates for services under `corp.example`. This CA can sign a certificate for `api.corp.example`, yet if the CA key is misused or issuance workflows are misconfigured, it could also sign a certificate for `admin.external.example`. The CA's signature remains cryptographically valid. What must also be checked is whether that CA is permitted to issue certificates for the `external.example` namespace.

Name Constraints enables an upper CA to place limits on names appearing in certificates issued below it along the certification path. The verifier evaluates these limits during certificate path validation. As a result, an intermediate CA can be trusted for one domain or DN subtree without being free to certify arbitrary identities.

Name Constraints answers the question: **do the names in certificates below this CA lie within the name scope permitted by the trust path?** It does not fully answer the following questions:

- Is the subject truly the legal organization named in the certificate?
- Does the certificate requester have authority to represent the organization?
- Is the authenticated subject permitted to call a specific API or access a specific resource?
- Does the certificate have the right intended usage, unexpired validity, and unrevoked status?

These questions require other checks such as identity vetting, issuance policy, chain validation, Key Usage, Extended Key Usage (EKU), revocation status, and authorization.

## Structure of the Name Constraints Extension

Name Constraints is an extension inside a CA certificate. It has two constraint groups:

- `permittedSubtrees`: allowed namespaces. A name of a constrained type must fall within at least one permitted subtree.
- `excludedSubtrees`: excluded namespaces. A name must not fall within any excluded subtree.

Conceptual example:

```text
Intermediate CA: Corporate Services CA

permittedSubtrees:
  dNSName: corp.example
  directoryName: C=VN / O=Example Corporation

excludedSubtrees:
  dNSName: .restricted.corp.example
```

In this example, the CA is restricted to DNS domain `corp.example` and the DN branch belonging to organization `Example Corporation`; a specifically excluded subdomain is not accepted. This is a conceptual description, not complete configuration syntax for all certificate generation tools.

Per the X.509 profile of RFC 5280, Name Constraints must be marked **critical**. This compels the verifier to understand and enforce the extension. If a validator cannot process the critical extension or cannot evaluate the relevant name form, it must reject the path rather than silently skipping the limit. Name Constraints is placed in CA certificates; it is not used as an arbitrary attribute of an end-entity certificate to constrain itself.

### Combining Permitted and Excluded

For a constrained name type, a name must satisfy the permitted condition while simultaneously not falling into an excluded region. In other words, `excludedSubtrees` always eliminates names in forbidden regions, even if that name also matches a permitted region.

When a path has multiple CAs imposing limits, constraints accumulate:

- `permitted` regions must all be satisfied simultaneously; set-theoretically, the final scope is the intersection of permitted scopes along the path.
- `excluded` regions accumulate additively (union); a name excluded by any applicable constraint is invalid.

For example, an upper CA permits DNS only within `corp.example`, while an intermediate CA below it is permitted to issue only within `payments.corp.example`. Certificate `api.payments.corp.example` can lie within the intersection of both scopes. Certificate `hr.corp.example` lies outside the narrower scope of the lower CA and must be rejected, even though it still belongs to the domain allowed by the upper CA.

If no constraint exists for a particular name type, do not infer that this name type is forbidden. Declared subtrees, applicable name forms, and standard rules must be evaluated accurately; never interpret a DNS list as an automatic constraint on every other SAN type.

## Name Forms That Can Be Constrained

Name Constraints works with `GeneralName` forms in X.509. Common forms include DNS, email, URI, IP, and `directoryName`. Checking must follow the semantics of each name form; one generic string comparison cannot be used for all.

| Name Form | Common Location | Constraint Meaning |
|---|---|---|
| `dNSName` | SAN containing server or service DNS name | Limits permitted DNS domains or names |
| `rfc822Name` | SAN containing email address | Limits email mailboxes or domains |
| `uniformResourceIdentifier` | SAN containing identifier URI | Limits host part per URI name constraint rules |
| `iPAddress` | SAN containing IP address | Limits IP addresses or networks by mask |
| `directoryName` | Subject DN or DN name in SAN | Limits distinguished name subtree in DN tree |
| `registeredID` and other forms | OID-based identifier or specialized name form | Evaluated properly only when validator supports them and policy defines semantics |

### DNS Name Constraints

DNS constraints define the domain namespace a CA is allowed to certify. For example, constraint `corp.example` can permit `corp.example` and subdomains such as `api.corp.example`, `auth.dev.corp.example`. A constraint beginning with a dot such as `.corp.example` applies only to names strictly beneath that domain per DNS subtree rules, excluding the base name `corp.example` itself.

Illustrative examples:

| Constraint | Name | Outcome Under Subtree Semantics |
|---|---|---|
| `corp.example` | `corp.example` | Within scope |
| `corp.example` | `api.corp.example` | Within scope |
| `.corp.example` | `api.corp.example` | Within scope |
| `.corp.example` | `corp.example` | Not within the specified subordinate scope |
| `corp.example` | `corp-example.net` | Outside scope |

Comparisons must obey DNS name rules, label boundaries, and proper handling of internationalized domain names. Do not use simple substring matching: `notcorp.example` is not a subdomain of `corp.example` merely because the character string shares a trailing suffix.

### Email Name Constraints

For `rfc822Name`, constraints can restrict a specific mailbox or an email domain. For example, constraint `operator@corp.example` restricts to that exact mailbox; constraint `corp.example` can apply to mailboxes in that domain; the `.corp.example` form is used to constrain subdomains per email name constraint rules.

Do not confuse email addresses with server DNS names. The two forms have separate subtree rules. A CA permitted to issue certificates for server `mail.corp.example` does not automatically gain authority to issue certificates for all email addresses in that domain.

### URI Name Constraints

For URI-type SANs, name constraints focus on the host portion of the URI per X.509 rules; a constraint is not an arbitrary filter over the entire scheme, path, query, or fragment. For instance, if a workload identifier URI has host `service.corp.example`, the constraint restricts the corresponding host namespace.

If an organization wishes to distinguish URI types by scheme or path structure, additional application policy is required. Never assume a URI constraint controls every component of the URI.

### IP Address Name Constraints

IP constraints represent address ranges using a network address and mask. For example, a constraint equivalent to network `192.0.2.0/24` restricts addresses within that subnet. In X.509 structure, an IP name constraint value is encoded with address and mask octets, not merely a plain IP string.

When checking, accurately determine the IPv4 or IPv6 address family, mask, and representation. Do not perform textual address comparisons or ignore masks. An IPv6 address has multiple equivalent notations; checks must rely on canonical address representation.

### directoryName and Organizational Identity Branches

`directoryName` allows restricting DNs to a subtree in the X.500 name tree. This form is important when organizations use DNs to represent country, organization, unit, and subject.

Conceptual example of a DN branch:

```text
C=VN
  O=Example Corporation
    OU=Payments
      CN=Payment Gateway
```

If a CA is permitted to issue certificates under branch `C=VN / O=Example Corporation`, a deeper DN such as `OU=Payments / CN=Payment Gateway` can lie within that subtree under DN matching rules. A DN belonging to `O=Another Corporation` lies outside the permitted branch.

Do not check DNs by comparing display string prefixes. A DN is a structure of Relative Distinguished Names (RDNs) and must be matched per appropriate X.500/LDAP name rules. Display formatting can reverse component ordering depending on tools, and attribute normalization/matching rules matter as well. The string `O=Example Corporation West` does not automatically belong to branch `O=Example Corporation` simply by sharing a character prefix.

Attributes `O` (Organization), `OU` (Organizational Unit), `C` (Country), or `CN` may appear in Subject DN, yet their values do not by themselves prove legal standing or authority to represent. The CA/RA must verify organizational evidence during enrollment. Name Constraints restricts the namespace subordinate CAs are allowed to use; it does not replace organizational vetting.

## How Name Constraints Are Enforced Along a Certificate Path

Name Constraints is evaluated during certification path validation. A CA can impose limits on certificates below it in the path. The limits are not used to evaluate the name of the CA certificate itself carrying the extension; they apply to subsequent certificates along the path according to path processing rules.

```mermaid
flowchart TD
    T[Configured trust anchor] --> R[Root or upper CA]
    R --> I[Intermediate CA with Name Constraints]
    I --> L[End-entity certificate]
    L --> V[Verifier processes path]
    V --> A[Verify signatures and Basic Constraints]
    A --> B[Accumulate permitted/excluded subtrees]
    B --> C[Check Subject DN and relevant SAN names]
    C --> D{All names satisfy limits?}
    D -- Yes --> E[Continue validity, purpose, and status checks]
    D -- No --> F[Reject certificate path]
```

A validator typically needs to perform these tasks:

1. Build a path from the end-entity certificate to an accepted trust anchor.
2. Check signatures, Basic Constraints, Key Usage, and CA conditions of each intermediate certificate.
3. Collect Name Constraints from CAs carrying applicable extensions along the path.
4. Accumulate permitted and excluded subtrees in exact path-processing order.
5. Evaluate relevant names in Subject DN and SAN of subordinate certificates.
6. Reject if any name lies outside permitted scope, falls into an excluded region, or has an unprocessable critical extension.
7. Continue other verification checks such as validity period, EKU, certificate policies, and revocation status.

`self-issued` CA certificates (where Subject and Issuer match) have an exception in path validation: Name Constraints are not applied to intermediate self-issued certificates, unless it is the final certificate in the path. This rule supports CA rollover. `Self-issued` is not synonymous with `self-signed`; the validator must still enforce limits on the end-entity certificate and comply strictly with path-processing rules.

### Example Accumulating Limits Across Multiple CAs

Suppose a path has two intermediate CAs:

| Tier | Permitted DNS Limits | Excluded DNS Limits |
|---|---|---|
| Corporate CA | `corp.example` | `.blocked.corp.example` |
| Payments CA | `.payments.corp.example` | `.legacy.payments.corp.example` |

Illustrative outcomes:

| Name in End-Entity Certificate | Result | Reason |
|---|---|---|
| `api.payments.corp.example` | Accepted regarding Name Constraints | Within scopes permitted by both CAs and not excluded |
| `corp.example` | Rejected | Not within the narrower subtree Payments CA is allowed to issue |
| `hr.corp.example` | Rejected | Within Corporate CA scope but outside Payments CA scope |
| `db.legacy.payments.corp.example` | Rejected | Inside Payments CA excluded region |
| `service.blocked.corp.example` | Rejected | Inside Corporate CA excluded region |

"Accepted regarding Name Constraints" only means the name passed this check. The certificate can still be rejected for invalid signature, expiration, wrong EKU, revocation, service name mismatch against connection target, or local policy rejecting the CA.

## Organizational Identity Constraints in PKI Design

Organizations can partition namespaces into multiple domains of responsibility: Internet services, internal services, devices, users, workloads, staging environments, and production environments. CA structure and Name Constraints should reflect those boundaries.

Examples:

- A CA for public services is permitted to issue certificates only in public DNS domains controlled by the organization.
- A CA for internal workloads is permitted to issue identifier URIs or DNS names only within a defined internal namespace.
- A CA for a business unit is permitted to issue DNs only within that unit's organizational branch.
- A CA for devices may be restricted to a device namespace or dedicated identifier range.

Partitioning CAs by namespace limits damage if an intermediate CA is misused. However, Name Constraints restricts only name forms supported by the extension and enforced by the validator. If an organization puts business attributes or privileges into a custom extension, Name Constraints does not understand the meaning of that attribute. Applications must still verify custom claims or identifiers under separate policies.

### Do Not Confuse Name Constraints with Other X.509 Constraints

Other extensions also include the word "constraint" or limit scope, yet solve different problems:

| Mechanism | Scope Controlled | Does Not Replace |
|---|---|---|
| Name Constraints | Namespace of names in certificates below the CA | Identity vetting, enrollment authority, and authorization |
| Basic Constraints / `pathLenConstraint` | Whether certificate is a CA and number of intermediate CA tiers allowed below | DNS, DN, email, or IP limits |
| Key Usage | Cryptographic operations permitted with the key | Identity or name scope |
| Extended Key Usage | Certificate purpose such as server authentication or client authentication | Checking which namespace a name belongs to |
| Certificate Policies | Certificate policies applied and processed along the path | Name subtree constraints |
| Policy Constraints / `inhibitAnyPolicy` | How policy OIDs are processed along the path | SAN or Subject DN checks |
| Application authorization | Actions and resources a principal is allowed to use | Certificate path validation |

A certificate may satisfy Name Constraints yet have the wrong EKU. A certificate may have a matching policy OID yet carry a SAN name outside the permitted namespace. A DN inside an organizational branch does not mean the subject holds administrative rights over all organizational resources. Checks must be performed independently and combined per policy.

## Edge Cases and Implementation Mistakes

| Case | Risk or Wrong Outcome | Correct Handling |
|---|---|---|
| Checking only CA signature, ignoring Name Constraints | Out-of-namespace certificates still accepted | Use a path validator fully enforcing critical extensions |
| Comparing DNS by substring | Names sharing suffix but differing at label boundaries may be falsely accepted | Match by labels and DNS subtree rules |
| Comparing DN by display string | Confuses RDN order, normalization, or character prefixes | Use DN matching rules, never string prefix |
| Checking only Subject CN | Misses SAN or other identifiers needing checks | Identify and check exact name forms in Subject/SAN per standard and profile |
| Assuming DNS constraint also restricts URI, email, or IP | Another name type can escape intended namespace | Declare and verify each GeneralName type needing control |
| Intermediate CA missing needed constraints | CA can issue names broader than organization intends | Design hierarchy and issuance profiles with explicit limits |
| Skipping unsupported critical extensions | Validator accepts path without understanding the restriction | Reject path if critical extension cannot be processed |
| Checking only end-entity certificate individually | Fails to evaluate cumulative limits from intermediate CAs | Validate the entire path to trust anchor |
| Trusting `O` or `OU` in Subject as legal proof | Subject may self-assert unverified organization values | Vet identity and enrollment authority at RA/CA |
| Treating a valid certificate as granting access | Confuses authentication with authorization | Map principal and check application permissions separately |

## Testing Name Constraints

Testing must cover every name form used by the organization, CAs on the path, and boundary cases. Do not test merely one valid DNS name and conclude the extension works properly.

Important test groups include:

1. **DNS inside permitted subtree:** apex and permitted subdomains must pass Name Constraints per dot and label rules.
2. **DNS outside permitted subtree:** names in another domain or sharing trailing character substrings across different label boundaries must be rejected.
3. **Excluded subtree:** names in an excluded region must be rejected even when also within a broader permitted region.
4. **Multiple intermediate CAs:** test intersection of permitted subtrees and union of excluded subtrees across the entire path.
5. **Email:** test specific mailboxes, email domains, and subdomains per `rfc822Name` rules.
6. **URI:** test hosts inside and outside namespace; confirm path or scheme are not confused with host constraints.
7. **IP:** test addresses inside and outside networks, IPv4 and IPv6 per mask.
8. **directoryName:** test DNs within organizational branch, DNs in another branch, RDNs with similar values, and reversed display orderings.
9. **Critical extension:** confirm the validator enforces Name Constraints and rejects unprocessable critical extensions.
10. **Path variants:** when multiple valid certification paths exist, confirm each built path is evaluated against its own constraints.
11. **Self-issued CA certificate:** test proper path-processing exception rules without bypassing limits on the end-entity certificate.
12. **Independent checks:** confirm certificates are still rejected when validity period, EKU, signature, or revocation status fails even if the name lies in a valid subtree.

A test suite should document the certification path used, trust anchor, intermediate CAs, relevant extensions, and the specific name causing the decision. This helps distinguish Name Constraints bugs from path building bugs, trust store errors, or application policy errors.

## Design and Operational Review Criteria

When reviewing a PKI with organizational identity constraints, confirm:

- Each intermediate CA has a clearly defined namespace scope and issuance purpose.
- Name Constraints is placed on appropriate CA certificates, marked critical, and issued under controlled profiles.
- Actual name types appearing in Subject/SAN have been identified; do not assume one DNS constraint covers every name type.
- The validator builds and validates the entire path, accumulating limits from all relevant CAs.
- DNS, email, URI, IP, and directoryName matching follows rules specific to each GeneralName type.
- Organizational DNs are matched structurally per X.500 rules; legal standing and authority to represent are still vetted separately.
- All changes to CAs, trust anchors, namespaces, or organizational identifiers undergo approval and testing processes.
- Certificate Policies, EKU, Key Usage, revocation status, and authorization are checked separately from Name Constraints.
- Errors or unsupported critical extensions result in fail-secure rejection, never silent bypass.
- Verification logs allow investigating the path and why a name was accepted or rejected without exposing secrets.

## Conclusion

Name Constraints restricts the namespaces a CA can attest to in certificates below it along a trust path. `permittedSubtrees` defines allowed regions and `excludedSubtrees` eliminates forbidden regions; limits accumulate across multiple intermediate CAs. Verification must properly understand each name form such as DNS, email, URI, IP, and directoryName. DN constraints help bound organizational identity branches, yet do not replace legal standing vetting or authority to represent. Name Constraints also does not replace EKU, certificate policies, revocation status, or authorization. Only when the entire path and every relevant policy are verified does a relying party have a basis to decide whether to accept a certificate.

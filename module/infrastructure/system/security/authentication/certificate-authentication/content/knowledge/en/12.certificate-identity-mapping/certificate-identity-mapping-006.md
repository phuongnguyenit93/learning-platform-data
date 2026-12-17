# Normalizing, Comparing, and Avoiding Collisions in Identifier Mapping

Digital certificates can carry many types of identifiers: DNS names, IP addresses, email addresses, URIs, X.500 Distinguished Names, or custom profile-defined identifiers. An authentication system usually must translate one of these values into an internal principal to enforce access rights. If two components interpret the same identifier differently, or if distinct identifiers normalize to the same value, the system can assign the wrong identity.

**Identifier normalization** converts a value into a uniform representation according to defined rules. **Identifier comparison** decides whether two values represent the same identity in a specific context. **Identifier collision** occurs when two distinct subjects are treated as one, or when a normalized value collides with another subject's value.

In certificate-based authentication, no single string normalization rule applies safely to all name types. DNS comparison rules differ from email; IP addresses differ from URIs; Distinguished Names require X.500 attribute-specific rules. Therefore, the system must recognize the exact SAN type or name field, apply a type-specific normalization profile, retain data provenance, and detect collisions prior to mapping to an account or workload.

This lesson focuses on how to normalize, compare, and prevent collisions when mapping identities from X.509 certificates to internal principals. The content falls within general security, independent of programming language and platform.

## 1. Why Is Identifier Normalization Important?

A certificate can pass cryptographic verification yet still fail to represent the principal the application expects. After verifying the path and signature, the application must interpret identifiers in the certificate and match them against a managed identity directory.

For example, a service might receive the following values:

- `API.Example.COM`
- `api.example.com`
- `api.example.com.`

For DNS names, domain comparisons are case-insensitive; a trailing dot can represent an absolute DNS name. If one system treats the three strings above as three different accounts while another treats them as one, mapping outcomes become inconsistent.

Conversely, if the system lowercases every string and strips all punctuation, it can collapse identifiers that were originally distinct. For example, lowercasing an entire email address can alter the semantics of the local-part in systems where the local-part is case-sensitive.

Proper normalization helps:

- Compare consistently across certificates, identity directories, and access policies.
- Avoid creating duplicate accounts for the same identifier due to formatting differences.
- Prevent two distinct subjects from collapsing into the same principal.
- Reduce errors during certificate replacement, renaming, or CA migration.
- Provide clear audit trails explaining why a certificate mapped to a given identity.

## 2. Separate Certificate Verification from Identity Mapping

Identifier mapping should occur only after the certificate has passed mandatory checks. A syntactically valid SAN string does not by itself prove the person or service owns that identifier.

High-level workflow:

~~~text
Receive certificate
      |
      v
Parse X.509
      |
      v
Verify signature, path,
validity, status, and purpose
      |
      v
Select identifier type per profile
      |
      v
Normalize per name-type rules
      |
      v
Check scope and collisions
      |
      v
Map to internal principal
      |
      v
Apply access permissions
~~~

The stages must remain distinct:

| Stage | What Is Confirmed |
|---|---|
| Certificate verification | Certificate has a path and signature meeting trust policy |
| Purpose verification | Certificate is permitted for the authentication role in question |
| Identifier normalization | Value is converted to canonical form per name type |
| Principal mapping | Canonical value belongs to a specific internal identity in a governed namespace |
| Authorization | Principal is permitted to perform specific actions |

Never use normalization to compensate for an unverified certificate. Nor treat a SAN matching an expected name as sole proof that the CA issued the certificate properly.

## 3. Identify the Exact Identifier Type Before Normalizing

Subject Alternative Name (SAN) can carry multiple name types. Each type has its own syntax and comparison rules.

| Identifier Type | Typical Data Format | Comparison Principle |
|---|---|---|
| `dNSName` | DNS name | Compare per DNS name rules and applicable IDNA profile |
| `iPAddress` | IP address in octets | Compare binary address values, not just strings |
| `rfc822Name` | Email address | Handle domain and local-part per corresponding rules |
| `uniformResourceIdentifier` | URI | Parse components and apply scheme-specific rules, without arbitrary whole-string normalization |
| `directoryName` | Distinguished Name | Compare per X.500 rules and per-attribute matching rules |
| `otherName` | Custom typed identifier | Interpret per OID and supported profile |

Never extract all SAN values and lowercase them as plain strings for comparison. The same character string can carry different meanings depending on SAN type; conversely, two different strings can represent the same value within one identifier type.

The verification profile must define:

- Which SAN types are accepted.
- Which type is the primary identifier source.
- Whether multiple values of the same type are allowed.
- How to select or reject when multiple matching values exist.
- Normalization and comparison rules in use.
- Which namespace is used to look up principals.

## 4. Normalizing DNS Names

DNS names are case-insensitive. Thus, when comparing DNS, `API.Example.COM` and `api.example.com` can be treated as the same name. Names with trailing dots like `api.example.com.` must also be handled under a uniform rule for absolute names.

Points to control:

- Convert DNS names to ASCII lowercase after appropriate IDNA processing.
- Explicitly define trailing-dot handling; never strip dots arbitrarily from other identifier types.
- Distinguish DNS labels from the full name; never match using substring search.
- Check label length and syntax per DNS rules.
- Process internationalized names using a consistent IDNA profile.
- Never use Unicode display form as the sole unique key if the system compares on A-label form.

### Internationalized Names and IDNA

DNS names can contain non-ASCII characters. IDNA defines how internationalized labels are represented and processed. A name displayed in Unicode may have a corresponding A-label beginning with `xn--`.

Both components must agree on the IDNA version and profile applied. Do not let one system normalize under one version while another normalizes under another without checking compatibility.

Unicode also contains visually similar characters. For example, Latin characters and characters from another script can look alike yet have different code points. DNS normalization does not by itself eliminate homograph spoofing risks. Name registration policies, suspicious label checks, and clear display of canonical forms are needed.

### Wildcards in DNS Names

Wildcards in server certificates must be handled per name-verification rules of the applicable protocol and profile. Never use broad string matching like `*.example.com` matching every string ending in `example.com`.

If the profile permits wildcards, restrict label position and scope. For instance, a wildcard in the leftmost label typically represents only a single sub-label under hostname verification rules; never expand across multiple name levels by default.

Wildcards are a hostname-matching rule, not a way to create a shared principal for all workloads in a domain. Principal mapping needs its own policy to avoid collapsing multiple services into one account.

## 5. Normalizing IP Addresses

SAN `iPAddress` holds an IP address in bytes, not an arbitrary string. When comparing, parse into IPv4 or IPv6 address values and compare the bytes within the exact address family.

For example, an IPv6 address can be written with uppercase or lowercase hex digits and use zero compression. Different textual representations can stand for the same address.

Principles:

- Parse exact byte counts and address families.
- Compare binary values after parsing.
- Never use raw text string comparison.
- Never automatically convert IPv4-mapped IPv6 addresses to IPv4 unless explicitly specified by profile.
- Never treat a hostname resolving to an IP address as equivalent to an IP SAN.

DNS names and IP addresses are two distinct identifier types. If an application connects by IP, proper IP SAN verification rules are required; never infer identity merely because a DNS name resolves to the same address.

## 6. Normalizing Email Addresses

SAN `rfc822Name` represents an email address. An email address consists of a local-part before the `@` character and a domain after it.

These two parts do not share the same rules:

- The domain is case-insensitive per domain name rules.
- The local-part may be case-sensitive depending on the receiving mail system.

Therefore, lowercasing the entire email address can merge two mailboxes that a system considers distinct. If an organization specifies case-insensitive local-parts, that rule must be enforced uniformly and documented in the identity profile.

When normalizing emails:

1. Parse the address per accepted syntax.
2. Split local-part and domain using syntactic rules, not simply at the first `@` if complex address forms are allowed.
3. Normalize the domain per DNS/IDNA rules.
4. Preserve the local-part or apply organization-approved rules.
5. Check for collisions before mapping to an account.

Do not automatically strip dots, plus signs, or subaddress extensions in the local-part merely because a particular email provider follows that convention. Such rules do not apply universally.

## 7. Normalizing URIs

URIs have multiple components: scheme, authority, host, port, path, query, and fragment. Some components can be normalized under general rules; others depend on the scheme or application.

Examples:

~~~text
spiffe://trust.example/ns/payments/sa/processor
https://api.example.com/v1/clients/42
~~~

Do not lowercase the entire URI. Scheme and hostname are case-insensitive per URI/DNS rules, while path and query may be case-sensitive depending on the application. Altering path casing can point the URI to a different resource.

When comparing URIs:

- Parse the URI into components per standard.
- Normalize scheme and hostname per respective rules.
- Normalize default ports only when scheme rules explicitly define them.
- Never arbitrarily decode or encode percent-encoding if doing so changes reserved character meaning.
- Preserve case sensitivity in path/query unless application profile specifies otherwise.
- Explicitly specify whether fragments are considered; many identity contexts do not use fragments.
- Verify allowed schemes and URI namespaces.

For URIs serving as workload identities, a profile must define authority, path, and meaningful components. Never treat two URIs as equivalent merely because they share a hostname.

## 8. Comparing Distinguished Names (DN)

Subject and Issuer in X.509 are typically represented by Distinguished Names (DNs), composed of Relative Distinguished Names (RDNs). Each RDN may hold one or more attributes, such as commonName, organizationName, organizationalUnitName, or countryName.

Never compare DNs using raw display strings. The same DN can be rendered with different attribute formatting or escaping; attributes also have specific matching rules.

Principles:

- Parse DNs into Name/RDN/AttributeTypeAndValue structures.
- Preserve RDN ordering per DN structure.
- For multi-valued RDNs, apply per-attribute and attribute-set comparison rules per standard.
- Normalize whitespace, case, and Unicode according to each attribute's matching rule, rather than applying a single rule across all attributes.
- Never discard attributes as unimportant if identification policy relies on them.
- Never use DN alone as a principal if multiple CAs or multiple tenants can issue the same name.

DNs primarily describe names in X.500 space. They are not necessarily globally unique identifiers. Two different CAs can issue certificates for the same DN; an organization can also reuse names after a subject ceases operations.

## 9. Handling otherName and Custom Identifiers

SAN `otherName` carries custom typed identifiers identified by OID. Some profiles use `otherName` to represent UPNs, workload identifiers, or specialized namespaces.

For each supported OID, the system must know:

- The ASN.1 type of the value.
- Decoding and syntax validation rules.
- Normalization and comparison rules.
- Namespace and authorized issuers of the value.
- Handling of unsupported or malformed values.

Never interpret an `otherName` with an unknown OID as an arbitrary string and use it as a principal. If an identifier type is unsupported, reject mapping under that profile or ignore it strictly per defined policy; never guess its meaning.

## 10. Unicode, Normalization, and Homoglyphs

Unicode allows different byte sequences to render identically while having different code representations. A character may be represented as a precomposed code point or as a base character plus combining mark. Normalization forms like NFC/NFD handle some of these representational differences.

NFKC/NFKD additionally perform compatibility normalization, which can merge characters that share compatible appearance or meaning. While useful in some search contexts, it can erase distinctions an identity system needs to preserve.

Therefore:

- Choose a Unicode normalization form appropriate to the identifier type and profile.
- Never apply NFKC to all name fields merely because it produces fewer string variants.
- Never assume case folding is safe for every language or attribute.
- Retain the raw value for auditing and display support.
- Detect risky control characters, invisible characters, and homoglyphs.
- Never confuse homoglyph checking with normalization; these are two distinct controls.

### Normalization Does Not Eliminate All Spoofing Risks

Two names can differ in code points yet look nearly identical. Conversely, two Unicode representations can normalize to the same string. A system needs both normalization rules and name registration controls plus warnings for confusable names.

When displaying sensitive identities, provide the readable Unicode form alongside the ASCII/A-label form or internal identifier so operators can cross-check. Never rely solely on visual appearance to decide access rights.

## 11. Defining Namespaces to Prevent Subject Merging

An identifier value only carries meaning within a scope. For example, `worker-17` could be a valid identifier in two different tenants. If the system uses that bare string as the principal key, two workloads could merge erroneously.

A namespace may include:

- Organization or tenant.
- Environment, such as production or test.
- Identity type, such as workload, device, or user.
- Trust domain or verified CA identifier.
- Issuance profile and certificate purpose.

A conceptual mapping key may comprise:

~~~text
Identity Mapping Key
  = Trust Domain
  + Identity Type
  + Canonical Identifier
~~~

`Trust Domain` must be a stable system-managed identifier bound to a verified CA or trust domain. Never rely solely on the Issuer DN string because different CAs can share identical names. Nor rely solely on the leaf certificate fingerprint as a long-term principal, since fingerprints change when certificates are reissued.

Serial numbers and fingerprints are useful for identifying a specific certificate instance in auditing or revocation. They are not necessarily stable identifiers for users or workloads across multiple certificate issuances.

## 12. Detecting and Preventing Identifier Collisions

Collisions can occur across multiple layers:

1. Two distinct raw strings normalize to the same value.
2. Two different identifier types are placed into the same comparison field.
3. Two different CAs issue the same name.
4. Two tenants use the same workload name.
5. An old name is reused for a new subject.
6. Multiple SANs in the same certificate match one rule yet point to different principals.

Preventive measures:

- Use explicit namespaces; never compare bare names system-wide.
- Enforce uniqueness constraints on normalized mapping keys within each namespace.
- Check for collisions during registration or new identifier issuance, rather than waiting until authentication.
- Never silently pick the first SAN value when multiple candidates exist.
- Reject cases where one certificate maps ambiguously to multiple principals.
- Store raw value, normalized value, name type, and rule version.
- Establish procedures for handling legacy names, aliases, renames, and identifier reuse.
- Periodically audit duplicate principals or incompatible issuance sources.

### Checking Collisions Before Certificate Issuance

A CA or registration system should check whether the requested identifier already belongs to another principal in the same namespace. If it already exists, verify whether this is a reissuance for the same subject, a valid alias, or a name takeover attempt.

Never automatically transfer ownership merely because a new party proves control over a similarly named resource. Ownership changes require verification, approval, and audit logging.

## 13. Multiple SANs and Identifier Selection Rules

A certificate may carry multiple SANs of the same or different types. This is useful when a service has multiple valid names, but complicates principal mapping.

For example, a server certificate may contain:

- `api.example.com`
- `api.internal.example`
- `service.example.net`

These names may all be valid for connection verification, yet do not necessarily represent three separate principals. Depending on profile, they may be aliases of one workload. The system must define rules specifying:

- Which SAN is the primary identifier for principal mapping.
- Which SANs are solely connection aliases.
- Whether aliases are pre-registered and bound to the same owner.
- Whether multiple namespaces are permitted in one certificate.
- What happens if a SAN points to another principal or is unregistered.

Never automatically create a new account per SAN. Nor pick a random SAN or depend on appearance order inside the certificate.

If the profile requires a single unique identifier, certificates with multiple matching values must be rejected or routed to an explicit handling workflow. If the profile permits aliases, all aliases must be verified and pre-registered.

## 14. Stable Principal Mapping Across Reissuance and Renaming

Certificates are frequently reissued due to expiration, key rotation, CA changes, or attribute updates. If internal principals are derived from certificate fingerprints, every reissuance creates a new identity even though the workload has not changed.

A sound model separates:

- **Principal ID:** stable internal identifier of the user, device, or workload.
- **Canonical identifier:** normalized identifier value per profile.
- **Certificate instance:** specific certificate artifact, identified by fingerprint/serial and issuer.
- **Alias:** additional names linked under control to the principal.

Upon reissuance:

1. Verify the new certificate and path.
2. Normalize the identifier using the same profile and rule version.
3. Check namespace and collisions.
4. Locate the existing principal through the managed registry.
5. Bind the new certificate to that principal once conditions are satisfied.
6. Unbind or revoke the old certificate per policy.

During renames or ownership transfers, an explicit change process is required. Never infer that a new name and old name share the same principal merely because they appear in the same request or certificate.

## 15. Versioning Normalization Rules

Normalization rules can change alongside standards, IDNA profiles, Unicode policies, or business requirements. If a system changes rules without versioning, the same certificate may map differently across components or over time.

Record:

- Identifier type and OID/SAN type.
- Normalization profile version.
- Unicode/IDNA rules or matching rules applied.
- Namespace and trust domain.
- Raw value and normalized value.
- Timestamp and component performing mapping.
- Collision check outcome and selected principal.

When upgrading rules:

1. Create a new rule set with an explicit version.
2. Dry-run against existing data to find cases where normalized values change.
3. Detect new collisions before rollout.
4. Plan migration for aliases and principals.
5. Deploy consistently across authentication components.
6. Monitor mapping errors and retain rollback capability if policy allows.

Never silently change identifier keys already used for authorization. Any change affecting principals must be approved and audited.

## 16. Logging and Protecting Identity Data

Mapping logs need sufficient information to explain decisions without storing more personal data or raw certificates than necessary.

Useful information:

| Log Field | Purpose |
|---|---|
| Certificate fingerprint or serial + issuer reference | Identify the inspected certificate artifact |
| SAN/identifier type | Know which rules were applied |
| Normalized value or reference ID | Reconstruct mapping within permitted scope |
| Rule version | Explain outcome at that point in time |
| Trust domain/namespace | Identify comparison scope |
| Principal ID | Know which internal identity was selected |
| Collision result | Record rejected or attention-required cases |
| Decision and reason | Support auditing and investigation |

If identifiers contain emails, personal names, or sensitive device details, restrict viewing permissions and retention windows. Controlled reference IDs or hashes can be used in operational logs, but never use bare hashes in place of namespaced identifiers if that introduces collisions or allows guessing.

Never write private keys or authentication secrets to logs. Certificate data is cryptographically public, yet identifying metadata still requires protection under privacy policies.

## 17. Common Pitfalls in Normalization and Mapping

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Lowercasing all SANs | Collapses identifier types with different rules | Classify SANs first, apply type-specific rules |
| Comparing DNs by display strings | Representation differences cause mismatches | Compare structures per X.500 matching rules |
| Using only Subject CN as principal | Names can collide or lack suitable identifier authority | Prefer profile-defined SAN with explicit namespace |
| Using certificate fingerprint as long-term principal | Certificate reissuance creates new principals | Separate stable principal from certificate instance |
| Ignoring namespace/tenant | Two subjects with identical names merge | Include trust domain and scope in mapping key |
| Stripping all dots or special characters | Alters identifier meaning | Normalize strictly per name-type rules |
| Lowercasing entire email | Can merge case-sensitive local-parts | Handle local-part and domain separately |
| Lowercasing entire URI | Alters case-sensitive path or query | Parse URI into components and normalize selectively |
| Applying NFKC Unicode normalization to all fields | Collapses values that must remain distinct | Choose normalization form per profile |
| Ignoring homoglyphs | Look-alike names may belong to other subjects | Combine homoglyph detection with registration controls |
| Picking the first SAN | Outcome depends on order, risking mis-mapping | Define primary identifier and multi-value handling |
| Automatically merging aliases | Can grant cross-workload privileges | Register aliases with approval and collision checks |
| Changing normalization rules unversioned | Components map inconsistently | Version and deploy synchronously |

## 18. Illustrative Scenario: Two Workloads with Identical Post-Normalization Names

A platform has two tenants, `team-a` and `team-b`. Both run a workload named `processor`. Each workload's certificate contains a structured SAN URI:

~~~text
spiffe://trust.example/tenant/team-a/processor
spiffe://trust.example/tenant/team-b/processor
~~~

If the system extracts only the trailing `processor` segment as the principal, both workloads collapse into one. If the system takes the full URI yet lowercases and strips namespace segments, it still creates a collision.

Correct workflow:

1. Verify the certificate path and trust domain issuance authority.
2. Parse the SAN URI per supported URI profile.
3. Normalize scheme, authority, and components per defined rules.
4. Preserve the tenant segment within the namespace.
5. Build a mapping key comprising trust domain, identifier type, and normalized URI.
6. Check which registered principal owns that key.
7. Reject if the same mapping key is assigned to two different principals.

As a result, both workloads with identical short names remain independently recognized because they belong to two distinct namespaces.

## 19. Normalization and Identifier Comparison Checklist

- [ ] Certificate has passed path, signature, validity, status, and purpose verification.
- [ ] Identifier type used from SAN or profile-permitted field is clearly specified.
- [ ] Separate normalization rules exist for DNS, IP, email, URI, DN, and otherName.
- [ ] IDNA and Unicode rules are defined, versioned, and applied consistently.
- [ ] Raw string comparisons are not used for DNs or IP addresses.
- [ ] Entire emails or URIs are not lowercased wholesale.
- [ ] Wildcards are handled strictly per name-verification profile without broad string matching.
- [ ] Namespace includes trust domain, identifier type, and tenant/environment scope as needed.
- [ ] Stable Principal ID is separated from per-certificate fingerprints or serials.
- [ ] Multiple SANs are handled by explicit rules rather than arbitrary selection.
- [ ] Collisions are checked before registration, certificate issuance, and mapping.
- [ ] Aliases, renames, and identifier reuse follow approval workflows.
- [ ] Logs record rule version, source, namespace, and decision reason.
- [ ] Identity data is protected per privacy requirements and retention periods.

## 20. Key Principles to Remember

Identifier normalization must depend on name type and verification profile. DNS, IP, email, URI, DN, and otherName each have distinct representation and comparison rules. A generic transformation such as lowercasing, stripping punctuation, or removing whitespace can cause collisions and alter identifier semantics.

For safe mapping, verify the certificate first, choose the right identifier type, normalize using versioned rules, compare within a governed namespace, and reject ambiguous or colliding cases. Keep principals stable across reissuances while managing aliases and name changes under control. As a result, certificates bind to the right user, device, or workload without inadvertently merging distinct subjects.

# CA Hierarchy, Cross-Signing, and Multiple Certification Paths

PKI (Public Key Infrastructure) uses Certificate Authorities (CAs) and trust rules to bind public keys to identities. In a hierarchical PKI, a root CA typically delegates to intermediate CAs; intermediate CAs may further delegate to the CA that issues final certificates. This model forms a governable structure, yet in environments spanning multiple organizations, device generations, or trust domains, a single certificate can yield multiple distinct validation paths.

Two common techniques are **CA hierarchy** and **cross-signing**. They help organizations manage issuance scope and support interoperability across trust domains. However, cross-signing does not automatically create trust for every party. A path is accepted only when it can be built to a trust anchor that the relying party already trusts and the entire path satisfies validation policy.

This lesson explains how to read CA structures, how multiple certification paths arise, the difference between path building and path validation, and the operational risks that must be controlled. The concepts apply independently of programming languages and deployment platforms.

## 1. Components in a CA Hierarchy

A PKI typically has the following components:

- **Root CA:** the root CA at the top of a trust domain. The root certificate is typically self-signed, but self-signing does not make it automatically trustworthy. The verifying party must have the trust anchor installed or configured via a trusted channel.
- **Intermediate CA:** an intermediate CA granted a CA certificate by a higher-level CA. An intermediate CA may issue certificates to subordinate CAs or to end entities, depending on delegated scope.
- **Issuing CA:** the CA that directly issues certificates to users, servers, devices, or services. In a small system, the issuing CA may be the intermediate CA itself.
- **End-entity certificate:** the leaf certificate, such as a server, user, device, or service certificate. This subject must not use the key in the certificate to sign other CA certificates, unless policy and certificate purpose permit a CA role.
- **Trust anchor:** the trust point previously accepted by the verifying party. A trust anchor is typically a root CA, though in the validation model it is a trusted input to verification rather than necessarily a certificate transmitted inside the wire chain.

Example of a simple structure:

```text
Trust Anchor: Root CA
       |
       +-- Intermediate CA
                 |
                 +-- Issuing CA
                           |
                           +-- Server certificates
                           +-- User certificates
                           +-- Device certificates
```

Hierarchy allows the root CA to be strictly protected, while day-to-day issuance takes place at intermediate or issuing CAs. If an issuing CA is compromised, the organization can revoke or replace that CA within its managed scope without necessarily replacing the entire root CA. Actual blast radius still depends on keys, certificates, delegation structure, and how parties rely on the CA.

## 2. CA Certificates Differ from End-Entity Certificates

A CA certificate must express the capabilities and limits of the CA role. During path validation, the verifier must inspect appropriate extensions and intended usages.

| Component | Meaning in Path Validation |
|---|---|
| Subject | Identity described by the certificate |
| Issuer | CA recorded as the issuer of the certificate |
| Subject Public Key Info | Public key and key algorithm of the subject |
| Basic Constraints | Indicates whether the certificate represents a CA; may contain a CA depth limit |
| Key Usage | Restricts key usage purposes, such as `keyCertSign` for CAs signing certificates |
| Extended Key Usage (EKU) | Restricts usage purposes by service type, when applied |
| Subject Key Identifier (SKI) | Identifier value for the subject's public key |
| Authority Key Identifier (AKI) | Helps identify the issuing CA's key or certificate |
| Name Constraints | Restricts the namespaces that subordinate CAs are permitted to certify |
| Certificate Policies | Expresses applicable certificate policies |

A certificate whose Subject carries the name "Example Issuing CA" is not sufficient to conclude it is authorized to issue certificates. The verifying party must inspect Basic Constraints, Key Usage, signatures, validity periods, constraints, and path policies.

An intermediate CA must also stay within the scope delegated by its parent CA. For example, a CA restricted to issuing within the `service.example` domain namespace should not be accepted to certify a name outside that namespace if Name Constraints are applied and properly validated.

## 3. What Is a Certification Path?

A certification path (or certificate chain) is an ordered sequence of certificates linking the certificate under verification to a trust anchor. Each CA certificate in the chain is issued by a higher-level CA until the path reaches the trust point.

A path is often depicted rising from the target certificate:

```text
Target certificate
      |
      v
Issuing CA
      |
      v
Intermediate CA
      |
      v
Trust Anchor
```

When describing in the direction of issuance, we usually read from root down to leaf. When a validation algorithm processes a path, checks may be described from the trust anchor toward the target certificate. Therefore, specify the direction being used when discussing certificate ordering.

**A trust anchor is a trusted input, not merely the last self-signed certificate in a file.** A verifying party trusts a CA key and associated attributes because they were previously distributed, installed, or approved. A self-signed certificate having a valid signature only proves consistency of the signature with the key in the certificate; it does not prove the verifying party must trust that key.

In many protocols, the sender supplies the end-entity certificate and some intermediate CA certificates. The root certificate usually does not need to be sent because the recipient already has the trust anchor in its trust store. The recipient is responsible for building and validating the path against its trust store and policy.

## 4. CA Hierarchy and Delegation Limits

CA hierarchy enables division of responsibilities:

- The Root CA serves as the root of trust and is typically operated under strict controls.
- Intermediate CAs separate business domains, regions, certificate types, or member organizations.
- Issuing CAs handle initial issuance, renewal, and revocation of leaf certificates under approved policies.

For example, an organization may use separate intermediate CAs for employee certificates, server certificates, and device certificates. This separation enables tailoring policies per subject type and reduces the likelihood that an operational mistake in one domain impacts every other domain.

### CA Depth Limits

The Basic Constraints extension can specify `pathLenConstraint`, limiting how many non-self-issued intermediate CAs may appear beneath that CA in a valid path. This limit prevents subordinate CAs from creating additional delegation tiers beyond the design.

One should not simply count the certificates in a displayed chain to decide path validity. The verifying party must apply standard counting rules, including handling self-issued CA certificates and special cases.

### Separation by Policy

A PKI can use Certificate Policies and Name Constraints to restrict permitted certificate types, purposes, or domain namespaces. These constraints can cause two paths that both have valid signatures to result in only one path being accepted in a specific context.

CA hierarchy is therefore not merely an organizational chart. It is a cryptographic delegation structure, with limits expressed inside certificates and validation policies.

## 5. What Is Cross-Signing?

Cross-signing is a technique where one CA issues a certificate for another CA, thereby creating a trust link between PKI domains. A cross-signed CA may be identified by the same Subject and the same public key across multiple certificates, while each certificate has a different Issuer, signature, serial number, validity period, and potentially different attributes.

A common scenario is an intermediate CA with the same key being certified by two different roots. This allows systems trusting Root A and systems that have migrated to trusting Root B to both verify certificates issued by that intermediate CA.

```text
                 Root A (trust anchor in legacy domain)
                    |
                    | signs certificate CA-X-A
                    v
                 CA X, key Kx
                    ^
                    | signs certificate CA-X-B
                    |
                 Root B (trust anchor in new domain)

                 CA X, key Kx
                    |
                    | signs
                    v
              End-entity certificate
```

The diagram shows two CA certificates for the same subject CA X and the same public key Kx, each signed by a different root. An end-entity certificate signed by the private key corresponding to Kx can link to whichever CA-X certificate is appropriate during path building.

Cross-signing is typically used in scenarios such as:

- Migrating from an old root to a new root while still supporting systems that have not updated their trust stores.
- Connecting two independent PKI domains under a trust agreement.
- Supporting devices or applications with differing trust stores during a transition period.
- Maintaining verification capability across a multi-organization, multi-CA ecosystem.

Cross-signing **does not mean two roots automatically trust each other in every system**. The verifying party still needs a path to a trust anchor it has accepted and must enforce appropriate constraints.

## 6. Why Can Multiple Paths Exist for the Same Certificate?

A target certificate may have multiple candidate CA certificates as issuers, or may connect through cross-signed CAs. Thus, starting from the same leaf certificate, a verifying party can build multiple different paths.

For example, CA X's certificate has two issuances:

- CA-X-A: Subject and public key of CA X, signed by Root A.
- CA-X-B: Subject and public key of CA X, signed by Root B.

A leaf certificate signed by CA X can be verified via either of two paths:

```text
Path 1:
Leaf
  -> CA-X-A
  -> Root A (trust anchor)

Path 2:
Leaf
  -> CA-X-B
  -> Root B (trust anchor)
```

If a device's trust store contains only Root A, Path 1 may be the suitable path. If the trust store contains only Root B, Path 2 may be built. If both roots are present, the path builder may find multiple candidates and must select a path compliant with policy.

Beyond cross-signing, multiple paths can also arise from:

- Multiple CAs authorized to issue certificates for a subject per policy.
- CAs certified by multiple parent CAs.
- A Bridge CA connecting multiple PKI domains.
- Replaced or renewed CA certificates where multiple versions remain distributed.
- Local certificate stores holding differing intermediate certificates or trust anchors.
- Alternative paths existing during a CA migration period.

One must not assume two paths are equivalent simply because they terminate at the same leaf identity. They may terminate at different trust anchors, be subject to different policies, have different validity periods, or traverse CAs with different delegation limits.

## 7. Path Building and Path Validation Are Two Separate Tasks

This is an important distinction.

**Path building** is the process of finding candidate certificate chains from the target certificate to a known trust anchor. The system may use certificates sent with the request, local certificate stores, trust anchor stores, or certificate distribution sources permitted by policy.

**Path validation** is the process of checking whether the selected path is valid according to standards and policies. A successfully built path can still be rejected when checking signatures, validity periods, intended usage, CA constraints, or revocation status.

| Task | Core Question | Example Failures |
|---|---|---|
| Path building | Can a chain linking the leaf to a trust anchor be found? | Missing intermediate certificate, no matching issuer found |
| Path validation | Does the found chain satisfy the rules and policies? | Invalid signature, CA not authorized to sign, expired certificate, wrong purpose |

Finding candidate certificates typically relies on Subject/Issuer names and key identifiers such as SKI/AKI. These fields assist discovery, but do not replace signature verification and validation rules. One must not trust a certificate merely because its Subject name matches the Issuer of a lower certificate.

A system may try multiple candidate paths. When one path is invalid, it can proceed to search for another path if policy and implementation permit. However, there is no universal rule that systems always pick the shortest, newest, or fewest-certificate path. Path building behavior depends on implementation, configuration, and policy.

## 8. Key Checks When Validating a Path

Standards such as RFC 5280 describe X.509 certificate path validation rules. Depending on protocol and policy, checks may include:

1. **Trust anchor:** the path must terminate at a trust anchor accepted by the verifying party.
2. **Signatures:** the signature on each certificate must be valid under the issuing CA's public key and an accepted algorithm.
3. **Issuer and subject:** issuance relationships must align; key identifiers can help locate candidate issuers.
4. **Validity period:** certificates must be valid at the verification time, per system time and clock skew rules.
5. **Basic Constraints:** CA certificates must be permitted to act as a CA.
6. **Key Usage:** signing CAs must carry the `keyCertSign` permission when required.
7. **Path length:** CA depth limits must not be exceeded.
8. **Name Constraints:** names in downstream certificates must fall within namespaces the CA is permitted to certify.
9. **Certificate Policies:** policies must align with application or trust domain requirements.
10. **Extended Key Usage and intended usage:** the target certificate must fit the authentication purpose being executed.
11. **Critical extensions:** critical extensions must be processed properly; a verifier that does not understand a critical extension must not ignore it.
12. **Algorithms and parameters:** signature algorithms, keys, and parameters must be accepted by current policy.

A certificate can have a valid signature yet still be disallowed in a given context. For example, a CA may be restricted to one domain namespace; a leaf certificate naming a domain outside that namespace fails path validation even though the CA's signature is valid.

### Certificate Revocation

Revocation checking is an important part of the trust decision. Depending on policy, the verifying party may use Certificate Revocation Lists (CRLs), Online Certificate Status Protocol (OCSP), or another status mechanism. It must be clearly defined:

- Which certificates require revocation status checks.
- Which status sources are trusted.
- How to handle unreachable revocation sources.
- How long cached status data remains acceptable.
- Behavior when status is revoked, unknown, or undetermined.

One should not assume every system must enforce the exact same policy when CRL/OCSP is unreachable. Some systems may fail closed; others may apply risk-bounded fallback rules. The decision must be explicitly documented and tested.

## 9. Example of Migrating a Root CA via Cross-Signing

Suppose an organization is using Root A. Many legacy devices have Root A installed as a trust anchor. The organization wants to migrate to Root B with a new key and new policy.

If the root is swapped abruptly, devices that have not updated their trust stores may reject new certificates. A transition plan might include:

1. Generate Root B and establish root key protection procedures.
2. Approve Root B and distribute the new trust anchor to updatable systems.
3. Establish an appropriate cross-signing link between the old and new trust domains, if risk assessment and policy allow.
4. Issue or transition intermediate CA certificates according to plan.
5. Test paths to Root A and Root B across device cohorts with differing trust stores.
6. Monitor authentication success rates, path building errors, policy errors, and revocation errors.
7. Retire issuance or phase out the old path according to an approved timeline.
8. Revoke or let transition certificates expire when no longer needed.

Cross-signing can allow legacy systems to verify a CA belonging to the new domain through Root A, while modern systems verify via Root B. However, the plan must account for differences in algorithms, validity lifetimes, CA limits, policies, and path building capabilities across device groups.

Cross-signing should not be kept indefinitely merely because some legacy clients have not upgraded. Each additional trust link expands the set of CAs capable of influencing trust decisions. Organizations must assign an owner, purpose, expiration, and termination criteria for each link.

## 10. Why Can Devices Produce Different Results?

The same leaf certificate may be accepted by one device and rejected by another. The cause is not necessarily a different leaf certificate.

| Difference Across Verifying Parties | Potential Impact |
|---|---|
| Different trust stores | One side has Root A, the other has only Root B |
| Different available intermediate certificates | One side builds a path, the other lacks an issuer |
| Different permitted algorithms | One side rejects legacy algorithms or key sizes |
| Different certificate policies | Path fails a policy OID or Name Constraints check |
| Different clocks or verification times | A certificate is expired or not yet valid on one side |
| Different revocation mechanisms | One side retrieves fresh status, the other cannot reach the source |
| Different path building capabilities | One side discovers an alternative path, the other stops at the first candidate |
| Different intended usage configs | Certificate is valid for one purpose but invalid for another |

Therefore, investigating certificate failures requires collecting trust anchors, the actual selected path, intermediate certificates, verification time, policies, and revocation status. Inspecting only the leaf certificate is rarely enough to explain discrepancies.

## 11. Risks When Multiple Certification Paths Exist

Multiple paths offer interoperability but also increase complexity.

### 11.1. Unintended Trust

A cross-signed CA may create a path to a trust anchor that operators did not intend for that application. If an application accepts every trust anchor in the system store, its trust scope may exceed business requirements.

Trust stores and trust anchors must be scoped by purpose. An internal application may require a narrower trust domain than the device's general trust store.

### 11.2. Legacy Paths and Weak Algorithms

A CA may have multiple certificates: one path uses an older algorithm, while another uses a newer algorithm. If a system selects the older path, authentication may fail current policy or weaken assurance.

Alternative paths must be tested, and deprecated certificates or trust anchors must be phased out.

### 11.3. Confusing Certificates with Trust Anchors

A CA certificate signed by another CA does not become a trust anchor on its own. Placing a certificate into a certificate store to assist path building should also not automatically elevate it to a trust point. Trust anchor configuration must be managed separately and explicitly approved.

### 11.4. Inconsistent Revocation and Status

One path may contain a revoked intermediate CA or cross-signed certificate, while another path remains valid. If a system does not accurately check each path and its corresponding status, results can become inconsistent.

### 11.5. Dependence on External Certificate Sources

Some systems use AIA information to locate missing issuer certificates. Fetching issuers over the network can fail due to DNS, proxies, connectivity, or network policy. One should not assume every relying party can automatically download intermediate certificates. Required certificates should be distributed in a manner suited to the protocol and environment.

## 12. Operational Rules and PKI Change Management

To keep multiple paths under control, organizations must govern both the CA structure and how relying parties consume it.

**CA and Trust Anchor Governance**

- Maintain an approved inventory of root CAs, intermediate CAs, and issuing CAs.
- Document the owner, scope, purpose, and domain namespaces of each CA.
- Manage distribution, replacement, and removal of trust anchors through controlled channels.
- Protect root keys and strictly control CA signing operations.
- Periodically review cross-signed certificates and alternative paths.

**Issuance Management**

- Use appropriate Basic Constraints, Key Usage, Name Constraints, and Certificate Policies structures.
- Segregate CAs by purpose or risk domain when needed.
- Track lifetimes and renewal plans for CA certificates.
- Avoid issuing multiple equivalent certificates without a clear purpose and transition plan.

**Migration Management**

- Inventory systems dependent on each trust anchor.
- Test across diverse device cohorts, software versions, and trust domains.
- Distribute intermediate certificates or trust anchors before altering issuance paths.
- Monitor validation errors after every change wave.
- Define cross-signing end dates and how remaining circulating certificates are handled.

**Incident Response**

If a CA key is suspected of compromise, assess every path that could traverse that CA. Revoking a single leaf certificate may not suffice. It may be necessary to halt issuance, revoke the CA certificate, replace trust anchors, reissue end-entity certificates, and coordinate trust store updates. The scope of action depends on the CA's role and how systems trust it.

## 13. Testing CA Hierarchies and Multiple Paths

Testing should cover both path building and path validation. A useful matrix:

| Case | Setup | Expected Outcome |
|---|---|---|
| Valid hierarchical chain | Correct leaf, intermediate, and trust anchor | Builds and validates successfully |
| Missing intermediate | Required CA certificate not provided and no alternative source | Unable to build path |
| Non-CA intermediate | Basic Constraints does not permit CA role | Path rejected |
| Wrong Key Usage | CA lacks permission to sign certificates | Path rejected |
| Exceeds pathLenConstraint | More intermediate CAs than allowed by limit | Path rejected |
| Violates Name Constraints | Leaf name outside permitted scope | Path rejected |
| Wrong intended usage | EKU or policy unsuitable for application | Certificate not accepted for that purpose |
| Expired certificate | One certificate in the path is expired at check time | Path rejected |
| Invalid signature | Certificate altered or mismatched with issuer key | Path rejected |
| Two cross-signed paths | Paths exist via Root A and Root B | Accepts path complying with trust anchor and policy |
| Only one trust anchor | Client trusts only Root A or only Root B | Result aligns with path to that anchor |
| Revoked intermediate | CA certificate status is revoked | Handled per revocation policy; path not treated as valid |
| Unavailable AIA source | Missing local issuer and unable to fetch issuer | Handled per policy; do not assume path builds automatically |
| Deprecated algorithm | Only candidate path uses disallowed algorithm | Rejected or seeks an allowed alternative path |

### Testing Alternative Paths

One scenario warrants dedicated testing:

1. Prepare a leaf signed by CA X.
2. Provide two CA-X certificates differing in Issuer but sharing Subject and public key.
3. Configure one client trusting Root A and another trusting Root B.
4. Confirm each client builds its respective path.
5. Configure a client holding both trust anchors and observe which path is selected.
6. Invalidate one path, such as by expiration or policy mismatch, and check whether the system finds the compliant alternative path.
7. Confirm that when no valid path exists, the system rejects rather than bypassing errors to accept the leaf.

Record the actual selected path, trust anchor, validation errors, and applied policy. An output stating only "certificate valid" is insufficient to analyze multi-path behavior.

## 14. Decision Framework When Designing a Trust Model

Before deploying a CA hierarchy or cross-signing, answer:

1. Which organizations or systems must trust one another?
2. Which trust anchors are permitted for each application and purpose?
3. Which CAs have authority to issue certificates for each subject type?
4. What are the limits for Basic Constraints, Key Usage, Name Constraints, and Certificate Policies?
5. Is cross-signing needed, and what interoperability requirement justifies it?
6. What alternative paths can be constructed from the certificates being issued?
7. How does the system behave when an intermediate is missing, AIA is unreachable, or one path is revoked?
8. How are trust anchors distributed, replaced, and removed?
9. How are clients detected if they select legacy paths or disallowed algorithms?
10. Who is responsible for terminating the cross-signing phase and revoking obsolete links?

Answers should be documented in PKI policy, architecture documentation, and operational runbooks. Decisions about trust anchors or valid paths must not depend on an unowned default configuration.

## Conclusion

CA hierarchy defines how certificate issuance authority is delegated from the root to intermediate CAs and end entities. Cross-signing creates links between PKI domains, enabling the same CA identity to appear in multiple certificates and yield multiple validation paths.

Relying parties must distinguish **building** a path from **validating** that path. Only a path terminating at an accepted trust anchor and passing checks on signatures, validity periods, CA constraints, purpose, policy, and revocation status can serve as a basis for trust. Clearly governing trust anchors, alternative paths, and cross-signing lifecycles enables PKI interoperability while keeping trust scope under control.

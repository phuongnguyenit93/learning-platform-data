# Building a Certificate Path to an Accepted Trust Anchor

When a party receives a digital certificate, it must determine which CAs issued that certificate and whether it can connect to a trust point that the receiving party has accepted. The process of finding, selecting, and ordering issuing certificates into a path to a trust point is called **certificate path building**.

The path typically starts at the target certificate to be authenticated, traverses one or more intermediate CA certificates, and terminates at a **trust anchor**. The trust anchor is configured or accepted by the relying party through an independent governance process. A root certificate sent along by a peer does not become a trust anchor merely because its signature is self-verifiable.

Path building is the step of finding data and a structure that can be checked. Afterward, the system must also validate the path against X.509 rules, trust policies, intended usage, expected identity, and revocation status. Finding a path to a known CA is a necessary condition, not sufficient to accept the certificate.

## 1. What Does a Certificate Path Consist Of?

A certification path is an ordered sequence of CA certificates and a target certificate, in which each subordinate certificate is issued and signed by the CA at the level above it. The path is searched in the direction from the target certificate upward toward the trust anchor.

```text
Target certificate
    │ signature verified using public key of
    ▼
Intermediate CA A
    │ signature verified using public key of
    ▼
Intermediate CA B
    │ linked to
    ▼
Trust anchor accepted by the relying party
```

The components have distinct roles:

| Component | Role in the Building Process |
|---|---|
| Target (leaf) certificate | The certificate the relying party needs to authenticate, e.g., a server, user, or device certificate |
| Intermediate CA certificate | Provides the public key to verify the signature of the subordinate certificate and links the path up to a higher-level CA |
| Root CA certificate | May provide information about a root CA, but is only a trust anchor if the relying party has independently configured or accepted it |
| Trust anchor | The starting point of trust supplied by the verifier to the path validation process; typically consists of the trusted CA's public key and identifying information |
| Certificate store | A source containing candidate certificates, such as a local store, certificates sent in the session, or permitted distribution sources |

Conceptually, a trust anchor is a trusted input to the path validation algorithm. It does not necessarily have to be a root certificate sent within the same chain. A system can represent a trust anchor using an installed CA certificate, a public key, and associated trust parameters.

## 2. Why Must a Path Be Built?

Target certificates are usually signed by an intermediate CA rather than directly by a root CA. An intermediate CA may in turn be signed by a higher-level CA. Therefore, having only the target certificate is generally insufficient for the recipient to verify the full trust relationship.

For example, a service sends its certificate and intermediate CA A's certificate. The recipient needs to know whether intermediate CA A is signed by a CA that the recipient trusts. If A is signed by intermediate CA B, the recipient must continue searching for certificate B. The search stops when the path reaches a suitable trust anchor or when no further candidates remain to expand.

Path building helps:

- Locate missing CA certificates so signatures of subordinate certificates can be checked.
- Select the right issuing certificate when multiple CAs or multiple candidate certificates exist.
- Support hierarchical PKI structures, multi-tier CAs, or cross-signing.
- Connect the target certificate to a specific trust point in the recipient's trust store.
- Distinguish missing certificate data errors from errors where a path was found but fails policy.

## 3. Sources Supplying Candidate Certificates

A path builder needs to find certificates that could be the issuer of the current certificate. Candidate certificates can come from multiple sources, but every source must be treated as input data requiring verification.

### 3.1. Certificates Sent Alongside the Target Certificate

In some protocols, the presenting party sends one or more intermediate CA certificates along with the target certificate. This provides the recipient with most of the data needed to build a path without extra lookups.

However, peer-supplied certificates are merely candidates. The recipient must verify issuing relationships, signatures, and related conditions. Do not automatically trust all certificates in the bundle or add a supplied root CA into the trust anchor store.

### 3.2. Local Certificate Store

Operating systems, applications, or organizations may maintain stores of intermediate certificates and trust anchors. Local stores speed up path building, reduce network dependency, and support environments with restricted Internet access.

This store must be managed and updated under control. Outdated certificates, superseded certificates, or CAs that are no longer accepted can create multiple ambiguous candidates. Intermediate stores and trust anchor stores must have clear purposes; do not treat every CA certificate in an intermediate store as a trust anchor.

### 3.3. Authority Information Access (AIA)

The Authority Information Access (AIA) extension in a certificate may contain information on where to obtain the issuing CA's certificate, typically via the `caIssuers` access method. A path builder can use this location to retrieve a missing issuer certificate if policy and environment permit.

AIA only provides a hint about a data source. It does not prove that the downloaded certificate is trustworthy. The received certificate must still undergo checks for issuing relationship, signature, and validation conditions. AIA retrieval can also fail due to network issues, unavailable servers, malformed content, or access-blocking policies.

Not all systems automatically fetch AIA. Some environments disable network retrieval to ensure predictability, protect privacy, or avoid external dependencies. Policy must clearly define which sources are allowed to be queried.

### 3.4. Caches and Managed Distribution Services

Systems may cache previously used intermediate certificates or fetch them from an internal distribution service. Caching reduces latency but requires handling updates and expiration. Internal services can provide a stable data source with access control and auditing.

| Source | Benefit | Controls Needed |
|---|---|---|
| Session-supplied certificates | Immediately available during authentication | Do not trust blindly; verify every candidate certificate |
| Local store | Fast, minimal network dependency | Update, remove old certificates, and separate intermediate store from trust anchors |
| AIA `caIssuers` | Can locate missing issuer certificates | Restrict retrieval, validate received content, and handle network errors |
| Cache | Reduces repeated queries and latency | Check freshness, origin, and eviction policies |
| Internal distribution service | Centralized governance and auditable | Protect the service, control versions and access rights |

## 4. Finding Issuer Candidates Using Certificate Information

When expanding the path from the current certificate, the path builder searches for CA certificates that may have issued it. Several X.509 fields and extensions help narrow the candidate set.

### 4.1. Issuer and Subject

The `Issuer` field in a subordinate certificate describes the name of the issuing party. The `Subject` field in a candidate CA certificate describes the subject name of the CA. A match between the subordinate certificate's `Issuer` and a candidate certificate's `Subject` is an important indicator for finding the issuing relationship.

However, identical names do not sufficiently prove two certificates belong to the same CA key. Multiple CAs or multiple certificates can share the same Subject name while using different keys, different policies, or being issued in different periods.

### 4.2. Authority Key Identifier and Subject Key Identifier

`Authority Key Identifier` (AKI) in the subordinate certificate can help identify the key of the CA that signed the certificate. `Subject Key Identifier` (SKI) in the candidate CA certificate can provide the corresponding key identifier.

When AKI and SKI are present, they help the path builder prioritize or eliminate unsuitable candidates. However, these are search-assisting identifiers; they do not replace verifying the signature with the candidate's public key. An AKI/SKI match alone does not prove the candidate certificate is trustworthy.

### 4.3. Verifying the Signature to Check the Issuing Relationship

After finding an apparently matching candidate, the system can use the public key in the candidate certificate to verify the signature on the subordinate certificate. If the signature is invalid, that candidate cannot verify the subordinate certificate for the relationship under consideration.

Signature verification must use the exact algorithm and parameters recorded in the certificate, while complying with the relying party's cryptographic policy. A valid signature confirms the cryptographic relationship between the subordinate certificate and the issuer's public key; it does not by itself prove the issuer is an accepted trust anchor.

## 5. Step-by-Step Path Building Workflow

A path builder can execute the following high-level workflow:

1. **Receive target certificate:** determine the certificate to authenticate and the expected identity from the connection context or trust configuration.
2. **Load trust anchor set:** obtain accepted anchors from configuration managed by the relying party.
3. **Check if the target certificate is a direct anchor:** if policy permits and the corresponding certificate/key is in the trust anchor set, the path can end there.
4. **Find candidate issuers:** locate CA certificates whose Subject matches the current certificate's Issuer from permitted sources.
5. **Filter and rank candidates:** use AKI/SKI, algorithms, CA info, and data sources to determine which candidates to try.
6. **Check signature verification capability:** use the candidate's public key to verify the signature on the subordinate certificate.
7. **Extend the path:** if the candidate is not a trust anchor, continue searching for the issuer of that candidate CA certificate.
8. **Stop upon reaching a trust anchor:** when the path connects to an accepted anchor, record the candidate path to pass to validation.
9. **Try alternative paths if needed:** if a branch is incomplete or rejected, try other candidates within search and policy limits.
10. **Report clear outcomes:** distinguish between a complete path, no issuer found, missing data, loops, exceeded limits, or no matching trust anchor.

Conceptual pseudocode:

```text
buildPath(target, trustAnchors, certificateSources):
    frontier = [target]
    visited = empty set

    while frontier is not empty:
        currentPath = takeNextCandidate(frontier)
        current = lastCertificate(currentPath)

        if current matches an accepted trust anchor:
            return currentPath

        if current is already visited in this path:
            record cycle and continue

        candidates = findIssuerCandidates(current, certificateSources)
        candidates = filterAndOrder(candidates, current)

        for issuer in candidates:
            if issuer can verify current's signature:
                add currentPath + issuer to frontier

    return no complete path found
```

This is an illustrative model, not a complete implementation algorithm. Real-world systems must handle multiple paths, multiple trust anchors, cross-signed certificates, resource limits, retrieval policies, and detailed error states.

## 6. Determining Accepted Trust Anchors

The trust anchor is the most critical decision boundary of the path building process. The relying party must predetermine which CAs or public keys are accepted as termination points.

Trust anchors are typically distributed through:

- Operating system or device trust stores.
- Configurations governed by the organization and distributed via protected channels.
- Approved enrollment or installation mechanisms within an administrative domain.
- Controlled application configurations, with clear update and revocation procedures.

Do not add a CA to a trust store simply because a target certificate fails to build a path. Before trusting a new CA, verify its identity, public key, issuance scope, distribution source, and organizational approval.

Key considerations:

- A self-signed Root CA is not automatically trustworthy; trust comes from the recipient's configuration.
- Intermediate certificates sent by a peer do not automatically become trust anchors.
- A trust anchor may include additional trust information beyond the certificate contents, such as policy or purpose constraints.
- Modifying the trust anchor store can alter authentication results for many certificates; it must be managed as a critical security change.
- If multiple trust anchors could terminate a path, the system must apply a priority policy or evaluate each path separately.

## 7. Multiple Candidate Issuers and Cross-Signed Certificates

A CA may have multiple CA certificates representing the same identity or public key, but signed by different higher-level CAs. This is common during PKI infrastructure transitions or when maintaining interoperability across trust domains.

For example, the same intermediate CA may have two certificates:

```text
                    ┌─ Intermediate-A, signed by Root-Old
Target certificate ─┤
                    └─ Intermediate-A, signed by Root-New

Path A: Leaf → Intermediate-A → Root-Old
Path B: Leaf → Intermediate-A → Root-New
```

The path builder can discover both branches. Each branch may differ in validity period, algorithms, policies, and final anchor. The relying party may accept `Root-New` while no longer accepting `Root-Old`, or vice versa depending on configuration and timing.

Therefore, a path builder should not simply choose the first certificate with a matching Subject name. It must consider AKI/SKI, signatures, certificate sources, chainability, and the trust anchor set. If one branch fails, another branch may be tried within permitted limits. One path failing does not mean all paths from the target certificate fail.

However, do not relax the trust store or bypass policy just so a branch can terminate at some root. The set of accepted trust anchors must be defined independently of the search process.

## 8. Loops, Excessive Path Lengths, and Search Limits

Certificate sources may contain duplicate data, malformed structures, or issuing relationships that form non-terminating branches. An unbounded path builder could loop infinitely, exhaust resources, or trigger excessive network fetches.

Necessary controls typically include:

- **Cycle detection:** track certificates or keys already seen in the current branch; do not continue expanding a previously visited state without progress.
- **Depth limits:** set limits on the number of CA tiers or search steps matching policy and expected PKI structure.
- **Candidate limits:** avoid trying an unlimited number of certificates sharing the same issuer name.
- **Time limits:** set maximum timeouts for searching and retrieving certificates from external sources.
- **Size limits:** bound response sizes and the number of certificates loaded from each source.
- **Network access restrictions:** only access permitted sources; prevent arbitrary AIA data from causing the system to reach internal addresses or unintended services.
- **Controlled caching:** avoid repeated fetches, while handling old and superseded certificates.
- **Stop reason recording:** distinguish no issuer, cycles, exceeded limits, network errors, and failure to reach a trust anchor.

Search limits are an availability safeguard. When limits are exceeded, the system must not automatically accept an incomplete path or skip checks. The result must be treated as inability to build a path under current policy.

## 9. Path Building Does Not Replace Validation

Path building answers "which anchor can the target certificate connect to?". Path validation answers "does the chosen path satisfy verification rules and policies?". After building a path, the system still must check at least:

- Whether the signature on each certificate is valid under the corresponding issuer's public key.
- Whether the verification time falls within the validity period of certificates on the path.
- Whether CA certificates have appropriate `Basic Constraints` and `Key Usage` to issue subordinate certificates.
- Whether `pathLenConstraint`, `Name Constraints`, and certificate policies are satisfied.
- Whether critical extensions are understood and properly processed.
- Whether algorithms, key lengths, and parameters are permitted by policy.
- Whether certificates are revoked according to the applicable mechanism and policy.
- Whether the target certificate matches the intended usage and expected identity.
- Whether the subject proves control of the corresponding private key in the current session.

A path builder may use certain conditions such as `Basic Constraints`, `Key Usage`, or signatures to prune unsuitable candidates early. However, filtering during the search process does not replace full validation against algorithms and policies.

## 10. Example: Finding a Missing Intermediate Certificate

Suppose a recipient has target certificate `service.example.org`, but the sender only provides this certificate. The target certificate lists `Issuer = Intermediate-A`. The recipient has trust anchor `Root-Org` in its trust store.

The process may proceed as follows:

1. The path builder reads the target certificate's Issuer and looks for a certificate whose Subject matches `Intermediate-A`.
2. The local store has no matching candidate.
3. If policy allows, the path builder reads the AIA `caIssuers` information to locate a source for the issuing certificate.
4. The received CA certificate is parsed and checked for Subject, AKI/SKI, and the signature on the target certificate.
5. If the candidate verifies the signature, the path builder continues searching for the issuer of `Intermediate-A`.
6. The next issuer certificate connects to the configured `Root-Org`.
7. The path builder returns candidate path `service.example.org → Intermediate-A → Root-Org`.
8. Path validation thoroughly checks signatures, validity periods, CA authority, constraints, policies, and related conditions.
9. The application continues checking service identity, intended usage, revocation status, and proof of key possession.

If the AIA retrieval step fails, the system must not assume the target certificate is valid. The outcome is that a complete path could not be built; certificate source configuration must be checked or the sender must be required to provide the appropriate intermediate.

## 11. Example: Multiple Paths Exist but Only One Anchor Is Accepted

Suppose a target certificate can connect through an intermediate CA cross-signed by two different roots. The organization's trust anchor store only accepts `Root-New`.

| Candidate Path | Search Result | Endpoint Evaluation |
|---|---|---|
| Leaf → Intermediate-A → Root-Old | Can be built | Not accepted if `Root-Old` is not in the trust anchor set |
| Leaf → Intermediate-A → Root-New | Can be built | Can proceed to validation because `Root-New` is accepted |

The path builder should find the branch connecting to `Root-New` if the necessary certificates are available. Validation then evaluates this branch. It should not stop at the first branch simply because it chains by name, nor accept `Root-Old` just because that branch is easier to find.

## 12. Handling Path Building Errors

Error messages should accurately describe the stage that failed. Some scenarios and troubleshooting directions:

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| No issuer found for current certificate | Missing intermediate, incomplete certificate store, or mismatched issuer name | Check sent certificates, intermediate store, and permitted distribution sources |
| Multiple issuers with the same Subject | Cross-signing or multiple CAs using similar names | Compare AKI/SKI, public keys, signatures, and path to trust anchor |
| Intermediate found but does not chain to root | Missing upper-level certificate or trust anchor not configured | Check next issuer source and governed trust anchor set |
| AIA unreachable | Network, DNS, distribution server, or access policy | Check distribution source, access permissions, and trusted intermediate provisioning options |
| Path loops or exceeds depth | Anomalous certificate data or unbounded search | Check looping branches, search limits, and duplicate data |
| Path only leads to an unaccepted CA | Issuer certificate chains to a root outside the trust store | Verify trust policy; do not automatically add the root |
| Path built successfully but validation fails | Expiration, invalid signature, CA constraints, policy, or revocation | Diagnose at the validation step; do not confuse with missing issuer |

When handling errors, do not disable certificate verification, ignore signature errors, or automatically add arbitrary CA certificates to the trust store. Such practices can turn configuration errors into authentication vulnerabilities.

## 13. Safety When Retrieving Certificates from External Sources

Fetching certificates via AIA or distribution services can help complete a path, but also introduces availability, privacy, and network access risks.

A secure path builder should:

- Only fetch from sources and protocols allowed by policy.
- Enforce timeouts, size limits, and query count limits.
- Validate data format and size before deep parsing.
- Never trust a certificate simply because it was downloaded from an address written in another certificate.
- Never allow URLs provided by untrusted data to arbitrarily access internal networks or administrative services.
- Consider that fetching reveals to external parties the timing and type of certificate the system is checking.
- Cache with expiration and refresh mechanisms, avoiding use of superseded data.
- Record fetch sources and outcomes to aid investigation without storing unnecessary sensitive data.

In network-restricted environments, intermediates can be pre-distributed via protected administrative channels or the presenting party can be required to send the full needed chain. Regardless of the approach, the trust anchor must still come from an independent trusted configuration.

## 14. Testing Path Builder Behavior

Testing should cover both simple paths and scenarios with multiple candidates. The goal is to confirm the path builder finds the right path to an accepted trust anchor, reports clear errors when data is missing, and does not extend trust beyond policy.

| Test Case | Expected Result |
|---|---|
| Leaf with one intermediate and one matching trust anchor | Complete path found |
| Intermediate missing in store but present in permitted source | Issuer certificate found and added |
| Intermediate missing and no valid source available | Report failure to build path; do not automatically accept leaf |
| Two intermediates with same Subject but different keys | Select candidate based on key info and signature verification, not name alone |
| Two cross-signed paths | Evaluate each branch against trust anchor set; do not trust out-of-config root |
| Candidate certificate has matching issuer name but invalid signature | Reject that candidate |
| Data forming a cycle | Halt branch and report appropriate error, no infinite loop |
| AIA source slow or unavailable | Stop per timeout; report missing data or unavailable source |
| Abnormally high number of candidates | Enforce search limits and record outcome |
| Root sent by peer but not in trust store | Do not automatically add root as trust anchor |
| Path built successfully but certificate expired | Path validation rejects according to check time |

Testing should separate building results from validation results. For instance, when an intermediate is expired, the path builder may still find and connect the path; validation is the step that rejects due to validity period. This distinction helps pinpoint the exact component needing remediation.

## 15. Pre-Acceptance Review Checklist for Paths

Before using a certificate path in an authentication decision, confirm:

- Target certificate and expected identity are obtained from a trusted context.
- Trust anchor set is independently configured and governed under control.
- Issuer certificate sources are clearly defined; peer-supplied and downloaded certificates are treated purely as candidates.
- Path builder checks Subject/Issuer, AKI/SKI, and signature verification when selecting issuers.
- Multiple issuers, cross-signing, and multiple candidate paths can be handled.
- Limits exist on depth, cycles, candidate count, size, and retrieval time.
- AIA or external sources are accessed only per policy, creating no arbitrary network access paths.
- The built path terminates at an accepted trust anchor.
- Path validation thoroughly verifies signatures, validity periods, CA authority, constraints, and policies.
- Checks for revocation, intended usage, SAN identity, and proof of key possession are performed as required.
- Missing-data errors are distinguished from validation errors and policy errors.
- No automatic root addition or verification bypass occurs to make a path succeed.

Certificate path building is the process of finding issuer certificates, linking them via cryptographic relationships, and determining whether a path can terminate at a trust anchor accepted by the relying party. Certificate sources, AKI/SKI, signatures, cross-signing, and search limits all affect the outcome. After finding a path, the system must still perform validation and contextual checks before accepting an identity. Maintaining this clear boundary keeps PKI both flexible in locating certificates and strict in trust decisions.

## Reference Standards

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 4158 — Internet X.509 Public Key Infrastructure: Certification Path Building.

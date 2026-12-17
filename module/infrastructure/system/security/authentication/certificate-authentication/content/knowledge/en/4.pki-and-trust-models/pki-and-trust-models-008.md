# Distinguishing Certificate Path Building from Path Validation

In digital certificate authentication, a relying party typically receives the subject's certificate along with several intermediate CA certificates. To decide whether to accept the identity, the system must perform two distinct tasks: **certificate path building** and **certificate path validation**. Path building finds issuing certificates that can link the subject certificate to a trust point. Path validation evaluates the selected path against X.509 rules, trust anchors, intended usage, and relying party policy.

These two tasks are related but not interchangeable. Finding a chain with issuer/subject relationships does not mean the chain is valid. Conversely, a certificate may satisfy cryptographic and policy conditions yet the system cannot validate it because intermediate certificates needed to build the path are missing. Distinguishing the two phases helps diagnose PKI failures accurately and avoids accepting certificates merely because a seemingly plausible chain was found.

## 1. Terms to Distinguish

In this lesson, "certificate chain" is used in the colloquial sense. Technically, a certification path is an ordered sequence of certificates starting from the subject certificate requiring authentication and linking through issuing CAs to a trust anchor accepted by the relying party.

| Term | Meaning |
|---|---|
| Target certificate | The certificate of the subject the relying party is trying to authenticate, typically a user, server, device, or service certificate |
| Issuer certificate | A CA certificate whose public key is used to verify the signature of a subordinate certificate |
| Intermediate CA certificate | The certificate of a CA positioned between the target certificate and the trust anchor |
| Certification path | A sequence of certificates ordered by issuance relationship so it can be validated from subject to trust anchor |
| Trust anchor | A trust point configured or accepted independently by the relying party; typically consists of a root CA public key and related trust parameters |
| Path building | The process of locating, selecting, and ordering candidate certificates into one or more paths that can be validated |
| Path validation | The process of evaluating a specific path against validation algorithms and policies to decide whether the path is accepted |

A trust anchor is an input to the authentication decision, not merely the last certificate attached by the peer. A self-signed certificate becomes a trust point only when placed into the trust anchor configuration by the relying party through a trustworthy governance process. A self-verifiable signature does not generate trust on its own.

## 2. What Does Certificate Path Building Do?

Path building attempts to connect the target certificate to an acceptable trust anchor. The system must find CA certificates that are potential issuers of the current certificate, then continue finding issuers of those CAs until reaching a trust anchor or running out of suitable candidates.

A simple path can be visualized as follows:

```text
Target certificate
    │ issued by
    ▼
Intermediate CA A
    │ issued by
    ▼
Intermediate CA B
    │ issued by
    ▼
Configured trust anchor
```

Intermediate certificates may come from multiple sources:

- Certificates sent alongside the target certificate during a handshake or data exchange.
- Local certificate store or organizational certificate repository.
- Caches from prior authentications.
- Repositories or certificate distribution services the system is permitted to query.
- Certificate distribution addresses referenced in the Authority Information Access (AIA) extension, if policy permits retrieval.

A path builder typically inspects the issuer name of the current certificate, the subject name of candidate certificates, and assisting information such as Authority Key Identifier (AKI) and Subject Key Identifier (SKI). Signatures may be checked early to prune unsuitable candidates. However, these matching operations only help locate a path; they do not replace the full validity check phase.

Path building may return a single candidate path, multiple candidate paths, an incomplete path, or no path found. Exact search methods, priority ordering, and data sources vary across systems. What matters is that the building output is passed to the validation step before an identity is accepted.

## 3. What Does Certificate Path Validation Do?

Path validation takes a certification path and evaluates whether that path can be trusted in the current context. Evaluation requires a trust anchor, verification time, certificate policies, and intended usage. The path validation algorithm in the X.509 profile checks certificates along the path against specific conditions, progressing from the trust anchor toward the target certificate.

Common check groups include:

1. **Signatures and issuance relationships:** the signature of each subordinate certificate must verify with the corresponding parent CA's public key. Issuer/subject relationships and key identifiers must be consistent.
2. **Validity period:** the verification time must fall within `notBefore` and `notAfter` of the certificates on the path, per applicable time rules.
3. **CA authority:** certificates used to issue other certificates must have appropriate `Basic Constraints`, specifically `cA = TRUE`; key usage must permit certificate signing via `Key Usage`, if that extension is present and required.
4. **Path limits:** `pathLenConstraint` restricts how many intermediate CAs are permitted beneath a given CA under X.509 rules.
5. **Name constraints:** `Name Constraints` can limit the namespaces an intermediate CA is allowed to issue for, such as allowing only certain DNS domains or identifier types.
6. **Certificate policies:** policies and policy constraints along the path must align with the initial policies required by the relying party.
7. **Critical extensions:** the verifying party must process extensions marked critical; if it does not understand or cannot process a critical extension, it must not silently ignore it.
8. **Cryptographic algorithms and parameters:** signature algorithms, key lengths, and parameters must meet current security policies.

Beyond the path validation algorithm, applications typically also need to check certificate purpose and target identity. For example, `Extended Key Usage` must fit server or client authentication roles; DNS names or IP addresses must match the expected service identity. These application-purpose checks must be applied alongside path validation results and cannot be skipped merely because the X.509 path is valid.

Revocation checking must also be performed per policy. CRL or OCSP can supply certificate revocation status. In the X.509 profile, revocation checking is specified separately from the path validation algorithm; many systems implement it as part of the overall certificate verification workflow. The relying party must decide how to handle unreachable status information or unknown status.

## 4. Why Does Successfully Building a Chain Not Mean the Chain Is Valid?

Path building focuses on locating certificates that can link together. A chain may look right in issuer/subject names yet still fail trust conditions. For example:

- An intermediate CA has a valid signature, but its certificate has expired.
- An intermediate certificate lacks `Basic Constraints` permitting it to act as a CA.
- An intermediate CA has a `pathLenConstraint` disallowing the number of CA tiers beneath it.
- The CA's `Name Constraints` do not permit the service name in the target certificate.
- The target certificate has an intended usage incompatible with the authentication session.
- The signature verifies mathematically, but its algorithm or key length is no longer accepted by policy.
- The path terminates at a CA outside the relying party's accepted trust anchor set.
- A certificate along the path has been revoked according to the status checked by the relying party.

For instance, the system finds a target certificate signed by `Intermediate-A` and an `Intermediate-A` certificate signed by `Root-X`. Issuance relationships and signatures may be valid. Yet if `Root-X` is not in the accepted trust anchor store, the system has no basis to trust that path. The path was built, but it cannot be accepted.

Similarly, a chain may link to the right root CA while an intermediate certificate is expired. Locating the root does not make expiration disappear. Path validation must reject the path based on the verification time and applicable policy.

## 5. Why Can a Chain Be Valid Yet the System Cannot Build It?

A path might satisfy validation conditions if all certificates were present, yet the path builder cannot find the path due to missing data or lack of access to required certificate sources.

Common scenarios:

- The server sends only the target certificate without sending required intermediate CAs.
- The intermediate certificate is absent from the local store and the system cannot retrieve the referenced distribution source.
- The network is disrupted or the certificate distribution source is unavailable.
- The system holds multiple CA certificates sharing the same subject name but lacks the info or data source to pick the right candidate.
- An intermediate certificate was replaced or cross-signed, yet the local store retains stale data or lacks the alternative path.

In these cases, the error may be "unable to build path" or "missing issuing certificate," rather than the target certificate itself having invalid content. Input data errors must be distinguished from validation failures.

One must not resolve such failures by automatically trusting the target certificate or adding arbitrary CAs into the trust anchor store. The proper fix is to identify the missing intermediate certificate, check distribution sources, and ensure trust anchors come from an independent governance workflow.

## 6. Multiple Candidate Paths and Cross-Signed Certificates

In real-world PKI, the same intermediate CA can have multiple distinct issuing certificates. For example, the same public key and CA identity may be signed by both a new root CA and an old root CA during migration phases. These are called cross-signed certificates in many deployment models.

A path builder can find multiple paths:

```text
                         ┌─ Intermediate-A (signed by Root-Old)
Target certificate ──────┤
                         └─ Intermediate-A (signed by Root-New)

Path 1: Leaf → Intermediate-A → Root-Old
Path 2: Leaf → Intermediate-A → Root-New
```

The two paths may differ in trust anchor, CA certificate validity period, policies, compatibility, and trust status in each environment. One relying party may accept the path through `Root-New` while no longer accepting `Root-Old`; another may still retain the legacy trust anchor during transition.

Path builders typically need to test multiple candidates or apply preference rules to find a compliant path. Path validation must evaluate each candidate path against actual trust anchors and policies. One should not conclude a certificate is invalid simply because one candidate path is rejected, if another path can still be built and validated successfully.

Conversely, one must never keep trying paths until finding an easy-to-accept root by relaxing policy. Trust anchor sets and validation policies must be defined independently; the builder merely searches for paths matching that set.

## 7. Certificate Ordering and the Role of the Trust Anchor

A path is commonly presented ascending from the target certificate to the issuing CA and higher CAs. When the path validation algorithm processes a path, rules are typically applied descending from the trust anchor toward the target certificate to accumulate constraints and policies.

Example of a chain transmitted in common order:

| Position | Certificate | Role |
|---|---|---|
| 1 | Server or subject certificate | Object requiring authentication |
| 2 | Issuing intermediate CA | Verifies target certificate signature and enforces CA constraints |
| 3 | Higher-level intermediate CA (if present) | Extends path to upper tier |
| Trust termination point | Trust anchor | Trust point configured independently by the verifying party |

The root certificate usually does not need to be sent in the chain supplied by the peer because the relying party already holds its trust anchors. A peer attaching a root certificate does not compel the recipient to trust that root. The relying party must obtain trust anchors from a store or configuration it manages itself.

A self-signed root CA certificate may be checked for internal consistency in its own right, but the trust anchor is treated as a trusted input to the algorithm. Describing "a valid self-signed signature" as sufficient proof that a root is trustworthy is incorrect. Trust arises from governance decisions and secure distribution of the root public key.

## 8. Illustrative Examples Distinguishing the Two Phases Across Scenarios

| Scenario | Path Building Result | Path Validation Result |
|---|---|---|
| Target certificate present, all intermediates present, configured root found | Builds successfully | May be valid if all signatures, validity periods, constraints, purpose, and policies pass |
| All certificates present, but root not in trust store | Can build path to that root | Rejected because no accepted trust anchor matches |
| Missing intermediate and distribution source unreachable | Cannot build complete path | Cannot evaluate complete path; must supply issuing certificate from reliable source |
| Intermediate expired yet present in store | Can build path | Validation fails at evaluation time |
| Intermediate not permitted to issue subordinate CAs | Can locate issuer relationship | Validation fails due to unsuitable CA constraints or Key Usage |
| Two cross-signed paths, one rejected and one passing | Builder can find both | Only the path satisfying trust anchor and policy is accepted |
| Target certificate has SAN mismatching service name | Can build complete path | Path may validate, yet service identity authentication fails at name check step |
| Certificate revoked | Can build path | Rejected if status checking policy determines certificate is revoked |

The table shows that building outcomes and validation outcomes must be logged separately. A system may report "path not found," "invalid path," or "valid path but identity mismatch." These states lead to different remediation actions.

## 9. Certificate Revocation Is a Related Verification Step

A certificate can be revoked before expiration if its private key is compromised, identity changes, the certificate was misissued, or the CA no longer trusts the subject. The relying party can check status via:

- **CRL (Certificate Revocation List):** a list of revoked certificates signed and published by a CA. The verifying party must check the list's signature, scope, update timestamps, and applicability.
- **OCSP (Online Certificate Status Protocol):** queries a specific certificate's status via a responder service. The verifying party must check the responder signature, validity window, and responder identity.
- **Other status mechanisms:** some systems may use short-lived status mechanisms, status lists, or internal policies suited to the environment.

Path building does not automatically determine whether a certificate has been revoked. Path validation under a configured profile and policy may be implemented alongside revocation checking steps, yet results must be distinguished: a structurally and cryptographically valid path is insufficient if mandatory revocation checks fail.

If CRL or OCSP cannot be fetched, handling depends on policy and risk level. One system may fail closed; another may enforce bounded temporary rules and monitoring. "Unable to check" must never be silently treated as "not revoked."

## 10. Diagnosing Failures by Phase

When authentication fails, determine whether the error occurred in path building, path validation, or post-validation application checks.

| Symptom | Likely Phase Involved | Investigation Direction |
|---|---|---|
| Issuer not found for target certificate | Path building | Check whether intermediates were sent or exist in permitted certificate sources |
| Multiple candidate issuers found | Path building | Compare Subject, Issuer, AKI/SKI, public keys, signatures, and candidate provenance |
| Unable to chain to configured trust anchor | Path building or trust config | Check trust anchor store and cross-signed paths; never add unapproved roots automatically |
| Certificate signature fails verification | Validation | Check correct issuer certificate, data integrity, algorithm, and issuing key |
| CA certificate lacks issuance authority | Validation | Check Basic Constraints, Key Usage, and path length |
| Validity period or weak algorithm error | Validation | Check system clock, validity fields, and algorithm policy |
| Name Constraints or certificate policy error | Validation | Check constraints from parent CAs and initial policies |
| Revocation status error | Revocation check | Check CRL/OCSP, response signature, freshness, and policy when sources are unavailable |
| Service name does not match SAN | Application identity check | Compare reference name against proper SAN type; do not fall back to CN against policy |
| Valid certificate yet access denied | Authorization | Check identity-to-role mapping, resources, and authorization policy |

Error messages should retain enough detail to distinguish phases without exposing sensitive data. For instance, administrative logs may record a missing intermediate certificate or CA constraint failure; user-facing messages can be briefer. Never log private keys, passwords, or confidential payloads to assist troubleshooting.

## 11. Workflow for Validating a Certification Path

An operational workflow can be structured as follows:

1. **Identify target:** obtain the target certificate and expected identity from the session or trusted configuration.
2. **Gather candidates:** collect potentially relevant issuer certificates from transmitted data, local stores, or permitted distribution sources.
3. **Build path:** order candidate certificates by issuance relationship and search for paths to configured trust anchors.
4. **Select candidate path:** if multiple paths exist, evaluate them against defined trust anchors and policies; never alter the trust set just to make a path pass.
5. **Validate path:** verify signatures, validity periods, CA authority, path length, name constraints, certificate policies, critical extensions, and algorithm policies.
6. **Check status and purpose:** enforce revocation policy, EKU, Key Usage, and application requirements.
7. **Verify target identity:** match SAN or appropriate identifier against expected identity.
8. **Verify key control:** complete proof of private key possession per protocol, bound to the current session.
9. **Decide and log:** accept only when all mandatory conditions pass; log the failing phase if rejected.

In practice, a library or appliance may combine multiple steps in a single call. The conceptual boundary remains helpful: finding a path is selecting data and order; validation is evaluating the path against trust points and policies; additional purpose, identity, revocation, and authorization checks determine the final session outcome.

## 12. Common Misconceptions

- **"Having a chain means it is trustworthy":** a chain can link together yet violate validity periods, CA constraints, policies, or trust anchors.
- **"Only a valid CA signature is needed":** a signature is one condition; the path to an accepted trust anchor and constraints must still be verified.
- **"A root sent by the peer is a trusted root":** the relying party manages its own trust anchors; peer-supplied data does not modify trust configuration.
- **"Missing intermediate means the target certificate is definitely bad":** it may simply be missing data for path building; distinguish from a validation failure.
- **"One path rejected means all paths are rejected":** cross-signed certificates can create multiple paths; each path must be evaluated against policy.
- **"Path validation automatically checks all application conditions":** service names, EKU, revocation status, proof of possession, and authorization can be distinct steps in the overall workflow.
- **"Unreachable revocation status means the certificate is not revoked":** undetermined status must be handled per explicit policy.
- **"We can relax the trust store to fix the error":** adding trust anchors arbitrarily alters trust boundaries and can open the door to forged certificates.

## 13. Review Checklist

When designing or operating certificate authentication, confirm:

- The target certificate and expected identity are clearly defined.
- Intermediate certificate sources are controlled and retrievable when required.
- The path builder can handle multiple candidates and cross-signed paths.
- Trust anchors originate from independent administrative configuration, not trusted merely because a peer sent them.
- Path validation checks signatures, validity periods, CA authority, path length, name constraints, policies, and critical extensions.
- Algorithm policies, intended usage, and revocation status are enforced.
- Service identity is matched against SAN or appropriate identifiers.
- Proof of private key possession is bound to the authentication session.
- Path building errors are distinguished from validation errors, revocation errors, and authorization errors.
- Diagnostic logs do not leak private keys, passwords, or confidential data.

Path building answers the question "which certificates can be linked together to reach a trust point?". Path validation answers the question "does that path satisfy X.509 rules and the relying party's policy?". Only by distinguishing and thoroughly executing both does a system gain a reliable foundation for using certificates in authentication.

## Reference Standards

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile, particularly the certification path building and validation sections.
- RFC 4158 — Internet X.509 Public Key Infrastructure: Certification Path Building.

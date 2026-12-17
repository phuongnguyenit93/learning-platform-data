# Valid Signature Chains and Trust Decisions

In Public Key Infrastructure (PKI), a certificate having a valid digital signature is not sufficient to conclude that the identity in the certificate is trustworthy. A valid signature only indicates that the certificate data was signed by the private key corresponding to the public key used to verify the signature, and has not been altered in a way that invalidates the signature. The relying party must also determine whom that signing key belongs to, whether it is trusted for the purpose under evaluation, and whether the certificate satisfies the applicable policy.

To make a decision, the relying party typically builds and validates a certification path from the subject certificate to a configured trust point. This process combines checks on cryptography, certificate structure, validity period, intended usage, identity, revocation status, and relying party policy.

## 1. Distinguishing a Valid Signature from a Trust Decision

The digital signature on a certificate is created by the private key of the issuing organization or subject. The recipient uses the issuer's public key to verify the signature. If the check succeeds, the signature matches the signed data and the public key used for verification.

This result does not by itself answer the following questions:

- Does the public key used for verification genuinely belong to a trusted issuing organization?
- Is the issuing organization authorized to issue this type of certificate?
- Is the certificate still valid at the time verification is required?
- Is the certificate permitted for the requested role?
- Is the identity recorded in the certificate actually the identity the relying party intends to connect to?
- Has the certificate been revoked or does it violate trust policy?

For example, someone can generate their own key pair, issue a certificate for the name `portal.example`, and sign the certificate with their own private key. The signature on that certificate can verify successfully with the self-generated public key. However, if the accessing party does not trust that key or issuer, the certificate does not establish an accepted identity. Cryptographic validity and trust decisions are two distinct evaluation layers.

## 2. Certificate Chains and Certification Paths

An end-entity certificate, such as a server or user certificate, is typically issued by an intermediate CA. The intermediate CA certificate is in turn signed by a higher-level CA, until the path terminates at a trust anchor configured as trusted by the relying party.

A simple path can be visualized as follows:

```text
Trust anchor: Configured trusted Root CA
                 |
                 | signs intermediate CA certificate
                 v
Intermediate CA
                 |
                 | signs subject certificate
                 v
End-entity certificate
                 |
                 | verifies identity and intended usage
                 v
Accept or reject per policy
```

In a typical path:

1. The end-entity certificate contains the public key and identifying information of the subject requiring verification.
2. The intermediate CA certificate confirms the public key of the CA that signed the end-entity certificate.
3. Higher-level CA certificates may confirm subsequent intermediate CAs.
4. The path terminates at a trust anchor that the relying party has previously trusted.

The path does not necessarily have to include a self-signed root certificate. A trust anchor is a trusted input to the verification process, typically represented by a root CA certificate or corresponding key and identity information. The fact that a self-signed certificate is valid does not automatically turn it into a trust anchor. Trust points must be established through a separate administrative channel or trusted distribution workflow.

The `Issuer` name of a certificate is typically matched against the `Subject` name of the issuing certificate, but two matching names do not prove a valid signature or a trusted issuance relationship. The relying party must also verify the signature using the appropriate public key and check CA constraints.

## 3. Path Building and Path Validation

Two tasks are typically performed together but must be distinguished:

- **Path building:** finding issuing certificates that can link the end-entity certificate to a known trust anchor. Certificate sources may include certificates sent alongside, a local certificate store, or permitted distribution sources.
- **Path validation:** checking whether the selected path complies with cryptographic requirements and certificate policies.

A system may discover multiple candidate paths, such as when an intermediate CA is cross-signed by multiple root CAs. One path may terminate at an accepted trust anchor, while another terminates at a root not configured as trusted. Therefore, finding a chain of certificates linked by names does not mean every path will be accepted.

If no suitable issuing certificate can be found, a path to a trust anchor cannot be completed per policy. If a path is found but one certificate violates a constraint, that path remains invalid. The relying party may try another candidate path if policy and available data permit.

## 4. Key Conditions When Validating a Path

Validation goes beyond verifying each certificate's signature. Common conditions include:

### Signatures and Issuance Relationships

- The signature of each certificate in the path must verify with the corresponding issuer's public key.
- The `Issuer`/`Subject` relationship must align with the constructed path.
- Issuing CA certificates must satisfy CA conditions, including `Basic Constraints` with `CA:TRUE` when applicable.
- If Key Usage is applied to a CA certificate, the key must include `keyCertSign` to verify subordinate certificate signatures.

### Validity Period and Evaluation Time

Certificates carry `Not Before` and `Not After` timestamps. The relying party must evaluate validity at the time defined for the transaction or policy. A certificate that has not yet reached its start time or has expired must not be accepted for that time, even if the signature still verifies mathematically.

### CA and Path Constraints

- `Basic Constraints` specifies whether a certificate may act as a CA.
- `pathLenConstraint` can limit the number of intermediate CAs allowed beneath a CA in the path.
- `Name Constraints` can limit the namespaces for which a CA is permitted to issue certificates.
- Certificate policy constraints can restrict which policies are accepted in the path.

These constraints limit the scope of CA authority. A certificate with a valid signature that violates path length or namespace constraints must still be rejected.

### Intended Usage and Subject Identity

The end-entity certificate must match the requested purpose. The relying party may need to check `Key Usage`, `Extended Key Usage`, server hostname or subject identity, and other attributes per the certificate profile. For example, a certificate issued for server authentication must match the target server hostname and have an appropriate usage purpose. A valid CA path cannot compensate for a server hostname mismatch.

### Revocation and Algorithm Policy

Certificates can be revoked prior to their expiration date. The relying party must apply a revocation status checking policy, such as using CRL or OCSP if supported by the system. How to handle unreachable revocation information (fail-open vs. fail-closed, or unknown status) must be explicitly defined according to risk level.

Signature algorithms, hash functions, and key lengths must also meet current security policies. A signature may be mathematically valid yet use an algorithm deprecated by the relying party's policy.

## 5. Trust Anchor: Starting Point of a Trust Decision

A trust anchor is a trusted input configured by the relying party prior to path validation. In many systems, a trust anchor is a root CA certificate installed or distributed via a trusted administrative workflow. It may include a name and public key accepted as a trust point.

A trust anchor should not be equated with a self-signed root certificate:

- A self-signed root certificate only proves its signature can be verified using the public key inside that same certificate.
- A trust anchor is trusted because the relying party established trust in it through configuration, governance, or an appropriate distribution channel.
- A root certificate may be used to represent a trust anchor, but trust does not arise solely from the certificate being self-signed.

Managing trust anchors is a critical security decision. Adding a new root CA to the trust store can expand the set of subjects the system accepts. Removing or replacing a trust anchor can disrupt previously accepted paths. Therefore, trust store changes require control, origin review, and a rollout plan.

## 6. Trust Decisions Depend on Context

A certification path may be valid under one policy yet unacceptable in another context. The relying party must clearly determine:

- Which trust anchors are permitted for this system or administrative domain?
- For what purpose is the certificate being checked: server authentication, client authentication, code signing, or another purpose?
- Which identity is expected, and which field in the certificate must be matched against?
- Which timestamp is used to evaluate validity?
- Which revocation, algorithm, key-length, and CA constraint policies apply?
- When information is missing or status is undetermined, how must the system behave?

For example, a server certificate may be signed by the organization's trusted root CA and have a valid path. However, if the certificate is issued only for `api.internal.example` while the caller connects to `billing.internal.example`, the identity mismatches and the connection must be rejected. Similarly, a code-signing certificate with a valid path is not accepted as a server authentication certificate because its intended usage is inappropriate.

A trust decision is therefore not an absolute property residing solely inside a certificate. It is the outcome of evaluating the certificate, path, trust anchor, intended usage, and relying party policy at a specific point in time.

## 7. Example Analysis of a Certificate Chain

Suppose a service needs to verify a server certificate named `catalog.example`. The service receives the end-entity certificate along with two intermediate CA certificates. The service's trust store contains the root CA `Example Root CA`.

| Component | Assumed Content | What Must Be Checked |
| --- | --- | --- |
| End-entity certificate | Subject/SAN contains `catalog.example`; EKU has `serverAuth` | Signature, server hostname, validity period, KU/EKU, revocation status, and proof of private key control in protocol |
| Intermediate CA 1 | Issues end-entity certificate | Signature by CA key; `CA:TRUE`; `keyCertSign`; validity period and constraints |
| Intermediate CA 2 | Issues certificate for Intermediate CA 1 | Signature, CA conditions, path length limits, and namespaces |
| Trust anchor | `Example Root CA` configured as trusted | Configuration origin, public key, and applicable trust policy |

If all signatures are valid, certificates are within validity, CA constraints match, revocation status satisfies policy, the name `catalog.example` matches, and the `serverAuth` purpose is accepted, the system may accept the certificate for the server authentication session.

Changing a single condition can change the decision:

- If the root CA is not in the trust store, the path does not terminate at an accepted trust anchor.
- If an intermediate CA lacks `CA:TRUE` or is not permitted to sign subordinate certificates per KU, the path fails issuance requirements.
- If the end-entity certificate is expired or revoked per policy, do not accept the certificate.
- If SAN does not contain the requested server hostname, do not accept that server identity.
- If EKU is unsuitable for server authentication, do not use the certificate for this purpose.

## 8. Trust Decision Workflow

A general workflow can be organized into the following steps:

1. **Identify requirements:** collect the certificate to check, expected identity, intended usage, and evaluation time.
2. **Build path:** locate issuing certificates and chain the path to a configured trust anchor.
3. **Verify signatures:** verify the signature on each certificate using the corresponding issuer's public key.
4. **Verify constraints:** evaluate Basic Constraints, Key Usage, path length, Name Constraints, certificate policies, and critical extensions.
5. **Verify validity:** check validity periods, revocation status, and algorithms against policy.
6. **Verify end-entity certificate:** verify identity, intended usage, and protocol- or business-specific conditions.
7. **Make decision:** accept only when all mandatory conditions pass; otherwise, reject or return an undetermined status per defined policy.
8. **Log result:** record sufficient acceptance or rejection reasons for auditing while avoiding logging secrets.

In practice, verification libraries and services may combine path building and validation in a single operation. Regardless of implementation, the system still requires clear trust anchor, intended usage, and policy configuration.

## 9. Common Mistakes

| Misconception or Mishandling | Why It Is Wrong |
| --- | --- |
| A valid certificate signature means the certificate is trustworthy | The key used to verify the signature may not belong to an accepted trust anchor. |
| Self-signed root certificates are always trustworthy | Self-signing does not prove trusted origin; trust anchors must be established separately. |
| Only the end-entity certificate needs checking | Intermediate CA certificates and the entire path must also satisfy constraints. |
| Issuer name matching Subject is enough | Signatures, CA conditions, and a path to a trust anchor must be verified. |
| A valid path means the certificate works for any purpose | Intended usage, identity, and relying party policy must still be verified. |
| An unexpired certificate cannot be rejected | A certificate can be revoked or violate constraints, algorithms, and policies. |
| Unreachable revocation info means the certificate is valid | The system must apply an explicit policy for unknown status; risks must not be silently ignored. |
| There is only a single certificate path | Cross-signing and multiple CAs can yield different candidate paths with different trust outcomes. |

## 10. Recommended Test Cases

| Case | Expected Outcome to Confirm |
| --- | --- |
| Valid signatures and path terminates at configured trust anchor | Can proceed to evaluate other conditions |
| Valid signatures but root CA is untrusted | Reject per trust policy |
| Issuing certificate has invalid signature | Reject path |
| Intermediate CA fails Basic Constraints or Key Usage | Reject path |
| Exceeds `pathLenConstraint` or violates Name Constraints | Reject path |
| Certificate expired or not yet valid at evaluation time | Reject |
| Certificate revoked | Handle per revocation policy; normally reject |
| Revocation status unreachable | Return or handle undetermined status per policy; do not assume valid |
| Server hostname does not match SAN | Reject server identity authentication |
| EKU or KU inappropriate for purpose | Reject using certificate for that purpose |
| Certificate has multiple candidate paths | Accept only a path meeting trust anchor and full policy |
| Signature algorithm no longer permitted by policy | Reject even if signature verifies mathematically |

Testing should vary one condition at a time to identify why a decision changes. Also test both valid paths and near-valid paths that violate a single constraint, such as same signature but different trust anchor, same CA but different intended usage, or same identity but different validity period.

## Takeaways

- A valid signature only confirms the signature verifies with the corresponding public key; it does not create trust on its own.
- A certification path links the end-entity certificate to a trust anchor configured as trusted by the relying party.
- Trust anchors are established via governance or trusted distribution channels; a self-signed certificate does not automatically become a trust point.
- Path validation must verify signatures, CA conditions, validity periods, constraints, intended usage, identity, revocation, and algorithm policies.
- Trust decisions depend on the trust anchor, purpose, and policy of the relying party.

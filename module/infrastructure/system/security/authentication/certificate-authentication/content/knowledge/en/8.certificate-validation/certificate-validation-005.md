# Checking Intended Usage and Cryptographic Algorithm Policies

A certificate may have a valid signature and sit within a trusted chain yet still be unsuitable for the current connection. The verifier must check whether the certificate is permitted for the **purpose being performed**, and whether its cryptographic algorithms and parameters satisfy security policy. If either group of checks is skipped, the system may accept a certificate with a legitimate issuing source but the wrong role or weak cryptography.

This lesson focuses on checking intended usage and cryptographic algorithm policies in digital certificate authentication. The content applies to users, devices, servers, and services; it is independent of programming language, operating system, and deployment platform.

After this lesson, you can:

- Distinguish certificate purpose from identity and trust chain.
- Evaluate Key Usage (KU), Extended Key Usage (EKU), and related constraints.
- Check certificate signature algorithms, public key algorithms, and key parameters.
- Apply algorithm policies by role, risk level, and transition phase.
- Handle non-conforming certificates consistently and auditably.

## 1. Why Must Purpose and Algorithms Be Checked?

Certificate verification does not merely answer "who issued this certificate?"—it must also answer "is this certificate permitted for use in the current situation?" and "are the cryptographic mechanisms protecting it strong enough?".

Consider two examples:

- A certificate has a valid CA chain but was issued solely for code signing. If a service uses it for TLS server authentication, the certificate does not match the connection purpose.
- A certificate has the right EKU for server authentication but is signed with an algorithm or key deprecated by current policy. The certificate is still unacceptable merely because the intended usage matches.

Therefore, verification must combine at least the following groups of checks:

1. **Trust and integrity:** valid certificate path, certificate signatures verified.
2. **Identity:** Subject/SAN matches the entity expected by the verifier.
3. **Purpose and constraints:** KU, EKU, Basic Constraints, Name Constraints, and certificate policies permit current usage.
4. **Cryptographic quality:** algorithms, parameters, and key lengths satisfy applicable policy.
5. **Status and validity period:** the certificate is unexpired and unrevoked per policy.
6. **Proof of key control:** the subject proves authority to use the corresponding private key in the session when required by the protocol.

These check groups complement one another. No single attribute replaces the entire verification process.

## 2. Identify the Purpose Before Evaluating the Certificate

Before reading extensions, the verifier must clearly identify the context: authenticating a server, authenticating a client, verifying software signatures, protecting email, or verifying another role. The purpose must be determined from the policy and protocol in use, never inferred solely from Subject name or self-declared content from the presenting party.

| Context | Question to Answer |
|---|---|
| Server authentication | Is the certificate permitted to represent a server and does the target identifier match? |
| Client authentication | Is the certificate permitted to authenticate the calling user, device, or service? |
| Code/software signing | Does the certificate have code-signing purpose and does the issuance policy meet requirements? |
| Email protection | Does the certificate support the corresponding email signing or encryption purpose? |
| Issuing CA | Is the certificate permitted to sign other certificates or sign CRLs? |
| Status service | Is the certificate permitted to sign certificate status responses per its assigned role? |

A subject may hold multiple roles, but one certificate should not be issued with every purpose solely for convenience. When roles carry different risks or lifecycles, separating certificates and keys by purpose helps limit impact if a key is compromised.

## 3. Key Usage: Which Operations Is the Key Permitted to Perform?

Key Usage is an X.509 extension specifying the cryptographic operations permitted for the public key in the certificate. The verifier must check whether KU is compatible with the key type, protocol, and operation being performed.

Common KU bits:

| Key Usage | General Meaning |
|---|---|
| `digitalSignature` | The key may be used to create digital signatures |
| `contentCommitment` | Supports signatures with content-commitment intent per applicable policy |
| `keyEncipherment` | Uses the key to encrypt another key in an appropriate mechanism |
| `dataEncipherment` | Uses the key to encrypt data directly; uncommon in many modern designs |
| `keyAgreement` | Uses the key in a key agreement mechanism |
| `keyCertSign` | Uses the key to sign CA certificates |
| `cRLSign` | Uses the key to sign certificate revocation lists |
| `encipherOnly` / `decipherOnly` | Restricts certain uses in key agreement mechanisms per applicable rules |

Not every key or protocol requires the same set of KU bits. A modern handshake mechanism may use digital signatures and ephemeral key agreement, whereas an older mechanism may have different requirements. Therefore, do not copy a fixed KU set onto every server certificate.

### Checking KU in Real Contexts

The verifier must:

- Identify the cryptographic operation required by the protocol.
- Check whether the certificate has KU and which bits are set.
- Cross-check KU against the algorithm and key type.
- Reject if KU is present but does not permit the required operation.
- Never infer certificate-signing authority merely because the key supports general digital signatures; `keyCertSign` is a separate privilege for the CA role.

In X.509, KU is an extension that may be marked critical. If the verifier does not understand a critical extension, it must handle it according to verification rules and must not ignore an unrecognized restriction.

## 4. Extended Key Usage: Which Purpose Was the Certificate Issued For?

Extended Key Usage specifies the purposes the certificate is intended to support. EKU typically contains one or more Object Identifiers (OIDs). A certificate may permit a single purpose or a defined set of purposes.

Common EKUs:

| EKU | General Purpose |
|---|---|
| `serverAuth` | Server authentication |
| `clientAuth` | Client authentication |
| `codeSigning` | Code or software signing |
| `emailProtection` | Email protection, including appropriate signing or encryption purposes |
| `timeStamping` | Signing timestamping responses |
| `OCSPSigning` | Signing OCSP responses per granted role |
| `anyExtendedKeyUsage` | OID expressing a general extended purpose per applicable rules; should not be used as a way to bypass policy |

The list above is not exhaustive. Some organizations may use private EKUs, but the OID's meaning must be defined and the relying party must know how to handle it.

### EKU Must Match Session Purpose

If the verifier is authenticating a server, the certificate must permit server authentication under policy. A certificate solely for code signing does not become a server certificate just because it has a valid CA chain. Likewise, a `clientAuth` certificate is not implicitly suitable for authenticating a server at the other end of a connection.

If EKU is absent, handling depends on PKI rules and the verifier's policy. Under common X.509 interpretation, the absence of EKU may mean the certificate is not purpose-restricted by this extension. However, applications or internal policies may require a specific EKU. The verifier must enforce published rules, rather than arbitrarily interpreting absence as "everything allowed" or "nothing allowed" in all situations.

### Avoid Issuing Overly Broad EKUs

CAs should not issue `serverAuth`, `clientAuth`, `codeSigning`, and other purposes simultaneously just so one certificate works everywhere. Broad EKUs increase the number of contexts where the certificate can be accepted and can cause a single compromised key to have wider impact.

If a workload truly needs multiple roles, evaluate splitting certificates or creating dedicated profiles with corresponding justification and controls. Purposes must be approved prior to issuance, not expanded merely because the requester included OIDs in the CSR.

## 5. KU and EKU Must Be Consistent

KU and EKU answer two different questions that must remain compatible:

- KU specifies the cryptographic operations the key is permitted to perform.
- EKU specifies the purposes the certificate is intended to serve.

For example, a certificate with EKU `serverAuth` whose KU does not allow the protocol's required signature operation may be unusable. Conversely, a certificate with KU `digitalSignature` does not mean it is permitted for all signing or authentication purposes.

| Case | Evaluation |
|---|---|
| EKU matches, KU does not match | Reject because the required cryptographic operation is not permitted |
| KU matches, EKU does not match | Reject because the session purpose is not permitted by the certificate |
| Both KU and EKU match | Continue checks for identity, chain, algorithm, status, and key proof |
| EKU or KU absent | Apply standard rules and published policy exactly; do not guess |
| CA certificate lacks CA signing privilege | Do not accept it as an issuing CA |

KU and EKU bits must be evaluated against the actual protocol, key algorithm, and certificate profile. A sample table cannot replace determining the technical requirements of the usage context.

## 6. Basic Constraints, Name Constraints, and Certificate Policies

Besides KU and EKU, other extensions can restrict how a certificate is used or the scope of identities a CA is allowed to issue.

### Basic Constraints

Basic Constraints determines whether a certificate represents a CA and may contain a CA path depth limit. The verifier must check:

- Does the intermediate CA certificate have `CA=TRUE` as required?
- Does the end-entity certificate carry a CA attribute in violation of policy?
- Is the path length limit respected?
- Does KU include `keyCertSign` when the certificate is used to sign other certificates?

Do not accept an end-entity certificate as a CA simply because its signature is valid. The CA role must be permitted by Basic Constraints, KU, and the trust path.

### Name Constraints

Name Constraints restricts the namespaces for which an intermediate CA is permitted to issue certificates. For example, a CA may only issue certificates for names within a defined domain or namespace. The verifier must check whether the subject certificate's SAN lies within the permitted scope.

Name Constraints does not replace verifying identifier ownership during issuance. It is an additional restriction along the certificate path.

### Certificate Policies

Certificate Policies may indicate the policies or assurance levels bound to a certificate. The verifier should rely on a policy OID only when it understands its meaning, scope, and corresponding acceptance rules. The mere presence of an OID does not by itself prove that all issuance procedures were performed properly; governance and auditing on the CA side are required.

## 7. Cryptographic Algorithm Policy

Algorithm policy defines the minimum acceptable algorithms, parameters, and strength in a system. Policy must examine at least two separate parts of a certificate:

1. **Certificate signature algorithm:** the algorithm the CA used to sign the certificate.
2. **Subject public key algorithm:** the key type and parameters contained in the certificate, such as algorithm, key size, or curve.

These two parts may use different algorithms. A certificate may contain a public key of one type while being signed by the CA with another algorithm. The verifier must check both against policy.

### Policy Factors

- Is the algorithm accepted by current standards and policies?
- Do key length or parameters meet the minimum security level?
- Is the hash function used in the signature still accepted?
- Does the signature use safe modes or parameters per the algorithm's rules?
- Is the algorithm restricted due to vulnerabilities, operational risks, or compliance requirements?
- Are there compatibility requirements with current relying parties or protocols?

Do not evaluate an algorithm solely by its name. Security also depends on parameters, usage, implementation, attack resistance, and time of evaluation.

## 8. Signature and Public Key Algorithms in Certificates

### Certificate Signature Algorithm

The CA's signature protects the certificate contents. The verifier must verify that the declared signature algorithm is on the allowed list and complies with current policy. Algorithms or hashes deemed weak or deprecated by policy must be rejected, even if the signature can be computed and verified technically.

Selection must pay attention to:

- Signature algorithm and paired hash function.
- Signature parameters, such as encoding or padding if required by the algorithm.
- Consistent verification across parties.
- Support status and sunset dates for legacy algorithms.

### Subject Key Algorithm and Parameters

The verifier must evaluate the public key inside the certificate:

- Is the algorithm type accepted for the current purpose?
- Are key size or parameters strong enough?
- Are the curve, group, or domain parameters on the allowed list?
- Is the key compatible with Key Usage and the protocol?
- Are there restrictions on keys used for signing, authentication, or key agreement?

A key strong enough for one operation is not necessarily accepted for all operations. Policy may allow a key type for authentication while prohibiting its use for signing certificates or long-term data protection.

### Avoid Mixing Up Algorithm Layers

Do not check only the subject's key algorithm while ignoring the algorithm the CA used to sign the certificate. Nor check only the CA signature while ignoring the subject's public key. Both participate in the cryptographic assurance chain and must be evaluated independently.

## 9. Designing Allowed and Prohibited Algorithm Lists

Algorithm policies should be managed as controlled lists with owners and review schedules. They can be categorized into:

- **Allowed:** algorithms and parameters meeting current requirements.
- **Conditionally allowed:** used only in specific contexts, systems, or defined transition periods.
- **Deprecated for new issuance:** no new certificates issued with that algorithm, though a handling plan for existing certificates may be needed.
- **Prohibited:** not accepted for verification or use under policy.

The list must explicitly state the algorithm, parameters, purpose, and effective date. Avoid vague generic lists such as "use strong algorithms only."

### Example Policy Categorization

| Group | Governance Rule | Verification Action |
|---|---|---|
| Compliant algorithms/keys | Listed in current profile | Accept if all other checks pass |
| Algorithms still used in legacy systems | Has transition deadline and risk owner | Accept only within approved exception scope |
| Algorithms barred from new issuance | Block new certificate issuance | Plan replacement of existing certificates |
| Algorithms prohibited due to severe risk | No routine exceptions | Reject verification or use |

Decisions must be based on standards and cryptographic guidance accepted by the organization, not personal preference or an unreviewed default configuration.

## 10. Handling Legacy Certificates and Algorithm Transitions

Algorithm policy changes can affect already-issued certificates and systems that cannot upgrade immediately. Therefore, a clear transition plan is necessary.

A sound plan may include:

1. Inventory certificates in use, signature algorithms, key types, parameters, and purposes.
2. Classify by risk level, remaining lifetime, and service criticality.
3. Establish cutoff dates for new issuance and cutoff dates for accepting legacy algorithms.
4. Generate new keys and certificates per the accepted profile.
5. Update relying parties and verify compatibility.
6. Revoke or decommission old certificates as planned.
7. Track exceptions and close exceptions once systems have transitioned.

Do not let algorithm exceptions persist indefinitely. Each exception requires justification, scope, risk owner, compensating controls, expiration date, and remediation plan.

## 11. Evaluating by Usage Context

The same certificate may be evaluated in different contexts. The verifier must know the role being checked and apply the right policy.

### Example 1: Server Certificate

An application connects to a server. The verifier checks server identity, EKU for server purpose, KU matching the protocol's cryptographic operation, CA signature algorithm, and subject public key. A certificate intended solely for `clientAuth` is unsuitable for server authentication if policy requires `serverAuth`.

### Example 2: Client Certificate

A device or service presents a certificate to authenticate to a receiving system. The verifier must check EKU for client purpose, matching KU, subject identity, and algorithm policy. Being signed by an internal CA does not automatically grant access; the identity must still be mapped to a principal and authorized.

### Example 3: CA Certificate

An intermediate certificate is used to verify signatures of other certificates. The verifier must check Basic Constraints, KU with `keyCertSign`, path length limits, and Name Constraints if present. An end-entity certificate cannot be elevated to a CA merely because its key supports digital signatures.

### Example 4: Code-Signing Certificate

Software is verified by signature. The verifier must check code-signing purpose, trust chain, signature algorithm, certificate status, and additional policies. EKU `serverAuth` does not substitute for code-signing EKU.

## 12. Handling Verification Failures

Check outcomes must be clear and consistent. Do not silently ignore EKU, KU, or algorithm warnings just to let a connection proceed.

Scenarios normally requiring rejection:

- EKU does not permit the purpose being performed.
- KU does not permit the cryptographic operation required by the protocol.
- An end-entity certificate carries CA attributes or a CA certificate lacks required constraints.
- Signature or public key algorithm is on the prohibited list.
- Key size or parameters fail minimum thresholds.
- A critical extension is unrecognized or cannot be processed per rules.
- Mandatory certificate policy is not satisfied.

If the system must support legacy compatibility, exceptions must be approved and bounded. Rejection reason codes, relevant certificates, applied policy, and timestamps can be logged, without logging secrets or private keys.

### Fail Closed and Controlled Exceptions

For authentication protecting sensitive resources, when it cannot be determined whether a purpose or algorithm is permitted, the safe behavior is usually to reject the connection. If policy allows exceptions, each exception must have an expiration, scope, accountable owner, and compensating controls. Do not turn compatibility mode into a default verification bypass.

## 13. Purpose and Algorithm Verification Checklist

### Purpose and Extensions

- [ ] Certificate role in the current session is identified.
- [ ] EKU permits the exact intended usage.
- [ ] KU is compatible with cryptographic operation and key type.
- [ ] Basic Constraints accurately identifies CA or end-entity role.
- [ ] Name Constraints and Certificate Policies are checked when applicable.
- [ ] All critical extensions are handled according to verification rules.

### Algorithm Policy

- [ ] Certificate signature algorithm is permitted.
- [ ] Subject public key algorithm is permitted.
- [ ] Key size, curve, group, and parameters meet thresholds.
- [ ] Hash functions and signature parameters are not in prohibited groups.
- [ ] Algorithm policy has a version, owner, and effective date.
- [ ] Exceptions have justification, scope, expiration, and transition plan.

### Verification Results

- [ ] Certificate identity matches the expected subject.
- [ ] Certificate path and revocation status are verified.
- [ ] Subject proves control of private key per protocol when needed.
- [ ] Verification failure results in rejection or a controlled exception.
- [ ] Logs record reasons and applied policies without leaking secrets.

## 14. Self-Assessment Scenarios

**Scenario 1: A certificate has EKU `codeSigning`, but is presented in a connection requiring server authentication.** Can it be accepted because a trusted CA signed it?

No. A valid CA signature does not alter certificate purpose. The verifier must verify that EKU fits the server role per policy.

**Scenario 2: A certificate has EKU `serverAuth`, but KU does not permit the signature operation requested by the protocol.** Can KU be ignored?

No. KU and EKU must be compatible. The certificate must satisfy both purpose and cryptographic operation.

**Scenario 3: The CA signature algorithm is accepted, but the subject's public key is too weak under current policy.** Does the certificate pass?

No. Both the certificate signature algorithm and the subject's key algorithm/parameters must be checked independently.

**Scenario 4: An intermediate certificate has a valid signature, yet is not permitted to sign other certificates per Basic Constraints or KU.** Can it be used to build a path?

No. CA role and certificate-signing privilege must be confirmed in the path. A valid signature does not grant CA authority.

**Scenario 5: A legacy system only supports an algorithm deprecated from the new-issuance policy.** Should a permanent exception be kept to avoid disruption?

No. If a temporary exception is necessary, restrict its scope, document the risk owner, compensating controls, expiration date, and transition plan.

## 15. Conclusion

Checking intended usage and cryptographic algorithm policies is an essential part of certificate verification. KU defines permitted cryptographic operations, EKU defines certificate purposes, while Basic Constraints, Name Constraints, and Certificate Policies impose further limits on roles and trust scopes. The verifier must evaluate these attributes within the real connection context.

Algorithm policy must check both the CA signature on the certificate and the algorithm and parameters of the subject's public key. Combining purpose, constraint, cryptographic strength, identity, and certificate status checks reduces the risk of accepting certificates in the wrong role or relying on insecure algorithms. Compatibility exceptions must be bounded and have clear retirement plans.

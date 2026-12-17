# Basic Constraints and Certification Path Length Limits

## Objectives

In a Public Key Infrastructure (PKI), a digital certificate carries more than a public key and an identity. It also describes the subject's role within the trust chain. One certificate may represent an end-entity server or device; another may represent an intermediate CA. If a verifier fails to distinguish these two roles, an end-entity certificate could be misused as a CA certificate, or an intermediate CA could be accepted to create a certificate chain deeper than intended.

The **Basic Constraints** extension in an X.509 certificate specifies whether the certificate represents a CA and, if so, limits the number of intermediate CAs allowed beneath it in a certification path. This limit is called the **path length constraint** or **pathLenConstraint**.

This lesson falls within the scope of `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`: understanding certificate-based authentication and related factors. It presents general security principles independent of programming language or deployment platform. After this lesson, you will be able to:

- Explain the two fields **cA** and **pathLenConstraint** in Basic Constraints.
- Distinguish a CA certificate from an end-entity certificate.
- Count the number of intermediate CAs in a certification path accurately.
- Understand why self-issued certificates have special counting rules.
- Distinguish Basic Constraints from Key Usage and other chain-validation conditions.
- Evaluate hierarchical CA structures and detect path length misconfigurations.

## 1. Role of Basic Constraints

A certification path links the certificate of the subject to be authenticated to a trust anchor accepted by the verifier. In a common hierarchy, a root CA signs certificates for intermediate CAs, and intermediate CAs sign certificates for servers, devices, or users.

Not every certificate signed by a CA permits the subject to sign further certificates. Certificates for web servers, users, or typical devices are end-entity certificates. A CA certificate is issued to an entity authorized to issue or validate other certificates under PKI policy.

Basic Constraints helps the verifier separate these two roles:

- **cA = TRUE**: the certificate is identified as a CA certificate; the subject's public key may be used to verify signatures on other certificates, provided other relevant conditions also permit it.
- **cA = FALSE** or default FALSE: the certificate is not identified as a CA certificate.
- **pathLenConstraint**: limits the maximum number of non-self-issued intermediate CA certificates allowed below this certificate in a valid path.

Basic Constraints is one part of path validation. It does not independently prove the identity of the key holder, does not grant application access rights, and does not replace checking signatures, validity periods, usage purposes, or revocation status.

### Location in the Certificate Structure

In X.509, Basic Constraints is a certificate extension. In terms of ASN.1 structure, the extension content has the high-level form:

~~~text
BasicConstraints ::= SEQUENCE {
    cA                  BOOLEAN DEFAULT FALSE,
    pathLenConstraint   INTEGER (0..MAX) OPTIONAL
}
~~~

The two components have distinct meanings:

- **cA** identifies the CA role of the certificate.
- **pathLenConstraint** limits the depth of intermediate CAs beneath that certificate in a path.

**pathLenConstraint** must only appear when **cA** is TRUE. If `pathLenConstraint` is omitted, this extension imposes no path-length limit for that CA; other policy restrictions and limits in other path certificates still apply.

### Extension Criticality

Under the RFC 5280 PKIX profile, CA certificates must include Basic Constraints and mark this extension critical. This requires verifiers to process the CA restriction rather than silently ignoring it. If a verifier does not understand a critical extension, the certificate cannot be accepted under critical extension processing rules.

For end-entity certificates, Basic Constraints may be expressed with **cA = FALSE** or omitted according to the applicable issuance profile. System policy and certificate profiles must stay consistent on representation. The absence of Basic Constraints on an end-entity certificate must never be interpreted as permission to issue certificates.

## 2. Distinguishing a CA from an End Entity

Consider a simple chain:

~~~mermaid
flowchart TD
    Root["Root CA<br/>cA = TRUE"]
    Intermediate["Intermediate CA<br/>cA = TRUE"]
    Server["Server Certificate<br/>cA = FALSE"]
    Root -->|"signs certificate"| Intermediate
    Intermediate -->|"signs certificate"| Server
~~~

The Root CA and Intermediate CA are CAs along the path. The server certificate is the final target of the path and is not treated as an intermediate CA.

A certificate with **cA = TRUE** must still meet other conditions to serve as a CA in a path. For example, if the Key Usage extension is used, the **keyCertSign** bit must be permitted for the public key to verify signatures on other certificates. Basic Constraints and Key Usage complement each other:

| Component | Question Answered |
|---|---|
| Basic Constraints cA | Does the subject hold a CA role in the certification path? |
| Basic Constraints pathLenConstraint | At most how many non-self-issued intermediate CAs may appear below this certificate? |
| Key Usage keyCertSign | Is the key permitted to verify signatures on other certificates? |
| Extended Key Usage | Which intended purposes is the certificate restricted to? |

If Key Usage is present but does not allow **keyCertSign**, the key must not be used to verify certificate signatures, even if Basic Constraints states **cA = TRUE**. Conversely, having **keyCertSign** does not replace the Basic Constraints requirement identifying the certificate as a CA. CA profiles typically configure both extensions consistently and mark them critical according to their respective rules.

You should not infer that **cA = TRUE** means the subject is allowed to sign all types of data or is trusted across every system. It only defines the CA role within certificate validation; actual issuance authority still depends on CA policy, private key management, trust chains, and recipient policies.

## 3. Understanding pathLenConstraint Accurately

**pathLenConstraint** is a non-negative integer. It specifies the maximum number of **non-self-issued** intermediate CA certificates that may appear beneath the certificate carrying that constraint in a valid certification path.

There are three key points when counting:

1. Count intermediate CA certificates located beneath the CA under consideration.
2. Do not count the final target certificate (typically a server, user, or device certificate).
3. Do not count self-issued intermediate CA certificates under path length constraint rules.

This value is not the total number of certificates a CA can issue across the entire system. Nor is it the total number of certificates in the chain, does not count the certificate under consideration itself, and does not limit how many end-entity certificates the CA can issue.

### Meaning of Common Values

| Value | Meaning |
|---|---|
| **pathLenConstraint = 0** | No non-self-issued intermediate CA is allowed beneath it in the path; end-entity certificates may still be issued directly or through an eligible path |
| **pathLenConstraint = 1** | Permits at most one non-self-issued intermediate CA beneath it |
| **pathLenConstraint = 2** | Permits at most two non-self-issued intermediate CAs beneath it |
| No pathLenConstraint | The extension imposes no path length limit at this CA; other constraints still apply |

The diagrams below assume the CA at the top of the path is a CA certificate processed as part of the path being validated. In PKIX, a trust anchor is typically supplied separately and is not necessarily a certificate within the path. If a root certificate is used strictly as an out-of-path trust anchor, do not assume that `pathLenConstraint` inside the root certificate will be enforced by the validator; limits must be expressed and enforced in trust anchor policy or on intermediate CAs.

For example, a CA with **pathLenConstraint = 0** can still sign certificates for servers or end devices. A value of 0 does not mean the CA cannot issue certificates. It means the path from this CA to the target certificate cannot pass through any additional non-self-issued intermediate CA.

### Example 1: Path Length Equal to 0

~~~mermaid
flowchart TD
    Root["Root CA<br/>pathLen = 0"]
    Leaf["Server Certificate<br/>cA = FALSE"]
    Root -->|"signs directly"| Leaf
~~~

The path above has no intermediate CA between the Root CA and the server certificate. Therefore, the counted number of intermediate CAs is 0, which does not exceed the limit of 0.

If an intermediate CA is added:

~~~mermaid
flowchart TD
    Root["Root CA<br/>pathLen = 0"]
    SubCA["Intermediate CA<br/>cA = TRUE"]
    Leaf["Server Certificate<br/>cA = FALSE"]
    Root --> SubCA
    SubCA --> Leaf
~~~

This path has one non-self-issued intermediate CA below the Root CA. The Root CA's limit of 0 is exceeded, so the path is invalid under Basic Constraints.

### Example 2: Path Length Equal to 1

~~~mermaid
flowchart TD
    Root["Root CA<br/>pathLen = 1"]
    Intermediate["Intermediate CA<br/>pathLen = 0"]
    Leaf["Server Certificate<br/>cA = FALSE"]
    Root --> Intermediate
    Intermediate --> Leaf
~~~

Evaluating each CA:

- From the Root CA down to the target certificate, there is one non-self-issued intermediate CA: the Intermediate CA. The count is 1, matching the Root CA's limit.
- From the Intermediate CA down to the target certificate, there are no other intermediate CAs. The count is 0, matching the Intermediate CA's limit.

This path satisfies the two illustrated path length limits.

### Example 3: Path with Two Intermediate CA Tiers

~~~mermaid
flowchart TD
    Root["Root CA<br/>pathLen = 2"]
    Regional["Regional CA<br/>pathLen = 1"]
    Department["Department CA<br/>pathLen = 0"]
    Leaf["Server Certificate<br/>cA = FALSE"]
    Root --> Regional
    Regional --> Department
    Department --> Leaf
~~~

- The Root CA has two non-self-issued intermediate CAs below it: Regional CA and Department CA. The limit is 2.
- The Regional CA has one intermediate CA below it: Department CA. The limit is 1.
- The Department CA has zero intermediate CAs below it. The limit is 0.

The path satisfies all constraints. If the Root CA instead set **pathLenConstraint = 1**, this path would be rejected because there are two non-self-issued intermediate CAs below the Root CA.

### Limits Are Checked Per Path

A CA can issue multiple certificates to multiple direct subordinate CAs. **pathLenConstraint = 1** does not mean the CA can only create one subordinate CA certificate in its entire lifetime. It means every valid path passing through that CA cannot contain more than one non-self-issued intermediate CA beneath it.

For example, a Root CA may have multiple Regional CAs as direct children. Each path going through one Regional CA to an end-entity certificate still has only one intermediate CA below the Root CA. However, if one branch adds a Department CA beneath a Regional CA, that branch's path has two intermediate CAs and fails the Root CA's limit of 1.

## 4. Self-Issued and Self-Signed Are Not the Same

The counting rule of **pathLenConstraint** excludes self-issued intermediate CA certificates. Therefore, it is essential to understand this terminology accurately.

- **Self-issued:** the Subject name and Issuer name inside the certificate are identical.
- **Self-signed:** the certificate is signed with the private key corresponding to the public key inside that same certificate.

The two concepts frequently appear together in self-signed root CA certificates, yet they are not synonymous. A certificate whose Subject equals its Issuer can still be signed by another entity's key during a key rollover or key management procedure.

A self-issued certificate may appear in certain CA management scenarios, such as key rollover or preserving CA identity continuity. Under X.509 path length rules, self-issued intermediate CA certificates are not counted toward the constrained number of intermediate CAs.

Illustrative example:

~~~mermaid
flowchart TD
    Root["Root CA<br/>pathLen = 1"]
    Rollover["Self-issued CA Certificate<br/>Subject = Issuer"]
    SubCA["Non-self-issued Intermediate CA"]
    Leaf["End-Entity Certificate"]
    Root --> Rollover
    Rollover --> SubCA
    SubCA --> Leaf
~~~

When calculating the Root CA's limit, the self-issued certificate in the middle does not increment the count. The non-self-issued intermediate CA below it is still counted. Therefore, the count is 1.

Self-issued certificates must not be treated as an arbitrary way to bypass constraints. The certificate must still have a valid signature, an appropriate trust chain, valid usage purposes, and satisfy all other constraints. The verifier must distinguish Subject/Issuer and validate the path according to the exact algorithm rather than relying on names or a single field.

## 5. Basic Constraints Evaluated During Path Validation

Path building and path validation are two related but distinct tasks:

- **Path building:** finding a certificate chain that can link the target certificate to a configured trust anchor.
- **Path validation:** checking whether the selected chain satisfies cryptographic requirements, validity periods, usage purposes, Basic Constraints, Key Usage, policies, and other conditions.

A chain with valid signatures is not automatically a valid chain. For example, an intermediate CA certificate may be properly signed by a superior CA, yet if that certificate is not marked as a CA or the path length limit is exceeded, the path must still be rejected.

Validation typically evaluates conditions such as:

1. Each certificate signature is verified using the appropriate issuer's public key.
2. The chain links to a trust anchor accepted by the verifier.
3. Certificates are valid at the evaluation time under policy.
4. Basic Constraints permits intermediate certificates to act as CAs.
5. **pathLenConstraint** is not exceeded when counting intermediate CAs per the rules.
6. Key Usage and Extended Key Usage match the authentication purpose.
7. Critical extensions, certificate policies, and name constraints are handled properly.
8. Revocation status is checked according to applicable policy.

This is a high-level description. Specific path validation algorithms include additional steps and processing rules depending on the standard, version, and PKI profile.

### Note on Trust Anchors

A trust anchor is a point of trust configured or accepted by the verifier from a trusted source. In the PKIX path validation model, the trust anchor is an input to the validation process and is not necessarily processed like an ordinary certificate in the path.

Therefore, do not assume that a **pathLenConstraint** inside a self-signed root certificate will always be checked the same way across all environments. If you need to limit the number of CA tiers in a system, place appropriate constraints on intermediate CA certificates and configure trust anchor policy explicitly. Validator behavior should be tested in the actual operational environment.

## 6. Basic Constraints Combined with Key Usage and CA Policy

Basic Constraints determines the CA role and limits path depth. Key Usage determines which cryptographic operations are permitted for the key in the certificate. These two extensions must align with each other.

A CA certificate typically includes attributes such as:

| Attribute | Purpose |
|---|---|
| **BasicConstraints: cA = TRUE** | Identifies the certificate as a CA certificate |
| **pathLenConstraint** (if present) | Limits the number of non-self-issued intermediate CAs beneath |
| **KeyUsage: keyCertSign** | Permits the key to verify certificate signatures |
| **KeyUsage: cRLSign** (if needed) | Permits the key to verify certificate revocation list signatures |
| **ExtendedKeyUsage** (if used) | Restricts certificate purposes according to the applicable profile |

For example, a certificate with **cA = TRUE** and **pathLenConstraint = 0** still cannot be used to verify certificate signatures if Key Usage is present without allowing **keyCertSign**.

Conversely, a certificate with **keyCertSign** but **cA = FALSE** does not become a valid CA merely through Key Usage. The verifier must evaluate both extensions and apply PKI profile rules.

Additionally, the CA must enforce issuance policies. **pathLenConstraint** does not limit how many end-entity certificates the CA may issue, does not specify which identities may receive certificates, and does not replace CA operational controls. Constraints on names, certificate policies, algorithms, intended uses, and revocation status can further narrow the trust scope.

## 7. Common Misunderstandings

**"pathLenConstraint = 0 means the CA cannot sign certificates."** Incorrect. The CA can still issue end-entity certificates. A value of 0 only disallows any non-self-issued intermediate CA beneath it in the path.

**"pathLenConstraint = 1 means the CA can only issue one CA certificate."** Incorrect. It limits the number of intermediate CA tiers per path, not the number of branches or total certificates issued.

**"Count every certificate below the CA."** Incorrect. The final target certificate is not counted as an intermediate CA; self-issued intermediate CA certificates are also excluded under path length rules.

**"No pathLenConstraint means the path has no limits."** Incorrect. It only means this extension does not impose a path length limit at that certificate. Other constraints still apply.

**"cA = TRUE is sufficient to sign certificates."** Incorrect. Key Usage, signatures, trust chains, CA policies, and other validation conditions must still match.

**"A self-issued certificate is always self-signed."** Incorrect. Self-issued compares Subject with Issuer; self-signed refers to the key used to sign. These are two different properties.

**"Only checking pathLen in the root certificate is enough."** Do not rely on this assumption. Trust anchors receive special handling during validation. Configure and verify limits across the entire path according to system policy.

**"A valid CA certificate can grant application access."** Incorrect. Basic Constraints defines roles within PKI; the application must still map authenticated identities to its own authorization policies.

## 8. Process for Reviewing a CA Structure

When reviewing a PKI or a certificate chain, you can follow this sequence:

1. Identify the target certificate and the trust anchor the verifier expects to use.
2. List the intermediate CA certificates on each path that could be selected.
3. For each CA certificate, check whether Basic Constraints has **cA = TRUE**.
4. Check whether **pathLenConstraint** is set and record its value.
5. Count the number of non-self-issued intermediate CAs beneath each CA under review.
6. Exclude the final target certificate and exclude self-issued intermediate CAs from the path length count.
7. Check Key Usage, especially **keyCertSign** if the extension is used.
8. Check signatures, validity periods, usage purposes, policies, and revocation status.
9. Clarify where trust anchors are configured and how their constraints are enforced.
10. Test validating both valid and invalid paths, including cases that exceed path length.

Do not inspect a single certificate in isolation and conclude the entire PKI is secure. One CA certificate may be configured properly while the chain beneath it is wrong, or the trust store may accept an unintended CA.

## 9. Path Analysis Exercise

A PKI has the intended structure:

~~~mermaid
flowchart TD
    Root["Root CA"]
    A["Regional CA A"]
    B["Regional CA B"]
    Dept["Department CA"]
    Device["Device certificate"]
    Server["Server certificate"]
    Root --> A
    Root --> B
    A --> Dept
    Dept --> Device
    B --> Server
~~~

Assume:

- Root CA sets **cA = TRUE**, **pathLenConstraint = 1**.
- Regional CA A sets **cA = TRUE**, **pathLenConstraint = 0**.
- Regional CA B sets **cA = TRUE**, **pathLenConstraint = 0**.
- Department CA sets **cA = TRUE**, **pathLenConstraint = 0**.
- Device certificate and Server certificate are end-entity certificates with **cA = FALSE**.

Analyze the following:

1. Does the path Root CA → Regional CA B → Server certificate exceed Root CA's limit?
2. Does the path Root CA → Regional CA A → Department CA → Device certificate exceed Root CA's limit?
3. Does Regional CA A permit Department CA beneath it with **pathLenConstraint = 0**?
4. If Regional CA A is set to **pathLenConstraint = 1**, is Root CA's limit still exceeded?
5. If a self-issued intermediate CA certificate appears in the path, how does the count change?
6. If a CA certificate has **cA = TRUE** yet Key Usage is present without **keyCertSign**, can it be used to verify certificate signatures?
7. If a path has valid signatures yet exceeds path length, what should the verifier conclude?

**Self-Check Hints:**

- The path through Regional CA B has one non-self-issued intermediate CA below Root CA, so it does not exceed Root CA's limit of 1. Regional CA B has no intermediate CA beneath it.
- The path through Regional CA A and Department CA has two non-self-issued intermediate CAs below Root CA, so it exceeds the limit of 1. Regional CA A also has one non-self-issued intermediate CA below it, exceeding its own limit of 0.
- Changing Regional CA A's path length does not alter Root CA's limit of 1. The path still exceeds Root CA's limit.
- A self-issued intermediate CA does not increment the path length count, though it must still satisfy all other validation rules.
- If Key Usage is present without **keyCertSign**, the key must not be used to verify signatures on certificates.
- The path is invalid if it violates Basic Constraints, even when every individual certificate signature verifies.

## 10. Basic Constraints Evaluation Checklist

Before accepting a certificate chain, check:

- [ ] Which certificates are CAs and which is the end entity?
- [ ] Do CA certificates have Basic Constraints with **cA = TRUE**?
- [ ] Is Basic Constraints in CA certificates marked critical per the applicable profile?
- [ ] Does **pathLenConstraint** appear only when **cA = TRUE**?
- [ ] Does the path length value match the number of non-self-issued intermediate CAs below?
- [ ] Does counting exclude the final target certificate and self-issued intermediate CA certificates?
- [ ] Is self-issued being confused with self-signed?
- [ ] Does Key Usage permit **keyCertSign** when certificate signature verification is needed?
- [ ] Does the chain lead to a trust anchor that the verifier actually trusts?
- [ ] Does validation policy handle trust anchors and alternative paths properly?
- [ ] Have signatures, validity periods, EKU, policies, and revocation status been checked?
- [ ] Does the application separate certificate validation from authorization decisions?

Basic Constraints is a vital constraint for maintaining PKI hierarchy. **cA** identifies the CA role; **pathLenConstraint** limits the number of intermediate CAs allowed beneath on each certification path. Counting intermediate CAs accurately, understanding the self-issued exception, and combining Basic Constraints with Key Usage and other validation steps helps prevent a certificate chain from exceeding the system's intended trust scope.

# Enforcing CA Constraints, Path Length, Names, and Critical Extensions

Verifying an X.509 certificate is not merely checking the CA's signature and validity period. The verifier must also check whether each CA in the path is permitted to issue certificates, whether the path exceeds the allowed length, whether identities in the certificates fall within permitted name scopes, and whether all extensions marked **critical** have been processed properly.

These checks prevent a CA from issuing certificates beyond its authority, prevent certificates from passing through too many CA tiers, restrict which identities may appear under a CA, and ensure the verifier never ignores a rule that the certificate requires to be understood. A certificate with a valid signature can still be rejected if it violates any constraint in the path.

This lesson presents the rules at a general system security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners can:

- Explain the roles of Basic Constraints and Key Usage when identifying a CA certificate.
- Calculate and interpret pathLenConstraint in a certification path.
- Describe how Name Constraints restrict names in subordinate certificates.
- Distinguish critical and non-critical extensions, and state how to handle unsupported critical extensions.
- Analyze reasons why a path is rejected even when certificate signatures and validity periods are valid.

## 1. Constraints Checked in a Certification Path

A certification path typically links the target certificate being verified to a trust anchor. The path may contain one or more intermediate CAs. The verifier must check signatures, issuer/subject relationships, validity periods, intended usage, and constraints inherited downward from higher-level CAs.

You can visualize the path ordered from the trust anchor to the target certificate:

~~~text
Trust anchor
    |
    v
Upper intermediate CA
    |
    v
Lower intermediate CA
    |
    v
Target certificate (e.g., server or device)
~~~

A path may contain few or many intermediate CAs. Each CA is only permitted to issue certificates within its delegated scope. The verifier must check at least the following groups of conditions:

- Is the CA certificate marked as a CA and permitted to sign certificates?
- Is the number of subordinate intermediate CAs within the pathLenConstraint limit?
- Do names in subordinate certificates satisfy the Name Constraints of upper CAs?
- Are critical extensions recognized and enforced by the verifier?

**Path building** is finding a chain of certificates that can connect from the target certificate to a trust anchor. **Path validation** is verifying whether that chain satisfies cryptographic rules and policies. Finding a chain of consecutive signatures does not mean that chain is valid.

Trust anchors can be configured as root certificates or separately managed trust information. How trust anchors are handled depends on the system's verification model and policy; do not assume all certificates presented in a path share the same role.

## 2. Basic Constraints: Is the Certificate Permitted to Act as a CA?

The Basic Constraints extension indicates whether a certificate represents a CA. The key field is cA:

- cA = TRUE: the certificate represents a CA and may be considered for signing subordinate certificates, provided other conditions are met.
- cA = FALSE or no CA value per applicable rules: the certificate must not be used as a CA to issue subordinate certificates.

In CA certificates under common X.509 profiles, Basic Constraints must be marked critical when cA = TRUE. This requires the verifier to understand and enforce the CA constraint. If a verifier cannot process this critical extension, it must not proceed to accept the path as though the constraint did not exist.

### Combining with Key Usage

Key Usage defines the cryptographic operations permitted for the public key in the certificate. If a CA certificate has the Key Usage extension, the keyCertSign bit must be enabled for that key to verify signatures on subordinate certificates in a CA role. The cRLSign bit relates to signing certificate revocation lists.

Basic Constraints and Key Usage answer two different questions:

| Extension | Question |
|---|---|
| Basic Constraints | Is the subject designated as a CA? |
| Key Usage | Is the key permitted for certificate-signing operations? |

For example, a certificate with cA = TRUE where Key Usage is present without keyCertSign enabled does not meet the condition to use that key to sign subordinate certificates. Conversely, merely enabling keyCertSign does not turn a certificate with cA = FALSE into a valid CA certificate.

Do not infer CA authority solely from subject name, issuing organization, or the fact that a certificate's signature verifies. Constraints in the certificate and verification policies determine the accepted role.

## 3. pathLenConstraint: Limiting the Number of Intermediate CAs

Basic Constraints may contain the pathLenConstraint field. This field limits the maximum number of non-self-issued intermediate CA certificates allowed to follow the given CA in a valid certification path to the target certificate.

Points to remember:

- pathLenConstraint is meaningful only when cA = TRUE.
- The value is a non-negative integer.
- The end-entity target certificate is not counted as an intermediate CA.
- Self-issued intermediate CAs are handled under the path-rule exception and do not count toward this limit.
- Each CA has its own constraint; the path must satisfy all applicable limits.

**Self-issued** means the certificate's issuer and subject names are identical. This concept is not synonymous with **self-signed**: self-signed refers to a signature created with the key corresponding to the public key inside the certificate itself. A certificate can be self-issued without being self-signed, such as in certain key rollover or CA renewal workflows.

### Counting Examples

Suppose a path has an upper intermediate CA, a lower intermediate CA, and a server certificate:

~~~text
Upper CA (pathLenConstraint = 1)
       |
       v
Lower CA
       |
       v
Server certificate
~~~

From the upper CA to the server certificate there is one non-self-issued intermediate CA below it. A limit of 1 permits this path.

If another intermediate CA is added:

~~~text
Upper CA (pathLenConstraint = 1)
       |
       v
Intermediate CA A
       |
       v
Intermediate CA B
       |
       v
Server certificate
~~~

The path has two non-self-issued intermediate CAs below the upper CA. It exceeds the limit of 1 and must be rejected under that constraint.

| pathLenConstraint of Evaluated CA | Number of Non-Self-Issued Intermediate CAs Below | Outcome |
|---:|---:|---|
| 0 | 0 | Within limit |
| 0 | 1 | Exceeds limit |
| 1 | 1 | Within limit |
| 1 | 2 | Exceeds limit |
| 2 | 2 | Within limit |

Do not count the end-entity certificate toward the intermediate CA count. If a path has a server certificate directly under the CA, the number of intermediate CAs below it is 0.

### Why Limit Path Length?

pathLenConstraint helps organizations control CA hierarchy structure. For example, an intermediate CA granted authority to issue server certificates might not be permitted to create additional intermediate CAs. Setting the limit to 0 expresses that constraint in the path.

Path length limits do not replace checking identity, intended usage, or Name Constraints. A path whose intermediate CA count is within limits can still be rejected because a subordinate CA is not allowed to issue the requested name or purpose.

## 4. Name Constraints: Restricting Identities Issued Below

Name Constraints is an extension allowing a CA to restrict the names appearing in subordinate certificates. It is commonly used to constrain an intermediate CA to issue certificates only for a specific domain or identity scope.

The extension has two groups:

- **permittedSubtrees:** allowed name scopes. Names in subordinate certificates must match at least one permitted subtree for that name type.
- **excludedSubtrees:** excluded name scopes. Names matching any excluded subtree are not accepted.

Name Constraints is placed in a CA certificate and, per RFC 5280, must be marked critical. The verifier must process this constraint when evaluating certificates below the CA in the path.

### Example of DNS Name Restriction

Suppose an intermediate CA is authorized to issue certificates for an organization's namespace. Policy may permit names within corp.example while excluding a sensitive area such as admin.corp.example.

| Name in Target Certificate | Result Under Example Policy |
|---|---|
| portal.corp.example | May be permitted if matching permittedSubtrees and not excluded |
| service.corp.example | May be permitted if other checks pass |
| admin.corp.example | Rejected because it falls under excludedSubtrees |
| portal.other.example | Rejected because it lies outside permitted scope |

This is a conceptual example. Exact matching rules depend on the GeneralName type and how subtrees are represented in the certificate. Do not use simple string suffix comparison in place of X.509 name rules.

### Name Forms That Can Be Constrained

Name Constraints can apply to multiple GeneralName forms, such as:

- dNSName: DNS names.
- rfc822Name: email addresses or email domain scopes.
- uniformResourceIdentifier: URIs, with constraint rules based on the host component per the defined name form.
- iPAddress: IP addresses and network masks in constraint representation.
- directoryName: distinguished names in directory structure.
- Certain other name forms defined in X.509.

The verifier must handle each name form appropriately. For instance, a DNS constraint cannot substitute for an IP address constraint; hostnames in URIs must also be interpreted per URI rules rather than treating the entire URI as a DNS name string.

### Combining Constraints Across Multiple CAs

Constraints from multiple CAs in a path apply cumulatively:

- Names must satisfy all relevant permittedSubtrees restrictions along the path.
- Names must not match any applicable excludedSubtrees.
- If an upper CA restricts a domain, a lower CA cannot expand that authority by declaring a broader scope.

You can think of permittedSubtrees across multiple CAs as forming the intersection of permitted scopes. ExcludedSubtrees form the set of names that must be removed from the result.

### Self-Issued Exception During CA Rollover

In Name Constraints processing per RFC 5280, intermediate self-issued certificates are generally exempt from normal subordinate name-constraint application, except for the final target certificate in the path. This rule supports CA rollover or renewal scenarios where the CA name remains unchanged while keys change.

This exception does not mean all self-issued certificates are ignored. The verifier must still process signatures, Basic Constraints, path length, and other conditions per applicable rules. The final target certificate must still satisfy effective Name Constraints.

## 5. Critical and Non-Critical Extensions

Each extension in an X.509 certificate has a critical flag. This flag tells the verifier whether the extension contains mandatory rules that must be understood in order to accept the certificate.

- **Critical:** if the verifier does not recognize or cannot properly process the extension, the certificate must be rejected.
- **Non-critical:** the verifier may ignore an unrecognized extension during general path validation, unless application policy requires processing it.

Critical does not mean the extension's content is always "more important" in a business sense. It is a processing directive: semantics that the issuer requires the verifier to enforce must not be silently skipped.

### Examples of Relevant Extensions

| Extension | Role | Common Criticality Rule |
|---|---|---|
| Basic Constraints | Identifies CA certificates and path length limit | Must be critical when cA = TRUE |
| Name Constraints | Restricts names in subordinate certificates | Must be critical |
| Key Usage | Restricts permitted key operations | Can be critical or non-critical; must still be processed when present |
| Extended Key Usage | Restricts application purposes of the key | Can be critical or non-critical; must still be processed when present |
| Certificate Policies | States applicable certificate policies | Criticality depends on profile and policy; if critical, must be processed |
| Policy Constraints | Controls certificate policy processing | Must be critical per RFC 5280 profile |
| Subject Alternative Name | Contains alternative names of the subject | Must be critical if Subject is empty per applicable X.509 rules |

The table above lists common cases and does not replace checking standard profiles and system policies. An extension marked non-critical can still be a mandatory condition at the application or business level.

### Unrecognized Critical Extensions

Suppose a certificate contains an extension marked critical that the verifier does not understand:

1. The verifier reads the extension list.
2. The verifier has no suitable handler for that critical extension.
3. The verifier cannot ensure the constraints expressed by the extension were enforced.
4. The certificate or path must be rejected.

Do not skip the extension just because the certificate's signature is valid or the rest of the path looks correct. Skipping it could allow the verifier to accept a CA or subject exceeding what the issuing organization authorized.

### Critical but Improperly Processed Must Also Reject

Recognizing an extension's name is not enough. The verifier must process its content according to standards and check the outcome. For example, if Name Constraints is recognized yet the name in the target certificate falls in an excluded region, the path must still be rejected.

Similarly, if Basic Constraints indicates the certificate is not a CA yet the path uses that certificate as an intermediate CA, the path is invalid. That a parser can read the extension does not mean the constraint has been satisfied.

## 6. How Constraints Work Together in One Verification

Consider a path consisting of a trust anchor, an intermediate CA, and a server certificate. The intermediate CA has:

- cA = TRUE.
- pathLenConstraint = 0.
- Name Constraints permitting only names under corp.example.
- Certain critical extensions requiring processing by the verifier.

To accept the server certificate, the verifier must check:

1. Are the signatures and path to the trust anchor valid?
2. Is the intermediate certificate designated as a CA?
3. If Key Usage is present, is keyCertSign enabled?
4. Is there any other non-self-issued intermediate CA below this CA? If so, pathLenConstraint of 0 is violated.
5. Are names in the server certificate within permittedSubtrees and outside excludedSubtrees?
6. Are all critical extensions recognized and processed?
7. Do remaining checks such as validity period, identity, intended usage, and revocation status pass?

A server certificate with a valid name is still rejected if the path contains an extra intermediate CA exceeding pathLenConstraint. A path with the right length is still rejected if the server name lies outside Name Constraints. A path satisfying both conditions is still rejected if the verifier cannot process a critical extension.

Constraints do not substitute for one another; they are enforced simultaneously.

## 7. Path Analysis Examples

### Case A: Subordinate CA Not Marked as a CA

An intermediate certificate has a valid signature, but Basic Constraints indicates cA = FALSE. That certificate is used to sign a server certificate.

**Result:** the path is rejected. A valid signature does not grant CA authority to a certificate. The intermediate certificate does not meet Basic Constraints for the role being used.

### Case B: Exceeding pathLenConstraint

An upper CA sets pathLenConstraint to 0. The path is built through another non-self-issued intermediate CA before reaching the server certificate.

**Result:** the path is rejected because there is one intermediate CA below while the permitted limit is 0.

### Case C: Name Outside Scope

An intermediate CA is only permitted to issue certificates for an allowed domain. The server certificate requires verifying a name belonging to another domain.

**Result:** the path is rejected because the name fails Name Constraints, even though the server certificate is properly signed by that CA.

### Case D: Unsupported Critical Extension

A certificate contains a critical extension that the verifier cannot interpret.

**Result:** the certificate is rejected. The verifier must not proceed by ignoring the extension.

### Case E: Key Usage Does Not Permit Signing Certificates

A CA certificate has cA = TRUE, yet Key Usage is present without keyCertSign enabled.

**Result:** that key cannot be used to verify signatures on subordinate certificates in a CA role. The path fails the key usage constraint.

## 8. Inspection and Diagnostic Workflow

When a path is rejected, identify the exact condition that failed rather than simply logging "invalid certificate."

1. Identify the target certificate and the path built by the verifier.
2. Identify which intermediate CAs are in the path and the role of each certificate.
3. Check Basic Constraints of each CA: cA and pathLenConstraint if present.
4. Check the CA's Key Usage, especially keyCertSign when the extension is present.
5. Count non-self-issued intermediate CAs below each CA that has pathLenConstraint.
6. Collect names in Subject and Subject Alternative Name of subordinate certificates.
7. Apply Name Constraints from each upper CA for the exact GeneralName form.
8. List critical extensions across the certificates and confirm the verifier handles each extension.
9. Additionally check validity period, signatures, target name, policies, intended usage, and revocation status.
10. Record the failing certificate and constraint so the CA or certificate owner can fix the actual cause.

Do not resolve errors by disabling all certificate verification or ignoring critical extensions. If CA configuration is wrong, reissue certificates or fix the hierarchy through a controlled process.

## 9. Common Mistakes

- **Checking only signatures:** a valid CA signature does not prove the CA is authorized to issue the requested certificate type or name.
- **Confusing cA = TRUE with unlimited authority:** a CA remains bound by Key Usage, pathLenConstraint, Name Constraints, and other policies.
- **Counting the target certificate toward pathLenConstraint:** pathLenConstraint limits intermediate CAs, not end-entity certificates.
- **Counting self-issued CAs as regular intermediate CAs:** apply the self-issued exception per path rules.
- **Assuming pathLenConstraint = 0 forbids all subordinate certificates:** it forbids non-self-issued intermediate CAs below, while still allowing direct end-entity certificates.
- **Checking only Subject name:** alternative names in Subject Alternative Name must also be evaluated against Name Constraints and name verification rules.
- **Using simple string comparison for DNS or URI names:** each GeneralName form has its own matching rules.
- **Ignoring unrecognized critical extensions:** this can bypass constraints the issuer required to be enforced.
- **Assuming non-critical means no processing needed:** non-critical extensions can still affect application policy and intended usage.
- **Checking only the CA closest to the target certificate:** constraints from higher-level CAs still apply and must be satisfied.

## 10. Self-Check Exercises

1. A CA has cA = TRUE and pathLenConstraint = 1. The path has two non-self-issued intermediate CAs below that CA and one server certificate. Does the path meet the limit? Explain the counting.
2. A CA with pathLenConstraint = 0 directly signs a server certificate. Why can this case be valid regarding path length?
3. An intermediate certificate has Basic Constraints with cA = FALSE, but Key Usage has keyCertSign enabled. Can it be used as an intermediate CA? Why?
4. A CA restricts permittedSubtrees to domain corp.example and excludes admin.corp.example. Analyze the names portal.corp.example, admin.corp.example, and portal.other.example under the example policy; state why proper X.509 name-matching rules must be applied.
5. Two CAs in the same path have different Name Constraints. A name satisfies the constraint of the CA closest to the target certificate but violates the constraint of an upper CA. What must the outcome be?
6. A certificate contains a critical extension unsupported by the verifier. Can the extension be skipped to continue signature verification? Explain.
7. A CA is renewed with a new self-issued certificate during a key rollover. State the difference between self-issued and self-signed, and why the self-issued exception must be properly understood when processing path length and Name Constraints.

## Conclusion

Certification path validation must simultaneously enforce CA constraints, Key Usage, pathLenConstraint, Name Constraints, and critical extension handling rules. Basic Constraints determines whether a certificate holds a CA role; pathLenConstraint limits the number of non-self-issued intermediate CAs; Name Constraints restricts which identities may appear below a CA; the critical flag compels the verifier to understand and apply the corresponding extension. A path is accepted only when all of these conditions are satisfied alongside signature, validity period, identity, purpose, and revocation checks.

# Root, Intermediate, and End-Entity Certificates

## Objectives

In a Public Key Infrastructure (PKI), a digital certificate rarely stands alone. A server, device, or user certificate may be signed by a Certificate Authority (CA); that CA certificate may in turn be signed by a higher-level CA. This chain of signatures and constraints allows the verifying party to traverse from the certificate under evaluation to a configured trust point.

Three common roles are:

- **Root certificate:** the certificate of a root CA, typically self-signed and installed or configured as a trust point.
- **Intermediate certificate:** a CA certificate signed by another CA, used to issue certificates for subordinate CAs or end entities.
- **End-entity certificate:** a certificate issued to a server, device, user, or entity requiring authentication; it must not be used as a CA in a certificate path.

Understanding each role accurately helps avoid confusing a valid signature with trust, confusing a CA with an authenticated subject, and confusing identity authentication with access authorization.

This lesson belongs to the scope of `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`: understanding digital certificate authentication and related factors. The content presents general security principles independent of programming languages or deployment platforms. After this lesson, you will be able to:

- Distinguish root certificates, intermediate certificates, and end-entity certificates.
- Describe how CAs sign and verify certificates within a hierarchy.
- Explain the roles of a trust anchor and a trust store.
- Distinguish a presented certificate chain from a validated certification path.
- Identify the conditions required for a CA certificate to be accepted.
- Evaluate a certificate chain and detect errors in role, signature, purpose, or trust policy.

## 1. Digital Certificates and Issuance Relationships

An X.509 certificate is a digitally signed data structure that binds a public key to subject information and usage attributes. It typically contains information such as:

- The Subject described by the certificate.
- The Issuer that signed the certificate.
- The public key and key algorithm (Subject Public Key Info).
- Validity start and end timestamps.
- A serial number assigned by the issuer.
- Extensions such as Subject Alternative Name, Basic Constraints, Key Usage, Extended Key Usage, and revocation information.
- The issuer's digital signature over the signed certificate content.

A public certificate is not a secret. What must be protected is the private key corresponding to the public key in the certificate. When a CA signs a certificate, the CA uses its own private key to create the signature. The recipient can use the CA's public key to verify the signature and detect whether the certificate content has been altered.

A valid certificate signature only proves that the content was signed by the private key corresponding to the issuer public key being used for verification. To trust the identity in the certificate, the recipient must also know why the issuer's public key is trustworthy and whether the certificate is suitable for the purpose being verified.

### Issuer and Subject Relationship

In a simple structure, the Subject of a parent CA certificate corresponds to the Issuer in a certificate issued by that CA. However, matching Issuer and Subject names is only part of path building. The verifying party must still verify the signature with the appropriate public key, name constraints, policies, and other conditions.

For example:

- A Root CA issues a certificate for an Intermediate CA.
- The Intermediate CA issues a certificate for a server.
- The server presents its own certificate and typically the intermediate certificates needed for the recipient to build a path.

~~~mermaid
flowchart TD
    Root["Root CA certificate"]
    Intermediate["Intermediate CA certificate"]
    Leaf["Server / device certificate"]
    Root -->|"signs intermediate certificate"| Intermediate
    Intermediate -->|"signs end-entity certificate"| Leaf
~~~

Arrows represent the issuance and signature relationship: the upper CA signs the certificate of the lower subject. During verification, the recipient checks the child certificate's signature using the public key in the corresponding issuer certificate, and continues up to the trust point.

## 2. Root Certificates and Trust Anchors

A root certificate is typically the X.509 certificate of a root CA. It usually has identical Subject and Issuer fields and is signed using the private key corresponding to the public key inside the certificate itself. However, the fact that a certificate is self-signed does not make it trustworthy on its own.

**Trust in a root CA comes from the verifying party actively accepting it as a trust anchor**, for example through operating system, browser, device, or organizational configuration, or via a trusted distribution process. A self-signed signature helps verify consistency between the key and the certificate content, but it does not prove that the CA deserves trust.

### What Is a Trust Anchor?

A trust anchor is trust information used by a path validation algorithm as the starting point or termination point of trust. It is typically represented by the CA's public key and identifying information; in many systems, it is stored as a root certificate in a trust store.

It is important to distinguish:

- **Root certificate:** a specific X.509 certificate, typically self-signed, containing the public key and information of the root CA.
- **Trust anchor:** the trust configuration accepted by the verifying party. It may reference a root certificate, but in the PKIX model it does not necessarily have to be processed like an ordinary certificate in the path.

This distinction matters when analyzing paths: one should not assume every extension present in a root certificate will always be processed identically to extensions in intermediate certificates. Additional constraints may be placed in the trust anchor configuration or the verifying party's policy.

### Trust Store

A trust store is a repository holding trust points used by a component to verify certificates. Depending on the system, this store may contain:

- Public root CAs accepted by the organization or OS vendor.
- Internal CAs distributed by administrators to organization-owned devices.
- Dedicated trust anchors for a specific application or group of services.
- Policy information or trust restrictions attached to a CA.

The broader the trust store, the larger the scope of CAs that can be accepted. Installing an inappropriate root CA or distributing an internal CA without control can cause the verifying party to accept certificates issued by an organization that should not have authority to authenticate that identity.

Therefore, trust store management is part of identity governance and trust boundary control. It is necessary to define who has authority to add, remove, or replace trust anchors, which devices receive that configuration, and how changes are audited.

## 3. Intermediate Certificates

An intermediate certificate is a CA certificate signed by an upper-level CA. Intermediate CAs are commonly used to separate day-to-day issuance keys from the root CA key. The root CA can be kept offline or more strictly protected; intermediate CAs perform routine issuance operations.

A PKI can have one or multiple intermediate tiers:

~~~mermaid
flowchart TD
    Root["Root CA<br/>Trust anchor"]
    Policy["Policy / Issuing CA"]
    Service["Service CA"]
    Web["Server certificate"]
    Device["Device certificate"]
    Root --> Policy
    Policy --> Service
    Service --> Web
    Service --> Device
~~~

In this example, the Root CA signs a certificate for the Policy CA. The Policy CA signs a certificate for the Service CA. The Service CA issues certificates for servers and devices. Each tier can be responsible for a distinct group of identities, environments, or issuance purposes.

### Why Use Intermediate CAs?

Several common reasons include:

- **Limiting blast radius:** if an intermediate CA's key is compromised, the organization can revoke or replace that CA without necessarily replacing the entire root CA.
- **Separation of duties:** intermediate CAs can handle separate identity groups or issuance workflows.
- **Protecting the root key:** the root key can be kept in a highly controlled environment and used only for signing or renewing CAs under strict procedures.
- **Enforcing policies:** intermediate tiers can enforce constraints on certificate types, names, purposes, and path depth.
- **Operating by region or unit:** large organizations can delegate issuance authority to CAs by region, department, or system.

Having multiple CA tiers does not automatically make a PKI more secure. Each intermediate CA introduces another private key, certificate, policy, and operational workflow to protect. If misconfigured, an intermediate tier can expand trust authority unintentionally.

### Conditions for an Intermediate Certificate to Be Accepted

An intermediate certificate must typically satisfy conditions such as:

- Its signature verifies with the appropriate issuer's public key.
- Basic Constraints identifies the certificate as a CA (`cA = TRUE`).
- If Key Usage is present, it permits `keyCertSign` for verifying certificate signatures.
- The certificate is valid at the time of verification.
- Limits on path length, name constraints, and certificate policies are respected.
- Purpose and issuance scope align with the trust anchor and verifying party's policy.
- Revocation status is handled according to applicable policy.

Not every certificate signed by a CA is a CA certificate. A server certificate issued by a CA is an end-entity certificate if it was not issued with a CA role.

## 4. End-Entity Certificates

An end-entity certificate is issued to a subject requiring authentication or protection for a specific purpose. The subject may be:

- A server or domain name.
- A network device, endpoint device, or industrial device.
- A user or personal identity in a managed system.
- A service or workload needing to authenticate to another service.
- An entity signing data or documents under a defined policy.

An end-entity certificate typically contains the public key that the subject uses to prove control of the corresponding private key. It must not be used to issue other CA certificates.

### Identifying Characteristics

An end-entity certificate typically has:

- Basic Constraints with `cA = FALSE`, or Basic Constraints omitted per the applicable profile.
- Key Usage restricted by purpose, such as `digitalSignature` or `keyEncipherment` when appropriate for the algorithm and protocol.
- Extended Key Usage describing purposes such as server authentication or client authentication when required by the certificate profile.
- Subject Alternative Name containing the identifier that the verifying party needs to match, such as a DNS name or URI.
- Validity lifetime and issuance policy appropriate to the subject type.

One must not rely solely on the Subject name to decide what purpose a certificate is used for. The verifying party must inspect SAN, Key Usage, EKU, and protocol-appropriate policies.

### Server Certificates and Client Certificates

In TLS, a server certificate typically helps the client verify the identity of the server to which it is connecting. The client validates the trust chain and expected server name, then verifies proof of private key possession during the handshake.

With client certificate authentication, the server requires the client to present a certificate and prove control of the corresponding private key. The server verifies the client identity against accepted trust anchors, policies, and intended usages.

Both server certificates and client certificates can be end-entity certificates. Which direction they are used for depends on EKU, policy, and protocol, not on which intermediate CA issued them.

## 5. Comparing the Three Roles

| Criterion | Root Certificate | Intermediate Certificate | End-Entity Certificate |
|---|---|---|---|
| Typical subject | Root CA | Subordinate CA | Server, device, user, or service |
| Role | Configured trust point or certificate representing the root CA | CA issuing subordinate certificates | Identity or key requiring authentication |
| Issuer | Usually matches Subject | Parent CA | Intermediate CA or root CA |
| Signature | Usually self-signed; trust comes from trust anchor configuration | Signed by parent CA | Signed by issuing CA |
| Basic Constraints | Usually `cA = TRUE` | `cA = TRUE` | `cA = FALSE` or omitted per profile |
| Key Usage | Usually permits `keyCertSign`, possibly `cRLSign` | Usually permits `keyCertSign`, possibly `cRLSign` | Per subject purpose; never uses `keyCertSign` to issue CAs |
| Can issue other certificates? | Can sign intermediate CAs or end entities per policy | Can sign subordinate CAs or end entities within constraints | No |
| Sent in TLS connections? | Usually does not need to be sent if client already has trust anchor | Usually sent to assist path building | Usually sent to authenticate the subject |
| How trust is established | Pre-configured in trust store or policy | Trusted via a chain to a trust anchor | Trusted after validating path and purpose |

This table describes a common model; not every PKI profile uses the same tiering or exact set of extensions. For example, a trust anchor may be configured as key and name information rather than a root certificate sent over the network.

## 6. Certificate Chain and Certification Path

Two terms are often used interchangeably but carry different meanings:

- **Certificate chain:** the set of certificates provided or collected to represent issuer and subject relationships.
- **Certification path:** the path built and validated by the verifying party from the target certificate to a trust anchor under a specific policy.

A TLS server typically sends its end-entity certificate along with the required intermediate CA certificates. The server usually does not send the root certificate because the client already holds the trust anchor in its trust store. However, exact transmission depends on protocol and configuration.

~~~mermaid
flowchart LR
    subgraph Presented["Certificates provided by server"]
        Leaf["Server certificate"]
        Intermediate["Intermediate CA"]
        Leaf --> Intermediate
    end
    subgraph Local["Client-side trust information"]
        Root["Trust anchor / Root CA"]
    end
    Intermediate -->|"build path"| Root
~~~

The diagram illustrates a common case: the server provides its own certificate plus the intermediate CA, while the client already has the trust anchor. The client does not just stitch certificates together by name; it must verify signatures and policies.

### Path Building

Path building is the process of finding a path that can link the target certificate to an accepted trust anchor. A certificate may have multiple eligible issuer certificates, such as in cross-signing models. Therefore, multiple candidate paths may exist.

Finding a chain with matching Subject/Issuer names does not mean the chain is valid. Path building only produces candidates for validation.

### Path Validation

Path validation checks whether a candidate path meets trust conditions. Common checks include:

1. Each certificate's signature is verified using the appropriate issuer's public key.
2. The path terminates at a trust anchor accepted by the verifying party.
3. Certificates are valid at the verification time.
4. Basic Constraints allow intermediate certificates to act as CAs.
5. Key Usage and Extended Key Usage match the authentication purpose.
6. Path length, name constraints, and certificate policies are not violated.
7. Critical extensions are processed properly.
8. Revocation status is checked according to system policy.

A certificate with a valid signature can still be rejected if it is expired, has the wrong server name, lacks the appropriate usage purpose, or lies in an untrusted path.

## 7. Example Path Analysis

Suppose a service needs to authenticate server `api.example.test`. The system has the following structure:

~~~mermaid
flowchart TD
    Root["Example Root CA"]
    Intermediate["Example Issuing CA"]
    Server["api.example.test<br/>Server certificate"]
    Root -->|"signs CA certificate"| Intermediate
    Intermediate -->|"signs server certificate"| Server
~~~

The client receives the server certificate and the Example Issuing CA certificate. The client's trust store already contains Example Root CA.

To accept the connection, the client must verify:

- The server certificate is validly signed by Example Issuing CA.
- The Example Issuing CA certificate is validly signed by Example Root CA.
- Example Root CA is a trust anchor accepted by the client.
- The server certificate is within its validity period.
- SAN contains an identifier matching `api.example.test`.
- Key Usage and EKU are suitable for TLS server authentication.
- CA constraints, policies, and revocation status are handled as required.
- The server proves control of the corresponding private key during the TLS handshake.

If the server certificate's signature is valid but the client does not trust Example Root CA, the connection is rejected under that trust policy. If Example Root CA is trusted but SAN does not match the server name, the certificate still fails to authenticate the server the client expects.

### What Happens When an Intermediate CA Key Is Compromised?

If the private key of Example Issuing CA is compromised, an attacker can sign new certificates within the scope where that CA is accepted. The system needs a procedure to revoke the intermediate CA certificate or remove it from the trust path, replace keys, and evaluate already-issued certificates.

Revoking an intermediate CA can impact many end-entity certificates signed by that CA. Therefore, separating CAs by purpose and scope can reduce the blast radius, though this must be balanced against administrative overhead.

## 8. Cross-Signing and Multiple Possible Paths

In some PKIs, a CA may have multiple distinct certificates representing the same key or CA identity, signed by different parent CAs. This approach is commonly called cross-signing.

Cross-signing can assist transitions from an older trust system to a newer one or help clients with different trust stores build paths. However, it can also create multiple candidate paths.

~~~mermaid
flowchart TD
    OldRoot["Old Root CA"]
    NewRoot["New Root CA"]
    CrossA["Intermediate CA certificate<br/>signed by Old Root"]
    CrossB["Intermediate CA certificate<br/>signed by New Root"]
    Leaf["End-entity certificate"]
    OldRoot --> CrossA
    NewRoot --> CrossB
    CrossA --> Leaf
    CrossB --> Leaf
~~~

In the diagram, two intermediate CA certificates may contain the same CA public key, but differ in issuer and signature. A client can build a path through either branch depending on its trust store and policy.

One should not assume every client selects the same path. One path may terminate at an accepted trust anchor, while another terminates at a CA the client does not trust. Testing must cover actual trust stores and target environments that need to be supported.

## 9. Common Design and Configuration Mistakes

**Trusting a root certificate just because it is self-signed.** A self-signed signature does not create trust. A trust anchor must be distributed and accepted through a trusted process.

**Sending or requiring the root certificate in every connection.** Normally, the client already has the trust anchor in its trust store; the server supplies the end-entity certificate and necessary intermediate CAs. Sending the root does not replace client-side trust configuration.

**Confusing an intermediate CA with an end-entity certificate.** A server certificate signed by a CA does not become a CA. The verifying party must check Basic Constraints and Key Usage.

**Comparing only Subject and Issuer.** Matching names do not prove a valid signature. Signatures must be verified with the issuer public key, and other constraints must be enforced.

**Ignoring SAN and checking only Common Name.** Server hostname verification must follow current protocol and certificate profile rules; one should not rely on a legacy name field when SAN is required.

**Failing to verify intended usage.** A certificate may have a valid signature yet be unsuitable for server authentication, client authentication, or the requested purpose.

**Giving an intermediate CA overly broad issuance authority.** Missing restrictions on path length, name constraints, policies, or administrative permissions can allow a subordinate CA to issue certificates beyond its intended scope.

**Lacking an incident procedure for CA compromise.** If a CA key is exposed, it is necessary to determine which certificates are affected, how to revoke them, how to distribute updated status, and how to rotate keys.

**Installing trust anchors indiscriminately.** A CA added to a trust store can substantially alter which identities the system accepts. Trust store governance requires change control and auditing.

## 10. Workflow for Reviewing a Certificate Chain

When evaluating a PKI structure or a connection using certificates, follow these steps:

1. **Identify the target certificate:** is it a server, device, user, or workload certificate? Which identifier needs verification?
2. **Identify the trust anchor:** which CA does the verifying party trust, where was the trust anchor installed from, and which policy governs its use?
3. **Build candidate paths:** list the issuer and intermediate CA certificates needed to link the target certificate to a trust anchor.
4. **Verify each certificate's role:** intermediate CAs must have appropriate Basic Constraints; end-entity certificates must not be used as CAs.
5. **Verify signatures:** verify each certificate's signature with the appropriate issuer public key.
6. **Verify validity and status:** verify validity periods, revocation, and time-related policies.
7. **Verify purpose:** check SAN, Key Usage, EKU, and protocol requirements.
8. **Verify path constraints:** review path length, name constraints, certificate policies, and critical extensions.
9. **Verify proof of key possession:** check whether the protocol proves the connecting party controls the private key.
10. **Evaluate authorization:** after authentication, map identity to access permissions per application policy.

Review findings should pinpoint exactly where a failure lies: unaccepted trust anchor, invalid signature, expired certificate, name mismatch, insufficient CA authority, inappropriate purpose, or invalid proof of key possession. Pinpointing the root cause resolves the issue without weakening the overall trust policy.

## 11. Analysis Exercise

An organization has an offline root CA, two intermediate CAs, and numerous certificates for servers and devices. The first intermediate CA issues only server certificates; the second intermediate CA issues certificates for internal devices.

Analyze the following questions:

1. Why should the organization not use the root CA key directly to sign every server and device certificate?
2. Where are trust anchors distributed and stored in verifying systems?
3. Which certificates must a server send so that clients can build a path?
4. Why must an intermediate CA certificate be checked for Basic Constraints and Key Usage?
5. If a server certificate has a valid signature but its SAN does not match the name the client is accessing, how should the client handle it?
6. If the second intermediate CA's private key is compromised, how can the blast radius be constrained?
7. If the same intermediate CA has cross-signed certificates from two different roots, why might two clients with different trust stores obtain different acceptance results?
8. After authenticating a device certificate, what additional step does the system need to decide whether the device is allowed to access a resource?

**Self-check hints:**

- The root CA key must be strictly protected because it can create intermediate CAs or certificates across a broad trust scope.
- Trust anchors are typically pre-configured in the verifying party's trust store or trust policy.
- Servers typically provide the end-entity certificate and necessary intermediate certificates; the root is usually already on the client side.
- Intermediate CAs must be properly identified with the CA role and permitted to verify certificate signatures via Key Usage when that extension is present.
- Name mismatch is a server identity authentication failure; a valid signature does not remediate that failure.
- Revoking the intermediate CA, rotating keys, and scoping CAs separately can help constrain impact.
- Cross-signed paths depend on each client's trust anchors and policies.
- Certificate authentication does not automatically grant application permissions; an authorization step based on identity and policy is required.

## 12. Certificate Role Evaluation Checklist

Before accepting a certification path, check:

- [ ] Does the target certificate belong to the right server, device, user, or workload needing authentication?
- [ ] Is the trust anchor configured and distributed through a trusted channel?
- [ ] Is the root certificate accepted per policy rather than merely because it is self-signed?
- [ ] Do intermediate CAs have valid signatures from appropriate issuers?
- [ ] Does Basic Constraints accurately identify CA vs. end-entity roles?
- [ ] Are Key Usage and Extended Key Usage appropriate for each certificate's role?
- [ ] Does SAN or the required identifier match the subject expected by the verifying party?
- [ ] Does the path satisfy path length, name constraints, and certificate policies?
- [ ] Are certificates within their validity periods, and is revocation status handled per policy?
- [ ] Does the connecting party prove control of the corresponding private key?
- [ ] Have cross-signed paths or alternative paths been evaluated against the target trust store?
- [ ] After authentication, does the application make a separate authorization decision?

Root certificates, intermediate certificates, and end-entity certificates serve distinct roles in PKI. The root certificate represents a configured trust point; intermediate certificates extend issuance capability along a controlled chain; end-entity certificates bind a public key to a subject requiring authentication. The verifying party must validate path, signatures, roles, purpose, and policies before concluding an identity is trusted.

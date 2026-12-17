# Client-Supplied Chains and Verifier-Managed Trust Anchors

In digital certificate authentication, the authenticated party typically sends its own certificate along with several intermediate CA certificates so the other party can verify the certification path. However, receiving a certificate chain does not mean having to trust that chain. The verifying party must independently decide which trust anchors are accepted, typically through a trust store or policy configuration managed by the organization.

This division of responsibility is core to the PKI model: the sender supplies the data required to build the path, while the verifier uses the anchors it already trusts to determine whether the certificate can be accepted. A root certificate attached by the peer does not become trustworthy merely because it appears in the chain.

This lesson presents PKI principles at a general security level, independent of programming languages and deployment platforms.

## 1. Certificate Chains and Certification Paths

An end-entity certificate, such as a server certificate or user certificate, is typically signed by an intermediate CA. The intermediate CA may be signed by a higher-level CA. This path continues until it reaches a trust anchor accepted by the verifying party.

Simple example:

```text
Server certificate
       |
       | signed by
       v
Intermediate CA
       |
       | signed by
       v
Root CA
       |
       | configured by verifier as trust anchor
       v
Verifier's policy / trust store
```

In practice, a path may include multiple intermediate CAs and may terminate at a root CA or a separately configured anchor. Multiple valid paths can also exist for the same end-entity certificate, such as when an intermediate CA is cross-signed by multiple different CAs.

Terms to distinguish:

- **Certificate chain:** the set of certificates used to assist building a verification path.
- **Certification path:** an ordered path from the certificate under verification through issuing CA certificates to a trust anchor.
- **Trust anchor:** the CA public key and identity information, or an equivalent trust configuration, that the verifying party accepts as the trusted starting point for path validation.

A trust anchor is commonly represented by a self-signed root certificate, yet the concept of a trust anchor is not merely "a certificate with a self-signed signature." It is trusted information installed or accepted by the verifying party through a governance workflow.

## 2. What Chain Does the Sender Provide?

In an authentication session, the party being authenticated typically sends:

1. Its own end-entity certificate.
2. Intermediate CA certificates required to link the end-entity certificate to a higher-level CA.
3. Potentially additional certificates supporting alternative paths, depending on protocol and implementation.

Normally, the sender does not need to send a root CA already trusted by the recipient. The root CA usually resides in a trust store managed by the operating system, organization, device, or application. Some protocols or environments may transmit root certificates as well, yet the recipient must still apply its own trust policy.

For example, a service might send:

```text
Certificate: api.example.org
Certificate: Example Issuing CA 02
```

Meanwhile, the verifier already holds the anchor:

```text
Local trust anchor:
Example Root CA
```

The verifier combines the received certificates with its local anchor to build and validate the path. If the service attaches a different `Example Root CA` certificate that the verifier does not yet trust, sending that extra certificate does not alter the trust policy.

## 3. Why Must Trust Anchors Be Managed by the Verifier?

If the sender could choose the trust anchor for the recipient, an attacker could create their own CA, sign a certificate spoofing an identity, and send that entire CA's chain. If the recipient automatically trusted every root transmitted to it, anyone could spin up a private trust hierarchy and compel the recipient to accept it.

Therefore, the verifying party must control the provenance of its trust anchors. Common trust sources include:

- Root CA stores distributed and managed by the OS or platform vendor.
- Internal trust stores governed by an organization to authenticate services, users, or devices within a private scope.
- Anchors explicitly configured for a specific application, business domain, or partner relationship.
- Public keys or fingerprints exchanged over a trusted channel and accepted under a governance workflow.

Adding or removing a trust anchor is a security change with broad impact. Adding a root CA can cause many certificates issued by that CA to become eligible for acceptance; removing a root can disrupt numerous connections. Thus, ownership, approval, provenance verification, change logging, and secure distribution workflows are required.

## 4. Peer-Supplied Certificates Do Not Create Trust on Their Own

A valid signature only indicates the certificate was signed by the private key corresponding to the stated issuer's public key. It does not prove the issuer is trustworthy to the recipient.

Consider the following scenario:

1. A rogue server generates its own private/public key pair.
2. The server creates a self-signed CA and uses that CA to sign a certificate bearing the same name as a legitimate service.
3. The server sends the end-entity certificate, CA certificate, and self-signed root certificate to the verifier.
4. Every signature in the chain may verify mathematically.

If the verifier checks only that signatures match without checking the trust anchor, it can accept the forged identity. The proper workflow must verify whether the path terminates at an accepted trust anchor, while also checking names, validity periods, intended usage, CA constraints, and relevant policies.

Hence, one must distinguish **cryptographic signature validity** from **certification path trustworthiness**. These two properties are related but not synonymous.

## 5. Path Building and Path Validation

The verifying party typically performs two related tasks:

- **Path building:** locating certificates that can link from the end-entity certificate through issuing CAs to an appropriate trust anchor.
- **Path validation:** checking whether the chosen path meets validation rules and policies.

Path building may use certificates sent by the peer, cached certificates, or intermediate certificates retrieved from permitted distribution sources. Validation must then inspect attributes of each certificate and the trust anchor.

Key checks typically include:

1. Is each CA's signature on subordinate certificates valid?
2. Does the path terminate at a trust anchor accepted by the verifier?
3. Are certificates within their validity period at the evaluation time?
4. Does the end-entity certificate identify the exact identity or name the verifier expects?
5. Do Key Usage and Extended Key Usage allow the intended purpose?
6. Are Basic Constraints, path depth limits, and Name Constraints respected?
7. Do certificate policies meet the verifier's requirements?
8. Is revocation status checked per applicable policy?
9. Are algorithms and key strengths within accepted configuration?

A path with valid signatures that violates CA constraints or mismatches the service name must still be rejected. Building a path is only finding a candidate; policy validation decides whether the path is accepted.

## 6. Handling When the Sender Omits Intermediate Certificates

A common operational error is a server sending only its end-entity certificate while omitting one or more required intermediate certificates. The verifier may fail to build a path even though both the end-entity certificate and issuing CA are valid.

In some environments, intermediate certificates may already be cached or retrieved from a certificate distribution address published in an appropriate extension. However:

- Certificates fetched from the network are merely data assisting path building; they do not automatically become trust anchors.
- Certificate download sources must be handled under security policy; successfully fetching a certificate does not replace signature and path validation.
- The system should not bypass validation merely because it failed to retrieve an intermediate certificate.
- The sender should configure a complete outgoing chain per protocol requirements and expected client cohorts.

If no valid path can be built from available information, the verifier may reject authentication and log the cause. This is a chain configuration error or missing required data, not a reason to automatically trust the end-entity certificate.

## 7. Multiple Paths and Cross-Signed Certificates

An intermediate CA may have multiple certificates carrying the same public key yet signed by different higher-level CAs. This is common in cross-signing models. An end-entity certificate can therefore connect to different trust anchors depending on available certificates and the verifier's policy.

Example:

```text
                       +--> Intermediate CA (signed by Root CA A)
End-entity certificate-|
                       +--> Intermediate CA (signed by Root CA B)

Root CA A: trusted by verifier
Root CA B: not in verifier's trust store
```

In this situation, the verifier can choose the path through Root CA A if all other conditions are valid. The peer also sending certificates for Path B does not force the recipient to select that path.

Path building may depend on available intermediate certificates, search order, policies, validity timestamps, and path constraints. One path failing does not necessarily mean all other paths fail. However, the system may accept a path only if that exact path satisfies full policy.

## 8. A Trust Anchor Does Not Have to Be an Ordinary Root Certificate

In many systems, a trust anchor is stored as a self-signed root certificate. Conceptually, however, a trust anchor is trusted configuration supplied to the validation algorithm, typically comprising a CA name, public key, and related constraints. A system may manage a trust anchor in a form different from a full X.509 certificate.

What matters is that the verifier holds a trust basis established outside the untrusted chain supplied by the peer. If an anchor is created or updated based on the very certificate under verification without an independent confirmation channel, the process risks falling into a trust loop.

For example, downloading a root certificate from an unauthenticated server and automatically adding it to the trust store does not build a secure authentication mechanism. The trust anchor distribution channel requires independent authenticity and integrity, such as through device management workflows, organization-signed configuration packages, or fingerprint verification over an established trusted channel.

## 9. Managing the Trust Store and Changing Trust Anchors

A trust store is a collection of anchors or certificates accepted as the basis for verification. Trust store scope can be system-wide, an organization, an application, a business domain, or a specific partner relationship.

Trust store governance should cover:

- **Provenance:** document who approved the anchor and which channel distributed it.
- **Scope:** define which subject types, services, or domains the anchor applies to.
- **Lifetime and policy:** define usage conditions, limits, and periodic review requirements.
- **Replacement:** plan for CA key rotation, root certificate replacement, or CA migration.
- **Revoking trust:** establish procedures to remove anchors when a CA is compromised, no longer accepted, or no longer needed.
- **Auditing:** log changes, approvers, timestamps, and target systems receiving configuration.

When replacing a root CA, an organization may need a transition period for systems to receive the new anchor and new certificates. Removing the old anchor too early can break connections still relying on the old CA. Retaining the old anchor too long keeps accepting paths that are no longer appropriate. Usage tracking and clear decommissioning milestones are essential.

## 10. Example: Verifying a Server Certificate

Suppose a verifier wants to connect to `service.example.org`. The server sends its end-entity certificate and an intermediate CA certificate. The verifier has a previously managed trust store.

High-level workflow:

1. Receive the server certificate and attached intermediate certificates.
2. Identify the expected service name and verify it matches the identity in the end-entity certificate, typically via Subject Alternative Name.
3. Locate a path from the end-entity certificate through intermediate CAs to a trust anchor present in the trust store.
4. Verify signatures and constraints on each certificate in the path.
5. Check validity periods, intended usage, CA limits, policies, and revocation status as required.
6. During the handshake, verify proof that the server controls the private key corresponding to the public key in the certificate.
7. Complete authentication only when all required conditions pass.

If the server sends an unfamiliar root CA, the verifier does not add that root to its trust store merely because the server provided it. If the server omits an intermediate certificate, the verifier may look up the certificate from an accepted source or reject if no path can be built. If multiple paths exist, the verifier selects a path compliant with its anchors and policies.

In mutual authentication, the same principles apply when the server verifies a client certificate. The server may use a separate trust store dedicated to identities of authorized users, devices, or workloads. This store can differ from the one used to verify public servers.

## 11. Common Mistakes

| Mistake | Risk | Control |
| --- | --- | --- |
| Trusting a root CA sent by the peer without independent verification | Peer can inject a CA it controls into the trust domain. | Use only trust anchors approved by the verifier and distributed via trusted channels. |
| Checking only signatures without checking the trust anchor | Self-signed forged chains can still be accepted. | Verify the path terminates at an accepted trust anchor. |
| Storing only serial number or subject to identify a CA | Risk of confusing distinct CAs or rotated keys. | Consider issuer context, issuing key, and trust chain. |
| Server omitting intermediate certificates | Recipient cannot build a path. | Send all required intermediate certificates. |
| Automatically trusting certificates downloaded from the network | Attacker can supply untrusted data or skew path building. | Use downloaded certificates only to assist path building; still perform full validation. |
| Picking whichever path is found first | Could traverse an unauthorized CA or violate policy. | Validate each path and accept only a policy-compliant path. |
| Failing to manage trust store lifecycle | Outdated or compromised anchors remain accepted. | Inventory, approve, monitor, and revoke anchors under formal procedures. |

## 12. Verifier Checklist

When designing or reviewing a certificate authentication workflow, confirm:

1. Trust anchors are established via independent, trustworthy sources.
2. The sender only supplies path-supporting certificates; sending a root does not grant trust on its own.
3. The trust store has a clear scope, owner, and policy.
4. The system distinguishes path building from path validation.
5. Paths are verified for signatures, validity periods, identity, purpose, CA constraints, and policies.
6. Missing intermediate certificates are handled per policy; downloaded data does not automatically become a trust anchor.
7. Multiple paths or cross-signed certificates are evaluated against anchors accepted by the verifier.
8. Additions, modifications, and removals of trust anchors are approved, logged, and monitored.
9. Proof of private key control is verified within the communication session.

The chain supplied by the authenticated party gives the verifier data to build a path. The anchors managed by the verifier define the trust basis of that path. Keeping these two responsibilities distinct prevents peers from dictating which CA the recipient must trust, while still supporting multiple CAs, multiple paths, and certificate changes throughout the PKI lifecycle.

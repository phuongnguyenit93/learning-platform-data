# Threat Modeling and Conditions for Trusting an Identity

Certificate-based authentication is often briefly described as checking the signature of a certification authority. That description is insufficient to decide whether an identity should be trusted. A valid signature only indicates that the certificate was signed by an issuer's key; the system must still determine whether the issuer falls within the trust policy, whether the certificate represents the exact identity needing authentication, whether the corresponding private key is controlled by the connecting party, and whether that identity qualifies in the current context.

A sound trust decision begins with a threat model: which assets need protection, who might attack, what capabilities they possess, and what risks the system will accept. Then, the authentication policy translates those assumptions into concrete verification conditions. This lesson presents those conditions at a conceptual level, applicable to server certificates, user certificates, devices, and services across diverse environments.

## 1. What Does a Certificate Prove?

A digital certificate is a digitally signed data structure, typically containing a public key, subject identifying information, issuer information, a validity timeframe, and usage restrictions. In the PKI model, the issuing authority (CA) uses its signing key to confirm the association between the public key and the identity or attributes recorded in the certificate.

A certificate does not contain the subject's private key. The private key must be kept secret by the subject or a system authorized to use the key. When authentication occurs, the party proving identity must perform a cryptographic operation showing they control the private key corresponding to the public key in the certificate. In a secure handshake protocol, this operation is typically bound to fresh connection session data to prevent simply replaying an old proof.

Therefore, three propositions must be separated:

1. **The certificate is cryptographically valid:** the certificate's signature and structure can be verified under the corresponding issuing key.
2. **The certificate is trusted per policy:** the certificate chain leads to a trust anchor configured or accepted by the verifying party, and satisfies policy constraints.
3. **The connecting party truly controls the key and represents the exact identity to authenticate:** that party proves control of the private key, and the identity in the certificate matches the authentication target.

A certificate with a valid signature issued by an untrusted CA does not qualify. A certificate signed by a trusted CA carrying another service's name also fails to authenticate the connecting service. And even when all certificate checks pass, the system still needs proof that the connecting party controls the private key.

## 2. Building a Threat Model

A threat model describes how an adversary might subvert an authentication decision or hijack the use of an identity. The goal is not to list every imaginable possibility, but to identify attack paths meaningful to the system and assumptions that must be protected.

### Assets to Protect

- **Identities:** domain names, service names, accounts, devices, users, or workloads that the system needs to recognize.
- **Private keys:** cryptographic evidence enabling subjects to prove control of an identity.
- **Access rights:** data, APIs, sessions, and actions granted after authentication.
- **Trust configuration:** trust stores, root CAs, issuance policies, identity mappings, and revocation rules.
- **Session integrity:** handshake data, identity info, and post-authentication exchanged content.

### Trust Boundaries

A certificate-based authentication system typically spans multiple trust domains:

- The subject owning or using the private key.
- The issuing CA and intermediate CAs in the certificate chain.
- The verifying party determining trust anchors and acceptance policies.
- Systems distributing trust stores, certificates, revocation info, and configuration.
- The transport network and endpoints participating in the connection session.
- The authorization system using the authentication outcome to allow or deny actions.

Do not assume all these domains share the same trust level. For example, a public CA may be accepted to authenticate Internet domain names, whereas internal workload identities are accepted only if the certificate chain originates from the organization's private CA and complies with internal issuance policies.

### Adversary Capabilities

During analysis, determine whether an adversary can eavesdrop on, modify, or redirect traffic; control a domain name or account; steal a certificate; obtain a private key; disrupt revocation checking services; or influence clients, servers, or the issuing system. An adversary merely observing the network has different capabilities from one who has gained administrative control of an endpoint or CA.

### Common Attack Scenarios

| Scenario | Adversary's Goal | Consequence if Checks Are Incomplete |
|---|---|---|
| Man-in-the-middle server spoofing | Direct the verifier to an adversary-controlled server | Users send data or credentials to the wrong server |
| Certificate issued for wrong identity | Obtain a certificate bearing another subject's name | Adversary can bypass name checks if only CA signature is checked |
| CA or CA key compromise | Create forged certificates with valid signature chains | Many identities can be spoofed within the affected CA's scope |
| Subject's private key stolen | Impersonate the legitimate subject | Certificate remains valid even though the key user is not the intended subject |
| Expired or revoked certificate | Continue using a credential that is no longer accepted | An identity that has lost right of use still authenticates |
| Trust store altered | Add an adversary-controlled CA or remove legitimate CAs | Trust decisions are redirected via configuration |
| Algorithm or protocol downgrade | Force both sides to use a weaker mechanism | Attackers gain opportunities to forge or break protections |
| Endpoint compromised | Use the legitimate endpoint's own session or key | Authentication succeeds yet the legitimate subject no longer controls actions |
| Replaying old proof | Reuse an observed authentication message | A new session may be mistaken for an authenticated session |

The threat model should state its scope clearly. For instance, if the private key is protected in extraction-resistant hardware, the risk of key theft may decrease; however, malware can still ask the device to sign data if it hijacks permission to use the device. A protective measure addresses a specific attack capability and does not eliminate all related risks.

## 3. Certificate Chains and Trust Anchors

A subject's certificate is typically verified via a certificate chain. The leaf certificate is signed by an intermediate CA; the intermediate CA may be signed by a higher-level CA; the process continues until a trust anchor configured or accepted by the verifying party is found.

A trust anchor is the verifier's starting point of trust, usually a root certificate or root public key installed through a trusted administrative channel. A self-signed root certificate does not automatically become trustworthy solely because its own signature is valid. Trust in a trust anchor derives from how it is selected, distributed, controlled, and updated.

```text
Connecting identity
        |
        v
Subject certificate (leaf)
        |
        v
Intermediate CA
        |
        v
Higher-level CA (if any)
        |
        v
Trust anchor accepted by verifying party
        |
        v
Trust policy and identity checks
        |
        v
Accept or reject
```

Building a certificate path requires checking signatures at each link, validity windows, CA constraints, path length limits, and applicable policies. An intermediate certificate must be permitted to issue other certificates; a subject certificate must be used for its permitted purpose. Not every set of certificates whose signatures link together forms an accepted path.

Points to verify include:

- The trust anchor is in the trust store of the specific application or environment performing authentication.
- The signature of each certificate in the path is valid under its issuer's key.
- Intermediate CA certificates are properly marked and constrained for the CA role.
- Name constraints, certificate policies, and path length constraints are honored where present.
- Subject certificates cannot be used to issue other certificates unless authorized.
- The path terminates at a trust anchor permitted for the current authentication target.

A system may have multiple trust anchors. Adding a CA to a trust store expands the domain of identities the system can accept, and therefore must be managed as a security change. Never add a CA merely to make a connection error disappear without verifying the CA's provenance and issuance scope.

## 4. Verifying Whether a Certificate Represents the Right Identity

A valid signature confirms the certificate was signed by the issuing key, but does not automatically confirm the certificate matches the target being connected to. The verifying party must compare the expected identity against the identity expressed by the certificate according to the rules for that identity type.

For server certificates, identity is typically checked via DNS names or IP addresses in Subject Alternative Name (SAN). The name requested by the caller must match an identity permitted by the certificate. Relying solely on the legacy Subject Common Name field may fail modern policy requirements. For user, device, or workload certificates, the identifier may be a URI, organizational ID, email address, or an attribute permitted by the certificate profile; the system must specify exactly which attribute is authoritative.

Do not match identities using arbitrary normalization operations. Clearly define handling for case sensitivity, trailing dots in domain names, internationalized names, IP addresses, wildcards, and aliases. Wildcards should be accepted only under specific scoping rules; a base domain and all subdomains must not be treated as equivalent unless policy permits.

For client or workload certificates, verifying the name in the certificate is only the first step. The verifying party typically needs to map the certificate identity to a known internal entity, such as an enrolled account, service, or device. Mapping must avoid confusion across duplicate identifiers, stale aliases, and identities belonging to different tenants.

For example, if a service needs to connect to `payments.example.internal`, the server certificate must be verified for that exact name under the protocol's naming policy. A certificate valid for `reports.example.internal` cannot be accepted merely because both were issued by the same CA. Conversely, a client workload's certificate might contain an identifying URI; the server must check that the URI belongs to an allowed namespace and maps accurately to an authorized workload.

## 5. Proving Control of the Private Key

Public certificates can be copied and distributed. Possessing only a copy of a certificate does not prove the connecting party is the legitimate subject. The connecting party must prove they can use the private key corresponding to the public key in the certificate.

In a handshake protocol, the verifier sends or participates in generating fresh session data. The party proving identity uses the private key to sign or perform the cryptographic operation specified by the protocol. The other side checks it using the public key in the certificate. Proof must bind to the current session, both parties' identities, and protocol parameters to prevent replay or transplanting proof into another session.

Questions to ask:

- Is the challenge or signed data sufficiently fresh and bound to the current session?
- Is the proof bound to the exact certificate and identity being verified?
- Does the protocol protect the integrity of algorithm and session parameter negotiation?
- Does the verifier check the proof before granting permissions or sending sensitive data?
- Is the private key confined to the scope of subjects permitted to use it?

If a private key is copied, an attacker can generate valid cryptographic proof. From the protocol's perspective, the signature still verifies; thus the system cannot distinguish the true subject from someone holding a copied key using the certificate alone. This is why private key protection, key-usage monitoring, access restriction, and revocation or replacement procedures when compromise is suspected are necessary.

Private keys can be protected via OS key stores, hardware security devices, TPMs, HSMs, or equivalent mechanisms depending on the environment. Using hardware does not automatically solve every risk: permission to invoke signing, extractability, backups, recovery, administrative controls, and monitoring still require review.

## 6. Checking Validity, Purpose, and Revocation Status

A certificate signed by a trusted CA with a matching identity may still no longer be acceptable. The verifying party must check timing conditions and usage scope.

### Validity Period

A certificate has validity start and end times. The verification timestamp must fall within this window per system rules. The verifying machine's clock must be synchronized and protected; clock skew can cause expired certificates to remain accepted or new certificates to be rejected. Never extend validity periods by ignoring time errors.

### Intended Usage

Key Usage and Extended Key Usage (EKU), along with related profile constraints, restrict how certificates and keys may be used. A certificate issued for document signing is not inherently valid for server authentication. CA certificates also have different conditions from end-entity certificates. The verifying party must require the right purpose and reject certificates lacking or mismatching that purpose per policy.

### Revocation

A CA or certificate management system may revoke a certificate prior to its expiration date—for example, when a private key is compromised, the subject leaves the organization, the certificate was misissued, or the service is decommissioned. Common mechanisms for distributing revocation status include Certificate Revocation Lists (CRLs) and the Online Certificate Status Protocol (OCSP). The protocol and deployment environment dictate how status is queried, cached, and handled when status cannot be retrieved.

It cannot be concluded that a certificate is still safe simply because it has not expired. A policy must be defined for when revocation status is unreachable:

| Policy When Status Is Unavailable | Behavior | Trade-off |
|---|---|---|
| Fail closed | Reject authentication when required status cannot be verified | Reduces risk of accepting revoked certificates, but can cause outages when status services fail |
| Fail open | Proceed based on remaining checks | Increases availability, but risks accepting revoked certificates while status cannot be checked |
| Bounded cache | Use previously retrieved status within a defined window | Reduces immediate network dependency, but introduces latency between revocation and cache expiration |

There is no single choice suitable for every system. Policy must be based on resource sensitivity, acceptable risk window, availability requirements, and operational reliability of revocation infrastructure. For high-risk systems, continuing to accept certificates when status cannot be checked must be carefully weighed.

## 7. Algorithms, Protocols, and Configuration Are Also Within the Trust Domain

A certificate chain may be valid by signature yet use algorithms that no longer meet security policy. The verifying party must enforce acceptance thresholds for signature algorithms, key sizes, key types, cryptographic parameters, and protocols. This policy must be updated as standards or security levels evolve.

Handshake protocols must protect algorithm and parameter negotiation. If an adversary can modify negotiation messages undetected, they may attempt to force both sides onto weaker mechanisms or corrupt the context of key proofs. Use analyzed protocols, configure secure versions, and avoid inventing custom authentication protocols without appropriate cryptographic expertise and review.

Trust configuration is also a sensitive asset. Trust stores, allowed CA lists, naming policies, revocation configuration, system clocks, and identity mappings can all alter decisions. These changes require access control, approval, logging, and auditability. A single misconfiguration can nullify all benefits of using certificates.

## 8. From Identity Authentication to Authorization

Authentication answers "which entity is participating?". Authorization answers "what is that entity allowed to do?". The two steps are related but do not substitute for one another.

After certificate authentication succeeds, the system typically maps certificate info to an internal identity and evaluates access policies. For example, a service's certificate may prove that workload `billing-worker` is connecting. That outcome does not mean the workload may read all data; it is only allowed to perform actions assigned to that identity within its designated environment and resource scope.

Authorization policies should apply the principle of least privilege, scoped by resource, action, environment, tenant, and identity lifecycle state. When a certificate is renewed, keys are rotated, or CAs change, identity mapping must maintain controlled continuity, avoiding inadvertently granting permissions to another subject simply due to similar name attributes.

A complete access decision can be modeled as follows:

```text
Certificate presented
        |
        v
Build and verify chain to trust anchor
        |
        v
Check validity, purpose, algorithms, revocation
        |
        v
Match expected identity
        |
        v
Verify private key control in session
        |
        v
Map to internal identity
        |
        v
Evaluate authorization policy
        |
        v
Allow or deny action
```

If any mandatory step fails, the system must handle it per published policy. Never turn an authentication failure into a high-privilege default identity or allow continuation without recording the reason.

## 9. Context-Specific Application Examples

| Context | Identity to Authenticate | Key Additional Conditions |
|---|---|---|
| Client accessing a website | Server name requested by user | SAN matches name, chain leads to trusted CA, certificate matches server purpose, and key proven in session |
| Service calling service via mutual TLS | Client and server identities | Both sides verify peer certificates; client identity mapped to authorized workload or account |
| Device joining corporate network | Enrolled device identity | Certificate tied to device record, key protected, device and certificate status remain accepted |
| User using personal certificate | User identity | Identity bound to verified enrollment process, key protection, lost-device control, and revocation on status change |
| Internal system using private CA | Service or workload in organization namespace | Trust anchor distributed under control, restricted issuance profile, names and permissions mapped to right environment |

These contexts use the same PKI principles but do not necessarily share the same trust store or policy. Accepting a public CA for Internet servers does not imply accepting that CA for internal client identities. Policies must reflect true organizational boundaries and authentication goals.

## 10. Trust Decision Workflow

When a certificate is presented, the verifying party can evaluate it in the following sequence:

1. **Identify the target:** which server, user, device, or workload is being authenticated; where does the expected identifier come from?
2. **Build the path:** find a valid certificate chain to a trust anchor permitted for this target.
3. **Cryptographic verification:** check signatures, structure, CA constraints, and algorithm policies along the entire path.
4. **Check scope:** verify validity period, Key Usage, EKU, names, certificate policies, and related constraints.
5. **Check status:** evaluate revocation per policy, including behavior when status services are unavailable.
6. **Verify connecting subject:** require proof of private key control bound to the current session.
7. **Map identity:** translate the identifier in the certificate to an internal entity in the right namespace and tenant.
8. **Separate authorization:** evaluate the requested action against access policy, least privilege, and identity status.
9. **Log and monitor:** record results, rejection reasons, trust store changes, issuance, renewal, revocation, and key usage events per audit requirements.

Not every system executes these steps in the same component or at the same moment. However, the responsibility for each step must be clear and verifiable. When authentication fails, diagnostic info should be sufficient for operations to investigate without exposing sensitive data or enabling adversaries to probe internal configuration.

## 11. Questions to Answer in a Threat Model

Before deploying certificate-based authentication into production, the design team should have concrete answers to the following questions:

- Which assets and actions require protection via certificate identities?
- Which identities are accepted, and who has authority to confirm the binding between identity and public key?
- Through which channel are trust anchors distributed and updated? Who can add or remove CAs?
- To what extent can an adversary control DNS, the network, accounts, endpoints, CAs, or key management systems?
- Using which attribute and matching rules does the system check the exact expected identity?
- Is proof of key control bound to the current session and replay-resistant?
- When a key is compromised, a device is lost, personnel leave, or a workload is deleted, how fast are certificates and permissions revoked?
- If CRL or OCSP is unreachable, does the system fail open, fail closed, or use bounded caching?
- Who is responsible for renewal, key rotation, expiration monitoring, and handling misissued certificates?
- Which permissions does an authentication outcome map to, and how is it ensured that successful authentication does not lead to excessive privilege?
- Are logs and alerts in place for anomalous issuance, trust store changes, repeated verification failures, and abnormal key usage?

If a question directly impacting a trust boundary cannot be answered, record it as an assumption or design gap. Never mask gaps by expanding the set of trusted CAs or skipping a verification step.

## 12. Practical Conclusion

A certificate-based identity should only be trusted when there is sufficient basis that the certificate chain ends at an accepted trust anchor; all signatures, CA constraints, and algorithms satisfy policy; the certificate is valid, unrevoked per applicable rules, and issued for the right purpose; the identity in the certificate matches the authentication target; the connecting party proves control of the private key in the current session; and the outcome is mapped to the right internal identity before granting permissions.

Threat modeling guides the required verification depth, how keys are protected, how revocation operates, and how to respond when a trust domain is compromised. A certificate is one part of an authentication system. Final assurance depends on the entire chain of issuance, distribution, verification, key management, configuration, and authorization throughout the identity lifecycle.

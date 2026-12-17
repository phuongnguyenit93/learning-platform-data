# Configuring the Server Chain and CA Store for Accepting Client Certificates

In mutual TLS (mTLS), both parties authenticate using certificates. The client verifies the server certificate to know it is connecting to the right service; the server verifies the client certificate to know which identity or workload is requesting a connection. Consequently, mTLS configuration requires preparing two trust components with distinct roles: **the server certificate chain presented to the client** and **the CA store the server accepts when checking client certificates**.

The server chain helps the client build a path from the server's leaf certificate to a trust anchor trusted by the client. The server-side CA store defines which CAs may act as trust anchors when verifying client certificates. These two configurations are related but cannot substitute for one another. A CA being trusted by the client for server authentication does not automatically mean the server should trust that CA for client authentication.

This lesson explains how to prepare the server certificate chain, select and distribute trusted CAs for client authentication, check certificate paths in mTLS, and manage trust store changes. The content applies to general security systems, independent of programming language and deployment platform.

## 1. Two Authentication Directions in mTLS

In standard TLS, the client typically authenticates the server. With mTLS, the server also requires the client to present a certificate and prove control of the corresponding private key.

~~~text
Client                                          Server
   |                                               |
   |------------ ClientHello --------------------->|
   |                                               |
   |<----------- ServerHello ----------------------|
   |<----------- Certificate (server) -------------|
   |<----------- CertificateVerify (server) -------|
   |<----------- Finished -------------------------|
   |                                               |
   | Check server chain using                      |
   | client's trusted CA store                     |
   |                                               |
   |<----------- CertificateRequest --------------|
   |                                               |
   |------------ Certificate (client) ------------>|
   |------------ CertificateVerify (client) ------>|
   |------------ Finished ------------------------>|
   |                                               |
   | Server checks client chain using              |
   | CA store configured for client auth           |
   |                                               |
   |========== mTLS channel established ===========|
~~~

The diagram illustrates the conceptual roles. Exact message ordering depends on the TLS version and handshake flow. Key takeaways:

- The server presents its certificate and the intermediate CA certificates needed for the client to build a path.
- The client verifies the server certificate based on its own trust store.
- The server requests the client certificate and checks that certificate's path based on the server-side trust policy.
- Each side must verify the peer's proof of private key possession per the protocol.

## 2. Distinguishing Certificate Chains from Trusted CA Stores

Two concepts are frequently confused:

| Component | Who Supplies or Manages It? | Role |
|---|---|---|
| Server certificate chain | Server sends during handshake | Provides the leaf certificate and intermediate CA certificates needed to build a path |
| Client's trusted CA store | Client or organization managing client | Defines accepted trust anchors when verifying the server |
| Trusted CA store for client authentication | Server or organization managing service | Defines accepted trust anchors when verifying client certificates |
| Server key/identity store | Server operations team | Holds server private key and matching certificate so the server proves its identity |
| Client key/identity store | Client management team | Holds client private key and matching certificate so the client proves its identity |

**A certificate chain is presented data; a trust store is configuration defining what is trusted.** A server cannot make its own certificate trustworthy simply by sending along a root certificate. The client must have the trust anchor installed or approved through an independent trusted channel.

Similarly, a client sending its certificate chain does not force the server to accept the issuing CA. The server needs its own trust policy for client identities permitted to connect.

## 3. Preparing the Server Certificate Chain

A typical chain consists of:

1. **Server certificate (leaf/end-entity):** contains the server's identity, public key, and usage attributes.
2. **Intermediate CA certificates:** certificate of the CA that signed the server certificate; multiple intermediate tiers may be needed.
3. **Trust anchor:** root CA or trust point independently configured by the client.

~~~text
Client
  Trusted CA Store
       |
       v
    Root CA  <---------------- Installed trust anchor
       |
       | signs
       v
Intermediate CA
       |
       | signs
       v
Server certificate <--------- Server sends leaf
       |
       +---------------------- Server sends intermediate
~~~

In standard configurations, the server sends the leaf certificate along with the required intermediate certificates. The Root CA usually does not need to be sent because the client already has the corresponding trust anchor. Sending a root cannot replace installing the root via a trusted channel.

### Intermediate Certificates Must Be Complete

If the server omits an intermediate CA, the client may fail to build a path even if the leaf certificate was validly issued by the CA. Some clients might have cached intermediates or mechanisms to fetch missing certificates, but you should not rely on such behavior.

The server should send exactly the intermediates required along the expected path. Do not send an excessive or unrelated set of certificates, as that can make path building ambiguous and complicate troubleshooting.

### Certificate Ordering

The chain is typically presented from the leaf certificate to the intermediate closest to the leaf, then to higher-level intermediates. The verifying party must still build and validate the path according to issuer relationships, signatures, and policies; do not rely blindly on message certificate order.

### Checking the Server Leaf Certificate

Before deploying, confirm:

- The SAN contains the DNS name or IP address clients actually use to connect.
- The certificate is within its validity period.
- Key Usage and Extended Key Usage permit server authentication per the applicable profile.
- Algorithms and key parameters comply with policy.
- The certificate is signed by an appropriate CA and a chain can be built to the expected trust anchor.
- The corresponding private key is kept secure and the server can use it to produce handshake proofs.

Do not use Subject CN as a default replacement for SAN when verifying server hostnames. Identity must be matched according to current protocol rules and policies.

## 4. Building the CA Store for Accepting Client Certificates

The CA store for client authentication (client-authentication trust store) contains or references the trust anchors the server accepts when building paths from client certificates. This is a security decision: each CA added can become a source of identities accepted by the system within its configured scope.

A well-designed CA store should:

- Contain only CAs approved for the group of clients or workloads needing to connect.
- Prefer internal CAs or dedicated CAs with clear issuance scope when the system requires internal identities.
- Have an owner, justification for trust, usage scope, and review period.
- Be distributed through a trusted governance process.
- Have procedures for adding, replacing, and removing trust anchors.
- Be separated by environment, service, tenant, or sensitivity level when needed.

Do not put all public CAs or all enterprise CAs into the client trust store simply because it makes connections succeed more easily. CAs trusted more broadly than needed increase the number of sources capable of issuing certificates the server accepts.

### Selecting CAs Based on Identities to Accept

Before adding a CA, answer:

1. Which organizations, device groups, or workloads are permitted to connect?
2. Which CA is authorized to issue certificates for those identities?
3. Does the CA have appropriate identity-verification policies?
4. Which SANs or attributes may appear in certificates issued by that CA?
5. Can scope be restricted using Name Constraints, certificate policies, or application checks?
6. Who approves adding the CA and who is responsible for reviewing it?

An internal CA can issue certificates for many subject types. If a server only needs to accept certificates of a specific group of services, trusting the CA alone is insufficient; additional checks on identity, profile, EKU, and application policy are needed.

## 5. A Trust Store Is Not a Private Key Store

A common configuration mistake is confusing the store holding trusted CAs with the store holding the local identity's private key.

| Store | What Does It Contain? | What Is It Used For? |
|---|---|---|
| Trust store | Accepted CA certificates or trust anchors | Verify certificates presented by peers |
| Key store/identity store | Private key and identity certificate of the component itself | Prove the component's own identity to peers |
| Certificate chain bundle | Leaf and related intermediates | Present the required path during the handshake |

An mTLS server may need both:

- Server private key and certificate to authenticate to clients.
- Trust store containing accepted CAs to verify client certificates.

An mTLS client may also need both:

- Client private key and certificate to authenticate to the server.
- Trust store containing accepted CAs to verify the server certificate.

These two stores have different purposes, access permissions, and lifecycles. Do not put private keys into a trust store or assume installing a CA certificate in the identity store suffices to establish trust.

## 6. How Does the Server Check the Client Certificate Chain?

When a client sends a certificate, the server must build a path from the leaf to a trust anchor in the CA store configured for client authentication.

Conceptual steps:

1. Parse the leaf certificate and intermediates sent by the client.
2. Identify the issuer and locate the matching parent CA certificate.
3. Use AKI/SKI and name information to assist issuer selection; do not treat them as proof of trust.
4. Verify the signature of every certificate in the path.
5. Check Basic Constraints, Key Usage, CA limits, and other constraints.
6. Verify that the path terminates at a trust anchor accepted by the server.
7. Check validity period, revocation status, algorithms, and certificate policies.
8. Check the client authentication purpose via EKU and profile.
9. Verify that the client proves control of the private key in the TLS session.
10. Map the verified identity to application access permissions.

The client can send the leaf and intermediates, but cannot choose the server's trust anchor. Trust anchors come from the verifying party's configuration.

### Client Certificate EKU and Key Usage

Client certificates used in mTLS must align with client authentication under the profile and policy. Commonly check:

- Whether Key Usage permits the required signature operation.
- Whether Extended Key Usage permits TLS client authentication.
- Whether name constraints or policies apply to CAs in the path.
- Whether the identity in the SAN or organization-specified attribute maps to a valid principal.

Do not accept every certificate from a CA merely because the signature is valid. A CA may issue certificates for many purposes, and the application must confirm the certificate is used in the right role.

## 7. CertificateRequest and Suggested CA Lists

In TLS, the server can send `CertificateRequest` to ask the client to authenticate with a certificate. The message can contain information about accepted CAs or hints regarding suitable certificates.

CA information in `CertificateRequest` helps the client pick a certificate likely to be accepted by the server. However, this list:

- Does not automatically install CAs into the client's trust store.
- Does not prove the server actually trusts a CA if server-side verification is misconfigured.
- Does not replace path, signature, EKU, and policy checks.
- Is not an application access control list.

A client may hold multiple certificates. It must choose a certificate matching the request, target identity, intended usage, and organizational policy. If no suitable certificate exists, the client may send an empty list or fail to complete authentication as permitted by the protocol; the server decides whether to continue or reject based on policy.

## 8. Mapping Client Certificates to Application Identities

Validating the certificate path only shows the certificate was issued through an accepted CA chain and meets verification conditions. The application must still determine which account, service, or device the certificate represents.

Attributes usable for mapping:

- SAN URI or workload identifier per profile.
- SAN DNS for a managed named service or device.
- SAN email or user identifier if issuance policy permits.
- Subject or organizational attributes according to standardized rules.
- Custom organizational extensions, if clearly defined and verified.

Prefer identifiers that are stable, unique, and verified by the certificate issuance workflow. Avoid mapping solely on an arbitrary CN string or a field that multiple subjects can share.

After mapping, the application enforces authorization:

| Authentication Outcome | Example Authorization Decision |
|---|---|
| Certificate belongs to reporting service | Allow reading reporting data |
| Certificate belongs to payment service | Allow calling payment APIs within granted scope |
| Certificate belongs to managed device | Allow accessing registered device-management channel |
| Valid certificate, identity unmappable | Deny application access or require additional registration |

Do not grant permissions solely because a certificate was signed by a trusted CA. CA trust and business permissions are two separate decisions.

## 9. Separating Trust Stores by Service and Environment

An organization may run multiple mTLS services with different client groups. Sharing one large trust store across all services can allow a CA trusted in one scope to be accepted in another.

Example:

~~~text
Organization PKI
      |
      +-----------------------+
      |                       |
      v                       v
CA for workloads         CA for devices
      |                       |
      v                       v
Internal Service A       Device Management Gateway
Trust store A            Trust store B
      |                       |
Accepts Group A          Accepts Device Group
~~~

Trust store separation can be done by:

- Production, testing, and development environments.
- Services or API groups.
- Tenants or partner organizations.
- Identity types: workload, device, user.
- Sensitivity levels and permission scopes.

Each trust store needs an owner, purpose, approved CA list, and update workflow. If a CA is compromised, separation helps bound the blast radius and remove trust anchors in a targeted manner.

## 10. Changing and Rotating Trusted CAs

CAs can change keys, certificates, hierarchy structures, or retire. Trust stores must therefore be managed as security assets with a lifecycle.

A trust anchor change process may include:

1. Identify the current CA and reason for change.
2. Independently verify the new CA certificate and new public key via a trusted governance channel.
3. Evaluate the identity scope the new CA is authorized to issue.
4. Approve the change and define the transition window.
5. Distribute the new trust anchor to servers needing to verify client certificates.
6. During transition, trust both old and new CAs simultaneously only with a clear plan, time bound, and risk assessment.
7. Test clients already issued certificates from the new CA and verify paths work.
8. Remove the old CA once no valid certificates or dependencies require it.
9. Record the outcome, owner, and audit evidence.

Do not remove the old CA too early while legitimate clients still use certificates issued by it. Nor keep the old CA indefinitely after it is no longer needed, because old trust anchors continue expanding the accepted scope.

### Compromised Old CA

If a CA key issuing client certificates is exposed, deleting a single client leaf certificate is insufficient. The server must evaluate and revoke trust for the affected CA or CA certificate, update status, and potentially migrate to a new CA. Remediation must consider hierarchy structure, cross-signing, and remaining trust anchors.

If a compromised CA remains in the trust store, the server can continue accepting forged certificates signed with the exposed key. Propagation time of trust store updates is therefore a critical part of incident response.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Server sends only leaf certificate | Client lacks intermediates to build path | Send all required intermediates |
| Sending root CA expecting client to trust it | Root sent over the same connection does not establish a trust anchor | Distribute root via trusted governance channel |
| Using server trust store for client auth without review | May accept broader CAs than needed | Create a trust store with explicit client-authentication scope |
| Using one trust store for all services | A CA may be accepted outside expected scope | Separate by service, environment, or tenant |
| Confusing trust store with identity keystore | Missing configuration for one of the two authentication directions | Manage trust anchors and local private keys/certs separately |
| Accepting certificates just because CA is in trust store | Skips EKU, identity, revocation, and authorization | Verify full path and policy |
| Treating CA list in CertificateRequest as trust anchor | Confuses certificate-selection hints with trust config | Maintain independent trust stores on each side |
| Not checking SAN of server certificate | May connect to a server with an inappropriate name | Match target name against SAN |
| Not sending client intermediates | Server cannot build path | Client provides required chain as needed |
| Trusting partner CA without identity constraints | Partner may issue certificates for out-of-scope principals | Enforce profiles, name constraints, or mapping checks |
| Removing old CA before migration completes | Legitimate clients are rejected | Maintain transition plan and certificate inventory |
| Keeping old CA after it is no longer needed | Unnecessarily expands trust scope | Review and remove trust anchors on schedule |

## 12. Illustrative Scenario: Service Accepting Only Internal Workloads

A data service requires all clients to authenticate via mTLS. The organization operates an internal CA dedicated to issuing workload certificates. The server must accept registered services, without accepting arbitrary certificates issued by public CAs or other enterprise CAs.

Deployment workflow:

1. The PKI team verifies and approves the internal root CA dedicated to workload certificates.
2. Operations distributes the root certificate to the service's client-authentication trust store over a trusted governance channel.
3. The server is configured to present its own leaf certificate and required intermediates.
4. When a workload connects, the server requests a client certificate.
5. The workload sends its leaf and matching intermediate; it proves private key control in the session.
6. The server builds a path to the internal root CA and checks signatures, validity, revocation, EKU, and constraints.
7. The application reads the verified workload identifier and maps it to specific API permissions.
8. Logs record the principal, serial/fingerprint, verification outcome, and access decision.

If a workload is no longer authorized to access, the organization can revoke the certificate, disable the identity, or remove application permissions per procedure. If the issuing CA is compromised, the organization must evaluate trust anchors and migrate CAs, rather than only blocking one leaf certificate.

## 13. Server Chain and CA Store Deployment Checklist for mTLS

**Server Chain**

- [ ] Server has a leaf certificate with a SAN matching the name clients use.
- [ ] Certificate is valid and has an appropriate server authentication purpose.
- [ ] Server private key is protected and can generate handshake proofs.
- [ ] Server sends all required intermediates.
- [ ] Root CA is trusted by clients via an independent channel.
- [ ] Chain has been tested against expected trust stores and policies.

**CA Store for Accepting Client Certificates**

- [ ] Allowed client identity groups are clearly defined.
- [ ] Only CAs approved for that scope are added.
- [ ] Client-authentication trust store is separated from the identity store holding private keys.
- [ ] Policies exist to check EKU, Key Usage, SAN, validity, revocation, and CA constraints.
- [ ] Clients send sufficient intermediates required to build paths.
- [ ] Verified identities map to application permissions.
- [ ] Trust stores are separated by service, environment, or tenant where needed.

**Operations and Changes**

- [ ] Owners, approval workflows, and trust anchor inventories exist.
- [ ] Processes exist to add, rotate, and remove CAs.
- [ ] Transition plans prevent disrupting legitimate clients.
- [ ] Emergency procedures exist when a CA or key is compromised.
- [ ] Monitoring tracks path-building failures and client-certificate verification errors.
- [ ] Logs contain no private keys or authentication secrets.

## 14. Key Principles to Remember

In mTLS, the server presents its certificate chain for the client to verify; simultaneously, the server maintains a separate CA store to verify client certificates. The presented chain supplies the certificates needed to build a path, whereas the trust store defines the trust anchors accepted by the verifier. Both authentication directions must be designed, distributed, and operated independently.

A secure deployment must send complete intermediates, install trust anchors via trusted channels, constrain accepted CAs by identity group, verify certificate purpose and status, and map identities to application permissions. Managing trust stores across their lifecycle helps systems maintain legitimate connectivity while controlling trust scope when CAs or identities change.

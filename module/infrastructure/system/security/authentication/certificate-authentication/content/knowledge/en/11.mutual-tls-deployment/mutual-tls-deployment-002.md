# Establishing Mutual Trust Between Administrative Domains

When two independent organizations or administrative domains need to communicate over mutual TLS (mTLS), each party must verify the other's identity. Domain A needs controlled trust in certificates issued by Domain B; simultaneously, Domain B needs a separate configuration to verify Domain A's certificates. Establishing a TLS connection successfully only proves that the cryptographic steps of the session completed. It does not by itself prove that both parties agreed on the right identities, trust scope, or business permissions.

**Mutual trust does not mean both sides must trust all of each other's CAs, certificates, or identities.** Each domain must define accepted trust anchors, permitted certificate types, identity namespaces, intended purposes, revocation handling, and rules for mapping identities to local permissions. The two verification directions may use different configurations because each side has its own risks, resources, and policies.

This lesson explains how to design trust relationships between administrative domains, choose PKI federation models, exchange and verify trust anchors, configure mTLS per direction, manage identities and permissions, and operate and test the setup. The content falls within general security, independent of programming language and deployment platform.

## 1. Administrative Domains and Trust Boundaries

An administrative domain is a scope in which an organization or unit has authority to manage identities, CAs, certificate policies, devices, and operational procedures. Two domains may belong to two different organizations, two member companies, an organization and a vendor, or two units with independent security responsibilities.

Each domain typically has:

- One or more CAs issuing certificates.
- Its own trust anchor store and verification policy.
- Its own identity space for users, services, devices, or workloads.
- Issuance, renewal, revocation, and incident response processes.
- Separate authorization and audit rules.
- Owners responsible for shared connections and data.

For example, Domain A operates a payment service; Domain B operates a reconciliation service. Both domains need to send data to each other via mTLS. A must verify the client certificate presented by B; B must also verify A's client certificate if B receives connections from A. Each side should only trust the CAs and identity types needed for the agreed communication.

### Trust Boundaries Do Not Coincide with Network Boundaries

Two systems may reside in the same private network yet belong to two different administrative domains. Conversely, two systems communicating over the Internet may belong to the same organization and be managed under a single shared trust domain.

IP addresses, VPN connections, network location, or service port reachability should not be treated as proof of identity. mTLS adds certificate-based authentication and proof of key control; permission decisions still need to rely on verified identities and resource policies.

## 2. "Mutual" Means Two Independent Verification Decisions

In an mTLS session, both sides may present certificates. However, verification in each direction has separate configurations and responsibilities:

- When A is the TLS client and B is the TLS server, A verifies B's server certificate; B verifies A's client certificate.
- When B initiates a new connection to A, the roles reverse: B verifies A's server certificate; A verifies B's client certificate.
- Within a specific connection, each side must check the peer certificate against the trust store and policy corresponding to its role.

| Verification Direction | Certificate Presenter | Verifying Party | Question |
|---|---|---|---|
| A verifies B | B presents server certificate | A | Does the certificate represent the exact service B that A intends to connect to? |
| B verifies A | A presents client certificate | B | Does the certificate represent an authorized client or workload A permitted to connect? |
| B verifies A in a new connection | A presents server certificate | B | Is B connecting to the exact endpoint of A? |
| A verifies B in a new connection | B presents client certificate | A | Is client B permitted to call service A? |

A configuration allowing A to trust B's CA for server certificate verification does not automatically make B trust A's CA for client certificate verification. Both sides must configure both directions if business workflows require connections initiated from both sides.

Even within the same handshake, A trusting B's server certificate does not mean A has granted access to every client certificate issued by B. PKI trust and authorization are two distinct decisions.

## 3. Defining Goals and Scope Before Exchanging Trust Anchors

Before importing a partner's CA into a trust store, the two domains must agree on communication goals and the trusted scope.

Questions to answer:

1. Which service of A needs to communicate with which service of B?
2. Which side initiates connections and which side accepts them?
3. Do we need to verify server certificates, client certificates, or both?
4. Do certificates represent users, servers, devices, or workloads?
5. Which CAs or certificate profiles are accepted?
6. Which identifiers are permitted to appear in the SAN?
7. Which local principal is the verified identity mapped to?
8. Which actions and resources are permitted?
9. Who is responsible for renewal, revocation, CA replacement, and incident handling?
10. Does the trust relationship have an expiration or termination condition?

The agreement should explicitly identify services and purposes, rather than making a broad statement like "A trusts B." A connection meant for data reconciliation should not automatically be usable for administrative access, transaction signing, or calling arbitrary internal APIs.

### Trust Scope Matrix

Scope can be documented per direction:

| Attribute | Domain A Accepts from B | Domain B Accepts from A |
|---|---|---|
| CA / trust anchor | CA B approved for the specific service | CA A approved for the specific service |
| Certificate type | Client certificate of workload B | Client certificate of workload A |
| Namespace | Registered URI or SAN belonging to Domain B | Registered URI or SAN belonging to Domain A |
| Purpose | Client authentication | Client authentication |
| Resources | A's reconciliation API | B's data-ingestion API |
| Relationship term | Per A-B agreement | Per A-B agreement |
| Owners | A point of contact and B point of contact | B point of contact and A point of contact |

This table defines the policy scope, not an allowlist for every certificate issued by the respective CA.

## 4. PKI Federation Models

There are multiple ways to establish a trust relationship. No single model fits every organization.

### 4.1. Bounded Trust Anchor Exchange

Each domain installs the other domain's trust anchor or a dedicated CA reserved for the partnership. Each side retains control over its own CAs and issuance policies.

Advantages:

- Simple, easy-to-understand structure.
- No need to merge CA systems.
- Can be scoped to a dedicated CA or certificate group.

Limitations:

- Requires managing trust anchor distribution and replacement on both sides.
- Trusting an overly broad root may cause the recipient to inadvertently accept certificates beyond its needs.
- Trust relationships can become difficult to govern as the number of partners grows.

This model works well when the number of domains is small and certificate scope can be clearly bounded.

### 4.2. Dedicated Partner CA

Each domain can create a dedicated intermediate CA or issuing CA to issue certificates used in cross-domain connections. The trust anchor may still be an existing root, while issuance policy is separated.

Advantages:

- Separates partner certificates from internal certificates.
- Allows dedicated profiles, validity periods, EKU, Name Constraints, and approval workflows.
- When terminating the relationship, the dedicated CA branch can be handled with less impact on other services.

Limitations:

- Requires managing an additional CA and CA key.
- Constraint configurations must be verified by the relying party.
- A dedicated CA still poses risks if its key or issuance process is compromised.

### 4.3. Cross-Certification

Cross-signing creates a linking CA certificate between two PKI domains. It can help build a path from a certificate in one domain to a trust anchor already accepted by the other domain.

Cross-signing does not automatically make two domains trust every certificate from each other. Each side still needs to verify paths, CA constraints, policies, purposes, and namespaces. Cross-certification also increases path-building complexity and can create multiple alternative paths.

It should only be used when there is a clear interoperability need, cross-domain governance, and a teardown plan when the relationship ends.

### 4.4. Bridge CA or Intermediary Federation Model

A Bridge CA can help connect multiple independent PKI domains without requiring every domain to exchange direct trust with all others. Each domain establishes a policy-governed relationship with the bridge.

This model can reduce direct links when the number of domains is large, but the bridge becomes a high-impact component. Strict governance over the bridge's scope, policies, operations, and incidents is required. A failure at the bridge can affect multiple domains.

### 4.5. Federation via Identity Service or Trust Federation

Some systems use identity federation services to exchange signed assertions or tokens, while mTLS protects the transport channel and authenticates workloads. In this case, PKI and federation play complementary roles:

- mTLS certificates verify the endpoint or workload at the connection layer.
- Federated assertions or tokens can describe the user or permissions according to a separate protocol.
- The application must still verify the issuer, audience, expiration, signature, and principal mapping.

Successful mTLS should not be treated as proof that a user assertion or business permission is valid.

## 5. Securely Exchanging and Verifying Trust Anchors

Trust anchors are security configuration data. If a domain installs a forged root or the wrong CA, it may accept certificates issued by an unauthorized party.

The exchange process should include:

1. The issuing domain provides the CA certificate or trust anchor details over an agreed channel.
2. The receiving domain verifies the fingerprint or public key over an independent channel.
3. Both sides confirm Subject, issuer, serial, validity period, algorithms, Basic Constraints, Key Usage, and scope.
4. Determine whether that CA is used as a trust anchor or only as an intermediate supporting path building.
5. Check certificate policy and purpose.
6. Obtain approval from an authorized party in the receiving domain.
7. Distribute to the trust store of the right application or service.
8. Re-verify the actual configuration and record the version.

Do not trust a root merely because its self-signed signature is valid. A self-signed signature proves consistency with the key in the certificate, not trustworthy provenance. The fingerprint must be confirmed over an independent authenticated channel, such as a signed exchange process or registered PKI contacts.

### Do Not Import the Partner's Entire Trust Store

Each side should add only the trust anchors required for the approved relationship. Importing a partner's entire CA store can significantly expand the trust scope and cause unrelated certificates to be accepted.

Also distinguish between distributing intermediates for path building and adding a CA as a trust anchor. Do not promote an intermediate to a trust anchor just to work around a missing-chain error.

## 6. Cross-Domain CA Constraints and Certificate Profiles

Both domains need to agree on a minimum certificate profile so the verifying side knows which certificates can be used in the cross-domain relationship.

Key attributes:

- **Basic Constraints:** identifies whether a certificate acts as a CA.
- **Key Usage:** restricts key operations; CAs signing certificates need appropriate rights, while leaf certificates need matching purposes.
- **Extended Key Usage:** distinguishes server authentication from client authentication when required by the profile.
- **Subject Alternative Name:** contains verified identifiers, such as DNS-ID or URI-ID.
- **Name Constraints:** restricts the namespaces a subordinate CA is allowed to certify.
- **Certificate Policies:** specifies issuance policies and assurance levels.
- **Validity:** limits the time window in which a certificate is accepted.
- **Algorithms and parameters:** must meet the cryptographic policies of both sides.

### Namespaces Must Avoid Collisions

Two domains may use the same display names, service codes, or internal hostnames. If the receiver only compares a generic name string, identities may be mismapped.

Use namespaces that distinguish origin, such as workload URI identifiers belonging to a domain or verified DNS names belonging to an administrative domain. The receiver must verify the SAN according to protocol rules and map it to a registered internal principal.

Do not rely on CN, IP address, or peer-asserted names to determine identity. Attributes in the certificate must be checked against the profile and authoritative issuance source.

### Do Not Allow Partner CAs to Issue Out of Scope

If a Domain B CA is accepted for workload verification, Domain A needs to restrict the permitted certificate types and namespaces. This can use dedicated CAs, Name Constraints, policy OIDs, identifier allowlists, or additional application-layer checks.

These controls must be enforced by the verifying side. A paper agreement does not block out-of-scope certificates if the trust store and application do not enforce checks.

## 7. Configuring mTLS per Direction

After agreeing on the PKI and profile, each domain configures verification by role.

### When A Connects to B

1. A resolves endpoint B from configuration or a trusted service catalog.
2. A establishes TLS and receives B's server certificate.
3. A builds and validates the path to the approved trust anchor for B.
4. A checks B's validity, revocation, EKU, SAN, and reference identifier.
5. B requests a client certificate according to policy.
6. A presents workload A's client certificate and proves control of the private key during the handshake.
7. B validates A's certificate path and status against the trust store dedicated to client identity.
8. B maps A's identity to a local principal and evaluates resource permissions.
9. Only after both authentication and authorization pass does B allow the operation.

### When B Connects to A

Follow the same procedure with reversed roles and policies. B verifies A's server certificate; A verifies B's client certificate.

The two domains do not need to use the same CA or the same profile, but they must agree on the attributes required for interoperability. If A only receives connections from workload B, A may trust only the dedicated CA issuing client certificates for workload B. If B needs to verify A's server, B may use a different trust anchor or profile.

### General Sequence Diagram

```mermaid
sequenceDiagram
    participant WA as Workload A
    participant SA as Service A
    participant SB as Service B
    participant WB as Workload B

    Note over SA,SB: Two domains with separate trust stores and policies

    WA->>SB: TLS connection + client certificate A
    SB-->>WA: Server certificate B
    WA->>WA: Verify B using A's trust store
    SB->>SB: Verify client A using B's trust store
    SB->>SB: Map principal A and check permissions
    SB-->>WA: Allow or deny

    WB->>SA: TLS connection + client certificate B
    SA-->>WB: Server certificate A
    WB->>WB: Verify A using B's trust store
    SA->>SA: Verify client B using A's trust store
    SA->>SA: Map principal B and check permissions
    SA-->>WB: Allow or deny
```

The diagram shows two independent communication directions. In a given deployment, A and B might not need to open new connections in both directions; however, if both directions exist, each direction must be configured, tested, and monitored separately.

## 8. Separating Certificate Authentication from Authorization

A valid certificate answers that the peer controls the corresponding key and that the certified identity complies with the verification policy. It does not by itself grant access to resources.

After verifying the certificate, the application should construct a normalized principal from trusted attributes. Mapping must consider:

- Issuing domain or issuer.
- Verified SAN or identifier.
- Subject type: user, device, service, or workload.
- Certificate purpose and profile.
- Subject status in the directory or identity management system.
- Whether the partnership relationship is still active.
- Permissions granted for specific resources and actions.

For example, A may accept workload B's certificate to call the data-ingestion API, but only allow principal `partner-b/reconciliation-agent` to submit reconciliation data. Other certificates issued by the same CA B do not automatically receive permission to call administrative APIs.

### Minimum Rules

- Do not grant permissions solely because the certificate chain terminates at a partner CA.
- Do not map every certificate from a CA to the same high-privilege account.
- Do not use Subject or CN as a principal without stable identifier rules.
- Restrict permissions by service, action, resource, and environment.
- Check permission status on every request or via a cache with an appropriate TTL.
- Log the verified principal and authorization decision.

## 9. Managing Trust Stores and CA Changes

Each domain must manage its trust store under a change-control process. Changes include adding roots, removing roots, replacing intermediates, cross-signing, rotating CA keys, or changing issuance profiles.

Before adding a trust anchor:

- Verify provenance and fingerprint over an independent channel.
- Identify the exact applications and verification directions that will use it.
- Restrict CA scope and namespaces.
- Obtain approval from security owners and service owners.
- Test path building and representative certificates.
- Record the trust bundle version and effective timestamp.

Before removing a trust anchor:

- Identify certificates and services still dependent on it.
- Check offline, backup, and third-party systems.
- Migrate certificates or paths to the new CA.
- Confirm no valid connections still depend on the old root.
- Have an appropriate rollback plan, except in cases of root compromise.
- Monitor for errors after removal.

### Emergency Changes

If a partner CA key is compromised, the receiving domain must evaluate all dependent certificates and paths. It may be necessary to distrust the CA, block connections, revoke certificates, require reissuance, and replace trust anchors. A compromised CA should not be kept merely to maintain compatibility.

If only a single workload's key is exposed, its certificate can be revoked or the corresponding principal disabled without necessarily removing the entire partner root. The decision depends on the incident scope and the trustworthiness of the CA.

## 10. Cross-Domain Revocation and Certificate Status

Both domains need to agree on how certificate status is checked. Options may include CRL, Delta CRL, OCSP, OCSP stapling, or status mechanisms specified by the profile.

Determine:

- Who publishes CRL or OCSP responses?
- Which party is responsible for reaching the status source?
- Which certificates must be checked: leaf, intermediate, or both per policy?
- What is the maximum freshness window?
- When the responder or distribution point is unavailable, does the system fail closed or apply bounded exceptions?
- Who notifies and handles incidents when a certificate is revoked?
- How is emergency revocation information communicated between the two domains?

Unknown status must not be treated as good status. For high-privilege communication or sensitive data, policy generally requires sufficiently fresh status and strict handling when verification is not possible. If stale cache is allowed for a limited window, the duration, scope, and exception approver must be defined.

### Revocation vs. Local Privilege Disabling

Certificate revocation and disabling permissions in the application are related but distinct actions. If a principal is suspected of abuse, the receiving party may need to block the principal immediately in the authorization store while requesting the CA to revoke the certificate. Do not wait for the next CRL cycle if the risk requires immediate blocking.

## 11. Trust Governance and Mutual Responsibilities

A cross-domain mTLS relationship requires an operational agreement, not just exchanging CA files. Both parties should have clear contacts and responsibilities.

| Topic | Responsibilities to Agree On |
|---|---|
| Business owner | Connection purpose, shared data, and services |
| PKI owner | CAs, trust anchors, profiles, and certificate policies |
| Key management | Key protection, usage rights, backup, and key-compromise response |
| Connection operations | Endpoints, TLS policy, certificates, and monitoring |
| Identity management | Namespaces, principal mapping, and account/workload status |
| Authorization | Resources, actions, and granted permissions |
| Revocation | Response times, notifications, and blocking procedures |
| Changes | CA upgrade schedules, certificate rotation, and trust bundle updates |
| Incidents | 24/7 contacts or appropriate emergency channels, notification scope |
| Relationship termination | Certificate revocation, trust anchor removal, permission cleanup, and completion confirmation |

### Trust Agreement

The agreement document should specify at least:

- Identities and owners of both domains.
- Services, endpoints, and connection directions.
- Accepted trust anchors and CAs.
- Certificate profiles, EKU, SAN, and algorithms.
- Revocation checking methods and freshness requirements.
- Identity mapping and permission rules.
- Term, renewal, and termination conditions.
- Change and notification processes.
- Incident response procedures and response times.
- Audit evidence to be exchanged.

Signing an agreement should not be treated as a substitute for technical controls. System policies must enforce the exact scope agreed upon.

## 12. Certificate and Key Lifecycle in Cross-Domain Relationships

Partner certificates must be managed from enrollment to revocation. A certificate that is still temporally valid after the partnership has ended must still not be accepted.

Events to handle:

- Workload registration or decommissioning.
- Service owner changes.
- Private key rotation.
- Certificate expiration or reissuance.
- Intermediate or root CA changes.
- Partnership scope changes.
- Compromise of a domain or non-compliance with policy.
- Termination of the cross-domain agreement.

When reissuing a certificate, verify that the identity and permissions are still accurate; do not assume old details remain valid. When a domain ceases cooperation, revoke or disable associated certificates, remove application permissions, delete dedicated trust anchors if no longer needed, and confirm endpoints no longer accept the old peer.

### Short-Lived Certificates

Short-lived certificates can reduce the window during which a credential can be abused if revocation propagation is slow. However, short lifetimes do not replace status checks or permission management. Ensure the issuance system can renew securely without creating outages when services cannot obtain a new certificate.

## 13. TLS Termination, Proxies, and Identity Propagation

In architectures with load balancers, gateways, or proxies, identify where mTLS is performed. The component terminating TLS is the one directly verifying the peer certificate in that session.

If a gateway verifies the client certificate and forwards the request to a backend, the backend needs to know the verified identity came from a trusted gateway. The principal can be passed over a protected internal channel, provided external clients are prevented from sending or overwriting identity metadata.

Requirements:

- The gateway accepts only approved trust anchors and profiles.
- The gateway thoroughly checks the chain, SAN, EKU, status, and policies.
- Client-supplied identity headers or metadata must be stripped or overwritten.
- The backend trusts metadata only from an authenticated gateway permitted to propagate identity.
- The gateway-to-backend connection has its own authentication if trust boundaries require it.
- Logs must distinguish the direct TLS peer from the forwarded principal.

With TLS passthrough, the final endpoint is the party verifying the certificate. Do not assume a proxy has verified anything when it is merely forwarding TLS bytes.

## 14. Common Mistakes When Establishing Mutual Trust

| Mistake | Consequence | Control |
|---|---|---|
| Both sides import all of each other's CAs | Trust scope broader than needed | Accept only dedicated CAs/profiles |
| Assuming one-way trust automatically becomes mutual | One handshake direction fails or goes unverified | Configure and test each direction separately |
| Treating a trusted CA as authorization | Any certificate issued by the CA could get overly broad permissions | Map principals and assign permissions by specific identity |
| Not constraining namespaces | Identity collisions or spoofing across domains | Clear SAN/URI namespaces and origin checks |
| Not verifying root fingerprint | Installing a forged or wrong CA | Confirm via independent channel |
| Sharing one trust store across all applications | Applications accept unnecessary CAs | Scope trust stores by purpose and domain |
| Ignoring partner revocation | Compromised certificates continue to be accepted | CRL/OCSP and local principal blocking |
| No incident contacts | Slow revocation or CA replacement | Communication agreements and incident SLAs |
| Proxy forwarding self-asserted headers | Client identity spoofing | Trust metadata only from an authenticated proxy |
| Not removing trust when cooperation ends | Trust relationship persists unintentionally | Offboarding process and removal verification |
| Thinking a valid certificate is sufficient | Peer can call out-of-scope resources | Authorize by action and resource |

## 15. Cross-Domain Testing Matrix

Testing must cover each verification direction, identity type, and lifecycle scenario.

| Scenario | Setup | Expected Result |
|---|---|---|
| A verifies server B | B presents certificate with valid chain and SAN; CA B is trusted by A for that purpose | A verifies successfully |
| B verifies client A | A presents client certificate matching a profile accepted by B | B verifies successfully |
| Only A→B trust configured | A trusts CA B, B does not yet trust CA A | Only the configured direction works; do not assume mutual |
| Certificate from unauthorized CA | Peer presents certificate issued by out-of-scope CA | Rejected |
| Out-of-namespace SAN | CA is trusted, but identifier does not belong to partner namespace | Rejected |
| Wrong-purpose EKU | Certificate only has serverAuth but is used as client identity | Rejected per profile |
| Revoked certificate | CRL/OCSP reports revoked | Rejected and logged |
| Unknown status | Unable to fetch sufficiently fresh data | Apply policy; do not treat as good |
| Valid certificate, unauthorized principal | TLS authenticates successfully, application lacks permission | Operation denied at authorization |
| Private key mismatch | Peer fails to prove key control | Handshake fails |
| Forged root or wrong fingerprint | Trust anchor does not match approved version | Do not install and reject |
| Intermediate exceeds constraints | PathLenConstraint or Name Constraints violated | Invalid path |
| Partner CA rotation | New trust bundle deployed according to plan | Only accept new paths after verification |
| Partner decommissioned | Relationship terminated, old certificate or principal remains | Block permissions and remove trust per process |
| Proxy forwarding identity | External header attempts to spoof principal | Gateway strips/overwrites; backend trusts only gateway |
| TLS session resumed | Old session persists after permissions change | Session lifetime and invalidation policy limit risk |

### Separate Tests for Each Direction

Create two independent test suites:

- A as client, B as server: A verifies server B; B verifies client A.
- B as client, A as server: B verifies server A; A verifies client B.

Each suite must include success cases, wrong CA, wrong SAN, wrong EKU, expired, revoked, unknown status, wrong key, and unauthorized principal. Do not test a single successful connection and conclude the mutual relationship is complete.

## 16. Phased Deployment Process

A deployment plan may include:

1. **Relationship initiation:** identify owners, purpose, services, and data exchanged.
2. **Risk assessment:** determine identity types, permissions, impact, and assurance level.
3. **Finalize PKI model:** choose direct trust anchor, dedicated CA, cross-certification, or bridge/federation.
4. **Agree on profile:** define EKU, SAN, namespace, algorithms, validity, and revocation checking.
5. **Exchange trust anchors:** verify fingerprints over an independent channel and approve in both domains.
6. **Configure per direction:** establish separate trust stores and server/client policies.
7. **Map identities and permissions:** create specific principals, restrict resources and actions.
8. **Test in a bounded environment:** verify both directions and negative cases.
9. **Monitored rollout:** open access per service or workload group.
10. **Reconciliation and operations:** monitor certificates, revocation status, handshake errors, and trust changes.
11. **Periodic review:** confirm owners, scope, CAs, profiles, and permissions are still needed.
12. **Relationship termination:** revoke credentials, disable principals, remove trust anchors, and confirm no connections remain allowed.

Start with a narrow-scope service and low-sensitivity data to validate the model. Once trust boundaries and operations are confirmed, expand per approval. Do not push a trust anchor organization-wide before knowing which applications will use it.

## 17. Mutual Trust Governance Checklist

Before putting a relationship into production, confirm:

1. Both domains and business owners are identified.
2. Purpose, services, data, and connection directions are documented.
3. Each verification direction has an explicit trust store and policy.
4. Trust anchors are verified over an independent channel.
5. Only required CAs and profiles are accepted.
6. SAN or URI namespaces of each domain are unambiguous.
7. EKU, Key Usage, Name Constraints, and Certificate Policies are appropriate.
8. Certificate chains, validity, and revocation status are checked.
9. Certificate identities map to specific local principals.
10. Authorization is restricted by resource and action.
11. Proxies or TLS terminators have explicit verification responsibilities.
12. Contacts exist for renewal, CA replacement, revocation, and incidents in both domains.
13. Trust bundle versions and deployment evidence are recorded.
14. Relationship term or termination conditions exist.
15. Both directions and rejection cases have been tested.
16. An offboarding process exists to remove trust and permissions when cooperation ends.

## Conclusion

Establishing mutual trust between administrative domains is the process of agreeing on and enforcing verification boundaries between independent parties. Each domain must define partner trust anchors, CAs, profiles, namespaces, certificate status handling, and identity mapping. In mTLS, the two verification directions must be configured separately; one-way trust does not automatically create mutual trust.

A valid certificate only confirms identity within the accepted PKI scope. The application must still map the identity to a local principal and check permissions for each resource and action. Managing trust anchors over independent channels, constraining CAs, checking revocation, managing changes, and maintaining relationship-termination processes allow two domains to communicate securely without extending trust beyond what is needed.

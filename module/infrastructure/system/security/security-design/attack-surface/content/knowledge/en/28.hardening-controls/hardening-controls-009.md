# Encryption in Transit

Encryption in transit protects data while it travels between components, devices, services, network zones, or organizations. The objective is to prevent unauthorized parties from reading contents, detect tampering on the wire, and verify endpoints under the chosen trust model. Channels to inspect include browser to web server, API client to gateway, service-to-service, database connections, message brokers, remote administration, file transfers, email, backup transfers, cloud management APIs, and site-to-site links.

Within the attack surface, data may traverse multiple hops and trust boundaries. HTTPS at the edge does not prove traffic behind a proxy is encrypted; a VPN does not guarantee applications verify servers; a private network does not stop privileged network insiders from reading plaintext traffic. Identify the entire path, where data is decrypted, actual protocols, endpoint identities, key lifecycles, and fallback paths.

The goal is to choose appropriate encryption mechanisms per flow, enforce peer authentication, eliminate weak protocols, manage certificates/keys, protect every necessary hop, and test runtime state. Encryption in transit must be paired with authentication, authorization, data minimization, logging, and network segmentation.

## 1. What Is Encryption in Transit?

Encryption in transit protects data moving across networks or communication channels. Mechanisms can reside at the transport layer like TLS, the network layer like IPsec, or the application layer via payload encryption. Each layer carries different protection scope and trust boundaries.

Every flow should answer:

- What data is transmitted and what is its sensitivity?
- Which endpoints are source and destination?
- How many hops, proxies, gateways, or brokers exist?
- Which protocol protects each hop?
- Does the client verify the server's identity?
- Does the server need to verify the client?
- How are keys/certificates issued and rotated?
- Where is data decrypted?
- Are there plaintext fallbacks or legacy protocols?
- Can logs, traces, and error handlers store payloads after decryption?

Encryption protects the channel within the bounds of the protocol and implementation. It does not protect data once a legitimate endpoint decrypts it, nor does it decide which principals may read or alter the data.

## 2. Threat Model for Data in Transit

Common threats:

- Passive eavesdropping: third parties intercepting traffic.
- Active interception: attackers sitting between two endpoints.
- Tampering: modifying payloads or metadata.
- Impersonation: spoofing servers, clients, or services.
- Downgrade: forcing peers onto weak protocols/ciphers or plaintext.
- Replay: replaying old messages or requests.
- Misrouting: redirecting traffic to wrong endpoints.
- Key compromise: stealing private keys, session keys, or credentials.
- Plaintext exposure: data decrypted at proxies, logs, or intermediate services.

The threat model must account for internal networks, Wi-Fi, ISPs, cloud provider networks, shared clusters, partner links, VPN endpoints, support access, and intermediate services. Never assume private traffic is safe.

## 3. Encryption, Integrity, and Authentication

Three properties often travel together yet address distinct problems:

| Property | Goal | Common Mechanisms |
|---|---|---|
| Confidentiality | Unauthorized parties cannot read contents | TLS, IPsec, payload encryption |
| Integrity | Detect data modification | AEAD, MAC, signatures |
| Authentication | Verify peer or sender | Certificates, PSKs, tokens, signatures |

An encrypted tunnel without endpoint verification can create a secret channel straight to an attacker. A valid signature does not necessarily hide contents. Server-authenticated TLS verifies the server yet does not authenticate the end user or grant business permissions.

## 4. Transport, Network, and Application-Layer Encryption

| Layer | Examples | Scope |
|---|---|---|
| Transport | TLS, QUIC with TLS 1.3 | Protects connection between two endpoints |
| Network | IPsec tunnel | Protects IP traffic between gateways/hosts |
| Application | Payload encryption, message-level encryption | Protects content across multiple intermediate hops |
| Link | Wi-Fi WPA3, link encryption | Protects a specific physical/link segment |

Layers can be combined. For instance, IPsec protects site-to-site, TLS protects APIs, and application-level encryption protects a field proxies should not read. Define which layer handles peer authentication and where keys live.

## 5. Mapping Data Paths and Encryption Boundaries

A system typically has multiple encryption termination points:

```mermaid
flowchart LR
    C[Client] -->|TLS| E[Edge gateway]
    E -->|TLS or mTLS| A[Application service]
    A -->|TLS| D[Database]
    A -->|TLS| B[Message broker]
    B -->|TLS| W[Worker]
    W -->|TLS| X[External API]
    E -. audit .-> L[Security telemetry]
    A -. audit .-> L
```

At each hop, record protocol, endpoint identity, trust store, key owner, termination point, and whether payloads exist in plaintext at intermediate processes. Include replication, backups, retry queues, archives, connectors, admin connections, and failover paths.

Do not draw only a client-to-server diagram if a gateway, service mesh, or broker actually decrypts and re-encrypts traffic. Every TLS termination point is a trust boundary requiring assessment.

## 6. TLS for Web and APIs

Browsers, mobile apps, and API clients typically use HTTPS. Ensure clients validate certificate chains and hostnames, servers enforce modern protocols/ciphers, and all endpoints share the same minimum policy.

Review:

- TLS 1.3 preferred; TLS 1.2 retained only for controlled compatibility.
- SSL, TLS 1.0, and TLS 1.1 disabled on standard endpoints.
- Certificate SAN matches the hostname clients connect to.
- Clients do not disable certificate or hostname verification.
- Plaintext HTTP is redirected or rejected per policy.
- No secondary API endpoints run over HTTP.
- HSTS applied to browser domains when appropriate.
- API gateways, origin servers, and health endpoints are all included.

HTTPS does not prevent XSS, SQL injection, or application logging leaks after decryption. Combine channel protection with endpoint security and authorization.

## 7. TLS for Service-to-Service

East-west traffic can traverse multi-tenant clusters, shared nodes, VPC peering, or networks managed by multiple teams. Server-authenticated TLS or mTLS protects channels and verifies workloads against trust policies.

Controls:

- Distinct identities per workload or trust boundary.
- Certificate SAN/URI SAN maps accurately to service identity.
- Clients verify server certificates and hostnames.
- mTLS when mutual authentication is needed.
- Authorization still enforced after handshake.
- Separate trust domains across dev, staging, and production.
- Check for traffic bypassing the service mesh or sidecars.
- Automate certificate and trust bundle rotation.

Do not share one certificate or private key across all services. Never treat mTLS as authorization; a valid workload must still be limited to scoped APIs and resources.

## 8. TLS Termination and Re-Encryption

TLS termination occurs when a load balancer, reverse proxy, ingress, or API gateway decrypts traffic. From that point, data may be handled in plaintext before re-encryption.

Models:

- End-to-end TLS all the way to the application endpoint.
- Edge termination with plaintext backend.
- Termination followed by re-encryption to the backend.
- TLS passthrough without decrypting application data at the proxy.

Review:

- Is the proxy permitted to read payloads?
- Do backend hops carry sensitive data?
- If re-encrypting, is the backend certificate verified?
- Does the proxy log request/response bodies?
- Are identity/forwarded headers set only by trusted proxies?
- Can backends be called directly, bypassing edge policies?

If a plaintext hop is accepted, document the trust boundary, network segmentation, access controls, and justification. Never label edge termination as end-to-end encryption.

## 9. Certificate Chains and Hostname Verification

Certificates attest endpoint identity within a trust model. Clients must validate the chain to an accepted trust anchor, validity dates, purpose, and hostname.

Requirements:

- SAN includes the exact target DNS name or IP.
- Intermediate certificates are served completely.
- Trust stores have managed, reviewed sources.
- EKU/key usage matches server or client authentication.
- Certificates are neither expired nor revoked per policy.
- Private CAs are trusted only within necessary scopes.
- Never use trust-all callbacks or skip hostname verification.
- Never arbitrarily add root CAs simply to silence handshake errors.

A certificate with a valid signature yet wrong hostname must still be rejected. Clients must verify the actual hostname used to connect, even behind proxies or service discovery.

## 10. Private Keys, Session Keys, and Key Lifecycle

Private keys authenticate or sign; session keys protect traffic post-handshake. Both are sensitive yet follow different lifecycles.

Controls:

- Store private keys in appropriate secret managers, KMS, or HSMs.
- Restrict export/read access and separate keys by service/environment.
- Use non-exportable keys whenever possible.
- Never commit keys to source control or bake them into container images.
- Protect certificate issuance and renewal accounts.
- Rotate keys on signs of compromise or per policy.
- Limit session and session-ticket lifetimes.
- Maintain procedures to revoke certificates and update trust bundles.

Never log private keys, session secrets, or tokens. If a key is compromised, examine captured traffic, issued certificates, and all replicas/backups holding the key.

## 11. Mutual TLS and Client Authentication

mTLS requires both client and server to verify each other's certificates. It fits service-to-service, partner APIs, device identities, and some administrative environments.

Design:

- Client CAs are managed and scoped tightly.
- Client certificates have clear identity mappings.
- Servers check chain, validity, EKU, and revocation per policy.
- Certificate identities map to principals.
- Authorization restricts actions/resources.
- Rotation includes overlap windows and consumer verification.
- Separate trust domains and CAs when required.

Do not grant identical permissions to every certificate issued by a broad CA. A valid certificate proves identity under trust policy only; authorization still requires its own policy.

## 12. IPsec, VPNs, and Private Connectivity

IPsec VPNs or private connectivity protect traffic between sites, hosts, or network gateways. They serve branch links, data centers, cloud interconnects, and partners.

Review:

- Peer identity and authentication methods.
- IKE/IPsec versions, ciphers, and key exchange.
- Are tunnel routes and traffic selectors constrained?
- Is split tunneling approved?
- Does route propagation expand network reachability beyond intent?
- How do key/certificate rotation and failover operate?
- Are tunnel logs and rekey failures monitored?

VPNs protect traffic inside the tunnel only; they do not authenticate application servers or end users. When a tunnel terminates at a gateway, traffic behind the gateway must be protected under its own threat model.

## 13. SSH and Remote Administration

SSH secures remote shells, file transfers, and administrative tunnels. Host keys must be verified and user keys managed.

Controls:

- Use maintained SSH versions and algorithms.
- Prefer key/certificate authentication with MFA where applicable.
- Protect private keys and restrict agent forwarding.
- Restrict root login and shared accounts.
- Use audited bastion/jump hosts.
- Limit source networks and command capabilities.
- Rotate/revoke keys when users or devices leave the organization.
- Manage `known_hosts`/host certificates to detect spoofed servers.

SSH encryption does not ensure an operator holds proper authorization. Require named identities, authorization, policy-compliant session recording, and access reviews.

## 14. Database, Cache, and Storage Connections

Databases, caches, search engines, object storage, and replication endpoints routinely hold sensitive data. Encrypt client connections, replication, and administrative access alike.

Review:

- TLS enabled and enforced on the server where required.
- Drivers verify CA chains and hostnames.
- Never use trust-all options or skip certificate validation.
- Replication, backup, restore, and admin connections are protected.
- Client credentials are excluded from logged connection strings.
- Connection pools handle certificate/key rotation gracefully.
- Legacy clients do not silently fall back to plaintext.

Connecting to a database over a private IP still requires TLS if the threat model calls for it. Private subnets do not replace encryption.

## 15. Message Brokers and Event Streaming

Producers, brokers, and consumers span multiple hops; messages may be persisted, retried, replicated, or replayed. Protection must cover both network and storage.

Controls:

- TLS/mTLS on producer-to-broker, broker-to-consumer, and replication links.
- Authentication and ACLs by principal/topic.
- Encryption at rest for log segments, queues, DLQs, and archives.
- End-to-end payload encryption if brokers should not read contents.
- Avoid putting secrets unnecessarily in headers, topic names, or payloads.
- Inspect connectors and bridges crossing trust domains.
- Rotation must not break existing consumers reading retained messages.

Hop-level TLS does not stop broker operators from reading messages once decrypted by the broker. If brokers must not inspect payloads, use application/message-level encryption with keys managed by consumers.

## 16. Email, File Transfers, and Document Exchange

Email and file transfers traverse multiple mail relays, gateways, storage systems, and partners. Distinguish transport encryption from content encryption.

Review:

- SMTP/IMAP/POP3 use TLS/STARTTLS per policy.
- No plaintext fallback for sensitive connections.
- MTA-STS or DANE where appropriate for email domains.
- SFTP/HTTPS or managed transfers instead of plaintext FTP.
- Partner certificates/host keys are verified.
- File encryption or secure portals for data needing end-to-end protection.
- Download links carry expirations, authentication, and auditing.

TLS between two mail servers does not mean email is encrypted end-to-end to the recipient's mailbox. For highly sensitive content, consider message/document-level encryption.

## 17. Webhooks and Partner Integrations

Webhooks frequently traverse the Internet to organizational or partner endpoints. HTTPS protects the channel, yet sender verification and replay protection are still required.

Controls:

- Require HTTPS and certificate validation.
- Verify signatures/HMACs or provider-supported authentication mechanisms.
- Validate timestamps and event IDs to prevent replay.
- Rotate signing secrets and verify key IDs.
- Limit payload sizes and request rates.
- Never log signing secrets or full sensitive payloads.
- Never fetch payload-controlled callback URLs without SSRF protections.
- Ensure outbound webhooks to partners also verify TLS peers.

IP allowlists can serve as a supplementary layer, not a replacement for signatures and authentication. Never disable certificate verification when a partner integration hits a chain error.

## 18. Cloud Private Endpoints and Service Connectivity

Clouds offer private endpoints, service endpoints, private links, or peering to reduce Internet exposure. They constrain network paths, yet do not necessarily encrypt every hop or verify application identities.

Review:

- Does the private endpoint point to the right service/account/region?
- Can DNS mappings be altered or misconfigured via split-horizon?
- Is TLS still used at the application protocol?
- Do clients verify service certificates/hostnames?
- Do cross-account/private service trusts have owners and policies?
- Does peering or transit gateway traffic route outside intended scope?
- Do management endpoints have public fallbacks?

Private connectivity and TLS complement each other. Never treat private IPs or private DNS as proof of a trusted endpoint.

## 19. IoT, Edge, and Constrained Devices

Resource-constrained devices may use TLS/DTLS, certificates, PSKs, or custom protocols. Risks include shared keys, hardcoded unrotatable certificates, and outdated firmware lacking modern algorithms.

Controls:

- Unique identities per device or small groups with clear trust boundaries.
- Protect private keys/PSKs inside secure elements where possible.
- Vendor-supported secure TLS/DTLS versions and ciphers.
- Certificate renewal and device decommissioning.
- Secure boot and firmware update verification.
- No shared default credentials.
- Segmented device networks and restricted egress.
- Replacement plans for unsupported devices.

If a device cannot support adequate encryption, isolate its network, limit data and connectivity, place a protective gateway in front, and schedule a time-bound replacement plan.

## 20. STARTTLS and Downgrade Protection

STARTTLS upgrades an initially plaintext connection to TLS. If a client continues in plaintext when the upgrade fails, attackers can force a downgrade.

Controls:

- Mandate TLS for sensitive connections.
- Verify certificates/hostnames after upgrading.
- Never fall back to plaintext upon validation failure.
- Monitor TLS upgrade failures and plaintext sessions.
- Apply domain/peer policies for email and directories.
- Inspect semantics of each protocol and client implementation.

Not all STARTTLS clients behave identically. Check runtime configurations and actual logs instead of only confirming the server advertises STARTTLS.

## 21. Application-Level Encryption and End-to-End Protection

Application-level encryption protects payloads before entering intermediate brokers, proxies, or storage. It helps when intermediate services do not need to read contents.

Design:

- Identify fields/payloads needing encryption.
- Use authenticated encryption such as AEAD.
- Manage separate keys by tenant, data class, or purpose.
- Bind context such as tenant, message ID, and schema version into authenticated data where appropriate.
- Grant decrypt permissions only to authorized consumers.
- Maintain key rotation and re-encryption strategies.
- Never use homegrown encryption or unauthenticated modes.

Payload encryption complicates search, filtering, and incident recovery. Choose scope per threat model; avoid blind encryption that breaks access governance or data deletion.

## 22. Protocol and Cipher Policies

Policies must reflect actual protocol versions, cipher suites, key exchanges, and libraries.

Principles:

- Prefer TLS 1.3; retain TLS 1.2 for controlled compatibility.
- Disable SSL, TLS 1.0, and TLS 1.1 on standard endpoints.
- Use AEAD and modern key exchanges.
- Avoid NULL, EXPORT, RC4, DES/3DES, and weak configurations.
- Ensure forward secrecy when supported by the protocol.
- Disable TLS compression.
- Keep TLS libraries and firmware maintained and patched.
- Require exceptions with owner, compensating controls, and expiry for legacy devices.

Do not copy one cipher string across every platform. Verify semantics and support across web servers, JVMs, OSes, database drivers, appliances, and managed services.

## 23. Certificate Issuance, Renewal, and Trust Stores

The certificate lifecycle covers issuance, distribution, deployment, renewal, rotation, revocation, and retirement.

Review:

- Who can request and approve certificates?
- Do SAN, EKU, and key usage match the intended purpose?
- How are CA accounts and signing keys protected?
- Are ACME/DNS credentials narrowly scoped?
- How are trust stores updated and distributed?
- Do renewal failures trigger alerts?
- Have all replicas loaded the new certificate?
- How are old certificates and trust anchors revoked?

Expired certificates cause outages; wrong issuers or SANs enable impersonation. Monitor runtime certificates rather than just newly generated files.

## 24. Key Rotation and Compromise

Key rotation must remain compatible with active sessions, retained messages, older clients, and running replicas.

Plans require:

- Key owner and consumer inventory.
- Rotation triggers, overlap windows, and deployment order.
- Distribution mechanisms for new trusts/keys.
- Verification that all endpoints switched over.
- Revocation/disabling of old keys.
- Handling of caches, session tickets, and connection pools.
- Recovery steps if rollout fails.

On key compromise, do not merely generate a new key. Identify issued certificates/tokens, captured traffic, backups, artifacts, and every copy of the key that could have been used.

## 25. Downgrades, Fallbacks, and Legacy Compatibility

Fallbacks can turn an expected encrypted connection into plaintext or a weak protocol when negotiation fails.

Review:

- Do clients retry over HTTP/FTP/plaintext after TLS errors?
- Are legacy listeners left running in parallel?
- Do proxies switch backends to HTTP when health checks fail?
- Can protocol versions be downgraded by clients?
- Do legacy exceptions have expirations and owners?
- Are alerts triggered when negotiated versions change?

Failing closed suits many sensitive flows, yet availability and recovery must still be designed. Never silently degrade security protections just to keep a service up.

## 26. Logging, Telemetry, and Plaintext Exposure

Encryption terminates at endpoints where data can appear in memory, logs, traces, crash dumps, WAFs, APMs, or support bundles.

Controls:

- Redact credentials, tokens, cookies, and sensitive data.
- Do not log request/response bodies by default.
- Protect crash dumps and diagnostic files.
- Restrict who can view plaintext at proxies/gateways.
- Monitor negotiated protocols, ciphers, peer identities, and handshake failures.
- Alert on certificate expiry, issuer changes, and plaintext fallbacks.
- Audit who has TLS inspection or traffic export privileges.

Telemetry should capture metadata needed for investigation without storing secrets or full payloads unless for an explicitly approved purpose.

## 27. Encryption in Transit for the Control Plane

Management APIs, identity endpoints, orchestration APIs, secret managers, KMS, CI/CD, and admin consoles typically carry high privileges. Protecting the control plane requires special care.

Review:

- Admin clients verify TLS peers.
- Management endpoints have no HTTP/plaintext fallback.
- mTLS or strong client authentication where applicable.
- Federation/token endpoints enforce exact issuers and audiences.
- Connections between control planes and controllers are encrypted.
- Audit sinks and log exports are protected.
- Support/vendor connections are scoped and time-bound.

A control plane running TLS can still be compromised if credentials leak via URLs or logs. Pair channel protection with identity and access controls.

## 28. Network Segmentation and Encryption

Segmentation restricts paths; encryption protects contents traveling those paths. Both address different risks.

Design:

- Separate management, workload, data, and user networks.
- Restrict routes and egress to necessary destinations.
- Use TLS/mTLS on traffic crossing risky boundaries.
- Use IPsec/VPNs for site links per threat model.
- Restrict lateral movement between subnets/clusters.
- Verify certificates even when traffic traverses private links.
- Monitor for remaining plaintext flows.

Never cite a VPN as a reason to skip TLS for APIs or databases. If a gateway decrypts a tunnel, traffic behind the gateway requires its own policies.

## 29. Legacy Systems and Compensating Controls

Older devices or software may lack support for modern protocols, certificate validation, or key rotation.

When immediate replacement is impossible:

- Isolate the network and allow only necessary peers.
- Place a protective gateway/proxy at the boundary.
- Restrict data types and access privileges.
- Block access from the Internet or general user subnets.
- Monitor traffic and authentication.
- Assign an owner, exception expiration, and replacement plan.
- Test that gateways do not introduce plaintext bypasses.

Compensating controls do not turn weak protocols into secure ones. Document residual risk and remediation deadlines.

## 30. Encryption-in-Transit Inventory

Inventories must link data flows with protocols, endpoint identities, keys, and termination points.

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Flow | Flow ID, purpose, owner, classification | Identify flow |
| Source/destination | Service, hostname, port, environment | Identify endpoints |
| Path | Proxy, gateway, broker, tunnel, backend hops | Identify every hop |
| Protocol | TLS/IPsec/SSH/STARTTLS/application encryption | Protection mechanism |
| Policy | Version, cipher profile, fallback | Baseline |
| Identity | Certificate, issuer, SAN, mTLS principal | Peer verification |
| Key | Key reference, owner, storage, rotation | Secret management |
| Termination | TLS endpoint, plaintext processing point | Trust boundary |
| Lifecycle | Renewal, expiry, revocation, exception | Lifecycle |
| Monitoring | Handshake, protocol, expiry, alerts | Detection |
| Evidence | Last scan, test, observed_at | Verification |

Example record:

```yaml
flow_id: orders-api-to-database
purpose: read-order-records
owner: orders-platform
classification: confidential-business-data
source:
  service: orders-api
  environment: production
destination:
  service: orders-database
  hostname: orders-db.internal.example.invalid
  port: 5432
transport:
  protocol: TLS
  minimum_version: TLSv1.2
  preferred_version: TLSv1.3
  hostname_verification: required
  client_authentication: workload_identity
trust:
  ca_reference: approved-private-ca-bundle
  key_reference: vault://orders/prod/db-client-key
topology:
  intermediaries: []
  termination: database-endpoint
governance:
  config_source: protected-iac
  exception: none
monitoring:
  handshake_audit: enabled
  expiry_alert: enabled
```

Values are illustrative only. Never store private keys or secret values in inventories; store references, certificate metadata, and policy evidence only.

## 31. Scoped Testing of Encryption in Transit

Testing must specify source, destination, all hops, protocols, clients, and permitted actions. Use test endpoints or read-only checks on authorized flows.

Plans should document:

- Flow ID, source/destination, port, and owner.
- Data classification and trust boundaries.
- Expected protocol/version/cipher policies.
- Certificate/CA identities and hostnames.
- TLS termination and backend hops.
- Whether read-only checks or sandbox/maintenance-window changes apply.
- Prohibition on capturing sensitive payloads or production keys.
- Limits on requests, duration, and handshake rates.
- Stop conditions, rollback, and contacts.
- Evidence recording metadata without plaintext.

Verification steps:

1. Reconcile flows and topology with inventory.
2. Check negotiated protocol/version/cipher on each hop.
3. Verify certificate chains, SANs, hostnames, and trust anchors.
4. Check mTLS/client authentication where applicable.
5. Confirm TLS termination and backend re-encryption.
6. Confirm no plaintext listeners or out-of-policy fallbacks exist.
7. Test STARTTLS, VPN, or SSH peer validation per protocol.
8. Verify logs/traces exclude payloads or credentials.
9. Test certificate expiry, renewal, and rotation in staging.
10. Verify private endpoints do not drop TLS requirements.
11. After remediation, repeat tests and update the inventory.

Never use packet captures to collect real payloads out of scope, disable certificate verification to make tests pass, or test downgrades that disrupt production.

## 32. Responding to Weakened Encryption in Transit or Compromised Keys

When discovering plaintext flows, wrong certificates, key compromises, or downgrades, identify affected flows and timeframes.

Procedure:

1. Identify flow, endpoint, protocol, certificate/key reference, and timestamp.
2. Preserve handshake telemetry, config history, network logs, and change records.
3. Determine transmitted payload/data classes and hops capable of reading plaintext.
4. Block plaintext/fallbacks or isolate endpoints per runbook.
5. Revoke compromised certificates/keys or trust relationships.
6. Issue new keys/certificates and deploy across all replicas/clients.
7. Check proxies, gateways, brokers, backups, logs, and captures that may hold data.
8. Rotate credentials/application secrets if they could have been observed.
9. Verify clients/servers accept only the new policy.
10. Check downstream data access and handle incident notifications per policy.
11. Update inventory, alerts, exceptions, and replacement plans.

Do not merely swap a certificate if the private key remains inside images, backups, or logs. Hunt down copies, revoke trust, and verify runtime endpoints use the new key.

## 33. Risk Prioritization and Governance Metrics

Prioritize by data sensitivity, network exposure, hop count, plaintext points, trust validation, and key compromise likelihood.

| Factor | Assessment Question |
|---|---|
| Data sensitivity | Do payloads carry credentials, PII, financial, or security data? |
| Exposure | Does the flow cross the Internet, shared networks, or partners? |
| Protocol | Is there plaintext, legacy TLS, or fallback? |
| Peer validation | Do clients/servers verify exact identity? |
| Topology | Are there decrypting hops or plaintext backends? |
| Key protection | Are keys exportable, shared, or hardcoded? |
| Lifecycle | Do renewal, rotation, and revocation work? |
| Legacy | Do exceptions have owners, scopes, and expirations? |
| Observability | Are downgrades, expirations, and handshake failures detected? |
| Recovery | Can keys/certs be replaced and all consumers verified? |

High-priority findings:

- Public or shared-network flows transmitting sensitive data in plaintext.
- Clients skipping hostname/certificate validation.
- Plaintext backend hops after TLS termination.
- Shared private keys or keys inside images/repositories.
- Databases, brokers, or admin endpoints allowing optional TLS.
- STARTTLS falling back to plaintext on sensitive connections.
- Legacy exceptions lacking owners or expirations.
- Inability to identify where TLS terminates and payloads become plaintext.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of flows with encryption policy inventory | Measures coverage |
| Percentage of hops meeting minimum protocol | Measures protocol compliance |
| Count of remaining plaintext flows | Tracks exposure |
| Percentage of clients verifying hostname/chain | Measures peer validation |
| Percentage of backend hops using TLS when required | Measures path protection |
| Count of expiring or overdue certificates/keys | Tracks lifecycle |
| Count of keys with broad export/read permissions | Measures key exposure |
| Count of downgrade/fallback events | Detects policy regression |
| Percentage of flows with owner and test evidence | Measures governance |
| Time to revoke/rotate after compromise | Measures containment |

Each metric needs a defined scope, denominator, data source, and cadence. Do not use HTTPS endpoint counts as the sole measure; inspect every hop, peer validation, and where plaintext appears.

## 34. Practical Example: Securing Connections Between an API Gateway and Database

An application sits behind a cloud API gateway. Clients connect via HTTPS to the gateway, yet the gateway forwards requests to the application over HTTP within a shared subnet. The application connects to the database with TLS, yet the driver disables hostname verification to accept an old certificate. A shared config file holds the client certificate private key for multiple environments.

| Observation | Risk | Remediation |
|---|---|---|
| Gateway-to-app uses HTTP | Sensitive payloads travel in plaintext | Enable TLS re-encryption and verify backend |
| Database driver skips hostname verification | Could connect to a spoofed server | Configure CA and exact hostname verification |
| Shared private key | Single key leak impacts multiple environments | Separate keys per service/environment |
| No expiry alerts | Expired certificates cause outages | Automate renewal and rollout verification |
| Gateway logs contain request bodies | Plaintext persists after termination | Redact and restrict body logging |

The team enables TLS on the backend hop, issues dedicated certificates for the application, configures the database driver to validate chain and hostname, moves private keys to a secret manager, and enables expiry/handshake alerts. Staging tests confirm wrong hostnames are rejected, the backend refuses HTTP, and logs exclude credentials.

This example shows HTTPS at the edge is not enough. Encryption in transit must follow the entire data path and control decryption points, keys, and telemetry.

## 35. Common Mistakes

- **Enabling HTTPS only at the edge:** misses backend, replication, and admin connections.
- **Treating private networks as encryption:** traffic can still be sniffed or modified.
- **Using VPNs instead of TLS:** tunnels do not verify application peers at each hop.
- **Disabling hostname verification:** permits connecting to servers with wrong identities.
- **Treating TLS as authorization:** valid peers can still hold overly broad privileges.
- **Failing to protect private keys:** certificates can be impersonated.
- **Ignoring brokers, DLQs, and archives:** messages persist or get copied elsewhere.
- **Allowing STARTTLS plaintext fallback:** creates downgrade paths.
- **Not inventorying TLS termination:** unknown where payloads turn plaintext.
- **Sharing keys/certificates:** increases blast radius upon compromise.
- **Ignoring old clients:** older clients may silently fall back to weak protocols.
- **Logging full payloads after decryption:** telemetry becomes a leak vector.
- **Lacking rotation/recovery plans:** new keys/certificates fail to load consistently.

## 36. Encryption-in-Transit Management Checklist

- [ ] Sources, destinations, owners, data classifications, and all hops are inventoried.
- [ ] Protocols are chosen per threat model and current policy.
- [ ] TLS 1.3 is preferred; TLS 1.2 retained only for controlled compatibility.
- [ ] SSL, TLS 1.0/1.1, and plaintext protocols are eliminated on standard endpoints.
- [ ] Cipher policies mandate AEAD and modern key exchanges.
- [ ] Clients verify certificate chains, SANs, and hostnames.
- [ ] mTLS/client authentication is enforced where required.
- [ ] TLS termination and all backend hops are explicitly documented.
- [ ] Databases, brokers, replication, backups, admin links, and connectors are checked.
- [ ] SSH, IPsec/VPN, STARTTLS, webhooks, and file transfers enforce peer validation.
- [ ] Private keys are protected, separated per workload, and never committed/baked into images.
- [ ] Certificate issuance, renewal, rotation, and revocation have owners.
- [ ] Application-level encryption is used when intermediaries should not read payloads.
- [ ] Private connectivity does not substitute for TLS or authentication.
- [ ] Legacy exceptions have owners, compensating controls, and expirations.
- [ ] Logging/tracing excludes unnecessary payloads or credentials.
- [ ] Monitoring detects downgrades, plaintext, expirations, and handshake failures.
- [ ] Testing is scoped, verifies all hops, and avoids unauthorized plaintext capture.
- [ ] Incident response covers key revocation, credential rotation, and downstream review.
- [ ] Inventories track evidence, review dates, exceptions, and lifecycle status.

Encryption in transit protects data crossing networks, yet succeeds only when every required hop is encrypted, peers are verified, keys are managed, and plaintext boundaries are controlled. When organizations map flows, select sound protocols, eliminate weak fallbacks, inspect backend paths, and maintain certificate/key lifecycles, data stays protected consistently from source to destination with verifiable evidence.

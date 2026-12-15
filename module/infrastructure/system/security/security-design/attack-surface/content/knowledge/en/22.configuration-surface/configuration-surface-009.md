# TLS setting

TLS settings are the set of configurations governing how two communicating endpoints authenticate each other, negotiate protocol versions, select cryptographic algorithms, validate certificates, and protect data in transit over networks. These settings appear in web servers, reverse proxies, load balancers, API gateways, service meshes, applications, database clients, message brokers, SMTP/LDAP endpoints, container platforms, and cloud services.

Within the configuration attack surface, TLS settings form the boundary protecting data in transit and verifying endpoint identities. Misconfiguration can permit downgrades to weak protocols, accept invalid certificates, skip hostname verification, use compromised private keys, or encrypt only the hop from client to proxy while trailing backend traffic travels in plaintext. An endpoint showing HTTPS does not prove the entire data path is protected.

The goal is to standardize TLS policies by endpoint type, verify certificate chains and hostnames, protect private keys, manage mTLS and trust stores, control TLS termination/re-encryption, automate issuance/renewal, detect configuration drift, and test the actual end-to-end path. The inventory must link endpoints, owners, protocol policies, certificates, key references, trust anchors, TLS termination points, backend hops, client populations, expirations, and verification evidence.

## 1. What are TLS settings?

TLS (Transport Layer Security) is a protocol protecting communication channels between two endpoints. TLS provides confidentiality, integrity, and peer authentication via certificates or configured authentication mechanisms. HTTPS is HTTP running over TLS; many other protocols also use direct TLS or upgrade connections via STARTTLS.

TLS settings are parameters controlling:

- Accepted TLS versions, such as TLS 1.2 and TLS 1.3.
- Negotiated cipher suites and cryptographic algorithms.
- Certificate chains, Subject Alternative Names (SAN), key usages, and lifetimes.
- Trust stores and trusted Certificate Authorities (CA).
- Hostname verification and client certificate verification.
- Private keys, key references, access permissions, and storage locations.
- SNI, ALPN, session resumption, tickets, and early data.
- TLS termination, re-encryption, and mTLS between services.
- HSTS, HTTP-to-HTTPS redirects, and application protocol configs.

TLS does not replace application authentication/authorization. A valid TLS connection merely protects the transport channel and authenticates the peer per trust policy; the application must still authenticate users, workloads, and permissions on every request.

## 2. Where does TLS sit in the attack surface?

TLS can be configured across multiple layers, each establishing a trust boundary:

| Component | Role | Risks to evaluate |
|---|---|---|
| Browser/mobile client | Connects to websites/APIs | Skipping certificate validation, custom trust stores |
| Web server | Terminates HTTPS | Weak protocols/ciphers, exposed private keys |
| Reverse proxy/load balancer | TLS termination or passthrough | Plaintext backend hops, wrong certificate mappings |
| API gateway | TLS ingress/egress | Inconsistent trust policies |
| Service mesh | mTLS between workloads | Wrong identity mappings, sidecar bypass |
| Application SDK | TLS client to APIs/databases | Hostname verification disabled |
| Database/message broker | TLS for data connections | Client skips server verification or does not require TLS |
| SMTP/LDAP endpoint | Direct TLS or STARTTLS | Downgrades or plaintext fallbacks |
| Certificate authority | Issues and revokes certificates | Mis-issuance, CA key compromise |
| Secret/key manager | Supplies private keys/certificates | Overly broad read permissions, rotation failures |
| DNS/service discovery | Identifies endpoints/SNI | Wrong hostnames or routing to spoofed endpoints |

A system may use TLS at the edge without using TLS between proxy and application. Map every hop, identify where plaintext appears, and document why it is acceptable.

## 3. TLS handshake and trust model

During the handshake, client and server negotiate protocol versions, cryptographic parameters, and verify identities via certificates or configured mechanisms. Afterward, application data is protected using session traffic keys.

High-level steps:

1. Client initiates the connection and sends supported protocols, ciphers, and typically SNI/ALPN.
2. Server selects parameters matching common policy.
3. Server sends its certificate chain and proof of possessing the private key per protocol.
4. Client checks the chain, validity period, intended usage, and hostname.
5. Both sides complete key exchange and confirm the handshake.
6. If using mTLS, the client also presents a certificate and the server verifies client identity.
7. Both sides exchange encrypted, integrity-protected application data.

TLS 1.3 changed the handshake structure compared to TLS 1.2; do not infer packet-level details of one version from descriptions of older versions. Metadata such as SNI, certificates, and handshake traits may remain observable depending on version and extensions; TLS does not hide IP addresses, timing, traffic sizes, or all network metadata.

## 4. TLS 1.2 and TLS 1.3

For new systems, prefer TLS 1.3. Retain TLS 1.2 when compatibility with evaluated, supported clients or devices is needed. Disable TLS 1.0 and TLS 1.1 on standard endpoints because they are deprecated and carry weak algorithm/configuration risks.

| Version | Recommendation | Notes |
|---|---|---|
| TLS 1.3 | Prefer enabling | Simpler handshake, removes many legacy algorithms |
| TLS 1.2 | Retain only for controlled compatibility | Choose AEAD and key exchange with forward secrecy |
| TLS 1.1 | Disable | Legacy version, unsuitable for modern policy |
| TLS 1.0 | Disable | Legacy version, unsuitable for modern policy |
| SSLv3 and below | Disable completely | Do not use for new or existing endpoints |

Do not enable TLS 1.2 merely because an unidentified client asks for it. Before altering policy, collect a client inventory, identify owners, and set a sunset deadline for legacy compatibility.

## 5. Cipher suites and cryptographic algorithms

Cipher suites specify cryptographic primitives used in a session. Cipher suite notation and scope differ between TLS 1.2 and TLS 1.3. In TLS 1.3, cipher suite names primarily specify the AEAD and hash for HKDF; key exchange and signatures are negotiated separately.

Configuration principles:

- Prefer AEAD algorithms such as AES-GCM or ChaCha20-Poly1305.
- For TLS 1.2, prefer ECDHE paired with AEAD for forward secrecy.
- Select elliptic curves and signature algorithms supported and maintained by the platform.
- Disable `NULL`, `EXPORT`, `RC4`, `DES`/`3DES`, and weak configurations.
- Avoid CBC in new policies when compatible AEAD options exist.
- Do not use static RSA key exchange in modern TLS 1.2 configs.
- Disable TLS compression.
- Never craft arbitrary cipher lists without understanding ordering, compatibility, and TLS library behavior.

Do not apply an identical cipher string across all versions. Use profiles maintained by the platform or organization; verify exact behavior of the running OpenSSL, Java, .NET, proxy, or load balancer version.

## 6. Forward secrecy and key exchange

Forward secrecy (PFS) limits the ability to decrypt previously recorded traffic if the server's long-term private key is compromised later. In TLS 1.2, it is typically achieved via ephemeral Diffie-Hellman such as ECDHE. TLS 1.3 uses ephemeral key exchange by design and does not support static RSA key exchange.

Review:

- Does TLS 1.2 eliminate static RSA key exchange?
- Are ECDHE/FFDHE groups within supported policy?
- Is the certificate private key used directly as a traffic key?
- Are weak or legacy DH parameters present?
- Do TLS termination points hold long-term keys and traffic captures in the same trust zone?

PFS does not protect data if an endpoint is compromised during decryption, application logs record plaintext, or private keys/session secrets are stolen at runtime.

## 7. Server certificates and SAN

Server certificates bind public keys to endpoint identities under a trust chain. Clients must verify the connected hostname matches an appropriate SAN (Subject Alternative Name) in the certificate.

Controls:

- SAN contains the exact DNS names or IP addresses used by clients.
- Certificate chain links to a trust anchor trusted by clients.
- Certificate is currently valid and unrevoked per policy.
- Extended Key Usage is appropriate, typically including `serverAuth` for server certificates.
- Key Usage, key type, and signature algorithm suit the purpose.
- Never use expired certificates or ones issued for domains no longer owned.
- Constrain wildcard certificates to strictly needed scopes.
- Never rely on Common Name instead of SAN in new designs.

A certificate with a valid signature yet mismatched hostname must still be rejected. Never disable hostname verification to work around certificate mismatch errors.

## 8. Certificate chains and trust stores

Certificate chains typically comprise a leaf/server certificate, intermediate CAs, and a trust anchor/root CA. Servers generally send the leaf plus required intermediates; clients use trust stores to validate paths to trusted CAs.

Review:

- Does the server send complete intermediate certificates?
- Does the client trust store contain only approved CAs?
- Were self-signed CAs or private CAs added manually?
- Are trust stores updated and centrally managed?
- Are overly broad trust anchors or retired CAs present?
- Could clients accidentally use an empty trust store or trust-all mode?
- Do certificate paths differ across environments?

Never add an arbitrary root CA merely to clear handshake errors. Verify CA ownership, purpose, issuance scope, and revocation processes before modifying trust stores.

## 9. Hostname verification and certificate validation

TLS clients must verify server certificates against expected hostnames. Checking only that a certificate was signed by a trusted CA without verifying the hostname lets clients connect to a legitimate server of a different domain.

Requirements:

- Enable certificate chain validation.
- Enable hostname verification for target DNS names/IPs.
- Validate validity periods and certificate purposes.
- Handle SAN wildcards per standard rules; never write weak custom matchers.
- Never accept invalid certificates merely because of dev/test environments.
- Never use trust-all callbacks or `verify=false` in production.
- For private CAs, distribute trust anchors over protected administrative channels.
- Test scenarios where a certificate has a valid CA yet wrong hostname.

When applications connect via proxies or service discovery, determine which hostname must be verified and which SNI is sent. Do not arbitrarily substitute an IP for a hostname unless the certificate carries a matching IP SAN.

## 10. Private key protection

Private keys for server or client certificates are sensitive assets. If an attacker obtains the key, they can impersonate the endpoint within the certificate's trust scope, depending on key type and policy.

Measures:

- Store private keys in appropriate secret managers, HSMs, KMS, or certificate platforms.
- Restrict key read/export permissions by workload and operator.
- Prefer non-exportable keys and HSM-backed signing operations where appropriate.
- Never commit private keys to repositories or container images.
- Never log keys in build logs, crash dumps, or artifacts.
- Enforce file permissions and read-only mounts if keys must reside on filesystems.
- Separate keys by environment, domain, or workload to contain blast radius.
- Maintain rotation, revocation, and key replacement workflows.

Public certificates may be distributed openly; private keys must be separately protected. Never share one private key across multiple services merely to simplify deployment.

## 11. Certificate lifecycle and PKI

Certificates require management from issuance through renewal, rotation, revocation, and retirement. Short lifetimes reduce abuse windows yet demand reliable automation.

Workflow:

1. Verify domain/workload ownership and request certificate issuance.
2. Generate keys in an appropriate environment and create CSRs.
3. CA checks authorization and issues certificate with exact SAN/EKU.
4. Distribute certificate and private key to exact consumers.
5. Monitor expiration, chain validity, and deployment state.
6. Renew prior to expiration and verify consumers load the new certificate.
7. Revoke upon key compromise, domain ownership change, or loss of trust.
8. Delete obsolete certificates/keys after confirming zero remaining consumers.

Inventories must link certificates to private key references, CAs, domains/workloads, consumers, expirations, and renewal owners. Do not track only expiration dates; verify whether new certificates have actually loaded across all replicas.

## 12. ACME and renewal automation

ACME can automate certificate issuance and renewal. DNS-01 or HTTP-01 challenges prove domain control via their respective mechanisms. Automation reduces manual error yet introduces credentials and a control plane requiring protection.

Review:

- Where are ACME client/account keys stored and protected?
- Are DNS API tokens restricted by zone and action?
- Could challenges alter out-of-scope DNS/routes?
- Do issued certificates carry exact, non-overbroad SANs?
- Do renewals alert on failures or deployment errors?
- Are rate limits and CA throttling recovery procedures defined?
- Are staging CAs separated from production CAs?

DNS-01 credentials often carry permissions to edit DNS records; restrict them by zone or use delegated validation. Never grant organization-wide DNS admin tokens to an ACME client unnecessarily.

## 13. mTLS and client certificates

Mutual TLS (mTLS) requires both server and client to verify each other's certificates. It is widely used to authenticate workloads/services in internal environments, partner APIs, or systems requiring transport-layer client identity.

Design:

- Define which CAs may issue client certificates.
- Validate client certificate chains, validity, EKU, and revocation per policy.
- Map certificate identities explicitly to workload/service identities.
- Constrain SANs/subjects or URI SANs per naming policies.
- Rotate client certificates without causing outages.
- Never treat all certificates from one CA as having identical permissions.
- Audit handshake failures and identity mappings.
- Separate client CAs from server CAs if required by the trust model.

mTLS authenticates clients at the connection layer; authorization still determines which APIs, topics, or resources a client may invoke. Never use an overly broad CA and grant identical privileges to every workload.

## 14. TLS termination and re-encryption

TLS termination occurs when a proxy, load balancer, ingress, or gateway decrypts traffic. From that point, data may be processed in plaintext before re-encryption or forwarding.

Models:

- **End-to-end TLS:** TLS from client to application endpoint.
- **Edge termination:** TLS ends at load balancer/proxy; backend receives plaintext.
- **Termination + re-encryption:** proxy decrypts then opens new TLS to backend.
- **TLS passthrough:** proxy forwards TLS without decrypting application data.

Review:

- Where does TLS terminate?
- Do backend hops carry sensitive data?
- If re-encrypting, are backend certificate hostnames and chains verified?
- Is the proxy trusted to inspect plaintext?
- Are headers like `X-Forwarded-Proto` set by trusted proxies with spoofing prevention?
- Do logs/WAFs/observability store request bodies or credentials after termination?

Never label edge termination as end-to-end encryption. If plaintext hops are accepted, document trust boundaries, network segmentation, access controls, and business justification.

## 15. Service-to-service TLS

Internal traffic can still traverse shared networks, multi-tenant clusters, cloud VPC peering, or heterogeneous nodes. Never assume east-west traffic is safe simply because it sits on a private network.

Measures:

- Use mTLS or server-authenticated TLS for service connections per threat model.
- Verify service identities and authorization at every hop.
- Separate certificates/identities by workload and namespace.
- Use service mesh policies where appropriate, while verifying traffic bypasses.
- Encrypt connections to databases, caches, message brokers, and control planes.
- Monitor for plaintext connections or disabled certificate validation.
- Maintain issuance, rotation, and revocation workflows for workload certificates.

Service meshes do not automatically protect all traffic. Host networks, sidecar bypasses, excluded ports, init containers, and direct connections may sit outside policy.

## 16. SNI and ALPN

SNI (Server Name Indication) lets clients announce the expected hostname during the TLS handshake, helping servers select matching certificates/virtual hosts. ALPN (Application-Layer Protocol Negotiation) lets peers negotiate application protocols like HTTP/1.1 or HTTP/2.

Review:

- Do clients send SNI matching expected hostnames?
- Do servers return matching certificates for that SNI?
- How do default virtual hosts handle unrecognized hostnames?
- Does ALPN enable only supported and secured protocols?
- Do HTTP/2 or HTTP/3 paths pass through the exact same TLS policies?
- Can a sensitive virtual host be reached via default certificates/routing?

Traditional SNI exposes hostnames in handshakes; ECH (Encrypted ClientHello) can reduce some metadata exposure when supported by both clients and infrastructure. Never assume TLS always hides hostnames.

## 17. Session resumption, tickets, and 0-RTT

Session resumption lowers handshake cost by reusing session state or tickets. TLS 1.3 supports 0-RTT early data in certain cases, yet 0-RTT data is replayable.

Controls:

- Protect ticket encryption keys and rotate them per policy.
- Limit ticket lifetimes and sharing scopes across nodes.
- Never share ticket keys across different environments or trust domains.
- Evaluate session caches across multiple replicas.
- Disable 0-RTT if the application lacks replay-safe handling.
- If early data is enabled, accept only requests safe under known replay semantics.
- Never allow 0-RTT for money transfers, state mutations, or non-idempotent side effects.

Session resumption must never weaken authentication or prolong trust after certificates/credentials are revoked. Evaluate cache invalidation and key rotation.

## 18. HSTS and HTTPS redirects

HTTP Strict Transport Security (HSTS) instructs compliant browsers that have recorded the policy to connect to the domain strictly over HTTPS for a specified duration. HSTS mitigates HTTP downgrades for supporting browsers.

Practices:

- Redirect HTTP to HTTPS for appropriate hostnames.
- Emit HSTS headers on HTTPS responses.
- Start with conservative `max-age` values and increase gradually after verification.
- Enable `includeSubDomains` only when all related subdomains support HTTPS.
- Register for HSTS preload only after fully assessing all domains/subdomains and removal procedures.
- Never view HSTS as a control for API clients, service-to-service traffic, or non-HTTP protocols.
- Verify `Secure` and `SameSite` cookies and ensure sensitive content is never served over HTTP.

HSTS does not replace certificate validation and does not protect a browser's very first request before receiving the policy unless preloaded. Prior to deploying broadly across a domain, inventory legacy subdomains and services outside your team's ownership.

## 19. STARTTLS and downgrade prevention

Protocols like SMTP, IMAP, POP3, and LDAP can begin in plaintext and upgrade to TLS via STARTTLS or similar mechanisms. If clients fall back to plaintext when upgrades fail, on-path attackers can attempt downgrades.

Controls:

- For sensitive connections, require TLS instead of opportunistic fallback.
- Verify certificates and hostnames after STARTTLS.
- Enforce client/server policies requiring TLS per domain or peer.
- For email, adopt MTA-STS/DANE when architectures and partners support them.
- For LDAP, use LDAPS or standard-configured StartTLS; prohibit sensitive binds over plaintext.
- Monitor TLS upgrade failure rates and plaintext sessions.
- Never automatically retry in plaintext after certificate errors.

Not all protocols share the same downgrade-protection mechanisms. Verify semantics and policies of individual client/server implementations.

## 20. HTTP/2, HTTP/3, and QUIC

HTTP/2 typically runs over TLS in browsers, while HTTP/3 runs over QUIC and embeds TLS 1.3 in its handshake. Enabling newer protocols does not replace certificate configuration, hostname validation, and trust policies.

Review:

- Are ALPN and protocol negotiation configured properly?
- Is HTTP/3/QUIC enabled at edges and supported by firewalls?
- Do UDP paths and fallbacks to HTTP/2 have explicit policies?
- Do certificates and SANs cover hostnames used across protocols?
- Do proxies/WAFs/logging handle newer protocols properly?
- Are security controls bypassed when clients switch protocols?

If HTTP/3 is unnecessary, disable it to reduce operational surface. If enabled, test both QUIC paths and TCP/TLS fallbacks to ensure equivalent policies.

## 21. TLS for databases, message brokers, and internal APIs

Databases, caches, queues, and brokers typically support TLS, yet clients may default to skipping certificate verification or encrypting without authenticating the server.

Controls:

- Enable server-side TLS and require client TLS for sensitive data.
- Enable CA chain and hostname verification in drivers/clients.
- Use mTLS when transport-level workload authentication is needed.
- Configure dedicated trust stores for private CAs.
- Prohibit options equivalent to `trustServerCertificate=true` or `verify=false` in production.
- Track legacy clients unable to meet TLS policies.
- Inspect replication, backup, admin, and monitoring connections.

TLS must cover every related connection path, not solely the primary endpoint. A plaintext replica, exporter, or backup agent exposes the exact same data.

## 22. TLS in cloud load balancers, ingress, and API gateways

Cloud load balancers and API gateways can manage certificates, TLS policies, SNI, listeners, and backend connections. Configurations are typically deployed via consoles, APIs, or IaC.

Review:

- Do listeners use appropriate security policies?
- Do certificate mappings match hostnames and environments?
- Do backend protocols use HTTPS/TLS when required?
- Are backend certificates verified?
- Are public HTTP listeners present, and what is their redirect/deny behavior?
- Who can modify certificates, policies, and listeners?
- Are unexpected default certificates or default routes present?
- Do access logs record handshake failures and TLS versions?

Managed services can update cipher support per provider policy. Record policy identifiers/versions and monitor provider changes rather than assuming static behavior.

## 23. TLS in service meshes and workload platforms

Service meshes can issue workload certificates, rotate automatically, and enforce mTLS across services. However, trust domains, identity mappings, and traffic policies require clear design.

Review:

- Are trust domains and root CAs separated across clusters/environments?
- How are service identities mapped from namespaces/service accounts?
- Is mTLS mode `strict`, `permissive`, or `disabled`?
- Do workloads/ports bypass sidecar interception?
- Do ingress/egress gateways verify peer certificates?
- Do certificate TTLs and rotation fit workload volume?
- Does CA rotation provide overlap and trust bundle rollouts?
- Do authorization policies bind identities to services/resources?

Permissive mode helps during migrations yet must not persist indefinitely. Monitor plaintext traffic and set deadlines to enforce strict mode.

## 24. TLS inspection and intermediate proxies

Some environments deploy TLS inspection proxies that terminate client TLS and open new TLS sessions to target servers. The proxy becomes able to inspect plaintext and mint certificates on behalf of domains.

Risks:

- Inspection CAs may be broadly trusted across devices.
- Compromise of the inspection CA private key has extreme impact.
- Some applications using certificate pinning or mutual TLS break.
- Proxies may log request bodies or credentials.
- Trust boundaries and data handling responsibilities shift.

If used, restrict scope, protect CA keys, control logs/retention, audit access, communicate policy, and maintain approved exemptions for workloads needing end-to-end TLS. Never install inspection root CAs across all workloads without justification and governance.

## 25. Certificate pinning

Certificate or public key pinning restricts clients to accepting only predefined certificates/keys or pin sets. Pinning reduces risk from arbitrary CAs issuing certificates for a domain, yet complicates rotation and recovery.

Apply only when threat models require it and ensure:

- Valid primary and backup pins.
- Procedures to swap pins prior to certificate/key expiration or change.
- Safe, rollback-capable client update mechanisms.
- Plans for key compromise or misconfigured pins.
- Testing with CDNs, load balancers, and certificate rotation.

Never pin short-lived leaf certificates without backup/rotation plans. In browsers, hard pinning ecosystems have evolved substantially; do not roll custom mechanisms without assessing operability.

## 26. TLS configuration in applications and SDKs

Applications may instantiate custom TLS clients, trust managers, certificate callbacks, or raw sockets. These options easily drift individually out of sync with organization-wide policies.

Review:

- Are custom trust managers or validation-bypass callbacks present?
- Do hostname verifiers implement standard checks?
- Are system trust stores or custom bundles used?
- Are old TLS versions/ciphers hardcoded?
- Does code enable TLS only for selected endpoints?
- Do HTTP clients, database drivers, and SDKs share consistent policies?
- Can debug flags enable insecure modes in production?

Prefer maintained TLS libraries and SDKs. Avoid writing custom certificate validation; for private CAs, configure explicit trust anchors instead of accepting every certificate.

## 27. Certificate expiration, renewal, and deployment consistency

Expired certificates cause outages; unevenly deployed new certificates can cause handshake failures on a subset of replicas. Rotation must cover CA bundles, certificates, private keys, and client trust if CAs change.

Measures:

- Alert at multiple thresholds ahead of expiration, not solely a final warning.
- Monitor expirations of both leaf and intermediate certificates.
- Verify renewal jobs and deployment rollouts succeed.
- Confirm every replica/region serves the new certificate.
- Maintain overlap windows when swapping CAs/trust bundles.
- Revoke old keys/certificates once consumers finish switching.
- Maintain rollbacks that never revert to compromised certificates/keys.
- Monitor spikes in handshake errors post-rotation.

Generating a new certificate file does not complete rotation. Verify running endpoints actually present the new certificate.

## 28. TLS configuration drift and policy-as-code

TLS settings can reside in many files, consoles, IaC modules, container images, and runtime parameters. Manual edits can pull endpoints away from shared policies.

Controls:

- Maintain TLS baselines per endpoint type and trust zone.
- Manage listeners, proxies, apps, and trust stores via IaC where appropriate.
- Enforce policy-as-code to block weak TLS versions, public plaintext listeners, or disabled validation.
- Scan endpoints periodically and reconcile against inventories.
- Detect changes to certificate/CA/hostname mappings.
- Review exceptions with owners, justifications, compensating controls, and expirations.
- Audit console/API changes and link to change tickets.
- Reconcile runtime configs against desired states.

Baselines must consider client compatibility and endpoint roles. Do not enforce one rigid cipher/version profile across legacy devices, databases, and public web without assessment.

## 29. Logging, monitoring, and alerting

TLS observability must show which policies endpoints use and why handshakes fail, while avoiding logging private keys or sensitive data.

Monitor:

- Negotiated TLS versions and cipher suites.
- Certificate subjects/SANs, issuers, serials/fingerprints, and expirations.
- Chain validation, hostname mismatches, and revocation statuses.
- Handshake failures by reason, client, and endpoint.
- mTLS identities, authorization outcomes, and trust domains.
- TLS termination points and backend encryption states.
- Certificate renewals/rotations and deployment statuses.
- Plaintext connections, STARTTLS downgrades, or insecure fallbacks.
- SNI/ALPN/protocol negotiations and new endpoints.

Alert when certificates near expiration, endpoints abruptly accept old TLS, client validation is disabled, certificate issuers change outside change windows, or backend hops revert to plaintext. Never log private keys, session secrets, or full credentials in diagnostics.

## 30. Inventory for TLS settings

The inventory must capture endpoints and every hop along the data path.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | Endpoint, hostname, port, protocol | Identify asset |
| Ownership | Business owner, technical owner, on-call | Assign accountability |
| Exposure | Public/internal, network zone, client population | Define scope |
| TLS policy | Minimum/maximum version, cipher profile, ALPN | Define baseline |
| Certificate | SAN, issuer, serial/fingerprint, expiry | Track identity |
| Key | Key reference, algorithm, storage, exportability | Protect private key |
| Trust | CA bundle, trust domain, revocation policy | Verify peer |
| Client validation | Chain validation, hostname verification, mTLS | Verify trust |
| Topology | Termination point, backend hop, re-encryption | Understand data path |
| Lifecycle | Issuance, renewal, rotation, retirement | Manage lifecycle |
| Governance | Config source, approval, exception, expiry | Control changes |
| Monitoring | Handshake metrics, expiry alert, audit reference | Detection |
| Evidence | Last scan, test date, `observed_at` | Verification |

Example record:

```yaml
tls_endpoint: api.example.invalid:443
environment: production
owner: api-platform
exposure: public
policy:
  minimum_version: TLSv1.2
  preferred_version: TLSv1.3
  cipher_profile: maintained-modern-profile
  hostname_verification: required
certificate:
  san:
    - api.example.invalid
  issuer: approved-public-ca
  key_reference: vault://api-platform/prod/tls/private-key
  renewal: automated
trust:
  client_ca_bundle: system-trust-store
  client_authentication: server_authentication
topology:
  termination: edge-load-balancer
  backend_protocol: TLS
  backend_certificate_verification: required
governance:
  config_source: protected-iac
  exception: none
monitoring:
  expiry_alert: enabled
  handshake_metrics: enabled
```

Values are illustrative only. Never put private keys or secret values in inventories; store only references, certificate metadata, and policy evidence.

## 31. Scoped TLS setting testing

Testing must define endpoints, hostnames, ports, client types, protocols, and permitted actions. Use test endpoints or read-only checks on authorized endpoints.

Test plans should record:

- Hostnames/IPs, ports, environments, and owners.
- Public/internal endpoints and backend hops in scope.
- Client types, trust stores, and expected hostnames.
- Permitted TLS version/cipher profiles.
- Certificate/CA identities and mTLS expectations.
- Whether checks are read-only or config changes within a maintenance window.
- Request, handshake rate, and duration limits.
- Prohibition on brute force, handshake stress, or altering production certificates unapproved.
- Stop conditions, contacts, and rollbacks.
- Evidence to collect without private keys/session secrets.

Verification steps:

1. Reconcile endpoints and topology against inventory.
2. Check negotiated TLS versions and ciphers with approved clients/tools.
3. Verify certificate chains, SANs, validity, EKUs, and hostnames.
4. Test connecting with wrong hostnames in test environments to confirm rejection.
5. Verify TLS 1.0/1.1 and weak ciphers are rejected per policy.
6. Verify mTLS client identities and authorization mappings if applicable.
7. Check SNI/ALPN and default virtual host behavior.
8. Verify actual TLS termination and backend re-encryption.
9. Verify HTTP redirects/HSTS or STARTTLS policies per protocol.
10. Test certificate expiration alerts, renewals, and rotations in staging.
11. Confirm logs/metrics contain no keys or secrets.
12. After remediation, repeat tests and update the inventory.

Never disable certificate verification to make tests pass. Never use real data or production private keys as fixtures; use test CAs and certificates.

## 32. Responding when TLS settings or certificates are compromised

When detecting exposed private keys, wrong certificates, TLS downgrades, or unintended backend plaintext, identify affected endpoints, consumers, and exposure windows.

Procedure:

1. Identify hostnames, endpoints, certificate fingerprints, issuers, key references, and timestamps.
2. Preserve config history, certificate transparency/audit events, load balancer logs, and handshake telemetry.
3. Determine whether private keys were accessed/exported or misused.
4. Revoke certificates and rotate keys per CA/PKI procedures.
5. Issue new certificates, deploy, and verify across all replicas/regions.
6. Update trust bundles or client pins if trust anchors changed.
7. Inspect TLS termination, proxies, backend hops, and connecting consumers.
8. Determine which traffic or credentials may have been observed at plaintext boundaries.
9. Disable exploited weak protocols/ciphers or insecure fallbacks.
10. Inspect session tickets/caches and rotate ticket keys when needed.
11. Update inventories, alerts, policies, and exceptions.

Do not merely swap the certificate if the private key remains in images, backups, logs, or secret caches. Locate and revoke all usable copies while verifying trust stores and deployments loaded the new key.

## 33. Risk prioritization and management metrics

Prioritize based on public exposure, traversing data, trust boundaries, certificate quality, private key protection, and TLS coverage across the entire data path.

| Factor | Assessment question |
|---|---|
| Exposure | Is the endpoint public or internal, and what data does it serve? |
| Protocol | Does it accept TLS 1.0/1.1 or SSL? |
| Cipher | Are weak algorithms, static RSA, or missing AEAD/PFS present? |
| Certificate | Are SAN, chain, EKU, expiry, and issuer accurate? |
| Validation | Do clients verify chains and hostnames? |
| Key protection | Are private keys exportable or overly broadly shared? |
| Topology | Are plaintext hops present after TLS termination? |
| mTLS | Are workload identities and authorization bound properly? |
| Lifecycle | Do renewals, rotations, and revocations function? |
| Evidence | Are negotiated settings and runtime states observable? |

Cases typically requiring high priority:

- Public endpoints still accepting SSL/TLS 1.0 or TLS 1.1.
- Clients disabling hostname/certificate validation.
- Production private keys committed, baked in images, or broadly shared.
- TLS termination forwarding sensitive data over plaintext backends outside trust boundaries.
- Overly broad mTLS trust failing to map certificate identities to permissions.
- Expired certificates, wrong SANs, or unverified chains.
- STARTTLS clients falling back to plaintext on sensitive connections.
- TLS 0-RTT enabled for non-replay-safe side effects.
- CA/trust stores altered without audit or approval.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of endpoints meeting minimum TLS policy | Measures protocol coverage |
| Number of endpoints retaining TLS 1.0/1.1 or weak ciphers | Tracks legacy exposure |
| Percentage of clients enabling hostname verification | Measures peer validation |
| Percentage of certificates with owners and automated renewal | Measures lifecycle governance |
| Number of expiring/expired certificates | Tracks outage risk |
| Percentage of backend hops using TLS and verifying peers | Measures path encryption |
| Percentage of mTLS workloads with identity mapping | Measures service trust |
| Number of private keys with broad export/read permissions | Tracks key exposure |
| Percentage of TLS configs managed via IaC/policy | Measures drift control |
| Time to revoke/replace certificates during incidents | Measures containment |

Define scopes, denominators, data sources, and cadences for each metric. Do not evaluate TLS merely by an HTTPS icon or count of unexpired certificates; test handshakes and every actual hop.

## 34. Practical example: TLS for an API behind a load balancer

A public API sits behind a cloud load balancer. Clients connect via HTTPS to the load balancer, yet the backend application receives HTTP over a shared subnet. The load balancer certificate uses a wildcard across many subdomains; backend health checks do not verify identity. Legacy clients requested TLS 1.0, so policy was lowered across the entire listener.

| Observation | Risk | Remediation |
|---|---|---|
| Backend hop uses HTTP | Sensitive traffic exposed on internal network | Enable TLS re-encryption and verify backend certificates |
| Wildcard certificate used broadly | One compromised key affects multiple hostnames | Separate certificates/keys by trust boundary |
| Health checks skip peer verification | Could accept spoofed backends | Enforce trust stores and hostname verification |
| TLS 1.0 enabled listener-wide | Downgrades protection for all clients | Isolate legacy endpoint and set retirement deadline |
| Missing expiry/rotation alerts | Expiring certificates cause outages | Automate renewals and verify rollouts |

The team upgraded listener policy to TLS 1.2 minimum preferring TLS 1.3, isolated legacy clients onto a controlled endpoint, issued dedicated backend certificates, and enabled re-encryption and peer verification. They deployed renewal automation, monitored handshake metrics, and tested hostname mismatches in staging. Results confirmed clients could not negotiate TLS 1.0 and backends accepted TLS connections only from the trusted load balancer.

This example shows HTTPS at the edge does not prove every segment is encrypted. Every hop, certificate, and client trust behavior must be inventoried and verified.

## 35. Common mistakes

- **Only turning on HTTPS:** overlooking weak protocols, certificate validation, and backend plaintext.
- **Disabling hostname verification:** allowing connections to servers with wrong identities.
- **Accepting all certificates in dev and carrying it to production:** creates trust-all paths.
- **Checking only certificate expiration:** ignoring SANs, chains, EKUs, and private key exposure.
- **Sharing private keys across multiple services:** widens blast radius on compromise.
- **Assuming TLS 1.3 cipher suites match TLS 1.2:** misconfiguring algorithms and key exchanges.
- **Keeping TLS 1.0/1.1 for all legacy clients:** lowers policy system-wide.
- **Ignoring backend hops:** plaintext data trailing TLS termination.
- **Enabling mTLS without authorizing client identities:** any valid certificate receives overly broad permissions.
- **Using STARTTLS with plaintext fallback:** creates downgrade opportunities.
- **Enabling 0-RTT for side-effecting requests:** introduces replay risks.
- **Enabling HSTS `includeSubDomains` without inventorying:** can break subdomains lacking HTTPS.
- **Renewing certificates without verifying rollouts:** some replicas keep serving stale certificates.
- **Assuming service meshes protect all traffic:** missing bypasses and excluded ports.
- **Not inventorying CAs, trust stores, and key references:** complicates emergency revocation.

## 36. TLS setting management checklist

- [ ] Inventoried endpoints, hostnames, ports, owners, clients, and all backend hops.
- [ ] TLS 1.3 preferred; TLS 1.2 retained only for controlled compatibility.
- [ ] SSL, TLS 1.0, and TLS 1.1 disabled on standard endpoints.
- [ ] Cipher policies use modern AEAD and key exchanges; weak algorithms eliminated.
- [ ] TLS compression and static RSA key exchange excluded from modern policies.
- [ ] Certificates have accurate SANs, valid chains, proper EKU/key usage, and unexpired dates.
- [ ] Clients verify certificate chains and hostnames; no trust-all/`verify=false` in production.
- [ ] Trust stores and private CAs are managed, reviewed, and updated.
- [ ] Private keys are protected in secret managers/HSMs/KMS; never committed or baked into images.
- [ ] Certificates have owners, expiry alerts, renewals, rotations, and revocation plans.
- [ ] mTLS defines CA scopes, identity mappings, and explicit authorization where used.
- [ ] TLS termination points are documented; backend hops use TLS when needed and verify peers.
- [ ] SNI/ALPN/default virtual hosts are verified.
- [ ] Session tickets and 0-RTT are configured per replay risk.
- [ ] HSTS/HTTPS redirects deployed after verifying all domains/subdomains.
- [ ] STARTTLS refuses plaintext fallbacks for sensitive connections.
- [ ] HTTP/2/HTTP/3 and QUIC have equivalent policies, logging, and fallbacks.
- [ ] Databases, brokers, replication, backups, and admin connections are all verified.
- [ ] TLS inspection proxies/CAs are scoped and audited if used.
- [ ] Certificate pinning is used only with backup pins and rotation/recovery plans.
- [ ] TLS baselines are managed via IaC/policy-as-code and drift detection.
- [ ] Monitoring covers negotiated versions/ciphers, expirations, chains, and handshake failures.
- [ ] Testing is scoped, uses test certificates/CAs, and never exposes private keys.
- [ ] Incident response covers revocation, rotation, trust bundles, ticket keys, and backend hops.
- [ ] Inventory tracks evidence, review dates, exceptions, and lifecycle statuses.

TLS settings are the configurations deciding who can establish trusted channels and over which network segments data is protected. When organizations standardize protocols/ciphers, verify hostnames and certificates, protect private keys, manage mTLS and PKI lifecycles, encrypt every necessary hop, and verify runtime states, TLS becomes a verifiable security boundary rather than merely an HTTPS label.

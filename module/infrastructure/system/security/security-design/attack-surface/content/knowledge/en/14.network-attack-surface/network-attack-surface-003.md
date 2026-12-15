# TLS Endpoint

## Learning Objectives

After this lesson, you can:

- Identify TLS endpoints across web applications, APIs, internal services, management planes, and network infrastructure.
- Explain the TLS handshake, server authentication, session encryption, and the role of digital certificates.
- Evaluate TLS version, cipher suite, SNI, ALPN, and hostname verification configurations.
- Manage the certificate and private key lifecycle, including issuance, renewal, rotation, and revocation.
- Design mutual TLS (mTLS) for service-to-service connections when bidirectional authentication is required.
- Analyze risks at load balancers, reverse proxies, ingress controllers, service meshes, and TLS termination points.
- Test TLS endpoints within approved scope and monitor configuration changes.

## 1. What is a TLS endpoint?

A **TLS endpoint** is a network endpoint that participates in establishing or terminating a Transport Layer Security (TLS) connection. An endpoint can be a web server, API gateway, load balancer, reverse proxy, ingress controller, service mesh proxy, database listener, or internal service.

TLS provides key properties:

- **Confidentiality:** encrypts data in transit so intermediaries cannot easily read the contents.
- **Integrity:** detects modification of data during transmission.
- **Peer authentication:** verifies the server's identity and, when using mutual TLS, the client's identity as well.
- **Key establishment:** establishes session keys to protect exchanged data.

TLS does not by itself verify that a user is authorized to access business resources. A valid HTTPS connection still requires application-layer authentication and authorization.

TLS endpoints form part of the network attack surface because configuration, certificates, private keys, hostnames, protocols, and encryption termination points all affect connection protection.

## 2. Why must TLS endpoints be inventoried?

An organization may operate many distinct TLS points:

- Public websites and public APIs.
- Admin consoles and management ports.
- Internal APIs between services.
- Connections to databases, message brokers, and caches.
- Kubernetes ingress or service mesh endpoints.
- Connections to partners, payment providers, and SaaS.
- Mail gateways, VPN gateways, and file transfer services.
- Endpoints in staging, development, and disaster recovery environments.

Each endpoint may use different certificates, CAs, policies, and owners. Inspecting only the main website can leave behind legacy endpoints, administrative ports, internal hostnames, or auxiliary services that still permit weak protocols.

### 2.1. Required inventory fields

| Field | Content |
|---|---|
| Endpoint ID | Internal identifier |
| Hostname and port | Hostname and listening port |
| Environment | Production, staging, development, or DR |
| Service owner | Accountable team |
| TLS termination | Load balancer, proxy, ingress, or service |
| Protocol versions | Supported TLS versions |
| Cipher policy | Permitted cipher groups |
| Certificate | Subject, SAN, issuer, serial, and fingerprint |
| Validity | Start and expiration timestamps |
| Trust chain | Trusted root/intermediate CAs |
| Client authentication | Whether mTLS is required |
| ALPN/SNI | Application protocol and hostname routing |
| Downstream link | Next hop connection and whether re-encryption occurs |
| Monitoring | Expiry, handshake failure, and change monitoring |
| Evidence/review | Inspection results and review date |

The inventory should cover both public and internal endpoints. Include only endpoints verified from DNS, configurations, cloud inventories, or authorized network data.

## 3. What TLS protects and what it does not

TLS protects data over the connection between two TLS peers that successfully negotiate a session. The scope of protection depends on where TLS is terminated.

TLS can help protect:

- Credentials and application data while traversing the network.
- API request/response contents.
- Cookies and tokens while in transit to the legitimate endpoint.
- Data integrity within the session.
- Server identity through verified certificates.

TLS does not by itself solve:

- Whether a user is authorized to view or modify data.
- Whether the endpoint contains application vulnerabilities.
- Whether the server or client has already been compromised.
- Whether data is safe at rest in databases, logs, or backups.
- Whether proxies are trusted properly.
- Whether clients skip certificate verification.
- Whether data is logged after TLS termination.

If TLS terminates at a load balancer and the backend receives unencrypted HTTP, the segment from the load balancer to the backend is no longer protected by TLS. Each segment of the transmission path must be evaluated independently.

## 4. Conceptual TLS handshake

The TLS handshake is the process by which client and server negotiate security parameters, authenticate peers, and establish session keys.

A simplified TLS 1.3 flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as TLS Server
    C->>S: ClientHello (SNI, ALPN, supported versions, key share)
    S->>C: ServerHello (selected parameters, key share)
    S->>C: EncryptedExtensions
    S->>C: Certificate
    S->>C: CertificateVerify
    S->>C: Finished
    C->>S: Finished
    Note over C,S: Both parties use session keys to protect application data
    C->>S: Encrypted application data
    S->>C: Encrypted application data
~~~

The diagram illustrates a typical TLS 1.3 handshake, which may vary when using PSK, session resumption, or client certificate authentication.

### 4.1. ClientHello

The client sends negotiation details such as supported TLS versions, algorithm groups, key shares, SNI, and ALPN. These fields allow the server to select the appropriate configuration and service.

### 4.2. ServerHello and key establishment

The server selects supported parameters and sends the data needed for both sides to derive session keys. With modern configurations, ephemeral key exchange provides forward secrecy.

### 4.3. Certificate and signature

The server sends its certificate chain and proof of possession of the corresponding private key. The client verifies the handshake signature to confirm the peer holds the private key associated with the certificate.

### 4.4. Finished and application data

Both parties confirm the handshake transcript using authentication data. Once the handshake completes, application data is encrypted and integrity-checked using the session keys.

### 4.5. TLS 1.2 and TLS 1.3

Handshakes and parameter sets differ across versions. TLS 1.3 removes many legacy algorithms and streamlines the handshake; TLS 1.2 can still be used with secure configurations when compatibility is required. Do not assume every endpoint supporting TLS 1.2 is weak; inspect actual ciphers and settings.

## 5. Server certificate verification

Encryption is only meaningful if the client connects to the legitimate server. If the client fails to verify server identity, an intermediary can stand up a rogue endpoint and terminate a separate TLS session with the client.

### 5.1. Certificate chain

A server certificate is typically signed by an intermediate CA, linking back to a root CA trusted by the client. The client must verify the signature chain and trust anchor against its configured trust store or policy.

The server should send all required intermediate certificates. The root certificate is normally already in the client's trust store and does not need to be sent as part of the chain.

### 5.2. Hostname verification

The hostname accessed by the client must match an appropriate Subject Alternative Name (SAN) in the certificate. Common Name (CN) should not be used as a substitute for SAN in modern deployments.

For example, if a client accesses `api.example.test`, the certificate needs a SAN matching that hostname. A certificate with a valid signature that does not match the hostname must still be rejected.

### 5.3. Validity period

The client checks that the current time falls within the certificate's Not Before and Not After bounds. Incorrect system clocks can cause verification failures or skew expiration checks.

### 5.4. Key usage and extended key usage

Certificates must have appropriate usage extensions, such as server authentication. Both client and server must enforce appropriate policies for the certificate type and role.

### 5.5. Revocation

A certificate can be revoked prior to expiration. Depending on the system, status checking may use OCSP, OCSP stapling, CRLs, or dedicated trust management mechanisms.

Not all clients handle revocation identically. Understand actual client behavior, caching durations, and how the system reacts when revocation status cannot be checked.

## 6. Subject Alternative Name, wildcards, and hostnames

SAN is critical for specifying the hostnames protected by a certificate.

### 6.1. Specific SANs

A certificate can contain multiple DNS names to cover a related group of endpoints. Include only hostnames that are genuinely required and under authorized management.

### 6.2. Wildcard certificates

A wildcard certificate can cover a single hostname label level per verification rules, such as `*.example.test`. It does not automatically cover deeper multi-level hostnames.

Wildcards reduce certificate counts, but the private key becomes an asset with a broad blast radius. If the key is compromised, multiple services can be affected.

### 6.3. Avoid overly broad SANs

Do not include internal hostnames, test environments, or unnecessary system names in public certificates. SANs can disclose service naming structures and expand impact if the key is compromised.

### 6.4. Hostname aliases and CNAMEs

If a DNS alias points to a service, the client still verifies the hostname it used to connect. Certificate, SNI, and routing configurations must be compatible with the public/alias name in use.

## 7. Certificate lifecycle management

Digital certificates follow a lifecycle from request, issuance, deployment, renewal, and rotation through revocation.

### 7.1. Issuance

Issue certificates only for verified hostnames and subjects. Use organization-trusted CAs, approval workflows, and least-privilege issuance permissions.

### 7.2. Deployment

Deploy the certificate chain and private key to the correct endpoints. Restrict key read permissions, and avoid embedding keys in source code, images, or logs.

### 7.3. Renewal

Renew before expiration with sufficient buffer to handle DNS, CA, deployment, or propagation errors. Automate renewals, but monitor outcomes and verify that the new certificate is actually being served by endpoints.

### 7.4. Rotation

Rotation replaces certificates or keys on a planned schedule, upon policy changes, or when key exposure is suspected. In distributed systems, roll out sequentially to prevent outages.

### 7.5. Revocation

When a private key is compromised or a certificate is no longer permitted for use, revoke it via CA procedures and replace the certificate. Simultaneously inspect endpoints, key copies, secret stores, and legacy deployments.

### 7.6. Cleanup

Remove old certificates/keys from locations where they are no longer needed per retention and investigation policies. Do not delete evidence prior to completing incident response procedures.

## 8. Protecting private keys

The private key is the most sensitive component of a certificate. If compromised, an attacker can impersonate the endpoint whenever clients trust the certificate and connect to the rogue server.

Controls:

- Generate keys in controlled environments.
- Use HSMs, KMS, or suitable secret managers whenever possible.
- Restrict private key read/export permissions.
- Never commit keys to repositories.
- Do not embed keys in container images or build artifacts.
- Do not share a single private key across multiple services unnecessarily.
- Audit key access and export operations.
- Maintain procedures for rotation and compromise handling.
- Back up according to policy with appropriate access controls and encryption.

### 8.1. Separation of privileges

Permissions to issue certificates, deploy certificates, and access private keys can belong to distinct roles. Separation of duties reduces the risk that a single account can self-issue and use credentials across multiple systems.

### 8.2. Keys in containers and orchestration

Do not bake private keys into images. Use secret mounts or platform-supported workload identity mechanisms, restricting which namespaces and service accounts can access them.

### 8.3. Key logging and debugging

Do not enable TLS key logging in production unless governed by an approved, controlled, tightly scoped diagnostic procedure. A key log file allows decryption of corresponding recorded traffic.

## 9. TLS versions and cipher suites

### 9.1. Protocol versions

Prefer TLS 1.3 when clients and infrastructure support it. Retain TLS 1.2 where compatibility requires it with secure cipher configurations. Disable SSL and legacy TLS versions no longer supported under policy.

Do not enable legacy protocols solely to resolve compatibility errors without identifying affected clients, risk levels, and exception expiration dates.

### 9.2. Cipher suites

Prefer modern cipher suites using authenticated encryption with associated data (AEAD), such as platform-supported AES-GCM or ChaCha20-Poly1305 options.

Avoid weak or obsolete choices such as RC4, DES/3DES, export ciphers, NULL encryption, and configurations lacking adequate integrity authentication.

### 9.3. Differences in TLS 1.3

TLS 1.3 cipher suites specify the encryption and hash algorithms for record protection; key exchange and signatures are negotiated separately. Do not apply TLS 1.2 cipher suite interpretations directly to TLS 1.3.

### 9.4. Forward secrecy

Use appropriate ephemeral key exchange mechanisms to reduce the risk that a future compromise of a long-term private key allows decryption of previously recorded traffic. Forward secrecy does not protect an endpoint that is already compromised during an active session.

### 9.5. Compression and legacy algorithms

Do not enable TLS compression or deprecated algorithms without an evaluated compatibility requirement. Keep runtimes, TLS libraries, and operating systems patched.

## 10. SNI and multiple hostnames on one endpoint

Server Name Indication (SNI) allows the client to send the target hostname in ClientHello so the server selects the matching certificate and virtual host configuration.

A single listener may serve multiple hostnames. Ensure:

- Valid hostnames map to the correct certificates.
- Unknown hostnames do not fall back to a sensitive virtual host.
- The default certificate does not inadvertently disclose internal services or hostnames.
- Certificates and routing are updated in sync.
- SNI is not treated as proof of user authorization.

SNI aids in endpoint/certificate selection. It does not replace client-side hostname verification or application-level authorization checks.

## 11. ALPN and application protocols

Application-Layer Protocol Negotiation (ALPN) lets client and server negotiate the application protocol running over the TLS connection.

Examples:

- `http/1.1`
- `h2` for HTTP/2
- `h3` for HTTP/3 over QUIC/TLS 1.3

Ensure the negotiated protocol aligns with the endpoint and policy. Reverse proxies, gateways, and backends must remain consistent on protocols, headers, and connection handling.

Do not infer that a connection is secure simply because ALPN selects HTTP/2 or HTTP/3. Authentication, authorization, and application controls must still be enforced.

## 12. Mutual TLS (mTLS)

Standard TLS typically authenticates the server to the client. Mutual TLS requires both client and server to authenticate using certificates.

mTLS is commonly used for:

- Service-to-service communication in internal environments.
- Workload connections to sensitive APIs.
- Partner integrations or managed devices.
- Control plane and data plane communications.
- Systems requiring transport-layer client identification.

### 12.1. Client certificate verification

The server must check:

- Certificate chain to a trusted client CA.
- Validity period and certificate status.
- Appropriate key usage and extended key usage.
- SAN or identity claim mapped to the workload/client.
- Policy for allowed issuers, namespaces, or groups.
- Rotation and revocation procedures.

Do not merely check that the certificate has a valid signature. Determine which workload the client certificate corresponds to and whether that workload is authorized to call the specific API.

### 12.2. mTLS does not replace authorization

A service with a valid certificate should still be permitted to call only authorized APIs and operations. Mapping certificate identity to service identity, role, and scope must be explicit.

### 12.3. Trust domains and private CAs

When using a private CA for workloads, manage trust domains, issuance, rotation, and environment separation. Do not trust every certificate signed by an overly broad CA when only a specific group of services should be allowed to connect.

### 12.4. Zero-downtime rotation

In multi-service environments, a parallel trust period for both old and new CAs/certificates may be necessary before retiring legacy trust on schedule. Track workloads that have not updated to avoid disruptions.

## 13. TLS termination and trust boundaries

TLS can terminate at multiple locations:

- Load balancer.
- Reverse proxy.
- API gateway.
- Kubernetes ingress.
- Service mesh sidecar.
- Directly at the application.

### 13.1. TLS termination at load balancers

The client establishes TLS to the load balancer. If the load balancer forwards HTTP to the backend, the internal segment is unencrypted at the application layer.

This may be acceptable within a controlled network zone under a specific threat model, but data sensitivity, network boundaries, access privileges, and internal eavesdropping risks must be assessed.

### 13.2. Re-encryption to the backend

The load balancer can initiate a new TLS connection to the backend. Backend certificates, hostnames or identities, and CA trust must be verified. Enabling encryption without verifying the backend server still poses a risk of connecting to the wrong endpoint.

### 13.3. End-to-end TLS

In certain architectures, TLS is maintained all the way to the end application or across proxies with independent authentication. Clearly identify where data is decrypted and which components have access to plaintext.

### 13.4. Forwarded headers

Proxies may insert `X-Forwarded-Proto`, `Forwarded`, or similar headers so backends know the original request used HTTPS. Backends should trust headers only from authenticated proxies or controlled proxy networks.

If a client can inject forged headers and the backend trusts them, redirect logic, `Secure` cookies, or URL generation can be subverted.

### 13.5. Proxy protocol and identity propagation

If PROXY protocol or connection metadata propagation mechanisms are used, accept them only from trusted proxies. Do not open listeners to arbitrary sources capable of self-declaring client addresses or connection metadata.

## 14. HTTP redirects, HSTS, and HTTPS protection

### 14.1. Redirecting HTTP to HTTPS

Redirects move clients to HTTPS, but the initial request may still travel over HTTP if a user begins from an insecure URL. For sensitive data, do not rely solely on redirects.

### 14.2. HTTP Strict Transport Security (HSTS)

HSTS instructs browsers that have received the policy to use HTTPS for the hostname over a specified duration.

Example header:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Enable `includeSubDomains` only after verifying every in-scope subdomain supports HTTPS. Preloading requires a dedicated process and understanding of long-term implications.

### 14.3. Secure cookies

Session cookies should carry the `Secure` attribute so they are transmitted only over HTTPS. Combine with `HttpOnly`, `SameSite`, and appropriate session controls. TLS does not protect cookies against XSS or session abuse on a compromised endpoint.

### 14.4. Do not leave sensitive HTTP endpoints running in parallel

Review HTTP listeners, alternate ports, health endpoints, and secondary hostnames. If HTTP must remain for internal use or redirects, restrict its functionality and network access.

## 15. TLS session resumption and 0-RTT

### 15.1. Session resumption

TLS can reuse session state to reduce handshake overhead. Ticket keys, lifetimes, and sharing scope across servers must be managed.

If a ticket key is compromised, the impact may include impersonation or decryption depending on protocol details and implementation. Protect and rotate ticket keys according to platform guidance.

### 15.2. TLS 1.3 0-RTT

0-RTT allows clients to send early data when resuming a session. 0-RTT data carries replay risks under certain conditions.

Do not allow 0-RTT for non-idempotent operations or actions with side effects unless the system implements robust anti-replay controls. Evaluate endpoints, methods, and permitted early data individually.

### 15.3. Session lifetime

Limit resumption lifetimes and mechanisms according to risk. When rapid revocation is needed, understand how tickets and session caches are invalidated across all nodes.

## 16. DNS, routing, and TLS identity

TLS verifies the hostname a client connects to, while DNS and routing determine which address the client reaches.

Consider:

- Are DNS records managed and monitored?
- Are legacy hostnames pointing to ownerless endpoints?
- Do CNAMEs point to decommissioned third-party services?
- Does split-horizon DNS create discrepancies between internal and external views?
- Do certificate SANs cover the exact hostnames in use?
- Does SNI routing map to the intended virtual hosts?
- Are there subdomain takeover or dangling endpoint risks?

A valid certificate for a hostname does not prove the DNS target or backend service remains under organizational control. Manage DNS records, domain ownership, and service lifecycles together.

## 17. Service-to-service TLS and workload identity

In microservices environments, extensive communication occurs within internal networks. Never assume internal traffic is safe solely because it resides in a private subnet.

Designs should:

- Define explicit service identities.
- Use mTLS or encryption/authentication appropriate to the threat model.
- Restrict trust across namespaces, workloads, and environments.
- Automate certificate management with appropriate lifetimes.
- Verify peer identity on each connection or via platform mechanisms.
- Combine network policies with application-level authorization.
- Monitor certificate rotation and handshake errors.
- Avoid sharing a single client certificate across unrelated services.

A service mesh can automatically issue and rotate certificates, but control planes, CAs, trust domains, and policies still require governance. Mesh misconfiguration can create an overly broad trust domain.

## 18. TLS endpoints on cloud and container platforms

TLS endpoints can live on managed load balancers, API gateways, ingress controllers, CDNs, or workloads.

### 18.1. Managed certificates

Cloud services can manage issuance and renewal. Owners still must verify hostnames, domain validation, certificate manager permissions, and which certificates are attached to which endpoints.

### 18.2. Secret and key access

Restrict which workloads, operators, and users can read or export private keys. Monitor KMS, secret manager, and certificate manager audit logs.

### 18.3. Ingress and gateways

Review:

- TLS listeners and host rules.
- Default certificates.
- TLS policies and protocol versions.
- HTTP redirects.
- Client authentication.
- Backend protocols and trust.
- Secret references and namespaces.
- Fallback behavior when certificates are missing or expired.

### 18.4. Public and private endpoints

Internal endpoints also require inventories and trust controls. Do not casually choose public or private certificates without evaluating client audiences, hostnames, and CA trust.

## 19. TLS inspection and enterprise proxies

Some enterprise environments deploy TLS inspection proxies to inspect traffic. The proxy terminates TLS from the client and opens a separate TLS connection to the server.

This alters trust boundaries:

- Clients trust the inspection CA installed by the organization.
- The proxy can read plaintext during inspection.
- The proxy must safeguard its private keys and logs.
- The proxy-to-server connection must still validate the real server's certificate properly.
- Applications using certificate pinning may be incompatible.
- Policies must govern sensitive data exclusions, exceptions, and access privileges.

TLS inspection should not be treated as end-to-end encryption. Trust boundaries and the scope of data readable by proxies must be explicitly documented and controlled.

## 20. Certificate pinning and client trust

Certificate pinning is a mechanism by which a client restricts which certificates or public keys it accepts for a service.

Pinning can reduce certain risks from CA compromise or altered trust stores, but introduces operational overhead:

- Outdated pins can break client connectivity during certificate/key rotation.
- Emergency certificate replacement becomes harder to handle.
- Backup pins and transition plans are required.
- Misconfigured rollouts risk locking users out of the service.

Do not deploy pinning under the assumption that it is universally safer than standard certificate chain verification. Evaluate client platforms, threat models, update cadence, and recovery procedures.

## 21. TLS-related misconfigurations and attack patterns

| Issue | Impact | Control |
|---|---|---|
| Certificate expired | Clients reject connections or users bypass warnings | Automated renewal and alerts |
| Hostname mismatch | Clients may connect to wrong endpoint if checks are skipped | Accurate SANs and hostname verification |
| Untrusted chain | Issuer cannot be verified | Complete chain and proper trust store |
| Weak protocol | Reduced protection or legacy compatibility exposure | Enable supported versions only |
| Weak cipher | Weakened session confidentiality/integrity | Modern cipher policy |
| Private key exposure | Endpoint impersonation or session impact | HSM/KMS, access controls, rotation |
| TLS downgrade | Negotiation of weaker parameters under attack conditions | Disable weak protocols and enforce modern settings |
| Missing mTLS validation | Clients not properly authenticated | Verify chain, identity, and policy |
| Incorrect proxy trust | Spoofed headers or plaintext internal hops | Explicit proxy trust and re-encryption |
| Misconfigured HSTS | Browsers may still use HTTP or break subdomains | Tested rollout |
| Session ticket key exposure | Session resumption compromise | Protect and rotate ticket keys |
| 0-RTT replay | Replay of requests with side effects | Disable or restrict 0-RTT |
| Dangling DNS | Hostname points to unowned service | DNS inventory and cleanup |
| Unmonitored internal TLS | Weak endpoints overlooked | Inventory and periodic checks |

Do not conclude a TLS endpoint is secure simply because a browser displays a padlock icon. Inspect hostnames, chains, protocols, key management, proxy paths, and actual consumers.

## 22. Monitoring and alerting for TLS endpoints

### 22.1. Monitoring certificate expiry

Set multi-stage alerts well ahead of expiration to allow time for renewal and deployment. Alerts should include owners and escalation paths.

### 22.2. Monitoring certificate changes

Track issuers, SANs, serial numbers, fingerprints, and public keys per policy. Unexpected changes may stem from legitimate renewals or incidents; reconcile against change records.

### 22.3. Handshake telemetry

Monitor:

- Negotiated TLS versions.
- Cipher suites and ALPN.
- Handshake failures and alerts.
- Client certificate failures.
- Unrecognized hostnames/SNI.
- Rate of connections from legacy clients.
- Backend certificate verification failures.

Do not log private keys, session secrets, or sensitive handshake material.

### 22.4. Certificate Transparency

For public certificates, monitoring Certificate Transparency logs helps detect unexpected certificates issued for organizational domains. Owners must verify alerts, as some certificates may be legitimately issued by providers or automated systems.

### 22.5. Endpoint discovery

Combine DNS inventories, cloud asset inventories, load balancer configurations, service discovery, and authorized network monitoring data. Periodically search for new endpoints, ownerless endpoints, and unlisted TLS ports.

## 23. TLS and certificate compromise incident response

When a private key or certificate is suspected of compromise:

1. Record the endpoint, certificate fingerprint, issuer, timestamp, and indicators.
2. Identify which private keys may be affected and where they are deployed.
3. Assess the scope of hostnames, services, tenants, and clients trusting the certificate.
4. Preserve audit logs, deployment history, and relevant evidence.
5. Approve containment following incident response procedures.
6. Revoke the certificate and issue a new key/certificate through trusted procedures.
7. Update endpoints, load balancers, proxies, ingress, and client trust stores as needed.
8. Rotate related secrets, session ticket keys, or credentials if compromise is evidenced.
9. Verify endpoints serve the new chain and clients reject the old certificate per policy.
10. Inspect traffic, DNS, and anomalous activity during the suspected window.
11. Update inventories, owners, alerts, and root cause documentation.

Do not replace only the certificate file while reusing a compromised private key. When a key is compromised, generate a new key and manage the new certificate accordingly.

## 24. Controlled TLS endpoint testing procedure

### Step 1: Confirm scope

Record hostnames, ports, environments, endpoint owners, test origin, and boundaries. Test only systems authorized by the organization.

### Step 2: Gather configuration

Collect listener configurations, TLS termination details, protocol policies, certificate chains, SANs, trust stores, SNI, ALPN, and mTLS settings where applicable.

### Step 3: Inspect certificates

Verify:

- Subject and SAN match the hostname.
- Chain links to the expected trust anchor.
- Validity period and system clocks.
- Key usage and extended key usage.
- Issuer, serial, and fingerprint.
- Revocation status per policy.

### Step 4: Inspect protocols and ciphers

Use approved TLS scanners or tools to confirm supported versions and cipher suites. Avoid stress testing or broad unscheduled scanning.

### Step 5: Check hostnames and SNI

Connect with the exact hostname and confirm the proper certificate and virtual host are selected. Test secondary hostnames only when within scope.

### Step 6: Check mTLS

For endpoints requiring client certificates, verify valid clients are accepted and clients lacking certificates or presenting untrusted certificates are rejected. Use dedicated test certificates.

### Step 7: Check proxy paths

Confirm where TLS terminates, whether the backend is re-encrypted, and that forwarded headers are trusted only from approved proxies.

### Step 8: Check HTTP security behavior

Confirm HTTPS redirects, HSTS, Secure cookies, and cache/header policies are appropriate. Do not rely on homepage responses alone.

### Step 9: Record evidence

Document timestamps, tools, endpoints, certificate fingerprints, negotiated versions/ciphers, results, and owners. Never store private keys or session secrets in reports.

### Step 10: Regression

After configuration changes, retest both valid clients and cases that must be rejected. Confirm production endpoints and backend paths actually enforce the new policy.

## 25. Example inspection commands within approved scope

The following commands illustrate observing an approved endpoint. Replace the hostname with a test endpoint authorized for your team.

Inspect handshake, SNI, and certificate chain:

~~~bash
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts -verify_return_error
~~~

Inspect HTTPS response headers:

~~~bash
curl -I https://api.example.test/health
~~~

View certificate details from a legitimately provided file:

~~~bash
openssl x509 -in server-cert.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

These commands do not replace full cipher checks, proxy configuration reviews, mTLS policies, or application authorization verification. Do not pass options that disable certificate verification during security validation tests, as doing so hides the exact failures you need to detect.

## 26. Practical example: public API via load balancer and internal backend

An organization exposes a public API through a load balancer. The load balancer holds the public certificate and forwards requests to multiple backend services inside a private network.

Assessment workflow:

1. **Mapping:** document public hostnames, listeners, certificates, load balancers, backend services, and network segments.
2. **Certificate verification:** inspect SANs, chain, expiry, issuer, and private key storage.
3. **Protocol checks:** confirm TLS 1.2/1.3 per policy and disable weak protocols.
4. **SNI/ALPN checks:** confirm hostname routing and application protocols match expectations.
5. **Internal hop checks:** determine whether backends receive HTTP or TLS; if internal protection is required, enable re-encryption and verify backend certificates.
6. **Forwarded header checks:** trust headers only from authenticated load balancers; ensure backends reject spoofed client values.
7. **Authorization checks:** ensure APIs still verify users, scopes, and resource permissions after TLS.
8. **Monitoring checks:** verify alerting for certificate expiry, handshake failures, and fingerprint changes.
9. **Rotation checks:** deploy new certificates with zero-downtime procedures and confirm all nodes serve the updated version.
10. **Reporting:** document endpoints, configurations, risks, owners, and remediation deadlines.

The desired outcome is clear trust boundaries at every hop, accurate server verification by clients, rejection of spoofed connection metadata by backends, and managed certificate lifecycles.

## 27. TLS endpoint inventory template

Illustrative metadata example:

~~~yaml
endpoint_id: API-PUBLIC-001
hostname: api.example.test
port: 443
environment: production
service_owner: api-platform
termination:
  component: public-load-balancer
  downstream_protocol: tls
tls_policy:
  minimum_version: TLSv1.2
  preferred_version: TLSv1.3
  legacy_protocols: disabled
  approved_cipher_policy: platform-modern-default
certificate:
  issuer: approved-public-ca
  san:
    - api.example.test
  private_key_location: managed-key-store
  renewal: automated
  expiry_monitoring: enabled
client_authentication:
  mtls: false
http:
  hsts: enabled
  redirect_http: enabled
monitoring:
  handshake_failures: enabled
  certificate_changes: enabled
  expiry_alerts: enabled
review:
  owner: api-platform
  date: "2027-05-01"
~~~

These values are illustrative only. Actual policies must align with supported clients, organizational standards, and platform capabilities.

## 28. Common mistakes

**Enabling HTTPS and calling it done:** hostname verification, protocol policy, certificate lifecycles, and proxy paths must still be reviewed.

**Skipping client-side certificate verification:** encrypting to an unverified endpoint does not ensure connection to the legitimate server.

**Using expired certificates or wrong SANs:** legitimate clients may reject connections or users may be trained to click through warnings.

**Omitting intermediate certificates:** some clients cannot build the chain even when the server certificate itself is valid.

**Sharing private keys too broadly:** a single key compromise can impact multiple services and hostnames.

**Allowing legacy TLS indefinitely for compatibility:** exceptions require an owner, compensating controls, and an expiration date.

**Assuming mTLS replaces authorization:** certificates identify clients but do not grant blanket permissions across APIs.

**Encrypting only from client to load balancer:** neglecting internal hops after TLS termination can expose plaintext.

**Trusting `X-Forwarded-Proto` from any source:** clients can spoof headers if backends fail to restrict trusted proxies.

**Failing to monitor certificate expiry:** automated renewal can fail silently without alerts.

**Skipping key rotation after compromise:** issuing a new certificate with the same compromised key does not remediate exposure.

**Enabling 0-RTT on every endpoint:** requests with side effects may face replay risks.

**Deploying pinning without a recovery plan:** certificate rotation can sever legitimate client connectivity.

**Testing public endpoints only:** internal services, admin ports, and staging can also serve as attack vectors.

## 29. TLS endpoint review checklist

- [ ] Public, internal, admin, and third-party TLS endpoints are inventoried.
- [ ] Each endpoint has a hostname, port, owner, and environment.
- [ ] TLS termination points and all downstream hops are identified.
- [ ] Clients verify certificate chains and hostnames.
- [ ] SANs match the hostnames in use.
- [ ] Certificate validity, issuer, key usage, and trust chains are valid.
- [ ] Intermediate certificates are deployed completely.
- [ ] Private keys are protected with least privilege in appropriate stores.
- [ ] Certificate renewal, rotation, and revocation have owners.
- [ ] TLS 1.3 is preferred where compatible; TLS 1.2 is securely configured when needed.
- [ ] Deprecated SSL and TLS versions are disabled per policy.
- [ ] Modern cipher suites and authenticated encryption are used.
- [ ] Forward secrecy is supported per platform configuration.
- [ ] SNI selects the proper certificate and virtual host.
- [ ] ALPN negotiates only supported protocols.
- [ ] mTLS verifies chain, client identity, and authorization where used.
- [ ] Backend hops are re-encrypted when required by the threat model.
- [ ] Forwarded headers are trusted only from authenticated proxies.
- [ ] HTTP redirects, HSTS, and Secure cookies are configured appropriately.
- [ ] Session ticket keys and 0-RTT have explicit policies.
- [ ] DNS, CNAMEs, and dangling endpoints are reviewed.
- [ ] TLS inspection proxies have clear trust boundaries and data policies.
- [ ] Certificate expiry, fingerprint changes, and handshake failures are monitored.
- [ ] Testing covers certificates, hostnames, protocols, ciphers, SNI, ALPN, and mTLS.
- [ ] Incident response procedures exist for private key compromise.
- [ ] Inventory, evidence, owners, and review schedules are up to date.

## 30. Conclusion

TLS endpoints represent critical protective boundaries in the network attack surface. A secure connection requires multiple simultaneous conditions: clients properly verify server identity, certificate chains and hostnames are valid, protocols and ciphers follow modern baselines, private keys are protected, and hops after TLS termination maintain clear trust boundaries.

Managing TLS does not end at installing a certificate. Organizations must inventory endpoints, manage certificate lifecycles, automate monitored renewals, rotate when necessary, pair mTLS with identity mapping and authorization, and protect proxies, DNS, session resumption, and application protocols. Periodic testing combined with monitoring of expirations, handshakes, and certificate changes helps catch misconfigurations before they cause outages or widen attack paths.

## Key Terms to Remember

- **TLS endpoint:** a network endpoint that establishes or terminates a TLS connection.
- **TLS handshake:** the process of negotiating parameters, authenticating peers, and establishing session keys.
- **Certificate chain:** the sequence of certificates linking a server certificate to a trust anchor.
- **SAN:** Subject Alternative Name, the list of identities such as DNS hostnames inside a certificate.
- **Hostname verification:** verifying that the hostname accessed by the client matches the certificate.
- **Private key:** the secret key used to prove possession of a public key or perform signing.
- **Cipher suite:** the set of algorithms used to protect a TLS connection per protocol version.
- **Forward secrecy:** the property limiting exposure of past sessions if a long-term key is later compromised.
- **SNI:** Server Name Indication, the hostname sent by the client so the server selects the matching certificate/virtual host.
- **ALPN:** Application-Layer Protocol Negotiation, used to negotiate the application protocol.
- **mTLS:** mutual TLS, a mechanism authenticating both client and server with certificates.
- **TLS termination:** the point where a TLS connection is decrypted or terminated.
- **HSTS:** HTTP Strict Transport Security, a policy instructing browsers to use HTTPS.
- **OCSP:** Online Certificate Status Protocol, a mechanism for querying certificate revocation status.
- **0-RTT:** a mechanism for sending early data when resuming a TLS 1.3 session, carrying replay risks.
- **Certificate pinning:** restricting which certificates or public keys a client accepts.

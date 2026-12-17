# TLS Termination at Proxies, Load Balancers, and Gateways

In modern service architectures, client connections typically traverse one or more intermediary components such as reverse proxies, load balancers, gateways, CDNs, or application-protection appliances. These components may simply forward TLS streams, or they may terminate TLS sessions, decrypt payloads, process requests, and forward them to backend systems.

Terminating TLS at an intermediary changes authentication and data-protection boundaries. The client authenticates the certificate of the terminating proxy or gateway; the proxy becomes a point able to read decrypted content. If the proxy opens a new TLS session to backend servers, that is an independent session and the proxy must verify the backend server identity per policy. Encryption on the downstream hop does not prevent the proxy from reading data at the boundary between the two sessions.

This lesson belongs to the **SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION** module, chapter **Applications and Deployment Architectures**. The content covers TLS termination, certificate authentication, and trust-boundary protection at a general security level, independent of programming languages and deployment platforms.

After this lesson, learners can:

- Explain TLS termination and the roles of proxies, load balancers, and gateways.
- Distinguish TLS passthrough, termination, and re-encryption.
- Identify which party is the TLS peer and which is authenticated by the client at each hop.
- Design backend certificate verification and mTLS between components.
- Manage private keys, certificates, trust stores, and deployment lifecycles at termination points.
- Protect plaintext data, forwarded headers, client identities, and logs.
- Evaluate risks when multiple proxies or multiple TLS hops exist.
- Build tests for wrong certificates, weak configurations, plaintext fallback, and certificate rotation errors.

## 1. What Is TLS Termination?

TLS termination occurs when a component receives a TLS connection, executes the handshake with the remote peer, decrypts TLS records, and processes the inner application data. That component serves as one endpoint of the TLS session and must present an appropriate certificate when acting as the TLS server.

In HTTPS connections via a reverse proxy, the client typically establishes TLS with the proxy. The proxy decrypts HTTP, applies routing or security policies, and sends requests to the backend. The backend does not directly participate in the client-facing TLS session.

~~~text
Client
   |
   |  External TLS session
   v
Proxy / Load Balancer / Gateway
   |
   |  Internal HTTP or a new TLS session
   v
Backend Application
~~~

When a proxy terminates TLS, it can inspect plaintext requests and responses during processing. It can read hostname, path, headers, cookies, tokens, and bodies within configured permissions. This enables application-layer features such as path-based routing, WAF, authentication, content filtering, caching, or rate limiting.

TLS termination does not always mean traffic behind the proxy travels unencrypted. The proxy can establish a new TLS session to the backend. However, the two sessions are independent and the proxy acts as the decryption point in between.

### Who Is the Authenticated Peer?

In the TLS session from client to proxy:

- The client is the TLS client.
- The proxy is the TLS server.
- The client verifies the proxy's certificate chain, identity, and certificate purpose.
- The proxy proves ability to use the corresponding private key through the handshake protocol.

If the proxy connects to the backend via TLS, the roles reverse from that perspective:

- The proxy is the TLS client.
- The backend is the TLS server.
- The proxy must verify the backend certificate and service name or identifier.
- The backend may require the proxy to present a client certificate for mutual authentication using mTLS.

Thus, a client successfully authenticating the proxy does not prove the backend has been authenticated. Each TLS session requires its own peer-authentication policy.

## 2. Common TLS Forwarding Models

Three common models are passthrough, termination without re-encryption, and termination with re-encryption.

### TLS Passthrough

The proxy forwards the TLS stream to the origin server without decrypting it. The client and origin server are the two endpoints of the same TLS session.

~~~text
Client  ================= TLS =================  Origin
                    |
               Proxy forwards
             without decrypting
~~~

The client verifies the origin's certificate. The proxy does not need the origin certificate's private key if it only forwards bytes. Because the proxy generally cannot inspect encrypted HTTP content, application-layer features are limited.

### TLS Termination and Plaintext Forwarding

The proxy terminates TLS from the client and forwards data to the backend over an unencrypted connection.

~~~text
Client  ===== TLS =====>  Proxy  ----- HTTP -----  Backend
                         decrypts
~~~

TLS protects only the client-to-proxy hop. Data behind the proxy can be read or modified if internal networks, hosts, or transport paths are not protected by other controls. Use this model only when network boundaries, data sensitivity, and risks have been assessed, appropriate compensating controls exist, and explicit approval is granted.

### TLS Termination and Re-Encryption

The proxy decrypts the external session, processes the request, and then establishes a new TLS session to the backend.

~~~text
Client  ===== TLS 1 =====>  Proxy  ===== TLS 2 =====>  Backend
                              |
                       decrypts and processes
~~~

TLS 1 and TLS 2 have independent keys, certificates, transcripts, and peers. The proxy must verify the backend as a TLS client. The backend can verify the proxy using mTLS. This is a common model when HTTP processing at the proxy is needed while still protecting data across downstream networks.

### Quick Comparison

| Criterion | Passthrough | Termination + Plaintext | Termination + Re-Encryption |
|---|---|---|---|
| Proxy terminates client TLS | No | Yes | Yes |
| Proxy reads HTTP content | No | Yes | Yes |
| Client authenticates | Origin | Proxy | Proxy |
| Separate TLS to backend | Not needed | No | Yes |
| Proxy verifies backend cert | Not at TLS layer | No if backend is plaintext | Yes, mandatory per policy |
| Data after proxy | Same TLS session | Plaintext | Protected by new TLS session |
| Can inspect HTTP at proxy | No | Yes | Yes |
| Special protection points | Routing and metadata | Proxy and backend network | Proxy, both sessions, and upstream trust store |

Product names do not determine the model. A load balancer may operate in L4 passthrough mode or L7 termination mode depending on configuration. Verify actual behavior rather than inferring from appliance names.

## 3. Roles of Reverse Proxies, Load Balancers, and Gateways

### Reverse Proxy

A reverse proxy receives requests on behalf of one or more backends. When terminating TLS, it typically routes by hostname, path, header, or application attributes. It can also enforce authentication, WAF, caching, protocol translation, and traffic controls.

Because the proxy sees decrypted data, it must be treated as a component with access to application data. Permissions to inspect bodies, tokens, and cookies must be restricted. Logs and traces must avoid storing secrets beyond operational needs.

### Load Balancer

A load balancer distributes connections or requests across multiple servers. At Layer 4, it can forward TCP without decrypting TLS. At Layer 7, it commonly terminates TLS to inspect HTTP and route based on content.

If the load balancer terminates TLS, client-facing certificates and private keys are managed at the load balancer. If it connects via TLS to backends, it must verify the certificate and identity of each backend. Do not skip backend name verification merely because servers reside in a private network.

### API Gateway

An API gateway typically terminates TLS to authenticate clients, enforce API policies, rate-limit, validate tokens, route, and record activity. It may use mTLS to authenticate downstream or upstream workloads.

The gateway must distinguish TLS peer identity from end-user identity. If a gateway authenticates an application via a client certificate, that verifies only the application or workload matching the certificate; it does not automatically authenticate the end user acting inside that application.

### CDN and Edge Proxy

A CDN or edge proxy can terminate TLS near users, cache content, and connect to the origin. In that role, the CDN is a decryption point and must be accounted for in the trust model. If the edge connects back to the origin, verify the origin certificate and consider mTLS or an equivalent origin-authentication mechanism.

Internal networks or CDN provider networks should not be assumed trustworthy merely because they sit outside the public Internet. Every hop needs explicit identity, authentication, and data-transport policies.

## 4. Certificates and Identities at Termination Points

A proxy or gateway terminating TLS as a server must possess a certificate matching the name or identifier accessed by clients. The certificate must be issued under a proper purpose profile, carry matching SANs, be valid, remain unrevoked per policy, and chain to a trust anchor accepted by clients.

Items to verify:

- SAN contains the DNS name or identifier requested by the client.
- Key Usage and EKU match server authentication.
- Complete certificate chain so clients can build the path.
- Algorithms and parameters satisfy policy.
- Certificate is bound to the right virtual host or listener.
- Corresponding private key is protected and usable in the termination environment.
- Old certificates are removed from configuration once rotation completes.

A proxy serving multiple hostnames may need multiple certificates or a single certificate carrying multiple SANs. SNI-based certificate selection must be configured accurately. However, SNI only helps the server pick configuration; the client must still verify the hostname in the certificate.

If a gateway uses a wildcard certificate, follow profile wildcard rules and limit name scope. Do not use broad wildcards as a substitute for managing identities across multiple domains with differing trust levels.

## 5. Managing Private Keys at Proxies and Gateways

When TLS terminates at a proxy, the server certificate's private key is used at that component. This is a high-value asset. If compromised, an attacker can impersonate the endpoint wherever clients trust the certificate, subject to DNS, routing, and other controls.

Protection principles:

**Limit where keys are stored.** Only components required to perform TLS termination may access the key. Do not distribute the same key to every server or every environment unnecessarily.

**Use appropriate protection environments.** Keys can be stored in HSMs or controlled key management services, especially for critical endpoints. If keys are stored on proxy systems, protect files, memory, process permissions, and backups.

**Separate administrative permissions.** Staff authorized to deploy configurations do not necessarily need key-export permissions. System operators do not necessarily need rights to use keys for other purposes.

**Monitor key usage.** Log key creation, import, replacement, and deletion; watch for anomalous access. Never write key material to logs.

**Separate environments and roles.** Do not use production keys in test environments. Consider separate identities for edge, gateway, and backend to limit blast radius.

**Prepare incident response.** When a key is suspected compromised, halt usage, revoke the certificate, issue a new key, update termination endpoints, and assess affected sessions or data.

If a proxy cluster spans multiple nodes, decide how keys are distributed. Copying keys onto every node enlarges the attack surface; using HSMs or centralized key services can avoid key export, though availability and service trust boundaries must be evaluated.

## 6. Backend Certificate Verification During Re-Encryption

A severe misconfiguration occurs when a proxy uses TLS to the backend but disables certificate validation. Data is encrypted, yet the proxy can connect to the wrong server undetected. Encryption without peer authentication does not guarantee backend identity.

The proxy must verify at minimum:

1. The backend certificate path terminates at an allowed trust anchor for the upstream hop.
2. The certificate is valid and revocation status satisfies policy.
3. The SAN or certificate identifier matches the expected backend.
4. Key Usage, EKU, and algorithms fit the server role.
5. Backend certificate and key belong to the right environment or service domain.
6. Any verification failure drops the connection per policy without falling back to plaintext.

If the backend uses an internal service name, the proxy must verify that exact logical name even when connecting to dynamic IP addresses. Routed target IP addresses and certificate identities are two distinct concepts.

### Separate Upstream Trust Stores

A proxy may require distinct trust stores for internal backends, partners, or separate domains. Avoid using an overly broad trust store for all upstreams if doing so allows an unrelated CA to authenticate arbitrary services.

Trust stores can be segmented by service group, environment, or trust domain. Trust anchor changes must be governed and audited. Never add a backend CA to a trust store automatically simply because a handshake failed.

### Health Checks and Business Connections

Load balancer health checks are also connections to backends. If health checks use HTTPS, verify certificates and identities according to appropriate configuration. A health check that skips verification should not be taken as proof that the backend is safely authenticated for business traffic.

Health checks may use dedicated endpoints and identities, but must avoid creating privileged access paths or leaking internal information.

## 7. mTLS Between Proxy and Backend

Mutual TLS enables both ends to verify each other. On the proxy-to-backend hop:

- The proxy verifies the backend's server certificate.
- The backend requests and verifies the proxy's client certificate.
- Both sides map peer identities to principals and enforce separate policies.

mTLS is useful when the backend should accept connections only from registered gateways or workloads. It reduces the risk that an arbitrary component on the internal network impersonates a valid proxy.

However, mTLS only authenticates identity at the transport connection layer. The backend still needs authorization to determine which APIs the proxy may call, which tenants it may access, or which actions it may execute.

### Proxy Identity vs. User Identity

If a proxy authenticates a user at the edge and then connects to the backend using the proxy's own client certificate, the backend sees the proxy's identity in the mTLS session. The backend does not automatically know who the original user is.

If forwarding user identity is required, the proxy must generate or relay an assertion/token from a trusted origin. The backend must verify the assertion's signature, issuer, audience, expiration, and permissions. Client-supplied headers such as X-User or X-Role must be stripped or overwritten before the proxy inserts verified values.

Never use the proxy's mTLS certificate as a substitute proof for end-user identity. The two identities have different purposes and lifecycles.

### Constraining Client Certificate Privileges

A proxy client certificate should represent a specific workload or role. Do not share one client certificate across all gateways if backends need to distinguish request sources. Separate identities can be issued by environment, service, or proxy cluster and mapped to constrained privileges.

## 8. Protecting Data After Decryption

TLS termination creates a plaintext processing zone. This zone may span memory, buffers, caches, temporary files, logging systems, traces, WAF engines, and internal queues.

Controls:

- Restrict processes and personnel permitted to access decrypted data.
- Never log passwords, tokens, session cookies, or secret keys.
- Mask or strip sensitive fields before writing logs and traces.
- Bound retention times of data in buffers and caches.
- Encrypt sensitive data at rest if persistence is required.
- Protect memory dumps and diagnostic tools.
- Patch proxies, gateways, and content-processing modules.
- Restrict administrative access and audit privileged actions.
- Separate environments handling sensitive data from test environments.
- Clarify which vendors or operators have access to payload contents.

If a proxy logs entire HTTP requests for troubleshooting, it may inadvertently record login credentials or personal data. Logging should favor minimal metadata, error codes, request IDs, and sanitized diagnostics.

WAFs or content filters may need to inspect request bodies. Limit maximum sizes, data types, decryption rules, and access permissions. Prevent decrypted content from flowing to external observability tools without proper controls.

## 9. Forwarded Headers and Source Identity

After terminating TLS, a proxy often adds or forwards metadata such as:

- Original host or hostname.
- Initial client IP address.
- Client-facing protocol.
- Request or trace ID.
- Verified user authentication information.

Headers like Forwarded, X-Forwarded-For, X-Forwarded-Proto, or X-Forwarded-Host can be helpful, yet they are not inherently trustworthy. Clients can send forged headers before reaching the proxy.

The edge proxy must define which headers may be accepted from clients, strip or overwrite untrusted values, and construct normalized metadata from the connection it directly observes. Backends should trust values added only by proxies on an authenticated peer list.

If multiple proxies are chained, explicitly specify which proxy is authorized to add, preserve, or remove each field. Never blindly read the first or last element of an address chain without knowing which hop produced it.

User identity information must be transmitted using a mechanism with clear integrity and origin. When using tokens or assertions, bind audience, issuer, expiration, purpose, and anti-replay protections by design.

## 10. SNI, Host Header, and Certificate Routing

SNI is sent during the TLS handshake so the server can select the certificate or configuration matching the name the client intends to reach. The HTTP Host header or authority is used for application routing after TLS is established.

These two values are related but not identical:

- SNI belongs to the TLS handshake layer.
- Host or authority belongs to the application protocol layer.
- The client must verify the certificate against the target name requested by the application.
- The proxy needs explicit rules when SNI and Host are inconsistent.

If a proxy selects a certificate based on SNI and then routes HTTP based on Host, configuration must prevent a client from authenticating one hostname while having its request routed to a different virtual host. Policy can reject mismatches or enforce clearly defined mapping rules.

Never use SNI as proof that a client is authorized to access a hostname. SNI is client-supplied routing data; client authentication and authorization must be performed separately.

## 11. Certificate Rotation and Zero-Downtime Deployment

Proxy certificates routinely require renewal or replacement before expiration. Rotation procedures must ensure new nodes use the right certificate, old nodes are updated or drained from traffic, and clients experience no unplanned authentication failures.

A general workflow:

1. Identify hostnames, listeners, node clusters, and backends dependent on the certificate.
2. Generate or request a new key per protection policy.
3. Issue the new certificate with appropriate SAN, EKU, Key Usage, and validity period.
4. Verify chain, names, algorithms, and certificate status.
5. Deploy the certificate into the keystore or protective device.
6. Update listener configuration and verify the new certificate is actually presented.
7. Shift traffic or roll out node-by-node to minimize disruption.
8. Monitor handshake errors, hostname mismatches, and expiration alerts.
9. Remove old certificates and old key permissions once complete.
10. Retain change records and verification evidence.

When running multiple nodes, avoid states where some nodes serve the new certificate while others still serve an expired certificate. Roll out in batches, probe each endpoint, and use health checks verifying the right certificate.

### Backend Key Rotation

When proxies verify backend certificates, changing backend CAs or keys can impact upstream trust stores. Plan trust-anchor transitions during CA replacement without retaining old CAs indefinitely. Parallel-acceptance windows must have bounded scope and expiration.

## 12. TLS Configuration and Failure Policies

Proxies and gateways must enforce consistent TLS policies by role:

- Enable only organization-approved TLS versions.
- Permit only cipher suites, signatures, and parameters meeting current policy.
- Disable obsolete protocols or mechanisms per deployment standards.
- Verify certificates and hostnames on every TLS client hop.
- Protect private keys and restrict usage rights.
- Check revocation status per policy.
- Set appropriate timeouts and handshake size limits.
- Monitor certificate errors, handshake failures, and configuration changes.
- Never automatically downgrade to plaintext or skip verification when upstreams fail.

### Fail-Closed and Operational Exceptions

If a proxy cannot verify a backend certificate, the safe default behavior is normally to deny the upstream connection. Do not fall back to HTTP merely to preserve availability. If the organization requires a fallback mechanism, it must be pre-designed, scope-limited, and risk-assessed.

Likewise, if a client-facing certificate expires or its key fails to load, the proxy should not serve an arbitrary certificate or disable validation. Alerts and rehearsed recovery procedures must be in place.

Every exception must have an approver, rationale, scope, expiration time, monitoring, and removal plan. Temporary exceptions must never silently become permanent configuration.

## 13. Multi-Tier Proxies and Trust Boundary Chains

A request may traverse a CDN, load balancer, API gateway, service mesh sidecar, and backend. Each TLS termination point introduces a new security boundary.

~~~text
Client
  |
  | TLS A: client verifies edge
  v
CDN / Edge Proxy
  |
  | TLS B: edge verifies load balancer
  v
Load Balancer
  |
  | mTLS C: gateway and load balancer verify each other
  v
API Gateway
  |
  | mTLS D: gateway and workload verify each other
  v
Backend Service
~~~

For each hop, document:

- Client and server of the TLS session.
- Server certificate and identity to verify.
- Whether client certificates are required.
- Accepted trust anchors and namespaces.
- Where data is decrypted.
- Which components can read and write content.
- How user or workload identities are propagated.
- Failure policies and certificate revocation handling.
- Operational owners and incident response procedures.

Avoid using one overly broad trust store or one shared client certificate across all hops if that allows services to accept out-of-scope peers. Per-workload and per-environment identities help bound impact if a key is exposed.

Also audit direct access paths to backends. If backends can be reached bypassing the gateway, authorization policies cannot rely solely on the outermost gateway.

## 14. Common Risks and Mitigations

| Risk | Consequence | Mitigation |
|---|---|---|
| TLS terminates at proxy while backend uses unintended plaintext | Data exposed or altered on downstream network | Use re-encryption or approved compensating controls |
| Proxy uses TLS but disables backend cert validation | Connects to rogue servers | Enable chain validation and hostname verification |
| Private key copied across too many nodes | Enlarges attack surface | Limit copies, use HSM/KMS, and enforce permissions |
| Client self-sends identity headers | Spoofs user or source address | Edge proxy strips/overwrites and generates trusted values |
| Backend trusts headers from any source | Bypasses gateway authentication | Trust only authenticated peers and valid assertions |
| Reusing certificates across multiple roles | Hard to bound privileges and blast radius | Separate certificates by service, environment, and role |
| SNI and Host mismatch | Selects wrong virtual host or misroutes | Verify consistency and reject invalid combinations |
| Logs contain tokens or sensitive bodies | Leaks data and credentials | Filter, mask, and restrict access and retention |
| Health checks skip verification | Hides backend trust or config errors | Verify peers in HTTPS health checks |
| Automatic fallback to plaintext on upstream error | Loses protection and creates downgrade | Fail closed; exceptions require approval |
| Stale certificate remains on one node | Inconsistent handshake failures | Roll out cluster-wide and verify every endpoint |
| Internal CA trusted too broadly | One CA can authenticate out-of-scope services | Scope trust stores by trust domain and role |
| Proxy compromised | Attacker reads data and may abuse keys | Hardening, least privilege, monitoring, and incident response |

## 15. Deployment Scenarios and Evaluations

### Scenario A: Load Balancer Terminates TLS, Backend Uses HTTP

A load balancer accepts HTTPS from clients, decrypts, and sends HTTP to application servers. Clients verify the load balancer certificate. If the backend network is shared with other workloads or crosses uncontrolled segments, data faces observation risk.

Evaluation: explicitly define this as a decryption boundary. If data is sensitive or the backend network is insufficiently trusted, deploy TLS to backends and verify upstream certificates. Do not treat co-location in the same data center as an automatic reason to drop encryption.

### Scenario B: Reverse Proxy Re-Encryption Without Checking Backend Name

A proxy establishes TLS to backend IP addresses without checking SANs. Another component could spoof the backend, or traffic could be routed to the wrong server.

Evaluation: configure the expected backend identity and enable hostname verification. Trust chain, purpose, and certificate status must also be checked. IP addresses used for routing do not replace server identity.

### Scenario C: Gateway Uses mTLS, Backend Trusts Self-Declared Headers

A gateway authenticates workloads via mTLS. However, the backend reads an X-Role header from the request and uses it to grant admin privileges.

Evaluation: mTLS only authenticates the gateway. The backend must strip client-supplied headers, accept only assertions generated by the gateway post-authentication, verify signature and audience, and map the principal to dedicated permissions.

### Scenario D: Proxy Cluster Has an Unrenewed Node

Some nodes have installed the new certificate while others still serve the expired old certificate. Clients succeed or fail depending on which node handles the connection.

Evaluation: audit all listeners and nodes, roll out in batches, verify presented certificates from every endpoint, and drain non-compliant nodes from the pool until updated.

### Scenario E: CDN Connects to Origin via TLS

A CDN terminates user-facing TLS and connects via TLS to the origin. If the CDN does not verify the origin certificate, an attacker can spoof the origin under manipulated routing or DNS conditions.

Evaluation: configure origin certificate and name verification; consider mTLS so the origin accepts connections only from authorized CDNs. Manage trust and keys for this hop separately from user-facing public certificates.

### Scenario F: TLS Passthrough Mistaken for Termination

Operations teams assume the load balancer inspects HTTP and injects headers, yet the appliance is running in passthrough mode. Headers are never injected and application-layer WAFs cannot inspect content.

Evaluation: verify L4/L7 mode, where the handshake actually terminates, and which component processes HTTP. Design policies around observed behavior rather than device names.

## 16. Secure Design and Deployment Workflow

Use the following sequence when introducing TLS termination into an architecture:

1. **Map connections.** Identify clients, proxies, gateways, load balancers, backends, and all TLS sessions.
2. **Select termination points.** Terminate TLS only at components that require payload inspection and can be properly hardened.
3. **Define peer identities.** Specify whom clients must verify, whom proxies must verify, and whether backends must verify clients.
4. **Design trust domains.** Separate CAs, trust stores, and profiles by role, environment, and partner.
5. **Provision and protect keys.** Use appropriate private keys, restrict permissions, and control storage locations.
6. **Configure external TLS.** Install certificates matching hostnames; check SAN, EKU, algorithms, and lifecycles.
7. **Configure upstream hops.** When using TLS, enable chain and hostname verification; when using mTLS, configure client verification at backends.
8. **Control plaintext data.** Protect memory, caches, logs, traces, WAF, and admin access.
9. **Normalize headers and identity.** Strip untrusted values and forward only assertions with clear provenance.
10. **Test failures.** Test wrong certificates, spoofed backends, mTLS failures, DNS errors, expired certificates, and fallbacks.
11. **Roll out in batches.** Monitor every node and endpoint and prepare safe rollback paths.
12. **Monitor and review.** Watch certificate expirations, handshake errors, trust store changes, and key-usage events.

Rollbacks must never revert the system to unverified configurations or unapproved plaintext transport. If a new version fails, reverting to a prior configuration must preserve mandatory authentication checks.

## 17. Testing TLS Termination at Proxies and Gateways

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Valid termination | Proxy presents cert with right name, chain, and purpose | Client verifies successfully |
| External wrong hostname | SAN mismatches hostname requested by client | Client rejects |
| Untrusted CA | Proxy cert chains to CA outside trust store | Client rejects |
| Expired cert | Listener certificate is past expiration | Handshake fails and alert triggers |
| Key-cert mismatch | Proxy uses non-matching private key | Fails to produce valid handshake proof |
| Passthrough | Proxy relays TLS unmodified | Client verifies origin cert; proxy cannot read HTTP |
| Valid re-encryption | Proxy verifies backend cert and hostname | Upstream session succeeds |
| Backend wrong CA | Backend presents cert outside trust store | Proxy rejects upstream |
| Backend wrong name | Backend SAN mismatches expected service name | Proxy rejects upstream |
| Backend revoked | Backend certificate status is revoked | Proxy rejects per policy |
| mTLS missing client cert | Backend requires client cert, proxy sends none | Backend rejects |
| mTLS wrong client | Proxy sends cert from disallowed CA or namespace | Backend rejects |
| Plaintext fallback | Upstream TLS fails and proxy tries HTTP | Test confirms no unapproved downgrade occurs |
| SNI/Host mismatch | SNI and Host point to different virtual hosts | Configured rejection or handling rule applies |
| Spoofed headers | Client sends fake X-Forwarded-For or X-Role | Edge proxy strips/overwrites; backend trusts only verified sources |
| Health check TLS | Health check connects via HTTPS to backend | Verifies certificate and identity per policy |
| Cert rotation | Update certificates across multi-node cluster | All nodes serve valid new certificate |
| Proxy key revocation | Key suspected exposed and certificate revoked | Key retired, certificate updated, errors monitored |
| Sensitive logging | Request contains tokens or personal data | Logs do not retain secrets beyond policy |
| Proxy loses CA/OCSP access | Cannot fetch fresh status data | Applies approved cache or fail policy; does not assume good |

Test both normal paths and failure paths. A system may pass happy-path handshakes yet still harbor flaws in health checks, standby nodes, secondary listeners, or rollback configurations. Each endpoint may serve different certificates; verify the entire cluster.

## 18. Operational Checklist

Before and after deployment, answer:

1. Where does TLS terminate and which components can read plaintext data?
2. Do clients verify the certificate of the exact endpoint the application intends to reach?
3. Does every upstream hop verify backend chains and hostnames?
4. Is mTLS used on hops requiring mutual workload authentication?
5. Which identity does the proxy's client certificate represent and what privileges does it hold?
6. How are private keys stored, distributed, used, and backed up?
7. Are trust stores over-scoped across environments or services?
8. Are SNI and Host handled consistently?
9. Do forwarded headers and identity assertions come from trusted origins?
10. Can logs, caches, traces, or memory expose sensitive data?
11. Do health checks verify TLS properly?
12. When backend TLS fails, is there any plaintext fallback path?
13. Have renewal and rotation workflows been verified across all nodes?
14. Are alerts configured for upcoming expirations, verification errors, and config changes?
15. Do incident response procedures exist for compromised private keys or proxies?
16. Can each session be traced to peer identity and enforced policy?
17. Are mismatched hostnames, wrong CAs, mTLS failures, and downgrades periodically tested?

## Conclusion

TLS termination at a proxy, load balancer, or gateway establishes a new TLS endpoint and a trust boundary at that component. Clients verify the proxy certificate; the proxy can decrypt and process data. If the proxy connects onward to a backend over TLS, that is a separate session and the proxy must verify the backend's certificate and identity. mTLS can authenticate the proxy to the backend, but does not by itself authenticate end users or grant business permissions.

Secure design requires explicitly defining where each session terminates, protecting private keys, constraining plaintext exposure, verifying certificates on both external and upstream hops, and reliably managing forwarded identities. Never skip backend verification or fall back to plaintext on error. Certificate rotation, health checks, logs, and all cluster nodes must adhere to the same policy. Ultimately, TLS protects the channel and authenticates peers; authorization must still decide what an authenticated peer is permitted to do.

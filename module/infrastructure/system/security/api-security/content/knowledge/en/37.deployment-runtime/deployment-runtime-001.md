# TLS Termination, mTLS, and Identity Forwarding

## 1. The Role of TLS in API Deployment

TLS protects the transport channel between two communicating endpoints. When configured properly, TLS provides:

- **Confidentiality:** third parties on the network path cannot easily read the data.
- **Integrity:** modifications to data in transit are detected.
- **Peer authentication:** the client verifies the server; with mutual TLS (mTLS), the server also verifies the client certificate.

In an API deployment, TLS can terminate at a CDN, load balancer, ingress controller, API gateway, service mesh sidecar, or directly inside the application. A TLS termination point is a trust boundary: that component sees plaintext after decryption and is responsible for protecting the data before forwarding it.

TLS does not decide which functions, objects, or tenants a user is allowed to access. HTTPS server authentication, mTLS workload authentication, OAuth/OIDC authentication, and authorization are distinct layers. A successful mTLS connection only proves that the peer possesses a certificate trusted under the configuration; the application must still enforce permissions and business policies.

## 2. Distinguishing TLS Termination, Passthrough, and Re-encryption

Three common topologies:

| Model | Connection flow | Characteristics and trade-offs |
|---|---|---|
| TLS termination at the edge | Client --TLS--> Gateway --HTTP--> Service | Gateway decrypts the request; the internal hop is plaintext and becomes a major trust boundary |
| TLS termination then re-encrypt | Client --TLS--> Gateway --TLS/mTLS--> Service | Gateway can read the request; the hop to the service remains encrypted and can authenticate the workload |
| TLS passthrough | Client --TLS through L4 proxy--> Application | Application terminates TLS itself; the proxy cannot read the HTTP payload to enforce L7 policies |

Some systems have multiple hops:

~~~text
Client
  |
  | TLS (server authentication, optional client mTLS)
  v
CDN / WAF
  |
  | TLS or mTLS
  v
API Gateway / Ingress
  |
  | mTLS with workload identity
  v
Service mesh sidecar
  |
  | mTLS
  v
Application service
~~~

A service mesh can terminate an mTLS connection at a sidecar and then establish a new mTLS connection to the destination sidecar. These are two separate TLS sessions, not a single end-to-end TLS session across all proxies.

### 2.1 TLS termination at the edge

The gateway holds the server certificate/private key, decrypts HTTP, and applies routing, WAF, authentication plugins, rate limiting, or request validation. If the gateway sends plaintext HTTP to the upstream, any component able to observe that network segment can read requests and responses.

Only use plaintext on an internal hop when the threat model, network isolation, host boundary, and data sensitivity explicitly allow it. A "private network" or "same VPC" does not automatically mean trusted; a compromised workload, packet capture, or misrouting can still expose data.

### 2.2 Re-encryption to upstream

The gateway terminates external TLS and then opens a new TLS connection to the upstream. With mTLS, the gateway verifies the upstream's server certificate and the upstream verifies the gateway's client certificate.

This is often the right choice when L7 inspection is needed at the gateway while still protecting data on the internal network and authenticating workloads at each hop.

### 2.3 TLS passthrough

An L4 proxy forwards the TLS stream without decrypting HTTP. The downstream application or ingress must own the certificate and enforce the TLS policy.

Passthrough preserves the TLS session between the client and the backend, but an intermediate gateway cannot read the HTTP path/body to enforce L7 authorization, schema validation, or WAF rules. Some proxies can still route based on SNI, but SNI does not replace host authentication and application authorization.

## 3. Choosing a Topology Based on Trust Boundaries

Before configuring, answer:

- Which components are allowed to see plaintext?
- Where are server certificate private keys stored and accessed?
- Are client certificates verified at the edge or at the application?
- Does the gateway need to read HTTP for routing, WAF, rate limiting, or schema validation?
- How many network hops exist from the edge to the application?
- Can the upstream be called directly outside the gateway?
- Which services are allowed to call which services?
- If the gateway is compromised, which workloads could an attacker impersonate?

There is no single topology that fits every system. A public API typically requires TLS at the edge; hops between the gateway and services should use TLS/mTLS when network boundaries or data sensitivity require it. An API that needs to preserve client certificates to the application can use passthrough or verify at the edge and forward the identity via a protected assertion.

## 4. TLS Server Configuration

A server certificate must:

- Be issued by a CA that clients are expected to trust.
- Have a SAN matching the hostname used by clients.
- Have key usage/extended key usage appropriate for a TLS server.
- Be within its validity period and have a valid certificate chain.
- Use a protected private key, restricting which users/processes can read it.

Clients must verify the certificate chain and hostname. Do not disable hostname verification or trust all certificates to "fix handshake errors." Do not rely on the legacy Common Name when SAN is the modern standard identifier for hostnames.

Deployment policies should:

- Prefer TLS 1.3; support TLS 1.2 when compatibility requires it and configure secure cipher suites.
- Disable SSLv3, TLS 1.0, and TLS 1.1.
- Use currently recommended certificate/key algorithms and key sizes.
- Manage SNI, ALPN, and HTTP/2 per listener.
- Redirect HTTP to HTTPS if an HTTP listener must exist.
- Enable HSTS for appropriate HTTPS domains; only use `includeSubDomains`/`preload` when all subdomains are ready.
- Never allow debug endpoints or admin interfaces to use weaker policies.

TLS policies must be checked across CDN, load balancer, gateway, and application; configuring one hop does not protect other listeners.

## 5. Certificate Identity: Verifying the Right Identity

Certificates can carry various fields, but authorization should rely on stable, managed identifiers:

- Server identity is typically verified via DNS SAN.
- Workload identity can use a URI SAN, such as a SPIFFE ID.
- Client certificate identity must be mapped to a registered principal/service account.
- CA chain, EKU, key usage, validity period, and issuer policy must all be checked.

Do not authorize by comparing an arbitrary DN/CN string or matching substrings such as `CN=admin`. Subject DNs can vary in format, order, or encoding; names may not be unique. Use SANs according to a defined profile, trusted issuers, and explicit identity mappings.

Example workload identity:

~~~text
spiffe://example.internal/ns/payments/sa/payment-api
~~~

The value above is only an example. The trust domain, namespace, and service account must match the system's identity registry.

## 6. mTLS from External Clients to the Edge

With client certificate authentication, the TLS handshake includes verifying both the server certificate and the client certificate:

1. The client connects to the API hostname.
2. The server presents its certificate and proves possession of the private key.
3. The server requests a client certificate if the listener has mTLS enabled.
4. The client sends its certificate chain and proves possession of the private key.
5. The edge verifies the chain, issuer/trust anchor, validity, EKU, SAN, and revocation policy.
6. The edge maps the certificate identity to a client principal.
7. After the handshake, the application/gateway continues checking permissions on the operation and resource.

mTLS is suitable for partner integrations, machine-to-machine APIs, device identities, or environments requiring certificate-based client authentication.

### 6.1 Trust store and CA

The trust store must contain only the exact CAs/intermediates authorized to issue client certificates for the API. Avoid trusting all public CAs if only a specific group of partners is allowed to connect; a certificate issued by a valid public CA does not mean the holder is authorized to call an internal API.

A private CA or dedicated issuing CA can be used for client workloads. Separating CAs by environment or trust domain reduces blast radius and clarifies issuance policies.

### 6.2 Validating client certificates

Do not merely check that the certificate has a valid chain. Verify:

- NotBefore/NotAfter.
- Certificate path and trust anchor.
- Extended Key Usage for client authentication.
- Appropriate Key Usage.
- SAN identity exists in the registry/allowlist.
- Issuer/CA is authorized for this API.
- Revocation according to system capabilities and policies.

Do not accept expired certificates, wrong SANs, or wrong EKUs just because the handshake can be configured permissively. A cryptographically valid certificate may still belong to a client that is not authorized to access a specific API.

## 7. mTLS Between Workloads/Services

In service-to-service communication, each workload should have its own identity. For example:

~~~text
order-service  --mTLS-->  payment-service
notification   --mTLS-->  order-service
admin-worker   --mTLS-->  audit-service
~~~

The receiving service verifies the caller's certificate and enforces service authorization:

- `order-service` is allowed to call payment authorize/capture per policy.
- `notification` is not allowed to call payment refund.
- `admin-worker` is only allowed to send audit events to the defined interface.

Do not issue a single shared certificate for the entire cluster if workload differentiation is needed. Do not apply "any certificate issued by the cluster CA can call any service." Trusting a CA answers who can be authenticated; authorization policies decide which identity can call which service/method.

With a service mesh, enable strict mTLS for protected workloads, declare service identities, and define authorization policies by namespace/service account. Inspect both traffic passing through the mesh and traffic that might bypass the sidecar.

## 8. Gateway Re-encryption and Upstream Verification

When the gateway opens a new TLS connection to the upstream, the gateway must verify the upstream's server certificate:

- Trust the right CA or trust bundle.
- Verify the SAN/hostname against the expected service name.
- Send the appropriate SNI.
- Never disable certificate verification.
- Never allow clients to control the upstream hostname or trust store.
- Authenticate the gateway to the upstream with a client certificate if using mTLS.

Example:

~~~text
External client
    | TLS: api.example.com
    v
API Gateway
    | TLS + client certificate: gateway identity
    v
order-service.internal
    | verify gateway certificate and identity
    v
Application
~~~

The gateway should not merely encrypt the internal hop while skipping server certificate verification. TLS to an impersonated server is still TLS, but it does not protect the intended destination.

## 9. How TLS Termination Changes Client Identity

If TLS terminates at the gateway, the upstream TLS session is a new session. The application sees the gateway's peer certificate, not the original external client's certificate.

This matters when the backend needs to know which client certificate was verified at the edge. There are three options:

1. **TLS passthrough:** the application verifies the original client certificate itself.
2. **Terminate mTLS at the edge and forward an identity assertion:** the gateway verifies the client certificate and sends the verified identity to the application over a trusted channel.
3. **Terminate mTLS at the edge and perform token exchange:** the gateway exchanges the external identity for an internal token scoped with an audience/scope for the receiving service.

Do not assume the upstream can read the original certificate from the new TLS session. Do not pass a raw certificate or DN in a header and let the application trust it without authenticating the source.

## 10. Secure Identity Forwarding

Identity forwarding passes principal information across a trust boundary. It should only occur after the gateway has verified the credential/certificate.

An internal assertion should contain at minimum:

- `iss`: the gateway/identity issuer trusted by the service.
- `sub`: the mapped client/workload principal.
- `aud`: the exact receiving service.
- `iat`, `exp`: issuance time and short expiry.
- `jti`: token identifier if replay control is needed.
- Claims required for authorization, without carrying the full profile.
- `cnf` or certificate binding if the threat model requires binding the token to a key.

The gateway signs the assertion with a managed key. The upstream verifies the signature, issuer, audience, expiration, allowed algorithm list, and key rotation. Tokens must only be used for the intended service/audience; do not use a single all-powerful assertion for every upstream.

If using token exchange, the internal token should have minimal scope and a short lifetime. Do not forward an external access token to another service if the audience is not intended for that service.

## 11. Forwarding Identity via Headers: Only When the Trust Boundary Is Locked Down

Some systems use internal headers such as:

~~~http
X-Authenticated-Client: partner-42
X-Client-Certificate-SAN: spiffe://partner.example/client/42
X-Principal-Type: service
~~~

These headers are only safe when all of the following conditions are met:

1. The edge strips any client-supplied headers with the same name.
2. The gateway generates the values itself from a verified certificate/token.
3. Gateway-to-upstream communication is protected by mTLS or an equivalent service identity mechanism.
4. The upstream only accepts requests from authorized gateway identities.
5. The upstream rejects assertion headers when requests arrive from any other source.
6. Header schema/length/characters are normalized and versioned if needed.
7. Headers are not used as the sole proof for object/tenant authorization.

If services can call one another directly, define which services are allowed to mint assertions and how to verify them. Do not trust `X-User-ID`, `X-Role`, `X-Tenant-ID`, or `X-Forwarded-Client-Cert` merely because a request arrives from a private network.

## 12. X-Forwarded-Client-Cert and Proxy Chains

Some proxies support headers like `X-Forwarded-Client-Cert` (XFCC) to pass certificate information observed at a previous hop. This is metadata forwarding, not a standalone authentication standard.

If used:

- Configure which proxies are allowed to append/forward/strip XFCC.
- The edge must strip XFCC sent by external clients.
- Only trust XFCC from authenticated proxy identities.
- Limit forwarded fields; avoid passing the entire certificate if the application only needs the SAN identity.
- Parse strictly according to the proxy's grammar; do not split strings arbitrarily.
- Do not use raw subject strings for authorization.
- Test behavior when there are multiple proxy hops and multiple certificates.

If the upstream only needs a principal ID, a signed assertion with a clear audience/expiry is usually easier to verify than passing certificate text via headers.

## 13. Distinguishing Network Peer, Client Certificate, and Application Principal

A request behind a proxy can carry three identities:

| Identity | Source | Meaning |
|---|---|---|
| Network peer | Socket/TLS connection | The workload or proxy connecting directly |
| TLS client identity | Certificate in the current TLS session | The peer possessing a certificate accepted by the verifier |
| Application principal | Verified token/session/assertion | The user, partner client, or service principal processed by the API |

When TLS terminates at the gateway and the gateway re-encrypts to the service, the socket peer and TLS client identity seen by the application are usually the gateway. The external client principal must be forwarded separately via a trusted assertion if the service needs it.

Do not use `X-Forwarded-For` as a substitute for identity. IP addresses can assist with audit/abuse detection, but they do not prove a principal. Likewise, do not treat a certificate identity as a user identity if the certificate represents a partner application or workload.

## 14. Combining mTLS with OAuth2/OIDC

mTLS and bearer tokens address different layers:

- mTLS authenticates the peer/channel and can bind credentials to a certificate.
- An OAuth2 access token represents the principal/client, audience, and scope.
- An OIDC ID token describes an authentication event for a client; do not default to using an ID token as an API access token.
- Application authorization decides which operations a principal can invoke and which objects it can access.

For example, a partner API might require both an mTLS certificate belonging to partner A and an OAuth2 token with audience `orders-api` and scope `orders:write`. The gateway validates both before routing the request. If the token contains a certificate confirmation claim, the verifier must confirm the token is actually bound to the corresponding certificate/key.

Do not merely require "having a certificate" and skip token scope checks; likewise, do not treat a valid bearer token as a reason to skip mTLS when policy requires workload identity.

## 15. Certificate Issuance, Rotation, and Revocation

Certificates have a lifecycle that should be automated:

1. The workload/client identity is verified before issuance.
2. The private key is generated and stored in a controlled location; prefer non-exportable keys if the platform supports them.
3. The CA issues a certificate with the right SAN/EKU profile.
4. The workload uses the certificate before expiry.
5. An agent/sidecar or deployment controller renews it automatically.
6. An overlap window exists between the old and new certificates to prevent downtime.
7. The old certificate is retired and revoked when necessary.

Rotation design:

- Use a certificate lifetime aligned with automated renewal capabilities.
- Monitor expiry days or hours in advance depending on lifetime.
- Support CA bundle overlap when changing issuers.
- Avoid reloading certificates by restarting the entire service if safe hot reload is available.
- Verify that every replica has received the new certificate.
- Remove old private keys/certificates from mounts/caches when no longer needed.

Revocation can rely on CRL, OCSP, or policy/short-lived certificates depending on infrastructure. Do not assume all TLS stacks check revocation identically. Test caching, stapling, network failures, and propagation times. For short-lived workload certificates, reducing lifetimes and automating re-issuance can be practical, but it does not replace a revocation process when an identity is compromised.

## 16. Private Key Storage and Certificate Deployment

Never commit private keys, keystore passwords, or CA private keys to source repositories, Docker images, or public Helm values.

Prefer:

- Secret managers, KMS/HSM, or workload identity to provision certificates/keys.
- Mounting files with minimal permissions for the process that needs them.
- Separating server keys, client keys, and CA signing keys.
- Separating dev/staging/production trust domains.
- Never mounting CA private keys into application runtimes.
- Never exposing private keys via logs, environment dumps, or diagnostic endpoints.
- Restricting read access to keystores and backups.

If using PKCS#12/JKS, protect both the file and the password. Passwords in environment variables can still leak via process inspection, crash dumps, or diagnostics; use secret injection appropriate to the runtime and restrict permissions.

## 17. Example mTLS Configuration in Java/Spring Boot

Example server configuration requiring a client certificate:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/api-server.p12
    key-store-type: PKCS12
    key-store-password: <injected-keystore-password>
    trust-store: file:/run/secrets/client-ca-trust.p12
    trust-store-type: PKCS12
    trust-store-password: <injected-truststore-password>
    client-auth: need
~~~

`client-auth: need` requires a client certificate for connections to this listener; `want` requests one optionally while allowing the connection to proceed if the client does not send a certificate. Syntax/properties depend on the Spring Boot version and embedded server; check the documentation for the exact version before applying.

The two password values in the example are placeholders. At runtime they must be injected from a secret manager or protected secret mount/property source; never commit real passwords into YAML, images, or repositories.

If only a subset of endpoints requires mTLS, avoid enabling `need` on a shared listener without considering other clients. Separate listeners/hosts, use gateway policies, or configure the server appropriately to avoid unintentionally forcing every client to present a certificate.

### 17.1 Certificate verification does not replace authorization

After the TLS stack verifies the client certificate, the application must still map the certificate identity to a principal and check permissions:

~~~java
String clientIdentity = extractVerifiedSan(request);

PartnerPrincipal principal = partnerRegistry
    .findActiveByCertificateIdentity(clientIdentity)
    .orElseThrow(AuthenticationException::new);

authorization.require(principal, "orders:write");
orderService.createOrder(principal, command);
~~~

This is pseudocode. `extractVerifiedSan` must only extract the certificate from the TLS session verified by the container, not pull a DN/SAN from request headers. How peer certificates are accessed depends on the servlet container, reverse proxy, and how TLS termination is deployed.

If TLS terminates at the gateway, the application does not have the original certificate on the request socket. In that case, use a signed assertion or token exchange as described in the identity forwarding section; do not call `getPeerCertificates()` and assume it is the external client.

## 18. Example Gateway-to-Upstream mTLS

Conceptual configuration flow:

~~~text
listener:
  public_host: api.example.com
  tls_certificate: edge-server-cert
  require_client_certificate: true
  client_trust_bundle: partner-client-ca

upstream:
  service: order-service.internal
  tls: true
  sni: order-service.internal
  verify_server_certificate: true
  trusted_server_ca: internal-workload-ca
  client_certificate: gateway-workload-cert
~~~

This is an illustrative model, not the syntax of a specific gateway. Verify:

- The listener uses the right server certificate.
- The client CA only trusts authorized partners/workloads.
- The gateway verifies the upstream's SAN.
- The upstream verifies the gateway's certificate.
- The gateway strips client-supplied identity headers before generating an assertion.
- The upstream has no direct access path from untrusted sources.

Never set `insecureSkipVerify`, `verify=false`, or trust-all certificates in production to work around CA/SAN errors. Fix the trust bundle, hostname/SNI, or certificate issuance.

## 19. Health Checks, Admin Endpoints, and TLS Policy

Health probes may use a separate listener or separate credentials. Do not create a plaintext HTTP listener reachable from a broad network just so a load balancer can perform health checks.

Separate:

- Liveness: the process is still running.
- Readiness: the instance can receive traffic.
- Startup: the application has finished starting.
- Admin/management: operational endpoints with dedicated authentication/network restrictions.

If a probe does not support mTLS, restrict the network source, path, and response; do not return version, environment, secrets, or topology. Do not use health endpoints as a way to bypass TLS for business APIs.

## 20. Observing and Alerting on TLS/mTLS

Monitor:

- TLS handshake successes/failures by listener and client category.
- Expiring certificates, renewal failures, and CA trust mismatches.
- Invalid client certificates, wrong issuer/SAN/EKU.
- Upstream TLS verification failures and SNI/hostname mismatches.
- mTLS policy downgrades or plaintext upstream traffic.
- Newly appearing service identities or callers invoking services outside the allowlist.
- Identity assertion signature/audience/expiry failures.
- Authentication successes followed by authorization denials by principal/operation.

Logs should record certificate fingerprint or normalized identity when needed for investigation, issuer, validity state, listener, peer workload, and request ID. Do not log private keys, PEM secrets, tokens, or full certificates unnecessarily; certificates may contain personal or partner identifying information.

Metric labels should have bounded cardinality. Do not use raw certificate serials, user IDs, or arbitrary full SANs as unbounded labels; store details in access-controlled audit records.

## 21. Testing TLS Termination and mTLS

Test through the actual deployment topology, not just unit tests of TLS configuration:

| Test | Scenario | Expected outcome |
|---|---|---|
| Server certificate | Client calls the right hostname | Chain and SAN are verified |
| Hostname mismatch | Certificate does not match hostname | Client rejects connection |
| Expired server cert | Server cert is expired | Handshake is rejected |
| Missing client cert | Listener requires mTLS but client sends none | Handshake is rejected |
| Untrusted client CA | Client cert issued by a CA outside trust bundle | Rejected |
| Wrong SAN/EKU | Certificate does not match client profile | Rejected |
| Expired client cert | Client cert is expired | Rejected |
| Valid cert, wrong permission | Valid partner calls a function outside scope | TLS succeeds, application returns deny |
| Gateway-to-service mTLS | Gateway calls upstream | Upstream verifies the gateway identity |
| Upstream impersonation | Upstream certificate has wrong SAN/CA | Gateway rejects connection |
| TLS downgrade | Client forces legacy protocol/cipher | Listener rejects per policy |
| Plaintext bypass | Calling upstream over HTTP or unexpected port | Blocked by network/policy |
| Identity header spoofing | Client sends `X-Authenticated-Client`/`XFCC` | Edge strips and mints a fresh assertion |
| Direct upstream | Caller outside gateway connects to service | Blocked by network/service identity policy |
| Assertion tampering | Modifying `sub`/`aud`/`exp`/signature | Upstream rejects |
| Audience mismatch | Token intended for a different service | Upstream rejects |
| Certificate rotation | Rotating cert within overlap window | Traffic continues and new cert is used |
| Revocation | Revoking a compromised certificate | New connections blocked within policy window |
| Proxy chain | Multiple hops adding identity metadata | Upstream only trusts authenticated hops |
| Health/admin path | Calling probe and management listeners | Does not open a bypass around API security |

### 21.1 Verifying plaintext data

In a test environment, verify that the network path between the gateway and upstream does not transmit plaintext HTTP if policy requires re-encryption. Use authorized packet capture/test proxies or inspect listener/connection metadata. Do not infer that "TLS enabled at the edge" means every hop is encrypted.

### 21.2 Testing certificate rotation

Simulate:

- Both old and new certs trusted during the overlap window.
- One replica not yet reloading the cert.
- A new CA bundle not yet rolled out to all services.
- An old cert revoked while connection pools still hold existing connections.
- The renewal agent losing access to the secret manager.

Confirm alerts fire before certificate expiry and that rollback/renewal does not downgrade TLS verification.

## 22. Runbook for Handshake and Identity Incidents

When TLS/mTLS fails:

1. Identify the client, listener, route, hop, and failure timestamp.
2. Inspect the certificate chain, SAN, EKU, validity, and issuer.
3. Determine whether the TLS session terminates at the CDN, gateway, mesh, or application.
4. Check trust bundles and certificate rotation state across all replicas.
5. Check upstream SNI/hostname verification.
6. Verify that the client certificate identity maps to the right principal.
7. Check signed assertion issuer/audience/expiry/key ID if identity is forwarded.
8. Check clock skew, connection pools, and certificate/revocation caches.
9. Restore the proper trust/certificate; never disable verification just to get traffic flowing again.
10. Review logs/audit records to determine whether requests were rejected or reached the application.

If a private key or CA signing key is exposed, treat it as a credential compromise: isolate the issuer/workload, issue new keys/certificates, revoke old certificates, update trust bundles, review access logs, and rotate assertion signing keys if related.

## 23. Common Design Mistakes

1. **TLS only at the edge:** gateway-to-service hop sends plaintext over an uncontrolled network.
2. **Re-encrypting without verifying upstream:** encrypted connection goes to the wrong server.
3. **Trusting every certificate from a broad CA:** unrelated workloads can call the service.
4. **Using DN/CN substrings for authorization:** unstable identity mapping prone to collisions.
5. **Treating mTLS as business authorization:** a valid certificate is allowed to call every function.
6. **Forwarding raw identity headers:** clients can spoof principals or tenants.
7. **Trusting XFCC from any proxy:** client-supplied metadata is treated as a verified certificate.
8. **Forgetting direct upstream paths:** attackers bypass the gateway and identity stripping.
9. **Using a shared client certificate:** audits cannot identify the originating workload.
10. **Disabling hostname verification:** TLS no longer verifies the right destination.
11. **Unexpected certificate expiration:** lacking renewal automation/alerts.
12. **No overlap during CA rotation:** deployment breaks all connections.
13. **Enabling mTLS `need` on a shared listener:** clients without valid certs are unexpectedly impacted.
14. **Logging private keys/certificates/tokens:** telemetry becomes a credential leak vector.
15. **Testing only the handshake:** failing to test authorization, identity forwarding, and side effects.

## 24. Process for Designing TLS and Identity Forwarding

For each API deployment:

1. Diagram the topology of clients, CDN/WAF, gateway, ingress, mesh, and services.
2. Mark where TLS terminates and where plaintext may appear.
3. Choose termination, passthrough, or re-encryption based on trust boundaries.
4. Define server certificates, client CAs, workload identities, and owners.
5. Configure TLS versions, ciphers, SANs, SNI, ALPN, and hostname verification.
6. Enable mTLS on hops requiring workload/client authentication.
7. Map certificate SAN/issuer to stable principals; do not authorize by arbitrary DN.
8. If TLS terminates before the application, design signed identity assertions or token exchange.
9. Strip client-supplied identity/forwarding headers; only trust assertions from authenticated gateways.
10. Restrict the audience, scope, and lifetime of identity assertions.
11. Block direct upstream paths or authenticate callers at the service.
12. Manage private keys, certificate issuance, rotation, and revocation.
13. Set up separate health/admin listeners and monitoring.
14. Test handshakes, upstream verification, spoofing, authorization, rotation, and bypasses.
15. Review topology and trust bundles whenever adding proxies, services, or environments.

## 25. Review Checklist

- [ ] All TLS hops and termination points are diagrammed.
- [ ] Every plaintext segment lies within an approved trust boundary.
- [ ] Gateway-to-upstream uses TLS/mTLS when required by the threat model.
- [ ] Clients verify the server chain and SAN/hostname.
- [ ] The gateway verifies the upstream chain, SAN, and SNI; no trust-all configuration.
- [ ] TLS 1.0/1.1 and weak protocols/ciphers are disabled.
- [ ] Client mTLS and workload mTLS are clearly distinguished.
- [ ] Trust stores contain only the CAs needed for the listener/service.
- [ ] Client certificates are checked for chain, validity, EKU, SAN, and revocation policy.
- [ ] Certificate identity maps to a principal registry; no DN/CN substring matching.
- [ ] mTLS authentication does not replace function/object/tenant authorization.
- [ ] Identity forwarding strips client-supplied headers and mints assertions from verified identity.
- [ ] Signed assertions include issuer, audience, expiry, signature, and key rotation.
- [ ] Upstreams only trust authenticated gateway/service identities; direct access is controlled.
- [ ] XFCC/Forwarded metadata is only trusted from authenticated proxy chains.
- [ ] Private keys and trust bundles are stored, mounted, and permissioned securely.
- [ ] Certificates have automation for issuance, renewal, overlap, and revocation.
- [ ] Health/admin endpoints do not create TLS/authentication bypass paths.
- [ ] Metrics/alerts cover expiry, handshakes, trust mismatches, and identity drift.
- [ ] End-to-end tests cover TLS, mTLS, spoofing, audience, rotation, and plaintext bypass.

TLS termination determines where data is decrypted; mTLS authenticates peers on each connection; identity forwarding carries verified principals across trust boundaries. When these three parts are designed consistently, services know exactly which workload is connecting, which external client was authenticated at the edge, and which business permissions must still be enforced at the application.

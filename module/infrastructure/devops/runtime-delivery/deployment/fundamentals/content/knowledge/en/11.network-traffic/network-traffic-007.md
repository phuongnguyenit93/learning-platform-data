# TLS, Certificates, Hostnames, and Compatibility During Endpoint Cutovers

When shifting traffic to a new endpoint, deployment teams often focus on DNS, IP addresses, ports, and basic reachability. However, a successful TCP connection does not prove that applications can communicate securely with the new destination. If the hostname does not match the certificate, the certificate chain is untrusted, SNI is misconfigured, or both sides lack a common TLS version, the TLS handshake fails before any business request is processed.

TLS protects data in transit with encryption and integrity checks while authenticating server identity via certificates. Thus, changing a traffic destination can entail changes to hostnames, certificates, trust stores, TLS policies, and mutual authentication settings.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, teams must treat TLS and certificates as part of the connection contract between client and destination. Before cutting over endpoints, verify hostnames, trust chains, certificate validity, SNI, protocols, and authentication requirements directly from the runtime environment. This prevents scenarios where a new endpoint is network-reachable yet rejected by production applications.

## 1. How Does TLS Protect Connections?

TLS (Transport Layer Security) is a protocol securing data exchanged between two endpoints. In a typical HTTPS connection, client and server complete a TLS handshake before exchanging encrypted HTTP traffic.

TLS provides three core properties:

- **Confidentiality:** data is encrypted so intermediaries cannot read contents without session keys.
- **Integrity:** tampering with data in transit can be detected.
- **Authentication:** the client verifies the server's identity using certificates and a trusted CA chain.

In standard TLS, the server presents a certificate for the client to verify. With mutual TLS (mTLS), the client also presents a certificate so the server verifies the client's identity.

### Main Steps of a TLS Handshake

At a high level, a TLS handshake typically proceeds as follows:

1. The client sends connection-initiation details, including supported TLS versions, cipher suites, and extensions such as SNI.
2. The server selects compatible parameters and sends its certificate.
3. The client verifies the signature, CA chain, validity period, and hostname identity in the certificate.
4. Both sides establish session secrets and finish handshake authentication.
5. Once the handshake succeeds, application data flows over the encrypted channel.

TLS 1.2 and TLS 1.3 differ in handshake details and supported algorithms. Teams do not implement handshakes manually, but must ensure TLS libraries, runtimes, and servers share compatible configurations.

Any failure during certificate verification or protocol negotiation breaks the connection even if DNS resolves properly and the TCP port is open.

## 2. Digital Certificates and Trust Chains

Server certificates typically use the X.509 format. A certificate binds an identity, such as a DNS name, to a public key and is signed by a CA (Certificate Authority).

Common fields inside a certificate:

- Subject and Subject Alternative Name (SAN).
- Public key and key algorithm.
- Issuer (the CA that signed the certificate).
- Validity start and expiration timestamps.
- Key Usage and Extended Key Usage.
- Digital signature of the issuer.

### Certificate Chain

A server certificate is typically verified through a chain:

1. Server certificate (leaf certificate).
2. One or more intermediate CA certificates.
3. Root CA already present in the client's trust store.

The server generally must send its leaf certificate along with any required intermediate certificates. The client uses its trust store to locate a valid signature path up to a trusted root CA.

If the server omits a needed intermediate certificate, some clients fail to build the trust chain even if the leaf was issued by a valid CA, yielding errors such as `unable to get local issuer certificate` or `certificate chain incomplete`.

Never instruct users to skip certificate verification to bypass chain errors. Install the proper intermediate certificates on the server or update trust stores according to policy.

### Trust Store

A trust store is the collection of CAs or certificates trusted by a client. It may come from the operating system, runtime, container image, Java truststore, application library, or custom configuration.

Two applications on the same host can use different trust stores. A connection succeeding on a developer laptop does not guarantee a production container trusts the same CA. When using a private CA, distribute its CA certificate to the exact runtimes or workloads requiring verification.

Place only the CA's public certificate in trust stores; never distribute the CA's private key. Signing private keys must remain protected inside an appropriate key management system.

## 3. Hostname Verification and Subject Alternative Name

Clients must confirm the certificate was issued for the exact hostname they intend to reach. A valid signature and trusted CA chain are not enough if the names in the certificate do not match the destination.

Modern DNS names are checked primarily against the **Subject Alternative Name (SAN)** field. For example, if a client connects to:

~~~text
api.example.com
~~~

the certificate needs a matching DNS SAN:

~~~text
DNS:api.example.com
~~~

If an application connects via raw IP address, the certificate needs a corresponding IP SAN. A DNS SAN holding an IP-like string does not substitute for an IP SAN.

### Wildcard Certificates

A wildcard certificate such as:

~~~text
DNS:*.example.com
~~~

typically matches one subdomain label, such as `api.example.com` or `auth.example.com`. It does not match `api.internal.example.com` because that name adds another level. Wildcards also do not replace explicitly tracking which hostnames need protection.

### Common Name and SAN

Legacy systems might inspect Common Name (CN), but modern hostname verification relies on SAN. When issuing or renewing certificates, include every DNS name or IP address clients actually connect with in the SAN list.

If clients connect using an alias, `CNAME`, or internal name, the certificate must cover the hostname the client validates against. Having a DNS alias point to a host with a certificate for another name does not automatically make the two names compatible.

## 4. SNI, Hostname, and HTTP `Host` Are Three Distinct Values

When multiple websites or services share one IP address and TLS port, the server must know which name the client intends to reach so it can pick the matching certificate. The client sends **Server Name Indication (SNI)** in the TLS `ClientHello`.

Three frequently confused values:

- **Destination address:** the IP or network address to which the client opens the TCP connection.
- **SNI:** the hostname sent during the TLS handshake so the server selects the matching virtual host and certificate.
- **HTTP `Host` or `:authority`:** the hostname inside the HTTP request after the TLS handshake completes.

For example, a client connects to a load balancer's IP while sending SNI `api.example.com`. The load balancer selects the certificate containing SAN `api.example.com` and then routes the request to the backend.

If a client connects to a new IP without sending SNI—or sends an old hostname—the server may return a default certificate or another virtual host's certificate. TCP succeeds, yet hostname verification fails.

The HTTP `Host` header cannot fix a certificate error occurring during the TLS handshake because HTTP headers are transmitted only after TLS finishes. Always verify SNI and hostname verification at the TLS layer.

## 5. TLS Versions, Cipher Suites, and ALPN

Client and server must share at least one compatible security parameter set. Relevant factors include:

- TLS versions enabled on client and server.
- Supported cipher suites and signature algorithms.
- Certificate key type and key size.
- Elliptic curve or key-exchange group policies.
- Application-Layer Protocol Negotiation (ALPN), such as `HTTP/1.1` or `HTTP/2`.

If a new destination permits only TLS 1.3 while an older client supports only TLS 1.2, handshakes fail. Conversely, enabling outdated protocols solely for unsupported legacy clients weakens security posture.

Do not enable weak TLS versions or deprecated ciphers just to let an old client connect. Identify which clients still require support, upgrade their runtimes or libraries, and standardize on a secure TLS policy.

ALPN also affects compatibility. For instance, a new proxy may advertise `HTTP/2` while a backend or client expects different settings. TLS handshakes may succeed while the negotiated application protocol misbehaves. When switching destinations, verify post-TLS protocol behavior as well as handshake success.

## 6. Mutual TLS (mTLS)

In standard TLS, clients verify the server's certificate. With mTLS, the server requires clients to present certificates to authenticate client identities.

mTLS is commonly used between:

- Internal microservices.
- Workloads and service meshes.
- Enterprise clients and API gateways.
- Agents, workers, or devices connecting to a management plane.

When moving destinations, verify both directions:

- Does the client trust the new server's certificate chain?
- Does the new server trust the CA that issued existing client certificates?
- Are client certificates unexpired and scoped with proper key usages?
- Do SANs or identities in client certificates satisfy the new server's policy?
- Is certificate identity mapped to a service account, role, or workload identity?

A new destination might use a different private CA. Clients must then trust the new server CA, while the new server must trust the client CA if mTLS is enforced. Updating server certificates while forgetting the client CA trust bundle breaks bidirectional connections.

Do not share one client certificate across all workloads when policies call for distinct identities. Manage client certificate lifecycles, issuance permissions, renewal, and revocation properly.

## 7. TLS Termination and Where Certificates Must Be Installed

TLS can terminate at various points along the request path:

- Load balancer or ingress.
- API gateway or reverse proxy.
- Service mesh sidecar.
- Application web server.
- The application itself or database listener.

For example, a client establishes TLS to a load balancer, which decrypts the request and forwards plain HTTP to the backend. In another design, the load balancer opens a second TLS connection to the backend, creating two distinct TLS legs.

Map where TLS terminates, because certificates and hostnames to validate depend on each leg.

### TLS Termination at Load Balancer

The client verifies the load balancer's certificate. The backend may receive internal HTTP or a separate TLS connection. If the backend uses TLS, the load balancer must validate the backend certificate against the expected hostname or policy.

### TLS Passthrough

The proxy forwards the encrypted TLS stream without decrypting it. The final destination performs the handshake and needs a certificate matching the client's SNI. The proxy still needs SNI-based routing rules if it routes by name.

### TLS Re-Encryption

The proxy decrypts the client-facing connection and opens a new TLS connection to the backend. These two legs can have different hostnames, certificate chains, trust stores, and TLS policies. A client validating the frontend certificate does not prove the proxy trusts the backend certificate.

Before switching destinations, map every TLS leg and define who issues, installs, renews, and verifies certificates on each leg.

## 8. What Changes When Moving Destinations?

A destination change can mean a new hostname, new IP, new load balancer, new ingress, new API gateway, new database endpoint, or a cluster in another region.

Such a change can affect:

- DNS records and DNS cache lifetimes.
- Hostnames clients connect to.
- SNI sent in the TLS handshake.
- Server certificate SANs.
- Certificate chains and CA trust.
- TLS versions, cipher suites, and ALPN.
- mTLS requirements and mutual trust bundles.
- TLS termination points and backend routing.
- Firewalls, egress policies, and proxies.
- Connection pools or long-lived connections still bound to the old destination.

Distinguish public hostnames from internal hostnames. For example, users connect to `api.example.com`, while the load balancer calls `payments-api.service.internal`. If the backend leg uses TLS, the proxy must validate the certificate against the hostname used for that leg. A valid frontend certificate does not guarantee a valid backend certificate.

### `CNAME` Does Not Replace Hostname Verification

Suppose `api.example.com` is a `CNAME` pointing to `lb-new.provider.example.net`. Clients still connect using `api.example.com`, so hostname verification expects a certificate covering `api.example.com`. The final DNS target does not alter the hostname clients verify.

If an application is reconfigured to call `lb-new.provider.example.net` directly, the verified hostname changes and the certificate must match that new name. Updating DNS and changing an application URL are two different operations.

## 9. Preparing Certificates for a New Destination

Before shifting traffic, validate the new destination's certificate from the exact vantage point of production clients.

Certificate checklist:

1. Certificate is issued for the exact hostname or IP clients verify.
2. SAN contains all required names, including aliases if clients connect via aliases.
3. Certificate is within its validity window.
4. Server sends all required intermediate certificates.
5. Signature chain terminates at a CA trusted by client runtimes.
6. Key Usage and Extended Key Usage match server or client roles.
7. Matching private key is installed at the TLS termination point and protected.
8. TLS versions and cipher suites match supported clients.
9. If using mTLS, both sides trust each other's CAs and client identities.
10. Renewal automation and expiration alerts are confirmed.

Check system clocks on both clients and servers. Clock skew can cause valid certificates to fail as not-yet-valid or expired despite seemingly accurate dates.

### Testing from the Deployment Environment

Use OpenSSL to inspect the server certificate, chain, and hostname verification results. Example:

~~~bash
openssl s_client \
  -connect api-new.example.com:443 \
  -servername api-new.example.com \
  -verify_hostname api-new.example.com \
  -showcerts \
  -verify_return_error
~~~

Flags may vary slightly by OpenSSL version. Run this from an environment sharing the production workload's network path and trust store; passing on a laptop does not replace verifying from the target container or cluster.

To inspect a certificate file:

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Use `curl` to verify HTTPS connectivity and inspect handshake details:

~~~bash
curl --verbose https://api-new.example.com/health
~~~

Never pass flags that skip verification such as `--insecure` to make a test pass. When testing a private CA, supply the appropriate CA bundle per policy rather than disabling identity checks.

## 10. Migrating Endpoints Without Breaking TLS

Safe endpoint migrations coordinate DNS, certificates, routing, and client configs. A typical sequence:

### Phase 1: Prepare New Destination

- Issue certificates with SANs matching expected hostnames.
- Install the certificate chain and private key at the TLS termination point.
- Configure SNI routing, listeners, TLS versions, and ALPN.
- Stage CA trust bundles for private CAs or mTLS.
- Verify backends, firewalls, DNS, and capacity.

### Phase 2: Compatibility Testing

- Test handshakes and hostname verification across representative client types.
- Verify trust stores inside containers, runtimes, or workloads.
- Test bidirectional mTLS if enabled.
- Run smoke tests and non-destructive business checks.
- Validate certificates across the entire proxy-to-backend chain.

### Phase 3: Partial Traffic Shift

- Use canary, weighted routing, or a test client cohort.
- Preserve hostnames where architecture allows to avoid updating SANs across every client.
- Monitor handshake errors, certificate validation errors, TLS alerts, and request success rates.
- Confirm new connections actually reach the new destination.

### Phase 4: Expansion and Completion

- Ramp traffic incrementally as metrics pass thresholds.
- Monitor legacy clients, new clients, and long-lived connections.
- Confirm no consumers remain dependent on the old destination.
- Only then revoke old certificates, CA trusts, or infrastructure per plan.

~~~mermaid
flowchart TD
    A["Identify new hostname and destination"] --> B["Issue and install certificate"]
    B --> C["Configure SNI, TLS, and trust"]
    C --> D["Test chain, SAN, and handshake from clients"]
    D --> E{"Compatible?"}
    E -->|No| F["Fix certificate, trust, or TLS policy"]
    F --> D
    E -->|Yes| G["Open canary traffic"]
    G --> H["Monitor TLS errors and request metrics"]
    H --> I{"Thresholds met?"}
    I -->|No| J["Halt cutover and revert to stable target"]
    I -->|Yes| K["Gradually increase traffic"]
    K --> L["Confirm all clients migrated"]
    L --> M["Retire old destination per plan"]
~~~

When keeping the same hostname and swapping only the backing IP behind DNS or a load balancer, clients continue verifying the same SAN and SNI. Still, the new destination must present a valid certificate for that hostname. This approach minimizes client-side changes.

## 11. DNS, TTL, and Open Connections

Changing DNS does not make every client immediately connect to the new IP. Resolvers, runtimes, and libraries cache lookups per TTL or internal cache policies, and connection pools hold active TCP/TLS sessions longer than DNS TTLs.

When moving destinations, account for:

- DNS record TTL before and during migration.
- OS, runtime, and library DNS caches.
- Connection pools and keep-alives.
- Active HTTP/2 connections or WebSockets.
- Client retry and reconnect behavior.
- Connection drain durations toward the old target.

One client may continue using an existing TLS connection to the old server after DNS updates, while new clients reach the new server. Keep both destinations compatible throughout the overlap window.

If changing a hostname in app configuration, check whether connection pools recreate connections. Editing a URL in a config file does not automatically migrate existing TLS connections to the new destination.

## 12. Certificate Renewal and Rotation

Certificates expire. Renewals must happen ahead of expiration and ensure clients trust the new issuer.

A standard rotation flow:

1. Issue the new certificate with matching SANs and usages.
2. Verify chain, hostname, validity period, and private key.
3. Install the new certificate at the TLS termination point.
4. If changing CAs, distribute the new trust bundle to clients before swapping the server certificate.
5. Switch the server to the new certificate via reload or rolling update.
6. Verify handshakes across client groups.
7. Monitor verification errors and remaining validity.
8. Remove the old CA or certificate only once no clients rely on it.

Switching servers to a new CA before client trust stores update causes clients to reject connections. Removing an old CA from clients before all servers rotate causes clients to reject servers still presenting old certificates.

With private CAs, plan trust-bundle distribution and CA rotation separately. Avoid bundling root CA rotation, hostname changes, endpoint changes, and TLS policy changes into one step unless necessary, as isolating handshake failures becomes much harder.

## 13. Certificate Pinning and Compatibility Limits

Some clients use certificate pinning or public-key pinning: accepting only pre-configured certificates or public keys. Pinning mitigates certain CA-compromise risks, but complicates certificate changes.

Before migrating destinations or renewing certificates, check:

- Whether pins target the leaf certificate, public key, or CA.
- Whether the new certificate retains the same public key or uses a new key.
- Whether a valid backup pin exists.
- Whether clients have a safe pin-update mechanism.
- Whether client updates can roll out before server certificates swap.

If a client pins an old leaf certificate, the new certificate will be rejected even when signed by a valid CA with a matching hostname. Never disable pinning arbitrarily; follow proper pin-update and client-release procedures.

## 14. Common TLS Errors During Destination Cutovers

| Symptom | Likely cause | What to check |
|---|---|---|
| Certificate name mismatch | SAN omits the hostname used by the client | Inspect URL, SNI, and SAN |
| Unknown CA or `unable to get local issuer` | Missing intermediate or CA absent from trust store | Check server-sent chain and client trust bundle |
| Certificate expired / not yet valid | Expired certificate or clock skew | Check validity dates and system clocks |
| TLS handshake failure | No shared TLS version/cipher or handshake misconfig | Compare TLS policy, ciphers, key types, and runtime |
| Server returns default certificate | Missing/wrong SNI; misconfigured virtual host routing | Inspect `ClientHello` SNI and listener config |
| mTLS bad certificate | Invalid client cert or server distrusts client issuer | Check client chain, EKU, expiry, and server trust |
| Works on laptop, fails in Pod | Differing trust stores, DNS, proxies, or runtimes | Test from production container and network path |
| Subset of requests still hits old target | Unrefreshed DNS cache or connection pool | Inspect resolvers, keep-alives, and connection draining |
| TLS succeeds but HTTP/2 fails | Incompatible ALPN or proxy/backend settings | Check protocol negotiation and routes |
| Pinned client rejects new certificate | Unupdated pin | Review pin policy and client release plan |

Diagnose TLS failures layer by layer. Start with DNS and TCP, then inspect the TLS handshake, certificate chain, hostname, mTLS, and finally the application protocol. This prevents mistaking routing or HTTP issues for certificate verification errors.

## 15. Never Disable TLS Verification to Fix Outages

During cutovers, a dangerous shortcut is disabling certificate verification or hostname verification just to keep requests flowing. Doing so strips away server identity verification, opening connections to misdirection or interception.

Avoid these practices in production:

- Disabling certificate or hostname verification.
- Trusting any certificate regardless of issuer.
- Adding unvetted leaf certificates to trust stores as a quick fix.
- Sharing private keys across environments without strong controls and justification.
- Ignoring expiration warnings or SAN mismatches.
- Downgrading TLS policies to weak versions merely to appease outdated clients.

The proper fix is correcting certificates, chains, SANs, trust stores, SNI, or TLS policies to match actual requirements. If reverting to the old destination to restore service, use the previously verified endpoint and certificate.

## 16. Pre-Cutover TLS Checklist

Before modifying endpoints, verify:

- Have the exact hostnames clients use been identified?
- Does the new destination hold a certificate with matching SANs?
- If connecting by raw IP, does the certificate include a matching IP SAN?
- Is SNI sent and routed to the right virtual host?
- Does the server serve the complete certificate chain?
- Is the root CA present in every client runtime's trust store?
- Is the certificate unexpired with proper Key Usage/EKU?
- Are TLS versions, cipher suites, and ALPN compatible?
- If using mTLS, do both sides trust the right CAs and client identities?
- Are TLS termination points and every re-encryption leg mapped?
- Have DNS TTLs, caches, and connection pools been accounted for?
- Are certificate pinning or custom trust policies in use?
- Have tests run from a production-like environment?
- Do metrics and logs capture handshake failures?
- Can traffic revert to the old destination while its certificate remains valid?

After cutover:

- Confirm new clients connect to the right destination and hostname.
- Monitor TLS handshake errors, certificate validation errors, and HTTP errors.
- Check legacy clients, new clients, and long-lived connections.
- Verify mTLS and access permissions remain intact.
- Confirm traffic has vacated the old destination before revoking certificates or tearing down infrastructure.
- Record certificate serial/fingerprint, endpoint, TLS config, and cutover timestamp without logging private keys or secrets.

## 17. Example: Moving an API to a New Load Balancer

A service serves `api.example.com` behind an old load balancer. The team wants to shift traffic to a new load balancer to migrate deployment regions.

Clients continue calling `api.example.com`. DNS is updated so a portion of lookups returns the new load balancer's IP. Because clients still use `api.example.com`, the new load balancer must present a certificate whose SAN contains `api.example.com`, deliver complete intermediate certificates, and support the TLS policies used by clients.

Before shifting traffic, the team tests handshakes from a staging Pod sharing production's runtime and trust store. Then, using a small slice of traffic, they confirm:

- SNI is `api.example.com`.
- Certificate chain verifies cleanly.
- Hostname verification succeeds.
- TLS version and ALPN match expectations.
- Requests reach the backend cleanly.
- TLS error and HTTP error metrics do not spike.
- mTLS clients, if present, still authenticate.

Once metrics stabilize, the team ramps traffic. Throughout the transition, the old load balancer remains active for clients holding cached DNS or persistent connections. Only after confirming no required traffic hits the old target do they shut it down and revoke certificates per policy.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DNS as DNS
    participant Old as Old Load Balancer
    participant New as New Load Balancer
    participant B as Backend
    C->>DNS: Resolve api.example.com
    DNS-->>C: New target IP per shift ratio
    C->>New: TLS ClientHello with SNI api.example.com
    New-->>C: Certificate with SAN api.example.com
    C->>C: Verify chain and hostname
    C->>New: HTTPS request
    New->>B: Forward request to backend
    B-->>New: Response
    New-->>C: HTTPS response
    Note over Old,New: Old target continues serving cached clients or open connections
~~~

This example shows that keeping the hostname constant minimizes client changes, while the new destination must still satisfy the full TLS contract. DNS, SNI, SANs, certificate chains, and backend configs must be validated as a unified sequence.

## 18. Connecting TLS to Deployment Decisions

TLS and certificates are not minor network details; they are the conditions enabling clients to verify real destinations and exchange data securely. During endpoint migrations, a small change in DNS or URLs can alter hostname verification, SNI, certificate chains, trust stores, or mTLS policies.

Teams must map the exact hostname each client uses, where TLS terminates, which certificates are presented on each leg, and which CAs each side trusts. Then verify compatibility from the deployment environment, shift traffic incrementally, watch handshake errors, and keep old targets active until clients have fully transitioned.

When certificates, hostnames, and TLS policies are managed alongside the rollout plan, teams can swap load balancers, gateways, API endpoints, or regions while maintaining identity verification, transport security, and rollback capability if the new target proves incompatible.

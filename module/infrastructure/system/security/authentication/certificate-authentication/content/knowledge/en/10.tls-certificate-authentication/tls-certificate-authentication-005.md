# TLS Protection Scope When Connections Traverse Multiple Hops

An application connection may traverse multiple intermediate components such as a CDN, load balancer, reverse proxy, API gateway, service mesh, or security gateway before reaching the target service. Seeing a TLS connection indicator on the client side does not mean you can assume data is encrypted and authenticated all the way to the final application. Protection scope depends on where TLS is established, where TLS is terminated, and how each subsequent hop is protected.

TLS protects a communication session between the two TLS endpoints of that session. If a proxy terminates TLS, decrypts the data, and then opens a new TLS connection to a backend server, the system has two independent TLS sessions. The proxy can read and modify data at the boundary between the two sessions. If the proxy merely forwards the TLS stream without decrypting it, the client and origin server remain the two endpoints of the same TLS session, even though the physical network path traverses multiple devices.

This lesson belongs to module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chapter `Authentication in TLS`. The content focuses on protection scope, trust boundaries, and inter-hop authentication in multi-component architectures; principles apply independently of programming languages and deployment platforms.

After this lesson, learners will be able to:

- Explain how TLS protects data between two TLS session endpoints.
- Distinguish TLS passthrough, TLS termination, and TLS re-encryption.
- Identify where data exists in plaintext and where an intermediary becomes a trust point.
- Design certificate validation and mTLS separately for each hop.
- Distinguish client identity, proxy identity, and target service identity.
- Assess risks when passing user identity via headers or metadata.
- Build data-flow diagrams and test suites for multi-hop connections.

## 1. TLS Protects a Communication Session Between Two Endpoints

TLS provides security properties for data exchanged within a session:

- **Confidentiality:** application content is encrypted in transit between the two TLS endpoints.
- **Integrity:** modifications to data in transit are detected.
- **Peer authentication:** depending on mode, one or both sides prove identity using certificates or another authentication mechanism.
- **Session binding:** handshake messages and session keys are bound to a specific negotiation process.

The scope of those properties is determined by the two endpoints actually participating in the TLS session. A device sitting in the middle of the path does not automatically become a TLS endpoint. If the device only forwards TLS records without terminating the session, it generally cannot read protected application content. If the device decrypts TLS, it becomes a point where data can appear in plaintext and must be trusted to handle that data.

For example, a client connects to a service via a public address. The network path may include routers, firewalls, a CDN, and a load balancer. If all of them simply forward packets or TLS records, the TLS session can still run directly between the client and the origin server. The number of network devices along the path does not necessarily increase the number of TLS sessions.

Conversely, if a CDN accepts a TLS connection from the client, decrypts HTTP, and sends requests to the origin, the CDN is the TLS endpoint for the client-facing session. If the CDN establishes another TLS session to the origin, that is a second security boundary. The two sessions can use different certificates, keys, algorithms, identities, and policies.

It is essential to distinguish the **network path** from **security sessions**. A connection may traverse many networks yet have only one TLS session. An application request may also traverse multiple independent TLS sessions, each terminating at a different component.

## 2. Identifying TLS Boundaries in Multi-Hop Architectures

Start by drawing the components handling the connection and marking where TLS is established or terminated.

Example of a common architecture:

```text
Client
   |
   | TLS session 1
   v
CDN / Edge Proxy
   |
   | TLS session 2
   v
Load Balancer
   |
   | TLS session 3
   v
Reverse Proxy / API Gateway
   |
   | TLS session 4
   v
Application Service
```

The diagram above assumes each component terminates the front TLS session and creates a new session behind it. Another architecture may use TLS passthrough at one or more points, or have components that only forward traffic. Therefore, the number of TLS sessions cannot be inferred solely from the number of hops or devices in a network diagram.

For each hop, determine:

1. Which component is the client of the TLS session?
2. Which component is the server of the TLS session?
3. Which server's certificate and identity does the client verify?
4. Is reverse authentication via client certificate used?
5. Where is data decrypted?
6. Which component can read, write, log, or transform data?
7. Who manages the private keys and certificates?
8. What is the policy when authentication on that hop fails?

A boundary table helps avoid confusion:

| Intermediary type | Terminates TLS? | Can read application content? | Trust role |
|---|---|---|---|
| Packet-forwarding router or firewall | No | No, unless equipped with a separate decryption mechanism | Transport infrastructure |
| TCP load balancer forwarding TLS intact | No | No | Connection forwarder |
| TLS-terminating load balancer | Yes | Yes, at the TLS termination point | TLS endpoint and data-processing point |
| Reverse proxy decrypting then reconnecting | Has two sessions | Yes | Trusted intermediary between two sessions |
| HTTP-processing API gateway | Usually yes | Yes | API and identity control point |
| TLS inspection proxy | Can decrypt and create a substitute session | Yes | Content inspection point with decryption capability |

Product names do not dictate security behavior. A load balancer may operate in TLS passthrough or TLS termination mode depending on configuration. Actual configuration must be checked and handshakes observed at each hop.

## 3. TLS Passthrough: Forwarding the TLS Session Intact

TLS passthrough is a method where an intermediary forwards a TLS connection or stream to the target server without decrypting TLS content. In this case, the client and the origin server remain the two TLS endpoints.

```text
Client                          Forwarding Proxy                    Origin Server
   |                                  |                               |
   |========== TLS handshake ========================================>|
   |                                  |                               |
   |========== TLS application data ================================>|
   |                                  |                               |
```

The proxy can route based on connection information or metadata it is permitted to observe. However, the proxy lacks session keys and does not terminate TLS, so it cannot read protected application content merely by forwarding the stream.

**Advantages:**

- Preserves end-to-end server certificate authentication between the client and origin.
- The proxy does not need to hold the server certificate's private key if it only forwards.
- Application content remains protected by the same TLS session across the network segment containing the proxy.
- Reduces the number of points where data must appear in plaintext.

**Limitations:**

- The proxy cannot inspect encrypted HTTP content to apply application-layer policies.
- Cannot inject application headers or perform standard content inspection without terminating TLS.
- Hostname-based routing may depend on ClientHello info such as SNI, unless that info is protected or unavailable per protocol configuration.
- The origin server must directly supply an appropriate certificate and be capable of serving the target name.

TLS passthrough does not mean all metadata is encrypted. IP addresses, ports, packet sizes, and timing remain observable; some handshake info like SNI may be visible depending on negotiated version and features. Metadata must be evaluated under a separate threat model.

Passthrough is suitable when preserving end-to-end authentication and the proxy does not need to read content. However, if the organization needs HTTP inspection, application-layer authentication, content filtering, or URL-path routing, TLS generally must be terminated at a trusted component.

## 4. TLS Termination: Ending TLS at a Proxy

TLS termination occurs when a proxy or gateway accepts a TLS connection from the client, verifies and decrypts data, and then processes content at the application layer. At that point, the proxy is the TLS server to the client.

```text
Client                          TLS-terminating proxy
   |                                      |
   |--------- TLS handshake ------------>|
   |<-------- Certificate ----------------|
   |<-------- CertificateVerify ---------|
   |<-------- Finished ------------------|
   |                                      |
   |======= HTTP / plaintext data =======>|
   |                                      |
   |            Proxy processes content   |
```

The client authenticates the proxy or edge endpoint based on the certificate presented by the proxy. The client does not directly verify the downstream service's certificate in this session. If the proxy then forwards data to the origin over plain HTTP, TLS only protects the client-to-proxy hop.

At the proxy, content can appear in plaintext in memory or during processing. The proxy can read headers, body, cookies, tokens, personal data, and business information. This enables applying WAF, API inspection, caching, compression, or routing, but it also makes the proxy a component with access to sensitive data.

Proxy protection requirements include:

- Protecting the private key used for the client-facing certificate.
- Restricting people and services authorized to read decrypted data.
- Protecting memory, temporary files, caches, and content-processing areas.
- Not writing tokens, passwords, or sensitive data into logs unnecessarily.
- Restricting and auditing proxy administrative privileges.
- Updating, monitoring, and testing TLS configurations.
- Controlling connections from the proxy to the backend.

Termination is not automatically wrong. It is a common design and can be secure if the proxy is designated as a trust point, adequately protected, and has clear controls for the next hop. Risk arises when an organization assumes outer TLS means data remains encrypted all the way to the application, while the proxy has decrypted and forwarded it over an unprotected internal network.

## 5. Re-encryption: Separate TLS for the Backend Hop

After terminating TLS from the client, the proxy can establish a new TLS session to the backend. This approach is commonly called TLS re-encryption or TLS bridging.

```text
Client                    Proxy / Gateway                     Backend
   |                            |                               |
   |======= TLS session 1 =====>|                               |
   |                            |                               |
   |                       Decrypt data                         |
   |                       process request                      |
   |                            |                               |
   |                            |======= TLS session 2 =========>|
   |                            |                               |
   |                            |  Backend returns data via TLS |
   |<===========================|<==============================|
```

Two independent TLS sessions:

- Session 1 protects data between the client and the proxy.
- Session 2 protects data between the proxy and the backend.

Re-encryption protects data on the internal network or between infrastructure zones after the proxy has processed the request. However, the proxy still sees data in plaintext between the two sessions. This is not end-to-end encryption passing unopened through the proxy.

### Backend Certificate Verification

The proxy must verify the backend certificate like a real TLS client. Enabling TLS encryption to the backend while skipping certificate validation is insufficient to authenticate the backend.

The proxy needs to check:

- Certificate path to an approved trust anchor for the backend.
- Backend identity, typically a DNS name or appropriate URI identifier.
- Validity period and revocation status per policy.
- Key Usage, EKU, algorithms, and parameters.
- Whether the certificate fits the server role of the upstream hop.

If the proxy connects to an internal IP address while the certificate represents a DNS name, verification must follow the expected service identity and certificate rules; name checks must not be disabled merely because the backend uses an internal address.

### Proxy Authentication to the Backend

If the backend needs to verify the proxy, mutual TLS (mTLS) can be used. The proxy presents a client certificate; the backend verifies the chain, identity, and purpose of that certificate. This helps ensure the backend only accepts permitted proxies or workloads.

mTLS does not replace backend certificate verification on the proxy side. In an mTLS session, both sides verify their peer's identity according to their respective policies.

### Each Hop Has Its Own Policy

Client-facing certificates and backend certificates may be issued by different CAs, have different lifetimes, and represent different identities. For example, a proxy might present the certificate `api.example.test` to clients while using workload identity `gateway-prod` when connecting to the backend. A single identity should not be shared if the two roles have different trust scopes.

## 6. Comparing Passthrough, Termination, and Re-encryption

| Criterion | TLS passthrough | TLS termination | TLS re-encryption |
|---|---|---|---|
| Number of TLS sessions involved | One end-to-end session through proxy | One session to proxy | At least two independent sessions |
| Proxy decrypts content | No | Yes | Yes, between the two sessions |
| Who does the client authenticate? | Origin server | Proxy/edge endpoint | Proxy/edge endpoint |
| Does proxy authenticate backend? | Not at TLS layer if only forwarding | No if backend uses HTTP; needs another mechanism | Yes, if verifying upstream certificate properly |
| Data protection after proxy | Same TLS session to origin | None if forwarded plaintext | Dedicated TLS session to backend |
| Can proxy inspect HTTP? | No | Yes | Yes |
| Main risks | Metadata and routing; origin security | Proxy becomes decryption point; backend may be plaintext | Proxy is trust point; upstream verification may be misconfigured |
| Use case | Preserve end-to-end TLS | Need edge content processing | Need proxy processing and backend network protection |

No single choice fits every architecture. Decisions should be based on where content inspection is needed, who is permitted to see data, sensitivity levels, trust models, and certificate operational capabilities at each hop.

## 7. Multiple TLS Hops Do Not Mean End-to-End User Authentication

An mTLS session between a proxy and a backend authenticates the proxy's identity to the backend. It does not by itself prove the identity of the original user sending the request through the proxy.

Example:

1. A user authenticates with the edge gateway using a user certificate or another login mechanism.
2. The gateway authenticates itself to the backend via mTLS using a workload identity.
3. The backend sees the gateway's client certificate.
4. The backend does not automatically know who the original user is unless the gateway forwards reliable identity information.

Distinguish between:

- **TLS peer identity:** the subject proved by the certificate in the current TLS session.
- **User identity:** the individual or account authenticated at the application or access layer.
- **Workload identity:** the automated service or component calling another service.
- **Device identity:** a device managed and authenticated within a trust domain.

A backend must not infer the user from the gateway's mTLS certificate. That certificate authenticates the gateway, not the end user.

### Passing Identity Through a Proxy

If the backend needs to know the original user, the gateway can pass an assertion, token, or verified identity info. This mechanism must be protected:

- The gateway must strip or overwrite identity headers sent by the client before inserting verified values.
- The backend accepts identity information only from authenticated gateways over a protected channel.
- Assertions need appropriate issuer, audience, expiration, and scope.
- If signatures are used, the backend must verify the signature and issuer policy.
- Headers like `X-User` or `X-Identity` must not be accepted merely because the header name looks trustworthy.
- Identity information must be minimized to what is necessary and logged in a controlled manner.

The mTLS channel lets the backend know the request came from an authorized gateway. A token or assertion can let the backend know the original user or principal. These two layers complement rather than replace each other.

## 8. Multi-Proxy Chains and Trust Boundary Propagation

A request may pass through a CDN, load balancer, API gateway, and service mesh sidecar. If each component terminates TLS, each component becomes a decryption point and can influence the forwarded data or identity.

Example:

```text
Client
  |
  | TLS A: client authenticates edge
  v
CDN
  |
  | TLS B: CDN authenticates origin
  v
Load Balancer
  |
  | TLS C: gateway authenticates backend
  v
API Gateway
  |
  | mTLS D: workload authenticates workload
  v
Service
```

At each hop, record both endpoints' identities, trusted CAs, certificates, purpose, revocation status, and failure policy. If a proxy is allowed to connect to every backend using the same client certificate, backends may be unable to distinguish calling permissions per service. Distinct workload identities, audiences, or per-service permissions may be needed.

An intermediary proxy may forward `Forwarded`, `X-Forwarded-For`, or other identifying headers. These fields are trustworthy only when clear rules govern which proxy is allowed to write them, which proxy must strip client-supplied values, and which backend is permitted to consume them. Headers can be spoofed if trust boundaries are uncontrolled.

The more TLS termination points exist, the more places require managing keys, certificates, updates, logs, access, and incident response. Architectures should avoid adding termination points without business justification or clear operational ownership.

## 9. TLS Tunnels and TLS Inspection

Some proxies create a tunnel by forwarding a TCP connection after handling a tunnel establishment request, such as the CONNECT mechanism. In that case, the client can establish TLS inside the tunnel directly with the target server. The proxy transports the stream without necessarily decrypting the inner TLS.

TLS inspection works differently: an intermediate device terminates the TLS session from the client, then creates another TLS session to the server. In some managed environments, the device may use an internal CA to issue substitute certificates for target names, causing clients to trust the inspection device as an authorized decryption intermediary.

TLS inspection alters the end-to-end authentication model. The client no longer directly verifies the target service's original certificate in the outer TLS session; it verifies a certificate presented by the inspection system under the internal trust domain. The inspection device must be protected as a system authorized to read sensitive data.

If inspection is used, you must:

- Explicitly approve the scope of users, devices, applications, and data types inspected.
- Manage the internal CA and inspection signing keys with high protection.
- Protect logs, decrypted content, and temporarily stored data.
- Verify upstream server certificates on the inspection device.
- Provide exclusions or special handling for sensitive applications and pinning per policy.
- Restrict administrative permissions and audit all changes.
- Have a procedure to revoke the inspection CA if the device or key is compromised.

Inspection should not be deployed by installing a broadly trusted CA without controlling who can use the signing key, which devices are permitted to decrypt, and what data is permitted to be observed.

## 10. Common Risks in Multi-Hop Architectures

### Encryption Only to the Proxy While Assumed to Reach Origin

The client sees TLS succeed, but the proxy forwards plaintext to the backend. Data can be read or modified on the network behind the proxy. Backend hops must be explicitly mapped and TLS or other protections used according to risk level.

### Re-encryption Without Verifying Backend Certificates

The proxy uses TLS to the backend but skips CA or hostname verification. An attacker can impersonate the backend on the internal network. Encryption without proper peer authentication is insufficient to prevent connecting to the wrong service.

### Sharing One Certificate Across Multiple Roles

A single certificate or key used for edge, proxy, and workloads can expand blast radius when a key is compromised. Identities and permissions should be separated by role, with restricted intended usage.

### Backend Trusting Client-Sent Headers

If the proxy fails to strip incoming identity headers, the client can self-assert another user or role. The gateway must construct identity info from a verified source and the backend must trust only authorized sources.

### mTLS Mistaken for User Authentication

mTLS between a gateway and backend proves the gateway's workload identity. If the backend needs end-user permissions, there must be a separate mechanism to pass and verify user identity.

### Overly Broad Trust Between Services

A single shared CA across the entire infrastructure can cause services to accept each other's certificates unexpectedly. Namespaces, EKU, policies, and authorization are needed to restrict which peer may call which service.

### Private Keys Distributed to Too Many Proxies

Every copy of a key increases risk of unauthorized access and makes synchronized revocation difficult. Prefer per-component private keys, stored in an appropriate protected environment and rotated across their lifecycle.

### Logs or Caches Containing Decrypted Data

Proxies may write tokens, cookies, personal data, or bodies into logs and caches. Data should be minimized, sensitive info masked, and access and retention restricted.

### Lack of Connection Control After Revocation

A proxy or backend may continue using an old certificate due to caching or un-updated configurations. Certificate status must be monitored, keys rotated, and validation points updated per policy.

## 11. Designing Per-Hop Policies

For each TLS session, define a dedicated policy rather than using one generic configuration for the entire architecture.

| Policy attribute | Questions to determine |
|---|---|
| Client/server roles | Which component initiates and which receives the session? |
| Server identity | Which name or identifier must the client verify? |
| Client identity | Does the server require client certificate / mTLS? |
| Trust anchor | Which CA is authorized to issue certificates for this hop's peer? |
| Purpose | Which Key Usage / EKU fits the role? |
| Algorithms | Which TLS versions, schemes, and parameters are accepted? |
| Revocation status | How are CRL/OCSP checked and how is unavailability handled? |
| Plaintext data | Which component can read content and why? |
| Identity propagation | How is user/workload identity passed across the hop? |
| Access permissions | What is the authenticated peer allowed to do? |
| Key lifecycle | Who owns, rotates, and revokes keys? |
| Observability and logging | What events are logged and what data must be excluded? |

An mTLS policy can authenticate the peer at the connection layer while still requiring application-layer authorization. For instance, an authenticated gateway does not imply the gateway is allowed to call every API or read all data. The backend needs to map peer identity to specific permissions and scopes.

For hops within the same organization, an internal CA or workload identity system may be used. For partner connections, trust anchors, issuance processes, identities, and revocation responsibilities must be defined between both organizations. It should not be assumed that certificates issued by a publicly trusted CA are suitable for internal workload authentication.

## 12. Example Analysis of a Multi-Hop Request

Suppose a user sends a request to `portal.example.test`. The architecture consists of a CDN, an API gateway, and an account service.

- The user makes a TLS connection to the CDN. The CDN presents a certificate for `portal.example.test`; the client checks the chain, name, validity, and proof of key possession.
- The CDN terminates TLS and reads the HTTP request. The CDN establishes a new TLS connection to the API gateway, verifying the gateway certificate and service name.
- The CDN authenticates to the gateway via mTLS if the gateway needs to restrict authorized calling peers.
- The gateway authenticates the user identity from a verified session or token; it does not trust arbitrary headers sent by the client.
- The gateway establishes mTLS to the account service. The service verifies the gateway's workload identity.
- The gateway forwards an assertion or token with an appropriate audience so the account service knows which user is being represented.
- The account service checks the user's permissions on the resource before returning data.

Diagram:

```text
User
   | TLS: verify CDN
   v
CDN / Edge
   | TLS + mTLS: verify API Gateway and CDN
   v
API Gateway
   | mTLS + user assertion
   v
Account Service
```

Multiple layers of identity exist here:

- The client authenticates the CDN via server certificate.
- The gateway authenticates the CDN as a peer workload.
- The account service authenticates the gateway.
- The account service verifies the assertion or token to know the original user.
- Authorization decides whether the user is permitted to read the account.

If the CDN certificate is valid yet the CDN forwards the wrong user identity, the bug lies in the identity propagation mechanism or gateway controls, not in outer server certificate validation. If the gateway uses TLS to the account service without checking the backend hostname, the inner TLS boundary can still be spoofed.

## 13. Testing Multi-Hop TLS Protection Scope

Testing needs to verify where TLS terminates, what data can be read at each point, and which identities are authenticated on each session.

| Test case | Setup | Expected result |
|---|---|---|
| TLS passthrough | Proxy forwards TLS stream intact to origin | Client verifies origin certificate; proxy does not decrypt content |
| TLS termination | Proxy terminates TLS session from client | Client verifies proxy; proxy is treated as decryption point |
| Valid re-encryption | Proxy opens new TLS session and verifies backend certificate | Both hops have protection and peer authentication per policy |
| Backend certificate wrong CA | Backend presents certificate outside upstream trust store | Proxy rejects backend connection |
| Backend certificate wrong name | Valid certificate not matching expected backend identity | Proxy rejects |
| Backend TLS disabled | Proxy configured to send plaintext unexpectedly | Test detects downstream policy violation |
| mTLS missing client certificate | Backend requires mTLS but proxy presents no certificate | Backend rejects connection |
| mTLS wrong identity | Proxy presents unauthorized certificate | Backend rejects |
| Spoofed header | Client sends header claiming admin identity | Gateway strips/overwrites; backend rejects spoofed value |
| Assertion wrong audience | Token issued for another service | Backend rejects assertion |
| Unauthorized proxy | Out-of-list workload attempts to connect to backend | mTLS or authorization rejects |
| Revoked certificate | One hop's certificate is revoked | Corresponding peer rejected per status policy |
| Proxy key rotated | New certificate deployed, old certificate past transition window | Hops switch to new key and reject old key per plan |
| TLS inspection | Inspection proxy configured within governed domain | Client verifies inspection CA; upstream certificate also verified by proxy |
| Untrusted inspection CA | Client lacks inspection trust anchor | Connection rejected |
| Sensitive data logging | Send tokens or sensitive data through proxy | Logs/caches do not retain secrets outside policy |
| Multiple TLS termination points | One hop has weak TLS config or skips validation | Test identifies exact hop and rejects |
| Single hop failure | Backend TLS unavailable | Does not auto-fallback to plaintext if policy requires TLS |

In addition to the cases above, verify that:

- Each hop has an explicit certificate identity and owner.
- The proxy does not automatically trust backend certificates merely because the connection traverses an internal network.
- Backend hostname verification is enabled and tested.
- Client-supplied identity headers are stripped before the gateway adds verified info.
- Backends distinguish workload identity from user identity.
- Access permissions are checked separately after TLS authentication.
- Logs, traces, and caches do not leak tokens or sensitive content.
- Upon revocation or certificate replacement, all relevant TLS termination points are updated on time.
- There is no automatic fallback from TLS to plaintext or from mTLS to unauthenticated connections.

## 14. Architecture Design Checklist

Before deploying a multi-hop system, answer:

1. How many actual TLS sessions exist on the path, and where does each session terminate?
2. Which component decrypts application content?
3. Does the client authenticate the proxy or the origin server?
4. Does the proxy verify the backend's certificate and hostname?
5. Is mTLS used for internal service hops?
6. Through what mechanism is user identity passed across proxies?
7. Does the backend distinguish proxy/workload identity from the end user?
8. Are client-sent headers or metadata stripped before inserting trusted values?
9. How are trust stores and CAs separated by role or administrative domain?
10. How is each proxy's private key protected, rotated, and revoked?
11. Does any hop transmit plaintext outside approved scope?
12. How are logs, caches, and plaintext processing areas protected?
13. When a responder or TLS hop is unavailable, does the system fall back insecurely?
14. Are tests run for wrong name, wrong CA, mTLS wrong peer, assertion wrong audience, and spoofed headers?
15. Who owns operations and incident response at each boundary?

## Conclusion

TLS protects data between the two endpoints of each TLS session. When a proxy only forwards the TLS stream, the client can maintain an end-to-end session with the origin. When a proxy terminates TLS, it becomes a decryption point and the client authenticates the proxy; if the proxy reconnects with TLS, that is an independent session requiring separate backend verification. Downstream encryption does not erase the fact that the proxy saw data in plaintext.

In multi-hop architectures, map every session, identify peers and trust anchors, verify certificates in both directions when using mTLS, and distinguish workload identity from user identity. Forwarded identity info must be generated from a verified source, scope-bound, and protected across hops. Finally, TLS authenticates and protects the channel; authorization still must decide what the peer or user is permitted to do.

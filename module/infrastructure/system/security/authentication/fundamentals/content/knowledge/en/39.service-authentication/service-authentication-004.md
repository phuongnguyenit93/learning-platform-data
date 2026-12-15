# mTLS between services (Mutual TLS between services)

> **Chapter:** Service authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners understand how to model trust boundaries, defend against phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Using digital certificates and TLS so two workloads mutually verify each other's identity when establishing a service-to-service channel; managing PKI, trust bundles, private keys, and certificate lifecycles; mapping workload identities to authorization policies; implementing and operating mTLS securely in Java, API gateways, and service meshes.

## Learning objectives

After this lesson, learners can:

1. Explain mutual TLS (mTLS) and distinguish it from standard TLS, API keys, bearer tokens, and user authentication.
2. Describe a TLS handshake with client certificates and how both parties verify certificate chains.
3. Design workload identities based on SAN, EKU, trust domains, and issuers; avoid relying on Common Name or unvalidated subject strings.
4. Distinguish TLS channel authentication from authorization for services, APIs, methods, resources, and tenants.
5. Manage CAs, trust stores, private keys, issuance, rotation, expiry, and certificate revocation.
6. Analyze trust boundaries when TLS terminates at a gateway, ingress, or sidecar proxy.
7. Implement service-to-service mTLS in Java and service meshes; verify mandatory client-auth configurations.
8. Identify risks from forged certificates, compromised private keys, overly broad trust bundles, spoofed proxy headers, and connection reuse.
9. Test negative cases, certificate rotation, revocation, authorization, and observability in distributed environments.

## 1. What is mTLS between services?

**Mutual TLS (mTLS)** is a way of establishing a TLS channel in which both endpoints authenticate the other party's identity using digital certificates. In standard HTTPS, the client typically verifies the server certificate to know which server it is connecting to. With mTLS, the server also requires the client to present a certificate and prove control of the corresponding private key.

In a service-to-service architecture, the client and server are typically two workloads:

- Order Service calls Payment Service.
- Learning API calls Enrollment Service.
- Notification Worker calls Email Gateway.
- API Gateway calls internal backends.
- A Kubernetes workload calls a service in another namespace.

mTLS allows Payment Service to verify the request comes from a workload whose identity was issued a certificate by a trusted CA. Simultaneously, Order Service verifies the server it connects to is the Payment Service belonging to the expected trust domain.

### Why is two-way authentication needed?

If only the server is authenticated, the client knows it is calling the right endpoint, yet the server may not know who the client is. Relying solely on IPs or internal networks allows a compromised workload to spoof requests from a trusted network zone.

mTLS adds cryptographic identity to both ends of the connection. It reduces dependence on network location and establishes a foundation for workload-identity-based policies.

### Example

Order Service needs to call a payment processing endpoint. Payment Service only accepts connections from certificates carrying a workload identity matching Order Service in the production environment. Another pod in the same cluster, even with network reachability, cannot complete client authentication without a valid certificate and private key.

This only authenticates the workload identity against PKI and configured policies. Payment Service must still verify whether Order Service is authorized to call the capture payment operation for that specific order.

## 2. Comparing TLS, mTLS, and other authentication mechanisms

| Mechanism | Authenticated party | Primary proof | Scope |
| --- | --- | --- | --- |
| TLS server authentication | Client verifies server. | Server certificate and proof of private key. | Protects connection to the server. |
| **mTLS** | Client and server mutually verify each other. | Certificate chains and proof of private key on both sides. | Identities of two workloads on a TLS channel. |
| API key | Server verifies secret sent by client. | Shared secret/token. | Usually bound to a client or integration. |
| Bearer access token | Resource server verifies token. | Token issued by an issuer. | API access permissions by audience/scope/claim. |
| OAuth client authentication | Authorization server verifies OAuth client. | Client secret, `private_key_jwt`, or mTLS depending on method. | Client authentication at the token endpoint. |
| User authentication | Application/IdP verifies user. | Password, passkey, MFA, certificate, or other method. | Human identity. |

mTLS does not replace all the mechanisms above. An API can use mTLS to authenticate the workload and an access token to express granted permissions. For example, a service proves it is Order Service with a client certificate while also presenting an access token whose audience is Payment API and with the proper scope.

### mTLS does not inherently grant business permissions

A valid certificate only indicates that the peer proved possession of the private key matching a certificate issued under an accepted trust chain. It does not inherently state that the service may read all data, call all endpoints, or act across all tenants.

Always separate:

1. **Transport authentication:** which peer is establishing the connection?
2. **Application authentication/context:** which actor does the request or token represent?
3. **Authorization:** what can that actor do on which resource, in which tenant?

## 3. Certificates and PKI in mTLS

mTLS relies on Public Key Infrastructure (PKI). A certificate binds a public key to an identity or set of attributes attested by a CA.

### Core components

- **Private key:** secret used by the workload to sign proof during the TLS handshake.
- **Public key:** corresponding public portion embedded in the certificate.
- **Leaf certificate:** certificate issued to a workload/client or server.
- **Intermediate CA:** intermediate CA signing leaf certificates or lower-level CAs.
- **Root CA / trust anchor:** root trust point configured in the trust store.
- **Certificate chain:** chain of signatures leading from the leaf certificate to an accepted trust anchor.
- **Trust store:** set of CAs or trust bundle used by a workload to verify peer certificates.
- **Key store:** storage holding a workload's own private key and certificate identity.

### Trust chain

~~~mermaid
flowchart TD
    R["Root CA / Trust Anchor"] --> I["Intermediate CA"]
    I --> C["Workload Leaf Certificate"]
    C --> W["Service proves possession of private key"]
    T["Peer's Trust Store"] --> V["Verify chain, validity, and policy"]
    W --> V
    V --> A{"Identity accepted?"}
    A -->|"Yes"| K["Complete TLS authentication"]
    A -->|"No"| X["Reject handshake"]
~~~

A certificate is not trusted just because it declares an attractive SAN or carries an arbitrary signature. The peer must verify the chain to the right trust anchor, validity period, key usage, extended key usage, algorithms, and other constraints per policy.

### Certificates must declare the right purpose

Certificates used for client authentication typically need the appropriate Extended Key Usage, such as TLS Web Client Authentication. Server certificates need the server authentication purpose. Key Usage, Basic Constraints, Name Constraints, and related extensions must be checked per the PKI profile.

Do not allow any certificate with a valid chain to serve every role. A trust anchor may issue multiple certificate types; policy must verify the certificate was issued for the intended purpose.

## 4. Workload identity: SAN, URI, and trust domain

In service-to-service communication, mapping a certificate to a stable workload identity is critical.

Identifiers that may appear in Subject Alternative Name (SAN):

- DNS SAN: service or endpoint name per naming policy.
- URI SAN: workload identifier within a namespace, such as a SPIFFE ID.
- IP SAN: IP address if required by profile; dynamic IPs should generally not be the sole identity.
- OtherName or custom SAN type per agreed PKI profile.

### Prefer SAN per policy

Common Name (CN) was used in older models, but should not be relied upon as the primary identity. For workload identity, define clear SANs and validate them strictly against trust policy.

Example SPIFFE-style URI SAN:

~~~text
spiffe://example.edu/ns/production/sa/order-service
~~~

This identifier can express trust domain, namespace, and service account. The exact structure must follow the chosen profile; do not parse strings ad hoc based on arbitrary assumptions.

### Identity mapping

| Certificate identity | Internal principal | Purpose |
| --- | --- | --- |
| URI SAN in production trust domain and order service | `workload:order-service` | Call authorized internal APIs. |
| URI SAN in monitoring namespace | `workload:metrics-agent` | Scrape allowlisted metrics. |
| Registered gateway DNS SAN | `workload:api-gateway` | Call backends via managed ingress. |

Do not use substring matching like "SAN contains order" or broad wildcards in production. Compare against standardized identity format, issuer/trust domain, tenant, and environment.

### Workload identity vs. user identity

mTLS certificates typically authenticate a process, pod, VM, or service account. They do not prove an end user is signed in. If Order Service calls Payment API on behalf of a learner, the system must model both the calling workload and user/actor delegation if business logic requires it.

## 5. TLS 1.3 handshake with client certificate

mTLS adds a step where the server requests a client certificate during the TLS handshake. Conceptually, a full TLS 1.3 handshake proceeds as follows:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client workload
    participant S as Server workload
    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: EncryptedExtensions
    S-->>C: CertificateRequest
    S-->>C: Server Certificate
    S-->>C: CertificateVerify
    S-->>C: Finished
    C->>S: Client Certificate
    C->>S: CertificateVerify
    C->>S: Finished
    Note over C,S: Both sides verify chain and proof of private key
    C->>S: Encrypted application data
~~~

Exact sequencing depends on handshake options, cipher suites, certificate selection, and whether client certificates are required. In TLS 1.3, client authentication within the handshake is initiated by `CertificateRequest`; the client sends `Certificate` and `CertificateVerify` if it has a matching certificate.

### Server verification of client certificates

The server typically needs to verify:

1. The certificate chain leads to a configured trust anchor.
2. The certificate is within its validity period.
3. The SAN matches an accepted workload identity.
4. EKU/Key Usage is appropriate for client authentication.
5. Signature algorithm and key size satisfy policy.
6. The certificate is not revoked or its status is acceptable per the PKI model.
7. The identity is allowed to connect to this service.
8. Proof of private key in the handshake is valid.

### Client verification of server certificates

The client must also verify the server certificate:

- Chain leads to a trusted server CA.
- Hostname/SAN matches the expected endpoint.
- Certificate is valid and has the right purpose.
- Server proves possession of the private key.
- Trust policy does not permit out-of-scope CAs or hostnames.

Never disable hostname verification just to make mTLS "work." mTLS requires verification on both sides.

## 6. Connection authentication does not equal per-request authentication

TLS authenticates the peer when the connection is established. Many HTTP/2 or gRPC requests can travel over the same TLS connection. Therefore, the certificate identity is typically bound to the connection/peer, and does not automatically represent every application-layer user or actor.

Distinguish:

- **Connection identity:** peer certificate verified on the TLS connection.
- **Request identity:** principal assigned by the application to the request after validating context.
- **Delegated identity:** user or other service the caller represents.
- **Resource authorization:** decision for endpoint, action, record, and tenant.

If a gateway reuses connections or multiplexes multiple requests, never carry over a user identity from a previous request to a subsequent one. Request-scoped identities must be constructed and cleared with the proper lifecycle.

### Connection pooling

HTTP clients may reuse connections. If a pool is shared across different workload identities or certificates, requests risk traveling over a connection authenticated with an unintended identity.

- Segregate pools by TLS identity, trust profile, and endpoint when needed.
- Never swap an active client's certificate without managing existing connections.
- Close or drain connections after rotation/revocation per policy.
- Test and observe connection reuse in telemetry.

## 7. Trust boundaries when TLS terminates at a gateway or proxy

In real architectures, TLS may terminate at a load balancer, ingress, API gateway, or sidecar proxy. In that case, the backend may not directly see the initial client certificate handshake.

~~~mermaid
flowchart LR
    A["Order Service"] -->|"mTLS"| G["API Gateway / Ingress"]
    G -->|"Separate mTLS"| P["Payment Service"]
    G --> I["Identity mapping / policy"]
    I --> P
    X["Untrusted workload"] -. "Must not self-declare identity header" .-> P
~~~

### Two separate TLS hops

If Order Service connects via mTLS to Gateway, and Gateway connects via mTLS to Payment Service, Payment Service directly authenticates Gateway on the second hop. It does not automatically authenticate Order Service from the first hop.

The gateway can forward the verified identity via headers or metadata, but the backend may only trust that information if:

- The gateway is a trusted proxy and is authenticated on the backend hop.
- Headers are overwritten by the gateway, never preserving client-sent values.
- The gateway-to-backend channel is protected.
- Clear conventions govern issuer, identity, audience, and request context.
- The backend cannot be reached directly from sources bypassing the gateway if policy requires gateway mediation.
- Identity propagation uses integrity protection or an appropriate token/assertion mechanism when required by the boundary.

Never blindly trust headers like `X-Client-Cert` or `X-Forwarded-Client-Cert` from arbitrary requests. The proxy must strip inbound headers of the same name and write the verified value. If the backend can be called directly, an attacker can forge headers to impersonate a workload.

## 8. Service authentication and authorization

After the TLS handshake succeeds, the application must map the certificate identity to a principal and check permissions.

Examples:

- `workload:order-service` is allowed to call Payment API.
- Payment API only permits this principal to call the authorization-intent creation endpoint.
- The capture endpoint only allows principals carrying an additional scope or policy.
- Requests must match the right order ID and tenant.
- If the service acts on behalf of a user, a delegation token must explicitly identify actor and subject.

### Illustrative policy matrix

| Principal | API/action | Permission |
| --- | --- | --- |
| `workload:order-service` | `POST /payment-intents` | Allow if tenant/order are valid. |
| `workload:order-service` | `POST /refunds` | Deny unless granted a separate policy. |
| `workload:metrics-agent` | `GET /metrics` | Allow within monitoring network/policy. |
| `workload:reporting-service` | `GET /reports` | Allow per granted scope and tenant. |
| `workload:unknown` | Any internal API | Deny. |

### Authorization principles

- Deny by default.
- Least privilege per service, action, resource, and tenant.
- Avoid overly broad "internal" roles.
- Check workload identity and certificate status.
- Do not infer permissions solely because a certificate was signed by a CA.
- Audit allow/deny decisions without logging private keys or secrets.
- mTLS can be combined with OAuth access tokens or a policy engine.

## 9. Certificate issuance and CA management

The certificate lifecycle begins before the service runs. A sound process defines who may request a certificate, which identity is issued, and where keys are generated/protected.

### Issuance flow

1. The workload or agent authenticates to the provisioning authority.
2. The system determines the workload identity from a trusted scheduler/orchestrator or inventory.
3. The private key is generated inside the workload, secure agent, HSM, or appropriate secret provider.
4. A CSR is created and sent to the CA.
5. The CA validates the requester, identity, namespace, environment, and policy.
6. The CA issues a leaf certificate with appropriate SAN, EKU, validity, and algorithm.
7. The certificate is distributed to the workload along with the required trust bundle.
8. The workload loads the certificate and performs mTLS.
9. The system monitors expiry, rotation, and revocation.

### Root CA and intermediate CA

- Root CAs should be strictly protected, typically offline or in an HSM.
- Intermediate CAs scope issuance by environment, tenant, or workload type.
- Do not use a single overly broad CA across all environments if doing so enlarges the blast radius.
- Trust bundles must be distributed with authentication and versioning.
- CA replacement requires an overlap window for safe trust transition.

### Private keys

- Never commit private keys to source control or images.
- Never share the same private key across multiple independent workloads.
- Restrict file/key read permissions and avoid logging secrets.
- Prefer in-place key generation and proper key protection.
- Maintain rotate/revoke procedures when a pod, VM, node, or secret store is compromised.
- Avoid sharing long-lived keys across dev/test/prod environments.

## 10. Rotation, expiry, and revocation

Certificates have expiration dates. If a certificate expires, peers may reject handshakes. If a certificate is compromised, an attacker can use it until it is revoked or expires, depending on validation checks.

### Rotation

A typical rotation process includes:

1. Issue a new certificate and new private key.
2. Update the workload or agent to load the new certificate.
3. Verify handshakes succeed with the new identity.
4. Shift traffic and drain old connections.
5. Revoke or let the old certificate expire per policy.
6. Verify all replicas have completed rotation.

Do not swap certificate files on disk while ignoring cached connection pools or TLS contexts. Some runtimes only load certificates when initializing `SSLContext`; controlled reload or restart/drain is needed.

### Short-lived certificates

Short-lived certificates reduce the lifetime of compromised credentials and reduce reliance on CRL/OCSP in certain architectures. However, short-lived certificates require high availability of CAs and workload agents, accurate clocks, and reliable rotation mechanisms.

### Revocation

Mechanisms may include:

- CRL.
- OCSP or equivalent status-checking mechanism.
- Trust bundle updates or denylists by serial/fingerprint.
- Revoking the identity in the workload identity provider.
- Removing/revoking credentials at the service mesh control plane.

Not all TLS stacks check revocation by default or behave uniformly. Verify actual runtime behavior, caching, and failure modes when OCSP/CRL is unavailable. With short-lived certificates, rapid expiry can be part of a containment strategy, but does not replace emergency revocation capabilities when needed.

## 11. SPIFFE/SPIRE and workload identity

In cloud-native systems, SPIFFE provides a standard workload identity format and SPIRE is a popular implementation for issuing and verifying workload identities.

A SPIFFE ID takes a URI form, such as:

~~~text
spiffe://prod.example.edu/ns/payments/sa/order-service
~~~

SPIRE Agent can verify workloads using configured node attestation and workload attestation, then issue SVIDs (SPIFFE Verifiable Identity Documents). An X.509-SVID is a certificate containing the SPIFFE ID in its URI SAN; workloads use it for mTLS.

### Benefits

- Workload identity does not depend on dynamic IPs or ephemeral pod names.
- Certificates can be short-lived and automatically rotated.
- Trust domains and bundles enable cross-service workload verification.
- Policies can be enforced by namespace, service account, and environment.
- Reduces manual distribution of shared secrets.

### Controls needed

- Attestation sources must be trusted and protected.
- Trust domains must not be accepted arbitrarily.
- Workload selectors must be precise; avoid overly broad selectors.
- SVIDs must have appropriate TTLs and rotation.
- Bundle federation must be verified and version-managed.
- Do not assume all workloads in the same trust domain hold the same permissions.
- Plan for SPIRE server/agent or control plane unavailability.

SPIFFE/SPIRE is one way to manage workload identity, not a prerequisite for implementing mTLS. Another internal PKI can be used provided the identity lifecycle and trust policy are clearly designed.

## 12. mTLS in a service mesh

A service mesh typically automates certificate issuance, establishes mTLS between sidecar/ambient proxies, and enforces policies between workloads.

A typical architecture:

- The control plane issues identities and trust bundles.
- Data plane proxies perform TLS handshakes.
- Proxies verify peer certificates.
- A policy engine or mesh authorization policy decides which workload may call which service.
- Telemetry records identities and connection outcomes.

### Advantages

- Reduces the need for every application to write custom TLS plumbing.
- Automated certificate rotation.
- Consistent policies across multiple services.
- Telemetry for workload identities and connections.
- Ability to enforce strict mTLS per namespace/service.

### Limitations

- Plaintext ports or bypass paths prevent mTLS from covering all traffic.
- A compromised proxy can expose or spoof identities within its scope of control.
- Overly broad policies still permit lateral movement.
- Control planes/trust bundles are high-privilege components.
- Applications must understand identity propagation when TLS terminates at a sidecar.
- Debugging certificates, trust bundles, and authorization policies can be complex.

Do not treat enabling "mesh mTLS" as complete zero trust. Verify all traffic paths, authorization policies, ingress/egress, service accounts, and bypass prevention.

## 13. Implementing mTLS in Java

Java JSSE supports TLS and client certificates via `KeyStore`, `TrustStore`, and `SSLContext`. Server and client configurations must clearly separate the application's own identity from the CAs used to verify peers.

### 13.1 Server requiring client certificates

Illustrative Spring Boot configuration example:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:tls/server-identity.p12
    key-store-type: PKCS12
    key-store-password: SERVER_KEYSTORE_PASSWORD
    trust-store: classpath:tls/client-ca-trust.p12
    trust-store-type: PKCS12
    trust-store-password: CLIENT_TRUSTSTORE_PASSWORD
    client-auth: need
~~~

Meaning:

- The key store holds the server certificate and private key the application uses to prove server identity.
- The trust store holds the accepted CAs/trust anchors used to verify client certificates.
- `client-auth: need` requires clients to present a valid certificate; `want` may allow clients without a certificate depending on the container/runtime, which is unsuitable when an endpoint mandates mTLS.
- Store passwords must come from a secret manager/environment injection and never be committed to repositories.

Property names and reload capabilities vary by framework/container version. Verify the configuration of your specific runtime.

### 13.2 Java HttpClient with SSLContext

Conceptual example loading client identity and trust store:

~~~java
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.net.http.HttpClient;
import java.security.KeyStore;
import java.time.Duration;

public final class MtlsClientFactory {

    private MtlsClientFactory() {
    }

    public static HttpClient create(
            KeyStore clientKeyStore,
            char[] keyPassword,
            KeyStore trustStore
    ) throws Exception {
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm()
        );
        kmf.init(clientKeyStore, keyPassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
        );
        tmf.init(trustStore);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);

        return HttpClient.newBuilder()
                .sslContext(sslContext)
                .connectTimeout(Duration.ofSeconds(5))
                .build();
    }
}
~~~

This is an illustrative skeleton. Production code requires secret management, selecting the right certificate alias when multiple identities exist, default hostname verification, timeouts, connection pooling, rotation/reloading, and TLS error handling. Never install a `TrustManager` that accepts all certificates and never disable endpoint identification.

### 13.3 Extracting the principal from the TLS peer

On the server, the framework/container may attach the peer certificate to the request context. The application should:

- Verify TLS client authentication succeeded.
- Retrieve the certificate chain from the container-protected TLS session/request attribute.
- Check SAN and map to an internal principal.
- Never read certificate identities from arbitrary headers.
- Separate the workload principal from user principals and delegated actors.
- Enforce authorization per endpoint/action/resource.

If TLS terminates at a reverse proxy, the backend may only use forwarded certificate identity when the proxy is authenticated, headers are overwritten, and bypass paths are blocked.

## 14. Combining mTLS with OAuth access tokens

mTLS and OAuth can complement each other:

- mTLS authenticates the connecting workload.
- An OAuth access token describes the permissions granted to the client or actor.
- The resource server checks both according to policy.

### Certificate-bound access tokens

OAuth Mutual-TLS Client Authentication and Certificate-Bound Access Tokens (RFC 8705) defines how a client authenticates using a certificate at the authorization server and binds the access token to that certificate.

The token can carry a confirmation claim referencing the certificate thumbprint, typically `x5t#S256` inside `cnf`. The resource server compares the TLS connection's certificate against the thumbprint bound in the token.

This makes stolen tokens harder to use from a client lacking the corresponding private key. However:

- Simultaneous theft of both token and private key remains dangerous.
- TLS termination must forward certificate binding reliably.
- The resource server must actually enforce the binding check.
- Tokens still require issuer, audience, expiry, scope, and authorization validation.
- Certificate rotation must be coordinated with token lifecycles.

### Do not confuse client authentication with user delegation

If a service calls an API on behalf of a user, use a token/delegation model expressing actor and subject. A client certificate only proves the calling workload, not that the user authorized the action.

## 15. Cross-trust-domain and multi-organization setups

A workload may call a service owned by a different organization. Both parties must agree on how to trust certificates and map identities.

Options:

- Shared trust anchor or approved PKI federation.
- Trust bundle federation per trust domain.
- Partner gateway/API with dedicated identities and certificates.
- OAuth client registration combined with mTLS and audience/scope.
- Explicit policy mapping between external principals and internal roles.

### Principles

- Do not trust every certificate from a public CA for all internal APIs.
- Trust bundles must be scoped by purpose and environment.
- External SAN/URIs do not inherently carry internal permission semantics.
- Partner identity mappings need explicit allowlists and owners.
- Maintain procedures to revoke trust if a partner is compromised or a contract ends.
- Monitor certificate expiry and CA changes before they impact production.

## 16. Common misconfigurations and threats

| Risk | How it happens | Mitigation |
| --- | --- | --- |
| **Client authentication optional** | Server allows clients without certificates even when mTLS is required. | Enforce mandatory mode and test handshakes without certificates. |
| **Trust-all certificates** | Client accepts any server certificate. | Use proper trust stores and hostname verification. |
| **Overbroad CA** | Any certificate from a large CA is treated as an internal workload. | Dedicated trust anchors, SAN policies, and issuer scoping. |
| **CN/string matching** | Principals assigned via substring or easily assumed CNs. | Use structured SANs, exact mapping, and trust domains. |
| **Private key leakage** | Keys stored in images, source control, or logs. | Secret manager/HSM, least privilege, rotate/revoke. |
| **Long-lived certificates** | Compromised credentials remain usable for a long time. | Short-lived certs, rotation, and revocation workflows. |
| **Stale trust bundle** | Old CAs remain accepted after removal. | Versioned bundles, rollouts, and propagation verification. |
| **Proxy header spoofing** | Backend trusts caller-supplied `X-Client-Cert`. | Proxy overwrites headers, authenticates hops, and blocks bypass. |
| **TLS termination gap** | Gateway authenticates client, but backend assumes direct client authentication. | Model each hop, integrity-protected identity propagation. |
| **No authorization** | Any workload with a valid cert calls any API. | Deny by default, service/action/resource policies. |
| **Connection pool identity mix** | Requests reuse connections authenticated with another certificate. | Pool isolation and connection reuse testing. |
| **Revocation not enforced** | Runtime skips CRL/OCSP or caches too long. | Verify runtime behavior, short-lived certs, and emergency denylists. |
| **Session resumption assumptions** | System assumes certificates are freshly validated on every resumed connection. | Check TLS/session ticket semantics and bound lifetimes. |
| **mTLS bypass paths** | Plaintext ports or network routes bypass proxies/meshes. | Inventory traffic paths, network policies, and strict mode. |
| **Overbroad service identity** | One service account shared across multiple workloads. | Distinct identities per workload/environment and least privilege. |

## 17. Monitoring and operating mTLS

mTLS must be operated as an identity lifecycle system, not just a one-time TLS toggle.

### Recommended telemetry

- TLS handshake successes/failures and standardized alert reasons.
- Certificate issuer, SAN principal, serial, or fingerprint per data policy.
- Expiration timestamp and days remaining.
- Trust bundle version.
- Client-auth mode and negotiated TLS protocol/cipher.
- Workload/service identity at each hop.
- Authorization decisions and policy versions.
- Rotation/revocation events and propagation lag.

Never log private keys, keystore passwords, or secrets. Public certificate data can still reveal topology and service naming, so restrict access to logs/metrics.

### Useful alerts

- Certificates nearing expiration without rotation.
- Unexpected certificates appearing from mismatched workloads/namespaces.
- Spikes in handshake failures due to unknown CA, expired certs, or SAN mismatches.
- Unscheduled trust bundle changes.
- An identity calling endpoints outside its baseline.
- Sudden connection spikes from a suspected compromised certificate.
- mTLS downgrades or traffic traversing plaintext paths.

### Compromised private key incident runbook

1. Identify the certificate, workload, trust domain, and blast radius.
2. Block or revoke the identity/key via the CA/control plane mechanism.
3. Issue a new key and certificate from a trusted source.
4. Update trust/revocation state and ensure propagation to peers.
5. Drain connections and session resumption state as applicable.
6. Audit requests made during the suspected compromise window.
7. Rotate related tokens/secrets if potentially exposed together.
8. Log audit records, notify the service owner, and monitor handshakes after containment.

Do not merely delete the certificate file on a pod and consider the incident closed; the private key may have been copied and used elsewhere.

## 18. Practical example: Learning Platform

Learning Platform runs Order API, Enrollment Service, Payment Service, and Notification Worker workloads in a cluster.

### Normal connections

1. Order API receives a request from an authenticated user.
2. Order API calls Enrollment Service over mTLS.
3. Enrollment Service verifies Order API's certificate chain, URI SAN, and workload identity.
4. Authorization policy permits Order API to check enrollment.
5. Order API calls Payment Service over a separate mTLS connection.
6. Payment Service verifies Order API's identity and validates access token/audience/scope if required by the API.
7. Notification Worker may only call the notification sending endpoint; it cannot call payment capture.

### Expired certificate

A replica of Order API fails to rotate its certificate on time. Handshakes to Enrollment Service fail due to certificate expiration. The system alerts, removes the replica from traffic, issues a new certificate, and re-verifies connectivity. Never disable certificate validation to temporarily restore service.

### Compromised workload

If Notification Worker's private key leaks, the security team revokes that identity, revokes the certificate, blocks the workload from continuing connections, and issues a fresh identity after rebuilding a clean environment. Other services continue to allow only allowlisted principals, so Notification Worker's certificate never grants permission to call Payment API.

### Gateway termination

If the API Gateway terminates mTLS from a client and opens a new mTLS connection to Order API, Order API directly authenticates the Gateway. If the original client identity is needed, the Gateway must pass the verified identity via a trusted mechanism; Order API must never trust headers from the Internet or unauthenticated callers.

## 19. Testing mTLS between services

| Scenario | Test approach | Expected outcome |
| --- | --- | --- |
| Valid client certificate | Connect using cert with valid CA, SAN, and EKU. | Handshake succeeds. |
| Missing client certificate | Connect to mTLS-required endpoint without sending a cert. | Handshake rejected. |
| Certificate from unknown CA | Use cert outside trust bundle. | Handshake rejected. |
| Expired certificate | Use expired leaf certificate. | Handshake rejected. |
| SAN mismatch | Use valid cert for a disallowed identity. | Authentication or authorization rejected per policy. |
| Wrong EKU | Use server-auth-only cert as client. | Rejected by certificate purpose validation. |
| Wrong server hostname | Client calls endpoint with mismatched SAN. | Client rejects server certificate. |
| Mismatched private key | Pair certificate with a different key. | Fails possession proof; handshake fails. |
| Chain missing intermediate | Omit required intermediate CA. | Behaves per chain-building policy; never silently trust leaf. |
| Certificate rotation | Issue new cert and shift traffic. | New connections use new identity; old cert retired cleanly. |
| Revoked certificate | Mark serial/fingerprint revoked per supported mechanism. | Peer rejects per revocation policy and SLA. |
| Trust bundle rotation | Add new CA, overlap, then remove old CA. | No unplanned outage; old CA untrusted on schedule. |
| CN spoofing | Use familiar CN with invalid SAN. | Principal is not granted based on CN. |
| Proxy header spoofing | Send forged `X-Client-Cert`/`X-Forwarded-Client-Cert`. | Proxy overwrites; backend ignores client-supplied values. |
| Direct backend bypass | Call backend bypassing gateway/mesh. | Network/policy blocks if architecture requires proxy mediation. |
| Authorization mismatch | Valid cert calls unauthorized action. | TLS may succeed; API returns deny. |
| Cross-tenant identity | Use tenant A workload identity to call tenant B resources. | Authorization denies. |
| Connection pooling | Share pool across multiple identity contexts. | Zero connection identity leakage. |
| Session resumption | Attempt TLS resumption after cert revocation or trust change. | Behaves per ticket lifetime/invalidation policy. |
| Service mesh strict mode | Call service from a non-mTLS workload. | Traffic rejected. |
| Plaintext bypass | Probe secondary ports or non-mTLS routes. | No out-of-policy bypass paths. |
| Private key compromise drill | Revoke test key and issue new key. | Old connections blocked within SLA; new key works. |
| Control plane outage | Make CA/identity agent unavailable in lab. | Workloads act per availability policy; never downgrade to plaintext. |

## 20. Implementation checklist

- [ ] Distinct workload identities defined per service, environment, and required tenant.
- [ ] Certificates carry profile-compliant SANs; never rely on CN or substring matching.
- [ ] EKU/Key Usage match client/server authentication.
- [ ] Both client and server verify chains, validity, purpose, and peer identity.
- [ ] Server hostname verification is enabled.
- [ ] Server mandates client certificates on endpoints requiring mTLS.
- [ ] Trust bundles are scoped by trust domain, CA, and environment.
- [ ] Private keys are protected, never committed to source/images/logs, and never shared unnecessarily.
- [ ] CA issuance workflow, short-lived certificates, and automated rotation exist.
- [ ] Revocation/emergency containment exists and runtime CRL/OCSP limits are understood.
- [ ] Connection pools, TLS contexts, and session resumption are handled during rotation/revocation.
- [ ] Authorization is separated from certificate authentication and enforces least privilege.
- [ ] Gateway/sidecar termination is modeled per hop.
- [ ] Forwarded identities are trusted only from authenticated proxies with overwritten headers.
- [ ] No out-of-policy plaintext or bypass paths exist.
- [ ] OAuth/token delegation is used when expressing permissions or user actors.
- [ ] Telemetry covers handshakes, identities, expiry, trust bundles, and authorization.
- [ ] Runbooks exist for compromised CAs, private keys, certificates, or trust bundles.
- [ ] Tests cover missing/invalid/expired certificates, SAN/EKU, rotation, revocation, proxies, and multi-region setups.

## 21. Self-check

**Q1.** How does mTLS differ from standard TLS?

**A:** Standard TLS usually authenticates the server to the client; mTLS requires both client and server to prove identity with certificates and corresponding private keys.

**Q2.** Does a valid certificate automatically grant permission to call all internal APIs?

**A:** No. A certificate authenticates the peer via PKI. Authorization must still check principal, endpoint, action, resource, tenant, and policy.

**Q3.** Why should SAN be used instead of relying on CN?

**A:** SAN provides typed identifiers used for service identity/hostnames per profile. CN should not be the primary identity source and can lead to ambiguous mappings.

**Q4.** How do a trust store and a key store differ?

**A:** A key store holds the workload's own private key/certificate identity; a trust store holds CAs/trust anchors used to verify peers.

**Q5.** If TLS terminates at a gateway, has the backend authenticated the original client?

**A:** Not necessarily. The backend directly authenticates the gateway on the second hop. The original client can only be trusted if the gateway forwards the verified identity via an integrity-protected mechanism and the backend blocks bypass paths.

**Q6.** Why doesn't mTLS replace OAuth access tokens in every scenario?

**A:** mTLS proves the workload on a connection; access tokens can express audience, scope, delegation, and granted permissions. Both mechanisms address different layers.

**Q7.** What risk do short-lived certificates reduce?

**A:** They reduce the window during which a compromised certificate can be used and reduce dependence on revocation propagation. They still require reliable issuance/rotation and emergency containment.

**Q8.** Should internal APIs accept any certificate signed by a public CA?

**A:** No. Trust anchors must be scoped by purpose, environment, and identity policy; certificates need proper SAN/EKU and explicit mapping.

**Q9.** Does enabling mTLS in a service mesh mean zero trust is complete?

**A:** No. You still need workload/action/resource authorization, control plane protection, verification of all traffic paths, bypass prevention, and identity lifecycle management.

**Q10.** When a workload's private key is compromised, is deleting the pod sufficient?

**A:** No. The key may have been copied. You must revoke the identity/certificate, issue new keys, drain connections, check tokens/sessions, and investigate activity during the exposure window.

## Key takeaways

**Service-to-service mTLS** provides mutual authentication using certificates and proof of private keys over a TLS channel. It delivers verifiable workload identities via trust chains, SAN, EKU, and trust domains. However, mTLS only authenticates the peer of a connection; API call permissions still require separate authorization by service, action, resource, and tenant.

A secure deployment requires clear PKI and private-key lifecycles, short-lived certificates/rotation, revocation, scoped trust bundles, hostname verification, proper handling of gateway/sidecar TLS termination, and protected identity propagation. In Java or a service mesh, verify mandatory client-auth, connection pooling, session resumption, and all bypass paths. **Workload identity is only trustworthy when issuance sources, certificates, private keys, trust policies, and business permissions are controlled across the entire lifecycle.**

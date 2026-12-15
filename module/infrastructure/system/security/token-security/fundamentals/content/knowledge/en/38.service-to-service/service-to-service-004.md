# mTLS (Mutual TLS) in Service-to-Service Communication

> **Chapter:** Service to service  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Scope:** Trust models and secure token lifecycles; distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; authentication and authorization in OAuth 2.0/OIDC; data protection, preventing token theft and replay.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **mTLS** is, how it differs from standard TLS, and how it authenticates **workload/service** identities.
2. Describe how two services establish a TLS session, validate certificates, check trust chains, and prove private key possession.
3. Distinguish **connection authentication via mTLS** from **API authentication and authorization via access tokens**, scopes, audiences, and claims.
4. Configure an mTLS model for Java/Spring Boot, and test valid connections alongside common failure modes.
5. Identify risks from overly broad trusted CAs, improper certificate issuance and rotation, TLS termination at proxies, service mesh bypasses, or trusting client-supplied headers.
6. Understand when mTLS can **bind access tokens to certificates** to mitigate the reuse of stolen tokens.

## 1. What Is mTLS?

**TLS (Transport Layer Security)** provides an encrypted connection, integrity protection, and typically authenticates the **server** through a digital certificate. When a client calls an HTTPS endpoint, the client verifies the server's certificate, but the server may not require a client certificate.

**Mutual TLS (mTLS)** adds authentication requirements for **both sides** of the TLS connection:

- **Service A (client)** verifies **Service B's (server)** certificate to ensure it is connecting to the exact trusted endpoint.
- **Service B** requests **Service A's** certificate, validates that certificate, and verifies proof that Service A possesses the corresponding private key.
- After a successful TLS handshake, both parties exchange HTTP/gRPC traffic over an encrypted, integrity-protected session.

Example: the **payment** service calls **order** over a TLS connection. The order service only accepts workloads carrying registered identities permitted to call the appropriate APIs.

~~~mermaid
flowchart LR
    A["Payment Service<br/>client certificate<br/>private key A"] <-->|"Two-way TLS handshake<br/>identity verification + encryption"| B["Order Service<br/>server certificate<br/>private key B"]
    CA["CA / Workload PKI<br/>issues certificates"] -.-> A
    CA -.-> B
    B --> P["Authorization policy<br/>what is payment allowed to call?"]
~~~

mTLS is commonly used in **service-to-service** communication, between workloads in Kubernetes, microservice architectures, connections to message brokers, or databases supporting TLS client certificates. mTLS is also used at certain OAuth 2.0 endpoints for client authentication.

### Quick Comparison

| Aspect | Standard TLS (HTTPS) | mTLS |
|---|---|---|
| Server proves identity to client | Yes, when the client properly validates the server certificate | Yes |
| Client proves identity via TLS certificate | Generally not required | Yes, when the server requires a client certificate |
| Connection encryption and integrity | Yes | Yes |
| Knows which **end user** is acting | Not automatically | Not automatically |
| Knows which **business actions** the client may perform | Not automatically | Not automatically |
| Can replace scope/audience or object-level authorization checks | No | No |

**Core takeaway:** mTLS confirms *which workload* is on the other end of a connection; it does not implicitly confirm *which user* initiated an operation, or which specific resources that workload is allowed to read or modify.

## 2. How Does mTLS Work?

### 2.1. Certificates, Private Keys, and Trust Anchors

An mTLS deployment typically involves the following components:

- **X.509 certificate:** contains the public key alongside identity fields, validity period, issuer, extensions, and CA signature.
- **Private key:** held exclusively by the owning workload to prove certificate possession. Never transmit private keys to peers.
- **CA (Certificate Authority):** issues certificates and establishes the root for signature chain verification. Systems may use an internal CA dedicated to workloads.
- **Trust store / trust bundle:** list of CA certificates trusted when verifying peers.
- **Identity in SAN (Subject Alternative Name):** DNS SAN for hostname identification; URI SAN can hold workload identities such as SPIFFE IDs.
- **Authorization policy:** maps verified certificate identities to lists of permitted services and operations.

Example workload identity as a URI SAN:

~~~text
spiffe://prod.example/ns/payments/sa/payment-api
spiffe://prod.example/ns/orders/sa/order-api
~~~

In this example, the server can require the caller to carry the exact **payment-api** identity rather than accepting any client with a certificate signed by the same CA. The URI value must be issued and verified under system rules; merely reading the URI string without verifying the certificate is insufficient.

### 2.2. TLS Handshake Sequence

Simplified flow with **TLS 1.3**:

1. The client sends **ClientHello** proposing TLS parameters. The server responds with **ServerHello**; both sides establish session keying material.
2. The server sends its certificate and proof of private key possession; if mTLS is required, the server sends **CertificateRequest**.
3. The client validates the certificate chain, server identity in SAN, validity window, key usage, and policy constraints.
4. The client sends its certificate and a **CertificateVerify** message proving possession of the private key; the server verifies the certificate and that proof.
5. Both sides finish the handshake with **Finished** messages; only after an accepted session is established does the application exchange data.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Payment Service (client)
    participant B as Order Service (server)
    A->>B: ClientHello
    B-->>A: ServerHello, CertificateRequest,<br/>Server Certificate + proof, Finished
    Note over A: Verify server certificate<br/>and exact target identity
    A->>B: Client Certificate + proof, Finished
    Note over B: Verify client certificate<br/>and caller identity
    A->>B: HTTPS/gRPC request over authenticated session
    B-->>A: TLS-protected response
~~~

This diagram is conceptual and does not depict every TLS 1.3 message. Exact ordering also depends on the TLS version and handshake mode.

A **successful handshake** proves connection authentication under the current TLS configuration. A cryptographically valid certificate is **not yet** an application authorization decision. For example, a financial reporting service and the payment service may both hold valid certificates from the same CA, yet only the payment service is allowed to call the payment-creation endpoint.

### 2.3. What Does Certificate Validation Include?

At a minimum, address:

- **Chain validation:** the certificate is signed by a valid chain up to a system-trusted anchor; never enable options that disable certificate verification.
- **Time validity:** the certificate is valid at verification time, with synchronized system clocks.
- **Intended usage:** verify appropriate **Key Usage** and **Extended Key Usage** such as **serverAuth** or **clientAuth** according to role; do not arbitrarily bypass policies.
- **Peer identity:** clients must verify DNS/IP SANs matching the called hostname; servers must verify CA-issued workload identities per policy, typically based on a specific URI SAN or DNS SAN.
- **Revocation / lifecycle:** apply revocation checks where available, or short-lived certificates with automated renewal and rapid access cutoffs; understand that TLS stacks do not automatically enforce every revocation policy.
- **Cryptographic configuration:** use approved TLS versions, cipher suites, key sizes, and trust stores.

Do not extract identities from HTTP headers like **X-Service-Name** or **X-Client-Cert** that Internet clients can forge. If TLS terminates at a proxy and the proxy must forward client certificate information to a backend, strip any inbound headers of that name, authenticate the peer at the proxy, and protect both the forwarding channel and the proxy's identity.

## 3. Which Trust Boundaries Does mTLS Establish?

Assume three services: **frontend**, **payment**, and **order**.

~~~mermaid
flowchart LR
    F["Frontend<br/>user session/access token"] -->|HTTPS| P["Payment Service"]
    P -->|"mTLS: payment -> order<br/>OAuth access token per design"| O["Order Service"]
    X["Unknown Service<br/>untrusted certificate"] -.->|"Not authenticated"| O
    L["Other internal Service<br/>valid certificate, wrong permissions"] -.->|"403 / policy deny"| O
~~~

Distinguish three security questions:

1. **Is it the right peer?** TLS verifies the endpoint based on certificates, chain, SAN, and private-key proof.
2. **Which workload is the peer?** The system maps the verified certificate identity to a trusted service or service account.
3. **What is the peer allowed to do?** Authorization policies evaluate workload identity, method, route, resource, scope, tenant, and user context (if present).

For instance, Order Service may accept mTLS connections from Payment Service while allowing only **POST /orders/{id}/capture** and disallowing order deletion. If the same API handles requests on behalf of a user, the application must also check that user's permissions.

### Workload Identity vs. User Identity

| Component | Answers the Question | Example |
|---|---|---|
| Workload mTLS certificate | Which service/workload is the connection coming from? | payment-api in production |
| OAuth 2.0 **access token** | Who or which client is authorized to call which resource? | **aud=orders-api**, **scope=orders.capture** |
| **sub** claim after token validation | Who is the subject of the token? | user-123 or payments-service |
| OIDC **ID token** | What does the OIDC client know about the user sign-in event? | User authentication at the application |
| **Refresh token** | Under which policy can the client request a new access token? | Used at the token endpoint; never sent as a business credential |
| Authorization in Order Service | Can this specific order be modified? | Check owner/tenant/order state |

mTLS and access tokens complement each other. With the **client credentials grant**, the token can represent the service itself. With **on-behalf-of / token exchange** or other delegation flows, the token can carry user context; the backend must clearly understand the subject type and granted permissions.

## 4. Combining mTLS with OAuth 2.0 and Token Security

Three distinct usages are frequently conflated:

### 4.1. mTLS for Transport Channel Protection Between Services

Service A calls Service B over mTLS. This enables both peers to authenticate each other and protects data in transit.

If Service A also sends a **Bearer access token**, that token remains an application-layer credential. The resource server must validate the token and check **iss**, **aud**, expiration, scope, tenant constraints, and authorization requirements. An mTLS connection does not by itself verify JWT claims.

### 4.2. mTLS for OAuth Client Authentication at the Authorization Server

Per **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens (RFC 8705)**, an authorization server can authenticate an OAuth client via its mTLS certificate when calling appropriate endpoints such as the token endpoint. This is a **client authentication** option, distinct from using a client secret.

Example: the payment service requests an access token at the token endpoint over mTLS. The authorization server maps the verified certificate to the registered OAuth client. This proves the registered client's identity, but **does not automatically** make the resulting access token certificate-bound at the resource server.

### 4.3. Certificate-Bound Access Tokens to Prevent Stolen Token Reuse

In the **certificate-bound access token** model, the authorization server binds an access token to a specific client certificate. The resource server accepts the token only when the caller proves possession of the private key for that **exact certificate** via mTLS.

Example **cnf** (confirmation) claim in an illustrative JWT access token:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "payment-service",
  "aud": "orders-api",
  "scope": "orders.capture",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "<base64url-SHA256-thumbprint-of-client-certificate>"
  }
}
~~~

In practice, the JWT must be properly signed and fully validated per policy; the JSON above is illustrative only. For opaque tokens, binding information can be supplied via **token introspection**.

The resource server performs both sets of checks:

1. **Token validation:** token is active/valid, right issuer, audience, expiration, scope, subject, and policy.
2. **Certificate binding:** compute the SHA-256 thumbprint of the client certificate authenticated on the mTLS connection; compare it for an exact match with the token's **cnf.x5t#S256** value.

~~~mermaid
sequenceDiagram
    participant P as Payment Service
    participant AS as Authorization Server
    participant O as Order Service
    P->>AS: mTLS + client authentication + token request
    AS-->>P: Access token bound to P's certificate
    P->>O: mTLS + Authorization: Bearer token
    Note over O: Validate token and scope/audience<br/>Compare cnf against P's cert on TLS
    O-->>P: Accept when both are valid
~~~

If an attacker obtains only the token and calls from a connection lacking the corresponding private key, the resource server must reject it. However, if both the **private key** and token are compromised, or the resource server skips the binding check, this protection fails to deliver the expected safeguard.

**Note:** Using HTTPS/mTLS for transport **does not imply** access tokens are sender-constrained. You must explicitly configure bound token issuance and enforce binding verification at the resource server.

## 5. Architectural Options for Deploying mTLS

| Architecture | Where Client Certificate Is Verified | What Must Be Checked |
|---|---|---|
| **Direct mTLS between App A and App B** | App B's TLS stack | Certificate chain, SAN identity, API call policy |
| **Ingress / reverse proxy terminates mTLS** | Edge proxy | Backend must trust only valid proxies, secure proxy->backend channel, sanitize headers |
| **Service mesh (sidecar/proxy)** | Service mesh proxy | Enforced mTLS mode, workload identity, authorization policies, and bypass paths |
| **API gateway verifies mTLS and bearer tokens** | Gateway or dedicated auth layer | Backend can verify tokens independently or receive verified context over a trusted channel |

In a service mesh model, App A may connect to its local proxy over a different protocol while **mTLS occurs between proxies**. You must then distinguish the cryptographic peer identity of the proxy from the workload identity issued/represented by the mesh. Do not loosely claim that every application process directly holds the mTLS private key.

If a proxy terminates TLS and calls the backend over plaintext HTTP, security of the downstream segment depends on internal networking and policies. When end-to-end protection or crossing trust domains is required, authentication and protection must apply on each hop.

### A Broad Trust Bundle Is Not an Authorization Policy

Suppose an internal CA issues certificates to 50 services. If Order Service only verifies whether a certificate is “signed by the CA”, all 50 services can pass TLS client authentication. Policies must also restrict **URI SAN / service account / trust domain** allowed to call each API.

Do not rely solely on self-declared **Common Names (CN)** or arbitrary labels to make authorization decisions; modern identifiers should reside in appropriate SAN fields controlled by the CA. Even with a valid certificate, having the right identity does not guarantee the caller is authorized to operate on all data.

## 6. Implementation Example with Java / Spring Boot

This example illustrates an **Order Service** exposing a TLS endpoint on port **8443** and requiring client certificates. Assume the following are provisioned:

- **order-server.p12:** PKCS#12 containing Order Service's certificate and private key.
- **trusted-client-ca.p12:** trust store containing CAs allowed to verify clients.
- Payment Service has **payment-client.p12**, a separate private key, and a trust store to verify the server certificate.
- The server's SAN matches hostname **orders.internal.example**; the client certificate contains a registered workload identity.

### 6.1. Server Configuration Requiring a Client Certificate

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/etc/security/tls/order-server.p12
    key-store-type: PKCS12
    trust-store: file:/etc/security/tls/trusted-client-ca.p12
    trust-store-type: PKCS12
    client-auth: need
~~~

**client-auth: need** requires clients to present a certificate accepted by the TLS stack; requests without an appropriate certificate usually fail during the TLS handshake and never reach controllers.

In Spring Boot, keystore/truststore passwords must be supplied via secure configuration mechanisms such as environment variables **SERVER_SSL_KEY_STORE_PASSWORD**, **SERVER_SSL_TRUST_STORE_PASSWORD**, or suitable secret mounts; never commit real passwords to Git. Exact property/environment mappings should be verified against your Spring Boot version and configuration mechanism.

**The TLS configuration above only handles certificate authentication at the transport layer.** To enforce a policy like “only `payment-api` may call capture”, the application or gateway/service mesh must still extract the verified identity from the certificate and enforce authorization. Never treat all CA-trusted certificates as having equal permissions.

Conceptual authorization logic example:

~~~text
authorize(request, verifiedTlsPeer):
    if verifiedTlsPeer has no validated client certificate:
        deny connection

    workloadId = identityFromVerifiedSan(verifiedTlsPeer.certificate)
    if workloadId != "spiffe://prod.example/ns/payments/sa/payment-api":
        deny request

    if request.method == "POST" and request.path matches "/orders/*/capture":
        allow only after business authorization checks
    else:
        deny request
~~~

The snippet above is **pseudocode**: `identityFromVerifiedSan` must extract the certificate from the verified TLS handshake result, never from headers self-submitted by the caller. Endpoints may also require access tokens, scopes, and object-level permission checks.

### 6.2. Java HTTP Client Sending an mTLS Certificate

A Java application can load a **KeyStore** containing the client private key and a **TrustStore** containing the server's trusted CA, then create an **SSLContext** for the HTTP client:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

class MtlsClientExample {
    static KeyStore loadStore(Path file, char[] password) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(file)) {
            store.load(in, password);
        }
        return store;
    }

    static HttpClient newMtlsHttpClient(
            Path clientKeystore, char[] clientPassword,
            Path serverTruststore, char[] trustPassword
    ) throws Exception {
        KeyManagerFactory keyManagers =
                KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(loadStore(clientKeystore, clientPassword), clientPassword);

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(loadStore(serverTruststore, trustPassword));

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
                keyManagers.getKeyManagers(),
                trustManagers.getTrustManagers(),
                new SecureRandom()
        );
        return HttpClient.newBuilder()
                .sslContext(sslContext)
                .build();
    }

    static String fetch(HttpClient client) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://orders.internal.example:8443/api/health"))
                .GET()
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString()).body();
    }
}
~~~

This snippet demonstrates **creating and using** an mTLS HTTP client, omitting secret provisioning, timeouts/retries, metrics, and long-lived HTTP client lifecycle management. Never disable **hostname verification**, never build a **TrustManager** that accepts all certificates, and never hardcode private keys/passwords. In production, manage certificates and secrets through an approved platform.

### 6.3. Manual Testing with curl

~~~bash
# Valid: includes server CA to verify server and client cert/key for client authentication.
curl -v \
  --cacert ./server-ca.pem \
  --cert ./payment-client.crt \
  --key ./payment-client.key \
  https://orders.internal.example:8443/api/health

# Missing client certificate: must fail during mTLS handshake if server sets client-auth=need.
curl -v --cacert ./server-ca.pem \
  https://orders.internal.example:8443/api/health

# Spoofing service name via HTTP header must not grant extra permissions.
curl -v \
  --cacert ./server-ca.pem \
  --cert ./other-service.crt \
  --key ./other-service.key \
  -H "X-Service-Name: payment-api" \
  https://orders.internal.example:8443/api/health
~~~

If **other-service**'s certificate is also signed by the same trusted CA, the TLS handshake **may succeed**; at that point, the authorization layer must recognize that the service identity is not permitted and reject the request. If the server only implements TLS authentication without applying an identity policy, the third test will expose that gap.

Never add `-k / --insecure` to standard test commands because it bypasses server certificate verification, invalidating conclusions about mutual authentication.

## 7. Certificate Lifecycle and Secure Operations

mTLS relies heavily on PKI processes. An environment with valid certificates on day one can still suffer outages or security risks from simultaneous expirations, shared private keys, or failed rotations.

### 7.1. Provisioning

1. Authenticate the workload requesting a certificate—for example, via workload attestation, Kubernetes service account, or an equivalent trusted identity issuer.
2. Generate private keys in a managed location, restricting human and process access.
3. CA issues certificates with accurate **SANs**, proper intended usage, and sufficiently short lifetimes per policy.
4. Distribute certificates, private keys, and trust bundles via secret management or a workload identity system.
5. Services use certificates to establish mTLS; receivers evaluate verified identities alongside authorization policies.

### 7.2. Renewal and Rotation

- **Auto-renew before expiry** to avoid outages; use short-lived certificates when infrastructure supports automation.
- Support **overlapping trust bundles** during CA rotation, allowing services A/B to transition within a controlled window.
- Re-initialize TLS connections or trigger runtime certificate reloading so new certificates actually take effect; for long-lived connection pools, understand connection lifecycles.
- Monitor certificate expiration, handshake errors, rotation coverage, and rejected identities.
- Separate certificates/private keys per workload and environment; avoid reusing a single client cert across services.

### 7.3. Revocation and Handling Compromised Private Keys

If Payment Service's private key is compromised, whoever holds the key can impersonate the workload over mTLS until response actions take effect. Mitigations typically include **rotating keys/certificates**, updating permissions/trust, isolating workloads, revoking where mechanisms actually support it, and investigating access. **CRL/OCSP** can help in certain ecosystems, but are not enabled or checked by default across all mTLS applications and proxies. Short-lived certificates limit the abuse window but do not replace emergency access cutoff capabilities.

**Never place private keys, token contents, refresh tokens, or keystore passwords into logs, metrics, message queues, or container images.** Enforce least-privilege access to secrets and prefer automated, audited issuance mechanisms.

## 8. Misconfigurations and Remediations

| Mistake | Potential Consequence | Remediation |
|---|---|---|
| Enabling HTTPS only without requiring client certs | Cannot authenticate calling workloads via TLS | Enable **client-auth: need** on the proper mTLS ingress/endpoint |
| Trusting any CA-signed cert without an identity policy | Other internal services can call APIs without authorization | Enforce specific SAN identity checks + authorization |
| Disabling hostname/certificate verification on the client | Risk of connecting to wrong endpoints or MITM attacks | Verify server chain and hostname |
| Issuing the same client cert/private key to multiple services | Cannot distinguish callers; widens key-compromise blast radius | Issue distinct identities and keys per workload |
| Trusting external **X-Client-Cert** headers | Forged headers can mislead backend identity checks | Proxies must sanitize; backends trust only authenticated channels |
| Proxy terminates mTLS while backend stays public | Policy enforcement at proxy can be bypassed | Restrict ingress, authenticate every hop, block direct paths |
| Service mesh allows plaintext fallback | Requests can traverse non-mTLS paths | Enforce strict mode and block bypasses at infrastructure level |
| Checking mTLS only while skipping OAuth token audience/scope | Legitimate workloads can still call wrong resources | Validate tokens and business permissions independently |
| Failing to rotate certs or CAs | Expirations cause outages; compromised keys persist | Automate renewal, monitor, and rehearse CA rotation |
| Assuming mTLS automatically binds bearer tokens to certs | Stolen tokens can still be replayed at other endpoints | Use certificate-bound tokens and verify **cnf** when needed |

### Failure Scenario: TLS Termination and Forged Headers

~~~text
Internet client
  |
  | X-Client-Cert: "payment-api"   <-- self-forged value by client
  v
Gateway (terminates mTLS)
  |
  | proxy preserves client-supplied X-Client-Cert
  v
Order Service
  |
  +--> trusts header, misidentifies caller as payment-api
~~~

To stay safe, the gateway must **strip all client-supplied versions of caller headers**, derive identity from the verified TLS peer certificate, and create new context only if required by the backend contract. The backend must authenticate the gateway via an appropriate channel or workload identity; when end-to-end identity proof is needed, consider signed assertions with explicit audience and lifetime. **Trusting headers solely because requests arrive from an internal IP** is insufficient when multiple network paths exist or a workload is compromised.

## 9. Security Testing for mTLS and Access Tokens

Build a realistic test matrix for each environment (local/staging/production):

| Test Case | Expectation |
|---|---|
| Client has valid CA cert, valid SAN, and valid endpoint permissions | TLS handshake and request succeed |
| Client **lacks cert** when server requires it | TLS handshake fails, typically with no HTTP status code |
| Client presents cert issued by untrusted CA | TLS handshake is rejected |
| Expired or not-yet-valid cert | Rejected per certificate validation policy |
| Server cert SAN mismatches hostname | Client rejects connection |
| Client has valid CA cert but **wrong workload identity** | May pass TLS, must be rejected by authorization |
| Client has valid cert but request lacks required scope/token | API rejects per application policy, typically 401/403 |
| JWT token has **aud** for a different resource server | Token validation fails |
| Token has **cnf** but client uses a different certificate | Certificate-binding check fails |
| Client spoofs **X-Client-Cert** / **X-Service-Name** | Identity remains unchanged; policy still enforced |
| Direct call bypassing gateway/mesh | Unreachable or rejected by equivalent authentication layer |
| Certificate rotation, CA rotation, or connection restart | Safe transition without unplanned connection drops |

During TLS failures, clients may receive errors like **certificate required**, **bad certificate**, **unknown ca**, or **handshake failure**; exact messages vary by TLS implementation. Do not expect HTTP **401** for all certificate errors, as the application may never receive the request. **401** and **403** apply at the HTTP layer after the connection is established.

An API using both JWTs and mTLS must independently test both systems: **TLS peer identity** at the connection layer and **token principal/scope/audience** at the request layer. Receiving **200 OK** in one test does not prove both authentication paths work: add negative test cases for every condition.

## 10. When Should You Use mTLS?

mTLS is especially well suited when:

- You need **mutual workload authentication** between services where internal networks may host many callers.
- You want a standardized **service identity** to enforce east-west communication policies across gRPC, HTTP APIs, brokers, or sensitive data stores.
- You already operate a reliable **PKI / certificate rotation** system or service mesh for identity operations.
- You need **OAuth 2.0 mTLS client authentication** or **certificate-bound access tokens** to reduce bearer token theft risk.

mTLS must be designed alongside network routing, identity verification, certificate lifecycles, and authorization policies. Without key/certificate management or clear proxy boundaries, merely “turning on mTLS” can cause frequent connection failures without addressing access control.

### Questions to Ask Before Enabling mTLS in Production

1. How are workload identities issued and mapped from SANs? Who is authorized to issue those identities?
2. Which CAs are in the trust bundle? Which services share trust in that CA, and are their permissions strictly bounded?
3. Do clients verify the server's exact **hostname/SAN**? Does the server enforce policies for the exact client workload?
4. Does mTLS terminate at the app, ingress, or service mesh? Are there any bypass paths or plaintext hops?
5. For OAuth-protected APIs, which layer checks **issuer**, **audience**, **scope**, **exp**, and **subject**?
6. If issuing **certificate-bound access tokens**, does the resource server match **cnf.x5t#S256** against the actual TLS certificate?
7. How are certificates renewed, CAs rotated, access revoked/cut off, and events monitored?
8. Have you tested missing certs, wrong CAs, wrong SANs, valid certs with wrong permissions, stolen tokens, and cert-binding mismatches?

## 11. Knowledge Summary

**mTLS** enables both sides of a TLS connection to mutually authenticate using certificates and proof of private key possession while protecting connection contents. It is a vital foundation for **service-to-service trust**, yet still requires **per-workload authorization**, access-path controls, and certificate issuance/rotation processes.

In token security systems, keep responsibilities distinct:

- **mTLS:** authenticates peers at the connection layer.
- **JWT or opaque access tokens:** carry or reference authorization details that must be verified for issuer, audience, expiration, and scope.
- **OAuth 2.0 mTLS client authentication:** authenticates OAuth clients at the authorization server.
- **Certificate-bound access tokens:** bind access token usage to a client certificate's private key and require the resource server to verify the binding.
- **Business authorization:** decides which actions a workload or user may perform on specific resources.

A valid mTLS connection is **proof of an authenticated peer**, not an unconditional license to access every API or piece of data.

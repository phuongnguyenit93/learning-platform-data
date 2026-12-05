# CA Certificates, TLS, and Server Verification

## Lesson Objectives

When a Spring application or Kubernetes client calls the Kubernetes API over HTTPS, the connection is only secure when the client properly verifies the server and trust chain. Knowing the API Server address or holding a ServiceAccount token is not enough. The client must also trust the right CA, check the server hostname in the certificate, use an appropriate TLS version, and handle certificate rotation.

This lesson belongs to the **Kubernetes API Connectivity** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, as well as practicing RBAC authorization, configuration updates, Pod health monitoring, and selecting only the Spring Cloud Kubernetes features truly needed for deployment.

After this lesson, you will be able to:

- Distinguish between CA, server certificate, private key, truststore, and client credentials.
- Describe the TLS handshake between an application and the Kubernetes API Server.
- Differentiate in-cluster connectivity from out-of-cluster connectivity.
- Inspect hostname, SAN, chain, and certificate validity dates.
- Configure trust properly for a Java client without disabling server verification.
- Separate TLS errors from token, RBAC, DNS, and NetworkPolicy errors.
- Prepare a rotation plan for CA or server certificates.

## 1. Why Does Kubernetes API HTTPS Need Proper Understanding?

The Kubernetes API Server is typically accessed over HTTPS. When an application sends a request:

    Spring application
        → DNS or API Server address
        → TLS handshake
        → certificate verification
        → HTTP request with authentication
        → Kubernetes API Server

There are at least three distinct layers of protection:

| Layer | Question | Example Errors |
| --- | --- | --- |
| DNS and network | Can the client reach the right endpoint? | timeout, connection refused |
| TLS | Can the client verify the right server? | unknown CA, hostname mismatch, expired |
| Authentication and authorization | Does the server recognize and permit the identity? | 401, 403 |

A valid token cannot fix an unknown CA error. A right CA does not grant RBAC permissions. Valid DNS does not guarantee the certificate has a SAN matching the hostname. When diagnosing issues, keep these three layers separate.

## 2. Components in the Trust Chain

### 2.1. Certificate Authority

A CA is an entity that uses a private key to sign certificates. The client trusts the CA via a truststore or CA bundle. If the server certificate is signed by a CA the client does not trust, the TLS handshake fails.

A trust chain may look like:

    Root CA
        → Intermediate CA
            → Kubernetes API Server certificate

Clients typically need to trust the root or appropriate CA per policy. The server must send all required intermediate certificates if the chain demands them.

### 2.2. Server Certificate

The server certificate contains a public key, subject, validity period, issuer, and Subject Alternative Name (SAN). It proves the endpoint is presenting an identity signed by the CA.

The client checks:

- whether the signature chains back to a trusted CA;
- whether the certificate is still within its validity window;
- whether the target hostname is present in the SAN;
- whether key usage and extended key usage are appropriate;
- whether the chain is complete.

Common Name should not be treated as a substitute for SAN in modern designs. The hostname must appear in the SAN in the exact DNS or IP form the client uses.

### 2.3. Server Private Key

The server private key must stay on the API Server or the TLS termination component. Clients do not need and must never receive the server's private key to call the API. If any document instructs copying the server private key into an application, that is a red flag to stop and review the design.

### 2.4. Truststore and CA Bundle

A truststore holds the CA certificates that a client uses to verify servers. A CA bundle can be a PEM file containing multiple certificates. Java typically uses JKS or PKCS12 truststores, though HTTP client libraries may also accept PEM directly.

A truststore does not contain tokens. It answers "which CAs do I trust?", whereas a token or client certificate answers "who am I?".

## 3. High-Level Overview of the TLS Handshake

An HTTPS handshake typically proceeds as follows:

1. The client sends ClientHello with supported TLS versions and cipher suites.
2. The server sends ServerHello and the server certificate chain.
3. The client verifies the chain, validity dates, SAN, and key usage policies.
4. Both sides establish session keys.
5. The HTTP request travels inside the encrypted channel.
6. The Kubernetes API Server authenticates the token, client certificate, or other credentials.
7. RBAC and admission policies decide what the request is allowed to do.

TLS protects transport confidentiality and integrity. TLS server authentication tells the client which server it is talking to. TLS does not decide whether a user can `get` a ConfigMap or `watch` an EndpointSlice; that is authentication and authorization.

## 4. In-Cluster Connectivity

### 4.1. API Server Service DNS

Pods running inside a cluster typically use the Kubernetes API endpoint provided via cluster Service and DNS. Specific names depend on cluster configuration and client libraries. Applications should not hard-code a guessed hostname if the client already provides in-cluster configuration.

In-cluster configuration typically obtains:

- API server host and port from the environment or client mechanism;
- CA bundle from a mounted filesystem path;
- ServiceAccount token from a volume or token projection;
- current namespace from a metadata file if supported by the client.

These sources must be treated as three distinct data types:

| Data | Function |
| --- | --- |
| API host/port | Connection address |
| CA certificate | Server trust |
| ServiceAccount token | Authentication |

Never treat a token as a CA, never treat a CA as a token, and never log the contents of either.

### 4.2. CA Mounted into a Pod

A Pod may receive the CA bundle via a cluster-provided volume or through a standardized organizational configuration mechanism. The client needs to know:

- the actual file path;
- whether encoding is PEM or another format;
- whether the file can be updated during CA rotation;
- whether the process reloads the file;
- whether file permissions are appropriate.

If the CA file is mounted but the Java application's trust manager is not configured to read it, the file's mere existence will not make the handshake succeed.

### 4.3. ServiceAccount Token Does Not Replace TLS

The token is sent after or alongside the HTTP authentication layer over a TLS connection. If a client disables hostname verification "to make the token work," it may send credentials to a spoofed endpoint. Therefore, never disable server verification to work around certificate errors.

## 5. Out-of-Cluster Connectivity

Connecting from a laptop, CI runner, or an external system requires more explicit details:

- a reachable API Server endpoint;
- the CA or chain issued by the organization;
- the hostname used by the client must match the SAN;
- authentication credentials;
- network routes and firewall rules;
- proxy configuration if applicable;
- default context or namespace.

A kubeconfig can contain the cluster server URL, `certificate-authority-data`, client certificate, client key, or token. Kubeconfig is sensitive data if it contains private keys or credentials; do not commit it to repositories and do not print the entire file to logs.

When moving kubeconfigs between environments, do not change the server URL to a different address without checking the certificate. Switching from a hostname to an IP can trigger a hostname mismatch if the IP is not in the SAN.

## 6. Hostname Verification and SAN

### 6.1. The Hostname Called Must Be Confirmed by the Certificate

Suppose a certificate has the SANs:

    DNS: kubernetes.default.svc
    DNS: kubernetes.default.svc.cluster.local

If the client calls:

    https://kubernetes.default.svc

the hostname can match. If the client calls:

    https://10.0.0.1

the certificate also needs IP SAN `10.0.0.1`; otherwise hostname verification fails.

Do not fix this by disabling hostname verification. Use a hostname issued in the certificate or reissue the certificate with the proper SAN for the valid endpoint.

### 6.2. SNI

Server Name Indication (SNI) allows a client to send the target hostname during the TLS handshake, which is especially important when a proxy or load balancer serves multiple certificates. The client must keep the actual hostname instead of connecting by IP and manually overriding the `Host` header.

An HTTP `Host` header sent after the handshake cannot fix a certificate already selected earlier. If a proxy routes based on SNI, the wrong hostname may return another service's certificate or cause a handshake failure.

### 6.3. Proxies and TLS Termination

When a proxy is involved:

    client → TLS to proxy → proxy → TLS or HTTP to API Server

Know where the trust boundaries sit:

- Does the client verify the proxy's certificate?
- Does the proxy verify the API Server's certificate?
- Which CA is used at each hop?
- Does the proxy rewrite the hostname or SNI?
- Do audit trails and credentials pass through the proxy according to policy?

Do not dump CAs from every system into one giant truststore just to avoid errors. A truststore should contain only the CAs needed for that connection.

## 7. Java Truststore and Spring

### 7.1. Truststore Is Not Client Keystore

In Java:

- a truststore holds CAs or certificates the client trusts;
- a keystore can hold the client's own private key and certificate;
- client certificates are used for mutual TLS;
- bearer tokens are usually HTTP headers, not truststore entries.

A connection needing only server authentication typically needs a truststore. Mutual TLS additionally requires client key material and a certificate chain.

### 7.2. PEM, JKS, and PKCS12

Common formats:

| Format | Typical Content | Notes |
| --- | --- | --- |
| PEM | Base64 text certificates or keys | Can contain multiple certificates |
| JKS | Java keystore/truststore | Traditional Java format |
| PKCS12 | More standardized container for keys and certificates | Can be used for keystores/truststores |

Renaming a file extension does not convert its format. A PEM file does not become PKCS12 just because it is named `.p12`.

### 7.3. Per-Connection Configuration

An application may have multiple HTTP clients: a client calling the Kubernetes API, a client calling a database proxy, and clients calling downstream business services. You should not modify the global JVM truststore to add a CA for one connection if doing so broadens trust for every connection.

Prefer per-client or per-connection trust configuration when supported by the framework:

- load only the required CA;
- isolate timeouts and proxies;
- separate metrics;
- avoid affecting other outbound connections;
- control rotation independently.

Exact property names and configuration styles depend on the HTTP client, Spring Boot, Spring Cloud Kubernetes, and the release in use. Cross-check against your exact dependency versions rather than copying properties from a different release line.

## 8. Mutual TLS and Client Certificates

Some clusters or proxies require a client certificate. In that case:

    client certificate + client private key
        → server verifies client identity
    server certificate + CA
        → client verifies server identity

This is mutual TLS. The client private key must be strictly protected:

- do not commit to source control;
- do not write to logs;
- enforce minimal file permissions;
- rotate on a schedule;
- do not share the same key across multiple workloads unnecessarily.

Mutual TLS does not replace RBAC. The server may authenticate the certificate and still reject the request because the user or group lacks permissions.

## 9. Safely Inspecting Certificates

### 9.1. Inspecting Certificate Metadata

Verify:

- Subject;
- Issuer;
- Not Before;
- Not After;
- Subject Alternative Name;
- Key Usage;
- Extended Key Usage;
- chain;
- fingerprint via trusted procedures.

Never paste a private key into diagnostic tools or chat. Public certificates should still be handled per policy if they contain sensitive infrastructure details.

### 9.2. Testing from the Same Network Path

A certificate may succeed from a laptop yet fail from a Pod because the two locations use different hostnames, proxies, or CAs. Testing should reflect the real path:

    same namespace
    same Pod or network policy
    same hostname
    same CA bundle
    same proxy mode

A successful test from outside the cluster does not prove a Pod can call the API Server.

### 9.3. Checking System Clocks

TLS depends on accurate clocks. If a node or container has clock skew:

- a certificate may appear not yet valid;
- a certificate may expire prematurely;
- log timestamps become misleadingly ordered.

NTP and time synchronization are foundational requirements. Never extend `NotAfter` or disable time checks to mask clock skew.

## 10. Classifying TLS Errors

| Symptom | Common Cause | How to Distinguish |
| --- | --- | --- |
| Unknown CA | Truststore missing CA or incomplete chain | Client cannot verify issuer |
| Certificate expired | `NotAfter` passed or clock skew | Check time on both sides |
| Not yet valid | `NotBefore` in the future or clock skew | Compare clock and certificate |
| Hostname mismatch | Hostname missing from SAN | Compare URL against SAN |
| Certificate path error | Missing intermediate or broken chain | Inspect the entire chain |
| Handshake failure | TLS version, cipher, key usage, or mTLS | Inspect negotiated protocol and server policy |
| Connection refused | No listener or wrong port | TCP error before TLS |
| Timeout | DNS, route, NetworkPolicy, or proxy | Handshake never completes |
| 401 | TLS passed, authentication failed | Read HTTP response |
| 403 | TLS and authentication passed, missing RBAC | Check ServiceAccount and Role |

A Java exception can wrap multiple causes. Preserve the inner exception chain to distinguish `SSLHandshakeException`, `SSLPeerUnverifiedException`, `UnknownHostException`, `ConnectException`, and HTTP status exceptions.

## 11. Layered Diagnostic Workflow

### Layer 1: Endpoint and DNS

Confirm the exact hostname and port the client uses. Test hostname resolution from the same environment where the application runs. If DNS does not resolve, there is no point inspecting the CA yet.

### Layer 2: TCP

Verify TCP connectivity to the API Server or proxy port. Connection refused usually points to a listener, port, or route issue. Timeouts can indicate NetworkPolicy, firewall, or an unreachable endpoint.

### Layer 3: TLS

If TCP connects but the handshake fails, inspect:

- CA bundle;
- server certificate chain;
- hostname and SAN;
- system time;
- TLS version and cipher policy;
- client certificate if using mutual TLS;
- SNI and proxy settings.

### Layer 4: HTTP Authentication

If receiving 401, TLS succeeded but credentials were rejected. Check the token or client certificate against its issuance mechanism; do not modify the truststore to fix a 401.

### Layer 5: RBAC

If receiving 403, the identity passed authentication but lacks permissions. Inspect resources, verbs, namespace, RoleBinding, and ServiceAccount.

### Layer 6: Application Integration

If the API returns 200 yet Spring lacks properties or instances:

- inspect the integration module;
- verify namespace and resource names;
- check data mapping;
- check caches;
- check watch or refresh mechanics;
- check bean lifecycle.

## 12. CA Rotation and Certificate Lifecycle

### 12.1. Rotation Can Impact Multiple Places

CAs or server certificates may be rotated due to expiration, policy changes, or security incidents. Components that must coordinate:

    CA issuer
        → API Server certificate
        → proxy or load balancer
        → in-cluster CA bundle
        → Java truststore or mounted file
        → client reload

If clients only trust the old CA, handshakes will fail after rotation. If the truststore is read only at JVM startup, Pods will require a rollout or a library-supported reload mechanism.

### 12.2. Overlap During Rotation

A safe strategy usually includes an overlap window:

1. Distribute the new CA to clients while keeping the old CA.
2. Confirm clients trust the new chain.
3. Replace the server certificate with one signed by the new chain.
4. Monitor handshake errors.
5. Remove the old CA once every client has updated.

Exact strategies depend on the cluster, certificate manager, proxy, and security policies. Never delete the old CA before confirming all clients have loaded the new CA.

### 12.3. Rotation Inside a Pod

If a CA mounted via volume can update, verify whether the client:

- reads the file on each request;
- reloads `SSLContext`;
- reads once at startup only;
- caches the trust manager;
- requires a Pod restart.

A changed file on disk does not guarantee the JVM is using the new file. Verify via a real connection or safe handshake metrics.

## 13. Minimal Truststore and Avoiding Overly Broad Trust

The more CAs a truststore contains, the wider the range of servers trusted. A global truststore holding CAs from every environment can allow an application to accept an untrusted endpoint.

Principles:

- separate CAs by environment;
- isolate truststores per connection where appropriate;
- track fingerprints or maintain an owned inventory;
- check `NotAfter` before deploying;
- never disable hostname verification;
- never use a trust-all manager in production.

A "trust all certificates" configuration may make local tests pass, but it eliminates server authentication. If testing against a self-signed CA, supply the test CA in a dedicated truststore.

## 14. CA, Token, and RBAC in Spring Cloud Kubernetes

When Spring Cloud Kubernetes calls the API:

    CA → verifies the API Server
    token or client certificate → authenticates the workload
    RBAC → decides permissions
    integration → maps the response into discovery/config

Failures at each layer have distinct symptoms:

| Component | Example Error | Do Not Fix By |
| --- | --- | --- |
| CA or hostname | SSL handshake failure | swapping tokens or granting cluster-admin |
| Token | 401 | adding CAs or disabling hostname verification |
| RBAC | 403 | trust-all or infinite retries |
| Integration mapping | empty instances or missing properties | immediately opening cluster-wide permissions |

Keeping layers separate helps apply fixes in the right place and reduces risk.

## 15. Proxies, Load Balancers, and API Endpoints

The Kubernetes API may sit behind a load balancer or reverse proxy. When that happens, determine:

- which hostname the certificate is issued for;
- whether the proxy terminates TLS;
- whether the client needs the proxy's CA or the API Server's CA;
- how SNI is forwarded;
- whether the proxy requires a client certificate;
- whether paths or HTTP methods are rewritten.

If a client calls a load balancer's IP while the certificate is issued for `api.cluster.example`, a hostname mismatch is the expected outcome. The fix is to use the valid endpoint hostname or issue a certificate with an appropriate SAN, not to disable verification.

## 16. Timeout Configuration and Failure Protection

TLS handshakes can slow down due to DNS, proxies, or server load. Clients need:

- connect timeout;
- handshake or read timeout;
- request timeout;
- bounded retry count;
- circuit breaker or bulkhead if the API sits on the request path;
- dedicated latency metrics for the Kubernetes API.

Never let business requests block indefinitely waiting on the API Server. For background discovery or config, caching and policy-driven fallback can be used. For mandatory Secret configuration, evaluate fallback carefully for both security and correctness.

## 17. Common Misconceptions

**"Having a ServiceAccount token means the API can be called."** The token only covers authentication. The client still needs network reachability, CA trust, valid hostname, and proper RBAC.

**"A CA certificate is a private key."** A CA public certificate is used to verify signatures. CA or server private keys must be protected and never placed inside a client Pod.

**"Disabling hostname verification only affects name checks."** It degrades the client's ability to detect spoofed endpoints or misconfigured proxies, especially when credentials travel over the same connection.

**"Switching the hostname to an IP avoids DNS errors."** It can trigger hostname mismatches if the IP is absent from the SAN, and it forfeits the benefits of SNI.

**"Unknown CA is an RBAC error."** Unknown CA occurs during TLS before HTTP authentication and authorization. Fix the trust chain.

**"Seeing HTTP 403 means TLS is broken."** A 403 proves the request passed TLS and enough authentication for the server to recognize the identity; investigate RBAC or admission policies.

**"When the mounted CA file changes, the JVM auto-reloads it."** Behavior depends on the client and `SSLContext`. Explicit reload or a Pod rollout may be needed.

**"One truststore for all outbound connections is simplest."** It widens trust boundaries and complicates rotation. Separate truststores per connection whenever trust scopes differ.

## 18. Checklist for TLS Connectivity to the Kubernetes API

### Endpoint and DNS

- [ ] Hostname and port match the endpoint provided by the cluster or proxy.
- [ ] The hostname used in the URL is listed in the server certificate's SAN.
- [ ] DNS and routes work from the exact environment running the application.
- [ ] SNI and proxy mode are clearly understood.

### Trust

- [ ] The client loads the proper CA bundle or truststore.
- [ ] The chain includes all necessary intermediates.
- [ ] Certificates are within validity dates and clocks are synchronized.
- [ ] The truststore contains no CAs beyond the required scope.
- [ ] Hostname verification remains enabled.

### Identity and Permissions

- [ ] Token or client certificate is provisioned properly.
- [ ] Private keys are absent from source control and logs.
- [ ] ServiceAccount matches the Pod.
- [ ] Role and RoleBinding grant the exact resources, verbs, and namespace.

### Operations

- [ ] Connect, handshake, and request timeouts are bounded.
- [ ] TLS, 401, and 403 errors are clearly distinguished.
- [ ] Metrics exist for handshake failures and certificate expiration.
- [ ] A plan exists for CA/server certificate rotation.
- [ ] It is known whether the client requires truststore reload or rollout.

## 19. Self-Check Questions

**Question 1: What is the CA used for when a client calls the Kubernetes API?**

The CA allows the client to verify the server certificate and trust chain. The CA does not grant permission to read resources and does not replace tokens or client certificates.

**Question 2: Why must the hostname match the SAN?**

Because the certificate must confirm the identity of the endpoint the client is calling. If the client calls a hostname or IP absent from the SAN, rejecting the connection is essential to prevent misrouting or spoofing.

**Question 3: How do Unknown CA and 403 differ?**

Unknown CA happens during the TLS handshake before HTTP. 403 is an HTTP response returned after TLS and authentication succeeded, indicating the identity lacks permissions.

**Question 4: Why should the server private key never be copied into an application?**

Clients only need public certificates or CAs to verify the server. The server private key is the server's secret; copying it introduces severe security exposure.

**Question 5: What can CA rotation cause?**

If a client has not loaded the new CA or only reads its truststore at startup, handshakes can fail once the server switches to a new certificate chain. Planned overlap, reload, or rollout is required.

**Question 6: Can hostname mismatch be fixed by disabling verification?**

No. Use a valid hostname in the SAN or issue a certificate matching the endpoint. Disabling verification weakens server authentication and risks leaking credentials.

## Conclusion

Connecting to the Kubernetes API requires getting the endpoint, trust chain, hostname, credentials, and RBAC right at the same time. The CA verifies the server; the token or client certificate authenticates the client; RBAC decides what the client may do. These three layers complement one another and cannot substitute for each other.

Java clients and Spring Cloud Kubernetes must be configured to read the CA in the right format, keep hostname verification enabled, enforce timeouts, and handle rotation. When errors occur, diagnose in order: DNS and TCP, TLS, HTTP authentication, RBAC, and then integration. This layered approach fixes root causes while keeping the connection secure.

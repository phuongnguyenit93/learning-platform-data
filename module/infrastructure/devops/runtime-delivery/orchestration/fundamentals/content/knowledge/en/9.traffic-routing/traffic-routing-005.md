# Managing TLS Termination Points and Trust Chains

When exposing a Kubernetes application over a network, TLS protects data in transit and verifies the identity of the remote endpoint of a connection. For HTTPS to function properly, the system must define where TLS terminates, supply certificates matching the hostname, protect private keys, and establish trust chains between communicating components.

In a cluster, TLS can terminate at an external load balancer, an Ingress controller, a Gateway, or the application inside a Pod itself. If a connection is encrypted across multiple hops, each hop may require its own certificate and verification policy. Consequently, TLS management is a problem of trust boundaries and certificate lifecycles, not merely creating a Secret containing a certificate.

## What Is a TLS Termination Point?

A **TLS termination point** is the component that performs the TLS handshake with the client, verifies or presents certificates, decrypts received data, and processes traffic after the connection is established.

A typical application access flow may look like:

```text
Client -- HTTPS --> Load Balancer -- HTTPS --> Ingress/Gateway
                                      -- HTTP or HTTPS --> Service/Pod
```

Components in the flow can be configured in several ways:

- The load balancer terminates TLS and forwards HTTP into the cluster.
- The load balancer forwards TCP/TLS to an Ingress or Gateway so that component terminates TLS.
- The Ingress or Gateway terminates TLS and forwards HTTP to the backend.
- The Ingress or Gateway terminates client-side TLS, then establishes a new TLS connection to the backend (TLS re-encryption).
- TLS is forwarded untouched to the application in the Pod (TLS passthrough); the application performs the handshake and decryption itself.

No single option fits every system automatically. Choose based on security requirements, HTTP routing needs, private key ownership, observability, and trust boundaries across networks.

## Distinguishing Termination, Passthrough, and Re-encryption

| Model | Where does TLS terminate? | Routing capability | What needs to be managed |
|---|---|---|---|
| TLS termination | Load balancer, Ingress, or Gateway | The terminating component can read HTTP and route by hostname, path, or headers. | Certificates and private keys at the termination point; protecting the leg from that point to the backend. |
| TLS passthrough | Backend application or downstream proxy | Intermediaries do not decrypt HTTP; typically can route only using TLS metadata such as SNI if supported. | Certificates and private keys on the backend; TCP/TLS forwarding mechanisms. |
| TLS re-encryption | First TLS ends at proxy; proxy establishes a second TLS to backend | Proxy can route HTTP after decrypting, then re-encrypts when sending upstream. | Client-facing certificate, trusted CA for the backend, hostname verification, and TLS policies for both legs. |

### TLS Termination at Ingress or Gateway

In the most common pattern, the client connects over HTTPS to an Ingress or Gateway. That component presents the certificate for the requested hostname, completes the TLS handshake, and processes HTTP. It then forwards the request to the backend Service and Pods.

The advantages include centralized certificate management, enforcing TLS policies at a single point, and HTTP routing by host and path. Backends can use HTTP on the internal network if the threat model and network boundaries allow it. However, traffic past the termination point is no longer protected by TLS; consider internal encryption if the network between the gateway and workloads does not lie within the same trust boundary.

### TLS Passthrough

With passthrough, the proxy forwards the TLS session to the backend without decrypting its payload. The downstream application presents its own certificate and terminates TLS. This approach is useful when the application must manage TLS itself, end-to-end mTLS is required, or the protocol cannot be processed at the proxy's HTTP layer.

In return, the proxy cannot read HTTP to route by path or headers. Some controllers can inspect SNI in ClientHello to select a backend, though this capability depends on product and configuration. The standard Ingress API does not define a universal passthrough field across all controllers; annotations or flags enabling passthrough are usually implementation-specific features.

The Gateway API defines a TLS listener model with `Passthrough` mode and corresponding TLS route resources in supporting versions and implementations. Verify your Gateway controller's support level before using it in production.

### TLS Re-encryption to the Backend

Re-encryption is typically used when the gateway needs to inspect HTTP for routing while organizational policy still requires encryption in transit to the backend. The gateway terminates the client TLS connection, processes the request, and opens a new TLS connection to the Service or Pod.

The second connection must be verified properly. The gateway must trust the CA that signed the backend's certificate and verify the certificate's hostname/SANs. Enabling encryption while skipping certificate validation does not guarantee the gateway is connecting to the legitimate server. Having the gateway present a client certificate to the backend is an additional step; when both sides verify each other's certificates, the pattern is mutual TLS (mTLS).

## TLS Certificates and Trust Chains

A *server certificate* binds a server identity to a public key. A client verifies the certificate based on hostname, validity period, intended usage, and a signature chain leading to a CA trusted by the client.

A typical certificate chain contains:

1. **Leaf/server certificate:** the certificate for the application's hostname, holding the server's public key and Subject Alternative Names (SANs).
2. **Intermediate CA certificate:** one or more intermediate CAs signing the leaf certificate or another intermediate CA.
3. **Root CA certificate:** the root CA installed in the trust store of the client or verifying system.

```mermaid
flowchart TD
    A[Client connects to api.example.com] --> B[Receive leaf certificate from gateway]
    B --> C[Check SAN and expiration]
    C --> D[Build signature chain via intermediate CA]
    D --> E{Links to a trusted CA?}
    E -->|Yes| F[Complete certificate verification]
    E -->|No| G[Handshake fails or rejected by client]
```

Servers normally send the leaf certificate first, followed by the intermediate certificates needed for the client to build the chain. The root CA is usually already present in the client's trust store and generally does not need to be sent in the server chain. Omitting intermediates can prevent some clients from verifying the certificate even when the leaf certificate is still valid.

The hostname must match an appropriate SAN in the certificate. For instance, a certificate for `api.example.com` is not automatically valid for `admin.example.com`. Wildcards such as `*.example.com` normally match only a single subdomain label at that level, such as `api.example.com`, and do not match `v1.api.example.com`.

Common Name (CN) should not be relied upon as the sole basis for hostname verification; modern clients rely on SANs. Ensure the certificate includes appropriate `serverAuth` extended key usage, has not expired, is not revoked under client checking policies, and does not use deprecated algorithms or signatures.

## Storing Certificates and Private Keys in Kubernetes Secrets

Kubernetes commonly stores certificates and private keys for Ingress in a Secret of type `kubernetes.io/tls`. This Secret requires two standard data keys:

- `tls.crt`: the server certificate and intermediate chain to send to clients, in PEM format.
- `tls.key`: the private key matching the certificate's public key, in PEM format.

Create a Secret from a certificate chain file and private key:

```bash
kubectl create secret tls api-example-tls \
  --namespace production \
  --cert=fullchain.pem \
  --key=privkey.pem
```

`fullchain.pem` normally contains the leaf certificate first, followed by intermediate certificates. The private key must match the leaf certificate. Never put private keys in Git, container images, CI/CD logs, or commands saved in public documentation.

A Secret referenced by an Ingress must be in the same namespace as the Ingress. A Secret named `api-example-tls` in the `default` namespace cannot be referenced by an Ingress in the `production` namespace as if they were the same object.

Example Ingress using a Secret to terminate TLS:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api
  namespace: production
spec:
  ingressClassName: public
  tls:
    - hosts:
        - api.example.com
      secretName: api-example-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api
                port:
                  number: 8080
```

In this example, the Ingress controller must support the `public` Ingress class. `tls.hosts` declares the hostname using the certificate in the Secret; the `host` rule specifies the hostname used for HTTP routing after TLS is decrypted. The certificate in the Secret must be valid for `api.example.com`.

The Ingress API describes desired configuration; actual TLS behavior also depends on the Ingress controller. Consult controller documentation on certificate selection, default certificates, TLS versions, cipher suites, Secret reloading, and backend connection handling.

## Using the Gateway API to Declare an HTTPS Listener

The Gateway API models network entry points using `Gateway` and listeners. For an HTTPS listener in terminate mode, the `Gateway` references a Secret containing the certificate and private key. Illustrative example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: production
spec:
  gatewayClassName: example-gateway
  listeners:
    - name: https
      hostname: api.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: api-example-tls
      allowedRoutes:
        namespaces:
          from: Same
```

`gatewayClassName` must point to a `GatewayClass` provided by the cluster's controller; the name in the example is a placeholder. Referenced certificate Secrets must meet the namespace and reference-permission rules of the Gateway API implementation. HTTP routes can attach to the listener based on hostname and `allowedRoutes` policy.

The Gateway API separates the standard API from concrete implementations, though feature support can vary across controllers. Check `Accepted`, `Programmed`, and related status conditions on the Gateway and Route after applying manifests.

## SNI and Certificate Selection by Hostname

A single IP address or listener can serve multiple hostnames. During the TLS handshake, clients typically send **Server Name Indication (SNI)** in the ClientHello to indicate which hostname they want to reach. A Gateway or Ingress controller can use SNI to select the matching certificate before the HTTP request is decrypted.

Once TLS is established, the HTTP request carries the `Host` or `:authority` header for the proxy to pick a routing rule. SNI and HTTP `Host` usually match, yet they belong to two different stages. If SNI does not match the presented certificate, the client may reject the connection even when an HTTP rule behind it could route that hostname.

When a listener serves multiple hosts, ensure each host is bound to a certificate with an appropriate SAN. If no matching certificate exists, the controller may serve a default certificate; clients performing hostname verification will fail. Do not treat a browser still displaying a page as proof that all hostnames are configured properly if the client is bypassing certificate warnings.

## Trust Chain from Gateway to Backend

When the gateway forwards HTTP to a backend, TLS ends at the gateway and the internal leg is unencrypted. When the gateway connects via HTTPS to the backend, the gateway acts as a TLS client to the backend. It needs a trust store containing a trusted CA and a hostname for verifying the backend's certificate.

The configuration chain should clearly specify:

- The backend presents a certificate whose SAN matches the name the gateway uses for verification.
- The backend certificate is signed by a CA in the trust bundle trusted by the gateway.
- The backend sends sufficient intermediate certificates if the client needs them to build the chain.
- The gateway verifies the certificate, validity period, and hostname; do not disable verification just to make the connection "work."
- If using mTLS, the gateway has its own client certificate/key and the backend is configured to verify that client certificate.

The CA used to verify the backend is public data and may be stored in a ConfigMap or Secret depending on the controller's mechanism. A client certificate's private key must be stored in a Secret and protected as a credential. How CA bundles or client certificates are referenced varies across Ingress/Gateway controllers; use the API or configuration supported by your implementation.

Do not confuse these categories of data:

| Data | Purpose | Is it secret? |
|---|---|---|
| Server certificate and intermediate chain | Proves server identity to clients | No; sent publicly during the TLS handshake. |
| Server private key | Lets the server prove ownership of the public key | Yes; must be strictly protected. |
| CA trust bundle | Helps clients verify certificates signed by a CA | No; contains public CA certificates. |
| Client private key for mTLS | Lets the client prove identity to the server | Yes; must be strictly protected. |

## Certificate Lifecycle Management and Rotation

Certificates expire. If a certificate expires, has a mismatched SAN, lacks intermediates, or has a mismatched private key, clients may reject connections. Production TLS management must track the certificate lifecycle from issuance through revocation or replacement.

An operational workflow should cover these steps:

1. **Issuance:** generate a certificate request with appropriate SANs, validity period, and key usage; protect the private key from creation.
2. **Distribution:** place the certificate chain and private key into a Secret in the proper namespace; restrict Secret read access with RBAC.
3. **Application:** reference the Secret from an Ingress/Gateway or workload TLS configuration.
4. **Monitoring:** track expiration dates, hostnames, CA chains, and handshake health.
5. **Renewal/rotation:** issue a new certificate, update the Secret, and confirm the controller has reloaded the new certificate.
6. **Revocation:** if a private key is compromised or a certificate is no longer trusted, follow revocation procedures and distribute a replacement certificate.

Cert-manager is a popular controller for automating certificate issuance and renewal. A `Certificate` resource can instruct cert-manager to obtain a certificate and store the result in a Secret:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: api-example
  namespace: production
spec:
  secretName: api-example-tls
  dnsNames:
    - api.example.com
  issuerRef:
    name: production-issuer
    kind: ClusterIssuer
    group: cert-manager.io
```

`production-issuer` is an illustrative name; the cluster must have an appropriate, properly configured `Issuer` or `ClusterIssuer` before the `Certificate` can become Ready. Cert-manager updates the Secret upon issuance or renewal, but the Ingress/Gateway controller must still detect Secret changes and reload the new certificate. Test controller reload behavior and verify the externally served certificate after every rotation.

Do not wait until just before expiration to check. Set alerts well ahead of expiration to handle issuance failures, DNS challenge issues, CA access errors, or controller glitches. For internal certificates, also maintain a process to distribute root/intermediate CAs to all clients and backends that must trust them.

## Protecting Secrets and Private Keys

Kubernetes Secrets are the API mechanism for storing sensitive data, but Base64 in `.data` is only encoding for representation, not security encryption. Organizations should enable encryption at rest for Secret data in the datastore per cluster configuration, restrict `get`, `list`, and `watch` via RBAC, and avoid granting Secret read permissions to unnecessary service accounts.

Recommended practices:

- Grant TLS Secret read access only to controllers or workloads that genuinely need it.
- Never commit private keys to Git or bake them into container images.
- Restrict access to etcd and backups containing Secrets; encrypt backups and control access to them.
- Use audited issuance and rotation workflows; prefer integrating with a secret manager or controlled CA when appropriate.
- Never print Secret `.data` contents to terminals, CI logs, or support tickets.
- When private key compromise is suspected, rotate the key/certificate and perform proper revocation; simply deleting the old Secret does not invalidate a compromised certificate.

You can inspect Secret metadata without displaying keys:

```bash
kubectl get secret api-example-tls -n production
kubectl describe secret api-example-tls -n production
```

To list types and field names without printing values:

```bash
kubectl get secret api-example-tls -n production \
  -o go-template='{{.type}}{{"\n"}}{{range $k, $v := .data}}{{$k}}{{"\n"}}{{end}}'
```

## TLS Versions and Cryptographic Policies

TLS termination points should permit protocol versions and cipher suites aligned with the organization's security requirements. TLS 1.2 and TLS 1.3 are commonly used today; disable SSL, TLS 1.0, and TLS 1.1 unless there is a specific compatibility requirement. Cipher suites, key exchange groups, and signature algorithms depend on the TLS implementation and controller.

The Ingress API does not define a uniform set of fields to configure every cryptographic detail. Some controllers use ConfigMaps or custom annotations; the Gateway API has implementation-dependent extension policies. Manage these settings centrally, test client compatibility, and re-evaluate when platforms or security standards evolve.

## Troubleshooting TLS Failures

When a client reports certificate or handshake errors, determine whether the connection terminates at the load balancer, Ingress/Gateway, or Pod. Checking the wrong point can yield results that do not reflect the certificate actually seen by the client.

Useful commands:

```bash
# Inspect hostname, issuer, validity dates, and SANs of a certificate file
openssl x509 -in fullchain.pem -noout -subject -issuer -dates -ext subjectAltName

# Inspect the certificate presented by the server, explicitly sending SNI
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts

# Verify the leaf certificate against a root CA and intermediate chain
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-chain.pem \
  server-cert.pem

# Check Ingress and Secret resource status
kubectl describe ingress api -n production
kubectl get secret api-example-tls -n production
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

In these examples, `server-cert.pem` is the leaf certificate, `intermediate-chain.pem` contains intermediate CAs, and `root-ca.pem` is the trusted root CA. Use the exact chain files issued by your CA; never pass private keys into certificate inspection commands.

Common symptoms and checks:

| Symptom | Cause to check |
|---|---|
| Hostname mismatch | SANs do not include the hostname accessed by the client, or the gateway picked the wrong certificate for SNI. |
| Certificate expired / not yet valid | Certificate expired, system clock is wrong, or the new certificate has not been reloaded. |
| Unknown CA / unable to get local issuer | Client lacks the root CA, or the server is not sending full intermediate certificates. |
| Bad certificate / key mismatch | Private key does not match the certificate, or file formatting is invalid. |
| Handshake failure | TLS version, ciphers, signature algorithms, or client/server policies are incompatible. |
| Old certificate still served | Controller has not reloaded the Secret, listener uses a different Secret, or TLS terminates at an upstream load balancer. |
| Client error when calling backend | Gateway does not trust backend CA, verification hostname is wrong, or backend does not send full chain. |

If TLS terminates at an external load balancer outside the cluster, inspect the certificate and settings at that load balancer first. If the load balancer forwards TLS to Ingress/Gateway, inspect both hops and identify which component presents the certificate. Do not assume an Ingress Secret is the certificate seen by clients if TLS already terminated at an upstream layer.

## Proxy Headers and Identifying the Original Protocol

When TLS terminates at a load balancer and requests are forwarded over HTTP, downstream applications may need to know that the client originally used HTTPS. Proxies often send headers such as `X-Forwarded-Proto` or `Forwarded` to describe the original protocol and connection details.

Applications should trust these headers only when requests arrive from trusted proxies configured to strip or overwrite client-supplied values. If a backend trusts arbitrary headers from the Internet, clients can spoof the original protocol and subvert redirect logic, secure cookies, or URL generation. Restrict direct access to backends and configure trusted proxy lists appropriately.

If security requirements mandate encrypting the internal leg as well, use TLS or mTLS from the proxy to the backend rather than relying solely on headers describing the protocol.

## Key Takeaways

TLS requires a clearly defined termination point, certificates with matching SANs, protected private keys, and CA chains trusted by the verifying side. Termination lets a proxy inspect HTTP; passthrough preserves the TLS session to the backend; re-encryption creates a new TLS session upstream and requires verifying the backend CA and hostname.

In Kubernetes, Ingress typically references a `kubernetes.io/tls` Secret in the same namespace; the Gateway API can declare certificates on HTTPS listeners according to controller capabilities. Manage SNI, intermediate chains, Secret access permissions, certificate renewal, and reloading while checking every network hop. When errors occur, locate the exact TLS termination point and then verify hostname, validity period, trust chain, key pair, protocol, and controller status.

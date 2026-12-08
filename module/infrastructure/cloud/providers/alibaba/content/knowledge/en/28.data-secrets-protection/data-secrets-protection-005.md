# Internal TLS, Public TLS, and End-to-End Authentication

A user visiting a Spring Boot API at `https://api.example.com` sees a padlock icon in the browser. But is data still encrypted between the Alibaba Cloud Application Load Balancer (ALB) and the Java container? When Java calls RDS over a private address, does the connection actually verify the server's identity or merely sit inside a VPC? If two ACK Pods connect via mTLS, can the application skip user authorization checks? These questions determine whether a system genuinely protects **data in transit and endpoint identities** or merely has HTTPS on one network hop.

This lesson belongs to the **Data and Secrets Protection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, part of the path for building and operating Alibaba Cloud systems from RAM, VPC, ECS, OSS, and RDS through containers, serverless, events, monitoring, and cost control. The focus is **public TLS for Internet users, internal TLS between workloads, and end-to-end authentication mechanisms (server authentication, mTLS, identity/authorization)**. Examples use Java 17+, Spring Boot 3.x, ALB, ACK/Alibaba Cloud Service Mesh (ASM), Certificate Management Service/Private CA, OSS, and RDS.

> **Terminology warning:** Alibaba Cloud refers to **HTTPS client → ALB and HTTPS ALB → backend** as "end-to-end HTTPS encryption". Those two segments have separate TLS sessions, and the ALB **still decrypts and can inspect requests** in the middle; this is **not** identical to an unbroken cryptographic TLS session from client to Spring Boot process. In architecture documents and security reports, state precisely "hop-by-hop encryption" versus "true TLS passthrough", and explicitly mark where plaintext can appear.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain TLS 1.2/1.3, certificate chain validation, SAN/hostname matching, SNI, truststores/keystores, mTLS, and the limits of transport encryption.
2. Map **every TLS hop**: client ↔ CDN/WAF/ALB ↔ ECS/ACK ↔ RDS/OSS/Redis/Tair/external APIs.
3. Compare TLS termination, re-encryption/two-hop HTTPS, and TLS passthrough; identify which boundary each protects.
4. Select public CAs for Internet domains and private CAs for internal domains/identities; organize issuance, distribution, rotation, and certificate revocation.
5. Configure ALB HTTPS listeners, TLS policies, CA client-auth where supported, HTTPS backend server groups, and understand edition limitations.
6. Configure HTTPS/mTLS on Spring Boot and Java HttpClient; keep certificate/hostname verification enabled and avoid `trust-all`.
7. Deploy east–west mTLS in ACK/ASM and layer AuthorizationPolicy/JWT/RBAC rather than treating mTLS as business authorization.
8. Ensure RDS MySQL uses `VERIFY_IDENTITY`, OSS enforces an HTTPS-only bucket policy, and cloud clients validate endpoints properly.
9. Verify using `openssl`, `curl`, logs/traces/metrics, negative tests, canary rollouts, and incident runbooks.
10. Evaluate performance/cost impacts, manage secrets, and prove TLS policies stay intact across certificate renewal, autoscaling, and failover.

## 2. Zero-Trust Mindset: Private Networks Are Not Enough, TLS Is Not Authorization

There are three independent questions:

| Question | Control | Example |
|---|---|---|
| **Who is connecting?** | Server certificate verification; client certificate in mTLS; OIDC/JWT or STS/AccessKey as appropriate | Java knows the real endpoint is `db-internal.example`; ALB knows the client holds a cert issued by a trusted CA |
| **Is data encrypted and integrity-protected in transit?** | TLS versions/ciphers, validation, hop coverage | Browser → ALB TLS; ALB → Spring Boot also TLS |
| **What is that identity permitted to do?** | RAM, service policies, JWT scopes, RBAC/ABAC, database privileges, OSS bucket policies | Certificate "payment-client" does not automatically permit reading another tenant's invoices |

TLS primarily protects **confidentiality/integrity of data in transit and authenticates one or both ends of a session**. It does not enforce document-level, SQL-row-level, or business authorization. Nor does it protect data once decrypted by an ALB, Pod, proxy, sidecar, or server, written to disk, logged, or forwarded over an unencrypted HTTP hop.

**A private VPC address does not mean TLS.** VPC routing reduces exposure compared to the Internet, yet a compromised node, misconfigured service proxy, or traffic crossing VPC boundaries still poses risk. Encrypt whenever data classification and threat models require it.

## 3. TLS Handshake, Certificate Chains, and Verification Conditions

### 3.1. Overview of TLS 1.3

~~~mermaid
sequenceDiagram
    participant C as Java client / Browser
    participant S as Server / ALB
    C->>S: ClientHello (SNI, supported versions, key share)
    S->>C: ServerHello + certificate + proof
    Note over C: Validate chain, validity, SAN, key usage, policy
    Note over C,S: Derive session keys
    C->>S: Finished
    S-->>C: Encrypted application data
~~~

Simplified diagram: TLS 1.2 and TLS 1.3 differ in handshake message ordering/types, session resumption, and extensions. Operational essentials:

- A client trusts a server only when the **certificate chain** leads to a trusted trust anchor, the certificate is within its validity period, valid for TLS server authentication, and its **SAN matches the DNS name/IP**.
- The server proves possession of the private key matching the certificate. Never send a private key to a client.
- After the handshake, TLS records encrypt and integrity-check application bytes on **that specific TLS session**.
- With **mTLS**, the server also requests and verifies a **client certificate**; client identity must still be authorized post-authentication.
- Never trust a certificate merely because it has a "nice CN" or because `openssl s_client` opened a TCP socket: verify **chain and hostname** results.
- SNI lets ALB/nginx choose a certificate matching the client's requested hostname; SNI is not proof of user authorization.

### 3.2. Certificate Concepts

| Term | Meaning | Common Operational Mistakes |
|---|---|---|
| Public key / private key | Certificate holds public key; private key lives at endpoint/secure key storage | Committing private keys to Git or sharing over chat |
| Root CA / intermediate CA | Builds certificate chain back to a trust anchor | Server omits intermediate certs, causing incomplete chain errors |
| SAN | List of DNS/IP identities covered by the certificate | Using a private IP or alias absent from SAN |
| EKU: serverAuth / clientAuth | Permitted certificate usage | Using a server cert as a client cert when policy forbids it |
| SNI | Server Name Indication in TLS ClientHello | Missing SNI returns default certificate with wrong hostname |
| Truststore | List of CAs/certificates the client trusts | Importing wrong CA or using `trustAll` |
| Keystore | Key pair and chain owned by the endpoint | Importing only the public cert without its private key |
| OCSP/CRL | Certificate revocation status | Assuming an unexpired certificate is definitely still valid |
| TLS termination | Where TLS is decrypted | Assuming requests stay encrypted automatically on subsequent hops |

OCSP/CRL/revocation checking **depends on client, provider, proxy, and actual configuration**; do not treat the presence of a CRL URL in a certificate as proof every client checks revocation. For internal mTLS, combine **short-lived certificates, identity policies, key rotation, and platform-supported revocation/invalidation mechanisms**.

### 3.3. Public CA vs. Private CA

| Criterion | Public CA | Private CA |
|---|---|---|
| Default trust | Browsers and most Java truststores include major public roots | Only clients that explicitly installed/trust the internal root |
| Best suited for | `api.example.com`, public web/apps | `order.svc.internal`, service identities, internal databases/proxies, mTLS workloads |
| Ownership validation | Domain validation / organization validation per CA rules | Per enterprise policy and identity-system bindings |
| Management | Certificate Management Service, CA vendors, hosting/renewal | Alibaba Cloud Private CA (PCA) or enterprise PKI |
| Risk | CA/supply-chain compromise, misdeployment | Compromised CA root undermines the entire trust domain |

**Self-signed** certificates may suffice for sandboxes when the root is installed under control, but are not a standard public Internet solution. Above all, never solve `PKIX path building failed` by disabling certificate validation globally.

## 4. Data Flow Map of a Java System on Alibaba Cloud

~~~mermaid
flowchart LR
    B["Browser / Mobile / Partner"] -->|"TLS #1 public"| E["CDN / WAF / ALB"]
    E -->|"TLS #2 or HTTP"| J["Spring Boot ECS / ACK"]
    J -->|"TLS #3 MySQL"| R["RDS MySQL"]
    J -->|"HTTPS #4"| O["OSS"]
    J -->|"TLS #5"| T["Tair / Redis"]
    J -->|"mTLS via sidecar"| M["Other internal services"]
    J -->|"HTTPS"| P["Alibaba Cloud OpenAPI / SaaS"]
    C["Certificate Management / PCA / ASM"] -. "Issue, distribute, and rotate certs" .-> E
    C -. "Private trust & workload identity" .-> M
~~~

Every arrow **must be verified independently**. When threat modeling, document:

1. **Source/destination and owner:** browser/ALB/Pod/RDS/OSS.
2. **Actual protocol:** HTTPS 443, TLS JDBC 3306, TLS Redis 6379 per instance, internal HTTP, or gRPC.
3. **Where TLS terminates:** CDN, WAF, ALB, Nginx, ASM sidecar, Java process, or RDS server.
4. **Credential/identity:** public cert, private CA client cert, JWT, RAM role/STS, DB account.
5. **Trust boundary:** Internet, VPC, cross-namespace, cross-tenant, cross-account.
6. **Evidence:** certificate fingerprint/expiry, validation mode, synthetic probes, network logs, traces, and configs.
7. **Owner/rotation:** security team, platform, app team, or managed service provider.

If even one hop remains plaintext HTTP while data classification requires encryption in transit, the work is incomplete regardless of the client–ALB HTTPS lock.

## 5. Three Ways to Deploy TLS Across Load Balancers

### 5.1. TLS Termination: The Backend Hop May Be HTTP

~~~text
Browser -- HTTPS/TLS --> ALB -- HTTP --> Spring Boot :8080
           encrypted        unencrypted backend hop
~~~

ALB terminates TLS at the frontend and decrypts HTTP; the backend receives plaintext HTTP. This is easy to operate and may be acceptable inside a dedicated trust zone per policy, but **you cannot claim data is encrypted across ALB → Java**. Security groups/VPCs do not turn an HTTP hop into TLS.

### 5.2. TLS Re-Encryption / Two-Hop HTTPS

~~~text
Browser -- HTTPS/TLS A --> ALB -- HTTPS/TLS B --> Spring Boot :8443
         client↔ALB             ALB↔backend
~~~

Alibaba Cloud calls this **end-to-end HTTPS encryption** for ALB. Choose an **HTTPS listener** and **HTTPS backend server group** on a supported ALB edition; the Spring Boot backend must actually serve TLS with an appropriate certificate. Because ALB terminates the frontend session and opens a new backend TLS session, ALB **can still read/modify HTTP content** between the two sessions. Check whether ALB **validates the backend certificate/hostname** under your specific mechanism and edition; **encrypting traffic to the backend** does not prove ALB validates backend identity via CA/hostname checks.

ALB Basic Edition has restrictions on HTTPS backends and mTLS features; check the **instance edition** before designing. Selecting HTTPS backend protocol while the server listens only on HTTP can cause health check failures or **502 Bad Gateway** errors.

### 5.3. TLS Passthrough: Final Endpoint Terminates

~~~text
Browser -- TLS bytes --> L4 TCP forwarding -- TLS bytes --> Java :8443
    ^ Java's cert is verified by client; L4 proxy does not terminate TLS ^
~~~

A compatible **TCP passthrough** load balancer forwards raw TLS bytes to Java without decrypting HTTP, depending on listener/network path and product. Verify whether your NLB/CLB listener supports true L4 TCP forwarding, health checks, routing, SNI, and client IP preservation. If you need L7 WAF, HTTP header rewriting, or URL-based routing, pure passthrough has significant limitations.

**Keep two concepts distinct**: "every hop encrypted" versus "end-to-end cryptography where no proxy can read content". Never advertise the second property when the architecture actually uses re-encryption.

## 6. Public HTTPS via ALB and Certificate Management Service

Example public application `https://api.example.com`:

1. Own and manage the domain via DNS with clear administrative control.
2. Purchase/issue a public TLS certificate from a trusted CA via **Alibaba Cloud Certificate Management Service (CAS)** or a third-party CA, uploading/importing where supported.
3. Ensure the certificate SAN covers `api.example.com` and protect the private key.
4. Create an **ALB HTTPS listener** on port 443, bind the server certificate, configure the TLS Security Policy, and attach SNI certificates for additional hostnames.
5. Configure the backend server group as HTTP or HTTPS according to your threat model—never assume frontend HTTPS secures the backend.
6. Restrict backend ECS/ACK security groups to allow traffic only from ALB/authorized services.
7. Verify with real clients, `openssl s_client`, and external synthetic monitors.
8. Pair with WAF/Anti-DDoS/rate limits/authentication when public APIs need L7 and availability protection.

An ALB **TLS policy** defines allowed TLS versions and cipher suites on the listener. ALB manages server certificates, CA certificates for mTLS, and additional SNI certificates. Per 2026 documentation, mTLS is **supported only on HTTPS listeners of ALB Standard or WAF-enabled Edition**; Basic/Extensible editions, QUIC listeners, and HTTP listeners lack equivalent mTLS support. Do not assume all ALB types share identical limits.

### 6.1. Multi-Domain SAN Certificates

Services hosting `api.example.com`, `admin.example.com`, and `partner.example.com` should not share one overly broad wildcard if management/rotation owners differ. Use separate certificates, additional certificates, and SNI on ALB. A certificate is trusted only when the **target hostname matches the SAN**; changing a DNS CNAME does not update a certificate's SAN.

**Do not** place arbitrary internal DNS names under public CAs if they fail validation rules; private CAs fit internal names.

### 6.2. Redirects, HSTS, and Cookies

- Configure HTTP → HTTPS redirects at ALB/WAF/ingress if acceptable, remembering **the first HTTP request is sent unencrypted**.
- Enable HSTS `Strict-Transport-Security` on public domains once all subdomains/paths are verified; be cautious with `includeSubDomains` and `preload` since rollbacks are hard.
- Authentication cookies need `Secure`, `HttpOnly`, and appropriate `SameSite` flags; never send session tokens in URLs/query strings.
- Never disable client hostname validation to "work around a domain alias"; fix the certificate or endpoint name.

## 7. mTLS on ALB: Authenticating Client Certificates

**Mutual TLS (mTLS)** adds client authentication during the handshake. Example: a payment partner accessing an enterprise API over the Internet:

~~~mermaid
sequenceDiagram
    participant P as Partner client
    participant A as ALB HTTPS listener (mTLS)
    participant J as Spring Boot backend
    P->>A: ClientHello
    A->>P: Server certificate
    P->>P: Verify ALB server identity
    A->>P: Request client certificate
    P->>A: Client certificate + proof of private key
    A->>A: Validate against configured trusted CA
    A->>J: Forward allowed HTTP/HTTPS request
    J->>J: Authorize partner + endpoint + tenant data
    J-->>P: Response through ALB
~~~

On a **Standard/WAF-enabled ALB HTTPS listener** with mTLS:

- Select the server cert and configure a **trusted CA certificate** to validate client certs.
- Clients need the matching private key + client certificate chain with appropriate usage.
- ALB authenticates the client **on the client ↔ ALB hop**. If the backend uses a separate HTTP/HTTPS connection, the Java app **does not directly receive the frontend peer TLS certificate**.
- If the app needs layer-7 identity, pass **trusted, integrity-protected identity** from a configured gateway/ingress; never trust client-supplied headers like `X-Client-Cert` or `X-User`.
- For business authorization, map the certificate identity to a partner/service account, check revoked/disabled status, scopes, and tenant ACLs.
- Check docs/edition for forwarding certificate details/headers from ALB; **never assume ALB automatically injects a client DN header**.

A client certificate proves only possession of a private key signed by a trusted CA, not that the caller still holds business authorization. When a partner loses access, revoke/disable their permissions at the gateway/backend immediately even if the certificate has not expired.

### 7.1. Testing Client mTLS

~~~bash
# Only against an authorized test endpoint actually configured for mTLS.
curl --verbose \
  --cacert ./trusted-server-ca.pem \
  --cert ./partner-client.crt \
  --key ./partner-client.key \
  https://partner-api.example.com/health

# Without --cert, must be rejected at TLS layer/gateway
# when the listener requires client certificates.
curl --verbose --cacert ./trusted-server-ca.pem \
  https://partner-api.example.com/health
~~~

Use sandbox private keys with restricted file permissions. Never paste real keys/certs into chat, repositories, or CI logs. If using client auth on ALB with HTTPS re-encryption to Spring Boot, verify **the app does not mistake backend TLS for end-user authentication**.

## 8. Internal TLS and Private Certificate Authority (PCA)

When two Java services connect over internal DNS, a public CA is not always required. **Private Certificate Authority (PCA)** in Certificate Management Service provides root/intermediate CAs and issues **private certificates** for servers/clients; these certificates are trusted only after the private root/intermediate trust anchor is properly distributed.

Sample hierarchy:

~~~text
Enterprise Offline Root CA (strictly protected)
  |
  +-- Intermediate CA: prod-services
  |      +-- server: order-api.prod.svc.internal
  |      +-- client: billing-worker.prod
  |
  +-- Intermediate CA: nonprod-services
         +-- server: order-api.dev.svc.internal
         +-- client: test-runner.dev
~~~

This is a **suggested** layout; with managed PCA, root/intermediate issuance and private key control depend on product/edition. The goal is isolating trust domains and limiting blast radius if an intermediate CA or workload certificate is compromised.

### 8.1. Issuance Rules

1. Server certificates include `SAN DNS:order-api.prod.svc.internal`, EKU `serverAuth`, and policy-compliant key pairs.
2. Client certificates carry stable service identities in SAN (URI or DNS per PKI policy) and EKU `clientAuth`.
3. Issue short-lived certificates when automated rotation is supported; alert before expiry.
4. Never share **one private key across all Pods/tenants** when distinct identities are needed.
5. Never copy a private root CA key into a shared Kubernetes Secret.
6. Distribute trust anchors through managed, authenticated channels; never fetch CAs from untrusted network responses.
7. Maintain a dual-CA/chain overlap during rotation, testing trust transition before revoking the old chain.
8. Revoke compromised certificates and **disable the identity** in authorization policies—never just wait for expiry.

Private CAs do not bypass egress or RAM controls: mTLS clients inside a mesh still require least-privilege limits for OSS, RDS, KMS, and other services.

## 9. TLS on Spring Boot Servers: Direct HTTPS

When **Java terminates HTTPS directly** (private ECS services or ALB HTTPS backends), Spring Boot 3.x supports Java keystores, and recent versions support **SSL bundles**.

### 9.1. Preparing Keystores and Truststores

Suppose server certificate, chain, and private key have been issued **in a sandbox**; package into PKCS#12 using an interactive OpenSSL command:

~~~bash
# Run on an authorized build/secret-management machine.
# Never expose passphrases in shell history or CI logs.
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediate-chain.pem \
  -name order-api \
  -out server.p12
~~~

The command prompts for a password when creating `server.p12`. Never embed private keys/passwords in Docker images or `application.yml`. Use secret volumes/secret stores with minimal file permissions and rotation support.

In an mTLS server truststore, import **only CAs authorized to issue client certificates**—do not import every public CA, which would let any publicly valid client certificate pass CA verification if additional authorization were missing.

### 9.2. Spring Boot SSL Bundle (JKS/PKCS12)

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    bundle: order-server
    client-auth: need

spring:
  ssl:
    bundle:
      jks:
        order-server:
          key:
            alias: order-api
          keystore:
            location: file:/run/secrets/tls/server.p12
            password: "${TLS_KEYSTORE_PASSWORD}"
            type: PKCS12
          truststore:
            location: file:/run/secrets/tls/trusted-client-ca.p12
            password: "${TLS_TRUSTSTORE_PASSWORD}"
            type: PKCS12
~~~

This configures **mandatory client-certificate mTLS** for Spring Boot versions supporting SSL bundles and compatible embedded servers. `server.ssl.client-auth: need` requires a client cert. For **server-only TLS**, omit `client-auth` and the client truststore; `want` ("verify if provided, but optional") differs semantically from `need` and can cause bypasses if the app assumes all connections are client-authenticated.

**Important prerequisites:** `server.p12` containing private key+chain and `trusted-client-ca.p12` containing valid trust anchors must exist, passwords must be injected securely, and endpoints/ingress/networking must actually route to port 8443. Configuring an SSL bundle does not automatically switch ALB to an HTTPS backend or enable TLS on public listeners.

### 9.3. When Spring Boot Sits Behind ALB

- ALB frontend HTTPS + backend **HTTP**: Spring Boot TLS config is unused on ALB→backend if traffic hits 8080 plaintext; document that in the risk register.
- ALB frontend HTTPS + backend **HTTPS**: server group uses HTTPS, maps to port 8443, with matching health checks and certificates/trust. Never mix HTTP health checks with an HTTPS-only backend.
- Java server mTLS behind ALB: the server demands a client cert **from ALB on the second hop**, not the browser's cert from the first hop. That differs from frontend mTLS. Verify **whether ALB can present client certs to backends** before enabling `client-auth: need` on Java when ALB lacks a corresponding identity.

If you need **TLS passthrough so Java receives the browser's client cert directly**, use a compatible L4 TCP load balancer with product-appropriate routing and certificates; do not confuse it with an HTTP-layer proxy.

## 10. Java 17 HttpClient: Server Verification and mTLS Clients

JDK `java.net.http.HttpClient` verifies server certificates and hostnames against the default system truststore for standard HTTPS calls. For a private CA, provide a truststore. For mTLS, provide both a **server CA truststore** and a **keystore with the client certificate + private key**.

### 10.1. Sample Code with Managed PKCS12 Stores

~~~java
package example.security.tls;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.time.Duration;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MutualTlsClient {

    private static KeyStore loadStore(Path file, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(file)) {
            store.load(in, password);
        }
        return store;
    }

    public static HttpClient create(
            Path clientStorePath,
            char[] clientStorePassword,
            Path trustedCaStorePath,
            char[] caStorePassword) throws Exception {

        KeyStore clientKeys =
                loadStore(clientStorePath, clientStorePassword);

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientKeys, clientStorePassword);

        KeyStore trust = loadStore(trustedCaStorePath, caStorePassword);
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);

        return HttpClient.newBuilder()
                .sslContext(tls)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    public static void main(String[] args) throws Exception {
        // Sandbox example: secret files mounted from secret manager.
        char[] clientPassword =
                System.getenv("TLS_CLIENT_STORE_PASSWORD").toCharArray();
        char[] trustPassword =
                System.getenv("TLS_TRUST_STORE_PASSWORD").toCharArray();

        try {
            HttpClient http = create(
                Path.of("/run/secrets/tls/client.p12"),
                clientPassword,
                Path.of("/run/secrets/tls/trusted-server-ca.p12"),
                trustPassword);

            HttpRequest req = HttpRequest.newBuilder(
                    URI.create("https://order-api.prod.svc.internal:8443/health"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<String> response =
                http.send(req, HttpResponse.BodyHandlers.ofString());

            System.out.println("status=" + response.statusCode());
        } finally {
            java.util.Arrays.fill(clientPassword, '\0');
            java.util.Arrays.fill(trustPassword, '\0');
        }
    }
}
~~~

Security highlights:

- No accept-all `TrustManager`, no always-true `HostnameVerifier`, and no `-Dcom.sun.net.ssl.checkRevocation=false` to silence errors.
- Use a hostname **present in the certificate SAN**. `.internal` in the example works only when DNS/routing are actually configured.
- Keystore holds **client private key**; truststore holds **server CA**; never swap them.
- Passwords come from environment variables for illustration; production can use secret volumes/secret APIs, avoiding environment dumps and CLI arguments.
- `main` assumes environment variables exist; production code must validate missing secrets before calling `toCharArray()` to avoid NullPointerExceptions.
- Java 17 `HttpClient` does not implement `AutoCloseable`; do not write `try (HttpClient ...)` on Java 17.
- `HttpClient` can be reused; upon client cert/truststore rotation, design **recreating the client/SSLContext** or using supported framework reload—do not assume swapping files under `/run/secrets` updates a live client's TLS context.
- This snippet verifies only the TLS/HTTP layer, without authorization tokens or retry budgets; business apps must add those.

### 10.2. Server Certificate Validation and Client Auth

**mTLS does not replace application auth.** Even when a server authenticates client certificates, APIs must still validate JWT/service identities, scopes, user/tenant authorization, and rate limits. When an API uses both mTLS and bearer tokens, specify the policy clearly: validate both, correlate cert subject/SPIFFE identity with JWT subject, or require whichever fits.

## 11. ACK and Alibaba Cloud Service Mesh (ASM): East–West mTLS

ASM provides mTLS for traffic between workloads with sidecar proxies (depending on mesh mode/version) without forcing Spring Boot to issue per-Pod certificates itself. The control plane manages identities by Kubernetes ServiceAccount, certificate issuance, and rotation.

~~~mermaid
flowchart LR
    JA["Spring Boot Pod A"] --> SA["Envoy sidecar A"]
    SA -->|"mTLS between proxies"| SB["Envoy sidecar B"]
    SB --> JB["Spring Boot Pod B"]
    CA["ASM control plane/CA"] -. "Workload cert rotation" .-> SA
    CA -. "Workload cert rotation" .-> SB
~~~

**Boundary:** Proxy A → Proxy B is protected by mTLS; **Java process → sidecar inside the same Pod** and **sidecar → Java process** may be plaintext over loopback/local interfaces. This is **workload-to-workload mTLS**, not a TLS session terminating inside the Java process itself. If compliance mandates that the app itself hold private keys and terminate TLS, a different design or layered app-level TLS is required.

### 11.1. PERMISSIVE and STRICT

| Mode | Behavior | When Used |
|---|---|---|
| `PERMISSIVE` | Workload accepts both plaintext and mTLS per policy | Transition phase while some clients are not yet in the mesh |
| `STRICT` | Accepts only mTLS within the policy scope | Production once all clients are verified mesh-capable |
| `DISABLE` | Disables mTLS where supported | Special cases only; never use as a blind workaround for unknown errors |

With properly injected sidecars on both ends, ASM can establish mTLS automatically. Never **conclude an entire namespace is STRICT simply because a few connections show mTLS**. Under PERMISSIVE mode, plaintext clients can still connect. To prove enforcement, inspect policies and run a negative test from an out-of-mesh client.

### 11.2. PeerAuthentication in ASM/Istio

~~~yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: require-mtls
  namespace: order-prod
spec:
  mtls:
    mode: STRICT
~~~

This YAML is an example policy for ASM/Istio environments supporting CRD `security.istio.io/v1`; some versions use `v1beta1`. Check `kubectl api-resources` and version-specific docs. Applying `STRICT` on `order-prod` can break clients **without sidecars, legacy agents, startup probes, or certain gateway hops**; migrate via PERMISSIVE/canary first and test thoroughly.

### 11.3. AuthorizationPolicy Restricting Service Identity

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: order-api-allow-billing
  namespace: order-prod
spec:
  selector:
    matchLabels:
      app: order-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/billing-prod/sa/billing-worker"
      to:
        - operation:
            methods: ["GET", "POST"]
            paths: ["/internal/orders/*"]
~~~

**Sample policy only**: namespace/service account names, trust domain, HTTP paths, and ports must match real workloads, and other policies may interact. In Istio/ASM, once at least one ALLOW policy applies to a workload, non-matching requests are denied per mesh authorization logic; test all routes, health endpoints, and gRPC handling. Pair `PeerAuthentication` (peer authentication) **with** `AuthorizationPolicy` (access control)—never rely on authorization rules without ensuring peer identity is authenticated.

### 11.4. Ingress and Egress in the Mesh

- **ASM ingress gateway mTLS:** external clients present certs, ingress verifies against CA; authorize by client principal/SPIFFE when configured.
- **East–west:** sidecar↔sidecar uses mTLS when both belong to the mesh with matching policies.
- **ASM egress gateway:** can upgrade outbound connections to mTLS toward partners when configured. Apps may send plaintext to local proxies before the egress gateway initiates outbound mTLS—**explicitly document that plaintext exists before the gateway**.
- The mesh does not automatically govern all RDS/OSS traffic: inspect external services, direct IPs, DNS exclusions, and bypass routes rather than assuming every network flow traverses a proxy.

## 12. ACK Ingress, Certificate Secrets, and Preventing Private Key Leaks

Without ASM, ACK typically uses the ALB Ingress Controller, Nginx ingress controller, or gateways. Each manages TLS differently:

| Layer | Where Certificate Resides | What to Verify |
|---|---|---|
| ALB HTTPS listener | Certificate Management Service/ALB binding | Certificate, SNI, TLS policy, mTLS edition, backend protocol |
| Nginx Ingress TLS | Kubernetes TLS Secret or secret integration | `tls.crt`/`tls.key`, namespace, RBAC, ingress host, and rotation |
| Spring Boot TLS | Java keystore/secret mount | SAN/chain, password, listener port, and keystore reload |
| ASM ingress gateway | Mesh gateway secret/certificate management | Client CA, SDS/rotation, AuthorizationPolicy |
| L4 passthrough | TLS keys on backend app | Backend identity, SNI/routing, L4 listener, and certificate rotation |

In Kubernetes, a `Secret` is not automatically a secure vault if RBAC is overly broad, encryption at rest is misconfigured, or keys are printed in pod specs/logs. Use policy-compliant secret management/CSI drivers, restrict `get/list/watch secrets`, audit access, and protect etcd/KMS encryption.

Running `kubectl describe pod` or dumping deployments during debugging can expose secret values in environment variables/args if misconfigured; avoid sharing raw outputs verbatim. **Never commit `tls.key` to Git** merely because an `Ingress` manifest references `secretName`.

## 13. TLS to RDS MySQL: Verify Hostnames, Don't Just Enable SSL

Alibaba Cloud **RDS for MySQL** provides **SSL encryption** depending on version/edition. Per documentation updated October 2026:

- SSL encryption **may be disabled by default**—never infer it from a private endpoint.
- Can be enabled for **internal or public endpoints** per service conditions; documentation warns **only one endpoint is protected at a time** in the described mode.
- Enabling/disabling SSL may trigger instance restarts and primary/secondary switchovers depending on engine/version; schedule and test reconnection.
- **Forceful SSL** supports only specific engine/minor versions; when enabled, it rejects plaintext clients.
- Read-only instances and proxy/read-write splitting endpoints may require separate TLS configuration.
- RDS MySQL in this documentation **does not support authenticating client identity via client TLS certificates**, so do not call it mutual TLS RDS; use DB accounts/privileges, network allowlists, and SSL server authentication.

### 13.1. Five `sslMode` Levels of MySQL Connector/J

| Mode | Encrypted? | Checks CA? | Checks Hostname? | Recommendation |
|---|---|---|---|---|
| `DISABLED` | No | No | No | Avoid on paths requiring encryption |
| `PREFERRED` | Attempts TLS but can fall back | Not guaranteed | No | Fails mandatory TLS requirements |
| `REQUIRED` | Yes, no plaintext fallback | Not adequately guaranteed | No | Enforces encryption only; insufficient against MITM |
| `VERIFY_CA` | Yes | Yes | No | Better than REQUIRED, still does not verify endpoint name |
| **`VERIFY_IDENTITY`** | Yes | Yes | **Yes** | Preferred when endpoint/SAN is valid and certificate chain is trusted |

`VERIFY_IDENTITY` gives strong protection when you have a **valid CA and an endpoint hostname matching the certificate**. If the server certificate lacks your hostname alias, fix the endpoint/certificate properly—**never** downgrade to `REQUIRED` and declare security complete.

### 13.2. Spring Boot and MySQL Connector/J

Illustrative configuration once RDS SSL is enabled and the CA/truststore is provisioned:

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://my-rds-instance.mysql.rds.aliyuncs.com:3306/orders?sslMode=VERIFY_IDENTITY&trustCertificateKeyStoreUrl=file:/run/secrets/db/rds-ca.jks"
    username: "order_app"
    password: "${DB_PASSWORD}"
    hikari:
      maximum-pool-size: 12
      connection-timeout: 2000
~~~

**Conditions**: URL hostname, RDS edition, JKS truststore, driver version, and truststore loading method must align with the MySQL Connector/J documentation in use. If the truststore requires a password, inject it via secure properties/secret injection rather than embedding it in JDBC URLs in logs or Git. In production, supply JDBC URLs and truststore paths via config servers/secret stores and verify how Spring/Hikari escapes URLs/secrets.

RDS docs provide `ApsaraDB-CA-Chain.pem` and may provide JKS truststores; verify the active trust anchor and CA rotation policy. Never import arbitrary certificates into the JVM default truststore.

### 13.3. Verifying via MySQL Session

~~~sql
-- Run inside an application connection or test session:
SHOW STATUS LIKE 'Ssl_cipher';
SHOW STATUS LIKE 'Ssl_version';
~~~

A non-empty `Ssl_cipher` shows that session is encrypted; confirming **server identity validation** still requires checking client `VERIFY_IDENTITY` config and running negative tests with wrong CAs/hostnames. `Ssl_cipher` alone does not prove the client checked the hostname.

## 14. TLS to OSS: HTTPS and Mandatory Bucket Policies

Alibaba Cloud Object Storage Service supports both HTTP and HTTPS. **Simply using `https://` URLs in code is insufficient** if another client or presigned URL can still call the bucket over HTTP. Use an **OSS bucket policy** to deny requests lacking secure transport.

Example bucket policy per OSS docs—replace the bucket name before deploying:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": ["oss:*"],
      "Principal": ["*"],
      "Resource": [
        "acs:oss:*:*:my-private-bucket",
        "acs:oss:*:*:my-private-bucket/*"
      ],
      "Condition": {
        "Bool": {
          "acs:SecureTransport": ["false"]
        }
      }
    }
  ]
}
~~~

**Warning:** policies apply to real buckets, including admin/data clients matching the condition. Apply first in a sandbox after backing up current policies and testing valid clients. Verify syntax/ARN/account placeholders in the OSS console before publishing; the console's **Access Method = HTTP → Deny** option is also documented by OSS.

| Measure | Goal |
|---|---|
| HTTPS endpoint + Java SDK CA/hostname validation | Protects app → OSS connection |
| Bucket policy denying HTTP | Prevents clients from bypassing via HTTP |
| RAM/STS least privilege | Restricts who can GET/PUT/LIST/DELETE objects |
| Bucket ACL = private and object ACL policies | Prevents unintended public exposure |
| SSE-KMS/SSE-OSS | Encrypts objects at rest; **distinct from TLS in transit** |
| PrivateLink/internal endpoint where suitable | Network isolation; **does not replace TLS validation** |
| Short-lived Presigned URLs | Limits temporary access scope/time; URLs remain bearer capabilities |
| Log redaction | Never write signatures/queries/tokens into app access logs |

When using a **custom domain** for OSS or **CDN**, configure certificates for the **exact domain clients visit** on OSS/CDN; Alibaba's default endpoint certificate does not automatically cover `files.example.com`.

## 15. TLS to Tair/Redis and Other Cloud APIs

Tair (Redis OSS-compatible) supports TLS depending on edition/engine/minor version. Alibaba Cloud introduced upgrades from legacy SSL to TLS starting in 2023; do not assume all instances share ports/protocols. With Java Lettuce/Redisson/Jedis:

1. Enable TLS on the instance/endpoint per supported edition.
2. Connect using compatible TLS URIs/configs, e.g., `rediss://...` when client-supported.
3. Trust the right CA and verify hostname/peer if configurable in the client.
4. Use Redis ACLs/passwords/identities and network allowlists; TLS **does not replace Redis authentication**.
5. Measure connection handshakes, throughput, and CPU/latency; never fall back to plaintext on failure.
6. Separate TLS failover/rotation tests from protocol/Redis command errors.

Alibaba Cloud OpenAPI/STS/KMS, Model Studio, OSS, and SaaS partners typically expose HTTPS endpoints; Java/SDK apps need accurate **Region, hostname, TLS validation, and signing/token authorization**. **TLS authenticates only the server**, while requests to OSS/OpenAPI still require RAM/STS/AccessKey signing or product-specific API keys.

## 16. "End-to-End" Authentication Has Multiple Layers

In design docs, **end-to-end authentication** should be stated concretely:

| Layer | Identity Example | Auth Mechanism | Subsequent Authorization Needed |
|---|---|---|---|
| Public client → ALB | Browser recognizes `api.example.com` | Public server cert / hostname verification | Has not proved the user is logged in |
| Partner → ALB | Partner client certificate | ALB mTLS listener with trusted CA | Which APIs can this partner access? |
| ALB → Spring Boot | ALB/network identity or backend HTTPS | Backend TLS/mTLS where topology supports | How should the app trust forwarded identity? |
| Workload A → B in ASM | SPIFFE/service account principal | Sidecar mTLS | AuthorizationPolicy; business tenant ACL |
| Spring Boot → RDS | RDS endpoint hostname | JDBC `VERIFY_IDENTITY` | DB user/privileges; SQL/table/row auth |
| Spring Boot → OSS | Bucket endpoint hostname | HTTPS + TLS validation | RAM/STS + bucket/object policy |
| Spring Boot → OpenAPI | API endpoint hostname | HTTPS + TLS validation | Signed request/API key permissions |
| User → application | OIDC/JWT/session | Signature, issuer, audience, expiration | RBAC/ABAC, resource owner, authorization |

**mTLS proves workload/certificate identity, not the business permissions of every user behind that workload.** For a multi-tenant backend, never lump all requests under one client cert and drop `tenantId`/ACLs.

### 16.1. Protecting Forwarded Identity Headers

TLS-terminating gateways may attach metadata like `X-Forwarded-Proto`, `X-Forwarded-For`, or client identity headers. These headers **must be sanitized at trusted proxies**:

- Proxies strip or overwrite same-named headers sent by clients.
- Backends accept traffic only from trusted proxies/ingresses, enforced via SGs/NetworkPolicies/mTLS or signed headers.
- When client identity is needed, use gateway-supported formats and verify provenance; never parse raw headers declared by browsers.
- Apps enforce authorization after authentication, preventing clients from supplying `tenant_id`, `role=admin`, or certificate DNs.
- Detect frontend `https` via trusted forwarded headers to issue correct redirects/secure cookies—never trust `X-Forwarded-Proto` from arbitrary IPs.

## 17. Truststores, Keystores, and Secret Management

### 17.1. Distinguishing Stores

~~~text
server-keystore.p12
  - server private key
  - server leaf certificate
  - intermediate certificate chain

server-truststore.p12
  - trusted CAs to verify client certs (if mTLS)

client-keystore.p12
  - client private key
  - client certificate chain

client-truststore.p12
  - trusted CAs to verify server certificates
~~~

**Keystore and truststore are not synonyms.** They may share JKS/PKCS12 formats, yet their contents and access controls differ. Root CA **private keys** must never be placed in ordinary workload keystores.

### 17.2. Secure Storage Channels

- Use Certificate Management Service/Private CA for issuance; use Alibaba Cloud KMS/Secrets Manager or approved secret managers to distribute keys/passphrases.
- In ACK, use RBAC/Secrets/CSI secret mounts properly; scope Pod ServiceAccounts, enforce encryption at rest, and enable auditing.
- On ECS, run Java under a service account with strict file ownership/permissions (e.g., `chmod 600` and proper group), never in shared world-readable paths.
- Never store secrets in Docker images, Git repos, chat, unencrypted Terraform state, debug logs, systemd command-line arguments, or CI artifacts.
- Rotations must account for **process reload/certificate reload**; swapping a keystore file on disk does not mean the JVM immediately uses the new cert.
- When secrets leak, do not just change the keystore password: **revoke/replace the certificate and rotate the private key** if the key leaked.

### 17.3. KMS and TLS Are Two Separate Concerns

KMS manages encryption keys and secrets; it **does not automatically enable TLS** on every connection. An OSS object with SSE-KMS is encrypted at rest, yet downloading over HTTP still exposes it to eavesdropping; conversely, HTTPS protects transit without guaranteeing storage encryption at rest. Configure and evaluate both layers independently.

## 18. TLS Security Policies: Versions, Algorithms, and Compatibility

| Choice | Goal | Notes |
|---|---|---|
| TLS 1.3 | Modern protocol, strong cipher suites | Legacy clients or old proxies may lack support |
| TLS 1.2 | Broad compatibility with modern Java and backend services | Select strong cipher suites, avoid weak algorithms |
| TLS 1.0/1.1 | Legacy | Deprecated from modern guidance; do not enable merely to avoid client upgrades |
| Cipher suites | Prefer AEAD, ECDHE/forward secrecy where supported | ALB/CLB policies differ from JVM; test real clients |
| RSA/ECDSA certs | Balance compatibility and performance | ALB has options by SNI/cipher/cert type |
| HSTS | Reduce browser downgrade risk once policy is proven | Public HTTPS domains only; assess subdomains/preload |
| Client authentication | mTLS per trust domain | Impractical for arbitrary general browsers/users |
| Certificate chain | Complete leaf/intermediate/root trust | Never distribute root private keys to clients |

Do not try to force one identical cipher list across ALB, nginx, JVM, and RDS. They have **different supported policies and certificate formats**. Choose the strongest policy compatible with verified clients under organizational security standards. Test Java 17, modern browsers, mobile SDKs, and actual partner integrations.

### 18.1. When a Legacy Client Supports Only TLS 1.0

Never downgrade system-wide policy to TLS 1.0 to accommodate one legacy partner. Safer approach:

1. Assess mandatory scope and set a partner upgrade deadline.
2. If temporary continuity is unavoidable, isolate a dedicated endpoint/segment with monitoring, exception approval, and an expiry date.
3. Prevent the legacy endpoint from accessing the same sensitive resources without compensating controls.
4. Retire the exception on the approved schedule.

## 19. Certificate Lifecycle: Issue → Deploy → Monitor → Rotate → Revoke

~~~mermaid
flowchart LR
    CSR["CSR / key generation"] --> ISSUE["CA issuance"]
    ISSUE --> STORE["Secret storage / inventory"]
    STORE --> DEPLOY["ALB / ECS / ACK / ASM deployment"]
    DEPLOY --> VERIFY["Check chain/SAN/expiry/handshake"]
    VERIFY --> MON["Expiry + error rate monitoring"]
    MON --> RENEW["New certificate/key issuance"]
    RENEW --> OVERLAP["Overlap trust & canary rollout"]
    OVERLAP --> RETIRE["Revoke/retire old identity & key"]
    RETIRE --> MON
~~~

### 19.1. Do Not Confuse Subscription Renewal with Certificate Replacement

2026 Certificate Management Service docs distinguish:

- **Renew subscription**: renewing contractual service/plan entitlement.
- **Issue new certificate**: CA issuing a certificate with a specific validity window.
- **Deploy new certificate**: updating the live listener/ingress/server.
- **Managed/hosted service**: some certificate types can auto-apply/auto-deploy under feature/config conditions; does not apply to all uploaded certs/servers/Regions.
- **Certificate expiry**: an existing certificate does not extend its validity merely because the subscription renewed.

In Certificate Management Service V2.0, behavior differs from legacy V1.0; 2026 documentation notes **automatic hosting does not equal automatic subscription renewal**, and certain self-managed deployments require separate mechanisms. Always probe **what certificate the server/ALB actually presents**, not just a "Renewed" status in the console.

### 19.2. Zero-Downtime Rotation

1. Inventory certificate IDs, SANs, owners, deployment targets, expiry dates, and client trust anchors.
2. Issue new certificate/key; if changing root/intermediate CAs, **distribute new trust to clients first**.
3. Canary-deploy on one listener/Pod/endpoint; test handshakes against old and new truststores as needed.
4. For ALB, update listener certificates/CA trust settings via product mechanisms; for Java/Pods, define smooth reload/restart.
5. Monitor TLS handshake failures, 4xx/5xx, latency, RDS/OSS connection errors, and user impact.
6. Roll out completely, keeping overlap long enough for clients/connection pools to switch certs.
7. Verify thumbprints and expiry on every public/private endpoint; never rely solely on deployment job success.
8. Revoke/disable old identities/keys and purge old secret copies per policy, **without breaking trust for unmigrated clients** before verification.

**mTLS cert rotation** can sever connections if server truststores trust only one root while clients and servers roll out at different times. The best plan uses **dual-trust overlap** and negative tests once the old root is revoked.

## 20. Commands to Inspect Certificates, TLS Versions, and Hostnames

Test only sandbox or explicitly authorized domains/endpoints.

### 20.1. Checking Public HTTPS

~~~bash
# Check hostname, chain, and validity on a public endpoint.
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -showcerts </dev/null
~~~

Inspect `Verify return code: 0 (ok)`, chain, SAN/hostname, TLS version, cipher, and the actual certificate sent by the server. Use `-servername` to send SNI. If the server uses a private CA, add `-CAfile private-root-ca.pem` trusted and fetched over an authenticated channel. **Never use `curl -k` or unverified `openssl s_client` as proof of security.**

### 20.2. Viewing Expiry and SAN of a Local Certificate

~~~bash
openssl x509 \
  -in server.crt \
  -noout -subject -issuer -dates \
  -ext subjectAltName
~~~

### 20.3. Checking a Private HTTPS Endpoint

~~~bash
curl --verbose \
  --cacert ./approved-private-ca.pem \
  --connect-timeout 3 --max-time 8 \
  https://order-api.prod.svc.internal:8443/health
~~~

### 20.4. Positive and Negative mTLS Tests

~~~bash
# Positive: client cert/key issued by trusted CA.
curl --verbose \
  --cacert ./server-ca.pem \
  --cert ./authorized-client.crt \
  --key ./authorized-client.key \
  https://secure-api.example.com/health

# Negative: omit client cert.
curl --verbose \
  --cacert ./server-ca.pem \
  https://secure-api.example.com/health

# Negative: present client certificate from untrusted CA.
curl --verbose \
  --cacert ./server-ca.pem \
  --cert ./wrong-client.crt \
  --key ./wrong-client.key \
  https://secure-api.example.com/health
~~~

With `curl`, failures may appear as handshake errors, connection resets, or gateway HTTP errors depending on the stack; base tests on **access denial and auth logs**, not one fixed HTTP code. Never use real customer certificates/keys in labs.

### 20.5. Java TLS Debugging When Truly Needed

~~~bash
# Enable temporarily in sandbox; output can be verbose and sensitive.
java -Djavax.net.debug=ssl:handshake \
  -jar order-api.jar
~~~

Java TLS debug logs print handshake metadata, certificate details, endpoints, and session structures, generating large log volumes. Never leave enabled permanently in production or paste raw debug logs into tickets/chat. If needed in production, enable time-boundedly, restrict access, and purge logs per policy.

## 21. Troubleshooting: TLS Handshakes, Hostnames, and Routes

| Symptom | Possible Cause | Verification Steps |
|---|---|---|
| `PKIX path building failed` | CA missing from truststore, missing intermediate, wrong truststore | Inspect chain via `openssl`, confirm approved CA |
| `No subject alternative DNS name matching` | Endpoint hostname absent from SAN | Fix endpoint or issue cert with matching SAN |
| `certificate_unknown` | CA rejected, invalid client cert, or missing trust | Inspect server/client truststores and mTLS peer logs |
| `bad_certificate` / `certificate_required` | Wrong/expired/missing client certificate | Check client PKCS12 and ALB/Java mTLS config |
| `handshake_failure` | Incompatible cipher suites/TLS version or client-auth | Compare TLS policies and JDK/ALB versions |
| `protocol_version` | Legacy TLS client, server disabled TLS 1.0/1.1 | Upgrade client; grant only reviewed exceptions |
| `502 Bad Gateway` after ALB switches to HTTPS backend | Backend listening on HTTP or bad TLS/health check | Check server group HTTPS, port, cert, health checks |
| RDS `SSL connection error` | SSL disabled, wrong endpoint, invalid trust/hostname | Check RDS SSL tab, JDBC mode, truststore, session cipher |
| Java calls OSS and hits `SSLHandshakeException` | Bad URL endpoint alias/cert or proxy TLS | Check hostname, CA, Region, custom domain |
| Some Pods fail after rotation | Truststore/cert not reloaded, secret not synced | Compare fingerprints across Pods, check rollout/canary |
| ASM mTLS `PERMISSIVE` still accepts plaintext | Policy not STRICT yet or traffic bypasses mesh | Inspect policies, sidecars, scope/namespace, gateway path |
| ASM mTLS `STRICT` blocks a legacy service | Sidecar not injected, trust domain mismatch | Canary migrate, inject/authorize service first |
| `curl -k` succeeds while normal curl fails | Chain/hostname validation failed | Never use `-k` in production; fix PKI |
| TLS passes yet HTTP 403 | Wrong authz/JWT/RAM/OSS policy/DB privileges | Separate TLS layer from app authorization |

### 21.1. Hop-by-Hop Investigation

For client → ALB → Java → RDS:

1. Can the client resolve the hostname and open TCP 443 to the right public endpoint?
2. Can Browser/OpenSSL verify the **ALB certificate + SAN**?
3. Did ALB log a TLS handshake/mTLS authentication failure?
4. Is the backend server group HTTP or HTTPS? If HTTPS, are port 8443 and backend listener/health checks valid?
5. Do Spring Boot logs show the request reaching the controller? Are trusted forwarded headers/secure cookies right?
6. Which endpoint, `sslMode`, CA, and hostname validation is Java JDBC using for RDS?
7. Does RDS `Ssl_cipher` show a non-empty value for that exact test session?
8. Is the connection issue TLS, or security groups, NACLs, VPC routes, DB credentials, IAM, or CPU/connection pools?
9. After certificate rotation, did all Pods/clients receive the new truststore?
10. Were there expiry, handshake error, or cert rotation incidents/alerts around the same timestamp?

**An `SSLHandshakeException` is never a valid reason to disable TLS verification.** Isolate the exact hop and root cause.

## 22. Logging, Metrics, and Auditing Without Leaking Secrets

TLS needs telemetry, but telemetry must not become a leak channel.

| Signal | Safe Example Fields | Never Log |
|---|---|---|
| TLS handshake failure count | endpointAlias, environment, exceptionType, tlsVersion | Private key, password, full headers |
| Certificate expiry | certID, SAN alias, notAfter, owner | Keystore password, private key bytes |
| ALB frontend metrics | TLS policy, 4xx/5xx, handshake/SSL error count if available | Client credentials or raw JWTs |
| ASM mTLS | workload principal alias, policy decision, connection error | Raw certificate/private key, user PII |
| Java outbound | partnerAlias, durationMs, error category, traceId | Full signed OSS URLs, DB credentials |
| RDS | configured sslMode, connection failures, session cipher probe | Full JDBC URL with password |
| Certificate change audit | actor role, change ticket, timestamp, deployment status | Secret payloads in audit logs |
| Billing | cert renew count, PCA quota, ALB/ASM resources | Customer personal data |

- Use **Alibaba Cloud CloudMonitor, ARMS, SLS/Log Service, and service dashboards** per supported edition to observe both apps and TLS endpoints.
- Alert on nearing certificate expiry, certificate deployment failures, handshake error rates, ALB 502s, RDS SSL session failures, and ASM authorization denials.
- Never treat "SSL handshake errors = 0" as proof every hop is encrypted. A **plaintext backend** runs healthily with zero TLS errors!
- Probe the certificate **actually presented via SNI on the real endpoint**, even when the console shows renewed.
- Never disable validation or trust unverified self-signed roots in automated probes.
- Set appropriate retention/permissions for TLS debug logs and certificate inventories.

## 23. Cost and Performance of TLS

TLS adds CPU/latency during handshakes and encryption/decryption, which is generally a necessary cost to protect data. Measure instead of guessing:

- **Handshakes** add round trips and CPU; connection reuse, TLS session resumption, and HTTP/2 reduce per-request overhead.
- **mTLS** requires client certificates and CA/trust policies, affecting interoperability more than raw payload encryption CPU.
- **Two-hop HTTPS** increases TLS sessions and termination points, but satisfies ALB-to-backend encryption requirements.
- **ASM sidecars/ingress/egress** consume CPU/memory and can affect latency; size ACK requests/limits and monitor throughput.
- **PCA** and public certificates incur fees/quotas and operational cost; certificate hosting/deployment and KMS/Secrets Manager may incur separate charges.
- **Log retention/monitoring** also affects SLS/ARMS costs.
- **RDS SSL enable/disable** can trigger restarts/switchovers and add CPU load. Benchmark on realistic workloads, not a single query.
- **Certificate rotation** needs automation and canaries to avoid downtime; outage risk from expired certs usually outweighs lifecycle costs.

Never optimize latency by downgrading `VERIFY_IDENTITY` to `REQUIRED` or turning off TLS for RDS/OSS when policy requires endpoint verification. Optimize via persistent connections, proper pooling, session reuse, gateway sizing, and cleaner traffic paths.

## 24. Step-by-Step Production Deployment Process

### Phase 1: Inventory and Threat Model

- Map TLS hops: browser ↔ ALB/CDN/WAF ↔ Java ↔ RDS/OSS/Tair/microservices.
- For each hop, record hostname, port, client, server, CA/trust, TLS version, owner, and termination point.
- Classify data and compliance obligations; decide where **two-hop HTTPS, workload mTLS**, or **true passthrough** is required.
- Define identity mappings: certificate principals, service accounts, JWT scopes, RAM/STS/DB users.
- Inventory root/intermediate CAs, certificate expiry dates, and rotation workflows.

### Phase 2: Trust Design

- Public domains via public CAs and appropriate ALB listeners.
- Internal services via PCA or ASM CAs scoped by trust domain.
- Restrict private key access; define SAN/EKU and certificate lifetimes per policy.
- Establish dedicated truststores for internal CAs; avoid mutating global JVM truststores unnecessarily.
- Enforce authorization policies after peer authentication; never omit business ACLs.

### Phase 3: Sandbox / Canary Deployment

- Provision sandbox listeners/secrets/certificates without reusing production keys.
- Enable backend HTTPS where needed; verify ALB edition/backend protocol.
- Configure RDS SSL, Connector/J `VERIFY_IDENTITY`, and OSS HTTPS-only bucket policies.
- For ASM, test `PERMISSIVE` during migration, then move to `STRICT` once all clients are compatible.
- Run positive and negative TLS/mTLS/hostname/expired-certificate tests.

### Phase 4: Operational Hardening

- Verify SGs/NetworkPolicies/private routing, not just TLS.
- Enable cert expiry/handshake failure alerts, SLS/ARMS traces, and operation audits.
- Test rolling updates and cert rotation without losing service identity/authorization.
- Maintain a revoke/rotate plan for compromised private keys and inspect logged/cached data.
- Maintain rollback plans **that never disable CA verification or fall back to plaintext**. On bad certs, roll back to a valid, approved cert/trust policy.

### Phase 5: Approval and Scaling

- Produce a per-hop report with evidence, owners, cost, downtime windows, and exceptions.
- Use IaC/versioned configs for listeners, TLS policies, ASM PeerAuthentication/AuthorizationPolicy, and secret references.
- Review p95/p99 performance, handshake errors, CPU, and cert rotation.
- Periodically review CA trust, unused certs, exception expirations, and compromised workload identities.

## 25. Hands-on Lab: Securing a Java Ordering App on ACK

**Context:** `order-api` runs in ACK behind a public ALB serving `api.example.com`; the Java backend accesses RDS MySQL, OSS for storing invoices, and a `billing-worker` service in the same cluster. The goal is **ensuring traffic is encrypted on every chosen hop, with service and user identities properly verified**.

### Part A: Public and Backend TLS

1. Using a valid organization-controlled sandbox domain, issue a public certificate via Certificate Management Service.
2. Create an ALB HTTPS listener on 443, attach the certificate and a TLS security policy suited to test clients.
3. Verify with `openssl s_client` for hostname/SNI and certificate chain.
4. Deploy Spring Boot HTTPS on port 8443 using an SSL bundle with a private server certificate.
5. Create an **HTTPS** backend server group per supported edition and verify no plaintext HTTP remains on ALB→app via permitted config/packet inspection.
6. Explicitly note ALB still terminates frontend TLS—do not call it cryptographic TLS passthrough.
7. Test a probe using a wrong hostname and confirm client certificate validation fails.

### Part B: Internal Workload mTLS

1. Create `order-dev` and `billing-dev` namespaces in an ASM-enabled ACK sandbox.
2. Inject sidecars for `order-api` and `billing-worker` and verify mTLS traffic.
3. Start with PERMISSIVE to inspect legacy traffic, then apply `PeerAuthentication STRICT` to the test namespace.
4. Create an `AuthorizationPolicy` allowing only the `billing-worker` service account to call `/internal/orders/*`.
5. Test an unauthorized Pod calling the endpoint: requests must be denied by policy even though networking allows reachability.
6. Test a non-mesh plaintext client: STRICT must reject it within policy scope.
7. Verify SPIFFE/service account identities rather than assuming Pod labels are cryptographic identities.

### Part C: TLS to Data Services

1. On a compatible RDS sandbox, enable SSL, retrieve the CA bundle, and configure Java Connector/J `VERIFY_IDENTITY`.
2. Query `Ssl_cipher` and `Ssl_version` in the session, and verify failure with invalid CAs/hostnames.
3. Create a sandbox OSS bucket, apply a **deny HTTP** bucket policy, and verify HTTPS works while HTTP is denied.
4. For a TLS-enabled Tair/Redis sandbox, use a TLS client protocol and verify server trust; do not assume all Redis instances share ports/CAs.
5. Use dedicated RAM/STS and DB accounts; never treat TLS as data authorization.

### Part D: Rotation, Negative Tests, and Auditing

1. Issue a new cert via sandbox PCA, adding the new root/intermediate trust to clients first.
2. Rolling-reload one Pod/sidecar and verify remaining Pods stay connected.
3. Test expired cert / wrong SAN / wrong client identity; log error categories without disabling validation.
4. Alert on nearing cert expiry and rising TLS handshake failures; inspect ALB/Java/ASM/RDS logs.
5. Report before/after: TLS hops, verification modes, server/client identities, p95/p99, CPU, renewal/rotation evidence, and costs.
6. Clean up **sandbox** secrets, certificates, and resources by owner/ID; never revoke root CAs or delete production certificates.

**Passing criteria:** evidence exists for each TLS hop, accurate SAN/chain/hostname, ALB re-encryption described accurately, RDS uses `VERIFY_IDENTITY`, OSS denies HTTP, mTLS protects inter-workload calls, and AuthorizationPolicy blocks unauthorized services; rotation succeeds without forcing clients onto plaintext fallbacks.

## 26. Test Matrix

| ID | Scenario | Result to Prove |
|---|---|---|
| T01 | Client accesses public HTTPS with valid hostname | Handshake and chain verification succeed |
| T02 | Client uses hostname absent from SAN | Certificate verification fails |
| T03 | Expired certificate | Client rejects or gateway reports appropriate error |
| T04 | Certificate missing intermediate | Handled per trust chain, validation not disabled |
| T05 | Server supports only TLS 1.0, client enforces TLS 1.2+ | Handshake fails per policy |
| T06 | ALB frontend HTTPS with HTTP backend group | Flagged as remaining plaintext backend hop |
| T07 | ALB backend group HTTPS and Java serves HTTPS | Backend TLS works, no 502 from protocol mismatch |
| T08 | ALB HTTPS listener requires mTLS, client omits cert | Rejected |
| T09 | ALB mTLS with client cert from wrong CA | Rejected |
| T10 | Java client TLS with valid private CA trust | HTTPS succeeds |
| T11 | Java client truststore has wrong CA | Expected `PKIX/SSLHandshakeException` |
| T12 | Java keystore lacks client private key | mTLS fails |
| T13 | ASM PERMISSIVE receives plaintext in scope | Gap recorded for migration |
| T14 | ASM STRICT rejects non-mesh/plaintext client | Policy enforced, no fallback |
| T15 | Valid mTLS yet AuthorizationPolicy forbids | Denied at authorization |
| T16 | Missing RAM/JWT permissions despite valid TLS | Business API/OSS still denies |
| T17 | RDS `sslMode=PREFERRED` with non-TLS server | May fall back; **fails** mandatory requirement |
| T18 | RDS `VERIFY_IDENTITY` with valid CA and hostname | JDBC succeeds and `Ssl_cipher` non-empty |
| T19 | RDS `VERIFY_IDENTITY` with wrong hostname alias | JDBC fails; never downgraded to REQUIRED |
| T20 | OSS HTTPS-only bucket policy, attempt HTTP | HTTP denied even if client has valid keys |
| T21 | OSS HTTPS with missing RAM permissions | TLS OK but OSS API denied |
| T22 | Client cert rotated before server trusts new root | Controlled failure; resolved via dual-trust overlap |
| T23 | Cert file replaced without reloading JVM | Probe detects old cert, safe restart/reload applied |
| T24 | ALB cert renewal completes while listener keeps old cert | Probe detects mismatch by fingerprint/expiry |
| T25 | TLS handshake failures spike post-rollout | Alert fires and policy rollback runs, never plaintext |
| T26 | Inspect logs/debug output | No private keys, keystore passwords, or authorization headers leaked |
| T27 | Browser starts on HTTP before HSTS | Flagged as unprotected first request; redirect cannot encrypt prior request |
| T28 | Cross-region/egress endpoint changes DNS | Hostname, CA, VPC routing, and Region validated |
| T29 | Valid client cert whose identity permissions were revoked | Authorization blocks despite completed TLS |
| T30 | Reduce CPU/replicas with mTLS enabled | P95/p99, connection count, and gateway capacity within budget |

All failure injection, invalid certificate tests, network probing, and policy changes must run inside an **authorized sandbox**, without affecting customers or production databases.

## 27. Common Pitfalls

1. **Equating HTTPS on ALB with TLS to Spring Boot.** Backends may still run HTTP.
2. **Equating two-hop HTTPS with proxy blindness.** ALB terminates and decrypts in between.
3. **Enabling mTLS on ALB and expecting Spring Boot to see browser certs.** Backends see a separate TLS session.
4. **Enabling TLS without verifying hostname/SAN.** Encrypted, yet exposed to MITM.
5. **Using RDS `sslMode=REQUIRED` and claiming server identity verification.** Requires `VERIFY_IDENTITY` and the proper CA.
6. **Assuming private endpoints/VPCs are automatically encrypted.** Private networks are not TLS.
7. **Using one private root CA/key across all environments without isolation.** Key compromise impacts everything.
8. **Putting private keys in container images or repos.** Leaks via registries and backups.
9. **Fixing PKIX errors with `trustAll` or `curl -k`.** Disables target authentication.
10. **Using client certs lacking `clientAuth` EKU or with wrong SAN identity.** Causes mTLS failures.
11. **Trusting a CA without restricting principals/AuthorizationPolicies.** Any valid cert holder could gain overly broad access.
12. **Confusing workload mTLS with user authorization.** Users still need JWTs/sessions/ACLs.
13. **Enabling ASM STRICT before all services have sidecars/trust.** Breaks legacy paths.
14. **Ignoring sidecar-bypass paths or direct outbound IPs.** Leaves plaintext gaps.
15. **Assuming ALB backend HTTPS proves strict backend cert validation.** Check actual product behavior.
16. **Assuming certificate "renewed" means the new cert is deployed.** Probe real endpoints.
17. **Rotating CAs without dual-trust overlap.** Breaks all legacy clients simultaneously.
18. **Issuing public certs for ineligible internal hostnames.** Wrong trust model.
19. **Leaving HTTP OSS bucket access open.** Another SDK can bypass HTTPS.
20. **Checking only `Ssl_cipher` and assuming JDBC verified hostnames.** Session cipher does not prove verification mode.
21. **Trusting arbitrary client-sent forwarded headers.** Easy identity/protocol spoofing.
22. **Enabling TLS 1.0 globally for one legacy partner.** Weakens the entire service.
23. **Keeping long-term TLS debug logs with secrets/metadata.** Causes leaks and unnecessary costs.
24. **Omitting TLS CPU/latency and cert rotation from capacity planning.** Causes outages under traffic growth.

## 28. Pre-Production Checklist

- [ ] Mapped every TLS hop and all plaintext/termination boundaries.
- [ ] Public domains use valid certs, matching SANs, trusted CAs, and verified TLS policies.
- [ ] Clearly specified whether ALB uses frontend HTTPS, HTTP/HTTPS backend, or L4 passthrough without conflating properties.
- [ ] For ALB mTLS, verified edition, HTTPS listener, trusted CA, and client certificates.
- [ ] App knows the exact trusted forwarded-identity mechanism; never trusts raw client headers.
- [ ] Internal services have proper private CA/ASM identities without sharing root private keys.
- [ ] Spring Boot keystores/truststores mounted securely with appropriate TLS listeners and client-auth modes.
- [ ] Zero `trust-all`, `HostnameVerifier=true`, `curl -k`, or JDBC `sslMode=PREFERRED` on critical paths requiring TLS.
- [ ] ACK/ASM sidecars and PeerAuthentication verified; STRICT enabled only when migration is ready.
- [ ] ASM AuthorizationPolicy/RBAC/ABAC deployed alongside mTLS without dropping user/tenant checks.
- [ ] RDS SSL supported and enabled on the right endpoint; clients use `VERIFY_IDENTITY`, valid CA, and SAN.
- [ ] RDS read replicas/proxies have dedicated TLS as needed; restart/switchover risks accounted for.
- [ ] OSS bucket policy denies HTTP; HTTPS endpoints and custom domain certs are valid.
- [ ] Redis/Tair/OSS/OpenAPI clients verify certificates/hostnames per SDK version.
- [ ] Certificate private keys absent from Git/images/logs; secrets follow least privilege and are audited.
- [ ] Certificate expiry/rotation/revocation have owners, alerts, dual-trust overlap, and safe rollbacks.
- [ ] Positive/negative TLS/mTLS/hostname/authorization tests executed in sandbox.
- [ ] ALB/Java/ASM/RDS logs/metrics track handshake errors, 502s, p95/p99, CPU, and latency.
- [ ] Budgeted costs for public CA/PCA/CAS, KMS/Secrets Manager, ALB/ASM resources, and logging.
- [ ] Documented exceptions for legacy clients with retirement deadlines and approvers.

## 29. Self-Check Questions

1. Can a website using HTTPS on ALB and HTTP to the backend be considered encrypted across all hops?
2. How does HTTPS client → ALB → HTTPS Java differ from TLS passthrough?
3. Why doesn't a private IP inside a VPC prove payloads are encrypted?
4. How do public CAs and private CAs differ in trust distribution and use cases?
5. What distinct roles do SAN and SNI play?
6. Why might an unexpired certificate still be rejected by a client?
7. What different contents do a truststore and a keystore hold?
8. Does ALB mTLS authenticate business end-users or only the TLS client peer?
9. Which ALB edition/listener conditions support client certificate authentication?
10. If Spring Boot behind ALB sets `client-auth: need`, which session's certificate does Java receive?
11. In ASM, how do PERMISSIVE and STRICT differ?
12. Can mTLS replace AuthorizationPolicy/JWT/RAM?
13. Why does certificate rotation require dual-trust overlap?
14. What protection gap separates RDS MySQL `REQUIRED` from `VERIFY_IDENTITY`?
15. What does `SHOW STATUS LIKE 'Ssl_cipher'` confirm, and what does it not confirm?
16. Why enforce an OSS bucket policy denying HTTP instead of only using HTTPS URLs in SDKs?
17. Does Certificate Management Service subscription auto-renewal ensure listeners use a new certificate?
18. What causes `PKIX path building failed`, and what fixes are unsafe?
19. When a Java HTTPS client calls a host by IP instead of a DNS name in the SAN, what happens?
20. Which log/metric fields should be collected to monitor mTLS failures without leaking keys?
21. For gRPC/mTLS via ALB/ASM, what must be checked beyond port 443 being open?
22. How do you confirm private RDS traffic is genuinely encrypted and verifying server hostnames?
23. Why do WAF, SG, JWT, and TLS mitigate different risks?
24. If a partner loses business authorization while their client cert has not expired, how should the system respond?

## 30. Official References

The Alibaba Cloud documents below were cross-checked against 2026 product releases. Features, console labels, Regions, editions, SSL/TLS policies, and APIs may change; always check your real environment before deploying.

**Public TLS, ALB, and certificate lifecycle**

- [Alibaba Cloud ALB — Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates) — server certificates, SNI, mTLS CAs, edition and listener restrictions.
- [Alibaba Cloud ALB — HTTPS Mutual Authentication](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-mutual-authentication-on-an-https-listener) — client certificates, trust chains, and ALB mTLS listener setup.
- [Alibaba Cloud ALB — End-to-end HTTPS encryption](https://www.alibabacloud.com/help/en/slb/application-load-balancer/end-to-end-data-transfer-over-https) — HTTPS frontends and HTTPS backend groups.
- [Alibaba Cloud ALB — Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — HTTP/HTTPS/gRPC backend protocols, editions, and health checks.
- [Certificate Management Service — SSL Certificates V2.0](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-management-v2-operation-guide) — issuing, deploying, and managing public certificates.
- [Certificate Management Service — Enable certificate hosting](https://www.alibabacloud.com/help/en/ssl-certificate/enable-certificate-hosting) — distinguishing auto-management from subscription auto-renewal.
- [Certificate Management Service — Certificate renewal/expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal) — issuing and deploying new certificates to avoid expiration.
- [Certificate Management Service — Deploy certificates to cloud services](https://www.alibabacloud.com/help/en/ssl-certificate/deploy-ssl-certificates-to-alibaba-cloud-services) — updating SLB, WAF, CDN, and supported services.
- [Private CA — Purchase and enable private CA](https://www.alibabacloud.com/help/en/ssl-certificate/purchase-and-enable-a-private-ca) — root/intermediate PKI for internal services.
- [Private CA — Manage private certificates](https://www.alibabacloud.com/help/en/ssl-certificate/manage-private-certificates) — issuing server/client certs, revocation, and trust management.

**ACK/ASM and service authentication**

- [Alibaba Cloud ASM — End-to-end mTLS encryption](https://www.alibabacloud.com/help/en/asm/sidecar/use-asm-to-implement-application-end-to-end-mtls-encryption) — ingress, east–west, egress, workload identity, certificate rotation, PERMISSIVE/STRICT.
- [Alibaba Cloud ASM — Zero Trust security overview](https://www.alibabacloud.com/help/en/asm/sidecar/overview-of-zero-trust-security) — peer authentication and request authentication.
- [Alibaba Cloud ASM — mTLS ingress and authorization](https://www.alibabacloud.com/help/en/asm/sidecar/use-cases/configure-mtls-service-on-asm-ingress-gateway-and-restrict-specific-client-access) — client cert/SPIFFE, AuthorizationPolicy.
- [Alibaba Cloud ASM — Manage TLS certificates](https://www.alibabacloud.com/help/en/asm/sidecar/use-the-certificate-management-feature-of-asm) — multi-cluster certificate lifecycle.

**RDS, OSS, and data services**

- [Alibaba Cloud RDS MySQL — Configure SSL encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-a-cloud-certificate-to-enable-ssl-encryption) — enabling TLS, force SSL, CA, certificate rotation, modes, and session validation.
- [Alibaba Cloud RDS MySQL — Connect using SSL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/ssl-connect-to-the-rds-mysql-database) — JDBC modes `VERIFY_CA`/`VERIFY_IDENTITY`.
- [Alibaba Cloud OSS — HTTPS-only bucket policy](https://www.alibabacloud.com/help/en/oss/tutorial-example-using-the-bucket-policy-to-access-oss-resources) — denying HTTP requests.
- [Alibaba Cloud OSS — Access over HTTPS](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-by-https-protocol) — endpoints, custom domain certificates, and enforcing HTTPS.
- [Alibaba Cloud Tair/Redis — TLS upgrade](https://www.alibabacloud.com/help/en/redis/product-overview/encryption-upgrade-from-ssl-to-tls) — SSL/TLS by version and support changes.
- [Spring Boot — SSL bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html) — reusable JKS/PKCS12/PEM SSL configuration.
- [Oracle Java 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — SSLContext, HTTPS client, and authentication.

**Conclusion:** **Public TLS** protects domain identity and data at the Internet edge; **internal TLS** protects transit between workloads/cloud services; **mTLS** adds mutual authentication; **authorization** governs what that identity may do. To claim a system is "end-to-end encrypted", specify **every TLS hop and decryption point**, verify real certificate chains and hostnames, safeguard private keys, and prove user/service permissions through independent policies.

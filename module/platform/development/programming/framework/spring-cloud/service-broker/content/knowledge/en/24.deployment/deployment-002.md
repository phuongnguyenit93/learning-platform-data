# Configuring TLS, Reverse Proxies, and Public Paths

Spring Cloud Service Broker is typically deployed behind an ingress controller, load balancer, or reverse proxy. Platforms such as Cloud Foundry require a stable HTTPS URL to call Open Service Broker API (OSB API) endpoints, such as `GET /v2/catalog`, `PUT /v2/service_instances/{instance_id}`, and `GET .../last_operation`. Public endpoint configuration must ensure valid certificates, accurate request routing to the Spring application, preservation of headers and query parameters, and protection of authentication credentials from exposure.

TLS protects the connection from the platform to the public endpoint. The reverse proxy routes requests to the broker and may terminate TLS or re-encrypt the connection to the backend. Spring Boot needs to know the true external scheme, host, and port when generating URLs or handling redirects. If the proxy rewrites paths or strips headers improperly, OSB requests can fail even while the broker application is running normally.

## 1. Deployment Architecture

A common deployment places the broker behind a reverse proxy:

```mermaid
flowchart LR
    P[Cloud Foundry / Kubernetes platform] -->|HTTPS :443| LB[Load balancer / Ingress]
    LB -->|Internal HTTP or HTTPS| RP[Reverse proxy]
    RP -->|Internal HTTP or HTTPS| APP[Spring Cloud Service Broker]
    APP --> DB[(Broker database)]
    APP --> PR[Provider API]
```

Component responsibilities:

- **Public DNS:** maps the broker hostname to the ingress/load balancer address.
- **TLS endpoint:** presents the certificate to the platform and encrypts the connection.
- **Reverse proxy:** routes paths and forwards the HTTP method, headers, query string, and body.
- **Spring Boot:** handles OSB authentication, catalog, lifecycle requests, and operations.
- **Provider adapter:** calls database services, the Kubernetes API, or cloud providers.

The load balancer and reverse proxy can be combined in a single ingress controller. What matters is defining clearly where TLS is terminated, where certificates are validated, and which hops remain encrypted.

## 2. Choosing a Public URL for the Broker

The public URL is the address the platform stores when registering the service broker. For example:

    https://broker.example.com

The platform calls OSB paths relative to this base URL:

    GET    https://broker.example.com/v2/catalog
    PUT    https://broker.example.com/v2/service_instances/{instance_id}
    PATCH  https://broker.example.com/v2/service_instances/{instance_id}
    DELETE https://broker.example.com/v2/service_instances/{instance_id}

The base URL must remain stable throughout the broker registration lifecycle. When changing the hostname, path prefix, or certificate authority, update the platform configuration according to the platform's broker registration workflow.

A good public URL should:

- Use HTTPS and a hostname resolvable from the platform's network.
- Have a valid certificate for that hostname.
- Route to the right broker environment.
- Not depend on mutable Pod, container, or virtual machine addresses.
- Not contain usernames, passwords, tokens, or secrets in the URL.
- Have a consistent path prefix if the broker is deployed under a subpath.

Do not use localhost, internal IP addresses, or Kubernetes service DNS as the broker URL if the platform calls from outside that network. For an in-cluster internal broker, use an internal URL only when the platform controller actually runs in-cluster and DNS/network policies allow it.

## 3. TLS Certificates, Hostnames, and SNI

When the platform connects to an HTTPS broker, the TLS client validates the server certificate. The certificate must include a Subject Alternative Name (SAN) containing the hostname the platform uses. A Common Name alone should not be treated as a substitute for SAN in modern configurations.

Checks to perform:

1. The certificate is valid at connection time.
2. The SAN matches the public hostname.
3. The certificate chain leads to a CA trusted by the platform.
4. The certificate has appropriate extended key usage for a TLS server.
5. The TLS protocol and cipher suites meet security baselines.
6. DNS points to the right ingress/load balancer and SNI selects the right certificate when hosting multiple hostnames.

Example certificate inspection from a machine that can reach the public endpoint:

```bash
openssl s_client -connect broker.example.com:443 -servername broker.example.com -showcerts
```

The -servername flag sends SNI so the server picks the certificate matching the hostname. After connecting, inspect the chain, expiration, and SAN; simply opening a TCP connection does not prove the certificate is valid.

Use TLS 1.2 or higher and prefer TLS 1.3 where supported by all components. Disable legacy SSL and weak TLS versions per environment policy. Never disable certificate verification on the platform or in the controller's HTTP client to work around CA/hostname errors; fix the certificate chain or trust store instead.

## 4. Two TLS Models Between Proxy and Broker

### 4.1. TLS Termination at Ingress

The ingress receives HTTPS from the platform, validates/presents the server certificate, and decrypts the request. It then forwards HTTP to Spring Boot over an internal network:

    Platform -- HTTPS --> Ingress -- HTTP private network --> Spring Boot

The advantage is centralized certificate management at the ingress and simpler TLS configuration in the application. The risk is unencrypted traffic after the ingress. Use this model only when the backend hop is on a controlled network with network policies/firewalls blocking direct access and does not traverse untrusted networks.

Never expose the backend HTTP port to the Internet or unrelated workloads. If the broker handles credentials or binding secrets, consider encrypting the internal hop as well.

### 4.2. TLS Re-encryption

The ingress terminates TLS from the platform and then opens a new TLS connection to Spring Boot:

    Platform -- HTTPS --> Ingress -- HTTPS --> Spring Boot

This model encrypts both hops. A separate internal certificate can be used for the backend. If mutual authentication is required, use mTLS between the ingress and the broker; the broker or service mesh then verifies the proxy's client certificate.

TLS re-encryption does not automatically guarantee that the ingress is a trusted proxy. Verify backend certificates, restrict network access, and reject forwarded headers from untrusted sources.

### 4.3. Choosing a Model

| Criterion | TLS termination | TLS re-encryption |
|---|---|---|
| Platform TLS client validates | Ingress certificate | Ingress certificate |
| Ingress-to-broker encryption | No, if using HTTP | Yes |
| Backend certificate management | No TLS cert needed on app | Requires certificate/trust config |
| Operational configuration | Simpler | More complex |
| Best suited for | Protected private backend networks | Multi-zone networks or hop-by-hop encryption requirements |

Choose the model based on network boundaries, data policies, and certificate management capabilities. Regardless of the model chosen, the platform must still connect to the public endpoint over HTTPS.

## 5. Reverse Proxy Must Preserve the OSB Contract

A reverse proxy must not alter the semantics of OSB requests. For every request, the proxy must accurately forward:

- HTTP method: GET, PUT, PATCH, or DELETE.
- OSB path, such as /v2/catalog and /v2/service_instances/{id}.
- Query parameters, especially accepts_incomplete and operation.
- The Authorization header used for Basic Authentication.
- X-Broker-API-Version if sent by the platform.
- Content-Type, Accept, and the JSON body.
- Request correlation headers if present.

Example update request:

```http
PATCH /v2/service_instances/db-123?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <redacted>
X-Broker-API-Version: 2.17
Content-Type: application/json

{"service_id":"postgresql-v1","plan_id":"standard-v2","parameters":{"storage_gb":200}}
```

The proxy must forward the PATCH method, the accepts_incomplete=true query parameter, and the JSON body intact. If the proxy only allows GET/POST or strips query strings, lifecycle operations will fail or unexpectedly fall back to synchronous processing.

Do not cache OSB endpoint responses by default. The catalog may have its own caching policy if permitted by the broker and platform, but binding responses, credentials, last_operation, and state-dependent responses must be forwarded per live request. In particular, never cache responses containing credentials, tokens, or connection details.

## 6. Configuring Nginx as a Reverse Proxy

The following example shows Nginx terminating TLS and forwarding to Spring Boot listening on an internal network. The public path is preserved:

```nginx
upstream service_broker {
    server 10.20.0.15:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name broker.example.com;

    ssl_certificate     /etc/nginx/tls/broker-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/broker-private-key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://service_broker;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Broker-API-Version $http_x_broker_api_version;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
}
```

This is an illustrative configuration; adjust upstream addresses, certificate paths, timeouts, and logging policies for your environment. Nginx forwards most request headers by default, but this example makes key OSB headers explicit. Do not write the Authorization header to access logs.

If the broker handles a synchronous request that takes longer than proxy_read_timeout, the proxy may close the connection even while the provider is still working. Long-running provision/update/deprovision flows should use the OSB asynchronous flow: the broker persists the operation, returns 202 quickly, and the platform polls last_operation. Proxy timeouts must still be sufficient for catalog, binding, and valid synchronous requests.

Do not configure the proxy to automatically retry PUT/PATCH/DELETE mutations on upstream timeout unless retry safety has been proven under an idempotency contract. The proxy cannot know whether the broker already executed side effects before the connection dropped. Blind retries can create duplicate resources or execute deprovisioning twice.

## 7. Deploying the Broker Under a Path Prefix

Some organizations want to expose the broker under a URL such as:

    https://api.example.com/service-broker

The platform then calls:

    https://api.example.com/service-broker/v2/catalog

Choose one consistent path-handling strategy:

**Option A: Spring Boot receives the path prefix.** The application is configured with context path /service-broker, and the proxy forwards the full path to the backend. Spring controllers still declare relative OSB routes like /v2/catalog.

**Option B: The proxy strips the prefix.** The public path /service-broker/v2/catalog is rewritten to /v2/catalog before reaching the application. In that case, the broker must be configured so it does not generate URLs or redirects with an incorrect path prefix.

Do not both configure a context path in Spring and strip the prefix at the proxy unintentionally; this easily results in duplicated paths or 404s.

Example of Nginx intentionally stripping a prefix:

```nginx
location /service-broker/ {
    proxy_pass http://service_broker/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Prefix /service-broker;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

In Nginx, a trailing slash on the proxy_pass URI affects how URIs are joined and replaced. Test exact path mappings carefully; do not rely solely on a root page returning 200. Test /v2/catalog, provision, update, binding, and last_operation through the public URL.

The public base URL and path prefix must be registered consistently in Cloud Foundry or the platform client. Do not change the prefix in the proxy while forgetting to update the registered broker URL.

## 8. Forwarded Headers and Spring Boot Configuration

When a proxy terminates TLS, the backend may receive HTTP requests even though the platform originally used HTTPS. Spring Boot needs the public scheme/host information if the application builds absolute URLs, handles redirects, or records request origins.

Proxies typically pass:

- Forwarded or X-Forwarded-Proto: original scheme.
- X-Forwarded-Host: public hostname.
- X-Forwarded-Port: public port.
- X-Forwarded-For: client address across proxies.
- X-Forwarded-Prefix: public path prefix if any.

Spring Boot can be configured with:

```yaml
server:
  forward-headers-strategy: framework
```

Exact property names and behavior depend on the Spring Boot version and servlet container. Enable forwarded-header handling only when the application receives traffic from trusted proxies. If the backend also accepts direct connections from other networks, forwarded headers can be spoofed by clients.

At the ingress/proxy, strip client-supplied forwarded headers and overwrite them with proxy-determined values. Restrict the network so only the proxy can reach the backend. Never trust X-Forwarded-Proto: https solely because the header is present.

Not every OSB endpoint needs Spring to generate absolute URLs; most OSB requests/responses use paths and operation IDs. Still, proper forwarded header configuration prevents logs, audits, redirects, and other web components from mistaking HTTPS requests for HTTP.

## 9. Spring Security and the Authorization Header

If the broker uses HTTP Basic per the OSB contract, the reverse proxy must forward Authorization to Spring Security. Some gateways can be configured to strip this header or use it for their own authentication mechanism; avoid conflict between the two layers.

The architecture should establish a single place to validate OSB credentials:

- The proxy can enforce network allowlists, mTLS, or edge access control.
- Spring Security validates Basic credentials and maps the platform principal.
- The broker checks authorization by platform scope before reading or modifying a service instance.

Do not let the proxy authenticate and strip Authorization while the application still requires Basic auth, causing every request to receive 401. Conversely, never trust an X-Authenticated-User header sent by an external client; if using a proxy-injected identity header, the proxy must strip any incoming header of the same name and the backend must accept traffic only from trusted proxies.

Do not log Authorization in Nginx, ingress, Spring Security debug logs, tracing agents, or APM. Use principal IDs and request IDs for tracing instead of credentials.

## 10. Timeouts, Body Size, and Connections

A reverse proxy must bound resources without cutting off valid OSB requests:

| Setting | Purpose | How to Size |
|---|---|---|
| Connect timeout | Limits time to open backend connection | Short, reflecting internal network latency |
| Read timeout | Limits wait for backend response | Sufficient for valid synchronous requests; async operations should return 202 quickly |
| Send timeout | Limits time to send request to backend | Sized for body size and network |
| Max body size | Rejects oversized request bodies | Set according to supported broker parameters limits |
| Keep-alive | Reuses connections | Coordinate with connection pools and idle timeouts |
| Concurrent connection limit | Protects the backend | Based on broker and provider capacity |

OSB parameters can carry JSON configuration, but unbounded payloads should not be allowed. The broker must validate size and schema; the proxy can set a slightly larger global cap to block abnormal payloads before they reach the application.

Do not use huge timeouts as a substitute for asynchronous operations. For provisioning or deprovisioning that takes several minutes, the broker should persist the operation durably and return 202 if the platform accepts incomplete operations. The platform then polls last_operation.

## 11. Caching, Compression, and Response Headers

OSB API responses have different characteristics:

- The catalog typically changes less often than lifecycle data, but should only be cached with an explicit freshness and invalidation policy.
- Provision/update/delete responses depend on current state and should not be cached.
- Last operation must reflect the latest state; stale caching can cause platform polling to see outdated results.
- Binding responses may contain credentials; never cache them in shared proxies/caches.

For sensitive responses, the broker can set:

    Cache-Control: no-store

The proxy must honor cache directives and must not enable caching by default for the OSB API. Compression can help for large catalogs, but must not corrupt bodies or strip headers; for responses containing secrets, evaluate compression policies against your threat model and TLS setup.

If the proxy modifies response headers, it must preserve Content-Type and status codes. In particular, 201, 202, 204, 4xx, and 5xx carry distinct meanings for OSB clients. Never rewrite all upstream statuses to 200.

## 12. Health Checks and Public Exposure

Health endpoints tell the deployment platform whether the broker is ready to accept traffic. Spring Boot Actuator can provide liveness/readiness endpoints, though they are not OSB endpoints.

Distinguish between:

- **Liveness:** whether the process is still alive; should not directly depend on external providers if a provider outage does not mean the process needs a restart.
- **Readiness:** whether the broker instance can accept requests; may consider database connectivity, migration state, and required dependencies.
- **Startup:** whether the application has finished booting and can join the service.

Do not expose all Actuator endpoints on the public hostname. Expose only the necessary health paths and restrict them via network policies, authentication, or ingress rules. Never expose env, configprops, heapdump, logfile, or mappings to external callers.

Health checks should not invoke resource creation/deletion on providers. Use lightweight connectivity checks with short timeouts or background-updated health state. If a provider is temporarily failing while the broker can still serve the catalog or track operations, readiness policy should reflect actual capabilities instead of ejecting the entire broker from the load balancer.

## 13. Deploying on Kubernetes Ingress or Gateway

In Kubernetes, public endpoints are typically exposed via Ingress or the Gateway API depending on the installed controller. The following manifest only illustrates the concept, since TLS fields, annotations, and routing vary across Nginx Ingress, cloud load balancers, and Gateway implementations.

Generic Ingress example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: service-broker
  namespace: broker-system
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - broker.example.com
      secretName: broker-public-tls
  rules:
    - host: broker.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: service-broker
                port:
                  number: 8080
```

The Ingress TLS Secret typically contains the certificate and private key in the format required by the controller. RBAC must restrict read access to this Secret. The backend broker Service should be exposed internally via ClusterIP only; do not simultaneously create a public NodePort/LoadBalancer unless there is a specific need and policy.

With the Gateway API, you can use an HTTPS Gateway listener and an HTTPRoute pointing to the broker Service. Verify how the active GatewayClass/controller handles TLS termination, hostname matching, route prefixes, and header policies.

A NetworkPolicy should restrict broker pods to accept traffic only from the ingress namespace or trusted workloads. If using TLS re-encryption, configure the backend Service and certificates/trust bundles accordingly.

## 14. Deploying on Cloud Foundry or Platforms with a Load Balancer

When a broker runs on Cloud Foundry or a PaaS, the route/router may already handle TLS termination and load balancing. Verify:

- The public route uses HTTPS and a certificate matching the hostname.
- The platform calls the broker over the registered public route.
- The backend app receives the forwarded scheme/host per the platform's contract.
- The health check path and port match the application.
- Router request timeouts do not cut off valid synchronous requests.
- The broker does not rely on specific IPs or instances, as apps can scale or restart.

If using an internal route or private networking, the registered broker URL must be reachable from the Cloud Controller/platform component making OSB calls, not just from a developer laptop.

## 15. Certificate Rotation and Endpoint Changes

Certificates expire. Automate renewals and verify them before expiration:

1. Issue a new certificate with a SAN matching the public hostname.
2. Update the Secret or certificate store at the ingress.
3. Confirm the ingress has loaded the new certificate across all replicas.
4. Test the TLS handshake from the platform network.
5. Keep the old certificate in the trust chain if clients depend on the previous CA during transition.
6. Revoke or remove the old certificate per policy after verification.

When changing the public hostname or path prefix, update the platform broker registration and test the new endpoint before retiring the old one. With Basic credentials, do not rely on a redirect from the old URL to a new host as the sole mechanism; clients may not forward the Authorization header across different hostnames for security reasons.

## 16. Logging and Security at the Proxy

Proxies often keep detailed access logs. Configure logging so that it never records:

- The Authorization header.
- Passwords, tokens, or binding credentials in request/response bodies.
- Query strings if queries could contain sensitive data.
- Raw response bodies from binding or retrieve endpoints.

Safer log fields include:

- Timestamp, request ID, and upstream request ID.
- Method and path with sensitive identifiers stripped if needed.
- Response status and request duration.
- Upstream status and upstream latency.
- Client network identity per policy.
- TLS protocol/cipher and selected hostname when needed for investigation.

Set appropriate security headers for the public endpoint if needed, without arbitrarily adding headers that alter machine-to-machine API behavior. HSTS can be enabled for the HTTPS hostname after confirming all related endpoints and subdomains support HTTPS. Do not enable includeSubDomains if any subdomain is not ready for HTTPS.

## 17. End-to-End Testing of the Public Endpoint

Do not test only the root page or health endpoint. Test actual OSB paths through the public hostname:

1. Public DNS hostname resolves to the intended load balancer/ingress.
2. The TLS certificate has the right SAN and a chain trusted by the platform.
3. The TLS handshake negotiates an allowed version.
4. GET /v2/catalog returns the expected status, Content-Type, and catalog JSON.
5. The Authorization header reaches Spring Security and invalid credentials receive 401.
6. X-Broker-API-Version is preserved all the way to the broker.
7. Query accepts_incomplete=true is not stripped by the proxy.
8. PUT provision preserves method, body, and path.
9. PATCH update preserves method and JSON body.
10. DELETE deprovision is forwarded properly without being blocked or having its method altered by the proxy.
11. GET last_operation receives the operation query and is not served from stale cache.
12. Binding responses are not stored by shared caches.
13. Path prefixes are handled properly if the public URL has a prefix.
14. Request bodies exceeding the limit are intentionally rejected; valid requests pass through.
15. Proxy timeouts do not trigger unintended retry side effects.
16. Health endpoints are exposed only within the necessary scope.
17. Access logs and traces contain no Authorization headers or credentials.
18. Certificate rotation does not disrupt platform connectivity.

Example catalog check:

```bash
curl --fail --show-error --cacert broker-ca.pem \
  --user platform-client \
  -H "X-Broker-API-Version: 2.17" \
  https://broker.example.com/v2/catalog
```

To avoid saving passwords in shell history, do not pass the password directly with --user username:password; curl will prompt interactively for the password when only the username is supplied. Never use certificate-verification bypass flags in production environments.

## 18. Common Issues and Fixes

| Issue | Cause | Fix |
|---|---|---|
| TLS hostname mismatch | SAN does not include public hostname | Issue certificate with proper SAN and verify SNI |
| Unknown CA | Platform does not trust issuing CA | Configure valid certificate chain or trust store |
| 404 on /v2/catalog | Incorrect proxy path rewrite or context path | Verify public path and upstream mapping |
| 401 despite valid credentials | Proxy strips Authorization header | Forward header to Spring Security |
| 400/415 | Proxy or app alters Content-Type/body | Preserve JSON body and Content-Type |
| Provision does not run async | Query accepts_incomplete was stripped | Preserve query string |
| Platform receives stale responses | Proxy caches lifecycle endpoints | Disable caching for OSB lifecycle and binding responses |
| Operation times out at ingress | Read timeout too short or slow synchronous broker handling | Use async operations and tune timeouts appropriately |
| Generated URLs use HTTP | Spring misses forwarded scheme | Configure trusted forwarded headers |
| Wrong host in logs/redirects | Proxy does not forward public host | Set X-Forwarded-Host/Host accurately |
| Credentials leaked in logs | Access log records Authorization or body | Mask headers and do not log binding payloads |
| 502/504 when scaling broker | Incorrect upstream pool, readiness, or network | Check endpoints, capacity, health, and timeouts |
| Duplicate delete requests | Proxy retries mutations on upstream timeout | Disable auto-retries for mutations and enforce idempotency in broker |

## 19. Deployment Workflow

A safe deployment workflow can follow this order:

1. Select the public hostname and verify DNS from the platform network.
2. Provision a certificate with the right SAN and a CA trusted by the platform.
3. Choose TLS termination or re-encryption based on network boundaries.
4. Configure the reverse proxy route to the broker backend.
5. Preserve method, path, query, Authorization, OSB version header, and body.
6. Configure Spring Boot forwarded headers for trusted proxies only.
7. Restrict the backend network and administrative endpoints.
8. Disable caching for lifecycle, last_operation, and binding responses.
9. Set timeouts, body size, and connection limits according to workload.
10. Register the exact HTTPS base URL with the platform.
11. Test catalog, provision, update, binding, last_operation, and deprovision through the public endpoint.
12. Monitor certificate expiry, proxy errors, upstream latency, and broker readiness.

## 20. Conclusion

A Spring Cloud Service Broker public endpoint must provide a stable HTTPS URL, a hostname-matching certificate, and a reverse proxy that faithfully forwards the OSB contract. The proxy must preserve HTTP methods, paths, query parameters, Authorization, the API version header, and bodies; it must never cache lifecycle or sensitive binding responses, nor automatically retry mutations without guaranteed idempotency. Spring Boot should trust forwarded headers only when produced by controlled proxies. By combining TLS termination or re-encryption, explicit path mapping, timeouts aligned with asynchronous operations, restricted health checks, and a certificate rotation process, the broker can be reliably accessed by the platform through Cloud Foundry, Kubernetes, or an organizational load balancer.

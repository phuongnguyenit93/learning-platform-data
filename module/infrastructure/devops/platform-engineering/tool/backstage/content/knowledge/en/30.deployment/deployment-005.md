# Setting Up Consistent DNS, Ingress, TLS, and Base URLs

## Learning objectives

After this lesson in the **Deployment** chapter, you can:

1. Select a stable FQDN for users to access the Developer Portal.
2. Configure DNS pointing the hostname to a load balancer or ingress controller.
3. Set up Kubernetes Service and Ingress to forward HTTP requests to the Backstage backend.
4. Provision, attach, and renew TLS certificates for the portal hostname.
5. Distinguish public URLs from the backend's internal listener address.
6. Align `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and `backend.cors.origin`.
7. Configure OAuth callback URLs and verify redirects through a reverse proxy.
8. Verify DNS, TLS, ingress routing, health endpoints, and sign-in flows post-deployment.

In the **DEVOPS_BACKSTAGE** module, Backstage combines Software Catalog, Software Templates, TechDocs, and DevOps plugins into a Developer Portal. Users access the portal through a browser; the backend serves APIs, authentication, and plugins; an ingress or load balancer receives external traffic. If DNS, certificates, reverse proxy, and URLs in `app-config.production.yaml` do not align, the portal UI might load while APIs, OAuth callbacks, or plugins still fail.

## 1. Understanding traffic flow from DNS to Backstage

A standard deployment usually packages the frontend and backend in one container. The `@backstage/plugin-app-backend` plugin serves the frontend build while the backend handles APIs under the same origin. Backstage is designed to run as a stateless Node.js application connecting to an external PostgreSQL database. See [Deploying to production](https://backstage.io/docs/golden-path/deployment/deploying/) and [Building the Docker image](https://backstage.io/docs/next/golden-path/deployment/docker/).

Single-hostname traffic flow:

```mermaid
flowchart LR
  U["Browser / Developer"]
  DNS["DNS<br/>backstage.example.com"]
  LB["Load balancer / Ingress<br/>TLS termination"]
  SVC["Kubernetes Service<br/>port 80"]
  POD["Backstage Pod<br/>Node.js :7007"]
  DB[("PostgreSQL")]
  U -->|"HTTPS :443"| DNS
  DNS --> LB
  LB -->|"HTTP :80"| SVC
  SVC -->|"TCP :7007"| POD
  POD --> DB
```

In this model:

- DNS maps the public hostname to the load balancer or ingress controller address.
- Ingress accepts HTTPS requests, evaluates hostname/path rules, and forwards requests to the Kubernetes Service.
- The Service selects a ready Backstage Pod and forwards traffic to the backend port.
- Backstage serves both frontend and APIs from the same hostname.
- The backend connects to PostgreSQL using a separate internal address.

Ingress is an HTTP/HTTPS entry point, not a DNS server, and it does nothing unless the cluster runs an Ingress controller. Kubernetes requires a controller to enforce Ingress rules; the specific controller determines many operational details and annotations. See [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/).

## 2. Choosing a hostname and configuring DNS

Before creating DNS records, standardize on a canonical hostname, for example:

`backstage.example.com`

This hostname must be consistent across:

| Component | Sample value |
| --- | --- |
| DNS record | `backstage.example.com` |
| Ingress `spec.rules.host` | `backstage.example.com` |
| TLS certificate SAN | `backstage.example.com` |
| `app.baseUrl` | `https://backstage.example.com` |
| `backend.baseUrl` | `https://backstage.example.com` |
| `backend.cors.origin` | `https://backstage.example.com` |
| OAuth application homepage | `https://backstage.example.com` |
| OAuth callback | `https://backstage.example.com/api/auth/github/handler/frame` |

This is a single-origin example. If the frontend and backend use separate hostnames, use the split-origin table and configuration in section 4.

### Choosing a DNS record type

| Record | When to use | Example |
| --- | --- | --- |
| A | Load balancer has a static IPv4 | `backstage.example.com A 203.0.113.20` |
| AAAA | Load balancer has an assigned, stable IPv6 | `backstage.example.com AAAA 2001:db8::20` |
| CNAME | Load balancer provider supplies a target hostname | `backstage.example.com CNAME lb-123.region.example.net` |

Never point DNS directly to a Pod IP or ClusterIP because those addresses are not stable entry points for external users. Use the address or hostname provided by the ingress controller, cloud load balancer, or network team.

### Public DNS and split-horizon DNS

If the portal is reachable only via VPN or corporate network, you can use a private DNS zone. The same FQDN can resolve to an internal load balancer for clients inside the corporate network; external clients may receive NXDOMAIN or no route. What matters is that browsers, OAuth providers, webhook senders, and integrated systems can reach the right hostname as designed.

With split-horizon DNS:

- Keep the same canonical hostname across networks.
- Ensure every returned address routes to an appropriate ingress and certificate.
- Avoid leaving some clients on stale addresses after a load balancer migration.
- Lower TTL prior to a planned DNS cutover; raise TTL back per operational standards once stable.

Test DNS resolution from the actual network users will connect from:

```bash
dig +short A backstage.example.com
dig +short AAAA backstage.example.com
dig +short CNAME backstage.example.com
```

On Windows you can use:

```powershell
Resolve-DnsName backstage.example.com
```

Results must point to the expected load balancer address or hostname. If DNS is right on an admin machine but wrong on a user machine, check resolvers, VPN, split-horizon zones, and DNS caches.

## 3. Understanding URLs in Backstage

The most critical aspect of public URL configuration is separating the address browsers/callers use from the address Node.js binds inside the container.

| Key | Meaning | Production example |
| --- | --- | --- |
| `app.baseUrl` | Public origin of the Backstage frontend | `https://backstage.example.com` |
| `backend.baseUrl` | Public URL browsers and clients use to call the backend | `https://backstage.example.com` |
| `backend.listen.host` | Interface the Node backend binds inside the container | `0.0.0.0` |
| `backend.listen.port` | Internal port the Node backend listens on | `7007` |
| `backend.cors.origin` | Frontend origin permitted to call the backend on cross-origin requests | `https://backstage.example.com` |

In Backstage's sample production configuration, `app.baseUrl` and `backend.baseUrl` point to the public URL accessed by users. The backend listener still uses an internal port, typically `7007`. Setting `backend.baseUrl` to a Kubernetes Service DNS like `http://backstage.backstage.svc.cluster.local:80` is wrong if browsers or OAuth providers cannot reach that internal address. See [Deploying to production](https://backstage.io/docs/golden-path/deployment/deploying/) and [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/).

### Single-hostname model

This is the simple model when the frontend is served by the backend app:

```yaml
# app-config.production.yaml
app:
  title: Developer Portal
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

In this example:

- The browser opens `https://backstage.example.com`.
- Ingress forwards both frontend routes and backend API routes to the Backstage Service.
- The Service forwards port `80` to port `7007` in the Pod.
- TLS terminates at the ingress/load balancer; the backend receives internal HTTP.
- `backend.baseUrl` remains the public HTTPS URL so URLs generated for browsers and auth callbacks use the right origin.

When a deployment serves the frontend and backend from the same origin, CORS usually does not apply to same-origin requests. Still, keep origin config aligned in case plugins or frontend components make cross-origin calls to the backend. CORS is not an authentication or authorization mechanism.

### Separate frontend and backend model

Some organizations intentionally serve the frontend and backend across two hostnames:

| Component | URL |
| --- | --- |
| Frontend | `https://portal.example.com` |
| Backend API | `https://api.portal.example.com` |
| `app.baseUrl` | `https://portal.example.com` |
| `backend.baseUrl` | `https://api.portal.example.com` |
| `backend.cors.origin` | `https://portal.example.com` |
| GitHub callback | `https://api.portal.example.com/api/auth/github/handler/frame` |

In this model, DNS and TLS certificates must cover both hostnames. Ingress needs separate rules routing the frontend to the frontend service and APIs to the backend service. CORS configuration must permit the exact frontend origin. Use this model only when the architecture truly separates frontend/backend; do not split hostnames just because the backend listens on port `7007`.

### Do not mix public URLs with listener URLs

Incorrect example:

```yaml
backend:
  baseUrl: http://backstage:7007
  listen:
    port: 7007
```

`backstage` may be a Kubernetes Service name that resolves only inside the cluster. Browsers cannot call that URL. Proper configuration keeps the public URL in `backend.baseUrl`, while `backend.listen` uses the internal address/port.

## 4. Setting up Kubernetes Service and Ingress

The examples below assume:

- Namespace is `backstage`.
- Deployment carries label `app: backstage`.
- Backend container listens on port `7007`.
- The cluster has an Ingress controller installed with an `IngressClass` named `public`.
- The Ingress controller provides a load balancer that DNS can point to.

Substitute namespace, service name, ingress class, and ports to match your actual cluster.

### Kubernetes Service

The Service receives traffic on port `80` and forwards it to port `7007` on Pods:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage
  namespace: backstage
spec:
  selector:
    app: backstage
  ports:
    - name: http
      port: 80
      targetPort: 7007
```

The Service allows ingress to route requests to Pods matching the selector. Verify the selector matches Pod labels and `targetPort` matches the actual backend port. Backstage's Kubernetes guide also uses a Service to map the Service port to HTTP port `7007` in the Pod. See [Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/).

### Kubernetes Ingress

If the cluster already has a certificate Secret named `backstage-tls`, a minimal Ingress looks like:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: backstage
  namespace: backstage
spec:
  ingressClassName: public
  tls:
    - hosts:
        - backstage.example.com
      secretName: backstage-tls
  rules:
    - host: backstage.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: backstage
                port:
                  number: 80
```

With one Backstage backend serving both frontend and APIs, the `/` rule routes all HTTP paths to the same Service. Do not create a separate `/api` rule pointing to another backend if the architecture has no separate backend service. Avoid unintended rewrites or stripping `/api`, which can break auth, Catalog, Search, and plugin API paths.

`ingressClassName: public` is an example name; replace it with an `IngressClass` available in your cluster. Kubernetes Ingress requires a controller to enforce rules, and controllers differ in annotations, redirects, timeouts, headers, and TLS behavior. See [Ingress rules and controllers](https://kubernetes.io/docs/concepts/services-networking/ingress/).

Choose an Ingress controller that is actively maintained and receives security patches. At the time of writing, cert-manager notes that ingress-nginx reached end-of-life in March 2026 and no longer receives bug fixes/security patches; if a cluster still uses that controller, plan a migration path to a supported controller or Gateway API. See [cert-manager Ingress guidance](https://cert-manager.io/docs/usage/ingress/).

### Forwarding headers through the reverse proxy

The ingress/load balancer must preserve the public hostname and scheme when forwarding requests. Check whether your controller forwards `Host` and forwarded headers like `X-Forwarded-Proto` in a supported manner. When TLS terminates at the ingress, requests from ingress to Pods may be HTTP, yet the public origin remains HTTPS.

Do not trust forwarded headers sent directly by Internet clients. The ingress/reverse proxy must strip or overwrite client-supplied headers per controller configuration, then set trusted values for the upstream. This ensures redirects, auth callbacks, and generated URLs cannot be spoofed to an attacker-controlled host or scheme.

## 5. Provisioning and attaching TLS certificates

The certificate must include a Subject Alternative Name (SAN) matching the exact hostname in DNS and `Ingress.spec.rules.host`. For a single hostname `backstage.example.com`, the certificate must include that hostname. If using two hostnames for frontend/backend, the certificate must cover both or separate certificates must be provisioned.

### TLS Secret

Kubernetes Ingress uses a Secret of type `kubernetes.io/tls` containing two keys:

- `tls.crt`: PEM-formatted certificate and certificate chain.
- `tls.key`: corresponding private key.

The Secret must reside in the same namespace as the Ingress referencing it. Never commit private keys to Git repositories or output key contents in logs. See [Kubernetes Ingress TLS](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls).

### Automatic certificate provisioning with cert-manager

If the cluster runs cert-manager with an appropriate `ClusterIssuer`, you can instruct cert-manager to create and maintain the TLS Secret via an annotation on the Ingress:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: backstage
  namespace: backstage
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  ingressClassName: public
  tls:
    - hosts:
        - backstage.example.com
      secretName: backstage-tls
  rules:
    - host: backstage.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: backstage
                port:
                  number: 80
```

`letsencrypt-prod` is only an example name; replace it with an existing `ClusterIssuer` name. cert-manager's ingress-shim watches the annotation and creates a Certificate matching `tls.secretName`. With a namespace-scoped `Issuer`, the Issuer must reside in the same namespace as the Ingress. See [cert-manager: Annotated Ingress](https://cert-manager.io/docs/usage/ingress/).

For internal portals, certificates can be issued by a private CA or corporate PKI. If using ACME HTTP-01, DNS and ingress must allow challenge requests to reach the controller; if using DNS-01, permissions to update TXT records in the DNS zone are required. Choose the challenge type matching the hostname's reachability.

### TLS termination and internal hop encryption

Standard Kubernetes Ingress TLS assumes TLS terminates at the ingress; traffic from the ingress to Services/Pods is plaintext unless the controller is additionally configured to encrypt upstream traffic. This can be acceptable inside clusters with trusted network boundaries, but does not satisfy every security requirement.

If policy requires encrypting internal hops too, configure TLS re-encryption to the backend or use a service mesh/mTLS per platform standards. This configuration depends on the ingress controller and workload; merely adding `tls` to an Ingress does not automatically encrypt traffic from ingress to Pods. See [Kubernetes Ingress TLS behavior](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls).

### Redirecting HTTP to HTTPS

Public endpoints should use HTTPS. Configure HTTP-to-HTTPS redirection at the ingress controller or load balancer per platform mechanisms. Redirect annotations vary across controllers, so there is no single universal YAML annotation for all clusters.

After enabling redirection:

- `app.baseUrl` and `backend.baseUrl` must still be `https://`.
- OAuth callbacks must be HTTPS.
- Browsers must not load APIs or assets over HTTP causing mixed content.
- Internal HTTP endpoints must not accidentally become an alternate public entry point.

## 6. Aligning OAuth callbacks and CORS

### OAuth callback URL

The auth provider redirects the browser back to the Backstage auth backend's callback URL. With a single hostname and the GitHub provider, the callback typically looks like:

`https://backstage.example.com/api/auth/github/handler/frame`

If the backend uses a separate hostname, the callback must use `backend.baseUrl`, for example:

`https://api.portal.example.com/api/auth/github/handler/frame`

Register the exact callback URL in the provider's OAuth application. Verify scheme (`https`), hostname, port, and path; local development `http://localhost:7007/...` is not a valid production callback. Backstage auth docs describe configuring providers by `auth.environment` and provider-specific settings; see [Authentication in Backstage](https://backstage.io/docs/auth/) and [GitHub authentication setup](https://backstage.io/docs/getting-started/config/authentication/).

Provider config example:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Place `AUTH_GITHUB_CLIENT_ID` and `AUTH_GITHUB_CLIENT_SECRET` in a secret manager or platform secret store. Never write real values in committed config files. `auth.environment` must match the environment key used under the provider block, `production` here.

### CORS origin

If the frontend and backend have different origins, `backend.cors.origin` must match the frontend origin, including scheme, hostname, and port if any. Example:

```yaml
backend:
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Origins do not include paths. Never use `*` when requests require credentials/cookies; declare specific origins. When frontend and backend share the same origin, browsers do not require CORS for same-origin requests, though you should still make sure the origin configuration does not conflict with other plugins or clients.

CORS is solely a browser rule permitting JavaScript to make cross-origin calls. It does not replace authentication, authorization, or backend access controls.

## 7. Deploying in order and verifying each layer

Follow this order so each layer can be verified before the next layer depends on it:

1. **Finalize hostname and topology:** decide single-origin vs. split-origin, public hostname(s), namespace, ingress class, and target Service.
2. **Prepare DNS:** create A/AAAA/CNAME pointing to the load balancer; verify resolution from user networks.
3. **Prepare certificates:** verify issuer/PKI, hostname SANs, and renewal process.
4. **Create Service and Ingress:** check selector, target port, host rules, paths, and TLS Secret reference.
5. **Configure Backstage:** set `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and `backend.cors.origin` matching the topology.
6. **Configure OAuth provider:** register public homepage/callback URLs and supply client credentials via secret store.
7. **Deploy image and config:** roll out the Backstage backend; watch readiness and logs.
8. **End-to-end checks:** DNS, HTTPS, redirects, frontend assets, APIs, OAuth sign-in, and plugin routes.
9. **Open traffic:** expose the hostname to users only after mandatory checks pass.

If using ACME HTTP-01, DNS and ingress must be working so the certificate authority can reach the challenge endpoint. If using DNS-01, TXT record write permissions and DNS API access must be prepared beforehand. cert-manager can generate Certificates automatically from Ingress annotations, but successful issuance still depends on the issuer, challenge, and DNS/HTTP routing.

### Checking config before rollout

Run config validation in CI or before rolling out:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

If the check environment lacks production secrets, you can add `--lax` to validate structure while permitting unresolved environment variables. This step does not prove secrets are provisioned; verify secret resolution and startup in the deployment environment using mechanisms that do not print secrets to logs.

### Readiness and liveness probes

Backstage provides health endpoints for Kubernetes and other orchestrators:

- `/.backstage/health/v1/readiness`: backend is ready to receive traffic.
- `/.backstage/health/v1/liveness`: backend process is alive.

Example probes in a Pod template:

```yaml
containers:
  - name: backstage
    image: registry.example.com/platform/backstage:1.4.2
    ports:
      - name: http
        containerPort: 7007
    readinessProbe:
      httpGet:
        path: /.backstage/health/v1/readiness
        port: http
      initialDelaySeconds: 10
      periodSeconds: 10
      timeoutSeconds: 3
    livenessProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: http
      initialDelaySeconds: 20
      periodSeconds: 20
      timeoutSeconds: 3
```

This is an example for the `containers` section of a Deployment, not a full Deployment. Replace the image tag with a built and tested artifact. Readiness determines whether the Pod is added to Service endpoints; liveness lets the runtime restart an unhealthy process. Do not use liveness probes to test every external dependency because transient dependency issues can trigger restart loops. See [Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/).

### Checking Kubernetes resources

```bash
kubectl get ingress,service,endpoints -n backstage
kubectl describe ingress backstage -n backstage
kubectl get pods -n backstage -o wide
```

Confirm:

- Ingress has the load balancer `ADDRESS` and the right `HOST`.
- Service has endpoints pointing to Ready Pods.
- Service port `80` maps to container port `7007`.
- Pods are Ready without continuous restarts.

If the cluster uses cert-manager, also check Certificate and Secret:

```bash
kubectl get certificate -n backstage
kubectl describe certificate backstage-tls -n backstage
```

The Certificate should be Ready and the Secret created in namespace `backstage`. If certificates are provisioned outside cert-manager, verify TLS Secret metadata per your platform's PKI process.

Never print the contents of TLS Secrets or application Secrets into terminal logs or CI artifacts. Inspect only metadata, status, and required key names.

### Checking DNS, TLS, and HTTP

Check DNS:

```bash
dig +short backstage.example.com
```

Check certificate chain and SNI:

```bash
openssl s_client \
  -connect backstage.example.com:443 \
  -servername backstage.example.com \
  -verify_return_error </dev/null
```

Check HTTPS responses and redirects:

```bash
curl -sS -D - -o /dev/null https://backstage.example.com/
curl -sS -D - -o /dev/null http://backstage.example.com/
```

Expected results are an appropriate HTTPS response (usually `200` or a sign-in redirect), and HTTP redirected to HTTPS per ingress/load balancer policy. Verify the response `Location` header does not point to an internal hostname or `http://`.

Check the health endpoint from inside the cluster or via internal probe paths:

```bash
kubectl exec -n backstage deploy/backstage -- \
  node -e "fetch('http://127.0.0.1:7007/.backstage/health/v1/readiness').then(r => { console.log(r.status); process.exit(r.ok ? 0 : 1); })"
```

This command requires a Node.js runtime with global `fetch` support. If the image uses an older Node version, substitute an appropriate health-check command. You do not need to expose health endpoints to the public Internet if probes can call them internally.

### Checking OAuth and CORS

- Open the sign-in flow and confirm the provider redirects back to the correct HTTPS callback URL.
- Verify the callback URL registered at the OAuth provider matches the exact path used by the Backstage auth backend.
- With split-origin, check browser preflight and responses to verify the `Access-Control-Allow-Origin` header matches the frontend origin.
- Never allow a wildcard origin when requests require credentials.
- Use browser DevTools to inspect API requests, redirect chains, and mixed content errors.
- Verify no URLs in responses, redirects, or plugin configs contain `localhost`, Service DNS, or internal ports.

## 8. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| DNS returns NXDOMAIN | Missing record, wrong zone, or private DNS not propagated | Check authoritative zone, resolver, and VPN |
| DNS points to old IP | DNS cache or TTL not yet expired | Check authoritative record and resolver cache |
| Ingress returns 404/default backend | Host/path mismatch or no controller handling the Ingress | Check `ingressClassName`, host rules, and controller events |
| Ingress returns 502/503 | Service has no endpoints, wrong selector, or wrong `targetPort` | Check Pod Ready state, Service selector, and port 7007 |
| Browser reports certificate name mismatch | SAN missing hostname or wrong SNI/Ingress host | Reissue certificate for the right hostname and check TLS rules |
| Certificate not Ready | Wrong issuer, incomplete challenge, DNS not pointing correctly | Inspect CertificateRequest, challenge, and cert-manager logs |
| UI loads but APIs fail | Wrong `backend.baseUrl` or Ingress not routing `/api` | Compare public URLs and inspect backend routes |
| OAuth reports redirect URI mismatch | Callback URL differs in scheme, hostname, port, or registered path | Update OAuth app and `backend.baseUrl` |
| OAuth redirects to HTTP | Proxy not forwarding scheme or backend URL uses HTTP | Check `X-Forwarded-Proto`, public base URL, and proxy config |
| CORS error calling API | `backend.cors.origin` does not match frontend origin | Declare exact origin including scheme, host, and port |
| Browser reports mixed content | A plugin or URL config still uses HTTP | Locate HTTP URLs in config and plugin responses |
| API works internally but fails externally | DNS/Ingress route, firewall, or load balancer not open | Trace path from client to load balancer and ingress |
| Callback/redirect uses Service DNS | Internal address used in `backend.baseUrl` | Set public URL reachable by browsers/providers |
| Certificate expires after a while | No automated renewal or Secret not updated | Check cert-manager Certificate/Issuer and expiration alerts |
| Request hits wrong backend | Overlapping host/path rules or wrong `IngressClass` | Check rule ordering, host, path, and ingress controller |

## 9. Acceptance checklist

- [ ] A canonical hostname exists and single-origin or split-origin topology is agreed upon.
- [ ] DNS A/AAAA/CNAME points to the right load balancer or ingress entry point.
- [ ] DNS resolves properly from user networks and integrated systems.
- [ ] `Ingress.spec.rules.host` matches the canonical hostname.
- [ ] `ingressClassName` references an `IngressClass` managed by an active controller.
- [ ] Kubernetes Service selector matches Pod labels and `targetPort` matches the backend port.
- [ ] TLS certificate SAN covers the hostname; chain is valid and Secret is in the right namespace.
- [ ] Certificate renewal process and issuance/renewal failure alerts are in place.
- [ ] HTTP redirects to HTTPS per controller policy.
- [ ] `app.baseUrl` is the public frontend URL.
- [ ] `backend.baseUrl` is the public backend URL reachable by browsers/clients.
- [ ] `backend.listen` uses the container's internal host/port.
- [ ] `backend.cors.origin` matches the frontend origin when cross-origin is needed.
- [ ] OAuth homepage and callback URLs are registered properly on the provider.
- [ ] Secrets are sourced from a secret manager or secret store, not committed to Git.
- [ ] Forwarded host/proto headers are set reliably by the ingress.
- [ ] Readiness/liveness probes use the right health endpoints.
- [ ] API, Catalog, Search, TechDocs, and plugin routes work over the public hostname.
- [ ] Browsers show no CORS, mixed content, or internal hostname redirect errors.
- [ ] Runbooks exist for DNS, TLS renewal, ingress routing, and rollback.

## 10. Hands-on exercise

**Scenario:** The Platform team deploys Backstage on Kubernetes. The backend listens on port `7007`, the Service exposes port `80`, and users access it via `https://portal.example.com`. GitHub is used as the sign-in provider. An Ingress controller and cert-manager are already installed in the cluster.

**Requirements:**

1. Create a DNS record pointing `portal.example.com` to the ingress controller's load balancer.
2. Verify DNS from a machine on the user network and from the CI environment.
3. Create a Kubernetes Service mapping port `80` to port `7007`.
4. Create an Ingress rule for `portal.example.com`, path `/`, and TLS Secret `portal-tls`.
5. Use an existing `ClusterIssuer` to issue a certificate or attach a PKI-issued certificate.
6. Configure `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and `backend.cors.origin`.
7. Register the OAuth callback `https://portal.example.com/api/auth/github/handler/frame` in the GitHub OAuth application.
8. Supply the client ID/secret via secret store and deploy Backstage.
9. Inspect readiness/liveness, Service endpoints, and certificate status.
10. Verify DNS, TLS chain, HTTP-to-HTTPS redirect, frontend assets, and API responses.
11. Sign in via GitHub and verify callbacks do not use internal hostnames or ports.
12. Simulate a wrong `backend.baseUrl` or wrong `backend.cors.origin`, observe the error, and restore the correct configuration.

**Completion criteria:** hostname resolves properly; TLS certificate is valid; ingress routes to Ready Pods; `app.baseUrl`/`backend.baseUrl`/CORS are consistent; OAuth sign-in succeeds; APIs and plugins do not produce mixed content or redirects to internal addresses.

## 11. Self-check questions

1. Why should DNS not point directly to a Pod IP or ClusterIP?
2. What is the role of the Ingress controller compared to the Ingress resource?
3. Which two addresses do `app.baseUrl` and `backend.baseUrl` represent?
4. Why should `backend.baseUrl` not use Kubernetes Service DNS?
5. How does `backend.listen` differ from `backend.baseUrl`?
6. When should `backend.cors.origin` differ from `app.baseUrl`?
7. Which keys must a Kubernetes Ingress TLS Secret contain?
8. Does TLS termination at the ingress automatically encrypt traffic from ingress to Pods?
9. Which parts must an OAuth callback URL match?
10. How does health readiness differ from liveness?

**Hints:** DNS points to the load balancer; the Ingress controller enforces rules; app URL is the frontend public origin, backend URL is the backend public origin; Service DNS only works inside the cluster; listen is the internal interface/port; CORS differs in split-origin; TLS Secrets hold `tls.crt` and `tls.key`; Ingress TLS terminates at the ingress by default with plaintext upstream; callbacks must match scheme/host/port/path; readiness indicates whether a Pod accepts traffic, liveness indicates whether the process is alive.

## References

- [Backstage – Deploying to production](https://backstage.io/docs/golden-path/deployment/deploying/) — public base URLs, HTTPS entry point, secrets, health checks, and deployment targets.
- [Backstage – Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/) — Kubernetes namespace, PostgreSQL, Deployment, Service, and Ingress.
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/) — `app-config.yaml` structure and environment variable substitution.
- [Backstage – Authentication](https://backstage.io/docs/auth/) — auth provider configuration and auth environment.
- [Backstage – GitHub Authentication Setup](https://backstage.io/docs/getting-started/config/authentication/) — homepage and OAuth callback URLs.
- [Backstage – Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/) — readiness/liveness health endpoints.
- [Kubernetes – Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — host/path routing, IngressClass, TLS, and controller behavior.
- [cert-manager – Annotated Ingress](https://cert-manager.io/docs/usage/ingress/) — automatic Certificate creation from Ingress annotations.

IngressClass names, annotations, upstream TLS modes, DNS records, and certificate issuance procedures depend on your enterprise platform. Replace illustrative values with your cluster's actual configuration. Before opening the portal to users, verify from the actual access network and test the full sign-in, frontend, API, and plugin flows over the public hostname.

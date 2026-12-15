# Ingress, Hostname, TLS, and Reverse Proxy

Ingress routes HTTP/HTTPS traffic to Keycloak in Kubernetes. For logins to work properly and securely, this layer must align with the public hostname, TLS, forwarded headers, and unexposed paths such as the Admin API or management interface.

A successfully created Ingress object does not prove that the endpoint is properly protected. The controller, external load balancer, Service, NetworkPolicy, and Keycloak configuration jointly determine where requests go and how the server interprets its public address.

This lesson in the **Kubernetes Deployment** chapter presents the access model and verification steps from browser/application to pod. The content applies to a Keycloak identity platform serving OIDC/SAML, independent of client language or framework.

## 1. Components Along the Request Path

```mermaid
flowchart LR
    USER[Browser or application] --> DNS[DNS: sso.example.com]
    DNS --> LB[Platform load balancer]
    LB --> CTRL[Ingress controller / Reverse proxy]
    CTRL --> SVC[ClusterIP Service]
    SVC --> KC[Keycloak pod]
    KC --> DB[(Database)]
    KC <--> PEER[Cluster peers over private network]
```

In some platforms, the controller and load balancer are tightly integrated or do not appear as two separate hops. Identify the actual topology.

| Component | Responsibility |
|---|---|
| DNS | Directs the hostname to the appropriate entry point |
| Ingress resource | Declares host/path/backend and TLS settings per the API |
| Ingress controller | Enforces routing and controller-supported features |
| Service | Routes traffic to appropriate endpoints/pods |
| Keycloak | Executes identity protocols and generates URLs per configuration |
| NetworkPolicy/firewall | Restricts which sources may reach each listener |

The Ingress API and the ingress controller are not the same thing. Annotations, HTTPS redirects, sticky sessions, and backend TLS settings typically depend on the controller. Do not copy configuration from another controller and assume the same effect.

## 2. Choose the Hostname and Issuer Before Writing Ingress

Assume the public address is:

```text
https://sso.example.com
```

For realm `learning`, the expected issuer is:

```text
https://sso.example.com/realms/learning
```

This hostname must remain stable across restarts, pod replacements, and scale-outs. It must not be a pod name, Service IP, or a single node's hostname.

Define clearly:

- HTTPS, the public port, and whether a path prefix is used.
- Which realms are exposed via this path.
- Which names internal and external apps/users use to access it.
- What dedicated policy applies to administrative paths.
- Where TLS terminates and how the backend leg is protected.

Ingress rules do not automatically change `iss` in tokens. Keycloak's hostname configuration must reflect the exact address trusted by applications and APIs.

## 3. Three Common TLS Models

| Model | TLS Path | What to Evaluate |
|---|---|---|
| TLS termination at edge/controller | Client HTTPS to edge, backend may be HTTP | Backend network protection, public scheme, and forwarded headers |
| Edge TLS then re-encrypt to backend | HTTPS on both legs, two TLS relationships | Backend certificate validation, server name, and proper trust |
| TLS passthrough | TLS passes to Keycloak via the routing layer | Controller support, SNI/routing, and limits on modifying HTTP headers |

Passthrough and backend TLS are not expressed or enforced identically across controllers. Use the configuration of the product/platform actually being operated.

### Edge TLS Termination Does Not Automatically Secure the Backend

If backend HTTP traverses a network reachable by untrusted sources, credentials or tokens in transit may face corresponding exposure. Apply network policies and consider backend TLS as required.

Conversely, backend HTTPS that skips verifying server identity still fails to complete endpoint authentication. Verify trust and hostname/SNI rather than merely observing that the connection is encrypted.

### Passthrough Cannot Arbitrarily Modify Inner HTTP Headers

When TLS does not terminate at the proxy, the proxy normally cannot inspect HTTP contents to overwrite forwarded headers as in the termination model. Do not mix settings from both models and expect Keycloak to trust headers that do not exist or come from untrusted sources.

## 4. Example Keycloak Configuration for TLS Termination

For releases supporting the corresponding options, an example for edge HTTPS and backend HTTP without a path prefix is:

```text
KC_HOSTNAME=https://sso.example.com
KC_HOSTNAME_STRICT=true
KC_PROXY_HEADERS=xforwarded
KC_HTTP_ENABLED=true
```

Meaning:

- Declares the full public URL.
- Keeps the hostname fixed rather than deriving it arbitrarily from requests.
- Selects the exact proxy header family emitted by the controlled proxy tier.
- Enables the backend HTTP listener matching the chosen topology.

This is not a complete production configuration. Database, secrets, cluster/cache, resources, probes, and other options must still be prepared per version.

If using backend TLS or passthrough, choose matching listener/TLS settings instead of applying the example above verbatim.

Do not use development mode to bypass hostname/TLS errors. Fix the actual access boundaries.

## 5. Illustrative Service and Ingress for the Public Path

The following example assumes:

- Namespace `iam` already runs a workload with label `app: keycloak` and a container port named `http`.
- Keycloak is configured according to the TLS termination model above.
- IngressClass `public-edge` is a controller prepared by the organization.
- TLS Secret `sso-public-tls` contains the matching certificate and private key in the right namespace.
- This public route only needs realm `learning` and its UI static resources.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: keycloak-public
  namespace: iam
spec:
  type: ClusterIP
  selector:
    app: keycloak
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: keycloak-public
  namespace: iam
spec:
  ingressClassName: public-edge
  tls:
    - hosts:
        - sso.example.com
      secretName: sso-public-tls
  rules:
    - host: sso.example.com
      http:
        paths:
          - path: /realms/learning
            pathType: Prefix
            backend:
              service:
                name: keycloak-public
                port:
                  name: http
          - path: /resources
            pathType: Prefix
            backend:
              service:
                name: keycloak-public
                port:
                  name: http
```

This is a routing template, not a complete deployment package. Test active flows, assets, any additional truly required paths, and default controller behavior.

The template avoids opening a `/` route forwarding all requests to Keycloak. Consequently, `/admin/...` paths are not routed by this Ingress itself. Still, verify that no other Ingress/route on the same host or another endpoint exposes that path.

### Why Not Put Every Endpoint on One Public Service?

The Service above exposes only the intended application port. Cluster transport and the management interface should have their own appropriate paths rather than being exposed on public Ingress for convenience.

A `ClusterIP` Service is not an authentication mechanism and does not isolate other pods in the cluster. NetworkPolicy and workload/service modification permissions must still be governed.

### Administrative Paths Must Be Properly Designed

If the Admin Console requires logging in through another administrative realm, an allowlist containing only realm `learning` may be insufficient for that flow. Design a private edge/VPN, split DNS, or supported access policy so administrative devices reach the canonical endpoint over an authorized path.

Do not resolve console issues by exposing all of `/admin/` and every realm on the Internet. Configuring a separate admin hostname alone also does not create an ACL; routing and networking must enforce that boundary.

## 6. TLS Secrets and Certificate Lifecycle

TLS Secrets typically hold `tls.crt` and `tls.key` per the corresponding secret type. The private key inside is sensitive material; never place its contents in public manifests, logs, or tickets.

Verify:

- The certificate covers the exact hostname in SANs.
- The certificate chain is trusted by supported clients.
- The private key matches the certificate.
- The Secret is in the exact namespace and name the controller actually reads.
- Renewal/rotation mechanisms are tested before expiration.
- Secret read/write permissions and Ingress configuration rights are restricted.

`tls.hosts` does not automatically issue certificates, guarantee DNS is accurate, or prove the controller successfully loaded the secret.

Do not assume every controller enforces HTTP-to-HTTPS redirects simply because a `tls` section is present. Configure redirects or reject HTTP per controller capabilities and test from clients.

### Renewals Must Be Verified at the Final Endpoint

A newly created Secret is not enough. Verify the certificate clients actually receive at the public entry point, across edge replicas and any upstream load balancers.

Never disable TLS verification in standard tests to make an invalid certificate appear to work.

## 7. Forwarded Headers Must Come from a Trusted Source

When TLS terminates outside Keycloak, the server must know the public scheme/host/port to construct URLs and make related decisions correctly.

Headers like `Forwarded` or `X-Forwarded-*` should be trusted only when:

1. Keycloak receives requests from an authorized proxy.
2. The proxy overwrites or safely sanitizes values sent by external clients.
3. Keycloak is configured for the exact header family.
4. Multi-hop proxy chains are explicitly designed rather than arbitrarily concatenating values.

Do not pass through raw `X-Forwarded-Host` or `X-Forwarded-Proto` asserted by Internet clients to the backend. Nor trust client IP headers if an upstream layer can spoof them.

### When Multiple Hops Exist

For example, a cloud load balancer sits in front of an ingress controller. The peer IP observed by the controller may be the load balancer IP rather than the user's. The scheme between those two tiers can also differ from the public scheme.

Configure trusted proxy sets according to the product/platform. No universal Kubernetes Ingress annotation guarantees all controllers handle multi-hop chains identically.

A fixed hostname reduces some header reliance for public URLs, yet does not make protecting forwarded headers unnecessary.

## 8. Path Prefixes and Rewrites Must Be Consistent

If exposing Keycloak under:

```text
https://identity.example.com/auth
```

decide clearly whether the backend serves `/auth` or the proxy strips the prefix before forwarding. Public URL configuration and internal serving paths must match that model.

Common mistakes:

- The proxy strips `/auth`, while the backend is also configured in a way that breaks the path.
- Both layers prepend the prefix, resulting in `/auth/auth/...`.
- Discovery works, while UI static assets or logout lack the prefix.
- One replica runs stale config so errors affect only a fraction of requests.

Do not rewrite strings in HTTP responses to patch a wrong issuer. Signed tokens still carry the server-issued `iss`, and other URLs may go uncorrected.

Prefer simple path models whenever possible. If a prefix is required, test full flows rather than only the root page.

## 9. HTTP Routing Must Preserve Protocol Contracts

Not all Keycloak endpoints are HTML pages. Token, introspection, userinfo, and callback endpoints have strict method, body, query, and response requirements.

Avoid:

- Rewriting or dropping OAuth/OIDC/SAML parameters.
- Applying an ingress external-authentication hook across all endpoints that returns login HTML to clients expecting JSON.
- Improperly caching responses containing tokens, cookies, or private data.
- Automatically retrying all POSTs without knowing whether the backend already processed them.
- Injecting redirects that break machine-to-machine flows.

An authorization code or refresh token has usage constraints; a `502/504` does not prove the request was never processed. Retries must follow protocol semantics and caller behavior, not a blanket proxy setting.

## 10. Timeouts, Buffers, and Request Limits

Ingress can enforce time, body, URL, or header limits. Values must match real flows and load.

Examples to review:

- SAML responses or requests differ in size from typical OIDC requests.
- Large cookies or headers may hit limits at a proxy layer.
- Slow IdPs/LDAP may push backend requests past timeouts.
- Interactive login spans multiple HTTP requests rather than holding a single HTTP connection while the user enters MFA.

Do not set all limits to unlimited to mask an error. Identify the specific request, size/time cause, and resource impact.

Client, edge, and dependency timeouts must align. If the edge gives up while the backend keeps processing slowly, retries can amplify load.

Corresponding annotations/options are controller-specific. Verify effective configuration, not merely the presence of an annotation in YAML.

## 11. Affinity Does Not Replace Proper Clustering

A controller may support cookie-based sticky sessions or similar mechanisms. Affinity can reduce node switching during interactive sequences depending on the cache/state model.

However:

- It does not replicate data.
- It does not bring a dead node back.
- It does not reconcile nodes using different databases or issuers.
- It can skew load without an appropriate handling policy.

Select an affinity mechanism supported by Keycloak and the controller, and test failover. Do not hardcode cookie names/formats from an older release without verification.

During drains or rollouts, unready nodes must stop receiving new requests within expected bounds even when clients still hold affinity cookies.

## 12. Protecting Paths That Bypass Ingress

A properly configured public Ingress can still be bypassed via:

- Other Services of type LoadBalancer or NodePort.
- Unintended HostPort/hostNetwork or published ports.
- Other Ingress resources sharing the same host/path.
- Secondary DNS records and ungoverned ingress classes.
- Direct traffic from unauthorized workloads inside the cluster.
- Backup endpoints left open from testing.

Audit both IPv4/IPv6 and deployment zones in scope. Never rely on ClusterIPs or pod IPs being hard to guess.

NetworkPolicies must permit the exact legitimate paths: application traffic from edge, inter-member cluster transport, probes/monitoring, and needed egress. A policy allowing only HTTP from ingress can inadvertently break clustering if valid peer paths are omitted.

Verify that the CNI actually enforces policies as expected; declaring YAML offers no protection if the platform does not enforce the mechanism.

## 13. Client-Side Verification

### Reading Public Discovery

Read-only metadata check against the illustrative hostname:

```bash
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Verify there are no unexpected HTTP URLs, pod/Service hostnames, backend ports, or wrong prefixes in the output.

### Observing the Public Admin Path

Within authorized scope, send unauthenticated requests to forbidden routes and correlate edge/backend logs. The goal is to prove the route is blocked at the right tier.

A `401/403` from Keycloak may simply indicate the Admin API still reached the backend and failed authorization. If the design requires the public edge not to serve that API, verify the routing decision rather than checking only the HTTP status code.

### Testing Spoofed Headers

Send metadata requests carrying client-supplied forwarded headers in a test environment. Responses must preserve the canonical URL or be rejected per policy, never changing issuer or endpoints to an arbitrary address.

### Checking Every Serving Path

Cover edge replicas, availability zones, and failover per design. One successful request does not prove all controllers and backends share the same configuration.

## 14. Pre-Launch Verification Matrix

| Scenario | Expected Result |
|---|---|
| Canonical DNS/HTTPS hostname | Reaches intended edge with valid certificate |
| Public HTTP | Redirected or rejected per chosen policy |
| Discovery | Issuer and endpoints match topology |
| Login/OIDC callback | Parameters preserved; accurate redirect and scheme |
| SAML if used | Bindings, bodies, and responses work within chosen limits |
| Logout/account flows | Required paths remain reachable |
| Admin via public edge | Blocked per private-path design |
| Public health/metrics | Not exposed unintentionally |
| Direct backend access | Unauthorized sources cannot reach it |
| Spoofed forwarded headers | Do not alter trust relationships or emitted URLs |
| Rollout/pod replacement | New backends emit proper hostname and take traffic once ready |
| Certificate renewal | Clients receive valid new certificate; no edge replica retains stale config unexpectedly |

Test both new token requests and fresh browser sessions. Cached tokens or existing sessions can hide failures in callbacks or new token issuance.

## 15. Diagnosing Common Failures

### `502/503` from Ingress

Inspect Service selector, EndpointSlice, `targetPort`, pod readiness, and backend protocol. An HTTPS backend misconfigured as HTTP or vice versa can also cause connection failures.

Do not grant Keycloak extra privileges or widen firewalls before identifying which hop failed.

### Redirects to HTTP or Internal Addresses

Check the full public hostname, proxy headers, TLS termination topology, and realm-specific overrides if any. Compare across replicas when errors are intermittent.

### Login Page Loads, but CSS/Images Fail

Check asset routing, prefixes, CSP, and server-generated URLs. Do not open all paths just to avoid adding a specific missing path group.

### Admin Console Cannot Log In Over Private Path

Trace the redirect chain to the admin login realm, static assets, and APIs. The canonical hostname of the authentication endpoint may be hitting a public allowlist that excludes that realm. Fix the private routing/DNS/policy design rather than exposing the Admin API indefinitely.

### Certificate Is Correct in Secret, Wrong at Endpoint

Check which controller actually handles the IngressClass, upstream load balancers, hostname/SNI, and certificate reload capability. The component serving the certificate may differ from the layer the operator is inspecting.

### An Annotation Has No Effect

Check the controller, version, configuration permissions, and controller logs. The Ingress API does not standardize all annotations, so an ignored value can still sit in YAML.

## 16. Learning Platform Deployment Example

A platform uses public hostname `sso.example.com`, a ClusterIP backend Service, and multi-pod Keycloak. The edge terminates TLS; the backend network permits only selected sources.

The deployment team pins the public URL at Keycloak, selects the forwarded header family matching the edge, and restricts public routes to required realms and features. Administrative paths are tested separately, including administrator login steps.

During an ingress class migration, discovery begins emitting the wrong scheme because the proxy header chain changed. The team fixes header trust/overwrite settings at the edge and verifies issuer and redirects. They do not add an HTTP issuer to APIs just to make tokens pass validation.

In another audit, an old LoadBalancer Service is discovered permitting direct backend access. A correct public Ingress was insufficient; the stale Service is decommissioned via change process and network policies are re-verified.

## 17. Completion Criteria

An Ingress/hostname/TLS setup has sufficient operational basis when there is evidence that:

- DNS, IngressClass, controller, Service, and endpoints establish the exact intended access path.
- TLS is valid along each leg of the chosen model, with tested renewal procedures.
- Keycloak advertises consistent hostnames and issuers across all replicas.
- Forwarded headers are trusted only from legitimate proxies and handled safely.
- Paths/prefixes, bodies/queries, and protocol responses are preserved intact.
- Admin, management, and cluster transport endpoints are not exposed unintentionally.
- Backend bypass paths are absent and network policies are enforced.
- Timeouts, affinity, and rollouts preserve verified behavior.

Ingress forms part of the identity system's trust boundary. Proper configuration aligns the public address, issued identity, and internal transport path while clearly bounding what is exposed externally.
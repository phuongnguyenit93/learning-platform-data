# Ingress

## Lesson objectives

After this lesson, you can describe the request path from the Internet or internal networks to container/Kubernetes workloads; distinguish between Ingress resources, Ingress controllers, Services, Gateway API, and load balancers; assess risks from host/path routing, TLS termination, annotations, default backends, and controller access permissions; and design scoped ingresses with proper authentication, resource limits, and backend segmentation. You will also learn how to manage changes, monitor exposure, test within approved environments, and verify live configuration post-deployment.

## 1. What is Ingress?

In Kubernetes, **Ingress** is an API resource describing how to route HTTP and HTTPS from outside the cluster to Services inside the cluster, typically based on hostname and path. The Ingress resource declares routing intent; an **Ingress controller** watches that resource and configures a data plane—such as a reverse proxy or load balancer—to perform the routing.

Ingress is part of the attack surface because it creates application entry points, determines which hostnames/paths are exposed, which backends receive requests, and which policies are applied before traffic reaches pods.

Related components:

- **Ingress resource:** declares hosts, paths, backend Services, and basic TLS configuration.
- **Ingress controller:** implements routing behavior; for example, controllers based on NGINX, HAProxy, Traefik, or cloud load balancers.
- **Service:** provides a stable address and selects backend pods.
- **EndpointSlice:** represents the actual endpoints to which a Service can forward traffic.
- **Load balancer:** receives external traffic and forwards it to the controller or nodes.
- **Gateway API:** Kubernetes API suite extending the gateway/listener/route model and separation of permissions between platform owners and application owners.
- **NetworkPolicy:** controls part of network-layer traffic between pods/namespaces; does not replace host/path routing or application authentication.

An Ingress resource does not create a listener or route by itself if no matching controller is handling it. Conversely, a controller can be configured by sources other than Ingress resources, so inventory both Kubernetes objects and controller/load-balancer configurations.

## 2. Request path

A common request path:

```mermaid
flowchart LR
    C[Client] --> D[DNS]
    D --> L[Cloud load balancer / edge]
    L --> IC[Ingress controller]
    IC --> S[Kubernetes Service]
    S --> P[Backend Pod]
    P --> A[Application authentication and authorization]
```

Depending on architecture, the load balancer may forward traffic to the controller via `NodePort`, host ports, or network endpoints; a service mesh may insert an intermediate proxy; TLS may terminate at the edge, controller, or pass through to the backend.

When reviewing, determine:

- Which DNS records point to the load balancer or ingress address?
- Is the load balancer public or internal? Are IPv4 and IPv6 listeners present?
- Which ports are open on listeners and which TLS policies are used?
- Which controller processes the Ingress resource and under which ingress class?
- How are hosts/paths mapped to Services and ports?
- Which pods does the Service select via selectors or `EndpointSlice`?
- Can backends be called directly from sources other than the controller?
- At which layers are authentication, authorization, rate limiting, and WAF enforced?
- How are client headers and source IPs forwarded, normalized, and trusted?
- Are there alternative access paths via `NodePort`, `LoadBalancer` Services, `port-forward`, mesh, or public pod IPs?

Never infer that a backend is reachable only through Ingress simply because the app is published via Ingress. Check Service types, node listeners, network routes, and operational permissions.

## 3. Ingress resource and Ingress controller

The Ingress resource is desired configuration; the controller is the component realizing it. Two clusters can run the exact same Ingress manifest yet behave differently if controllers, versions, annotations, or defaults differ.

### 3.1. IngressClass

`IngressClass` specifies the intended controller to process an Ingress. The `ingressClassName` field on the resource links it to the corresponding class. A cluster may run multiple controllers serving different purposes, such as public, internal, staging, or a specific application group.

Check:

- Does the Ingress explicitly declare `ingressClassName`?
- Does the class point to the intended controller?
- Does any controller pick up Ingresses without a class or with an unknown class?
- Does the controller watch the entire cluster or only permitted namespaces?
- Who has permission to create or modify `IngressClass` and controller parameters?
- Are public and internal ingresses separated in network, identity, and policy?

Do not rely on class names like `internal` or `private` to conclude exposure. Inspect the actual Service/load balancer, listeners, and routes created by the controller.

### 3.2. Default backend

The default backend handles requests not matching declared hosts/paths or fallback cases configured on the controller. If the default backend displays debug pages, version information, or an internal application, requests to unknown hostnames can leak information.

Use a minimal default backend returning generic errors without revealing stack traces or service inventories. Test behavior with unmatched `Host` headers and undeclared paths.

### 3.3. Controller scope and multi-tenancy

A controller can watch resources in one namespace or cluster-wide. Controllers with broad permissions can read Ingresses, Secrets, and Services across multiple namespaces. Identify the service account's effective permissions, watch scope, controller isolation, and who can create routes.

In clusters shared by multiple teams or tenants, maintain clear boundaries between platform teams and application teams. Do not allow an untrusted namespace to create an Ingress that alters shared configurations or hijacks another namespace's hostname.

## 4. Host and path routing

Ingress typically routes based on hostname and path. A single rule can direct multiple hostnames or paths to different Services.

Illustrative configuration example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-web
  namespace: production
spec:
  ingressClassName: public
  rules:
    - host: orders.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
```

This is a structural example. Controller, DNS, TLS, and related policies must still be configured and verified separately.

### 4.1. PathType

Kubernetes Ingress defines primary path types:

- **Exact:** matches the path exactly.
- **Prefix:** matches path segments by element, not simply arbitrary string prefix matching.
- **ImplementationSpecific:** matching behavior depends on the controller.

When multiple rules match, API precedence rules and controller-specific behavior must be understood. In Kubernetes Ingress, longer paths take precedence; for equal lengths, `Exact` takes precedence over `Prefix`. `ImplementationSpecific` can introduce differences across controllers.

Avoid `ImplementationSpecific` unless controller-specific features are needed. If used, document controller/version and add verification tests. Particularly check differences in slash normalization, percent-encoding, dot segments, path segments, and rewrites so a security layer does not inspect a different path than the backend.

### 4.2. Host header and wildcards

The `Host` header is client-supplied input and can be spoofed. Host-based Ingress routing does not replace identity verification or authorization. If an application uses the `Host` header to build absolute URLs, validate redirects, or select tenants, identify trusted host sources and configure trusted proxies properly.

Wildcard hosts can broaden scope beyond intent. For instance, `*.example.com` could encompass subdomains managed by other teams or self-provisioned by tenants. Define who may own hostnames, who issues DNS records, and how to prevent one namespace from claiming another namespace's host.

### 4.3. Route overlap and shadowing

Different Ingress resources can declare overlapping hosts/paths. Controllers may merge configurations, prioritize rules by order, or resolve conflicts differently. This can route requests to an unexpected backend.

Incorporate route-conflict checks into reviews and CI. Check shared hostnames, path overlaps, wildcards, default backends, and rewrite annotations. Post-deployment, verify live routing using test requests from the proper network zone.

## 5. TLS termination and certificates

Ingress typically terminates TLS at the load balancer or controller, then forwards traffic to the backend. The `tls` field in Ingress can reference a Kubernetes Secret containing a certificate and private key for the hostname.

Questions to verify:

- Does TLS terminate at the edge, controller, or backend?
- Are connections from edge to controller and backend encrypted?
- Do certificate SANs match the hostnames?
- Do Secrets holding private keys have proper namespace, RBAC, and encryption?
- Who can read or modify TLS Secrets?
- Does certificate rotation update all replicas and listeners?
- Does the controller have a fallback certificate for unmatched hosts?
- Do TLS protocol/cipher policies meet baseline requirements?
- Are there unencrypted HTTP paths or inconsistent redirects?

### 5.1. TLS termination at ingress

If TLS terminates at the ingress controller, traffic from controller to backend may be plaintext HTTP unless upstream TLS is configured. This may be acceptable in certain protected network environments, but requires evaluating the threat model, node trust, and in-cluster traffic visibility.

For sensitive data or trust boundaries across nodes/namespaces, consider TLS or mTLS from ingress to backend. When using mTLS, verify certificate identity and authorization at the backend rather than merely enabling encryption.

### 5.2. TLS passthrough

TLS passthrough is not a standard behavior supported identically across all Kubernetes Ingress controllers. Some controllers provide custom mechanisms to forward TLS without decrypting at ingress. Verify controller capabilities and the impact on host/path routing, WAF, logging, and L7 policies. Never assume you can simultaneously do end-to-end passthrough and apply full HTTP path routing at the same layer.

## 6. Authentication and authorization at ingress

Ingress can integrate authentication or forward requests to an external authentication service. This is an additional protective layer; backends must still check permissions for specific resources and actions.

Distinguish:

- **Network access:** client can connect to the listener.
- **Authentication:** system determines who the client/user is.
- **Authorization:** determines what that identity is allowed to do.
- **Backend authorization:** service checks permissions on resource, tenant, and action at processing time.

Controls to consider:

- Which public routes require authentication?
- Do health check or readiness routes actually need to be public?
- Is the external auth service called over a protected channel with appropriate timeouts?
- Can identity headers added by ingress be spoofed by clients?
- Does the backend trust identity headers only from trusted proxies, or accept them directly from any source?
- Are sessions/cookies/tokens handled consistently across redirects and subdomains?
- Are admin/debug endpoints accidentally exposed on the same ingress?

If ingress adds headers such as `X-User`, `X-Forwarded-User`, or role headers, strip any client-sent values before setting verified ones. Backends should trust identity headers only from authenticated proxies or network paths; if backends can be called directly, enforce mechanisms preventing header spoofing.

## 7. Header forwarding and source IP

Reverse proxies typically add or forward headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, or `Forwarded`. Backends use them to determine client IP, original scheme, or requested host.

Risk arises when applications trust headers that clients can supply themselves. Attackers can spoof IPs, corrupt audit logs, bypass rate limits, or manipulate allowlist logic.

Principles:

- Identify which proxies/load balancers are trusted.
- Configure the controller to normalize or overwrite forwarding headers to match topology.
- Backends trust headers only from authenticated hops or specific proxy ranges.
- Never use IP headers as the sole authentication factor.
- Check `externalTrafficPolicy`, proxy protocol, and source NAT per platform.
- Log both network-observed source IP and normalized client IP when needed.

`externalTrafficPolicy: Local` can better preserve client source IPs in some environments, but affects traffic distribution and health checks. Verify cloud load balancer/CNI semantics rather than enabling blindly from templates without testing.

## 8. Annotations and controller-specific configuration

Many controllers extend Ingress using annotations or custom resources. Annotations can control rewrites, timeouts, body sizes, authentication, rate limits, allowlists, snippets, upstream protocols, or other proxy behaviors.

Annotations form a configuration surface that directly impacts the proxy. Requirements:

- Maintain an allowlist of annotations permitted for application owners.
- Block or restrict annotations capable of injecting arbitrary configuration.
- Review changes to rewrites, auth, TLS, upstreams, and timeouts.
- Do not allow untrusted tenants or namespaces to inject arbitrary configuration snippets into a shared proxy context.
- Document the controller and version upon which annotations depend.
- Check for deprecated annotations or changed semantics.
- Include the controller's effective configuration in post-deployment verification.

An annotation allowing configuration snippet injection can escalate privileges from one route to the entire controller or impact other hosts, depending on how the controller applies it. Enable such features only with strong justification, narrow scope, and strict review.

### 8.1. Timeouts, body size, and buffering

Overly long timeouts can hold open connections and workers, increasing resource exhaustion risk. Overly large body sizes can consume controller disk or memory. Buffering and upload behavior affect where temporary data is stored.

Set limits per API type and business requirement: request body size, header size, connection/request timeout, upstream timeout, response buffering, and retries. Do not apply one overly permissive setting across every route when upload or streaming endpoints have distinct requirements.

### 8.2. Rewrites and path normalization

Rewrites can cause a controller to translate `/public/api/v1/x` into `/internal/x`. If WAF, auth middleware, and backend interpret paths differently, bypasses or misrouting can occur. Test paths with repeated slashes, percent-encoding, relative segments, and special characters in a test environment.

## 9. WAF, rate limiting, and abuse prevention

Ingress is a practical place to apply several L7 protections:

- WAF or rules detecting anomalous requests.
- Rate limits per client, route, credential, or tenant.
- Request body/header size and connection count limits.
- Timeouts and concurrency limits.
- HTTP method and content-type restrictions per route.
- Blocking unexposed administrative or debug paths.
- Bot protection or challenges when appropriate.

WAF does not replace fixing application vulnerabilities. WAF rules can have false positives or false negatives; test per route and realistic data. IP-based rate limiting can misfire if proxy headers are untrusted or many users share NAT. Combine identity, API key, tenant, and route where possible.

## 10. Backend Services and NetworkPolicy

Ingress controllers usually forward requests to a Service, which then selects backend pods. Verify Service selectors, `EndpointSlice`, port mappings, and readiness to avoid sending traffic to unintended pods or stale endpoints.

Principles:

- Services expose only needed ports.
- Backends do not need public `LoadBalancer`/`NodePort` if they receive traffic solely from ingress or internal services.
- Use `NetworkPolicy` to restrict which pods can connect to backends when supported by CNI.
- Allow traffic from the identified controller/namespace rather than the entire cluster.
- Check `hostNetwork`, node-level traffic, and paths outside `NetworkPolicy` scope.
- Backends still authenticate and authorize independently.
- Readiness/liveness endpoints should not expose sensitive data or operations.

`NetworkPolicy` primarily controls network-layer traffic by pod/namespace/IP/port depending on CNI. It does not understand hosts/paths, JWT claims, or business permissions. Combine it with ingress routes, service identities, and backend policies.

## 11. Public and internal ingress

Not every application needs public ingress. Separating public and internal traffic reduces Internet-reachable endpoints and limits blast radius.

For public ingress:

- Expose only necessary hostnames and routes.
- Use valid TLS, security headers, and appropriate WAF/rate limits.
- Do not expose admin, metrics, debug, and unnecessary health details.
- Maintain DNS, certificate, and owner management processes.
- Check IPv4/IPv6 and public load balancer exposure.

For internal ingress:

- Use an internal load balancer or private address per architecture.
- Restrict sources via network policies/firewalls and identity.
- Do not assume internal traffic is always trustworthy.
- Require authentication and authorization for sensitive endpoints.
- Check peering, VPN, transit routes, and corporate network access.

A class named `internal` does not make an endpoint private. Verify the actual load balancer scheme, IP, routes, and DNS.

## 12. Multi-tenant ingress and hostname ownership

In shared clusters, multiple teams or tenants may create routes. Without policies, one group could declare conflicting hostnames, claim wildcards, or point routes to Services outside their scope.

Controls:

- Assign hostnames/domains to explicit owners and namespaces.
- Use admission policies to validate hosts, classes, annotations, and backend namespaces.
- Prevent route conflicts and hostname takeover.
- Separate controllers or Gateways along trust boundaries when needed.
- Prevent application owners from reading TLS Secrets in other namespaces.
- Restrict permissions to create Services/Ingresses and modify label selectors.
- Apply quotas and policies per namespace/tenant.
- Audit DNS, certificate, route, and ownership changes.

Do not use namespace names or self-declared labels as sole proof of domain ownership. Hostnames must be allocated through a platform/domain-owner process.

## 13. Gateway API

Gateway API is Kubernetes's networking API suite providing `GatewayClass`, `Gateway`, listeners, and Route types (such as `HTTPRoute`). It more cleanly separates platform operators managing gateways/listeners from application owners managing routes allowed to attach to a gateway.

Gateway API can support more sophisticated routing and delegation models than the Ingress API. However, actual capabilities depend on the Gateway controller and version. Check:

- `GatewayClass` and controller implementation.
- Listener addresses, ports, hostnames, and TLS modes.
- Which routes may attach to which listeners via `allowedRoutes`.
- Namespace selectors and cross-namespace policies.
- `ReferenceGrant` or equivalent mechanisms for cross-namespace resource references.
- Status conditions for `Accepted`, `Programmed`, and related states.
- Permissions determining who can create `Gateway`, `HTTPRoute`, TLS Secrets, and policies.

Do not assume Gateway API is automatically more secure than Ingress. It provides clearer delegation and expressiveness, but still requires proper attachment, hostname, and RBAC configuration.

## 14. RBAC and protecting the ingress control plane

Anyone permitted to create or modify `Ingress`, `Service`, `Secret`, `IngressClass`, `Gateway`, or annotations can alter an application's access surface. Permissions over the controller Deployment, ConfigMap, CRDs, and service account have even greater impact.

Inventory permissions to:

- Create/update/delete `Ingress` or `HTTPRoute`.
- Create/modify `LoadBalancer` or `NodePort` Services.
- Read, create, or modify TLS Secrets.
- Modify `IngressClass`, `GatewayClass`, `Gateway`, and controller configurations.
- Modify the controller Deployment, image, args, ConfigMap, and service account.
- Create admission policies or modify policy validation.
- Modify DNS records, load balancer listeners, certificates, and firewalls.

Apply least privilege per namespace and role. Separate platform admin privileges from application route owners. Do not grant read access to all Secrets to groups that only need to create routes. Protect the controller's service account, limiting tokens, images, and Kubernetes API permissions to what is required.

## 15. IaC, admission policies, and drift

Ingresses, Gateways, Services, controllers, and load balancers should be managed via versioned, reviewed manifests/IaC. CI/CD can check host conflicts, classes, TLS, backends, annotations, and exposure prior to apply.

Useful controls:

- Require explicit `ingressClassName` or Gateway references.
- Block hosts not belonging to allocated domains/namespaces.
- Block non-allowlisted annotations or dangerous snippets.
- Require TLS for public routes per baseline.
- Block out-of-policy public Service types.
- Check route conflicts, wildcards, and default backends.
- Restrict referenced backend Services/ports.
- Review changes to controller images, versions, ConfigMaps, and RBAC.
- Compare manifests against live state and detect drift.

Admission policies prevent invalid configurations before persistence, but do not replace runtime checks. A controller might fail to process an object, a load balancer might fail to update, or live state might diverge due to sync errors. Monitor status conditions and verify the data plane after deployment.

## 16. Controlled ingress testing

Testing must define cluster, namespace, ingress class/controller, hostname, routes, environment, accounts, and test sources. Never send load-inducing traffic or test routes on out-of-scope domains.

Reference procedure:

1. **Confirm scope:** record cluster, namespace, domain, public/internal listeners, and test backends.
2. **Inventory resources:** collect `Ingress`/`IngressClass`, `Gateway`/Routes if used, `Service`, `EndpointSlice`, Secret metadata, and controller version.
3. **Check exposure:** identify load balancer, IPs, DNS, listeners, IPv4/IPv6, and Service types.
4. **Check routes:** verify hosts, `pathType`, overlaps, wildcards, default backend, and rewrites.
5. **Check TLS:** verify certificate SANs, chains, expiry, TLS policies, and upstream encryption.
6. **Check identity:** verify auth, header forwarding, trusted proxies, and backend authorization.
7. **Check annotations:** compare against allowlist, timeouts, body sizes, auth, rate limits, and snippets.
8. **Check backend reachability:** verify Service selectors, `EndpointSlice`, and `NetworkPolicy`.
9. **Check control plane:** review RBAC, service accounts, Secret access, and admission policies.
10. **Check behavior:** use test accounts and benign requests to verify allow/deny, host/path conflicts, and default responses.
11. **Check logging:** confirm request IDs, source identities, routes/backends, and errors are logged without leaking sensitive data.
12. **Retest:** verify routes, load balancers, and backends after remediation.

Prefer reading configurations, policy scanners, test manifests, and staging environments. For connectivity tests, use organization-controlled hostnames and backends. Do not attempt auth bypasses, parser fuzzing, or load generation against production without dedicated planning and approval.

## 17. Monitoring and incident response

Log/telemetry sources:

- Load balancer access logs and listener metrics.
- Ingress controller access/error logs.
- Kubernetes audit logs for `Ingress`, `Service`, `Secret`, `Gateway`, and RBAC changes.
- Controller events/status and configuration reload results.
- DNS change logs and certificate lifecycle telemetry.
- WAF/rate-limit events.
- Backend application logs and traces.
- `NetworkPolicy`/CNI flow logs and cloud flow logs.

Signals to monitor:

- New hostnames or public listeners.
- New routes pointing to sensitive Services or other namespaces.
- Out-of-process annotation or controller config changes.
- TLS Secrets read/modified or certificates nearing expiration.
- Spikes in requests, 4xx/5xx responses, or anomalous rate-limit events.
- Unusual `Host` headers, route conflicts, or default backend traffic spikes.
- Backends receiving direct traffic outside the expected ingress path.
- Controller restart/reload failures or status not reaching `Programmed`/`Accepted`.
- `LoadBalancer`/`NodePort` Services created outside baseline.

When unauthorized route modifications are detected:

1. Identify object, namespace, principal, change timestamp, and controller.
2. Verify live load balancer listeners, DNS, routes, and backends.
3. Assess which data and endpoints may have been exposed.
4. Revoke the route or listener per incident procedure while avoiding unintended service disruption.
5. Inspect related Secrets, service accounts, controller configs, and RBAC permissions.
6. Preserve audit/access logs and change history.
7. Check alternative access paths such as `NodePort`, public Services, or IPv6.
8. Restore verified manifests/controller configs and retest.
9. Update policies, owners, and detections to prevent recurrence.

## 18. Example: public ingress for a SaaS application

A cluster runs three applications: a public website, a customer API, and an internal admin dashboard. The platform team deploys two ingress controllers: `public` and `internal`. The public controller receives HTTPS from the Internet; the internal controller attaches only to an internal load balancer.

The website and API use ingress class `public`, per-namespace TLS Secrets, hosts allocated from the domain inventory, and edge WAF/rate limiting. The dashboard uses class `internal`, an internal hostname, and requires SSO/MFA. Backend Services have no public `LoadBalancer` or `NodePort`; `NetworkPolicy` allows traffic only from the corresponding controller and required services.

During review, the team finds that one team's namespace can create Ingresses with wildcard hosts and unrestricted snippet annotations. This could cause route conflicts or affect shared proxy configuration. The team implements admission policies checking domain ownership, restricting annotations, isolating controller scope, and tightening RBAC. They verify the default backend discloses no information and backends do not accept direct Internet requests.

After deployment, the team verifies DNS, listeners, TLS, host/path routing, access logs, and `NetworkPolicy` using test accounts. They reconcile Ingress status against live load balancer settings and confirm the dashboard is unreachable from public networks.

## 19. Common misconceptions

- **"Creating an Ingress resource is enough to publish an application."** A controller and real network path are required; the resource alone creates no listener.
- **"An ingress class named internal means private."** Exposure depends on load balancer, IPs, routes, and DNS.
- **"TLS at ingress protects the whole path to the backend."** TLS termination can leave upstream traffic as HTTP unless configured further.
- **"Ingress authentication replaces backend authorization."** Backends must still verify permissions on resources and tenants.
- **"The Host header is a trustworthy identity."** Clients can send arbitrary `Host` values; govern domain ownership and trusted proxies.
- **"All controllers handle annotations the same way."** Annotations and semantics depend on implementation/version.
- **"NetworkPolicy controls hosts/paths."** `NetworkPolicy` primarily controls network traffic, not L7 routes or auth.
- **"WAF blocks all application bugs."** WAF is a supplemental layer, not a substitute for fixing bugs and checking authorization.
- **"Backends are not public because Ingress exists."** `NodePort`, `LoadBalancer` Services, public IPs, or other routes may still be open.
- **"Gateway API automatically solves multi-tenancy."** Attachment, hostnames, namespaces, and RBAC still require explicit policies.

## 20. Ingress review checklist

- [ ] Mapped DNS, load balancers, listeners, controllers, Services, and backend pods?
- [ ] Do Ingress resources have explicit classes/controllers and are they processed properly?
- [ ] Are public and internal ingresses separated by network and trust boundaries?
- [ ] Are hosts/paths, wildcards, `PathType`, and route overlaps checked?
- [ ] Does the default backend return minimal errors without disclosing information?
- [ ] Are TLS certificates, Secret access, termination points, and upstream encryption clear?
- [ ] Are authentication, trusted headers, and backend authorization verified independently?
- [ ] Do source IPs and forwarding headers trust only identified proxies?
- [ ] Are annotations allowlisted, and are snippets and rewrites reviewed?
- [ ] Are request sizes, timeouts, buffering, rate limits, and WAF appropriate?
- [ ] Do backend Services lack unnecessary public exposure?
- [ ] Does `NetworkPolicy` restrict traffic to backends per CNI capabilities?
- [ ] Are hostname ownership and namespace/tenant isolation enforced?
- [ ] Do RBAC and controller service accounts follow least privilege?
- [ ] Are Gateway API attachments/`allowedRoutes`/`ReferenceGrant` checked if used?
- [ ] Are IaC, admission policies, and drift detection applied?
- [ ] Are load balancer, controller, Kubernetes audit, and backend logs sufficient for investigation?
- [ ] Does testing use hostnames, accounts, and backends within approved scope?
- [ ] Post-change, have data plane, DNS, TLS, and all alternative access paths been verified?

## Conclusion

Ingress is a critical entry point for container/Kubernetes applications, where DNS, load balancers, controllers, host/path routes, TLS, and backends converge into an access path. By inventorying the entire path, restricting hostnames and annotations, protecting TLS Secrets and controllers, separating public/internal ingresses, governing headers and identities, restricting backends via `NetworkPolicy`, managing RBAC/IaC, and verifying the data plane post-deployment, teams can reduce service exposure and better control how requests enter the cluster.

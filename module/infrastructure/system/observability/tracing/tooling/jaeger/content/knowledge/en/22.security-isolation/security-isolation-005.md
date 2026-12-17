# Using a Reverse Proxy or Authentication Gateway and Preventing Bypass Access

The Jaeger v2 Query service provides a web UI and APIs for searching, viewing trace details, listing services, and analyzing inter-service relationships. Trace data can contain URLs, user information, SQL, exceptions, internal system names, and business attributes. Therefore, the Query endpoint should not be exposed directly to every client in the cluster or on the Internet.

A common pattern is placing a reverse proxy, ingress, or API gateway in front of Jaeger Query. The gateway authenticates users/services, checks permissions, enforces rate limits, and forwards requests to Query. However, a gateway is only effective when all access paths to Query pass through it. If Query remains exposed via a `LoadBalancer`, `NodePort`, Pod IP, or another unauthenticated Ingress, clients can bypass the gateway and access the data directly.

The goal of this lesson is to build a verifiable access boundary: Query accepts traffic only from trusted gateways; the gateway authenticates and authorizes before forwarding; and alternative access paths are eliminated or controlled through network policies, firewalls, and Kubernetes RBAC.

## 1. Distinguishing Authentication, Authorization, and Network Isolation

These three layers complement each other:

| Layer | Question | Control Examples |
|---|---|---|
| Authentication | Who is the client? | OIDC login, bearer token, mTLS client certificate |
| Authorization | What data is that identity allowed to view? | Role/scope, team or tenant policy, environment access |
| Network isolation | Can the client connect to Query at all? | ClusterIP, NetworkPolicy, firewall, security group, private load balancer |

Server TLS authenticates the server and encrypts the transport channel; it does not decide which traces a user may view. A NetworkPolicy can block a Pod from connecting to Query, yet it does not identify the human user sitting behind that Pod. A gateway can authenticate a user, yet it fails to protect Query if another network path remains open.

Jaeger Query primarily provides a query API. Do not assume every Jaeger v2 release includes built-in user login, RBAC, or tenant isolation. In many architectures, a reverse proxy/API gateway handles authentication and authorization. Verify the security capabilities of the exact Jaeger release and enabled extensions before relying on native mechanisms.

## 2. Architecture for Gateway-Mediated Access

Reference model:

```text
Users / automation
          |
          | HTTPS + OIDC / bearer token
          v
   Public or private DNS
          |
          v
    Ingress / API Gateway
    - verify identity
    - enforce permissions
    - rate limit / audit
    - normalize headers
          |
          | only the gateway is allowed to connect
          v
  jaeger-query.observability.svc
          |
          v
       Jaeger Query
          |
          v
        Trace storage

Application pods or unauthorized clients
          |
          X  no direct path to Query
```

The gateway publishes the hostname users access, such as `tracing.example.com`. Jaeger Query resides on the internal network, exposed via a `ClusterIP` Service. NetworkPolicy permits only the gateway to connect to the Query port; all other sources are denied. Do not create a `NodePort` or public `LoadBalancer` for Query unless an equivalent control layer exists.

In this model, the UI, deep links `/trace/<trace-id>`, and the Query API `/api/*` must all pass through the same gateway. Never protect the HTML page while leaving the API directly reachable; users can invoke the API without the UI.

## 3. Placing Jaeger Query Behind a Reverse Proxy

Jaeger Query commonly listens on HTTP port `16686` in typical configurations. The actual port depends on the configuration file and running Jaeger v2 release. The reverse proxy accepts HTTPS on the client side and forwards requests to the internal Query service.

An Nginx example using `auth_request` to call an external authentication service:

```nginx
server {
    listen 443 ssl;
    server_name tracing.example.com;

    ssl_certificate     /etc/nginx/tls/tls.crt;
    ssl_certificate_key /etc/nginx/tls/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Internal endpoint for Nginx to query the auth service.
    location = /_auth {
        internal;
        proxy_pass http://oauth2-proxy.auth.svc.cluster.local/oauth2/auth;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header X-Original-URL $scheme://$http_host$request_uri;
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header Cookie $http_cookie;
    }

    # Protect the entire UI, API, and static assets.
    location / {
        auth_request /_auth;
        auth_request_set $authenticated_user $upstream_http_x_auth_request_user;

        proxy_pass http://jaeger-query.observability.svc.cluster.local:16686;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;

        # Overwrite client-sent header with the value verified by the auth service.
        proxy_set_header X-Authenticated-User $authenticated_user;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

This is an illustrative example; the `/oauth2/auth` endpoint and `X-Auth-Request-User` response header must match the actual auth service configuration. With Nginx `auth_request`, a 2xx response lets the request proceed; 401/403 from the auth subrequest blocks the request. Login redirect handling may require `error_page` or specific configuration depending on the authentication product.

The `internal` directive prevents clients from calling `/_auth` directly as a normal route. `location /` applies authentication across UI pages, APIs, and static assets. Do not define a separate `location /api/` without `auth_request`, as that creates a bypass path for the Query API.

This example does not configure a specific authorization policy inside Nginx. The auth service must verify user/group/scope and decide who may access Jaeger. The `X-Authenticated-User` header is solely gateway-generated metadata; Jaeger Query does not automatically enforce RBAC based on this header unless an extension or policy layer is explicitly configured. Without per-tenant authorization at Query/storage, every user passing through the gateway may be viewing the same set of traces.

## 4. Configuring Ingress with External Authentication

With `ingress-nginx`, external auth annotations can verify requests before proxying to Query. Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-query
  namespace: observability
  annotations:
    nginx.ingress.kubernetes.io/auth-url: "http://oauth2-proxy.auth.svc.cluster.local/oauth2/auth"
    nginx.ingress.kubernetes.io/auth-signin: "https://$host/oauth2/start?rd=$escaped_request_uri"
    nginx.ingress.kubernetes.io/proxy-connect-timeout: "3"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "30"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - tracing.example.com
      secretName: tracing-tls
  rules:
    - host: tracing.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
```

These annotations are specific to `ingress-nginx`, not standard Ingress properties, and do not apply to all controllers. You must deploy a separate `/oauth2/*` route to the auth proxy for login/sign-in to work; that route must not attach the same auth policy in a way that causes the auth service to call itself in a loop. Verify how the controller handles cookies, redirects, auth responses, and forwarded headers for the version in use.

An Ingress is only one entry point. It does not automatically prevent direct access to the `jaeger-query` Service from other Pods. You must combine a private Service with NetworkPolicy or an equivalent network authorization mechanism.

## 5. Making the Query Service Internal-Only

The Kubernetes Service for Query should use `ClusterIP`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: query-http
      port: 16686
      targetPort: 16686
      protocol: TCP
```

The selector `app: jaeger` is only an example; it must match the labels of Pods running Query. If Query is deployed as a separate Deployment, use a dedicated selector like `app: jaeger-query`. Check `EndpointSlice` to confirm the Service points only to Pods fulfilling the proper role.

Do not configure `type: NodePort` or `type: LoadBalancer` for Query if the gateway is the sole entry point. If the Service previously had a public type, changing it back to `ClusterIP` may not immediately remove all old cloud resources in every environment; check load balancers, firewall rules, DNS, and cloud-controller-provisioned resources.

Do not use `externalIPs`, `hostPort`, or `hostNetwork`, which would inadvertently create additional access paths. Restrict permissions to create Services/Ingresses in the `observability` namespace using Kubernetes RBAC and admission policies if the organization supports them.

## 6. NetworkPolicy Allowing Only the Gateway to Access Query

A `ClusterIP` Service provides an internal address, yet other Pods in the cluster can still connect unless blocked by network policy. With a CNI supporting Kubernetes NetworkPolicy, you can select Query Pods and allow only the ingress controller to reach the Query port:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-to-jaeger-query
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: jaeger-query
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
          podSelector:
            matchLabels:
              app.kubernetes.io/component: controller
      ports:
        - protocol: TCP
          port: 16686
```

This policy illustrates selecting controller Pods in the `ingress-nginx` namespace; actual ingress controller labels may differ. `namespaceSelector` and `podSelector` within the same `from` item are combined with logical AND. If the controller runs in a different namespace or with different labels, substitute the actual values.

When applying an ingress policy, also verify health probe traffic, metrics scraping, and service mesh sidecars if present. NetworkPolicy does not natively understand the concept of "authenticated Ingress"; it sees only network/Pod sources. Some CNIs or ingress controllers using host networking/SNAT can make the source address observed by Query differ from the expected Pod IP. Inspect the packet path and test in practice before deploying to production.

NetworkPolicy also does not replace authorization at the gateway. It restricts connection sources to Query at the workload level, while the gateway still must verify the user and permissions of each request.

## 7. Eliminating Bypass Access Paths

A gateway protects Query only when no alternative entry path remains. Audit the following possibilities:

| Access Path | Why It Can Bypass | Control Measure |
|---|---|---|
| NodePort | Opens a port on node addresses, bypassing Ingress | Do not use NodePort for Query; check firewalls and legacy Services |
| LoadBalancer | Creates a separate public/internal address pointing directly to Query | Use ClusterIP; audit cloud LBs and security groups |
| Pod IP | Other Pods can call the Query Pod IP directly if network permits | NetworkPolicy, CNI policies, and no unnecessary Pod network sharing |
| ClusterIP DNS | Any Pod in the cluster with a network path can attempt to connect | NetworkPolicy allowing only the gateway and approved operational sources |
| Secondary Ingress/Gateway | Has a route to the same backend lacking auth or with weaker policy | Enumerate all Ingresses/Gateways and check every host/path |
| HostPort/hostNetwork | Opens a listener directly on the node network | Avoid for Query; inspect Pod specs and firewalls |
| `kubectl port-forward` | Users with Kubernetes permissions can tunnel to the Service/Pod | Restrict RBAC `pods/portforward`, `pods/exec`, and namespace access |
| Service mesh route | Another VirtualService/Gateway or policy may open extra paths | Audit mesh routes, AuthorizationPolicy, and PeerAuthentication |
| Debug Pod/ephemeral container | Users able to create workloads/debug pods can reach internal networks | Restrict RBAC, admission policies, and audit debug operations |

You cannot prevent highly privileged cluster administrators from accessing data if they hold permissions to create Pods, exec, or port-forward. That is Kubernetes's privilege boundary. If administrators must also be constrained, you need break-glass procedures, auditing, separation of duties, and proper cluster governance.

## 8. Protecting Kubernetes RBAC and `port-forward` Operations

A user with `create` permission on the `pods/portforward` subresource can open a tunnel to a Pod or Service without passing through the public Ingress. Likewise, permission to create Pods in the namespace allows running a debug workload that calls the Query `ClusterIP`.

Therefore:

- Do not grant `cluster-admin` to people who only need to view traces.
- Allow only platform/on-call groups to access the `observability` namespace as needed.
- Restrict `create` on `pods/portforward`, `pods/exec`, `pods/attach`, and Pod/Deployment creation permissions in the namespace.
- Audit `port-forward` and `exec` operations if the platform supports it.
- Separate the Jaeger UI reader role from Kubernetes administration roles.
- Use time-bound break-glass roles with justification logging when direct access is required.

Kubernetes RBAC does not authorize trace contents inside Jaeger. It controls who can manipulate cluster resources. Users who only need to view traces should go through the gateway's identity/auth policy without needing Kubernetes permissions.

## 9. Normalizing Headers and Identity Through Proxies

A gateway can forward headers so downstream logs or policy engines know the authenticated user. However, identity headers are trustworthy only when the gateway strips client-sent values and writes values derived from authentication results.

Examples of commonly used headers:

| Header | Usage | Rule |
|---|---|---|
| `X-Authenticated-User` | Verified user ID | Gateway must overwrite client-supplied values |
| `X-Authenticated-Groups` | Verified groups/roles | Never take directly from browser-sent headers |
| `X-Forwarded-Proto` | External scheme | Trusted proxy sets `https` after TLS termination |
| `X-Forwarded-Host` | Public host | Proxy overwrites based on the received, validated host |
| `X-Forwarded-For` | Client/proxy IP chain | Configure trusted proxy hops to prevent spoofing |

Do not forward bearer tokens to Jaeger Query if Query does not need them. Do not log tokens/cookies in access logs. If tenant context exists, derive the tenant only from trusted identity or policy; never trust arbitrary client-sent `X-Tenant-ID` headers.

Important: forwarding `X-Authenticated-User` to Query does not create authorization by itself. If Jaeger does not enforce policy based on that header, the header is useful only for audit/logging. Authorization must be performed at the gateway or a genuine policy enforcement point.

## 10. TLS Between the Gateway and Jaeger Query

TLS termination at the gateway protects the client → gateway segment. If the gateway calls Query over HTTP, the gateway → Query segment remains plaintext inside the internal network. Acceptability depends on the trust boundary and infrastructure.

Options:

- **Internal HTTP within the cluster:** consider only when the network is isolated, no untrusted workloads sit on the path, and policies are verified.
- **Upstream TLS:** the gateway verifies Query's certificate; requires trusted CA and accurate hostname/SAN.
- **Upstream mTLS:** both the gateway and Query authenticate each other's certificates; suited for strong workload identity requirements.
- **Service mesh mTLS:** the mesh can encrypt and authenticate workload traffic; ensure mesh policies do not open alternate access paths.

Never disable certificate verification to avoid handshake errors. If using a service mesh, verify clearly whether traffic from the ingress gateway to Query is encrypted and whether mesh policies prevent other workloads from calling Query directly.

## 11. Protecting All UI and Query API Routes

Jaeger UI calls multiple endpoints. The gateway must enforce auth on at least:

- UI pages and deep-link routes `/trace/<trace-id>`.
- Query APIs under `/api/*`, including trace search and metadata.
- Static assets if policy requires the entire UI to be authenticated.
- Additional endpoints exposed by the Jaeger release/deployment.

Do not protect only `/` and leave `/api/*` public. Nor should you create a separate Ingress for `/api` lacking auth annotations. When multiple Ingress objects share the same hostname, controllers may merge routes under specific rules; always inspect the final rendered configuration, not only individual YAML files.

Health/metrics endpoints may need internal scraping. If they must be opened, restrict their access sources separately and do not inadvertently expose them under the UI's public policy. Do not assume endpoints without an HTML interface contain no sensitive information.

## 12. Rate Limiting, Auditing, and Protecting Storage

The gateway should enforce per-user/service-identity rate limits, concurrency limits, and timeouts for resource-intensive queries. This reduces the risk of a single client issuing overly broad time-range queries that impact other users.

Minimal audit logging should capture:

- Authenticated identity or service principal.
- Timestamp, request ID, route, and HTTP status.
- Access origin per the trusted proxy chain.
- Applied policy/role if provided by the gateway.
- Denial reason at a level that does not expose tokens or trace payloads.

Do not write bearer tokens, cookies, passwords, or full span attributes into gateway logs. Jaeger storage also needs separate credentials: the gateway should not hold database credentials, and Query should have only the permissions needed to read data. Separating networks and secrets among gateway, Query, and storage reduces blast radius if one component is compromised.

## 13. Negative-Path Testing to Prove No Bypass Exists

Testing only that the UI opens via the gateway is insufficient. You must prove alternative access paths are denied.

| Test Case | Expected Result |
|---|---|
| Access public hostname without session/token | Gateway returns 401 or redirects to login |
| Access with valid token lacking role | Gateway returns 403 |
| Access public hostname with authorization | UI and API work |
| Call Query ClusterIP from an unauthorized app Pod | NetworkPolicy/CNI denies |
| Call Query Pod IP directly from an unauthorized Pod | NetworkPolicy/CNI denies |
| Access Query NodePort/LoadBalancer | No direct public listener/path exists |
| Call `/api/*` route unauthenticated | Blocked by gateway just like UI routes |
| Call via a second Ingress/Gateway | Does not exist or enforces the same auth policy |
| Regular user tries `kubectl port-forward` | Kubernetes RBAC denies |
| Access with spoofed `X-Authenticated-User` header | Gateway ignores or overwrites client-supplied header |

Execute network tests from controlled Pods/namespaces and in staging first. Do not run destructive operations or modify production firewalls to verify.

## 14. Step-by-Step Deployment Procedure

1. Identify all Query and UI listeners exposed in the Jaeger v2 deployment.
2. Create the Query Service as `ClusterIP`; remove unnecessary `NodePort`/`LoadBalancer`/`hostPort`.
3. Deploy the gateway/Ingress with TLS and OIDC or bearer token validation.
4. Protect all UI, `/trace/*`, `/api/*`, and related routes.
5. Configure user/team/tenant authorization at an appropriate policy enforcement point.
6. Normalize forwarded/identity headers; strip client-sent identity headers.
7. Apply NetworkPolicy allowing only the gateway and approved operational sources to reach Query.
8. Restrict Kubernetes RBAC for `port-forward`, `exec`, and Pod creation in the `observability` namespace.
9. Verify no alternative Ingress, LoadBalancer, NodePort, or mesh route remains.
10. Verify upstream TLS/mTLS and Query's storage read permissions.
11. Enable rate limiting, audit logging, and request IDs.
12. Run both positive tests and negative bypass tests before publishing the endpoint.

## 15. Troubleshooting

| Symptom | Probable Cause | Investigation Path |
|---|---|---|
| Gateway requires login, yet Query is still directly reachable | Query Service or Pod has another network path | Check Service type, NodePort/LB, NetworkPolicy, hostPort, and other Ingresses |
| Gateway continuously returns 401 | Bad cookie/token, auth subrequest unreachable, or issuer/audience mismatch | Check auth service logs, token claims, clock, and cookie domain |
| User logs in successfully but cannot view traces | Authentication succeeded, yet authorization policy lacks role/scope | Check user/group/tenant mapping and policy enforcement |
| UI loads, yet `/api/*` returns 401/404 | API route lacks same auth or wrong rewrite | Check Ingress locations and final controller config |
| NetworkPolicy blocks the ingress controller too | Wrong namespace/pod labels or source IP SNATed | Check labels, CNI flow logs, and actual source address |
| Health probes fail after enabling NetworkPolicy | Probe traffic from node/kubelet blocked by CNI | Verify probe path and add minimal appropriate rule |
| Port-forward still works | User has `pods/portforward` permission or overly broad role | Check Kubernetes RBAC and audit logs |
| User header can be spoofed | Gateway fails to overwrite client header or Query trusts unprotected header | Strip incoming headers, set identity only after auth, and restrict network |
| Another hostname still exposes Query | Legacy DNS/Ingress/Gateway or cloud LB not deleted | List all DNS records, Ingresses, Gateways, Services, and LBs |
| Gateway returns 502/504 | Query not Ready, blocked by network policy, or slow storage | Check EndpointSlice, gateway logs, Query logs, and storage latency |

## 16. Hands-On Lab: Blocking Direct Access Paths to Query

Execute in a staging cluster with Jaeger v2:

1. Deploy Jaeger Query with a `ClusterIP` Service on the verified port.
2. Create an Ingress host `tracing-staging.example.com` and configure TLS.
3. Integrate an auth proxy/OIDC to protect the entire UI and Query API.
4. Confirm unauthenticated users are blocked and authorized users can open test traces.
5. Create a Pod in an application namespace and try calling the Query `ClusterIP`; record the result before applying NetworkPolicy.
6. Apply a NetworkPolicy allowing only the ingress controller namespace/Pod to reach the Query port.
7. Retry from the application Pod and from the gateway Pod; unauthorized sources must be blocked while the gateway still works.
8. Verify the Service has no `NodePort`/`LoadBalancer` and the Pod uses no `hostPort`/`hostNetwork` for Query.
9. Using a Kubernetes user without `pods/portforward` permission, try creating a port-forward; the operation must be denied by RBAC.
10. Try sending a forged `X-Authenticated-User` header; the gateway must overwrite or ignore it.
11. Inspect access logs, audit logs, NetworkPolicy/CNI flow logs, and Query logs to trace the request path.

The result meets requirements when all valid requests go through the gateway, requests lacking credentials/roles are blocked, unauthorized Pods cannot connect directly to Query, and regular users cannot create port-forwards. Document which admin groups retain break-glass access and the corresponding audit mechanism.

## 17. Production Checklist

- [ ] Query service is `ClusterIP` only or an equivalently controlled private endpoint.
- [ ] No unintended `NodePort`, public `LoadBalancer`, `externalIP`, or `hostPort`.
- [ ] All UI, trace routes, and Query APIs pass through an authenticated gateway.
- [ ] Authentication verifies users/services via OIDC, tokens, or mTLS.
- [ ] Authorization checks actual roles/scopes/tenants, not merely login status.
- [ ] Gateway strips/overwrites client-sent identity headers.
- [ ] Jaeger Query is not assumed to enforce RBAC natively unless that mechanism is configured.
- [ ] NetworkPolicy/CNI allows only the gateway and approved operational sources to reach Query.
- [ ] Actual traffic path has been verified when the ingress controller uses `hostNetwork` or SNAT.
- [ ] Kubernetes RBAC restricts `port-forward`, `exec`, `attach`, and Pod creation.
- [ ] All other Ingresses/Gateways/mesh routes have been audited.
- [ ] TLS is verified on client-gateway and gateway-Query legs per trust boundary.
- [ ] Storage credentials are separated from gateway credentials.
- [ ] Rate limiting, timeouts, audit logging, and request IDs are enabled.
- [ ] Positive and negative tests exist for ClusterIP, Pod IP, NodePort, API paths, and port-forward.
- [ ] Procedures exist for break-glass, auditing, and permission revocation.

A reverse proxy or API gateway creates a security boundary only when every access path to Jaeger Query passes through it. Combine authentication and authorization at the gateway with a private Query Service, NetworkPolicy, firewalls, and Kubernetes RBAC to prevent direct access or unauthorized port-forwarding. Protect both the UI and `/api/*`, normalize identity headers, and verify bypass paths with negative tests. This allows operations teams to share trace querying capabilities according to approved identities and scopes without inadvertently turning an internal endpoint into a bypass.

## References

- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Kubernetes - NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes - RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [NGINX - Authentication based on subrequest result](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
- [ingress-nginx - External authentication](https://kubernetes.github.io/ingress-nginx/examples/auth/oauth-external-auth/)
- [OWASP - Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

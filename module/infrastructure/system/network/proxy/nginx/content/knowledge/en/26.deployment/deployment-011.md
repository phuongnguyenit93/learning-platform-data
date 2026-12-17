# Boundaries Between Self-Managed Nginx and Nginx in an Ingress Controller

Nginx can run as an operator-configured web server/reverse proxy on VMs, bare metal, or standalone containers. In Kubernetes, Nginx can also serve as the data plane of an **Ingress Controller**: the controller watches Kubernetes resources, translates declarative configuration into proxy rules, and routes traffic to cluster Services.

Both deployment modes share the underlying Nginx engine yet carry different administrative boundaries. With self-managed Nginx, operations directly owns config files, virtual hosts, upstreams, certificates, reloads, and processes. With Nginx in an Ingress Controller, the platform team manages the controller and shared policies; application teams declare routes using Ingress or controller-supported extension APIs. The controller translates those declarations into data-plane configuration.

This lesson belongs to the **Deployment** chapter of the `NETWORK_PROXY_NGINX` module. It focuses on the boundary between direct Nginx configuration and Nginx generated/controlled by a Kubernetes Ingress Controller. You will learn which component owns routing, TLS, upstreams, security, and operations; when to pick each model; and how to plan deployments or migrations without creating two competing sources of configuration.

After this lesson, you will be able to:

- Distinguish standalone Nginx, the Kubernetes Ingress API, and an Ingress Controller.
- Describe the data plane and control plane across both models.
- Identify who owns virtual hosts, locations, upstreams, certificates, and policies.
- Map Ingress hosts/paths to Kubernetes Services and endpoints.
- Distinguish TLS termination at load balancers, Ingress Controllers, and backends.
- Understand limitations of annotations, ConfigMaps, CRDs, and snippet directives.
- Design security, observability, scaling, and controller upgrades.
- Select the right model and build a deployment or migration checklist.

## 1. Three Concepts Not to Confuse

### 1.1. Self-Managed (Standalone) Nginx

Standalone Nginx is an Nginx process running directly on a host or inside a container managed by operations. Operators control:
- `nginx.conf` and `include` files.
- `http`, `server`, `location`, `upstream`, and directives.
- Certificates/keys, TLS policies, and renewal schedules.
- DNS or service discovery for backends.
- Validation, reload, restart, and rollback workflows.
- Logs, metrics, resource limits, and version upgrades.

Nginx can run on VMs, bare metal, Docker, or a standalone Pod. Running inside a container does not turn Nginx into an Ingress Controller; the distinction is who controls configuration and how configuration updates happen.

### 1.2. The Ingress API Is Kubernetes's Declarative Contract

`Ingress` is a Kubernetes API object describing how external HTTP/HTTPS traffic routes to in-cluster Services. It declares hosts, paths, backends, and TLS references pointing to Secrets.

An Ingress object **does not proxy traffic itself**. It is purely declarative data. An Ingress Controller watching that resource is required to perform actual routing.

The Ingress API focuses on HTTP/HTTPS. TCP/UDP proxying, advanced policies, or Nginx-specific features may require additional controller configuration, CRDs, or separate APIs.

### 1.3. An Ingress Controller Combines Control Plane and Data Plane

An Ingress Controller runs inside Kubernetes and watches relevant resources, typically including:
- `Ingress` and `IngressClass`.
- `Service` and `EndpointSlice`.
- `Secret` containing TLS certificates.
- `ConfigMap` and controller configuration resources.
- CRDs or Gateway API resources if supported by the implementation.

The controller validates resources, enforces policies, and updates proxy configuration. In an Nginx Ingress model, Nginx is the data plane accepting requests and forwarding to backend endpoints; the controller is the control plane watching Kubernetes and reconciling config.

Some implementations generate Nginx config files and reload when needed; others dynamically update portions of state. Details vary by product and version.

### 1.4. Distinguish Different Nginx Ingress Products

Similar names do not imply the same controller:
- Community **Ingress NGINX Controller** is the Kubernetes community project.
- **NGINX Ingress Controller** developed by NGINX/F5 is a separate product/implementation.

The two implementations can differ in annotations, ConfigMaps, CRDs, installation methods, features, versions, and support lifecycles. Never copy manifests or annotations from one implementation to the other without checking documentation for the exact running product and version.

When internal docs mention "Nginx Ingress," specify the exact implementation, image, version, and `IngressClass` so operators know which controller handles the resources.

## 2. Architecture and Request Flow

### 2.1. Standalone Nginx

~~~text
                 Control / configuration
                 -----------------------
                 Git / config management
                           |
                           v
                    nginx.conf + includes
                           |
                      nginx -t / reload
                           |
Client                       v
  |                    +-----------+
  +------------------->|   Nginx   |
                       | HTTP data |
                       |   plane   |
                       +-----------+
                              |
                    +---------+---------+
                    |                   |
                    v                   v
               app:8080             api:9000
~~~

In this model, Nginx receives traffic directly from load balancers or clients. Server/location configs map URLs to static files or upstreams. The team owning Nginx updates configs and keeps backend discovery accurate.

### 2.2. Nginx Ingress Controller in Kubernetes

~~~text
                  Kubernetes control plane
        Ingress / IngressClass / Service / Secret
                           |
                           v
                 +--------------------+
                 | Nginx Ingress      |
                 | Controller         |
                 | watch + reconcile  |
                 +--------------------+
                           |
                    render/apply config
                           |
                           v
Internet --> Cloud LB --> Controller Service
                           |
                           v
                    +--------------+
                    | Nginx data   |
                    | plane pods   |
                    +--------------+
                           |
                     Service / EndpointSlice
                           |
                    +------+------+
                    |             |
                    v             v
                 app pod       api pod
~~~

The control flow and data flow are distinct paths:
- **Control plane:** controller watches API objects, validates references, detects changes, and updates configuration.
- **Data plane:** Nginx receives live requests, picks routes, and proxies to backend endpoints.

When an Ingress changes, the controller reconciles desired state. Users must not edit generated config files inside the Pod to make persistent route changes; any manual edit will be overwritten on the next reconcile.

### 2.3. Roles of Kubernetes Components

| Component | Responsibility |
|---|---|
| `Ingress` | Declares host, path, backend, and TLS references |
| `IngressClass` | Designates the controller implementation handling the Ingress |
| `Ingress Controller` | Watches API, validates, and translates declarations into proxy config |
| Controller `Service` | Exposes an entry point to controller Pods |
| Backend `Service` | Provides stable name/port abstraction for workloads |
| `EndpointSlice` | Lists ready Pod endpoints backing a Service |
| TLS `Secret` | Stores certificates and private keys referenced by Ingress |
| `ConfigMap`/CRD | Supplies controller-wide config or extended features, per implementation |

`Service` is the stable abstraction for backends. Never hardcode Pod IPs into Ingress configurations; Pod IPs change whenever workloads reschedule or roll out.

### 2.4. Ingress Is Not Synonymous with Load Balancer

A cloud `LoadBalancer` Service typically provides an external endpoint reaching controller Pods. The Ingress Controller then routes HTTP by host/path to backend Services. Both layers coexist:

1. An external load balancer distributes traffic across controller replicas.
2. The Nginx Ingress Controller selects virtual hosts/paths.
3. Kubernetes `Service`/`EndpointSlice` supplies backend endpoints.

Depending on the cloud, traffic may traverse NodePort, node networking, or direct-to-pod datapaths. Identify the exact topology before configuring source IPs, health checks, and firewalls.

## 3. Configuration Ownership Boundaries

### 3.1. Configuration Sources in Standalone Mode

Nginx operations teams normally manage:
- `server_name` per virtual host.
- `location` blocks and matching order.
- `upstream` pools and load balancing algorithms.
- `proxy_pass`, forwarded headers, and timeouts.
- TLS certificates/keys and protocol/cipher policies.
- Cache, WebSocket, gRPC, access control, and rate/concurrency limits.
- Access/error logs, metrics endpoints, and system services.
- Config files via Git, packages, or configuration management.

Changes typically follow: edit file → check `nginx -t` → review → reload → verify endpoints → roll back on error.

### 3.2. Configuration Sources in Ingress Controller Mode

Distinguish two ownership scopes:

| Scope | Typical Owner | How Configured |
|---|---|---|
| Controller deployment, image/version, RBAC, replicas, resource requests/limits | Platform/cluster team | Helm/manifests/GitOps |
| `IngressClass` and controller-wide settings | Platform/cluster team | `IngressClass`, `ConfigMap`, or CRD |
| Host/path routes for applications | Application teams per policy | `Ingress` or Gateway API |
| Backend endpoints | Kubernetes/service owners | `Deployment`, `Service`, `EndpointSlice` |
| TLS Secrets and certificate issuance | Security/platform or app teams per policy | `Secret`, `cert-manager`, or PKI |
| Shared policies: allowlists, auth, rate limits, logging | Platform/security | Controller config, policy CRDs, or gateway policies |
| Nginx-specific features | Platform/app teams per RBAC | Supported annotations, CRDs, or custom templates |

Exact boundaries must be codified as cluster conventions. If every team can edit controller ConfigMaps or inject arbitrary directives, governance boundaries collapse.

### 3.3. Never Edit Generated Configuration Directly

Inside an Ingress Controller Pod, `nginx.conf` is normally generated output managed by the controller. Editing it directly:
- Does not persist across restarts or reconciliations.
- Is hard to review and audit.
- Desynchronizes from the Kubernetes API.
- Gets overwritten when any Ingress or Service updates.
- Causes live state to drift from declarative state in Git.

Modify Ingresses, annotations, ConfigMaps, CRDs, or templates through mechanisms supported by your implementation. When custom directives are needed, check docs/versions and security policy before enabling snippets.

### 3.4. Avoid Competing Sources of Configuration

Never let standalone Nginx and an Ingress Controller independently claim the same hostname/path without an explicit layered architecture. If both handle traffic for the same domain, clearly define:
- Where DNS points.
- Where TLS terminates.
- Which component owns the route.
- Which component enforces security/rate policies.
- Whether backends are reached over private networks or public endpoints.
- How logs and traces correlate.

Multi-proxy topologies are valid when each layer has a clear role—such as edge Nginx handling WAF/TLS termination before forwarding to an internal Ingress Controller. In that setup, account for hop headers, timeouts, health checks, and trusted client IP hops.

## 4. Routing: From server/location to Ingress host/path

### 4.1. Concept Mapping

| Standalone Nginx | Kubernetes Ingress |
|---|---|
| `server_name` | `spec.rules[].host` |
| `location` | `spec.rules[].http.paths[]` |
| `proxy_pass` to upstream | Backend referencing `Service` and `port` |
| Included config files | `Ingress`/`ConfigMap`/annotations/CRDs by scope |
| Upstream server list | `Service` and `EndpointSlice` |
| Default server/location | Default backend or controller default handling |

Ingress expresses routing intent at the host/path level. The controller generates corresponding Nginx config; Ingress authors do not directly control every detail of `location` matching.

### 4.2. Standard networking.k8s.io/v1 Ingress Example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: catalog
  namespace: shop
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-example-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: catalog-api
                port:
                  number: 8080
          - path: /
            pathType: Prefix
            backend:
              service:
                name: catalog-web
                port:
                  number: 80
~~~

In this example:
- `IngressClass` `nginx` must exist and be managed by the target controller.
- Host is `shop.example.test`.
- `/api` routes to Service `catalog-api` on Service port `8080`.
- Remaining paths matching prefix `/` route to Service `catalog-web` on port `80`.
- TLS uses Secret `shop-example-tls` in the same `shop` namespace.

The port inside Ingress is the **Service port**, not necessarily the Pod's `containerPort`/`targetPort`. The Service maps it to the backend container port.

### 4.3. pathType Rules

The standard Ingress API defines three path types:
- `Exact`: exact case-sensitive match of the URL path.
- `Prefix`: case-sensitive match split by path elements (`/`). For example, `/api` matches `/api` and `/api/v1`, but not `/apix`.
- `ImplementationSpecific`: matching behavior determined by the controller.

Do not treat `Prefix` as an arbitrary regex prefix. If regexes, rewrites, or advanced conditions are needed, verify support and syntax for your exact controller. Annotations for regexes/rewrites in one implementation do not automatically work in another.

When multiple paths match a request, Ingress prioritizes the longest matching path. On a tie in length, `Exact` takes precedence over `Prefix`. Test overlapping routes to ensure behavior matches application intent.

### 4.4. Hosts, Paths, and Default Backends

Host rules let multiple applications share one IP/LoadBalancer:
- `shop.example.test` can serve the storefront and API.
- `admin.example.test` can route to an admin app.
- `/images` can route to a media service.

If a request matches no host/path, the controller routes to a default backend or returns a default response. Behavior and configuration of the default backend depend on implementation. Test requests with unknown `Host` headers, missing paths, and unexpected HTTP/HTTPS schemes.

### 4.5. The Ingress API Does Not Replace Every location Directive

Standard Ingress cannot directly express all Nginx directives such as:
- `try_files`, `alias`, `root`, or internal named locations.
- `map`, `geo`, `if`, `limit_except`.
- Cache zones, cache keys, and cache bypass rules.
- Arbitrary rewrite/return/header logic.
- TCP/UDP or `stream` configurations.

Some controllers provide annotations, ConfigMaps, CRDs, or snippets to extend capabilities. Distinguish standard Kubernetes API fields from controller-specific extensions. When routing requirements outgrow Ingress, consider Gateway API (if supported), controller CRDs, or standalone Nginx for that workload.

### 4.6. IngressClass and Controller Ownership

Inspect `IngressClass` to confirm which controller handles resources:

~~~bash
kubectl get ingressclass
kubectl get ingressclass nginx -o yaml
kubectl get ingress -A
~~~

`spec.controller` on `IngressClass` identifies the controller implementation. `ingressClassName` on an Ingress references the class name, not the Nginx binary or Service name. When multiple controllers run in a cluster, specify classes explicitly so multiple controllers do not claim the same Ingress accidentally.

### 4.7. Gateway API in the Longer-Term Picture

The Ingress API is stable yet considered feature-frozen; Gateway API introduces a role-oriented model with richer route types. Gateway API does nothing unless a supporting Gateway controller is installed.

For new designs needing diverse route types, listener/route separation of duties, traffic splitting, or explicit policies, evaluate Gateway API and implementation support. Do not migrate solely for the newer API name; verify feature parity, operations, security, and rollback readiness.

## 5. TLS Termination and Certificate Ownership

### 5.1. TLS in Standalone Nginx

In standalone mode, server blocks reference certificates and private keys directly:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://shop_backend;
    }
}
~~~

Nginx operations owns:
- Issuing and renewing certificates.
- Protecting private keys and file permissions.
- Reloading Nginx after certificate updates.
- Tracking expiry, chains, and hostnames/SANs.
- Enforcing TLS protocols/ciphers per security policy.
- Deciding whether TLS continues from Nginx to backends.

Never commit private keys into repositories or images. Use secret managers/PKI and secure distribution channels.

### 5.2. TLS in an Ingress Controller

In Ingress, hosts and Secrets are referenced under `spec`:

~~~yaml
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-example-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web
                port:
                  number: 80
~~~

TLS Secrets normally have type `kubernetes.io/tls` with keys `tls.crt` and `tls.key`. The Secret must reside in the same namespace as the referencing Ingress. The controller needs RBAC permission to read the Secret and must support this TLS format.

Certificate rotation updates the Secret; the controller watches changes and applies them per implementation. With `cert-manager`, `Certificate` resources manage lifecycles and update Secrets automatically. Check controller logs/events to confirm the new certificate loaded.

### 5.3. Determining Where TLS Terminates

Three common topologies:

| Topology | TLS Flow | Operational Considerations |
|---|---|---|
| TLS terminated at external LB | Client HTTPS → LB; LB → Nginx/Ingress may be HTTP or HTTPS | LB owns public certs; secure the LB-to-proxy hop |
| TLS terminated at Nginx/Ingress | Client HTTPS → Nginx; Nginx → backend HTTP/HTTPS | Nginx/controller owns public certs; evaluate internal TLS |
| TLS passthrough | Client TLS passes through proxy to backend; proxy routes by TCP/SNI | Proxy cannot decrypt HTTP; support depends on controller and mode |

If an external LB terminates TLS and forwards HTTP to Ingress, the controller never sees the client's original TLS session. Forwarded proto/host headers must be set by the trusted proxy and parsed consistently by backends.

### 5.4. Limitations of TLS Passthrough

TLS passthrough typically inspects SNI at the TCP layer to forward connections to backends. Because the proxy does not decrypt HTTP:
- You cannot route by URL path.
- You cannot inspect HTTP headers or apply Layer 7 policies.
- You cannot use HTTP caching or proxy-layer rewrites.
- You cannot write full HTTP access logs from encrypted payloads.

Enable passthrough only when backends must own TLS sessions or end-to-end TLS is strictly required. Syntax and support for passthrough are controller-specific, not standard Ingress API fields.

### 5.5. TLS from Nginx to Backends

Client-edge TLS and edge-backend TLS are separate connections. If Nginx proxies to HTTPS backends, configure upstream certificate verification, server name/SNI, and trusted CAs per security policy. Never disable upstream TLS verification in production simply to bypass certificate errors.

In Ingress Controllers, enabling HTTPS upstreams or selecting backend protocols normally requires controller-specific annotations, policies, or CRDs. Consult docs for your exact controller/version and confirm the backend Service port actually serves TLS.

### 5.6. Secret Boundaries and Access Control

In Kubernetes:
- Secrets are namespaced, and Ingresses normally reference Secrets within their own namespace.
- RBAC controls who can read, create, or replace Secrets.
- The controller needs read access to the Secrets it manages.
- Permissions to edit Ingresses can indirectly hijack hostname traffic; restrict those permissions too.
- Never place private keys into annotations or plaintext ConfigMaps.

Design namespaces, RBAC, and certificate issuance together. Weak namespace isolation can leak certificates or let teams hijack routes outside their domain.

## 6. Backend Discovery and Load Balancing

### 6.1. Upstreams in Standalone Nginx

In standalone mode, operators declare upstream servers directly or integrate a discovery tool:

~~~nginx
upstream catalog_backend {
    least_conn;
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_pass http://catalog_backend;
    }
}
~~~

Standalone Nginx learns backend addresses via static config, DNS, or external discovery. When backend addresses change, ensure Nginx receives updates properly: re-rendered config, dynamic `resolver`, or controlled reloads. Do not assume every hostname in an upstream continuously re-resolves on its own.

`max_fails` and `fail_timeout` here are passive failure handling; they are not active periodic probes. Active health check capabilities depend on version/edition/modules.

### 6.2. Backends in an Ingress Controller

In Kubernetes, Ingresses reference Services rather than lists of Pod IPs. The controller watches `Service`/`EndpointSlice` and updates backend endpoints dynamically as cluster state changes.

Conceptual flow:

~~~text
Ingress path
    |
    v
Service shop/catalog-api:8080
    |
    v
EndpointSlice
    |
    +------ Pod 10.244.1.8:8080 (Ready)
    |
    +------ Pod 10.244.2.4:8080 (Ready)
    |
    +------ Pod 10.244.3.9:8080 (Ready)
~~~

When Pods roll out or reschedule, `EndpointSlice` updates. The controller reconciles the backend list automatically; applications never edit Nginx configs per Pod IP.

### 6.3. Service Port, targetPort, and Readiness

Service `port` is what Ingress backends reference. `targetPort` maps to the container/Pod port. For instance, Service port 8080 can map to container port 3000.

Endpoints should receive traffic only when Pods pass Kubernetes readiness and controller conditions. Misconfigured readiness probes can leave broken Pods in rotation or pull healthy Pods from endpoints.

Diagnostic sequence:

~~~bash
kubectl -n shop get service catalog-api -o yaml
kubectl -n shop get endpointslice -l kubernetes.io/service-name=catalog-api
kubectl -n shop get pods -o wide
kubectl -n shop describe pod <pod-name>
~~~

Never work around upstream errors by hardcoding Pod IPs into Nginx Ingress. Fix Service selectors, port mappings, readiness probes, or network policies at the proper layer.

### 6.4. Load Balancing Algorithms and Session Affinity

Standalone Nginx configures algorithms such as default round robin, `least_conn`, `ip_hash`, or consistent hashing by key. An Ingress Controller may support its own subset of algorithms and session affinity via annotations/CRDs; names and semantics may differ from raw Nginx directives.

Never assume an Ingress Controller uses the exact same algorithm as a standalone `upstream` block. Inspect generated config or controller documentation to confirm.

Sticky sessions help stateful apps yet hurt load distribution and break during Pod replacements. Prefer shared session stores or stateless apps when possible; if affinity is required, define cookie/key names, TTLs, fallbacks, and behavior when an endpoint vanishes.

### 6.5. Health Checks and Unready Endpoints

Kubernetes readiness, controller endpoint discovery, and external LB health checks operate at different layers:
- Readiness determines whether a Pod should receive traffic from a Service.
- The controller updates backend lists from `Service`/`EndpointSlice`.
- External LB health checks determine whether controller nodes/pods can receive edge traffic.
- Liveness probes determine whether containers need restarting; never use liveness in place of readiness.

Avoid overly sensitive liveness probes that restart controller Pods under normal Nginx load bursts. Ensure health endpoints do not route through the proxied path in a self-referential loop.

## 7. HTTP Features and Controller-Specific Extensions

### 7.1. Standalone Nginx Has Direct Directive Control

In standalone mode, operations directly configures:
- Rewrites, redirects, `try_files`, static `root`, and `alias`.
- Forwarded headers, request IDs, and timeouts.
- WebSocket upgrades, gRPC proxying, and HTTP/2.
- Cache zones, keys, bypasses, and stale responses.
- `limit_req`, `limit_conn`, `allow`/`deny`, and authentication.
- Access/error logs, custom formats, and `map`/`geo`.
- TLS, mTLS, and upstream TLS verification.

Each directive has specific valid contexts and semantics. Direct configuration offers high expressiveness yet demands strict review, testing, and change control.

### 7.2. Ingress Annotations and ConfigMaps

Ingress Controllers typically expose:
- **Annotations** on Ingress objects to tune routes or route behavior.
- **ConfigMaps** for global/controller-wide defaults.
- **CRDs** for structured policies or extended features.
- **Custom templates/snippets** when enabled by the implementation.

Annotations are controller-specific APIs, not standard Kubernetes Ingress fields. The same annotation key can be ignored by another controller or change semantics across versions. Check docs and release notes before deploying.

ConfigMaps usually affect many routes or the entire controller. A global timeout, header, logging, or TLS policy change carries a large blast radius; review carefully, test in staging, and roll out safely.

### 7.3. Rewrites and Path Transformations

Standard Ingress selects backends by host/path without defining a general rewrite language like Nginx. If backends expect altered paths, controllers offer rewrite annotations or CRDs.

Example requirement:
- Client calls `/api/v1/items`.
- Backend expects `/v1/items` or `/items`.

Explicitly verify the URI sent upstream after rewriting, including slashes, query strings, and redirects. Test exact matches, similar prefixes, URL encoding, and trailing slashes. Never assume `Prefix` automatically strips the prefix from URIs.

### 7.4. WebSocket and gRPC

WebSockets need HTTP Upgrade and long-lived connections; gRPC typically requires HTTP/2 and compatible proxy protocols. Standalone Nginx configures these via direct directives; Ingress Controllers require implementation/version support, often via annotations or backend protocol settings.

Verify:
- HTTP/1.1 `Upgrade`/`Connection` for WebSockets.
- HTTP/2 and TLS/ALPN along the gRPC topology.
- Timeouts matching long-lived streams.
- Readiness/termination handling during rollouts.
- Buffering and streaming behavior.
- Metrics/logs tracking long sessions and upstream errors.

Never apply one short timeout meant for sub-second APIs to long-lived WebSocket/gRPC streams.

### 7.5. Caching, Rate Limiting, Access Control, and Authentication

Features like caching, rate limiting, allowlists, external auth, and header policies vary widely across controllers:
- Standard Ingress API lacks full definitions for these policies.
- Annotations/CRDs differ between controllers.
- Some policies apply controller-wide; others per Ingress/route.
- Nginx-level policies do not replace backend authorization.
- Caching must account for cookies, `Authorization`, cache keys, and response headers.
- Rate limiting requires reliable client keys and accurate proxy IP extraction.

Place policies in the owning layer. Edge authentication stops unauthenticated calls early, yet backends must still enforce authorization per user, tenant, and resource.

### 7.6. Snippets and Arbitrary Nginx Directives

Snippets inject raw Nginx directives into generated configuration. This is powerful because it can alter routing, headers, access controls, or break the entire config. In multi-tenant clusters, letting any namespace user inject snippets can escalate privileges beyond their own routes.

Enable snippets only after evaluating threat models, RBAC, reviews, and controller versions. Prefer strongly typed annotations/CRDs. Never treat snippets as harmless extensions; they can impact unrelated virtual hosts sharing the controller.

## 8. Network Paths, Source IP, and Forwarded Headers

### 8.1. Map Every Hop

A common path:

~~~text
Client
  |
  v
CDN / External Load Balancer
  |
  v
Kubernetes LoadBalancer Service
  |
  v
NodePort / node network / direct-to-pod (varies by environment)
  |
  v
Nginx Ingress Controller pod
  |
  v
ClusterIP Service / EndpointSlice
  |
  v
Application Pod
~~~

Every hop can terminate or forward TLS, alter source addresses, and append forwarded headers. Diagram your live topology instead of assuming traffic jumps straight from the Internet to controller Pods.

### 8.2. Client IP and externalTrafficPolicy

A Kubernetes Service with `externalTrafficPolicy: Cluster` may route across nodes and SNAT client source IPs depending on datapath. `externalTrafficPolicy: Local` preserves client source IP on nodes hosting local endpoints, yet can cause uneven distribution or drop nodes lacking local endpoints.

Actual behavior depends on cloud load balancers, `kube-proxy`/CNI, and topology. Verify observed source IPs at each hop and consult platform documentation before changing policies.

### 8.3. X-Forwarded-For and Trusted Proxies

Standalone Nginx uses the Real IP module (`set_real_ip_from`) to trust headers only from verified proxy CIDRs. Ingress Controllers provide dedicated settings for trusted proxies, forwarded headers, or PROXY protocol.

Never trust `X-Forwarded-For`, `X-Forwarded-Proto`, or PROXY protocol from arbitrary sources. If clients can bypass the front LB and hit the controller directly with forged headers, they can spoof IPs/schemes, evade rate limits, or corrupt audit logs.

Align:
- Trusted CDN/LB CIDRs.
- Firewalls/NetworkPolicies blocking direct controller bypasses.
- How LBs overwrite vs. append forwarded headers.
- Real IP/trusted proxy settings on Nginx/Ingress.
- Headers backends rely on for absolute URLs, redirects, and secure cookies.

### 8.4. NetworkPolicy and Backend Exposure

The Ingress Controller needs connectivity to backend Services, and potentially the Kubernetes API, DNS, metrics, and certificate providers. NetworkPolicies should permit only required flows.

Backend Services normally need no public LoadBalancer when exposed exclusively via Ingress. Avoid leaving secondary public backend endpoints open unnecessarily, which lets traffic bypass edge policies.

## 9. Security and Multi-Tenant Boundaries

### 9.1. Route Creation Privileges Are Traffic Control Privileges

A user permitted to create Ingresses can instruct the controller to claim a hostname and route traffic to a Service. Thus, Ingress write permissions are more than app metadata edits. Clusters need policies governing:
- Which namespaces may use which `IngressClass`.
- Which hostnames each team owns.
- Whether wildcard hosts are allowed.
- Which backend Services may be referenced.
- Which annotations are permitted.
- Who can create or replace TLS Secrets.
- Who can modify ConfigMaps and controller deployments.

Combine RBAC with admission policies to restrict hosts, classes, and annotations. RBAC controls who acts on resources; admission policies validate resource contents before persistence.

### 9.2. Separate Controllers by Trust Boundary When Needed

A single controller shared across namespaces lowers overhead yet creates a shared blast radius:
- Controller-wide changes impact many apps.
- A broken config can disrupt multiple routes.
- Unsafe annotations/snippets can affect neighboring virtual hosts if allowed.
- One tenant's traffic spike can exhaust shared controller connections/CPU.

Across distinct trust boundaries, consider separate `IngressClass`/controller deployments, each with dedicated Services, RBAC, resource limits, and policies. Splitting controllers increases overhead while isolating privileges and outages.

### 9.3. Protect Controller Endpoints

Controller Pods may expose metrics, health endpoints, admission webhooks, or status pages. Expose only what is needed:
- Metrics reachable solely from monitoring networks.
- Health endpoints serving only load balancers/probes.
- Admission webhooks reachable solely by the API server per configuration.
- Dashboards or debug endpoints never exposed to the public Internet.
- Controller Services exposing only necessary ports.

Verify Service types, ports, firewalls, NetworkPolicies, and ingress paths. Never assume an internal endpoint is unreachable merely because it sits in a system namespace.

### 9.4. Headers, Authentication, and Authorization

Forwarded headers dictate the scheme, client IP, and host backends observe. Trust headers solely from verified proxies. Even when edge authentication runs, backends must still enforce authorization per user, tenant, and resource.

Never treat the mere fact a request passed through Ingress as proof of user authorization. Ingress policies decide whether traffic enters; backends decide what authenticated users may do to each object.

### 9.5. Request Limits and Resource Protection

Standalone Nginx sets body sizes, timeouts, `limit_req`, `limit_conn`, and access rules directly. With Ingress Controllers, use supported features and verify annotation/policy scope. If rate limiting runs locally inside each controller replica, effective cluster-wide limits scale with replica counts.

Tailor limits to workloads:
- Upload endpoints need different body sizes and timeouts than JSON APIs.
- WebSocket/gRPC streams need longer timeouts than short requests.
- Login endpoints need rate limits and brute-force protection.
- Static assets can use different caching and policies than APIs.
- Health endpoints must remain reliable for load balancer checks.

## 10. Availability, Scaling, and Configuration Lifecycle

### 10.1. Scaling Standalone Nginx

In standalone mode, capacity depends on:
- `worker_processes`, `worker_connections`, and file descriptor limits.
- CPU, memory, network bandwidth, and disk.
- Concurrent client and upstream connections.
- Buffering, caching, response sizes, and request durations.
- Backend and dependency capacity.

Multiple standalone Nginx nodes can sit behind an external load balancer. Keep configs and certificates synchronized across all nodes, and tag logs/metrics by instance for comparison.

### 10.2. Scaling an Ingress Controller

Controllers normally run multiple replicas behind a Service/load balancer. For production deployments, evaluate:
- At least two replicas when availability targets require it.
- Topology spread or anti-affinity to avoid placing all replicas on one node.
- Appropriate readiness/liveness probes.
- `PodDisruptionBudget` for voluntary maintenance.
- Resource requests/limits sized to load.
- Rolling updates with safe `maxUnavailable`/`maxSurge`.
- Graceful shutdown allowing active connections time to drain.
- External load balancer health checks.

Two replicas do not guarantee HA if both sit on the same node or behind a single load balancer/zone. Evaluate failure domains across the entire path.

### 10.3. Resource Quotas and Autoscaling

CPU/memory alone do not fully reflect proxy load. Monitor:
- Active connections and request rates.
- p95/p99 latency and 5xx errors.
- File descriptor and worker connection utilization.
- CPU throttling, memory pressure, and OOM/restarts.
- Upstream retries, timeouts, and backend saturation.

CPU-based HPA may react slowly or miss connection-heavy workloads. Pick scaling metrics matching your workload and verify pod startup times, warm-up, and failover load on remaining replicas.

### 10.4. Dynamic Configuration and Reloads

Standalone Nginx validates with `nginx -t` before reloading. On successful reload, the master loads new config and old workers finish active connections while new workers accept new traffic.

Ingress Controllers render config and reload or update state dynamically per implementation. Monitor:
- Whether the controller picked up the new object.
- Whether generated config validated cleanly.
- Whether reload/apply succeeded.
- Whether Pods restarted or lost readiness.
- Whether live routes match desired state.

Never judge by `kubectl apply` success alone that proxies serve the new route. Persisting an object in the API server does not guarantee the controller accepted and applied it.

### 10.5. Global Changes Carry Large Blast Radius

Changing a ConfigMap or controller arguments can affect all Ingresses simultaneously. Safe sequence:
1. Review the diff and estimate impact scope.
2. Check version and schema compatibility.
3. Test in staging or on a canary controller.
4. Monitor config reloads, 5xx errors, latency, and resources.
5. Roll out in batches if architecture permits.
6. Retain previous config and a tested rollback procedure.

## 11. Logging, Metrics, and Troubleshooting

### 11.1. Standalone Nginx

Observability sources typically include:
- Access logs capturing host, route, status, `request_time`, and upstream timings.
- Error logs classifying connect/read/write/SSL/resource errors.
- `stub_status` for active, reading, writing, waiting, and cumulative counters.
- Host metrics for CPU, memory, file descriptors, disk, and network.
- Backend metrics/logs/traces to isolate app errors from proxy errors.

Keep log formats consistent across instances and avoid logging tokens, cookies, session IDs, or sensitive query strings.

### 11.2. Nginx Ingress Controller

Alongside Nginx data-plane logs, monitor:
- Controller logs parsing/validating Ingress, Service, Secret, and annotations.
- Kubernetes Events and Ingress/IngressClass statuses.
- Whether `Service`/`EndpointSlice` has Ready endpoints.
- Controller Pod readiness, restarts, CPU/memory, and rollouts.
- Controller/exporter metrics and external load balancer metrics.
- Certificate expiry/rotation and admission webhook failures.
- Config reload/apply errors or rejected configurations if surfaced by implementation metrics/logs.

Metric names, log fields, and endpoints vary by controller. Never assume community Ingress NGINX and NGINX Ingress Controller share identical metric schemas.

### 11.3. Basic Investigation Commands

~~~bash
kubectl get ingressclass
kubectl -n shop get ingress catalog -o yaml
kubectl -n shop describe ingress catalog
kubectl -n shop get service catalog-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=catalog-api
kubectl -n ingress-system get pods -o wide
kubectl -n ingress-system logs deployment/nginx-ingress-controller --since=15m
kubectl -n ingress-system get events --sort-by=.lastTimestamp
~~~

Adjust namespaces, deployment names, and selectors for your installed controller. Some controllers run as DaemonSets or multiple deployments; target the actual workload.

### 11.4. Symptom-Based Diagnostic Matrix

| Symptom | Layer to Check | First Step |
|---|---|---|
| Ingress has no address | Controller class, Service type, external LB | Check `IngressClass`, controller logs, and Service |
| Host returns default backend/404 | DNS, Host rule, `pathType`, `IngressClass` | Check host/path and verify controller claims class |
| 503 or no endpoints | Service selector, `EndpointSlice`, readiness | Verify Service port and Ready Pods |
| 502 | Backend protocol, reset, connect, invalid response | Check controller error logs and upstream statuses |
| 504 | Backend queue, read timeout, dependencies | Inspect upstream timings and application traces |
| Wrong TLS certificate | DNS/SNI, Secret, cert chain, default certificate | Verify Secret namespace, hostname, and certificate |
| Wrong client IP | LB topology, trusted proxies, SNAT, forwarded headers | Check peer/source IP at each hop and trust lists |
| Route vanishes after deploy | Controller reconcile, invalid annotation/config | Inspect Events, controller logs, and config apply status |
| Only one replica fails | Pod/node/network or config drift | Compare logs, readiness, and traffic per replica |
| Missing metrics | Exporter/endpoint/RBAC/network | Check scrape targets and metric schemas |

### 11.5. What Should Dashboards Include?

A useful dashboard typically shows:
- Request rate, 4xx/5xx ratios, and status breakdowns.
- p50/p95/p99 request duration.
- Upstream connect/header/response timings.
- Upstream retries and timeouts.
- Active connections, accepts/handled, and worker capacity.
- CPU, memory, file descriptors, disk/inodes, and network.
- Controller replicas, readiness, restarts, and config apply/reloads.
- Ready Service endpoints and certificate expiry.

Separate service-level overview dashboards from per-upstream/per-instance deep-dive dashboards. Avoid high-cardinality labels like request IDs, unnormalized URLs with IDs, or client IPs.

## 12. Choosing a Deployment Model

### 12.1. When to Use Standalone Nginx?

Standalone fits best when:
- Systems run on VMs/bare metal or outside Kubernetes.
- You need direct Nginx config, complex directives, or bespoke routing logic.
- One shared edge proxy fronts multiple platforms, both Kubernetes and non-Kubernetes.
- Operations already has mature tooling for config files, certificates, reloads, and monitoring.
- You need an internal reverse proxy or edge layer in front of an Ingress Controller.

Pros: granular control and zero dependency on the Kubernetes API. Cons: operations must manage service discovery, config/certificate distribution, HA, rollouts, and drift across instances.

### 12.2. When to Use an Nginx Ingress Controller?

Ingress Controllers fit best when:
- Workloads already run inside Kubernetes.
- Routes evolve alongside application lifecycles.
- Teams want to declare hosts/paths as Kubernetes resources.
- Backend Pod IPs churn frequently and need `Service`/`EndpointSlice` discovery.
- Platform teams want a shared gateway with centralized RBAC, policies, and observability.

Pros: native Kubernetes integration and automatic backend endpoint updates. Cons: teams must operate the controller, RBAC, `IngressClass`, CRDs/annotations, upgrades, and shared-config blast radius.

### 12.3. Decision Matrix

| Criterion | Standalone Nginx | Nginx Ingress Controller |
|---|---|---|
| Runtime environment | VMs, bare metal, containers, or standalone Pods | Workloads inside Kubernetes |
| Route config source | Nginx files/config management | Ingress/API resources and extensions |
| Backend discovery | DNS, config files, or external discovery | `Service`/`EndpointSlice` |
| Reload/config reconcile | Initiated by operations | Reconciled automatically by controller |
| TLS Secrets | Files/secret managers/PKI | Kubernetes Secrets and controller integration |
| Advanced routing | Direct Nginx directives | Annotations/CRDs/Gateway API per support |
| Multi-tenancy | Separate instances or file/permission isolation | Namespaces, RBAC, admission policies, multiple controllers |
| Observability | Nginx logs/status and host metrics | Controller logs/events/metrics plus host/container metrics |
| Blast radius | Scoped to instance and distributed configs | Can affect all Ingresses sharing the controller |
| Best fit | Edge proxy, legacy, non-Kubernetes, specialized configs | North-south HTTP/HTTPS into Kubernetes workloads |

### 12.4. Hybrid Models

An organization need not pick a single model exclusively. For example:
- Standalone Nginx at the edge handles public TLS, WAF, or org-wide routing.
- An in-cluster Ingress Controller routes to individual Services.
- An internal Nginx instance reverse-proxies legacy backends without migrating them into Kubernetes.
- Multiple Ingress Controllers isolate different trust boundaries or workload tiers.

When layering proxies, document owners for each host/path, TLS hop, forwarded headers, timeouts, health checks, and log correlation. Every layer needs an explicit purpose; avoid stacking proxies without clarity on which layer owns failures.

## 13. Migrating from Standalone Nginx to an Ingress Controller

### 13.1. Inventory Current Configuration

Before migrating, export active config via `nginx -T` and inventory:
- Virtual hosts, `server_name`, listeners, and certificates.
- Locations, path matching, rewrites, and redirects.
- Upstreams, load balancing algorithms, keepalive, and DNS.
- Forwarded headers, client IPs, and trusted proxies.
- Authentication, authorization, `allow`/`deny`, and rate limits.
- Timeouts, body sizes, buffering, and caching.
- WebSocket, gRPC, TCP/UDP if present.
- Access/error logs, metrics, health checks, and alerts.
- Custom directives lacking direct Ingress API equivalents.

Do not read only the main file; includes often hold critical configuration.

### 13.2. Classify Portable vs. Redesign-Required Features

For every directive/behavior, categorize:
1. Has a direct equivalent in standard Ingress API.
2. Has a controller-supported annotation/ConfigMap/CRD.
3. Requires Gateway API or another extension API.
4. Should remain on standalone Nginx.
5. Can be retired because it is obsolete.

Avoid translating directives mechanically line-by-line. Preserve application behavior and security contracts.

### 13.3. Prepare Controller and Policies

Before creating routes:
- Choose controller implementation, image, and version.
- Create an explicit `IngressClass`.
- Provision controller Services and external load balancers.
- Configure replicas, resources, probes, disruption budgets, and network policies.
- Set RBAC/admission policies for hosts, namespaces, annotations, and Secrets.
- Configure trusted proxies/source IPs matching topology.
- Set up logging, metrics, alerts, and runbooks.
- Prepare certificate and TLS rotation workflows.

Do not let the controller accept arbitrary cluster Ingresses until platform ownership and policies are in place.

### 13.4. Migrate Routes and Test Before Cutover

Create `Service`/`EndpointSlice` and `Ingress` per application. Verify:
- Host/path/`pathType` match legacy behavior.
- Service ports, selectors, readiness, and endpoints.
- Rewrites, forwarded headers, and schemes.
- TLS certificates, SNI, and backend protocols.
- Authentication, access controls, rate limits, and body sizes.
- Timeouts, buffering, WebSocket/gRPC.
- Caching, logs, and metrics.
- Unexpected requests, unmatched paths, and unready backends.

Use test hostnames or direct requests with matching Host/SNI to the controller IP prior to DNS changes. Use safe test data and check both responses and backend logs/traces.

### 13.5. Cutover and Rollback

A cutover plan should:
1. Lower DNS TTL beforehand if DNS drives traffic shifting.
2. Confirm controller Pods are Ready and LB health checks pass.
3. Test routes/TLS from multiple network vantage points.
4. Shift a subset of hostnames or small traffic share first if infrastructure supports it.
5. Monitor 4xx/5xx, latency, upstream retries, certificates, and backend saturation.
6. Expand traffic once targets hold steady.
7. Retain old standalone config and a tested rollback path.

Rollbacks must restore routing, DNS/LB, certificates, and forwarded headers. Never decommission old Nginx right after flipping DNS; wait out caches/TTLs and verify residual traffic drops off.

### 13.6. Avoid Dual Uncoordinated Owners per Route

During migration, both proxies can coexist without editing the same config source or taking uncoordinated traffic. Document clearly:
- Which hostnames already migrated.
- Where DNS/LB currently points.
- Which proxy is authoritative.
- Who holds permission to modify routes.
- Criteria for decommissioning old configs.

## 14. Lab: Comparing Two Ways to Declare the Same Route

### 14.1. Objectives

Implement the same simple behavior across both models:
- Standalone Nginx: virtual host `/api/` proxying to a backend.
- Kubernetes: Ingress host/path routing to a backend Service.

Observe who owns configuration, how backend discovery behaves, and how to verify after updates.

### 14.2. Standalone Configuration

~~~nginx
upstream demo_api {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    server_name demo.example.test;

    location ^~ /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://demo_api;
    }
}
~~~

Operations owns the config file, upstream addresses, and reloads. Validate via `nginx -t`, reload via environment service management, and test against the hostname.

### 14.3. Kubernetes Configuration

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: demo-api
  namespace: demo
spec:
  selector:
    app: demo-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-api
  namespace: demo
spec:
  ingressClassName: nginx
  rules:
    - host: demo.example.test
      http:
        paths:
          - path: /api/
            pathType: Prefix
            backend:
              service:
                name: demo-api
                port:
                  number: 8080
~~~

Manifests are examples; a Deployment/Pod labeled `app: demo-api`, matching Service ports, and a controller providing the `IngressClass` must exist.

### 14.4. Test Backend Changes

In standalone mode, change the upstream address or update service discovery, then validate and reload Nginx per runbook.

In Kubernetes, roll out the Deployment and watch `EndpointSlice` change. The Ingress continues pointing to the same Service; the controller updates endpoints automatically. Never edit Pod IPs into Ingresses.

### 14.5. Observe and Record

Compare:
- Config source and who has permission to change it.
- Delay from change to live route taking effect.
- How to verify which backend handles traffic.
- Behavior when backends turn unready.
- Logs and metrics across edge/proxy/backend.
- How to roll back a bad route or certificate.

No need to expose lab services to the Internet. Use test clusters, internal hostnames, and lab certificates.

## 15. Common Deployment Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking Ingress objects proxy traffic alone | Routes fail without a controller | Verify controller and `IngressClass` |
| Mixing annotations across two Nginx Ingress implementations | Settings ignored or behave differently | Verify image/version and product-specific docs |
| Editing `nginx.conf` inside controller Pods directly | Changes overwritten or lost on restart | Edit Ingress/ConfigMap/CRD as source of truth |
| Referencing wrong Service port | Upstream connection failures | Align `port`, `targetPort`, and `EndpointSlice` |
| Expecting unready Pods to receive traffic | Traffic dropped or readiness misconfigured | Fix probes, selectors, and readiness logic |
| Treating `Prefix` as regex or rewrite | Broken routes/paths | Verify `pathType` and controller-specific rewrites |
| TLS Secret in wrong namespace | Controller fails to load certificate | Place Secret in same namespace and verify RBAC |
| LB terminates TLS with untrusted forwarded proto | Redirect loops or non-secure cookies | Align TLS hops and trusted proxies |
| Trusting `X-Forwarded-For` from any source | Client IP spoofing and policy bypass | Trust only proxy CIDRs; block direct bypass |
| Enabling snippets for all tenants | Privilege escalation and large blast radius | Disable or gate via policy/RBAC |
| Running single controller replica | Ingress outage on Pod/node failure | Design HA and failure domains |
| Changing controller ConfigMap without staging | Breaks multiple applications at once | Canary, review, and keep rollback |
| Trusting `kubectl apply` success alone | Controller may reject invalid config | Check Events, logs, and live routes |
| Using CPU-only HPA | Fails to scale on connection/latency spikes | Choose workload-appropriate metrics |
| Decommissioning old Nginx right after DNS flip | Clients caching DNS still hit old endpoint | Wait out TTLs, watch traffic, retain rollback |

## 16. Pre-Production Checklist

1. Is ownership (standalone Nginx vs. Ingress Controller) explicitly documented per hostname/path?
2. Are controller implementation, image, version, and `IngressClass` identified?
3. Do runbooks clearly separate control plane and data plane?
4. Have host/path/`pathType` and rewrites been tested?
5. Are Service `port`, `targetPort`, selectors, and `EndpointSlice` accurate?
6. Do readiness/liveness probes fit the workload?
7. Is the TLS termination point clear and certificate ownership defined?
8. Are Secrets, private keys, and RBAC secured?
9. Have trusted proxies, source IPs, and forwarded headers been verified?
10. Are annotations, ConfigMaps, CRDs, and snippets governed by policy review?
11. Are backends exposed solely along necessary network paths?
12. Are rate limits, body sizes, timeouts, buffering, and caching appropriate?
13. Have WebSocket/gRPC been tested on the exact controller/version?
14. Does the controller have adequate replicas, resources, probes, and disruption policies?
15. Do logs/metrics/alerts cover status, latency, upstreams, and resources?
16. Are dashboards and runbooks ready for 502/503/504, no endpoints, TLS errors, and config rejection?
17. Have global changes passed staging/canary with a rollback plan?
18. If migrating from standalone, have DNS/LB cutover and rollback been rehearsed?

## 17. Practice and Self-Check Questions

1. Distinguish standalone Nginx, the Ingress API, and an Ingress Controller.
2. Why does creating an Ingress object without a controller fail to proxy traffic?
3. Describe the control plane and data plane in an Nginx Ingress Controller.
4. Distinguish community Ingress NGINX Controller from F5/NGINX's NGINX Ingress Controller.
5. What are the roles of `IngressClass` and `spec.controller`?
6. Map `server_name`, `location`, `proxy_pass`, and `upstream` to their Kubernetes/Ingress equivalents.
7. Distinguish `pathType` `Exact`, `Prefix`, and `ImplementationSpecific`.
8. Why does `Prefix` `/api` not match `/apix`?
9. Does an Ingress backend reference a Service `port` or a container `targetPort`?
10. How do `EndpointSlice` and readiness affect routing?
11. Why should Pod IPs never be hardcoded into Ingress configurations?
12. Compare TLS termination at an external load balancer vs. at an Ingress Controller.
13. Which namespace must a TLS Secret reside in relative to its Ingress?
14. Which HTTP capabilities does TLS passthrough restrict?
15. When is TLS needed from Nginx/Ingress to backends?
16. Why are annotations not standard Kubernetes Ingress API fields?
17. What blast radius does a controller-wide ConfigMap carry?
18. Why are snippet directives risky in multi-tenant clusters?
19. Explain how client source IP can change across `externalTrafficPolicy` `Cluster` vs. `Local`.
20. Why trust `X-Forwarded-For` only from trusted proxies?
21. Compare `Service`/`EndpointSlice` discovery against standalone `upstream` server lists.
22. What are the pros and cons of sticky sessions during Pod rollouts?
23. Which failure domains matter when designing HA for an Ingress Controller?
24. Why does `kubectl apply` succeeding not prove a route works?
25. Outline a migration plan moving a standalone virtual host to an Ingress Controller covering inventory, testing, cutover, and rollback.

Upon completing the lab, document **implementation/version**, **IngressClass**, **host/path**, **Service/EndpointSlice**, **TLS termination point**, **trusted proxies**, **status/latency**, **controller events/logs**, and rollback test results. The goal is establishing a clear authoritative configuration source, defending administrative boundaries, and proving live traffic follows the intended path.

## 18. References

- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/)
- [Kubernetes IngressClass](https://kubernetes.io/docs/concepts/services-networking/ingress/#ingress-class)
- [Kubernetes Gateway API](https://gateway-api.sigs.k8s.io/)
- [NGINX documentation](https://nginx.org/en/docs/)
- [NGINX Ingress Controller documentation](https://docs.nginx.com/nginx-ingress-controller/)
- [Community Ingress NGINX documentation](https://kubernetes.github.io/ingress-nginx/)

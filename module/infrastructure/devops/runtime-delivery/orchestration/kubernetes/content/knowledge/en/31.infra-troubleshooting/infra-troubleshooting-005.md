# Ingress or Gateway Has No Address or Fails to Route to Backend

In Kubernetes, successfully creating an `Ingress` or `Gateway` object **does not guarantee** that an external access address exists yet, nor that requests will reach the right Pod. API resources describe *desired state*; an appropriate controller must pick up the configuration, provision or connect access infrastructure, program the data plane, and maintain routing rules. From there, the entire path from client through DNS, load balancer, listener, rule, Service, and EndpointSlice to Pod must be valid.

This lesson belongs to the **Infrastructure Troubleshooting** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. The objective is to apply desired-state orchestration principles to find the root cause at the right layer, verify networking, RBAC, and backend readiness, and perform safe operational changes. The content focuses on two scenarios: **no access address** and **address exists but requests fail to reach the right backend**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles of `Ingress`, `IngressClass`, ingress controller, `GatewayClass`, `Gateway`, `HTTPRoute`, and Service.
- Diagnose why the `ADDRESS` or `EXTERNAL-IP` column is empty or `<pending>`, while also recognizing when an empty value **does not mean** the system is unreachable.
- Trace an HTTP/HTTPS request from DNS and listener to the backend Pod to pinpoint the failing layer.
- Inspect `status.conditions`, `Events`, controller logs, Service configuration, EndpointSlices, and Pod readiness instead of guessing from HTTP status codes.
- Resolve common configuration errors: wrong class, hostname, path, port, listener, `parentRefs`, `allowedRoutes`, `ReferenceGrant`, and TLS.
- Verify changes after rollout and reduce risk when editing configuration on a live traffic-serving system.

## 2. Request Path Model: Pinpointing Where It Breaks

```mermaid
flowchart LR
    U["Client"] --> DNS["DNS: hostname -> IP"]
    DNS --> EXT["Load balancer / IP / NodePort"]
    EXT --> DP["Ingress / Gateway data plane"]
    DP --> RULE["Host + listener + path / route"]
    RULE --> SVC["Service: port -> targetPort"]
    SVC --> EPS["EndpointSlice: ready endpoints"]
    EPS --> POD["Pod: IP + port, application"]

    IC["Ingress controller"] -. "reads Ingress, programs routes" .-> DP
    GC["Gateway controller"] -. "reads Gateway/HTTPRoute, programs routes" .-> DP
```

The chain above is a diagnostic model; not every implementation has each distinct physical component. For example, an ingress controller may run as Pods exposed by a `LoadBalancer` or `NodePort` Service or sit behind an external proxy; a Gateway implementation may manage its own proxy or integrate with cloud infrastructure. Check the specific deployment architecture.

Distinguish two sides:

- **Control plane:** the API Server stores objects; the controller watches, validates, generates configuration, provisions resources, or updates status. `kubectl apply` reporting "created" only tells you the API Server accepted the object.
- **Data plane:** the proxy/load balancer actually accepts connections, matches hostnames/paths, and forwards requests. A syntactically accepted route can still fail when a Service has no endpoints or the application returns errors.

Do not confuse these addresses:

| Address/Field | Meaning | Note |
| --- | --- | --- |
| `Ingress.status.loadBalancer.ingress[]` | IP/hostname reported by the controller as the Ingress entry point | May be empty if the controller does not update status, even while reachable via another IP/NodePort |
| `Gateway.status.addresses[]` | Addresses reported by the Gateway controller as bound to the Gateway | Depends on implementation and allocation mode; not necessarily identical to a `LoadBalancer` Service |
| `Service.spec.clusterIP` | Internal IP for the Service, primarily used inside the cluster | Not a public IP by default |
| `Service.status.loadBalancer.ingress[]` / `EXTERNAL-IP` | Load balancer address provisioned by platform/controller for a `LoadBalancer` Service | `<pending>` usually indicates provisioning is incomplete or no supporting controller exists |
| `Pod.status.podIP` | Pod network IP | Usually not a public address for external users |
| DNS `A`/`AAAA`/`CNAME` records | Domain name clients resolve to the target | Must point to the actual entry point; DNS does not generate IPs for Ingress/Gateway |

## 3. Ingress and Gateway API: Which Resource Is Responsible?

### 3.1. Ingress

The Ingress API standardizes host- and path-based HTTP/HTTPS routing. Three pieces must connect:

1. `IngressClass` describes the class managed by an ingress controller via `spec.controller`.
2. `Ingress.spec.ingressClassName` selects the class for an Ingress; a cluster may define a default class, but **never assume** one exists.
3. The ingress controller reads matching objects, programs the proxy, and—depending on implementation—updates `status.loadBalancer.ingress`.

An `Ingress` does not deploy a proxy or provision a public IP on its own. A "vanilla" Kubernetes cluster may have no ingress controller installed. A class name that does not match any running controller leaves the configuration unprocessed.

### 3.2. Gateway API

Gateway API separates responsibilities more explicitly:

| Resource | Primary Role | Key Checks |
| --- | --- | --- |
| `GatewayClass` | Selects the implementation via `spec.controllerName` | `Accepted` condition, controller name, permissions, and controller deployment health |
| `Gateway` | Requests an entry point, addresses, and `listeners` (port, protocol, hostname, TLS) | `status.addresses`, `Accepted`/`Programmed`, per-listener conditions |
| `HTTPRoute` | Declares HTTP rules matching host/path and routing to `backendRefs` | `parentRefs`, `hostnames`, `matches`, `backendRefs`, and `status.parents[].conditions` |
| `ReferenceGrant` | Permits certain **cross-namespace** resource references when required by the API | Grant resource exists in the target resource's namespace permitting the required source/reference |

The Gateway controller determines how addresses are provisioned and how the data plane runs. Not every implementation supports all filters, listener types, networking layers, or address allocation schemes. Check the Gateway API version, supported capabilities, and documentation of your controller.

Commonly used conditions:

- `GatewayClass Accepted`: whether the class is recognized/supported by the controller.
- `Gateway Accepted`: whether the Gateway configuration is accepted.
- `Gateway Programmed`: controller reports the Gateway configuration has been programmed into infrastructure/data plane.
- `Listener Accepted` / `ResolvedRefs` / `Programmed`: whether the listener is valid, its references resolve, and it is configured (exact conditions may vary by implementation/version).
- `HTTPRoute Accepted`: whether the route successfully attached to the target parent/listener.
- `HTTPRoute ResolvedRefs`: whether `backendRefs` or related references are valid and permitted.

Also read `reason`, `message`, and `observedGeneration`. If `observedGeneration` lags behind `metadata.generation`, the controller may not yet have processed the latest configuration revision. A `True` condition **does not replace** an end-to-end request test.

## 4. Classifying the Incident Before Editing

| Symptom | Priority Investigation Target | Evidence to Collect |
| --- | --- | --- |
| `kubectl get ingress` shows blank `ADDRESS` | IngressClass, ingress controller, proxy exposure mechanism, status updates | `IngressClass`, `spec.ingressClassName`, controller Deployment/Pods, Service type, Events/logs |
| `kubectl get gateway` has no `ADDRESS` | GatewayClass/controller, `Gateway.status.conditions`, IP allocation policy, and backing Service/LB | `Accepted`/`Programmed`/message; listener status; Service and IP allocation infra |
| `LoadBalancer` Service has `EXTERNAL-IP: <pending>` | Cloud provider integration or LB IP controller (environment-dependent); quotas, IP pools, annotations | `kubectl describe svc`, Events, LB system config; do not automatically blame Ingress/HTTPRoute |
| IP exists but DNS does not resolve to it | DNS, TTL, A/AAAA/CNAME records, proxy/CDN, recently changed address | `nslookup`/`dig`, forced resolution check with `curl --resolve` |
| Connection timeout / connection refused | Firewall, routes, ports, listener, data plane exposure Service, pod/node/network | TCP/HTTP test from client, listener, LB health, Service `ports`, proxy logs |
| HTTP 404 | Host/path mismatch **or backend itself returns 404** | Check Host/SNI, rules, proxy logs, and application logs |
| HTTP 502/503/504 | Proxy cannot reach upstream, no ready endpoints, or backend error/timeout | EndpointSlice, `targetPort`, readiness, data plane/backend logs; HTTP codes **do not self-identify** the faulty layer |
| Gateway is `Programmed=True` yet HTTPRoute fails | Parent/namespace/listener/hostname, route status, backend refs | `HTTPRoute.status.parents[].conditions` and listener status |
| HTTPS certificate verification error | TLS listener, Secret/certificate, hostname/SNI, DNS pointing to wrong entry point | Certificate chain, SANs, expiry, secret, listener conditions |

Principle: **"missing address" is a different problem from "incorrect routing path"**. Resolve along the traffic path and verify each step.

## 5. Gathering Evidence: Read-Only Command Set

The names `demo`, `web`, `web-ing`, `edge`, and `web-route` below are examples; replace them with actual names. Start with read-only commands before editing manifests or restarting controllers.

```bash
# Ingress objects and class
kubectl get ingress -A -o wide
kubectl get ingressclass
kubectl describe ingress web-ing -n demo
kubectl get ingress web-ing -n demo -o yaml

# Check whether Gateway API CRDs are installed
kubectl get crd gateways.gateway.networking.k8s.io
kubectl get crd httproutes.gateway.networking.k8s.io

# If CRDs are present, inspect Gateway API resources
kubectl get gatewayclass
kubectl get gateway -A
kubectl get httproute -A
kubectl describe gateway edge -n demo
kubectl get gateway edge -n demo -o yaml
kubectl describe httproute web-route -n demo
kubectl get httproute web-route -n demo -o yaml

# Path to backend
kubectl get service -n demo -o wide
kubectl describe service web -n demo
kubectl get endpointslice -n demo -l kubernetes.io/service-name=web -o yaml
kubectl get pods -n demo -o wide --show-labels
kubectl get events -n demo --sort-by=.metadata.creationTimestamp
```

**How to read the output:**

- Command returns `the server doesn't have a resource type "gateway"` or CRD `NotFound`: Gateway API CRDs may not be installed; there is no basis to troubleshoot Gateway/HTTPRoute until API availability is confirmed. **Installing CRDs does not mean a Gateway controller exists.**
- `kubectl get ingress` lists an Ingress, yet `IngressClass` does not exist or the controller is incompatible: the object is not being processed as expected.
- `EndpointSlice` has no ready endpoint addresses: inspect selector, ports, Pod readiness, and the application. NotReady endpoints may still appear in EndpointSlice with `conditions.ready: false`.
- `Events` are time-bounded signals; old Events may be garbage-collected per TTL. Absence of Events does not prove absence of errors.

Once you identify the actual controller Pod name and namespace, read `kubectl describe pod` and logs from the right container:

```bash
kubectl get deployments,pods,services -A
kubectl logs -n CONTROLLER_NS CONTROLLER_POD --all-containers=true --since=30m
kubectl describe pod -n CONTROLLER_NS CONTROLLER_POD
```

Logs are useful for catching RBAC `Forbidden` errors, namespaces not being watched, missing permissions to update status, class mismatches, load balancer creation errors, or failures resolving Secrets/backends. Controller/namespace names are determined by the installation; never assume `ingress-nginx`, `gateway-system`, or any fixed name. In large environments, avoid `--all-containers=true` if logs are noisy and select the exact container instead.

## 6. Branch A: Ingress Has No ADDRESS

### 6.1. Check class and controller

```bash
kubectl get ingressclass -o yaml
kubectl get ingress web-ing -n demo -o jsonpath='{.spec.ingressClassName}{"\n"}'
kubectl get ingress web-ing -n demo -o jsonpath='{.status.loadBalancer.ingress}{"\n"}'
```

Cross-check the Ingress's `spec.ingressClassName` against existing `IngressClass` names, then verify `IngressClass.spec.controller` against the running controller. If the Ingress omits `ingressClassName`, confirm whether the cluster has a valid default IngressClass or whether the controller watches classless Ingresses. This behavior depends on the installation.

Verify the controller has sufficient Ready replicas, is watching the Ingress's namespace, and has permissions to read Ingress/Service/EndpointSlice/Secret and update status where required. If the controller is missing or down, fix the controller installation/deployment layer before adjusting rules.

### 6.2. Check the address provisioning mechanism

If the ingress controller is exposed through a Service:

```bash
kubectl get service -n CONTROLLER_NS -o wide
kubectl describe service CONTROLLER_SERVICE -n CONTROLLER_NS
kubectl get service CONTROLLER_SERVICE -n CONTROLLER_NS -o yaml
```

Inspect `spec.type`, `spec.ports`, `spec.externalTrafficPolicy`, `status.loadBalancer.ingress`, and Events. Several cases:

1. **`LoadBalancer` Service, `EXTERNAL-IP <pending>`:** the cluster has not provisioned an LB yet. Check cloud integration, external LB controller, IP pools, quotas, or controller configuration. On bare metal, creating a `LoadBalancer` Service does not automatically generate a public IP without a corresponding LB allocator.
2. **`NodePort` Service:** traffic may be reachable via node IPs and the NodePort (if network infrastructure allows) even when Ingress `ADDRESS` is blank.
3. **Controller behind an externally managed LB/proxy:** Ingress status may not reflect the external access address. Verify against real network/LB configuration before treating a blank column as an error.
4. **IP exists yet remains unreachable:** check network routes, firewalls/security groups, TCP 80/443 listeners, LB health checks, and DNS. Having an address is only one piece.

A Kubernetes `LoadBalancer` Service is not synonymous with an Ingress. Ingress orchestrates HTTP/HTTPS routing rules; how the data plane is exposed externally may be handled by a Service, controller, or separate infrastructure.

### 6.3. Diagnosing when the controller fails to update status

When the proxy already receives requests yet `Ingress.status.loadBalancer.ingress` remains empty, the controller may lack status-publishing configuration, lack permissions to update `ingresses/status`, have a class mismatch, or be encountering sync errors. Focus on controller Events/logs and configuration; **never edit `status` manually**, as status is owned by the controller and may be overwritten.

## 7. Branch B: Gateway Has No ADDRESS or Is Not Programmed

### 7.1. Distinguish an unaccepted class from an unconfigured Gateway

```bash
kubectl get gatewayclass -o yaml
kubectl get gateway edge -n demo -o yaml
kubectl describe gateway edge -n demo
```

From `Gateway.spec.gatewayClassName`, locate the matching `GatewayClass`. Verify `GatewayClass.spec.controllerName` matches the running controller. Inspect `status.conditions`:

- `GatewayClass` `Accepted=False`: the implementation may not recognize the class or class configuration is invalid.
- `Gateway` `Accepted=False`: the Gateway spec was rejected; read `reason/message`.
- `Gateway` `Accepted=True` yet `Programmed=False/Unknown`: class and spec may be valid, but the controller has not finished programming the data plane; look for address allocation, Service/LB, listener, or permission errors.
- `Programmed=True`: controller reports the Gateway is configured; proceed to check listeners/routes/backends and run live request tests.

Do not assume `status.addresses` must always contain a public IP. `Gateway.spec.addresses` may request a specific address type, but allocation/assignment depends on the implementation and infrastructure. Cross-check with `Gateway.status.addresses`, related Services/LBs, and how clients actually connect.

### 7.2. Inspect each listener

For example, an HTTP listener requires `port: 80`, `protocol: HTTP`, and may restrict `hostname`. For HTTPS, the listener usually requires TLS settings and a Secret reference containing the certificate. When a listener is not accepted or not yet Programmed, even a valid HTTPRoute cannot receive traffic through that listener.

Inspect `Gateway.status.listeners[]`:

- Does `name` match `sectionName` in `HTTPRoute.parentRefs`, if specified on the route?
- What do `conditions` report for `Accepted`, `ResolvedRefs`, and `Programmed`?
- Does `attachedRoutes` reflect the expected number of routes attached to the listener?
- Do `hostname`, `port`, `protocol`, and `allowedRoutes` allow the intended route?

Non-zero `attachedRoutes` does not guarantee healthy backends. Conversely, an HTTPRoute failing to attach may stem from namespace, hostname, or `sectionName` mismatches rather than the Service.

## 8. Branch C: Address Exists, Requests Fail to Reach Backend

Inspect sequentially from outside in while pulling proxy logs to see which layer generates the HTTP response code.

### 8.1. DNS, IP, listener, and Host/SNI

```bash
# Run from a machine with network access to the entry point
nslookup app.example.test

# Test HTTP with real hostname while forcing resolution to a known IP
curl -v --resolve app.example.test:80:203.0.113.10 http://app.example.test/

# Test HTTPS: --resolve preserves the hostname for both Host header and TLS SNI
curl -v --resolve app.example.test:443:203.0.113.10 https://app.example.test/
```

`app.example.test` and `203.0.113.10` are illustrative values (the IP is from the documentation range) and must be replaced with your system's hostname/IP. If the normal hostname fails while forcing the IP succeeds, focus on DNS/CDN/intermediate proxies. If both fail, inspect connectivity to the LB/proxy, listener, and backend.

**Do not test only `curl http://IP/` and conclude the routing rules are wrong:** Ingress/HTTPRoute typically match on `Host`; HTTPS also relies on SNI to select certificates and potentially listeners. Connecting to a raw IP can produce 404s or TLS errors even when requests with the right hostname work.

If certificate verification fails, never use `-k` as an operational fix. `curl -k` should only be a temporary isolation step to verify connectivity reaches the right proxy; afterward, fix the certificate, hostname, trust chain, or listener according to the root cause.

### 8.2. Check Ingress host, path, and backend

```bash
kubectl describe ingress web-ing -n demo
kubectl get ingress web-ing -n demo -o yaml
kubectl get service web -n demo -o yaml
```

Cross-check in order:

1. Does the client's Host match `spec.rules[].host`? If multiple Ingresses share a controller, do host/path conflicts prevent a rule from being selected?
2. Does the path match `spec.rules[].http.paths[]`? `pathType: Prefix` matches path segments; `Exact` requires an exact match; `ImplementationSpecific` depends on the controller.
3. Does `backend.service.name` point to the right Service in the **same namespace** as the Ingress?
4. Does `backend.service.port.name/number` match one of `Service.spec.ports[]`? The `port` in Ingress is the **Service port**, not necessarily the container port.
5. Are controller-specific annotations or extensions (rewrite, redirect, auth, upstream protocol) modifying the request? These mechanisms are **not uniform** across ingress controllers.

If every rule matches yet returns 404, determine whether the 404 is generated by the proxy or because the backend route does not exist in the application. Logs with request IDs or proxy-identifying headers help trace this.

### 8.3. Check Gateway listener, HTTPRoute, and reference permissions

```bash
kubectl get gateway edge -n demo -o yaml
kubectl get httproute web-route -n demo -o yaml
kubectl describe httproute web-route -n demo
```

Cross-check:

- `HTTPRoute.spec.parentRefs` must point to the right `Gateway`; if the parent is in another namespace, specify `namespace` appropriately.
- If `parentRefs[].sectionName` is set, it must match the target listener name.
- The listener must permit the route kind (`HTTPRoute`) and the route's namespace via `allowedRoutes.kinds` / `allowedRoutes.namespaces`. Default namespace behavior typically restricts attachment to the same namespace, so do not assume "all namespaces are allowed".
- `HTTPRoute.spec.hostnames` must intersect with the listener's hostname (if defined) and match the request host. A route can be rejected from attaching if there is no intersection.
- `rules[].matches` covers path/header/query matching where defined; a request not satisfying a match will not use that rule's backend.
- `rules[].backendRefs[].name`, `port`, and `namespace` (if present) must reference a valid Service. `backendRefs.port` is the Service port—not `containerPort` unless they happen to be identical.
- If the route references a Service in a **different namespace**, a `ReferenceGrant` in the Service's namespace is required to permit that reference. Never grant access to all namespaces unless truly needed.

Inspect `HTTPRoute.status.parents[].conditions` for the **specific parentRef**. `Accepted=False` usually indicates the route failed to attach; `ResolvedRefs=False` usually indicates an invalid backend reference or missing grant. `reason/message` holds the actionable detail. If an HTTPRoute has multiple parents, never take one parent's passing condition as proof of success for another.

### 8.4. Check Service, EndpointSlice, and Pod readiness

```bash
kubectl get service web -n demo -o yaml
kubectl get pods -n demo --show-labels -o wide
kubectl get endpointslice -n demo -l kubernetes.io/service-name=web -o yaml
kubectl describe pod POD_NAME -n demo
kubectl logs POD_NAME -n demo --tail=100
```

Place all three configurations side by side:

| Component | Field | Must Match |
| --- | --- | --- |
| Ingress/HTTPRoute | `backend service port` / `backendRefs.port` | `Service.spec.ports[].port` or the corresponding Service port name for Ingress |
| Service | `spec.selector` | `Pod.metadata.labels` |
| Service | `spec.ports[].targetPort` | Actual port the application listens on inside the Pod; if named, the Pod must declare that exact port name |
| EndpointSlice | `ports[]` and `endpoints[].conditions.ready` | Backend port and Pod endpoints eligible to receive traffic |
| Pod | `status.conditions Ready`, logs | Application started, listener active, readiness check passing |

A Service with a valid `ClusterIP` and name can still have **no ready endpoints** because the Deployment hasn't created Pods, selector labels differ, or readiness probes fail. Some load-balancing implementations treat terminating/serving endpoints specially; for standard traffic troubleshooting, start with `conditions.ready`.

You can test the backend independently of Ingress/Gateway routing:

```bash
# Run locally from the operator machine, if API Server/kubelet permits
kubectl port-forward -n demo service/web 18080:80

# In another terminal
curl -v http://127.0.0.1:18080/
```

Succeeding via `port-forward` proves **a path to a selected backend** works; it does not prove DNS, LB, listeners, routes, or actual network paths to the Pod are healthy. If the app expects a specific HTTP Host, pass the appropriate header when testing.

If the Service selects the right Pods and has ready endpoints yet the proxy still cannot connect, inspect NetworkPolicy, specific network policies, ports, TLS between proxy and backend, permissions/proxy config, and data plane logs. Do not conclude NetworkPolicy is blocking traffic without connectivity/path evidence.

### 8.5. Distinguishing TLS errors from HTTP routing errors

TLS failures happen **before** normal HTTP request processing—for example, wrong domain on certificate, expired cert, untrusted chain, listener missing TLS config, or client sending wrong SNI. Inspect:

- Listener `protocol: HTTPS`, `tls.mode: Terminate`, and valid `certificateRefs` (when terminating TLS at the Gateway).
- `Ingress.spec.tls[].hosts` and `secretName` matching the host (for ingress controller TLS termination).
- TLS Secret located in the right namespace/valid reference containing the certificate for the hostname; controller has permission to read the Secret.
- Entry point supports 443/TCP, forwarding config, and actual TLS termination point match the architecture.

If the HTTPS handshake succeeds yet returns HTTP 404/503, return to inspecting listener/route/backend. Certificate errors and routing errors can coexist simultaneously.

## 9. Well-Structured Manifest Examples and Verification

Assume the `web` application has Pods labeled `app: web`, listens for HTTP on port `8080`, and is already deployed and Ready in namespace `demo`. These manifests **illustrate routing only**—they do not create the application, controller, DNS, or load balancer. Substitute your environment's real class and hostname before applying.

### 9.1. Shared backend Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The Service accepts requests on port 80 and forwards them to port 8080 on Ready Pods. If Pods are not deployed or lack label `app: web`, the Service has no usable backend endpoints; editing Ingress/HTTPRoute will not fix this.

### 9.2. Ingress approach

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-ing
  namespace: demo
spec:
  ingressClassName: example-ingress-class
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web
                port:
                  number: 80
```

**Replace `example-ingress-class`** with an actual `IngressClass` managed by your controller. TLS is omitted in this example; if HTTPS is needed, add a TLS Secret and controller-appropriate config, and verify hostname/certificate alignment. Creating an Ingress in a cluster with no controller may succeed at the API Server without creating any real entry path.

### 9.3. Gateway API approach

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: demo
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: app.example.test
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: demo
spec:
  parentRefs:
    - name: edge
      sectionName: http
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 80
```

**Replace `example-gateway-class`** with a GatewayClass having `Accepted=True` in the cluster. These manifests require compatible Gateway API CRDs, a controller supporting `HTTPRoute`, and an address allocation mechanism. `allowedRoutes.namespaces.from: Same` intentionally restricts attachment to same-namespace routes; an `HTTPRoute` in another namespace will not attach automatically. Here the backend Service `web` is also in namespace `demo`, so no `ReferenceGrant` is needed.

For both approaches, inspect after deploying a configuration revision:

```bash
kubectl get service web -n demo -o wide
kubectl get endpointslice -n demo -l kubernetes.io/service-name=web
kubectl get ingress web-ing -n demo -o yaml

# Only for Gateway API approach
kubectl get gateway edge -n demo -o yaml
kubectl get httproute web-route -n demo -o yaml
```

Do not run both approaches simultaneously in a test environment; choose one entry path per test to avoid address confusion and mixed response sources. Applying YAML should occur in a test cluster or follow your system's change process.

## 10. Five Typical Investigation Cases

### Case 1: Ingress exists yet `ADDRESS` is empty

**Observation:** `kubectl apply` succeeded, `kubectl get ingress` shows no ADDRESS; yet the backend Service has ready endpoints.

**Hypotheses to verify:** wrong/missing IngressClass, no ingress controller installed, controller not Ready, controller lacks permissions to update status, or data plane is exposed via NodePort/external LB outside Kubernetes without publishing Ingress addresses.

**Action:** check `ingressClassName` → `IngressClass.spec.controller` → controller Pods/logs → controller Service/LB → actual proxy address. If only status is blank while the proxy already serves the right host, fix status publishing per operational requirements instead of claiming the backend is broken.

### Case 2: Gateway `Accepted=True` yet has no active address

**Observation:** GatewayClass `Accepted=True`, Gateway exists, Gateway `Programmed=False` with no `status.addresses`.

**Hypotheses:** controller accepted the Gateway but has not finished provisioning data plane/LB, requested address is invalid, insufficient resources, or cloud/controller permission error.

**Action:** read condition `reason/message`, listener status, Gateway controller logs, and related Services/LBs. Verify the controller's actual permissions; when fixing, grant least-privilege permissions on the right objects rather than broad cluster-wide permissions.

**Verification:** conditions reflect the new configuration generation, data plane is ready, an entry point matching the architecture exists, and requests are served.

### Case 3: Gateway has an address yet HTTPRoute is rejected

**Observation:** clients reach the right IP and the listener works, yet the route is not applied; `HTTPRoute Accepted=False` for the target parent.

**Hypotheses:** `parentRefs` points to wrong namespace/Gateway, `sectionName` does not match listener, listener permits only same-namespace routes, `hostnames` do not intersect, or route kind is disallowed.

**Action:** compare `parentRefs`, Gateway listeners/`allowedRoutes`, and HTTPRoute hostnames; read condition `reason/message`. To allow routes from other namespaces to attach, configure `allowedRoutes.namespaces` deliberately per organizational policy; **do not confuse `ReferenceGrant` with `allowedRoutes`**: `allowedRoutes` governs route attachment to a listener, while `ReferenceGrant` governs certain cross-namespace resource references.

### Case 4: Route is accepted yet proxy returns 503

**Observation:** `Accepted=True`, host/path match; EndpointSlice for the Service has no ready endpoints.

**Hypotheses:** wrong Service selector, Pod not Ready, failing Deployment, or Service name/port mismatch with `backendRefs`.

**Action:** compare `backendRefs.port` with `Service.spec.ports[].port`, `Service.spec.selector` with Pod labels, readiness, and logs. For Ingress, perform the same check on `backend.service`. Investigate the application or rollout if Pods are NotReady; do not edit DNS to fix this error.

### Case 5: HTTP works yet HTTPS fails certificate checks or serves the wrong site

**Observation:** `curl http://app.example.test` responds, while HTTPS fails with a hostname certificate error or IP requests return 404.

**Hypotheses:** DNS/SNI/Host do not reach the same listener, certificate lacks the required hostname, wrong ingress TLS Secret, or multiple hosts share the entry point.

**Action:** retest with the real hostname, use `curl --resolve` to isolate DNS, inspect the certificate with SNI and TLS listener/Ingress settings. Identify where TLS terminates before changing Secrets or rewrite rules.

## 11. Safe Remediation and Verification Workflow

1. **Record state before changing:** names/namespaces/controllers, IPs and DNS in use, `generation`, conditions, Ready backend count, sample request, and timestamp. Cross-check recent configuration changes.
2. **Fix at the right layer:** class/controller and LB provisioning if address is missing; listener/host/path/parentRefs/ReferenceGrant if route does not attach; selector/port/readiness if backend has no endpoints; DNS/firewalls if network cannot reach data plane.
3. **Apply the minimal change:** change only the faulty field via your system's GitOps/manifest pipeline; avoid editing multiple layers simultaneously, which obscures root cause.
4. **Monitor reconciliation:** controller events/logs, conditions, and `observedGeneration`; for Ingress, monitor controller health and published status when supported.
5. **Verify both externally and internally:** DNS, TCP/TLS, HTTP with the right Host/SNI/path; ready EndpointSlices, proxy/backend logs, and a representative business request.
6. **Monitor stability post-fix:** proxy and application 4xx/5xx rates, latency, LB health, route attachment, backend readiness, Pod restarts, and config history. Keep a rollback path to the prior manifest in case of degradation.

Never "band-aid" by arbitrarily changing `Service.type` to `LoadBalancer`, opening all firewalls, removing TLS, allowing all namespaces in `allowedRoutes`, or creating overly broad `ReferenceGrant` objects just to turn conditions green. These shortcuts can open unintended access paths and complicate incident attribution.

## 12. Self-Assessment Practice Exercise

**Context:** application `catalog-api` runs in namespace `catalog`; Service `catalog` has `port: 80` and `targetPort: 8080`. Gateway `edge` sits in namespace `platform`, with listener `http` on port 80, `hostname: catalog.example.test`, and `allowedRoutes.namespaces.from: Same`. The app team creates HTTPRoute `catalog-route` in namespace `catalog` with:

- `parentRefs: name=edge, namespace=platform, sectionName=http`;
- `hostnames: ["catalog.example.test"]`;
- `backendRefs: name=catalog, port=80`.

The HTTPRoute currently shows `Accepted=False`. Meanwhile, another environment runs Ingress `catalog-ing` with a blank `ADDRESS`, and it is not yet known which ingress controller handles it.

**Tasks:**

1. For the Gateway, identify which component blocks the HTTPRoute from attaching. Propose a scoped configuration change to allow namespace `catalog` to use the listener, and explain how to verify the route becomes `Accepted=True`.
2. Explain why changing `HTTPRoute.backendRefs.port` from 80 to 8080 does not resolve `Accepted=False`, and why port 80 is the right `backendRef` port in this example.
3. If conditions become `Accepted=True` and `ResolvedRefs=True` yet HTTP returns 503, list the evidence to inspect across Service, EndpointSlice, Pods, and proxy logs.
4. For the Ingress with blank `ADDRESS`, propose three checks to distinguish "no controller/LB" from "controller does not publish status" while still serving requests.
5. Write a DNS-isolation test using `curl --resolve` and explain why preserving Host/SNI is essential when testing HTTPS.

**Guided Answers:**

- The listener currently accepts routes only from the **same namespace** as the Gateway (`platform`), so the HTTPRoute from `catalog` cannot attach. Update the listener's namespace policy to a permitted scope (e.g., selecting the namespace by label) or place the route in the same namespace where allowed and aligned with ownership. Check `HTTPRoute.status.parents[].conditions` for the right Gateway and `observedGeneration`.
- `backendRefs.port` targets **Service port 80**, not container `targetPort 8080`. A wrong backend port affects reference resolution/routing and does not resolve attachment policies.
- Once the route is accepted, 503 can come from the proxy or backend; check selectors, ready endpoints, Pod readiness/logs, Service port/targetPort, network path, and data plane logs before concluding.
- For Ingress, verify IngressClass/controller, Service/LB, and status publishing behavior; an Ingress with blank ADDRESS may still be reachable through the actual proxy IP/NodePort.
- `curl --resolve catalog.example.test:443:ACTUAL_IP https://catalog.example.test/` forces connection to the IP while preserving Host and SNI; replace `ACTUAL_IP` with a reachable address.

## 13. Field Checklist

- [ ] Determine whether the incident belongs to the **addressing**, **DNS/connectivity**, **listener/route**, or **backend** layer.
- [ ] Ingress: verify `IngressClass`, running ingress controller, status, and how the proxy is exposed.
- [ ] Gateway API: verify CRDs, `GatewayClass Accepted`, `Gateway Accepted/Programmed`, and listener conditions.
- [ ] HTTPRoute: verify exact `parentRefs`, `sectionName`, hostname, matches, `allowedRoutes`, and `ResolvedRefs`.
- [ ] Cross-namespace references: check `ReferenceGrant` in the target namespace and specific granted permissions.
- [ ] External path: verify LB/IP, DNS, TCP 80/443, firewalls, SNI/Host, and TLS certificates.
- [ ] Internal path: Service selector, `port/targetPort`, EndpointSlice ready, Pod readiness, and application listener.
- [ ] Rely on Events, controller/proxy/backend logs, and condition `reason/message` to confirm root cause.
- [ ] After fixing, verify a live request through the exact hostname/path, controller health, backend readiness, and stable error/latency rates.

**Remember:** `Ingress` and `Gateway` express routing intent; controllers and network infrastructure turn that intent into a working path. When ADDRESS is missing, check **class → controller → address allocation/status**. When an address exists yet traffic fails to reach the backend, trace **DNS → listener → host/path/route → Service → EndpointSlice → Pod** and use evidence at each layer to guide your fix.

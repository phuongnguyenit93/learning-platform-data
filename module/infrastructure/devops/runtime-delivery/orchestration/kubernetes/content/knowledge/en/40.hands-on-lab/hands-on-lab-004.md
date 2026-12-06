# Exposing Applications via a Supported Ingress or Gateway

An application running successfully inside Kubernetes is not automatically reachable by users outside the cluster. Pods may be `Ready=True` and the Service may have healthy endpoints, yet browsers still receive `404`, `503`, TLS errors, or fail to connect to the published address. **Ingress** and **Gateway API** solve HTTP(S) routing from cluster entry points to Services, but both require an **actual backing controller**; creating YAML alone does not generate a reverse proxy or load balancer.

This hands-on lab belongs to the module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. You will deploy a web workload, verify internal connectivity first, and **choose exactly one branch**: Ingress if the cluster has a supported Ingress controller, or Gateway + HTTPRoute if the cluster has Gateway API and a supported Gateway controller. Afterward, you will test Host/path matching, inspect control-plane and data-plane status, troubleshoot failures, consider TLS, and safely clean up lab resources.

> **Lab Constraint:** Do not assume Kubernetes comes preinstalled with an Ingress controller, Gateway controller, Gateway API CRDs, or a public load balancer. "Supported" means **API versions, IngressClass/GatewayClass, and backing controllers are verified on the actual cluster**, not copying a class name or controller image from a blog straight into production.

## 1. Learning Outcomes and Completion Criteria

After finishing this lab, you will be able to:

- Explain the request path **DNS/client → cluster entry point → controller/proxy → host/path route → Service → EndpointSlice → Pod**.
- Distinguish a `ClusterIP` Service from Ingress and Gateway API, and identify the role of IngressClass/GatewayClass.
- Read backend status, Ingress status, or the relevant `Accepted`, `Programmed`, and `ResolvedRefs` conditions in Gateway API.
- Create a Deployment and Service with matching selectors/ports; use probes so only ready Pods enter the serving path.
- Choose Ingress **or** Gateway based on actual cluster capabilities; never assume a class named `nginx` or `istio` exists.
- Test routes using HTTP `Host` headers and, if HTTPS is enabled, verify certificates/SNI.
- Distinguish route errors, backend errors, DNS/TLS issues, controller issues, load balancer issues, and NetworkPolicies; verify after rollouts.
- Clean up the lab without deleting shared controllers, classes, DNS, or cluster-wide resources.

**Lab "PASS" definition:**

1. Deployment has 2 `Ready` Pods; Service selects Ready backends.
2. Internal access to the Service via port-forward returns HTTP `200` from nginx.
3. Ingress **or** HTTPRoute is accepted by the controller, and an HTTP request with `Host: demo.example.test` passes through the **controller's entry point** to the application.
4. Changing `Host` to an unmatched value demonstrates the request **does not enter the lab's route** (exact HTTP code depends on the controller and other routes).
5. Status/Events inspection results and verification records are captured; all lab resources are scoped and cleaned up upon completion.

## 2. Architecture and Exposure Boundaries

```mermaid
flowchart LR
    CLIENT["curl / browser"] --> DNS["DNS or entry address"]
    DNS --> EDGE["Load balancer / NodePort / proxy"]
    EDGE --> ROUTE["Ingress rule OR Gateway listener + HTTPRoute"]
    ROUTE --> SVC["Service web:80 (ClusterIP)"]
    SVC --> EPS["EndpointSlice: Ready Pods"]
    EPS --> P1["Pod web-echo A:80"]
    EPS --> P2["Pod web-echo B:80"]
    CTRL["Ingress/Gateway controller"] -. "reconciles config" .-> EDGE
    CTRL -. "reads routes and backends" .-> ROUTE
```

Three layers to keep separate:

| Layer | Function | Signals to inspect |
| --- | --- | --- |
| **Workload / backend** | Deployment maintains replicas; Pods serve HTTP; Service provides internal address and selects Pods. | Pod Ready, rollout success, EndpointSlice has endpoints, HTTP 200 via Service. |
| **Route control (control plane)** | Ingress/Gateway controller reads declarations, validates class/rules/refs, programs proxy, and reports status. | Controller exists/healthy; valid IngressClass or GatewayClass; status and Events. |
| **Entry point (data plane)** | Proxy/listener/LB accepts real requests and forwards to Service; may terminate TLS. | Reachable IP/hostname or internal entry point, correct Host/SNI, request succeeds. |

**Do not confuse `Service type: LoadBalancer` with Ingress or Gateway.** A LoadBalancer Service directly exposes a single TCP/UDP Service. Ingress and Gateway provide HTTP(S) routing rules, while the controller itself may use a LoadBalancer Service, NodePort, host networking, or cloud infrastructure to accept traffic. Thus, having a route configured without a reachable entry address is completely possible.

## 3. Preparing the Environment and Picking the Right Branch

### 3.1. Requirements

- A running Kubernetes cluster with `kubectl` connected to the right context.
- Permission to create resources in the lab namespace; requires namespace creation permission **or** an administrator has pre-created it.
- Ability to pull the nginx image from an approved registry; in air-gapped environments, use an approved equivalent image already available.
- At least enough CPU/RAM for 2 nginx Pods and, if needed, the controller's data plane.
- **Pre-existing** supported Ingress controller **or** supported Gateway controller. If neither exists, stop before creating routes and follow a platform-supported installation runbook.
- To test from an external machine, you need network/LB/port-forward reachability to the controller's entry point; the route API alone does not grant network access.

Before making changes:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl version

# Check permissions (may return "no"; if so, ask an admin for appropriate access)
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n k8s-publish-lab
kubectl auth can-i create services -n k8s-publish-lab
```

**Warning:** A context name does not prove a cluster is a test cluster. Verify the environment, change policies, and ownership before running `apply` or `delete`.

### 3.2. When to Choose Ingress vs. Gateway?

```bash
# IngressClass is a built-in API; having a class does not mean the controller is healthy
kubectl get ingressclass
kubectl get ingressclass -o yaml

# Gateway API exists only if CRDs are installed and permissions allow access
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclass
kubectl get gatewayclass -o yaml
```

| Condition observed on cluster | Choice |
| --- | --- |
| IngressClass exists with `spec.controller` pointing to a running controller supporting HTTP(S) Ingress | Choose **Branch A: Ingress**. |
| Gateway API `Gateway`/`HTTPRoute` `v1` exists, GatewayClass has `Accepted=True`, and controller supports HTTP listeners and Service routing | Choose **Branch B: Gateway + HTTPRoute**. |
| Both exist | Pick **one** branch for the lab; prefer the standard announced and supported by your platform team. |
| Neither valid class/controller exists or permissions are lacking | **Stop here**; never install controllers or cluster-wide CRDs yourself on production. |

**The Ingress API** `networking.k8s.io/v1` is built into modern Kubernetes, yet **an Ingress controller is not installed by default by Kubernetes**. Gateway API is a separately installed set of CRDs/APIs requiring a controller implementing the GatewayClass. Seeing `kubectl get gatewayclass` return `the server doesn't have a resource type` likely means CRDs are absent; `Forbidden`, on the other hand, is an RBAC issue rather than confirmation that the API is missing.

When selecting a class, know the exact name and maintained controller version. A controller might support Ingress but not Gateway API, or only support a subset of Gateway features. Do not assume every Gateway API field or filter is implemented by your current controller.

## 4. Common Step: Creating Namespace, Deployment, and Service

Both branches share the **same backend**. Create only your own dedicated lab namespace:

```bash
kubectl create namespace k8s-publish-lab
kubectl get namespace k8s-publish-lab
```

If the namespace already exists, **do not delete or claim ownership of it** without confirming it belongs to your lab. In restricted clusters, ask an administrator to pre-create an approved namespace.

### 4.1. Manifest `workload.yaml`

Save the content below to `workload.yaml` on your lab machine. It contains one Deployment with 2 replicas and one `ClusterIP` Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-echo
  namespace: k8s-publish-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-echo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web-echo
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 500m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: k8s-publish-lab
spec:
  type: ClusterIP
  selector:
    app: web-echo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Explanation:

- Both Pods carry label `app: web-echo`, and the Service selects that exact label. Mismatched labels leave the Service without backends.
- Service `port: 80` is the port **referenced by Ingress/HTTPRoute**; `targetPort: http` maps to the container's named port `http` (port 80).
- The readiness probe on `/` keeps unready Pods out of the Service. Real applications should use dedicated readiness endpoints rather than equating a homepage HTTP 200 with full business readiness.
- `nginx:stable-alpine` works well for illustration, though its tag content can change over time. Production should pin security-scanned versions/digests, configure non-root/Pod Security settings, and pull from an organization-controlled registry.
- `maxUnavailable: 0`/`maxSurge: 1` makes Deployment rolling updates cautious, though rollouts may stall if capacity is unavailable for the surge Pod.

### 4.2. Apply and Verify Backend **Before** Publishing

```bash
kubectl apply -f workload.yaml
kubectl rollout status deployment/web-echo \
  -n k8s-publish-lab --timeout=180s
kubectl get deployments,pods,services -n k8s-publish-lab -o wide
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web -o yaml
```

Expected: Deployment shows `READY 2/2`, two Pods are `Running`/Ready, Service `web` has a ClusterIP, and the EndpointSlice lists Pod addresses with `ready: true`. If Pods hit Pending/ImagePullBackOff/CrashLoopBackOff or probe failures, **fix the backend first** rather than deploying routes and blaming the controller.

**Internal check via port-forward** (terminal 1):

```bash
kubectl port-forward -n k8s-publish-lab service/web 18080:80
```

In terminal 2:

```bash
curl -i http://127.0.0.1:18080/
```

Expected: HTTP `200` status with the default nginx welcome page. Port-forwarding here proves the Service/backend works over a debug tunnel; **it does not prove Ingress or Gateway is configured**.

## 5. Branch A — Exposing via a Supported Ingress Controller

**Follow this branch only if IngressClass/controller was verified in Section 3.** If choosing Gateway, skip all of Section 5 and go to Section 6.

### 5.1. Identify the Real Class

```bash
kubectl get ingressclass
kubectl describe ingressclass INGRESS_CLASS_NAME
```

Replace `INGRESS_CLASS_NAME` with the name from your cluster. `spec.controller` indicates the controller implementation managing the class. Beyond the class existing, confirm the controller is actually running using platform-provided objects, status/logs, and operational guides. An existing IngressClass whose controller was removed **will not process traffic**.

### 5.2. Manifest `ingress.yaml`

Keep the namespace, service, and hostname unchanged. **Replace placeholder** `REPLACE_WITH_EXISTING_INGRESS_CLASS` with the actual IngressClass name:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web
  namespace: k8s-publish-lab
spec:
  ingressClassName: REPLACE_WITH_EXISTING_INGRESS_CLASS
  rules:
    - host: demo.example.test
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

Key rules:

- `ingressClassName` must reference a class handled by an active controller; never guess `nginx`, `traefik`, `alb`, or another popular name.
- `host: demo.example.test` is a lab name for Host matching. The `.test` TLD is not expected to resolve via public DNS; test using `curl -H 'Host: ...'` or controlled test hosts/DNS records.
- `pathType: Prefix` with `path: /` matches paths under this host per Ingress rules; some controllers support custom annotations/rewrites, but **this lab does not rely on them**.
- Backend port 80 is the **Service port**, not directly the Pod `containerPort`. Ingress references a Service in the same namespace.

Apply:

```bash
kubectl apply -f ingress.yaml
kubectl get ingress web -n k8s-publish-lab -o wide
kubectl describe ingress web -n k8s-publish-lab
kubectl get ingress web -n k8s-publish-lab -o yaml
kubectl get events -n k8s-publish-lab --sort-by=.metadata.creationTimestamp
```

**Do not judge success or failure solely from the `ADDRESS` column.** Local Ingress controllers may leave `status.loadBalancer.ingress` empty even while the proxy is reachable via NodePort/host port. Conversely, having an `ADDRESS` does not guarantee listeners and backends are functioning.

### 5.3. Find the Real Entry Point and Send Requests via Ingress

Depending on the controller, the entry point may be:

- The IP or DNS name of a `LoadBalancer` Service (usually in the controller's namespace).
- A node address + `NodePort`, if the platform exposes that model.
- A host port/localhost on local test clusters (e.g., kind/minikube) per the environment's integration guide.
- An internal endpoint reachable only via VPN/bastion, or `kubectl port-forward` to the **controller's proxy Service**, if policy allows.

Once you have identified `INGRESS_ENTRY` as an IP/hostname **that actually reaches the controller proxy**, run:

```bash
curl -i -H 'Host: demo.example.test' http://INGRESS_ENTRY/

# Test the / rule on the same host
curl -i -H 'Host: demo.example.test' http://INGRESS_ENTRY/health-check-demo

# Unmatched host: must not hit the lab route
curl -i -H 'Host: unmatched.example.test' http://INGRESS_ENTRY/
```

The default nginx site often returns `200` for `/` and certain static paths, whereas `/health-check-demo` on default nginx typically returns `404` because that file does not exist. **An HTTP 404 on a specific path does not automatically mean Ingress misrouted the request**: compare response bodies and backend/controller logs. Use `/` to verify basic routing, and use a path actually served by the backend to verify path rules.

If the endpoint uses a port other than 80, specify the port in the URL. When port-forwarding to the controller Service:

```bash
# Only when you know the controller Service exposes HTTP on port 80
kubectl port-forward -n CONTROLLER_NAMESPACE \
  service/CONTROLLER_SERVICE 18081:80

# Run in another terminal
curl -i -H 'Host: demo.example.test' http://127.0.0.1:18081/
```

`CONTROLLER_NAMESPACE` and `CONTROLLER_SERVICE` must come from your actual installation; there is no universal name across all controllers. Port-forwarding to `service/web` in Section 4 **bypasses Ingress**, so do not cite that result as proof the route works.

## 6. Branch B — Exposing via Supported Gateway API

**Follow this branch only if Gateway API and a supporting GatewayClass/controller were verified.** If choosing Ingress, skip all of Section 6.

### 6.1. Verify API and GatewayClass

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclass
kubectl describe gatewayclass GATEWAY_CLASS_NAME
kubectl get gatewayclass GATEWAY_CLASS_NAME -o yaml
```

At minimum, the cluster must support `Gateway` and `HTTPRoute` under `gateway.networking.k8s.io/v1`. `GatewayClass.spec.controllerName` identifies the implementation managing the class. Inspect `GatewayClass.status.conditions` for `Accepted=True`; if rejected or no corresponding controller is running, stop and resolve that before creating a Gateway.

**Permission note:** many organizations run a **shared** Gateway owned by the platform team, allowing app teams to create only HTTPRoutes. The example below creates a dedicated Gateway inside the lab namespace, so use it only when you have permission and the GatewayClass allows Gateway creation; if your organization provides a shared Gateway, point `parentRefs` to the authorized name/namespace/listener and follow `allowedRoutes`/`ReferenceGrant` rules.

### 6.2. Manifest `gateway.yaml`

**Replace** `REPLACE_WITH_EXISTING_GATEWAY_CLASS` with a supported class. This example creates an HTTP listener on port 80; the Gateway resource shares the namespace with the HTTPRoute and Service:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: web-gateway
  namespace: k8s-publish-lab
spec:
  gatewayClassName: REPLACE_WITH_EXISTING_GATEWAY_CLASS
  listeners:
    - name: http
      hostname: demo.example.test
      port: 80
      protocol: HTTP
      allowedRoutes:
        namespaces:
          from: Same
```

Explanation:

- `gatewayClassName` selects a controller. Having `Accepted=True` on a GatewayClass does not automatically guarantee every created Gateway obtains a usable network address.
- `listeners[].hostname` and `protocol/port` define which traffic the listener accepts.
- `allowedRoutes.namespaces.from: Same` permits attaching routes from the **same namespace as the Gateway**, avoiding cross-namespace grant dependencies in the lab.
- A listener existing does not mean routes are attached; you still need an HTTPRoute and valid conditions.

### 6.3. Manifest `httproute.yaml`

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: k8s-publish-lab
spec:
  parentRefs:
    - name: web-gateway
      sectionName: http
  hostnames:
    - demo.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 80
          weight: 1
```

`parentRefs.name` specifies the target Gateway; `sectionName: http` targets the listener named `http`. `hostnames` must intersect with the listener's hostname. Backend `web` references **Service port 80** in the same namespace. No `ReferenceGrant` is needed when all related resources reside in the same namespace with no cross-namespace references.

For backends in a different namespace, HTTPRoute requires `backendRefs.namespace` along with a `ReferenceGrant` in the target namespace per Gateway API rules; do not work around this by renaming Services or bypassing authorization.

### 6.4. Apply and Read Status

```bash
kubectl apply -f gateway.yaml
kubectl apply -f httproute.yaml

kubectl get gateway -n k8s-publish-lab -o wide
kubectl describe gateway web-gateway -n k8s-publish-lab
kubectl get gateway web-gateway -n k8s-publish-lab -o yaml

kubectl get httproute -n k8s-publish-lab
kubectl describe httproute web-route -n k8s-publish-lab
kubectl get httproute web-route -n k8s-publish-lab -o yaml
kubectl get events -n k8s-publish-lab --sort-by=.metadata.creationTimestamp
```

Fields and conditions to inspect:

| Location | Meaning | If failing |
| --- | --- | --- |
| `GatewayClass.status.conditions`: `Accepted` | Whether the controller accepts the class. | Wrong `controllerName`, missing controller, or unsupported class. |
| `Gateway.status.conditions`: `Accepted` | Whether the Gateway is accepted by the controller. | Check class, listener config, permissions, resources. |
| `Gateway.status.conditions`: `Programmed` | Whether the controller programmed the desired config into infra/dataplane per implementation semantics. | Check controller logs/Events, listener/LB, quotas, provisioning. |
| `Gateway.status.listeners[].conditions` | Per-listener status; pinpoints hostname/protocol/TLS issues. | Inspect condition `reason/message`, not just summary columns. |
| `Gateway.status.addresses` | Addresses published by the controller, when provided by the implementation. | If empty, inspect alternate exposure methods or address provisioning issues. |
| `HTTPRoute.status.parents[].conditions`: `Accepted` | Whether the route was accepted by the Gateway/listener. | `parentRefs`, `allowedRoutes`, hostname, listener, permissions. |
| `HTTPRoute.status.parents[].conditions`: `ResolvedRefs` | Whether backend/filter references resolved. | Wrong Service name/port, unsupported ref kind, missing `ReferenceGrant`. |

Check `observedGeneration` where present: if status still reflects an older generation, the controller may not have processed your latest edit yet. `True` conditions **do not guarantee** DNS, network reachability to the LB, firewalls, or the app itself are healthy; always send real requests.

### 6.5. Test Requests via Gateway

Retrieve the published address from `Gateway.status.addresses` or the network endpoint provided by your platform team. Set `GATEWAY_ENTRY` to an address actually reachable for the Gateway data plane:

```bash
curl -i -H 'Host: demo.example.test' http://GATEWAY_ENTRY/

# Unmatched host: must not hit the lab rule
curl -i -H 'Host: unmatched.example.test' http://GATEWAY_ENTRY/
```

If `GATEWAY_ENTRY` is an LB DNS name, you can still put that hostname in the URL and override the `Host` header for HTTP testing. If the Gateway entry uses a port other than 80 due to infrastructure mapping, adjust the URL accordingly. When testing via a shared Gateway, another route might catch the unmatched Host; the pass criterion is **not a specific fixed error code, but that it does not return `web-route`'s response**.

If the Gateway shows `Programmed=True` yet has no address or requests time out, check controller documentation on how listeners are exposed; do not randomly create a `LoadBalancer` Service pointing to unverified selectors. Each Gateway implementation manages its data plane differently.

## 7. DNS, Host, and TLS: Three Concepts Never to Conflate

This lab uses `demo.example.test` to separate **DNS resolution** from **HTTP Host matching**. When you run:

```bash
curl -i -H 'Host: demo.example.test' http://INGRESS_ENTRY/
```

Then:

1. TCP connects to `INGRESS_ENTRY` **without** querying DNS for `demo.example.test`.
2. The HTTP request carries header `Host: demo.example.test`.
3. Ingress or Gateway selects the rule/listener/route based on hostname, path, and other criteria.
4. The controller/proxy forwards the request to Service `web:80`; the Service selects a Ready endpoint.

If you want to hit `http://demo.example.test/` directly as a URL, you need matching DNS or hosts entries, network connectivity to the entry point, and infrastructure acceptance of that domain. The `.test` TLD is reserved for testing; never ask to publish public production DNS pointing to it.

### 7.1. HTTPS and Where TLS Terminates

When enabling HTTPS, the **TLS certificate** must cover the hostname the client actually uses. Clients typically send **SNI** during the TLS handshake before ever sending the HTTP `Host` header. Thus, using `curl -H 'Host: ...'` against an HTTPS endpoint serving a certificate for another name can fail **before** routing rules are even evaluated.

Create a TLS Secret **only if** you have a valid lab certificate/key for the hostname and permission to use it:

```bash
kubectl create secret tls web-tls \
  -n k8s-publish-lab \
  --cert=/path/to/demo.example.test.crt \
  --key=/path/to/demo.example.test.key
```

The file paths are placeholders. Never commit private keys to Git or logs; in production, prefer platform-managed certificate issuance and rotation tools.

### 7.2. Adding TLS to the Ingress Branch

In the same `web` Ingress from Branch A, add under `spec`:

```yaml
tls:
  - hosts:
      - demo.example.test
    secretName: web-tls
```

This is a **snippet to insert**, not a standalone manifest. Keep `rules`, `ingressClassName`, and namespace intact; update via GitOps/`kubectl apply -f ingress.yaml` per workflow. Most Ingress controllers support similar TLS configuration, though port details, HTTP→HTTPS redirects, and LB types must be checked in implementation docs.

### 7.3. Adding TLS to the Gateway Branch

In `spec.listeners` of `Gateway/web-gateway`, you can add a listener alongside the HTTP listener:

```yaml
- name: https
  hostname: demo.example.test
  port: 443
  protocol: HTTPS
  tls:
    mode: Terminate
    certificateRefs:
      - kind: Secret
        name: web-tls
  allowedRoutes:
    namespaces:
      from: Same
```

The snippet above is **one item in the `listeners` list**, not a complete Gateway YAML. To attach `HTTPRoute/web-route` to the `https` listener, update `parentRefs[].sectionName` from `http` to `https` if serving HTTPS only, or configure the route to reference the appropriate listeners per policy if keeping both HTTP and HTTPS. Inspect `Gateway.status.listeners[].conditions` and `HTTPRoute.status.parents[]` after changes. Do not assume the controller automatically redirects HTTP to HTTPS; redirects are separate policies/filters depending on implementation support.

### 7.4. Testing HTTPS with Proper SNI and Certificate Verification

If the endpoint IP is `192.0.2.10` (a documentation-range example IP, not a real address), `curl --resolve` keeps the hostname in the URL/SNI while specifying the target IP:

```bash
# Replace 192.0.2.10 with the real entry IP and use a valid CA
curl -i --resolve demo.example.test:443:192.0.2.10 \
  https://demo.example.test/
```

If the entry point is a separate LB DNS name, `--connect-to` redirects the TCP destination while preserving Host/SNI:

```bash
curl -i \
  --connect-to demo.example.test:443:LB_REAL_DNS_NAME:443 \
  https://demo.example.test/
```

Self-signed certificates require a trusted CA on the lab client or environment-specific verification options. Never treat `-k` as a production PASS criterion: it skips certificate verification, hides CA/SAN/chain errors, and does not prove HTTPS is deployed securely.

## 8. Diagnostic Matrix When Routing Fails

### 8.1. Diagnose by Layer Instead of Blindly Changing Everything

| Symptom | Suspected layer | Evidence / check | Proper direction |
| --- | --- | --- | --- |
| Pod `Pending`, Deployment `0/2 Ready` | Scheduling/workload | `describe pod`, `FailedScheduling`, image pull/CPU/memory | Resolve node capacity, image, probes; do not touch routes yet. |
| Service `web` has no Ready EndpointSlice | Service/Pod labels/readiness | `kubectl get endpointslice`, selectors, Pod Ready | Fix selector/port or readiness. |
| Service port-forward fails | Backend Service/Pod | `kubectl describe svc web`, Pod logs, EndpointSlice | Fix backend before checking edge. |
| Ingress unprocessed, `ADDRESS` empty | IngressClass/controller/exposure | IngressClass `spec.controller`, controller health, Events/LB | Select right class and entry point; do not randomly install controllers. |
| GatewayClass `Accepted=False` | Gateway controller/class | Condition `reason/message`, controller docs | Verify supported class, controller, and permissions. |
| Gateway `Programmed=False` or no address | Controller/dataplane/provisioning | Gateway/listener conditions, controller logs, LB/quota | Fix provisioning/controller; do not blame backend yet. |
| HTTPRoute `Accepted=False` | Route attachment/listener | `parentRefs`, `allowedRoutes`, hostname, namespace | Fix listener or route policy. |
| HTTPRoute `ResolvedRefs=False` | Service/backend/reference | `backendRefs.name/port`, Service existence, ReferenceGrant | Fix Service port or cross-namespace permissions. |
| TCP connection timeout/refused | Network/LB/listener/firewall | IP/DNS, port, health checks, SG/firewall/VPN | Check entry point and network path; HTTP route not even reached yet. |
| HTTP `404` or another default page | Host/path mismatch or backend 404 | Host header, path, response body, controller/backend logs | Compare rules to request and distinguish proxy 404 from app 404. |
| HTTP `502/503/504` | Backend/proxy/timeout, varies by controller | Service endpoints, Pod Ready, proxy logs, network policy | Check upstream/connectivity and timeouts; do not guess from status code alone. |
| HTTPS certificate/SNI error | TLS listener, Secret, hostname, CA | Certificate SAN/chain, listener conditions, `curl --resolve` | Use matching certificate and verification; changing Host header alone is insufficient. |
| Route works inside cluster but fails from internet | Firewall/DNS/public reachability | Network path, LB type, DNS, ingress policy, NAT | Verify approved exposure; do not open arbitrary ports. |

### 8.2. Common Investigation Commands

```bash
# Workload and backend
kubectl get pods -n k8s-publish-lab -o wide
kubectl describe deployment web-echo -n k8s-publish-lab
kubectl get service web -n k8s-publish-lab -o yaml
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl logs deployment/web-echo -n k8s-publish-lab --tail=100
kubectl get events -n k8s-publish-lab --sort-by=.metadata.creationTimestamp

# Ingress branch
kubectl describe ingress web -n k8s-publish-lab
kubectl get ingressclass

# Gateway branch, only when APIs/resources exist
kubectl describe gateway web-gateway -n k8s-publish-lab
kubectl describe httproute web-route -n k8s-publish-lab
kubectl get gatewayclass
```

When Gateway API is not installed, `kubectl describe gateway/httproute` reporting missing resource types is expected; run only the commands for your chosen branch. To inspect controller logs, first identify the exact Deployment/DaemonSet/namespace of your implementation; **no single log selector applies to all Ingress/Gateway controllers**.

### 8.3. A 5-Question Isolation Workflow

1. **Are Pods healthy?** If not, inspect image, readiness, CPU/RAM, and logs.
2. **Does the Service have backends?** If not, inspect selector, `targetPort`, and EndpointSlice.
3. **Did the controller accept the config?** Check IngressClass/controller or GatewayClass/Gateway/HTTPRoute conditions.
4. **Does the entry point actually accept TCP/HTTP(S)?** Check address, port, LB, firewall, DNS, TLS/SNI.
5. **Does the request match Host/path and reach the right backend?** Send curl with a valid Host, compare status/body/logs, and trace traffic.

Never change `ingressClassName`, Service port, DNS, TLS, and `readinessProbe` all at once. Every edit should follow one piece of evidence, followed by retesting the path.

## 9. Safer Production Rollout Practices

The lab only proves basic HTTP(S) exposure works. Exposing real applications also requires:

- **Choosing a platform-maintained and supported controller**, verifying compatible Kubernetes/Gateway API versions rather than relying on legacy names or unverified blog examples.
- **TLS by default for sensitive traffic:** valid certificates, automated renewal/rotation, cipher policies, Secret management, and desired redirects; protect proxy-to-backend connections commensurate with your threat model.
- **Limiting exposure scope:** public vs. internal load balancers, firewalls, authentication/authorization, rate limiting/WAF as needed; many such features are **policy/vendor-specific**, outside core Ingress or Gateway API defaults.
- **Least privilege:** namespace-scoped permissions to create HTTPRoutes/Ingresses; GatewayClass, shared Gateways, controllers, cluster-level CRDs, and sensitive Secrets managed by the platform team.
- **NetworkPolicy and egress:** ensure the data plane can reach backends when clusters enforce NetworkPolicy; never open all ingress/egress just to silence a `503`.
- **Backend availability:** multiple replicas, proper readiness, appropriate PodDisruptionBudgets, topology spread, resource requests/limits, and graceful termination during rollouts/drains.
- **Change control:** GitOps/IaC, staging, canary/rollouts, `observedGeneration`, health checks, and smoke tests after changes; avoid hand-editing production routes when pipelines will overwrite them.
- **Observability:** controller status, request counts, latency, `4xx/5xx`, upstream health, TLS expiration, LB availability, logs/audits, and tracing; define SLOs and alerts.

Never equate `kubectl apply` succeeding with "the app is exposed." The API Server only accepts the declaration; the controller must still reconcile it, the data plane must be reachable, backends must be Ready, and clients must send requests with the right hostname/protocol.

## 10. Competency Check Exercises

### Exercise A: Service Works Yet Ingress Returns 404

You run `kubectl port-forward svc/web 18080:80` and receive HTTP 200. Ingress was created with `host: demo.example.test`. Sending `curl http://INGRESS_ENTRY/` returns 404 from the proxy; sending `curl -H 'Host: demo.example.test' http://INGRESS_ENTRY/` returns the nginx page.

**Question:** Is the issue in the Pod, Service, or Host matching? Why is Service port-forward insufficient to prove the route?

**Answer:** Pod and Service are healthy. The first request lacked `Host: demo.example.test` so it did not match the rule; the second had the matching Host. Direct port-forward to `svc/web` bypasses the proxy/Ingress, testing only the internal backend.

### Exercise B: HTTPRoute Rejected Due to Namespace

A Gateway lives in namespace `infra` with listener `allowedRoutes.namespaces.from: Same`. An app team creates an HTTPRoute in namespace `shop` with `parentRefs.namespace: infra`; `Accepted=False`.

**Question:** Why, and what is the proper fix?

**Answer:** The listener only accepts routes in the same namespace as the Gateway. The Gateway owners must configure `allowedRoutes` with an appropriate namespace selection policy if cross-namespace routes are intended. `ReferenceGrant` primarily governs **cross-namespace resource references**—such as an HTTPRoute in `shop` pointing to a backend Service in another namespace—rather than replacing `allowedRoutes` for attaching routes to a Gateway.

### Exercise C: Gateway Accepted, HTTPRoute ResolvedRefs=False

Gateway has `Programmed=True` and listener port 80; HTTPRoute has `Accepted=True` yet `ResolvedRefs=False`. The HTTPRoute manifest sets `backendRefs: name: web, port: 8080`; Service `web` declares `port: 80, targetPort: 8080`.

**Question:** Where is the mistake?

**Answer:** HTTPRoute `backendRefs` `port` must reference **Service port 80**, not `targetPort 8080`. Change it to 80, then verify `ResolvedRefs`, EndpointSlice, and real curl requests.

### Exercise D: Gateway Has an Address Yet Curl Times Out

Gateway status shows `addresses`, Gateway/HTTPRoute conditions are healthy, Pods are Ready, and Service port-forward returns 200. Yet your laptop cannot connect to `http://GATEWAY_ENTRY/`.

**Question:** Can you conclude the backend is broken? What must you investigate?

**Answer:** No. Check whether that address is private or public, network/VPN routing, firewalls/security groups, LB health checks, port-80 listeners, NAT, and how the controller exposes the Gateway. `Programmed` indicates the controller processed the config, not that your laptop has a network path to the data plane.

### Exercise E: HTTPS Enabled, Only Host Header Changed

You run `curl -H 'Host: demo.example.test' https://LB_HOSTNAME/` and hit a certificate mismatch.

**Question:** Why can the request fail before HTTPRoute/Ingress is even evaluated? How do you test properly?

**Answer:** The TLS handshake uses the hostname in the URL for SNI and certificate verification; overriding the HTTP `Host` header does not alter TLS SNI. Use `https://demo.example.test/` paired with valid DNS, `--resolve` to the real IP, or `--connect-to` to the LB DNS, ensuring a valid certificate for the hostname and a trusted CA.

### Exercise F: Ingress Object Exists Without a Controller

A new cluster accepts an Ingress object and lists an IngressClass, yet no active proxy/controller exists and no endpoint is provisioned. The team wants to "fix it by changing the Service to LoadBalancer while keeping the Ingress."

**Question:** Will that automatically activate Ingress rules?

**Answer:** No. A LoadBalancer Service for the app opens a separate exposure path directly to the Service, **without enforcing Ingress host/path rules**. You need a platform-supported Ingress controller with a valid controller entry point, or to switch to Gateway API if the platform provides a controller for it.

## 11. Scoped Lab Cleanup

Before cleaning up, record test results, the class name used, and status/curl evidence. Then **delete only resources inside your lab namespace**, avoiding shared IngressClass/GatewayClass or controllers.

If you used Branch A:

```bash
kubectl delete -f ingress.yaml
kubectl delete -f workload.yaml
```

If you used Branch B:

```bash
kubectl delete -f httproute.yaml
kubectl delete -f gateway.yaml
kubectl delete -f workload.yaml
```

If you created `web-tls` for the lab, delete that Secret per namespace permissions and procedures:

```bash
kubectl delete secret web-tls -n k8s-publish-lab
```

Once you have confirmed **the namespace is genuinely owned by the lab and holds no one else's resources**, you may delete the namespace:

```bash
kubectl get all -n k8s-publish-lab
kubectl get ingress,gateway,httproute -n k8s-publish-lab

# Run only when this namespace was created solely for the lab and scope is verified!
kubectl delete namespace k8s-publish-lab
```

`kubectl get ingress,gateway,httproute` only works in full when Gateway API is installed; otherwise inspect Ingress separately. Also, `kubectl get all` **does not list all resource types**, so it cannot serve as the sole check before deleting a namespace. Deleting a namespace removes Secrets, ConfigMaps, PVCs, and other objects inside it; never use it as a generic cleanup step on a shared namespace.

## 12. Lab Acceptance Checklist

- [ ] Verified the right cluster/context, operator permissions, and dedicated lab namespace.
- [ ] Confirmed a controller/class actually supports **Ingress or Gateway** without guessing class names.
- [ ] Deployed Deployment `web-echo` with 2 Ready Pods and Service `web:80`.
- [ ] Observed Ready backends in EndpointSlice; Service port-forward returned HTTP 200.
- [ ] Applied **one** appropriate exposure branch: Ingress or Gateway + HTTPRoute.
- [ ] Read Ingress status/Events or GatewayClass, Gateway, and HTTPRoute conditions.
- [ ] Verified the real data plane entry point rather than inferring solely from `ADDRESS`.
- [ ] Sent HTTP with `Host: demo.example.test` through the **controller** and received the app response.
- [ ] Tested an unmatched Host and confirmed it did not enter the lab route.
- [ ] If testing HTTPS, verified Secret/cert/SNI and listener/route without using `-k` as production proof.
- [ ] Documented results, troubleshooting steps, and the difference between Service port-forward and the public route path.
- [ ] Cleaned up only lab resources without deleting shared IngressClass, GatewayClass, CRDs, or controllers.

## 13. Further Reading

- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): Ingress resource, rules, IngressClass, and controllers.
- [Kubernetes — Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/): Gateway API architecture and core resource types.
- [Gateway API — User Guides](https://gateway-api.sigs.k8s.io/guides/): GatewayClass, Gateway, HTTPRoute, listeners, conditions, and cross-namespace routing.
- [Kubernetes — Services, Load Balancing and Networking](https://kubernetes.io/docs/concepts/services-networking/): Services, DNS, networking, and traffic paths to Pods.

**Remember:** An application is successfully exposed only when **backends are healthy + route config is supported and accepted by the controller + the data plane is genuinely reachable + Host/path/TLS match the request**. Ingress and Gateway API are two ways of describing routing, not built-in proxy components present in every cluster. Always verify the class and controller before creating routes, inspect one layer at a time on failure, and clean up strictly within your ownership scope.

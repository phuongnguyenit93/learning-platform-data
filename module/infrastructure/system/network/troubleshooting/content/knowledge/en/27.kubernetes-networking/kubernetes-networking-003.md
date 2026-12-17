# Cross-Checking Selector, Port, targetPort, and EndpointSlice

A Service named `orders` returns a normal ClusterIP address, and `orders.shop.svc.cluster.local` resolves cleanly, yet HTTP requests time out or fail with `Connection refused`. The Deployment reports `3/3 replicas` and all Pods show `Running`. The on-call engineer wants to restart CoreDNS or open up NetworkPolicy immediately, without yet checking **whether the Service selector actually picks the intended Pods, whether `targetPort` matches the port the application is listening on, and whether the EndpointSlices contain eligible serving endpoints**.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module: developing the skill to identify symptoms, collect DNS/IP/routing/TCP/TLS/HTTP evidence, and analyze logs/packets to pinpoint the exact failing hop instead of changing configurations by guesswork. The central topic is **cross-checking four pieces of information**: `Service.spec.selector` → labels on the Pod → `Service.spec.ports[].port/targetPort` → `EndpointSlice.ports/endpoints`. A Service is a coordination and virtual-networking object, **not a process listening for HTTP**.

> **Convention:** Namespace `shop`, Service `orders`, Pod `orders-api-abc`, Pod IP `10.244.1.21`, ClusterIP `10.96.40.15`, and ports `80`/`8080`/`9080` are **assumed lab values**; actual networking depends on the cluster. Run read commands only in authorized namespaces. `kubectl get/describe/logs` and `kubectl exec` can expose internal addresses, metadata, or secrets from logs; limit scope and do not share sensitive data. Do not run `kubectl apply`, `patch`, `edit`, `delete`, restart Deployments, or disable NetworkPolicy just to "test" without approval.

## 1. Learning Outcomes and Path Map

After this lesson, learners will be able to:

1. Read a Service `selector` accurately and determine **which Pods are actually selected in the same namespace**, distinguishing Pod labels from Deployment/Service labels.
2. Read `port`, `targetPort`, `name`, `protocol`, and `nodePort` (if present), distinguishing the port clients call from the listener port on the backend.
3. Explain **numeric targetPort** vs. **named targetPort** and how container port names are used to resolve into actual port numbers.
4. Read `EndpointSlice`: label `kubernetes.io/service-name`, `addressType`, `ports[]`, `endpoints[].addresses`, `targetRef`, and conditions `ready`, `serving`, `terminating`.
5. Explain why `Pod Running`, `Pod Ready`, `EndpointSlice ready`, and **HTTP application ready** are related signals rather than identical ones.
6. Distinguish **control plane** issues (selector/controller/endpoint state) from **data plane** issues (Service VIP, proxy/eBPF, CNI, NetworkPolicy, routing, host firewall).
7. Isolate separate paths: **Pod → Service ClusterIP**, **Pod → Pod IP**, **Ingress → Service**, **NodePort/LoadBalancer → backend**, and DNS.
8. Build an evidence-backed incident checklist and recognize when **there is not yet enough data** to declare a root cause.

~~~mermaid
flowchart LR
    C["Client Pod\norders.shop.svc.cluster.local:80"] --> D["Cluster DNS\nService name → ClusterIP"]
    D --> V["Service orders\nClusterIP 10.96.40.15:80"]
    V --> P["Service proxy/dataplane\nselects endpoint"]
    P --> S["EndpointSlice(s)\nport 8080 or 9080\nready/serving/terminating"]
    S --> A["Pod IP 10.244.1.21\nApp listens :8080"]
    S --> B["Pod IP 10.244.2.33\nApp listens :9080"]
~~~

This diagram shows the **conceptual flow**—it does not mean an actual TCP packet "passes through the EndpointSlice API object." DNS returns an address; proxy/data plane components read Service and EndpointSlice data to program packet forwarding rules toward backend Pods. Depending on the cluster, this may use kube-proxy, an eBPF solution, or another mechanism; always verify the actual implementation deployed.

### Three Opening Questions

- **Which name/IP/port is the client calling?** `orders:80`, `orders.shop.svc.cluster.local:80`, Pod IP `:8080`, or a host/Ingress port?
- **Which backends does the Service actually select?** Inspect selector, Pod labels, EndpointSlices, and conditions **in the same namespace**.
- **Where will the packet go once selected?** Read EndpointSlice address + resolved port; check Pod listener, readiness, NetworkPolicy, and the return path.

## 2. Distinguishing Service, Pod, EndpointSlice, and Application

| Object | Example | Responsibility | What It **Does Not** Prove |
| --- | --- | --- | --- |
| **Service** | `shop/orders` | Provides a stable endpoint: DNS/ClusterIP, service ports, and backend selection | Pod process is listening or HTTP request succeeds |
| **Pod** | `orders-api-abc` | Workload with Pod IP, labels, containers, readiness, and network namespace | Pod `Running` guarantees all ports are open |
| **Selector** | `app=orders,component=api` | Selects Pods by **label set within the namespace** | Selected Pods are Ready or running the right app version |
| **Service port** | `port: 80` | Port clients use when calling Service IP/DNS | Container definitely listens on port 80 |
| **Target port** | `targetPort: http-api` | Backend port the Service forwards to, resolved if named | Name resolved or a real process is listening |
| **EndpointSlice** | One or more slices for `shop/orders` | Grouped list of endpoint addresses, ports, conditions, and metadata | Dataplane finished syncing or route/NetworkPolicy allows it |
| **Container listener** | `0.0.0.0:8080` inside Pod | Application socket accepting TCP on the Pod network | TLS/HTTP handler returns the right result |

A standard `type: ClusterIP` Service has a virtual IP **not tied to a listening process like a TCP socket on every node**; the Kubernetes proxy/dataplane maps the Service destination to Pod endpoints. Running `ss -lnt` on a node and not seeing the ClusterIP port **is not enough** to declare the Service broken.

### Full Logical Chain

~~~text
URL / request from Client Pod:
  http://orders.shop.svc.cluster.local:80/api/orders

DNS:
  orders.shop.svc.cluster.local → Service ClusterIP 10.96.40.15

Service shop/orders:
  selector: app=orders, component=api
  ports[http]: service port=80, targetPort="http-api", protocol=TCP

Pods selected by selector:
  orders-api-abc:  app=orders, component=api, PodIP=10.244.1.21
  orders-api-def:  app=orders, component=api, PodIP=10.244.2.33

Named container ports:
  Pod abc: name=http-api, containerPort=8080/TCP
  Pod def: name=http-api, containerPort=9080/TCP

EndpointSlice(s):
  10.244.1.21:8080, conditions ready=true
  10.244.2.33:9080, conditions ready=true

Data plane:
  Service 10.96.40.15:80 → selects an eligible endpoint → PodIP:backendPort
~~~

**Key point:** A Service with a **named** `targetPort` can map to **different backend port numbers** across Pods (for example during a rollout), provided the port name is declared and resolved correctly in each Pod. EndpointSlices can be grouped by those resolved ports and do not require all endpoints to share the same port number.

## 3. Reading Service YAML: Selector and Ports

This is an **assumed** Service configuration for reading practice; do not run `kubectl apply` in this lesson.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
    component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http-api
~~~

Field-by-field breakdown:

| Field | Value | Meaning |
| --- | --- | --- |
| `metadata.name` | `orders` | Service name in namespace `shop` |
| `metadata.namespace` | `shop` | Object scope; differing from client namespace requires checking DNS/FQDN |
| `spec.type` | `ClusterIP` | Service for internal cluster virtual IP via standard mechanism |
| `spec.selector` | map `app=orders,component=api` | Selects **Pods** carrying both labels |
| `spec.ports[].name` | `http` | **Service port** name; important for multi-port Services, Ingress/HTTPRoute refs, and EndpointSlices |
| `spec.ports[].protocol` | `TCP` | Service port protocol; TCP/UDP/SCTP have distinct semantics |
| `spec.ports[].port` | `80` | Port clients call on the ClusterIP |
| `spec.ports[].targetPort` | `http-api` | Backend port name to resolve on the Pod |

**If `targetPort` is omitted**, Kubernetes defaults to using the numeric value of the Service's `port` where supported. Never assume `port: 80` automatically forwards to app port `8080` when `targetPort` is missing.

### Read-Only Commands for Cross-Checking

~~~bash
# Lock namespace and object, avoiding accidental lookup in default namespace:
kubectl -n shop get service orders -o wide
kubectl -n shop describe service orders
kubectl -n shop get service orders -o yaml

# Extract only port and selector fields in JSON output:
kubectl -n shop get service orders -o jsonpath='{.spec.selector}'
kubectl -n shop get service orders -o jsonpath='{.spec.ports}'
kubectl -n shop get service orders -o jsonpath='{.spec.clusterIP}'
~~~

Quoting/escaping rules for JSONPath differ across shells; the commands above illustrate typical POSIX shell/PowerShell syntax. YAML outputs can include `annotations` or internal IPs; share only the required fields. `kubectl describe service` summarizes endpoints, but **does not replace reading all EndpointSlices** when debugging multiple port/address/condition groups.

### Do Not Confuse Service Port with Container Port

Client calls:

~~~text
orders.shop.svc.cluster.local:80
                |
                v
Service.spec.ports[].port = 80
                |
                v
Service.spec.ports[].targetPort = "http-api"
                |
                v
Pod container port named http-api = 8080 or 9080
~~~

If requests fail, locate the **link between steps**. Changing `Service.port` from 80 to 8080 when the app listens on 8080 is **unnecessary** and can break clients/Ingress calling `:80`. Valid fixes (if truly misconfigured) must follow the API contract and deployment plan, never guesswork.

## 4. Selector: Selects Pods by Labels, Not by Pod Name

Service `spec.selector` is a key-value label map: with `app=orders` and `component=api`, a Pod must carry **both** matching labels simultaneously. Standard Service selectors **are not regex**, do not match Deployment/Pod names, do not filter by container image tag, and do not support complex `matchExpressions` like some other Kubernetes selectors.

~~~bash
# List Pods in shop that the Service selector actually targets:
kubectl -n shop get pods -l app=orders,component=api -o wide --show-labels

# Inspect labels/phase/readiness of a suspect Pod:
kubectl -n shop get pod orders-api-abc --show-labels -o wide
kubectl -n shop describe pod orders-api-abc

# Read full Service selector and Pod labels to compare:
kubectl -n shop get svc orders -o jsonpath='{.spec.selector}'
kubectl -n shop get pod orders-api-abc -o jsonpath='{.metadata.labels}'
~~~

### A Single-Character Selector Typo Leaves Zero Backends

~~~text
Service selector:
  app=orders
  component=api

Actual Pod labels:
  app=order
  component=api
  version=v2

Result:
  Service does not select this Pod (orders ≠ order)
~~~

**Do not edit Pod labels right away**: compare `Deployment.spec.template.metadata.labels`, controller-managed labels, workload selectors, Helm/Kustomize, and the rollout plan. Changing labels can simultaneously cause the Service to pick wrong Pods or detach the workload controller from managing its Pods.

### An Overly Broad Selector Is Also Dangerous

~~~text
Service selector:
  app=orders

Pods:
  orders-api-v2    app=orders component=api   Ready=True
  orders-worker    app=orders component=worker Ready=True
~~~

The Service can select **both the worker and the API** in the same namespace even though the worker does not listen on the HTTP port. This is a common cause of **intermittent/ratio-based failures**: requests succeed when routed to the API Pod and time out/refuse when routed to the worker Pod.

When debugging, ask not only "which Pods does the selector return?" but also **"does it select extra unintended Pods?"** Do not look only for empty endpoints; the endpoint set may be **full yet include the wrong backend type**.

### Deployment Labels Differ from Pod Labels

- `Deployment.metadata.labels` describes the **Deployment object**; a Service **does not directly select a Deployment**.
- `Deployment.spec.selector` lets the controller identify Pods belonging to the Deployment; it is not `Service.spec.selector` even if they use matching labels.
- `Deployment.spec.template.metadata.labels` are the labels applied to **Pods created from the template**; check each Pod's actual labels after admission/mutation.
- A Pod with `status.phase=Running` can still be **`Ready=False`** and ineligible as a normal endpoint.

### Namespace Is a Firm Boundary

A Service selector matches **Pods in the Service's own namespace**. `shop/orders` does not select `default/orders-api` just because labels match. Clients in other namespaces can call FQDN `orders.shop.svc.cluster.local`, yet **that does not widen the selector scope**.

## 5. port, targetPort, Named Port, and containerPort: Step-by-Step Mapping

Do not read only `kubectl get svc` and guess the app port. Separate **three places**:

1. **Service port** — `spec.ports[].port` is the port where the Service accepts requests.
2. **Target port** — `spec.ports[].targetPort` is the backend port to use, either a number or a name.
3. **Actual listener** — the TCP/UDP socket inside the Pod/process namespace; it is not created automatically just because Pod YAML lists `containerPort`.

### 5.1. Numeric targetPort

~~~yaml
# Illustration: Service for an application listening on TCP 8080
spec:
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

In this config, clients call **`orders:80`** and Service traffic reaches an eligible backend at **`PodIP:8080`**. A numeric `targetPort: 8080` **does not require** `containerPort: 8080` to be declared in the Pod spec for a TCP socket to listen; with a number, the dataplane forwards to the configured port number. Still, **the app must actually listen on port 8080**, and NetworkPolicy/routing must permit it.

Example Pod:

~~~yaml
spec:
  containers:
    - name: api
      image: example/orders-api:v2
      ports:
        - name: http-api
          containerPort: 8080
          protocol: TCP
~~~

Declaring `containerPort` provides metadata for Kubernetes and referencing (such as named ports); it **does not open a socket or publish a host port**.

### 5.2. Named targetPort

Service:

~~~yaml
spec:
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http-api
~~~

Two Pods from two application versions can declare:

~~~yaml
# Pod version A:
containers:
  - name: api
    ports:
      - name: http-api
        containerPort: 8080
        protocol: TCP

# Pod version B (same port name, different number):
containers:
  - name: api
    ports:
      - name: http-api
        containerPort: 9080
        protocol: TCP
~~~

These are **two illustrative snippets from two different Pods**, not one `containers` array in the same Pod spec. Kubernetes can resolve `targetPort: http-api` to `8080` for Pod A and `9080` for Pod B based on the matching named container port. This is helpful during rollouts, **but works only when the port name exists, the protocol matches, and the application actually listens on the corresponding port number**.

| Config Mistake | Possible Symptom | Proper Check |
| --- | --- | --- |
| `targetPort: 8080` while app listens on `9090` | Endpoint IP may exist yet TCP refused/timeout | Service port + Pod socket + EndpointSlice backend port |
| `targetPort: http-api` while Pod only declares `name: http` | Target port name cannot resolve for that Pod as expected | Pod container `ports[].name` and EndpointSlice `ports[]` |
| Name `http-api` matches, Pod port number changes A→B | Multiple slices with different backend ports may exist | Read **all** EndpointSlices of the Service |
| Service port 80 and backend 8080 | **Normal**, not necessarily a mismatch | Client must call `Service:80`, not `Service:8080` |
| Service port name `http`, targetPort name `http-api` | **Two different kinds of names**, allowed to differ | `spec.ports[].name` ≠ `spec.ports[].targetPort` |
| Pod declares `containerPort: 8080` but app hasn't started | Declaration exists, listener may not | Readiness/app logs, authorized `ss`/probe |

### 5.3. Inspecting Actual Pod Configuration

~~~bash
# Container ports/name/number from a running Pod's YAML:
kubectl -n shop get pod orders-api-abc -o yaml

# Quick check from Deployment template if exact name is known:
kubectl -n shop get deployment orders-api -o yaml

# Compare full Service ports:
kubectl -n shop get service orders -o jsonpath='{.spec.ports}'
~~~

`containers[].ports` is a **Pod spec declaration**, not a tool checking listening ports. When authorized and the image has `ss`:

~~~bash
# Read-only command inside the API container with ss available:
kubectl -n shop exec pod/orders-api-abc -c api -- ss -lnt

# If ss is absent: check application startup logs/metrics; do not install packages.
kubectl -n shop logs pod/orders-api-abc -c api --since=10m --timestamps
~~~

If the Pod has multiple containers sharing a network namespace, a sidecar/proxy can also listen on the PodIP; `ss` can show listeners from other containers in the same namespace depending on permissions, so do not assume every listener belongs to the API container.

### 5.4. Multi-Port Services

~~~yaml
spec:
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: http-api
      protocol: TCP
    - name: metrics
      port: 9090
      targetPort: metrics
      protocol: TCP
~~~

When a Service has multiple ports, **each Service port's `name` must be unique** per Kubernetes rules. `metrics` in `targetPort` can resolve from Pod container port name `metrics`, yet that does not mean every API Pod exposes a metrics port. When debugging, pick the **exact Service port name** and read the **corresponding `EndpointSlice.ports[]`**, avoiding confusion between `http:80` and `metrics:9090`.

### 5.5. Protocol Cannot Be Ignored

TCP, UDP, and (where supported) SCTP are distinct protocols; **`port: 53/TCP` does not substitute for `53/UDP`**. A Service may expose both TCP and UDP on the same port number with appropriate port names. `EndpointSlice.ports[].protocol` must be checked against `Service.spec.ports[].protocol`; a `curl` probe only tests TCP/HTTP, not UDP DNS or QUIC/HTTP3. `appProtocol` is an application protocol hint and **does not create a listener or validate TLS**.

## 6. What Is an EndpointSlice, and Why Not Inspect Legacy Endpoints Alone?

An **EndpointSlice** in API group `discovery.k8s.io/v1` describes a group of backend endpoints for a Service by address, port, protocol, and conditions. A Service can have **multiple EndpointSlices** due to endpoint count, IPv4/IPv6 families, port mappings, or controller behavior. EndpointSlices update and distribute backend state more efficiently than relying on one giant Endpoints list.

For a selector-based Service, the **EndpointSlice controller** normally watches the Service, Pod labels, addresses, readiness, and named ports to create and manage slices. For a **selectorless** Service, endpoints may be managed by another operator/controller and do not necessarily map to Pods.

### 6.1. Commands Using the Right Namespace and Service Label

~~~bash
# List EndpointSlices linked via the Service label:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o wide

# Read YAML of ALL related slices, not just the first slice:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml

# To inspect a specific verified slice:
kubectl -n shop describe endpointslice orders-abcde

# Compare Service config:
kubectl -n shop get svc orders -o yaml
~~~

`orders-abcde` is an example slice name placeholder; obtain the real name from `kubectl get`. Label `kubernetes.io/service-name=orders` is the standard link from EndpointSlices to a Service; a Service can have **multiple slices with the same label**, so **never use `head -1`, just the first line, or a single slice** as proof of all backends.

### 6.2. Abbreviated EndpointSlice YAML

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abcde
  namespace: shop
  labels:
    kubernetes.io/service-name: orders
    endpointslice.kubernetes.io/managed-by: endpointslice-controller.k8s.io
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
    appProtocol: http
endpoints:
  - addresses:
      - 10.244.1.21
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: orders-api-abc
    nodeName: worker-1
~~~

This is a **simplified illustrative YAML** following the common API structure, not a full dump. Label `endpointslice.kubernetes.io/managed-by` shows the recorded controller/actor managing the slice; the controller value may differ for an operator or custom controller. Do not manually edit controller-managed EndpointSlices: the controller can overwrite them and data plane behavior may oscillate.

### 6.3. How to Cross-Check Each Field

| Field | How to Read | Not Enough to Conclude |
| --- | --- | --- |
| `metadata.namespace` | Slice resides in the related Service's namespace | Endpoints from another namespace exist for Service selector |
| `labels["kubernetes.io/service-name"]` | Label-based Service association | Label alone means every endpoint is valid |
| `endpointslice.kubernetes.io/managed-by` | Controller/actor managing the slice | Slice is definitely standard-controller managed or always synced |
| `addressType: IPv4/IPv6` | Address family of endpoint addresses | Service/clients can use both stacks |
| `ports[].name` | **Service port name** reflected in the slice | That this is the `targetPort` name inside the Pod |
| `ports[].port` | **Resolved backend port number** for endpoints in the slice | That this is the port clients call on the Service VIP |
| `ports[].protocol` | Transport protocol for the backend | TCP and UDP are equivalent |
| `ports[].appProtocol` | Protocol hint if declared | Actual TLS/HTTP is ready |
| `endpoints[].addresses[]` | Backend endpoint IP/address | Address is reachable or socket is listening |
| `endpoints[].targetRef` | Reference to an object such as a Pod if present | Custom-controller endpoints always include `targetRef` |
| `endpoints[].nodeName` / `zone` | Node/zone metadata if populated | Real clients are allowed to select that endpoint under traffic policy |
| `endpoints[].conditions` | Endpoint readiness/serving/termination state | Application returns 200 on all paths |

**Key takeaway:** `EndpointSlice.ports[].name: http` matches the **Service port name** `http`. `EndpointSlice.ports[].port: 8080` is the **resolved numeric backend port**. `Service.spec.ports[].targetPort: http-api` is the **port name looked up on the Pod**. All three values can differ completely and still be valid.

### 6.4. Multiple Slices with Different Backend Ports During Rollout

~~~text
Service shop/orders:
  name=http, port=80, targetPort=http-api

EndpointSlice orders-old:
  ports: [{name: http, protocol: TCP, port: 8080}]
  endpoints: [{addresses: [10.244.1.21], ready: true}]

EndpointSlice orders-new:
  ports: [{name: http, protocol: TCP, port: 9080}]
  endpoints: [{addresses: [10.244.2.33], ready: true}]
~~~

This can be normal operation when old Pods declare `http-api:8080` and new Pods declare `http-api:9080`. **Do not assume two EndpointSlices are duplicates or that one is wrong.** When errors affect only a fraction of requests, match **backend Pod IP:port** against the actual app and logs on each version.

## 7. Ready, Serving, and Terminating: Which Endpoints Are Actually Selected?

A Pod with `status.phase=Running` only indicates the container process lifecycle is running per Pod phase definitions; it **is not equivalent** to `Ready=True`. Readiness probes and Pod conditions govern eligibility to receive traffic under controller logic, alongside exceptions such as `publishNotReadyAddresses`.

### Reading States Together

~~~bash
# READY column, IP, NODE; do not look only at STATUS Running:
kubectl -n shop get pods -l app=orders,component=api -o wide

# Conditions and probe failures for a specific Pod:
kubectl -n shop describe pod orders-api-abc
kubectl -n shop get pod orders-api-abc -o yaml

# Endpoint conditions across all slices:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml

# Service setting that can affect endpoint readiness marking:
kubectl -n shop get svc orders -o jsonpath='{.spec.publishNotReadyAddresses}'
~~~

| Condition | Primary Meaning | Proper Use |
| --- | --- | --- |
| **Pod `Ready=True`** | Required readiness conditions for the Pod have passed as defined | Does not guarantee the data plane synced immediately or business URLs work |
| **EndpointSlice `ready=true`** | Endpoint is reported ready under standard API semantics | Dataplane/NetworkPolicy/firewall can still block it |
| **`serving=true`** | Endpoint is able to serve per reported condition, useful when terminating | Does not prove every request succeeds |
| **`terminating=true`** | Endpoint is undergoing termination | Check policy/draining; do not assume normal selection |
| **`ready=false`** | Endpoint is not reported ready for normal routing | Do not conclude app is dead; probe could be misconfigured or draining |
| **Condition absent/`null`** | Value unpublished/unknown per field semantics | Do not coerce to `false` unless specific logic specifies it |

Normally, `ready` approximates **`serving && !terminating`** for compatibility; terminating endpoints are commonly marked `ready=false`, though `serving` may remain true during draining. However, **`publishNotReadyAddresses=true` is an exception to check separately**, and how proxies/dataplanes use `serving`/`terminating` depends on features, versions, and traffic policies. Never state absolutely "a `ready=false` endpoint never receives traffic" across all configurations.

### 7.1. Why Can Pods Be Running While Endpoints Are Not Ready?

- Readiness probe fails because the app has not started dependencies, uses the wrong port/path, gets TCP refused, or returns a non-passing HTTP status.
- Pod is terminating/draining; EndpointSlice updates conditions before the container exits.
- Pod `Ready=False` due to a readiness gate or an unready container, even while phase stays Running.
- Abnormal node/Pod conditions, incomplete networking, or CNI/sandbox errors.
- EndpointSlice controller has not synced instantaneously; **the control plane is eventually consistent**.

If all endpoints are `ready=false`, look first for **readiness probe failures, rollout/lifecycle events, and EndpointSlice conditions** before changing DNS. Service DNS can still return the ClusterIP normally **even when zero ready backends exist**.

### 7.2. Do Not Loosen a Readiness Probe Just to "Turn Endpoints Green"

Readiness reflects the application's ability to handle traffic; removing a probe or weakening it can send traffic to an unready Pod. When a misconfigured probe is found, verify **actual port, path, HTTP/HTTPS scheme, startup timing, dependency policy**, logs, and business requirements; deploy changes via review/rollback rather than forcing readiness during an investigation.

## 8. Checking the One-to-One Relationship Between Service, Pod, and EndpointSlice

Effective diagnosis follows the **chain of evidence**, not guesswork from a single snapshot:

~~~text
Service metadata.namespace == "shop"
  └─ Service.spec.selector = {app=orders, component=api}
       └─ Pod metadata.labels must satisfy selector
            ├─ Pod IP / phase / Ready conditions
            └─ Pod spec.containers[].ports name=http-api, number=8080
                  └─ App actually listens on PodIP:8080 (or 0.0.0.0:8080)

Service.spec.ports[name=http]:
  port=80, targetPort=http-api, protocol=TCP
       └─ EndpointSlice label kubernetes.io/service-name=orders
            ├─ ports[name=http, port=8080, protocol=TCP]
            ├─ endpoints[address=PodIP, targetRef=Pod]
            └─ conditions[ready/serving/terminating]
                  └─ Dataplane receives backend → route / NetworkPolicy / TCP
~~~

| Comparison | PASS Means | If FAIL, What to Check? |
| --- | --- | --- |
| Service selector ↔ Pod labels | That Pod belongs to the target label set | Wrong/missing label, Pod template label, wrong namespace |
| Pod IP ↔ EndpointSlice addresses | Slice points to the expected Pod address | Pod recreate/rollout, stale endpoint, custom controller, dual-stack |
| Pod named port ↔ Service targetPort | Name/number resolves coherently | Wrong name, wrong container port metadata, protocol mismatch |
| Service port name ↔ EndpointSlice port name | Matches the named Service port | Multi-port Service or mismatched slice/Service port |
| Backend port ↔ app listener | Real socket can accept requests on PodIP:port | Loopback bind, process crash, sidecar proxy, firewall |
| Pod readiness ↔ slice conditions | Endpoint reported eligible per design | Probe, termination, `publishNotReadyAddresses` |
| EndpointSlice ↔ dataplane | Proxy/router holds valid backend | kube-proxy/eBPF/CNI, policy, route, propagation lag |

**Inspect both omissions and extra inclusions:** a Service might miss a Pod it should select, or include **a Pod it shouldn't** because of a broad selector. Incidents like "50% of requests failed" during rollouts often stem from a mixed endpoint set; checking only endpoint count is not enough.

## 9. A Correct Service DNS Answer Does Not Guarantee Backends Exist

A full Service name normally has the form:

~~~text
orders.shop.svc.cluster.local
   |      |   |       |
Service  NS  svc   cluster DNS domain (cluster-dependent)
~~~

`cluster.local` is a **common default**, not an immutable domain across every cluster. A client Pod in the same namespace can use short name `orders`; a client in another namespace normally uses `orders.shop` or the FQDN matching search domains and resolver config.

### 9.1. Separate Name Resolution from Packet Forwarding

~~~text
1. Client queries orders.shop.svc.cluster.local
2. DNS returns 10.96.40.15 (ClusterIP) for a matching ClusterIP Service
3. Client sends SYN to 10.96.40.15:80
4. Dataplane forwards to a valid EndpointSlice backend: PodIP:targetPort
5. TCP SYN-ACK or RST / timeout is observed
6. TLS/HTTP/gRPC starts if TCP succeeds
~~~

A Service DNS A/AAAA record **does not directly depend on having ready endpoints** in standard ClusterIP setups. Thus you can see simultaneously:

~~~text
DNS orders.shop.svc.cluster.local → 10.96.40.15   (succeeds)
EndpointSlices of orders → endpoints=[], or ready=false
TCP connect orders:80 → fails per dataplane/implementation
~~~

**Do not restart CoreDNS** merely because TCP connect fails after the name resolved properly. Check backend readiness and the dataplane first.

### 9.2. Read-Only Tests from the Right Client Namespace

~~~bash
# Identify ClusterIP and ports:
kubectl -n shop get svc orders -o wide

# If client Pod has DNS tools:
kubectl -n shop exec pod/web-abc -- getent hosts orders.shop.svc.cluster.local

# If client Pod has curl:
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://orders.shop.svc.cluster.local:80/health

# DNS config provided by kubelet/container runtime, when readable:
kubectl -n shop exec pod/web-abc -- cat /etc/resolv.conf
~~~

`web-abc` and `/health` are examples. A distroless container may lack `getent`, `curl`, or `cat`; missing-binary errors are completely different from network failures. Do not inject tools or create privileged debug Pods without permission. When available, use application-side DNS/TCP diagnostics or an organization-approved debug environment.

### 9.3. HTTP Errors Differ from TCP Connection Errors

| Observed Result | Layer Already Known | Investigation Direction |
| --- | --- | --- |
| `NXDOMAIN`/fails to resolve | Name resolution | Namespace/FQDN, Service existence, CoreDNS/resolver, search path |
| DNS returns right ClusterIP, TCP refused | DNS returned IP, TCP did not establish | Backend port/listener, no endpoints/data plane reject, TCP RST |
| DNS returns right ClusterIP, TCP times out | DNS likely OK; SYN/SYN-ACK did not complete | Ready endpoints, routing, NetworkPolicy, proxy, return path |
| TCP established, TLS cert name mismatch | Transport succeeded, TLS identity error | SNI, certificate SAN, CA, URL/ingress hostname |
| TLS succeeded, HTTP `404` | HTTP response received from a component | URL/virtual host/route, app/proxy logs |
| HTTP `503` | Error response from an L7 component | App readiness, proxy/Ingress upstream, no healthy targets |
| gRPC `UNAVAILABLE` | RPC failed per gRPC | Transport, proxy/backend, request logs, deadline/retry context |

These results do not identify the **sole component** emitting the error: TCP RST can come from endpoint, proxy, or firewall; HTTP 503 can come from Ingress or app. Inspect packets/logs to determine **who actually generated the response or reset**.

## 10. Service Types and Three Port Kinds on External Paths

| Service Type | Typical Path Used | What to Read |
| --- | --- | --- |
| **ClusterIP** | In-cluster client → ClusterIP:`port` → endpoint PodIP:`targetPort` | `spec.clusterIP`, `ports[]`, EndpointSlices |
| **NodePort** | Client to NodeIP:`nodePort` → Service backend | `nodePort`, node address, firewall, trafficPolicy, endpoints |
| **LoadBalancer** | Client to LB address → ingress/node/dataplane → Service/backend | `status.loadBalancer.ingress`, `type`, `externalTrafficPolicy`, cloud/provider controller |
| **ExternalName** | DNS CNAME to external name; no ClusterIP-style proxy | `spec.externalName`, DNS target/TLS hostname, requires no Pod selector |

### 10.1. Service with port, targetPort, and nodePort

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-public
  namespace: shop
spec:
  type: NodePort
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: http-api
      nodePort: 30080
      protocol: TCP
~~~

~~~text
Inside cluster:
  Client Pod → orders-public.shop.svc:80 → PodIP:8080/9080

From outside (subject to routing/policy to Node):
  Client → NodeIP:30080 → PodIP:8080/9080
~~~

**`nodePort` is not `targetPort`.** Do not test `NodeIP:8080` just because the backend listens on 8080 unless a separate host port is configured. Conversely, `NodeIP:30080` is not guaranteed reachable if host firewalls, cloud security groups, network routing, or traffic policies disallow it.

### 10.2. LoadBalancer and externalTrafficPolicy

With `type: LoadBalancer`, Kubernetes or a cloud/provider implementation may provision an external load balancer. `kubectl get svc` shows `EXTERNAL-IP` or `status.loadBalancer.ingress`, which is **control plane state**, not proof of target health, security groups, or TCP return paths. When `externalTrafficPolicy: Local` is set, a node receiving traffic normally selects **local** endpoints only; a node without local eligible backends may not serve that traffic per platform health/routing behavior.

### 10.3. Ingress Normally References the **Service Port**, Not targetPort

Abbreviated Ingress backend example:

~~~yaml
backend:
  service:
    name: orders
    port:
      name: http
~~~

Or:

~~~yaml
backend:
  service:
    name: orders
    port:
      number: 80
~~~

Here `name: http` references **`Service.spec.ports[].name`**, while `number: 80` references **`Service.spec.ports[].port`**. They are **not** `targetPort: http-api` and **do not** use container port number `8080` when the Service port is 80. In Gateway API `HTTPRoute/backendRefs`, the port field is also normally the **backend Service port**; verify the exact API schema/controller in use.

Calling through Ingress/HTTPRoute adds hops for **hostname/Host header, TLS termination, routing rules, upstream connection, and mTLS**. A valid Service port does not guarantee Ingress paths or virtual hosts are right.

## 11. Headless, ExternalName, and Selectorless Services

Not every Service follows the regular ClusterIP pattern "DNS name → VIP → kube-proxy selects Pod."

### 11.1. Headless Service

A Service with `spec.clusterIP: None` is **headless**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-peers
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: http-api
~~~

DNS for a headless Service normally returns **backend endpoint addresses** subject to DNS/readiness conditions and configuration, rather than an intermediate ClusterIP VIP. This changes how load distribution works: the client/DNS library chooses the endpoint, making TTL, caching, and stale addresses much more critical.

**Do not look for a virtual ClusterIP to conclude a headless Service is broken**, because `clusterIP: None` is by design. Read EndpointSlices, DNS answers, and actual client destination connections. With StatefulSets, stable Pod DNS names may involve a headless Service and subdomain/hostname; inspect both objects and Pod readiness.

### 11.2. ExternalName Service

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: external-orders
  namespace: shop
spec:
  type: ExternalName
  externalName: orders.example.test
~~~

With `ExternalName`, DNS normally returns a **CNAME** pointing to the external name; the Service **does not proxy packets to a ClusterIP/EndpointSlice via the usual selector model**. When a client calls `https://external-orders.shop.svc`, **TLS hostname verification checks the name the client used**, so a certificate for `orders.example.test` may not match the Service alias. That is a **TLS identity mismatch**, not necessarily broken DNS.

### 11.3. Selectorless Service

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: external-db
  namespace: shop
spec:
  ports:
    - name: tcp-db
      protocol: TCP
      port: 5432
      targetPort: 5432
  # No spec.selector
~~~

For a **selectorless Service**, the EndpointSlice controller by default **does not automatically discover Pods by labels**. To point the Service to externally managed backends, EndpointSlices must be created by an operator/controller or approved config with label `kubernetes.io/service-name=external-db` and valid addresses/ports. An empty/absent `selector` **does not mean "select all Pods."**

**Warning:** A selectorless Service can have endpoints that do not reference a Pod, so `targetRef` may be absent and searching Pod labels returns nothing. Avoid creating arbitrary EndpointSlices or directly editing controller-managed slices during troubleshooting; they belong to orchestration and impact the data path.

### Comparison Table

| Case | `clusterIP` | EndpointSlice/Selector | DNS/Path to Check |
| --- | --- | --- | --- |
| ClusterIP + selector | Has standard VIP | Controller creates slices from selected Pods | DNS VIP → dataplane → backend |
| Headless + selector | `None` | Controller may create slices from Pods | DNS endpoint addresses → client picks Pod |
| ExternalName | Does not follow standard VIP model | Does not select Pods via selector | CNAME/external DNS, TLS hostname |
| Selectorless Service | Depends on Service config | EndpointSlices must have proper manager if endpoints are used | Check endpoint addresses/ports and controller ownership |

## 12. Traffic Policy, Locality, and Why a Slice Has Backends Yet a Node Picks None

An EndpointSlice containing a `ready=true` endpoint **does not guarantee every node/client is allowed or will route traffic to it**. Service policies and dataplane implementations can restrict eligible backends by node, zone, address family, or traffic class.

| Setting/Phenomenon | Possible Effect | What to Check |
| --- | --- | --- |
| `internalTrafficPolicy: Cluster` (common) | Internal traffic can target cluster-wide endpoints per policy | Ready endpoints, routing/CNI, and Service proxy |
| `internalTrafficPolicy: Local` | Clients on a node may be served only by **eligible local endpoints** | Client node, endpoint `nodeName`, policy/version |
| `externalTrafficPolicy: Local` | External traffic arriving at a node normally selects local endpoints only | LB/NodePort target node, local backend count/health |
| `trafficDistribution`/topology hints (where supported) | May prefer endpoints by topology/zone per implementation/version | EndpointSlice hints, node labels, proxy behavior |
| `sessionAffinity: ClientIP` | Client can stick to a backend for a window | Actual backend, affinity timeout, session/connection reuse |
| Dual-stack Service | IPv4/IPv6 endpoints split by `addressType` | `ipFamilies`, `clusterIPs`, client IPv4/IPv6 capability |
| Pod/endpoint terminating | Routing/draining follows conditions/policy | `ready/serving/terminating` and lifecycle timestamps |

### Example: `internalTrafficPolicy: Local`

~~~text
Client Pod is on worker-3
Service orders:
  internalTrafficPolicy: Local
EndpointSlice:
  10.244.1.21:8080  nodeName=worker-1  ready=true
  10.244.2.33:9080  nodeName=worker-2  ready=true
worker-3:
  No ready orders endpoint on this node
~~~

When this policy is enforced, a client on `worker-3` **may have zero eligible internal backends**, even though the Service's cluster-wide EndpointSlices are non-empty and requests from other nodes succeed. The investigation must compare **client node and endpoint `nodeName`**, not just count cluster-wide endpoints.

### Reading Node and Policy with Read-Only Commands

~~~bash
kubectl -n shop get pod web-abc -o wide
kubectl -n shop get pods -l app=orders,component=api -o wide
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

`nodeName` in a slice may be absent for non-Pod endpoints; `zone`/hints are not always populated. Where `trafficDistribution` or policy features are unsupported, do not apply a single conclusion to every cluster. **Do not alter `TrafficPolicy` to force cluster-wide traffic** without evaluating latency, source-IP preservation, topology costs, and security.

## 13. NetworkPolicy, CNI, and Service Dataplane: When Metadata Matches Yet TCP Still Times Out

Suppose the selector matches, the EndpointSlice lists `10.244.1.21:8080` with `ready=true`, and the API Pod really listens on `0.0.0.0:8080`, yet client requests still time out. Now shift from checking **Kubernetes objects** to inspecting the **packet/data plane**.

### 13.1. Points Where Packets Can Be Blocked

~~~mermaid
flowchart LR
    C["Client Pod\nroute/source & egress policy"] --> N["CNI / veth / node datapath"]
    N --> VIP["Service ClusterIP:port\nproxy/eBPF selection"]
    VIP --> P["PodIP:targetPort\nNetworkPolicy ingress"]
    P --> S["Socket/app listener\nTCP/TLS/HTTP"]
    S -. "ACK / response return path" .-> C
~~~

Packets may be blocked by policy, routing, conntrack, MTU, node firewall, sidecar/service mesh, or the application; there is no single mechanism identical across all CNIs. In an eBPF-based kube-proxy replacement cluster, do not insist on seeing legacy iptables rules; in a kube-proxy cluster, modes and backends vary.

### 13.2. NetworkPolicy Selects Pods by Labels, Separate from Service Selector

The **Service selector** determines **backend Pod candidates** for the Service; **NetworkPolicy** determines **which ingress/egress paths are allowed** per policy and plugin implementation. A Pod can match the Service selector **and simultaneously be blocked on ingress from the client namespace**. Never use `kubectl get pods -l...` output as proof that policy allows traffic.

~~~bash
# Read policies in relevant namespaces if RBAC allows:
kubectl -n shop get networkpolicies
kubectl -n shop get networkpolicies -o yaml

# Read Pod and namespace labels (policy selectors can use both):
kubectl -n shop get pods -l app=orders,component=api --show-labels -o wide
kubectl get namespace shop --show-labels

# Inspect client Pod/namespace similarly where it actually resides:
kubectl -n shop get pod web-abc --show-labels -o wide
~~~

**NetworkPolicy only takes effect when the CNI/network plugin enforces the corresponding policy semantics.** Do not assume having a policy object means enforcement is active, or that having no policy object means no host firewall or CNI-specific policy exists. Solutions may use policy extensions outside the `networking.k8s.io/v1` API.

### 13.3. Both Ingress and Egress Can Block Traffic

A TCP request from a client Pod to `orders:80` may face the **client's egress policy**, the **API Pod's ingress policy**, and inter-node rules/firewalls. When checking:

1. Record client Pod and server Pod **namespaces/labels at the time of failure**.
2. Read policy selectors, ports/protocols, `namespaceSelector`/`podSelector`, and `ipBlock` if present.
3. Check **backend `targetPort` 8080/9080**, not only Service port 80; pre-/post-NAT policy evaluation varies by CNI/implementation.
4. If policy logs or drop metrics exist, look for the **tuple and timestamp** matching dropped packets.
5. Never disable namespace-wide policies to test without approval, as it breaks isolation.

When Service VIP-to-PodIP mapping is suspect, testing **directly to `PodIP:targetPort`** (only when authorized and tools exist) helps separate Service dataplane from Pod reachability. However, **a difference between direct PodIP and Service VIP does not by itself prove kube-proxy is broken**: routing policy, source address, mesh interception, and NetworkPolicy can differ between the two paths.

## 14. Dual-Stack, Service IP Families, and EndpointSlice addressType

In a dual-stack cluster, a Service can hold both IPv4 and IPv6 ClusterIPs, while EndpointSlices carry **`addressType: IPv4`** or **`addressType: IPv6`**. Do not expect a single EndpointSlice to mix addresses from both IP families under one `addressType`; inspect **all slices belonging to the Service**.

### 14.1. Service Fields to Read

~~~bash
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilies}'
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilyPolicy}'
kubectl -n shop get svc orders -o jsonpath='{.spec.clusterIPs}'
kubectl -n shop get svc orders -o yaml

# EndpointSlices of the same Service:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

| Field | What to Verify |
| --- | --- |
| `spec.ipFamilies` | IPv4/IPv6 families allocated to the Service per cluster capability |
| `spec.ipFamilyPolicy` | `SingleStack`, `PreferDualStack`, `RequireDualStack` per version semantics |
| `spec.clusterIPs` | List of Service IPs by family, not necessarily a single value |
| `EndpointSlice.addressType` | Address family of backends in the slice |
| `Pod.status.podIPs` | Actual IPv4/IPv6 addresses assigned to the Pod, if cluster/Pod has them |
| `Client DNS A/AAAA` | Which IP the client receives and whether it routes/supports that family |

**Caution:** A dual-stack Service does not guarantee every backend Pod holds both IP families or every node routes IPv6 properly. If DNS returns AAAA and the client prefers IPv6, inspect **IPv6 path, return path, NetworkPolicy, and ICMPv6 PMTU**; do not assume IPv4 TCP success proves IPv6 works.

### 14.2. Example Difference Between Two IP Families

~~~text
Service orders:
  clusterIPs: [10.96.40.15, fd00:10:96::40]

EndpointSlice IPv4:
  10.244.1.21:8080 ready=true

EndpointSlice IPv6:
  fd00:10:244:1::21:8080 ready=false

Client:
  A record  -> 10.96.40.15
  AAAA      -> fd00:10:96::40
~~~

If the client chooses IPv6 and the API times out, do not say DNS is broken or the app is completely dead; check the **actual address family connected**, per-family endpoint readiness, IPv6 Service dataplane, IPv6 CNI/network routes, and Pod IP/listener. These example IPs illustrate cluster structure, not actual config instructions.

### 14.3. When Service Selector Matches Yet EndpointSlice Address Does Not Belong to the Pod

Check whether the Pod was recreated, whether `Pod.status.podIP/podIPs` still matches, which controller created the slice, and the **snapshot timestamp**. With a selectorless Service, endpoints may be external addresses without a Pod `targetRef`. During rollouts, controller updates are not instantaneous; a very brief gap may reflect **eventual consistency**, so evaluate timing and duration rather than jumping to a root cause.

## 15. Repeatable Read-Only Inspection Sequence

The commands below assume Service `shop/orders`, client Pod `web-abc`, and backend Pod `orders-api-abc` exist and RBAC permits reading. **Do not run verbatim in production without confirming namespace, names, and purpose.** `kubectl get/describe` are resource-level read-only; `exec` invokes tools inside a container, so use only authorized observation commands.

### Step A — Lock Cluster, Context, Namespace, and Service

~~~bash
# Read current kubeconfig context only; do not switch clusters:
kubectl config current-context

# Check server/version if RBAC allows:
kubectl version

# Inspect Service in the right namespace:
kubectl -n shop get svc orders -o wide
kubectl -n shop get svc orders -o yaml
~~~

A common mistake is reading the **right name `orders` in the wrong cluster or namespace**, especially staging vs. prod. Do not run `kubectl config use-context` to switch environments unless instructed; verify the session context and log it in the report.

### Step B — Compare Service Selector Against Real Pods

~~~bash
kubectl -n shop get svc orders -o jsonpath='{.spec.selector}'
kubectl -n shop get pods -l app=orders,component=api -o wide --show-labels
kubectl -n shop get deployments -o wide
kubectl -n shop get pod orders-api-abc -o yaml
~~~

**Counting the right number of selected Pods is not enough**; verify each Pod's role, version, hostname/node, PodIP, and readiness. If they do not match the Deployment template labels, check rollout/events before editing anything.

### Step C — Pair Service Port, targetPort, and Pod Declared Ports

~~~bash
kubectl -n shop get svc orders -o jsonpath='{.spec.ports}'
kubectl -n shop get pod orders-api-abc -o jsonpath='{.spec.containers[*].ports}'

# If server Pod has multiple containers, inspect declarations for every container:
kubectl -n shop get pod orders-api-abc -o yaml
~~~

Record **Service port name, port number, protocol, and targetPort**; locate the Pod named port with the **matching name and protocol**. If `targetPort` is numeric, verify the app actually listens on that port number; declaring `containerPort` does not substitute for probing the socket.

### Step D — Read All EndpointSlices and Conditions

~~~bash
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o wide

kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

**Note:** `kubectl get endpoints` (the legacy Endpoints API) can be truncated on very large Services and cannot express newer EndpointSlice semantics; prefer EndpointSlices for this investigation. `kubectl describe service` is useful for orientation, but **does not replace** EndpointSlice YAML when port mappings, conditions, and groups differ.

### Step E — Check Readiness, Logs, and Backend Lifecycle

~~~bash
kubectl -n shop get pod orders-api-abc -o wide
kubectl -n shop describe pod orders-api-abc
kubectl -n shop logs pod/orders-api-abc -c api --since=10m --timestamps

# Namespace events: retention and RBAC may limit visibility:
kubectl -n shop get events --sort-by=.metadata.creationTimestamp
~~~

`kubectl describe` normally prints probe failures, Pod conditions, IP, and scheduler/node events. If readiness fails, cross-check the **exact probe path/port/scheme, startup duration, and application logs**; never assume Pod Running equals Ready.

### Step F — When Permissions and Tools Exist, Check the Real Data Plane

~~~bash
# From client Pod: Service DNS then bounded TCP/HTTP connect:
kubectl -n shop exec pod/web-abc -- getent hosts orders.shop.svc.cluster.local
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health

# Backend listener (if image has ss):
kubectl -n shop exec pod/orders-api-abc -c api -- ss -lnt

# If a container has iproute2:
kubectl -n shop exec pod/web-abc -- ip route get 10.244.1.21
~~~

With `curl`, HTTP `404` or `503` is an application/proxy outcome, **not proof that packets bypassed the Service**. When testing TLS, use the hostname URL and verify cert/SNI; never disable verification to force a test pass.

### Step G — Only If CNI/kube-proxy/eBPF/NetworkPolicy Remains Suspect

~~~bash
kubectl -n shop get networkpolicies -o yaml
kubectl -n shop get pods -o wide --show-labels
kubectl get nodes -o wide
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Beyond these steps, you may need **node-level logs, CNI metrics, and packet captures near Pod and proxy**, subject to cluster permissions. Never run a privileged debug DaemonSet or modify host iptables/eBPF tables when tasked only with inspecting Service objects.

### Command Errors Are Also Data — Do Not Misread Them

| Observation Error | Reasonable Interpretation |
| --- | --- |
| `Error from server (Forbidden)` | RBAC disallows the action; **does not** prove the resource is absent |
| `NotFound` with wrong namespace | Object may reside in another namespace; check context/name |
| `Unable to connect to the server` | Kubernetes API access/credentials/network issue to API server; does not yet mean Service data plane is broken |
| `exec: "ss": executable file not found` | Image lacks `ss`; **does not** mean no listener exists |
| No EndpointSlices returned with label typo | May be wrong label filter, selectorless/empty Service, or wrong RBAC/namespace |
| Empty Pod logs | App emitted no logs on that channel/timeframe; does not prove app succeeded |

## 16. Ten Selector, Port, and EndpointSlice Diagnostic Cases

### Case A — Service Exists, DNS Works, Selector Matches 0 Pods

**Assumed symptom:** Client `web` calls `orders.shop.svc:80` and times out. Service has a ClusterIP, DNS returns `10.96.40.15`. `kubectl -n shop get pods` shows three `orders` API Pods Running.

**Evidence:**

~~~text
Service.spec.selector:
  app=orders
  component=api

Pod labels:
  app=order
  component=api

kubectl -n shop get pods -l app=orders,component=api:
  No resources found in shop namespace.

Related EndpointSlices:
  No endpoints for these Pods.
~~~

**Isolation:** `app=orders` ≠ `app=order`. The Service selector **does not select the expected Pods**; ClusterIP DNS existence does not rule this out. Check Deployment template labels and rollouts. If an operator hastily changes the selector to `app=order` and other workloads share that label, the Service could pick up the wrong backends.

**Post-approved-fix verification:** True selector matches the right Pods, EndpointSlices show ready addresses/ports, and TCP/HTTP requests succeed via the Service name. **Do not stop at `kubectl get svc`.**

### Case B — Selector Too Broad, Half the Requests Are Refused

**Symptom:** Roughly half of requests to `orders:80` succeed while the rest get `Connection refused`. Service shows `selector: {app: orders}`. The namespace has `orders-api` and `orders-batch-worker`, both carrying label `app=orders`.

~~~text
EndpointSlice:
  10.244.1.21:8080 -> API Pod, valid TCP/8080 listener
  10.244.2.44:8080 -> Worker Pod, NO TCP/8080 listener
~~~

**Isolation:** The endpoints list **is non-empty** yet includes a **non-API Pod**. If the worker passes its own readiness probe, it is still selected by the broad selector. EndpointSlice `ready` reflects Pod readiness only, not whether the worker has the Service's listener.

**Next check:** Compare `Service.spec.selector`, Pod labels, actual app listeners, and destination Pod IPs in request logs/captures. Do not just scale replicas or restart CoreDNS.

### Case C — Service Port 80, targetPort Omitted, App Listens on 8080

**Symptom:** Clients calling `orders:80` get refused. API Pod is `Ready=True` and `ss` shows listener `0.0.0.0:8080`.

~~~yaml
# Snippet of configuration mismatched with example app requirement:
ports:
  - name: http
    port: 80
    protocol: TCP
    # targetPort omitted
~~~

**Explanation:** When `targetPort` is omitted, the numeric target defaults to `port`, i.e., 80, while the app listens on 8080. Inspect the EndpointSlice/backend mapping to confirm this on the target cluster.

**Do not "fix" this by telling all clients to switch URLs to `:8080`** if the Service contract is `:80`. Fix the backend `targetPort` configuration through change control.

### Case D — Wrong Named targetPort or Port Name Changed During Rollout

**Symptom:** In the old version, Pods have `ports[].name=http-api`; the new version changes it to `name=web-http` while the Service still has `targetPort: http-api`. The new Pod is `Ready=True` under a separate probe, yet the EndpointSlice has no proper mapping for the new Pod under Service port `http`.

**Explanation:** Kubernetes resolves a **named `targetPort`** from Pod container named ports. Service port name `http` does not substitute for `targetPort: http-api`. When names mismatch, there is no basis to expect the data plane to forward traffic to the new port 9080.

**Next check:** Compare Service `targetPort` against all container `ports[].name`, Pod IPs, EndpointSlice port groups, rollout revision, and actual listeners. Never force Pod `Ready=False` just to hide a bad port mapping; fix the port name contract.

### Case E — Rollout Has Two Backend Port Numbers, Both Correct

**Symptom:** An on-call engineer sees EndpointSlice `orders-old` using `port: 8080` and `orders-new` using `port: 9080` and assumes the controller created a wrong port mapping.

**Evidence:**

~~~text
Service:
  name=http, port=80, targetPort=http-api

Old Pod:
  name=http-api, containerPort=8080, app listens 8080

New Pod:
  name=http-api, containerPort=9080, app listens 9080

EndpointSlices:
  slice-old: ports[http]=8080, endpoints=[old PodIP]
  slice-new: ports[http]=9080, endpoints=[new PodIP]
~~~

**Explanation:** This is a **valid** way named `targetPort` supports a rollout changing backend port numbers. Call it a mismatch only if a slice's `port` disagrees with the **corresponding endpoint's named port/actual listener**, or traffic hits the wrong backend.

**Next check:** Cross-check each Pod IP/`targetRef`/port and health; if errors occur only on new Pods, inspect the new version's logs, NetworkPolicy, and TLS readiness.

### Case F — Pod Running but Ready=False, Service Has No Ready Endpoints

**Symptom:** Service DNS works; Deployment container process is running, yet the app is migrating a database. Readiness probe HTTP `/ready` returns 503. EndpointSlices show addresses with `conditions.ready=false` or no ready endpoints.

**Explanation:** Pod `Running` **is not** `Ready=True`. Until the app passes readiness, controllers/dataplanes normally exclude that endpoint from regular traffic distribution. Service DNS still returns the ClusterIP; TCP timeout/refused behavior depends on the dataplane.

**Next check:** `kubectl describe pod` probe events, app startup/migration logs, `Pod Ready`, and slice conditions; check whether `publishNotReadyAddresses` is set. **Do not disable the readiness probe** to raise green endpoint counts while the dependency is unhealthy.

### Case G — Terminating Endpoint Draining, Misreading ready/serving

**Symptom:** During a rolling update, an endpoint shows:

~~~yaml
conditions:
  ready: false
  serving: true
  terminating: true
~~~

**Explanation:** The Pod is terminating yet may still serve sessions/requests needing graceful draining. `ready=false` and `serving=true` do not contradict each other; they describe different aspects of endpoint state during rollout. Whether new traffic reaches a draining endpoint depends on proxy, traffic policy, Kubernetes version, and whether other endpoints remain.

**Next check:** Pod `deletionTimestamp`, `terminationGracePeriod`, preStop/readiness logic, app drain logs, active connection count, `publishNotReadyAddresses`, and controller/proxy behavior. **Do not treat `serving=true` as proof every node picks that endpoint for new connections.**

### Case H — Global Ready Endpoints Exist, Client Node Has No Local Endpoint

**Symptom:** Client Pod on `worker-3` times out calling ClusterIP; an equivalent client Pod on `worker-1` connects fine. The Service has `internalTrafficPolicy: Local`. All ready endpoints are on `worker-1` and `worker-2`, none on `worker-3`.

**Explanation:** With a Local traffic policy, **node-local eligibility** determines routing; counting cluster-wide ready endpoints is insufficient. This is not necessarily broken CNI routing or a wrong selector, since nodes with local endpoints are served.

**Next check:** `kubectl get pod -o wide` for client/backend nodes, EndpointSlice `nodeName`, Service traffic policy, and scheduler constraints. Do not change policy to `Cluster` or scale Pods before evaluating source-IP preservation, latency, and availability goals.

### Case I — Ingress Targets Container targetPort Instead of Service Port

**Symptom:** Internal Service access `orders:80` succeeds, yet the Ingress route to `orders` reports upstream unavailable. The Ingress backend specifies `port.number: 8080`, whereas the Service only declares `port: 80`, `targetPort: 8080`.

**Explanation:** An Ingress backend references the **Service port**. The controller normally cannot find a Service port 8080 in that configuration. The backend Pod listening on 8080 does not create a Service port 8080. Depending on the controller/gateway, this may surface as 404/503 or unaccepted config.

**Next check:** Read Ingress `backend.service.port`, Service `spec.ports[]`, Ingress controller route/validation logs, and `kubectl describe ingress`; do not change `targetPort` to fix an Ingress reference mistake.

### Case J — Selectors/Ports/Slices Are All Correct, Yet NetworkPolicy Blocks

**Symptom:** From a Pod in namespace `shop`, connecting to `orders:80` succeeds; from a Pod in namespace `reports`, DNS resolves and TCP SYN leaves, yet no SYN-ACK arrives. Service selector matches, and EndpointSlices are ready pointing to listener 8080.

**Possibility:** `orders` ingress NetworkPolicy allows only specific namespaces/Pods, `reports` egress policy blocks it, or a CNI policy extension/external firewall drops it. **A timeout alone does not prove which exact policy drops traffic.**

**Next check:** Client and server namespace labels, NetworkPolicy selectors/ports/protocols, CNI enforcement logs, captures at client/server, and the return path. A policy listing `port: 80` may not match if enforcement evaluates destination backend `8080` after Service mapping; follow CNI semantics and packet path instead of guessing.

### Quick Evidence Case Comparison

| Case | Selector/Pod | EndpointSlice | Layer to Investigate First |
| --- | --- | --- | --- |
| A | Does not select intended Pods | Missing endpoints | Selector and Pod labels |
| B | Selects **extra** worker Pod | Contains wrong-role endpoints | Overly broad selector, backend listener |
| C | Selects right Pods | Backend port ≈ Service 80 instead of app 8080 | Numeric `targetPort` and listener |
| D | Pod renamed port | New Pod mapping wrong/missing | Named `targetPort` resolution |
| E | Rollout with two port numbers | Multiple slices **can be valid** | Match each endpoint to its own Pod port |
| F | Pod Running but NotReady | No eligible endpoints | Readiness/Pod lifecycle |
| G | Pod terminating | `serving=true, ready=false` | Draining and policy |
| H | Ready endpoints on other nodes | Global endpoints sufficient | `internalTrafficPolicy: Local` |
| I | Endpoints may be healthy | Slices normal | Ingress → **Service port** |
| J | Full backends | Ready, right port | NetworkPolicy/CNI/return path |

## 17. Decision Tree and Controlled Tests

~~~mermaid
flowchart TD
    A["Client cannot call orders:80"] --> B["Right cluster, namespace, Service, and port?"]
    B --> C{"DNS/Service IP correct?"}
    C -- "No" --> D["Service existence/name,\nclient DNS/SearchDomains"]
    C -- "Yes" --> E["Compare selector with Pod labels in same namespace"]
    E --> F{"Exact intended Pod set?"}
    F -- "No / over-selected" --> G["Labels, template, rollout,\nService selector"]
    F -- "Yes" --> H["Read all EndpointSlices\naddresses, ports, conditions"]
    H --> I{"Eligible endpoints and right port?"}
    I -- "No" --> J["Named/numeric targetPort,\nreadiness, termination, family"]
    I -- "Yes" --> K["Check client node/traffic policy,\nNetworkPolicy, direct PodIP"]
    K --> L{"TCP to PodIP:targetPort works?"}
    L -- "No" --> M["Listener, CNI, policy,\nroute, packet capture"]
    L -- "Yes" --> N["Service VIP dataplane,\nproxy/eBPF, affinity, policy"]
    N --> O["TLS/HTTP/gRPC, Ingress,\nbackend logs and tracing"]
    D --> P["Record knowns,\ncounter-checks, and limits"]
    G --> P
    J --> P
    M --> P
    O --> P
~~~

**The order may branch based on symptoms.** If the client reports a certificate hostname error, there is no need to assume a wrong selector when TCP/TLS already reached an endpoint; if another namespace lacks network permission due to NetworkPolicy, do not alter Pod labels when the selector is already right.

### 17.1. A/B Test: Service VIP vs. PodIP

In an authorized environment where the client container has tools:

~~~bash
# A — Call exact Service port (80):
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health

# B — Call a corresponding PodIP and targetPort (8080):
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://10.244.1.21:8080/health
~~~

If B succeeds while A fails, **there is evidence of a difference between the Service VIP path and the direct PodIP path**. Still, concluding "kube-proxy is broken" is premature: the Service might pick a **different** endpoint than the tested Pod, or `internalTrafficPolicy: Local`, session affinity, address family, or ingress/egress policy may differ. Inspect the actual chosen backend and CNI implementation.

If A succeeds while B fails, the Service may be handled via a proxy/mesh along a different path, direct PodIP may be policy-blocked, or B may hit an old Pod IP; **do not treat the two paths as completely equivalent**.

### 17.2. Port-Forward Is Not an End-to-End Service Test

~~~bash
# In an authorized lab, this illustrates port-forwarding through the API server:
# kubectl -n shop port-forward service/orders 18080:80
~~~

With `kubectl port-forward service/orders`, the tool normally **picks a target Pod and opens a stream through the Kubernetes API/kubelet**, rather than taking **the same ClusterIP Service VIP → dataplane → backend path** as a real client Pod request. Port-forward success can show one Pod/port works on a debug path, yet **does not prove DNS, kube-proxy/eBPF, NetworkPolicy, pod-to-pod routing, or Service load balancing** are healthy.

In this lesson, **do not run port-forward on real clusters** unless approved, because it opens a local access tunnel and can bypass the network path under investigation. Nor should port-forward success ever justify skipping EndpointSlices.

### 17.3. Timestamps to Correlate

| Event | Observation Point | What Does It Prove? |
| --- | --- | --- |
| Client starts DNS lookup | Client resolver/app log | Which name was queried, namespace/FQDN/search path |
| Client receives ClusterIP | Client DNS response | Only that name resolution returned an IP |
| Client sends SYN to Service IP:port | Client Pod pcap | Real TCP request left client toward virtual destination |
| Proxy/dataplane picks PodIP:targetPort | Node/CNI telemetry, conntrack/eBPF if authorized | Which backend was actually used |
| Server Pod receives SYN | Server Pod/namespace pcap | Packet reached receiver before socket |
| Server sends SYN-ACK/RST | Server pcap | TCP behavior based on listener/policy state |
| TLS ClientHello/alert | Client/server logs, pcap metadata | TLS handshake/identity/protocol stage |
| HTTP/gRPC request ID | App/proxy trace | Exact request correlation, beyond TCP connection |
| Pod readiness/EndpointSlice update | Kubernetes API watch/events (if available) | When control plane changed endpoint state |

If two pcaps from two nodes have unsynchronized clocks, **do not compute one-way latency by subtracting raw timestamps**. Use clock-sync offsets or reliable packet anchors and state the error margin. Do not use a 10:05 EndpointSlice snapshot to characterize a 10:00 failure if a rollout altered endpoints in between.

### 17.4. Classifying Statement Certainty

| Level | Example Phrasing |
| --- | --- |
| **Certain observation** | "At 10:00, Service selector is `app=orders,component=api`; only one Pod with both labels was found in namespace `shop`." |
| **Bounded observation** | "No SYN seen at receiver in 30-second pcap; capture drops and alternate paths not yet checked." |
| **Evidence-backed hypothesis** | "EndpointSlice contains a worker Pod not listening on port 8080, matching intermittent refused errors." |
| **Verified conclusion** | "After deploying the corrected selector config, slices contain only API Pods, requests to `Service:80` succeed in the same test, and refused errors no longer recur." |

Never convert "not observed" into "does not exist" when RBAC, capture filters, API server watch caches, offloading, or Pod lifecycles leave data incomplete.

## 18. Self-Assessment Exercises and Answers

| Question or Fact | Evidence-Based Answer |
| --- | --- |
| Service selector has `app=orders,component=api`; Pod has `app=orders` without `component` | **Not selected by selector**, because both labels must match |
| `Deployment.metadata.labels` has `component=api`, Pod template lacks it | Does Service select automatically by Deployment label? **No** |
| Pod is in `default`, Service is in `shop`, labels match | Does `shop` Service selector match `default` Pod? **No** |
| Pod `Running` yet `Ready=False` | Guaranteed to be an eligible endpoint? **No** |
| `Service.port=80`, `targetPort=8080` | Client calls Service **:80**, backend **PodIP:8080** |
| `targetPort` omitted | Backend target number defaults to **Service port** in standard cases |
| `targetPort=http-api`, Pod named port `web-api` | Names mismatch; check EndpointSlice resolved port and Pod spec |
| Named port `http-api` is 8080 on old Pod, 9080 on new Pod | **Can be valid**; read EndpointSlices and Pod listeners |
| Service port name `http` differs from targetPort name `http-api` | **Normal**, they serve two different roles |
| EndpointSlice `ports[].name=http, port=8080` | `http` is **Service port name**; `8080` is **backend port** |
| Pod declares `containerPort=8080` | Definitely proves app listens on that port? **No** |
| Multi-port Service lacks unique names per port | Check Kubernetes requirement for **unique port names** |
| Endpoints split across two EndpointSlices with same Service label | Can be one Service across multiple slices; read **all** |
| EndpointSlice shows `ready=true` | TCP guaranteed to succeed? **No**; socket/policy/route/dataplane still apply |
| Endpoint shows `ready=false,serving=true,terminating=true` | May be draining, **no contradiction** |
| `publishNotReadyAddresses=true` | Check readiness exception; do not assume default behavior mechanically |
| ClusterIP Service DNS has A record yet zero ready endpoints | DNS can still succeed; TCP may lack backends |
| Headless Service has `clusterIP: None` | No normal VIP; DNS can return endpoint addresses |
| ExternalName Service has `externalName` | Normally uses DNS CNAME, no default Pod selector |
| Selectorless Service selects no Pods | May use manually/operator-managed EndpointSlices |
| NodePort has `port=80,targetPort=8080,nodePort=30080` | `NodeIP:30080` differs from `ServiceIP:80` and `PodIP:8080` |
| Ingress backend port `8080`, Service only has `port=80` | Ingress port reference may be **wrong**, as 8080 is only `targetPort` |
| `internalTrafficPolicy=Local`, client node has no local endpoint | There may be zero eligible backends on that node |
| EndpointSlice `addressType=IPv6` | Does not mix IPv4 addresses into the same `addressType` |
| IPv4 endpoint Ready while IPv6 endpoint NotReady | IPv4 success does not prove IPv6 is ready |
| NetworkPolicy blocks ingress to a Ready Pod | Endpoint can still be ready; connectivity still fails |
| `kubectl port-forward svc/orders` succeeds | Does not validate client Pod's Service VIP/kube-proxy/CNI path |
| `kubectl get endpoints` omits endpoints on large Service | Prefer EndpointSlices; legacy Endpoints may truncate |
| `kubectl get endpointslices` returns Forbidden | **RBAC**, does not prove slices do not exist |
| Pod app returns HTTP 503 while TCP connects cleanly | Reached an L7 component; unlikely a CNI/Service selector gap |

### Exercise A — Find the Right Selected Pods

**Prompt:** Service `orders` in namespace `shop` has selector `app=orders,role=api`. Pod table:

| Pod | Namespace | Labels | Ready |
| --- | --- | --- | --- |
| `api-1` | shop | `app=orders,role=api` | True |
| `api-2` | shop | `app=orders,role=api,version=v2` | False |
| `worker-1` | shop | `app=orders,role=worker` | True |
| `api-3` | default | `app=orders,role=api` | True |

**Question:** Which Pods does the Service selector match? Which endpoints would normally be eligible as ready?

**Answer:** The selector matches **`api-1` and `api-2`** because they are in the same namespace and have both labels; it excludes `worker-1` (different role) and `api-3` (different namespace). Under normal conditions, **`api-1`** can serve as a ready endpoint; `api-2` is not Ready so it is not normally eligible. Still inspect EndpointSlices and any `publishNotReadyAddresses` exception to confirm current state.

### Exercise B — Identify the Three Different Ports

**Prompt:** A `type: NodePort` Service has:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http-api
    nodePort: 30080
    protocol: TCP
~~~

Pod `api-1` declares `name: http-api, containerPort: 8080` and the app listens on `0.0.0.0:8080`. Write the three IP:port pairs when clients use ClusterIP, NodePort, and backend directly.

**Answer:** In-cluster clients call **Service ClusterIP:80**; clients using the configured NodePort path call **NodeIP:30080** where policy/routing permits; the backend receives on **PodIP:8080**. `http-api` is the name used to resolve the target port, not a hostname or Service port.

### Exercise C — Named Port Changes During Rollout

**Prompt:** Service has `targetPort: web`, `port: 80`, `name: http`. Pod A declares port name `web` = 8080, Pod B declares `web` = 9080. Can `ports[].port: 8080` and `ports[].port: 9080` both appear in EndpointSlices of the same Service?

**Answer:** **Yes**, because a named `targetPort` resolves per Pod. To verify, match `EndpointSlice.endpoints[].targetRef/addresses` with each Pod IP, confirm `ports[].name=http` is the **Service port name**, and confirm each app listens on the matching port. A difference in port numbers alone does not prove an error.

### Exercise D — Distinguish No Backend from Policy Drop

**Prompt:** DNS returns ClusterIP; Service selector matches the right Pods, EndpointSlice has `ready=true` and backend `10.244.1.21:8080`. Pod app listens on `0.0.0.0:8080`. Requests from namespace `reports` time out, while requests from `shop` succeed. Can you conclude the selector is wrong?

**Answer:** **No.** Current evidence does not support a selector mismatch. Prioritize inspecting ingress/egress NetworkPolicy across namespaces, CNI enforcement, source IP, routing/return path, and packet captures from both clients; check node/trafficPolicy if nodes differ. A timeout alone does not identify which policy drops traffic.

### Exercise E — Headless and Virtual IP

**Prompt:** Service `orders-peers` declares `clusterIP: None` and has two Ready endpoints. Clients see DNS returning two Pod IPs and no VIP. An engineer suggests restarting kube-proxy because the Service is "missing a ClusterIP."

**Answer:** `clusterIP: None` is the **definition of a headless Service**, not a missing field. DNS normally returns endpoint addresses per configuration, and clients/libraries select an address to connect. Inspect endpoint readiness, ports, DNS TTL/caching, and client routing—do not assume kube-proxy is broken.

### Exercise F — Node Local Traffic Policy

**Prompt:** `orders` has `internalTrafficPolicy: Local`. EndpointSlice has two Ready endpoints on `worker-1` and `worker-2`; the client runs on `worker-3` and cannot connect. Selectors and ports are correct.

**Answer:** On `worker-3`, there may be **no eligible local endpoint** under Local policy. Check Pod `nodeName`, Service policy, actual routing/proxy behavior, and deployment placement; success from `worker-1`/`worker-2` does not contradict the failure on `worker-3`. Do not change traffic policy without reviewing topology goals.

### Exercise G — Port-Forward Misleading Conclusions

**Prompt:** `kubectl port-forward service/orders 18080:80` lets you hit a Pod and `curl localhost:18080` returns 200. Inside the cluster, a client Pod calling Service ClusterIP:80 still times out. From the port-forward result, can you conclude the Kubernetes Service data plane is healthy?

**Answer:** **No.** Port-forward uses a debug path through the Kubernetes API/kubelet to a selected Pod, not the real client's VIP/Service proxy/NetworkPolicy path. Inspect selector/EndpointSlices, Service VIP dataplane, CNI/policies, and packets from the exact client namespace.

### Exercise H — Reading Conditions When Terminating

**Prompt:** One endpoint reports `ready=false,serving=true,terminating=true`; another reports `ready=true,serving=true,terminating=false`. A learner looks only at `serving=true` on both and concludes every proxy load-balances 50/50.

**Answer:** Unfounded. `ready`/`serving`/`terminating` together describe draining state; proxies also evaluate traffic policy, availability, version, and routes. A terminating endpoint is not necessarily selected for new traffic like an active endpoint. Check **actual dataplane behavior**, connection counts, and rollout timing.

## 19. Auditable Service/EndpointSlice Investigation Report Template

A good report lets any reviewer know **when observations were taken, from which cluster/namespace, and what assumptions the conclusions depend on**. Kubernetes is dynamic: rollouts, autoscaling, rescheduling, and the EndpointSlice controller can change backends faster than you capture YAML.

### 19.1. Recording Template

~~~text
Incident ID, investigator, time and timezone:
Verbatim symptom (DNS/connection refused/timeout/TLS/HTTP/gRPC):
Client: cluster/context, namespace, Pod name+UID, node, PodIP:
Actual URL/FQDN/IP/port/protocol called by client; HTTP Host/SNI if any:
Service: namespace/name, UID, type, ClusterIP/ClusterIPs, ipFamilies:
Verbatim Service selector; Pod labels of each selected backend:
Are selected Pods missing/extra or exact? Is namespace right?
Service ports: name, protocol, port, targetPort, nodePort (if any):
Pod declared ports: container, name, containerPort, protocol:
Actual listener: PodIP/0.0.0.0/127.0.0.1, port, protocol:
EndpointSlice list: all names, service-name label, managed-by:
Each slice: addressType, ports(name/port/protocol), addresses, targetRef:
Each endpoint: Pod UID/IP, nodeName, zone, ready/serving/terminating:
Pod phase, Ready condition, readiness probe/lifecycle events:
Service publishNotReadyAddresses, sessionAffinity, traffic policies:
Node locality, topology hints, relevant IPv4/IPv6 family:
Ingress/HTTPRoute/NodePort/LoadBalancer backend Service port reference:
NetworkPolicy ingress/egress, CNI/plugin/dataplane if known:
DNS query/answer seen from exact client namespace:
TCP SYN/SYN-ACK/RST/ACK or UDP/QUIC packet evidence:
TLS ClientHello/SNI/cert SAN/CA and HTTP/gRPC request logs if relevant:
Snapshot timestamps of each object, rollout/recreate/EndpointSlice changes:
Proven cause (citing exact field/log/packet and timestamp):
Uneliminated hypotheses, missing data/RBAC/capture limitations:
Permitted next checks, risks, and owner:
Approved change, rollback, and deployment milestones:
Post-fix: selector target Pods, EndpointSlice readiness, DNS/TCP/TLS/HTTP:
Before/after error rate/p95/p99 with same client source/load:
~~~

### 19.2. Minimum Cross-Check Table for One Endpoint

| Check Point | Assumed Data | Evidence Source |
| --- | --- | --- |
| Service identity | `shop/orders`, UID `S1` | `kubectl get svc orders -o yaml` |
| Service selector | `app=orders,component=api` | `Service.spec.selector` |
| Service port | `name=http, port=80, targetPort=http-api, TCP` | `Service.spec.ports[]` |
| Selected Pod | `orders-api-abc`, matching labels, PodIP `10.244.1.21` | Pod metadata/status |
| Named port | `http-api → 8080/TCP` | Pod `spec.containers[].ports[]` |
| EndpointSlice | `orders-abcde`, `addressType=IPv4` | Slice YAML, exact Service label |
| Slice port | `name=http, port=8080, protocol=TCP` | Slice `ports[]` |
| Endpoint | `10.244.1.21`, `targetRef=Pod/orders-api-abc` | Slice `endpoints[]` |
| Conditions | `ready=true,serving=true,terminating=false` | Slice `endpoints[].conditions` |
| Listener | `0.0.0.0:8080 LISTEN` | `ss`/app metrics in exact Pod namespace |
| Client DNS | `orders.shop.svc → 10.96.40.15` | DNS query from client Pod |
| TCP/HTTP probe | TCP established; HTTP status app-dependent | Client trace and backend log |

**This data confirms a coherent mapping chain**, yet is not enough by itself to claim every request succeeds. Also check NetworkPolicy, traffic locality, dataplane version, TCP return path, and application outcomes during the actual failure window.

### 19.3. Sample Timeline When Rollout Causes Intermittent Errors

| Timestamp (Assumed) | Event | Data to Record |
| --- | --- | --- |
| **10:00:00** | Deployment v2 begins rollout | revision/image, new Pod labels |
| **10:00:10** | New Pod gets IP and `Running` | Pod UID/IP, `Ready=False`, named ports |
| **10:00:15** | Readiness turns True | Probe/log and Pod Ready timestamp |
| **10:00:16** | EndpointSlice adds new Pod | slice name, ready, resolved port |
| **10:00:18** | Client logs request timeout | URL, source Pod/node, request ID, TCP SYN, actual backend |
| **10:00:25** | Old Pod terminating | `ready=false,serving=true,terminating=true`, drain logs |
| **10:00:40** | Errors stop | Compare p95/p99, retries, all slices |

If client and control-plane node clocks are skewed, record timezone, clock status, or uncertainty bounds. **Do not assign root cause solely because Pod became Ready at 10:00:15 and a request failed at 10:00:18** without knowing which backend the packet hit and whether the dataplane had converged by then.

### 19.4. Confirmations Required Before Closing

1. Service selector matches the **intended Pod set by design**, with no extra worker/test Pods and no missing valid Pods.
2. `Service.port`/`targetPort` and named container ports match each **EndpointSlice port group**.
3. Endpoint addresses, `targetRef`s, family, and `ready/serving/terminating` align with Pod lifecycle in the target window.
4. Node locality/traffic policies, NetworkPolicy, and CNI dataplane no longer block the real request path.
5. Service DNS, TCP handshake, TLS hostname/CA (if any), HTTP/gRPC status, and request logs are verified **from the exact client source that experienced the failure**.
6. After the change, errors dropped/disappeared across **all backend versions/port groups**, not just one Pod tested via port-forward.
7. The report explicitly lists unmeasured items or RBAC gaps; never claim "end-to-end PASS" after inspecting only control-plane YAML.

## 20. Key Takeaways

**Inspecting a Service does not stop at ClusterIP and selector.** First verify whether `spec.selector` selects the right **Pod labels in the same namespace**; then compare **`Service.spec.ports[].name/port/targetPort/protocol`** against **Pod container named ports and actual listeners**. `port: 80` is the port clients call on the Service; `targetPort` specifies the backend port, either numeric or named. A `Running` Pod or a `containerPort` declaration **does not guarantee TCP/HTTP readiness**.

**EndpointSlice is the link proving which backends the Service controller published.** A Service can have **multiple slices** due to port groups, rollouts, or IP families. `EndpointSlice.ports[].name` normally matches the **Service port name**, whereas `EndpointSlice.ports[].port` is the **resolved backend port number**. `endpoints[].addresses/targetRef` and `ready/serving/terminating` must be read **alongside Pod UID/IP, readiness, and lifecycle**; do not infer from a single slice or cluster-wide endpoint count.

**DNS returning ClusterIP does not prove ready backends exist; a ready EndpointSlice does not prove packets are permitted through.** Headless, ExternalName, and selectorless Services have semantics distinct from standard ClusterIP; NodePort and Ingress reference different ports than backend `targetPort`; `internalTrafficPolicy: Local`, dual-stack, CNI/NetworkPolicy, TLS, and sidecars can cause two clients calling the same name to see different outcomes.

The reliable workflow is **confirm cluster/namespace/client URL → Service selector → Pod labels/readiness → Service port/name/targetPort → all EndpointSlices/conditions → actual listener and per-node route/policy → TCP/UDP packets → TLS/HTTP/gRPC logs → counter-checks and post-fix verification**. Modify selector, `targetPort`, readiness probe, traffic policy, or NetworkPolicy only after proving the fault and obtaining an approved change plan; **never alter network configurations by guesswork**.

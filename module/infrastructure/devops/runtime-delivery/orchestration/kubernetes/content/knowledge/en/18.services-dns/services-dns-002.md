# Selectors, EndpointSlices, and How Backend Pods Are Discovered

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, practicing deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and **safe operations**.

In the **Services and DNS** chapter, this lesson answers a common operational question: **A Service exists and has DNS/ClusterIP, so how does Kubernetes actually find which backend Pods receive traffic?**

After this lesson, you will be able to:

1. Explain exactly how `Service.spec.selector` selects Pods by **labels**, and distinguish it from Deployment or ReplicaSet selectors.
2. Trace the **Service → EndpointSlice → Pod** flow and cross-check `targetRef`, Pod IP, Ready status, and backend port.
3. Understand `EndpointSlice`, fields like `addressType`, `ports`, `endpoints`, `conditions`, `nodeName`, and the limitations of a single snapshot.
4. Distinguish between **a Service having backends**, **backends eligible to receive traffic**, and **an application actually responding correctly**.
5. Understand the differences between a ClusterIP Service, a headless Service, DNS discovery, and a **selectorless** Service.
6. Practice creating a Deployment/Service/client Pod, inspecting EndpointSlices, intentionally breaking a selector, and fixing it to restore traffic.
7. Diagnose common failures: selector/label mismatch, wrong namespace, failing readiness, mismatched `targetPort`, blocking NetworkPolicies, or inactive node/network paths.

> **Safety Scope:** Only apply resource-modifying commands in an authorized **lab** cluster/namespace. Do not edit a selector or delete EndpointSlices on a production Service to "test." This exercise contains no Secrets and does not require `privileged`, `hostNetwork`, node admin permissions, or direct kube-proxy intervention.

## 1. Mental Model: A Service Does Not Store a Fixed List of Pods

Pods in Kubernetes are ephemeral: they are recreated upon node failure, Deployment rollouts, HPA replica changes, or failed health checks. **Pod names and IPs can change**, yet clients need a stable address to connect to.

A `Service` provides an access name and, for appropriate Service types, a **ClusterIP** stable over the Service's lifetime. For Services with selectors, a controller watches matching **Pods in the same namespace** and maintains **EndpointSlices** representing the backend set.

```mermaid
flowchart TD
    D["Deployment: replicas=3\nPod template has labels"]
    P1["Pod A\napp=catalog-api; tier=backend\nIP 10.244.1.11"]
    P2["Pod B\napp=catalog-api; tier=backend\nIP 10.244.2.12"]
    P3["Pod C\napp=other-api; tier=backend\nIP 10.244.3.13"]
    S["Service catalog-api\nselector: app=catalog-api, tier=backend\nport 8080 -> targetPort http"]
    ES["EndpointSlice for catalog-api\nPod A, Pod B + IP/port/conditions"]
    C["Client\nDNS catalog-api.service-lab.svc.cluster.local"]
    D --> P1
    D --> P2
    D --> P3
    S -->|"Controller matches labels"| ES
    ES --> P1
    ES --> P2
    C -->|"DNS to ClusterIP / service dataplane"| S
    S -. "not selected because app differs" .-> P3
```

This diagram is a **conceptual model**. In a real cluster, one Deployment would not necessarily own Pod C; it is drawn to emphasize that a Service selects by **labels**, not by "Pods from the same Deployment" or "Pods with the same name."

A Service can point to Pods created by a Deployment, StatefulSet, DaemonSet, Job, or manually by an operator, as long as the selector and other conditions match. Conversely, Pods from the same Deployment may **not be selected by a Service** if their labels do not match.

### 1.1. Four Components to Inspect Separately

| Component | Question to Answer | Primary Inspection Commands |
| --- | --- | --- |
| **Service** | What are the name, namespace, `selector`, `port`, and `targetPort`? | `kubectl get svc`, `kubectl describe svc` |
| **Pod** | Which Pods have matching labels, what are their IPs, and are they Ready? | `kubectl get pods --show-labels -o wide` |
| **EndpointSlice** | Which addresses, ports, and conditions is the controller publishing for the Service? | `kubectl get endpointslices -l kubernetes.io/service-name=... -o yaml` |
| **Dataplane / app** | Does traffic actually reach the backend and does the app respond? | Test from a client Pod; inspect NetworkPolicy, CNI, logs |

**A Service having a ClusterIP or DNS record does not mean it has ready backends.** A Service with a wrong selector can still be validly created in the API and resolve in DNS, yet connections will fail.

## 2. Service Selector: Rules for Selecting Pods by Label

A Service can declare:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: service-lab
spec:
  selector:
    app: catalog-api
    tier: backend
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
  type: ClusterIP
```

Here:

- `metadata.name: catalog-api` is the Service name, **not** an automatic selector.
- `metadata.namespace: service-lab` defines the namespaced scope.
- `spec.selector.app: catalog-api` requires Pods to have label `app=catalog-api`.
- `spec.selector.tier: backend` requires Pods to **simultaneously** have label `tier=backend`.
- `spec.ports[].port: 8080` is the port **clients call on the Service**.
- `spec.ports[].targetPort: http` is the port name of the **container in the Pod**, resolved to a port number in a matching manifest.

**Multiple key-value pairs in `Service.spec.selector` are combined with logical AND.** A Pod must match **all key=value pairs** of the Service selector, though it may carry additional labels.

### 2.1. Matching vs. Non-Matching Selectors

Assume all Pods belong to namespace `service-lab`:

| Pod | Labels | Selector `app=catalog-api,tier=backend` |
| --- | --- | --- |
| `catalog-0` | `app=catalog-api, tier=backend, version=v1` | **Match** |
| `catalog-1` | `app=catalog-api, tier=backend, version=v2` | **Match** |
| `catalog-2` | `app=catalog-api, tier=frontend` | Does not match `tier` |
| `payment-0` | `app=payment, tier=backend` | Does not match `app` |
| `catalog-3` | `app=catalog-api` | Missing `tier`, **no match** |
| Pod in `another-ns` | `app=catalog-api, tier=backend` | **Not in Service namespace** |

In rollout designs, selectors typically use **stable labels** like `app`/`tier` rather than pinning `version=v1` if you want both old and new Pod versions to serve during a RollingUpdate.

### 2.2. Distinguishing Three Easily Confused Selectors

| Selector | Where Is It? | What Does It Select? |
| --- | --- | --- |
| `Service.spec.selector` | Service | Selects backend Pods by label to build EndpointSlices |
| `Deployment.spec.selector.matchLabels` | Deployment | Defines the Pod set managed via ReplicaSet; must match Pod template |
| `ReplicaSet.spec.selector` | ReplicaSet | Selects Pods managed by the ReplicaSet |

The selectors on a Deployment and a Service **do not have to be identical**, but they must be designed so the Service finds the right Pods. A common pitfall is:

```yaml
# Deployment snippet
spec:
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        tier: backend

# Service snippet in another object
spec:
  selector:
    app: catalog-api
    tier: backend
```

This combination is **valid**: the Deployment manages Pods by `app`, while the Service selects only Pods that also have `tier=backend`. Conversely, if the template accidentally says `tier: back-end`, the Deployment may still create Ready replicas, yet the Service **selects zero Pods**.

### 2.3. Service Labels and Pod Labels Have No Implicit Link

Another common mistake:

```yaml
metadata:
  labels:
    app: catalog-api
spec:
  selector:
    app: wrong-name
```

Labels in `Service.metadata.labels` **do not override** `Service.spec.selector`. They only label the Service object itself so other tools can find/manage it. Backends are selected strictly by **`spec.selector`**.

### 2.4. Service Selectors Do Not Support Full matchExpressions Syntax

For standard Services, `spec.selector` is a flat map of **key=value** pairs. It does **not** support `matchExpressions` like label selectors in Deployments, affinity, or NetworkPolicies.

To select multiple versions, do not attempt to write:

```yaml
# INVALID inside Service.spec:
selector:
  matchExpressions:
    - key: version
      operator: In
      values: [v1, v2]
```

Instead, use a shared, stable label on eligible Pods, or split Services/traffic policies as required by the architecture. When you need controlled canary traffic splitting by request percentage, a simple Service selector **does not natively provide a 90%/10% version split**.

## 3. What Is an EndpointSlice, and Why Not Look Only at the Service?

`EndpointSlice` belongs to API group `discovery.k8s.io/v1` and stores information about **a group of network endpoints** associated with a Service: addresses, ports, protocols, readiness conditions, and additional metadata.

For a Service **with a selector**, the Kubernetes EndpointSlice controller automatically watches matching Pods and creates/updates EndpointSlices. This allows the system to handle large backend sets more flexibly than storing every address in a single monolithic `Endpoints` object.

### 3.1. One Service to Many EndpointSlices

```mermaid
flowchart TD
    S["Service catalog-api"]
    E1["EndpointSlice catalog-api-aaaaa\nendpoints 1..N"]
    E2["EndpointSlice catalog-api-bbbbb\nother endpoints"]
    E3["EndpointSlice catalog-api-ccccc\nif more are needed"]
    P1["Backend Pod A"]
    P2["Backend Pod B"]
    P3["Backend Pod C"]
    S --> E1
    S --> E2
    S --> E3
    E1 --> P1
    E1 --> P2
    E2 --> P3
```

One Service **can have multiple EndpointSlices**, for example when there are many endpoints or when backend groups differ in IP family or ports. The number of Pods per EndpointSlice is not something an application should rely on for load balancing. The controller defaults to roughly **100 endpoints per slice**, though even a small Service is not guaranteed to always have exactly one slice or a fixed slice count.

**Never count EndpointSlices to infer the number of backend Pods.** Read the `endpoints` list across **all EndpointSlices** attached to the Service, then match Pod identities/addresses and per-endpoint conditions.

### 3.2. Which Label Links an EndpointSlice to a Service?

A controller-maintained EndpointSlice typically has metadata like:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-api-abcde
  namespace: service-lab
  labels:
    kubernetes.io/service-name: catalog-api
    endpointslice.kubernetes.io/managed-by: endpointslice-controller.k8s.io
```

This YAML **only illustrates metadata fields** and is not a manifest to apply. Slice names have system-generated suffixes, so **do not predict** exact EndpointSlice names in labs.

The key label used to find slices belonging to a Service is:

```text
kubernetes.io/service-name: catalog-api
```

Filter command:

```bash
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api
```

The full resource name is `endpointslices.discovery.k8s.io`. Common short names are `endpointslice` or `endpointslices`; depending on your kubectl version, using the full name avoids confusion with the legacy `endpoints` resource.

### 3.3. What Fields Does an EndpointSlice Contain?

A **semantically abbreviated example**, with dummy Pod IPs:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-api-abcde
  namespace: service-lab
  labels:
    kubernetes.io/service-name: catalog-api
    endpointslice.kubernetes.io/managed-by: endpointslice-controller.k8s.io
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 80
endpoints:
  - addresses:
      - 10.244.1.11
    conditions:
      ready: true
      serving: true
      terminating: false
    nodeName: worker-a
    targetRef:
      kind: Pod
      namespace: service-lab
      name: catalog-api-abc123
  - addresses:
      - 10.244.2.12
    conditions:
      ready: false
      serving: false
      terminating: false
    nodeName: worker-b
    targetRef:
      kind: Pod
      namespace: service-lab
      name: catalog-api-def456
```

**Reading from outside in:**

- `addressType: IPv4`: addresses in this slice belong to the IPv4 family; IPv6 or other types exist per API/scenario.
- `ports[].name`: Service port name mapped to this endpoint group.
- `ports[].port: 80`: **the resolved backend port**, not the client-facing Service port 8080.
- `endpoints[].addresses[]`: endpoint address, typically the **Pod IP** for selector-based Services.
- `conditions.ready`: whether the endpoint qualifies as "ready" for consumers in normal selection.
- `conditions.serving`: serving capability observable independently of whether the endpoint is terminating.
- `conditions.terminating`: whether the endpoint is currently terminating.
- `nodeName`: node associated with the endpoint, if present.
- `targetRef.kind/name/namespace`: usually points to the corresponding Pod object for controller-created Pod endpoints.

The two IPs and Pod names in the example are **not** real cluster data. Also, never assume every EndpointSlice has `targetRef: Pod`: manually managed EndpointSlices or other mechanisms may contain endpoints that do not correspond to normal Pods.

### 3.4. Why Are Endpoints Grouped by Port?

A Service may expose multiple ports, and selected Pods may declare named ports differently. With a named `targetPort`, the controller resolves that name from each Pod's container ports. Endpoints with **different port/protocol sets** may be placed into separate EndpointSlices.

When a Pod matches the selector labels but **lacks the port name** referenced by the Service, EndpointSlice cannot assume the backend port equals `Service.spec.ports[].port`. Therefore, always verify the selector, `targetPort`, and `containerPort.name` together.

## 4. EndpointSlice and Ready Status

**A Pod being selected by the selector** is one thing; **an endpoint being eligible to receive traffic** is another.

Kubernetes relies on Pod state, especially readiness and termination, to maintain endpoint conditions. Consumers of EndpointSlices (such as service proxies) use those conditions when determining which backends can receive traffic.

### 4.1. Common States

| Pod / Endpoint | What Operators Typically See | Interpretation |
| --- | --- | --- |
| New Pod `Pending`, no Pod IP yet | No ready endpoint with an IP for that Pod | Cannot yet receive traffic at a Pod IP |
| Pod has IP, readiness probe not yet passing | Endpoint may show `ready: false` | Normal traffic should not be sent to this Pod yet |
| Pod `Running` and `Ready=True` | Endpoint usually has `ready: true` | Backend can be selected; does not prove 100% app correctness |
| Pod `Terminating` | `terminating: true`; `ready` is usually false | Needs connection draining/termination coordination |
| Manually created EndpointSlice | `targetRef`/readiness may differ from Pod-controller slices | Do not assume "slice = list of Ready Pods" unconditionally |

Typically, in EndpointSlices for standard Services, **terminating endpoints are set to `ready: false` for compatibility**. The `serving` field indicates whether a terminating endpoint can still serve traffic during draining. How the dataplane treats terminating endpoints depends on the Service type, traffic policy, and implementation; never assume `ready=false` instantly eliminates all in-flight packets.

### 4.2. Exception: `publishNotReadyAddresses`

A Service has the field:

```yaml
spec:
  publishNotReadyAddresses: true
```

It is used in scenarios needing **peer discovery before Pods are Ready**, commonly in headless Services for StatefulSets. This setting alters how readiness is published for endpoints and discovery.

**Risk:** When `publishNotReadyAddresses` is enabled, `EndpointSlice.conditions.ready` may be published as **true even when the Pod is not Ready or is in a special state**, per the field's semantics. Therefore, **never rely solely on `ready` in an EndpointSlice as an absolute health check** if the Service enables this feature. Inspect `Pod.status.conditions` and peer discovery requirements.

Never enable `publishNotReadyAddresses` on a regular web API just to bypass a failing readiness probe. Doing so can send traffic to uninitialized backends.

### 4.3. Readiness vs. Liveness and Startup

- **Readiness probe**: Is the Pod/container ready to accept traffic? Affects endpoint eligibility.
- **Liveness probe**: Does the container need to be restarted? Probe failure can cause the Pod to lose readiness during restarts.
- **Startup probe**: Gives the application time to start before liveness/readiness probes take effect accordingly.

A Pod that is `Running` with a failing readiness probe appears as **a backend selected by the selector with `ready=false`**. Conversely, a wrong Service selector results in **no endpoints at all**, even when every Pod is Ready.

**These two failures have different root causes and fixes.**

## 5. Traffic Path: ClusterIP, port, and targetPort

A `type: ClusterIP` Service typically provides a virtual Service IP inside the cluster. Clients connect to the **Service IP and `port`**; the service dataplane on the node/implementation handles forwarding to an **endpoint IP and backend port**.

```mermaid
flowchart LR
    C["Client Pod\nHTTP catalog-api:8080"]
    DNS["Cluster DNS\ncatalog-api -> ClusterIP"]
    VIP["Service ClusterIP:8080"]
    DP["Service dataplane\nkube-proxy or equivalent implementation"]
    E1["Pod A IP:80\nReady"]
    E2["Pod B IP:80\nReady"]
    C --> DNS --> VIP --> DP
    DP --> E1
    DP --> E2
```

In many clusters, **kube-proxy** implements service networking using iptables, IPVS, nftables, or another supported backend for that version. Some CNI/eBPF dataplanes replace or supplement this mechanism. **EndpointSlice is metadata about backends**, not the proxy or NAT table itself.

### 5.1. Concrete Port Mapping

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Backend Pod:

```yaml
containers:
  - name: nginx
    image: nginx:1.27-alpine
    ports:
      - name: http
        containerPort: 80
        protocol: TCP
```

Then:

```text
Client connects to Service:8080
                |
                v
Service.spec.ports[0].targetPort: http
                |
                v
Pod containerPort name "http" -> 80/TCP
                |
                v
EndpointSlice.ports[0].port: 80
```

You can also set a numeric `targetPort: 80`. With a named port, the **name** must match the port name defined on the Pod's container port with the matching protocol; `name: http` on the Service port is its own port name and does not prove the Pod defines a named port `http`.

**A wrong `targetPort` causes connection failures even when the selector matches and endpoints have IPs.** If `targetPort` is numeric and the app is not actually listening on that number, the API still accepts the Service; Kubernetes does not verify application sockets for you.

### 5.2. Services Do Not Guarantee Every Request Hits a Different Pod

Service dataplanes generally distribute by **connection/flow** and policy, not strict per-HTTP-request round-robin. With HTTP keep-alive, many consecutive requests may travel over the same connection to the same backend.

If you need sticky sessions, consider `sessionAffinity` with its caveats; if you need 90/10 weights, retries, circuit breaking, or header-based canary routing, you typically need Gateway/Ingress/service mesh/progressive delivery controllers or application-level logic, not just Service selectors.

### 5.3. Traffic Policies Can Further Filter Backends

Even when a Service has backends in EndpointSlices, the dataplane **does not necessarily select every endpoint for every traffic source**:

- `internalTrafficPolicy: Local` restricts internal traffic to **local endpoints on the source node**. If no local eligible endpoint exists, traffic can fail even if Ready backends exist on other nodes.
- For NodePort/LoadBalancer, `externalTrafficPolicy: Local` applies filtering/routing semantics tied to the receiving node.
- Topology hints, traffic distribution preferences, or proxy implementations may prefer endpoints by zone/node when supported.
- NetworkPolicy and CNI can block connections even after a backend is selected.

**Therefore, "EndpointSlice has 2 Ready IPs" still does not mean every client in the cluster can connect.**

## 6. Service DNS: A Stable Name Tells Nothing About Backend Count

Inside namespace `service-lab`, clients can usually call:

```text
catalog-api
catalog-api.service-lab
catalog-api.service-lab.svc
catalog-api.service-lab.svc.cluster.local
```

For a ClusterIP Service, standard DNS records point to the **ClusterIP**, rather than returning all Pod IPs as an address list for clients to pick from. `cluster.local` is a common domain suffix but may be configured differently in your cluster.

Because Pods are resolved after reaching the Service IP via EndpointSlice/dataplane, **DNS can return an answer even when the endpoint list is currently empty**. This is an important diagnostic signal:

```text
DNS resolves Service  -> proves Service name/IP exists in DNS
Does NOT prove        -> Service has eligible endpoints
Does NOT prove        -> NetworkPolicy permits the connection
Does NOT prove        -> App is listening and returning HTTP 200
```

### 6.1. Calling Across Namespaces Requires a More Explicit Name

From a Pod in `service-lab`, the short name `catalog-api` usually resolves the Service in the same namespace via DNS search domains.

From a Pod in namespace `payments`, the short name `catalog-api` may resolve a Service of that name **in payments**, not `service-lab`. When calling across namespaces, use:

```text
catalog-api.service-lab.svc.cluster.local
```

or a shorter name matching the configured DNS search domains. This is a difference in **name lookup**; it does not mean a Service selector can select Pods in the `payments` namespace.

### 6.2. Headless Services Differ from ClusterIP

A `Headless Service` declares:

```yaml
spec:
  clusterIP: None
```

For a headless Service **with a selector**, DNS can return the addresses of eligible **endpoints/Pods** directly instead of a single ClusterIP. This is commonly used with StatefulSets that need peer discovery with stable identities.

| Service Variant | Typical DNS Response | Where Do Backends Live? |
| --- | --- | --- |
| ClusterIP with selector | Virtual IP of the Service | EndpointSlice and service dataplane forward to Pods |
| Headless with selector | Addresses of eligible endpoints/Pods per DNS policy | EndpointSlice and DNS discovery |
| Service without selector | Does not auto-discover Pods by label | EndpointSlice must be managed separately or via integration |

Note: DNS records have TTLs/caches and context-specific behavior; clients may hold stale addresses briefly. Do not treat a recent DNS response as proof that the returned endpoint is still ready when the request is sent.

## 7. How to Find Backend Pods: Layer-by-Layer Investigation Workflow

This is a reusable tracing sequence for any Service when you have read access to the resources.

### Step 1 — Identify the Service, Namespace, and Selector

```bash
kubectl get service catalog-api -n service-lab -o wide
kubectl describe service catalog-api -n service-lab
kubectl get service catalog-api -n service-lab -o yaml
```

Record:

- `spec.type` and `spec.clusterIP`.
- The exact `spec.selector`; **do not mistake Service metadata labels for the selector**.
- `spec.ports[]` including `port`, `targetPort`, `protocol`, `name`.
- Relevant policies such as `publishNotReadyAddresses` or `internalTrafficPolicy` if present.

If `selector` is empty/absent, you **cannot** retrieve the backend list by running `kubectl get pods -l ...` as with selector-based Services. You must inspect which EndpointSlices are managed manually or by a separate controller.

### Step 2 — List Pods That Actually Match the Selector

Using the example selector `app=catalog-api,tier=backend`:

```bash
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=backend' \
  -o wide --show-labels
```

Check:

- `IP` and `NODE` columns: does each Pod have an IP, and which node is it on?
- `READY` column: Ready container count, **not** the number of usable endpoints.
- `STATUS`: is the Pod `Running` or `Terminating`?
- `LABELS`: does it truly match every selector key/value?

If no Pods appear:

1. List **all Pods in the exact namespace** to inspect current labels.
2. Compare against `Deployment.spec.template.metadata.labels` or the workload controller.
3. Check for typos, capitalization differences, wrong namespace, and active rollouts.

```bash
kubectl get pods -n service-lab --show-labels -o wide
kubectl get deployments -n service-lab --show-labels
```

**Do not haphazardly edit Pod labels directly**: the controller may recreate Pods using the old Pod template. Fix the label source (Deployment/StatefulSet/GitOps manifest) when that is the root cause.

### Step 3 — Find All EndpointSlices for the Service

```bash
kubectl get endpointslices.discovery.k8s.io \
  -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o wide

kubectl get endpointslices.discovery.k8s.io \
  -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
```

Focus on:

- `metadata.labels.kubernetes.io/service-name`.
- `metadata.labels.endpointslice.kubernetes.io/managed-by`.
- `addressType`; `ports[].name/protocol/port`.
- `endpoints[].addresses`.
- `endpoints[].conditions.ready/serving/terminating` when present.
- `endpoints[].targetRef.name` and `nodeName` when present.

An EndpointSlice may **not exist** if no matching backends/Pods remain or the controller has not created or has cleaned up slices. Do not assume a Service with zero Pods must always have exactly "one empty slice."

### Step 4 — Correlate `targetRef` with Pods and Pod IPs

When an EndpointSlice is created from Pods by the selector controller, `targetRef.kind: Pod` and `targetRef.name` point directly to the backend Pod:

```bash
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=backend' -o wide

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
```

Cross-check each endpoint:

| EndpointSlice Field | Corresponding Pod Field |
| --- | --- |
| `targetRef.name` | `metadata.name` |
| `addresses[0]` | `status.podIP` or Pod address matching IP family |
| `nodeName` | `spec.nodeName` |
| `conditions.ready` | `Pod.status.conditions[type=Ready]`, noting `publishNotReadyAddresses` exception |
| `ports[].port` | Container port resolved from `Service.spec.ports[].targetPort` |

An **illustrative** JSONPath command when all EndpointSlices follow standard Pod-backed structure:

```bash
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .endpoints[*]}{"  pod="}{.targetRef.name}{" ip="}{.addresses[0]}{" ready="}{.conditions.ready}{" terminating="}{.conditions.terminating}{"\n"}{end}{end}'
```

For manual EndpointSlices, `targetRef` may be empty or point to another object; that output alone won't identify a Pod. When backends have multiple addresses or port groups, inspect the full YAML rather than only address `[0]`.

### Step 5 — Verify Health of Each Pod

```bash
kubectl describe pod POD_NAME -n service-lab
kubectl get pod POD_NAME -n service-lab -o yaml
kubectl logs POD_NAME -n service-lab -c nginx --tail=100
```

Check readiness probes, restarts, images, resources, ports, and application errors. If a Pod has matching labels but `Ready=False`, fix readiness/application issues instead of forcing the Service to route to an unready Pod.

### Step 6 — Test the Real Service Path from a Client Pod

In the lab, use a client running in the **same namespace**:

```bash
kubectl exec -n service-lab service-client -- \
  wget -qO- http://catalog-api:8080/
```

A successful test proves at least one DNS/Service/dataplane/application path works at that moment. **It does not prove every backend serves properly.** If it fails, distinguish DNS errors, TCP errors, timeouts, HTTP 404/500, and readiness issues, then cross-check EndpointSlices.

### Step 7 — Inspect Network Policies, Dataplane, and Traffic Policy

If EndpointSlices contain Ready backends yet clients still cannot connect:

```bash
kubectl get networkpolicies -n service-lab
kubectl get service catalog-api -n service-lab -o yaml
kubectl get pods -n service-lab -o wide
```

With proper permissions and runbooks, investigate CNI/kube-proxy/eBPF dataplane, DNS (CoreDNS), and node networking. **Never delete NetworkPolicies, restart the CNI, or flush production iptables** just to test an unresponsive Service.

## 8. Hands-on Lab: Observing Service Pod Selection via EndpointSlices

### 8.1. Prerequisites and Lab Scope

The lab uses:

- Deployment `catalog-api`, **2 replicas** running NGINX.
- Service `catalog-api` selecting `app=catalog-api,tier=backend`, exposing port **8080/TCP** mapped to named port `http` on Pods.
- A Pod `service-client` running BusyBox to test DNS/HTTP inside the cluster.

The cluster needs at least one Linux node eligible to run Pods, ability to pull `nginx:1.27-alpine` and `busybox:1.36`, working DNS/CNI/service dataplane, and permissions to create namespaces, Deployments, Services, and Pods.

**Image tags are for educational illustration only.** In real environments, use maintained, tested images and consider pinning digests; do not assume documentation tags always fit your registry or node architecture.

Check context first:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create services -n default
kubectl auth can-i create deployments.apps -n default
```

Create the namespace only if that name is not already used by another team:

```bash
kubectl create namespace service-lab
```

If `service-lab` already contains someone else's resources, **do not use or delete** that namespace; pick your own namespace and update all namespace references in manifests and commands.

### 8.2. Create the Deployment, Service, and Client Manifest

Create `service-backends-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: service-lab
  labels:
    app: catalog-api
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        tier: backend
        version: v1
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: service-lab
  labels:
    app: catalog-api
spec:
  type: ClusterIP
  selector:
    app: catalog-api
    tier: backend
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: service-client
  namespace: service-lab
  labels:
    role: service-client
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

**Why does this manifest clarify Services?**

1. The Deployment selector uses `app=catalog-api`; the Pod template adds `tier=backend` and `version=v1`.
2. The Service selects `app=catalog-api,tier=backend` **without `version`**, so it can select both v1 and v2 when you perform a rolling update later.
3. Clients call `catalog-api:8080`; EndpointSlices normally publish **PodIP:80** because `targetPort: http` resolves to `containerPort: 80`.
4. The readiness probe checks `GET /`; NGINX returns the default page if the image runs properly.
5. The client Pod is not selected by the Service because it lacks the `app/tier` labels.
6. No container needs `cluster-admin`, `privileged`, `hostPath`, or a ServiceAccount token to send HTTP requests to the Service.

### 8.3. Apply Manifest and Wait for Pods Ready

```bash
kubectl apply --dry-run=server -f service-backends-demo.yaml
kubectl apply -f service-backends-demo.yaml

kubectl rollout status deployment/catalog-api \
  -n service-lab --timeout=180s
kubectl wait --for=condition=Ready pod/service-client \
  -n service-lab --timeout=120s

kubectl get deployments,services,pods -n service-lab -o wide
```

If the Deployment does not complete, inspect Pods and Events before continuing. ResourceQuota, scheduling, image registry, readiness, or CNI issues can keep Pods unready; do not use a broken cluster's outcome to reject selector rules.

### 8.4. Find the Pod Set by Selector

```bash
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=backend' \
  -o wide --show-labels

kubectl get pods -n service-lab \
  -l 'role=service-client' \
  -o wide --show-labels
```

Expected:

- Two NGINX Pods selected by the Service, carrying labels `app=catalog-api,tier=backend,version=v1`.
- The client Pod carries `role=service-client` and is not selected.
- NGINX Pods are Ready with individual IPs; Pod IPs may change if recreated.

### 8.5. Inspect EndpointSlices and Match Pod IPs

```bash
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o wide

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
```

Compare `targetRef.name` with `kubectl get pods -o wide` and `addresses` with each Pod's IP. Check `ports`: the backend port is expected to be **80**, even though clients access the Service on **8080**.

Do not assume fixed EndpointSlice names or Pod ordering. The controller can update/reorganize slices during rollouts, and `kubectl` returns an asynchronous snapshot.

Check the exact selector on the Service:

```bash
kubectl get svc catalog-api -n service-lab \
  -o jsonpath='{.spec.selector}{"\n"}'
kubectl describe svc catalog-api -n service-lab
```

### 8.6. Verify DNS and HTTP

```bash
kubectl exec -n service-lab service-client -c client -- \
  nslookup catalog-api

kubectl exec -n service-lab service-client -c client -- \
  wget -qO- http://catalog-api:8080/
```

On a ready cluster, DNS returns the Service IP and `wget` reads the default NGINX page. The HTTP response does not print which Pod served it because both NGINX Pods serve the same page; **do not conclude load balancing from a single response**.

If `nslookup` fails, investigate DNS first; if DNS succeeds while `wget` fails, check EndpointSlices, port mapping, NetworkPolicy, and the dataplane.

### 8.7. Intentionally Break the Selector — Without Deleting Pods

**Perform this only on the lab Service.** Change `spec.selector.tier` to a value no Pod carries:

```bash
kubectl patch service catalog-api -n service-lab \
  --type=merge \
  -p '{"spec":{"selector":{"app":"catalog-api","tier":"frontend"}}}'

kubectl get service catalog-api -n service-lab \
  -o jsonpath='{.spec.selector}{"\n"}'
```

Wait for the controller to update asynchronously, then compare:

```bash
kubectl get pods -n service-lab -l app=catalog-api -o wide
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=frontend' -o wide

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api -o yaml
```

Expected: **NGINX Pods remain running**, because changing the Service selector **does not modify the Deployment Pod template**. However, the Service no longer selects them; the Service's EndpointSlices may be cleaned up or have no usable endpoints.

Test HTTP:

```bash
kubectl exec -n service-lab service-client -c client -- \
  wget -T 5 -qO- http://catalog-api:8080/
```

This command is **expected to fail or time out** because the Service has no Ready backends; the exact message depends on the proxy/dataplane. At this point, **Service DNS may still resolve normally**, yet DNS cannot fix a broken selector.

### 8.8. Restore the Selector and Verify

Restore immediately after observing:

```bash
kubectl patch service catalog-api -n service-lab \
  --type=merge \
  -p '{"spec":{"selector":{"app":"catalog-api","tier":"backend"}}}'

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api -o yaml

kubectl exec -n service-lab service-client -c client -- \
  wget -T 5 -qO- http://catalog-api:8080/
```

If the controller does not immediately update the slices, wait briefly and inspect again; never manually edit controller-owned EndpointSlices. If it still fails, check Pod readiness, selector, Pod IPs, and Events rather than repeatedly patching the selector at random.

**Core lesson:** A tiny change to `Service.spec.selector` can cut traffic to all backends while the Deployment still reports `Available=True`.

### 8.9. Optional Experiment: Scale Pods to 0

Only if you want to compare **"wrong selector"** against **"right selector with no remaining backend Pods"** in an isolated lab:

```bash
# Deliberate operation removing all backends from the lab Service.
kubectl scale deployment/catalog-api -n service-lab --replicas=0
kubectl get pods -n service-lab -l app=catalog-api
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Restore replica count immediately after observing.
kubectl scale deployment/catalog-api -n service-lab --replicas=2
kubectl rollout status deployment/catalog-api \
  -n service-lab --timeout=180s
```

With `replicas=0`, the selector is still right, yet there are no eligible Pods to add to EndpointSlices. This time you must restore the **workload**, not the selector. Never run this on a production Service serving live users.

### 8.10. Clean Up Lab Resources

Only if you created the `service-lab` namespace exclusively and it holds no data you need to keep:

```bash
kubectl delete -f service-backends-demo.yaml
kubectl delete namespace service-lab
```

If using a shared namespace, **do not delete the namespace** and delete only the authorized lab resources. Deleting a namespace can wipe Secrets/PVCs/Pods/Services belonging to other teams. `kubectl delete -f` deletes objects by name/kind/namespace from the file; it is not a "Service selector rollback" action.

## 9. How Does a Selectorless Service Work?

Not all Services select Pods by label. Kubernetes allows a Service **without `spec.selector`**; in that case, EndpointSlices are not automatically built from matching Pods.

### 9.1. When Is It Needed?

- A Service represents a backend managed **outside** standard selector-matched Pods.
- Abstracting/proxying a set of addresses managed by a dedicated controller.
- Certain legacy integrations or architectures connecting to services outside the cluster.

Example of a selectorless Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: external-backend
  namespace: service-lab
spec:
  type: ClusterIP
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
```

**No `selector`** means no automatic Pod backends. A separate EndpointSlice management source is required.

### 9.2. Manual EndpointSlice: Conceptual Example, Do Not Apply in Lab

```yaml
# ILLUSTRATION ONLY; 192.0.2.10 is a documentation address (TEST-NET).
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: external-backend-manual
  namespace: service-lab
  labels:
    kubernetes.io/service-name: external-backend
    endpointslice.kubernetes.io/managed-by: example.com/manual-controller
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 192.0.2.10
    conditions:
      ready: true
```

This example uses a documentation-reserved IP that **does not route to a real backend**. Do not copy and apply it to a cluster expecting connectivity to succeed.

Rules:

1. Label `kubernetes.io/service-name` links the EndpointSlice to the target Service.
2. `endpointslice.kubernetes.io/managed-by` indicates the managing actor; custom controllers **must not impersonate** the standard Kubernetes EndpointSlice controller value.
3. The operator/controller is responsible for endpoint lifecycle and health. Pod labels **do not automatically create** EndpointSlices for a selectorless Service.
4. Endpoint addresses must obey API/cluster rules; never use another Service's ClusterIP, loopback, or invalid addresses as backends.
5. The API server enforces security restrictions against proxying to non-Pod-mapped endpoints; do not assume `kubectl proxy` or `port-forward service` supports arbitrary off-Pod backends.

**Never manually edit an EndpointSlice managed by the Kubernetes controller** to "add a backend IP." The controller may overwrite, reslice, or delete your changes unexpectedly. If special backends are needed, use a selectorless Service and an explicit slice-managing controller per agreed architecture.

## 10. EndpointSlices During Rollouts, Terminating Pods, and Topology

### 10.1. RollingUpdate Changes Pod IPs While the Service Selector Remains Stable

A Deployment updates its Pod template from v1 to v2:

```text
T0: Pod v1-A Ready, Pod v1-B Ready
    EndpointSlice -> [v1-A, v1-B]

T1: Pod v2-C created; Pod v2-C not yet Ready
    EndpointSlice -> [v1-A, v1-B], v2-C may show ready=false

T2: Pod v2-C Ready; Pod v1-A begins terminating
    EndpointSlice -> ready/serving/terminating conditions update

T3: New Pods gradually replace old Pods
    EndpointSlice -> [v2-C, v2-D] eligible
```

This is an **illustrative timeline**, not a guarantee of exact update ordering across every cluster. Controllers reconcile asynchronously; EndpointSlices may temporarily list terminating or unready endpoints.

When a Service selector uses only stable labels (`app`, `tier`), both v1 and v2 Pods can be selected together. If a Service pins `version=v1`, rolling out to v2 **will not automatically make v2 a backend**, even if the Deployment completes.

### 10.2. One IP May Appear Across Multiple Transitional Slices/Snapshots

Kubernetes may add or reorganize EndpointSlices during synchronization. Consumers watching slices must handle updates, old removals, and **deduplication** as appropriate; a point-in-time read is not an atomic transaction across all slices.

When counting backend Pods in monitoring, never naively sum entries across slices while ignoring `targetRef`, addresses, ports, readiness, and timing transitions.

### 10.3. Terminating Endpoints and Graceful Shutdown

A terminating Pod goes through:

1. Receiving a deletion timestamp.
2. EndpointSlice updating `terminating`/`ready`/`serving` according to state.
3. Kubelet running `preStop`/SIGTERM and the configured grace period.
4. Dataplane gradually stopping new traffic or applying fallback behavior under special policies.
5. Pod actually exiting and the endpoint being removed on controller reconciliation.

These steps happen **asynchronously**, so "Pod Terminating" does not mean "every client connection has already drained." To reduce errors during rollouts, combine proper readiness, idempotent shutdown, keep-alive handling, `terminationGracePeriodSeconds`, and testing with in-flight requests.

### 10.4. Topology Hints Do Not Replace Selectors

EndpointSlices can include `zone`/`hints` to support topology-preferential routing, depending on cluster version and features. However:

- Hints do not turn a Pod lacking the selector labels into a backend.
- Traffic policies may restrict a client to a subset of backends even when EndpointSlice lists many endpoints.
- Support and preference for zone/node locality depend on the dataplane and version.

Therefore, when failures occur only on **a specific node or zone**, inspect `internalTrafficPolicy`, topology/traffic distribution policies, endpoint `nodeName`, and where clients actually run.

## 11. Failure Scenarios and Identifying the Failing Layer

| Symptom | Suspected Cause | First Check / Action |
| --- | --- | --- |
| `kubectl get service` has ClusterIP but no backends | Selector mismatch or no Pods | Compare `spec.selector` with `kubectl get pods --show-labels` in same namespace |
| Deployment `2/2 Ready` yet Service is empty | Pod template labels differ from Service selector | Inspect Pod labels, EndpointSlices, fix template/Service source safely |
| Some Pods match selector yet EndpointSlice `ready=false` | Readiness failing, Pod terminating, or related policy | `describe pod`, probes, `publishNotReadyAddresses` |
| Service DNS resolves but HTTP times out | No usable endpoints, NetworkPolicy, CNI, dataplane, or app not listening | EndpointSlice, port mapping, NetworkPolicy, test from client Pod |
| DNS `NXDOMAIN` / Service not found | Wrong name/namespace/search domain, Service missing, DNS issue | `get svc`, `nslookup` FQDN, CoreDNS as permitted |
| Service returns `connection refused` | Pod/app not listening on right backend port or dataplane targeting wrong port | `Service.targetPort`, `containerPort.name`, and app logs |
| `targetPort: http` yet Pod lacks named port `http` | Cannot resolve corresponding targetPort | Inspect container ports, fix template |
| Only some requests fail | One backend unhealthy while Ready, keep-alive/session affinity, or topology | Inspect individual Pods/IPs, app health, policies, and connection reuse |
| New Pod Ready yet traffic still hits old Pod | Rollout transition, existing connections, DNS/cache/headless, or controller sync | Endpoint conditions, Pod termination, dataplane |
| Headless Service returns Pod IPs instead of ClusterIP | Expected semantics of `clusterIP: None` | Verify Service type and DNS policy |
| Selectorless Service has no EndpointSlices | No controller auto-generating backends from Pod labels | Requires dedicated EndpointSlice management per design |
| EndpointSlice shows more entries than expected | Multiple slices, terminating endpoints, transitions, or port groupings | Read `targetRef`, ready/serving/terminating, and timing |
| Only clients on one node fail | `internalTrafficPolicy: Local`, missing local endpoint, CNI/node issue | Compare client node with endpoint `nodeName`, policies |
| EndpointSlice has Ready IP yet traffic is blocked | NetworkPolicy or network policy outside Service API | Check ingress/egress NetworkPolicies and CNI enforcement |
| Manual EndpointSlice edit works briefly then disappears | Controller-managed slice gets reconciled | Fix Pod labels/readiness/Service selector or dedicated controller |
| Cross-namespace client calls short name and hits wrong Service | DNS search domain prefers current namespace | Use namespaced Service name or FQDN |

### 11.1. Simple Decision Tree

```mermaid
flowchart TD
    A["Client cannot reach Service"] --> B{"Does Service exist,\nis DNS right?"}
    B -->|"No"| C["Fix name, namespace,\nDNS/CoreDNS"]
    B -->|"Yes"| D{"Does Service have a selector?"}
    D -->|"Yes"| E{"Do Pod labels match\nin the same namespace?"}
    E -->|"No"| F["Fix selector or\nPod template labels"]
    E -->|"Yes"| G{"Does EndpointSlice have\nusable backends?"}
    D -->|"No"| H["Inspect separately managed\nEndpointSlices"]
    G -->|"No"| I["Readiness, port name,\nPod IP, terminating"]
    G -->|"Yes"| J["NetworkPolicy,\ntraffic policy,\nCNI/proxy, app port/logs"]
```

This is an investigation priority order. When an issue spans multiple layers, you may need to revisit earlier checks after fixing one cause.

## 12. Real-World Scenarios: Selector Mismatch with Autoscaling

### 12.1. HPA Scales Replicas Yet Service Still Has No Backends

Suppose HPA scales a Deployment from 3 to 6 Pods, but the new Pod template uses `app=order-api` while the Service still selects `app=orders-api`. Even though HPA creates enough Pods and the scheduler places them successfully, **no Pods match the Service selector**.

What to inspect:

```bash
kubectl get deploy,hpa,pods -n NAMESPACE -o wide
kubectl get svc SERVICE_NAME -n NAMESPACE -o yaml
kubectl get pods -n NAMESPACE --show-labels
kubectl get endpointslices -n NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
```

**Do not scale replicas up further** when the bug is in labels. Fix the template/Service selector accurately and keep desired state consistent.

### 12.2. Readiness Probe Checks the Wrong Port

Pods run NGINX on port 80, while the readiness probe queries port 8080 inside the Pod; containers stay Running, yet Pods are not Ready. The Service selects the Pods by label, yet the endpoints are not usable.

The fix is to **point the readiness probe to the actual application port** in the Pod template and roll out; do not enable `publishNotReadyAddresses: true` or delete the probe just to force endpoints Ready.

### 12.3. NetworkPolicy Allows Traffic from Only One Namespace

An ingress NetworkPolicy may allow only Pods in namespace `frontend` to call backend Pods. A client in namespace `qa` can resolve the Service and see endpoints (if granted API access) yet **cannot send traffic**.

This may be **intended security policy**. Inspect the NetworkPolicy selectors, namespace/Pod labels, ports, and protocols; modify the policy only if that access is an approved requirement.

### 12.4. StatefulSet and Headless Service

With StatefulSet `db` and headless Service `db-headless`, endpoints represent ordinal Pods like `db-0` and `db-1`. Peer DNS discovery uses stable Pod-named addresses, while Pod IPs can still change upon rescheduling.

In some database clusters, peers must discover each other **before becoming Ready**, so `publishNotReadyAddresses` may be chosen intentionally. That is a cluster bootstrap protocol decision, **not a fix for broken probes**.

### 12.5. One Service Selects Pods Belonging to Another Application

If a Service selector is overly broad:

```yaml
spec:
  selector:
    tier: backend
```

every Pod in the namespace carrying `tier=backend` becomes a candidate, including Pods from other applications sharing that label. Requests may hit the wrong backend, cause protocol errors, or leak data between components.

Choose clear, stable, sufficiently specific labels such as `app=catalog-api` plus `tier=backend`. **Never place sensitive data or tokens into labels**; labels are visible in metadata and read by many controllers.

## 13. Safe Operations and Change Control

### 13.1. Before Modifying a Service Selector

1. Confirm kubeconfig context, namespace, Service owner, and source of truth.
2. Record the current selector, number of matching Pods, and current EndpointSlices.
3. Identify whether the Service is `ClusterIP`, `Headless`, `NodePort`, or `LoadBalancer`, along with relevant traffic policies.
4. Check whether an active rollout, HPA, or Deployment template change is about to alter labels or replica counts.
5. Inspect Pod readiness, endpoint conditions, and actual backend ports.
6. Verify the new selector is not **too broad**, does not capture unintended tenants/workloads, and does not pick unready Pods.
7. Prepare a selector rollback plan and test per namespace/zone.
8. Coordinate with GitOps/Helm/Operators so live patches are not overwritten.

### 13.2. API Permissions and Security Boundaries

Anyone with `get/list endpointslices` permissions can view Pod IPs, `nodeName`, Service labels, and topology details. That is not a plaintext Secret, yet it may still be internal metadata to protect under policy.

RBAC should restrict who can **modify Service selectors** or **create/edit manual EndpointSlices**, because bad edits can redirect traffic to unintended backends. Do not grant write access to all Services/EndpointSlices across all namespaces to tools that only need health reads.

Services do not automatically create NetworkPolicy boundaries. To control who can talk to backends, design CNI/NetworkPolicy/application authorization and test them in practice.

### 13.3. Monitoring Beyond "Does the Service Exist?"

Useful production signals:

- Count of selector-matching Pods, usable endpoints, and Ready backends per Service.
- Count of `ready=false` endpoints and terminating Pods.
- Unusual EndpointSlice update latency during rollouts.
- HTTP/TCP error rates, latency, connection resets, and request timeouts.
- Per-Pod app/process metrics and distribution across nodes/zones.
- Discrepancies between Deployment `availableReplicas` and Service backend count.
- NetworkPolicy deny metrics / CNI logs where provided by the platform.

**"Service exists" is far too weak a check.** Always monitor actual backend sets and user-facing behavior.

## 14. Checklist for Investigating Backendless or Failing Services

- [ ] Confirmed correct context, namespace, Service name, and resource type.
- [ ] Read `Service.spec.selector` without confusing it with `Service.metadata.labels`.
- [ ] Verified each label key/value against existing Pods in the **same namespace**.
- [ ] Distinguished the Service selector from `Deployment.spec.selector`.
- [ ] Checked controller Pod template labels without arbitrarily editing live Pods.
- [ ] Listed **all** EndpointSlices matching the `kubernetes.io/service-name` label.
- [ ] Cross-checked `endpoints[].targetRef.name`, IP, and `nodeName` against Pods.
- [ ] Read `ready`, `serving`, `terminating`, and checked `publishNotReadyAddresses` if set.
- [ ] Verified `Service.ports[].port` against `targetPort`, named container ports, and protocol.
- [ ] Tested DNS with proper namespace/FQDN, distinguishing ClusterIP from headless.
- [ ] If EndpointSlice has Ready backends yet failures persist, checked `internalTrafficPolicy`/`externalTrafficPolicy` where applicable.
- [ ] Checked NetworkPolicy/CNI/dataplane with proper permissions without blindly removing policies.
- [ ] Tested from a client Pod in the right network location, separating DNS/TCP/HTTP errors.
- [ ] Checked readiness probes, application listening port, restarts, and termination grace period.
- [ ] If the Service is **selectorless**, identified the dedicated actor managing EndpointSlices.
- [ ] Recognized EndpointSlice output as an asynchronous snapshot, avoiding conclusions from a stale single read.
- [ ] Applied fixes at the source of truth with a rollback plan.
- [ ] Verified post-fix usable endpoints, real traffic, application errors, and stable monitoring.

## 15. Self-Check Questions

1. Does a Service selector select backends by Deployment name or by Pod labels?
2. If a Service has `selector: {app: catalog-api, tier: backend}`, is a Pod with only `app=catalog-api` selected?
3. Can a Service select Pods from another namespace solely because their labels match?
4. How do `Service.metadata.labels` and `Service.spec.selector` differ in function?
5. Why can a Deployment show `availableReplicas=3` while the Service still has no endpoints?
6. Which API group/version does EndpointSlice belong to, and which label links it to a Service?
7. Why shouldn't you count EndpointSlices to infer the number of backend Pods?
8. What does `targetRef.name` in a selector-based EndpointSlice normally identify?
9. If a client calls `catalog-api:8080`, `Service.targetPort` is `http`, and the Pod container port is `name=http, containerPort=80`, what is the backend port?
10. Is a Pod that is `Running` with `Ready=False` guaranteed to receive normal service dataplane traffic?
11. How do the three conditions `ready`, `serving`, and `terminating` differ in meaning?
12. Why does `publishNotReadyAddresses: true` require caution when inferring health from EndpointSlice `ready`?
13. For a ClusterIP Service, does DNS normally return the ClusterIP or all Pod IPs?
14. For a selector-based headless Service, how does DNS discovery differ from ClusterIP?
15. A Service selector is right and EndpointSlices show Ready backends, yet HTTP times out. Name at least three causes outside the selector.
16. When a Service has no selector, who creates and maintains its EndpointSlices?
17. Why is manually editing a controller-managed EndpointSlice not a durable fix?
18. What can `internalTrafficPolicy: Local` do when a client runs on a node with no local backend?
19. Why can the same Service have both v1 and v2 Pods as backends during a rolling update?
20. After patching a selector with `kubectl` to rescue production, what must you do so GitOps/Helm does not reapply the bug?

**Suggested Answers:** (1) Pod labels; (2) no, every pair must match; (3) no, Service selectors pick Pods in the same namespace; (4) Service labels differ from Pod selection rules; (5) wrong selector, mismatched Pod labels, or unusable endpoints; (6) `discovery.k8s.io/v1`, `kubernetes.io/service-name`; (7) each slice holds multiple endpoints and one Service can span multiple slices; (8) the corresponding Pod; (9) 80/TCP; (10) normally no; (11) ready to serve, still capable of serving, currently terminating; (12) can publish ready even when Pod is not Ready; (13) ClusterIP; (14) returns endpoint addresses directly; (15) wrong targetPort, NetworkPolicy/CNI, app not listening, traffic policy; (16) operator or separate controller; (17) controller reconciliation overwrites it; (18) missing local endpoints can prevent traffic from reaching remote backends; (19) selector relies on stable labels not pinned to version; (20) update the source of truth and monitor rollout.

## Summary

A **Service selector** is a rule that matches Pods by `key=value` label pairs **within the same namespace**, not an automatic link by Deployment name. **EndpointSlice** represents the actual endpoints attached to a Service, including addresses, backend ports, `targetRef`, and `ready/serving/terminating` conditions. This allows you to trace from a Service name through EndpointSlices to the exact backend Pod/IP and see why a Pod is excluded or ineligible for traffic.

**Successful DNS resolution or an existing ClusterIP is not enough to prove the application has active backends.** You must verify selectors, Pod labels, readiness, `targetPort`, EndpointSlices, traffic policies, NetworkPolicies, and the dataplane together. For headless Services or selectorless Services, endpoint discovery and publishing semantics differ from standard selector-based ClusterIP Services.

The reliable workflow is **read Service → filter Pods by labels → list all EndpointSlices → match `targetRef`/IP/port/conditions → test from client → fix root cause and sync the source of truth**. This provides the foundation for safely deploying, updating, and troubleshooting Kubernetes Services even as Pods continually churn toward the desired state.

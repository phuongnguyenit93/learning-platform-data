# Readiness Probes and Conditions for Including Pods in Ready Endpoints

> **Chapter: Health and Lifecycle.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Pod, Deployment, and Service orchestration through networking, storage, scheduling, RBAC, and autoscaling; practicing workload deployment, updates, monitoring, and troubleshooting according to **desired state** and safe operating principles. The focus here is understanding precisely when Kubernetes considers a Pod ready to receive traffic through a Service.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `readinessProbe` evaluates a container's **current ability to accept requests**, and distinguish it from `livenessProbe` and `startupProbe`.
2. Distinguish **Pod Running**, **ContainersReady**, **Pod Ready**, **EndpointSlice ready endpoint**, and **routable Service**.
3. Describe the chain of conditions required for a Pod to be published as a ready endpoint in an EndpointSlice, including `readinessGates` and exceptions.
4. Configure an HTTP readiness probe for a Deployment, link Pods to a Service, inspect EndpointSlices, and verify rollouts.
5. Diagnose scenarios where a Pod stays Running yet shows `READY 0/1`, a Service has no ready backends, or readiness flaps continuously.
6. Design health endpoints, probe thresholds, and rollout/traffic-draining procedures aligned with safe operations.

## 1. Readiness Is a Statement About Traffic-Serving Capability

**Readiness** answers the question: *"Right now, can the process inside this container handle the types of requests assigned to it?"* A process may be **running** yet still loading data, initializing required connections, overloaded, or shutting down. Sending requests to it during those periods can cause errors or spike latency.

Kubernetes allows declaring a **readiness probe** per container. The kubelet on the node executes the probe periodically and updates container/Pod status via the API. For a standard selector-based Service, EndpointSlice controllers evaluate Pods and readiness conditions to publish backends that the dataplane prioritizes for new traffic.

```mermaid
flowchart TD
    A["Container starts running"] --> B["Kubelet evaluates readiness"]
    B --> C{"Probe passes threshold?"}
    C -->|No| U["Container not Ready"]
    C -->|Yes| R["Container Ready"]
    U --> B
    R --> D{"Required containers Ready and readiness gates met?"}
    D -->|No| P0["Pod Ready = False"]
    D -->|Yes| P1["Pod Ready = True"]
    P0 --> E["Endpoint not ready for normal traffic"]
    P1 --> F["EndpointSlice reflects ready endpoint"]
    F --> G["Service dataplane can select Pod"]
```

This diagram illustrates the **standard path** for a Service selecting Pods by labels. It omits special cases such as Services enabling `publishNotReadyAddresses`, operator-managed EndpointSlices, or terminating endpoints; these exceptions are covered below.

Do not interpret "readiness succeeded" as "every request is guaranteed to succeed": a probe tests **one specific signal at a point in time**. Real serving capability also depends on networking, DNS, the Service path, resources, data, application config, and status propagation time.

## 2. Distinguishing Five Easily Confused Status Layers

| Signal | Meaning | What You **Cannot** Conclude |
|---|---|---|
| `Pod.status.phase: Running` | Pod is bound to a node, containers have been created, and at least one container is running or restarting. | The app is ready; all containers are healthy. |
| `containerStatuses[].ready` | Ready status of a single container, governed by readiness probe and lifecycle. | The whole Pod is Ready if another container is unready or a readiness gate is unmet. |
| `Pod.status.conditions[type=ContainersReady]` | Applicable containers have reached readiness per kubelet. | Pod's custom readiness conditions are satisfied. |
| `Pod.status.conditions[type=Ready]` | Pod is Ready per its containers and configured additional conditions. | Service selector matches the Pod, or clients can definitely connect. |
| `EndpointSlice.endpoints[].conditions.ready` | Endpoint is published as ready by EndpointSlice mechanics, subject to Service and terminating exceptions. | Every client request has reached or will reach this endpoint; state propagation has zero lag. |

Example:

```text
NAME                    READY   STATUS    RESTARTS   AGE
web-6c58d6c8d7-k2m8p   0/1     Running   0          25s
```

`0/1 Running` can be completely legitimate: the container process is running, but the readiness probe has not succeeded yet. `Running` status is **not** a reason for a Service to automatically forward requests to the Pod.

### 2.1 Container Readiness vs. Pod Ready Condition

A Pod may contain one or more app containers. For each container, the kubelet determines readiness from its probe if declared, or from default running state when **no** readiness probe exists. Kubernetes then aggregates container statuses into `ContainersReady` and `Ready`.

- **With a readiness probe:** while the probe has not passed per rules, the container is treated as **not Ready** even if the process is running; probing continues over the Pod's lifetime.
- **Without a readiness probe:** once the container starts and related conditions pass, it may be considered Ready **without ever testing** HTTP/TCP or the app's request-handling capability.
- **Multi-container Pods:** one unready container can keep `ContainersReady=False` and `Pod Ready=False`, even if the web container handles HTTP normally.
- **With `spec.readinessGates`:** Pod Ready also requires every declared custom condition to be `True`; a missing condition or `False/Unknown` keeps the Pod unready.

This explains why a Pod whose app answers `curl localhost` can still display `READY 0/2`, and why a Pod can show `1/1 Ready` yet lack an active Service endpoint.

### 2.2 Readiness Does Not Automatically Restart Containers

A failing readiness probe typically marks the container/Pod **NotReady**, reducing its eligibility for new traffic via matching Services. **Readiness failure does not automatically restart the container.** If a process is hung or unrecoverable, evaluate `livenessProbe`, `startupProbe`, application design, and other recovery mechanisms.

Readiness can flip back and forth:

```text
App starts → NotReady → Ready → NotReady → Ready → ... → Terminating
             loading    serving  overloaded recovered    draining traffic
```

If readiness always returns Ready just because the process is alive, the Service may send traffic before the app can handle it. Conversely, if readiness depends heavily on external services, a brief outage in one dependency can push **all replicas NotReady at once**, amplifying the incident.

## 3. The Three Probe Types and When to Use Them

| Type | Question | Main Consequence on Repeated Failure |
|---|---|---|
| **Readiness** | Is the container ready to accept requests right now? | Container/Pod marked NotReady; normal endpoints excluded from new requests. **Does not restart on readiness fail alone.** |
| **Liveness** | Has the process entered a state requiring a restart to recover? | Kubelet may restart the container per Pod `restartPolicy` once threshold is exceeded. |
| **Startup** | Has initial application startup completed? | While startup probe has not succeeded, liveness and readiness are delayed; exceeding failure threshold can trigger container restart. |

**Readiness** suits representing initial cache loading, server startup, listener binding, or temporary inability to accept requests. **Liveness** should fail only when restarting is likely to recover the process. **Startup** helps slow-starting processes avoid premature liveness kills.

### 3.1 Supported Probe Mechanisms

Kubernetes supports these common check types:

| Probe Type | How It Runs | Succeeds When | What to Avoid |
|---|---|---|---|
| `httpGet` | Kubelet sends HTTP GET to Pod IP/port/path, unless host is overridden. | HTTP status code in **200 to 399** per HTTP probe rules. | Targeting missing paths, wrong ports, unexpected redirects, or always returning 200 when unready. |
| `tcpSocket` | Kubelet attempts to open a TCP connection to the target port. | TCP handshake succeeds. | Assuming an open TCP port proves business/database health. |
| `exec` | Runs a check command **inside the container**. | Command exits with code `0`. | Heavy/slow commands, relying on shells/tools missing from image, or causing side effects. |
| `grpc` | Kubelet invokes the gRPC health checking protocol. | Health check reports serving status per protocol. | Using named ports instead of numeric ports, or forgetting to implement the gRPC health service. |

Kubelet HTTP/TCP probes normally hit the **Pod IP**, not the Service IP. If an app listens only on `127.0.0.1:8080` inside the Pod network namespace, kubelet HTTP probes to Pod IP:8080 may fail even though `curl localhost` inside the Pod works. Fix the app's **bind address**, not just `containerPort` in YAML.

### 3.2 Parameters Controlling Timing and Thresholds

| Field | Role | Typical Default Probe Value |
|---|---|---|
| `initialDelaySeconds` | Delay after container start before probing begins, unless superseded by startup probe. | `0` |
| `periodSeconds` | Scheduled interval between checks. While NotReady, kubelet may run readiness probes faster for quicker updates. | `10` seconds |
| `timeoutSeconds` | Time limit per individual probe attempt. | `1` second |
| `successThreshold` | Consecutive successes required to transition from failed to passing. | `1`; must be `1` for liveness/startup |
| `failureThreshold` | Consecutive failures before transitioning to failed state. | `3` |

**Example:** `periodSeconds: 5`, `failureThreshold: 3` means that after a Ready app starts failing continuously, roughly three consecutive failed attempts (plus execution time and scheduling) are needed before turning NotReady. **Do not** treat multiplying these two numbers as a hard SLA on when traffic stops: the kubelet, EndpointSlice controller, and dataplane all have propagation delays, and existing requests may persist.

Raising readiness `successThreshold` reduces Ready/NotReady flapping at the cost of delaying a Pod's return to traffic. Do not set timeouts shorter than healthy response times; also avoid expensive probes that add load to the app itself.

## 4. Complete Example: Deployment With Readiness and Matching Service

Assume the lab namespace `health-lab` **already exists**. The following `web.yaml` file defines two Nginx replicas, an internal Service, and an HTTP readiness probe checking `/` on container port named `http`.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: health-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: health-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Tracing the path:

1. Nginx in this illustrative image **normally listens on TCP/80 per app configuration**; `containerPort: 80` is informational metadata and does not open the socket by itself.
2. `startupProbe` checks that the app has started. Until it passes, readiness and liveness probes (if present) stay inactive.
3. `readinessProbe.httpGet.port: http` resolves to named port `http`, which here is `80`. The kubelet sends GET `/` to the Pod to determine container readiness.
4. Both Deployment Pods carry label `app: web`. The Service also selects `app: web` **within the same namespace `health-lab`**.
5. The Service accepts traffic on port 80 and uses `targetPort: http` to forward to the Pod's port named `http`. This port must match the **actual listener**.
6. Once Pods report Ready, EndpointSlices for the Service reflect eligible backends. When readiness fails, the corresponding backend is typically excluded from ready endpoints for new traffic.

In production, images, authorization policies, resource requests/limits, probes, thresholds, network rules, and HTTPS must match actual application requirements; this example primarily illustrates mechanics. A `/` endpoint returning HTTP 200 does not thoroughly verify business system health.

### 4.1 Changing Readiness Without Changing Application Code

If you change `readinessProbe.httpGet.path` to a path **missing** in default Nginx—say `/definitely-not-found`—the kubelet typically gets HTTP 404. The Nginx process continues running and the Pod can stay `Running`, yet the container is unready and the Service gets no ready endpoint from that Pod. You do not need to change `Service.port` or `containerPort` to trigger this state.

Run this experiment only in an **authorized lab**; restore `path: /` after observing. If both replicas use the broken readiness path, the Service retains its ClusterIP but has **no Ready backends** to forward traffic to.

### 4.2 Why Probes Should Not Restart Overloaded Applications

Suppose an app returns readiness `503` when its queue fills up. Kubernetes can stop selecting that Pod as a backend for new requests temporarily, letting load subside while the app finishes in-flight work. If you used **liveness** for the same "busy" signal, the kubelet would restart the Pod right at peak traffic, dropping active connections and shifting extra load onto remaining replicas.

Fail liveness only when there is solid reason to believe **a restart resolves the problem**. Readiness endpoints should be fast, lightweight, time-bounded, non-mutating, and tailored to the application's actual serving capability.

## 5. From Container Ready to Pod Ready and EndpointSlice

### 5.1 A Pod Is Ready Only When All Required Conditions Are Met

Suppose a Pod runs two containers: `web` and `sidecar`. If `web` is Ready while `sidecar` is unready, the Pod can display `READY 1/2` and `ContainersReady=False`. A Service selecting this Pod typically will not include it among ready backends, even when `web` returns HTTP 200.

When a Pod declares custom `readinessGates`, having **all containers Ready** is still not enough:

```yaml
# Snippet from Pod.spec or Deployment's spec.template.spec.
readinessGates:
  - conditionType: "example.com/ExternalDependencyReady"
```

This is a **syntax illustration**, not an auto-populating feature. Kubernetes does not verify `example.com/ExternalDependencyReady` automatically; an authorized controller/agent must update `Pod.status.conditions` with that `type`. If the condition is missing or anything other than `True`, `Pod Ready` remains unmet. **Do not add readiness gates to a workload unless a component is responsible for updating the condition.**

Kubelet conditions like `ContainersReady` and `Ready` can be read from `Pod.status.conditions`. Never manually write `status` into a manifest expecting the API server to force a Pod Ready.

### 5.2 Services Select Pods First, Then Evaluate Endpoint Usability

For a standard Service with `spec.selector`, the logical chain is:

1. **Pod in the same namespace** as the Service with **labels matching the selector**.
2. Pod has an IP address and sufficient metadata to be represented as a Service endpoint. The EndpointSlice controller watches Pod status.
3. Pod Ready status determines whether the endpoint is normally marked `ready: true`; `serving` and `terminating` fields express Pod termination states.
4. The Service dataplane (kube-proxy or equivalent) uses eligible endpoints to distribute traffic according to cluster networking and settings.

**Key takeaway:** Pods **do not need to be manually "added to the Service list"** when a selector-based Service and controllers are operating normally. However, a Pod can appear in an EndpointSlice with **`ready: false`** rather than disappearing altogether; inspect `conditions`, do not just count IP addresses.

The diagram below shows one Service with both a Ready Pod and a NotReady Pod:

```mermaid
flowchart LR
    S["Service web:80"] --> ES["EndpointSlice for web"]
    P1["Pod web-1<br/>Ready=True"] --> ES
    P2["Pod web-2<br/>Ready=False"] --> ES
    ES --> R["Endpoint 1<br/>ready=true"]
    ES --> N["Endpoint 2<br/>ready=false"]
    R --> T["Can receive new traffic"]
    N --> X["Normally not selected"]
```

This shows **published endpoint state**, not all behavior of existing or persistent connections. Connections opened before a Pod became NotReady may not be severed immediately, and state synchronization takes time.

### 5.3 `ready`, `serving`, and `terminating` Conditions

In modern Kubernetes, EndpointSlice can represent:

| Condition | Common Meaning for Pod-Backed Endpoints | Notes |
|---|---|---|
| `conditions.ready` | Endpoint is ready for Service use under normal conditions. | For terminating endpoints, typically `false`; **exception** when Service enables `publishNotReadyAddresses`. |
| `conditions.serving` | Endpoint can currently serve traffic per readiness status, even while terminating. | Lets dataplanes handle draining in finer detail. |
| `conditions.terminating` | Endpoint belongs to a Pod currently terminating. | Typically should stop receiving new requests and allow app traffic draining. |

**Illustrative partial EndpointSlice example**, not a resource to `kubectl apply`:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  namespace: health-lab
  labels:
    kubernetes.io/service-name: web
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 80
endpoints:
  - addresses: ["10.244.1.25"]
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: health-lab
      name: web-example-ready
  - addresses: ["10.244.2.32"]
    conditions:
      ready: false
      serving: false
      terminating: false
    targetRef:
      kind: Pod
      namespace: health-lab
      name: web-example-notready
```

The IP addresses, Pod names, and status fields above are **hypothetical**. On a live cluster, read the EndpointSlices returned by the API. A single Service can span **multiple EndpointSlices**, so inspect all of them rather than concluding from a single slice.

When a Pod begins **terminating**, its endpoint may still appear with `ready` typically flipping to `false` to avoid new traffic; `serving` can indicate whether it remains capable of finishing in-flight traffic during drain. Exact behavior across dataplanes, Ingress, Gateway, external load balancers, and long-lived connections must be verified separately; readiness **does not guarantee** instant termination of every connection.

### 5.4 Important Exception: `publishNotReadyAddresses`

Services have an option `spec.publishNotReadyAddresses: true`, often used in distributed peer-discovery or bootstrapping scenarios. On such a Service, endpoints are treated as ready in `conditions.ready` **without strictly reflecting Pod Ready**, enabling early address publication.

```yaml
# Service.spec snippet; enable only when the application has a specific need.
publishNotReadyAddresses: true
```

Consequently, if you see an endpoint with `ready: true`, verify **whether the Service has `publishNotReadyAddresses` enabled** before concluding all backend Pods passed readiness probes. Never toggle this flag as a workaround for a broken probe: it can route clients to **unready** Pods.

Additionally, Services **without selectors** can attach to EndpointSlices managed directly by operators/controllers; `ExternalName` Services use DNS redirection instead. Such setups do not follow the automatic "selector → Pod Ready → EndpointSlice" pipeline described above.

## 6. Readiness During Rollouts, Autoscaling, and Pod Termination

### 6.1 Startup and RollingUpdate

In a `replicas: 3` Deployment, an image update proceeds roughly like this:

| Stage | New Pod | Service | What to Watch |
|---|---|---|---|
| Pod created and scheduled | `Pending` → `Running`, not yet Ready. | Normally does not pick new Pod as backend yet. | Image pull, startup, readiness events. |
| Startup probe succeeds | Readiness evaluation begins. | Still excluded while Pod is unready. | Health endpoint, port, dependencies. |
| Readiness meets requirements | `Pod Ready=True` (if other gates pass too). | Endpoint published Ready after sync. | EndpointSlice and traffic metrics. |
| Pod loses readiness | `Ready=False`; process may still run. | Endpoint normally excluded from new requests. | App logs, dependency faults, resources. |
| Pod gracefully deleted | Enters terminating, runs `preStop` if present, receives stop signal per runtime. | Endpoint marked terminating; needs time to drain traffic. | `terminationGracePeriodSeconds`, in-flight connections. |

A Deployment can set `minReadySeconds`: a Pod must remain continuously Ready for that duration before being counted **Available**, alongside other Deployment conditions. Thus `status.readyReplicas` and `status.availableReplicas` are not always equal. `kubectl rollout status` tracks rollout progress, yet does not replace real client HTTP checks or business error monitoring.

**Flapping readiness** can prevent a ReplicaSet/Deployment from reaching expected availability, delaying or timing out rollouts and disrupting load balancing. Investigate root causes in events and app metrics rather than arbitrarily inflating probe thresholds.

### 6.2 Do Not Rely on Readiness as the Only Drain Mechanism

When an app receives a shutdown signal, the goal is usually to stop accepting new requests and finish in-flight ones. Kubernetes coordinates termination steps, endpoint updates, and grace timeouts. Because components update **asynchronously**, apps should implement graceful shutdown, bounded request handling, and sufficient `terminationGracePeriodSeconds`. If using Ingress/Gateway, service mesh, or external load balancers, verify their draining mechanics as well.

Readiness probes **do not guarantee zero downtime** with a single replica, a Deployment strategy allowing zero available replacements, insufficient cluster capacity, misconfigured probes, or persistent connections still hitting the old Pod.

### 6.3 Autoscaling Does Not Automatically Guarantee Ready Backends

HorizontalPodAutoscaler can increase replicas when metrics trigger scaling, yet new Pods must still pull images, schedule, start up, and pass readiness before acting as normal backends. If autoscaling spawns many unready Pods, desired replicas rise while actual request-serving capacity lags. Monitor `desiredReplicas`, `readyReplicas`, startup latency, ready endpoint counts, and latency/error rates together.

## 7. Hands-On Verification With kubectl

The commands below use namespace `health-lab` and the `web.yaml` example. You need a lab cluster and appropriate permissions. Separate **read-only**, **resource-creation**, and **observation** steps clearly.

### 7.1 Check Cluster, Namespace, and Configuration (Read-Only)

```bash
kubectl config current-context
kubectl get namespace health-lab
kubectl api-resources --api-group=discovery.k8s.io
kubectl explain deployment.spec.template.spec.containers.readinessProbe
kubectl explain service.spec.publishNotReadyAddresses
```

If `health-lab` does not exist yet, create it only on an **authorized lab cluster**:

```bash
kubectl create namespace health-lab
```

If you lack permission to create namespaces, use an assigned lab namespace and **update `metadata.namespace` in both the Deployment and the Service**.

### 7.2 Validate and Deploy the Manifest (Modifies Cluster at Apply)

```bash
# Validate schema/admission via API server without persisting objects.
kubectl apply --dry-run=server -f web.yaml

# Preview expected changes; may exit with code 1 when diffs exist.
kubectl diff -f web.yaml

# Run only after confirming context points to your lab cluster.
kubectl apply -f web.yaml

# Wait for Deployment rollout completion per controller status.
kubectl rollout status deployment/web -n health-lab --timeout=120s
```

Server-side dry-run requires compatible RBAC, namespace, and admission rules; passing it **does not prove** the app responds over HTTP or that the Service dataplane routes traffic to the right endpoints.

### 7.3 Inspect Pod Readiness and Probes (Read-Only)

```bash
kubectl get deployment web -n health-lab
kubectl get pods -n health-lab -l app=web -o wide
kubectl describe deployment web -n health-lab
kubectl get events -n health-lab --sort-by=.metadata.creationTimestamp
```

Once you have an actual Pod name, substitute `<pod-name>` in:

```bash
kubectl describe pod -n health-lab <pod-name>
kubectl get pod -n health-lab <pod-name> -o yaml
kubectl logs -n health-lab <pod-name> -c nginx
kubectl get pod -n health-lab <pod-name> -o jsonpath='{.status.conditions}'
```

Focus on:

- Each container's `status.containerStatuses[].ready` and `status.conditions` for `type: ContainersReady`, `type: Ready`, or custom readiness gates.
- `Readiness probe failed` errors in events: `connection refused`, `timeout`, or failing HTTP status codes.
- App startup logs and actual health paths; a Pod can be `Running` while probing the wrong port/path.
- If no probe errors appear yet the Pod stays unready, check init/startup, non-running containers, `readinessGates`, and related conditions.

To match the Service with endpoints:

```bash
kubectl get service web -n health-lab -o yaml
kubectl get pods -n health-lab -l app=web --show-labels
kubectl get endpointslices -n health-lab -l kubernetes.io/service-name=web
kubectl get endpointslices -n health-lab -l kubernetes.io/service-name=web -o yaml
```

Read `Service.spec.selector`, `Service.spec.ports[*].targetPort`, `publishNotReadyAddresses`, and `EndpointSlice.endpoints[].conditions`. If selectors do not match Pod labels or Service and Pod sit in different namespaces, adding readiness probes will **not** fix missing Service endpoints.

### 7.4 Testing Live Requests

You can test connectivity from an **authorized test Pod** inside the cluster by calling `http://web.health-lab.svc:80/`, validating DNS, Service, and networking along the real app path. When no test Pod is available, port-forward offers an alternative check:

```bash
# Terminal 1: open a temporary tunnel to a Pod selected by the Service.
kubectl port-forward -n health-lab service/web 18080:80

# Terminal 2: call from the workstation running kubectl.
curl --max-time 5 -v http://127.0.0.1:18080/
```

**Note:** `kubectl port-forward` uses a dedicated channel via the API/kubelet and can reach a chosen Pod directly; it **does not test the full DNS → ClusterIP → EndpointSlice → dataplane path** used by in-cluster Pods. Port-forward success does not prove the Service works for all clients.

## 8. Failure Scenarios and Finding the True Cause

| Observation | Common Possibility | Priority Check |
|---|---|---|
| Pod `Running`, `READY 0/1`, app logs normal | Wrong readiness URL/port; app not actually ready yet. | `kubectl describe pod`, probe path/port, test health endpoint appropriately. |
| Probe `connection refused` | No listener on Pod IP:port; app bound only `127.0.0.1`; port not open yet. | Check logs, bind config, live listeners, and Pod IP. |
| Probe `HTTP 404` | Path missing or reverse proxy/routing misconfigured. | Match `httpGet.path` against actual health routes. |
| Probe `timeout` | App responds slowly, `timeoutSeconds` too short, CPU/network saturation. | Latency logs/metrics, limits/requests, node pressure, probe config. |
| Sidecar unready while web container is Ready | Overall Pod not Ready yet. | Inspect `containerStatuses` and Pod-wide `ContainersReady`. |
| ContainersReady=True but Pod Ready=False | Unsatisfied readiness gate or extra condition. | Inspect `spec.readinessGates` and `status.conditions`. |
| Pod Ready yet Service has no endpoints | Selector mismatch, different namespace, missing Pod IP, EndpointSlice controller/policy issue. | Compare Pod/Service labels, namespaces, and all EndpointSlices for the Service. |
| EndpointSlice shows Pod with `ready: false` | Pod is unready or terminating. | Check `serving`, `terminating`, Pod conditions, and deletion timestamp. |
| EndpointSlice `ready: true` yet Pod unready | Service may have `publishNotReadyAddresses: true` or endpoints are externally managed. | Inspect Service, EndpointSlice type, and managing controller. |
| Ready endpoint still returns 5xx | Health endpoint too shallow, business errors, uneven traffic. | Compare readiness signal against real request metrics/errors; inspect app and downstream. |
| Pod flaps Ready/NotReady continuously | Flaky dependency, high load, overly sensitive thresholds, heavy health check. | Graph probe frequency, dependencies, latency, resources; tune from data. |
| Deleting Pod still receives requests | Endpoint propagation delay, long-lived connections, proxy/LB drain mechanics. | Check termination, `serving/terminating`, Ingress/Gateway, and graceful shutdown. |

### 8.1 Two Mistakes to Avoid

**Mistake 1: Deleting the readiness probe to "make the Pod Ready."** The Pod may appear Ready sooner without checks, yet clients will receive more errors when the app is unready. Fix the health endpoint or underlying cause instead.

**Mistake 2: Setting `failureThreshold` huge without investigating.** This keeps unhealthy backends in the ready pool longer. Thresholds should balance sensitivity against flapping based on **measured recovery times and data**, not guesswork.

### 8.2 Designing Health Endpoints as Part of Application Architecture

A well-designed readiness endpoint typically has these traits:

- **Fast, lightweight, time-bounded:** avoid heavy queries or mutating writes on every kubelet check.
- **Reflects the Pod's own serving ability:** listeners and internal components must be ready; do not blindly return 200 just because the process is alive.
- **Careful dependency selection:** if all replicas share one flaky database, flipping every Pod NotReady can leave the Service with zero backends. Consider degradation, circuit breakers, queuing, or cached responses where appropriate.
- **Supports reversible recovery:** readiness can toggle False and back to True without restarts, whereas liveness is reserved for cases genuinely needing restarts.
- **Appropriately secured:** probe paths should not leak secrets, sensitive config details, or expose control actions.

## 9. Controlled Practice Exercise

**Context:** A team deploys two Nginx replicas in lab namespace `health-lab`. The objective is to verify **Pod Running does not guarantee Ready**, readiness controls ready endpoints, and recovery requires no process restarts.

1. **Read the manifest:** identify the `startupProbe`, `readinessProbe`, and `Service.spec.selector/targetPort` sections. Explain what actually makes Nginx listen on port 80.
2. **Deploy in the lab:** run `kubectl apply --dry-run=server`, `kubectl diff`, then `apply` on the confirmed context. Observe Pod, Deployment, and EndpointSlice.
3. **Record healthy state:** observe `Pod Ready=True`, `containerStatuses[].ready=true`, and endpoint `ready=true` (under standard Service rules); test HTTP from a lab client.
4. **Test broken readiness on a lab copy:** change path `/` to `/definitely-not-found` in the readiness probe and roll out. Predict `HTTP 404`, `READY 0/1`, and `EndpointSlice.ready=false`; compare with logs/Pod events. Do not run experiments in production.
5. **Restore:** revert `path: /` and observe readiness/endpoints returning to True. Distinguish readiness recovery from container restarts.
6. **Explain the exception:** if you add `publishNotReadyAddresses: true` to the Service, is EndpointSlice `ready` still trustworthy proof that the probe succeeded? Why shouldn't this flag be used to mask readiness failures?
7. **Assess availability:** if both Pods are NotReady, does the `ClusterIP` still exist? Is the client guaranteed HTTP 503, or does behavior depend on the dataplane/access path?

**Result notes:** The `ClusterIP` can remain even with zero Ready backends; client failures may manifest as connection failures, timeouts, or 503 depending on the layer—do not promise one fixed HTTP code. Once the probe is fixed and the app is healthy, the kubelet updates status and EndpointSlice controllers/dataplanes synchronize before the Service selects the backend again; this incurs latency.

## 10. Self-Check Questions

1. Why can a Pod show `STATUS Running` yet `READY 0/1`? What happens to Service traffic?
2. On consecutive `readinessProbe` failures, does the kubelet automatically restart the container? Which probe restarts a permanently deadlocked container?
3. In a two-container Pod where the web container is Ready and the sidecar is unready, what is `Pod.status.conditions[type=Ready]` usually?
4. What condition does `readinessGates` add to Pod Ready evaluation? What happens if no controller populates the custom condition?
5. An EndpointSlice contains a Pod's IP with `ready: false`. Can you conclude the Pod no longer exists?
6. How do `EndpointSlice.conditions.ready`, `serving`, and `terminating` differ during Pod deletion?
7. How does `Service.spec.publishNotReadyAddresses` affect conclusions drawn from `ready: true`?
8. Why is an HTTP probe returning 200 insufficient to prove the app can serve real traffic?
9. Why doesn't `kubectl port-forward service/web` succeeding guarantee another Pod can reach `web.health-lab.svc`?
10. When deploying a new version, why monitor `readyReplicas`, `availableReplicas`, rollout duration, and EndpointSlices together?

**Answer hints:** (1) Process is running, but probe or Pod conditions aren't met; Service generally excludes that backend. (2) No; liveness can restart past threshold, startup checks initialization. (3) Usually False. (4) Requires all specified conditions True; missing updates keep Pod unready. (5) No, unready endpoints may still be listed. (6) Ready reflects normal availability, serving indicates ability to keep serving while terminating, terminating marks deletion. (7) Can mark unready endpoints as ready; do not infer probe success from ready. (8) Endpoint tests only one route/capability; business logic and dataplane may still fail. (9) Port-forward tunnels via API/kubelet and skips full DNS/ClusterIP/policy checks. (10) They describe different availability layers and propagation delays.

## Official References

- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — probe types, thresholds, and kubelet handling.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod phases, Pod conditions, readiness gates, and lifecycle.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — `ready`, `serving`, and `terminating` conditions.
- [Kubernetes: Services](https://kubernetes.io/docs/concepts/services-networking/service/) — selectors, EndpointSlices, and `publishNotReadyAddresses`.
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates and availability conditions.

## Conclusion

Readiness is the signal enabling Kubernetes to **admit Pods to or remove Pods from the ready backend pool**, though it does not replace end-to-end service health monitoring. Clearly distinguish **container running → container Ready → Pod Ready → EndpointSlice ready → Service dataplane routing traffic**, while understanding exceptions like `readinessGates`, terminating Pods, and `publishNotReadyAddresses`. During troubleshooting, verify probes, Pod conditions, Service selectors, EndpointSlices, and real requests to operate safely toward desired state.

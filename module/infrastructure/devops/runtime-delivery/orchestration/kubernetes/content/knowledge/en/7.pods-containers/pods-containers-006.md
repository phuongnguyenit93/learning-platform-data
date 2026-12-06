# Shared Network Namespace, Pod Addresses, and localhost Communication

## 1. Lesson Objectives and Practical Scenario

In Kubernetes, a **Pod** is the smallest unit placed onto a node by the scheduler. A Pod may contain one application container or multiple tightly cooperating containers, such as a web app and a log-collecting sidecar, proxy, or health checker. Containers in the same Pod **share a network namespace**; they share the same IP address and network port space of the Pod.

Imagine an HTTP application running in container `web` on port `8080`, while container `proxy` needs to send requests to the app. If both containers belong to the **same Pod**, `proxy` can connect to `http://127.0.0.1:8080`. If `proxy` belongs to a **different Pod**, that address points to `proxy`'s own Pod, not `web`'s Pod. This subtle distinction is often the cause of `Connection refused` errors when designing and troubleshooting workloads.

This lesson belongs to the **Pods and Containers** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Understanding Pod networking properly helps you deploy and update Deployments, design Services, observe networking, read logs, and troubleshoot according to the **desired state** principle, while staying safe when using sidecars, RBAC, or NetworkPolicies.

After this lesson, you will be able to:

1. Explain what a network namespace is and what containers in the same Pod share.
2. Distinguish `127.0.0.1`/`localhost`, `Pod IP`, `Service ClusterIP`, and Service DNS.
3. Explain why two containers in the same Pod can use `localhost` while two different Pods cannot.
4. Recognize port conflicts, loopback-only binding bugs, and security boundaries of the Pod network model.
5. Run a lab with a two-container Pod, a client Pod, and a Service; observe directly the difference between intra-Pod and inter-Pod connections.

## 2. What Is a Network Namespace?

On Linux, a **network namespace** is an isolated space for networking resources such as network interfaces, IP addresses, routing tables, socket ports, and certain network state. Processes in different network namespaces can simultaneously use port `8080` on their own loopback addresses without conflicting with one another.

In Kubernetes, the runtime and cluster networking create the network environment for a **Pod**. Application containers in the Pod join **the same network namespace** (in the standard Pod networking case without `hostNetwork`). Consequently, they see in common:

- One set of network interfaces, `Pod IP` address, routes, and Pod network configuration.
- The same loopback address `127.0.0.1` (IPv4) or `::1` (IPv6 if supported by the environment).
- The same TCP/UDP port space: a listener in container A can be called by container B via loopback.
- The same outbound network path through the CNI plugin and cluster networking.

Yet **sharing a network namespace does not make two containers a single process or a single filesystem**:

| Component | Shared by Default Between Containers in the Same Pod? | Notes |
| --- | --- | --- |
| IP address and network ports | **Yes** | Same network namespace; avoid listener conflicts |
| `localhost` interface | **Yes** | Each container can connect to listeners of other containers in the Pod |
| Process space (PID namespace) | **No by default** | Can enable `shareProcessNamespace: true` if supported by the environment |
| Image root filesystem | **No** | Each container has its own filesystem; use appropriate volume mounts to share data |
| Process environment variables | **No** | Each container has its own `env`/`envFrom` configuration |
| CPU/memory limits and restart state | **Configured per container** | Each container can restart independently; all belong to the same Pod lifecycle |
| Node selected by scheduler | **Yes** | All containers in the Pod reside on the same node |

> Network namespace mechanics are described in Linux terms because it is the most common illustration environment. Kubernetes also supports other node platforms; runtime networking implementations may vary, but the model that **containers in the same Pod share Pod-level networking** remains the core takeaway.

### Illustration of Two Pods

```mermaid
flowchart LR
    subgraph P1["Pod A — IP: 10.244.1.12"]
        direction TB
        A["Container web<br/>listens :8080"]
        B["Container sidecar<br/>calls localhost:8080"]
        B -->|"127.0.0.1:8080"| A
    end
    subgraph P2["Pod B — IP: 10.244.2.21"]
        C["Container client"]
    end
    C -->|"10.244.1.12:8080"| A
```

The IPs in the diagram are illustrative examples, **not the default IP range of every cluster**. `localhost` inside Pod B cannot be used to reach `web` in Pod A; to go from Pod B to Pod A, use Pod A's IP or an appropriate Service.

## 3. Distinguishing `localhost`, Pod IP, and Service

### 3.1. `localhost` Is Scoped to the Network Namespace

`localhost` typically resolves to the loopback address `127.0.0.1` and/or `::1`. It always points to the network namespace that **the connecting process is using**:

- In container `web` of Pod A: `127.0.0.1:8080` is a port on Pod A.
- In container `sidecar` of Pod A: `127.0.0.1:8080` **is still a port on Pod A**.
- In container `client` of Pod B: `127.0.0.1:8080` is a port on Pod B, **not Pod A**.
- On a laptop running `kubectl`: `127.0.0.1:8080` is a port on the laptop, **not the Pod**, unless `port-forward` or another mapping is active.

If every Pod runs its own web server, they can all use port `80` without contention because each Pod has its own network namespace. Conversely, two containers **in the same Pod** cannot bind `0.0.0.0:80` with the same protocol if a listener already occupies that address/port.

### 3.2. Pod IP: Address for Pod-to-Pod Communication

A standard Pod has one IP address in the cluster network; all containers in the Pod share this address. View it with:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get pod shared-net -o jsonpath='{.status.podIP}'
```

On dual-stack clusters, `status.podIPs` can contain both IPv4 and IPv6 addresses. The IP range and routing reachability depend on cluster/CNI configuration and cannot be deduced from namespace or node names.

**A Pod IP is a network identity tied to the Pod's lifecycle, not a stable application endpoint.** When a Deployment replaces a Pod during a rollout, rescheduling, or replica change, the new Pod may receive a new IP. Restarting **one container** inside a Pod does not necessarily change the Pod IP; however, whenever the Pod sandbox/network environment is recreated, do not rely on the IP staying the same.

### 3.3. Service: Stable Access Point to a Set of Pods

A `type: ClusterIP` Service provides a stable logical access point for as long as the Service exists; controllers match Pods via label selectors and build EndpointSlices. Clients normally use **Service DNS** rather than hard-coding Pod IPs.

Example Service named `web-internal` in namespace `pod-net-lab`:

```text
http://web-internal:80
http://web-internal.pod-net-lab:80
http://web-internal.pod-net-lab.svc.cluster.local:80
```

The short form `web-internal` usually works in the same namespace due to Pod DNS search configuration. `cluster.local` is a common cluster domain, though it **can be customized** by cluster administrators; do not assume this suffix is mandatory across every cluster.

A Service selects **Pods by labels**, never directly by container name. Connections to `targetPort` arrive at the Pod's network address, and whichever container is listening on that port handles the request. Readiness and EndpointSlice state control whether a Pod is used as a ready endpoint.

### 3.4. Target Address Selection Table

| Source | Wants to Connect To | Which Address to Use? | Is `localhost` Correct? |
| --- | --- | --- | --- |
| Container A | Container B in the **same Pod** | `127.0.0.1:PORT` or Pod IP matching the listener | **Yes**, if the port is listening |
| Container in Pod A | Container in **Pod B**, even on the same node | Pod B's IP or Service DNS | **No** |
| Container in Pod A | App in Pod B on another node | Pod IP or Service DNS, if CNI/network policy permits | **No** |
| Operator machine | Container in a Pod | `kubectl port-forward`, Service/Ingress, or authorized access path | **Not directly**, unless forwarding is set up |
| Container in Pod A | That same container | `127.0.0.1:PORT` if listening | **Yes** |

## 4. A Shared Port: Declared vs. Actual Listening

Suppose a Pod has two containers:

```yaml
containers:
  - name: api
    image: your-registry/api:version
    ports:
      - name: http
        containerPort: 8080
  - name: metrics
    image: your-registry/metrics:version
    ports:
      - name: metrics
        containerPort: 9090
```

This is only a **Pod spec excerpt**, not a complete manifest, and image names are illustrative. Meaning:

1. Application `api` must **actually** open a listener on port `8080`; declaring `containerPort: 8080` only documents the port and **does not open it**.
2. Container `metrics` can connect to `http://127.0.0.1:8080` because they share a network namespace.
3. Container `api` can scrape metrics from `http://127.0.0.1:9090` if `metrics` is listening.
4. If both `api` and `metrics` try to listen on `0.0.0.0:8080` with the same protocol, one process will normally fail to bind, e.g., `address already in use`.

### 4.1. Binding to `127.0.0.1` vs. `0.0.0.0`

The bind address of an application determines which traffic can reach it:

| Listener Inside Pod | Same-Pod Container Calling `127.0.0.1:PORT` | Other Pod Calling `POD_IP:PORT` | Service Forwarding to `POD_IP:PORT` |
| --- | --- | --- | --- |
| `127.0.0.1:PORT` | Usually **works** | **No** | **No** |
| `0.0.0.0:PORT` (IPv4) | **Works** | **Works**, if network/policies permit | **Works**, if Pod is an eligible endpoint |
| `POD_IP:PORT` | **Not** via `127.0.0.1` unless another listener/forward exists | **Works**, if network/policies permit | **Works**, when Service targets the right port |

Explanation: `0.0.0.0` means **bind all IPv4 interfaces** of the Pod, not a destination URL for clients. A sidecar serving only internal Pod callers may intentionally bind `127.0.0.1` to avoid exposing a port on the Pod IP. Conversely, a web server receiving traffic from a Service must listen on the Pod IP address or appropriate interface, typically `0.0.0.0` for IPv4. With IPv6, `::` binding and IPv4/IPv6 dual-stack behavior depend on the application and OS.

**Impact on probes:** standard kubelet HTTP/TCP probes target the **Pod IP**, not loopback inside the container by default. If a web server binds only `127.0.0.1`, an `httpGet` or `tcpSocket` `readinessProbe` can fail even while a sidecar calls `localhost` successfully. To check a loopback-only listener, design an appropriate probe—such as an `exec` probe inside the container—or expose the readiness endpoint on an interface reachable by kubelet.

## 5. How Is a Pod Network Set Up?

Kubernetes defines the network model at the Pod level; implementation depends on the container runtime and cluster networking:

1. **Scheduler** selects one node for the entire Pod based on resources, taints/tolerations, affinity, and related constraints.
2. **Kubelet** on the node coordinates with the container runtime to create the Pod sandbox and containers.
3. The cluster network layer, typically via a **CNI plugin** or equivalent mechanism, sets up interfaces/routes and assigns the Pod IP and connectivity.
4. Containers in the Pod join the shared network environment; once ready, listeners can receive intra-Pod connections via `localhost` or inter-Pod connections via the Pod IP.
5. The Service dataplane (e.g., `kube-proxy` or alternative implementation) and DNS provide stable Service-level access decoupled from specific Pod IPs.

```mermaid
flowchart TD
    A["Deployment/Pod spec<br/>desired state"] --> B["Scheduler selects node"]
    B --> C["Kubelet and runtime create Pod sandbox"]
    C --> D["CNI/network layer assigns Pod IP and routes"]
    D --> E["Web and sidecar containers share Pod network"]
    E --> F["Pod IP: communicate with other Pods"]
    E --> G["localhost: communicate within same Pod"]
    H["Service + DNS + EndpointSlice"] --> F
```

Some CNIs use overlays; others use direct routing or eBPF-based dataplanes. You **do not need to know the internal implementation details of each CNI** to apply the `localhost` rule, though CNI, NetworkPolicy, and cloud setup can introduce differences in Pod-to-Pod connectivity.

### 5.1. Pods Share an IP, Without Long-Term Fixed IPs

- **Multiple containers in the same Pod:** share a Pod IP and can restart independently per policy; the Pod remains the scheduling unit.
- **New Pods created by a Deployment:** are distinct objects and may receive different IPs.
- **Service:** provides DNS and a logical VIP so clients do not track individual Pod replacements; controllers update EndpointSlices as ready Pods change.
- **StatefulSet:** provides more stable Pod names/network identities via headless Services and DNS, though the **Pod IP itself can still change** when a Pod is recreated.

## 6. Multi-Container Pod Design and Security Boundaries

A common pattern is a **sidecar**: an application and a helper that must remain close in lifecycle, data, or networking. For example:

- A proxy sidecar listening on `0.0.0.0:8080` accepts Service traffic and forwards to an app binding only `127.0.0.1:9000`.
- A log/telemetry sidecar communicates with the app over an intra-Pod port; both containers can also mount a shared `emptyDir` if file sharing is required.
- A helper container checks an internal endpoint of the app before exporting data to monitoring systems.

Do not pack two independent services into one Pod just because they call each other. Containers in the same Pod **share scheduling onto one node**, are usually created/deleted together, share Pod network failures, and cannot scale replica counts independently. Two separate Deployments with a Service enable independent scaling and upgrades when tight coupling isn't needed.

### 6.1. Why localhost Between Containers Is Not a Security Boundary

Containers in the same Pod share a network namespace, so **any container in the Pod** can attempt to connect to a listener on `127.0.0.1` or the Pod IP, depending on the app. Binding only to loopback prevents normal access **from other Pods**, yet **does not isolate containers within the same Pod**.

Kubernetes `NetworkPolicy` primarily selects and controls traffic **between Pods or between Pods and external network addresses** according to plugin capabilities; it does not provide an independent firewall between containers in the same network namespace. Therefore:

- Place only containers with compatible trust levels in the same Pod.
- Restrict Linux privileges/capabilities, service accounts, Secret mounts, and filesystem permissions per container.
- Avoid running untrusted helper containers as `privileged` or with `CAP_NET_ADMIN`, as they can affect the network environment shared by other containers.
- Use application-layer authentication/mTLS if sensitive data requires protection even between co-located components; do not assume `localhost` implies authentication.
- Restrict RBAC `pods/exec`, `pods/attach`, and `pods/portforward`; these permissions can expose sensitive processes or network paths used for diagnostics.

### 6.2. Exception: `hostNetwork: true`

When a Pod sets `spec.hostNetwork: true`, it uses the **node's network** instead of an isolated Pod network as in standard cases. Then `localhost` inside the Pod maps to the node's loopback; host ports may be occupied or conflict with other Pods/processes on the node, and `Pod IP` typically equals the node IP. DNS settings also need attention, such as `dnsPolicy: ClusterFirstWithHostNet` to preserve expected Service DNS resolution.

Use `hostNetwork` only for specific requirements after assessing security and port-conflict risks. **Do not apply `hostNetwork` to the lab below**: the lab needs an isolated Pod network model to observe `localhost` scope properly.

## 7. Lab: Two Containers Sharing a Pod IP, a Separate Client Pod, and a Service

**Goal:** experimentally demonstrate three facts:

1. Container `checker` can reach nginx via `http://127.0.0.1:80` because they are in the same Pod.
2. A separate `client` Pod **cannot** reach nginx via its own `127.0.0.1:80`.
3. The `client` Pod can reach nginx via **`shared-net`'s Pod IP or Service DNS `web-internal`**, when cluster networking has no blocking policy.

### 7.1. Safe Preparation

Use a running **kind/minikube/lab** cluster with `kubectl` and enough CPU/RAM for three containers. You need permissions to create/delete namespaces, Pods, Services, and run logs/`exec` in the lab namespace. **Do not run on a production context.**

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace pod-net-lab
```

**Replace `LAB_CONTEXT` with the actual context name** after checking. `get namespace` verifies whether `pod-net-lab` is already in use; if the namespace contains someone else's resources, choose your own lab namespace name and update all namespace references in the manifest/commands consistently before starting.

### 7.2. Create the Manifest

Save the following as `pod-network-demo.yaml` on your practice machine:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-net-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-net
  namespace: pod-net-lab
  labels:
    app: shared-net
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
    - name: checker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if wget -q -O /dev/null http://127.0.0.1:80; then
              echo "checker: localhost web OK"
            else
              echo "checker: waiting for web"
            fi
            sleep 5
          done
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: pod-net-lab
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-internal
  namespace: pod-net-lab
spec:
  type: ClusterIP
  selector:
    app: shared-net
  ports:
    - name: http
      port: 80
      targetPort: http
```

The manifest creates two Pods:

- **`shared-net`**: container `web` running nginx on port `80` and container `checker` polling `127.0.0.1:80`.
- **`client`**: a separate Pod running BusyBox to test connections to nginx from outside `shared-net`.

Service `web-internal` selects Pods by label `app: shared-net`. `targetPort: http` references the **port name `http`** on the `web` container inside the Pod; the Service does not target a container name.

This is a short-lived observation lab. In production, to recover Pods automatically after failures or node loss, place the Pod template inside a `Deployment` (or appropriate workload controller) rather than maintaining standalone Pods; replacing a Pod may change its IP, while the Service continues representing the application's logical endpoint.

### 7.3. Deploy and Inspect Addresses

```bash
kubectl --context LAB_CONTEXT apply -f pod-network-demo.yaml
kubectl --context LAB_CONTEXT -n pod-net-lab wait --for=condition=Ready pod/shared-net --timeout=120s
kubectl --context LAB_CONTEXT -n pod-net-lab wait --for=condition=Ready pod/client --timeout=120s
kubectl --context LAB_CONTEXT -n pod-net-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get service web-internal -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get endpointslices -l kubernetes.io/service-name=web-internal
```

Expectation: `shared-net` shows **2/2** containers Ready and **one** Pod IP; `client` shows **1/1** Ready and **a different Pod IP**. The Service has a `ClusterIP`, and the EndpointSlice lists an endpoint pointing to Pod `shared-net`. If not Ready, check `describe pod`, `logs`, and image pull status before testing networking.

Retrieve the individual IP addresses:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab get pod shared-net -o jsonpath='{.status.podIP}'
kubectl --context LAB_CONTEXT -n pod-net-lab get pod client -o jsonpath='{.status.podIP}'
```

**Observation to note:** both `web` and `checker` belong to the **same Pod record `shared-net`** and thus share the same IP address; Pod `client` has its own network namespace, so its `localhost` does not point to `shared-net`.

### 7.4. Test From Container `checker` in the Same Pod

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab logs pod/shared-net -c checker --tail=15
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/shared-net -c checker -- wget -q -O - http://127.0.0.1:80
```

Expectation: logs show `checker: localhost web OK`, and `wget` returns the nginx welcome HTML. Right at startup, `checker` may print `waiting for web` because both containers start around the same time before nginx finishes binding; seeing success lines afterward confirms the mechanism works.

Key detail: the `exec` command runs **inside container `checker`**, yet the request to `127.0.0.1:80` is served by nginx in **container `web`**. That is the direct result of sharing a network namespace.

### 7.5. Test `localhost` From Another Pod

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://127.0.0.1:80
```

**Expectation:** the request fails (`Connection refused` or equivalent), because Pod `client` has nothing listening on `127.0.0.1:80`. A non-zero exit code is the **expected result of this verification step**, not an error to fix.

### 7.6. Test Pod IP and Service DNS From Another Pod

First, take `shared-net`'s IP from step 7.3. Replace `SHARED_NET_POD_IP` in the command below with the real value, not the placeholder string:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://SHARED_NET_POD_IP:80
```

Next, without needing to know the Pod IP:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://web-internal:80
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://web-internal.pod-net-lab:80
```

Expectation: nginx HTML is returned via both the Pod IP and Service DNS. If Pod IP works while Service DNS fails, check CoreDNS, Pod DNS configuration, the Service, and EndpointSlices. If DNS resolves yet connections fail, check `targetPort`, readiness, CNI/NetworkPolicy, and logs.

> On IPv6-only clusters, URL syntax with IPv6 addresses requires square brackets, e.g., `http://[fd00::1234]:80`. In the IPv4 lab above, substitute the token with a URL format matching your cluster's `Pod IP`.

### 7.7. Distinguishing Your Laptop's localhost From the Pod's localhost

Open a separate terminal on the **machine running `kubectl`**:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab port-forward service/web-internal 8080:80 --address 127.0.0.1
```

While running, open `http://127.0.0.1:8080` in a browser on that machine. Now your laptop's `localhost` reaches nginx **because an active `port-forward` tunnel is forwarding traffic**, not because your laptop shares a network namespace with the Pod. Press `Ctrl+C` to end the session.

This is a temporary diagnostic tunnel, not an Ingress or LoadBalancer serving real users. By default keep `--address 127.0.0.1` to avoid unintentionally exposing a diagnostic port to other devices on your network.

### 7.8. Clean Up Resources After the Lab

Run only when namespace `pod-net-lab` was **created for this lab and holds no other resources**:

```bash
kubectl --context LAB_CONTEXT delete namespace pod-net-lab --wait=false
kubectl --context LAB_CONTEXT get namespace pod-net-lab
```

During cleanup, the namespace may briefly show `Terminating`. Watch until it becomes `NotFound`; if stuck, inspect resources and finalizers before intervening. Never delete the entire cluster, as it may serve other practice labs.

## 8. Common Network Errors and How to Analyze Them

| Symptom | Common Causes | Inspection / Resolution |
| --- | --- | --- |
| Sidecar calling `127.0.0.1:8080` fails | App not started yet, uses another port, or binds a different IP | Check per-container `logs`, `describe pod`, verify listening port |
| Two containers in same Pod fail with `address already in use` | Both bind the same address/protocol/port | Separate ports or redesign proxy; `containerPort` does not resolve conflicts |
| Calling `localhost` from Pod A does not reach Pod B | `localhost` is scoped to its own network namespace | Use Service DNS or Pod B's IP |
| `127.0.0.1` works inside Pod, calling Pod IP from another Pod fails | App binds only `127.0.0.1` or NetworkPolicy/CNI blocks it | Check bind address, Service `targetPort`, NetworkPolicy, routing |
| Service has ClusterIP but no Ready endpoints | Label selector mismatch or Pod not Ready | `get pods --show-labels`, `get endpointslices`, `describe pod` |
| Calling Pod IP works, calling Service DNS gives `bad address` | DNS broken, wrong name/namespace, wrong search domain | `get svc`, `cat /etc/resolv.conf` in client, check CoreDNS |
| DNS resolves to ClusterIP, yet connection times out | Service dataplane, policy, port, or endpoints misconfigured | Check Service, EndpointSlice, NetworkPolicy, CNI, node logs per permissions |
| Pod IP changes after Deployment update | Old Pod replaced and new Pod gets a different IP | Use Service DNS; do not persist Pod IPs in long-lived client configs |
| External client cannot reach Pod via `127.0.0.1` | That is the client machine's localhost, not the Pod's | Use `port-forward`, Ingress, or proper Service exposure |
| Pod with `hostNetwork` occupies node ports | Sharing the node's network namespace | Audit `hostNetwork`, ports/listeners on nodes, and deployment policies |

Useful observation commands before altering configuration:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab describe pod shared-net
kubectl --context LAB_CONTEXT -n pod-net-lab logs pod/shared-net -c web --tail=60
kubectl --context LAB_CONTEXT -n pod-net-lab logs pod/shared-net -c checker --tail=60
kubectl --context LAB_CONTEXT -n pod-net-lab get service web-internal -o yaml
kubectl --context LAB_CONTEXT -n pod-net-lab get endpointslices -l kubernetes.io/service-name=web-internal -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get events --sort-by=.metadata.creationTimestamp
```

`logs` requires `get` permission on `pods/log`; `exec` uses permissions on `pods/exec` (usually `create`). If you hit `Forbidden`, check namespace, ServiceAccount/user in kubeconfig, and RoleBindings following least privilege. Never grant `cluster-admin` merely to run a network test.

## 9. Frequently Misunderstood Scenarios

### 9.1. "Two containers share `localhost`, so do they share a filesystem?"

No. Networking and filesystems are separate boundaries. Container A can make HTTP calls to B via `localhost` yet will not automatically see files written by B inside its image directories. To share files, declare a shared volume (e.g., `emptyDir`) and mount it in both containers; manage permissions and data lifecycle carefully.

### 9.2. "A container binds only `127.0.0.1`; why can the sidecar reach it while the Service cannot?"

Because the sidecar shares the network namespace and therefore sees loopback listeners. Services normally forward traffic to the **Pod IP**: if the server does not listen on the Pod IP's interface, traffic from outside the Pod cannot reach it. Check the `bind address` before suspecting the CNI.

### 9.3. "Two Pods run on the same node; why doesn't `localhost` connect them?"

Being on the same node **does not mean sharing a network namespace**. Except for special configurations like `hostNetwork`, each Pod has its own network scope; Pods must use Pod IPs or Services routed by CNI to communicate.

### 9.4. "`containerPort: 8080` is declared, yet it is still unreachable?"

`containerPort` documents the port for the API/Services/probes and config clarity—**it does not start a listener**. Check application logs, startup command, bind address, and `targetPort`. Adding `containerPort` will not switch an application from port `3000` to `8080`.

### 9.5. "If a Pod has two containers, can `NetworkPolicy` isolate traffic between them?"

Normally **no**: they share the Pod IP and loopback. NetworkPolicy selects Pods by labels and governs traffic to/from Pods per CNI capabilities; it does not provide a per-container firewall inside one Pod. If independent networks or trust boundaries are required, split into separate Pods/Deployments and use Services and appropriate policies.

### 9.6. "Do an init container and an app container communicate over localhost concurrently?"

**Regular init containers** run and complete before app containers start, so there is no concurrent execution window to exchange HTTP traffic with app containers. With a **native sidecar container** (an init container with `restartPolicy: Always`, on supported Kubernetes versions), the sidecar keeps running alongside app containers; all concurrently running containers in the Pod share the same network environment. Distinguish lifecycle models when designing startup dependencies.

## 10. Self-Check

1. **Two containers A and B in the same Pod both try to bind `0.0.0.0:9000`. What usually happens?** They contend for the same socket address/protocol/port; one listener may fail to start. Separate the ports or adjust the proxy architecture.
2. **Does Pod X calling `http://127.0.0.1:80` automatically reach Pod Y on the same node?** No. Loopback belongs to Pod X's network namespace, except under special configs like `hostNetwork`.
3. **Why can the `checker` container in the lab reach nginx via `localhost`?** They belong to the same Pod `shared-net`, sharing IP, interfaces, and port namespace.
4. **Which address should the `client` Pod use to call `web` when target Pods may be replaced?** Service DNS such as `http://web-internal:80`, instead of hard-coding Pod IPs.
5. **An app binds only `127.0.0.1:8080`, while a Service sets `targetPort: 8080`. Can clients in other Pods connect?** Usually no; the Service sends to the Pod IP. You need an appropriate listener on the Pod IP or an externally reachable proxy.
6. **Does `containerPort` create a listener?** No; the application process itself must listen.
7. **How does a `hostNetwork: true` Pod differ from the lab?** It uses the node's network, so `localhost` points to the node's network namespace and can cause port conflicts on the host.
8. **Can NetworkPolicy isolate a `localhost` port between two containers in the same Pod?** Not in the standard NetworkPolicy model; both share one network namespace. Split Pods or enforce security at the application layer.

### Key Takeaways

- **The Pod is the network boundary:** containers in the same Pod share IP, interfaces, routes, and ports; `localhost` is shared within the Pod.
- **Different Pods have different `localhost`:** use Pod IP or—better for workloads with changing replicas—**Service DNS** to communicate.
- **Bind address governs reachability:** `127.0.0.1` serves Pod loopback; `0.0.0.0` accepts traffic on Pod interfaces; declaring `containerPort` does not open a port.
- **Pod IPs are not stable long-term addresses:** Deployments replace Pods during rollouts, rescheduling, and self-healing; Services and EndpointSlices decouple clients from Pod lifecycles.
- **Sharing a network means sharing a trust scope:** design sidecars carefully, protect exec/port-forward permissions, and avoid `hostNetwork` or extra network privileges unless truly needed.

When troubleshooting Kubernetes network errors, first determine **which network namespace the request originates from**, **whether it calls `localhost`, Pod IP, or Service**, and **which address/port the app actually binds**. These three questions quickly narrow down the cause before digging into CNI, DNS, NetworkPolicy, or controllers.

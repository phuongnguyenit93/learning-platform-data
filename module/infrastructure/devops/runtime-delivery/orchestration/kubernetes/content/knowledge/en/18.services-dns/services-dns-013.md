# Troubleshooting Services with No Endpoints, Wrong Ports, or Unresolved DNS

## 1. Three Similar Symptoms, Three Different Investigation Paths

Suppose a `checkout` Pod calls `http://catalog:80` and fails to connect. The operator checks and sees the `catalog` Service still exists with a `CLUSTER-IP`, and the `catalog` Deployment has Pods in `Running` state. Is Kubernetes DNS broken? Not necessarily. Client connection errors can arise from multiple distinct layers:

- **Service has no usable endpoints:** selector does not match Pod labels, Pods are unready, replicas equal 0, or EndpointSlices haven't synced. DNS and ClusterIP still exist, yet zero backends can accept connections.
- **Wrong port:** the client calls the wrong `Service port`, the Service sets a wrong `targetPort`, named port doesn't match the container port, or the process binds only `127.0.0.1` instead of the Pod IP.
- **DNS fails to resolve:** wrong Service name or namespace, incompatible `dnsPolicy` on the Pod, CoreDNS or DNS query path failure, or a NetworkPolicy blocking DNS queries.

All three faults can surface on the client as `connection refused`, `timeout`, `no such host`, or application errors; **never jump to a root cause from one error message**. Start where the request originates, check **which name, IP, port, and from which namespace** it calls, then verify layer by layer.

This lesson belongs to the **Services and DNS** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It brings together Pods, Deployments, Services, EndpointSlices, networking, readiness, RBAC, and autoscaling so you can deploy, monitor, and troubleshoot workloads under **desired state** and safe operations.

### Learning Objectives

After this lesson, you will be able to:

1. Trace and test the full path **client → DNS → ClusterIP/Service → EndpointSlice → Pod IP:targetPort → process**.
2. Distinguish **unresolved DNS**, **Service with no Ready endpoints**, and **wrong port/bind address** using targeted read commands.
3. Explain why `Pod Running`, `Service exists`, or `nslookup succeeds` is not enough to prove requests will succeed.
4. Read `selector`, Pod labels, `readiness`, `Service.port`, `targetPort`, named ports, and EndpointSlice conditions.
5. Diagnose DNS via `/etc/resolv.conf`, namespaces, `dnsPolicy`, search domains, and NetworkPolicies without prematurely altering CoreDNS.
6. Run an isolated lab, intentionally inject **all three faults**, and fix each one without altering CNI or nodes.

## 2. Path Model of an Internal Request

A `type: ClusterIP` Service creates a stable logical entry point. Clients normally call the Service name, DNS resolves it to the ClusterIP, and the cluster dataplane forwards traffic to a selected backend Pod.

```mermaid
flowchart TD
    C["Client Pod: GET http://catalog:80"] --> DNS{"Does DNS resolve catalog?"}
    DNS -->|No| D["Check name/namespace/resolv.conf/CoreDNS"]
    DNS -->|Yes, ClusterIP| S["Service catalog: port 80"]
    S --> E{"Does EndpointSlice have Ready endpoints?"}
    E -->|No| F["Check selector, Pod labels, readiness, replicas"]
    E -->|Yes| P["Dataplane forwards to PodIP:targetPort"]
    P --> L{"Is process listening on right IP/port?"}
    L -->|No| B["Check port, named port, 127.0.0.1 bind"]
    L -->|Yes| N{"Do policy/route/dataplane permit?"}
    N -->|No| Q["Check NetworkPolicy, CNI, node"]
    N -->|Yes| OK["App receives request; inspect HTTP/TLS/auth"]
```

This diagram shows the **diagnostic order**; DNS does not sit in the path of every packet. Once a client resolves and caches the result, connections use IP/port via kube-proxy (iptables, nftables, IPVS depending on version/config), CNI/eBPF, or another dataplane implementation.

### 2.1. Distinguishing the Objects

| Object | What Does It Store / Represent? | Inspected With |
| --- | --- | --- |
| **Service** | Name, `ClusterIP`, `selector`, `port`, `targetPort`, traffic policies | `kubectl get/describe svc` |
| **Pod** | Pod IP address, labels, container state, and readiness | `kubectl get/describe pod` |
| **EndpointSlice** | Backend addresses, ports, and conditions like `ready`, `serving`, `terminating` | `kubectl get endpointslices -l kubernetes.io/service-name=...` |
| **CoreDNS / cluster DNS** | Resolves service names by namespace/domain | `nslookup`/`dig` from client Pod, `resolv.conf` |
| **Dataplane** | Translates connections to Service IP/port onto backends | Live connection tests and CNI/kube-proxy telemetry per permissions |
| **NetworkPolicy** | Allow/deny ingress/egress rules if enforced by CNI | `kubectl get networkpolicies` and test from source Pod |
| **Application** | HTTP/TCP/UDP listener process and responses | Logs, probes, direct test to `PodIP:port` |

A Service having a ClusterIP **does not mean** it runs its own server container. ClusterIP is a **logical VIP**, while the app runs inside backend Pods.

### 2.2. Standard Read-Only Verification Sequence

For Service `catalog` in namespace `storefront`, a low-risk order is:

```bash
# 1. Confirm context, namespace, object names
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n storefront get svc catalog -o wide

# 2. Read selector and ports
kubectl --context LAB_CONTEXT -n storefront describe svc catalog

# 3. Read linked EndpointSlices
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog -o wide

# 4. Read candidate backend Pods, including labels and readiness
kubectl --context LAB_CONTEXT -n storefront get pods --show-labels -o wide
```

These commands are examples only; `LAB_CONTEXT` is a placeholder. Those specific lab resources aren't created until Section 8. In production, start with **read** permissions and confirm context before running any write command.

## 3. Case 1: Service Has No Endpoints

### 3.1. Selector Matches Pod Labels, Not Deployment Name

Example Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: storefront
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

For the controller to populate endpoints for this Service, Pods in namespace `storefront` must carry label `app: catalog`. The critical labels are **`spec.template.metadata.labels` on the Deployment**, not just outer `metadata.labels` on the Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-deploy
  namespace: storefront
spec:
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: example.invalid/catalog:v1
          ports:
            - containerPort: 8080
```

This Deployment snippet **illustrates structure only**; real deployments need operational fields and valid images. If the Service selects `app: catalog` while Pods carry `app: catalogue`, the Service still exists with an **empty** selector-matched backend set.

**Checks:**

```bash
kubectl --context LAB_CONTEXT -n storefront get svc catalog \
  -o jsonpath='{.spec.selector}{"\n"}'
kubectl --context LAB_CONTEXT -n storefront get pods --show-labels
kubectl --context LAB_CONTEXT -n storefront get pods -l app=catalog -o wide
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog -o yaml
```

If `get pods -l app=catalog` returns nothing, check actual Pod labels and namespace. **Never rush to patch labels on live Pods**: for workloads managed by Deployment/Helm/GitOps, fix the template/selector source so reconciliation doesn't revert your change.

### 3.2. Pod Running Does Not Equal Ready

Suppose two Pods carry matching labels, yet one shows `READY 0/1`. Possible causes:

- HTTP/TCP/exec/gRPC readiness probe failing, timing out, or targeting wrong port/path.
- App still starting, loading config/Secrets, or waiting on dependencies.
- Pod has an unsatisfied **readiness gate**.
- Container is crash-looping, OOMKilled, or hitting scheduling/image/volume errors.
- Pod is terminating and EndpointSlice updated its conditions accordingly.

Kubernetes normally admits only **ready endpoints** into the pool for new traffic. Inside EndpointSlice, alongside addresses sit conditions like `ready`, `serving`, and `terminating` tracking lifecycle. Never assume an endpoint **listed in YAML** is actively chosen for new connections.

```bash
kubectl --context LAB_CONTEXT -n storefront get pods -l app=catalog -o wide
kubectl --context LAB_CONTEXT -n storefront describe pod POD_NAME
kubectl --context LAB_CONTEXT -n storefront get pod POD_NAME \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
```

`POD_NAME` is a real Pod name from `get pods`. Multi-container Pods can stay `Running` while NotReady if any required container is NotReady; inspect all container statuses and readiness gates.

### 3.3. Scaled to Zero or Mid-Rollout Backend Gap

With `replicas: 0`, the Deployment has zero backend Pods, yet the Service **is not deleted** if managed as a separate object. For ClusterIP Services, DNS still resolves to the VIP while requests fail due to missing endpoints.

During a RollingUpdate or node outage, all old Pods may exit Ready before new Pods become ready. Even while `Service` and `Deployment` both exist, requests fail. Prevent this with accurate `readinessProbe`, sufficient replicas/capacity, safe update settings, and graceful shutdown.

### 3.4. Do Not Mistake a Selectorless Service for a Bug

A Service **omitting `spec.selector`** is not necessarily misconfigured: it may point to operator/controller-managed **manual EndpointSlices**, such as an off-cluster service. Never add a selector without knowing the architecture. This lesson focuses on **selector-based Services**, where Kubernetes builds EndpointSlices from Pod labels.

### 3.5. EndpointSlice Is the Primary Observation Source

`kubectl get endpoints` still appears in older guides, yet the `Endpoints` API is legacy and has representation limits at scale. **Inspect EndpointSlices first**:

```bash
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog -o yaml
```

If no EndpointSlices exist or slices contain no Ready endpoints, distinguish: **no Pods selected**, **Pods selected yet NotReady**, **selectorless Service**, or **controller still syncing**. With `publishNotReadyAddresses: true`, endpoint marking behaves differently for stateful peer discovery—**not a fix for failing web API readiness**.

## 4. Case 2: Wrong Service Port, targetPort, or Bind Address

A TCP/HTTP request needs at least four elements aligned: **DNS/IP destination, Service port, backend port, and process listening address**.

### 4.1. `port` Is What Clients Call; `targetPort` Is the Backend Port

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: storefront
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

With this Service, clients call:

```text
http://catalog:80/
    |
    | Service IP : 80
    v
Pod IP : 8080
```

If a client calls `http://catalog:8080` when the Service **exposes no port 8080**, the connection fails even though the Pod listens on 8080. That is a **wrong client port** error, not DNS or selector failure.

Conversely, if the Service port is `80` and `targetPort: 9090` while the app listens on `8080`, EndpointSlices still list Ready Pods, yet traffic forwards to the **wrong backend port**. Thus **Ready endpoints alone do not prove the right port is targeted**.

### 4.2. Named `targetPort` and Container Ports

A Service can declare:

```yaml
ports:
  - name: http
    port: 80
    targetPort: http
```

The backend Pod needs a matching port name:

```yaml
containers:
  - name: api
    image: example.invalid/catalog:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP
```

Named `targetPort: http` lets Kubernetes resolve the port name per selected Pod. If names mismatch (`http` on Service vs. `web` on Pod), the backend port fails to resolve cleanly. Check **EndpointSlice `ports`** to verify the resolved port alongside Pod `spec.containers[].ports`.

Declaring `containerPort: 8080` **does not open a TCP socket**. The app must start a server on the actual port. With numeric `targetPort: 8080`, `containerPort` is not strictly required by the kernel listener, yet declaring it keeps probes, named ports, and documentation accurate.

### 4.3. `127.0.0.1` Is Not the Pod IP

Inside a Pod's network namespace, a process binding `127.0.0.1:8080` listens only on **Pod loopback**. Another container **in the same Pod** can call localhost; Services, however, forward traffic to **Pod IP:8080**, not loopback.

| App Binds | Sidecar in Same Pod Calling `127.0.0.1:8080` | Another Pod Calling `PodIP:8080` | Via Service Targeting `targetPort: 8080` |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Works | Usually **fails** | Usually **fails** |
| `0.0.0.0:8080` | Works | Works if routes/policies allow | Works if endpoints/ports/policies align |
| `PodIP:8080` | Not via loopback | Works | Works |

`0.0.0.0` means **all IPv4 interfaces inside the current network namespace**, not all cluster nodes. For IPv6/dual-stack, verify socket listeners separately.

HTTP/TCP readiness probes run by kubelet hit the Pod IP and configured port. A loopback-only server often causes probes to fail. If a readiness probe checks another healthy port while the main Service port binds loopback, the Pod reports Ready while Service traffic fails; **probes must test the real serving endpoint**.

### 4.4. TCP, UDP, and TLS/HTTP Are Separate Layers

- A TCP Service pointing to a backend listening only on UDP on the same port number **will not work**.
- TCP handshake success does not prove valid HTTP paths; `404` indicates app routing/paths.
- `503` may come from a gateway/proxy or backend app; **never treat 503 as automatic proof of zero endpoints**.
- HTTPS sent to an HTTP backend (or vice versa) causes TLS/protocol errors even when DNS, endpoints, and ports are right.
- `connection refused` typically indicates no listener or dataplane rejection; `timeout` can indicate policies, routes, packet drops, backend overload, or unresponsive endpoints.

## 5. Case 3: Service DNS Fails to Resolve

### 5.1. Short Names, Namespaces, and Cluster Domain

Kubernetes configures Pod DNS with search domains for its current namespace. Service `catalog` in namespace `storefront` has a full name of the form:

```text
catalog.storefront.svc.<cluster-domain>
```

Under the common domain `cluster.local`, the name is:

```text
catalog.storefront.svc.cluster.local
```

**Never assume every cluster uses `cluster.local`.** Real cluster domains can differ. Inside a Pod with standard `dnsPolicy: ClusterFirst`:

| Client Pod | Queried Name | Expected Resolution |
| --- | --- | --- |
| Same namespace `storefront` | `catalog` | Normally resolves to Service `catalog` |
| Namespace `checkout` | `catalog` | Searches `checkout` first; **does not jump to `storefront`** |
| Namespace `checkout` | `catalog.storefront` | Normally resolves Service in `storefront` |
| Any namespace using cluster DNS | `catalog.storefront.svc` | Includes both namespace and `svc` |
| When actual domain is known | `catalog.storefront.svc.cluster.local.` | Absolute FQDN example if real domain is `cluster.local` |

A trailing dot `...local.` denotes an absolute FQDN, skipping search suffixes. In everyday ops, `service.namespace` or the FQDN matching actual cluster config suffices.

### 5.2. Working DNS Does Not Mean the Service Has Endpoints

For normal **ClusterIP** Services, DNS returns the Service VIP **even with zero Ready Pods**. This differs from Headless Services (`clusterIP: None`), where DNS resolves directly to endpoint addresses and depends on endpoint availability and `ready` conditions.

Therefore:

- `nslookup catalog` returning ClusterIP: **proves name resolution only**, not app connectivity.
- `wget http://catalog` failing: check EndpointSlices, ports, and the app.
- `nslookup catalog` returning nothing: focus on **name, namespace, and DNS path** before touching ports.

### 5.3. Inspect `/etc/resolv.conf` in the Actual Client Pod

```bash
kubectl --context LAB_CONTEXT -n storefront exec pod/CLIENT_POD_NAME -- cat /etc/resolv.conf
```

Structural example:

```text
nameserver 10.96.0.10
search storefront.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

The nameserver IP and domain are **examples**, not universal cluster values; some clusters use NodeLocal DNSCache or custom DNS. `search` expands short names across listed suffixes; `ndots` affects query order. Never assume `dnsPolicy: Default` or `None` handles dotless names identically.

### 5.4. `dnsPolicy`, `dnsConfig`, and `hostNetwork` Pods

| Pod DNS Setting | What to Check |
| --- | --- |
| `ClusterFirst` | Normal default for Pods needing Kubernetes Service DNS |
| `Default` | Inherits node DNS per kubelet policy; often lacks Service search domains |
| `None` + `dnsConfig` | Uses only custom resolver config; wrong nameserver/search breaks Service lookup |
| `ClusterFirstWithHostNet` | Required for `hostNetwork: true` Pods needing cluster DNS |

Never switch Pods to `hostNetwork: true` to work around DNS issues: doing so changes network namespaces, port exposure, and node security boundaries. Fix the Pod's DNS settings instead.

### 5.5. Distinguishing NXDOMAIN, SERVFAIL, and Timeouts

| DNS Symptom | Likely Meaning | Next Step |
| --- | --- | --- |
| `NXDOMAIN` / `no such host` | Queried name does not exist on that lookup path | Verify Service name/namespace, domain, search, Service type |
| `SERVFAIL` | Resolver failed to handle the request | Check CoreDNS/logs/plugins/upstreams per architecture |
| `connection timed out; no servers could be reached` | Client got no reply from DNS server | Check nameserver, `kube-dns` Service, NetworkPolicy, CNI, node |
| Internet names fail while internal Services resolve | Upstream/forwarder/egress DNS issue | Check DNS forwarding and egress; never touch Service selectors |
| Only one Pod fails DNS | Per-Pod `dnsPolicy`, `dnsConfig`, netns, or NetworkPolicy | Compare spec and `resolv.conf` against a healthy Pod |
| Old Service name still returned | DNS caching or external config | Check TTL, resolver/client caches, Service lifecycle |

**Important note:** BusyBox `nslookup` does not mirror every runtime resolver's behavior. Java, Go, glibc, and musl differ in caching, search handling, and timeouts; if failures occur only inside the app, inspect runtime DNS caching and timeouts too.

### 5.6. Minimal Evidence to Isolate DNS

From the **failing Pod itself**, test a known baseline Service alongside the target name:

```bash
kubectl --context LAB_CONTEXT -n storefront exec pod/CLIENT_POD_NAME -- nslookup kubernetes.default
kubectl --context LAB_CONTEXT -n storefront exec pod/CLIENT_POD_NAME -- nslookup catalog.storefront.svc
kubectl --context LAB_CONTEXT -n storefront exec pod/CLIENT_POD_NAME -- cat /etc/resolv.conf
```

`kubernetes.default` is the standard API server Service and confirms whether internal DNS works generally (without testing API auth). If `kubernetes.default` resolves while `catalog.storefront.svc` fails, check the target name/Service/namespace. If both fail from that Pod, check DNS policy, DNS server, and network path.

Within read permissions, inspect cluster DNS:

```bash
kubectl --context LAB_CONTEXT -n kube-system get service kube-dns
kubectl --context LAB_CONTEXT -n kube-system get pods
```

The `kube-dns` name and `kube-system` placement are **common conventions**, not guaranteed across every distribution. If absent or `Forbidden`, check platform docs or ask administrators rather than modifying CoreDNS yourself.

## 6. End-to-End Diagnosis Matrix

Run **two independent tests** whenever possible:

1. **Service name → ClusterIP:** verify DNS returns the VIP.
2. **Direct `PodIP:targetPort` → app:** verify backends directly accept traffic.

Then test **`ClusterIP:Service port`** to check the Service dataplane layer.

| DNS | EndpointSlice Ready | Direct `PodIP:targetPort` | `Service:port` | Primary Suspects |
| --- | --- | --- | --- | --- |
| Fails | Yes | Succeeds | Cannot use name | Name/namespace/resolver/DNS path |
| Works | No | No matching Pods or Pods NotReady | Fails | Selector, labels, replicas, readiness |
| Works | Yes | Fails | Fails | Wrong backend port/bind, NetworkPolicy, Pod process |
| Works | Yes | Succeeds | Fails | Wrong Service port, dataplane, policy, Service spec |
| Works | Yes | Succeeds | Succeeds | Core networking works; check HTTP/TLS/auth or intermittent faults |

This matrix is a **diagnostic guide**, not a substitute for checking NetworkPolicies and timing: direct `PodIP` traffic can also be blocked by policies, and Pod IPs/endpoints can shift between tests.

### 6.1. Mapping Client Errors to Layers

| Client Error | Valid Inference | What Cannot Be Inferred Yet |
| --- | --- | --- |
| `Could not resolve host` / `no such host` | Client obtained no IP for this name | Does not prove CoreDNS is down cluster-wide |
| `Connection refused` | Path replied rejecting session setup at listener | Could be missing endpoints, wrong port, or policy reject |
| `Connection timed out` | Connection did not establish before timeout | Could be packet drop, routing, overloaded backend, or policy |
| `HTTP 404` | An HTTP server answered | Could be wrong route/path, not necessarily a Service bug |
| `HTTP 503` | HTTP component replied unavailable | Could be gateway/sidecar/backend, not strictly EndpointSlice |
| `TLS handshake failure` | TLS compatibility/trust/cert/protocol mismatch | Does not point to wrong selector or DNS |

When debugging, record **full URL, protocol, port, caller source, DNS output, Service/EndpointSlice state, and timestamp**—far more useful than a screenshot of `STATUS=Running`.

### 6.2. Safe Testing Rules

- Favor `get`, `describe`, `logs`, and read-only DNS/HTTP queries with no side effects.
- Never test connectivity by mutating production API data. Use read-only health endpoints or test environments.
- Never `kubectl delete` Services/Pods, edit kube-proxy/CNI, or disable NetworkPolicies without evidence.
- Never enable `privileged`, `hostNetwork`, or `cluster-admin` just to "make it connect."
- On GitOps/Helm clusters, apply permanent fixes at the **desired-state source**; reserve live patches for labs or approved emergencies.

## 7. Edge Cases That Often Confuse Troubleshooting

### 7.1. EndpointSlice Lists Endpoints with `ready=false`

EndpointSlice is more than an IP list. During rollouts or termination, endpoints carry `ready=false`, `terminating=true`, or `serving` per API/version behavior. A Service can list endpoints in YAML yet have zero endpoints **eligible for new traffic**. Inspect conditions rather than just counting addresses.

### 7.2. `publishNotReadyAddresses`

`publishNotReadyAddresses: true` publishes unready endpoint addresses for specific peer-discovery needs, usually stateful cluster bootstrap. Never turn it on to paper over broken readiness probes, or requests will hit unready Pods.

### 7.3. NetworkPolicy and CNI

When both Pod IP and ClusterIP time out, suspect NetworkPolicy, CNI, or node firewalls—not just the Service spec. NetworkPolicy requires a **policy-enforcing CNI**; the existence of a NetworkPolicy object does not guarantee identical enforcement across every cluster.

For DNS timeouts, remember DNS is network traffic too: Pods may need explicit egress for UDP/TCP port 53 to cluster DNS resolvers. An egress policy allowing only HTTP often breaks DNS resolution silently.

### 7.4. `internalTrafficPolicy: Local` and Topology

`internalTrafficPolicy: Local` restricts internal ClusterIP routing to backends **on the same node** as the traffic source. If the source node lacks an eligible local endpoint, requests fail **even when Ready endpoints exist on other nodes**. Never assume every Service routes cluster-wide; inspect `internalTrafficPolicy`, topology hints, and related policies.

### 7.5. Protocols and Multiple Ports

With multi-port Services, every `ports[]` entry must be named per API rules. Named `targetPort` resolution relies on matching Pod container port names/protocols. A TCP Service does not forward UDP. In multi-container or sidecar Pods, verify which container listens on the target port rather than guessing from container names.

### 7.6. Headless and Selectorless Services

With **ClusterIP**, DNS returns a VIP even with zero backends. With **Headless** (`clusterIP: None`), DNS depends on endpoint addresses and returns empty/NXDOMAIN when none qualify. With **selectorless Services**, EndpointSlices must be managed manually or by a custom controller since Kubernetes cannot match Pods via selector. Adjust your debugging flow to the Service type rather than assuming one selector checklist fits all.

### 7.7. Passing `port-forward` Does Not Prove the Service Works

`kubectl port-forward` opens a debug tunnel through the Kubernetes API straight to a Pod; it bypasses the Service VIP/EndpointSlice path and can reach processes bound solely to localhost. Use `port-forward` to verify a process, yet always **test from another Pod via DNS/Service IP** to validate real in-cluster routing.

## 8. Lab: Reproducing and Fixing All Three Faults on a ClusterIP Service

### 8.1. Goals, Safety, and Sequence

This lab uses a **dedicated namespace `svc-dns-diag-lab`**, a two-replica HTTP Deployment, a ClusterIP Service, and a client Pod. Initially everything works cleanly. Then we inject and repair:

1. **No endpoints fault:** change the Service selector to a nonexistent label, inspect EndpointSlices and requests, then restore.
2. **Wrong port fault:** first call the wrong Service port, then intentionally change `targetPort: 9090` while the server listens on `8080`, inspect, and restore.
3. **DNS fault:** query a **nonexistent Service name** to contrast against the real name, using `/etc/resolv.conf` to understand namespace and search domains.

Run only on **kind/minikube or an authorized lab cluster**, never production. `kubectl patch` commands here **touch only the Service inside the lab namespace**—never modifying CoreDNS, CNI, Nodes, NetworkPolicies, or host networking.

Commands use **POSIX/Bash shell syntax**. In Windows PowerShell, JSON escaping for `kubectl patch -p` differs; adjust quotes appropriately rather than pasting raw Bash quoting blindly.

### 8.2. Check Context and Namespace Before Creating

`LAB_CONTEXT` is a placeholder—replace it with your verified context:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace svc-dns-diag-lab
```

If the namespace does not exist, `NotFound` is expected. If someone else owns that name, **never overwrite or delete it**; pick a unique name and update all manifests and commands consistently. Permissions needed: create Namespace, Deployment, Service, Pod, ConfigMap, and read/`exec` on Pods—no cluster-admin privileges required.

### 8.3. Complete Manifest: Backend, Service, and Client Pod

Save as `service-dns-diagnosis.yaml` on your lab workstation:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: svc-dns-diag-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: echo-page
  namespace: svc-dns-diag-lab
data:
  index.html: |
    hello-from-echo-api
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-api
  namespace: svc-dns-diag-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-api
  template:
    metadata:
      labels:
        app: echo-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              exec httpd -f -p 0.0.0.0:8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: echo-page
              mountPath: /www
              readOnly: true
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: echo-page
          configMap:
            name: echo-page
---
apiVersion: v1
kind: Service
metadata:
  name: echo-api
  namespace: svc-dns-diag-lab
spec:
  type: ClusterIP
  selector:
    app: echo-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: svc-dns-diag-lab
  labels:
    role: diagnostic-client
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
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
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Manifest explanation:**

- The Deployment runs two Pods serving BusyBox `httpd` on `0.0.0.0:8080`, accepting requests at **Pod IP:8080**.
- The ConfigMap mounts a read-only `index.html` with no credentials, allowing `readOnlyRootFilesystem: true` and non-root execution.
- HTTP readiness probe checks port 8080; Pods carry `app: echo-api` for Service selection.
- The Service exposes **port 80** for clients and forwards to **`targetPort: 8080`** on backend Pods.
- `dns-client` runs separately without exposing Service ports to test DNS/HTTP from the client perspective.
- The namespace enforces `restricted` Pod Security; Pods use no `hostNetwork`, `hostPath`, `privileged`, or Kubernetes API tokens.

### 8.4. Baseline: Confirm Everything Works

```bash
kubectl --context LAB_CONTEXT apply -f service-dns-diagnosis.yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  rollout status deployment/echo-api --timeout=180s
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  wait --for=condition=Ready pod/dns-client --timeout=120s
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab get endpointslices \
  -l kubernetes.io/service-name=echo-api -o wide
```

Expected: Deployment has **2 Ready replicas**, Service `echo-api` has a ClusterIP, and EndpointSlice lists two Ready backends (allowing a moment to sync). Verify DNS and HTTP:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Illustrative HTTP response:

```text
hello-from-echo-api
```

This is your **healthy baseline** before injecting faults. If the baseline fails, inspect Events, Service, EndpointSlices, Pod readiness, and logs before continuing; never stack new faults onto a broken baseline.

### 8.5. Fault A: Change Selector so Service Has No Endpoints

Inside the lab namespace only, change `spec.selector.app` to a label no Pod carries:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge -p '{"spec":{"selector":{"app":"no-such-backend"}}}'
```

Inspect Service and EndpointSlices:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get service echo-api -o jsonpath='{.spec.selector}{"\n"}'
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -T 3 -O - http://echo-api:80/
```

Once the EndpointSlice controller and dataplane sync, **no Ready endpoints match the selector**. `wget` is expected to **fail** (refused or timed out depending on dataplane). Meanwhile, `nslookup echo-api` still returns the **ClusterIP**, proving **working DNS does not imply the Service has backends**. Old connections may linger briefly due to conntrack; the lab issues fresh requests and inspects EndpointSlices.

Restore the selector:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge -p '{"spec":{"selector":{"app":"echo-api"}}}'
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Proceed to the next fault only after HTTP recovers.

### 8.6. Fault B1: Client Calls Wrong Service Port

The Service declares `port: 80` and `targetPort: 8080`. Call the wrong port:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -T 3 -O - http://echo-api:8080/
```

This is expected to **fail** because the Service **does not expose port 8080**. That is a **client-side Service port error**, even though backend Pods listen on 8080.

Verify immediately against the right port:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

It returns `hello-from-echo-api`. When debugging, never read `containerPort` on a Pod and assume clients call that same port on the Service.

### 8.7. Fault B2: Change `targetPort` to an Unlistened Port

Inside the lab, change only Service `targetPort` from 8080 to 9090:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge \
  -p '{"spec":{"ports":[{"name":"http","port":80,"targetPort":9090,"protocol":"TCP"}]}}'
```

Observe:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab get service echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get pods -l app=echo-api -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -T 3 -O - http://echo-api:80/
```

Expected:

- DNS still returns the **ClusterIP**.
- Pods remain **Ready** because the readiness probe checks container port 8080.
- EndpointSlice still lists Ready Pod IPs, yet **the Service target port changed to 9090**, where nothing listens.
- Calling `Service:80` fails because traffic routes to **PodIP:9090**, not due to DNS or missing Pods.

Cross-check by calling **`PodIP:8080`** directly from the client (replace `WEB_POD_IP` with an actual IP from `get pods -o wide`):

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://WEB_POD_IP:8080/
```

If `PodIP:8080` works while `Service:80` fails, that strongly proves **Pod networking and the app are healthy, and the fault is Service `port`/`targetPort` or dataplane**.

Restore:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge \
  -p '{"spec":{"ports":[{"name":"http","port":80,"targetPort":8080,"protocol":"TCP"}]}}'
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

If requests take a moment to recover, wait for Service/EndpointSlice/dataplane convergence and re-inspect Pod/Service state. Never delete the Service to "force a refresh" when only a spec edit is needed.

### 8.8. Fault C: Query a Nonexistent DNS Name

This DNS test **changes neither CoreDNS nor the Service**:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api-typo
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api.svc-dns-diag-lab.svc
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- cat /etc/resolv.conf
```

Expected: `echo-api-typo` fails to resolve in standard Kubernetes DNS, while `echo-api` and the namespaced name succeed. If your environment uses wildcard DNS or special forwarders, typo behavior may differ; inspect the exact returned name and IP rather than relying strictly on one error string.

To distinguish **broken cluster DNS from a misspelled name**, test a known baseline Service:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup kubernetes.default
```

If `kubernetes.default` and `echo-api` resolve, the `echo-api-typo` failure is a **bad queried name**, not a cluster-wide CoreDNS outage. For cross-namespace Services, use `service.namespace` rather than relying on short names and search paths.

### 8.9. Verify Full Recovery After All Faults

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get service echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get pods -l app=echo-api -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Successful completion signs: **selector `app: echo-api`**, Service port **80**, `targetPort` **8080**, Ready backend Pods, Ready endpoints in EndpointSlice, and client receiving **`hello-from-echo-api`**. In real clusters, this verifies the network path only; business logic and SLOs must also be checked.

### 8.10. Controlled Cleanup

Delete the namespace only if `svc-dns-diag-lab` **was created exclusively by you and holds no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace svc-dns-diag-lab
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get deployments,pods,services,configmaps
kubectl --context LAB_CONTEXT delete namespace svc-dns-diag-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/svc-dns-diag-lab --timeout=120s
```

If using a shared namespace, delete only **Deployment `echo-api`, Service `echo-api`, ConfigMap `echo-page`, and Pod `dns-client`** created by this lab after verifying ownership. Never delete a shared namespace. This lab created no PVCs, Secrets, LoadBalancers, `hostPort`s, or cluster-level networking edits; your local YAML file is untouched by these commands.

## 9. Production Runbook: Fix the Right Layer Without Triggering Secondary Incidents

### 9.1. Minimal Diagnostic Command Set

Run only after verifying context/namespace and authorization. Replace `NAMESPACE`, `SERVICE`, and `POD` with actual names:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n NAMESPACE get svc SERVICE -o wide
kubectl --context LAB_CONTEXT -n NAMESPACE describe svc SERVICE
kubectl --context LAB_CONTEXT -n NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=SERVICE -o yaml
kubectl --context LAB_CONTEXT -n NAMESPACE get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n NAMESPACE describe pod POD
kubectl --context LAB_CONTEXT -n NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

From an authorized client Pod with DNS/HTTP tools:

```bash
kubectl --context LAB_CONTEXT -n NAMESPACE exec pod/CLIENT_POD -- cat /etc/resolv.conf
kubectl --context LAB_CONTEXT -n NAMESPACE exec pod/CLIENT_POD -- nslookup SERVICE
kubectl --context LAB_CONTEXT -n NAMESPACE exec pod/CLIENT_POD -- wget -T 3 -O - http://SERVICE:80/
```

`CLIENT_POD` is a placeholder. `exec`/`logs` require subresource RBAC permissions, and the container needs the binaries. Never escalate `securityContext` to `privileged` or grant `cluster-admin` to bypass missing debug permissions. On production Pods holding credentials in env vars, **never print full env dumps** or paste unfiltered logs into public tickets.

### 9.2. Decision Sequence

1. **Verify scope:** client source, namespace, Service name, target URL, port, protocol, failure start time, recent Deployments/rollouts.
2. **Prove DNS:** can the failing Pod resolve `SERVICE.NAMESPACE`? Do other internal Services resolve? What are `dnsPolicy` and `resolv.conf`?
3. **Prove Service spec:** are `type`, selector, `port`/`targetPort`, protocol, and traffic policy right?
4. **Prove backends:** does the selector match Pod labels, are Pods Ready, and do EndpointSlices show expected addresses, ports, and conditions?
5. **Prove listener:** test `PodIP:targetPort`, verify `0.0.0.0`/Pod IP binding, HTTP paths/TLS, and readiness.
6. **Prove dataplane:** if Pod IP succeeds while Service VIP fails, investigate kube-proxy/CNI/eBPF, routing, conntrack, NetworkPolicies, and node topology per permissions.
7. **Fix safely:** update manifests/Helm/GitOps at the source; assess impact before changing selectors, ports, DNS, or rolling backends.
8. **Confirm recovery:** verify live client requests, error rates/latency, Ready backends, EndpointSlices, change history, and absence of post-rollout regressions.

### 9.3. Actions Not to Rush Into

- Never **delete and recreate a Service** unnecessarily, as it can change ClusterIP, break hardcoded clients, and extend outages.
- Never **scale up replicas** to fix wrong selectors or `targetPort`; new Pods inherit the broken config.
- Never **disable readiness probes** to force Pods into traffic when the app cannot serve.
- Never **enable `publishNotReadyAddresses`** just to mask empty Ready endpoints.
- Never delete NetworkPolicies, modify kube-proxy, flush iptables/nftables, tamper with CNI routes, or restart cluster-wide CoreDNS without isolation and runbooks.
- Never convert a Service to NodePort/LoadBalancer just because internal DNS failed to resolve.
- Never create conflicting states between GitOps sources and live `kubectl patch` edits in production.

## 10. Common Real-World Scenarios Beyond the Lab

### 10.1. Service Picks Wrong Labels After a Helm Chart Upgrade

A new chart changes Pod labels from `app: payments` to `app.kubernetes.io/name: payments`, while the Service selector stays `app: payments`. The Deployment reports Ready and Service DNS resolves, yet EndpointSlices have zero backends.

**Remedy:** compare Service `spec.selector` with Deployment/Pod `spec.template.metadata.labels` and inspect EndpointSlices. Fix the chart/source config and roll out cleanly without violating immutable Deployment selectors.

### 10.2. Service Has EndpointSlices Yet Requests Time Out

A backend Pod is Ready and EndpointSlice lists its IP, yet the app binds only `127.0.0.1:8080` or the Service forwards to port 8081. Running `kubectl exec` inside that same Pod against `localhost` succeeds, fooling the operator into thinking networking broke.

**Remedy:** test from **another Pod** via `PodIP:targetPort`, check listener bindings and Service `targetPort`. Never treat in-Pod `localhost` tests as proof of external client reachability.

### 10.3. DNS Works in Same Namespace, Fails Cross-Namespace

A Pod in `backend` calls `http://billing` cleanly, yet a Pod in `frontend` calling `http://billing` fails to resolve or hits a different Service.

**Remedy:** from `frontend`, call `billing.backend` or the real-domain FQDN; check `/etc/resolv.conf`/`dnsPolicy` and DNS NetworkPolicies. Never recreate Services just because a caller omitted the namespace.

### 10.4. New Pod Misses Expected Search Domains

An app switches to `hostNetwork: true` or `dnsPolicy: Default` in a manifest change, breaking short-name resolution while other Pods still call Services normally.

**Remedy:** inspect Pod spec and resolver; if `hostNetwork` is truly required, use `ClusterFirstWithHostNet` where permitted. Never enable `hostNetwork` as a DNS workaround.

### 10.5. Errors Appear Only During Rollouts

For a few seconds, old Pods are `terminating`, new Pods aren't Ready yet, or the dataplane hasn't synced endpoints. Clients holding old HTTP keep-alive connections fail.

**Remedy:** correlate Deployment/ReplicaSet/Pod timelines, EndpointSlice `ready/serving/terminating`, `terminationGracePeriodSeconds`, `preStop`, readiness, client retries/backoff, and `maxUnavailable`. A working DNS name does not keep sockets alive across Pod replacement.

### 10.6. `internalTrafficPolicy: Local` on a Node Without Backends

EndpointSlices show a Ready Pod on Node A, yet a client on Node B cannot call the Service because policy restricts to local endpoints.

**Remedy:** inspect traffic policies, verify client and Ready endpoint nodes, and adjust placement or policy to match goals. Never blame CoreDNS when the name resolves cleanly.

### 10.7. DNS Timeouts After Applying a Default-Deny NetworkPolicy

Pods can no longer send DNS queries to the cluster resolver even though Services and EndpointSlices are healthy.

**Remedy:** inspect client Pod egress policies, the real DNS IP in `resolv.conf`, UDP/TCP 53, and CNI policies. Add scoped DNS egress rules rather than deleting default-deny altogether.

### 10.8. Multi-Backend Service with Inconsistent Named Ports

A Service uses `targetPort: http`, while one revision of Pods declares named port `http` at 8080 and another revision omits the port name. Some backends end up missing the expected port in EndpointSlices.

**Remedy:** inspect Pod specs across all revisions and EndpointSlice `ports`. When changing ports across versions, declare named ports **consistently**, align probes, and roll out step by step.

## 11. Final Checklist and Self-Check Questions

### 11.1. Failing Service Investigation Checklist

| Check | Question to Answer |
| --- | --- |
| **Context and namespace** | Are you inspecting the right cluster and namespace? |
| **DNS name** | Does the short name match the caller's namespace? What are domain/search/`dnsPolicy`? |
| **Service** | Does the Service exist? Are `type`, ClusterIP, `port/targetPort/protocol` accurate? |
| **Selector** | Does `spec.selector` match **Pod labels**? |
| **Replicas** | Are controller Pods running, or scaled to 0 / stalled mid-rollout? |
| **Readiness** | Are Pods Ready? Do probes/gates reflect real serving health? |
| **EndpointSlice** | Are there Ready endpoints on the expected port? What are `terminating`/`serving`? |
| **Pod listener** | Is the process binding `0.0.0.0`/Pod IP and the right port? |
| **Client test** | Does `PodIP:targetPort` work? Does `Service:port` work? Does DNS resolve? |
| **Policies / traffic routing** | Are NetworkPolicy, traffic policies, or CNI/kube-proxy/eBPF affecting it? |
| **Change control** | Fixed at GitOps/Helm source with rollback and post-change verification? |

### 11.2. Self-Check Questions

1. **A ClusterIP Service exists yet `get endpointslices` shows no Ready endpoints. What should you check first?** Compare selector against Pod labels, Pod readiness, and replica count; no need to delete the Service.
2. **Does `nslookup catalog` returning a ClusterIP prove HTTP will succeed?** No. It proves name resolution only; valid endpoints, ports, and dataplane must also work.
3. **Service has `port: 80`, `targetPort: 8080`; which port should clients call on the Service name?** Port 80.
4. **`PodIP:8080` works yet `Service:80` fails. What hypotheses make sense?** Wrong Service selector/EndpointSlice/port, policy, or Service dataplane issue.
5. **Pods are Ready, Service has `targetPort: 9090`, and the server listens only on 8080. What happens?** DNS and EndpointSlices appear populated yet connections to backend port 9090 fail.
6. **Is a client Pod in namespace A calling a short Service name belonging to namespace B always valid?** No. Normally you must use `service.namespace` or the FQDN.
7. **Are NXDOMAIN and DNS timeout the same?** No. NXDOMAIN means the queried name doesn't exist; timeout means no response arrived from the resolver/DNS path.
8. **How do you test whether DNS failure is cluster-wide vs. Service-specific?** Compare `nslookup kubernetes.default`, the target Service name, `/etc/resolv.conf`, and another healthy Pod.
9. **Will a container binding only `127.0.0.1:8080` receive ClusterIP traffic?** No. Services forward to the Pod IP, not Pod loopback.
10. **Why does a passing `kubectl port-forward` not prove a Service works?** The debug tunnel bypasses the Service VIP and can reach localhost-bound processes.
11. **Is a Running Pod guaranteed to appear as a Ready endpoint?** No. Failing readiness probes/gates or termination can mark it unready.
12. **Why isn't a selectorless Service automatically a mistake?** It may pair with manual or custom-controller EndpointSlices.
13. **Should `publishNotReadyAddresses` be enabled when readiness probes fail?** Not blindly to mask errors; it exposes unready Pods to traffic.
14. **Is DNS still resolving after scaling a Deployment to 0 a bug?** No for standard ClusterIP Services: the VIP remains even with zero backends.
15. **EndpointSlice lists a Pod on Node A, yet a client on Node B fails to reach the Service. What else should you check?** Traffic policies like `internalTrafficPolicy: Local`, CNI routing, NetworkPolicy, and backend availability.
16. **After fixing `targetPort`, what must you verify?** Service spec, EndpointSlice ports, Pod listener, DNS, and live requests from the right client Pod.

### Remember

- **Working DNS does not mean endpoints are available.** ClusterIP still resolves even with zero Ready Pods.
- **Service with no endpoints:** inspect `selector ↔ Pod labels`, replicas, readiness, and EndpointSlice conditions.
- **Wrong port:** distinguish client-facing `Service.port` from forwarded `targetPort`, named ports, and actual listeners.
- **DNS failure:** start from the client Pod, name/namespace, `/etc/resolv.conf`, `dnsPolicy`, and query outputs; inspect CoreDNS/dataplane only with evidence.
- **Pod IP, Service VIP, and DNS are three separate layers.** Testing each layer narrows down root cause far faster than deleting and recreating resources.
- **Never modify cluster-wide infrastructure to fix an unisolated Service bug.** Favor read-only inspection, least privilege, and desired-state updates.

When a Kubernetes Service stops serving requests, ask three questions in exact order: **Can the client resolve the name? Does the Service have Ready backends? And are backends listening on the right port and address?** Checking these three systematically resolves most internal Service outages without risking other workloads in the cluster.

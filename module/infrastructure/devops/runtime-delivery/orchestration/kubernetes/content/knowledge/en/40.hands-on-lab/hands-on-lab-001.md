# Creating a Lab Cluster and Verifying Context, Nodes, Networking, and DNS

## Objectives and Scope

In the **Hands-on Lab** chapter, you will create a local Kubernetes cluster, inspect kubeconfig/context, verify Nodes and networking components, and then deploy a sample application to test **Pod-to-Pod, Pod-to-Service, and internal DNS**. This serves as the foundation for Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and troubleshooting workloads based on Kubernetes **desired state**.

After completing this lab, you will be able to:

- Create a **kind** cluster consisting of one control-plane and two workers from an explicit configuration.
- Distinguish between `cluster`, `user`, `context`, and `current-context` in kubeconfig; run commands against the right cluster using `--context`.
- Inspect `Ready` Nodes, roles, IPs, kubelet version, `kube-system` Pods, and CoreDNS components.
- Distinguish between Node IP, Pod IP, Service ClusterIP, EndpointSlice, and DNS names.
- Test Pod-to-Pod connectivity **across two Nodes**, make HTTP calls via Service, and resolve `*.svc.cluster.local` names.
- Isolate DNS, CNI, readiness, selector, and `targetPort` failures using separate evidence.
- Clean up resources only within the **self-created lab cluster**, without deleting or modifying other clusters.

This lab uses [kind](https://kind.sigs.k8s.io/) (*Kubernetes IN Docker*) because it can create multiple Nodes on a single machine and delete the cluster when finished. Command examples use a Bash-style shell on Linux/macOS or an equivalent environment; on Windows PowerShell, adjust line continuation and quoting syntax accordingly.

> **Safety Rule:** All Kubernetes commands in this lab explicitly specify the `kind-k8s-lab` context. Do not run `apply` or `delete` without checking the context. Do not delete a cluster named `k8s-lab` if it is a pre-existing resource or is being used by someone else.

## 1. Lab Architecture and Success Criteria

```mermaid
flowchart TB
    H["Lab machine<br/>Docker + kind + kubectl"] -->|"kubeconfig / context"| A["Kubernetes API<br/>control-plane"]
    subgraph K["kind: three Nodes running in Docker"]
      A --> W1["worker 1<br/>web Pod A"]
      A --> W2["worker 2<br/>web Pod B"]
      N["netcheck Pod<br/>BusyBox"] -->|"nslookup web"| D["CoreDNS / kube-dns"]
      D -->|"Service ClusterIP"| N
      N -->|"wget http://web"| S["web Service<br/>ClusterIP:80"]
      S -->|"EndpointSlice, dataplane"| W1
      S -->|"EndpointSlice, dataplane"| W2
    end
```

| Resource | Name in lab | Role |
| --- | --- | --- |
| Cluster | `k8s-lab` | New and isolated kind cluster |
| Context | `kind-k8s-lab` | Selects the right cluster/user with kubectl |
| Nodes | One control-plane, two workers | Schedules and runs Pods |
| Namespace | `k8s-lab-demo` | Holds test workloads |
| Deployment | `web`, 2 replicas | Creates Nginx Pods |
| Service | `web`, `ClusterIP` | Stable address and port |
| EndpointSlice | Associated with Service `web` | Records backend Pod IPs and readiness conditions |
| Test Pod | `netcheck` | Tests DNS and HTTP inside the cluster |
| DNS | CoreDNS behind Service `kube-dns` | Resolves Service names |

**Final PASS criteria:** three Ready Nodes; two Ready web Pods, preferably placed on two different workers; Service `web` has two ready endpoints; `nslookup web` returns the ClusterIP; `wget http://web/` returns the Nginx HTML; a direct HTTP test via a **Pod IP on another Node** succeeds.

IPs, Node names, and Pod name suffixes will differ across cluster creations. Do not copy example IPs as actual evidence.

## 2. Environment Pre-checks

### 2.1. Required Tools

The lab machine needs:

1. Running Docker Engine or Docker Desktop with sufficient permissions to create containers.
2. `kind` and `kubectl` installed per official documentation, compatible with the intended Kubernetes version.
3. Enough CPU, RAM, and disk for **three Node containers** plus system Pods and test Pods. On a lower-spec machine, you can reduce to one worker to learn context/DNS, though doing so **cannot demonstrate cross-node traffic between two workers** as in the full lab.
4. Access to container registries or an organization-approved mirror/cache.
5. A dedicated working directory to store `kind-lab.yaml` and `lab-workload.yaml`; no need to read or modify anyone else's Kubernetes repository.

Verify:

```bash
docker version
docker info

kind version
kubectl version --client

kubectl config get-contexts
kind get clusters
```

If `docker info` cannot connect to the Docker daemon, fix Docker first; that is not a Kubernetes error yet. If `kind` or `kubectl` is missing, install from official sources rather than running unverified scripts with admin privileges.

### 2.2. Keeping Existing kubeconfig Safe

Before creating the cluster:

```bash
kubectl config current-context
kubectl config get-contexts
kind get clusters
```

Record the previous context name (if any). A fresh machine without a kubeconfig may return an error for `current-context`; that is normal.

**GO condition:** `kind get clusters` does not list `k8s-lab`. If the name already exists, **do not delete or overwrite it**; verify ownership and use a different lab name if permitted. In this guide, we assume the name `k8s-lab` is unused.

Do not screenshot or share `kubectl config view --raw` in tickets or chat because it may contain tokens, private keys, and authentication credentials.

## 3. Creating a Multi-Node kind Cluster

### 3.1. Create the kind Configuration File

Save this content in `kind-lab.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

This is a **kind input configuration**, not a Kubernetes resource applied via `kubectl apply`. In kind, a Node is typically a Docker container simulating a Node environment, not an independent physical VM. The cluster has two workers to test connectivity between Pods placed on different Nodes.

### 3.2. Create the Cluster

```bash
kind create cluster \
  --name k8s-lab \
  --config kind-lab.yaml \
  --wait 180s
```

Kind pulls the corresponding node image, creates Node containers and the Docker network, initializes the control plane, and writes the kubeconfig. Creation time depends on machine specs, image download speed, and tool versions. `--wait` limits how long the command waits; **it does not guarantee all system Pods and future workloads are Ready**.

After creation:

```bash
kind get clusters
kubectl config get-contexts
kubectl config current-context

kubectl --context kind-k8s-lab cluster-info
kubectl --context kind-k8s-lab get nodes -o wide
```

By convention, a kind context is named `kind-<cluster-name>`. When the cluster is named `k8s-lab`, the context is typically `kind-k8s-lab`. Kind may change `current-context` when creating the cluster, but we still explicitly pass `--context kind-k8s-lab` in all subsequent commands.

**Checkpoint A:** `kind get clusters` includes `k8s-lab`; `kubectl config get-contexts` includes `kind-k8s-lab`; `cluster-info` connects to that cluster's API server. If the context does not exist, stop and inspect kubeconfig—do not switch commands to a production cluster.

## 4. Understanding kubeconfig, Context, and Namespace

```mermaid
flowchart LR
    CTX["Context kind-k8s-lab"] --> CL["Cluster: API URL + TLS CA"]
    CTX --> U["User: API authentication"]
    CTX --> NS["Default namespace (if any)"]
```

| kubeconfig component | Meaning | Error when misconfigured |
| --- | --- | --- |
| `clusters` | Server address and TLS trust | Cannot connect or TLS error |
| `users` | Certificate, token, or exec authentication | `401 Unauthorized` or auth failure |
| `contexts` | Binds cluster, user, namespace | Commands run against the wrong environment |
| `current-context` | Default context if command omits it | Risk of modifying the wrong cluster |

Read-only examples:

```bash
kubectl config get-contexts
kubectl config current-context

kubectl --context kind-k8s-lab get namespaces
kubectl --context kind-k8s-lab -n kube-system get pods
```

`--context` is a **per-command** option and does not permanently change the default. `-n`/`--namespace` selects the namespace for namespaced resources; Nodes are cluster-wide resources and do not require a namespace.

Do not automatically run `kubectl config use-context kind-k8s-lab` if your machine also interacts with other clusters; keeping `--context` makes commands easier to audit when copied into runbooks.

## 5. Verifying Nodes and System Components

### 5.1. Wait for Nodes to Become Ready

```bash
kubectl --context kind-k8s-lab \
  wait --for=condition=Ready nodes --all --timeout=180s

kubectl --context kind-k8s-lab get nodes -o wide
kubectl --context kind-k8s-lab get nodes -L kubernetes.io/hostname
kubectl --context kind-k8s-lab describe nodes
```

Expect one Node with role `control-plane` and two Nodes with role `worker`, with condition `Ready=True`. The `ROLES` column describes the role; names and IPs are assigned automatically by kind.

Check conditions for a specific Node:

```bash
kubectl --context kind-k8s-lab get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\n"}{end}'
```

Replace `<node-name>` with a name shown in `kubectl get nodes`. Pay attention to `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, and `NetworkUnavailable` if provided. `Ready=True` does not guarantee every future Pod can be scheduled: scheduling also depends on requests, taints, affinity, and volumes.

### 5.2. Inspect System Pods, DNS, and CNI

```bash
kubectl --context kind-k8s-lab \
  -n kube-system get pods -o wide

kubectl --context kind-k8s-lab \
  -n kube-system get deployments

kubectl --context kind-k8s-lab \
  -n kube-system get daemonsets

kubectl --context kind-k8s-lab \
  -n kube-system get service kube-dns
```

On default kind, there are typically CoreDNS, kube-proxy, and the default CNI or equivalent components. Pod names and replica counts may vary depending on Kubernetes/kind/CNI versions; not every cluster has the exact same fixed list of names.

Record the status of CoreDNS, Service `kube-dns`, and the networking DaemonSet. If system Pods are not Ready, check `describe`/Events before deploying new applications.

**Checkpoint B:** Nodes are Ready; no persistent errors in critical networking/DNS components; `kube-dns` has a Service ClusterIP and ready backends. If not met, do not treat later DNS results as reliable.

## 6. Kubernetes Networking Concepts to Remember

| Concept | Address/Name | Meaning |
| --- | --- | --- |
| **Node IP** | `InternalIP` of the Node | Node/infrastructure network address, distinct from Pod IP |
| **Pod IP** | IP assigned by CNI to a Pod | Other Pods in the cluster can connect directly when networking/policies allow |
| **Service ClusterIP** | Virtual IP of the `Service` | Stable access point, routed to backends per Service/EndpointSlice |
| **DNS Service name** | `web.k8s-lab-demo.svc.cluster.local` | Stable name for clients to discover a Service |
| **EndpointSlice** | List of endpoint addresses and conditions | Links a Service to backend Pods |
| **CoreDNS** | DNS backend via Service `kube-dns` | Resolves `web` or FQDN to a ClusterIP |

```mermaid
flowchart LR
    P["netcheck Pod"] -->|"DNS query"| D["CoreDNS"]
    D -->|"ClusterIP web"| P
    P -->|"HTTP ClusterIP:80"| S["Service web"]
    S -->|"dataplane / EndpointSlice"| A["web Pod A"]
    S -->|"dataplane / EndpointSlice"| B["web Pod B"]
```

**CoreDNS does not load-balance HTTP requests**; it resolves names. Backend selection is handled by the Service mechanism and dataplane (e.g., kube-proxy or another implementation). Pod IPs can change when Pods are recreated, whereas a Service ClusterIP typically remains stable for the lifetime of the Service.

With kind, the host outside the cluster **cannot necessarily route directly to Pod IPs or ClusterIPs**. Therefore, the key tests will be executed from a Pod inside the cluster.

To genuinely test cross-node connectivity, you must verify that the client Pod and server Pod reside on **two different Nodes**; calling between two Pods on the same Node only tests local Pod networking.

## 7. Deploying a Sample Deployment and Service

### 7.1. Create `lab-workload.yaml`

Save the manifest:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: k8s-lab-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: k8s-lab-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: lab-web
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: k8s-lab-demo
spec:
  type: ClusterIP
  selector:
    app: lab-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Why this manifest fits the lab:

- The Deployment requests **2 replicas**, and the ReplicaSet maintains the desired state.
- `app: lab-web` is used consistently across the Deployment selector, Pod labels, topology spread selector, and Service selector.
- `topologySpreadConstraints` with `kubernetes.io/hostname` and `DoNotSchedule` distributes Pods across Nodes when sufficient valid domains exist. If Nodes or capacity are insufficient, Pods may stay `Pending`; that is a scheduling issue, not proof of a broken CNI.
- The container named `nginx` listens on port 80; Service `targetPort: http` references the Pod's named port.
- The HTTP `/` readiness probe ensures the Service only routes to backends marked ready.
- The `nginx:stable-alpine` image is for lab use and its tag may change over time; production requires pinned/verified version artifacts or digests.

This is **not** a production-hardened deployment template; its purpose is to test networking and DNS. Do not expose public NodePorts or LoadBalancers.

### 7.2. Apply Using the Right Context

Before creating resources, verify the namespace does not already exist on the **lab cluster**:

```bash
kubectl --context kind-k8s-lab get namespace k8s-lab-demo
```

`NotFound` is expected on a fresh cluster. If the namespace already contains data, stop to confirm ownership rather than overwriting it.

```bash
kubectl --context kind-k8s-lab apply -f lab-workload.yaml

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo rollout status deployment/web --timeout=180s

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get deployment,pods,service -o wide
```

Expect the Deployment to show `READY 2/2`, with two Pods `Running` and `Ready`. If `rollout status` times out, inspect Pods, Events, and Nodes before modifying the Service.

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo describe deployment web

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get events --sort-by=.metadata.creationTimestamp
```

### 7.3. Confirm Both Backends Are Placed on Nodes

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide
```

Record the `POD IP` and `NODE` columns for each Pod. If both happen to land on the same Node, Node-spreading verification is not yet achieved; inspect `describe pod` and topology settings before drawing conclusions.

**Checkpoint C:** both backends are Ready; exact Pod IP and Node of each backend are recorded.

## 8. Verifying Service and EndpointSlice

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get service web -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo describe service web

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
```

Compare against expectations:

| Object/Field | Expected value |
| --- | --- |
| Service `spec.type` | `ClusterIP` |
| Service `spec.selector` | `app: lab-web` |
| `spec.ports[].port` | 80 |
| `spec.ports[].targetPort` | `http` |
| Backend Pod labels | Includes `app: lab-web` |
| EndpointSlice address | Matches web Pod IPs |
| EndpointSlice condition | Backend endpoints are Ready (if condition is shown) |

You can print a compact summary of addresses and readiness:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get endpointslices \
  -l kubernetes.io/service-name=web \
  -o jsonpath='{range .items[*].endpoints[*]}{.addresses[0]}{" ready="}{.conditions.ready}{"\n"}{end}'
```

**Important distinction:** The existence of a Service and DNS resolution to a ClusterIP does not imply there are Ready endpoints. An empty EndpointSlice usually points to selector or Pod readiness issues. Conversely, a **wrong numeric** `targetPort` can leave endpoints present while HTTP requests fail, so do not lump all port errors under "empty endpoints".

## 9. Creating the `netcheck` Network Test Pod

### 9.1. Launch the BusyBox Pod

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo run netcheck \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sh -c 'sleep 86400'

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo wait --for=condition=Ready \
  pod/netcheck --timeout=180s

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -o wide
```

`sleep 86400` keeps the Pod running long enough for testing and is not a pattern for long-lived workload management. If the Pod enters `ImagePullBackOff`, check the registry/host DNS and Pod Events before assuming CNI is broken.

### 9.2. Read the Pod's Resolver Config

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- cat /etc/resolv.conf
```

On default kind, you will typically see a configuration similar to:

```text
nameserver <ClusterIP-of-kube-dns>
search k8s-lab-demo.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Actual IP and search suffix values are configured by the cluster; `cluster.local` is a common default, **not mandatory for every cluster**.

- `nameserver` is the DNS server the Pod queries.
- `search` enables resolving the short name `web` within the current namespace.
- `ndots` affects the order in which relative/absolute names are tried.

Do not replace Pod DNS with a public resolver like `8.8.8.8` to "fix" `*.svc.cluster.local` resolution; public DNS does not know internal cluster names.

## 10. Verifying Service DNS via Short Name and FQDN

### 10.1. Test Resolution

```bash
# Same namespace: short name
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- nslookup web

# Full name in default kind
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  nslookup web.k8s-lab-demo.svc.cluster.local

# Kubernetes API Service name
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  nslookup kubernetes.default.svc.cluster.local
```

Cross-check the ClusterIP of Service `web`:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get service web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Expect `nslookup web` to return the exact Service ClusterIP, **not** the two backend Pod IPs directly. If the cluster domain is not `cluster.local`, adjust the FQDN according to the actual suffix shown in `resolv.conf`.

### 10.2. Working DNS Does Not Mean HTTP Works

Suppose `nslookup web` succeeds but `wget http://web/` returns connection refused. This indicates the name resolution layer may be working; next check the Service port, backend EndpointSlice, readiness, whether the application is actually listening, and the dataplane.

**Checkpoint D:** Short-name and FQDN DNS match the Service ClusterIP. Record the output as evidence; do not claim HTTP success at this step.

## 11. Testing HTTP via Service

### 11.1. From Pod to Service Name

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://web/

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://web.k8s-lab-demo.svc.cluster.local/
```

If Nginx is Ready, the output is normally the default HTML page. When DNS resolves but no response is received, check Events, readiness, `targetPort`, and dataplane status.

### 11.2. Bypass DNS and Test ClusterIP Directly

Replace `<service-cluster-ip>` with the actual IP from `get service web`:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://<service-cluster-ip>:80/
```

This tests the **Service ClusterIP** **without relying on DNS**. Compare results:

- DNS name fails, direct ClusterIP works: prioritize DNS/resolver.
- Both fail, direct Pod IP works: prioritize Service selector/port/dataplane.
- Pod IP also fails: prioritize CNI/routing, app listening, Pod readiness, or NetworkPolicy.

### 11.3. Optional: port-forward from Host

Terminal A:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo port-forward service/web 18080:80
```

Terminal B:

```bash
curl --fail --silent --show-error http://127.0.0.1:18080/
```

Stop port-forward with `Ctrl+C` when done.

**Do not over-infer:** `kubectl port-forward service/web` usually selects one backend Pod and forwards traffic via an API/kubelet connection; it **does not prove** that the Service ClusterIP dataplane behaves the same way as an in-cluster client Pod.

**Checkpoint E:** HTTP from `netcheck` to `http://web/` works; calling the ClusterIP directly also succeeds.

## 12. Testing Cross-Node Pod-to-Pod Connectivity

### 12.1. Identify Client and Server Nodes

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pod netcheck -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide
```

Fill in the table using actual output:

| Pod | Node | Pod IP |
| --- | --- | --- |
| `netcheck` | Record from `-o wide` | Record actual IP |
| First `web` | Record from `-o wide` | Record actual IP |
| Second `web` | Record from `-o wide` | Record actual IP |

Select a `web` Pod **on a different Node from `netcheck`**. If none exists, you have not proven cross-node connectivity; check topology spread/scheduler and resources rather than reporting PASS without evidence.

### 12.2. Call the Pod IP on Another Node Directly

Replace the placeholder with the actual Pod IP:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://<pod-ip-other-node>:80/
```

This test bypasses both DNS and Service ClusterIP:

```mermaid
flowchart LR
    A["netcheck Pod<br/>Node 1"] -->|"HTTP to Pod IP:80"| B["web Pod<br/>Node 2"]
```

If it returns Nginx HTML, you have evidence of TCP/HTTP connectivity **between Pods on two Nodes**. For accurate records, save the **backend Pod IP** and the **Nodes of both client and server**. Do not use `ping` as the sole check because ICMP may be blocked while TCP works.

**Checkpoint F:** a backend on another Node is selected and HTTP to that backend's Pod IP succeeds. This proves basic cross-node CNI connectivity.

## 13. CoreDNS, Service Discovery, and How to Inspect Them

### 13.1. Internal DNS Flow

```mermaid
sequenceDiagram
    participant P as netcheck Pod
    participant D as CoreDNS
    participant K as API/Cache
    participant S as Service web
    P->>D: DNS query web.k8s-lab-demo.svc.cluster.local
    Note over D,K: CoreDNS watches/caches Service data from Kubernetes
    D-->>P: ClusterIP of Service web
    P->>S: HTTP to ClusterIP:80
    S-->>P: Response from web backend
```

CoreDNS typically uses data synchronized from the API via watch/cache, **not by calling the API server for every DNS query**. Once the IP is obtained, the HTTP path to the Service does not go "through" CoreDNS.

### 13.2. Inspect DNS Service and Backends

```bash
kubectl --context kind-k8s-lab \
  -n kube-system get service kube-dns -o wide

kubectl --context kind-k8s-lab \
  -n kube-system get deployment coredns

kubectl --context kind-k8s-lab \
  -n kube-system get pods -o wide

kubectl --context kind-k8s-lab \
  -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns -o yaml
```

Default kind clusters typically have Deployment `coredns` and Service `kube-dns`. Custom clusters may use different names or deployments; do not conclude DNS is broken just because a particular Deployment name does not exist without checking the component list.

When DNS genuinely has issues, you can read the logs (read-only command):

```bash
kubectl --context kind-k8s-lab \
  -n kube-system logs deployment/coredns --tail=100
```

Common DNS root causes:

- CoreDNS Pods are not Ready or the DNS Service has no backends.
- Pod `dnsPolicy`/`dnsConfig` differs from the expected ClusterFirst configuration.
- Wrong namespace or cluster domain.
- CNI/NetworkPolicy blocks UDP or TCP port 53 to the DNS Service.
- CoreDNS cannot sync data from the Kubernetes API.
- Pod lacks networking or the Node is NotReady.

Do not restart CoreDNS, edit the DNS ConfigMap, or switch to a public resolver as a first step without evidence.

## 14. Comparison Table of Test Paths

| Test | What it proves | What it does **not** prove |
| --- | --- | --- |
| `kubectl cluster-info` | API is reachable via the chosen context/credentials | Node/Pod networking is healthy |
| `kubectl get nodes`, Ready | Node reports ready | Services and applications are healthy |
| `cat /etc/resolv.conf` | Pod is configured with nameserver/search | CoreDNS is actually responding |
| `nslookup web` | DNS Service discovery works | HTTP backends are ready |
| `wget http://<ClusterIP>:80` | Service/dataplane path + HTTP | DNS name `web` resolves properly |
| `wget http://web/` | End-to-end DNS + Service + HTTP from client Pod | All backends serve properly at all times |
| `wget http://<PodIP>:80` | Direct connectivity to a specific Pod | Service/DNS works |
| `port-forward service/web` | Tunnel can be opened to a chosen backend | ClusterIP dataplane is verified |
| Pod IP on another Node | Cross-node connectivity if Nodes are verified | Secure NetworkPolicy enforcement |

A passing test only lets you draw conclusions about **the specific path tested**, not the entire cluster. This is a core principle of Kubernetes troubleshooting.

## 15. Runbook When a Checkpoint Fails

### 15.1. Cluster Creation Failure

| Symptom | Where to check | Action |
| --- | --- | --- |
| Docker daemon not running | `docker info` | Restore Docker and daemon access permissions |
| Cannot pull kind node image | Registry, host DNS, proxy | Use an approved mirror/network configuration |
| Node container fails to start | CPU/RAM/disk, Docker logs | Free host resources, reduce workers if needed |
| Context missing in kubeconfig | `kubectl config get-contexts` | Verify kind created the expected name and kubeconfig was updated |
| API unresponsive | `cluster-info`, kind/Docker | Inspect API/host; do not switch to another cluster |

If cluster creation fails, stop and mark **BLOCKED**; do not claim DNS or CNI was tested.

### 15.2. Node NotReady

```bash
kubectl --context kind-k8s-lab get nodes -o wide
kubectl --context kind-k8s-lab describe node <node-name>

kubectl --context kind-k8s-lab \
  -n kube-system get pods -o wide
```

Observe `Ready`/`NetworkUnavailable`, Events, and network Pod status. Distinguish `Ready=False` (Node reports unhealthy) from `Ready=Unknown` (control plane has no reliable updates). Docker host resource pressure can affect multiple kind Nodes simultaneously.

### 15.3. Pod Pending or Not Ready

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo describe deployment web

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get events --sort-by=.metadata.creationTimestamp
```

- `FailedScheduling`: inspect resources, Node taints, topology spread.
- `ImagePullBackOff`: registry/image; do not rush to modify Pod DNS.
- `CrashLoopBackOff`: Nginx/container runtime logs.
- `Readiness probe failed`: port/path, application, or Node networking.

### 15.4. DNS Failure

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- cat /etc/resolv.conf

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- nslookup web

kubectl --context kind-k8s-lab \
  -n kube-system get service kube-dns

kubectl --context kind-k8s-lab \
  -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns
```

If `web` fails to resolve while the FQDN resolves, inspect `search`/`dnsPolicy`. If both fail, inspect the DNS Service, CoreDNS Pods, API sync, UDP/TCP 53, and CNI. If `nslookup` succeeds but HTTP fails, move on to Service/EndpointSlice/application instead of continuing to blame DNS.

### 15.5. DNS Works but HTTP or Cross-Node Fails

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get service web -o yaml

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get endpointslices \
  -l kubernetes.io/service-name=web -o yaml

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide
```

| Scenario | Diagnostic priority |
| --- | --- |
| EndpointSlice has no Ready backends | Service selector, Pod labels, Pod readiness |
| EndpointSlice has backends but ClusterIP fails | `port/targetPort`, app listening, dataplane |
| Direct Pod IP works, Service IP fails | Service/dataplane/targetPort |
| DNS name `web` fails, ClusterIP HTTP works | DNS nameserver/search/cluster domain |
| Same-Node works, cross-Node fails | CNI routes, Docker networking, Node-to-Node, firewall |
| Only port-forward works | Tunnel path differs from Service dataplane; inconclusive |
| Flaky results | Readiness flapping, restarts, endpoint convergence, app behavior |

Do not remove NotReady taints, restart CoreDNS/kube-proxy, or modify CNI before classifying the failure. Remediate at **the layer with evidence of failure**.

### 15.6. Note on NetworkPolicy

The default CNI in some kind versions/setups **does not enforce NetworkPolicy**. Successfully creating a NetworkPolicy object only proves the API accepted the object, not that traffic is blocked. Therefore, this lab checks **basic connectivity** and does not claim to evaluate network isolation enforcement. Testing NetworkPolicy requires a supported CNI and a dedicated environment with an appropriate test plan.

## 16. Verification Report and Pass Criteria

| Code | Required result | PASS criteria |
| --- | --- | --- |
| A | `kind get clusters`, `kubectl config get-contexts` | Contains `k8s-lab` and `kind-k8s-lab` |
| B1 | `get nodes -o wide` | One control-plane + two workers, three Ready Nodes |
| B2 | `get pods -n kube-system`, `get svc kube-dns` | Required DNS and networking components Ready |
| C | Deployment/Pod status | `web` 2/2 Ready, with Pod IPs/Nodes recorded |
| D1 | Service and EndpointSlice | ClusterIP and two ready endpoints |
| D2 | `nslookup web`, `nslookup FQDN` | Resolves to the exact Service ClusterIP |
| E | HTTP `wget http://web/` | Receives Nginx HTML from inside the cluster |
| E2 | HTTP directly to ClusterIP | Succeeds without DNS |
| F | HTTP to Pod IP on another Node | Succeeds with evidence of two distinct Nodes |

Recording template:

```text
Cluster name:
Context:
Kubernetes/kind/kubectl versions:
Nodes (names/roles/Ready):
CoreDNS Ready:
web deployment replicas Ready:
web Pod A -> Node / Pod IP:
web Pod B -> Node / Pod IP:
netcheck -> Node / Pod IP:
web Service ClusterIP:
web EndpointSlice ready addresses:
DNS short/FQDN results:
HTTP via DNS:
HTTP via ClusterIP:
HTTP cross-node direct Pod IP:
Failed checks / diagnostics:
Cleanup status:
```

Only mark **PASS** when backed by real output. If not yet executed or blocked by permissions/resources, record **NOT TESTED** or **BLOCKED**; example IPs do not count as evidence.

## 17. Self-Check Questions

1. Why is `kubectl --context kind-k8s-lab` safer than relying on `current-context` when a machine manages multiple clusters?
2. Does `Node Ready=True` guarantee the scheduler can place every Pod onto that Node? What conditions can still prevent it?
3. Why does replacing an old web Pod with a new one not require clients to change `http://web`?
4. `nslookup web` succeeds but `wget http://web` fails: what three objects should you inspect next?
5. How does testing `wget http://<PodIP>:80` distinguish between Service errors and CNI errors?
6. What details must be recorded to prove an HTTP request was **cross-node**?
7. Why does `kubectl port-forward service/web` not replace testing the Service ClusterIP?
8. Why should you not put public DNS into `/etc/resolv.conf` to fix `*.svc.cluster.local` names?
9. If an EndpointSlice exists with `ready=false` endpoints, should you prioritize CoreDNS or readiness/app?
10. Does successfully creating a NetworkPolicy via the API guarantee the CNI is enforcing the policy?

Strong answers tie explanations to **evidence** and identify the exact failure layer: context/API, Node/CNI, Service/dataplane, DNS, or application.

## 18. Safe Cleanup

### Keep the Cluster for Subsequent Labs

If you want to reuse the kind cluster for Deployment/RBAC/storage in later labs, delete only the lab namespace **when you are certain you created and own it**:

```bash
kubectl --context kind-k8s-lab \
  delete namespace k8s-lab-demo
```

Do not delete `kube-system` or alter system Pods to clean up the lab.

### Delete the Entire Lab Cluster

Before deleting, verify the cluster name again and ensure no data needs to be retained:

```bash
kind get clusters
kubectl config get-contexts
```

**Only when `k8s-lab` is definitely the cluster you created for this lab:**

```bash
kind delete cluster --name k8s-lab
```

Deleting the cluster destroys Kubernetes state and resources inside the associated Node containers. After cleanup:

```bash
kind get clusters
kubectl config get-contexts
kubectl config current-context
```

If another context existed prior to the lab, switch back to the name recorded earlier:

```bash
# Replace placeholder with the verified pre-lab context name
kubectl config use-context <pre-lab-context>
```

`use-context` changes the default in kubeconfig. **Never** select a production context simply because its name looks familiar.

## Conclusion

A usable learning Kubernetes cluster is more than just an API server that responds. The lab is complete only when you have verified **the right context, Ready Nodes, ready DNS system, Service with backends, DNS resolution, and working Pod-to-Pod / Pod-to-Service connectivity**.

The easiest sequence to remember is **check context → Node/CNI → Pod/EndpointSlice → DNS → Service HTTP → cross-node Pod IP**. Each step answers a distinct question, preventing confusion between kubeconfig errors and network errors, DNS and Service selectors, or the Service dataplane and application readiness. This forms the basis for operating Kubernetes safely according to desired state.

### Official Documentation

- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [kind — Configuration](https://kind.sigs.k8s.io/docs/user/configuration/)
- [Kubernetes — Organizing Cluster Access with kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/)
- [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/)
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)

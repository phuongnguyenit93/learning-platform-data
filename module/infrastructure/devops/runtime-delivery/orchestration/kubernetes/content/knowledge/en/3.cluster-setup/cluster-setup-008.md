# Verifying Pod Networking, DNS, and Storage After Initialization

A Kubernetes cluster may report nodes as `Ready` while applications still cannot communicate with one another, resolve Service names, or attach storage volumes. The reason is that **node readiness proves only part** of the system: Pod-to-Pod paths, DNS resolution, Service routing, and storage drivers each have their own dependencies.

After creating a cluster with kubeadm, a local Kubernetes tool, or a managed Kubernetes service, you must **verify with real workloads** before deploying user-facing applications. This lesson in the **Cluster Setup** chapter walks through a repeatable `kubectl`-based verification workflow covering Pod networking, Services, DNS, and PersistentVolumeClaims (PVCs). It lays the foundation for continuing to learn Deployments, networking, storage, scheduling, RBAC, autoscaling, monitoring, and troubleshooting workloads using the **desired state** principle.

## 1. Objectives and Acceptance Criteria

Upon completing this lesson, you will be able to:

1. Confirm the active cluster is the intended test target and nodes are eligible to run Pods.
2. Run test Pods and verify they communicate over **Pod IPs**.
3. Reach an application via a **ClusterIP Service** and identify the corresponding EndpointSlice.
4. Resolve Service DNS names within the same namespace and across namespaces.
5. Create a PVC and a Pod using a volume; write a file, delete and recreate the Pod, and verify data persists on the volume.
6. Distinguish scheduling, CNI, Service, CoreDNS, NetworkPolicy, and CSI/storage issues from symptoms and events.

**Conditional PASS criteria:** every test requires observable output. In environments without a StorageClass or volume provisioner, the PVC test may have to stop as **BLOCKED — missing storage infrastructure**; never report PASS solely because YAML is valid. Similarly, to verify **cross-node Pod-to-Pod**, client and server must actually be placed on **two different nodes**.

### Dependency Map

~~~mermaid
flowchart TD
    A["Cluster API and Nodes Ready"] --> B["CNI assigns IPs and Pod connectivity"]
    B --> C["Pod-to-Pod by IP"]
    C --> D["Service → EndpointSlice → Pod"]
    B --> E["Pod reaches CoreDNS"]
    E --> F["Service name DNS"]
    D --> G["Application accessed by Service name"]
    F --> G
    A --> H["StorageClass / CSI / PV"]
    H --> I["PVC Bound and Pod can mount"]
    I --> J["Write, read, recreate Pod, and read again"]
~~~

The diagram shows common logical dependencies. On real clusters, Services may be backed by kube-proxy or another data plane (such as eBPF); exact networking component names depend on the distribution. Therefore, **do not treat the presence of a specifically named DaemonSet as a universal PASS condition**.

## 2. Preparation: Test Scope and Access Permissions

Requirements:

- `kubectl` configured with a kubeconfig pointing to the target cluster.
- Permissions to create/delete Pods, Deployments, Services, and PVCs in a test namespace.
- Read access to nodes and some infrastructure resources for diagnostics if needed; RBAC-restricted clusters may disallow viewing `kube-system` or StorageClasses.
- At least **one node able to run workloads**; **two or more eligible nodes** if testing cross-node traffic.
- Ability to pull test images `nginx:1.27-alpine` and `busybox:1.36` from registries, or equivalent image mirrors if the environment lacks Internet access.

Examples use the `cluster-verify` namespace, created solely for this exercise. **Never delete a namespace containing someone else's resources.** Commands below assume this namespace does not yet exist.

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespaces
kubectl create namespace cluster-verify
~~~

If a command returns `Forbidden`, that is an **RBAC** signal, not necessarily a network error. Use your granted test permissions rather than escalating cluster privileges arbitrarily.

Preliminary permission checks:

~~~bash
kubectl auth can-i create pods -n cluster-verify
kubectl auth can-i create services -n cluster-verify
kubectl auth can-i create persistentvolumeclaims -n cluster-verify
kubectl auth can-i get nodes
~~~

`yes` confirms the corresponding permission in the current context. `no` must be resolved through proper access-provisioning channels before running the test; do not modify RoleBindings/ClusterRoleBindings as part of this lesson.

### 2.1. Checking Nodes and Infrastructure Pods

~~~bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get services
~~~

Replace `NODE_NAME` with a node name from `kubectl get nodes`. Distinguish:

| Signal | Meaning | Inspection Path |
| --- | --- | --- |
| Node `Ready` | Kubelet and essential conditions for participating in the cluster report ready | Insufficient to prove Pod networking, DNS, or volumes work |
| Node `NotReady` / `Unknown` | Node or communication/control-plane issue | Inspect `Conditions`, kubelet, container runtime, CNI, and node events |
| Network Pod in `kube-system` failing | May impact Pod IP assignment and routing | Identify actual CNI (Calico, Cilium, Flannel, or other), inspect logs and Events if permitted |
| DNS Pod failing or not ready | May impact Service name resolution | Identify actual DNS Deployment/Pods in cluster and inspect DNS Service |
| `Forbidden` viewing `kube-system` | Lacks read permission on system resources | Note observation limitation; proceed with functional tests in allowed namespace |

Some distributions use integrated networking or do not deploy kube-proxy in the traditional way. Test **network behavior** first before inferring which component is at fault.

## 3. Creating the Verification Workload Suite

We need a web server to receive connections, a Service providing a stable endpoint, and a client Pod to call addresses from **inside the cluster**. Create a local file named `network-check.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: net-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: net-web
  template:
    metadata:
      labels:
        app: net-web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: net-web
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: net-web
spec:
  type: ClusterIP
  selector:
    app: net-web
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  labels:
    app: net-client
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          memory: 64Mi
~~~

Meaning:

- The Deployment maintains **two** web Pods; spreading them across multiple nodes is **preferred** rather than guaranteed because `ScheduleAnyway` does not block scheduling.
- Service `net-web` selects Pods labeled `app: net-web`, independent of specific Pod names.
- The readiness probe helps prevent sending traffic to unready web containers.
- Pod `net-client` includes BusyBox utilities `nslookup` and `wget` for testing DNS/HTTP directly inside the Pod network.
- All resources belong to the `cluster-verify` namespace specified by `kubectl -n`; `metadata.namespace` is omitted from the manifest for readability.

Apply and observe:

~~~bash
kubectl -n cluster-verify apply -f network-check.yaml
kubectl -n cluster-verify rollout status deployment/net-web --timeout=180s
kubectl -n cluster-verify wait --for=condition=Ready pod/net-client --timeout=180s
kubectl -n cluster-verify get pods -o wide
kubectl -n cluster-verify get deployment,service
~~~

**PASS workload creation step:** two `net-web` Pods are `Running` and `Ready`, `net-client` is ready, and each Pod has an IP and an assigned Node. If not met, do not proceed to networking tests:

~~~bash
kubectl -n cluster-verify describe deployment net-web
kubectl -n cluster-verify describe pod net-client
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
~~~

| Symptom | Common Causes | Next Action |
| --- | --- | --- |
| `Pending` with `FailedScheduling` | Node lacks requested CPU/RAM, taints, quota, selector/topology | Check Events and Node conditions; do not blame CNI before the Pod is scheduled |
| Stuck in `ContainerCreating` | CNI not assigning networking, image/volume pending, or sandbox creation failed | `describe pod` to distinguish `FailedCreatePodSandBox` from image pulls |
| `ImagePullBackOff` | Registry/image/tag, DNS or network to registry, pull permissions | Verify image pull path; substitute mirror in registry-restricted environments |
| `Running` yet `0/1 Ready` | Readiness probe failing, web server not listening on port 80 | Inspect `describe pod` and container logs |

## 4. Verifying Pod IPs and Direct Connectivity

### 4.1. Reading IP Addresses and Pod Placement

~~~bash
kubectl -n cluster-verify get pods -o wide
kubectl -n cluster-verify get pods -l app=net-web -o wide
kubectl -n cluster-verify get pod net-client -o wide
~~~

Look for these columns in the output:

- **IP**: Pod address assigned by cluster networking; may be IPv4, IPv6, or dual-stack depending on setup.
- **NODE**: node running the Pod; used to prove whether a test is same-node or cross-node.
- **READY**: indicates whether the container is ready to receive traffic.

Pick the actual IP of **one ready web Pod** and replace `POD_IP` in the command below:

~~~bash
kubectl -n cluster-verify exec net-client -- wget -qO- http://POD_IP:80/
~~~

Expected result is the NGINX default HTML page and exit code 0. The command runs **from `net-client` inside the cluster**, because Pod IPs are usually not directly routable from a laptop or public network.

**PASS Pod-to-Pod:** from the client Pod, a TCP port 80 connection opens to the web Pod and returns an HTTP response. This test is more meaningful than `ping`: ICMP may be blocked even while application TCP traffic works.

### 4.2. Distinguishing Same-Node from Cross-Node

Compare the `NODE` column of `net-client` and the target web Pod:

- **Different nodes:** the test confirms the Pod-to-Pod path across those two nodes works for the tested protocol/port.
- **Same node:** confirms connectivity only within that single node; **insufficient** to conclude cross-node overlay/underlay routing works.

If the cluster has multiple workers yet the scheduler placed all Pods on the same node, you can run an additional test with another client Pod using `nodeSelector` targeting a **different** node from where a web Pod sits. The example below is a **template requiring substitution** of the node name from `kubectl get nodes --show-labels`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-client-other-node
spec:
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_ACTUAL_NODE_LABEL
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Create the Pod from this template only after replacing `REPLACE_WITH_ACTUAL_NODE_LABEL` with the **actual `kubernetes.io/hostname` label value** of the chosen node. If that node has a taint or insufficient resources, the Pod may stay `Pending`; do not remove node-protection taints just to make the test run. Once the additional Pod is ready, call the Pod IP of a web Pod on another node:

~~~bash
kubectl -n cluster-verify exec net-client-other-node -- wget -qO- http://POD_IP:80/
~~~

If there is no second node, mark `NOT TESTED: cross-node`; never infer PASS from a same-node test.

### 4.3. Investigating Path Failures

If `wget` to a direct IP times out, is refused, or reports no route:

1. Confirm the IP is right and the target Pod is `Ready`; check that NGINX listens on port 80.
2. Check which nodes host client and server; only cross-node tests directly implicate inter-node paths.
3. Inspect NetworkPolicies in both source and destination namespaces; policies can block ingress or egress.
4. Check Pod Events and actual CNI agents on nodes; sandbox/IPAM failures differ from application HTTP failures.
5. If failures occur only with larger packets, consider MTU, encapsulation, and underlay routing; a small-page HTTP test does not confirm every packet size works.

~~~bash
kubectl -n cluster-verify get networkpolicies
kubectl -n cluster-verify describe pod net-client
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

**Do not assume every CNI enforces NetworkPolicy.** Kubernetes defines the NetworkPolicy resource, while actual enforcement depends on the network plugin's capabilities and deployment configuration.

## 5. Verifying ClusterIP Services

Pod IPs are not designed as permanent addresses for other applications to rely on long-term: replacement Pods typically receive different IPs. A **Service** provides a stable virtual IP and access name for a group of Pods chosen by selector.

~~~bash
kubectl -n cluster-verify get service net-web -o wide
kubectl -n cluster-verify describe service net-web
kubectl -n cluster-verify get endpointslices -l kubernetes.io/service-name=net-web
kubectl -n cluster-verify get pods -l app=net-web --show-labels -o wide
~~~

Cross-check:

1. `Service.spec.selector` is `app: net-web`.
2. Labels on web Pods match the selector.
3. EndpointSlice contains the matching Pod addresses and endpoint readiness reflects Pod readiness.
4. The Service has a `CLUSTER-IP` and port 80. On dual-stack clusters, multiple IPs/families may appear; use the actual assigned address.

Replace `SERVICE_CLUSTER_IP` with the ClusterIP shown in the output:

~~~bash
kubectl -n cluster-verify exec net-client -- wget -qO- http://SERVICE_CLUSTER_IP:80/
~~~

**PASS Service:** connecting via ClusterIP returns the HTTP response just like calling a Pod IP, and endpoints match Ready Pods.

### 5.1. If Pod IP Works Yet ClusterIP Fails

This is a valuable diagnostic split:

- **Selector mismatch** → the Service may have no endpoints; fix labels/selector.
- **Pod not ready** → endpoints are not marked ready for normal traffic.
- **EndpointSlice valid yet ClusterIP still fails** → inspect the Service dataplane (kube-proxy or alternative), routing, NetworkPolicy, and the node running the client.
- **Service port differs from targetPort** → confirm port mapping matches the port the app actually listens on.

Do not jump to "DNS is broken" when calling the **ClusterIP directly** already fails: testing by IP does not use DNS names.

## 6. Verifying Internal DNS

Cluster DNS lets Pods find Services by name. With `dnsPolicy: ClusterFirst` (the default for normal Pods), short Service names can resolve via the namespace's DNS search suffixes.

### 6.1. Inspecting Resolver Configuration Inside a Pod

~~~bash
kubectl -n cluster-verify exec net-client -- cat /etc/resolv.conf
kubectl -n cluster-verify exec net-client -- nslookup kubernetes.default.svc
kubectl -n cluster-verify exec net-client -- nslookup net-web
kubectl -n cluster-verify exec net-client -- nslookup net-web.cluster-verify.svc
~~~

Points to observe:

- `nameserver` points to the DNS server configured for the Pod; on common clusters this is the DNS Service IP.
- `search` usually lists suffixes for the namespace and cluster domain.
- `nslookup kubernetes.default.svc` should return the address of the `kubernetes` Service in `default` when cluster DNS works properly.
- `nslookup net-web` in the **same namespace** should find Service `net-web`.
- `net-web.cluster-verify.svc` shows calling a Service with its namespace; the full domain suffix depends on cluster configuration.

The FQDN is often shown as `net-web.cluster-verify.svc.cluster.local`, yet **`cluster.local` is only a common default domain, not a mandatory value**. Check `/etc/resolv.conf` or cluster CoreDNS configuration before assuming the domain. Likewise, a cluster may configure a DNS server other than CoreDNS.

### 6.2. Verifying DNS and Application Connectivity Together

~~~bash
kubectl -n cluster-verify exec net-client -- wget -qO- http://net-web:80/
kubectl -n cluster-verify exec net-client -- wget -qO- http://net-web.cluster-verify.svc:80/
~~~

**PASS DNS + Service:** `nslookup` resolves the name and `wget` using the **name** receives a response. When `nslookup` returns an IP yet `wget` fails, separate Service connectivity, port, endpoint, or application errors from name resolution errors.

### 6.3. Inspecting Cluster DNS Services When Needed

On many standard Kubernetes clusters, the DNS Service is named `kube-dns` even when backed by CoreDNS:

~~~bash
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get deployments
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get events --sort-by=.lastTimestamp
~~~

Do not hardcode DNS Deployment names or Pod labels across all distributions. If Service `kube-dns` does not exist, identify the **actual DNS solution** via cluster config docs and Pod resolver settings; never create a new Service to "fix" it without understanding the existing setup.

| Symptom | Differentiating Test | Possibilities to Investigate |
| --- | --- | --- |
| `nslookup net-web` fails, calling ClusterIP succeeds | Run `nslookup kubernetes.default.svc` | DNS server, DNS search path, DNS policy, network path to DNS |
| `nslookup kubernetes.default.svc` also times out | Check resolver and DNS Pod/Service | DNS Pod unready, Service/dataplane, policy blocking UDP/TCP 53 |
| `nslookup` returns `NXDOMAIN` for short name | Try namespaced name and inspect `search` | Wrong namespace, wrong Service name, search suffix, or cluster domain |
| Name resolves properly, HTTP fails | Call ClusterIP/Pod IP, inspect EndpointSlice | Networking, NetworkPolicy, Service/endpoints, or application |
| Only Pods using `hostNetwork` or custom `dnsPolicy` fail | Compare `spec.dnsPolicy` and `/etc/resolv.conf` | Non-default Pod DNS config; `hostNetwork` typically needs `ClusterFirstWithHostNet` to use cluster DNS |

DNS sometimes serves cached records; one query succeeding at one moment does not prove connections route correctly after rollouts. Test both DNS **and** HTTP, especially when troubleshooting intermittent errors.

## 7. Verifying Storage: StorageClass, PVC, and Data After Pod Replacement

Pods running does not prove the cluster has **persistent storage**. Storage setups usually rely on:

- **StorageClass:** defines storage classes and provisioning parameters; one may be marked default.
- **CSI driver/provisioner:** integrates Kubernetes with a storage system; names and capabilities depend on infrastructure.
- **PersistentVolume (PV):** resource representing provisioned or pre-created storage capacity.
- **PersistentVolumeClaim (PVC):** application request for capacity, access mode, and storage class.
- **Pod volume mount:** how containers access data via a PVC.

This section verifies **persistence across Pod lifecycles**, not data survival if the entire storage device fails, an entire zone is lost, or the PVC is deleted. Those guarantees require separate replication, snapshot, and backup designs.

### 7.1. Surveying Provisioning Capabilities

~~~bash
kubectl get storageclass
kubectl get csidrivers
kubectl -n cluster-verify get pvc
kubectl get persistentvolumes
~~~

Determine:

1. Is there a usable StorageClass? Is there a default StorageClass (typically indicated by `(default)` in the output)?
2. Is the StorageClass provisioner active and supported on the current cluster/nodes?
3. Is `VolumeBindingMode` `Immediate` or `WaitForFirstConsumer`? With the latter, a PVC may wait until a consuming Pod exists before provisioning/binding; **a Pending PVC before a Pod exists is not necessarily an error**.
4. Do capacity policies, quotas, or access mode limits affect volume creation?

If no StorageClass exists or you lack permission to view cluster-scoped resources, record this as an **infrastructure/access limitation**. Pre-created PVs or an admin-provided storage class may be required. **Never install a random CSI driver onto a production cluster** just to pass a test.

### 7.2. Creating a PVC and a Data-Writing Pod

The example assumes the cluster has a **default StorageClass** supporting `ReadWriteOnce` PVC provisioning at 1Gi. Create `storage-check.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: verify-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-check
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: persistent-data
          mountPath: /data
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: verify-data
~~~

If there is **no default StorageClass yet a suitable storage class exists**, add `storageClassName: STORAGE_CLASS_NAME` to the PVC's `spec` **before applying**, using a value from `kubectl get storageclass`. If no suitable class or manual PV exists, stop and mark **BLOCKED: storage provisioning**. Do not use `storageClassName: ""` unless you intentionally want the PVC to bind only to an already-existing matching PV.

~~~bash
kubectl -n cluster-verify apply -f storage-check.yaml
kubectl -n cluster-verify get pvc,pods -o wide
kubectl -n cluster-verify describe pvc verify-data
kubectl -n cluster-verify describe pod storage-check
kubectl -n cluster-verify wait --for=condition=Ready pod/storage-check --timeout=180s
~~~

**PASS provisioning/mount:** the PVC has status `Bound` and Pod `storage-check` is `Ready`; the volume is mounted at `/data`. With a `WaitForFirstConsumer` StorageClass, the scheduler choosing a node for the Pod triggers volume provisioning before the Pod starts. If the cluster cannot fulfill the PVC, inspect Events; do not treat creating the PVC API object as having provisioned a volume.

### 7.3. Writing Data, Deleting the Pod, Recreating, and Reading Back

Write a timestamp **only once**:

~~~bash
kubectl -n cluster-verify exec storage-check -- sh -c 'date -u > /data/created-at.txt; sync; cat /data/created-at.txt'
kubectl -n cluster-verify get pod storage-check -o wide
kubectl -n cluster-verify get pvc verify-data
~~~

Record the file contents, e.g., `Sun Nov 29 ... UTC 2026`. Then delete **the Pod while keeping the PVC**:

~~~bash
kubectl -n cluster-verify delete pod storage-check
kubectl -n cluster-verify get pvc verify-data
~~~

Wait for Pod deletion to finish, then **reapply the same manifest** to create a new Pod with the **same name yet a different UID**:

~~~bash
kubectl -n cluster-verify apply -f storage-check.yaml
kubectl -n cluster-verify wait --for=condition=Ready pod/storage-check --timeout=180s
kubectl -n cluster-verify exec storage-check -- cat /data/created-at.txt
kubectl -n cluster-verify get pvc verify-data
~~~

**PASS persistence:** `/data/created-at.txt` after recreating the Pod must be **identical** to the previously written timestamp, while the Pod itself was recreated. The second apply **does not overwrite the file**, so the output proves data came from the reattached volume, not container startup.

Reading the file back **does not** prove data survives PVC deletion or physical device failure. Deleting a PVC can trigger deletion of the physical volume per the PV's **reclaim policy** and CSI driver behavior, so do not run that test on data you need to preserve.

### 7.4. Limitations You Must Understand When Concluding

| Concept | What Can Be Concluded | What Is Not Yet Proven |
| --- | --- | --- |
| `emptyDir` | Data can survive container restarts inside the same Pod | Does not survive Pod deletion |
| PVC `Bound` | Bound to a matching PV | Does not prove a Pod mounted it cleanly or an app can write |
| Writing and reading in one Pod | Container can access the volume at the time of inspection | Does not prove persistence across a replacement Pod |
| Deleting and recreating Pod, reading file back | Volume preserved data across a Pod lifecycle in the tested case | Does not prove backups, replication, or surviving node/zone loss |
| `ReadWriteOnce` | Volume can be mounted read-write by one node at a time per access mode semantics | Does not guarantee only one Pod mounts it; does not mean concurrent read/write across multiple nodes |
| `ReadWriteOncePod` | When supported by CSI and cluster version, restricts read-write mounting to a single Pod | Does not guarantee every workload type or distribution supports it |

If after deleting and recreating the Pod the volume gets stuck in `Multi-Attach`, check the PVC/PV, attach/detach events, old node, `VolumeAttachment` (if permitted), CSI controller, and unmount behavior on the node. With local PVs using `nodeAffinity`, Pods using the volume must normally run on the node holding the volume; such volumes cannot be used by default to test moving workloads between nodes.

### 7.5. Diagnosing Pending PVCs or Pod Mount Errors

~~~bash
kubectl -n cluster-verify get pvc verify-data -o wide
kubectl -n cluster-verify describe pvc verify-data
kubectl -n cluster-verify describe pod storage-check
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
kubectl get storageclass
~~~

| Symptom | Inspection Path |
| --- | --- |
| PVC `Pending` and no default StorageClass | Select a valid storage class or ask an administrator to provision a PV |
| PVC `Pending` with external provisioner warning | CSI driver/controller, permissions, quota, storage backend, Events |
| PVC `Pending` with `WaitForFirstConsumer` | Check whether a Pod uses the PVC yet and whether the Pod can be scheduled |
| PVC `Bound` yet Pod `Pending` | PV node affinity, taints, requests, topology, volume attach capability |
| Pod `ContainerCreating` with `FailedMount` | CSI node driver, mount path, permissions, secret/storage backend, kubelet events |
| Pod runs yet writing files fails with `Permission denied` | App UID/GID, `fsGroup`, securityContext, and volume filesystem permissions |
| Recreating Pod on another node hits `Multi-Attach` | Access mode, attach/detach status, volume portability, and driver |

Never resolve storage issues by deleting PVCs/PVs before identifying the volume type and reclaim policy: that action can cause data loss or make volumes hard to recover.

## 8. Consolidated Acceptance Matrix

After running the tests, record at least these results in an acceptance log using the table below (fill in your cluster's real values):

| ID | What to Verify | PASS Evidence | When Failing |
| --- | --- | --- | --- |
| C1 | Nodes and workloads can run | Eligible nodes `Ready`; two web Pods and client Pod `Ready` | Stop networking tests; inspect scheduling, runtime, CNI, images |
| N1 | Same-node or unspecified Pod-to-Pod | `wget` to Pod IP returns HTTP 200/NGINX page | Check Pod IP, port, network policies, and CNI |
| N2 | **Cross-node** Pod-to-Pod | Client and server on **two different nodes**, `wget` to Pod IP succeeds | Record `NOT TESTED` if topology cannot be arranged; if failing inspect inter-node networking |
| S1 | Service and endpoints | Service has ready endpoints, `wget` to ClusterIP succeeds | Selector, readiness, EndpointSlice, data plane |
| D1 | Cluster DNS | `nslookup kubernetes.default.svc` succeeds | Resolver, DNS Service/Pods, UDP/TCP 53 policy |
| D2 | Application DNS | `nslookup net-web` and `wget http://net-web:80/` succeed | Name, namespace, DNS search, Service |
| V1 | Storage provisioning and mount | PVC `Bound`; Pod mounting PVC `Ready` | StorageClass, CSI, quota, scheduler, attach/mount |
| V2 | Data across Pod replacement | Read back exact `created-at.txt` after deleting and recreating Pod | PVC/PV, mount path, storage backend |

**Three statuses must be recorded clearly:** `PASS` (with evidence), `FAIL` (tested and failed), `NOT TESTED/BLOCKED` (not yet tested or blocked due to missing prerequisites/permissions). Never collapse `NOT TESTED` into `PASS`, as doing so hides verification gaps.

### Example Interpretations from the Matrix

**Case A:** N1 PASS, N2 FAIL; S1 PASS on a same-node client. This signals checking cross-node Pod routing, MTU, routing tables, firewalls, and CNI settings. DNS is not the first suspect when cross-node Pod IP connectivity already fails.

**Case B:** N1 PASS, S1 PASS, D1 FAIL and D2 FAIL. IP paths and Services work in the tests run, yet DNS has an issue. Inspect `/etc/resolv.conf`, DNS Service/Pods, client reachability to the DNS IP, and NetworkPolicies.

**Case C:** N1/S1/D1/D2 PASS, V1 FAIL. Test workload networking operates, yet the cluster is not ready for workloads requiring persistent storage. Inspect StorageClass, CSI, quotas, volume binding, and Events.

**Case D:** V1 PASS, V2 FAIL. Binding/mounting alone does not prove persistence; double-check that the Pod uses the right PVC, files are written inside the volume mount, the PVC was not deleted, and the storage backend retains data.

## 9. Troubleshooting Along the Path from Client to Application

When a request to `http://net-web:80/` fails, proceed from tests with the fewest dependencies to tests with more dependencies:

~~~mermaid
flowchart TD
    A["Client and server Pods both Ready?"] -->|No| B["Pod Events, scheduler, image, kubelet"]
    A -->|Yes| C["Direct call to Pod IP:80 succeeds?"]
    C -->|No| D["Container port, Pod IP, CNI, NetworkPolicy"]
    C -->|Yes| E["Call to Service ClusterIP:80 succeeds?"]
    E -->|No| F["Selector, EndpointSlice, readiness, Service data plane"]
    E -->|Yes| G["nslookup net-web succeeds?"]
    G -->|No| H["DNS search, CoreDNS/DNS service, network policy"]
    G -->|Yes| I["wget http://net-web:80/"]
    I -->|Error| J["Check timeouts, connectivity, DNS cache, application"]
    I -->|Success| K["Internal web path PASSED"]
~~~

For storage, follow a separate chain: `StorageClass → PVC → PV → scheduling/attach → mount → write/read → recreate Pod and read again`. These are two distinct verification paths; a storage error can keep a Pod in `Pending` or `ContainerCreating`, creating the impression of "broken networking" even while the network plugin works normally.

Key tools:

~~~bash
kubectl -n cluster-verify get pods -o wide
kubectl -n cluster-verify get services,endpointslices
kubectl -n cluster-verify get pvc
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
kubectl -n cluster-verify describe pod net-client
kubectl -n cluster-verify describe service net-web
~~~

When reading web Pod logs:

~~~bash
kubectl -n cluster-verify logs deployment/net-web --all-containers=true --tail=50
~~~

Reading logs by Deployment may pick one representative Pod. If only one replica is failing, read logs for each specific Pod by name instead of inferring from representative output. If older Events have been pruned under event retention policies, check system logs and the cluster's centralized observability tools.

## 10. Conclusions Not to Jump To

| Observation | Common Wrong Conclusion | Correct Conclusion |
| --- | --- | --- |
| `kubectl get nodes` all `Ready` | Pod networking, DNS, Services, and PVCs are definitely healthy | Confirms only node readiness; must test each layer with workloads |
| Two Pods communicate on the same node | Cross-node overlay/underlay is confirmed | Requires an actual test between two nodes |
| Calling Pod IP works | Services and DNS are both healthy | Must also verify Service ClusterIP, endpoints, and DNS names |
| `nslookup` succeeds | HTTP will succeed | DNS only resolves names; TCP, NetworkPolicy, ports, and the app must still work |
| `kubectl apply` on PVC succeeds | Volume has been provisioned | Must see `Bound`, Pod mount succeed, and perform read/write |
| File remains after container restart | Data survives Pod deletion | May only reside in `emptyDir`; verify with a PVC across a new Pod |
| PVC data survives Pod recreation | Backups and disaster recovery are in place | Only verified persistence across a Pod; still need backup/restore and failure-domain tests |
| Pod runs on one node | Pod can run on any node | Scheduling, volume topology, taints, affinity, and node capacity may restrict placement |

## 11. Practice Exercises

1. **Minimal verification:** run the lesson's workload suite, recording each Pod's IP/node, HTTP results via Pod IP and ClusterIP, and DNS results via Service name.
2. **Multi-node verification:** attempt to run client and server on different nodes. If not possible, explain clearly whether it is due to node capacity, taints/selectors, or a single-node cluster.
3. **Selector error:** in the test namespace, change `Service.spec.selector` to a label matching no Pods; observe EndpointSlice and ClusterIP call results. Restore the selector and confirm the Service works again.
4. **DNS behavior:** compare `nslookup net-web` and `nslookup net-web.cluster-verify.svc`. Inspect the Pod's resolver and explain why short names depend on namespace/search paths.
5. **Storage:** create a PVC, write a timestamp, delete and recreate the Pod, and confirm data persists. Distinguish this result from recoverability if the PVC or storage backend is lost.
6. **Acceptance log:** fill in the PASS/FAIL/BLOCKED matrix and list at least two limitations not yet tested (e.g., node loss, zone loss, backup data, heavy traffic, cross-node connectivity).

## 12. Safe Cleanup

After saving evidence and confirming namespace `cluster-verify` contains only resources from this exercise, you may delete it:

~~~bash
kubectl -n cluster-verify get all
kubectl -n cluster-verify get pvc
kubectl delete namespace cluster-verify
~~~

**Practice warning:** deleting the namespace deletes the Pods, Services, and PVCs inside it. With some StorageClasses, deleting a PVC can trigger **deletion of the underlying volume** due to the `Delete` reclaim policy. Clean up only when certain the data is test data; never do this on shared namespaces or volumes that must be kept. If using PVs with policy `Retain`, some storage resources may need separate handling under administrative procedures.

## Key Takeaways

Post-initialization cluster verification must go beyond node `Ready` status. Test sequentially: **Pods running with IPs → Pod-to-Pod by IP (explicitly noting same-node vs. cross-node) → ClusterIP Service and EndpointSlice → DNS and access by Service name → PVC Bound, mount, write/read, and read again after creating a new Pod**. For each test, save evidence and distinguish `PASS`, `FAIL`, `NOT TESTED`, and `BLOCKED`. Layered verification pinpoints CNI, Service, DNS, or CSI defects before onboarding workloads and underpins safe, verifiable Kubernetes operations.

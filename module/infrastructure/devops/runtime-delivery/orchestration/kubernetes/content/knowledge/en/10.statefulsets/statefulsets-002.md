# Pod Ordinals, Hostnames, and the Role of Headless Services

## Lesson Objectives

When a stateless application needs three identical copies, we usually only care about "having three healthy Pods." However, for a stateful system such as a distributed database, queue, or cluster with fixed members, distinguishing **node 0**, **node 1**, and **node 2** can be critical. A replaced member must have a way to be recognized again, even if the new Pod receives a different IP.

**StatefulSet** provides stable Pod identity by **ordinal** (sequential index), combined with **hostname** and a **headless Service** to create predictable network identities. This lesson focuses on that mechanism and the limitations you must know before using it for stateful workloads.

After this lesson, you will be able to:

- Distinguish the identity of a Pod in a StatefulSet from Pods created by a Deployment/ReplicaSet.
- Explain the `<StatefulSet-name>-<ordinal>` naming rule, the ordinal range during scaling, and the `spec.ordinals.start` option.
- Differentiate **Pod name**, **UID**, **hostname**, **subdomain**, **Pod IP**, and **DNS FQDN**.
- Understand the role of `spec.serviceName` and why StatefulSet typically requires a **Headless Service** with `clusterIP: None`.
- Analyze headless Service DNS records and per-Pod records; understand the relationship between DNS, readiness, and EndpointSlices.
- Know when to consider `publishNotReadyAddresses` and why it does not mean "the Pod is healthy."
- Relate Pod creation/deletion order to `OrderedReady`, `Parallel`, update strategies, partitioning, and rolling updates.
- Explain the association between ordinals and `volumeClaimTemplates` PVCs without confusing network identity with durable storage.
- Practice creating a three-replica StatefulSet, resolving each Pod's DNS, scaling, deleting a Pod to observe identity reuse, and troubleshooting errors.
- Apply stable identity mechanisms in deployment design, monitoring, and Kubernetes desired-state operations.

**Scope:** This lesson belongs to the *StatefulSet* chapter of the Kubernetes module covering Pod orchestration, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. Resource-mutating commands are intended only for a **dedicated lab cluster**; systems with real data additionally require quorum, replication, backup, and recovery design.

## 1. Why Does StatefulSet Need Individual Pod Identities?

Suppose an `orders-api` service only handles HTTP and stores state in an external database. Three Pods are interchangeable, and a Service simply routes requests to one of the Ready Pods. Deployment is the appropriate model for most such cases.

Conversely, a clustered application might require:

- A member called `member-0` to serve as the initial seed.
- Members `member-1` and `member-2` using distinct names to join the cluster.
- Each member having its own storage area and receiving the exact same volume back when recreated.
- Member additions or removals following a specific sequence.

If Pods were created with random name suffixes, configuring a stable peer list would be complicated. StatefulSet solves **positional identity within a replica set**, not implementing consensus or data replication itself.

### 1.1. How Do Deployment and StatefulSet Differ?

| Attribute | Deployment | StatefulSet |
|---|---|---|
| Common purpose | Stateless workloads; replicas are interchangeable | Workloads needing stable Pod identity, often paired with dedicated storage |
| Pod name | Usually ReplicaSet name plus random suffix | Follows `web-0`, `web-1`, `web-2` format |
| Replica identification | Usually not based on specific position | Each replica has a stable **ordinal** |
| Pod deleted while still in desired count | New Pod usually gets a new name | StatefulSet recreates the Pod with the **same name/ordinal**, new UID |
| Pod control | Via ReplicaSet | StatefulSet controller manages Pods directly |
| Per-replica dedicated PVC | Must be designed separately | `volumeClaimTemplates` binds PVCs by ordinal |
| DNS path to each replica | Does not guarantee structured Pod names | Combining `serviceName` + headless Service provides ordinal network names |
| Default scale ordering | Does not promise ordinal Pod identity | Defaults to `OrderedReady` |

**Not every application with a database needs StatefulSet.** If the database runs outside the cluster, stateless APIs can still use Deployment. Conversely, if preserving a stable network identity or per-replica volume is needed, StatefulSet can be useful even if the workload is not a database.

### 1.2. Three Layers of "Stability," Not All Identical

When saying StatefulSet maintains stable identity, distinguish:

1. **Ordinal and Pod name:** `web-1` is always ordinal position 1 of StatefulSet `web` as long as that position is within the desired replica range.
2. **Per-Pod DNS name:** `web-1.nginx-headless.sts-identity-lab.svc.cluster.local` can remain the name used to locate member 1, even if the current IP changes.
3. **Per-ordinal PVC (when configured):** a PVC named in association with the ordinal can continue to exist and be used by the corresponding Pod after replacement.

What is **not** guaranteed to stay the same: `metadata.uid`, container ID, Pod IP, the Node running the Pod, creation timestamp, readiness status, and application data without proper storage/replication.

## 2. Ordinal: Predictable Naming Rules

A StatefulSet named `web` with `replicas: 3` by default typically has these Pods:

```text
StatefulSet: web
Desired replicas: 3

Ordinal 0 -> Pod name: web-0
Ordinal 1 -> Pod name: web-1
Ordinal 2 -> Pod name: web-2
```

Pod names are generated according to the rule:

```text
<statefulset-name>-<ordinal>
```

An ordinal is a non-negative integer used to identify a Pod's position in the StatefulSet. Normally, the list starts at `0` and increments sequentially by replica count.

### 2.1. Scaling Up and Down

Suppose StatefulSet `web` initially has three replicas:

| Desired replicas | Desired ordinals starting at 0 | Corresponding Pods |
|---:|---|---|
| 1 | `0` | `web-0` |
| 2 | `0, 1` | `web-0`, `web-1` |
| 3 | `0, 1, 2` | `web-0`, `web-1`, `web-2` |
| 4 | `0, 1, 2, 3` | Adds `web-3` |

By default, scaling from 3 to 4 adds Pod `web-3`. Scaling from 4 down to 2 removes the higher-ordinal Pods `web-3` and `web-2` according to the applicable management policy. Deleting a Pod **does not by default delete its PVC** when using `volumeClaimTemplates`; PVC retention policies must be checked separately.

**Scaling does not equal data rebalancing.** If a system shards data or maintains quorum, adding/removing Pods is only a Kubernetes resource change. The application or Operator must handle cluster join/leave, rebalancing, and data safety.

### 2.2. Starting from a Different Ordinal

On Kubernetes versions supporting `spec.ordinals.start`, a StatefulSet can configure its starting index:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
spec:
  ordinals:
    start: 5
  replicas: 3
  # ... serviceName, selector, and other Pod template fields
```

Then the Pods by ordinal identity are:

```text
web-5
web-6
web-7
```

The general rule is from `start` to `start + replicas - 1`. The `ordinals.start` field is a modern Kubernetes feature; check the **API server version** and supported schema before using it in older environments.

**Do not arbitrarily change ordinal start on a running system with data.** It can change the set of Pod identities, ordinal-bound PVC names, and how the application recognizes members. The lab uses the default 0 to avoid unnecessary migrations.

### 2.3. Labels Related to StatefulSet Identity

Kubernetes attaches several useful system labels to Pods managed by a StatefulSet, for example:

- `statefulset.kubernetes.io/pod-name`: takes values such as `web-0`, `web-1`, etc.
- `apps.kubernetes.io/pod-index`: indicates the Pod's ordinal on versions supporting this feature.

These labels help query Pods by identity or serve as policy inputs where appropriate. They do not replace `metadata.name` and are not a default leader-selection mechanism.

Example reading labels:

```bash
kubectl -n sts-identity-lab get pods \
  -L statefulset.kubernetes.io/pod-name,apps.kubernetes.io/pod-index
```

On older clusters or across distribution differences, inspect actual labels with `--show-labels`. In the lab, **reading the Pod name directly** remains the simplest way to check ordinals.

## 3. How Do Pod Name, Hostname, Subdomain, FQDN, and IP Differ?

Suppose we have:

```text
Namespace        = sts-identity-lab
StatefulSet name = web
Governing Service= nginx-headless
Pod ordinal      = 1
Cluster domain   = cluster.local (assuming common default)
```

Related identities:

| Component | Example value | Meaning |
|---|---|---|
| Pod name | `web-1` | `metadata.name`, stable by ordinal |
| Pod UID | A UUID assigned by the API server | Unique to a **specific incarnation**; changes when the Pod is deleted and recreated |
| Hostname | `web-1` | Pod's hostname under standard StatefulSet behavior |
| Subdomain | `nginx-headless` | Associated with the Service governing the Pod's domain |
| Namespace | `sts-identity-lab` | Naming scope for Pods and Services |
| Pod IP | e.g. `10.244.1.12` | Address assigned by CNI at the current time; may change |
| FQDN | `web-1.nginx-headless.sts-identity-lab.svc.cluster.local` | DNS name for the Pod per Service/namespace/domain |

**FQDN** stands for *Fully Qualified Domain Name*. Under standard configuration, the pattern is:

```text
<pod-name>.<service-name>.<namespace>.svc.<cluster-domain>
```

Example:

```text
web-0.nginx-headless.sts-identity-lab.svc.cluster.local
web-1.nginx-headless.sts-identity-lab.svc.cluster.local
web-2.nginx-headless.sts-identity-lab.svc.cluster.local
```

### 3.1. A Stable Name Does Not Mean an Immutable IP Address

When `web-1` is deleted, the StatefulSet controller can create a new Pod with **the same name `web-1`** to maintain desired replicas. The new Pod has:

- **Name/ordinal:** remains `web-1` and `1`.
- **UID:** new, because it is a new Pod object.
- **Pod IP:** newly allocated; may differ or coincidentally match the old IP.
- **Node:** may be a different Node if scheduling, affinity, or volume constraints allow.
- **DNS name:** follows the same pattern; the record updates to point to the new Pod IP when endpoint conditions are met.

Never hard-code Pod IPs into application configuration or assume an old IP remains valid after rescheduling. **A stable DNS name is an access identity, not a promise that open TCP connections survive Pod replacement.**

### 3.2. Is Hostname Always the FQDN?

Normally a StatefulSet Pod's short hostname is `web-1`. Settings such as `setHostnameAsFQDN` can alter how the OS inside the Pod reports its hostname. Do not assume `hostname` in every image will always print the full `web-1.nginx-headless...` string.

For clients needing to reach another Pod, use the **expected DNS name** and verify it from inside the cluster. In Kubernetes, `spec.hostname`, `spec.subdomain`, `dnsPolicy`, Services, and cluster DNS all affect resolution behavior.

### 3.3. Why Is the `cluster.local` Suffix Not a Global Constant?

`cluster.local` is a common default domain; many clusters customize `clusterDomain`. Therefore, documentation, charts, and production applications should not assume every Kubernetes cluster uses this exact suffix.

From a Pod running in the cluster, `/etc/resolv.conf` typically contains search domains related to the namespace and cluster, allowing short names to resolve. You can run `nslookup` from a debug Pod to verify actual names rather than copying default FQDNs from examples into different environments.

## 4. Headless Service: The Key Tool for Publishing Individual Pod Names

### 4.1. What Does a Regular Service Do?

A regular `ClusterIP` Service has a stable logical IP for clients to call the application. Underneath, the Service dataplane forwards traffic to matching, ready backends according to cluster implementation.

Example Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Clients calling `web` generally want **a single service access point** and do not care which replica is chosen.

### 4.2. What Is a Headless Service?

A **Headless Service** is a Service with:

```yaml
spec:
  clusterIP: None
```

When a headless Service has a selector and matching backends, cluster DNS can return **the endpoint IP addresses** rather than a virtual ClusterIP for kube-proxy or the dataplane to load-balance via a Service VIP.

A headless Service used for StatefulSet:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-headless
  namespace: sts-identity-lab
spec:
  clusterIP: None
  selector:
    app: stateful-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Having no virtual ClusterIP does not mean there is no Service.** It is still a Service API object used to organize endpoints and DNS.

### 4.3. Why Does StatefulSet Commonly Use a Headless Service?

StatefulSet declares `spec.serviceName` pointing to the Service responsible for the network domain of its Pods:

```yaml
spec:
  serviceName: nginx-headless
```

When paired with a Headless Service in the same namespace:

1. StatefulSet names Pods by ordinal: `web-0`, `web-1`, `web-2`.
2. Pods receive hostname/subdomain details matching the Service name.
3. Cluster DNS publishes records for the Service and, subject to endpoint conditions, individual Pod names.
4. Clients can connect to a specific member via `web-1.nginx-headless`, rather than reaching a random replica.

**The StatefulSet controller does not automatically create the Headless Service.** You must declare that Service as an independent resource, ensuring `metadata.name` matches `StatefulSet.spec.serviceName` in the same namespace.

### 4.4. DNS Query Flow Diagram

```mermaid
flowchart TB
    CL["Client Pod in namespace sts-identity-lab"] --> DNS["CoreDNS / cluster DNS"]
    DNS --> Q{"Queried name?"}
    Q -->|"nginx-headless"| ALL["Set of Service endpoint IPs<br/>usually Ready Pods"]
    Q -->|"web-0.nginx-headless"| P0["Pod web-0 IP"]
    Q -->|"web-1.nginx-headless"| P1["Pod web-1 IP"]
    Q -->|"web-2.nginx-headless"| P2["Pod web-2 IP"]
    ALL --> H["Client picks and connects to endpoint"]
    P0 --> H
    P1 --> H
    P2 --> H
```

The diagram depicts typical DNS behavior when all Pods are ready. In practice, DNS responses also depend on whether the Service has a selector, EndpointSlice state, readiness, `publishNotReadyAddresses`, cluster DNS, and client caching.

### 4.5. Collective Queries vs. Specific Queries Differ

| Name queried | Expected answer when Pods are ready | Use case |
|---|---|---|
| `nginx-headless.sts-identity-lab.svc.cluster.local` | May return multiple endpoint IP addresses | Discovering the set of reachable members |
| `web-0.nginx-headless.sts-identity-lab.svc.cluster.local` | Address of ordinal 0 Pod if endpoint is published | Calling seed/member 0 |
| `web-1.nginx-headless.sts-identity-lab.svc.cluster.local` | Address of ordinal 1 Pod if endpoint is published | Calling member 1 |
| `web-2.nginx-headless.sts-identity-lab.svc.cluster.local` | Address of ordinal 2 Pod if endpoint is published | Calling member 2 |

A Headless Service does not automatically decide which replica a client should call, nor does it provide load balancing through a virtual IP. **The client or application** must handle address selection, retries, timeouts, and failover according to workload characteristics.

## 5. Service Selectors, EndpointSlices, and Readiness Determine DNS Records

A common misconception is that "Pod `web-0` existing means DNS `web-0.nginx-headless` will always resolve." In practice, several conditions must be checked.

### 5.1. Service Selector Must Match Pod Labels

If the Headless Service declares:

```yaml
selector:
  app: stateful-web
```

then the StatefulSet's Pod template must have the label `app: stateful-web`. If the Pods use `app: web`, the Service will not select those Pods; EndpointSlices and DNS will lack the expected backends.

This is why **stable** label selectors should be designed consistently from the start. For StatefulSet, `spec.selector.matchLabels` must also match the Pod template, though **the StatefulSet selector and the Service selector reside on two separate objects**.

### 5.2. What Role Does EndpointSlice Play?

EndpointSlice is an API object representing a Service's backend set and associated metadata. For Services with selectors, the appropriate Kubernetes controller watches Pods and creates/updates EndpointSlices.

```bash
kubectl -n sts-identity-lab get endpointslices \
  -l kubernetes.io/service-name=nginx-headless
```

Inspecting EndpointSlices shows:

- Which backend addresses exist.
- Which endpoints are reported as Ready or terminating.
- Whether the endpoint set matches the Pod/Service selector.

Applications should not overwrite EndpointSlices directly when a Service is managed by a selector. Operationally, use Pod/Service manifests and controllers as the source of desired state.

### 5.3. What About NotReady Pods?

In a standard Headless Service configuration, DNS for unready endpoints may **not be published** in the same way as Ready endpoints. As a result:

1. `web-0` may be `Pending` or `Running` yet not `Ready`.
2. The Service selector may still match the Pod's labels.
3. The name `web-0.nginx-headless...` may temporarily **have no usable DNS record**.

For workloads where members must discover each other **before readiness can be reached**, waiting exclusively on a Ready DNS record can create a dependency cycle.

### 5.4. When to Use `publishNotReadyAddresses`?

Kubernetes allows a Service to declare:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peer-discovery
  namespace: example
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: peer-app
  ports:
    - name: peer
      port: 7000
      targetPort: 7000
```

This option can be useful for stateful applications that need **peer discovery to complete bootstrap**. It changes how endpoints are considered for publication, so clients may observe addresses of Pods **not yet ready to serve application traffic**.

**Warning:** `publishNotReadyAddresses: true` does not make containers healthier, does not fix readiness probes, does not guarantee ports are open, and does not create quorum. For Services handling regular client traffic, it can cause clients to hit unready Pods; consider separating peer-discovery Services from client-traffic Services if needed.

### 5.5. DNS Caching and Negative Caching

Even after a new Pod becomes Ready, DNS queries from a client may still return stale results due to caching. If `web-2.nginx-headless` did not previously exist, a "not found" response may also be cached (*negative caching*).

This means:

- Applications should not call DNS **only once** at startup and treat a failure as permanent.
- Implement retries with reasonable backoff and timeouts according to requirements.
- Do not rely on a fixed TTL value: CoreDNS configuration and client DNS libraries can vary.
- Check both EndpointSlices and DNS when diagnosing missing names.

**Name stability ≠ instant resolution ≠ successful connection.** These three belong to three separate layers.

## 6. Reading a Complete StatefulSet

The example below creates two resources: a Headless Service for DNS and a StatefulSet maintaining three NGINX Pods. NGINX data in this example **does not need persistent storage**; we focus strictly on network identity.

### 6.1. Headless Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-headless
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  clusterIP: None
  selector:
    app: stateful-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Key points:

- `clusterIP: None` creates a headless Service without assigning a virtual ClusterIP.
- `selector.app=stateful-web` matches the Pods belonging to the workload.
- `ports[].name: http` defines a named port for consistent lookup and reference.
- Service name `nginx-headless` will be referenced in `StatefulSet.spec.serviceName`.

### 6.2. StatefulSet and Pod Template

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  serviceName: nginx-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: stateful-web
  template:
    metadata:
      labels:
        app: stateful-web
        app.kubernetes.io/name: nginx
        app.kubernetes.io/component: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 128Mi
```

Field-by-field breakdown:

| Field | Meaning |
|---|---|
| `metadata.name: web` | Prefix for Pod names `web-0`, `web-1`, `web-2` |
| `spec.serviceName: nginx-headless` | Name of the Service governing the stable network domain of the Pods |
| `spec.replicas: 3` | Desires maintaining three Pods at the configured ordinals |
| `spec.podManagementPolicy: OrderedReady` | Default ordered Pod creation/deletion policy |
| `spec.selector.matchLabels` | Label set StatefulSet uses to identify its Pods |
| `spec.template.metadata.labels` | Labels applied to new Pods; must match StatefulSet selector and should match Service selector |
| `readinessProbe` | Determines whether NGINX is ready via HTTP |
| `resources.requests/limits` | Supports scheduling and resource bounds |

Image tags and release schedules can change; serious systems should **pin image digests** and verify image provenance and compatibility prior to use. The lab requires the ability to pull images from the registry.

### 6.3. Why Is `volumeClaimTemplates` Omitted in This Example?

The goal of this lesson is to observe **ordinals, hostnames, and DNS**. Adding PVCs right away makes the lab dependent on a StorageClass/CSI and storage backend, which can leave Pods `Pending` on clusters without storage configured. In production, if a workload has persistent data, dedicated storage must be designed; the next section illustrates linking PVCs to ordinals.

## 7. Network Identity Does Not Replace Storage: `volumeClaimTemplates`

StatefulSets are often used with `volumeClaimTemplates` to provision a separate PVC for each Pod ordinal. Excerpt from a StatefulSet named `db`:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
  namespace: database
spec:
  serviceName: db-headless
  replicas: 3
  selector:
    matchLabels:
      app: db
  template:
    metadata:
      labels:
        app: db
    spec:
      containers:
        - name: database
          image: example.invalid/database:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 10Gi
```

**This manifest is illustrative only**, not a safely deployable database configuration: the image is fictitious, and application parameters, probes, security, backups, StorageClass, and recovery/replication mechanisms are omitted.

With StatefulSet name `db` and claim template name `data`, PVCs are typically named:

```text
data-db-0
data-db-1
data-db-2
```

Basic mapping:

| Ordinal | Pod name | PVC from template `data` |
|---:|---|---|
| 0 | `db-0` | `data-db-0` |
| 1 | `db-1` | `data-db-1` |
| 2 | `db-2` | `data-db-2` |

When `db-1` is replaced with a new Pod of the same name, the new Pod can reattach PVC `data-db-1` if storage and Node constraints allow. **A PVC does not necessarily mean data is replicated across another failure domain**: that is the responsibility of the storage backend and application architecture.

### 7.1. PVC Retention and StatefulSet Deletion

By common default, PVCs created from `volumeClaimTemplates` **are retained** when scaling down or deleting a StatefulSet, reducing the risk of accidental data loss. Modern Kubernetes provides `persistentVolumeClaimRetentionPolicy` to configure behavior in supported scenarios; do not assume every distribution/version uses the exact same policy.

Therefore:

- `kubectl delete pod db-1` does not by default mean deleting ordinal 1's data.
- `kubectl scale statefulset/db --replicas=2` does not by default delete PVC `data-db-2`.
- Deleting a StatefulSet and recreating it requires reviewing PVC ownership, selectors, StorageClass, and existing data.
- When real data deletion is needed, follow backup, retention, and scope-verification runbooks rather than just checking Pod names.

### 7.2. Access Mode Is Not a Failover Plan

A `ReadWriteOnce` PVC typically constrains read-write mounting to one Node at a time according to backend capabilities, and does not guarantee detach/attach finishes immediately when a Pod moves Nodes. For storage requiring single-Pod exclusivity, consider `ReadWriteOncePod` in CSI environments that support it.

If the old Node loses connectivity, the new Pod may stay `Pending`/`ContainerCreating` because the volume cannot be attached yet. **Ordinal and DNS stability do not guarantee immediate volume availability.**

## 8. Pod Creation/Deletion Order: `OrderedReady` and `Parallel`

StatefulSet can manage Pods under two common policies:

| `podManagementPolicy` | On scale-up | On scale-down | Things to note |
|---|---|---|---|
| `OrderedReady` (default) | Creates Pods in ascending ordinal order, waiting for appropriate Running/Ready conditions before proceeding to the next Pod | Removes in descending ordinal order with corresponding guarantees | Useful for applications requiring ordered bootstrapping |
| `Parallel` | Can create/delete multiple Pods as needed without waiting sequentially like `OrderedReady` | Can process removals more concurrently | Does not remove ordinal identity or DNS names |

Example 3-replica StatefulSet under `OrderedReady`:

```text
Create web-0
  -> wait for web-0 Running/Ready
Create web-1
  -> wait for web-1 Running/Ready
Create web-2
  -> wait for web-2 Running/Ready
```

If `web-0` cannot become Ready because the application waits for `web-1` first, subsequent Pods will not be created under the default policy. This is one reason to design bootstrapping carefully rather than blindly toggling readiness.

**Important:** `Parallel` mainly alters **scaling** behavior; do not infer that it removes all ordering rules during rolling updates. StatefulSet update behavior depends on `updateStrategy` and related settings.

### 8.1. StatefulSet `RollingUpdate`

StatefulSet uses `updateStrategy: RollingUpdate` by default. When the Pod template changes, the controller replaces Pods in the appropriate order (usually highest ordinal to lowest), observing readiness conditions before continuing.

```text
StatefulSet web, 3 replicas:
web-0 web-1 web-2

Change image in Pod template:
  -> update web-2
  -> once web-2 is ready, update web-1
  -> once web-1 is ready, update web-0
```

Consider compatibility across application versions: multiple versions may coexist during a rollout. Distributed data systems can have quorum, schema/format, protocol, or upgrade ordering requirements quite different from stateless HTTP apps.

### 8.2. `OnDelete` and Partition

With `updateStrategy.type: OnDelete`, when the Pod template changes, the controller does not actively rolling-replace running Pods; Pod deletion/recreation becomes an operation requiring a managed procedure.

With `RollingUpdate`, `rollingUpdate.partition` can limit which ordinals receive the new Pod template during an update. This is useful for staged version testing, but does not replace backups or data rollback.

**Avoid changing update strategy or partition on a real data cluster just to observe behavior.** If a rollout stalls due to readiness, investigate the root cause; in some situations merely reverting the template will not automatically resolve a Pod already created from a broken revision without follow-up operational action.

## 9. Do Applications Get "Assigned Roles" via Ordinals?

You might look at Pod `db-0` and think "ordinal 0 is definitely the leader." Kubernetes **does not** make that promise.

StatefulSet provides:

- Stable Pod names by ordinal.
- Dedicated DNS paths per Pod when networking, Services, and DNS function properly.
- Standard mapping between ordinals and PVCs when configured.
- Certain ordering guarantees during creation/deletion/update operations.

StatefulSet **does not** automatically provide:

- Leader election.
- Quorum, consensus, replication, or data snapshots.
- Shard distribution and rebalancing.
- Guarantees of data consistency or zero data loss.
- Automatic detection of which Pod is primary/replica and write routing.

Some applications **intentionally** use ordinal 0 as a seed for initial peer discovery. However, "seed" does not necessarily mean "leader," and leadership may move to another ordinal after failover. If writes must route to the current primary, use an application/Operator mechanism or a Service updated to reflect current roles rather than hard-coding `web-0` as permanent primary.

### 9.1. Distinguish Bootstrap from Steady State

During startup:

1. `web-0` may need to appear first to provide a seed endpoint.
2. `web-1` contacts `web-0.nginx-headless` and joins the cluster.
3. `web-2` discovers peers via DNS.
4. Once running, the application must still handle temporary member disconnects, retries, split-brain detection, and role changes.

If `web-0`'s readiness requires all three peers to be present while `OrderedReady` holds off creating `web-1`/`web-2` until `web-0` is Ready, the system can **deadlock at bootstrap**.

This is a probe/startup design flaw, not merely a DNS error. Consider separating client-serving readiness from discovery readiness; use `publishNotReadyAddresses` intentionally or adjust bootstrap procedures when genuinely required by the application.

## 10. Hands-On Lab: Observing Ordinals, Hostnames, and DNS

### 10.1. Prerequisites and Safety Scope

The lab uses **a dedicated kind cluster** and Namespace `sts-identity-lab`. You need:

- `kubectl`, `kind`, and a container engine supported by kind.
- Permissions to create/delete a local cluster, Namespace, Service, StatefulSet, and test Pods.
- Node with sufficient CPU/RAM/disk and connectivity to the image registry.
- No existing kind cluster named `sts-identity-lab` belonging to someone else.

Only run mutating/deleting commands on a lab cluster you own. Context names in the examples are specified explicitly to reduce the risk of acting on the wrong environment.

### 10.2. Create and Verify the Cluster

```bash
# Check tools and existing kind clusters
kubectl version --client
kind version
kind get clusters

# Run only if this cluster does not exist and you are authorized to create a lab
kind create cluster --name sts-identity-lab

# kind usually creates a context prefixed with kind-
kubectl config get-contexts
kubectl --context kind-sts-identity-lab cluster-info
kubectl --context kind-sts-identity-lab get nodes -o wide
```

If the cluster is not Ready, check the container engine, image registry, Pod networking, and Node resources before proceeding. Do not attempt to delete or modify networking components of another cluster.

### 10.3. Create a Dedicated Namespace

Before creating:

```bash
kubectl --context kind-sts-identity-lab \
  get namespace sts-identity-lab
```

If it returns `NotFound` as expected and you own the cluster:

```bash
kubectl --context kind-sts-identity-lab \
  create namespace sts-identity-lab
```

If the Namespace already exists and contains resources that are not yours, choose a new namespace and update **all** manifests/DNS names/commands below. Do not apply over someone else's workloads.

### 10.4. Save File `web-stateful.yaml`

This is the **complete** manifest for the Headless Service and StatefulSet:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-headless
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  clusterIP: None
  selector:
    app: stateful-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: sts-identity-lab
  labels:
    app.kubernetes.io/name: nginx
    app.kubernetes.io/part-of: sts-identity-lab
spec:
  serviceName: nginx-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: stateful-web
  template:
    metadata:
      labels:
        app: stateful-web
        app.kubernetes.io/name: nginx
        app.kubernetes.io/component: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 128Mi
```

Notable details: **Service and StatefulSet share the same namespace**, `spec.serviceName` matches the Service name, and label `app: stateful-web` appears in both the Service selector and Pod template. These are the foundational conditions for DNS to target the right Pods.

### 10.5. Validate Before Applying

```bash
# Namespace already exists so server-side dry-run works
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  apply --dry-run=server -f web-stateful.yaml -o yaml

# Diff against current state; exit code 1 normally indicates differences
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  diff -f web-stateful.yaml

# Apply only after verifying target and manifest
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  apply -f web-stateful.yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  rollout status statefulset/web --timeout=180s
```

If images cannot be pulled, Nodes lack resources, or Pods fail readiness, `OrderedReady` may keep subsequent replicas from appearing. Inspect Pod Events and root causes rather than endlessly increasing the timeout.

### 10.6. Observe Ordinals and Pod Creation Order

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get statefulset web

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -o wide

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web --show-labels

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  describe statefulset web
```

When successful, you see three Pods: `web-0`, `web-1`, `web-2`. `READY` is typically `1/1` for each Pod once NGINX serves HTTP stably.

Differing IP/Node columns across clusters is normal. Check `statefulset.kubernetes.io/pod-name` and, if attached, `apps.kubernetes.io/pod-index`. Do not manually relabel system identity labels.

### 10.7. Inspect Pod Hostname and Subdomain

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-0 \
  -o jsonpath='{.metadata.name}{"\n"}{.spec.hostname}{"\n"}{.spec.subdomain}{"\n"}{.status.podIP}{"\n"}{.metadata.uid}{"\n"}'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec web-1 -c nginx -- hostname
```

The JSONPath lines above print in order:

1. `metadata.name`.
2. `spec.hostname`.
3. `spec.subdomain`.
4. `status.podIP`.
5. `metadata.uid`.

Expect to observe hostname `web-0` with subdomain `nginx-headless` (and `web-1` when running `hostname` inside the container). If an image lacks the `hostname` utility, rely on PodSpec/Pod status; do not swap a production image just to run that command.

### 10.8. Verify the Service Is Truly Headless

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get service nginx-headless -o wide

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get service nginx-headless \
  -o jsonpath='{.spec.clusterIP}{"\n"}{.spec.selector}{"\n"}'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get endpointslices -l kubernetes.io/service-name=nginx-headless -o yaml
```

`spec.clusterIP` must have the value `None`. EndpointSlices show the addresses and endpoint readiness states generated from matching Pods; compare them against current Pod IPs/Ready status.

### 10.9. Create a DNS Test Pod

We use a BusyBox Pod to query DNS **from inside the lab namespace**. This is a debug Pod and does not belong to the StatefulSet:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  run dns-client --image=busybox:1.36 --restart=Never \
  --command -- /bin/sh -c 'sleep 3600'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  wait --for=condition=Ready pod/dns-client --timeout=120s
```

Read the DNS search path:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- cat /etc/resolv.conf
```

Query the collective name:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup nginx-headless.sts-identity-lab.svc.cluster.local
```

Expected when all three Pods are Ready: multiple backend addresses may be returned. **Do not assume the returned IP order matches ordinal order**; DNS can return addresses in varying order.

Query individual names:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-0.nginx-headless.sts-identity-lab.svc.cluster.local

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-1.nginx-headless.sts-identity-lab.svc.cluster.local

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-2.nginx-headless.sts-identity-lab.svc.cluster.local
```

Compare returned addresses with `kubectl get pods -o wide`. `web-1.nginx-headless...` must resolve to **member 1**, not a random Pod as when calling a normal ClusterIP Service.

Test HTTP connectivity to a specific member:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- wget -q -O - http://web-0.nginx-headless:80/

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- wget -q -O - http://web-1.nginx-headless:80/
```

If DNS and Pod/Service networking work, BusyBox receives the default NGINX page content. This experiment **does not verify TLS, replication, durable data, or application failover**.

### 10.10. Scale and Observe the New Ordinal Identity

On the lab only:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  scale statefulset/web --replicas=4

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  rollout status statefulset/web --timeout=180s

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -o wide
```

Expect an additional Pod `web-3`. Test:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-3.nginx-headless.sts-identity-lab.svc.cluster.local
```

Then scale back to 3 replicas:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  scale statefulset/web --replicas=3

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -w
```

Stop watch with `Ctrl+C`. On scale-down, `web-3` no longer belongs to the desired ordinal set. If the DNS client still caches the old record, results may not change immediately; do not treat a single `nslookup` as conclusive proof.

### 10.11. Delete Ordinal 1 Pod and Observe Recreation

We want to verify **same name, different UID**. Before deleting, record:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-1 \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.status.podIP}{"\n"}'
```

Only when certain this is your own lab cluster:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  delete pod web-1

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pods -l app=stateful-web -w
```

After the new Pod is created and Ready, press `Ctrl+C` and inspect:

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-1 \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.status.podIP}{"\n"}'

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- nslookup web-1.nginx-headless.sts-identity-lab.svc.cluster.local
```

Key results:

- **Pod name remains `web-1`**, because StatefulSet must maintain ordinal 1.
- **UID changes**, because the old Pod was deleted and the new Pod is a different object.
- Pod IP may change or coincidentally be reassigned the same address; **there is no guarantee the IP stays fixed**.
- The expected FQDN stays the same string, though DNS requires time for convergence and endpoint readiness.
- You cannot infer old data persistence because this lab **does not use PVCs**.

In practice, the new Pod can still remain unready due to image, scheduling, CNI, volume, or application errors; StatefulSet does not inherently fix all failures.

### 10.12. Lab Cleanup

Perform only if the Service, StatefulSet, DNS Pod, and cluster were created **exclusively for this lesson**:

```bash
kubectl --context kind-sts-identity-lab cluster-info
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get statefulset,service,pods

# Delete only the dedicated debug Pod
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  delete pod dns-client

# Delete resources managed in web-stateful.yaml
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  delete -f web-stateful.yaml

# Delete Namespace only if no one else's data/resources exist in it
kubectl --context kind-sts-identity-lab \
  delete namespace sts-identity-lab

# Delete this local cluster only if certain no needed workloads remain
kind delete cluster --name sts-identity-lab
```

**Do not use these commands on a StatefulSet holding real data.** Deleting a StatefulSet or Namespace can impact PVCs and data depending on configured retention policies; confirm policies and backups before deleting any production StatefulSet.

## 11. Diagnosing When Pod Name Is Right but DNS Fails to Resolve

A common error is seeing `web-1` in `kubectl get pods`, yet `nslookup web-1.nginx-headless` fails. Do not rush to reinstall CoreDNS; analyze layer by layer.

### 11.1. Ordered Investigation Procedure

1. **Correct cluster/namespace?** Check `--context`, `-n`, and the Pod's full name.
2. **Pod exists and has an IP assigned?** Inspect `get pod -o wide`, conditions, Events.
3. **Governing Service name matches?** Compare `StatefulSet.spec.serviceName` with `Service.metadata.name`.
4. **Is the Service actually headless?** Check whether `Service.spec.clusterIP` is `None`.
5. **Does the Service selector match Pod labels?** Compare `spec.selector` and `Pod.metadata.labels`.
6. **Is the Pod Ready?** If not, its address may not be published under default policy.
7. **Does EndpointSlice contain backends?** Check addresses, hostnames, and endpoint conditions.
8. **Is DNS inside the client Pod valid?** Check `/etc/resolv.conf`, CoreDNS, networking, and NetworkPolicies.
9. **Is there negative caching or client-side DNS cache?** Retry after an appropriate interval, or verify from a fresh Pod if needed.

### 11.2. Helpful Read-Only Commands

```bash
kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get statefulset web -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get service nginx-headless -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get pod web-1 -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get endpointslices -l kubernetes.io/service-name=nginx-headless -o yaml

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  describe pod web-1

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  get events --sort-by=.metadata.creationTimestamp
```

If cluster DNS inspection is needed:

```bash
kubectl --context kind-sts-identity-lab -n kube-system \
  get pods,services

kubectl --context kind-sts-identity-lab -n sts-identity-lab \
  exec dns-client -- cat /etc/resolv.conf
```

In managed Kubernetes, CoreDNS Deployment/label names may differ or the provider may manage part of cluster DNS. Check according to your distribution rather than assuming every cluster shares kind's system Pod layout.

### 11.3. Symptom and Troubleshooting Table

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| `web-1` missing | StatefulSet has not created ordinal 1 because `OrderedReady` is waiting on `web-0`, replicas < 2, or controller error | `get sts`, lower-ordinal Pods/Events |
| `web-1` Pending | Scheduling, resource requests, volumes, or node affinity | `describe pod` and Node conditions |
| `web-1` Running but NotReady | Readiness probe failing, application not yet up | Pod conditions, logs, Events |
| Service has no ClusterIP | **Normal** if `clusterIP: None` | Verify headless Service rather than treating as an error |
| Headless Service has no endpoints | Wrong selector, Pod not ready, no Pods | Compare Service selector, Pod labels, and EndpointSlices |
| `web-1.nginx-headless` does not exist | Wrong `serviceName`, namespace/domain, or endpoint not published | `get sts/svc/pod/endpointslice`, DNS from Pod |
| Querying collective Service name returns multiple IPs | **Normal** for a Headless Service with multiple endpoints | Compare against Pod IPs and readiness |
| DNS still returns old IP after Pod deletion | Client/CoreDNS caching or endpoints not yet converged | EndpointSlice, test from fresh client, retry |
| Name resolves but TCP fails | Pod not listening on port, app error, NetworkPolicy/CNI, stale address | Endpoint Ready state, container port, logs, policies |
| Recreated ordinal Pod lacks volume | PVC Pending/attach/mount or StorageClass/CSI error | `get pvc`, Events, storage backend |
| Scale-up stuck without next ordinal Pod | `OrderedReady` blocked by previous replica not Ready | `get pods -w`, `describe sts/pod` |
| Cluster uses a Service proxy replacing kube-proxy | Not a Headless Service error | Verify DNS/endpoints rather than inferring from DaemonSets |

### 11.4. Do Not Fix DNS by Unconditionally Removing Readiness

If you remove readiness probes or enable `publishNotReadyAddresses` without understanding why, clients may connect to Pods that have not finished bootstrapping. In stateful systems, this can cause cascading connection errors or writes hitting unsynchronized replicas.

Clarify **the purpose of the name**:

- For **peer discovery/bootstrap**: members need early visibility, with retries and application-level state verification.
- For **client serving**: generally prefer Ready backends, or use a separate Service routing to the current active role.

Do not conflate two distinct needs into an assumption that "having DNS means it is usable."

## 12. Real-World Model: Three-Member Database Cluster

A distributed database might define:

```text
Namespace: database
StatefulSet: ledger
Headless Service: ledger-peers

ledger-0.ledger-peers.database.svc.cluster.local
ledger-1.ledger-peers.database.svc.cluster.local
ledger-2.ledger-peers.database.svc.cluster.local
```

When a member crashes, the controller works to maintain a Pod with that ordinal name; when the new Pod starts, it can rediscover peers via DNS. If a PVC is bound to the ordinal, the new Pod can access its previous data.

However, to make the system genuinely safe:

1. The application/Operator must know **who the members are**, authenticate peers, and manage cluster join/leave workflows.
2. There must be an appropriate **leader election or consensus** mechanism; never assume ordinal 0 is the primary.
3. Replication and quorum must be configured properly to prevent data loss and split-brain.
4. Backups/snapshots and recovery procedures must be tested.
5. Readiness/startup/liveness probes must match database semantics, avoiding restarts when a peer is merely temporarily unreachable.
6. StorageClass/CSI must support volume requirements, topology, and attach/detach capabilities.
7. Appropriate NetworkPolicy/TLS/RBAC/secrets must be in place; a headless Service is not a security boundary.
8. Monitoring must cover replication lag, leader status, disk capacity, latency, error rates, and upgrade schedules.

### 12.1. Two Services for Two Purposes

A common design is:

- `ledger-peers` (headless): provides **per-member identity DNS** for peer-to-peer communication.
- `ledger-client` (ClusterIP or an Operator-managed Service selector): provides a **client application address** following a routing policy, possibly pointing only to the current primary or an appropriate set of replicas.

Do not use headless Service lookups as a random leader selector. If clients must write to the primary, the application orchestration layer must track who the primary is and handle routing/failover updates.

### 12.2. What Happens When Ordinal 1 Dies?

```mermaid
sequenceDiagram
    participant A as Client / peer app
    participant DNS as Cluster DNS
    participant C as StatefulSet controller
    participant S as Scheduler
    participant K as kubelet/runtime
    A->>DNS: Resolve ledger-1.ledger-peers
    DNS-->>A: Current address (if Ready/published)
    Note over K: Pod ledger-1 deleted/failed
    C->>S: Needs new Pod ledger-1
    S->>K: Assigns new Pod to suitable Node
    K-->>C: New Pod gets UID/IP assigned
    Note over DNS: EndpointSlice/DNS updates asynchronously
    A->>DNS: Retry resolve ledger-1.ledger-peers
    DNS-->>A: New IP once endpoint is published
    A->>K: Reconnect per application protocol
```

The diagram shows the general model and does not guarantee immediate Pod replacement or continuous DNS record availability at every instant. If volumes fail to attach, Nodes lack resources, or the cluster loses quorum, the application still needs its own recovery procedures.

## 13. Common Thinking Mistakes

**False:** "StatefulSet guarantees Pod IPs never change."  
**True:** Ordinals and DNS names are stable by design; Pod IPs can change upon recreation.

**False:** "`web-0` having the same name means it must be the exact same Pod."  
**True:** Check UID; StatefulSet creates a new Pod object with the same name after the old one is deleted.

**False:** "Creating a StatefulSet makes Kubernetes auto-create the Headless Service."  
**True:** The Service must be declared separately, matching `serviceName` with appropriate network/selector configuration.

**False:** "A Headless Service has a fixed ClusterIP like a normal Service."  
**True:** `clusterIP: None`; DNS typically publishes endpoint addresses rather than a single Service VIP.

**False:** "If DNS resolves a Pod, the application is definitely Ready."  
**True:** Readiness, `publishNotReadyAddresses`, caching, and connection state are distinct conditions.

**False:** "Enabling `publishNotReadyAddresses` makes the application ready."  
**True:** It only alters endpoint publication; it neither checks nor fixes application health.

**False:** "Ordinal 0 is by default the database primary."  
**True:** Kubernetes does not assign primary roles; application/Operator/quorum logic is needed.

**False:** "Scaling a StatefulSet means data is safely rebalanced."  
**True:** The controller manages Pods, while data/sharding/replication require separate mechanisms.

**False:** "Deleting a Pod deletes its PVC along with it."  
**True:** PVCs from `volumeClaimTemplates` have their own lifecycle/retention and are normally kept.

**False:** "`Parallel` makes StatefulSet behave identically to Deployment."  
**True:** Ordinals, Pod names, and network/storage identities are still preserved by StatefulSet; only Pod orchestration order in certain operations changes.

## 14. Safe Operations and Controlled Updates

### 14.1. Before Scaling or Deleting a Pod

1. Verify context, namespace, StatefulSet name, and workload owner.
2. Inspect `replicas`, `podManagementPolicy`, `updateStrategy`, and current revision.
3. Check Pods/Nodes/EndpointSlices/PVCs, Ready members, and application quorum health.
4. Review the application runbook: is draining, member removal, snapshotting, or pausing writes needed before reducing replicas?
5. Confirm backups and recovery paths for critical data.
6. Execute changes via an approved procedure, then monitor Pod Ready status, DNS, replication, and application metrics.

Avoid using `kubectl delete pod ... --force --grace-period=0` as a routine fix for databases: forced deletion makes it hard to know whether the old process truly stopped, increasing the risk of concurrent data access or split-brain depending on the application model.

### 14.2. Monitor Both Kubernetes and the Application

| Layer | Signals to observe |
|---|---|
| Controller | `StatefulSet.status.replicas`, `readyReplicas`, `currentReplicas`, `updatedReplicas`, revision |
| Pod | Phase, conditions, readiness, restartCount, Events, Node |
| Networking | Headless Service, EndpointSlice, DNS resolution, peer connections |
| Storage | PVC Bound, PV, attach/detach, disk usage, I/O latency |
| Application | Quorum, leader/primary, replication lag, health, throughput, data errors |
| Security | RBAC, ServiceAccount, NetworkPolicy, TLS/mTLS, Secret and volume permissions |

A StatefulSet showing `3/3 Ready` does not guarantee the database has quorum or consistent replication. Conversely, if member 2 is resyncing, the application may intentionally keep it marked unready for a while.

### 14.3. Security of Ordinal-Based DNS Names

The name `ledger-0.ledger-peers...` aids discovery and routing to a Pod; it **does not authenticate network identity**. Real peers should verify certificates/identities/keys at the protocol level rather than trusting "a hostname ending in `-0`."

A Headless Service also **does not restrict network access**. Use NetworkPolicies (when enforced by the network plugin), TLS, application authentication, and appropriate Kubernetes API permissions. Avoid storing tokens/secrets in labels or annotations just so other Pods can read them.

## 15. Self-Check Exercises

### Exercise 1 — Calculate Pod Names by Ordinal

Given StatefulSet `cache` in namespace `platform`, `replicas: 4`, and default ordinal starting from 0, list:

- The names of the four Pods.
- Which Pod is added when scaling replicas to 5.
- Which ordinals are no longer desired when scaling replicas down to 2.
- Why `cache-1`'s UID may differ from before even though its name is unchanged.

**Hint:** `cache-0` through `cache-3`, adding `cache-4`; scaling down to 2 retains `cache-0` and `cache-1`.

### Exercise 2 — Calculate FQDN

Given:

```text
StatefulSet   = ledger
Namespace     = database
serviceName   = ledger-peers
replicas      = 3
clusterDomain = cluster.local
```

Write out:

1. The ordinal 2 Pod name.
2. The FQDN of ordinal 2 Pod.
3. The FQDN of the headless Service.
4. Two Service/Pod conditions to check when the Pod FQDN fails to resolve.

**Hint:** `ledger-2.ledger-peers.database.svc.cluster.local` is the Pod FQDN; `ledger-peers.database.svc.cluster.local` is the Service name.

### Exercise 3 — Spot the YAML Errors

StatefulSet:

```yaml
metadata:
  name: web
spec:
  serviceName: web-peers
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
```

Headless Service:

```yaml
metadata:
  name: web-headless
spec:
  clusterIP: None
  selector:
    app: other-web
```

Point out at least **two inconsistencies** preventing the Service/DNS from providing the expected identity and rewrite the necessary fields. Should you keep the StatefulSet selector intact or adjust the Service name to fit the original design?

### Exercise 4 — Headless Without ClusterIP

An engineer runs `kubectl get svc nginx-headless`, sees `None` in the ClusterIP column, and concludes "the Service is broken." Explain:

- What does `clusterIP: None` mean?
- When the Service has three Ready backends, how does the DNS response for the collective name typically differ from a normal ClusterIP Service?
- Should a client use the collective name or the specific `web-1.nginx-headless` name when sending a command to a particular member?

### Exercise 5 — Readiness Dependency Cycle

A StatefulSet uses `OrderedReady`; `db-0` only reaches readiness when it can connect to `db-1` and `db-2`. However, the latter two Pods never appear. Explain the cause and consider:

- Is the database's bootstrap requirement flawed?
- Should peer-discovery criteria be separated from client-serving readiness?
- How does `publishNotReadyAddresses` help, and what risks does it introduce?
- Does using `Parallel` completely solve quorum and replication concerns?

### Exercise 6 — Pod Replacement Scenario

Recorded before deleting `web-1`:

```text
name = web-1
uid  = 1234-OLD
ip   = 10.244.1.8
```

After StatefulSet recreates it:

```text
name = web-1
uid  = 5678-NEW
ip   = 10.244.2.11
```

Distinguish **what stayed stable**, **what changed**, and at which layer DNS updates occur. If the workload uses a PVC from template `data`, what naming pattern will ordinal 1's PVC follow?

### Exercise 7 — Distinguish Leader from Ordinal

A three-member database uses ordinals 0, 1, 2. After a Node failure, the application elects ordinal 2 as leader. Why should clients not be forced to write to `db-0.db-headless` just because it is "the first Pod"? Propose an appropriate leader-discovery or routing mechanism for the application.

### Review Questions

1. Does StatefulSet manage Pods directly or via a ReplicaSet like Deployment?
2. Does an ordinal change when a Pod is replaced while remaining at the same replica position?
3. How do Pod name, Pod UID, and Pod IP differ in terms of stability?
4. What resource does `spec.serviceName` reference, and does StatefulSet create that resource automatically?
5. Why does a Headless Service use `clusterIP: None`?
6. How does DNS for a headless Service name differ from DNS for a specific Pod name?
7. Why might a NotReady Pod's DNS lack a record?
8. Does `publishNotReadyAddresses: true` make a Pod ready?
9. In what order does default `OrderedReady` create Pods?
10. Does `Parallel` remove the `web-0`, `web-1` naming rule?
11. How do PVCs created by `volumeClaimTemplates` bind to ordinals by name?
12. Does StatefulSet automatically implement replication/quorum/leader election for applications?
13. When scaling down, why must you check retention policies and backups?
14. Why does a stable DNS name not mean existing network connections keep working?
15. When a Pod's FQDN fails to resolve, in what order do you check Service, EndpointSlice, readiness, and DNS cache?

## 16. Summary

**Ordinals** are the foundation of StatefulSet identity: Pods are named `<StatefulSet>-<ordinal>`, allowing members to be recognized again after Pod replacement. **Pod name/hostname and DNS FQDN** remain stable by ordinal, whereas **UID, Pod IP, and Node** may change.

A **Headless Service** has `clusterIP: None`, is created **separately**, and links via `StatefulSet.spec.serviceName`, publishing DNS for the endpoint set and individual Pods. Whether DNS actually contains records depends on selectors, readiness, EndpointSlices, `publishNotReadyAddresses`, and caching; resolving a name still does not guarantee the application is ready.

**StatefulSet does not automatically make a database safe.** Creation/deletion ordering, DNS names, and per-ordinal PVCs are merely primitives Kubernetes provides. Data durability, replication, leader election, quorum, backups, TLS, NetworkPolicy, resource sizing, and upgrade procedures still require design at the application and platform layers.

Once you understand these boundaries, you can use StatefulSet for workloads needing stable identity, systematically verify network discovery, and deploy, monitor, and troubleshoot following desired-state principles without confusing "stable Pod names" with "an always-available system."

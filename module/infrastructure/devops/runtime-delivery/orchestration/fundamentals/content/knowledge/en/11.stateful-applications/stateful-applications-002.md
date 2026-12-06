# Managing Stable Identity for Replicas with Distinct Roles

## 1. Why Do Some Workloads Need Stable Identity?

For a stateless application, replicas are typically interchangeable. If a Pod is deleted, a Deployment creates a new Pod; the new Pod gets a different name and IP address while still performing the same function. Clients do not need to know which specific replica handles a request because a Service provides a shared access point.

Some stateful applications, however, need to identify each replica across multiple restarts. For example, a distributed database cluster may have three members, each holding a portion of data or participating in a consensus group. A distributed storage system may need nodes with distinct member identities. A message broker cluster may need stable addresses so nodes can discover each other and exchange metadata.

In these cases, creating a new Pod with a completely different name and IP can make it hard for the application to recognize the old member, reattach its data, or maintain per-replica configuration. Kubernetes provides **StatefulSet** to manage Pods that need stable identity and, when needed, dedicated storage per replica.

Stable identity helps a replica be recognized consistently across Pod replacements. It does not mean the Pod retains the same UID, IP, or always runs on the same node. Those attributes can change during the operational lifecycle.

## 2. What Components Form a Replica's Identity?

With StatefulSet, each Pod's identity is built from an ordinal (sequence number) attached to the StatefulSet name. By default, ordinals start at `0`:

```text
ledger-peer-0
ledger-peer-1
ledger-peer-2
```

Each Pod has several important attributes:

| Attribute | Stable across Pod recreation? | Meaning |
| --- | --- | --- |
| Ordinal-based Pod name | Yes, within the same StatefulSet and ordinal | Identifies the replica, e.g., `ledger-peer-1` |
| Ordinal | Yes | Logical position of the replica in the StatefulSet |
| Per-Pod DNS via headless Service | Stable in name; resolved address may change | Helps other members locate the exact replica by name |
| PVC created from `volumeClaimTemplates` | Yes, by claim name tied to ordinal, if claim retention policy allows | Reattaches the replica's storage area when the Pod is recreated |
| Pod UID | No | Unique identifier of a single Pod creation |
| Pod IP | No | Network address that can change when the Pod is rescheduled |
| Running node | No | The Pod may move to another node when replaced |

You can view a replica's logical identity as the combination of the StatefulSet name and its ordinal. DNS and PVCs provide the corresponding network and storage bindings. UID, IP, and node are attributes of the current run and should not be used as long-term member identifiers.

## 3. How Does StatefulSet Manage Stable Identity?

StatefulSet is a workload controller in the `apps/v1` API, suited for applications needing one or more of the following characteristics:

- Stable, ordered Pod names.
- Stable network identity for each Pod.
- Dedicated volumes bound to each ordinal.
- Ordered Pod creation, deletion, or update workflows.

If a StatefulSet named `ledger-peer` has three replicas, Kubernetes creates Pods `ledger-peer-0`, `ledger-peer-1`, and `ledger-peer-2`. When Pod `ledger-peer-1` is deleted, the controller creates a replacement Pod with the same name and ordinal. The new Pod has a new UID and IP, but its logical name remains `ledger-peer-1`.

StatefulSet requires a **governing Service** (the Service managing the StatefulSet's DNS domain), typically a headless Service. The StatefulSet's `spec.serviceName` field references this Service. `volumeClaimTemplates` can be used to create a dedicated PVC for each Pod.

```mermaid
flowchart TB
    STS[StatefulSet ledger-peer\nreplicas: 3]
    SVC[Headless Service\nledger-peer]
    STS --> P0[Pod ledger-peer-0]
    STS --> P1[Pod ledger-peer-1]
    STS --> P2[Pod ledger-peer-2]
    SVC -. DNS domain .-> P0
    SVC -. DNS domain .-> P1
    SVC -. DNS domain .-> P2
    P0 --> V0[(PVC data-ledger-peer-0)]
    P1 --> V1[(PVC data-ledger-peer-1)]
    P2 --> V2[(PVC data-ledger-peer-2)]
```

The diagram illustrates logical relationships: StatefulSet manages Pods by ordinal; the headless Service provides the DNS domain for the group; each Pod can be bound to a separate PVC. Pods may run on different nodes, and volumes are attached according to the storage system's capabilities.

## 4. Headless Services Provide Stable Network Identity

### 4.1. Regular ClusterIP vs. Headless Service

A regular Service typically allocates a ClusterIP as a shared virtual address. Clients call the Service and cluster networking forwards the connection to an appropriate endpoint. This works well when replicas are interchangeable.

A headless Service is declared with `clusterIP: None`. It does not allocate a virtual ClusterIP for connection balancing. Instead, DNS can return the Pod addresses belonging to the Service. This allows applications to discover each replica individually.

For example, a Service named `ledger-peer` in the `default` namespace creates a DNS domain for Pods in the group:

```text
ledger-peer.default.svc.cluster.local
```

A Pod named `ledger-peer-1` can be reached via DNS in the form:

```text
ledger-peer-1.ledger-peer.default.svc.cluster.local
```

This DNS name remains unchanged across Pod recreations, while the IP address it resolves to can change. Applications should use DNS to locate members and never hardcode Pod IPs.

### 4.2. DNS and Readiness State

For a headless Service with a selector, the EndpointSlice controller tracks matching Pods. By default, DNS typically publishes only ready endpoints. If the application needs to discover peers even before they become Ready to bootstrap or form a cluster, consider `publishNotReadyAddresses: true`.

This setting changes endpoint publishing behavior; it does not prove the application is ready to serve requests. When enabled, clients can resolve the addresses of unready Pods. The application must handle failed connections, retries, and initialization state itself. Do not enable it arbitrarily on Services serving user traffic.

A headless Service can provide A/AAAA records for each Pod and SRV records when ports are named. DNS caching can cause clients to temporarily hold stale addresses after a Pod moves nodes or is recreated. Clients need proper re-resolution, timeout, and retry mechanisms.

### 4.3. Headless Service Example

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peer
spec:
  clusterIP: None
  selector:
    app: ledger-peer
  ports:
    - name: peer
      port: 7000
      targetPort: peer
```

This Service selects Pods with label `app: ledger-peer`, allocates no ClusterIP, and publishes the DNS domain for matching endpoints. Naming the `port` as `peer` enables DNS SRV records and allows application configurations to reference the port by name when needed.

## 5. Dedicated PVC per Replica

Stable identity often goes hand in hand with dedicated data per member. StatefulSet supports `volumeClaimTemplates`: the controller creates one PersistentVolumeClaim per Pod based on ordinal. The PVC name is derived from the template name, StatefulSet name, and ordinal.

With a template named `data` and StatefulSet `ledger-peer`, the claims typically take the form:

```text
data-ledger-peer-0
data-ledger-peer-1
data-ledger-peer-2
```

When Pod `ledger-peer-1` is deleted and recreated, StatefulSet reattaches claim `data-ledger-peer-1` to the new Pod. As a result, the replica can continue using the storage area provisioned for its ordinal, even though its UID and IP have changed.

A PVC is a storage request; the PV and StorageClass together with the CSI driver provide the actual volume provisioning and attachment. StatefulSet does not automatically replicate data between PVCs and does not guarantee redundant copies. Having a separate volume per replica does not mean the cluster has replication or backups.

Example volume declaration section:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes:
        - ReadWriteOnce
      resources:
        requests:
          storage: 20Gi
```

The cluster's default StorageClass will be used if available and if `storageClassName` is omitted. In real environments, choose a StorageClass, disk type, IOPS/throughput performance, topology, and backup policy suited to the application.

## 6. Stable Ordinals Do Not Automatically Determine Business Roles

Ordinals give each replica a stable logical position. Applications can use ordinals to assign distinct configuration, such as member `0` acting as an initial seed node or each ordinal owning a fixed shard. However, Kubernetes does not automatically know that `ledger-peer-0` is the leader, `ledger-peer-1` is a follower, or `ledger-peer-2` is standby.

There are two common ways to organize roles:

### 6.1. Roles Bound to Fixed Positions

Some systems partition work by ordinal. For example, three replicas manage three different shards; `ledger-peer-0` is responsible for shard A, `ledger-peer-1` for shard B, and `ledger-peer-2` for shard C. The application can derive configuration from the ordinal or load the corresponding member configuration.

When using this approach, determine what happens if an ordinal goes down. Do shards need to move to another replica? Is data replicated? Does scaling from three to four replicas add a new shard or alter existing partitions? These are decisions of application design and data protocols, not automatic StatefulSet capabilities.

### 6.2. Dynamic Roles Such as Leader and Follower

In consensus systems or leader-based databases, roles typically change based on cluster state. A replica may be the leader at one moment and become a follower after the next election. Applications need leader election protocols, consensus, or separate coordination mechanisms to determine roles.

Do not assume the lowest ordinal is always the leader. Pod `ledger-peer-0` may be created first yet fail, lose connectivity, or no longer qualify to lead. Leader selection must be based on application state and algorithms, with split-brain handling and fencing if required by the system.

| Concept | Provided by StatefulSet? | Must application handle? |
| --- | --- | --- |
| Stable Pod name and ordinal | Yes | No |
| Dedicated DNS per Pod via headless Service | Provides mechanism with Service config | Resolution and connection error handling |
| Dedicated PVC per ordinal | Can be created via `volumeClaimTemplates` | Data formatting, synchronization, and recovery |
| Fixed shard role by ordinal | No | Yes, if used by architecture |
| Leader/follower election | No | Yes |
| Data replication and consistency | No | Yes |
| Business backups and recovery | No | Yes, combined with storage system |

## 7. Ordered Lifecycle of StatefulSet

StatefulSet supports ordered Pod creation and deletion. The default policy is `OrderedReady`:

- When creating or scaling up, Pods are created in ascending ordinal order, starting from the lowest missing ordinal.
- The controller waits for the preceding Pod to reach the Ready state before creating the next Pod.
- When scaling down or deleting a StatefulSet, Pods are terminated in descending ordinal order.

This policy suits applications requiring ordered bootstrapping, such as the first member initializing cluster metadata before subsequent members join. However, it can block initialization if the first Pod never becomes Ready.

If a Pod's readiness depends on all other peers already running, `OrderedReady` can cause a deadlock: ordinal 0 waits for peers 1 and 2, while the controller has not created peers 1 and 2 because Pod 0 is not Ready. In this case, design readiness to accurately reflect serving capability during bootstrapping, or consider `podManagementPolicy: Parallel` if the application can coordinate concurrent peer initialization itself.

`Parallel` allows creating or deleting Pods without waiting for Ready order like `OrderedReady`. It does not eliminate the requirement for the application to handle missing peers, failed connections, and concurrent initialization. This policy affects Pod creation/deletion behavior; StatefulSet rolling updates still follow their own rules.

## 8. Updating StatefulSet and Preserving Identity

StatefulSet supports two update strategies:

- **RollingUpdate:** updates Pods in descending ordinal order, typically starting from the highest ordinal. The controller waits for the new Pod to become Ready before proceeding to the next Pod.
- **OnDelete:** modifying the Pod template does not automatically replace existing Pods; a Pod is only updated when it is deleted and StatefulSet recreates it.

With `RollingUpdate`, the `partition` field can restrict which ordinals are updated. For instance, setting partition to `2` keeps Pods with ordinals below 2 on the old version and updates only Pods with ordinals 2 and above. This mechanism is useful for testing a new version on one member before updating the rest.

When a Pod is replaced during a rollout, its name and ordinal remain the same; its UID and IP change. If the PVC is retained, the new Pod continues mounting the corresponding volume. This preserves member identity, though the application must still support data compatibility between old and new versions, especially across schema or replication protocol changes.

A rollout blocked because a new Pod is not Ready can leave remaining ordinals un-updated. Inspect StatefulSet status, Pod conditions, readiness probes, events, application logs, and PVC mounting. Never delete a PVC to "clean up" a rollout error without determining whether data could be lost.

## 9. Complete Example: Three-Member Cluster

The example below illustrates three replicas with distinct network identities and volumes. The application receives the Pod name and namespace via the Downward API to self-configure member identity.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peer
spec:
  clusterIP: None
  selector:
    app: ledger-peer
  ports:
    - name: peer
      port: 7000
      targetPort: peer
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger-peer
spec:
  serviceName: ledger-peer
  replicas: 3
  selector:
    matchLabels:
      app: ledger-peer
  template:
    metadata:
      labels:
        app: ledger-peer
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: node
          image: registry.example.com/ledger-node:1.0.0
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          args:
            - --member-name=$(POD_NAME)
            - --listen-port=7000
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
          readinessProbe:
            tcpSocket:
              port: peer
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 20Gi
```

Key points to note:

1. Service `ledger-peer` is headless because it has `clusterIP: None`.
2. `serviceName` in the StatefulSet references that Service to establish a stable DNS domain.
3. The StatefulSet's selector matches the labels in the Pod template.
4. Each Pod receives its own name via the `POD_NAME` variable, e.g., `ledger-peer-0`.
5. `volumeClaimTemplates` creates a separate claim for each ordinal; replica data does not share a single PVC.
6. The readiness probe in the example only checks whether the TCP port is open. For real applications, use a health endpoint or probe that accurately reflects cluster participation readiness; an open port does not guarantee data is synchronized or the peer is ready to serve.

The manifest assumes the application image understands the passed arguments and can start a member using a stable name. In real environments, you need to add bootstrap configuration, peer connection security, resource limits, an appropriate StorageClass, backups, and data recovery mechanisms. Do not use this example as a complete production configuration.

## 10. Observing and Verifying Per-Replica Identity

Several commands help observe the StatefulSet, Pods, PVCs, and DNS:

```bash
# View the StatefulSet and Pods by ordinal
kubectl get statefulset ledger-peer
kubectl get pods -l app=ledger-peer -o wide

# View each Pod's dedicated claim
kubectl get pvc

# View endpoints of the headless Service
kubectl get endpointslices -l kubernetes.io/service-name=ledger-peer

# Inspect configuration and status of a specific replica
kubectl describe pod ledger-peer-1

# Check DNS name of a Pod (requires nslookup tool in test image)
nslookup ledger-peer-1.ledger-peer.default.svc.cluster.local
```

If a Pod is recreated, compare the Pod name, UID, and IP before and after. The Pod name typically stays the same by ordinal, while the UID and IP can change. Check that the PVC is attached to the new Pod and verify the application reads the correct data for that replica.

With distributed applications, also observe application-level member state: which peers are participating, which peers are synchronized, who holds the leader role, replication lag, and quorum status. Kubernetes only provides resource status; it does not replace data cluster administration tools.

## 11. Scaling and Deleting StatefulSets Safely

When scaling a StatefulSet from three to four replicas, the controller creates the next ordinal `ledger-peer-3` and the corresponding PVC if `volumeClaimTemplates` is defined. When scaling down to two replicas, Pods with the highest ordinals are deleted first, e.g., `ledger-peer-2` and then `ledger-peer-1`.

For stateful applications, scaling down must be coordinated with application-level decommissioning procedures. Removing a member from a StatefulSet before the application transfers data or updates membership can cause the cluster to lose quorum or leave behind unmanaged data copies.

PVCs created from `volumeClaimTemplates` are retained by default when scaling down or deleting a StatefulSet, unless a retention policy requests deletion. StatefulSet has a `persistentVolumeClaimRetentionPolicy` field with `whenDeleted` and `whenScaled` options (support depends on Kubernetes version). `Retain` keeps the claim; `Delete` allows the controller to delete the claim in the corresponding scenario. Understand the policy thoroughly before applying it because deleting a PVC can lead to deleting the PV or data depending on the reclaim policy and storage system.

Deleting a StatefulSet does not mean data in PVCs has been backed up. Before deleting, scaling down, or changing retention policies, you should:

1. Check application quorum and membership.
2. Migrate or back up data that must be kept.
3. Decommission the member according to application documentation.
4. Confirm which PVCs will be retained or deleted.
5. Check the PV reclaim policy and data recovery capability.

## 12. When to Use StatefulSet vs. Deployment

| Requirement | Deployment | StatefulSet |
| --- | --- | --- |
| Interchangeable replicas | Suitable | Can be used but usually unnecessary |
| Stable name and ordinal per replica | Does not provide an ordinal-based identity model | Suitable |
| Dedicated PVC per replica via template | Does not automatically create per-replica claims | Supported via `volumeClaimTemplates` |
| Ordered replica creation/deletion | Not a primary goal | Has ordering policies |
| Stateless services like web/API | Usually suitable | Only when special identity/storage is required |
| Distributed data clusters needing distinct identity | May require extra design | Usually the more suitable choice |

StatefulSet does not automatically turn an application into a consistent distributed system. It provides identity, ordering, and storage bindings for Pods. The application must still handle replication, consensus, leader election, backups, restores, schema migrations, and split-brain handling.

## 13. Common Errors and Diagnosis

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Higher-ordinal Pod is not created | Preceding Pod is not Ready under `OrderedReady` | `kubectl describe statefulset`, inspect lower-ordinal Pod and readiness |
| Pod has the right name but DNS fails to resolve | Wrong `serviceName`, Service not headless, selector mismatch, or endpoint not published | Inspect Service, EndpointSlice, namespace, and `publishNotReadyAddresses` |
| New Pod runs but cannot see old data | PVC not reattached, claim deleted, or storage error | `kubectl get pvc`, `describe pod`, attach/mount events, and CSI driver |
| Pod in Pending state | PVC unbound, unsuitable node, or insufficient resources | `kubectl describe pod`, `kubectl describe pvc`, StorageClass, and node capacity |
| Member recognized as a brand-new node | Application uses Pod IP/UID instead of stable identity | Use name/ordinal or designed application identity; inspect bootstrap |
| Cluster fails to elect a leader after restart | Peer discovery, quorum, data, or election timeout issue | Application logs, membership, DNS, and replication state |
| Scale down breaks quorum | Replica deleted without decommissioning or rebalancing | Recover per application procedure, inspect membership and backups |
| Rollout stuck at an ordinal | New Pod not Ready or mount/storage error | `kubectl rollout status`, `describe pod`, events, and logs |

Diagnostic steps should progress from Kubernetes resources to application state. For example, if `ledger-peer-1` fails to start, first confirm whether the Pod was created, whether the PVC bound and mounted, and whether peer DNS works; only then inspect logs and cluster join protocols.

## 14. Self-Check Questions

1. Why can a StatefulSet Pod retain its name across recreations while getting a new UID and IP?
2. How does a headless Service differ from a ClusterIP Service in providing endpoints?
3. Which resource does StatefulSet's `serviceName` link to?
4. What naming convention does `volumeClaimTemplates` follow when creating PVCs, and how does it help preserve data?
5. Does an ordinal automatically determine leader or follower? Why or why not?
6. How can `OrderedReady` cause a deadlock when readiness depends on all peers?
7. When scaling down a StatefulSet, which ordinal is typically deleted first, and what must be checked at the application level?
8. Why does StatefulSet not replace application-level backups, replication, and consensus?

StatefulSet provides a way to manage replicas with distinct identities: each Pod has a stable name and ordinal, can have its own DNS via a headless Service, and gets a PVC tied to its ordinal. This mechanism establishes the foundation for stateful applications to recognize members and their data across Pod replacements. Business roles, leader election, replication, and consistency still need to be implemented within the application or data system itself.

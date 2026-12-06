# Deploying Single or Multiple Brokers on Kubernetes with Stable Identity and Storage

> **Chapter:** Operations  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Deploying stateful brokers on Kubernetes while preserving **network identity, broker identity, and persistent store** when Pods are replaced or rescheduled across nodes. Main examples use Apache ActiveMQ Artemis **2.40.0** image, StatefulSet, headless Service, and PersistentVolumeClaim; ActiveMQ Classic is compared near the end.

## 1. A Broker Is a Stateful Workload

A broker holds state that cannot be treated as a single Pod's ephemeral cache:

- Persistent messages not yet ACKed by consumers.
- Queue references, durable topic subscriptions, and backlog.
- Journal, paging, and large-message files.
- Transaction/acknowledgment state and recovery metadata.
- Broker configuration, security users/roles, and node identity details.

Running a broker via `Deployment` with `emptyDir` means a replaced Pod can spin up a fresh instance missing the old journal. Mounting the same volume into multiple active brokers lets two processes write to one store and corrupt data. Scaling replicas without cluster/HA configuration just creates independent broker processes; Kubernetes does not automatically synchronize queues.

StatefulSet provides stable ordinals, stable hostnames, and dedicated PVCs bound to ordinals. For instance, when `artemis-0` is rescheduled, it can reattach claim `data-artemis-0` if the storage provisioner and topology permit. This provides a suitable foundation for stateful brokers, yet **StatefulSet does not automatically configure ActiveMQ replication, clustering, or failover**.

~~~mermaid
flowchart TD
    S["StatefulSet: artemis"] --> P0["Pod artemis-0"]
    S --> P1["Pod artemis-1"]
    P0 --> V0["PVC data-artemis-0"]
    P1 --> V1["PVC data-artemis-1"]
    H["Headless Service: artemis-headless"] --> P0
    H --> P1
    C["Client Service / broker-aware client"] --> P0
    C --> P1
~~~

**Identity layers to distinguish:**

| Layer | Example | Stability Mechanism |
|---|---|---|
| Kubernetes Pod | `artemis-0` | StatefulSet ordinal |
| Network | `artemis-0.artemis-headless.messaging.svc.cluster.local` | Headless Service + DNS |
| Storage | `data-artemis-0` | PVC template + PV |
| Broker | Artemis node ID or Classic `brokerName` | Broker config and persisted instance data |

A stable Pod name does not mean the broker node ID can be regenerated arbitrarily. With Artemis, node/instance details may live inside persisted instance data. Never clone broker A's PVC to create an independent broker B and run both simultaneously: identities and journals can collide.

## 2. Choosing a Topology Before Writing YAML

### 2.1. Single Independent Broker

A StatefulSet with `replicas: 1`, one PVC, and one Service works for labs or workloads that tolerate downtime during broker restarts. The Pod keeps a stable name; the volume containing the broker instance reattaches after Pod replacement. Clients connect via a stable Service. This is **not HA**: when the Pod stops, producers/consumers experience disruption.

### 2.2. Multiple Independent Brokers

If brokers must be isolated by application, tenant, or failure domain, create **one StatefulSet/PVC/configuration per broker**:

~~~text
namespace messaging
  artemis-orders-0   -> PVC data-artemis-orders-0
  artemis-billing-0  -> PVC data-artemis-billing-0
  artemis-audit-0    -> PVC data-artemis-audit-0
~~~

These brokers do not automatically share queues. Clients pick the right endpoint, or routing/bridges/federation are configured at the broker layer.

### 2.3. Cluster or HA Pair

- **Artemis cluster** requires cluster connections/discovery/connectors and proper node identities. Each active broker has its own store; cluster routing is not replication of every message onto every node.
- **Artemis HA** requires primary/backup with replication or shared-store following a supported topology. Backups must stay synchronized with proper activation/fencing.
- **ActiveMQ Classic** uses master/slave or Network of Brokers with distinct semantics. Network connectors forward messages by demand/policy; they do not turn two brokers into one HA store.
- A Kubernetes Service randomly load-balancing across every Pod in an HA pair can send clients to an inactive backup. Use topology-aware client failover or endpoints selecting only the active broker via verified readiness/role.

**Never bump `replicas` from 1 to 3 expecting HA.** Before scaling, you must have per-node configuration, unique identities, discovery/connectors, persistence, and tested client failover.

## 3. How StatefulSet Creates Network Identity and Volumes

With StatefulSet `artemis`, headless Service `artemis-headless`, and namespace `messaging`, the first Pod has hostname `artemis-0`. Default DNS:

~~~text
artemis-0.artemis-headless.messaging.svc.cluster.local
~~~

`cluster.local` is the default cluster domain; clusters may use a different domain.

`volumeClaimTemplates` named `data` creates PVCs:

~~~text
data-artemis-0
data-artemis-1
data-artemis-2
~~~

When `artemis-0` is deleted and the StatefulSet creates a replacement Pod, the controller reuses claim `data-artemis-0` if the PVC still exists and mounts cleanly.

### 3.1. Headless Service

The StatefulSet references an existing headless Service via `spec.serviceName`. The Service sets `clusterIP: None` and manages per-Pod DNS records. It serves peer discovery in topologies, not general application load balancing.

`publishNotReadyAddresses: true` helps when brokers need to resolve peers before Pods pass readiness, though DNS publishes NotReady endpoints too. For client traffic, use a separate Service selecting only eligible Ready Pods.

### 3.2. PVC Retention and Access Modes

- `ReadWriteOnce`: read-write mount on one node; multiple Pods on the same node can still access it.
- `ReadWriteOncePod`: read-write mount restricted to one Pod across the cluster; requires compatible CSI driver/sidecar.
- `ReadWriteMany`: multiple nodes can mount read-write if backend supports it. This does not make a broker journal safe for concurrent writes across multiple brokers.

Kubernetes preserves PVCs when Pods are deleted; PVCs created by StatefulSet are not deleted by default when the StatefulSet is deleted or scaled down. However, deleting a PVC can trigger PV reclamation depending on `persistentVolumeReclaimPolicy`. Check the StorageClass/PV before taking action.

## 4. Selecting Storage for Journal and Paging

Brokers are sensitive to **durable write latency, fsync, IOPS, throughput, and filesystem consistency**. Never choose storage based solely on capacity.

| Storage Type | Use When | What to Verify |
|---|---|---|
| Block volume via CSI | Standard choice for journals | IOPS/latency, fsync, detach/attach on Pod node moves |
| SSD-backed StorageClass | High persistent workloads | Sustained throughput, quotas, burst credits |
| Local PV | Low latency on a specific node | Node failure, rescheduling, and complex DR |
| Network filesystem/RWX | Only when explicitly supported by broker/version/storage | Locking, cache consistency, shared-store semantics |
| `emptyDir` | Caches or temporary scratch data | Never use for journals that must survive Pod replacement |
| `hostPath` | Single-node labs | Non-portable, node-bound, hard to recover |

With Artemis replication HA, each broker node typically uses its own persistent storage. Shared-store HA is a different model; use a shared filesystem only when storage satisfies broker-supported locking/consistency guarantees. **Never mount one read-write journal PVC across two independent active brokers.**

### 4.1. Estimating Capacity

\[
D_{\text{required}} =
D_{\text{journal}} +
D_{\text{paging}} +
D_{\text{large-message}} +
D_{\text{metadata}} +
D_{\text{headroom}}.
\]

Backlog during downstream downtime can be estimated as:

\[
D_{\text{backlog}} \approx
\lambda \times T_{\text{outage}} \times \bar{s},
\]

where \(\lambda\) is messages/second, \(T_{\text{outage}}\) is seconds, and \(\bar{s}\) is bytes/message. This only approximates payload; journal records, queue references, paging, replication, and safety margins push actual usage higher.

Monitor free disk, page bytes, journal growth, oldest message age, and forecast time-to-watermark. Running out of disk can cause the broker to reject producers or halt operations depending on policy.

## 5. Preparing Namespace, Secrets, and Image

Examples use the official image `apache/activemq-artemis:2.40.0`. For this release, the container uses `ARTEMIS_USER`, `ARTEMIS_PASSWORD`, `ANONYMOUS_LOGIN`, and instance directory `/var/lib/artemis-instance`. This is a version-pinned example; production should pin a scanned **digest** with verified signatures/provenance, never the `latest` tag.

### 5.1. Namespace

~~~bash
kubectl create namespace messaging
~~~

### 5.2. Bootstrap Administrator Secret

Provision Secrets via a secret manager/External Secrets or secure pipeline. The manifest below only shows structure; never commit real passwords to Git.

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: artemis-bootstrap-admin
  namespace: messaging
type: Opaque
stringData:
  ARTEMIS_USER: broker-admin
  ARTEMIS_PASSWORD: REPLACE_FROM_SECRET_MANAGER
~~~

This account is for bootstrap/admin, **not a shared credential for applications to connect with**. Create distinct users/roles for producers, consumers, and operators, granting least-privilege permissions on required addresses/queues.

**Secret rotation:** the image uses environment variables when creating the broker instance on first startup. Once the PVC holds an existing instance/configuration, changing `ARTEMIS_PASSWORD` in the Secret does not necessarily update passwords persisted in the broker's security store. Rotation must update identities inside the broker via supported procedures, sync the new Secret, and restart/reconnect clients cleanly.

### 5.3. Application Credentials

Java apps use separate Secrets, e.g., `orders-jms-client` holding `JMS_USERNAME` and `JMS_PASSWORD`. Never pass the bootstrap administrator Secret into application Pods. Broker admin, application identities, and cluster/bridge identities are distinct roles.

## 6. Artemis Manifest: Headless Service, Client Service, and StatefulSet

This manifest deploys **one standalone broker** in namespace `messaging`. Tune StorageClass, capacity, resource limits, image digest, Secret, and NetworkPolicy to your cluster.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: artemis-headless
  namespace: messaging
  labels:
    app.kubernetes.io/name: artemis
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app.kubernetes.io/name: artemis
  ports:
    - name: core
      port: 61616
      targetPort: core
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: artemis-client
  namespace: messaging
  labels:
    app.kubernetes.io/name: artemis
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: artemis
  ports:
    - name: core
      port: 61616
      targetPort: core
      protocol: TCP
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: artemis
  namespace: messaging
spec:
  serviceName: artemis-headless
  replicas: 1
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: OnDelete
  selector:
    matchLabels:
      app.kubernetes.io/name: artemis
  template:
    metadata:
      labels:
        app.kubernetes.io/name: artemis
    spec:
      terminationGracePeriodSeconds: 180
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: broker
          image: apache/activemq-artemis:2.40.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: core
              containerPort: 61616
              protocol: TCP
            - name: console
              containerPort: 8161
              protocol: TCP
          env:
            - name: ARTEMIS_USER
              valueFrom:
                secretKeyRef:
                  name: artemis-bootstrap-admin
                  key: ARTEMIS_USER
            - name: ARTEMIS_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: artemis-bootstrap-admin
                  key: ARTEMIS_PASSWORD
            - name: ANONYMOUS_LOGIN
              value: "false"
          volumeMounts:
            - name: data
              mountPath: /var/lib/artemis-instance
          resources:
            requests:
              cpu: "1"
              memory: 2Gi
            limits:
              cpu: "2"
              memory: 4Gi
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          startupProbe:
            tcpSocket:
              port: core
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 30
          readinessProbe:
            tcpSocket:
              port: core
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-rwo
        resources:
          requests:
            storage: 100Gi
~~~

### 6.1. Two Services Have Different Responsibilities

- `artemis-headless` is the governing service for the StatefulSet, providing per-Pod DNS.
- `artemis-client` is the ClusterIP for applications. Because this manifest runs one replica, the Service routes to that single broker.
- Port 8161 is declared on the container for internal management, not exposed via `artemis-client`. If Console access is needed, create a separate Service/Ingress with authentication, TLS, and network restrictions.

With the default cluster domain, the client endpoint is:

~~~text
artemis-client.messaging.svc.cluster.local:61616
~~~

Per-broker DNS is:

~~~text
artemis-0.artemis-headless.messaging.svc.cluster.local:61616
~~~

### 6.2. Why Mount the Entire Instance Directory?

In image 2.40.0, `/var/lib/artemis-instance` holds both instance configuration and data. Mounting the PVC here ensures config, identity, and store survive container replacement. Mounting only a subdirectory while the broker writes journal or config elsewhere can still lose data.

**Do not assume this path holds for every Artemis tag.** Newer images may change filesystem layouts; verify against documentation for the exact image digest. Never point a new image version at an old volume path solely because an earlier manifest worked.

### 6.3. What Are the Limits of These Probes?

`startupProbe` gives the broker time to boot and recover its journal; here up to roughly 300 seconds. The TCP `readinessProbe` only confirms the Core port accepts TCP connections. It **does not prove** users can authenticate, queues are provisioned, cluster/backup peers are healthy, or consumers can process messages.

Production may add release-verified broker-aware health checks or external synthetic JMS probes. Do not set an aggressive TCP liveness probe: when the broker is paging/recovering under load, repeated restarts prolong recovery. If the broker process exits, Kubernetes restarts the container via its restart policy; add liveness only when you have a reliable signal for hung deadlocks that never exit.

### 6.4. JVM and Container Memory

Container memory limits are not 100% Java heap. Brokers also need direct memory, thread stacks, metaspace, native allocations, and page cache. Configure heap via the mechanism supported by the image/version, keep headroom below the container limit, and benchmark with paging/large messages. Never copy one fixed `-Xmx` across all workloads.

## 7. StorageClass, Access Modes, and Data Across Pod Replacement

### 7.1. Inspecting PVCs

With StatefulSet `artemis` and claim template `data`, ordinal 0's PVC is `data-artemis-0`:

~~~bash
kubectl get statefulset artemis -n messaging
kubectl get pods -n messaging -o wide
kubectl get pvc data-artemis-0 -n messaging
kubectl describe pvc data-artemis-0 -n messaging
kubectl get pv
~~~

A `Pending` PVC typically indicates a missing StorageClass, an inactive provisioner, mismatched capacity/access mode, or unbindable topology constraints.

### 7.2. Choosing an Access Mode

- `ReadWriteOnce`: read-write mount on one node; multiple Pods on that node can still access it.
- `ReadWriteOncePod`: read-write mount restricted to one Pod across the cluster; requires compatible CSI driver/sidecar.
- `ReadWriteMany`: multiple nodes can mount read-write if backend supports it. That does not make a broker journal safe for concurrent writes across multiple brokers.

For one broker process/claim, `ReadWriteOncePod` is stricter where CSI supports it. The manifest uses `ReadWriteOnce` for broader compatibility; switch after verifying your storage driver.

### 7.3. PVC Retention and Deleting Data

StatefulSets keep PVCs when Pods are deleted; PVCs created by `volumeClaimTemplates` are not deleted by default when the StatefulSet is deleted or scaled down. However, if an operator deletes a PVC, its PV may be reclaimed under `Delete` or `Retain` policies.

1. Before deleting a StatefulSet, verify PVCs/PVs and reclaim policies.
2. Back up the broker store using a consistent, supported method.
3. Verify restore in an isolated environment.
4. Delete PVCs only with data-retirement approval after reconciling messages/backlogs.
5. Never use `kubectl delete pvc` to "fix" Pending Pods or mount errors.

### 7.4. Journal Snapshots

Volume snapshots may be crash-consistent or application-consistent depending on CSI/backend. If the broker is actively writing to the journal, an uncoordinated snapshot may not equal a valid backup. Use broker-aware backups/quiesce or vendor/storage-verified snapshot procedures; test restores periodically and measure RPO/RTO.

## 8. Graceful Shutdown, Rolling Updates, and Node Drains

### 8.1. Pod Termination

When a Pod is deleted or a node drains, kubelet sends SIGTERM and waits `terminationGracePeriodSeconds`. Here 180 seconds allows the broker time to shut down and close its store. Base actual values on journal size and image shutdown behavior.

Do not set a short grace period that routinely force-kills the container. Unclean shutdowns lengthen journal recovery on next startup and can increase redeliveries.

### 8.2. `OnDelete` for Controlled Version Upgrades

The manifest sets:

~~~yaml
updateStrategy:
  type: OnDelete
~~~

When updating the image/config template, StatefulSet does not automatically replace running Pods. Operators perform:

1. Back up / verify restore and read release notes.
2. Update image digest/config revision.
3. Confirm Pods are healthy and queue backlogs are within limits.
4. Delete one Pod during the maintenance window; StatefulSet recreates the Pod with the same ordinal/PVC.
5. Wait for broker recovery, readiness, and messaging smoke tests to PASS.
6. Proceed to the next node only if topology/HA permits.

With a single broker, replacing the Pod causes downtime; `OnDelete` does not provide HA. With an HA pair, update nodes in supported order, preserve backup state, and never restart both simultaneously.

### 8.3. PodDisruptionBudget

A PDB limits voluntary disruptions such as evictions during node drains; it does not prevent node crashes or storage failures. Example for a cluster with **two broker replicas genuinely ready to serve by design**:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: artemis-pdb
  namespace: messaging
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: artemis
~~~

Do not apply a PDB with `minAvailable: 1` to a single-Pod StatefulSet if node drains are expected: evictions will be blocked because Ready Pods cannot drop below one. With primary/backup pairs, PDB selectors and readiness must reflect reality; if the backup is not considered Ready, the PDB may block drains unexpectedly.

### 8.4. Placement for HA

Place primary and backup on distinct nodes/zones using pod anti-affinity or topology spread constraints. If both Pods land on the same node/zone, a single node/zone outage loses both. Spread rules must fit available nodes; `requiredDuringScheduling` can leave Pods Pending if the cluster lacks enough topology domains.

## 9. Multi-Broker Deployments: Avoid Random Load Balancing

| Model | Kubernetes Layout | Broker Requirements |
|---|---|---|
| Multiple independent brokers | One 1-replica StatefulSet, PVC, and Service per broker | Separate configs and identities; apps select broker by domain |
| Artemis cluster | Multi-Pod StatefulSet/Operator with headless DNS | Cluster connections/discovery, connector URIs, unique node identities, cluster credentials |
| Artemis HA primary/backup | Primary/backup workloads and PVCs per HA design | Replication/shared store, activation/fencing, backup topology, and HA clients |

### 9.1. Multiple Independent StatefulSets

Example naming:

~~~text
artemis-orders
artemis-billing
artemis-audit
~~~

Each StatefulSet has `replicas: 1`, its own headless Service, PVC, broker config, and client Service. If bridging between them is needed, configure broker bridges/federation with proper routing/security designs.

### 9.2. Artemis Cluster

Each Pod needs peer discovery/connectors resolvable via stable DNS. Do not assume UDP multicast/JGroups multicast works across every CNI/cloud network.

Cluster configuration must address:

- Each broker keeps a unique identity/node ID persisted across restarts.
- Peer connectors use DNS/ports reachable from all Pods.
- Cluster users/passwords and security permissions are managed separately.
- Address/queue routing types, redistribution, and message load are clearly understood.
- When a node leaves the cluster, clients/consumers and message ownership recover per policy.
- Cluster connections do not mean every message is replicated to every node.

If using one StatefulSet with `replicas: 3`, Kubernetes creates three separate PVCs, yet broker config inside the shared Pod template is identical. You must supply **per-ordinal configuration** or use an operator that assigns unique broker identities/connectors per Pod. Otherwise, node IDs/broker names may collide or independent brokers may get randomly load-balanced by Services.

### 9.3. Artemis HA Pair

For primary/backup, configure broker HA mode and storage via supported replication or shared store. Kubernetes only maintains Pod identity/PVCs; it does not promote backups, fence old primaries, or sync journals.

Never front both primary and backup with a single round-robin ClusterIP Service and point all clients there. Use broker-aware HA clients/topologies or Services selecting only the active endpoint via verified readiness/role.

## 10. Network, TLS, and Security Boundaries

### 10.1. NetworkPolicy

A `ClusterIP` Service only scopes exposure at the Service layer; Pods can still receive internal traffic depending on NetworkPolicy/CNI. This sample permits `orders-api` Pods in namespace `orders` to reach Artemis on port 61616:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-to-artemis
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: artemis
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app.kubernetes.io/name: orders-api
      ports:
        - protocol: TCP
          port: 61616
~~~

NetworkPolicies are additive. For default-deny ingress, add an appropriate namespace default-deny policy on a CNI supporting NetworkPolicy. Verify actual namespace labels before deploying.

### 10.2. TLS and Management Ports

- Production broker acceptors should use TLS with certificates/SANs matching hostnames clients use.
- If clients connect via Service DNS, certificates must match the Service name or clients must connect to covered endpoints.
- Port 8161 (HTTP console/management) must be restricted to controlled admin networks/gateways; never expose it on the application Service.
- Manage certificates via Secrets/CSI/secret operators; rotation includes trust chains, broker reloads/restarts, and client reconnects.
- NetworkPolicies must also allow cluster/HA/replication traffic between broker peers beyond client ports, matching the topology.

### 10.3. Security Context and Filesystem Permissions

Artemis 2.40.0 runs as non-root user `artemis`; mounted PVCs must grant write access to that user. When setting `runAsUser`, `runAsGroup`, or `fsGroup`, verify the actual UID/GID of the pinned image digest and CSI driver behavior. Never fix permissions with `chmod -R 777` or run the broker as root to bypass mount errors.

## 11. ActiveMQ Classic on Kubernetes

Classic is also a stateful workload using StatefulSet/PVC/headless Service on Kubernetes, though containers, protocols, configurations, and storage paths differ from Artemis.

- Official Classic images use repository `apache/activemq`; pin release tags/digests, never `latest`.
- Port 61616 is typically the OpenWire connector; 8161 is the web console in common images.
- Persistent data resides where the broker resolves `activemq.data`/`dataDirectory` in `activemq.xml`. Inspect the actual image and config; **never mount Artemis's `/var/lib/artemis-instance` path into Classic**.
- Each standalone Classic broker needs a unique `brokerName`, connectors, and KahaDB path.
- Master/slave/shared storage or Network of Brokers require storage/locking/network connector configs per Classic docs; StatefulSet does not provide those semantics automatically.
- Durable topic subscriptions and message stores must reside on the broker's dedicated PVC.

Illustrative Classic configuration fragment to merge into existing `activemq.xml`:

~~~xml
<broker brokerName="orders-classic-0"
        dataDirectory="ACTIVEMQ_DATA_DIR"
        persistent="true">
    <!-- persistenceAdapter, transportConnectors,
         plugins, and destinationPolicy per broker config -->
</broker>
~~~

`ACTIVEMQ_DATA_DIR` is a placeholder to replace with the actual PVC-mounted path used by the image. Never let two independent brokers share a KahaDB directory. If using shared-store HA, follow only Classic-supported file locking/shared filesystem models; an arbitrary `ReadWriteMany` PVC does not automatically act as a safe shared store.

## 12. Deploying and Verifying on the Cluster

### 12.1. Applying Resources

Save the manifest as `artemis-statefulset.yaml`, provision Secrets separately from your secret manager, then run:

~~~bash
kubectl apply -f artemis-statefulset.yaml
kubectl rollout status statefulset/artemis -n messaging --timeout=10m
~~~

Inspect:

~~~bash
kubectl get statefulset,pods,services,pvc -n messaging
kubectl describe pod artemis-0 -n messaging
kubectl describe pvc data-artemis-0 -n messaging
kubectl get endpointslices -n messaging
kubectl logs artemis-0 -n messaging
~~~

If a Pod stays `Pending`, check Events, PVC binding, StorageClass, node affinity, and resource requests. If `CrashLoopBackOff`, inspect startup logs, Secret keys, volume permissions, and broker configuration.

### 12.2. Verifying Identity

~~~bash
kubectl get pod artemis-0 -n messaging -o wide
kubectl exec artemis-0 -n messaging -- hostname
kubectl get pvc data-artemis-0 -n messaging -o wide
kubectl get service artemis-headless artemis-client -n messaging
~~~

Confirm Pod hostname is `artemis-0`, PVC `data-artemis-0` is `Bound`, headless DNS resolves to the Pod IP, Client Service has a Ready endpoint, and broker startup logs open the expected persistent path.

### 12.3. Testing Pod Replacement While Preserving Storage

In a test environment, write a persistent event with an event ID, check queue depth, then delete the **Pod**:

~~~bash
kubectl delete pod artemis-0 -n messaging
kubectl rollout status statefulset/artemis -n messaging --timeout=10m
kubectl get pod artemis-0 -n messaging -o wide
kubectl get pvc data-artemis-0 -n messaging
~~~

The StatefulSet creates a new `artemis-0` Pod and reattaches PVC `data-artemis-0`. Connect a client, consume the event, and reconcile the event ID. This tests Pod replacement/storage reattachment, **not** HA failover between two brokers.

### 12.4. Post-Restart Checks

Verify the broker loads the right config/node identity, completes journal recovery, keeps queues/addresses and durable subscriptions, redelivers unacked messages properly, accepts client reconnects, and maintains stable disk/page/journal metrics. Never rely solely on Pod `Ready`; TCP probes can pass while business destinations or authorization remain broken.

## 13. Scaling, Upgrading, and Data Recovery

### 13.1. Scaling StatefulSet

~~~bash
kubectl scale statefulset artemis -n messaging --replicas=2
~~~

This creates `artemis-1` and PVC `data-artemis-1`. It **does not** configure cluster connections, generate unique broker configs, move messages, replicate journals/durable subscriptions, or create an HA backup. Scale only after per-pod identity/config, discovery, storage, and routing policies are tested.

If you only need higher consumer throughput, scale the consumer application independently; scaling the broker is not always required.

### 13.2. Upgrading Images

With `OnDelete`, after updating the image digest, manually restart Pods in a planned order:

1. Read release notes and compatibility details.
2. Rehearse backup/restore.
3. Verify PVC and storage health.
4. Drain/reduce producer traffic if maintenance requires.
5. Upgrade one node in supported HA order.
6. Run smoke tests covering JMS, persistence, subscriptions, redelivery, and failover.
7. Monitor disk, GC, journal recovery, and queue age.

Never blindly roll back binaries if the new version altered store/config formats. Restoring from a consistent backup may be safer, factoring in RPO and post-backup messages.

### 13.3. Restoring PVCs or Snapshots

When restoring, attach the snapshot/clone to a single broker Pod in an isolated environment. Verify node identity, broker config, queue counts, message IDs, and subscription state before allowing production clients to connect.

Never run the original broker and a clone restored from the same snapshot with the same identity on the same network/cluster simultaneously. That causes duplicate node identities, connector confusion, split-brain, or duplicate message deliveries.

## 14. Anti-Patterns to Avoid

- **Deployment + emptyDir:** loses journal/store on Pod replacement.
- **One PVC for multiple active brokers:** risks overwriting/corrupting the journal.
- **Increasing StatefulSet replicas without cluster config:** creates isolated brokers without message replication.
- **ClusterIP round-robin across primary and backup:** sends clients to an inactive node.
- **Sharing one broker identity/config across brokers:** causes duplicate node identities/connectors or security state conflicts.
- **Cloning a PVC to spin up a new broker:** duplicates persisted identity and store.
- **Using hostPath in production:** binds data to a single node, complicating rescheduling and DR.
- **Deleting PVCs to fix Pending/CrashLoop:** destroys messages and subscription state.
- **Overly sensitive TCP liveness probes:** triggers restart loops while recovering/paging.
- **Exposing 8161 to the Internet:** widens the administrative attack surface.
- **Updating Secret expecting broker password to auto-update:** environment bootstrap does not necessarily modify existing instances.
- **Snapshotting live journals without supported quiescing:** produces inconsistent backups.
- **PDB `minAvailable: 1` on a single-Pod StatefulSet:** blocks voluntary evictions and node drains.
- **Arbitrarily scaling down StatefulSets:** PVCs may remain while Pod/cluster topology and service availability break.
- **Sharing storage between Artemis and Classic:** incompatible store layouts, broker processes, and locking semantics.

## 15. Operational Acceptance Matrix

| ID | Scenario | PASS Evidence |
|---|---|---|
| K8S-01 | Pod created by StatefulSet | Stable Pod ordinal/hostname |
| K8S-02 | Headless DNS | FQDN resolves to exact Pod IP |
| K8S-03 | PVC binding | Matching ordinal claim Bound via StorageClass |
| K8S-04 | Delete Pod and recreate | Same PVC reattached, message IDs preserved |
| K8S-05 | Broker restart | Journal recovery, queue/subscription state intact |
| K8S-06 | Storage unavailable | Pod does not accept traffic; alert and runbook triggered |
| K8S-07 | Disk nearing full | Watermark alerts/backpressure active |
| K8S-08 | Node drain | Graceful shutdown, PDB/maintenance policies honored |
| K8S-09 | Image upgrade | New runtime version/digest, JMS regression PASS |
| K8S-10 | Snapshot restore | Store and identity verified in isolated environment |
| HA-01 | Primary failover | Backup activation and client reconnect per topology |
| HA-02 | Backup unreachable | Alert/RTO failure recorded, no false HA PASS |
| SEC-01 | App user connects | Least-privilege permissions; admin secret absent from app Pods |
| SEC-02 | NetworkPolicy | Only authorized workloads reach Core port |
| SEC-03 | Management console | 8161 reachable only from controlled admin network |
| MULTI-01 | Add second broker | Unique config/node identity/PVC and routing verified |
| MULTI-02 | Classic broker | `activemq.data` on separate PVC, OpenWire/ACLs valid |
| DATA-01 | Recovery after failure | Event IDs, DLQ, durable subscriptions, and DB inbox reconciled |

Simply observing a `Running` Pod or Service endpoint does not prove the broker recovered data and processes messages properly.

## 16. Runbook When a Broker Pod Fails to Start or Loses Data

### Pod Pending

1. Inspect `kubectl describe pod` and Events.
2. Check PVC `Bound` state, StorageClass, and CSI provisioner.
3. Check volume node affinity/zone constraints.
4. Check resource requests, quotas, and scheduling constraints.
5. Never delete the PVC to "retry."

### CrashLoopBackOff

1. Read `kubectl logs --previous`.
2. Verify Secret name/keys and read permissions.
3. Verify volume ownership/UID/GID and filesystem permissions.
4. Verify broker configuration and image version/paths.
5. Check whether the broker is recovering the journal or hitting corruption; avoid rapid restart loops.

### Pod Running Yet Clients Cannot Connect

1. Inspect Service/EndpointSlices and target ports.
2. Check NetworkPolicy, DNS, and TLS/SAN.
3. Check acceptor protocols/ports.
4. Check users/roles and credential rotation.
5. Check whether readiness probe is TCP-only or broker-aware.
6. Never expose the management console as a workaround for diagnosing Core/OpenWire.

### New Pod Starts with Empty Queues/Subscriptions

1. Confirm the Pod mounts the exact PVC claim name and volume ID.
2. Verify mount path matches the image version.
3. Inspect startup logs and broker instance path.
4. Verify node identity and config revision.
5. Reconcile message IDs, queues/addresses, durable subscriptions, expiry/DLQ.
6. Halt traffic if suspecting the Pod booted an empty store; stop writing to the wrong instance.
7. Restore from a verified backup/snapshot and reconcile per RPO.

## 17. Pre-Production Broker Checklist

- [ ] Explicitly chosen standalone, multiple independent brokers, Artemis cluster, or HA pair.
- [ ] StatefulSet used for stateful brokers and headless Service for Pod identity.
- [ ] Pod ordinals, DNS FQDNs, PVC claims, and broker node identities inventoried.
- [ ] Each broker has a separate persistent store, unless explicitly using supported shared-store HA.
- [ ] StorageClass meets IOPS/latency/fsync requirements with capacity/headroom.
- [ ] PVC retention, PV reclaim policy, backups, and restore tests defined.
- [ ] Image pinned by release/digest; instance/data paths match version.
- [ ] Bootstrap admin Secret separated from app user/role credentials.
- [ ] TLS/SAN, NetworkPolicy, security context, and management access controlled.
- [ ] Startup/readiness probes match appropriate health depth; no aggressive TCP liveness probes.
- [ ] Graceful termination duration sufficient and rollouts ordered.
- [ ] PDB/anti-affinity/topology spread match broker count and HA mode.
- [ ] Replicas never scaled without per-node config/discovery/unique identity.
- [ ] Clients use appropriate endpoints/failover rather than round-robin Services across active/backup.
- [ ] Tested Pod replacement, broker restart, node drain, failover, PVC reattach, and restore.
- [ ] Alerts exist for queue age/depth, journal/page/disk, consumer count, restarts, reconnects, and DLQ.
- [ ] Runbooks preserve PVCs/message stores before troubleshooting.

## 18. Conclusion

**Kubernetes preserves Pod identity and attaches storage stably; the broker remains responsible for its own identity, persistence, replication, and failover.** StatefulSet and headless Services provide ordinal-based hostnames; `volumeClaimTemplates` allocate dedicated PVCs per Pod. On Pod replacement, the same identity and PVC let the broker recover its previous instance/store.

For a single broker, a single-replica StatefulSet and one PVC make a clear baseline. For multiple brokers, design explicitly for independent brokers, an Artemis cluster, or an HA pair; `replicas > 1`, ClusterIP, and PVCs do not automatically provide replication or exactly-once guarantees. Reliability comes from **stable identity + durable storage + proper broker topology + graceful operations + tested backup/restore + end-to-end message verification**.

## References

- Kubernetes StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- Kubernetes Persistent Volumes and access modes: https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- Kubernetes startup/readiness/liveness probes: https://kubernetes.io/docs/concepts/workloads/pods/probes/
- Apache ActiveMQ Artemis 2.40.0 documentation: https://activemq.apache.org/components/artemis/documentation/2.40.0/
- Apache ActiveMQ Classic Docker image: https://activemq.apache.org/components/classic/documentation/docker-image

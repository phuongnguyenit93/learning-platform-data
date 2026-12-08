# Kubernetes: StatefulSet, Service, and Node Discovery in Redis

## 1. The Problem of Deploying Redis on Kubernetes

Redis is a key-value data system featuring String, Hash, Set, Sorted Set, and Streams structures. When an application uses Redis as a cache or durable state store, running Redis in Kubernetes must solve three problems simultaneously:

1. **Stable identity for each Redis process** so nodes recognize one another after Pod recreation.
2. **Connection routing** from applications to the right node, especially when Redis Cluster partitions 16,384 hash slots.
3. **Persisting data and cluster config** across the Pod lifecycle while handling failover, scaling, and controlled updates.

This lesson focuses on three Kubernetes primitives: **StatefulSet**, **Service**, and **DNS/node discovery**. The example uses a **Redis Cluster of 6 Redis processes** (typically initialized as 3 masters and 3 replicas), Redis 7.4, namespace `redis-demo`. This is an illustrative setup for learning and testing in a Kubernetes cluster with a StorageClass capable of provisioning volumes. Production environments require adding network policies, TLS, monitoring, backups, upgrade plans, and verifying replica placement across distinct failure domains.

After this lesson, readers will be able to:

- Distinguish Pod identity, Pod IP, Service IP, and Redis Cluster topology.
- Build a StatefulSet with dedicated volumes for each Redis Pod.
- Use a headless Service to resolve DNS names of individual nodes, and understand the role of a ClusterIP Service.
- Initialize a cluster, inspect Redis Cluster, and diagnose DNS, connectivity, or quorum-loss failures.
- Explain why increasing StatefulSet replica count alone does not equate to scaling Redis data.

## 2. Choose the Redis Model Before Choosing Kubernetes Resources

| Redis model | Structure | How clients find serving nodes | Kubernetes role |
|---|---|---|---|
| **Standalone** | One primary Redis, no sharding or auto-failover | Connects to one fixed endpoint | 1-replica StatefulSet and ClusterIP Service usually suffice |
| **Primary + replica, Sentinel** | Replication and Sentinel monitoring/electing new primary | Sentinel-aware client queries Sentinel for current primary | StatefulSet, headless Service for node addresses; a primary-only Service requires selector updates or a controller |
| **Redis Cluster** | 16,384 hash slots sharded; replication and failover managed by Redis Cluster | Redis Cluster client learns slot map from Redis and handles `MOVED`/`ASK` redirects | StatefulSet provides stable Pods; headless Service provides DNS; Redis maintains node relationships internally |

**Kubernetes does not automatically turn multiple Redis Pods into a Redis Cluster.** A StatefulSet only creates Pods, volumes, and deterministic network identities. Redis Cluster must be initialized via Redis tooling or a cluster-capable controller/operator.

In Redis Cluster, **StatefulSet** `replicas` is the total Pod count, whereas a **Redis** "replica" is a node replicating data from a master. These two terms are not equivalent: setting `replicas: 6` on a StatefulSet does not automatically create 3 masters + 3 replicas inside Redis.

## 3. How Does StatefulSet Provide Identity and Storage?

Suppose we have a StatefulSet named `redis`, in namespace `redis-demo`, with `replicas: 6`. Kubernetes names Pods by ordinal:

| Pod | DNS name with headless Service `redis-headless` | PersistentVolumeClaim created by StatefulSet |
|---|---|---|
| `redis-0` | `redis-0.redis-headless.redis-demo.svc.cluster.local` | `data-redis-0` |
| `redis-1` | `redis-1.redis-headless.redis-demo.svc.cluster.local` | `data-redis-1` |
| `redis-2` | `redis-2.redis-headless.redis-demo.svc.cluster.local` | `data-redis-2` |
| `redis-3` | `redis-3.redis-headless.redis-demo.svc.cluster.local` | `data-redis-3` |
| `redis-4` | `redis-4.redis-headless.redis-demo.svc.cluster.local` | `data-redis-4` |
| `redis-5` | `redis-5.redis-headless.redis-demo.svc.cluster.local` | `data-redis-5` |

DNS names assume the default cluster domain `cluster.local`; if your Kubernetes cluster uses a different domain, substitute the corresponding suffix.

StatefulSet guarantees stable **Pod names and ordinal-bound PVCs**. When `redis-2` is replaced, the new Pod keeps the name `redis-2` and normally reattaches PVC `data-redis-2`. However, **Pod IP addresses can change**, and a Redis node ID is not the Pod name:

- Redis stores its node ID, peer relationships, and cluster metadata in `nodes.conf`, managed by Redis itself. Keeping this file in `/data` persists it across restarts.
- Redis stores RDB/AOF inside the data volume if persistence is enabled.
- Kubernetes Service/DNS resolves the Pod's current IP from its stable hostname.
- Redis Cluster must still exchange state over the cluster bus and update membership when IPs change. Stable DNS names do not guarantee automatic recovery across every IP change scenario.

With `volumeClaimTemplates`, each Pod receives its own PVC. **Never use one shared writable volume across all Redis Pods** to replace Redis replication. Choose storage suited to the workload, capable of reattaching when Pods reschedule across nodes, and pair it with a separate backup/restore plan.

## 4. Headless Service, ClusterIP Service, and Two Discovery Layers

### 4.1. Headless Service Maps Node Names to Pod Addresses

A Service declaring `clusterIP: None` is called a *headless Service*. It does not allocate a virtual IP to load-balance Redis connections. Instead, Kubernetes DNS returns the addresses of matching endpoints/Pods. When a StatefulSet sets `serviceName: redis-headless`, each Pod also receives a stable DNS name following:

~~~text
<pod-name>.<headless-service>.<namespace>.svc.<cluster-domain>
redis-0.redis-headless.redis-demo.svc.cluster.local
~~~

Key fields must match: `StatefulSet.spec.serviceName`, headless Service name, and Pod labels matching `Service.spec.selector`.

Normally, Pod/endpoint DNS records depend on Ready state. During bootstrap, a circular dependency can arise: Redis cannot find peers so it stays unready, while DNS hides peers because they are unready. Setting `publishNotReadyAddresses: true` on the headless Service makes DNS publish Pods even before Ready. Use this solely for peer discovery; it is **not confirmation that the Pod is ready for application traffic**.

### 4.2. ClusterIP Service Serves as an Entry Point, Not a Proxy for All Hash Slots

A `redis-seed` ClusterIP Service can select all Redis Pods and route initial connections to a Ready Pod. This works well as a **seed endpoint** for Redis Cluster-aware clients. Once connected:

1. The client fetches the hash slot map via Redis protocol (e.g., `CLUSTER SLOTS` or `CLUSTER SHARDS`).
2. The client talks directly to the node holding a key's slot.
3. If topology changes, Redis returns `MOVED` or `ASK`; the Cluster client updates its routing table.

Therefore, **never use a standard load-balancing ClusterIP Service as a single endpoint for Cluster-unaware clients**. A `GET` sent to a random Pod may be redirected elsewhere. Clients must be able to reach the endpoints Redis advertises; `*.svc.cluster.local` hostnames resolve only within compatible network/DNS scopes.

### 4.3. Kubernetes DNS Does Not Replace Redis Cluster Gossip

~~~mermaid
flowchart TD
    C["App using Redis Cluster client"] -->|"1. Initial connection"| S["Service redis-seed (ClusterIP)"]
    S --> P0["redis-0"]
    S --> P1["redis-1"]
    S --> P2["redis-2 ... redis-5"]
    C -.->|"2. CLUSTER SHARDS / MOVED / ASK"| N["Redis endpoints by hash slot"]
    N --> P0
    N --> P1
    N --> P2
    D["Headless DNS redis-headless"] -.->|"Stable name -> current IP"| P0
    D -.-> P1
    D -.-> P2
    P0 <-->|"Cluster bus TCP 16379"| P1
    P1 <-->|"Cluster bus TCP 16379"| P2
~~~

Both discovery layers have distinct jobs:

- **Kubernetes DNS:** resolves Pod or Service names to current network addresses.
- **Redis Cluster:** decides which node owns which slots, who is master/replica, detects failures, and coordinates failover over the cluster bus.

With standard Redis port `6379`, the cluster bus defaults to `16379` (service port + 10,000; the sample config below sets this explicitly). Redis Pods must reach one another on **both ports**. Opening only port 6379 can let `PING` succeed while preventing the cluster from converging.

## 5. Deploying a Sample Redis Cluster via StatefulSet

The example below assumes a Kubernetes cluster with working DNS, a default StorageClass, sufficient resources, and at least a few worker nodes. Three masters and three replicas only meet fault-tolerance goals when Pod placement, Redis roles, and failure domains are carefully designed and verified.

### 5.1. Prepare Namespace and Secret

The example uses a shared password for client and replication auth stored in a Kubernetes Secret. Run these commands on an admin machine with `kubectl` and `openssl`; the password file is strictly temporary:

~~~bash
kubectl create namespace redis-demo
umask 077
openssl rand -hex 32 | tr -d '\n' > redis.password
kubectl -n redis-demo create secret generic redis-auth \
  --from-file=password=redis.password
rm redis.password
~~~

Hexadecimal passwords simplify generating Redis config in the example without special-character escaping. Kubernetes Secrets are base64-encoded in manifests, and **base64 is not encryption**; in production, enable encryption at rest for Secrets, restrict RBAC, and consider a secret manager. Never commit passwords or put real credentials in docs.

### 5.2. ConfigMap, Two Services, and StatefulSet Manifests

Save the following manifest as `redis-cluster.yaml` to test. CPU, RAM, volume sizes, and eviction settings are illustrative; size them according to your dataset, persistence, and write rate.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: redis-config
  namespace: redis-demo
data:
  redis.conf: |
    bind 0.0.0.0
    protected-mode yes
    port 6379
    dir /data
    appendonly yes
    appendfsync everysec
    maxmemory 256mb
    maxmemory-policy noeviction
    cluster-enabled yes
    cluster-config-file /data/nodes.conf
    cluster-node-timeout 5000
    cluster-port 16379
    include /run/redis-auth/redis.conf
---
apiVersion: v1
kind: Service
metadata:
  name: redis-headless
  namespace: redis-demo
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: redis-cluster
  ports:
    - name: redis
      port: 6379
      targetPort: redis
    - name: cluster-bus
      port: 16379
      targetPort: cluster-bus
---
apiVersion: v1
kind: Service
metadata:
  name: redis-seed
  namespace: redis-demo
spec:
  type: ClusterIP
  selector:
    app: redis-cluster
  ports:
    - name: redis
      port: 6379
      targetPort: redis
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis
  namespace: redis-demo
spec:
  serviceName: redis-headless
  replicas: 6
  podManagementPolicy: Parallel
  selector:
    matchLabels:
      app: redis-cluster
  template:
    metadata:
      labels:
        app: redis-cluster
    spec:
      terminationGracePeriodSeconds: 60
      securityContext:
        runAsNonRoot: true
        runAsUser: 999
        runAsGroup: 999
        fsGroup: 999
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: redis-cluster
      containers:
        - name: redis
          image: redis:7.4
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-ec"]
          args:
            - |
              umask 077
              printf 'requirepass %s\nmasterauth %s\n' \
                "$REDISCLI_AUTH" "$REDISCLI_AUTH" \
                > /run/redis-auth/redis.conf
              exec redis-server /etc/redis/redis.conf \
                --cluster-announce-ip "$POD_IP" \
                --cluster-announce-hostname "$POD_NAME.redis-headless.$POD_NAMESPACE.svc.cluster.local" \
                --cluster-preferred-endpoint-type hostname
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
            - name: REDISCLI_AUTH
              valueFrom:
                secretKeyRef:
                  name: redis-auth
                  key: password
          ports:
            - name: redis
              containerPort: 6379
            - name: cluster-bus
              containerPort: 16379
          startupProbe:
            exec:
              command: ["sh", "-ec", 'test "$(redis-cli ping)" = PONG']
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            exec:
              command: ["sh", "-ec", 'test "$(redis-cli ping)" = PONG']
            periodSeconds: 5
          livenessProbe:
            exec:
              command: ["sh", "-ec", 'test "$(redis-cli ping)" = PONG']
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: config
              mountPath: /etc/redis
              readOnly: true
            - name: runtime-auth
              mountPath: /run/redis-auth
            - name: data
              mountPath: /data
      volumes:
        - name: config
          configMap:
            name: redis-config
        - name: runtime-auth
          emptyDir:
            medium: Memory
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 10Gi
~~~

Key design choices explained:

- `serviceName: redis-headless` pairs with the headless Service to generate DNS entries for Pods `redis-0` through `redis-5`.
- `podManagementPolicy: Parallel` starts Pods concurrently in preparation for bootstrap. This does not mean Redis Cluster is auto-initialized.
- `volumeClaimTemplates` creates a dedicated PVC per ordinal; `/data/nodes.conf`, AOF, and data sit on each Pod's separate storage. **Never manually edit `nodes.conf` while Redis runs**.
- `POD_IP` via the Downward API lets Redis advertise its current IP on the cluster bus. `cluster-announce-hostname` and `cluster-preferred-endpoint-type hostname` (Redis 7+) prefer advertising Pod DNS names to Cluster clients. Clients still need reachability to the advertised address and port.
- `REDISCLI_AUTH` comes from the Secret; on startup, the container writes an auth config file into an in-memory `emptyDir` with restricted permissions. Redis's startup arguments never expose the password in process args.
- `maxmemory-policy noeviction` makes Redis reject memory-allocating writes when full rather than dropping keys; suitable for examples retaining state. For caches, select an eviction policy and hit-ratio target suited to real needs.
- `topologySpreadConstraints` tries to spread Pods across nodes; `ScheduleAnyway` **does not guarantee** separating masters and replicas across distinct nodes/zones. Verify Redis roles post-bootstrap and enforce stricter scheduling rules when HA is required.

Probes execute an authenticated `PING` to check process responsiveness. **`PING` returning `PONG` does not confirm the cluster holds all 16,384 slots or is serving data successfully.** If you want readiness tied to `cluster_state:ok`, design bootstrap carefully to avoid deadlocks where unready Pods cannot discover peers and the cluster never forms. In this template, applications connect only after initialization and cluster checks finish.

### 5.3. Apply and Inspect Pods, PVCs, and DNS

~~~bash
kubectl apply -f redis-cluster.yaml

kubectl -n redis-demo rollout status statefulset/redis
kubectl -n redis-demo get pods -l app=redis-cluster -o wide
kubectl -n redis-demo get pvc
kubectl -n redis-demo get svc redis-headless redis-seed
kubectl -n redis-demo get endpointslice \
  -l kubernetes.io/service-name=redis-headless
~~~

At this stage, Pods are running Redis in cluster mode yet **have not been joined into a slotted cluster**. Data commands may return `CLUSTERDOWN`; that is expected pre-bootstrap state, not necessarily a config bug.

Test internal DNS resolution using a utility Pod:

~~~bash
kubectl -n redis-demo run dns-check --rm -it \
  --restart=Never --image=busybox:1.36 -- \
  nslookup redis-0.redis-headless.redis-demo.svc.cluster.local
~~~

`nslookup` must resolve `redis-0`'s hostname to its current IP. If your cluster does not use `cluster.local`, adjust the domain suffix accordingly. Beyond DNS, ensure NetworkPolicies/CNI allow Redis Pods to reach each other over TCP 6379 and 16379.

### 5.4. Initialize 3 Masters and 3 Replicas

Run the following **once on a fresh set of Pods with no pre-existing cluster**, after all six Pods are running and can resolve one another via DNS:

~~~bash
kubectl -n redis-demo exec redis-0 -- \
  redis-cli --cluster create \
  redis-0.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-1.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-2.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-3.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-4.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-5.redis-headless.redis-demo.svc.cluster.local:6379 \
  --cluster-replicas 1 --cluster-yes
~~~

Because the command executes inside the Pod where `REDISCLI_AUTH` is set, `redis-cli` authenticates with the Secret's password. `--cluster-replicas 1` requests one replica per master; `redis-cli` chooses exact assignments. Never assume `redis-0`, `redis-1`, and `redis-2` are always masters: inspect actual topology.

**Never re-run `--cluster create` when Pods restart or a cluster already exists.** Node IDs and topology persist in `nodes.conf` on the volume; re-running bootstrap on existing data/cluster state can fail or corrupt recovery. To add nodes, use proper Redis Cluster `add-node`/`reshard` procedures.

### 5.5. Verify Cluster Status, Sharding, and Redirects

~~~bash
kubectl -n redis-demo exec redis-0 -- redis-cli cluster info
kubectl -n redis-demo exec redis-0 -- redis-cli cluster nodes
kubectl -n redis-demo exec redis-0 -- \
  redis-cli --cluster check \
  redis-0.redis-headless.redis-demo.svc.cluster.local:6379

kubectl -n redis-demo exec redis-0 -- \
  redis-cli -c -h redis-seed -p 6379 SET demo:deployment "hello"
kubectl -n redis-demo exec redis-0 -- \
  redis-cli -c -h redis-seed -p 6379 GET demo:deployment
~~~

Expected results:

- `cluster_state:ok`: the cluster is healthy according to Redis's internal checks.
- `cluster_slots_assigned:16384` with zero unassigned slots.
- `CLUSTER NODES` lists six node IDs with matching master/replica relationships; nodes communicate cleanly.
- `SET`/`GET` with `redis-cli -c` succeeds; depending on the slot, the client follows redirects to the slot-owning node.

Connecting **without `-c`** to a Pod not owning the key's slot may return a response like:

~~~text
MOVED 1234 redis-2.redis-headless.redis-demo.svc.cluster.local:6379
~~~

The slot number, node name, and role here are illustrative; actual values depend on the key's hash and Redis's slot assignment. `MOVED` is a normal part of Redis Cluster routing, not an error indicating the Kubernetes Service is broken.

## 6. Failure Cycles and Topology Changes

### 6.1. When a Pod Is Deleted and Recreated

Suppose Kubernetes recreates Pod `redis-2`:

1. Kubernetes tries to reattach PVC `data-redis-2`; the new Pod retains the name `redis-2`.
2. The Pod may get a new IP; DNS updates to the new IP once endpoints and DNS propagate.
3. Redis loads `nodes.conf` and AOF/RDB from `/data` and advertises its configured IP/hostname.
4. Redis Cluster peers must re-establish gossip; applications may receive `MOVED` or encounter transient errors during the transition.
5. Re-check `CLUSTER NODES`, `CLUSTER INFO`, logs, and live connectivity. If peers still cling to an old IP or fail to communicate, repair cluster membership according to live state.

Kubernetes only provides infrastructure to restart and reattach storage. Failover decisions, data sync, and slot ownership announcements belong to Redis.

### 6.2. When a Master Becomes Unreachable

Redis Cluster can elect a replica as master if quorum, connectivity, and failure-detection timeouts allow. A **3-master + 3-replica** layout is standard for surviving single-node faults, yet does not guarantee surviving arbitrary two-node failures, full zone outages, or network partitions. If a master and its replica land on the same worker node, losing that worker wipes out both original and copy.

To raise availability:

- Design node/zone affinity and topology spread so masters and their replicas never share critical failure domains.
- Use an appropriate `PodDisruptionBudget` to limit voluntary maintenance disruptions, remembering PDB does not prevent node failures or manage Redis roles.
- Monitor replication lag, healthy replica counts, quorum, cluster bus, slot status, and failover events.
- Keep independent backups; automatic replication does not replace backups or prevent all forms of data loss.

### 6.3. Scaling the StatefulSet Does Not Automatically Reshard Redis

Running:

~~~bash
kubectl -n redis-demo scale statefulset/redis --replicas=7
~~~

only creates `redis-6` and its PVC. The new node does not automatically acquire hash slots or a replica assignment. You must use Redis Cluster procedures to **add-node**, optionally **reshard** slots or assign the node as a replica; then inspect the cluster and update Pod placement rules.

When scaling down Pods, migrate data/slots and remove the node cleanly from Redis Cluster **before** scaling down. Never delete PVCs as a "cluster cleanup" shortcut: PVCs hold data and node IDs; PVC retention on scale-down/StatefulSet deletion also depends on retention policies and Kubernetes version.

### 6.4. Rolling Updates and Configuration Changes

StatefulSet updates Pods sequentially, yet changing images, passwords, ports, or cluster settings can disrupt quorum or clients. Before a rolling update, confirm the cluster is healthy, eligible replicas exist, and storage works. Updating a ConfigMap does not mean Redis reloads every parameter dynamically; many settings require restarts or dedicated apply procedures.

If rotating passwords in a live Redis Cluster, plan a cluster-wide rotation: updating a Secret does not immediately refresh environment variables inside running Pods. In production, prefer proven operators/charts with clear operational workflows for failover, upgrades, and backup/restore.

## 7. Diagnosing Common Failures

| Symptom | Cause to check | Verification or remediation step |
|---|---|---|
| Pod `Pending`, PVC `Pending` | Missing matching StorageClass, out of storage, quota, or scheduler constraints | `kubectl describe pod`, `kubectl describe pvc`; check provisioner and capacity |
| `nslookup redis-0.redis-headless...` returns NXDOMAIN | Wrong `serviceName`, namespace, selector, cluster domain, or DNS not updated | Check headless Service, Pod labels, EndpointSlice, and CoreDNS; watch DNS negative caching |
| Six Pods Ready yet `CLUSTERDOWN` | Bootstrap not run, incomplete slots, or lost cluster quorum | `redis-cli cluster info` and `redis-cli --cluster check` |
| `PING` works yet cluster fails to converge | TCP 16379 blocked, wrong announced IP, Pod-to-Pod network broken | Check NetworkPolicy/CNI, client and cluster bus ports, `CLUSTER NODES`, logs |
| Client receives `MOVED` yet cannot follow | Client is not Cluster-aware or cannot resolve/reach announced endpoint | Use Redis Cluster client; check advertised hostname/IP and client DNS/routing |
| External clients outside Kubernetes fail after redirect | Redis advertises internal Pod IP or internal DNS unreachable outside cluster | Design Redis Cluster-capable ingress/proxy or externally routable advertised endpoints; a lone ClusterIP does not fix redirects |
| Recreated Pod sees peers still targeting old IP | Node/cluster bus state stale after Pod move | Check `cluster-announce-ip`, DNS, `nodes.conf`, and gossip; run repair procedure if needed |
| Redis `OOMKilled` | Live dataset plus AOF, replication, and fork overhead exceed container limit | Check `kubectl describe pod`, Redis `INFO memory`; adjust `maxmemory` and Pod limits with headroom |
| Data or cluster identity lost after restart | `/data` lacks PVC mount, volume replaced/deleted, or flawed restore | Check `volumeMounts`, ordinal PVCs, AOF/RDB files, and `nodes.conf`; restore from valid backup |

A quick diagnostic sequence:

~~~bash
kubectl -n redis-demo get pods -l app=redis-cluster -o wide
kubectl -n redis-demo get pvc
kubectl -n redis-demo get svc,endpointslice
kubectl -n redis-demo describe pod redis-0
kubectl -n redis-demo logs redis-0
kubectl -n redis-demo exec redis-0 -- redis-cli cluster info
kubectl -n redis-demo exec redis-0 -- redis-cli cluster nodes
~~~

When troubleshooting, always ask in order: **Does DNS resolve correctly → can 6379 and 16379 connect → does Redis authenticate → does Redis Cluster have full slots and quorum → can clients follow redirects?** This sequence separates Kubernetes issues from cluster topology issues and application-side bugs.

## 8. Limitations to Address Before Production

The sample deployment illustrates mechanics, not a complete production configuration:

1. **Network and access security:** Add NetworkPolicies restricting which apps can reach port 6379 and allowing only Redis peers to reach the cluster bus; consider TLS, per-app ACLs, secret managers, RBAC, and image policies. The sample Redis password is a starting point, not a substitute for TLS.
2. **Availability:** Verify actual master/replica placement across worker nodes and availability zones. `ScheduleAnyway` spread expresses a preference, not a guarantee against specific node failures.
3. **Persistence:** AOF `appendfsync everysec` trades off throughput against potential small data loss during abrupt failures. Add RDB, storage snapshots, off-cluster backups, and RPO/RTO restore drills as needed.
4. **Capacity:** Redis is memory-intensive; `maxmemory` must reserve space for overhead, replica buffers, persistence/fork, and other work. PVCs also need room for AOF rewrites and long-term growth.
5. **Cluster lifecycle automation:** Kubernetes StatefulSet does not initialize, reshard, repair membership, or orchestrate Redis failover for you. For high HA needs, evaluate a Redis Cluster operator or chart with clear operational procedures and version support.
6. **Clients:** Java applications should use Cluster-capable clients (such as Lettuce or Jedis in cluster mode), configure seed nodes, timeouts, reconnect/topology refresh, and verify `MOVED`/`ASK`. Java clients outside Kubernetes need a connectivity path reaching every advertised Redis node.

## 9. Hands-On Labs and Self-Check Questions

**Lab A — DNS and identity:** Inspect the IP, DNS, and PVC name of `redis-1`. In a lab environment, delete that Pod and observe how the IP changes, how DNS updates, and whether the PVC reattaches. Then check `CLUSTER NODES` and stored data.

**Lab B — Slot routing:** Use `redis-cli -c` to send `SET`/`GET` via `redis-seed`, then try non-cluster `redis-cli` against a node not owning the key's slot. Explain what hostname or IP `MOVED` returns and why the client must connect to that target.

**Lab C — Availability:** Record actual master/replica roles and which Kubernetes node hosts each Pod. Determine whether losing one worker node takes down both a master and its replica simultaneously. Never run destructive fault tests on systems holding critical data.

**Self-check questions:**

1. Why can Redis peers still hit stale-IP errors even though StatefulSet gives Pods fixed names?
2. Why do a headless Service and a ClusterIP Service serve two distinct purposes in Redis Cluster?
3. Why is `publishNotReadyAddresses: true` helpful during bootstrap yet unsafe as proof Pods can serve app traffic?
4. After scaling `StatefulSet.spec.replicas` from 6 to 7, what Redis Cluster steps are needed to utilize the new node?
5. Why is `PING = PONG` insufficient to verify the cluster can read/write every key?

## 10. Official Reference Documentation

- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis — Redis Cluster tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)

The key takeaway is clear division of responsibility: **StatefulSet maintains identity and volumes, headless Service provides Pod discovery, ClusterIP Service can serve as seed, while Redis Cluster governs membership, roles, and hash-slot routing.**

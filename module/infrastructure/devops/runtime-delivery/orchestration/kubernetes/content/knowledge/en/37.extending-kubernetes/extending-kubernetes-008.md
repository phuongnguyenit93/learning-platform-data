# RBAC, Leader Election, and Managing Multi-Replica Controllers

## 1. Why Must Scaling a Controller Consider Both Permissions and Availability Together?

Kubernetes operates on the **desired state** principle: a controller observes objects via the API server, compares against actual state, and enacts changes needed to drive the system toward desired state. When building a custom controller/operator, you are adding a component empowered to modify cluster resources. Two questions immediately arise:

1. **What is the controller permitted to do, and on which resources?** Overly broad permissions expand blast radius during bugs or compromises; overly narrow permissions cause the reconcile loop to fail continuously.
2. **When running multiple controller replicas for fault tolerance, which replica performs the work?** Multiple processes simultaneously receiving events and writing to the same objects can cause conflicts, redundant updates, or duplicated off-Kubernetes side effects.

This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, covering Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and how to deploy, monitor, and troubleshoot desired-state workloads. Within the **Extending Kubernetes** chapter, it focuses on three interconnected mechanisms: **least-privilege RBAC**, **leader election via Lease**, and **operating multi-replica controllers**.

After completing this lesson, you will be able to:

- Define permission boundaries for a custom controller's ServiceAccount, including reading/writing custom resources, `status`, `finalizers`, and Lease objects.
- Distinguish `Role`/`ClusterRole` and `RoleBinding`/`ClusterRoleBinding`; diagnose `Forbidden` errors caused by scope or API verbs.
- Explain leader election and failover mechanics, Lease limitations, and why Leases do not guarantee `exactly once` execution.
- Deploy multiple controller replicas with a single active leader, avoiding confusion between **Pod Ready** and **holding leadership**.
- Build idempotent reconciles, monitor leader election, and safely test failovers in staging.
- Know when to increase `MaxConcurrentReconciles`, when sharding is needed, and why increasing `replicas` does not always increase throughput.

## 2. The Big Picture: Control Loop, Permissions, and Standby Replicas

A controller typically registers watches/informers for the resource types it manages, pushes object keys into a workqueue, and runs `Reconcile` logic. It executes Kubernetes API requests under the identity of the **ServiceAccount** bound to the controller Pod.

~~~mermaid
flowchart TD
    API["Kubernetes API Server"]
    SA["ServiceAccount + RBAC"]
    L["Lease coordination.k8s.io"]
    A["Controller Pod A"]
    B["Controller Pod B"]
    C["Controller Pod C"]
    Q["Reconcile queue"]
    OBJ["Custom Resource Widget and child resources"]
    SA --> A
    SA --> B
    SA --> C
    A <--> L
    B <--> L
    C <--> L
    API <--> A
    API <--> B
    API <--> C
    A -->|"If holding leadership"| Q
    B -->|"If holding leadership"| Q
    C -->|"If holding leadership"| Q
    Q --> OBJ
    OBJ <--> API
~~~

The diagram illustrates a common controller manager leader election mode: all Pods can run and talk to the API server, yet only **one instance holding a given Lease lock** runs the leader-gated reconcile group. Remaining replicas stay ready to take over if the leader stops renewing. This is an **active–standby** model for a group of work, not the mandatory default for every controller.

**Key point:** Leader election only coordinates processes **competing for the same election lock**. It does not replace RBAC, does not grant API permissions, does not make external actions atomic, and does not force a misconfigured controller to obey election outcomes.

### Four Easily Confused Concepts

| Concept | Function | Not Synonymous With |
| --- | --- | --- |
| Deployment `replicas` | Maintains desired Pod count and supports rescheduling/rolling updates | Number of controllers actively reconciling simultaneously |
| Leader election | Selects one process holding leadership on a lock for a lease window | Distributed transactions or exactly-once |
| `MaxConcurrentReconciles` | Allows one process to handle multiple object keys in parallel | Number of Pods or leaders |
| Horizontal sharding | Partitions objects into independent processing domains | Adding more replicas to the same single lock |

If leader election is enabled across three replicas sharing **the same namespace and lock name**, normally one replica reconciles and two wait. To scale processing capacity, measure backlog/reconcile duration first, then choose between concurrency, sharding, or another architecture.

## 3. RBAC: Designing Permissions from Controller Behavior

Kubernetes RBAC evaluates every request by **identity**, **resource/subresource**, **verb**, and **scope**. Controller Pods can use ServiceAccount tokens mounted via projected volumes to authenticate with the API server; RBAC determines which APIs that token may call.

- `ServiceAccount`: process identity inside a namespace.
- `Role`: permission rules within **one namespace**.
- `ClusterRole`: rule set applicable to cluster-level resources; can also be bound inside a single namespace to grant access to namespaced resources.
- `RoleBinding`: binds a Role or ClusterRole **within the RoleBinding's namespace**.
- `ClusterRoleBinding`: binds a ClusterRole **cluster-wide** for the resources covered by those rules.

Do not confuse **where a ServiceAccount lives** with **the scope of resources it accesses**. A ServiceAccount in namespace `demo-ops` can be granted permissions in another namespace via a RoleBinding in that namespace; if it needs to watch custom resources across all namespaces, consider a ClusterRole/ClusterRoleBinding appropriately. Cluster-wide permissions should be granted only when genuinely needed.

### Deriving Permissions from Reconcile Logic

Suppose a controller manages `Widget` resources in API group `example.com`. Here `Widget` is a **namespaced custom resource with a pre-installed CRD**, the controller watches only namespace `demo-ops`, and reconcile performs:

| Controller Behavior | API Resource | Verbs to Consider |
| --- | --- | --- |
| List/watch and read Widgets | `widgets` in `example.com` | `get`, `list`, `watch` |
| Add/remove finalizers in metadata | `widgets` and, if exposed, `widgets/finalizers` | `get`, `patch`/`update` per write method; `update` on finalizers subresource if used |
| Write observed status | `widgets/status` | `get` when needed, `patch` or `update` |
| Create/update child objects | Deployment/ConfigMap/Service, etc. | Only the exact verbs used per resource type |
| Record Events for operations | `events` | Usually `create`, `patch`; depends on event recorder |
| Hold leadership | `leases` in `coordination.k8s.io` | `get`, `create`, `update`, and others depending on leader election client |

**Never blindly grant `secrets`, `nodes`, `*`, or `cluster-admin`** just to make a controller run smoothly. If a controller must read specific Secrets, justify why, scope narrowly, and never log Secret contents.

The distinction between `widgets` and `widgets/status` is vital: when a CRD enables the `status` subresource, updating `status` goes through a dedicated subresource with separate permissions. Conversely, updating finalizers usually modifies `metadata` on the main resource; whether a `finalizers` subresource applies depends on the resource type and client.

## 4. Minimal RBAC Example for a Namespaced Controller

These manifests illustrate a controller handling `Widget` only in `demo-ops`, placing its Lease in the same namespace. **Namespace `demo-ops` and CRD `widgets.example.com` must exist beforehand.** Some permissions like `events` are optional; omit them from the Role if the controller does not emit Events.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: widgets-controller
  namespace: demo-ops
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widgets-controller
  namespace: demo-ops
rules:
  - apiGroups: ["example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: ["example.com"]
    resources: ["widgets/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["example.com"]
    resources: ["widgets/finalizers"]
    verbs: ["update"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["events"]
    verbs: ["create", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: widgets-controller
  namespace: demo-ops
subjects:
  - kind: ServiceAccount
    name: widgets-controller
    namespace: demo-ops
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: widgets-controller
~~~

Save as `controller-rbac.yaml` in your lab environment. The `widgets` rules only function once the corresponding CRD is defined; do not treat this manifest as a CRD installer. If the controller also creates Deployments or Services per Widget, add **exact resource and verb permissions** after inspecting which API methods the reconciler invokes. Never pre-grant a broad ClusterRole just to avoid `Forbidden` errors later.

### Lease Permissions and Workload Permissions Are Separate Concerns

Permissions on `leases` let the controller compete for leadership; permissions on `widgets` let the controller perform its domain work. A controller can win leadership yet continuously fail reconcile with `Forbidden` if it cannot read Widgets. Conversely, it can read Widgets fine yet never win leadership if it cannot create/update Leases.

A combined Role keeps the example concise, but in production you can split Rules or Role/RoleBindings between **election permissions** and **workload permissions** for cleaner auditing. If the controller places its Lease in a separate namespace, bind appropriate permissions **in the Lease's namespace**.

### Restricting `resourceNames`

You might consider locking `get`/`update`/`patch` on Leases to a specific lock name via `resourceNames`. However, **create** on a Lease cannot be restricted identically via `resourceNames` because the object does not exist prior to creation. Under tight permission designs, investigate pre-creating the Lease and admission policies, and verify that the leader election client works with the granted rules. Never add `resourceNames` on guesswork and assume election still works.

## 5. Verifying RBAC Under the Actual Identity

After applying RBAC in an authorized **staging** environment, verify permissions via the Kubernetes API. `kubectl auth can-i --as` impersonates the ServiceAccount identity; the operator running it needs **impersonate** permissions. Without them, a denial may reflect missing impersonation rights rather than the ServiceAccount's actual permissions.

~~~bash
kubectl apply -f controller-rbac.yaml

# --as commands work only when the admin account is permitted to impersonate.
kubectl auth can-i get widgets.example.com \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

kubectl auth can-i patch widgets/status \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

kubectl auth can-i create leases.coordination.k8s.io \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

kubectl auth can-i update leases.coordination.k8s.io \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

# Example unintended permission: verify this returns "no" if no other binding grants it.
kubectl auth can-i list secrets \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops
~~~

Note that `--as` overrides only the user identity; groups associated with a ServiceAccount in simulated requests may also need `--as-group` if RBAC rules depend on groups. A more realistic verification is running `SelfSubjectAccessReview` from inside a process executing under that exact ServiceAccount. When troubleshooting, read `Forbidden` messages to identify the denied **verb**, **resource**, **API group**, and **namespace**, then add the minimum required permission.

**Permission auditing workflow:** (1) inspect client code and watch scopes, (2) inventory expected API requests, (3) define Role/ClusterRole, (4) verify granted rules, (5) run real reconciles in staging, (6) compare against audit logs and prune excess permissions. Cluster-wide read/watch permissions deserve dedicated scrutiny in multi-tenant environments.

## 6. How Does Leader Election with Leases Work?

Kubernetes provides the `Lease` API in `coordination.k8s.io/v1`. Controllers typically use `client-go`'s leader election library or built-in `controller-runtime` support. Processes contend for **one Lease** identified by **namespace + name**.

High-level flow:

1. Each instance has a unique identity (usually combining Pod/hostname plus a library-generated suffix).
2. Candidates read the Lease. If absent, one candidate can create it; if existing leadership has expired per library rules, candidates can contend to update it.
3. One instance acquires the Lease, becomes leader, and starts the leader-protected tasks.
4. The leader periodically renews the Lease through the API server; other candidates observe and contend if the leader stops renewing.
5. When the leader stops or fails to renew within the allowed deadline, another instance can take over; reconciliation on the new leader must handle unfinished tasks safely.

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant B as Pod B
    participant API as API server / Lease
    A->>API: Create or acquire Lease
    API-->>A: Success
    A->>API: Renew Lease periodically
    B->>API: Read Lease, see leader A
    Note over B: Wait / keep polling election
    Note over A: Stopped or unable to renew
    B->>API: Acquire Lease when eligible
    API-->>B: Success
    B->>B: Start leader-gated reconciliation
~~~

Key fields of a Lease object:

| Field | Operational Meaning |
| --- | --- |
| `metadata.namespace` + `metadata.name` | Forms the election key; every replica in **the same group** must use this exact pair |
| `spec.holderIdentity` | Identity of the instance currently recorded as holder |
| `spec.leaseDurationSeconds` | Interval before another candidate considers the Lease expired, per client algorithm |
| `spec.acquireTime` | Timestamp when the current leader acquired leadership |
| `spec.renewTime` | Timestamp of the most recent Lease renewal |
| `spec.leaseTransitions` | Counter of leadership handoffs, useful as an investigative signal |

Read-only inspection examples:

~~~bash
kubectl -n demo-ops get leases.coordination.k8s.io
kubectl -n demo-ops get lease widgets-controller.example.com -o yaml
kubectl -n demo-ops get lease widgets-controller.example.com -w
~~~

The last command watches changes and stops with `Ctrl+C`. The Lease name matches `LeaderElectionID` in the next section's example; in other systems use the actual configured lock name.

### Leader Election Does Not Guarantee Absolute Correctness

**A Lease is not a strict fencing mechanism for off-cluster side effects.** During network disconnects or high latency, a former leader might keep executing work briefly before realizing it lost leadership, while the new leader has already started. Long operations, external API calls, or irreversible effects can overlap.

To operate safely:

- Reconcile must be **idempotent**: re-running for the same desired state creates no unwanted side effects.
- For Kubernetes object updates, use `resourceVersion`/optimistic concurrency or server-side apply as appropriate to handle racing writes.
- For external systems (such as issuing payments, creating accounts, sending messages), use **idempotency keys**, unique constraints, deduplication, or **fencing tokens/epochs** enforced by the target system where possible.
- Every reconcile pass must tolerate state having changed since it was read; always handle conflicts, retries, and restarts.
- Never split two independent loops acting on the same resources where only one participates in election.

Distinguish **at-least-once reconciliation** from **exactly-once business effects**: Kubernetes controllers regularly retry, so domain side effects require independent protection.

## 7. Enabling Leader Election in controller-runtime

This example uses `controller-runtime`, common when building Go Operators. The snippet illustrates manager configuration only; it assumes the project has registered `Widget` in `scheme` and implemented `WidgetReconciler`. Field names and cache configuration must be verified against **the project's exact controller-runtime version** before compiling.

~~~go
// Excerpt configuring the manager in main.go.
// Required imports:
//   ctrl "sigs.k8s.io/controller-runtime"
//   "sigs.k8s.io/controller-runtime/pkg/cache"
//   "sigs.k8s.io/controller-runtime/pkg/healthz"

mgr, err := ctrl.NewManager(ctrl.GetConfigOrDie(), ctrl.Options{
    Scheme: scheme, // Controller API types already registered.

    // All replicas of the same controller share one lock.
    LeaderElection:          true,
    LeaderElectionID:        "widgets-controller.example.com",
    LeaderElectionNamespace: "demo-ops",

    // Restrict cache/watch to the exact authorized namespace.
    Cache: cache.Options{
        DefaultNamespaces: map[string]cache.Config{
            "demo-ops": {},
        },
    },

    HealthProbeBindAddress: ":8081",
})
if err != nil {
    panic(err)
}

// In a real program: register WidgetReconciler via SetupWithManager(mgr).
// Health/readiness reflects process health, not necessarily "is currently leader".
if err := mgr.AddHealthzCheck("healthz", healthz.Ping); err != nil {
    panic(err)
}
if err := mgr.AddReadyzCheck("readyz", healthz.Ping); err != nil {
    panic(err)
}
if err := mgr.Start(ctrl.SetupSignalHandler()); err != nil {
    panic(err)
}
~~~

Explanation of key options:

- `LeaderElection: true` tells the manager to use leader election.
- `LeaderElectionID` sets the lock name; **all replicas of the same controller must use the same ID**, while two independent controllers generally need distinct IDs to avoid blocking each other.
- `LeaderElectionNamespace` picks where the Lease lives. The ServiceAccount must hold permissions in that namespace.
- `Cache.DefaultNamespaces` scopes the cache's watches; it must align with RBAC. Removing namespace restrictions while keeping a namespaced Role causes `Forbidden` errors when the manager tries to list/watch cluster-wide.
- `AddReadyzCheck` with `healthz.Ping` only verifies the handler responds. If a product needs to distinguish "Pod alive", "cache synced", and "holding leadership", design separate probes/metrics—avoid tying liveness to leadership or standby Pods will restart endlessly.

This snippet omits the reconciler definition, Scheme registration, and complete imports, so it is not a standalone `main.go`. In real projects, check runnable setup logic: some background tasks may be configured **without requiring leader election**, causing them to run on every replica. Always verify which tasks are lock-protected and which run on all processes.

### Leader Election Timing Thresholds

Leader election clients typically have three conceptual parameters:

- **LeaseDuration:** how long a holder is considered valid if candidates observe no renewal.
- **RenewDeadline:** how long a leader attempts renewal before voluntarily stepping down.
- **RetryPeriod:** frequency of election checks/renewals.

These thresholds must maintain sensible relationships (usually `LeaseDuration > RenewDeadline > RetryPeriod`) and suit API server latency, network jitter, timeouts, process pauses, and failover tolerance. Never copy numbers blindly from another environment without testing. Too short causes leader flapping; too long delays failover when a Pod dies. Controller-runtime/client-go defaults vary by version; consult the matching API docs.

## 8. Running Multiple Replicas via Deployment

Example three-Pod controller Deployment using **one ServiceAccount** and the leader election setup from section 7. Image `registry.example.com/widgets-controller:v1.0.0` is illustrative; build and publish a real image before deploying. The project must serve HTTP health endpoints on port 8081.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: widgets-controller
  namespace: demo-ops
spec:
  replicas: 3
  selector:
    matchLabels:
      app: widgets-controller
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: widgets-controller
    spec:
      serviceAccountName: widgets-controller
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: widgets-controller
      containers:
        - name: manager
          image: registry.example.com/widgets-controller:v1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: health
              containerPort: 8081
          livenessProbe:
            httpGet:
              path: /healthz
              port: health
            initialDelaySeconds: 5
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /readyz
              port: health
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: widgets-controller
  namespace: demo-ops
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: widgets-controller
~~~

**Requirements for this example to work:** the image must run as a non-root user and must not write required files to the root filesystem; mount suitable volumes if cache/temp files are needed. Probes, resource settings, PDB, scheduling, and grace periods must be validated against the controller's real behavior. A PDB helps govern **voluntary disruptions** via the Eviction API, not node crashes, nor does it guarantee leadership never moves. If the cluster has only one node or tight capacity, three Pods may still land on the same node or remain Pending; verify actual Pod placement.

### Why Can a Standby Pod Be Ready?

If the readiness probe only confirms the process booted and is ready to take over, standby Pods report Ready even while not running reconciles. That is not necessarily a bug. However:

- Seeing `3/3 Ready` in `kubectl get pods` **does not mean there are three leaders**.
- Having three Ready Pods does not mean three instances are reconciling Widgets concurrently.
- Check the Lease holder and internal logs/metrics to identify the current leader.
- Requiring "must be leader" for readiness makes standbys NotReady, impacting PDBs, rollouts, or HPA; clarify goals before changing probes.

## 9. Testing Leader Election and Failover in Staging

Never test by arbitrarily deleting Pods serving production. Perform tests in staging with operational authorization, a sample Widget object, and visibility into reconcile side effects.

### Step 1: Deploy and Check Status

Once the namespace, CRD, and image are ready, save RBAC/Deployment manifests into corresponding files:

~~~bash
kubectl config current-context
kubectl apply -f controller-rbac.yaml
kubectl apply -f controller-deployment.yaml

kubectl -n demo-ops rollout status deployment/widgets-controller
kubectl -n demo-ops get deployment widgets-controller
kubectl -n demo-ops get pods -l app=widgets-controller -o wide
kubectl -n demo-ops get lease widgets-controller.example.com -o yaml
~~~

If no Lease appears, do not immediately assume the controller failed to start: verify leader election is enabled in the manager, check lock name/namespace, ServiceAccount, permissions, and Pod logs.

### Step 2: Identify the Leader and Verify Reconciliation

~~~bash
kubectl -n demo-ops get lease widgets-controller.example.com \
  -o jsonpath='{.spec.holderIdentity}{"\n"}'

kubectl -n demo-ops logs deployment/widgets-controller \
  --all-pods=true --prefix=true --since=10m
~~~

Depending on your `kubectl` version, `--all-pods` on `kubectl logs deployment/...` may not be supported. In that case, list Pods with `kubectl get pods` and read logs per Pod, or use centralized logging. Logs should distinguish `acquired lease`, `renewed`, `stopped leading`, and reconcile outcomes, though exact wording depends on the library.

Create or update a **sample Widget** matching your lab CRD; since no Widget schema is defined in this lesson, no manifest assumes `spec` fields. Observe Widget status, child resources, and Events to confirm only the leader handles the election-gated work.

### Step 3: Simulate Leader Failure in Staging

1. Record `holderIdentity` and start time.
2. Identify the exact Pod holding leadership (`holderIdentity` may contain more than just the Pod name; cross-check logs/metadata instead of guessing from a substring).
3. With **staging authorization and approval**, delete **only the leader Pod** so Deployment creates a replacement; never delete the Deployment.
4. Watch the Lease, Pods, logs, and time elapsed from the old leader stopping until the new leader completes a reconcile.
5. Trigger a safe Widget change; verify reconciliation resumes without creating duplicate resources/side effects.

Only run the following command after confirming `LEADER_POD_NAME` is the exact intended Pod:

~~~bash
kubectl -n demo-ops delete pod LEADER_POD_NAME

kubectl -n demo-ops get pods -l app=widgets-controller -w
# In another terminal:
kubectl -n demo-ops get lease widgets-controller.example.com -w
~~~

Also monitor API server latency, `Conflict`/`Forbidden` errors, Deployment events, failed reconciles, and business disruption duration. Never treat a single clean failover as proof that duplicate execution is impossible during a network partition.

### Step 4: Evaluate Results

| Check | Expectation |
| --- | --- |
| Permissions | Controller holds only needed permissions; out-of-scope calls denied by RBAC |
| Election | All Pods share one namespace/ID; Lease is created and renewed |
| Steady state | One leader runs election-protected reconciles; standbys remain ready |
| Failover | New leader takes over within target time bounds |
| Correctness | Final Widget/child state accurate; zero duplicate side effects |
| Rollout | Image/config updates cleanly without indefinite lock loss or missed reconciles |
| Observability | Logs/metrics alert on missing leader, leader flapping, and reconcile errors |

## 10. Designing Safe Reconciles Across Multiple Processes

Even a controller with a single active leader normally processes a resource **multiple times**: repeated watches, conflict retries, process restarts, resyncs, or leadership handoffs.

A solid reconcile follows:

1. **Read latest state** by namespace/name key; accept the resource may have been deleted meanwhile.
2. **Compute desired state** from `spec` and business constraints.
3. **Diff before writing**, creating/patching child resources only when an actual difference exists.
4. **Write with conflict control**: handle `409 Conflict`, respect `resourceVersion`/field ownership, and avoid clobbering changes from other controllers.
5. **Write `status` to report observed state**, without treating status as the sole source of truth.
6. **Keep finalizers idempotent**: if resources are already cleaned up or side effects finished, re-running produces no errors.
7. **Bound retries sensibly** and log sufficient context; never hammer external services endlessly due to API timeouts.

Pseudocode example:

~~~text
reconcile(key):
    obj = get_widget(key)
    if obj_not_found:
        return success

    desired_children = derive_from_spec(obj)
    for child in desired_children:
        existing = get_child(child.key)
        if different(existing, child):
            apply_with_conflict_handling(child)

    if requires_external_action(obj):
        action_key = stable_key(obj.uid, obj.generation, action_type)
        execute_idempotently(action_key)

    update_status_if_changed(obj, observed_state)
    return success_or_retryable_error
~~~

`stable_key` must match domain semantics; simply concatenating UID and generation does not solve every case. If an external system lacks deduplication/fencing, use a transaction/outbox pattern or verify results before retrying. Against the API server, `retry-on-conflict` must **re-read the object** before computing a new patch rather than resending the stale payload.

### Leader Election Does Not Replace Internal Concurrency Safety

One leader process can run `MaxConcurrentReconciles > 1`, reconciling multiple Widgets concurrently. If distinct Widgets modify a shared resource, dedicated concurrency controls are needed. If controllers of different types act on the same object, establish explicit **ownership** or field-management rules to avoid overwriting each other endlessly.

Setting `MaxConcurrentReconciles: 1` only caps parallelism inside one controller instance; it still does not provide exactly-once guarantees across restarts, failovers, or external calls.

## 11. Increasing Availability Without Corrupting State

### A. Replicas and Fault Distribution

- At least two replicas if takeover is needed when one process/Pod fails; three replicas help withstand rolling updates or a node loss within capacity bounds.
- Spread Pods across nodes/zones via `topologySpreadConstraints` or pod anti-affinity; check actual Pod placement rather than assuming from manifests.
- Configure requests/limits to prevent OOMKilled, CPU throttling, or prolonged Pending states.
- Prepare graceful shutdown and test failover timing under termination signals, node loss, and slow API servers.
- PDBs and rollingUpdate protect against certain **planned disruptions**, yet cannot prevent every cause of downtime.

### B. Throughput: Adding Replicas Does Not Automatically Speed Up Processing

In a **one-lock, one-leader** model, scaling a Deployment from 2 to 10 replicas still leaves only one process reconciling. To scale throughput:

| Option | When Appropriate | Risks/Limitations |
| --- | --- | --- |
| Increase `MaxConcurrentReconciles` | Many independent objects; bottleneck is reconcile runtime | API server contention, rate limits, conflicts on shared resources |
| Optimize watch/cache/filters | Many irrelevant events, overly broad list/watch | Misconfigured predicates can drop necessary updates |
| Shard by namespace/label/hash | Independent object groups partition cleanly | Must ensure each object maps to exactly one shard with clean handoff |
| One lock/leader per shard | Want independent HA per processing shard | Must configure separate lock IDs/namespaces per shard |
| Idempotent active-active | Controller built for multiple concurrent writers and safe conflicts | Unsuitable for external side effects lacking deduplication |

Never randomize the lock name per Pod to "get multiple leaders": each Pod forms its own election group and risks every Pod reconciling every object. When sharding, **data partitioning must align with leader election partitioning**.

### C. Multi-Cluster and Multi-Tenant Considerations

A Lease exists inside **one cluster and namespace**. It does not coordinate controllers operating across different Kubernetes clusters. Multi-cluster control planes must explicitly designate which cluster holds locks, leadership boundaries, and protections for external state; never assume a Lease in cluster A constrains an independent process in cluster B.

For multi-tenant clusters, namespace-scoped controllers/Roles shrink blast radius. If a controller watches cluster-wide, assess tenant metadata visibility, Secret-bearing resources, and policy enforcement. Be especially careful with `escalate`, `bind`, `impersonate`, `secrets`, `pods/exec`, and CRD controllers authorized to spawn privileged workloads.

## 12. Monitoring, Alerting, and Troubleshooting

A multi-replica controller requires monitoring along **two separate dimensions**: whether Pods are running, and whether a functional controller is actively reconciling.

Signals to collect:

| Signal | What to Evaluate |
| --- | --- |
| Desired/Ready/Available replicas | Are standby processes and rescheduling capacity sufficient? |
| Lease holder, renewal time, transition count | Is there a current leader, leader flapping, or unexpected handoffs? |
| Reconcile errors/duration, queue backlog | Are workloads converging to desired state within target thresholds? |
| API `Forbidden`, `Conflict`, throttling, timeouts | Missing permissions, write contention, overload, or API failures? |
| Objects where `ObservedGeneration` lags `generation` | Is the controller accumulating a backlog of user updates? |
| Off-cluster side effects | Duplicate requests, abnormal retries, or missing idempotency keys? |
| Pod/Deployment/Node events | OOMKilled, crash loops, rollouts, node drains, stuck scheduling |

Exact metric names depend on library versions, exposed endpoints, and monitoring stacks; never assume every controller emits leadership metrics. When stable metrics are absent, combine Lease inspection, logs, and reconciliation state. Checking `kubectl get deployment` alone does not prove the controller is fulfilling its function.

### Quick Diagnostic Table

| Symptom | Common Cause | Action |
| --- | --- | --- |
| `leases.coordination.k8s.io is forbidden` | Missing Role/RoleBinding in the Lease namespace | Check ServiceAccount, election namespace, and `get/create/update` verbs |
| `widgets.example.com is forbidden` | Cache/watch scope wider than Role or missing CRD permission | Align cache, namespace, resource, verbs; grant exact permissions |
| `widgets/status is forbidden` | Missing `status` subresource permissions | Add explicit rule for `widgets/status` with required verbs |
| Multiple Pods log "leader" | Different lock namespace/IDs per Pod, election disabled, or runnable outside election | Compare lock configs, holder, startup mode, and runnables |
| No leader despite Ready Pods | Wrong Lease permissions, API timeouts, invalid lock ID, startup error | Inspect logs, Lease, Events, API connectivity, and RBAC |
| Leadership changes repeatedly | Pod restarts/OOM, network latency, overloaded API, overly tight deadlines | Investigate restart causes, metrics, timing thresholds, and latency |
| Duplicate resources after failover | Non-idempotent reconcile or external action | Add deduplication, unique keys, conflict/fencing |
| Scaling replicas does not raise throughput | Single lock permits only one active leader | Measure queue and consider concurrency or sharding |
| Standbys killed repeatedly by liveness | Probe requires Pod to be leader | Separate process health from leadership; fix probes |
| CRD update breaks controller | Incompatible scheme/CRD version cache or RBAC | Verify scheme registration, CRD versions, rollout order, and permissions |

### Incident Inspection Commands

~~~bash
kubectl -n demo-ops get deployment widgets-controller -o wide
kubectl -n demo-ops get pods -l app=widgets-controller -o wide
kubectl -n demo-ops describe deployment widgets-controller
kubectl -n demo-ops get events --sort-by=.lastTimestamp
kubectl -n demo-ops get lease widgets-controller.example.com -o yaml

# Inspect a specific failing Pod, replacing POD_NAME with actual name.
kubectl -n demo-ops describe pod POD_NAME
kubectl -n demo-ops logs POD_NAME --previous
~~~

`kubectl logs --previous` has output only if a prior container instance left logs; `previous terminated container not found` does not by itself point to a leader election bug. Confirm context, namespace, labels, and lock name before drawing conclusions.

## 13. Hands-On Lab: Three Replicas, One Leader, Scoped Permissions

Execute in a staging cluster or authorized learning environment. The environment must have a valid `Widget` CRD and a controller image supporting leader election.

1. **Review design:** identify every API the reconciler calls; separate permissions for Widget, status, finalizers, Events, Lease, and child resources. Never pre-grant `cluster-admin`.
2. **Apply RBAC:** apply `controller-rbac.yaml` and use `kubectl auth can-i`/SelfSubjectAccessReview to verify expected allowed and denied permissions.
3. **Configure manager:** shared `LeaderElectionID` and namespace, cache scoped to `demo-ops`; register reconciler, health checks, and shutdown handlers.
4. **Deploy three replicas:** apply `controller-deployment.yaml`; inspect rollout, Pods, node placement, and Lease.
5. **Verify steady state:** modify a sample Widget; verify child resources/status converge to desired state and only one leader processes election-gated work.
6. **Test failover:** in staging, stop only the current leader and measure takeover time; verify no duplicate domain events occur.
7. **Test permission faults:** in the test environment, temporarily narrow Lease or status permissions and observe `Forbidden` failures; restore the approved Role and confirm reconciliation resumes.
8. **Measure load:** create multiple independent Widgets; measure queue depth and reconcile duration before tuning concurrency/replicas. Explain results rather than assuming more Pods means faster execution.

### Sample Lab Report Template

| Item | Value to Record |
| --- | --- |
| Cluster/context, namespace, UTC time | Lab context |
| Controller image and `controller-runtime` version | Deployed version |
| ServiceAccount/Role/RoleBinding | Evidence of granted permissions |
| Lock namespace/name | Actual election lock |
| Desired/ready replicas, Pod/node mapping | HA and scheduling evidence |
| Holder before/after failover | Leadership transition evidence |
| Failover duration | From leader loss until reconciliation resumes |
| Widget/status outcome | Matches desired state with no unwanted duplicates |
| Warnings, errors, limitations | Issues requiring resolution |
| Verdict | `PASS`, `FAIL`, or `INCONCLUSIVE` with evidence |

**Lab completion** requires demonstrating the permission map, proving leader election works, failing over within target thresholds, and confirming accurate reconciliation after restarts/failovers. Merely seeing three Ready Pods without inspecting the Lease or exercising domain behavior lacks sufficient evidence.

## 14. Self-Check Questions

1. Why does a controller creating Pods in one namespace need both permissions for `pods` and separate permissions to write `leases` when using leader election?
2. Does a `RoleBinding` to a `ClusterRole` in namespace A automatically grant permissions for namespaced resources in namespace B?
3. When a controller watches all namespaces while holding only a `Role` in `demo-ops`, what error tends to appear and should you fix the watch config or RBAC?
4. With three replicas sharing one Lease, how many instances normally run leader-only reconciles? Why might behavior differ if a runnable opts out of election?
5. If an old leader still sends a request to an external service after losing its Lease, can leader election prevent duplicate side effects? What additional mechanisms are needed?
6. How does increasing `MaxConcurrentReconciles` differ from increasing `replicas` in terms of throughput and write contention?
7. Why doesn't a `Ready` Pod prove that Pod is the leader? When does using "isLeader" for readiness probes cause problems?
8. With sharding, why must object partitioning align with leader election locks?

## 15. References

- [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, ClusterRoles, Bindings, and scope rules.
- [Kubernetes: Leases](https://kubernetes.io/docs/concepts/architecture/leases/) — Lease API and coordination use cases.
- [Kubernetes: Operator Pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/) — controller/operator pattern for extending Kubernetes.
- [client-go: leaderelection](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection) — leader election algorithm and critical limitations.
- [controller-runtime: manager](https://pkg.go.dev/sigs.k8s.io/controller-runtime/pkg/manager) — manager options, leader election, and runnables.
- [Kubernetes: Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDB effects and limitations.

**Learning summary:** A controller achieves safety and high availability when granted **exact permissions**, replicas are coordinated by **consistent election locks**, and reconcile logic **tolerates retries, restarts, failovers, and conflicts**. A Lease solves picking a leader; application state correctness must still be designed, observed, and verified independently.

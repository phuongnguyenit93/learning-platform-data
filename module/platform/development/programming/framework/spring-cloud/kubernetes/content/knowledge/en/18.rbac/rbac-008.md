# Write Permissions Required for Leader Election

## Objectives and Scope

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, leader election is a case that requires Kubernetes API write permissions even when the application's primary job may only be reading configuration or emitting refresh notifications. Replicas need a place to store coordination state to decide which replica may execute leader-only work.

After this lesson, you will be able to:

- Determine whether the implementation uses a `Lease` or `ConfigMap` lock before granting permissions.
- Distinguish permissions for reading the lock, initial creation, acquiring the lock, and renewing leadership.
- Write namespace-scoped Roles/RoleBindings with object-name restrictions for compatible operations.
- Choose between runtime self-creation of the lock and pipeline pre-creation of the lock.
- Verify both granted permissions and required denials, as well as test real failover.

The main example has two Configuration Watcher replicas using ServiceAccount `config-watcher` in the `watcher-system` namespace. The two replicas share a single `Lease` named `config-watcher-lock` in a dedicated `watcher-locks` namespace. Business ConfigMaps reside in `shop-apps`.

This lesson designs only the permission portion serving leader election. Permissions to read config sources, discovery, watch Pod status, call HTTP refresh, and access a broker are evaluated separately based on enabled features. Using DiscoveryClient, Spring Cloud LoadBalancer, or reading ConfigMaps does not automatically mean every application needs leader election enabled.

## 1. Why Are Read-Only Permissions Not Enough?

Suppose two replicas A and B both read a record indicating there is no current leader. If they only read without a contention-controlled write step, both could assume they are allowed to run the work.

A Lease-based lock flow typically includes:

1. Read the current record.
2. If the lock object does not exist yet, attempt to create it.
3. If the lock can be claimed, write the holder identity and related state using the API's version control mechanism.
4. While acting as leader, keep writing to renew.
5. When renewal fails under client conditions, stop leader work and let another candidate compete for leadership.

```mermaid
sequenceDiagram
    participant A as Replica A
    participant K as Kubernetes API
    participant B as Replica B
    A->>K: GET Lease by namespace/name
    B->>K: GET same Lease
    Note over A,B: If no lock exists yet, candidates may both try creating
    A->>K: POST create Lease
    K-->>A: Creation succeeds
    B->>K: POST same name
    K-->>B: 409 Conflict because object already exists
    B->>K: Re-read lock state
    A->>K: PUT update to renew
    K-->>A: Update succeeds
    Note over A,B: Losing candidate must not perform leader-only work
```

The diagram illustrates a startup scenario; clients may structure retries and read steps differently. The RBAC takeaway is that write permissions serve **coordination state**, not modifying business configuration or changing Deployments.

Kubernetes represents Leases as resources in the `coordination.k8s.io` API group. Leases are used for coordination needs, including leader election. [Kubernetes: Leases](https://kubernetes.io/docs/concepts/architecture/leases/).

## 2. Lock Down Implementation and Lock Type First

Do not take a Role from a guide for another version and assume every Spring Cloud Kubernetes leader election mechanism uses the same API.

| Case | Lock Object to Identify | Write Permission Implication |
| --- | --- | --- |
| Legacy Fabric8 implementation via `spring-cloud-kubernetes-fabric8-leader` | ConfigMap | Write permissions apply to core resource `configmaps` |
| Native leader election enabled in a supported version | Lease or ConfigMap depending on client/config/cluster capability | Grant permissions for the lock type actually used |
| Configuration Watcher HA in a version with this feature | Check native election and the image's lock type | Lock permissions supplement source-read and discovery permissions |
| Feature not using leader election | No lock for that feature | Do not grant write permissions for an unused capability |

Spring documentation distinguishes the legacy ConfigMap implementation from native leader election, along with properties selecting the lock and namespace. Check the documentation matching your deployed release train/image. [Spring Cloud Kubernetes: Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

Before writing a Role, record a deployment contract:

```text
implementation: native election, using Lease
lock API: coordination.k8s.io/v1
lock namespace: watcher-locks
lock name: config-watcher-lock
runtime identity: system:serviceaccount:watcher-system:config-watcher
bootstrap policy: runtime creates if the lock does not exist yet
write operation: create when missing; update when acquiring/renewing
```

This is an example profile, not default metadata generated by the framework. Cross-check it against dependencies, effective configuration, and API requests of the actual version. In particular, do not grant write permissions to both ConfigMaps and Leases just to avoid checking the implementation.

## 3. Map API Operations to RBAC Verbs

The table below describes a Lease profile read by name and updated via PUT:

| Action | Typical API Request | RBAC Verb | Role in Lifecycle |
| --- | --- | --- | --- |
| Read existing lock | GET Lease object by name | `get` | Identify holder and current state |
| Create lock when absent | POST to namespace's Lease collection | `create` | Initialize lock at bootstrap or recover if lock is lost |
| Acquire/renew existing lock | PUT Lease object by name | `update` | Write contention state and renew |
| Partial edit via PATCH | PATCH Lease object | `patch` | Needed only if the client actually uses the PATCH path |
| List or watch collection | GET collection or watch | `list`, `watch` | Needed only if the implementation issues these requests |
| Delete lock | DELETE Lease object | `delete` | Not part of the read/create/update profile under consideration |

A concrete example is `LeaseLock` in the Kubernetes Java client: reads via `readNamespacedLease`, creates via `createNamespacedLease`, updates via `replaceNamespacedLease`. This is the basis for the three verbs `get`, `create`, `update` in the profile, not a reason to grant `patch` out of habit. [Kubernetes Java client source: LeaseLock](https://github.com/kubernetes-client/java/blob/master/extended/src/main/java/io/kubernetes/client/extended/leaderelection/resourcelock/LeaseLock.java).

Three details must be read accurately:

- `update` and `patch` are two independent permissions. Granting one does not automatically grant the other.
- `watch` is not a lock renewal operation. Renewal writes changes, so `get/list/watch` alone is insufficient.
- Standard Lease data lives in `spec`; do not infer needing permissions on `leases/status` just because leadership status is being updated in a business sense.

The continued existence of a Lease object does not mean the holder still holds a valid lease. Expiration of a lock tenure does not mean Kubernetes deletes the Lease object automatically. Therefore, do not add `delete` just so another candidate can compete after a leader stops renewing.

## 4. Separate Business Read Permissions from Lock Write Permissions

There are three scopes in the example:

```text
watcher-system
  ServiceAccount and Configuration Watcher Pods

watcher-locks
  Lease config-watcher-lock
  Role/RoleBinding serving leader election

shop-apps
  Application ConfigMaps/Secrets and discovery resources
  Read Roles/RoleBindings matching enabled features
```

A Pod's identity does not change just because it reads or writes in another namespace. The RoleBinding must sit where permissions are granted on the target resource; the subject still points to the Pod's actual ServiceAccount.

Expected design:

| Resource Group | Permissions Relevant to This Lesson |
| --- | --- |
| Lock Lease in `watcher-locks` | Read/create/update according to chosen option |
| Other existing Leases in `watcher-locks` | Cannot be updated due to name-restricted rule |
| Business ConfigMaps in `shop-apps` | May need read access for Watcher function; no write access for leader election |
| Business Secrets | No write permission; read permission only when feature truly requires it |
| Deployments, Pods, and RBAC objects | No write permission for leader election |
| System controller locks in other namespaces | Untouched |

Least privilege should be scoped by resource, namespace, and identity; avoid wildcards and broad admin bindings. [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

If a separate lock namespace is not needed, the Lease can be placed in `watcher-system`. In that case, update the namespace synchronously across lock configuration, Role, RoleBinding, and verification checks; do not let them drift out of sync.

## 5. Option A: Runtime Self-Creates the Lease

Assume `watcher-system` and `watcher-locks` are pre-created by the platform team. Runtime does not need permission to create Namespaces.

### 5.1. Dedicated ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: watcher-system
```

The Pod must actually use:

```yaml
spec:
  serviceAccountName: config-watcher
```

The snippet above is an excerpt of the Pod specification, not a complete manifest. The client needs valid credentials to call the API; a Role does not replace tokens, CA, or connection configuration.

### 5.2. Role Restricting Reads/Updates by Name

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-lock-writer
  namespace: watcher-locks
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    resourceNames: ["config-watcher-lock"]
    verbs: ["get", "update"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["create"]
```

Why split into two rules? The read/update path carries an object name so it can be restricted with `resourceNames`; top-level `create` cannot be restricted by name using this mechanism. Do not attach `resourceNames` to a `create` rule and assume it acts as a valid name restriction. [Kubernetes RBAC: Referring to resources](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

Consequence to accept explicitly: the ServiceAccount can create Leases with other names in `watcher-locks`, even though this rule grants no permission to read or update those other Leases. A dedicated namespace narrows the blast radius of `create`; it does not turn `create` into a single-name creation permission.

If security policy strictly allows creating only one exact name, use pre-creation or an appropriate platform-managed admission policy. Do not describe a pure RBAC Role as if it filters `metadata.name` on create requests.

### 5.3. RoleBinding in the Lock's Namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher-lock-writer
  namespace: watcher-locks
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: watcher-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-watcher-lock-writer
```

The Role and RoleBinding both reside in `watcher-locks`; the ServiceAccount resides in `watcher-system`. Specifying the wrong subject namespace or creating the binding only in the Pod's namespace will prevent permissions on the target Lease from taking effect as expected.

### 5.4. Native Election Configuration Matching Permissions

In a version supporting these properties, configure the leader election portion of the profile:

```properties
spring.cloud.kubernetes.leader.election.enabled=true
spring.cloud.kubernetes.leader.election.lock-name=config-watcher-lock
spring.cloud.kubernetes.leader.election.lock-namespace=watcher-locks
spring.cloud.kubernetes.leader.election.use-config-map-as-lock=false
```

The example assumes the cluster and client support Leases and the actual lock path is confirmed to be Lease. Cross-check property names against your version; do not mix `leader.config-map-name` from the legacy implementation with `leader.election.lock-name` from the native implementation.

For Configuration Watcher, separately enable HA mode in a version that supports it:

```properties
spring.cloud.kubernetes.configuration.watcher.ha.enabled=true
```

Watcher documentation notes that HA enables native leader election; enabling native election alone without enabling Watcher HA does not automatically switch Watcher into HA mode. Lease permissions documented for HA include `get`, `create`, and `update`. [Configuration Watcher: High Availability](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#high-availability).

Both replicas must use the same namespace, same lock type, and same lock name to belong to one election group. Independent workgroups need separate lock names; do not reuse lock names across environments just because they share a ServiceAccount.

## 6. Option B: Pipeline Pre-Creates the Lock, Runtime Cannot Create

When `create` permission on Leases must be removed from runtime, the pipeline or administrator creates the lock before running candidates. The runtime Role only allows reading/updating that exact object.

### 6.1. Initialize the Object with a Deployment Identity

Example of a Lease with no leader record yet:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: config-watcher-lock
  namespace: watcher-locks
spec: {}
```

A manifest with an empty `spec` serves as the initial object for clients supporting lock acquisition via update. Kubernetes Java client's `LeaderElector` has a path handling empty lock records with an update operation. You must verify corresponding behavior on your deployed client/version. [Kubernetes Java client source: LeaderElector](https://github.com/kubernetes-client/java/blob/master/extended/src/main/java/io/kubernetes/client/extended/leaderelection/LeaderElector.java).

Initialize only when the object does not exist yet. The pipeline must not repeatedly re-apply `spec: {}` onto an active lock; holder state and renewals must be managed by the election client. Also check cleanup/owner references so the lock does not accidentally vanish when a Pod or release is deleted.

### 6.2. Runtime Role Replacing Option A

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-lock-writer
  namespace: watcher-locks
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    resourceNames: ["config-watcher-lock"]
    verbs: ["get", "update"]
```

Keep the RoleBinding from Option A. This is a **replacement Role**; do not leave another binding active that still grants `create` and assume runtime lost create rights.

Responsibility split:

| Identity | Responsibility |
| --- | --- |
| Pipeline/platform | Ensure namespace, initial lock, and RBAC exist before the app joins election |
| Runtime candidate | Read the lock and write contention/renewal updates to that exact name |
| Recovery workflow | Recreate the lock if lost, or recover per approved design |

Option B trades off automatic self-recovery if the lock is deleted. If the lock does not exist, the client can get `404` on read followed by `403` when trying to create. That is the intended consequence of the policy, not a reason to quietly grant admin rights to runtime.

## 7. If the Implementation Uses ConfigMap

Core ConfigMap uses the empty API group `""`, not `coordination.k8s.io`. A rule for a pre-created ConfigMap profile where the client updates via PUT can be:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["pricing-leader-lock"]
    verbs: ["get", "update"]
```

This is only an illustrative `rules` snippet for the Role in the corresponding lock namespace; it does not replace the Lease Role of the main flow. If the client must self-create the ConfigMap, evaluate `create` and its limitations separately. If the client uses PATCH, verify and grant `patch` on the right object.

In the referenced legacy Fabric8 implementation, the controller reads a ConfigMap by name, creates it when needed, updates with `resourceVersion`, and also checks Pod status. Therefore, lock permissions alone are not necessarily the full set of permissions required for the implementation to work. [Spring Cloud Kubernetes source: Fabric8LeadershipController](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

Points to maintain:

- Use a dedicated ConfigMap for the lock; do not use a ConfigMap holding `application.yaml` or business parameters to store election state.
- If multiple roles store data under different keys in one ConfigMap, `resourceNames` only restricts the object, not individual `data` keys. Those roles still share the same write permission scope.
- Distinguish the lock's namespace from where the client checks Pod readiness. Do not infer you only need Pod read permissions in the lock namespace if Pods actually run in another namespace.
- Additional `list/watch` permissions must come from actual client/informer requests, not from the name "leader election." When restricting `list/watch` via `resourceNames`, requests need a compatible field selector; label selectors do not substitute for this condition.

Thus, choosing Lease or ConfigMap is not just swapping a resource name in YAML; it can come with different implementations, configuration properties, and supporting operations.

## 8. Verify Authorization for the Exact Identity

The commands below use Bash syntax and are meant for an operator authorized to run checks in the lab environment. They check authorization decisions without altering lock data.

### 8.1. Check the ServiceAccount Attached to the Pod

```bash
kubectl -n watcher-system get pod <watcher-pod-name> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Expected output is `config-watcher`. Inspect effective configuration and logs to confirm the lock truly resides at `watcher-locks/config-watcher-lock` and uses a Lease.

### 8.2. Impersonate the Identity with Typical ServiceAccount Groups

```bash
leader_identity=(
  --as=system:serviceaccount:watcher-system:config-watcher
  --as-group=system:serviceaccounts
  --as-group=system:serviceaccounts:watcher-system
  --as-group=system:authenticated
)
```

The runner needs permission to impersonate this identity and these groups. If the impersonation command itself is denied, you cannot conclude the ServiceAccount lacks Lease permissions. For systems with additional groups/identities, compare against real runtime credentials for complete results.

Positive checks for both options:

```bash
kubectl auth can-i get leases.coordination.k8s.io/config-watcher-lock \
  -n watcher-locks "${leader_identity[@]}"

kubectl auth can-i update leases.coordination.k8s.io/config-watcher-lock \
  -n watcher-locks "${leader_identity[@]}"
```

Expect `yes`. Separately check collection creation permission:

```bash
kubectl auth can-i create leases.coordination.k8s.io \
  -n watcher-locks "${leader_identity[@]}"
```

Option A expects `yes`; Option B expects `no`. Do not use a named create test to prove a top-level `create` restriction that RBAC does not support.

`kubectl auth can-i` supports checking verbs/resources and impersonation; it does not run full admission pipelines or test the election algorithm. [kubectl auth can-i documentation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 8.3. Check Permissions That Must Be Absent

```bash
kubectl auth can-i update leases.coordination.k8s.io/another-lock \
  -n watcher-locks "${leader_identity[@]}"

kubectl auth can-i delete leases.coordination.k8s.io/config-watcher-lock \
  -n watcher-locks "${leader_identity[@]}"

kubectl auth can-i update configmaps/pricing-service \
  -n shop-apps "${leader_identity[@]}"

kubectl auth can-i update secrets/example-credential \
  -n shop-apps "${leader_identity[@]}"

kubectl auth can-i patch deployments.apps/pricing-service \
  -n shop-apps "${leader_identity[@]}"
```

In a profile containing only the designed permissions, all expect `no`. If any check returns `yes`, search for other effective permissions granted; a narrow Role does not revoke permissions from a broader binding. RBAC adds allowed permissions together and has no `deny` rule for one Role to negate another. [Kubernetes RBAC: Role and ClusterRole](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole).

Do not run `kubectl get lease` using an operator's admin account and conclude the application can read the Lease. Those are two different identities.

## 9. Verify the Lifecycle, Not Just can-i

`yes` from authorization is a necessary condition, yet it does not prove credentials are valid, admission accepts the request, API connectivity is stable, or leader callbacks drive work properly.

### 9.1. Observe the Lock Using an Operator Identity

```bash
kubectl -n watcher-locks get lease config-watcher-lock \
  -o jsonpath='{.spec.holderIdentity}{"\t"}{.spec.renewTime}{"\t"}{.spec.leaseTransitions}{"\n"}'
```

Take multiple samples or use an authorized watch tool. An identity used for observation may need `watch`; that does not prove runtime needs `watch` if runtime only reads by name.

Compare the holder with logs and the candidate identity of that exact client; do not assume every implementation always uses the raw Pod name as `holderIdentity`. Confirm renewals advance over multiple cycles, not just a snapshot of a freshly created object.

### 9.2. Practice Matrix

| Scenario in an Isolated Environment | Expected Evidence |
| --- | --- |
| Two candidates, no Lease yet, Option A | One candidate creates/acquires the lock; the other watches/contends per algorithm |
| Two candidates, Lease pre-created, Option B | Acquires and renews via update; runtime needs no `create` for this path |
| Has only `get`, missing write permissions | Fails to acquire/renew; logs state the exact denied operation |
| Has `create` yet missing `update` | May pass initial lock creation yet cannot sustain the renewal loop |
| Lock absent, Option B | Does not self-create; recovery workflow is responsible for restoring the lock |
| Controlled leader stop | Remaining candidate has a chance to take over per timing and algorithm conditions |
| API latency or interruption | Monitor leadership loss/renewal and work cessation, not just Pod running status |
| Two replicas configured with different lock names/namespaces | Can split into two separate election groups; fix config, do not widen permissions |

To test failover, act only on the leader in an approved lab environment and record Pod/UID, timestamp when renewal stopped, and timestamp when the other candidate started work. Do not test by deleting an active Lease in a shared system: deleting the lock changes coordination conditions and is not equivalent to leader failure.

If you want to prove how Option B handles a missing lock, run a dedicated test in an isolated environment with a recovery procedure ready. Do not mix normal operations with destructive lock-state experiments.

## 10. Diagnose Errors Without Granting Excess Permissions

A message must be read across all its components:

```text
user: system:serviceaccount:watcher-system:config-watcher
verb: update
apiGroup: coordination.k8s.io
resource: leases
namespace: watcher-locks
name: config-watcher-lock
```

This is an illustrative record of fields to collect, not a default log format. When audit logs are available, use them to inspect actual requests; never print ServiceAccount tokens into diagnostic logs.

| Symptom | Possibilities to Distinguish | Remediation Step |
| --- | --- | --- |
| 401 Unauthorized | Credentials not authenticated | Check token, audience, CA, and how client loads credentials |
| 403 on `get leases` | Wrong subject, namespace, lock type, or missing read access | Compare actual request with Role/RoleBinding |
| 404 on read then 403 on create | Lock does not exist yet; runtime cannot `create` | Cross-check chosen bootstrap option |
| Creates lock yet renew gets 403 | Missing `update` or client uses `patch` | Confirm real HTTP method/verb before editing Role |
| 403 reading Pods | Readiness support permissions or implementation differs from assumption | Evaluate Pod permissions separately; do not add Pod write permissions |
| 409 Conflict on create | Another candidate already created the same name | Client re-reads/retries per algorithm; do not fix with broader permissions |
| 409 Conflict on update | Object version changed due to contention | Check retry logic and version control; do not disable concurrency control |
| `can-i` allows yet request still denied | Different credential, admission, additional policy | Cross-check caller, denial reason, and actual request |
| Timeout or TLS error | Connectivity or API channel authentication | Check network, certificates, and latency; RBAC does not fix transport errors |
| No election requests observed | Feature not enabled or wrong implementation | Check effective configuration and component lifecycle |
| Two workers running simultaneously | Wrong lock group, work not tied to leadership, or loss of lock did not stop task | Check lock and application behavior; do not assume missing RBAC |

Do not grant wildcards `verbs: ["*"]`, `resources: ["*"]` to skip diagnostics. Nor should you use a cluster-wide ClusterRoleBinding just because the ServiceAccount and Lease reside in two different namespaces.

One note when testing permission revocation: if all candidates share a ServiceAccount, changing the Role or binding affects all of them. Do not expect the remaining replica to fail over if it also just lost lock write permissions.

## 11. Lock Permissions Do Not Guarantee Every Task Runs Once

RBAC answers who may call the API to read/write the lock; the election algorithm answers which candidate is currently considered leader. Neither guarantees that an already-dispatched business request is immediately aborted when the leader loses connectivity or stops renewing.

Example: A sent a task to an external service and then froze; B got elected and sent the same task again. Application-level mechanisms such as idempotency keys, optimistic concurrency at the data store, or appropriate fencing are needed to protect side effects. Client-go documentation also distinguishes leader election from fencing guarantees; that is a distributed systems principle, not an instruction to replace the Java client with Go. [Kubernetes client-go: leader election and fencing](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection).

From this follow three implementation requirements:

- Start leader-only work only after actually receiving leadership per the active implementation's API.
- Upon losing leadership, stop accepting new work and handle in-flight tasks according to the designed policy.
- Treat candidates granted write access to the same lock as one trust domain. `update` permission allows modifying the lock object, not exclusively modifying `renewTime` via some implicit RBAC rule.

For Configuration Watcher, beyond which replica is actively watching, you must still verify notifications reach the right applications and configurations actually take effect. A steadily renewed Lease does not prove target application refreshes succeeded.

## 12. Practice Exercise and Completion Criteria

In a lab environment, design two permission sets corresponding to Options A and B. For each set:

1. State the exact implementation, version, lock type, namespace, lock name, and runtime identity.
2. Explain each granted verb using concrete API requests.
3. Run positive and negative checks with the appropriate identity.
4. Observe multiple renewal cycles and one controlled leader transition.
5. Explain what the system does when the lock does not exist.
6. Prove runtime cannot write business ConfigMaps/Secrets or modify Deployments via leader election permissions alone.

A satisfactory design must answer:

| Question | What the Answer Must Include |
| --- | --- |
| Who creates the lock initially? | Runtime or pipeline, explicitly chosen |
| Who recovers if the lock is lost? | Workflow with an accountable owner and matching permissions |
| Why is `update` present? | Acquire/renew or release per the exact client |
| Are `patch`, `list`, `watch`, `delete` needed? | Request evidence from the running version, not guessed from feature names |
| What does `resourceNames` protect? | Restricts compatible named operations; does not restrict top-level `create` |
| How far do write permissions reach? | Exact namespace and lock object; does not extend to business configuration |
| What constitutes a successful failover? | New leader starts work correctly, old leader stops per policy, backed by timestamp and identity evidence |

The core point is granting write permissions only for the coordination state the client actually uses, while keeping configuration and workload write rights outside runtime's scope. From that contract you decide whether `create` is needed, only `get/update`, or an additional verb proven by the implementation.

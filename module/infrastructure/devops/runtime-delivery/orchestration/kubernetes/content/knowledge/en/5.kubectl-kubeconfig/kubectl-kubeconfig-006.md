# Server-Side Apply, Field Ownership, and Conflicts Between Managers

In Kubernetes, a single Deployment may be configured by a development team, updated by a CI/CD pipeline, synced by a GitOps controller, and scaled in Pod count by a Horizontal Pod Autoscaler (HPA). When multiple actors write to **the same API object**, the issue is not only "who wrote last," but **who is responsible for managing each field**. **Server-Side Apply (SSA)** lets the Kubernetes API server track field management and detect when one actor attempts to modify a field owned by another.

This lesson belongs to the **kubectl and kubeconfig** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, on the path to deploying and operating Kubernetes across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. Understanding SSA helps deploy by **desired state**, catch configuration conflicts before writing, and avoid breaking decisions actively enforced by other controllers.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **Client-Side Apply** from **Server-Side Apply**, and know when to use **kubectl apply --server-side**.
- Explain **field manager**, **metadata.managedFields**, field ownership, and **Apply**/**Update** operation types.
- Identify when SSA returns **409 Conflict**, when multiple managers can share ownership of a field, and when a field is removed from an object.
- Resolve conflicts by aligning the source of truth, relinquishing a field, sharing the same value, or transferring ownership intentionally.
- Coordinate GitOps manifests with HPA, operators, admission controllers, and imperative workflows without fighting over fields.
- Use **kubectl diff**, **--dry-run=server**, **--field-manager**, and **--show-managed-fields** to inspect impact before and after applying.
- Practice a two-manager lab on a ConfigMap to reproduce a conflict and resolve it under control.

## 2. Why is field-level ownership needed?

Imagine a Deployment with this configuration:

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.4.0
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
~~~

Three actors operate on the system:

| Manager | Intent | Fields typically managed |
| --- | --- | --- |
| GitOps controller | Keep app version and Pod template synced to Git | **spec.template.spec.containers**, labels, and many template fields |
| HPA | Scale Pod count up/down based on metrics | **spec.replicas** via the scale subresource |
| Operations team | Make temporary config changes during incident response | Specific fields needing intervention, per policy and duration |

If GitOps continually writes **spec.replicas: 3** while HPA wants **spec.replicas: 8**, the two may repeatedly overwrite the same field. Messages like "configured" or "applied" do not tell you which actor is responsible. Another example: a pipeline deploys a new image at the exact moment an operator also manages that container's image.

**Server-Side Apply** provides a model to declare "which fields this manager wants set to which values," enabling the API server to compare against existing field owners and report conflicts when needed.

### Boundary with RBAC

**A field manager is not a security identity.** Strings such as **gitops**, **platform-team**, or **hpa-controller** are labels recording the managing actor in metadata. Clients supply the manager name; the name itself **grants no permission** to create or edit objects. Kubernetes still performs **authentication, authorization (RBAC)**, admission, and validation based on the API request's authenticated identity.

Therefore:

- **403 Forbidden** usually means the request is not allowed under RBAC or related policies.
- **409 Conflict** from SSA usually means the request is authorized, but the value being applied conflicts with existing field ownership.
- The two errors require different fixes: never grant `cluster-admin` to "fix" a field conflict, and never force ownership to bypass a missing permission.

## 3. How do Client-Side Apply and Server-Side Apply differ?

**kubectl apply** supports two modes:

| Aspect | Client-Side Apply (CSA) | Server-Side Apply (SSA) |
| --- | --- | --- |
| Example command | **kubectl apply -f app.yaml** | **kubectl apply --server-side -f app.yaml** |
| Where apply merge is computed | `kubectl` runs apply logic client-side then sends a patch | API server handles declarative apply and merges fields |
| Tracking metadata typically used | Annotation **kubectl.kubernetes.io/last-applied-configuration** | **metadata.managedFields** on the API server |
| How field managers are recorded | Does not rely on the SSA field-ownership model for CSA merges | Tracks the set of fields managed by each manager |
| Ownership conflict detection | Lacks the same explicit SSA conflict mechanism | API server can reject field conflicts with **409** |
| Best-fit scenarios | Legacy workflows not yet migrated | GitOps, multi-controller setups, and declarative workflows needing explicit field ownership |

Distinguish **"any request made by kubectl"** from **"Server-Side Apply"**. Commands such as **kubectl patch**, **kubectl edit**, **kubectl scale**, **kubectl replace**, and controllers can use standard update operations. They still affect the field ownership tracked in **managedFields**, yet do not share the exact conflict behavior of an Apply request.

### 3.1. Basic SSA command

~~~bash
kubectl apply --server-side --field-manager=gitops -f deployment.yaml
~~~

Meaning:

- **--server-side:** uses SSA instead of Client-Side Apply.
- **--field-manager=gitops:** specifies the manager name for the API server to record field ownership.
- **-f deployment.yaml:** the desired-state manifest for that manager.

Namespace can be passed with **-n** or set in **metadata.namespace**. Use a consistent naming convention to avoid updating the wrong environment. **--field-manager** should be a stable name for a management stream; do not change manager names arbitrarily across deployments.

### 3.2. What part of the request is processed on the API server?

~~~mermaid
sequenceDiagram
    participant C as kubectl / GitOps
    participant A as kube-apiserver
    participant S as Storage / etcd
    participant K as Controller
    C->>A: Apply PATCH + fieldManager=gitops + manifest
    Note over A: Authentication, authorization, admission, validation
    A->>A: Merge fields and check ownership
    alt Unresolved field conflict
        A-->>C: 409 Conflict, object not applied as requested
    else Valid apply
        A->>S: Persist object and updated managedFields
        A-->>C: Return updated object
        A-->>K: Watch sees change
        K->>A: Continue reconciling workload
    end
~~~

SSA uses HTTP **PATCH** with an **Apply patch** payload; merging is driven by data types and Kubernetes schema. Saying "PATCH" here does not mean every JSON Merge Patch automatically becomes SSA.

A successful SSA operation indicates the desired state was accepted by the API server. **It does not guarantee the Deployment finished rolling out, Pods are Ready, or Services have active endpoints**. Controllers, the scheduler, and kubelet reconcile asynchronously afterward.

## 4. Field manager and metadata.managedFields

Kubernetes stores field management info in an object's **metadata.managedFields**. Entries typically show:

- **manager:** name of the managing actor, e.g., **gitops**, **team-a**, **kubectl-patch**.
- **operation:** **Apply** or **Update**.
- **apiVersion:** API version used when processing those fields.
- **fieldsType** and **fieldsV1:** representation of the set of field paths owned.
- **time:** timestamp of the relevant update, when present.
- **subresource:** corresponding subresource such as **status** or **scale**, when applicable.

Abbreviated illustrative example, not full API output:

~~~yaml
metadata:
  name: api
  managedFields:
    - manager: gitops
      operation: Apply
      apiVersion: apps/v1
      fieldsType: FieldsV1
      fieldsV1:
        f:spec:
          f:template: {}
    - manager: workload-controller
      operation: Update
      apiVersion: apps/v1
      subresource: status
      fieldsType: FieldsV1
      fieldsV1:
        f:status: {}
~~~

**fieldsV1** is a machine-readable structure using keys like **f:spec** and **f:replicas**; the snippets above are simplified to illustrate meaning. Do not manually edit **managedFields** as a normal way to coordinate managers.

### 4.1. Viewing ownership with kubectl

~~~bash
kubectl -n demo get deployment api -o yaml --show-managed-fields
~~~

By default, **kubectl get -o yaml** hides **managedFields** for readability. Pass **--show-managed-fields** to display them in full.

To quickly list managers:

~~~bash
kubectl -n demo get deployment api \
  -o jsonpath='{range .metadata.managedFields[*]}{.manager}{"\t"}{.operation}{"\t"}{.subresource}{"\n"}{end}'
~~~

This uses Bash-style shell syntax; other shells may require quoting adjustments. To inspect ownership of a specific field, read the **fieldsV1** structure alongside the schema rather than only listing manager names.

### 4.2. Ownership is not a whole-object exclusive lock

An object can validly be updated by multiple managers if they manage **disjoint fields**. For example, on a ConfigMap:

~~~yaml
data:
  logLevel: info
  supportContact: team-b
~~~

Manager **team-a** can own **data.logLevel**, while manager **team-b** owns **data.supportContact**. Both manage the same ConfigMap without conflict as long as they do not contend over the same field or a structure treated as atomic by the schema.

**A single field can also have multiple owners** when another manager applies **the exact same current value**. When either manager later tries to change that value, a conflict can occur with the remaining owner. Never assume "whichever manager appeared first is the sole owner forever."

## 5. When exactly does SSA return 409 Conflict?

Suppose an object currently has:

~~~yaml
data:
  logLevel: info
~~~

Manager **team-a** owns **data.logLevel**. Manager **team-b** sends an SSA request with:

~~~yaml
data:
  logLevel: debug
~~~

Because **team-b** attempts to change a field owned by **team-a**, the API server typically rejects it with **409 Conflict**. The error may name the conflicting manager and field path, such as:

~~~text
Apply failed with 1 conflict:
  conflict with "team-a": .data.logLevel
~~~

This is an abbreviated message example; exact wording depends on the resource and tool version.

Cases to distinguish:

| Scenario | Typical behavior |
| --- | --- |
| B applies an unowned field without violating schema/policy | Apply succeeds; B owns that field |
| B applies the same value as a field owned by A | Can share ownership of the field without causing a conflict |
| B attempts to change the value of a field owned by A | Usually returns **409 Conflict** unless forcing ownership transfer |
| A re-applies a new value to a field A owns exclusively | Usually succeeds if other checks pass |
| A removes a previously owned field from its SSA manifest | API server may delete the field or reset to default if no other owner exists |
| Manager uses **Update** instead of Apply | Different ownership rules apply; do not assume identical SSA Apply conflict behavior |

An SSA conflict does not necessarily mean the API server is broken or the cluster is unhealthy. It usually signals that two actors are declaring **different intents** for the same piece of data.

## 6. Field relinquishment and deletion rules in SSA

SSA remembers **which fields a manager declares it manages**. When a manager re-applies a manifest and **omits a field it previously owned**, the API server interprets that as the manager no longer managing that field.

Depending on ownership state:

1. **No other manager owns the field:** the field may be deleted from the live object, or reset to its default value if schema/admission applies defaulting.
2. **Another manager also owns the field:** the field can remain at its current value, and the manager dropping it simply loses ownership.
3. **Field belongs to an atomic or special structure:** the effect may apply to the entire map/list, not just a sub-entry visible to the manifest author.
4. **Field is subject to immutable/validation constraints:** the API server may still reject the change even without an ownership conflict.

Example prior manifest from **team-a**:

~~~yaml
data:
  logLevel: info
  featureFlag: "on"
~~~

If the next version from the same manager contains only:

~~~yaml
data:
  featureFlag: "on"
~~~

and nobody else owns **data.logLevel**, the **logLevel** key can vanish from the ConfigMap after Apply. This is a critical behavior in GitOps: **removing a field from Git can alter or delete the live field on the cluster**.

Do not assume this exact rule applies to every **kubectl patch** or **kubectl edit** command; it is the declarative semantics of Apply combined with ownership and schema.

## 7. Four purposeful ways to resolve conflicts

When hitting a conflict, first identify **the contested field**, **the current owner**, **the desired source of truth**, and **who should own it long-term**. Then choose one of these paths:

### 7.1. Keep current ownership

If HPA is assigned to manage replicas, GitOps should not continually declare a fixed replica count conflicting with HPA. Update the GitOps manifest so it does not own that field and check actual ownership state before resuming sync.

This is usually the best option when responsibilities are cleanly split: GitOps owns image/template; HPA owns replica count.

### 7.2. Former owner relinquishes the field intentionally

Manager A removes the field from its SSA configuration, then **re-applies using the exact manager name A**. Afterward, manager B can apply the field with its new value without forcing. If the field temporarily disappears or resets to default between the two operations, evaluate the workload impact and pick an appropriate maintenance window.

In production environments, you may need a handoff workflow that avoids any gap; never assume dropping a sensitive field is always harmless.

### 7.3. Both actors agree on the same value

If two managers want the identical value, the second manager's Apply can succeed and establish **shared ownership**. However, shared ownership complicates future changes: altering the value later requires coordination to avoid conflicting with the co-owner.

This helps when sharing is explicitly intended, yet does not replace clear long-term ownership design.

### 7.4. Transfer ownership with --force-conflicts

~~~bash
kubectl apply --server-side \
  --field-manager=team-b \
  --force-conflicts \
  -f desired.yaml
~~~

**--force-conflicts** lets an SSA request deliberately take ownership of conflicting fields, update values per the manifest, and transfer ownership accordingly. It **does not** bypass RBAC, validation, policies, or immutable field restrictions. Depending on the situation, another controller may still write that field back, creating an update fight.

Use this only after confirming the impact and which actor will manage the field long-term. **Never enable --force-conflicts by default in every pipeline** merely to silence 409 errors.

## 8. Complete hands-on lab: two managers sharing one ConfigMap

This lab demonstrates **field separation** followed by an intentional conflict. Operate only on a test cluster. You need **kubectl**, permission to create namespaces (or an existing lab namespace), and permission to manage ConfigMaps within it.

### Step 1 — Confirm context and test namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace ssa-field-lab
kubectl auth can-i create configmaps -n ssa-field-lab
kubectl auth can-i patch configmaps -n ssa-field-lab
~~~

If you lack permission to create namespaces, use an assigned lab namespace and adjust manifests and commands below consistently. If **ssa-field-lab** already exists, confirm it is dedicated to this lab; never overwrite someone else's ConfigMap.

### Step 2 — Manager A creates the object and owns two keys

Save **config-a.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  logLevel: info
  featureFlag: "on"
~~~

Apply it:

~~~bash
kubectl apply --server-side --field-manager=team-a -f config-a.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml --show-managed-fields
~~~

Result: the ConfigMap is created with **data.logLevel = info** and **data.featureFlag = on**. In `managedFields`, **team-a** appears with operation **Apply**, managing the declared fields per schema.

### Step 3 — Manager B adds another key without conflict

Save **config-b-add.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  teamNote: managed-by-team-b
~~~

Apply using a different manager:

~~~bash
kubectl apply --server-side --field-manager=team-b -f config-b-add.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml --show-managed-fields
~~~

Expect all three keys to exist:

~~~yaml
data:
  featureFlag: "on"
  logLevel: info
  teamNote: managed-by-team-b
~~~

Here **team-a** still manages **featureFlag** and **logLevel**, while **team-b** manages **teamNote**. Omitting **logLevel** in B's manifest **does not delete logLevel** because B never owned that key.

### Step 4 — Manager B tries to modify a field owned by A

Save **config-b-conflict.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  teamNote: managed-by-team-b
  logLevel: debug
~~~

Test first with server dry-run:

~~~bash
kubectl apply --server-side --dry-run=server \
  --field-manager=team-b \
  -f config-b-conflict.yaml
~~~

The command returns a conflict pointing to **data.logLevel** owned by **team-a**. Verify the object directly:

~~~bash
kubectl -n ssa-field-lab get configmap shared-config -o jsonpath='{.data.logLevel}'
~~~

The value remains **info** because the test Apply was rejected and **--dry-run=server** never persists changes. Even without a conflict, dry-run does not write to the live object.

### Step 5 — Resolve by having manager A relinquish ownership

Edit **config-a.yaml** to:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  featureFlag: "on"
~~~

Apply with the **exact same field manager team-a** used initially:

~~~bash
kubectl apply --server-side --field-manager=team-a -f config-a.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml
~~~

Because **team-a** dropped **logLevel** and no other manager owned it after the rejected conflict Apply, the **logLevel** key is removed from the ConfigMap. Manager B's **teamNote** remains intact.

Now manager B can apply the configuration that was previously rejected:

~~~bash
kubectl apply --server-side --field-manager=team-b -f config-b-conflict.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml --show-managed-fields
~~~

Expected result:

~~~yaml
data:
  featureFlag: "on"
  logLevel: debug
  teamNote: managed-by-team-b
~~~

**team-a** manages **featureFlag**, while **team-b** manages **logLevel** and **teamNote**. The ConfigMap's UID stays identical across successful Apply calls because it remains the same object, while **resourceVersion** changes whenever data or metadata is saved.

### Step 6 — Inspect differences before the next apply

~~~bash
kubectl diff --server-side --field-manager=team-a -f config-a.yaml
kubectl apply --server-side --dry-run=server --field-manager=team-a -f config-a.yaml
~~~

**kubectl diff** uses exit code **1** to indicate differences exist, distinct from exit codes when the tool fails to process the request. **--dry-run=server** runs server-side validation without persisting changes; it does not simulate every long-running controller or workload effect.

### Step 7 — Clean up lab resources

~~~bash
kubectl -n ssa-field-lab delete configmap shared-config
~~~

Only delete the entire namespace if you created it solely for the lab and confirmed it contains no one else's resources. Never use this lab to force fields on a Deployment or GitOps controller running in production.

## 9. When can fields be shared, and when should they be split?

Ownership can be split at the level of a **single field**, a **key in a map**, or an **item in a list**, depending on **the resource type's schema**. Kubernetes defines collection semantics such as **atomic**, **map**, and **set**:

- **Map managed by key:** managers can own separate keys, like **data.logLevel** and **data.teamNote** on a ConfigMap.
- **Atomic map/list:** the API treats the whole structure as a single ownership unit; two actors editing seemingly different entries still conflict.
- **Map-typed list:** items are identified by a schema-defined key; for instance, certain container lists use **name** to identify elements.
- **Set-typed list:** ownership is tracked per item according to schema semantics.

For **CustomResourceDefinitions (CRDs)**, the **OpenAPI schema** and extensions such as **x-kubernetes-list-type**, **x-kubernetes-list-map-keys**, and **x-kubernetes-map-type** govern how SSA distinguishes fields.

Example schema snippet illustrating a list keyed by **name**:

~~~yaml
type: array
x-kubernetes-list-type: map
x-kubernetes-list-map-keys:
  - name
items:
  type: object
  required:
    - name
  properties:
    name:
      type: string
    port:
      type: integer
~~~

This is a **schema fragment inside a CRD**, not a complete Kubernetes manifest. In CRD design, verify structural schemas, defaulting behavior, and rules for your cluster version.

**Do not assume two managers can always edit different elements of every list.** If a list is defined as atomic, SSA treats the entire list as one field; splitting ownership depends on the schema.

## 10. Real-world coordination scenarios: GitOps, HPA, and operators

### 10.1. GitOps manages Pod template, HPA manages replica count

HPA adjusts replica count based on metrics by interacting with a workload's scale subresource. A GitOps manifest hardcoding a fixed replica count can fight with HPA if the workflow continually enforces that value.

Deployment manifests paired with HPA commonly omit **spec.replicas** when autoscaling manages that field:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: demo
spec:
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.4.0
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
~~~

However, **merely deleting replicas from Git may not immediately solve every ownership conflict**: check which manager owns the field, apply history, and how your GitOps tool handles the field. HPA also needs metrics, requests, and valid autoscaling config; SSA does not replace HPA.

### 10.2. Operator managing part of spec and status

Many operators read custom resources to create related Deployments/Services/Secrets and update **status**. For resources with a **status subresource**, operations against **/status** have separate semantics and authorization; do not put operator-managed status fields into user desired-state manifests.

A controller should use a **stable field manager**, write only the fields it is responsible for, and avoid whole-object `replace` calls when updating only a few fields.

### 10.3. Admission webhooks can mutate data before storage

Mutating admission webhooks can add or adjust fields. When SSA encounters data added by webhooks or other controllers, inspect the **live object**, **managedFields**, schema, and admission policies. Do not immediately assume every unfamiliar field is manual operator drift against GitOps.

### 10.4. Imperative hotfixes and GitOps

A command like:

~~~bash
kubectl -n demo set image deployment/api api=registry.example.com/api:1.4.1
~~~

updates the image directly in the cluster. Yet if GitOps still declares **1.4.0**, the next sync cycle may revert the object to desired state or trigger a conflict depending on apply mode and ownership.

Recommended workflow: record the hotfix, identify which manager owns the image field, update the corresponding Git source, and plan sync/rollback. Never leave two config sources fighting without clear ownership.

## 11. Migrating from Client-Side Apply to Server-Side Apply

In many older clusters, resources were managed with Client-Side Apply and the annotation:

~~~text
kubectl.kubernetes.io/last-applied-configuration
~~~

When migrating to SSA, understand that:

1. **CSA** uses the last-applied annotation for client-side three-way apply calculations.
2. **SSA** records field ownership in the API server's **metadata.managedFields**.
3. Kubernetes/`kubectl` provide mechanisms to transition ownership in CSA-to-SSA migrations, though exact behavior depends on management history, tool versions, and the object.
4. Fields modified or managed by other controllers can still raise conflicts the first time SSA declares desired state.

A safe migration sequence:

~~~bash
kubectl config current-context
kubectl -n demo get deployment api -o yaml --show-managed-fields
kubectl diff --server-side --field-manager=gitops -f deployment.yaml
kubectl apply --server-side --dry-run=server --field-manager=gitops -f deployment.yaml
~~~

Only after reviewing diff, conflicts, and workload impact, apply the real change:

~~~bash
kubectl apply --server-side --field-manager=gitops -f deployment.yaml
kubectl -n demo rollout status deployment/api --timeout=180s
~~~

In production, test on a small-scoped app first. Never delete the last-applied annotation or `managedFields` manually to "clean up" without understanding the migration mechanism in use. If resources are managed by Helm, Argo CD, Flux, or an operator, check that tool's apply strategy; they do not all use SSA or handle conflicts identically.

## 12. Kubeconfig, RBAC, and safe operational conditions

Because SSA modifies desired state, picking the right cluster and namespace is just as critical as picking the right manager.

### 12.1. Checking context and permissions before writing

~~~bash
kubectl config current-context
kubectl config view --minify
kubectl auth can-i patch deployments -n demo
kubectl auth can-i patch configmaps -n demo
~~~

SSA is a **PATCH** API request; access depends on resource, verb, namespace, subresource, and cluster policies. For resources with specialized subresources, verify permissions for the exact action performed.

**--field-manager=gitops** does not alter the identity in kubeconfig and grants no extra permissions. If an RBAC error occurs, fix bindings/permissions following least privilege rather than changing manager names to bypass controls.

### 12.2. Viewing diff before applying

~~~bash
kubectl diff --server-side --field-manager=gitops -f deployment.yaml
kubectl apply --server-side --dry-run=server --field-manager=gitops -f deployment.yaml
~~~

Both commands help catch unintended changes before writing. Still, server dry-run does not execute containers or all asynchronous controller behavior. For live workloads, continue monitoring:

~~~bash
kubectl -n demo rollout status deployment/api --timeout=180s
kubectl -n demo get deployment api
kubectl -n demo get pods -l app=api
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

API update success does not mean the application is ready to serve traffic. This connects SSA directly to Kubernetes desired-state operations.

### 12.3. Choosing a stable field manager

Use names describing **real management streams** such as **team-a**, **platform-gitops**, or **release-controller**. Avoid random build IDs per run, which fragment ownership and make debugging hard. The manager name is a non-secret string; never store tokens, account credentials, or private data in it.

## 13. Quick diagnosis of SSA errors

| Symptom | Possible causes | Resolution |
| --- | --- | --- |
| **409 Conflict** with field path | Another manager owns the field with a conflicting value | Inspect `managedFields`, identify owner; coordinate relinquishing/taking the field |
| **403 Forbidden** | Missing RBAC or policy denial | Check context, identity, namespace, resource, and verb |
| **422 Unprocessable Entity** | Manifest violates schema or validation | Read detailed error, immutable fields, data formatting |
| **404 NotFound** | Wrong namespace, kind, name, or API path | Verify cluster/context, namespaced resource, and manifest |
| **kubectl apply** succeeds then config reverts | GitOps, HPA, operator, or another automation reconciling | Find controller owning the field and desired-state source |
| Removing a field from manifest makes live field vanish | SSA manager stopped owning the field with no other owner | Review omission rules, schema/defaulting; restore field if needed |
| Two managers editing different keys still conflict | Parent structure may be atomic | Check schema/map/list ownership and field path in error |
| **managedFields** missing in `kubectl get` | `kubectl` hides it by default | Add **--show-managed-fields** |
| **--force-conflicts** works then reverts | Old controller still running or another desired-state source exists | Fix config source and management flow; avoid uncontrolled repeated forcing |
| Valid SSA yet rollout Pending/CrashLoopBackOff | Scheduling, image, quota, CNI, CSI, or application issue | Inspect Deployment/Pod status and Events; do not immediately blame SSA |

### Distinguishing SSA conflict from optimistic concurrency conflict

Kubernetes also uses **metadata.resourceVersion** for optimistic concurrency control. A 409 error can occur because a client submitted a stale object version under optimistic concurrency, **not necessarily due to SSA field ownership**.

Read the full error message to classify it:

- **Field-ownership conflict:** error typically names the conflicting manager/field; resolve management responsibility.
- **ResourceVersion conflict:** client updated against an older version; refetch the live object, reconcile, and retry cleanly.

Never increment or compare `resourceVersion` as a plain sequential integer; it is an opaque version token managed by the API server.

## 14. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "SSA is the default in `kubectl apply` across all versions" | Know whether **--server-side** or CSA mode is being used |
| "A field manager is an account with RBAC permissions" | Manager is ownership metadata; identity and permissions come from authentication/authorization |
| "Only one manager can own an entire object" | Multiple managers can manage disjoint fields |
| "Two managers owning the same field always conflict immediately" | Applying the same value creates shared ownership; changing the value later can conflict |
| "Every entry in every list is owned independently" | Granularity depends on schema; some structures are atomic |
| "Deleting a field from YAML only means ignoring it" | In SSA, a previously owned field may be deleted or defaulted if no other owner remains |
| "Force conflict just dismisses a warning" | It transfers ownership and overwrites values, potentially impacting other controllers |
| "Fix conflicts by scaling replicas or restarting Pods" | Conflicts are desired-state management issues, not Pod runtime failures |
| "Apply success means rollout is complete" | Controllers and kubelet still reconcile; check conditions, readiness, and events |
| "`managedFields` is business config to edit manually" | It is API-server-maintained field management metadata |

## 15. Self-check questions

1. Why does GitOps managing **spec.template** and HPA managing **spec.replicas** usually make more sense than both continually writing replicas?
2. What is the difference between **kubectl apply -f** and **kubectl apply --server-side -f**?
3. When viewing **metadata.managedFields**, which details do you inspect to identify the manager owning a field?
4. Manager A owns **data.logLevel = info**. Manager B sends an SSA request setting **debug** without force—what happens?
5. If B applies **data.logLevel = info** and becomes a shared owner, what must be considered before A later changes `logLevel`?
6. If A omits a previously owned field from its SSA manifest and no other manager owns it, how can the field on the live object change?
7. Why might two managers editing different items of a list still conflict on a CRD?
8. What does **--force-conflicts** change, and why should it not be enabled by default in CI/CD?
9. An SSA command succeeds, yet Pods are not Ready. Which components and states should you inspect next?
10. Why is it necessary to distinguish a 409 caused by field ownership from a 409 caused by **resourceVersion**?

**Summary:** **Server-Side Apply** declares desired state through the Kubernetes API with **per-field ownership tracking**. **metadata.managedFields** identifies who manages what, while conflict errors force actors to clarify responsibility before changing values. A safe workflow is **check context and permissions → inspect managedFields → diff/dry-run → apply with a stable manager → verify rollout and actual state**.

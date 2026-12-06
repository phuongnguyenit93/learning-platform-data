# Managing Resource Dependencies and Waiting on Real Conditions Instead of File Order

A manifest directory containing `00-namespace.yaml`, `10-config.yaml`, `20-database.yaml`, `30-api.yaml`, and `40-ingress.yaml` looks like it defines a deployment order. However, Kubernetes is an **asynchronous desired-state reconciliation system**. `kubectl apply` returning success primarily means the API server accepted the change; it **does not** guarantee the database started, PersistentVolumeClaims (PVCs) attached volumes, Service endpoints became ready, or Ingress is serving HTTPS cleanly.

For example, the API server can accept an application Deployment in fractions of a second. Only afterward does the scheduler pick a Node, kubelet pull the image, CSI attach/mount storage, the container connect to the database, and the readiness probe pass. While those steps remain incomplete, files listed "later" may still be created successfully while the application itself fails to function.

This lesson belongs to the **Manifest Management** chapter of the Kubernetes module. The objective is shifting from **"apply files in filename order"** to **"declare dependencies, measure health signals, wait on real conditions, and deploy with retry/recovery capabilities."** These principles span Pods, Deployments, Services, storage, CRDs/operators, RBAC, HPA, networking, Helm, Kustomize, and GitOps. Examples use illustrative namespace `demo`, app `orders-api`, and hypothetical resource names; run mutating commands only in authorized environments.

## 1. Distinguishing Four Milestones of a Resource

### 1.1. Created Successfully Does Not Mean Usable

```mermaid
flowchart LR
    A["Manifest submitted"] --> B["API server accepts / persists desired state"]
    B --> C["Controller observes new generation"]
    C --> D["Scheduler, kubelet, CSI, add-ons reconcile"]
    D --> E["Status / Conditions show Ready or Complete"]
    E --> F["Smoke test proves real functionality"]
    B -.-> G["Successful apply confirms only this step"]
```

Depending on resource type, separate:

| Milestone | Meaning | How to Verify |
| --- | --- | --- |
| **API accepted** | Manifest passed API/admission validation and was persisted | `kubectl apply`/`kubectl get`, checking validation/RBAC/webhook errors |
| **Controller observed** | Controller read the new desired revision | `status.observedGeneration` if provided by the resource/controller; reconcile logs |
| **Controller-reported state** | Controller asserts a condition such as `Available`, `Ready`, `Complete` | `kubectl get/describe -o yaml`, `kubectl wait` on the appropriate condition |
| **Functional readiness** | Component actually performs its intended job | HTTP/gRPC smoke tests, DNS, EndpointSlices, DB/CSI/I/O checks, business metrics |

Not every resource has `Ready=True`. Namespaces have `status.phase`; CRDs have `Established`; Deployments expose `Available`/`Progressing` conditions; Jobs use `Complete` or `Failed`; PVCs report phase `Bound`. Services generally **have no standard Ready condition** indicating live backends work. Choose checks matching **the resource kind and goal**, rather than running `kubectl wait --for=condition=Ready` blindly on everything.

### 1.2. Why Filename Ordering Is Insufficient

Common misconceptions:

- **Filenames are not a Kubernetes scheduling mechanism.** Prefixing `01-`, `02-` does not compel kube-controller-manager, kubelet, or CSI to execute in that sequence.
- `kubectl apply -f directory/` submits manifests; it does not wait for Deployments to become `Available` or Jobs `Complete` per business dependencies. Never rely on file traversal order or YAML document order as a health guarantee.
- Within a **multi-document file** (`---`), manifests may be sent to the API sequentially by the client, yet persisting an earlier resource does not mean its controller finished reconciling.
- A **Service can be created before Pods**; that is completely valid. The Service discovers endpoints once matching Pods become ready. Not all dependencies require "parent before child" apply ordering.
- Many dependencies exist only at **runtime**, such as Pods reaching a database, cloud IAM permissions, Secrets synced from external stores, or external DNS. The API server cannot validate all of these when accepting manifests.

**Rule:** apply order solves only **API/admission prerequisites**. Availability and business dependencies require controllers, probes, wait conditions, retries, and smoke tests.

## 2. Classifying Dependencies: Object Existence, Controller Progress, or Functionality?

### 2.1. Four Dependency Categories

| Category | Examples | Gate to Use |
| --- | --- | --- |
| **API discovery / schema** | Custom Resource (CR) is valid only after CustomResourceDefinition (CRD) is registered | Wait for CRD `Established`, verify discovery, then apply CR |
| **Objects and permissions** | Pod uses Secret/ConfigMap; operator needs ServiceAccount/RBAC; Ingress targets Service | Confirm objects and permissions exist and references match |
| **Controller reconcile / infrastructure** | Deployment creates Pods, Job runs migration, PVC provisions/attaches, LoadBalancer allocates IP | Wait on controller conditions/phases and Events; account for valid wait states |
| **Runtime / business logic** | API needs database accepting connections, valid TLS, healthy broker/quorum, reachable endpoints | Probes, bounded init checks, readiness, and end-to-end smoke tests |

A single resource can span multiple categories. For example, installing an operator:

1. The CRD must be registered.
2. ServiceAccount/RBAC and operator Deployment must be created.
3. The operator must run, sync its cache, and begin reconciling.
4. If the operator uses admission/conversion webhooks, the webhook Service, EndpointSlices, and TLS certificates must be ready.
5. New CRs are processed only after the controller reads them and updates status/children.
6. Child workloads still need Nodes, CNI, CSI, images, Secrets, and application dependencies.

### 2.2. Modeling a DAG Instead of "File A Before File B"

```mermaid
flowchart TD
    NS["Namespace demo"] --> CM["ConfigMap config"]
    NS --> SA["ServiceAccount + RBAC"]
    NS --> PVC["Data PVC"]
    SC["StorageClass / CSI ready"] -.-> PVC
    PVC --> DB["Stateful database"]
    CM --> DB
    DB --> DBREADY["Database accepts connections"]
    NS --> JOB["Schema migration Job"]
    DBREADY --> JOB
    JOB --> DONE["Job Complete / schema compatible"]
    CM --> API["Deployment orders-api"]
    SA --> API
    DONE --> API
    API --> RDY["Pods Ready"]
    SVC["Service orders-api"] --> EPS["EndpointSlice has Ready backends"]
    RDY --> EPS
    EPS --> INGRESS["Ingress/Gateway route"]
    INGRESS --> TEST["Smoke test from authorized client"]
```

This is a **conceptual graph**, not a built-in Kubernetes dependency engine. Some resources like Services can be created early while controllers populate endpoints later; some gates like "database accepts connections" have no native Kubernetes object representing them directly.

To avoid circular dependencies, ask: what creates each object, what waits on which condition, and **can that condition ever be satisfied if the waiting component has not started yet?** For instance, an admission webhook blocking all Pod creations while the webhook's own Pod has not been created yet forms a bootstrap deadlock requiring careful design.

### 2.3. Separating "Hard" and "Soft" Dependencies

- **Hard prerequisite:** without it, the next step is rejected or breaks severely—for example, applying a CR before its CRD exists, or a required migration before the new app reads the schema.
- **Waitable runtime dependency:** the app waits for a database to start; handle with retry/backoff, readiness, and startup probes instead of stalling orchestrators indefinitely.
- **Soft/optional dependency:** auxiliary caches or metrics need not block all user traffic depending on service SLAs. Never wire external dependencies into liveness probes such that downstream slowness restarts every Pod simultaneously.
- **External dependency:** cloud load balancers, DNS records, storage backends, and external credential systems require custom verification since Kubernetes provides no built-in condition for them.

Express dependencies as **observable success conditions**, never as `sleep 30`.

## 3. Reading Status and Conditions Accurately

### 3.1. Basic State Inspection Commands

```bash
kubectl config current-context
kubectl -n demo get deployment,replicaset,pods,services
kubectl -n demo get jobs,pvc
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo describe deployment orders-api
kubectl -n demo get deployment orders-api -o yaml
```

Do not assume namespaces or resources pre-exist; these commands are examples. When applications span multiple workload types, inspect by **object UID**, owner references, and generation so stale versions are not confused with current ones.

### 3.2. `generation` and `observedGeneration`

Many controllers expose:

- `metadata.generation`: desired configuration generation (typically incremented when `spec` changes).
- `status.observedGeneration`: generation last observed by the controller.
- `status.conditions`: summary states including `type`, `status`, `reason`, `message`, and `lastTransitionTime`; some conditions include their own `observedGeneration`.

Example of a recently updated Deployment:

```yaml
metadata:
  generation: 7
status:
  observedGeneration: 6
  availableReplicas: 3
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
```

Even with `Available=True`, the controller **has not yet observed generation 7**; the reported status reflects an older generation. A trustworthy gate requires the controller to have observed the desired generation **and** met target conditions/replica counts. `kubectl rollout status` is convenient for Deployments, though functional smoke tests remain necessary afterward.

Not every API group or CRD populates `status.observedGeneration`. Never write scripts reading nonexistent fields and treating empty strings as ready.

### 3.3. `kubectl wait` and Its Limitations

`kubectl wait` waits for an **existing** resource to reach a specific condition or JSONPath value. Common syntax:

```bash
# Wait for CRD registration:
kubectl wait --for=condition=Established \
  crd/widgets.example.io --timeout=90s

# Wait for a Pod with Ready=True:
kubectl -n demo wait --for=condition=Ready \
  pod -l app=orders-api --timeout=180s

# Wait for Job completion:
kubectl -n demo wait --for=condition=Complete \
  job/schema-migrate --timeout=300s

# Example checking PVC phase where appropriate for workload:
kubectl -n demo wait --for=jsonpath='{.status.phase}'=Bound \
  pvc/data-orders --timeout=180s
```

**Two warnings:**

1. `kubectl wait` is not a general dependency engine. It cannot create missing resources, validate app logic, or inspect out-of-cluster states lacking API status representation.
2. Waiting for PVC `Bound` is wrong at certain stages: `volumeBindingMode: WaitForFirstConsumer` intentionally keeps a PVC `Pending` **by design** until a consumer Pod exists and the scheduler picks a topology. A gate requiring "PVC Bound before creating consumer Pod" causes deadlock.

With label selectors, matched Pods and their statuses shift during rollouts. Understand which resource you are waiting on, how selectors behave in your client version, and whether new Pods are still being created. For Deployments, `kubectl rollout status` or checking Deployment conditions is generally safer than waiting on transient Pod sets.

### 3.4. Waiting on Deployments with the Right Tool

```bash
kubectl -n demo rollout status deployment/orders-api --timeout=180s
kubectl -n demo get deployment orders-api -o wide
kubectl -n demo describe deployment orders-api
kubectl -n demo get pods -l app=orders-api -o wide
```

`kubectl rollout status` tracks Deployment rollout progress (and other supported workload kinds). It does not:

- Create Services or automatically verify Service endpoints.
- Guarantee Ingress/TLS routing works.
- Prove user requests or business transactions succeed.
- Verify database schemas, queues, or volume contents.
- Guarantee external consumers are ready.

For StatefulSets, check `readyReplicas`/`currentRevision`/`updateRevision`, partitions/update strategies, and app status. For DaemonSets, check `desiredNumberScheduled`, `numberReady`/`updatedNumberScheduled`, and node placement. Never apply one "Deployment available" predicate to every kind.

## 4. Example: From Namespace to Service for an API

### 4.1. Minimal Manifest Set

Assume the application has a valid image and an HTTP server on port 8080 exposing `/readyz` and `/livez`. Manifests below **explain dependency types** and cannot run verbatim without a real image and authorized namespace.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
  namespace: demo
data:
  LOG_LEVEL: info
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: demo
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 4.2. Analyzing Actual Dependencies

- **Namespace:** ConfigMap, Deployment, and Service reside in `demo`. The Namespace must exist before namespaced objects are created; an `Active` Namespace does not prove the app is Ready.
- **ConfigMap:** referenced by the Deployment. If missing, Deployment/ReplicaSet objects still get created, while Pods fail to start containers (Events like `CreateContainerConfigError`). One passing `apply` does not cover the whole stack.
- **Deployment:** API persists the object first, then controllers create ReplicaSets, and the scheduler/kubelet start Pods. Readiness probes signal when Pods can accept traffic per the app's contract.
- **Service:** can be created before or after the Deployment; selector and `targetPort` must match. A Service does not wait for Ready Pods to exist.
- **EndpointSlice:** the Service controller tracks matching endpoints. Unready Pods yield no ready backend entries; during updates, EndpointSlices update asynchronously.
- **Client:** calling the Service from an authorized Pod or Ingress/Gateway after readiness verifies end-to-end reachability.

A meaningful sequence:

```bash
# Apply only in an authorized test cluster/namespace.
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

# Observation steps; do not assume apply waited for Pods.
kubectl -n demo rollout status deployment/orders-api --timeout=180s
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo get service orders-api -o yaml
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Splitting into sequential `apply` commands satisfies **object-existence prerequisites**, yet is still not a general solution for database or external controller dependencies. `rollout status` and checking endpoints remain **two separate steps**.

### 4.3. Adding Smoke Tests Instead of Waiting Only on Ready

If a test Pod `netcheck` with HTTP tools exists in namespace `demo`, test with:

```bash
kubectl -n demo exec netcheck -- \
  curl -fsS --max-time 5 \
  http://orders-api.demo.svc.cluster.local/readyz
```

Preconditions: cluster domain is actually `cluster.local`, endpoints exist, NetworkPolicies permit traffic, and Pod `netcheck` is prepared. Clusters may use different domains or require TLS/auth, in which case tests must match the real protocol. In production, never expose unprotected endpoints solely to simplify smoke tests.

**A Ready probe represents only the contract implemented by the application.** If `/readyz` unconditionally returns 200 even when the DB is unreachable, `kubectl wait` and `rollout status` will succeed without proving database health. Design meaningful readiness checks and non-destructive functional tests.

## 5. CRDs, Custom Resources, and Operators: API Discovery Dependencies

### 5.1. CRs Are Rejected Before CRDs Reach `Established`

Example operator managing a `Widget` resource:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.example.io
spec:
  group: example.io
  scope: Namespaced
  names:
    plural: widgets
    singular: widget
    kind: Widget
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                size:
                  type: integer
---
apiVersion: example.io/v1
kind: Widget
metadata:
  name: sample
  namespace: demo
spec:
  size: 2
```

This is a **simplified lesson schema**; production CRDs need validation rules, version lifecycles, status subresources, and compatibility controls. Do not apply this unless a cluster controller handles `Widget` and you have approval for cluster-scoped CRD changes.

Immediately after the API accepts a CRD, API discovery and registration may still be propagating. Applying the CR right away can fail with `no matches for kind "Widget" in version "example.io/v1"`. Safe sequence:

```bash
# Creation commands in an authorized lab:
kubectl apply -f widget-crd.yaml

# Wait for CRD to become established:
kubectl wait --for=condition=Established \
  crd/widgets.example.io --timeout=90s

# Verify API discovery recognizes the resource:
kubectl api-resources --api-group=example.io

# Only then submit a valid CR:
kubectl -n demo apply -f widget-sample.yaml
```

Filenames are illustrative; CRD and CR are separated to highlight the gate. Waiting on `Established` handles schema discovery, yet **does not guarantee the operator is Ready or has reconciled `Widget`**.

### 5.2. Operator Readiness Requires More Than Deployment Ready

Suppose you install an operator with its CRD, ServiceAccount, RBAC, and Deployment. Gates may include:

1. CRD reports `Established=True`.
2. ServiceAccount/Role/RoleBinding exist; controller holds `list/watch` permissions on CRs and `status` update rights if needed.
3. Operator Deployment is Available; logs show no RBAC or cache-sync errors.
4. If **admission or conversion webhooks** are present, webhook endpoints, TLS certificates, and CA bundles are valid.
5. Custom resource is accepted by the API and the controller updates `status.observedGeneration`/conditions if supported.
6. Child Deployments/Services/PVCs created by the operator become Ready/Bound or meet domain-specific criteria.
7. Business functionality (data, connectivity, child cluster health) passes verification.

**Do not run** `kubectl wait --for=condition=Ready widget/sample` **if the CRD/controller does not define a `Ready` condition**. When custom conditions are missing, verifying child resources is more reliable, or standard status conditions must be added to the controller.

### 5.3. Webhooks: Where Apply Order Can Deadlock a Cluster

An admission webhook with `failurePolicy: Fail` and broad matching rules can reject create/update requests if the webhook Service lacks endpoints, certificates/CA bundles are invalid, or NetworkPolicy blocks API-server-to-webhook traffic. Applying "webhook configuration before webhook Deployment" can block the webhook's own Pod from ever being created.

Follow bootstrap procedures provided by the **operator/webhook owner**—such as deploying the webhook server and valid certificates before enabling broad admission rules, scoping selectors intentionally, and verifying connectivity beforehand. Never disable security policies or flip to `failurePolicy: Ignore` in production without security risk review and approval.

CRD conversion webhooks also impact **reading/writing existing CRs**, not just new ones. Changing versions/schemas without migration plans can break restores or rollbacks of older stored objects.

## 6. Migration Jobs: Completion Conditions, Not Just Object Existence

### 6.1. Schema Dependency Example

A new application release might require database schema version 12. We want:

1. The database actually accepting connections with right credentials and networking.
2. The migration Job running, applying schema updates, and reporting success.
3. The API deploying its new version against the compatible schema.
4. Smoke tests confirming queries/transactions succeed.

```mermaid
sequenceDiagram
    participant CD as CD Pipeline
    participant K as Kubernetes API
    participant J as Migration Job
    participant DB as Database
    participant A as Orders API
    CD->>K: Apply Job schema-migrate
    K-->>CD: Object accepted
    K-->>J: Scheduler + kubelet run Job Pod
    J->>DB: Run migration, write checkpoint
    DB-->>J: Commit succeeded
    J-->>K: Job Complete
    CD->>K: Wait for condition Complete
    CD->>K: Apply/update API Deployment
    K-->>A: New Pods start, readiness
    CD->>A: Business smoke test
```

If CD sees the Job object exists and deploys the API immediately, code and schema versions can collide. With rolling deployments, check whether **schema migrations are backward-compatible with both old and new app versions**; many systems follow *expand → migrate → contract* rather than breaking compatibility before rollout.

### 6.2. `kubectl wait` for Jobs and Failure Paths

```bash
# Mutating commands: run in a lab or per approved change.
kubectl -n demo apply -f schema-migrate-job.yaml

# Inspect progress:
kubectl -n demo get job schema-migrate -o wide
kubectl -n demo describe job schema-migrate
kubectl -n demo get pods -l job-name=schema-migrate -o wide

# Wait for condition Complete; timeout does not mean auto-retry.
kubectl -n demo wait --for=condition=Complete \
  job/schema-migrate --timeout=300s
```

A Job can fail permanently (`Failed`), exceed `backoffLimit`, fail scheduling, miss a Secret, or violate policy. `wait --for=condition=Complete` may sit until timeout even after the Job enters `Failed`; on timeout, read `status.conditions`, Job Pods, logs, and Events for root cause. Never raise `--timeout` endlessly or delete a Job in production to re-run a non-idempotent migration.

A `Complete` Job also does not guarantee the migration **worked completely** if a script exited 0 erroneously or skipped a transaction commit. Rely on schema version markers/checksums inside the database and proper migration tools.

### 6.3. Avoid Triggering Uncontrolled Jobs on Every Reconcile

When Helm hooks or GitOps hooks run migration Jobs on sync, manage:

- **Idempotency:** re-runs must not duplicate DDL or corrupt data.
- **Concurrency:** prevent two releases/pipelines from executing migrations simultaneously unless safe.
- **Naming and retention:** govern how completed Jobs are retained or cleaned up; TTL controllers may delete finished Jobs.
- **Two-way compatibility:** can older Pods still serving during a rolling update read the new schema?
- **Rollback:** downgrading an app image does not automatically revert schemas or data.
- **Ownership:** clarify which controller creates/cleans Jobs; do not let cleanup hooks wipe durable audit evidence prematurely.

## 7. Storage and Scheduling: Avoid Deadlock Gates

### 7.1. A Pending PVC Is Not Always an Error

Example StorageClass:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
```

`csi.example.com` is a **placeholder**; this driver cannot function without a matching CSI provider. `WaitForFirstConsumer` defers volume binding/provisioning until the scheduler evaluates the consumer Pod to pick topology (zone/Node).

If a pipeline runs:

```bash
kubectl -n demo apply -f data-pvc.yaml
kubectl -n demo wait --for=jsonpath='{.status.phase}'=Bound \
  pvc/data-orders --timeout=180s
kubectl -n demo apply -f database-statefulset.yaml
```

it risks **self-inflicted deadlock**: the PVC stays un-Bound waiting for a Pod, while the pipeline blocks Pod creation waiting for the PVC to become Bound. Apply the PVC and consumer workload together per workflow, observe the scheduler/CSI, and then verify Pod/PVC and data. `Immediate` StorageClasses or static PVs behave differently; inspect the `StorageClass` and Events.

### 7.2. Three Stages to Verify

| Stage | Symptoms | What to Check |
| --- | --- | --- |
| **Provisioning/binding** | PVC `Pending`, `ProvisioningFailed`, `WaitForFirstConsumer` | StorageClass, PV matching, quotas, driver, scheduler, topology |
| **Attach** | PVC `Bound` yet Pod `FailedAttachVolume`, `Multi-Attach` | Old/new Node, CSI controller, backend, `VolumeAttachment` if used by driver |
| **Mount / I/O** | Pod `FailedMount` or starts then hits `Permission denied` | CSI node plugin, kubelet, filesystem/mount options, ACL/`fsGroup`, app I/O |

```bash
kubectl -n demo describe pvc data-orders
kubectl -n demo get pvc data-orders -o yaml
kubectl -n demo describe pod <database-pod>
kubectl get storageclasses
kubectl get csidrivers
kubectl get volumeattachments.storage.k8s.io
```

Not all CSI drivers create `VolumeAttachment` objects; do not treat their absence as a fault. For StatefulSets/RWO volumes on an `Unknown` Node, force-deleting Pods or force-detaching volumes risks dual-writer corruption—that is not how to "unblock a dependency." Protect data and follow fencing runbooks.

### 7.3. Nodes and Networking Are Real Prerequisites Too

Pods run only after the scheduler picks a suitable Node and kubelet/runtime/CNI/CSI finish setup. An API wait command cannot fix:

- Nodes lacking CPU/memory or hitting Pod/IP limits.
- Incompatible taints/tolerations, `nodeSelector`, affinity, or topology spread.
- PV node affinity conflicting with Pod placement.
- CNI failing to create the Pod sandbox.
- Image pull failures, missing Secrets, or registry rejections.
- CSI node plugins not scheduled on a new Node.

Use Events and `kubectl describe pod` to pinpoint **the exact unmet condition** instead of endlessly increasing pipeline timeouts.

## 8. Readiness, Startup, and Application-Level Dependency Connections

### 8.1. Kubernetes Cannot Tell If a Database Is Business-Ready Unless the App Reports It

Even after all manifests exist, an app may need time to open connection pools, load datasets, warm caches, or sync consumer offsets. **Readiness probes** signal whether the container can receive traffic per app contract; **startup probes** protect slow initializations; **liveness probes** detect wedged containers needing restarts.

| Probe | On Failure | Common Pitfall |
| --- | --- | --- |
| `startupProbe` | Above threshold, kubelet restarts container; suppresses liveness/readiness until passed | Threshold too small for slow-booting apps |
| `readinessProbe` | Pod excluded from standard Ready Service backends | Treating Ready as proof every business feature works |
| `livenessProbe` | Kubelet restarts container above threshold | Hard-coupling to external DB/network causing cluster-wide restart storms |

Do not assume "a script must wait on the database before creating the Deployment" in every case. If the app handles connection retry/backoff and implements honest readiness, the Deployment can be created early and Pods become Ready once dependencies stabilize. For **breaking schema migrations**, however, enforce explicit deployment gates and data plans.

### 8.2. Init Containers for Pre-Start Dependencies

Init containers run **before app containers in the same Pod**, useful for filesystem setup or preflight checks before launching the main process.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-with-init
  namespace: demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: example-with-init
  template:
    metadata:
      labels:
        app: example-with-init
    spec:
      initContainers:
        - name: wait-for-schema
          image: registry.example.com/db-checker:1.0
          args: ["--database=orders", "--timeout=90s"]
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
```

`db-checker` and its flags are placeholders, not a standard tool. Init containers must enforce **bounded timeouts/retries** and check the right condition; infinite loops stall Pods in `Init:...`. Never put exclusive schema migrations into an init container running across **every replica**, which invites races; use a Job or locked migration mechanism with clear ownership.

### 8.3. Avoid Fixed-Time Sleeps

Patterns like:

```bash
kubectl apply -f database.yaml
sleep 60
kubectl apply -f api.yaml
```

fail because:

- The database might need 5 seconds or 5 minutes.
- A permanently broken startup still "passes" after 60 seconds.
- `sleep` collects zero Events or conditions for diagnostics.
- Faster runtimes still waste fixed wait time.
- Node variance and cluster load make static timings unreliable.

Use explicit deadlines, observable verification conditions, and evidence-rich failures. A brief propagation pause for endpoints can supplement a runbook in narrow cases, yet **must never replace health signals**.

## 9. Service, EndpointSlice, Ingress, and HPA: Multi-Layered "Ready" Conditions

### 9.1. A Service Object Existing Does Not Mean Backends Exist

```bash
kubectl -n demo get service orders-api -o yaml
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Service selectors must match Pod labels; `port`/`targetPort` must align. EndpointSlices expose endpoints and conditions like `ready`, `serving`, and `terminating` where applicable. During rolling updates, terminating endpoints may keep draining existing connections (depending on dataplane/implementation), so scripts counting total EndpointSlice addresses alone do not verify backends are ready for new requests.

A reliable gate checks:

- Minimum count of **Ready** Pods per SLO.
- EndpointSlice showing matching endpoints in `ready`/`serving` state.
- Actual Service routing reaching the app from a representative client.
- NetworkPolicies, mesh sidecars, and DNS allowing traffic.
- Ingress/Gateway/LB continuing to route after endpoint changes.

### 9.2. Ingress/Gateway May Need Out-of-Cluster Reconciliation Time

An Ingress object is persisted by the Kubernetes API before the Ingress controller provisions or updates a cloud load balancer. Traffic still depends on DNS, TLS certs, annotations/rules, external health checks, and backend Services.

```bash
kubectl -n demo get ingress
kubectl -n demo describe ingress <ingress-name>
kubectl -n demo get service orders-api
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api
```

With Gateway API, matching CRDs and a Gateway controller are needed; `HTTPRoute.status.parents[].conditions` or Gateway conditions can report **Accepted/Programmed/ResolvedRefs** when supported by the controller. Yet `Programmed=True` does not prove external TLS/Internet/DNS paths succeed; test from an authorized client.

### 9.3. HPA Depends on Metrics and Scale Targets Without Waiting for Load

A HorizontalPodAutoscaler can be applied alongside a Deployment; API acceptance does not prove:

- `scaleTargetRef` points to an existing workload with a valid scale subresource.
- Resource, custom, or external metrics are flowing.
- CPU requests are defined as needed for utilization-based HPA.
- Nodes have capacity for Pods HPA adds.

```bash
kubectl -n demo get hpa
kubectl -n demo describe hpa orders-api
kubectl top pods -n demo
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

These commands fail if HPA, Metrics Server, or APIService is absent. Do not require `ScalingActive=True` immediately upon creation before metrics populate; monitor conditions across evaluation cycles. Ordering HPA after Deployment by filename never replaces verifying the metrics pipeline and scheduling headroom.

## 10. How Much Can Kustomize, Helm, and GitOps Solve?

### 10.1. Kustomize: Consistent Manifest Builder, Not a Workflow Engine

Kustomize manages bases/overlays, common labels, namespaces, patches, and transformations:

```yaml
# Illustrative kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - namespace.yaml
  - configmap.yaml
  - deployment.yaml
  - service.yaml
patches:
  - path: deployment-prod-patch.yaml
```

`kubectl apply -k ./overlays/prod` renders and applies manifests. The listing order in `resources` must never be treated as guaranteeing one resource is **ready** before the next. Kustomize structures and transforms YAML; it does not replace migration Jobs, readiness probes, CRD readiness, or runtime smoke tests.

```bash
# Preview output before applying without changing the cluster:
kubectl kustomize ./overlays/prod

# Use only after review and authorization:
kubectl apply -k ./overlays/prod
```

### 10.2. Helm: `--wait` Helps, Yet Does Not Mean "Everything Truly Works"

Helm charts group resources into releases with version-dependent readiness/wait mechanisms. In Helm 3, a common command is:

```bash
# Mutating command: only on approved releases/namespaces.
helm upgrade --install orders ./chart \
  -n demo \
  --wait \
  --wait-for-jobs \
  --timeout 10m
```

`--wait` waits on Kubernetes object readiness conditions as defined by Helm; `--wait-for-jobs` waits for Jobs to complete where supported. **Never infer that all CRDs, custom resources, external LBs, webhooks, DB schemas, or business logic are Ready** solely because Helm reported success. Verify exact semantics for your Helm version, especially across major releases.

Helm hooks such as `pre-install` and `pre-upgrade` can execute migration or bootstrap Jobs, with hook weights setting execution order. Yet:

- Hook resources have distinct lifecycles from ordinary release resources.
- A passing hook does not prove the migration is accurate or backward-compatible.
- Hook delete policies and fixed Job names can error on reruns.
- Helm rollback does not undo CRD migrations, database edits, or external side effects.
- Waiting on every Job in a chart deadlocks if a Job waits on a new app Deployment that Helm holds back until the Job finishes.

Never rely on hook weights alone to express every runtime dependency.

### 10.3. Argo CD: Sync Waves, Hooks, and Health

Argo CD sequences sync steps using **sync phases, sync waves, kinds, and names**, paired with per-resource health assessments. Example annotation:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

A typical pattern puts CRDs/namespaces in negative waves, operators next, then CRs/dependent workloads. However:

- **Sync order differs from readiness.** A wave acts as an effective gate only if Argo CD has a meaningful health assessment for resources in that wave and does not stall on resources lacking health signals.
- CRDs, CRs, and custom controllers may need **custom health checks** or resource-specific logic; never assume every CR defaults to accurate `Healthy` reporting.
- If webhooks or CRD discovery are not Ready yet, sync can fail regardless of wave numbering; handle bootstrap and API readiness properly.
- Argo CD provides sync options and hooks, yet never replaces functional tests or migration strategies.

Inspect Application sync **and** health status, the resource tree, Events, and controller logs when troubleshooting. `Synced` indicates desired manifests matched/applied—not that every workload meets SLOs.

### 10.4. Flux: Declaring Dependencies Across Kustomizations/HelmReleases

Flux declares dependencies across reconciliation objects like **Kustomizations** via `spec.dependsOn`, checking readiness via `healthChecks`, `wait`, or version-specific options. Example:

```yaml
# Illustrates Flux Kustomization structure; sourceRef/path must actually exist.
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: app-stack
  namespace: flux-system
spec:
  interval: 5m
  path: ./clusters/demo/app
  prune: true
  sourceRef:
    kind: GitRepository
    name: platform-config
  dependsOn:
    - name: platform-addons
  healthChecks:
    - apiVersion: apps/v1
      kind: Deployment
      name: orders-api
      namespace: demo
```

`dependsOn` references **other Flux Kustomizations**, not arbitrary YAML files, and does not automatically infer dependencies across individual CRs/Pods. Depending on Flux version and `HelmRelease` setups, understand differences between `Kustomization` Ready, `HelmRelease` Ready, and true app health. Circular or unhealthy dependencies block downstream reconciliation; document ownership and recovery paths clearly.

### 10.5. Comparing Tools and Mechanisms

| Tool / Mechanism | What It Excels At | What It Does Not Guarantee |
| --- | --- | --- |
| `kubectl apply` | Submitting desired state to the API | Controller completion and app serving |
| `kubectl wait` | Waiting on a specific object's condition/field | Whole-system health or external dependencies |
| `kubectl rollout status` | Tracking rollout of matching workloads | End-to-end traffic, DB/queue correctness |
| Kustomize | Structured manifest rendering/overlays | Runtime dependencies or health gates |
| Helm wait/hooks | Waiting on selected objects and ordering hook lifecycles | Arbitrary CRs/external dependencies; data rollbacks |
| Argo CD sync waves/health | Wave ordering and per-resource sync/health views | Health without custom checks; business SLOs |
| Flux `dependsOn`/`healthChecks` | Coordinating reconciliation/readiness across resource sets | Auto-inferred per-file ordering; out-of-cluster data |
| Init containers + probes | Pre-start Pod checks and traffic readiness | Cluster-wide exclusive migrations; distributed transactions |
| Job + `Complete` condition | One-shot tasks with completion tracking | Idempotency or data correctness without script verification |

**Pick tools per dependency layer** rather than forcing one mechanism to cover every condition type.

## 11. Condition-Driven Deployment Strategy

### 11.1. Multi-Gate Runbook Pattern

Sequence illustrated for a system with CRD/operator, database, migration, API, and Ingress. Not every service requires every step:

```mermaid
flowchart TD
    A["Review manifests, secret refs, permissions, and dependency DAG"] --> B["Create API prerequisites: Namespace, CRD, RBAC"]
    B --> C{"CRD Established / discovery / permissions valid?"}
    C -->|No| X["Stop; inspect API/webhook/RBAC errors"]
    C -->|Yes| D["Install controller/operator and needed resources"]
    D --> E{"Controller Ready and reconciling?"}
    E -->|No| X
    E -->|Yes| F["Apply database/PVC/consumer workload"]
    F --> G{"Database ready at I/O and connection layers?"}
    G -->|No| Y["Investigate scheduling/CSI/network/DB"]
    G -->|Yes| H["Run approved migration Job"]
    H --> I{"Job Complete and schema valid?"}
    I -->|No| Z["Halt API rollout; assess data"]
    I -->|Yes| J["Apply/rollout API + Service + routing"]
    J --> K{"Ready replicas, endpoints, ingress, smoke tests pass?"}
    K -->|No| W["Diagnose rollout/traffic; rollback/roll-forward"]
    K -->|Yes| L["Measure SLOs, record evidence, close"]
```

Real pipelines can apply independent branches **in parallel**. There is no need to wait for a ConfigMap to turn "Healthy" (since it lacks a health condition) before creating a Service. Enforce strict gates wherever failures corrupt data or block API startup.

### 11.2. Deadline and Error-Reporting Rules

For every gate, specify:

1. **Exact target resource:** namespace/name, reliable UID/generation, or selector.
2. **Condition:** condition type/status, Job `Complete`, available replicas, API response, EndpointSlice Ready, smoke test.
3. **Deadline:** grounded in SLOs and realistic startup bounds; never wait indefinitely.
4. **Failure diagnostics:** on timeout, collect status, Events, Pod logs, and controller logs per permissions.
5. **Action:** backoff retry for transient errors, halt rollout on config/data failures, escalate to the right owner.
6. **Idempotency:** re-running apply/sync produces no duplicate side effects.
7. **Rollback:** verify whether code, schemas, storage, and CRDs can safely downgrade.

A gate passing at time $t$ does not guarantee it stays healthy forever; controllers, Nodes, or dependencies can degrade immediately afterward. Applications still need **readiness probes, retry/backoff, graceful shutdown, and observability** even with gated CI/CD pipelines.

### 11.3. Illustrative Script and Safety Notes

A simple shell script can express checkpoints. This is an **operational pattern**, not a production-ready script: customize paths, timeouts, data policies, and permissions.

```bash
#!/usr/bin/env bash
set -euo pipefail

# Mutating commands; run only in an authorized lab/namespace.
kubectl apply -f namespace.yaml
kubectl apply -f widget-crd.yaml

# Wait for API registration if workloads depend on this CRD.
kubectl wait --for=condition=Established \
  crd/widgets.example.io --timeout=90s

kubectl apply -f operator.yaml
kubectl -n demo rollout status deployment/widget-operator --timeout=180s

kubectl apply -f database.yaml

# Do not wait for PVC Bound before Pod creation if StorageClass uses WaitForFirstConsumer.
kubectl -n demo rollout status statefulset/orders-db --timeout=300s

kubectl apply -f migration-job.yaml
kubectl -n demo wait --for=condition=Complete \
  job/schema-migrate --timeout=300s

kubectl apply -f app.yaml
kubectl -n demo rollout status deployment/orders-api --timeout=180s

# Run Service and Ingress smoke tests from an authorized client;
# only after passing all gates above is the change considered complete.
```

**Script limitations:** it does not verify live DB connectivity or schema correctness; `rollout status` on a StatefulSet does not replace I/O tests; it does not fail fast on `Job Failed` and omits cleanup on mid-flight failures. It also assumes operator/CRD apply here and no circular dependencies. In production, add error traps collecting evidence, idempotency, dry-run/diff, approvals, and rollback policies.

## 12. Diagnosing "Apply Succeeded Yet System Remains Unusable"

### 12.1. CR Reports `no matches for kind`

**Symptom:** CRD manifest applied cleanly, yet custom resource apply fails because kind/version is unrecognized.

**Isolate:** `kubectl get crd`, `describe crd`, `kubectl api-resources --api-group=...`, `Established`, API discovery cache, and served versions. Never rename files hoping to fix unpropagated API discovery.

**Resolution:** gate CRs behind CRD `Established` with bounded retries once discovery updates; verify exact `apiVersion` and CRD schema.

### 12.2. Deployment Available Yet App Cannot Reach Database

**Symptom:** `rollout status` passes, yet business requests return 500/timeout or logs report DB connection failures.

**Isolate:** does readiness check the DB? Check network/DNS/Secrets/IAM, database quorum/schema, and connection pools; compare Service requests against direct Pod endpoints if allowed.

**Resolution:** align readiness contracts and retries, add migration gates if needed, and run end-to-end tests. Never rely on longer sleeps or adding replicas.

### 12.3. Migration Job Unfinished While API Serves Traffic

**Symptom:** Job Pod is still running or Failed while the new app image becomes Ready and throws schema query errors.

**Isolate:** apply timestamps of Job vs. API, `Job.status.conditions`, migration logs, DB schema version, rolling-update sequence.

**Resolution:** halt incompatible rollout, protect data, enforce the `Job Complete` gate, and verify actual schema state; avoid deleting Jobs to blindly rerun non-idempotent migrations.

### 12.4. PVC Pending and Pipeline Waits Forever for Bound

**Symptom:** `WaitForFirstConsumer` StorageClass, PVC stuck `Pending`, workflow never creates StatefulSet because `kubectl wait` blocks on PVC.

**Isolate:** `volumeBindingMode`, PVC Events, presence of consumer Pod, scheduler/Node/PV topology.

**Resolution:** create the consumer Pod per design first, then verify scheduling and provisioning; never change StorageClass or force-create PVs merely to turn a gate green.

### 12.5. Service Exists with Empty Endpoints

**Symptom:** `kubectl get svc` looks normal, yet ClusterIP requests time out or proxies return 503.

**Isolate:** Service selector, Pod labels/Ready state, `targetPort`, EndpointSlice, topology, NetworkPolicy, CNI, and routing.

**Resolution:** wait for/fix Ready Pods, align selector/ports, test Service from a representative client; never treat "Service Created" as a traffic gate.

### 12.6. GitOps Reports Synced Yet App Fails

**Symptom:** Argo CD `Synced` or Flux Kustomization applied manifests, yet Pods are not Ready, CRs have not reconciled, or external LBs remain unprovisioned.

**Isolate:** health checks and readiness rules, sync waves/dependencies, custom CR conditions, operator logs, Nodes/CSI/Ingress.

**Resolution:** add tool-appropriate health checks/dependencies, business smoke tests, and rollout gates. Avoid re-syncing repeatedly without diagnosing unmet states.

### 12.7. Webhook Bootstrap Fails Closed

**Symptom:** applying Pods/Deployments/CRs fails with `failed calling webhook`, `no endpoints available`, or x509 errors while the webhook Deployment itself is not ready.

**Isolate:** Service/EndpointSlice, TLS CA bundle, selectors, `failurePolicy`, Namespace labels, RBAC, CNI/policies, admission activation order.

**Resolution:** follow the addon owner's bootstrap runbook ensuring webhook server and certs run before enforcing broad rules; never silently disable security admission.

### 12.8. HPA Object Exists Yet Replicas Do Not Scale

**Symptom:** HPA applied cleanly, yet `ScalingActive=False`, metrics unavailable, or added replicas stay `Pending`.

**Isolate:** Metrics Server/APIService, CPU requests, custom metrics adapter, scale target, min/max, stabilization windows, Pod scheduling, and node autoscaler.

**Resolution:** validate metrics pipelines and cluster capacity instead of lumping HPA errors with Deployment/Service creation simply because their files sit next to each other.

## 13. Controlled Practice: Building a Pipeline from Apply to Smoke Test

### 13.1. Lab Preparation

Use a dedicated namespace, a test app with a health endpoint, and a ConfigMap. To practice CRDs or PVCs, use only a sandbox cluster where creating CRDs/storage is authorized with appropriate backups. Never practice deleting PVCs or CRDs on clusters hosting real workloads.

Goals:

- Stand up resources from version-controlled manifests.
- Observe `apply` succeeding **before** Pods reach Ready.
- Wait on accurate controller conditions rather than fixed sleeps.
- Catch a Service lacking endpoints.
- Inject a reversible lab fault (e.g., wrong `targetPort`) and verify detection.
- Confirm smoke test succeeds after fixing the fault.

### 13.2. Capture Baseline

```bash
kubectl config current-context
kubectl get namespaces
kubectl -n demo get all
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
```

`kubectl get all` does not actually list **all resource types** (ConfigMaps, Secrets, PVCs, CRDs/CRs are often excluded); query relevant kinds explicitly.

### 13.3. Apply and Observe Transitions

After reviewing Section 4 manifests and substituting a real lab image:

```bash
# Mutates cluster; run only in an authorized lab:
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

# Inspect state:
kubectl -n demo get deployment,replicaset,pods,service -o wide
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo rollout status deployment/orders-api --timeout=180s
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Watch the milestones: Deployment stored by API, ReplicaSet/Pods created, Pods Scheduling/Pulling/Started, Ready flipping true, EndpointSlice populated. A single apply returns well before these complete.

### 13.4. Inject a Small Fault to Practice Choosing Gates

In the lab, intentionally set Service `targetPort` to differ from container port (or use a mismatched selector), then observe:

- `kubectl apply` still succeeds because fields are schema-valid.
- Deployment still reports Ready if Pod internal readiness passes.
- EndpointSlice may show Ready addresses while traffic hits the wrong port, or be empty if selector mismatched.
- Service smoke test fails.

Fix the manifest in source control, re-apply, and repeat. Takeaway: **deployment conditions and functional traffic tests complement each other**—neither catches every dependency failure alone.

### 13.5. Test Result Report

| Gate | Evidence to Record | Result |
| --- | --- | --- |
| API accepted | Apply output, persisted objects | Pass / Fail |
| Controller observed | `generation` / `observedGeneration` if present | Pass / Fail / N/A |
| Deployment ready | Rollout status, ready/available replicas | Pass / Fail |
| Service routing | Selector, EndpointSlice, matching ports | Pass / Fail |
| End-to-end request | HTTP/gRPC smoke test from lab client | Pass / Fail |
| Job if present | `Complete` condition, migration marker | Pass / Fail / N/A |
| Storage if present | PVC, CSI events, I/O test | Pass / Fail / N/A |
| Error handling | Timeout captures Events/logs and owner | Pass / Fail |

Never mark `Pass` for unobserved gates or unreliable health signals; record `N/A` or `Not Verified` with a reason.

## 14. Design Pitfalls and Operational Checklists

### 14.1. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`00-` file finished applying, so controllers finished creating resources." | Apply only submits desired state; controllers reconcile asynchronously |
| "`kubectl apply` returning 0 means the app is healthy." | Requires real conditions and functional smoke tests |
| "Namespace/Service exist, so Pods will definitely run." | Pods still depend on scheduler, Nodes, CNI, CSI, images, Secrets, probes |
| "Use `kubectl wait --for=condition=Ready` for every kind." | Kinds use different conditions/phases; several lack `Ready` |
| "PVCs must be Bound before creating StatefulSets." | `WaitForFirstConsumer` often requires the consumer Pod before binding |
| "Helm `--wait` replaces all smoke tests." | Helm does not understand DB logic, custom CRs, or real ingress paths |
| "Argo CD Synced means end-to-end service readiness." | Sync covers desired state; health checks and functional tests are separate |
| "Kustomize `resources` list is a dependency DAG." | Kustomize renders overlays; it has no runtime dependency engine |
| "Adding `sleep 60` fixes race conditions." | Fixed delays cannot distinguish slow startups from permanent errors |
| "Job object exists means migration finished." | Must verify `Complete` and actual schema/data state |
| "Service has a ClusterIP, so backends are Ready." | Verify selector/EndpointSlice/Pod Ready and real traffic |
| "Deployment Available proves operator reconciles CRs." | Still depends on RBAC, watch/cache sync, webhooks, and CR status |
| "`ownerReferences` is a dependency wait mechanism." | `ownerReferences` serves ownership and garbage collection, not readiness |
| "Kubernetes provides cluster-wide transactions across manifests." | Resources reconcile independently; there is no atomic multi-object commit |

### 14.2. Pre-Deployment Checklist

1. **Scope:** cluster, namespace, owner, and impacted resources identified?
2. **Configuration source:** manifest/overlay/chart/GitOps revision version-controlled, reviewed, and diffed?
3. **Hard prerequisites:** Namespace, CRD/versions, RBAC, webhooks/certificates, and Secret refs valid?
4. **Dependency graph:** which resources just need to exist, which must be Ready, and which depend on external systems?
5. **Gates:** does each dependency have a readable signal (condition/phase/`observedGeneration`, Job, EndpointSlice, smoke test)?
6. **Deadlocks:** any circular waits involving PVC `WaitForFirstConsumer`, Jobs waiting on new apps, webhook bootstrap, or Secret controllers?
7. **Timeouts/retries:** bounded deadlines, backoff, distinction between transient/permanent failures, and evidence collection?
8. **Data safety:** migrations idempotent, PVCs protected from accidental deletion, backups/rollbacks ready?
9. **Rollout:** replicas, readiness/startup/liveness probes, PDBs, autoscalers, Node capacity, and traffic transitions right?
10. **Verification:** app tested from real clients, data and SLIs checked after controllers report Healthy?
11. **Handover:** clear owners confirming each gate and resolving unmet gates?

## 15. Self-Check Questions

1. Why do filenames `01-namespace.yaml`, `02-deployment.yaml` fail to guarantee the Deployment is Ready before the Service is created?
2. Distinguish API accepted, controller observed, controller-reported condition, and functional readiness.
3. Why inspect both `metadata.generation` and `status.observedGeneration` when waiting on status after a `spec` update?
4. When is `kubectl wait --for=condition=Established` an appropriate gate, and why is it insufficient to prove an operator processed a CR?
5. With a `WaitForFirstConsumer` StorageClass, how can a pipeline create a deadlock by waiting for PVC `Bound` before creating Pods?
6. A migration Job is applied but not yet `Complete`. Can you immediately roll out the API using the new schema? What conditions govern that decision?
7. Why does waiting for Pod Ready not replace testing requests through Service and Ingress?
8. Even when using Helm `--wait` and `--wait-for-jobs`, which dependencies still require separate verification?
9. How do Argo CD sync waves and Flux `dependsOn` differ from numerically ordered filenames?
10. If an API hits transient dependency failures, when should you use init containers, startup/readiness probes, retry/backoff, or pipeline gates? Explain each case.
11. Why is `ownerReferences` not a readiness mechanism?
12. A Service selector is wrong while the Deployment is Available; which gate catches it early and what evidence should you collect?
13. When a webhook with `failurePolicy: Fail` has no endpoints, why can installation order deadlock the entire bootstrap?
14. What conditions should you check for a custom resource if its controller does not expose a `Ready` condition?
15. Why do applications still need retry logic and graceful shutdown after deployment even when CI/CD enforces thorough gates?

**Desired outcome:** learners view manifests as **a graph of resources and conditions**, not a sequential list of files. Kubernetes persists desired state and controllers, the scheduler, kubelet, and add-ons reconcile asynchronously; thus distinguish **object exists → controller observed → condition met → real functionality works**. Effective dependency management selects the right gate per resource type, prevents deadlocks, enforces timeouts and evidence-backed troubleshooting, and always verifies the live service post-deployment.

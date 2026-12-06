# Helm Overview and the Boundary Between Chart Packaging and Kubernetes Mechanisms

> **Chapter:** Manifest Management
>
> **Scope:** Understand Helm as a tool for packaging, parameterizing, and managing Kubernetes manifest releases; distinguish Helm's role from the API server, Deployment/ReplicaSet controllers, scheduler, kubelet, Services, RBAC, autoscaling, and other controllers. Practice building, rendering, installing, updating, and verifying a chart in a lab cluster following desired-state principles and safe operations.

## 1. Why Use Helm When YAML and kubectl Already Exist?

Even a simple service can require multiple Kubernetes resources:

- **Deployment** defines the Pod template, replica count, resources, probes, and rollout strategy.
- **Service** provides a stable endpoint reaching ready Pods.
- **ConfigMap/Secret** stores non-sensitive configuration or protected credentials.
- **Ingress/Gateway** exposes access endpoints for clients.
- **ServiceAccount/RBAC** defines workload permissions.
- **HPA/PDB/NetworkPolicy/PVC** add autoscaling, disruption budgets, network restrictions, and storage.

If **dev**, **staging**, and **production** environments share nearly identical manifests while differing in images, replicas, hostnames, and resources, copying entire YAML directories creates duplicated configurations that are hard to keep synchronized.

**Helm** solves **packaging, template rendering, parameterized values, and release history management**. Instead of writing several near-identical Deployments, teams can build a **chart** containing manifest templates and supply environment-specific **values**.

However, Helm **does not become the controller running Pods**. Once Helm submits manifests to the Kubernetes API, Kubernetes controllers and components turn those declarations into live state.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain **chart**, **template**, **values**, **release**, **revision**, chart version, and app version.
2. Describe the flow **Helm render → Kubernetes API → controller reconcile → workload Ready**.
3. Use core Helm commands to lint charts, install, upgrade, inspect history, roll back, and uninstall safely.
4. Distinguish a **Deployed Helm release** from actual Deployment, Service, and SLI availability.
5. Identify key boundaries involving CRDs, hooks, RBAC, Secrets, ownership, drift, HPA, and GitOps.
6. Design a manifest validation pipeline and practice with a small chart in a lab namespace.

## 2. What Does Helm Do and Not Do?

~~~mermaid
flowchart TD
    C["Chart: Chart.yaml, values.yaml, templates"] --> H["Helm CLI / Helm SDK"]
    V["Environment values + --set"] --> H
    H --> M["Rendered Kubernetes manifests"]
    M --> API["Kubernetes API Server"]
    API --> ETCD["API state persisted"]
    API --> CTRL["Deployment / ReplicaSet / EndpointSlice / HPA controllers"]
    CTRL --> SCH["Scheduler picks nodes"]
    SCH --> K["Kubelet + container runtime"]
    K --> P["Pods run, probes, container status"]
    P --> API
    CTRL --> API
    H --> REL["Helm release / revision metadata"]
    REL -. "Referenced by Helm on upgrade/rollback" .-> H
~~~

**Distinguishing two lifecycles:**

- **Helm command lifecycle:** begins when running install/upgrade/rollback or when a GitOps/automation system invokes Helm. Helm renders and sends changes to the Kubernetes API, recording release results and history per its storage mechanism.
- **Kubernetes lifecycle:** controllers, the scheduler, and kubelet continuously observe and reconcile state. They keep running **even after the Helm command finishes**.

If a Pod is deleted after installation, the **ReplicaSet controller** creates the replacement Pod; Helm does not need to be running. If a Deployment reports missing replicas because nodes lack CPU, Helm does not add nodes automatically; adequate scheduling capacity or an autoscaler is required.

### Responsibility Boundary Table

| Task | Helm | Kubernetes / Other Components |
| --- | --- | --- |
| Package reusable manifest sets | **Yes:** chart | API server only stores valid resources |
| Use values to vary images/replicas per environment | **Yes:** renders templates | Admission/API validates objects; controllers execute |
| Submit Deployments and Services to the cluster | **Yes:** install/upgrade | API server accepts requests per RBAC/admission |
| Ensure deleted Pods are recreated to maintain count | **Does not run continuous reconcile loop** | ReplicaSet/Deployment controller |
| Select nodes and run containers | No | Scheduler, kubelet, container runtime |
| Load-balance Service to healthy backends | No | EndpointSlice controller, kube-proxy/CNI/eBPF datapath |
| Scale on CPU/custom metrics | Can **package HPA** | HPA controller and metrics pipeline |
| Back up/restore data in PVCs/databases | Not by default | CSI/DB backup or dedicated DR systems |
| Store Helm release change history | **Yes**, via storage driver | Deployment/ReplicaSet maintain separate revisions with different semantics |
| Guarantee HTTP latency/SLO | No | Application, dependencies, operations/monitoring |
| Continuously fix drift after every Git change | **Not done by Helm CLI alone** | GitOps operator/automation if deployed |

Helm can be **driven continuously by a GitOps controller**, in which case the **GitOps controller** is the actor reconciling against Git/OCI sources; do not confuse that with a standalone Helm CLI invocation acting as an ongoing controller.

## 3. Core Concepts

### Chart

A **Chart** is a structured package containing metadata, default values, and templates to produce a set of Kubernetes resources. A chart can live in a directory, be packaged as an archive, or be distributed via a chart repository or OCI registry.

### Values

**Values** are configuration inputs passed into templates. For example:

~~~yaml
replicaCount: 3
image:
  repository: registry.example.org/shop/checkout-api
  tag: "1.4.2"
service:
  port: 80
resources:
  requests:
    cpu: "300m"
    memory: "256Mi"
  limits:
    memory: "768Mi"
~~~

Templates use Helm expressions to inject those values into the right Deployment/Service fields. **Values are render inputs**, not a standalone Kubernetes API object stored in the cluster. Changing values requires **a release action** before cluster resources change.

### Release

A **Release** is a specific **instance installed or managed by Helm** from a chart with concrete configuration, identified by a **release name** and namespace. The same chart can produce multiple releases, such as **checkout-dev** in dev and **checkout-prod** in production.

A release is not a Pod, Deployment, or Service. It is a **Helm-level** management entity tied to the released set of Kubernetes resources.

### Revision

A **Release revision** counts versions of a release recorded by Helm across release operations. **A Helm revision is not identical to a Deployment revision**:

- Helm revisions describe the history of a **release**.
- Deployment revisions are used by Kubernetes during rollouts across ReplicaSets/Pod templates.
- A chart contains multiple resources; one Helm upgrade can modify a Deployment, ConfigMap, and Service together.
- An out-of-band change outside Helm can change a Deployment without **creating a Helm revision**.

### Chart Version, appVersion, and Image Digest

~~~yaml
apiVersion: v2
name: checkout-web
description: Illustrative chart for checkout application
type: application
version: 0.2.0
appVersion: "1.4.2"
~~~

- **version:** the **chart package** version; used to manage and distribute template structural changes and default values in an appropriate versioning format.
- **appVersion:** metadata describing the application version; **does not automatically determine which image is deployed** unless templates/charts explicitly reference it.
- **image tag/digest:** used in Pod templates by the runtime to pull images. In production, pinning immutable digests helps prevent tag overwrites.

For example, chart version 0.2.0 might package image 1.4.2, and chart version 0.2.1 might update only `readinessProbe` while keeping image 1.4.2. Never treat one generic "version" variable as having identical semantics across all layers.

## 4. Chart Directory Structure

A small Helm chart can be structured as follows:

~~~text
checkout-web/
├── Chart.yaml
├── values.yaml
├── values.schema.json       # optional: schema validating values
├── .helmignore              # optional: excludes files from packaging
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── _helpers.tpl          # optional: shared template helpers
│   └── NOTES.txt             # optional: post-install instructions
├── crds/                     # optional: CRDs handled specially
└── charts/                   # resolved chart dependencies
~~~

Key components:

| Path | Role |
| --- | --- |
| **Chart.yaml** | Chart metadata, chart version, and declared dependencies |
| **values.yaml** | Default values used for rendering |
| **templates/** | Templates generating Kubernetes YAML from values, release context, and template functions |
| **templates/_helpers.tpl** | Defines shared helpers/templates; not a standalone resource |
| **values.schema.json** | Validates structure/types of values against a declared schema |
| **crds/** | CRDs with special lifecycle handling; not processed by Helm as normal templates |
| **charts/** | Dependency charts downloaded/packaged per Helm mechanisms |
| **Chart.lock** | Records resolved dependency versions/digests when dependency locking is used |

Not every chart needs all of these items. The principle is to **keep template expressions simple, resource ownership clear, and values governed by a clear contract**. A chart packed with hundreds of complex conditionals can be harder to maintain than layered manifests with controlled validation.

## 5. Building a Sample Chart: Values → Deployment and Service

Suppose we want to package a simple web application called **hello-web**. This example is **for lab use**, with no Secrets or database connections. All files below are created on the learner's **practice workstation**, not as a production change.

### 5.1. Chart.yaml

~~~yaml
apiVersion: v2
name: hello-web
description: Chart for learning Helm and Kubernetes reconciliation
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

### 5.2. values.yaml

~~~yaml
replicaCount: 2
image:
  repository: nginx
  tag: "1.27-alpine"
  pullPolicy: IfNotPresent
service:
  port: 80
resources:
  requests:
    cpu: "50m"
    memory: "64Mi"
  limits:
    memory: "256Mi"
~~~

The tag here is illustrative; replace it with a valid image allowed in your lab registry. For production, govern images with digests and your organization's supply-chain workflow.

### 5.3. templates/deployment.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}-hello-web
  labels:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
    app.kubernetes.io/managed-by: {{ .Release.Service | quote }}
spec:
  replicas: {{ .Values.replicaCount }}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ .Chart.Name | quote }}
      app.kubernetes.io/instance: {{ .Release.Name | quote }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: {{ .Chart.Name | quote }}
        app.kubernetes.io/instance: {{ .Release.Name | quote }}
    spec:
      containers:
        - name: web
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          imagePullPolicy: {{ .Values.image.pullPolicy }}
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
~~~

**Expression explanation:**

- **.Release.Name**: release name passed at install/upgrade. Installing release **demo** creates Deployment **demo-hello-web**.
- **.Chart.Name**: chart name from `Chart.yaml`.
- **.Values.replicaCount**: reads replica count from values.
- **quote**: wraps rendered strings in quotes for consistent labels/strings.
- **toYaml**: serializes a values structure into YAML.
- **nindent 12**: inserts a newline and indents by 12 spaces for `resources`; YAML nested inside a container must match the exact indentation level.
- **{{-**: trims preceding whitespace; inspect rendered output to ensure misplaced trims do not corrupt YAML structure.

**Selector note:** labels inside **spec.selector.matchLabels** on a Deployment must remain stable once the resource exists. If changing release naming or helper labels alters the selector on the same Deployment, Kubernetes will reject updates because selectors are immutable. Stabilize helpers and naming conventions before long-term chart adoption.

### 5.4. templates/service.yaml

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}-hello-web
  labels:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
  ports:
    - name: http
      port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
~~~

The Service selector targets Pods of the **matching release** using the `instance` label; two releases of the same chart will not accidentally cross-wire backends if labels are preserved properly. When Pods are not Ready, EndpointSlice and the Kubernetes datapath govern which backends receive traffic; Helm does not inspect individual connections or replace Service functionality.

### 5.5. Rendered Manifest Form

When run with release name **demo**, the chart produces YAML manifests equivalent to:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-hello-web
  labels:
    app.kubernetes.io/name: "hello-web"
    app.kubernetes.io/instance: "demo"
    app.kubernetes.io/managed-by: "Helm"
spec:
  replicas: 2
  # ... selector, Pod template, image nginx:1.27-alpine, resources ...
---
apiVersion: v1
kind: Service
metadata:
  name: demo-hello-web
spec:
  type: ClusterIP
  # ... selector app.kubernetes.io/instance=demo, port 80 ...
~~~

This snippet is **abbreviated for explanation**, not a complete manifest for `kubectl apply`; inspect actual output with **helm template**.

Key takeaway: the API server sees **ordinary Deployments and Services**. It does not care whether you wrote them with `Chart.yaml` and `values.yaml`. Those resources undergo Kubernetes API validation, admission, and reconciliation like any other manifest.

## 6. Understanding Context and Values Precedence

Helm supports multiple value sources, typically **values.yaml**, additional files via **-f/--values**, and CLI overrides via **--set**, **--set-string**, or equivalent flags.

Example environment configuration files:

~~~yaml
# values-staging.yaml
replicaCount: 2
image:
  tag: "1.4.2-rc1"
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    memory: "512Mi"
~~~

~~~yaml
# values-prod.yaml
replicaCount: 4
image:
  tag: "1.4.2"
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    memory: "1Gi"
~~~

Render with:

~~~bash
helm template checkout ./checkout-web \
  --namespace shop \
  -f values-prod.yaml
~~~

**Common values precedence rules:**

- Default values in **values.yaml** form the baseline; subsequent **-f** files override earlier ones in order (later files take higher precedence for the same field).
- **--set** overrides matching fields; when preserving string types like tags with special characters or leading zeros, consider **--set-string**.
- **Map** structures merge according to Helm rules; **lists/arrays** are typically replaced on override rather than merged element-by-element as you might expect.
- **null**, empty, and missing values can cause templates or merges to behave unexpectedly; never generalize from one trivial example.
- Key names in templates must match values exactly; typos yield empty/default values or render errors depending on the expression.

**Review principle:** always save and inspect the **rendered manifests** for the target environment. Reading `values-prod.yaml` alone is never enough to know what final Kubernetes resources will look like.

### Controlling Data Types and Inputs

Many Helm bugs stem from YAML supporting multiple types: numbers, booleans, strings, lists, and maps. For example:

~~~yaml
image:
  tag: "1.4"
feature:
  enabled: true
service:
  port: 8080
~~~

In templates, image tags should be handled as **strings**, ports as **integers**, and feature flags as **booleans**. Never use sloppy expressions that coerce everything into strings. Every Kubernetes field has its own schema and constraints.

To catch invalid values early, add **values.schema.json**:

~~~json
{
  "$schema": "https://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["replicaCount", "image"],
  "properties": {
    "replicaCount": {
      "type": "integer",
      "minimum": 1,
      "maximum": 20
    },
    "image": {
      "type": "object",
      "required": ["repository", "tag"],
      "properties": {
        "repository": {"type": "string", "minLength": 1},
        "tag": {"type": "string", "minLength": 1},
        "pullPolicy": {"type": "string"}
      }
    }
  }
}
~~~

Schema validation checks only declared fields against those constraints; this example **does not** cover Service, resources, or full image semantics. Schemas catch bad values before API calls, yet **do not replace Kubernetes validation**, admission policies, or application testing.

## 7. Helm CLI: Release Management Operations

Commands below use illustrative chart/release names. Never run them against production namespaces without authorization and an approved change plan.

| Command | Purpose | What to Verify |
| --- | --- | --- |
| **helm lint ./chart** | Checks chart structure and some template/values issues | Does not prove resources are accepted by the target cluster |
| **helm template release ./chart** | Renders manifests locally | Does not apply resources; output may include Secrets |
| **helm package ./chart** | Packages chart for distribution | Version, dependencies, artifact provenance |
| **helm dependency build ./chart** | Rebuilds dependencies from `Chart.lock` when applicable | Chart sources, checksums/digests, locked versions |
| **helm install release ./chart** | Installs a new release | Namespace, RBAC permissions, cluster capacity, resource conflicts |
| **helm upgrade release ./chart** | Updates an existing release | Diff, supplied values, immutable resources, rollout |
| **helm upgrade --install release ./chart** | Upgrades if present, installs if absent | Useful in pipelines, not a continuous controller |
| **helm status release** | Views Helm release metadata status | Does not measure application SLOs |
| **helm history release** | Lists release revisions | Distinguish from Deployment revisions |
| **helm get values release** | Shows stored values for the release | Data may be sensitive; restrict permissions |
| **helm get manifest release** | Shows stored manifests for the release | May differ from live objects if drift occurred |
| **helm rollback release REVISION** | Re-deploys state from an earlier revision | Does not automatically roll back DB data or external side effects |
| **helm uninstall release** | Removes Helm-managed release resources per semantics | May delete live serving resources; CRDs and retained objects require special handling |

### Rendering Before Deploying

~~~bash
helm lint ./hello-web
helm template demo ./hello-web --namespace helm-lab
~~~

**helm template** outputs local YAML for fast review. It does not prove:

- That the target cluster's Kubernetes API supports all **apiVersion/kind** pairs.
- That admission policies/RBAC allow creating those resources.
- That images can actually be pulled on cluster nodes.
- That Pods can schedule with enough CPU/memory/PVCs/IPs.
- That probes reach Ready or the app meets SLOs.

You can validate against a **lab/staging** API server by piping rendered manifests to server dry-run, if permissions and environment permit. **Create the `helm-lab` namespace in the lab cluster first** (as shown in the install instructions), because dry-run does not create the target namespace:

~~~bash
helm template demo ./hello-web --namespace helm-lab |
  kubectl apply --dry-run=server -n helm-lab -f -
~~~

This sends requests to the API server for dry-run validation/admission and can be rejected by RBAC. Some webhooks do not support dry-run, or CRDs must be installed beforehand. **Do not treat dry-run as guaranteed safe across every custom webhook/extension**, because poorly designed custom hooks may still trigger side effects outside the API. Verify cluster permissions, scope, and policies first.

### Installing, Updating, and Verifying

~~~bash
kubectl create namespace helm-lab

helm install demo ./hello-web \
  --namespace helm-lab

helm status demo --namespace helm-lab
helm get values demo --namespace helm-lab
helm get manifest demo --namespace helm-lab

kubectl -n helm-lab get deployment,service,pods -o wide
kubectl -n helm-lab get endpointslice \
  -l kubernetes.io/service-name=demo-hello-web
~~~

Once manifests reach Kubernetes, the **Deployment controller and kubelet** manage Pod lifecycles. If a chart lacks readiness probes or uses the wrong Service selector, Helm may mark the release deployed while users still cannot reach the app.

### Upgrading and Revisions

~~~bash
helm upgrade demo ./hello-web \
  --namespace helm-lab \
  --set replicaCount=3

helm history demo --namespace helm-lab
kubectl -n helm-lab rollout status deployment/demo-hello-web
kubectl -n helm-lab get pods -o wide
~~~

After upgrading, do not look only at revision numbers: verify desired Pod counts, Ready Pods, EndpointSlices, and SLIs. CLI **--set** flags can affect stored values reused on subsequent runs depending on upgrade flags; in pipelines, pass **versioned values sets** and explicitly control reset/reuse behavior instead of relying on implicit stored state.

### Waiting for Rollout and Rollback

~~~bash
helm upgrade demo ./hello-web \
  --namespace helm-lab \
  --set replicaCount=3 \
  --wait --timeout 5m

helm history demo --namespace helm-lab
# Replace REVISION with an actual reviewed prior revision
helm rollback demo REVISION --namespace helm-lab
~~~

**--wait** instructs Helm to wait for readiness conditions on tracked resources per command/version semantics; Jobs may require flags like **--wait-for-jobs**. It **does not prove HTTP SLOs** or business transactions succeed.

**--atomic** can auto-clean up failed installs or roll back failed upgrades where supported by Helm, and typically implies waiting. However, it cannot undo out-of-cluster changes, completed data migrations, hook side effects, or PVC/database mutations. Maintain tested **timeouts and rollback/mitigation plans**.

## 8. Where Is Helm Release State Stored and Who Can Read It?

In Helm 3, release metadata is stored by default as **Secrets** in the release's namespace, tracking release revisions per the configured storage driver. Environments can configure alternative backends such as ConfigMaps or SQL; never assume every installation uses the same driver.

Consequences:

1. Release name and namespace determine the management scope of most Helm commands. Always confirm **the right Kubernetes context and namespace**.
2. Anyone authorized to read release storage can inspect **stored manifests and values**, including sensitive data if embedded by the chart.
3. Deleting release metadata by mistake complicates future Helm upgrades/rollbacks even though Deployments/Services keep running.
4. Backing up GitOps manifests or chart artifacts **does not always restore full release history**; define a rebuild/re-adoption strategy.
5. Never pass plaintext passwords, tokens, or private keys in **values.yaml** or **--set** CLI flags, as they can appear in shell history, CI logs, release metadata, or debug output.

### Secrets in Helm

A chart can generate **Secret** resources, yet Helm is not a secret manager and does not rotate or protect sensitive payloads at rest. Design options include:

- Using an approved external secrets operator/secret manager so the chart only references provisioned Secrets.
- Using encrypted/sealed secret workflows or a secret-aware pipeline with strict access controls.
- Minimizing sensitive material inside release manifests and render logs.
- Scoping RBAC per release namespace; avoid granting broad **get/list secrets** to everyone merely to view Helm status.

**Never run `helm template --debug` in public CI environments if values contain secrets.** Even local-only rendering can leak Secret contents if printed to terminals or build artifacts.

## 9. Kubernetes RBAC and Chart Installation Permissions

Helm sends API requests using the identity authenticated by the active context/kubeconfig or integration. If a chart attempts to create a ClusterRoleBinding that the current identity lacks permission for, the API server returns **Forbidden**. Helm **never bypasses RBAC** merely because a resource is inside a chart.

### Common Risks

- Third-party charts may include **ClusterRoles, ClusterRoleBindings, webhooks, CRDs**, or other cluster-scoped resources even when `--namespace` is specified.
- A namespace flag does not automatically sandbox **cluster-scoped** resources.
- Hooks or Jobs inside a chart may run under privileged ServiceAccounts and perform external actions.
- Charts using the **lookup** template function can read cluster data at render time if allowed; review chart sources and pipeline privileges carefully.
- Storing a release in one namespace does not prove all created resources stay inside that namespace.

**Safety policy:** review rendered manifests, RBAC rules, container images, hooks, CRDs, external endpoints, and chart provenance before approving install/upgrade in critical environments.

### Checking Permissions Before Making Changes

~~~bash
kubectl config current-context
kubectl auth can-i create deployments -n helm-lab
kubectl auth can-i create services -n helm-lab
kubectl auth can-i create clusterroles
kubectl auth can-i create customresourcedefinitions
~~~

**yes/no** results apply only to the current identity. Do not grant `cluster-admin` to a pipeline when a chart only creates Deployments and Services in a fixed namespace. Separate cluster-scoped operations into a controlled platform pipeline when genuinely needed.

## 10. CRDs, CRs, and Operators: Why Helm Does Not Replace Controllers

A **CustomResourceDefinition (CRD)** extends the Kubernetes API with a new resource type. A **Custom Resource (CR)** is an instance of that type. An **Operator/controller** is the process executing reconciliation logic for custom resources.

Helm can **package CRDs and CRs**, yet cannot turn a CR into a Deployment, database, or cloud resource without a running controller.

Example:

~~~yaml
apiVersion: databases.example.org/v1
kind: DatabaseCluster
metadata:
  name: checkout-db
  namespace: shop
spec:
  replicas: 3
~~~

If the **DatabaseCluster** CRD is registered while its operator is not running, the Kubernetes API stores the object **without any logic to provision the database**. Kubernetes does not natively understand what `replicas: 3` on a custom resource should do.

### Special Lifecycle of the `crds/` Directory

In Helm 3, CRDs placed under **crds/** receive special handling:

- On initial chart install, Helm can install CRDs before regular templates so the API recognizes the new resource type.
- Files inside **crds/** are not processed as Go templates like files in **templates/**.
- Helm **does not automatically upgrade or delete CRDs in `crds/`** during standard `upgrade`/`uninstall` commands; this design choice protects custom resource data from accidental deletion.
- CRDs may require dedicated workflows for schema upgrades, version transitions, conversion webhooks, and backups before changing versions.

**Do not expect `helm upgrade` on an operator chart to automatically upgrade CRD schemas.** If a vendor chart provides extra Jobs or manual manifests for CRD upgrades, check the exact version instructions.

### Related Risks

| Scenario | Why Dangerous | Mitigation |
| --- | --- | --- |
| Installing a CR before its CRD exists | API rejects unknown kind/group | Enforce ordering: CRD → controller → CR |
| Incompatible CRD upgrade with stored CRs | Schema/conversion errors; controller cannot parse data | Plan migration, compatibility, and backups |
| Uninstalling operator while leaving CRDs/CRs | No controller left to reconcile; data remains | Evaluate ownership and separate lifecycle |
| Deleting a CRD manually | Can cascade-delete every CR of that kind | Execute only via approved procedure with backup/restore |
| Controller fails while Helm release stays Deployed | CR fails to converge despite healthy Helm status | Monitor operator health, conditions, and child resources |

For critical extensions, many organizations separate charts for **platform CRDs/operators** from **application charts creating CRs**, enabling clear permissions, testing, and upgrade sequencing.

## 11. Helm Hooks, Jobs, and Side Effects

Helm supports **hooks** such as `pre-install`, `post-install`, `pre-upgrade`, `post-upgrade`, `pre-delete`, and `test`, depending on configuration. Hooks are commonly Kubernetes Jobs or other resources carrying hook annotations.

Example lab hook Job:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: "{{ .Release.Name }}-check-config"
  annotations:
    "helm.sh/hook": pre-install,pre-upgrade
    "helm.sh/hook-delete-policy": before-hook-creation,hook-succeeded
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - "echo checking deployment config"
~~~

This example **only illustrates hook annotations**, without performing real configuration checks. In production, hook Jobs often run database migrations, check dependencies, or provision resources.

**Beware of side effects:**

- A **database migration** may not be reversible if a Helm upgrade fails.
- A hook can finish successfully before the new Deployment becomes Ready; track each step's result separately.
- Hook resources follow distinct lifecycles and cleanup policies; do not assume `helm uninstall` deletes every Job ever created.
- Re-running a non-idempotent hook can duplicate side effects.
- Hooks lacking appropriate timeouts/retries can stall or fail upgrades.
- A hook's ServiceAccount holding elevated permissions must be reviewed like any production workload.

**Helm rollback is not a database rollback.** For schema changes, design **backward-compatible / expand-and-contract** migrations and separate data recovery plans rather than expecting chart rollbacks to undo schema mutations.

### Helm Test

Charts may include **helm test** hooks, typically Jobs running post-install checks. `helm test` executes only test hooks defined in the chart; if none exist, it **does not synthesize HTTP or SLO checks**. Combine it with probes, synthetic transactions, and operational metrics.

## 12. Dependencies and the Chart Supply Chain

A chart can depend on other charts, such as an application chart declaring a shared dependency. Helm manages dependencies in **Chart.yaml**, downloads/packages them via **helm dependency update/build**, and tracks them in **Chart.lock**.

Simple dependency declaration example:

~~~yaml
apiVersion: v2
name: checkout-stack
type: application
version: 0.3.0
dependencies:
  - name: redis
    version: "19.0.0"
    repository: "https://charts.example.org"
    condition: redis.enabled
~~~

The URL and version above **are placeholders**, not verified repositories or releases. In real systems, use trusted chart sources and verify compatibility and distribution permissions.

### What Must Be Controlled

1. **Chart source:** repository/OCI registry, publish permissions, and artifact mutability.
2. **Version lock:** commit `Chart.lock` and verify downloaded artifacts; avoid overly broad version ranges for production releases.
3. **Chart provenance/signature:** apply signing/verification and trust policies; HTTPS downloads alone do not guarantee content review.
4. **Image provenance:** a trusted chart can still reference untrusted images or mutable tags.
5. **Subchart values:** overriding dependency settings uses nested structures; avoid assuming root keys apply to subcharts.
6. **Licensing/CVEs:** evaluate vulnerabilities, support lifecycles, and licenses across the chart, container images, and bundled operators.
7. **RBAC/CRD/hooks:** dependency charts can introduce permissions or hooks unseen if you inspect only top-level values.

**Do not bundle a production database inside an application chart solely for single-command convenience** if the database has a separate lifecycle, backup schedule, permission model, and upgrade window. Packaging together does not mean they should be operated or upgraded atomically.

## 13. How Do Helm, kubectl apply, Kustomize, and GitOps Differ?

| Tool / Mechanism | Key Characteristics | Boundaries |
| --- | --- | --- |
| **kubectl apply** | Applies resource manifests to Kubernetes API per apply semantics | Does not package charts or maintain release history like Helm |
| **Kustomize** | Composes bases/overlays and patches YAML without Helm Go templating | Does not track release history like Helm CLI |
| **Helm** | Charts, Go templating, values, dependencies, release revisions, hooks | CLI does not continuously reconcile against Git |
| **GitOps controller** | Watches declarative sources and reconciles cluster per policy | Can invoke Helm/Kustomize to render; must configure ownership/prune/health |
| **Kubernetes controllers** | Reconcile runtime objects and cluster infrastructure per spec | Do not choose chart/manifest versions on the application team's behalf |

A system can combine them:

~~~mermaid
flowchart LR
    G["Git: chart version + values"] --> O["GitOps controller"]
    O --> H["Helm render / release actions"]
    H --> API["Kubernetes API"]
    API --> C["Kubernetes controllers"]
    C --> W["Pods / Services / volumes"]
    C --> API
    O -. "Poll/watch source and reconcile drift" .-> API
~~~

**Do not assume every GitOps tool behaves identically:** some manage releases via Helm storage directly, while others use Helm only to render manifests before applying resources; ownership and pruning strategies differ. Before deploying, clarify **exactly which actor manages live resources**, and avoid letting two controllers fight over the same field without an ownership agreement.

### How Does Drift Happen?

Suppose a Helm chart sets **replicaCount: 3**, while HPA scales the Deployment to **6** under CPU load.

- If installed once with Helm CLI, Helm does not continuously force replicas back to 3; HPA scales freely per policy.
- On the next Helm upgrade, if templates always emit **spec.replicas: 3**, the release action may reset replicas or conflict with HPA depending on update/ownership semantics.
- If a GitOps controller continuously reconciles that field, HPA and GitOps can **oscillate** with conflicting desired counts.

**Good design:** charts should support an autoscaling mode that **omits `spec.replicas` when HPA owns scaling**, or configure diff-ignore/field-ownership rules consistent with tool semantics and an explicit contract. Test how charts, HPA, and GitOps interact in staging.

### Mutating Webhooks and Live vs. Manifest Differences

Admission webhooks can inject annotations, sidecars, securityContext, or default values after Helm renders. Kubernetes also applies defaulting and normalization. Consequently:

~~~text
Manifest rendered from chart
    ≠ always byte-for-byte identical to
Live resource fetched via kubectl get -o yaml
~~~

This is not necessarily dangerous drift. Distinguish **fields owned by Helm/GitOps**, fields added by admission/Kubernetes, and fields owned by other controllers. Blind full-YAML text comparisons produce false alarms.

## 14. Safe Release Lifecycle: From Pull Request to SLO Tracking

A minimal Helm chart workflow should include these validation layers:

~~~mermaid
flowchart TD
    A["Change chart / values in Git"] --> B["Review changes, images, dependencies, permissions"]
    B --> C["helm lint + schema validation"]
    C --> D["helm template with environment values"]
    D --> E["Diff + YAML/Kubernetes policy checks"]
    E --> F["Deploy to staging, run tests"]
    F --> G["Approve per change policy"]
    G --> H["Controlled production install/upgrade"]
    H --> I["Monitor Deployment/Pod/Service/SLIs"]
    I --> J{"Acceptance criteria met?"}
    J -->|Yes| K["Record release / close change"]
    J -->|No| L["Mitigation/rollback with data assessment"]
~~~

### Key Validation Gates

**Before render**

- Confirm chart source, pinned version, app image digest, and license/security review.
- Confirm environment values match target namespace, release name, DNS hostname, and resource requests/limits.
- Inspect chart dependencies, schemas, and new defaults that could alter deployments unintentionally.
- Review RBAC/ServiceAccount permissions, hooks, and CRDs.

**After render**

- Inspect all generated YAML resources; check for cluster-scoped objects and sensitive Secrets.
- Verify **immutable Deployment selectors**, Service `targetPort`/labels, readiness/liveness probes, storage topology, and HPA ownership.
- Diff against current manifests/releases using appropriate tooling. **helm diff** is an optional plugin if installed and trusted, not a built-in default in every environment.
- Validate against your Kubernetes version/API; if using server-side dry-run, run only against approved clusters.

**During deployment**

- Choose appropriate RollingUpdate strategy, `maxSurge`/`maxUnavailable`, and node capacity.
- Ensure PDBs, topology spread/affinity, and ResourceQuotas do not stall Pod surges.
- Specify **timeouts**, wait behavior, and rollback/mitigation mechanisms where applicable.
- Sequence migrations, CRDs/operators, and external resources in tested order.
- Maintain traceable release history and build artifacts while protecting sensitive data.

**After deployment**

- Check **helm status/history**, plus Deployment available replicas, Ready Pods, and EndpointSlices.
- Measure HTTP/gRPC error rates, p95/p99 latency, throughput, synthetic transactions, and SLOs.
- Monitor HPA, CPU throttling/OOMKilled, PVC/mount errors, NetworkPolicies, and egress DNS if impacted.
- On failure, isolate root cause across app/node/control plane/Helm hook before blindly rolling back.
- Record change milestone, chart/image versions, test evidence, and approver.

**Critical warning:** a Helm release status of **Deployed** reports only Helm's release management outcome. It never guarantees sufficient backend capacity or that user transactions satisfy SLOs.

## 15. Common Helm Failures and Diagnostics

### Template Render Errors

Symptom:

~~~text
Error: YAML parse error on hello-web/templates/deployment.yaml
~~~

Common causes: broken indentation, template expressions emitting null/wrong types, missing keys, or whitespace trimming merging two lines together.

Troubleshooting:

~~~bash
helm lint ./hello-web
helm template demo ./hello-web --namespace helm-lab --debug
~~~

**Never print manifests containing Secrets to unprotected terminals/CI logs.** Inspect the template and values at the reported line; inspect the rendered YAML, not just the raw template expression.

### Permission Errors on Install

Symptom:

~~~text
Error: ... is forbidden: User ... cannot create resource ...
~~~

This is an authorization/admission response from the **Kubernetes API**, not proof that Helm lacks support for the kind. Read the rejected resource, namespace, and verb; compare against current RBAC/policies and grant least privilege through approved workflows.

### Conflicting Resource Name or Owned by Another Release

Symptom: Helm cannot adopt an existing Service/Deployment because ownership metadata does not match.

**Never delete production resources merely to make `helm install` succeed.** Identify who manages the existing resource (`kubectl`, another Helm release, GitOps, operator) and whether live traffic or data depends on it. Adopting or transferring ownership must follow an approved plan tested in staging.

### Chart Renders Validly Yet Pods Stay Pending

The root cause is usually outside Helm syntax:

- Scheduler reports **Insufficient cpu/memory/ephemeral-storage**, taints, or topology spread/affinity mismatch.
- Unbound PVC or volume node affinity in a different zone.
- `ImagePullBackOff` due to registry, credentials, egress, TLS, or disk issues.
- Failing `readinessProbe`, app crashes, or `OOMKilled`.

Kubernetes diagnostics:

~~~bash
kubectl -n helm-lab get deployment,replicaset,pods -o wide
kubectl -n helm-lab describe deployment demo-hello-web
kubectl -n helm-lab get events --sort-by=.lastTimestamp
kubectl -n helm-lab describe pod POD_NAME
~~~

### Upgrade Blocked by Immutable Resources

For instance, changing a **Deployment selector** or other immutable attribute on an existing resource. The API server rejects the update; changing chart values alone cannot patch an immutable field in place.

Choose an evaluated option:

1. **Keep selectors/identities stable** in the chart.
2. Create a new resource under a distinct name and shift traffic safely if architecture permits.
3. Plan data/traffic migration—never delete active PVCs or Services just to bypass validation.

### Pending Release or Stuck Hook

When a release gets stuck in **pending-install/pending-upgrade/pending-rollback** or a hook Job fails:

- Inspect **helm status**, **helm history**, and Kubernetes Jobs/Pods/Events.
- Check whether another Helm run is active, holding a release lock, or a hook Job has not finished.
- Never manually delete release metadata Secrets to "unlock" before understanding the consequences.
- For data migrations, check partial side effects before rolling back the chart.
- Recover per approved release and data runbooks instead of retrying upgrades blindly.

### Drift Between Helm Manifests and Live Resources

Run:

~~~bash
helm get manifest demo --namespace helm-lab
kubectl -n helm-lab get deployment demo-hello-web -o yaml
kubectl -n helm-lab get service demo-hello-web -o yaml
~~~

Compare meaningful fields while accounting for defaulting, admission, status, and `managedFields`. If HPA or GitOps owns a field, do not treat every difference as drift to overwrite.

## 16. Lab: Packaging, Deploying, and Updating a Chart

**Objective:** observe firsthand how Helm **renders/manages releases** separately from how Kubernetes **orchestrates Pods**. Execute only in a lab/staging cluster or authorized namespace. Never put production credentials/Secrets into practice charts.

### Part A — Prepare the Chart

On a practice machine with Helm and kubectl, create the **hello-web** directory containing the four files from Section 5:

~~~text
hello-web/Chart.yaml
hello-web/values.yaml
hello-web/templates/deployment.yaml
hello-web/templates/service.yaml
~~~

You could run `helm create hello-web` for a default scaffold and trim unneeded templates, though note Helm's scaffold **differs from** the four minimal files above. To match this lesson's outputs, create the exact four files shown.

Before touching the cluster:

~~~bash
helm lint ./hello-web
helm template demo ./hello-web --namespace helm-lab
~~~

Questions: how many objects are rendered? What are the Deployment/Service names, replica count, image, and selectors? Why is no Kubernetes object of kind **Chart** created from `Chart.yaml`?

### Part B — Install Release in a Dedicated Namespace

~~~bash
kubectl create namespace helm-lab
kubectl config current-context

helm install demo ./hello-web \
  --namespace helm-lab \
  --wait --timeout 5m

helm status demo --namespace helm-lab
helm history demo --namespace helm-lab

kubectl -n helm-lab get deployment,service,pods -o wide
kubectl -n helm-lab get endpointslice \
  -l kubernetes.io/service-name=demo-hello-web
~~~

**Expected:** Helm tracks release **demo**, Kubernetes creates the matching Deployment and Service, and the Deployment spawns Pods matching `replicaCount`. If images cannot pull or nodes lack capacity, Helm `--wait` will time out; read Events and fix root causes rather than increasing timeouts endlessly.

### Part C — Observe Kubernetes Reconciling After Helm Exits

In the lab namespace, grab a real Pod name and **delete one Pod managed by the Deployment**:

~~~bash
kubectl -n helm-lab get pods -o wide
kubectl -n helm-lab delete pod POD_NAME
kubectl -n helm-lab get pods -w
~~~

Replace **POD_NAME** with an actual Pod name solely in the lab namespace.

**Expected:** ReplicaSet/Deployment controllers spin up a replacement Pod to maintain **replicaCount: 2**. No Helm process is running during this recovery. Compare **helm history** before and after: deleting a Pod and letting controllers self-heal **does not create a new Helm release revision**.

If the new Pod stays Pending, inspect scheduling, image pull, and Events. Deleting a Pod directly does not fully simulate node/zone loss and does not test PDBs or voluntary eviction.

### Part D — Change Values and Upgrade

From the initial chart, run:

~~~bash
helm upgrade demo ./hello-web \
  --namespace helm-lab \
  --set replicaCount=3 \
  --wait --timeout 5m

helm history demo --namespace helm-lab
helm get values demo --namespace helm-lab
kubectl -n helm-lab rollout status deployment/demo-hello-web
kubectl -n helm-lab get pods -o wide
~~~

**Expected:** Helm records a new revision, `Deployment.spec.replicas` becomes 3, and Kubernetes controllers launch a third Pod. This is a **desired-state change via Helm**, distinct from self-healing in Part C.

Question: if the third Pod is Pending due to insufficient node CPU, does the fault lie in **requests values**, scheduling/capacity, or Helm templates? What evidence is needed before deciding whether to reduce replicas or add nodes?

### Part E — Inspect History and Roll Back in the Lab

~~~bash
helm history demo --namespace helm-lab
# Replace OLD_REVISION with an actual prior revision number from history
helm rollback demo OLD_REVISION \
  --namespace helm-lab \
  --wait --timeout 5m

kubectl -n helm-lab get deployment demo-hello-web
kubectl -n helm-lab get pods -o wide
helm history demo --namespace helm-lab
~~~

Rolling back to the initial config returns replicas to 2 if that was saved in the prior revision. Note that **rollback creates a new release revision in history**, rather than rewinding Pods/Deployments byte-for-byte back in time. If a chart has migrations or Secret side effects, rollback scope is limited.

### Part F — Lab Cleanup

~~~bash
helm uninstall demo --namespace helm-lab
kubectl -n helm-lab get deployment,service,pods
kubectl delete namespace helm-lab
~~~

Delete the namespace only when **helm-lab** was created exclusively for this lab and holds nothing else to retain. `helm uninstall` **is not a universal safe cleanup for all data**: charts with PVs/PVCs, `resource-policy: keep`, CRDs, or external resources require separate lifecycle management. This lab chart omits PVCs and CRDs to keep cleanup simple.

## 17. Case Study: Helm Upgrade Succeeds Yet Checkout Still Fails

**Hypothetical scenario:** the platform team maintains chart **checkout-web**. After updating production values, the pipeline runs `helm upgrade` cleanly and reports release status = **Deployed**. Yet HTTP 503 errors spike and p99 latency degrades.

**Evidence:**

1. The updated chart hardcoded **replicaCount: 3**, whereas HPA had scaled `checkout-api` to 8 under peak load; the upgrade temporarily reset replicas downward.
2. The new version's **readinessProbe** returned OK before database connection pools were fully warmed up; Kubernetes routed traffic to Pods before the app could handle the load.
3. Nodes had capacity for new Pods, so basic rollout and Kubernetes readiness succeeded while throughput fell short of SLOs.
4. Dashboards tracked only **helm status** and Deployment `availableReplicas`, missing HTTP error rates/latency aligned with release timestamps.

**Investigation steps:**

- Compare **helm history/get values/get manifest** against live Deployment and HPA state.
- Inspect endpoint readiness, logs/traces, connection pools/CPU/memory, and request rates.
- Separate errors across **Helm render/upgrade**, **HPA field ownership**, and **application behavior**.
- If mitigating or rolling back, check whether any irreversible DB migrations or external data changes occurred.
- Update the chart to support autoscaling without continuously overwriting `replicas`, fix readiness checks, and add synthetic checks to release gates.

**Lesson:** "Helm reports Deployed" is only one release workflow signal. **Service availability must be proven through Kubernetes status and user SLIs**, avoiding conflicts between template values and runtime controllers.

## 18. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Treating Helm as a 24/7 Pod controller | Misdiagnosing why Pods crash or stay Pending | Distinguish Helm CLI from Kubernetes reconcilers |
| Treating chart version as image/app version | Hard to trace what actually runs | Track chart version, `appVersion`, and image digest separately |
| Copying one chart per environment and hand-editing output YAML | Drift and hard-to-review changes | Manage chart + values in Git; review rendered manifests |
| Reviewing values only without checking template output | Missing RBAC/CRD/hook or extra resources | Run `helm template` + policy validation |
| Treating `helm lint` as proof the app is ready | Pods still hit `ImagePullBackOff`, NotReady, or 503 | Verify API, rollout, readiness, and SLOs |
| Putting passwords in values and `--debug` logs | Leaked secrets in CLI, release metadata, artifacts | Use secret manager / secure pipelines |
| Assuming `--namespace` isolates every chart resource | Charts can still create ClusterRoles/CRDs | Inspect cluster-scoped objects and permissions |
| Assuming `helm uninstall` deletes/restores all data | CRDs, external resources, PVs have independent lifecycles | Plan data lifecycle and ownership separately |
| Expecting `helm upgrade` to auto-upgrade CRDs in `crds/` | New schemas are not applied | Manage CRD upgrades through dedicated procedures |
| Using chart rollback to undo DB migrations | Data/schema left inconsistent | Backward-compatible migrations + backup/DR |
| Running non-idempotent hooks | Duplicate side effects on retries/rollbacks | Design hooks, timeouts, lifecycles, and runbooks carefully |
| Letting Helm and HPA/GitOps both manage replicas | Oscillating scale, lost capacity | Define field ownership and chart autoscaling modes |
| Changing Deployment selectors across chart versions | API rejects immutable-field updates | Keep selectors stable or run controlled migrations |
| Reading `helm get manifest` as live cluster state | Misses drift, admission mutations, runtime status | Compare against `kubectl get` and Events |
| Failing to lock chart dependencies | Builds vary silently over time | Lock versions/digests and verify provenance |
| Installing third-party charts without auditing permissions | Cluster-wide privilege or side-effect risks | Audit rendered manifests, RBAC, hooks, and images |
| Seeing Ready Pods without checking SLIs | Users still hit errors or high latency | Run synthetic tests and monitor post-deploy metrics |
| Deleting a Pod to test Helm rollback | Confuses ReplicaSet self-healing with release history | Test Pod deletion separately from upgrade/rollback |

## 19. Production Acceptance Checklist for Helm

**Chart and reproducibility**

- Chart has valid structure, clear versioning, locked dependencies, and controlled artifact sources.
- Per-environment values are versioned and reviewed; schemas catch critical input mistakes.
- Image tags/digests, resource requests/limits, topology, probes, and labels are stable.
- Templates render Kubernetes resources with accurate names, scopes, selectors, ports, and `securityContext`.

**Security and governance**

- ServiceAccounts/RBAC, Secrets, CRDs, hooks, cluster-scoped objects, and chart provenance audited.
- Release metadata/values do not leak secrets; namespace and release-state read permissions are restricted.
- Chart does not claim ownership over resources or fields owned by HPA, GitOps, or other controllers.

**Deployment and lifecycle**

- `helm lint`/`template` and validation executed with actual target environment values.
- Changes include diffs, rollout plans, surge capacity, timeouts, and rollback/mitigation procedures.
- CRD/operator/DB migrations have dedicated upgrade/recovery plans rather than relying blindly on Helm rollback.
- Releases and rendered manifests are archived; procedures exist for pending releases, hook failures, and CRD/PV retention on uninstall.

**Kubernetes and user availability**

- Deployment Ready/Available, Service EndpointSlices, HPA/PDB, scheduler, and kubelet behave as desired.
- Application SLIs (errors, latency, throughput, transactions) monitored throughout releases.
- On-call/runbooks distinguish template, RBAC/admission, Pod/node/network/storage, and dependency failures.
- Upgrade, rollback, Pod loss, Pending state, and ownership drift tested in staging.

**Closing principle:** Helm is a **packaging and release layer for Kubernetes configuration**, enabling manifest reuse and release history management. **Kubernetes controllers are the runtime mechanism maintaining desired state**; security, data integrity, availability, autoscaling, and SLOs must still be engineered and verified at their respective layers. A sound workflow combines reviewed Helm charts, observed Kubernetes reconciliation, and acceptance criteria grounded in real service impact.

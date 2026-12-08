# Helm, Rollbacks, and Handling Failed Rollouts on Alibaba Cloud ACK

> **Chapter:** Kubernetes Deployment and Operations
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Deploying applications on Alibaba Cloud spanning accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, and events; building secure, scalable, observable, and cost-controlled infrastructure.

A team builds `course-api` in Spring Boot, pushes the container image to Alibaba Cloud Container Registry (ACR), and runs it on **Container Service for Kubernetes (ACK)**. Release v1 serves learners normally. The team deploys v2 via Helm, yet new Pods fail to reach `Ready` because of a wrong health check path. Operators see `helm upgrade` fail, old Pods still running, and a new revision added to release history. The immediate question is: **what is broken—Helm, the Kubernetes Deployment, the app, ALB, or the database—and how do you roll back without losing data or breaking configuration?**

**Helm** versions the *set of Kubernetes resources* belonging to an application. The **Kubernetes Deployment controller** executes ReplicaSet and Pod replacements. **ACK/ALB Ingress** routes user traffic to eligible Pods. **Rolling back a release** does not automatically roll back database transactions, OSS objects, PersistentVolumes, or changes outside the chart. A safe release strategy understands each boundary clearly.

**Scope:** Focuses on stateless Deployments on ACK Managed/Pro using Helm and `kubectl`, illustrated with Spring Boot + ACR + ALB Ingress. StatefulSets, CRDs/operators, database-embedded charts, Helm hooks, and GitOps require additional evaluation against their respective documentation. Cluster names, URLs, image digests, ARNs, namespaces, and example values are hypothetical; never apply them to production without approval.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `Chart`, `Release`, `Revision`, `values.yaml`, `templates`, `Deployment`, `ReplicaSet`, and `Pod`.
2. Use `helm lint`, `helm template`, `helm install`, `helm upgrade`, `helm history`, `helm status`, `helm get`, and `helm rollback` appropriately.
3. Distinguish **Helm 3 `--atomic`** from **Helm 4 `--rollback-on-failure`**, as well as `--wait` and `--timeout`.
4. Configure RollingUpdate, `maxSurge`, `maxUnavailable`, readiness/liveness/startup probes, and graceful termination.
5. Diagnose failed rollouts via `kubectl rollout status`, `describe`, `events`, `logs --previous`, `helm status`, and `helm history`.
6. Choose between rolling back a **Helm release** vs. a **Kubernetes Deployment**, understanding why revisions differ across the two systems.
7. Identify what **cannot auto-rollback**: database migrations, CRDs, hooks/Jobs, data mutations, PVCs, and retained resources.
8. Design CI/CD pipelines with quality gates, immutable container images, least-privilege RAM/RBAC, SLO monitoring, and cost cleanup.
9. Practice injecting a controlled readiness failure in a lab namespace, recovering, and verifying post-rollback state.

## 2. Path from Source Code to User Request

```mermaid
flowchart LR
    Git["Git: chart + code + values"] --> CI["CI: unit/integration tests\nscan + build image"]
    CI --> ACR["ACR: immutable image\nby digest"]
    CI --> Helm["Helm: install / upgrade\nrelease + revision"]
    Helm --> API["ACK Kubernetes API"]
    API --> D["Deployment controller"]
    D --> RS["ReplicaSets"]
    RS --> Pod["Spring Boot Pods"]
    ALB["ALB Ingress + Controller\nlistener / server group"] --> Svc["Kubernetes Service"]
    Svc --> Pod
    User["HTTPS Users"] --> ALB
    Pod --> RDS["RDS private endpoint"]
    Pod --> OSS["OSS via RAM role / RRSA"]
```

In ACK, an application chart does not provision every networking component on its own:

- **ACR** stores images, tags, and digests. Kubernetes needs pull permissions and network reachability to the registry.
- **Helm** renders templates and submits resources to the Kubernetes API, storing release metadata/history in the cluster.
- **Deployment** creates a new ReplicaSet and swaps old Pods according to its strategy.
- **Service** selects Pods via label selectors and provides stable internal discovery.
- **ALB Ingress Controller** syncs Ingress/AlbConfig to ALB server groups; ALB target health can lag behind Pod readiness.
- **RDS/OSS** hold out-of-release data; switching Helm revisions never rewinds external data.

`helm upgrade` succeeding only means the chart met Helm's configured wait criteria—**it does not prove** all API endpoints, payments, file uploads, or business migrations work. Add health checks **plus** smoke/integration tests and observability beyond the deploy step.

## 3. Essential Helm Vocabulary

| Concept | System | Example | Meaning |
|---|---|---|---|
| **Chart** | Helm | `course-api` | Package of templates, default values, metadata, dependencies |
| **`values.yaml`** | Helm | `replicaCount: 3` | Input values rendered into Go templates |
| **Release** | Helm | `course-api` in `courses` | One Helm-managed installation of a chart |
| **Release revision** | Helm | `1, 2, 3, 4` | Historical chart configs from install/upgrade/rollback |
| **Release status** | Helm | `deployed`, `failed`, `pending-upgrade`, `superseded` | State of the Helm operation |
| **Deployment** | Kubernetes | `deployment/course-api` | Controller managing replicas and rolling updates |
| **ReplicaSet** | Kubernetes | `course-api-abc123` | Pod group for a specific Pod template version |
| **Deployment revision** | Kubernetes | Annotation `deployment.kubernetes.io/revision` | Deployment revision counter, distinct from Helm revision |
| **Pod** | Kubernetes | `course-api-abc123-xyz` | Container runtime unit with readiness/liveness |
| **Service/Ingress** | Kubernetes/ACK | `svc/course-api`, `ingress/course-api` | Routing layer directing traffic to backends |
| **Hook Job** | Helm/Kubernetes | `pre-upgrade` migration | Lifecycle task that may leave persistent side effects |
| **History/rollback** | Helm | `helm history`, `helm rollback` | Inspecting and reverting chart releases |

### 3.1. Helm Release Revisions Differ from Deployment Revisions

Suppose Helm release `course-api` has:

```text
Helm REVISION 1 → Deploys image v1, Deployment revision 1
Helm REVISION 2 → Changes Service annotations; Deployment Pod template unchanged
Helm REVISION 3 → Deploys image v2, Deployment revision 2
Helm REVISION 4 → Rolls chart back to REVISION 1 content; Deployment revision increments again
```

**Never pass a REVISION from `kubectl rollout history` into `helm rollback`.** `helm history` tracks **release** revisions; `kubectl rollout history` tracks **Deployment** revisions. Their numbers diverge.

### 3.2. Helm Is Not a Continuous Controller Like GitOps

`helm upgrade` applies manifests at invocation time. Afterward, Deployment and other controllers maintain state. If someone edits a resource directly with `kubectl edit`, Git/chart values drift from live state, and the next Helm upgrade may overwrite that manual edit.

When **Argo CD, Flux, or ACK Application Center** continuously reconciles releases, a manual CLI rollback can be **re-overwritten with the broken Git commit** by the GitOps controller. Always update the authoritative source of truth (Git/HelmRelease/ApplicationSet) owned by your controller.

## 4. Helm 3 vs. Helm 4: Flag Differences to Remember

**As of November 2026, Helm 4 has been released.** ACK and Alibaba Cloud docs still contain Helm 3 installation instructions, so never copy flags across major versions without checking.

| Action | Helm 3 | Helm 4 |
|---|---|---|
| Check client | `helm version` | `helm version` |
| Upgrade release | `helm upgrade RELEASE CHART` | `helm upgrade RELEASE CHART` |
| Wait for resources | `--wait` | `--wait`, with wait strategy; `--wait` defaults to `watcher` |
| Auto-rollback failed upgrade | **`--atomic`** | **`--rollback-on-failure`** |
| Wait for Hook Jobs | `--wait-for-jobs` with `--wait` | `--wait-for-jobs` with appropriate wait strategy |
| Timeout | `--timeout 5m` (or tailored) | `--timeout 5m` (or tailored) |
| Inspect history | `helm history` | `helm history` |
| Manual rollback | `helm rollback RELEASE REVISION` | `helm rollback RELEASE REVISION` |
| Dry run | `--dry-run=client/server` per command | `--dry-run=client/server` per command |

Helm 3 `--atomic` implicitly enables `--wait` and attempts to revert the release if the upgrade fails. Helm 4 replaces `--atomic` with `--rollback-on-failure`, which per Helm 4 docs uses the `watcher` wait strategy by default. **Do not pass `--atomic` in Helm 4 examples**, as that flag no longer exists there.

**Both flags only roll back Helm-managed Kubernetes resources to the previous successful release**; neither reverses database schemas, written data, hook side effects, overwritten mutable image tags, retained PVCs, or ACK control-plane upgrades.

**Important on initial install:** On a brand-new install with no prior successful revision, "rolling back to the previous successful revision" does not apply like an upgrade. Plan `helm install --wait` and fresh-install cleanup/retry procedures separately.

## 5. Essential Helm Commands Before Deploying

| Command | Purpose | Caveat |
|---|---|---|
| `helm lint CHART` | Checks chart metadata and basic template errors | Does not replace live cluster verification |
| `helm template RELEASE CHART -f values.yaml` | Renders YAML **locally** | Does not catch RBAC, admission, quota, or API errors |
| `helm install --dry-run=client` | Client-side install simulation | Output may expose Secrets |
| `helm upgrade --dry-run=server` | Server-side validation with API connectivity | Does not persist release, though template `lookup` may query live objects |
| `helm list -n NS` | Lists releases | Add `--all` to see failed/pending releases |
| `helm status RELEASE -n NS` | Shows release status and notes | Does not measure full business health |
| `helm history RELEASE -n NS` | Lists Helm revisions/statuses | Truncated by `history-max` retention |
| `helm get values RELEASE -n NS` | Prints release input values | May contain sensitive parameters |
| `helm get manifest RELEASE -n NS` | Prints applied Kubernetes YAML | May contain Secret contents |
| `helm get hooks RELEASE -n NS` | Prints hook templates | Hook side effects persist across rollbacks |
| `helm upgrade` | Updates a release | Check major version and rollback flags |
| `helm rollback RELEASE N` | Reverts chart config to revision N | Does not roll back external data planes |
| `helm test RELEASE` | Runs chart test hooks | Verifies only authored tests, not full system smoke tests |

**Protect secrets:** `helm template` and `--dry-run --debug` can print rendered Kubernetes Secrets. Use `--hide-secret` where supported and never upload secret-containing output to CI logs or tickets. Because Helm stores release records in the cluster (typically as Secrets), restrict read access with RBAC and encryption at rest.

## 6. Designing a Sample Chart for Spring Boot

A minimal chart structure illustrating file contents **inside this lesson** (without creating workspace files outside assigned Markdown):

```text
course-api/
├── Chart.yaml
├── values.yaml
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── serviceaccount.yaml
│   └── tests/
│       └── test-readiness.yaml
└── values-staging.yaml     # optional, zero secrets
```

### 6.1. `Chart.yaml`

```yaml
apiVersion: v2
name: course-api
description: Spring Boot course API deployed on Alibaba Cloud ACK
type: application
version: 0.1.0
appVersion: "1.0.0"
```

- `version` is the **chart version**, bumped when templates or values change.
- `appVersion` is **application version metadata**; it does not auto-select container images unless referenced by templates.
- **Helm release revisions** increment separately on install/upgrade/rollback.
- `apiVersion: v2` is the Helm 3+ chart schema; do not confuse it with Deployment `apps/v1`.

### 6.2. `values.yaml` (Zero Credentials)

```yaml
replicaCount: 3

image:
  repository: registry.ap-southeast-1.aliyuncs.com/demo/course-api
  # Replace with real ACR image digest (64 hex chars):
  digest: "sha256:REPLACE_WITH_APPROVED_IMAGE_DIGEST"

serviceAccount:
  name: course-api

service:
  type: ClusterIP
  port: 80
  targetPort: 8080

rollout:
  maxSurge: 1
  maxUnavailable: 0
  progressDeadlineSeconds: 240
  minReadySeconds: 10

probes:
  startupPath: /actuator/health/liveness
  readinessPath: /actuator/health/readiness
  livenessPath: /actuator/health/liveness

resources:
  requests:
    cpu: 250m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi

terminationGracePeriodSeconds: 45
```

**Values are lab-sized:** measure actual CPU/RAM/GC, startup time, QPS, and peak load before production. Replace the digest placeholder prior to deploy. Pin **immutable digests** instead of `:latest` so rollbacks pull the exact original image bytes.

### 6.3. `templates/deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  labels:
    app.kubernetes.io/name: course-api
    app.kubernetes.io/instance: {{ .Release.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  revisionHistoryLimit: 10
  progressDeadlineSeconds: {{ .Values.rollout.progressDeadlineSeconds }}
  minReadySeconds: {{ .Values.rollout.minReadySeconds }}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: {{ .Values.rollout.maxSurge }}
      maxUnavailable: {{ .Values.rollout.maxUnavailable }}
  selector:
    matchLabels:
      app.kubernetes.io/instance: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: course-api
        app.kubernetes.io/instance: {{ .Release.Name }}
    spec:
      serviceAccountName: {{ .Values.serviceAccount.name }}
      terminationGracePeriodSeconds: {{ .Values.terminationGracePeriodSeconds }}
      containers:
        - name: course-api
          image: "{{ .Values.image.repository }}@{{ .Values.image.digest }}"
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: {{ .Values.service.targetPort }}
          startupProbe:
            httpGet:
              path: {{ .Values.probes.startupPath }}
              port: http
            periodSeconds: 5
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: {{ .Values.probes.readinessPath }}
              port: http
            periodSeconds: 5
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: {{ .Values.probes.livenessPath }}
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
```

This template renders cleanly once Chart/values are complete. Images must include `/bin/sh` for the shell `preStop` hook, and Spring Boot must expose Actuator probes. On shell-less distroless images, replace `preStop` with a supported handler or `SIGTERM`/drain design rather than assuming `sleep` works.

**Zero-disruption prerequisites:** Nodes must hold spare capacity for the surge Pod (`maxSurge: 1`), probes must reflect real app health, ALB backends must stay synced, and Spring Boot must drain gracefully on `SIGTERM`. `maxUnavailable: 0` preserves available Pods at the Deployment level, yet cannot prevent 5xx errors by itself if ALB/network propagation lags.

### 6.4. `templates/service.yaml` and `serviceaccount.yaml`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}
  labels:
    app.kubernetes.io/instance: {{ .Release.Name }}
spec:
  type: {{ .Values.service.type }}
  selector:
    app.kubernetes.io/instance: {{ .Release.Name }}
  ports:
    - name: http
      port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
```

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: {{ .Values.serviceAccount.name }}
  labels:
    app.kubernetes.io/instance: {{ .Release.Name }}
automountServiceAccountToken: false
```

If the app calls Alibaba Cloud APIs via **RRSA/OIDC**, the ServiceAccount needs RRSA annotations and projected tokens per ACK docs—never disable required RRSA projection blindly. Keeping `automountServiceAccountToken: false` when Pods do not call the Kubernetes API reduces token exposure risk.

If a ServiceAccount already exists outside the chart or carries externally managed RRSA annotations, use explicit **`create` flags and clear ownership** rather than passing `--take-ownership` to overwrite production ServiceAccounts.

### 6.5. Chart Templates vs. Validated YAML

`{{ ... }}` blocks are Go template expressions—**never pass template files straight to `kubectl apply -f`**. Render through Helm first so the Kubernetes API receives standard YAML.

```bash
# Illustrative commands inside your lab chart folder after replacing the image digest
helm lint ./course-api
helm template course-api ./course-api \
  -n courses -f ./course-api/values.yaml
```

Inspect rendered output for complete Deployment/Service/ServiceAccount objects, matching labels/selectors, resource limits, and probe paths.

## 7. Pre-Deployment Checks on ACK

### 7.1. Cluster Context, Namespace, and Permissions

On an admin workstation with a valid ACK kubeconfig:

```bash
kubectl config current-context
kubectl cluster-info
helm version

# Read-only checks first; never create or edit production namespaces casually
kubectl get namespace courses
kubectl -n courses auth can-i create deployments.apps
kubectl -n courses auth can-i get secrets
```

Confirm the **exact cluster, account, Region, namespace, and identity**. Helm RBAC typically needs read/write permissions on release metadata (usually Secrets), Deployments, Services, ConfigMaps, and any Jobs/ServiceAccounts in the chart. **Never grant `cluster-admin` just to clear `Forbidden` errors.** Check cluster-scoped rights separately for CRDs or ClusterRoles.

In the ACK Console, inspect **Clusters → select cluster → Applications → Helm** to view/manage releases, or **Marketplace → App Catalog** for curated charts (menu names vary slightly by version). If both CLI pipelines and the Console touch the same release, assign a single release owner to prevent conflicting updates.

### 7.2. ACR, Networking, and Images

- Real image built, scanned, and pushed to **ACR** with recorded SHA256 digest.
- Kubelet/ACK nodes can pull via private endpoint and credentials (`imagePullSecrets` or `aliyun-acr-credential-helper` per ACR/ACK edition).
- Verify VPC/DNS/private registry routes and quotas; `ImagePullBackOff` is often networking/auth rather than Helm.
- Never rely on `:latest` or mutable tags to guarantee rolling back to exact prior bytes.
- Confirm the image carries the right Java runtime, entrypoint, port 8080, and Actuator endpoints.
- Supply credentials via RAM roles/RRSA—never put AccessKeys in chart values or release metadata.

### 7.3. Blast Radius and Data State

1. At least one healthy **`deployed`** revision exists to fall back to.
2. Previous release manifests/values and config backups are preserved.
3. DB migrations are **backward compatible** across v1 and v2 during rolling updates.
4. No irreversible PV/PVC changes occurred that Helm rollback cannot undo.
5. ResourceQuota and node pools have headroom for the `maxSurge` Pod.
6. Service/Ingress/ALB health checks, backend registration, and connection draining are ready.
7. RTO targets, maintenance windows, and rollback approvers are confirmed.

## 8. Installing the First Release: `helm install`

With `./course-api` ready on your **practice machine**, namespace `courses` created, and a valid image configured:

```bash
# Run only on a lab cluster or when formally authorized
helm install course-api ./course-api \
  -n courses \
  -f ./course-api/values.yaml \
  --wait \
  --timeout 6m
```

`--wait` makes Helm wait for readiness per the Helm version's wait rules. It **does not** test real business APIs, validate DB migrations, or prove ALB target registration unless a readiness gate is configured.

Inspect status:

```bash
helm status course-api -n courses
helm history course-api -n courses
kubectl -n courses get deployments,replicasets,pods,svc \
  -l app.kubernetes.io/instance=course-api
kubectl -n courses rollout status deployment/course-api --timeout=300s
```

`helm history` after initial install typically shows revision 1. Never assume `Helm revision 1 = Kubernetes Deployment revision 1` once charts or resources evolve.

### 8.1. Verification Outside Helm

```bash
kubectl -n courses get deployment course-api \
  -o jsonpath='{.status.readyReplicas}{" ready / "}{.spec.replicas}{" desired\n"}'

kubectl -n courses get endpointslices \
  -l kubernetes.io/service-name=course-api

# Once a valid lab ALB/Ingress endpoint exists:
# curl --fail --silent --show-error https://<APPROVED_LAB_HOST>/actuator/health/readiness
```

Never expose sensitive management Actuator endpoints on a public ALB; if exposing readiness on a controlled route, strip sensitive details. Ideally kubelet/controllers probe internally over the Pod network.

## 9. How Deployment RollingUpdate Actually Works

A Kubernetes Deployment spawns a **new ReplicaSet** whenever `PodTemplateSpec` changes (image, env, annotations, requests, volumes, etc.). Under RollingUpdate:

- `replicas`: desired Pod count (e.g., 3).
- `maxSurge`: extra Pods allowed above `replicas` during rollout.
- `maxUnavailable`: maximum Pods allowed unavailable simultaneously.
- `minReadySeconds`: minimum healthy duration before a new Pod counts as Available.
- `progressDeadlineSeconds`: time without progress before flagging failure.
- `revisionHistoryLimit`: old ReplicaSets retained for `kubectl rollout undo`.

### 9.1. Three Pods, `maxSurge: 1`, `maxUnavailable: 0`

```mermaid
sequenceDiagram
    participant Dev as Helm/CI
    participant API as Kubernetes API
    participant D as Deployment Controller
    participant A as Old Pods v1
    participant B as New Pods v2
    participant ALB as Service/ALB
    Dev->>API: Update Deployment Pod template
    API->>D: Observe new desired spec
    D->>B: Create 1 Pod v2 (surge)
    B->>B: Pull image + start + startupProbe
    B->>B: readinessProbe Ready + minReadySeconds
    B-->>ALB: Register/healthy (per integration)
    D->>A: Terminate 1 Pod v1 safely
    A->>A: SIGTERM + preStop + grace period
    D->>B: Create next Pod v2
    D-->>Dev: rollout progressing / completed
```

With `replicas: 3` and `maxSurge: 1`, **4 Pods coexist briefly**. If the node pool fits strictly three Pods by CPU/RAM requests, the surge Pod stays Pending even while three old Pods run fine. Budget spare capacity, Cluster Autoscaler/node pool scaling, and quotas.

**PDB does not replace RollingUpdate strategy:** PodDisruptionBudget governs **voluntary evictions** (e.g., node drains), **not** Deployment rolling-update pacing. Tune `maxUnavailable`/`maxSurge` on the Deployment directly.

### 9.2. When `progressDeadlineSeconds` Expires

Kubernetes sets a Deployment condition:

```text
type: Progressing
status: "False"
reason: ProgressDeadlineExceeded
```

Kubernetes **does not automatically roll back the Deployment** on `ProgressDeadlineExceeded`. The controller keeps reconciling within its constraints. Higher-level tools like Helm or CI/CD can watch for failure and **trigger rollback if configured**. Those are separate actions.

`helm --timeout` can expire **before or after** Kubernetes' `progressDeadlineSeconds` depending on timeouts and wait modes. Always read both **helm status/history** and **Deployment conditions/events** instead of blindly tweaking one timeout value.

## 10. Startup, Readiness, and Liveness for Spring Boot

### 10.1. Distinct Probe Roles

| Probe | Objective | On Failure |
|---|---|---|
| **`startupProbe`** | Has the app finished initializing enough for periodic probes? | Kubelet restarts container past threshold; delays readiness/liveness until passing |
| **`readinessProbe`** | Should this Pod receive new requests? | Pod marked unready; excluded from Service endpoints/traffic |
| **`livenessProbe`** | Is the process deadlocked/unrecoverable? | Kubelet restarts container past threshold |
| **Deployment progress** | Are new Pods/ReplicaSets advancing toward Available? | Deployment flags `ProgressDeadlineExceeded` after deadline |
| **ALB backend health** | Can ALB forward traffic to this target? | ALB controller/server group pulls backend out of rotation |

Illustrative Spring Boot Actuator paths:

```text
/actuator/health/liveness
/actuator/health/readiness
```

Enable probes matching your Spring Boot version, Actuator dependency, paths, ports, and security filters. If management endpoints listen on a **separate port** from 8080, set `httpGet.port` accurately. Keep liveness independent of transient RDS/OSS glitches to avoid mass Pod restarts.

**Readiness should reflect true request-serving capability.** Still, if readiness blocks tightly on a shared database during a brief blip, all Pods can turn NotReady simultaneously; design around SLOs, fallbacks/circuit breakers, and real dependency behavior.

### 10.2. What Happens When the Readiness Path Has a Typo?

Suppose v1 uses:

```text
/actuator/health/readiness  → 200 (Ready)
```

and v2 accidentally sets a nonexistent `/actuator/health/ready`:

```text
HTTP GET /actuator/health/ready → 404
```

Result:

1. Image pulls and container starts cleanly.
2. Startup/liveness probes pass.
3. Readiness keeps hitting 404; new Pod stays **Running `0/1` Ready**.
4. Deployment preserves old Pods per strategy (`maxUnavailable: 0`); rollout stalls.
5. `helm upgrade --wait` blocks until timeout; auto-rollback depends on flags and Helm version.
6. Any side effects already created by other resources/hooks are not automatically erased.

Diagnose with `kubectl describe pod`, `kubectl get pods`, `kubectl rollout status`, and app health checks—never "fix" it by deleting probes.

### 10.3. ALB Readiness Gates and Graceful Shutdown on ACK

ACK recommends **readiness gates** behind **ALB Ingress** to close the gap where kubelet marks a Pod `Ready` before **ALB registers and health-checks the target**. On supported controllers, the readiness gate waits for ALB target health before Kubernetes lets the Deployment replace old Pods. Follow exact ACK ALB controller docs rather than adding unmanaged conditions.

During old Pod termination:

- Kubernetes marks the Pod terminating and updates EndpointSlices/Service routing.
- `preStop` adds a brief routing-sync buffer before `SIGTERM` (bounded by termination grace).
- Spring Boot runs **graceful shutdown**, stopping new requests and finishing active ones within budget.
- ALB enforces matching connection draining and health-check settings.
- Jobs exceeding grace periods need checkpoints, queues, and idempotency rather than infinite grace timers.

**Pod Ready alone does not guarantee zero downtime.** ALB sync delays, termination grace, client keep-alives, node capacity, and external dependencies all matter.

## 11. Safe Upgrade Workflow with Helm

### 11.1. Inspect Existing Release State Before Touching Anything

```bash
helm status course-api -n courses
helm history course-api -n courses
helm get values course-api -n courses --all
kubectl -n courses get deployment course-api
```

`helm get values --all` may display sensitive fields; inspect only in secured terminals and never paste verbatim into public tickets. Cross-check the last healthy revision against image digests, chart versions, and Git commits.

### 11.2. Lint, Render, and Dry-Run in Staging

```bash
# Run inside your prepared chart workspace
helm lint ./course-api

# Safe client-side render without touching the Kubernetes API
helm template course-api ./course-api \
  -n courses -f ./course-api/values-staging.yaml

# With staging permissions, server dry-run tests API server validation
helm upgrade course-api ./course-api \
  -n courses -f ./course-api/values-staging.yaml \
  --dry-run=server --hide-secret
```

`--dry-run=server` does not persist a release revision yet queries the API server (templates with `lookup` read live state). Never treat dry-run success as a substitute for live health tests. Check `helm upgrade --help` for your version's flags and avoid `--debug` if secrets could print to logs.

### 11.3. Upgrading on Helm 4

Once a prior healthy revision exists and preflight passes:

```bash
# Helm 4 - run on ACK lab/staging or approved production
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values-staging.yaml \
  --rollback-on-failure \
  --wait \
  --timeout 6m
```

`--rollback-on-failure` instructs Helm to attempt reverting to the **previous successful release** on failure. It is a **best-effort** Helm-scope rollback, not a guarantee (API outages, quotas, or ownership conflicts can block rollback too). Size `--wait` and `--timeout` to real startup, image pull, ALB readiness, and hook durations rather than inflating them blindly.

### 11.4. Equivalent Upgrade on Helm 3

```bash
# Helm 3 - DO NOT copy --atomic to Helm 4
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values-staging.yaml \
  --atomic \
  --timeout 6m
```

Helm 3 `--atomic` automatically enables `--wait`. Add `--wait-for-jobs` if chart hooks/Jobs must finish before marking success. Pin Helm CLI major versions in CI pipelines or check `helm version` explicitly to avoid flag mismatches.

### 11.5. Upgrade Finishing Cleanly Does Not End Verification

After Helm reports success:

```bash
helm status course-api -n courses
helm history course-api -n courses
kubectl -n courses rollout status deployment/course-api --timeout=300s
kubectl -n courses get pods -l app.kubernetes.io/instance=course-api
```

Run API smoke tests and monitor `5xx`, ALB healthy targets, QPS, `p95/p99` latency, RDS errors, and app logs. If metrics degrade despite Helm showing `deployed`, treat it as a **functional regression** and trigger a controlled rollback.

## 12. Decision Flowchart When a Rollout Fails

```mermaid
flowchart TD
    A["Helm upgrade fails / SLO degrades"] --> B["Verify cluster, namespace, release"]
    B --> C{"Helm status/history?"}
    C -->|"pending-upgrade / pending-rollback"| D["Identify active operation;\ndo not run parallel upgrades or delete release secrets"]
    C -->|"failed / deployed yet app broken"| E["kubectl rollout status + describe"]
    D --> E
    E --> F{"Where is Pod/Deployment failing?"}
    F -->|"Pending / Unschedulable"| G["CPU/RAM quotas, node capacity,\nPVCs, taints/affinity"]
    F -->|"ImagePullBackOff"| H["ACR image digest, permissions,\nregistry endpoint"]
    F -->|"CrashLoopBackOff"| I["Logs --previous, env, config,\nsecrets, startup"]
    F -->|"Running 0/1 Ready"| J["readiness path, port, backend,\nALB readiness gate"]
    F -->|"Helm hook Job failed"| K["Hook logs, RBAC, timeout,\nDB migration side effects"]
    G --> L{"Safe quick fix,\nSLO still healthy?"}
    H --> L
    I --> L
    J --> L
    K --> L
    L -->|"Yes, safe fix"| M["Fix root cause + re-roll\nvia source of truth"]
    L -->|"No / data at risk"| N["Helm release rollback\nwith approval & data plan"]
    M --> O["Smoke tests + ALB + error budget"]
    N --> O
    O --> P{"Passes SLO + invariants?"}
    P -->|"Yes"| Q["Close incident, archive evidence"]
    P -->|"No"| R["Escalate + execute recovery/DR plan"]
```

Never run `helm rollback` reflexively during a cluster-wide outage, STS outage, or RDS outage where the previous release would fail identically. Conversely, never stall indefinitely while broken Pods bleed customer errors. Decide from **blast radius and rollback safety**, not status labels alone.

## 13. Diagnostic Commands to Gather Evidence

### 13.1. Helm: Who Deployed and Which Revision?

```bash
helm list -n courses --all
helm status course-api -n courses
helm history course-api -n courses --max 20
helm get values course-api -n courses
helm get manifest course-api -n courses
helm get hooks course-api -n courses
```

**Watch output sensitivity:** manifests/values may contain sensitive strings or internal topology; never paste raw dumps into public chat or unrestricted tickets. Extract only needed fields and redact secrets first.

### 13.2. Kubernetes Deployment / ReplicaSets / Pods

```bash
kubectl -n courses rollout status deployment/course-api --timeout=120s
kubectl -n courses rollout history deployment/course-api
kubectl -n courses describe deployment course-api

# Check selectors so you don't grab Pods from another release
kubectl -n courses get rs,pods \
  -l app.kubernetes.io/instance=course-api -o wide

kubectl -n courses get events --sort-by=.lastTimestamp
```

Events reveal `FailedScheduling`, `ErrImagePull`, `Unhealthy`, `FailedMount`, and admission errors. If Kubernetes already garbage-collected older events, check SLS logs, audits, and monitoring history.

### 13.3. Logs and Pod Conditions

```bash
# Replace POD_NAME with the actual lab Pod name, never literal placeholders
kubectl -n courses describe pod <POD_NAME>
kubectl -n courses logs <POD_NAME> -c course-api --tail=100

# Essential when containers crash and restart
kubectl -n courses logs <POD_NAME> -c course-api --previous --tail=100
```

`--previous` only works if kubelet still holds logs from an earlier container run. When a Pod stays Pending with no container created, `logs` returns nothing—check `describe pod`, `events`, PVCs, node pools, and scheduler messages.

### 13.4. Reading Deployment Status and Revision

```bash
kubectl -n courses get deployment course-api \
  -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}{"\n"}'

kubectl -n courses get deployment course-api \
  -o jsonpath='{.status.conditions}{"\n"}'

kubectl -n courses get deployment course-api \
  -o jsonpath='{.status.readyReplicas}{" / "}{.spec.replicas}{" ready/desired\n"}'
```

Never pass these Deployment revision numbers into `helm rollback RELEASE REV`. Deployment revisions diverging from Helm revisions is completely normal.

## 14. Failed Rollout Root-Cause Matrix

| Symptom | Layer | Typical Cause | Check / Remediation |
|---|---|---|---|
| `ImagePullBackOff` | ACR/registry | Missing digest, private auth failure, DNS/network | Verify digest, pull secrets, registry path |
| `ErrImagePull` | ACR | Wrong repo/tag, expired credentials | Inspect Events and ACR/RAM permissions |
| `CrashLoopBackOff` | Container/app | Runtime error, missing env/secret, app exit | `logs --previous`, exit code, Spring Boot startup logs |
| `CreateContainerConfigError` | Pod spec/config | Missing Secret/ConfigMap/volume ref | Verify references and namespace |
| `Pending`/`FailedScheduling` | Scheduler/capacity | CPU/RAM, node pool, taints, affinity, PVC topology | `describe pod`, quotas, node labels, cluster autoscaler |
| `FailedMount` | Storage | PVC/CSI/volume attach, permissions | Events, CSI driver, PV/PVC/zone |
| `0/1 Ready`, app Running | Probe/app | Readiness 404/503, wrong port/path, RDS down | `describe pod`, health endpoint, app logs |
| `Liveness probe failed` | Kubelet/app | Tight timeout, slow JVM boot, deadlock | Check `startupProbe`, GC, CPU throttling |
| `ProgressDeadlineExceeded` | Deployment | No rollout progress past deadline | Inspect ReplicaSet conditions, Pods, quotas, probes |
| Helm `UPGRADE FAILED: timed out` | Helm wait | Resources did not turn ready in time | Inspect Events, Deployment conditions, hooks |
| Stuck `pending-upgrade` | Helm release op | Client killed mid-op, pending lock | Verify no active pipeline, inspect logs/release state, approved recovery |
| Helm `another operation in progress` | Helm ownership | Concurrent pipelines or stuck pending revision | Halt competing jobs; check history without deleting release Secrets |
| Hook Job `BackoffLimitExceeded` | Helm hook/Job | Migration error, image/RBAC/secret/DB error | `kubectl describe job`, `kubectl logs job/...`, check side effects |
| `Forbidden` on install | RBAC/RAM | Deployer lacks rights to CRD, SA, or Deployment | Check active principal and resource permissions |
| `already exists; cannot be imported into release` | Helm ownership | Resource unmanaged by Helm or owned by another release | Inspect annotations/labels; avoid reckless `--take-ownership` |
| ALB `502/503` despite Ready Pods | Network/ALB | Controller sync lag, unhealthy target, wrong selector/port/SG | ALB target health, EndpointSlices, readiness gate |
| `OOMKilled` | Memory | JVM heap + native memory exceeded limit | `describe pod`, cgroup/JVM tuning, requests/limits |
| `CreateContainerError` | Container runtime | Bad entrypoint, file permissions, volume conflict | Logs/events, image build, `securityContext` |
| App fails post-deploy while Helm `deployed` | Business/data | API regression, incompatible migration | Smoke tests, SLOs, RDS logs, rollback plan |
| Old code keeps running after rollback | Image/rollout | Mutable tag, pull policy, cached image, incomplete rollout | Check Pod image digests, registry, revisions |
| Failures isolated to one AZ | Infra/zone | Node pool, VPC route, RDS reachability, PVC topology | Check Pod node/AZ placement, network/CSI diagnostics |

**Rule:** Investigate top-down: **release → Deployment → ReplicaSet → Pod → container → dependencies → traffic**. Never stretch timeouts or grant broad cloud permissions when the root cause is a typo in a readiness path.

## 15. Helm Rollback: Following Release History Properly

### 15.1. Choosing a Truly Healthy Revision

Example:

```text
$ helm history course-api -n courses
REVISION  STATUS       CHART              APP VERSION  DESCRIPTION
1         superseded   course-api-0.1.0   1.0.0        Install complete
2         deployed     course-api-0.2.0   1.1.0        Upgrade complete
3         failed       course-api-0.3.0   1.2.0        Timed out
```

Actual status/history outputs vary by rollback mode and Helm version: the previous healthy revision may stay `deployed` when a new upgrade fails, or a fresh rollback revision appears. **Never blindly assume "newest minus 1" is healthy**; verify `helm history`, chart/image digests, and smoke tests.

To roll back to Helm revision **2**:

```bash
# Run only after approval and confirming no incompatible data mutations occurred
helm rollback course-api 2 \
  -n courses \
  --wait \
  --timeout 6m

helm status course-api -n courses
helm history course-api -n courses
kubectl -n courses rollout status deployment/course-api --timeout=300s
```

**Rollback creates a new release operation** restoring the old revision's config—typically appending a **new revision number in history** rather than erasing the failed revision. Verify running Pod image digests, ALB target health, and business endpoints afterward.

### 15.2. Do Not Roll Back the Deployment Directly When Helm Owns the Chart

Kubernetes supports:

```bash
# Use only if Deployment revision exists, with authorization and a plan
kubectl -n courses rollout history deployment/course-api
kubectl -n courses rollout undo deployment/course-api --to-revision=<K8S_DEPLOYMENT_REV>
```

When **Helm manages the workload**, `kubectl rollout undo` only reverts the **Deployment Pod template**, leaving Helm release history, values, Services, ConfigMaps, and Ingresses untouched. The next `helm upgrade` can reintroduce conflicts or unexpected diffs.

**Prefer `helm rollback` for Helm-owned releases** to revert the **entire chart state**. Use `kubectl rollout undo` only as an approved emergency stopgap, followed promptly by syncing Helm/GitOps source of truth.

### 15.3. Never Use `helm uninstall` to Fix a Broken Rollout

`helm uninstall course-api -n courses` deletes all Helm-managed resources and can wipe out live Services and Deployments completely. It is **not** a "rollback to previous revision." In production, uninstalling can strip ALB backend groups, Service ClusterIPs, ConfigMaps, PVCs, or Jobs. Likewise, never delete release metadata Secrets to escape `pending-upgrade` without investigating first.

### 15.4. Avoid `--force-replace` / `--take-ownership` to Bypass Conflicts

Force-replace and ownership-takeover flags can delete/recreate live objects or hijack resources managed by another controller. Use them only after understanding immutable fields, attached data, downtime, backups, and explicit approvals. For immutable field or ownership conflicts, fix the **chart design or migration plan** instead of forcing.

## 16. Auto Rollback Is Not an Atomic System-Wide Transaction

Key boundaries:

| Component | Usually Reverted by Helm Rollback? | Needs Separate Handling |
|---|---|---|
| Deployment image/probes/env inside chart | Yes, to old release manifest | Wait for Pod Ready and verify digest |
| Chart-managed ConfigMaps | Yes, if prior chart/values retained | Can the app hot-reload or does it need restart? |
| Chart-managed Service/Ingress manifests | Yes | Controller/ALB sync delay; verify traffic |
| External RAM roles / OSS buckets outside chart | No | Dedicated IaC/change workflows |
| Database schema / data migrations | **No** | Expand-contract, backup/PITR, reconciliation |
| Uploaded / overwritten OSS objects | No | OSS versioning/backups/independent restore |
| Written PVC data | No | Backups/snapshots/DB recovery |
| Upgraded CRD schemas | Not fully reverted | CRD/operator migration plans |
| Helm pre/post hook Jobs | Side effects not undone | Idempotency, compensating actions |
| Messages published to queues/EventBridge | No | Retries/deduplication/compensation |
| HPA scaling / live runtime traffic | Not point-in-time restored | Reconcile with GitOps/controllers and metrics |

**Example:** v2 runs `DROP COLUMN` and Helm rolls Pods back to v1. v1 still queries the dropped column and keeps failing even though every Pod rolled back cleanly. Use **expand → deploy compatible code → migrate data → contract once old readers exit**, take backups/PITR before destructive edits, and test compatibility.

### 16.1. Managing DB Migrations with Helm Hooks

Avoid running destructive `pre-upgrade` schema migrations blindly without recovery paths. If using Helm hooks for migrations:

- Scripts must be idempotent across retries and timeouts.
- Separate additive migrations from destructive drops.
- Enforce locking against concurrent migrations from two releases.
- Record app schema versions alongside DB backup checkpoints.
- Consider running migrations as an explicitly approved pre-deploy pipeline step rather than hiding them inside chart hooks.
- During `helm rollback`, **hooks do not execute reverse SQL automatically**; schemas must stay backward compatible or have approved recovery scripts.

### 16.2. CRDs and Operator Lifecycles

Charts with a `crds/` folder follow special Helm rules: upgrades, rollbacks, and uninstalls **do not automatically upgrade, downgrade, or delete CRDs** like ordinary Deployments. For Prometheus Operator, cert-manager, ACK add-ons, CSI, and Ingress controllers, follow their dedicated upgrade guides. **Never roll back cluster-core add-ons via chart rollback** assuming all operators and CRDs stay compatible.

## 17. Helm Hooks, Jobs, and Cleanup

Helm hook annotations:

```yaml
metadata:
  annotations:
    "helm.sh/hook": "pre-upgrade,pre-rollback"
    "helm.sh/hook-weight": "-10"
    "helm.sh/hook-delete-policy": "before-hook-creation,hook-succeeded"
```

A hook `Job` can run before main resources update or roll back, meaning the hook **can mutate data** before Helm decides whether the release succeeded. If a hook fails, the release fails. Because **Helm does not track and garbage-collect hook resources like normal templates**, configure `helm.sh/hook-delete-policy` or `ttlSecondsAfterFinished`.

Example migration hook timing out:

1. The Job creates a new table.
2. Helm hits timeout and rolls manifests back.
3. The new table remains in the DB.
4. If v1 is incompatible with the new table, rolling back manifests **does not restore service**.
5. If retried, non-idempotent migrations fail or corrupt data.

Therefore, hooks need strict code reviews, timeouts, logs, retry caps, least-privilege DB users, and explicit migration plans. **Never pass literal DB passwords via Helm values** into hooks.

## 18. Runbook for a Release Stuck in `pending-upgrade`

`pending-install`, `pending-upgrade`, or `pending-rollback` indicates an interrupted Helm operation—often from a killed CI runner, network drop, or long timeout.

**Never start by deleting `sh.helm.release.v1.*` Secrets**; that corrupts release history and breaks ownership/rollback tracking. Safe procedure:

1. Confirm no pipeline or operator is **still running** against the same release.
2. Inspect `helm history`, `helm status`, change tickets, CI logs, and release revisions.
3. Inspect live Kubernetes resources: Pods, Deployment conditions, Jobs, and hook side effects.
4. If a prior successful revision exists, evaluate **`helm rollback`** per your Helm version's lock/recovery behavior.
5. If Helm blocks rollback due to pending state, follow your organization's approved Helm recovery procedure using backed-up release metadata and official Helm docs—**never blindly force-delete Secrets**.
6. Sync GitOps/CI revisions before retrying so the broken commit isn't redeployed immediately.
7. Post-recovery, verify history, app health, and document root cause.

In production, a wedged rollback is a change-managed incident, never an excuse for `cluster-admin` shortcuts or reckless irreversible deletes.

## 19. Recommended CI/CD Pipeline for ACK + Helm

```mermaid
flowchart TD
    A["Code + Helm chart PR"] --> B["Java tests + dependency scan + image scan"]
    B --> C["Build & push immutable image to ACR"]
    C --> D["Record image digest / provenance"]
    D --> E["helm lint + helm template + schema/security check"]
    E --> F["Deploy staging + readiness/ALB smoke"]
    F --> G{"Staging tests + SLO PASS?"}
    G -->|"No"| H["Halt pipeline, collect logs"]
    G -->|"Yes"| I["Approval + backup / DB compatibility checks"]
    I --> J["Helm upgrade prod\nversion-aware rollback flag"]
    J --> K{"Rollout + Helm wait + smoke PASS?"}
    K -->|"No"| L["Rollback to last healthy release\n+ DB migration check"]
    K -->|"Yes"| M["Canary monitoring / ALB 5xx / p99"]
    M --> N{"SLOs stable?"}
    N -->|"No"| L
    N -->|"Yes"| O["Record release digest, revision, owner\nclose change"]
```

### 19.1. One Release, One Writer Rule

- Allow only one pipeline/owner per release at a time; prevent concurrent `helm upgrade` runs.
- Pin the Helm CLI major version in CI; never mix Helm 3 flags into Helm 4 jobs.
- Log release name, namespace, chart version, image digest, commit SHA, operator, and change ID.
- Use CI RAM roles / short-lived credentials and namespace-scoped Kubernetes RBAC; restrict `secrets` and cluster-scoped rights.
- Require approvals for Ingress, CRD, PVC, ServiceAccount, RBAC, or DB schema changes.
- Pin artifact/chart digests rather than mutable tags.
- Gate rollbacks on SLOs, not purely on `helm upgrade` exit codes.

### 19.2. Helm Does Not Provide Canary or Blue/Green Traffic Splitting Alone

Standard Helm upgrades with RollingUpdate do not route **10%/90% canary splits**. For canary or blue/green releases, use dual Deployments/Services, ALB traffic-splitting rules, Argo Rollouts / service mesh, or ACK-supported rollout controllers.

- **Canary:** Route a small traffic slice to v2, check errors/latency, ramp up, then promote.
- **Blue/Green:** Keep v1 and v2 running, flip routing once v2 is healthy, keeping fast fallback ready.
- **RollingUpdate:** Swaps Pods incrementally inside one Deployment; simpler, yet traffic splits roughly by Pod count rather than fixed weights.

Regardless of strategy, verify backward-compatible DBs, event contracts, eventual consistency, readiness gates, and graceful shutdown.

### 19.3. GitOps and Drift

When using GitOps:

1. Sync every manual hotfix or Helm rollback back to Git/desired state.
2. Never run a manual `helm rollback` only to let the GitOps controller redeploy the broken commit.
3. Establish clear single ownership (Helm CI pipeline vs. GitOps controller).
4. Use versioned charts/values and signed artifacts where required.
5. Check controller logs if live state unexpectedly reverts.

## 20. Security, Authorization, and Secrets

### 20.1. RAM + Kubernetes RBAC + Workload Identity

Distinguish ACK's governance layers:

- **Alibaba Cloud RAM:** Who can call ACK OpenAPI, ACR, OSS, ECS, VPC, and fetch kubeconfigs.
- **Kubernetes RBAC:** Who can create/edit Deployments, Services, Secrets, Jobs, or chart-managed objects.
- **RRSA/STS workload identity:** Which Pods can call OSS/Alibaba Cloud APIs, avoiding static AccessKeys in charts.

A Helm deployer with namespace permissions **must not** be allowed to create global ClusterRoleBindings/CRDs or alter RAM roles. Granting `cluster-admin` to "silence Helm RBAC errors" is bad practice.

### 20.2. Preventing Secret Leaks in Helm

- Never put credentials in `values.yaml`, `--set password=...`, or `helm get values` logs.
- Chart-managed Kubernetes Secrets sit inside rendered manifests and **Helm release metadata**; enforce encryption at rest/KMS and strict RBAC reads.
- For app secrets, prefer ACK RRSA/STS, Secrets Manager/KMS, and external secret integrations.
- Never archive `helm template --debug` or `helm get manifest` into public CI artifacts; redact logs.
- Use approved ACR Enterprise policies, scan images, and pin digests.
- Never disable TLS verification with `--insecure-skip-tls-verify`.

### 20.3. Supply Chain and Ownership

Public charts can introduce over-privileged ServiceAccounts, ClusterRoles, arbitrary hook commands, or new CRDs. Before deploying:

1. Pin chart versions and verify provenance/signatures where available.
2. Audit templates and hooks, especially RBAC, Secrets, Jobs, and PVCs.
3. Restrict unvetted third-party charts in namespaces holding sensitive data.
4. For ACK Marketplace charts, review chart versions, dependencies, and patch cadence.
5. Never pass `--take-ownership` on resources owned by another controller without a migration plan.

## 21. Monitoring and Controlling Cost During Rollouts

| Metric / State | Where Checked | Alert Trigger |
|---|---|---|
| Helm release status/history | Helm CLI, ACK Applications → Helm | `failed` or stuck `pending` operations |
| Deployment available/desired | Kubernetes API / Prometheus | Available < desired beyond threshold |
| Pod restarts/crashes/OOM | `kube-state-metrics` / Events / SLS | Rising restarts or `OOMKilled` |
| `ImagePullBackOff` | Pod events / ACR | Unable to pull new image |
| Startup/readiness probe failures | Kubelet events, metrics/logs | Rollout stalled |
| ALB healthy backends | ALB console / CloudMonitor | Low healthy target count or slow registration |
| HTTP 5xx and p95/p99 latency | ALB logs / APM / SLS / metrics | Error budget burn post-deploy |
| RDS connection pool / SQL errors | APM / RDS monitoring | Schema incompatibility or connection exhaustion |
| Cluster Autoscaler pending nodes | ACK / node pools / CloudMonitor | Insufficient CPU/RAM for `maxSurge` |
| Helm hook Jobs | Job logs / events | Hook failures, retries, deadline hits |
| Release audit | ActionTrail / K8s audit / CI | Unauthorized changes or drift |

### 21.1. Surprise Costs During Rollouts

`maxSurge: 1` temporarily adds Pods; if nodes are full, Cluster Autoscaler may spin up extra ECS VMs with compute/disk/network costs. Canary/BlueGreen deployments running two versions side-by-side longer consume double compute. Other costs:

- ACR image storage, scanning, cross-region pulls, and network egress.
- ALB instances, listeners, traffic, and logs.
- SLS/Prometheus/APM retention and ingest spikes.
- Staging RDS clones, snapshots, and pre-deploy backups.
- HPA scaling out replicas because a CPU regression spiked utilization.
- Orphaned PVCs, OSS artifacts, and hook Jobs left behind by missing cleanup policies.

Enforce staging budgets/quotas, clean up labs, and alert on anomalous Pod/node counts. Never cut costs by setting `maxSurge: 0` and large `maxUnavailable` if SLAs require availability; balance buffer capacity against downtime cost.

## 22. Lab A — Successful Helm Deployment on ACK Staging

**Goal:** Deploy a healthy release, record release/Pod revisions, and trace Service/ALB routing.

### 22.1. Prerequisites

- Approved ACK cluster and **lab/staging** namespace.
- Helm 3 or 4 (record `helm version`).
- Valid kubecontext and namespace RBAC without root AccessKeys.
- Spring Boot ACR image **with Actuator readiness/liveness** and pinned digest.
- `course-api` chart from Section 6 (created in your own workspace), no customer-data database required.
- Node capacity for at least 3 replicas plus 1 surge Pod for upgrades.
- Configured Service/Ingress/ALB if testing externally (internal Service checks suffice otherwise).

### 22.2. Procedure

1. Record context, cluster ID, Region, namespace, and Helm version.
2. Update `Chart.yaml`/`values.yaml` with real image repository/digest and verify pull credentials.
3. Run `helm lint` and `helm template`, checking Deployment selectors, Service labels, and probes.
4. Install: `helm install course-api ./course-api -n courses --wait --timeout 6m`.
5. Record Helm revision/status, Deployment revision, Pod image digests, and Ready/Desired counts.
6. Run `kubectl -n courses rollout status deployment/course-api`.
7. Test readiness and run a business API smoke check.
8. Record ALB healthy target counts if using Ingress (never infer from `kubectl get pods` alone).
9. Lock in this **healthy baseline** record as your rollback reference.

**PASS criteria:** Helm `deployed`, Deployment ready, exact image digest running, smoke test passes, and resources scoped strictly to the lab namespace.

## 23. Lab B — Intentionally Failing a Rollout and Recovering

**Goal:** Trigger a safe **readiness path** failure to observe Helm 3/4, Kubernetes, and rollback behavior. Run only in **staging/lab** with a healthy baseline—never against production endpoints.

### 23.1. Triggering Failure via Readiness Path

Assuming the Section 6 chart uses `.Values.probes.readinessPath` and baseline Pods are Ready, upgrade with a **nonexistent** readiness path:

```bash
# Helm 4: intentional lab failure; auto-rollback on upgrade failure
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values.yaml \
  --set probes.readinessPath=/lab-broken-readiness \
  --rollback-on-failure --wait --timeout 3m
```

Or if using Helm 3:

```bash
# Helm 3: use --atomic instead of --rollback-on-failure
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values.yaml \
  --set probes.readinessPath=/lab-broken-readiness \
  --atomic --timeout 3m
```

**Warning:** This experiment assumes the baseline image returns `404` on `/lab-broken-readiness`. If a catch-all route returns `200`, readiness won't fail. Never drop replicas or disable probes to "force green."

### 23.2. Observing During the Rollout

```bash
kubectl -n courses get pods -l app.kubernetes.io/instance=course-api -w

# In a second terminal (exit watch with Ctrl+C):
kubectl -n courses describe deployment course-api
kubectl -n courses get events --sort-by=.lastTimestamp
helm history course-api -n courses
```

With `replicas=3, maxSurge=1, maxUnavailable=0`, the new Pod typically stays `0/1 Ready` while all three old Pods remain available (barring unrelated cluster/ALB/app errors). Helm waits until timeout and triggers rollback when configured and a valid prior revision exists.

**Kubernetes Deployment itself does not roll back on probe failures.** Rollback here comes from Helm flags or operator action, never `ProgressDeadlineExceeded`.

### 23.3. Post-Rollback Verification

```bash
helm history course-api -n courses
helm status course-api -n courses
kubectl -n courses rollout status deployment/course-api --timeout=300s
kubectl -n courses get deployment course-api -o yaml
```

Verify:

- `probes.readinessPath` reverted to the valid path.
- Image digests and values match the **last known good release**.
- All replicas are Ready; ALB backends are healthy and smoke tests PASS.
- Release history records the failed upgrade and rollback per Helm version.
- Zero orphaned hook Jobs, PVCs, or leftover artifacts remain.
- Record elapsed minutes from detection to recovery against RTO.

### 23.4. Testing Manual Rollback After an Upgrade Without Auto-Rollback

If time and lab permissions permit, run the broken upgrade without `--atomic`/`--rollback-on-failure`. Once Helm times out, inspect `helm history` to identify the **specific healthy revision** and run:

```bash
helm history course-api -n courses
# Replace 1 with the actual healthy HELM_REVISION from your lab history
helm rollback course-api 1 -n courses --wait --timeout 6m
```

Never blindly hardcode `1` on multi-revision clusters; the point of this lab is **reading history and picking the right healthy revision**.

### 23.5. Lab Cleanup

- Uninstall the chart/release only when no longer needed and authorized.
- Verify ownership of PVCs, Services/Ingresses, ALBs, and hooks before deleting.
- Delete the lab namespace only if dedicated exclusively to this exercise; otherwise delete only lab-created objects.
- Confirm ECS node pools scale back down if autoscaled so idle lab infrastructure does not accrue charges.

## 24. Test Matrix and Expected Results

| ID | Scenario | Expected Result |
|---|---|---|
| T1 | `helm lint` on valid chart | Passes without lint errors |
| T2 | `helm template` with valid values | Renders Deployment/Service/SA with matching labels/selectors |
| T3 | Valid image digest + valid probes | Pods Ready, Deployment Available, Helm `deployed` |
| T4 | Nonexistent image digest | `ImagePullBackOff`, rollout stalls |
| T5 | Readiness path returns 404 | Pod Running yet NotReady, Deployment stalls |
| T6 | Bad liveness path after startup passes | Container restarts repeatedly, `CrashLoopBackOff` |
| T7 | Requests exceed node capacity on `maxSurge` | Surge Pod Pending, Deployment stalls/fails |
| T8 | Missing RBAC to create Deployment/Secret | Helm receives `Forbidden` from Kubernetes API |
| T9 | Helm 3 upgrade + `--atomic` fails | Helm attempts rollback to last successful release |
| T10 | Helm 4 upgrade + `--rollback-on-failure` fails | Helm attempts rollback to last successful release |
| T11 | Deployment exceeds `progressDeadlineSeconds` | `ProgressDeadlineExceeded` condition set; no K8s auto-rollback |
| T12 | `helm history` post-rollback | Shows new revision metadata per Helm behavior |
| T13 | Passing Kubernetes revision to `helm rollback` | Semantically invalid; must use Helm release revision |
| T14 | `kubectl rollout undo` on Helm-owned Deployment | Reverts Pod template only; Helm values/history remain out of sync |
| T15 | DB migration breaks v1 schema, then Helm rolls back | Pods revert to v1 yet business calls still fail |
| T16 | ALB backend unready even after Pod readiness passes | 5xx window occurs; apply readiness gates and draining |
| T17 | Hook Job times out after mutating DB | Helm fails while DB side effects remain |
| T18 | Image v1 used a mutable overwritten tag | Rollback may pull wrong bytes; pin digests |
| T19 | Both CI and GitOps manage the same release | Drift/conflicts; enforce single source of truth |
| T20 | Quota lacks surge headroom, Pod Pending | Adjust capacity/requests or rollout strategy with approval |
| T21 | `helm --wait` succeeds yet business API fails | Smoke/SLO gate fails; decide rollback explicitly |
| T22 | Release stuck `pending-upgrade` from killed job | Investigate active ops; never blindly delete release Secrets |
| T23 | PVC/data mutated post-broken-release | Helm rollback does not restore data |
| T24 | Lab uninstall leaves ALB/PVC behind | Audit ownership/lifecycle and external resource spend |
| T25 | RBAC scoped to `courses` namespace | Cannot mutate workloads in other namespaces |
| T26 | Secrets printed in Helm dry-run logs | Security failure; use `--hide-secret` and redact logs |
| T27 | Auto-rollback blocked by K8s API/quota error | Self-healing is not guaranteed; follow incident runbook |
| T28 | Fix `readinessPath` and upgrade cleanly | Pods and ALB backends healthy, smoke tests PASS |

**Never run T15/T17/T23 against production data.** Use synthetic databases or logic simulations—never drop or mutate real tables.

## 25. Comprehensive Scenario Exercise

**Scenario:** An online learning platform runs Spring Boot `course-api` on ACK Pro with private RDS MySQL, OSS for materials, and ALB Ingress for HTTPS. Production currently runs Helm release revision 6. The team triggers a chart/image upgrade from v2.3 to v2.4. At minute 4, Helm times out; two new Pods are unready while three old Pods serve traffic. ALB reports rising 503 errors, and a migration Job already committed an update statement. The SLO allows at most 5 minutes of major disruption.

### 25.1. Questions to Answer

1. **Check Helm version:** Did the CI job run Helm 3 or Helm 4, and did it pass the matching auto-rollback flag?
2. **Inspect release history:** Was revision 6 actually healthy, or are revisions 7/8 sitting in `pending`/`failed`?
3. **Inspect Deployment:** Are new Pods failing image pull, CrashLooping, failing readiness, or Pending? Check events/logs and `ProgressDeadlineExceeded`.
4. **Inspect ALB:** Check healthy backend targets and readiness gates; why isn't Pod Ready enough to prove ALB registered targets?
5. **Inspect DB:** What did the migration Job commit? Is v2.3 compatible with that change? Do backups/PITR and reconciliation paths exist?
6. **Decide action:** Fix probe and retry vs. roll back Helm release—what is the impact on SLOs and data?
7. **Execute:** Log change/incident ID, halt competing pipelines, target the exact healthy Helm revision, and monitor progress.
8. **Post-rollback checks:** Verify image digests, API smoke tests, RDS consistency, ALB error rates, and readiness.
9. **Prevention:** Quality gates, expand-contract schemas, staging validation, readiness gates, ACR digests, and RBAC.
10. **Cost:** Surge Pods, node autoscaling, ACR egress, ALB, SLS logging, and leftover incident artifacts.

### 25.2. Timeline / Incident Report Template

```text
Cluster/Region          : [authorized ACK lab/prod ID]
Namespace               : courses
Release name            : course-api
Helm client             : v3.x or v4.x
Chart/app version       : [from release metadata]
Image digest baseline   : sha256:[approved]
Image digest candidate  : sha256:[approved]
Helm history statuses   : [revision, deployed/failed/superseded/...]
Deployment revision     : [distinct from Helm revision]
Pod issue               : [ImagePullBackOff / NotReady / ...]
ALB healthy backends    : [before/during/after]
Migration state         : [not run / applied / compensated]
Rollback/repair decision: [objective and rationale]
Operation window        : [start/end timestamps UTC]
Observed RTO            : [time-to-healthy]
SLO validation          : [5xx, p95, smoke, RDS]
Cleanup                 : [hooks, pods, node autoscale]
Owner / incident ID     : [owner]
```

**Never record kubeconfigs, STS tokens, AccessKeys, RDS passwords, Kubernetes Secrets, or student PII** in incident reports.

### 25.3. Self-Check Questions

1. **What is a Helm chart?** A packaged bundle of templates, default config, and metadata for deploying Kubernetes resources.
2. **Are Helm release revisions and Kubernetes Deployment revisions always equal?** No.
3. **Which Helm 3 flag auto-rolls back a failed upgrade?** `--atomic`.
4. **Which Helm 4 flag replaces `--atomic`?** `--rollback-on-failure`.
5. **Does `--wait` guarantee the business API works?** No—run smoke and SLO checks.
6. **Does Kubernetes auto-roll back a Deployment on `ProgressDeadlineExceeded`?** No.
7. **What does `maxSurge=1` with `replicas=3` require?** Capacity headroom for a 4th Pod during rolling updates.
8. **Does `maxUnavailable=0` alone guarantee zero downtime behind ALB?** No; you also need backend health checks, draining, and readiness gates.
9. **When liveness fails, is a Pod simply removed from the Service like readiness?** Kubelet restarts the container; the two probes serve different purposes.
10. **Does `helm rollback` revert RDS schemas?** No.
11. **Which command lists Helm release history?** `helm history RELEASE -n NAMESPACE`.
12. **Which command lists Kubernetes Deployment revisions?** `kubectl rollout history deployment/NAME -n NAMESPACE`.
13. **Should you routinely run `kubectl rollout undo` on Helm-owned Deployments?** No; it causes drift and leaves Services/ConfigMaps/release history out of sync.
14. **What is the rollback risk of mutable image tags?** You cannot guarantee the tag pulls the exact original image bytes.
15. **Do Helm hook Jobs always auto-clean on uninstall/rollback?** No; set deletion policies/TTLs and check side effects.
16. **Does automatic rollback triggering guarantee rollback success?** No; Kubernetes API, quota, or ownership errors can still block it.
17. **Why add `startupProbe` for Spring Boot?** Gives slow JVM boots enough time before liveness/readiness probes fire.
18. **If Pods are Running `0/1 Ready` with ALB 503s, where do you look?** Readiness probes, logs, Service endpoints, and controller/backend health.
19. **When GitOps points to a broken commit, what happens after a manual `helm rollback`?** The controller may redeploy the broken commit; fix the Git source of truth.
20. **Does rolling back a Helm version revert written OSS object contents?** No; rely on OSS backups, versioning, and reconciliation.

## 26. Official Documentation References

Verify syntax and policies against your exact Helm major version, Kubernetes/ACK version, and Region:

1. [Helm 4 — `helm upgrade`](https://helm.sh/docs/helm/helm_upgrade/): `--rollback-on-failure`, `--wait`, `--wait-for-jobs`, `--timeout`, dry-run.
2. [Helm 3 — `helm upgrade`](https://helm.sh/docs/v3/helm/helm_upgrade/): `--atomic`, `--wait`, `--timeout`, and upgrade semantics.
3. [Helm 4 — `helm rollback`](https://helm.sh/docs/helm/helm_rollback/): selecting revisions, wait strategies, timeouts, history.
4. [Helm — `helm history`](https://helm.sh/docs/helm/helm_history/): release revisions/statuses and history tracking.
5. [Helm — Debugging templates](https://helm.sh/docs/chart_template_guide/debugging/): lint, template, dry-run, debug.
6. [Helm — Chart Hooks](https://helm.sh/docs/topics/charts_hooks/): pre/post upgrade/rollback, hook Jobs, deletion policies, management limits.
7. [Kubernetes — Update a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): `kubectl rollout`, history/undo, stuck rollouts.
8. [Kubernetes — Deployment controller](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): `maxSurge`, `maxUnavailable`, `progressDeadlineSeconds`, revision history.
9. [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): startup, liveness, readiness, and restart/traffic impacts.
10. [ACK — App Marketplace / Helm](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/app-marketplace): managing Helm apps via ACK Console.
11. [ACK — Simplify deployment using Helm](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-helm-to-simplify-application-deployment/): installing and updating charts on ACK and CLI.
12. [ACK — Zero-downtime rolling deployments](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments): ALB/SLB, readiness, `SIGTERM`, `preStop`, draining.
13. [ACK — ALB Ingress readiness gates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-readinessgate-to-check-pod-readiness-before-associating-pods-with-alb-ingresses-during-rolling-updates): closing the 5xx gap between kubelet Ready and ALB target health.
14. [ACK — Pull private images from ACR](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image): credential helper, ServiceAccounts, ACR Enterprise Edition.
15. [ACK — Application troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-applications): image pull, workloads, rolling update issues.
16. [ACK — Cluster upgrade risks](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/): **Kubernetes control plane upgrades cannot roll back** like Helm releases; distinguish operation scopes.

**Conclusion:** On ACK, reliable upgrades follow **versioned charts and immutable images → preflight/lint/render → staging → major-version-aware Helm upgrade → readiness, ALB, and smoke checks → SLO monitoring → release rollback paired with independent data plans when needed**. Helm rollback is a powerful safeguard for **Kubernetes release state**, yet it never rewinds external systems mutated by the app. Layered diagnosis and post-rollback verification remain the standard for safe production operations.

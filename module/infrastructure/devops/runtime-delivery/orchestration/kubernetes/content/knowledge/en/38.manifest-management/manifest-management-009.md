# Tracking Image Versions, Configurations, and Deployment Evidence

A Kubernetes Deployment reporting `Available=True` is not enough to answer three vital operational questions: **which source code built the running image, which configuration are Pods actually using, and what evidence proves the right version reached the target environment?** If an image tag was overwritten, a ConfigMap changed without Pods restarting, or GitOps reported Synced while a Service had zero healthy endpoints, it is dangerously easy to assume a release finished when it did not.

This lesson belongs to the **Manifest Management** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Across Pod, Deployment, and Service orchestration through networking, storage, scheduling, RBAC, and autoscaling, we design workflows to track **desired state**, verify **actual state**, and archive evidence for auditing, incident diagnostics, safe deployments, and rollbacks. Names like `shop`, `catalog`, Git paths, images, and digests in the examples are illustrative only and must be replaced for real systems.

After this lesson, learners will be able to:

- Distinguish tags, digests, `imageID`, Git commits, Helm chart versions, Kubernetes `generation`, Deployment revisions, and `resourceVersion`.
- Embed release and configuration identities into manifests without exposing Secrets, ensuring configuration edits trigger rollouts when needed.
- Collect an end-to-end chain of evidence from source code → CI build → rendered manifests → API server → live Pods/Services → user signals.
- Detect drift and discrepancies across GitOps/Helm, Deployments, ReplicaSets, Pods, runtime container images, and configuration data.
- Design pre-/post-deployment checks, release criteria, evidence storage, and rollbacks without relying on any single metric.

## 1. Traceability Chain of a Deployment

```text
Git commit + review/approval
          |
          v
CI build + test + SBOM + provenance
          |
          v
Container registry (immutable image digest)
          |
          v
GitOps/Helm/Kustomize render (manifest + config version)
          |
          v
Kubernetes API server (Deployment desired state)
          |
          v
Deployment -> ReplicaSet -> Pods -> container runtime
          |
          v
Service/Ingress/Gateway -> real requests -> SLO/metrics
          |
          v
Release evidence: who/when/what/where/outcome
```

Each arrow is a **verification boundary**. `helm upgrade` or `kubectl apply` returning exit code 0 only proves the API accepted the request—**it does not prove** the rollout completed, containers run the expected image, or users can reach the service.

| Evidence Type | Question Answered | Examples |
| --- | --- | --- |
| Source | Where did deployment intent originate? | Git repository, commit SHA, approved pull request |
| Build | How was the artifact built? | CI run ID, builder identity, source SHA, image digest, tests/SBOM |
| Desired manifest | What did the release ask Kubernetes to run? | Manifest rendered from Helm/Kustomize, image digest, ConfigMap/Secret references |
| API accepted | Did the API server accept the configuration? | Server-side validation, apply output, Deployment `generation` |
| Reconciled/ready | Did controllers bring the workload to desired state? | `observedGeneration`, ReplicaSet, updated/ready/available Pod counts |
| Runtime | Which image is each container actually running? | Pod `spec.containers[].image`, `status.containerStatuses[].imageID` |
| User impact | How is the new version serving traffic? | Smoke tests, Service endpoints, p95/p99 latency, error rate, logs/traces |

To investigate an incident a month later, link these layers using a **release ID** or equivalent identifier. Taking a dashboard screenshot or remembering "we deployed the new version" does not provide traceability.

## 2. Version Concepts That Are Easily Confused

| Value | Represents | What Not to Infer |
| --- | --- | --- |
| Git commit SHA | Source code or configuration repository revision | Does not prove the image was built from that commit |
| Image tag like `v1.4.2` | Registry tag reference; overwritable if registry/policy allows | Not immutable by default and does not guarantee identical bytes across Pods |
| Image digest `sha256:...` | Content-addressed hash of OCI image/manifest object | Does not prove a trusted builder or vulnerability-free image |
| Pod `imageID` | Runtime-pulled/running image identifier reported by CRI | May not string-match a multi-arch OCI manifest list digest |
| Helm chart `version` | Version of chart package and templates | Not necessarily equal to app version or image digest |
| Helm `appVersion` | App version metadata declared in `Chart.yaml` | Helm does not enforce image tags match this field |
| Deployment `metadata.generation` | Desired configuration generation of the object | Not CI release count or proof Pods are ready |
| Deployment `status.observedGeneration` | Generation last observed by Deployment controller | Alone does not prove rollout finished or requests succeed |
| Deployment/ReplicaSet revision | History sequence of Pod templates managed by Deployment | Not a Git version; lacks full ConfigMap/Secret/PV state |
| Kubernetes `metadata.resourceVersion` | Optimistic-concurrency token in API/storage | Not a release ID, timestamp, or monotonic business version |

**Operational recommendation:** pin **digests** as image identifiers in production manifests, retain **Git commit SHAs** for code and config, assign a **release ID** linking CI/CD to Kubernetes changes, and verify `imageID` alongside live state. Each value answers a distinct question.

### 2.1. Why Can Tags Cause Release Skew?

Suppose a manifest specifies `registry.example.org/platform/catalog:stable`. Today `stable` points to image A; tomorrow the pipeline pushes image B to the same tag. Existing Pods continue running A while newly autoscaled Pods pull B. One Deployment with one `spec.image: ...:stable` now runs two different sets of bytes.

`imagePullPolicy: Always` tells the runtime to check the registry on container creation—it **does not lock a tag** to one digest. `IfNotPresent` is equally inconsistent if tags shift and nodes cache different images. Therefore, enforce immutable tags in registries and/or pin digests:

```yaml
# Dummy digest for lesson illustration; not a deployable image.
image: registry.example.org/platform/catalog@sha256:1111111111111111111111111111111111111111111111111111111111111111
```

In multi-architecture registries, a digest reference may point to an **OCI image index/manifest list**; the container runtime then pulls the platform-specific manifest. `imageID` may report the index digest or platform digest depending on the runtime. When reconciling evidence, account for artifact structure and node architecture rather than **forcing naive string equality everywhere**.

### 2.2. Digests Do Not Replace Supply-Chain Verification

A digest proves referenced content matches a hash, not **who** built it or from which source. To raise trust, CI/CD can attach:

- Provenance/attestation records capturing Git source, builder identity, CI run ID, subject image digest, and build steps.
- Image/attestation signatures verified against trusted keys or identities; never trust self-declared image labels as independent proof.
- SBOMs and vulnerability/license scan results bound to the **exact digest**; an SBOM for an older tag proves nothing about the current artifact.
- Admission policies or release gates blocking non-compliant images, recording policy version and verification results.

Signing, SBOMs, and attestations depend on your organization's supply-chain tooling and are not built into vanilla Kubernetes. The goal is **binding evidence to immutable artifacts and checking trusted roots**, not merely adding an editable `verified: true` annotation.

## 3. Embedding Release Identity into Manifests

Adding traceability metadata to both the Deployment and its **Pod template** links the controller and spawned Pods. The illustrative example below intentionally uses a dummy digest, dummy commit, and versioned ConfigMap; do not apply it verbatim to a real cluster.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v12
  namespace: shop
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/part-of: storefront
  annotations:
    delivery.example.org/config-revision: "12"
immutable: true
data:
  LOG_LEVEL: "info"
  FEATURE_SEARCH: "enabled"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/part-of: storefront
  annotations:
    delivery.example.org/release-id: "2026-11-29.1"
    delivery.example.org/git-revision: "0123456789abcdef0123456789abcdef01234567"
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/part-of: storefront
        app.kubernetes.io/version: "1.4.2"
      annotations:
        delivery.example.org/release-id: "2026-11-29.1"
        delivery.example.org/config-revision: "12"
    spec:
      containers:
        - name: catalog
          image: registry.example.org/platform/catalog@sha256:1111111111111111111111111111111111111111111111111111111111111111
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-config-v12
          env:
            - name: API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: catalog-credentials
                  key: api-token
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

This manifest assumes namespace `shop` and Secret `catalog-credentials` already exist. The application must implement `/ready`. A separate `catalog` Service selecting `app.kubernetes.io/name: catalog` with `targetPort: 8080` is needed for end-to-end verification; this YAML focuses on image/config tracking and omits the Service.

Key points to read from the example:

- **`spec.template` is the rollout boundary:** updating the image, ConfigMap reference, or annotations on the Pod template creates a new template revision, causing the Deployment to create a new ReplicaSet. Changing annotations solely on Deployment `metadata` **does not trigger** new Pods.
- **Release ID and Git SHA** are traceability metadata written by the pipeline, not independent security proofs. CI must verify they match the approved source and artifact.
- **Versioned `ConfigMap` with `immutable: true`:** to change contents, create `catalog-config-v13` and update the Pod template reference. Never attempt to mutate an immutable ConfigMap in place.
- **Secrets are referenced by name/key only:** never copy tokens into ConfigMaps, annotations, logs, or public manifests. Manage Secret versioning independently.
- **Deployment selectors must stay stable:** never alter `spec.selector` per release; only change Pod template fields appropriately, as `spec.selector` on existing `apps/v1` Deployments is immutable.

### 3.1. What Annotations to Include and Exclude

Helpful metadata includes `release-id`, Git commit SHA, CI run ID, config version, artifact name, or links to authenticated internal release records. Keep values concise, avoid URLs embedding bearer tokens/credentials, and never store Secret payloads in annotations.

Remember that labels and annotations **can be edited by anyone with write access to the Kubernetes object**. Authoritative sources are audit trails, protected CI logs, verified signatures/attestations, and strict RBAC/admission policies. Kubernetes does not verify that a Git commit annotation matches container contents.

## 4. Reproducibly Managing ConfigMap and Secret Changes

A fixed image is not enough if configuration drifts out-of-band. Two Pods running the same image digest X with different ConfigMaps/Secrets behave completely differently. For configuration, track **referenced version, update mechanism, when Pods observe changes, and verification steps**.

| Config Mechanism | On ConfigMap/Secret Update | What to Monitor |
| --- | --- | --- |
| `env`/`envFrom` | Environment values are captured at container startup; updating the object does not update running containers | Roll out/restart Pods to adopt new values |
| Standard volume mount | Projected volume files may update after kubelet sync delay; app must reload | Never assume apps hot-reload config; test caching/reload logic |
| `subPath` mount | Does not receive automatic updates from ConfigMap/Secret volume refreshes | Recreate Pods to load updated files |
| `immutable: true` ConfigMap/Secret | `data`/`binaryData` cannot be updated in place after creation | Create a newly versioned object, switch refs, and manage retention/cleanup |
| External Secrets / CSI / provider | Data syncs or rotates via external controller | Align provider versions, Kubernetes Secret sync timing, and app reload |

### 4.1. Versioned Name Strategy

For non-sensitive data, names like `catalog-config-v12` and `catalog-config-v13` make manifests explicitly declare which config version is referenced. If a ConfigMap updates while the Deployment still points to `catalog-config-v12`, both old and new Pods keep using `v12`. Upgrading to `v13` modifies the Pod template reference and drives a controlled rollout.

Helm/Kustomize can append content-hash suffixes when configured. Kustomize `configMapGenerator` generates hashed names and rewrites recognized references automatically. Always **inspect the final rendered manifest**, especially with CRDs or custom reference fields; never assume every reference is updated automatically.

### 4.2. Pod Template Checksum Strategy

Another option keeps ConfigMap/Secret names fixed while changing a Pod template annotation when config data changes:

```yaml
spec:
  template:
    metadata:
      annotations:
        delivery.example.org/config-revision: "sha256-of-rendered-nonsecret-config"
```

The string above is a **placeholder**, not a real digest. Pipelines must compute the version/checksum deterministically from the exact rendered config. In Helm templates, `checksum/config` is a common pattern; when templates vary per environment, compute the hash from **the actual rendered output being deployed**, not an unrendered source file.

For Secrets, avoid exposing hashes of low-entropy secret values, which can aid guessing attacks. Use an **opaque version ID**, versioned Secret name, or protected internal metadata instead. Regardless of strategy, ensure rotated Secrets reach Pods and apps adopt new credentials without unexpected downtime.

### 4.3. Source of Truth for Secrets

Never commit plaintext Secrets to Git, CI logs, issues, annotations, Docker `ARG`s, or widely shared manifest files. Approved patterns include external secret managers, External Secrets Operator, Sealed Secrets, or Git encryption with strict key management. Each introduces its own **dependencies and sync latency**, which must be factored into release verification and recovery plans.

Alongside RBAC restrictions on reading Secrets, consider API-server/etcd encryption at rest, registry/pipeline access controls, audit logging, and rotation lifecycles. **Never print `kubectl get secret -o yaml` into release logs** as proof of correctness. Safe evidence records only the secret reference, approved version/ID, sync timestamp, and functional checks without exposing payloads.

## 5. Helm, Kustomize, and Plain YAML: Which Version Actually Deploys?

When using templates or overlays, Git stores templates rather than final manifests. For example, `values-prod.yaml` specifies an image/tag, while templates choose branches based on cluster capabilities, or a Kustomize overlay adds annotations changing the Pod template. Therefore, track both **source revision and rendered manifests**.

### 5.1. Checking Kustomize

```bash
# Run in the configuration repository; illustrative path.
kubectl kustomize ./deploy/overlays/prod

# If pipeline permits, check changes against staging for the target version:
kubectl --context staging -n shop diff -k ./deploy/overlays/prod
```

`kubectl kustomize` only renders; `kubectl diff -k` compares target config against **the selected cluster**, so always verify context. `kubectl diff` exits non-zero when differences exist—not necessarily an error. For resources containing sensitive data, diff output can expose values; store diffs only in restricted artifact storage or redact appropriately.

### 5.2. Checking Helm

```bash
# Render chart at source using exact target environment values.
helm template catalog ./charts/catalog --namespace shop \
  --values ./environments/prod/values.yaml

# Inspect Helm-managed releases only after verifying namespace:
helm -n shop list
helm -n shop status catalog
helm -n shop history catalog
```

Helm chart `version`, `appVersion`, values, dependency charts, and cluster capabilities all affect rendering. For **exact reproducibility**, record the chart package/digest or chart commit, Helm CLI version, release name, namespace, values version, and target Kubernetes version if templates branch on it. `helm get manifest`/`helm get values` can contain sensitive data; never dump them into public logs.

Helm release history shows release revisions and Helm's recorded status—**it never proves Pods run the right image**. Likewise, GitOps `Synced` means the controller synced desired objects per its criteria; it differs from `Healthy`, readiness, or successful user requests. State the exact status definitions of your tools when presenting evidence.

### 5.3. Checking Against the API Server Before Writing

```bash
kubectl config current-context

# On an appropriate staging cluster, validate rendered manifests.
kubectl --context staging -n shop apply \
  --dry-run=server -f ./rendered/

# Compare against live state; diff does not apply changes.
kubectl --context staging -n shop diff -f ./rendered/
```

`./rendered/` is an illustrative CI output directory (generated temporarily during builds). `--dry-run=server` validates against **the connected cluster's API server**, including dry-run-capable admission webhooks; it does not verify image existence, app startup, or SLO preservation. Run it in an environment matching production's Kubernetes version, CRDs, and admission webhooks. If YAML declares a namespace differing from `-n shop`, handle consistently; never rely on `-n` to rewrite manifest namespaces automatically.

## 6. Collecting Evidence Across Release Stages

A release evidence record should be a structured bundle answering **who deployed what, from which source, where, when, and whether criteria passed**. Never confuse a release record with dumping raw sensitive cluster data.

| Stage | Evidence to Archive | Mandatory Check |
| --- | --- | --- |
| Review | Pull/change request ID, reviewers, merge commit | Approved branch and repository |
| Build | CI run ID, builder, source commit, dependency lock, image digest | Registry digest matches built artifact; tests/scans/attestations meet policy |
| Manifest | GitOps commit, Helm chart revision/values, Kustomize overlay, rendered manifest hash | Image and config refs match digest/version; validation passed |
| Pre-deploy | Cluster identity, namespace, API version, quota/capacity, baseline health | Target cluster verified; go-ahead and rollback preconditions met |
| Apply/sync | Tool, operator/service account, timestamp, API response, diff/desired generation | API server accepted manifests; no unexpected field ownership conflicts |
| Rollout | Deployment generation, `observedGeneration`, ReplicaSet revision, updated/ready/available Pods | New Pods genuinely ready; replica counts and strategy satisfied |
| Runtime | Spec image, runtime `imageID` per Pod/container, config ref, node/zone | Zero unexpected Pods or mismatched images from mutable tags |
| User verification | Smoke tests, route/TLS, Service endpoints, pre/post latency/error/traces | SLOs hold across sufficient observation window |
| Closure | Release outcome, links to access-controlled logs/metrics, rollback decision | Record retains integrity, auditability, and proper retention |

Never store CI tokens, kubeconfigs, private keys, Secret payloads, or plaintext Secret YAML inside evidence systems. For short-retention data like Events or Pod logs, ship **filtered/redacted** records to an approved observability/audit store if long-term traceability is required.

### 6.1. Minimal Release Record Template

```yaml
# Illustrative format for a release evidence system, NOT a Kubernetes API object.
releaseId: "2026-11-29.1"
service: catalog
environment: prod
clusterId: "prod-cluster-example"
namespace: shop
source:
  repository: "git.example.org/platform/catalog"
  commit: "0123456789abcdef0123456789abcdef01234567"
build:
  ciRunId: "ci-2841"
  imageDigest: "sha256:1111111111111111111111111111111111111111111111111111111111111111"
desired:
  manifestRevision: "gitops-commit-example"
  configRevision: "12"
  helmChartVersion: "2.3.0"
observed:
  deploymentGeneration: 18
  observedGeneration: 18
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
verification:
  rolloutStatus: "passed"
  smokeTest: "passed"
  sloCheck: "passed"
result: "accepted"
```

These values are **dummy data**, not proof of a real deployment. `clusterId` is a stable internal organizational identifier; kubeconfig context names can change and should not serve as sole proof. For runtime digests, detailed evidence should record every Pod/container if workloads use sidecars or mixed architectures.

A self-reported `passed` record from a pipeline still requires **verifiable logs or links to trusted systems**. Depending on audit rules, store checksums/signatures of rendered manifests and evidence bundles in immutable or audit-logged storage to detect post-hoc tampering.

## 7. Commands to Verify What Is Actually Running in Kubernetes

Example Deployment `catalog` in namespace `shop`, after confirming cluster context and read permissions. All commands below are read-only observations and do not mutate workloads.

### 7.1. Proving the API Server Accepted Desired State

```bash
kubectl config current-context
kubectl -n shop get deployment catalog -o wide
kubectl -n shop describe deployment catalog

# Compare desired generation with generation observed by Deployment controller.
kubectl -n shop get deployment catalog \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\t"}{.status.updatedReplicas}{"\t"}{.status.readyReplicas}{"\t"}{.status.availableReplicas}{"\n"}'

kubectl -n shop rollout status deployment/catalog --timeout=5m
```

`observedGeneration` matching `generation` shows the Deployment controller processed the current spec; alone **it does not prove** 3/3 replicas are ready or end-to-end requests succeed. `rollout status` can follow a moving rollout target unless revisions are pinned; where pipelines run concurrently, record revision/identity and verify no competing rollout intervened.

### 7.2. Tracing Deployment → ReplicaSet → Pod

```bash
kubectl -n shop get replicasets -l app.kubernetes.io/name=catalog -o wide
kubectl -n shop get pods -l app.kubernetes.io/name=catalog -o wide

# Inspect requested image and runtime-reported imageID for each container.
kubectl -n shop get pods -l app.kubernetes.io/name=catalog \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}{"="}{.image}{" "}{end}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

kubectl -n shop rollout history deployment/catalog
```

Verify Pods are actually **children of the target Deployment/ReplicaSet** via owner references and Pod labels, rather than trusting labels alone that might overlap across workloads. During rolling updates, old and new Pods coexist; `Terminating` or unready Pods must not be counted as healthy capacity.

`rollout history` and `deployment.kubernetes.io/revision` trace retained Pod template history. They are not infinite: `revisionHistoryLimit` and cleanup prune old ReplicaSets, and Deployment history omits full contents of referenced ConfigMaps/Secrets. Archive rendered manifests and config references out-of-cluster to guarantee accurate recovery.

### 7.3. Proving New Pods Serve Traffic via Service

```bash
kubectl -n shop get service catalog
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=catalog
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get hpa
```

Confirm EndpointSlices contain **ready** endpoints for the right Pods and ports, and run smoke tests using real hostnames, paths, and TLS from a client perspective. `kubectl get endpointslice` shows part of traffic distribution state, yet cannot prove firewalls, DNS, ingress, or external apps work. Compare latency, error rate, throughput, and logs/traces against pre-deploy baselines.

HPA may adjust replica counts mid-release; `spec.replicas` should not be treated as fixed if HPA owns scaling. `kubectl get hpa` and Deployment conditions distinguish valid autoscaling fluctuations from real drift.

### 7.4. Capturing Evidence Without Exposing Sensitive Data

Capture metadata like namespace, UID, generation, owner references, release annotations, image references, and test outcomes. When archiving `kubectl get -o yaml` or `helm get manifest`, filter/redact sensitive fields and secure storage; base64-encoded Secret `data` **is not encryption**. Never assume `kubectl describe` output is automatically safe to publish: annotations or Events may contain sensitive details written by tools or applications.

## 8. Separating Harmful Drift from Legitimate Controller Changes

**Configuration drift** is divergence between approved desired state and running observed state. Because multiple Kubernetes controllers write fields concurrently, not every YAML difference indicates a violation.

| Scenario | Actionable Drift? | Reason |
| --- | --- | --- |
| Deployment image manually changed from digest X to Y outside pipeline | Usually yes | Diverges from source of truth and may bypass approvals |
| HPA scales replicas up for CPU load within configured range | Usually no | Valid autoscaling behavior when replica ownership is assigned to HPA |
| API server populates defaults or `status` fields | Not treated as drift automatically | Admission and controllers legitimately own those fields |
| Sidecar injected by an approved admission webhook | Compare against policy, not raw text diff | Live Pods include policy-mandated containers; still track sidecar versions |
| ConfigMap edited outside Git while Pods still use old env vars | High risk | Desired config, cluster object, and runtime state are out of sync |
| Operator runs `kubectl set image` in incident without updating Git | Yes, if Git is authoritative | GitOps may revert it; reconcile emergency edits back to source |

Inspect `managedFields` and Server-Side Apply to see **which field manager owns each field** when needed. `kubectl.kubernetes.io/last-applied-configuration` is solely a client-side apply annotation in some workflows—it may be absent, stale, or contain sensitive data, and is not a reliable standalone source of release evidence.

### 8.1. Three-Layer Drift Verification

1. **Source ↔ rendered:** does Helm/Kustomize output match the approved commit's image digest, config references, namespace, labels, probes, and policies?
2. **Rendered ↔ API object:** do GitOps/CI-owned fields match the live Deployment/ConfigMap/Service, accounting for server defaults, admission mutations, SSA ownership, and HPA-managed fields?
3. **API object ↔ Pod runtime:** did the new ReplicaSet spawn Pods, which `imageID` is running, what config values were read at startup, and are endpoints ready?

When drift appears, investigate the **write source** before clicking Sync or forcing re-apply. With GitOps, understand auto-sync/self-heal/prune settings and managed resource scopes; careless pruning can delete older ConfigMaps/Secrets still referenced by active Pods or Jobs.

## 9. Rollbacks Must Reconstruct Both Image and Configuration

Rolling back to an old image while leaving a new ConfigMap can fail to restore prior behavior. Conversely, rolling back configuration against an incompatible running image also breaks. Treat a release as a **coupled bundle of artifacts and dependencies**:

```text
Release R17:
  source commit       = S17
  image digest        = I17
  rendered manifest   = M17
  config references   = C17
  secret version      = K17 (never store payload)
  database schema     = D17 / compatibility policy
  controller/policy   = related dependency versions
```

When rolling back, know which pieces **can actually revert**. Breaking database migrations, post-release writes, upgraded CRD schemas, or rotated Secrets can make reverting to an old image unsafe.

| Mechanism | Useful For | Important Limitations |
| --- | --- | --- |
| `kubectl rollout undo deployment/catalog` | Reverting to a retained Pod template revision | Does not restore ConfigMaps/Secrets, Services, HPAs, databases, or charts; may be overwritten by GitOps |
| Helm rollback revision | Re-applying stored Helm release state | Requires manifest/CRD/API compatibility; does not undo external data changes |
| Git revert / selecting approved manifest commit | Fits GitOps workflows with review/audit history | Must re-render/validate against current cluster; verify image digests and config refs still exist |
| Canary / traffic rollback | Shifting traffic away from a faulty version | Works only if the previous version and dependencies remain able to serve |

An effective recovery plan documents **before deployment**: prior release's image digest, manifests/configs, source-of-truth rollback path, expected duration, traffic shift steps, verification tests, and decision authority. Under GitOps, avoid rolling back manually via `kubectl` only for GitOps to flip it back; coordinate through the desired-state source.

## 10. Runbook for Verifying a Production Release

Example runbook for a 3-replica `catalog` release with an identically named Service; concrete thresholds/SLOs must match your real system.

### Step 1 — Confirm Inputs and Baseline

Record cluster identity, context, namespace, release ID, approver, source SHA, image digest, chart/overlay, and config version. Verify CI run and artifact signatures per policy. Check quotas, node headroom for rollout surge, PDBs, and external dependencies. Capture baseline p95/p99 latency, error rate, success rate, queue backlog, and available replicas beforehand.

### Step 2 — Validate Rendered Manifests and API Schema

Render using exact target values/overlays; verify zero unapproved mutable image tags, valid ConfigMap/Secret references, zero plaintext Secrets, and traceability metadata. Run validation/diffs on compatible staging; when deploying to production, re-verify context/identity before writing. Archive **a hash and protected copy** of the rendered manifest rather than relying on source templates alone.

### Step 3 — Apply or Sync via One Authoritative Mechanism

Let the authorized GitOps controller or deployment pipeline execute the change; avoid multiple actors updating fields inconsistently. Record tool run ID, timestamp, admission outcome, and any conflicts. Once the API server accepts manifests, wait on controllers rather than declaring release success prematurely.

### Step 4 — Verify Generation and Runtime Images

Inspect Deployment/ReplicaSet/Pods per Section 7 commands: `generation`, `observedGeneration`, updated/ready/available replicas; zero Pods stuck in `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, or prolonged unready states. Match Pod `spec.image` and `imageID` against approved digests/attestations, accounting for multi-arch manifest lists. Confirm the config revision referenced by the Pod template.

### Step 5 — Verify Traffic and SLOs

Check Service/EndpointSlices and run smoke tests across real ingress paths, verifying hostname, TLS, and routing. Observe long enough post-rollout to catch load-triggered regressions: latency, request errors, DB saturation, queue lag, HPA behavior, and ingress errors. Mark `accepted` only when **service signals** meet criteria, not merely when Pods report Ready.

### Step 6 — Close Release or Roll Back

If healthy, archive the evidence bundle with timestamps, release ID, protected audit/CI/metrics links, observed Pods/digests, and closure time. If SLOs degrade, halt further rollout/canary progression, isolate failure layer, execute the prepared rollback, and measure recovery. Never delete incident evidence or falsify a release record as `passed` without verification.

## 11. Diagnosing Common Discrepancies

### 11.1. Two Pods Share an Image Tag Yet Behave Differently

**Symptom:** `kubectl get deployment` shows `catalog:stable`, yet an older Pod behaves differently from a newly autoscaled Pod. **Explanation:** the tag was overwritten; runtimes pulled different digests at different times. **Inspect:** `status.containerStatuses[].imageID` per Pod plus registry/CI history. **Fix:** pin digests in manifests, enforce immutable tags and registry protection policies; roll out cleanly to unify Pods.

### 11.2. ConfigMap Updated Yet App Ignores New Feature Flag

**Symptom:** `kubectl get configmap` shows `FEATURE_SEARCH=enabled`, yet Pods still run old config. **Explanation:** app reads env vars at container startup without hot-reloading. **Inspect:** Pod `spec.envFrom`/`env`, container start times, referenced ConfigMap name, Pod template generation. **Fix:** use versioned ConfigMaps or template checksum annotations, execute a rolling update with capacity headroom, and verify post-rollout behavior.

### 11.3. Helm Reports Deployed Yet `catalog` Is Unavailable

**Symptom:** Helm status is `deployed` while Deployment shows `1/3` available. **Explanation:** Helm release state and workload readiness are separate layers; depending on flags, Helm can finish once objects exist before workloads are ready. **Inspect:** `describe deployment`, Pod events, image pulls, readiness probes, quotas, scheduling, and EndpointSlices. **Fix:** resolve root cause, add appropriate wait/timeout/atomic flags in pipelines, and still verify external SLOs.

### 11.4. GitOps Keeps Reverting an Emergency Fix

**Symptom:** operator runs `kubectl set image` during an outage, and minutes later the image reverts to the prior version. **Explanation:** GitOps continuously reconciles against the approved Git commit. **Fix:** apply emergency changes via an audited, approved source-of-truth workflow; if pausing sync temporarily, set strict time limits and owners. Never treat repeated manual overrides fighting the controller as a stable strategy.

### 11.5. New Release Runs Right Image Yet Fails Secret Config

**Symptom:** Pods run the expected digest yet database connections are rejected. **Explanation:** cluster/provider Secrets rotated while Pod env vars stayed stale or references point to the wrong version. **Safe inspection:** inspect Secret name/UID/resourceVersion if needed, Secret controller sync status, rotation timestamps, and functional tests—**never dump Secret contents to logs**. **Fix:** sync references and reload/rollout processes, verify which credentials expired, and retest app behavior.

### 11.6. Deployment Rollback Finished Yet Errors Persist

**Symptom:** `kubectl rollout undo` completes and image reverts, yet requests continue failing. **Explanation:** ConfigMaps, Secrets, DB schemas, Service rules, and state outside Pod templates do not roll back automatically. **Fix:** compare previous release evidence against current state, revert only compatible components, verify permissions/routes/storage/downstream systems, and coordinate GitOps desired state.

## 12. Practice Checklist and Exercises

| Verification Question | Completion Criteria |
| --- | --- |
| Known which Git source and CI run built the image? | Traceable commit, builder, artifact digest, and trusted audit link |
| Is the image referenced immutably? | Digest pinned or equivalent verified registry immutability policy enforced |
| Was the final rendered manifest archived/checked? | Environment-specific render saved with controlled hash/validation/diff |
| Are ConfigMaps/Secrets traceable? | References/IDs/versions recorded without leaking Secret payloads; rollout/reload clear |
| Did the API server accept the right desired generation? | `generation` and `observedGeneration` match with no admission/conflict errors |
| Do Pods run the expected artifact? | Owner/ReplicaSet verified; Pod `spec.image` and runtime `imageID` reconciled |
| Does the Service serve the right version? | Endpoints ready; smoke tests, latency/error rates, and SLOs pass |
| Is drift handled via the right authority? | HPA/admission fields distinguished from unauthorized edits; single source of truth |
| Is rollback reproducible? | Image, manifests, configs, Secret refs/versions, data constraints, and restore test ready |
| Is evidence secured and queryable? | Metadata/attestations/metrics audited, retained, and free of leaked keys or Secrets |

### Self-Practice Questions

1. Two Pods share `spec.image: catalog:stable` yet report different `imageID`s. What likely happened, and why does `imagePullPolicy: Always` not guarantee uniform releases?
2. A Deployment has `metadata.generation=18` and `status.observedGeneration=18`, yet `availableReplicas=1/3`. Can you mark the release successful? Which layers must you investigate?
3. A ConfigMap mounted via `envFrom` is updated at the API server. Why do running Pods still read old values? Describe two traceable config-update strategies.
4. What different things do Helm chart `version=2.3.0`, `appVersion=1.4.2`, image digest `sha256:...`, and Git commit `S17` represent? Which fields belong in a release record?
5. GitOps reports `Synced` while a Service has zero ready endpoints. What evidence will you gather across Deployment, ReplicaSet, Pod, Service, and user-facing telemetry?
6. Why is `kubectl rollout undo` insufficient to revert ConfigMaps, Secrets, and database schemas? When are Git reverts or traffic rollbacks required?
7. To record evidence of a Secret rotation without exposing payloads, what metadata should you store? Which command outputs must never be printed to public CI logs?
8. Design a release evidence record covering `staging` and `prod` showing the exact same image digest deployed with differing config revisions and their corresponding smoke test results.

### References

- [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/) — tags, digests, pull policies, and container image usage.
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollouts, ReplicaSets, revisions, and Deployment status.
- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — how configurations are injected into Pods and update behaviors.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — managing sensitive data and workload references.
- [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/) — field management and manifest ownership conflicts.
- [Kubernetes: Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — rendering/transforming and environment-specific configuration.

**Completion criteria:** a release can be traced from **source commit and immutable image digest**, through **approved manifest and config versions**, to **actual running Deployments/Pods** and **proof of stable user service**. When drift or incidents occur, operations teams possess sufficient evidence to explain what changed and restore a known-good state rather than knowing only that a deploy command once exited cleanly.

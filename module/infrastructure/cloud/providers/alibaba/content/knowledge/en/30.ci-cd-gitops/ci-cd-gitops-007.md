# GitOps for ACK with Git-Managed Configuration

## 1. Objectives and Real-World Scenario

In the `CLOUD_PROVIDERS_ALIBABA` module, applications commonly run on **Container Service for Kubernetes (ACK)**, pull container images from **Alibaba Cloud Container Registry (ACR)**, and use **VPC**, **RAM**, **OSS**, databases, and event services. When multiple teams interact with Kubernetes via `kubectl apply`, Helm CLI, consoles, and CI scripts, live cluster state can drift away from reviewed configuration. Determining **who deployed which version**, **whether out-of-band changes occurred**, and **how to restore a safe version** becomes difficult.

**GitOps** manages deployments by keeping the **desired state** in Git and using an **in-system controller** that continuously reconciles live cluster state against Git. Within the Alibaba Cloud ecosystem, learners can self-host **Argo CD** or **Flux** on ACK, or use **ACK One GitOps** (Argo CD managed by ACK One Fleet) to distribute configurations across multiple clusters.

This lesson belongs to the **CI/CD and GitOps** chapter, focusing on **GitOps for ACK with Git-managed configuration**. After studying it, you will be able to:

1. Explain the **Git → render manifest → reconcile → ACK** model, distinguishing CI from CD and desired state from observed state.
2. Structure a repository with **Kustomize base/overlays** for dev, staging, and production; manage ACR image versions using immutable tags or digests.
3. Declare an **Argo CD Application** targeting Git and ACK, interpret `Synced`/`OutOfSync` and `Healthy`/`Degraded` statuses, and understand `automated`, `prune`, and `selfHeal` options.
4. Organize promotions via PRs, pre-deploy checks, rollbacks via **Git revert**, drift remediation, and emergency break-glass permissions.
5. Control RAM/RBAC, Git, registry, and secret permissions; avoid storing raw credentials or unencrypted Kubernetes Secrets in Git.
6. Monitor reconciliation latency, sync failures, image pull errors, rollouts, and multi-cluster operational costs.

**Running scenario:** A development team builds a Spring Boot API named `order-api`, with Java containers built in CI and pushed to ACR. Two ACK clusters exist: staging and production. The platform team operates the GitOps controller, developers only submit code changes and pull requests, and production updates only after authorized approvals.

> **Scope note:** Cluster names, repositories, domains, namespaces, and digests below are **illustrative examples**, not ready-to-run production configs. Specific ACK One GitOps procedures reference Alibaba Cloud documentation as of **2026-11-29**; service availability, regions, add-ons, and versions must be verified on your active account.

## 2. Four Foundational Concepts of GitOps

| Concept | Meaning | Example |
| --- | --- | --- |
| **Declarative** | Describes *what the system should look like*, not a sequence of imperative commands | Kubernetes `Deployment`, `Service`, `Ingress`, `ConfigMap` in Git |
| **Versioned & immutable history** | Every change has a commit, PR, author, review, and auditability | PR updating the application's image digest |
| **Reconciliation** | Controller compares Git and cluster states, reporting diffs or applying changes to converge | Argo CD flags `OutOfSync` when someone edits an image via `kubectl set image` |
| **Pull-based CD** | Controller reads Git and applies deployments within granted permissions | CI does not need a kubeconfig with production deploy access |

**GitOps does not mean "Git automatically secures the system."** If users can push directly to the production branch or the controller holds broad cluster-admin rights, GitOps merely deploys bad changes faster. Branch protection, approvals, least privilege, and pre-sync validation remain essential.

### 2.1. Git Is the Source of Desired State, Not All State

Kubernetes holds many **runtime state** fields such as `status`, `resourceVersion`, Pod IPs, endpoints, HPA-adjusted replica counts, and fields managed by other controllers. **Never commit runtime fields** into desired manifests. Git manages permitted configuration (images, environment settings, resources, network policies), while ACK controllers own observed runtime state.

Meanwhile, **GitOps does not replace CI**: building the app, running tests, scanning images, signing provenance, and pushing to ACR remain CI responsibilities. GitOps starts at updating deployment configuration (manifests/Helm values/Kustomize overlays)—Argo CD does not run Maven or Docker builds during sync.

```mermaid
flowchart LR
    DEV["Developer: code commit"] --> CI["CI: test, scan, build"]
    CI --> ACR["ACR: immutable image digest"]
    ACR --> PR["PR updating deployment repo"]
    PR --> REVIEW["Review / policy / approval"]
    REVIEW --> GIT["Git: desired Kubernetes manifests"]
    GIT --> ARGO["Argo CD / ACK One GitOps"]
    ARGO --> ACK["ACK cluster: apply & reconcile"]
    ACK --> OBS["Rollout, health, logs, metrics"]
    OBS --> ARGO
```

### 2.2. Push-Style CI/CD vs. Pull-Based GitOps

| Characteristic | Push Deployment from CI | Pull-Based GitOps |
| --- | --- | --- |
| Where cluster permissions live | Typically in CI runners/jobs requiring protected kubeconfigs/tokens | Controller holds cluster rights; CI only proposes Git changes |
| Deployment history source | CI logs and deploy runs | Git commits/PRs + Argo CD sync history |
| Drift detection | Requires separate comparison jobs | Argo CD continuously compares Git against live Kubernetes |
| Auto-fixing out-of-band edits | Not built-in by default | Can enable `selfHeal` per policy |
| Rollback method | Run job or command deploying prior version | Revert/update Git, sync, and verify rollout |
| Risks | Compromised pipeline, config scattered across jobs | Compromised repo/Argo CD, misconfigured prune or self-heal |

Do not let CI run `kubectl apply` directly **while** Argo CD manages the exact same resources. Two actors will continually overwrite each other, obscuring ownership.

## 3. Two GitOps Deployment Models on Alibaba Cloud

### 3.1. ACK One GitOps: Managed Argo CD

**ACK One Fleet** provides managed Argo CD operated by Alibaba Cloud. Once GitOps is enabled on a Fleet and ACK clusters are attached, teams can manage multiple clusters via a centralized Argo CD UI/CLI with integrated login and RBAC.

Typical prerequisites:

1. An **ACK One Fleet instance** with Fleet management enabled.
2. Target ACK clusters registered/associated with the Fleet.
3. GitOps enabled on the Fleet; access Argo CD console or CLI per ACK One guides.
4. Git repository connected with read-only credentials.
5. Applications created for authorized clusters/namespaces with chosen sync policies.
6. RAM, Argo CD Projects/RBAC, and target cluster permissions configured.

**Advantages:** avoids operating HA Argo CD servers/controllers, TLS, upgrades, and multi-cluster control planes yourself. **Limitations:** subject to ACK One supported regions/features, quotas, and Fleet permissions; do not assume it replaces every custom setting of self-managed Argo CD.

### 3.2. Self-Managed Argo CD on ACK

Argo CD can be installed in a dedicated namespace (typically `argocd`) using version-pinned **official** Helm charts, operators, or manifests. Your team owns:

- HA, CPU/memory, backup/restore, TLS, ingress, and access to Argo CD.
- Upgrading Argo CD/CRDs and patching vulnerabilities.
- Secrets for reading Git and cluster credentials, RBAC, and AppProjects.
- Monitoring controller/repo-server/application-controller health and sync failures.

Self-managed Argo CD fits teams needing deep customization or not yet using ACK One Fleet, at the cost of higher operational overhead.

### 3.3. Flux CD as an Alternative

**Flux** also implements GitOps using `GitRepository`/`OCIRepository`, `Kustomization`, and `HelmRelease` to reconcile clusters against sources. Argo CD is unnecessary if an organization standardizes on Flux, but **never run Flux and Argo CD managing the same resources simultaneously**. This lesson's labs use Argo CD/ACK One because Alibaba Cloud's official GitOps offering is built on Argo CD.

| Decision | Choose ACK One GitOps | Choose Self-Managed Argo CD |
| --- | --- | --- |
| Multiple ACK clusters, want lower controller ops | Strong fit | Possible, requires managing control plane |
| Need native Fleet/SSO | Built-in integration | Must integrate separately |
| Need deep version/config control | Constrained by managed service capabilities | More flexible, higher operational burden |
| Single ACK cluster for learning | Viable if Fleet already exists | Often simpler in labs |
| Tenant/permission isolation requirements | Argo Projects/RBAC + Fleet integration | Argo Projects/RBAC + cluster identities |

## 4. Preparing the Environment and Security Boundaries

### 4.1. Pre-Flight Checklist

- **ACK:** target cluster active on a supported version; operators have permission to inspect clusters and create approved namespaces and ServiceAccounts.
- **Git:** deployment repository (GitHub, GitLab, or internal Git server) with branch protection, CODEOWNERS, PR reviews, and auditing.
- **ACR:** image repository in the right region, separating CI push rights from ACK pull rights; never enable anonymous pull just to bypass credential errors on private images.
- **GitOps:** ACK One Fleet has GitOps enabled or Argo CD installed, admin TLS active, valid repo credentials.
- **Network/VPC:** cluster/GitOps controller has DNS/TLS connectivity to Git and ACR; nodes can pull images via appropriate Security Groups/NAT/private endpoints.
- **RAM/Kubernetes RBAC:** no RAM root AccessKeys; never grant cluster-admin to every developer.
- **Observability:** `kubectl`/Argo CD UI, Events, CloudMonitor/ARMS/SLS, and health endpoints.
- **Backups:** Git declarations are versioned; stateful resources (PVCs, databases, OSS) need backups independent of Git.

For production, build **staging first**, onboard one easily reversible application, and expand gradually. Labs can be run without Alibaba Cloud by designing manifests and running `kustomize build`; **never claim ACK deployment succeeded** without verifying against a real cluster.

### 4.2. Three Permission Sets Never to Confuse

| Layer | Needed By | Least Privilege |
| --- | --- | --- |
| **Git repository** | CI updating deployment repo, Argo CD reading desired state | CI pushes only to required bot branches/PRs; Argo CD usually read-only |
| **Alibaba Cloud RAM/ACR** | CI building/pushing images, ACK nodes pulling private images | Short-lived tokens or repo-scoped roles, never account-wide static keys |
| **Kubernetes + Argo CD RBAC** | Controller syncing Deployments/Services/ConfigMaps into namespaces | AppProjects restrict repos/destinations; cluster ServiceAccounts/Roles scoped tightly |

Git permissions **do not automatically grant** Kubernetes permissions; Argo CD Project rights **do not replace** cluster RBAC. Also, the Argo CD controller itself might be over-privileged even if developers only have PR access, so audit the controller's service account too.

## 5. Git Repository Design: Code and Deployment Config

### 5.1. Two Repositories or One Monorepo?

The **two-repo pattern** makes permission isolation straightforward:

- `order-api-source`: Spring Boot Java code, unit/integration tests, Dockerfile, CI pipeline; holds no kubeconfigs or production secrets.
- `order-api-deploy`: Kubernetes manifests/Kustomize overlays, Argo CD Application/AppProject/ApplicationSet definitions, policy tests, and promotion history.

GitOps also works in a monorepo if paired with CODEOWNERS, protected paths, branch policies, and clear separation between app source and production deployment configs.

Example deployment repository layout:

```text
order-api-deploy/
├── README.md
├── apps/
│   └── order-api/
│       ├── base/
│       │   ├── kustomization.yaml
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── overlays/
│           ├── staging/
│           │   └── kustomization.yaml
│           └── production/
│               └── kustomization.yaml
├── argocd/
│   ├── projects/
│   │   └── order-team.yaml
│   └── applications/
│       ├── order-api-staging.yaml
│       └── order-api-production.yaml
└── policies/
    └── README.md
```

**Never store** `kubeconfig`, `.env` files containing keys, base64-encoded `Secret`s, registry passwords, or AccessKeys in the repo. Kubernetes `Secret.data` is merely base64-encoded, **not secure encryption**.

### 5.2. Choosing How to Express Configuration

| Approach | Advantage | When to Consider |
| --- | --- | --- |
| **Plain Kubernetes YAML** | Explicit, easy to learn, directly diffable | Few environment variations |
| **Kustomize base + overlays** | Shares common resources while varying images/replicas/namespaces per environment | Multiple environments, clear diff reviews |
| **Helm chart + values** | Broad template/chart ecosystem, handles many parameters | Need strict chart version and values control |
| **Jsonnet/CUE or CMP** | High customizability | Only when the organization can maintain custom rendering tools |

This lesson uses **Kustomize** to avoid complex templating engines. Argo CD supports both Kustomize and Helm, so GitOps principles remain identical regardless of rendering tool.

## 6. Practicing Kustomize for a Spring Boot Application

### 6.1. Base Deployment

File `apps/order-api/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  labels:
    app.kubernetes.io/name: order-api
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app.kubernetes.io/name: order-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: order-api
          # Base placeholder: overlays must override before deployment.
          image: order-api:replace-me
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 25
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 200m
              memory: 384Mi
            limits:
              memory: 768Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Assumptions:** the image runs as UID 10001, does not write to the root filesystem, and exposes Spring Boot Actuator `/actuator/health/liveness` and `/actuator/health/readiness`. If the app needs temp or log directories, mount permission- and size-bounded `emptyDir`/PVCs rather than turning off `readOnlyRootFilesystem` to silence errors.

`serviceAccountName: order-api` requires a ServiceAccount created via **separately managed configuration** or included in base. For the lab, add this file:

File `apps/order-api/base/serviceaccount.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
automountServiceAccountToken: false
```

The app does not call the Kubernetes API, so it needs no auto-mounted token. If using RRSA to access Alibaba Cloud services, configure the ServiceAccount and projected token per official integration docs instead of copying this verbatim.

### 6.2. Base Service and kustomization

File `apps/order-api/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

File `apps/order-api/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
  - serviceaccount.yaml
commonLabels:
  app.kubernetes.io/part-of: order-platform
```

**Note:** this example uses `commonLabels` for teaching; Kustomize can alter selectors when adding labels to existing resources. For production deployments, consider `labels` with `includeSelectors` per your Kustomize version, and **never arbitrarily change immutable selectors** on running Deployments.

### 6.3. Staging Overlay

File `apps/order-api/overlays/staging/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: order-staging
resources:
  - ../../base
images:
  - name: order-api
    newName: registry.ap-southeast-1.aliyuncs.com/example/order-api
    newTag: "git-a1b2c3d"
replicas:
  - name: order-api
    count: 1
```

### 6.4. Production Overlay

File `apps/order-api/overlays/production/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: order-production
resources:
  - ../../base
images:
  - name: order-api
    newName: registry.ap-southeast-1.aliyuncs.com/example/order-api
    # Replace PLACEHOLDER with 64 hex chars from ACR/CI.
    digest: sha256:REPLACE_WITH_REAL_SHA256_DIGEST
replicas:
  - name: order-api
    count: 3
```

**Why does production use a digest?** Tags can be overwritten unless blocked by registry/policy. A `sha256:...` digest identifies the exact **built image content**; for reliable rollbacks, retain old digests and provenance metadata. With multi-platform manifest lists, verify whether the digest refers to the manifest list or a single architecture compatible with your nodes.

### 6.5. Validating Rendered Output Before Pushing

On an admin machine with Kustomize-enabled `kubectl` or a compatible standalone Kustomize CLI:

```bash
# Local render only: makes no changes to ACK.
kubectl kustomize apps/order-api/overlays/staging
kubectl kustomize apps/order-api/overlays/production

# If using standalone tool:
kustomize build apps/order-api/overlays/staging

# Pipe output into an approved CI validator
# to check policies, schemas, resource limits, and image provenance.
```

Inspect the rendered YAML carefully: namespace, replicas, image, Service selectors, probes, and securityContext must match requirements. Specifically ensure `order-api:replace-me` or placeholder digests never reach real environments. `kubectl apply -k` performs direct deployment; once Argo CD owns the workload, **do not use it for routine deployments**—use it solely for CI rendering/validation.

## 7. Building Images in CI, Storing in ACR, and Updating Git

### 7.1. Clear Separation Between CI and GitOps

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Runner
    participant ACR as Container Registry
    participant Git as Deployment Git
    participant Argo as ACK One GitOps / Argo CD
    participant ACK as ACK Cluster
    Dev->>CI: Merge code & run pipeline
    CI->>CI: Test, dependency scan, build, image scan
    CI->>ACR: Push immutable image version
    ACR-->>CI: Image digest
    CI->>Git: Open PR updating overlay digest/tag
    Git-->>Dev: Review & approval
    Dev->>Git: Merge PR
    Argo->>Git: Watch commits/manifests
    Argo->>ACK: Sync resources per permissions
    ACK-->>Argo: Sync & health state
```

**CI** needs **ACR repository push rights** without necessarily holding production kubeconfigs; **Argo CD** needs **Git read rights** and permission to apply manifests in ACK without needing application source code or build secrets.

### 7.2. Image Naming and Traceability

A release should bind:

- Source Git commit SHA, build ID, and key dependency versions.
- Immutable tag or ACR digest; never deploy production with `latest`.
- Unit/integration test results, SAST/secret scans, container vulnerability scans, SBOMs, and provenance when supported.
- The image digest recorded in the **deployment repository**, independent of whether CI creates a new tag.

Example workflow (CI pseudocode, credential-free):

```text
on source merge to main:
  1. mvn -B verify
  2. build OCI image for Java application
  3. scan dependencies + image; enforce policy gate
  4. push ACR image tag "git-<short-commit>"
  5. fetch the immutable image digest from ACR
  6. create deployment-repo PR:
       apps/order-api/overlays/staging/kustomization.yaml
       images.digest = "sha256:<actual-digest>"
  7. wait for PR approval and checks
  8. Argo CD reconciles after merge
```

To prevent "commit-like" tags from being overwritten anyway, enable tag protection/registry immutability policies and pin digests in production. Pulling private images from ACR requires **read/pull** rights, distinct from CI's **write/push** rights.

### 7.3. ACK Pulling Private Images from ACR

Depending on ACR edition and creation date, you can use:

1. `imagePullSecrets` managed and rotated by a security controller—never commit raw Docker passwords to Git.
2. ACK's `aliyun-acr-credential-helper` where supported by version/region/edition to obtain temporary credentials.
3. **RRSA/RAM role** integration per cluster type and component; verify cross-account/cross-region behavior when using ACR Enterprise Edition.

**Important 2026 limitation:** the credential-free add-on for **ACR Personal Edition** supports only instances created **on or before 2024-09-08** per provider policy; starting **2026-05-28**, pulling Personal Edition via this mechanism must match configured regions. For ACR Enterprise Edition, verify helper/cluster version compatibility and cross-account setup. Never make a registry public just to resolve `ImagePullBackOff`.

## 8. Declaring Argo CD Applications for ACK

### 8.1. Connecting Repositories and Clusters

With **ACK One GitOps**, open the Fleet/GitOps console, connect the deployment repo using a **read-only deploy key/token**, attach clusters through Fleet, and verify registered cluster details. With **self-managed Argo CD**, configure repositories, credentials, and cluster permissions per your internal process.

**Read-only** observation commands once `argocd` CLI and a valid login session are available:

```bash
argocd version --client
argocd repo list
argocd cluster list
argocd proj list
```

Do not blindly assume the cluster is named `in-cluster` or reachable at `https://kubernetes.default.svc`. **ACK One Fleet uses a list of registered clusters**; retrieve the exact `name`/`server` from the console/CLI and set it in `Application.spec.destination`.

### 8.2. Staging: Auto-Sync Without Auto-Prune

Manifest `argocd/applications/order-api-staging.yaml` (update repository, cluster, and namespace before use):

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: order-api-staging
  namespace: argocd
spec:
  project: order-team
  source:
    repoURL: https://git.example.com/platform/order-api-deploy.git
    targetRevision: main
    path: apps/order-api/overlays/staging
  destination:
    name: ack-staging
    namespace: order-staging
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - PruneLast=true
```

**Meaning:**

- `targetRevision: main` watches a protected branch; Argo CD tracks new commits. Systems requiring release freezes can pin a CI-generated Git tag/SHA.
- `path` points to the exact overlay; Argo CD auto-detects Kustomize when `kustomization.yaml` is present.
- `automated.enabled: true` lets the controller auto-sync when diffs appear.
- `selfHeal: true` reverts live out-of-band changes on managed fields back to Git when reconciliation permits.
- `prune: false` means **do not automatically delete** resources removed from Git. This is safer during initial adoption and can be enabled conditionally later.
- `PruneLast=true` takes effect only when pruning actually runs; it does not turn `prune: false` into auto-prune.

**Important note:** `metadata.namespace: argocd` in this example reflects **self-managed** Argo CD or wherever Application CRs reside; with **ACK One Fleet**, Applications may need to be created via the Argo CD UI/CLI or applied to the **Fleet control plane** rather than applied arbitrarily to an ACK workload namespace. ACK One docs specify Fleet connectivity—do not assume every target cluster carries the Application CRD.

### 8.3. Production: Using Manual Sync + Approval

Manifest `argocd/applications/order-api-production.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: order-api-production
  namespace: argocd
spec:
  project: order-team
  source:
    repoURL: https://git.example.com/platform/order-api-deploy.git
    targetRevision: main
    path: apps/order-api/overlays/production
  destination:
    name: ack-production
    namespace: order-production
  syncPolicy:
    # Automated omitted: production requires manual sync.
    syncOptions:
      - PruneLast=true
```

**Manual sync** is not inherently safe: an authorized Argo CD user can still sync a broken manifest. Require PR approvals and change/rollout checks. When applying to production, review `diff` and the `sync plan` in the Argo CD UI/CLI first; only after approval, execute:

```bash
# Inspect first; substitute your real app name and granted Argo CD permissions.
argocd app get order-api-production
argocd app diff order-api-production

# Run only after QA/approvals are complete.
argocd app sync order-api-production
argocd app wait order-api-production --health --sync --timeout 300
```

`argocd app wait` checks only Argo CD/Kubernetes reported status; it does not replace HTTP smoke tests, p95 metrics, database migration verification, or business checks.

### 8.4. Creating Applications in Practice

**Self-managed Argo CD:** administrators can bootstrap AppProjects/Applications **once** via `kubectl apply` into the `argocd` control-plane namespace, then place Argo CD/ApplicationSets themselves under declarative management per bootstrap procedures.

**ACK One GitOps:** use the Fleet-integrated **Argo CD Console or CLI**; do not assume target cluster kubeconfigs can manage Application CRDs. The logical steps are: add repo → select project/target cluster → define path/branch/sync policy → Create → Sync/monitor.

## 9. AppProject and Multi-Tenant Permissions

### 9.1. Preventing Applications from Deploying to Unauthorized Targets

Argo CD **AppProject** restricts allowed Git sources and deployment destinations. Self-managed Argo CD example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: order-team
  namespace: argocd
spec:
  description: Order API application delivery
  sourceRepos:
    - https://git.example.com/platform/order-api-deploy.git
  destinations:
    - name: ack-staging
      namespace: order-staging
    - name: ack-production
      namespace: order-production
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ServiceAccount
```

**Note:** AppProject is an **Argo CD policy layer**, not cluster RBAC. `namespaceResourceWhitelist` here restricts namespace-scoped kinds, but verify how default/project rules treat other resource kinds in your actual policy. In production, avoid `sourceRepos: ["*"]` or wildcard destinations across all namespaces, especially in multi-tenant setups.

With ACK One GitOps, permission controls also span RAM/SSO, Argo CD local users/groups, and Project RBAC. Application teams do not need permission to edit AppProjects or register new clusters.

### 9.2. Permissions by Role

| Role | Git | Argo CD | Kubernetes/ACK |
| --- | --- | --- | --- |
| Developer | Open PRs for source and dev/staging overlays | Read-only app view or dev sync per policy | No cluster-admin needed |
| Release manager | Approve production PRs | Sync production applications with audit trail | No direct write kubeconfig needed |
| Platform/SRE | Manage AppProjects, repos, cluster registrations | Administer per responsibility | Required Roles/ClusterRoles, not unbounded |
| Security | Review policies, secret integration, signing/provenance | Audit logs, read-only | Audit RAM/RBAC/KMS |
| CI robot | Push ACR, open deployment-repo PRs | No sync rights needed if pull-based | Holds no production kubeconfig |

Establish a **break-glass** procedure for emergencies that records justification, expiration, and how changes are reconciled back into Git afterward. Never let everyone run `kubectl edit` directly in production only for `selfHeal` to wipe out the change silently.

## 10. Reconciliation: Sync, Health, Drift, and Deletion

### 10.1. Two Independent States

**Sync status** answers: "Do live manifests match the rendered Git revision?"

- `Synced`: no meaningful diff between desired and live per comparison rules.
- `OutOfSync`: a diff exists—due to un-synced Git commits, admin `kubectl` edits, HPA/controller field updates, or missing resources.

**Health status** answers: "Are resources working according to Argo CD's health checks?"

- `Healthy`: resources satisfy current health assessments.
- `Progressing`: rolling out or waiting on readiness.
- `Degraded`: workload has issues (CrashLoopBackOff, failed rollout, failing health check, etc.).
- `Unknown`/`Missing`: cannot be evaluated yet or resource does not exist.

An application that is **Synced yet Degraded** is still broken: Kubernetes received the exact manifest, yet containers fail to start, pull images, or reach the DB. An application that is **OutOfSync yet Healthy** still requires inspecting the diff before deciding on action.

### 10.2. Sync Flags to Understand Thoroughly

| Setting | Effect | Risk |
| --- | --- | --- |
| `automated.enabled: true` | Auto-syncs when diffs appear and conditions hold | Accidental merge deploys immediately |
| `selfHeal: true` | Reconciles live out-of-band changes back to Git | Overwrites emergency console/`kubectl` hotfixes |
| `prune: true` | Auto-deletes resources no longer in Git | Can accidentally delete Services/PVCs/CRDs if mismanaged |
| `allowEmpty: true` (with prune) | Allows an application to reconcile down to zero resources | Risk of wiping an entire app on path/config mistakes |
| `ignoreDifferences` | Ignores diffs on specific fields | Masks security drift if scoped too broadly |
| `retry` | Retries failed syncs with backoff | Needs bounds and alerts; never mask bad configs with endless retries |

**Safe starting point:** dev/staging can use auto-sync, `selfHeal: true`, and `prune: false`; production uses manual sync. Enable auto-prune only after testing deletion behavior, resource ownership, and data policies. Never enable `allowEmpty` in labs.

### 10.3. Drift Scenario When Someone Edits an Image via kubectl

Suppose Git specifies digest `sha256:AAA...` while an operator runs:

```bash
# Illustrative drift-causing action; DO NOT run in production.
kubectl set image deployment/order-api \
  order-api=registry.example.com/example/order-api:temporary-debug \
  -n order-staging
```

Argo CD reports `OutOfSync`; if `selfHeal` is on, the controller restores the Git image on the next reconciliation cycle. If self-heal is off, the app remains out of sync awaiting manual sync or a Git commit.

**Runbook:** cross-check the Argo CD diff, Git commits, Kubernetes Events, audit logs, and change tickets. If the live edit was a valid emergency fix, open a PR updating Git as soon as possible and consider temporarily pausing auto-sync per process. If unauthorized, reconcile back to Git and audit RAM/RBAC. Never set `ignoreDifferences: all` to silence alerts.

### 10.4. When HPA Adjusts Replica Counts

HPA dynamically scales a Deployment's `spec.replicas`, whereas Git may declare a static number. To avoid constant noise:

- Design HPA ownership clearly rather than letting Kustomize and HPA fight over replicas on every sync.
- If `ignoreDifferences` is needed, scope it tightly to the **exact Deployment, namespace, and `/spec/replicas` field**—never ignore the entire `spec`.
- In Argo CD, `ignoreDifferences` mainly affects diffing; if sync should also **respect ignored fields**, check `RespectIgnoreDifferences=true` and actual sync behavior.
- Audit other controllers like Kruise Rollout, mutating webhooks, service mesh sidecars, or KEDA and the fields they manage.

## 11. Promoting from Staging to Production

### 11.1. Git-Driven Release Workflow

1. CI builds a new image digest, runs tests, and scans for vulnerabilities.
2. CI or an image updater opens a **PR updating the staging overlay**.
3. Merge the PR after validation; Argo CD auto-syncs staging.
4. Run smoke/integration/E2E tests in staging; verify `Healthy`, latency, errors, and database compatibility.
5. Open a **production overlay PR** promoting the **exact digest that passed staging**; reviewed by the release owner.
6. After merge, the release manager inspects the diff in Argo CD production and performs **manual sync**.
7. Execute rolling/canary rollout, watching metrics and halt conditions.
8. Record Git SHA, image digest, UTC timestamp, approver, incident/change ID, and test evidence.

Never rebuild "the same tag" separately for production: doing so can produce a different image despite identical source. **Promote the exact immutable artifact**, or sign and verify provenance.

### 11.2. Integrated ACK One GitOps + ACR Pipeline

Per 2026-updated ACK One best practices, **ACR Enterprise Edition** can handle CI, ACK One GitOps **Image Updater** detects new images and writes updated tags/digests back to the deployment Git repo, and Argo CD syncs.

Sample flow:

```text
Commit code → ACR build & push image
   → Image Updater filters valid versions
   → Git write-back (commit or PR per policy)
   → Argo CD detects Git change
   → Dev auto-deploys
   → Staging/Production use approvals + canary rollout
```

Official prerequisites include Fleet/GitOps, separate source/deployment repositories, and rollout components on target clusters. **Do not assume image updater is always enabled or safe by default**: restrict the bot's Git write permissions, configure tag/version filters, and enforce branch protection so production reviews cannot be bypassed. For cross-region/multi-cluster promotion, review topology differences and additional steps carefully.

### 11.3. Canary and Progressive Delivery

Default Kubernetes **RollingUpdate** reduces downtime but lacks fine-grained traffic percentage control in many scenarios. When needed, use **Argo Rollouts** or **Kruise Rollout** per ACK One GitOps guides, paired with compatible ALB/Ingress/service mesh routers and metric gates.

Sample canary schedule:

| Stage | Target New Traffic % | Continuation Criteria |
| --- | ---: | --- |
| Step 1 | 5% | 5xx and p95 within SLO, no crashes |
| Step 2 | 25% | DB/OSS latency stable, no memory growth |
| Step 3 | 50% | Zero business regressions, rollback path verified |
| Step 4 | 100% | Health & SLOs pass over sufficient observation window |

Percentages above are **illustrative**, not something Argo Rollouts enforces without a traffic router. Replica-count canaries do not guarantee exact traffic ratios, especially under session affinity or uneven load.

## 12. Rollback in GitOps and Recovering from Failed Syncs

### 12.1. Preferring Rollback via Git Revert

Because **Git holds the desired state**, the most durable rollback is a **PR reverting the commit that updated the image digest/config**, followed by merging and syncing. This preserves decision history and avoids fighting auto-reconciliation. Example:

```bash
# Run in the deployment repository with reviewed branch permissions.
git log --oneline -- apps/order-api/overlays/production/

# Create a fix branch and revert the bad commit (exact SHA).
git switch -c rollback/order-api-production
git revert <commit-that-changed-production-overlay>

# Open a PR to the protected branch, then sync per production policy.
```

`git revert` does not undo **data written by the application**, incompatible database migrations, deleted OSS objects, or worker side effects; maintain separate schema/event/queue rollback plans and backups.

### 12.2. Why Not Use the Argo CD Rollback Button Arbitrarily?

Per Argo CD documentation, `argocd app rollback` **does not work when automated sync is enabled**; controller rollback history gets overwritten by the newer Git state on the next reconcile. For manual-sync production apps, it can be used in controlled situations, yet Git must still be updated afterward so desired state aligns. Where staging uses auto-sync, prefer Git reverts.

### 12.3. Runbook for Failed Argo CD Syncs

| Symptom | Where to Check | Action |
| --- | --- | --- |
| `ComparisonError` / repository unreachable | Argo CD repo credentials, DNS, TLS, Git URL/branch | Fix read-only creds/certificates; never disable TLS verification |
| Kustomize/Helm render error | `argocd app manifests`, `kustomize build`, chart version | Fix YAML/schema, open PR, then reconcile |
| `Forbidden` on apply | Cluster RBAC, AppProject destinations/allowlist | Adjust least-privilege permissions; never grant cluster-admin by default |
| `ImagePullBackOff` | `kubectl describe pod`, ACR region/credential helper | Verify digest, imagePullSecrets, RAM, network |
| `CrashLoopBackOff` | Logs, configs, probes, CPU/memory | Fix app/config, roll back release if needed |
| `Synced/Degraded` | Kubernetes rollout/health, application logs | Sync success ≠ business success |
| Continuous `OutOfSync` | HPA, mutating webhooks, field ownership | Apply narrow `ignoreDifferences` or fix ownership |
| Prune deleted needed resource | Git diff, Application history, policy | Disable auto-prune, restore via Git/backups |
| App deleted after changing Git path | Prune/allowEmpty/namespace/branch changes | Review deletion risk; disable auto-prune in production |
| Leaked credential in repo | Git history, CI logs, Argo repo secret | Revoke/rotate, run incident response, scan policies |

## 13. Secrets, Configuration, and Sensitive Data

### 13.1. Never Put Raw Secrets in Git

Kubernetes `Secret.data` is merely **base64-encoded**, not encrypted at rest in Git. Committing a raw `Secret` lets anyone with repo read access decode it. Use an organization-approved pattern such as:

- **External Secrets Operator** reading secrets from a vault (e.g., Alibaba Cloud KMS Secrets Manager via a supported provider/integration) and syncing Kubernetes Secrets into the cluster with minimal RAM/RRSA rights.
- **Secrets Store CSI Driver** or Alibaba Cloud/ACK-supported secret mounting mechanisms with explicit refresh and authorization.
- **SOPS + age/KMS** storing ciphertext in Git, decrypted only inside trusted pipelines/controllers with separate key management and auditing.
- **Sealed Secrets** or equivalent tooling if key management, cluster scope, and backup/restore policies are established.

Do not mix multiple mechanisms with unclear ownership. When migrating across clusters/regions, ensure decryption keys or IAM/RAM permissions are provisioned properly; ciphertext in Git is useless if KMS access or roles fail.

### 13.2. Normal Configuration vs. Secrets

| Data | Where Managed | Notes |
| --- | --- | --- |
| Replicas, image digest, resources, ports, probes | Git/Kustomize/Helm | Reviewable and diffable |
| Non-sensitive feature flags | Git or config service | Include rollout plan |
| DB passwords/API tokens | KMS Secrets Manager or dedicated secret backend | Never commit plaintext/base64 |
| ACR pull credentials | Credential helper/RRSA or controller-managed Secret | Scoped and rotated |
| RAM role name / service account mapping | Git if containing no secrets | Guard against privilege escalation |
| TLS private keys | Dedicated secret backend | Certificate lifecycle and read access control |
| Database migration state | Database/migration tool | Never auto-delete/revert via prune |

Combine Alibaba Cloud **KMS/OSS/VPC/RAM** with Kubernetes RBAC. A Pod having a `ServiceAccount` is not automatically authorized to read OSS/RDS/KMS; grant that access explicitly via supported identity integrations and audit it.

## 14. GitOps for Multiple Clusters and Multiple Teams

### 14.1. ApplicationSet

**Argo CD ApplicationSet** generates multiple `Application`s from one template across cluster/environment lists, reducing config duplication. Example targeting only **staging** and **test** (both sharing the same auto-sync policy):

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: order-api-nonprod
  namespace: argocd
spec:
  generators:
    - list:
        elements:
          - env: staging
            cluster: ack-staging
            namespace: order-staging
          - env: test
            cluster: ack-test
            namespace: order-test
  template:
    metadata:
      name: "order-api-{{env}}"
    spec:
      project: order-team
      source:
        repoURL: https://git.example.com/platform/order-api-deploy.git
        targetRevision: main
        path: "apps/order-api/overlays/{{env}}"
      destination:
        name: "{{cluster}}"
        namespace: "{{namespace}}"
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: true
```

This example requires a **test overlay** in the repo and an AppProject allowing namespace `order-test` on cluster `ack-test`. **Without both prerequisites, this is only a template** and cannot be applied immediately. For manual production, use a separate Application or ApplicationSet with matching policies rather than placing production inside an unconditional auto-sync AppSet. ApplicationSets own their child Applications; editing sync policies directly on child Applications can be overwritten by the ApplicationSet controller.

### 14.2. Multi-Tenant Isolation via Argo CD Projects

When multiple teams share an ACK One GitOps instance:

- Separate AppProjects by team/namespace/cluster and allowed repos.
- Differentiate permissions to create Applications, sync, override parameters, manage repositories, and edit AppProjects.
- Restrict destinations, resource kinds, and production approvers.
- Enforce tenant quotas, Namespace ResourceQuotas/LimitRanges, and Pod Security Admission.
- Audit Project RBAC alongside ACK One Fleet RAM/SSO.

Never allow application teams to add arbitrary source repos or target system namespaces like `kube-system`.

## 15. Observing and Controlling GitOps Costs

### 15.1. Key Metrics and Logs

| Metric | Meaning | Response |
| --- | --- | --- |
| Prolonged `OutOfSync` applications | Git manifest and live cluster diverge | Check drift, unsynced PRs, or controller health |
| `Degraded` applications | Workloads failing health checks | Investigate readiness, images, configs, dependencies |
| Sync duration / failure rate | CD latency and reliability | Inspect repo-server, cluster API, timeouts |
| Git revision → production live time | Promotion lead time | Separate approval wait time from reconciliation failures |
| ImagePullBackOff rate | ACR credential/network/digest issue | Inspect Events, helper logs, and registry |
| Controller CPU/RAM/reconcile queue | GitOps control-plane capacity | Scale/tune per docs; avoid overly frequent polling |
| Drift remediation lead time | Time to resolve out-of-band live edits | Review owners and break-glass logs |
| Rollback frequency / failed rollouts | Release quality | Improve tests, canaries, and policy gates |
| ACR storage/image retention | Image storage footprint | Prune old tags per policy while retaining rollback digests |
| ACK compute/network and Fleet usage | GitOps operational cost | Reconcile billing by region/edition |

Combine **CloudMonitor/ARMS**, **Simple Log Service (SLS)**, Kubernetes Events, and Argo CD metrics/notifications per your deployment setup. The GitOps controller provides rollout status, yet never replaces business metrics like `POST /orders` payment failures or DB/RDS latency.

### 15.2. Cost Impact

GitOps cuts manual toil, yet still incurs costs:

- ACK node/Pod resources, API server/reconciliation workloads.
- Self-managed Argo CD (server/controller/repo-server) or ACK One service fees under your chosen plan.
- ACR image builds, storage, pull traffic, and vulnerability scanning.
- Git hosting/CI runner minutes and policy checks.
- SLS/ARMS/CloudMonitor logs, metrics, and alerts.
- KMS/secret managers, private networking, and backup storage.

Set reasonable polling intervals/webhooks to avoid API quotas/throttling; never configure an image updater to scan the registry every second unnecessarily. Pricing and quotas depend on your exact **region, edition, and date**; this lesson provides no fixed unit prices.

## 16. Supply Chain Security and Governance

**GitOps guarantees config traceability, not artifact safety.** A pipeline can dutifully build an image from merged malicious code or poisoned dependencies. Enforce defense in depth:

1. **Git:** branch protection, required reviewers, CODEOWNERS, signed commits where mandated, private deployment repos, and auditing.
2. **CI:** dependency/SAST/secret scans, tests, SBOMs, build isolation, provenance/attestations; never put static AccessKeys in workflows.
3. **ACR:** least-privilege repo access, edition-appropriate image scanning/signing/immutability; pin digests before production.
4. **GitOps controller:** patch updates, TLS, read-only repo credentials, AppProject scoping, scoped target cluster permissions.
5. **ACK admission:** Kubernetes RBAC, Pod Security Admission, OPA Gatekeeper/Kyverno policies where supported; block privileged/root containers absent approved exceptions.
6. **Runtime:** Security Center and ACK logs/metrics/traces, NetworkPolicies/Security Groups, RAM/RRSA/KMS, secret rotation.
7. **Change management:** dev auto, production manual/canary; audit who approved Git changes and who clicked Sync.

### 16.1. Common Risks with `prune` and Stateful Resources

Suppose a Git manifest manages a `PersistentVolumeClaim` or database operator. If auto-prune deletes the manifest, Kubernetes may delete the PVC and—depending on **reclaim policy**—permanently lose data. **Git revert cannot restore lost data.** For stateful resources:

- Separate the data layer from GitOps apps subject to pruning, or apply explicit sync/prune safeguards.
- Maintain independent backups, tested snapshots/restores, and deletion protection where supported.
- Carefully evaluate `Prune=false` annotations, resource finalizers, and controller behavior.
- Never set `allowEmpty: true` in production without strong guardrails.

## 17. Runbook and Troubleshooting Table

| Incident | Symptom | Isolation / Triage |
| --- | --- | --- |
| Repo unreachable | `ComparisonError`, failed fetch | Git URL/branch, deploy key/token, network DNS/TLS |
| Repo updated but cluster unchanged | `OutOfSync` or unrefreshed Application | App targetRevision/path, manual vs. automated, reconciliation |
| App `Synced` yet failing | `Degraded`/CrashLoopBackOff | Pod Events/logs, probes, DB/OSS, image/startup |
| Cluster missing from destination | Argo CD does not recognize cluster name | ACK One Fleet association, cluster registration, AppProject |
| Sync Forbidden | RBAC/AppProject restriction | Check namespace, ServiceAccount, roles, destination |
| Image cannot be pulled | `ImagePullBackOff` | ACR region, private network, helper/Secret, digest |
| Continuous drift post-sync | HPA/webhook modifying fields | Establish field ownership, narrow `ignoreDifferences` |
| Live edit wiped by self-heal | Controller reverted config to Git | Record break-glass and open formal PR; adjust policy temporarily with approval |
| Rollback auto-synced back to bad version | Git still points to bad digest | Revert Git and sync; never rely solely on rollback button |
| Auto-prune deleted resource | Resource missing from Git | Disable pruning, restore manifests/data backups per procedure |
| AppSet overwrote Application config | Child Application edited directly | Edit ApplicationSet template and source sync policy |
| Secret leaked in repo | `Secret.data` or env key committed | Revoke/rotate, assess Git history exposure, adopt secret backend |
| Prod config applied to staging | Wrong overlay/path/cluster/namespace | PR checks, Project restrictions, policy tests |
| Costs spiking | Excessive polling, registry/image storage, log volume | Capacity monitoring and billing alerts |

### 17.1. Runbook: Unexplained Argo CD OutOfSync

1. Record **app name, target cluster, namespace, desired Git SHA, live revision, UTC timestamp**.
2. Inspect `argocd app get` and `argocd app diff`; classify affected resources and exact fields.
3. Cross-check recent PRs, release history, Kubernetes Events, `kubectl get ... -o yaml`, and controllers managing those fields.
4. If Git changed legitimately and manual production simply awaits sync, wait for approval. If live drift is unauthorized, reconcile via controller per change process.
5. If caused by HPA/webhooks, fix field ownership or narrow `ignoreDifferences`; never ignore entire manifests.
6. Re-sync, wait for health, run smoke tests, and close the incident with evidence.

### 17.2. Runbook: Pod ImagePullBackOff with ACR

1. Inspect `kubectl describe pod` and Events to distinguish auth, not found, TLS, DNS, quota, or architecture errors.
2. Confirm the **full image name** and **digest** exist in ACR in the right region and repository.
3. Check node network connectivity to the ACR endpoint (VPC/NAT/PrivateLink per architecture).
4. Verify `aliyun-acr-credential-helper`/ServiceAccount/imagePullSecrets and RAM permissions, especially for newer ACR Personal Edition instances and cross-region pulls.
5. If the digest is missing, roll back the PR to a tested digest; **never edit `latest` tags** to hide the error.
6. Monitor rollout status, app logs, and health once pulls succeed.

### 17.3. Runbook: Production Deploy Fails After Sync

1. Mark the release failed; pause further promotions.
2. Record image digest, Git SHA, App sync history, metrics, traces, and executed database migrations.
3. If using canary, stop increasing traffic and shift back to stable via the controller.
4. Open a PR **reverting the production overlay** to a tested digest, fast-tracking review per incident procedure.
5. Perform controlled production sync; verify `Healthy`/`Synced` and business SLOs.
6. Root-cause across CI, manifests, dependencies, registry, secrets, and database; add tests/policies to prevent recurrence.

## 18. End-to-End Lab with ACK

### Part A — Organize Repositories

1. Create a Java/Spring Boot source repository and a deployment repository.
2. Create Kustomize `base`, `overlays/staging`, and `overlays/production` following the examples.
3. Run `kubectl kustomize`/`kustomize build`, ensuring every container defines requests/limits, probes, non-root UID, and proper namespaces.
4. Add branch protection and review rules: 1 reviewer for staging; release owner + security review for production privilege/ingress changes.

### Part B — Build and Push to ACR

1. Build/test the image in staging CI; scan vulnerabilities/dependencies.
2. Push the image to a private ACR repository and capture the real digest.
3. Open a PR updating the staging overlay; **never** store registry credentials in the repo.
4. Inspect CI/policy checks and merge when passing.

### Part C — Create Argo CD Applications

1. Enable ACK One GitOps on Fleet (or self-managed Argo CD on a test cluster) and connect the repository read-only.
2. Verify cluster names via `argocd cluster list`; create an AppProject with permitted repos/destinations.
3. Create `order-api-staging` with auto-sync/self-heal enabled and auto-prune disabled; observe `Synced` and `Healthy`.
4. Open a production PR with the same digest, review, and manually sync; run HTTP smoke tests and monitor rollout.
5. Mark "deployed to ACK" only with evidence from a real cluster/Argo CD instance.

### Part D — Verify Drift and Rollback

1. In **staging**, edit a non-sensitive annotation or Deployment image via an authorized test action.
2. Observe `OutOfSync` and `selfHeal`, recording when the controller converges back to Git desired state.
3. Commit a controlled misconfiguration on a test branch or canary check; demonstrate `Degraded` does not equal `OutOfSync`.
4. Revert Git and verify Argo CD sync/health; never test pruning on live stateful resources.
5. Record rollback duration and Kubernetes/ACR observations.

### Part E — Security and Operations Verification

1. Confirm only CI pushes images, Argo CD reads the repo, and developers lack cluster-admin.
2. Verify `AppProject` restricts namespaces/destinations; test an unauthorized sync in the lab and confirm denial.
3. Commit zero raw Secrets; document least-privilege KMS/external secret integration.
4. Build dashboards for `OutOfSync`, `Degraded`, sync failures, ImagePullBackOff, and Git SHA → live time.
5. Propose alerts for prolonged `Degraded` production apps and controller reconciliation failures due to network/Git outages.

**Completion criteria:** clean declarative base/overlays repo, verifiable ACR image digests, working PR pipeline and valid AppProject/Argo CD Applications; staging auto-syncs, production has an approval gate; `prune`/`selfHeal` behavior explained; drift tests and Git-based rollbacks evidenced; zero plaintext/base64 secrets in Git; components requiring real ACK account testing clearly noted.

## 19. Review Questions

1. Why does CI need ACR push access without necessarily holding a production kubeconfig?
2. How does `Synced` differ from `Healthy` when a Pod is in `CrashLoopBackOff`?
3. When Argo CD auto-syncs with `selfHeal`, what happens if an admin edits a live Deployment during an incident?
4. Why shouldn't `prune: true` and `allowEmpty: true` be enabled immediately when importing all resources into GitOps?
5. What benefits do Kustomize overlays offer over duplicating entire `deployment.yaml` files per environment?
6. Why do immutable digests make promotions and rollbacks more reliable than `latest`?
7. What does `AppProject` protect, and why are RAM and Kubernetes RBAC still needed?
8. When HPA scales `replicas`, how should field ownership and `ignoreDifferences` be designed?
9. Why is Git revert insufficient to undo database migrations or deleted data?
10. When ACK One Fleet manages multiple clusters, how does ApplicationSet help, and what risk arises if all clusters share one auto-sync policy?

## 20. References

- [Alibaba Cloud — ACK One GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): Fleet, managed Argo CD, multi-cluster GitOps, and SSO integration.
- [Alibaba Cloud — ACK One GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): combining CI, ACR, GitOps, Image Updater, dev/staging/production, and canaries.
- [Alibaba Cloud — Build a CI/CD pipeline using ACK One GitOps and ACR](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/build-a-ci-cd-pipeline-with-ack-one-gitops-and-acr): ACR Enterprise Edition guide and deployment-repo workflow.
- [Alibaba Cloud — Deploy an application using ACK One GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops): connecting repositories, creating Applications, syncing, and updating.
- [Alibaba Cloud — Configure multi-tenant permissions for ACK One GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/configure-multi-tenant-permissions-for-ack-one-gitops): project-scoped RBAC and permission groups.
- [Alibaba Cloud — aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper): credential-free image pulling and ACR Personal Edition limits.
- [Alibaba Cloud — Cross-account ACR image pulls](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts): RRSA, RAM roles, and permissions.
- [Argo CD — Application specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/): AppProject, sources, destinations, and sync policies.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): `automated`, `selfHeal`, `prune`, `allowEmpty`, and semantics.
- [Argo CD — Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/): `ignoreDifferences` and field ownership.
- [Argo CD — Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/): resource ordering, hooks, and release tasks.
- [Argo CD — ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/): managing multiple Applications with templates/generators.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlays and resource rendering.
- [Flux — GitOps Toolkit](https://fluxcd.io/flux/): alternative GitOps controller when needed.

*This material serves the knowledge-authoring stage and has not undergone final academic/Content QA review. Before production use, verify Argo CD/ACK One Fleet versions, clusters/regions, RAM/RBAC permissions, add-ons, Image Updater behavior, ACR editions, and current pricing.*

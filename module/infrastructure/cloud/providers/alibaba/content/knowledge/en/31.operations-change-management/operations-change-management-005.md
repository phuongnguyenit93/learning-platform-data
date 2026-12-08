# Managing Version Lifecycles, Images, and Deployment Configurations

> **Chapter:** Operations and Change Management  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Scope:** Managing releases and configurations for applications running on Alibaba Cloud across ECS, VPC, ACR, ACK, RDS, OSS, serverless, RAM, monitoring, and cost control.

## 1. Learning objectives

Upon completing this lesson, learners can:

1. Distinguish **source code version, artifact, container image, ECS image, deployment manifest, runtime configuration, and database schema**.
2. Design a **release record** traceable from commit to image digest, target environment, configuration, approver, and operational outcome.
3. Organize the lifecycle of **build → test → release → operate → patch → deprecate → archive/delete** for container images and ECS custom images.
4. Apply the distinct roles of **Alibaba Cloud Container Registry (ACR)**, **Elastic Compute Service (ECS)**, **CloudOps Orchestration Service (OOS)**, and **ACK One GitOps** in version management.
5. Manage configuration differences across dev, staging, and production through version control and appropriate secret services.
6. Enforce **artifact immutability**, verify running workloads, block tag overwrites, preserve rollback versions, and govern cleanup policies.
7. Plan deployments, rollbacks, dependency/schema upgrades, and troubleshoot incidents caused by wrong versions or misconfigurations.
8. Design release-management exercises without introducing risky changes to production.

**End-to-end context:** An e-commerce shop runs `shop-api` written in Spring Boot, storing container images in ACR, running backends on ACK, serving HTTP via ALB, storing orders in RDS, and storing product photos in OSS. Batch workloads run on ECS. The application updates regularly for bug fixes, JDK upgrades, base image updates, and config changes. Operations must answer: **Which version is live, how does it differ from the prior one, who approved it, can we safely roll back, and when is it safe to delete an image?**

## 2. Components that carry "versions" yet are not identical

A release typically spans multiple independently managed components.

| Component | Identifier to record | When it changes | Illustrative management location |
| --- | --- | --- | --- |
| Source code | Git commit SHA | Code, dependency, or build script edits | Git repository |
| Application release | Release ID/semver + commit | Feature delivery or bug fix | Release record/CI |
| JAR/ZIP artifact | Byte-level SHA-256 checksum | Build produces a new artifact | Artifact repository |
| OCI container image | Registry/repository + **manifest digest** | Base image, code, or layers change | Alibaba Cloud ACR |
| ECS custom image | **Image ID**, region, source image/snapshot | OS, middleware, patches, or image config change | ECS Images / Image Builder / OOS |
| Deployment manifest | Git revision + rendered manifests | Image, replicas, probes, affinity, resource limits change | GitOps/Helm/Kustomize |
| Runtime configuration | Config revision, key values, and secret references | Endpoints, timeouts, feature flags change | Git, ConfigMap, parameter/secret store |
| Database schema | Migration/version ID | DDL or data transformation runs | Flyway/Liquibase migration history |
| Infrastructure | Terraform commit and state version/plan | VPC, ALB, ECS size, RDS class change | IaC/Terraform backend |
| Service operations | Timestamp, change ticket, audit ID | Deploy/rollback/scale/config change | Change log/ActionTrail |

**No single "v1.9" label fully captures all layers.** Two Pods both running `shop-api:1.9.0` may differ in secrets, RDS schema, resource limits, or feature flags. Conversely, a timeout can change without altering the image digest.

### 2.1. Four questions to reproduce an issue

When users report slow checkouts after 10:00, verify at minimum:

- **Code/artifact:** what are the exact image digest and source commit?
- **Runtime/config:** which manifest Git revision, ConfigMap, secret reference, and flags are active?
- **Infrastructure/dependencies:** what changed in RDS/ALB/ECS/ACK and what version is the DB schema?
- **Time/scope:** which cluster, namespace, region, and user group are impacted? Is a partial rollout leaving two versions side by side?

Missing any layer invites flawed conclusions—such as rolling back an image while keeping a schema that dropped a column the old image still requires.

## 3. Release lifecycle from build to retirement

A general state machine applicable to every release candidate:

~~~mermaid
flowchart LR
    A["Source / dependency change"] --> B["Build + test"]
    B --> C["Registry: candidate by digest"]
    C --> D["Security scan + QA"]
    D --> E{"Meets criteria?"}
    E -->|"Yes"| F["Promote Dev → Staging → Production"]
    E -->|"No"| X["Rework / build new candidate"]
    F --> G["Operate and monitor"]
    G --> H["Patch / replace with new release"]
    H --> I["Deprecated / End of support"]
    I --> J["Retention review"]
    J --> K["Controlled archive or deletion"]
    G --> R["Rollback to retained version"]
~~~

**Control gates:**

| Stage | Promotion criteria | Evidence |
| --- | --- | --- |
| Candidate | Build/tests pass; digest/checksum recorded | CI run + source commit + digest |
| Approved | Scans/policies, QA, and review pass | Signed-off release record |
| Deployed | Target runs exact artifact and config | GitOps commit, Pod image, ECS image ID |
| Stable | Health and business metrics meet thresholds | Metrics, logs, synthetic checks |
| Deprecated | Receives no new patches; replacement exists | Lifecycle notice and owner |
| Retained | Needed for rollback, audit, or legal retention | Retention policy/exception |
| Eligible for cleanup | Zero runtime/DR/rollback dependencies remain | Cleanup checklist and approval |

**Versioning does not equal patching.** An older image can run smoothly while harboring newly disclosed CVEs. Lifecycle policies must include **re-scanning, upgrade decisions, and replacement** aligned with risk exposure.

## 4. Naming and version identification strategies

### 4.1. Using Semantic Versioning for APIs when appropriate

For libraries or apps following SemVer, `MAJOR.MINOR.PATCH` conveys:

- **MAJOR:** incompatible changes to governed API contracts.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

SemVer helps when version contracts matter; **internal apps are not required to adopt SemVer**. For batch jobs or services released multiple times daily, date-plus-commit release IDs like `shop-api-2026.11.29-abc123` work well as long as they remain traceable.

### 4.2. Tags, digests, and commits serve different roles

| Example | Meaning | Immutable? |
| --- | --- | --- |
| `main` | Evolving code branch | No |
| `abc123...` | Specific Git commit | Identifies source; does not guarantee identical binaries across rebuilds |
| `shop-api:latest` | Mutable pointer to a manifest | No |
| `shop-api:v2.4.1` | Human-friendly version label | Stable only if tag overwrites are blocked |
| `shop-api@sha256:<digest>` | Exact OCI manifest address | Hash tied to manifest content |
| `m-xxxxxxxx` | Illustrative ECS Image ID | Image identifier scoped to ECS/region |
| `release/2.4.1` | Git tag or release marker | Requires tag protection rules/permissions |

Example deploying the exact approved image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: registry.example.aliyuncs.com/shop/shop-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
~~~

**Example only:** the 64-character `a` digest and registry URL are placeholders, not real images. Real deployments must use the repository/digest returned by ACR plus appropriate probes, resource requests/limits, and authentication.

**Separate tags from digests:** Tags aid human lookup; digests provide exact cryptographic proof of image identity. For multi-architecture images, distinguish the **manifest index digest** from the **platform-specific manifest digest** when comparing against runtime `imageID`.

## 5. Container Registry (ACR) image lifecycle management

An ACR repository typically holds multiple image tags/manifests spanning candidates, stable releases, and rollback versions.

### 5.1. Organizing repositories, namespaces, and permissions

Example hierarchy:

~~~text
ACR instance: company-container-prod
  namespace: shop
    repository: shop-api
      tags:
        git-abc123
        v2.4.1
        v2.4.0
    repository: shop-worker
      tags:
        git-def456
        v1.7.0
~~~

**A tag is not an independent image copy**: multiple tags can point to the same manifest/digest. Pull/push permissions and namespace/repository structure depend on the ACR edition and IAM policies.

Across separate accounts or regions, teams may use replication/sync or separate registries. Treat a replicated image at the destination as identical only after **matching the exact digest/manifest or verifying provenance and content equivalence** if replication transforms manifests.

### 5.2. Immutable tags and the `latest` exception

Alibaba Cloud documentation for ACR Enterprise Edition (09/2026) describes **repository-level tag immutability**: once enabled, existing and newly pushed tags cannot be overwritten, **except for the `latest` tag**.

Therefore:

1. Never use `latest` in production.
2. Keep release/commit tags for discoverability, while **pinning digests** in deployments.
3. Restrict **push** permissions exclusively to CI builders and trusted principals.
4. Monitor push history and permissions to modify repository policies.
5. Never delete manifests still referenced by active workloads or rollback procedures.

**If a tag is overwritten**, a restarted Pod pulling by tag with an eligible `imagePullPolicy` may pull different code even though the Deployment YAML never changed. Pinning digests eliminates this risk.

### 5.3. Security scanning, SBOMs, and responding to CVEs

Typical maintenance loop:

1. Audit dependencies in source code; build a release candidate.
2. Build from a **governed base image** and record the digest.
3. Scan the image using ACR/Security Center or an approved organizational scanner.
4. Triage CVEs by **severity, exploitability, exposure, and impact**; record time-bounded exceptions when needed.
5. Attach scan reports, SBOMs, and provenance to the **digest**.
6. When patches arrive: **build a new image**, test, release the new digest, and roll out workloads.
7. Continue tracking older images if retained or still running in other environments.

A passing initial scan **does not keep an image safe forever**. OS/JDK/base-image updates often require rebuilding the app image. Certain scanning and blocking controls depend on edition and product tier; never assume free repositories include every security gate.

### 5.4. Retention and image cleanup

ACR Enterprise Edition supports **tag retention policies** scoped by instance/namespace/repository and filter rules. Automated cleanup saves storage costs, yet requires firm operational boundaries:

| Image category | Recommended decision |
| --- | --- |
| Running in prod/staging/dev | Protect from cleanup |
| "Last known good" rollback image | Retain until the approved rollback window expires |
| Releases retained for audit/investigation | Retain per policy in dedicated storage/permissions |
| Rejected candidates | Eligible for deletion after archiving required evidence |
| `latest` tags and intermediate builds | Clean per policy once no runtime references remain |
| Older base images with CVEs | Separate those kept for forensics from those cleared for deletion |

Before enabling automated retention in production:

- Inventory **all clusters, namespaces, regions, and accounts** that may pull images.
- Check GitOps revisions and Helm rollback history for referenced digests/tags.
- Review ACR documentation on tag deletion effects and layer/manifest garbage collection; never assume every tag delete frees bytes immediately.
- Configure exception lists for protected artifacts and test rules on dev/test repositories first.
- Document **policy owner, review date, cleanup schedule, storage savings, and rollback risk**.

**Minor storage savings never justify deleting the sole artifact needed to recover a production outage.**

## 6. ECS custom images are a distinct image type

**Container images** package filesystems/metadata for OCI runtimes; **ECS custom images** provide the OS and baseline software for ECS instances/system disks. Both carry **different IDs, management flows, update mechanisms, and deletion consequences**.

| Attribute | ACR OCI image | ECS custom image |
| --- | --- | --- |
| Target created | Container/Pod | ECS instance/system disk |
| Strong identifier | Repository + manifest digest | Image ID, region, source snapshot/image |
| Distribution | Pulled from registry | Created/copied/shared via ECS APIs |
| Update mechanism | Build & push new manifest, update image ref | Create/update custom image, roll out new instances/disks per plan |
| Deployment | ACK/EDAS/supported runtimes | ECS, Auto Scaling, and integrated services |
| Retaining prior versions | Application rollback | OS image rollback and VM scale-out |
| Deletion risk | Cannot re-pull purged registry images | Cannot launch or reinitialize instances using that image |

### 6.1. ECS image lifecycle

Alibaba Cloud provides **public, custom, shared, and community/Marketplace images** depending on use case. A **custom image** typically follows:

~~~mermaid
flowchart LR
    A["Select trusted base OS image"] --> B["Create/update custom image"]
    B --> C["Patch, harden, strip secrets"]
    C --> D["Test boot + agents + application"]
    D --> E["Assign Image ID, release metadata"]
    E --> F["Roll out across ECS group"]
    F --> G["Monitor and replace with newer image"]
    G --> H["Inventory dependencies"]
    H --> I["Delete image/snapshot when eligible"]
~~~

Custom images are **region-scoped**. Using one in another region typically requires **copying the custom image**; public and Marketplace images cannot always be copied identically. Cross-account sharing or copying requires reviewing security, licensing terms, and fees.

### 6.2. Updating images via OOS/Image Builder

Per Alibaba Cloud docs, **CloudOps Orchestration Service (OOS)** automates custom image creation and updates. Templates like `ACS-ECS-UpdateImage` can spin up a temporary ECS instance, install updates via Cloud Assistant, capture a new custom image, and clean up.

Notes:

- **Never patch an in-use image assuming the old Image ID silently changed contents.** Mint and track a new image version and roll it out deliberately.
- Verify booting, cloud-init, Cloud Assistant Agent, NetworkManager, security baselines, service accounts, and application startup.
- When OS updates/reboots disrupt workloads, use ECS groups with health checks, batch rollouts, and instance/disk replacement.
- OOS templates can launch temporary ECS instances incurring **resource charges**; check quotas and cleanup.
- Track OS/JDK/middleware support lifecycles; EOL images require migration plans.

### 6.3. Consequences of deleting an ECS image

2026 ECS documentation notes that deleting a custom image allows **already-running instances to keep running**, yet the image can no longer **launch new instances or reinitialize system disks**; for shared images, recipient accounts are affected too. Deletion also raises questions about keeping or deleting underlying snapshots and ongoing snapshot fees.

Therefore, before deleting an image, check:

1. Which ECS instances were launched from this image?
2. Do any launch templates, Auto Scaling Configurations, DR runbooks, or bootstrap scripts still reference its Image ID?
3. Was the image shared with other accounts that still depend on it?
4. Is a tested replacement image available in the target region?
5. Must the snapshot stay for recovery or retention/audit compliance?
6. Once deleted, what is the fallback path for peak scale-out or disaster recovery?

**Never treat "running instances look fine" as proof an image is safe to delete.** Peak scale-out hours later could fail abruptly.

## 7. Deployment configurations also have a lifecycle

Deployment configurations include environments, endpoints, replicas, health probes, resource limits, timeouts, feature flags, secret references, domain/TLS settings, and operational policies.

These elements must be **version-controlled, reviewed, applied, and rolled back** independently of application binaries.

### 7.1. Separating into three groups

| Category | Examples | Storage/control location |
| --- | --- | --- |
| **Non-secret runtime config** | `SPRING_PROFILES_ACTIVE`, timeouts, flags, non-sensitive API URLs | GitOps values/ConfigMap/parameter store |
| **Secrets** | DB passwords, API tokens, signing keys | KMS Secrets Manager / approved secret backend |
| **Infrastructure/deploy config** | Replicas, HPA, storage, ALB, network policies, probes | Helm/Kustomize/ACK manifests, Terraform/ROS |

Every change should carry a **change ID** or clear commit, target environment, approver, expected impact, and rollback plan.

### 7.2. Spring Boot external configuration

A Spring Boot image should read dynamic values from runtime. Example in `application.yml`:

~~~yaml
spring:
  application:
    name: shop-api
  datasource:
    url: "${SPRING_DATASOURCE_URL}"
    username: "${SPRING_DATASOURCE_USERNAME}"
    password: "${SPRING_DATASOURCE_PASSWORD}"

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: "health,info"
~~~

**Syntax note:** in actual YAML files use `${SPRING_DATASOURCE_URL}` without backslashes before `$`. This is a Spring Boot configuration pattern; variables must be injected at runtime.

**Never hardcode passwords inside images, Git, or `application-prod.yml`.** Sensitive values need scoped access identities and rotation/revocation mechanisms.

### 7.3. ConfigMaps and Secrets on ACK

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-config
  namespace: shop-staging
data:
  SPRING_PROFILES_ACTIVE: "staging"
  API_TIMEOUT_MS: "3000"
  CHECKOUT_ENABLED: "true"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: registry.example.aliyuncs.com/shop/shop-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          envFrom:
            - configMapRef:
                name: shop-api-config
            - secretRef:
                name: shop-api-db
          ports:
            - containerPort: 8080
~~~

**Illustrative example:** Secret `shop-api-db` must exist with the expected keys; the digest is a placeholder. Add readiness/liveness probes, requests/limits, RBAC, and TLS per workload requirements.

**ConfigMap/Secret update behavior:**

- Containers injecting values via **environment variables** typically pick up updates only after **Pods are recreated**.
- With volume mounts, Kubernetes updates mounted ConfigMap/Secret files periodically, yet **the application must reload them** to take effect; `subPath` mounts carry additional limitations.
- Editing a ConfigMap in Git **does not automatically restart Pods** unless the Deployment pod template changes or a reloader/rollout mechanism triggers it.
- Test the **refresh strategy** for each critical setting; never assume saving a value immediately updates running apps.

### 7.4. Distinguishing build-time vs. runtime configuration

If a frontend bundle bakes `API_URL` at build time, changing the production URL requires rebuilding a different artifact. When aiming to **promote the identical artifact**, design protected runtime configuration with cache control, or explicitly treat per-environment frontend bundles as distinct artifacts with matching policies.

A runtime config change **can still cause downtime**: e.g., a wrong RDS endpoint or misconfigured connection pool limit, even with an unchanged image.

## 8. GitOps and revision control on ACK

**ACK One GitOps** builds on Argo CD: Git holds the application's **desired state**; the controller compares live cluster state against Git and syncs discrepancies back toward desired state.

### 8.1. Example configuration layout

~~~text
deploy/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
      configmap.yaml
    staging/
      kustomization.yaml
      configmap.yaml
    production/
      kustomization.yaml
      configmap.yaml
  releases/
    shop-api-2026.11.29-abc123.yaml
~~~

Each overlay records the exact **approved image digest**, namespace, replica counts, and intentional per-environment configs. A release record tracks:

~~~yaml
# Organization-defined release record, not an Alibaba Cloud API object.
releaseId: "shop-api-2026.11.29-abc123"
sourceCommit: "abc123...full_commit"
artifact:
  repository: "registry.example.aliyuncs.com/shop/shop-api"
  digest: "sha256:<full_digest_from_acr>"
deployment:
  gitRevision: "<full_gitops_commit>"
  environment: "production"
  cluster: "ack-prod"
  namespace: "shop-prod"
configuration:
  configRevision: "<config_commit>"
  secretVersionRefs:
    - "shop-api-db:approved-reference"
  databaseSchemaVersion: "V18"
checks:
  integrationTest: "PASS"
  imageScan: "PASS"
  stagingE2E: "PASS"
approval:
  changeTicket: "CHG-EXAMPLE"
  approvedBy: "release-owner-role"
status: "approved"
~~~

**Never store secret values in release records**; store only ID/version references and access procedures. Values above are placeholders requiring real references and authorized access.

### 8.2. GitOps sync vs. rollout health

Two distinct statuses must not be conflated:

- **Synced:** do live declarations match the Git revision tracked by Argo CD?
- **Healthy:** do resources pass the controller's health checks?

A **Healthy** application can still return HTTP 500 on checkout; verify with synthetic transactions, error rates, and APM/logs. An **OutOfSync** application can indicate manual `kubectl` edits or a pending manual sync.

If someone patches a live cluster manually while Git keeps the old revision, Argo CD may **reconcile** and revert the manual change. When rolling back, update the desired state in Git following process; triggering rollback directly inside Argo CD while Git still points to the broken version leaves the app OutOfSync or risks auto-sync re-deploying the fault.

### 8.3. Helm chart `version` vs. `appVersion`

Helm charts define two separate fields:

~~~yaml
apiVersion: v2
name: shop-api
version: 0.9.3
appVersion: "2.4.1"
description: "Deployment chart for shop-api"
~~~

- `version` is the **chart package version**: bump it whenever templates, values, or defaults change under packaging rules.
- `appVersion` is purely **descriptive metadata** and does not enforce the actual image digest.
- `image.repository` paired with `image.digest` or `image.tag` in values/templates determines what container actually runs.

Bumping `appVersion` from `2.4.0` to `2.4.1` while pinning the old image digest changes **nothing at runtime**.

## 9. Managing promotions across dev, staging, and production

### 9.1. Promoting a single identified artifact

~~~mermaid
flowchart TD
    A["Git commit"] --> B["Build + test once"]
    B --> C["ACR image digest D"]
    C --> D["Deploy Dev with D"]
    D --> E{"Dev gate PASS?"}
    E -->|"Yes"| F["Deploy Staging with D"]
    F --> G{"Staging gate and approval PASS?"}
    G -->|"Yes"| H["Deploy Production with D"]
    G --> I["Stop, fix, and build new artifact"]
    E --> I
    H --> J["Observe and save release record"]
    J --> K["Finalize or rollback to prior version"]
~~~

Avoid running separate Docker builds per environment, as base images, dependencies, or compiler outputs can drift. **Build once, promote the same artifact** confirms Staging tested the exact binary entering Production.

### 9.2. Risk-tiered environment gates

| Check | Dev | Staging | Production |
| --- | --- | --- | --- |
| Unit/static tests | Required by project | Reuse CI result | Reuse CI result |
| Artifact digest + SBOM | Recorded | Verify identical digest | Verify digest pre/post rollout |
| Security scan | Run in CI | Confirm policy validity | Consider re-scan if new CVEs emerged |
| API contract/E2E | Basic smoke | Simulated checkout flows, test DB/services | Low-impact smoke + user monitoring |
| RDS migrations | Test on sample data | Rehearse upgrade/rollback | Approve compatibility pre-deploy |
| Deploy permissions | Dev CI role | QA/release role | Isolated Prod role with approval |
| Rollback | Optional drill | Rehearsed | Preserve last known good + data recovery plan |

Staging may run smaller hardware than production, yet must **mirror critical functional behaviors**. Document intentional differences in endpoints, feature flags, RDS sizing, and network policies.

### 9.3. Verification before declaring a release complete

- **Desired:** expected GitOps commit, image digest, and ConfigMap/Secret references.
- **Actual:** live Deployment/Pod image, ECS Image ID, runtime config revision, and active database migration version.
- **Health:** rollout completion, readiness/liveness probes, and ALB backend health.
- **Business:** availability, error rate, p95/p99 latency, and checkout conversion rate.
- **Audit:** approver, timestamps, operator identity, change ticket, outcome, and rollback path.

Never trust a green CI job alone; CI may push cleanly while an old Pod fails to cycle during a rolling update.

## 10. Verifying running versions on ACK

These **read-only** commands apply with an authorized `kubectl` and cluster kubeconfig:

~~~bash
# Check the desired image on the Deployment.
kubectl -n shop-prod get deployment shop-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Watch workload rollout progress.
kubectl -n shop-prod rollout status deployment/shop-api --timeout=180s

# Inspect ReplicaSets and Pod states during rollout.
kubectl -n shop-prod get replicasets -l app=shop-api
kubectl -n shop-prod get pods -l app=shop-api -o wide

# Compare actual resolved image references reported by container runtime.
kubectl -n shop-prod get pods -l app=shop-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

Explanation:

1. `Deployment.spec.template.spec.containers[*].image` shows the **desired image reference**.
2. `Pod.status.containerStatuses[*].imageID` shows the runtime's **resolved image identity**; for multi-arch images, this may reflect the platform-specific manifest digest rather than the OCI index digest.
3. A Deployment can temporarily hold **two ReplicaSets / two versions** during rolling updates; record observations over time.
4. `rollout status` reports Kubernetes rollout progress, **not whether checkout works**.
5. Verify kubeconfig/namespace carefully; a command succeeding against dev proves nothing about production.

Cross-check GitOps/Argo CD history, `/actuator/info` (if safely configured to expose build metadata), and logs tagged with `releaseId`.

## 11. Rollout settings, feature flags, and config-only changes

### 11.1. Rolling updates

In a Kubernetes Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: registry.example.aliyuncs.com/shop/shop-api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 10
~~~

This is an illustrative snippet: digest `b...` is fake, and namespace, security context, resources, and full probes must be added. `maxUnavailable: 0` aims to preserve desired Ready Pod counts during rollouts, yet **does not guarantee zero downtime** if the app lacks graceful shutdown, HPA lacks node capacity, or dependencies fail.

### 11.2. Feature flags

Feature flags toggle functionality via config without rebuilding images. Still:

- Assign an owner, purpose, expiry date, and plan to retire stale flags.
- Test both **ON and OFF** states, especially on checkout paths.
- Flags never replace server-side authorization or security access controls.
- Record active flag states per environment at release time for reproducibility.
- High-impact flags require review gates, approvals, and monitoring equivalent to code deploys.

**A misconfigured feature flag can cause an outage just as severe as deploying a bad image.**

## 12. Maintaining base images, OS, and dependencies

### 12.1. Tracking version age

An asset inventory should track:

| Asset | Version/source | Build/update date | Support status | Owner |
| --- | --- | --- | --- | --- |
| Container image `shop-api` | Digest D, JDK 21 base digest | Release build run | Supported/Needs patch | Backend team |
| ECS batch custom image | Image ID X, OS image lineage | Image creation date | Supported/Outdated | Platform |
| Maven dependencies | SBOM with modules/versions | Build run | Periodic CVE scan | Backend team |
| ACK node OS/runtime | Node image/version | Node pool update date | Per support matrix | Platform |
| Spring Boot | Release version | Upgrade date | Per upstream support schedule | Backend team |
| RDS engine | Engine/version/config | Maintenance date | Per product lifecycle | DBA |

**Never run an end-of-life image receiving zero upstream security patches** while merely watching CVE dashboards. Plan version upgrades and compatibility testing ahead of EOL dates.

### 12.2. Patching containers vs. patching ECS VMs

- For **containers**, the consistent approach is rebuilding from an updated base image, scanning/testing, and rolling out Pods with the new digest.
- For **ECS VMs**, in-place patching works with maintenance windows and backups; however, to maintain a **golden image**, build a new custom image and replace instances in batches.
- OOS Patch Management supports scanning/patching ECS instances. When using OOS to build updated custom images, watch temporary jobs and resource cleanup.
- Updating **ACK node images** must follow node pool plans, drains, PodDisruptionBudgets, and workload rescheduling; updating an app image never updates the underlying node OS.

### 12.3. Supply-chain risk reduction

- Pin base images by digest when reproducible builds are required.
- Allow only trusted registries/repositories and tested images.
- Never bake RAM AccessKeys, private keys, or credential files into Docker build contexts or ECS custom images.
- Use SBOMs, scanning, provenance, and image signing where supported by tools and policies.
- Separate **build/push image** permissions from **deploy to Production** permissions, using short-lived roles/tokens.
- Audit licenses and reuse terms on base images and OS distributions.

## 13. RDS schema management and multi-version compatibility

New images frequently need new columns or tables. During rolling updates, old and new Pods **coexist**; schemas must support both safely.

### 13.1. Expand → Migrate → Contract

Suppose a new version switches from `customer_phone` to `customer_phone_e164`:

1. **Expand:** add the new column while retaining the old column; old code keeps working.
2. **Migrate:** backfill historical rows, ship code supporting dual-reads/writes, and verify data consistency.
3. **Contract:** drop the old column only after all applications and integrations stop referencing it.

### 13.2. Pre-rollout decision table

| Change | Must check |
| --- | --- |
| Add nullable column | Can the older app tolerate/ignore the extra column? |
| Non-null / required column | Has existing data been backfilled? |
| Change column data type | Does it lose precision or break existing queries? |
| Create large index | What are the I/O, locking, and runtime impacts? |
| Drop column/constraint | Do older versions, BI, batch jobs, or APIs still use it? |
| Seed reference data | Are migrations idempotent if re-run? |
| Application rollback | Will the live schema still work with the older app? |

**Rolling back code never rolls back database state.** If data was transformed or dropped, follow a dedicated DB runbook guided by RPO/RTO; never blindly restore a production backup merely to revert an app version.

## 14. Rollback, hotfix, and emergency changes

### 14.1. Rollback is not a rebuild

When release 2.4.1 fails, a clean rollback **redeploys the known-good artifact/image digest** paired with compatible configs and schema. **Rebuilding from Git tag 2.4.0** can produce different bytes due to updated toolchains, base images, or dependencies. Retain older images under a defined retention policy for this reason.

Application rollback procedure:

1. Trigger incident response from user impact, SLO breaches, or release guardrails.
2. Identify **faulty digest D2, prior good digest D1**, config revisions, and DB schema state.
3. Determine whether code can roll back independently or whether a feature flag/config toggle suffices.
4. Update GitOps desired state back to **D1** or follow the approved rollback method.
5. Sync, monitor rollout progress, synthetic checkout, and error rates.
6. Log timestamps, operator, impact, and reconciliation steps for data written during the faulty release.

ACK One GitOps docs cover **History and Rollback** in Argo CD. While Git still declares the newer version, triggering an in-UI rollback leaves the app **OutOfSync**; with auto-sync enabled, the controller may force the faulty version right back. The durable fix is **updating the Git revision/manifest to the target good state**.

### 14.2. A hotfix is a new release

When source code needs an emergency patch:

- Commit on the designated hotfix branch per policy.
- Build a new image, run minimum required scans/tests, and record the new digest.
- Secure emergency change approval under defined authority.
- Run smoke tests, observe metrics, and update the change record.
- Afterward, add regression tests/preventive guards and merge the fix back so future releases do not regress.

**Never overwrite tag `2.4.1`** with new bits while keeping old QA sign-offs. Whenever artifact bytes change, issue a **new release ID and digest**.

### 14.3. Roll-forward when rollback is unsafe

When migrations altered data irreversibly or triggered external side effects, **rolling forward** with a patched release may be safer than rolling back. Base this decision on impact, data integrity, and rehearsed procedures rather than applying one rigid rule to every incident.

## 15. Correlating monitoring with releases and configurations

Production dashboards must mark **exactly when images, configs, or DB schemas changed**. Emit release metadata into logs, metrics/traces, or change timelines where supported and free of secrets.

| Source | Post-deploy signal |
| --- | --- |
| **ACK/Argo CD** | Synced/Healthy, rollout revision, Pod restarts, `imageID` |
| **ACR** | Digest/tag, scan status, push events, repository retention |
| **CloudMonitor** | ECS CPU/memory/network, ALB backend health, RDS metrics |
| **ARMS** | Request rate, p95/p99 latency, traces, error rate |
| **SLS** | Exceptions, deployment markers, correlation IDs |
| **ActionTrail/CI audit** | Who changed RAM/ECS/OSS configs and when |
| **Synthetic monitoring** | Do login, product lookup, and test checkout succeed? |

### 15.1. Recommended release marker

~~~json
{
  "time": "2026-11-29T03:15:00Z",
  "service": "shop-api",
  "environment": "production",
  "cluster": "ack-prod",
  "releaseId": "shop-api-2026.11.29-abc123",
  "imageDigest": "sha256:<full_digest>",
  "configRevision": "<git_commit>",
  "databaseSchemaVersion": "V18",
  "changeTicket": "CHG-EXAMPLE",
  "event": "deployment_started"
}
~~~

**This is a sample log format** defined by the app/pipeline, not a native Alibaba Cloud API schema. Never include passwords, tokens, AccessKeys, PII, or secret contents in markers.

### 15.2. Release sign-off criteria

Never mark `SUCCESS` merely because a sync command exited 0. Verify:

- **Rollout completed:** all new Pods Ready per policy, zero `ImagePullBackOff`.
- **Service healthy:** ALB and readiness endpoints stable.
- **Business healthy:** smoke tests and checkout rates meet targets.
- **No unexpected errors:** 5xx, latency, restarts, and RDS pools remain within baseline.
- **Audit complete:** commit, digest, config revision, approvals, timestamps, and owners recorded.

Without observability data, status should be **"unverified"**, never assumed "error-free".

## 16. Controlling image storage, snapshots, and costs

### 16.1. ACR image retention

Tag retention reduces registry storage costs, yet requires inventorying:

- Images running across **all environments**.
- Images referenced in **GitOps history** and Helm release history for rollback.
- Images needed by Auto Scaling or Pod restarts.
- Releases kept for audits, security forensics, or contractual obligations.
- Images awaiting CVE re-scans alongside tested replacements.

Example **organization-defined policy**, not a directly importable ACR config:

~~~yaml
policy_name: shop-images
retain:
  currently_running: true
  last_known_good_releases: 3
  approved_rollback_window_days: 30
  incident_hold: true
  compliance_hold: true
candidate_cleanup:
  rejected_older_than_days: 14
  only_if_unreferenced: true
owner: "platform-release-team"
review: "monthly"
~~~

**Numbers like 3 releases and 30 days are illustrative**; adapt to SLAs, release cadence, and audit needs. Before activating live ACR policies, verify exact syntax, scope, and tag-deletion effects on running instances.

### 16.2. ECS images and snapshots

ECS custom images often back onto system and data disk snapshots. **Deleting a custom image does not automatically delete every snapshot**, so snapshot storage charges may persist. Conversely, deleting an image referenced by active scaling groups breaks scale-out and DR even while older ECS VMs stay online.

Safe deletion workflow:

1. List the Image ID and all dependent resources, scripts, and launch templates.
2. Confirm a replacement image is deployed and tested in the exact region.
3. Update or detach references before deleting the image.
4. Check impact on shared recipient accounts and system-disk recovery plans.
5. Decide whether to **keep or delete snapshots** per backup/retention policy, noting expected cost impact.
6. Obtain approval, log audit trail, verify post-cleanup health, and update inventory.

### 16.3. Optimizing storage safely

- Purge rejected candidates and unreferenced tags per policy.
- Maintain patched ECS **Golden Images** and prune obsolete generations.
- Retain enough base images/artifacts for debugging and rollback.
- Watch cross-region storage: ACR replication, ECS image copies, and logs/backups incur separate charges.
- Never optimize storage by switching to mutable tags or deleting the sole rollback image.
- For commercial OS/licensed images, factor OS license fees alongside snapshot storage costs.

## 17. Controlled configuration change workflow

Well-managed changes require pre-, during-, and post-change verification.

### 17.1. Sample change ticket

~~~yaml
# Internal template, not an Alibaba Cloud config file.
change_id: "CHG-EXAMPLE-205"
service: "shop-api"
environment: "production"
change_type: "runtime-config"
reason: "Increase database connection timeout within approved limits"
owner: "platform-team"
reviewers:
  - "application-owner"
  - "sre-oncall"
target:
  cluster: "ack-prod"
  namespace: "shop-prod"
  deployment: "shop-api"
current:
  image_digest: "sha256:<current>"
  config_revision: "<current-commit>"
desired:
  image_digest: "sha256:<same-current>" # No rebuild.
  config_revision: "<new-commit>"
validation:
  - "Manifest diff reviewed"
  - "Staging smoke test PASS"
  - "Production p95/error rate stable"
rollback:
  config_revision: "<current-commit>"
  prerequisites: "No incompatible DB changes"
schedule: "Within approved change window"
~~~

### 17.2. Execution steps

1. Record **before-state**: digest, config revision, schema, replicas, HPA, traffic, and dashboards.
2. Document the **diff**, change goal, and dependency impact.
3. Confirm rollback or roll-forward fits within RTO.
4. Roll out to **dev/staging** first when risk warrants, with peer review and automated checks.
5. Obtain role-based approval and schedule; prevent concurrent edits to the same resource.
6. Apply via authorized pipeline/GitOps/OOS and monitor outcomes.
7. Verify both **config accuracy** and **system behavior**; emit release marker.
8. Close the change after the observation window; trigger rollback/incident on failure.

**Config edits may require application restarts.** Every change record must state whether restarts will occur and their expected impact window.

## 18. Real-world failure scenarios and troubleshooting

### 18.1. Same tag, different image

**Symptom:** Prod uses `shop-api:latest`. Staging tested Monday morning, yet a new build pushed the same tag that afternoon. When one Pod restarted, production pulled the untested build.

**Cause:** mutable tag, manifests not pinned by digest, and `imagePullPolicy`/runtime triggers re-resolving the tag.

**Fix:** stop using `latest`, locate the last-known-good digest, update production manifests to the verified digest, verify rollout, and inspect running Pod `imageID`s. Harden repository with tag immutability where edition-supported, plus release records and restricted push permissions.

### 18.2. ConfigMap updated yet application retains old values

**Symptom:** Operator edited `API_TIMEOUT_MS` in a ConfigMap; ACK shows the ConfigMap updated, yet Spring Boot still runs with the old timeout.

**Cause:** Pods read environment variables at container creation; modifying the ConfigMap does not cause the running JVM process to re-read env vars.

**Fix:** inspect config injection/reload mechanics, render the Deployment diff, execute an approved controlled rollout/restart, and verify effective values via a safe endpoint or observable behavior. Never expose an endpoint dumping all environment variables.

### 18.3. Argo CD rollback reverts production back to the broken version

**Symptom:** On-call triggers a rollback in Argo CD History; the old image runs briefly before the broken image returns.

**Hypothesis:** Git desired state or an image updater still points to the newer digest, so auto-sync keeps reconciling back to it.

**Fix:** log the incident, pause/adjust automation if permitted by policy, revert the Git manifest to the approved good digest, and verify sync/health. Never rely solely on ReplicaSet history while the controller enforces live Git state.

### 18.4. Deleting an ECS image breaks Auto Scaling

**Symptom:** Existing ECS VMs keep running, yet during a traffic spike Auto Scaling fails to launch new nodes because the custom Image ID in the launch configuration is gone.

**Cause:** the image was purged during snapshot cleanup while still referenced by Auto Scaling.

**Fix:** confirm a replacement image exists in the region, update the scaling configuration per change control, test launching an instance, and review backup/DR impact. Audit image dependencies before every cleanup.

### 18.5. Same image passes staging yet fails checkout in production

**Symptom:** an image digest passes staging, yet production returns HTTP 500 post-rollout—isolated solely to prod.

**Hypothesis:** RDS schema, live data, feature flags, secret references, or pool configs differ between prod and staging.

**Fix:** compare **artifact digest + config revision + schema version + runtime telemetry**; do not blame CI builds if digests match. If an incompatible schema change occurred, evaluate roll-forward/DB recovery rather than mechanically rolling back the image.

## 19. Hands-on exercise: lifecycle inventory and release drill

**Goal:** Build a version and change dossier for `shop-api` in a lab/dev environment, confirming you can answer "which version is running" and outline a safe image cleanup process.

**Prerequisites:** Sample source/manifest repos and read access to ACR/ACK/ECS (or simulated fixtures). Read-only steps create zero resources. Any live deployment must target authorized dev/test environments only.

### Part A — Build a release inventory

Pick one service and complete at minimum:

| Field | Example value |
| --- | --- |
| Service/owner | `shop-api` / application team |
| Source | Full Git commit |
| App release | `2.4.1` or release ID |
| OCI image | Full repository + digest |
| ECS image (if any) | Image ID + region + snapshot source |
| Deployment | Cluster, namespace, GitOps revision, or ECS launch template |
| Runtime config | Config revision + secret **reference** |
| DB | Schema migration version |
| Status | Candidate/Approved/Deployed/Deprecated |
| Retention | Cleanup eligibility and approver |
| Rollback | Last-known-good digest/Image ID and conditions |

### Part B — Live inspection (read-only)

1. In ACR, record tag, digest, and scan status for a lab image.
2. In ACK, inspect Deployment image ref, Pod `imageID`, ReplicaSet count, and rollout status.
3. Check GitOps commit history across dev/staging/prod overlays, noting each environment's digest and config revision.
4. For ECS, record custom Image ID, region, creation timestamp, and dependent instances.
5. Where permitted, verify **secret names/IDs**—never print secret values.
6. Reconcile the release record against live state; note discrepancies or unverified gaps.

### Part C — Paper or dev/test change drill

**Scenario:** `2.4.0` is stable; prepare `2.4.1` introducing a new timeout and an RDS column-addition migration.

1. Define a **release candidate** with hypothetical digest D2.
2. Draft the schema expansion, staging E2E, production gates, health checks, and rollback plan.
3. Simulate p95 tripling post-rollout: list telemetry needed to separate image, config, and DB causes.
4. Choose rollback to D1 if schema-compatible, or roll-forward if unsafe.
5. Identify three images **prohibited from deletion**: active running, rollback target, and DR/Auto Scaling image.
6. Draft a retention policy for old candidates with owner and exception handling.
7. Write a change record and brief incident update stating only verified facts.

### Part D — Pass criteria

Learners pass when they can:

- Distinguish **source commit, image tag/digest, ECS Image ID, Helm chart version, and config Git revision**.
- Explain how **digest pinning** enforces immutability.
- Verify running Pods and explain the limits of `Healthy`/`rollout status`.
- Describe the ECS custom image lifecycle and deletion consequences.
- Implement **review, scanning, retention, rollback**, and RDS schema compatibility checks.
- Identify secrets/configs excluded from build artifacts.
- Propose registry/snapshot cost savings **without breaking recovery paths**.

## 20. Pitfalls to avoid

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Equating Git commit with binary | Rebuilds at different times yield different images | Record digests/checksums and build provenance |
| Using `latest` in production | Tag silently points to different content over time | Pin digests and restrict push rights |
| Bumping only Helm `appVersion` | Pods continue running the old image | Verify rendered manifest `image` fields |
| Pushing new images without release mapping | Unknown what runs in production | Maintain release records and deployment markers |
| Deleting ACR images right after deploy | Loss of rollback/re-pull capability | Retain active and last-known-good images |
| Deleting ECS custom image because VMs are running | Auto Scaling/DR cannot launch or reinitialize instances | Audit launch templates, shares, and snapshots |
| Treating image rollback as database rollback | Schema/data edits persist | Expand–migrate–contract and DB runbooks |
| Editing ConfigMap assuming Pods auto-reload env | Processes keep stale config | Test reloads or trigger controlled rollouts |
| Baking secrets into images/Git | Credential leaks, painful rotation | Use Secrets Manager/KMS and least privilege |
| Rolling back in Argo CD while Git keeps broken version | Controller reconciles broken state back | Update Git desired state |
| Granting devs RAM Admin to deploy | Weak production controls | Separate CI, CD, auditor, and prod approver roles |
| Ignoring CVEs on long-running images | Rising security exposure | Periodic re-scans, rebuilds, and rollouts |
| Bundling config and image edits in one large PR | Hard to isolate causes or rollback | Separate diffs, release records, and impact reviews |
| Watching only Pod Ready | Misses checkout/RDS errors | Synthetic/API checks and business metrics |
| Assuming tag cleanup clears ECS snapshot bills | Two services have separate lifecycles | Manage ACR and ECS snapshots separately |
| Switching images across regions blindly | Targets missing or different manifests | Verify destination registry digests/provenance |

## 21. Self-check questions

1. Why is `shop-api:latest` not a reliable production version identifier?
2. Given a known Git commit, what extra evidence proves which exact OCI image ran?
3. How do ECS custom images and ACR container images differ in runtime target, scope, and deletion behavior?
4. Why can deleting an ECS custom image leave running VMs unaffected yet break Auto Scaling?
5. A Helm chart bumps `appVersion` while the Deployment keeps the old digest. Did the running code change?
6. ConfigMap updated, yet Spring Boot did not pick up `API_TIMEOUT_MS`. What are the likely causes and verification steps?
7. An image passed scans yesterday; today a critical CVE drops. What must happen next?
8. Why retain the prior image after a new version deploys cleanly?
9. When rolling back with Argo CD auto-sync enabled, why inspect Git desired state?
10. Why does an image rollback fail if a migration already dropped an RDS column?
11. Which revisions should be captured when investigating a post-release incident?
12. In ACR, does enabling immutable tags block overwriting the `latest` tag?
13. How can you lower ACR/snapshot costs while preserving DR and rollback paths?
14. Why does the same digest passing Dev and failing Prod not prove the image is corrupt?
15. When may an image move from `Retained` to `Eligible for cleanup`?

**Answer hints:** (1) Mutable tags change targets. (2) Full digest, build/run record, and runtime `imageID`. (3) OCI serves containers; ECS images boot VMs/system disks. (4) Launch templates/DR need the image to spawn new instances. (5) No, not if image ref stayed unchanged. (6) Env vars load at Pod creation; requires reload or rollout. (7) Assess risk, re-scan, rebuild, and roll out patched image. (8) To revert to a pre-tested artifact. (9) Controller reconciles back to Git state. (10) DB schema evolves independently. (11) Code commit, digest, deploy/config revision, and schema version. (12) No, docs state `latest` is excepted. (13) Purge unreferenced items after dependency audits. (14) Runtime configs, secrets, and data differ. (15) Once dependencies, retention periods clear, and approval is granted.

## 22. Official documentation references

The links below belong to **Alibaba Cloud Documentation Center** plus Kubernetes/Helm docs. Always check product edition, region, account, pricing, SDK/CLI, and version specifics before applying:

1. [ACR — Enable image tag immutability](https://www.alibabacloud.com/help/en/acr/user-guide/turn-on-immutable-image-version) — repository-level tag immutability and the `latest` exception.
2. [ACR — Delete image tags using a retention policy](https://www.alibabacloud.com/help/en/acr/user-guide/delete-image-tags) — tag cleanup scope and conditions.
3. [ACR — Container image security scanning](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images) — image scanning and vulnerability findings.
4. [Security Center — Container image scanning overview](https://www.alibabacloud.com/help/en/security-center/user-guide/overview-8) — container image risks, service prerequisites, and pricing.
5. [ECS — Custom images](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-36) — creating, using, copying, sharing, managing, and deleting custom images.
6. [ECS — Image lifecycle FAQ](https://www.alibabacloud.com/help/en/ecs/faq-about-image-lifecycle) — copy/share limits, deletion effects, and snapshots.
7. [ECS — Delete a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/delete-a-custom-image) — impact on instances and snapshots.
8. [OOS — Create and update custom images](https://www.alibabacloud.com/help/en/oos/use-cases/use-oos-to-create-or-update-a-custom-image) — automated image updates.
9. [OOS — Update ECS instances with images](https://www.alibabacloud.com/help/en/oos/use-cases/use-images-to-update-ecs-instances) — rolling out images across ECS groups.
10. [OOS — Patch management](https://www.alibabacloud.com/help/en/ecs/user-guide/update-patches-to-improve-ecs-system-security) — OS patch management.
11. [ACK One GitOps — Overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — Git as desired-state source.
12. [ACK One GitOps — Deploy and rollback an application](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops) — sync and rollback, OutOfSync behavior.
13. [ACK One GitOps — Best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — releases and rollbacks.
14. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tags/digests and pull policies.
15. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollouts and status.
16. [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — config injection and updates.
17. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — storing and consuming secrets.
18. [Helm — Chart specification](https://helm.sh/docs/topics/charts/) — chart `version` and `appVersion`.
19. [Spring Boot — Externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — runtime config loading.
20. [Semantic Versioning 2.0.0](https://semver.org/) — interpreting MAJOR.MINOR.PATCH for APIs.

---

**Key takeaway:** Version lifecycle management on Alibaba Cloud means governing **artifacts, images, configurations, and dependencies together**, from creation through retirement. Every change requires **exact content identity, target environment, test evidence, approval authority, rollback readiness, and cleanup rules**, saving resources without breaking operations or recovery.

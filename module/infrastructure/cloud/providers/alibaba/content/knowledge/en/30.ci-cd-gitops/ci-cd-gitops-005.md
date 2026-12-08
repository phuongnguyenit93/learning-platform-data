# Promoting the Same Artifact Across Environments

> **Chapter:** CI/CD and GitOps  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Building, deploying, and operating applications on Alibaba Cloud with RAM, VPC, ECS, OSS, RDS, ACK, and container/serverless services; applying automation, security, monitoring, and cost control across the release workflow.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain **build once, deploy many** and distinguish **immutable artifacts** from **environment-specific configuration**.
2. Identify release versions using **digests/checksums**, source commits, metadata, test results, and provenance instead of trusting a `latest` label alone.
3. Design a workflow promoting the exact same artifact from **dev → staging → production** with acceptance gates, approvers, audit logs, and rollback capability.
4. Use **Alibaba Cloud Container Registry (ACR)** for image storage, **ACK** as the deployment target, and **ACK One GitOps/Argo CD** for application state synchronization where appropriate.
5. Design environment variables, ConfigMaps, Secrets, KMS, and Helm/Kustomize overlays without **rebuilding** for configuration differences.
6. Distinguish between **promoting an artifact**, **promoting deployment configuration**, **replicating an image**, and **rebuilding an application**.
7. Verify the actual running image, health/rollout status, database migration compatibility, and deployment records.
8. Handle overwritten image tags, deployments running the wrong artifact, accidental GitOps auto-updates to production, and failed rollbacks.

**Running scenario:** A team builds a Spring Boot application `shop-api`, using ACR to store OCI images, ACK to run workloads, and RDS to store orders. They want to test the exact image that passed staging before promoting it to production. When production fails, the team must pinpoint **which commit, which image digest, and which configuration set** were deployed, and perform a controlled recovery.

## 2. What Does Promoting the Same Artifact Mean?

In a CI/CD workflow, an **artifact** is the deployable output of a specific build, such as a JAR, ZIP, or OCI container image. **Promotion** means authorizing **that exact same output** for use in the next environment after passing appropriate evaluation steps.

Correct example:

~~~text
Commit abc123
  → Build once
  → shop-api:git-abc123
  → sha256:0123...789a (image digest)
  → deploy this digest to Dev
  → test in Dev
  → deploy the same digest to Staging
  → test in Staging + approve
  → deploy the same digest to Production
~~~

Error-prone anti-pattern:

~~~text
Dev:     build from branch develop → shop-api:dev
Staging: checkout branch staging and rebuild → shop-api:staging
Prod:    checkout main, build a third time → shop-api:prod
~~~

Three separate builds can produce **three different byte sequences**, even if the code looks identical, due to differing dependencies, base images, build timestamps, toolchains, or parameters. When production breaks, an earlier staging run may not have tested the actual production artifact.

**Core principle:** Create a **release candidate only once**. Environments validate and deploy that same release candidate; runtime/deployment configuration is separated and governed independently.

### 2.1. Why Not Rely Solely on Tags?

| Identifier | Meaning | Guarantees Immutable Content? |
| --- | --- | --- |
| Git branch `main` | Current source branch | **No**: the branch keeps changing |
| Git commit SHA | A specific source revision | Identifies source, insufficient to identify binaries if builds aren't reproducible |
| Image tag `latest` | Label assignable to another manifest | **No** |
| Image tag `v1.8.2` | Human-readable release label | Stable only if registry blocks overwrites and processes comply |
| OCI image digest `sha256:...` | Hash of the referenced image manifest | **Yes** for the exact hashed manifest content |
| JAR checksum `SHA-256` | Byte hash of the JAR | **Yes** for the checked file |

Tags help humans, while **digests** are better for confirming the exact tested image. A digest can represent an image manifest or a **multi-platform manifest index**; when inspecting runtime state, distinguish the shared index digest from architecture-specific image digests.

### 2.2. Building Once Does Not Mean Identical Configuration

The same image can connect to dev RDS or production RDS depending on **configuration** and **secrets** injected at runtime.

| Component | Preserved During Promotion | Varies by Environment |
| --- | --- | --- |
| Packaged JAR/code | Yes | No |
| OCI image and digest | Yes | No |
| Digest-bound SBOM, signature, scan report | Bound to same artifact | Acceptance policies may differ |
| RDS endpoint, VPC, namespace | No | Yes |
| Resource requests/limits, replicas | No | Yes, via GitOps config |
| Secrets/tokens/DB passwords | Not inside image | From per-environment secret sources |
| Feature flags | Supported in shared code | Different runtime values if approved |
| Traffic/ingress/canary config | No | Per environment and rollout policy |

**Never bake production URLs, passwords, or AccessKeys into JARs/images.** Doing so forces rebuilds per environment and risks leaking secrets in the registry.

## 3. CI/CD Model with Promoted Artifacts

~~~mermaid
flowchart LR
    A["Git commit + pull request"] --> B["CI: test, build, scan"]
    B --> C["ACR: release candidate by digest"]
    C --> D["Dev deploy: digest D"]
    D --> E{"Dev Gate PASS?"}
    E -->|"Yes"| F["Staging deploy: same digest D"]
    E -->|"No"| X["Stop / fix code, build new release candidate"]
    F --> G{"Staging gate + approval PASS?"}
    G -->|"Yes"| H["Production deploy: same digest D"]
    G -->|"No"| Y["Stop / investigate"]
    H --> I["Health, metrics, rollout and audit"]
    I --> J{"Stable?"}
    J -->|"Yes"| K["Release complete"]
    J -->|"No"| R["Rollback/mitigate using known-good digest"]
~~~

Separation of responsibilities:

- **CI** builds and tests release artifacts. CI may run on Alibaba Cloud DevOps Flow, ACR builds, or another platform chosen by the organization.
- **Registry/artifact repository** stores artifacts, metadata, and test evidence.
- **CD** deploys the selected artifact to the target environment. For containers, targets include ACK, EDAS, or Function Compute depending on runtime.
- **GitOps** turns Git into the desired-state source for Kubernetes applications, synced by Argo CD/ACK One GitOps; version updates happen via pull requests and commits.
- **Release governance** decides when promotion is allowed, who approves, failure criteria, rollback procedures, and live verification.

This flow does not require all environments to share one Kubernetes cluster. Dev, staging, and production can live in **separate clusters, namespaces, accounts, or regions**, provided they can pull the **exact artifact** and govern configuration.

## 4. Relevant Alibaba Cloud Services

| Product | Role in Workflow | Implementation Notes |
| --- | --- | --- |
| **Alibaba Cloud DevOps Flow (Yunxiao)** | Runs pipelines, passes artifacts between jobs, provides manual confirmation | Configure per-environment stages/host groups; do not assume dynamic environment selection in a single VM Deploy job |
| **Container Registry (ACR)** | Stores OCI images, tags, digests, repo permissions, scanning, distribution | Prefer private repositories; enable tag immutability where supported |
| **Container Service for Kubernetes (ACK)** | Runs Deployment/Service/Ingress; rolling updates and health probes | Verify nodes have permission to pull images from the registry in the right region |
| **ACK One GitOps / Argo CD** | Syncs manifests from Git to multiple ACK clusters | Separate permissions and auto-sync/manual-sync per environment |
| **RAM / STS** | Short-lived identities for CI runners, image pulls, GitOps controllers | Least privilege by registry, cluster, and role |
| **KMS / Secrets Manager** | Manages secrets/runtime credentials | Never store secrets in images or plaintext Git |
| **SLS / ARMS / CloudMonitor** | Logs, traces, metrics, health, and post-release observability | Track by artifact version and environment |
| **RDS / OSS / VPC** | Components the application depends on | Endpoints, networks, backups, and policies differ per environment |

Per official documentation, **ACR** supports digest management, vulnerability scanning, and image distribution. Some features like image signing or threat blocking vary by **edition**; verify ownership, pricing, and capabilities of ACR Personal/Enterprise at deployment time.

**ACK One GitOps** is based on Argo CD and supports multi-cluster deployments synced from repositories. Alibaba Cloud guides show Dev updating automatically while Staging/Production require approvals or configured release gates. Actual automation policies must be decided and verified by operations on each cluster.

## 5. Defining Immutable Artifacts and Release Records

When CI builds an image, record a **release record** linking the artifact with build and test evidence:

| Field | Illustrative Example | Role |
| --- | --- | --- |
| `release_id` | `shop-api-2026.11.29-abc123` | Internal release name |
| `source_commit` | `abc123...` | Links to built code |
| `build_run_id` | `ci-1842` | Build execution evidence |
| `artifact_repository` | `registry.example.aliyuncs.com/shop/shop-api` | Image storage location |
| `image_digest` | `sha256:<64 hex chars>` | Exact image identifier |
| `image_platforms` | `linux/amd64` or multi-arch list | Supported architectures |
| `sbom_ref` | URI of artifact's SBOM | Component inventory |
| `scan_result` | PASS per CVE policy | Security evaluation |
| `signature/provenance` | Location of signing/attestation proof if supported | Origin verification |
| `deploy_config_revision` | GitOps commit per environment | Deployment configuration |
| `approvals` | Dev QA, release owner, security when needed | Promotion control |
| `postdeploy_evidence` | Health, smoke, metrics, rollout | Release proof |

**Checksums provide identification, not a security guarantee.** A fixed image digest can still contain CVEs or malicious configs; combine scanning, signatures/provenance where supported, reviews, and access controls.

### 5.1. Tag Immutability in ACR

Container Registry Enterprise Edition can enable **immutable tags** at the repository level. Per docs updated September 17, 2026, this feature prevents overwriting **any tag except `latest`**; `latest` can still be overwritten. Therefore:

1. Never use `latest` as a promotion identifier.
2. Use readable commit/release tags for searching.
3. Save the **official digest** returned by the registry after push.
4. Pin Deployments using `repository@sha256:...`.
5. Maintain image cleanup policies that preserve artifacts actively running in production.

Immutable tags assist governance, **but do not replace checking digests in manifests and at runtime**.

## 6. Build-Once Example with Spring Boot

Assume Maven builds `shop-api` into `target/shop-api.jar`. Run build/test **only once** in the pipeline per release candidate.

### 6.1. Creating and Testing the JAR Before Packaging

~~~bash
# Example run in CI with a project-compatible JDK.
./mvnw -B clean verify
cp target/shop-api-*.jar target/shop-api.jar
sha256sum target/shop-api.jar
~~~

`cp` works only if Maven produces a single matching JAR; real project configurations must set an explicit artifact name and avoid grabbing original JARs, test JARs, or multiple packages. `sha256sum` is typically available on Linux runners; otherwise use an environment-supported hashing tool.

Illustrative Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/shop-api.jar /app/app.jar
EXPOSE 8080
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Verify directories/permissions and Java runtime match the project. In higher-security workflows, **pin the base image by digest** and use vetted base images.

### 6.2. Building and Pushing One Image to ACR

Reference commands; replace `registry...`, namespace, and tag with real account values:

~~~bash
# CI build stage: once per release candidate.
IMAGE_REPO="registry.example.aliyuncs.com/shop/shop-api"
RELEASE_TAG="git-abc123"

docker build -t "$IMAGE_REPO:$RELEASE_TAG" .
docker push "$IMAGE_REPO:$RELEASE_TAG"

# Inspect the digest/manifest accepted by the registry:
docker buildx imagetools inspect "$IMAGE_REPO:$RELEASE_TAG"
~~~

The inspect output shows the manifest or manifest index digest. Record **all 64 hex characters** verified from the registry. Paths in the example are placeholders, not real reachable endpoints. In practice, log in to ACR with temporary credentials/appropriate permissions before pushing.

**Mistake:** The Dev CI stage builds `shop-api:dev`, and the Staging stage runs `docker build -t shop-api:staging` again. That is a **rebuild**, not promoting the same artifact.

### 6.3. Writing the Release Manifest

~~~yaml
# Example release record saved by the pipeline; not a direct ACR config.
releaseId: shop-api-2026-11-29-abc123
sourceCommit: "abc123...full-commit"
buildRun: ci-1842
image:
  repository: registry.example.aliyuncs.com/shop/shop-api
  tag: git-abc123
  digest: "sha256:<fill real digest from ACR>"
  platforms:
    - linux/amd64
checks:
  unitTests: passed
  integrationTests: passed
  securityScan: passed
  sbomGenerated: true
promotion:
  dev: pending
  staging: pending
  production: pending
~~~

Store this record alongside pipeline history or in an appropriately permissioned artifact repository, linked to the commit and approval evidence. Never store credentials, tokens, or full secret environment dumps in release records.

## 7. Separating Environment Configuration from Artifacts

The same image can run with different parameters supplied at runtime via **deployment configuration**.

### 7.1. Spring Boot Configuration

Spring Boot reads configuration from sources like `application.yml`, environment variables, or external config according to framework precedence. The application should **define the configuration hooks**, while each environment supplies values externally.

Example `application.yml` in source:

~~~yaml
spring:
  application:
    name: shop-api
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Values must be provided at runtime. Never put real usernames/passwords in Git or images. If KMS/Secret Manager is integrated via sidecar/CSI/SDK, verify synchronization, rotation, and secret reloading while the app is running.

**Distinctions:**

- **Artifact version:** image digest.
- **Runtime config:** DB endpoints, environment variables, request timeouts, replicas, quotas, feature flags.
- **Secret:** passwords/tokens/credentials; usually requires a dedicated management workflow.
- **Infrastructure version:** Terraform, Helm chart, Kustomize base, or manifest Git revision.

When deploying, record both the artifact version **and** the deploy config revision. The same image with different config can still behave differently.

### 7.2. Kubernetes Deployment Using an Image Digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-staging
  labels:
    app: shop-api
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
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: shop-api-config
            - secretRef:
                name: shop-api-db-credentials
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 15
~~~

**The all-`a` digest is purely a syntax placeholder**; replace it with the real value from ACR before applying. Namespace names and endpoints are also examples. Probes succeed only if Spring Boot Actuator and liveness/readiness are configured, the app actually listens on port 8080, and its lifecycle matches.

When promoting the same image to prod, deploy containers with the **exact same digest**, swapping namespace, replicas, ConfigMap/Secret, resource quotas, and ingress per production policy.

### 7.3. ConfigMap and Secret

Example ConfigMap for staging:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-config
  namespace: shop-staging
data:
  SPRING_PROFILES_ACTIVE: "staging"
  CHECKOUT_FEATURE_ENABLED: "true"
  REQUEST_TIMEOUT_MS: "3000"
  SPRING_DATASOURCE_URL: "jdbc:mysql://rds-staging.example.internal:3306/shop"
~~~

These are non-secret illustrative values. In practice, internal hostnames and database names may still require restriction per organizational policy. **Never store DB passwords in a ConfigMap.** Standard YAML Kubernetes Secrets encode values in base64, and **base64 is not secure encryption**. Protect Secrets using RBAC, encryption at rest, and secret-manager integrations where supported.

## 8. GitOps Structure for Dev, Staging, and Production

Separate the **application source repo** from the **manifest/deployment repo** to keep promotions clear.

~~~text
shop-api-source/
  pom.xml
  src/
  Dockerfile
  .ci/

shop-api-deploy/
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
  policies/
    promotion-rules.md
~~~

`base/deployment.yaml` defines shared workload structure; each `overlay` contains only intentional differences like namespace, replicas, ingress, config, or the approved artifact digest.

**Note:** Per-environment Helm values can be used instead of Kustomize. Pick one clear approach per deployment unit to avoid confusing layers of overrides.

### 8.1. Kustomize Overlay Pinning Digest

Example `overlays/staging/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: shop-staging
resources:
  - ../../base
  - configmap.yaml
images:
  - name: registry.example.aliyuncs.com/shop/shop-api
    digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
replicas:
  - name: shop-api
    count: 2
~~~

In practice, replace the digest with the CI-verified one. When promoting from staging to production, open a pull request **updating the target digest only to the digest that PASSED staging**, plus separately reviewed production config changes.

The control point is: **CI builds the artifact**, while **the GitOps manifest records the running target**. ACK One GitOps/Argo CD reads the Git revision and syncs the cluster; avoid letting an image updater arbitrarily pick the "latest" tag for production.

### 8.2. Sample Promotion Pull Request

~~~text
PR: Promote shop-api release abc123 to production

Image:
  registry.example.aliyuncs.com/shop/shop-api@sha256:0123...789a

Evidence:
  - CI Build #1842 PASS
  - Dev Tests PASS
  - Staging Tests PASS
  - ACR scan PASS per policy
  - Staging deployment running exact digest and Healthy
  - RDS migration compatibility verified
  - Owner approval

Git Changes:
  overlays/production/kustomization.yaml:
    image digest: old → new

Post-deploy Plan:
  - check readiness/rollout
  - checkout smoke test
  - monitor p95/5xx/orders
  - roll back to old digest if thresholds breached
~~~

PR descriptions must reference the **full real digest**, not just an abbreviated snippet.

## 9. Promotion Workflow per Environment

### 9.1. Dev: Fast Feedback for Developers

- CI runs unit/integration tests, static checks, and artifact scans.
- Builds one image, pushes to ACR, and records the digest.
- Updates the Dev manifest to that digest; auto-sync can be enabled if Dev policy allows.
- Runs smoke tests: app ready, basic API request, test DB connectivity.
- On failure, **block promotion**; fix code and build a **new release candidate**.

In Dev, experimental features and mock data may be more flexible, but credentials, resources, and sensitive data still require governance.

### 9.2. Staging: Validating the Release Candidate

- Verify the artifact digest currently in Dev and confirm a valid release record.
- Open a PR/update the Staging manifest—**do not re-run `docker build`**.
- Sync Staging via ACK One GitOps/Argo CD or an equivalent CD job.
- Run integration, API contract, simulated E2E checkout, migration, and bounded performance/load tests.
- Check dependent systems like RDS, Redis/Tair, OSS, and WAF/ALB under staging conditions.
- Record evidence: **actual running staging digest**, Git revision, tests, and timestamp.

Staging need not match production in full scale, but must mirror **critical execution paths**, business-relevant configs, data schemas, and integrations for results to be meaningful.

### 9.3. Production: Replacing with the Gated Version

- Accept only release candidates that PASSED staging and remain present in the registry.
- Verify operator, account, cluster, namespace, region, and image pull permissions.
- Review Deployment update plan, replica count, rollout strategy, and dependency status.
- Approve PR/Manual Confirmation per policy.
- Sync the Production manifest to the chosen digest; monitor rollout and real user-experience metrics.
- Save the release record and operational outcomes; send release notifications if required by process.

**A digest succeeding in staging does not guarantee production will not fail**: data, load, secrets, quotas, network policies, and scale differ. Production therefore always needs post-deploy verification and a rollback plan.

## 10. Distinguishing Promotion from Rebuilding and Replication

Three actions are frequently lumped together as "pushing an image to production," yet carry different meanings:

| Operation | What Changes | Preserves Same Artifact? |
| --- | --- | --- |
| **Promote** | Approval status and target environment manifest | Yes, if digest is unchanged |
| **Retag** | Label attached to the same image manifest | Can preserve, **but digest must be verified** |
| **Replicate/copy registry** | Storage location in another repo, account, or region | Claim "same artifact" only after verifying digest/manifest and provenance |
| **Rebuild** | Re-runs compile/package/docker build | Never assume identical bytes |
| **Change config** | ConfigMap, Secret reference, replicas, or Helm values | Image unchanged; runtime behavior may differ |
| **Database migration** | DB schema/data | Outside image; must manage compatible rollout |

### 10.1. When Dev and Production Are in Different Regions

ACR Enterprise Edition supports cross-region image distribution/sync depending on features and plan. Using a registry close to the ACK cluster reduces image pull latency, but you must ensure:

1. Source and destination repositories are authorized.
2. The destination holds the exact artifact/manifest after sync.
3. **Image manifest digests** match when copy preserves the manifest; if the system converts manifests, verify provenance and payload equivalence rather than claiming hashes must match in every case.
4. Production manifests reference **the exact destination registry address and destination-verified digest**.
5. Artifact availability timing, network quotas/costs, and retention are aligned.

Do not assume copying a **tag** suffices: if the tag is overwritten after Dev runs, staging or production may pull a different manifest.

### 10.2. Difference Between Image Digest and Runtime imageID

A Kubernetes Deployment spec can specify `repository@sha256:...`; once a Pod runs, the runtime reports `imageID`. Depending on the container runtime and multi-platform images, the digest inside `imageID` may point to the architecture-specific manifest rather than the manifest list string recorded by CI. When reconciling, distinguish **image index**, **platform manifest**, and **image config digest**.

What matters is confirming the deployment resolved to the **exact approved content**, not forcing every field to display the exact same hash string when they represent different OCI objects.

## 11. Practicing GitOps with ACK One/Argo CD

Per 2026 Alibaba Cloud documentation, **ACK One GitOps** runs on a Fleet instance and uses Argo CD to manage multi-cluster applications. Depending on the scenario, operations configures Applications/ApplicationSets pointing to per-environment GitOps paths.

### 11.1. Creating Per-Environment Applications

An abbreviated learning example of an **Argo CD Application** for staging:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: shop-api-staging
  namespace: argocd
spec:
  project: shop-staging
  source:
    repoURL: https://git.example.com/platform/shop-api-deploy.git
    targetRevision: main
    path: overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: shop-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

**Illustrative YAML:** repository URL, Argo CD namespace name, project, and cluster server must match your real environment. With an ACK One Fleet managing multiple clusters, `destination.server` and deploy rights depend on registered clusters—not everything defaults to `https://kubernetes.default.svc`.

In staging/prod, you can **leave `automated` sync disabled** so updates require manual action/approval, or enable auto-sync after a PR is approved and merged if your organization accepts that model. "Manual" and "automated" are delivery policies, not security guarantees by themselves.

### 11.2. How Can an Image Updater Break Promotion Rules?

Some GitOps pipelines use **Argo CD Image Updater** to discover new tags in ACR and update Git automatically. If the updater is configured to auto-select the newest image across dev, staging, and production, production might jump to a digest **that was never tested or approved in Staging**.

Solutions:

- Auto-update **Dev only** for release candidate criteria.
- Once Dev PASSES, a promotion controller/owner **promotes that exact digest** to Staging.
- Once Staging PASSES and is approved, **promote that exact digest** to Production.
- Disable or restrict updaters from modifying Production values when policy requires gates.
- Protect Production branches/configs with code reviews, branch protection, and write restrictions.

ACK One docs show examples using `semver`, `latest`, `name`, or `digest` strategies for image updaters. Those are strategies for **selecting candidates from the registry**; preserving "build once, promote approved digest" still requires **release gates** and environment-scoped write permissions.

### 11.3. Drift and Source of Truth

Argo CD compares cluster state with Git manifests and can auto-sync or flag OutOfSync. Operators should not run `kubectl set image` directly in production and forget to update Git: the controller may **re-sync** back to the old configuration, wiping out the manual fix.

In emergencies:

1. Follow approved emergency runbooks, explicitly documenting direct changes if necessary.
2. **Bring the desired state in Git in line with the exact artifact** so the controller does not overwrite it.
3. Verify sync/health state and preserve audit trails.

GitOps preserves desired-state history; **Git rollback does not automatically restore databases or data altered by the new version**.

## 12. CI/CD with DevOps Flow and Artifacts for ECS

Not every application runs on ACK. For Spring Boot on **ECS VMs**, Alibaba Cloud DevOps **Flow** can build a JAR once, store the artifact, and deploy that exact JAR across host groups.

Per Flow documentation:

- **Artifacts** are outputs built within a pipeline and reused by downstream jobs/stages; they differ from **caches**, which reuse dependencies to speed up builds.
- Artifacts can be downloaded from repositories or package sources to deploy to hosts/ACK; ACR source support depends on instance type/integration path.
- Flow supports **VM Deploy** for ECS hosts managed via runners/agents, using separate host groups per environment.
- In a single host-deployment pipeline, **environments cannot be chosen dynamically at runtime** per documentation. Configure separate jobs per host group and insert **Manual Confirmation** between stages when needed.

A logical pipeline:

~~~text
Source commit abc123
  └─ Test + Build once → shop-api-abc123.jar + SHA-256
       └─ Upload to artifact repository
            ├─ VM Deploy Dev: download exact checksum
            ├─ Manual confirmation
            ├─ VM Deploy Staging: download exact checksum
            ├─ Approval
            └─ VM Deploy Production: download exact checksum
~~~

Each VM Deploy job simply **downloads the previously built artifact**, injects environment-specific config outside the JAR, and verifies the checksum before restarting the service. If a job re-runs `mvn package`, the workflow has degraded into a rebuild.

**Things to note:** Process management on ECS requires health checks, JAR rollback, logging, an unprivileged service user, and safe restart plans. Using the exact same JAR cannot compensate for mismatched host configurations or incompatible Java runtimes.

## 13. Acceptance Criteria (Promotion Gates)

Promotion gates decide whether **a release has enough evidence to advance**. Gates should be risk-based rather than imposing an overly heavy checklist on every trivial change.

| Gate | Dev | Staging | Production |
| --- | --- | --- | --- |
| Build and unit tests | Mandatory | Reuse CI evidence | Reuse CI evidence |
| Dependency/image scan | Mandatory per policy | Verify artifact unchanged | Recheck if new CVEs or policy requires |
| Image digest | Recorded from ACR | Must match selected artifact | Must match Staging-PASSED artifact |
| Integration/API contract | Basic smoke | Full critical paths | Safe smoke |
| E2E/Synthetic journey | Automated where possible | Checkout/test user | Low-impact checks |
| Migration/DB compatibility | Tested on test DB | Upgrade/rollback rehearsed | Readiness verified pre-release |
| Performance/SLO | As needed | Controlled load test | Monitor p95, error rate, availability |
| Manual approval | Optional per org | QA/release owner | Release owner, security if needed |
| Rollback readiness | Old version exists | Procedure rehearsed | Old digest and DB plan ready |

**You do not necessarily need to re-run the entire binary-level test suite** in every environment. However, checks involving **integration with each environment's config/network/DB** must run in the corresponding environment.

### 13.1. Promotion Does Not Mean Promoting All Configuration

Suppose Staging uses `CHECKOUT_FEATURE_ENABLED=true` while Production keeps it off. The **same digest** is still used, yet behavior differs. Gates must clarify:

- Which changes come from the **artifact**?
- Which changes come from **config/flags/secrets**?
- Do feature flags or new schemas alter runtime behavior?
- Do we need to test both states or run a production canary?

Hence, release records must capture both the **artifact digest** and the **config Git revision/feature flag snapshot**.

## 14. Database Migrations, Compatibility, and Rollback

This is where "promoting the same artifact" most often fails.

### 14.1. The Expand → Migrate → Contract Rule

For database changes:

1. **Expand:** add columns/tables/indexes in a way that lets the old version continue operating.
2. **Migrate:** update the application and backfill data, confirming both old and new versions work during the rollout.
3. **Contract:** drop old columns/paths only after every instance and dependent system stops using them.

For example, a new app version switches from column `phone` to `phone_e164`. If the migration drops `phone` before all new Pods are Ready, old Pods still serving requests will fail, and canary rollbacks will break. Preserve read/write compatibility throughout the transition window.

### 14.2. Rollbacks Must Separate Three Layers

| Layer | How to Revert | Limitations |
| --- | --- | --- |
| **Application image** | Point GitOps digest back to previous known-good version and re-sync | Does not automatically revert schemas or data |
| **Runtime config** | Revert ConfigMap/Helm values/feature flag commit | Verify secret/endpoint permissions and connectivity |
| **Database/data** | Follow approved migration/backup/restore plan | Restores may lose recent changes and impact transactions |

**Do not rely purely on `kubectl rollout undo` while Argo CD has auto-sync enabled.** The controller may reconcile back to Git's desired state. Under GitOps, the durable path is **reverting the pull request/commit to the old digest** and letting the controller sync, backed by a clear emergency procedure.

### 14.3. Observability-Driven Canary and Rollback

An example progressive delivery flow:

~~~mermaid
flowchart TD
    A["Production stable: digest A"] --> B["Deploy digest B to 5% traffic"]
    B --> C{"p95, 5xx, checkout success OK?"}
    C -->|"OK"| D["Increase to 25% and check"]
    C -->|"No"| R["Halt rollout, revert to digest A"]
    D --> E{"Metrics still OK?"}
    E -->|"OK"| F["100% digest B"]
    E -->|"No"| R
    F --> G["Post-deploy monitoring and save release record"]
~~~

Percentages are **illustrative**, not ACK defaults. Canaries require an actual traffic-splitting mechanism (Argo Rollouts, Kruise Rollout, ALB/Ingress, or compatible services). Default Kubernetes Deployment rolling updates **do not provide accurate percentage-based user canary splitting**.

## 15. Verifying Whether the Right Artifact Deployed

### 15.1. Checking Desired State

Before merging a promotion PR, confirm:

- Production targets the exact approved repository and digest.
- Kubernetes manifests render from the right revision.
- Namespace, cluster, account, and region match the release record.
- Secrets/configs were not unintentionally overwritten in the same PR.
- The image still exists in the destination registry and nodes have pull permissions.

Illustrative commands on an authorized runner:

~~~bash
# Inspect Kustomize-rendered manifests (do not print real Secrets).
kubectl kustomize deploy/overlays/production

# Or check the workload's image field after syncing.
kubectl -n shop-prod get deployment shop-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
~~~

Replace `deploy/overlays/production` with your actual repository path; these commands are read-only. If pipeline logs output rendered Kustomize YAML containing Secrets, **never write the full YAML to public logs**.

### 15.2. Checking Actual State and Health

~~~bash
# Read-only rollout and Pod status checks.
kubectl -n shop-prod rollout status deployment/shop-api --timeout=180s
kubectl -n shop-prod get pods -l app=shop-api

# Optionally view the imageID reported by the container runtime.
kubectl -n shop-prod get pods -l app=shop-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

**Do not treat `rollout status` PASS as sufficient:** Ready Pods can still fail checkout flows or return elevated HTTP 5xx. Combine synthetic transactions, RUM, ARMS traces, CloudMonitor/ALB metrics, and application logs. Signals must carry timestamps, release IDs, and environments.

### 15.3. Evidence to Save After Each Promotion

| Data Point | Value to Retain |
| --- | --- |
| Artifact | Repository + full digest, reference tag |
| Code | Source commit, PR link, CI run |
| Build assurance | Tests, scans, SBOM/provenance/signatures where present |
| GitOps | Manifest commit/revision, approver, app sync state |
| Deployment | Cluster, namespace, resource, sync time, actual running image |
| Verification | Health/smoke/E2E, p95, error rate, business success |
| Rollback | Previous digest, trigger conditions, and outcome if invoked |

A system can claim **"Production is running release abc123 that passed staging"** only with evidence linking **commit → artifact → staging verification → approval → production runtime**, not merely because tag names match.

## 16. Supply Chain Security and Deployment Access Control

### 16.1. Least-Privilege Access

- **CI builder** can push images to permitted ACR repositories; by default it has no permission to deploy to production.
- **Dev deploy role** deploys only to Dev clusters/namespaces.
- **Staging/Production promotion role** has permission to update target GitOps repos/destinations after approval.
- **GitOps controller** uses an identity scoped to target clusters; source code authors need no production kubeconfig.
- **ACK image pull identity** needs repository read permissions, preferring secretless pull integration where supported by edition/account.
- **Secrets** live in KMS/Secret Manager or approved secure mechanisms; never embed them in images, PRs, or artifact manifests.

If ACR resides in a different region or account from ACK, verify network paths, DNS, registry endpoints, RAM permissions, and data transfer fees. Never open a repo to public access just to work around `ImagePullBackOff`.

### 16.2. Scanning, SBOM, Provenance, and Signatures

A solid workflow typically includes:

1. Checking source code and dependencies prior to building.
2. Generating an SBOM and scanning the image **after pushing** or in image governance tied to the exact digest.
3. Enforcing policies on CVE severity, exception expirations, and approved packages.
4. Where supported by product/edition, signing images and requiring signature/provenance verification before deployment.
5. Blocking production if artifacts lack identity metadata or mandatory gate outcomes.
6. Archiving audit evidence without placing secrets or customer data inside artifacts.

Note: **an image passing scans at build time can still acquire newly disclosed CVEs** later. Production promotion gates should consider scan freshness and exception policies. Scanning does not replace business testing.

### 16.3. Protecting the GitOps Repository

- Branch protection, reviews, and per-environment write permissions.
- Prevent un-gated automation from editing the Production overlay.
- Audit every digest, config, and policy change.
- Configure GitOps reconciliation so operators understand its impact on manual changes.
- Never commit `Secret.data` containing real credentials even when base64-encoded; use encrypted/governed secret references.
- Avoid printing full `kubectl describe pod` outputs or environment dumps if credentials could leak into public logs.

## 17. Cost and Operational Risk of Build-Once Workflows

Costs extend beyond CI execution minutes:

| Component | Cost Driver | Optimization Approach |
| --- | --- | --- |
| **CI/build** | Runner CPU, dependency downloads, scans | Build release candidates once; use controlled dependency caches |
| **ACR** | Instance/edition, image storage, scans, cross-region replication | Controlled retention, keep only rollback-needed artifacts |
| **Network** | Cross-region/cross-VPC image pulls, egress | Place registries near clusters; review distribution |
| **ACK** | Nodes, Pods, ALB, storage, staging resources | Right-size replicas and environment uptime without sacrificing required tests |
| **SLS/ARMS** | Log, trace, and metric storage and collection frequency | Retention, sampling, sensitive data filtering |
| **Manual approval** | Engineering time and release wait times | Risk-based gates; automate repetitive checks |
| **Incidents/rollback** | Downtime, recovery, and data repair | Canaries, immutable artifacts, release evidence |

**Never delete all old images solely to save storage.** Retain at least active digests, approved rollback versions, and builds needed for compliance/investigation within required retention windows.

## 18. Lab Exercise: Promoting a Spring Boot Image

**Goal:** Prove Dev, Staging, and Production can use the **exact same OCI image digest** with separate configurations and explicit approval workflows.

**Prerequisites:** A small Spring Boot repo, runner capable of building Docker/OCI images, an ACR account, and at least an ACK dev/test environment. If no separate production exists, simulate production with a test namespace/cluster and perform only authorized actions.

### Part A — Create Release Candidate

1. Select a source commit and record its full SHA.
2. Run `./mvnw -B clean verify`, then build and push **one image** to ACR.
3. Capture the registry-verified digest and store a record with commit, build ID, target environments, and test results.
4. Run no additional application build commands during downstream promotion stages.
5. Verify private repository settings, tag immutability if supported by edition, pull permissions, and appropriate scans.

### Part B — Promote Through Three Overlays

1. Create `base` and `overlays/dev|staging|production` in a separate GitOps repository.
2. Put the **same digest** in Dev and Staging; use separate ConfigMaps/Secrets for DB endpoints, namespaces, and feature flags.
3. Inspect rendered manifests with Kustomize/Helm before syncing.
4. Let Dev auto-sync if suitable; require reviews for Staging.
5. Run API smoke tests and a simulated order creation journey in Staging.
6. Open a production PR stating **digest, tests, approver, and rollback digest**.
7. Sync Production (or simulated environment), verify `rollout status`, and inspect actual running images.

### Part C — Failure Drills

- **Case 1:** Someone updates `latest` without changing the GitOps digest. Explain why Production stays on the pinned artifact.
- **Case 2:** The production namespace cannot pull the image. Check repo/region/RAM and image address before loosening permissions.
- **Case 3:** Setting `SPRING_DATASOURCE_URL` incorrectly while keeping the image digest identical. Prove the fault belongs to **runtime config**.
- **Case 4:** The new app requires a DB column already dropped in staging, while prod has not migrated. Outline a schema-expansion plan and stop conditions.
- **Case 5:** An image updater swaps the Production overlay to an un-staged build. Locate the auto-update rule and restore the gate.
- **Case 6:** Production hits high HTTP 5xx after rollout. Walk through digest reversion and preventing GitOps from overwriting the rollback.

### Part D — Evidence Table

| Environment | GitOps Revision | OCI Digest | Rollout Outcome | Test/Approval |
| --- | --- | --- | --- | --- |
| Dev | Fill commit | **D** | PASS/FAIL | Unit + smoke |
| Staging | Fill commit | **D** | PASS/FAIL | Integration + E2E |
| Simulated Production | Fill commit | **D** | PASS/FAIL | Approval + smoke |

**D** must be the **exact same full verified digest** when environments reference the same registry/manifest. If using a different region's registry that transforms manifests, record the destination digest separately along with content-linkage evidence; never claim different hashes are "equivalent" without proof.

**Pass criteria:** The learner demonstrates a chain of evidence from commit to runtime, performs zero rebuilds during promotion, uses verified digests, separates config/secrets from images, enforces gates, and plans rollbacks compatible with GitOps and databases.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Building separately for Dev, Staging, Prod | Cannot prove staging tested the production binary | Build one release candidate; promote the exact artifact |
| Using `latest` in Production | Tag content can silently change | Pin digests, record release IDs |
| Versioned tags with overwrites allowed | Same tag can represent different artifacts | Enable tag immutability and verify digests |
| Baking DB URLs/secrets into Dockerfile/JAR | Forces rebuilds and risks secret leaks | External config, KMS/Secrets Manager |
| Same digest but forgetting config revision | Hard to reproduce staging/prod differences | Record artifact + config + flags |
| Image updater pushing new builds straight to Prod | Bypasses staging gates | Restrict updaters, protect branches, enforce approvals |
| Giving all developers production deploy rights | Risk of unreviewed changes | Separate RAM roles and GitOps write permissions |
| Assuming Argo CD Healthy = working checkout | Misses business logic failures | Synthetic transactions, metrics, traces |
| Running `kubectl rollout undo` and ignoring Git | Argo CD may sync back to faulty version | Revert desired state in Git |
| Dropping DB columns during rollout | Old/canary instances break, rollback fails | Expand–migrate–contract |
| Copying tags cross-registry without verification | No proof content matches | Verify destination digest/provenance |
| Purging all old images during registry cleanup | No rollback target available | Retain based on deployment status and policy |
| Switching repo to public on pull errors | Exposes artifacts and increases supply chain risk | Fix scoped RAM/registry networking properly |
| Recording only tags in incident logs | Cannot identify running binary | Record full digest, GitOps revision, and runtime imageID |
| Rebuilding to roll back | May not reproduce exact prior bytes | Redeploy stored and verified old artifact |

## 20. Self-Check Questions

1. Why is the same Git commit insufficient to guarantee identical binaries across environments?
2. `shop-api:v1.0` was retagged and pushed again. Why verify the digest even though the tag name didn't change?
3. What stays constant when promoting an artifact? Which settings still vary between Dev and Production?
4. Why allow Dev to pick up new builds automatically while requiring explicit approvals for Production?
5. How do you prove Production is running the exact image that passed Staging?
6. `kubectl rollout status` succeeds, yet checkout fails. Which other signal sources must you inspect?
7. When rolling back in GitOps, why must you update the desired state in Git?
8. Does enabling GitOps auto-sync automatically make production approvals safer? What does it depend on?
9. Distinguish cross-region image replication from rebuilding from code. When might a digest change?
10. If a new image requires a different RDS schema from the previous version, what must be prepared before deployment?
11. In Alibaba Cloud DevOps Flow deploying to ECS, how do you reuse the same JAR across multiple host groups?
12. Why doesn't a scan PASS at build time guarantee the image remains safe on promotion day?
13. Which fields are mandatory in a release record for incident traceability?
14. Can the same artifact run on a cluster with a different CPU architecture if the image only supports `linux/amd64`?
15. Is base64 encoding in Kubernetes Secrets secure enough to commit all secrets to Git?

**Hints:** (1) Dependencies, toolchains, and base images can vary; use artifact digests/checksums. (2) Tags can be mutable. (3) Binary stays identical; runtime config/secrets/scale differ. (4) Blocks untested versions from bypassing gates. (5) Full digest in registry, GitOps manifest, and runtime imageID. (6) Synthetic/API E2E, error rates, logs, traces, DB. (7) Controllers reconcile toward Git. (8) Depends on branch protection, PR approvals, and policies. (9) Manifest-preserving copy keeps digests; manifest conversion can change them. (10) Backward-compatible migrations, backups, and rollback plans. (11) One build artifact + checksum, per-host-group VM Deploy jobs, and manual confirmation. (12) New CVEs emerge and policies evolve. (13) Commit, digest, build, tests, config revision, approvals, outcome. (14) No, unless the compatible platform is present. (15) No; base64 is not encryption.

## 21. Official Reference Documentation

The resources below belong to the **Alibaba Cloud Documentation Center** and Kubernetes/Argo CD guides. Actual implementations must be checked against your ACR edition, ACK cluster, region, RAM roles, and product versions.

1. [Container Registry — What is ACR?](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry) — registries, digests, scanning, and editions.
2. [ACR — Configure immutable image tags](https://www.alibabacloud.com/help/en/acr/user-guide/turn-on-immutable-image-version) — tag immutability and the `latest` exception.
3. [ACR — Main features of repositories](https://www.alibabacloud.com/help/en/acr/user-guide/main-features-of-a-repository) — image digest management, push/pull, and permissions.
4. [ACR — Deploy images to ACK, EDAS and Function Compute](https://www.alibabacloud.com/help/en/acr/getting-started/use-acr-images-to-deploy-applications-in-other-cloud-products) — consuming artifacts across runtimes.
5. [ACK — Container Registry ACR integration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/container-registry) — image distribution and pull capabilities.
6. [ACK One GitOps — Overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — multi-cluster Argo CD and Git as config source.
7. [ACK One GitOps — Build multi-cluster CD pipeline](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/fast-multi-cluster-cd-with-ack-one-gitops) — Dev/Staging/Production model.
8. [ACK One GitOps — Best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — CI image builds, updaters, rollouts, and access control.
9. [ACK One GitOps — Deploy applications](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops) — manifest sync and rollback with Argo CD.
10. [Alibaba Cloud DevOps Flow — Artifacts](https://www.alibabacloud.com/help/en/yunxiao/user-guide/step-product-artifacts) — pipeline artifacts vs. caches.
11. [Alibaba Cloud DevOps Flow — Deploy to hosts](https://www.alibabacloud.com/help/en/yunxiao/user-guide/host-deployment-1) — VM Deploy, host groups, and Manual Confirmation.
12. [Alibaba Cloud DevOps Flow — Download artifacts](https://help.aliyun.com/en/yunxiao/user-guide/download-general-products-warehouse) — reusing artifacts for deployment.
13. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image names, tags, and digests.
14. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollouts, status, and rollbacks.
15. [Argo CD — Declarative setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/) — GitOps Applications/configuration.
16. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — separating runtime config from apps.
17. [Spring Boot — Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — liveness/readiness with Actuator.

---

**Key takeaway:** **Build once, promote the same artifact** ensures Dev, Staging, and Production receive the exact same release candidate with clear content identification. On Alibaba Cloud, ACR stores and identifies images, ACK runs applications, ACK One GitOps/Argo CD manages declarative state, and CI/CD gates control when an artifact advances. Every release must prove **which artifact ran, which configuration was used, who approved it, which tests PASSED, and which version to roll back to if needed**.

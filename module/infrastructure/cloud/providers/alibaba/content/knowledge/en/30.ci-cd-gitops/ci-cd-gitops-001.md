# Designing a Build, Test, and Deployment Pipeline to Alibaba Cloud

> **Chapter:** CI/CD and GitOps  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` – building and operating applications on Alibaba Cloud with RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration; while ensuring security, scalability, monitoring, and cost control.  
> **Scope:** Building a pipeline for a Java/Spring Boot application using Alibaba Cloud DevOps (Flow), Container Registry (ACR), Container Service for Kubernetes (ACK), and a GitOps option with ACK One/Argo CD; comparing ECS and Serverless App Engine (SAE) deployment paths. All service names, domains, versions, and thresholds are illustrative.

A pipeline that only runs `mvn package` and pushes a new build to a server is not enough to guarantee reliable releases. Code changes can pass unit tests yet fail when connecting to RDS, images may contain unpatched vulnerabilities, or a Kubernetes configuration may remove replicas currently serving traffic. A good pipeline must connect **source code → test evidence → immutable artifact → deployment configuration → actual application state**, while knowing when to stop if a quality gate fails.

## 1. Objectives and Real-World Scenario

After this lesson, learners will be able to:

1. Distinguish between **CI**, **continuous delivery**, **continuous deployment**, and **GitOps**; determine when changes are released automatically and when approval is required.
2. Design a chain of build, test, security checks, packaging, publishing, staging deployment, smoke testing, production promotion, and post-deployment verification.
3. Organize artifacts using **JAR checksums** and **container image digests**, ensuring the exact tested build is promoted across environments.
4. Choose appropriate tools: Alibaba Cloud DevOps Flow/Codeup, ACR, ACK, SAE, ECS, ROS, ActionTrail, SLS, ARMS, and CloudMonitor.
5. Define pipeline permissions using RAM/STS/OIDC or controlled service connections, separating build and production deployment responsibilities.
6. Use Kubernetes readiness/rolling updates and Argo CD GitOps to release, monitor configuration drift, and roll back according to the source of truth.
7. Set quality gates, track DORA/SLO metrics, investigate failed pipelines, and manage costs for runners, registries, clusters, and surge capacity.

**Scenario:** The `orders-api` service uses Java 21 and Spring Boot, connects to ApsaraDB RDS over a VPC, processes orders, and runs 3 replicas in ACK. Previously, engineers built the JAR on personal laptops, pushed images tagged `latest`, and edited the Deployment manually. When a new version caused an outage, nobody knew the exact image, which unit tests had run, or which version was running in production. The team transitions to CI/CD with a release ID tied to a Git commit and image digest, staging tests, metric-based verification, and then updating the production GitOps repository.

## 2. Overall Pipeline Design

### 2.1. Flow from Code to Users

~~~mermaid
flowchart LR
    D["Developer / Pull Request"] --> G["Git / Codeup"]
    G --> CI["Flow / CI runner: build + unit/integration tests"]
    CI --> Q{"Quality & security gates?"}
    Q -- "Failed" --> X["Stop, save report"]
    Q -- "Passed" --> I["Package and push ACR"]
    I --> S["Staging deploy"]
    S --> T["Smoke / E2E / load checks"]
    T --> P{"Release approval?"}
    P -- "No" --> X
    P -- "Yes" --> C["Promote release manifest"]
    C --> O["ACK / SAE / ECS production"]
    O --> M["SLS / ARMS / CloudMonitor / SLO"]
    M --> R{"Regression?"}
    R -- "Yes" --> B["Rollback version/config/traffic"]
    R -- "No" --> V["Release accepted"]
~~~

With **GitOps**, the `Promote release manifest` block does not need to grant `kubectl apply` permissions on production to the CI runner: CI produces the artifact and opens a PR to update the declarative repository; **Argo CD** synchronizes the approved version from Git to the cluster. With **push-based CD**, Flow/Jenkins/GitLab CI calls the deployment API directly after quality gates and approval. Both release styles can coexist, but **one source of truth** must be chosen per application/environment.

### 2.2. Alibaba Cloud Components

| Need | Service/Tool | Role |
| --- | --- | --- |
| Source control, PR, code review | Alibaba Cloud DevOps **Codeup** or another Git provider | Stores source code, triggers CI, manages branch permissions |
| CI/CD orchestration | Alibaba Cloud DevOps **Flow** (Pipeline Flow) or Jenkins/GitHub Actions | Orchestrates jobs, runners, tests, scans, approvals, releases |
| Dependency/JAR artifacts | Alibaba Cloud DevOps **Packages**, Maven repository, or versioned OSS | Holds JARs, checksums, SBOMs, test reports |
| Container image | **Container Registry (ACR)** | Stores images, tags, digests, scan/sign (edition-dependent), pull/push permissions |
| Container deployment | **ACK** | Deployment, Service, Ingress, probes, HPA, rollout |
| Multi-cluster GitOps | **ACK One GitOps/Argo CD** or self-managed Argo CD | Watches Git, reconciles actual state, alerts on drift |
| Serverless application management | **SAE** | Runs Java JAR/WAR or container images depending on application type |
| VM-based hosting | **ECS**, Cloud Assistant, Flow Runner, or an equivalent release tool | Deploys JAR/containers with a service manager and load balancer |
| Environment IaC | **Resource Orchestration Service (ROS)** or Terraform | Provisions VPC, ECS, RDS, ACK, and infrastructure policies |
| Execution permissions | **RAM roles/STS**, OIDC federation, and service connections | Grants temporary credentials or scoped delegation |
| Monitoring/auditing | **SLS**, **ARMS**, **CloudMonitor**, **ActionTrail** | Logs, traces, SLOs/metrics, change auditing |

Alibaba Cloud DevOps Flow provides templates/steps for Java, Maven, testing, image builds, and Kubernetes deployments. Pipelines can run in a managed build cluster or a build environment placed inside a **user VPC**. When ACR/ACK APIs only expose private endpoints, network connectivity and permissions from the build runner to ACR/ACK over the VPC must be configured; do not arbitrarily open public endpoints just to let a job run.

### 2.3. How Do CI, CD, and GitOps Differ?

| Model | Trigger and Output | Who Modifies Production? | Key Considerations |
| --- | --- | --- | --- |
| **Continuous integration (CI)** | Commit/PR → build, test, checks → artifact | Does not necessarily deploy to production | Catches bugs early, runs repeatably |
| **Continuous delivery** | Artifact ready after gates and staging, with **approval** | Pipeline/operator upon approval | Ready to release on demand |
| **Continuous deployment** | Every change passing gates is deployed automatically | Pipeline deploys without per-release human approval | Requires strong tests and rollback |
| **GitOps** | Desired state in Git is reconciled by a controller | Argo CD/Flux with access to the cluster | Git is the source of truth for config; CI does not push manifests directly to production |

GitOps **does not replace CI**: Argo CD does not compile Java, run unit tests, or build images on its own unless wired with appropriate tools. It replaces the orchestration of **deployment state** and provides visibility, comparison, and synchronization between desired state and the cluster.

## 3. Establishing a Release Contract

Before choosing pipeline plugins, you must agree on how a release is identified.

### 3.1. Source, Artifact, Manifest, and Environment

Example of an **internal** release manifest:

~~~yaml
release_id: orders-api-r20261129-02
service: orders-api
source:
  git_commit: 9fd0abcf1234567890abcdef1234567890abcdef
  git_tag: v1.8.0
build:
  java: "21"
  maven: "3.9.x"
  tests_report: "reports/orders-api-1.8.0"
artifact:
  jar_sha256: "REPLACE_WITH_REAL_SHA256"
  image: "registry.cn-hangzhou.aliyuncs.com/example/orders-api"
  image_digest: "sha256:REPLACE_WITH_REAL_IMAGE_DIGEST"
  sbom_ref: "sbom/orders-api-r20261129-02"
deployment:
  manifest_git_commit: "REPLACE_WITH_DEPLOY_REPO_COMMIT"
  staging: "approved"
  production: "pending"
observability:
  dashboard: "INTERNAL_DASHBOARD_LINK"
  rollback_release_id: orders-api-r20261122-01
~~~

This is a **team-designed release governance schema**, not YAML imported directly into Flow/ACK. Fields marked `REPLACE_WITH` must be populated by the pipeline. The goal is to be able to trace back from a production Pod or an incident ID to the source commit, Dockerfile/base image, tests, image digest, manifest, and approver.

**Artifact identification:**

- **JAR:** store version, SHA-256 checksum, and build metadata; do not overwrite an older release's JAR file at the same path with a new artifact.
- **Image:** tag by commit SHA or release ID for easy lookup, but the **digest** is what identifies immutable content. Do not rely solely on `latest` to conclude which code is running.
- **Deployment:** store manifest/Kustomize/Helm chart versions with their own commits, environment variable lists, and change info. Do not let scripts manually string-concatenate image tags without recording them.
- **Config/secret:** separate non-sensitive configuration from secrets; secret references live in the manifest, while secret values are managed through an approved solution and never committed to Git.
- **Database migration:** version using tools like Flyway/Liquibase; requires a separate forward/backward plan because rolling back a container does not revert schema/data changes.

### 3.2. The Tested Build Must Be the Promoted Build

Follow **build once, deploy many**: CI builds one image, scans/tests it, and produces a digest. Then staging, canary, and production **reuse the same digest**; environments may differ in replicas, external endpoints, RAM roles, quotas, and config/feature flags. If each environment rebuilds the Dockerfile from source, it might pull a different base image or dependencies, making staging results unrepresentative of production.

With ACR, maintain a retention policy that does not delete digests still within the rollback window; if multi-region or cross-account replication is needed, track the **destination digest** after sync and verify artifact equivalence before updating manifests.

## 4. Trigger, Branch, and Promotion Strategy

### 4.1. Triggers by Change Type

| Event | What Runs | Expected Outcome |
| --- | --- | --- |
| Open/update Pull Request | Style validation, build, unit tests, static analysis, dependency scan, policy checks | Reports status to PR; does **not** push images to production |
| Merge to `main` | Clean build, integration tests, SBOM/checksum generation, publish to ACR, deploy dev/staging | Candidate build with a release ID |
| Approved release tag | Reuse published digest, review manifests, deploy staging/prod per policy | Traceable and reversible |
| Changes in `deploy/` directory | Validate Kubernetes/Helm/Kustomize, policy/schema/security checks | Valid manifests, diff preview |
| Scheduled/nightly | Deep integration, SAST/DAST, regression, bounded load/chaos tests | Catches slow-burning bugs at reasonable cost |
| Security/dependency advisory event | Controlled rebuild/re-scan | New candidate and scan results |

Do not run a production deployment solely because a new PR was opened. Sensitive changes require branch protection, code owners, mandatory CI checks, separate production approvals, and actor history. The pipeline workflow definition is also code that requires review, because modifying the pipeline can affect environment access permissions.

### 4.2. Separating Two Repositories in GitOps

Example layout:

~~~text
orders-api-source/
  pom.xml
  src/
  Dockerfile
  ci/
    pipeline.example.yaml
  docs/
    release-runbook.md

orders-api-deployment/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
    staging/
    production/
  policies/
  environments.md
~~~

With GitOps, the **source repo** owns code/tests/Dockerfile, while the **deployment repo** owns the application's desired state and environment parameters. CI creates a PR updating the image digest or release manifest in the deployment repo, while Argo CD has read access to the repository and reconciles the cluster.

A monorepo can be used if the scale fits; the important separation is **responsibilities/permissions and change history**, not a strict requirement for two separate Git repositories.

## 5. Quality Gates from Build to Deploy

### 5.1. Test Matrix and Blocking Thresholds

| Stage | Checks | When Failed |
| --- | --- | --- |
| Source validation | Formatting, compilation, linter, commit/license rules | Block merge |
| Unit tests | Java logic, validation, error handling, boundary cases | Block merge/candidate build |
| Integration tests | Spring context, HTTP API, DB/queue against test environment | Block publish/deployment |
| Contract tests | REST/async events, schema compatibility | Block breaking consumer contracts |
| Security checks | SAST, dependency/CVE scan, secret scan, container/Dockerfile scan | Block per approved risk policy |
| Artifact checks | JAR reproducibility where applicable, checksum, image digest, SBOM, image signing if supported | Reject artifacts without provenance |
| Staging tests | Smoke, E2E, migration, performance, synthetic transactions | Do not promote |
| Deployment verification | Readiness/rollout status, ALB backend health, runtime logs | Halt release, triage |
| Production observation | 5xx, p95, order failures, saturation, error budget | Hold/drain traffic or roll back |

**Do not equate coverage with quality.** A threshold like "unit test coverage over 80%" does not guarantee the absence of critical bugs; the test suite must verify real business invariants. SAST and image scans require triaging exploitability, remediation timelines, time-bound exceptions, and approvers. Do not simply ignore all high/critical alerts just to keep the pipeline "green."

### 5.2. Maven Pipeline for Java/Spring Boot

A basic build from checked-out source using Java 21/Maven appropriate for the project:

~~~bash
# CI runner with JDK 21 and Maven installed.
mvn -B -ntp clean verify

# Inspect the generated artifact per project configuration.
ls -lh target/

# Generate checksum of the actual JAR used for deployment.
sha256sum target/orders-api.jar
~~~

`target/orders-api.jar` is an example: in a real project, configure Maven `finalName` or use the exact artifact path produced by the build. The `verify` command can run both unit and integration tests **if** the project configures Surefire/Failsafe appropriately; do not assume every project automatically has integration tests. Builds must fail when tests fail—avoid `-DskipTests` in production release pipelines.

For tests depending on RDS/Redis/Message Queue, use test containers, a dedicated test database, or an isolated service sandbox. Never run destructive integration tests against production RDS. Manage schema seeds/migrations, timeouts, and retries only for transient infrastructure issues, and retain logs/test reports on failure.

### 5.3. Verifiable Image Packaging

Example `Dockerfile` for the CI-built JAR:

~~~dockerfile
# Pin base image digest in production environments whenever possible.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/orders-api.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In CI:

~~~bash
# Example using an image repository created in ACR.
IMAGE_REPO=registry.cn-hangzhou.aliyuncs.com/example/orders-api
RELEASE_TAG=9fd0abcf

docker build --pull -t "$IMAGE_REPO:$RELEASE_TAG" .

# Log in to ACR using an appropriate service connection / temporary credentials.
# Do not echo passwords or pass tokens on logged command lines.
docker push "$IMAGE_REPO:$RELEASE_TAG"

# Retrieve the exact digest from the registry or ACR API and save it to the release manifest.
docker buildx imagetools inspect "$IMAGE_REPO:$RELEASE_TAG"
~~~

The example above assumes the builder is authenticated and authorized to push; the inspect command only works when `docker buildx` is available on the runner. Do not confuse the **Docker local image ID** with the registry digest. Flow pipelines should use built-in **Docker login ACR** and image build/push steps where available, or scripts with secret masking. ACR Enterprise Edition offers scan/sign/threat blocking capabilities depending on edition; do not assume every edition includes automatic image signing policies.

**Supply chain hardening steps:** pin base image digests, check licenses and CVEs, generate SBOMs in a standard format, attest build provenance if supported by infrastructure, scan container images after push, and sign/verify signatures where applicable. Separate builder/registry accounts from production runtime accounts. With ACK, the runtime only needs image pull permissions via the appropriate mechanism; never grant push permissions to workloads.

## 6. Setting Up a Pipeline with Alibaba Cloud DevOps Flow

### 6.1. UI Workflow

According to Alibaba Cloud DevOps documentation, **Flow** provides templates for Java, testing, image building, and **Kubernetes apply deployment**. A workflow can be implemented as follows:

1. Create a project/pipeline and select a **source repository** in Codeup or a supported Git provider; configure webhooks/triggers for PRs and merges.
2. Select an appropriate Java template or create a pipeline in **Visual Orchestration**, separating stages for `Build & Test`, `Security`, `Package`, `Deploy Staging`, `Verify`, and `Promote Production`.
3. Create **service connections** to ACR and ACK/ECS/SAE. Configure RAM identities with least privilege, correct region, and secret masking.
4. Select a **build cluster/runner**: if the registry/ACK API is only reachable via VPC, run the runner in an appropriately connected zone using reachable VPC addresses for ACR and the API server instead of opening public endpoints.
5. Build/test Java, archive test reports and artifacts. Package the image and push to ACR after passing quality gates.
6. Add a **staging** deployment step, such as Kubernetes apply in Flow or updating the GitOps repo; wait for rollout and run smoke tests through the real access path.
7. Configure an **approval gate** before production per team policy; allow only artifact digests that passed staging.
8. Run the production release, monitor rollout/metrics, and emit results and release metadata; if it fails, trigger the rollback runbook.

**Network note:** A build job may succeed when downloading Maven dependencies yet fail when pushing to ACR because it uses a public hostname instead of a private endpoint, or fail on `kubectl` due to API server allowlists. In a VPC-only environment, verify the connectivity path **runner → source/dependency → ACR → ACK API** step by step; ports and permissions depend on the actual architecture.

### 6.2. Pseudo-Pipeline for Design Review

The file below is a **vendor-neutral logical model**, not a YAML configuration to import directly into Flow:

~~~yaml
pipeline: orders-api
triggers:
  - pull_request
  - merge_to_main

stages:
  - name: validate
    commands: [format-check, compile, unit-tests, secret-scan]

  - name: integration_test
    commands: [start-isolated-dependencies, integration-tests, contract-tests]

  - name: package
    when: merge_to_main
    commands: [build-jar, checksum, build-image, generate-sbom, scan-image]
    outputs: [release-id, image-digest, test-report, scan-report]

  - name: publish
    when: quality_gates_passed
    commands: [push-acr, verify-digest]

  - name: staging
    commands: [deploy-digest-to-staging, wait-readiness, smoke-tests]

  - name: production
    when: approved_and_staging_passed
    commands: [promote-same-digest, verify-prod]

  - name: observe
    commands: [evaluate-slo, record-release, notify-owner]
~~~

In real Flow, implement this using stages/jobs/tasks mapped to your account's service connections, variables, templates, and approval gates. Do not attempt to import the pseudo-YAML above as a valid file expecting the pipeline to run.

### 6.3. Using ECS or SAE Instead of ACK

**ECS:** CI builds a JAR or image and stores it in Packages/OSS/ACR; CD uses Flow Runner, Cloud Assistant, controlled SSH, or an appropriate release system to deliver the artifact to an instance group. Create versioned release directories, health endpoints, systemd restart/graceful shutdown, ALB target group/cutover, and old-version cleanup. Simply copying a JAR and restarting all ECS instances simultaneously can cause service downtime.

**SAE:** SAE supports deploying Java via JAR/WAR (depending on runtime) or container images. CI/CD can integrate via Flow/Jenkins using ACR images. In SAE, configure appropriate health checks, namespace, VPC/vSwitch, autoscaling, and deployment policy. **Do not use Helm charts directly as with ACK**; per SAE documentation, it is not a standard Kubernetes cluster for Helm. If using SAE-supported API/YAML deployments, follow SAE's own format rather than assuming an arbitrary ACK Deployment manifest will run as-is.

**Function Compute:** For event-driven/serverless workloads, CI builds the artifact or container image and deploys to the corresponding service/function version and triggers. Releases require testing events, permissions to OSS/queues/event buses, concurrency, and logs; canary/rollback behavior depends on service versions and the available deployment method.

## 7. Deploying to ACK: Workloads, Health, and Rollout

### 7.1. Sample Kubernetes Deployment

Example manifest deploying `orders-api` after building the image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 8
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: registry.cn-hangzhou.aliyuncs.com/example/orders-api:9fd0abcf
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

This is an illustrative **staging** Deployment containing a readable image tag; in production, **pin the digest** in the actual release manifest/deployment. The probes assume Spring Boot Actuator exposes `/livez` and `/readyz`; configure Actuator so they actually exist on the main port.

- `startupProbe` gives the JVM time to start/warm up before liveness/readiness probes take over; measure actual startup duration.
- `readinessProbe` determines which Pods are eligible to receive new traffic. An application returning 200 on `/livez` might still not be ready.
- `maxSurge: 1` allows adding a temporary Pod; `maxUnavailable: 0` strives to maintain available Pod count but requires sufficient resources/quota.
- `minReadySeconds` requires a Pod to stay Ready long enough before being counted as Available. `progressDeadlineSeconds` marks the Deployment progression as failed when incomplete, **without rolling back automatically**.
- `terminationGracePeriodSeconds` must align with graceful shutdown duration and ALB/SLB **connection draining**; if ACK uses readiness gates, configure the backend controller/service properly per documentation.

### 7.2. Rollout Monitoring Commands

~~~bash
# Check context before operating.
kubectl config current-context
kubectl -n staging get deployment orders-api
kubectl -n staging get pods -l app=orders-api -o wide

# Wait for rollout completion and fail if the deadline is exceeded.
kubectl -n staging rollout status deployment/orders-api --timeout=15m

# Investigate if no Pods become ready.
kubectl -n staging describe deployment orders-api
kubectl -n staging get events --sort-by=.lastTimestamp
kubectl -n staging logs deployment/orders-api --tail=100
~~~

Do not treat a successful `rollout status` as business verification: run smoke tests through the real entry path (Ingress/ALB), verify RDS connectivity, process a safe sample order request, and measure HTTP 5xx/p95. For canary releases, group logs/metrics by version to compare against stable.
## 8. GitOps with ACK One and Argo CD

### 8.1. Controller Reconciling Git with the Cluster

In the GitOps model, **Git holds the desired state**: Kubernetes manifests or Helm/Kustomize configurations describing image versions, replicas, resources, Services, and config references. **Argo CD** periodically or on webhook compares Git against the live Kubernetes state, displays `Synced/OutOfSync` and `Healthy/Degraded/Progressing` per resource, and synchronizes according to policy.

**ACK One GitOps** is provided by Alibaba Cloud, based on Argo CD, to manage applications across fleets/multiple clusters. Official tutorials require **fleet management**, clusters associated with the fleet, and appropriate GitOps/kubeconfig permissions. Enabling GitOps may provision billable resources such as SLB and ECI; account for costs and control Argo CD access permissions.

~~~mermaid
flowchart LR
    A["CI: approved commit"] --> B["Build/test/scan"]
    B --> C["ACR image digest + SBOM"]
    C --> D["PR updating deployment repo"]
    D --> E["Review & merge"]
    E --> F["ACK One GitOps / Argo CD"]
    F --> G["Reconcile ACK cluster"]
    G --> H["Readiness + ALB health + SLO"]
    H --> I["Record release status"]
~~~

**Do not let two systems control the same resource.** If Flow runs `kubectl set image` against production while Argo CD has `selfHeal` enabled on the same Deployment, Argo CD may overwrite the image back to what is in Git. The proper approach is to designate Git as the source of truth for GitOps workloads and have Flow open PRs/promotions, or cleanly separate resources managed by push-based CD.

### 8.2. Argo CD Application Example

The manifest below is a **same-cluster Argo CD** example for understanding the Application structure. For **multi-cluster ACK One GitOps**, replace `destination.server` with the API endpoint/cluster name registered in Argo CD and follow your organization's fleet, namespace, and permission guidelines.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.invalid/platform/orders-api-deployment.git
    targetRevision: main
    path: overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: staging
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=false
~~~

`git.example.invalid` is an illustrative address, not a real repository. `namespace: argocd` assumes Argo CD is installed in that namespace; in the ACK One console/hosted Argo CD, workflows and where Applications are managed may differ. `selfHeal: true` allows Argo CD to revert out-of-band changes back to the desired state in Git. `prune: false` avoids automatically deleting resources removed from Git; changing `prune` requires considering stateful resources and approval policies.

For production, you can use **manual sync** or automated sync protected by Pull Request policies and appropriate conditions; do not enable automatic prune/auto-sync by default for resources holding data. Syncing is not business testing, so external smoke tests and SLO gates remain necessary.

### 8.3. Kustomize for Exact Image Digest Promotion

Example structure:

~~~text
orders-api-deployment/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
    staging/
      kustomization.yaml
    production/
      kustomization.yaml
~~~

An illustrative overlay for `staging`:

~~~yaml
# overlays/staging/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: staging

resources:
  - ../../base

images:
  - name: registry.cn-hangzhou.aliyuncs.com/example/orders-api
    digest: sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST

replicas:
  - name: orders-api
    count: 3
~~~

Note that `digest` must be a real SHA-256 string from ACR; the placeholder is intentionally invalid to prevent accidental execution on copy-paste. When a candidate build succeeds, CI creates a PR changing only the digest (and related release info) for staging. After testing, another PR promotes the **same digest** to production. The overlay's Git commit must be linked to the release manifest.

When using Helm instead of Kustomize, pin chart versions, values, and digests in Git. Never write plaintext secrets into values.yaml; use a protected Secret mechanism and appropriate policies.

### 8.4. Monitoring Drift and Synchronization

An application can be `Synced` yet not `Healthy`: the desired manifest was applied, but Pods are in CrashLoopBackOff. Conversely, `OutOfSync` does not necessarily mean an outage is occurring; it could be an out-of-band change or a cluster controller updating another managed field.

When Argo CD reports drift:

1. Inspect the **Diff** by resource/field; check the owner, timestamp, and whether a change ticket exists.
2. For changes with security risk, cross-check ActionTrail/Kubernetes audit events and preserve security first.
3. If the out-of-band change is valid, update the repository and review it so the desired state reflects reality.
4. If invalid, allow Argo CD to reconcile back to Git after assessing impact, especially `prune`/resource replacement.
5. Verify Synced, Healthy, SLOs, and business outcomes.

Do not enable auto-heal on resources intentionally updated on the same fields by another controller without configuring ignore differences/ownership. Two competing controllers can cause continuous updates and make investigation difficult.

## 9. Progressive Delivery, Canary, and Rollback

### 9.1. Choosing a Deployment Strategy

| Strategy | How It Deploys | Best For | Risks and Conditions |
| --- | --- | --- | --- |
| **Rolling update** | Gradually replaces Pods within the same Deployment | Backward-compatible changes, stateless workloads | Requires readiness, capacity, and graceful shutdown |
| **Blue/green** | Two production-like groups, switches traffic via ALB/Service | Need for fast cutover and rollback | Doubles resource usage, requires compatible data/schema |
| **Canary** | Sends only a fraction of requests to the new version, then increases gradually | High risk, need to measure quality per version | Needs traffic splitting/per-version metrics; replica ratio does not equal request percentage |
| **Feature flag** | Code is deployed, but features are enabled per group | Reducing business risk without changing infrastructure | Requires flag/config management and flag cleanup lifecycle |

Default ACK Kubernetes Deployment rolling updates **do not perform accurate percentage-based canary traffic splitting**. You need ALB/Ingress/service mesh or a supported rollout controller to distribute traffic at 5%, 20%, 50%. ACK One GitOps documentation includes examples coordinating releases and canaries, though actual configuration depends on the service/controller and version.

### 9.2. Release Halt Gates and Acceptance Criteria

Illustrative rules—must be calibrated to your baseline and SLOs:

| Post-Release Signal | Decision Gate |
| --- | --- |
| Pods not Ready, rollout `ProgressDeadlineExceeded` | Stop increasing traffic; check probes, image pull, capacity; roll back if caused by release |
| HTTP 5xx exceeds 2% over 5 minutes with sufficient requests | Inspect breakdown by version, consider rolling back candidate |
| p95 increases > 50% compared to baseline under similar traffic | Pause rollout, compare CPU/GC/DB/queues |
| Order flow or schema/API contract failure | Roll back immediately if critical transactions break |
| Both new and old versions fail due to shared DB/VPC/quota | Address shared root cause; rolling back the image may be futile |
| Image scan detects unacceptable vulnerability | Block promotion, prioritize patch and re-release |

If a canary receives low traffic, percentages can be noisy due to a small denominator. Combine **minimum request counts**, synthetic requests, absolute errors, impact severity, and business judgment. Critical security incidents do not need to wait for sample sizes before halting.

### 9.3. Rollback with Push-Based Kubernetes Deployment

If Flow deploys directly to ACK without a GitOps controller overwriting it:

~~~bash
# View revision history and verify the target revision.
kubectl -n production rollout history deployment/orders-api

# Revert to the previous ReplicaSet revision (only after confirming suitability).
kubectl -n production rollout undo deployment/orders-api

# Or pick a specific verified revision:
kubectl -n production rollout undo deployment/orders-api --to-revision=12

# Verify recovery:
kubectl -n production rollout status deployment/orders-api --timeout=15m
kubectl -n production get pods -l app=orders-api -o wide
~~~

`--to-revision=12` is only an example; the exact revision must be read from the live cluster. `rollout undo` restores the Pod template stored in the ReplicaSet **if history remains and the image is still pullable**, but it **does not automatically reverse** DB migrations, external Secrets/ConfigMaps outside the template, external services, or code that already mutated data.

### 9.4. Rollback with GitOps

When Argo CD manages a Deployment, **durable rollback requires restoring the desired state in Git**. Running `kubectl rollout undo` manually can be overwritten by Argo CD auto-sync/self-heal back to the current commit.

Procedure:

1. Stop the pipeline from continuing to promote the faulty digest or hold promotion.
2. Identify the known-good release: image digest, manifest commit, and corresponding config/index/schema/feature flags.
3. Revert the deployment commit or open a PR restoring `overlays/production` to the verified digest/version; review under production permissions.
4. Wait for Argo CD to sync and verify Synced/Healthy status, Deployment rollout, ALB backends, and smoke tests.
5. Compare SLOs/metrics against baseline and record the incident decision.
6. Prevent unfixed candidates from being automatically re-promoted.

Argo CD offers history/rollback UI/CLI depending on how the application is managed, but for long-term GitOps, **the source repo must reflect the recovered state**, especially when automated sync remains enabled. Do not delete old images from ACR before the rollback window closes.

### 9.5. Database and Message Contracts Must Stay Compatible

A common failure: Java v1.8 renames a column in RDS while Java v1.7 still uses the old column. Rolling back the image restores the old code, but the DB schema is no longer compatible. Apply the **expand–migrate–contract** technique:

1. Add new compatible structures so the old version continues working.
2. Deploy a version that reads both old/new structures or has a fallback; run controlled data migration.
3. Shift traffic/feature flags, verify data and message consumers.
4. Delete old structures only after the rollback window closes and all consumers have upgraded.

Similarly, event schema/queue payload changes must maintain compatibility with older workers to prevent replays from creating duplicate orders; use idempotency keys, DLQs, versioned contracts, and compensation plans when side effects occur.

## 10. Pipeline and Software Supply Chain Security

### 10.1. Separation of Privileges

Do not grant the same credential permission to push images, delete clusters, and administer databases across every CI job. Minimum separation design:

| Principal | Required Permissions | Should Not Have |
| --- | --- | --- |
| PR validation runner | Read source, download dependencies/cache, write test results | Production credentials, deploy permissions, secrets leakable by PRs |
| Main branch build runner | Read source, push to the specific ACR repository and artifact registry | Direct permission to modify production workloads |
| Staging deploy identity | Deploy in staging namespace/account, pull images | Delete production resources |
| Production promotion identity | Create config PRs or scoped update permissions | IAM/RAM administrator rights, delete databases |
| GitOps Argo CD controller | Read Git and reconcile within assigned clusters/namespaces | Unbounded cross-account permissions |
| Runtime workload identity | Pull images, read required secrets/services | Registry push permissions and deploy permissions |

**Prefer RAM roles and temporary STS credentials.** Alibaba Cloud supports `AssumeRole` and `AssumeRoleWithOIDC`; for CI providers issuing OIDC tokens, configure trust policies tightly bound to repository, branch/environment, and audience per IdP/RAM capabilities. Never store long-lived AccessKeys in repositories, easily exposed pipeline variables, or Docker build args.

### 10.2. Safe Path for Untrusted PRs

Code from forks or external PRs can execute arbitrary commands during test/build steps. Therefore:

- Run PR validation in isolated runners **without** cloud deploy credentials or access to private production networks.
- Never place secrets into build logs, test reports, image layers, caches, or artifact names; enable secret scanning and masking.
- Restrict network egress, job duration, CPU/memory, and runner filesystem permissions.
- Merge only after review/CI; production gates must trust only build artifacts from authorized commits/branches, signed/verified where supported.
- Inspect Dockerfiles and base images/dependencies; pin versions/digests, generate SBOMs, scan images, and archive results per release.
- When using ACR Enterprise Edition, verify actual edition/feature availability for scan/sign/threat blocking; **do not assume** Personal Edition includes all features.

### 10.3. Secrets and Multi-Environment Configuration

Do not embed RDS passwords, private keys, RAM AccessKeys, or chatbot tokens in Dockerfiles/Helm values/Git. Use Alibaba Cloud Key Management Service (KMS) Secrets Manager or an approved secrets management system with runtime injection. Separate secret read permissions between CI and workloads; pipelines usually only need a secret **reference**, rarely the actual value.

For Kubernetes Secrets, control encryption at rest, RBAC, namespaces, auditing, rotation, and debug permissions. Base images and image registries are not places to store secrets. Non-sensitive environment variables (feature flags, RDS endpoints, log levels) can be managed per overlay, but ensure sensitive config contents never leak into logs.

## 11. Observing Pipelines and Releases on Alibaba Cloud

### 11.1. Signals to Retain

| Layer | Data | Purpose |
| --- | --- | --- |
| CI pipeline | Commit SHA, build ID, duration, job retries, test success rate | Identify build version and quality |
| Artifact | JAR checksum, image digest, scan/SBOM/sign results | Guarantee which artifact was released |
| Deployment | Manifest commit, environment, rollout events, resource status | Root-cause failed updates/rollbacks |
| Application | HTTP 5xx, p95/p99 latency, JVM heap/GC, DB pool, business success | Confirm users are still served properly |
| Registry/runtime | ACR push/pull, image pull errors, Pod restarts, OOMKilled | Investigate image, node, and permission issues |
| Audit | RAM/ActionTrail API changes, approver, Git audit | Trace actions impacting production |
| Cost | Build minutes, ACR storage/traffic/scans, ACK/SAE/ECS resources | Understand per-release cost and optimize |

With Spring Boot, use Actuator + metrics/tracing through appropriate tools. Alibaba Cloud **ARMS** supports application monitoring/tracing; **SLS** collects logs; **CloudMonitor** provides metrics and alerting for cloud resources. When Pods are not Ready, inspect Kubernetes events, Java logs, and ALB/SLB backend health together. Never assume a release succeeded just because the pipeline console turned green.

### 11.2. Placing a Release Marker

Every deployment should have at least one marker containing `release_id`, `git_sha`, `image_digest`, `deployment_repo_commit`, `environment`, and `deployed_at`. Write the marker to release logs or an access-controlled dashboard. In the application, attach a low-cardinality `app_version` label to analyze error rates by release; never include request IDs or user IDs in metric labels.

Example of a sanitized event log:

~~~json
{
  "timestamp": "2026-11-29T06:20:00Z",
  "event": "deployment_completed",
  "service": "orders-api",
  "environment": "production",
  "release_id": "orders-api-r20261129-02",
  "git_sha": "9fd0abcf",
  "image_digest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "manifest_commit": "abc1234",
  "strategy": "rolling",
  "result": "healthy",
  "approved_by": "release-review"
}
~~~

The values above are illustrative only, not evidence of an actual release.

### 11.3. Metrics for Improving Pipelines

- **Deployment frequency:** number of production releases in a given period.
- **Lead time for changes:** from code commit to change release.
- **Change failure rate:** percentage of releases causing incidents or requiring recovery.
- **Time to restore service:** recovery time when a change causes an outage.
- **CI pass rate / flaky-test rate:** build pass rate and flaky tests requiring triage.
- **Pipeline duration:** time for build, test, scan, staging, approval, and deploy per stage.
- **Failed rollback rate:** number of rollbacks that fail to restore service availability.

Do not optimize releases/day by skipping quality gates; measure release speed alongside error rates, reliability, and user impact.

## 12. Optimizing Pipeline Performance and Cost

A pipeline running multiple times per hour can incur significant runner and registry costs. Tune based on evidence:

1. **Cache Maven dependencies** and Docker layers using keys tied to lockfiles/pom; restrict cache permissions so untrusted PRs cannot poison it.
2. Run **unit tests in parallel**, while scoping or scheduling resource-heavy integration/E2E tests; do not skip mandatory pre-production checks.
3. Build **one image** across environments, avoiding dev/staging/prod rebuilds. Use digests and proper retention.
4. Configure **test report and artifact retention** according to debugging/compliance needs; avoid retaining massive or secret-containing logs indefinitely.
5. Right-size build cluster/VPC runners; avoid spinning up large ECS/ECI instances for every job when unnecessary.
6. Optimize base images and dependencies; shrink image size for faster pulls on ACK/ECS/SAE.
7. Monitor scan/sign pricing and supported features by ACR edition; include cross-region network egress and storage.
8. Reserve **surge capacity** for rolling updates and canary/blue-green budgets. Scaling down replicas before deploying may hurt reliability even if it saves money.
9. Delete demo namespaces/environments on a TTL policy after preserving data and permissions; never delete production resources via shared cleanup jobs.

Some resources supporting ACK One GitOps, such as SLB/ECI, may incur charges independent of the number of managed applications; factor them into TCO estimates.

## 13. Common Errors and Remediation Runbook

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Maven compile/test fails | JDK/dependencies differ from local, buggy test code | Check toolchain, `pom.xml`, test reports, and dependency versions |
| Integration test timeout | Test DB/Redis not Ready, VPC unreachable | Check health, network, test data, and bounded timeouts |
| Docker build fails | Missing JAR, wrong Dockerfile COPY, base image pull failure | Check build artifacts, file paths, network, and Docker daemon |
| ACR push returns 401/403 | Service connection/RAM lacks permissions, expired credentials | Verify STS, repository, region, and push permissions |
| ACR push times out | Runner cannot reach registry VPC endpoint or network drop | Check VPC, DNS, routes, allowlists, and endpoints |
| Image scan gate fails | CVE/secret/malware/policy violation | Triage risk, fix dependencies/base image, or apply approved exception |
| ACK image pull fails | Wrong image URI/digest, missing imagePullSecret/pull permission | Verify ACR region/digest, pull policy, and runtime permissions |
| Pod CrashLoopBackOff | Startup error, missing env/secret, DB unreachable | Read logs/events; do not just raise restart thresholds |
| Rollout stuck at Pod NotReady | Bad readiness probe, insufficient resources, ALB backend delay | Check `/readyz`, capacity, readiness gates, and deployment |
| Pipeline succeeds but 5xx rises | Missing smoke/SLO gates, business logic bug | Triage by release, reduce traffic/roll back, and add tests |
| Argo CD constantly OutOfSync | Pipeline edits cluster directly, controllers fighting over fields | Establish source of truth, inspect diffs/ownership |
| GitOps rollback overwritten | Only ran `kubectl rollout undo`, Git still points to faulty image | Revert/promote Git commit back to stable release |
| RDS schema incompatible with old version | Non-backward-compatible migration | Use expand–migrate–contract, separate data recovery |
| Cost spikes after release | Surge/canary left running in parallel, higher replicas/scans/storage | Monitor budgets, clean up resources properly |

### 13.1. Post-Release Production Incident Runbook

**Scenario:** After promoting release `orders-api-r20261129-02`, HTTP 5xx increases and ALB returns numerous 502/503 errors.

1. **Halt further promotion:** Pause promotion pipelines or hold PRs/auto-sync per model; record timestamp, Git commit, image digest, and SLOs.
2. **Assess impact:** Check p95, 5xx, order failure count, ALB backend status, readiness/replicas, and per-version logs/traces; verify errors started after the release.
3. **Choose rollback layer:** If caused by image/prompt/config, revert the corresponding image/manifest; if shared DB/infrastructure failed, coordinate with dependent teams. Do not assume application rollback always fixes it.
4. **Execute via source of truth:** GitOps → revert/PR manifest and sync; push-based → roll back to verified revision; SAE/ECS → switch back to stable artifact/target group via platform mechanism.
5. **Verify recovery:** Test the user path, smoke tests, p95/5xx, DB/queues, and error budget; record results and duration.
6. **Prevent recurrence:** Flag the faulty candidate, stop auto-promotion, add regression tests, and write a post-incident review.

## 14. Lab Exercise: Java CI/CD to ACK with ACR and GitOps

**Assignment:** Build a sample pipeline for the Spring Boot `orders-api`. The goal is to build/test, create an image in ACR, deploy to ACK staging, and promote that build to production using controlled GitOps or push-based CD. Use a sandbox or walk through the pipeline design on paper if you lack deployment account permissions.

### 14.1. Environment Preparation

- A Java source repository with `pom.xml`, at least 5 unit tests, and a `/readyz` health endpoint.
- An ACR namespace/repository with managed push/pull permissions. Choose Personal/Enterprise Edition matching scan, network, and cost needs.
- An ACK cluster and `staging` namespace; the production environment can be another sandbox to avoid affecting live resources.
- Flow pipeline or equivalent CI system, with appropriately scoped service connections/STS; the PR build RAM identity must not have production access.
- If practicing GitOps: ACK One fleet/GitOps or Argo CD installed and connected to the Git repo; deployment repo with staging/production overlays.
- An SLO table and smoke test criteria, approvers, and demo environment retention duration.

### 14.2. Execution Steps

**Step 1 — Source and CI.** Commit a small change to a branch, open a PR, and run `mvn -B -ntp clean verify`. Verify unit/integration/contract tests run properly; record build time and test reports. An intentionally failing test must halt the pipeline.

**Step 2 — Artifact.** Merge the approved PR, build the JAR and container image using the reviewed Dockerfile. Record release ID, Git SHA, JAR checksum, and registry image digest; scan the image and store the report/SBOM if available. Test pulling the image from the staging environment.

**Step 3 — Staging.** Deploy the image digest to the staging namespace. Configure probes and rolling update; wait for `kubectl rollout status`, inspect Pods/ALB, health endpoint, and sample order smoke test. Record temporary costs/replicas.

**Step 4 — Promotion.** Open a PR changing the digest in `overlays/production` to **the exact digest that passed staging**. Get a review, update the release manifest, merge/sync via Argo CD, or complete Flow approval and deploy per the chosen model.

**Step 5 — Observation.** Place a release marker, monitor 5xx, p95, replica readiness, JVM/DB, and error budget during an illustrative 10–30 minute window. Save dashboards/queries/logs without sensitive data.

**Step 6 — Rollback drill.** In the sandbox, simulate an image failing readiness or business tests; execute rollback via Git commit for GitOps or Kubernetes revision for push-based CD. Verify the image digest returns to the previous version, the API works, and the pipeline does not auto-redeploy the faulty build.

**Step 7 — Cleanup.** Check namespaces/ACR images/artifact history, costs, and data retention; delete lab resources only after preserving evidence and confirming no dependencies remain.

### 14.3. Test Matrix

| ID | Test Condition | Expected Result |
| --- | --- | --- |
| T01 | PR with failing test | Pipeline red, no deployment |
| T02 | PR attempts to read production secret | Denied access/secret variables |
| T03 | Build succeeds | Produces JAR checksum, image digest, release ID |
| T04 | ACR scan fails policy | Candidate is not promoted |
| T05 | Runner cannot reach ACR private endpoint | Pipeline fails clearly at network/registry; does not report success |
| T06 | Staging Pod fails readiness | Rollout does not complete; events/logs captured |
| T07 | Staging passes smoke test | Quality record and approval gate recorded |
| T08 | Production promotion | Same digest as staging, with Git commit/approval |
| T09 | Manual direct edit to GitOps Deployment | Controller reports OutOfSync and handles per policy |
| T10 | Regression after production | 5xx/business signal detected, rolled back, recovery verified |
| T11 | Incompatible migration present | Pipeline blocks or requires separate migration/rollback plan |
| T12 | Lab cleanup | Resources stop incurring unexpected charges |

### 14.4. Acceptance Criteria

1. No production credentials in jobs triggered by untrusted PRs; RAM roles/service connections properly scoped.
2. **One build artifact** is created and promoted across staging/production via a verifiable digest.
3. Reports exist for tests, scans, build, image digest, and reviews; failing tests or quality gates block release.
4. Staging and production have probes/rollout strategies, smoke tests, and SLO gates.
5. GitOps (if selected) manages Applications/manifests in Git, distinguishing Synced from Healthy.
6. Rollback restores traffic and application behavior to the known-good build; source of truth is updated.
7. Documentation covers DB migration handling, retaining old images, and controlling runner/registry costs.
8. Every step is traceable by release ID, Git SHA, deployment commit, actor, and timestamp.

## 15. Design Mistakes to Avoid

1. **Building without running tests:** Produces images fast with zero quality assurance.
2. **Using mutable `latest` tag in production:** Cannot identify the exact bytes of what was released.
3. **Building separately per environment:** Cannot prove production uses the same artifact tested in staging.
4. **Granting deploy credentials to every PR:** Untrusted code can abuse cloud permissions.
5. **Auto-deploying to production on ACR push without gates:** Bypasses approvals, smoke/SLO checks, and scan policies.
6. **Letting CI and Argo CD edit the same Deployment:** Causes drift and mutual overwrites.
7. **Assuming rollout success means application success:** HTTP 200 health does not prove business logic works.
8. **Increasing timeouts indefinitely to mask readiness failures:** Hides root causes and slows down releases.
9. **Running breaking migrations before the rollback window closes:** Old versions cannot function if recovery is needed.
10. **Deleting old images/JARs too early:** Leaves no artifact available for rollback.
11. **Not verifying registry/VPC endpoints upfront:** Pipeline only fails at production release time.
12. **Disabling scans completely due to false positives:** Loses supply chain control; use a time-bound exception process instead.
13. **Not recording release markers:** Makes correlating changes with incidents and metrics difficult.
14. **Not budgeting surge/canary resources:** Rollouts stall due to capacity or cause unexpected bills.
15. **Treating GitOps rollback as manual `kubectl undo`:** Auto-sync may redeploy the faulty image.
16. **Not measuring pipeline quality:** Flaky tests and production incidents repeat without improvement.

## 16. Alibaba Cloud and Kubernetes Reference Documentation

Links to verify product capabilities. Always check region, edition, IAM policies, and console version before configuring:

- [Alibaba Cloud DevOps – What is Pipeline Flow](https://www.alibabacloud.com/help/en/yunxiao/user-guide/what-is-the-pipeline): Java pipelines, Docker, quality gates, and ECS/ACK/SAE targets.
- [Alibaba Cloud DevOps – Kubernetes kubectl deployment](https://www.alibabacloud.com/help/en/yunxiao/user-guide/kubernetes-kubectl-released-1): Java Flow templates, Kubernetes apply, and deployment logs.
- [Alibaba Cloud DevOps – CI/CD in VPC environments](https://www.alibabacloud.com/help/en/yunxiao/getting-started/how-to-implement-ci-cd-in-a-vpc-network-environment): runners, ACR private endpoints, and ACK API.
- [Container Registry – Product overview](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry): registry editions, security capabilities, builds, and replication.
- [Container Registry – Build repositories and images](https://www.alibabacloud.com/help/en/acr/user-guide/create-a-repository-and-build-images): source code, rules, and automated image builds.
- [Container Registry – Scan container images](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images): image CVE scanning and security blocking.
- [ACK One GitOps – Best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): source repo, ACR, multi-cluster deployment, and rollback.
- [ACK One GitOps – Get started](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops): fleet, Argo CD, Git repo, and prerequisites.
- [ACK One GitOps – Deploy and roll back applications](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops): updating images from Git and application status.
- [ACK – Zero-downtime rolling updates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments): readiness, connection draining, and rollout limits.
- [SAE – Application deployment overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview): JAR/WAR, image deployment, runtime, and CI/CD integration.
- [SAE – Deploy applications](https://www.alibabacloud.com/help/en/sae/sae-application-deployment/): image/code packages and Helm limitations.
- [RAM – Assume a role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role): STS, AssumeRole, and OIDC federation for pipelines.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, status, revision history, and progress handling.
- [Argo CD – Core concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/): Application, sync, health, and desired state.

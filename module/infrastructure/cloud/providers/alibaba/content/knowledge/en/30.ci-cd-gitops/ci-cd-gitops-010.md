# Verification Gates, Automated Rollback, and Post-Deployment Validation

In a Spring Boot system running on **Alibaba Cloud Container Service for Kubernetes (ACK)**, a release can pass unit tests and show "Deployment Available" while customers still hit HTTP 500 when placing orders, payments record duplicates, or RDS connections spike abnormally. If a pipeline simply runs `kubectl apply` and reports "Deploy success," defects can hit all users before operations notices.

This lesson belongs to the **CI/CD and GitOps** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, covering Alibaba Cloud infrastructure deployment and operations spanning RAM, VPC, ECS, OSS, RDS, ACK/containers, serverless, event integration, security, monitoring, and cost control. It focuses on three questions: **how verification (quality/security) gates block unqualified changes**, **how automated mitigation/rollback acts when a new version degrades**, and **how to validate deployment success through both technical and business observability**.

Examples use Java 17+, Spring Boot 3.x, Kubernetes Deployment/Argo Rollouts, **ACK One GitOps based on Argo CD**, **Alibaba Cloud Container Registry (ACR)**, **Application Real-Time Monitoring Service (ARMS)**, **Simple Log Service (SLS)**, and CloudMonitor. Repository/namespace/endpoint names are hypothetical, intended for learning and sandbox adaptation. Availability of ACK One, Argo Rollouts, ASM/Ingress traffic routing, ACR scanning/signing, and metric providers depends on version, Region, edition, installed components, and account permissions.

> **Crucial distinction:** Kubernetes Deployments detect `ProgressDeadlineExceeded` **but do not automatically roll back**. Argo Rollouts can automatically abort/shift traffic back to stable based on strategy and metric analysis. In GitOps, if desired state in Git still points to the faulty build, the controller may sync it right back. Therefore, "automated rollback" must explicitly define **which controller makes decisions, how Git is updated, and whether mutated data can revert**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Build a layered pipeline: **PR checks → build/test → ACR scan → staging → approval → canary/blue–green → metric analysis → post-deploy verification**.
2. Distinguish "build pass," "Pod Ready," "Kubernetes rollout complete," "Argo CD Synced/Healthy," and "service meets SLOs."
3. Design verification gates with clear goals, quantitative thresholds, owners, stop/override rules, and audit evidence.
4. Use readiness/liveness/startup probes, rolling updates, and `kubectl rollout status`, while understanding Deployment rollback limits.
5. Configure ACK One GitOps/Argo CD to govern desired state with Git commits and immutable image digests.
6. Design canary/blue–green releases with Argo Rollouts and metric-driven `AnalysisTemplate`s.
7. Select signals—**5xx rate, p95/p99 latency, request volume, business errors, saturation, queue lag, and security events**—to promote/abort, handling missing metrics and low traffic safely.
8. Structure safe rollbacks with Git as the source of truth; distinguish traffic rollback, app version rollback, config rollback, and **data migration rollback**.
9. Validate post-deployment health via synthetic tests, business invariants, traces/logs, dashboards, health checks, and observation windows.
10. Write failure-recovery runbooks, apply least-privilege RAM/Kubernetes rights, manage costs/cleanup, and rehearse recoveries.

## 2. A Reliable Pipeline Is a Decision Engine

A production pipeline must answer sequentially:

- **Allowed to build?** Code reviews, commit provenance, dependencies, secret scanning, license/compliance.
- **Eligible to deploy?** Unit/integration tests, image scans, contract/API compatibility, IaC/security checks, staging validation.
- **Safe to expose to users?** ACK capacity, readiness, runtime configs, database schemas, configs/secrets, rollback path.
- **Safe to increase traffic?** Metrics on the **new version** meet thresholds with sufficient samples, and stable is healthy.
- **Ready to declare success?** End-to-end business/SLI metrics normal across the observation window, Git desired state matches cluster, alerts clean.
- **What if it fails?** Pause traffic, abort canary or switch to stable, record revert commit, preserve evidence, and inspect data integrity.

~~~mermaid
flowchart TD
    PR["PR / Commit"] --> SOURCE["Review + code/secret/dependency checks"]
    SOURCE --> TEST["Build Java + unit/integration/contract tests"]
    TEST --> IMAGE["Push immutable image digest to ACR"]
    IMAGE --> SCAN["Scan/sign/policy checks"]
    SCAN --> STAGE["Deploy staging + smoke/E2E"]
    STAGE --> APPROVE["Risk-based approval"]
    APPROVE --> GIT["Update release Git desired state"]
    GIT --> ARGO["ACK One GitOps / Argo CD sync"]
    ARGO --> CANARY["ACK rollout + readiness + traffic canary"]
    CANARY --> METRIC{"ARMS/SLS/Prometheus + SLO gate"}
    METRIC -->|"Pass, enough samples"| PROMOTE["Increase traffic / Promote"]
    METRIC -->|"Fail"| ABORT["Abort + return traffic to Stable"]
    METRIC -->|"Unknown"| PAUSE["Pause + escalate; never auto-promote"]
    PROMOTE --> POST["Synthetic + data/business verification"]
    POST -->|"Pass"| DONE["Release accepted + audit"]
    POST -->|"Fail"| ABORT
    ABORT --> REVERT["Revert desired commit in Git + re-sync"]
    REVERT --> VERIFY["Verify stable/restore + incident report"]
~~~

**This is a target architecture, not automatic behavior obtained just by installing Argo CD.** You must implement each gate, wire metric APIs, configure decision tooling, and grant scoped commit/abort permissions. Failed gates must **fail closed** on critical production paths; never treat "missing telemetry" as success.

## 3. Concepts and Related Systems

| Component | Function | Common Misconceptions |
|---|---|---|
| CI (Continuous Integration) | Build, test, scan, produce traceable artifacts | Passing tests does not guarantee production safety alone |
| CD (Delivery/Deployment) | Deliver vetted builds across environments and apply release strategies | Does not mean blindly auto-deploying to production |
| GitOps | Git stores desired state; controller reconciles cluster | Does not decide release quality without analysis |
| ACR | Store, scan, and distribute images | Successful push does not mean the image has zero CVEs |
| ACK | Run Pods/Services/Deployments with health & resource controls | `Ready` does not prove business logic succeeds |
| ACK One GitOps | Hosted multi-cluster Argo CD per product terms | Synced does not prove request/error SLOs pass |
| Argo Rollouts | Progressive canary/blue–green delivery; aborts on analysis | Abort does not undo RDS schemas or payment side effects |
| ARMS/CloudMonitor | App/infra metrics, tracing, alerts | Alert notifications **do not auto-roll back** unless wired to an action |
| SLS | Log collection/queries/alerts aiding forensics and some SLIs | Does not replace statistically sampled release metrics |
| RAM/STS/KMS | CI/workload identities and secrets management | GitOps should never store admin Alibaba Cloud AccessKeys |

### 3.1. Difference Between Deployment and Release

- **Deployment**: pushing a new image/config to an environment so new Pods start and become ready.
- **Release**: exposing new behavior to users/tenants by controlling traffic/feature flags and business impact.
- **Promotion**: approving traffic expansion or switching active service.
- **Rollback**: returning one or more components to a prior state; specify whether rolling back **artifact, traffic, config, Git, or data**.

A new image might run for 10 minutes with its **feature flag** turned off for customers—deployed, not yet released. Conversely, toggling a feature flag alters production behavior even without creating new Pods.

## 4. Designing Multi-Layered Verification Gates

| Stage | Gate | PASS Criteria | FAIL / Missing Evidence |
|---|---|---|---|
| Pull request | Code review, SAST, formatting, secret scan | Authorized reviewers, no hardcoded secrets or critical bugs | Block merge |
| Build | Unit tests, reproducible build, SBOM | Tests pass; artifact bound to commit SHA | Block publish |
| Integration | Contract/API compatibility, Testcontainers/sandbox RDS/OSS | Critical flows and dependency errors tested | Block promotion |
| Image registry | ACR scanning, admission/signing where edition supports | No policy-violating vulnerabilities; digest verified | Block deploy |
| IaC | Terraform/ROS plan review, deny unapproved destroy/critical edits | No unplanned destructive changes | Owner/security approval |
| Staging | Migration dry-run, smoke/E2E, representative performance | Business scenarios and backward compatibility pass | Block prod |
| Pre-production | IAM/namespace/capacity/quota/budget/secrets/backups | Right account, Region, cluster, owner, rollback available | Block production sync |
| Deploy | K8s readiness, progress, zero crashes/image pull errors | Pods available within wait window | Pause/abort |
| Canary | Success/error/latency/volume/security metrics on new version | Thresholds met with sufficient samples | Abort on fail, pause on unknown |
| After promotion | Synthetic business transaction, database consistency, alert state | SLIs and business logic pass across observation window | Incident + rollback/compensation |
| Release closure | Git actual/desired revision, audit, metric baselines | Complete release receipt | Do not mark Completed |

**Relying solely on an "HTTP 200 smoke" gate misses logic bugs**: e.g., an app returns 200 while recording duplicate orders, dropping RocketMQ events, or failing async payments.

### 4.1. Hard Gates vs. Soft Signals

- **Hard gate**: mandatory test failures, leaked secrets, critical image vulnerabilities above policy, unauthorized public buckets, missing backups before destructive migrations.
- **Soft signal**: minor latency fluctuations within normal bounds, noisy error rates on tiny samples, single isolated warnings lacking sample size.
- **Human gate**: complex schema migrations, IAM/production data edits, budget overruns, poorly reversible changes.
- **Kill switch**: immediately halt promotion or disable feature flags when acute risk emerges.

Define upfront: who can override, exception durations, accepted evidence, and mandatory rollback triggers. Never turn "emergency bypass" into a routine way to disable controls.

## 5. Release SLOs/SLIs: Measuring What Matters

**SLO** is the service behavior target; **SLI** is the actual measurement. Key signals:

| SLI | Example Calculation | Caveat |
|---|---|---|
| HTTP 5xx fraction | `5xx requests / total requests` | Needs sufficient samples and canary-vs-stable comparison |
| Request success rate | `successful / total` | Not synonymous with HTTP 200; business failures can return 200 |
| Latency p95 | 95th percentile request latency on key routes | Avoid averages that hide tail latency |
| Checkout/Order success | `orders committed / valid order attempts` | May lag in async workflows |
| Payment duplicates | Count of payments sharing one idempotency key | Must roll back even if latency looks great |
| Queue lag/DLQ | Processing delay and dead-lettered messages | May require longer observation windows |
| RDS saturation | Pending pool threads, DB connections, CPU, slow queries | Often spikes before API 5xx |
| Pod health | CrashLoopBackOff, OOMKilled, restarts | Misconfigured probes keep Pods Ready despite business failure |
| Security events | Release-correlated IAM/WAF/Security Center alerts | Not always code-caused; correlate timestamps |

**Illustrative** SLO (not an ARMS default): over 5 minutes, the order endpoint has **error rate ≤ 2%**, p95 under **500 ms**, and at least **100 canary-only requests**. Having 0 errors across just 5 requests cannot prove "0% error rate, safe for all users."

### 5.1. What Makes a Metric Gate Trustworthy?

A gate requires:

1. **Exact scope:** version/canary label, cluster, namespace, HTTP route, and traffic type.
2. **Exact denominator:** actual traffic served by the canary, never diluting errors with stable traffic.
3. **Sufficient samples:** minimum request count and duration to prevent false greens.
4. **Right window:** metrics collected after real traffic shifts, allowing warmup.
5. **Consistent units:** latency in seconds vs. milliseconds, rates as fractions vs. percentages.
6. **Zero silent data loss:** missing/NaN/empty vectors or unavailable metric backends → **inconclusive or pause**, never auto-success.
7. **Balanced signals:** errors, latency, business outcomes, saturation—not merely `Pod Ready`.
8. **Baseline comparison:** compare against concurrent stable traffic or historical windows under seasonal traffic.

### 5.2. 5xx Rate and Noise

Suppose the canary receives 200 requests with 6 HTTP 5xx responses:

\[
\mathrm{error\ rate}=\frac{6}{200}=3\%
\]

At a 2% threshold, the canary must **FAIL** that window. If stable simultaneously sees 4% errors due to a shared RDS outage, an absolute-only rule aborts even though new code may not be at fault; inspect **relative difference** and global incident status. Still, never use a shared outage as an excuse to auto-promote: when dependencies break, **pausing the rollout** is safer.

### 5.3. Error Budget and Burn Rate

A service with a 99.9% availability SLO has roughly a 0.1% error budget over its measurement period. Release gates can factor in **burn rate** using paired short/long windows to filter noise. When a release lacks traffic volume, extend the canary, inject authorized synthetic requests, or require manual review—never crank up live traffic just to "get enough samples" when risk is high.

## 6. Alibaba Cloud CI/CD and GitOps Architecture

~~~mermaid
flowchart LR
    SRC["Java source repo: code/test/Dockerfile"] --> CI["CI: Maven/Gradle, test, SCA, SBOM"]
    CI --> ACR["Alibaba Cloud ACR: immutable image digest"]
    ACR --> DEV["Staging integration/smoke"]
    DEV --> GATE["Approval + signed release metadata"]
    GATE --> GIT["GitOps manifest repo: env/prod image digest"]
    GIT --> ARGO["ACK One GitOps / Argo CD"]
    ARGO --> ACK["ACK cluster: Rollout/Deployment"]
    ACK --> ARMS["ARMS/Prometheus metrics"]
    ACK --> SLS["SLS logs"]
    ARMS --> ANALYSIS["AnalysisRun / release controller"]
    SLS --> ANALYSIS
    ANALYSIS -->|"Promote/abort"| ACK
    ANALYSIS --> REC["Release receipt + Git revert if needed"]
~~~

In the **GitOps** model:

- The source repo holds Spring Boot code and tests.
- The image registry stores artifacts **built once**, pinned via `sha256` digests rather than mutable `latest` tags.
- The manifest repo/branch holds desired environment state; image updates flow through approved PRs.
- Argo CD reads Git and reconciles ACK; developers need no production kubeconfig when permissions are properly scoped.
- Argo Rollouts is a **separate controller** handling progressive delivery—not an automatic feature of every Deployment/Argo CD setup.
- ARMS/SLS/Prometheus supply telemetry; automated rollbacks require wiring **analysis decisions** to authorized controllers/pipelines.
- After rollback, **Git state must reflect the stable version** so the broken build is not redeployed.

### 6.1. Products and Prerequisites

ACK One GitOps runs managed Argo CD on a **Fleet instance**, supporting multiple clusters per product terms. 2026 documentation describes pairing **Argo Rollouts** or **Kruise Rollouts** with ACK One GitOps for canary releases. Verify controller CRDs, network/ingress/ASM traffic management, and add-on versions on your live cluster. Enabling GitOps can also provision **billable SLB/ECI resources**—do not treat it as zero-cost.

## 7. Artifacts Must Be Immutable and Traceable

### 7.1. Tags and Digests

Avoid:

~~~text
registry.example.invalid/shop/orders:latest
~~~

Prefer:

~~~text
registry.example.invalid/shop/orders@sha256:<64-hexadecimal-digest>
~~~

The example uses a placeholder; substitute the real ACR digest before applying. A release receipt should record:

- Source Git commit SHA.
- Build job ID and dependency lock/SBOM hash.
- Image repository + digest.
- Test and security scan results, plus exception approvals.
- Manifest repo commit SHA.
- Cluster/namespace/Region, rollout ID, and approver.
- Promotion/abort timestamps, SLI observations, and data migration IDs.

**Never rebuild the same tag during a rollback.** Reverting to a previously tested digest guarantees exact parity with earlier verification evidence.

### 7.2. Security Gates in ACR

Alibaba Cloud ACR Enterprise Edition supports image security scanning and, depending on edition, risky-image blocking or signing. October 2026 product docs note advanced features like **Cosign-compatible signing and threat blocking require Advanced Edition**. Always check scan/sign rules against your actual **edition and Region**; ACR Personal Edition does not include full scan policies automatically.

For production, enforce:

- Zero critical/high CVEs violating risk policy, or documented exceptions with owner/expiration.
- Zero private keys, `.env` files, or access tokens baked into image layers.
- Patched JDK/JRE base images; traceable SBOMs and dependencies.
- Image digest and signature verification where admission supports it.
- Secure image pull credentials via RAM/registry integration/kubelet mechanisms.
- Registry and network endpoints reachable by ACK during rollouts; pull failures must not trigger total outages.

## 8. Sample CI Gates for a Spring Boot Application

Assuming a Maven project with configured scanning tools; the shell snippet below **does not implement security scanning itself**—real CI steps must supply them:

~~~bash
# Run on an isolated CI runner without production credentials.
set -eu

mvn -B -ntp clean verify

# Downstream gates that real CI must integrate:
# - SAST, dependency/secret/license scans
# - SBOM and provenance verification
# - Dockerfile/image scans and ACR policies
# - API contract/integration tests against sandbox RDS/OSS
# - security/IaC/manifest validation

echo "Tests passed; release only after security gates report PASS"
~~~

For integration tests using RDS/OSS, use sandbox accounts and synthetic data; never let integration tests wipe production RDS/OSS. Build jobs must lack RAM permissions to edit security groups, delete buckets, or apply Terraform.

### 8.1. Why Isn't a Passing Gradle/Maven Build Enough?

- JPA migrations can break live RDS schemas.
- A new dependency can carry a critical vulnerability undetected by unit tests.
- Production application profiles may hold wrong secrets, regions, or endpoints.
- Pod memory limits lower than developer laptops can cause OOMs.
- Config/feature flags might accidentally turn on features lacking backend support.
- Event-driven systems can suffer duplicate message processing or backlogs after rollout.

Each risk requires a **dedicated gate**—none can be collapsed into a single `testsPassed` boolean.

## 9. Spring Boot Health Endpoints for Kubernetes

Spring Boot Actuator supports separate **liveness** and **readiness** probes. In Kubernetes, configure:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
  endpoints:
    web:
      exposure:
        include: health,info

server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

On supported versions, `add-additional-paths: true` exposes `/livez` and `/readyz` on the **main server port**, avoiding situations where a separate management port stays healthy while the business HTTP connector hangs. Never expose detailed health, env, metrics, or sensitive actuator endpoints to the public Internet.

### 9.1. Differences Among Liveness, Readiness, and Startup

| Probe | Question Answered | On Failure |
|---|---|---|
| `startupProbe` | Has the application finished initializing? | Kubelet retries up to threshold, then restarts if timed out |
| `livenessProbe` | Is the process wedged and needing a restart? | Kubelet may restart the container |
| `readinessProbe` | Is this instance ready for traffic? | Pod is removed from Service endpoints until Ready again |

Never wire RDS or external APIs mechanically into **liveness**: a brief shared RDS hiccup would restart every Pod simultaneously and trigger cascading failures. Readiness should account for recoverable dependencies, circuit breakers, and optional vs. critical paths. **Passing health probes never guarantees API business success.**

### 9.2. Sample RollingUpdate Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop-prod
  labels:
    app: order-api
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: app
          image: registry.example.invalid/shop/order-api:release-candidate
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /livez
              port: http
            failureThreshold: 30
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

**This is an illustrative manifest**: namespaces, registries/images, service accounts, security contexts, network policies, requests/limits, and secret refs must fit your environment. `image: ...:release-candidate` is a teaching placeholder; production GitOps must use immutable digests. Never copy this verbatim expecting the image to exist.

`maxUnavailable: 0` only maintains replica-count availability when capacity and probes work; **it does not promise zero downtime**—bad readiness, tight resource quotas, or faulty connection draining can still produce 5xx errors.

## 10. Native Kubernetes Status Checks and Rollback Limits

Diagnostic commands under granted permissions:

~~~bash
kubectl -n shop-prod get deployment order-api
kubectl -n shop-prod get pods -l app=order-api
kubectl -n shop-prod rollout status deployment/order-api --timeout=10m
kubectl -n shop-prod describe deployment order-api
kubectl -n shop-prod rollout history deployment/order-api
~~~

Kubernetes Deployments default `progressDeadlineSeconds` to 600s if unset. When stalled, Kubernetes sets condition `Progressing=False` with `reason=ProgressDeadlineExceeded`. **Kubernetes only reports this condition; it does not roll back automatically.** A higher-level orchestrator must inspect exit codes/conditions and act.

### 10.1. `kubectl rollout undo`

~~~bash
# Use only when authorized by operators and when no GitOps controller
# will automatically reconcile back to the faulty version.
kubectl -n shop-prod rollout undo deployment/order-api

kubectl -n shop-prod rollout status deployment/order-api --timeout=10m
~~~

This is an imperative rollback for Kubernetes Deployments—**it never rolls back databases, secrets, or Terraform**. When Argo CD auto-sync/selfHeal manages a Deployment, live changes from `kubectl rollout undo` get reconciled back to Git's desired state. Therefore, **revert the manifest commit** (or commit the previous digest) and verify Argo CD sync/health rather than relying on `kubectl rollout undo` long-term.

### 10.2. Revision History Is Not a Backup

`revisionHistoryLimit` retains ReplicaSets for manifest-template rollbacks while available, yet never guarantees old images remain in the registry, old ConfigMaps/Secrets still exist, or RDS schemas can revert. True rollback capability requires **artifact retention + config retention + data migration policy**.

## 11. ACK One GitOps and Argo CD: Git Is the Source of Truth

GitOps declares desired state in Git: a PR updates `order-api`'s image digest in the production manifest repo, and Argo CD detects drift and reconciles ACK accordingly.

Minimal **Application** example for preconfigured Argo CD/ACK One:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: order-api-prod
  namespace: argocd
spec:
  project: production
  source:
    repoURL: https://git.example.invalid/platform/manifests.git
    targetRevision: main
    path: apps/order-api/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: shop-prod
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
~~~

**Limitations:** assumed domain/manifest path; Argo CD project `production`, repo credentials, destination cluster, and namespace must exist and be authorized. `destination.server` above fits only local cluster targets; multi-cluster ACK One Fleets require the **registered destination cluster** server/name. Never assume a sample Application manifest points to the right production cluster.

### 11.1. Flags Prone to Unintended Side Effects

- `automated.enabled: true`: Argo CD automatically syncs desired state when conditions allow.
- `selfHeal: true`: direct cluster edits get overwritten back to Git.
- `prune: true`: deletes Argo CD-managed objects removed from Git; handle carefully with stateful/PVC resources and shared services.
- `targetRevision: main`: tracks the branch continuously; rollbacks must update the **desired commit** or pin an approved commit/revision.
- Argo CD **does not infinitely re-attempt auto-sync** on identical failed commits/parameters; failed syncs follow specific retry semantics. Inspect live status directly.

**Important:** Argo CD docs state **Argo CD's rollback command cannot run when automated sync is enabled**. The durable path is **Git revert or a PR restoring the stable digest**, followed by reconciliation. In emergencies needing instant impact reduction, rollout controllers can abort traffic first, yet Git desired state must still be fixed.

### 11.2. Signals That a Release Cannot Be Closed Yet

| Argo CD Status | Meaning | Enough to Declare Success? |
|---|---|---|
| `Synced` | Live resources match desired manifests per controller | Not yet |
| `Healthy` | Resource health checks pass | Not yet |
| `OutOfSync` | Git/live diff; deployment may be incomplete | No |
| `Degraded` | One or more resources unhealthy | No |
| `Missing` | Expected resource absent | No |
| `SyncFailed` | Sync run failed | No |

Even after `Synced+Healthy`, run a **release acceptance gate** measuring SLIs and business outcomes. Once a rollback is triggered, verify **both the Git commit pointing to stable** and live cluster state returning to stable—never stop at seeing "abort succeeded."

## 12. Choosing Between Canary, Rolling, and Blue–Green

| Strategy | Execution | Pros | Risks |
|---|---|---|---|
| RollingUpdate | Swaps Pods incrementally via maxSurge/maxUnavailable | Simple, built into Deployments | Cannot control exact per-version traffic % |
| Canary | Sends small traffic share to new build, measures, expands | Limits blast radius, gathers real metrics | Needs sufficient traffic, metric labels, controller/router |
| Blue–green | Spins up two stacks, switches active Service to Green | Fast return to Blue while warm | Higher resource cost; DB schemas/side effects still shared |
| Feature flags | Toggles by tenant/cohort/user without swapping Pods | Instant behavioral rollback | Needs reliable flag system and cross-version testing |
| Shadow traffic | Mirrors live requests to Green without returning responses | Exposes bugs prior to promotion | Risk of side effects/PII leaks if shadow is not read-only |

### 12.1. Why Can a "5% Canary" Be Inaccurate?

If Argo Rollouts sets `setWeight: 5` **without a traffic router integration** (Istio/ALB/NGINX/SMI as supported), it approximates split via **canary Pod count**, failing to guarantee 5% of requests. Load balancing, sticky sessions, and HPA skew ratios. For 5% **real requests**, integrate a weighted router and check per-version metrics.

### 12.2. User Segmentation and State

A canary request can still write to the **same RDS/OSS/RocketMQ** as stable. If new code writes incompatible schemas or messages, even 5% traffic can corrupt **100% of shared data**. Progressive delivery shrinks traffic blast radius, **not shared data blast radius**.

## 13. Argo Rollouts: Stepwise Canary Strategy

ACK One GitOps docs cover integrating **Argo Rollouts** for Git-driven canary releases with manual or metric-based promotion. Install the Argo Rollouts controller/CRDs, select a traffic routing integration, and configure permissions first.

A **structural Rollout snippet**, insufficient to apply standalone:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: order-api
  namespace: shop-prod
spec:
  replicas: 6
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/shop/order-api:release-candidate
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
  strategy:
    canary:
      # Without a compatible trafficRouting config, setWeight may
      # adjust only replica ratios rather than exact request percentages.
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: order-api-release-gate
        - setWeight: 25
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: order-api-release-gate
        - setWeight: 100
~~~

This illustrates canary step logic; production also requires **Services, traffic router/plugins, labels/metric collection, resource limits, startup/liveness probes, termination handling, sufficient replica capacity, DNS, GitOps ownership**, and a valid `AnalysisTemplate`. AnalysisTemplates can be namespace-scoped or cluster-scoped (`ClusterAnalysisTemplate`) per exact reference/version.

### 13.1. Status Meanings

- **Healthy/Progressing/Paused** differ from Deployments; inspect via `kubectl argo rollouts get rollout` when the plugin is installed.
- **Promote** advances to the next step; never promote with insufficient metric samples or missing approvals.
- **Abort** halts progression and returns traffic to stable per strategy and routing integration. Verify real traffic afterward.
- **Failed AnalysisRun** triggers automatic Rollout abort based on `failureLimit`/conditions.
- **Inconclusive/metric errors** must follow policy: typically pause/escalate or conservatively abort—never treat as success.
- **Not every abort reverts Git**: update Git's desired image/version back to stable so controllers do not retry the faulty release.

### 13.2. Observation Tools

~~~bash
# Only when the Argo Rollouts kubectl plugin is installed.
kubectl argo rollouts get rollout order-api -n shop-prod
kubectl argo rollouts get rollout order-api -n shop-prod --watch

# Inspect independent metrics/analysis runs:
kubectl -n shop-prod get analysisruns
kubectl -n shop-prod describe rollout order-api
~~~

Never run `kubectl rollout undo deployment/order-api` on an **Argo Rollouts CRD**: they are separate resources and controller logics.

## 14. AnalysisTemplate: Post-Traffic Measurement Gate

**AnalysisTemplate** defines metrics, interval/count, successCondition/failureCondition/failureLimit, and providers. The example below assumes a Prometheus-compatible endpoint exposes per-version Spring/mesh metrics:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: order-api-release-gate
  namespace: shop-prod
spec:
  metrics:
    - name: canary-error-fraction
      interval: 60s
      count: 3
      failureLimit: 0
      # Passes only when result is a single number <= 2%.
      successCondition: "len(result) == 1 && !isNaN(result[0]) && result[0] <= 0.02"
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc.cluster.local:9090
          query: |
            (
              sum(rate(http_server_requests_seconds_count{
                job="order-api-canary",status=~"5.."
              }[5m])) or vector(0)
            )
            /
            sum(rate(http_server_requests_seconds_count{
              job="order-api-canary"
            }[5m]))
    - name: canary-minimum-requests
      interval: 60s
      count: 3
      failureLimit: 0
      successCondition: "len(result) == 1 && result[0] >= 100"
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc.cluster.local:9090
          query: |
            sum(increase(http_server_requests_seconds_count{
              job="order-api-canary"
            }[5m]))
~~~

**This template requires adaptation and testing against your live controller and metric backend—it is not a verified production policy.** Watch out for:

- Prometheus/Micrometer may use labels like `job`, `status`, `uri`, `application`, etc.; **verify exact metric names on `/actuator/prometheus` and the Prometheus UI** first.
- `or vector(0)` in the numerator treats **absent 5xx series** as 0 errors when the denominator has real requests. If the denominator is empty or 0, the result becomes empty/NaN; `len(result) == 1 && !isNaN(...)` plus the 100-request minimum gate prevent false greens.
- Metrics must be **canary-only**, never pooled with stable. If route metrics lack canary labels, do not use this rule.
- Handle empty vectors/NaN/Inf as **fail-closed or Inconclusive** so zero denominators never pass. `successCondition` expression syntax depends on Argo Rollouts' **expr version**; verify your version and test an empty-data query.
- `failureLimit: 0` fails the analysis immediately if `successCondition` is false on a measurement classified as Failed. To **pause on low traffic**, build custom controller/analysis policies distinguishing `Failed` from `Inconclusive/Error`; the strict sample above may abort below 100 requests instead of waiting—a conservative choice requiring review.
- Some Prometheus setups do not expose `http_server_requests_seconds_count` with these exact legacy names; configure Spring Boot 3 + Micrometer metrics accordingly.
- `count: 3` and `interval: 60s` make sense only with enough warmup; they do not guarantee three statistically independent samples.
- Sample internal Prometheus addresses must match DNS/permissions. Never expose Prometheus publicly or commit API tokens in plaintext Git.
- The 2% error cap is **illustrative**, not a mandatory Alibaba Cloud SLO.

### 14.1. Distinguishing Analysis Outcomes

| Status | Interpretation | Recommended Safe Action |
|---|---|---|
| `Successful`, sufficient samples | Metrics meet policy | Promote stepwise, keep monitoring |
| `Failed` | Threshold breached / feature broken | Abort, protect stable traffic |
| `Error` | Metric provider unreachable or query error | Pause/bounded retry or conservative abort per policy |
| `Inconclusive` | Query returned data yet insufficient to decide | Human or policy-driven automation decision needed |
| `Running` | Window/measurements still in progress | Never assume release completion prematurely |

Per Argo Rollouts docs, an analysis becomes `Inconclusive` when neither success nor failure conditions match or measurements remain incomplete; with custom `failureLimit`/`consecutiveSuccessLimit`, avoid collapsing every "non-green" into "red" without investigation paths. Automation must enforce an **overall timeout** so broken metric sources cannot hang releases forever.

## 15. Blue–Green: Pre- and Post-Traffic-Cutover Verification

**Argo Rollouts blueGreen** creates a **preview** and an **active Service**. When Green is ready, `prePromotionAnalysis` can run before shifting active traffic, and `postPromotionAnalysis` runs afterward.

~~~yaml
# Rollout strategy snippet; requires complete Rollout, Services, and controller.
strategy:
  blueGreen:
    activeService: order-api-active
    previewService: order-api-preview
    autoPromotionEnabled: false
    scaleDownDelaySeconds: 600
    prePromotionAnalysis:
      templates:
        - templateName: order-api-smoke-check
    postPromotionAnalysis:
      templates:
        - templateName: order-api-release-gate
~~~

Operational notes:

1. **Preview Green** allows smoke-testing over a dedicated endpoint without impacting live customers.
2. `autoPromotionEnabled: false` inserts a manual approval gate before switching active traffic.
3. Failed `postPromotionAnalysis` can trigger controller abort, switching the active Service back to the stable ReplicaSet (per config).
4. `scaleDownDelaySeconds` retains the old ReplicaSet temporarily; it is not a database backup.
5. If a database migration already dropped columns, switching the Service back **cannot rescue the data**.
6. Update Git's desired image back to stable after rollback whenever GitOps auto-sync remains active.

For strict zero-downtime requirements, verify **in-flight connections, ALB/Ingress connection draining, DNS/caches, sessions, and background consumers**. Blue–green only swaps Service targets and does not handle business side effects automatically.

## 16. Alibaba Cloud Monitoring: ARMS, SLS, and CloudMonitor

### 16.1. ARMS Application Monitoring

**ARMS Application Monitoring** collects latency, request success, downstream dependencies, and traces for Java apps on ACK/ECS when instrumented. 2026 Alibaba Cloud docs allow alert rules with **static/dynamic thresholds**, notification policies, and app/metric filters.

A P1 alert in ARMS **does not automatically invoke a rollback controller**. To wire it as a release gate:

- Export or query metrics from a source supported by Argo Rollouts/automation (Prometheus-compatible where available).
- Or build a **release decision service** reading ARMS/CloudMonitor alerts via authenticated/scoped APIs.
- Define thresholds, windows, canary/stable scopes, and valid measurement criteria.
- Bind decisions to rollout ID/Git commit so stale alerts never abort a new release.
- Log audits and grant the controller minimal canary-control privileges.

### 16.2. SLS Structured Logs

JSON Java logs should include `service`, `environment`, `version`, `requestId`, `traceId`, `event`, and `errorCode`—never raw Authorization headers, database passwords, or customer PII. Use SLS to:

- Search errors by `releaseVersion`/`pod`/`traceId`.
- Spot business errors like `payment_duplicate` or `order_persist_failed`.
- Verify events resumed properly after rollback.
- Build accurate incident/triage timelines.

If SLS ingestion lags, never let a zero-error query become a false green. Gates must verify **data freshness and ingest lag**.

### 16.3. CloudMonitor, ACK, and Dependency Health

- ACK Pods: desired/ready, OOMKilled, RestartCount, pending/scheduling errors.
- ECS/ACK nodes: CPU/memory/disk/network/quota.
- RDS: connection count, CPU, slow queries, storage, replication lag.
- OSS: 4xx/5xx requests, access denials, request latency where metrics exist.
- RocketMQ/queues: consumer lag, DLQ counts, delivery failures.
- ALB: 5xx, target health, latency, per-route health where supported.
- Security Center/WAF: image/endpoint-related security event spikes.

Correlate signals within the **exact release time window**; deteriorating infrastructure metrics may stem from a shared cause unrelated to new code. Still, **pause promotion** to avoid compounding incidents.

## 17. Automated Abort and Rollback: A Guardrailed State Machine

A controller/pipeline can follow this state machine:

~~~text
PENDING_APPROVAL
  -> DEPLOYING
  -> WARMING_UP
  -> CANARY_OBSERVING
      -> PASS  -> PROMOTING -> VERIFYING -> ACCEPTED
      -> FAIL  -> ABORTING  -> STABLE_VERIFY -> REVERT_GIT -> INCIDENT
      -> UNKNOWN -> PAUSED_REVIEW
  -> (timeout) -> ABORTING / MANUAL_INTERVENTION
~~~

Rules:

1. **Act early:** halt traffic expansion (pause) as soon as SLIs/telemetry degrade.
2. **Metric-driven abort** when evidence implicates the new version, especially for business or data-integrity failures.
3. **Ensure a single controller** owns rollout decisions; never let Jenkins pipelines and Argo Rollouts fight over promote/undo.
4. **Idempotent automation**: receiving the same alert twice must never open duplicate revert commits or trigger repeated rollouts.
5. **Use recorded stable digests**, never `latest` or "approximate" versions.
6. **Never delete stateful resources/data** just to make a UI rollback finish cleanly.
7. **Verify effectiveness**: stable serves traffic, 5xx/latency recover, Git desired state matches, and databases/queues stay consistent.
8. **If rollback does not help**, escalate to dependency/infrastructure incident response instead of looping rollback–redeploy.

### 17.1. Comparing Rollback Types

| Type | What Reverts | What Does Not Revert |
|---|---|---|
| Canary abort | Traffic weights/routes back to stable via controller | Git, RDS schemas, data |
| `kubectl rollout undo` | Deployment ReplicaSet/template (while history exists) | GitOps desired state, DB migrations |
| Git revert manifest | Desired version/config in Git | Data, rotated secrets, out-of-Git resources |
| Feature flag off | New code behavior behind flag | Writes and side effects already executed |
| Blue–green switch back | Active traffic back to Blue | Green writes, shared RDS/OSS mutations |
| Database rollback | Requires dedicated migration/restore/compensation | Risk of losing newer data without reconciliation |
| IaC rollback | Infrastructure back to prior config (where possible) | Stateful data may not restore simply |

### 17.2. Avoiding a GitOps Rollback Loop

Broken scenario:

1. Git desired image = `v2`.
2. Argo CD auto-sync deploys `v2`.
3. Metrics fail; script runs `kubectl rollout undo` → cluster temporarily returns to `v1`.
4. Argo CD `selfHeal` detects OutOfSync and **pushes `v2` back onto the cluster**.
5. The outage repeats.

Correct scenario:

1. Argo Rollouts/controller **aborts traffic** back to stable immediately per policy.
2. Release automation opens a Git revert/PR restoring the **stable image digest** using scoped permissions per change policy.
3. Argo CD syncs the approved commit, returning desired state to stable.
4. Verify live traffic/image digests, cluster state, and data.
5. Lock `v2` from re-promoting until RCA and a new fix land.

Where production requires human approval, **auto-aborting traffic can still execute immediately** while Git revert awaits approval; design response SLAs and permissions explicitly. Never give a bot write access to every branch/prod manifest just to roll back one service.

## 18. Post-Deployment Validation: When Is It Truly Successful?

After canary/blue–green promotion, run a dedicated **release acceptance gate**.

### 18.1. Four Layers of Validation

| Layer | Example Checks | Conclusion |
|---|---|---|
| **Deployment state** | Argo CD Synced/Healthy, Pods Ready, rollout complete | Infrastructure received the expected revision |
| **Technical telemetry** | 5xx, p95/p99, CPU/memory, RDS pool pending, error logs | Service handles requests stably |
| **Business correctness** | Order creation, totals calculation, payment idempotency, OSS invoice upload, queue publish/consume | Real functionality works accurately |
| **Operational readiness** | Alerts, dashboards, log/trace correlation, backups, owner, cost drift | Operable and ready for incident response |

### 18.2. Synthetic Tests Must Be Safe

For an order API:

1. Use **test tenants/accounts** and isolated idempotency keys—never create real monetary transactions.
2. Checking `GET /health` is only the baseline layer.
3. Run `POST /orders` against sandbox/test-marked data, verifying RDS rows, OSS objects, and queue events.
4. Resend the same idempotency key and confirm **no duplicate payment/order is created**.
5. Test user/tenant authorization, not just HTTP 200.
6. Enforce cleanup/TTLs on test data and tag traces so business dashboards aren't skewed.
7. Never run destructive SQL or real refunds in synthetic probes.

Never let a failing pipeline synthetic test automatically roll back production **when the test harness itself broke independently** without distinguishing test faults from app faults. Combine real traffic metrics, synthetic probes, and test-runner health.

### 18.3. Observation Window

Suppose a canary runs 5 min at 5% + 10 min at 25% + 30 min at full traffic. Timings are illustrative: some queue/backoffice bugs surface only over hours or days; size acceptance windows to match **business process latency**. Even "accepted" releases need **post-release monitoring**; delayed corruption may require disabling features and restoring/compensating rather than simply undoing an image.

## 19. Handling Database and Data Changes During Rollback

This is automated rollout's sharpest limit. A Java release altering RDS schemas, Redis/Tair keys/values, OSS object formats, or event schemas can prevent the stable build from reading data after a rollback.

### 19.1. Expand–Migrate–Contract

Safer sequence:

1. **Expand:** add columns/tables/indexes or message fields backward-compatibly so old code keeps working.
2. **Migrate/backfill:** migrate data with checkpoints, throttled RDS load, backups/PITR, and restore drills.
3. **Deploy:** new Java code reads both old/new or dual-writes during transition.
4. **Validate:** verify row counts, checksums/business invariants, slow queries, and queue lag.
5. **Contract:** remove legacy columns/formats **several releases later** once zero clients/stable versions remain.
6. **Rollback plan:** if `v2` fails, `v1` still reads the current schema without losing recent writes.

Never bundle `DROP COLUMN` into the same release as a 5% canary assuming traffic abort will undo DDL. High-risk data steps need owner/DBA approval.

### 19.2. Event/Async Workflows

ACK Spring Boot consumers may process RocketMQ/Message Queue events while HTTP canary sits at 5%. Consumer replica counts do not automatically match HTTP routing weights. Ensure:

- Isolated or controlled consumer rollouts.
- Schema registries/version compatibility.
- Idempotency keys and **business-level** exactly-once design rather than relying solely on at-least-once delivery.
- DLQ/lag monitoring.
- Stopping/draining consumers before cutover/rollback when side effects exist.
- Inspecting backlogs after rollback before declaring stability.

### 19.3. RDS/OSS Backups as a Prerequisite for Irreversible Releases

When migrations require destructive edits, pre-deploy gates must verify backup ID, timestamp, restore test, RPO/RTO, and owner approval. If no rollback path exists because data already mutated, **halt in staging** rather than pinning hopes on `rollout undo`.

## 20. Access Control, Auditing, and Supply Chain Defense

### 20.1. Functional Separation of Privileges

- **CI build service:** reads source, runs tests, pushes images to permitted ACR namespaces; cannot apply to production or modify RAM.
- **GitOps controller:** reads manifests and reconciles target namespaces/clusters with least privilege; never account-wide admin.
- **Release approver:** approves production via branch protection/change workflows; needs no root kubeconfig.
- **Rollout controller:** creates/updates scoped Rollouts/AnalysisRuns/Services with restricted metric credentials.
- **Application workload:** uses business-scoped RAM/STS for OSS/RDS/other APIs; never shares CI identity.
- **Security/DBA:** approves critical security/data migrations per role.

Use RAM roles and short-lived credentials with Alibaba Cloud; manage secrets in **KMS/Secrets Manager** or approved vaults—never commit `kubeconfig`, AccessKeys, registry passwords, or JWTs to Git. In Kubernetes, enforce RBAC and namespace-scoped Secret access; an Argo CD Application should deploy only resources permitted by AppProject policies.

### 20.2. Protecting the Pipeline Itself

- Protected branches/tags, CODEOWNERS/required reviews, artifact provenance, dependency pinning.
- Pinned image digests and scan policies; never deploy `latest`.
- Restrict webhooks from CI into release automation; verify signatures and repo origin.
- Never run untrusted fork PRs with production secrets.
- Never auto-prune PVCs/PVs, OSS, or RDS alongside app deployments without explicit data lifecycles.
- Review GitOps manifests and enforce policy-as-code; audit Argo CD admin actions.
- Save release receipts, Git commit IDs, actors, decisions, metrics/windows, abort reasons, data checks, and rollback outcomes.

### 20.3. Risks of Over-Privileged Automation

A bot allowed to mutate GitOps manifests across many services could trigger a cluster-wide rolling outage. An unauthenticated "alert fired" webhook can be abused to force continuous rollbacks. Require AuthN/AuthZ, signature checks, rate limits, idempotency, per-app scoping, and circuit breakers.

## 21. When Is Rollback Truly Automated?

There are at least four levels:

| Level | Example | Automated? |
|---|---|---|
| **Alerting** | ARMS sends DingTalk message on high 5xx | **No**; notification only |
| **Halt progression** | Pipeline stops advancing canary from 5% to 25% | Yes, if gate is wired to controller |
| **Abort and return traffic to stable** | Argo Rollouts AnalysisRun fails; controller reverts routing/selector | Yes, per strategy/config |
| **Revert Git desired state and verify business** | Automation creates revert commit + Argo CD sync + smoke/data checks | Only if explicit orchestration/approvals are built |

A setup with only a Deployment + ARMS Alert Rules **cannot claim automated rollback**. Kubernetes docs state `ProgressDeadlineExceeded` **is purely a status condition**; actual rollback requires controller/pipeline action.

### 21.1. Rules for Automated Decisions

1. Decide only from valid **metric labels, sample volumes, and windows**.
2. When Prometheus/ARMS/SLS times out, **never promote**; pause and notify owners.
3. On severe security/integrity events, prioritize abort, consider disabling feature flags, and isolate traffic.
4. If stable also fails, never push canary to 100% merely because both error rates look similar.
5. After abort, verify **actual traffic** and which version the app is running.
6. Restrict automated Git rollbacks to exact permitted paths/versions—never rewrite whole repos arbitrarily.
7. If data migrations cannot reverse, switch to manual incident/compensation plans.
8. Record who approved overrides, which thresholds failed, and why.

## 22. Failure Recovery Runbook

### 22.1. First Steps: Scope the Impact

1. Record release ID, image digest, source/manifest commits, cluster/namespace, rollout ID, and observation window.
2. Confirm which versions hold stable/canary traffic via metrics/router/ingress logs.
3. Check ARMS p95/5xx, SLS errors, RDS, ACK Pods/ALB targets, and business metrics.
4. Distinguish **new code bug**, **shared DB dependency**, **image pull/secret**, **readiness**, **mesh traffic routing**, **bad probe**, and **metric backend outage**.
5. If data corruption/side effects exist, halt destructive actions and declare a data-integrity incident.

### 22.2. Action by Failure Type

| Symptom | Appropriate Action | Confirming Evidence |
|---|---|---|
| ImagePullBackOff/CrashLoop | Halt rollout, check ACR/secrets/runtime | Events, pod logs, image digest |
| Failing readiness | Do not increase traffic; fix probes/configs | Pod endpoints/health |
| Canary 5xx spikes; stable healthy | Abort to stable, revert desired Git | Per-version error rates and routes |
| Canary p95 spikes on low samples | Pause, extend observation, or review manually | Request counts, per-route histograms |
| ARMS/Prometheus outage | Pause; telemetry gates fail closed | Metric provider errors/data freshness |
| Cluster-wide RDS failure | Do not loop "code rollbacks"; treat as dependency incident | Both stable/canary degraded, RDS metrics |
| Data corruption/payment duplicates | Stop writes/features, preserve evidence, reconcile data | DB business invariants |
| GitOps OutOfSync after manual rollback | Revert Git, re-sync, verify | Commit hash/Argo CD status |
| Rollout aborted yet traffic still hits canary | Inspect ingress/mesh router/sticky sessions/caches | Real traffic and request labels |
| Restoring stable when image was garbage-collected | Restore artifact from registry retention/DR | Digest and successful pull |

### 22.3. Preventing a Rollback Storm

If rollback automation reverts while Argo CD self-heal keeps redeploying `v2`, automation loops endlessly and extends the outage. Enforce per-application locks/leases, release IDs, cooldowns, and unique Git revert commits. Allow only one incident automation acting per service at a time. If gates keep failing post-rollback, escalate to **manual review** rather than ping-ponging Git commits.

## 23. Costs and Capacity in Progressive Delivery

| Component | Cost Driver | Control Measure |
|---|---|---|
| ACR Enterprise | Registry storage, network, edition-based image scanning/signing | Retention, scan only needed digests, budgets |
| ACK One GitOps | Fleet/SLB/ECI and associated resources | Monitor pricing and idle resources |
| ACK canary/blue–green | Stable + canary/Green Pod replicas running concurrently | Peak quotas, requests/limits, HPA capacity |
| ALB/Ingress/ASM | Listeners, gateways, routing, sidecars | Bandwidth, latency, connections |
| ARMS/Prometheus | Metrics/traces cardinality and retention | Never attach user IDs as metric labels |
| SLS | Log ingestion/storage/queries | Structured logs, retention, targeted indexes |
| Test RDS/OSS | Staging replicas, backups, data copies/restores | TTL-based sandbox cleanup |
| Release retries | Rebuilds/repulls and network traffic | Retry budgets, caches, rollback cooldowns |

If a 10% canary or blue–green phase doubles Pod counts, verify vCPU/ENI/IP quotas and RDS connection limits. A `maxSurge` rollout hitting cluster capacity limits fails with `ProgressDeadlineExceeded` even with bug-free code; separate capacity gates from app quality gates.

## 24. Lab Exercise: Safe Canary Pipeline for Spring Boot on ACK

**Context:** Java 17/Spring Boot `order-api` processing orders using RDS MySQL, OSS invoice objects, and RocketMQ async events. Deployed via ACK One GitOps with ACR images and ARMS/SLS monitoring. Use **authorized sandboxes only**, test tenants, and synthetic data.

### Part A — Prepare Source/Artifacts

1. Build a stable `v1` and a feature-flagged `v2` without destructive migrations.
2. Add unit/integration tests verifying order JSON/idempotency contracts and negative authorization checks.
3. Build images, push to sandbox ACR, record **digests for v1 and v2**, and run vulnerability scans if supported by edition.
4. Create a manifest repo with dev and prod-sandbox namespaces; commit zero AccessKeys/kubeconfigs.
5. Configure simulated branch protection/approvals, release metadata, and the `v1` rollback digest.

### Part B — Probes and Rollout

1. Enable Spring Boot Actuator readiness/liveness per version on `/livez`/`/readyz` over the main port.
2. Run stable with ≥2 replicas and proper requests/limits.
3. Install/verify the Argo Rollouts controller, AnalysisTemplates/metric providers; configure canary steps 5%–25%–100% (or replica approximations if no traffic router is present).
4. Wire ARMS/Prometheus metric labels separating stable/canary; verify real canary requests appear.
5. Configure success fraction/latency metric gates, minimum sample volumes, and missing-data rules.
6. Let Argo CD sync `v2`'s Git commit and monitor Rollout/AnalysisRuns.

### Part C — Fail/Pass Drills

1. Send **authorized synthetic test requests** to the canary using idempotency keys and fake orders.
2. Confirm separate stable/canary metrics; inject a simulated bug or latency in `v2` inside the sandbox.
3. Confirm the gate blocks promotion or aborts once thresholds breach.
4. Confirm traffic genuinely returns to stable; only then revert Git `v2→v1`.
5. Confirm Argo CD reaches `Synced+Healthy` **on v1** without auto-reapplying `v2`.
6. Temporarily shut down the metric backend in the sandbox; confirm the system **never auto-promotes on missing data**.
7. Run the positive stable `v2` case with sufficient traffic and passing smoke tests, then promote.

### Part D — Verify and Clean Up

1. Check RDS row counts/idempotency, OSS invoice objects, queue lag/DLQs, traces, and logs.
2. Compare before/after p95/5xx on the same routes/windows for canary vs. stable.
3. Record release ID, source/manifest SHAs, image digests, decision/approver, and evidence.
4. Test a backward-compatible schema migration, confirming stable still reads properly.
5. Estimate ACR, ACK One, ARMS/SLS, overlapping Pod, and backup costs.
6. Delete **only** sandbox resources upon completion—never touch production RDS/OSS or shared controllers.

**Pass criteria:** zero mutable production images; failing gates block deploy/promote; failed releases get zero `v2` traffic; Git desired state reverted; no duplicate or lost data; complete measurements and audit trails.

## 25. Acceptance Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| G01 | PR missing required review | Blocked from merging to release branch |
| G02 | Secret in source/image | Secret scan/security gate fails |
| G03 | Critical CVE violates policy | Image blocked from promotion |
| G04 | Unit/integration test fails | Production manifest not published |
| G05 | Manifest makes destructive OSS/RDS edit | Owner/data gate blocks |
| G06 | Image uses `latest` instead of pinned digest | Gate policy rejects or requires normalization |
| G07 | Spring readiness fails | Pod excluded from Service endpoints |
| G08 | Liveness checks RDS and RDS times out | Catches restart-storm anti-pattern |
| G09 | Deployment exceeds progressDeadline | Kubernetes reports failure **but does not auto-roll back** |
| G10 | Canary 5xx rate > 2% with enough samples | Analysis fails → controller aborts |
| G11 | Canary has only 5 error-free requests | Does not auto-promote due to insufficient samples |
| G12 | Missing/NaN Prometheus result | Pauses/aborts per policy; zero false greens |
| G13 | Canary metrics pooled with stable | Test fails / query rejected |
| G14 | Both stable and canary fail due to RDS | Pause rollout, investigate dependency |
| G15 | Failed AnalysisRun | Argo Rollouts aborts per implemented strategy |
| G16 | Rollout aborted while Git still holds v2 | Automation must revert Git / prevent re-syncing v2 |
| G17 | Argo CD auto-sync + kubectl undo | Demonstrates live state gets reconciled back to Git |
| G18 | Blue–green preview smoke fails | Green not promoted |
| G19 | High post-promotion 5xx | Aborts/switches to stable per strategy; incident audited |
| G20 | Image unpullable from registry | Rollout stalls; check ACR/IAM/network |
| G21 | RDS migration has DROP COLUMN | Data gate fails if stable incompatible/no plan |
| G22 | RocketMQ DLQ rises despite HTTP 200 | Business gate fails or triggers manual investigation |
| G23 | Repeated payment idempotency key | Does not create two transactions |
| G24 | HTTP 200 yet wrong DB row | Business acceptance fails |
| G25 | Feature flag turned off post-release | New behavior stops; prior data side effects still reconciled |
| G26 | Stale alert from prior release | Never aborts new release erroneously |
| G27 | Rollback automation receives duplicate event | Idempotency prevents duplicate revert commits |
| G28 | Untrusted fork PR on source repo | Denied access to production secrets |
| G29 | Rollback to v1 whose image was garbage-collected | Release readiness gate detects missing artifact |
| G30 | Blue–green doubling Pods exceeds vCPU/ENI quota | Pre-deploy capacity gate fails |
| G31 | Synthetic probe sends live transaction | Policy blocks; uses test tenant/data only |
| G32 | Release passes yet SLS ingestion lags | Never assume 0 errors; check freshness |
| G33 | Git desired state matches yet business logic fails | Release status FAILS despite Argo CD Healthy |
| G34 | Sandbox cleanup | Removes only test IDs/namespaces/resources |

## 26. Production-Ready Checklist

- [ ] Release owner and change ticket assigned; environment/account/Region/cluster confirmed.
- [ ] Code review + CI tests + security/secret/dependency scans mandatory.
- [ ] ACR images pinned by digest; edition-matched scan/sign policies and rollback-ready artifact retention.
- [ ] IaC/manifest security gates block unapproved destructive or public-exposure edits.
- [ ] Least-privilege RAM/STS/Kubernetes RBAC used; zero static admin credentials in Git.
- [ ] Staging runs integration/E2E, contract/backward-compatibility, and database rehearsal tests.
- [ ] Spring Boot liveness/readiness/startup probes accurate; graceful shutdown/connection draining enabled.
- [ ] ACK/Argo Rollouts controller and traffic router genuinely supported; 5% traffic measured by **requests** or explicitly noted as replica ratio.
- [ ] Quality metrics split by version/route with minimum sample volume/window and missing-data policies.
- [ ] SLO gates cover errors, latency, business outcomes, and dependency health.
- [ ] Argo CD Git source of truth clear; imperative rollbacks never left to self-heal reversals.
- [ ] Zero auto-promotion when ARMS/Prometheus/SLS lacks data or errors out.
- [ ] Aborts rehearsed in sandbox verifying real traffic returns to stable rather than trusting controller flags alone.
- [ ] Blue–green/canary has compute, ENI/IP, DB connection, and cost headroom.
- [ ] RDS/OSS/RocketMQ schemas/formats maintain backward compatibility; destructive migrations have separate backups/approvals.
- [ ] Release acceptance gates exist beyond Pod health and GitOps sync.
- [ ] Synthetic tests create zero real side effects and include cleanup/audits.
- [ ] Rollback bots have narrow scope, idempotency, locking, time windows, and escalation paths.
- [ ] Post-promotion observation window, alerts/owners/tracing logs, and incident runbooks exist.
- [ ] Release receipts archive commits/digests/metrics/decisions/data checks with defined retention.
- [ ] Lab sandboxes/test resources cleaned up post-drill without touching production.

## 27. Self-Check Questions

1. Why don't passing CI tests prove a new version will meet production SLOs?
2. Is a successful `kubectl rollout status` enough to close out a release?
3. Does a Deployment's `progressDeadlineSeconds` automatically roll back?
4. How does Argo CD `Synced` differ from Argo CD `Healthy` and business acceptance?
5. Why is an image digest safer than a `latest` tag for rollbacks?
6. Why doesn't a P1 ARMS alert automatically roll back the application?
7. What distinguishes canary traffic routing from replica ratios?
8. Why must canary metrics be measured separately rather than pooling stable + canary?
9. When metrics are unavailable, should pipelines pass, pause, or fail?
10. How does a minimum request count reduce false greens?
11. How do `failureLimit` and `count` in an AnalysisTemplate affect decisions?
12. What can Argo CD auto-sync do when an operator runs `kubectl rollout undo`?
13. Why must a Git revert be paired with checking live traffic after an abort?
14. Does blue–green automatically revert database schemas?
15. Which rollback risk does the expand–migrate–contract pattern solve?
16. Can duplicate payments occur even when a canary receives only 5% of HTTP traffic?
17. How do Spring Boot readiness and liveness differ in purpose?
18. Why can putting an RDS check inside liveness trigger a restart storm?
19. Why isn't checking HTTP 200 on `/health` enough to confirm business correctness?
20. In ACK, does `maxUnavailable = 0` guarantee zero downtime?
21. Why must metric backend outages be distinguished from application bugs?
22. How can you tell a shared dependency outage apart from a new-version regression?
23. Which IDs/hashes must release automation store to guarantee accurate rollbacks?
24. What breaks during rollback if the stable image was purged from ACR?
25. Which new cost drivers arise when deploying blue–green on ACK One?
26. Why should automation with Git write access be restricted to a single service/environment?
27. When is a manual override needed even if canary metrics pass?
28. After rollback, which signals prove the system is genuinely stable?

## 28. References

The sources below are official/upstream project docs checked against current feature availability. Regions, editions, API/CRD versions, pricing, and menu names change; verify against your live environment before deploying.

**Alibaba Cloud ACK One GitOps and progressive release:**

- [ACK One — GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — hosted Argo CD, Fleet, Git source of truth.
- [ACK One — Get started with GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops) — setup, Regions, prerequisites, and SLB/ECI billing.
- [ACK One — Deploy applications using GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops) — creating/updating/rolling back applications.
- [ACK One — Argo Rollouts canary](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/using-argo-rollouts-to-implement-canary-release-based-on-ack) — canary GitOps, manual/metric-based promotion.
- [ACK One — Kruise Rollouts canary](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/using-kruise-rollout-to-implement-canary-release-based-on-ack-one-gitops) — alternative progressive delivery option.
- [ACK One — GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — CI image build → ACR → promotion/rollback.

**Container registry, security, and observability:**

- [Alibaba Cloud ACR — Container image security scanning](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images) — image scanning and blocking policies.
- [Alibaba Cloud ACR — Editions and security capabilities](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry) — Enterprise, Advanced edition, signing, and vulnerability blocking.
- [ARMS — Alert rules](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/create-and-manage-alert-rules-in-application-monitoring-new/) — static/dynamic thresholds.
- [ARMS — Java monitoring on ACK](https://www.alibabacloud.com/help/en/arms/application-monitoring/getting-started/monitoring-java-applications-in-an-ack-cluster) — JVM/Java application metrics and alerts.
- [ARMS — Notification policies](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-and-manage-notification-policies) — alert routing, silencing, and escalation.
- [Alibaba Cloud SLS documentation](https://www.alibabacloud.com/help/en/sls/) — structured log collection, queries, alerts, and retention.
- [Alibaba Cloud CloudMonitor documentation](https://www.alibabacloud.com/help/en/cms/) — infrastructure metrics, ACK/RDS, and alerting.

**Kubernetes, Argo CD/Argo Rollouts, Spring Boot:**

- [Kubernetes — Deployment concepts](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — RollingUpdate, progress deadline, no auto-rollback.
- [Kubernetes — Update a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/) — rollout status/history/undo.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) — auto-sync, self-heal, rollback restrictions, and pruning.
- [Argo Rollouts — Analysis Overview](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/) — metric success/failure/inconclusive, canary & blue–green analysis.
- [Argo Rollouts — Prometheus metric provider](https://argo-rollouts.readthedocs.io/en/stable/analysis/prometheus/) — query schema and AnalysisTemplate.
- [Argo Rollouts — BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/) — active/preview, pre/post-promotion analysis, and abort.
- [Spring Boot — Actuator health/Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — readiness/liveness/additional paths and avoiding cascade restarts.

**Key takeaway:** a safe CI/CD workflow must **block low-quality changes before deployment**, **expand traffic only on sufficient, accurately scoped observational data**, **abort via the right controller when a release fails**, **restore Git desired state to stable**, and **verify both technical and business health after promotion or rollback**. No single `kubectl rollout undo`, ARMS alert, or "Healthy" status alone proves all those requirements are satisfied.

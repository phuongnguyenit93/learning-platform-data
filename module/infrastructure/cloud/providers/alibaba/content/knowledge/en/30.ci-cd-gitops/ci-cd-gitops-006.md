# Deploying Applications to ECS, ACK, or SAE from a Pipeline

## 1. Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy and operate applications on Alibaba Cloud spanning accounts and RAM access control, VPC networking, ECS, OSS, databases, containers, serverless, monitoring, and security. This lesson belongs to the **CI/CD and GitOps** chapter and focuses on delivering **a tested application version** from a source repository onto one of three compute runtimes: **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)**, or **Serverless App Engine (SAE)**.

After completing this lesson, learners will be able to:

1. Distinguish **CI, CD, release, deployment**, and **GitOps** steps, and identify where artifacts, image registries, configurations, and secrets belong in a pipeline.
2. Design a build/test/scan/package/publish/deploy/verify pipeline for a Java Spring Boot application running on Alibaba Cloud.
3. Deploy a **JAR to ECS** using Alibaba Cloud DevOps Flow **VM Deploy** or ECS Cloud Assistant when appropriate, complete with startup, health checks, and rollback.
4. Deploy a **container image to ACK** using Flow **Kubernetes apply** or the **ACK One GitOps** model with Argo CD.
5. Deploy an **image/JAR to SAE** via **Kubectl SAE Publish**, the SAE Jenkins plugin, or a supported tool.
6. Manage RAM permissions, cluster RBAC, ACR authentication, dev/staging/prod separation, production approvals, rollout monitoring, and version recovery.
7. Diagnose common failures such as wrong targets, unreachable registries, failing readiness checks, non-starting artifacts, or deployments reporting success while the service fails.

## 2. The Big Picture: From Commit to Running Version

**CI (Continuous Integration)** validates every source change: checking out the commit, building, running tests, and performing quality checks. **CD (Continuous Delivery/Deployment)** makes artifacts eligible for delivery to target environments; delivery may require manual approval before production, whereas continuous deployment pushes automatically when gates allow.

**Deployment** changes the running version on infrastructure. **Release** is the decision to expose a feature/version to users; these two actions can be decoupled via feature flags, canaries, or traffic-shifting rules.

A reference pipeline:

~~~mermaid
flowchart LR
    G["Git commit + Pull request"] --> C["CI: check and build"]
    C --> T["Unit/Integration tests<br/>SAST/Dependency scan"]
    T --> P["Immutable artifact<br/>JAR or OCI image"]
    P --> R{"Target runtime"}
    R -->|ECS| H["Artifact repository / OSS<br/>Flow VM Deploy or Cloud Assistant"]
    R -->|ACK| K["ACR image registry<br/>Flow Kubernetes apply or Argo CD"]
    R -->|SAE| S["ACR image or JAR/OSS<br/>Flow SAE Publish / SAE plugin"]
    H --> V["Health, smoke tests,<br/>metrics and audit"]
    K --> V
    S --> V
    V --> Q{"Meets thresholds?"}
    Q -->|Yes| O["Promote or complete release"]
    Q -->|No| B["Halt traffic expansion,<br/>rollback/investigate"]
~~~

**One commit produces one artifact** is the core principle. An artifact tested in staging should be **promoted** to production rather than rebuilt from the same source with potentially different dependencies or environment variables that change the binary. Environment-specific configurations are supplied at deploy time.

| Component | Responsibility | Alibaba Cloud Example |
| --- | --- | --- |
| Source control | Stores change history and PRs | Codeup, GitHub, GitLab |
| Orchestrator | Runs pipelines by triggers, branches, and approvals | Alibaba Cloud DevOps **Flow**, Jenkins, GitLab CI |
| Build/package | Compiles, tests, produces artifacts | Maven/Gradle, Docker/BuildKit |
| Artifact repository | Stores JAR/ZIP/deployment files | Flow artifact repository, Packages, OSS |
| Image registry | Stores container images | Alibaba Cloud Container Registry (**ACR**) |
| ECS target | Runs JARs or containers on VMs | ECS + systemd/Docker, Flow VM Deploy |
| ACK target | Runs Kubernetes workloads | ACK cluster, Deployment/Service/Ingress |
| SAE target | Runs platform-managed applications | SAE app, image/JAR/WAR |
| Secrets & access | Grants permissions and sensitive configs | RAM role/STS, KMS Secrets Manager, Kubernetes Secrets per policy |
| Observability | Verifies release impact | SLS, CloudMonitor, Application Real-Time Monitoring Service (ARMS), per-platform logs |

## 3. Choosing ECS, ACK, or SAE

| Criterion | ECS | ACK | SAE |
| --- | --- | --- | --- |
| Deployment unit | JAR, service, or container on a host | Kubernetes workload/container | Application managed via SAE |
| Host/cluster operations | Team manages OS, runtime, processes | Team manages cluster, namespaces, and workloads per ACK mode | SAE manages most runtime infrastructure |
| Typical pipeline path | Flow **VM Deploy**, Cloud Assistant/API | Flow **Kubernetes apply**, **ACK One GitOps** | Flow **Kubectl SAE Publish**, SAE plugin/API |
| Artifact | JAR/ZIP, container | OCI container image | Image or JAR/WAR/ZIP per supported runtime |
| Health/rollout | Scripts, systemd, ALB/SLB; team-designed | Readiness, liveness, rollout, HPA, canary controller | SAE built-in health, rollback, and release strategies |
| Cost/operations | High host control; OS maintenance required | Most flexible for Kubernetes workloads; cluster cost/ops | Less infrastructure ops; subject to SAE constraints |
| Best suited for | Legacy systems, custom host setups | Multiple microservices, standard Kubernetes, multi-cluster | Web/microservice apps needing rapid deployment |

**Do not treat the three targets as identical syntax.** ACK provides standard Kubernetes APIs. SAE is a managed application platform; even though it can accept a subset of YAML through **kubectl-sae** in Flow, that does not make it a standard Kubernetes cluster for running arbitrary Helm charts or sharing ACK's kubeconfig. SAE documentation explicitly states it does not support direct Helm chart deployments like ACK.

In multi-service systems, all three may coexist: a batch job on ECS, APIs on ACK, and smaller services on SAE. What matters is that each service has a **clear pipeline and target identity**, with consistent build/test workflows and traceability.

## 4. Reference Pipeline Model for a Spring Boot Application

Consider an example application **orders-api** serving `/actuator/health`, built with Maven on Java 21. Minimal repository layout:

~~~text
orders-api/
├── pom.xml
├── src/main/java/...
├── src/test/java/...
├── Dockerfile
├── deploy/
│   ├── ecs/
│   │   ├── orders-api.service
│   │   └── deploy.sh
│   ├── ack/
│   │   ├── deployment.yaml
│   │   └── service.yaml
│   └── sae/
│       └── README-deployment.md
└── docs/release-runbook.md
~~~

These paths illustrate structure only; no additional files are required for this lesson.

### 4.1. Suggested Stage Sequence

| Stage | Input | Checks | Output / Gate Condition |
| --- | --- | --- | --- |
| Trigger | Signed PR/commit/tag or allowed branch | Verify branch, commit SHA, author | Pipeline run tied to exact commit |
| Build | Source at pinned commit | Maven compile/test | JAR and test reports |
| Quality/Security | Source code, dependencies, container | SAST, dependency scan, secrets scan, policy | No blocking findings per threshold |
| Package | Tested JAR | Package artifact/image, generate checksum/SBOM as supported | Immutable artifact ID/image digest |
| Publish | Gated artifact | Push to Packages/OSS/ACR in the right region | Download URL or OCI digest |
| Deploy to dev | Artifact + dev config | Target permissions, network, compatible migrations | Service passes health checks |
| Promote staging | Same artifact | Integration/E2E, data verification | Approved release candidate |
| Prod approval | Verified staging artifact | Reviewer, change ticket, rollback plan | Authorized staged deployment |
| Prod deploy | Same digest/JAR checksum | Rollout, smoke tests, metrics | Release accepted or rolled back |

**Never use the `latest` tag as version proof.** Tags can be reassigned; use commit SHAs or unique release versions and record **image digests**/artifact checksums. For production images, deploying by digest is the most traceable option when supported by the platform.

### 4.2. Building the JAR and Testing

A build step in Flow or any Maven CI runner:

~~~bash
# Run from the application repository root
mvn -B -ntp clean verify

# Sample release output: fixed packaging filename
# Assumes Maven config produces target/orders-api.jar.
test -s target/orders-api.jar
sha256sum target/orders-api.jar
~~~

This is an **illustrative script**; actual JAR names and Maven plugin steps depend on your real `pom.xml`. Do not pass `-DskipTests` in default release gates. Archive test reports and checksums alongside the pipeline run as evidence.

### 4.3. Creating a Shared Image for ACK and SAE

~~~dockerfile
# Illustrative Dockerfile: CI already built the JAR, so the container needs no Maven.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/orders-api.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

CI builds and pushes the image to ACR:

~~~bash
# These variables are injected into the runner by pipeline config.
# Example IMAGE_URI: registry.example.aliyuncs.com/team/orders-api:COMMIT_SHA
test -n "$IMAGE_URI"

docker build --pull -t "$IMAGE_URI" .
docker push "$IMAGE_URI"

# Record the digest from ACR/build output per runner capabilities.
# Never write registry credentials to logs.
~~~

In Flow, prefer the built-in **Build Image and Push to ACR (Personal/Enterprise Edition)** step with a service connection and image output variables to avoid manual Docker login management. Applications in ACK/SAE must be granted image **pull** permissions and network connectivity to the registry; CI pushing successfully does not prove runtime can pull.

### 4.4. Per-Environment Configuration and Secrets

- **Never embed** DB passwords, AccessKeys, registry tokens, or API keys into JARs, Docker images, or `application.yml` in the repo.
- Separate non-sensitive configs (ports, feature flags, domains) per environment; source secrets from managed vaults like KMS Secrets Manager, secret injection, or approved integrations.
- CI runners use least-privilege RAM roles/STS or service connections, never the root Alibaba Cloud account credentials.
- Every deployment must identify **account, region, namespace/host group, artifact ID, approver, and DB schema changes**.

## 5. Preparing Infrastructure and Permissions Before Deployment

Before building pipelines, prepare the following:

1. **Accounts and regions:** define where dev/staging/prod live; production may reside in a separate Alibaba Cloud account.
2. **VPC/vSwitch/security groups:** ECS, ACK, and SAE connect to RDS, OSS, and ACR along required flows. Never open SSH/RDP 0.0.0.0/0 just for CI convenience.
3. **Artifact storage:** Packages/OSS for JARs, ACR for images; set retention sufficient for rollbacks and monitor storage costs.
4. **Deployment targets:** ECS has JDK and service units installed; ACK has namespaces/quotas/RBAC; SAE is enabled with namespaces/VPCs/apps matching the chosen deployment method.
5. **Pipeline credentials:** connections to Git, artifact repositories, ACR, and runtime targets; scope each connection narrowly.
6. **Health probes:** `/actuator/health` reflects required dependencies without printing secrets; separate liveness from readiness to prevent restart loops during brief dependency slowdowns.
7. **Observability and rollback:** dashboards, alerts, previous release builds, failure response times, and change owners.

### 5.1. Per-Stage Permission Matrix

| Identity | Required Permissions | Should Not Have by Default |
| --- | --- | --- |
| Build runner | Read source, read dependencies, push artifacts/images to assigned repos | Modify production ECS/ACK/SAE |
| ECS deploy runner/Flow host Runner | Read artifacts, run deploy scripts on assigned host groups | Administer all ECS instances, touch unrelated systems |
| ACK deploy identity | Update Deployments/ConfigMaps/Services in target namespaces; image pull is a separate runtime right | Organization-wide cluster-admin |
| SAE deploy identity | Deploy/release specific applications in matching region/namespace per service policy | Delete arbitrary SAE applications |
| Production approver | Approve or reject promotions/deployments | Read plaintext secrets unless needed |
| Application workload identity | Read exact secrets and runtime services required | Write/delete registries, broad KMS admin |

RAM governs Alibaba Cloud API permissions, whereas **Kubernetes RBAC** controls objects inside ACK clusters. For ACK, both layers are required for cluster connection and deployment authorization. A kubeconfig with `cluster-admin` privileges should never be shared across every service's pipeline.

### 5.2. Safe Target Rules

A production pipeline executes only after validating locked conditions:

~~~text
Service:        orders-api
Git commit:     6d9f1b2...           (illustrative)
Artifact:       orders-api.jar SHA256 or image@sha256:...
Environment:    prod
Alibaba account: prod-account-alias
Region:         ap-southeast-1
Target:         ECS host-group / ACK cluster+namespace / SAE app+namespace
Release gate:   approved change request
Rollback:       artifact/digest of the immediately preceding running version
~~~

IDs shown here are placeholders. If a job expects prod yet the actual target resolves to dev or vice versa, it must **fail closed** prior to deployment.

## 6. Deploying JARs to ECS with Alibaba Cloud DevOps Flow

### 6.1. When to Use VM Deploy?

Flow provides the **Java · Test, Build, and Deploy to Alibaba Cloud ECS/Your Own Host** pipeline template. Per current documentation, use a **VM Deploy** job targeting hosts, **Host Groups**, and connected **Runners**. The runner fetches the artifact and runs scripts on the host.

Flow:

~~~mermaid
sequenceDiagram
    participant C as Commit / CI
    participant F as Alibaba Cloud DevOps Flow
    participant A as Artifact repo
    participant R as Runner on ECS
    participant E as systemd + Spring Boot
    C->>F: Trigger pipeline
    F->>F: Test / build JAR
    F->>A: Upload artifact
    F->>R: VM Deploy to host group
    R->>A: Download exact artifact version
    R->>E: Run deploy.sh with limited privileges
    E-->>R: Startup and health check
    R-->>F: Exit status + logs
    F->>F: Run smoke tests / check metrics
~~~

### 6.2. Preparing ECS

Assume a Linux host in host group `orders-dev-ecs`:

- JDK 21 preinstalled; service account `orders` has read access to release directories.
- Application managed by **systemd**, never launched via unmanaged `nohup java -jar`.
- Application port exposed only to ALB/SLB or authorized monitoring networks.
- Runner installed per Flow mechanism with working outbound connectivity to Flow/artifact repos.
- DB credentials and secrets provisioned outside artifacts via approved methods.
- For multi-host production, plan **drain traffic → partial deploy → health check → re-register → continue**.

Example service unit:

~~~ini
# /etc/systemd/system/orders-api.service — illustrative configuration
[Unit]
Description=Orders API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders-api
EnvironmentFile=-/etc/orders-api/runtime.env
ExecStart=/usr/bin/java -jar /opt/orders-api/current/orders-api.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=45
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

If `/etc/orders-api/runtime.env` contains secrets, enforce strict file ownership/permissions and distribute it from a secret vault; never package it into artifacts.

### 6.3. Rollback-Capable Release Script

Minimal **deploy.sh** executed by a restricted deploy user scoped to the application directory and restarting a single service:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

ARTIFACT_PATH="$1"  # Absolute path to JAR downloaded by VM Deploy
RELEASE_ID="$2"     # E.g., short commit SHA verified by pipeline
APP_HOME="/opt/orders-api"
RELEASE_DIR="$APP_HOME/releases/$RELEASE_ID"
CURRENT_LINK="$APP_HOME/current"

test -f "$ARTIFACT_PATH"
test -n "$RELEASE_ID"
# Prevent path traversal if release ID comes from pipeline input.
case "$RELEASE_ID" in
  *[!a-zA-Z0-9._-]*|"") echo "invalid release id" >&2; exit 2 ;;
esac

mkdir -p "$RELEASE_DIR"
install -m 0644 "$ARTIFACT_PATH" "$RELEASE_DIR/orders-api.jar"

PREVIOUS_DIR=""
if test -L "$CURRENT_LINK"; then
  PREVIOUS_DIR="$(readlink -f "$CURRENT_LINK")"
fi

ln -s "$RELEASE_DIR" "$APP_HOME/.next-link"
mv -Tf "$APP_HOME/.next-link" "$CURRENT_LINK"

if ! sudo systemctl restart orders-api; then
  echo "startup failed" >&2
  if test -n "$PREVIOUS_DIR"; then
    ln -s "$PREVIOUS_DIR" "$APP_HOME/.rollback-link"
    mv -Tf "$APP_HOME/.rollback-link" "$CURRENT_LINK"
    sudo systemctl restart orders-api || true
  fi
  exit 1
fi

HEALTHY=0
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --max-time 3 http://127.0.0.1:8080/actuator/health >/dev/null; then
    HEALTHY=1
    break
  fi
  sleep 2
done

if test "$HEALTHY" -ne 1; then
  echo "health check failed" >&2
  if test -n "$PREVIOUS_DIR"; then
    ln -s "$PREVIOUS_DIR" "$APP_HOME/.rollback-link"
    mv -Tf "$APP_HOME/.rollback-link" "$CURRENT_LINK"
    sudo systemctl restart orders-api || true
  fi
  exit 1
fi

echo "deployed release $RELEASE_ID"
~~~

**Limitations of this example:** the script must be adapted to your real users/`sudo` rules, artifact paths, and system policies; it lacks distributed locking across concurrent jobs and ALB draining/traffic switching. On a **single ECS instance**, restarting usually causes downtime. To avoid outages, run multiple instances behind a load balancer and deploy in batches with health gates.

Do not blindly roll back to an old JAR if a backward-incompatible database migration just ran. Schema changes must follow **expand → migrate → contract** or have a dedicated DB rollback plan.

### 6.4. Configuring the VM Deploy Job

In Flow:

1. Connect the repository and create a pipeline from the Java template, or add test/build and upload-artifact jobs.
2. Go to **Global Settings → Host Group Management**, create per-environment host groups, and add ECS instances via supported connection methods or install Runners.
3. Add a **VM Deploy** job selecting the exact **artifact name**, host group, download directory, and execute user.
4. Set the deployment script to invoke the artifact's `deploy.sh` with the pipeline-supplied path and release ID.
5. Configure a batched **deployment strategy**; for production, pause after the first batch or after each batch for inspection.
6. After the job finishes, run smoke tests through the user-facing path and check ALB/ARMS/SLS metrics.

Flow supports **dedicated host groups per environment** and **Manual Confirmation** between jobs. Per host deployment documentation, there is no feature to dynamically pick arbitrary deployment environments at pipeline runtime inside a single fixed job; structure jobs/host groups and approvals explicitly.

### 6.5. Alternative: ECS Cloud Assistant

If you prefer not to install Runners on hosts or need to execute approved administrative commands across ECS groups, pipelines can invoke **ECS Cloud Assistant** via the `RunCommand` or `InvokeCommand` APIs, provided instances are running with an active **Cloud Assistant Agent**.

These APIs run commands remotely and return an **invocation ID**; pipelines must poll **DescribeInvocations/DescribeInvocationResults** for final status, since request submission alone does not prove script success. Use a role scoped to running commands on the exact target instances under a least-privilege user.

Advantage: executes commands without direct SSH logins. However, Cloud Assistant does not provide application rollout orchestration, load balancer draining, transaction rollback, or business verification—those must be implemented in pipelines/runbooks. Never use Cloud Assistant to run unreviewed remote commands or bypass auditing.

## 7. Deploying Containers to ACK from a Pipeline

### 7.1. Pipeline Image Push Followed by Kubernetes Deploy

The **push-based CD** path:

~~~mermaid
flowchart LR
    CI["Flow/Jenkins CI<br/>Maven test + Docker build"] --> A["ACR repository<br/>image digest"]
    A --> D["Flow Kubernetes apply<br/>cluster connection"]
    D --> C["ACK API server"]
    C --> K["New Deployment + ReplicaSet"]
    K --> P["Pod pulls image from ACR"]
    P --> H["Readiness/rollout health"]
~~~

In **Flow**, the **Kubernetes apply** step supports choosing cluster connection, namespace, kubectl version, and YAML path, and can substitute the manifest image variable with the **output of the ACR build/push step**. Before deploying, the cluster connection must hold permissions in the target namespace.

### 7.2. Deployment and Service Manifests

Example `deploy/ack/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-dev
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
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
      containers:
        - name: orders-api
          # Flow replaces image value using the build step output per step config.
          image: registry.example.aliyuncs.com/team/orders-api:sha-from-ci
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 15
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 768Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders-dev
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

This illustrative manifest assumes Spring Boot exposes **Actuator readiness/liveness probes** on those exact paths; many setups expose only `/actuator/health`, so verify actual endpoints before deploying. You also need the `orders-dev` namespace, image access policies, environment config, and workload permissions created.

**Why is readiness needed?** A Pod can be Running while the app is not yet ready for traffic (JVM warmup, database connection). Failing readiness keeps the Pod out of Service endpoints and prevents the rollout from being marked complete. Liveness detects wedged processes needing restarts; overly aggressive settings can cause unnecessary restart loops.

### 7.3. Deploy and Verify Steps on ACK

For direct CI deployment:

~~~bash
# Run on a runner granted kubeconfig/RBAC for the exact ACK namespace.
kubectl -n orders-dev apply -f deploy/ack/
kubectl -n orders-dev rollout status deployment/orders-api --timeout=5m
kubectl -n orders-dev get deployment orders-api
kubectl -n orders-dev get pods -l app=orders-api
~~~

In Flow's build/deploy steps, inject the new **image URI** into the manifest (via Kubernetes apply template variables) before applying; if Git always keeps the old image string, `kubectl apply` may trigger no new rollout. In custom CLI scripts, `kubectl set image deployment/orders-api orders-api="$IMAGE_URI"` is an option, but never run it alongside a GitOps controller reconciling the same workload.

**Distinction:** `kubectl apply` succeeding only proves the API server accepted the manifest; run `kubectl rollout status`, smoke tests, and metric checks to confirm the release actually serves traffic.

### 7.4. Pulling Images from ACR

Pods unable to pull images usually show `ImagePullBackOff`. Check:

- Registry path, namespace/repository, tag, or digest actually exists.
- VPC/region, DNS, routes, and registry domain are reachable from nodes/pods.
- Pull permissions on ACR and runtime authentication mechanism.
- **imagePullSecrets** (Kubernetes Secret) for standard pulls, or the **aliyun-acr-credential-helper** add-on where supported by version, ACR type, and cluster.

ACR Enterprise Edition supports credential helpers to avoid distributing long-lived pull secrets manually. Documentation notes specific limitations for Personal Edition and instance creation dates, especially cross-region; never assume every cluster/ACR supports passwordless image pulls automatically.

## 8. ACK One GitOps: Pipelines Build Artifacts, Git Decides Deployed Versions

**GitOps** uses a Git repository holding the application's *desired state* as the source of truth. With ACK One GitOps, **Argo CD** watches the repository and reconciles cluster state to match approved configurations.

Comparison of the two models:

| Aspect | Push CD from Pipeline | Pull GitOps with Argo CD |
| --- | --- | --- |
| Who calls apply on cluster? | CI/CD job using kubeconfig/cluster connection | Argo CD controller with sync permissions |
| What is desired state? | Manifest/artifact passed by job at runtime | Commit in the GitOps deployment repository |
| How versions promote | Run deploy job targeting another environment | PR/commit updating image digest/config for target env |
| Drift | Requires custom comparison jobs | Controller detects diffs and can sync per policy |
| Developer access | Often requires pipeline deploy triggers | Can require only Git changes/reviews |
| Risks | Pipeline holds direct cluster API privileges | Controller controls cluster; Git repo and sync policies must be protected |

Example two-repository split:

~~~text
app-source/
  src/
  pom.xml
  Dockerfile

app-deploy/
  environments/
    dev/orders-api/deployment.yaml
    staging/orders-api/deployment.yaml
    prod/orders-api/deployment.yaml
  argocd/
    applications/
~~~

ACK One flow:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant CI as CI pipeline
    participant ACR as Container Registry
    participant Git as Deployment Git Repo
    participant CD as ACK One Argo CD
    participant ACK as ACK cluster
    Dev->>CI: Commit source
    CI->>CI: Test, scan, build
    CI->>ACR: Push immutable image
    CI->>Git: PR updating digest in dev
    Dev->>Git: Review/merge
    Git-->>CD: New revision available
    CD->>ACK: Reconcile manifest
    ACK-->>CD: Health/sync status
    Note over Git,ACK: Staging/Prod promote via separate PR + approval
~~~

ACK One GitOps best practices include pairing **ACR Enterprise Edition** with an **image updater** to write new images to the deployment repo so Argo CD syncs Dev. Depending on policy, Staging/Production require operator promotion and can use Argo Rollouts or Kruise Rollout for canaries. Configure **sync modes**, **target clusters**, **branch/repo access**, and **image updaters** carefully; never assume pushing an image should auto-deploy production.

**Consistency rule:** a workload must have only one system updating its desired state at any time. If Argo CD has self-heal enabled while an out-of-band pipeline runs `kubectl set image`, the controller can revert the cluster back to Git. To roll back in GitOps, revert or open an explicit commit pointing back to a valid digest and let Argo CD sync—never just mutate Pods directly.

## 9. Deploying Applications to SAE from a Pipeline

### 9.1. SAE Characteristics

**Serverless App Engine (SAE)** manages application lifecycles on a serverless platform; applications accept **container images** or **JAR/WAR/ZIP** packages depending on runtime. Development teams primarily manage applications, environment configs, resources, release strategies, and health checks rather than ECS hosts or Kubernetes clusters.

Before running:

1. Enable SAE in a supported region.
2. Prepare VPC/vSwitch, namespace, and target application.
3. Choose the deployment method at application creation time: image vs. supported code package. Some update flows require matching the deployment method chosen when creating the app.
4. Attach RAM permissions/service connections so the pipeline can deploy only authorized apps.
5. If using images, confirm SAE can pull from ACR and configure needed network connectivity.
6. Choose a release strategy: single batch, phased, or canary per edition and feature support.

**Caution:** redeploying a single-instance application with an all-at-once replacement strategy can cause downtime. To minimize outages, maintain sufficient replicas/capacity, health checks, phased rollout plans, and testing.

### 9.2. Deployment Path A: Apsara DevOps Flow + Kubectl SAE Publish

Alibaba Cloud documents a workflow for SAE as follows:

~~~text
Git (orders-api)
   -> CI test/build
   -> Build Image and Push to ACR
   -> Job "Kubectl SAE Publish"
      Region      : chosen SAE region
      Namespace   : environment SAE namespace
      YAML Path   : SAE-targeted manifests
      IMAGE       : build step output image URL
   -> View change / application logs in SAE console
   -> Smoke test and health gate
~~~

In Flow, the dedicated publish step is called **Kubectl SAE Publish**, backed by **kubectl-sae**. It is **not** equivalent to logging into an ACK cluster and running standard kubectl. Even though it uses Kubernetes-compatible manifest syntax per SAE docs, verify which resources and fields are **supported by SAE**. This is not a path for deploying Helm charts directly.

Step-by-step flow:

1. Create a pipeline, connect the source repo, and add Maven test/build steps.
2. Add **Build Image and Push to ACR** matching your registry edition. Tag with commit or release version and capture the image URI/digest.
3. Add a **Kubectl SAE Publish** job, select region + namespace, and set YAML Path.
4. Bind the image variable in the YAML template to the build step output rather than entering tags manually where drift can occur.
5. Verify service connections to Git, ACR, and SAE along with permissions and network endpoints.
6. Run the pipeline; monitor changes, job outputs, and application state in the SAE console.
7. Wait for the application update to finish, then run smoke tests against the live endpoint.

**Common pitfall:** logs show the manifest was applied while the application remains in `PUBLISHING` state. At that moment, the pipeline must not declare business readiness. Verify **READY/AVAILABLE**, version status, and health/business endpoints.

If you have multiple SAE manifests requiring strict ordering across operations, do not rely on file ordering in a directory: SAE guides note multi-YAML execution order is not guaranteed. Split them into separate stages with explicit dependencies and gates.

### 9.3. Deployment Path B: Jenkins + SAE Plugin

If an organization uses Jenkins, Alibaba Cloud provides **sae-jenkins-plugin**. The plugin supports deploying images or code packages by configuring app, region, namespace, Target Object, and update strategy. In Jenkins pipelines, **Snippet Generator** offers the **saeClient: Deploy into SAE** step to generate syntax matching the plugin version.

Workflow:

1. Install and configure the compatible Jenkins plugin.
2. Add credentials to Jenkins Credentials or a centralized secret vault with least privilege; never write AccessKeys in `Jenkinsfile`.
3. In the build stage, produce the JAR or image and store the artifact URI.
4. In the release stage, generate the `saeClient` invocation via Snippet Generator, supplying namespace, app ID, Target Object, and release strategy.
5. Monitor the plugin job and inspect the SAE console/endpoint; enforce separate approvals for production.

Do not copy a plugin snippet from a different version without verifying parameters, as APIs/plugins evolve. If pipelines call OpenAPI directly, poll the **change order/deployment** status instead of only checking that the API request was accepted.

## 10. Multi-Environment Structure and Promotion

Organizations typically need three environments:

| Environment | Trigger | Gate | Execution Permissions | Goal |
| --- | --- | --- | --- | --- |
| dev | Merge to integration branch | Basic tests + scans | Dev role, dev namespace/host group | Fast feedback |
| staging | Release candidate/PR or promotion from dev | Integration, E2E, smoke, migration checks | Dedicated staging role | Validate release readiness |
| prod | Approved tag/release | Approval, security/quality gates, maintenance policy | Restricted prod role | Safe, audited release |

**Proper promotion:** in staging, record the tested `artifact checksum / image digest`; when deploying to prod, use **that exact artifact**. Change only configs/environment references rather than rebuilding a different binary.

Production strategies:

- **ECS:** dedicated prod host group, batched behind ALB/SLB, pause after the first batch to inspect metrics.
- **ACK push CD:** dedicated production namespace/cluster, rolling update with readiness; optional canary via compatible installed controller.
- **ACK GitOps:** PR updates Git desired-state in the prod overlay; Argo CD syncs after approval while health is monitored.
- **SAE:** select a strategy supported by your edition, monitoring the app change order/health before shifting full traffic.

Do not treat namespaces as complete security boundaries: an account with broad cluster or cloud admin rights can act across namespaces. Combine **RAM, Kubernetes RBAC, namespace policies, and deployment roles**.

### 10.1. Data Migrations in Pipelines

Application deployments often accompany schema migrations. When running migrations before deployment:

1. Verify changes are **backward-compatible** with the old version still serving traffic.
2. Run tools like Flyway/Liquibase in a separate stage with scoped ownership/privileges, never letting every Pod run uncoordinated migrations simultaneously.
3. Ensure proper transactions and DB backup/restore readiness.
4. Shift traffic only after both schema and application pass validation.
5. When rolling back binaries, verify the new schema remains compatible; otherwise prepare a forward-fix or dedicated DB rollback plan.

This is why a single "rollback image" button cannot recover from every data error.

## 11. Health Gates, Rollout, and Rollback

### 11.1. Distinguishing Three Levels of Success

| Level | Example Signal | What Is Not Guaranteed |
| --- | --- | --- |
| Deploy command succeeded | VM Deploy exit 0, kubectl apply returns 0, SAE publish request accepted | That the application even started |
| Runtime ready | systemd active; ACK Deployment Available; SAE READY | That business requests succeed |
| Release achieved goals | Smoke tests, error rate, p95 latency, DB success, traffic/routing | Long-term bug-free behavior across all edge cases |

Never mark a pipeline successful at the first level. Production should include at least a health gate and a read-only/non-destructive business smoke check.

### 11.2. Rollback by Platform

| Platform | Common Recovery Method | Conditions |
| --- | --- | --- |
| ECS | Redeploy old artifact via VM Deploy or switch current symlink and restart; recover host batches | Old artifact retained; schema/config still compatible |
| ACK push | Rollout undo while revision remains, or apply approved old manifest/image digest | RevisionHistory and registry image remain; policies allow |
| ACK GitOps | Revert PR/commit in deployment repo and let Argo CD sync to valid digest | Git holds right desired state; controller healthy |
| SAE | Use supported release history/rollback or redeploy old artifact/image via pipeline | Edition/method supports it, artifact available, app state valid |

With Flow **VM Deploy**, a history-based rollback actually **re-runs the old artifact + deploy script**, rather than restoring OS or database state. Flow docs note historical packages in that mechanism are retained for only **30 days**; archive release artifacts in a primary store for longer rollback windows.

### 11.3. Automated Halt Flow on Degradation

~~~mermaid
flowchart TD
    A["Deploy 1 batch / canary"] --> B["Wait READY and run smoke"]
    B --> C{"Health + SLO pass?"}
    C -->|Yes| D["Expand to next batch"]
    C -->|No| E["Halt promotion / shift traffic safely"]
    D --> F{"All batches done?"}
    F -->|No| B
    F -->|Yes| G["Close release, log audit"]
    E --> H["Roll back artifact/config appropriately"]
    H --> I["Investigate logs, metrics, DB migrations"]
~~~

Suggested metrics: HTTP 5xx rate, p95/p99 latency, request success rate, JVM heap/GC, pod restarts, liveness/readiness failures, RDS connection failure rate, SLB target health, and timeout rate. Calibrate thresholds against real baselines rather than applying one rigid threshold to every app.

## 12. Supply Chain Security and Pipeline Operations

### 12.1. Key Control Points

- **Source:** branch protection, PR reviews, commit traceability, separate approvers for production and pipeline changes.
- **Dependencies:** appropriate version locking, controlled Maven repositories, CVE tracking, trusted base images.
- **Build:** runners separating build/deploy permissions, secret-masked logs, artifacts with checksums/SBOMs/signatures where supported.
- **Registry:** private ACR repositories, separated push/pull rights; plan-matched image immutability/lifecycle.
- **Runtime:** non-root images where possible, constrained filesystems/egress, CPU/memory quotas, proper network policies.
- **Credentials:** short-lived IAM/RAM roles/STS and service connections; never embed AccessKeys in `Dockerfile`, Git manifests, or pipeline logs.
- **Audit:** record source SHA, artifact digest, target, and approver in release records; correlate ActionTrail with CI jobs and cloud changes where supported.
- **Environments:** separate production permissions and approvals; control who can trigger pipelines on untrusted branches.

### 12.2. Special Care for Untrusted Pull Requests

PRs from forks can contain build scripts/commands controlled by external contributors. **Never run untrusted PRs on runners holding production secrets or deploy privileges.** Use sandboxed runners with test-only permissions, no production credentials, and publish only artifacts approved through governed workflows.

### 12.3. Separating Deploy Identity from Workload Identity

For example, an ACK pipeline has permission to update Deployments in `orders-dev`, while the running app has permission to read a KMS secret or access an OSS bucket. **These two roles must not share one identity.** The same applies to SAE/ECS: service deployment privileges differ from runtime permissions calling RDS/OSS. This limits blast radius if either a Pod or a pipeline is compromised.

## 13. Troubleshooting by Target

| Symptom | Likely Cause | Investigation Steps |
| --- | --- | --- |
| CI compiles fine, deployed JAR fails to start | Wrong artifact name, missing JDK on ECS, bad systemd unit | Check actual `jar`, download path, `systemctl status`, `journalctl -u` |
| Flow VM Deploy green, app not running | Only downloaded artifact; missing restart script | Check deployment script field, exit codes, processes, health endpoint |
| ECS Runner offline | Runner not installed/connected to Flow, DNS/egress blocked | Host Group Management, runner status, outbound network |
| ECS pipeline finishes early, result unknown | Asynchronous Cloud Assistant API call | Poll `DescribeInvocations/DescribeInvocationResults` by invocation ID |
| ACK `ImagePullBackOff` | Wrong image URI, missing ACR permissions, network block | `kubectl describe pod`, registry credentials/credential helper, VPC |
| ACK `CrashLoopBackOff` | JVM startup failure, wrong config/secrets, OOM | Pod logs, `kubectl describe`, resource limits, startup config |
| ACK rollout timeout | Failing readiness, insufficient capacity, quota, pending Pods | `kubectl rollout status`, events, scheduler/quota, readiness |
| ACK deploy overwritten by Argo CD | Push CD and GitOps managing the same workload | Reconcile desired state in Git; stop out-of-band actions |
| SAE publish accepted, API failing | App still `PUBLISHING`, bad health/config | SAE application/change status, logs, endpoints, smoke tests |
| SAE rejects Helm chart | SAE is not a Helm target cluster | Use image/JAR, Kubectl SAE Publish, or supported plugin/API |
| ACR push succeeds, deploy cannot pull | ACR Enterprise network ACL or runtime role differs from CI role | Build cluster egress allowlist, ACR endpoint, and pull identity |
| Prod deployed to wrong namespace/account | Broad target env config or missing preflight | Stop job, verify role/region/cluster/app, restrict pipeline |
| Binary rollback still fails on DB | Incompatible migration, schema already altered | Check migration history; execute forward-fix/DB recovery plan |

When failures occur, collect **pipeline run ID, commit, artifact digest, target, timestamp, deployment events, logs, and metrics**. Never paste credentials or full secret-containing env files into issue trackers.

## 14. Lab Exercise: One Application, Three Deployment Paths

### 14.1. Goal and Scope

Create a small Spring Boot **orders-api** with `/actuator/health` or `/health` and a `/version` endpoint returning the built commit SHA. The lab environment needs permissions to provision test resources. **Never use real production**, and do not deploy simultaneously to all three targets if budget does not allow.

The lab can deploy one primary target and analyze the other two; to meet all objectives, try each environment where resources permit.

### 14.2. Shared Preparation

1. Create a Git repo, CI pipeline, and a simple Java test.
2. Configure the build with `mvn clean verify`; fail CI if tests fail.
3. Store the JAR in an artifact repository/OSS or the image in ACR depending on target.
4. Version releases by Git SHA; record artifact checksums/digests.
5. Grant per-environment pipeline permissions without using main-account credentials.
6. Add a health endpoint and expose **non-sensitive** version/commit info in logs and responses.

### 14.3. Track A — ECS

1. Provision a lab ECS instance, install JDK and a service user; open only the app port to test sources/SLB.
2. Install the Runner and register the host into host group `orders-dev-ecs`.
3. In Flow, configure VM Deploy fetching the JAR artifact and `deploy.sh`.
4. Release `v1`, verify `/health` and `/version`.
5. Release `v2`, inspect logs/startup/health. Use the `v1` artifact to test rollback.
6. With multiple hosts, practice batching and pausing; with a single host, record the restart downtime.

**Pass criteria:** after the job, systemd is active, the endpoint returns the right version, artifact SHA matches commit, and rollback reuses the actual old JAR.

### 14.4. Track B — ACK

1. Create a lab namespace with a deploy identity scoped via namespace RBAC and ACR pull permissions.
2. CI builds/pushes the image to ACR tagged with the SHA.
3. Use Flow Kubernetes apply, passing the image output into the Deployment/Service manifest.
4. Run `kubectl rollout status` and confirm three Ready replicas.
5. Intentionally deploy an image with a nonexistent tag in the lab namespace; observe `ImagePullBackOff`, fix the tag, and verify recovery.
6. If practicing GitOps, switch to a dedicated GitOps overlay, make Argo CD the sole sync owner, and update images via PRs.

**Pass criteria:** `Ready` reached, version endpoint accurate, image digest recorded, and GitOps changes are not overwritten by out-of-band push jobs.

### 14.5. Track C — SAE

1. Enable SAE, create a namespace and test app using image deployment.
2. CI builds/pushes the image to ACR.
3. Add **Kubectl SAE Publish** in Flow, specifying region, namespace, YAML path, and image variable bound to build output.
4. Run the pipeline; verify the app finishes `PUBLISHING` and the endpoint responds.
5. Deploy `v2`; verify version update and choose a supported release strategy. Then use the SAE-supported release/rollback feature to revert to `v1`.

**Pass criteria:** pipeline publishes to the right app and namespace, runtime serves the right image, health passes, and change/release records exist.

### 14.6. Evidence Collection Table

| Item | ECS | ACK | SAE |
| --- | --- | --- | --- |
| Commit SHA | Recorded in VM Deploy | Image/manifest annotation | Image/SAE release info |
| Artifact | JAR checksum | Image digest | Image digest or package checksum |
| Target | Host group/instance | Cluster + namespace | Region + namespace + app |
| Rollout status | Runner/systemd + health | Deployment rollout/Ready | App/change order/health |
| Smoke test | HTTP endpoint | HTTP via Service/Ingress | HTTP via SAE endpoint/SLB |
| Rollback drill | Old artifact | Old manifest/digest | Release history or redeploy |
| Audit | Pipeline + host logs | Pipeline/Argo + Kubernetes events | Pipeline + SAE logs |

### 14.7. Acceptance Checklist

- [ ] CI failing tests prevent artifact publish/deployment.
- [ ] One Git SHA yields one traceable artifact with checksum/digest.
- [ ] Environments use distinct roles and explicit host group/namespace/app targets.
- [ ] No plaintext AccessKeys/passwords in repos, images, logs, or artifacts.
- [ ] Deployments are verified via readiness/health checks and smoke tests.
- [ ] Rollback was tested with clear awareness of data migration limits.
- [ ] Pipelines log commit, release, target, approver, and timestamped results.
- [ ] Alert ownership is assigned for failed rollouts or rising 5xx rates.

## 15. Self-Check Questions

1. Why does a pipeline reporting "image upload succeeded" not automatically mean ACK Pods can run?
2. What is the difference between **VM Deploy** and **Cloud Assistant RunCommand** when deploying to ECS?
3. Why use image digests/artifact checksums instead of deploying `latest` tags across all environments?
4. An ACK app is managed by Argo CD. What happens if CI simultaneously runs `kubectl set image`?
5. SAE offers a dedicated YAML publish step in Flow. Why doesn't that make SAE an ACK cluster?
6. When can a rollout report success while users still hit errors? Which extra gates are needed?
7. Why can rolling back an old binary fail after a database migration?
8. How do you prevent fork PR CI runs from accessing production secrets?
9. A production ECS setup has a single instance. Why can a systemd restart cause downtime even when `deploy.sh` exits 0?
10. Which records must be kept to locate the exact release and events during a rollback?

**Answer hints:** (1) Runtime also depends on networking, registry credentials, and exact image digests/tags. (2) VM Deploy handles artifacts/host groups/scripts; Cloud Assistant runs remote commands and requires custom rollout/polling. (3) Digests/checksums identify tested artifacts and prevent tag overwrites. (4) Argo CD may reconcile back to Git. (5) Kubectl SAE Publish uses specialized SAE APIs/tools with SAE limits, not full standard Kubernetes APIs. (6) Add runtime health, smoke, and SLO/error-rate gates. (7) New schemas may be incompatible with older apps. (8) Separate runner/test identities from deploy identities. (9) No standby replica serves traffic while the process restarts. (10) Commit, checksum/digest, target, pipeline ID, approver, health/metrics, and change logs.

## 16. References

Prefer official Alibaba Cloud documentation. Flow step names, SDK/CLI versions, and ACR/SAE support vary over time, regions, and editions; verify against the live console before production operations.

1. [Alibaba Cloud DevOps Flow — Create your first pipeline](https://www.alibabacloud.com/help/en/yunxiao/user-guide/create-the-first-pipeline) — creating build/test pipelines and artifacts.
2. [Alibaba Cloud DevOps Flow — Deploy artifacts to hosts](https://www.alibabacloud.com/help/en/yunxiao/user-guide/host-deployment-1) — Host Groups, Runners, VM Deploy, release batching, and rollback.
3. [Alibaba Cloud DevOps — Implement CI/CD in a VPC](https://www.alibabacloud.com/help/en/yunxiao/getting-started/how-to-implement-ci-cd-in-a-vpc-network-environment) — build runner paths, artifacts, ACR, and targets.
4. [Alibaba Cloud DevOps Flow — Use Kubernetes kubectl to release applications](https://www.alibabacloud.com/help/en/yunxiao/user-guide/kubernetes-kubectl-released-1) — Kubernetes apply, cluster connections, namespaces, and image variables.
5. [Container Service ACK One — GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — ACR image updater, Argo CD, canaries, and per-environment promotion.
6. [Container Service ACK One — Get started with GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops) — enabling GitOps and connecting repos/clusters.
7. [Alibaba Cloud Container Registry — Configure access credentials](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-credentials) — pushing/pulling images with ACR credentials and permissions.
8. [ACR — Credential-free image pulling](https://www.alibabacloud.com/help/en/acr/user-guide/non-secret-pulling-container-image) — prerequisites and caveats for credential helpers.
9. [SAE — Deploy applications](https://www.alibabacloud.com/help/en/sae/sae-application-deployment/) — image/package deployment and Helm limitations.
10. [SAE — Deploy applications from Apsara DevOps with Kubernetes YAML](https://www.alibabacloud.com/help/en/sae/create-an-apsara-devops-pipeline-to-deploy-applications-by-using-kubernetes-yaml-files) — Kubectl SAE Publish and image variables.
11. [SAE — Build a deployment job with Jenkins plugin](https://www.alibabacloud.com/help/en/sae/use-an-sae-plug-in-in-jenkins-to-build-a-job-for-application-deployment) — Jenkins saeClient, image/JAR, and rollback strategies.
12. [SAE — Deploy an application in a single batch](https://www.alibabacloud.com/help/en/sae/single-batch-release-for-an-application) — restart notes and service impact.
13. [ECS — Cloud Assistant overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10) — running commands on ECS and prerequisites.
14. [ECS — RunCommand API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand) — asynchronous commands, invocations, and result polling.
15. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates, readiness, and Deployment rollback.

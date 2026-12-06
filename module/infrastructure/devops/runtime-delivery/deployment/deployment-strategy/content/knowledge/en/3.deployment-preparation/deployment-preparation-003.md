# Checking Consistency Between Test and Target Environments

> **Chapter:** Deployment Preparation  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners can:

1. Explain why a release that runs fine in a test environment can still fail when deployed to the target environment.
2. Identify the configuration groups and conditions to reconcile: artifact, runtime, infrastructure, resources, data, dependent services, networking, access permissions, security, and observability.
3. Distinguish **necessary consistency (parity)** from verbatim copying of all production data and secrets into test environments.
4. Detect and manage configuration drift using Infrastructure as Code, per-environment configuration, automated checks, and change approval workflows.
5. Build a preflight checklist tailored to Recreate, Rolling Update, Blue-Green, and Canary.
6. Practice reconciling Kubernetes/cloud configurations, evaluating differences, and deciding whether conditions are sufficient to release or require halting the rollout.

## 1. Why Reconcile Environments Before Deployment?

A build passing tests only proves that it works under **the conditions that were tested**. If the target environment differs in runtime, permissions, network configuration, database version, resource limits, or traffic routing, the behavior of the exact same artifact can change.

For example, an API may run fine in staging because:

- Staging uses a newer PostgreSQL version, while production runs an older version.
- The service account in staging has broader object storage read permissions than the real production permissions.
- Staging calls a payment gateway sandbox endpoint; production uses the live endpoint with different TLS/client certificates.
- Staging only receives 20 requests/second; production peaks at 1,500 requests/second.
- Staging has ample CPU thanks to idle nodes; production is constrained by quotas or node pressure.
- Staging secrets contain valid test keys, while production secrets are missing a field or about to expire.
- Staging ingress forwards headers properly; the production proxy alters headers, timeouts, or body size limits.

These differences rarely break a build. They surface when the application starts up, connects to dependencies, receives real load, or executes an uncommon business path.

**Environment consistency checking** means confirming that the test environment adequately represents the target environment across conditions that affect deployment outcomes. The goal is to make test results predictive while surfacing known differences before shifting traffic.

Control flow diagram:

```mermaid
flowchart TD
    A[Build immutable artifact] --> B[Define configuration via IaC]
    B --> C[Deploy to test environment]
    C --> D[Test functionality, load, security, operations]
    D --> E[Reconcile with target environment]
    E --> F{Impactful differences?}
    F -->|No, justified| G[Preflight PASS]
    F -->|Yes or unclear| H[Remediate / additional testing]
    H --> D
    G --> I[Approve and roll out]
    I --> J[Observe health and business metrics]
    J --> K{Meets release thresholds?}
    K -->|Yes| L[Proceed / complete]
    K -->|No| M[Pause, roll back, or forward fix]
```

## 2. What Does Environment Consistency Mean?

### 2.1. Controlled Equivalence

Environments typically serve different purposes and scales:

| Environment | Common Purpose | Characteristics That May Differ |
|---|---|---|
| Development | Rapid development, debugging | Small data, verbose logging, mocked dependencies |
| Integration / QA | Integration and regression testing | Test data, sandbox services, moderate load |
| Staging / Pre-production | Production-like rehearsal | Infrastructure, topology, policies, and release workflow closely match production |
| Production | Serving real users | Real data, real load, high security and availability requirements |

Environments do not all need the same size or identical data. What must remain consistent are **the characteristics capable of altering the behavior** of the application and deployment process.

For example:

- Staging might have 3 nodes instead of 20 nodes, but it must still test critical quotas, autoscaling, topology, and scheduling constraints.
- Synthetic data can replace production data, provided it preserves size distributions, relationships, cardinality, and meaningful edge cases.
- A payment sandbox can be used, provided TLS protocols, timeouts, retries, response formats, and error handling match production.
- Fewer replicas may be used, provided separate tests cover capacity, rolling surge, quorum, and failover when staging cannot replicate full scale.

**Principle:** permitted differences must be intentional, owned, verifiable, and documented. Unknown differences are risks.

### 2.2. Four Levels to Reconcile

1. **Artifact parity:** the exact same image/package tested is delivered to the target environment. Never rebuild a different artifact solely because the environment changed.
2. **Configuration parity:** environment variables, ConfigMaps, Secrets, feature flags, runtime parameters, endpoints, and policies correspond accurately to the target environment.
3. **Platform parity:** runtimes, operating systems, CPU architectures, Kubernetes/cloud services, ingress, storage, networking, and dependency versions are sufficiently equivalent.
4. **Operational parity:** deployment procedures, health checks, access permissions, monitoring, alerting, backups, rollback, and incident response procedures have been rehearsed.

An environment can achieve artifact parity without achieving platform parity. For example, the image may be identical, yet production runs on a different CPU architecture, a different runtime kernel, or stricter syscall limits. Therefore, comparing image tags alone is insufficient.

### 2.3. Environment Parity Is Not Copying Production

Never copy raw sensitive data or production secrets into staging just to make two environments look identical. Instead:

- Use synthetic data or masked/tokenized datasets.
- Provision separate secrets per environment, managed via a secret manager.
- Use sandbox endpoints or test tenants for external services.
- Keep the same authentication mechanisms, TLS, authorization models, and access flows; swap credentials per environment.
- Document differences in scale, data, and external services along with compensating tests.

Parity means **equivalence in behavior and constraints**, not sharing the same accounts, secret keys, or databases.

## 3. Component Groups to Inspect

### 3.1. Artifacts and the Software Supply Chain

Verify:

- Is the tested image/package the exact artifact that will be released?
- Is the image referenced by an immutable digest or a tag that could be overwritten?
- Does the image architecture match the target nodes (amd64/arm64)?
- Are base images, runtimes, native libraries, and CA certificates packaged properly?
- Do SBOMs, image signatures, provenance, and vulnerability scan results satisfy policy?
- Do any sidecars, init containers, migration jobs, or agents use a different version?

For example, **orders-api:latest** can point to different images at two points in time. Using a digest pinpoints the exact artifact:

```yaml
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

The digest above is illustrative only. The pipeline must substitute the real digest returned by the registry and record it in the release record.

**Release rule:** build once, test that artifact, then promote the same digest through staging and production. Environment configuration is injected at deploy time; do not rebuild source code with different environment variables if doing so produces a different binary/image.

### 3.2. Runtime and Execution Platform

Reconcile:

- Kubernetes version, container runtime, and API resource versions in use.
- Language/runtime versions: Java/JDK, .NET, Node.js, Python, Go, or equivalent runtime.
- CPU architecture, OS, kernel features, timezone, and locale.
- DNS configuration, service discovery, ingress controllers, gateways, and load balancers.
- StorageClasses, CSI drivers, access modes, encryption, and snapshot policies.
- CNI, NetworkPolicies, service mesh, sidecar injection, and egress gateways.
- Admission policies, Pod Security, seccomp, AppArmor, or equivalent controls.
- CRDs/operators and controller versions managing the workload.

A manifest may be valid on a test cluster yet rejected on the target cluster due to removed API versions, stricter admission policies, or missing CRDs. Check both **admission acceptance** and runtime behavior.

### 3.3. Application Configuration and Feature Flags

Reconcile every configuration item affecting logic:

- Database, cache, queue, object storage, and external service endpoints.
- Connection pools, timeouts, retries, circuit breakers, and concurrency settings.
- CORS, trusted proxies, callback URLs, redirect URIs, and public base URLs.
- Feature flags, rollout percentages, allowlists, and per-tenant settings.
- Locale, timezone, currency formatting, and date/time handling rules.
- Log levels, sampling, tracing, metrics exporters, and service names.
- Upload limits, message size limits, pagination, and batch sizes.

Do not merely verify that "the variable exists." Verify that **its value is valid and appropriate** for the target environment. For example, a 60-second staging timeout against a 30-second production gateway timeout can cause requests to be cut off before the application finishes.

Feature flags must be managed as release configuration: know each environment's value, who changed it, when it changed, and how to revert it. A flag enabled in staging but disabled in production can mean tests never covered the actual code path that will execute after release.

### 3.4. Data, Schemas, and Dependencies

Verify:

- Database versions, extensions, collations, isolation levels, and timezones.
- Which migrations have run; whether they are compatible with both old and new code.
- Whether indexes, constraints, triggers, stored procedures, and database privileges match requirements.
- Whether caches share the same eviction policy, TTL, and serialization format.
- Whether queues/streams share the same retention, partitions, ordering, consumer groups, and schema registry policies.
- Whether object storage shares the same versioning, encryption, lifecycle, ACLs, and object size limits.
- Whether test data covers nulls, duplicates, large records, long histories, and rare states.

Do not use unmasked production dumps. Use synthetic data matching production distributions, or properly anonymized and authorized datasets. Test migrations and rollbacks on a representative data copy before running them in the target environment.

### 3.5. Networking, Security, and Access Permissions

Permission and network discrepancies frequently cause applications to "work in test but fail in production."

Reconcile:

- DNS resolution and actual endpoints.
- Ingress/egress, firewalls, route tables, NAT, proxies, and NetworkPolicies.
- TLS versions, certificate chains, SNI, client certificates, and certificate expiration dates.
- IAM roles, Kubernetes ServiceAccounts, RBAC, and cloud workload identities.
- Read/write permissions for secrets, objects, databases, queues, and registries.
- Secret rotation mechanisms and behavior when credentials expire.
- Egress allowlists, rate limits, WAFs, and API protection policies.

Run checks using an identity equivalent to the workload in the target environment. Testing with an operator's admin account does not prove the Pod has the required permissions.

### 3.6. Resources, Load, and Scalability

Reconcile:

- CPU/memory requests and limits, ephemeral storage, and file descriptors.
- Node pools, quotas, autoscalers, taints/tolerations, affinity, and topology spread.
- HPA/VPA, metrics adapters, scale-up delays, and scale-down stabilization windows.
- Minimum/maximum replica counts, PodDisruptionBudgets, and rollout capacity.
- Connection pools, database connection limits, thread pools, and queue consumer concurrency.
- Cloud service limits, API rate limits, storage IOPS, and network bandwidth.

A staging environment smaller than production can still validate autoscaling logic if dedicated tests are run. However, you cannot conclude production capacity is safe from a small load test alone. Extrapolate against target throughput, concurrency, data volume, and headroom.

### 3.7. Health Checks, Logging, and Observability

Ensure staging and production have equivalent observability:

- Startup/readiness/liveness probes accurately reflect state.
- Metrics share identical definitions, labels, and units.
- Logs include correlation IDs, trace IDs, and version information.
- Dashboards display error rates, p95/p99 latency, saturation, and dependency health.
- Alerts have defined thresholds, routing, owners, and runbooks.
- Traffic between old and new versions can be distinguished in Blue-Green or Canary.
- Business metrics exist: completed orders, successful payments, processed jobs, data anomalies.

If staging lacks the required metrics, you cannot reliably rehearse pause or canary promotion decisions.

## 4. Managing Differences with Infrastructure as Code

### 4.1. Separating Shared Components from Environment Overrides

Infrastructure as Code (IaC) makes infrastructure and configuration reviewable, version-controlled, and reproducible. A common organization pattern is:

- **Shared base/module:** Deployments, Services, probes, policies, and standard configuration structure.
- **Overlays/environment values:** replicas, domains, resources, endpoints, secret references, autoscaling, and per-environment parameters.
- **Secret manager:** stores credentials separately; repositories hold only reference names or declarative bindings.
- **Policy:** validates image digests, resource limits, labels, probes, permissions, and mandatory settings.

Example Kustomize directory layout:

```text
deploy/
  base/
    deployment.yaml
    service.yaml
    configmap.yaml
    kustomization.yaml
  overlays/
    staging/
      kustomization.yaml
      replica-patch.yaml
      config-patch.yaml
    production/
      kustomization.yaml
      replica-patch.yaml
      config-patch.yaml
```

The base defines common structure; overlays contain only approved differences. Avoid copying entire manifests into two independent sets, as they easily drift over time.

### 4.2. Kustomize Example: Shared Workload, Intentional Configuration Differences

Base:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:placeholder
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
```

The production overlay can scale up replicas and resources for real load while referencing production configuration/secrets:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 6
  template:
    spec:
      containers:
        - name: api
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1Gi
```

This is an illustrative patch example and must be placed inside a Kustomize overlay and validated structurally before use. Never put real secret values into YAML files committed to a repository.

### 4.3. Render and Diff Before Applying

With Kustomize:

```bash
kubectl kustomize deploy/overlays/staging
kubectl kustomize deploy/overlays/production
kubectl diff -k deploy/overlays/production
kubectl apply --dry-run=server -k deploy/overlays/production
```

With Helm, render manifests from the target environment's values before releasing:

```bash
helm template catalog-api ./chart -f values-production.yaml
helm lint ./chart
kubectl diff -f rendered-production.yaml
```

These commands reveal the exact configuration that will be sent to the API server. **kubectl diff** does not replace policy checks, runtime testing, dependency checks, or change approval. **--dry-run=server** validates request acceptance against the current API server and admission controllers; it does not prove the application will run successfully.

### 4.4. Drift Detection

**Configuration drift** occurs when live state diverges from desired state in IaC or the release manifest. Drift can stem from:

- Operators making direct edits via **kubectl edit** or cloud consoles.
- Another pipeline updating the same resource.
- Controllers/operators modifying fields they manage.
- Default values changing across chart or platform versions.
- Secrets/ConfigMaps updated outside the release process.
- Infrastructure changed manually without updating IaC code.

How to manage it:

1. Designate one source of truth for each configuration type (GitOps, IaC pipeline, or corresponding governance flow).
2. Enable audit logs and record actor, timestamp, and reason for changes.
3. Run diffs periodically and before every release.
4. Classify drift: legitimate controller-managed fields, approved changes, or out-of-band changes.
5. Reconcile desired state after confirming changes; never blindly overwrite unexplained changes.
6. Treat critical drift as a release blocker.

Not every difference between a manifest and a live object is an error. Kubernetes controllers add fields or update status. Compare only the configuration owned by the team and understand which fields are controller-managed.

## 5. Pre-Release Environment Verification Matrix

Use the matrix below as a template; add owners and evidence tailored to your real system.

| Group | Staging Check | Target Environment Reconciliation | Evidence / Pass Criteria |
|---|---|---|---|
| Artifact | Runs exact tested image | Same digest, compatible architecture | Release manifest, digest, SBOM |
| Runtime | Verify runtime and API versions | Supported versions/policies | Cluster inventory, runtime report |
| Config | Validate required variables and flags | Correct endpoints/timeouts/feature flags | Reviewed config diff |
| Secret | Verify secret references and read permissions | Separate secret, unexpired, correct scope | Secret manager metadata, access test |
| Database | Run migrations and compatibility tests | Compatible version/schema/extensions | Migration report, backup proof |
| Queue/cache | Test retries, TTL, schemas | Matching retention, partitions, policies | Contract tests, config diff |
| Network | Test DNS, TLS, ingress/egress | Correct routes, firewalls, certificates, proxies | Connectivity test from workload identity |
| IAM/RBAC | Run with service identity | Least privilege sufficient for business logic | Access test, policy review |
| Capacity | Load test and trial rollout | Sufficient quotas, nodes, and headroom | Load report, quota/capacity report |
| Storage | Test mounts, access modes, IOPS | StorageClass, encryption, backups | PVC/snapshot/restore test |
| Observability | Dashboards, metrics, alerts | Same signals and routing | Dashboard link, alert test |
| Rollback | Rehearse reverting to previous version | Viable return path and data compatibility | Runbook, rehearsal results |
| Change control | Review manifests and approvals | Valid window, owner, freeze policy | Change record, approval |

Each row should carry a status of **PASS**, **FAIL**, **WAIVED**, or **NOT APPLICABLE**. WAIVED requires justification, an approver, impact scope, and compensating controls. Never mark NOT APPLICABLE as PASS to make a report look better.

## 6. Linking Environment Consistency to Deployment Strategies

Strategies differ in how they swap versions and shift traffic, yet all depend on accurate environment configuration.

| Strategy | Environment Discrepancies Likely to Cause Failure | Additional Pre-Rollout Checks |
|---|---|---|
| **Recreate** | New version fails to start in target runtime; missing secrets or endpoints; longer-than-expected downtime | Smoke test against target configuration, confirm downtime window, migrations, and recovery procedure |
| **Rolling Update** | Old and new coexist with incompatible config/schema/protocol; surge lacks quota | Verify coexistence, surge capacity, readiness, draining, and API/schema compatibility |
| **Blue-Green** | Green differs from production in networking/IAM/data or lacks dependency parity; route switch fails | Rehearse route switch, test green via realistic access paths, control data writes and rollback |
| **Canary** | Canary traffic is unrepresentative; metrics missing or config flags differ; traffic weights inaccurate | Verify router, user segmentation, per-version metrics, pause/promotion thresholds |

### 6.1. Recreate

Recreate stops the old version before creating the new version. Environment consistency makes startup time, migration duration, connections, and smoke tests predictable. If staging has tiny data or much faster startup, production downtime could exceed the maintenance window.

Preflight must confirm:

- Image and config have been tested against target runtime/endpoints.
- Database migrations will not prevent the new version from starting or cause data loss.
- An appropriate backup/restore or forward-fix plan exists.
- Downtime has been communicated and approved.
- Staff are monitoring startup, readiness, and business flows immediately upon reopening traffic.

### 6.2. Rolling Update

Rolling Update creates an overlap window where old and new versions coexist. Parity must therefore cover **concurrent execution**, not just each version running in isolation.

Preflight must confirm:

- Both versions share compatible schemas, message formats, cache keys, and API contracts.
- Resource requests/limits and `maxSurge` do not exceed production quotas.
- Readiness probes and graceful shutdown behave identically to staging.
- PDBs, HPA, topology, and node capacity will not block the rollout.
- No configuration change causes part of the replicas to behave differently from the rest unintentionally.

### 6.3. Blue-Green

Blue-Green requires two environments capable of serving the same traffic profile. Green must be tested with the dependencies, network policies, identities, and configurations it will use when receiving live traffic.

Preflight must confirm:

- Blue and green use explicitly identified artifacts and configurations.
- Green reaches the correct dependencies without causing unintended side effects during smoke testing.
- DNS, ingress, load balancers, certificates, and route switching have been tested.
- Any shared database supports both versions coexisting.
- Traffic switchback can be executed within the RTO.
- If green has written data, confirm whether blue can read that data or if a dedicated recovery procedure is needed.

Never turn on two environments writing simultaneously to a shared database or sharing a consumer group without explicitly designing data ownership and duplicate handling.

### 6.4. Canary

Canary is only meaningful when test traffic represents real users/workloads and is measured separately per version.

Preflight must confirm:

- Router/service mesh/ingress can steer weights or cohorts accurately.
- Canary and stable use configurations appropriate for the target environment.
- Metrics carry version labels to isolate canary errors.
- Stop thresholds and observation windows are defined.
- Feature flags, tenant allowlists, and test data do not accidentally skew results.
- A mechanism exists to dial canary back to 0 or route all traffic to stable.
- Canary side effects (emails, payments, messages, data writes) are controlled.

A 5% Pod canary does not guarantee 5% of requests. If request distribution is uneven or one Pod holds many long-lived connections, actual traffic shares can vary significantly. Measure actual traffic and choose an appropriate routing mechanism.

## 7. Practical Preflight Workflow

### Step 1 — Lock the Release Candidate

Record:

- Commit/source revision.
- Image digest and package version.
- Chart/manifests or IaC revision.
- Migration version.
- Planned feature flags.
- Responsible owner and change window.

Never swap artifacts after final tests have run without re-running the relevant checks.

### Step 2 — Render Configuration for the Target Environment

Render manifests/values using the production overlay. Inspect the diff against the running version and examine every change:

- Which resources are created, modified, or deleted?
- Are selectors, ports, volumes, service accounts, network policies, or ingress rules changing?
- Are replicas, resources, probes, autoscaling, or PDBs changing?
- Are ConfigMaps/Secrets being deleted or keys still used by the old version being modified?
- Are CRDs, cluster-scoped resources, or shared dependencies changing?

Unexplained changes are grounds to halt preflight.

### Step 3 — Test Dependencies Using the Real Workload Identity

Run connectivity/authorization tests from a Pod or test job carrying a service identity equivalent to the target workload. Check DNS, TLS, databases, caches, queues, and object storage.

Never print secrets to logs or terminals. Record only pass/fail status, secret reference names, and safe metadata.

### Step 4 — Verify Data and Migrations

- Confirm current schema and post-migration schema.
- Check whether migrations are safe to re-run (idempotent).
- Assess locks, execution duration, storage footprint, and traffic impact.
- Confirm old and new code can coexist during the rollout window.
- Verify backups and restore capability—not merely the existence of a backup file.
- Identify data or side effects that cannot be rolled back by swapping images.

### Step 5 — Rehearse the Deployment Strategy

Use the planned strategy and matching configuration:

- Recreate: measure actual downtime and confirm stop/start ordering.
- Rolling: test `maxSurge`/`maxUnavailable`, readiness, and draining under load.
- Blue-Green: rehearse route switch/restore, verify green before opening traffic.
- Canary: verify traffic splitting, per-version metrics, pause, and rollback.

### Step 6 — Verify Observability and Stop Conditions

Identify dashboards and on-call owners. Example thresholds must be calibrated to actual SLOs:

| Signal | What to Monitor | Action When Threshold Exceeded |
|---|---|---|
| HTTP 5xx / business errors | Spike above baseline or SLO breach | Pause rollout, determine scope |
| p95/p99 latency | Significant increase by version | Reduce canary traffic or roll back |
| CPU/memory saturation | Throttling, OOMKilled, node pressure | Halt rollout, assess capacity |
| Dependency health | Connection errors, timeouts, pool exhaustion | Stop scaling out and address dependency |
| Queue backlog | Rapid growth in depth or oldest message age | Slow rollout, inspect consumers |
| Database | Locks, replication lag, errors, connection counts | Halt next step, follow DB runbook |
| Business metric | Anomalous payments, orders, or job completions | Stop new traffic and reconcile |

Do not impose one universal percentage threshold on every system. Use baselines, SLOs, error budgets, load levels, and business sensitivity to define thresholds before release.

### Step 7 — Go / No-Go Decision

**GO** when mandatory checks PASS, differences are justified and approved, on-call coverage exists, a rollback/forward-fix path is ready, and sufficient evidence is recorded.

**NO-GO** when the artifact is unpinned, unexplained config drift exists, permissions or dependencies are missing, migration compatibility is unclear, capacity is insufficient, health cannot be observed, or rollback is unviable.

Never downgrade the severity of a discrepancy just to make a change window. If a risk must be accepted, require authorized sign-off, an expiration date, and specific mitigations.

## 8. Kubernetes Hands-On Examples

### 8.1. Reconciling Running Configuration with Desired Configuration

The following commands illustrate rendering and diffing before applying:

```bash
kubectl kustomize deploy/overlays/staging
kubectl kustomize deploy/overlays/production
kubectl diff -k deploy/overlays/production
kubectl apply --dry-run=server -k deploy/overlays/production
```

When inspecting a running workload:

```bash
kubectl get deployment catalog-api -n production -o yaml
kubectl describe deployment catalog-api -n production
kubectl get pods -n production -l app=catalog-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
```

Live YAML output may contain fields added by the API server/controllers and sensitive data in certain resources. Never paste raw output into public tickets or logs; filter and redact sensitive data before sharing.

### 8.2. Verifying Image Digest and Rollout Status

```bash
kubectl get deployment catalog-api -n production -o jsonpath="{.spec.template.spec.containers[*].image}"
kubectl rollout status deployment/catalog-api -n production --timeout=5m
kubectl rollout history deployment/catalog-api -n production
```

Reconcile the declared image with the pipeline-approved digest. Check init containers and sidecars as well if they impact the release.

### 8.3. Checking Probes, Resources, and Rollout Policy

A partial manifest may look like this:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
          resources:
            requests:
              cpu: 300m
              memory: 384Mi
            limits:
              cpu: "2"
              memory: 768Mi
```

This is a structural example for review. Configure **periodSeconds**, **timeoutSeconds**, **failureThreshold**, **initialDelaySeconds**, or **successThreshold** appropriately for the application; confirm probe endpoints do not report healthy before dependencies and the application are genuinely ready.

**maxUnavailable: 0** and **maxSurge: 1** preserve replica counts during a rollout, but require cluster capacity to create a new Pod. If production quotas cannot accommodate surge, the rollout may stall even though staging succeeded.

### 8.4. Checking Configuration Without Exposing Secrets

Never run commands that dump entire Secrets to the console to prove parity. Instead:

- Verify the Pod references the correct Secret name and required keys.
- Verify the Secret exists and the workload identity has read permission.
- Check metadata such as certificate expiration or secret version via the secret manager.
- Execute a connection check returning a boolean result without logging credentials.
- Verify rotation and reload/restart mechanisms when secrets change.

Example checking only Secret existence and RBAC:

```bash
kubectl get secret catalog-api-runtime -n production
kubectl describe serviceaccount catalog-api -n production
kubectl auth can-i get secrets --as=system:serviceaccount:production:catalog-api -n production
```

**kubectl auth can-i** checks Kubernetes API permissions for the specified subject; it does not prove the application can read secrets from an external secret manager or connect to dependencies. Always verify the actual secret distribution mechanism used by the system.

## 9. Practice: Detecting Discrepancies Before Rollout

### Scenario

The team is preparing to release **catalog-api** from staging to production. The artifact has been tested. Reconciliation reveals:

1. Staging uses an image tag; the production pipeline already has the digest.
2. Staging timeout for calling the catalog database is 5 seconds; production is 2 seconds.
3. Staging has 2 replicas; production has 6 replicas, but quota allows creating only 1 additional Pod.
4. Staging uses a sandbox secret; the production secret reference exists, but read permissions have not been verified.
5. Staging has per-version metrics; the production dashboard does not yet separate canary from stable.
6. The migration adds a nullable column, and the old version can still read the new schema.

### Analysis

| Discrepancy | Risk | Pre-Release Action |
|---|---|---|
| Tag vs. digest | Uncertain whether exact tested artifact runs | Promote exact digest and save in release record |
| Different timeouts | Production may time out prematurely | Verify end-to-end timeouts, test with production config |
| Quota and surge | Rolling update may go Pending or lack capacity | Check quota/node headroom; adjust capacity or rollout policy with approval |
| Unverified secret access | Pods may fail to connect to dependencies | Verify using workload identity without printing secrets |
| Missing per-version metrics | Unable to tell if canary has isolated errors | Add labels/dashboards/alerts before canary |
| Compatible migration | Appears to support coexistence, needs live verification | Test old/new code against post-migration schema and prepare backup/forward plan |

### Decision

Do not start Canary until the production dashboard separates versions and secret access is verified. Those two gaps blind release control and observability. After fixing them, re-run smoke/integration tests with target configuration, verify capacity, and confirm migration compatibility before approving the rollout.

The exercise requires learners to document: which differences are accepted, which must be fixed, who approves, what evidence proves remediation, and what conditions force halting the rollout.

## 10. Rollback and Environment Consistency

Rollback is only reliable when you know which state to revert to:

- **Artifact:** previous image/package version.
- **Configuration:** previous ConfigMaps, feature flags, endpoints, and policies.
- **Infrastructure:** routes, ingress, service mesh, resources, and autoscaling.
- **Data:** schemas, records, messages, files, or written side effects.
- **Traffic:** weights, routes, DNS, or load balancers pointing to each version.

A rollback that works in staging may fail in production if the environment changed since the last deploy. Therefore, the release record should capture artifact digest, IaC revision, config revision, migration version, and rollout status.

### 10.1. Rollback Paths by Strategy

| Strategy | Application Action | Additional Verification Required |
|---|---|---|
| Recreate | Redeploy old version | Downtime, startup, schema/data compatibility |
| Rolling Update | Roll out previous revision or deploy old image | Can the old version read new data and current configuration? |
| Blue-Green | Switch traffic back to blue | Is blue still healthy, are routes valid, and is green-written data compatible? |
| Canary | Set canary weight to 0, keep stable | Reconcile requests/jobs that hit canary, side effects, and created data |

### 10.2. Rollback Is Not Always a Simple Undo

For example, suppose a migration changes **price** from an integer to a new structure and new code starts writing the new format. If old code cannot read that format, reverting the image could break all requests.

Design migrations for compatibility and roll them out in phases:

1. Expand the schema while old code still works.
2. Release code capable of reading both old and new formats.
3. Backfill and verify data integrity.
4. Switch reads/writes according to plan.
5. Remove old structures only after the rollback window closes and no dependent consumers remain.

When safe rollback is impossible, prepare a tested forward-fix or restore/PITR procedure. Never run ad-hoc reverse migrations on production.

## 11. Preflight Record Template

The following template can be used in a pull request or change record:

```text
Release ID:
Service:
Source test environment:
Target environment:
Artifact digest:
Source / IaC revision:
Migration version:
Deployment strategy:
Change window:
Release owner:
On-call owner:

[ ] Artifact digest verified
[ ] Runtime/platform/API compatible
[ ] Config diff reviewed
[ ] Secret references and access permissions verified
[ ] Database/schema/dependencies compatible
[ ] Network/DNS/TLS/egress checked
[ ] Capacity/quota/surge confirmed
[ ] Probes, dashboards, metrics, and alerts ready
[ ] Rollout strategy rehearsed
[ ] Rollback/forward-fix and data recovery reviewed
[ ] Discrepancies documented and approved

Accepted discrepancies:
Remaining risks:
Compensating controls:
Evidence:
Decision: GO / NO-GO
Approver:
Timestamp:
```

Do not check off items based solely on verbal confirmation. Attach pipeline outputs, diffs, test reports, dashboards, backup/restore evidence, or change approvals as appropriate.

## 12. Common Mistakes and How to Avoid Them

1. **Comparing only YAML files in Git.** Live environments may have drifted via manual edits or controllers. Diff against live state and distinguish controller-managed fields.
2. **Using mutable image tags.** Tags do not guarantee the same artifact; promote by digest and save a release record.
3. **Copying production secrets to staging.** Risks credential exposure and real side effects; use separate secrets and test identical access mechanisms.
4. **Using test data that is too small or too clean.** Misses cardinality issues, nulls, large records, duplicates, and long histories; build representative datasets or proper masking.
5. **Checking only that the application starts.** Ready Pods do not prove business logic, dependencies, load, or migrations work; require smoke tests and business metrics.
6. **Ignoring rollout capacity.** Staging has fewer Pods and avoids quotas; production may go Pending when `maxSurge` requests extra resources.
7. **Failing to test the rollback path.** An old image still sitting in a registry does not prove it can read the current schema or configuration.
8. **Not recording accepted discrepancies.** Subsequent on-call shifts won't know the risks or approval conditions; record owner, rationale, expiration, and compensating controls.

## 13. Self-Check Questions

**Question 1.** Staging and production have different node counts. Does that mean the environments are inconsistent and cannot be released?

*Suggested answer:* Not necessarily. Scale can differ as long as critical behaviors—quotas, scheduling, autoscaling, topology, capacity, and rollout surge—are verified. Differences must be documented with compensating tests.

**Question 2.** Why promote the same image digest from staging to production rather than rebuilding the image with production environment variables?

*Suggested answer:* The same digest guarantees the tested artifact is the exact one released. Configuration should be injected at deploy time; rebuilding creates a different artifact and undermines test confidence.

**Question 3.** A Pod runs fine when tested with an admin account, yet fails in the production cluster. What should you check?

*Suggested answer:* Test using the actual ServiceAccount/workload identity, RBAC/IAM, NetworkPolicies, DNS, egress, TLS, and dependency permissions. Operator admin privileges do not represent workload permissions.

**Question 4.** Blue-Green successfully switched traffic to green. Why is it still necessary to verify rollback capability?

*Suggested answer:* Green may have written data or emitted messages that blue does not understand; switching routes back does not restore data state. You must verify schema/protocol compatibility and reconcile side effects.

**Question 5.** Can **kubectl diff** serve as the sole proof that production is safe to deploy?

*Suggested answer:* No. Diff only inspects manifest changes. You must still verify runtime, permissions, dependencies, data, capacity, health, observability, policies, and rollback.

**Question 6.** When is an environment discrepancy acceptable?

*Suggested answer:* When it is intentional, documented, impact-assessed, approved by an authorized owner, paired with compensating controls, and backed by evidence that test objectives are still met.

## Conclusion

Consistency between test and target environments makes test results far more predictive of post-release behavior. Reconcile **the same artifact**, configuration, runtime, infrastructure, data, dependencies, permissions, networking, capacity, and observability; manage differences with IaC, diffs, drift detection, and release records.

Each strategy adds specific requirements: Recreate requires downtime and startup estimation; Rolling Update requires coexistence compatibility and surge capacity; Blue-Green requires an equivalent green environment, verified route switching, and reversible data compatibility; Canary requires traffic splitting alongside per-version metrics. Begin rollout only when critical discrepancies have been resolved or properly approved with evidence, on-call coverage, and a clear rollback/forward-fix plan.

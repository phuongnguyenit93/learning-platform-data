# Canary, Rolling Updates, and Post-Deployment Verification

> **Module context:** This lesson belongs to the **Updates and Remediation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across image building, distribution, and workload operations: image design, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, Kubernetes Pod policies, runtime monitoring, and incident response. The focus here is delivering a **container patch** to live workloads via **rolling updates** or **canary** deployments, then **proving** the deployment eliminates the remediated flaw while continuing to operate safely.

**Central thesis:** **"Patched image" ≠ "Pods running the patched image" ≠ "Patch safely effective across the entire system."** You must connect an unbroken chain of evidence: vulnerability and fix → vetted artifact digest → rollout revision/Pod UID/node → real traffic → functional, security, and SLO verification → proceed, pause, or roll back decision.

> **Practice safety:** Registry `registry.example.invalid`, digest `sha256:REPLACE_WITH_APPROVED_DIGEST`, namespaces, and domains in this lesson are **placeholders**—never run verbatim. Use only authorized test clusters, namespaces, and images. Commands modifying Deployments/Services/rollouts are marked separately; **never run them against production** without change approval, dashboards, an on-call owner, stop thresholds, and a rollback path. Never run security scans, test exploits, or access real data to verify patches in labs.

## 1. Learning objectives and completion criteria

After this lesson, learners can:

1. Distinguish vulnerability remediation, image rebuild, rollout, canary, rollback, and post-deployment verification.
2. Explain why mutable tags, stale ReplicaSets, node image caches, and infrequently run workloads can leave CVEs active after a pipeline reports success.
3. Compare RollingUpdate, canary, blue/green, recreate, and progressive delivery by blast radius, complexity, and remediation goals.
4. Design Deployment rolling updates using `maxSurge`, `maxUnavailable`, `minReadySeconds`, `progressDeadlineSeconds`, and readiness/startup/liveness probes.
5. Interpret Kubernetes Deployment limits accurately: `rollout status` does not measure security; progress deadlines do not auto-rollback; replica ratios are not exact traffic weights.
6. Design canary deployments with stable/canary workloads, ingress/mesh/Gateway traffic routing, metrics, and promote/abort conditions.
7. Manage dependencies among image patches, schema/data migrations, configuration, secrets, and runtime policies.
8. Coordinate HPA, PodDisruptionBudgets, topology, node draining, requests/limits, and cluster capacity.
9. Build a positive/negative test matrix before, during, and after rollout; verify patch effectiveness on **running Pods**, not manifests alone.
10. Establish SLO thresholds, basic statistical checks, alerts, and release evidence by revision, digest, Pod UID, and environment.
11. Execute safe rollbacks/hotfixes when the old build is also vulnerable, data migrations are irreversible, or a canary exposes sensitive data.
12. Plan GitOps/CI-CD workflows, execute safe labs, and build acceptance checklists and response runbooks.

## 2. Opening scenario: CVE patched, yet the service remains at risk

An order-processing system runs Deployment `orders-api` with 20 Pods. Security discovers a CVE in a base image library. Builders update the dependency, produce a new image, and the scanner reports zero remaining findings for that CVE. The pipeline updates tag `release-current` and deploys; minutes later, the dashboard reports "deploy success."

Subsequent investigation uncovers:

- Two Pods on one node still run the old digest because the rollout has not finished.
- A CronJob using the same old image was not updated.
- Canary ran but checked only HTTP 200, missing an authorization regression allowing API reads across tenants.
- The new image has valid SBOM and signature, yet production config grants Linux capabilities/volumes exceeding policy.
- A schema migration error makes rolling back to the old binary unsafe.

**Lesson:** Control at least **three independent questions**:

| Question | Minimum evidence |
|---|---|
| **Was the right fix created?** | Source commit, base image digest, SBOM, scan/triage, signature/provenance, tests |
| **How far was the fix deployed?** | Desired spec, revision, ReplicaSets, Pods, `imageID`/digest, node, workload inventory |
| **Is the deployment still secure and healthy?** | Security negative tests, canary/stable telemetry, health, error rate, latency, resources/capacity, audit |

Deploying via canary or rolling update replaces none of those three checks.

## 3. Model from patch to post-deployment assurance

~~~mermaid
flowchart LR
  A["Finding: CVE / config risk / exposed secret"] --> B["Triage: impacted image/workloads"]
  B --> C["Patch + rebuild trusted image"]
  C --> D["Scan, SBOM, sign, attest, tests"]
  D --> E{"Release gate passes?"}
  E -- "No" --> C
  E -- "Yes" --> F["Deploy: canary or rolling"]
  F --> G["Verify observed Pod digest + policy"]
  G --> H["Canary functional/security/SLO checks"]
  H --> I{"Evidence meets gates?"}
  I -- "No" --> J["Pause/abort/contain + safe fix"]
  I -- "Yes" --> K["Promote + fleet-wide verification"]
  J --> C
  K --> L["Inventory old artifacts + follow-up monitoring"]
~~~

### 3.1. What must remain invariant

- **Artifact identity:** every release must resolve to a fixed digest (OCI image manifest/index), not merely a tag name.
- **Ownership:** who approves changing images, Deployments, policies, canary routing, and migrations?
- **Blast radius:** only a bounded slice of traffic/Pods encounters the new version at each stage.
- **SLOs:** promote/abort decisions rely on pre-agreed thresholds.
- **Security baseline:** admission, non-root, least privilege, NetworkPolicy, secrets, and supply-chain verification hold throughout every step.
- **Rollback safety:** know definitively whether rolling back binaries reverts data/schema/policy safely.

### 3.2. Vulnerability remediation targets multiple layers

| Where the flaw resides | What must be updated | Closure evidence |
|---|---|---|
| Application/library in image | Source/dependency, new image | New digest running across all related workloads |
| Base image user-mode package | Rebase/rebuild/push/redeploy | Base digest/scan + observed Pod digest |
| Host kernel/container runtime | Node image/OS/CRI patch | Node build/version, draining/health, workload relocation |
| Kubernetes controller/add-on | Add-on/chart/control-plane patch | Component/version/behavior across cluster |
| Exposed secrets | Revoke/rotate, update identity use | Old credentials rejected; audit trail |
| IAM/NetworkPolicy/Pod permissions | Policy/config change | Negative tests and effective runtime policy |

Never use `kubectl rollout restart` alone to claim an image vulnerability was remediated; if the Pod template/image digest stays unchanged, it may merely recreate the same vulnerable image.

## 4. Update strategies: choosing by risk and functionality

| Strategy | Mechanism | Advantages | Security/operational cautions |
|---|---|---|---|
| **RollingUpdate** | Replaces groups of Pods in a Deployment | Built into Kubernetes; usually preserves availability | Does not control exact user/request percentage; old/new coexist |
| **Canary** | Routes a small cohort/traffic slice to the new version, then expands | Catches regressions before broad rollout | Needs routing/telemetry/gates; small samples mislead |
| **Blue/green** | Runs two environments and switches routing | Easy comparison and reversion to old service | Doubles resource cost; state/schema/data compatibility remains hard |
| **Recreate** | Stops old Pods before creating new Pods | Simple when versions cannot coexist | Causes downtime; unsuitable for high-availability SLOs |
| **Shadow/mirror** | Clones requests to new build, discards response | Tests read/query paths without serving responses | Can duplicate writes/PII/side effects if un-isolated; use cautiously |
| **Feature flag** | Toggles behavior at application layer | Shrinks blast radius of new behavior | Does not replace code/image patches if old build keeps the CVE |

### 4.1. When to prefer rolling updates

Stateless workloads with multiple replicas, bidirectionally compatible schemas, steady runtime traffic, complete probes, capacity for `maxSurge`, and functional risk measurable via smoke/monitoring checks.

### 4.2. When to prefer canary

Major base image/OS package upgrades, runtime identity, cryptography, auth middleware, routing, policy, serialization formats, or logic carrying cross-tenant risk. Restrict the initial user/org cohort and compare old vs. new behavior before scaling up.

### 4.3. Do not treat rolling/canary as "safe" by default

An actively exploited binary may require rapid isolation or fleet-wide replacement rather than leaving old versions serving during a slow canary. Conversely, an unchecked full rollout can trigger a major availability outage. The incident commander balances **continued exposure risk** against **bad-deploy risk**, pairing temporary compensating controls (network/IAM restrictions) with clear timelines.

## 5. Release preflight: requirements before replacing the first Pod

### 5.1. Locking the artifact

~~~text
change_id:            CHG-EXAMPLE-124
finding_id:           CVE-EXAMPLE / issue ticket
service:              orders-api
source_commit:        <trusted VCS commit>
build_pipeline:       <approved runner/workflow>
base_image_digest:    sha256:<verified-value>
target_image_digest:  sha256:<verified-value>
os_arch:              linux/amd64 + linux/arm64 where required
sbom_reference:       <SPDX/CycloneDX artifact>
provenance_signature: <verified attestation/referrer>
scanner_findings:     <triage/report ID>
environment:          staging -> canary -> production
owner_approver:       <role/person with access>
rollback_target:      <tested safe revision/digest>
~~~

**Never treat `<verified-value>` as a real digest.** With multi-architecture OCI image indexes, record both the index digest and **platform-specific manifest digests**/observed runtime `imageID`s when checking nodes; do not assume all nodes run the same manifest digest.

### 5.2. Image gates

- Built from a reviewed commit on a trusted builder/workflow.
- Current SBOM and dependency/base image inventory generated.
- Image scanned, CVEs triaged by real impact; never equate "0 scanner findings" with absolute safety.
- Signatures/provenance verified against the exact digest and build identity.
- Admission policy rejects untrusted images per environment/trust rules.
- Zero secrets baked into layers, build args, env vars, or command output.
- Existing image inventory scanned for equivalent tags/digests still carrying the CVE.

### 5.3. Workload gates

- Security context enforces non-root/privilege restrictions and compliant seccomp/LSM/capabilities.
- ServiceAccount and cloud IAM hold only necessary permissions; never widened due to migrations.
- ConfigMap/Secret schemas, rotation, token lifetimes, and network dependencies checked.
- NetworkPolicy restricts ingress/egress accurately without opening whole CIDRs.
- `imagePullSecrets`/registry availability, resource quotas, capacity, affinity, and topology validated.
- Compatibility tested between stable and new versions, especially DB message formats, shared caches, and API contracts.

### 5.4. Rollout gates

Establish an SLO baseline over a meaningful window, per-version dashboards/alerts, rollback-authorized owners, feature flag kill switches, migration strategies, rollout gates, and post-deploy verification checkpoints. Never infer availability from a single `curl /healthz`.

## 6. Kubernetes Deployment RollingUpdate: real mechanics

A Deployment manages ReplicaSets by Pod template. Updating `spec.template` (such as image digest, environment, or Pod labels) causes the controller to create/scale a new ReplicaSet while scaling down the old ReplicaSet per the rolling strategy.

### 6.1. Key fields

| Field | Meaning | Common misconception |
|---|---|---|
| `replicas` | Desired Pod count | Not request count or user count |
| `strategy.type: RollingUpdate` | Replaces Pods incrementally | Does not prevent downtime if app/probes/capacity fail |
| `maxSurge` | Pods allowed above desired during rollout | Requires spare node capacity/quotas |
| `maxUnavailable` | Maximum Pods allowed unavailable during update | Does not prevent app crashes or unrelated node failures |
| `minReadySeconds` | Seconds a Pod stays Ready before counting Available | Does not replace smoke/security tests |
| `progressDeadlineSeconds` | Deadline before reporting stalled rollout | **Does not auto-rollback** |
| `revisionHistoryLimit` | Number of old ReplicaSets retained | Rollback capability does not prove old revisions are safe |

### 6.2. Defaults and rounding

RollingUpdate defaults to `maxSurge: 25%` and `maxUnavailable: 25%`. For percentages, Kubernetes **rounds `maxSurge` up** and **rounds `maxUnavailable` down**. For `replicas: 10`:

~~~text
maxSurge:       25% => ceil(10 * 0.25)  = 3
maxUnavailable: 25% => floor(10 * 0.25) = 2
Desired replicas: 10
Nominal maximum non-terminating Pods during update: 13
Nominal minimum available Pods during update: 8
~~~

Terminating Pods may keep consuming resources briefly, so actual observed Pods and total resource consumption can exceed nominal surge math. Never size memory/CPU strictly from this formula. At least one of `maxUnavailable` or `maxSurge` must be non-zero.

### 6.3. Availability-favoring settings

For example, `replicas: 6`, `maxUnavailable: 0`, `maxSurge: 1`: the controller tries creating a new Pod before terminating an old Pod, reducing voluntary disruption when resources and readiness work properly. Never promise absolute zero downtime; long-lived connections, process shutdowns, node failures, external dependencies, and queue drains can still disrupt traffic.

### 6.4. Readiness and availability are tightly coupled

Pods become Ready to receive Service/EndpointSlice traffic; `minReadySeconds` requires sustained Ready status before counting Available. A Pod returning HTTP 200 immediately before warming caches, loading TLS keys, or initializing DB pools may go Ready too early. Probes must reflect readiness to serve **real** traffic.

### 6.5. Progress deadline is not an undo button

When progress stalls too long, the Deployment may report condition `Progressing=False` with reason `ProgressDeadlineExceeded`. **Kubernetes does not roll back the Deployment automatically on this condition**; external CI/CD or controllers must observe the signal to pause/promote/roll back per policy. Pausing a Deployment also changes how progress deadlines accumulate—important when designing automation.

### 6.6. Distinguish rolling, restarting, and bumping digests

`kubectl rollout restart deployment/orders-api` recreates the Pod template/revision via restart mechanics, yet if it still references the old digest/tag, that action **does not prove the CVE was patched**. Update the target digest, inspect running Pods, and locate all other workloads still using the old digest.

## 7. Sample Deployment for rolling remediation

### 7.1. Teaching manifest

Template for a **stateless Linux HTTP application** in sandbox namespace `rollout-lab`. Replace the image with a real approved artifact; the app must expose `/startup`, `/ready`, and `/live` endpoints.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: rollout-lab
  labels:
    app: orders-api
spec:
  replicas: 6
  revisionHistoryLimit: 5
  minReadySeconds: 15
  progressDeadlineSeconds: 300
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
        component: api
    spec:
      serviceAccountName: orders-api-lab
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
~~~

**Intentionally left open:** Namespace `rollout-lab`, ServiceAccount `orders-api-lab`, registry authorization, endpoint handlers, writable temp mounts, and container UID/GID must be configured accurately in the sandbox. The app must tolerate a read-only root filesystem or receive explicit volumes/`tmpfs` for needed paths. This template **cannot be deployed verbatim** with the placeholder digest.

### 7.2. Configuration meaning

- `replicas: 6` allows old and new Pods to coexist.
- `maxSurge: 1`, `maxUnavailable: 0` favors availability and requires spare capacity.
- `minReadySeconds: 15` requires sustained Ready status before counting Available.
- `startupProbe` prevents liveness from killing Pods during legitimate startup.
- `readinessProbe` gates traffic-receiving endpoints.
- `livenessProbe` detects wedged processes needing restart.
- `progressDeadlineSeconds: 300` surfaces failure conditions for automation/owners.
- `readOnlyRootFilesystem`, seccomp, and dropped capabilities maintain hardening post-patch.

### 7.3. Service for the Pods

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
~~~

The Service routes to Ready endpoints matching labels. It neither splits an exact 5% canary nor verifies CVEs were patched.

### 7.4. Observation and image update commands in sandbox

~~~bash
# Read-only status checks:
kubectl -n rollout-lab get deploy orders-api -o wide
kubectl -n rollout-lab rollout history deployment/orders-api
kubectl -n rollout-lab get pods -l app=orders-api -o wide

# MUTATING COMMAND: run only with a real digest and lab approval.
kubectl -n rollout-lab set image deployment/orders-api \
  api=registry.example.invalid/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST

# Watch status; exits nonzero on error/timeout:
kubectl -n rollout-lab rollout status deployment/orders-api --timeout=5m
~~~

In GitOps environments, update desired manifests via pull requests and approvals instead of direct `set image` calls that cause drift.

## 8. Probes, draining, and true readiness

### 8.1. Startup, readiness, and liveness differ

| Probe | Question | Consequence on failure |
|---|---|---|
| Startup | Has the app started enough to begin health checks? | Liveness/readiness stay disabled until startup succeeds; exceeding threshold restarts |
| Readiness | Is the Pod ready to receive requests **now**? | Removes Pod from Ready endpoints, subject to propagation time |
| Liveness | Is the process stuck requiring a restart? | Kubelet restarts container |

Avoid tying liveness simultaneously to every backend DB/identity provider, or a shared backend outage can trigger a fleet-wide restart storm. Readiness should also tolerate transient errors per design.

### 8.2. Graceful shutdown

When replacing Pods, endpoint routing, signals, `preStop` hooks, and `terminationGracePeriodSeconds` coordinate stopping traffic. Keep-alive connections, WebSockets, streaming/long jobs, DNS/routing propagation, and message consumers may remain active briefly after `Terminating` begins.

Design applications to: stop accepting new work; drain connections/queues; finish or checkpoint in-flight tasks; ensure retries/idempotency; and close listeners only after sufficient drain time. `preStop` sleep counts inside `terminationGracePeriodSeconds` and does not guarantee perfect draining.

### 8.3. HTTP 200 is not enough for a security gate

A Ready Pod can still:

- Allow tenant A to read tenant B's data.
- Assume the wrong cloud IAM role or ServiceAccount.
- Log tokens/secrets.
- Drop TLS verification or bypass NetworkPolicies.
- Cause schema/data corruption under mixed old/new workloads.
- Run the vulnerable image digest needing remediation.

Thus readiness is only **one** signal. Pair it with smoke tests, contract tests, security negative tests, and canary telemetry.

## 9. Canary: bounding users/traffic, not just Pod counts

### 9.1. Three canary models

| Approach | Mechanism | Limitations |
|---|---|---|
| **Replica split + single Service** | Stable and canary Pods match the same selector | Approximates by endpoint/connection count; does not guarantee % requests/users |
| **Two Services + traffic router** | Gateway, ingress, or mesh splits requests by weight/cohort | Requires actual router support, metrics, and bypass protection |
| **Progressive delivery controller** | Controller coordinates ReplicaSets, pauses, analysis, and routing | Requires version-compatible CRDs/controller, RBAC, routing, and metrics integrations |

### 9.2. One Pod out of 20 does not guarantee 5% of requests

~~~text
Stable Deployment: 19 Ready Pods (track=stable)
Canary Deployment:  1 Ready Pod  (track=canary)
Service selector:   app=orders-api

Share of Ready endpoints: 1 / 20 = 5%
Share of HTTP requests:   UNKNOWN
Share of distinct users:  UNKNOWN
~~~

Load balancing, keepalives, session affinity, sticky cookies, gRPC streams, TCP connection pooling, NodePort/locality, retries, and readiness can skew actual traffic far from the replica ratio. This becomes especially dangerous when a canary must bound potential data exposure.

### 9.3. Separating Services to test stable and canary

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-stable
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
    track: stable
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-canary
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
    track: canary
  ports:
    - port: 80
      targetPort: 8080
~~~

For both Services to have endpoints, **two real Deployments must set matching `app` and `track` labels** on their Pod templates with distinct stable/canary image digests per release. This is an **illustrative** Service snippet, not a substitute for full Deployment manifests.

Two Services allow separate synthetic smoke tests per track; they do not split public traffic 95/5 without an upstream controller/route. With Kubernetes Gateway API, some implementations support `HTTPRoute.backendRefs.weight`; verify cluster controller and version. Other ingress/service meshes use their own official configs.

### 9.4. Every entry path matters

A 5% canary via an HTTP Gateway does not govern bypass paths such as:

- Batch workers/CronJobs running the new version at 100%.
- Message consumers reading from a shared queue.
- Internal callers hitting PodIPs directly or via another Service.
- Background jobs and webhooks.
- Caches/shared database messages processed by both versions.
- Admin/debug APIs or gRPC/streaming paths outside edge routing.

Inventory and govern **all actual flows**. A network library patch might only trigger on a worker path, never on the frontend route.

## 10. Argo Rollouts and progressive delivery controllers

### 10.1. Argo Rollouts is not built into Deployment

Argo Rollouts is an **add-on controller and CRD**. It supports steps like `setWeight`, `pause`, and provider-specific traffic routing/analysis integrations. Before adopting:

1. Verify the CRD/controller is installed and healthy.
2. Inspect version and RBAC permissions to update Services/routes.
3. Verify the traffic router supports `stableService` and `canaryService`.
4. Connect the metrics provider; test queries and error/failure behavior.
5. Configure automatic abort thresholds and manual approvals appropriately.

### 10.2. Illustrative Rollout YAML

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  replicas: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - containerPort: 8080
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause: {duration: 5m}
        - setWeight: 25
        - pause: {duration: 10m}
        - setWeight: 50
        - pause: {}
~~~

This snippet **omits `trafficRouting` and `AnalysisTemplate`**, so canary weight **only approximates by replica ratio**; never treat it as a guaranteed request percentage. Probes, security contexts, and resource limits were omitted to illustrate the CRD and must be added before running. Apply only on a lab cluster with a compatible Argo Rollouts controller; never apply verbatim to production namespaces.

### 10.3. Accurate request-level traffic routing needs multiple pieces

A request-measured canary requires:

- Stable Service and Canary Service.
- Ingress, Gateway API, service mesh, or routing provider supporting weighted traffic.
- Controller permissions to update routes and query metrics.
- Cohort/session partitioning when behavior is stateful.
- Metric queries per release track and time window, plus hard-gate security tests.
- An `abort` path returning routes to stable **safely**—distinct from already-written data.

Even with a controller configured to weight 5%, observed request shares can diverge due to small samples and long-lived sessions. Verify via per-track telemetry rather than relying solely on CRD spec.

### 10.4. Conditional gates

~~~text
Gate 0: source + artifact + signature + admission PASS
Gate 1: synthetic requests/negative security tests PASS
Gate 2: 5% cohort for sufficient observation, no hard fail
Gate 3: 25% traffic, stable/canary SLI comparison PASS
Gate 4: 50% traffic, error-budget and resource budget PASS
Gate 5: promote 100%; fleet-wide digest verification

At any gate:
  unauthorized data access -> ABORT and contain
  untrusted image/policy drift -> ABORT
  high error/latency regression -> PAUSE/ABORT
  sample too small -> HOLD/INCONCLUSIVE, not PASS
~~~

Percentages and durations are **learning values**, not default SLOs. Choose them based on risk, traffic, impact, owners, and security requirements.

## 11. Canary metrics, basic statistics, and security gates

### 11.1. Signal matrix

| Layer | Signals | Question |
|---|---|---|
| Rollout | updated/ready/available Pods, revision, events | Did the controller deploy and progress? |
| Functional | success, 5xx, timeouts, retries | Any per-endpoint or per-client regression? |
| Performance | p50/p95/p99 latency, CPU, memory, OOM, throttling | Did real load spike abnormally? |
| Capacity | queue lag, DB connections, HPA backlog, node scheduling | Is surge/scale hitting headroom limits? |
| Business | checkout/order success, duplicate writes | Does HTTP success reflect valid transactions? |
| Security | authz negative tests, secret leaks, runtime policies, TLS | Did boundaries widen post-patch? |
| Remediation | Pod `imageID`/digest, SBOM/CVE applicability | Do any Pods still run the vulnerable artifact? |
| Data | schema migration, queue compatibility, idempotency | Is old/new coexistence safe? |

### 11.2. Baselines and sample sizes

A canary serving five successful requests **does not prove** the patch is safe. Compare against stable over the same time window and matching route/tenant class; ensure sufficient sample size, representative real/peak traffic, defined error budgets, and hard security gates.

Decisions fall into three states: `PASS`, `FAIL`, or **`INCONCLUSIVE`**. Missing metrics or tiny samples require HOLD/ESCALATE—never auto-pass.

### 11.3. Sample 5xx calculation

~~~text
Stable:
  Requests: 18000
  5xx:         36
  Ratio: 36/18000 = 0.20%

Canary:
  Requests: 1000
  5xx:        15
  Ratio: 15/1000 = 1.50%

Absolute increase: 1.30 percentage points
Relative multiple: 7.5x
~~~

This is an illustrative calculation, **not** a complete statistical test; confidence intervals, sample bias, route mix, workload mix, upstream health, and duration still apply. If an agreed hard guardrail trips, pause/abort per runbook immediately.

### 11.4. Security is usually a hard gate

Do not wait for "10,000 requests" upon detecting:

- Tenant A reading tenant B's data.
- Pod using an unapproved IAM principal/ServiceAccount or `securityContext`.
- Image digest/signature/provenance mismatching the patched build.
- Unexpected tokens/secrets/PII in logs or egress.
- NetworkPolicy opened to broad CIDRs or TLS validation disabled.
- Admission bypass or policy-violating host mounts/sockets.

Negative tests must use authorized synthetic identities and resources—never probe production customer data.

### 11.5. Metric labels must not cause cardinality explosions

Label metrics with `service`, shortened `version`/digest, `route`, `status`, and `environment`; avoid attaching raw JWTs, emails, user IDs, full URLs/queries, or Pod UIDs to every application metric, which explodes cardinality and leaks data. Pod UIDs and image digests belong in separate inventories/logs for correlation.

## 12. DB/schema, queues, and feature flags while two versions coexist

### 12.1. Expand → migrate → contract

Suppose the application renames `customer_name` to `customer_display_name`:

1. **Expand:** add the new field/column while retaining the old one.
2. **Readers:** new version reads both; old version continues reading the old field.
3. **Backfill:** migrate historical data in checkpointed batches.
4. **Dual write/read** (where needed): handle conflicts, idempotency, and eventual consistency.
5. **Canary:** keep old and new accessing valid schema safely.
6. **Promote:** verify all consumers/readers updated.
7. **Contract:** drop the old field only after zero callers remain and a recovery plan exists.

Never run destructive schema migrations while the old build still depends on the field. Audit data migrations separately from Pod rollouts.

### 12.2. Binary rollback does not revert data

`kubectl rollout undo` reverts the Deployment Pod template to a retained revision, yet **does not roll back** database schemas, written records, message formats, caches, object mutations, certificate/key rotations, or external API side effects. Those require designed backup/compensation/forward-fix procedures.

### 12.3. Queue consumers and idempotency

During a canary, multiple consumers share queues and receive job ratios totally unlike HTTP traffic weights. Jobs may retry or redeliver; use idempotency keys, deduplication, event schema compatibility, DLQs, and lag monitoring. Never equate a 5% HTTP Gateway split with 5% of queue jobs.

### 12.4. Feature flags differ from patching vulnerabilities

Disabling an exploitable feature can serve as a temporary mitigation, yet does not remove the vulnerable package from the image. Pair kill switches with audits/expiries while continuing artifact rebuild/triage/verification. Feature flags also cannot mitigate kernel/base-image CVEs.

## 13. HPA, PDB, capacity, and placement during rollout

### 13.1. Horizontal Pod Autoscaler

HPA adjusts `replicas` from metrics, meaning stable/canary Pod counts and surge needs shift under load. Verify HPA targets, min/max replicas, metrics, CPU requests, autoscaling lag, and whether controllers conflict with manual scaling. HPA **does not control exact HTTP request percentages** sent to a canary.

### 13.2. PodDisruptionBudget

PDB restricts certain voluntary evictions via the **Eviction API** (such as `kubectl drain`), **not Deployment rolling upgrades directly**. Deployments use `maxSurge` and `maxUnavailable`; never rely on a PDB as proof a rollout will always preserve minimum availability.

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: orders-api
~~~

With 6 replicas, this PDB sets a minimum of 5 available Pods for Eviction-API-governed disruptions. PDBs do not stop arbitrary Pod deletions, node crashes, or application rollouts; avoid overlapping PDB selectors on the same Pod.

### 13.3. Topology and placement

If all 6 Pods land on one node, a single node failure takes out the whole service regardless of `maxUnavailable=0`. Use topology spread constraints/anti-affinity, failure zones, and node pools per SLO—keeping in mind overly strict rules can leave new Pods Pending. Measure capacity headroom, scheduling, and topology availability pre-rollout.

### 13.4. Resources and terminating Pods

`maxSurge: 1` needs capacity for one extra Pod, yet terminating old Pods, image pulls/decompression, sidecars, storage initialization, security agents, and CPU throttling consume extra headroom. Track quotas, ephemeral storage, memory requests, registry bandwidth, and node utilization. Never treat the `maxSurge` formula as a hard ceiling on resources or terminating Pods.

### 13.5. Single-replica services

`replicas=1` with surge `1` can overlap Pods briefly. However, apps with exclusive volume locks, singleton DB writers, or single-instance licenses cannot run old and new concurrently. Where architecture forbids overlap, use `Recreate`/maintenance windows, active/passive failover, or redesign—never claim zero downtime from YAML alone.

## 14. Not every workload uses a Deployment

### 14.1. StatefulSet

StatefulSets carry stable identities, persistent volumes, and distinct rollout ordering/partition semantics. Updating DBs/brokers requires ensuring quorum, leadership handoffs, backups, protocol/schema compatibility, and replication lag checks. Rolling back the image does not roll back data.

### 14.2. DaemonSet

DaemonSets run CNI, storage, log collectors, or security sensors across nodes. Rolling a DaemonSet requires verifying node coverage, security agent continuity, kernel/CRI compatibility, network paths, and vendor-documented rollbacks. A broken CNI update can take down the entire cluster rather than just one service.

### 14.3. CronJob/Job

Updating a Deployment does not update CronJobs or existing Jobs. Running Jobs typically do not switch images mid-flight. Locate every workload using the affected digest and decide which Jobs can finish, retry, checkpoint, or safely recreate without causing duplicate side effects.

### 14.4. Host/kernel/CRI patches differ from image patches

If the CVE lies in the host kernel, container runtime, or CNI, rebuilding app images does not fix it. Node remediation requires:

1. Patching a canary node and recording OS/runtime/node image versions.
2. Cordoning/draining via the **Eviction API** as appropriate, respecting PDBs and storage policies.
3. Ensuring capacity for rescheduled Pods across failure zones.
4. Verifying workload and node-agent health on patched nodes.
5. Confirming old vulnerable nodes are replaced/isolated.

Never run `kubectl drain` or restart production nodes just to practice. Control-plane/add-on upgrades need dedicated playbooks.

## 15. Security verification gates before, during, and after each rollout wave

### 15.1. Pre-deploy: artifact, policy, and runtime intent

| Gate | Positive evidence | Negative evidence |
|---|---|---|
| Image digest | Target digest matches signature, SBOM, and provenance | Non-allowlisted artifact rejected |
| Vulnerability remediation | Finding triaged and patched in exact dependency/OS layer | Old affected digest blocked from promotion |
| Pod security | Non-root, seccomp, dropped capabilities per baseline | Out-of-scope `privileged`/`hostPath`/mounts blocked |
| Workload identity | Exact KSA, token audience, and cloud principal | Foreign KSA denied protected resources |
| Network | Connects only to approved peers/ports | Cross-namespace/external egress DENIED |
| Secrets | Runtime injection, rotation, zero log leaks | Old/revoked credentials rejected |
| Admission | Policy controller sees valid digest + config | Unsigned/invalid images rejected |

### 15.2. During canary: protecting live traffic

- Never send production requests before internal synthetic tests pass.
- Use synthetic tenants for positive/negative authorization tests and inspect audit logs.
- Check TLS validation, gateway auth, WAF/mesh rules, and canary release identity tagging.
- Verify canary Pod `imageID`, node architecture, `securityContext`, and IAM principal.
- Monitor egress, unexpected `exec`/child processes, secret access, and network anomalies.
- On any security hard-gate failure, halt immediately without waiting for larger sample sizes.

### 15.3. Post-promotion: full-scope inventory

"Deployment 6/6 Available" does not prove:

- Old ReplicaSets scaled to 0 Pods.
- Standalone Pods, Jobs/CronJobs, DaemonSets, StatefulSets, or other node pools stopped running the affected image.
- Sidecars/init containers carry no vulnerable dependencies.
- Platform-specific manifests/`imageID`s match targets across every OS/arch.
- Canary routes, headers, or feature-flag overrides were cleaned up.
- Legacy workloads in other namespaces/clusters/regions were inventoried.

Do not purge old artifacts or forensic evidence prematurely while audits are needed; applying deny-deploy/quarantine to vulnerable digests is often better than immediate deletion. Close tickets only when remediation scope, exceptions, and owners are explicitly documented.

### 15.4. Never exploit production to verify a CVE

Rely on dependency version proof, vendor advisories, build attestations, static/dynamic tests in authorized labs, scanners, and runtime digest inventories. For RCE/auth-bypass/deserialization flaws, never fire test exploits at production. If a PoC is necessary, use an isolated sandbox with synthetic data.

## 16. Observing Deployments, ReplicaSets, and running digests

### 16.1. Read-only commands

~~~bash
kubectl -n rollout-lab get deploy orders-api -o wide
kubectl -n rollout-lab describe deployment orders-api
kubectl -n rollout-lab get replicaset -l app=orders-api -o wide
kubectl -n rollout-lab get pods -l app=orders-api -o wide
kubectl -n rollout-lab rollout history deployment/orders-api
kubectl -n rollout-lab rollout status deployment/orders-api --watch=false
kubectl -n rollout-lab get events --sort-by=.metadata.creationTimestamp
~~~

`rollout status --watch=false` captures a point-in-time snapshot and proves neither SLOs nor security. With multiple back-to-back rollouts, pass `--revision=N` if your `kubectl` version supports it to avoid mixing two releases.

### 16.2. Desired image differs from observed `imageID`

~~~bash
# Desired Pod template; does not prove what Pods currently run:
kubectl -n rollout-lab get deployment/orders-api \
  -o jsonpath='{.spec.template.spec.containers[0].image}'

# Per-Pod/container runtime evidence:
kubectl -n rollout-lab get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
~~~

`status.containerStatuses[*].imageID` varies in representation across CRI/containerd/providers. With multi-architecture OCI images, index digests and platform manifest digests can differ. Reconcile against the release index/manifest, registry, and node OS/arch rather than blindly string-comparing. If Pods run sidecars or init containers, inspect **every** container rather than index `0` alone.

### 16.3. Evidence template

~~~text
change_id:          CHG-EXAMPLE-124
environment:        production
cluster_namespace:  <approved context>
deployment_rev:     <number>
approved_image:     sha256:<index digest>
observed_image_ids: <per-Pod/per-container list>
old_digest_found:   YES | NO | UNKNOWN
rollout_status:     PASS | FAIL | INCONCLUSIVE
security_gates:     <test IDs, outcomes>
canary_metrics:     <dashboard and time window>
exceptions:         <owner/expiry>
closure_owner:      <authorized reviewer>
~~~

Redact logs/evidence; never copy Kubernetes Secrets, JWTs, cloud tokens, or customer payloads into tickets.

## 17. CI/CD, GitOps, and permissions during remediation

### 17.1. Controlled delivery path

~~~text
Source patch PR -> trusted build -> immutable image digest
    -> SBOM + scan/triage + signature/provenance
    -> sandbox integration/security tests
    -> GitOps manifest PR + admission/policy review
    -> canary or rolling rollout
    -> functional/security/SLO gates
    -> promote or abort
    -> observed Pod digest inventory
    -> old image deployment prevention + finding closure
~~~

### 17.2. Separation of roles

| Role | Should do | Should not inherently hold |
|---|---|---|
| CI Builder | Rebuild, attest, sign, push to scoped repo | Read production data / IAM admin |
| Release controller | Update workloads, routes, read metrics | Unrestricted `cluster-admin` |
| Security reviewer | Verify signatures, CVE applicability, admission | Bypass gates outside change process |
| SRE | Observe, pause, abort, roll back per runbook | Write secrets or edit registry tags unaudited |
| Application owner | Schema, business tests, feature flags | Arbitrarily alter node kernel/CNI |

### 17.3. GitOps and emergency changes

`kubectl rollout undo` can be overwritten by GitOps controllers restoring the desired manifest with the faulty version. In emergencies:

1. Identify the source-of-truth controller (Argo CD/Flux/Helm/operator).
2. Following emergency change procedures, commit the rollback/hotfix or temporarily pause reconciliation if authorized.
3. Reconcile before/after revisions/digests, recording approver and incident ID.
4. Once stable, align desired manifests with the cluster and verify automation will not redeploy the affected image.
5. Check data migrations and old-vulnerable-image policies before rolling back.

### 17.4. A green CI check is not enough

CI validates only tests executed in that environment. Release approval also requires Platform/SRE/Security/Data owners reviewing networking, IAM, capacity, persistent storage, and incident impact. Never collapse everything into one "CI passed" button to close remediation tickets.

## 18. Safe rollback: fixing new failures without restoring old vulnerabilities

### 18.1. Why isn't `rollout undo` a universal fix?

Kubernetes can revert to an old revision's Pod template, yet that revision may:

- Still carry the original CVE—potentially one under active exploitation.
- Be incompatible with migrated schema/data formats.
- Rely on revoked secrets or certificates.
- Fail current admission policies.
- Use a mutable tag no longer pointing to the original bytes.
- Lack registry pull permissions or reference a deleted/quarantined artifact.

Define a **safe rollback target** before deploying. Without one, prefer **forward-fixes/hotfixes and containment** over rollbacks that re-expose vulnerabilities.

### 18.2. Decision matrix

| Situation | Preferred action | Checks |
|---|---|---|
| Minor canary regression; stable **has no critical vulnerabilities** | Keep stable, abort canary, fix and retry | Stable digest/permissions remain approved |
| Canary regression; stable carries **actively exploited critical RCE** | Contain/throttle traffic, hotfix or approved mitigation; never blind undo | Incident commander and risk owner approval |
| New build breaks schema backward compatibility | Halt rollout, execute data recovery/forward-fix plan | Backup/restore/compensation readiness |
| Canary image signature/identity wrong | Halt routing and isolate artifact/release | Signature/policy/audit evidence |
| Rollout stalled by `ImagePullBackOff` | Fix registry/auth/artifact availability; never disable image verification | Kube events, exact image digest |
| Capacity-driven SLO regression | Pause, add capacity/quota via change approval, retest | Never loosen IAM/Pod privileges |
| Authz bypass in canary | Abort immediately, preserve evidence, assess data exposure | Negative test DENYs again |
| Stable is old publicly reachable build | Block exploit path/shrink scope and ship safe fix rapidly | Time-to-remediate and residual risk |

### 18.3. Kubernetes rollback commands in **sandbox**

~~~bash
# READ-ONLY: inspect prior revisions:
kubectl -n rollout-lab rollout history deployment/orders-api

# READ-ONLY: inspect a specific revision's template if retained:
kubectl -n rollout-lab rollout history deployment/orders-api --revision=2

# MUTATING: use in lab only after confirming target safety:
kubectl -n rollout-lab rollout undo deployment/orders-api --to-revision=2

# READ-ONLY: verify after undo:
kubectl -n rollout-lab rollout status deployment/orders-api --timeout=5m
kubectl -n rollout-lab get pods -l app=orders-api -o wide
~~~

Revision `2` is an example only. Revisions may be pruned by `revisionHistoryLimit` or managed differently by GitOps/controllers. `rollout undo` also **does not** automatically revert canary traffic routing controlled outside the Deployment.

### 18.4. Rollback is a new release needing verification

After undo/abort:

- Inspect observed `imageID`s and ReplicaSets—not just `rollout status`.
- Verify routers shifted all traffic back to the safe target with zero stray canary requests.
- Verify schema, queue, cache, secret, and IAM compatibility.
- Verify SLOs, negative security tests, and audit logs.
- Sync GitOps desired state and invalidate the faulty artifact in the release pipeline.
- Record residual vulnerabilities if emergency continuity forced restoring an old image.

### 18.5. Never delete evidence to "clean up an incident"

Retain release artifacts, SBOMs, provenance, Pod/ReplicaSet event snapshots, canary metrics, audit trails, and data migration logs per retention policy. If a data breach occurred, restrict forensic evidence access and redact secrets. Decide on quarantining/deleting registry tags/digests only after investigation.

## 19. Time-phased post-deployment acceptance workflow

### 19.1. Milestones

**T0 — Pre-rollout:** Lock finding scope, affected workload inventory, release manifest/digest, security baseline, baseline SLOs, and rollback plan.

**T1 — First canary Pod Ready:** Verify `imageID`, config, ServiceAccount, seccomp/privileges, NetworkPolicy, synthetic smoke, and negative tests.

**T2 — Canary traffic:** Compare canary/stable metrics by matching request class; watch errors, log/egress/identity anomalies; hold if samples are insufficient.

**T3 — Promote:** Verify rollout revision/routes and all traffic-serving Pods.

**T4 — Fleet sweep:** Locate any remaining Deployment/DaemonSet/StatefulSet/Job/CronJob/standalone Pod/node holding the old artifact or vulnerability.

**T5 — Observation window:** Monitor over a defined interval covering background tasks, peak load, and scheduled jobs.

**T6 — Closure:** Archive evidence, exceptions, owners, remaining risk acceptances, and safeguards preventing redeployment of old artifacts.

### 19.2. Post-deploy verification matrix

| Question | Verification method | PASS when |
|---|---|---|
| Are workloads using the right fix? | Target digest + Pod/container `imageID` + platform | Every workload in scope runs approved artifacts |
| Are Pods serving stably? | Available/Ready, restarts, events, SLOs | No stalled rollouts or critical regressions |
| Was the vulnerability remediated? | Advisory, dependency version, SBOM, scan, sandbox regression | Evidence matches CVE and workload |
| Did security posture hold? | Admission policy, Pod spec, runtime inspection | Zero privileged/KSA/network drift |
| Do auth policies behave right? | Positive and negative authn/authz tests | Zero unauthorized access |
| Are secrets/identities intact? | Secret rotation, cloud IAM audit, logs | No stale credentials or out-of-scope principals |
| Is data compatible? | Migration status, backfill, errors, idempotency | Zero corruption/duplicate writes |
| Are old workloads gone? | All resource kinds, clusters, nodes, registry policy | Affected digest absent where remediation required |
| Is rollback/forward-fix ready? | Revision/digest inventory, data strategy | Recovery path verified |
| Does monitoring remain active? | Alert firing tests, dashboards/retention | Late regressions detectable |

### 19.3. Verdict states

- **PASS:** complete evidence, exact scope, zero security/SLO gate violations.
- **FAIL:** evidence of critical failure or incomplete rollout; stop/contain.
- **INCONCLUSIVE:** missing telemetry, low traffic, dropped logs, un-inventoried nodes; keep ticket open with owner and due date.
- **EXCEPTION:** authorized risk acceptance bounded in scope and time; never masquerading as PASS.

### 19.4. Low-volume canaries

In low-traffic systems, 5% traffic may take too long to exercise rare routes. Increase traffic gradually in controlled steps, run synthetic tests/tenant cohorts, rehearse in staging under synthetic load, or stage rollouts by namespace/region. Never truncate verification and assume safety from a handful of health probes.

## 20. Post-deployment observability and alerting criteria

### 20.1. Alert classes

| Alert | Source | Action |
|---|---|---|
| Rollout stalled | Deployment conditions/events | Pause, inspect scheduling/pulls/probes |
| New digest mismatches release | Pod `imageID`/inventory | Contain/reconcile exact artifact |
| Canary 5xx/p95 breaches guardrail | Per-version/route metrics | Hold/abort per SLO |
| Restart/OOM spike | Kubelet/runtime metrics | Inspect resources/app; avoid blind mass kills |
| Authz DENY flips to ALLOW | Synthetic security tests/audit | Critical abort, incident response |
| Cloud IAM principal drift | Cloud audit/KSA mapping | Revoke/quarantine and investigate |
| Unexpected egress/host access | CNI/EDR/runtime logs | Contain per network/runtime policy |
| Old CVE digest still serving | Fleet inventory/scan | Continue remediation, block redeploy |
| Argo analysis unavailable | Analysis provider/controller | Hold; never blind auto-promote |
| GitOps drift after rollback | Git desired vs. observed | Align desired; avoid redeploying broken build |

### 20.2. Illustrative thresholds — not default SLOs

~~~text
Release gates (SAMPLE ONLY):
  required_canary_requests:   >= 1000 relevant customer requests
  error_guardrail:            canary 5xx <= approved stable baseline + margin
  latency_guardrail:          p95 within approved tolerance
  restarts:                   no unexpected crash loop
  security_negative_tests:    100% expected DENY
  identity_drift:             0 unauthorized principals
  image_drift:                0 unexpected digests
  data_integrity:             0 known corruption/duplicate writes

If insufficient samples / missing observability:
  HOLD + page owner; do not mark PASS.
~~~

The 1,000 count is an example without universal statistical validity; calculate thresholds from baseline error rates, minimum detectable change, and impact. Never loosen guardrails mid-canary just to force promotion.

### 20.3. When is manual approval warranted?

Especially consider manual gates when:

- Patching an actively exploited public-facing RCE.
- Modifying TLS/crypto/auth middleware or service identities.
- Executing DB migrations or hard-to-reverse external side effects.
- Running canaries against financial/PII/sensitive tenant data.
- Rolling out node kernel/CRI/CNI or shared admission policy changes.
- Rolling back would reintroduce a confirmed critical vulnerability.

Accountable human gates complement—rather than replace—automated evidence.

## 21. Runbook when canary fails, rollout stalls, or the flaw persists

### 21.1. Incident identification

| Type | Symptoms | What to protect |
|---|---|---|
| Canary functional regression | Degraded 5xx/p95/business metrics | Availability, customer transactions |
| Security regression | Authz bypass, secret leak, IAM/NetworkPolicy drift | Data boundaries, credentials, audits |
| Rollout stall | `ProgressDeadlineExceeded`, `ImagePullBackOff`, `Pending` | Capacity, baseline availability |
| Incomplete remediation | Affected digest remains on Pods/Jobs/regions | Vulnerability exposure time |
| Node patch disruption | `NodeNotReady`, storage/network agent failures | Scheduling, cluster availability |
| Reconciliation drift | GitOps reintroduces faulty digest | Desired vs. observed state |
| Unsafe rollback | Old revision vulnerable or schema-incompatible | Prevent CVE reintroduction/data loss |

### 21.2. Response sequence

1. **Freeze promotion:** halt traffic/update progression in the controller; record revision/weight/route and incident start time.
2. **Triage severity:** security hard fail, PII exposure, SLO budget, node outage, or missing metrics? Assign incident commander/owner.
3. **Preserve evidence:** image digests, source provenance, Pod UIDs/nodes, admission verdicts, routing state, canary metrics, Kube events, data migration logs, and audit trails.
4. **Contain:** shift traffic off canary, isolate workloads/egress, or revoke credentials per playbook while shielding stable users.
5. **Choose rollback vs. forward-fix:** verify whether stable is vulnerable; if so, prioritize mitigation + rapid hotfix rather than reverting to exploitable state.
6. **Fix root cause:** registry/auth/Pod scheduling/probe resources, app bugs, IAM, image patches, or schemas.
7. **Verify safety:** smoke/negative tests, readiness, actual `imageID`, policies, routes, and business consistency.
8. **Resume carefully:** restart canary only after approvals, sufficient telemetry, and passing hard gates.
9. **Selective cleanup:** remove old canary routes/feature flags while retaining forensic artifacts per retention rules.
10. **Postmortem:** root cause, time-to-detect/contain, blast radius, affected image inventory, and action items.

### 21.3. Sample incident decision record

~~~text
incident_id:       INC-EXAMPLE-89
detected_at_utc:   <RFC3339>
release_change_id: <approved ID>
service_scope:     <clusters/namespaces/kinds>
target_digest:     sha256:<approved value>
old_digest:        sha256:<previous value>
revision:          <observed>
traffic_weight:    <desired and observed>
affected_pods:     <UID/node list>
finding:           <CVE/config/security regression>
metrics_window:    <reference>
security_evidence: <redacted logs/test IDs>
data_migration:    <status/reversibility>
safe_rollback:     YES | NO | UNKNOWN
containment:       <owner/actions>
decision:          PAUSE | ABORT | ROLLBACK | FORWARD_FIX
follow_up:         <owner/date>
~~~

Never include Secrets, kubeconfigs, tokens, full customer request payloads, or compromised private keys in the record.

### 21.4. When no safe rollback exists

If stable carries a critical CVE or data migrations broke backward compatibility, the organization may:

- Temporarily restrict entry points, block the vulnerable route, or enter controlled maintenance mode.
- Lock down risky IAM/egress/features, minimizing privileges while building a hotfix.
- Deploy a **forward-fix** using a newly verified digest.
- Shift traffic to another environment already running a safe fix.
- Execute data restoration/compensation per DR plan if required.

These are incident/risk-management decisions—never automatic mandates to loosen permissions just to keep systems "up."

## 22. Real-world traps making "deploy green" untrustworthy

### 22.1. Mutable tags and image pull policies

A tag like `latest` or `release-current` can resolve to different artifacts across time and node caches. `imagePullPolicy: Always` is not an image verification policy and does not clear CVEs across workloads. Use immutable digests, update Pod templates, and verify runtime `imageID`s and artifact provenance.

### 22.2. Rollout success ignores sidecars

Patching a library in the application container may leave a vulnerable sidecar, init container, or security agent untouched. Inventory every image in the Pod; one Pod holds multiple containers and distinct `imageID`s. Fixing one container does not prove the Pod is CVE-free.

### 22.3. HPA shifts canary ratios uncontrollably

If 1 canary / 19 stable Pods are created manually, HPA scaling stable down or canary up shifts endpoint ratios. Long-lived connections also skew traffic shares. To guarantee 5% of requests/users, use weighted/cohort routing with observability instead of replica ratios.

### 22.4. Shallow readiness probes

`/healthz` returning 200 when the process starts—before auth dependencies, cache/schema warmups, or TLS trust initialize—marks Pods Ready and completes rollouts even as real requests fail. Design readiness, startup, and synthetic tests representing real flows.

### 22.5. Registry/CI outages mid-release

Canary Pods pulled the image, yet later scaling hits `ImagePullBackOff` because a tag was deleted, IAM expired, or registry rate limits tripped. Never disable signature verification or open registry permissions wide to fix it. Preserve artifact availability, OCI digest immutability, and approved mirrors.

### 22.6. Pipeline passes CVEs due to stale scanner DB

Scanners may lag behind new vulnerability feeds. Re-scan stored images when advisories update, cross-check vendor advisories/SBOM dependency inventories, and track reintroduced vulnerabilities. "Zero findings" is a point-in-time/tool-coverage observation, not permanent proof.

### 22.7. Overlooking other namespaces/clusters/regions

The primary Deployment moved to the new digest while a DR cluster, CronJob, DaemonSet, or public test endpoint still runs the old image. Closure requires explicit fleet scope, cross-cluster inventory queries, and owner/expiry-backed exceptions.

### 22.8. Rollback recreates an actively exploited build

During an RCE CVE remediation, reverting to the old image reopens the attack path. Balance exploit exposure against business continuity, favoring containment + safe hotfix/forward-fix when no safe prior image exists.

### 22.9. Leaving canary routes active post-promotion

Traffic routers still route header/cookie/tenant cohorts to test tracks, or GitOps manifests leave canary Services behind. Inspect effective routes, DNS/proxy caches, Service selectors, and cleanup controllers. Never assume canary traffic stopped solely because the canary ReplicaSet scaled to zero.

### 22.10. Canary passes during off-peak hours

Latency spikes, HPA thrashing, queue lag, and DB lock contention often surface only at peak load. Observation windows must span representative business load or run equivalent synthetic load in sandboxes. Ten quiet off-peak minutes do not assure long-term stability.

## 23. Safe practice labs (Labs A–N)

> **Lab rules:** All exercises use **sandbox namespaces/clusters**, fictional images/digests, synthetic traffic, and non-sensitive resources. Never scan or exploit production. Commands containing `apply`, `set image`, `rollout undo`, `drain`, or routing edits are **mutating commands**; run only against authorized lab resources or treat as tabletop—never run against production. Without a cluster, complete labs via decision tables, manifest reviews, and expected outcomes; record `NOT EXECUTED` rather than pretending tests ran.

### Lab A — From CVE to remediation scope

**Context:** A CVE affects base image digest `sha256:OLD`. Five workloads exist:

| Workload | Kind | Observed digest | Reviewed? |
|---|---|---|---|
| orders-api | Deployment, cluster A | `sha256:NEW` | Yes |
| export-job | CronJob, cluster A | `sha256:OLD` | No |
| batch-reports | Running Job | `sha256:OLD` | No |
| orders-api | Deployment, DR cluster B | `sha256:OLD` | No |
| legacy-sidecar | Sidecar in Pod | `sha256:OLD` | No |

**Tasks:**

1. Explain why `orders-api` 6/6 Ready cannot close the finding.
2. Identify owners and remediation actions for each resource kind.
3. Distinguish "desired digest in manifest" from "observed `imageID` on Pod."
4. Design queries/inventories covering namespaces/clusters and init/sidecar containers.
5. Define closure criteria leaving zero affected **running workloads** without approved exceptions.

**Answer:** Incomplete; CronJob, running Job, DR Deployment, and sidecar still hold the old digest. Active Jobs need checkpoint/retry/idempotency decisions; updating a CronJob does not swap images in already-created Jobs. Never look at one Deployment alone.

### Lab B — Pre-rollout artifact gate

**Synthetic context:**

~~~text
Release X:
  source reviewed: YES
  digest pinned: YES
  SBOM: YES
  signature valid: YES
  signer matches trusted CI identity: YES
  scanner CVE fixed: YES
  security negative tests: PASS

Release Y:
  source reviewed: YES
  digest pinned: NO, uses mutable tag
  SBOM: UNKNOWN
  signature valid: YES (for a different digest)
  signer matches trusted CI identity: NO
  scanner CVE fixed: UNKNOWN
  security negative tests: NOT RUN
~~~

**Tasks:**

1. Select which release qualifies to enter canary.
2. List missing evidence for Y.
3. Explain why a valid signature on a different digest grants zero trust to Y.
4. Distinguish scanner "CVE not found" from proving runtime replaced images.
5. Author a release manifest recording source commit, digest, SBOM, and approver.

**Answer:** X may proceed if runtime/capacity/compatibility gates pass; Y must HOLD/FAIL and never enter canary. Never force Y through by disabling signatures/admission.

### Lab C — Calculating `maxSurge` and `maxUnavailable`

Given 4 configurations:

| Case | Replicas | maxSurge | maxUnavailable |
|---|---:|---:|---:|
| A | 10 | 25% | 25% |
| B | 6 | 1 | 0 |
| C | 3 | 0 | 33% |
| D | 1 | 1 | 0 |

**Tasks:**

1. Compute max non-terminating Pods and min available under rolling constraints.
2. Identify any invalid or non-progressing configuration.
3. Explain why terminating Pods can push resource usage above nominal math.
4. For B, what quota/node capacity checks are needed pre-rollout?
5. If a node dies mid-rollout, does the formula guarantee availability?

**Guided answer:** A: surge = `ceil(2.5) = 3`, unavailable = `floor(2.5) = 2`, nominal max = 13 / min available = 8. B: max = 7 / min = 6 under healthy conditions. C: `floor(3 × 0.33) = 0`; both surge and unavailable equal 0, making this RollingUpdate configuration **invalid**. D can overlap up to 2 Pods / min = 1, yet does not guarantee zero downtime due to app/state/network behavior. Unplanned node failures can still break availability.

### Lab D — Reviewing Deployment YAML before rolling update

Use the Section 7 manifest as reading material; **do not apply verbatim**.

**Tasks:**

1. List namespace, KSA, app labels, container name, and digest placeholder.
2. Explain `minReadySeconds`, `progressDeadlineSeconds`, and the three probes.
3. Evaluate `runAsNonRoot`, `RuntimeDefault` seccomp, dropped capabilities, and read-only rootfs.
4. List missing prerequisites required for Pods to actually start.
5. Explain why `progressDeadlineSeconds` does not auto-rollback.
6. In a lab cluster, non-persisting validation commands can be run:

~~~bash
# Replace placeholders and manifest path with files prepared in your lab.
kubectl -n rollout-lab apply --dry-run=server -f APPROVED_LAB_MANIFEST.yaml
kubectl -n rollout-lab diff -f APPROVED_LAB_MANIFEST.yaml
~~~

**PASS:** Manifest passes schema/admission, diffs are reviewed with zero policy bypasses; without a cluster/admission setup, record `NOT TESTED`. `kubectl diff` exiting 1 indicates differences, not necessarily a validation error.

### Lab E — Readiness and graceful termination

**Context:** App startup takes 80 seconds; `/live` returns HTTP 200 after 3 seconds before DB pool/cache initialization finishes; streaming requests last up to 25 seconds.

**Tasks:**

1. Design `startupProbe` covering the startup window so readiness only passes when safe to serve.
2. Prevent liveness from restarting Pods at second 15 during normal startup.
3. Choose termination grace sufficient for draining plus measured headroom.
4. Verify idempotency for retried requests.
5. Describe expected behavior as a Pod enters `Terminating` and EndpointSlices update.

**Answer:** Example `startupProbe` with `periodSeconds: 5` and `failureThreshold: 24` gives ~120s; readiness reflects required app dependencies; liveness avoids shared DB outages. Measure drain/grace times rather than guessing one number for every system.

### Lab F — Approximate vs. traffic-weighted canary

**Context:** Stable has 19 Ready Pods, canary 1 Ready Pod; one Service selects both. A gRPC client opens two long-lived connections and sends nearly all requests over one connection.

**Tasks:**

1. Compute canary endpoint share: `1/20 = 5%`.
2. Can you claim 5% of requests or 5% of users?
3. To achieve 5% of HTTP requests, what routing components and telemetry are required?
4. If the 1/20 canary becomes NotReady, roughly how much canary traffic flows via the Service?
5. If HPA scales stable to 39 Pods, what does the endpoint ratio become?

**Answer:** 5% endpoints does not guarantee request share. If canary goes NotReady, zero Ready canary endpoints typically remain; at 39 stable + 1 canary, ratio ≈ 2.5%. Use weighted routing/cohorting and observability to control real blast radius.

### Lab G — Canary SLOs: PASS, FAIL, or INCONCLUSIVE?

Given three windows:

| Window | Stable customer requests | Stable 5xx | Canary requests | Canary 5xx | Security test |
|---|---:|---:|---:|---:|---|
| 1 | 18,000 | 36 | 1,000 | 15 | PASS |
| 2 | 18,000 | 36 | 6 | 0 | PASS |
| 3 | 18,000 | 36 | 2,000 | 6 | Cross-tenant DENY test **FAIL** |

**Tasks:**

1. Calculate 5xx ratios for stable/canary in each window.
2. Which window lacks sufficient sample size to conclude?
3. Which window must stop despite acceptable 5xx ratios?
4. If canary and stable receive different request classes, what further grouping is needed?
5. Design a three-state policy gate: PASS/FAIL/INCONCLUSIVE.

**Answer:** Stable 0.20%; window 1 canary 1.50% (regression to check against guardrails); window 2 is INCONCLUSIVE with only 6 requests; window 3 canary 0.30% yet **hard security failure**, requiring ABORT/CONTAIN. Never ignore hard failures because availability looks good.

### Lab H — Reconciling Docker artifact digests with Pod `imageID`

**Objective:** Distinguish image reference, tag, OCI index, and observed image manifest.

In a lab with image read permissions:

~~~bash
# Read-only: local Docker metadata, depending on pulled images.
docker image inspect APPROVED_IMAGE_REFERENCE \
  --format '{{.Id}} {{json .RepoDigests}}'

# Read-only: Pod image references and observed runtime image IDs.
kubectl -n rollout-lab get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,ID:.status.containerStatuses[0].imageID'
~~~

**Tasks:**

1. Distinguish Docker local store image ID, registry `RepoDigest`, and Pod CRI `imageID`.
2. Identify node OS/arch and OCI index/manifest mappings for multi-arch images.
3. List init/sidecar containers missed by the single-column command.
4. Explain why tag `release-current` fails as immutable evidence.
5. Design an expected vs. observed digest table per Pod.

**PASS:** Maps `Pod UID → node → container → observed imageID → approved release artifact`, avoiding false negatives caused by multi-arch digest format differences.

### Lab I — HPA, PDB, and update availability

**Context:** Deployment has 6 replicas; strategy `maxSurge=1, maxUnavailable=0`; HPA scales up to 12 replicas; PDB sets `minAvailable=5`; node quota has room for 0 additional Pods.

**Tasks:**

1. Why can the rollout stall despite `maxUnavailable=0`?
2. Does the PDB force the Deployment rolling controller to maintain `minAvailable=5`?
3. How does HPA changing desired replicas mid-rollout affect capacity math?
4. List steps to inspect quotas, affinity, events, Pending Pods, and autoscalers.
5. Propose fixing capacity in sandbox without weakening security policies.

**Answer:** Zero headroom for the surge Pod stalls rollout progress. PDB primarily governs the voluntary Eviction API rather than replacing RollingUpdate strategies. Reserve capacity/node-pool headroom and account for HPA/PDB targets.

### Lab J — Pre-promotion security negative tests

**Context:** New image patched the CVE and `/ready` passes. The team created two synthetic tenants `tenant-a-lab` and `tenant-b-lab`, plus two test object storage prefixes.

**Tasks:**

1. Test user A reading resource A → ALLOW.
2. Test user A reading resource B → DENY.
3. Test Pod with wrong KSA/cloud principal reading approved resource → DENY.
4. Test NetworkPolicy blocking egress outside allowlist → DENY.
5. Test admission rejecting a Pod with out-of-policy `privileged`/`hostPath`.
6. Confirm zero JWTs/cloud tokens or PII appear in logs.
7. Build a table with test ID, expected, observed, timestamp, and evidence owner.

**PASS:** All negative cases return DENY per policy; if a test fails to run due to tester permissions, record INCONCLUSIVE rather than claiming the system is secure. Never access real sensitive data.

### Lab K — Tabletop: rollback would restore an RCE CVE

**Fictional timeline:**

~~~text
09:00 Stable v1 running with unpatched critical RCE.
09:15 v2 patched RCE and passed supply-chain gates.
09:30 Canary v2 shows rising 5xx and DB schema incompatibility.
09:35 SRE proposes immediate "kubectl rollout undo" to v1.
09:40 Security reports indicators of exploitation against v1.
~~~

**Tasks:**

1. Why might unconditional undo be wrong?
2. What containment steps reduce exposure to the CVE endpoint?
3. How to keep the service viable while building forward-fix v2.1?
4. Which data backup/compensation/schema strategies are needed?
5. Record decision, approver, residual risk, and verification gates.

**Guided answer:** Do not automatically revert to an actively exploitable v1. Incident commander weighs availability against exposure, applies authorized mitigations/traffic restrictions, patches forward, verifies data and audits, and considers maintenance mode. If business continuity forces a rollback anyway, require explicit risk acceptance/containment/expiry—never mark security PASS.

### Lab L — Expand/contract database and rollback

**Context:** V2 adds `new_status`; V1 only understands `old_status`. A release engineer wants to drop `old_status` as soon as canary reaches 5%.

**Tasks:**

1. Draw a schema compatibility matrix for V1 and V2.
2. Design expand → readers/writers transition → backfill → contract.
3. Specify when dropping the old field is permitted.
4. Simulate rolling back binaries post-migration: what breaks?
5. Design synthetic test data with duplicate events and idempotency keys.

**PASS:** Never drop the old field while V1 still serves or remains a rollback candidate; if rollback is infeasible, document an explicit forward-only recovery plan.

### Lab M — Node patching and unattended workloads

**Context:** API base image was patched, yet a vulnerability sits in the node kernel of one node pool; meanwhile a DaemonSet agent and a CronJob still use the old digest.

**Tasks:**

1. Explain why updating the Deployment image does not fix the kernel CVE.
2. Build a plan: node canary → drain/eviction/PDB → node replacement → health verification.
3. Assess CNI/security agent DaemonSet continuity during node patching.
4. Inventory CronJob templates and existing Jobs; propose idempotent remediation.
5. Record node OS/kernel/CRI versions, Pod placement, and old-node retirement evidence.

**PASS:** Scope covers images/hosts/kinds and protects quorum; tabletop lab—never drain production nodes.

### Lab N — Capstone: complete release remediation

You own a service with 12 Pods, a Redis cache, external object storage, one CronJob, and an HPA. A base image CVE has a patch, yet the library update alters TLS behavior.

**Design tasks:**

1. Scope the finding: base images, sidecars, CronJob, DR regions, and node dependencies.
2. Build the target artifact by digest with SBOM, scan/triage, and signature/provenance.
3. Review Kubernetes `securityContext`, KSA/IAM, NetworkPolicy, probes, and resource quotas.
4. Define a RollingUpdate strategy with accurately calculated `maxSurge`/`maxUnavailable`.
5. If a 5% request canary is required, select a traffic router and method to measure observed weights.
6. Set synthetic TLS/authz tests alongside SLI/SLO thresholds, sample floors, windows, and manual gates.
7. Design stable/new schemas, cache keys, data compatibility, and rollback safety.
8. Build a Pod UID/`imageID`/cluster/node/arch reconciliation table.
9. Drill abort, conditional rollback, or forward-fix when the old CVE remains critical.
10. Execute canary → promote in an authorized sandbox, or document a tabletop execution plan.
11. Run fleet-wide queries covering Deployments, CronJobs, Jobs, sidecars, and DR clusters.
12. Author a closure report with `PASS/FAIL/INCONCLUSIVE` and exception owner/expiry.

**Required deliverables:** Change plan, manifest/revision diff, traffic map, dependency matrix, gate matrix, rollback decision tree, security test evidence, and observed artifact inventory. **Never** mark remediation complete based solely on green CI or Deployment Available.

## 24. Misconceptions that easily derail remediation

| Misconception | Reality to remember |
|---|---|
| "Scanner sees zero CVEs, so remediation is done." | Scanners only inspect artifacts per feed/coverage; confirm affected workloads run the new digest. |
| "New build pushed to registry, so cluster is patched." | Registry artifacts and Pod runtime are separate states. |
| "Updating `release-current` tag always pulls new bytes." | Mutable tags/caches/pull policies create drift; use immutable digests. |
| "`imagePullPolicy: Always` verifies image origin." | Does not replace signature/provenance policies or prove patched runtime. |
| "Deployment 6/6 Available proves everything is safe." | Availability excludes authz, CVEs, data integrity, and other scoped workloads. |
| "A `rollout restart` patches base images." | If digest is unchanged, images remain vulnerable. |
| "Updating one Deployment fixes all Jobs/DaemonSets." | CronJobs/Jobs/StatefulSets/DaemonSets and other clusters need separate inventories. |
| "Canary 1 Pod of 20 means only 5% of customers are impacted." | Only approximates endpoints; traffic/user share depends on routers, connections, and sessions. |
| "Kubernetes Service has built-in canary traffic weights." | Service selectors lack weighted request routing; use Gateway/mesh/ingress/controllers. |
| "Argo Rollouts comes preinstalled with Kubernetes." | It is an add-on controller/CRD needing separate config and lifecycle management. |
| "`setWeight: 5` always sends exactly 5% of requests." | Without a traffic router, approximates by replicas; even with a router, verify observed traffic. |
| "Argo's `pause` step automatically validates metrics." | Pause merely halts progression; analysis/metric gates require explicit config. |
| "A canary with zero errors across 5 requests passes." | Insufficient sample; must HOLD/INCONCLUSIVE. |
| "500 errors dropped, so ignore tenant authz regression." | Authz bypass is a security hard fail; halt immediately. |
| "Canary 5% has good p99, so 100% will be fine." | Load/performance is non-linear; check saturation, peaks, and capacity. |
| "`maxUnavailable: 0` guarantees zero downtime." | Readiness/draining/node failures/app semantics can still interrupt service. |
| "`maxSurge: 1` means total Pods never exceed desired + 1." | Terminating Pods may linger and consume resources beyond nominal surge. |
| "`maxSurge` and `maxUnavailable` percentages round identically." | Surge rounds up; unavailable rounds down. |
| "If `maxSurge=0`, `maxUnavailable` can also be `0`." | Both zero is an invalid RollingUpdate configuration. |
| "`progressDeadlineSeconds` auto-reverts bad builds." | Deployment sets a failure condition only; automation/owners must act. |
| "`rollout status PASS` means vulnerabilities vanished on all nodes." | Reports controller rollout for one object; verify observed `imageID` across scope. |
| "Readiness 200 proves authorization works properly." | Readiness does not replace negative security tests. |
| "Putting more dependencies in liveness probes is better." | Can trigger restart storms during shared backend outages. |
| "Once old Pods terminate, connections vanish instantly." | Connection draining, retries, EndpointSlice propagation, and streaming still need handling. |
| "PDB prevents Deployment RollingUpdate from lowering availability." | PDB governs Eviction API, not app rolling upgrades directly. |
| "HPA doesn't affect canary ratios." | Changing replicas alters replica-based approximations. |
| "Undoing a Deployment also undoes the database schema." | Pod template rollback does not revert data/schema/queue/secret side effects. |
| "Rollback is always the safest choice." | Old revisions may contain exploited CVEs; decide based on safe targets. |
| "Returning traffic to stable ends a canary incident." | Data writes, logs, caches, credentials, rollout routes, and mixed versions may still impact state. |
| "GitOps respects every manual undo." | Reconcilers may restore desired manifests containing the faulty release. |
| "Node kernel CVEs are fixed by rebuilding app images." | Requires node/host/runtime patching and verifying old node retirement. |
| "Updating a CronJob's image replaces images in running Jobs." | Job templates and running Jobs have separate lifecycles. |
| "In multi-container Pods, checking the app image suffices." | Sidecar/init/ephemeral images may also hold affected dependencies. |
| "Multi-arch OCI images always share the same `imageID` on all nodes." | Index digests and platform manifests can differ; map explicitly. |
| "No alerts means the canary is healthy." | Missing telemetry or tiny samples produce silence; UNKNOWN is not PASS. |
| "Disabling an endpoint via feature flag proves the package CVE is gone." | Temporary mitigation never replaces rebuilt artifacts and inventories. |
| "Deleting vulnerable image digests is the best closure step." | Can destroy forensic evidence/rollback paths; prefer deny-deploy/quarantine per retention. |
| "Running an exploit in production best confirms a patch works." | Use advisories/SBOMs/lab regressions and runtime inventories; never exploit production. |
| "Rollout decisions belong solely to developers." | Coordinate App, Security, SRE, Platform, and IAM/Data owners per impact. |
| "Rollback scripts always work even if `revisionHistoryLimit` pruned history." | Old revisions may be gone; plan safe fallback artifacts beforehand. |

## 25. Pre-, mid-, and post-patch checklists

### 25.1. Triage and scope

- [ ] Captured finding ID, severity, impacted component/OS layer, and vendor advisory basis.
- [ ] Determined exploitability and threat model in the running environment.
- [ ] Inventoried every workload kind, namespace, cluster, region, and node architecture in scope.
- [ ] Identified sidecars/init containers, batch Jobs, CronJobs, and DR/fallback workloads.
- [ ] Recorded old digest, base image, SBOM, and release owner.
- [ ] Identified any host kernel/CRI/CNI flaws requiring separate node patching.
- [ ] Prepared temporary containment if immediate patching is impossible.
- [ ] Assigned risk owner and deadline for every exception.

### 25.2. Artifact and policy preflight

- [ ] Rebuilt from a reviewed source commit on a trusted builder.
- [ ] Base image/dependency patch matches exact version/CVE.
- [ ] SBOM generated and scanner supports the actual OS/package ecosystem.
- [ ] Findings re-scanned/triaged; never marked CVE-free due to missing feeds.
- [ ] Image pinned by digest (including OCI index/platform mappings as needed).
- [ ] Signature/provenance verified against exact artifact and trusted release identity.
- [ ] Zero credentials embedded in image layers, `ARG`/`ENV`, or logs.
- [ ] Admission/enforcement never disabled or loosened outside change control.
- [ ] Pod security context, Linux capabilities/seccomp/LSM, and RBAC meet baseline.
- [ ] KSA/cloud IAM, Secret rotation, and NetworkPolicies tested.

### 25.3. Strategy and capacity selection

- [ ] Selected RollingUpdate, canary, blue/green, or recreate fitting the threat model.
- [ ] Calculated `maxSurge` rounded up and `maxUnavailable` rounded down.
- [ ] Tuned `minReadySeconds`, startup/readiness/liveness probes, and progress deadline.
- [ ] Verified termination/draining/idempotency and health checks for long requests.
- [ ] Reviewed node capacity, quotas, HPA, PDB, topology, and scheduling.
- [ ] Where traffic percentages are needed, verified router support and observed-traffic telemetry.
- [ ] Separated stable and canary Services/routes/labels unambiguously.
- [ ] Inventoried all entry points (HTTP, gRPC, queues, crons, internal callers).
- [ ] Verified bidirectional compatibility of stable/new schemas, caches, queues, and DB migrations/backfills.
- [ ] Identified a safe rollback target, or a forward-fix plan when none exists.

### 25.4. Canary gates

- [ ] Synthetic positive tests pass across critical business flows.
- [ ] Negative authz tests (cross-tenant/out-of-scope resources) return DENY.
- [ ] Zero secret/token/PII leaks in logs or out-of-scope egress.
- [ ] Canary Pod observed `imageID` matches the approved artifact.
- [ ] Runtime security policies, KSA/IAM, and NetworkPolicies show zero drift.
- [ ] Canary/stable metrics segmented by track, route, environment, and request class.
- [ ] Error rates, tail latency, restarts/OOMs, queue lag, and business metrics measured.
- [ ] Minimum sample/window satisfied; insufficient data held as INCONCLUSIVE/HOLD.
- [ ] Security hard failures trigger automatic abort/containment per incident plan.
- [ ] On-call owners, pause/rollback authority, and stop thresholds approved pre-flight.

### 25.5. Post-promotion

- [ ] Deployment rollout conditions and observed Ready/Available match expectations.
- [ ] All Pods in scope run the approved digest/platform manifest.
- [ ] Old ReplicaSets serve zero traffic; standalone/Job/CronJob/sidecar workloads addressed.
- [ ] Zero unintended canary routes/headers/sticky cohorts remain.
- [ ] Node patches/host runtimes verified if the CVE resided in the host layer.
- [ ] Data schemas/backfills, business writes, and cache consistency verified.
- [ ] GitOps desired state matches running state without reverting to broken images.
- [ ] SLOs observed across peak and background windows.
- [ ] Re-scans/inventories show zero remaining affected running digests or have approved exceptions.
- [ ] Forensic evidence, SBOMs, signatures, change logs, and audit trails preserved.
- [ ] Registry deny-deploy/quarantine and retention handle old artifacts cleanly.
- [ ] Closure report complete with `PASS/FAIL/INCONCLUSIVE`, owners, timestamps, and evidence links.

### 25.6. Post-patch maintenance

- [ ] Recurring registry/cluster re-scans run when CVE feeds/advisories update.
- [ ] Image provenance drift, policy drift, and vulnerable image reintroduction monitored.
- [ ] Rollback/forward-fix and DR rehearsed periodically in safe environments.
- [ ] Canary metric queries, `AnalysisTemplate`s, and alert pipelines retested across version/provider upgrades.
- [ ] CI/CD identities remain least-privileged; emergency changes audited with expiries.
- [ ] Tracing/log retention protects sensitive data while supporting incident investigations.
- [ ] Postmortems conducted whenever rollouts fail or findings recur.

## 26. Summary and decision model

**Canaries, RollingUpdates, and post-deployment verification do more than minimize release downtime; in DevSecOps they turn a tested patch into a provable runtime state.**

1. **Identify exact scope:** flaws may reside in images, dependencies, kernels/CRI, network policies, IAM, or secrets; never rely on one rollout mechanism to fix every root cause.
2. **Anchor the artifact:** `source commit → trusted builder → digest → SBOM/scan → signature/provenance` must trace cleanly to the running build.
3. **RollingUpdate governs Pods:** `maxSurge`, `maxUnavailable`, and readiness manage incremental replica replacement without controlling exact user percentages or guaranteeing zero downtime.
4. **Canary governs traffic/cohort risk:** replica splits approximate only; use routers/analysis controllers for reliable weights/metrics and verify observed traffic.
5. **Never substitute HTTP 200 for security gates:** cross-tenant DENY, IAM/KSA, NetworkPolicy, secrets, image trust, hardening, and data integrity require dedicated checks.
6. **HPA/PDB/topology/capacity shape rollouts:** PDBs do not orchestrate Deployment RollingUpdates directly, surges need headroom, and node updates follow separate playbooks.
7. **Mixed versions and data are the hardest edge:** coexisting old/new builds demand compatibility; rolling back binaries does not revert schemas, queues, writes, or credentials.
8. **Rollbacks must weigh old-build safety:** when the old revision holds a critical CVE, apply containment/forward-fixes and explicit risk decisions rather than blind undos.
9. **Post-deploy verification reads observed state:** Pod `imageID` by node/architecture, ReplicaSets, Jobs/CronJobs, sidecars, regions, and forgotten workloads.
10. **Close remediation on evidence:** SLO windows, positive/negative tests, audits, vulnerability scope, old-digest blocking, exceptions, and owners—never green pipelines alone.

### Quick on-call decision template

~~~text
Is release artifact trusted and patched?
  NO -> HOLD.

Are all runtime security gates satisfied?
  NO -> ABORT / CONTAIN.

Is canary data sufficient and SLO within guardrail?
  NO / UNKNOWN -> HOLD, gather evidence.

Is it safe to run old and new versions together?
  NO -> redesign migration or choose controlled cutover.

Can we safely rollback if new version fails?
  YES -> prepare tested rollback.
  NO -> prepare containment + forward-fix path.

After promotion, are all affected workloads on approved digests?
  NO / UNKNOWN -> remediation remains OPEN.
  YES + security/SLO/data checks PASS -> submit closure evidence.
~~~

In **DEVSECOPS_CONTAINER_SECURITY**, the acceptance question must be: **"Which fix was signed and verified; are the exact right Pods/nodes/workloads running that fix; did canary/rolling bound the blast radius; did security and data tests pass; and if we must halt or revert, will we accidentally reintroduce the old vulnerability?"**

## Official references

1. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): ReplicaSets, rolling strategies, pause/resume, status conditions, revisions, and rollbacks.
2. [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): updates, `maxSurge`/`maxUnavailable`, rollout status, progress deadlines.
3. [Kubernetes — Deployment API reference](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/): `minReadySeconds`, `progressDeadlineSeconds`, and rolling field semantics.
4. [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): probes and lifecycles.
5. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, conditions, and shutdown.
6. [Kubernetes — Disruptions and PDBs](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary evictions and PDB limits during rolling updates.
7. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): autoscaling workload replicas.
8. [Kubernetes — Container Images](https://kubernetes.io/docs/concepts/containers/images/): digests and `imagePullPolicy`.
9. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, and scheduling.
10. [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): distributing Pods across failure domains.
11. [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): rolling updates for stateful workloads.
12. [Kubernetes — DaemonSets](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): rolling out node agents.
13. [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): Job templates and schedules.
14. [Kubernetes — kubectl rollout undo](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/): rolling back revisions.
15. [Kubernetes — kubectl rollout status](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_status/): revision-specific rollout watching.
16. [Argo Rollouts — Canary](https://argoproj.github.io/argo-rollouts/features/canary/): `setWeight`, `pause`, replica-based approximations.
17. [Argo Rollouts — Traffic Management](https://argo-rollouts.readthedocs.io/en/latest/features/traffic-management/): weighted traffic routing, service mesh, ingress, and Gateway integration.
18. [Argo Rollouts — Analysis and Progressive Delivery](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/): `AnalysisTemplate` and metric gates.
19. [Gateway API — HTTPRoute](https://gateway-api.sigs.k8s.io/api-types/httproute/): `backendRefs` and weighted route semantics.
20. [Sigstore Documentation](https://docs.sigstore.dev/): cryptographic signatures/provenance for software artifacts.
21. [SLSA](https://slsa.dev/): build integrity/provenance.
22. [CycloneDX](https://cyclonedx.org/): SBOM format and dependency inventory.
23. [OpenGitOps Principles](https://opengitops.dev/): desired state, declarative reconciliation, and auditing.
24. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container runtime, image, registry, and host protections.

> **Application notice:** Kubernetes, Argo Rollouts, Gateway API, CNI, image admission, and observability vary by version, feature gates, and vendor-specific behavior. SLO thresholds, CIDRs, tenant names, image digests, release tickets, manifest templates, and commands in this lesson are illustrative examples; never apply them verbatim to production. Always verify against exact version docs, signed artifacts, operational permissions, node capacity, schema compatibility, and rollback/forward-fix plans prior to rollout. **Never treat deployment success as remediation complete; never roll back blindly to an image carrying a critical CVE, and never run exploits against production to verify a patch.**

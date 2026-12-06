# Simulate a Deployment Failure and Perform Initial Assessment

> **Chapter:** Hands-on Exercises  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Rehearse a release that degrades service readiness, inspect actual rollout and endpoint state, determine whether users are impacted, collect evidence, assign an initial severity, and decide between freeze and rollback using explicit criteria.

This exercise uses the fictional ticketing platform **Northstar Tickets** and a dedicated local Kubernetes training cluster. The lab deploys a healthy release, verifies the baseline, and then deploys a version with a misconfigured readiness probe to simulate a deployment failure. Learners perform the initial assessment in sequence: **detect → correlate change → inspect rollout → measure user impact → preserve evidence → assign provisional severity → choose containment/rollback → verify**.

All commands that modify workloads in this exercise must be executed solely against a local/lab cluster and a namespace created by the learner. Never run these commands against production, shared clusters, or unverified contexts.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Prepare a release record with change ID, artifact/version, owner, rollout strategy, pre-checks, post-checks, and rollback plan.
2. Verify the exact Kubernetes context and namespace before taking action.
3. Deploy a baseline version and prove service health prior to change.
4. Simulate a failed rollout caused by a misconfigured readiness probe in a lab namespace.
5. Distinguish Deployment, ReplicaSet, Pod, Service endpoints, and user journey health.
6. Correlate alerts/time windows with release events without assuming correlation equals causation.
7. Gather initial evidence from rollout history, events, pod status, logs, endpoint counts, and synthetic checks.
8. Evaluate blast radius, cohort, duration, remaining capacity, and workaround availability.
9. Decide whether to freeze the rollout, roll back, or continue investigating under change guardrails.
10. Write an initial incident assessment, decision log, communication update, and handoff.

## 2. Northstar Tickets Scenario

Northstar Tickets deploys a new version of Booking Web. The change updates the web image and probe configuration. Shortly after rollout, monitoring reports the deployment is not progressing and Ready replicas have dropped. The on-call team receives an alert right after the release.

Simulated situation:

- Before release: two replicas are Ready, and the Service has two endpoints.
- After release: the new pod fails its readiness probe.
- The Deployment strategy allows at most one replica unavailable.
- One old replica continues serving traffic, though redundancy and capacity are reduced.
- Synthetic checks may still pass or may fail depending on observation.
- Insufficient evidence exists to conclude that all users are impacted.

The goal is to assess actual impact from signals rather than relying solely on rollout timeouts or the `ProgressDeadlineExceeded` condition.

## 3. Safety Boundaries and Prerequisites

You need:

- A local Kubernetes cluster such as `kind` or Minikube.
- `kubectl` installed and working.
- PowerShell or an equivalent terminal.
- Permissions to create namespaces and workloads in the lab cluster.
- No production credentials, data, images, or endpoints.

**Stop before applying if:**

- The current context is not the local cluster you intend to use.
- The `incident-lab` namespace already exists and you do not know who owns it.
- The cluster is an organization's shared/dev/staging cluster instead of a local lab.
- Policy requires approval before creating workloads.
- You cannot verify that commands target the intended namespace.

Never switch contexts by guessing. If the context is wrong, switch to your local cluster per your lab environment instructions and re-run preflight checks.

## 4. Prepare the Release Record

Before deploying, create a mock release record:

| Field | Lab Value |
| --- | --- |
| Change ID | CHG-LAB-004 |
| Service | booking-web |
| Environment | local-lab |
| Artifact | nginx:1.27-alpine |
| Release version | web-demo-v1 |
| Release owner | booking-release-trainee |
| Rollout strategy | RollingUpdate |
| Replicas | 2 |
| Max unavailable | 1 |
| Max surge | 0 |
| Health gate | Readiness probe HTTP GET / |
| Rollback target | Previous known-good ReplicaSet |
| Validation | Deployment, endpoints, HTTP response, and synthetic check |
| Approval | Lab exercise authorization |

In a real environment, a release record must reference the commit, immutable image digest, CI build, deployment manifest, approvals, change window, owner, and rollback artifact. Image tags can be overwritten; prefer digests or immutable artifacts in production.

### 4.1. Pre-Deployment Checklist

- [ ] Change ID and service are accurate.
- [ ] Image/version has been built and verified.
- [ ] Rollout strategy and capacity have been reviewed.
- [ ] Readiness/liveness/startup probes accurately reflect serving readiness.
- [ ] Dashboards and synthetic journeys are active.
- [ ] Baseline SLIs have been recorded.
- [ ] Rollback artifact/version exists.
- [ ] Accountable owner and approvers are clear.
- [ ] Blast radius limits and stop conditions exist.
- [ ] Post-rollback verification is defined.

## 5. Verify Kubernetes Context and Namespace

Run read-only commands first:

```powershell
kubectl config current-context
kubectl cluster-info
kubectl get nodes
kubectl get namespace incident-lab
```

Confirm the context points to the local cluster you created. If the `incident-lab` namespace already exists, stop and choose a unique namespace name, then substitute that name consistently across all commands in this lab.

Create a new namespace:

```powershell
kubectl create namespace incident-lab
kubectl label namespace incident-lab owner=incident-training purpose=deployment-failure-lab
kubectl get namespace incident-lab --show-labels
```

If `create namespace` reports that the namespace already exists, do not proceed with `apply`. Pick a new namespace such as `incident-lab-user01` and update both the manifest files and terminal commands to match.

## 6. Create the Baseline Deployment and Service

Create `deployment-good.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: incident-lab
  labels:
    app: demo-web
    release: web-demo-v1
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
        release: web-demo-v1
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: incident-lab
spec:
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

The manifest creates two replicas and an internal Service. With `maxUnavailable` set to 1, one replica can become temporarily unavailable during a rollout while the remaining replica continues serving. This is a lab configuration to illustrate degraded capacity. Do not copy this strategy into production without calculating capacity, traffic, and failure domains.

Apply the baseline:

```powershell
kubectl apply -f .\deployment-good.yaml
kubectl rollout status deployment/demo-web -n incident-lab --timeout=120s
kubectl get deployment,replicaset,pods,service -n incident-lab -o wide
kubectl get endpoints demo-web -n incident-lab -o wide
```

Expected result: the Deployment shows `2/2` Ready, two pods are Ready, and the Service has two endpoints.

## 7. Verify the User Path Before the Faulty Release

Open a separate terminal and keep `port-forward` running:

```powershell
kubectl port-forward service/demo-web 8080:80 -n incident-lab
```

In another terminal, test the HTTP response:

```powershell
Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
```

Expected result: HTTP 200 and the default Nginx page. Record the baseline:

- UTC timestamp.
- HTTP status.
- Deployment Ready replicas.
- Endpoint count.
- Pod names and image.
- Observed response time.
- Synthetic check result.

Keep `port-forward` running for reuse after the faulty rollout. If `port-forward` drops, inspect the process and restart it targeting the exact namespace and service.

## 8. Record Baseline Evidence

Create a pre-change evidence table:

| Signal | Expected Baseline | Actual Value |
| --- | --- | --- |
| Deployment available replicas | 2 | |
| Ready pods | 2 | |
| Service endpoints | 2 | |
| HTTP user path | 200 | |
| Pod restart count | 0 or stable | |
| Rollout state | Complete | |
| Synthetic check | Success | |
| Error rate / latency | Within lab baseline | |

Do not copy expected values into the actual column. Record observed values and timestamps. If the baseline fails, do not proceed to fault injection; fix the lab first.

## 9. Create the Faulty Readiness Probe Version

Create `deployment-bad-readiness.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: incident-lab
  labels:
    app: demo-web
    release: web-demo-v2-bad-readiness
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
        release: web-demo-v2-bad-readiness
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /__release_probe_failure__
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
```

Intentional difference: the readiness probe requests a non-existent path. Nginx keeps running and the liveness probe succeeds, but the new pod is excluded from Service endpoints because readiness fails. This is a release configuration fault, not evidence that the application crashed.

### 9.1. Why Choose Readiness Instead of Liveness?

- Readiness determines whether a pod is eligible to receive traffic.
- Liveness determines whether a container needs to be restarted.
- Misconfigured readiness removes pods from endpoints while processes remain alive.
- Misconfigured liveness causes restart loops and worsens the incident.
- Startup probes protect slow-starting apps from premature liveness/readiness failures.

Never use liveness probes to check flaky dependencies if doing so triggers simultaneous restarts across all pods.

## 10. Inject the Fault in the Lab Namespace

Before applying, re-verify context, namespace, and baseline:

```powershell
kubectl config current-context
kubectl get namespace incident-lab --show-labels
kubectl get deployment demo-web -n incident-lab
kubectl get endpoints demo-web -n incident-lab -o wide
```

Proceed only if this is your local cluster and the namespace carries `purpose=deployment-failure-lab`.

Apply the faulty version:

```powershell
kubectl apply -f .\deployment-bad-readiness.yaml
```

Watch the rollout in another terminal:

```powershell
kubectl rollout status deployment/demo-web -n incident-lab --timeout=60s
```

The `rollout status` command may time out because the new pod never becomes Ready. A non-zero exit code here is an expected exercise signal, not a broken cluster.

## 11. Observe Deployment, ReplicaSet, Pod, and Service Endpoints

Run:

```powershell
kubectl get deployment demo-web -n incident-lab -o wide
kubectl get replicaset -n incident-lab -l app=demo-web
kubectl get pods -n incident-lab -l app=demo-web -o wide
kubectl get endpoints demo-web -n incident-lab -o wide
kubectl describe deployment demo-web -n incident-lab
```

You should observe:

- Deployment has not reached the desired Available replica count.
- A new ReplicaSet has been created for release v2.
- The new pod is `Running` but `0/1` Ready.
- The old pod may still be Ready.
- Service endpoints dropped from two to one.
- Deployment condition may transition to `Progressing=False` after exceeding the progress deadline.

**Distinguishing States:**

| Observation | Can Conclude | Cannot Conclude Yet |
| --- | --- | --- |
| Pod Running | Container process is running | Pod is receiving traffic |
| Pod Ready=False | Pod failed readiness gate | Application crashed |
| New ReplicaSet exists | Controller created new revision | Release completed |
| Deployment rollout timeout | Desired rollout not achieved | Complete service outage |
| One endpoint still Ready | At least one backend is eligible | Remaining capacity suffices for peak traffic |
| HTTP 200 via port-forward | User path test succeeded at test time | All cohorts/regions are healthy |

## 12. Collect Events and Logs

Gather evidence before changing state again:

```powershell
kubectl get events -n incident-lab --sort-by=.lastTimestamp
kubectl describe pods -n incident-lab -l app=demo-web
kubectl logs deployment/demo-web -n incident-lab --all-pods=true --prefix=true --tail=100
kubectl rollout history deployment/demo-web -n incident-lab
```

If your `kubectl` version does not support `--all-pods`, retrieve pod names from `kubectl get pods` and pass each pod name and namespace to `kubectl logs`.

Record:

- Change ID, release version, and apply timestamp.
- Deployment generation/revision.
- Pod name, owning ReplicaSet, image, and Ready condition.
- Readiness failure reason and event timestamp.
- Endpoint count before/after.
- HTTP/synthetic results before/after.
- Error rate, latency, and queue depth if applicable.
- Alert firing time and source.
- Who ran each command and decision timestamps.

Do not copy Secrets, tokens, sensitive environment variables, or full customer payloads into incident notes. Store references to access-controlled sources instead.

## 13. Check the User Journey During the Faulty Rollout

`port-forward` to a Service forwards requests only to Ready endpoints. Run again:

```powershell
Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
```

If the request still returns 200, note that one backend remains serving, while also noting the reduced endpoint count. One successful request does not prove sufficient capacity or zero user impact.

Repeat a small, controlled number of requests:

```powershell
1..10 | ForEach-Object {
  try {
    $r = Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing -TimeoutSec 3
    [PSCustomObject]@{Attempt=$_; Status=[int]$r.StatusCode; Result="success"}
  } catch {
    [PSCustomObject]@{Attempt=$_; Status="error"; Result=$_.Exception.Message}
  }
}
```

This is a small lab smoke check, not a load test. Do not raise concurrency to force harder failures.

If the user journey is multi-step checkout, a single `GET /` is insufficient. In production, use synthetic transactions or business SLIs that verify the full journey and output data.

## 14. Distinguish Deployment Failure from Service Incident

A failed rollout is a change/deployment event. It becomes a service incident when it causes operational impact or risk requiring incident response under policy.

| Condition | Initial Assessment |
| --- | --- |
| Rollout fails; two old pods remain Ready; user journey normal | Deployment failure; monitor and handle change; may not need a service incident declaration yet |
| One pod Ready, one unready; latency rises or redundancy lost | Service degraded; evaluate cohort, SLO, and severity |
| Zero endpoints Ready; user journey fails | Service unavailable; declare per incident policy |
| Service path succeeds but payment/data state is wrong | Data/financial incident may exist despite HTTP 200 |
| Evidence of unauthorized access or compromise | Parallel security response; do not wait for deployment RCA |

Never use `kubectl rollout status` as the sole measure of user impact. Combine controller state, endpoint readiness, synthetic journeys, business metrics, and user reports.

## 15. Perform Initial Assessment in 5–10 Minutes

### 15.1. Minutes 0–2: Confirm Signal and Change

- Record alert name, firing time, and service.
- Check release/change events within the same time window.
- Confirm release version, namespace, revision, and owner.
- Pause further deployments for the same service if policy allows.
- Avoid jumping to causation just because an alert appeared right after a deploy.

### 15.2. Minutes 2–5: Determine User Impact and Blast Radius

- Current Ready replicas and endpoints.
- User journey/synthetic results.
- Error rate, latency, and traffic by cohort/region.
- Remaining capacity and ability to handle peak load.
- Impacted downstream services/dependencies.
- Relevant data/financial/security signals.

### 15.3. Minutes 5–10: Choose Initial Severity and Action

- Select provisional severity per policy and evidence.
- Document facts, hypotheses, unknowns, and confidence.
- Assign Incident Commander/lead if thresholds are met.
- Decide to freeze, roll back, or continue investigating under change guardrails.
- Assign owners to each workstream.
- Set next update and next review times.

If severe impact is already clear, do not wait 10 minutes to declare. These milestones simply structure initial triage.

## 16. Evaluate User Impact, Capacity, and Blast Radius

Use these questions:

| Dimension | Question | Evidence to Gather |
| --- | --- | --- |
| User journey | Can users complete browse/login/checkout/payment? | Synthetics, business SLIs, support aggregates |
| Cohort | Which region, tenant, app version, or payment method is affected? | Cohort-level aggregate metrics |
| Capacity | How many replicas remain Ready? Enough for current/peak load? | Endpoints, CPU/memory, request rate |
| Duration | When did impact start; is it growing? | Alert/change timeline |
| Dependency | Are downstream queues, payments, or notifications impacted? | Dependency dashboards, queue age |
| Data correctness | Are there pending, duplicate, or mismatched transactions? | Ledger/reconciliation |
| Security | Are there unauthorized access or credential signals? | Audit/IAM evidence |
| Workaround | Is there a safe alternate route/region/version? | Owner validation |
| Confidence | Which source is freshest; what gaps remain? | Freshness, source coverage |

If only one pod is unready with spare capacity remaining and normal user journeys, the initial assessment may be a deployment failure with degraded-service risk rather than SEV-1. If endpoints hit zero or critical journeys fail widely, severity rises according to the organization's impact matrix.

### 16.1. Impact Snapshot Template

```text
Incident ID:
Service / environment:
Change ID / release version:
First observed (UTC):
Affected journey:
Affected cohort:
Eligible attempts:
Failed/slow attempts:
Affected unique users (if available):
Ready replicas / desired replicas:
Service endpoints:
Error rate / latency:
Dependency state:
Data/security signals:
Workaround and capacity:
Known facts:
Hypotheses:
Unknowns:
Confidence:
Initial severity:
Decision owner:
Next update:
```

## 17. Correlation Is Not Causation

An alert immediately following a deployment raises the likelihood that the change is involved, but does not prove the release is the root cause.

Test competing hypotheses:

| Hypothesis | Supporting Signals | Verification Method |
| --- | --- | --- |
| Misconfigured readiness | New pod fails probe; old pod Ready; endpoints drop | Pod events, rendered pod spec, ReplicaSet diff |
| Broken image | `ImagePullBackOff` / `ErrImagePull` | Pod events, image digest/registry status |
| App regression | Pod Ready but business requests fail | Logs, traces, synthetic journeys, business metrics |
| Concurrent dependency incident | Multiple services fail simultaneously | Dependency dashboard/status |
| Capacity issue | Remaining replicas overloaded; latency rises | Request rate, resource metrics, saturation |
| Monitoring defect | Alert firing while independent checks are healthy | Verify monitor source and freshness |
| Config/secret mismatch | Startup errors, auth failures, missing config | Permitted events/logs, change diff |

Record hypotheses and evidence separately. Never edit logs, clear pod events, or wipe release history to tidy up an investigation.

## 18. Rollout Freeze: When and What Scope?

A freeze prevents changes from expanding blast radius. A freeze requires scope and an owner:

- Stop promotion of the current release.
- Pause subsequent deployments for the same service or shared dependency if justified.
- Do not freeze the entire organization by default.
- Preserve evidence and state needed for investigation.
- Record who decided the freeze, when, and conditions to lift it.
- Allow policy-approved emergency changes needed for containment/recovery.

A freeze is not a rollback. It buys stability to evaluate options and decide on action.

## 19. Deciding Between Rollback and Further Investigation

| Condition | Decision Direction |
| --- | --- |
| New revision fails readiness, old revision healthy, known rollback target, low rollback risk | Rollback is usually appropriate |
| User impact rising with strong evidence linking the release | Prioritize containment/rollback per authority |
| No user impact, spare capacity exists, cause clear, small reviewed fix available | May keep rollout paused to investigate/fix in lab |
| Rollback risks data loss or schema incompatibility | Stop and engage Service/Data Owner; follow recovery plan |
| Suspected security compromise or malicious change | Security Lead decides containment/evidence preservation; rollback does not replace security response |
| Release contains irreversible migration | Do not roll back blindly; use approved forward-fix or recovery plan |

### 19.1. Rollback Guardrails

Before rolling back, verify:

1. A previous known-good revision exists.
2. Rollback does not reverse schema/data migrations in a destructive way.
3. The older artifact remains accessible and verified.
4. An authorized role approves.
5. Rollback scope and affected services/dependencies are clear.
6. Post-rollback validation exists.
7. A fallback plan exists if rollback fails.

Never roll back just to turn a dashboard green. Record the decision, expected effect, and risk.

## 20. Perform Rollback in the Lab Namespace

This section applies strictly to Deployment `demo-web` in the `incident-lab` namespace on your local cluster.

Record rollout history first:

```powershell
kubectl rollout history deployment/demo-web -n incident-lab
kubectl get deployment demo-web -n incident-lab -o yaml
```

Roll back to the previous revision:

```powershell
kubectl rollout undo deployment/demo-web -n incident-lab
kubectl rollout status deployment/demo-web -n incident-lab --timeout=120s
```

Verify:

```powershell
kubectl get deployment,replicaset,pods -n incident-lab -o wide
kubectl get endpoints demo-web -n incident-lab -o wide
Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
```

Expected result: two Ready replicas, two endpoints, and HTTP 200. If unmet, do not blindly repeat the rollback; collect events/logs, maintain the incident owner, and follow the recovery runbook.

## 21. Post-Rollback Verification

A rollback is effective only after relevant gates pass:

| Gate | Condition | Evidence |
| --- | --- | --- |
| Deployment | Available replicas equal desired replicas | Deployment status |
| Pod readiness | All expected pods stably Ready | Pod conditions |
| Service routing | Endpoints restored | Service endpoints |
| User path | Synthetic/HTTP/business journey succeeds | Synthetic results |
| Latency/error | Returned to baseline or SLO | Dashboards/SLIs |
| Capacity | Sufficient for current load and policy headroom | Saturation/capacity view |
| Data | No unknowns/duplicates caused by release | Data Owner reconciliation |
| Security | No active compromise signals in scope | Security Lead evidence |
| Observability | Metrics/logs/traces fresh and complete | Telemetry health |
| Change | Release halted; active version recorded | Deployment history/change record |

Do not downgrade simply because `rollout status` reports Complete. Verify user journeys and data correctness first.

## 22. If Rollback Fails to Restore the Service

1. Keep the Incident Commander/lead and owners clear.
2. Stop applying unrecorded ad-hoc changes.
3. Verify rollback target, deployment revision, image availability, and config.
4. Check database/schema compatibility.
5. Check for concurrent dependency incidents.
6. Preserve evidence, events, logs, and change references.
7. Select a forward-fix or recovery procedure per authority.
8. Update severity based on actual user impact.
9. Update stakeholders on cadence.
10. Document reopen/escalation triggers.

If data corruption or security compromise is suspected, keep those workstreams open even after HTTP service recovers.

## 23. Sample Initial Incident Assessment

```yaml
incident_id: "INC-LAB-004"
service: "booking-web"
environment: "local-lab"
change:
  change_id: "CHG-LAB-004"
  release_version: "web-demo-v2-bad-readiness"
  applied_at_utc: "2026-12-01T10:05:00Z"
  release_owner_role: "booking-release-trainee"
detection:
  alert: "Deployment rollout not progressing"
  detected_at_utc: "2026-12-01T10:07:00Z"
  sources:
    - "kubectl rollout status"
    - "deployment/replicaset/pod conditions"
    - "service endpoints"
impact:
  journey: "booking web entry"
  cohort: "local-lab synthetic requests"
  desired_replicas: 2
  ready_replicas: 1
  ready_endpoints: 1
  synthetic_result: "HTTP 200 through remaining ready endpoint"
  customer_impact: "not established outside lab"
  capacity_risk: "reduced redundancy; peak capacity not tested"
assessment:
  initial_severity: "lab-degraded"
  confidence: "high for readiness regression; low for broader user impact"
  verified_facts:
    - "new pod readiness probe returns failure"
    - "old pod remains ready"
    - "service has one ready endpoint"
  hypotheses:
    - "new release probe path is misconfigured"
  unknowns:
    - "capacity under peak traffic"
    - "whether all real user journeys would remain healthy"
decision:
  action: "pause promotion and rollback lab deployment"
  owner_role: "incident-lead"
  rationale: "known-good revision exists; failed readiness reduces redundancy"
  next_review_utc: "2026-12-01T10:15:00Z"
```

This is a lab example. Never use `lab-degraded` as a production severity. In real operations, follow the organization's official taxonomy and approval policy.

## 24. Initial Communication Update

Internal template:

```text
Initial assessment — booking-web deployment
Detected: rollout stopped progressing after CHG-LAB-004
Verified: new pods fail readiness; ready endpoints reduced from 2 to 1
User impact: synthetic request still succeeds through the remaining endpoint
Risk: reduced redundancy and unknown peak capacity
Action: promotion paused; rollback decision assigned to release owner/incident lead
Unknowns: capacity under production-like traffic and full journey impact
Next update: 10:15 UTC
```

Do not write "system-wide outage" when only one pod is unready. Equally, do not write "no user impact" based on a single HTTP 200 response.

## 25. Role Assignment in a Deployment Incident

| Role | Responsibilities in First 10 Minutes |
| --- | --- |
| **Primary Responder** | Acknowledge alert, verify service/release, collect signals |
| **Incident Commander/Lead** | Declare if policy threshold met, assign roles, hold cadence, decide escalations |
| **Release Owner** | Provide change diff, artifact, rollout plan, and rollback target |
| **Service Owner** | Assess service health, capacity, SLO, and recovery authority |
| **SRE/Ops** | Inspect Deployment/Pod/endpoints, telemetry, and mitigation |
| **Data Owner** | Inspect data/transaction side effects if release touches data paths |
| **Security Lead** | Assess if release or signals involve identity, secrets, or unauthorized behavior |
| **Scribe** | Record timeline, facts, hypotheses, decisions, and evidence refs |
| **Communications** | Draft status updates strictly from verified facts |

The Release Owner provides change context but is not automatically the Incident Commander. The deployer can assist the investigation; incident decisions must follow authority policy.

## 26. Exercise A — Rehearse a Readiness Failure Rollout

### 26.1. Task

Execute Sections 5 through 13 in the lab namespace:

1. Verify cluster context.
2. Create a namespace with lab labels.
3. Deploy the baseline and verify two endpoints.
4. Record the baseline user path.
5. Apply the faulty readiness manifest.
6. Observe rollout timeout, pod conditions, and endpoints.
7. Run a small smoke check.
8. Collect events, logs, and rollout history.
9. Fill out the initial impact snapshot.
10. Choose freeze/rollback per guardrails.

### 26.2. Evidence to Submit

- Release record `CHG-LAB-004`.
- Baseline Deployment/Pods/endpoints.
- Deployment/ReplicaSet/Pod state after fault injection.
- Event/log references showing readiness failure.
- Endpoint counts before and after.
- Synthetic/HTTP results and timestamps.
- Impact snapshot and initial severity rationale.
- Decision log for freeze/rollback.
- Post-rollback verification.

Never include cluster credentials, `kubeconfig`, tokens, or personal data in submissions.

## 27. Exercise B — Distinguish Three Release Failure Types

No extra fault injection is needed if the lab is complete. Evaluate these case cards:

| Case | Signal | Assessment Questions |
| --- | --- | --- |
| **A. Readiness regression** | Pod Running, Ready=False; endpoints drop | Is the process running? Does capacity remain? Do user paths still succeed? |
| **B. ImagePullBackOff** | New pod cannot pull image; old pod Ready | Is this an artifact/registry issue or service outage? Does rollout expand blast radius? |
| **C. App regression** | Pod Ready, but business endpoint returns 5xx | Does the probe reflect real readiness? What do synthetics/business SLIs say? |

For each case, record:

- Facts and sources.
- Hypotheses.
- User impact/cohort.
- Blast radius.
- Initial severity per policy.
- Freeze/rollback/forward-fix recommendation.
- Owner and next update.

### 27.1. Reflection Questions

- If a pod is Ready while checkout fails, what is the readiness probe actually checking?
- If new pods are unready while old pods remain, is the service truly experiencing an outage?
- If rolling back restores the old image after a schema migration ran, what risks arise?
- If an alert fired before the deploy but paged only after the deploy, which timestamps must be checked?
- If a deployment finishes while business metrics keep falling, who decides whether to roll back further?

## 28. Exercise C — Initial Assessment Tabletop

### 28.1. Scenario

A `booking-web` release is promoted to `region-a`. Within three minutes:

- Rollout status stops progressing.
- Ready replicas drop from 6 to 3.
- Synthetic checkout slows down.
- Checkout error ratio rises from a 0.4% baseline to 6%.
- Payment Adapter dashboard looks normal.
- An enterprise tenant reports being unable to complete bookings.
- No evidence of data exposure exists yet.

### 28.2. Injects

| Time | New Evidence | Required Action |
| --- | --- | --- |
| T+0 | Deployment alert firing | Verify change and release |
| T+2 | Ready replicas drop 50% | Check endpoints/capacity |
| T+4 | Synthetic latency rises | Check user journey |
| T+6 | Checkout errors at 6% | Calculate cohort and severity |
| T+8 | Enterprise tenant blocked | Evaluate critical customer impact |
| T+10 | Release owner provides probe diff | Update hypothesis |
| T+12 | Rollback target verified | Decide rollback per authority |
| T+15 | SLIs begin recovering | Do not close; check data/transactions |
| T+20 | Pending payment outcomes reconciled | Update data state and severity |
| T+25 | An audit alert appears | Security Lead assesses independently |

### 28.3. Outputs

1. Initial incident assessment.
2. User-impact-based severity rationale.
3. Change correlation and evidence map.
4. Freeze/rollback decision record.
5. Timeline and role assignments.
6. Status update.
7. Recovery gates and reopen triggers.
8. Post-incident actions with owners.

## 29. Common Initial Assessment Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only at rollout status | Confusing deployment failure with user outage | Inspect endpoints and user journeys |
| Looking only at pod Running | Ignoring readiness and service routing | Check Ready conditions |
| Assuming deploy caused alert immediately | Missing concurrent dependency/monitoring issues | Record hypotheses; verify with evidence |
| Rolling back without checking schema | Can break data compatibility | Check migrations and rollback plan |
| Waiting for root cause to declare | Impact may widen | Base initial assessment on facts; reassess later |
| Checking only one HTTP 200 | Does not prove capacity or other cohorts | Use synthetics and business SLIs |
| Failing to freeze promotion | Faulty release spreads to other regions | Pause promotion per policy |
| Deleting pods/logs before capturing evidence | Loses forensic trail | Capture events, logs, and revisions first |
| Downgrading as soon as endpoints recover | Misses transaction/data/security residuals | Require per-domain recovery gates |
| Failing to record decision maker | Impossible to audit or hand off | Record decision owner, time, and rationale |

## 30. Lab Cleanup

After saving exercise artifacts:

1. Stop `port-forward` with `Ctrl+C`.
2. Verify the lab namespace using its labels.
3. Inspect resources inside the namespace.
4. Delete only the namespace you created after confirming no other needed resources exist inside.
5. Do not delete a namespace if ownership is unclear.

Inspect:

```powershell
kubectl get namespace incident-lab --show-labels
kubectl get all -n incident-lab
kubectl get configmap,secret,pvc -n incident-lab
```

If the namespace holds only lab resources and carries the right labels, delete it:

```powershell
kubectl delete namespace incident-lab
```

This final command deletes all resources in the namespace. If the namespace contains other resources or was not created by you, do not run this command; ask the cluster owner to handle it per procedure.

## 31. Deliverables and Rubric

### 31.1. Required Artifacts

- `deployment-good.yaml` and `deployment-bad-readiness.yaml`.
- Release/change record.
- Baseline evidence.
- Rollout failure evidence.
- Impact snapshot.
- Initial severity rationale.
- Freeze/rollback decision record.
- Communication update.
- Post-rollback validation.
- Tabletop notes and action items.

### 31.2. Rubric

| Competency | Weight | Proficient When |
| --- | ---: | --- |
| Release preparation | 15% | Change, artifact, owner, probes, and rollback plan are clear |
| Safe execution | 15% | Context/namespace verified; faults strictly inside lab |
| Technical diagnosis | 20% | Distinguishes Deployment/ReplicaSet/Pod/endpoints and evidence |
| User impact assessment | 20% | Evaluates journey, cohort, capacity, duration, and blast radius |
| Decision quality | 15% | Freeze/rollback backed by authority, rationale, and guardrails |
| Recovery/communication | 15% | Includes verification gates, status, handoff, and residuals |

Mandatory conditions: no production changes; no real credentials; no deleting evidence before recording; never claim recovery based solely on rollout Complete.

## 32. Key Takeaways

A deployment failure is a signal to investigate, whereas incident severity depends on actual impact and risk to users. Verify context and namespace before every operation, record the release/change record and baseline, then inspect Deployment, ReplicaSet, Pod readiness, and Service endpoints. Correlate changes with alerts using timestamps and evidence; never confuse correlation with causation. Assess user journeys, cohorts, remaining capacity, dependencies, data/security signals, and confidence. Freeze promotion to limit blast radius; roll back once a known-good target, compatibility, and authority are verified. After rollback, validate replicas, endpoints, synthetic journeys, SLIs, data correctness, and security state before downgrading or closing the incident. Record facts, hypotheses, unknowns, decision owners, and next updates clearly so anyone taking over understands the state immediately.

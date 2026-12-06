# Analyzing Compliance, Approval, and Maintenance Window Requirements

Choosing between Recreate, Rolling Update, Blue-Green, and Canary is not purely a technical problem. In production, a release must also follow the organization's change management process, have an accountable approver, happen within a permitted timeframe, and leave sufficient evidence for future audits. A strategy that minimizes downtime may still be prohibited if the change has not been approved; conversely, full approval does not make a release lacking health checks safe.

This lesson focuses on analyzing compliance requirements, designing approval gates, and selecting maintenance windows aligned with risk levels. Examples use Kubernetes and CI/CD pipelines, though the principles apply equally to cloud platforms and other deployment systems. Specific regulatory requirements depend on industry, region, contracts, and internal policies; always verify with your organization's authorized governance team.

## Learning Objectives

After this lesson, learners can:

1. Translate compliance and change governance requirements into verifiable control conditions.
2. Identify who must propose, execute, approve, and verify a release; apply separation of duties where appropriate.
3. Select maintenance windows based on user impact, system dependencies, risk, and rollback capability.
4. Compare Recreate, Rolling Update, Blue-Green, and Canary in contexts involving approvals, time limits, and evidence retention.
5. Design pipelines with pre-release checks, approvals, in-release monitoring, and post-release record closure.

## 1. Analyzing Compliance Requirements Before Choosing a Strategy

### 1.1. Compliance Is a Set of Organizational Constraints

Compliance requirements can stem from laws and regulations, industry standards, customer contracts, information security policies, operational procedures, or SLA/SLO commitments. Never assume every organization shares the exact same requirement set. Identify the source of each requirement and who holds authority to interpret it before turning it into deployment rules.

Questions that usually require clarification:

- **Change scope:** which services, environments, data, and user groups are affected?
- **Data classification:** does the change affect personal data, financial data, sensitive data, keys/passwords, or regulated workflows?
- **Access rights:** who may build artifacts, deploy to production, modify traffic routing configs, or alter data schemas?
- **Approvals:** is sign-off required from the service owner, operations, security, data governance, or customers? Is two-person independent approval required?
- **Timing:** are there change windows, change freeze periods, day/hour restrictions, or advance notice obligations?
- **Evidence:** how long must tickets, test results, approver identities, image digests, deployment logs, monitoring results, and post-implementation reviews be retained?
- **Recovery:** what RTO/RPO applies, are verified backups/restores required, and who is authorized to trigger a rollback?

Distinguish three types of conditions:

| Condition Type | Meaning | Verifiable Example |
| --- | --- | --- |
| **Pre-release mandatory** | Cannot start or promote if unmet | Approved ticket; image scanned; required tests passed; migration planned; inside change window |
| **In-release controls** | Must hold throughout the rollout | On-call engineer monitoring; metrics within bounds; Canary ratio within cap; no unapproved out-of-scope edits |
| **Post-release evidence** | Proves the change followed process and achieved outcomes | Deployed version; timestamps; executor; health check results; promote/rollback decision; incident link if any |

A requirement written only in documentation without an owner, verification method, or storage location is hard to enforce consistently. Express it as a concrete rule, e.g., "Production only accepts images approved by digest with a valid change ticket"; then specify which system checks that rule and what evidence is stored.

### 1.2. Classifying Change Risk

Not every change requires the same approval tier. An internal risk matrix can classify changes, provided criteria and authority are agreed upon. For example:

| Illustrative Risk Tier | Change Characteristics | Controls Typically Considered |
| --- | --- | --- |
| **Low** | Small change, narrow scope, automated tests present, no schema or permission changes | Pipeline gates, service owner confirmation via standard workflow, post-release monitoring |
| **Medium** | Affects multiple instances or integrations, config changes, requires explicit recovery plan | Change ticket, service owner and operations approval, deployed within permitted hours |
| **High** | Touches sensitive data, security, payments, hard-to-reverse migrations, broad impact, or high downtime risk | Specialist review, independent policy-based approval, backup/restore verification, comms plan, and rehearsed rollback |
| **Emergency** | Must patch a critical vulnerability or resolve an active service incident | Organization-defined emergency change process, on-call authority sign-off, rationale logged, and post-review within deadline |

This is an illustrative classification, not a legal standard or universal rule across all enterprises. Risk tiers should weigh both **probability of failure** and **impact severity**. A few-line config change can be high risk if it exposes data or locks out all customers.

### 1.3. Turning Requirements into Evidence

A change record can capture the following information:

| Information Field | Content to Record |
| --- | --- |
| Change ID | Unique ticket or change request identifier |
| Purpose and scope | Release rationale, affected services, environments, regions, and user groups |
| Version | Artifact/image digest, commit, or release ID; avoid recording mutable tags alone |
| Risk classification | Risk tier, expected impact, and justification |
| Verification results | Tests, scans, smoke tests, data compatibility checks, and staging outcomes |
| Execution plan | Deployment strategy, on-call staff, schedule, traffic shift steps, and stop criteria |
| Recovery plan | Rollback triggers, steps, estimated time, decision owner, and data recovery limits |
| Approvals | Approvers, roles, timestamps, approved scope, and accepted exceptions |
| Outcome | Start/end timestamps, final version, metrics, encountered errors, and rollback/promote decision |

Never place secrets, tokens, or sensitive customer data into tickets or logs just to produce evidence. Use links to access-controlled repositories following your organization's retention policy.

## 2. Designing the Approval Workflow

### 2.1. Who Proposes, Approves, and Executes?

Separation of duties reduces the risk of one person creating, approving, and deploying a high-impact change alone. The degree of separation depends on policy and team size; smaller teams may use compensating controls such as independent post-approval, immutable audit logs, or shift-based peer reviews.

| Role | Typical Responsibilities |
| --- | --- |
| Proposer / developer | Describes the change, test evidence, scope, risks, and rollback plan |
| Service owner / Product owner | Confirms business purpose, user impact, suitable timing, and acceptance criteria |
| Operations / SRE | Reviews capacity, health checks, alerts, dependencies, change window, and recoverability |
| Security / data governance | Reviews changes involving access rights, sensitive data, trust boundaries, or specialized controls |
| Change approver | Authorizes execution within authority; confirms conditions, scope, and timing |
| Deployer / release controller | Executes strictly the approved artifact and plan, logs results, halts on threshold breach |
| Post-release verifier | Checks service health, business behavior, evidence, and closes the record |

One individual may wear multiple hats in small organizations, yet conflicts of interest and compensating controls must be explicit. Having an automated deployment pipeline does not eliminate approval accountability: the pipeline must validate authorization and possess permissions strictly scoped to the target.

### 2.2. Where Should Approval Gates Be Placed?

A workflow can be designed as follows:

```mermaid
flowchart TD
    A[Propose change and Change ID] --> B[Build immutable artifact]
    B --> C[Test, scan, policy check]
    C --> D{Mandatory checks passed?}
    D -- No --> X[Block release, save results]
    D -- Yes --> E[Assess risk and recovery plan]
    E --> F{Authorized approvals complete?}
    F -- No --> X
    F -- Yes --> G{Inside change window?}
    G -- No --> H[Wait for valid window]
    H --> G
    G -- Yes --> I[Deploy per approved strategy]
    I --> J[Health checks and metrics observation]
    J --> K{Promote criteria met?}
    K -- No --> L[Stop, roll back, or handle incident]
    K -- Yes --> M[Complete release and archive evidence]
```

Gates must sit at appropriate points:

1. **Pre-build or pre-production-artifact creation:** check source code, dependencies, secrets, licenses, and security policies per workflow.
2. **Pre-production:** confirm artifact tested, matches ticket, has required approvals, targets the right environment, and falls within permitted hours.
3. **Mid-rollout:** require manual sign-off or automated evaluation before each scope expansion for high-risk changes.
4. **Post-rollout:** verify metrics, smoke tests, and live running version; close the change record or open an incident on failure.

Approvals must bind to **the exact artifact, environment, scope, and timeframe**. If an image is rebuilt after approval, its digest changes, or scope expands to another service, re-evaluate per process. Never rely on a generic "Approve" button that hides what the approver is actually authorizing.

### 2.3. Access Controls in Kubernetes and Cloud Platforms

Technical controls can reinforce the governance workflow:

- **RBAC:** grant least privilege to users and ServiceAccounts; separate read, workload edit, traffic routing edit, and cluster admin permissions where appropriate.
- **Identity and audit:** use traceable human/service identities; retain API/control-plane audit logs per platform capabilities and configs.
- **Admission/policy checks:** block non-compliant manifests, such as unverified image sources, missing resource limits, or required security settings.
- **Artifact integrity:** reference image digests, verify build provenance/signatures if adopted by the org, and restrict mutable tags on controlled releases.
- **Secrets:** use secret managers and scoped access; never embed credentials in manifests, pipeline logs, or tickets.
- **GitOps or pipelines:** store config changes under review, link commits to Change IDs, and restrict production deploy permissions.

For example, a pipeline might use a deploy identity restricted to updating Deployments inside the service's namespace. A separate workflow may grant Gateway/Ingress edit rights to operations. Exact setups depend on cluster architecture, cloud provider, and organizational policy; Kubernetes RBAC does not replace change process approvals on its own.

## 3. Selecting Maintenance Windows and Release Windows

### 3.1. Distinguishing Time Window Types

- **Maintenance window:** a timeframe when a service may experience downtime or operational impact that has been announced and approved.
- **Change window:** a timeframe permitted for executing production changes under governance rules; not every change requires downtime.
- **Release window:** hours when the release team has adequate staffing, tooling, and support to deploy, observe, and handle incidents.
- **Change freeze:** a period restricting or banning changes, typically during peak seasons, audits, major events, or system instability.

Organizations may use varying terminology. Explicitly specify start/end times, time zones, affected systems, on-call staff, and exception rules. Never assume "permitted to deploy" equals "permitted to cause downtime."

### 3.2. How to Determine the Right Timeframe

Analyze at least the following factors:

1. **Service usage patterns:** peak hours, accounting closes, batch schedules, sales events, or special load windows.
2. **Dependencies:** databases, queues, identity providers, DNS, third-party APIs, downstream systems, and shared services.
3. **Downtime impact:** can requests be rejected, queued, switched to read-only, or do customers require advance notice?
4. **Recoverability:** is there enough time inside the window to deploy, observe, roll back, and verify? Is on-call coverage continuous?
5. **External constraints:** SLAs, contracts, customer schedules, notice periods, or change freezes.
6. **Time zones and regions:** users, on-call teams, and systems across regions may have different peak hours.

Do not blindly pick the hour with lowest traffic. If zero engineers familiar with the system are on call then, vendors are unreachable, or insufficient time remains to roll back before the window closes, that slot may actually carry higher risk.

### 3.3. Working Backward from the End of the Window

Suppose the organization permits changes from 01:00 to 03:00 Vietnam time. A schedule might allocate time as follows (illustrative only; adjust per service):

| Time | Activity | Condition to Proceed |
| --- | --- | --- |
| Before 01:00 | Finish reviews, backup/restore checks if needed, verify artifacts, send notices, confirm on-call | Valid ticket and approvals |
| 01:00–01:15 | Pre-release checks, health baseline, capacity, and dependencies | Baseline normal; exact image digest |
| 01:15–02:00 | Execute planned rollout or cutover | Health/readiness pass, error thresholds unbreached |
| 02:00–02:30 | Smoke tests, monitor metrics and business flows | No regression exceeding thresholds |
| 02:30–02:45 | Buffer for rollback or incident response | Sufficient recovery time left before deadline |
| 02:45–03:00 | Verify state, record evidence, and close change window | Owner accepts result; ticket updated |

If the rollout has not finished by the **rollback decision deadline**, do not push forward merely because work already started. The plan must specify a safe stop point, how to keep the service stable, and who decides. An expiring window must never be used as an excuse to skip checks.

## 4. Comparing the Four Strategies in a Compliance Context

All strategies require tickets, checks, accountable owners, and policy-mandated evidence. Differences lie in how versions swap, blast radius, resources, rollback capability, and which time constraints they suit.

### 4.1. Recreate

Recreate stops old instances before starting new ones. It is straightforward when downtime is allowed and two versions cannot run simultaneously.

- **Downtime:** typically incurs a service gap between stopping the old version and the new version passing readiness.
- **Resources:** lower than strategies maintaining two concurrent versions, though capacity is still needed to start the new version.
- **Risks:** users lose access during replacement; if the new version fails, restarting the old version consumes additional time.
- **Compliance/approval:** usually requires explicit approval for permitted downtime, user notifications, and a change window if service-impacting. Suitable for internal apps or systems with fixed maintenance schedules.
- **Rollback:** relaunch the old artifact; budget time inside the window and confirm data remains compatible.

Recreate does not automatically simplify compliance requirements. Changes to data, access permissions, or security components still require corresponding reviews.

### 4.2. Rolling Update

Rolling Update replaces instances in batches, keeping part of the workload serving while the new version spins up.

- **Downtime:** can approach zero with sufficient replicas, capacity, readiness, connection handling, and cross-version app compatibility. No absolute guarantee.
- **Resources:** controllable via `maxSurge` and `maxUnavailable`; requires extra resources for new Pods during transition.
- **Risks:** multiple versions coexist; bugs can spread as rollout advances. Monitor per version and halt early if thresholds breach.
- **Compliance/approval:** fits release windows when continuous operation is required; procedures should specify pause/resume criteria and who may advance rollouts.
- **Rollback:** revert to the prior revision or image; swapping workloads does not undo migrations or side effects.

### 4.3. Blue-Green

Blue-Green keeps Blue serving while standing up Green with the new version. Once Green passes checks, the router, load balancer, or Service switches to Green.

- **Downtime:** cutover can be quick and low-disruption when routing, connections, and capacity are properly prepared.
- **Resources:** usually high because two environments or workload groups run in parallel.
- **Risks:** most traffic can shift to Green at once; if a bug slips past testing, blast radius expands rapidly.
- **Compliance/approval:** useful when independent pre-cutover verification and a crisp approval gate right before flipping traffic are desired. Records should capture who approved cutover timing and proof Green passed criteria.
- **Rollback:** switch traffic back to Blue if Blue remains active and compatible with data written by Green.

### 4.4. Canary

Canary sends a small slice of requests or users to the new version, observes, and expands scope step by step.

- **Downtime:** can approach zero with sound routing and capacity; errors can still affect the Canary cohort.
- **Resources:** requires keeping Stable and Canary running concurrently; may require a service mesh, ingress/load balancer, or progressive delivery controller.
- **Risks:** bounds initial blast radius and scales up in steps; effectiveness depends on metrics, traffic volume, and version attribution.
- **Compliance/approval:** fits high-risk changes needing stepped checkpoints. Policies may require human approval before each percentage ramp or permit automated promotion within pre-approved bounds.
- **Rollback:** drop Canary weight to 0 and keep Stable; inspect data/side effects generated during Canary.

### 4.5. Selection Comparison Table

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime | Usually present | Can be very low | Can be very low | Can be very low |
| Extra resources | Low | Low to moderate, per surge | High, often nearly double workload | Moderate to high, per ratios and routing stack |
| Initial blast radius | Entire service during swap | Grows batch by batch | Usually shifts most/all at cutover | Starts small, grows gradually |
| Key approval gate | Before stopping old version | Before rollout and on resume if needed | Before cutover to Green | Before each promotion or per approved policy |
| Maintenance window fit | When downtime is acceptable | When service must stay up with active monitoring | When crisp cutover is needed with parallel capacity | When staged risk reduction and sufficient metrics exist |
| Revert capability | Slower, restarts old version | Reverts to old revision/image | Can be fast via traffic switch | Can be fast by dropping Canary to 0% |
| Data risk | Depends on migration | Two versions may write concurrently | Green may have written data before reverting to Blue | Stable and Canary may write concurrently |

No strategy replaces change approvals, testing, monitoring, or recovery plans. A Canary lacking metrics and stop criteria is merely traffic splitting; a Blue-Green lacking data checks can still fail to roll back.

## 5. Designing Release Gates and Observability on Kubernetes

### 5.1. Pre-Deployment Prerequisites

For a Kubernetes service, a pre-release checklist may include:

- Valid Change ID with approved scope and window.
- Artifact pinned by exact digest, traceable build provenance, mandatory scans and tests passed.
- Reviewed manifests; namespace, cluster, and context match production.
- Replicas, quotas, node capacity, and resource limits suffice for the chosen strategy.
- Appropriate readiness/startup/liveness probes; Service/Ingress/Gateway selects the right workload.
- Backward-compatible migrations; backup/restore verified if risk tier requires it.
- Dashboards, alerts, logs/traces, on-call coverage, stop criteria, and rollback commands ready.

Steps can be automated via pipelines, policy engines, or GitOps controllers. An approver must see enough context to decide responsibly; never send a bare "deploy production?" prompt lacking Change ID, digest, scope, and risk.

### 5.2. Controlled Rolling Update Example

The trimmed manifest below illustrates a 4-replica Deployment allowing at most one extra Pod while avoiding proactively dropping available Pods below desired count during rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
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
        - name: api
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

`REPLACE_WITH_APPROVED_DIGEST` is a placeholder; replace it with the actual verified digest before applying. This config requires capacity for the surge Pod. If the cluster lacks capacity or new Pods fail readiness, rollout may stall until the progress deadline and require intervention.

Illustrative check commands:

```bash
kubectl -n production rollout status deployment/orders-api --timeout=300s
kubectl -n production get deployment orders-api
kubectl -n production get pods -l app=orders-api
kubectl -n production rollout history deployment/orders-api
```

If bugs appear and policy permits rollback:

```bash
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

Pipelines should log commands/results, executing human or service identity, timestamps, Change ID, and digest. Never store credentials in logs. `rollout status` only reflects Deployment rollout progress; smoke tests and business metrics are still required.

### 5.3. Pause/Resume and Mid-Rollout Approvals

In workflows requiring verification after an initial update batch, operators can pause a Deployment rollout:

```bash
kubectl -n production rollout pause deployment/orders-api
```

After verifying against approved criteria, resume:

```bash
kubectl -n production rollout resume deployment/orders-api
```

Pause/resume controls Deployment progression; it is not a full approval system. Restrict who can run these commands, log decisions, verify the exact Change ID, and set timeouts/escalations if a rollout stays paused too long. Never leave a rollout paused with nobody accountable.

### 5.4. Blue-Green and Canary Require Routing Control

With Blue-Green, maintain two Deployments and swap the Service selector after Green passes checks. Record pre/post configs, cutover approver, switch timestamp, and criteria for switching back to Blue.

With Canary, standard Kubernetes Services do not automatically split exactly 5% of requests to the new version. Use a routing component supporting weights or user cohorts, such as an Ingress/load balancer, service mesh, or compatible progressive delivery controller. Splitting Pod counts does not guarantee exact request ratios due to keep-alive, session affinity, and uneven request weights.

In both cases, approvers must clearly understand:

- Is traffic split by request, connection, header, cookie, or user cohort?
- Do metrics separate Stable and Candidate?
- Where are promote, pause, and rollback conditions defined?
- Who holds permission to alter routing, and who verifies the change?
- If the pipeline or controller disconnects mid-way, how is the final traffic state verified?

## 6. Health Checks, Data, and Recovery Evidence

### 6.1. Defining Measurable Stop Criteria

Before opening the change window, agree on baselines and stop thresholds. Illustrative examples (not universal thresholds):

| Signal | Question to Answer | Action If Approved Threshold Breached |
| --- | --- | --- |
| Readiness | Can new Pods accept requests? | Pause rollout, inspect logs and dependencies |
| 5xx/timeout rate | Are errors rising vs. baseline or Stable? | Stop promote; roll back if regression confirmed |
| p95/p99 latency | Does latency breach SLO or change plan bounds? | Hold traffic, check saturation and dependencies |
| CPU/memory/restarts | Are there abnormal OOMs, throttling, or restarts? | Halt rollout, investigate resources/config |
| Business KPIs | Are order creation, payments, or transactions degrading? | Trigger stop criteria per business owner |
| Database/queue | Are migrations, replication lag, or backlogs abnormal? | Halt next step, handle data per runbook |

Thresholds require observation windows, baselines, and rules for missing data. Never promote solely because dashboards show no alerts if telemetry dropped or sample counts are insufficient.

### 6.2. Data Compatibility Governs Rollback Feasibility

Rolling Update, Blue-Green, and Canary often cause old and new versions to run concurrently. Follow **expand → migrate → contract**:

1. **Expand:** add new structures so the old version can still read/write; avoid dropping or repurposing active columns.
2. **Migrate:** deploy a version supporting the new data contract, backfill/reconcile data, and verify consumers.
3. **Contract:** drop old structures only once no instances/consumers use them and the approved rollback window has expired.

Cross-check databases, message/event schemas, caches, sessions, tokens, and API clients. Rolling back workloads does not reverse written data or emitted messages. If a migration is irreversible, evaluate and approve a forward-fix, restore, or compensation plan upfront.

### 6.3. Closing the Release Record

Post-release, update the Change ID with:

- Actual deployed version/digest and modified environments.
- Start time, end time, pause/resume/promote timestamps, and executor identities.
- Readiness, smoke test, metric, and business verification outcomes.
- Final decision: success, rollback, forward-fix, or opened incident; accountable owner.
- Deviations from plan, rationale, and follow-up actions.

If rolled back, record the restored version, recovery duration, impacted data or requests, and post-recovery checks. Evidence should let an uninvolved reviewer reconstruct everything that happened.

## 7. Real-World Scenarios and Decision-Making

### Scenario A — Internal Service with Maintenance Schedule

An internal reporting app is only used during business hours. The owner permits a 20-minute outage at 22:00; the cluster is resource-constrained and the app cannot run two versions concurrently.

**Analysis:** Recreate can fit if testing confirms stop/start and smoke tests complete inside 20 minutes. Obtain window approval, notify users, stage the old image, and budget rollback time. If recovery cannot be proven inside the window, pick another schedule or redesign deployment mechanics.

### Scenario B — Continuously Operating Transaction API

The API runs multiple replicas, prohibits intentional outages, and has cluster capacity for one surge Pod. Both versions operate cleanly against the current schema.

**Analysis:** Rolling Update with `maxSurge: 1`, `maxUnavailable: 0` is a reasonable candidate. Verify readiness, graceful shutdown, connection draining, compatibility, and cluster scheduling headroom. Bind approval to a specific digest; staff on-call monitoring, stop thresholds, and a `rollout undo` plan. Never promise zero downtime from those two parameters alone.

### Scenario C — Payment Service Needing a Crisp Cutover Gate

Operations wants to validate the entire new version in an isolated environment prior to shifting traffic; budget allows maintaining two environments briefly.

**Analysis:** Blue-Green establishes a clean pre-cutover approval gate. Confirm Green passed smoke tests, capacity, and security policies; identify who may flip routing; verify Blue can read data written by Green before relying on rollback. The change window must cover cutover, observation, and revert time if needed.

### Scenario D — High-Risk Billing Logic Change

The system has high request volume, per-version metrics, and a weighted-routing router. The business owner requires capping initial blast radius and reviewing results before scaling up.

**Analysis:** Canary fits. The change record must document traffic steps, observation durations, 5xx/latency and billing KPI thresholds, and promotion authority. If metrics breach bounds, drop Canary to 0 and verify Stable; reconcile transactions processed by Canary before closing the incident/change.

### Scenario E — Critical Vulnerability During a Change Freeze

A library has a critical vulnerability affecting production. Organizational policy currently enforces a change freeze.

**Analysis:** Do not bypass the freeze unilaterally. Trigger the organization's defined emergency change workflow, assess impact scope, log rationale, obtain approval from authorized on-call leadership, and choose a risk-reducing strategy. Even an expedited release must preserve evidence, post-deploy checks, and timely post-implementation review. Exception authority must be predefined, not invented mid-deployment.

## 8. Pre-, Mid-, and Post-Release Checklists

### Pre-Release

- [ ] Identified compliance sources and classified change risk tier.
- [ ] Change ID accurately states service, environment, scope, and artifact digest.
- [ ] Mandatory tests, scans, reviews, and policy checks passed.
- [ ] Authorized approvers signed off on exact scope, timing, and version.
- [ ] Change/maintenance window valid; no violation of change freeze or notice rules.
- [ ] Strategy, capacity, health checks, stop criteria, and on-call staff ready.
- [ ] Data compatibility, backup/restore, and rollback assessed per risk tier.

### Mid-Release

- [ ] Confirmed cluster, namespace, image digest, and Change ID before acting.
- [ ] Logged start time, executor, and routing/replica changes.
- [ ] Monitored readiness, errors, latency, resources, dependencies, and business KPIs.
- [ ] Promoted/resumed only after passing criteria and required approvals.
- [ ] Halted or rolled back on threshold breach; raised incident per process.
- [ ] Tracked remaining change window time and rollback decision deadline.

### Post-Release

- [ ] Smoke tests and business verification passed; live version matches plan.
- [ ] Confirmed no rollouts or routing edits remain in unexpected states.
- [ ] Archived approvals, logs, metrics, digests, outcomes, and deviations in the record.
- [ ] If rolled back or incident occurred, recorded recovery duration and data impact.
- [ ] Service owner confirmed outcome; closed change record or handed off follow-up actions.

## 9. Common Process Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Generic approval not bound to digest or scope | Final deployed artifact may differ from approved artifact | Bind approvals to release ID, digest, environment, and expiration |
| Deployer self-approving high-risk changes | Lacks independent verification | Enforce separation of duties or auditable compensating controls |
| Picking low-traffic hours with zero on-call coverage | Prolonged outages, inability to roll back | Schedule around traffic, dependencies, and support availability |
| Starting too late in the change window | Insufficient time left for observation or recovery | Work backward, set stop deadlines, and reserve rollback buffer |
| Treating `kubectl apply` success as release success | Workloads may be unready or business logic broken | Verify rollout, smoke tests, metrics, and KPIs |
| Canary lacking per-version routing/metrics | Unknown actual traffic share and hidden errors | Use supporting routers and segmented telemetry |
| Rollback swapping images while ignoring schemas | Old version fails to read new data | Design backward-compatible migrations and data recovery plans |
| Undocumented emergency exceptions | Cannot prove who authorized or why | Log immediately and complete post-review per defined process |

## 10. Practice Exercises

### Exercise 1 — Defining Approval Conditions

A release modifies an API and adds a database column. Write at least five prerequisites before production, specifying which are automated by the pipeline and which require human approval.

**Hint:** compatibility tests, migration plan, image digest, permission review, ticket/Change ID, service owner sign-off, risk-tiered approver, valid window, and rollback plan.

### Exercise 2 — Choosing a Maintenance Window

A service serves customers in Vietnam and Singapore, with a reconciliation batch at 01:00 UTC. The deployment team only has on-call engineers in Vietnam. Propose how to select the window and whom to notify.

**Hint:** convert and state time zones explicitly; analyze peak hours in both regions; avoid batch runs and related dependencies; confirm on-call can handle downstreams; verify SLAs and notice obligations before locking.

### Exercise 3 — Selecting a Strategy Under Resource Limits

The cluster only has room for 1 extra Pod; the API runs 4 replicas and must stay online. The team wants a 5% Canary, yet lacks a weighted traffic router. Propose an immediate approach and the capabilities needed to enable Canary.

**Hint:** Rolling Update can fit with `maxSurge: 1`, `maxUnavailable: 0` given readiness/capacity and compatible data. Percentage-based Canary requires a supporting router/controller, per-version metrics, and promote/rollback criteria. Splitting replica counts does not guarantee 5% of requests.

### Exercise 4 — Decision Inside a Change Window

Inside a 60-minute window, a 5% Canary shows error rates below threshold, yet p95 latency rose 30% over Stable. Business dashboards lack enough data. The approver is offline.

Decide whether to ramp to 25%, state required evidence, and list next actions.

**Hint:** do not ramp while a critical signal degrades and KPIs lack sufficient data. Pause per runbook, investigate root cause/telemetry, contact an authorized delegate, or enforce pre-approved stop criteria. Watch the rollback decision deadline; never invent new approval authority on the fly.

## Key Takeaways

- Compliance must translate into **verifiable checks, accountable owners, and retained evidence**.
- Approvals must bind to the exact **artifact, environment, scope, and timeframe**; high-risk changes may require separation of duties.
- Maintenance, change, and release windows serve different purposes; timing must account for traffic, dependencies, on-call coverage, and rollback buffer.
- Recreate fits when downtime is allowed; Rolling Update replaces in batches; Blue-Green creates a cutover gate; Canary caps initial traffic and steps up by metrics.
- Kubernetes and cloud platforms provide execution primitives, while approvals, policies, routing, monitoring, and records must be designed as an end-to-end process.
- Application rollback does not automatically undo data changes. Schema compatibility and recovery plans must be evaluated prior to release.

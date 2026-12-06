# Selecting a Pilot Application and Initial Deployment Scope

Moving applications onto a container orchestration platform changes how applications are built, deployed, connected, stored, scaled, and operated. If multiple systems are migrated at once, a failure in networking, identity, storage, or release workflows can cause widespread impact and obscure root causes. Therefore, start with a pilot application whose scope is small enough to control yet representative enough to validate core platform capabilities.

A pilot is not a trivial single-Pod demo. It must validate a realistic operational path: from source code and image, through CI/CD or GitOps, to Deployment/Service, configuration, secrets, networking, observability, rollout, rollback, and on-call support. The first application should carry manageable risk, have willing owners, measurable outcomes, and a tested rollback path.

## Objectives of a Pilot

A good pilot must answer key questions before scaling up migration:

- Does the application run reliably inside containers and on Kubernetes?
- Do dependencies—DNS, networking, databases, identity, storage, and external APIs—work properly?
- Are the build, release, rollout, and rollback processes repeatable?
- Are requests/limits, scheduling, readiness, autoscaling, and disruption policies appropriate?
- Do metrics, logs, traces, alerts, and runbooks enable operations to detect and resolve incidents?
- Do security policies, RBAC, Secret handling, and image trust meet requirements?
- Do cost, operational effort, and recovery time align with targets?

A pilot also uncovers missing platform pieces before many applications depend on them. For example, an application might deploy successfully yet fail to receive traffic due to ingress/DNS issues; or Pods might start yet fail to fetch credentials from the secret manager. Discovering these gaps in a small scope reduces risk for later migration waves.

## Choosing an Application with Appropriate Complexity and Risk

A pilot application should balance three factors: controllability, representativeness, and learning value. Choosing an overly trivial app may test only image pulls and Pod startup; choosing a critical, heavily stateful, dependency-dense system upfront can turn the pilot into a massive re-architecture project.

### Traits of a Suitable Candidate

- Clear business owner and technical owner.
- Request/job flows, dependencies, and data usage can be clearly described.
- Has a test suite or clear way to verify business behavior.
- Has a non-production environment close to production.
- Can be packaged into an image without major architectural rewrites.
- Supports incremental traffic shifting and halting migration when needed.
- Latency, error rate, throughput, resource usage, and recovery time can be measured.
- Impact is low enough to experiment safely yet close enough to real module workloads.

An internal stateless API, an asynchronous worker holding no local data, or a moderate-traffic supporting service often makes a strong candidate. They allow testing Deployment, Service discovery, configuration, secrets, probes, resource requests/limits, HPA, observability, and release workflows without immediately tackling large database migrations.

### Candidates Better Deferred Past the First Pilot

- Payment, identity, or core data systems, or services directly tied to safety/compliance.
- Monoliths running tightly coupled components in shared processes with poorly understood OS or hardware dependencies.
- Large databases or stateful workloads lacking reliable backup/restore and consistency testing.
- Applications keeping local sessions or files without a plan to move to external state/shared storage.
- Systems lacking owners, tests, logs, or any way to verify correctness post-migration.
- Applications depending on endpoints, firewalls, or credentials outside the project team's control.
- Systems without a rollback option or with irreversible data cutovers.

These candidates are not necessarily unsuitable for Kubernetes. They simply require deeper discovery, data design, testing, and operational planning before migration.

## Building a Workload Catalog and Profile

Before selecting, gather information from existing manifests, pipelines, monitoring, architecture docs, and owner interviews. Do not judge solely by application name or container count.

| Information Group | Questions to Answer |
|---|---|
| Business | Who does the app serve, what functions does it perform, what is its criticality and required uptime? |
| Runtime | Language, runtime, OS, CPU architecture, ports, process model, and shutdown behavior? |
| Traffic | Average/peak request rates, bursts, concurrency, latency, and hourly/daily patterns? |
| State | Sessions, local files, caches, databases, queues, transactions, and where data must persist? |
| Dependency | DNS, databases, brokers, APIs, identity providers, filesystems, license servers, and external services? |
| Network | Ingress/egress, ports, protocols, TLS, IP allowlists, proxies, NAT, and private links? |
| Identity/secrets | User identities, ServiceAccounts, credentials, certificates, rotation, and least privilege? |
| Resource | CPU, memory, disk, IOPS, network, GPU, process/thread counts, and current limits? |
| Delivery | Source repos, builds, image registries, deployment methods, release cadence, and rollback? |
| Reliability | SLIs/SLOs, error budgets, RPO/RTO, retries, timeouts, graceful shutdown, and failover? |
| Operations | Owners, on-call, runbooks, alerts, support windows, audits, and change processes? |
| Constraints | Data residency, compliance, licensing, vendor support, and maintenance windows? |

The profile should note both data sources and confidence levels. If peak CPU is estimated from a single observation, explicitly record the assumption; never treat that figure as a capacity commitment. For applications lacking metrics, add observability prior to or during discovery.

### Example Workload Profile

```yaml
application: catalog-query-api
owner:
  business: catalog-product
  technical: team-catalog
criticality: medium
workload_type: stateless-api
runtime:
  language: java
  version: "21"
  container_port: 8080
traffic:
  average_rps: 120
  peak_rps: 650
  peak_duration: 15m
  latency_target:
    p95: 300ms
state:
  local_session: false
  persistent_files: false
  database: catalog-db
dependencies:
  - catalog-db
  - internal-auth
  - product-events
resources:
  cpu_request: 500m
  memory_request: 768Mi
availability_slo: 99.9%
rollback:
  method: route-traffic-to-previous-version
  data_change: none
```

These values only illustrate profile structure. Replace them with real measurements and owner sign-off. A solid workload profile covers normal operating conditions alongside peak traffic, dependency failures, and recovery times.

## Assessing Readiness Before Entering the Pilot

Do not admit an application into a pilot merely because its image builds cleanly. Check readiness across three categories.

### Application Readiness

- Process runs in the foreground and handles `SIGTERM` for controlled shutdown.
- No reliance on fixed hostnames, IPs, or local filesystems.
- Shared sessions and state are externalized or have a clear design.
- Timeouts, retries, and connection pools are bounded.
- Appropriate readiness/liveness/startup probes matching application semantics exist.
- Tests verify core functionality after startup and after dependency reconnection.
- Logs write to stdout/stderr or are collected through an agreed mechanism.

### Data and Dependency Readiness

- Inventory exists for endpoints, ports, protocols, DNS, TLS, and network allowlists.
- Credentials have an authoritative store and rotation workflow.
- Database/schema is compatible with the new application version.
- Tested backup/restore exists if the pilot modifies data.
- Plan exists for message redelivery, duplicate requests, and idempotency for workers.
- Fallback behavior exists when external dependencies slow down or become unavailable.

### Operational Readiness

- Named owners and on-call responders exist.
- Minimal dashboards, logs, alerts, and runbooks are in place.
- Initial resource requests/limits and namespace quotas are defined.
- RBAC, Pod Security, image source, and network access policies are ready.
- Procedures exist to deploy, rollback, scale, and halt the pilot.
- Sufficient cluster capacity and quota exist for the workload plus rollout surge headroom.

If a mandatory condition is unmet, turn it into a discovery action item or select another candidate. Never mark an application "ready" solely because its Pod status is `Running`.

## Scoring and Ranking Candidates

Once mandatory conditions are checked, a weighted matrix can compare multiple candidates. Scores from 1–5 should be justified with evidence, not gut feelings.

| Criterion | Illustrative Weight | High Score When |
|---|---:|---|
| Manageable business risk | 20% | Limited blast radius, fallback exists, not on critical path. |
| Technical readiness | 20% | Tests exist, image builds cleanly, state/dependencies clear, minimal code changes. |
| Representativeness | 15% | Exercises platform capabilities needed in later waves. |
| Measurability | 15% | Baseline, SLIs/SLOs, metrics, logs, and pass/fail criteria exist. |
| Rollback capability | 15% | Traffic can be rerouted back, data is compatible, rollback is tested. |
| Owner availability | 10% | Team has bandwidth, decision authority, and on-call support. |
| Learning value | 5% | Outcome resolves risks or standardizes workflows for many workloads. |

Total score:

\[
Score = \sum_{i=1}^{n} Weight_i \times Rating_i
\]

Normalize weights to sum to 1. For instance, a candidate scoring 4/5 on a 20%-weighted criterion contributes 0.8 points on a 5-point scale. You can set an internal threshold like 3.5/5 for prioritization, though thresholds never override hard constraints.

### Hard Constraints Must Be Checked Before Scoring

A candidate is disqualified or deferred if it fails mandatory requirements, for example:

- Lacks permission to move data or fails data residency rules.
- Vendor does not support the new runtime/OS/architecture.
- No owner exists or testing is prohibited.
- Lacks backup/restore or rollback for irreversible data changes.
- Critical dependency is unreachable from the target environment.
- Cannot protect credentials or satisfy baseline security requirements.

Never allow strong scores on other criteria to offset a mandatory violation. Clearly document why a candidate was excluded and what conditions must be met for re-evaluation.

## Choosing a Migration Strategy Fitting the Candidate

A pilot needs a clearly defined migration strategy. Common directions include:

| Strategy | Description | When Appropriate | Risks to Control |
|---|---|---|---|
| Rehost | Package and move runtime mostly as-is to new infrastructure. | App is already container-compatible with minimal code changes. | May carry legacy constraints into the new environment. |
| Replatform | Adjust config/runtime to use new platform capabilities. | Need probes, external config, managed identity, service discovery, or autoscaling. | Operational and config changes can affect behavior. |
| Refactor | Modify architecture or code to exploit platform, split services, or externalize state. | Clear long-term goals and sufficient testing resources. | Large scope; hard to separate migration bugs from app changes. |
| Replace | Swap the application with another product/service. | Legacy system is hard to maintain or better alternatives exist. | Migrating data, workflows, and users can be complex. |

For the first pilot, usually choose rehost or bounded replatforming to validate orchestration workflows. If deep refactoring is required, split it into a separate initiative or break it down by capability to avoid changing runtime, architecture, and data simultaneously.

## Bounding the Initial Deployment Scope

The pilot scope must be written with explicit boundaries, avoiding vague statements like "move the catalog app to Kubernetes." Specify exactly which components move, which environments, which users, what traffic, and what data may be touched.

### Scope Dimensions

| Dimension | Must Specify |
|---|---|
| Application boundary | One service, one worker, or an entire service group? Which components stay put? |
| Environment | Development, staging, pre-production, or a slice of production? |
| Cluster/namespace | Target cluster, namespace, node pool, and quota? |
| User/traffic | Internal group, test tenant, traffic percentage, or specific routes? |
| Data | Synthetic data, read-only, replica copy, or live data? Any schema changes? |
| Dependencies | Which dependencies move together, and which continue running on legacy systems? |
| Duration | Pilot duration, observation window, and exit criteria? |
| Exclusions | Which features, regions, data, or services are out of scope? |
| Ownership | Who approves, deploys, monitors, rolls back, and closes the pilot? |

A sensible initial scope might be a single stateless API in a dedicated namespace, running in staging, using the existing database and broker over controlled connections, serving only test traffic, and making no schema changes. This tests deployment, networking, identity, observability, and rollouts without inflating data migration risk.

### Separating Pilot Scope from Platform Scope

An application pilot must not silently morph into a project to build out the entire platform. Distinguish which platform capabilities already exist, which are needed to run the pilot, and which are out of scope.

For example:

- **Needed before pilot:** cluster/node pools, CNI/DNS, registry, ingress or test access, RBAC, Secrets, metrics/logs, and support procedures.
- **Can be validated during pilot:** HPA, rollouts, NetworkPolicies, alert routing, workload identity, and resource quotas.
- **Can wait for later phases:** multi-region active-active, org-wide service mesh, large-scale database migrations, or advanced policy automation if not mandatory.

If the pilot exposes a missing essential platform capability, log it as a dependency/blocker and assign an owner. Do not paper over platform gaps with unrepeatable manual configuration.

## Designing Initial Kubernetes Scope for a Pilot Application

For a simple stateless application, initial resources typically include:

- Dedicated namespace and quota for the team/environment.
- Deployment with initial replica count and clear rollout strategy.
- Internal Service for discovery.
- Ingress/Gateway or test route for traffic control.
- ConfigMap for non-sensitive settings and Secret/external secret manager for credentials.
- Requests/limits and readiness/liveness/startup probes.
- ServiceAccount and least-privilege RBAC.
- NetworkPolicy for required ingress/egress flows.
- PodDisruptionBudget if workload and replica count match availability goals.
- HPA if metrics, requests, and cluster capacity are reliable.
- Dashboards, alerts, logs, and traces.

You do not need every capability enabled on day one. Select components needed to prove pilot objectives and layer in missing pieces incrementally.

### Initial Deployment Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-query-api
  namespace: pilot-catalog
  labels:
    app: catalog-query-api
    owner: team-catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-query-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: catalog-query-api
    spec:
      serviceAccountName: catalog-query-api
      containers:
        - name: api
          image: registry.example.net/catalog/query-api@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
```

Digest and probe endpoints are placeholders matching real application endpoints. This example omits a CPU limit to avoid unnecessary default throttling; that choice should follow cluster policy and load testing. `maxUnavailable: 0` with `maxSurge: 1` requires capacity for an extra Pod; if quota or node capacity is insufficient, rollouts can stall. Two replicas alone do not guarantee HA if both land on one node/zone; add topology spread constraints or anti-affinity as required.

### Service and Access Scope

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-query-api
  namespace: pilot-catalog
spec:
  selector:
    app: catalog-query-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

A `ClusterIP` Service provides only a cluster-internal endpoint. Receiving external traffic requires an Ingress/Gateway or suitable test access mechanism. Restrict routes to test user groups/tenants and verify TLS/authentication before shifting live traffic.

## Keeping Dependencies and Data Within Controllable Bounds

The first pilot should usually move a single service's runtime while keeping its existing database or data store in place, provided networking, latency, security, and licensing permit. This reduces variables changing simultaneously and isolates platform issues from data migration issues.

However, keeping the database outside the cluster does not mean it sits outside the test scope. Measure latency across the new network path, check TLS/identity, connection pools, firewalls, DNS, retries, and quotas. If the connection path from cluster to database changes, that path is part of the pilot.

For asynchronous workers, inspect queue consumer groups, visibility timeouts, redelivery, duplicate delivery, and idempotency. When migrating workers, avoid letting both old and new workers process the same message unless concurrency is explicitly designed for it. Use dedicated consumer groups or routing keys during testing.

### Avoiding Uncontrolled Dual-Writes

If the pilot changes data storage locations as well, writing simultaneously to legacy and new systems can cause divergence when one side succeeds and the other fails. Use dual-writes only with explicit retry, idempotency, reconciliation, and a clear source of truth.

For database schema migrations, prefer backward-compatible changes via the expand-and-contract pattern:

1. Expand the schema so old and new versions both function.
2. Deploy the new application capable of reading/writing the compatible schema.
3. Shift traffic and verify data.
4. Drop old fields/schemas only after all old consumers stop and rollback no longer depends on them.

If schema changes are unnecessary for the pilot, leave schemas untouched to minimize risk. Explicitly document data boundaries and any actions capable of modifying live data.

## Designing Rollouts by Traffic Tier and Blast Radius

Do not shift all traffic the instant new Pods become Ready. Scale up in tiers:

1. **No production traffic:** deploy and test via internal routes.
2. **Synthetic traffic:** run automated tests or controlled synthetic requests.
3. **Shadow traffic:** mirror request copies to the new workload without returning its responses to users; use only when side effects are disabled or isolated.
4. **Canary:** shift a small percentage of live traffic to the new version.
5. **Progressive rollout:** increase shares across observation milestones and pass gates.
6. **Full cutover:** route 100% traffic once gates pass.

```mermaid
flowchart LR
    A[Deploy in staging] --> B[Smoke and integration tests]
    B --> C[Synthetic traffic]
    C --> D{SLOs and functionality pass?}
    D -->|No| R[Rollback / fix issues]
    D -->|Yes| E[Small canary traffic]
    E --> F[Monitor errors, latency, saturation]
    F --> G{Gates passed?}
    G -->|No| R
    G -->|Yes| H[Increase traffic in stages]
    H --> I{Full-load targets met?}
    I -->|No| R
    I -->|Yes| J[Full cutover and monitoring]
```

Shadow traffic can cause duplicate writes, double emails/payments, or double database load. Use it only for read-only processing, when side effects are blocked, or when target data is isolated. Canaries also require controlling session affinity, cache warm-up, connection pools, and traffic distribution for fair comparison.

### Limiting Blast Radius

Blast radius is the scope of users, data, and services impacted if the pilot fails. Contain it using:

- Dedicated namespaces, quotas, and network policies.
- Dedicated node pools if the workload has distinct resource or trust requirements.
- Dedicated test tenants, user groups, or routes.
- Capped traffic percentages and feature flags.
- Synthetic data or isolated copies wherever possible.
- Caps on replicas, concurrency, connection pools, and rate limits.
- Preventing the pilot from altering shared resources or cluster-wide policies unnecessarily.
- Runbooks to halt traffic and revert to the previous version.

Namespaces organize workloads and apply policies, yet do not strictly isolate CPU, network, kernel, or control plane resources. If a pilot application is untrusted or requires host privileges, establish appropriate node/cluster boundaries.

## Defining Success Criteria Before Deployment

Criteria must be agreed upon before the pilot begins. Avoid vague criteria like "app runs fine" or "no major errors."

| Category | Example Pass Criteria |
|---|---|
| Functional | Smoke/integration tests pass; responses and data match baseline. |
| Availability | No outages beyond threshold; request success rate meets SLO. |
| Latency | p95/p99 stays within agreed budget under equivalent load. |
| Capacity | Handles projected peaks; no OOMs, excessive CPU throttling, or prolonged Pod Pending states. |
| Scaling | HPA/node scaling reacts within target time without overloading downstream services. |
| Rollout | Deploy/rollback completes within target time; no prolonged readiness failures. |
| Security | Images, identities, Secrets, RBAC, networking, and admission policies meet baseline. |
| Observability | Dashboards, logs, traces, alerts, and runbooks suffice to investigate pilot incidents. |
| Recovery | Pod/node failures and dependency degradation recover within chosen RTO/RPO. |
| Operations | Owners/on-call can deploy, halt, rollback, and troubleshoot using runbooks. |
| Cost | Compute, storage, network, telemetry, and effort stay within pilot budget. |

Baselines should be captured from the current application at the same load, request mix, and time window. If direct comparison is impossible, document environmental differences and the limits of any conclusions.

### Gates for Increasing Traffic

Example canary gates:

- Smoke tests and business checks pass at 100%.
- Error ratio stays within agreed delta versus baseline.
- p95 latency stays within allowed budget.
- Zero OOMKilled events, crash loops, or prolonged missing replicas.
- Database connections, queue lag, and downstream quotas remain within limits.
- Zero security policy violations or Secret exposures.
- On-call confirms dashboards and rollback mechanisms work.

Thresholds must be confirmed by owners and SREs before execution. Never increase traffic simply because the canary timer elapsed if any gate is failing.

## Planning Rollback and Abort Criteria

Rollback must be designed before cutover. For stateless applications, you can route traffic back to the old version or restore a previously released image digest/manifest. For stateful workloads, rollback is harder because data may already have changed under a new schema or format.

A rollback plan must specify:

- Triggers: which error ratio, latency, availability, data integrity, or security thresholds halt the pilot.
- Decision owner: who holds authority to halt or rollback?
- Traffic control: how to reroute traffic, zero out canary weight, or disable feature flags?
- Runtime: where the previous version's image digest, manifests, and config live?
- Data: are there schema/data changes, and can the old version read newly written data?
- Dependencies: do credentials, queue consumers, caches, DNS, or connection pools need restoration?
- Verification: how functionality, data, traffic, and alerts are checked after rollback?
- Communication: who must be notified and how incidents/changes are logged?

`kubectl rollout undo` can restore a prior Deployment revision if retained, but it does not automatically roll back database schemas, message formats, external side effects, or persisted data. Never treat that command as a complete rollback plan.

### Abort Criteria

Stop the trial or halt traffic increases when:

- Signs of data divergence, loss, or corruption appear.
- Errors/latency cross user-impacting thresholds.
- Credentials or sensitive data are exposed.
- Shared dependencies become overloaded by the pilot.
- It is unclear where the new workload is receiving traffic or writing data.
- Rollback is no longer viable or has not been tested under equivalent conditions.
- No owner/on-call responder is monitoring during the trial window.

Abort triggers should be automated where feasible, while manual stop authority and escalation contacts remain unambiguous.

## Example Pilot Plan for a Stateless API

Suppose we select `catalog-query-api`, a catalog-reading API. It already has tests, holds no local sessions, keeps its current database outside the cluster, and takes only internal traffic before a production canary.

| Phase | Scope | Checks / Completion Criteria |
|---|---|---|
| Discovery | One service, one owner, one environment. | Workload profile, dependency map, baseline, and risk review approved. |
| Containerize | Build image and push to registry. | Image runs locally/in CI; digest, vulnerability scan, and provenance recorded. |
| Deploy staging | Pilot namespace, 2-replica Deployment, internal Service. | Pods Ready, config/Secrets valid, DNS and database connectivity working. |
| Operational test | Synthetic traffic, Pod restarts, rollout, and rollback. | Functional tests pass; metrics/logs/traces and runbook work. |
| Canary | Route a controlled share of traffic. | Errors, latency, saturation, and downstream metrics pass gates. |
| Expand | Increase traffic at approved milestones. | Each milestone holds SLOs without breaching quotas/dependency limits. |
| Handover | App owner and platform assume operations. | Runbooks, alerts, access, capacity, and costs handed over. |

This example does not imply every pilot must use exactly two replicas or the same canary percentages. Tailor them to traffic, criticality, and routing capability. If no traffic routing layer supports percentage splits, use test tenants or dedicated routes instead of assuming a Kubernetes Service divides traffic by exact percentages.

## Pilot Governance and Role Assignments

A pilot needs a small team covering key roles to make decisions and resolve issues:

| Role | Responsibilities |
|---|---|
| Business owner | Confirms functionality, user scope, risk tolerance, and success criteria. |
| Application owner | Prepares code/image, config, tests, dependencies, and application rollback. |
| Platform/SRE | Provides namespace, cluster capabilities, networking/storage, policies, observability, and incident support. |
| Security | Reviews identity, Secrets, image trust, network exposure, and exceptions. |
| Data/service owner | Confirms databases/brokers, backups, quotas, consistency, and cutover if applicable. |
| Release coordinator | Manages schedule, gates, traffic steps, go/no-go decisions, and outcome records. |

One person can wear multiple hats in a small pilot, yet responsibilities must be explicitly named. Never leave rollback or data cutover decisions waiting on finding an accountable owner during an incident.

## Step-by-Step Execution Plan

1. **Compile a candidate list:** gather owner, workload type, criticality, traffic, data, and dependencies.
2. **Filter by hard constraints:** identify non-negotiable legal, security, vendor, data, and rollback blockers.
3. **Score candidates:** apply the weighted matrix and record evidence per score.
4. **Select the pilot:** agree on one workload and explicit learning goals.
5. **Write the scope:** lock environment, namespace, traffic, data, dependencies, duration, and exclusions.
6. **Measure baseline:** capture current latency, errors, throughput, resource usage, cost, and recovery behavior.
7. **Complete readiness:** finalize image, probes, config, identity, network, storage, observability, and tests.
8. **Run non-production tests:** deployment, integration, load, failure, and rollback testing.
9. **Run controlled canary:** advance traffic by gates while watching both app and dependencies.
10. **Evaluate and decide:** proceed, adjust, halt, or expand to the next migration wave.

Do not start a production pilot while baseline, owner, rollback, and abort criteria remain vague. Even if a pilot runs only in staging, validate production-like aspects such as identity, network policies, resource quotas, image registries, and release workflows.

## Pilot Output Documentation

Upon completion, assemble a documentation pack so other teams can repeat the process:

- Workload profile and dependency map.
- Candidate selection decision, hard constraints, and scoring evidence.
- Scope statement: in-scope, out-of-scope, environment, traffic, and data boundaries.
- Deployment architecture and versioned manifests/IaC.
- Baseline and post-migration measurements.
- Test plan, test evidence, and failure scenarios executed.
- Security review, policy exceptions, and owners if any.
- Runbooks for deployment, rollback, scaling, troubleshooting, and on-call.
- Preliminary TCO, capacity assumptions, and discovered limits.
- Issue log, decisions, and action items for the next migration wave.

Pilot results should explicitly separate verified capabilities, assumed capabilities, and capabilities left out of scope. This prevents overgeneralizing from a single app to the entire workload portfolio.

## Common Mistakes

- Picking the first app solely because it is tiny, failing to test essential platform capabilities.
- Picking a critical system or huge database upfront, creating excessive blast radius and too many changing variables.
- Proceeding without owners, baselines, tests, or pass/fail criteria.
- Moving an app while overlooking DNS, egress, identity, secrets, and external dependencies.
- Changing runtime, schema, networking, and architecture all at once, making root causes impossible to isolate.
- Shifting 100% of traffic the moment Pods report Ready.
- Using shadow traffic for requests with side effects without isolating data.
- Running old and new workers concurrently without duplicate-message controls.
- Ignoring capacity for rollout surge, HPA, and downstream connection limits.
- Treating `kubectl rollout undo` as a full rollback even when data/schemas changed.
- Lacking abort criteria or on-call monitoring during canary windows.
- Using one pilot's success to declare every workload migration-ready.

## Key Takeaways

Choose a pilot application based on workload profile, risk level, technical readiness, representativeness, measurability, and rollback capability. Good candidates have clear owners, understood dependencies, repeatable tests, and bounded impact. Check hard constraints before scoring; never let high scores compensate for unacceptable data, security, or compliance risks.

Initial scope must spell out service, environment, namespace/cluster, traffic, data, dependencies, duration, and exclusions. Start with zero-production-traffic deployments, proceed to synthetic or safe shadow traffic, then canary and gate-driven traffic expansion. Measure SLOs, latency, errors, capacity, security, cost, and recovery; prepare rollback and abort criteria before cutover. A successful pilot yields clear evidence, runbooks, and decisions repeatable across subsequent migration waves.

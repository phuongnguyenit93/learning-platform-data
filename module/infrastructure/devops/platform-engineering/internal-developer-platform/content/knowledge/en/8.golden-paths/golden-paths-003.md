# Designing a Complete Service Creation, Testing, Deployment, and Observability Flow

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is designed as **an internal product** enabling developers to self-serve service creation, resource provisioning, and deployment along golden paths. Capabilities such as the service catalog, templates, self-service APIs, guardrails, and operational systems only deliver value when wired into an end-to-end workflow.

This lesson focuses on designing the **create → test → deploy → observe** flow. By the end of this lesson, you will be able to:

1. Define inputs, outputs, stage transitions, and owners for each phase.
2. Design contracts connecting the developer portal, service catalog, templates, self-service APIs, provisioning systems, CI/CD, and observability.
3. Place tests, security policies, and recovery mechanisms at the right stages in the journey.
4. Trace backward from a production incident to the deployment, artifact, commit, and test results.
5. Validate a golden path using a sample service and measure developer experience.

**Running scenario:** Team **team-inventory** wants to create an HTTP service named **inventory-api**, deploy it to **dev**, and later promote releases to **staging** and **production**. API names, manifests, and tools in these examples illustrate design concepts; they are not official schemas of any specific product.

## 1. Define the Desired Outcome Before Choosing Tools

Clicking a repo creation button does not mean a service is ready to serve users. Therefore, before picking a portal, CI tool, or Kubernetes manager, define the **Definition of Done (DoD) from the developer's perspective**.

For an HTTP API golden path, a minimum verifiable outcome includes:

- Repository initialized from a currently supported template; sample code builds and runs.
- Baseline tests, pipeline config, quickstart docs, and operational guidance included.
- Service catalog contains the service record, owning team, repository, and operational links.
- `dev` environment provisioned with appropriate permissions, quotas, networking, and secret references.
- A commit passes required checks to produce an immutably identified artifact.
- A deployment uses that artifact, passes readiness/smoke checks, and serves test requests.
- Users can view service creation status, running version, logs, and dashboards.
- On failure, the interface identifies the failed step, root cause, and how to retry or reach support.

For production, the DoD adds risk-based release criteria, security gates, alert ownership, rollback strategy, data compatibility checks, and incident response procedures.

### Distinguishing Two Lifecycles

The **provisioning lifecycle** creates the repository, ownership, environments, permissions, and resources. It is triggered when creating a service or changing infrastructure requirements.

The **delivery lifecycle** repeats on every code change: commit, build, test, artifact publishing, promotion, deployment, and post-release monitoring.

These two lifecycles intersect through service metadata, environment contracts, permissions, and policies. Separating them ensures an application deployment failure does not re-trigger full infrastructure provisioning while keeping distinct histories for each action.

## 2. Architecture Diagram and Component Contracts

~~~mermaid
flowchart TD
    U["Developer"] --> Entry["Portal / CLI / Self-service API"]
    Entry --> Validate["Authentication + Schema + Policy"]
    Validate --> Orchestrator["Orchestrator: stateful operation"]
    Orchestrator --> Scaffold["Scaffolder / Template"]
    Orchestrator --> Provision["IaC / Resource provider"]
    Scaffold --> Repo["Repository + Catalog descriptor"]
    Provision --> Env["Runtime / IAM / Network / Secret references"]
    Repo --> CI["CI: lint, test, scan, build"]
    CI --> Artifact["Artifact registry + metadata"]
    Artifact --> CD["CD / GitOps: promote, rollout"]
    Env --> CD
    CD --> Runtime["Running service"]
    Runtime --> Obs["Logs / Metrics / Traces / Alerts"]
    Repo --> Catalog["Service catalog: owner + links"]
    CD --> Catalog
    Obs --> Catalog
    Catalog --> Feedback["Experience, feedback, improvement"]
    Feedback --> Entry
~~~

Three information flows coexist:

1. **Control plane:** who requested what, what is permitted, which resources are provisioned, and current operation state.
2. **Software delivery:** commit → test results → artifact → deployment in a specific environment.
3. **Operations:** the service emits health signals; alerts and telemetry lead responders to logs, traces, runbooks, and recovery actions.

To investigate a production incident effectively, the system must support bidirectional navigation: from catalog to pipelines and dashboards; and from a deployment or incident back to the artifact, commit, test results, and owner.

### Responsibility Matrix

| Component | Platform Team Provides | Development Team Owns |
|---|---|---|
| Portal/CLI/API | Journey UX, authentication, API contracts, failure states | Valid inputs, selecting a template fitting their needs |
| Templates & catalog | Standard structure, integrations, metadata schema | Business code, descriptions, ownership, actual dependencies |
| Environments & provisioning | Runtime, IaC, quotas, networking, permissions, secret integration | Declaring resource needs and data classification |
| CI/CD | Standard pipelines, runners, release/rollback mechanisms | Business tests, change reviews, release timing decisions |
| Observability | Telemetry pipelines, baseline dashboards, alerting platform | Business instrumentation, SLIs/SLOs, runbooks, incident response |
| Lifecycle | Golden path versioning, improvements, support | Upgrading app versions and following migration guides |

Support boundaries must be explicit. A platform API failure creating a namespace belongs to the platform team; an inventory calculation bug belongs to the service team. Ambiguous multi-cause errors require a joint triage process rather than leaving developers to hunt across support teams.

## 3. Phase A — Creating a Service via a Self-Service Contract

### 3.1. Minimal Inputs with Useful Defaults

For a stateless HTTP workload, a user might declare:

~~~yaml
# Illustrative intent manifest, NOT an official Kubernetes or Backstage schema.
apiVersion: idp.example/v1
kind: ServiceRequest
metadata:
  name: inventory-api
spec:
  template: http-api
  templateVersion: "1.4"
  owner: team-inventory
  runtime:
    type: container
    language: java
  environments: [dev, staging, production]
  resources:
    profile: small
  network:
    exposure: internal
  data:
    classification: internal
  deployment:
    strategy: rolling
  observability:
    profile: standard
~~~

The manifest expresses **desired intent**, not full implementation detail. The platform team maps profiles and policies to namespaces, service accounts, quotas, network policies, secret references, pipelines, and dashboards. Users do not need to know subnet names, node pools, or secret store addresses when those belong to internal infrastructure configuration.

| Field | Why It Is Needed | Example Validation |
|---|---|---|
| Service name | Consistent ID across Git, catalog, deployments | Follows naming conventions and has no conflicts |
| Owner | Assigns development and operational accountability | Team exists and requester is authorized |
| Template/version | Ensures reproducible output | Version is still supported |
| Runtime | Selects build framework and execution environment | Belongs to supported runtime list |
| Environments | Defines provisioning scope | User has permissions for each environment |
| Resource profile | Allocates standardized CPU/memory/quota | Within team quota limits |
| Exposure & data classification | Selects network and data policies | Blocks unauthorized public endpoints |

**Validate inputs as early as possible.** If a team lacks permission or the service name already exists, the portal should reject immediately. Never kick off minutes of provisioning only to fail on a preflight-detectable error.

### 3.2. Operation States and Idempotency

Creating repositories, environments, or databases often takes time. The API should return an **operation ID** and allow progress polling:

~~~http
POST /platform/v1/services
Idempotency-Key: inventory-team-inventory-001
Content-Type: application/json

{ "name": "inventory-api", "owner": "team-inventory", "template": "http-api" }

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-5721
Content-Type: application/json

{ "operationId": "op-5721", "state": "PENDING" }
~~~

An **idempotency key** prevents creating duplicate services if a user retries after a network error. The API should define validity windows and payload-matching rules for this key. Each operation should record requester, owner, timestamps, step-by-step state, provisioned resources, actionable error codes, and diagnostic links.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> VALIDATING
    VALIDATING --> REJECTED: Unauthorized / invalid schema / policy violation
    VALIDATING --> PROVISIONING: Valid inputs
    PROVISIONING --> BOOTSTRAPPING: Environment provisioned
    PROVISIONING --> FAILED: Provisioning error
    BOOTSTRAPPING --> READY: Repo and catalog complete
    BOOTSTRAPPING --> FAILED: Bootstrap error
    FAILED --> RETRYING: Retryable error
    RETRYING --> PROVISIONING
    READY --> [*]
    REJECTED --> [*]
~~~

Here, **READY** means only that *initialization and environment provisioning* succeeded. It does not guarantee the application version is running. If the UI promises "service deployed," it must additionally track **FIRST_DEPLOYMENT_HEALTHY** after the pipeline and smoke tests pass. Misleading status erodes developer trust.

### 3.3. Generating Repository, Catalog, and Environment

A template might generate:

~~~text
inventory-api/
├── src/
│   ├── main/
│   └── test/
├── deploy/
│   ├── base/
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── production/
├── .ci/
│   └── pipeline.yml
├── catalog-info.yaml
├── Dockerfile
├── README.md
└── docs/
    ├── runbook.md
    └── service-contract.md
~~~

Actual layout may vary. What matters is that **sample code, tests, pipeline, manifests, ownership, and operational docs** occupy clear locations. The platform team should periodically test templates by scaffolding a new service, building it, and deploying through to working health checks.

The **service catalog** should hold name, description, owner, repository, pipeline, environments, artifacts/deployments, dashboards, runbooks, and dependencies. Ownership metadata can live in a version-controlled descriptor, while runtime state must be synced from live sources rather than maintained manually.

**Provisioning** should rely on stateful IaC/controllers/provider APIs to create namespaces, IAM roles, quotas, networking, and secret references. Never return plaintext passwords, tokens, or private keys in service creation API outputs. The system should support safe retries, drift detection, and lifecycle decommissioning when a service retires.

### 3.4. Exposing Outputs for Developer Self-Verification

A successful operation might expose data like:

~~~json
{
  "service": "inventory-api",
  "owner": "team-inventory",
  "operationId": "op-5721",
  "provisioningState": "READY",
  "firstDeploymentState": "PENDING",
  "links": {
    "repository": "https://git.example/org/inventory-api",
    "catalog": "https://portal.example/catalog/inventory-api",
    "pipeline": "https://ci.example/projects/inventory-api",
    "environment": "https://portal.example/environments/inventory-api/dev",
    "dashboard": "https://observe.example/d/inventory-api"
  }
}
~~~

URLs ending in `.example` are illustrative. For resources not yet ready, links may point to progress views or pending descriptions. Never mark a workflow "complete" while critical steps are failing.

## 4. Phase B — Designing Testing and Quality Gates

A golden path must initialize a pipeline with baseline checks while letting service teams add business tests. The two competing needs to balance are **fast feedback for developers** and **sufficient safety evidence before release**.

### 4.1. Testing Layers

| Layer | Position in Flow | Purpose | Notes |
|---|---|---|---|
| Format/lint/static analysis | Pull request, commit | Catch obvious defects quickly | Report exact locations and fixes |
| Unit tests | Pull request, commit | Verify logic in small isolated units | Independent, deterministic |
| Contract/component tests | CI or ephemeral environment | Catch incompatible API/dependency changes | Define consumer/provider contracts |
| Integration tests | CI with dependencies or staging | Verify real database, queue, or API interactions | Use isolated test data |
| Security & supply-chain | CI, pre-release | Secrets, dependencies, images, policies, provenance | Blocking thresholds matched to risk and policy |
| Smoke/health tests | Immediately post-deploy | Confirm the service starts and handles requests | Small critical set, fast execution |
| End-to-end tests | Staging/equivalent environment | Verify cross-service business flows | Minimize flakiness, manage test data |
| Load/resilience tests | Scheduled or pre-major change | Verify load capacity, durability, failure behavior | Require baselines and cost bounds |

Not every test type needs to block every commit. Fast checks belong in early feedback loops; longer suites can run on schedules or before significant releases. However, the path to production must gather evidence commensurate with service criticality.

### 4.2. Pipeline Carried by the Template

This is **intent-illustrating pseudo-YAML**, not runnable config for a specific CI vendor:

~~~yaml
pipeline:
  triggers: [pull_request, merge_to_main]
  stages:
    - name: validate
      tasks: [format, lint, unit_test, contract_test]
    - name: security
      tasks: [secret_scan, dependency_scan, policy_check]
    - name: build
      tasks: [build_image, generate_sbom, record_provenance]
      produces: immutable_artifact
    - name: integrate
      tasks: [integration_test]
    - name: publish
      onlyWhen: main_and_required_checks_pass
      tasks: [push_artifact, publish_build_metadata]
    - name: deploy_dev
      onlyWhen: publish_success
      tasks: [deploy_by_digest, wait_for_readiness, smoke_test]
    - name: notify
      tasks: [update_catalog, publish_links_and_status]
~~~

A build/release record should link **commit SHA, build ID, template version, test reports, artifact digest, security checks, and the human/automation actor**. Use immutable artifacts, such as container images pinned by digest. The artifact tested in `staging` should be **the exact artifact promoted to production**, rather than rebuilding with potentially different dependencies or environments.

### 4.3. Quality Gates Must Be Transparent

A gate must specify: which conditions are mandatory, where evidence lives, who owns it, and how violations are handled. For example:

- Unit tests and required checks must pass before merging.
- Scans detect no secrets in the repository; secret incidents follow remediation procedures.
- Artifacts come from trusted pipelines with clear provenance.
- Manifests satisfy policy limits for permissions, networking, and runtime configuration.
- Production accepts only releases with required evidence and risk-matched approvals.

An audited exception process with named decision-makers may be needed for false positives, legacy constraints, or emergencies. Do not treat every scanner warning as an absolute blocker regardless of severity and impact.

## 5. Phase C — Controlled Deployment and Recovery Paths

### 5.1. Distinguishing Build, Release, Deploy, and Rollout

- **Build** turns source code into an artifact, such as an image or package.
- **Release** determines which artifact/version qualifies for an environment or user group.
- **Deploy** places the artifact and configuration into a concrete runtime.
- **Rollout** progressively shifts traffic or capacity to the new version, in batches or traffic percentages.

In a well-structured flow, each step produces traceable evidence without necessarily happening at the same instant. In particular, a production release decision may require additional checks even after a successful build.

### 5.2. Promoting Across Environments

~~~mermaid
flowchart LR
    Commit["Commit / Pull request"] --> CI["CI + policy checks"]
    CI --> Artifact["Immutable artifact"]
    Artifact --> Dev["Deploy dev + smoke test"]
    Dev --> Staging["Promote staging + integration tests"]
    Staging --> Gate{"Meets production criteria?"}
    Gate -- "No" --> Fix["Fix issues / gather evidence"]
    Fix --> Commit
    Gate -- "Yes" --> Rollout["Production rollout"]
    Rollout --> Verify{"Health / SLIs met?"}
    Verify -- "Yes" --> Record["Record release"]
    Verify -- "No" --> Recover["Halt rollout / rollback / incident response"]
~~~

Environments typically differ in permissions, quotas, data, and guardrails:

| Environment | Goal | Primary Verification | Promotion Decision |
|---|---|---|---|
| Dev | Fast feedback for developers | Health, smoke, basic integration | Automated when criteria pass |
| Staging | Validate integration, compatibility, and operability | E2E, policy, rollback readiness, risk-based tests | Based on release evidence |
| Production | Serve real users with controlled risk | Readiness, progressive rollout, telemetry, SLOs | Deployment policy and post-deploy verification |

**Key principle:** promote the exact same **artifact digest** across environments to preserve consistency. Environment configurations may vary, but all differences should be declared, traced, and validated.

### 5.3. Choosing a Deployment Model

Two common approaches:

| Approach | Flow | Strengths | Controls Needed |
|---|---|---|---|
| Direct CD | Pipeline calls deployer/runtime APIs to update workloads | Leverages existing deployment systems | Pipeline permissions, auditability, drift handling |
| GitOps | Pipeline updates desired state in Git; controller reconciles runtime | Clear change history and observable reconciliation | Actual state sync, Git write permissions, branch protection |

A golden path may select the model best suited per environment. The common requirements are **explicit desired state, repeatable deployments, auditability, and planned rollback**.

### 5.4. Rollout Strategies

**Rolling update:** gradually replaces old instances with new ones. Works well for many stateless APIs, provided readiness probes are accurate and old/new versions remain compatible during transition.

**Blue/green:** maintains two runtime groups and switches traffic. Useful for rapid cutover, though it consumes extra capacity and requires careful handling of shared data/state.

**Canary:** routes a small fraction of requests to the new version and compares signals before expanding. Requires version-segmented analysis, sufficient traffic volume, and reliable abort triggers.

Regardless of strategy:

1. Verify the target artifact matches the approved digest.
2. Wait for readiness within a bounded timeout.
3. Run smoke tests on critical business paths.
4. Watch error rates, latency, saturation, and key business signals.
5. Halt or roll back when defined risk thresholds breach.
6. Record deployment ID, artifact/commit, environment, timestamp, and outcome.

**Rolling back application code does not automatically revert data.** For database migrations, design forward/backward compatibility or use an *expand → migrate → contract* pattern: add new schema structures, run dual compatibility across versions, migrate data safely, and drop old structures later. Backup/restore is a separate recovery problem that risks data loss if applied carelessly.

### 5.5. Criteria for Declaring a Deployment Successful

A job reporting "manifest applied" does not prove the service works. **HEALTHY** status should require:

- The specified artifact is actually running in the runtime.
- Desired ready instances/replicas are met within timeout.
- Health and smoke checks return acceptable outcomes.
- No significant anomalies appear during the post-deploy observation window.
- Rollout history and service catalog reflect the live release.

If telemetry is disrupted, the system must recognize **low verification confidence**. Depending on policy, halt the rollout, use fallback checks, or require operator confirmation; never assume "no error metrics" means "no errors."

## 6. Phase D — Observing the Service from Day One

**Observability** is the ability to infer and investigate a system's internal state from the signals it emits. Templates and runtimes should instrument core signals from the very first deployment while allowing service teams to add business metrics.

### 6.1. Minimum Signals to Observe

| Signal | `inventory-api` Example | When Used |
|---|---|---|
| **Logs** | Inventory query error, dependency timeout, state change | Investigating causes of specific events |
| **Metrics** | Request rate, error rate, latency histogram, CPU, memory | Viewing trends, dashboards, alerts |
| **Traces** | HTTP request → `inventory-api` → database or downstream API | Pinpointing latency bottlenecks and cross-service errors |
| **Health/synthetic checks** | Readiness, synthetic probes on key endpoints | Verifying application availability |
| **Deployment events** | Rollout timestamp, environment, artifact, commit | Correlating changes with system behavior |
| **SLIs/SLOs** | Successful request ratio, latency targets | Tracking reliability from the user's perspective |
| **Alerts + runbooks** | Sustained error spike, queue lag, or resource saturation | Guiding owners on immediate remediation |

For HTTP APIs, the four **golden signals** are typically **latency**, **traffic**, **errors**, and **saturation**. For workers or batch jobs, useful signals include queued message count, processing duration, retries, dead-letter count, or job completion lag.

### 6.2. Metadata Standards Linking Systems Together

A common practical problem: the pipeline knows the commit, the registry knows the image digest, the runtime knows the pod, and the dashboard knows a completely different app name. The golden path should standardize identifier fields:

| Field | Source and Usage | Purpose |
|---|---|---|
| **service.name** | Catalog, deployment, telemetry | Correlate signals under one service identity |
| **environment** | Deployment, telemetry, portal | Separate `dev`, `staging`, and `production` |
| **service.version** | Artifact, runtime, dashboard | Identify which release caused errors |
| **commit.sha** | CI, artifact metadata, deployment events | Trace back to source code |
| **artifact.digest** | Registry, release, runtime | Verify the exact running artifact |
| **deployment.id** | CD, dashboard annotations | Tie incidents to specific deployments |
| **owner** | Catalog, alert routing | Identify accountable people/teams |
| **trace_id** | Traces and correlated logs | Debug a single request across components |

Exact attribute names can follow the semantic conventions of the organization's telemetry stack. Keeping identifiers consistent across tools matters more than forcing identical field names across every vendor product.

**Data hygiene rule:** never write secrets, access tokens, or sensitive personal data into logs or traces. Do not place unbounded identifiers like user ID, order ID, or request ID into high-cardinality metric labels; use traces and logs with proper access control, sampling, and retention for detailed debugging.

### 6.3. Embedding Instrumentation in Templates

Templates can embed SDKs/agents or automatic telemetry export configuration. Example **intent manifest** (not runnable config for a specific OpenTelemetry SDK/Collector):

~~~yaml
telemetry:
  serviceName: inventory-api
  environment: staging
  resourceAttributes:
    service.version: "1.8.2"
    team: team-inventory
  signals:
    traces: enabled
    metrics: enabled
    logs: enabled
  export:
    via: platform-collector
~~~

At actual runtime, the platform maps required attributes to concrete integrations and manages endpoints, certificates, and credentials securely.

Structured logs enable fast querying and trace correlation:

~~~json
{
  "timestamp": "2026-12-01T08:30:12Z",
  "severity": "ERROR",
  "service": "inventory-api",
  "environment": "staging",
  "version": "1.8.2",
  "trace_id": "52a1e3d43ad24da0bc2827072a4c4b19",
  "event": "inventory_lookup_failed",
  "dependency": "inventory-db",
  "error_type": "timeout"
}
~~~

**Templates should provide instrumented health endpoints and sample dashboards**; service teams still need to add business signals to catch "HTTP 200 with wrong business outcome" failures.

### 6.4. SLIs, SLOs, and Alerting

An **SLI (Service Level Indicator)** is a concrete quality measurement. An **SLO (Service Level Objective)** is a target threshold over a defined window.

Illustrative example for `inventory-api`:

~~~text
Availability SLI =
    count of valid requests returning successful responses
    / total count of valid requests

Latency SLI =
    count of valid requests completing under latency threshold
    / total count of valid requests

Availability SLO (hypothetical example):
    at least 99.9% of valid requests succeed over 30 days
~~~

Clearly define which requests count, what constitutes success, user scope, exclusions, and measurement sources. **99.9% is only an example**, not a universal target for every service.

Alerts should fire only on actionable conditions with a clear owner and runbook. Error-budget burn-rate alerts or sustained error-rate thresholds are generally far more useful than firing dozens of notifications every time an instance restarts. Avoid alert noise.

### 6.5. Dashboards Tied Directly to Deployments

Baseline dashboards should show:

- Traffic, error rate, latency, saturation, and critical dependency health.
- Running version and deployment/rollback markers as annotations.
- SLIs/SLOs and active alerts with assigned responders.
- Links/filters to logs and traces scoped by service, environment, version, and time range.
- Runbooks and owning team details.

Example: after a deploy, p95 latency spikes. A developer opens the catalog → production dashboard → deployment marker → traces for the new version → identifies a slow database query → executes rollback or ships a fix per policy. This demonstrates how linking **deploy** and **observe** delivers real operational value.

## 7. Concrete Walkthrough with `inventory-api`

| Step | Developer Action | Platform Action | Evidence of Success |
|---|---|---|---|
| 1. Choose golden path | Picks HTTP API template, enters name and owner | Displays scope, cost/quota (if available), applicable policies | Valid inputs and preview |
| 2. Initialize | Confirms request | API authenticates and starts operation; scaffolder generates repo | Linked repo and catalog entry |
| 3. Provision environment | Tracks progress | IaC/controller sets permissions, quota, secret references | Environment `READY` with audit record |
| 4. Write code | Implements business endpoint and unit tests | CI provides runners, test standards, scanners | Pull request passes checks |
| 5. Build | Merges once eligible | CI builds artifact, records commit/digest | Immutable artifact published |
| 6. Deploy `dev` | Reviews results and fixes issues | CD deploys, checks readiness/smoke | Working endpoint, deployment `HEALTHY` |
| 7. Promote `staging` | Confirms integration tests and contract changes | Promotes **the exact same artifact** to `staging` | Test and release records |
| 8. Production | Completes approval responsibilities if needed | Policy gate, rollout, monitoring, rollback | Correct version, SLIs and health pass |
| 9. Operate | Inspects dashboards, handles alerts | Telemetry and alert routing | Actionable diagnostic data |
| 10. Improve | Reports friction points | Measures completion, updates path version | Verified golden path improvement |

### Business API Example

The team adds a lookup endpoint:

~~~http
GET /api/inventory/SKU-1001
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{ "sku": "SKU-1001", "available": 42 }
~~~

Automated tests should verify at minimum: response matches contract, missing SKU codes return clear responses, dependency errors do not crash the entire service, and logs never expose sensitive data. Post-deploy, smoke tests issue safe requests against test data and link to the test trace.

### Links Surfaced to the User

Once initial steps finish, the portal/catalog should give developers one page linking:

- Repository and current commit.
- CI jobs, test reports, policy gates, and image digest.
- Deployment ID, environment, rollout state, and version.
- Endpoint, logs, dashboards, traces, alerts, and runbook.
- Service owner, support channel, and dependent resources.
- Change history, rollback link, and resource scaling requests.

Developers should not have to bookmark a scattered list of URLs. The catalog acts as a router to authoritative source systems.

## 8. Designing Failure Paths from the Beginning

A reliable golden path has intentional behavior when things fail, including partial failures.

| Scenario | Platform Must Do | User Needs to Know |
|---|---|---|
| Duplicate service name | Reject before provisioning resources | Which entry conflicts and how to rename |
| Missing permissions / invalid owner | Cite the violated policy and missing privilege | How to obtain access or choose a valid owner |
| Insufficient quota | Halt cleanly without creating orphaned resources | Current quota, smaller profile, or expansion channel |
| Duplicate creation request | Honor idempotency key and compare payload | Status of the existing operation |
| Repo created, IaC failed | Persist step-level state and created resources | Which step failed, retry options, and support |
| CI test or scan failure | Block publishing non-compliant releases | Test report link, fix guidance, exception rules if allowed |
| Deploy timeout / not ready | Do not report `HEALTHY`; log failure events | Logs/events and rollback options |
| Canary introduces errors | Halt traffic shift, roll back as needed | Impact scope, previous version, owner |
| Telemetry data gap | Report low verification confidence | Fallback checks and observability system status |
| Incompatible data migration | Never arbitrarily auto-revert schema | Migration plan, backup/restore options, decision owner |

### Six Recovery Principles

1. **Idempotency:** retrying the same request does not create unintended duplicate resources.
2. **Bounded retries:** use backoff and retry caps; retry only recoverable errors.
3. **Classified compensation:** test resources without data can be cleaned up per policy; resources holding data require review before deletion.
4. **Granular status:** every step records timestamp, outcome, error code, and actionable cause.
5. **No secret leakage:** pipeline/provisioner logs redact sensitive values; machine accounts use least privilege.
6. **Human intervention when needed:** destructive data actions, migration reversals, or production incidents must never execute blindly.

## 9. Guardrails at Each Point in the Journey

| Stage | Guardrails to Consider |
|---|---|
| Service declaration | Valid owner, authorization, data classification, naming, quota |
| Repository bootstrap | Branch protection, secure defaults, no embedded secrets, template version |
| CI & packaging | Tests, scans, policy checks, artifact origin and build provenance |
| Provisioning | IaC policies, least-privilege IAM, networking, resource limits, audit |
| Promotion / production | Artifact evidence, risk-based approvals, deployment permissions |
| Rollout | Readiness, blast-radius limits, SLI observation, rollback path |
| Operations | Alert ownership, telemetry access control, retention, data protection |
| Decommissioning | Revoke permissions, backup/retention, controlled resource cleanup |

Distinguish **recommended defaults**, **conditional warnings**, and **mandatory rules**. Enforce policies in layers: input validation gives fast feedback; provisioning and deployment gates block non-compliant changes; audits maintain traceability.

## 10. Measure End-to-End Rather Than Counting Generated Repos

Since an IDP is an internal product, the platform team must measure both **task completion** and **experience quality**.

| Metric | Practical Definition | Used For |
|---|---|---|
| Time to first healthy deployment | From valid creation request to first deployment meeting DoD and health/smoke checks | Spot waiting steps and friction |
| Self-service completion rate | Valid requests finished without manual tickets / total valid requests | Measure true self-service capability |
| Failure by stage | Operation failure rate across bootstrap, provisioning, test, deploy, observe | Prioritize recurring root causes |
| Pipeline feedback time | From commit/PR to first required check outcome | Speed up developer feedback loops |
| Deployment reliability | Rollout success rate and recovery time on failure | Improve guardrails and rollback paths |
| Golden-path adoption | Share of eligible in-scope use cases using the golden path | Check attractiveness and feature completeness |
| Developer satisfaction | Surveys and interviews on discoverability, usability, debugging, support | Steer experience as a product |

To keep metrics meaningful, define **start = valid request accepted** and **end = first deployment passing health checks per DoD**. Separate cancelled requests, policy rejections, platform errors, and application errors. Track both medians and upper percentiles (such as p90) to catch abnormally slow journeys.

DORA metrics can illuminate broader software delivery performance, but shifts in deployment frequency, lead time, change failure rate, or recovery time also reflect product team practices and workflows; do not attribute them solely to the golden path.

### Feedback Loop

1. Identify where users drop off, file tickets, or retry repeatedly.
2. Cross-reference platform telemetry with qualitative developer feedback.
3. Group root causes: UX/docs, template, quota/policy, CI, provisioning, observability.
4. Fix by impact, maintain a backlog, and release versioned updates with changelogs.
5. Re-verify the journey using a sample service and compare before/after metrics.

Platform teams must manage template versioning and migration paths: a new template **does not automatically update previously generated repositories**. Maintain upgrade mechanisms and reasonable support windows.

## 11. Maturity-Based Rollout Roadmap

| Milestone | Scope | Exit Criteria |
|---|---|---|
| **End-to-end MVP** | One HTTP API template, repo, `dev` environment, CI, first deploy, log link | Real developers complete the flow; success/failure is verifiable |
| **Reliability hardening** | Idempotency, policies, operation state, retries, catalog, dashboards | Completion rate rises; support tickets drop |
| **Production readiness** | Immutable artifact promotion, controlled rollouts, alerts/runbooks, RBAC | Rollback and incident drills succeed |
| **Use-case expansion** | Workers, databases/queues, multiple runtimes, template versioning/migration | Each new path has its own owner, DoD, and metrics |

You do not need every integration on day one, but **the MVP must complete one small full loop**: create → test → deploy → observe → handle common errors. Only then expand workload types and complexity.

## 12. Acceptance Checklist and Exercises

### Checklist for a Complete Service Creation Flow

- [ ] Golden path documents target audience, use cases, supported scope, and exception mechanisms.
- [ ] Portal/API enforces input contracts, authorization, policy checks, and clear error messages.
- [ ] Provisioning provides operation IDs, idempotency, step-level status, audits, and bounded retries.
- [ ] Template generates a buildable repo with tests, pipeline, catalog descriptor, and docs.
- [ ] Catalog records owner and links to Git, CI, environments, deployments, dashboards, and runbooks.
- [ ] Provisioning sets permissions, quotas, networking, and secret references securely.
- [ ] CI runs quality gates, publishes test reports, and produces immutable artifacts with metadata.
- [ ] Downstream environments promote the exact verified artifact.
- [ ] CD verifies readiness/smoke checks and provides risk-appropriate rollout/rollback paths.
- [ ] Data compatibility is planned whenever deployments include migrations.
- [ ] Logs, metrics, traces, and deployment events carry sufficient metadata for traceability.
- [ ] Alert ownership, appropriate SLIs/SLOs, dashboards, and runbooks are in place.
- [ ] Failure scenarios are rehearsed: duplicate requests, quota exhaustion, CI failures, unready deploys.
- [ ] DoD is defined and time from request to first healthy deployment is measured.
- [ ] Golden path has a product owner, support channel, versioning, changelog, and improvement plan.

### Design Exercise

Apply the same design process to **notification-worker**, which consumes queue messages and sends notifications. Answer:

1. Which inputs should the service creation API require for queue, permissions, owner, environments, resource profile, and data classification?
2. Which tests should the template generate to verify duplicate handling, retries, and dead-lettering?
3. Since the service does not serve user HTTP requests, which signals should verify **first healthy deployment**?
4. Instead of HTTP latency, how should dashboards surface queue lag, processing duration, retry rate, and dead-letter count?
5. If a new version causes message retries to spike, how do the pipeline, alerts, dashboard, and runbook coordinate to halt rollout and recover?
6. How would you measure how often developers need human assistance during their first journey?

**Passing criteria:** the design demonstrates inputs → provisioning → testing → artifact → deploy → observation → error handling, with clear ownership and verification evidence at every stage transition.

## Conclusion

Designing a golden path means designing **a complete, repeatable, and supportable workflow** for developers on an Internal Developer Platform. The flow must connect the service catalog, templates, self-service APIs, resource provisioning, CI/CD, guardrails, and observability into one coherent system. Every stage needs explicit success criteria, failure paths, and verification evidence; every deployment must trace back to an artifact and commit; telemetry must illuminate release impact and guide recovery. When platform teams measure that developers actually create, test, deploy, and operate services more smoothly, the golden path delivers true value as an internal product.

# Designing Off-Ramps When Application Needs Exceed Golden Path Scope

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we build an **Internal Developer Platform (IDP)** as an internal product. The platform provides a **service catalog**, templates, self-service APIs, provisioning mechanisms, deployment, guardrails, and operational tooling so developers can follow **golden paths**.

Golden paths fit recurring, organizationally validated needs. Yet some applications will not fit neatly: workloads needing GPUs, data constrained to a dedicated region, legacy systems tied to specialized middleware, batch jobs requiring atypical schedules, or services with latency targets beyond current runtime profiles. Without an explicit **off-ramp / escape hatch**, development teams either stall, build unmanaged shadow infrastructure, or hack platform internals outside contract.

This lesson explains **how to design an intentional, safe, documented off-ramp from the golden path that preserves a clear path back**.

After this lesson, you will be able to:

1. Determine when an application's needs genuinely exceed golden path scope, versus simply lacking documentation or awareness of an existing feature.
2. Distinguish supported options, extension points, controlled off-ramps, policy exceptions, and prohibited configurations.
3. Design an off-ramp workflow with clear entry points, triage/review, states, outputs, ownership, and evidence.
4. Preserve **invariants** around security, ownership, traceability, deployment, and observability even when product teams run custom technology.
5. Publish a **support boundary** so platform and application teams know exactly who supports which layer.
6. Plan risk assessments, testing, auditing, decommissioning, and returning to the golden path when conditions change.
7. Feed off-ramp request data back into platform product improvements.

**Running scenario:** Team **team-analytics** is building **event-enrichment-worker**, a high-throughput event enrichment service. The company's standard golden paths cover HTTP APIs and typical queue workers, yet this workload requires specialized processing libraries, a custom stateful runtime, local state retention, and an unsupported deployment model. The team wants to step off the golden path while keeping platform identity, secret management, auditing, and monitoring.

## 1. Golden Paths Have Scope—They Do Not Promise to Fit Every Workload

A good golden path is **the recommended and fully supported route for a defined group of use cases**. It bundles repetitive choices into safe defaults: repo creation, namespace/quota provisioning, CI/CD, service catalog entry, logs, metrics, traces, health checks, and runbooks.

For example, a **Managed HTTP API** golden path might advertise support for:

- Stateless HTTP APIs.
- A curated list of tested runtime/language versions.
- Specific CPU and memory profiles.
- `dev`, `staging`, and `production` environments on managed clusters.
- Rolling deployments and other supported strategies.
- Databases/queues through platform capabilities.
- Observability, permissions, policies, and support per published contract.

An application needing GPU scheduling, specialized stateful runtimes, or real-time processing on a different system may **not fit**. That reflects product scope boundaries, not automatically a mistake by the application team.

### 1.1. Signals That a Need Exceeds Scope

| Signal | Example | Verify Before Deciding |
|---|---|---|
| **Missing runtime capability** | Batch job needs GPUs or specific kernel modules | Does another supported platform capability fit? |
| **Specialized performance targets** | Latency, throughput, or locality exceeds profiles | Have real loads been benchmarked and larger profiles tested? |
| **Data residency/isolation constraints** | Data cannot leave a specific region or tenancy | What does policy require, and does the platform offer a compliant zone? |
| **Legacy dependencies** | Unsupported protocol or driver in starter templates | Is an approved adapter/gateway or managed service available? |
| **Different operational model** | Stateful workload requiring bespoke backup/failover | Is there already a stateful/managed capability path? |
| **Deployment tool requirements** | Specialized controller incompatible with default CD | Can the CD contract still hold via an extension/plugin? |
| **Research / prototyping** | Time-boxed trial of a new data processing engine | Are isolated sandboxes, quotas, and evaluation criteria defined? |

Simply saying "we prefer our familiar tool" is not enough to leave the standard path. Analyze actual technical impact: which concrete gap cannot be satisfied by existing APIs, profiles, or extensions?

### 1.2. Product Principle: Neither Force Nor Abandon

Platform teams should offer a **paved road** for the majority of needs and a **well-signposted off-ramp** for legitimate exceptions. Users need clarity on:

- Where golden path support ends.
- Whether another supported platform path already exists.
- Which policies stay mandatory even off-path.
- Which responsibilities shift to the application team.
- How to register, request access, monitor, and get help.
- When returning to the golden path becomes possible.

An off-ramp is **a designed experience within the IDP**, not a "skip all checks" button. The further a team moves from managed capabilities, the more explicitly they assume technical and operational ownership.

## 2. Distinguishing Types of Off-Path Routes

**Not every variation requires an off-ramp.** Always prefer the tier that least disrupts the core contract.

| Approach | When to Choose | Example | Support Commitment |
|---|---|---|---|
| **Stay on golden path** | Need already fits within scope | HTTP API using default resource profile | Full published support |
| **Supported parameter** | Only differs within schema/policy options | Scaling replicas, swapping resource profile | Full support within bounds |
| **Extension point** | Needs extra behavior while keeping core | Custom integration test, custom metric | Platform supports interface; team owns logic |
| **Alternative supported path** | Use case fits a different golden path | Switching from HTTP API to worker path | Supported per chosen path's contract |
| **Managed off-ramp** | Custom tech still wired into shared platform capabilities | Team runs custom workload runtime using shared IAM & telemetry | Tiered/conditional support split by layer |
| **Time-boxed exception** | Temporary divergence outside contract needed | Time-limited extra permission following risk review | Strictly scoped to exception terms |
| **Self-managed outside path** | Team operates a separate authorized stack | Dedicated controller/cluster, still registered in catalog | Platform supports only agreed integration interfaces |
| **Prohibited by policy** | Violates mandatory rules | Committing secrets, forbidden privileges | Cannot be granted casually via exception |

**Unsupported vs. prohibited:** an unsupported runtime may still be permitted if the product team operates it inside authorized boundaries; by contrast, actions banned by mandatory security or legal rules never become valid through relabeling.

**Off-ramp vs. policy exception:** an off-ramp is **a journey for using an alternate implementation**; an exception is **a decision approving a specific deviation from a rule or standard**. Off-ramps sometimes involve exceptions, yet many off-ramps comply fully with every mandatory policy.

### 2.1. Classifying Correctly by Example

A team needing more CPU (`small` → `medium`) uses a **supported option**, not an off-ramp. Adding a custom metric matching telemetry contracts is an **extension**. Running a stateful stream engine absent from managed runtimes may require a **managed off-ramp**. Skipping secret scans because CI feels slow is not a valid reason to leave mandatory policy; optimize the scanner or follow formal exception rules where permitted.

### 2.2. Why a Generic "Custom" Button Is Not Enough

A portal option labeled "custom" that simply hands out raw infrastructure admin rights forces teams to invent topology, security, quotas, rollbacks, audits, and on-call setups from scratch. The service might show up in the portal, yet the platform has no idea how it is built or run.

Therefore, every off-ramp must **define its destination**: what stays managed by the IDP, what transfers to the team, and what evidence is mandatory. Never advertise "custom deployment supported" when all you provide is a blank YAML box.

## 3. Layered Off-Ramp Architecture

A trustworthy off-ramp rarely abandons the entire platform. You can retain **shared capabilities** while swapping only the specific layer needed.

~~~mermaid
flowchart TD
    User["Developer: specialized need"] --> Discover["Service catalog / Portal: explore paths"]
    Discover --> Decide{"Current golden path fits?"}
    Decide -- "Yes" --> Standard["Use path and supported parameters"]
    Decide -- "No" --> Alternatives{"Alternative path / extension exists?"}
    Alternatives -- "Yes" --> Supported["Use supported capability"]
    Alternatives -- "No" --> Review["Off-ramp request + evaluation"]
    Review --> Gate{"Meets policy, owner, risk limits?"}
    Gate -- "No" --> Reject["Reject / propose alternative"]
    Gate -- "Yes" --> Contract["Off-ramp contract + responsibilities"]
    Contract --> Integrate["Retain shared IDP capabilities"]
    Integrate --> Custom["Team-managed runtime / delivery"]
    Custom --> Register["Catalog + audit + telemetry + runbook"]
    Register --> Reassess["Periodic review; migrate or standardize capability"]
    Reassess --> Discover
~~~

An approved request still requires an **implementation plan**, not just a closed ticket. Document environments, provisioning, identity, deployment method, observability, data handling, support, and lifecycle.

### 3.1. Map of Layers That Can Be Retained

| Layer | Retain via IDP Where Feasible | Replaceable in Off-Ramp |
|---|---|---|
| **Identity & access** | SSO, team ownership, workload identity, audit | Runtime-specific access adapter complying with policy |
| **Catalog** | Service ID, owner, repository, dependencies, contacts | Extended fields describing specialized engine/runtime |
| **Source & artifacts** | Repository, commits, trusted registry, provenance | Custom build toolchain passing approved checks |
| **Provisioning** | Quotas, cost attribution, policies, resource request logs | Custom IaC/provider if interfaces and owners are clear |
| **Deployment** | Release metadata, environment, artifact links, gates | Custom controller/rollout engine under contract |
| **Security** | Data classification, secret store, access controls, policies | Different enforcement mechanics meeting mandatory rules |
| **Observability** | Log/metric/trace contracts, service metadata, alert routing | Custom collector/agent or instrumentation |
| **Operations** | Runbook links, incident/escalation integration | Workload-specific backup, scaling, and recovery |

Adopting a **bring your own runtime** model while retaining platform identity, registry, policies, and observability is usually far better than letting teams reinvent everything from zero.

### 3.2. Autonomy Comes with Support Obligations

When a team uses a custom controller, the platform can still guarantee identity/API/telemetry adapters function properly. However, **the team itself owns** fixing controller bugs, custom rollout configs, keeping their toolchain patched, and executing recovery for components they operate.

Surface this boundary inside the portal, catalog, and runbooks so responders immediately know where to start triaging incidents.

## 4. Invariants That Must Never Be Lost

An off-ramp may swap runtimes or deployers, yet should preserve **baseline conditions for governance and traceability**. Exact invariants depend on organizational policy; the table below provides a recommended baseline.

| Invariant Group | Minimum Requirement | Evidence |
|---|---|---|
| **Ownership** | Service has owner, environment, description, support channel | Catalog entry, team registry |
| **Identity & permissions** | Users and workloads authenticated; least-privilege scoped rights | IAM/RBAC policy, audit logs |
| **Secrets** | Zero plaintext in Git, pipeline logs, or catalog | Secret references, scans, access controls |
| **Network & data** | Data classification, exposure, and residency follow policy | Architecture review, network tests, access policies |
| **Artifact provenance** | Running artifact traceable to origin and build process | Build metadata, artifact digest, repo/commit |
| **Change tracking** | Deployments and major changes logged with accountable actor | Release/deployment records, audit |
| **Operations** | Appropriate health/telemetry, alert owner, and runbook | Dashboards, smoke checks, alert routing |
| **Resilience** | Rollback or recovery plan suited to data and workload | Recovery plan, drill results |
| **Cost & lifecycle** | Resources tagged with owner, quota/cost tracking, teardown path | Resource labels, cost attribution, lifecycle record |
| **Support boundary** | Published breakdown of who handles failures per layer | Off-ramp agreement, RACI, contacts |

Minimum requirements tighten for production and sensitive data. Experimental apps may carry lighter scope while still respecting mandatory policies.

### 4.1. Leaving the Platform Does Not Bypass Policy

If production forbids privileged workloads or mandates managed identity, moving to a separate cluster **does not make those prohibitions vanish**. Enforce policies via authoritative controls: cloud/account permissions, policy-as-code, admission controls, pipeline gates, and audits.

Portals warn early, yet are never the final security boundary. When teams use custom tooling, specify **compensating enforcement points** or require equivalent evidence. Never approve a setup whose policy compliance nobody can verify.

### 4.2. Avoid Assuming One Observability Model Fits Every App

A message-processing worker does not necessarily expose an HTTP readiness endpoint. Still, you must verify message handling, queue lag, retries/dead-letters, and dependency health. Batch jobs need job completion signals; stream processors need watermarks/lag and state recovery checks.

Invariants should state **operational outcomes** rather than forcing identical commands or endpoints across every workload.

## 5. Decision Workflow Before Entering an Off-Ramp

A strong workflow moves fast enough not to create weeks of pointless bureaucracy, while gathering enough evidence to control genuine risk.

### 5.1. Six Triage Questions

1. **Real problem:** which golden path limitation blocks this workload? Is there metric, trace, benchmark, or business evidence?
2. **In-path options:** can another profile, new capability, extension point, or another golden path solve it?
3. **Exact delta:** does the change affect runtime, provider, delivery, networking, storage, telemetry, or support?
4. **Risks:** how are data, permissions, cost, availability, compliance, and operability impacted?
5. **Accountability:** does the team have capacity to maintain the custom stack, handle on-call, manage backups/recovery, and keep versions patched?
6. **Return path:** what review trigger or timeframe applies, and how can it migrate back to standard paths or new capabilities?

Not every request needs a massive committee. Trialing an experimental runtime in a sandbox might take lightweight approval; deploying sensitive production data on unsupported systems merits deeper review.

### 5.2. Branch Selection Logic

~~~mermaid
flowchart TD
    A["Start: app outside scope?"] --> B{"Evidence of special need?"}
    B -- "Not yet" --> C["Measure, test existing profiles/capabilities"]
    B -- "Yes" --> D{"Supported alternative exists?"}
    D -- "Yes" --> E["Route to supported path/extension"]
    D -- "No" --> F{"Violates mandatory policy?"}
    F -- "Yes" --> G["Reject; propose compliant design"]
    F -- "No" --> H{"Risk scope and impact?"}
    H -- "Low, isolated trial" --> I["Time-boxed sandbox off-ramp"]
    H -- "Significant or production" --> J["Appropriate architecture/security/ops review"]
    I --> K["Sign off support scope and verification criteria"]
    J --> K
    K --> L["Deploy + register catalog + verify"]
    L --> M["Periodic review; migrate / productize / retire"]
~~~

The decision path must explain **why a branch was chosen**—never decide based on tool preferences or team seniority.

### 5.3. What Should an Off-Ramp Record Contain?

An example request format might look like:

~~~yaml
# Illustrative IDP intent record, not a vendor schema.
apiVersion: platform.example/v1
kind: OffRampRequest
metadata:
  id: off-ramp-2026-021
  service: event-enrichment-worker
spec:
  owner: team-analytics
  currentPath: managed-worker
  targetEnvironment: staging
  reason:
    category: unsupported-runtime
    description: "Needs a specialized stateful stream processing engine"
    evidence:
      - "Load-test report in internal artifact repository"
      - "Compatibility analysis of managed-worker runtime"
  proposedArchitecture:
    runtime: team-managed-stream-processor
    deployment: custom-controller
    artifactSource: approved-registry
    identity: managed-workload-identity
    observability: platform-telemetry-contract
  sharedCapabilities:
    - service-catalog
    - identity
    - secret-management
    - artifact-registry
    - centralized-telemetry
  risk:
    dataClassification: internal
    networkExposure: internal
    recoveryOwner: team-analytics
  lifecycle:
    reviewAfterDays: 90
    returnToPathWhen: "Supported streaming capability meets requirements"
  evidencePlan:
    - policy-checks
    - deployment-audit
    - health-and-recovery-test
    - runbook-review
~~~

These fields illustrate structure, not automatic approval criteria. Real records need policy-aligned details, reviewers, versions, and approval audit trails. Never place credentials or sensitive data inside request forms.

### 5.4. Avoid Vague Approvals

Review outcomes must specify: **what is allowed**, **in which environments**, **until when**, **what evidence is required**, **who is accountable**, and **when to pause or re-review**. A ticket simply reading "OK to use custom tech" provides zero operational or support clarity.

Possible outcomes include:

- **Approved with conditions:** allow custom engine in `staging` using shared registry/identity/telemetry and verified recovery tests.
- **Pilot only:** allow sandbox trial with synthetic data; production barred.
- **More evidence required:** require benchmarks or security review before implementation.
- **Redirected:** route to an already supported capability or extension.
- **Rejected:** violates mandatory policy or unmitigated risks remain.

Decisions must be queryable in the portal and linked to the service catalog so operators know how each service is governed.

## 6. Designing Self-Service APIs and States for Off-Ramps

Off-ramp workflows often combine human reviews with long provisioning tasks. Platform APIs should issue an **operation/request ID**, status, and links rather than burying users in untraceable email chains.

### 6.1. Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> TRIAGING
    TRIAGING --> REDIRECTED: Supported alternative exists
    TRIAGING --> REJECTED: Policy violation or weak rationale
    TRIAGING --> REVIEWING: Needs deeper evaluation
    REVIEWING --> CHANGES_REQUESTED: Proposal needs revision
    CHANGES_REQUESTED --> REVIEWING
    REVIEWING --> APPROVED_CONDITIONALLY: Conditions met
    REVIEWING --> REJECTED
    APPROVED_CONDITIONALLY --> IMPLEMENTING: Execution begins
    IMPLEMENTING --> VALIDATING: Initial integration done
    VALIDATING --> ACTIVE: Evidence passes criteria
    VALIDATING --> REMEDIATION_REQUIRED: Criteria not yet met
    REMEDIATION_REQUIRED --> VALIDATING
    ACTIVE --> REVIEW_DUE: Review cycle reached
    REVIEW_DUE --> ACTIVE: Justified renewal
    REVIEW_DUE --> MIGRATING_BACK: Return plan ready
    REVIEW_DUE --> DECOMMISSIONING: No longer needed
    MIGRATING_BACK --> CLOSED
    DECOMMISSIONING --> CLOSED
    REDIRECTED --> [*]
    REJECTED --> [*]
    CLOSED --> [*]
~~~

These state names are design suggestions. More important than enum labels is that **each state has clear meaning, an owner, transition conditions, and next actions**.

- **APPROVED_CONDITIONALLY** does not mean the workload is live or ready.
- **ACTIVE** is reached only after conditions and live verification pass.
- **REVIEW_DUE** must never silently grant ongoing policy waivers simply because nobody reviewed it yet.
- **CLOSED** must reflect completed migration or proper decommissioning with archived evidence.

### 6.2. Reference API Contract

~~~http
POST /platform/v1/off-ramp-requests
Idempotency-Key: team-analytics-event-worker-2026-021
Content-Type: application/json

{
  "service": "event-enrichment-worker",
  "owner": "team-analytics",
  "environment": "staging",
  "reasonCategory": "unsupported-runtime"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/off-ramp-requests/off-021
Content-Type: application/json

{
  "requestId": "off-021",
  "state": "SUBMITTED",
  "nextAction": "Complete architecture and evidence sections"
}
~~~

Additional endpoints can upload analyses, record decisions, approve conditions, and update review dates. Enforce **authentication, team/role authorization, idempotency, and audits**, ensuring requesters cannot self-approve when separation of duties applies.

**Do not mistake calling this API for enforcing security exceptions.** Workflow decisions must connect to live enforcement in provisioning, deployment, and runtime. An unauthorized caller never gains elevated rights merely by submitting a request.

### 6.3. Data Surfaced in the Catalog

An off-ramp service catalog entry should expose:

| Field | Meaning |
|---|---|
| Service ID, owner, contacts | Who owns and staffs on-call |
| Runtime mode | `managed-path`, `managed-off-ramp`, or `self-managed` |
| Off-ramp request/reference | Link to decision and conditions |
| Approved scope | Permitted environments, capabilities, and resources |
| Support boundary | What the platform supports vs. what the team owns |
| Data classification & network | Security impact and permissions |
| Deployment/audit links | Running version, who deployed, latest changes |
| Observability & runbook | Dashboards, logs, alerts, recovery procedures |
| Review date / lifecycle | Next review, migration, or retirement milestone |
| Compliance evidence | Mandatory check results under scoped access control |

The platform team must never let off-ramp mean **invisible services** in the catalog. During production incidents on specialized workloads, locating the owner and runbook is even more critical than for routine services.

## 7. Support Contracts and Responsibility Splits Off the Path

Application teams often assume: "If the platform approved this tech, the platform supports all of it." Conversely, platform teams may assume: "Off-path means every failure is the app team's problem." Both expectations invite chaos without an explicit agreement.

A **support contract** is a versioned document stating **which capabilities remain supported, what the app team self-manages, operational criteria, support channels, and exit conditions**. Keep it brief enough to read at off-ramp creation, yet specific enough to guide incident response.

### 7.1. Sample Support Matrix

Example for `event-enrichment-worker` running its own stream engine while keeping shared IDP services:

| Component | Platform Team Commits To | `team-analytics` Commits To |
|---|---|---|
| Developer portal & workflow | Request tracking, status, audit, API links | Keeping records updated, honoring review dates |
| Service catalog | Schema, integrations, searchability | Maintaining owner, dependencies, runbooks, mode |
| Integrated IAM/secrets | Valid identity/secret interfaces | Using scoped permissions, rotating team-owned credentials |
| Shared registry/CI gates | Working registry and policy/provenance interfaces | Custom build toolchain, business tests, artifact hygiene |
| Custom runtime | Agreed quotas/provisioning or adapters | Engine, versions, scheduler, configuration, patching |
| Custom controller | Integration contract support if provided | Operating controller, rollbacks, fixing deploy failures |
| Telemetry platform | Ingestion, retention, read access per contract | Emitting schema-compliant signals and business metrics/traces |
| Alerts and runbooks | Alert routing and incident tooling | Defining SLIs, acknowledging alerts, rehearsing recovery |
| Data/backups | Published managed capability if used | Backing up and restoring team-managed stateful data |
| Security policies | Policies, enforcement/validation interfaces | Proving custom stack compliance and fixing violations |

Boundaries shift by agreement. If the platform supplies a supported runtime adapter, the platform owns that adapter; if the app team writes its own adapter, they own it. Record exact terms in the active support contract version.

### 7.2. Required Disclosures

A minimal agreement covers:

- **Scope description:** service, environment, runtime, controller, versions/limits.
- **Shared capabilities:** IDP APIs/tools still provided.
- **Excluded capabilities:** golden path features no longer guaranteed (e.g., automated CD rollback).
- **Incident responsibilities:** intake channel, escalation, diagnostic access, coordination rules.
- **Service level commitments:** SLIs/SLOs and support response targets if published; never invent unbacked SLAs.
- **Change triggers:** re-review required if changing engine, environment, data class, or exposure.
- **Lifecycle:** approvers, review date, conditions for returning to standard or retiring.
- **Evidence:** dashboards, deployment logs, audits, recovery drills, policy results.

Crucially: **the platform cannot guarantee business SLOs for an engine operated by another team**, though it can uphold SLOs on identity, registry, or telemetry ingestion APIs within defined limits.

### 7.3. Incident Intake and Triage Rules

Never force developers to pinpoint the exact failing layer before receiving help. Provide one common intake channel and clear triage signals:

- Cannot obtain workload identity or secret reference despite valid request → check platform identity/adapter.
- Custom controller fails to spawn workloads despite valid credentials → controller-owning team.
- Central collector stops receiving telemetry across many services → observability platform team.
- One custom service fails to export metrics due to SDK/config error → application team.
- Connection blocked by mandatory network policy → jointly inspect network contract, policies, and approved request.
- Data corruption follows stateful engine migration → team leading migration owns resolution; platform supports managed data capabilities if in scope.

For multi-factor incidents, teams share **operation ID, deployment ID, service ID, trace/log correlations, and change timestamps** rather than bouncing generic errors back and forth.

## 8. Implementing an Off-Ramp While Preserving IDP Seams

An off-ramp need not share the standard template or deployer. Still, require a **minimal adapter set** so the platform keeps visibility into the service.

### 8.1. Service Catalog Integration

Even when an app team runs a custom engine, the catalog must capture the service, owner, and operational links. Use an illustrative metadata descriptor such as (not a default Backstage schema):

~~~yaml
service:
  name: event-enrichment-worker
  owner: team-analytics
  lifecycle: production
  operatingMode: managed-off-ramp
  architecture:
    runtime: team-managed-stream-processor
    workloadType: stateful-streaming
  links:
    repository: "https://git.example/platform/event-enrichment-worker"
    builds: "https://ci.example/jobs/event-enrichment-worker"
    deployments: "https://ops.example/deployments/event-enrichment-worker"
    dashboard: "https://observe.example/d/event-enrichment-worker"
    runbook: "https://docs.example/runbooks/event-enrichment-worker"
  support:
    boundaryRef: "off-ramp-contract/off-021"
    platformContact: team-platform
    applicationContact: team-analytics
    nextReview: "2027-03-01"
~~~

`.example` URLs are placeholders. Live catalogs should pull validated metadata and sync runtime state automatically rather than relying on manual updates.

### 8.2. Deployment Events Contract

When not using standard CD, custom controllers can still emit **deployment events** to a shared API so the platform knows which version is running, whether rollout succeeded, and who triggered it:

~~~json
{
  "eventType": "deployment.completed",
  "serviceId": "event-enrichment-worker",
  "environment": "staging",
  "deploymentId": "dep-915",
  "artifactDigest": "sha256:EXAMPLE_REAL_DIGEST_REQUIRED",
  "commitSha": "EXAMPLE_COMMIT_SHA",
  "status": "HEALTHY",
  "runtime": "team-managed-stream-processor",
  "actor": "team-analytics-cd",
  "observedAt": "2026-12-01T10:30:00Z"
}
~~~

This is an **illustrative event schema**, not a vendor standard. Require authentication, service/environment-scoped authorization, idempotency/deduplication, and payload validation. Never emit **HEALTHY** solely because resource creation finished; enforce workload-appropriate health criteria.

### 8.3. Telemetry Contract

At minimum, off-ramp signals should standardize:

- Service name / service ID.
- Environment and artifact/workload version.
- Owner or link to catalog ownership.
- Deployment ID or release timestamp for incident correlation.
- Logs, metrics, traces, or suitable workload-specific signals.
- Error, latency, lag, saturation, and recovery-relevant signals.

For a stream processor, track **input event rate, event processing lag, processing duration, failure/retry rate, state recovery duration, checkpoint success, and storage saturation**. Align SLIs/SLOs with business semantics—such as end-to-end event enrichment latency—instead of forcing HTTP request latency.

### 8.4. IAM, Network, and Secrets Contract

Adapters must guarantee:

1. Managed identity sources; avoid indefinite shared static accounts.
2. Least-privilege scoped access with expiration and audit trails.
3. Policy-compliant secret references and retrieval paths.
4. Network policies/exposure matching approved needs.
5. Any expansion of privileges or access to sensitive data loops back through review.

**Never convert temporary trial rights into permanent permissions.** Sandbox connectivity exemptions must never leak automatically into production without independent review and authorization.

### 8.5. Resource and Cost Tracking

Resources provisioned via off-ramps should carry tags/labels for **service ID, owner, environment, cost center, or equivalent mapping**, even when running in separate clusters. Where automatic tagging is unavailable, implement alternative inventory tracking. If the platform cannot ingest costs from a separate provider, the contract must designate who tracks budgets and forecasts growth.

An "escape hatch" featuring only a creation flow without **inspect, update, and decommission** workflows quickly becomes a graveyard of orphaned infrastructure.

## 9. Risk Assessment and Quality Assurance Before Activation

Off-ramps receive less centralized testing than primary golden paths, so design verification plans around **actual risk** rather than rigid identical checklists.

### 9.1. Simple Risk Matrix

| Factor | Lower Risk | Higher Risk | Verification Focus |
|---|---|---|---|
| Environment | Sandbox with TTL and synthetic data | User-facing production | Environment-tiered policies and approvals |
| Data | Test data without sensitive info | Personal, secret, or regulated data | Classification, residency, encryption |
| Permissions | Read-only within one namespace | Cross-account, admin, wildcards | Authorization review, least privilege |
| Network | Internal-only, restricted links | Internet-facing, cross-region | Attack surface and connectivity tests |
| Blast radius | Non-critical isolated job | Many dependent services | Reliability/recovery drills, blast radius |
| Recoverability | Stateless, easy rebuild | Stateful, strict RPO/RTO | Backups/restore, checkpoints, consistency |
| Technology | Mature, well-understood tools | Brand-new engine, sparse expertise | Support plan, version lifecycle |

If numerical risk scoring is used, document scoring rules and decision owners. The matrix **guides reviews** without replacing organizational governance.

### 9.2. Positive and Negative Tests

A verification plan should cover at minimum:

| Scenario | Passing Evidence |
|---|---|
| Valid service registration | Catalog reflects owner and off-ramp mode |
| Authorized resource request | Resources created within scope/quota with audit log |
| Artifact build/publish | Digest, commit, and build provenance captured |
| Deploy via custom runtime | Deployment events reflect actual runtime state |
| Startup and test data run | Health, processing output, and telemetry verify |
| Insufficient permissions | Request rejected; no excess resources created |
| Invalid or expired secret | Workload fails safely; zero secrets leaked to logs |
| Untrusted artifact | Mandatory policy/gate blocks deployment |
| Mid-flight controller error | Step status recorded; bounded retries/compensation work |
| Telemetry collector failure | Observability gap flagged; rollout not blindly marked healthy |
| State restore after failure | Offsets/checkpoints/data recover per published criteria |
| Exception expiration | Review/escalation triggers; privileges never auto-renew silently |

For production, run fault behaviors in representative test environments first. Never deliberately break live serving systems solely to test policies.

### 9.3. Criteria for Transitioning to `ACTIVE`

An off-ramp should not enter **ACTIVE** merely because an architecture doc was approved. Typical activation gates include:

- Scope and policies approved; scoped permissions granted.
- Repository and artifacts hold provenance evidence.
- Live runtime processes representative test data cleanly.
- Catalog, dashboards, alerts, and runbooks have verified owners and links.
- Deployment and rollback/recovery flows tested.
- Support boundary acknowledged and accepted by both teams.
- Review date, return-to-path plan, or long-term strategy recorded.

**Define Done around workload semantics.** A streaming worker proves readiness by processing and checkpointing a test event stream rather than serving an HTTP health check. A batch pipeline succeeds when a test run finishes and writes valid outputs.

## 10. Hands-On Example: `event-enrichment-worker` Leaving the `managed-worker` Path

### Context

`team-analytics` runs a stream consumer on the **managed-worker** golden path that reads events, calls an enrichment service, and writes outputs. As volume grows, the workload requires local state retention and event-time windowing unsupported by the current managed-worker runtime. Staging benchmarks prove adding CPU/replicas does not solve stateful processing requirements.

The team proposes a **custom stream processor** while keeping IDP identity, secrets, registry, service catalog, and observability.

### Step 1 — Prove the Capability Gap

The team builds a concise comparison:

| Requirement | Current Managed Worker | Evidence |
|---|---|---|
| Event-time windows / stateful joins | No supported abstraction | Business spec and compatibility review |
| Stateful checkpoint/recovery | Limited in current runtime | Recovery test failed acceptance criteria |
| Target throughput | Larger profiles still insufficient under model | Benchmarks with config and test dataset |
| Identity, secrets, catalog | Well supported | No reason to change |
| Logs, metrics, traces | Shared interfaces exist | Can integrate compatible SDK/exporter |

This check may reveal another supported golden path already solves the need. If so, take that path and skip the off-ramp.

### Step 2 — Propose Target Architecture

The team cleanly separates what changes from what stays shared:

~~~mermaid
flowchart LR
    Source["Event source / message broker"] --> Processor["Custom stream engine<br/>owned by team-analytics"]
    Processor --> Sink["Managed datastore / output"]
    Identity["Platform identity + secrets"] --> Processor
    Registry["Approved artifact registry"] --> Controller["Team-managed controller"]
    Controller --> Processor
    Processor --> Signals["Logs / metrics / traces"]
    Signals --> Telemetry["Platform telemetry"]
    Controller --> Events["Deployment events API"]
    Events --> Catalog["Service catalog"]
    Telemetry --> Catalog
~~~

*In Mermaid, node text merely labels components; the diagram is not a detailed deployment topology. If a renderer does not support line breaks inside nodes, replace with short single-line labels.*

**Never give custom controllers full cloud-account admin rights.** They must run under scoped identities, provision/deploy only approved resources, and report deployment events back to the platform.

### Step 3 — Establish Review Scope and Support Commitments

- **Initial scope:** `staging`, synthetic or policy-compliant sanitized data, bounded quotas.
- **Support:** platform supports IAM/registry/telemetry contracts; `team-analytics` supports stream engine/controller/backups.
- **Guardrails:** non-privileged per policy, images from trusted registry, secrets via references, allowlisted networking.
- **Evidence:** build provenance, test event processing, checkpoint restore, deployment events, dashboards.
- **Review:** scheduled review date post-trial; production considered only after meeting criteria.

### Step 4 — Self-Serve Remaining Shared Capabilities

The team calls platform APIs to provision resources, identity, secret references, and telemetry namespaces within quota. This remains self-service, while **the API makes no support promise for the team-managed stream engine**.

The API returns resource references, operation status, and links; the app team wires their controller against the agreed contracts and policies.

### Step 5 — Verify the Journey

The team builds an identified artifact, deploys to `staging`, injects test events, and verifies:

1. Service ingests and processes controlled inputs accurately.
2. State/checkpoints persist and recover cleanly across simulated restarts.
3. Pending events, processing duration, and error/retry rates emit live signals.
4. Deployment events include artifact digest and service ID.
5. Catalog links to owner, dashboard, runbook, and support boundary.
6. Negative tests confirm unauthorized permissions and disallowed network exposure fail.
7. Resources stay within quota with safe scaling and teardown.

If any check fails, status stays **REMEDIATION_REQUIRED** (or equivalent), never `ACTIVE`.

### Step 6 — Production Readiness and Operations

Once `staging` passes, the team evaluates:

- Handling event schema evolution and backward compatibility.
- Backup/checkpoint plans, state recovery, and RPO/RTO targets where required.
- Upgrading stream engine versions without losing data or causing uncontrolled duplicate processing.
- Actionable alerts and runbooks for lag, failed checkpoints, and backpressure.
- Access policies, secret rotation, broker/datastore dependencies, and cost.
- Recognizing app rollback, config rollback, and data recovery as distinct actions.

Production authorization rests on **verified evidence and proper sign-off**, never automatically implied by passing `staging`.

### Step 7 — Re-Evaluate

After an operating cycle, the platform team analyzes how many teams need stream processors, which tickets recur, which adapters stabilized, and which teams handle operations well. Three sensible outcomes exist:

- Renew the off-ramp with a fresh review date and documented rationale.
- Graduate the custom solution into a **managed streaming capability** if multi-team demand and platform support capacity align.
- Migrate to another path or decommission if the need fades.

Approving an off-ramp does not obligate the platform to maintain it forever.

## 11. Designing the Return Path (On-Ramp) and Exit Plan

**Write the exit strategy at the start**, while the team still remembers every architectural decision made. Waiting until the custom runtime hits end-of-life or key engineers leave makes migration vastly harder.

### 11.1. Hooks to Preserve So Teams Are Not Locked into Custom Stacks

- Stable **Service ID and owner** in the catalog across runtime changes.
- Traceable **source and artifact metadata** stored in standard formats.
- Clear **dependency specs and interface contracts** backed by compatibility tests.
- Versioned **infrastructure configs** with transition plans.
- **Data and state** export/transform/import procedures with integrity checks.
- **Monitoring** oriented around business outcomes rather than tightly coupled to internal engine metric names.
- **Runbooks** detailing phased migration and rollback.

Returning to a golden path is rarely a one-line manifest edit, especially for **stateful workloads**. Verify data formats, message offsets, ordering, delivery semantics, and parallel execution behavior.

### 11.2. Controlled Migration Scenario

A structured plan may include:

1. **Assessment:** confirm the target golden path genuinely meets live requirements.
2. **Compatibility design:** compare behavior, protocols, data schemas, SLOs, and limits.
3. **Target provisioning:** create the new environment via the standard path within approved scope.
4. **Data/state sync:** snapshots, backfills, CDC, or equivalent mechanisms with consistency verification.
5. **Parallel run or shadow traffic:** compare outputs without affecting live users where feasible.
6. **Traffic/consumer cutover:** shift in phases while monitoring SLIs and data integrity.
7. **Failure recovery:** enforce abort thresholds and rollback routes where data/versions allow.
8. **Old-path teardown:** after stability holds, decommission custom resources, revoke excess rights, and update catalog.
9. **Close off-ramp record:** archive evidence, lessons learned, and cost review.

For stateful systems, **data rollback is harder than binary rollback**. Define the point of no return, compatibility between old and new writers/readers, and who authorizes crossing that threshold.

### 11.3. Decommissioning Is a Valid Outcome

When a workload sunsets or an experiment ends, safe teardown completes the lifecycle. Address retention, backups, keys/secrets, network rules, catalog records, DNS, alerts, and cost cleanup. Never auto-delete production data simply because a review date elapsed.

## 12. Measuring Off-Ramp Effectiveness as Part of the IDP Product

An internal platform product must spot both when the golden path **lacks capabilities** and when off-ramps **create unsustainable cost**.

| Metric | Meaning | Watch Out For |
|---|---|---|
| **Off-ramp request rate** | Share of new needs requesting off-path setups | Group by use case; avoid double counting |
| **Redirect-to-supported rate** | Share resolved using existing profiles/paths | High rates often signal discoverability or doc gaps |
| **Time to decision** | Valid request to clear decision | Separate requester wait time from reviewer wait time |
| **Time to safe activation** | Approval to `ACTIVE` with verified evidence | Pinpoints integration and verification friction |
| **Exception aging** | Active duration and share past review dates | Flags lingering tech debt and risk |
| **Support load** | Tickets/incidents per runtime/off-ramp mode | Normalize by usage and complexity |
| **Policy conformance** | Share of off-ramps proving invariants | Measures real governance, not just paper approvals |
| **Recovery readiness** | Share with tested runbooks/backup drills | Distinguish having docs from tested drills |
| **Return / productization rate** | Share returning to path or graduating to new capabilities | Tracks the product feedback loop |
| **Developer satisfaction** | Clarity of scope, support intake, error handling | Combine surveys with interviews |

For example: many off-ramp requests asking for canary on a runtime that already supports it indicate a **feature discoverability issue**, not a need to build new capabilities. Conversely, several teams building identical custom stream processors suggest investing in a managed capability.

**Never set a simplistic goal of "driving off-ramps to zero."** Given legitimate specialized workloads, well-governed off-ramps demonstrate the platform supports business needs rather than failing. Judge quality by decision speed, safety, operability, cost, and developer experience.

## 13. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Treating off-ramps as policy bypass buttons | Security exposure and lost auditability | Keep invariants and enforcement at authoritative layers |
| Squeezing specialized workloads into one template | Shadow workarounds and fragile configs multiply | Publish path scope, alternative paths, and off-ramp channels |
| Granting blanket admin rights as an escape hatch | Unbounded blast radius, long-lived credentials | Grant scoped capabilities and least-privilege identities |
| Approving off-ramps with a casual "OK" | Unclear scope, owner, support, expiration | Require explicit audited decision records |
| Leaving off-ramp services out of the catalog | On-call cannot find owner or logs during outages | Enforce mandatory metadata and links |
| Lacking deployment/telemetry contracts | Impossible to trace incidents back to releases | Require adapters emitting consistent events and signals |
| Platform promising support for custom controllers | Misplaced accountability and support overload | Publish layered support contracts |
| Teams assuming platform supports nothing off-path | Shared capabilities wasted; poor coordination | Explicitly list shared services still provided |
| Not verifying true `ACTIVE` state | Workloads marked live before running cleanly | Base DoD on live health/processing and evidence |
| Omitting review dates or return paths | Exceptions live forever on aging tech | Timebox, re-evaluate, and plan migration/decommissioning |
| Treating `staging` pass as production readiness | Overlooks data scale, blast radius, recovery | Enforce risk-matched production readiness reviews |
| Turning every off-ramp into a platform feature | Bloated APIs and unsustainable support cost | Prioritize by broad demand, value, and operability |

## 14. Checklist for Launching a Trustworthy Off-Ramp

### Before Approval

- [ ] Golden path use cases and scope limits have been checked.
- [ ] Supported options, extensions, and alternative paths were evaluated first.
- [ ] Evidence demonstrates real technical needs, constraints, and impact.
- [ ] Service ID, owner, environments, data classification, and network exposure are defined.
- [ ] Mandatory security and governance invariants are stated.
- [ ] Risk assessment matches environment and data sensitivity.
- [ ] Mechanisms for permissions, IAM, secrets, and artifact sources are clear.
- [ ] Support boundary, support channels, and on-call roles are assigned.
- [ ] Decision specifies scope, conditions, approver, and review date.
- [ ] Implementation plan tests both happy paths and failure recovery.

### Before Marking `ACTIVE`

- [ ] Service catalog displays owner, runtime mode, off-ramp ref, links, and contacts.
- [ ] Resources provisioned within permissions/quotas with audit logs and teardown path.
- [ ] Builds/releases record artifact, commit, and deployment metadata.
- [ ] Live policy checks pass—not just verbal promises.
- [ ] Workload processes test traffic/data per workload-appropriate DoD.
- [ ] Logs, metrics, traces, or equivalent signals are queryable.
- [ ] Alerts route to the owning team and link to runbooks.
- [ ] Recovery/rollback/backups verified per workload criticality.
- [ ] Separate production readiness review completed where applicable.
- [ ] Accountable owner and next review date are recorded.

### Throughout Lifecycle

- [ ] Changes in scope or risk trigger re-review.
- [ ] Policy drift, versions, vulnerabilities, costs, and support load are monitored.
- [ ] Exceptions and support windows are actively reviewed rather than silently extended.
- [ ] Multi-team recurring needs are evaluated for productization.
- [ ] On-ramp migration or data-safe decommissioning plans stay maintained.

## 15. Practical Exercises and Self-Check Questions

### Exercise A — Picking the Right Route

In an IDP with golden paths for HTTP APIs, queue workers, and batch jobs, teams submit requests:

1. **Team A:** an internal API needs the `medium` profile instead of `small`.
2. **Team B:** a worker needs a custom business contract test absent from the template.
3. **Team C:** a stream job needs a stateful engine and custom checkpointing not yet supported.
4. **Team D:** a service asks to skip secret scanning to speed up pipelines.
5. **Team E:** an API wants canary rollouts even though the target environment lacks a traffic router.

For each case, choose: stay on path, supported parameter, extension, alternative path, managed off-ramp, conditional exception, or reject. Explain affected invariants, required evidence, and responsibility boundaries, and write clear feedback so users understand the decision without guessing.

### Exercise B — Drafting an Off-Ramp Record

You are designing **fraud-scoring-engine**, which needs hardware accelerators and specialized libraries. Create an off-ramp record covering:

- Business goal and proof current golden paths do not fit.
- Expected runtime configuration, environments, and data classification.
- Shared IDP capabilities retained.
- Required permissions/networking/secrets and where policies are enforced.
- Service catalog metadata and deployment/telemetry contracts.
- RACI and layer-by-layer support commitments.
- Positive/negative tests, `ACTIVE` criteria, and production readiness checks.
- Review cadence and exit strategy once managed GPU capability launches.

**Passing criteria:** approvers can decide from evidence; developers can execute; on-call engineers know who owns each piece and how to investigate incidents.

### Exercise C — Designing the Return Path

A team operated a self-managed Kafka connector for two years. The IDP now supports a managed connector and wants to migrate application by application.

Describe the plan: compatibility comparison, preserving source offsets, verifying message processing semantics, parallel running where feasible, cutover, handling duplicate/lost messages, rollback, cleaning up old credentials and catalog metadata, and closing the off-ramp contract. Explicitly identify **the point where simple rollback stops working** and who has authority to cross it.

### Self-Check Questions

1. Why should an off-ramp be a structured workflow in the developer portal rather than a shared admin role?
2. How does an **unsupported** workload differ from a **policy-prohibited** configuration?
3. How can you maintain artifact and deployment traceability when an app team uses a custom CD controller?
4. Once an off-ramp is approved, what proves it has genuinely reached `ACTIVE`?
5. Who handles an incident where central telemetry ingestion works fine, yet an app's custom exporter emits invalid schemas?
6. Why must an exception specify scope, owner, review date, and teardown plan?
7. In stateful streaming, how do application rollback and data recovery differ?
8. When should several similar off-ramps graduate into a managed platform capability?
9. Why is setting a KPI of "zero off-ramps" wrong for most platforms?
10. Which terms must appear in a support contract to make on-call incident handling effective?

## Conclusion

When application needs surpass golden path boundaries, **off-ramps must be built as a first-class IDP capability**. A well-designed off-ramp lets developers pick fit-for-purpose technologies, document rationale, keep mandatory policies intact, and reuse shared capabilities like identity, service catalog, artifacts, audits, and telemetry. It carries **a formal record, clear states, activation gates, verifiable evidence, support boundaries, ownership, and lifecycle governance**.

Through this structure, product teams gain flexibility when genuinely needed without compromising organizational operational reliability. Meanwhile, platform teams gather clear signals to improve existing golden paths, launch new managed capabilities, and smooth the road back when conditions align. An off-ramp is not the end of the platform-application relationship; it is **an intentional contract balancing autonomy, accountability, and sustainable collaboration**.

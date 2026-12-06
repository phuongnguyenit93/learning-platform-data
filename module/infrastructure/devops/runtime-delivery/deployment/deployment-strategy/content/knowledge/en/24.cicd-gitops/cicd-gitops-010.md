# Separating Strategy Knowledge from Tool-Specific Configuration

## 1. Why Must They Be Separated?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; they practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud.

Strategy answers how the system should behave and why. Tool configuration answers which fields, schemas, permissions, and parameters must be declared so a tool executes that behavior.

For example, deciding to start Canary at 5%, watch guardrails, and scale up gradually is strategy. Declaring route weights, analysis templates, pause durations, and abort actions in a specific controller's schema is tool configuration.

## 2. Learning Outcomes

After this lesson, you will be able to:

- Distinguish strategy, delivery architecture, and tool configuration.
- Explain responsibilities of CI, Continuous Delivery, Continuous Deployment, and GitOps.
- Select sources of truth for artifacts and desired state.
- Translate deployment requirements into required capabilities.
- Recognize tool- and version-dependent syntax.
- Organize strategy, configuration, and runbook documentation separately.

## 3. Three Layers of Knowledge to Separate

A useful organization splits content into three layers. Each layer has different questions, outputs, and tool coupling.

| Layer | Core Question | Typical Output | Tool Dependency |
| --- | --- | --- | --- |
| Deployment strategy | How should we minimize risk, downtime, and blast radius? | Choice of Recreate/Rolling/Blue-Green/Canary, rollout stages, guardrails, rollback criteria | Low |
| Delivery architecture and workflow | How do components coordinate and transfer desired state? | Pipeline boundaries, artifact flow, GitOps ownership, promotion model, trust boundaries | Medium |
| Tool configuration | What must be declared for a tool to execute the workflow? | Workflow files, controller resources, values, policies, credentials, schema-specific parameters | High |

### 3.1. Strategy Layer

This layer describes goals and decisions decoupled from specific syntax. For example:

- Canary starts with a small cohort and increases exposure only when guardrails pass.
- Blue-Green must keep the old environment capable of receiving traffic again during the rollback window.
- Rolling Update must guarantee mixed-version compatibility.
- Migrations must remain compatible with both old and new application versions during overlap.
- Releases need halt criteria based on errors, latency, business outcomes, and data integrity.

These decisions remain meaningful even if an organization switches from Jenkins to GitHub Actions or from Argo CD to another delivery controller.

### 3.2. Architecture and Workflow Layer

This layer describes pipelines, registries, repositories, controllers, clusters, and trust boundaries. For example:

- CI builds an immutable artifact and outputs its digest.
- Artifacts are signed and carry provenance.
- A repository stores desired state for production.
- A GitOps controller reads the repository and reconciles the cluster.
- Promotion creates a commit or pull request updating the image digest.
- Policies inspect manifests before the controller applies them.

These ideas can be implemented with various tools, yet the topology and component coordination are organizational architecture choices.

### 3.3. Tool Configuration Layer

This layer holds details meaningful only within a specific tool or version:

- Field names, enums, annotations, labels, and API versions.
- Workflow/job/step structures.
- Expression, template, and variable interpolation syntax.
- Action/plugin/provider names and version referencing.
- Authentication, RBAC, and secret configuration.
- Default values, timeouts, retries, and tool-specific behaviors.
- How analysis templates or traffic routing resources are declared.

Configurations must be checked against documentation and schemas for the exact version used. Do not take an example from one tool and assume another shares the same fields or semantics.

## 4. Separating Strategic Decisions from Tool Configuration

The same goal can be realized in multiple ways. The table below outlines the boundary:

| Requirement | Strategy Knowledge | Deep Configuration |
| --- | --- | --- |
| Canary | Start with small exposure, watch guardrails, advance by stages | Weights, route objects, step lists, pause durations, analysis resources |
| Blue-Green | Maintain two environments with ability to switch traffic back | Service selectors, ingress routes, target groups, deployment slots |
| Rolling Update | Bound unavailable replicas and control overlap | `maxSurge`, `maxUnavailable`, readiness probes, termination grace period |
| Rollback | Define triggers, recovery targets, compatibility, and verification | Revision selectors, rollback commands, Git revert, controller-specific actions |
| Health gates | Promote only when service and critical journeys pass | Probe paths, metric queries, analysis templates, threshold expressions |
| Promotion | Advance releases across environments via approvals and evidence | Environment rules, protected branches, manual jobs, promotion resources |
| Artifact integrity | Use the exact built/tested artifact and verify origin | Digest fields, signature policies, attestation verifiers |
| GitOps | Desired state managed and reviewed via version control | Repository paths, Kustomize/Helm sources, sync policies, reconciliation settings |

A strategic decision should not merely say "set `maxUnavailable` to 0" without explaining rationale and impact. Conversely, configuration documentation should not merely say "use Rolling Update" while omitting actual parameters, schema versions, and testing methods.

## 5. What Is a Deployment Strategy?

A deployment strategy describes how a new version enters service, how traffic or workloads transition, how outcomes are observed, and how recovery works if a release fails.

It must answer:

1. Will the new version run alongside or replace the old version?
2. Is traffic shifted all at once, by percentage, or by cohort?
3. Is there an overlap window between versions?
4. How many resources are required during transition?
5. Which health conditions and business outcomes must pass?
6. When to pause, roll back, or roll forward?
7. Are databases, events, caches, sessions, and older clients compatible?
8. Who holds authority to promote and who owns recovery?

### 5.1. Recreate

Stops the old workload and starts the new version. This is simple and suits workloads that tolerate downtime or environments unable to run versions concurrently. Strategy must account for zero-instance duration, startup, readiness, queue backlogs, and recovery plans.

Tool configuration specifies the controller strategy, shutdown behavior, startup probes, and concrete timeouts.

### 5.2. Rolling Update

Replaces replicas incrementally to preserve capacity during rollout. Strategy must account for minimum serving replicas, mixed-version compatibility, draining, surge capacity, and behavior when new Pods fail to become Ready.

Tool configuration expresses replica counts, max surge/unavailable, readiness, and termination grace periods.

### 5.3. Blue-Green

Maintains two environments, verifies the new environment, and switches traffic. Strategy must ensure the old environment remains capable of serving and data written by the new environment stays compatible upon fallback.

Tool configuration identifies services/routes/target groups, selectors, cutover, and connection draining.

### 5.4. Canary

Exposes the new version to a small traffic share or cohort, observes, and gradually increases exposure. Strategy must select traffic-splitting methods, sufficient sample sizes, reliable metrics, guardrails, and rollback conditions.

Tool configuration expresses traffic weights, analysis queries, pauses, promotion, and abort actions.

These strategic concepts should be learned independently of any single controller's syntax. Nevertheless, operators must still verify that the controller can faithfully execute the chosen behavior.

## 6. CI, Continuous Delivery, Continuous Deployment, and GitOps

These terms are often conflated. Distinguish them by responsibility.

| Concept | Goal | Key Activities | Endpoint |
| --- | --- | --- | --- |
| Continuous Integration (CI) | Integrate changes frequently with verifiable quality | Build, test, lint, scan, package | Artifact and build/test evidence |
| Continuous Delivery | Keep software constantly in a releasable state | CI, packaging, verification, preparing promotions and releases | Ready to deploy via a decision/approval |
| Continuous Deployment | Automatically move policy-compliant changes to production | CI and delivery automation with automated policies | Production updated when all gates pass |
| GitOps | Manage desired state via version control and reconciliation | Review changes, commit desired state, controller pulls and reconciles | Runtime converges on declared state or reports error |

GitOps is not a single rollout strategy. An organization can use GitOps to manage Rolling Updates, Blue-Green, or Canary. Likewise, CI/CD does not mean every release must enter production automatically without approval.

### 6.1. CI Produces Artifacts; It Does Not Decide Everything About Production

CI is typically responsible for building, testing, security checks, and producing immutable artifacts. It must output image digests, build metadata, and provenance so downstream steps know exactly which artifact was verified.

Whether an artifact is promoted, into which environment, using which strategy, and whether approval is required belong to delivery/release policy.

### 6.2. Continuous Delivery Can Include Approval

Continuous Delivery ensures a release is ready whenever the organization decides to ship. Manual approvals or release windows do not negate Continuous Delivery if artifacts and workflows are ready.

### 6.3. Continuous Deployment Requires Clear Policies

If production deploys automatically, policies must specify tests, security gates, canary analysis, business guardrails, rollbacks, and override authorities. "Automated" does not mean bypassing controls.

### 6.4. GitOps Is a Desired-State Management Model

In GitOps, desired-state changes are typically reviewed and stored in Git. Controllers observe repositories or artifact sources and reconcile runtime. Pipelines can update repositories instead of using credentials to directly mutate clusters.

## 7. Sources of Truth and Artifact Flow

A delivery system must assign sources of truth for source code, artifacts, and desired state.

| Data | Typical Source of Truth | Example |
| --- | --- | --- |
| Source code | Source repository | Application's Git repository |
| Build/test results | CI runs and attestations | Commit, workflow run, test report |
| Artifacts | Container/package registry | Image digest or package checksum |
| Deployment desired state | Environment/config repository | Manifests, Helm values, Kustomize overlays |
| Runtime observations | Monitoring/logging/tracing | Actual versions, health, traffic, errors |
| Release decisions | Change/release records | Approvals, gate results, rollout evidence |

Do not let multiple sources write desired state without ownership rules. If a pipeline edits Git while also running commands directly against the cluster while a GitOps controller reconciles, the two mechanisms can overwrite each other.

### 7.1. Immutable Artifacts

Build one artifact and promote that exact artifact across environments. Use digests instead of overwritable tags. For example, tag `v42` could point to a different image the next day if the registry allows mutable tags; digests identify exact content.

### 7.2. Reviewed Desired State

Environment repositories should hold chosen versions or digests, environment configuration, and relevant rollout metadata. Production changes need appropriate reviews, policies, and audits.

### 7.3. Runtime State Is Evidence, Not Source of Truth

Dashboards show what the cluster is currently running; Git shows what the organization intends the cluster to run. Comparing both states detects drift. Never alter dashboards or overwrite Git merely to hide drift.

## 8. Responsibility Boundaries Between CI and GitOps Controllers

A reference architecture:

~~~mermaid
flowchart LR
    A[Source commit] --> B[CI: build and test]
    B --> C[Immutable artifact]
    C --> D[Security and provenance checks]
    D --> E[Promotion change]
    E --> F[Environment Git repository]
    F --> G[GitOps controller]
    G --> H[Kubernetes or cloud runtime]
    H --> I[Metrics and synthetic checks]
    I --> J[Promote, hold or rollback decision]
    J --> E
~~~

### 8.1. CI Pipeline

A CI pipeline can:

- Build images/packages.
- Run unit, integration, and contract tests.
- Scan dependencies, images, and IaC.
- Sign artifacts and produce provenance.
- Publish artifacts by digest.
- Generate release metadata.

CI does not necessarily need production cluster permissions. Reducing direct deploy permissions separates build trust boundaries from runtime control.

### 8.2. Promotion Workflow

A promotion workflow can:

- Select verified digests.
- Open pull requests updating the environment repository.
- Run policy checks and manifest validation.
- Require approvals per environment.
- Record release ID, change ID, and promotion rationale.

### 8.3. GitOps Controller

A controller can:

- Watch desired state.
- Fetch repositories/OCI artifacts.
- Render manifests through configured toolchains.
- Reconcile runtime.
- Report sync/health/drift status.
- Coordinate with rollout controllers if present.

Controllers do not inherently know business outcomes without being connected to appropriate metrics or analysis mechanisms. Clearly design who evaluates Canaries and who triggers promote/abort actions.

### 8.4. Observability and Release Decisions

Monitoring provides metrics, logs, traces, and synthetic results. Release policies/controllers use this evidence to decide whether to continue, hold stages, or roll back. If telemetry is missing, status must reflect insufficient evidence.

## 9. Organizing Strategy Knowledge and Tool Documentation

Learning materials should help learners grasp principles first, then look up configuration for the specific tool and version in use.

| Document | Content to Include | Content to Avoid |
| --- | --- | --- |
| Deployment strategy | Goals, trade-offs, selection, rollout stages, rollback criteria | Controller-specific field schemas |
| CI/CD architecture | Artifact flow, trust boundaries, ownership, promotion models | Screen-by-screen clickthroughs for one product |
| GitOps principles | Desired state, reconciliation, drift, pull model, repo ownership | Assuming every controller uses identical annotations |
| Tool configuration guide | Syntax, API versions, fields, defaults, version pinning | Claiming config equals universal strategy |
| Operational runbook | Symptoms, checks, actions, and verification | Listing bare commands lacking conditions/intent |
| Troubleshooting guide | Common version-specific failures and diagnostics | Treating a plugin bug as a universal tool flaw |

Every configuration example must document the tool, version, scope, assumptions, and verification method. An Argo CD example should not be presented as generic GitOps configuration; GitHub Actions syntax is not universal CI syntax.

## 10. Signs Documentation Has Mixed the Two Layers

Indicators that strategic content and tool configuration are conflated:

- A lesson defines Canary using one controller's field names.
- A single `Jenkinsfile` example is used to explain all of CI/CD.
- GitOps docs only explain enabling auto-sync without explaining desired state and drift.
- Learners must memorize annotations without understanding how they affect traffic or Pod lifecycles.
- A parameter is called mandatory even though it is mandatory only in one tool version.
- Changing tools forces rewriting the entire strategy guide because principles were never separated.
- Runbooks list only commands, lacking execution conditions, expected results, and rollback if commands fail.

The fix is keeping strategy at the capability and behavior level; move syntax, schemas, commands, and UI steps into separate tool documentation. Link the two documents via clearly labeled examples and a requirements-to-capabilities mapping table.

## 11. Selecting Tools by Capability, Not Product Name

Before picking a CI/CD or GitOps tool, translate strategic requirements into a list of required capabilities. Only then compare products, versions, costs, and operational overhead.

| Required Capability | Evaluation Question | Evidence to Demand |
| --- | --- | --- |
| Artifact promotion | Can the exact built digest be promoted across environments? | Release record and unchanged digest |
| Approval/policy | Can approvals be required by environment or risk level? | Audit logs and policy evaluations |
| Desired-state reconciliation | Does the controller detect and fix drift? | Sync status and drift reports |
| Progressive delivery | Can traffic be split by weight/cohort or ring? | Actual traffic per stage |
| Health analysis | Can metrics, synthetic checks, and business guardrails be evaluated? | Analysis results with samples and timestamps |
| Pause/abort | Can rollouts hold or halt automatically on gate failures? | Gate failure test cases |
| Rollback | Can it return to a stable version and verify afterward? | Rehearsal records |
| Secrets/RBAC | Can pipeline and controller permissions enforce least privilege? | Permission reviews |
| Audit/provenance | Can artifacts trace back to commits and builds? | Signatures, attestations, release metadata |
| Multi-cluster/environment | Can permissions and multiple clusters be managed cleanly? | Environment ownership and access tests |

A feature-rich tool is unsuitable if the organization cannot operate it safely. Evaluate complexity, team skills, upgrade cadence, support model, debuggability, and cost.

### 11.1. Distinguishing Capability from Implementation

Capability is required behavior—for example, "hold rollout if p95 exceeds threshold." Implementation is how a product expresses that behavior—for example, metric queries, analysis resources, and pause steps. When comparing tools, verify actual behavior rather than merely comparing similar field names.

### 11.2. Do Not Infer Capabilities from Feature Names

A tool advertising progressive delivery does not automatically support every routing type, metric provider, multi-region setup, or rollback behavior. Verify limits and needed integrations for the exact version.

## 12. Mapping Strategies to Capabilities

This table helps start designs, not prescribe mandatory configs for a specific product.

| Strategy | Minimum Capabilities | Enhanced Capabilities | What to Verify |
| --- | --- | --- | --- |
| Recreate | Apply new workload, readiness, artifact rollback | Maintenance windows, draining, and queue pauses | Actual downtime, startup, and data compatibility |
| Rolling Update | Replica orchestration, readiness, surge/unavailable control | Automated rollout analysis, progressive pauses | Mixed-version traffic, capacity, and termination |
| Blue-Green | Two environments/pools, traffic switch | Automated smoke tests, weighted cutover, connection draining | Blue retains capacity and Green data compatibility |
| Canary | Traffic segmentation, version identity | Metric analysis, auto pause/abort, staged promotion | Real traffic share, sufficient samples, and blast radius |
| Ring | Cohort assignment, version pinning | Ring-level gates, tenant-aware telemetry | Membership, traffic mix, and per-ring rollback |

A deployment platform may provide part of these capabilities; the rest may come from Gateways, service meshes, rollout controllers, monitoring, or other automation. Document component owners and operational boundaries so nobody assumes a single tool handles the entire release lifecycle alone.

## 13. Separating Conceptual Policies from Execution Configuration

Policies describe conditions and decisions in a reviewable form. Execution configs map those policies into a tool's schema.

Conceptual policy example:

~~~yaml
release_policy:
  strategy: canary
  stages:
    - traffic_percent: 5
      minimum_observation: 10m
      minimum_requests: 3000
    - traffic_percent: 20
      minimum_observation: 15m
      minimum_requests: 10000
    - traffic_percent: 50
      minimum_observation: 20m
      minimum_requests: 20000
  guardrails:
    server_error_rate_max: 1%
    p95_latency_max: 350ms
    critical_business_errors_allowed: 0
  on_insufficient_telemetry: hold
  on_critical_guardrail_failure: abort
~~~

This is an illustrative policy representation for discussion, not a valid manifest for Argo Rollouts, Flagger, GitHub Actions, GitLab CI, or any specific controller. Units, measurement windows, denominators, metric sources, sample validity, and abort semantics must be defined before translating policy into configuration.

### 13.1. Policies Need Clear Semantics

A threshold like "error rate under 1%" is incomplete without specifying:
- Which errors count: 5xx, timeouts, business errors, or all?
- What is the denominator of requests?
- Measured per route, version, tenant, or whole service?
- Over what time window?
- How many minimum requests are required?
- What is decided if metrics are missing or scraping fails?
- Are there signals forcing immediate stops even before minimum samples?

### 13.2. Configuration Must Faithfully Express Policy

When translating policies into configs, review:
- Does the field mapping match schema and API version?
- Do units match: percent, fraction, seconds, or milliseconds?
- Do defaults alter behavior?
- Could retries/pauses leave a rollout waiting indefinitely?
- Does abort actually return traffic to a safe state?
- Are there logs/audits explaining why the controller decided?

### 13.3. Keep One Policy, Multiple Adapters

If an organization supports multiple environments, neutral policies can live in docs or repositories and map to per-controller configs. However, avoid creating overly generic abstractions that hide tool-specific capabilities. Adapters need tests proving equivalent behavior, not just field-name translation.

## 14. Example Metadata Labeling for Tool Configuration

Each configuration example should include metadata:

| Description Field | Content to Record |
| --- | --- |
| Tool | Product/controller/runner name |
| Version | Tool and API/schema version |
| Scope | CI pipeline, cluster, namespace, or environment |
| Purpose | Behavior to achieve |
| Preconditions | Permissions, secrets, CRDs, providers, and dependencies |
| Configuration | Reproducible files/fragments |
| Validation | Verification commands/schemas/tests |
| Expected behavior | What happens on success/failure |
| Rollback | How to return to a safe state |
| Limitations | Unsupported capabilities |

Illustrative example for tool documentation:

~~~text
Tool: <tool name>
Tool version: <verified version>
API/schema version: <manifest version>
Scope: <environment or namespace>
Purpose: deploy 5% Canary and hold stage when metrics lack samples
Files: <configuration paths>
Validation: <schema validation and integration tests>
Expected result: <observed traffic and states>
Rollback: <runbook and verification criteria>
~~~

Do not write "use latest version" as the version. Pin a specific version and record the verification date because schemas, defaults, and behaviors change.

## 15. Managing Environments, Promotion, and Access Permissions

Promotion strategy describes how artifacts move across environments and who may modify desired state. Tool configuration expresses branch protection, environment rules, approvals, RBAC, and credentials.

### 15.1. Separating Permissions

- CI needs rights to read source, build, and publish artifacts.
- Promotion automation needs rights to create changes or pull requests in the environment repository.
- GitOps controllers need rights to read desired state and reconcile permitted resources.
- Operators need intervention rights per role and audit.
- Monitoring needs telemetry read access; it does not by default need cluster edit rights.

Do not grant one all-powerful credential across all pipeline steps when responsibilities can be separated.

### 15.2. Secrets and Trust Boundaries

Secrets should not be committed to repositories in plaintext. Use secret managers or appropriate encryption mechanisms, scoping access and rotation. Never allow code from untrusted pull requests to access production secrets.

### 15.3. Promotion Does Not Modify the Artifact

Promotion should update references to verified artifacts—such as image digests—along with required environment configuration. Never rebuild a separate image for production and treat it as the same tested artifact.

### 15.4. Approvals and Audits

Approvals must bind to release IDs, artifact digests, environments, policy results, and change records. A bare "Approve" button is insufficient if the approver cannot see which artifact is being promoted and whether guardrails passed.

## 16. Multi-Layer Configuration Testing

Syntactically valid configuration is not necessarily behaviorally safe. Test from static checks through integration and rehearsals.

| Test Layer | Goal | Example |
| --- | --- | --- |
| Syntax/schema | Valid file per parser/schema | YAML parser, JSON schema, CRD validation |
| Static policy | Complies with org rules | Mandatory image digest, resource limits, no privileged containers |
| Unit/template tests | Templates render expected output | Helm/Kustomize rendering and snapshots |
| Integration | Components cooperate accurately | Pipeline publishes digest, controller syncs repository |
| Staging rehearsal | Production-like behavior | Canary traffic, synthetic checks, pause/abort |
| Failure-path tests | Proper handling when gates fail | Metrics exceed thresholds, provider down, sync errors |
| Rollback rehearsal | Return to a safe state | Traffic shift, app revision, data verification |
| Upgrade tests | Old configs compatible post-upgrade | CRD conversions, schema diffs, and canary upgrades |

Do not treat syntax validation as sole proof a release is safe. A manifest can be valid yet have wrong selectors, unmatched routes, under-privileged service accounts, or a controller lacking the required metric provider.

## 17. Tool Versioning and Upgrades

Tool configuration has its own lifecycle. Tool upgrades can alter API versions, defaults, permissions, plugin compatibility, or reconciliation behavior.

Before upgrading:

1. Identify tool version, controller version, CRD/API schemas, and plugin/provider versions.
2. Read release notes and deprecations/removals.
3. Check whether existing configs use fields slated for removal.
4. Render/validate manifests against target schemas.
5. Test in non-production environments.
6. Rehearse sync, pause, promote, and rollback.
7. Check controller state backup/restore if needed.
8. Upgrade in small scopes and observe.
9. Confirm GitOps reconciliation and drift post-upgrade.
10. Record the new version and update configuration documentation.

Do not upgrade tools simultaneously with major strategy changes without justification and controls. When errors occur, you need to tell whether the root cause came from an app release, config change, or controller change.

## 18. Troubleshooting by Layer

When a rollout fails, classify the layer before fixing.

| Symptom | Layer to Check First | Example Questions |
| --- | --- | --- |
| Artifact not published | CI/build | Did build/tests/registry credentials fail? |
| Wrong digest in environment | Promotion/artifact flow | Was the exact verified artifact promoted? |
| Git changed yet cluster does not sync | GitOps/controller | What are repository path, permissions, and reconciliation status? |
| Manifest rejected | Tool configuration/schema | Are API versions or fields valid? |
| Pods running yet receive no traffic | Runtime/service configuration | Do selectors, readiness, routes, and endpoints match? |
| Canary does not advance stage | Release policy/analysis | Are metrics, samples, pauses, and gates valid? |
| Code rollback succeeds yet error persists | Strategy/data/dependencies | Which schema, cache, queue, session, or side effect was not restored? |
| Cluster repeatedly reverted | Ownership/source of truth | Are multiple controllers or pipelines managing the resource? |

Do not edit multiple fields randomly at once. Collect controller events, rendered manifests, actual runtime state, logs, and release timelines to isolate the failing layer.

## 19. Hands-On Exercise: Classifying Requirements and Documentation

A team deploys the `orders` service via GitOps. CI builds the image, runs tests, and publishes the digest. Another repository stores production desired state. A GitOps controller syncs manifests. The team wants Canary 5% stepping to 20%, 50%, 100%, holding stages if p95 exceeds SLO or metrics lack samples, and rolling back if duplicate orders appear.

Classify the following items into three layers: strategy, architecture/workflow, or tool configuration.

1. Canary starts at 5% traffic.
2. Hold stage if p95 exceeds SLO.
3. Pipeline outputs an image digest after tests.
4. Promotion opens a pull request updating the production repository.
5. Field name used to configure traffic weight.
6. Custom resource API version.
7. GitOps controller reconciles desired state.
8. Consumers must be idempotent when re-receiving events.
9. Ingress controller-specific annotations.
10. Runbook verifying duplicate orders after rollback.

### Reference Solution Approach

- Items 1 and 2 belong to rollout strategy and release policy.
- Items 3, 4, and 7 belong to CI/CD-GitOps architecture/workflow.
- Items 5, 6, and 9 belong to tool configuration.
- Item 8 is an application/data design requirement and a strategic guardrail; specific inbox/dedup implementation belongs to the consumer's engineering layer.
- Item 10 belongs to operational runbooks, linked to rollback strategy and system verification methods.

Some items sit on layer boundaries. For instance, "hold stage if p95 exceeds SLO" is policy; PromQL queries, metric providers, and how the controller reads results are configuration. When classifying, determine whether you are describing behavior or how a tool executes that behavior.

### 19.1. Extension Exercise

Choose a CI tool and a GitOps tool your team uses. Create two separate documents:

- Strategy document: describes goals, rollout choices, guardrails, source of truth, promotion, and rollback.
- Configuration document: records tool versions, schemas, files, fields, permissions, validation, and expected behavior.

Then swap one tool for an alternative and evaluate which parts of the strategy document stay unchanged and which parts of the configuration must be rewritten. This tests whether documentation boundaries are sufficiently clear.

## 20. Checklist and Operational Principles

### Content Separation Checklist

- [ ] Goals and trade-offs of Recreate, Rolling Update, Blue-Green, and Canary are explained independently of tool syntax.
- [ ] Rollout decisions include guardrails, samples, pauses, promotion, and rollback criteria.
- [ ] CI, Continuous Delivery, Continuous Deployment, and GitOps are clearly distinguished.
- [ ] Sources of truth for source, artifacts, desired state, and runtime observations are assigned.
- [ ] Responsibilities of CI, promotion workflows, GitOps controllers, and monitoring do not overlap.
- [ ] Capabilities are described before comparing product names.
- [ ] Configuration examples include tool name, version, API/schema version, and scope.
- [ ] Conceptual policies are separated from executable configuration files.
- [ ] Syntax/schema, static, integration, failure-path, and rollback tests exist.
- [ ] Pipeline/controller/operator permissions follow least privilege.
- [ ] Tool upgrade plans and deprecation checks exist.
- [ ] Runbooks describe conditions, actions, expected results, and verification.

### Operational Principles

Learn strategy first to understand the required behavior, then learn architecture to understand how components coordinate, and finally dive into tool configuration. A sound strategy explains trade-offs, guardrails, and recovery conditions. Sound configuration includes versions, schemas, permissions, validation, and behavioral evidence.

CI creates and verifies artifacts; delivery policies decide how to promote; GitOps manages desired state and reconciles runtime; monitoring provides evidence for release decisions. Responsibilities may be integrated within the same platform yet still require clear boundaries.

When changing tools, preserve proven goals and policies, then map them onto new capabilities and schemas through testing. When a syntactically valid configuration fails to produce the desired behavior, investigate the mapping between policy, controller, and runtime. Never let one product's syntax become the definition of your deployment strategy.

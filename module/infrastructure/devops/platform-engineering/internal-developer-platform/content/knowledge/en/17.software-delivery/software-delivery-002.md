# Integrating Existing CI/CD Systems Instead of Building a Competing Execution Engine

When building an **Internal Developer Platform (IDP)**, platform teams often want to provide a **Build**, **Deploy**, or **Promote to production** button directly inside the developer portal. However, the enterprise may already operate a CI/CD system with its own runners, workflows, branch protections, secrets, approvals, build history, and dashboards. If the IDP builds a separate set of runners and an independent pipeline engine just to deliver a "one-click" experience, the company ends up operating **two competing execution systems**. They could deploy the same service to the same environment, enforce different policies, and report two conflicting sets of statuses.

A better approach in many organizations is for the **IDP to act as the self-service product and orchestration layer**, while **existing CI/CD systems continue executing the jobs they already handle well**. The IDP standardizes how developers request builds, tests, artifact releases, approvals, and deployments; CI/CD handles job/pipeline execution, runner management, and evidence emission. An existing deployment controller or GitOps reconciler can remain the component applying changes to the runtime. The platform must connect these components through **contracts**, **permissions**, **identities**, and **verifiable state**.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module: designing an IDP as an internal product for developers to self-create services, provision resources, and deploy along golden paths—combining service catalogs, templates, self-service APIs, guardrails, operability, and developer experience metrics. The API names, YAML, and diagrams below are **reference designs**, not official endpoints of GitHub Actions, GitLab CI, Jenkins, Tekton, Argo CD, or any specific vendor.

> **Core principle:** Simplifying developer experience **does not mean rebuilding the execution engine**. The IDP can serve as a unified entry point, but every action must have **one execution authority and one source of truth for actual state**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish responsibilities across the **IDP control plane**, **CI runner/orchestrator**, **artifact registry**, **release controller**, and **CD/GitOps reconciler**.
2. Explain the risks of having two systems simultaneously authorized to build, promote, or deploy the same service into the same environment.
3. Map existing CI/CD systems, access permissions, triggers, pipelines, approvals, secrets, artifacts, and states.
4. Select integration patterns: **native workflow invocation**, **reusable pipeline templates**, **event/webhook federation**, **read-only federation**, **GitOps pull-based deployment**, or multi-provider adapters.
5. Design self-service APIs and adapters using stable IDs, idempotency, correlation IDs, and semantics-preserving status mapping.
6. Define permission boundaries: what the IDP may request, what CI/CD may execute, who approves releases, and who modifies infrastructure.
7. Integrate test evidence, artifact digests, provenance, and security checks without creating bypasses around existing gates.
8. Design observation, retries, timeouts, reconciliation, and handling of delayed/duplicate events.
9. Plan a **phased** onboarding of services onto the golden path without breaking legacy pipelines or creating dual deployment controllers.
10. Measure developer experience and operational effectiveness via time to artifact/deployment, self-service rates, and tool context switches.

## 2. The Problem: New Developer Portal, Existing CI/CD Still Running

Suppose a company has:

- A **Service catalog** storing <code>service:org-rental/booking</code> and <code>component:org-rental/booking-api</code>.
- **Repositories** containing source, tests, lockfiles, and pipeline definitions.
- An existing **CI platform** running unit/integration tests, building OCI images, and publishing to a registry.
- An **Artifact registry** storing images and digests; some builds include SBOMs, provenance, or signatures.
- A **CD/GitOps system** deploying images to staging/production from deployment repositories.
- An existing **Approval workflow** governing production.
- A new IDP **Developer portal** aiming to offer self-service golden-path journeys.

A bad approach:

~~~mermaid
flowchart TD
    SRC["Source repository"] --> OLD["Existing CI: build + test + publish"]
    SRC --> NEW["IDP custom runners: build + test + publish"]
    OLD --> REG["Artifact registry"]
    NEW --> REG
    OLD --> CD["Existing CD"]
    NEW --> DIRECT["IDP patches cluster directly"]
    CD --> PROD["Production"]
    DIRECT --> PROD
~~~

Here there are **two write paths** to the registry or production, potentially using different branches, toolchains, tests, and approvals. The portal might report a deployment as <code>Ready</code> while existing CD immediately reconciles it back to a different revision.

The target approach:

~~~mermaid
flowchart TD
    DEV["Developer / Portal / CLI / Template"] --> IDP["IDP: intent + authorization + policy"]
    IDP --> API["Integration adapter"]
    API --> CI["Existing CI/CD: pipeline execution"]
    CI --> TEST["Test + Build + Evidence"]
    TEST --> REG["Artifact registry: digest"]
    REG --> CAT["Artifact/Release catalog"]
    IDP --> RELEASE["Release/promotion request"]
    RELEASE --> CD["Existing CD or GitOps reconciler"]
    CAT --> CD
    CD --> RUNTIME["Runtime staging/production"]
    CI --> EVENTS["Status events + API queries"]
    CD --> EVENTS
    EVENTS --> IDP
    IDP --> DEV
~~~

The IDP owns the experience and contracts; CI and CD **retain their execution authority**. This does not prohibit the platform from building new capabilities when genuine gaps exist, but you must explicitly identify **which capability is missing**, why a new one is justified, and how to avoid dual sources of truth.

## 3. Distinguishing Orchestration, Execution, and Observation

| Layer | Question | Typical owning component |
| --- | --- | --- |
| **Developer experience** | How can I request a build/deploy? | IDP portal, CLI, templates |
| **Intent/admission** | Is this caller allowed to request this? | IDP API, catalog, policy |
| **Workflow orchestration** | Which flow runs, in what order? | IDP or CI/CD workflow controller |
| **Execution** | Who runs commands/tests/builds/deploys? | CI runners, jobs, deployment/GitOps controller |
| **Artifact custody** | Which bytes were published; are they immutable? | Registry and artifact metadata |
| **Release authorization** | Which environments may use this digest? | Policy/approval/release service |
| **Desired runtime state** | What digest and config should the environment run? | GitOps repo or deployment API |
| **Observed runtime state** | Which revision is actually running and is it healthy? | CD controller, runtime, telemetry |
| **Support and audit** | Who handles failures; where is the audit trail? | Platform service ownership, CI/CD logs, audit |

Some organizations use a CI engine for both build and deploy; others use CI for builds and GitOps for CD. The IDP should not force an architectural overhaul merely because the portal wants unified status.

### 3.1. The IDP Is Not "A New CI with a Prettier UI"

The IDP provides a **developer-facing contract** such as "build this component at this commit using an approved profile," while the underlying engine runs tests and packaging on infrastructure operations already trusts. The IDP's value lies in eliminating repetitive decisions, surfacing entitlements/capabilities, and standardizing experience and support—not necessarily running <code>go test</code> or <code>docker build</code> inside a separate runner fleet.

### 3.2. Single Primary Authority Even When Multiple Places Hold Data

The IDP may store a projected copy of build statuses for display. However, the **CI platform** remains authoritative for jobs it executed. The CD controller is the authority confirming deployment reconciliation. The registry is the authority for artifact bytes and digests. **A catalog projection must never masquerade as the latest observation** if it has not been reconciled.

## 4. Auditing Existing Systems Before Designing Integration

Do not start with "Which CI tool does the IDP need?" before cataloging what the organization already runs.

### 4.1. Minimum Inventory Table

| Survey question | Information to capture | Why it matters |
| --- | --- | --- |
| Which CI/CD engines are in use? | Engine type, API, version, owner | Integration capabilities and support |
| Where do pipelines live? | Repositories, central templates, job definitions | Workflow source of truth |
| What triggers runs? | PR, push, tag, webhook, schedule, manual | Prevent duplicate triggers |
| How are humans/jobs identified? | SSO, CI service principals, workload identities | Prevent impersonation and overly broad credentials |
| How are runners operated? | Shared/dedicated, capacity, network, isolation | Avoid creating competing runners |
| Where are artifacts published? | Registries, package stores, naming, retention | Keep one store and one identifier |
| What are the tests and security gates? | Required suites, policy owners, exceptions | Do not weaken baselines via the IDP |
| Who has approval authority? | CODEOWNERS, release managers, environment admins | Avoid parallel approval systems |
| Where does deployment occur? | Direct CI jobs, CD controllers, GitOps repositories | Avoid dual writers to runtime |
| Who handles rollbacks? | Pipelines, GitOps reverts, release managers | Prevent mutually undoing changes |
| How is status queried? | APIs, webhooks, logs, history | Sync and reconciliation mechanisms |
| What are the quotas and costs? | Concurrent jobs, build minutes, infra usage | Assess capacity and fairness |
| What are the current pain points? | Long queues, misconfigurations, missing docs, buried logs | Target the right product goals |

### 4.2. Separating UX Issues from Execution Capability Gaps

If developers must log into three tools to find artifacts and deployments, yet CI/CD itself runs reliably, the problem may simply be **discovery, permissions, and status correlation**—no new runner fleet is needed. If the organization lacks reliable build profiles, add **reusable workflows** inside existing CI before considering a new engine.

A real gap might be the lack of secure build sandboxes, missing artifact verification, or an engine lacking support for a required workload. Adding a new backend can be justified then, provided there is still a **single contract through the IDP** and clear execution ownership.

## 5. Decision Rules: Avoiding "Two Systems Driving at Once"

Every critical operation needs a **single writer/authority** within its scope.

| Concern | Recommended authoritative source |
| --- | --- |
| Source commit being built | Repository/source provider |
| Pipeline execution and step status | CI engine that accepted the job |
| Raw test results | Verified test runner/CI job output |
| Artifact bytes and digest | Artifact registry |
| Release eligibility decision | Release policy/approval authority |
| Desired deployment version | GitOps repository or deployment API—pick one per environment |
| Observed deployment revision | CD controller/runtime |
| Service/component ownership | Authoritative service catalog + directory/workflow |
| Permission to request self-service actions | IDP API and organizational policy |

**Having one authoritative source does not mean only one UI can display the data.** The portal can still display builds, artifacts, releases, and deployments as projections labeled with their source and sync timestamp.

### 5.1. Two Writers Modifying the Same Environment Is Dangerous

Suppose a GitOps controller manages the <code>booking-api</code> Deployment. If the IDP calls the Kubernetes API directly to swap the image, GitOps detects drift and may revert the image back to the desired manifest. Developers see a deployment "succeed and then vanish."

Rules:

- If an environment is managed by **GitOps**, the IDP submits a change/commit/PR to the desired source and tracks reconciliation; it never writes directly to the runtime for the same field.
- If deployments are managed by a **CI pipeline**, the IDP invokes that workflow and reads its status; it never opens a parallel path updating production outside policy.
- If authority is genuinely migrating from one system to another, define a **cutover milestone, disable the old writer, and verify the new state**—do not simply enable a new Deploy button.

### 5.2. Builds Can Also Be Duplicated

A push may automatically trigger CI. If the portal listens to the push webhook and simultaneously dispatches another build run for the same commit, it may build twice, waste runners, and race on tags. Define **trigger ownership**: the portal may simply **observe CI-initiated builds**, or actively dispatch only for explicitly defined manual actions.

## 6. Common CI/CD Integration Patterns

| Pattern | Mechanism | Best suited when | Caveats |
| --- | --- | --- | --- |
| **Invoke native pipeline API** | IDP triggers existing job/workflow with controlled parameters | CI supports triggering and querying runs | Authz, idempotency, parameter injection |
| **Reusable pipeline template** | Repos invoke central versioned workflows/libraries | Many repos needing standardized golden paths | Versioning, customization, migrations |
| **Event/webhook federation** | CI emits status events; IDP maintains projection | CI already triggers natively on SCM events | Signatures, duplicates/out-of-order, missed events |
| **Polling/query adapter** | IDP reads state from CI APIs | Reliable webhooks are unavailable | Rate limits, freshness, pagination |
| **GitOps change request** | IDP updates desired manifests/PRs | Pull-based CD is already the authority | Commit/PR authz, merge protection, reconcile status |
| **Plugin/provider adapter** | Multiple engines mapped onto a shared contract | Organization runs multiple CI/CD backends | Do not fake parity for missing features |
| **Read-only deep link** | IDP shows pipelines and links out for investigation | Early low-risk integration phase | Less seamless UX, but does not break permissions |
| **Delegated approval** | IDP creates requests; approval stays in authoritative system | Existing release controls are mature | Single final decision, linked audit |

Multiple patterns can be combined: the IDP **calls** the CI API, **receives webhooks**, **polls when webhooks drop**, and sends deployment intents via **GitOps PRs**. The key is avoiding two executors for **the same action on the same resource**.

### 6.1. When Does the IDP Not Need to Call the CI API?

If builds automatically trigger on protected-branch commits, the portal can simply link <code>serviceRef</code> to the repository and fetch the latest run for that commit. That can be a sufficient initial integration without duplicating triggers.

### 6.2. When Is a Multi-Engine Adapter Needed?

If team A uses one CI engine and team B uses another, the IDP can expose the same <code>RequestBuild</code> operation while routing to the backend declared in the service catalog. **Capability negotiation** is required to know which backends support manual triggers, cancellation, test reports, provenance, or environment approvals. Never "fake" that engine B supports a capability only engine A has.

## 7. Defining a Delivery Product Contract Instead of Leaking Vendor YAML

An IDP contract should describe **intent and outcomes**, rather than mirroring an engine's internal API into public schemas.

### 7.1. Reference BuildIntent

~~~yaml
# Illustrative schema; not a CI vendor custom resource
apiVersion: idp.example/v1
kind: BuildIntent
metadata:
  name: booking-api-protected-build
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  buildProfileRef: build-profile:go-http-v3
  qualityProfileRef: quality-profile:release-verified
  artifact:
    type: oci-image
  releasePurpose: staging-candidate
~~~

Developers select a component, source revision, and supported profile; they are not forced to pick CI project IDs, runner IDs, cluster admin tokens, or raw vendor job YAML.

### 7.2. Adapter Layer Mapping Intent to Existing Workflows

~~~text
IDP BuildIntent:
  componentRef = booking-api
  sourceCommit = 2e7...
  buildProfile = go-http-v3

Catalog lookup:
  component -> trusted repository
  buildProfile -> approved workflow version
  environment -> policy & entitlement

CI provider adapter:
  native pipeline reference = registered project/workflow
  input commit = verified commit
  profile version = pinned trusted parameter
  correlation = IDP operation ID

CI execution:
  source checkout -> tests -> build -> evidence -> publish
~~~

Never accept an <code>arbitraryShellCommand</code> field from the portal and forward it into a CI executor holding production publish privileges. If advanced options are needed, publish explicit allowed inputs, types, and permissions.

### 7.3. Keeping the Product Engine-Agnostic

The contract may include:

- <code>BuildIntent</code>: build a component from a specific revision.
- <code>BuildRun</code>: identity, phase, timestamps, and evidence.
- <code>ArtifactRecord</code>: digest, source, builder, and refs.
- <code>ReleaseRequest</code>: eligibility/promotion decision.
- <code>DeploymentIntent</code>: environment, digest, rollout profile.
- <code>DeploymentStatus</code>: observed revision, readiness, and conditions.

The IDP does not have to store or control all of these objects directly. It can project them from authoritative systems and persist only necessary correlations/metadata.

## 8. The Service Catalog Is a Linking Layer, Not the Source of Truth for Everything

Key relationships:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ COMPONENT : contains
    COMPONENT ||--o{ REPOSITORY : sourced_from
    COMPONENT ||--o{ PIPELINE_BINDING : built_by
    PIPELINE_BINDING ||--o{ BUILD_RUN : triggers_or_observes
    BUILD_RUN ||--o{ ARTIFACT : produces
    ARTIFACT ||--o{ RELEASE_RECORD : promoted_by
    RELEASE_RECORD ||--o{ DEPLOYMENT : requested_for
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
~~~

### 8.1. Pipeline Binding and Ownership

An example catalog record:

~~~yaml
apiVersion: idp.example/v1
kind: PipelineBinding
metadata:
  id: pipeline-binding-booking-api
spec:
  componentRef: component:org-rental/booking-api
  repositoryRef: repository:org-rental/booking-api
  executionBackendRef: ci-backend:org-rental/enterprise-ci
  workflowRef: ci-workflow:org-rental/standard-go-service-v3
  triggerMode: native-scm-trigger
  ownerTeamRef: team:org-rental/team-rentals
  supportTeamRef: team:org-rental/team-platform-delivery
status:
  phase: Active
  lastVerifiedAt: "2026-12-01T08:00:00Z"
~~~

This is routing and ownership metadata, **not** a mechanism for the IDP to modify someone else's pipeline without authorization.

### 8.2. Separating "Component Owner" from "CI Operator"

Team rentals owns the source code, application tests, and release decisions within its scope. Team platform delivery maintains reusable workflows and adapters; the CI operations team runs runners, capacity, and credentials. When a build fails to compile, the portal routes to team rentals; when runners are unavailable, it routes to the platform CI operator. **A Build button does not erase each team's responsibilities.**

### 8.3. Reconciling Catalog ↔ CI Inventory

Pipelines may be renamed, moved across projects, or deleted outside the IDP. The adapter should detect invalid mappings and report <code>PipelineBindingDegraded</code> rather than throwing an opaque 404 when a developer clicks Build. Conversely, a pipeline might still run after a component is retired; policy must decide whether to halt triggers while preserving history and artifacts.

## 9. Self-Service APIs with Clear Boundaries

A build request should be admitted by the API per permissions, then **delegated for execution** to existing CI.

~~~http
POST /api/v1/build-requests HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: booking-api-2e7-profile-v3

{
  "componentRef": "component:org-rental/booking-api",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "buildProfileRef": "build-profile:go-http-v3"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-build-381

{
  "operationId": "op-build-381",
  "phase": "Dispatching",
  "componentRef": "component:org-rental/booking-api",
  "links": {
    "operation": "/api/v1/operations/op-build-381"
  }
}
~~~

**202 Accepted** only confirms the IDP accepted the request; CI may not have created a run yet while the adapter is still dispatching.

### 9.1. Minimum Idempotency Boundary

1. The client sends an idempotency key for an intent.
2. The IDP stores the operation alongside a request fingerprint after validation.
3. The IDP invokes the native CI API with a correlation token if supported by the provider.
4. When CI returns a run ID, the IDP links <code>operationId</code> ↔ <code>nativeRunId</code>.
5. On HTTP timeout, the IDP **queries for the run by correlation/source** or records <code>DispatchUnknown</code> before retrying.
6. Retrying the same key/payload returns the existing operation; reusing the key with a different payload returns a conflict.

Not every CI provider supports idempotent dispatch. When lacking, the adapter must implement deduplication/reconciliation and document limitations; **never promise exactly-once execution** based solely on an HTTP header.

### 9.2. Identifiers That Must Not Be Conflated

| Identifier | Meaning |
| --- | --- |
| <code>requestId</code> | A single HTTP/API attempt for tracing |
| <code>operationId</code> | A single IDP self-service request |
| <code>nativeRunId</code> | An execution job/workflow inside the CI engine |
| <code>buildRunId</code> | The platform's logical build record linked to the native run |
| <code>artifactId</code> | Catalog object for a build output |
| <code>artifactDigest</code> | Content identifier of the artifact in the registry |
| <code>deploymentId</code> | A deployment/rollout inside the CD controller |
| <code>environmentRef</code> | Logical environment, not identical to a namespace/cluster |

One IDP operation may trigger a multi-job native pipeline, or one pipeline may undergo a retry. Document cardinality and mappings clearly to support debugging.

## 10. Unified Status Without Distorting Native States

A portal needs consistent language for developers. Yet CI engines may use statuses like scheduled, pending, running, failed, or canceled; CD engines may use progressing, suspended, healthy, or degraded. **Mapping must preserve critical semantics**, rather than collapsing everything into <code>success: boolean</code>.

### 10.1. Reference Operation Phases

| IDP phase | Meaning | Data to retain |
| --- | --- | --- |
| **Accepted** | Request validated and persisted | Operation ID, requested target |
| **Dispatching** | Forwarding request to CI/CD | Adapter status, correlation ID |
| **Queued** | Backend acknowledged, awaiting runner | Native run ID, queue time |
| **Running** | Pipeline currently executing | Current stage, native link |
| **Verifying** | Aggregating tests/artifacts/evidence | Conditions and target digest |
| **Succeeded** | Completed per operation criteria | Result/evidence refs |
| **Failed** | Terminal failure | Stage, reason, diagnostic |
| **Cancelled** | Cancellation confirmed | Who/when, native outcome |
| **Blocked** | Cannot proceed due to policy/approval/capability | Next actions; terminal or waiting per contract |
| **Unknown** | Backend state could not be verified | Last observed, retry/reconcile |

<code>Blocked</code> may be designed as terminal or non-terminal; define this clearly so CLIs do not wait forever. A Succeeded CI run does not mean production Ready; builds, releases, and deployments have **separate lifecycles**.

### 10.2. Example Response Retaining Native State

~~~json
{
  "operationId": "op-build-381",
  "phase": "Running",
  "source": {
    "providerRef": "ci-backend:org-rental/enterprise-ci",
    "nativeRunId": "run-8742",
    "nativePhase": "running",
    "nativeUrlRef": "ci-run-link:run-8742"
  },
  "progress": {
    "stage": "integration-tests",
    "stageStatus": "Running"
  },
  "observedAt": "2026-12-01T08:10:00Z",
  "desiredComponentRef": "component:org-rental/booking-api",
  "artifactRef": null,
  "error": null
}
~~~

Direct native URLs can be displayed when they belong to trusted domains and the user has permission, but never accept arbitrary URLs from webhooks for automatic redirection.

### 10.3. Avoiding False Greens

- A passing CI build **does not prove** release policy passed.
- A successful image publish **does not prove** deployment succeeded.
- A passing CD reconciliation **does not prove** the application meets business SLOs.
- A currently <code>Ready</code> runtime **does not prove** the observed revision matches a newly desired revision if GitOps has not converged.

Each stage requires explicit conditions and source/timestamps; never auto-translate <code>CI job succeeded</code> into <code>Production ready</code>.

## 11. Safely Ingesting Events from Existing Systems

Webhooks help update the portal near real-time, but **they cannot be trusted as the sole authoritative source**.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API
    participant CI as Existing CI
    participant HOOK as Webhook adapter
    participant STORE as Operation store
    Dev->>IDP: Request build + idempotency key
    IDP->>STORE: Save operation
    IDP->>CI: Dispatch native workflow
    CI-->>IDP: Native run ID
    IDP->>STORE: Link nativeRunId
    CI-->>HOOK: Job started event
    HOOK->>STORE: Validate + update state
    CI-->>HOOK: Job completed event
    HOOK->>STORE: Record result + evidence refs
    Dev->>IDP: GET operation
    IDP-->>Dev: State + provenance + diagnostics
~~~

### 11.1. Securing Webhooks

1. Authenticate senders via signature/mTLS or provider-supported verification.
2. Check timestamps/replay protection within protocol capabilities.
3. Never trust event-claimed <code>tenant</code> or <code>componentRef</code> fields without cross-checking internal mappings.
4. Implement idempotent event handling via event IDs or appropriate keys.
5. Allowlist permitted event types, projects, and workflows.
6. Never let events carry arbitrary execution commands or SSRF-prone URLs.
7. Protect sensitive payloads, logs, and audits by permissions.
8. Enforce rate and payload size limits; queue safely.

### 11.2. Duplicate, Out-of-Order, and Missed Events

A <code>completed</code> event may arrive before <code>started</code> due to network delays or retries. Never transition <code>Succeeded</code> backward to <code>Running</code> just because a delayed started event arrives.

You need:

- Monotonic terminal states for a native run, or equivalent state transition guards.
- Timestamp/sequence comparison from an **authoritative source** if provided.
- Periodic reconciliation against the CI API rather than relying 100% on webhooks.
- Recording <code>lastObservedAt</code> and marking <code>Unknown/Stale</code> when the source is unreachable.
- Accepting at-least-once delivery with duplicate protection.

### 11.3. When Events Lack Sufficient Detail

A "workflow completed" webhook may contain only a summary outcome. The adapter should query the CI API for step statuses and test evidence/artifact refs, then verify the registry digest. Do not infer release eligibility from a summary status alone.

## 12. IDP Adapters Must Be Thin Yet Accountable

A **thin adapter** does not mean proxying every vendor API. It implements a narrow, meaningful contract for the IDP and handles mapping identities, inputs, and outputs.

### 12.1. Conceptual Interface

~~~typescript
// Vendor-neutral pseudocode; not production code
type BuildIntent = {
  componentRef: string;
  sourceCommit: string;
  buildProfileRef: string;
  operationId: string;
};

type NativeExecution = {
  providerRef: string;
  nativeRunId: string;
  nativeUrlRef?: string;
};

type ObservedRun = {
  nativeRunId: string;
  phase: "Queued" | "Running" | "Succeeded" | "Failed" | "Cancelled" | "Unknown";
  observedAt: string;
  resultRefs: string[];
  reasonCode?: string;
};

interface CiExecutionAdapter {
  discoverCapabilities(componentRef: string): Promise<string[]>;
  dispatchBuild(intent: BuildIntent): Promise<NativeExecution>;
  observeRun(run: NativeExecution): Promise<ObservedRun>;
  requestCancellation(run: NativeExecution): Promise<void>;
}
~~~

This interface is illustrative. A backend might **not support** cancellation, report retrieval, or manual triggers. In that case, the capability API must advertise this clearly, and the IDP must reject unsupported actions instead of reporting fake success.

### 12.2. Orchestration Pseudocode with Reconciliation

~~~typescript
async function requestBuild(intent: BuildIntent): Promise<string> {
  const request = await admission.validateBuildIntent(intent);
  const operation = await operations.createOrReuse(
    request.idempotencyScope,
    request.fingerprint
  );

  if (operation.nativeRunId) return operation.id;

  const binding = await catalog.resolvePipelineBinding(request.componentRef);
  const adapter = adapters.forProvider(binding.executionBackendRef);

  const prior = await adapter.findRunByCorrelation?.(operation.id);
  if (prior) {
    await operations.attachNativeRun(operation.id, prior);
    return operation.id;
  }

  // Only dispatch when no prior run exists; still must handle timeout/unknown
  const dispatched = await adapter.dispatchBuild({
    ...request,
    operationId: operation.id
  });
  await operations.attachNativeRun(operation.id, dispatched);
  return operation.id;
}
~~~

**Warning:** the code above does not completely handle races, timeouts, or providers lacking correlation lookup. Production requires transactions/outbox patterns, locking, retry policies, and handling **dispatch succeeded but persisting nativeRunId failed**. Unknown outcomes must be marked <code>DispatchUnknown</code> or reconciled rather than blindly re-dispatching.

### 12.3. Avoid Over-Broad Abstractions

If the IDP API exposes 150 fields covering every feature of 5 CI engines, developers still have to understand vendor internals. Start with **useful shared capabilities**: building from commits, testing, publishing immutable artifacts, release eligibility, and deployment status. Specialized capabilities can use well-defined extensions/capabilities rather than an arbitrary raw YAML field.

## 13. Identity, Authorization, and Credentials

The IDP is **a privileged gateway**: callers can trigger CI code execution, pull dependencies, publish artifacts, and potentially deploy. Integration therefore requires strict trust boundaries.

### 13.1. Three Distinct Identities

| Identity | Purpose | Checks required |
| --- | --- | --- |
| **Human/automation caller** | Who requests an action via the IDP | SSO/service identity, team, and component permissions |
| **IDP-to-CI integration identity** | Who calls CI APIs to dispatch/query | Least-privilege scope, specific project/workflow, audit |
| **CI job workload identity** | Job reading source, publishing images, or signing artifacts | Permissions scoped by stage and trust level |

Do not run all jobs under the IDP's integration token. The pipeline-invoking token should only hold **trigger and observation permissions within permitted scopes**, never default registry admin or production deploy privileges.

### 13.2. Identity Propagation and Audit

An audit record should capture:

~~~json
{
  "operationId": "op-build-381",
  "requestedBy": "principal:org-rental/developer-17",
  "onBehalfOfTeam": "team:org-rental/team-rentals",
  "componentRef": "component:org-rental/booking-api",
  "action": "Build",
  "policyDecision": "Allowed",
  "delegatedTo": "ci-backend:org-rental/enterprise-ci",
  "nativeRunId": "run-8742",
  "requestedAt": "2026-12-01T08:00:00Z"
}
~~~

A CI run triggered by an IDP service account must still trace back to the **original caller** for investigation. Do not spoof user tokens or bypass provider audits merely to "show the user's name"; use authenticated correlation and delegated context.

### 13.3. Untrusted PRs and Protected-Branch Builds

- Untrusted PRs must not access production secrets, signing keys, or publish rights to trusted release registries.
- Pipelines must separate trust levels between verification and trusted release.
- Never allow callers to swap <code>workflowRef</code> to an arbitrary higher-privilege workflow.
- Native approvals and branch protections must remain enforced.
- Short-lived workload credentials can be used where infrastructure supports them; validate issuer, audience, and scope.
- Isolate caches/artifact uploads so untrusted jobs cannot poison trusted builds.

### 13.4. Do Not Turn the CI Proxy Into a "Confused Deputy"

If the IDP accepts a <code>projectId</code> or <code>pipelineUrl</code> from a user and invokes CI with a powerful token, users can coerce the IDP into acting outside their permissions. Project/workflow mappings must come from **verified catalog bindings**, checked against caller component/tenant/action rights. Any override requires policy and audit.

## 14. Preserving Existing Native Security and Quality Gates

An organization may already use protected branches, required checks, code owner reviews, environment approvals, and runner isolation. The IDP must not circumvent them by triggering an alternate flow lacking those gates.

### 14.1. Guardrail Integration Rules

1. Identify where gates are currently **enforced**: source provider, CI, registry, CD, environment.
2. If the IDP adds pre-checks, treat them as **early guidance**, not replacements for backend enforcement.
3. When invoking native workflows, preserve protected sources, approved templates, and runner permissions.
4. During promotion, validate evidence/artifact digests against release policy.
5. If approval is required, ensure **one authoritative decision** rather than two unsynchronized approval lists.
6. If policy changes between IDP Accepted and CI dispatch/deploy, re-evaluate at high-risk steps.
7. Record audits/correlations to explain why a gate blocked an action.

### 14.2. One Policy May Need Multiple Enforcement Points

For example, "only artifacts from protected branches, trusted builders, and valid signatures may enter production" may require:

- Source/CI: verify protected branch and trusted build identity.
- Registry: store immutable artifacts by digest.
- Release service: check provenance, SBOM, and policy.
- CD/admission: verify artifact digest/attestations at deployment time.

The IDP surfaces rules and next actions, but must not **replace** all of them with a self-asserted <code>securityPassed</code> checkbox.

### 14.3. Native Approvals or IDP Approvals?

If existing CI/CD already has a trusted **release approval authority**, the IDP can create approval requests or deep-link to it and observe the outcome. If the IDP is intended to become the new approval authority, **formally migrate authority**, avoiding situations where one system approves while another denies or both allow bypasses.

## 15. Flowing Artifacts, Test Evidence, and Provenance Through Adapters

A CI pipeline may generate container images, test reports, SBOMs, and provenance. The IDP must link them to the **exact source/build/artifact** rather than re-running the pipeline just to "own the data."

### 15.1. ArtifactRecord

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-381
spec:
  componentRef: component:org-rental/booking-api
  sourceCommit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  buildRunRef: build-run:org-rental/build-381
  profileRef: build-profile:go-http-v3
  artifact:
    registryRef: registry:org-rental/internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/build-381
    sbomRef: sbom:org-rental/build-381
    provenanceRef: provenance:org-rental/build-381
    signatureRef: signature:org-rental/build-381
status:
  phase: Published
  verifiedAt: "2026-12-01T08:30:00Z"
~~~

For image artifacts, the digest points to content, but **the digest alone does not prove** a trusted builder or passing tests. The platform must verify the registry object, provenance, signing identity, and policy within the declared scope.

### 15.2. Build Once, Promote Same Artifact

~~~mermaid
flowchart LR
    COMMIT["Source commit"] --> CI["Existing CI: build/test/package"]
    CI --> IMAGE["Immutable artifact digest D"]
    IMAGE --> STAGE["Staging: deploy D"]
    STAGE --> CHECK["Staging verification"]
    CHECK --> RELEASE["Release gate: allow D"]
    RELEASE --> PROD["Production: deploy D"]
~~~

The IDP should not ask CI to rebuild an image when moving staging → production if the product contract is **build once, deploy many**. Environment-specific runtime configs, secrets, and bindings attach at deployment time rather than baking production credentials into artifacts.

### 15.3. Never Assume Every Engine Supplies Identical Evidence

One backend may emit JUnit test reports while another only writes logs; one workflow may emit provenance while another does not yet. Adapters must declare **capabilities and evidence quality**. If production policy requires provenance that a backend cannot provide, block promotion or follow an approved workflow upgrade path—never set <code>ProvenanceVerified=True</code> just because a pipeline is green.

## 16. Integrating Existing CD and GitOps

Once an artifact exists, the system must determine **who makes the environment run that digest**.

### 16.1. CI-Driven Deployment Pattern

A CI workflow receives the release request, validates gates, and invokes the existing deployment subsystem. The IDP simply triggers/observes that workflow. In this case, do not add an IDP deployment agent with write access to the same resources.

### 16.2. Pull-Based GitOps Pattern

If desired deployment state lives in Git and a CD controller reconciles from the repository:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP Release API
    participant REG as Artifact Registry
    participant GIT as GitOps Repository
    participant CD as CD Reconciler
    participant RUN as Runtime
    Dev->>IDP: Promote artifact digest D to staging
    IDP->>REG: Verify D + evidence
    IDP->>GIT: Create change/PR for desired digest D
    GIT-->>IDP: Change ID / approval status
    GIT->>CD: Desired revision after merge
    CD->>RUN: Reconcile image D
    RUN-->>CD: Observed digest + health
    CD-->>IDP: Deployment status/event
    IDP-->>Dev: Result + observed revision
~~~

Here the **GitOps repository** is the desired source of truth, and the CD controller is the authority for applied state. The IDP can automatically open PRs or updates within permissions, but **must never bypass branch protection** or write directly to Kubernetes for speed.

### 16.3. Environment Identifiers Should Not Expose Raw Clusters

Developers choose <code>environment:org-rental/staging</code>; the IDP resolves the approved deployment target. Do not require developers to supply cluster names, namespaces, service accounts, or kubeconfigs. Underlying mappings can evolve during platform upgrades while the environment contract remains stable.

### 16.4. A Release May Wait on Two Outcomes

1. **Admission/approval:** the artifact is allowed to deploy to the environment.
2. **Observed rollout:** the target runs the digest and satisfies the readiness contract.

Do not merge them. <code>ReleaseEligible</code> does not mean <code>DeploymentReady</code>.

## 17. DeploymentIntent Contract for a Unified Journey

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentIntent
metadata:
  name: booking-api-staging
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/staging
  artifact:
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    registryRef: registry:org-rental/internal
  rolloutProfileRef: rollout-profile:standard-http
  configurationRef: config:org-rental/booking-staging
  requestedByTeamRef: team:org-rental/team-rentals
~~~

This is **intent**. Depending on the product, the IDP may:

- Submit a request to an existing deployment workflow.
- Create a change in a GitOps repository.
- Call a scoped CD API.
- Provide only a deep link to the existing flow during early phases.

Never allow callers to submit <code>observed.phase=Ready</code> in a request.

### 17.1. States to Keep Separate

| Object | Typical states |
| --- | --- |
| Deployment request | Accepted, WaitingForApproval, Dispatched, Failed |
| GitOps change | Open, Approved, Merged, Rejected |
| CD synchronization | Progressing, Synced, OutOfSync, Unknown |
| Runtime rollout | Ready, Degraded, Failed, Unknown |
| Service lifecycle | Active, Deprecated, Retired |

If a GitOps change is merged but CD fails to pull the image, the change request was not a syntax failure; **the deployment has not converged** due to a runtime/admission problem. The portal must link to the right diagnostics.

### 17.2. Rollback Through the Authoritative System

With GitOps, rollback typically means updating the desired revision back to a known, policy-compliant artifact and letting CD reconcile. With CI-driven deployment, invoke the native rollback/deployment workflow. Avoid running direct Kubernetes patches from the IDP while GitOps still manages that field.

Rolling back an image does not roll back data or database schemas; migrations require separate compatibility planning.

## 18. Managing Desired, Effective, and Observed State

Multi-system CI/CD integrations inevitably experience latency. To prevent false greens, the IDP can track:

- **Requested/desired:** which commit the caller wants built or which digest deployed.
- **Effective:** policy-approved target, resolved workflow/profile, and environment mapping.
- **Observed:** CI run ID/status, artifact digest, GitOps revision, and runtime state confirmed by authoritative systems.

### 18.1. An Unconverged State

~~~yaml
metadata:
  id: deployment-booking-staging-391
  generation: 3
spec:
  environmentRef: environment:org-rental/staging
  artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
effective:
  resolvedGeneration: 3
  executionMode: gitops
  desiredRevisionRef: git-revision:deployment-config-391
status:
  phase: Progressing
  observedGeneration: 2
  observedArtifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: ReconciliationPending
    - type: ExistingWorkloadServing
      status: "True"
      reason: PreviousRevisionHealthy
~~~

Here the previous workload is serving cleanly, but **target deployment generation 3 has not yet been applied**. The portal should display "Updating; currently serving previous revision" rather than "New version deployed."

### 18.2. Stale Observations

CD webhooks may drop or backend APIs may become unavailable. If the portal keeps displaying yesterday's green badge, users can be misled. Return <code>lastObservedAt</code>, source, and an <code>Unknown/Stale</code> condition per appropriate thresholds. An authoritative source can temporarily become unreachable; never guess certainty.

## 19. Approvals, Change Management, and Release Permissions

An authorization model should separate **request rights**, **execution rights**, and **approval rights**.

| Action | Service developer | IDP API | CI/CD/Release authority |
| --- | --- | --- | --- |
| View authorized build logs | Yes | Link/authorize | Holds authoritative logs |
| Request valid build | Yes | Verify permissions, dispatch | Runs workflow |
| Edit pipeline execution policy | Not by default | Not via user request | Platform/CI owner |
| Publish production artifact | Per policy | Validate/orchestrate | Trusted CI job/registry |
| Request production promotion | Per role | Validate artifact and create request | Authorized approval/gate |
| Approve production change | Only when authorized | Trace decision | Policy-defined authority |
| Patch production workload | Not by default | No if GitOps-managed | CD controller |
| Edit shared runner secrets | No | No | CI/platform operator |

### 19.1. Avoiding "Two Approvals That Both Look Valid"

If native CD requires an environment approval and the IDP adds its own separate approval, the portal might show approved while the native pipeline remains blocked—or vice versa, a native UI approval might bypass IDP policies. Choose one model:

- **Native authority:** the IDP creates requests and surfaces native approvals and statuses.
- **Delegated authority:** the IDP serves as the primary decision point, passing authenticated results to CD without bypassing required independent guardrails.
- **Layered approvals with distinct purposes:** e.g., security exception versus business change approval, clearly displaying both.

Never show a single "Approved" button implying all policies are satisfied when only one approval has been recorded.

## 20. Operating the Integration: Retry, Cancellation, and Recovery

Integrating two control planes introduces more failure modes than a single standalone pipeline:

| Failure | Possible cause | Safe action |
| --- | --- | --- |
| IDP cannot dispatch | Authz, mapping, provider outage | Check policy/adapter, bounded retry |
| Dispatch timeout | CI may already have created a run | Reconcile native run before re-sending |
| CI runner queued too long | Runner capacity/priority | Monitor queue, quotas, and support route |
| CI run failed | Tests, dependencies, build tool | Display stage and logs; do not blame the IDP |
| Missed webhook | Network/event delivery drop | Poll/query native run by correlation |
| Delayed webhook | Reordering/duplicates | State transition guard, idempotent handling |
| CI job passed, digest absent in registry | Publish/evidence failure | Do not conclude artifact Published |
| Artifact has digest, fails policy | Signature/provenance/approval | Block release, show remediation |
| GitOps PR merged, CD not synced | Reconcile lag/infra failure | Monitor desired/observed |
| CD reports Synced, runtime Degraded | Health or dependency issue | Runtime incident/rollback |
| IDP and CI statuses diverge | Stale projection/adapter mapping | Display source/time and reconcile |
| Cannot cancel native job | Backend lacks cancel or already terminal | Do not fake Cancelled |
| Existing pipeline renamed | Stale catalog binding | Detect mapping drift, migrate workflow safely |

### 20.1. What Does Retry Mean?

Not all retries are alike:

- **Retry API read:** generally low-risk, use backoff.
- **Retry CI dispatch:** duplicate risk, requires correlation/idempotency.
- **Retry failed test:** useful to check flakiness, but never erase the original failure.
- **Retry artifact publish:** verify digest and registry state first.
- **Retry deployment:** can alter runtime; check desired revision and rollout state.
- **Retry destructive action:** risks data loss; requires specialized policy and idempotency.

If a backend lacks a capability, the adapter must surface that limitation. Never collapse everything into a generic **Retry** button.

### 20.2. Cancellation Does Not Equal Rollback

Canceling a running CI job stops the build, though an artifact might already have been published prior to cancellation; canceling an active deployment operation does not automatically restore the runtime to the previous revision. Cancellation must be confirmed by the backend and its side effects inspected—never treat a successful <code>requestCancellation</code> call as undoing all effects.

### 20.3. Authority Failover During Extended Backend Outages

If the existing CI system goes down, immediately spinning up a backup IDP runner with weaker policies can increase supply chain risks. Disaster recovery must define the **new writer, permissions, artifacts, policy equivalence, and cutover window**, tested beforehand. Failover is never an excuse to drop guardrails.

## 21. Operations and Ownership Boundaries

| Party | Core responsibilities |
| --- | --- |
| **Service owner** | Source, tests, build intents, application behavior, and authorized release decisions |
| **IDP product owner** | UX/API contracts, catalog integration, golden paths, and support |
| **CI operator** | Runners, workflow engine, capacity, credentials, and native incidents |
| **Reusable workflow owner** | Build/test profiles, template versions, and compatibility |
| **Artifact registry operator** | Availability, immutability, retention, mirrors, and access |
| **Security/release policy owner** | Provenance, signing trust, vulnerability/approval policies |
| **CD/GitOps operator** | Deployment controller, desired-state sync, runtime rollouts |
| **Environment owner/on-call** | Runtime incidents, SLOs, and response coordination |

An incident like "BuildRun Unknown" could stem from IDP webhooks, the CI API, or a provider outage. Runbooks should correlate <code>operationId</code> with <code>nativeRunId</code>, CI URL, event history, and lastObservedAt. Never force developers to ask three teams just to learn whether a job is running.

### 21.1. Surfacing Permission-Scoped Diagnostic Links

The portal can provide a Delivery Journey page:

~~~text
Component: booking-api
Source commit: 2e7...
Build (CI): run-8742 / Succeeded
Test report: test-report-381 / Passed
Artifact: digest D / Published
Release: Eligible for staging / production pending approval
Deployment staging: revision 391 / Ready
Deployment production: revision 387 / Ready (older digest)
~~~

This page aggregates status while still linking to **native CI logs**, artifact registry, and CD runtime when the viewer is authorized. Avoid proxying all raw secrets/logs into the catalog.

## 22. Phased Migration Path from Existing CI/CD to Golden Path

No "big bang migration" is needed. An integration program can roll out in phases.

### 22.1. Phase 0 — Inventory and Ownership

- Pick 2–3 representative services covering at least one staging and one production flow.
- Document CI/CD engines, workflows, triggers, runners, artifact registries, approvals, and CD authorities.
- Confirm owners for every action and state source.
- Check API/webhook permissions and backend limits.
- Catalog shadow pipelines or out-of-policy direct deploy paths.

**Output:** an architecture/ownership map and a list of conflicts to resolve before enabling portal triggers.

### 22.2. Phase 1 — Read-Only Federation

The portal displays pipelines, recent runs, artifact digests, deployment statuses, and support links from existing systems without adding new write paths.

Benefit: developers discover info in the catalog while the platform learns identity/status mapping and spots data gaps without impacting execution.

### 22.3. Phase 2 — Reusable Workflows Inside Existing CI

Extract common build/test/publish logic into versioned templates/libraries in the existing engine. New services call standard workflows; legacy services get a migration path. Establish test/evidence contracts, artifact immutability, and trust policies.

**Do not** build a second CI pipeline inside the IDP without a concrete justification.

### 22.4. Phase 3 — Controlled IDP Self-Service Triggers

Enable <code>RequestBuild</code> or <code>Promote</code> for a pilot group with idempotency, correlation, authz, native status, and policies. Avoid enabling both native SCM triggers and IDP triggers for the exact same event unless they represent two distinctly defined operations.

### 22.5. Phase 4 — Release and Deployment Integration

If existing CD uses GitOps, submit PRs/changes to the desired repo and track rollouts. If CI-driven, invoke the protected native release workflow. Maintain only one primary write path per environment/resource.

### 22.6. Phase 5 — Scale, Measure, and Decommission Legacy Paths

- Track onboarded services and adoption.
- Retire duplicate scripts/triggers per change plan.
- Preserve build/artifact/deploy history for audits and rollbacks.
- Measure lead times, failures, context switches, and support tickets.
- Validate runbooks, quotas, native approvals, and SLOs.
- Do not delete legacy systems while critical services remain unmigrated.

### 22.7. Cutover Criteria

A service/environment is considered migrated to the golden path only when:

1. Owner and execution backend are identified.
2. Triggers and write authority are not duplicated.
3. CI tests/security gates remain enforced.
4. Artifact digests/evidence are traceable.
5. Deployments observe actual targets.
6. Rollback/incident routes exist.
7. Users have clear support routes when integrations fail.

## 23. Deciding Whether to Integrate or Build New

Building new is not always wrong. An existing system may be unsupported, fundamentally insecure, lack multi-tenant isolation, or be incapable of exposing required APIs/statuses.

### 23.1. Decision Framework

| Criterion | Integrate existing system | Build new backend |
| --- | --- | --- |
| Current execution quality | Stable, with owners and SLOs | Fails essential requirements |
| CI/CD policies and audits | Can be preserved | Must be redesigned and re-verified |
| Migration cost | Mostly adapters/UX | Training, migrating pipelines, secrets, operations |
| Golden path extensibility | Reusable workflows suffice | Needed capabilities unsupported by engine |
| Lock-in risk | Adapters hide backend details | Custom build creates internal lock-in |
| 24/7 operations | Existing CI/CD on-call in place | Must establish new operations |
| Supply-chain controls | Can upgrade/preserve baselines | Must re-implement completely |
| Rollback path | Keeps familiar execution path | Cutover carries large blast radius |
| Developer experience | Needs unified discovery/UX | May require widespread tooling changes |

Do not choose "build new" merely so the IDP can put all buttons under its own logo. Decide based on **internal product capabilities**, safety, and total cost of ownership.

### 23.2. When Multiple Valid CI Engines Coexist

An organization may retain multiple backends across languages, environments, or history. The IDP publishes **build profiles and capabilities**, routing via component bindings. The goal is not necessarily unifying every runner onto one engine, but delivering **a consistent experience and contract**, with uniform audits and policies wherever enforceable.

## 24. Integration Testing: API, Adapters, CI, and CD

To verify a connector is genuinely safe, test **happy paths, failures, races, and unauthorized calls**.

| Scenario | Expected outcome |
| --- | --- |
| Authorized team user calls RequestBuild | Dispatched to registered native pipeline |
| Other team's user knows component ID | Denied trigger and unauthorized log reads |
| User submits arbitrary native workflow ID | Server rejects; never executes via integration token |
| Push already triggered CI, IDP observes | No duplicate build created |
| Retry with same idempotency key and payload | Returns same operation or result per contract |
| Retry with same key, different commit | Conflict, no new dispatch |
| Timeout immediately after dispatch | Reconciles native run before re-invoking |
| Webhook completed arrives before running | Does not revert terminal state to running |
| Webhook dropped | Polling/reconciliation recovers state |
| Spoofed/invalid-signature event | Rejected, audited, status untouched |
| CI run passes, digest absent from registry | Artifact not Published/Verified |
| Test report belongs to another commit | Rejected as release evidence |
| Build from untrusted PR | Denied publish/sign for protected release |
| Production approval missing | Release/Deployment request waits or Blocked |
| GitOps manages resource, IDP attempts direct patch | Blocked from creating competing writer |
| GitOps PR merged, runtime unconverged | Deployment Progressing/Unknown, not Ready |
| CI/CD API unavailable | Shows Unknown/Stale with source and timestamp |
| Native backend lacks cancel support | API does not fake Cancelled |
| Artifact digest mismatches attestation | Promotion blocked, integrity error reported |
| Image rollback faces incompatible DB migration | Blocked/requires change plan instead of auto-rollback |

### 24.1. Adapter Contract Tests

Every adapter requires a minimum test suite:

- Dispatch with valid inputs and authorization.
- Reject unsupported capabilities/invalid profiles.
- Accurate nativeRunId/correlation mapping.
- Status mapping across queued/running/succeeded/failed/cancelled/unknown.
- Terminal states protected against delayed events.
- Query/reconcile when webhooks drop.
- No leakage of secrets or untrusted native URLs.
- Idempotency within real provider boundaries.
- Observed statuses bound to exact build/source revisions.
- Error codes include ownership and next actions.

If an adapter does not yet support a check, **explicitly declare the capability gap** rather than claiming full conformance.

### 24.2. End-to-End Journey Test

From catalog component → protected commit → CI build/test → immutable artifact digest → release gate → GitOps desired revision → CD rollout → observed runtime readiness. Verify IDs/correlations and audits at every step, along with the chosen rollback path.

## 25. Measuring Integration Value Instead of Counting New Buttons

An IDP can have a polished UI yet fail developers if it merely hides cryptic failures behind a spinner.

| Metric | Reference definition | Used to improve |
| --- | --- | --- |
| **Time to first useful feedback** | Commit/PR to first actionable error/test | Developer wait time |
| **Time to verified artifact** | Build request to valid digest/evidence | CI/profile/registry performance |
| **Queue wait time** | Wait time for native runners | Capacity and scheduling |
| **Release/promotion lead time** | Eligible artifact to production approval | Gate UX and process |
| **Time to deployment Ready** | Deployment intent to observed revision Ready | CD/rollout performance |
| **Portal journey completion rate** | % of journeys completed without abandonment | UX friction |
| **Cross-tool context switches** | How often developers leave portal to check state | True integration depth |
| **Duplicate execution rate** | Duplicate builds/deploys from triggers/adapters | Idempotency/trigger ownership |
| **Status freshness / mismatch rate** | % of projections stale or diverging from backend | Adapter reliability |
| **Policy bypass incidents** | Release paths missing required gates | Security enforcement |
| **Self-service recovery rate** | % of errors developers resolve using guidance | Diagnostic quality |
| **Support escalations per 100 operations** | Tickets requiring platform intervention | Product support burden |
| **Cost per verified artifact** | Runner/registry cost per valid artifact | Capacity and cache policy |
| **Developer satisfaction** | Post-build/release feedback | Product value |

Segment by backend/profile/environment, since a small build cannot be compared directly to an integration-heavy monorepo or an approval-gated production release. **Green build counts alone are insufficient**: they can be gamed by dropping tests; pair with false-green incidents and evidence coverage.

### 25.1. Metrics Must Map to Owners

High queue waits belong to CI operators for capacity; high adapter mismatch rates belong to the IDP integration team; high code test failure rates belong to service owners. An unsegmented dashboard risks blaming the platform team for every compilation failure.

## 26. Common Mistakes When Integrating CI/CD Into an IDP

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Building new IDP runners just to add a Build button | Operating two executors, diverging policies | Invoke native CI/reusable workflows |
| Portal implements test logic differing from CI | Divergent pipeline outcomes | Single quality contract and native execution |
| Two systems deploy to production | GitOps/CI overwrite each other | Pick single writer per resource |
| Re-triggering jobs on pushes CI already triggers | Duplicate builds, waste | Define trigger owner and observe mode |
| Letting users enter native job URLs for IDP to run | Confused deputy, privilege escalation | Catalog bindings and strict inputs |
| Using a shared admin integration token | Large blast radius, poor audit | Scoped short-lived identities |
| Mapping CI success to Production Ready | False greens, policy-noncompliant releases | Separate build/release/deploy states |
| Syncing status via webhooks alone | Dropped events leave stale state | Polling/query reconciliation |
| Ignoring duplicate/delayed events | Corrupted operation phases | Idempotent handlers and transition guards |
| Retrying dispatch on timeout without reconciling | Spawns duplicate runs | Correlation lookup and Unknown state |
| Treating artifact tags as identities | Deploying wrong bytes | Digests + registry verification |
| Rebuilding to promote to production | Production image differs from staging | Build once, promote same digest |
| Duplicating approvals in portal and CD | Conflicting approval states | Clear delegated authority |
| Adapter faking missing features with dummy status | Misleads developers | Capability negotiation + explicit errors |
| Omitting native log links | Harder debugging than before | Scoped deep links, correlation IDs |
| Migrating all services in one day | High blast radius | Read-only → pilot → expand/cutover |
| Deleting legacy pipelines before verification | Loses release/rollback paths | Cutover checklist and retention |
| Not tracking context switches | Pretty portal still tedious to use | End-to-end journey tracking |

## 27. Practice Exercise: Integrating Existing CI/CD for booking-api

**Context:** service <code>booking</code>, component <code>booking-api</code> owned by <code>team-rentals</code>. Existing CI triggers automatically on merges to protected branches: lint → unit/integration tests → build OCI image → internal publish. Existing CD uses a GitOps repository for staging/production. Production requires approval, and artifacts must have valid provenance and signatures. A new developer portal wants a unified screen to view results, trigger manual builds when needed, and promote digests.

### 27.1. Part A — Boundaries and Ownership

1. Diagram the IDP, source provider, CI, registry, approval, and GitOps/CD controller components.
2. Assign **one source of truth** for source commit, CI run status, artifact digest, desired deployment, and observed runtime.
3. Explain why the IDP should neither host its own runners nor patch Kubernetes directly.
4. Define the trigger owner for protected-branch builds and how the portal only **observes** without duplicating runs.
5. Define a <code>PipelineBinding</code> in the catalog covering component, repo, workflowRef, backend, and support owner.
6. Specify which fields users may supply in a manual BuildIntent.

### 27.2. Part B — API, Adapter, and Security

1. Design <code>POST /build-requests</code> with an idempotency key returning an operation ID.
2. Design operationId ↔ nativeRunId mapping and post-timeout reconciliation.
3. Map native statuses into <code>Queued/Running/Succeeded/Failed/Cancelled/Unknown</code>.
4. Handle duplicate, delayed, and dropped webhooks with signature/authorization checks.
5. Define permissions for human callers, the IDP integration principal, untrusted PR CI jobs, and trusted publishing jobs.
6. Design an error envelope when a user attempts to trigger a workflow not bound to the component.
7. Define how to retrieve artifact digests, test reports, provenance, and signatures from CI/registry.
8. Describe how promotion is blocked when a pipeline is green yet artifact evidence is missing.

### 27.3. Part C — Release, GitOps, and Rollout

1. Write a DeploymentIntent pointing to digest D, staging environment, and a rollout profile.
2. Describe how the IDP creates a PR/commit in the GitOps desired source instead of patching the runtime.
3. Separate PR merged, CD Synced, and runtime Ready states.
4. Handle the case where a PR merged yet CD lacks registry pull permissions.
5. Design production approval delegation with a single decision authority.
6. Explain rolling back to digest D-old while checking database migrations.
7. Outline a pilot/cutover plan from read-only federation to controlled write APIs.

### 27.4. Part D — Testing and Measurement

1. List 8 tests covering authentication, authorization, idempotency, webhooks, CI/CD status, provenance, and GitOps.
2. Choose 5 metrics measuring journey speed and quality.
3. Define support routes for compile failures, adapter timeouts, unavailable runners, and Degraded rollouts.
4. Propose a diagnostic runbook using operationId and nativeRunId.

### 27.5. Reference Solution

**Boundaries:** CI continues building/testing/publishing. CD/GitOps continues owning desired deployments and reconciliation. The IDP manages self-service intents, policies, catalog mappings, aggregated status, and support—with no new runners.

**Triggers:** protected-branch merges are triggered natively by CI only. The portal displays CI runs by commit. Manual builds use a dedicated BuildIntent with permissions, idempotency, and pinned commits.

**Identity:** the IDP integration identity can only trigger/query approved workflows; untrusted PRs get no production secrets; trusted CI jobs publish to the registry with scoped credentials.

**Status:** the IDP returns operation phases with native source/timestamps. CI Succeeded does not become ReleaseEligible, and GitOps Merged does not become RuntimeReady.

**Artifacts:** the registry confirms immutable digest D, CI links tests/evidence to D; promotion verifies trusted provenance/signatures before production.

**CD:** DeploymentIntent updates GitOps desired refs via policy, while CD observes digest/health. Rollbacks update desired digests under policy control.

**Metrics:** time to verified artifact, time to deployment Ready, duplicate execution rate, status mismatch rate, and support escalations/100 operations make a strong baseline.

## 28. Self-Check Questions

**Question 1.** If an IDP has its own Build portal, must it create new runners?  
**Hint:** No. It can invoke native pipelines or observe builds from existing CI.

**Question 2.** Why shouldn't both legacy CI and the IDP have permission to deploy to a GitOps-managed workload?  
**Hint:** Two writers compete over desired state; the controller may overwrite changes and cause drift.

**Question 3.** Does a Succeeded CI job mean an artifact is production-ready?  
**Hint:** No. Artifact digest, test/evidence, and release policy checks are still required.

**Question 4.** Can a user-submitted native workflow URL be called directly by the integration token?  
**Hint:** No; require catalog bindings/allowlists and verify caller authority.

**Question 5.** How should a completed webhook arriving before started be handled?  
**Hint:** Enforce valid transitions and reconcile the native run; never revert terminal states to Running.

**Question 6.** The CI trigger API times out right after dispatch. Should it be resent immediately?  
**Hint:** Query the native run via correlation first to avoid duplicates.

**Question 7.** A GitOps PR merged, but the runtime still runs the old digest. Is it Ready?  
**Hint:** No. Wait for CD reconciliation and observed runtime revision.

**Question 8.** Is a signed artifact automatically permitted to deploy?  
**Hint:** Not yet. Verify signature/identity, artifact policy, and target environment authorization.

**Question 9.** When native environment approvals already exist, should an unlinked approval be added in the portal?  
**Hint:** Avoid competing authorities; delegate or layer explicitly.

**Question 10.** A legacy backend lacks a cancel API. Should the IDP simulate a Cancelled status?  
**Hint:** No. Expose the capability gap, true state, and next actions.

**Question 11.** Why track nativeRunId alongside operationId?  
**Hint:** To link self-service operations to actual execution jobs and authoritative logs.

**Question 12.** Are matching image tags in staging and production proof of identical artifacts?  
**Hint:** No. Verify using digests.

**Question 13.** Why is read-only federation a useful starting point?  
**Hint:** It delivers UX value and validates status mapping before introducing risky write paths.

**Question 14.** Who handles runner capacity outages versus failing unit tests?  
**Hint:** CI operators handle runners; service owners fix tests/code.

**Question 15.** When is building a new execution backend justified?  
**Hint:** When genuine gaps cannot be addressed via integration/extension, supported by TCO, policy, and cutover plans.

## 29. CI/CD Integration Checklist for the IDP

- [ ] Inventory of CI/CD, runners, source, registry, CD, approvals, and support ownership is complete.
- [ ] Single writer/source of truth chosen for every action and environment.
- [ ] Service catalog maintains verified component → repo → pipeline binding → backend mappings.
- [ ] Trigger ownership is clear: SCM-native, manual IDP, or observe-only; never duplicated.
- [ ] Build/deployment intents use typed schemas without exposing vendor admin configs.
- [ ] APIs validate tenant/team/role, commit/ref, build profile, and entitlements.
- [ ] Integration tokens hold least-privilege scopes; CI jobs use separate identities.
- [ ] Correlation IDs, idempotency, and dispatch timeout unknown handling are implemented.
- [ ] Webhook signature/replay/duplicate/out-of-order handling and polling reconciliation are tested.
- [ ] CI results, artifact digests, release eligibility, and runtime readiness are separated.
- [ ] Artifacts/evidence are verified against registries/trust policies, not just tags.
- [ ] Native branch protections, environment approvals, and security gates are never bypassed.
- [ ] When GitOps manages deployments, the IDP never patches the same resources directly.
- [ ] Error catalog, diagnostic links, request/operation/native IDs, and support routes exist.
- [ ] Cancellation/retry/rollback semantics are clearly defined per backend.
- [ ] Pilot and cutover have explicit criteria and rollback plans; legacy pipelines are not deleted prematurely.
- [ ] Contract/E2E tests cover authorization, webhooks, duplicates, release gates, and rollouts.
- [ ] Metrics track lead times, status mismatches, duplicate executions, and developer feedback.

## 30. Summary

**Integrating existing CI/CD systems** does not make an IDP less of a "platform." On the contrary, it builds a developer experience product atop execution capabilities the organization has already invested in and operates: repositories, pipelines, runners, registries, release policies, and CD controllers. The IDP delivers **golden paths, a consistent request contract, discoverability, authorization, audits, understandable status, and support**; CI/CD continues performing specialized execution at the proper authoritative sources.

The design rests on **single writer per resource**, **typed integration contracts**, **stable IDs and correlation**, **delegated identities**, **non-bypassable native guardrails**, **digest-immutable artifacts**, **source- and time-stamped statuses**, and **reconciliation after network/event failures**. A sustainable rollout progresses from read-only federation to standardized reusable workflows, controlled triggers, release/GitOps integration, and end-to-end journey measurement.

When the service catalog tells developers exactly which service runs which pipeline, templates generate standardized integrations instead of copying logic, self-service APIs route to existing executors rather than spawning another executor, and the platform team measures time to artifact/Ready alongside self-recovery rates, the **Internal Developer Platform becomes a trustworthy internal product** without sacrificing consistency across the software delivery chain.

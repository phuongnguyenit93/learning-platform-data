# Integrating GitOps or Deployment APIs Based on the Chosen Operating Model

A developer just created <code>booking-api</code> from an **Internal Developer Platform (IDP)** template, built it into a verified OCI image, and clicked **Deploy staging** in the portal. What should that action actually do? Open a pull request against a GitOps repository? Call an existing CD system's API? Or call the Kubernetes API directly to swap the image?

There is no single answer for every organization. The deciding factor is not that the UI has a Deploy button, but **which operating model the organization chose to manage desired state, permissions, approvals, and live execution**. If a GitOps reconciler owns production, having the portal patch workloads directly creates a competing writer. If the environment runs through a deployment service with clear APIs, transactions, and audits, forcing every operation through a Git pull request may only add unnecessary ceremony.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module aims to design an Internal Developer Platform as an **internal product**: developers self-create services, provision resources, and deploy along golden paths; service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience metrics unite into one cohesive journey.

This lesson shows how to **integrate GitOps or Deployment APIs according to the chosen operating model**, without imposing a single tool, spawning competing controllers, or confusing "request accepted" with "runtime actually Ready." The <code>idp.example/v1</code> names, endpoints, commands, and schemas below are **illustrative architectural examples**, not official APIs of any specific product.

> **Guiding principle:** The IDP standardizes **self-service intent**; the authoritative deployment system decides **how to apply it**; runtime/CD confirms **what actually happened**. For every managed resource and field, there must be **one official writer** or a clearly defined coordination contract.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **GitOps pull-based reconciliation** and **Deployment API push-based/orchestrated execution** in terms of real responsibilities.
2. Distinguish **source of truth**, **desired state**, **effective/admitted state**, **last-applied state**, and **observed runtime**.
3. Choose an integration model based on existing systems, security model, audit needs, rollbacks, multi-tenancy, latency, and self-service requirements.
4. Design a **single-writer/ownership contract** for a component–environment pair.
5. Build a GitOps journey: request → verify → change/PR → review/merge → CD sync → observed Ready.
6. Build a Deployment API journey: request → authz/policy → operation → executor → rollout observation.
7. Design consistent IDP APIs without exposing raw Git URLs, kubeconfigs, tokens, or arbitrary provider internals.
8. Preserve immutable artifact digests, config revisions, provenance, and release approvals across both models.
9. Handle concurrency, duplicate requests, post-dispatch timeouts, delayed webhooks, and stale statuses.
10. Design rollbacks, progressive rollouts, adapter/conformance tests, metrics, and failure runbooks.
11. Plan migrating a service from manual/native CI deployments onto the golden path without losing control.
12. Recognize when **hybrid GitOps + API** makes sense versus when it creates unacceptable conflicts.

## 2. Product Challenge: One Deploy Button, Multiple Operational Realities

Suppose a company runs three workload types:

| Workload | Current execution model | Developer need |
| --- | --- | --- |
| <code>booking-api</code> | Production Kubernetes managed by a GitOps controller | Pick artifact D and release with controls |
| <code>notification-worker</code> | Internal deployment service with asynchronous API | Trigger deploy job, inspect operation/health |
| <code>reporting-job</code> | Scheduler/executor with job revision update API | Release image and schedule configuration |

If the IDP always calls Kubernetes directly, it bypasses GitOps, the deployment service API, and the scheduler. If the IDP always creates Git PRs, it may fail to leverage the deployment service's change authority and operation lifecycle.

Instead, the **service catalog** declares the component, environment, execution backend, and **deployment contract**. Developers see the same "Deploy verified artifact" capability, while the platform **routes through the appropriate adapter**, respecting target permissions and guardrails.

### 2.1. Standardize Two Contracts, Not One Engine

**Developer-facing contract:** which component, which artifact digest, which environment, which config revision, which rollout profile, who requested it, and why.

**Backend execution contract:** how desired state is updated and rollout observed inside the chosen GitOps/CD API.

Do not force every backend into identical native semantics. GitOps may require PR approval before desired revisions change; a deployment API may have an internal <code>WaitingForApproval</code> step. The IDP surfaces consistent statuses **while preserving native states, sources, and timestamps**.

### 2.2. Defining "Successful Integration"

A developer can:

- Select the right component/target from the catalog without hunting for cluster URLs.
- Pick a built, tested, published, and release-eligible artifact.
- See whether a request awaits approval, is reconciling, or is Ready.
- Trace digest/config/source/approver and the backend operation.
- Understand why an action is blocked and how to fix it.
- Roll back or forward-fix within permissions without breaking the environment.
- Trust that no second backend will unexpectedly overwrite their change.

## 3. Glossary: GitOps, CD API, Deployment, and Reconciliation

| Term | Architectural meaning |
| --- | --- |
| **GitOps** | Git (or chosen version-controlled source) holds desired config; a controller continuously reconciles target state to desired |
| **Pull-based CD** | An agent/controller at the target pulls desired state and applies it with local permissions |
| **Deployment API** | Interface for callers to request create/update/rollback deployments through a control plane |
| **Push-based execution** | An authoritative orchestrator pushes changes to runtimes, via agents or APIs |
| **Source of truth** | Authoritative system defining the valid value for a data type/field |
| **Single writer** | One primary system authorized to update desired state/fields within a scope |
| **Reconciliation** | Comparing desired/effective with observed and driving convergence |
| **Drift** | Divergence between desired/expected state and live state |
| **DeploymentIntent** | Logical request: component, artifact, target, config, rollout |
| **DeploymentOperation** | A single attempt processing intent; can be async, fail, or be canceled |
| **DeploymentRevision** | Selected snapshot of artifact + config + target at a point in time |
| **Ready** | Runtime satisfies conditions of the active revision, not merely that an apply call succeeded |

**GitOps systems also expose APIs** to observe/sync, and **Deployment APIs can also run reconciliation**. These terms describe *control authority and desired-state custody*, not mutually exclusive toolsets.

## 4. Assign Authoritative Sources Before Designing Buttons

A data-ownership assignment table is an essential first step:

| Object or decision | Suggested authoritative system | What does the IDP do? |
| --- | --- | --- |
| Source commit | Repository/source provider | Links component and source revision |
| CI execution and tests | Existing CI | Reads/displays evidence |
| Artifact bytes and digest | Artifact registry | Verifies artifactRef/digest |
| Release eligibility | Release policy/approval authority | Creates requests, displays decisions |
| GitOps desired deployment | GitOps repository | Proposes PRs/commits per permissions |
| API desired deployment | Deployment service | Sends typed commands per contract |
| Observed deployment | CD/runtime controller | Reads real status/conditions |
| Service/team ownership | Catalog/directory governance | Enforces permissions and support routes |
| Secrets and identity | Secret/IAM systems | Uses references, never copies values |

### 4.1. "Single Source of Truth" Is Scoped

A GitOps Git repo can own desired image tags/digests while a feature flag service owns desired flags; the CD controller confirms observed rollouts; the registry owns bytes. Not everything has to live in Git. What matters is **clear per-field authority** and explicit source attribution when aggregating.

### 4.2. Two Writers Cause Loops

~~~mermaid
flowchart TD
    IDP["IDP direct Kubernetes patch"] --> CLUSTER["Deployment image = D2"]
    GIT["Git desired image = D1"] --> RECON["GitOps reconciler"]
    RECON --> CLUSTER
    CLUSTER --> DRIFT["Drift: IDP sees D2, GitOps reverts to D1"]
    DRIFT --> IDP
~~~

If the portal keeps patching D2 after each revert, the systems lock into a **tug-of-war** causing repeated churn and messy audits.

### 4.3. Single Writer Does Not Forbid Hotfixes

An organization may allow emergency paths, provided runbooks **transfer authority or sync back to the desired source**. Never leave an emergency patch sitting indefinitely outside GitOps only to be wiped out when the controller resumes.

## 5. Two Reference Deployment Models

### 5.1. GitOps: Desired State in Git

~~~mermaid
flowchart TD
    P["IDP request"] --> G["GitOps PR/commit"]
    G --> A["Review/merge"]
    A --> R["GitOps reconciler"]
    R --> K["Runtime"]
    K --> O["Observed status"]
~~~

### 5.2. Deployment API: Desired State in Control Plane

~~~mermaid
flowchart TD
    P["IDP request"] --> A["Deployment API"]
    A --> O["Operation/job"]
    O --> X["Executor/agent"]
    X --> K["Runtime"]
    K --> S["Observed status"]
~~~

Both diagrams show request paths through desired-state custody and authoritative executors; they do not replace defining permissions, policies, and observation sources per environment.

### 5.3. GitOps Flow

1. IDP authenticates developer/team.
2. Verifies artifact digest, release eligibility, and config.
3. Creates a tracked change in the desired config repo.
4. Enforces reviews/checks/approvals via branch protection.
5. Merge/commit updates desired revision in Git.
6. GitOps controller reads the revision and reconciles the runtime.
7. CD/runtime emits observed digest, config, and health.
8. IDP updates the operation projection and links native logs.

### 5.4. Deployment API Flow

1. IDP authenticates request and entitlements.
2. Verifies digest, config, and environment policy.
3. Calls the authoritative system's Deployment API with idempotency/correlation.
4. Backend creates an operation and executes via agents/controllers.
5. Backend emits phases/events/observations.
6. IDP reconciles desired, effective, and observed state.
7. Developer views outcomes, native diagnostics, and rollback options.

### 5.5. Underlying Authority Matters More Than Trigger Syntax

A GitOps API might expose a **Sync** endpoint while Git remains the desired-state authority. Conversely, a deployment service might persist its audit log as internal Git commits. Never classify solely by whether HTTP is used; examine **who edits desired state**, **who applies it**, **who retains history**, and **who can overwrite whom**.

## 6. Operating Model Selection Matrix

| Criterion | Pull-based GitOps | Control-plane Deployment API |
| --- | --- | --- |
| Desired source | Governed Git repository/branch | Backend deployment store/model |
| Review/change workflow | PRs, CODEOWNERS, branch policies | API policies, change/approval workflows |
| Audit trail | Git commits/PRs + CD events | API audits + operation history |
| Reconciliation | Controller watches Git | Backend controller or chosen executor |
| Desired rollback | Controlled revert/new commit | Controlled API action/revision update |
| Operation latency | Depends on PR/merge/sync cadence | Depends on API queue/executor |
| Developer clarity | Easy-to-review diffs; multi-step Git if UX lags | Direct UX; backend must expose diffs/audits |
| Network boundary | Controller pulls from inside environment | Backend may require push path/agent |
| Cluster permissions | Only controller needs apply rights | Deployment service/agent needs apply rights |
| Config management | Reviewed files/overlays | Versioned API schemas/models |
| Drift handling | Continuously reconciles back to Git | Backend-dependent: continuous or one-shot |
| Existing ecosystem | Natural fit if GitOps already runs | Natural fit if reliable CD API exists |
| Multi-tenancy | Repo/project + controller isolation | Tenant scoping + API authz/agent isolation |
| Restore/DR | Git history + registry/secret/controller recovery | Backend state backup + operation/event recovery |
| Lock-in potential | Tied to tool and repo structure | Tied to API and execution engine |

### 6.1. When GitOps Is the Natural Choice

- Kubernetes or declarative infrastructure already runs a controller.
- Teams rely on PR reviews, versioned diffs, and policy-as-code.
- Desired configuration maps cleanly and safely to files.
- Processes exist to manage reconciliation, drift, and controller upgrades.
- Network/security policies favor target-side agents pulling desired state.

### 6.2. When a Deployment API Fits Better

- The organization already operates a CD/deployment service with mature SLOs, authz, operations, audits, and approvals.
- Workloads do not fit Git-native declarative models or span multi-step transactional rollouts.
- The API natively exposes pause, preview, rollback, progressive rollout, and event tracing.
- Runtime permissions and metadata already live in a dedicated control plane.
- Forcing Git as the sole write interface duplicates workflows and creates friction.

### 6.3. Choosing Different Models for Different Targets

The IDP can serve **both GitOps and Deployment APIs** behind one shared catalog/contract as long as every component–environment defines clear **executionMode and writer authority**, never letting two backends write to the same target.

## 7. Responsibility Model by Component and Environment

An illustrative catalog binding:

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentBinding
metadata:
  id: booking-api-prod-binding
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  executionMode: gitops
  desiredSource:
    gitRepositoryRef: repository:org-rental/deployment-config
    directory: environments/production/booking-api
    targetBranch: main
  controllerRef: cd-controller:org-rental/prod-gitops
  artifactPolicyRef: release-policy:org-rental/production-standard
  ownerTeamRef: team:org-rental/team-rentals
  supportTeamRef: team:org-rental/team-platform-delivery
status:
  phase: Active
  lastVerifiedAt: "2026-12-01T08:00:00Z"
~~~

For an API-driven workload, <code>executionMode</code> can be <code>deployment-api</code> with <code>desiredSource</code> referencing a deployment service binding rather than a Git repo.

### 7.1. Never Let Callers Choose Arbitrary Backend Admin URLs

Developers select <code>environment:org-rental/production</code>; the platform looks up the verified <code>DeploymentBinding</code>. Letting users supply arbitrary cluster endpoints and tokens turns the IDP into a **confused deputy**, wielding elevated rights for unauthorized actors.

### 7.2. A Binding Is an Operational Contract

Capture:

- Component, environment, and tenant.
- Execution mode, native target, and authority.
- Owners and on-call routes.
- Capabilities: sync, diff, rollback, cancel, pause, canary, health.
- Required artifact/evidence/config policies.
- Status freshness, API/webhook transport, and backend limitations.
- Adapter/template version if needed.

### 7.3. Binding Drift

Repos/paths, CD projects, or deployment IDs can change outside the catalog. Controllers/adapters must detect <code>BindingInvalid</code>/<code>Degraded</code> and surface fixes—never keep driving an unverified target.

## 8. Detailed GitOps Flow: From Self-Service to Git Change

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP Deployment API
    participant POL as Policy/Artifact Verifier
    participant GIT as Desired GitOps Repo
    participant CD as GitOps Reconciler
    participant R as Runtime
    Dev->>IDP: Deploy digest D with config P to staging
    IDP->>POL: Authorize owner, verify D and P
    POL-->>IDP: Allowed + decisionRef
    IDP->>GIT: Create PR/change to desired D + P
    GIT-->>IDP: Change ID, PR URL/status
    GIT->>GIT: Review + required checks + merge
    GIT-->>CD: New desired Git revision G
    CD->>R: Reconcile D + P
    R-->>CD: Observed digest/config + health
    CD-->>IDP: Sync/rollout status
    IDP-->>Dev: Operation + native change + observed revision
~~~

### 8.1. What Is the Git Repository Authoritative For?

- Git owns **desired deployment files**.
- Git commits represent **deployment configuration revisions**, not application source commits.
- Registry owns **artifact bytes/digests**.
- CD/runtime owns **observed revisions and health**.
- Policy authority owns **eligibility/approvals**.

Persist **both commits**: application commit C producing digest D, and GitOps commit G declaring the target runs D+P.

### 8.2. PR vs Direct Commit

**PR-based:** suits changes needing code review, automated checks, or production change approvals. Self-service developers can monitor pending review status without leaving the portal if supported.

**Policy-governed direct commit:** acceptable for sandboxes/staging when workflows remain protected and audited. Never use admin credentials to bypass branch protection purely for zero-click convenience.

### 8.3. Preventing Post-Validation Payload Edits

If the IDP verified digest D/config P yet someone edits the PR afterward to D2/P2, **revalidate final contents before merge/rollout** or enforce admission at the target CD. Approvals bind to exact subjects, not mutable PR titles.

## 9. Example GitOps Repository Structure and Revisions

A reference layout:

~~~text
deployment-config/
  environments/
    development/
      booking-api/
        release.yaml
    staging/
      booking-api/
        release.yaml
    production/
      booking-api/
        release.yaml
  policies/
    rollout-profiles/
      standard-http.yaml
~~~

This repo holds desired deployments **referencing artifacts/configs**, without duplicating application source code. Directory structure is illustrative; some organizations use per-team or per-environment repositories to isolate access.

### 9.1. Release Intent in Git

~~~yaml
# Example platform manifest inside a GitOps repo
apiVersion: idp.example/v1
kind: DesiredRelease
metadata:
  name: booking-api
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    repositoryRef: artifact-repo:org-rental/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-prod-19
  releaseDecisionRef: release:org-rental/booking-api-prod-42
  rolloutProfileRef: rollout-profile:org-rental/production-canary
~~~

This is a **hypothetical CR/spec**, not a native Kubernetes kind usable without a controller/translator. A GitOps renderer/controller converts it into native workload resources, or teams may use Helm/Kustomize/manifests per organizational standards.

### 9.2. Example Native Workload Pinning a Digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: booking-api
  labels:
    app: booking-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: booking-api
  template:
    metadata:
      labels:
        app: booking-api
    spec:
      containers:
        - name: booking-api
          image: registry.internal.example/org-rental/booking-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
~~~

This is an abbreviated Deployment omitting probes, resources, secrets, and network policies. **A Kubernetes spec containing an image digest** does not prove release eligibility or pod readiness; admission and runtime observation remain mandatory.

### 9.3. Never Commit Plaintext Secrets

GitOps may store secret **references**, approved encrypted resources, or safe metadata; never commit plaintext passwords or API tokens. Design secret rotation and ways to verify workloads picked up active versions without exposing bytes.

## 10. GitOps Controllers: Sync, Drift, and Health Are Three Separate Concerns

A controller can report:

- **Desired Git revision G was read.**
- **Resource manifests were applied/synced.**
- **Workload is progressing.**
- **Runtime health is Ready/Degraded.**
- **Application business SLOs are met/breached.**

Never collapse these into <code>Synced=True → DeploymentReady=True</code>. A Deployment applying image D while pods fail image pulls or readiness probes is an everyday occurrence.

### 10.1. Auto-Sync vs Manual Sync

| Mechanism | Benefits | Risks/requirements |
| --- | --- | --- |
| Auto-sync | Desired state reconciles steadily | Demands pre-merge policies/reviews to block bad commits |
| Manual sync | Explicit checkpoint before apply | Extra steps; requires clear owners and audits |
| Progressive sync/rollout | Limits blast radius via canaries | Needs health metrics and stop conditions |
| Self-heal | Reverts unintended drift | Can overwrite emergency patches |
| Prune/delete | Cleans resources removed from Git | Risk of deleting data/stateful resources; needs guards |

### 10.2. Permitted vs Unpermitted Drift

Other platform controllers may update HPA-managed replica counts, status fields, or runtime defaults; not every diff is harmful drift to revert to Git. Maintain reviewed **field ownership/ignore rules**—yet never ignore image, secret, or security policy fields to mask dangerous changes.

### 10.3. Separating Field Authority

GitOps manages image, baseline replicas, and deployment resources; a feature flag service manages targeting rules; a secret manager manages secret versions. Each field has one authority. If multiple controllers touch the same field, enforce explicit field ownership or consolidate.

## 11. Pull-Based GitOps: Security Boundaries

One potential benefit of GitOps is that target-side controllers **pull desired configuration**, reducing the need for the portal to hold cluster-admin credentials. However, this is **not automatically secure**; security depends on identities, repo policies, controller permissions, and admission controls.

### 11.1. Least-Privilege Access by Actor

| Actor | Required permissions | Disallowed permissions |
| --- | --- | --- |
| Developer | Request changes for owned components/environments | Direct push to protected prod branches unless authorized |
| IDP integration service | Scoped PR/commit creation, status read | Cluster-admin or global repo admin |
| Git reviewer/approver | Review changes per CODEOWNERS/policy | Forge test/provenance evidence |
| GitOps reconciler | Read desired repo, apply to scoped target | Full cluster/other tenants if unneeded |
| Artifact registry pull identity | Read permitted repos/digests | Push/delete/admin registry |
| Runtime workload | Run app and reach authorized dependencies | Source repo/admin credentials |
| Security verifier | Inspect artifacts/configs/evidence | Bypass policies via user inputs |

### 11.2. Repo Access Is One Guardrail, Not the Whole System

A PR might still introduce a mutable image tag, privileged container, or cross-tenant Secret reference. Enforce **schema validation/policy checks** on PRs and **admission/enforcement** at deployment targets. Relying on human eyes alone leaves gaps.

### 11.3. If the Controller Is Compromised

Isolate controllers per environment/tenant, audit applies, pin and verify toolchains, and avoid sharing broad credentials across all clusters. A GitOps controller remains a high-privilege execution agent.

## 12. Deployment API Flow: One Request, One Tracked Operation

In a Deployment API model, the IDP submits intent to an authoritative backend using **typed requests and operation tracking**, never arbitrary shell or cluster commands.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API
    participant POL as Artifact/Policy
    participant BACK as Deployment Service
    participant EXEC as Executor/Agent
    participant RUN as Runtime
    Dev->>IDP: Deploy verified artifact D + config P
    IDP->>POL: Authz + release eligibility
    POL-->>IDP: Allowed
    IDP->>BACK: POST deployment intent (idempotent)
    BACK-->>IDP: Native operation ID
    BACK->>EXEC: Apply admitted revision
    EXEC->>RUN: Rollout D + P
    RUN-->>BACK: Observed revision and health
    BACK-->>IDP: Status/events
    IDP-->>Dev: Operation ID + progress/results
~~~

### 12.1. What a Deployment API Contract Should Include

- ComponentRef and environmentRef.
- ArtifactRef/immutable digest.
- ConfigurationRevisionRef.
- RolloutProfileRef and supported capabilities.
- Caller/tenant context and change reason.
- Idempotency key/request fingerprint or backend operation ID.
- Optional expected current revision/ETag to prevent overwrites.
- Server-verified policy/approval decision refs.
- Statuses, timestamps, native links, and error codes.

### 12.2. Never Expose Arbitrary Execution Commands

Inputs like <code>command: kubectl apply -f https://...</code> or <code>clusterAdminToken</code> destroy the abstraction and invite confused-deputy attacks. Clients select **catalog-registered capabilities**, never arbitrary endpoints or executors.

### 12.3. Execution APIs Are Not Necessarily One-Shot

A mature deployment service persists desired state and reconciles continuously; if an API merely executes a one-shot task and exits, the IDP must know **who monitors drift and health afterward**. Never assume every API offers GitOps-style continuous reconciliation.

## 13. Example Self-Service DeploymentIntent

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentIntent
metadata:
  id: booking-api-production-42
  tenant: org-rental
  generation: 7
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    artifactRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-prod-19
  rolloutProfileRef: rollout-profile:org-rental/production-canary
  releaseRef: release:org-rental/booking-api-production-42
  reason: "Release booking-api per approved change"
~~~

A **DeploymentIntent** excludes <code>observedReady</code>, native access tokens, arbitrary runtime namespaces, or self-asserted <code>policyPassed</code> fields. Controllers/backends populate status from authoritative systems.

### 13.1. Asynchronous HTTP Request

~~~http
POST /api/v1/deployments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-api-prod-d-p19

{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactRef": "artifact:org-rental/booking-api-build-381",
  "expectedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-prod-19",
  "rolloutProfileRef": "rollout-profile:org-rental/production-canary"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-deploy-42

{
  "deploymentId": "booking-api-production",
  "operationId": "op-deploy-42",
  "phase": "Validating",
  "links": {
    "operation": "/api/v1/operations/op-deploy-42"
  }
}
~~~

**202 Accepted** does not mean the backend has deployed. Distinguish request persisted, policy approved, backend dispatched, and runtime Ready.

### 13.2. How Adapters Invoke Backend APIs

The IDP maps component/environment and release profile via the catalog, checks authorization, and dispatches a typed command to the backend. Store **correlation between the IDP operation and native backend operation**—never overload the deployment name as an operation ID.

## 14. Designing Adapters to Support Both Models Without Flattening Semantics

~~~typescript
// Interface pseudocode; not a ready-made SDK
type DeploymentRequest = {
  componentRef: string;
  environmentRef: string;
  artifactDigest: string;
  configurationRevisionRef: string;
  rolloutProfileRef: string;
  operationId: string;
  expectedDesiredRevision?: string;
};

type ExecutionRef = {
  backendRef: string;
  nativeOperationId?: string;
  desiredRevisionRef?: string;
};

type ObservedDeployment = {
  desiredRevisionRef?: string;
  observedArtifactDigest?: string;
  observedConfigRevisionRef?: string;
  observedGeneration?: number;
  phase: "Pending" | "Progressing" | "Ready" |
         "Failed" | "Cancelled" | "Unknown";
  observedAt: string;
  conditions: Array<{type: string; status: string; reason?: string}>;
};

interface DeploymentBackendAdapter {
  capabilities(componentRef: string, environmentRef: string): Promise<string[]>;
  requestDeployment(req: DeploymentRequest): Promise<ExecutionRef>;
  observeDeployment(execution: ExecutionRef): Promise<ObservedDeployment>;
  cancelOperation?(execution: ExecutionRef): Promise<void>;
  planRollback?(execution: ExecutionRef, target: string): Promise<string>;
}
~~~

This interface is **illustrative**, without promising every backend implements <code>cancel</code>, <code>rollback</code>, or <code>preview diff</code> identically.

### 14.1. Capability Matrix

| Capability | GitOps backend | API backend |
| --- | --- | --- |
| Propose desired change | Create PR/commit | POST/PATCH deployment intent |
| Review/approval | PR/check/merge policy | Native approval workflow |
| Observe operation | Git change + CD status | Native operation/status |
| Preview diff | Git diff/rendered diff | API dry-run/plan if available |
| Reconcile drift | GitOps controller | Backend-specific |
| Pause/resume | CD/rollout API if supported | API if supported |
| Cancel pending | Close PR/sync request conditionally | Cancel operation if backend supports |
| Rollback | Revert/create commit | Revision update/native rollback |
| Status history | Git/CD event history | Deployment audit/operation history |

Do not render a "Cancel deployment" button when a backend can only close an unmerged PR yet rollout has already started; clarify **how far** cancellation reaches.

### 14.2. Never Mask Capability Gaps with Fake States

If backend A supports canaries while backend B does not, reject canary rollout profiles on B with <code>UNSUPPORTED_ROLLOUT_PROFILE</code> or suggest a supported path. Never treat "start deployment" as equivalent to canary.

### 14.3. Separate Public Contracts from Vendor Fields

An app can keep choosing <code>rollout-profile:production-standard</code> even when backends swap. Fields like GitOps project ID, native CI job ID, or cluster name belong in verified bindings/adapters, exposed for debugging only under proper permissions.

## 15. Identity and Authorization Across Both Models

The IDP is a **privileged gateway**: users trigger production changes through an API holding integration credentials. Separate *who requests*, *who executes*, *who approves*, and *who observes*.

### 15.1. Three Crucial Identities

- **Human/service principal:** person or automation calling the IDP.
- **IDP integration principal:** identity used by adapters to open Git changes or invoke deployment services.
- **CD execution identity:** controller/agent applying changes to runtimes.

Avoid impersonating developer identities blindly toward backends; likewise, never let CD jobs use an IDP integration token spanning multiple tenants.

### 15.2. Scoped RBAC/ABAC

Evaluate permissions across:

- Component/owner/team.
- Environment and service criticality.
- Artifact digest/release eligibility.
- ConfigurationRevision.
- Action: request, approve, deploy, rollback, cancel, view logs.
- Trust level, change window, incident exceptions.
- Backend binding and target resource.

A developer knowing another team's <code>environment:production</code> name does not gain permission to deploy there.

### 15.3. Policy Enforcement at the Backend

The IDP validates permissions for early feedback, yet native Git/CI/CD controllers and runtime admission must still enforce core guardrails. If someone bypasses the portal and hits the CD API directly, unapproved artifacts must still be blocked.

## 16. Artifact, Config, and Release Evidence Must Travel Together

From commit C, trusted CI builds artifact digest D. A deployment request selects **D + configuration revision P + environment E**.

~~~mermaid
flowchart LR
    C["App commit C"] --> B["Trusted build run B"]
    B --> D["Artifact digest D"]
    B --> TEST["Test/provenance evidence"]
    D --> RELEASE["Release decision for target E"]
    TEST --> RELEASE
    P["Config revision P"] --> RELEASE
    RELEASE --> INTENT["DeploymentIntent D+P+E"]
    INTENT --> EXEC["GitOps or API backend"]
    EXEC --> OBS["Observed runtime D+P"]
~~~

### 16.1. Never Use Mutable Tags as Identity

<code>booking-api:production</code> can repoint to another digest. Before approval/deployment, resolve and pin the digest. If the tag shifts post-approval, runtime must still pull the exact approved digest or reject on conflict.

### 16.2. Test Subjects Must Be Exact

A test report from commit C proves source-level checks, not that image D passed smoke tests. Release policy needs **exact subjects: commit, build, artifact digest, or deployment revision**.

### 16.3. Environment Config Differences Do Not Force Rebuilds

Staging uses config S and production uses config P. Digest D stays the same artifact; differing runtime configs/secret bindings are versioned and validated. If an app requires build-time config, declare explicit artifact variants rather than pretending they share a digest.

### 16.4. Database Schemas and Dependent Resources

Deployments may coincide with DB migrations, queue permissions, or feature rollouts. **Rolling back an image does not roll back data.** Destructive changes require explicit compatibility plans and dedicated operations.

## 17. Desired, Effective, Last-Applied, and Observed

A well-designed API/portal surfaces these layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Requested** | What did the caller ask for? | D + P19 to production |
| **Admitted desired** | Were authz and intent recorded? | Generation 7 |
| **Effective** | How did policy/placement/class resolve? | D + P19, canary rollout |
| **Last-applied** | What revision did CD actually submit? | Git commit G7 or native execution N7 |
| **Observed** | What is runtime actually running? | D-old on 1/3 replicas, new D on 2/3 |
| **Conditions/health** | Are release conditions currently met? | RolloutComplete=False |
| **Operation** | Has the change attempt finished? | Progressing |

### 17.1. Example Converging State

~~~yaml
metadata:
  id: booking-api-production
  generation: 7
spec:
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-prod-19
effective:
  resolvedGeneration: 7
  rolloutProfileRef: rollout-profile:org-rental/production-canary
  policyRevisionRef: policy:org-rental/release-prod-v5
status:
  phase: Progressing
  observedGeneration: 6
  observedArtifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  observedConfigRevisionRef: config-revision:org-rental/booking-prod-18
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: ReconciliationPending
    - type: PreviousRevisionServing
      status: "True"
      reason: HealthyFallback
~~~

The older workload is healthy, yet **generation 7 has not finished rolling out**.

### 17.2. Git Merge Does Not Mean Rollout Succeeded

A merged GitOps PR updates desired source; only CD/runtime observes live digest/config. Likewise, a Deployment API returning HTTP 202/operation success may mean only that the executor accepted/applied it; check the contract to see when runtime health is confirmed.

### 17.3. Effective Revisions Evolve Independently of Generation

Policies/defaults/placement can change without touching user specs. If desired gen 7 stays fixed while effective policy moves from v5 to v6, observe runtime against the new effective revision rather than merely checking <code>observedGeneration == generation</code>.

### 17.4. Stale/Unknown States Must Be Shown

When CD status is unreachable, yesterday's <code>Ready</code> must not keep showing as real-time truth. Record <code>observedAt</code>, source, and freshness thresholds; transition to <code>Unknown/Stale</code> when unverified.

## 18. Concurrency: Multiple Changes Targeting One Environment

A deployment may receive two close requests: D1 from release manager A and D2 from automation B. Without concurrency control, an older delayed request could overwrite the newer one.

### 18.1. GitOps

- IDP opens a PR against base commit G1.
- During review, another PR merges creating G2.
- The older PR must rebase and revalidate policies/approvals.
- Never auto-merge merely because the source branch passed earlier checks.
- Validate target digest/config and ownership on the final revision.
- On unresolvable conflicts, route to owners for review.

### 18.2. Deployment API

- Use <code>expectedRevision</code>/<code>ETag</code> and compare-and-swap when backends support them.
- Or maintain a queue/lock scoped to <code>componentRef + environmentRef</code>.
- Define clear supersession, cancellation, and last-writer policies.
- Prevent overlapping rollouts on the same workload unless supported by the CD engine.

### 18.3. A Helpful Conflict Error

~~~json
{
  "error": {
    "code": "DEPLOYMENT_REVISION_CONFLICT",
    "message": "Desired deployment changed after this request was created.",
    "retryable": false,
    "currentRevisionRef": "deployment-revision:org-rental/booking-prod-43",
    "nextActions": [
      {"action": "REVIEW_CURRENT_REVISION", "label": "Inspect and compare against the latest deployment"}
    ],
    "requestId": "req-deploy-42"
  }
}
~~~

Never auto-retry with overwrite privilege in production when someone else just deployed a newer revision.

## 19. Idempotency and Post-Dispatch Timeouts

Both Git and Deployment API integrations share the failure mode: "backend accepted the request, yet the IDP failed to persist the outcome."

### 19.1. Idempotency Keys

~~~text
POST deployment D+P19, Idempotency-Key K
  → IDP persists operation O42
  → Dispatches Git change or native API request

Client times out, resends K with same payload
  → Returns O42; no duplicate change/job created.

Client reuses K with payload changed to D2+P19
  → Conflict.
~~~

Scope keys by caller/tenant/action alongside a request fingerprint—never rely on component name or tag alone.

### 19.2. Dispatch Timeouts

- If the Git provider times out, search PRs/commits by correlation marker before re-creating.
- If the Deployment API times out, look up the native operation by idempotency/correlation if supported.
- If the backend lacks lookup, mark <code>DispatchUnknown</code> and reconcile deliberately.
- Never promise **exactly-once execution** solely via an IDP header when backends can duplicate.
- Audit all attempts and native references.

### 19.3. Cancellation Does Not Equal Rollback

Closing an unmerged PR stops a desired change. Canceling an in-flight CD operation may leave partial runtime changes applied. Rollback is a **separate action** requiring prior artifact/config identification and data-state checks.

## 20. Events, Polling, and Reconciliation

Git providers, CD controllers, and Deployment APIs emit webhooks that are neither guaranteed in-order nor exactly-once.

~~~mermaid
sequenceDiagram
    participant Backend as Git/CD backend
    participant Webhook as Event adapter
    participant Store as IDP operation store
    participant Poll as Reconciliation loop
    Backend-->>Webhook: status event (may duplicate/lag)
    Webhook->>Webhook: Verify sender + scope + event ID
    Webhook->>Store: Guarded state transition
    Poll->>Backend: Query current authoritative state
    Backend-->>Poll: Current revision/health
    Poll->>Store: Correct stale projection
~~~

### 20.1. Hypothetical Event Envelope

~~~json
{
  "eventId": "event-deploy-42-3",
  "sourceSystem": "cd-controller:org-rental/prod",
  "operationId": "op-deploy-42",
  "nativeOperationId": "native-8742",
  "deploymentRef": "deployment:org-rental/booking-api-production",
  "desiredGeneration": 7,
  "eventType": "RolloutProgressed",
  "observedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "observedAt": "2026-12-01T09:12:00Z"
}
~~~

Adapters must verify sender, signature/mTLS, replay limits, tenant/target mappings, and transition guards. Never let an event unilaterally mark another tenant's deployment <code>Ready</code>.

### 20.2. Out-of-Order Events

A delayed <code>gen6 Ready</code> arriving after <code>gen7 Progressing</code> must never mark gen7 Ready. Guard transitions by generation/native revision and state machines, not sender wall-clock timestamps alone.

### 20.3. Do Not Depend 100% on Webhooks

Dropped webhooks, queue outages, or rate limits cause stale projections. Run periodic reconciliation against native Git/CD/APIs and runtime observations, and query authoritative sources before production promotions or rollbacks.

## 21. Approvals, Release Policies, and Native Guardrails

A deployment path enforces two distinct decision layers:

**May a desired change be created?** Authentication, ownership, artifact trust, environment entitlement, safe configuration.

**May it be applied and continue rolling out?** Change approval/merge/native CD gates, admission, health/canary metrics, target capacity, and runtime rights.

### 21.1. Gate Matrix by Environment

| Check | Development | Staging | Production |
| --- | --- | --- | --- |
| Artifact digest | Present on golden path | Required | Required |
| Source/build provenance | Per class | Verified per policy | Trusted builder and release policy |
| Required tests | Fast feedback | Integration/smoke | Release + target-specific checks |
| Config/IAM/network | Sandbox policy | Staging policy | Production policy |
| Approval | Can be automatic | Risk-based | Change/risk policy |
| GitOps review | Direct change allowed per role | PR or checks | Protected branch/review if GitOps |
| CD admission | Per capability | Verified artifact/config | Defense in depth |
| Rollout | Basic | Staging verification | Canary/progressive/abort |
| Health | Basic | Readiness/smoke | SLOs/health/alerts |

Do not invent "standard" thresholds or review SLAs without organizational consensus. Gates must reflect service criticality, environment, and security requirements.

### 21.2. Preserving Native Controls

- GitOps: CODEOWNERS, required checks, branch protection, signed commits where used.
- Deployment API: backend authz, native environment approvals, policies, audits.
- Runtime: admission controls, image trust, least privilege, resource policies.
- Registry: immutable digests, pull entitlements.
- CI: trusted builders and provenance.

The IDP must never build a "fast lane" bypassing these controls. Portal pre-checks give early feedback without replacing backend enforcement.

### 21.3. Approvals Bind to Subjects

Approving D+P19 for production does not authorize D2 or P22. If a PR is edited or an API request swaps config post-approval, revalidation/policy must enforce exact decision scope.

## 22. Runtime Configuration and Secrets by Operating Model

### 22.1. Environment-Specific Configuration

~~~yaml
apiVersion: idp.example/v1
kind: ConfigurationRevision
metadata:
  id: booking-production-config-19
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  sources:
    configRepositoryRef: repository:org-rental/deployment-config
    configCommit: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
    policyRevisionRef: policy:org-rental/workload-prod-v6
  runtime:
    replicas: 3
    databaseRef: logical-db:org-rental/booking-prod
    secretRefs:
      - secret-ref:org-rental/booking-db-credentials
    featureProfileRef: feature-profile:org-rental/booking-prod-22
~~~

A Deployment API can equally manage internal revisions rather than Git commits. What matters is preserving **config ID/version and source/provenance**.

### 22.2. Do Not Treat Secret Managers Like Git Text Files

Secrets require separate permissions, rotation, audits, and revocation. GitOps/Deployment APIs store references or approved encrypted forms—never plaintext in deployment history. Secret rotations can alter runtime behavior even while image digests and Git config commits stay constant.

### 22.3. Combining App Config and Platform Policy

Developers declare logical database refs, replica bounds, or feature profiles; the platform resolves namespaces, IAM, network policies, and resource classes. Desired requests differ from **effective configuration**; runtime observations must verify the permitted revision took effect.

## 23. Progressive Delivery and Rollout Strategies

Whether desired state lives in Git or an API, deployment controllers can execute canary, blue/green, rolling, or batch strategies.

| Strategy | Idea | Best fit | Controls needed |
| --- | --- | --- | --- |
| Rolling update | Replace replicas gradually | Services with solid readiness probes | MaxUnavailable/surge, DB compatibility |
| Canary | Route small traffic to new digest, then expand | Services with telemetry and routing | Representative metrics/traffic |
| Blue/green | Dual runtime pools, switch routing | Fast cutovers | Data compatibility and resource cost |
| Batch/job release | Swap job version | Schedulers/batch workloads | Retry semantics, duplicate-work safety |
| Worker consumer rollout | Swap consumer instances gradually | Queue/message processors | Rebalancing, idempotency, lag |
| Stateful rollout | Coordinates data/persistence | Databases/caches/stateful sets | Backups, ordering, quorum, rollback |

### 23.1. Canary Gates

- Error rate/latency vs baseline.
- Readiness/restarts.
- Business success metrics within privacy bounds.
- Queue lag and DB errors.
- SLOs/error budgets if available.
- Sufficient sample size; lacking data returns <code>Inconclusive/Paused</code> instead of auto-passing.

### 23.2. Rollouts Do Not Finish Immediately

Status can reflect partial progress:

~~~yaml
status:
  phase: Progressing
  rollout:
    strategy: canary
    canaryTrafficPercent: 10
    targetDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    previousDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    analysisPhase: Running
  conditions:
    - type: FullRolloutReady
      status: "False"
      reason: CanaryAnalysisPending
~~~

A canary at 10% traffic **does not mean all of production is running the new artifact**.

### 23.3. The IDP UI Does Not Replace Metric Sources

The portal aggregates health decisions; authoritative metric providers, CD controllers, or analysis engines must decide gates. If telemetry goes dark, never default outcomes to green.

## 24. Rollback and Forward-Fix in Each Model

Failed deployments may require reverting to a known-good digest/config, though not all changes are reversible.

### 24.1. GitOps Rollback

- Identify known-good desired revision G-old, artifact D-old, and config P-old.
- Check whether rollback is valid against live data/schemas/current policies.
- Create a revert/new commit/PR returning desired state to D-old+P-old via governed flow.
- Never rewrite Git history; keep audits and forward commits.
- Wait for CD reconciliation and verify observed digest/config/health.
- If the GitOps controller is paused, follow a runbook to restore control.

### 24.2. Deployment API Rollback

- Query native deployment history and known-good revisions.
- Verify whether the API exposes a dedicated rollback action or accepts a new deployment intent.
- Issue a new operation toward D-old+P-old within permissions.
- Monitor native operation, rollout, and observed health.
- Never mark rollback succeeded merely because the API returned Accepted.

### 24.3. Known-Good Record

~~~yaml
componentRef: component:org-rental/booking-api
environmentRef: environment:org-rental/production
knownGood:
  artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  configurationRevisionRef: config-revision:org-rental/booking-prod-18
  desiredRevisionRef: git-revision:org-rental/deploy-prod-41
  observedHealthRef: health:org-rental/booking-prod-41
  verifiedAt: "2026-11-30T17:00:00Z"
~~~

Never rely solely on a <code>previous</code> tag. Tags move, and the same digest with a different config can also fail.

### 24.4. Database Migrations Can Make Rollback Unsafe

If the new image wrote incompatible data, the old image may fail to read it. Use strategies like **expand → migrate → contract** with compatibility windows, backups, and data rollback/forward-fix plans. Never trigger automated rollbacks without understanding data impact.

## 25. Error Handling: Across API, Git, CD, and Runtime

| Illustrative error code | Symptom | Source/next action |
| --- | --- | --- |
| <code>DEPLOYMENT_BINDING_NOT_FOUND</code> | Component/environment lacks backend | Catalog/platform owner |
| <code>DEPLOYMENT_TARGET_UNAUTHORIZED</code> | Caller lacks target permissions | Team/environment owner |
| <code>ARTIFACT_NOT_VERIFIED</code> | Digest/evidence fails checks | CI/security/registry |
| <code>CONFIG_POLICY_DENIED</code> | P violates environment policy | Fix config or request exception |
| <code>GIT_CHANGE_CONFLICT</code> | Base branch moved while opening PR | Rebase/revalidate/owner review |
| <code>GIT_APPROVAL_PENDING</code> | PR awaiting approval | Reviewer/approval authority |
| <code>GIT_CHANGE_MERGE_FAILED</code> | Checks/branch rules block merge | Fix checks or conflicts |
| <code>GITOPS_SYNC_PENDING</code> | New desired commit not yet applied | CD controller/refresh |
| <code>DEPLOYMENT_API_UNAVAILABLE</code> | Request failed to send | Retry/backoff/incident |
| <code>DISPATCH_RESULT_UNKNOWN</code> | Timeout after native API call | Correlation lookup, no blind retry |
| <code>DEPLOYMENT_REVISION_CONFLICT</code> | Concurrent desired change | Compare/serialize |
| <code>REGISTRY_PULL_DENIED</code> | Runtime lacks pull permissions | Scoped pull identity |
| <code>IMAGE_DIGEST_NOT_FOUND</code> | Registry/mirror missing artifact | Check replication/GC |
| <code>ADMISSION_POLICY_BLOCKED</code> | Runtime rejects workload | Policy violation/next action |
| <code>ROLLOUT_NOT_READY</code> | Image applied, health failing | Readiness/events/dependencies |
| <code>CANARY_METRIC_INCONCLUSIVE</code> | Insufficient reliable telemetry | Pause/review/telemetry |
| <code>DEPLOYMENT_OBSERVATION_STALE</code> | Backend status too old | Query/reconcile/incident |
| <code>ROLLBACK_INCOMPATIBLE</code> | Schema/data blocks reverting | Forward-fix/data recovery |

### 25.1. Do Not Mix Source Errors with Integration Errors

If code fails to build, developers fix source/tests. If the GitOps controller cannot pull from the registry, platform/CD operators resolve it. If an adapter opens a PR in the wrong path, the IDP integration team owns it. Error envelopes must carry <code>stage</code>, <code>reasonCode</code>, <code>sourceSystem</code>, <code>requestId/operationId</code>, and appropriate <code>nextActions</code>.

### 25.2. Classifying Retries

| Error | Retry? | Conditions |
| --- | --- | --- |
| Read/query API timeout | Conditionally | Backoff, freshness |
| Create PR timeout | Never blindly | Lookup correlation/branch/commit first |
| Deployment API dispatch timeout | Never blindly | Query native operation |
| Policy denied | No | Fix request or get approval |
| Image pull rate limited | Conditionally | Backoff/quota/capacity |
| Rollout health failed | Never loop endlessly | Investigate, pause, rollback/forward-fix |
| Destructive migration failed | Dedicated runbook | Data integrity and idempotency |

## 26. Operational Incidents and Runbooks

### 26.1. GitOps PR Merged, App Unchanged

1. Verify Git commit G and exact branch/path/target.
2. Confirm the GitOps controller actually tracks G.
3. Inspect sync policy, health, permissions, admission, and diffs.
4. Check rendered target image digest/config.
5. Read runtime events/pull errors.
6. If the app still serves the old revision, show Progressing/Blocked instead of Ready.
7. Fix root cause in the authoritative source; never patch the runtime competitively.

### 26.2. Deployment API Succeeded, Runtime Degraded

Check whether native "success" means **job executed** or **rollout Ready**. Inspect observed digest, config, health probes, service dependencies, quotas, registry pulls, and canary metrics. Never flip build history to Failed due to a deployment issue.

### 26.3. IDP Portal Shows Ready While CD Is Disconnected

Inspect <code>lastObservedAt</code>, adapter queues/webhooks, and polling errors. Downgrade status to Unknown/Stale when currency cannot be proven—never keep showing green indefinitely.

### 26.4. Two Controllers Repeatedly Swapping the Image

Identify field writers: GitOps, native API, HPA/operators, manual patches. Designate one authoritative writer, disable competing paths, update the desired source, and audit the cutover. Never "solve" this by permanently disabling reconciliation.

### 26.5. Emergency Patch Under GitOps Management

If policy permits break-glass, log incident ref, approver, target, expiration, and exact delta. After mitigation, update Git desired state/ownership or revert the emergency patch before reconciliation resumes. Never silently maintain dual desired states.

## 27. Multi-Environment Promotion: Preserving the Same Artifact

A sound workflow:

~~~mermaid
flowchart LR
    CI["Trusted CI C→D"] --> ST["Staging deployment D+S"]
    ST --> TEST["Staging verification"]
    TEST --> POL["Release policy + approval"]
    POL --> PROD["Production deployment D+P"]
    PROD --> OBS["Observed D+P Ready"]
~~~

Even if staging uses GitOps and production uses a Deployment API, **artifact digest D must be preserved** under the build-once contract. Configs S/P, rollout authorities, and runtime observations can differ.

### 27.1. Each Environment Has Its Own Binding

~~~yaml
componentRef: component:org-rental/booking-api
deploymentBindings:
  - environmentRef: environment:org-rental/staging
    executionMode: gitops
    backendRef: cd-backend:org-rental/staging-gitops
  - environmentRef: environment:org-rental/production
    executionMode: deployment-api
    backendRef: cd-backend:org-rental/prod-deployment-service
~~~

This is a **cleanly partitioned hybrid model**, not two writers hitting the same target.

### 27.2. Production May Use Mirrors

If production regional registries mirror artifact D, verify the target object, digest/evidence, and pull permissions prior to deployment. If copy tooling rewrites manifests changing digest to D2, never claim "same digest"; verify new mappings/attestations or switch to digest-preserving copying.

### 27.3. Never Reuse Staging Permissions for Production

Staging runtime identities need no access to production registries/secrets; production CD needs no CI publish credentials. A unified UX never implies sharing credentials or IAM across environments.

## 28. Hybrid GitOps + API: Valid Combinations

A system can use an **API as entry point** and **GitOps as executor**:

~~~mermaid
flowchart TD
    DEV["Developer / IDP API"] --> INTENT["Validate DeploymentIntent"]
    INTENT --> GIT["Create/change desired GitOps commit"]
    GIT --> CONT["GitOps reconciler"]
    CONT --> RUN["Runtime"]
    RUN --> OBS["Status → IDP API"]
~~~

This **does not create two writers**, because the API only submits changes to the Git source while the controller performs all applies.

### 28.1. Another Valid Hybrid Pattern

GitOps owns the deployment spec; a CD API is used only to **observe, trigger sync, or pause/resume rollouts** within explicit field ownership bounds. Never let the API write the image directly while Git owns the image field.

### 28.2. Unacceptable Patterns

- Portal patches Kubernetes image directly while GitOps auto-syncs image from Git.
- CI deploys via native API while GitOps manages that same deployment.
- Two separate GitOps repos reconcile the same Kubernetes resource without an ownership split.
- An API backend holds its own desired store while GitOps self-heals toward a different state.

### 28.3. Migrating Authority from GitOps to an API Backend

Requires a formal migration/cutover:

1. Inventory ownership and active desired/observed revisions.
2. Prepare the API backend to assume state and equivalent policies.
3. Test in staging/canary at small scale.
4. Disable/freeze the old writer for target resources/fields per runbook.
5. Import/apply desired state into the new writer under concurrency guards.
6. Confirm observed state and health remain stable.
7. Switch catalog binding/executionMode and support owner.
8. Test rollback/cutback; retain audits and backups.
9. Retire the legacy path only afterward.

Never switch merely by flipping an <code>executionMode</code> dropdown in the portal.

## 29. Phased Onboarding Plan

### 29.1. Phase A — Inventory and Boundaries

- List services/environments currently deploying via CI, GitOps, or APIs.
- Document sources of truth, writers, controllers, native approvals, and owners.
- Reconcile cluster/namespace/project mappings from the catalog.
- Count manual deploy paths or shadow automations that could compete.
- Set developer experience and security baseline goals.

### 29.2. Phase B — Read-Only Federation

The IDP displays desired revisions, observed runtimes, artifact digests, backend health, native logs, and support links—**without enabling new write paths**. This low-risk phase validates mappings and status semantics.

### 29.3. Phase C — Typed Intents and Adapters

- Standardize DeploymentIntent, operations, and release/evidence refs.
- GitOps adapter opens PRs/changes in the exact repo/path.
- API adapter calls the exact backend binding within scope.
- Enforce per-component–environment identities/permissions.
- Ingest native statuses; handle timeouts/webhooks/reconciliation.
- Run contract and negative tests before production.

### 29.4. Phase D — Self-Service Pilot

Pick one service/staging environment with clear rollback. Enable deployment via the IDP while keeping existing execution authority. Validate statuses, logs, concurrent updates, policies, scopes, and UX. Expand gradually across risk classes.

### 29.5. Phase E — Production and Decommissioning Legacy Paths

Production requires artifact/evidence verification, approvals, progressive delivery, and incident routes. Retire legacy/manual writers only after the golden path is proven; retain Git/CI/CD history and rollback artifacts long enough.

### 29.6. Definition of Done for a Component–Environment

- [ ] Single authoritative writer owns desired image/config.
- [ ] Catalog binding and execution mode are accurate and backend reachable.
- [ ] Artifact digests/evidence/approvals are verified.
- [ ] API/PR path enforces permissions using real principals.
- [ ] Desired and observed revisions are tracked separately.
- [ ] Operation idempotency and concurrency are tested.
- [ ] Error diagnostics route to the right owner.
- [ ] Rollback/forward-fix runbooks exist.
- [ ] No bypasses remain from native CI/manual deploys.
- [ ] Developers know where to inspect status and get support.

## 30. Contract Test Suite for GitOps and Deployment APIs

| Test case | Expected outcome |
| --- | --- |
| Owner deploys own component to staging | Request accepted and routed to right backend binding |
| Other team's caller deploys to production | Denied at IDP and backend |
| IDP receives user-entered native admin URL | Rejected/ignored; never uses privileged token |
| Artifact supplies mutable tag only | Digest resolved/pinned or rejected |
| Artifact lacks trusted provenance | Release blocked |
| GitOps PR built on stale base commit | Rebase/revalidation required or conflict |
| Merged PR changes digest after approval | Admission/revalidation blocks |
| GitOps PR merged, CD not synced | Desired updated, observed Pending/Progressing |
| GitOps synced yet pod ImagePullBackOff | Not Ready; surfaces pull failure diagnostics |
| GitOps self-heal reverts manual patch | Detects writer conflict instead of loop-patching |
| API backend returns 202 | Operation Accepted, not reported runtime Ready |
| API dispatch times out after backend created job | Correlates/looks up before retrying |
| Retry with same idempotency key/payload | Same operation, no duplicate rollout |
| Same key with altered payload | Conflict |
| Concurrent requests to same env, different artifacts | Clear concurrency guard/supersession |
| Duplicate/delayed webhooks | No duplicates / no revision downgrades |
| Gen6 Ready arrives after Gen7 Progressing | Does not mark gen7 Ready |
| CD API unreachable | Unknown/Stale, no fake green |
| Runtime runs new D with old config P | Condition ConfigApplied=False/Unknown |
| Canary lacks sufficient metrics | Paused/Inconclusive, never Passed |
| Backend lacks cancel support | Capability error returned; never fakes Cancelled |
| Runtime principal lacks pull rights | Deployment blocked with permission fix guidance |
| Both GitOps and API write same image field | Architecture/test blocks dual writers |
| Rollback target has incompatible DB schema | Blocked/requires remediation plan |
| Rollback candidate targeted by GC | Protected by retention policy |
| Cross-tenant API scope | Backend denies without leaking sensitive config |
| Secret rotates without image change | Observes appropriate config/secret version update |
| Staging → prod promotion | Same digest if required by contract |
| Multi-platform artifact lacks evidence on one arch | Never marked fully verified |
| Schema/adapter version upgrade | Older clients within support window continue working |

### 30.1. Adapter Contract Tests

Every adapter must prove:

- **Capability discovery:** which actions/strategies the backend supports.
- **Intent mapping:** component/environment → exact native target.
- **Authorization:** never exceeds tenant/team/environment bounds.
- **Idempotency:** retries create no duplicates beyond documented bounds.
- **Status fidelity:** native phases → IDP phases preserve semantics.
- **Observed revision:** never fakes Ready without runtime evidence.
- **Diagnostic completeness:** accurate error codes, sources, and links.
- **Security:** rejects untrusted URLs, tokens, or events.
- **Concurrency:** never silently overwrites newer revisions.
- **Recovery:** dropped webhooks and timeouts reconcile cleanly.

### 30.2. End-to-End Test

From catalog component → source commit → trusted build digest D → release policy → GitOps change or API operation → observed runtime D+P → rollback candidate. Use real principals in a controlled staging environment and exercise negative paths.

## 31. Common Anti-Patterns

| Anti-pattern | Consequence | Replacement |
| --- | --- | --- |
| Forcing every service onto GitOps despite a strong CD API | Costly migration, awkward UX | Choose per operational contract |
| Building a new CD engine inside the IDP | Dual executors, diverging guardrails | Integrate existing backends |
| Portal patches GitOps-managed resources | Drift and writer tug-of-war | Write desired Git source |
| API calls cluster admin using user-supplied target | Confused deputy, privilege escalation | Verified catalog bindings |
| Treating Git merge as deployment Ready | False green | Observed runtime revisions |
| Treating HTTP 202 as deploy complete | False green | Operation tracking + health |
| Not separating app commit from GitOps config commit | Broken traceability | Source C + desired G |
| Using mutable tags as image identity | Production runs unknown bytes | Pin/verify digests |
| Rebuilding images for production deploys | Untested divergence from staging | Build once, promote |
| Sharing staging secrets/credentials with production | Privilege creep/leakage | Per-environment identities |
| API accepting arbitrary user-supplied scripts | Exposes executor internals/security | Typed intents + profiles |
| Enforcing policy solely inside the portal | Backend can be bypassed | Native admission/enforcement |
| GitOps auto-pruning everything indiscriminately | Risk of deleting stateful data | Resource-specific safety policies |
| Ignoring all drift to preserve manual hotfixes | Loses source of truth | Break-glass + reconciliation |
| API backend lacks history/observations | Weak audit/rollback | Revision/operation/evidence model |
| Blindly retrying PR/API creation on timeout | Duplicate executions | Correlation lookups |
| Stale events overwriting current status | Wrong Ready states | Generation/state guards |
| Not advertising backend capabilities | Broken features or misleading UX | Capability-aware self-service |
| Advancing canary to 100% without telemetry | Large outage blast radius | Pause/inconclusive policies |
| Rolling back purely by version tag | Unknown config/data state | Known-good digest+config |
| Giving every developer direct CD access | Bypasses change controls | Delegated identities/entitlements |
| Deleting native pipelines right when portal launches | Loses support/rollback paths | Phased onboarding/cutover |
| Counting only Deploy clicks | Misses real value | Lead time, Ready, recovery, feedback |

## 32. Operational Observability and Developer Experience

| Metric | Reference definition | Product impact |
| --- | --- | --- |
| **Request → desired accepted time** | Self-service request to desired recorded | IDP/approval latency |
| **Desired → observed Ready time** | Desired revision to current Ready | CD/runtime efficiency |
| **Time to first actionable failure** | Failure to reason/next action | Debuggability |
| **Git PR waiting time** | Wait for checks/approval/merge | GitOps friction |
| **API dispatch latency** | Accepted to native operation acknowledged | Adapter/backend speed |
| **Stale status rate** | % of projections past freshness window | Observation quality |
| **False Ready rate** | Portal claims Ready for wrong revision | Trustworthiness |
| **Writer conflict incidents** | Two systems attempting to mutate same field | Governance/design flaw |
| **Duplicate deployment rate** | Duplicate operations from retries/triggers | Idempotency |
| **Deployment success by backend/profile** | % of rollouts meeting contract | Golden path quality |
| **Rollback/forward-fix time** | Time to restore desired behavior | Reliability |
| **Policy denial clarity** | % of denials with reason/owner/next action | Self-resolution |
| **Artifact same-digest rate** | % of promotions keeping approved digest | Supply-chain consistency |
| **Cross-tool context switches** | Frequency of leaving portal for status | Integration quality |
| **Support tickets/100 deployments** | Manual assistance demand | Platform maturity |
| **Developer satisfaction** | Post-deploy/incident feedback | User value |

### 32.1. Contextual Segmentation

Segment by GitOps/API backend, environment, service class, criticality, rollout strategy, platform region, and tenant. Never compare approval-gated production against direct sandbox deploys and conclude production is "broken."

### 32.2. Attributing Metrics by Root Cause

Git PR waits belong to release governance; API adapter errors belong to IDP integration; CD health/reconcile issues belong to CD operators; image build/test failures belong to developers or CI owners. Dashboards must separate these to target fixes accurately.

### 32.3. Metrics Can Be Gamed

Improving time-to-Ready by stripping security checks or skipping runtime observations produces vanity metrics. Track **quality/evidence coverage, false-green incidents, and guardrail violations** alongside speed.

## 33. Practice Exercise: Choosing GitOps vs Deployment API for booking-api and reporting-job

**Context:** the organization is rolling out an IDP. <code>booking-api</code> runs on production Kubernetes with a GitOps controller and a protected deployment repo. <code>reporting-job</code> runs on a managed batch platform exposing a Deployment API with job revisions, status, rollback, and IAM. Both are built by existing CI into immutable OCI artifacts in a shared registry.

### 33.1. Task A — Selecting Models and Sources of Truth

1. Diagram both flows from portal to runtime for each component.
2. Specify who manages desired image/config and who confirms observed health.
3. Explain why booking-api must not receive direct Kubernetes patches.
4. Explain why reporting-job need not force a Git PR as its sole path.
5. Define a <code>DeploymentBinding</code> for each component/environment.
6. Specify the exact permissions the IDP integration principal needs for each backend.

### 33.2. Task B — Designing Requests and Outcomes

1. Write a DeploymentIntent for booking-api specifying digest D, production config P, and a rollout profile.
2. Design GitOps PR creation with correlation markers, branch checks, and approvals.
3. Describe the status when the PR merged yet observed digest remains D-old.
4. Design an HTTP POST for reporting-job via Deployment API with an idempotency key.
5. Distinguish native API operation Succeeded from batch job runtime health/execution status.
6. Design an error envelope when the target API lacks cancel support yet a developer clicks Cancel.

### 33.3. Task C — Permissions and Safety

1. Separate human identity, IDP integration identity, and CD execution identity.
2. Verify release eligibility/provenance/signature against exact artifact subjects.
3. Write a test where "caller supplies cluster admin URL" and verify expected denial.
4. Design config revision controls preventing an approval for D+P from deploying D+P2 outside scope.
5. Handle secret refs and workload pull identities per environment.
6. Define rollback when an older image is incompatible with the new database schema.

### 33.4. Task D — Incidents and Testing

1. GitOps sync fails pulling image: trace error source and owner.
2. API dispatch times out yet backend created the operation: how do you avoid duplicates?
3. A delayed gen6 Ready event arrives after gen7 Progressing: how is it handled?
4. Two requests promote two different digests to production: what is the conflict policy?
5. Select ten tests from the contract table to implement with real principals.
6. Choose five metrics assessing speed, reliability, and developer experience.

### 33.5. Reference Approach

**Booking API:** the IDP opens a PR/commit in the deployment GitOps repo, records change/revision IDs, and lets the GitOps controller reconcile; the portal never patches runtime. CI builds digest D once; the PR pins D+P, and merging does not equal Ready. The controller reports observed digest/config and health.

**Reporting job:** the IDP calls the Deployment API with a typed intent and scoped principal; the backend returns an operation ID. Deployment revision/health comes from the native API without pretending it is GitOps. Reconcile via idempotency/correlation before retrying.

**Security:** enforce ownership and environment authz in both IDP and backend; verify registry/provenance; reject raw cluster/tokens, plaintext secrets, and client-supplied <code>Ready=True</code>.

**Recovery:** GitOps rolls back via revert/new desired commit; API backend uses revision update/rollback operations. Both verify data/schema compatibility and confirm live runtime convergence.

**Metrics:** desired → Ready time, duplicate execution rate, stale status rate, writer conflict incidents, and developer satisfaction.

## 34. Self-Check Questions

**Question 1.** If the portal has a Deploy button, must the IDP hold a Kubernetes admin token?  
**Answer:** No. Delegate through GitOps/CD or an authoritative Deployment API with proper scopes.

**Question 2.** Do GitOps and Deployment APIs differ primarily in whether HTTP is used?  
**Answer:** No. The core difference is who owns desired state and who applies/reconciles it.

**Question 3.** Is it dangerous for the IDP to patch images directly when GitOps manages that field?  
**Answer:** Yes. Two competing writers can repeatedly overwrite each other.

**Question 4.** Does a merged Git PR mean production pods are running the new digest?  
**Answer:** No. Wait for CD/runtime observations.

**Question 5.** Does an API returning HTTP 202 mean rollout is complete?  
**Answer:** No. It means Accepted; track the operation and observed runtime.

**Question 6.** Does rebuilding from the same source commit for production guarantee the same artifact?  
**Answer:** No. Use the built/tested/verified digest and promote the exact artifact.

**Question 7.** Can an app use GitOps in staging and a Deployment API in production?  
**Answer:** Yes, provided each target has a single writer authority and consistent policy guarantees.

**Question 8.** Can a GitOps API offer a Sync command without becoming the desired-state source?  
**Answer:** Yes. Desired state stays in Git; Sync only triggers reconciliation.

**Question 9.** Does a one-shot deployment API automatically detect future drift?  
**Answer:** Not necessarily. Verify whether the backend runs continuous reconciliation and observation.

**Question 10.** If API dispatch times out, should it resend immediately to save time?  
**Answer:** No. The backend may have created the job; correlate/reconcile first.

**Question 11.** Can a user submit <code>deploymentReady=true</code> to skip status checks?  
**Answer:** No. Ready is an observed conclusion from authoritative systems.

**Question 12.** Does running the same digest in staging and production guarantee identical behavior?  
**Answer:** No. Config, secrets, traffic, data, and runtimes differ.

**Question 13.** Is rolling back to an older image always safe after database migrations?  
**Answer:** No. Assess compatibility and recovery plans.

**Question 14.** If a gen6 Ready event arrives after gen7 Progressing, can gen7 be marked Ready?  
**Answer:** No. Validate generation/operation/revision.

**Question 15.** Why record <code>lastObservedAt</code>?  
**Answer:** To know when state was last confirmed and detect stale projections.

**Question 16.** Does PR-based GitOps eliminate the need for runtime admission policies?  
**Answer:** No. PR checks do not replace enforcement at the target.

**Question 17.** Does a runtime pull identity need image push permissions?  
**Answer:** No. Pull-only scoped to required targets.

**Question 18.** Should canary traffic auto-expand when metrics are missing?  
**Answer:** No. Return Inconclusive/Paused or require review per policy.

**Question 19.** Does migrating writer authority from GitOps to an API require only changing a catalog field?  
**Answer:** No. Execute a full cutover: disable the old writer, import desired state, and verify convergence.

**Question 20.** When both GitOps and APIs emit status, does the portal become the runtime source of truth?  
**Answer:** No. The portal is a projection; true authority stays with the respective controllers/runtimes.

## 35. Reliable Integration Implementation Checklist

- [ ] Deployment authorities inventoried and classified for every component/environment.
- [ ] Single writer/field ownership defined with no competing write paths.
- [ ] Service catalog tracks DeploymentBindings, owners, and support routes.
- [ ] User-facing DeploymentIntents contain only typed refs and valid options.
- [ ] Artifacts pin digests; registry/provenance/test evidence are verified.
- [ ] Config revisions and secret references remain separate from image bytes.
- [ ] Authz enforced by caller, team, component, environment, action, and policy.
- [ ] IDP integration identity holds no excessive admin privileges.
- [ ] GitOps path creates PRs/commits preserving branch checks, approvals, and audits.
- [ ] API path enforces native operations, idempotency, correlation, and revision guards.
- [ ] Native backend/admission guardrails are never bypassed by the portal.
- [ ] Desired/effective/last-applied/observed states are modeled separately.
- [ ] Ready binds to exact digest/config/generation and runtime health.
- [ ] Webhooks are authenticated, deduplicated, stale-guarded, and paired with reconciliation.
- [ ] Backend capabilities are declared explicitly without faking cancel/rollback/canary.
- [ ] Canaries/rollouts enforce health analysis, pause/abort, and alerts.
- [ ] Rollbacks pick known-good artifact+config pairs and check data impact.
- [ ] Both GitOps sync and API execution have failure/timeout/incident runbooks.
- [ ] Direct backend bypass, cross-tenant, and concurrency tests are implemented.
- [ ] Phased onboarding/cutover preserves history and rollback artifacts.
- [ ] Metrics measure speed, status fidelity, duplicate writes, security, and DX.
- [ ] Developers are guided on viewing native logs, diffs, approvals, and next actions.
- [ ] STEP 4 write/readback completion does not equal expert QA or production readiness.

## 36. Summary

**Integrating GitOps or Deployment APIs based on the chosen operating model** is about **preserving coherent control authority** while giving developers a unified self-service experience. Under GitOps, the IDP submits changes to the **desired source** and lets the authoritative reconciler apply them. Under a Deployment API, the IDP sends **typed intents** to the organization's control plane, tracks native operations, and reads actual runtime status. In neither model should the portal turn into a competing executor merely to host a Deploy button.

What must remain inviolate: **one primary writer per field/target**, **immutable digest-identified artifacts**, **versioned releases/configs/policies**, **principal- and environment-scoped permissions**, **correlated/idempotent operations**, and **Ready proven by active runtime observation**. Merged Git commits and HTTP 202 Accepted responses are never proof of a successful rollout.

When the service catalog identifies exact backends and owners, templates standardize the path, IDP APIs hide vendor complexity while preserving native diagnostics, and CI/CD/GitOps retain guardrails and sources of truth, an **Internal Developer Platform operated as an internal product** supports diverse operating models without trading away auditability, recoverability, or safety. Developers see one clean journey; the platform preserves the clear responsibility boundaries that make software delivery reliable.

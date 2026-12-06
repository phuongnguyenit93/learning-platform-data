# Representing Strategies as Stages with Clear Inputs and Transition Conditions

## 1. Why Should a Deployment Strategy Be Represented as Stages?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary in terms of downtime, resources, and risk level; they also practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud.

A CI/CD pipeline should not merely be a list of sequentially executed commands. It needs to represent a release as a stateful workflow with inputs, outputs, and transition conditions. Each stage must answer four questions:

1. **What are the inputs?** Which artifact, source revision, configuration, environment, test data, or evidence is used?
2. **What does the stage do?** Build, test, scan, update desired state, deploy, shift traffic, or observe?
3. **What are the outputs?** An immutable artifact, report, rollout status, configuration revision, or gate decision?
4. **What conditions allow moving forward?** What are the PASS, FAIL, WAIT, timeout conditions, and actions when criteria are not met?

Without clear definitions, a pipeline can deploy the wrong artifact, promote before gathering sufficient observation samples, run migrations multiple times, or report success before the system is actually serving traffic.

**CI/CD** orchestrates the verification, creation, and release of artifacts. **GitOps** manages the desired state of an environment through version control and a controller that continuously reconciles the actual state against the declared state. They can work together within the same workflow: CI produces a verified artifact, CD creates a promotion request, the GitOps controller reconciles the desired state, and gates confirm that the rollout is complete.

After this lesson, learners will be able to:

1. Model a release as a state machine or a directed acyclic graph (DAG).
2. Define inputs, actions, outputs, and exit criteria for each stage.
3. Distinguish between CI, CD orchestration, and GitOps reconciliation.
4. Promote the same artifact digest across multiple environments.
5. Represent Recreate, Rolling Update, Blue-Green, and Canary as gated rollout branches.
6. Design PASS, FAIL, WAIT, SKIP, pause, and cancel states.
7. Handle retries, idempotency, concurrency, and release supersession.
8. Connect GitOps desired state, drift detection, reconciliation, and rollback.
9. Store an auditable release record from source commit to runtime.

## 2. Stage Contract: The Contract of a Stage

A stage is a unit of work with defined boundaries and outcomes. An arbitrary long shell script or workflow job should not be considered a complete stage if its inputs and exit criteria are unknown.

### 2.1. Four Parts of a Stage Contract

| Part | Content to Define | Example |
|---|---|---|
| Input | Data and versions required before running | Commit SHA, image digest, environment, test report |
| Action | Work performed by the stage | Build image, run contract tests, update manifest |
| Output | Results that can be stored and passed to subsequent stages | Image digest, report ID, Git commit, rollout ID |
| Exit criteria | Conditions for the stage to finish and transition state | All required tests PASS, targets healthy, sufficient samples |

In addition to these four main parts, a stage needs an owner, timeout, retry policy, execution permissions, and audit evidence.

### 2.2. Example Build Stage Contract

- **Input:** reviewed source commit, dependency lockfile, build configuration, and toolchain version.
- **Action:** build the package/container according to the defined procedure.
- **Output:** image digest, build metadata, SBOM, and provenance/attestation if required by policy.
- **Exit criteria:** build succeeds, artifact is stored in a trusted registry, and the digest is retrievable.
- **Failure action:** mark the stage FAILED, retain logs, and do not create a promotion request.

The subsequent stage must receive the digest as input. It should not rebuild the source under a different tag and assume the artifact is equivalent.

### 2.3. Stages Must Not Depend on Implicit State

A reliable stage does not rely on:

- A mutable tag pointing to some image.
- Temporary files created by another runner that are not persisted as artifacts.
- Undeclared environment variables.
- Someone remembering to click a button or run a manual command.
- A cluster being in some assumed state without a snapshot or check.
- Arbitrary ordering of two jobs running in parallel.

Every dependency must be declared and versioned or verified immediately before use.

## 3. State Machines and DAGs in CI/CD

### 3.1. State Machine Representing Release States

A state machine defines the valid states and the events that allow transitions between them. For example:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validating: change submitted
    Validating --> Built: required checks pass
    Validating --> Rejected: validation fails
    Built --> Verified: artifact and security verified
    Verified --> ReadyForPromotion: release approved
    ReadyForPromotion --> Reconciling: desired state updated
    Reconciling --> Deploying: controller observes revision
    Deploying --> Observing: candidate healthy
    Deploying --> Paused: health or telemetry uncertain
    Observing --> Promoting: guardrails pass
    Observing --> Paused: sample insufficient
    Observing --> Aborted: hard guardrail violated
    Paused --> Observing: evidence recovered
    Paused --> Aborted: timeout or operator decision
    Promoting --> PostDeploy: target scope reached
    PostDeploy --> Completed: stability and business gates pass
    PostDeploy --> Rollback: post-deploy gate fails
    Aborted --> [*]
    Rollback --> [*]
    Completed --> [*]
    Rejected --> [*]
~~~

State names are examples. Organizations may use different names, but must clearly distinguish between "deploy requested," "controller observed desired state," "Pod Ready," "traffic shifted," and "release verified successful."

### 3.2. DAG Representing Dependencies Between Tasks

A DAG describes which stages can run in parallel and which stages must wait for others. For example, unit tests and security scans can run in parallel after source validation. Integration tests require the artifact build to finish. Promotion requires all mandatory gates to pass.

~~~mermaid
flowchart TD
    A["Source revision accepted"] --> B["Lint and unit tests"]
    A --> C["Dependency and secret scan"]
    A --> D["Build immutable artifact"]
    D --> E["Image scan and provenance"]
    D --> F["Integration and contract tests"]
    B --> G{"Required checks pass?"}
    C --> G
    E --> G
    F --> G
    G -->|No| X["Reject release"]
    G -->|Yes| H["Create promotion request"]
    H --> I["Update GitOps desired state"]
    I --> J["Wait for reconciliation"]
    J --> K["Deployment and health gates"]
    K --> L["Progressive traffic rollout"]
    L --> M["Post-deployment verification"]
    M --> N["Release complete"]
~~~

A DAG helps optimize duration by running independent tasks in parallel. A state machine helps manage state and decisions. A real-world pipeline typically combines both.

### 3.3. Do Not Equate Stage Completion with Release Completion

For example:

- A job that successfully updates the GitOps repository only proves that a commit was created.
- A successful GitOps controller sync only proves that the desired state was applied according to the controller.
- A Kubernetes Deployment reaching Available only proves that the Deployment's availability condition was met.
- A Canary analysis PASS only proves that metrics within the defined window met thresholds.
- Release Completed requires rollout scope, health, and post-deployment business gates all to pass.

Each state represents different evidence. The pipeline must wait for the exact state required by the release objective.

## 4. Defining Common Inputs for a Release

A release manifest or release record must contain enough information so that subsequent stages do not have to guess.

### 4.1. Source and Artifact Identification

- Service name.
- Source repository and commit SHA.
- Pull request/change reference.
- Build ID.
- Image/package name.
- Immutable image digest.
- SBOM and provenance/attestation reference.
- Test report and security scan reference.
- Release version or release ID.

The source commit identifies the source code. The artifact digest identifies the exact binary/container being released. These two identifiers must be linked to prove that the artifact was built from the verified source.

### 4.2. Environment and Rollout Identification

- Target environment: dev, integration, staging, or production.
- Cluster, namespace, region, or account.
- Desired-state repository and path.
- Strategy: Recreate, Rolling Update, Blue-Green, or Canary.
- Initial scope/replicas/traffic percentage.
- Stable release or previous revision.
- Config/secret references.
- Health check and observability query references.
- Timeout, sample size, and threshold policy.
- Rollback/forward-fix plan.

Do not store secret values directly in the release manifest. Reference only a secret manager or a protected Secret resource.

### 4.3. Data Change Identification

If the release includes database, event, or session changes, declare:

- Migration IDs.
- Schema compatibility result.
- Backfill job/version, if any.
- Event/API contract version.
- Session format compatibility.
- Data integrity checks.
- Rollback compatibility notes.

These fields help the promotion stage determine whether the release requires a migration gate, consumer-first rollout, or compatibility window.

## 5. Pre-Deployment Stages: From Change to Releasable Artifact

### 5.1. Change Validation

**Input:** source commit, pull request metadata, repository policy.

**Action:**

- Verify branch and commit policies.
- Run lint, formatting checks, and static analysis.
- Verify required reviews.
- Confirm the change has an owner.
- Detect secrets or out-of-scope files.
- Classify API, schema, config, and infrastructure changes.

**Output:** validation report linked to the commit SHA.

**Exit criteria:** all required checks pass and the source revision is accepted. If it fails, stop before building or prevent the artifact from proceeding.

### 5.2. Build Immutable Artifact

**Input:** commit SHA, dependency lock, build toolchain, and build parameters.

**Action:**

- Build the package or container.
- Attach source/build metadata.
- Generate an SBOM.
- Generate provenance/attestation if required by policy.
- Push the artifact to the registry.
- Record the digest.

**Output:** artifact digest and build evidence.

**Exit criteria:** the artifact exists, the digest is readable, and the metadata links accurately to the source revision.

Do not use a tag like `latest` as the sole identifier. Tags can change; digests identify specific content.

### 5.3. Test and Verify Artifact

**Input:** artifact digest, test suite, test environment.

**Action:**

- Run unit, component, integration, and contract tests.
- Check image/dependency vulnerabilities.
- Verify signatures and provenance.
- Validate Kubernetes manifests or IaC.
- Run performance/resilience tests per risk policy.
- Test migrations and mixed-version compatibility if applicable.

**Output:** test reports, scan reports, and verification result.

**Exit criteria:** all hard gates pass; advisory findings are recorded. Tests must be tied to the promoted digest, not just the source branch.

### 5.4. Staging Promotion

**Input:** verified digest, staging config, deployment strategy, and test evidence.

**Action:**

- Update staging desired state.
- Wait for GitOps reconciliation or CD deployment.
- Wait for startup/readiness/backend registration.
- Run smoke and end-to-end tests.
- Observe health and resource usage.
- Verify migration/data contracts in an equivalent environment.

**Output:** staging release record and evidence.

**Exit criteria:** staging gates pass. If the artifact needs fixes, create a new build and re-run required gates; do not modify a signed artifact after testing.

## 6. Promotion Across Environments

Promotion is the act of advancing the same verified artifact to the next environment or traffic scope.

### 6.1. Build Once, Promote Many

A key principle is to build an artifact once and promote the same digest across environments. Environment configurations may differ, but the released binary must remain identical.

For example:

| Environment | Artifact Digest | Config | Result |
|---|---|---|---|
| Integration | sha256:abc... | integration values | PASS |
| Staging | sha256:abc... | staging values | PASS |
| Production | sha256:abc... | production references | Awaiting gate |

If staging and production use different digests, staging evidence no longer directly proves the production artifact.

### 6.2. Environment-Specific Configuration

Configurations that can vary by environment:

- Database/cache endpoints.
- Secret references.
- Replicas and resource limits.
- Feature flags.
- Ingress hostnames.
- Network policies.
- Autoscaling.
- Observability destinations.

Configurations must be validated against schemas and policies. Do not build a separate image just because database endpoints differ; inject configuration through controlled mechanisms.

### 6.3. Promotion Does Not Mean Copying All State

Some state must not be copied verbatim from staging to production:

- Secrets and credentials.
- Database data.
- Tenant configurations.
- Traffic weights.
- IAM permissions.
- Production-only feature flags.
- External integration keys.

Promotion carries the artifact, manifest version, and evidence; the target environment applies its own configuration and permissions.

## 7. CI, CD Orchestration, and GitOps Reconciliation

### 7.1. Continuous Integration

CI responds when source changes:

- Validate source.
- Build artifact.
- Run tests.
- Scan security/dependencies.
- Generate metadata and evidence.
- Publish immutable artifact.

CI should not arbitrarily modify production desired state when a commit has not passed promotion policies.

### 7.2. Continuous Delivery/Deployment

CD orchestration coordinates the release:

- Select the verified artifact.
- Determine the environment and strategy.
- Create a promotion request.
- Wait for approval if required by policy.
- Update desired state or invoke the deployment controller.
- Monitor the rollout and quality gates.
- Promote, pause, or abort.

Continuous Delivery may pause before production to wait for approval. Continuous Deployment automatically promotes when all policy gates pass. Terminology may vary across organizations; what matters is defining who or which system is authorized to approve environment changes.

### 7.3. GitOps Reconciliation

In GitOps, a repository stores the desired state. A controller in the cluster watches revisions and reconciles actual resources to converge on the desired state.

Typical flow:

1. CI builds and verifies the image digest.
2. CD opens a pull request updating the digest or environment manifest.
3. Reviewers or policy gates approve the change.
4. The commit is merged into the desired-state repository.
5. The GitOps controller detects the new revision.
6. The controller syncs resources according to policy.
7. Kubernetes controllers create/replace Pods.
8. Health and rollout gates check runtime state.
9. The release record logs the applied revision.

A GitOps controller does not replace health gates. A successful sync does not automatically prove traffic and business logic are stable.

### 7.4. Separating Source Repositories and Desired-State Repositories

You can use:

- One repository containing application source.
- A separate repository or directory containing environment manifests.
- An artifact registry storing images.
- A GitOps controller watching desired state.

Separation helps control permissions and reviews. Two repositories are not strictly mandatory; a monorepo can also apply GitOps if ownership, paths, and promotion policies are clear.

### 7.5. Drift Detection and Self-Healing

Drift occurs when cluster state differs from the stored desired state. For example, someone edits the replica count directly in the cluster while Git still declares the old value.

The GitOps controller can:

- Detect drift.
- Alert.
- Reconcile to restore the desired state.
- Require operators to update Git if the change was intentional.

If a break-glass change is made directly to the cluster, it must be recorded and synced back to the desired-state repository per procedure. Otherwise, the controller may overwrite that change.

## 8. Representing Rollout Strategies as Gated Stages

A strategy can be modeled as a sub-workflow. Common stages such as build, verify, and release recording are reused; only the deploy/traffic portions differ.

### 8.1. Recreate

**Input:** verified digest, config revision, maintenance/downtime plan, capacity, and compatibility evidence.

**Stages:**

1. Preflight: confirm artifact, config, migration, and downtime.
2. Stop old: stop the old version on schedule.
3. Deploy new: create new instances.
4. Startup/warm-up: wait for startup and readiness.
5. Register: wait for endpoints/backends to become healthy.
6. Smoke: verify basic requests.
7. Open traffic: open production traffic.
8. Observe: monitor health and business metrics.

**Transition gate:** do not open traffic until new instances are Ready, backends are registered, and smoke tests pass. If it fails, restore old instances/config per the runbook.

### 8.2. Rolling Update

**Input:** verified digest, rollout parameters, capacity, mixed-version compatibility.

**Stages:**

1. Preflight: check maxSurge/maxUnavailable and schema compatibility.
2. Create batch: create candidate Pods.
3. Warm-up: wait for startup/readiness.
4. Endpoint update: confirm candidates are eligible to receive traffic.
5. Observe batch: check errors/latency/resources.
6. Retire old batch: drain old Pods.
7. Repeat: proceed to the next batch.
8. Verify: confirm all replicas run the new digest.

**Transition gate:** each batch advances only when new Pods are healthy, capacity is sufficient, and metrics are within thresholds. On failure, pause rollout; roll back to the previous revision if compatible.

### 8.3. Blue-Green

**Input:** stable pool, candidate digest, route policy, extra capacity, and data/session compatibility.

**Stages:**

1. Deploy Green alongside Blue.
2. Warm up and register Green.
3. Run synthetic smoke tests on Green.
4. Shift a small portion of test traffic if allowed by policy.
5. Verify health and business metrics.
6. Cut over routes to Green.
7. Observe stability window.
8. Keep Blue during the rollback window.
9. Close release and clean up Blue per retention policy.

**Transition gate:** do not cut over when Green is unhealthy or lacks capacity. If errors occur after cutover, route back to Blue if Blue is still healthy and compatible with current data state.

### 8.4. Canary

**Input:** stable/candidate pools, cohort/weight policy, baseline, minimum sample, and guardrails.

**Stages:**

1. Deploy candidate.
2. Warm up and verify target health.
3. Run synthetic tests.
4. Expose candidate to a small cohort or percentage.
5. Collect metrics until sufficient samples are gathered.
6. Canary analysis.
7. Promote to the next traffic step or pause/abort.
8. Repeat up to 100% per policy.
9. Post-deployment stability check.

**Transition gate:** each step requires sufficient samples, duration, and business/reliability guardrails. If telemetry is missing, the result is WAIT; if hard thresholds are violated, abort or return traffic to stable.

### 8.5. Stage and Transition Comparison Table

| Strategy | Progression Unit | Critical Gate | Failure Action |
|---|---|---|---|
| Recreate | Entire instance/service | New instance Ready and smoke passes | Rebuild old instances or keep traffic closed |
| Rolling Update | Pod batch by batch | Batch health, capacity, and compatibility | Pause/undo rollout |
| Blue-Green | Pool and route cutover | Green healthy, registered, synthetic passes | Route back to Blue |
| Canary | Cohort/traffic percentage | Sample size, metrics, and business guardrails | Weight to 0, pause, or abort |

## 9. Transition Conditions: Writing Clear Transition Criteria

A stage may only transition when sufficient evidence is present. Conditions should be specific, verifiable, and unambiguous.

### 9.1. Example Transition Conditions

| State Transition | Minimum Condition |
|---|---|
| Source accepted → Build | Review and required source checks pass |
| Build → Verify | Artifact digest exists and is linked to the commit |
| Verify → Promotion request | Tests, scans, provenance, and policy pass |
| Promotion request → Reconcile | Approvals and environment policies pass |
| Reconcile → Deploy observed | Controller has applied the exact desired-state revision |
| Deploy → Candidate ready | Startup, warm-up, readiness, and backend health pass |
| Candidate ready → Traffic | Smoke tests and routing policy are correct |
| Canary step → Next step | Minimum sample, window, and guardrails pass |
| Traffic complete → Release complete | Stability, business, and data checks pass |

### 9.2. Conditions Must Include Sample Size and Time Window

A condition such as "error rate less than 1%" is insufficient. It is necessary to specify:

- Error rate of which route/version.
- Compared against which baseline.
- Measured over what duration.
- Minimum number of requests required.
- Which error types are counted.
- Whether the telemetry query has fresh data.
- What to do if traffic is low.

For example: a candidate is promoted only when there are at least N requests on critical routes within window T, error rate is below threshold, and p95 latency does not exceed guardrails compared to stable. N and T should be chosen by the service owner based on traffic and SLOs.

### 9.3. WAIT Must Be a First-Class State

WAIT is used when:

- Canary does not yet have enough samples.
- Targets are still registering with the load balancer.
- Warm-up is not yet complete.
- The GitOps controller has not yet reconciled.
- The telemetry backend is experiencing an interruption.
- A migration or backfill is in progress.

WAIT requires a timeout and an owner. When the timeout expires, it must produce a clear decision: continue waiting under control, pause, fail, or require operator intervention. Never automatically turn WAIT into PASS.

### 9.4. SKIP Requires a Reason

A gate may be SKIPPED when it does not apply based on declared metadata—for example, if a release has no database migration, the migration stage is marked not applicable. The reason and conditions causing the gate to be skipped must be recorded.

Do not SKIP because a stage failed, lacked data, or the pipeline wanted to finish faster.

## 10. Idempotency, Retries, and Concurrency

### 10.1. Retries Must Not Duplicate Side Effects

A pipeline may retry due to runner disconnection or timeout. If a stage has partially executed, retries must know how to recognize the previous state.

For example:

- Builds might create duplicate artifacts; use build ID/digest to identify them.
- A GitOps PR may already have been created; check the branch/commit before creating another.
- Migrations need a ledger and lock so they do not run concurrently or apply twice.
- Traffic promotion needs to record the current weight and release ID.
- Notification/audit events need an idempotency key.

An operation invoked again with the same inputs should not create an invalid state or duplicate side effects.

### 10.2. Timeouts Do Not Mean the Operation Failed

If an API route update times out, the operation may have been applied while the response was lost. Before retrying, read the actual state and identify the operation ID or revision.

Similarly, a CD job may time out while the GitOps controller is still reconciling. Do not create a second promotion commit without checking whether the desired state has already been updated.

### 10.3. Preventing Two Releases from Contending for the Same Environment

Two pipelines may simultaneously promote a service to production. If they run concurrently:

- Release B might overwrite release A's desired state.
- One pipeline might observe metrics belonging to the other candidate.
- A's rollback might accidentally revert B to an older version.
- Migrations or route policies might execute out of order.

A concurrency policy per service/environment is required:

- Serialize promotions for the same service/environment.
- Use release IDs and desired-state revisions.
- Cancel or supersede older releases per policy.
- Use locks/leases with timeouts when necessary.
- Verify the expected revision before writing.
- Prevent an older release's rollback from overwriting a newer release.

### 10.4. Bounded Retries and Backoff

Retries should have:

- A maximum attempt count.
- Exponential backoff and jitter.
- Per-attempt timeouts.
- Classification of retryable vs. non-retryable errors.
- Alerts on retry exhaustion.
- Evidence for every attempt.

Configuration, permission, or compatibility errors generally do not resolve on retry. Retrying continuously only adds load and complicates investigation.

## 11. GitOps Promotion Workflow

### 11.1. Promotion Flow via Git

A common implementation:

1. CI generates the artifact digest and evidence.
2. CD creates a pull request in the desired-state repository to update the image digest.
3. The PR includes release ID, source commit, test references, and config changes.
4. Policies check environment, approvals, and compatibility.
5. The PR is merged.
6. The GitOps controller observes the new commit.
7. The controller reconciles resources.
8. The rollout controller creates Pods and updates status.
9. CD/observer waits for health, traffic, and business gates.
10. The release record is marked complete.

This is the GitOps pull model: the cluster controller pulls desired state from the repository. The pipeline does not necessarily need direct write permissions to the Kubernetes API.

### 11.2. Example Desired-State Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 6
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        release: rel-2026-11-30-042
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
~~~

This manifest illustrates attaching release metadata and using an image digest. In a real environment, add probes, resource limits, security context, ServiceAccount, config references, strategy, and required policies.

### 11.3. Reconciliation Gate

CD should not mark the deploy stage successful immediately upon PR merge. It must confirm:

- The GitOps controller has observed the exact revision.
- Sync/reconciliation has no errors.
- Desired and live resource states have converged per policy.
- The Deployment has progressed.
- Pods with the exact digest are Ready.
- Endpoint/target registration has succeeded.
- Smoke tests and health gates pass.

If the controller reports degraded or a sync error, the stage must be FAILED or WAIT depending on the cause, never automatically marked PASS.

### 11.4. Drift and Manual Changes

If someone modifies the cluster directly, the GitOps controller can detect drift and self-correct. The pipeline needs to know the difference between:

- Unauthorized drift: alert and reconcile back to desired state.
- Break-glass: emergency change with an owner, expiration, and audit.
- Valid desired change: must be committed to the repository.

After break-glass, update the desired state to avoid the controller reverting changes that need to be kept.

## 12. Managing Configs and Secrets in the Pipeline

Configurations need to be versioned, but secret values must not be placed in standard Git.

A config validation stage can verify:

- Schema and required keys.
- References to the secret manager.
- Environment-specific values.
- Resource/replica bounds.
- Feature flag defaults.
- Routes and health checks.
- Compatibility between config and image.

Secrets are referenced via an external secret controller, sealed/encrypted secret mechanism, or Kubernetes Secret with proper protection procedures. The pipeline only needs to verify references and access permissions, without printing secrets to logs.

If configs change, determine whether Pods need restarting or if the application supports reloading. An updated ConfigMap/Secret does not mean every process has loaded the new values.

## 13. Rollback and Roll-Forward as Release Transitions

Rollback is an intentional state branch, not an arbitrary command run after a pipeline fails.

### 13.1. Rollback Transition

A rollback stage requires:

- Current release and previous stable release.
- Target desired-state revision or route policy.
- Compatibility evidence.
- Target backend capacity.
- Data/event/session state.
- Drain and connection plan.
- Post-rollback health/business verification.

In GitOps, a rollback can be a revert commit or a new commit pointing to the previous image digest. The controller will reconcile that desired state. Do not rewrite history or edit merged commits.

### 13.2. Roll-Forward Transition

If schemas/data have changed and the old binary is incompatible, the pipeline can transition to fix-forward:

1. Hold or isolate the candidate.
2. Create a source change fixing the bug.
3. Build a new artifact.
4. Re-run tests, scans, and compatibility gates.
5. Promote the fixed artifact.
6. Reconcile desired state.
7. Verify runtime and business gates.

Roll-forward is a new release with its own traceability, not patching a running image without an artifact.

### 13.3. Do Not Automatically Roll Back Every Error

Some errors require pausing to investigate rather than immediate rollback:

- Telemetry data loss.
- Insufficient Canary samples.
- External dependency experiencing an incident.
- Candidate not yet warmed up.
- GitOps controller has not yet reconciled.
- Stable backend lacks capacity.

Some errors require an immediate hard abort:

- Data leak or authorization failure.
- Severe corruption or transaction discrepancy.
- Invalid artifact provenance.
- Hard SLO/business guardrail violated.

Policies must distinguish WAIT, pause, abort, and rollback based on the certainty of evidence.

## 14. Observability and Release Evidence Across Stages

Each stage must emit evidence that can be linked to the release ID.

| Stage | Evidence to Store |
|---|---|
| Source validation | Commit SHA, PR review, required check report |
| Build | Build ID, toolchain, image digest, SBOM |
| Verification | Test report, scan report, signature/provenance |
| Promotion | Environment, desired-state commit, approver |
| Reconciliation | Controller revision, sync status, live resource status |
| Deployment | Replica status, Pod digest, readiness, target health |
| Traffic | Route weight, candidate request count, cohort |
| Canary | Query range, sample size, baseline, analysis result |
| Post-deploy | Stability window, business metrics, data reconciliation |
| Rollback | Target revision, action, health result, incident reference |

### 14.1. Logs and Metrics Need Release Context

Attach release ID, service, environment, artifact digest, or version to logs/traces/metrics with reasonable cardinality. Do not use user IDs, session IDs, or raw tokens as metric labels.

Track:

- Duration of each stage.
- Stage failure/retry rate.
- Time from commit to artifact.
- Time from promotion to serving.
- Reconciliation lag.
- Time-to-ready and time-to-first-request.
- Canary sample size and gate results.
- Rollback frequency and recovery duration.

### 14.2. Gates Must Verify Telemetry Quality

If Prometheus or the telemetry system loses connectivity, an empty query does not mean a zero error rate. The analysis stage must verify whether the data is fresh, has sufficient samples, and belongs to the correct release.

Missing critical evidence should transition to WAIT or FAIL per policy.

## 15. Example Pipeline Description Using Stage Contracts

A conceptual pipeline definition:

~~~yaml
releasePipeline:
  service: orders-api
  strategy: canary
  artifact:
    sourceCommit: abcdef123456
    imageDigest: sha256:APPROVED_DIGEST
  stages:
    - id: validate-source
      input:
        - sourceCommit
        - pullRequest
      action: run-required-checks
      output:
        - validationReport
      transition:
        pass: build
        fail: rejected

    - id: build
      input:
        - sourceCommit
        - dependencyLock
      action: build-and-publish
      output:
        - imageDigest
        - sbom
      transition:
        pass: verify-artifact
        fail: rejected

    - id: verify-artifact
      input:
        - imageDigest
        - testPolicy
      action: test-scan-and-attest
      output:
        - verificationEvidence
      transition:
        pass: staging-promotion
        fail: rejected

    - id: canary
      input:
        - imageDigest
        - baseline
        - guardrails
        - minimumSample
      action: deploy-and-analyze
      output:
        - rolloutRevision
        - canaryReport
      transition:
        pass: promote
        wait: hold
        fail: abort

    - id: post-deployment
      input:
        - releaseId
        - businessSlo
      action: observe-and-reconcile
      output:
        - releaseEvidence
      transition:
        pass: completed
        fail: rollback-or-fix-forward
~~~

This is an illustrative schema, not a standard YAML format for GitHub Actions, GitLab CI, Argo CD, or Flux. In a real pipeline, each action needs its own implementation, timeout, permissions, retries, and evidence storage mechanism.

### 15.1. What Is Missing If There Are Only Stage Names?

A pipeline is not clear enough if it only has:

~~~text
build
test
deploy
monitor
~~~

Inputs, outputs, and exit criteria must be added, for example:

~~~text
deploy-candidate
  input:
    imageDigest
    environment
    strategyParameters
    previousRelease
  action:
    updateDesiredState
    waitForReconciliation
    waitForReadiness
  output:
    desiredStateRevision
    rolloutId
    targetHealthEvidence
  exit:
    correctDigestIsServing
    backendHealthPass
    smokeTestPass
  onFail:
    pauseAndCollectEvidence
~~~

As a result, operators know what the stage is waiting for, where the failure occurred, and from which step it can resume.

## 16. Hands-On Exercise: Modeling CI/CD and GitOps for orders-api

### Objective

Design a Canary release pipeline for orders-api. The pipeline must build an immutable artifact, promote through staging and production, update GitOps desired state, wait for reconciliation, and increase traffic only when gates pass.

### Preparation

- Source repository containing the orders-api application.
- CI runner and test artifact registry.
- Kubernetes cluster or equivalent environment.
- GitOps desired-state repository.
- GitOps controller such as Argo CD, Flux, or an equivalent solution.
- Stable and candidate Deployments/Services.
- Metrics dashboard distinguishing releases.
- Test suite and synthetic checkout.
- Sample release record.

### Step 1 — Define the Release Contract

Declare:

- Service and source commit.
- Build ID and image digest.
- Canary strategy.
- Target environment.
- Desired-state path.
- Stable release.
- Traffic steps and sample window.
- Health/business guardrails.
- Rollback revision and owner.

Ensure secrets are only references and do not appear in the file.

### Step 2 — Create CI Stages

1. Validate source and reviews.
2. Run lint/unit tests.
3. Build the image once.
4. Record the image digest.
5. Generate SBOM/provenance per policy.
6. Run image/dependency scans.
7. Run integration and contract tests.
8. Store reports linked to the digest.

Try making a test fail and confirm the pipeline does not create a promotion request.

### Step 3 — Staging Promotion

1. Update staging desired state with the verified digest.
2. Create a PR or commit.
3. Merge per policy.
4. Wait for GitOps controller reconciliation.
5. Confirm Pods are running the exact digest.
6. Wait for readiness and target health.
7. Run smoke/E2E tests.
8. Record staging evidence.

Do not rebuild the image for staging.

### Step 4 — Production Promotion

1. Create a promotion request for the exact staging digest.
2. Verify production config and secret references.
3. Wait for approval if required by risk policy.
4. Update production desired state.
5. Wait for controller reconciliation.
6. Deploy candidate without opening live traffic yet.
7. Run synthetic tests.
8. Verify candidate health.

### Step 5 — Canary State Transitions

Simulate these states:

- Candidate Ready but no traffic yet: WAIT.
- 1% traffic and insufficient samples: WAIT.
- Sufficient samples, guardrails pass: PASS and promote to 5%.
- Error rate exceeds hard threshold: FAIL and abort.
- Telemetry data loss: WAIT/FAIL per policy.
- Stable lacks capacity: hold at current step, do not promote.

Clearly record the input, evidence, and action for each state transition.

### Step 6 — GitOps Rollback

1. After candidate receives traffic, simulate an error.
2. Pause promotion.
3. Verify stable is still healthy and has sufficient capacity.
4. Create a desired-state commit pointing back to the stable digest or adjust route weights back to stable.
5. Wait for GitOps reconciliation.
6. Verify traffic and business metrics.
7. Save rollback evidence and incident reference.

If schemas or events changed, determine whether stable is compatible before routing back.

### Stage Contract Recording Table

| Stage | Input | Output | Exit Criteria | Result |
|---|---|---|---|---|
| Validate source |  |  |  |  |
| Build artifact |  |  |  |  |
| Verify artifact |  |  |  |  |
| Promote staging |  |  |  |  |
| Reconcile staging |  |  |  |  |
| Promote production |  |  |  |  |
| Canary |  |  |  |  |
| Post-deployment |  |  |  |  |
| Rollback |  |  |  |  |

### Analysis Questions

- Why must build and deploy use the same artifact digest?
- How do CI, CD orchestration, and GitOps reconciliation differ?
- Why does merging a PR not prove the release is serving?
- How do you distinguish WAIT from FAIL?
- If the GitOps controller has synced but Pods are not Ready yet, which stage has not been met?
- How do you prevent two concurrent releases from overwriting desired state?
- What kind of idempotency is needed when retrying a promotion request?
- When rolling back, why must schema/event/session compatibility be checked?
- When should a pipeline pause rather than automatically roll back?
- What evidence does a release record need for auditing?

### Completion Criteria

- A state machine or DAG exists showing the stages.
- Each stage has inputs, actions, outputs, and exit criteria.
- CI builds a single immutable artifact digest.
- The same digest is promoted through staging and production.
- The GitOps controller reconciles desired state and is verified.
- Canary has WAIT/PASS/FAIL and a minimum sample.
- A concurrency/idempotency policy is in place.
- A clear rollback or roll-forward branch exists.
- The release record links source, artifact, environment, gates, and evidence.

## 17. Stage-Contract Pipeline Design Checklist

- [ ] Release has a unique ID and is linked to the source commit.
- [ ] Artifact has an immutable digest.
- [ ] Each stage has declared inputs.
- [ ] Each stage has clear actions and execution permissions.
- [ ] Each stage has traceable outputs/evidence.
- [ ] Exit criteria have thresholds and timeouts.
- [ ] PASS, FAIL, WAIT, and SKIP have distinct semantics.
- [ ] WAIT does not automatically become PASS when timeout expires.
- [ ] DAG runs only independent stages in parallel.
- [ ] State machine has valid transitions and failure branches.
- [ ] CI builds/tests/scans the artifact once.
- [ ] CD promotes the same digest across environments.
- [ ] Environment configs are validated separately.
- [ ] GitOps desired state is reviewed/versioned.
- [ ] Reconciliation is verified before marking deployment complete.
- [ ] Runtime readiness, backend registration, and traffic are gated.
- [ ] Recreate/Rolling/Blue-Green/Canary have appropriate sub-workflows.
- [ ] Canary has a baseline, minimum sample, and guardrails.
- [ ] Retries have bounds, backoff, and idempotency.
- [ ] Promotions for the same service/environment are serialized or have concurrency control.
- [ ] Secrets are referenced only through protected mechanisms.
- [ ] Drift and break-glass events have audit/reconciliation.
- [ ] Rollback/roll-forward have compatibility checks and evidence.
- [ ] Post-deployment gates confirm business and data correctness.
- [ ] Release record stores all decisions and evidence.

## 18. Self-Assessment

Learners complete this lesson when they can turn a deployment strategy into a stateful workflow with clear stage contracts. For each stage, learners must identify which inputs are used, which actions occur, which outputs are produced, and which conditions allow moving forward.

**Mistakes to avoid:** listing only job names without defining transition conditions; rebuilding artifacts in every environment; treating a PR merge or GitOps sync as proof the release is serving; promoting Canary without enough samples; retrying non-idempotent operations; allowing two releases to contend for desired state; and rolling back without checking data.

The end result is a pipeline that is explainable, operable, and auditable: source is validated, artifacts are created and verified, desired state is promoted under control, GitOps reconciles, rollouts pass through appropriate gates, and a release completes only when runtime and business outcomes are confirmed.

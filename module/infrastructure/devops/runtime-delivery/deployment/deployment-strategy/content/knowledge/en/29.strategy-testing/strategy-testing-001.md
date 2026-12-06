# Designing a Practice Environment That Reproduces Deployment Stages

> **Chapter:** Strategy Testing  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies across downtime, resource requirements, and risk levels. Learners practice traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or the cloud.

## Learning Objectives

After completing this lesson, learners can:

1. Identify the characteristics that make a practice environment reproducible across runs and across team members.
2. Design environment tiers from local, integration, and ephemeral to staging/pre-production.
3. Declare infrastructure, applications, configurations, and dependencies as versioned, rebuildable code.
4. Pin image digests, tool versions, charts, providers, and input data to prevent unintended changes.
5. Create safe, resettable seed/snapshot data representative of the scenarios to be tested.
6. Isolate namespaces, database schemas, queues, buckets, credentials, and traffic across practice runs.
7. Simulate Recreate, Rolling Update, Blue-Green, and Canary with the same artifact and the same dataset.
8. Collect health checks, metrics, logs, traces, and rollout events per release.
9. Reproduce failures, pauses, rollbacks, data compatibility, and race conditions in a controlled manner.
10. Define acceptance criteria, cleanup, cost budgets, and runbooks for the practice environment.

## 1. What Is a Reproducible Practice Environment?

A reproducible practice environment enables learners or pipelines to rebuild a test context with known inputs, configurations, versions, and data states. When re-running the same scenario, observed results must be sufficiently consistent to be compared and explained.

"Reproducible" does not mean every request returns the exact same processing time or that a distributed system always follows the exact same scheduling order. It means we control the critical factors, record variable factors, and prevent hidden changes from invalidating conclusions.

For example, a Canary exercise requires:
- The same image digests for stable and candidate.
- The same baseline and candidate configurations.
- Seed data with a known size and distribution.
- A traffic generator with an explicit profile, duration, and seed.
- The same routing implementation and policy.
- Dashboards filterable by release/version.
- Declared guardrails and promotion thresholds.
- A mechanism to reset data, traffic, and resources between runs.

If the candidate receives a small dataset on the first run and a larger one on the next, or if the gateway controller changed versions, we cannot attribute result differences solely to the code release.

**A reproducible practice run requires knowing clearly: which artifact, which environment, which configuration, which data, which traffic, at what time, and against which evaluation criteria.**

## 2. Scoping the Environment Before Building

### 2.1. What Does the Environment Need to Verify?

Not every lab exercise requires a full production replica. Start from the question that needs to be answered:

| Testing Objective | Components to Simulate | Evidence to Collect |
|---|---|---|
| Startup/readiness testing | Runtime, config, minimal dependencies | Startup time, readiness, restarts |
| Rolling Update testing | Controller, replicas, probes, Service | Availability, rollout duration, version skew |
| Blue-Green testing | Two backends, routing/cutover, shared data | Cutover time, rollback time, consistency |
| Canary testing | Traffic split, stable/candidate, telemetry | Actual traffic share, error/latency by version |
| Database migration testing | Database, old/new schemas, app versions | Migration duration, locks, data integrity |
| Rollback testing | Old artifact, config, modified state | Recovery time, data compatibility |
| Concurrency testing | Multiple pipelines or releases in the same scope | Lock/queue behavior, lost updates |
| Failure testing | Intentionally faulted dependency or instance | Detection time, pause/rollback decision |

### 2.2. Choosing the Necessary Fidelity Level

Fidelity can be divided into three levels:

- **Functional fidelity:** Core APIs, contracts, configs, and behavior match the target environment; suitable for unit/integration tests and foundational lessons.
- **Operational fidelity:** Topology, controllers, routing, health, metrics, autoscaling, and dependencies closely resemble production; required for rollout/rollback practice.
- **Capacity fidelity:** Load, data volume, quotas, network, and resources closely match production; required for capacity/performance testing.

An environment may have sufficient functional fidelity without having sufficient capacity fidelity. For instance, a local cluster can run a Canary rollout but cannot represent multi-region gateway latency or production quotas.

Not everything needs to be simulated. Accepted limitations must be explicitly documented so learners do not overgeneralize results.

### 2.3. Writing an Environment Contract

Before provisioning resources, define the environment contract:

- Environment name and objective.
- Workload/service under test.
- Kubernetes/cloud version and region.
- Artifact digests and dependency versions.
- Network topology and routing implementation.
- Config schema and secret references.
- Database engine/version, schema, and seed dataset.
- Queues/topics, buckets, and external services.
- Traffic profile, duration, and seed.
- Observability stack and dashboards.
- Quota/resource budget.
- Reset/cleanup procedure.
- Limitations not simulated.

An Environment Contract makes two runs comparable and helps reviewers understand how far the results can be generalized.

## 3. Environment Tiers to Maintain

### 3.1. Local Development

Used for fast iteration loops:
- Unit tests and component tests.
- Configuration validation.
- Running the service with mock/stub dependencies.
- Basic manifest checks.
- Trying a simple deploy operation.

Local environments are generally unsuitable for drawing conclusions about load balancers, autoscaling, production network policies, or real-world latency.

### 3.2. Integration Environment

Used to verify interactions across multiple components:
- API and database.
- Worker and queue.
- Service discovery.
- Authentication/authorization.
- Producer/consumer contracts.
- Migrations and compatibility.

Synthetic datasets and separate namespaces/schemas should be provided per pipeline when running in parallel.

### 3.3. Ephemeral Environments per Pull Request

An ephemeral environment is provisioned for a pull request, branch, or lab exercise and destroyed upon completion.

Advantages:
- Each run has its own isolated scope.
- Prevents learners from overwriting one another's environments.
- Allows testing migrations/configs without affecting other exercises.
- Easy to tie results to a specific commit and release ID.

Limitations:
- Takes time and cost to provision resources.
- Requires cleanup when a pipeline is cancelled.
- Not every dependency can be spun up ephemerally.
- Large database snapshots can slow environment startup.

Identifiers should include a unique run ID, not merely a branch name that could be reused.

### 3.4. Shared Staging

Shared staging verifies integration and operations on a production-like configuration. Because multiple teams may use it concurrently, it requires:
- A deployment queue or lock per service/scope.
- Release history.
- Separate namespaces/schemas where possible.
- A cleanup policy.
- Permissions and auditing.
- Mechanisms to prevent concurrent edits to the same route or database.

Shared staging should not be a place where learners arbitrarily inject every destructive failure.

### 3.5. Pre-production

Pre-production serves as the final rehearsal before production:
- The exact artifact digest intended for promotion.
- The same controller types, routing, and policies.
- The same schema/protocol compatibility.
- Similarity in networking and IAM.
- Realistic load/capacity within defined limits.
- Rehearsed runbooks, rollbacks, and alerts.

Pre-production may still differ from production in scale, data, and quotas. Differences must be clearly documented.

### 3.6. Environment Map

```mermaid
flowchart LR
    A[Local] --> B[Integration]
    B --> C[Ephemeral PR environment]
    C --> D[Shared staging]
    D --> E[Pre-production rehearsal]
    E --> F[Production]
    C -. cleanup .-> X[Destroy ephemeral resources]
    D -. reset .-> Y[Restore baseline]
```

Not every change needs to pass through all tiers. Pipelines select tiers based on risk, but artifacts and evidence must remain traceable across stages.

## 4. Infrastructure as Code and Repository Structure

### 4.1. Every Critical Component Must Be Declarative

Infrastructure as Code (IaC) enables building environments from versioned descriptions. Tools may include:
- Terraform/OpenTofu for cloud resources.
- Kubernetes manifests/Kustomize/Helm for cluster resources.
- Operators/Custom Resources for controller-managed services.
- Docker Compose for local integration.
- Controlled seed/reset scripts.
- Pipeline configurations to execute stages.

Do not rely on undocumented manual actions such as clicking through a console to edit a route or create a secret.

### 4.2. Separating Base and Overlays

Example repository structure:

```text
deployment-lab/
  app/
    base/
      deployment.yaml
      service.yaml
      configmap.yaml
    overlays/
      local/
      integration/
      staging/
      preprod/
  platform/
    namespaces/
    quotas/
    network-policies/
    gateway/
  data/
    schema/
    migrations/
    seed/
    reset/
  tests/
    smoke/
    rollout/
    traffic/
    compatibility/
  observability/
    dashboards/
    alerts/
  scenarios/
    recreate/
    rolling/
    blue-green/
    canary/
  environment-contract.yaml
```

Base holds shared configuration. Overlays modify only intentional differences such as replica counts, hostnames, resource limits, or dependency endpoints.

Do not create an independent copy of manifests for each environment and let them drift over time.

### 4.3. Pinning Versions and Artifacts

For reproducibility:
- Pin container images by digest, not just mutable tags.
- Pin Helm chart versions.
- Pin Terraform/provider versions.
- Pin Kubernetes API versions/cluster versions.
- Pin test tools and traffic generators.
- Record commit SHAs and build provenance.
- Record schema/migration versions.
- Record config revisions and feature flag revisions.

Example:

```yaml
release:
  id: catalog-lab-2026-11-30-r17
  source_commit: 7c1d8a4
  image: registry.example.com/catalog-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  config_revision: catalog-config-v8
  schema_version: 12
  environment: ephemeral-pr-482
  scenario: canary-10-percent
```

The illustrative digest is not a real image. In practice, pipelines must capture the digest from the build output and verify that the exact same artifact is used across all stages.

### 4.4. Do Not Rebuild Artifacts at Each Stage

If staging uses an image rebuilt from source while production uses a different image bearing the same tag, rehearsal results are no longer tied to the artifact being released.

The workflow should be:
1. Build an immutable artifact.
2. Test that artifact.
3. Promote the exact same digest across environments.
4. Swap configs/environment bindings in a controlled manner.
5. Store evidence keyed by digest and config revision.

Build once, promote many separates code differences from environment differences.

## 5. Environment Configuration and Secrets

### 5.1. Configurations Must Be Explicitly Declared

Separate:
- Application config.
- Environment-specific config.
- Feature flags.
- Routing policy.
- Resource policy.
- Secret references.

Never embed real secrets in Git, images, sample manifests, or logs. Use a secret manager or the platform's secret management mechanism.

### 5.2. Test Secrets

Practice environments should have:
- Dedicated credentials per environment/run when feasible.
- Least-privilege scopes.
- Expiration and rotation.
- No reuse of production credentials.
- No dumping of secrets in pipeline output.
- Cleanup/revocation when an ephemeral environment is destroyed.

If a lab needs to simulate rotation, create overlapping, revocable test credentials rather than using production keys.

### 5.3. Config Revision

Record for every run:
- Desired config revision.
- Distributed config.
- Validated application config.
- Active config revision per instance.
- Feature flag revision.
- Secret version/reference (not the secret value).

When testing rollouts, you must know which configurations stable and candidate are running. If the config changes between two runs, regressions cannot be attributed solely to the image.

## 6. Meaningful and Resettable Test Data

### 6.1. Use Synthetic Data

Do not copy raw production data into learning environments. Use synthetic data or approved, anonymized data.

The dataset must include:
- A deterministic record count.
- Representative value distributions.
- Edge cases.
- Valid and invalid records.
- Foreign key relationships.
- Business states.
- Large data volumes to test migrations/performance if needed.
- Expected results or invariants.

### 6.2. Seeding with Deterministic Inputs

Example seeding pseudocode:

```text
seed = 20261130
dataset_version = "catalog-fixture-v3"

reset_schema()
generate_customers(seed, count=1000)
generate_products(seed, count=5000)
generate_orders(seed, count=2000)
apply_migrations(target_schema_version=12)
record_fixture(dataset_version, seed)
```

The same seed and fixture version help reproduce the same data distribution. However, if the generator depends on current wall-clock time, random library versions, or external APIs, output may still vary. Pin those dependencies or inject the clock/test inputs.

### 6.3. Snapshots and Resets

Options include:
- Pre-built database snapshots.
- Schema clones.
- Migrations starting from an empty database.
- Fixture generators.
- Dedicated object storage prefixes.
- Dedicated queues/topics per run.
- Dedicated checkpoint stores.

Choose the method according to the test scenario:
- Migration tests must start from an older schema version.
- Rollback tests require data written by the candidate.
- Canary tests require sufficient volume and distribution.
- Blue-Green tests require state replication or snapshot restores.
- Recreate tests must verify state persisted outside the process.

### 6.4. Data Resets Must Have Safeguards

Reset scripts must:
- Verify the environment/run ID.
- Affect only the designated test schema/database/bucket.
- Check the namespace or account.
- Support dry-run or preview mode.
- Log all resources being reset.
- Reject execution when the target lacks a test/ephemeral label.
- Contain no unbounded wildcard deletion commands.

Do not share databases or buckets with production. Do not grant cleanup jobs broader permissions than necessary.

## 7. Resource Isolation Between Practice Runs

### 7.1. Kubernetes Namespaces

A dedicated namespace per run isolates most namespaced resources:
- Deployment/StatefulSet/Job.
- Service/ConfigMap/Secret.
- ServiceAccount/Role/RoleBinding.
- NetworkPolicy.
- ResourceQuota/LimitRange.

Namespaces are not absolute security boundaries. Cluster-scoped resources, node resources, shared ingress, storage classes, CRDs, and cluster-wide permissions can still impact multiple runs.

### 7.2. ResourceQuota and LimitRange

Example quota for a practice environment:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
  namespace: lab-pr-482
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "30"
    services: "10"
    persistentvolumeclaims: "5"
```

Quotas prevent a lab exercise from accidentally exhausting cluster resources. Choose values appropriate to node capacity and workload; quotas do not create new capacity.

LimitRange can set default requests/limits so Pods without explicit resource specifications do not run outside the budget. Check the combined resource requests of stable and candidate during Blue-Green.

### 7.3. NetworkPolicy and Identity

Each run should only be allowed to access:
- Designated test dependencies.
- Required DNS.
- Image registries.
- Observability endpoints.
- Control plane/APIs needed by the pipeline.

Use NetworkPolicy and service identities if the cluster supports them. Never allow practice namespaces arbitrary access to production databases, metadata endpoints, or internal admin services.

### 7.4. Isolating Out-of-Cluster Dependencies

If multiple namespaces share a database/queue:
- Provision separate schemas/databases.
- Provision separate topics/subscriptions.
- Provision separate bucket prefixes.
- Tag resources with the run ID.
- Scope permissions per resource.
- Clean up based on TTL.
- Monitor shared quotas and connection pools.

Separate namespaces writing to the same table or consuming from the same queue will still collide.

## 8. Simulating Topology and Dependencies

### 8.1. Real Dependency vs. Mock?

| Dependency | Mock/Stub Appropriate When | Real Dependency Required When |
|---|---|---|
| Database | Testing basic logic and contracts | Migrations, locks, transactions, query plans |
| Queue | Testing handler logic | Ordering, retries, visibility, partitions, DLQ |
| Gateway | Testing simple application routes | Weighted routing, affinity, propagation |
| Secret manager | Testing config parsing | IAM, rotation, refresh behavior |
| Object storage | Testing business logic | Multipart, consistency, lifecycle, permissions |
| External API | Testing failure paths | Quotas, latency, auth, and real contracts |
| DNS/network | Simple unit/integration tests | Private endpoints, egress, failover |

Mocks are fast and deterministic but do not prove real platform behavior. Clearly document which tests use mocks and which use real dependencies.

### 8.2. Maintaining Sufficiently Realistic Topology

For rollout tests:
- Maintain separate stable and candidate backends.
- Use the appropriate Service/Gateway type.
- Configure health/readiness probes.
- Collect metrics by version.
- Use shared dependencies to observe compatibility.
- Configure routes/aliases/triggers matching production.

You do not necessarily need a full multi-region setup if the exercise only tests a single Deployment's selector/rollout. However, for region failover lessons, a local single cluster lacks sufficient fidelity.

### 8.3. Dependency Fault Injection

Faults that can be simulated:
- Increased database latency.
- Slow queues or redeliveries.
- Candidate returning 5xx.
- Readiness failures.
- Terminated Pods.
- Invalid secret versions.
- Route propagation delays.
- Network timeouts.
- Resource saturation.

Fault injection must run only within an isolated lab scope with an explicit end time and a clear recovery path. Never run chaos experiments on shared/prod environments without proper approval.

## 9. Standardizing the Traffic Generator

### 9.1. A Traffic Profile Must Be Versioned

Record:
- Request rate or concurrency.
- Duration.
- Ramp-up/ramp-down.
- Payload distribution.
- User/tenant distribution.
- Think time.
- Retry behavior.
- Header/cookie/session policy.
- Random seed.
- Expected status distribution.

Example profile:

```yaml
traffic:
  profile: catalog-mixed-v2
  seed: 4815
  duration: 15m
  ramp:
    start_rps: 5
    target_rps: 100
    ramp_seconds: 120
  mix:
    search: 70
    detail: 20
    update: 10
  session:
    mode: stable-cookie
  assertions:
    max_error_rate: 0.01
    p95_latency_ms: 300
```

This is a sample test profile, not a specific load-testing vendor's configuration. Thresholds must be derived from the workload's SLOs/baseline.

### 9.2. Distinguishing Synthetic Traffic from User Traffic

Synthetic traffic must be clearly labeled so it does not pollute business metrics. When testing Canary:
- Measure stable and candidate requests separately.
- Exclude health checks from the denominator or report them separately.
- Record logical requests and retry attempts.
- Do not reuse a single client identity when testing cohort targeting.
- Preserve the seed to reproduce the distribution.

### 9.3. Require Sufficient Samples Before Deciding

A 0% error rate across 5 requests does not prove the candidate is safe. Define a minimum sample size, observation window, and appropriate confidence level. Under low traffic, extend the window or run targeted synthetic tests.

Never advance a Canary simply because a timer expired if samples are insufficient or telemetry is missing.

## 10. Building Observability Alongside the Environment

### 10.1. Tracking Release Identity

Every log, metric, and trace should carry metadata with bounded cardinality:
- service.
- environment.
- release ID.
- application version.
- image digest or short digest.
- config revision.
- deployment strategy.
- traffic cohort/track.
- region/cluster.

Never attach user IDs, tokens, or raw payloads as metric labels.

### 10.2. Minimum Dashboard

A rollout dashboard needs:
- Request rate by version.
- Error rate by version.
- p50/p95/p99 latency.
- CPU/memory saturation.
- Pod/instance readiness and restarts.
- Dependency errors/latency.
- Queue lag/retries/DLQ if event-driven.
- Actual traffic share.
- Deployment events and route changes.
- Active config revision.

### 10.3. Logs and Traces

Traces must indicate whether a request hit stable or candidate, which dependencies it called, and whether retries occurred. Logs must preserve the release ID for correlation with rollout events.

Propagate the same correlation ID across gateway, service, and worker if the architecture supports it. Never log secrets or sensitive personal data in lab logs.

### 10.4. Alert Testing

Alerts must be tested:
- Candidate error rate exceeding threshold.
- Readiness failing.
- Canary traffic share failing to converge.
- Database connection saturation.
- Increasing queue lag.
- Rollout timeout.
- Missing candidate telemetry.
- Insufficient stable capacity during rollback.

Alerts are meaningless if they merely exist on a dashboard without being verified by scenarios.

## 11. Designing a Lab to Reproduce Recreate

### 11.1. Objectives

Learners observe:
- The availability gap when stopping stable.
- Candidate startup time.
- Readiness and when the Service gets new endpoints.
- Impact on in-flight requests.
- Client retry behavior.
- Rollback if the candidate fails to become Ready.

### 11.2. Components

- A stateless service exposing `/health` and `/ready` endpoints.
- Stable and candidate images with distinct versions.
- A Service or gateway.
- A continuously running traffic generator.
- Versioned metrics/logs.
- A script checking endpoint counts.
- A simple dependency to measure reconnection if needed.

### 11.3. Scenario

1. Deploy stable and seed data.
2. Run baseline traffic.
3. Record availability/errors/latency.
4. Stop stable using Recreate.
5. Deploy candidate.
6. Measure the interval with zero Ready endpoints.
7. Wait for candidate readiness and verify response versions.
8. If the candidate fails, practice restoring stable.
9. Compare downtime and recovery time.

Do not measure only the deploy command completion time. Measure from the last request served by stable to the first request successfully served by candidate.

## 12. Designing a Lab to Reproduce Rolling Update

### 12.1. Objectives

Observe:
- Old and new Pods coexisting.
- `maxSurge` and `maxUnavailable`.
- How readiness affects the rollout.
- Version skew.
- Availability during Pod replacement.
- Rollout pause/resume and rollback.

### 12.2. Components

- A Deployment with multiple replicas.
- A stable Service selector.
- Images v1 and v2 returning their version in responses.
- Readiness/liveness probes.
- A PDB if the lesson covers voluntary disruptions.
- A traffic generator.
- Versioned dashboards.
- Configured `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds`.

### 12.3. Scenario

1. Deploy v1 and verify all replicas are Ready.
2. Run baseline traffic.
3. Update the Pod template to v2.
4. Monitor ReplicaSets, Pod readiness, and traffic versions.
5. Trigger candidate readiness failure in the lab.
6. Observe the rollout stalling or failing to progress.
7. Remediate or roll back.
8. Repeat with different `maxUnavailable` and `maxSurge` settings.
9. Compare availability, rollout duration, and peak resources.

Ensure enough total capacity so `maxSurge` can be scheduled. If quotas are insufficient, results may reflect lab resource constraints rather than strategy behavior.

## 13. Designing a Lab to Reproduce Blue-Green

### 13.1. Objectives

Verify:
- Two environments running in parallel.
- Green tested prior to cutover.
- Atomic traffic switching or switching per gateway semantics.
- Blue retained for rollback.
- Shared database/state compatible with both versions.
- Capacity and cost during overlap.

### 13.2. Components

- Blue Deployment/Service.
- Green Deployment/Service.
- Gateway/Ingress/route with backend targets.
- Shared database or replicated copy.
- Test client.
- Color/version dashboards.
- Cutover and rollback scripts.
- Release manifest recording the target.

### 13.3. Scenario

1. Blue serves 100% of traffic.
2. Deploy Green with the candidate digest.
3. Run smoke/integration tests directly against Green.
4. Verify configs, secrets, and database compatibility.
5. Switch traffic to Green.
6. Monitor health.
7. If errors occur, switch traffic back to Blue.
8. Verify data created by Green is readable by Blue.
9. Clean up Blue only after the rollback window closes.

Do not share a writable PVC between both environments if the application does not support multi-writer access. For databases, design replication or schema compatibility explicitly.

## 14. Designing a Lab to Reproduce Canary

### 14.1. Objectives

Verify:
- Whether traffic splitting follows expected semantics.
- Whether the candidate receives the intended cohort.
- How actual share differs from configured weight.
- Sample size and observation window.
- Automatic guardrail pause/rollback.
- Stepwise promotion.

### 14.2. Components

- Separate stable and candidate backends.
- Gateway/service mesh supporting weighted routing or an equivalent mechanism.
- Traffic generator with seed and profile.
- Header/cookie/tenant cohorts if needed.
- Versioned metrics.
- Analysis script/dashboard.
- Promotion gates and rollback actions.

### 14.3. Scenario

1. Stable receives 100%.
2. Deploy and warm up candidate.
3. Shift 1% or 5% of traffic using routing primitives.
4. Measure actual request share.
5. Wait for sufficient samples and the observation window.
6. Compare errors, latency, business metrics, and dependency saturation.
7. Promote to 10%, 25%, and 50% as gates pass.
8. Inject a candidate fault and verify pause/rollback.
9. Verify new requests no longer reach candidate once weight returns to 0.
10. Verify existing connections/streams drain properly.

If no gateway supporting weighted routing is available, the lab can simulate cohorts on the test client, but it must explicitly document that as a client-side experiment rather than platform traffic splitting.

## 15. Testing Compatibility and Rollback

### 15.1. Version Compatibility Matrix

The environment must support running concurrently:
- App v1 with the old schema.
- App v1 with the expanded schema.
- App v2 with the expanded schema.
- App v2 after contraction.

Verify:
- Old readers reading new data.
- New readers reading old data.
- Old writers and new readers coexisting if required.
- Event schema compatibility.
- Rollback images not failing on new state.
- Feature flags not enabling code paths that stable does not understand.

### 15.2. Migration Testing

A reproducible migration test requires:
- Pinned database engine/version.
- Starting schema version.
- Fixture version.
- Migration artifact.
- Representative data.
- Lock/timeout settings.
- Execution time measurement.
- Validation queries/checksums.
- Restore/recovery path.

Running a migration on an empty database is insufficient to test lock duration, backfills, data skew, or backward compatibility.

### 15.3. Rollback Rehearsal

Rollback must be rehearsed in an appropriate environment:
1. Establish initial state.
2. Deploy candidate.
3. Write some data using the candidate.
4. Trigger rollback.
5. Verify the old version works.
6. Inspect data and side effects.
7. Measure recovery time.
8. Document rollback limits and conditions requiring a forward fix.

Do not declare rollback successful just because the old image is running. Verify business transactions and data integrity.

## 16. Reproducing Failure Modes in a Controlled Way

Controlled fault scenarios for the lab:
- Candidate returning 5xx at a defined probability.
- Readiness failing for a set duration.
- Dependency returning high latency.
- Constrained database connections.
- Stopped queue consumers.
- Image pull failures.
- Invalid secret versions.
- Unconverged gateway routes.
- Network timeouts.
- Resource saturation.

Each fault must declare:
- Fault ID.
- Target resource/run ID.
- Trigger and duration.
- Expected symptom.
- Expected alert.
- Expected operator action.
- Recovery action.
- Cleanup verification.

Fault injection runs only within an isolated lab scope with a defined end time and clear recovery path. Never create unbounded faults or faults without a known shutoff mechanism. Never introduce fault injection into production just as an exercise.

### 16.1. Failure Injection Matrix

| Fault | Observation | Expected Outcome |
|---|---|---|
| Candidate readiness failure | Updated replicas not Ready | Rollout pauses/fails, stable continues serving |
| Candidate 5xx | Error rate by version | Canary does not promote |
| Database latency | Dependency p95/p99, pool saturation | Guardrail detects and halts |
| Route propagation delay | Configured vs. observed traffic share | Waits for convergence, does not increase weight |
| Image pull failure | Pod events and rollout progress | Deployment does not promote |
| Invalid secret | Startup/auth errors | Candidate stays NotReady or fails health checks |
| Queue redelivery | Retry/DLQ/duplicate counts | Idempotency protects side effects |
| Stable capacity loss | Headroom and rollback readiness | Pause rollout, restore capacity |

## 17. Controlling Reproducibility Across Runs

### 17.1. Recording the Run Manifest

Each run should generate a record:

```yaml
run:
  id: lab-482-20261130-01
  scenario: canary-10-percent
  source_commit: 7c1d8a4
  stable_image_digest: sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  candidate_image_digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  config_revision: config-v8
  dataset_version: catalog-fixture-v3
  dataset_seed: 4815
  traffic_profile: catalog-mixed-v2
  traffic_seed: 90210
  cluster_version: "1.31"
  gateway_controller_version: "1.2.3"
  started_at: "2026-11-30T10:00:00Z"
```

These values are examples. Never include secret values in the Run Manifest. Store only secret references/versions if needed for correlation.

### 17.2. Recording Timeline Events

Record timestamps for:
- Environment provisioned.
- Dataset seeded.
- Stable ready.
- Candidate deployed.
- Traffic weight changed.
- Candidate first request.
- Gate evaluated.
- Promotion/pause/rollback.
- Cleanup started/completed.

Use a consistent timezone and clock source. The timeline enables calculating rollout duration, time-to-detect, time-to-rollback, and convergence time.

### 17.3. Drift Control

Before and after each run:
- Compare IaC revisions.
- Compare cluster/controller versions.
- Check config revisions.
- Check image digests.
- Check resource quotas.
- Check route state.
- Check dataset versions.
- Record manual changes.

If drift occurs, mark the run as not directly comparable or rebuild the environment before re-running.

### 17.4. Bounded Determinism

Factors difficult to reproduce identically:
- Kubernetes scheduling.
- Network jitter.
- Cloud capacity contention.
- Autoscaling reactions.
- External API variability.
- Clock skew.
- Background compaction/GC.
- Distributed races.

Do not hide these factors. Use multiple runs, confidence intervals, and baselines; distinguish functional correctness from performance reproducibility.

## 18. Pipeline for Provisioning, Testing, and Teardown

### 18.1. Reference Flow

```mermaid
flowchart TD
    A[Create run manifest] --> B[Provision isolated environment]
    B --> C[Install pinned platform dependencies]
    C --> D[Seed deterministic data]
    D --> E[Deploy stable artifact]
    E --> F[Run baseline tests]
    F --> G[Deploy candidate and run scenario]
    G --> H[Collect evidence and evaluate gates]
    H --> I{Pass?}
    I -->|Yes| J[Promote or record success]
    I -->|No| K[Pause or rollback]
    J --> L[Archive evidence]
    K --> L
    L --> M[Cleanup and verify]
```

### 18.2. Pipeline Pseudocode

```text
run = create_run_manifest(commit, scenario, artifact_digests)

try:
    env = provision_environment(run.id, pinned_iac_revision)
    assert environment_contract_matches(env, run)

    seed_dataset(env, run.dataset_version, run.dataset_seed)
    deploy_stable(env, run.stable_image_digest)
    wait_until_ready(env.stable)

    baseline = execute_baseline_traffic(env, run.traffic_profile)
    deploy_candidate(env, run.candidate_image_digest)

    result = execute_scenario(env, run.scenario, run.traffic_seed)
    evidence = collect_evidence(env, baseline, result)

    decision = evaluate_gates(evidence)
    if decision == "pass":
        promote_if_required(env)
    else:
        pause_or_rollback(env)

    archive_run_manifest_and_evidence(run, evidence, decision)
finally:
    cleanup_ephemeral_resources(run.id)
    verify_no_resources_remain(run.id)
```

This is pseudocode, not a specific CI vendor's syntax. Cleanup must be idempotent and must never delete resources outside the run ID.

### 18.3. Cleanup and TTL

Ephemeral resources require TTLs:
- Namespaces.
- Database schemas.
- Queues/subscriptions.
- Bucket prefixes.
- DNS records.
- Secrets/test identities.
- Load balancer/gateway routes.
- Dashboards/test run artifacts if retention policies apply.

Cleanup must:
- Verify the owner/run ID.
- Delete in dependency order.
- Wait for finalizers or external resources to finish.
- Log remaining resources.
- Use a sweeper to purge expired resources past TTL.
- Preserve evidence required for review/audit.

## 19. Managing Environment Cost and Capacity

Blue-Green and Canary may temporarily require more resources than baseline:
- Two sets of application instances.
- Database clones/replicas.
- Two consumer groups.
- Warm candidate/min instances.
- Traffic generators.
- Observability ingestion.
- Storage snapshots.
- Network egress.

Set a budget per run:
- CPU/memory requests/limits.
- Max Pods/instances.
- Storage size.
- Database connection cap.
- Queue throughput.
- Runtime duration.
- Log/trace retention.
- Cloud spend ceiling.

If quotas are insufficient, a practice run may fail due to environment limits rather than strategy flaws. Document quotas explicitly and avoid misinterpreting results.

## 20. Security and Safety During Practice

- Use only lab-designated accounts/projects/clusters.
- Never use production secrets or customer data.
- Grant least-privilege RBAC to pipelines and learners.
- Isolate network egress.
- Do not expose public endpoints unnecessarily.
- Set TTLs on credentials and resources.
- Restrict database/storage reset permissions.
- Audit deploy, traffic shift, and cleanup operations.
- Provide kill switches to stop traffic generators and fault injection.
- Verify cleanup after the lab concludes.

A separate namespace does not protect against cluster-scoped privileges or shared infrastructure. Verify both identity and network boundaries.

## 21. Capstone Lab Example: Catalog API Across Four Strategies

### 21.1. Context

A stateless Catalog API has:
- Stable image v1.
- Candidate image v2.
- Test database at schema version 10.
- Config revision v4.
- Gateway supporting weighted routing.
- Synthetic dataset of 5,000 products and 2,000 orders.
- Traffic profile of 100 RPS for 15 minutes.
- Metrics tagged by application version and release ID.

The goal is to practice all four strategies on the same baseline.

### 21.2. Recreate

- Stop v1.
- Deploy v2.
- Measure downtime, readiness, and client errors.
- Restore v1 if v2 fails to become Ready.
- Record recovery time and data compatibility.

### 21.3. Rolling Update

- Use a multi-replica Deployment.
- Configure `maxSurge`/`maxUnavailable`.
- Update the Pod template to v2.
- Observe version skew, availability, and resource peaks.
- Inject a readiness failure.
- Pause/rollback.

### 21.4. Blue-Green

- Provision Green independently.
- Run smoke tests directly.
- Switch 100% of routing to Green.
- Verify business results.
- Switch routing back to Blue.
- Verify Blue can read state written by Green.

### 21.5. Canary

- Deploy candidate separately.
- Warm up.
- Shift 5% of traffic.
- Measure actual share, error rate, p95/p99, and dependency load.
- Increase to 10%, 25%, and 50% as gates pass.
- Inject an error at 10%.
- Reset weight to 0 and verify candidate stops receiving new requests.

### 21.6. Results Comparison Table

| Metric | Recreate | Rolling | Blue-Green | Canary |
|---|---|---|---|---|
| Downtime/availability gap | Measured directly | Measured during rollout | Depends on cutover | Typically zero downtime if routing is stable |
| Peak resources | Potentially lower | Surge per policy | Typically high due to dual environments | Additional candidate |
| Initial blast radius | Entire service at switch | Increases per Pod | All traffic at cutover | Bounded by cohort/weight |
| Route/code rollback | Redeploy old version | Reverse rollout | Switch back to Blue | Weight back to 0 |
| Data rollback | Must verify | Requires compatibility | Must verify state across environments | Must verify candidate-written state |
| Complexity | Low–medium | Medium | High | Higher with analysis/promotion gates |

This table is a comparison framework. Fill in actual lab measurements; do not hardcode fixed downtime durations or resource costs for all workloads.

## 22. Acceptance Criteria for a Practice Environment

An environment is considered ready when:

- It has a versioned Environment Contract.
- Infrastructure can be provisioned from IaC.
- Artifacts are pinned by digest.
- Tool/controller versions are recorded.
- Datasets have versions, seeds, and reset paths.
- Test secrets are isolated and have TTLs.
- Namespaces/dependencies are isolated.
- Stable and candidate are distinguishable in metrics/logs.
- Traffic profiles are repeatable.
- Health gates and promotion criteria are declared.
- Rollback/forward recovery rehearsals are included.
- Cleanup is repeatable and verifies zero remaining resources.
- Run Manifests and evidence are stored by run ID.
- Fidelity limitations are explicitly documented.

### 22.1. Defining a "Valid Run"

Do not count a run as valid if:
- Artifact digests are unknown.
- Datasets or traffic profiles changed mid-run without being recorded.
- Candidate telemetry is missing.
- Evaluation occurred before routes converged.
- Unaudited manual actions occurred.
- Environment drift exceeded thresholds.
- Cleanup deleted evidence required for review.

Invalid runs should be marked inconclusive and re-run after restoring proper conditions.

## 23. Common Mistakes

1. **Using manually configured staging without IaC.** Each run has a different config; declare and version environments.
2. **Rebuilding images at every stage.** Artifacts are no longer identical; promote the same digest.
3. **Using mutable tags like `latest`.** Impossible to know the exact image run; pin digests.
4. **Using uncontrolled production data.** Privacy risks and hard to reset; use synthetic or approved anonymized data.
5. **Not versioning datasets.** Runs get different inputs; save fixture versions and seeds.
6. **Creating namespaces while sharing databases/queues.** State still collides; isolate schemas/topics/prefixes.
7. **Assuming namespaces are complete security boundaries.** Cluster-scoped resources and broad permissions still bleed through; use RBAC/network policies.
8. **Not pinning controller/gateway versions.** Routing behavior shifts across runs; record versions and test capabilities.
9. **Not distinguishing configured weight from actual traffic.** Canary may not have converged; measure requests by version.
10. **Traffic generators without profiles/seeds.** Load and distributions are unrepeatable; version traffic profiles.
11. **Measuring only deployment command duration.** Misses error windows and readiness delays; measure the availability timeline.
12. **Skipping candidate warm-up when needed.** Cold starts skew results; measure cold/warm paths separately.
13. **Using mocks to conclude platform behavior.** Mocks do not reproduce controllers/gateways; supplement with real-platform tests.
14. **Skipping data compatibility checks.** Code rolls back while data becomes unreadable; rehearse rollback after candidate writes.
15. **Not testing HPA/quotas.** Labs hit capacity limits or shifting exposure; record quotas and autoscaling behavior.
16. **Not saving the Run Manifest.** Unknown which artifact/config/data produced results; archive metadata by run ID.
17. **Non-idempotent cleanup.** Pipeline retries may delete the wrong targets; verify owner and scope before deletion.
18. **Forgetting out-of-Kubernetes resources.** Database schemas, DNS, buckets, IPs, or cloud services linger; use resource inventories and sweepers.
19. **Sharing one environment across concurrent runs.** Runs overwrite routes/data; isolate or queue by scope.
20. **Interpreting local results as production guarantees.** Fidelity differs; document limitations and rehearse in appropriate environments before release.

## 24. Self-Check Questions

**Q1.** What inputs must a reproducible environment record?

*Answer guide:* Artifact digests, config revisions, platform/controller versions, dataset versions/seeds, traffic profiles/seeds, environment scope, routing policy, and evaluation criteria.

**Q2.** Why must the same image digest be used across staging and pre-production?

*Answer guide:* So test results bind to the exact artifact being promoted, avoiding rebuilds that produce different binaries despite sharing a source tag.

**Q3.** Is a separate namespace enough to isolate two practice runs?

*Answer guide:* No, not if they still share databases, queues, buckets, gateways, or cluster-scoped resources. Dependencies and access permissions must also be isolated.

**Q4.** Why does a seeded dataset require both a version and a seed value?

*Answer guide:* To reproduce distributions/edge cases and compare results. A seed alone is insufficient if the generator or dependencies change.

**Q5.** When are mocks insufficient?

*Answer guide:* When you need to verify real semantics of gateways, controllers, database locks, queue ordering/retries, IAM, networking, or quotas.

**Q6.** Why must Canary measure actual traffic share?

*Answer guide:* Configured weights may not have converged or may follow connection/session semantics; actual requests reaching the candidate may differ.

**Q7.** Why must a rollback rehearsal let the candidate write some data before rolling back?

*Answer guide:* To verify whether the old version can read state created by the candidate and whether side effects can be handled.

**Q8.** When should a run be marked inconclusive?

*Answer guide:* When artifacts/datasets/traffic are unknown, telemetry is missing, routes have not converged, environment drift occurred, or unrecorded manual actions took place.

## Conclusion

A reproducible practice environment starts with a clear Environment Contract and a Run Manifest for every run. Version infrastructure, controllers, artifacts, configs, data, and traffic; isolate namespaces and out-of-cluster dependencies; create resettable seeds/snapshots; and build observability and cleanup from the start.

Using the same baseline to practice Recreate, Rolling Update, Blue-Green, and Canary enables comparing downtime, resource peaks, blast radius, traffic distribution, and rollback under identical conditions. For each scenario, measure actual state by version, check data compatibility, and record timelines/evidence. Explicitly document fidelity limitations so lab results are not mistaken for production guarantees. An environment is truly useful only when it can be rebuilt, observed, safely reset, and used to explain its results.

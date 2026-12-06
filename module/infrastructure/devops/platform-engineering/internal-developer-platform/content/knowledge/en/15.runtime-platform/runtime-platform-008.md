# Tracking Application Versions and Health Across Multiple Environments

## 1. Why Track Versions and Health Across the Entire Application Lifecycle?

An **Internal Developer Platform (IDP)** helps developers scaffold services, provision resources, and deploy via golden paths. Once a service runs across development, staging, and production, operational questions go well beyond "did the pipeline turn green?" Owning teams need to know **which version is running where, whether the artifact came from a trusted source and passed required checks, how environment configs differ, and whether the service is genuinely healthy against business goals**.

Suppose the Checkout team releases `orders-api`. The pipeline builds the image, staging smoke tests pass, and production begins rolling out. Meanwhile, some consumers still hit the old revision; a new pod started yet fails readiness; the dashboard just says "deployment complete"; and the service catalog lists a mutable Git tag. When errors strike, on-call engineers cannot pinpoint which **artifact digest, config revision, runtime profile, rollout step, and health signals** are involved.

That is why an IDP needs a **cross-environment release and health tracking contract**. This contract ties together source code, builds, artifacts, configuration, policies, deployments, runtime state, and application signals. It also enables promoting the same artifact across environments with distinct environment configs while preserving verifiable audit and recovery evidence.

**Version and health are two distinct dimensions.** A release can be deployed yet unhealthy; a service can look healthy on an old revision while the new revision fails; a green CI pipeline does not prove production received the intended artifact.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish source revisions, builds, artifact digests, releases, deployment revisions, and observed runtime versions.
2. Design traceable version identities across dev, staging, and production.
3. Promote identical immutable artifacts across environments while applying environment-specific configs and secret references.
4. Define health contracts, readiness, liveness, SLIs/SLOs, and synthetic checks suited to each workload type.
5. Combine rollout strategies, health gates, canaries, rollbacks, and database/schema compatibility handling.
6. Surface version/health metadata in the service catalog and self-service APIs.
7. Detect drift, track data freshness, and troubleshoot incidents using observed evidence.

## 2. Distinguishing Source Version, Artifact Version, and Deployed Version

The word "version" gets overloaded across many artifacts. A label like `v2.4.1` might refer to a product release, Git tag, Docker tag, or chart version—and they are not automatically identical.

| Entity | Example | Meaning |
| --- | --- | --- |
| **Source revision** | Git commit SHA | Exact source code and build inputs at a commit |
| **Source tag/release** | `orders-api-v2.4.1` | Release label; mutable unless protected |
| **Build run** | `build-91827` | Single build execution with specific toolchain/inputs |
| **Artifact identity** | Image digest `sha256:...` | Immutable artifact content addressed by digest |
| **SBOM/provenance** | SBOM and build attestation | Package inventory and build origin evidence |
| **Application config revision** | `config-prod-r52` | App configuration chosen for an environment |
| **Runtime profile version** | `http-standard@3.2.0` | Resource/health/lifecycle contract applied |
| **Release identity** | `release-2026.12.01.3` | Approved bundle of artifacts/configs/dependencies |
| **Deployment revision** | `deployment-rev-142` | Specific apply of desired state into an environment |
| **Observed runtime revision** | Image digest running on live instances | Evidence of what is actually executing |

**Never use a mutable tag as the sole identifier for an artifact.** Tags like `latest` or `stable` can point to different bytes over time. To know exactly what ran, record immutable digests and corresponding build metadata.

### One release can bundle multiple component versions

An application may include an API, a worker, a migration job, a frontend, and charts/configs. If the catalog displays only one version string, on-call engineers cannot tell which revision the worker runs or whether the frontend matches the current API. Release records should track the **list of artifacts and dependency revisions**.

## 3. A Unified Version Identity Model

A useful version identity is a **structured record**, not an arbitrary string. It links service, source, artifact, configuration, runtime profile, environment, rollout, and observed state.

### Illustrative internal release manifest

~~~yaml
# release-manifest.yaml - illustrative IDP schema, not a Kubernetes API
apiVersion: idp.example/v1
kind: ApplicationRelease
metadata:
  releaseId: orders-api-2026.12.01.3
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  source:
    repository: scm.example.internal/checkout/orders-api
    revision: 8f42a6d9e1c3
  build:
    runId: build-91827
    builderProfile: trusted-build@4.2.0
  artifact:
    image: registry.example.internal/checkout/orders-api
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  evidence:
    sbomRef: artifact-evidence/orders-api/91827/sbom
    provenanceRef: artifact-evidence/orders-api/91827/provenance
    signatureRef: artifact-evidence/orders-api/91827/signature
  runtime:
    profileRef: http-standard@3.2.0
    configSchemaVersion: orders-config/v5
~~~

These values are **illustrative**. A real system must store verified digests, repository URIs, identities, and real registry/CI-validated evidence—never treat placeholders as valid releases.

### Why track multiple revisions?

- Source commit shows which code was built.
- Artifact digest shows which exact bytes were deployed.
- Config revision shows which environment behavior was configured.
- Runtime profile version shows which platform defaults and bounds applied.
- Deployment revision shows which operation applied the state.
- Observed revision shows what the workload is actually running right now.

During an incident, you must be able to answer: **"Which artifact digest is production running, with which config, rolled out by which operation, and when was health last verified?"**

## 4. Immutable Artifacts and Promoting the Same Build

A safe delivery pipeline should **build once and promote the same artifact across environments**. This eliminates the risk of staging and production running different images simply because pipelines rebuilt from the same source tag at different times.

~~~mermaid
flowchart LR
    S[Source commit] --> B[Trusted build]
    B --> A[Immutable artifact digest]
    B --> E[SBOM + provenance + signature]
    A --> D[Development deployment]
    E --> D
    D --> T[Staging verification]
    T --> P[Production approval]
    P --> R[Production deployment]
    A --> R
    E --> R
    R --> H[Observed health + version inventory]
~~~

### Promotion rules

1. Build from an identified source revision.
2. Produce the artifact and record its digest; never overwrite an existing digest.
3. Generate SBOM/provenance/signature per organizational policy.
4. Deploy that exact artifact digest to dev.
5. Run tests and attach evidence to the digest.
6. Promote the **exact same digest** to staging, applying staging config.
7. Clear health/acceptance gates, then obtain production approval.
8. Deploy the exact same digest to production; only environment config, secret references, and bindings differ per contract.
9. Read back the observed digest from runtime and reconcile against the release manifest.

**Promoting the same artifact does not mean copying dev config to production.** Environment configs, workload identities, endpoints, quotas, and secret references must differ, while being independently versioned and validated.

### When rebuilding is unavoidable

Some systems must build per environment or bake config into artifacts. If so, document why config cannot be externalized, trace each artifact to its source/build inputs, and run full verification gates against the actual production digest. Never assume two builds from the same commit produce identical bytes if toolchains, dependencies, timestamps, or build environments drift.

## 5. Tags, Semantic Versions, and Digests: Using Each in Its Proper Role

| Mechanism | Useful for | Risk |
| --- | --- | --- |
| Git commit SHA | Identifying source revisions | Does not by itself prove the artifact came from that commit |
| Semantic version | Communicating API/release compatibility to humans | Can be reused or mislabeled |
| Container tag | Human-readable artifact lookup | Mutable unless registry enforces immutability |
| Container digest | Pinning exact image contents | Hard for humans to read without linked metadata |
| Build ID | Pipeline troubleshooting | Subject to CI retention limits |
| Release ID | Grouping artifacts/configs/evidence | Requires schema and uniqueness enforcement |
| Deployment revision | Tracking apply history | Does not necessarily equal code version |

### Recommendations

- Use **semantic versioning** where products promise API compatibility or public releases.
- Use **commit SHAs** to link source.
- Use **digests** as deployment artifact identifiers.
- Use **release IDs** to group components and evidence.
- Use **deployment operations/revisions** to trace apply history.
- Never use pod names, ReplicaSet hashes, or timestamps as primary business versions.

An image digest alone does not communicate API compatibility. When consumers need API version info, publish explicit compatibility metadata or OpenAPI contracts without leaking sensitive internal build details onto public endpoints.

## 6. Provenance, SBOM, and Artifact Evidence

Cross-environment tracking must also answer **where an artifact was built, from which source, with which toolchain, and whether it meets policy**.

### Types of evidence

- **Build provenance/attestation:** binds the artifact to source revision, builder identity, build parameters, and trusted workflow.
- **SBOM (Software Bill of Materials):** inventory of packages/dependencies detected in the artifact with tool/format metadata.
- **Signature:** cryptographic proof signed by an accepted identity.
- **Vulnerability scan results:** findings tied to digest, scanner/version, and scan timestamp.
- **Policy evaluation:** decision allowing the artifact into an environment under a specific policy revision and evidence.
- **Test evidence:** unit/integration/contract/load/security test runs bound to that artifact or release candidate.

### Do not treat old scan results as permanent clearance

A digest is immutable, yet threat intelligence and vulnerability databases evolve daily. Production policies may require **re-evaluating evidence** on promotion or on a schedule. Store scanner versions, DB timestamps, exceptions, and expirations—never just `scan=passed`.

### Policy gate example

~~~text
Allow production promotion only if:
  artifact digest is immutable and present in approved registry
  provenance identifies an approved builder and source revision
  signature verifies against trusted identity
  SBOM is available and policy-compatible
  vulnerability evaluation is within freshness window
  required tests are linked to the same artifact digest
  release approval is valid for this service and environment
~~~

This is **illustrative policy logic**, not syntax for any single tool. Organizations must define severity thresholds, exception workflows, and trusted evidence sources.

## 7. Per-Environment Config Must Be Versioned Independently

The same artifact can run across dev, staging, and production with distinct configurations. Reproducibility holds provided every configuration has a **revision, owner, and schema**.

| Config category | Dev | Staging | Production |
| --- | --- | --- | --- |
| API endpoints | Sandbox/dev dependencies | Staging services | Production dependencies |
| Database bindings | Dedicated dev DB | Staging DB with sanitized data | Authorized production DB |
| Feature flags | Bounded experimentation | Pre-release validation | Controlled rollouts |
| Resource profiles | Low cost, tight quotas | Production-like for testing | SLO/capacity-driven |
| Secrets | Dev secret references | Staging secret references | Production secret references |
| Network exposure | Internal/test-only | Private test routes | Approved exposure |
| Telemetry | Suitable debug logs, short retention | Load/acceptance evidence | SLO/incident retention policies |

### Keep secret values out of version records

Release records should hold `secretRef` or authorized binding identities, never plaintext tokens or passwords. If secret rotation occurs without changing the application artifact, the catalog still needs safe visibility into **secret binding revision/rotation timestamps** to aid auth debugging.

### Configurations across environments must share one schema

If dev treats `timeoutMs` as a string while the production adapter parses an integer, promotion breaks. Enforce versioned schemas, validate prior to deploy, and test adapters across every environment. Never let one environment silently drop a field another enforces.

## 8. Deployment Revisions and Observed Versions

A single deploy can touch multiple resources across several steps. A **deployment record** ties the operation, desired state, and observed runtime together.

### Recommended fields

| Field | Purpose |
| --- | --- |
| `deploymentId` | Unique ID for one apply operation |
| `serviceRef` / `environment` | Target entity and scope |
| `releaseId` | Requested release |
| `artifactDigest` | Intended artifact |
| `configRevision` | Environment configuration |
| `runtimeProfileVersion` | Platform contract |
| `desiredRevision` | Accepted desired state |
| `observedRevision` | Runtime state read back from provider |
| `startedAt` / `completedAt` | Timeline |
| `actor` / `approvalRef` | Who requested and under which approval |
| `status` / `reason` | State and failure/progress reason |
| `healthEvidenceRef` | Post-deploy verification evidence |

### Desired does not equal observed

Suppose GitOps merged a new image digest while old pods continue serving because image pulls fail. The catalog must display the new desired release alongside the old observed release and the reason. Never mark the service's live version updated simply because a PR merged.

### Deployment status JSON example

~~~json
{
  "deploymentId": "deploy-prod-1842",
  "serviceRef": "component:default/orders-api",
  "environment": "production",
  "releaseId": "orders-api-2026.12.01.3",
  "desired": {
    "imageDigest": "sha256:EXPECTED_DIGEST",
    "configRevision": "orders-config-prod-r52",
    "runtimeProfile": "http-standard@3.2.0"
  },
  "observed": {
    "imageDigest": "sha256:CURRENT_DIGEST",
    "readyReplicas": 2,
    "totalReplicas": 3
  },
  "status": "PROGRESSING",
  "reason": "One new replica is not ready"
}
~~~

This JSON is illustrative. `CURRENT_DIGEST` may differ from expected; surface that as a rollout in progress rather than claiming every instance already runs the desired version.

## 9. What Is Health? Separating Process, Workload, and Business Health

"Healthy" spans multiple distinct layers:

| Layer | Question | Typical signals |
| --- | --- | --- |
| **Process health** | Is the process alive and not needing a restart? | Liveness/process supervisor |
| **Instance readiness** | Can this instance take new work? | Readiness, ready endpoints |
| **Workload health** | Does the Deployment/job have enough instances and progressing rollouts? | Available/ready replicas, failed jobs |
| **Service health** | Do requests/messages meet latency, success, and throughput? | SLIs/API metrics, queue lag |
| **Business health** | Are business outcomes actually completing correctly? | Order completion, reconciliation correctness |
| **Dependency health** | Are DBs, brokers, gateways, and identity responding? | Dependency metrics, error rates |
| **Platform health** | Are DNS, CNI, gateways, schedulers, and telemetry working? | Platform SLIs and controller statuses |

A pod passing liveness 200 yet returning HTTP 500 on every request is **unhealthy at the service layer**. A worker with low CPU and an alive process while queue lag climbs continuously is also failing its business objective. An API receiving zero traffic may show zero errors until tested with synthetic requests.

### Health must align with workload goals

- HTTP API: request success/latency/traffic/saturation.
- Worker: backlog, oldest message age, processing success, retries/DLQ, and throughput.
- Scheduled job: last successful logical period, duration, missed deadlines, and output validation.
- Stateful data service: availability, replication lag, backup/restore evidence, storage pressure.
- Platform component: controller availability, DNS resolution, gateway route acceptance, telemetry ingestion.

Never collapse every workload into a single CPU-based health score.

## 10. Readiness and Liveness Do Not Replace SLIs/SLOs

In Kubernetes, readiness and liveness have distinct impacts: readiness controls traffic routing; repeated liveness failures trigger container restarts. Startup probes delay other probes during initialization. Probes must reflect app behavior and runtime semantics.

| Mechanism | Purpose | What NOT to infer |
| --- | --- | --- |
| Startup probe | Allows slow startup within budget | Passing startup does not prove business correctness |
| Readiness | Adds/removes instance from active pool | Passing readiness does not prove p99 meets target |
| Liveness | Detects processes needing restart | Dependency outages should not auto-trigger restarts |
| Synthetic check | Exercises a representative path from a vantage point | One check does not represent every user/region |
| SLI/SLO | Measures service quality over a window | Does not replace root-cause debugging |

### Avoid probe-driven restart storms

If liveness endpoints ping the database, a DB outage forces every replica to restart in lockstep, amplifying recovery load. Liveness should reflect recoverable local process health; readiness can check traffic-serving prerequisites per contract; SLIs measure real user impact.

### Health status requires timestamps

A dashboard showing `Healthy` from a probe 40 minutes ago without freshness metadata is dangerous. Every health observation should include `observedAt`, source, scope, freshness window, and an explicit unknown state when data is stale/missing. **Missing metrics do not mean healthy.**

## 11. Designing SLIs/SLOs for Online Services

For `orders-api`, common SLIs include:

- **Availability/success rate:** proportion of valid requests completing successfully per clear definitions.
- **Latency:** p50/p95/p99 or chosen percentiles by request class.
- **Traffic:** request rate and distribution by route/consumer.
- **Saturation:** CPU, memory, connection pools, thread pools, queuing, and dependency pressure.
- **Correctness:** valid business results, such as orders recorded accurately.

SLOs should reflect user impact and measurability. Never invent a lofty availability target simply because a dashboard exists; define owners, measurement windows, exclusions, targets, and error-budget policies.

### Do not equate pod uptime with API availability

Three ready pods do not guarantee successful requests if gateways, auth services, or databases fail. Conversely, a single pod restart causes zero user errors when enough healthy replicas absorb traffic smoothly. Measure SLIs **as close to consumer/business outcomes as possible**, pairing them with lower-layer telemetry for diagnostics.

### Example SLI definition

~~~text
SLI: successful_orders_api_requests
Numerator:
  eligible HTTP requests that return an allowed successful outcome
Denominator:
  all eligible requests received by the service
Window:
  rolling 30 days
Exclusions:
  explicitly documented client cancellation/health probes
Owner:
  team-checkout
Source:
  gateway + application request metrics
~~~

This sample definition must be refined around business semantics. Never strip dependency-caused 5xx errors out of the denominator just to make an SLI look greener while users still experience failures.

## 12. Health Contracts for Workers and Scheduled Jobs

Background workloads rarely have a simple HTTP request URL. Track **task progress and deadlines**.

### Background workers

| SLI/metric | Question |
| --- | --- |
| Queue depth/backlog | How many messages are waiting? |
| Oldest message age | How long has the oldest message waited? |
| Processing throughput | How many tasks complete per time unit? |
| Success/retry/DLQ rate | How many tasks succeed, retry, or get quarantined? |
| Consumer lag/partition health | Are consumers keeping up with the broker? |
| In-flight task duration | Are tasks hanging or timing out? |
| Business idempotency outcomes | Do redelivered messages cause duplicate side effects? |

A worker can pass liveness/readiness while **business health fails** if oldest message age blows past deadlines. Alert on age/lag and business goals, not just CPU.

### Scheduled jobs

- `lastSuccessfulRunAt` and `lastSuccessfulBusinessPeriod`.
- `nextScheduledAt` and time zone.
- `runDuration`, `queueWait`, `deadlineMissed`.
- `attemptCount`, `retryReason`, `outputValidation`.
- `overlapPrevented` and `backfillStatus`.

A job before its scheduled time is completely normal. A job that exited 0 while emitting bad output or skipping a data period cannot be called healthy. **Business results need dedicated validation.**

## 13. Aggregated Health: Never Let One Green Badge Hide Real Problems

Portals often display a single Healthy/Degraded/Unhealthy badge. That helps quick scanning, yet can mask underlying failures.

### Reference status model

| Status | Meaning |
| --- | --- |
| `HEALTHY` | Mandatory health gates pass with sufficiently fresh data |
| `DEGRADED` | Some SLI/warning thresholds tripped while service keeps running |
| `UNHEALTHY` | Critical criteria violated; user impact or outage |
| `DEPLOYING` | Release rolling out; display health split by revision/traffic |
| `UNKNOWN` | Telemetry missing, stale, or verifier not running |
| `NOT_APPLICABLE` | Signal does not apply to this workload kind |
| `MAINTENANCE` | Inside a published maintenance window |
| `BLOCKED` | Policy/capability/approval blocking operation |

Never collapse `UNKNOWN` into `HEALTHY`. Nor should a dev warning automatically look like a production outage. Health aggregators must record **policy version, thresholds, environment, and workload kind** used.

### Split health by revision

During a canary, the stable revision can stay healthy while the canary fails. A service-level badge may remain green if canary traffic is small, so the portal must surface canary health separately and allow rollout gates to halt. Never bury a failing canary under an aggregate "service healthy."

## 14. Active Health Checks from Multiple Vantage Points

A synthetic check validates a journey from a specific location and identity. For example:

- Internal probe from a consumer namespace verifying DNS, TLS, and calling `orders-api`.
- Gateway probe checking hostname/path and authentication.
- Consumer contract test verifying API response/schema.
- Worker canary message testing broker binding, processing, and acks.
- Scheduled job dry-run or test period checking schedules and outputs.

### Vantage point determines meaning

A request succeeding inside the same pod does not prove external users through the gateway can connect. A private DNS lookup from `cluster-a` does not prove VPN workstations or `cluster-b` share the same DNS view. Always record **probe location, network, identity, endpoint, and timestamp**.

### Synthetics must not trigger real side effects

Use health endpoints, test accounts, isolated data, or idempotent operations. Never submit real payment orders every minute just to measure availability. Where business journeys must be tested, enforce test modes and clear cleanup/retention rules.

## 15. Version and Health in the Service Catalog

The service catalog lets developers and operators quickly answer **which version each service runs, who owns it, and how each environment is doing**.

### Recommended display fields

| Group | Suggested fields |
| --- | --- |
| Identity | Service ref, owner, tier/criticality, dependencies |
| Source | Repository, commit SHA, branch/tag per release policy |
| Build | Build ID, builder profile, build timestamp |
| Artifact | Registry, digest, signature/evidence refs |
| Release | Release ID, approvals, changelog |
| Environment | Dev/staging/prod, config revision, runtime profile |
| Deployment | Desired/observed release, rollout ID, start/end times |
| Health | Healthy/degraded/unknown, SLI/SLO, last observation |
| Evidence | Test reports, SBOM, provenance, policy outcome |
| Operations | Dashboards, logs/traces, runbooks, on-call route |
| Lifecycle | Current, deprecated, retiring, retired |

### Never turn the catalog into a secret store

The catalog should store **scoped references and metadata**, never tokens, private keys, secret values, raw customer payloads, or private internal endpoints exposed to unauthorized audiences. Private endpoints may appear only to users authorized for that environment.

### Metadata needs sources and timestamps

A `version=2.4.1` field with no source can be stale or wrong. Link back to release/deployment records and display `lastObservedAt`. When ingesting from multiple systems, define a clear source of truth per field so CI, GitOps, and runtime controllers do not overwrite one another.

## 16. Dev → Staging → Production Promotion with Explicit Gates

A release pipeline can span these stages:

~~~mermaid
flowchart TD
    A[Commit + review] --> B[Build immutable artifact]
    B --> C[SBOM, provenance, signature]
    C --> D[Dev deploy]
    D --> E[Unit/integration/smoke tests]
    E --> F[Staging promotion with same digest]
    F --> G[Contract, load, security, migration checks]
    G --> H{Staging gates pass?}
    H -->|No| X[Stop + investigate]
    H -->|Yes| I[Production approval]
    I --> J[Canary / progressive rollout]
    J --> K{Production health gates pass?}
    K -->|No| R[Pause / rollback / roll forward]
    K -->|Yes| L[Complete rollout + publish observed release]
~~~

### Evidence behind gates

- Valid artifact digest, signature, provenance, and SBOM.
- Unit/integration/contract tests tied to that exact artifact.
- Environment config schema validation.
- Verified migration/backward compatibility.
- Passing staging smoke/load tests.
- Active approval matching service/environment/release.
- Production canary SLIs within defined bounds.
- Observed runtime digest/config revision matching desired post-rollout.

**Every gate needs an owner and a purpose.** Avoid rubber-stamp approvals lacking meaningful verification signals.

## 17. Deployment Strategies and Their Health Impact

| Strategy | How it works | Health to monitor | Trade-offs |
| --- | --- | --- | --- |
| Rolling update | Replaces instances in batches | Ready/available, errors, capacity | Two revisions run concurrently |
| Blue-green | Prepares new stack then cuts traffic | Full smoke tests, routing, data compatibility | Requires parallel capacity |
| Canary | Shifts partial traffic to new revision | Per-revision/cohort SLIs | Requires traffic splitting and sufficient metrics |
| Recreate | Stops old before starting new | Downtime window, startup/restore | Causes planned outage |
| Shadow traffic | Mirrors live requests to new revision | Latency/errors/output diffs | Must prevent duplicate side effects |
| Feature flag rollout | Same artifact, toggles by cohort | Flag-segmented business metrics | Config/flag drift and compatibility |

### Rolling updates do not automatically yield zero downtime

A Deployment with `maxUnavailable: 0` can still stall on missing quotas/node capacity; bad readiness can route traffic to unready pods; database migrations can break the old revision mid-rollout. Availability depends jointly on **app behavior, runtime capacity, routing, and dependencies**.

### Canaries need explicit halt criteria

For example, if canary error rates or p99 exceed stable beyond thresholds over a statistically meaningful traffic window, pause rollout. Derive thresholds from SLOs and baselines rather than arbitrary numbers. Under low traffic, supplement with synthetic/contract checks instead of drawing statistical conclusions from a handful of requests.

## 18. Health Gates: Separating Rollout Faults from Environment Faults

A new deployment can fail due to a bad image, app crash, missing quota, dependency outage, or shared platform fault. Classify root causes so the right team responds.

| Symptom | Signals to inspect | Investigation direction |
| --- | --- | --- |
| Image pull failure | Registry auth, digest/tag, networking | Artifact registry/identity |
| CrashLoopBackOff | App logs, exit code, OOM, config | Application/runtime |
| Pods Pending | Events, requests, quotas, node constraints | Capacity/tenant/platform |
| Readiness failing | Endpoints, startup, dependencies | Application/health contract |
| Gateway 503 | Ready backends, routes/controllers | Runtime/network/gateway |
| Errors only in canary | Release diff, config, dependency calls | Application/release owner |
| Many services failing together | DNS/CNI/gateway/identity changes | Shared platform |
| Health telemetry missing | Collectors/backends/permissions | Observability platform |
| Bad SLOs despite green probes | Business paths, downstream latency | Service/dependency owner |

### Never auto-roll back blindly when every metric goes red

If a database outage breaks all revisions simultaneously, rolling back the app will not fix the DB and adds rollout churn. Health gates need **reason codes and fault-domain signals**. Policies should pause rollouts when health telemetry is missing instead of falsely passing or rolling back blindly.

## 19. Rollback, Roll-Forward, and Stateful Data

Rolling back code is usually far easier than rolling back data. If the new revision already wrote schema changes or side effects the old revision cannot understand, swapping back to the old image digest can worsen the outage.

### Database expand-and-contract strategy

1. **Expand:** add columns/tables/indexes compatible with both old and new code.
2. **Deploy compatible code:** new code runs cleanly across old/new schemas during transition.
3. **Backfill:** migrate data in batches, watching correctness/lag.
4. **Switch reads/writes:** shift logic after verifying data integrity.
5. **Contract:** drop old schema only after all old consumers/workers upgrade and rollback windows close.

### Questions before rolling back

- Can the old revision read the current schema?
- Which messages and side effects did the new worker revision already commit?
- Were new event formats published that older consumers cannot parse?
- Did a feature flag already write data in a new format?
- Can config roll back without losing secrets/bindings or policies?
- Is a roll-forward hotfix or disabling a feature flag safer than reverting the image?

**Never declare rollback safe just because the pipeline can redeploy the prior image.** Compatibility contracts and data plans are mandatory.

## 20. Worker Release Health: Track Both Revisions and Message Correctness

During worker rollouts, old and new consumers share consumer groups, impacting rebalances, partition ownership, throughput, and message semantics.

### Required gates

- Accurate artifact digest and config revision.
- Environment- and identity-appropriate queue/topic bindings.
- Clean worker startup and consumer registration.
- No abnormal spikes in lag or oldest message age.
- Retry/DLQ rates within baseline bounds.
- Verified idempotency and event schema compatibility.
- Proper drain/ack behavior during scale-downs and rollouts.
- Downstream connection/transaction saturation stays within limits.

### Event schema compatibility

New producers may add fields or change semantics. Because old and new consumers run concurrently mid-rollout, enforce compatible schema evolution (e.g., optional fields with sensible defaults) or explicit versioning/migration workflows. Never assume "all workers update instantaneously" when deployments roll progressively.

### Business health

A worker throwing zero exceptions can still be unhealthy. Track **completion accuracy, oldest message age, retry counts, DLQs, and side-effect correctness**. A worker churning out messages fast while issuing duplicate payments is failing badly despite high throughput.

## 21. Release Health for Scheduled Jobs

A scheduled job deploys a revision once yet executes only on schedule. Health tracking must distinguish **job definition**, **registered schedule**, and **individual runs**.

| Object | Version/state to store |
| --- | --- |
| Job definition | Artifact digest, config revision, runtime profile |
| Schedule | Cron/timezone/concurrency policy and schedule revision |
| Run | Run ID, logical period key, start/end, attempt |
| Output | Destination, validation result, record counts within allowed scope |
| Business completion | Completed business period, deadline, and owner |

### Do not conflate schedule health with run success

A CronJob can be properly scheduled while its latest run failed. A job awaiting its very first scheduled execution is not unhealthy just because `lastSuccess` is empty. Dashboards should present `NOT_RUN_YET`, `SCHEDULED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `MISSED_DEADLINE`, or `UNKNOWN` with explicit definitions.

### Re-runs and backfills

Re-running a period requires logical period keys and idempotency so outputs never double. When deploying a new revision, in-flight runs may finish or terminate per policy. Record **per-run artifact digests** independently; updating the catalog's job definition does not mean historical runs used that new revision.

## 22. Tracking Dependencies and Cross-Service Compatibility

An individually healthy service may rely on a failing API, database, queue, or schema registry. Release tracking must maintain **dependency graphs and compatibility data**.

### Service dependency record

- Consumer service ref and owner.
- Provider service/data resource ref.
- Contract/API/event schema version.
- Environment binding.
- Authentication/authorization profile.
- Network route and timeout/retry budgets.
- Compatibility ranges or supported versions.
- SLOs/criticality and incident links.

### Never build a dependency graph purely from hostnames

Hostnames may point to shared gateways, aliases, or load balancers, telling nothing about which API contract consumers use. Rely on explicit service references, catalog relations, runtime bindings, and controlled telemetry. Avoid inferring dependencies blindly from every raw network socket, which introduces noise and leaks topology.

### Promotions must check consumer compatibility

When `orders-api` modifies response fields or event schemas, staging gates should run consumer contract tests. A provider release can look healthy while breaking consumers. API versioning, semantic compatibility, and deprecation windows must be owned by service owners.

## 23. Multi-Environment Version and Health Views

Never settle for a single `version` and `health` column in the service catalog. One service may run digest A in dev, B in staging, and A in production during canaries or rollbacks. Maintain **inventory per environment and revision**.

### Illustrative summary table

| Environment | Desired release | Observed artifact | Rollout | Health | Notes |
| --- | --- | --- | --- | --- | --- |
| Development | `release-3.4.0` | Digest A | Complete | Healthy | Smoke passed |
| Staging | `release-3.4.0` | Digest A | Complete | Degraded | Latency gate warning |
| Production | `release-3.3.2` | Digest B | Stable | Healthy | New release not promoted |
| Production canary | `release-3.4.0` | Digest A on small cohort | Paused | Unhealthy | Error gate exceeded threshold |

Values illustrate presentation only. You cannot declare `3.4.0` "in production" merely because one canary cohort runs it. Surface **traffic/instance percentages**, cohorts, and stable revisions.

### Promotion matrix

Each environment demands tailored evidence:

- Dev: builds, unit, integration, and smoke tests.
- Staging: consumer contracts, load, migrations, security, and operational tests.
- Production: approvals, policy freshness, canary SLIs, rollout capacity, and rollback readiness.

Never skip staging or production gates because "it deployed in dev" or "staging was green" when production carries different policies, data, or networks.

## 24. Self-Service APIs for Version Inventory and Health Status

An IDP can expose query and promotion endpoints such as:

~~~text
GET  /v1/services/{serviceRef}/releases
GET  /v1/services/{serviceRef}/environments
GET  /v1/deployments/{deploymentId}
GET  /v1/services/{serviceRef}/health
POST /v1/releases/{releaseId}/promotions/validate
POST /v1/releases/{releaseId}/promotions/apply
GET  /v1/operations/{operationId}
~~~

These endpoints are **illustrative**. Real APIs must enforce authn/authz per service/environment and return only authorized metadata.

### Responses must distinguish

- **Requested:** which release the user asked to promote.
- **Approved:** whether release/evidence cleared policy gates.
- **Desired:** what state the control plane aims to apply.
- **Observed:** what artifact/config the provider currently runs.
- **Health:** latest measurements and SLI-based status.
- **Freshness:** timestamps, sources, windows, and missing data.
- **Operation:** pending, applying, verifying, ready, partial failure, or blocked.

### Idempotency and revisions

Retrying promotion with the same idempotency key and payload must return the existing operation; reusing a key with a changed payload must fail. If production's revision changed after the plan was generated, return a conflict requiring re-planning. Approvals must bind tightly to release, environment, diff, and expiration—never reused loosely.

## 25. Rollout State Machine and Health Gates

Every deployment operation needs an explicit state machine:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATED
    VALIDATED --> APPROVAL_PENDING
    APPROVAL_PENDING --> APPLYING
    VALIDATED --> APPLYING
    APPLYING --> PROGRESSING
    PROGRESSING --> VERIFYING
    VERIFYING --> READY
    PROGRESSING --> PAUSED
    VERIFYING --> PAUSED
    PAUSED --> ROLLING_BACK
    PAUSED --> ROLLING_FORWARD
    ROLLING_BACK --> RECOVERED
    ROLLING_FORWARD --> VERIFYING
    APPLYING --> PARTIAL_FAILURE
    PROGRESSING --> PARTIAL_FAILURE
    PARTIAL_FAILURE --> RECONCILING
    RECONCILING --> VERIFYING
    VALIDATED --> BLOCKED
    APPROVAL_PENDING --> BLOCKED
~~~

This is a **reference state model**. Production systems need terminal/canceled states and sound retry semantics. Never transition to `READY` simply because a controller accepted the apply; health gates and observed versions must pass.

### Mandatory gates

- Desired artifact digest observed at the provider.
- Instances/replicas pass readiness per workload contract.
- Smoke/synthetic checks pass from appropriate network vantages.
- Canary SLIs stay within bounds over sufficient traffic.
- Dependency health shows no release-induced harm.
- Runtime config/schema revisions match.
- Evidence is fresh and approvals remain valid.

If telemetry is missing or stale, transition to `UNKNOWN`/`PAUSED` or verification-pending rather than defaulting to pass.

## 26. Handling Partial Failures and Reconciliation

A promotion can partially succeed: desired state updated yet some pods stay pending; gateway shifted traffic while catalog registration failed; release records exist yet health verifiers timed out.

### Principles

1. Record operation ID before side effects.
2. Persist resource IDs and per-step statuses.
3. Retry idempotent steps instead of blindly re-running the whole pipeline.
4. Read back provider state before recreating resources.
5. Never delete adopted resources/data just because a secondary step failed.
6. Separate app failures, platform failures, policy denials, and telemetry outages.
7. Provide timeouts/escalations and clear owners for stuck operations.

### Examples

If the deployment already runs the right digest while the catalog API times out, mark `RUNTIME_VERIFIED_CATALOG_PENDING`. Once the catalog recovers, a reconciler updates metadata from observed state without redeploying just to turn the catalog green.

If one pod fails image pull, observed state still shows the old digest or missing image; never tag the whole service with the new desired release. Surface per-revision replica counts and failure reasons in the portal.

## 27. Rollback and Recovery Driven by Health Evidence

Define rollback triggers ahead of rollouts:

- Error rate climbs past threshold over sufficient traffic.
- p95/p99 latency violates SLOs or approved baselines.
- Canary business outcomes drop (e.g., successful orders fall).
- Worker oldest message age rises steadily or DLQ/retries spike.
- Job misses deadlines or fails output validation.
- Release drives dependency saturation.
- Security/policy violations surface.

### Decision workflow

1. Pause rollout and preserve per-revision/cohort evidence.
2. Isolate whether fault stems from app revision, config, dependencies, or shared platform.
3. Verify schema/data compatibility before rolling back.
4. If rollback is safe, shift traffic/redeploy prior revision and observe.
5. If rollback is unsafe, favor roll-forward hotfixes or disabling features via valid toggles.
6. Confirm business recovery and update catalog/incident records.

**Never roll back a shared platform controller just because one app release broke** without evidence implicating the shared controller. Conversely, if multiple services fail simultaneously right after a platform rollout, investigate the platform fault domain immediately.

## 28. Drift and Freshness: Displayed Versions Must Be Trustworthy

Drift can arise between Git desired state, release records, runtime observed state, and the catalog. A service catalog omitting timestamps and sources creates false confidence.

| State | Example | Handling |
| --- | --- | --- |
| Desired = observed | Matching digest/config | Normal |
| Desired newer, observed older | Rollout incomplete | Display progressing |
| Observed differs outside rollout | Manual edit/controller drift | Reconcile and audit |
| Catalog stale | Catalog ingest failed | Flag freshness unknown |
| Runtime inventory missing | Provider API error/permissions | Never claim verified version |
| Approved rollback | Observed reverts per operation | Log history and reason |
| Canary cohort differs from stable | Two digests intentionally coexist | Display per cohort/traffic share |

### Do not wipe out legitimate differences

HPA adjusting current replicas under load is not app-release drift. A canary intentionally runs two digests simultaneously. Approved exceptions may run settings differing from profile defaults. Compare **against field owners and desired semantics**, not naive whole-YAML diffs.

### Data freshness

Every observation should carry:
- `observedAt` and provider/collector source.
- Environment, cluster/region, and cohort.
- Artifact digest/config revision.
- Health signal and measurement window.
- Telemetry status: fresh, stale, missing, or delayed.

If provider APIs become unreachable, the UI must report **unable to verify current state** rather than leaving a green Healthy badge up indefinitely.

## 29. Security and Access Control for Version/Health Metadata

Release metadata often exposes internal details: repositories, build topologies, package vulnerabilities, internal endpoints, environment names, or incident notes. Catalogs and APIs need audience-scoped access control.

### Principles

- Public endpoints expose only approved version details; avoid leaking commit/build internals unnecessarily.
- SBOMs, provenance, and vulnerability findings are visible only to authorized roles.
- Never store secret values or tokens inside release manifests, logs, or evidence.
- Deployment approvals record real actor/approver identities, scopes, and expirations.
- Artifact signature verification uses platform-managed trust roots.
- Health checks never leak stack traces, dependency credentials, or customer data.
- Metric labels avoid PII and unbounded cardinality.
- Audit records enforce clear retention, integrity, and access policies.

### Public health endpoints

A public `/healthz` exposing dependency names, cluster names, or internal topology leaks reconnaissance data. Separate simple public liveness, internal readiness/dependency diagnostics, and authenticated operations endpoints. Never expose one debug endpoint full of internals to every audience.

## 30. Metrics and Dashboards: Viewing Releases, Runtime, and Business Together

| Category | Suggested metrics | Question |
| --- | --- | --- |
| Release flow | Build-to-dev, dev-to-staging, staging-to-prod durations | Are promotions stalling? |
| Deployments | Success/failure, duration, rollback rate, stuck ops | Are runtime applies reliable? |
| Version inventory | Desired/observed digest coverage, stale catalog counts | Do we know true running versions? |
| Artifact security | Signature/provenance/SBOM coverage, scan freshness | Do artifacts carry full evidence? |
| Online health | Request success, p95/p99, traffic, saturation | Are users getting good service? |
| Worker health | Lag, oldest age, throughput, retries/DLQ | Is async work finishing on time? |
| Job health | Last successful period, duration, missed deadlines | Are business periods completing? |
| Canary | Per-cohort error/latency deltas | Is the new release regressing? |
| Dependencies | DB connections, broker throttles, downstream errors | Where is the bottleneck? |
| Platform | DNS/gateway/collector availability | Are shared capabilities healthy? |
| Developer experience | Time to first verified deployment, support tickets | Is the golden path helping? |

Standardize metric units, labels, aggregations, and sources. Never measure deployment success solely by CI pipeline exit codes: an operation can pass CI yet fail at the provider, or clear runtime readiness while degrading business SLIs.

### Dashboards should allow drill-down

- Service summary per environment.
- Release timeline and artifact evidence.
- Deployment operations and per-revision/cohort breakdown.
- Health signals/SLIs/SLOs and observation timestamps.
- Dependencies and platform capability versions.
- Runbooks, incidents, and owners.

Never place raw order IDs, customer IDs, tokens, or request IDs in metric labels. Keep correlation IDs in access-controlled logs and traces.

## 31. Testing Releases, Versions, and Health Across Environments

### Test matrix

| Test | Expected evidence |
| --- | --- |
| Source-to-artifact linkage | Digest traces back to exact commit/build |
| Immutable artifact promotion | Identical digest runs across dev/staging/prod |
| Signature/provenance | Verifies trusted builder identity and source |
| SBOM/policy freshness | Evidence bound to digest within freshness window |
| Environment config validation | Schemas and bindings match each environment |
| Desired/observed inventory | Provider readback aligns post-rollout |
| Readiness/liveness | Accurate semantics without restart storms |
| Synthetic access | Valid DNS/TLS/auth from chosen vantages |
| Canary SLIs | Gates evaluate per cohort over valid windows |
| Worker compatibility | Event schemas, idempotency, redelivery |
| Scheduled job correctness | Logical periods, deadlines, output validation |
| Database migrations | Old/new apps compatible across transition |
| Rollback rehearsal | Safe recovery paths for code/config/data |
| Partial failures | Reconciliation avoids duplicate resources |
| Stale telemetry | Status switches to UNKNOWN/PAUSED instead of passing |
| Catalog accuracy | Versions/health show sources and `observedAt` |
| Access controls | Unauthorized consumers blocked from sensitive metadata |

### BDD: promoting the same digest

~~~text
Given: release R contains artifact digest D and verified evidence
And:   dev already ran D and passed smoke/contract tests
When:  release R promotes to staging and then production
Then:  every environment observes the exact same artifact digest D
And:   each environment applies its own config revision and secret bindings
And:   each deployment records release ID, approval, and observed revision
And:   promotion is blocked if the digest changes or evidence expires
~~~

### BDD: canary health gate

~~~text
Given: production stable runs digest A
And:   canary cohort receives digest B
And:   SLO-backed health gates are configured
When:  canary error rate/latency/business outcomes breach thresholds
Then:  the rollout pauses automatically per policy
And:   the catalog shows A stable, B canary, and the pause reason
And:   operators have evidence to roll back or roll forward
And:   release B is never marked production-wide READY
~~~

### BDD: missing telemetry

~~~text
Given: a deployment is in the verifying stage
And:   health collectors stop reporting within the freshness window
When:  gates evaluate canary SLIs
Then:  status shifts to UNKNOWN or PAUSED
And:   the system refuses to mark health PASS
And:   the operation reports the telemetry source and last observedAt
~~~

Run load/fault tests in scoped sandboxes/tenants; production chaos experiments require dedicated programs with blast-radius caps and formal approvals.

## 32. Comprehensive Scenario: Checkout Releases Across Three Environments

**Context:** Checkout owns `orders-api` and `payment-events-worker`; Finance owns `daily-reconciliation`. The IDP provides project templates, runtime profiles, the service catalog, self-service promotion APIs, and telemetry.

### Step 1 — Build release

Commit `8f42a6d` is reviewed and built by a trusted builder. CI produces image digest D, SBOM, provenance, and signature. Release record `orders-api-2026.12.01.3` links all evidence together.

### Step 2 — Deploy dev

The IDP deploys D to development with the dev database and dev workload identity. Smoke tests, health checks, and consumer contract tests run. The catalog displays desired/observed digest D, dev config revision, and runtime profile. If readiness fails, dev does not count as verified merely because the build succeeded.

### Step 3 — Promote staging

The same digest D promotes to staging. Staging config points to isolated staging endpoints/databases—never copying dev secrets. Staging runs load tests, API contracts, event compatibility, migration rehearsals, and worker redelivery tests. If p99 or queue age violates acceptance criteria, promotion halts.

### Step 4 — Production approval

Production approval binds release ID, digest D, config revision, change summary, risk, test evidence, and expiry. Policies verify signature/provenance freshness, vulnerability exceptions, runtime profiles, quotas, and dependency compatibility.

### Step 5 — Production canary

The gateway shifts a small cohort to digest D or the rollout controller updates a subset of instances. The catalog displays old stable digest and canary digest D separately. Health gates watch request errors/latency, DB saturation, and business order outcomes. If health data goes stale, rollout pauses rather than reusing old green data.

### Step 6 — Complete or recover

Once gates pass, traffic ramps up and observed production release updates. On failures, pause and assess schema-compatible rollback. If migrations already altered data irreversibly, rolling forward with a hotfix can be safer. The catalog retains both rollout history and recovery actions.

### Step 7 — Post-release monitoring

During observation windows, monitor error budgets, queue lag, DLQs, job deadlines, and dependency health. A release does not finish when CI turns green; it finishes when **runtime and business outcomes are verified against the contract**.

## 33. Common Anti-Patterns

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Recording only tag `latest` | Impossible to tell exact bytes running | Pin digests + source/build metadata |
| Rebuilding per environment | Dev/staging/prod can run different binaries | Build once, promote immutable artifacts |
| Green pipeline = healthy production | Misses provider/traffic/business failures | Runtime readback + SLI gates |
| Single version field in catalog | Hides differing configs/releases/cohorts | Version inventory per env/revision |
| Readiness 200 = healthy business | API may return business errors | SLIs and business outcome checks |
| Omitting health timestamps | Stale badges stay green forever | Freshness windows and UNKNOWN |
| Rollback only swaps images | Schemas/data/events may break compatibility | Expand-contract and recovery plans |
| Blending canary with stable metrics | Regressions on small cohorts get masked | Per-revision/traffic-split health |
| Measuring workers purely on CPU | Misses lag/DLQs and correctness bugs | Backlog, age, retries, idempotency |
| Job exit 0 = successful period | Bad outputs or missed periods go unseen | Output/business validation |
| One-time scan lasts forever | Threats and findings go stale | Re-evaluate under freshness policies |
| Catalog synthesizes URLs/versions | Inaccurate or stale metadata | Ingest from provider/CI sources of truth |
| Missing telemetry passes gates | Unverified rollouts proceed blindly | Transition to UNKNOWN/PAUSED |
| Auto-rolling back on every error | Can worsen data or dependency outages | Fault-domain classification |
| Storing secrets in release manifests | Leaked credentials in catalogs/logs | Secret references and workload identity |

## 34. Checklist for Multi-Environment Version and Health Tracking

### Versions and artifacts

- [ ] Source commit, build ID, immutable artifact digest, and release ID linked.
- [ ] Artifact provenance, signature, SBOM, and scan evidence attached to digest.
- [ ] Same artifact promotes across environments, or clear justification exists for separate builds.
- [ ] Application config, runtime profiles, and secret bindings versioned independently.
- [ ] Mutable tags never serve as sole proof of running versions.

### Deployment and promotion

- [ ] Deployment records track desired/observed revisions, actors, approvals, and operation IDs.
- [ ] Promotion gates cover environment rules, artifact evidence, compatibility, and health.
- [ ] Canary/rolling/blue-green strategies define SLI gates and pause/rollback criteria.
- [ ] Database/event migrations carry compatibility and recovery plans.
- [ ] Partial failures support idempotency, reconciliation, and resource readback.

### Health and observability

- [ ] Process, readiness, workload, service, business, and platform health separated.
- [ ] Online services, workers, and jobs maintain tailored health contracts/SLIs.
- [ ] Synthetic checks record vantage point, identity, endpoint, and timestamp.
- [ ] Health statuses enforce freshness; stale/missing data transitions to UNKNOWN.
- [ ] Canary health displayed by revision/cohort without being hidden by stable metrics.
- [ ] Catalog displays environments, artifact/config/runtime versions, health, and sources.
- [ ] Metrics contain no secrets/PII or unbounded-cardinality labels.

### Governance and DX

- [ ] APIs distinguish requested/approved/desired/observed/health states.
- [ ] Approvals bind to release, environment, diff, evidence, and expiry.
- [ ] Developers have direct links to logs, metrics, traces, runbooks, and owners.
- [ ] Service catalog discloses metadata scoped by permissions and freshness.
- [ ] Tests cover promotion, canaries, rollbacks, telemetry outages, and drift.
- [ ] Separate procedures handle dependency/platform incidents vs. app incidents.

### Self-study questions

1. Why is a Git tag `v2.4.1` insufficient proof that production runs tested code?
2. If dev and staging share a digest yet have different config revisions, does that violate immutable promotion?
3. If pod readiness passes while API error rates climb, how should aggregated health display status?
4. Why does an in-cluster health check fail to prove public/private endpoints work for all consumers?
5. When canary and stable run two digests simultaneously, what must the catalog show to avoid confusion?
6. Why can a database migration render rolling back to an older image unsafe?
7. If health telemetry drops out mid-rollout, why must the gate refuse to pass?
8. A worker's throughput rises while DLQ counts and duplicate side effects also climb—is the release healthy?
9. What status should represent a scheduled job before its first scheduled run arrives?
10. How do you distinguish a newly desired version from an old observed version after an image pull failure?

**Conclusion:** tracking application versions and health across multiple environments is the platform capability that reveals **what was released, what is actually running, and which business goals the service meets**. An IDP must connect source revisions, artifact digests, evidence, config/runtime profiles, deployment operations, and observed health; support promoting identical artifacts across dev, staging, and production; and enforce health gates tailored to APIs, workers, and scheduled jobs. When version inventory, the service catalog, SLIs/SLOs, rollouts, and recovery share one verifiable contract, developers gain faster self-service and operators gain the evidence needed to detect, isolate, and recover safely.

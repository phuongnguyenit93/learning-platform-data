# Evaluating a Sample Service and Creating a Deployment Strategy Decision Dossier

> **Chapter:** Capstone Practice  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — compares Recreate, Rolling Update, Blue-Green, and Canary deployment strategies based on downtime, resource, and risk requirements. Learners practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or the cloud.

## Capstone Objectives

This capstone requires learners to evaluate a sample service from business requirements to architecture, data, infrastructure, operations, and recoverability. The final outcome is a **Deployment Strategy Decision Dossier** backed by reasoning and evidence, not merely selecting a strategy name.

Upon completion, learners can:

1. Gather and classify requirements for downtime, SLO, load, data, security, cost, and operability.
2. Describe the service topology and identify components involved in the release.
3. Compare Recreate, Rolling Update, Blue-Green, and Canary under the same set of assumptions.
4. Calculate capacity headroom, peak resources, and the impact of running two versions concurrently.
5. Assess API, database schema, event, cache, session, and protocol compatibility.
6. Select a primary strategy, a fallback strategy, and explain conditions that would change the decision.
7. Design health gates, traffic shifting, observability, pause, rollback, and forward recovery.
8. Create a runbook executable in an isolated lab environment.
9. Build a test plan and store evidence for peer review and reproduction.
10. Present the decision to a technical review board and defend trade-offs with data.

## 1. Overall Mission

You are the DevOps/SRE engineer responsible for releases of Catalog API, a service supporting an e-commerce application for looking up and updating product information. The development team is preparing to release version v2. The service is currently running stably, but the new version modifies several data fields, updates cache key generation, and adds events for the search system.

Your mission:

- Evaluate the four deployment strategies.
- Choose the strategy best suited to the service's requirements.
- Identify conditions under which the chosen strategy is no longer safe.
- Design a release plan, health gates, observability, pause, and rollback.
- Prove that data remains compatible during the window when both versions run concurrently.
- Produce a decision dossier clear enough for another engineer to execute and review.

There is no single answer for every organization. Grading depends on applying the assumptions correctly, proving trade-offs, identifying risks, and building a viable recovery path.

## 2. Sample Service Profile: Catalog API

### 2.1. Business Context

Catalog API serves the product listing page, product detail page, search, and several catalog update operations. The service is called by web/mobile backends and internal services.

Assumed parameters for the exercise:

| Attribute | Value |
|---|---|
| Service | Catalog API |
| Release | Current v1, candidate v2 |
| Runtime | Stateless container on Kubernetes or an equivalent cloud platform |
| Production topology | One region, two availability zones |
| API replicas | 6 Pods during normal hours |
| Peak traffic | 1,200 requests/second |
| Average traffic | 250 requests/second |
| SLO availability | 99.95% monthly |
| Latency objective | p95 under 250 ms for read requests |
| Error budget gate | Must not exceed 0.1% application errors within the observation window |
| Database | Managed PostgreSQL, shared by API and worker |
| Cache | Managed Redis |
| Async processing | Queue/topic for search index update events |
| Release cadence | Once or twice per week |
| Rollback objective | Restore serving capability within 10 minutes |
| Downtime tolerance | Maximum 30 seconds for routine releases |
| Data retention | Catalog and audit history must be preserved |

The figures above are capstone assumptions, not benchmarks or commitments from any cloud provider. In a real environment, replace them with measured metrics and approved SLOs.

### 2.2. Components and Data Flow

Catalog API consists of:

- **HTTP API:** reads and updates products.
- **PostgreSQL:** stores products, categories, and audit records.
- **Redis:** caches product details and category lookups.
- **Event producer:** emits events when products change.
- **Search worker:** consumes events and updates the search index.
- **Gateway/Ingress:** routes requests to the API.
- **Observability:** metrics, logs, traces, dashboards, and alerts.
- **CI/CD:** builds images, scans, signs artifacts, deploys, and records release entries.

Typical update flow:

1. Client sends a product update request.
2. API authenticates and validates the request.
3. API writes a transaction to PostgreSQL.
4. API emits an event via an outbox or an appropriate guaranteed-publishing mechanism.
5. Search worker processes the event and updates the index.
6. Cache is invalidated or refreshed according to policy.
7. Client reads the updated product from the API.

Note: PostgreSQL, Redis, and the queue are shared dependencies. Running two API versions concurrently can increase connections, produce different cache keys, or emit payloads that older workers do not yet understand.

### 2.3. Changes in v2

Candidate v2 includes the following changes:

- Adds the **normalized_name** field to support search.
- Adds a **visibility** status with a new value.
- **ProductUpdated** event includes additional fields and version metadata.
- Cache key changes from prefix **catalog:v1:** to **catalog:v2:**.
- API adds an endpoint to read data with new filters.
- Some legacy response fields are retained during the initial phase.
- Search worker will be updated in a separate release after the API.

These changes introduce mixed-version risks. During rollout, API v1 and v2 may run concurrently; worker v1 may continue receiving events; data written by v2 may be read back by v1.

### 2.4. Infrastructure Assumptions

- Kubernetes supports Deployments, Services, readiness/liveness probes, and PodDisruptionBudgets.
- Gateway can shift traffic between backends using a configured mechanism.
- A dedicated lab namespace and test database/schema can be created.
- Images are pinned by digest.
- Stable and candidate can run concurrently for a period if quota is sufficient.
- PostgreSQL and Redis are not automatically duplicated per API version.
- All hands-on actions run only in the lab; never run destructive commands on production.

If the platform does not support native weighted routing, learners must document how to simulate it and its limitations.

## 3. Requirements Analysis Before Strategy Selection

Do not select a strategy based solely on a desire for "zero downtime." Translate requirements into measurable conditions.

### 3.1. Functional and Operational Requirements

| Category | Requirement | Verification Method |
|---|---|---|
| Availability | Release does not cause downtime exceeding 30 seconds | Synthetic requests and availability timeline |
| Latency | Read p95 under 250 ms | Per-version dashboard |
| Errors | Application errors under 0.1% during the gate window | Per-version error rate |
| Capacity | Stable can still handle peak load if candidate is removed | Load test and headroom |
| Data | No loss of product/audit records | Invariant/checksum queries |
| Events | No lost or duplicate-processed events | Event ID, outbox, and deduplication |
| Compatibility | v1 and v2 coexist safely | Mixed-version contract tests |
| Rollback | Recovery within 10 minutes | Timed rehearsal |
| Security | Deploy only verified artifacts | Digest, signature, provenance policy |
| Observability | Able to distinguish stable/candidate | Release/version labels |
| Cost | Peak overlap stays within budget | Resource/cost estimate |
| Audit | Every promotion/rollback records actor and timestamp | Release record |

### 3.2. Distinguishing Mandatory and Desired Requirements

Label each condition:

- **Must:** if unmet, the release must not proceed.
- **Should:** expected to be met; exceptions require an owner and justification.
- **Could:** improvements if budget and platform permit.

For example:
- Data integrity is a Must.
- Per-version actual traffic share visibility is a Must if Canary is chosen.
- Keeping two full warm environments may be a Should because it increases cost.
- Automated advanced anomaly analysis may be a Could if reliable manual gates remain in place.

### 3.3. Identifying Disqualifying Conditions

Some requirements can disqualify a strategy before scoring:

- If two versions cannot run concurrently and downtime is acceptable, Recreate may be a practical choice.
- If per-request traffic splitting is required but the gateway does not support it and no alternative router exists, weight-based Canary is not feasible.
- If v2 writes a database format that v1 cannot read, any strategy with a mixed-version window requires changing migration ordering or adding compatibility first.
- If capacity is insufficient for two environments, full-footprint Blue-Green may exceed budget.
- If candidate health cannot be verified per version, automated promotion based on aggregate metrics should not be used.

Document disqualifying conditions explicitly in the dossier; do not mask them with scores.

## 4. Establishing a Pre-Release Baseline

### 4.1. Baseline Measurements Required

Before deploying the candidate, collect at least one representative baseline window:

- Request rate and traffic mix.
- Error rate per endpoint.
- p50/p95/p99 latency.
- CPU/memory and restarts.
- Database connections, query latency, locks, and saturation.
- Redis hit/miss, latency, and evictions.
- Queue age/lag, retries, and DLQ.
- Search indexing delay.
- Business success rate.
- Actual active replicas and capacity headroom.

### 4.2. Baseline Manifest

Record:

| Metadata | Value to Record |
|---|---|
| Release ID | Unique release identifier |
| Stable image | Registry URI and digest |
| Config revision | Configuration ID/version |
| Schema version | Current migration |
| Event schema | Producer/consumer version |
| Gateway revision | Route/controller revision |
| Feature flags | Snapshot revision and scope |
| Dataset | Fixture version/seed |
| Traffic profile | Request mix, RPS, duration |
| Cluster | Version, region, node pool |
| Dependency | PostgreSQL/Redis/queue version or tier |
| Start time | Timestamp and timezone |

Do not store secret values or raw personal data in the manifest.

### 4.3. Example Run Manifest

```yaml
run:
  id: catalog-capstone-2026-11-30-01
  service: catalog-api
  scenario: strategy-comparison
  stable:
    version: v1
    image: registry.example.com/catalog-api@sha256:1111111111111111111111111111111111111111111111111111111111111111
  candidate:
    version: v2
    image: registry.example.com/catalog-api@sha256:2222222222222222222222222222222222222222222222222222222222222222
  config_revision: catalog-config-v8
  database_schema: 10
  event_schema: 3
  dataset: catalog-fixture-v4
  traffic_profile: catalog-mixed-v2
  environment: lab-catalog-capstone
```

Digests and IDs are placeholder data. When practicing, use real digests built and verified in the lab.

## 5. Capacity and Cost Analysis

### 5.1. Calculating Baseline Capacity

Assume 6 API Pods can serve a peak of 1,200 RPS while keeping p95 within SLO. In practice, verify this with load testing and do not assume traffic distributes evenly.

Calculate average request load per Pod under an even distribution assumption:

\[
1200 / 6 = 200 \text{ RPS/Pod}
\]

If stable must retain enough capacity to handle full peak load when the candidate is removed, the stable fleet must have a minimum capacity equivalent to 1,200 RPS, plus headroom per organizational policy.

Do not treat theoretical aggregate capacity as safe capacity if the database or Redis saturates before the API.

### 5.2. Capacity During Rolling Update

Rolling Update may run additional Pods according to **maxSurge**. With 6 replicas and **maxSurge: 2**, up to 8 Pods may run during the overlap phase, depending on the controller and rollout state.

Calculate:
- CPU/memory requests and limits for 8 Pods.
- Total database connection pool across 8 Pods.
- Total Redis connections.
- Total concurrent requests.
- HPA min/max and quotas.
- Node capacity to schedule surge Pods.

If each Pod has a max pool of 40 connections, the configured upper bound is 320 connections when all 8 Pods hit pool max simultaneously. This is a configuration upper bound, not a forecast of actual connections. Compare this against the PostgreSQL connection budget and other workloads.

### 5.3. Capacity During Blue-Green

Blue-Green may keep 6 Blue Pods and 6 Green Pods running concurrently, totaling 12 Pods before cutover or during the rollback window.

Calculate:
- Peak CPU/memory of both fleets.
- Connection pools of both fleets.
- Cache warm-up.
- Test traffic to Green.
- Cost of keeping Green warm.
- Capacity when Blue must absorb all traffic again after rollback.

If the database is shared, Blue-Green does not double database capacity, yet both API versions can consume connections and query throughput concurrently.

### 5.4. Capacity During Canary

Canary typically requires a smaller candidate footprint than full Blue-Green, but traffic share does not equal instance share.

For example, if the candidate receives 10% of requests:
- The candidate may still need at least one Pod.
- Heavy endpoints may consume a disproportionate share of resources.
- Sticky sessions or long-lived connections may skew traffic share.
- The candidate may open a minimum connection pool even when receiving few requests.

Measure actual request share and resource consumption per version instead of inferring Pod count from routing percentage.

### 5.5. Resource Worksheet

Complete the following table for each strategy:

| Resource | Baseline | Recreate peak | Rolling peak | Blue-Green peak | Canary peak |
|---|---:|---:|---:|---:|---:|
| API Pods | 6 | | | | |
| CPU request | | | | | |
| Memory request | | | | | |
| DB connections | | | | | |
| Redis connections | | | | | |
| Queue consumers | | | | | |
| Temporary storage | | | | | |
| Gateway/backend resources | | | | | |
| Estimated cost | | | | | |

Do not fill in by guessing if measurement is possible. When using assumptions, mark them as estimates and state how to verify them.

## 6. Comparing the Four Strategies on the Same Service

### 6.1. Recreate

**Execution:** stop v1, deploy v2, wait for readiness, then reopen traffic.

Pros:
- Relatively simple to operate.
- Does not require maintaining two application fleets for long.
- No window where API v1 and v2 serve concurrently if stop-before-create ordering is executed properly.
- May fit incompatible changes when a maintenance window is available.

Cons:
- Creates a gap in request serving.
- In-flight requests may be interrupted.
- Client retries may create duplicates if operations are not idempotent.
- Rollback requires redeploying v1 and inspecting state written by v2.
- Unsuitable for very low downtime tolerance.

Specific risks:
- Database migration ran, but v2 fails to start.
- API temporarily has no Ready endpoints.
- Client retries cause a load spike after the service returns.
- Workers/queues continue processing events under the old version.

### 6.2. Rolling Update

**Execution:** replace v1 Pods with v2 incrementally, keeping the Service and controller managing replicas.

Pros:
- Reduces or avoids downtime if readiness, capacity, and app compatibility are configured properly.
- Does not require two full environments.
- Easy to use with stateless Deployments.
- Provides controller progress tracking and rollout history.

Cons:
- Two versions coexist during rollout.
- Requires version compatibility across database, cache, events, and API.
- Pod surge increases resource and connection usage.
- Rollout can stall if candidate Pods fail to become Ready.
- Traffic share does not necessarily match an exact percentage.

Specific risks:
- v2 writes data that v1 cannot read.
- Worker v1 receives v2 events.
- HPA scaling and surge occur simultaneously, exceeding quotas.
- Pods become Ready while business operations fail.

### 6.3. Blue-Green

**Execution:** deploy Green separately, test it, then switch routes from Blue to Green; keep Blue for rollback.

Pros:
- Green can be tested before receiving user traffic.
- Cutover can be fast if suitable routing primitives are available.
- Blue environment remains ready to switch back to.
- Easy to distinguish resources and release versions.

Cons:
- May nearly double application capacity during overlap.
- Requires a clear routing/cutover mechanism.
- Database, cache, and event state may still be shared.
- Switching routes does not reverse committed side effects.
- If Green writes incompatible data, switching back to Blue can increase errors.

Specific risks:
- Blue and Green write data concurrently without single-writer coordination.
- Separate cache namespaces cause cache misses.
- Cutover routes do not converge uniformly.
- Keeping Blue too long incurs cost, while deleting it early removes the rollback path.

### 6.4. Canary

**Execution:** candidate receives a small portion of traffic or a small cohort, then increases gradually as health gates pass.

Pros:
- Limits initial blast radius.
- Allows observing candidate under real traffic.
- Can pause or set weight to 0 when guardrails fail.
- Suitable for releases requiring regression risk reduction.

Cons:
- Requires routing/cohort capability.
- Requires per-version telemetry and sufficient sample size.
- Increases analytical complexity.
- Stable and candidate run concurrently, so mixed-version risk still exists.
- Actual traffic share may differ from configured weight.

Specific risks:
- Candidate receives an unrepresentative sample.
- Aggregate error rate masks candidate errors.
- Long-lived connections remain pinned to the old backend.
- Candidate writes data before route rollback occurs.

### 6.5. Summary Comparison Table

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Downtime | May incur downtime | Typically low if configured properly | Can be very low with clean cutover | Typically low |
| Peak resource | Lower without overlap | Increases by surge | Typically highest | Increases by candidate footprint |
| Blast radius | Potentially entire service on switch | Incremental per Pod | Potentially all traffic at cutover | Limited by cohort/weight |
| Mixed-version window | Low or none at API tier | Yes | Yes | Yes |
| Routing complexity | Low | Low–moderate | Moderate–high | High |
| Code rollback | Redeploy v1 | Roll back to previous revision | Route back to Blue | Set candidate weight to 0 |
| Data rollback | Not automatic | Not automatic | Not automatic | Not automatic |
| Required observability | Availability timeline | Version-aware health | Blue/Green health and routing | Version-aware metrics and sample size |
| Best suited for | Maintenance windows | Stateless, backward-compatible | Clear cutover needed, sufficient capacity | Blast radius reduction with telemetry |

Do not treat this table as a fixed ranking. Actual suitability depends on the controller, gateway, data, load, quotas, and operational capability.

## 7. Designing Pre-Rollout Data Compatibility

### 7.1. Database Expand-Contract

For the **normalized_name** field, the plan can be:

1. Expand migration: add a nullable column and appropriate index.
2. Deploy compatible code: v1 does not fail when the column exists; v2 can read both old and new records.
3. Backfill: compute normalized names for existing records in checkpointed batches.
4. Switch writers: v2 writes the new field after required consumers/readers are compatible.
5. Verify: compare record counts, null counts, checksums, and business invariants.
6. Contract: apply NOT NULL or drop old fields only after the rollback window closes and no v1 dependencies remain.

Do not run destructive migrations before verifying all active versions.

### 7.2. Event Schema Compatibility

v2 adds version metadata to **ProductUpdated**. Requirements:
- Consumer v1 ignores unknown fields if allowed by the schema contract.
- Producer must not send new enums/values that consumer v1 mishandles.
- Use a schema registry or contract tests where appropriate.
- Events carry an ID and idempotency key.
- Outbox/retries must not drop events.
- DLQ and replay are controlled.

If the worker has not been updated yet, keep the payload compatible or release a compatible worker before enabling new producer behavior.

### 7.3. Cache Migration

The new **catalog:v2:** prefix requires a plan:
- Can v2 read v1 cache entries or always fall back to the database?
- Can the new cache be warmed before receiving traffic?
- Will cache misses push the database beyond capacity?
- Will v1 continue writing to the old cache?
- When can the old namespace be deleted?
- Can rollback read current cache/state?

One option is dual-read during the transition period, while avoiding stale data and cache stampedes.

### 7.4. Session and API Contract

Confirm:
- v2 responses retain fields still used by v1 consumers.
- Legacy API clients continue working.
- Pagination/cursor semantics do not change unexpectedly.
- Session/token formats remain compatible.
- Feature flags have safe defaults.
- Error responses and retry semantics do not cause duplicate updates.

### 7.5. Compatibility Matrix to Attach

| Producer/Writer | Consumer/Reader | Result | Evidence |
|---|---|---|---|
| API v1 | Expanded schema | | |
| API v2 | Expanded schema | | |
| API v2 event | Worker v1 | | |
| API v2 event | Worker v2 | | |
| Cache v1 value | API v2 | | |
| Cache v2 value | API v1 | | |
| Data written by v2 | API v1 rollback | | |

If any combination is incompatible, change the release order or keep the feature disabled until compatibility is achieved.

## 8. Scoring Strategy Selection

### 8.1. Defining Criteria and Weights

Example weights for Catalog API:

| Criterion | Weight | Question |
|---|---:|---|
| Availability/downtime | 25% | Does it meet the downtime tolerance? |
| Data compatibility/rollback | 20% | Does it protect state and the recovery path? |
| Blast radius | 15% | Does it limit impact if the candidate fails? |
| Capacity/cost | 15% | Does it fit within the resource/cost budget? |
| Operational complexity | 10% | Can the team operate it reliably? |
| Observability/control | 10% | Is there sufficient data to make decisions? |
| Release speed | 5% | Does it meet required release times? |
| **Total** | **100%** | |

Weights are illustrative. Learners may adjust them but must justify why. Do not alter weights after seeing scores to force a particular strategy to win.

### 8.2. Rating Scale

Use a 1–5 scale:

| Rating | Meaning |
|---:|---|
| 1 | Does not meet requirement or unacceptable risk |
| 2 | Weakly meets requirement; needs major changes or exceptions |
| 3 | Partially meets requirement with clear mitigations |
| 4 | Meets requirement well with controllable residual risk |
| 5 | Meets requirement very well with supporting evidence |

Higher scores are better for each criterion. For complexity/simplicity, a score of 5 means easier to operate.

### 8.3. Sample Scoring Table

The table below is an illustrative example to teach reasoning, not measured results for Catalog API. Learners must score independently after completing capacity, compatibility, and routing assessments.

| Criterion | Weight | Recreate | Rolling | Blue-Green | Canary |
|---|---:|---:|---:|---:|---:|
| Availability | 25 | 1 | 4 | 5 | 5 |
| Data compatibility/rollback | 20 | 2 | 3 | 3 | 3 |
| Blast radius | 15 | 1 | 3 | 2 | 5 |
| Capacity/cost | 15 | 5 | 4 | 2 | 4 |
| Operational simplicity | 10 | 4 | 4 | 3 | 2 |
| Observability/control | 10 | 2 | 3 | 4 | 5 |
| Release speed | 5 | 4 | 4 | 4 | 3 |

Compute the weighted total score:

\[
Score = \sum_{i=1}^{n} Weight_i \times \frac{Rating_i}{5}
\]

With percentage weights, divide the sum by 100 to normalize to a 1–5 scale. A spreadsheet or calculation table can be used.

Do not let a total score override a Must requirement. If a strategy fails the downtime requirement or lacks a data rollback path, it can be disqualified despite a high total score.

### 8.4. Sensitivity Analysis

Test changing assumptions:
- If downtime tolerance increases from 30 seconds to 10 minutes, does the choice change?
- If quota is insufficient to run Blue and Green concurrently, how does Blue-Green's score change?
- If the gateway does not support traffic splitting, is Canary still viable?
- If v1 cannot read data written by v2, what condition must be fixed first?
- If peak traffic doubles, does stable have enough capacity during rollback?
- If release cadence increases to daily, which strategy's operational cost becomes significant?

A sound decision explicitly states the envelope of assumptions under which it remains valid.

## 9. Decision Dossier Template

The dossier must contain enough information for a reviewer to understand, challenge, and execute the decision.

### 9.1. Decision Summary

Fill in:
- Service and release.
- Selected primary strategy.
- Fallback strategy.
- Two or three most important reasons.
- Must conditions.
- Residual risks.
- Decision owner.
- Review date and validity period.

### 9.2. Requirement Register

| ID | Requirement | Must/Should/Could | Metric/threshold | Owner | Evidence |
|---|---|---|---|---|---|
| R-01 | Downtime | Must | | | |
| R-02 | p95 latency | Must | | | |
| R-03 | Error rate | Must | | | |
| R-04 | Data integrity | Must | | | |
| R-05 | Rollback time | Must | | | |
| R-06 | Peak capacity | Must | | | |
| R-07 | Cost | Should | | | |
| R-08 | Auditability | Should | | | |

### 9.3. Architecture and Dependency Map

Attach:
- Component diagram.
- Request flow.
- Event flow.
- Shared state inventory.
- Database/schema ownership.
- Routing control point.
- Observability path.
- External dependencies and quotas.

### 9.4. Strategy Comparison

For each strategy, document:
- Specific implementation on the chosen platform.
- Downtime and traffic behavior.
- Peak resource/cost.
- Mixed-version window.
- Data compatibility.
- Health gates.
- Rollback steps.
- Risks and mitigations.
- Disqualifying conditions.

### 9.5. Decision Rationale

Answer:
1. Why does the chosen strategy satisfy all Must requirements?
2. Why are the remaining options less suitable under current assumptions?
3. What risks remain?
4. What evidence must be gathered before production?
5. Which changed assumptions would alter the decision?

## 10. Phased Sample Release Plan

A release plan should define gates before execution.

### Phase A — Prepare

- Lock down source commit and artifact digest.
- Verify signature, provenance, SBOM, and vulnerability policy.
- Review configuration and feature flags.
- Complete expand migration.
- Confirm v1/v2 compatibility.
- Check quotas and capacity.
- Verify backup/restore or recovery points.
- Check dashboards and alerts.
- Identify release owner and incident contact.

**Gate A:** no remaining blockers on artifacts, data compatibility, capacity, or observability.

### Phase B — Deploy Candidate

- Deploy candidate according to the strategy.
- Wait for readiness/startup health.
- Run smoke tests and contract tests.
- Check dependency access and permissions.
- Verify actual image digest.
- Do not increase traffic until the candidate passes health gates.

**Gate B:** candidate is healthy and running the approved artifact/config.

### Phase C — Observe

Monitor:
- Per-version error rate.
- p95/p99 latency.
- Actual request/traffic share.
- Database/Redis saturation.
- Queue lag/retries/DLQ.
- Business invariants.
- Pod restarts/readiness.
- Resource headroom.
- Data compatibility.

**Gate C:** sufficient samples and observation window completed; all Must metrics are within thresholds.

### Phase D — Promote or Rollback

If passed:
- Increase traffic or complete rollout step by step.
- Verify stable/candidate version distribution.
- Retain rollback artifacts and configs.
- Monitor post-promotion.

If failed:
- Pause.
- Reduce candidate exposure or roll back per runbook.
- Inspect in-flight connections/events.
- Verify data and side effects.
- Log incident/release record.

### Phase E — Close

- Confirm no new traffic reaches the retired version.
- Drain old connections and workers.
- Complete backfill.
- Contract schema only after the rollback window closes.
- Clean up candidate resources per retention policy.
- Archive evidence, timeline, and lessons learned.

## 11. Health Gates and Stop Conditions

### 11.1. Gate Examples

The following thresholds are capstone examples and must be calibrated using real baselines and SLOs:

| Signal | Proceed Condition | Pause/Rollback Condition |
|---|---|---|
| Candidate error rate | Below 0.1% and not significantly worse than baseline | Exceeds 0.1% over a sufficiently large sample |
| p95 latency | Below 250 ms | Continuously exceeds SLO |
| Readiness | All candidate replicas Ready | Readiness fails or restart loop |
| DB saturation | Connections/query latency within budget | Pool/locks/latency exceed thresholds |
| Redis | Hit rate and latency near baseline | Miss storm or abnormal evictions |
| Queue | Lag/retries stable | DLQ/age rising continuously |
| Data integrity | Invariants/checksums pass | Missing/duplicate/corrupt records |
| Capacity | Stable has sufficient rollback headroom | Stable cannot absorb full traffic back |
| Routing | Actual share close to desired after convergence | Route fails to converge or hits wrong backend |

### 11.2. Minimum Sample and Observation Window

Do not decide promotion based solely on a timer. Define:
- Minimum request count.
- Minimum successful business operations.
- Observation window.
- Representative load across endpoints/tenants.
- Time sufficient to observe scheduled/background work.
- Metrics pipeline ingestion latency.

If the candidate only received 10 requests, a zero error rate is insufficient to prove safety.

### 11.3. Hard and Soft Guardrails

- **Hard guardrail:** violation triggers immediate exposure halt or rollback per runbook.
- **Soft guardrail:** requires pause, analysis, and decision by the release owner.
- **Informational signal:** logged but does not automatically halt.

For example, data corruption, authorization bypass, and duplicate financial side effects are hard guardrails. A slight latency increase still within SLO may be a soft guardrail depending on policy.

## 12. Hands-On Lab Runbook

### 12.1. Environment Preparation

- Dedicated namespace, e.g., **lab-catalog-capstone**.
- Stable and candidate image digests.
- Test database/schema.
- Test Redis namespace/prefix.
- Test queue/topic.
- Dedicated gateway route.
- Synthetic fixtures.
- Traffic generator.
- Dashboards and log filters.
- ResourceQuota and cleanup TTL.

Do not use production secrets or customer data.

### 12.2. Pre-Run Verification

The following commands are read-only examples:

```bash
kubectl get namespace lab-catalog-capstone
kubectl get deployment,service,pods -n lab-catalog-capstone
kubectl get events -n lab-catalog-capstone --sort-by=.lastTimestamp
```

Verify:
- Correct namespace.
- Correct artifact digests.
- Stable is Ready.
- Test dependencies are reachable.
- Dashboard is receiving telemetry.
- Traffic generator is idle.
- ResourceQuota is sufficient for the scenario.

### 12.3. Executing the Strategy

Learners run at least one strategy end-to-end and simulate two additional strategies at a level appropriate to the lab. For each run, record:
- Start/end timestamps.
- Release ID.
- Image digest.
- Config/schema version.
- Desired/actual traffic share.
- Errors/latency.
- Peak resources.
- Decision gate outcomes.
- Pause/rollback events.
- Data validation results.

### 12.4. Cleanup

After practicing:
- Stop the traffic generator.
- Return routes to stable or a safe state.
- Confirm no remaining candidate traffic.
- Save evidence.
- Reset schema/fixtures by run ID.
- Delete test namespaces/resources upon completion.
- Verify no stray queues, bucket prefixes, DNS records, or external resources remain.

Cleanup must not delete logs/evidence needed for review.

## 13. Detailed Rollback Plan

### 13.1. Rollback Triggers

Define explicit triggers:
- Candidate breaches error/latency hard gates.
- Data integrity check fails.
- Queue DLQ increases above threshold.
- Candidate fails to become Ready by deadline.
- Dependency saturation threatens stable.
- Security/provenance verification fails.
- Release owner declares an incident.

### 13.2. Rollback Sequence

1. Pause promotion.
2. Stop increasing traffic/candidate replicas.
3. If safe, route new traffic back to stable.
4. Check route convergence and open connections.
5. Disable producer/feature behaviors causing incompatible data.
6. Inspect in-flight events, retries, and DLQ.
7. Verify database schema/data state.
8. Choose image rollback, compatibility patch, or forward fix.
9. Run smoke tests and business invariants.
10. Measure recovery time and confirm SLOs.
11. Log release/incident record.

Do not delete the candidate before determining whether evidence needs to be preserved.

### 13.3. Code Rollback and Data Rollback

Code rollback may only change an image or route. Data rollback may require:
- Restoring a snapshot.
- Reversing a migration if safe.
- Backfill/repair.
- Event replay.
- Deduplication.
- Compensation transactions.
- Forward fix.

Do not assume a database migration can be rolled back simply because the migration tool generates a down command. Some changes lose data or are irreversible.

### 13.4. Recovery Objectives

Measure:
- **Time to detect:** from first error to detection.
- **Time to decide:** from detection to pause/rollback decision.
- **Time to route:** time until new traffic stops hitting candidate.
- **Time to recover:** until the service meets SLOs again.
- **Data recovery time:** time to verify/repair data.
- **Rollback success rate:** successful rehearsals out of total attempts.

## 14. Required Deliverables

The capstone dossier must include the following deliverables:

| Deliverable | Minimum Content | Suggested Format |
|---|---|---|
| D1. Service assessment | Context, workload, SLO, topology, dependencies | Markdown/PDF |
| D2. Requirement register | Must/Should/Could, metrics, and owners | Table |
| D3. Strategy comparison | Four strategies, downtime/resources/risk | Table + narrative |
| D4. Capacity worksheet | Baseline, peak overlap, connection budget, cost | Spreadsheet |
| D5. Compatibility matrix | API, schema, event, cache, session | Table |
| D6. Decision dossier | Primary/fallback strategy, rationale, assumptions | ADR/Markdown |
| D7. Release plan | Prepare, deploy, observe, promote, close | Runbook |
| D8. Health gates | Metrics, thresholds, sample/window, actions | Table/policy |
| D9. Rollback plan | Triggers, sequence, data recovery, RTO | Runbook |
| D10. Evidence bundle | Timeline, metrics, logs/traces, test results, digests | Folder/links |
| D11. Reproduction guide | IaC revision, seed, traffic profile, reset | README/runbook |
| D12. Presentation | Decision and trade-off defense | 8–12 slides |

If running real cloud/Kubernetes is not feasible, a simulated lab may be submitted. You must clearly mark what is measured, simulated, or assumed.

## 15. Grading Rubric

Total 100 points:

| Category | Points | Passing Criteria |
|---|---:|---|
| Requirement analysis | 10 | Measurable requirements with Must/Should/Could |
| Architecture understanding | 10 | Accurate topology, dependencies, and shared state |
| Strategy comparison | 15 | All four strategies compared under consistent assumptions |
| Capacity/cost analysis | 10 | Includes peak overlap and dependency budgets |
| Data compatibility | 15 | Includes matrix, migration ordering, and event/cache/session |
| Decision rationale | 10 | Well-reasoned strategy selection and sensitivity analysis |
| Release/health gates | 10 | Clear thresholds, sample sizes, and actions |
| Rollback/recovery | 10 | Includes code/data recovery and rehearsal |
| Evidence/reproducibility | 5 | Traceable artifacts, configs, datasets, and timelines |
| Presentation | 5 | Clear presentation and defense against questions |
| **Total** | **100** | |

### 15.1. Evaluation Tiers

- **90–100: Excellent.** Evidence-backed decision, clear mixed-version control, and data rollback; another engineer can execute it.
- **80–89: Good.** Complete analysis with a few assumptions or evidence items needing supplementation.
- **65–79: Pass.** Reasonable choice but lacks depth in capacity, compatibility, or recovery.
- **Below 65: Fail.** Choice is not tied to requirements or lacks credible runbooks/evidence.

### 15.2. Mandatory Failing Conditions

Even with a high total score, the capstone fails if:
- Artifact identity is not pinned.
- No data compatibility assessment is provided.
- Stable/candidate and actual traffic cannot be distinguished.
- No rollback or forward recovery plan exists.
- Production data/secrets are used in an unauthorized lab.
- Conclusions rely on assumptions presented as measured facts.
- It fails to prove the release can halt when hard guardrails are violated.

## 16. Defense Review Board Questions

The review board may ask:

1. If the candidate receives only 5% of traffic yet errors on 20% of requests, what will the aggregate dashboard show?
2. If route weight is set to 0 but existing HTTP/2 connections remain open, when does the candidate truly stop receiving requests?
3. If v2 has already written `normalized_name` and v1 cannot read it, would you roll back the image immediately? Why or why not?
4. If Blue-Green requires 12 Pods but quota only allows 8, how do you revise the design?
5. If the database connection budget cannot support two full fleets, which strategy carries less risk?
6. If worker v1 does not understand v2 events, how should API and worker release ordering change?
7. If health checks pass but business invariants fail, which gate must win?
8. If the scanner or signature verifier is unreachable during release, should policy fail-open or fail-closed?
9. If the candidate fails only for a tenant with legacy data, how do you choose your sample and reproduction approach?
10. When should you use a forward fix instead of a rollback?
11. If low traffic fails to reach the minimum sample size, can you promote based on a timer?
12. What conditions permit deleting Blue or closing the rollback window?

Answers must cite evidence, trade-offs, and stop conditions; avoid answering with tool names alone.

## 17. Fillable Decision Record Template

```text
DECISION ID:
SERVICE:
RELEASE:
DATE:
OWNER:

1. CONTEXT
- Business objective:
- SLO/downtime:
- Traffic and workload:
- Architecture/dependencies:
- Shared state:

2. REQUIREMENTS
- Must:
- Should:
- Could:
- Hard constraints:

3. OPTIONS
- Recreate:
- Rolling Update:
- Blue-Green:
- Canary:

4. CAPACITY
- Baseline:
- Peak overlap:
- Dependency budget:
- Cost estimate:
- Evidence/assumptions:

5. COMPATIBILITY
- API:
- Database:
- Event:
- Cache/session:
- Protocol:
- Rollback compatibility:

6. DECISION
- Primary strategy:
- Fallback strategy:
- Weighted score:
- Disqualifying constraints:
- Sensitivity analysis:

7. RELEASE PLAN
- Prepare:
- Deploy:
- Observe:
- Promote:
- Close:

8. GUARDRAILS
- Hard:
- Soft:
- Minimum sample:
- Observation window:

9. RECOVERY
- Pause:
- Rollback route/code:
- Data recovery/forward fix:
- RTO:
- Owner:

10. EVIDENCE
- Artifact digest:
- Config revision:
- Dataset/traffic profile:
- Dashboard/log/trace:
- Test report:

11. RISKS AND FOLLOW-UPS
- Residual risks:
- Mitigations:
- Action owner:
- Due date:

12. APPROVAL
- Engineering:
- SRE/Operations:
- Data owner:
- Security:
```

## 18. Example of a Reasoned Conclusion

A dossier might conclude Canary is the primary strategy for an HTTP API if:
- The gateway supports weighted routing and actual traffic share is measurable.
- The candidate emits per-version metrics.
- Sample size is sufficient and traffic is representative.
- Stable has enough capacity to absorb full traffic back.
- v1/v2 are compatible with the expanded schema and event contracts.
- Routes can be paused/rolled back quickly.
- Data integrity is verified after candidate writes.

Rolling Update may be a better fit if the organization prioritizes operational simplicity, the candidate is backward-compatible, controller health checks are strong enough, and percentage-based traffic control is unnecessary.

Blue-Green may win when Green must be tested independently before cutover, overlap capacity is sufficient, and shared state has a compatibility strategy. Recreate may suit workloads with a maintenance window where running two versions concurrently is not possible.

This example conclusion is not a mandatory model answer. Learners must use lab data and platform conditions to determine the strategy.

## 19. Capstone Completion Criteria

The capstone is complete when a reviewer can answer "yes" to the following questions:

- Do I understand what the service does and which components are affected by the release?
- Do I know which requirements are mandatory and how they are measured?
- Do I see all four strategies compared under consistent assumptions?
- Do I understand the peak resource usage and dependency impact of the chosen approach?
- Do I see version compatibility proven for the coexistence window?
- Do I know who/what decides promotion?
- Do I know which metrics trigger a release pause or rollback?
- Do I know how to recover both code and data?
- Can I reproduce the exercise from the artifact/config/dataset/traffic manifest?
- Do I know the assumptions and limitations of the results?

If any answer lacks evidence, mark it clearly as an open item and assign an owner/deadline. Do not turn open items into verified conclusions.

## 20. Self-Check Questions

**Question 1.** Why must the capstone begin with requirements and topology instead of immediately choosing Canary or Blue-Green?

*Answer hint:* A strategy only makes sense once workload, downtime, state, routing, capacity, and operational capability are known. The same strategy name can carry different risks across two services.

**Question 2.** Why can a strategy with a high total score still be disqualified?

*Answer hint:* Unmet Must requirements or hard constraints are disqualifying conditions. Total score must not compensate for data loss, excessive downtime, or a missing rollback path.

**Question 3.** Does a 10% traffic weight mean the candidate uses 10% of resources?

*Answer hint:* No. Minimum instance counts, connection pools, request mix, concurrency, duration, and sticky sessions make resource share differ from traffic share.

**Question 4.** When is rolling back the route insufficient?

*Answer hint:* When the candidate has written data, emitted events, altered cache/session state, or created side effects that the old version cannot understand or reverse.

**Question 5.** Why check producer/consumer compatibility before enabling new events?

*Answer hint:* A new producer can emit fields, enums, or semantics that an older consumer cannot handle safely; errors can accumulate in the queue or corrupt data.

**Question 6.** Should health gates use aggregate metrics or per-version metrics?

*Answer hint:* Per-version metrics are needed so stable traffic does not mask candidate regressions. Aggregate metrics remain useful for viewing overall service impact and SLOs.

**Question 7.** What must happen before contracting an old schema?

*Answer hint:* No old consumers/connections/jobs remain, backfill and invariants pass, the rollback window has closed, and the data owner approves.

**Question 8.** How should measured results be distinguished from assumptions in the dossier?

*Answer hint:* Attach source, timestamp, measurement method, and run ID to measured values; label estimates/assumptions, state how to verify them, and never present them as experimental results.

## Conclusion

A solid deployment strategy decision dossier starts with measurable requirements and real topology. It compares Recreate, Rolling Update, Blue-Green, and Canary on the same workload, accounting for downtime, peak resources, blast radius, routing, mixed-version compatibility, observability, and data recoverability.

The capstone asks learners to make a conditional decision rather than applying any strategy as a universal formula. Pin artifacts and configs, verify schema/event/cache/session compatibility, define health gates and minimum samples, rehearse pause/rollback/forward recovery, and store evidence by release ID. A decision can only be approved when mandatory conditions are met and reviewers can reproduce or verify its key claims.

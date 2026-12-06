# Post-Deployment Verification and Reporting Outcomes Back to Handoff Workflows

## 1. Why is post-deployment verification needed?

A pipeline can deploy an artifact successfully while the application still fails to serve users properly. Containers are running, the deployment controller reports completion, and endpoints return HTTP 200, yet users might still fail to log in, fail to create orders, face unsynchronized data, or have background workers failing to process messages. Thus, a "deploy succeeded" status confirms only part of the release process.

**Post-deployment verification** is the suite of checks executed after an artifact and configuration reach the target environment. Its goal is to prove the new version started, receives traffic properly, completes critical flows, does not degrade SLOs, and provides sufficient evidence to hand off to the team responsible for operations.

Verification results must feed back into the pipeline and the handoff workflow. Pipelines use those results to decide whether to continue rollout, expand traffic, pause release, or roll back. Operations, on-call, and service owners use that evidence to know which version is running, what changed, what residual risks remain, and what to monitor after release.

A complete workflow should answer:

- Which exact artifact and configuration were actually deployed?
- Have all replicas, workers, and related components reached desired state?
- Did technical checks and critical business flows pass?
- Did error rate, latency, throughput, or saturation shift abnormally?
- Have database migrations, message processing, and background jobs completed or reached checkpoints?
- Are there failures requiring rollout halt, rollback, or manual intervention?
- What evidence is stored with the release, and who receives handoff information?
- Are results machine-readable so pipelines and release systems decide consistently?

Post-deployment verification is not glancing at a green dashboard once. It is a formal gate with explicit scope, criteria, observation duration, evidence, and accountable owners.

## 2. Distinguishing deployment completion, verification, and release acceptance

These three states must remain distinct:

| Status | What is confirmed | Examples |
|---|---|---|
| Deployment completion | Platform applied resources and met orchestration rollout criteria | Deployment controller updated all replicas |
| Post-deployment verification | Application and essential flows behave per check criteria | Smoke tests, synthetic transactions, and metrics meet thresholds |
| Release acceptance / handoff | Outcomes, risks, and operational ownership are recorded and transferred | Complete release record, dashboards/runbooks ready, owner acknowledges handoff |

Deployment completion can succeed while verification fails. For instance, all Pods are ready yet the checkout endpoint errors due to a bad secret or database permission. Verification can pass while handoff remains incomplete if release notes, runbooks, or owner acknowledgments are missing.

Also distinguish states across components. An API may pass while workers fail to process messages; a web frontend may deploy while CDNs still serve stale bundles in some regions. Release acceptance should reflect the full actual system scope rather than letting one signal represent everything.

## 3. Building a verification plan before deployment

Do not wait until after deployment to figure out what to check. A verification plan should be defined from the change record or release manifest before running the pipeline.

A solid plan specifies:

| Field | Contents |
|---|---|
| Release identity | Release ID, Change ID, artifact digest, and source revision |
| Target | Service, environment, region, cluster, and namespace |
| Version scope | Old version, new version, and compatibility window |
| Critical paths | Endpoints or business flows that must work |
| Technical checks | Startup, readiness, routing, dependency, and resource checks |
| Business checks | Sample transactions, order creation, payments, job execution, or data outputs |
| SLI/SLO | Error rate, latency, throughput, saturation, and alert thresholds |
| Observation window | Monitoring duration after shifting traffic |
| Stop conditions | Criteria to halt rollout or roll back |
| Evidence | Test results, metric snapshots, log/trace references, and executor |
| Handoff recipients | Service owner, on-call, operations, and related teams |
| Expiry/validity | Time or conditions rendering evidence no longer representative |

Each check needs an owner, timeout, retry policy, and result interpretation rules. A test unable to run because the test environment was unreachable must be distinguished from a test that ran and caught an application defect.

### Selecting checks based on change risk

Static UI changes may require verifying assets, CDN behavior, and page load flows. Database changes need extra schema, query, migration, and data checks. Authentication changes require checking login, token refresh, access controls, and revocation flows. Worker changes require verifying queues, consumer lag, retries, and processing outcomes.

You do not need to run every conceivable check after every deploy. Select a suite covering the change's specific risks, plus baseline smoke checks and key service SLIs.

## 4. Layers of post-deployment verification

Organize checks into layers from fast to deep. Early layers catch basic faults rapidly; deeper layers confirm real behavior and impact.

| Check layer | Objective | Examples |
|---|---|---|
| Infrastructure/deployment | Resources are created and configured properly | Replica count, Pod state, service endpoints, image digest |
| Startup/readiness | Application initializes and accepts requests | Startup probes, readiness endpoints |
| Smoke tests | Basic capabilities work | Health endpoint, simple read query |
| Functional/API tests | Contracts and business behaviors are accurate | Create and read back a test record |
| Synthetic end-to-end | Multi-component user flows succeed | Test login, test order creation |
| Dependency tests | Connectivity and capacity to dependencies fit | Databases, caches, brokers, external APIs |
| Data/migration checks | Schema and data match expected state | Migration version, invariants, row count samples |
| Performance/capacity | No degradation beyond thresholds | p95 latency, throughput, CPU, connection pools |
| Security/configuration | Permissions, secrets, and configs apply properly | Authentication, authorization, certificates |
| Operational readiness | Ready to operate and hand off | Dashboards, alerts, runbooks, on-call owner |

### Smoke tests

Smoke tests are a small, fast check suite confirming the application performs basic operations. Smoke tests should target high-value paths without creating uncontrolled side effects.

For example:

- Call an internal version or health endpoint.
- Read a known test entity.
- Check database connectivity via a lightweight query.
- Verify a broker or queue accepts and acknowledges a test message.
- Verify static assets or primary API contracts are served.

HTTP 200 from an endpoint does not prove all functionality works. Smoke tests must target meaningful endpoints and assert response contents or outcomes, not merely status codes.

### Functional and synthetic tests

Functional tests validate specific API or service behavior. Synthetic tests simulate end-to-end user journeys, potentially traversing gateways, authentication, multiple services, and dependencies.

Synthetic tests must use isolated test tenants or test data, clean up or tag test transactions, and avoid triggering real emails, payments, or unwanted side effects. If a flow cannot run safely in production, verify individual steps via contract and health checks in a representative environment.

## 5. Verifying the state of all workloads

A release can span APIs, workers, cron jobs, schedulers, sidecars, and migration jobs. Identify which workloads must update, which can run old versions within a compatibility window, and which run only on schedules.

Checks should cover:

- Desired replica count versus actual replica count.
- Counts of ready, not-ready, restarting, or pending instances.
- Image digest and application version across instances.
- Deployment revision or rollout generation.
- Worker versions, consumer groups, and subscription status.
- Whether CronJobs/scheduled jobs are running stale versions or getting skipped.
- Whether service discovery and load balancers list correct backends.
- Whether old instances drained and stopped as planned.
- Whether Pods/VMs are misdistributed across fault domains or short on capacity.

Never check only whether the controller reports rollout complete. Reconcile actual version/digest across instances and confirm no old instances linger past the compatibility window.

### Verifying traffic routing

A ready replica is not guaranteed to receive traffic. Conversely, a draining replica may still receive requests due to propagation delay or long-lived connections. Verify:

- Endpoint/backend membership updated.
- New requests reach the right version.
- Traffic across regions or tenants matches policy.
- Sticky sessions or capability-based routing do not misassign cohorts.
- Routes to removed instances no longer exist.
- Long-lived connections and WebSocket/gRPC streams drain per policy.

Response headers or trace attributes carrying release/version tags can confirm which version handled a request. Never expose sensitive details in public headers.

## 6. Checking databases, migrations, and data correctness

Application deployments often accompany schema or data changes. A migration job returning exit code 0 is not enough to prove data readiness.

Verify:

- Current schema version and applied migration revisions.
- Whether migrations completed, are safely re-runnable, and left no partial jobs.
- Expected state of new columns, indexes, constraints, or triggers.
- Backfills reached checkpoints without abnormal backlogs.
- New version's read and write paths yield accurate results.
- Still-running old versions can keep reading/writing data within the compatibility window.
- Replication lag, lock waits, and transaction latency remain within thresholds.
- Core business invariants still hold.

### Checking data with invariants

Rather than merely counting rows, verify business constraints. For example, order totals equal line items plus taxes/fees per rules; every payment record has a matching order; shipment states never transition backward; unique keys have no duplicates.

For large datasets, use sampled checks, partitioned checksums, or batch reconciliations. Document the checked scope and limitations. A passing sample does not prove an entire table is error-free.

### Asynchronous migrations

Long backfills or migrations may continue after the application begins serving traffic. Verification must track progress, processing throughput, errors, and completion criteria. Never mark a migration complete merely because its job was created. Define whether the release can be accepted while the migration is running or must wait for a specific checkpoint.

## 7. Checking dependencies and background tasks

An API can return successful responses while dependencies or workers degrade. Combine dependency health with end-to-end request path results.

Relevant checks can include:

- Database connection pool waits, rejected connections, and query latency.
- Cache hit/miss rates, evictions, memory headroom, and networking.
- Broker producer errors, consumer lag, queue depth, and oldest message age.
- External APIs: timeouts, 429s, retries, and remaining quotas.
- Object storage: read/write permissions and latency.
- Secret manager: secret retrieval health and credential expiration times.
- DNS, certificates, service mesh, and network policies.
- Workers: throughput, retry rates, dead-letter queues, and job completion.

Do not demand every dependency be 100% healthy if the service has an approved degraded mode. Verification should evaluate against service contracts: which dependencies are critical, which features have fallbacks, and what the user impact is.

### Checking queues and consumers

In asynchronous systems, an API request may succeed once a message enters a queue even though consumers have not processed it. Verify a test message flows through the entire chain: producer → broker → consumer → durable outcome.

Monitor queue depth, oldest message age, consumer lag, processing rate, and dead-letter counts. If a release alters event schemas, verify both new messages and remaining backlog messages. Never purge queues just to make dashboards look green.

## 8. Monitoring SLIs/SLOs during the observation window

After smoke and functional checks pass, observe the system under real traffic for a representative period. The observation window may be a few minutes for low-dependency services or longer for systems with batch jobs, queues, and cyclical traffic.

Key metrics include:

- **Availability/error rate:** success and error rates per endpoint.
- **Latency:** p50, p95, p99, and timeouts.
- **Traffic:** request rate, throughput, and regional/tenant distribution.
- **Saturation:** CPU, memory, threads, connection pools, queues, and storage I/O.
- **Dependency health:** errors, timeouts, quotas, lag, and latency of downstream systems.
- **Business outcomes:** successful payments, created orders, completed jobs, or login success rates.

Compare against pre-deploy baselines and current SLOs. Any single metric can mislead: falling CPU might mean traffic is blocked; low error rate might mean gateways are rejecting requests early; healthy average latency can hide severe p99 spikes.

### Selecting an observation window

The observation duration should suffice to:

- Collect statistically meaningful request volume.
- Cover peak traffic or a representative operating cycle.
- Observe background jobs, queues, and retries.
- Catch delayed errors triggered after data or caches turn over.
- Allow dependencies to reflect load following traffic shifts.

Under low traffic, synthetic checks or longer windows may be needed. Never conclude a release is stable just because no errors occurred over a few minutes with virtually no requests.

### Baselines and comparisons

Record baselines before rollout across similar times of day and conditions where possible. Compare by endpoint, version, region, and cohort to isolate new version effects from traffic shifts or unrelated dependency outages.

Concrete thresholds must derive from service SLOs and history. For instance, a team may require p95 latency not to exceed an agreed percentage increase and error rate to stay within budget over the window. These figures are per-service policy, with no single universal threshold for all applications.

## 9. Progressive delivery and per-checkpoint verification

When rolling out via canary or phased traffic increases, verify at every checkpoint. Never wait until 100% of traffic shifts before evaluating.

A typical sequence:

1. Deploy the new version with zero or minimal traffic.
2. Verify startup, readiness, routing, and smoke tests.
3. Shift a small percentage of traffic to the new version.
4. Observe error rate, latency, saturation, and business metrics.
5. Compare the new cohort against baseline or control cohort.
6. If passing, ramp traffic in predefined steps.
7. If failing, stop expansion, hold current traffic, or roll back per policy.
8. After full shift, finish the observation window and complete handoff.

~~~mermaid
flowchart TD
    A[Deploy artifact and config] --> B[Check workload, startup, and readiness]
    B --> C{Deployment completion met?}
    C -->|No| X[Stop rollout and remediate]
    C -->|Yes| D[Smoke and functional checks]
    D --> E{Checks pass?}
    E -->|No| X
    E -->|Yes| F[Shift canary traffic]
    F --> G[Observe SLIs, dependencies, and business metrics]
    G --> H{Checkpoint passed?}
    H -->|No| I[Stop expansion or roll back]
    H -->|Yes| J[Increase traffic in steps]
    J --> K{Rollout complete?}
    K -->|Not yet| G
    K -->|Yes| L[Complete observation window]
    L --> M[Generate verification report and handoff]
~~~

Each checkpoint should record traffic percentage, start/end timestamps, version/digest, metric snapshots, test results, and decision. Across multiple regions, never assume one passing region implies all other regions pass.

## 10. Defining check outcomes and pipeline decisions

Verification results need clear statuses so pipelines do not interpret them arbitrarily.

| Status | Meaning | Suggested action |
|---|---|---|
| PASS | All mandatory checks pass and metrics stay within thresholds | Allow next rollout step or handoff |
| PASS WITH LIMITS | Known limitations exist yet are accepted under policy | Hand off risks, cap traffic, or increase monitoring |
| BLOCKED | Missing prerequisites or evidence to proceed | Wait for data, owner, or environment conditions |
| FAIL | Mandatory check failed or risk threshold breached | Halt rollout, roll back, or forward-fix |
| UNKNOWN | Cannot determine status due to missing telemetry or check-system outage | Never treat as PASS; restore verification capability |

Distinguish FAIL from UNKNOWN. If tests ran and detected a business logic defect, that is FAIL. If the check system could not reach the environment or metric backend, the outcome is UNKNOWN. Converting UNKNOWN into PASS lets releases ship without evidence.

### Required and advisory checks

Not every warning must block a release. Classify checks upfront:

- **Required gate:** mandatory check whose failure stops the pipeline.
- **Advisory check:** informational; does not auto-block but requires owner review.
- **Post-release follow-up:** items tracked after handoff.
- **Manual decision:** requires authorized evaluation per policy.

An optional dependency warning might yield PASS WITH LIMITS if fallbacks work. An authentication flaw or data corruption must yield FAIL even if every health probe is green.

## 11. Reporting results back to the pipeline

Pipelines must consume machine-readable results rather than scraping free-form logs. Verification runners should return aggregate status, per-check statuses, evidence, and release-linked metadata.

An illustrative payload:

~~~json
{
  "releaseId": "rel-2026-1202-042",
  "changeId": "CHG-1842",
  "service": "orders-api",
  "environment": "production",
  "artifact": {
    "version": "4.7.0",
    "digest": "sha256:example-digest",
    "sourceRevision": "abc1234"
  },
  "verification": {
    "status": "PASS_WITH_LIMITS",
    "startedAt": "2026-12-02T09:30:00Z",
    "completedAt": "2026-12-02T09:42:00Z",
    "observationWindowSeconds": 600,
    "checks": [
      {
        "name": "readiness",
        "status": "PASS",
        "evidenceRef": "check-001"
      },
      {
        "name": "checkout-smoke",
        "status": "PASS",
        "evidenceRef": "check-002"
      },
      {
        "name": "worker-lag",
        "status": "PASS_WITH_LIMITS",
        "detail": "Consumer lag above baseline but below stop threshold"
      }
    ]
  },
  "decision": {
    "action": "CONTINUE_WITH_MONITORING",
    "owner": "orders-oncall",
    "followUp": "Review consumer lag after 30 minutes"
  }
}
~~~

This payload illustrates structure only. In real systems, `evidenceRef` must point to properly access-controlled result storage; never embed tokens, secrets, customer data, or sensitive logs inside payloads.

### Contract for verification results

A stable schema should include:

- Release ID, Change ID, and target environment.
- Service, region, and workload scope.
- Artifact digest, source revision, and configuration revision.
- Timestamps, observation window, and data collection timestamps.
- Aggregate status and individual check statuses.
- Applied thresholds, measured values, and comparison results.
- Evidence references and test runner identity.
- Decision/action and accountable owner.
- List of limits, known issues, and follow-ups.
- Schema version so older consumers handle newer payloads cleanly.

When adding fields, older consumers should ignore optional fields or use defaults. Never change the semantics of an existing status value without versioning the contract.

### Avoiding race conditions between tests and pipelines

The pipeline must wait until verification runs finish or reach defined checkpoints. Never read a partially written report and conclude PASS. Results must bind to the exact release ID and artifact digest; reports from prior deployments must never apply to the current deployment.

Use correlation IDs or idempotency keys to avoid duplicate report entries on runner retries. If a check is re-run, store attempts and final outcomes by explicit rules rather than overwriting history.

## 12. Handoff to operations, on-call, and service owners

Handoff transfers information and ownership from the development/release team to the operations team or owner responsible for ongoing monitoring. Handoff can occur automatically once criteria pass, or require recipient acknowledgment for high-risk services.

A minimum handoff package includes:

| Element | Information to hand off |
|---|---|
| Release identity | Release ID, Change ID, service, environment, and timestamp |
| Artifact | Version, immutable digest, source revision |
| Deployment scope | Regions, clusters, namespaces, updated replicas/workers |
| Change summary | Modified features, configs, schemas, dependencies, or routing |
| Verification outcome | PASS/PASS WITH LIMITS/BLOCKED/FAIL/UNKNOWN and per-check results |
| Observed metrics | Error rate, latency, traffic, saturation, and business outcomes |
| Known risks | Limits, degraded dependencies, running migrations, or compatibility concerns |
| Rollback/forward-fix | Triggers, procedures, data constraints, and owner |
| Monitoring | Dashboards, alerts, synthetic checks, and remaining observation window |
| Runbook | Incident procedures, escalation paths, and contacts |
| Ownership | Service owner, on-call, and next decision maker |
| Follow-up | Open items, deadlines, and assigned owners |

Never send merely a "deploy succeeded" message. Recipients need to know what was verified, what was not verified, which limits were accepted, and how long extra monitoring is needed.

### Handoffs must have recipients and statuses

Sending a message does not guarantee ownership was accepted. Statuses can include:

- **PREPARED:** handoff package created.
- **SENT:** information delivered to the target channel or system.
- **ACKNOWLEDGED:** owner/on-call confirmed taking ownership.
- **NEEDS_ACTION:** recipient requested additional details or issue remediation.
- **CLOSED:** mandatory follow-ups completed per policy.

For services with clear on-call rotations, owners can be auto-assigned from a service catalog. For high-risk changes, require acknowledgment before closing the release workflow. For lower-risk services, handoffs can log automatically and surface on the on-call dashboard.

## 13. Feedback loop from operations back to CI/CD

Handoff is not the end of the information flow. Operational outcomes post-release should feed back into CI/CD to improve future releases.

Signals to feed back include:

- Rollback or forward-fix rates by service and change type.
- Checks that frequently produce false positives or flakiness.
- Time from deploy to fault detection.
- Time from detection to stop/rollback decision.
- Error budget consumed during rollouts.
- Frequency of UNKNOWN verification outcomes due to missing telemetry.
- Dependencies that repeatedly become bottlenecks.
- Time taken for consumer lag or migrations to settle.
- Open follow-ups lingering after handoff.
- Incidents linked to changes and their root causes.

Feedback loops help teams tune test suites, thresholds, observation windows, rollout batch sizes, capacity budgets, and runbooks. For instance, if multiple releases hit rising consumer lag after event schema edits, add replay tests and an oldest-message-age gate to the pipeline.

Never auto-tune thresholds from a single release or lower gates merely because they block often. Policy changes need owners, evidence, and reviews to avoid silently eroding protections.

### Linking releases to incidents

When an incident follows a deployment, determine which release changed the service, which artifact digest is running, which verifications passed, and which limits were accepted. Correlation across release ID, deployment events, traces, metrics, and incidents shortens investigation.

Post-incident updates may adjust:

- Regression tests or synthetic scenarios.
- Stop thresholds and rollback triggers.
- Compatibility matrices.
- Pre-deployment checks.
- Handoff templates or runbooks.
- Owners and escalation procedures.

## 14. Handling verification failures

When a mandatory check fails, the pipeline must stop per policy and preserve evidence. Never keep ramping traffic merely because the deployment controller finished.

A response workflow:

1. Freeze the next rollout step or hold traffic at the current level.
2. Record release ID, artifact digest, config revision, and failure timestamp.
3. Classify FAIL versus UNKNOWN; identify failing check, scope, and blast radius.
4. Inspect metrics, logs, traces, dependencies, and version routing.
5. Determine whether the issue is resolved by toggling a feature flag, rolling back, forward-fixing, or manual action.
6. Assess data and schema compatibility before rolling back.
7. Execute the policy-authorized action.
8. Re-run verification against the new state.
9. Record the final decision, owner, and follow-ups in the release record.

### When to roll back?

Rollback fits when the new version causes errors and the prior version remains compatible with current data, schemas, configs, and dependencies. If migrations made irreversible changes or the old version cannot parse newly written data, a forward-fix or compensation may be needed.

### When to simply halt rollout?

If a canary fails yet the old version serves healthy traffic, halting traffic expansion and holding state can be safer than an immediate rollback. Prevent the new version from receiving additional traffic beyond the evaluated scope.

### When verification cannot run

If the metric backend, test runner, or verification environment is unreachable, the outcome is UNKNOWN. Wait for recovery or obtain an authorized decision under an exception workflow. Never record PASS simply because no errors were observed.

## 15. Ensuring quality of the verification system itself

Verification is software too and can fail. Tests can be flaky, test endpoints may not reflect real requests, metrics can lag, or dashboards may point to the wrong environment.

Manage verification quality:

- Give tests bounded timeouts and retries.
- Design tests to be idempotent or include cleanup mechanisms.
- Ensure test data causes no real business side effects.
- Bind results to the right release, environment, and artifact digest.
- Ensure metrics carry clear timestamps, freshness, and sources.
- Version thresholds and assign owners.
- Track flaky tests separately instead of endlessly ignoring them.
- Grant runners least privilege and keep credentials out of logs.
- Enforce schema validation and history retention on reporting systems.
- Use independent checks for critical gates rather than relying solely on an endpoint controlled by the app itself.

### Guarding against false positives and false negatives

False positives occur when checks report failure even though the service works; false negatives occur when gates report pass while users experience failures. Reduce both by:

- Combining multiple independent signals: health, synthetic, business metrics, and dependency metrics.
- Asserting response bodies or side effects, not only status codes.
- Comparing against baselines and cohorts.
- Requiring sufficient sample sizes before calculating rates.
- Surfacing metric freshness and missing data.
- Checking the test runner itself and its connectivity to the environment.
- Reviewing thresholds after incidents and traffic pattern shifts.

Never retry indefinitely just to force a test to pass. Retries can mask transient defects or add extra load; record every attempt and enforce clear rules.

## 16. Security and evidence management

Verification reports often link to logs, traces, test data, deployment metadata, and operational details, which may be sensitive.

Ensure you:

- Store only the data needed to prove outcomes.
- Redact tokens, passwords, personal data, and sensitive payloads.
- Apply role-based access controls to reports and evidence stores.
- Audit whenever reports are modified, replaced, or granted exceptions.
- Use immutable artifact digests to avoid confusing differently built artifacts sharing a tag.
- Protect report integrity with signatures or trusted source metadata if required.
- Set retention matching change management and audit policies.
- Never allow pipelines to overwrite an independent test runner's result without preserving history.

Evidence references should be stable identifiers or access-controlled internal URLs, not ephemeral paths on a runner. If stored outside the pipeline, ensure they remain accessible throughout the audit retention period.

## 17. End-to-end example: verifying and handing off a release

A team releases `orders-api` version `4.7.0` to production. Changes include adding a `delivery_window` field, updating order creation logic, and emitting `OrderUpdated v2` events. Deployment uses a 5% canary followed by gradual ramp-up.

Before deploying, the team defines gates:

- All new replicas must run the exact artifact digest.
- Readiness and smoke tests must pass.
- `create-order` and `read-order` APIs must return valid outcomes.
- Database schema is expanded and compatible with `4.6.2`.
- Consumers handling `OrderUpdated v2` are confirmed compatible.
- Error rate, p95 latency, payment/order success, and consumer lag must stay within approved thresholds.
- Dashboards, runbooks, rollback plan, and handoff owner are ready.

Sequence:

| Stage | Checks | Expected outcome |
|---|---|---|
| Deployment complete | Replicas, image digest, config revision | Right version and sufficient replicas |
| Smoke | Health, read API, create test record | Basic operations succeed |
| Canary 5% | Error rate, p95, business success, dependency load | Within stop thresholds |
| Traffic ramp | Repeat checks at each checkpoint | Each step stabilizes before ramping |
| Async verification | Consumer lag, event deserialization, job completion | Both new and old messages process |
| Observation window | SLIs/SLOs and business metrics | No degradation past policy |
| Handoff | Release report, dashboards, runbook, owner acknowledgment | Operations receives full context and follow-ups |

During canary, smoke tests pass yet consumer lag rises quickly. The pipeline marks PASS WITH LIMITS or BLOCKED per predefined thresholds and pauses traffic increases. The team checks consumer throughput, database connections, and event processing. If lag stays within acceptable recovery bounds, they can hold the canary and monitor; if it breaches the stop threshold, they halt expansion and remediate.

Once all gates pass, the pipeline generates a verification report linked to release ID, artifact digest, metric snapshots, and evidence references. Handoff sends a summary to the service owner and on-call, including monitoring consumer lag through the next observation window. Recipients acknowledge, and follow-ups receive owners and deadlines.

If an incident later arises, the incident record traces back to the release, checks, thresholds, and decisions made. Investigation findings become new tests or gates for subsequent releases.

## 18. Post-deployment verification and handoff checklist

**Planning and identity:**

- [ ] Verification plan is defined before deployment.
- [ ] Release ID, Change ID, artifact digest, and source revision are consistent.
- [ ] Environment, region, workloads, and compatibility window are documented.
- [ ] Required, advisory, and manual checks are classified.
- [ ] Observation windows and stop conditions are defined.

**Post-deployment:**

- [ ] Replicas, workers, jobs, and image digests match expectations.
- [ ] Startup, readiness, and routing are verified.
- [ ] Smoke and functional checks cover critical paths.
- [ ] Database schemas, migrations, and data invariants are checked.
- [ ] Dependencies, queues, consumer lag, and background jobs are within thresholds.
- [ ] Error rate, latency, throughput, saturation, and business metrics are compared against baselines.
- [ ] Canary or progressive rollouts cleared every checkpoint.
- [ ] Metrics have valid timestamps and freshness.

**Outcomes and pipeline:**

- [ ] Report carries status PASS/PASS WITH LIMITS/BLOCKED/FAIL/UNKNOWN.
- [ ] Each check includes status, timestamp, threshold, and evidence reference.
- [ ] Report binds to the exact release ID and artifact digest.
- [ ] Pipeline never uses stale or incomplete reports.
- [ ] FAIL and UNKNOWN are never auto-converted to PASS.
- [ ] Continue, hold, rollback, or forward-fix decisions are clearly recorded.

**Handoff and feedback:**

- [ ] Release summary and change impact are sent to the right owners.
- [ ] Dashboards, alerts, runbooks, and rollback instructions are accessible.
- [ ] Known risks and follow-ups have owners and deadlines.
- [ ] Recipients acknowledge when policy requires it.
- [ ] Evidence is retained per retention and access policies.
- [ ] Incidents, false positives, and feedback enter the CI/CD improvement backlog.

## 19. Connecting post-deployment verification to the CI/CD lifecycle

Post-deployment verification closes the loop between delivering an artifact into an environment and accepting the release for operations. Deployment completion confirms the platform applied the version; verification proves technical and business flows work; handoff transfers evidence, limitations, and ownership to the next owner.

Results should return to the pipeline via a machine-readable contract linked to release ID and artifact digest. Pipelines use statuses alongside stop conditions to continue rollout, hold a canary, block a release, or trigger rollback/forward-fix. Operations systems receive the same report to monitor, track follow-ups, and trace incidents.

When verification plans are defined upfront, checks align with risk, observation lasts long enough, evidence is preserved for retrieval, and results flow through a stable contract, CI/CD not only deploys automatically—it proves each new version is operationally ready and drives quality improvements across releases.

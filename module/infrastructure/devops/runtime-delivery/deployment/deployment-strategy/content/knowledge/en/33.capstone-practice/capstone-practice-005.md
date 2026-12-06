# Deploying Canary with Control Groups, Analysis Gates, and Automated Stopping

> **Lesson Scope:** Integrated capstone practice in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This capstone builds a Canary campaign featuring a control group, a candidate group, quantitative measurement, and an automated stop mechanism. Learners design stable cohorts, deploy two versions, record exposure, compare health/business metrics, enforce minimum sample and duration gates, automatically pause/roll back on regression, and prove data and side effects remain consistent on Kubernetes or the cloud.

## 1. Capstone Problem Statement

A checkout service is running stable v1. The development team wants to release v2, which changes order creation and inventory lookup flows. The release must be validated under production traffic without shifting all users to v2 upfront.

The campaign splits traffic into two groups:

- **Control group:** continues running v1, serving as the comparison baseline.
- **Candidate/Treatment group:** runs v2, receiving a bounded slice of traffic.

The release controller observes both groups over the same window. If the candidate passes quality gates with sufficient data, the controller increases exposure as planned. If severe errors or threshold-breaching regressions occur, the controller stops ramping traffic and sets candidate weight to 0% per approved policy.

The goal is to prove the new release performs better—or at least does not degrade mandatory metrics—while remaining safely stoppable and recoverable.

~~~text
                   Production requests
                           |
                           v
                Trusted cohort assignment
                           |
                  +--------+--------+
                  |                 |
             Control group      Candidate group
                 95%                 5%
                  |                  |
               Stable v1          Candidate v2
                  |                  |
                  +--------+---------+
                           |
                 Versioned telemetry
                           |
                Analysis + quality gates
                           |
                  +--------+--------+
                  |                 |
                 PASS              FAIL
                  |                 |
             Increase weight    Stop candidate
                  |                 |
              Observe again     Route to stable
                  |                 |
             Promote / hold     Verify recovery
~~~

The 95/5 split is only an initial example. Real splits must reflect blast radius, traffic volume, capacity, change type, and sample collection speed.

## 2. Distinguishing Canary Rollouts from Product A/B Testing

Control and candidate groups may resemble an A/B experiment, but their primary goals differ.

| Aspect | Canary deployment | Product A/B test |
| --- | --- | --- |
| Question | Is the new release safe and stable? | Which product variant yields better user outcomes? |
| Control | Current stable version | Current experience |
| Treatment | Candidate version | Feature/UX variant |
| Primary signal | Reliability, latency, correctness, and business guardrails | Conversion, retention, or product outcomes |
| Duration | Driven by rollout, bake window, and release risk | Driven by behavioral cycles and experiment design |
| Decision | Promote, hold, stop, or roll back | Pick winner, continue test, or conclude |

A Canary may track conversion or business success to detect regressions, yet it is not automatically a valid product experiment. Changing code, UX, pricing, and policy simultaneously prevents attributing differences solely to the runtime version.

In this capstone, only the release candidate changes. Control and candidate share the same business policy, cohort eligibility, and equivalent input data. Any other feature flags must remain constant or be tracked as separate variables.

## 3. Required Deliverables

Upon completing the capstone, the team must produce verifiable deliverables:

1. Release hypothesis and scope of change.
2. Control/candidate diagram and cohort assignment design.
3. Artifact/version/config identity for both groups.
4. List of metrics, primary outcome, and hard guardrails.
5. Minimum observation time and minimum sample size plan.
6. Control vs. candidate comparison table.
7. Release controller state machine with idempotent stop actions.
8. Routing policy verifiable with live traffic.
9. Rollback scenario, data reconciliation, and RTO/RPO.
10. Results report, exceptions, and promote/hold/rollback decision.

Do not treat a pipeline completing all stages as proof of a safe release. Results must include telemetry, version coverage, sample counts, and side-effect evidence.

## 4. Defining Hypothesis and Scope of Change

Before deploying, write a falsifiable hypothesis.

Examples:

- Candidate v2 reduces checkout processing duration.
- Order creation success rate does not drop beyond the acceptable threshold.
- Duplicate orders/payments do not increase.
- p95 latency does not exceed the guardrail.
- Database connections and inventory service are not overloaded.
- Candidate does not alter access control or returned data.

A good release hypothesis specifies:

- Changed components.
- Affected user journeys or operations.
- Primary metric for evaluation.
- Maximum acceptable regression.
- Observation window.
- Immediate stop conditions.
- Promotion conditions.
- Hold conditions due to insufficient data.

### 4.1. Separating Release Effects from Feature Effects

If v2 simultaneously enables a new feature, failures cannot be cleanly attributed to binary, feature behavior, or config. Keep the feature flag off in both groups to validate the runtime patch first; then run the feature experiment separately. If inseparable, document the confounder and do not draw conclusions beyond the evidence.

### 4.2. Defining the Decision Contract Upfront

Write decision outcomes beforehand:

- PASS: sufficient duration, sufficient samples, no guardrail breaches, and primary metrics pass.
- HOLD: insufficient samples/time, missing telemetry, or inconclusive results.
- STOP: hard guardrail fails, security breach, data corruption, or duplicate side effects.
- ROLLBACK: set candidate to 0% and verify stable receives new requests.
- PROMOTE: increase share by approved steps; only the final step brings candidate to 100%.

Never alter thresholds after viewing results simply to turn a failed run into a PASS. If changes are needed, create a new decision revision and record the rationale.

## 5. Designing Control and Candidate Groups

Control and candidate must draw from the same eligible population, differing only in the release version under evaluation.

| Attribute | Control | Candidate |
| --- | --- | --- |
| Release | Stable v1 | Candidate v2 |
| Config | Equivalent policy/config | Equivalent policy/config |
| Data contract | Shared compatible contract | Shared compatible contract |
| Traffic source | Same sources and timeframe | Same sources and timeframe |
| Eligibility | Same criteria | Same criteria |
| Observability | Same metric/trace schema | Same metric/trace schema |
| Side-effect policy | Identical idempotency | Identical idempotency |

### 5.1. Selecting the Assignment Unit

The assignment unit may be:

- Request: fits some stateless checks, though the same user can hit two versions.
- Session: keeps requests within a session in the same group.
- User/account: keeps user behavior consistent across sessions.
- Tenant: fits multi-tenant systems avoiding mixed versions within a tenant.
- Region/cell: fits infrastructure or geographic experiments.

Choose the unit based on state and business journey. For stateful checkout spanning multiple requests, user/account or stable session usually fits better than per-request randomization.

### 5.2. Stable Cohort Assignment

A common method hashes the assignment key together with the experiment/release ID:

~~~text
bucket = stable_hash(experiment_id + assignment_unit_id) mod 100

if bucket < candidate_percentage:
    cohort = "candidate"
else:
    cohort = "control"
~~~

The same assignment unit and experiment ID receive the same cohort throughout the campaign. When candidate percentage rises, only newly eligible buckets enter candidate; do not re-randomize on every request.

Never use raw PII as a hash input that could be logged. Use protected internal identifiers, HMAC, or a controlled assignment service. Never use sensitive attributes to decide cohorts.

### 5.3. Preventing Client Self-Selection

Never trust client-supplied headers like `X-Release-Cohort`. The gateway must strip untrusted incoming headers, evaluate cohort per policy, and inject a fresh internal header. Only the routing layer may set cohort headers.

### 5.4. Preserving Assigned Cohorts During Ramp-Up

Once a user is in candidate, do not bounce them between control and candidate during the same experiment unless an explicit crossover design is required. Changing cohort assignments mid-flight skews results and causes state compatibility bugs.

## 6. System Architecture and Data Flow

A minimal system includes:

- Edge/API Gateway: authenticates requests and assigns cohorts.
- Routing layer: sends control to stable, candidate to candidate.
- Stable pool: runs v1.
- Candidate pool: runs v2.
- Shared data services: database, cache, queues, and external dependencies.
- Telemetry pipeline: metrics, logs, traces, and exposure events.
- Analysis job: computes metrics per cohort/version.
- Release controller: decides hold/promote/stop/rollback.
- Audit store: records decisions and control actions.

~~~text
Client
  |
  v
API Gateway / Trusted Edge
  |-- authenticate
  |-- remove untrusted cohort header
  |-- stable hash assignment
  |-- record exposure event
  |
  v
Weighted / cohort-aware router
  |                         |
  v                         v
Stable v1                Candidate v2
  |                         |
  +------------+------------+
               |
        Shared data boundary
        DB / Cache / Queue
               |
      Metrics, logs, traces
               |
        Analysis service
               |
       Release controller
               |
     Promote / Hold / Stop
               |
        Routing configuration
~~~

### 6.1. Recording Exposure Events

Every time an assignment unit enters a group, emit an exposure record or equivalent event:

- experiment/release ID;
- cohort;
- pseudonymized assignment unit reference;
- assigned version;
- actual serving version;
- timestamp;
- route/region;
- eligibility decision;
- assignment policy revision.

Assignment and actual exposure are distinct events. A user assigned to candidate might fail before reaching candidate. Analysis must explicitly choose intention-to-treat (by assignment) or per-protocol (by actual exposure), without mixing denominators.

### 6.2. Keeping Sensitive Data Out of Telemetry

Never log access tokens, payment credentials, full PII, or raw session secrets. Use operation references, pseudonymous cohort keys, and trace correlation per retention policy. Never use assignment unit IDs as high-cardinality metric labels.

## 7. Selecting Metrics: Primary, Secondary, and Guardrail

Do not collect dozens of metrics and cherry-pick whichever looks good. Pre-define primary metrics and guardrails.

| Metric Category | Examples | Role |
| --- | --- | --- |
| Primary reliability | Request error rate, timeouts, successful checkouts | Core safety decision |
| Latency | p50/p95/p99 by route | Detect performance regressions |
| Business outcome | Order success, payment authorization success | Validate business behavior |
| Data correctness | Duplicate orders, inventory mismatch, missing events | Hard safety guardrail |
| Dependency | DB errors, connection pools, cache, queue lag | Detect cascading impacts |
| Resource | CPU, memory, concurrency, throttling | Capacity and cost |
| Security | Auth failures, policy bypass, suspicious access | Hard safety guardrail |
| Experience | Retry rate, client abandonment | User impact |

### 7.1. Primary Metric

Select one or a small number of primary metrics directly tied to the hypothesis—for example, checkout success rate across eligible checkout attempts. Define the denominator clearly: per order intent, per session, or per request.

Do not use raw request count as the denominator if one checkout can trigger multiple retries.

### 7.2. Secondary Metrics

Secondary metrics explain root causes or side effects, such as p95 latency, CPU, DB pool wait, and cache hit ratio. Do not promote a secondary metric to primary after seeing favorable numbers.

### 7.3. Hard Guardrails

Hard guardrails hold immediate stop authority without waiting for statistical significance:

- Confirmed duplicate payment/order.
- Data corruption or inventory invariant failure.
- Authentication/authorization bypass.
- Sensitive data exposure.
- Error rate breaching severe thresholds.
- Dependency saturation threatening the whole service.
- Candidate unobservable or serving version unverifiable.

### 7.4. Contemporaneous Comparison

Control and candidate must be measured over the same time window, route mix, region, and traffic conditions. Comparing off-peak candidate traffic directly against peak control traffic introduces bias.

## 8. Sample Size and Observation Window Planning

A 5% Canary does not automatically yield enough data. Sample size depends on traffic, event rate, minimum regression to detect, and randomization unit.

The plan must specify:

- Minimum unique assignment units.
- Minimum business operations.
- Minimum requests for technical metrics.
- Minimum observation duration.
- Peak/batch/cron windows that must be traversed.
- Minimum operationally meaningful difference (minimum detectable effect).
- Chosen confidence level/power or sequential analysis rule.

### 8.1. Sample Size Example

Suppose baseline checkout error rate is 0.5% and the team wants to detect a rise to 1.0%, using a two-sided test with alpha 5% and power 80%. A rough estimate for a two-proportion test indicates several thousand independent observations per group (approximately 4,700 per group under simple assumptions).

This is only an illustrative estimate. When assigning by tenant/user where each unit emits multiple requests, requests within a unit are correlated; not all requests count as independent samples. Adjust for clustering, actual baseline, and metric distributions using proper statistical tools.

### 8.2. Sample Size Does Not Replace Time

A campaign might hit request volume in 10 minutes without traversing nightly batch jobs, peak traffic, or retry cycles. Conversely, running 24 hours with a few dozen requests still lacks sufficient evidence.

### 8.3. No-Data Means INCONCLUSIVE

If the candidate receives too few requests, telemetry is lost, or metric queries fail, the state is HOLD/INCONCLUSIVE. Never treat missing data as zero errors or PASS.

### 8.4. Avoiding Arbitrary Peeking

Continuously checking p-values and stopping as soon as results look good inflates false positives. Use one of:

- Fixed sample size and observation window decided upfront.
- Sequential testing with pre-designed alpha-spending or stopping boundaries.
- Bayesian decision rules with pre-defined priors and thresholds.

Never change methods mid-campaign after seeing results.

## 9. Sample Ratio Mismatch and Cohort Contamination

If policy assigns 5% to candidate yet actual assignment/exposure is 1% or 15%, an assignment or routing bug may exist.

Check Sample Ratio Mismatch (SRM):

- Expected vs. actual assignments per cohort.
- Actual exposures per serving version.
- Retry/fallback request rates.
- Route/region/device/tenant eligibility.
- Missing exposure events.
- Client/gateway caches or sticky sessions.
- Overwritten headers or inconsistent assignment policies.

### 9.1. SRM Requires Investigation

Do not simply adjust dashboard percentages to match. When assignment ratios deviate, groups may no longer be comparable; analysis loses validity. Hold promotion until the root cause is explained.

### 9.2. Contamination

Contamination occurs when control receives candidate code/behavior or candidate receives other behavior due to config drift, shared cache, feature flags, or misrouted retries.

For example, a user assigned to control hits a timeout and retries into candidate. Log both assigned cohort and actual serving version per attempt. Specify whether analysis follows assignment or exposure, and measure contamination rate.

### 9.3. Preventing Out-of-Policy Worker Cross-Processing

If background workers run v2 while HTTP control runs v1, control business outcomes can be influenced by candidate. Specify worker versions, queue consumer ownership, and event schemas within the same experiment plan.

## 10. Implementing Cohort Routing on Kubernetes

The example below assumes a cluster with Istio, two separate Deployments, and a trusted Gateway setting the cohort header. Stable uses label `track: stable`; candidate uses label `track: candidate`.

DestinationRule declares two subsets:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: checkout
  namespace: production
spec:
  host: checkout.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        track: stable
    - name: candidate
      labels:
        track: candidate
~~~

VirtualService routes requests carrying the gateway-injected cohort header:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: production
spec:
  hosts:
    - checkout.example.com
  gateways:
    - checkout-gateway
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: candidate
      route:
        - destination:
            host: checkout.production.svc.cluster.local
            subset: candidate
            port:
              number: 8080
    - route:
        - destination:
            host: checkout.production.svc.cluster.local
            subset: stable
            port:
              number: 8080
~~~

### 10.1. Header Security Conditions

The gateway must strip client-supplied `X-Release-Cohort` headers before setting the internal value. Only the gateway/service identity may set this header. If clients can self-select candidate, cohort assignment and test results can be manipulated.

### 10.2. Kubernetes Services Do Not Split Weights by Version

Standard Services select Pods via selectors. Cohort splitting here is performed by Istio VirtualService/DestinationRule and gateway assignment. When using Gateway API, another Ingress controller, or a cloud load balancer, configure according to that implementation.

### 10.3. Verifying Live Routing

Do not just read manifests. Send test requests for control/candidate cohorts, verify release metadata in responses, and inspect actual serving-version metrics. Test retries, timeouts, and fallbacks too.

## 11. Capstone Deployment Pipeline

Sample pipeline:

~~~text
Stage 1: Define experiment/release
  - release ID, hypothesis, cohorts, metric contract
  - thresholds, sample/time plan, stop policy

Stage 2: Build and verify
  - immutable artifact digest
  - SBOM/signature/scan
  - targeted tests and compatibility

Stage 3: Deploy candidate
  - candidate replicas at zero or isolated route
  - config/secrets/readiness/warm-up
  - synthetic smoke test

Stage 4: Start canary
  - assign stable cohort
  - set candidate exposure
  - verify actual routing and sample ratio

Stage 5: Analyze
  - compute metrics by assignment and actual version
  - check SRM, sample, time and guardrails
  - PASS / HOLD / STOP

Stage 6: Control
  - increase candidate percentage
  - or pause / set candidate to zero
  - verify stable recovery

Stage 7: Close
  - final analysis and approval
  - rollback window / retire old version
  - archive evidence
~~~

Independent stages may run in parallel, but every routing change must be serialized and stamped with release identity.

## 12. Metric Analysis and Promotion Decision

The analysis table must show control and candidate side by side.

| Metric | Control | Candidate | Delta | Gate |
| --- | ---: | ---: | ---: | --- |
| Eligible operations | N_c | N_t | — | Minimum sample |
| Checkout success | S_c/N_c | S_t/N_t | Candidate − control | Primary |
| 5xx rate | E_c/R_c | E_t/R_t | Candidate − control | Guardrail |
| p95 latency | L_c | L_t | Candidate / control | Guardrail |
| Duplicate orders | D_c | D_t | Count delta | Hard stop |
| DB pool wait | W_c | W_t | Candidate − control | Dependency |
| Auth failures | A_c | A_t | Candidate − control | Hard stop |

Entries are variables computed from real data. Never fabricate values to declare PASS.

### 12.1. Absolute and Relative Deltas

For success rates, report both percentage-point delta and relative change. For instance, dropping from 99.5% to 99.0% is a 0.5 percentage-point drop, yet the relative failure rate doubles. Reporting only one form can obscure regression severity.

### 12.2. Confidence Intervals

Display confidence or credible intervals matching the chosen statistical method. If the interval remains wide and spans an operationally unacceptable regression, HOLD rather than promoting.

### 12.3. Segment Analysis

Analyze by region, route, or client type if pre-defined. Avoid slicing across too many segments and picking favorable ones post-hoc. Small segments need dedicated samples and may serve only for diagnosis.

## 13. Example Observability Queries

PromQL examples below assume the app emits `http_requests_total` with labels `release_track` and `code`. Adjust metric/label names for your system.

Candidate 5xx error rate:

~~~promql
sum(rate(http_requests_total{release_track="candidate",code=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{release_track="candidate"}[5m])),
  1
)
~~~

Control 5xx error rate:

~~~promql
sum(rate(http_requests_total{release_track="stable",code=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{release_track="stable"}[5m])),
  1
)
~~~

p95 latency by track:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, release_track) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

### 13.1. Rate Metric Caveats

5-minute rates help catch incidents quickly but can be noisy at low sample sizes. Analysis gates must aggregate across the observation window and sample counts; never promote on a single datapoint.

### 13.2. Business Metrics

Business events should log operation IDs and cohort/version metadata. Compute successful operations over eligible operations, avoiding counting each HTTP retry as a separate checkout.

## 14. Automated Analysis Gate

The analysis gate ingests telemetry and returns a reasoned decision.

Example output payload:

~~~json
{
  "release_id": "checkout-v2-2026-11",
  "analysis_window": {
    "start": "2026-11-30T10:00:00Z",
    "end": "2026-11-30T11:00:00Z"
  },
  "cohorts": {
    "control": {
      "assigned_units": 9500,
      "exposed_units": 9420
    },
    "candidate": {
      "assigned_units": 500,
      "exposed_units": 496
    }
  },
  "sample_gate": "PASS",
  "duration_gate": "PASS",
  "srm_gate": "PASS",
  "hard_guardrails": "PASS",
  "primary_metric": "INCONCLUSIVE",
  "decision": "HOLD",
  "reason": "confidence interval still includes unacceptable regression"
}
~~~

This payload illustrates the report schema, not live measurements. Here, even though sample and duration gates pass, the primary metric remains inconclusive, so the decision is HOLD.

### 14.1. Distinguishing Gate States

- PASS: sufficient evidence and all conditions met.
- HOLD/INCONCLUSIVE: insufficient samples, duration, telemetry, or unclear result.
- STOP: hard guardrail failed.
- ERROR: analysis service cannot read data or query failed.
- UNKNOWN: unable to verify whether routing/controller action applied.

Never map ERROR or UNKNOWN to PASS.

### 14.2. Never Mask Hard Failures Behind a Composite Score

A high weighted score cannot excuse a duplicate payment or auth bypass. Hard guardrails always retain independent stop authority regardless of primary metrics.

## 15. Automated Stop Mechanism and State Machine

The release controller needs explicit states so it never increments traffic repeatedly or drops a stop command.

| State | Meaning | Transitions |
| --- | --- | --- |
| DRAFT | Plan not yet approved | APPROVED |
| APPROVED | Scope, thresholds, and owner locked | DEPLOYING |
| DEPLOYING | Candidate being deployed | VALIDATING |
| VALIDATING | Smoke/readiness/preflight | CANARY or ABORTED |
| CANARY | Candidate receiving partial traffic | ANALYZING |
| ANALYZING | Evaluating metrics/samples/time | PROMOTING, HOLD, or STOPPING |
| HOLD | Keeping current weight awaiting evidence | ANALYZING or STOPPING |
| PROMOTING | Stepping candidate weight up | CANARY or COMPLETED |
| STOPPING | Locking promotions and enforcing stop policy | ROLLING_BACK |
| ROLLING_BACK | Candidate to 0%, stable receiving traffic | VERIFYING |
| VERIFYING | Confirming route, health, and business recovery | ABORTED or INCIDENT |
| COMPLETED | Candidate promoted and rollback window closed | CLOSED |
| ABORTED | Release stopped, stable serving | CLOSED |
| INCIDENT | Incident requiring separate resolution | CLOSED after reconciliation |

### 15.1. Stop Actions Must Be Idempotent

If the analysis controller fires stop multiple times, the result must still be candidate weight 0 and stable weight 100. Use absolute desired weights, release IDs, operation IDs, and concurrency locks. Never issue relative commands like "decrease by 10%" that could apply repeatedly.

### 15.2. Control Pseudocode

~~~text
decision = analyze(release_id, window)

if decision.hard_guardrail == FAIL:
    acquire_release_lock()
    freeze_promotion(release_id)
    set_candidate_weight(0)
    set_stable_weight(100)
    verify_routing_and_health()
    record_stop_reason()
    release_lock()

elif decision.telemetry == ERROR or decision.routing == UNKNOWN:
    freeze_promotion(release_id)
    set_state(HOLD)
    alert_release_owner()

elif decision.sample != PASS or decision.duration != PASS:
    keep_current_weight()
    set_state(HOLD)

elif decision.primary == PASS and decision.all_guardrails == PASS:
    promote_to_next_approved_step()

else:
    set_state(HOLD)
    require_review()
~~~

This is pseudocode. Real implementations must handle provider API timeouts, eventual consistency, lease expiry, controller restarts, and UNKNOWN in-flight operations. When a routing API times out, query actual routing before issuing the next command.

### 15.3. Monitoring Outages

If metrics/analysis lose evaluation capability, do not ramp candidate up. Depending on risk policy, hold current weight briefly or automatically drop candidate to 0 if unobservability exceeds a deadline. Never assume a monitoring outage means the candidate is healthy.

## 16. Rollback and Recovery Verification

When a hard guardrail fails or decision is STOP:

1. Lock the release controller to block further promotions.
2. Snapshot metrics, traces, logs, and routing state before making changes.
3. Set candidate weight to 0.
4. Set stable weight to 100.
5. Re-read routing config from the provider/controller.
6. Send synthetic requests to verify actual serving version.
7. Watch error/latency and business success recover.
8. Drain candidate connections and handle in-flight requests.
9. Pause/stop candidate workers or crons if they produce side effects.
10. Reconcile database, queues, payments, and events.
11. Retain candidate artifacts/logs for investigation.
12. Record RTO and incident decisions.

### 16.1. Do Not Delete the Candidate Immediately

Keep the candidate at zero traffic during investigation. Immediate deletion destroys logs, memory dumps, deployment metadata, and incident review evidence.

### 16.2. When Stable Is No Longer a Safe Rollback Target

If the candidate wrote schemas/events unreadable by stable, or stable has a security flaw, do not blindly route back to stable. Use a forward fix, adapter, feature disable, or containment. Rollback decisions must weigh both data compatibility and security.

### 16.3. RTO/RPO

RTO runs from when stop triggers until stable actively serves new requests and business flows recover, including routing propagation, connection drain, warm-up, and verification. RPO defines acceptable business data loss; committed writes must be reconciled rather than arbitrarily deleted.

## 17. Database, Queue, and Side-Effect Compatibility

In Canary, stable and candidate coexist. Both must understand transitional data states.

### 17.1. Database

Use Expand–Migrate–Contract:

1. Add compatible schema structures.
2. Deploy stable/candidate able to read transitional schema.
3. Run checkpointed backfill.
4. Shift behavior per gates.
5. Verify records and queries.
6. Contract only after the rollback window closes.

Never let candidate write formats stable cannot read while stable remains a rollback target.

### 17.2. Queues and Events

- Event schemas are backward-compatible or versioned.
- Consumers implement inbox/deduplication by event ID.
- Producers use transactional outbox if atomic publishing is needed.
- Worker ownership is unambiguous between stable and candidate.
- Retries/replays preserve operation IDs.
- DLQ and backlog are tracked separately by version.

### 17.3. External Side Effects

Payments, emails, webhooks, inventory reservations, and cloud provisioning require idempotency at every boundary. Setting candidate route to 0 does not undo committed side effects. Use provider references, operation IDs, and reconciliation.

### 17.4. Sessions and Cache

Use shared stores or backward-compatible serialization. Stable cohorts do not eliminate compatibility needs when retries, background work, or failovers route to stable.

## 18. Controlling Bias, Privacy, and Fairness

Comparisons can still be invalid despite accurate routing if cohorts are imbalanced.

Check:

- Is cohort assignment created before request outcome is known?
- Is eligibility identical between control and candidate?
- Are traffic mix, region, routes, and client types comparable?
- Does one large tenant dominate the candidate sample?
- Is there a sample ratio mismatch?
- Do retries/fallbacks alter actual exposure?
- Are users dropping out of one group due to candidate errors?
- Are metrics missing for one version?

Collect only identifiers needed for assignment and analysis. Pseudonymize assignment units, enforce retention limits, and never use sensitive attributes for cohort selection. If user groups are impacted unevenly, analyze approved segments with sufficient samples.

### 18.1. Intention-to-Treat vs. Actual Exposure

- Intention-to-treat analyzes by assigned group, even if requests never reached that version. It preserves initial randomization benefits though it may dilute observed effects.
- Actual exposure analyzes by the version that actually served the request. It helps diagnose routing but suffers selection bias if routing failures are non-random.

Report both when needed and document denominators. Never change analysis methodology after viewing results without explicit disclosure.

## 19. Automated Operations Exercises and Failure Injection

The capstone must verify both happy paths and failure paths:

| Failure Drill | How to Simulate | Expected Outcome |
| --- | --- | --- |
| Candidate 5xx spike | Inject controlled errors in v2 | Hard/threshold stop, candidate to 0 |
| Latency regression | Inject delay in candidate | Analysis gate HOLD/STOP per policy |
| Low sample | Reduce traffic or assignment units | HOLD, do not promote |
| SRM | Drop exposure events in one cohort | Detect mismatch, HOLD |
| Metrics unavailable | Disconnect analysis source in lab | Do not ramp traffic, alert |
| Routing API timeout | Drop response to weight command | Reconcile actual route before retrying |
| Duplicate side effect | Retry same operation ID | Stop immediately, single effect per contract |
| Candidate data incompatibility | Write new field unreadable by stable | Block blind promote/rollback |
| Controller restart | Restart release controller mid-canary | Resume from durable state, no duplicate weight ramps |
| Concurrent release | Two pipelines request control of service | One holds lock, other waits |

Execute failure injection only in sandboxes or approved environments. Never trigger real payments, delete data, or degrade real production for testing.

### 19.1. Multi-Region and Failover

In multi-region topologies, decide whether cohorts stay globally consistent or stratified per region. For regional experiments, never put all candidate in one region and all control in another because network, traffic mix, and dependency differences skew conclusions. Allocate control/candidate within each region and analyze both per-region and campaign-wide.

- Keep experiment ID and assignment policy consistent across failovers.
- Log assigned region and actual serving region.
- Account for database replication lag, write authority, and data residency.
- Check failover region quotas/capacity.
- Never promote globally based solely on one region's good results if other regions have distinct dependencies or traffic profiles.
- If stratified by region, document strata and denominators per group.

### 19.2. Campaign Coordination Runbook

**Before starting Canary:** confirm owner/approver, release identity, cohort contract, sample/time plan, hard guardrails, stable rollback target, data compatibility, concurrency lock, and release controller permissions.

**During campaign:** watch actual exposure and SRM; compare candidate/control over identical windows; HOLD when samples or telemetry are missing; log decision, weights, and operation ID on every change; stop immediately on hard guardrail breach.

**When stopping:** lock promotion, route candidate to 0 per policy, verify new requests hit stable, drain candidate, pause workers if needed, reconcile side effects, and record RTO/RPO.

**When promoting:** step weight per approved schedule, keep stable during the rollback window, cover peak/batch/queue windows, and retire stable only with full evidence and owner approval.

**When closing campaign:** archive analysis report, routing history, artifact/config identity, exceptions, reconciliation evidence, and final decision. Revoke temporary control permissions and free resources per retention policy.

## 20. Integrated Practice: Checkout v1 Control vs. v2 Candidate

### Objectives

- Design stable cohort assignment.
- Deploy stable and candidate in parallel.
- Record exposures and actual serving versions.
- Analyze primary metrics, guardrails, samples, and observation time.
- Automate hold/promote/stop.
- Execute rollback and verify data compatibility.

### Lab Prerequisites

- Kubernetes sandbox with Istio or a cloud gateway supporting cohort-aware routing.
- Two Deployments/Revisions: checkout v1 and v2.
- Sandbox database/cache/queue.
- Gateway capable of stable cohort assignment.
- Metrics, logs, and traces tagged with `release_track`.
- Analysis job able to query assignment/exposure data.
- Release controller authorized to set routing weights.
- No customer data, payment credentials, or production side effects.

### Exercise A — Build the Decision Contract

1. Select release ID and commit/artifact digests.
2. Write the hypothesis.
3. Choose assignment unit (e.g., checkout session).
4. Choose primary metric and denominator.
5. Choose hard guardrails.
6. Define sample size, observation window, and MDE.
7. Set thresholds, stop action, and rollback target.
8. Save the contract before enabling canary.

### Exercise B — Deploy Stable and Candidate

1. Deploy v1 as control.
2. Deploy v2 as candidate at 0% traffic.
3. Verify artifact/config identity.
4. Run readiness, preflight, and warm-up.
5. Run smoke tests over a private route.
6. Verify database/event compatibility.
7. Confirm per-version telemetry.

### Exercise C — Assignment and Routing

1. Configure the trusted gateway to strip client-sent cohort headers.
2. Assign sessions to control/candidate via stable hashing.
3. Record assignment and exposure events.
4. Route control to v1 and candidate to v2.
5. Send repeated test requests within the same session.
6. Confirm the session stays in its cohort.
7. Measure assigned ratio, actual exposure ratio, and SRM.

### Exercise D — Analyze and Promote

1. Start at a small candidate share per contract.
2. Collect primary/secondary/guardrail metrics.
3. Check samples, observation time, and SRM.
4. Compute delta and confidence interval.
5. If evidence is lacking, hold weight and set state HOLD.
6. If PASS, advance to the next approved step.
7. Log decision reason and routing operation ID.

### Exercise E — Automatic Stop

1. Enable a failure mode producing 5xx or duplicate side effects in candidate.
2. Wait for analysis/alerts to trip a hard guardrail.
3. Confirm the controller freezes promotion.
4. Set candidate 0%, stable 100%.
5. Verify repeated stop calls by the controller do not alter the outcome.
6. Verify live routing and business flows.
7. Save incident evidence.

### Exercise F — Rollback and Reconciliation

1. Create a committed operation on candidate.
2. Drop the response to trigger a retry.
3. Route the retry back to stable.
4. Verify stable can read the operation record.
5. Check payment/order/event side-effect counts.
6. Reconcile all UNKNOWN outcomes.
7. Record RTO/RPO and choose forward fix or release retry.

## 21. Deliverables and Acceptance Criteria

| Deliverable | Acceptance Criterion |
| --- | --- |
| Release hypothesis | Measurable and falsifiable; defines change scope |
| Experiment contract | Clear cohort, assignment unit, metrics, sample/time, and thresholds |
| Routing config | Control/candidate routed accurately; client cannot spoof header |
| Artifact record | Traceable digests/versions/config revisions |
| Exposure dataset | Distinguishes assignment from actual serving version |
| Analysis report | Includes denominators, deltas, intervals, SRM, and decision |
| Release controller | State machine, locks, idempotent stop/promotion |
| Rollback evidence | Candidate 0%, stable 100%, live requests verified |
| Data evidence | Schema/event/session/side-effect compatibility and reconciliation |
| Final decision | PROMOTE/HOLD/ROLLBACK with rationale and owner |

### 21.1. Non-Negotiable Conditions

- Do not promote if sample/time gates are unmet.
- Do not promote with unexplained SRM.
- Do not promote if candidate telemetry is missing.
- Stop immediately when a hard guardrail fails.
- Never treat analysis errors or routing UNKNOWN as PASS.
- Never roll back to stable if stable is unsafe or data-incompatible.
- Never retire stable before the rollback window ends and the owner approves.

## 22. Results Report Template

~~~text
Release:
  release_id:
  stable_version:
  candidate_version:
  artifact_digest:
  config_revision:

Assignment:
  unit:
  control_assigned:
  candidate_assigned:
  control_exposed:
  candidate_exposed:
  sample_ratio_status:

Analysis:
  observation_start:
  observation_end:
  primary_metric:
  control_value:
  candidate_value:
  delta:
  confidence_interval:
  minimum_sample_gate:
  duration_gate:
  hard_guardrails:

Decision:
  state:
  action:
  reason:
  routing_operation_id:
  actual_candidate_weight:
  actual_stable_weight:
  owner:
  approval_reference:

Recovery:
  rollback_verified:
  rto:
  data_reconciliation:
  side_effect_reconciliation:
  rollback_window_end:
~~~

Fill the report from real data. If a field is unmeasured, mark `UNKNOWN` or `NOT_MEASURED`; never guess.

## 23. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Per-request randomization for stateful workflows | Single user hits both versions | Assign by session/user/tenant as appropriate |
| Client sends own cohort header | Cohort and routing manipulation | Gateway strips header and assigns internally |
| Counting requests instead of business operations | Retries corrupt denominators | Choose business-aligned units and denominators |
| Not logging actual serving version | Assignment diverges from serving version | Exposure events and release metadata |
| Treating missing metrics as 0 errors | False PASS | UNKNOWN/INCONCLUSIVE and HOLD |
| Promoting before sufficient samples | Misses rare regressions | Sample/time gates |
| Peeking at p-values without stopping rules | Inflated false positives | Fixed horizon or sequential methods |
| Promoting despite SRM | Cohorts may be skewed | Investigate assignment/routing first |
| Aggregate metrics hide candidate bugs | Stable traffic drowns dashboard | Separate metrics by cohort/version |
| Picking primary metrics after viewing data | P-hacking and unreliable conclusions | Pre-register decision contract |
| Two controllers changing weights concurrently | Overwritten routing | Locks, leases, and operation IDs |
| Non-idempotent stop action | Retried commands corrupt weights | Set absolute weights |
| Rolling back route while workers still run | Side effects continue | Pause/drain queues, crons, and workers |
| Ignoring data compatibility | Stable cannot read candidate state | Expand–Migrate–Contract and cross-version tests |
| Retiring stable right after promote | Lose failback path | Maintain rollback window by RTO/risk |
| Putting user IDs in metric labels | Cardinality and privacy risk | Pseudonymized events/logs, bounded metric labels |

## 24. Knowledge Self-Check

1. How does Canary deployment differ from product A/B testing in objective?
2. Why must control and candidate share eligibility, time windows, and request mix?
3. What principles guide assignment unit selection?
4. Why does stable hashing keep cohorts consistent?
5. Why must the gateway strip client-submitted cohort headers?
6. Distinguish assignment from actual exposure.
7. How do primary metrics and hard guardrails differ?
8. Why does minimum observation time not replace minimum sample size?
9. What problem does Sample Ratio Mismatch signal?
10. When must the outcome be HOLD/INCONCLUSIVE?
11. Why must promotion never rely solely on aggregate error rates?
12. Which states must the state machine handle when analysis/routing is undetermined?
13. Why must stop actions be idempotent?
14. If candidate wrote data unreadable by stable, should you route back to stable?
15. How are RTO/RPO measured in a Canary rollback?
16. Why must workers/queue consumers be included in the release plan?
17. When may stable be retired?
18. What evidence is required for capstone acceptance?

**Reference answers:** (1) Canary validates release safety, A/B tests compare product experiences/variants; (2) reduces bias and ensures like-for-like comparison; (3) based on state, session, and business journey; (4) same unit receives the same group across retries/requests; (5) prevents clients from picking cohorts; (6) assignment is the designated group, exposure is the version that actually served; (7) primary evaluates the hypothesis, hard guardrails stop immediately on danger; (8) one guarantees sufficient calendar cycles, the other sufficient statistical evidence; (9) actual group ratio diverges from expected split; (10) insufficient samples/time/telemetry or interval still permits unacceptable regression; (11) stable can mask candidate failures; (12) HOLD, STOPPING, ROLLING_BACK, VERIFYING, and UNKNOWN/ERROR; (13) controller retries must not shift weights unexpectedly; (14) never roll back blindly—use forward fix, adapter, or containment; (15) measure detect, stop, route, drain, verify, and reconcile; (16) workers produce side effects outside HTTP routing; (17) rollback window closed, full evidence, data/queues reconciled, and owner approval; (18) hypothesis, contract, routing, digests, exposure, analysis, controller, rollback, and data evidence.

---

**Operational principle:** a controlled Canary is trustworthy only when assignment is stable, exposure is recorded, metrics have clear denominators, and decisions are pre-defined. The controller increases traffic only when samples/time are met and all gates pass; stops immediately on hard guardrail failures; holds safely and reconciles when telemetry or routing is unclear. Close the campaign only once stable/candidate, data, workers, and side effects are all in a verified state.

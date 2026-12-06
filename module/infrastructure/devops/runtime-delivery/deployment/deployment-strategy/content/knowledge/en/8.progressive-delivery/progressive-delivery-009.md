# Distinguishing Progressive Delivery from A/B Testing and Standard Scaling

## 1. Three activities that share production traffic yet solve three different problems

**Progressive Delivery**, **A/B testing**, and **scaling** often coexist within a cloud-native system. All three can adjust how many users, requests, or Pods participate, yet their goals and decision criteria differ:

- **Progressive Delivery** reduces risk when introducing a new version or feature into production. The system expands exposure step by step, observes health/telemetry, and advances only when guardrails pass.
- **A/B testing** measures the impact of product or experience variants through a designed experiment. Users are assigned to comparison groups under predefined rules, and results are analyzed to see which variant performs better under a hypothesis.
- **Standard scaling** adjusts processing capacity to meet load. The system adds/removes replicas or scales resources up/down with demand, typically keeping the application version and product behavior unchanged.

Remember them with three questions:

| Activity | Question to answer |
| --- | --- |
| Progressive Delivery | Is the new version safe to expand to more traffic? |
| A/B testing | Does variant A or B yield better product outcomes per the hypothesis? |
| Scaling | How much capacity does the system need to serve current and projected load? |

All three can be combined, but never use one activity's output to draw conclusions for another. A Canary is not automatically an A/B test; adding Pods does not mean a release is safe; winning a conversion A/B test does not prove the new system meets SLOs under heavy load.

## 2. Progressive Delivery: controlling release risk

### 2.1. Objective and mechanics

Progressive Delivery introduces changes to production across controlled scopes. Scope can expand by request ratio, user cohort, tenant, region, cluster, or device type. Each step has health gates and explicit decisions:

1. Prepare artifacts, configuration, schemas, and dependencies.
2. Expose the new version to a small scope or parallel environment.
3. Measure errors, latency, saturation, data, and business indicators.
4. Expand scope further as guardrails pass.
5. Hold, pause, abort rollout, or roll back when bad signals appear.
6. Complete the release and keep observing after shifting to 100%.

Techniques used may include:

- **Canary:** shifting a fraction of traffic or a user group to the new version.
- **Blue-Green:** standing up a new environment, testing it, and switching traffic between environments.
- **Rolling Update:** replacing Pods in batches within surge/unavailable bounds.
- **Feature flag/ring rollout:** deploying code first, then enabling features by cohort or ring.
- **Automated analysis:** using metrics/logs/traces and business guardrails for automated or semi-automated promote/abort decisions.

Progressive Delivery focuses on **safety and blast radius control**. The primary question is not whether users like the new feature better, but whether the release functions correctly, stays stable, and qualifies for expansion.

### 2.2. Release guardrails

Commonly tracked signals:

| Group | Guardrail examples |
| --- | --- |
| Health | Pods Ready, clean startup, no abnormal restarts |
| Reliability | HTTP 5xx, timeouts, exceptions, retries, and failed request rate |
| Performance | p95/p99 latency, throughput, and processing duration |
| Saturation | CPU/memory, throttling, connection pools, queue lag |
| Data integrity | Duplicate records, invalid states, migration errors |
| Business safety | Payment failures, order failures, abnormal refunds, or miscalculated transactions |

Guardrails must be defined before opening traffic. A severe fault like duplicate charges or data loss may require an immediate stop even if overall error rates stay below statistical limits.

### 2.3. Progressive rollout example

Suppose the `orders` service is releasing v2.4:

~~~text
Stable v2.3: 100% traffic
       |
Canary v2.4: 1%  → verify routing and health
       |
Canary v2.4: 5%  → compare errors, latency, DB, and queues
       |
Canary v2.4: 20% → inspect higher load and business behavior
       |
Canary v2.4: 50% → evaluate at substantial traffic share
       |
Canary v2.4: 100% → complete transition
~~~

Percentages are illustrative. Hold duration at each step depends on traffic volume, sample counts, risk level, and business cycles. If data is insufficient, hold steady or extend observation; never advance merely because time expired.

## 3. A/B testing: measuring the impact of a product hypothesis

### 3.1. Different goal from release safety checks

A/B testing is a controlled experiment comparing two or more variants. Before running, product/analytics teams define:

- **Hypothesis:** which change is expected to improve what outcome?
- **Variants:** A is control, B is treatment; differences must be explicitly described.
- **Assignment unit:** user, account, tenant, session, or appropriate entity.
- **Primary metric:** conversion, retention, revenue per user, task completion, or another KPI.
- **Guardrails:** latency, error rate, refunds, complaints, unsubscribes, or protective indicators.
- **Sample size and duration:** sufficient to detect a practically meaningful effect.
- **Analysis rules:** stopping point, missing-data handling, and statistical methods.

A/B testing focuses on **the effectiveness of a change**. Example: does a green "Pay" button increase checkout completion over a gray button? Both variants can run on the exact same backend version, differing only in UI or feature flag configuration.

### 3.2. Grouping and cohort stability

Users must be assigned via predefined rules, usually random assignment or deterministic hashing on an appropriate ID. A user placed in group B should keep seeing variant B throughout the experiment rather than flipping between A and B.

Pseudocode example:

~~~text
bucket = stable_hash(experiment_id, account_id) mod 100
if bucket < 50:
    assign variant A
else:
    assign variant B
~~~

This illustrates assignment logic only. Production requires handling shared accounts/tenants, anonymous users, consent, cross-device sessions, bots, internal employees, and privacy. Never use sensitive personal attributes as bucketing keys without proper justification and controls.

### 3.3. Metrics and statistical inference

A/B tests must compare results on the matching assignment unit. For example, conversion rate:

\[
ConversionRate = \frac{UsersWithDesiredOutcome}{EligibleExposedUsers}
\]

If the assignment unit is `account`, denominators and results should also be computed per `account`. Do not divide transactions by sessions and call that a user conversion rate.

Results should examine:

- Absolute and relative differences between A and B.
- Confidence intervals or estimate uncertainty.
- Sample size, power, and minimum detectable effect (MDE).
- Experiment duration covering relevant daily/weekly or seasonal cycles.
- Sample Ratio Mismatch (SRM): do observed group splits diverge significantly from the designed split?
- Whether guardrails degraded even when the primary metric improved.

Never stop an experiment early just because a dashboard temporarily shows B winning. Continuously peeking and stopping at favorable moments inflates false-positive risk unless proper sequential testing methods are used.

### 3.4. A/B testing does not replace safety testing

A variant might boost conversion while simultaneously causing payment errors, raising latency, or corrupting data. Thus, A/B tests also require technical and business guardrails. If a severe guardrail fails, stop the treatment per predefined rules even when primary metrics look positive.

## 4. Scaling: adjusting capacity to match load

### 4.1. Purpose of scaling

Scaling adjusts system capacity to handle load, preserve performance, and optimize costs:

- **Horizontal scaling:** adding or removing replicas/instances.
- **Vertical scaling:** increasing or decreasing CPU/memory on an instance/Pod.
- **Autoscaling:** dynamically scaling based on CPU, memory, request rate, queue depth, or custom metrics.
- **Cluster/node scaling:** adding or removing nodes to fit workloads.

Scaling normally alters neither the application version nor user cohorts. For instance, `orders` v2.3 keeps running while HPA scales from 4 to 12 Pods when CPU or traffic climbs.

### 4.2. Illustrative Kubernetes HPA

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders
  namespace: prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
  minReplicas: 4
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

This HPA scales the `orders` Deployment replica count to steer average CPU utilization toward 70%, bounded between 4 and 20 replicas. Configure appropriate resource requests; HPA CPU utilization is computed relative to requests. Using request rate or queue depth requires configuring custom/external metrics adapters and verifying metric availability.

A node autoscaler can provision nodes when Pods become unschedulable, but needs startup time and cloud quota. HPA increasing replicas does not guarantee nodes are instantly ready to run them.

### 4.3. Scaling is not a rollout

Increasing replicas from 4 to 12 while all Pods run the same image/config revision is scaling. Replacing image v2.3 with v2.4 and gradually ramping traffic to v2.4 is a release. Both may happen concurrently, yet must be tracked separately:

- Scaling asks whether capacity suffices for current load.
- Progressive Delivery asks whether the new version is safe for more traffic.

A system can scale smoothly while the new version still suffers business bugs. Conversely, a new version can be functionally sound yet lack capacity under rising traffic.

## 5. Comparison table of the three concepts

| Criterion | Progressive Delivery | A/B testing | Standard scaling |
| --- | --- | --- | --- |
| Goal | Reduce release risk | Measure causal impact of variants | Meet capacity demand |
| What changes | Version, feature, or release scope | Experience/variant under test | Instance/Pod count or resources |
| Distribution method | By traffic, cohort, ring, region, or environment | Stable assignment bucketing | Scheduler/autoscaler adds or removes capacity |
| Key criteria | Health, SLOs, data integrity, release guardrails | Primary KPI, guardrails, sample size, statistics | CPU/memory, throughput, queues, latency, cost |
| Timeframe | Rollout stages and observation windows | Enough time/samples for statistical power | Load fluctuations and autoscaling policies |
| Decisions | Promote, pause, abort, roll back | Pick winner, continue, or stop experiment | Scale out/in or hold |
| Typical failures | New version introduces regressions | Wrong conclusions from bad bucketing or analysis | Under-capacity, slow scaling, or over-scaling |
| Example | Canary 5% then ramp to 25% | 50% users see CTA A, 50% see CTA B | HPA scales `orders` from 4 to 12 Pods |

## 6. Relationship between Progressive Delivery and A/B testing

Both activities can share routing mechanisms or feature flags, yet their goals must remain distinct:

**Progressive Delivery uses Canary to validate safety of new code.** A small group gets the new version while operations compares error rates, latency, saturation, and business indicators. If stable, expand scope; if faulty, halt or roll back.

**A/B testing uses assignment to compare product effectiveness.** Two user groups remain on variants A/B as designed, measuring KPIs and guardrails throughout the experiment. Once finished, product teams analyze results to pick the winning variant.

A Canary can be randomized by user, yet that does not turn it into an A/B test. If you only monitor errors and latency to decide whether to advance a release, it remains progressive delivery. An A/B test can run on a single application version via feature flags without deploying two separate images.

### 6.1. Two scenario examples

**Scenario A – validating a new backend version**

- Stable `orders` v2.3 receives 95% of requests.
- Canary `orders` v2.4 receives 5%.
- Goal: catch serialization bugs, 5xx spikes, latency increases, and payment failures.
- If guardrails pass, ramp Canary to 20%, 50%, then 100%.
- If v2.4 causes errors, return traffic to v2.3.

This is Progressive Delivery.

**Scenario B – testing two checkout layouts**

- The same backend is already stably deployed.
- Group A sees the current checkout button; group B sees a new layout.
- Users/accounts are stably bucketed 50/50.
- Primary KPI: checkout completion; guardrails: payment failures, latency, and refunds.
- After sufficient samples and statistical analysis, decide whether to adopt the new design.

This is A/B testing.

### 6.2. When combining both

You can roll out backend v2 via Canary to confirm safety first. Once the backend stabilizes, use feature flags to run an A/B test between two UI experiences. In that setup:

1. Canary validates backend release safety.
2. Feature flags control product variants.
3. Experiment assignment keeps A/B cohorts stable.
4. Autoscalers adjust capacity for aggregate and per-group load.
5. Dashboards must distinguish release tracks from experiment variants so data is never conflated.

Changing backend, UI, pricing, ranking algorithms, and infrastructure config simultaneously makes causal attribution very hard. Minimize variables changed within a single experiment or design analysis accordingly.

## 7. Relationship between Progressive Delivery and Scaling

### 7.1. Scaling supports rollouts but does not determine release quality

As Canary ramps from 5% to 50%, the Canary group needs extra replicas or capacity for the added load. Autoscaling helps, yet systems need time to scale out, pull images, warm caches, and open connections. Ramping weights faster than capacity scales can overload Canary even with bug-free code.

Conversely, while a rollout is paused, HPA can still scale Stable or Canary based on their metrics. That does not mean the release was promoted.

### 7.2. Prevent autoscaling from masking regressions

Suppose Canary consumes twice the CPU per request compared to Stable. HPA automatically adds Canary Pods, keeping latency within SLO. Looking only at latency might hide a major resource cost regression.

Therefore, also compare:

- CPU-seconds per successful request.
- Memory per Pod and total memory per track.
- Replicas needed for equivalent RPS.
- Queue lag and connection pools.
- Estimated cost per transaction or per 1,000 requests.

Autoscaling can protect SLOs short-term, yet it does not erase efficiency or cost regressions.

### 7.3. HPA and rollout controllers must coordinate

When using Argo Rollouts or progressive delivery controllers, clarify who owns replica counts. HPA can target a Rollout, but scaling policies and how the controller splits replicas across stable/canary must be configured and tested for your tool version. Avoid creating multiple HPAs targeting the same scale target or letting autoscalers and pipelines overwrite one another.

With two separate Deployments for Blue and Green, separate autoscaling policies may be needed. Set appropriate min/max bounds so Green has sufficient replicas pre-cutover and Blue retains capacity to absorb traffic upon rollback.

## 8. Tooling and implementation examples

### 8.1. Progressive Delivery tools

- **Argo Rollouts:** provides `Rollout` resources, `setWeight`/`pause` steps, analysis, and traffic router integrations.
- **Flagger:** automates progressive delivery and metric evaluation with supported providers/ingresses/service meshes.
- **Gateway API/Ingress/service mesh/cloud load balancers:** steer traffic to stable/canary or blue/green.
- **Feature flag platforms:** toggle features by user, tenant, cohort, or rules.

Standard Kubernetes Service selectors do not split traffic precisely 95/5 across requests. When exact weighted routing is required, use a supported traffic router such as a Gateway API implementation, ingress controller, service mesh, or cloud load balancer.

Argo Rollouts snippet example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 6
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:v2.4.0
          ports:
            - containerPort: 8080
  strategy:
    canary:
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - setWeight: 20
        - pause:
            duration: 10m
        - setWeight: 50
        - pause:
            duration: 15m
        - setWeight: 100
~~~

This condensed snippet illustrates step sequencing. Production setups must declare stable/canary Services and `trafficRouting` if precise request-weight steering is needed; without a traffic router, `setWeight` may be approximated via Pod ratios and will not guarantee exact request percentages. Add analysis/health gates, resource requests, probes, image digests, and security settings before production use.

### 8.2. A/B testing tools

A/B testing typically requires:

- Feature flag or experimentation platform for assignment.
- Stable bucketing so users do not switch groups mid-experiment.
- Event tracking capturing exposure events and outcome events.
- Analytics/data warehouse to compute KPIs, cohorts, sample sizes, and statistical tests.
- Guardrail dashboards to stop harmful treatments.

Never assign randomly per request when a user journey spans multiple requests. Users could see both A and B, corrupting results and creating inconsistent experiences.

### 8.3. Scaling tools

- Kubernetes HPA for CPU/memory or custom metrics.
- KEDA for event-driven scaling on queues/streams or supported metric sources.
- Cluster Autoscaler or cloud node autoscaling to provision nodes.
- Vertical Pod Autoscaler (VPA) to recommend or adjust resource requests per config.
- Cloud autoscaling groups/service autoscalers to adjust instance or task counts.

Every scaler needs min/max limits, cooldown/stabilization windows, quotas, and cost alerts. Scaling out too aggressively can trigger connection storms or overload dependencies; scaling in too abruptly can drop in-flight requests without proper draining.

## 9. Picking the right approach for each objective

| Need | Suitable approach | What to measure |
| --- | --- | --- |
| Release new backend while bounding blast radius | Progressive Delivery/Canary | Errors, latency, data integrity, dependencies, business safety |
| Swap full environment after validating new environment | Progressive Delivery/Blue-Green | Green health/capacity, cutover, sessions, rollback |
| Test UI or algorithm to boost conversion | A/B testing | Primary KPI, guardrails, cohorts, sample size, statistics |
| Add capacity for peak-hour traffic | Horizontal/vertical autoscaling | RPS, CPU/memory, queues, latency, cost, quotas |
| Deploy code without exposing the feature yet | Dark deploy + feature flag | Release health, flag state, access permissions |
| Canary traffic growth starves Pods of CPU | Progressive Delivery combined with Scaling | Per-track health and per-track capacity/cost |

If the goal is catching release regressions, use health gates and release metrics. If the goal is selecting a superior product experience, design an experiment. If the goal is absorbing load spikes, adjust capacity. When all three are needed, design each decision separately and document their order.

## 10. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| 5% Canary equals a 5/95 A/B test | Canary checks release safety without necessarily having hypotheses or statistical design | Canary is progressive exposure; it becomes an A/B test only with proper experiment design |
| HPA adding Pods means rollout succeeded | HPA only changes capacity; code may still be faulty | Evaluate version health separately from scaling |
| Variant B winning an A/B test means B's code is safe | KPIs can rise while errors, latency, or data integrity degrade | Release guardrails and technical testing are still required |
| Seeing no errors at 1% means instant expansion is safe | Sample sizes may be too small or rare journeys untouched | Check traffic mix, sample counts, cycles, and risk |
| Adding replicas lowers all latency | Dependencies, locks, queues, or databases may be bottlenecks | Identify the bottleneck before scaling |
| A/B groups can reassign per request | Cross-contaminates cohorts and breaks UX consistency | Use stable assignment per experimental unit |
| Autoscaling replaces capacity planning | Quotas, node startup, IPs, and dependencies still have limits | Maintain headroom and measure real scale times |
| Aggregate dashboards tell the whole story | Small shares get masked inside overall totals | Segment by release track and experiment variant |

## 11. Hands-on lab: distinguishing and combining the three activities

**Context:** the `orders` team wants to release backend v2.4, test a new checkout UI, and prepare for peak load. Infrastructure includes Kubernetes, Gateway API or ingress with weighted routing, feature flags, Prometheus/Grafana, and HPA.

### Part A – Classify objectives

1. Write the release objective for backend v2.4 and choose Canary or Blue-Green.
2. Write the product hypothesis for the new checkout UI, choosing primary KPI and guardrails.
3. Identify which load metrics should trigger HPA along with min/max replicas.
4. Map which decisions belong to the release controller, experiment platform, and autoscaler.

### Part B – Execute Progressive Delivery

1. Deploy v2.4 using a verified artifact digest.
2. Open 5% traffic to Canary.
3. Observe error rate, p95/p99, CPU/request, DB connections, and payment failures.
4. Ramp to 20% if guardrails pass; halt or roll back in the lab if faults appear.
5. Log timestamps, release ID, traffic weight, and decision rationale.

### Part C – Design an A/B test

1. Use a feature flag to stably bucket accounts into A/B.
2. Define the checkout completion KPI, denominator, and MDE.
3. Calculate sample size/time window from projected traffic.
4. Check SRM, exposure events, and outcome events.
5. Analyze results alongside technical/business guardrails; never conclude from a single dashboard snapshot.

### Part D – Execute Scaling

1. Create an HPA for `orders` with suitable min/max and CPU target.
2. Generate test load in the lab and observe replica counts.
3. Inspect Pod Ready time, node autoscaling, queues, and database connections.
4. Compare cost per 1,000 requests before and after scaling.
5. Verify autoscaling neither overrides nor distorts rollout promotion steps.

**Completion criteria:** learners can explain the three distinct goals; run a guardrail-driven release; design an A/B experiment with cohorts and statistics; configure load-based scaling; and demonstrate that the three mechanisms do not substitute for one another.

## 12. Selection and operations checklist

### Progressive Delivery

- [ ] Release ID, artifact digest, and config revision present.
- [ ] Initial scope, traffic ramp steps, and health gates defined.
- [ ] Metrics split stable/canary, with sufficient samples and business guardrails.
- [ ] Pause/abort/rollback conditions and accountable owners established.

### A/B testing

- [ ] Hypothesis, control/treatment, and assignment unit defined.
- [ ] Stable assignment, exposure events, and outcome events instrumented.
- [ ] Primary KPI, guardrails, sample size, MDE, and duration determined.
- [ ] SRM checks, bias controls, missing-data handling, and analysis rules ready.

### Scaling

- [ ] Scaling trigger metrics reflect actual bottlenecks.
- [ ] Requests/limits, min/max, cooldowns, and quotas configured.
- [ ] Node capacity, IPs, storage, and dependencies sufficient for scale-out.
- [ ] Scale-in drains cleanly without interrupting requests/jobs.
- [ ] Cost and efficiency per unit of work tracked.

**Key takeaway:** Progressive Delivery ensures a change expands safely; A/B testing discovers which variant yields better outcomes; scaling provides capacity to match load. They can work together within the same system, yet each activity requires its own objectives, measurements, and decision criteria.

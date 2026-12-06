# Progressive Deployment Using Provider-Managed Traffic Splitting

> **Lesson Scope:** Serverless Deployment in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides releasing new versions using traffic-splitting capabilities provided by the serverless platform, monitoring the candidate with a portion of traffic, increasing the percentage based on quality gates, and rolling back to the stable version when needed. Examples include Cloud Run revision traffic splitting, AWS Lambda weighted aliases/CodeDeploy, API Gateway canary, and Azure Functions/App Service deployment slots on supported hosting plans.

## 1. What Is Progressive Deployment in a Serverless Environment?

A serverless platform manages most of the application runtime infrastructure, such as servers, instance lifecycles, or capacity. Instead of replacing individual VMs or Pods manually, development teams typically release a new revision/version and use the provider's routing capabilities to decide which requests go to the old build and which go to the new build.

For example, a checkout service is running revision v1. Revision v2 is deployed first without receiving production traffic. After verification, the platform shifts 5% of requests to v2 and keeps 95% on v1. If metrics pass the gates, the percentage increases gradually; if errors occur, traffic returns to v1.

~~~text
                 Production requests
                         |
                         v
                Provider routing layer
                         |
                +--------+--------+
                |                 |
             Stable v1         Candidate v2
                |                 |
              95%                 5%
                |                 |
                +--------+--------+
                         |
                  Metrics / traces
                         |
                Error, latency, cost,
                concurrency, business SLI
                         |
                  Promote / Hold /
                   Roll back
~~~

Progressive deployment reduces initial blast radius and enables observing the new version under real traffic. This approach works well when the provider supports splitting traffic across revisions/versions or when an API gateway/edge layer can route by percentage.

Not all serverless services have the same mechanism. Some platforms support direct weighted routing; some only offer deployment slots/swaps; some require API Gateway, a load balancer, or feature flags to create a traffic split. Verify the capabilities of the exact service, region, and hosting plan before designing a release.

## 2. Distinguishing Version, Revision, Alias, Slot, and Traffic Split

Terminology varies across providers, though the concepts usually serve similar roles:

| Concept | Meaning | Example |
| --- | --- | --- |
| Artifact | Immutable built code/image package | Container image digest, function package |
| Version/revision | Specific deployment of an artifact and runtime config | Lambda published version, Cloud Run revision |
| Alias | Stable name pointing to a version or routing configuration | Lambda alias `live` |
| Deployment slot | Parallel deployment environment for warming/testing/swapping | Azure App Service staging slot |
| Traffic split | Percentage of requests routed to each version/revision | v1 95%, v2 5% |
| Canary | Candidate build receiving a small portion of traffic for evaluation | 5% traffic to v2 |
| Promotion | Increasing the share or shifting all traffic to the candidate | 5% → 25% → 100% |
| Rollback | Returning traffic or alias to the stable build | v2 0%, v1 100% |

An alias is not necessarily a separate version; it is a reference name and may carry a weighted routing configuration. A slot does not always support arbitrary percentage splitting. A revision can exist without receiving production traffic.

### 2.1. Traffic Split Differs from Scaling

Increasing traffic percentage to v2 does not necessarily increase total capacity. The provider may automatically scale the candidate based on request count/concurrency, but max instances, concurrency limits, quotas, and cold starts still affect responsiveness.

### 2.2. Traffic Split Differs from Feature Flags

Traffic splitting selects the target version or revision. Feature flags select behavior inside the application, potentially by user, tenant, or request. Both can be combined: route 5% of traffic to v2 and enable a new feature only for a small cohort within v2. Clearly document both layers to avoid misattributing metric changes.

## 3. When Should You Use Provider-Managed Traffic Splitting?

Appropriate when:

- The provider supports routing between multiple versions/revisions.
- You want to observe the candidate under bounded production traffic.
- Metrics/alerts are sufficient to compare candidate and stable.
- The old version can continue running during the transition period.
- Schemas, events, caches, and external dependencies are mixed-version compatible.
- Rollback can be performed via a fast routing change.
- Traffic is sufficient to collect meaningful samples within the observation window.

Consider alternatives when:

- The provider does not support traffic splitting for the runtime/plan in use.
- The application requires session affinity or stateful connections that the routing layer cannot preserve.
- The candidate cannot share the same database/event contract with stable.
- Side effects cannot be bounded or reconciled.
- Traffic is too low to evaluate the candidate in an acceptable timeframe.
- The release requires simultaneous incompatible infrastructure or data changes.

In those cases, you can use gateway routing, versioned endpoints, feature flags, safe shadow traffic, or a planned maintenance window.

## 4. Differences Across Providers

Capabilities and terminology vary by product. The following table is a conceptual map, not a guarantee that every hosting plan supports every feature.

| Platform | Common Mechanism | How Traffic Is Shifted |
| --- | --- | --- |
| Google Cloud Run | Revision traffic splitting and revision tags | Set percentage per revision; tags have dedicated URLs for testing |
| AWS Lambda | Published versions, weighted alias routing | Alias points to primary version and can allocate weight to a secondary version |
| AWS Lambda + CodeDeploy | Canary/linear deployment configurations, alarms, and hooks | Automatically increases weight on a schedule and rolls back when alarms trigger |
| Amazon API Gateway | Stage canary settings | Routes a percentage of stage requests to a canary deployment |
| Azure Functions / App Service | Deployment slots and slot swaps; some configurations support traffic routing percentages | Warm slot, swap, or route by percentage depending on hosting plan/features |
| Providers without direct split | API Gateway, load balancer, edge routing, or feature flags | Build a dedicated routing layer and manage release gates there |

### 4.1. Google Cloud Run

Cloud Run deploys services as revisions. Traffic can be split across revisions by percentage, and tags can be attached to access a revision via a dedicated URL during testing. Tagged revisions are useful for smoke testing before shifting production traffic.

Example:

~~~bash
gcloud run services update-traffic checkout \
  --to-revisions checkout-00041=95,checkout-00042=5 \
  --region=asia-southeast1
~~~

Revision names and regions are examples only. Check existing revisions before running the command. Traffic percentage is a routing target; actual request counts in a short window may deviate due to low traffic and request distribution.

### 4.2. AWS Lambda Weighted Alias

Lambda has published versions and aliases. An alias can point to a primary version and configure weight for an additional version. This is an invocation-level routing mechanism at the alias.

Example setting version 42 as primary and allocating 10% weight to version 41:

~~~bash
aws lambda update-alias \
  --function-name checkout \
  --name live \
  --function-version 42 \
  --routing-config '{"AdditionalVersionWeights":{"41":0.1}}'
~~~

In this example, the `live` alias distributes most invocations to version 42 and a portion to version 41 according to the configured weight. Use published versions instead of `$LATEST` so releases are reproducible. Verify event sources, concurrency, environment, and version-bound settings before switching the alias.

### 4.3. AWS Lambda with CodeDeploy

CodeDeploy can orchestrate canary or linear deployments, integrating CloudWatch alarms and lifecycle hooks. For example, a deployment configuration can shift a small percentage first, wait a set duration, and then shift the remainder.

Example configuration names:

~~~text
CodeDeployDefault.LambdaCanary10Percent5Minutes
CodeDeployDefault.LambdaLinear10PercentEvery1Minute
CodeDeployDefault.LambdaAllAtOnce
~~~

Choose canary/linear based on traffic volume, error detection time, and risk tolerance. Alarms need reasonable denominators/samples; a metric with zero requests may indicate missing evidence rather than PASS. Lifecycle hooks should have clear timeouts and failure behavior.

### 4.4. Amazon API Gateway Canary

API Gateway can split a portion of a stage's traffic to a canary deployment. This mechanism operates at the API Gateway layer, which may differ from a Lambda weighted alias behind it.

If an API Gateway canary routes to a Lambda alias that is already weighted, two layers of distribution may exist. In that case, the final ratio is not simply a single number. Release design must map out every routing layer and measure which version actually handles requests.

### 4.5. Azure Functions and Deployment Slots

On hosting plans that support deployment slots, a new version can be deployed to a staging slot, warmed up, and verified before swapping with production. App Service also provides a traffic routing percentage mechanism in supported configurations. Specific capabilities depend on service type, hosting plan, and platform configuration; do not assume all Functions plans share identical slot/routing behavior.

Slot settings can be marked slot-sticky, suitable for app settings/connection strings that differ between staging and production. Before swapping, verify which settings stay with the slot and which move with the application content. Swapping does not automatically prove schema or data compatibility.

## 5. General Progressive Release Workflow

A safe workflow typically includes these steps:

1. Build an immutable artifact from a locked commit.
2. Scan/test and store digest/provenance.
3. Create a new version/revision/slot.
4. Attach appropriate config/secret revisions.
5. Run preflight, warm-up, and smoke tests without production traffic.
6. Start a small traffic split or enable the candidate at a low percentage.
7. Observe candidate and stable by version, region, and route.
8. Hold the percentage if time/sample requirements are not met.
9. Increase traffic when all quality gates pass.
10. Shift 100% traffic and keep the old version during the rollback window.
11. Retire the old version only after verifying data, side effects, and the rollback window.

~~~text
Build + scan
     |
     v
Deploy candidate (0% production traffic)
     |
     v
Warm-up / smoke / compatibility
     |
     v
Canary 1-5%
     |
     v
Observe health + business guardrails
     |
  +--+-------------------+
  |                      |
Fail / inconclusive     All gates pass
  |                      |
  v                      v
Hold / rollback       Increase weight
                         |
                         v
                    10% -> 25% -> 50%
                         |
                         v
                      100%
                         |
                         v
                Observe rollback window
                         |
                         v
                   Retire stable
~~~

Percentages and step counts must be based on risk class and traffic. There is no single ramp schedule suited for every service.

## 6. Preparing the Candidate Before Receiving Traffic

The candidate must be deployed and verified before the routing layer sends production requests.

Checklist:

- Artifact digest/version matches the release.
- Runtime, memory/CPU/concurrency, and timeout are correct.
- Environment variables, configs, and secret references are valid.
- IAM/service identity has the minimum required permissions.
- Network, VPC connector, DNS, and TLS work.
- Database schemas and event contracts are compatible.
- Health/readiness or platform startup checks pass.
- Cache/model/connection pool warm-up is complete if needed.
- Logs, metrics, and traces carry release/version metadata.
- Synthetic tests without real side effects have PASSED.

With function runtimes, cold starts can make the first request slow. With managed serverless containers, a new revision may need to scale its first instance. Do not test only a warm invocation if production will experience frequent cold starts.

### 6.1. Warm-Up Is Not Always Performed by the Provider

Some platforms support minimum/provisioned instances or startup probes; others require synthetic invocations or a warm-up route. Understand the cost and semantics of that mechanism. Do not assume deploying a revision means all instances are already initialized.

### 6.2. Avoiding Warm-Up Side Effects

Warm-up should use read requests, a test tenant, or sandbox dependencies. Do not create real payments, orders, emails, webhooks, or production events without idempotency and cleanup/compensation procedures.

## 7. Choosing Traffic Weights and Observation Windows

Traffic weight determines the share of requests routed to the candidate. A small percentage reduces blast radius, but also accumulates candidate samples slowly.

Example for a service receiving 20,000 requests per hour:

| Candidate Weight | Expected Requests per Hour |
| ---: | ---: |
| 1% | 200 |
| 5% | 1,000 |
| 10% | 2,000 |
| 25% | 5,000 |
| 50% | 10,000 |

This is an expected average, not a guarantee of exact request counts. If traffic varies by hour, region, or route, actual sample counts will differ.

### 7.1. Choosing Percentages by Blast Radius

- Low-risk, easily reversible changes: can start at a higher percentage per policy.
- Payment/auth/data path changes: start small and set strict guardrails.
- Low traffic: needs a longer window or supplemental synthetic/load testing.
- Candidate needing startup capacity: ensure concurrency/instance limits are sufficient before raising weights.
- Multi-region releases: can deploy region by region before scaling globally.

### 7.2. Time and Sample Size Are Two Separate Conditions

Both are required:

- Minimum observation time to cover warm-up, peak windows, batch/cron jobs, and relevant business cycles.
- Minimum sample size in the appropriate unit: invocations/requests for errors/latency; users/orders/tenants for business experiments if that is the unit of analysis.

Do not promote just because 10 minutes have passed if the candidate has only received 12 requests. Likewise, do not promote just because tens of thousands of requests arrived if the required peak hours have not yet been observed.

### 7.3. Percentages Do Not Guarantee Stable Cohorts

Weighted routing may distribute per request/invocation. The same user can hit multiple versions across different requests unless the provider or routing layer supports affinity. If a workflow requires session affinity, verify platform semantics or use a stable assignment key at the gateway/feature flag layer.

## 8. Quality Gates: Deciding to Increase, Hold, or Reduce Traffic

Gates must be defined before release. Example for checkout:

| Metric | Comparison | Action |
| --- | --- | --- |
| 5xx/error ratio | Candidate vs. stable and baseline | Stop increasing or roll back when exceeding threshold |
| p95/p99 latency | Candidate vs. stable in the same window | Hold percentage if regression occurs |
| Throttles/concurrency | Candidate vs. account quota | Do not increase if near limit |
| Cold start/startup failure | By version/revision | Investigate warm-up/runtime |
| Memory/CPU or instance saturation | By candidate | Increase capacity or reduce traffic |
| Database errors/connection pool | By version | Stop if dependencies are impacted |
| Queue lag/retries/DLQ | By consumer version | Hold/roll back when breaching SLA |
| Business success/failure | By route/cohort | Critical guardrails have stop authority |
| Cost per request/invocation | Candidate vs. stable | Evaluate cost impact |

### 8.1. Using Denominators

A 0% error ratio across 5 requests does not carry the same confidence as 0% across 50,000 requests. Dashboards should display error counts and total requests, not just ratios.

### 8.2. Low Traffic and Inconclusive States

If the candidate lacks sufficient samples, the right state is hold/inconclusive. Never treat no-data as zero errors. You can hold the current weight, extend the observation window, use synthetic tests, or pick a representative cohort/route.

### 8.3. Safety Stops Do Not Wait for Minimum Samples

If duplicate payments, data corruption, authorization bypasses, or security bugs occur, stop the candidate immediately per incident policy. Do not wait for the observation window or statistical significance.

## 9. Observing the Right Version Across Every Signal

Traffic splitting is only useful if you know which version handled each request.

Attach metadata:

- service name;
- application version or revision;
- release ID and artifact digest reference;
- environment and region;
- function alias/slot/revision if applicable;
- route/operation;
- experiment/feature variant when appropriate.

Monitor:

- request/invocation count by version;
- errors/throttles/timeouts;
- p50/p95/p99 latency;
- cold starts and startup duration;
- concurrency, instance count, max instances/limits;
- dependency errors and connection pools;
- business outcomes;
- queue backlog/retries;
- cost per invocation/CPU/memory.

Do not put request ID, user ID, session ID, or trace ID into high-cardinality metric labels. Keep correlation IDs in logs/traces per policy. With provider-managed routing, verify that telemetry reflects the version that actually processed the request rather than just the stage/alias that received it.

## 10. Database, Event, and State Compatibility

During weighted rollout, v1 and v2 run concurrently. They may read/write the same database, cache, object store, or queue. Therefore, rolling back traffic does not automatically restore data state.

### 10.1. Database Schemas

Use Expand–Migrate–Contract:

1. Add new columns/tables/fields in a backward-compatible way.
2. Deploy code capable of reading both old and new formats.
3. Perform controlled backfill/dual-write if needed.
4. Shift traffic and verify data.
5. Drop old fields only after the rollback window ends.

Do not run migrations that break v1 before v1 stops receiving traffic and is no longer a rollback target.

### 10.2. Events and Queues

A v2 producer may emit a new event schema while a v1 consumer is still running. Keep events backward-compatible or version schemas. Inspect DLQs, retries, and replays before rolling back consumers.

### 10.3. Sessions and Caches

If requests from the same user can cross versions, session/cache formats must be compatible. Do not store local state understood only by the candidate if the next request might hit stable. Use a shared store or sticky routing when justified and supported by the provider.

### 10.4. External Side Effects

A v2 invocation may already have captured a payment or sent a webhook before rollback. Rollback only stops new requests to v2; it does not revoke side effects that already occurred. Use idempotency keys and reconciliation to prevent duplicates on retries.

## 11. Cold Starts, Concurrency, and Capacity During Traffic Splitting

Serverless autoscaling does not mean the candidate always has instant capacity.

### 11.1. Cold Starts

Cold starts can come from runtime initialization, dependency loading, VPC/network setup, image pulls, or scaling from zero. A new candidate may exhibit higher latency than stable even with a similar code path.

Observe cold starts separately, perform controlled warm-up, and consider provisioned/minimum instances if latency requirements demand it. Evaluate the cost of keeping warm capacity.

### 11.2. Concurrency and Throttling

- Lambda has concurrency quotas and reserved/provisioned concurrency.
- Cloud Run has concurrency per instance and max instances.
- Azure Functions has scaling behavior and limits by plan/runtime.
- API Gateway has throttling/quotas separate from the backend.

When increasing candidate weight, calculate total requests and concurrency for both stable and candidate. The candidate may be throttled before the total service reaches peak traffic.

### 11.3. Capacity Does Not Equal Traffic Percentage

5% of traffic can represent 50% of CPU load if the candidate handles heavier routes. Analyze request mix, payload sizes, duration, and downstream calls. Do not infer resource percentage solely from traffic percentage.

## 12. Session Affinity and Assignment Consistency

Providers may distribute per request, per invocation, or via cookie/session affinity depending on the product. Do not assume traffic splitting is per user.

If a multi-step flow requires the same version:

- Define whether the assignment unit is request, session, user, tenant, or connection.
- Verify whether the provider supports affinity.
- If needed, use a gateway/edge layer for stable assignment.
- Propagate version/experiment context safely.
- Ensure stable can still read state created by the candidate.
- Avoid pinning variants to instances when assignment is by user.

Sticky routing reduces a single session crossing multiple versions, but it can cause uneven distribution and affect failover. Use it only when business requirements genuinely require it.

## 13. Automating Canary and Rollback

A controller/pipeline can drive traffic weight steps:

~~~text
for weight in [1, 5, 10, 25, 50, 100]:
    set_candidate_traffic(weight)
    wait_until(minimum_observation_time)

    if safety_guardrail_failed:
        set_candidate_traffic(0)
        record_abort()
        stop

    if sample_size_not_met:
        hold_weight()
        continue_observing

    if data_quality_failed:
        hold_weight()
        investigate

    if operational_metrics_pass and business_guardrails_pass:
        continue_to_next_weight
    else:
        set_candidate_traffic(0)
        record_rollback()
        stop
~~~

This is illustrative pseudocode. Real integrations must handle provider API timeouts, rate limits, eventual consistency, deployment operation IDs, and UNKNOWN states.

### 13.1. Set Absolute Weights

Use operations that set the target percentage (e.g., candidate = 10%) rather than "add 10%" if the pipeline can retry. Absolute settings make operations easier to keep idempotent.

### 13.2. Serialize Releases

Only one release should control traffic weights for the same service/environment at a time. Use a concurrency lock or provider deployment operation to prevent two pipelines from overwriting each other's percentages.

### 13.3. Pause and Resume

If samples are insufficient or approval is pending, hold the current weight. Resuming must verify release identity, candidate revision, config, approvals, and routing state before continuing.

## 14. Rolling Back by Shifting Traffic to Stable

When a gate fails, the first action is usually routing new traffic back to stable or 0% candidate:

- Cloud Run: set candidate traffic to 0 and stable to 100.
- Lambda: update alias primary/weighted routing back to the verified version.
- API Gateway: disable or set canary traffic to 0 per stage config.
- Azure slots: switch routing back to the production/stable slot or swap back per verified policy.
- Self-managed gateway: update route weights back to stable.

After routing changes, verify:

1. The provider has applied the new configuration.
2. New requests no longer reach the candidate.
3. In-flight connections/invocations have completed or timed out.
4. Errors/latency have recovered.
5. Workers/async event paths are no longer using the candidate unintentionally.
6. Data and side effects created by the candidate have been reconciled.

### 14.1. Traffic Rollback Is Not Data Rollback

Do not run down-migrations simply because traffic returned to v1. Keep schemas compatible, inspect records/events/caches, and run compensation if side effects already occurred.

### 14.2. When You Cannot Roll Back to Stable

If stable cannot read data written by the candidate, or if stable has a security vulnerability, do not shift traffic blindly. You can disable a feature flag, keep traffic on a safe path, and deploy a forward fix. Decisions must be based on a compatibility matrix and incident policy.

## 15. Distinguishing Rollback from Roll-Forward in Serverless

| Situation | Potentially Suitable Action |
| --- | --- |
| Candidate raises 5xx, stable is data-compatible | Roll back traffic to stable |
| Error is isolated to a new feature | Disable flag/behavior, keep artifact if safe |
| Candidate wrote a new format stable cannot read | Containment and roll-forward/adapter |
| Stable has a security vulnerability | Do not return to stable; release a secure fix |
| Provider routing config is misconfigured | Restore known routing revision |
| Candidate already sent events/payments | Roll back traffic and reconcile side effects |
| New dependency only supports candidate | Forward fix or compatibility bridge |

Every release needs a clear rollback target: version/revision, config revision, alias/slot, schema compatibility, and how to restore traffic.

Set an **RTO** for the time from error detection until traffic routes to stable and verification confirms new requests have left the candidate. RTO must include detection time, provider API calls, routing propagation delay, in-flight requests/invocations, and stable warm-up if the old version scaled to zero. Set an **RPO** for business data that may be affected: traffic rollback does not delete committed invocations, published events, or captured payments. If an external operation's outcome is unclear, reconcile by operation ID before retrying or compensating.

## 16. Costs and Limits When Keeping Multiple Revisions

Keeping stable and candidate simultaneously can incur:

- Costs for instances/minimum instances or provisioned concurrency.
- Invocation/CPU/memory/network costs.
- Cache, database connection, and dependency costs.
- Increased log/trace/metric costs during granular analysis.
- Version/revision/slot quotas and provider limits.
- Costs of keeping the rollback environment longer.

Account for idle capacity of the candidate if warm capacity is required. In serverless, counting only invocation costs can miss minimum instances, provisioned concurrency, storage, API gateway, and data transfer.

## 17. Progressive Serverless Release Runbook

### Before Release

- Identify the provider/service/region and the routing features actually supported.
- Lock artifact digest, version/revision, and config revision.
- Define the stable target and rollback target.
- Verify database/event/cache/session compatibility.
- Choose traffic steps and observation windows.
- Define minimum samples, primary metrics, and safety guardrails.
- Confirm quotas, concurrency, cold starts, and capacity.
- Configure alarms, dashboards, and deployment events.
- Confirm only one pipeline has authority to control traffic.

### During Release

1. Deploy candidate with 0% production traffic or via a test tag/private route.
2. Run config/dependency preflight.
3. Warm up and run synthetic tests.
4. Set the initial small weight.
5. Monitor version-specific metrics and business guardrails.
6. Hold percentage if samples/time are insufficient.
7. Stop immediately if a safety guardrail fails.
8. Increase weight per approved steps.
9. Record provider operation IDs and routing state at each step.

### After Reaching 100%

- Verify the candidate receives traffic properly.
- Keep stable during the rollback window.
- Monitor async workers, events, and business outcomes.
- Confirm no new requests reach stable beyond expected draining.
- Retire stable only with release owner approval.
- Store release records, metric queries, config revisions, and decision evidence.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Assuming every serverless provider supports weighted routing | Wrong release architecture chosen | Check capability by service/plan/region |
| Using `$LATEST` or mutable tags as rollback target | Artifact cannot be reproduced | Immutable published version/digest |
| Increasing traffic immediately after deploy | Cold start/config/dependency errors impact users | Preflight, warm-up, and synthetic tests |
| Looking only at aggregate service metrics | Candidate errors masked by stable | Segment by version/revision |
| Treating 0 errors on a few requests as PASS | Sample size too small | Display numerator/denominator and minimum sample |
| Using traffic percentage as cohort assignment | One user crosses multiple versions | Define request/session/user assignment semantics |
| Splitting traffic at two layers without calculating composition | Actual ratio reaching backend differs from expectations | Map and measure every routing layer |
| Ignoring concurrency/cold starts | Candidate throttles or suffers high latency | Capacity planning and warm capacity |
| Rolling back traffic then running down-migration | Data loss/consumer failures | Separate routing rollback from data recovery |
| Forgetting async invocations/queue consumers | Candidate keeps processing events after HTTP traffic hits 0 | Monitor event sources, worker versions, and drain |
| Two pipelines editing traffic weights concurrently | Releases overwrite each other | Concurrency lock and absolute weight setting |
| Deleting stable immediately after promote | Loss of rollback path | Maintain a rollback window |
| Alarms without minimum samples | False alarms or missed errors | Gate on numerator/denominator and window |
| Treating slot swap as complete validation | Post-swap config/state may be broken | Check sticky settings, dependencies, and post-swap health |

## 19. Hands-On Exercise: Progressive Serverless Checkout Deployment by Traffic Percentage

### Objectives

- Distinguish version/revision/alias/slot and traffic weight.
- Deploy a candidate receiving zero production traffic.
- Run warm-up and synthetic validation.
- Shift traffic in steps and observe the candidate.
- Automatically hold, promote, or roll back based on gates.
- Verify data compatibility and side effects.

### Lab Prerequisites

- Choose a sandbox platform with traffic splitting (Cloud Run, Lambda alias/CodeDeploy, API Gateway canary, or suitable slot routing).
- Checkout stable and candidate builds with distinct versions/digests.
- Dashboard segmented by version/revision.
- Health/synthetic test endpoints.
- Sandbox database/cache/queue with compatible schemas.
- Alarms for errors, latency, throttling, and business guardrails.
- Do not use production payments, credentials, or customer data.

### Exercise A — Deploy Candidate at 0%

1. Build candidate from a locked commit.
2. Record artifact digest/provenance.
3. Deploy the new version/revision/slot.
4. Run preflight, warm-up, and smoke tests via a tagged URL/private route if supported by the provider.
5. Verify the candidate does not yet receive production traffic.
6. Record release/config revisions.

### Exercise B — 5% Canary

1. Set candidate weight to 5%, stable to 95%.
2. Send sufficiently large synthetic traffic with a representative route mix.
3. Monitor request count, error ratio, p95/p99, cold starts, and concurrency.
4. Compare stable/candidate within the same observation window.
5. Verify minimum samples and data quality.
6. If samples are insufficient, hold weight; do not auto-promote.

### Exercise C — Automated Promotion

1. Configure 10%, 25%, 50%, 100% steps in the release plan.
2. Create alarms/analysis gates for each step.
3. Simulate metrics passing gates.
4. Verify the controller sets weights at exact absolute levels.
5. Record provider operation IDs and revision routing after each step.
6. Keep stable during the rollback window.

### Exercise D — Rollback Drill

1. Put candidate at 10%.
2. Simulate error ratio or payment guardrail breach.
3. Trigger alarm.
4. Return candidate to 0% and stable to 100%.
5. Verify new requests no longer reach the candidate.
6. Inspect async event/queue paths.
7. Reconcile records and side effects created by the candidate.
8. Record time from alarm to traffic recovery.

### Exercise E — Comparing Two Routing Layers

1. With Lambda, configure a weighted alias.
2. If API Gateway canary is available, add a stage-level split layer in the lab.
3. Send requests and observe which version actually handles them.
4. Compute the composition of the two routing layers.
5. Return each layer to a stable state and verify rollback.
6. Document the routing diagram alongside metric evidence.

### Lab Log

| Milestone | Stable | Candidate | Candidate Sample | Gate | Decision |
| --- | ---: | ---: | ---: | --- | --- |
| Deploy | 100% | 0% | 0 | Preflight | Traffic not opened |
| Canary | 95% | 5% | Per traffic | Observe | Hold |
| Ramp 1 | 90% | 10% | Per traffic | PASS | Continue |
| Ramp 2 | 75% | 25% | Per traffic | PASS | Continue |
| Ramp 3 | 50% | 50% | Per traffic | PASS | Continue |
| Promote | 0% | 100% | Per traffic | PASS | Keep stable for rollback window |
| Failure drill | 100% | 0% | Candidate failing | FAIL | Rollback |
| Recovery | 100% | 0% | No new requests | Verify | Reconcile data/side effects |

Percentages and samples in the table are examples. Record actual request counts, version/revision, region, observation window, alarm events, and provider routing state.

## 20. Knowledge Self-Check

1. Distinguish artifact, version/revision, alias, slot, and traffic split.
2. Why check provider capabilities before choosing a weighted rollout?
3. How does Cloud Run revision traffic splitting differ from a tagged revision URL?
4. What does a Lambda weighted alias use published versions and aliases for?
5. At which layer does CodeDeploy canary differ from API Gateway stage canary?
6. Why can't you assume every Azure Functions hosting plan has identical deployment slot/traffic routing behavior?
7. Why must a candidate be warmed up before increasing production traffic?
8. How do minimum observation time and minimum sample size differ?
9. Why doesn't weighted routing automatically guarantee a user always hits the same version?
10. If both API Gateway and a Lambda alias split traffic, what must you observe?
11. Why doesn't rolling back traffic reverse database writes or payment side effects?
12. Which metrics need to be segmented by candidate version?
13. When should you hold rather than promote?
14. Why keep stable during the rollback window after the candidate reaches 100%?

**Reference hints:** (1) artifact is the built package, version/revision is the deployment instance, alias is a reference name, slot is a parallel environment, traffic split is the routing percentage; (2) each provider/service/plan has different semantics and limits; (3) split controls production percentage, tag provides a revision access URL for testing; (4) alias routes invocations to published versions and can assign weight to a secondary version; (5) CodeDeploy orchestrates Lambda version/alias deployments, API Gateway canary splits at the stage layer; (6) slot capabilities depend on hosting plan and service; (7) avoid cold-start, config/dependency, and cache failures on real requests; (8) one measures time duration, the other measures valid sample count; (9) routing can be per request/invocation rather than per user/session; (10) composed ratio and the actual version processing requests; (11) committed side effects require reconciliation/compensation; (12) requests, errors, latency, cold starts, throttles, concurrency, dependencies, and business metrics; (13) when samples/time are insufficient, data quality is not met, or uncertainty is high; (14) preserve a failback path when delayed errors emerge and data remains compatible.

---

**Operating principle:** deploy the candidate first, validate and warm up, and only then shift a portion of traffic according to the provider's actual routing capabilities. Increase the percentage when time, samples, and guardrails are satisfied; keep stable during the rollback window. Always track which version actually processes requests, verify database/event compatibility, and remember that shifting traffic back to the old version does not reverse side effects that already occurred.

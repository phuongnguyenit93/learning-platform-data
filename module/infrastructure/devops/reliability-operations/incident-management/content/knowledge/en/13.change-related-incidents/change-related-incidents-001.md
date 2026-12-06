# Correlating Incidents with Code Deployments, Configuration, and Infrastructure Changes

At 09:12, the order creation failure rate rises from 0.2% to 11%. In the system history, three events occur close together: at 08:55 the application deploys a new release, at 09:04 a feature flag is enabled for the first customer group, and at 09:09 the database connection limit configuration is changed. The on-call engineer asks: **“Did the deployment cause the incident?”**

That question is a reasonable starting point, but it is not enough. A change may be pushed to production without receiving traffic yet; a configuration may take effect only after a process reloads; an infrastructure command may start at 09:09 while the actual state only transitions at 09:15; an external provider may degrade simultaneously. Even if a rollback reduces errors, that still requires careful interpretation: did the system change multiple things at once, or are there still confounding factors?

In the **Change Response** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson guides you on how to correlate facts from an incident with **code deployments, configuration changes, and infrastructure changes**. The goal is to know how to locate traces, form and test hypotheses, choose safe mitigations, verify recovery, communicate honestly, and turn investigation findings into stronger defenses. The method is situated within the lifecycle of detection, SEV classification, Incident Command, investigation, mitigation, recovery, blameless postmortems, runbooks, and drills.

> **A change near the time of an incident is a candidate to investigate, not automatically the cause.** While restoring service, evaluate two things simultaneously: what evidence shows the change is involved, and what safety conditions allow reverting or reducing impact.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish *change event*, *deployment*, *configuration activation*, *infrastructure reconciliation*, and *incident impact start*.
2. Trace from an alert/SLI to the related release, commit, artifact, feature flag, config revision, IaC plan, and provider activity.
3. Reconstruct a timeline using **scheduled – started – completed – actually effective – first user impact** milestones, accounting for clock skew.
4. Compare evidence across pre-change and post-change versions/clusters/customers, understanding the limits of causal conclusions.
5. Evaluate rollback, configuration revert, flag-off, traffic shift, roll-forward, and other mitigation options based on safety and verifiability.
6. Coordinate on-call engineers, technical leads, Incident Commanders, data owners, change managers, and communications leads without creating overlapping actions.
7. Verify service recovery using user journeys, SLIs, data, and backlogs rather than just reading “deployment succeeded” status.
8. Write a change–incident record and post-incident action items to improve release pipelines, observability, IaC, runbooks, and drills.

## 2. Three Change Categories and How They Can Affect Service

| Category | Examples | Traces to Look For | Common Incident Scenarios |
|---|---|---|---|
| **Code deployment** | New artifact, upgraded library, schema migration, new background job, API change | Commit/PR, build ID, image digest, deploy ID, running version, rollout status, migration version | Logic bug, new retry behavior, API contract change, data incompatibility |
| **Configuration change** | Timeout, connection pool, rate limit, feature flag, secret reference, routing rule, feature policy | Config revision, audit trail, actor/method of change, before/after values, scope and effective time | Timeout too short, wrong limit, feature enabled out of scope, value takes effect only after reload |
| **Infrastructure change** | IaC apply, cluster upgrade, subnet, DNS, IAM, load balancer, autoscaler, database class | IaC commit/plan/apply, cloud audit, controller event, resource generation, observed state | Connectivity blocked, wrong permissions, DNS routed to wrong target, capacity drop, inconsistent regional data |

The three categories can overlap. An application release may include a migration, environment variable changes, and a replica count change; an IaC apply may modify both IAM policies and database parameters. Therefore, trace the **unit of change that actually took effect**, not just the pipeline name or releasing team.

### 2.1. Ways Changes Affect the System

A change can:

- **Directly break functionality:** the new version miscalculates tax or returns errors for valid transactions.
- **Expose a latent weakness:** increasing connection counts pushes the database against an already low limit.
- **Amplify an external outage:** new retries overload an already slow dependency.
- **Affect only a segment:** a flag is enabled for a specific tenant, region, or device.
- **Alter observability:** an exporter, metric label, or dashboard changes, making metrics appear to rise or drop even when user journeys did not change accordingly.
- **Create delayed impact:** TTLs, cron jobs, cache invalidation, token expiry, schema backfills, or queue replays cause errors to appear hours later.

There is no assumption that “an incident must start within five minutes of a deployment.” **The relevant time window depends on the change mechanism** and system characteristics.

## 3. Distinguishing “Changed” from “Effective”

An incident is often misinvestigated when people look only at when CI/CD reports “success.” Separate these milestones:

| Milestone | Question | Example |
|---|---|---|
| **Authored** | Who or what process created the change request? | PR adjusting timeout created the previous day |
| **Reviewed/approved** | What checks/authorizations were completed? | Review and test pipeline passed |
| **Built** | What code/config does the actual artifact contain? | Image digest sha256… was built |
| **Deployed/applied** | Was the operation to push the new version to the environment executed? | Rollout started at 09:00 |
| **Reconciled/loaded** | Has the actual runtime state received the change? | Pods restarted and read new config at 09:07 |
| **Exposed** | Which users began hitting the new branch? | Flag enabled for 10% of tenants at 09:10 |
| **Impact start** | When did the first verifiable symptom appear? | Checkout errors increased for enabled tenants at 09:12 |
| **Detected/declared** | When did the team learn about and declare the incident? | Alert at 09:15, declared at 09:18 |

A change can be **deployed but not activated**, or **activated without a deployment** (dynamic flag). In addition, an orchestrator may report a resource as applied while processes are still running old configuration, stale caches, or replicas that have not received the change.

### 3.1. Desired State Differs from Observed State

In declarative systems, Git or IaC may describe the desired state. Controllers continuously try to converge the actual state toward that state, but convergence can fail or lag:

~~~text
Commit / IaC plan ──> Desired state ──> Controller / deployment
                                                |
                                                v
                                   Observed runtime state
                                                |
                                                v
                                     Actual user requests
~~~

During an investigation, collect the **desired definition**, the **state reported by the controller**, the **actual version/config per instance**, and **user journey measurements**. Looking only at merged commits or a green pipeline page is insufficient.

### 3.2. Drift and Out-of-Pipeline Changes

*Configuration drift* is the divergence between desired/managed state and actual state, which can arise from manual edits, another controller, automated rules, or provider updates.

For example, IaC states database connection limit = 500, but in reality someone adjusted it to 200 in the console. When a new rollout increases connection bursts, an incident occurs. Reading Git alone would miss this critical condition.

Do not assume every out-of-Git change is malicious or intentional: determine the **change source, authority, reason, and recording process**, then improve traceability and drift control. Focus on system conditions rather than immediately blaming an individual.

## 4. Causal Model: A Change Is Only Part of the Impact Chain

~~~mermaid
flowchart LR
    C["Code/config/infra change"] --> A["New runtime state"]
    A --> M["Technical mechanism: timeout, logic bug, lost permission, resource bottleneck"]
    E["Background conditions: load, dependencies, data, old version"] --> M
    M --> U["User journey degraded"]
    U --> I["Impact evidence: SLI, tickets, synthetic checks"]
    G["Canary, guardrail, rollback, alert"] -. "Prevent / limit / detect" .-> U
    I --> R["Triage, Incident Command, and mitigation"]
    R --> V["Verify recovery and data consequences"]
~~~

Distinguish:

- **Trigger:** the event that causes the system to begin exhibiting errors, such as enabling a flag or changing a route.
- **Mechanism:** how components interact to produce the error, such as timing out before the provider responds.
- **Contributing conditions:** conditions that make the error more likely or spread further, such as insufficient load testing and lack of canary.
- **Impact:** the outcome experienced by users, such as failing to complete payment and requiring state reconciliation.
- **Failed/missing defenses:** controls that were missing or failed to activate, such as alerts watching only CPU.

A report stating only “cause: release v42” does not explain **why v42 caused errors, who was affected, and which defense layer needs fixing**.

## 5. Building a Reliable Change–Incident Timeline

Timestamps are foundational evidence for forming hypotheses, yet they are easy to misinterpret.

### 5.1. Sources to Cross-Reference

| Source | Useful Facts | Limitations |
|---|---|---|
| **CI/CD** | Build, approval, deployment start/finish, artifact ID, stage, rollout target | “Succeeded” does not prove users received the new version |
| **Git/PR/release note** | Diff, reviewers, intent, tests, revert commit | A commit may not be deployed; one image may contain multiple commits |
| **Feature flag/config service** | Revision, scope, rollout %, actor/method, effective timestamp | SDK cache/TTL makes effective time lag behind save time |
| **Kubernetes/orchestrator** | Pod image digest, rollout generation, readiness, restarts, events | Pod Ready does not prove business logic succeeds |
| **Cloud/IaC audit** | Resource policy, apply job, API caller, request ID, before/after config | API accepted does not mean state has converged |
| **Observability** | SLI, logs, traces, latency metrics, alerts, synthetic checks | Ingestion lag, clock skew, sampling, missing traffic |
| **Support/customer** | Time, user group, actual symptom | A ticket may be submitted long after errors began |
| **External provider** | Service status, API errors, endpoint/policy changes | May lack detailed context or exact timestamps |

### 5.2. Recording Accurate Timestamps and Confidence

Prefer a single time standard across systems (e.g., ISO 8601 with explicit timezone) and distinguish **when an event occurred** from **when it was ingested into the logging system**. If services run across multiple regions, verify timezones, NTP, and clock skew before claiming deployment A happened before error B.

Example:

~~~text
09:02:14+07:00  CI/CD reports rollout accepted
09:03:05+07:00  New pods begin serving traffic
09:04:10+07:00  Feature flag enabled for tenant group T
09:05:20+07:00  Client checkout timeout begins increasing
09:07:00+07:00  Metric collector ingests delayed event batch
09:08:32+07:00  First support ticket created
~~~

Looking only at log ingestion time at 09:07 could lead to the wrong conclusion that errors started after the ticket or after another deployment step. Keep both **event time** and **ingest time** when needed.

### 5.3. Tracing the Running Version, Not Just the Requested Version

During a rollout, multiple versions may serve traffic simultaneously. Correlate each request with its release version, image digest, or config revision when telemetry allows. An image tag like “latest” may be insufficient to reconstruct the exact artifact. Use **immutable digests** or deterministic build identifiers when designing traceability.

On-call engineers should know how to query the actual running version in each region rather than relying solely on a “release v42 completed” notice.

## 6. Triage Workflow: From Impact Signals to Related Changes

~~~mermaid
flowchart TD
    A["Bad SLI / user error reports"] --> B["Verify impact and telemetry data"]
    B --> C["Establish impact start and segments"]
    C --> D["Gather code/config/infra/flag changes around relevant window"]
    D --> E["Correlate scope, activation time, and plausible mechanism"]
    E --> F{"Is there a safe mitigation option?"}
    F -- "Yes" --> G["Assess authority, data, reversibility, and expected signal"]
    F -- "Not yet" --> H["Isolate load/flow, check safety conditions, engage SME"]
    H --> E
    G --> I["Execute under Incident Command"]
    I --> J["Verify SLIs, journeys, data, and traffic after change"]
    J --> K{"Is impact reduced and stable?"}
    K -- "No" --> E
    K -- "Yes" --> L["Restored within scope; hand off backlog and postmortem"]
~~~

Detailed workflow:

1. **Lock down problem scope:** which journey is broken, which regions/tenants/devices are affected, what still works, and whether metrics are trustworthy.
2. **Determine time window:** estimated impact start, detection time, and possible propagation delays.
3. **List changes that could have reached users:** deployments, flags, runtime configs, migrations, IaC, secret rotations, autoscaling policies, provider dependencies.
4. **Cross-check scope:** did v42 go only to region A while errors happen in both A and B? Is there a shared factor? Was the flag enabled for 10% while all users fail? Re-examine the hypothesis.
5. **Cross-check mechanism:** 403 errors after an IAM policy change make more sense than “high CPU”; timeouts after a pool cap change require checking connection wait times and retries.
6. **Evaluate mitigations:** stop rollout, disable flag, revert config, rollback, or shed load according to risk.
7. **Record before/after evidence:** avoid overlapping changes that destroy causal reasoning.
8. **Confirm user recovery:** do not treat rollback “success” as incident “resolved.”

### 6.1. When There Are No Recent Deployments

Do not conclude “it cannot be a change-related incident.” Also check:

- Scheduled feature flag activations.
- Expiring or rotated certificates, tokens, and secrets.
- DNS/cache TTLs and auto-refreshing configs.
- Auto-scaling, rebalancing, rescheduling, and controller reconciliation.
- Database schema migrations, index rebuilds, and delayed batch/backfill jobs.
- Quotas/limits, traffic surges, and partner-side changes.
- Changes in shared infrastructure or other teams not listed in the service’s deployment schedule.

It is also possible **there is no related change**: hardware failures, abnormal traffic, dependency behavior, or a long-standing bug newly triggered. Do not force every incident to have a “deployment culprit.”

## 7. Prioritizing Hypotheses by Time, Scope, and Mechanism

A change deserves investigation priority when it exhibits:

1. **Temporal alignment:** effective time aligns plausibly with impact start, accounting for TTL, cache, batching, and propagation.
2. **Scope alignment:** affected segments match where the change landed.
3. **Mechanistic plausibility:** a plausible technical path connects the diff to the symptoms.
4. **Differential evidence:** groups/versions without the change behave differently under comparable conditions.
5. **Intervention evidence:** under controlled stop/revert, quality improves along expected signals.
6. **Alternative hypotheses:** other credible factors and concurrent changes have been checked.

| Evidence | How Strongly Does It Support the Hypothesis? | Caveats |
|---|---|---|
| Errors appear minutes after deploy | Initial lead | Correlation only |
| Errors appear only on instances running new version | Stronger if comparison group is valid | Load balancing and cohorts may differ |
| Diff changes timeout; traces show timeout at that exact hop | Mechanism aligns | Verify actual runtime config and affected pattern |
| After flag revert, errors drop in flag-enabled cohort | Weighty if no concurrent changes | May be confounded by caching or load variation |
| Error reproduces in representative environment with exact revision and load | Increases confidence in mechanism | Test environments cannot simulate every production state |
| Both old and new versions fail; provider status degraded | Weakens code-only hypothesis | New code could still amplify provider errors |

### 7.1. Correlation Does Not Prove Causation

Example: deploy finishes at 09:01, errors spike at 09:05. Yet at 09:04 a network policy changed. Disabling the feature flag reduces errors, while the error rate was already dropping because the provider recovered. Separate interventions and verify the data.

Honest framing:

- **Observed:** “Failure rate for the cohort receiving config revision 42 is higher than revision 41 in the same window.”
- **Hypothesis:** “Revision 42 times out too early when backend tail latency increases.”
- **Confidence:** “Medium; load differences between the two cohorts remain possible.”
- **Next check:** “Compare latency distributions and test config revert on a monitored canary.”

Without complete certainty, **the Incident Commander can still choose a safe mitigation** based on impact evidence and action risk, without waiting for root cause.

## 8. Code Deployments: Checking the Exact Artifact, Rollout, and Compatibility

### 8.1. From Commit to Production Behavior

A code change passes through a chain:

~~~text
PR/commit -> build -> signed/versioned artifact -> deploy -> rollout
  -> routing/exposure -> request/job execution -> business outcome
~~~

Teams need traceability linking artifact, source code, pipeline, release, accompanying config, and actual environment. One build can contain many commits; one commit may not yet be in the running build; an image tag can be reassigned if not managed immutably.

When investigating a deployment, ask:

- **Which version is actually serving each segment?**
- **What changed besides code?** Such as migrations, configuration defaults, secrets, or scheduled jobs.
- **Who is exposed?** Canary 1%, 10%, or 100%; which region/tenant.
- **Is there a mixed-version state?** Are clients, backends, and data compatible while old and new versions coexist?
- **Does the failure delay fit?** When background jobs run, caches expire, traffic rises, or new data is written.
- **Which signals prove rollback helps?** Not just pod Ready counts.

### 8.2. Rollout Strategies and Evaluation Signals

| Strategy | Investigation Value | Risks to Watch |
|---|---|---|
| **Canary** | Compares new-version cohort against control, limits blast radius | Canary may not represent region/load/tenant; aggregate metrics hide errors |
| **Rolling deployment** | Observes changes across instance ratios | Concurrent old–new versions, complex cache and session states |
| **Blue–green** | Can shift traffic between two environments | Shared data/sessions/dependencies may be incompatible on switchback |
| **Feature flag** | Separates deploy time from exposure; can disable faulty branch | SDK cache, dependencies, and side effects may prevent flag-off from undoing everything |
| **Immutable artifact + release marker** | Traces exactly what ran | Ensure all components report accurate versions without leaking high-cardinality labels |

### 8.3. Database Migrations as a Special Case

Rolling back application code after a migration **does not necessarily reverse the data**. For example, a new schema adds a required field, changes an enum format, or begins writing data the old version cannot understand. Some migrations lose information when reversed.

Design with **expand–migrate–contract** where appropriate:

1. Expand the schema compatibly.
2. Allow both old and new versions to operate during the transition window.
3. Migrate data and verify correctness.
4. Contract/delete old structures only after verifying no dependencies remain.

During an incident, inspect **actual schema version and data**, rather than taking “CI rolled back” as a guarantee. If unsafe, consider flag-off, load reduction, read-only mode, or a controlled roll-forward.

### 8.4. Asynchronous Applications and Delayed Failure Emergence

New code may introduce a bug that surfaces only when a queue consumer restarts or a batch runs after midnight. Collect scheduler events, job versions, queue age, retry counts, dead-letter queues (DLQs), consumer lag, and payload schemas. A rollout with normal HTTP error rates can still corrupt business data processing.

## 9. Configuration: Small Changes Can Have Large Impact

Configuration changes are often viewed as “lower risk than code,” yet they can have broad and immediate effects.

| Config Type | Error Example | Facts to Check |
|---|---|---|
| **Timeout/retry** | Timeout below latency tail, retry storm | Before/after values, where applied, backend latency, attempts per transaction |
| **Connection pool** | Pool too small or too large relative to DB limit | Max pool, active/waiting connections, DB connections, load changes |
| **Rate limit** | Blocking valid customers or overloading dependencies | Rules, scope, exemptions, 429/503 per tenant |
| **Feature flag** | Enabling new feature for unintended cohort | Targeting rules, flag revision, exposure events, cache TTL |
| **Cache/TTL** | Stale data, refresh stampede | TTL, invalidation, hit/miss, load spike at expiry |
| **Routing/service discovery** | Routing to wrong endpoint or unready backend | Active routes, endpoint health, DNS/TTL, region |
| **Secret/reference/permission** | Freshly started instances fail to fetch secret | Secret version, IAM permissions, expiry/rotation, startup logs |
| **Business rule** | Orders miscalculate fees, incorrect policy | Rule version, cohort, sample transactions, reconciliation metrics |

### 9.1. Why Knowing Configuration Precedence Matters

A service may read configuration from code defaults, files, environment variables, a config service, and a flag SDK. The effective value depends on override order, version, cache, and process lifecycle.

For example, a file sets timeout = 5s while an environment variable in the Pod sets timeout = 1s. Editing the file to 8s will not change runtime behavior if the environment variable continues to take precedence. During an incident, answer **what the final effective value is on each instance**, not just “what the config file currently says.”

### 9.2. Dynamic Config Changes and Propagation Delay

Saving in a config console does not mean every instance has reloaded. Observe:

- Key/rule name and revision.
- Time updated in the control plane vs. time runtime confirms the revision.
- Targeting (region, tenant, percentage, environment).
- TTL/cache polling or failed push notifications.
- Instances holding stale revisions and when they fell behind.
- Telemetry to split cohorts by config revision where possible.

This is also why **reverting config** may not take effect immediately. If client SDKs cache flags for several minutes, wait or evaluate valid invalidation mechanisms; do not repeatedly toggle settings back and forth blindly.

### 9.3. Secrets and Access Management

Do not paste actual secret/token values into incident chat or postmortems. For investigation, you usually only need the **secret version ID, rotation time, service identity, access permissions, error type, and audit events**. If leakage is suspected, coordinate with the security response process; never publish sensitive data to “prove” a hypothesis.

## 10. Infrastructure: Checking Both IaC and Control Plane Behavior

An infrastructure change can stem from an IaC apply, console edit, automated controller, autoscaler, provider upgrade, or shared dependency change.

### 10.1. Symptom Groups and Changes Worth Checking

| Symptom | Potentially Related Infra Change | Verification Evidence |
|---|---|---|
| **Spike in 403/permission denied** | IAM role, policy, service account, token rotation | Audit logs, effective permissions, errors from affected service |
| **Connection timeouts** | Security group, network policy, NAT, DNS, LB target | Actual routes, DNS resolution, handshakes, packet/network metrics |
| **502/503 spike after node rotation** | Broken readiness/draining, ingress config, insufficient capacity | Rolling events, endpoint health, drain timeline, request distribution |
| **DB latency increase** | Instance class change, IOPS/quota, pool, failover, storage resize | Resource metrics, wait events, query profiles, DB events |
| **Queue lag increase** | Worker scaling policy, shard rebalancing, IAM, broker config | Consumer lag, partition assignment, rejection/error events |
| **Regional outage** | Routing, DNS, region outage, replication/failover setting | Global routing, region health, replication status, synthetic probes |
| **Delayed errors after change** | Cert/token expiry, TTL, scheduled rotation, upgrade batch | Effective/expiry time, job events, cache/lease lifecycle |

### 10.2. IaC Plan, Apply, State, and Reality Can Diverge

Maintain the linkage:

~~~text
IaC commit -> plan (expected diff) -> approval -> apply request
 -> cloud API audit -> actual resource state -> observed service behavior
~~~

A plan describes intent, not proof that resources updated successfully. Apply status likewise does not guarantee business readiness. If a controller auto-reconciles or someone edits directly in the console, actual state can differ from the plan.

**Do not rush a reverse IaC apply** without checking stateful resources, data, regions, and subsequent changes; reverting a network or IAM change could reopen a security hole or sever other connections.

### 10.3. Shared Dependencies and Cross-Team Interference

Suppose both checkout and authentication fail near a checkout deploy. If a shared DNS or IAM resource was also modified, the error scope is broader than checkout code alone would explain. Check **shared choke points across affected flows**, while also checking whether the checkout change merely worsened the symptom.

An incident can result from **an interaction between two independent changes**: the autoscaler lowers minimum replicas while a new release increases connections per replica. Neither change is necessarily “wrong” in isolation.

## 11. Tracking Changes Not Deployed by Your Own Team

Responders sometimes check only their own service’s releases, whereas the system is a web of dependencies:

- **Cloud/platform provider:** version upgrades, behavior changes, quotas, or regional status.
- **Payment/email/identity provider:** API, endpoint, rate limit, certificate, timeout, or policy changes.
- **Clients and mobile apps:** previously installed versions that only begin sending new requests when the server enables a flag.
- **Certificates/DNS/CDN:** expiry cycles and propagation delays causing time-shifted failures.
- **Shared database/cache/message broker:** changes by another operations team affecting one app before another.
- **Business data:** promotions, pricing updates, large data batches, or new customer types triggering untested code paths.

When building the timeline, contact platform and dependency owners, but **do not blame a provider solely because their status dashboard shows a concurrent degradation**. You still must verify the technical path and scope.

## 12. From Change History to Hypotheses: Disciplined Lookup

A candidate table keeps thinking clear:

| Change ID / revision | Effective | Scope | Plausible Mechanism | Supporting Evidence | Counter-Evidence | Safe Verification Step |
|---|---|---|---|---|---|---|
| DEP-218: checkout v2.8 | 09:00–09:06 | Region A, 20% pods | Timeout handling logic changed | v2.8 cohort fails more | v2.7 also has some errors | Compare latency/traces by version |
| CFG-317: timeout 2s | 09:05–09:11 | Tenant T, multiple instances | Timeout before payment responds | High error rate in group T | SDK cache causes uneven timing | Verify effective revision and controlled flag-off |
| INF-044: DB max connection | 09:09–09:14 | Shared database | Connection wait increased | Wait metrics rose | Auth service not failing yet | Inspect active/waiting connections and audit |
| EXT-087: payment latency | Uncertain | External provider | Tail latency increased | Provider status warning | No trace confirmation yet | Inspect traces and response codes |

The table above is a hypothetical example. The IDs, timestamps, and signals do not represent a real incident.

### 12.1. Anti-Anchoring Questions

- If there had been no recent deployment, what would we check?
- If rolling back code does not improve things, what is the next hypothesis?
- What is observed in the cohort that **did not receive the change**?
- Which changes have delayed effect or are unrecorded in the current pipeline?
- Do any metrics look “good” due to lost traffic, missing samples, or changed labels?
- Do concurrent changes share a dependency or load condition?

These questions counter **anchoring and confirmation bias**, not to prolong investigation indefinitely. When a safe mitigation exists, investigate and recover in parallel.

## 13. Measuring Reliability When Correlating Changes

Useful SRE concepts in this lesson:

- **SLI:** quality of the user journey being measured, e.g., ratio of valid payments completing properly.
- **SLO:** SLI target over a defined window.
- **Error budget:** allowable deviation from the SLO.
- **Burn rate:** current error rate relative to allowable error rate under the same definition.
- **Change failure rate:** fraction of deployed changes causing degradation requiring remediation as defined by the organization; it is a process metric, not a method for determining the cause of an individual incident.

A change can degrade an **SLI** while 30-day error budget remains; you still must respond if current users are severely impacted. Conversely, a negative error budget from a past incident does not mean every current deployment is failing.

### 13.1. Before/After Comparisons Can Mislead

| Phenomenon | Example | How to Avoid Wrong Conclusions |
|---|---|---|
| **Traffic mix shift** | Peak hours bring harder transactions | Compare cohorts or control for relevant segments |
| **Missing metrics** | Exporter stops sending data after deploy | Check freshness, sample volume, synthetic/client telemetry |
| **Sample dilution** | One tenant fails 40% while global SLI looks fine | Segment by tenant/region/journey |
| **Concurrent changes** | Flag revert coincides with provider recovery | Record timeline and test independent signals if feasible |
| **Warm-up/caches** | Rollback just finished while cache holds stale entries | Observe until propagation and business flows stabilize |
| **Selection bias** | Canary runs only in a low-load region | Design representative cohorts; do not overgeneralize |

**Never treat a 100% success rate with a denominator of zero as proof of service health.** Requests may be blocked before reaching the application, or telemetry may be broken.

## 14. Roles in Incident Command When a Change Is Suspected

| Role | Change-Related Responsibilities |
|---|---|
| **Incident Commander (IC)** | Keep focus on recovery, assign roles, coordinate production changes, assess SEV and update cadence |
| **Technical/Operations Lead** | Synthesize hypotheses, propose rollback/flag/config mitigation, assign operators and verification signals |
| **Release/Deployment Owner** | Trace artifacts, rollouts, canaries, pipelines, diffs, and revertability |
| **Configuration/Platform Owner** | Verify effective config, drift, IaC, cloud audit, and resource state |
| **Data Owner/Domain SME** | Assess schema, pending transactions, integrity, idempotency, and replay/failover safety |
| **Scribe/Timeline Keeper** | Log changelog, impact start, decisions, before/after actions, and verifiable evidence |
| **Communications Lead** | Communicate verified impact and actions; avoid stating causes while still hypothetical |
| **Support Liaison** | Relay customer reports, confirm scope, link tickets, and track follow-up |
| **Change/Security Authority** | Provide authorization or controls appropriate to emergency, data, or security changes |

Each title does not require a separate person. However, it must be clear **who has execution authority, who approves when needed, and who decides to declare restored**. The IC does not automatically hold permission to rewrite databases or bypass security policy.

### 14.1. A Single Source of Change Truth During an Incident

During an incident, maintain at minimum one shared list of:

- Changes **already executed** and when they took effect.
- Changes **pending, in progress, or auto-adjusting**.
- Proposer, executor, and policy authority.
- Objective, scope, risk, and stop conditions.
- Expected signal, observed outcome, and reassessment time.

That way, when networking adjusts a route, the application team does not simultaneously roll back another version unannounced, making each action’s effect impossible to isolate.

## 15. Choosing Mitigation: Rollback Is Not the Only Answer

| Option | When It Is Valuable | Risks to Verify | Post-Action Evidence |
|---|---|---|---|
| **Stop rollout** | New version shows anomalies before full coverage | Updated instances still serve; release includes migration | Impact scope stops growing; old/new cohorts observed |
| **Disable feature flag** | Bug sits inside an isolatable branch | Flag-off does not undo side effects; cache/TTL | Affected cohort SLI recovers once flag is effective |
| **Revert configuration** | Prior revision fits and new behavior clearly correlates | Precedence, propagation delay, defaults, side effects | Effective revision confirmed, symptoms decline |
| **Rollback code** | Prior artifact is compatible and has a safe deploy path | Schema/data/API compatibility, sessions, job versions | User flows and data remain accurate after rollback |
| **Roll-forward/hotfix** | Rollback is incompatible or small fix is safer | Test quality, risk of adding another change, rollout scope | Canary and end-to-end checks succeed |
| **Traffic shift / failover** | One region/cluster fails; standby is qualified | Capacity, replication, split-brain, DNS/TTL | Segmented SLIs, routing, and data integrity |
| **Read-only/degraded mode** | Need to protect data or keep essential journeys running | Customers lose some functions, backlog grows | Safe flows continue, clear limitation notices |
| **Rate limit/load shedding** | Retry storm, overloaded dependency | Blocks valid requests, misprioritizes flows | Critical success rate rises without hiding impact |
| **Pause batch/consumer** | Background task adds load or writes bad data | Backlog growth, deadlines, pending data | Queue monitored, no unintended side effects |

### 15.1. Deciding by Risk Type and Reversibility

Ask before acting:

1. **Will the action actually reduce user impact?**
2. **Could it corrupt data, create duplicate writes, or drop accepted requests?**
3. **Is it reversible, how fast, and are existing side effects reversible?**
4. **If it fails, what are the stop conditions and fallback plan?**
5. **Is there sufficient safety evidence to act, and who has authority?**
6. **Which signals must be observed and for how long?**

Separate **sufficient evidence to act safely** from **sufficient evidence to explain root cause**. For a safely toggleable flag, you can act before finishing root-cause analysis. For a database restore that could erase transactions, “SEV1 urgency” cannot justify skipping recovery-point verification.

### 15.2. Emergency Does Not Mean Abandoning Change Governance

Emergency change mechanisms may shorten procedures, pre-authorize standard rollbacks, or use automated guardrails. Even so, you must preserve owner, scope, risk level, timestamp, evidence, and reversibility. **Prepare permissions and runbooks before incidents** so you do not lose time requesting approval for pre-validated safe actions.

## 16. Data Correctness: Often Overlooked When Linking Incidents to Changes

A change can affect **data writes and reads** beyond what HTTP 5xx reflects:

- **Schema migration:** old version cannot understand new data; code rollback triggers errors or loses information.
- **Retry/idempotency:** client times out while provider already processed; replay can double-charge.
- **Queue/event format:** new producer writes payloads an old consumer cannot parse; DLQs grow after rollback.
- **Cache and state:** new version writes a different cache format; old version misreads it even after app rollback.
- **Replication/failover:** infrastructure change creates lag or split-brain where two nodes both believe they may write.
- **Search/indexing:** application infrastructure returns to normal while search indexes remain incomplete or stale.

### 16.1. Questions Before Rollback/Replay/Restore

- Were any **durable data changes** made since the release began?
- Does new-version data exist that the old application cannot read properly?
- Are there “pending/unknown” transactions requiring reconciliation before retry?
- Does the queue hold in-flight, retrying, or DLQ messages?
- Have the **authoritative data source** and potential loss scope been identified?
- Are reliable backups and tested recovery procedures available?
- Which steps require Data Owner or Security Lead approval?

A rollback that returns pods to Ready while losing orders **is not a safe recovery**.

## 17. End-to-End Scenario: Checkout Outage with Three Concurrent Changes

**Hypothetical scenario, not a real incident:** a checkout service depends on a payment provider, a database, and a queue processor. During peak hours, transaction success rate drops sharply. The system recently deployed new code, enabled a new config, and adjusted connection limits.

### 17.1. Investigation Timeline

| Time (UTC+7) | What Happened | Evidence and Confidence |
|---|---|---|
| **08:50** | Build checkout v2.8 completes, containing retry logic changes | CI/CD artifact ID, PR diff |
| **09:00** | Rollout v2.8 starts on 20% of region A pods | Deployment event; exact request exposure not yet fully known |
| **09:04** | Flag enabled for trial on tenant group T | Flag audit; TTL may delay exposure |
| **09:07** | Support receives first ticket about checkout timeout | Ticket time; impact start may be earlier |
| **09:09** | Database max connection setting adjusted | IaC/config audit; effective value needs verification |
| **09:10** | Checkout SLI drops clearly; queue lag and connection waits rise | Correlated metrics; verify measurement source |
| **09:13** | Alert pages on-call; synthetic checkout confirmed failing in region A | Sufficient basis to triage and declare per criteria |
| **09:16** | IC assigned; technical lead and data owner join | Incident record, roles, and data risks |
| **09:20** | Traces show many timeouts before provider responds | Supports timeout/retry hypothesis, does not rule out DB |
| **09:23** | Technical lead proposes disabling flag after checking side effects | Decision log, segment T |
| **09:27** | Flag-off takes effect; error rate for group T drops, other groups still see errors | Partial mitigation evidence |
| **09:32** | DB effective connection limit confirmed too low for burst | Audit + wait metrics; contributing condition |
| **09:38** | Controlled DB config revert checking capacity and permissions | Stop plan defined, one change at a time |
| **09:45** | Checkout SLIs across regions improve; queue lag begins dropping | Not yet concluding all consequences are resolved |
| **09:57** | New flows stabilize, end-to-end transactions pass | IC considers restored per agreed criteria |
| **10:10** | 64 unknown-state transactions handed off for reconciliation | Business impact has an owner |
| **Post-incident** | Analyze impact of v2.8, flag, and DB config | Multi-factor postmortem and action items |

### 17.2. What Can and Cannot Be Concluded

- **Basis to suspect code change:** retry behavior changed, though errors started clearly in the flag-enabled group; analyze actual versions and attempts per transaction.
- **Basis to suspect flag:** group T was affected and improved on flag-off, though propagation and load shifts must be considered.
- **Basis that DB config contributed:** connection waits peaked as the effective limit dropped; cross-check to separate DB wait errors from provider timeouts.
- **Cannot conclude one person or one change “caused the entire incident.”** Conditions likely combined: retries increased load, the flag opened a new code path, and the DB limit reduced capacity.

### 17.3. Safe Recovery Decisions

The IC asks the technical lead to sequence actions:

1. Confirm impact and unknown-transaction risk; prevent un-idempotent replays.
2. Stop rollout expansion and pause nonessential changes within policy scope.
3. Verify whether flag-off can reduce harm without breaking recorded transaction states.
4. Check actual DB limit and permissions to revert config, watching connections and traffic.
5. If code rollback is needed, verify schema and message format compatibility.
6. Observe SLIs, synthetic checks, traffic sources, and data after each change.
7. Declare restored only after user-journey evidence and an appropriate stability window, handing off pending transactions.

**Do not bundle three reverts into one action unnecessarily**, as you will not know which worked and may trigger new interactions. Still, when impact is severe, some parallel actions may be needed; the IC must record the reason, owner, scope, and consequence review.

### 17.4. What Must the Postmortem Answer?

- Why did new code change retries, and what risks were tested?
- Did the flag target the right cohort, and were segmented SLIs available?
- Why was the DB limit lowered without capacity validation?
- Were alerts delayed by metrics, windows, or missing synthetic checks?
- Which runbooks sped up handling, and which steps made the team wait?
- Do systems share a common gap in config audits, telemetry, or permissions?
- Have pending transactions been reconciled to final states?

Concluding “just because of the deployment” misses the independent conditions that need fixing.

## 18. Additional Scenario: IAM Change Looks Like a Code Bug

Suppose an application reads object storage normally until 02:00. Then a service account loses permissions due to a platform policy update; requests begin returning 403. Code has not changed in 48 hours.

How to triage:

1. Verify 403 occurs on specific journeys and under what user conditions.
2. Check audits for service identity, policies, and secret/token rotations around the effective time.
3. Compare before/after effective permissions, ensuring tokens are not logged.
4. Check whether errors hit one service account or all; compare the new policy against least-privilege principles.
5. Propose a policy fix with proper authority, avoiding restoring overly broad permissions unnecessarily.
6. Confirm the application actually reads objects properly, not just that 403s stop; save timeline and change IDs.
7. Post-incident, add preflight permission checks and canary access tests.

Lesson: when symptoms look like a code bug with **no new release**, inspecting **infrastructure and control-plane configuration** prevents futile application rollbacks.

## 19. Change–Incident Record: Illustrative Data Structure

A simple schema helps connect sources during investigation; this is not a mandatory ITSM or monitoring tool format:

~~~yaml
incident:
  id: INC-2026-083
  service: checkout
  severity: SEV1
  impact:
    started_at: "2026-12-01T09:07:00+07:00"
    source: "support report + checkout SLI"
    confidence: medium
    affected_journey: "customer payment"
    affected_segments: ["region-a", "tenant-group-t"]
  detected_at: "2026-12-01T09:13:00+07:00"
  commander: checkout-ic
  technical_lead: checkout-oncall

related_changes:
  - id: DEP-218
    type: code_deployment
    version: "checkout-v2.8"
    artifact_digest: "sha256:example-digest-not-real"
    target: "region-a/canary"
    applied_at: "2026-12-01T09:00:00+07:00"
    evidence: "deployment event and runtime version labels"
    relationship: hypothesis
  - id: CFG-317
    type: feature_flag
    revision: 42
    target: "tenant-group-t"
    activated_at: "2026-12-01T09:04:00+07:00"
    evidence: "flag audit and exposure telemetry"
    relationship: likely_contributor
  - id: INF-044
    type: infrastructure_configuration
    change: "database connection cap"
    applied_at: "2026-12-01T09:09:00+07:00"
    evidence: "IaC audit and observed DB settings"
    relationship: likely_contributor

decision:
  id: DEC-03
  selected_action: "disable flag for affected cohort"
  owner: checkout-technical-lead
  safety_conditions:
    - "No destructive schema or data change"
    - "Pending payments must not be blindly replayed"
  expected_signals:
    - "Checkout success SLI improves for tenant group T"
    - "New payment states remain correct"
  stop_conditions:
    - "New duplicate-payment evidence"
    - "Impact expands"
  status: performed_and_observed

recovery:
  restored_scope: "new checkout transactions"
  pending_reconciliation: 64
  reconciliation_owner: payment-operations
  postmortem_owner: checkout-service-owner
~~~

Importantly, **relationship** should carry states such as hypothesis, supported, confirmed-by-evidence, or ruled-out by team convention, rather than assuming every listed change is a root cause. Do not treat these illustrative YAML values as real facts.

### 19.1. Change Event Quality Rules

A useful change event should include:

- **Unique ID**, system, and environment.
- **Type:** code/config/infra/data/provider; target/path.
- **Artifact/config/IaC revision** or exact traceability reference.
- **Start/finish/effective time** with timezone, when feasible.
- **Scope/exposure:** region, tenant, instance, rollout percentage.
- **Owner and authorization path** per policy.
- **Links** to PR, pipeline, audit, deployment, or change request.
- **Rollback/mitigation reference** and outcome if executed.

Avoid putting secret values or customer data inside events. When data spans tools, use cross-links instead of copying sensitive payloads.

## 20. Using Read-Only Queries and Diffs in Triage

The examples below illustrate **tracing methodology** only, not literal commands to run against production. Use only with authorization and verified target systems.

### 20.1. Listing Diffs and Releases

~~~text
Information to collect:
- Deployment ID and currently running artifact digest
- Commit(s) included in the artifact and related PRs
- Diffs that may affect timeouts, retries, schemas, APIs, or queues
- Actual runtime configuration per instance/cohort
- Rollout/exposure timeline and completed steps
~~~

With version control, inspect only changes between the **two verified relevant revisions**; do not arbitrarily compare the current main branch against the failing version if they do not match artifact history.

### 20.2. Example Metric Query by Revision

If instrumented with an eligible-transaction counter carrying revision and result labels, you can compare failure rates across cohorts. The query is illustrative and must match real metrics/labels:

~~~promql
sum by (revision) (
  rate(checkout_transactions_total{
    eligible="true", result="failure"
  }[5m])
)
/
sum by (revision) (
  rate(checkout_transactions_total{
    eligible="true"
  }[5m])
)
~~~

Ensure every revision has a **sufficient denominator**, shares the same transaction definition, avoids double-counting retries, and compares truly comparable segments. When denominators are zero, metrics are missing, or one revision serves harder tenants, you cannot infer causation from the ratio.

### 20.3. Comparing Deployment Annotations Against Impact

~~~text
Impact window: 09:05–09:40
Deployment marker A: 08:58, rollout complete 09:04
Flag activation B: 09:10, effective by cohort 09:13
IaC apply C: 09:20, observed state changed 09:27

Interpretation:
- A could plausibly contribute to errors starting at 09:05.
- B could explain cohort shifts after 09:13.
- C cannot by itself be the initial cause of impact at 09:05
  if timestamps are accurate, but could worsen impact from 09:27.
~~~

This is **conditional** temporal reasoning. If clock skew, ingest delay, or effective time is off, adjust the timeline. **Do not automatically exonerate or indict a change based solely on a timestamp stored in a single system.**

## 21. Communicating When a Change-Related Incident Is Suspected

Technical messages and customer messages require different levels of detail, yet both must rest on verified facts.

### 21.1. Sample Internal Update

> **09:22 (UTC+7) — INC-2026-083.** Checkout in region A has been degraded since approximately 09:07; synthetic tests and regional SLIs confirm failures. Three changes occurred near the impact window: a code deployment, a feature flag, and a DB connection setting. None is confirmed as the primary cause yet. The technical lead is verifying exposure scope and flag-off safety conditions; the Data Owner is assessing pending transactions. IC will reassess at 09:30.

Strengths: states **impact, evidence, unconfirmed hypotheses, owners, and next checkpoint**. Never write “the deployment team broke checkout” before conclusions are established.

### 21.2. Sample User Update

> **09:25 (UTC+7) — Investigating.** We confirm some users are experiencing errors completing payments in one region. Our engineering team is executing mitigations and reviewing transactions with unclear status. If your transaction still shows “processing,” please check its status through support channels before resubmitting the same request. We will provide our next update at **09:40 (UTC+7)**.

Retry guidance must be confirmed by business owners to match real product behavior. The update avoids unsubstantiated restoration ETAs and omits sensitive technical details.

### 21.3. Once Stronger Evidence Emerges

You can state “a database connection limit change contributed to checkout slowdowns; we reverted the configuration and verified new transactions operate normally.” If other factors remain unclear, state that investigation into other contributors continues. **Updating assessments as new evidence arrives is good practice**, not a reason to cling to an old narrative for consistency.

## 22. Verifying Recovery After Reverting a Change

Disabling a flag, rolling back code, or reverting IaC are only **technical actions**; restored is a **conclusion based on user and data state**.

| What to Verify | Evidence | Why It Matters |
|---|---|---|
| **Change effective in target scope** | Runtime revision, config version, new endpoint/routing | Green pipeline does not guarantee instances run the intended version |
| **User journeys work** | Synthetic checks, safe test transactions, actual business outcomes | HTTP 200 can still return wrong business results |
| **Segmented SLIs recover** | Good/bad counts, traffic volume by region/tenant/version | Global numbers can hide still-failing segments |
| **No new action-induced errors** | Duplicate transactions, DLQ, retries, queue lag, errors by dependency | Remediation can cause secondary consequences |
| **Data consistent and backlog owned** | Pending transaction count, reconciliation log, recovery point | Do not leave funds, orders, or unclear states abandoned |
| **Sustained stability** | Observation window matching TTL, batches, caches, retries | Effects can surface with delay |
| **Complete handoff/info** | Incident record, restored timestamp, remaining limitations | Other shifts/teams do not misread status |

A **rolling SLO that has not yet returned to target** does not by itself prove the incident is ongoing, because historical window data still includes outage minutes. Conversely, an overall healthy SLO does not mean a specific current segment has recovered.

If only one flow has recovered, record the specific **restored scope**; do not say “the entire service is normal.” Pending transactions must be handed off and can continue being tracked outside the new-flow recovery phase.

## 23. Blameless Postmortems for Change-Related Incidents

A strong postmortem answers:

1. **Impact:** users, functions, scope, duration, and data consequences.
2. **Timeline:** authored/approved/applied/effective times for code, config, infra; impact/detection/mitigation/restoration.
3. **Mechanism:** how specific changes interacted with data, load, dependencies, and guardrails.
4. **Uncertainties:** missing measurements, refuted hypotheses, or open questions.
5. **What worked:** canary, rollout pause, rollback, observability, on-call/escalation, communications.
6. **Contributing conditions:** unrepresentative tests, flag targeting, config precedence, drift, missing audits, permissions, reserve capacity.
7. **Actions:** concrete changes with owners, deadlines, and verification tests.
8. **Follow-up:** data/backlog/tickets and user communication ownership.

### 23.1. “Change Caused Incident” Is Not Grounds to Blame Individuals

A change can be reviewed, approved, and executed per process yet still produce unwanted effects in a complex context. Higher-value questions include:

- Why did tests not simulate load, caching, or mixed-version states?
- Why did canaries/guardrails fail to catch user-facing impact?
- Why were risky configuration permissions not paired with validation or scope confirmation?
- Why could timelines across config, IaC, and CI/CD not be correlated?
- Why had rollback not been drilled with schemas/queues?
- Why did support detect the issue before alerts did?

A **blameless** investigation does not erase accountability for logging actions or completing action items; it avoids turning the deployer’s name into the “final cause” that stops the organization from fixing defenses.

### 23.2. Example Action Items

| Gap | Action | Role-Based Owner | Completion Evidence |
|---|---|---|---|
| Unknown which config is running | Emit non-sensitive effective config revision in telemetry | Platform owner | Revision traceable by service and region in drill |
| Canary missed per-tenant errors | Add segmented checkout SLI and auto-stop condition | Checkout/SRE | Simulated bad rollout blocked before expansion |
| Code rollback lacked schema check | Add backward compatibility check | Release/Data owner | Pipeline catches incompatible migration patterns |
| IaC drift undetected | Audit and drift detection notifying owners | Infrastructure owner | Drill detects out-of-pipeline change |
| Concurrent changes hard to trace | Unified deployment/config/IaC timeline annotations | Observability/Incident process | Incident drill builds timeline within target criteria |
| Replay of unknown-state transactions | Standardize idempotency, reconciliation, and runbook | Payment operations | Tests produce zero duplicate payments on timeout |
| Alerts missed client-side signals | Client/synthetic success SLI alongside gateway metrics | Service owner | Pre-backend failure scenario triggers correct triage flow |

An action item is complete only when **a test demonstrates reduced risk or improved recovery capability**, not merely when a ticket is closed.

## 24. Runbook: Correlating Changes with Incidents in Practice

~~~text
RUNBOOK: Change-related incident triage and mitigation

GOAL:
  Identify plausibly related changes; reduce impact safely;
  preserve evidence and verify user recovery.

1. CONFIRM IMPACT
   - Service/journey, user groups, timestamps, SLI/traffic.
   - Alerts, synthetic checks, support, data correctness.
   - Check metric freshness, missing data, clock skew.

2. DECLARE / ASSIGN ROLES
   - Assess SEV by impact and risk; do not wait for root cause.
   - Assign IC, technical lead, scribe, comms, SME/data owner.
   - Establish one shared incident status and change timeline.

3. COLLECT CHANGE EVENTS
   - Code: artifact/version, deploy start/end, rollout/exposure.
   - Config: key/revision/target, control-plane vs runtime effective time.
   - Infra: IaC plan/apply, cloud audit, observed resource state.
   - Provider/secret/DNS/scheduler: delayed changes and shared dependencies.

4. FORM HYPOTHESES
   - Check time alignment, scope, mechanism, cohort.
   - Record facts, hypotheses, unknowns, and linked sources.
   - Do not automatically conclude the nearest change is the cause.

5. SELECT MITIGATION
   - Stop rollout/flag-off/revert config/rollback/roll-forward/
     degrade/shift traffic based on risk and authority.
   - Verify schema, queue, idempotency, write source, and dependencies.
   - Record owner, scope, expected signal, stop/rollback condition.

6. EXECUTE WITH CONTROL
   - Avoid uncoordinated overlapping changes.
   - Record timestamp, change ID, operator, before/after state.
   - If outcome diverges from expectation, stop, revert, or escalate.

7. VERIFY RESTORED
   - Accurate runtime revisions, real traffic, regional/tenant SLIs.
   - End-to-end business correctness, data integrity, and backlog.
   - Observe long enough for caches/TTLs/jobs/queues.
   - IC declares restored by scope; hand off backlog to owners.

8. LEARN
   - Blameless postmortem: mechanism and contributing conditions.
   - Update release guardrails, config audits, IaC drift, runbooks.
   - Re-drill and verify action items.
~~~

Runbooks do not replace operational authority or emergency change policies. Actions with data side effects require dedicated safety procedures. Keep links to data sources and contacts accessible even if a primary region or management tool is degraded.

## 25. Drilling Change Investigation and Response

### 25.1. Multi-Fact Tabletop Scenario

**Turn 1:** Region A checkout success SLI drops, with a deployment 15 minutes prior. Learners separate impact from hypotheses.

**Turn 2:** A flag is enabled only for tenant T; errors are worst for tenant T. Learners request exposure telemetry and check TTL.

**Turn 3:** IaC is found to have lowered the DB limit, but the apply event arrived after errors began. Learners look for observed effective time and evaluate whether the change worsened errors rather than blaming it as the initial cause.

**Turn 4:** Code rollback risks schema incompatibility. Learners propose a lower-risk mitigation and engage the Data Owner.

**Turn 5:** Flag-off reduces errors, yet traffic in region A also drops sharply. Learners inspect client/ingress paths instead of prematurely declaring restored.

**Turn 6:** New flows are restored, pending transactions remain. Learners prepare handoff, customer update, and action items.

### 25.2. Evaluation Criteria

| Skill | Passing Indicator |
|---|---|
| **Scope identification** | Accurately records journeys, regions/tenants, impact level, and confidence |
| **Change tracing** | Finds code/config/infra events; distinguishes applied/effective/exposed |
| **Hypothesis formation** | Does not conclude from time alone; checks mechanism and control cohorts |
| **Risk management** | Does not blindly roll back schema, replay transactions, or open dual-region writes |
| **Coordination** | Has IC, owners, change log, and stop conditions |
| **Verification** | Checks SLIs, traffic, end-to-end, data, queues, and TTL |
| **Communication** | States impact, actions, unknowns, and next update time |
| **Learning** | Produces measurable action items and verification drills |

## 26. Self-Assessment Exercises with Solution Guides

### Exercise A — Distinguishing Deploy and Activation

CI/CD reports a successful release at 08:00, but a flag activates at 09:15. Errors begin only in the flag-enabled group at 09:18.

**Question:** Which milestone should be prioritized for review, and what else must be verified?

**Guidance:** Prioritize checking flag activation/exposure and the code path already inside the artifact, not just deployment time. Inspect flag targeting, cache TTL, actual revision, and compare flag-on vs. flag-off cohorts. Do not conclude the flag alone caused it without mechanism and evidence.

### Exercise B — Infrastructure Change Arrives After Errors

Impact starts at 10:02; an IaC plan is created at 10:04 and apply takes effect at 10:08. An engineer concludes IaC caused the entire incident.

**Question:** What is flawed in this reasoning?

**Guidance:** If clocks and milestones are accurate, an IaC change effective at 10:08 cannot by itself explain impact starting at 10:02; it could still have worsened the outage or been a remediation attempt. Check earlier changes, delayed data, and other causes.

### Exercise C — Green Pipeline Timing

The release pipeline finishes at 11:00, yet 25% of Pods still run the old image. Errors occur only on the new image.

**Question:** What data is needed to conclude?

**Guidance:** Artifact digest and runtime version of each Pod, actual traffic by version, customer groups/paths, and segmented SLI metrics. “Deployment completed” does not represent the entire runtime.

### Exercise D — Config Reverted but Errors Persist

Timeout config is reverted at 12:05; by 12:08 some instances still run the new revision due to a 10-minute TTL.

**Question:** Should you conclude the revert failed?

**Guidance:** Not yet. Verify effective revision and runtime propagation, metrics for cohorts that have vs. have not received the revert, cache/TTL, and behavior after sufficient time elapses. Do not blindly toggle settings repeatedly before understanding the mechanism.

### Exercise E — Code Rollback After Schema Change

The new version writes an enum value the old version does not understand. The team wants a full rollback to cut errors quickly.

**Question:** What are the risks and alternatives?

**Guidance:** The old version may misread or fail to read new data. Check compatibility; consider flag-off, read-only/degraded mode, controlled patch/roll-forward, or a safe data migration plan with the Data Owner.

### Exercise F — Good SLI Due to Traffic Loss

After a traffic shift, application metrics show 100% success, yet backend traffic dropped 95%; users still report inability to connect.

**Question:** Why can you not declare restored yet?

**Guidance:** The request denominator may have dropped due to failures upstream of the backend. Check synthetic probes, DNS/ingress, client SLIs, traffic distribution, end-to-end flows, and user metrics. Never treat “100% of the few remaining requests” as proof the service is healthy.

### Exercise G — Two Interacting Changes

Team A raises retry limits from 2 to 5. Team B lowers the database connection cap. Both changes passed independent tests; during peak hours queues grow and timeouts spread.

**Question:** How should the postmortem analyze this?

**Guidance:** Examine the retry–capacity interaction, load conditions, integration testing, rollout, monitoring, permissions, and drift detection, without blaming the person who made the last change. Build combined testing guardrails and journey-based alerts.

### Exercise H — 403 Scenario Without a Release

A storage-reading service gets 403 errors starting at 03:00; no code deployed that day, though a service account policy recently changed.

**Question:** What should be checked and what actions avoided?

**Guidance:** Check cloud audits, effective IAM roles/policies and service identity, dependency errors, and token refresh timing. Avoid baseless application rollbacks or overly broad permissions; fix the policy with proper authority and verify reads succeed.

### Exercise I — Timeouts and Replays

Clients experience timeouts after a new configuration. 500 transactions have unknown provider status. Someone suggests replaying all of them for fast recovery.

**Question:** What is the safe decision?

**Guidance:** Do not replay blindly. Check authoritative status, transaction IDs, idempotency, already-succeeded cases, duplicate side-effect risks, and Data Owner/Payment Operations authority. You can restore new flows in parallel with reconciling older transactions.

### Exercise J — Announcing an Unverified Cause

Early in an incident, the communications lead wants to state: “The code deployment team caused a system outage.”

**Question:** How should the message be revised?

**Guidance:** State verified impact, mitigation actions, uncertainties, and next update time. You may say “we are investigating recent changes” without assigning causation or blame when evidence is lacking.

## 27. End-of-Lesson Checklist: Correlate the Right Change, Handle the Right Incident

Before drawing conclusions or declaring restored, verify:

- [ ] **Impact:** Journey, users, segments, timestamps, data, and SEV level described?
- [ ] **Measurement sources:** SLIs, traffic, synthetic/client telemetry sufficiently sampled, fresh, and trustworthy?
- [ ] **Time:** Distinguished authored, approved, built, deployed, effective, exposed, and impact start?
- [ ] **Code:** Captured artifact digest, running version, diff, canary, and migration version?
- [ ] **Config:** Captured revision, effective value, targeting, cache/TTL, precedence, and audit?
- [ ] **Infra:** Checked IaC plan/apply, cloud audit, observed state, drift, DNS/IAM, and capacity?
- [ ] **External:** Checked shared dependencies, providers, secrets/certs, and scheduled changes?
- [ ] **Causality:** Distinguished correlation from mechanism; checked cohorts and alternative hypotheses?
- [ ] **Incident Command:** Assigned IC, technical lead, scribe, change owner, and data/security SME as needed?
- [ ] **Change control:** Every active action has an owner, reason, scope, and shared status source?
- [ ] **Safety:** Reviewed schema, idempotency, pending data, split-brain, blast radius, and reversibility?
- [ ] **Mitigation:** Stop rollout, flag-off, config revert, rollback, roll-forward, or degrade chosen by risk?
- [ ] **Evidence:** Defined expected signals, stop conditions, and before/after comparisons?
- [ ] **Restore:** Runtime state accurate, end-to-end journeys, segmented SLIs, data, and backlog meet criteria?
- [ ] **Communication:** Updates separate facts/hypotheses, give safety guidance, and state update intervals?
- [ ] **Follow-up:** Outstanding transactions/tickets have owners and completion criteria?
- [ ] **Learning:** Blameless postmortem links code/config/infra factors and creates testable action items?
- [ ] **Practice:** Runbooks, guardrails, and drills updated and re-verified?

Keep four practical questions in mind:

> **What actually changed in runtime, and since when were users exposed to it?**  
> **What mechanism explains the impact, and what evidence supports or refutes that hypothesis?**  
> **Which mitigation is fast enough without trading away data correctness and safety?**  
> **After acting, what proves user journeys recovered and remaining consequences are managed?**

Correlating incidents with code deployments, configuration, and infrastructure changes is **an evidence-driven investigation and decision process**, not a hunt for whoever “deployed last.” When teams understand the difference between built code, effective configuration, converged infrastructure, and user journeys actually exposed to a change, Incident Command can coordinate mitigations faster, verify recovery more safely, and turn every incident into lasting improvements for DevOps systems.

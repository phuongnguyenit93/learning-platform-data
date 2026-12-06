# Checking Recent Changes and Ongoing Incidents

When a service begins slowing down, failing, or returning wrong results, one of the on-call team's first questions is: **what changed in the system recently, and are there any other ongoing incidents that might be related?** A newly completed deployment might expose a bug; a feature flag enabled for only one tenant group might create a narrow blast radius; an expiring certificate might break a dependency connection; an identity provider incident might cause multiple services to report errors together; or another ongoing incident might have altered routing, capacity, or traffic.

Checking changes and active incidents helps the team form grounded hypotheses, locate the right owners, uncover dependency relationships, and avoid investigating each signal in isolation. However, **a change occurring before an incident is not automatically its cause**, and two incidents with identical symptoms are not necessarily the same incident. The goal of triage is to gather evidence, define scope, and coordinate safely; proving root cause requires deeper investigation.

The lesson **Checking Recent Changes and Ongoing Incidents** belongs to the **Intake and Triage** chapter of module `DEVOPS_INCIDENT_MANAGEMENT`. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. This lesson focuses on building change/incident context during intake/triage to support impact assessment and choosing the next response steps.

## Learning Objectives

After completing this lesson, learners can:

1. Identify recent changes by service, dependency, region, tenant, client, and relevant time range.
2. Distinguish when a change was proposed, approved, deployed, effective, and when impact began.
3. Find open incidents, related incidents, maintenance, degradations, and response activities that may affect the same system.
4. Use timelines, scope, dependency graphs, cohorts, and evidence to rank relevant hypotheses.
5. Distinguish temporal correlation, technical association, and verified causation.
6. Identify change/incident owners, actual runtime states, and how to coordinate with the Incident Commander.
7. Assess safety before proposing rollback, disabling a flag, failover, or recovery operations.
8. Record check findings, unknowns, next actions, and evidence in the incident record.

## 1. Why Check Recent Changes and Ongoing Incidents?

A service is a living system: code, configuration, data, infrastructure, networks, identity, certificates, dependencies, traffic, and operational actions are continually changing. When impact appears, recent changes are an important evidence source because they can:

- Alter code paths, queries, retries, timeouts, concurrency, or caching.
- Alter traffic routing, load balancing, DNS, firewalls, or network policies.
- Toggle feature flags, alter cohorts, quotas, or entitlements.
- Alter schemas, migrations, indexes, permissions, or data contracts.
- Rotate or alter secrets, keys, certificates, identity providers, or token policies.
- Alter autoscaling, resource limits, node pools, storage, or database configuration.
- Change dependency versions, endpoints, provider regions, or API contracts.
- Execute failovers, maintenance, data replays, queue drains, or mitigations in another incident.
- Modify alerts, dashboards, sampling, or log pipelines so impact surfaces differently than before.

Ignoring change history can cause the team to investigate the wrong layer, miss an incident propagating across a dependency, or repeat actions already coordinated by another IC. Conversely, blaming only the most recent change can trigger a hazardous rollback or mask the true cause.

### 1.1. Three Triage Questions

1. **What changed?** Which code/config/data/infra/traffic/operational changes occurred in the relevant window?
2. **What is already happening?** Are there open incidents, degradations, maintenance, failovers, mitigations, or vendor events?
3. **What is the evidence of connection?** Does that change/incident overlap in scope, time window, dependency, cohort, or failure mode with the current impact?

These three questions must be answered separately. A change may look suspicious yet be unrelated; another incident may exert direct impact even with no new changes on the alerting service.

## 2. Distinguishing Change Milestones

A change carries multiple timestamps; checking only merge time or deployment notification time is insufficient.

| Milestone | Meaning | Example |
|---|---|---|
| Proposed | Change is proposed | PR or change request created |
| Approved | Authorized party approves | CAB/owner approval |
| Merged/built | Code merged or artifact built | Build image v2.4.1 |
| Deployment started | System begins rollout | Canary begins receiving traffic |
| Deployment completed | Controller reports rollout complete | All targets updated |
| Serving effective | Live traffic begins hitting new revision/config | Route/flag cohort shifted |
| Observed impact | User/business outcome begins degrading | Completion drops in the new cohort |
| Rollback requested | Reversion requested | IC/owner approves |
| Rollback effective | Live behavior returns to prior state | Traffic no longer hits faulty revision |

**Deployment completed does not mean a change is effective for all users.** Rollouts may proceed by canary, tenant allowlist, region, app version, or feature flag. Similarly, an accepted rollback command does not prove every session, queue consumer, or cached config has reverted to the old state.

### 2.1. Record Timestamps with Timezones

Use ISO 8601 with timezone, e.g., `2026-12-01T09:12:00Z` or `2026-12-01T16:12:00+07:00`. Use UTC to correlate multi-region sources; keep local offsets if helpful for operational schedules. Never use phrases like "this morning," "just deployed," or "around 9 o'clock" as the sole timestamp.

### 2.2. Event Time vs. Ingestion Time

Change audits, deployment controllers, runtime telemetry, and log collectors may record differing timestamps. Explicitly note:

- When the change occurred at the source system.
- When the event was recorded.
- When data was ingested into the observability system.
- Known clock skew or propagation lag.

If a deployment audit arrives late, do not conclude the change occurred after impact just because the record appeared later. Check source timestamps and sequence/audit IDs.

## 3. Defining the Change Window to Inspect

No single lookback window fits every service. A change can cause impact immediately, after cache expiry, when a batch runs, on certificate rotation, on token refresh, or when traffic hits a threshold.

Choose the window based on:

- Impact onset interval and uncertainty.
- Change type and effective time.
- Traffic, batch, cron, and business cutoff cycles.
- TTLs for caches, tokens, DNS, secrets, and certificates.
- Queue retention, retry/backoff, and delayed callbacks.
- Rollout/rollback duration and session draining time.
- Lag between an upstream incident and downstream symptoms.

### 3.1. Examples of Different Windows

| Change Type | Window to Inspect | Why |
|---|---|---|
| Code deploy | From before rollout until after traffic shifts | Canaries, warm-up, existing sessions, regional rollouts |
| Feature flag | When flag changed and cohorts hit the code path | Flags may enable per tenant or percentage |
| Config/secret | When config published and when processes reloaded | Caches, restarts, propagation delay |
| Certificate/key | Rotation time and subsequent handshakes/renewals | Clients may keep existing connections |
| DNS/network | Record/policy update and TTL/connection refresh | Resolvers and connection pools refresh unevenly |
| Database migration | Expand/contract, index builds, backfills, consumer rollouts | Impact can surface after migration finishes |
| Batch/scheduler | Prior and subsequent runs around the change | Impact appears only on execution cycles |
| Capacity/autoscaling | Before/after scaling, node replacement, or quota change | Impact depends on load |
| Vendor/dependency | Provider event window and callback delay | Downstream may see errors later |

### 3.2. Use a Reasoned Search Window

For example, if impact onset is estimated at 09:02–09:05 UTC:

- Check direct changes from 08:30 to 09:30 to cover pre-impact and post-rollout.
- Extend further back if cache TTLs, batches, or token lifetimes introduce lag.
- Check incidents already open before 09:02 since they may have altered dependencies or routing.
- Do not pull every change across weeks without a hypothesis or clear link; document the rationale when widening the window.

**An inspection window is a search boundary for evidence, not proof that a change inside it caused the incident.**

## 4. Types of Changes to Check

### 4.1. Application and Dependency Code

Inspect:

- Release/version, commit, image digest, and artifact.
- Canary/rolling/blue-green rollout, percentages, and targets.
- Changes to queries, connection pools, thread pools, retries, timeouts, circuit breakers.
- Cache keys, invalidation, serialization, and schema contracts.
- SDK/client updates and API compatibility.
- Dependency libraries, runtimes, base images, and feature implementations.

Record: change ID, service, before/after revisions, environment, region, cohort, start/effective time, rollout state, owner, and evidence links.

### 4.2. Configuration, Feature Flags, and Policies

Configs that change without a code deploy:

- Timeouts, retry budgets, rate limits, quotas, concurrency.
- Feature flags, allowlists, experiment allocations, and kill switches.
- Routing weights, region preferences, tenant mappings.
- Access policies, RBAC, authentication, and authorization.
- Autoscaling thresholds, resource requests/limits.
- Cache TTLs, DNS, proxy, and connection settings.

Do not inspect only the current value. Check **before/after history, actor, publish time, propagation, and target cohorts**. A flag currently OFF might have been ON for 7 minutes earlier; current state does not tell the whole story.

### 4.3. Database, Data, and Migrations

Inspect:

- Schema migrations, expand/contract steps, and compatibility.
- Index creation/drops, query plans, statistics, and vacuum/maintenance.
- Backfills, replays, data repairs, retention, and partition changes.
- Replication, failovers, writer ownership, and consistency settings.
- Permissions, roles, encryption keys, and connection secrets.
- CDC, event contracts, and consumer offsets.

Impact may appear as latency, stale data, duplicates, missing records, lock contention, or backlog. An API returning 200 does not rule out a data correctness issue.

### 4.4. Infrastructure, Network, and Capacity

Inspect:

- Cluster/node/pool replacements, kernel/runtime patches.
- Autoscalers, quotas, resource limits, disk/storage classes.
- Load balancers, ingress, service mesh, DNS, firewalls, and routes.
- NAT, connection tracking, TLS policies, and proxies.
- Region failovers, traffic shifts, maintenance, and availability zones.
- Certificates, secrets, KMS keys, and identity trust chains.

A change in shared infrastructure can affect multiple services simultaneously; check other services sharing the same dependency, node, or region.

### 4.5. External Providers and Vendors

Inspect:

- Provider status/incidents and maintenance notices.
- API versions, quotas, rate limits, and contract changes.
- Certificate rotations, IP allowlists, and endpoint changes.
- Callback/webhook deliveries, retries, and signing keys.
- Regional routing, failovers, and service degradations.

Record vendor updates as **external evidence**; if the vendor has not confirmed a cause, do not document it as internal fact.

### 4.6. Observability and Alerting Changes

A new alert or modified metric can shift detection time without changing actual impact. Inspect:

- Thresholds/windows/evaluation intervals.
- Labels, aggregations, sampling, and cardinality.
- Dashboard filters, query revisions, and data retention.
- Log/trace pipelines, collectors, exporters, and clock sync.
- Alert routing, notification silences, and on-call schedules.

Do not mistake "the alert was just fixed and started firing" for "the incident just started."

## 5. Checking Ongoing Incidents

Another open incident can be crucial context, even if a link is not yet clear. Search by:

- Service, dependency, region, cluster, tenant, and user journey.
- Matching error signatures, alert families, trace patterns, or business SLIs.
- Start/end times and current state.
- Mitigations already applied: routing, flags, rate limits, failovers, paused workers.
- Shared resources: databases, queues, networks, identity, DNS, providers.
- Change/incident links and current owner/IC.

### 5.1. Distinguishing Statuses

| Status | Meaning in Triage |
|---|---|
| **Active/declared** | Incident is actively coordinated; contact the IC and follow the command structure |
| **Investigating** | Incident record exists while impact/mitigation are still being verified |
| **Mitigating** | Actions are underway; need to know scope and side effects |
| **Monitoring** | Impact may have subsided, yet recovery gates/watches remain incomplete |
| **Resolved/closed** | Incident ended per policy; follow-up or residual risk may still exist |
| **Maintenance/change window** | Planned activity; does not automatically exclude out-of-bounds incidents |
| **Vendor incident** | External outage; verify actual scope and dependencies |

An incident in Monitoring status can still be affecting downstream systems. An approved change window does not mean every impact during that window is expected or acceptable.

### 5.2. Search Existing Records Before Creating Another

Before opening a new incident, check:

1. Is there already an open record for the same service/journey/region?
2. Is there a parent incident or dependency incident already coordinating?
3. Is there a vendor or platform-wide incident?
4. Is there a recently resolved incident with active residual monitoring?
5. Did another group open a new incident that has not been linked yet?

If a record exists for the same episode, coordinate through the IC/canonical record per policy. If it is an independent episode or service impact, open a separate record and link meaningful relationships. **Do not merge incidents merely for sharing symptoms**, and do not open duplicate records without a canonical owner.

## 6. Evaluating the Relationship Between Changes and Impact

Temporal correlation is a starting point, not a causal conclusion. Use multiple evidence types:

### 6.1. Relationship Levels

- **Temporal association:** change occurred near onset; no mechanism evidence yet.
- **Scope overlap:** the cohort/region/revision receiving the change is also where impact appears.
- **Mechanistic plausibility:** a credible technical path connects the change to the symptom.
- **Supporting evidence:** traces, logs, metrics, audits, or reproduction back the link.
- **Counter-evidence:** cohorts without the change are still impacted, or cohorts with the change are unaffected.
- **Causal confidence:** confidence level after testing competing hypotheses; formal root cause may require deeper investigation.

### 6.2. Hypothesis Table

| Hypothesis | Supporting Evidence | Counter-Evidence / Gaps | Next Check |
|---|---|---|---|
| Checkout v2 causes timeouts | Onset after rollout; errors concentrated in v2 | No trace confirming the exact error path yet | Compare v1/v2 on same cohort; inspect traces |
| Inventory incident causes slowness | Inventory latency rose concurrently; multiple callers failing | Unknown whether timed-out requests traversed Inventory | Check correlation IDs and dependency spans |
| Payment provider incident causes pending | Callback delays and provider status event | Checkout errors preceded the provider notice | Cross-check provider event time and ledger |
| Alert rule change delayed detection | New evaluation window is longer | Business SLI also started degrading | Compare alert history with business impact |

### 6.3. Do Not Count Signals Like Votes

Five dashboards pulling from the same metric are not five independent sources. One Support case may be copied into multiple tickets. Evaluate **independence and evidence quality**, not raw link count.

### 6.4. Questions to Test Causation

- Would impact still have appeared if the change had not occurred?
- Are cohorts without the change also affected?
- What distinguishes cohorts with the change that show no symptoms?
- Is there a concrete failure path linking the change to impact?
- Does rollback/canary comparison change the symptom under equivalent conditions?
- Does another incident/dependency explain the facts better?
- Could the change merely have exposed a pre-existing bug?

During triage, you do not need to answer all of these. Record hypotheses, confidence, and next checks.

## 7. Change Scope and Cohorts: Who Received the Change?

A change does not necessarily apply to all of production. Identify:

- Region/zone/cluster/node.
- Service revision/image digest.
- Percentage/canary group.
- Tenant/account allowlist.
- Client/app/SDK version.
- Feature flag and experiment cohort.
- Database shard/partition.
- Queue consumer group.
- DNS resolver/route/connection pool.

### 7.1. Change × Cohort × Impact Matrix

| Cohort | Change State | Impact Evidence | Initial Conclusion |
|---|---|---|---|
| Region A / web v5.8 / Checkout v2 | 20% traffic canary | Completion dropped, timeouts increased | Confirmed affected |
| Region A / mobile v5.4 / Checkout v1 | Not yet on new revision | SLI stable in measured window | Checked unaffected within measured scope |
| Region B / web v5.8 | Change not rolled out | Insufficient traffic | Unknown/limited sample |
| Tenant X / flag ON | New feature path active | Support reports and error signature | Likely/confirmed per evidence |
| Tenant Y / flag OFF | Old code path | No symptom in checked sources | Checked unaffected, with limitations |

### 7.2. Do Not Treat Rollout Percentage as Impact Percentage

A 10% canary does not mean exactly 10% of users are affected. Traffic can skew by tenant, region, client, or peak hour; one request can retry repeatedly; one large tenant can dominate canary traffic. Measure the actual served cohort and business outcomes.

### 7.3. Config Propagation and Stale State

A config update may roll out gradually:

- Control plane records the new value.
- Some instances reload immediately.
- Other instances retain old caches.
- Long-lived sessions/connections keep using old state.
- Workers read config only at startup.

Record **desired state** and **observed effective state** separately. A green control-plane dashboard does not prove every runtime picked up the configuration.

## 8. How One Active Incident Can Reshape Another's Scope

For instance, a shared database incident leads the platform team to reduce connection quotas to protect the database. That action may stabilize the database while slowing Checkout and Reporting. The new incident may be:

- A direct consequence of the dependency incident.
- A service-level incident needing its own IC/SEV/impact tracking.
- Part of a parent incident if policy and command structure dictate.

Do not decide record relationships by name alone. Determine:

1. Which incident is coordinating the shared resource/change?
2. Which mitigation was applied, by whom, where, and when did it take effect?
3. Which services are currently impacted and have distinct user/business outcomes?
4. Is an IC/liaison needed to coordinate across teams?
5. Is there a parent record with a clear overarching objective?

### 8.1. Relationship Example

```mermaid
flowchart TD
    DB["INC-210: Shared DB degradation"] -->|mitigation changes quota| C["Checkout latency"]
    DB -->|mitigation changes quota| R["Reporting backlog"]
    C --> CI["INC-214: Checkout user impact"]
    R --> RI["INC-215: Reporting freshness impact"]
    V["INC-209: Vendor network event"] -->|dependency evidence| DB
    C -->|same-pattern only until verified| F["Change CHG-882: Checkout v2"]
```

This diagram illustrates one shared database incident and two service-level impacts. Organizations may use parent/child or peer links depending on their model; what must be preserved are IC, impact, recovery criteria, and owner for each service.

## 9. Checking Maintenance, Scheduled Jobs, and Operational Activities

Deployments are not the only source of change. Look for:

- Maintenance windows, patching, restarts, certificate rotations.
- Backups/restores, failovers, replication resyncs.
- Queue drains/replays, batch backfills, data repairs.
- Capacity reservations, quota changes, node replacements.
- DNS cutovers, firewall updates, route changes.
- Vendor maintenance or API migrations.
- Manual operations, emergency commands, and feature disables.

### 9.1. Planned Work Does Not Exclude an Incident

Approved maintenance may have expected impact and guardrails. However, if:

- Scope exceeds the plan.
- Duration runs longer than planned.
- Cohorts outside the change are impacted.
- Data correctness or security is affected.
- Rollback/exit criteria fail.

then evaluate it as an incident per policy. Never write "expected maintenance" to dismiss out-of-scope user impact signals.

### 9.2. A Change Freeze Does Not Mean Zero Changes

During a change freeze, you can still have:

- Emergency changes.
- Auto-scaling, self-healing, and certificate rotations.
- Vendor-side changes.
- Feature flags controlled by another system.
- Scheduled jobs, data retention, or token expiries.
- Out-of-process manual modifications.

Inspect actual runtime state and audits; do not rely solely on the release calendar.

## 10. Assessing Safety Before Rolling Back or Reverting a Change

When a change looks related, rollback may be reasonable, yet it is not always safe.

### 10.1. Pre-Rollback Questions

1. Is an IC/owner coordinating the incident and have they approved the action?
2. Is the change reversible? Are there migration/schema/data side effects?
3. Is the old revision compatible with current schemas/configs/data?
4. Could rollback lose data, create duplicate writes, cause split-brain, or break consistency?
5. Are sessions/workers/queues actively using the new protocol?
6. Could we canary, disable a feature flag, or reroute traffic with a smaller blast radius?
7. What are the guardrails, stop conditions, verification, and rollback-of-rollback?
8. Who executes, who observes, and who verifies effective state?

### 10.2. Distinguishing Rollback, Roll-Forward, and Containment

| Measure | Description | Key Cautions |
|---|---|---|
| Rollback | Return to prior revision/config | Compatibility, schemas, data writes, stateful clients |
| Roll-forward | Fix and deploy a new version | Lead time, canarying, blast radius, and testing |
| Disable feature flag | Turn off new code path for cohort | Flag propagation, fallbacks, and already-written data |
| Traffic shift | Move requests to another region/cluster | Capacity, replication lag, data locality |
| Rate limit/load shed | Reduce load or reject part of traffic | User impact, priority classes, and retry storms |
| Pause worker | Halt processing to protect dependency/data | Queue age, TTL, DLQ, and backlog |
| Credential/certificate rotation | Replace key/cert | Trust chain, client propagation, connection reuse |

### 10.3. Do Not Roll Back Just Because a Change Is the Latest

If the fault stems from a provider outage or pre-existing data corruption, rollback may not solve it and may introduce fresh risks. Rely on evidence and IC decisions. If urgent protective action is needed, pick a measure with a controlled blast radius, and document the hypothesis and verification.

## 11. Workflow for Checking Changes and Active Incidents

```mermaid
flowchart TD
    A["New signal / intake"] --> B["Record impact onset, journey, and preliminary scope"]
    B --> C["Define reasonable change window"]
    C --> D["Look up changes/audits by service, dependency, cohort"]
    D --> E["Look up active, monitoring, and vendor incidents"]
    E --> F["Match timelines, scope, dependencies, and failure modes"]
    F --> G["Record supporting evidence, counter-evidence, and unknowns"]
    G --> H{"Strong enough link for joint coordination?"}
    H -->|Yes| I["Contact current IC/owner; align command and record links"]
    H -->|Unclear| J["Keep separate hypothesis; assign owner to verify"]
    H -->|No| K["Continue independent incident triage"]
    I --> L["Assess safe mitigations per authority"]
    J --> L
    K --> L
    L --> M["Record decision, owner, guardrails, and verification"]
    M --> N["Update impact/change snapshot and next update"]
```

### Step 1 — Lock In Impact Before Hunting Changes

Record journey, onset interval, scope, user/business consequences, and confidence. If user impact is unconfirmed, note clearly that a technical signal is under evaluation.

### Step 2 — Set the Window and Change Types

Choose the search range based on onset, rollout, TTLs, batches, and dependency lag. Check code, config, data, infra, security, vendor, and observability changes.

### Step 3 — Check Active Incidents

Search incidents by service/dependency/region/tenant/failure signature; read status, IC, mitigations, and scope. Respect the command structure of open incidents.

### Step 4 — Cross-Match Evidence

Evaluate time overlap, cohort overlap, mechanism, traces, metrics, audits, and counter-evidence. Never turn temporal association into a causal statement.

### Step 5 — Contact Owners and the IC

If potentially related, bring concrete evidence and questions to the IC/owner. Do not alter routing, flags, or deployments independently when an incident already has an IC/authority.

### Step 6 — Choose Safe Actions

Execute rollback/roll-forward/flag/traffic shift/pause only with proper decision authority and clear guardrails. If the link is weak, keep investigating alternative hypotheses.

### Step 7 — Document and Update

Save change IDs, incident IDs, evidence links, confidence, owners, decisions, next update, and unknowns.

## 12. Roles and Coordination in Incident Command

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Coordinates incident, sets priority/SEV, and approves actions per policy |
| **Technical Lead** | Evaluates technical mechanisms, change scope, dependencies, and rollback safety |
| **Change Owner** | Supplies change records, before/after values, rollout state, and verification |
| **Service Owner** | Defines service impact, recovery criteria, and operational risks |
| **SRE/Platform** | Checks infrastructure, routing, capacity, telemetry, and shared dependencies |
| **Incident Liaison** | Connects ICs/teams across related incidents or shared resources |
| **Scribe** | Records timeline, evidence, hypotheses, decisions, and owners |
| **Comms/Support** | Aligns updates to stakeholders and customers per scope |
| **Security/Data/Payment Owner** | Verifies domain risks and specialized handling requirements |

### 12.1. Questions to Send the Change Owner

- Change ID, purpose, and owner?
- Before/after values or before/after revisions?
- When did it start, complete, and actually take effect?
- Which cohorts, regions, tenants, percentages, and dependencies received it?
- Is there a rollback/roll-forward plan and known risks?
- Is there verification evidence or canary comparison?
- Did any other alerts/incidents appear during the same period?

### 12.2. Questions to Send the Open Incident's IC

- Incident ID, status, and current IC?
- Confirmed impact scope and onset?
- Which mitigations are active and what side effects exist?
- Which shared dependencies/resources are being modified?
- Could it impact the new incident's service/tenants?
- Is a liaison, parent/peer relationship, or shared bridge needed?
- Which actions are approved or currently on hold?

## 13. Documenting Change/Incident Correlation

A strong record tells readers **what was checked and what was found**, rather than just listing links.

### 13.1. Change Assessment Table

| Change ID | Type | Effective Time | Scope | Evidence | Current Relationship |
|---|---|---|---|---|---|
| CHG-882 | Checkout deploy v2 | 09:00–09:04 UTC | Region A, 20% canary | Deployment audit, routing metric | Temporal + cohort overlap |
| CFG-311 | Retry budget update | 08:55 UTC | Checkout worker pool | Config audit | Mechanism plausible |
| CERT-044 | Provider cert rotation | 08:40 UTC | Payment outbound route | PKI audit, handshake errors | Possible dependency |
| OBS-091 | Alert window change | 08:50 UTC | Checkout alert | Alert history | Detection timing only |

### 13.2. Active Incident Table

| Incident ID | Service/Scope | Status/IC | Mitigation | Relationship to Verify |
|---|---|---|---|---|
| INC-210 | Shared DB / region A | Mitigating / Platform IC | Connection quota reduced | Could impact Checkout |
| INC-209 | Vendor network | Monitoring / Vendor liaison | Provider route failover | Could impact Payment |
| INC-214 | Checkout | New intake | No mitigation yet | Scope being verified |

IDs and entries in these tables are examples. Never invent fake IDs in real incident records.

### 13.3. Evidence Register

Each evidence entry should record:

- ID/link and source.
- Event time and ingestion time if different.
- Time range, timezone, query/version.
- Service, region, tenant/cohort, and revision.
- Sampling/retention/known gaps.
- Which conclusion the evidence supports or contradicts.
- Collector and timestamp.

Never store raw PII, tokens, secrets, or credentials in incident channels; use an access-controlled evidence store per policy.

## 14. End-to-End Example: Checkout Failing After Rollout

**Hypothetical context:** Checkout v2 rolls out as a canary in region A. Minutes later, logical completion drops and timeouts rise. Support receives reports of orders with unclear status. A shared database incident is already in Mitigating status and reduced connection quotas.

### 14.1. Initial Hypotheses

| Hypothesis | Why Consider It | Evidence to Seek |
|---|---|---|
| Checkout v2 causes errors | Rollout near onset; cohort overlaps | Revision-level metrics, traces, canary comparison |
| New retry budget raises load | Config changed around same time | Config audit, retry ratio, downstream saturation |
| Shared DB mitigation causes pool exhaustion | Other incident reduced quota | IC decision, quota history, connection errors |
| Payment cert rotation causes pending | Provider handshake failures can delay responses | PKI audit, provider events, ledger |
| Alert rule change delayed detection | Evaluation window recently changed | Alert history and business SLI |

### 14.2. Coordination Approach

1. Create impact statement and provisional scope for Checkout; record logical operations, pending counts, and region.
2. Contact the Platform IC of the shared DB incident to confirm the quota change, timing, and scope.
3. Engage the Checkout Change Owner for rollout cohort, revisions, and rollback safety.
4. Engage the Payment Owner to reconcile pending/ledger state before advising customer retries.
5. Compare v1/v2 cohorts and tenant flags to check scope overlap.
6. IC decides whether to roll back, shrink canary, disable flag, or adjust retries after reviewing guardrails.
7. Record mitigation requested and mitigation effective separately.
8. Update active incident links and stakeholder communications.

### 14.3. Responsible Provisional Conclusion

> Checkout impact began between 09:02–09:05 UTC in region A, concentrated in the cohort receiving v2. Retry ratio and DB connection saturation rose together. The shared DB incident reduced connection quotas earlier; both the v2 change and quota mitigation are under inspection. Insufficient evidence currently exists to conclude a single root cause. The ICs of both streams are connected to verify and coordinate actions.

This is a **provisional correlation statement**, not a root cause.

## 15. Example: Same Symptom, Independent Incidents

Auth and Checkout both report timeouts at 14:00. Both share a gateway, yet use separate databases, regional routing, and dependencies. An alert threshold change was just applied to both.

Do not immediately merge them into one platform-wide incident. Check:

- Does the gateway have real latency/5xx, or did only the alert threshold change?
- Do Auth and Checkout share cohorts, regions, or request paths?
- Do business SLIs for both journeys share the same onset?
- Is there an open DNS/network/provider incident?
- Is there already an incident record with an IC coordinating the shared gateway?

If the two impacts are independent, keep separate incidents and link `same-pattern` or `same-change` where appropriate. If a shared gateway failure truly caused both, use parent/child or liaison per policy. **Relationships must reflect evidence and ownership.**

## 16. Example: No Deploy, Yet Config and Certificate Changes

A service had no code releases for 24 hours, yet a timeout config dropped from 10 seconds to 2 seconds and a provider certificate rotated. Client connection pools held older sessions, while new workers used the new cert. Some requests failed after connections refreshed.

Inspect:

1. Config audit: before/after values and propagation.
2. Certificate lifecycle: issuance, trust chain, expiry, rotation, handshake.
3. Process/connection lifecycle: which instances reloaded, which connections were reused.
4. Scope: region, worker version, provider endpoint, and tenant.
5. Impact: request failures, pending callbacks, queues/backlogs.
6. Active incidents: provider status and network events.

Never use "no deploys" to conclude there were no changes.

## 17. Example: Active Incident Creating Secondary Impact

The Platform IC reduced queue consumer concurrency to protect the database during another incident. Reporting backlog rises; Notifications also lag. The two services must determine:

- Is this an expected impact within approved guardrails?
- Does the backlog breach freshness/SLAs or approach TTL?
- Is there separate user/business impact requiring an incident record?
- Can priority/concurrency be tuned without harming the database?
- Who holds authority to adjust the mitigation coordinated by the Platform IC?

If separate records are needed, link them to the platform incident while retaining each service's owner and recovery criteria. Never raise concurrency unilaterally and break the shared mitigation.

## 18. Common Mistakes When Checking Changes and Active Incidents

| Mistake | Consequence | Better Practice |
|---|---|---|
| Blaming the latest deployment | Misses dependency, config, or data issues | Use timeline, scope, and mechanism evidence |
| Checking only code deploys | Misses flags, configs, certs, DNS, migrations, manual ops | Check all change classes |
| Looking only at current config | Misses values changed and reverted earlier | Read audit history and propagation |
| Using merge time as effective time | Wrong timeline | Check serving traffic/runtime state |
| Assuming 10% rollout = 10% user impact | Uneven traffic/cohort distribution | Measure actual served cohorts and business outcomes |
| Not checking open incidents | Duplicated investigation, breaking another team's mitigation | Search records, contact IC and shared owners |
| Merging every similar symptom | Loses distinct ownership and timelines | Verify onset, scope, dependencies, and cause |
| Opening duplicate records | Fragmented status/communications | Pick canonical record per policy and link duplicates |
| Rolling back immediately without checking schema/data | Causes data loss or incompatibility | Check safety, authority, and guardrails |
| Rollback command succeeded = recovery | Sessions/queues/traffic still using old state | Verify effective state and user outcomes |
| Planned maintenance = not an incident | Misses impact exceeding plan | Compare expected vs. observed scope |
| Change freeze = zero changes | Misses vendor, auto, cert, and emergency changes | Check audit/runtime state |
| Treating two dashboards on the same metric as independent | Inflates confidence | Trace data lineage |
| Omitting counter-evidence | Hypotheses become conclusions | Record both supporting and contradicting evidence |
| Leaving unknowns unowned | Investigation stalls at TBD | Assign DRI and next update |
| Writing caused-by too early | Wrong postmortem and reports | Use temporal/scope association until verified |
| Changing routing independently in a shared incident | Command conflict, wider blast radius | Seek decision via IC/authority |

## 19. YAML Runbook Template: Change and Active-Incident Assessment

The template below is an **illustrative recording framework**, not a production schema. Map fields, statuses, relationships, and authority to your organization's systems. Never use example content as real IDs or decisions.

```yaml
assessment:
  id: "CHANGE-CORRELATION-TRIAGE-001"
  incident_id: "INC-EXAMPLE-001"
  assessed_at: "2026-12-01T09:25:00Z"
  timezone: "UTC"
  prepared_by: "Triage/Scribe"
  impact:
    journey: "Checkout / create order"
    onset_interval:
      earliest_plausible: "2026-12-01T09:02:00Z"
      latest_confirmed: "2026-12-01T09:05:00Z"
    scope:
      confirmed:
        - "region-a / web-v5.8 / canary cohort"
      likely:
        - "payment-status operations"
      unknown:
        - "mobile legacy clients"
    current_state: "ONGOING"
    confidence: "MEDIUM"

changes:
  - id: "CHG-EXAMPLE-882"
    type: "APPLICATION_DEPLOYMENT"
    service: "checkout"
    before: "revision-v1"
    after: "revision-v2"
    proposed_at: "PENDING"
    approved_at: "PENDING"
    deployment_started_at: "2026-12-01T09:00:00Z"
    deployment_completed_at: "PENDING"
    serving_effective_at: "PENDING"
    scope:
      regions: ["region-a"]
      rollout: "20-percent-canary"
      tenants: ["cohort-x"]
    owner: "Checkout Change Owner"
    evidence:
      - "Deployment audit link"
      - "Routing/serving revision query"
    relation_to_impact:
      classification: "TEMPORAL_AND_SCOPE_OVERLAP"
      confidence: "MEDIUM"
      supporting: ["Revision-level errors increased"]
      counter_evidence:
        - "PENDING"
      next_check: "Compare v1/v2 under equivalent traffic"

  - id: "CFG-EXAMPLE-311"
    type: "RUNTIME_CONFIGURATION"
    service: "checkout-worker"
    before: "retry-budget-old"
    after: "retry-budget-new"
    effective_at: "2026-12-01T08:55:00Z"
    scope:
      regions: ["region-a"]
      workers: ["pool-a"]
    owner: "Runtime Config Owner"
    relation_to_impact:
      classification: "MECHANISM_PLAUSIBLE"
      confidence: "LOW"
      next_check: "Compare retry ratio and downstream saturation"

active_incidents:
  - id: "INC-EXAMPLE-DB-210"
    service: "shared-database"
    status: "MITIGATING"
    incident_commander: "Platform IC"
    started_at: "2026-12-01T08:40:00Z"
    current_mitigation:
      action: "Connection quota reduced"
      applied_at: "2026-12-01T08:50:00Z"
      effective_at: "PENDING"
      owner: "Platform Lead"
    possible_relationship:
      type: "SHARED_DEPENDENCY_OR_SECONDARY_IMPACT"
      confidence: "MEDIUM"
      evidence: ["Connection saturation in checkout"]
    coordination:
      liaison: "Checkout/Platform liaison"
      contact_channel: "Approved incident channel"

decision:
  causal_conclusion: "NOT_ESTABLISHED"
  current_hypotheses:
    - "Checkout v2 path"
    - "Retry budget configuration"
    - "Shared database mitigation"
  next_actions:
    - owner: "Checkout Technical Lead"
      action: "Compare revision cohorts and trace dependency spans"
      due_or_trigger: "Next IC update"
    - owner: "Platform IC"
      action: "Confirm quota change scope and effective time"
      due_or_trigger: "Before changing shared quota"
    - owner: "Payment Owner"
      action: "Reconcile pending transactions"
      due_or_trigger: "According to payment risk policy"

rollback_safety:
  proposed_action: "PENDING"
  approved_by: "IC/change authority"
  compatibility_checked: false
  data_side_effects_checked: false
  guardrails: []
  verification:
    serving_state: "PENDING"
    business_outcome: "PENDING"

audit:
  evidence_manifest: "Restricted evidence links"
  previous_snapshot: null
  version: 1
  next_update_at: "Set by IC"
```

Before use, replace placeholder fields appropriately and remove inapplicable branches. Never record `caused-by` when `causal_conclusion` is unverified.

## 20. Pseudocode for Ranking Change Hypotheses

The Python snippet below merely helps order verification questions across evidence dimensions. It **does not prove causation**, does not auto-rollback, and does not decide SEV.

```python
def assess_change_candidate(candidate):
    """
    Inputs are human-verified booleans from evidence review.
    The score is a triage aid, never a causal probability.
    """
    dimensions = {
        "temporal_overlap": candidate.get("temporal_overlap", False),
        "scope_overlap": candidate.get("scope_overlap", False),
        "mechanism_plausible": candidate.get("mechanism_plausible", False),
        "supporting_evidence": candidate.get("supporting_evidence", False),
        "counter_evidence": candidate.get("counter_evidence", False),
    }

    score = sum(
        dimensions[key]
        for key in (
            "temporal_overlap",
            "scope_overlap",
            "mechanism_plausible",
            "supporting_evidence",
        )
    )

    if dimensions["counter_evidence"]:
        score -= 1

    if score >= 3:
        priority = "HIGHER_INVESTIGATION_PRIORITY"
    elif score == 2:
        priority = "INVESTIGATE_IF_RELEVANT"
    else:
        priority = "LOWER_PRIORITY_OR_INSUFFICIENT_EVIDENCE"

    return {
        "triage_priority": priority,
        "dimension_review": dimensions,
        "score": score,
        "causality_established": False,
        "next_step": candidate.get("next_step", "Assign an owner"),
    }


example = {
    "temporal_overlap": True,
    "scope_overlap": True,
    "mechanism_plausible": True,
    "supporting_evidence": False,
    "counter_evidence": False,
    "next_step": "Compare revision-level business SLI and traces",
}
print(assess_change_candidate(example))
```

The score only orders investigation priority along the four declared dimensions; weights are uncalibrated and do not represent causal probability. If evidence is non-independent or inputs are wrong, the score is invalid. The IC/Technical Lead must still evaluate reality.

## 21. Example Queries for Checking Changes and Active Incidents

The queries below are pseudocode. Replace table names, metrics, labels, statuses, and timestamps with verified schema details. Respect access permissions and retention limits.

### 21.1. SQL: Changes Within the Relevant Window

```sql
-- Pseudocode: normalized change audit.
SELECT
    change_id,
    change_type,
    service_name,
    environment,
    region,
    actor,
    approved_at,
    deployment_started_at,
    deployment_completed_at,
    effective_at,
    before_revision,
    after_revision,
    status
FROM change_audit
WHERE environment = 'production'
  AND effective_at >= TIMESTAMP '2026-12-01 08:30:00 UTC'
  AND effective_at <  TIMESTAMP '2026-12-01 09:45:00 UTC'
  AND (
      service_name IN ('checkout', 'inventory', 'payment')
      OR dependency_group = 'checkout-critical-path'
  )
ORDER BY effective_at;
```

Do not filter by `service_name` alone if dependencies or shared infrastructure could cause impact. If `effective_at` is unreliable, query by event/source time and document the limitation.

### 21.2. SQL: Open Incidents by Service/Dependency

```sql
-- Pseudocode: incident register with normalized status lifecycle.
SELECT
    incident_id,
    service_name,
    severity,
    status,
    declared_at,
    last_updated_at,
    incident_commander,
    primary_region,
    dependency_tags,
    mitigation_summary
FROM incident_register
WHERE status IN ('DECLARED', 'INVESTIGATING', 'MITIGATING', 'MONITORING')
  AND (
      service_name IN ('checkout', 'inventory', 'payment')
      OR dependency_tags LIKE '%checkout-critical-path%'
  )
ORDER BY declared_at;
```

Systems may define statuses differently. Include Monitoring if mitigations or residual impacts still affect others. Never include sensitive data in outputs without proper access controls.

### 21.3. PromQL: Comparing Revisions by Region

```promql
# Illustrative example: error rate by revision and region.
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout",
    outcome="error"
  }[5m])
)
/
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

This metric measures only requests reaching the service per metric definition. Cross-check business SLIs, edge rejections, and actual serving cohorts before concluding scope.

## 22. Preserving Evidence and Audit Trails

During triage, multiple people may run queries, edit dashboards, toggle flags, or apply mitigations. Without provenance, hours later no one can reconstruct why the team chose an action.

### Evidence to Preserve

- Change ID and audit link.
- Incident ID, IC, and status at check time.
- Queries/commands executed, versions, and time ranges.
- Before/after metric snapshots.
- Revisions, config versions, flag states, and cohorts.
- Actor, approver, and timestamps.
- Outcomes, error outputs, and limitations.
- Decisions, hypotheses, and counter-evidence.

### Do Not Store Secrets in Incident Records

When checking secrets/certificates/credentials:

- Record key/certificate identifier, version, expiry, rotation event, and trust status.
- Never paste private keys, tokens, passwords, or raw secrets into incident channels.
- Use access-controlled evidence stores.
- Limit logs containing PII/payment data; mask or reference per policy.
- Record who accessed and who verified.

## 23. When Is the Change/Incident Check Complete?

You do not need to prove root cause before moving to mitigation or deeper investigation. Triage is sufficient when:

- Relevant recent changes are identified, or search boundaries are explicitly stated.
- Potentially related active incidents and maintenance windows are checked.
- Time overlap, scope overlap, dependencies, and evidence are classified.
- Key hypotheses and counter-evidence are recorded.
- Owners/ICs of related streams are connected where needed.
- Mitigation decisions sit with proper authority and guardrails.
- Unknowns have a DRI and next update.

If no change is found, write **"no related change identified within the inspected window,"** never "no changes occurred." There may still be unobserved vendor changes, autoscaling, secret rotations, or manual operations.

## 24. Scenario Exercises

**Scenario A — Deploy right before impact.** Checkout v2 rolls out at 09:00, completion drops at 09:04, yet traces show Inventory timeouts before the rollout on some requests.

*Suggestion:* Record temporal association and scope; check onset before/after deploy, canary comparisons, and the Inventory hypothesis. Never conclude the deploy is root cause from time order alone.

**Scenario B — No deploy, yet config change.** Retry timeout dropped from 10 seconds to 2 seconds; workers restarted sporadically; some tenants began seeing errors.

*Suggestion:* Check config audit, effective state, propagation, worker pools, and tenant cohorts. Unchanged code does not mean an unchanged system.

**Scenario C — Shared database incident in Mitigating.** Platform reduced connection quota to protect the DB; Checkout latency rises and Reporting backlog grows.

*Suggestion:* Contact Platform IC, record mitigation/effective time, assess each service's impact separately, and never raise quotas unilaterally.

**Scenario D — Feature flag enabled for one tenant.** Global error rate is low; tenant X cannot create orders.

*Suggestion:* Check flag history, allowlists, tenant routing, and logical operations. Compare flag ON/OFF tenants, yet do not assume flag-OFF cohorts are completely unaffected without measuring.

**Scenario E — Certificate rotation at vendor.** No application deploy, yet handshakes fail once connection pools refresh.

*Suggestion:* Check certificate lifecycle, trust chain, endpoints, connection reuse, provider events, and delayed callbacks. Record external evidence with sources.

**Scenario F — Alert rule recently updated.** Alert fires later than usual; business SLI shows impact started earlier.

*Suggestion:* Separate the alert change from impact onset. Inspect evaluation window, threshold, query, and notification routing.

**Scenario G — Two incidents share symptoms.** Auth and Checkout time out simultaneously yet have distinct dependencies and cohorts.

*Suggestion:* Check shared gateway/network and separate business journeys. Keep independent records if impact/response are independent; link if evidence indicates a shared cause.

**Scenario H — Planned maintenance exceeds scope.** Database maintenance was approved for region A, yet region B suffers latency due to replication lag.

*Suggestion:* Compare expected vs. observed scope, inspect replication, and check incident triggers. Planned work does not exclude unplanned incidents.

**Scenario I — Change freeze, yet secret auto-rotated.** No releases this week, yet KMS rotation left one worker without reloaded credentials.

*Suggestion:* Check secret/KMS audits, process reloads, and worker cohorts; keep secrets safe and never paste credentials into incident records.

**Scenario J — Rollback command succeeded, yet errors persist.** Controller reports rollback completed; old sessions and queue consumers still run old config.

*Suggestion:* Separate controller state from effective state. Check serving revisions, active sessions, worker reloads, and business outcomes.

**Scenario K — Vendor incident is Monitoring.** Provider reports recovery, yet internal callback queue remains backlogged and payment statuses have not updated.

*Suggestion:* Monitoring does not equal downstream recovery. Measure callback delivery/processing, queue age, and user-facing state; engage vendor liaison if needed.

**Scenario L — Change matches time yet differs in scope.** A network policy change occurred in region B, while impact is confirmed only in region A.

*Suggestion:* Record counter-evidence and check routes/shared control planes. Do not link simply because timestamps are close.

**Scenario M — Manual operation lacks a change record.** On-call ran a quota-fix command at 08:55, yet the audit trail is not updated.

*Suggestion:* Collect command history/approval/evidence per policy, record actor and status; backfill audit records per procedure without guessing.

**Scenario N — Shared queue creates delayed impact.** An upstream incident closed, yet consumer pause keeps Reporting and Notifications delayed.

*Suggestion:* Check residual mitigation, queue age, TTL, and downstream outcomes. Open linked incidents if separate responses are needed; do not close alongside upstream.

## 25. Checklist for Checking Changes and Active Incidents

**Impact and Timing**

- [ ] User/business impact, journey, onset interval, and preliminary scope are recorded.
- [ ] Change proposed/approved/deployed/effective are separated from impact onset and detection.
- [ ] Timestamps include timezones; event time and ingestion time are separated.
- [ ] Search window has a rationale based on onset, TTL, batch, rollout, and dependency lag.

**Change History**

- [ ] Application/dependency deployments and revisions are checked.
- [ ] Configs, feature flags, policies, routing, and quotas are checked.
- [ ] Database/schema/migration/data jobs are checked.
- [ ] Infrastructure, network, DNS, capacity, certificates, secrets, and identity are checked.
- [ ] Vendor/maintenance/failover/manual operations are checked.
- [ ] Observability/alerting changes that could affect detection are checked.
- [ ] Before/after values, effective state, cohort, region, owner, and evidence are recorded.

**Active Incidents**

- [ ] Active/investigating/mitigating/monitoring incidents are searched by service and dependency.
- [ ] IC, scope, mitigations, residual impact, and shared resources are checked.
- [ ] Vendor incidents and maintenance windows are checked.
- [ ] No duplicates created; related records have canonical/relationship links per policy.
- [ ] IC/liaison contacted before altering a mitigation coordinated by another incident.

**Correlation and Action**

- [ ] Temporal association, scope overlap, mechanism, and causal evidence are distinguished.
- [ ] Supporting evidence and counter-evidence are both recorded.
- [ ] Never conclude caused-by solely from the most recent change.
- [ ] Rollback/roll-forward/flag/traffic shift has authority, safety checks, guardrails, and verification.
- [ ] Change IDs, incident IDs, evidence links, owners, unknowns, and next update are recorded.
- [ ] No secrets, tokens, private keys, or unnecessary PII are posted in incident channels.

## Key Takeaways

**Checking recent changes and ongoing incidents is how you build context for triage—not an exercise to find someone or something to blame.** Define impact first, pick a sound change window, inspect code/config/data/infra/security/vendor/observability changes, look up open incidents and active mitigations, and cross-match timelines, cohorts, dependencies, and failure modes.

Explicitly record supporting evidence, counter-evidence, and unknowns. Contact the current IC/owner before altering any coordinated mitigation. Propose rollback or other actions only after assessing compatibility, data side effects, authority, guardrails, and how effectiveness will be verified. Strong triage helps the team coordinate fast while preserving accurate history, scope, and conclusions for investigation and postmortems.

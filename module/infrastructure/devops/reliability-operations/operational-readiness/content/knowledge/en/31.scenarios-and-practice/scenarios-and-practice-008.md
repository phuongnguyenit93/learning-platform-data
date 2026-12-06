# Rehearsing Dependency Failures, Alerting, Intake, and Mitigation

A service may be designed with dependencies, retries, timeouts, circuit breakers, and dashboards, yet when a dependency actually degrades, those protective layers may fail to coordinate as intended. Request timeouts can ignite retry storms; queues can surge rapidly; alerts can fire without reaching the right on-call engineer; responders may misjudge impact scope; multiple teams may tweak configs simultaneously; or mitigation in one service may shove load onto another dependency. Rehearsals let teams observe these interactions in controlled conditions before they unfold in production.

**Rehearsing dependency failures, alerting, intake, and mitigation** is a scripted exercise testing the ability to detect dependency degradation, route alerts, perform incident intake and triage, coordinate across teams, pick safe mitigations, verify outcomes, and restore normal operations. Exercises may use tabletops, simulations, fault injection in test environments, or approved production canaries. Methods must fit the service's risk and failure domains.

A strong exercise proves more than that an alert fires or an operator knows a command. It validates the entire chain: dependency degrades → signals appear → alerts fire → on-call acknowledges → incident triaged → blast radius scoped → mitigation chosen → outcomes verified → stakeholders updated → system stabilizes.

In Operational Readiness Reviews (ORRs), exercise outcomes serve as response evidence. Document scenarios, assumptions, scope, safety controls, expected vs. observed behaviors, step timestamps, evidence, limitations, and action items. A successful tabletop does not prove production fault injection is safe; a successful alert test does not prove full incident response readiness.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, these rehearsals verify dependency maps, SLIs/SLOs, alerting, on-call, incident command, runbooks, capacity, degraded modes, and handovers. The aim is shrinking detection and coordination times, protecting business journeys, and ensuring mitigations never compound failures.

## 1. Objectives and Outcomes to Prove

An exercise may establish objectives to:
- Identify critical dependencies and failure modes affecting the service.
- Verify signals detect degradation before business impact spreads.
- Verify alert rules, routing, acknowledgements, and escalations.
- Confirm responders can locate dashboards, logs, traces, and runbooks.
- Measure elapsed time from detection to incident intake.
- Test severity classification, ownership, and incident command.
- Practice scoping blast radius and customer impact.
- Select mitigations matching failure modes and risks.
- Verify mitigations work without introducing new side effects.
- Practice communication, status updates, and handovers.
- Uncover telemetry, tooling, permission, or runbook gaps.
- Generate actions with owners, due dates, and retest criteria.

Define passing criteria upfront. Examples: P1 alerts reach primary on-call within target time; responders identify the dependency and affected journeys; an Incident Commander is assigned; mitigation lowers error rates without pushing queues or downstream latency past guardrails; business owners receive status updates.

## 2. Types of Exercises

| Type | Execution method | What it verifies | Key limitations |
|---|---|---|---|
| Tabletop | Discuss scenario and decisions | Roles, decisions, communication, escalation | Does not prove tooling works |
| Walkthrough | Step through runbooks sequentially | Clarity, preconditions, ownership | Does not prove steps execute cleanly |
| Alert test | Emit test signals and check routing | Rules, notifications, acknowledgements | Does not test full dependency responses |
| Simulation | Model state and inject events | Coordination, timelines, decisions | Depends on model fidelity |
| Fault injection | Inject controlled faults | Retries, timeouts, fallbacks, resilience | Can cause impact if scope is unsafe |
| Game day | Cross-functional scripted drill | Systems and humans reacting together | Needs strict coordination and guardrails |
| Production canary exercise | Small approved live experiment | Real behavior under live traffic | Use only with strict risk/rollback controls |

No single exercise fits every goal. Testing notification routing may require only an alert test. Testing queue backlogs and downstream saturation needs representative simulations or fault injection. Verifying incident command and business updates can succeed via tabletops without touching live systems.

## 3. Defining Scope and Service Context

Before designing scenarios, clarify:
- Service ID, business capability, and criticality.
- Environment and region.
- Release/configuration version.
- Direct and indirect dependencies.
- Data flows and transaction paths.
- SLIs/SLOs and error budgets.
- RTO/RPO where relevant.
- Alert catalog and on-call routes.
- Runbooks and degraded modes.
- Service owner, dependency owners, and business owners.
- Relevant recent changes or incidents.

Scope must clearly state what is actively impacted vs. simulated. If an exercise hits a payment provider sandbox, never claim production payments were validated. If broker failure is simulated, state explicitly that live consumers and downstream services were untouched.

## 4. Mapping Dependencies for Exercises

Dependency maps for exercises should capture:
- Callers and callees.
- Sync APIs vs. async messaging.
- Criticality and dependent business journeys.
- Timeouts, retries, circuit breakers, and bulkheads.
- Queues/topics and consumers.
- DNS, networking, TLS, and identity.
- Databases, caches, object storage.
- Vendors/managed services.
- Regions/zones and shared failure domains.
- Owners, support routes, and status sources.

An order flow may depend on identity, catalog, inventory, payment, order DB, broker, notifications, and shipping. Each carries distinct failure modes and impacts. Never list names alone; note whether failures cause requests to fail, hang, queue, degrade, or continue.

## 5. Selecting Dependencies and Failure Modes

Prioritize scenarios by:
- Business impact if unavailable.
- Likelihood and frequency of degradation.
- Incident/near-miss history.
- Dependency concentration.
- Current detectability.
- Mitigation and recovery difficulty.
- Cross-service blast radius.
- Data integrity or duplicate risks.
- Vendor support and commitments.
- RTO/RPO and SLOs.

Common failure modes:
- Hard outage: dependency unresponsive.
- Partial outage: subset of requests or regions failing.
- Slow responses: latency breaching timeouts.
- Intermittent failures: rate- or time-based faults.
- Capacity exhaustion: quotas, connections, or throughput maxed.
- Throttling/rate limiting.
- Authentication/authorization failures.
- DNS/TLS/certificate failures.
- Data corruption or stale data.
- Queue/broker unavailability.
- Consumer lag or poison messages.
- Control-plane/API failures.
- Vendor maintenance or regional degradation.

Focus each scenario on one primary failure mode before adding secondary injects to examine interactions. Simultaneous faults obscure root causes during analysis.

## 6. Aligning Scenarios with Business Journeys

A dependency matters in the context of the business journeys it supports. Clarify:
- Affected journeys.
- Steps that can proceed.
- Steps that must fail closed.
- Steps eligible for fallbacks.
- Data consistency rules to uphold.
- Customer-visible behaviors.
- Business-accepted workarounds.
- Full recovery criteria.

For instance, if notifications fail, orders may still succeed with queued notifications. If payments fail, paid orders cannot confirm; never assume payments succeeded. If inventory fails, switch to read-only or halt checkout to prevent overselling.

## 7. Writing Hypotheses and Learning Objectives

Start scenarios from testable hypotheses:
- "If payment latency rises, do timeouts and circuit breakers stop retry storms?"
- "If the broker stops accepting messages, do alerts catch backlog age before business deadlines?"
- "If a vendor API returns 429, does the system honor Retry-After and cap concurrency?"
- "If the primary alert route fails, does secondary on-call receive escalation?"
- "If mitigation activates degraded mode, do UIs/APIs inform users accurately?"

Learning objectives must be specific and observable. "Improve resilience" is too vague; break it into concrete questions on behavior, detection, decisions, response, and recovery.

## 8. Defining Expected Behavior Before Execution

For each inject, record:
- Expected technical signals.
- Expected business impacts.
- Expected alerts firing.
- Expected recipients notified.
- Safe initial actions.
- Permitted mitigations.
- Prohibited actions.
- Stop conditions.
- Recovery criteria.
- Evidence to capture.

Expected behavior must match real architecture and policies. If a service is built to fail closed, safe transaction rejections are not failures; evaluate instead whether errors, alerts, and customer messages worked properly.

## 9. Designing Exercise Timelines and Injects

A typical timeline covers:
1. Briefing, scope, and safety checks.
2. Baseline observation.
3. Initial inject.
4. Degradation signals.
5. Alerts firing.
6. Incident intake and acknowledgement.
7. Escalating complexity or extra clues.
8. Decision and mitigation.
9. Post-mitigation validation.
10. Recovery/rollback.
11. Debrief and evidence review.

Injects can include:
- Increasing dependency latency.
- One region returning errors.
- DNS resolution failing.
- Expiring certificates or trust errors.
- Queue ingress continuing while consumers pause.
- Broken alert notification integration.
- Vendor status page posting degradation.
- Dashboard missing telemetry.
- Primary on-call failing to acknowledge.
- First mitigation proving ineffective.

Facilitators should schedule injects by time and conditions without feeding hints just to guide participants to the right guess. If teams miss a signal, log it as a finding.

## 10. Exercise Roles

Common roles:
- Exercise lead: owns objectives, scope, and results.
- Facilitator/controller: delivers injects and paces the drill.
- Observer/scribe: records timelines, decisions, and evidence.
- Incident commander: coordinates incident response.
- Primary/secondary on-call: receives and triages alerts.
- Service owner: owns service impact and readiness.
- Dependency owner: supplies dependency insights.
- SRE/operations: analyzes telemetry and executes mitigations.
- Security/data owners: engage when relevant risks arise.
- Business representative: confirms impact and workarounds.
- Safety officer: watches guardrails and stop conditions.
- Vendor liaison: engages providers via verified channels.

In small drills, individuals may wear multiple hats, though controllers must not steer participant decisions. Observers must document what actually occurred, not merely final conclusions.

## 11. Rules of Engagement and Safety Boundaries

Agree upfront on:
- Service, environment, region, and tenant scope.
- Components permitted to be impacted.
- Components strictly simulated.
- Traffic/test data used.
- Timing and exercise window.
- Start/stop authorities.
- Safety contacts and incident bridges.
- Stop conditions.
- Rollback methods.
- Customer/vendor notices if needed.
- How exercise traffic is tagged.
- Triggers converting to a real incident.

Any out-of-scope impact stops the exercise immediately and switches to real incident handling. Never keep injecting faults just to finish the script while live systems suffer.

## 12. Choosing Environments and Realism

Options:
- Local/dev environments: safe, weak fidelity for real dependencies.
- Integration/staging: tests contracts and routing close to production.
- Pre-production mirrors: tests realistic topologies and configs.
- Production simulations/tabletops: tests humans and processes without touching systems.
- Production canaries: use only with approvals, tight scope, and clean rollbacks.

Document gaps between exercise environments and production: traffic, data volumes, topologies, providers, IAM, network policies, quotas, alert routes, and on-call coverage. Results hold strictly within tested limits.

## 13. Pre-Inject Baseline

Before injecting, snapshot:
- Request rates and traffic mix.
- Error rates and latency percentiles.
- Dependency latencies/errors.
- CPU, memory, connection pools, and networking.
- Queue depth, oldest age, ingress/egress, and consumer lag.
- Cache hit ratios.
- Database queries/locks/replication.
- SLIs/SLOs and error budget states.
- Alert states and telemetry freshness.
- Deployment/configuration versions.

Baselines enable before/after comparisons and catch side effects. If the baseline is already degraded, pause or adjust scope.

## 14. Reviewing Alert Design Before Exercises

Alerts should specify:
- Clear metric or event.
- Thresholds and evaluation windows.
- Impact-tied severity.
- Service/environment/region labels.
- Owner and route.
- Runbook link.
- Suppression/maintenance behavior.
- No-data handling.
- Deduplication/grouping.
- Escalation policies.
- Test methods.

Thresholds must balance early detection against alert noise. Overly low thresholds spawn alert storms; overly high ones miss degradation until SLOs burn.

## 15. Symptom Alerts vs. Dependency Alerts

Symptom alerts indicate the service or business journey is hurting—e.g., checkout success dropping. Dependency alerts indicate a downstream dependency is degrading—e.g., payment API latency spiking.

Both serve distinct roles:
- Symptom alerts reveal user impact.
- Dependency alerts help isolate causes.
- Saturation alerts warn of approaching trouble before impact hits.
- Business alerts track vital transactions or outcomes.

Never rely solely on dependency health. Dependencies can report green while journeys fail over data, auth, or contract mismatches. Conversely, dependency alerts can fire while callers fall back cleanly; assess real impact.

## 16. Alert Signal Quality and Actionable Context

Alerts must let recipients answer:
- What is failing?
- Which service and environment are impacted?
- When did it start?
- What are severity and business impact?
- Where does the metric sit vs. threshold?
- Which dependency is involved?
- Where are dashboards and runbooks?
- Who owns it?
- When must it escalate?
- Are maintenance windows or known issues active?

An alert reading simply "High latency" forces responders to hunt down services and context manually. Good alerts attach labels, queries, runbooks, and verified owners.

## 17. Testing Notification Delivery

Do not stop when an alert turns red. Verify:
- Alert manager receives the event.
- Grouping/deduplication works.
- Integrations dispatch notifications.
- Primary on-call receives alerts.
- Acknowledgements log properly.
- Missed acknowledgements trigger escalation.
- Secondary routes deliver.
- Maintenance suppression stays properly scoped.
- Notifications carry usable links/context.
- Delivery failures trigger their own alerts.

Use safe test receivers or controlled alert tests. Avoid spamming pagers or emailing real customers. Timestamp every hop to measure end-to-end notification latency.

## 18. Checking Alert Fatigue and Noise

Exercises can expose:
- One failing dependency spawning hundreds of child alerts.
- Multiple services firing simultaneously over one shared dependency.
- Duplicate alerts flooding multiple channels.
- Flapping thresholds.
- Alerts missing runbooks.
- Alerts missing owners.
- Ignored no-data conditions.
- Overly broad maintenance suppression.
- Severities misaligned with impact.

Responders must group alerts into incidents, isolate primary symptoms, and avoid chasing individual alerts piecemeal. Still, deduplication must not hide independent signals revealing wider blast radius.

## 19. Incident Intake and Acknowledgement

When alerts land, intake workflows must establish:
- Who received the alert?
- Was it acknowledged within target time?
- Was an incident record created or updated?
- How was severity assigned?
- Is an Incident Commander designated?
- Who is triaging?
- Is customer/business impact known?
- Are incident bridges or channels open?
- When is the next status update due?

Acknowledgement does not mean resolution. Recipients must claim ownership and drive next steps. If primary fails to answer, escalation must route to secondary or an incident manager per policy.

## 20. Impact-Based Severity Classification

Base severity on:
- Affected user/tenant counts.
- Disrupted business journeys.
- Data loss/corruption risks.
- Security/safety impact.
- SLO/error budget burn.
- Workaround availability.
- Dependency blast radius.
- Duration and recoverability.

Never classify purely by CPU or single dependency status. Payment failures can be critical despite low CPU; minor auxiliary dependencies can fail while core services stay unaffected.

## 21. Scoping Blast Radius

Triage must pinpoint:
- Failing services/endpoints.
- Impacted regions/zones.
- Affected tenants/user segments.
- Broken request types or business journeys.
- Involved dependencies and downstream systems.
- Potentially affected data or transactions.
- Start timestamps.
- Potential spread to other services.
- Whether fallbacks/degraded modes are active.

Correlate metrics, traces, logs, topology, and business telemetry. Never infer blast radius from one aggregate dashboard alone. Where unclear, state estimated scope and confidence.

## 22. Checking Dependency Failure Behaviors

For each dependency, verify behavior on:
- Timeouts.
- Connection refused/reset.
- HTTP 5xx.
- HTTP 429/throttling.
- Slow responses.
- Partial responses.
- Authentication failures.
- DNS/TLS failures.
- Empty/stale data.
- Schema/contract mismatches.
- Quota exhaustion.
- Regional failovers.

Observe whether callers retry, fall back, fail closed, queue, or error out. Confirm responses uphold business invariants. Fallbacks keeping availability alive via stale data must obey staleness limits.

## 23. Timeout and Deadline Propagation

Timeouts must align with end-to-end deadlines. If a caller times out at 2 seconds while downstream retries 3 more times, aggregate latency and resource hold times breach limits.

Verify:
- Per-hop timeouts.
- Overall request deadlines.
- Connect and read timeouts.
- Retry budgets.
- Queue processing deadlines.
- Cancellation propagation.
- Client disconnect handling.
- Deadline context across async jobs.
- Timeout metrics and trace tags.

Overly long timeouts hold connections/threads until capacity collapses. Overly short timeouts cause false errors and unnecessary retries. Exercises should capture observed latencies and resource effects to tune configs.

## 24. Retries, Backoff, and Retry Storms

Verify:
- Only recoverable errors retry.
- Exponential backoff and jitter apply.
- Max attempts and total retry budgets exist.
- Idempotency holds.
- Retries stay at one layer instead of stacking across layers.
- Retry-After headers are honored where supported.
- Queue retries and DLQs exist.
- Deadlines cancel pending retries.
- Retry metrics and alerts exist.
- Recovery avoids burst floods.

Multi-layer retries multiply load exponentially. During overload, retry storms prolong outages. Mitigations may cap concurrency, pause retries, or queue work without dropping transactions.

## 25. Circuit Breakers and Bulkheads

Circuit breakers block callers from hammering failing dependencies. Check:
- Thresholds and rolling windows.
- Open/half-open/closed transitions.
- Probe behaviors.
- Cooldowns.
- Alerts and metrics.
- Fallbacks.
- Per-dependency isolation.
- Post-recovery resets.
- Absence of infinite outer retry loops.

Bulkheads cap resources allocated per dependency or workload. Inspect connection pools, thread pools, queues, and concurrency limits. One failing dependency must never starve resources for independent requests.

## 26. Queues, Backlogs, and Asynchronous Processing

When dependencies or consumers fail:
- Do producers keep publishing?
- Do queues enforce capacity limits?
- Is oldest message age measured?
- Do consumer lag alerts fire?
- Do retries create duplicates?
- Do poison messages route to DLQs?
- Is backlog drain rate adequate?
- Can downstream survive post-recovery bursts?
- Must ordering stay intact?
- How are expired messages handled?

Queues absorb short outages without creating infinite capacity. As backlogs grow, evaluate storage, deadlines, retention, and business priority. Never raise consumer concurrency against saturated downstream systems.

## 27. Rate Limits and Provider Throttling

When vendors return 429 or exhaust quotas:
- Honor Retry-After.
- Cap concurrency.
- Apply token buckets or rate limiters.
- Allocate quotas per tenant/priority.
- Queue requests where suitable.
- Return clear responses/degraded messages.
- Track quota usage and remaining capacity.
- Avoid immediate retries.
- Engage vendors via support channels.

Never bypass rate limits by spinning extra credentials or endpoints without provider permission; doing so can worsen outages or breach contracts.

## 28. Data Correctness in Degraded Mode

When dependencies return stale/partial data:
- Identify sources of truth.
- Define freshness tolerances.
- Check versions/sequences.
- Block writes when consistency cannot be guaranteed.
- Track provenance of fallback data.
- Avoid stale caches for irreversible decisions.
- Reconcile after dependency recovery.
- Monitor missing/duplicate events.
- Provide accurate customer messaging.

Never purchase availability by silently serving wrong data. Protect business invariants for payments, inventory, or entitlements and clearly state when systems must fail closed.

## 29. DNS, Network, and TLS Failures

Exercises can simulate:
- DNS failing or returning stale endpoints.
- Inconsistent resolver caches.
- Routes/firewalls blocking egress.
- Connection resets.
- Expired TLS certificates or hostname mismatches.
- Broken mTLS trust chains.
- Packet loss/latency.
- NAT/connection exhaustion.

Triage must test along the workload's real network path—including resolvers, routes, firewalls, proxies, and certs. Running `curl` from an operator laptop may not match workload paths. Test strictly within approved scope.

## 30. Authentication and Authorization Failures

Dependencies may be reachable yet reject requests due to:
- Expired tokens.
- Wrong audiences/scopes.
- Out-of-sync secret rotations.
- Expired certificates.
- Clock skew.
- Changed IAM policies.
- Disabled service accounts.
- Revoked provider keys.

Inspect status codes, identity metadata, and audit logs without printing secrets. Never mitigate by widening permissions or disabling authorization. Mitigate via restoring valid credentials, rolling back rotations, or switching to approved identity paths.

## 31. Shared Dependencies and Correlated Failures

One shared dependency can knock out multiple services at once—identity providers, DNS, KMS, DB clusters, brokers, or network control planes.

Exercises should test:
- Who spots wide blast radius?
- Is it handled as one shared incident or fragmented tickets?
- How are dependency owners paged?
- How does the Incident Commander coordinate?
- Which business journeys take priority?
- Does capacity/priority isolation exist?
- Are status updates unified?
- Could one team's mitigation overload another service?

Shared dependency maps prevent colliding mitigations across teams. Shared incidents need a single status source and clear command.

## 32. Selecting Mitigations by Failure Mode

Mitigations must match evidenced causes/conditions and focus on reducing impact.

Categories:
- Traffic shaping or rate limiting.
- Disabling non-critical features.
- Circuit breakers or fallbacks.
- Read-only/degraded modes.
- Queuing and deferred processing.
- Reducing concurrency.
- Routing to healthy regions/providers.
- Caching or serving bounded stale data.
- Blocking unsafe transactions.
- Rolling back releases/configs.
- Isolating failing dependency paths.
- Approved manual business workarounds.

Never pick mitigations purely out of habit. Blind restarts, scaling, failovers, or purges can destroy evidence or worsen impact if misapplied.

## 33. Mitigation Decision Matrix

| Failure mode | Mitigations to consider | Risks to check |
|---|---|---|
| Dependency latency | Timeout budgets, circuit breakers, reduced concurrency | Dropped requests, stale results |
| Provider 429 | Rate limiting, queuing, honoring Retry-After | Backlogs and missed deadlines |
| Broker unavailable | Persist locally or pause producers per design | Data loss/duplicates |
| Consumer lag | Prioritize queues, controlled scaling | Downstream saturation |
| DNS failure | Verified alternate resolvers/endpoints | Stale routing, TLS mismatches |
| Identity outage | Approved cached sessions/degraded paths | Unauthorized access |
| Database saturation | Shed non-critical load, read-only mode | Lost write availability |
| Vendor outage | Tested fallbacks/provider switches | Data consistency, contract gaps |
| Alert route failure | Secondary routes/incident bridges | Notification blind spots |
| Bad deployment | Rollbacks/feature flags | Schema/config incompatibility |

This matrix suggests options only. Runbooks and service-specific designs govern permitted actions.

## 34. Prioritizing Mitigations by Business Impact

When multiple functions degrade together, prioritize by:
- Safety and security.
- Data integrity.
- Critical business journeys.
- Customer impact.
- Contractual/regulatory obligations.
- SLOs/error budgets.
- Dependency recovery estimates.
- Available workarounds.
- Resource contention.

Keep login and order lookup running while pausing recommendations or reporting. Never let auxiliary features starve critical transactions.

Engage business owners whenever mitigations alter features or customer commitments.

## 35. Controlling Mitigation Side Effects

Before acting, verify:
- Could transactions drop or duplicate?
- Could data inconsistency arise?
- Does load shift onto another dependency?
- Will queues/backlogs surge?
- Does access widen?
- Are security controls bypassed?
- Are other tenants impacted?
- Is audit/evidence preserved?
- Is the action reversible?
- Who needs notification?

Every mitigation needs expected outcomes, guardrails, stop conditions, and validation. If side effects cannot be assessed, hold as a proposal and escalate.

## 36. Traffic Shedding and Load Shedding

When services or dependencies overload, shed load via:
- Rejecting low-priority requests.
- Rate-limiting by tenant/route.
- Disabling non-critical features.
- Queuing deferrable work.
- Shedding background workloads.
- Lowering concurrency.
- Safe response caching.
- Switching to read-only.

Define priorities and customer-facing responses. Ensure load shedding never blocks health/admin recovery paths. Measure effects on errors, queue ages, latencies, and business success.

## 37. Degraded Mode and Fallbacks

Degraded modes must define:
- Which features stay active.
- Which features turn off.
- Which data can go stale.
- Which actions are blocked.
- Customer messaging.
- SLOs active during degradation.
- Owners and expiration limits.
- Exit criteria.
- Post-recovery reconciliation.

Fallbacks need tight bounds. Cache fallbacks require freshness limits; alternate providers require contract and idempotency parity. Never rely on untested fallbacks for irreversible transactions.

## 38. Failover and Routing Changes

Failover cuts impact when secondary zones/regions are ready, yet risks split-brain, stale data, or dependency mismatches.

Before failing over:
- Identify the failure domain.
- Verify target health and capacity.
- Verify data replication/consistency.
- Check DNS/routing/TLS.
- Check KMS/identity/secrets.
- Confirm write authority and fencing.
- Confirm runbooks and approvals.
- Define rollback/failback criteria.

Never failover just because a dashboard flashes red. Confirm the fault sits inside the active zone rather than a shared global dependency that failover cannot fix.

## 39. Incident Command and Coordination

The Incident Commander must:
- Establish incident objectives.
- Assign technical lead, communications lead, and scribe.
- Maintain timelines and decision logs.
- Delegate investigations by dependency.
- Manage mitigation approvals.
- Track customer impact.
- Set next update times.
- Coordinate vendors and cross-team efforts.
- Define escalation and stop conditions.
- Declare recovery/stabilization based on evidence.

Prevent operators from making uncoordinated config changes outside command channels. Every action needs an owner and status. The Incident Commander does not have to execute technical fixes personally.

## 40. Communication During Exercises and Incidents

Status updates should state:
- Incident ID and severity.
- Affected services/regions.
- Symptoms and business impact.
- Start/detection timestamps.
- Verified facts.
- Remaining unknowns.
- Active mitigations.
- Workarounds/customer actions.
- Risks or restricted capabilities.
- Next update time.
- Owner/contact.

Never present hypotheses as facts. Never promise recovery times without evidence. Clearly tag drill communications as simulated to avoid alarming staff.

## 41. Vendor Escalation

When dependencies belong to vendors:
- Use verified support entitlements and contacts.
- Supply tenant/region/service references.
- Send request IDs, timestamps, error codes, and impact.
- Share redacted evidence.
- State expected vs. observed behavior.
- Record vendor incident/reference IDs.
- Ask for status, workarounds, and next updates.
- Follow contractual SLA escalation paths.
- Never leak secrets or unauthorized data.

Exercises should verify on-call finds contacts and assembles case data quickly. Never file fake tickets with live vendor support unplanned; use tabletops or sandbox support flows.

## 42. Recovery and Exit Criteria

Mitigation does not end when alerts clear. Verify:
- Dependency health stays stable through an observation window.
- Error rates and latencies return to acceptable baselines.
- Business journey tests pass.
- Queues/backlogs drain safely.
- Retry storms subside.
- Data reconciliation passes.
- Alerts and telemetry operate normally.
- Feature flags/routing match steady state.
- Temporary access/configs are revoked.
- Customer communications are updated.
- Owners accept steady state.
- Follow-up actions are logged.

Recovery can advance in stages: technical restore, minimum business service, controlled traffic, full service, and stabilized. Track current stage and remaining restrictions clearly.

## 43. Safety Controls for Fault Injection

When exercises touch live or shared systems:
- Secure written scope and approval.
- Define exact targets.
- Use synthetic traffic/test data whenever possible.
- Bound blast radius.
- Cap traffic/load.
- Maintain stop switches and rollbacks.
- Assign an independent safety observer.
- Watch customer impact and SLOs.
- Define real-incident conversion rules.
- Notify relevant stakeholders.
- Avoid peak hours or sensitive windows.
- Prepare recovery if the control plane fails.

Never treat production fault injection as a default step. If isolation and rollback cannot be guaranteed, stick to tabletops or staging drills.

## 44. Stop Conditions and Exercise Aborts

Abort the exercise when:
- Customer impact crosses set thresholds.
- SLO/error budget guardrails break.
- Data loss/corruption or duplicates occur.
- Security incidents or credential exposures happen.
- Out-of-scope dependencies are impacted.
- Rollback/stop switches fail.
- Telemetry degrades past safe visibility.
- On-call cannot distinguish the drill from a live incident.
- Blast radius breaks bounds.
- The safety officer or Incident Commander orders an abort.

Aborting is not participant failure—it is desirable safety behavior. On abort, preserve evidence and analyze root causes before rescheduling.

## 45. Separating Exercise Events from Live Incidents

Tag drills clearly with exercise IDs and markers:
- Tag all injects with exercise metadata.
- Route test alerts to designated receivers.
- Announce exercise status in incident bridges.
- Identify synthetic traffic explicitly.
- Block real customer communications unless explicitly authorized.
- Watch live production telemetry continuously.
- Maintain clear rules to transition to real incidents.

If a real incident erupts mid-drill, abort the exercise and prioritize live operations. Never use drill tags to suppress real alerts on the same service if that hides vital signals.

## 46. Evidence and Timeline Capture

Observers must record:
- Exercise ID, scenario, and version.
- Start/end times and timezones.
- Inject timestamps.
- Alert firing timestamps.
- Notification delivery timestamps.
- Acknowledgement timestamps.
- Incident declaration timestamps.
- Incident Commander assignment.
- First evidence lookups.
- First mitigation proposals.
- Approval timestamps.
- Mitigation executions.
- Validation outcomes.
- Recovery/stabilization timestamps.
- Communication timestamps.
- Decision logs.
- Gaps and uncertainties.

Use synchronized clocks and source timestamps. If tools exhibit clock skew, log offsets so event sequences are never misordered.

## 47. Measuring Response Timings

Key metrics:
- Time to Detect (TTD).
- Time to Notify.
- Time to Acknowledge.
- Time to Triage.
- Time to Declare.
- Time to Mitigate.
- Time to Validate.
- Time to Recover.
- Time to Communicate.
- Time to Escalate.

Keep start/end definitions consistent—e.g., TTD from inject to firing in drills vs. first customer impact to detection in live incidents. Never compare metrics across incompatible definitions without context.

## 48. Evaluating Mitigation Effectiveness

Mitigations pass when:
- Impact signals drop per criteria.
- Critical business journeys stay protected.
- Zero data integrity violations occur.
- Dependencies suffer no added overload.
- Queues/backlogs stay bounded.
- Security controls remain intact.
- Degraded modes remain reversible/exitable.
- Users/stakeholders receive accurate updates.
- Post-mitigation state proves stable.

Mitigations can cut 5xx errors while spiking latency or staleness. Evaluate overall SLIs and business outcomes rather than tuning one metric in isolation.

## 49. Debriefs and Blameless Reviews

Debriefs focus on systems and processes:
- What was expected?
- What actually happened?
- Which signals appeared?
- What did participants know at each timestamp?
- Which decisions were made and on what evidence?
- What reduced impact?
- What caused delays or confusion?
- Which assumptions broke?
- Which runbooks/tools/permissions were missing?
- What should we keep, fix, or drop?

Never blame individuals for failing to guess an inject. If operators cannot find a dashboard, fix discoverability and permissions; if alerts fail to arrive, fix routing/integrations. Improve system conditions so safe behavior happens naturally.

## 50. Classifying Exercise Findings

| Finding type | Example | Resolution path |
|---|---|---|
| Detection gap | Missing alert on oldest queue age | Instrumentation/alert change |
| Routing gap | Primary misses notifications | Notification integration/escalation |
| Ownership gap | Dependency owner unknown | Service catalog/RACI |
| Evidence gap | Dashboard lacks region label | Observability fix |
| Runbook gap | Missing stop conditions | Procedure update and approval |
| Tooling gap | Missing read-only queries | Diagnostic tooling |
| Capacity gap | Scaling mitigation overloads DB | Capacity/bulkhead redesign |
| Architecture gap | Shared dependency causes correlated failures | Resilience redesign |
| Training gap | Responder misreads alert context | Drills and knowledge transfer |
| Governance gap | Failover approval authority unclear | Authority matrix |

Categorization prevents turning every issue into "more training." Many gaps require fixing systems, telemetry, or authority structures.

## 51. Turning Findings into Actions

Each action requires:
- Finding/source reference.
- Service and scope.
- Risk or readiness objective.
- Specific change description.
- Owner and accountable lead.
- Priority and due date.
- Dependencies.
- Acceptance criteria.
- Evidence to capture.
- Retest scenario.
- Interim residual risk.
- Status and review date.

"Improve monitoring" is inadequate. Better: "Add oldest-message-age metric and alert tied to business deadlines; verify notifications reach primary/secondary on-call in exercise EX-QUEUE-006."

## 52. Retesting and Action Verification

After remediation:
1. Re-select the scenario that exposed the gap.
2. Verify preconditions and versions.
3. Run tests within safe scope.
4. Capture timestamped evidence.
5. Compare against acceptance criteria.
6. Check for regressions and side effects.
7. Confirm owners/receivers can execute.
8. Close actions only when evidence passes.
9. Update checklists, runbooks, and ORR records.
10. Watch for recurrence post-deploy.

Never close actions merely because code merged or alert rules were created. Verify end-to-end runtime behavior.

## 53. Scenario A: Payment Provider Latency and Throttling

**Context:** Payment provider latency climbs and 429s begin returning. Checkout success falls; retries from multiple app instances keep inflating traffic to the provider.

**Objectives:**
- Detect symptoms and dependency degradation.
- Verify timeout/retry budgets and circuit breakers.
- Verify alert routing and incident intake.
- Pick mitigations protecting transactions without duplicates.
- Test communications and recovery.

**Staged injects:**
1. Provider latency climbs past timeout budget.
2. Percentage of requests return 429.
3. Late responses return after caller timeouts.
4. Dependency alerts fire.
5. Checkout business success drops.
6. Provider status reports indeterminate recovery ETA.

**Expected behavior:**
- Callers honor retry budgets and Retry-After.
- Idempotency keys prevent duplicate charges.
- Circuit breakers/fallbacks trigger per policy.
- Alerts link payment service and checkout impact.
- On-call acknowledges and opens an incident.
- Incident Commander assigns payment, application, and business leads.
- Mitigation safely queues/rejects checkouts or shifts to approved alternatives.
- Payments are never marked succeeded when outcomes remain unknown.

**Evidence:**
- Provider request IDs and status codes.
- Retry/concurrency metrics.
- Circuit state.
- Payment/checkout success SLIs.
- Alert delivery/acknowledgement timelines.
- Idempotency and reconciliation results.
- Customer status messaging.

**Stop condition:** Any live charge out of scope, duplicate payment, or loss of reconciliation capability.

## 54. Scenario B: Message Broker Unavailable and Rising Backlog

**Context:** Broker refuses publishes in one zone. Producers keep running; several services retry concurrently. Upon broker recovery, queued bursts threaten downstream databases.

**Objectives:**
- Check producer behaviors, queue durability, and alerts.
- Track oldest age and consumer lag.
- Coordinate dependency owners and service teams.
- Mitigate backlogs without overloading downstream.
- Verify ordering, idempotency, and data integrity.

**Injects:**
1. Publish latency rises.
2. Broker returns connection errors.
3. Queue depth/oldest age rises.
4. Consumer lag climbs.
5. Broker recovers, yet downstream DB latency climbs as draining begins.

**Expected behavior:**
- Alerts separate broker outages from processing slowdowns.
- Incident intake identifies impacted services.
- Producers follow pause/queue strategies per design.
- Consumer concurrency ramps carefully within DB headroom.
- DLQs and retries are monitored.
- No messages discarded to shrink backlogs.
- Reconciliation verifies events and business state.

**Evidence:** Publish/consume rates, queue age, DLQ, consumer lag, DB latency, event IDs, final business states, and decision logs.

**Stop condition:** Message loss, duplicate side effects breaching invariants, or DB saturation past guardrails.

## 55. Scenario C: Identity Provider Unavailable

**Context:** Identity provider suffers partial outage. Some users cannot log in; workload token refreshes fail. Existing sessions stay valid briefly.

**Objectives:**
- Separate auth impact from app outages.
- Check token expiries, clocks, caches, and dependency alerts.
- Verify degraded modes and security boundaries.
- Coordinate security/identity owners.
- Guard privileged access during recovery.

**Injects:**
1. Login endpoints time out.
2. Token refreshes return 5xx.
3. Workload credentials approach expiry.
4. Primary on-call gets alerted while IdP dashboard lacks one region's data.
5. Business requests widening permissions temporarily to keep running.

**Expected behavior:**
- Never grant broad permissions or disable authorization.
- Scope impacted active sessions and workloads.
- Rely on cached identities only within policy and expiry limits.
- Block privileged operations when identities cannot verify.
- Incident Commander engages identity/security owners.
- Business owners receive clear limits on active capabilities.

**Stop condition:** Access controls bypassed, wrong token scopes, or inability to audit temporary grants.

## 56. Scenario D: DNS/TLS Failures to Dependencies

**Context:** A service fails resolving a dependency hostname post-DNS change; some workloads cling to cached resolvers. A new endpoint exhibits a certificate hostname mismatch.

**Objectives:**
- Practice path-specific diagnostics.
- Distinguish DNS, networking, and TLS faults.
- Verify alerts and owners.
- Execute safe config rollbacks.
- Refuse to bypass TLS validation.

**Injects:**
1. DNS fails in one subnet.
2. Some pods keep hitting the legacy endpoint.
3. TLS handshakes fail against the new endpoint.
4. App logs show mixed error categories.

**Expected behavior:**
- Triage from the workload path, not just operator laptops.
- Inspect resolvers, TTLs, routes, and cert SANs/chains.
- Scope blast radius by region/namespace.
- Roll back DNS/config upon approval.
- Never disable certificate verification.

**Stop condition:** Route or cert changes bleed outside scope, or teams propose skipping TLS validation.

## 57. Scenario E: Vendor API Throttling and Support Escalation

**Context:** Vendor API returns per-tenant 429s while status pages lag. Some tenants hold lower quotas than assumed.

**Objectives:**
- Verify rate-limit handling and tenant isolation.
- Verify vendor support contacts.
- Check business prioritization.
- Assess communications and workarounds.

**Injects:**
1. One tenant hits quota.
2. API returns 429 with Retry-After.
3. Shared client retries slow down neighboring tenants.
4. Vendor support requests request IDs and time ranges.

**Expected behavior:**
- Per-tenant rate limiting.
- Backoff/jitter and queuing.
- Never rotate credentials to dodge quotas.
- Vendor case includes complete evidence.
- Business owners decide tenant priorities.
- Status updates name affected tenants/features cleanly.

**Stop condition:** Workarounds violate contracts, leak cross-tenant data, or trigger request storms.

## 58. Scenario F: Alert Route Failure During Dependency Degradation

**Context:** Dependency latency climbs and rules fire, yet an expired notification integration token blocks delivery. Dashboards show alerts firing.

**Objectives:**
- Verify notification delivery monitoring.
- Verify secondary routing.
- Check responder detection of missed acknowledgements.
- Measure time to detect notification failures.

**Injects:**
1. Dependency latency crosses threshold.
2. Alert manager fires alerts.
3. Primary notification integration fails to deliver.
4. Secondary escalation fires after timeout.
5. One dashboard panel freezes due to ingestion lag.

**Expected behavior:**
- Alert delivery failure emits its own signal.
- Secondary route reaches alternate responders.
- Responders open incidents and verify source telemetry.
- Never confuse alert firing with alert delivered.
- Integration owner engaged.
- Incident command tracks status over backup channels.

**Stop condition:** Loss of reliable observability or communication channels needed for safety.

## 59. Exercise Plan Template

~~~yaml
exercise:
  id: EX-DEP-2026-008
  title: Payment dependency latency and throttling
  service_id: checkout-platform
  environment: staging
  type: game_day
  objective:
    - validate_dependency_detection
    - validate_alert_routing
    - validate_incident_intake
    - validate_safe_mitigation
  scope:
    components:
      - checkout-api
      - payment-adapter
      - payment-sandbox
    excluded:
      - live_payment_provider
      - customer_notification
  roles:
    controller: exercise-lead
    observer: sre-observer
    incident_commander: oncall-lead
    safety_officer: platform-operator
  safety:
    synthetic_traffic_only: true
    max_request_rate: 5
    stop_switch: exercise-control
    abort_on_customer_impact: true
  injects:
    - id: INJ-001
      at: T+05m
      event: payment_latency_increased
    - id: INJ-002
      at: T+10m
      event: payment_provider_throttling
  expected:
    alert_acknowledged_within: 3m
    incident_owner_assigned: true
    idempotency_preserved: true
    no_live_payment: true
  evidence:
    - alert_delivery_timeline
    - incident_decision_log
    - payment_sli_snapshot
    - reconciliation_report
  status: planned
~~~

Values are illustrative only. Rate limits, target timings, and scope must come from risk assessments and exercise approvals. Never mark status as passed before execution.

## 60. Inject Record Template

~~~yaml
inject:
  id: INJ-DEP-004
  exercise_id: EX-DEP-2026-008
  scenario: dependency_latency
  scheduled_at: "T+05m"
  trigger_condition: baseline_captured
  action:
    type: simulator
    target: payment-sandbox
    behavior:
      latency_ms: 2500
      error_rate: 0.15
  expected_signals:
    - payment_dependency_latency
    - checkout_success_rate
  safety:
    max_duration: 5m
    abort_if: customer_impact_detected
  observed:
    delivered_at: null
    result: pending
  evidence_ref: null
~~~

Inject records distinguish controller plans from real runtime events. Log actual delivery times and results, not just scheduled timestamps.

## 61. Observation and Decision Log Template

~~~yaml
observations:
  - id: OBS-001
    timestamp: "2026-12-01T09:05:12Z"
    actor: oncall-primary
    type: alert
    statement: Payment dependency latency alert received
    evidence_ref: ALERT-REF-001
  - id: OBS-002
    timestamp: "2026-12-01T09:07:40Z"
    actor: incident-commander
    type: impact
    statement: Checkout success rate decreased in staging scenario
    evidence_ref: DASHBOARD-REF-014

decisions:
  - id: DEC-001
    timestamp: "2026-12-01T09:09:00Z"
    owner: incident-commander
    decision: reduce_payment_adapter_concurrency
    rationale: prevent retry amplification
    approval_ref: EXERCISE-AUTHORITY-001
    expected_result: lower_provider_request_rate
    validation_ref: pending
~~~

Decision logs should note considered alternatives, rationale, authority, and expected outcomes so debriefs evaluate decision quality based on information known at the time.

## 62. Exercise Result and Action Register Template

~~~yaml
exercise_result:
  exercise_id: EX-DEP-2026-008
  completed_at: "2026-12-01T09:45:00Z"
  outcome: completed_with_findings
  objectives:
    - id: validate_dependency_detection
      result: pass
      evidence_ref: EVD-ALERT-001
    - id: validate_alert_routing
      result: fail
      evidence_ref: EVD-NOTIFY-002
    - id: validate_incident_intake
      result: pass
      evidence_ref: EVD-INCIDENT-003
    - id: validate_safe_mitigation
      result: inconclusive
      evidence_ref: EVD-MITIGATION-004

actions:
  - id: ACT-DEP-008
    finding: Notification integration did not reach secondary route
    owner: platform-observability
    due_date: "2026-12-15"
    acceptance: secondary_route_test_passes
    retest: EX-ALERT-ROUTE-009
    status: open
~~~

Outcomes can be `completed_with_findings` even when an objective fails. Never massage failed results into passes to polish reports. Inconclusive results must state what blocked clear determination.

## 63. Runbook for Facilitating Exercises

1. Confirm approved exercise ID, objectives, and scope.
2. Verify participants, roles, and contact channels.
3. Verify environment, tenant, synthetic data, and targets.
4. Snapshot baseline telemetry and config versions.
5. Test stop switches, rollbacks, and safety observer readiness.
6. Brief rules of engagement and how to recognize real incidents.
7. Start exercise and log timestamp.
8. Controller fires injects per timeline/triggers.
9. Observer logs alerts, notifications, acknowledgements, and decisions.
10. Participants triage using runbooks.
11. Incident Commander coordinates mitigations and communications.
12. Safety officer watches guardrails.
13. Verify outcomes and recovery.
14. Stop injects, revert test configs, and clean up.
15. Confirm zero lingering side effects or test traffic.
16. Debrief and confirm findings.
17. Assign action owners, due dates, and retests.
18. Update ORR evidence and readiness decisions.

If a real incident erupts or safety thresholds break, abort immediately and hand coordination to incident management.

## 64. Runbook When Dependency Failure Is Detected

1. Identify service, dependency, environment, and start time.
2. Confirm symptoms across business SLIs and technical telemetry.
3. Inspect alerts, traces/logs, and dependency status.
4. Assess blast radius and critical journeys.
5. Inspect timeouts, retries, circuit breakers, and queues.
6. Identify dependency owner and incident severity.
7. Assign Incident Commander and technical leads as needed.
8. Select mitigation matching failure mode.
9. Confirm approvals and safety guardrails.
10. Execute mitigation per runbook.
11. Measure post-change impact.
12. Update stakeholders and next update time.
13. Reconcile data and backlogs.
14. Monitor stabilization and exit criteria.
15. Save incident timeline, decisions, and actions.

Never restart or fail over reflexively before clarifying scope, data risk, and failure domains.

## 65. Runbook When Alerts Fail to Reach Responders

1. Confirm alert rules are firing.
2. Check alert manager and grouping rules.
3. Check notification integrations/heartbeats.
4. Check primary routes and acknowledgement timeouts.
5. Activate secondary routes per policy.
6. Use incident bridges/out-of-band channels.
7. Record notification gaps and durations.
8. Never suppress source alerts to mask delivery failures.
9. Engage integration/on-call tooling owners.
10. Retest delivery via safe test receivers.
11. Verify escalations and audit logs.
12. Open remediation actions and update ORR records.

Without reliable alert delivery, fall back to manual comms and flag this as a readiness blocker/issue.

## 66. Runbook When Mitigation Increases Impact

1. Halt or roll back the mitigation per stop conditions.
2. Log timestamps and before/after states.
3. Inspect dependencies/downstream absorbing shifted load.
4. Assess data consistency and side effects.
5. Notify Incident Commander and service owner.
6. Pick a safer alternative or maintain degraded mode.
7. Check capacity and retry budgets.
8. Confirm rollback introduces no split-brain or duplicates.
9. Monitor SLIs and business outcomes.
10. Update stakeholders.
11. Log a finding on mitigation side effects.
12. Design a retest before reusing that mitigation.

Never stick with a mitigation solely because it appears first in a runbook if evidence shows impact climbing.

## 67. Runbook After Dependency Recovery

1. Verify provider/dependency health via trusted sources.
2. Check error rates, latencies, and capacity.
3. Move circuit breakers through half-open/controlled probes per design.
4. Restore concurrency gradually.
5. Drain queues within downstream headroom.
6. Inspect retries and DLQs.
7. Reconcile transactions/events/data.
8. Run synthetic business journeys.
9. Restore features/routing per approvals.
10. Verify alerts and telemetry normalize.
11. Monitor through an observation window.
12. Document recovery decisions and residual issues.
13. Close the incident once exit criteria pass.

Green dependency status alone is insufficient; callers and business journeys must be verified.

## 68. Runbook When Exercises Must Abort

1. Controller or safety officer issues abort order.
2. Halt all injects/fault actions.
3. Trigger rollbacks or disable simulators.
4. Confirm targets return to safe states.
5. Inspect customer impact and side effects.
6. If real impact occurred, transition to incident management.
7. Preserve evidence and timelines.
8. Notify participants and stakeholders.
9. Log abort reasons and triggered conditions.
10. Review safety designs before re-running.
11. Never automatically reschedule before resolving the abort root cause.

Aborts warrant analysis, not skipping reports.

## 69. Converting Findings into Checklist and Runbook Updates

Post-debrief:
- Map findings to existing checklist items.
- Spot missing/ambiguous acceptance criteria, evidence, or ownership gaps.
- Refine alert context and routing where needed.
- Update runbook preconditions, decisions, and stop conditions.
- Fix dependency maps and service catalogs.
- File architecture/tooling remediation items.
- Update drill scenarios and test harnesses.
- Assign owners, due dates, and retest criteria.
- Version and announce changes.
- Verify adoption in upcoming drills.

Do not turn every defect into a checklist line. Unbounded retry bugs require code/config fixes; checklists merely confirm retry budgets are re-tested post-fix.

## 70. Evaluating Exercise Quality

Strong exercises exhibit:
- Clear, measurable objectives.
- Scenarios representing real failure modes.
- Controlled scope and safety boundaries.
- Timely injects with captured evidence.
- Sufficient context without coaching participants to answers.
- End-to-end verification of alerts and routing.
- Clear intake and incident command ownership.
- Mitigations judged on impact and side effects.
- Clear recovery/exit criteria.
- Complete timelines and decision logs.
- Findings with owners and acceptance criteria.
- Scheduled retests.
- Candidly documented limitations.

Never judge quality solely by inject counts or fast completion. Aborting promptly on safety triggers demonstrates good discipline.

## 71. Metrics and Trends

Track:
- Alert detection latency.
- Notification delivery latency.
- Acknowledgement time.
- Incident declaration time.
- Time to identify failing dependency.
- Time to first safe mitigation.
- Time to validate mitigation.
- Time to recovery.
- Share of alerts with owners/runbooks.
- Share of exercise objectives passed.
- Findings by category.
- On-time action completion rate.
- Retest pass rate.
- Recurrence rate.
- Safety-triggered abort count.
- Share of drills with business representatives.
- Dependency ownership gap counts.

Keep metric definitions and scopes stable. Never compare TTM across scenarios of different complexity without context.

## 72. Linking to SLIs/SLOs, Error Budgets, and ORR

Exercises should reference:
- Business journey SLIs.
- SLO targets and error budgets.
- Alert thresholds and burn-rate policies.
- RTO/RPO where recovery applies.
- Capacity/headroom.
- Degraded-mode acceptance.
- Dependency availability.
- Incident severity policies.

Passing a staging drill does not prove production SLO compliance when topology, traffic, or quotas diverge. ORR records must clarify scope and missing evidence. If alerts fail to catch SLO burn in time, treat that as a readiness gap.

## 73. Managing Exercise Calendars and Coverage

Schedule drills based on:
- Criticality and dependency tiers.
- Incident history.
- Architectural changes.
- Vendor risks.
- Recovery strategies.
- On-call rotations.
- Audit/compliance mandates.
- Prior exercise findings.

Rotate failure modes over time. Avoid repeating the exact same tabletop quarterly while never testing alert delivery or recovery paths. Maintain calendars with owners, scopes, participants, and follow-ups.

## 74. Evidence Needed for ORR

| Evidence | What to prove |
|---|---|
| Dependency map | Dependencies, owners, paths, and criticality |
| Scenario/risk rationale | Why failure modes were chosen |
| Exercise plan | Objectives, scope, roles, expected behaviors |
| Safety approvals | Targets, limits, stop switches, rollbacks |
| Baseline snapshot | Pre-inject system state |
| Inject records | Timings and injected behaviors |
| Alert/notification timeline | Firing, delivery, acknowledgements, escalations |
| Incident intake record | Severity, ownership, command |
| Decision log | Mitigations, rationale, authority |
| Mitigation evidence | Outcomes, SLIs, side effects |
| Recovery validation | Dependencies, business journeys, data states |
| Communication log | Status updates and stakeholders |
| Exercise report | Observed vs. expected, limitations, findings |
| Action register | Owners, due dates, acceptance criteria |
| Retest evidence | Verified remediation actions |
| Readiness decision | Residual risks and accepting authority |

ORR evidence must bind to actual services, versions, and environments. Slide decks lacking timelines or result logs do not prove operational capability.

## 75. Readiness Checklist

| Question | Acceptable condition |
|---|---|
| Does the dependency map list owners and failure modes? | Includes paths, criticality, and contacts |
| Do scenarios tie to business journeys? | Includes impact and learning objectives |
| Are expected behaviors clear? | Covers alerts, decisions, mitigations, exit criteria |
| Are scope and safety boundaries approved? | Includes targets, limits, stop switches, rollbacks |
| Were baselines captured? | Includes SLIs, capacity, telemetry snapshots |
| Do alerts carry actionable context? | Includes service, severity, owner, dashboards, runbooks |
| Was notification delivery tested? | Includes primary/secondary acknowledgement timelines |
| Does incident intake work? | Includes severity, owners, incident records |
| Was blast radius assessed? | Covers business, region, tenant, dependency scope |
| Were timeouts/retries/circuit breakers tested? | Verifies behaviors and retry budgets |
| Are queues/backlogs observable? | Covers depth, oldest age, lag, DLQ |
| Do mitigations match failure modes? | Backed by rationale, approvals, guardrails |
| Were side effects controlled? | Validated across data, security, downstream |
| Are communications and vendor escalations clear? | Named owners, channels, update cadence |
| Did recovery exit criteria pass? | Confirmed by dependency and business checks |
| Are timelines/evidence complete? | Includes timestamps, sources, decision logs |
| Do findings have owners and retests? | Tracked in action register |
| Is the ORR traceable? | Links exercise results and readiness decisions |

## 76. Completion Criteria for Rehearsing Dependency Failures, Alerting, Intake, and Mitigation

The drill can be marked complete when:

- Service context, dependency map, business journeys, and failure modes are defined.
- Learning objectives and expected behaviors are measurable.
- Scenarios, injects, timelines, roles, and rules of engagement are prepared.
- Environments, targets, synthetic data, and safety boundaries are verified.
- Stop conditions, rollbacks, and real-incident conversion rules are set.
- Baseline telemetry and config versions are saved.
- Dependency degradation emits detectable signals.
- Alerts include context, owners, severities, runbooks, and notification routes.
- Primary/secondary delivery, acknowledgements, and escalations are tested.
- Responders execute incident intake, triage, and blast-radius scoping.
- Dependency owners, Incident Commanders, and business reps coordinate.
- Timeouts, retries, circuit breakers, queues, and fallbacks behave properly.
- Mitigations carry rationale, approvals, safety guardrails, and validation.
- Side effects, data integrity, capacity, and security are monitored.
- Communications and vendor escalations are practiced as needed.
- Recovery and stabilization pass exit criteria and business checks.
- Observers archive timelines, evidence, decisions, and limitations.
- Findings are classified with owners, due dates, and acceptance criteria.
- Retests are scheduled or completed with evidence.
- ORR archives reports, residual risks, and readiness decisions.

When teams can spot a degrading dependency, route alerts to the right people, perform intake and scope impact, apply safe mitigations, verify outcomes, and recover using evidence, the organization gains concrete confidence that operational workflows will hold under real incidents.

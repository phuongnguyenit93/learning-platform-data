# Preparing Containment or Mitigation Measures Before Permanent Fixes

When a service experiences an incident, operations teams often cannot immediately identify the root cause or need time to develop and test a fix. During that interval, impact may keep spreading: failing requests rise, queue backlogs grow, data continues drifting, dependencies overload, or an exposed credential retains access.

Therefore, response plans must prepare **containment** (isolating the impact scope) and **mitigation** (reducing impact) measures that can be executed safely before a permanent fix arrives. The goal is to stop the incident from spreading, protect data and users, keep unaffected parts of the service running, and buy time to investigate and fix the cause.

Containment is not equivalent to permanent remediation. A temporary measure can reduce the likelihood or severity of impact while leaving the underlying root cause intact. Such measures must have an owner, scope, review deadline, residual risks, and removal conditions. In an Operational Readiness Review (ORR), teams must demonstrate that these options are prepared, carry clear execution authority, and have been rehearsed appropriately.

## 1. Distinguishing containment, mitigation, eradication, and recovery

Response phases serve distinct objectives:

| Activity | Objective | Example |
|---|---|---|
| Containment | Limit scope or prevent spread to other components | Isolate a faulty workload, revoke an exposed credential |
| Mitigation | Reduce user or system impact while investigating/fixing | Shift traffic, enable read-only mode, throttle processing rate |
| Eradication / permanent fix | Remove the underlying cause or weakness that triggered the incident | Deploy a code fix, correct misconfiguration, patch dependency |
| Recovery | Restore services and data to a verified state | Gradually reopen traffic, replay verified data |
| Validation | Confirm stable operation and zero residual impact | Check SLIs, business invariants, and audit trails |

An incident may require containment first, mitigation in parallel, and then eradication and recovery. Sequence depends on incident type. For instance, when credential compromise is suspected, revoking the credential and restricting access may need to happen immediately before investigation finishes. For database issues, switching certain operations to read-only can protect data while the team determines the cause.

Do not label a temporary measure a permanent fix if the root cause has not been removed and verified by evidence. Moving an incident status to mitigated does not mean the incident is resolved.

## 2. Defining objectives for temporary measures

Before selecting an action, the Incident Commander and Service Owner must agree on what needs protection:

- Safety of users and staff.
- Integrity, availability, and confidentiality of data.
- Most critical business flows.
- Dependent services and other customers.
- Observability and evidence preservation.
- Ability to recover to a stable state.

One measure may reduce latency while raising data loss risk; another may disable a secondary feature to preserve the core payment flow. Weigh trade-offs against impact severity, service obligations, and residual risk.

Define measurable objectives, such as:

- Prevent new traffic from reaching failing instances.
- Lower request rates below what the dependency can handle.
- Stop a consumer causing duplicate writes before backlogs grow further.
- Revoke suspected compromised tokens and verify new tokens work.
- Halt data mutations while the team verifies integrity.
- Preserve read functionality while pausing updates.

Objectives must describe the desired post-action state, verification data sources, and the person accountable for monitoring.

## 3. Assessing blast radius before isolating

Blast radius is the scope of components, data, customers, or business flows potentially affected by the incident—and by the response action itself.

Before modifying production, identify:

- Relevant services, workloads, instances, or regions.
- Affected tenants, user groups, or transaction types.
- Upstream callers and downstream dependencies.
- Related queues, topics, databases, object storage, or caches.
- Active application versions, configs, and releases.
- Business flows sharing components.
- Standby or failover components susceptible to cascading impact.

Do not isolate an entire service when only one instance is faulty if that instance can be safely removed from traffic. Conversely, do not isolate a single instance if evidence indicates shared credentials, data, or configurations are compromised.

A dependency map and runtime inventory help pick the right scope. When full blast radius is unknown, prefer bounded, observable actions with minimal side effects while escalating to assess broader scope.

## 4. Principles for choosing containment and mitigation

A sound temporary measure should satisfy these principles:

1. **Clear objective:** know what impact is being stopped or reduced.
2. **Minimal scope:** change only necessary components.
3. **Observable:** verify the action took effect.
4. **Reversible:** know how to undo it if side effects appear.
5. **Data-protective:** avoid destroying evidence or introducing hard-to-fix corruption.
6. **Owned:** one person or team monitors it.
7. **Time-bound review:** never let temporary measures linger indefinitely.
8. **Stop conditions:** know when to roll back the measure or escalate.
9. **Audit trail:** log actor, timestamp, rationale, scope, and outcome.
10. **Compatible with permanent fix:** avoid blocking eventual remediation and recovery.

Not every measure is fully reversible. Revoking a compromised credential is necessary, though sessions or integrations using it may need re-issuance. Deleting a poison message from a queue may prevent recovering mishandled data. Such actions require prior evaluation, proper approval, and preserved evidence.

## 5. Decision matrix for selecting actions

Runbooks should provide a matrix guiding on-call responders by impact type:

| Situation | Candidate measures | What to protect/verify |
|---|---|---|
| Single instance failing | Remove instance from load balancer or mark unhealthy | Remaining capacity, readiness, traffic distribution |
| Dependency overloaded | Rate limits, queue admission control, or circuit breakers | Retry storms, backlogs, business priority |
| Release regression | Pause rollout, hold canary, or shift traffic to stable version | Schema compatibility, data writes, rollback safety |
| Suspected data corruption | Pause writers or switch affected flows to read-only | In-flight transactions, replication, evidence |
| Consumer failing repeatedly | Pause consumer or quarantine affected message group | Ordering, offsets, idempotency, backlogs |
| Suspected credential compromise | Revoke/rotate credential, restrict permissions, audit usage | Service dependencies, active sessions, audit logs |
| Abnormal traffic | Rate limit, block per policy, or enable challenges | Legitimate customers, false positives, bypass paths |
| Secondary feature failing | Disable feature via feature flag | Dependencies, fallbacks, user behavior |
| Region degraded | Shift traffic per failover plan | Target region capacity, data, dependency locality |
| Storage nearing exhaustion | Throttle ingestion, prune per approved retention, expand capacity | Preserve required business data and evidence |

The matrix only suggests directions. Actual commands and sequencing must follow platform-specific runbooks with preconditions and post-action checks. Never apply an action solely because it appears in a table.

## 6. Stopping spread from deployments or configuration

When failures start after a release or config change, prioritize halting further spread:

- Pause rollout or promotion.
- Hold traffic at its current ratio if canary observation is still needed.
- Stop deploying to additional regions or tenants.
- Freeze unrelated changes during investigation.
- Record artifact digests, config revisions, and change timestamps.
- Evaluate rollback boundaries before switching versions.

If a new release wrote data under a new schema, rolling back the app may be unsafe. Rolling forward or enabling compatibility mode may be needed. Before switching, check migration state, emitted events, and active consumers.

When a config change causes failure, save the revision and diff before fixing. Never overwrite the original config without a copy and audit trail.

## 7. Isolating faulty workloads or instances

If an instance or worker causes localized errors, isolate it from serving traffic:

1. Identify the exact instance/workload and version.
2. Verify remaining capacity can absorb the load.
3. Drain connections or stop accepting new requests if supported.
4. Remove the instance from load balancing or scheduling.
5. Verify traffic is no longer routed to it.
6. Monitor latency, error rate, saturation, and queue lag across remaining instances.
7. Preserve logs, events, and instance state for investigation.

Do not terminate an instance immediately upon error detection if memory dumps, local logs, or volatile evidence are needed. If ongoing harm exists, balance evidence preservation against impact prevention per incident/security procedures.

If remaining capacity is insufficient, pulling instances may overload the rest. Combine isolation with traffic shedding, feature restriction, or capacity expansion per prepared plans.

## 8. Reducing dependency load and preventing retry storms

When a dependency slows or fails, callers can amplify load through aggressive retries. Mitigations include:

- Capping request rates or concurrency.
- Reducing retry counts and using exponential backoff with jitter.
- Applying per-dependency circuit breakers.
- Separating traffic by priority or tenant.
- Pausing non-critical background work.
- Buffering load in bounded queues.
- Returning degraded responses or temporary-unavailability notices.
- Failing fast on new requests when safe processing is impossible.

Queues are not infinite buffers. Define backlog limits, retention windows, dead-letter policies, and overflow behavior. Accepting all requests while a dependency cannot process them causes prolonged delays or storage exhaustion.

When tuning retries, check whether other clients or services retry independently. Adjusting one layer fails if upstream layers continue amplifying traffic.

## 9. Pausing or throttling asynchronous processing

For queues and workers, temporary measures include:

- Pausing dispatch of new tasks.
- Reducing consumer concurrency.
- Pausing failing consumer groups.
- Isolating messages by error type or schema version.
- Routing failing messages to dead-letter queues per policy.
- Retaining messages for investigation instead of deleting them.
- Prioritizing critical tasks and deferring non-urgent batches.

Before pausing consumers, inspect in-flight messages, ack semantics, visibility timeouts, ordering, and checkpoints. If a worker commits results before crashing pre-ack, redelivery may occur. Consumers require idempotency to avoid duplicate side effects.

Never purge a queue to clear a backlog unless an explicit business decision and recovery plan exist. Messages may represent irrecoverable transactions or events.

## 10. Switching functions to degraded or read-only mode

Some services can preserve safe core functions while pausing risky mutations:

- Read-only mode when writers risk corrupting data.
- Disabling features tied to a failing dependency.
- Serving cached responses within bounded staleness.
- Turning off exports or batch jobs to protect databases.
- Switching to controlled manual fallback workflows.
- Displaying clear status notices to users.

Degraded modes need clear business semantics. Read-only mode must not return success for write requests while silently dropping writes. APIs must return proper status codes and errors so clients never assume transactions succeeded.

If serving stale cache, specify which data may be stale, maximum age, and rules for sensitive or financial data. Never use stale caches where exact balances or transaction states are required without policy approval.

## 11. Using feature flags to disable risky functionality

Feature flags can quickly disable broken functions without redeploying the entire application. However, flags must be prepared in advance:

- Clear owner and impact description.
- Safe default value defined.
- Both enabled and disabled branches tested.
- Dependencies and ongoing side effects identified.
- Verification metrics defined for post-toggle checks.
- Access controls and audit logging for production changes.
- Review deadline and cleanup plan for temporary flags.

Toggling a flag off does not automatically cancel in-flight requests or undo existing side effects. Inspect in-flight operations and workflow states. If a flag alters data behavior, evaluate cross-version compatibility.

Avoid flipping a global flag wider than the incident scope when tenant, region, or cohort targeting is safely available.

## 12. Isolating corrupted data and protecting integrity

When data corruption is suspected, prioritize halting new corruption and preserving evidence:

1. Identify affected tables, partitions, tenants, or record types.
2. Identify writers, jobs, or releases likely causing corruption.
3. Pause writers in the affected scope if continued writes worsen damage.
4. Preserve transaction logs, audit logs, events, and checkpoints.
5. Verify counts, checksums, business invariants, and timestamps.
6. Separate committed data from records in unknown states.
7. Plan repair/replay from a trusted source of truth.
8. Re-enable writers only after testing and approval.

Never run broad updates or deletes as a "quick fix" before identifying the affected dataset. When quarantining records, keep mappings to originals and audit every step.

## 13. Isolating suspected compromised credentials or access

When credential exposure or anomalous access appears, prioritize blocking unauthorized access:

- Identify affected credentials, principals, workloads, and permission scopes.
- Revoke or rotate credentials per prepared procedures.
- Restrict permissions temporarily if full revocation cannot happen immediately.
- Check remaining valid sessions, tokens, and derived credentials.
- Verify dependent services pick up new credentials.
- Monitor audit logs for continued activity post-rotation.
- Preserve logs and evidence per security incident procedures.

Credential rotation can disrupt workloads if secrets are cached or lack hot-reload. Follow an ordered sequence: issue new credentials, update consumers, verify operation, then revoke old credentials. During active exploitation, blocking access may take precedence over availability; the Incident Commander and Security Owner decide per policy.

Never paste secrets into incident tickets, chat, or logs. Use secret managers and approved issuance workflows.

## 14. Throttling abnormal or abusive traffic

Traffic spikes may stem from client bugs, retry storms, crawlers, bots, or abuse. Candidate measures:

- Rate limit by principal, tenant, route, or resource.
- Cap concurrency and request body sizes.
- Enforce tier- or priority-based quotas.
- Apply WAF/bot controls per policy.
- Temporarily block verified malicious sources.
- Preserve critical transaction flows while shedding low-priority features.

Before blocking, evaluate false-positive risk, NAT/shared IPs, major customers, and partner traffic. Prefer narrow, adjustable limits over broad network blocks when evidence is incomplete.

Track rejected request rates, business success rates, and customer complaints. Rate limits need an owner, expiration, and removal criteria.

## 15. Shifting traffic or failing over to another region

Failover reduces impact when a region or cluster degrades, yet shifts load and risk onto the receiving region.

Before failing over:

- Verify the source region truly cannot serve safely.
- Check capacity, quotas, and dependencies in the target region.
- Verify replication lag and data consistency.
- Check routing, DNS, certificates, and secrets.
- Confirm write-leader state or fencing.
- Assess split-brain or concurrent-write risk.
- Define failback steps and return conditions.

Do not fail over solely because one health check fails if the target region is unready. Nor should traffic return immediately once the source looks healthy; observe stability, sync data, and satisfy failback criteria first.

## 16. Preserving evidence during mitigation

Containment must not destroy evidence needed for investigation, audits, or security response. Before mutating, if conditions allow, record:

- Timestamp and timezone.
- Service, workload, instance, region, and version.
- Config/release revisions.
- Relevant alerts, metrics, logs, traces, and events.
- Actor and action taken.
- Before/after state.
- Ticket, incident, and change references.
- Hashes/checksums or evidence copies per policy.

Do not delay emergency actions merely to gather complete evidence while active harm continues. Document the reason and collect remaining evidence once impact is bounded.

For security incidents, follow chain-of-custody and access rules per organizational procedure. Never edit or wipe original logs just to make dashboards look clean.

## 17. Authority, approvals, and emergency actions

Runbooks must specify which actions on-call engineers can take autonomously versus which require Service Owner, Incident Commander, or Security Owner approval.

Reference matrix:

| Action | Applicable authority | Controls |
|---|---|---|
| Drain a stateless instance | On-call per runbook | Verify capacity and health |
| Temporarily lower worker concurrency | On-call/Service Owner | Monitor backlog and deadlines |
| Toggle a prepared feature flag | Authorized on-call | Audit, scope, and rollback path |
| Shift regional traffic | Incident Commander/Service Owner | Check capacity and consistency |
| Enable read-only mode | Service Owner/Incident Commander | Assess business impact and notify |
| Revoke suspected compromised credential | Security Owner or emergency delegate | Rotate, check dependencies, audit |
| Delete data/messages | Special approval workflow | Preserve evidence, backups, reconciliation |

Emergency authorities must be pre-defined, minimally scoped, and audited. Do not stall waiting for approvals while impact spreads if policy grants authority to the Incident Commander or on-call.

If an action exceeds authority, keep systems safe within permitted bounds and escalate to the proper approver. Never share personal credentials or use shared accounts to bypass controls.

## 18. Evaluating risks of the mitigation itself

Every temporary measure introduces its own risks. Before applying, evaluate:

- Impact on users outside the incident scope.
- Remaining system capacity and failure modes.
- In-flight data or transactions.
- Version and schema compatibility.
- Ability to recover once the measure is removed.
- Monitoring signals that may become suppressed or lost.
- Downstream systems needing synchronized config updates.
- Risk of automation reverting changes or creating inconsistent state.

For instance, stopping a consumer protects the database yet lets queue backlogs exceed retention. Shifting traffic to another region may overload it. Enabling read-only mode prevents bad writes yet triggers client retry storms unless proper error codes return.

Select measures based on total system impact, not localized relief for one failing component.

## 19. Executing and verifying mitigation step by step

Avoid stacking multiple large changes simultaneously unless required, since it becomes impossible to tell which action helped or caused side effects.

Controlled cycle:

1. Record baseline state and metrics.
2. Specify action, scope, owner, and approver.
3. Verify preconditions and rollback path.
4. Apply the smallest viable change.
5. Verify configuration and runtime state.
6. Monitor SLIs, business metrics, dependencies, and error rates.
7. Compare results against success criteria.
8. Continue, adjust, or roll back the measure.
9. Log decisions and update the incident timeline.

If metrics do not improve within the defined observation window, do not blindly escalate the same measure further. Re-evaluate hypotheses and escalate if needed.

## 20. Managing temporary measures as time-bound changes

Each mitigation needs a record so it is not forgotten after incident closure:

| Field | Content |
|---|---|
| Incident ID | Related incident |
| Action ID | Mitigation identifier |
| Scope | Service, region, workload, tenant, or feature |
| Reason | Rationale and targeted impact |
| Owner | Accountable person/team |
| Approved by | Policy-designated approver |
| Started at | Start timestamp |
| Review at | Mandatory reassessment timestamp |
| Expiry / target removal | Expected removal time or condition |
| Success criteria | Signals proving effectiveness |
| Residual risk | Remaining risk |
| Rollback/removal plan | How to remove or revert the measure |
| Permanent fix reference | Ticket/change addressing root cause |

Never leave mitigations active indefinitely. If removal must wait, the owner renews with rationale, reassesses risk, and secures policy approval.

## 21. Communicating with customers and stakeholders

Incident notices should explain impact and ongoing actions in plain language:

- Which services or functions are affected.
- Which customer groups or regions are confirmed affected.
- Symptoms users may encounter.
- Safe workarounds if available.
- Mitigations currently applied.
- Remaining side effects or limitations.
- Next update time.

Never publish unverified causes or sensitive security details. If mitigation disables a feature, state clearly which functionality is restricted and how customers can check transaction status.

Internally, notify on-call, service owners, dependency owners, security, support desks, and vendors per scope. One canonical incident record should hold the timeline, decisions, and owners so teams do not work off conflicting details.

## 22. Conditions for removing containment and mitigation

Do not lift measures merely because alerts stopped firing or one dashboard turned green. Verify the root cause and system state first.

Removal conditions may include:

- Permanent fix deployed or root cause eliminated.
- Tests and canaries confirm correct behavior.
- SLIs and business metrics stable across an observation window.
- Data reconciled with no unresolved corruption.
- Dependencies and capacity ready.
- Old credentials/sessions revoked or expired.
- Backlogs cleared or replay plan underway.
- Owner and approver agree to lift per policy.
- Phased removal plan and ability to re-enable mitigation exist.

Lift restrictions gradually in small increments, observing after each step. For instance, step up worker concurrency gradually; enable feature flags for a small cohort first; shift partial traffic after verifying replication.

If symptoms return, reapply prepared containment and reassess. Never treat one smooth removal step as proof of permanent stability.

## 23. Example: mitigating payment dependency degradation

A payment provider starts timing out and transaction success rates drop. Retries across multiple services push request rates past provider capacity.

The team can execute:

1. Incident Commander confirms scope and assigns a payment flow owner.
2. Reduce retries per policy, enable backoff, and cap concurrency.
3. Open circuit breakers on operations unable to complete safely.
4. Retain requests with idempotency keys in pending state for later lookup.
5. Pause non-urgent batch reconciliation if it adds load to the provider.
6. Show pending/processing transaction status instead of false success.
7. Contact the provider via support channels with sanitized request references.
8. Monitor success rates, timeouts, pending transactions, and duplicate rates.
9. Once the provider recovers, verify transaction state before retrying.
10. Resolve unknown transactions via reconciliation.

This reduces load and prevents double charges, though it does not resolve transactions already in unknown state. Permanent fixes may require tuning timeouts/retries or updating adapters; recovery requires reconciling provider state.

## 24. Example: isolating a consumer writing corrupted data

A new consumer version misparses an event schema and updates order states inaccurately.

Response plan:

1. Pause the consumer group or isolate routing for the affected event type.
2. Retain messages and offsets; never purge the queue.
3. Identify consumer version, schema version, and affected time window.
4. Pause related writers if continued writes widen corruption.
5. Reconcile event sources, audit records, and committed data.
6. Quarantine bad messages to a replayable dead-letter queue per policy.
7. Deploy the fixed consumer and test on representative data.
8. Replay incrementally with idempotency while watching business invariants.
9. Verify data integrity before resuming full consumer traffic.

Never simply roll back the binary if messages were processed under the new schema or the database already holds invalid states. A repair/replay and verification plan is mandatory.

## 25. Example: handling suspected compromised credentials

A service account token appears in anomalous access logs. The team must limit token exposure during investigation:

1. Security Owner/Incident Commander identifies principal, scope, and dependent workloads.
2. Collect audit events and request metadata per evidence procedures.
3. Revoke or rotate the token under emergency credential procedures.
4. Issue replacement credentials via secret manager and update authorized workloads.
5. Verify workloads operate normally with new credentials.
6. Inspect remaining valid sessions or derived tokens and revoke per policy.
7. Monitor audit logs for continued anomalous activity.
8. Assess which data or resources may have been accessed.
9. Keep the incident open until scope and next steps are confirmed.

If rotation disrupts dependencies, prioritize based on risk assessed by the Security Owner. Never delay revoking an actively abused credential just to keep every feature running.

## 26. Common mistakes

- **Waiting for a permanent fix before acting:** impact keeps spreading during investigation.
- **Isolating too broadly:** one faulty component takes down the entire service.
- **Isolating too narrowly:** shared credentials or data remain exposed.
- **Ignoring post-failover capacity:** the receiving region becomes the next bottleneck.
- **Retrying continuously on dependency failure:** triggers retry storms and worsens outages.
- **Purging queues to cut backlogs:** loses transactions or replayable evidence.
- **Flipping feature flags without checking in-flight operations:** side effects keep firing after toggle.
- **Switching to read-only without telling clients:** clients retry or assume writes succeeded.
- **Rotating secrets out of order:** valid workloads disconnect or old credentials stay valid.
- **Failing to preserve evidence:** makes root cause and impact scoping harder.
- **No expiry on mitigations:** temporary measures harden into permanent config.
- **Removing mitigations too early:** symptoms return under load.
- **No accountable owner:** nobody reviews or removes the measure.
- **Marking incidents resolved right after mitigation:** root cause and action items remain unaddressed.

## 27. Incorporating containment and mitigation into Operational Readiness Review

ORR must confirm the service has impact-limiting options for key failure modes and on-call staff know how to execute them.

| Review domain | Question to answer | Suitable evidence |
|---|---|---|
| Failure scenarios | Are scenarios needing containment identified? | Risk register, dependency map, incident scenarios |
| Blast radius | Can workload, tenant, region, and data scopes be identified? | Runtime inventory and impact map |
| Available controls | Can teams drain, rate-limit, pause, read-only, fail over, or revoke? | Runbooks, feature flags/configs, permissions |
| Safety | Do actions have preconditions, bounds, and rollback paths? | Change records, test results, approval matrices |
| Data integrity | Are transactions, messages, checkpoints, and evidence protected? | Reconciliation plans, backups, audit trails |
| Security | How are credential compromise and access containment handled? | Emergency rotation procedures and access audits |
| Observability | Can teams verify mitigation effectiveness? | SLI dashboards, business metrics, logs, traces |
| Ownership | Who decides and who tracks temporary measures? | Incident RACI, on-call roster, action owners |
| Expiry/removal | Are review dates, expiries, and removal criteria defined? | Mitigation records and expiry reminders |
| Communication | How are customers and dependency owners notified? | Status templates and contact trees |
| Exercises | Has the team rehearsed containment? | Tabletops, game days, exercise findings |

Before review, the Service Owner should prepare runbooks for at least major failure modes—such as dependency outage, bad release, queue poison messages, or credential compromise. Demonstrate that authorized operators can execute actions, verify outcomes, and avoid destroying recoverable data.

If a measure is not yet automated or tested, document its limits, who can run it, execution time, and residual risk. Never treat an untested command written in a doc as proof of readiness.

## 28. Containment and mitigation readiness checklist

1. Failure modes and mitigation objectives are defined.
2. Blast radius across services, workloads, regions, tenants, data, and dependencies is described.
3. Containment/mitigation measures have minimal scope and clear owners.
4. Preconditions, execution authority, and approval paths are explicit.
5. Effectiveness is verifiable via runtime state and telemetry.
6. Side effects on capacity, backlogs, data consistency, and other users are assessed.
7. Plans protect transactions, messages, checkpoints, and evidence.
8. Retries, rate limits, circuit breakers, and queue controls have tested limits.
9. Degraded/read-only modes and feature flags have clear business semantics.
10. Credential rotation/revocation specifies order, owners, and dependency validation.
11. Failovers verify capacity, replication, fencing, and failback.
12. Mitigation records include reason, incident ID, owner, approval, start time, and review/expiry.
13. Stop conditions, rollbacks, and escalation triggers exist if side effects occur.
14. Separate plans exist for permanent fixes and recovery.
15. Removal criteria for mitigations are defined and verifiable.
16. Actions, decisions, and evidence are logged in the incident timeline/audit trail.
17. On-call staff have rehearsed critical scenarios and know their authority limits.
18. ORR records gaps, residual risks, and risk acceptances.

Preparing containment and mitigation before incidents happen lets teams limit damage while permanent fixes are developed. When scope is bounded, data and evidence are protected, actions have owners, and removal criteria are clear, operations teams can preserve safe service paths, investigate root causes, and restore production in verified steps.

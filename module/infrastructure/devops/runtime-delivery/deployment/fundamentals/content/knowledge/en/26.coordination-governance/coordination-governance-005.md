# Change Windows and Multi-Team Coordination

A deployment change might take only a few minutes to update a single service, yet its impact frequently extends beyond the team owning that service. A new API may depend on a database migration, gateway routing, secret rotation, message queue consumers, networking, security, or external partners. If teams apply changes out of sync, the system can enter a state where individual components are updated while the overall business flow breaks.

A change window establishes an agreed timeframe for executing changes that affect an environment. Multi-team coordination ensures every stakeholder understands the scope, order, responsibilities, start conditions, failure handling, and post-completion verification. A well-managed change window reduces conflicts and surprises while still permitting emergencies through a controlled exception workflow.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, change window governance connects release plans with cross-team dependencies, readiness reviews, rollouts, rollbacks, and post-release verification. The aim is to ensure changes execute at the right time, by the right people, in the right order, and with full traceability.

## 1. What is a change window?

A change window is an agreed period reserved for executing a change or group of changes in a controlled environment. A window may be defined by:

- Start and end timestamps.
- Affected environments, regions, clusters, or systems.
- Permitted change types.
- Responsible teams and approvers.
- Pre-start readiness conditions.
- Conditions to halt, roll back, or escalate into incident handling.
- Post-change verification period.

A change window does not automatically imply downtime. Many deployments proceed while the service continues serving live traffic, such as rolling updates or canaries. The window defines when teams are authorized to make changes and coordinate, not that the service must go offline.

### Distinguishing governance timeframes

| Term | Meaning |
| --- | --- |
| Change window | Agreed timeframe reserved for a change or group of changes |
| Maintenance window | Timeframe reserved for maintenance; may involve planned downtime or service degradation |
| Deployment window | Timeframe for executing artifact/configuration deployment |
| Freeze period | Period restricting changes to reduce risk, typically before/after major events |
| Observation window | Post-change monitoring period to verify stability |
| Blackout period | Period during which certain change types are prohibited by policy |

Timeframes can overlap but are not interchangeable. For instance, a release may have a 30-minute deployment window followed by a 60-minute observation window, both inside a broader change window. A maintenance window applies when service disruption is required.

## 2. Why are change windows needed?

Not every change needs heavy approval ceremonies. However, when a change can affect multiple systems or teams, agreeing on timing and ownership helps:

- Prevent multiple teams from modifying the same dependency or resource simultaneously.
- Ensure dependent steps run in the correct order.
- Avoid deploying during periods lacking on-call staff or authorized operators.
- Coordinate around batch jobs, reconciliation, backups, traffic peaks, and business operations.
- Reduce conflicts with freezes, infrastructure maintenance, or other releases.
- Give partners and support teams advance notice of potential impacts.
- Reserve sufficient time for verification and recovery if outcomes fail.

A change window should reflect actual risk and scope. An internal documentation change may only need standard review; changes to a shared gateway, database schema, or multi-region certificates require broader coordination.

## 3. Mapping scope and dependencies before scheduling

Before selecting a window, determine which components the change touches and which components depend on it.

For example, deploying a new orders API version might require:

- Application team updating the service.
- Database team adding a column or index.
- Platform team updating workload policies.
- Networking team updating routes or gateways.
- Security team granting workload identity permissions.
- Data platform team updating event consumers.
- Support team preparing user guidance if impact is possible.

A dependency map should record:

| Component/team | Dependency or change | Owner | Order/condition |
| --- | --- | --- | --- |
| Database | Expand schema before new app | Database owner | Completed and verified prior to rollout |
| Security | Provision workload identity | Security/platform owner | Credentials and policies ready |
| Orders API | Deploy new artifact | Service owner | Starts only after prerequisites |
| Gateway | Update routes/weights | Network owner | Coordinated with canary |
| Event consumer | Support new schema | Data owner | Compatible before producer switches |
| Support | Prepare notices | Support lead | Ready prior to production window |

Do not list only team names. Specify exact resources, accountable individuals, inputs, outputs, and completion criteria for each part. A dependency lacking an owner or confirmed schedule is an unresolved risk.

### Hard vs. soft dependencies

- **Hard dependency:** a downstream step cannot start until the upstream step passes. For example, a workload needs a secret reference to exist before startup.
- **Soft dependency:** steps can proceed in parallel but require coordination to avoid conflicts. For example, support prepares notices while engineering runs staging tests.

Marking both clearly improves scheduling efficiency and avoids unnecessary wait gaps.

## 4. Multi-team scheduling on a shared change calendar

When multiple teams share clusters, databases, gateways, or platform services, independent scheduling causes collisions. A shared change calendar provides visibility into:

- Scheduled releases.
- Maintenance and blackout periods.
- Backups, restore drills, and critical batch jobs.
- Infrastructure or security changes.
- Seasonal or business-event freezes.
- Windows requiring the same specialist or operator.
- Observation and rollback reserve buffers.

Calendars must show explicit time zones. When teams span multiple regions, store standard UTC timestamps and display local times for participants. Never write "10 AM" without a time zone.

### Avoiding overlapping schedules

Two changes can collide even when touching different applications if they share:

- A database cluster or connection pool.
- A gateway, load balancer, or certificate.
- A Kubernetes node pool or quota.
- A queue/topic or event schema.
- A pipeline runner, registry, or secret manager.
- A single approver or on-call specialist.

Calendars should capture resource and dependency metadata, not just application names. Tagging by cluster, region, database, shared service, or change category helps detect conflicts early.

## 5. Selecting timing based on risk and business operations

Low-traffic hours are not always the safest window. Late night may have fewer end users yet also fewer support staff; end-of-day batch jobs may be running; a partner system might run reconciliation exclusively during those hours.

When choosing a window, weigh:

- Traffic volume and hourly/daily usage patterns.
- Batch jobs, settlements, backups, and scheduled jobs.
- Peak days, campaigns, financial close, or business events.
- Cloud/provider/partner maintenance schedules.
- Availability of authorized operators and escalation contacts.
- Time required to roll back or roll forward.
- Observation time sufficient to catch errors.
- Compliance rules, change policies, and customer commitments.

Never pick a window shorter than execution time plus verification time and recovery contingency. If rollout takes 20 minutes, post-deploy checks take 30 minutes, and rollback requires 15 minutes, the plan must allocate time for all of these plus a sensible buffer.

## 6. Change classification and approval levels

Changes can be categorized by risk to apply proportionate governance:

| Change type | Characteristics | Suggested governance |
| --- | --- | --- |
| Standard | Repeatable, low risk, standardized workflow | Pre-approved, routine schedule, or automated |
| Normal | Scope and risk require evaluation | Dependency, readiness, and approval review |
| High-risk | Wide blast radius, critical data or dependencies | Cross-team review, recovery plan, incident/change lead |
| Emergency | Immediate action to mitigate incident or severe risk | Emergency approval, documented rationale, mandatory post-review |

Category names vary across organizations. What matters is clear, consistent criteria. Never label a change standard simply because the team has done it often if its impact or dependencies changed.

### Risk-based approvals

Approvals should focus on key questions:

- What problem does the change solve?
- Are impacts and dependencies identified?
- Are tests and readiness evidence sufficient?
- Does the window fit business operations?
- Who executes and who monitors?
- What are the stop conditions and recovery plans?
- Are time and staffing sufficient for post-change verification?

An approval meeting does not replace technical preparation. Documentation and evidence should be shared beforehand so reviewers can assess them prior to the window.

## 7. RACI and decision authority

RACI clarifies who executes, who holds ultimate accountability, who is consulted, and who is informed.

- **R – Responsible:** directly executes the work.
- **A – Accountable:** holds ultimate accountability and decision authority.
- **C – Consulted:** provides input or domain expertise.
- **I – Informed:** notified of progress and outcomes.

Example:

| Activity | Service owner | Platform | Database | Security | Incident/change lead |
| --- | --- | --- | --- | --- | --- |
| Prepare artifact and tests | A/R | C | I | C | I |
| Confirm schema migration | C | I | A/R | I | I |
| Confirm cluster readiness | C | A/R | I | C | I |
| Review identity/policy | C | C | I | A/R | I |
| Coordinate change window | R | C | C | C | A |
| Decide halt/rollback | R | R | C | C | A |
| Verify business flows | A/R | C | C | I | I |

This RACI is illustrative; each change must define real roles. Avoid assigning multiple A's to a single decision, because disagreements will leave unclear who has final sign-off.

## 8. Readiness review before the change window

A readiness review confirms required conditions are met before starting. It is an evidence check, not a rubber-stamp checkbox exercise.

### Technical readiness

- Artifact digest, source revision, and release manifest verified.
- Tests, scans, and policy gates pass per requirements.
- Config revision and secret references match the target environment.
- Database migrations sequenced, compatible, and tested.
- Dependencies and external endpoints ready.
- Platform capacity, quotas, and health sufficient for rollout.
- Monitoring, dashboards, and alerts in place.
- Smoke tests and post-deployment verification prepared.

### Operational readiness

- Step owners confirmed participation.
- Change record and approvals valid.
- Shared change calendar free of unresolved conflicts.
- Communication channels and escalation paths agreed.
- Runbooks and rollback/roll-forward plans accessible.
- Authorized operators and observers ready.
- Window allows enough time for deployment, verification, and recovery.

If a mandatory condition fails, decide to postpone, narrow scope, or obtain authorized exception approval. Never quietly skip a prerequisite and proceed as if readiness passed.

## 9. Sequencing changes and synchronization points

When multiple teams execute, specify step order and handoff criteria. Example sequence:

1. Confirm database backup/recovery point if required by data changes.
2. Expand schema so old versions remain compatible.
3. Provision permissions and secret references.
4. Deploy new workload to canary or staging.
5. Verify health, contracts, and business flows.
6. Update gateway/traffic per plan.
7. Expand rollout.
8. Switch consumers or producers in compatibility order.
9. Verify full end-to-end flow and update release record.
10. Close execution window and enter observation window.

Actual sequence depends on architecture. In some changes, gateway routes must be prepared before workloads; in others, workloads must be ready before traffic shifts. Dependency maps must make this explicit.

~~~mermaid
flowchart TD
    A["Propose change and define scope"] --> B["Build dependency map and assign owners"]
    B --> C["Schedule on shared change calendar"]
    C --> D["Readiness review"]
    D --> E{"Prerequisites and approvals met?"}
    E -- "No" --> F["Postpone or narrow scope"]
    E -- "Yes" --> G["Open change window and coordinate teams"]
    G --> H["Execute in sequence with handoffs"]
    H --> I["Monitor guardrails and verify"]
    I --> J{"Results pass?"}
    J -- "Yes" --> K["Close change and observe"]
    J -- "No" --> L["Hold / rollback / roll-forward"]
    L --> I
~~~

### Synchronization points (handoffs)

Each inter-team handoff must confirm:

- Which condition did the preceding step satisfy?
- Where is the evidence located?
- Which resources or permissions changed?
- When may the next step start?
- Who takes accountability in the next phase?

Avoid simply saying "done" without naming the step, environment, and evidence. Clear handoffs prevent downstream teams from starting on false assumptions.

## 10. Freeze periods and emergency exceptions

Freeze periods commonly precede major business events, financial closes, or active system incidents. Their goal is to curb unnecessary changes during high-risk timeframes.

Freezes must define:

- Restricted services, environments, and change types.
- Start and end timestamps.
- Policy-exempt changes.
- Who holds exception approval authority.
- How exceptions are logged and reviewed post-facto.

Never use freezes to block urgent fixes that reduce security risk or restore service. Emergency changes require narrow scope, proper approval, close monitoring, and post-execution review.

An exception must state the rationale, risk of not acting, risk of acting, accountable owner, time bound, and recovery plan. Once the emergency passes, update the change record and complete the required review.

## 11. Coordinating during deployment

During the change window, maintain a shared coordination channel and clear status visibility:

- Current step in the window.
- Which team is acting.
- Completed or blocked steps.
- Current traffic and SLIs.
- Active hold, continue, or rollback decisions.
- Next scheduled status update.

The coordinator should require teams to report updates in a consistent format: action, target, result, evidence, next step. This lets other teams understand status without reading raw technical logs.

### No unannounced out-of-plan edits

If a need arises to tweak configs or alter targets mid-window, pause at a safe point and assess impact. Out-of-plan changes can invalidate approvals or rollback plans. If additions are required, record them in the change record and get authorization before continuing—except for urgent containment under incident procedures.

## 12. Handling conflicts and delayed dependencies

One team may be unready even though others are prepared. Do not let teams independently decide to push ahead or wait without a unified decision.

Options:

- **Postpone:** reschedule the entire change window if a hard prerequisite fails.
- **Reduce scope:** deploy only independent components that meet criteria.
- **Resequence:** reorder steps if dependencies allow and re-evaluation passes.
- **Feature flag:** deploy code while keeping new capabilities off.
- **Decouple:** use adapters or compatibility layers to avoid simultaneous cutovers.
- **Emergency exception:** only when benefits and risks are weighed by an authorized decision-maker.

Never pressure a team to proceed before they confirm readiness. For mandatory dependencies, stopping early is almost always cheaper than recovering from a half-applied failure.

## 13. Rollback plans require cross-team ownership

Rollbacks often involve more teams than forward deployments:

- Service owner restores artifacts/configs.
- Platform team restores routing or workload policies.
- Database owner assesses migrations and compatibility.
- Security verifies credentials/policies did not drift.
- Data/consumer teams handle emitted messages or events.
- Operations verifies traffic, health, and SLIs.

A rollback plan must specify:

- Halt/rollback triggers.
- Authorized decision-maker.
- Action sequence.
- Pre-change state and target artifacts/configs to restore.
- Side effects requiring compensation or reconciliation.
- Post-rollback verification criteria.
- Stakeholder notification plan.

Do not assume reverting code undoes database migrations or external transactions. For irreversible steps, prepare roll-forward, compensation, or manual recovery plans.

## 14. Observation windows and post-change verification

Once deployment steps finish, reserve time in the change window to verify:

- Workloads run the expected artifact digest.
- Config revisions and secret references match.
- Readiness, health, and rollout status pass.
- Traffic routes to expected versions and regions.
- Error rate, latency, and saturation stay within thresholds.
- User journeys or safe smoke tests pass.
- Databases, queues, and dependencies show no abnormal backlogs or errors.
- Participating teams confirm functionality within their scope.

Observation windows should fit business cycles. A service with hourly batch jobs or end-of-day settlement may need longer post-deploy observation than a simple read API. Ending the deployment window does not end monitoring accountability.

## 15. Communication and notifications

Change notices should go out early enough for affected teams to prepare. Minimum contents:

- Goal and scope of change.
- Environments, regions, services, and dependencies.
- Change ID, release ID, and timing with time zones.
- Expected impact, any downtime, and workarounds.
- Participating teams and owners.
- Start, stop, and rollback criteria.
- Coordination channel and escalation path.
- Next update timestamp.

During execution, send updates at step transitions, delays, newly emerging risks, and completion. Upon closure, announce the outcome, service status, and any open follow-ups.

Do not send a "deployment done" notice right after an apply step finishes. Distinguish between deployed, rollout healthy, user journey verified, and change closed.

## 16. Example multi-team change plan for orders API

An orders API release needs a new database field, a workload update, and a gateway route change.

| UTC time | Team | Task | Handoff criterion |
| --- | --- | --- | --- |
| 08:30 | Change lead | Readiness review and open bridge | All owners confirm |
| 08:40 | Database | Expand schema | Migration succeeds; old code remains compatible |
| 08:50 | Security/Platform | Confirm workload identity and policies | Identity tests pass |
| 09:00 | Service | Deploy canary with approved digest | Pods Ready, release ID matches |
| 09:10 | Network | Shift 5% traffic | Gateway routes and metrics confirmed |
| 09:25 | Service/QA | Smoke and contract tests | Safe user journey passes |
| 09:40 | Change lead | Expansion decision | SLIs within guardrails, sufficient sample |
| 09:50 | Service/Platform | Expand rollout | Traffic and health stable |
| 10:10 | Owners | Verify and update records | Each team confirms its scope |
| 10:20 | Change lead | Close window, start observation | Follow-ups and on-call clear |

If the database migration fails at 08:40, the change lead blocks the service canary because it is a hard prerequisite. If the gateway team is delayed while existing routes still serve cleanly, the team may hold the workload deployed without opening traffic, provided the plan verified that state is safe.

## 17. Sample change record

~~~yaml
change:
  id: CHG-2026-041
  title: "Deploy orders API release 021"
  environment: production
  window:
    start: "2026-12-02T08:30:00Z"
    end: "2026-12-02T10:30:00Z"
    timezoneDisplay: "Asia/Ho_Chi_Minh"
  release:
    id: orders-api-prod-021
    artifactDigest: sha256:4d3f...full-digest
    configRevision: 8f31a2c
  owners:
    changeLead: change-manager
    service: orders-owner
    database: database-owner
    platform: platform-owner
    network: network-owner
  dependencies:
    - id: expand-orders-schema
      owner: database-owner
      requiredBefore: deploy-canary
    - id: workload-identity
      owner: platform-owner
      requiredBefore: deploy-canary
  controls:
    readinessReview: approved
    changeFreezeException: false
    rollbackPlan: runbooks/orders-api-rollback
  verification:
    - rollout-healthy
    - public-route-smoke-test
    - order-read-journey
    - sli-guardrails
  communication:
    bridge: change-CHG-2026-041
    nextUpdate: "2026-12-02T08:45:00Z"
~~~

This structure is illustrative. Field names, timestamp formats, and statuses must match the organization's change management system. Approvals must bind to identities and evidence; never store secrets or tokens in change records.

## 18. Common mistakes

**Choosing windows solely by low traffic:** can collide with batch jobs, thin on-call staffing, or unsupported partner hours. Weigh business schedules and staffing alongside traffic.

**Skipping dependency mapping:** one team starts before prerequisites are ready. Define owners, order, and handoff criteria.

**Using separate team calendars:** shared resource changes easily collide. Use a shared calendar and tag resources.

**Omitting time zones:** distributed teams misread timestamps. Store UTC and display local times clearly.

**Approving without readiness review:** approval cannot substitute for artifact, test, config, dependency, and rollback evidence.

**Reserving zero post-deploy verification time:** deployment consumes the whole window leaving no time to catch bugs. Budget observation and rollback reserves.

**Multiple decision-makers without one accountable owner:** during failures, nobody knows who finalizes hold or rollback. Use RACI with a single accountable owner per decision.

**Letting one team make unannounced out-of-plan edits:** invalidates approvals and dependencies. Update the change record and re-evaluate before proceeding.

**Closing the change immediately after apply:** fails to prove workloads and user journeys actually work. Verify health, traffic, SLIs, and business outcomes.

**Uncoordinated rollback:** teams revert parts in the wrong sequence. Prepare rollback owners and sequencing upfront.

## 19. Multi-team change window governance checklist

- [ ] Change has ID, goal, scope, environment, and risk level.
- [ ] Dependency map identifies resources, owners, prerequisites, and handoffs.
- [ ] Shared change calendar checked for conflicts.
- [ ] Window uses UTC timestamps and explicit display time zone.
- [ ] Timing fits traffic, batches, freezes, and business activity.
- [ ] Participating teams have clear owners and RACI.
- [ ] Artifact digest, config revision, and release manifest ready.
- [ ] Readiness review includes technical and operational evidence.
- [ ] Approvals are valid and bound to the right release/target.
- [ ] Change order and synchronization points are documented.
- [ ] Coordination channel, escalation path, and update cadence agreed.
- [ ] Change freeze and emergency exception workflows defined.
- [ ] Rollback/roll-forward plan has owners, triggers, and sequence.
- [ ] Post-deployment observation window and guardrails scheduled.
- [ ] Per-team outcomes, evidence, and follow-ups logged in change record.
- [ ] Change closes only after rollout and business flows are verified.

## Conclusion

Change windows align teams on timing and scope; dependency maps, shared calendars, RACI, and readiness reviews turn that alignment into an executable plan. During the window, a single coordination point maintains sequence, status, and clear communication; any deviation from plan must be re-evaluated. Plans must budget time for rollout, observation, and recovery. When every step carries an owner, prerequisite, evidence, and handoff condition, multiple teams can safely change a shared system with minimal conflict and full traceability.

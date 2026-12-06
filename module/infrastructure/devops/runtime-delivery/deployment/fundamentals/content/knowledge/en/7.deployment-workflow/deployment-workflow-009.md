# Recording Results and Handing Over to Operations

A deployment is truly closed only when the team can prove what changed, confirm the system's current state, and hand over necessary information to those responsible for operating it. A deploy command returning success indicates only that an automated step completed. It does not prove the application works properly, traffic shifted fully, data is compatible, or on-call operators know how to handle issues if they arise.

**Recording deployment results** means preserving evidence, states, and changes produced during a release. **Operational handover** means transferring context, monitoring responsibility, and response instructions to the person or team taking over the system post-deployment. Both activities must be built directly into the release workflow rather than assembled only after an incident occurs.

## 1. Why record results and hand over after deployment?

A deployment record serves multiple roles: release engineers need to confirm the pipeline; on-call operators need status and response instructions; development teams need artifact and change traceability; service managers need release criteria confirmation; support teams need to know whether user-facing changes occurred.

Complete recording and handover enable:

- **Traceability:** identifying the commit, artifact, configuration, environment, and deployment revision that produced the current state.
- **Verification:** preserving pre-, during-, and post-rollout check results with timestamps and evidence sources.
- **Anomaly detection:** comparing metrics, logs, error rates, and business signals before and after deployment.
- **Coordination:** letting recipients know who executed, who owns the service, and who to contact if issues arise.
- **Recovery:** holding the details needed to stop a rollout, roll back, or run a prepared remediation plan.
- **Auditing and improvement:** keeping a history of changes, approvals, exceptions, and lessons to refine future releases.

Not every deployment needs a long report. The goal is capturing verifiable data in a place accountable stakeholders can find, following a consistent structure.

## 2. Minimum contents of a deployment record

Every deployment should carry a unique identifier, such as a deployment ID or release ID. This record ties together pipeline steps and lets teams retrieve related evidence.

Fields commonly needed:

| Category | Information to record |
|---|---|
| Identification | Deployment ID, service name, release version, environment, and deployment region |
| Change source | Commit/tag, pull request or change request, requester, and change purpose |
| Artifact | Artifact name, version, registry/repository, and deployed digest or checksum |
| Configuration | Config revision, key feature flags, and secret references; never secret values |
| Timing | Start/end timestamps, duration, maintenance window, and key rollout milestones |
| Execution | Pipeline/run ID, tool or workflow, executor, and process approvers |
| Scope | Cluster, region, namespace, host group, tenant, or affected user segment |
| Outcome | Status, counts of succeeded/failed updated instances, completed steps, and exceptions |
| Verification | Health checks, smoke tests, business tests, metrics, and links to logs/traces/dashboards |
| Recovery | Prior artifact/revision, rollback plan, data status, and recovery triggers |
| Handover | Recipient person/group, handover time, contacts, hypercare duration, and open items |

Records must clearly distinguish actual values from planned values. For example, do not record “all updated” if only 8 of 10 new replicas are ready. Do not record “rollback ready” without identifying the previous artifact or verifying data compatibility.

## 3. Recording status across stages

Deployment status should reflect actual progress and final outcome. Standard statuses include `Pending`, `In progress`, `Succeeded`, `Failed`, `Partially succeeded`, `Rolled back`, or `Cancelled`. Exact labels vary by tool, but definitions must remain consistent.

A typical recording flow covers:

1. **Before deployment:** initial state, planned artifact/config, approvals, stop conditions, and pre-deployment check evidence.
2. **During rollout:** timestamps of each phase, percentage or count of updated replicas, health check results, errors, and continue/stop decisions.
3. **After rollout:** actual digest/revision, ready instance counts, smoke test results, observed metrics, and start of post-release monitoring.
4. **Closure:** final status, exceptions, open follow-ups, handover recipient, and links to support docs.

If a rollout fails midway, the record must preserve the partial status and describe which mixed versions are running. On rollback, create a recovery event or deployment record linked to the failing deployment and record post-recovery state.

For instance, a rollout updates 10 replicas, yet only 7 reach readiness while 3 fail image pull. The outcome must be logged as `Partially succeeded` or equivalent, noting 7 updated replicas, 3 un-updated replicas, and the versions actually present. A non-zero pipeline exit code alone does not describe system state.

## 4. Post-deployment verification evidence

Verification results should map to criteria defined before release. A check is meaningful only when you know what it measured, where it ran, when it ran, and what outcome was expected.

Common evidence categories:

- **Platform status:** workloads created, instances/Pods in desired state, no abnormal restarts, resources within limits.
- **Health and readiness:** health endpoints return valid results; new instances receive traffic only once ready.
- **Smoke tests:** critical paths such as login, data reads, or creating a test object work under safe scenarios.
- **Business tests:** primary operations produce accurate outputs, persist data, and downstream integrations respond properly.
- **Metrics:** request rate, latency, error rate, saturation, queue lag, or business metrics remain within thresholds.
- **Logs and traces:** no new severe errors appear; traces show requests traversing expected components.
- **Data checks:** migrations complete, schemas are compatible, and record counts or invariants are confirmed when data changes.

Example verification table:

| Check | Pass condition | Evidence to store |
|---|---|---|
| Replica readiness | 10/10 replicas ready | Workload status and check timestamp |
| API smoke tests | Critical endpoints return expected results | Test run ID and per-case results |
| Error rate | Within release threshold | Dashboard/metric query over observation window |
| Latency | P95 within service limits | Dashboard and measurement time range |
| Migration | Schema version and invariants correct | Migration run ID, logs, and validation result |
| Background jobs | Key jobs run and complete properly | Execution ID and job status |

Do not rely on a single dashboard screenshot taken at one instant to declare stability. Observe across a window fitting the service's traffic and characteristics. With low traffic or scheduled jobs, verification duration must span meaningful signals.

## 5. Distinguish technical status from business outcome

A deployment can succeed technically while failing business expectations. For example, Pods are running and readiness returns `200`, yet the app cannot send email, fails to process messages, or miscalculates totals. Conversely, a non-critical check may fail while core functionality works; assess actual impact instead of marking a blanket pass.

Record separately:

- **Deployment status:** how far the pipeline and platform applied the artifact/config.
- **Runtime health:** whether instances start, pass readiness, and serve stably.
- **Business verification:** whether critical business flows produce accurate outcomes.
- **Release decision:** continue monitoring, close release, stop rollout, roll back, or open an incident.

If a mandatory criterion fails, do not mark the release complete merely because deployment steps finished. If an optional check fails, record the rationale for accepting it, impact scope, decision-maker, and open remediation tasks.

## 6. Handing over to operations

Recipients must understand what changed, current system status, what to watch, and how to act if bad signals appear. Handover can happen via a release record, ticket, changelog, runbook, or short sync depending on risk level.

A useful handover package includes:

- **Change summary:** which features, components, or behaviors changed, and any user or integration impact.
- **Current state:** artifact/config revisions, environment, region, replica counts, and verification results.
- **What to monitor:** dashboards, alerts, metrics, log queries, and hypercare duration.
- **Response guide:** relevant runbooks, anomaly symptoms, initial triage steps, and escalation rules.
- **Recovery plan:** previous version, how to trigger rollback/roll-forward, data limits, and dependency caveats.
- **Open items:** unresolved alerts, pending checks, due dates, owners, and priority levels.
- **Contacts:** development team, release owner, on-call operations, and decision-makers authorized to halt or recover.

Handover is more than dropping a link. Recipients must know which link is the source of truth, which document reflects real procedures, and who to contact if details are incomplete. For high-risk changes, confirm the on-call responder has acknowledged handover and understands escalation criteria.

## 7. Runbooks and post-release troubleshooting guides

A runbook documents operational steps for a specific scenario. A post-deployment runbook must be specific enough for on-call staff to act without guessing.

A good runbook typically covers:

1. **Scope:** service, environment, version, and applicable scenarios.
2. **Symptoms:** which alerts, metrics, or logs signal a problem.
3. **Initial checks:** dashboards, endpoints, status commands, and log queries to run.
4. **Decision rules:** when to keep observing, halt rollout, shift traffic, or open an incident.
5. **Authorized actions:** restart, scale, roll back, or invoke incident response, along with required permissions.
6. **Post-action verification:** re-checking health, traffic, data, and business signals.
7. **Escalation:** people/teams to contact, official channels, and required context to share.

Commands and examples in runbooks must match real environments and permissions. Never put credentials in documentation or instruct responders to run destructive data commands without confirmation steps. If an action requires admin privileges or emergency approval, state that process explicitly.

## 8. Hypercare monitoring and release closure criteria

After rollout finishes, services often enter a period of heightened monitoring (hypercare). Duration depends on risk, traffic, change complexity, and operational cycles. A minor static UI tweak may need little time; a database or payment flow change may need observation across multiple business cycles.

Before releasing, define:

- Critical metrics and alerts to monitor.
- What constitutes an anomaly and how long it must persist before acting.
- Who is on call and who has authority to roll back or declare an incident.
- Start and end times for hypercare.
- Closure criteria: no significant new errors, stable metrics, background jobs completed, and business checks passed.

Do not stop monitoring simply because a preset timer expired if alerts remain active or key jobs have not run yet. If a condition cannot yet be verified, record the status as monitoring or open items with an owner and deadline.

## 9. Handling exceptions, partial deployments, and incidents

When a deployment falls short of expectations, records and handovers become even more critical. Operations needs to know what mixed state the system is in, which actions already ran, and what impact may have occurred.

In failures or partial deployments:

- Halt further rollout steps if safety conditions no longer hold.
- Record the artifact/config revision of each updated instance group or region.
- Determine whether traffic is hitting new instances and how to isolate them if needed.
- Log the first error, timestamp, impact scope, and attempted mitigations.
- Assess data changes or external side effects before selecting rollback.
- Notify on-call responders, service owners, and stakeholders per incident procedures.
- After recovery, re-verify health, data, and business outcomes; link the deployment record to the incident record.

Application rollback does not always undo migrations or emitted transactions. If schemas changed, verify whether the prior version is compatible with the current schema. If emails, payments, or messages were sent, compensating actions may be required instead of merely reverting the image.

## 10. Example: completing deployment of the ordering service

Suppose `orders-api` updates from `2.4.1` to `2.5.0` in production via rolling update. The record and handover can be summarized as:

| Field | Illustrative value |
|---|---|
| Deployment ID | `prod-orders-2026-12-02-042` |
| Artifact | `orders-api:2.5.0`, verified digest |
| Config revision | `orders-api-prod-r18` |
| Scope | Production, primary cluster, 10 replicas |
| Rollout outcome | 10/10 new replicas ready |
| Verification | Order smoke tests pass; error rate and P95 within thresholds |
| Data | No schema migration in this release |
| Monitoring | `orders-api` dashboard and queue alerts for the first 30 minutes |
| Recipient | E-commerce operations team |
| Open items | Watch payment retry alerts through end of reconciliation cycle |

Operations receives the release record, dashboard links, order-error runbook, and accountable development contacts. If error rate breaches threshold or payment retries spike abnormally, on-call knows where to check, whom to contact, and when to halt or recover. Monitoring closes once metrics and business cycles verify cleanly, not simply because the rollout reported success.

## 11. Recording and handover checklist template

Use the checklist below for each release and adapt to risk level:

- [ ] Unique deployment/release ID exists and links to change request.
- [ ] Actual artifact version and digest/checksum are recorded.
- [ ] Environment, scope, config revision, and deployment timestamps are recorded.
- [ ] Per-stage statuses and any exceptions are stored.
- [ ] Health/readiness, smoke tests, and required business check results are stored.
- [ ] Metrics, logs, traces, and background jobs were checked in the observation window.
- [ ] Data/migration status and rollback limits are documented.
- [ ] Runbooks, dashboards, alerts, and recovery plans are linked.
- [ ] Handover recipient and incident contacts are assigned.
- [ ] Open items have owners, priorities, and deadlines.
- [ ] On-call acknowledged receipt when direct handover is required.
- [ ] Criteria for ending hypercare monitoring are defined.

## 12. Common mistakes

- **Recording only pipeline status:** a green pipeline does not capture full runtime state or business outcomes.
- **Marking “succeeded” on partial rollouts:** hides mixed states and misleads operators about change scope.
- **Omitting artifact digest/config revision:** makes identifying actual running content and configuration hard during investigations.
- **Attaching only dashboard screenshots:** lacks time ranges, queries, data sources, and inspectable links.
- **Handing over without owners:** open items lack accountability and get forgotten.
- **Omitting rollback limits:** on-call may pick actions incompatible with data state.
- **Ending hypercare strictly by the clock:** misses periodic jobs or business signals appearing after one cycle.
- **Putting secrets in release notes or runbooks:** exposes credentials in documentation and chat channels.
- **Not linking deployments to incidents:** makes reconstructing changes behind outages and learning from results harder.

A well-handed-over deployment tells the recipient clearly what changed, what evidence confirms the outcome, what state the system is currently in, which signals to watch, and who owns the next step. Consistent recording and confirmed handover bring releases to a clean close while producing reliable data for operations and continuous improvement.

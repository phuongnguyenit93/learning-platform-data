# Clean Up the Test Environment and Confirm Zero Unintended Impact

A game day may finish once the team meets its exercise goals, yet the environment is not necessarily back in a safe state. Fault injectors may still be active, feature flags enabled, consumers paused, traffic routed to test endpoints, alerts silenced, or temporary accounts still holding privileges. Synthetic data may linger in queues, databases, object storage, or partner systems. Simply deleting a test namespace without checking these side effects means the drill ended on the calendar while operational risks remain live.

**Cleaning up the test environment and confirming zero unintended impact** is the practice of closing out an exercise or drill through a controlled teardown workflow: reverting modified configs, handling temporary data and resources, revoking access, restoring monitoring, and verifying the service suffers no out-of-scope effects. Executors must know exactly which resources belong to the exercise, which changes were made, who approves cleanup, and what evidence proves the environment is safe.

Cleanup is not blindly deleting everything containing `test` in its name. Some resources must be kept to preserve evidence; some data requires reconciliation before deletion; some changes must roll back in sequence; and shared systems must remain untouched. A sound procedure builds an inventory by exercise ID, checks actual states, plans cleanup, executes layer by layer, verifies after each step, and closes only when the service owner signs off on recovery criteria.

This lesson belongs to the **Hands-on Exercises** chapter of module **DEVOPS_INCIDENT_MANAGEMENT**. The module develops service incident management capabilities from detection, impact triage, and Incident Command through investigation, mitigation, and recovery verification—while building emergency communications, blameless postmortems, runbook improvements, and response drills. This exercise focuses on closing out the drill, restoring baseline, and proving no unintended side effects remain.

## Exercise Objectives

After this exercise, learners will be able to:

1. Identify all resources, changes, data, and access grants created during an exercise.
2. Use exercise IDs, owners, namespaces, labels, and change records to scope cleanup accurately.
3. Distinguish stop, rollback, reset, teardown, data reconciliation, and recovery verification.
4. Sequence cleanup safely to avoid destroying evidence or introducing new side effects.
5. Halt injectors, traffic generators, and automation before tearing down infrastructure.
6. Restore routing, feature flags, network rules, scaling, consumers, and alerting.
7. Handle test data, queue messages, external test transactions, and temporary credentials.
8. Audit for orphaned resources, lingering permissions, alert silences, webhooks, and cost leaks.
9. Verify service health, business journeys, data integrity, and downstream dependencies.
10. Produce a cleanup record with evidence, owners, exceptions, and final sign-off.

## 1. Exercise Context

You are the operations team that just completed a game day for the `checkout` service in an isolated staging environment. The exercise tested response when checkout degrades and `payment-adapter` returns timeout/`unknown` states. To simulate this, the team introduced several changes:

- Created a temporary namespace and workloads labeled with the exercise ID.
- Enabled a fault injector adding latency to a test dependency.
- Ran a traffic generator using synthetic accounts.
- Enabled a feature flag scoped to a test tenant.
- Paused a consumer to simulate queue backlog.
- Generated synthetic messages and test records in the staging database.
- Silenced an alert for the drill window.
- Granted temporary roles to participants.
- Created dashboards, incident channels, and artifacts prefixed with `EXERCISE`.
- Registered a webhook pointing to a mock payment provider.

The exercise ended on schedule, and the facilitator announced stop-inject. However, the team does not yet have evidence that every change was reverted, all test messages were processed or cleared, temporary grants were revoked, and alerts are working again.

Your task is to execute cleanup per plan, verify post-cleanup state, and deliver a sign-off record to the service owner.

### 1.1. Assumed Scope

- Operate strictly in the staging/sandbox explicitly named in the exercise plan.
- All accounts, payments, orders, messages, and customer records in the drill are synthetic.
- Never execute actions against production.
- Never send real transactions to payment providers.
- Never delete evidence required for debriefs or audits.
- Every side-effecting step must reside in the approved cleanup plan.

If live conditions diverge from these assumptions, halt the lab and ask the owner to confirm scope before proceeding.

## 2. Distinguishing Exercise Close-Out Activities

These terms are often used loosely yet carry distinct meanings:

| Activity | Purpose | Example |
|---|---|---|
| Stop | Prevent the exercise from generating new activity | Stop injectors/controllers and traffic generators |
| Rollback | Revert a change to its prior state | Disable fault injection; restore prior routing config |
| Reset | Return a test component to defined baseline | Reset feature flags or test fixtures |
| Teardown | Remove resources created solely for the exercise | Delete temporary namespace/workloads after saving evidence |
| Reconcile | Verify states and disposition unclear operations/data | Reconcile test payment operations |
| Verify | Gather evidence that cleanup and recovery meet standards | Check SLIs, queue age, access, and alerts |
| Close out | Finalize records, owner handoffs, and follow-ups | Sign cleanup record; assign open actions |

Never tear down workloads before stopping them if they continue creating resources or messages. Never delete test data before confirming evidence is preserved and operation states are reconciled. Never declare recovery simply because a rollback command exited 0.

## 3. Safe Cleanup Principles

### 3.1. Establish Scope Before Making Changes

Every resource must tie to:

- Exercise ID.
- Service / environment / region.
- Namespace / project / account.
- Owner.
- Creation / change record.
- Cleanup action and expected end state.

Never delete based on similar names or creation timestamps without proving the resource belongs to the exercise. Names can collide with shared resources.

### 3.2. Preserve Evidence Before Teardown

Before deleting workloads or data:

- Save the timeline and decision log.
- Save injects, dashboard snapshots, and needed test outputs.
- Save the resource inventory and labels.
- Record all changes performed.
- Save test results and discovered bugs.
- Specify which data needs retention and who may access it.

Never retain secrets, tokens, or PII inside evidence. Redact sensitive fields per policy.

### 3.3. Execute in Dependency Order

Cleanup must follow the dependency graph. For example:

1. Stop controllers/injectors and traffic generators.
2. Block creation of new test requests/messages.
3. Revert fault injection and routing.
4. Resume consumers/workers per plan.
5. Reconcile data and queues.
6. Revoke temporary access.
7. Remove ephemeral resources after evidence is archived.
8. Restore alerts/silences and monitoring.
9. Verify service/business outcomes.

Exact order depends on the scenario. Document prerequisite dependencies explicitly in the cleanup plan.

### 3.4. Prefer Idempotent, Verifiable Actions

A good cleanup step can re-run safely or check completion explicitly. Before executing, know:

- Current state.
- Desired state.
- Action.
- Expected result.
- Verification query/check.
- Owner and rollback if cleanup causes errors.

Never blindly re-run restore, replay, or delete commands simply because results do not appear instantly. Inspect state before retrying.

### 3.5. Maintain Clear Approval Accountability

The person running commands is not always authorized to certify service recovery. Name:

- Cleanup operator.
- Exercise Director or coordinator.
- Service/platform owner.
- Data/Payment/Security owner where relevant.
- Final approver.

## 4. Preflight: Confirm the Exercise Has Stopped

Before cleaning up, confirm the exercise ended and no controller continues emitting injects.

### 4.1. Verify Exercise Status

- Exercise Director confirms stop/end.
- Controller confirms inject schedules are disabled.
- Traffic generators stopped with zero background processes remaining.
- Fault injection tools stopped injecting errors.
- No pending scenario branches remain queued.
- Participants know the exercise ended.
- Exercise channels are no longer treated as live incident channels.

### 4.2. Check for Real Incidents

If production signals or real customer impacts surface:

1. Halt any cleanup that could affect live systems.
2. Notify the Safety Lead and service owner.
3. Transition to the formal incident process.
4. Preserve evidence and audit trails.
5. Resume cleaning up exercise resources only once the Incident Commander / service owner confirms it will not interfere with response.

Never let cleanup disrupt live incident response.

### 4.3. Lock the Executor List

Identify everyone holding:

- Temporary admin roles.
- Break-glass access granted for the exercise.
- Test sessions or tokens.
- Feature flag/routing modification rights.
- Namespace/project access.

Announce cleanup start time and coordination channel. Never revoke permissions needed by cleanup operators before steps relying on those permissions finish.

## 5. Build an Inventory by Exercise ID

The inventory lists everything created, modified, paused, or silenced during the exercise.

### 5.1. Resource Categories to Inspect

| Category | Examples |
|---|---|
| Compute/container | Temporary namespaces, pods, deployments, jobs, node pools |
| Network/traffic | Routes, ingresses, DNS, firewall rules, service mesh faults |
| Configuration | Feature flags, env vars, ConfigMaps, parameters |
| Data | Synthetic rows, objects, snapshots, test schemas, fixtures |
| Messaging | Queues, topics, consumer groups, offsets, DLQs, paused workers |
| Identity/access | Users, service accounts, roles, tokens, temporary policies |
| Observability | Alert silences, dashboards, recording rules, synthetic monitors |
| Automation | Fault injectors, load generators, scheduled jobs, webhooks |
| External sandbox | Mock provider accounts, callback URLs, test transactions |
| Collaboration | Exercise channels, incident records, temporary bridges |
| Cost/resources | Volumes, snapshots, reserved capacity, temporary clusters |

### 5.2. Use Labels and Registries

Example metadata:

- `exercise_id`: `DRILL-INC-004`
- `owner_team`: `checkout-reliability`
- `environment`: `staging`
- `created_by`: `exercise-controller`
- `expires_at`: expected end timestamp
- `cleanup_status`: `pending`

When resources lack labels, use change records, audit logs, and owner confirmation to verify origin. Never slap labels onto unknown resources just to delete them by label.

### 5.3. Classify Inventory Items

Each item falls into one category:

- Created: newly provisioned for the exercise.
- Modified: pre-existing resource that was altered.
- Paused/disabled: component temporarily halted.
- External: resource in another sandbox or vendor system.
- Evidence-only: retained for debrief/audit.
- Shared: multi-team resource requiring owner approval.

### 5.4. Sample Inventory

| Resource ID | Type | Pre-Exercise State | Current State | Desired State | Owner |
|---|---|---|---|---|---|
| `drill-004-ns` | Namespace | Did not exist | Contains test workloads | Delete after archiving evidence | Platform |
| `checkout-fault-004` | Fault injector | Disabled | Enabled | Disabled | SRE |
| `checkout-test-flag` | Feature flag | Off | On for test tenant | Off | Checkout |
| `consumer-checkout-test` | Consumer | Running | Paused | Running; normal lag | Messaging |
| `silence-drill-004` | Alert silence | Absent | Active | Removed/expired | Observability |
| `drill-004-role` | Temporary role | Did not exist | Granted | Revoked | IAM |
| `payment-fixture-004` | Mock endpoint | Did not exist | Active | Disabled | Payment |

This inventory is illustrative. Labs must use actual resource IDs from the assigned sandbox.

## 6. Capture Pre-Cleanup State and Baseline

Before rolling back or tearing down, record current state so exercise side effects stay distinguishable from baseline.

### 6.1. Snapshots to Capture

- Resource lists and labels.
- Feature flag/config values.
- Traffic routes and serving revisions.
- Consumer states, offsets, queue depth/age.
- Test data counts and reconciliation status.
- Alert rules, silences, and notification routes.
- IAM grants, temporary identities, and active sessions.
- External webhook/test provider state.
- Service SLIs/SLOs and platform health.
- Cost/resource utilization if relevant.

### 6.2. Compare Against Baseline

Baselines come from:

- Pre-exercise snapshots.
- Change records.
- Configuration repositories.
- Infrastructure-as-code state.
- Service catalogs.
- Verified dashboards.
- Owner-supplied expected state.

If baseline is missing, note the uncertainty and ask the owner to verify. Never guess pre-exercise values.

### 6.3. Preserve Audit Trails

Record:

- Who changed what.
- Change timestamps.
- Tools/APIs used.
- Before and after states.
- Approval references.
- Cleanup actions.

Never delete audit records alongside test resources.

## 7. Stop Automation and Load Sources

This is normally the first teardown step after locking the inventory.

### 7.1. Stop Traffic Generators

Confirm:

- Processes/jobs stopped running.
- Zero retry loops remain.
- Scheduled tasks/crons disabled.
- No client scripts still running on participant laptops.
- Synthetic request rate returned to baseline.
- Zero new requests hitting mock providers.

Killing a process alone fails if a controller respawns the job. Disable schedules/automation sources first, then confirm zero workers remain running.

### 7.2. Stop Fault Injectors

Check:

- Latency injection.
- Packet loss or network delay.
- CPU/memory stress.
- Dependency failure simulations.
- Chaos experiment schedules.
- Sidecar/proxy fault policies.
- Cluster/host fault injection agents.

Verify both control plane and data plane. A controller reporting "stopped" while sidecar policies remain active is incomplete cleanup.

### 7.3. Stop Scheduled Injects and Webhooks

- Disable future inject jobs.
- Cancel pending callbacks.
- Disable mock webhooks.
- Remove temporary subscriptions no longer needed.
- Inspect webhook dead-letter or retry queues.

Archive needed delivery logs before removing endpoints.

## 8. Revert Fault Injection, Routing, and Config

Changes can persist outside temporary workloads. Restore layer by layer and verify effective state.

### 8.1. Network and Traffic

Check:

- Service routes/ingresses.
- DNS overrides.
- Traffic splits/weights.
- Service mesh fault policies.
- Firewall/security group rules.
- Proxy configurations.
- Load balancer targets.
- Egress routes and test endpoints.

Compare against approved baseline. Never reset a route to a generic "default" if the service owner applied another valid change during the drill.

### 8.2. Feature Flags and Configuration

Check:

- Test-tenant-scoped flags.
- Kill switches or degradation modes.
- Retry budget/timeout overrides.
- Rate limits.
- Circuit breakers.
- Environment/config parameters.
- Dynamic config and remote config caches.

Restore exact pre-exercise values or newer values approved by the change owner. If concurrent staging/production changes happened, coordinate with owners before overwriting.

### 8.3. Scaling and Capacity

Check:

- Replica counts.
- Autoscaling min/max bounds.
- Reserved capacity.
- Temporary node pools.
- Resource quotas.
- Worker concurrency.
- Connection pool overrides.

Never scale capacity down before confirming traffic generators stopped and remaining workloads stabilized. If the service requires higher capacity due to another valid change, do not force it back to an old snapshot.

### 8.4. Verify Effective State

Compare:

- Desired configuration.
- Control-plane reported state.
- Runtime state.
- User/business metrics.

Merged config does not prove every instance loaded it. An updated traffic rule does not prove live requests follow the expected path.

## 9. Restore Queues, Consumers, and Workers

Paused consumers or leftover synthetic messages can cause trouble long after the exercise ends.

### 9.1. Checks Before Resuming

- Which consumer groups/partitions were paused?
- Were offsets altered?
- Are synthetic messages or test-only events present?
- Are duplicate/retry/DLQ messages present?
- Do schemas/handlers match remaining messages?
- Is downstream ready?
- Is there replay side-effect risk?

### 9.2. Classify Messages

- Synthetic messages may be deleted per policy after saving evidence.
- Processed test messages need output reconciliation.
- Retried messages need safety review before replaying.
- DLQ items should be retained for analysis or handled by the owner.
- Unknown-origin messages must never be deleted solely because they fell within the exercise window.

### 9.3. Resume Consumers

1. Confirm traffic generators are stopped.
2. Check queue/topic and consumer configs.
3. Identify test messages to retain, purge, or quarantine.
4. Obtain owner approval for any side-effecting replay/cleanup.
5. Resume consumers per runbook.
6. Monitor processing rate, oldest age, lag, and DLQ.
7. Verify downstream outcomes.

Never reset offsets or purge queues just to tidy dashboards without approval and data reconciliation.

### 9.4. Queue Cleanup Completion Criteria

- Consumer state matches baseline/desired state.
- Backlog and oldest age within defined thresholds.
- No uninventoried test messages remain.
- DLQs handled or assigned clear owners/expiries.
- Zero duplicate side effects created.
- Downstream confirms valid outputs.

## 10. Reconcile and Clean Up Synthetic Data

Data cleanup must protect evidence while avoiding accidental deletion of real records.

### 10.1. Identify Data Stores

Inventory across:

- Databases/schemas/tables.
- Tenants/test accounts.
- Object storage buckets/prefixes.
- Cache keys/prefixes.
- Search indices.
- Event stores.
- Queues/topics.
- Audit logs.
- Mock provider fixtures.

### 10.2. Use Correlation and Exercise IDs

Prefer records tagged with exercise IDs or test tenants. When relying on timestamps, correlation IDs, or naming patterns, corroborate across multiple sources. Never delete every record within the drill time window, as other teams' valid staging data may coexist.

### 10.3. Before Deleting

- Confirm records belong to the exercise.
- Archive evidence required by retention.
- Reconcile logical operations and side effects.
- Identify downstream linked records.
- Check retention policies.
- Obtain Data/Service Owner approval for impactful mutations.
- Run preview/count queries first.

### 10.4. Example Read-Only Inspection Queries (No Deletion)

```sql
-- Inspect exercise record counts strictly within the test schema.
-- Replace schema/table/column with owner-verified names.
SELECT
    exercise_id,
    COUNT(*) AS record_count
FROM staging_test.payment_operations
WHERE exercise_id = 'DRILL-INC-004'
GROUP BY exercise_id;

-- Inspect logical operation statuses before cleanup.
SELECT
    final_status,
    COUNT(*) AS operation_count
FROM staging_test.payment_operations
WHERE exercise_id = 'DRILL-INC-004'
GROUP BY final_status;
```

These queries illustrate read-only inspection only. Any deletion or repair must follow data owner approvals, transaction strategies, retention rules, and recovery policies.

### 10.5. Check Off-Database Side Effects

Test payments/orders may have generated:

- Simulated emails/SMS.
- Webhook callbacks.
- Notification events.
- Inventory reservations.
- Search/index updates.
- Analytics events.
- Partner sandbox records.

Deleting source rows does not undo downstream side effects. Reconcile by logical operation ID with each system's owner.

## 11. Revoke Temporary Identities and Access

Temporary privileges outlive exercises unless tracked with expiries and cleanup records.

### 11.1. Identity Inventory

- Temporary users.
- Service accounts.
- IAM role bindings.
- Kubernetes RoleBindings/ClusterRoleBindings.
- API tokens.
- SSH certificates/keys.
- Cloud sessions.
- Break-glass grants.
- Test webhook secrets.
- Vendor sandbox credentials.

### 11.2. Revocation Sequence

1. Identify which permissions cleanup operators still require.
2. Complete steps needing those permissions.
3. Revoke temporary grants.
4. Invalidate sessions/tokens per policy.
5. Rotate secrets if exposed or shared out of scope.
6. Audit access logs and active sessions.
7. Confirm no test identity retains unexpected privileges.

Never revoke an operator's access mid-cleanup and lock them out of finishing or verifying. Equally, never leave temporary access active for convenience next time.

### 11.3. Check Lingering Permissions

Compare grant lists before and after the exercise. If a role was added to a shared group, verify membership and sessions updated across every layer. Revoking at one control plane may leave existing sessions active.

### 11.4. Never Put Secrets in Cleanup Records

Record credential IDs / secret references and revocation actions—never raw secret values. If any secret leaked into logs, chat, or artifacts, treat it as a security exposure per policy.

## 12. Restore Monitoring, Alerting, and Communications

Exercises commonly silence alerts or add temporary dashboards. Leaving those changes active can blind teams to real incidents.

### 12.1. Alerts and Silences

Check:

- Whether silences auto-expire.
- Which silences carry the exercise ID.
- Which alert rules were disabled.
- Whether routing/notifications changed.
- Whether maintenance windows remain active.
- Whether synthetic monitors were paused.
- Whether escalation schedules remain accurate.

Remove exercise silences once the controller confirms the drill ended. Never delete silences or maintenance windows owned by other changes without owner confirmation.

### 12.2. Dashboards and Recording Rules

- Restore default dashboard filters.
- Remove test-only panels if no longer needed.
- Ensure recording rules and alert queries do not reference retired metrics.
- Confirm telemetry pipelines ingest normally.
- Verify no-data states are not rendered as zeros.

### 12.3. Communication Channels

- Mark exercise channels completed.
- Tag incident records `EXERCISE`/`CLOSED`.
- Confirm status pages and customer channels hold zero simulated content.
- Close temporary bridges/meeting links no longer needed.
- Archive transcripts per policy and access controls.
- Notify participating teams that the exercise is closed.

### 12.4. Verify with Alert Tests

If policy permits, send a `TEST`-labeled test notification or synthetic alert to verify:

- Rule evaluation works.
- Notifications hit the right route.
- On-call schedule is accurate.
- Acknowledgement and escalation work.

Never trigger fake pages in production without an approved alert-testing procedure.

## 13. Tear Down Ephemeral and External Sandbox Resources

Once dependencies and evidence are handled, decommission resources provisioned solely for the exercise.

### 13.1. Compute and Containers

- Temporary namespaces/projects.
- Deployments, Jobs, CronJobs.
- Pods and services.
- Temporary node pools.
- Ephemeral volumes.
- Container registry artifacts if retention policy permits deletion.

Check whether volumes hold evidence or snapshots needing retention before deleting.

### 13.2. Cloud Resources

- VMs/instances.
- Load balancers.
- IP addresses.
- Security groups/rules.
- Object storage prefixes.
- Snapshots/images.
- Temporary databases.
- Secret/config objects.
- Reserved capacity.

### 13.3. External Sandboxes

- Mock payment providers.
- Webhook endpoints.
- Vendor test tenants.
- Synthetic email/SMS sinks.
- Test DNS records.
- Callback subscriptions.

For vendor-managed resources, obtain owner confirmation from the vendor side; never treat an API delete call as final proof without response/audit confirmation.

### 13.4. Clean Up via Allowlist

Delete only resources with an inventory entry, owner, and approved cleanup action. Never use broad wildcards or delete everything sharing a prefix if other teams/exercises may use that prefix.

### 13.5. Hunt for Orphans

Post-teardown, search for:

- Resources still tagged with the exercise ID.
- Unowned resources.
- Unattached volumes/snapshots.
- Targetless public IPs or load balancers.
- Temporary role bindings.
- Unowned scheduled jobs.
- DNS/routes/webhooks still pointing to test endpoints.
- Cost anomalies or unusual resource usage.

## 14. Post-Cleanup Service Verification

Cleanup is complete only when the system returns to desired state with zero unintended side effects.

### 14.1. Layer-by-Layer Checks

| Layer | What to Verify |
|---|---|
| Application | Health, error rate, latency, serving revision, feature flags |
| Traffic/network | Routes, DNS, ingress, firewalls, mesh policies |
| Compute | Workloads, replicas, autoscaling, resource quotas |
| Dependencies | Databases, caches, brokers, identity, providers |
| Queue/worker | Active consumers, lag, oldest age, DLQ, processing rate |
| Data | Synthetic records, reconciliation, invariants, downstream projections |
| Security/access | Temporary grants revoked, sessions invalidated, secrets safe |
| Observability | Alerts active, silences cleared, fresh telemetry, valid routing |
| External | Mock endpoints disabled, test webhooks/transactions closed |
| Cost | Ephemeral resources removed; usage back in expected band |

### 14.2. Service Health Alone Is Not Enough

An API endpoint may report healthy while:

- Queues hold backlog.
- Payment operations remain `unknown`.
- Data projections lag out of sync.
- Test tenants still carry feature flags.
- Alerts stay silenced.
- Temporary credentials remain valid.

Therefore, verification must span business journeys, data integrity, downstream systems, and security/access.

### 14.3. Stable Observation Window

Observe the service over a window suited to traffic patterns and failure modes:

- SLIs/SLOs back to baseline/targets.
- No error spikes after fault injection stops.
- Queue age/lag steady.
- Zero retry storms or duplicate side effects.
- Alerts and synthetic monitors operational.
- Telemetry freshness meets requirements.

There is no single universal stability window. Service owners define it upfront in the exercise plan or recovery policy.

### 14.4. Out-of-Scope Spot Check

Compare regions, tenants, and services outside exercise scope to spot unintended spillover. If unexpected changes appear, halt close-out and open an appropriate incident or change record.

## 15. Criteria Confirming Zero Unintended Impact

Use this exit gate checklist:

1. No exercise injectors, load generators, or scheduled injects remain active.
2. No exercise routes, flags, network faults, or config overrides remain.
3. Consumers/workers match desired state; queues and DLQs handled or owned.
4. Synthetic data reconciled and handled per retention.
5. No active external test transactions or webhooks remain.
6. Temporary identities, roles, tokens, and sessions revoked.
7. Alerts, silences, notification routes, and synthetic monitors work properly.
8. Ephemeral resources deleted or covered by owner-approved expiry exceptions.
9. Service SLIs, business journeys, and downstream recovery criteria pass.
10. No unlogged out-of-scope residual impact; remaining exceptions have owners and due dates.
11. Evidence archived and cleanup record completed.
12. Service owner and Exercise Director sign off on completion.

Never mark `PASS` if a critical check went unverified. Use `PARTIAL`/`BLOCKED` and list remaining items.

## 16. Step-by-Step Lab Walkthrough

Run this exercise in a dedicated staging/sandbox environment. Resource IDs below are illustrative placeholders; substitute inventory from your assigned lab.

### Step 1 — Confirm Stop and Open Cleanup Record

1. Obtain exercise-ended confirmation from the Exercise Director.
2. Record cleanup operator, reviewer, and service owner.
3. Open a cleanup record with exercise ID `DRILL-INC-004`.
4. Confirm no higher-priority live incident is active.
5. Record cleanup start timestamp and coordination channel.

**Expected evidence:** exercise status is `ended`; cleanup record lists owners, timestamps, and scope.

### Step 2 — Gather Inventory and Baseline

1. List resources by exercise ID.
2. Cross-check against change records and the exercise plan.
3. Record created, modified, paused, and silenced resources.
4. Snapshot feature flags, routes, consumers, alerts, and IAM state.
5. Save evidence subject to retention.
6. Tag unowned resources `unresolved`; do not delete.

**Expected evidence:** inventory lists resource ID, current state, desired state, owner, cleanup action, and verification.

### Step 3 — Halt Activity Generators

1. Disable scheduled injects.
2. Stop traffic generators.
3. Stop fault injectors.
4. Disable mock webhooks/callbacks.
5. Check for lingering processes/jobs.
6. Watch request/message rates drop back to baseline.

**Expected evidence:** zero new injects, synthetic traffic stopped, fault policies no longer effective.

### Step 4 — Restore Config and Traffic

1. Compare routing against baseline.
2. Disable test-tenant feature flags.
3. Remove network fault policies.
4. Revert timeout/retry/rate-limit overrides if any.
5. Inspect autoscaling and replica counts.
6. Verify runtime state, not just desired config.

**Expected evidence:** configs/routes match desired state and business metrics show no fault injection effects.

### Step 5 — Handle Queues and Data

1. Check consumer pause states.
2. Classify synthetic, retry, and DLQ messages.
3. Reconcile logical operations and side effects.
4. Obtain approval before replaying, deleting, or repairing.
5. Resume consumers per runbook.
6. Monitor oldest age, lag, processing rate, and downstream.
7. Log any leftover items as owned residuals.

**Expected evidence:** consumer states accurate, backlog bounded, zero unowned unknown side effects.

### Step 6 — Revoke Identities and Privileges

1. Check which permissions operators still need.
2. Finish steps requiring them.
3. Revoke temporary roles, users, tokens, and service accounts.
4. Invalidate sessions per policy.
5. Inspect access audits and role bindings.
6. Report any discovered credential exposures.

**Expected evidence:** zero temporary access grants or out-of-policy sessions remain.

### Step 7 — Restore Monitoring

1. Remove exercise silences.
2. Re-enable paused alert rules and synthetic checks.
3. Restore notification routing.
4. Verify telemetry freshness and dropped samples.
5. Send test notifications per policy.
6. Verify dashboards lack misleading filters or annotations.

**Expected evidence:** alert routes active, exercise silences gone, telemetry updating.

### Step 8 — Tear Down Ephemeral Resources

1. Cross-check resources against allowlist.
2. Verify evidence/volume/snapshot retention.
3. Run preview/dry-run.
4. Review resource IDs and namespaces/projects.
5. Obtain approval for any shared resources.
6. Decommission per approved runbook.
7. Scan for orphaned resources afterward.

**Expected evidence:** temporary resources deleted or tracked with explicit owner/expiry exceptions.

### Step 9 — Verify Service Recovery

1. Run synthetic journey tests.
2. Inspect SLIs/SLOs across regions and cohorts.
3. Verify queues, data integrity, and downstream systems.
4. Confirm feature flags, routes, and dependencies.
5. Complete the stable observation window.
6. Request service/domain owner confirmation.

**Expected evidence:** recovery criteria pass with zero out-of-scope side effects.

### Step 10 — Close Out and Hand Off

1. Finalize the cleanup record.
2. Attach evidence and verification outputs.
3. Record exceptions and residual actions.
4. Assign owners and due dates.
5. Record final approver.
6. Close the exercise record per policy.

**Expected evidence:** cleanup status is `verified`/`closed`, or `blocked` with stated reasons and owners.

## 17. Example Safe Inspection Commands

The commands below illustrate read-only inventory/preview checks in a lab environment. Never run against production or shared namespaces. Verify context, namespace, and exercise ID beforehand. This lesson does not provide bulk-deletion commands; live teardown must follow your environment's approved runbooks and approvals.

### 17.1. Inspect Kubernetes Resources by Label

```bash
# Confirm context before querying.
kubectl config current-context

# List only resources carrying the exercise ID label in the lab namespace.
kubectl get all -n checkout-drill-lab \
  -l exercise-id=DRILL-INC-004

# Check resource types that "get all" can omit.
kubectl get pvc,configmap,secret,role,rolebinding,networkpolicy \
  -n checkout-drill-lab \
  -l exercise-id=DRILL-INC-004
```

Before executing any mutation, verify context, namespace, label selectors, and resource owners. Cluster-scoped resources live outside namespaces and require separate inventory and approvals.

### 17.2. Check Feature Flag State

```text
Exercise ID: DRILL-INC-004
Flag: checkout-drill-mode
Expected state: disabled
Scope: synthetic test tenant only
Verification:
- Control plane reports disabled
- Runtime instances have received the new configuration
- Synthetic journey no longer follows the exercise branch
```

### 17.3. Check Alert Silences

```text
Silence ID: silence-drill-004
Match: service=checkout, environment=staging
Expected state: absent or expired
Verification:
- No active exercise silence remains
- Alert rule is enabled
- Notification route is valid
- Test notification is acknowledged
```

### 17.4. Preview Cleanup

A safe cleanup tool should support preview/dry-run and surface only resources on the approved inventory. Review preview output before mutating anything:

```text
Cleanup preview
Exercise: DRILL-INC-004
Environment: staging
Namespace: checkout-drill-lab

Resources matched: 8
Resources outside inventory: 0
Shared resources: 0
Evidence retention blockers: 0

Action: PENDING_APPROVAL
```

If preview shows resources outside the inventory, shared resources, or evidence retention blockers, halt automated cleanup.

## 18. Sample Cleanup Manifest

The YAML below tracks state and ownership rather than serving as an auto-execution script. Destructive actions must map to approved organizational runbooks, approvals, and tools.

```yaml
cleanup:
  exercise_id: "DRILL-INC-004"
  service: "checkout"
  environment: "staging"
  status: "in_progress"
  coordinator: "Exercise Director"
  cleanup_operator: "Platform On-call"
  final_approver: "Checkout Service Owner"

  safety:
    production_mutation_allowed: false
    stop_phrase: "STOP EXERCISE"
    evidence_snapshot_complete: true
    real_incident_check: "clear"

  inventory:
    - id: "checkout-fault-004"
      type: "fault_injector"
      owner: "SRE"
      current_state: "enabled"
      desired_state: "disabled"
      action: "disable"
      verification: "fault policy absent and latency baseline restored"
      status: "pending"

    - id: "checkout-test-flag"
      type: "feature_flag"
      owner: "Checkout"
      current_state: "enabled_for_test_tenant"
      desired_state: "disabled"
      action: "restore"
      verification: "control plane and runtime both report disabled"
      status: "pending"

    - id: "consumer-checkout-test"
      type: "consumer"
      owner: "Messaging"
      current_state: "paused"
      desired_state: "running"
      action: "resume_after_queue_review"
      verification: "consumer active; lag and oldest age within target"
      status: "blocked_pending_data_review"

    - id: "silence-drill-004"
      type: "alert_silence"
      owner: "Observability"
      current_state: "active"
      desired_state: "absent"
      action: "remove"
      verification: "alert route and test notification pass"
      status: "pending"

    - id: "drill-004-role"
      type: "temporary_access"
      owner: "IAM"
      current_state: "granted"
      desired_state: "revoked"
      action: "revoke_after_operator_handoff"
      verification: "grant and active session absent"
      status: "pending"

  data_reconciliation:
    owner: "Payment Data Owner"
    synthetic_operations: 12
    confirmed_final_state: 12
    unresolved_operations: 0
    evidence_ref: "EXERCISE-RECON-004"
    status: "verified"

  service_verification:
    business_sli: "pass"
    queue_freshness: "pending"
    data_integrity: "pass"
    alert_delivery: "pending"
    access_review: "pending"
    stable_window: "not_started"

  exceptions: []
  final_signoff:
    service_owner: "pending"
    exercise_director: "pending"
    verified_at: null
```

Manifests must reflect true state. Never mark `verified` merely because an action was triggered; require observed evidence in verification fields.

## 19. Sample Cleanup Verification Record

```yaml
verification:
  exercise_id: "DRILL-INC-004"
  verified_at: "2026-12-10T12:00:00Z"
  verified_by: "Platform On-call"
  reviewer: "Checkout Service Owner"

  checks:
    - id: "CHK-01"
      area: "fault_injection"
      expected: "disabled"
      observed: "disabled"
      result: "pass"
      evidence: "fault-controller-audit-004"

    - id: "CHK-02"
      area: "feature_flag"
      expected: "disabled"
      observed: "disabled_on_control_plane_and_runtime"
      result: "pass"
      evidence: "flag-runtime-snapshot-004"

    - id: "CHK-03"
      area: "queue"
      expected: "consumer running and lag within target"
      observed: "consumer running; oldest age 18 seconds"
      result: "pass"
      evidence: "queue-dashboard-snapshot-004"

    - id: "CHK-04"
      area: "alerting"
      expected: "no exercise silence; route active"
      observed: "no active exercise silence; test page acknowledged"
      result: "pass"
      evidence: "paging-audit-004"

  residual_items: []
  overall_result: "pass"
  service_owner_signoff: "pending"
```

Verification records should reference evidence IDs or canonical links; never embed credentials or raw sensitive data.

## 20. Lab Acceptance Criteria

The lab is complete only when learners demonstrate:

| Area | Pass Condition |
|---|---|
| Exercise stop | Zero active injectors, traffic generators, or fault automation |
| Inventory | Every in-scope resource has an owner and desired state |
| Configuration | Routes, flags, network, and scaling in approved state |
| Queues | Consumers/workers healthy; backlog/DLQ dispositioned clearly |
| Data | Synthetic operations reconciled; evidence retained per policy |
| Access | Temporary identities, grants, and sessions revoked |
| Monitoring | Alerts, silences, routing, and telemetry working |
| Ephemeral resources | Torn down or covered by owner-approved exceptions |
| Service health | SLIs/business journeys meet recovery criteria |
| Residual impact | Zero unlogged out-of-scope side effects |
| Evidence | Complete inventory, cleanup log, and verification record |
| Sign-off | Service owner and Exercise Director confirm |

If valid residual items remain, the lab may close as `PARTIAL`/`BLOCKED` per policy, yet never claim "no unintended impact" without proof.

## 21. Handling Exceptions and Blocked Cleanup

Not every cleanup finishes right away.

### 21.1. Conditions Requiring a Stop

- Resource owner cannot be determined.
- Resource appears shared or actively used.
- Data operations lack final states.
- Evidence retention not yet approved.
- Cleanup tool flags resources outside inventory.
- Temporary access still needed for an open recovery task.
- Service metrics remain unstable.
- A new incident or change is underway.

### 21.2. Recording Exceptions

Each exception requires:

- Resource / side effect.
- Reason cleanup is deferred.
- Risk of leaving it in place.
- Compensating controls.
- Accountable owner.
- Due date / expiry.
- Approver.
- How it will be verified once resolved.

Never leave exceptions open-ended. Temporary resources kept around must carry an expiry or review date.

### 21.3. Escalation

Escalate to domain owners when cleanup exceeds authority or poses data/security risk. If real impact occurs, transition to the incident process. If blocked strictly on missing access, request the proper role through official channels—never borrow someone else's personal credentials or bypass auditing.

## 22. Common Environment Cleanup Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Deleting namespace before stopping injector | Fault policy keeps running or resources respawn | Stop controllers and automation first |
| Deleting by broad prefix | Wipes another team's resources | Inventory by exercise ID and allowlist |
| Skipping evidence archival | Loses debrief/audit records | Snapshot and review retention before teardown |
| Checking control plane only | Runtime still holds stale config | Verify effective state and business metrics |
| Resuming consumers immediately | Replays side effects or processes test messages | Reconcile queues/data before resuming |
| Purging queues to clear dashboards | Drops valid messages | Classify messages; get approvals and evidence |
| Deleting source rows, ignoring webhooks | Side effects persist downstream | Reconcile full logical operations |
| Revoking access too early | Cleanup operator locked out mid-task | Hand off, then revoke in sequence |
| Leaving alert silences active | Real incidents go unseen | Audit silences and test routes |
| Disabling test monitor, forgetting main monitor | Prolonged blind spot | Verify alert rules and telemetry freshness |
| Looking only at API health | Data/queues remain broken | Check business journeys and invariants |
| Ignoring external sandboxes | Test webhooks/transactions stay live | Confirm state with external owner |
| Leaving orphan volumes/snapshots | Wastes cost and retains sensitive data | Inventory orphaned resources and retention |
| Deleting audit logs with test resources | Breaks traceability | Retain audits per policy |
| Marking complete as soon as action fires | Cleanup has not taken effect yet | Require observed state and evidence |
| Leaving residual items unowned | Exceptions get forgotten | Assign owners, due dates, and expiries |

## 23. Practice Scenarios

**Scenario A — Fault injector stopped, yet latency stays high.** Controller reports stopped while dashboards still show dependency delay.

*Requirement:* Inspect data-plane policies, sidecars, cache/config propagation, and lingering traffic generators; never conclude solely from control-plane state.

**Scenario B — Namespace contains unlabeled resources.**

*Requirement:* Cross-check audit/change records and owners; log as unresolved inventory rather than guessing and deleting.

**Scenario C — Consumer resumed, yet oldest message age rises.**

*Requirement:* Check throughput, partition skew, retries/DLQ, and downstream; keep cleanup `partial` until freshness targets pass.

**Scenario D — Two test payment operations are `unknown`.**

*Requirement:* Reconcile with mock provider/ledger, preserve evidence, and never delete records or retry blindly.

**Scenario E — Temporary admin role revoked, yet session stays active.**

*Requirement:* Check session/token invalidation and audit logs; coordinate with IAM owner.

**Scenario F — Exercise alert silence expired, yet alert remains disabled.**

*Requirement:* Check rule state, notification routing, and config deployment; run a test notification after restoring.

**Scenario G — Cleanup preview matches a shared load balancer.**

*Requirement:* Halt teardown step, map dependencies, and seek approval; never delete shared resources.

**Scenario H — Feature flag off in control plane, yet tenant still gets test behavior.**

*Requirement:* Inspect caches, propagation, runtime instances, and tenant targeting rules.

**Scenario I — Test webhook still retrying callbacks.**

*Requirement:* Stop retries, reconcile delivery logs, disable endpoint, and confirm zero pending callbacks.

**Scenario J — Orphan snapshot holds test data.**

*Requirement:* Identify owner, retention/evidence needs, and expiry before deleting.

**Scenario K — Synthetic email escaped to an external inbox.**

*Requirement:* Stop further sends, notify owner/privacy per policy, identify recipients, and archive needed evidence.

**Scenario L — Stability window incomplete when cleanup slot ends.**

*Requirement:* Record `PARTIAL`/`BLOCKED`, assign an owner to monitor, and refuse to sign off on no-impact.

**Scenario M — A legitimate change deployed mid-exercise.**

*Requirement:* Compare against baseline/change records, coordinate with change owner, and avoid rolling back over valid changes.

**Scenario N — Dashboard looks clean, yet telemetry pipeline sends no data.**

*Requirement:* Check freshness, collectors, scrapes, and no-data states; never read zero/blank as healthy.

**Scenario O — A temporary role must stay briefly to finish data repair.**

*Requirement:* Transfer ownership/authority explicitly, bound scope/expiry, and revoke once domain owner signs off.

**Scenario P — Exercise ends while signs of a real production incident appear.**

*Requirement:* Halt risky cleanup, switch to the incident process, and resume teardown only once the Incident Commander / service owner approves.

## 24. Cleanup and No-Impact Confirmation Checklist

**Stop and preflight**

- [ ] Exercise Director confirmed end.
- [ ] Controllers/inject schedules stopped.
- [ ] Traffic generators/load jobs stopped.
- [ ] Confirmed no higher-priority live incident active.
- [ ] Cleanup operator, reviewer, and service owner assigned.

**Inventory and evidence**

- [ ] Accurate exercise ID and scope/environment.
- [ ] Inventory lists created/modified/paused/silenced/external resources.
- [ ] Every item has owner, current state, desired state, and verification.
- [ ] Baselines and audit evidence archived.
- [ ] Evidence needing retention preserved.
- [ ] Out-of-inventory resources left intact for verification.

**Rollback and teardown**

- [ ] Fault injection, automation, and scheduled jobs disabled.
- [ ] Routing, feature flags, network, and scaling restored.
- [ ] Queues/consumers/DLQs reviewed before resuming or purging.
- [ ] Synthetic data and side effects reconciled.
- [ ] Temporary access/sessions/tokens revoked in order.
- [ ] Alert silences/rules/routing restored.
- [ ] Ephemeral resources torn down per allowlist.
- [ ] External sandboxes/webhooks confirmed stopped.
- [ ] Orphaned resources and costs checked.

**Recovery verification**

- [ ] Application/service health passes.
- [ ] Business journeys and SLIs/SLOs pass.
- [ ] Queue age/lag/DLQ within bounds.
- [ ] Data integrity/reconciliation passes.
- [ ] Downstream and external dependencies free of side effects.
- [ ] Monitoring/telemetry freshness active.
- [ ] Stable observation window complete.
- [ ] Out-of-scope regions/cohorts unaffected.

**Close-out**

- [ ] Cleanup record includes evidence and timestamps.
- [ ] Residual items have owners, risks, due dates, and expiries.
- [ ] No unresolved critical blockers remain.
- [ ] Service owner confirmed state.
- [ ] Exercise Director signed close-out.
- [ ] Follow-up actions logged in backlog.

## Key Takeaways

**Test environment cleanup completes only when every change is inventoried, rolled back or torn down in dependency order, and backed by evidence of actual live state.** Stop activity generators first, archive evidence, reconcile queues and data, restore routing/config/monitoring, revoke access, tear down allowlisted resources, and re-verify business journeys, data integrity, and downstream systems.

Never delete unowned resources, never purge queues to clean up dashboards, and never mark complete merely because a command succeeded. If residual impacts remain or stability windows are incomplete, record `PARTIAL`/`BLOCKED` with owners and deadlines. Certify zero unintended impact only once the service owner holds enough evidence to sign off on handoff.

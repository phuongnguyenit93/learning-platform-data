# Escalating or Downgrading Severity When Scope and Failure Duration Change

An incident's severity is not a fixed label from the moment the first alert fires until the incident closes. An error initially affecting one region can spread across multiple regions; a secondary operation can turn into a core journey outage; a brief degradation can drag on until it threatens SLOs or magnifies business consequences. Conversely, after successful mitigation, the blast radius can shrink and the service can recover stably.

In `DEVOPS_ALERTING_STRATEGY`, escalating or downgrading severity must be based on evidence of **blast radius**, **impact level**, **duration**, **rate of spread**, and **recoverability**. The goal is to bring the right resources at the right time: severe incidents escalate quickly, contained incidents stop causing unnecessary disruption to on-call teams, and every level change has a clear rationale in the timeline.

## Learning Outcomes

After this lesson, you can:

- Distinguish incident severity from work-item priority and alert-rule severity.
- Evaluate scope, impact level, duration, and trends to decide when to upgrade severity.
- Recognize cases requiring immediate escalation without waiting for a confirmation window to expire.
- Downgrade severity based on evidenced recovery, contained scope, and remaining risk.
- Design consistent escalation criteria with clear decision-makers and reassessment intervals.
- Combine alert rules, routing, and incident processes to notify the right teams when severity changes.
- Record the reason, timestamp, approver, and impact of every upgrade or downgrade.

## 1. Distinguishing Severity, Priority, and Alert Level

These three concepts are related, but they are not synonymous.

| Concept | Question Answered | Example |
|---|---|---|
| Incident severity | How serious are the consequences of the incident? | SEV1: many customers cannot check out; risk of widespread data corruption |
| Work priority | How urgently must this work be handled ahead of other tasks? | P1: resolve in-shift; P3: handle in sprint planning |
| Alert severity | Which response does this rule require when triggered? | `page`, `ticket`, `warning`, or `info` per organizational convention |

A `page`-level alert can contribute to identifying a SEV1 incident, though not always. An alert may be configured to page because an on-call responder needs to check it immediately, while actual scope after investigation corresponds to a lower incident severity. Conversely, multiple individual warning alerts can collectively indicate a severe incident when viewed together.

A ticket's priority is also not automatically the incident's severity. A low-impact bug with an imminent regulatory deadline can carry high priority; a wide production outage has high severity even if remediation requires multiple steps and cannot finish immediately.

Clearly define fields in your organization's tools: `alert_severity`, `incident_severity`, `priority`, `response_target`, and `owner`. Avoid overloading a single `severity` field for multiple purposes without conventions.

## 2. Establishing Severity Evaluation Criteria

Do not upgrade or downgrade severity simply because a metric crossed a threshold or someone feels the incident "looks big." Examine multiple dimensions of impact.

### Blast Radius

Determine who and what is affected:

- Number of impacted users, customers, or tenants.
- Percentage of traffic or transactions failing.
- One endpoint, one operation, one service, or multiple services.
- One instance, one deployment region, or multiple regions.
- One customer segment, one access channel, or all users.
- A background job or an entire end-to-end journey.

Scope must be interpreted alongside its denominator. For instance, 200 errors out of 1,000 requests is 20%; 200 errors out of 10 million requests is 0.002%. However, a small count can still be severe if those are high-value transactions or a strategic customer group.

### Impact on User Outcomes

Assess what users can accomplish:

- Are core journeys like login, checkout, order placement, or data access blocked?
- Is functionality merely slow or completely unusable?
- Is data lost, duplicated, corrupted, or unrecoverable?
- Is there a safe, practical workaround?
- Can users proceed with their work or must they stop completely?
- Does the impact involve security, privacy, or data integrity?

Correctness bugs or data loss can be severe even at low failed-request ratios. Never rely on traffic percentage alone to decide severity.

### Duration and Rate of Change

Duration is an important factor, though not the sole condition. Know:

- How long has the incident lasted since impact began?
- Is the condition degrading continuously or oscillating briefly?
- Is the blast radius expanding rapidly?
- Are SLIs burning error budget faster than acceptable?
- Is there a business deadline after which consequences become hard to reverse?
- How much time is forecast before queues, capacity, or error budget hit limits?

A severe incident may require immediate escalation the moment it appears, without waiting for a duration threshold. Duration is typically an additional escalation signal when an incident remains uncontained or causes accumulating consequences.

### Mitigation and Recoverability

Assess whether the on-call team has an effective mitigation in place:

- Has traffic been shifted to a healthy region?
- Has the failing feature been safely disabled or replaced with a workaround?
- Have success rates and latency recovered on independent data?
- Have backlogs, stuck transactions, and data needing reconciliation been processed?
- Is there remaining risk of recurrence or lost redundancy?
- Must the incident commander, specialists, or support groups remain engaged until verification completes?

One metric returning to normal is not enough to downgrade if user outcomes have not recovered or residual risk remains high.

## 3. Example Severity Framework

Every organization must agree on level names, criteria, and response targets. The table below is a reference framework, not a mandatory standard for every enterprise.

| Level | Typical Impact | Scope and Duration | Reference Response |
|---|---|---|---|
| SEV1 / Critical | Core journey down across a wide scope; risk of severe data loss/corruption; urgent safety or security risk | Multiple regions or majority of users; major consequences can occur immediately | Trigger major incident process, appoint incident commander, engage related teams, and send regular updates |
| SEV2 / High | Significant portion of users unable to complete critical functionality; strong SLO breach or rapid error budget burn | Significant scope or sustained degradation; may not yet be system-wide | On-call and service owner respond urgently; consider escalation if scope grows or mitigation fails |
| SEV3 / Moderate | Secondary feature degraded, small scope, or workaround exists | Limited impact, handleable during business hours or within agreed timeframe | Assign clear owner and deadline; monitor SLIs and spread potential |
| SEV4 / Low | Minor bug, low impact, does not threaten core journeys | Very small scope or internal anomaly with no user impact yet | Log, monitor, or backlog per workflow |

Do not define SEV levels solely by minutes or error percentages. For example, "over 5% errors is SEV2" may be wrong if 5% is on a test endpoint, or if 0.1% errors corrupt critical financial transactions.

## 4. When Should Severity Be Upgraded?

Upgrade severity when evidence shows consequences are growing, scope is expanding, recoverability drops, or the current level no longer reflects the resources needed.

### Upgrade Immediately on Severe Changes

Do not wait out a confirmation window if any condition designated critical by organizational policy appears, such as:

- Core journey is down across a wide scope.
- Evidence of data loss, mis-writes, duplicate transactions, or unrecoverable risk.
- Multiple regions or multiple critical services impacted together.
- Security or privacy risk requiring urgent response.
- Mitigation fails and impacted user count grows rapidly.
- An operational limit is about to breach with hard-to-reverse consequences.

In these cases, waiting for a timer simply to satisfy an escalation rule can delay necessary response.

### Upgrade When Scope Expands

For instance, an error initially affects one region and then appears in multiple regions; a secondary endpoint begins breaking checkout; or a slow queue consumer delays multiple downstream services. When scope expands, re-evaluate affected users, journeys, and teams required.

Do not merely count firing alerts. One alert can represent thousands of users; many alerts can simply be multiple symptoms of one failing region. Use SLIs, RUM, synthetics, traces, and business state to determine true blast radius.

### Upgrade When Duration Lengthens or Burn Rate Climbs

An initially moderate-impact issue can become severe if prolonged. For example:

- Queue age keeps climbing and is forecast to miss order-processing deadlines.
- Error budget burns at a high rate across consecutive windows.
- The service fails to recover after rollback or failover.
- A workaround relieves only part of the failing traffic.
- Outage duration exceeds customer commitments or business milestones.

Duration must be measured from when impact began, not just when the responder received the notification. If detected late, use data or event timestamps to establish true impact duration.

### Upgrade When the Level No Longer Matches Required Resources

If controlling the incident requires multiple teams, an incident commander, customer communications, or product decisions, the current severity may be too low. Upgrade according to agreed criteria to unlock the right process and authority.

## 5. When Can Severity Be Downgraded?

Downgrade severity once impact has dropped stably enough and higher-tier response is no longer needed. Downgrading does not mean closing the incident or stopping monitoring.

### Conditions to Verify

- Blast radius has narrowed or no new users are being impacted.
- Critical journeys operate again per SLIs or end-to-end checks.
- All relevant regions and segments have been checked—not just an aggregate dashboard.
- Error rate, latency, or burn rate has stayed within acceptable bounds across an appropriate stability window.
- Backlogs, stuck transactions, corrupted data, and compensating jobs are resolved or have owners with deadlines.
- No signs of further spread remain; redundancy is restored or residual risk is accepted.
- The incident commander or authorized person approves the level change per policy.

### Do Not Downgrade on One Good Sample

A single passing probe or one minute of zero errors does not prove the incident is over. Use a stability window long enough to span load cycles, retries, batches, and related dependencies. Window length depends on service type and operating cadence—never use one arbitrary number for everything.

For low-traffic systems, combine synthetic checks or test transactions to verify serving capability. For batch pipelines, wait at least one meaningful processing cycle or verify delayed batches have finished.

### Downgrade While Continuing Incident Management

After mitigation, you can downgrade from SEV1 to SEV2 to reduce update cadence and the number of engaged teams while keeping the incident open to drain backlogs and investigate root cause. Close the incident only once closure criteria are met, impact is documented, and follow-up action items are assigned.

## 6. Decision Matrix by Scope and Duration

The following table guides decisions; authorized responders still need to assess journey type, data, and concrete consequences.

| Current Scope | Duration / Trend | Scenario | Handling Direction |
|---|---|---|---|
| Small, workaround exists | Brief, declining | A secondary operation is slow for a few minutes | Keep low, monitor, and assign owner |
| Small, no workaround | Prolonged or recurring | A customer cohort cannot complete a key action | Upgrade if consequences accumulate or deadlines are threatened |
| Significant | Just started but spreading fast | Failed transaction rate rising across multiple regions | Upgrade immediately per blast radius criteria; do not wait for long windows |
| Significant | Prolonged, high burn rate | SLI burning error budget fast with no effective mitigation yet | Upgrade resources and escalate |
| Wide | Reduced after mitigation | Traffic shifted regions, most users recovered | May downgrade one tier after verifying stability and residual risks |
| Wide | Metrics good but large backlog remains | API healthy yet older transactions unprocessed | Do not close incident; keep level matching remaining consequences |
| Very small | No ongoing impact, stable long enough | Probes and business data confirm recovery | Downgrade or resolve per process; continue post-incident follow-up if needed |

Wide scope does not automatically mean SEV1 if impact is tiny and a safe workaround exists. Narrow scope does not automatically mean low severity if sensitive data or critical transactions are involved.

## 7. Process for Upgrading or Downgrading Severity

A clear process ensures everyone knows who decides and what must be recorded.

1. **Verify the signal:** inspect alerts, SLIs, synthetics/RUM, logs, and traces; separate service bugs from telemetry bugs.
2. **Determine blast radius:** measure affected users, transaction ratio, regions, operations, tenants, and dependencies.
3. **Assess consequences:** identify blocked journeys, data at risk, workarounds, and business deadlines.
4. **Assess duration and trend:** impact start time, spread speed, burn rate, and recoverability.
5. **Compare against severity criteria:** use the agreed matrix and note which criteria are met.
6. **Make the decision:** incident commander or delegate upgrades/downgrades; if no incident commander exists yet, use fallback escalation rules.
7. **Update systems:** incident record, coordination channel, tickets, dashboards, and relevant routing.
8. **Communicate the change:** state old level, new level, timestamp, reason, impact, and next steps.
9. **Reassess:** schedule the next review time or trigger conditions for another upgrade/downgrade.
10. **Preserve timeline:** record data and decision-maker for post-incident review.

Never let a severity change exist only in verbal conversation. Other teams, newly joined responders, and the incoming shift need to see the latest decision in the incident record.

## 8. Roles and Authority

| Role | Responsibility in Severity Changes |
|---|---|
| On-call / detector | Report signal, provide scope data, and propose escalation when criteria are met |
| Service owner | Confirm technical impact, journeys, dependencies, and recoverability |
| Incident commander | Coordinate, decide or confirm severity per policy, and allocate resources |
| Product / business owner | Evaluate customer consequences, deadlines, workarounds, and risk tolerance |
| Communications / support lead | Update customers, support teams, and stakeholders per authority |
| Security / data owner | Engage whenever security, privacy, or data integrity risks exist |

In severe situations, on-call responders should have authority to trigger emergency workflows per policy even if an approver cannot be reached immediately. Processes must clarify decision handoff and post-hoc review.

## 9. Combining Severity with Alert Routing

### Alert Severity as Routing Input

In alerting systems, labels like `severity: page`, `severity: warning`, or `severity: info` can select receivers. For example:

```yaml
route:
  receiver: platform-notifications
  routes:
    - matchers:
        - severity = "page"
      receiver: primary-oncall
      continue: false
    - matchers:
        - severity = "warning"
      receiver: service-team-channel
      continue: false
```

This is a condensed example; real configs must declare receivers and validate syntax against the Alertmanager version. Alert routing does not automatically dictate incident severity. Incident management can correlate multiple alerts and elevate incident severity when scope or consequences shift.

### Using Separate Rules for Prolonged Severity

For conditions needing time-based escalation, create another rule with a longer `for` clause or a separate expression for a more severe state. For example, one warning rule detects queue age exceeding 10 minutes; one page rule detects queue age exceeding 20 minutes and persisting long enough. Ensure both rules have appropriate labels and inhibition to avoid redundant notifications.

```yaml
groups:
  - name: order-queue-severity
    rules:
      - alert: OrderQueueDelayed
        expr: order_queue_oldest_message_age_seconds > 600
        for: 3m
        labels:
          severity: warning
          service: order-processing
        annotations:
          summary: "Order queue delayed over 10 minutes"

      - alert: OrderQueueCriticallyDelayed
        expr: order_queue_oldest_message_age_seconds > 1200
        for: 2m
        labels:
          severity: page
          service: order-processing
        annotations:
          summary: "Order queue delayed over 20 minutes"
```

The second rule represents a more severe condition. It does not mutate the first alert's labels; both rules can fire simultaneously. Inhibition can suppress warning notifications while the same service's page alert fires, provided warning alerts remain visible in the UI and do not mask an independent situation.

### Do Not Use Dynamic Labels to Simulate Changing Severity

In Prometheus, an alert instance is identified by its label set. Changing `severity` from warning to page changes the fingerprint; the warning alert may resolve and a new page alert appears. That works when using two distinct rules, but it is not a continuous stateful incident severity update.

For an open incident, update severity inside the incident management system and send an escalation notice. Keep alert rules stable to measure symptoms; let the incident process manage overall severity based on multiple sources of evidence.

## 10. Real-World Example: Checkout Spreading from One Region to Many

Suppose the checkout service starts experiencing elevated 5xx error rates in one region:

**Phase 1 — Narrow scope:**

- Only one region sees 7% failed requests; other regions are healthy.
- A small fraction of customers are impacted; traffic can shift to healthy regions.
- Commerce On-call investigates and monitors regional SLIs.
- Initial level may be SEV3 or equivalent per internal policy.

**Phase 2 — Expanding scope:**

- Error rates climb in three regions; overall successful checkout rate drops noticeably.
- Traffic-shifting workaround runs out of capacity.
- Error budget burns rapidly and users cannot complete transactions.
- Incident commander upgrades to SEV2, pages payment and platform teams, and updates stakeholders.

**Phase 3 — Critical impact:**

- All regions are affected; payment transactions enter inconsistent states.
- Risk of duplicate orders or need for manual reconciliation.
- Incident escalates to SEV1 per data-impact and reach criteria.
- Prioritize mitigation, halt new mis-stated transactions, mobilize data specialists, and update communications.

**Phase 4 — Mitigation and downgrade:**

- New errors drop after rollback and traffic shift.
- Synthetic checks and RUM confirm primary regions are operational.
- However, transactions still require reconciliation and backlogs remain.
- Incident commander can downgrade from SEV1 to SEV2 once immediate risk is controlled, while keeping the incident open and assigning owners to clear backlogged data.

**Phase 5 — Closure:**

- SLIs stay stable across an appropriate observation window; backlogs and erroneous transactions are resolved.
- No new users are affected; redundancy is restored.
- Incident downgrades further or closes per agreed criteria; follow-up action items continue tracking separately.

This example shows severity can climb rapidly as scope and consequences shift, yet should only drop after verifying both service quality and remaining backlog work.

## 11. Recording Severity Changes

Every upgrade or downgrade should have a brief entry in the incident timeline.

| Field | Required Content |
|---|---|
| Incident ID | Incident identifier |
| Old and new level | e.g., SEV3 → SEV2 |
| Timestamp | Timestamp with timezone or UTC |
| Decision owner | Incident commander or authorized delegate |
| Reason | Scope, consequences, duration, trend, or recoverability |
| Evidence | Dashboards, SLIs, RUM, synthetics, traces, or business data |
| New impact | Affected users, regions, transactions, or data |
| Next action | Mobilized teams, workaround, communications, and next reassessment time |

Example update entry:

```text
10:24 UTC — Severity changed SEV3 -> SEV2
Decision owner: Incident Commander
Reason: checkout failures expanded from one region to three regions;
valid transaction success fell below the service objective for 12 minutes.
Evidence: regional SLI dashboard and synthetic checks.
Action: engage Payment and Platform on-call; reassess scope in 10 minutes.
```

When downgrading, record which recovery conditions were verified and which risks remain. Never use vague reasons like "everything looks fine."

## 12. Common Mistakes

- **Relying solely on duration:** critical incidents need immediate escalation on appearance, even if only lasting one minute.
- **Relying solely on error percentage:** ignores user count, transaction type, corrupted data, and workarounds.
- **Counting alerts instead of blast radius:** many alerts may share one cause; one alert can impact a wide audience.
- **Downgrading the moment one metric normalizes:** ignores backlogs, stuck data, dependencies, and unverified regions.
- **Equating severity with priority:** a ticket with an urgent deadline does not necessarily make the incident higher severity.
- **Using one severity for both alerts and incidents:** confuses routing and reporting when multiple alerts feed one incident.
- **Mutating severity labels arbitrarily:** generates new fingerprints and can trigger unwanted firing/resolved transitions.
- **No decision owner:** teams send conflicting updates or wait on each other while impact grows.
- **Not logging reasons:** incoming shifts cannot tell why severity changed.
- **Closing incidents immediately when alerts resolve:** misses stuck transactions, corrupted data, or unresolved consequences.

## 13. Practice Exercise

Pick a service with a critical journey, such as checkout, login, or data sync. Use this hypothetical scenario: an error initially affects 3% of requests in one region for 4 minutes; it then spreads to three regions, impacting 25% of transactions for 15 minutes; finally traffic is rerouted, but a backlog remains.

1. Determine the initial severity and list supporting evidence.
2. State concrete conditions that trigger a severity upgrade as scope expands.
3. Identify which scenarios require immediate escalation without waiting out a timer.
4. Describe who has authority to change levels and which teams must be engaged.
5. After traffic recovers, list the checks required before downgrading severity.
6. Write two incident timeline updates: one upgrade and one downgrade, with timestamps, reasons, evidence, and actions.
7. Propose alert routing config for warning/page and how to avoid duplicate notifications when the stricter rule also fires.

Ask someone else acting as incident commander to read the evidence and make an independent decision. If two people choose different levels, clarify criteria, denominators, scope, and authority in the severity policy.

## Escalation / Downgrade Policy Template

The following YAML template serves as a reference for teams to align criteria. Thresholds and durations must be calibrated to real services, SLOs, and incident policies; this is not a mandatory schema for any specific tool.

```yaml
severity_policy:
  service: checkout
  owner_team: commerce

  levels:
    SEV1:
      triggers:
        - critical_journey_unavailable_wide_scope
        - confirmed_data_integrity_risk
        - security_or_privacy_emergency
      response:
        - incident_commander
        - service_oncall
        - platform_oncall
        - business_communications

    SEV2:
      triggers:
        - significant_user_impact
        - rapid_slo_error_budget_burn
        - workaround_unavailable_or_failing
      response:
        - service_oncall
        - service_owner

    SEV3:
      triggers:
        - limited_scope_with_workaround
        - secondary_journey_degraded
      response:
        - assigned_service_owner

  escalation:
    immediate_if:
      - impact_scope_expands_to_multiple_regions
      - data_integrity_risk_confirmed
      - critical_journey_stops
    reassess_when:
      - impact_duration_exceeds_service_threshold
      - slo_burn_rate_increases
      - mitigation_fails

  downgrade:
    require:
      - user_impact_contained
      - critical_sli_stable_for_defined_window
      - synthetic_checks_pass
      - backlog_and_data_reconciliation_have_owners
      - incident_commander_approval

  record:
    fields:
      - previous_severity
      - new_severity
      - changed_at
      - decision_owner
      - reason
      - evidence_links
      - remaining_risks
      - next_review_at
```

When adopting this, replace illustrative conditions with quantitative or qualitative criteria approved by the organization. Attach dashboards and runbooks to each service, and verify that escalation workflows function after hours and when the first approver does not respond.

Upgrading or downgrading severity is an operational decision grounded in new evidence. When scope widens, consequences intensify, or duration pushes risk beyond acceptable limits, escalate early enough to mobilize resources. Once impact is contained and stable recovery is verified, you can step down the response level while continuing to clear remaining work. Recording reasons and decision-makers enables consistent shift handoffs and helps organizations refine policies after every incident.

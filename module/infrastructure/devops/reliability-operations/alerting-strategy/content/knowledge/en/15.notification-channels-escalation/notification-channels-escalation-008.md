# Verifying Resolution Notifications Reach the Incident Tracking Destination

An alert only completes its notification lifecycle when the person tracking the incident receives the resolution signal in the exact place where they received the initial alert. If firing notices arrive in the on-call channel yet resolved notices are disabled, routed to another receiver, or split into a brand-new thread, responders may keep investigating an already-recovered issue. Conversely, if the system auto-closes an incident merely because an alert momentarily stopped firing before remediation finished, operations can lose track of unfinished follow-up tasks.

Therefore, test both the start-of-incident path and the end-of-incident path. Alerts must be re-evaluated, transition state accurately, generate resolved notifications per receiver config, land in the right channel or incident record, link to the active tracked event, and present recovery evidence. Alert resolution must also remain distinct from confirmed incident closure.

## Learning Objectives

After this lesson, learners can:

- Explain the difference between alert firing, alert resolved, and incident closed.
- Verify whether a receiver sends resolved notifications and supports end-state updates.
- Keep identity, labels, routes, and grouping stable so resolved notices attach to the right incident.
- Design resolved payloads with timestamps, scope, recovery signals, and links to the tracked incident.
- Verify threads, tickets, or incident records receive resolution notices in the exact location.
- Test the full lifecycle from firing, acknowledgement, and recovery through resolved and policy-compliant incident closure.

## 1. Three States That Should Not Be Confused

In alerting operations, at least three states must stay distinct:

| State | Meaning | Who or What Confirms? |
|---|---|---|
| Alert firing | Alert rule condition holds true and the alert instance is active | Rule evaluation engine and alert manager |
| Alert resolved | Condition no longer holds or alert instance ended per evaluation logic | Monitoring system / alert manager |
| Incident closed | Incident is mitigated, impact verified, required tasks finished, and closed per procedure | Incident owner or authorized role per policy |

Alert resolved is a technical signal that the alerting condition stopped firing. It does not prove every user has recovered, data has been reconciled, or post-incident work is complete. For instance, 5xx rate may drop below threshold for five minutes while a backlog remains, failed transactions still need replay, or certain regions have not fully recovered.

Accordingly, resolved notifications should update alert status and provide technical evidence. Incident closure must follow your organization's separate recovery verification and follow-up sign-off workflow.

## 2. Notification Lifecycle from Firing to Resolved

A typical flow includes:

1. Alert rule enters firing once the expression holds for the required duration, including any `for` clause.
2. Alertmanager receives the alert and applies routing, grouping, inhibition, and silences.
3. Receiver dispatches the firing notification to the on-call channel or incident system.
4. On-call responder acknowledges, investigates, and logs an incident/ticket if needed.
5. Recovery causes the alert rule to stop returning the firing alert instance.
6. Alertmanager receives the resolved state and creates an update notification per receiver policy.
7. Resolved notification lands in the same receiver/channel/thread or incident record being tracked.
8. Responder verifies recovery, updates incident state, and completes follow-ups.

Resolved notifications can be disrupted by receiver config, routes, group timing, templates, integrations, or active silences. Thus, seeing an alert turn resolved inside the Prometheus or Alertmanager UI is not enough to conclude the end-of-incident path works.

## 3. Configuring Receivers to Send Resolved Notifications

In Prometheus Alertmanager, many receiver integrations expose a `send_resolved` option. Check your specific integration type and enable it if you want notifications sent when alerts resolve. Never assume every integration shares the same default or supports identical behavior; verify against your exact version and receiver docs.

Slack receiver example:

```yaml
route:
  receiver: default
  routes:
    - matchers:
        - team="payments"
      receiver: payments-oncall

receivers:
  - name: payments-oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/slack_webhook_url
        channel: '#oncall-payments'
        send_resolved: true
```

`send_resolved: true` instructs the integration to dispatch a notification upon alert resolution. The secret path shown is illustrative; never write webhook URLs or tokens directly into committed config files. For webhooks, email, PagerDuty, or ticketing systems, verify their resolved-notification options and how the integration represents end-state events.

Some receivers or external tools handle resolution by updating an existing message/incident; others emit a new notification. Exact behavior depends on the integration and target API capabilities. Confirm actual behavior using a test alert.

## 4. Keep Alert Identity and Routing Stable

Resolved notifications can be correlated accurately to firing events only when alert identity and metadata stay consistent.

Elements to keep stable:

- `alertname` does not change between firing and resolved.
- Labels identifying service, environment, region, cluster, team, and severity retain the same meaning.
- Route matchers continue directing the alert to the same receiver across its lifecycle.
- Grouping labels do not change unexpectedly.
- Templates use the same key or reference to link messages/incidents if the integration supports in-place updates.

In Alertmanager, an alert's fingerprint derives from its name and label set. If a label changes while an alert is active, the system treats it as a new alert instance: the old instance resolves while the new one starts firing. For example, flipping `team="payments"` to `team="commerce"` can send the old instance's resolved notice and the new instance's firing notice down completely different routes.

Never embed changing metric values, timestamps, or request IDs inside labels. Put measurement values in annotations to avoid minting fresh identities on every evaluation.

## 5. Ensure Resolved Notifications Reach the Active Tracking Destination

To verify the right destination, audit the entire routing chain:

1. Which labels did the firing alert carry and which route matched?
2. Which receiver sent the firing notification?
3. Upon resolution, did labels and grouping keys stay intact?
4. Does the current route still match the exact same receiver?
5. Does the receiver enable `send_resolved` and does the integration support it?
6. Does the target system update the same thread/ticket/incident or post a fresh message?
7. Which channel or incident ID is the on-call engineer watching, and do they have permission to view the resolved notice?

When an alert fans out to multiple receivers via `continue: true`, decide which receivers must get resolved notices. For instance, the owning team and an incident coordination group might both receive firing alerts; if both monitor until recovery, test both resolution paths. If coordinators only need incident-open notices, design an explicit status-update workflow and state clearly who confirms completion.

Do not check channel names alone. Verify the exact workspace, room, project, queue, escalation policy, or incident record. A notification landing in a matching channel name inside a test workspace is still not where production on-call engineers look.

## 6. Designing Resolved Notification Content

Resolution notices should tell recipients which alert recovered, in what scope, at what time, and what signal proves recovery.

Recommended fields:

| Field | Content | Example |
|---|---|---|
| Status | `RESOLVED` or equivalent end-state label | `RESOLVED: CheckoutHighErrorRatio` |
| Incident/reference | ID or link to tracked incident | `INC-4821` |
| Service/scope | Service, environment, region, cluster | `checkout / production / ap-southeast-1` |
| Timestamps | Start and end times | `Firing 10:42 UTC; resolved 11:08 UTC` |
| Duration | How long the alert stayed firing | `26 minutes` |
| Recovery evidence | Current value and normalized condition | `5xx 0.3%, below 2% threshold` |
| Related signals | SLI, latency, backlog, or synthetic check | `Checkout success 99.7%; queue age 2 minutes` |
| Next action | Check for remaining backlog or transactions to reconcile | `Confirm backlog cleared before closing incident` |

Never write "service fully recovered" solely because one metric stopped firing. When evidence is incomplete, use precise phrasing like "Alert resolved; verify backlog and pending transactions."

## 7. Example Template Showing Both Firing and Resolved

Alertmanager notification payloads can contain groups with both firing and resolved alerts. Templates should iterate over alerts so mixed groups do not lose details.

Illustrative Go template example:

```gotemplate
{{ define "payments.title" }}
{{ if gt (len .Alerts.Firing) 0 }}
{{ len .Alerts.Firing }} firing alert(s) for {{ .GroupLabels.service }}
{{ else }}
Resolved alert(s) for {{ .GroupLabels.service }}
{{ end }}
{{ end }}

{{ define "payments.message" }}
{{ if gt (len .Alerts.Firing) 0 }}
FIRING:
{{ range .Alerts.Firing }}
- {{ .Labels.alertname }} | {{ .Labels.environment }} | {{ .Labels.region }}
  {{ .Annotations.summary }}
  Started: {{ .StartsAt }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{ end }}

{{ if gt (len .Alerts.Resolved) 0 }}
RESOLVED:
{{ range .Alerts.Resolved }}
- {{ .Labels.alertname }} | {{ .Labels.service }} | {{ .Labels.region }}
  {{ .Annotations.summary }}
  Ended: {{ .EndsAt }}
{{ end }}
{{ end }}
{{ end }}
```

This is a conceptual example; template binding and available functions vary by Alertmanager configuration. When a group holds both firing and resolved alerts, titles and bodies must reflect both clearly. Avoid printing only `.CommonLabels` or a single generic summary if alerts span multiple regions or distinct runbooks.

## 8. Linking Resolved Notifications to the Active Incident

If chat channels or incident systems support updating an existing message/thread/record, use the stable reference mechanism offered by the integration. Options include:

- Updating or replying inside the original thread using message timestamp or thread ID.
- Updating the incident record via the incident ID created on firing.
- Sending a resolved webhook event carrying the same deduplication key or alert fingerprint used by the target integration.
- Linking to the existing incident instead of spawning a brand-new incident for the resolution event.

Field names, keys, and semantics differ across integrations. Never assume `alertname` or fingerprint automatically becomes an external incident ID. Verify whether your adapter/connector persists the mapping between alert group, alert fingerprint, and message/incident reference.

If the integration cannot update messages in place, the resolved notice must still arrive in the tracked channel with enough references for responders to locate the incident. Avoid posting bare "resolved" messages missing service, alertname, or incident ID that leave responders guessing which incident ended.

## 9. Handling Flapping Alerts That Resolve and Refire

An alert can resolve and quickly refire when a metric oscillates near a threshold, producing rapid bursts of end and start notices.

To prevent incident state thrashing:

- Pick thresholds and `for` windows matched to natural variance.
- Define stable recovery criteria, potentially requiring sustained time below threshold.
- Use hysteresis or separate trigger/recovery thresholds if your tooling supports them.
- Keep incidents open until owners verify recovery criteria and clear backlogs.
- If an alert refires during monitoring, update the active incident per policy instead of accidentally spawning a new incident.

Never lengthen `for` or loosen thresholds solely to suppress notifications if doing so delays real outage detection. Balance state stability against response speed.

## 10. Distinguish Resolved Notifications from Acknowledgement and Escalation

These states denote different facts:

- **Acknowledged:** A human accepted responsibility or confirmed seeing the alert.
- **Escalated:** Alert/incident moved to another tier or team due to lack of handling, missed SLA, or needed authority.
- **Resolved:** Alert condition is no longer firing according to monitoring.
- **Closed:** Incident closed after owner verification per procedure.

An acknowledged alert can still be firing. An escalated incident can subsequently resolve. A resolved alert does not automatically clear pending escalations or close an incident. Define clear integration rules—for example, resolved notifications update incidents to "Monitoring recovered — verification required," and the incident owner closes once remaining criteria pass.

## 11. Example Receiver and Route Configuration

```yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
      receiver: payments-oncall

receivers:
  - name: payments-oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/slack_webhook_url
        channel: '#oncall-payments'
        send_resolved: true

  - name: default-notifications
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/default_webhook_url
        channel: '#alert-triage'
        send_resolved: true
```

This example shows the same receiver handling both firing and resolved notifications. Secret URLs are file references, not literal tokens. Before rollout, confirm routes match intended labels, channels are actively monitored production channels, receiver integrations support `send_resolved`, and templates clearly display status.

When routing to multiple receivers with `continue: true`, test each integration independently. Never assume enabling `send_resolved` on one receiver enables it on another.

## 12. End-to-End Lifecycle Testing

A complete test must exercise both start and end transitions:

1. **Prepare:** Use staging or a test alert, test receiver, and non-production incident record.
2. **Trigger:** Drive the alert expression into firing; verify notification reaches the expected receiver, channel, thread, or incident record.
3. **Verify content:** Check alertname, labels, severity, service, region, timestamps, measured values, dashboard, and runbook.
4. **Acknowledge:** Confirm the responder can claim it and incident ID/reference is recorded if supported.
5. **Recover:** Return the metric to normal long enough for the rule to resolve.
6. **Check receiver:** Verify the receiver dispatches the resolved notice without accidental suppression from silences or route changes.
7. **Check destination:** Open the exact channel/thread/incident record; confirm the resolution notice attaches to the right incident rather than creating an unwanted new one.
8. **Verify evidence:** Confirm resolved content shows timestamps, scope, and recovery metrics; check related SLIs or synthetic probes as needed.
9. **Close incident:** Follow owner closure rules instead of auto-closing on resolution alone if backlog or follow-up remains.
10. **Test recurrence:** Refire the alert and verify the system updates the incident/thread per policy.

Also test edge cases: firing succeeds while resolved fails; receiver changes mid-incident; labels mutate; mixed firing+resolved alert groups; active silences; receivers lacking resolved support; and incidents closed before alert recurrence.

## 13. Troubleshooting Missing Resolution Notifications

When an alert resolves yet responders see no resolution message, check in order:

1. Did the alert instance actually resolve in Alertmanager, or merely vanish from dashboards due to query/retention limits?
2. Does the receiver integration set `send_resolved: true` or the equivalent option?
3. Does the integration support resolved events for this notification type?
4. Does the resolved alert's route still match the same receiver? Did any labels change?
5. Did a silence, inhibition, grouping rule, or mute policy alter notification dispatch?
6. Do Alertmanager or receiver logs show send errors, retries, or API rejections?
7. Did the target system receive the event but fail to update the thread/incident due to missing mapping or permissions?
8. Are responders watching the right workspace, channel, project, or incident queue?

If the notification was sent yet failed to update the incident, separate transport failures from mapping errors in the target integration. Record alert fingerprint/group key, send timestamp, receiver, endpoint response, and incident reference per logging policy. Never include secrets or personal data in investigation reports.

## 14. Common Mistakes

- **Forgetting to enable resolved notifications:** Alert changes state while the receiver only sends firing. Enable and test `send_resolved` or equivalent.
- **Equating resolved with incident closed:** Backlogs, reconciliations, or follow-ups remain unfinished. Keep verification and closure separate.
- **Different routes for firing vs. resolved unintentionally:** Mutating labels or unstable matchers send resolution to a different receiver. Keep identity and routing labels stable.
- **Resolved notices missing references:** Responders cannot tell which incident ended. Include alertname, service, scope, and incident ID/link.
- **Sending resolved to only one receiver in fan-out:** Coordinating teams miss recovery despite receiving firing. Test every receiver by role.
- **Templates showing only overall status:** Mixed groups hide which specific instance resolved. List every alert and its status.
- **Auto-closing incidents prematurely:** Metric dips below threshold while users or jobs remain impacted. Require recovery criteria and owner sign-off.
- **Skipping recurrence tests:** Closed incidents spawn disconnected records when alerts refire. Test reopen vs. new-incident rules.
- **Skipping permission and channel verification:** Events dispatch yet nobody on shift can see them. Verify using real shift roles/accounts.

## 15. Pre-Enablement Checklist for Resolved Notifications

- [ ] Alerts maintain stable identity and labels across their full lifecycle.
- [ ] Firing and resolved routes reach the right receiver/channel per role.
- [ ] Integrations support resolved events and enable `send_resolved` or equivalent.
- [ ] Every receiver in a fan-out is tested individually for resolution.
- [ ] Templates distinguish firing vs. resolved and enumerate every alert in a group.
- [ ] Notifications carry service, environment, region, timestamps, and incident reference.
- [ ] Technical recovery evidence and dashboard/runbook links are included.
- [ ] Responders receive resolved updates in the exact channel/thread/project/incident record.
- [ ] Alert resolution does not auto-close incidents while verification or follow-ups remain.
- [ ] Route changes, silences, receiver errors, mixed groups, and alert recurrence have been tested.
- [ ] Logs and metrics exist to troubleshoot notification dispatch and incident-update errors.

### Applied Exercise

An alert `CheckoutHighErrorRatio` fired and created incident `INC-4821` in the incident tracker. The responder acknowledged and is following the `#oncall-payments` thread. After a rollback, 5xx rate drops to 0.2% for 10 minutes and Alertmanager marks the alert resolved. However, the responder sees no resolution notice in the thread.

Answer the following:

1. What should you inspect in Alertmanager and the receiver?
2. Why check route labels and `send_resolved`?
3. What minimal content should the resolved message include to tie to `INC-4821`?
4. Can the incident be closed immediately upon alert resolution?

**Suggested Answer:** Check whether the alert instance actually resolved, whether the receiver enables `send_resolved`, whether the integration supports resolved events, whether the route still matches `payments-oncall`, whether labels/grouping keys stayed unchanged, notification send logs, and target permissions/channel. Content should include resolved status, alertname, service, environment/region, start/end timestamps, the 0.2% 5xx metric, incident ID `INC-4821`, and links to thread/runbook. Do not close the incident solely on alert resolution; verify checkout success, backlogs, failed pending transactions, and procedural follow-ups first.

## Conclusion

Resolution notifications are an essential part of the alerting lifecycle. Verify receivers support and enable resolved dispatch, keep identity/labels/routes stable, design templates carrying recovery evidence and links to the tracked incident, and test every receiver from firing through resolved in the real thread or incident record. Finally, separate alert resolution from incident closure so work finishes only after owners confirm recovery and complete required steps.

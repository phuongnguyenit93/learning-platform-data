# Designing Notification Templates Suited for Mobile and Chat Channels

An alert can be detected accurately and still fail operationally if the recipient cannot quickly understand what is happening or what to do. On-call engineers often read pages on a lock screen, watch, or phone while on the move. Meanwhile, chat channels can display more detail, yet recipients still need to grasp severity, impact scope, and the first action without reading a long paragraph.

In `DEVOPS_ALERTING_STRATEGY`, notification content is part of the alerting pipeline. Templates must preserve accurate context from SLI/SLOs, services, and impact scope while adapting to the constraints of each channel. This lesson covers designing content for push notifications, SMS, and chat; prioritizing information order; building templates; and testing notifications on real devices.

## 1. Start from the Decision the Recipient Needs to Make

Before writing content, determine what the recipient needs to do after reading the notification. Pages usually require immediate acknowledgment and impact mitigation. Tickets or follow-up alerts require review, owner assignment, and completion within a timeframe. A notification that only says “metric exceeded threshold” without indicating impact or action forces the on-call engineer to hunt for context in multiple places.

Every critical notification should answer these questions in order:

1. **What is happening?** Alert name and primary symptom.
2. **Which service and where?** Affected service, environment, region, or route group.
3. **How urgent is it?** Page, warning, or ticket; is immediate response needed?
4. **What is the impact?** Affected SLI/SLO, error rate, latency, request volume, or business flow.
5. **What to do first?** Verify impact, inspect dashboard, or execute the mitigation step in the runbook.
6. **Who is responsible and where to look further?** On-call team, owner, runbook, and dashboard.

Not every channel needs to display all these fields upfront. Mobile devices need the shortest possible summary; chat can display details in structured blocks. However, channels must remain consistent on the meaning of alertname, severity, service, status, and action.

## 2. Prioritizing Content Order

An effective notification template usually has three layers:

- **Recognition layer:** status, severity, and incident name. This is what the recipient sees first.
- **Decision layer:** service/region, measured impact, and first action.
- **Investigation layer:** dashboard, runbook, logs/traces, and additional metadata.

Good recognition content example:

```text
[PAGE] Checkout payment errors in ap-southeast-1
```

Less helpful example:

```text
Alert firing: CheckoutHighErrorRate
```

The second example only tells you a rule is firing. The recipient still has to figure out the service, scope, and severity. The technical alert name can be kept on a secondary line or in metadata for searchability.

Put the most critical information at the start of the title and the top of the body. Some devices or apps truncate long content; do not place urgency, service name, or action at the bottom of the notification.

## 3. Designing for Push Notifications and Mobile Screens

Push notifications typically show only a title and a few lines of body text. Recipients may view them from a lock screen, where space is limited and content may be hidden by privacy settings. Therefore:

- Title states severity and service or primary symptom.
- First line states affected region/flow and key indicator.
- Use short sentences, clear verbs, and a single first action.
- Put runbook or dashboard links in expanded details if the channel supports them.
- Do not require recipients to memorize alert codes or look up metric names to understand the issue.
- Do not rely solely on color, icons, or emoji to convey severity.

Example push for a page:

```text
Title: [PAGE] Checkout payment failures
Body: 5xx reached 8.2% in ap-southeast-1 over 5m. Verify impact and open runbook Checkout Fast Burn.
```

Example push for a follow-up alert:

```text
Title: [WARNING] Checkout burning error budget
Body: Burn rate 3.2x over 2h. Plan investigation during business hours; view SLO dashboard.
```

User details, transactions, or error messages can be sensitive when shown on a lock screen. Include only the minimum data needed; require authentication to view logs, traces, or incident details.

## 4. Designing SMS and Plain-Text Content

SMS has length limits and can be split into multiple segments when exceeding provider or character-encoding limits. Accented Vietnamese characters may use a different encoding than GSM-7, reducing characters per segment. Therefore, do not rely on a single fixed character limit across all carriers and gateways.

For SMS:

- Put severity, service, and symptom first.
- Use team-agreed abbreviations; avoid obscure internal shorthand for on-call.
- Keep one short, stable, safe URL if a link is truly needed.
- Never send full stack traces, instance lists, or payloads.
- Ensure the message remains understandable if the URL is truncated or the recipient cannot open the link.
- Test Vietnamese rendering, actual length, and multi-part segmentation across gateways.

Example:

```text
[PAGE] Checkout: 5xx errors 8.2% in ap-southeast-1/5m. Verify impact, open runbook: ops.example/r/checkout
```

For other plain-text channels, keep the same structure as push notifications but use clear field labels like `Service`, `Scope`, `Impact`, and `Action` so recipients can scan quickly.

## 5. Designing Notifications in Chat Channels

Chat channels such as Slack, Microsoft Teams, or similar tools can display titles, structured fields, links, and action buttons. Even with more space, do not turn notifications into a raw dump of all labels or annotations.

A scannable chat layout includes:

1. **Header:** status and alert name.
2. **Summary:** service, environment, region, and severity.
3. **Impact:** current indicator, threshold, and evaluation window.
4. **Action:** first step or acknowledgment prompt.
5. **Links:** runbook, dashboard, and incident/ticket.
6. **Group context:** related alerts, firing/resolved counts, and start times.

Example chat notification for a page:

```text
🚨 PAGE — CheckoutHighErrorRate

Service: checkout (production)
Scope: ap-southeast-1 / payment
Impact: HTTP 5xx = 8.2% (threshold 2%) over 5 minutes
Started: 10:24 ICT

First action:
1. Verify error rate and traffic on the SLO dashboard.
2. Check the payment gateway dependency and latest deployment.
3. Follow mitigation steps in the runbook.

Owner: Payments on-call
Runbook: https://ops.example/runbooks/checkout/high-error-rate
Dashboard: https://metrics.example/d/checkout-slo
Incident: https://incidents.example/INC-2048
```

Example follow-up ticket:

```text
🟡 WARNING — CheckoutSLOSlowBurn

Service: checkout (production)
Impact: burn rate 3.2x over 1 day; no page condition yet
Trend: error budget declining faster than planned

To do: investigate cause, inspect latency by route, and propose remediation.
Owner: Payments team
Due: per high-priority ticket SLA
Ticket: https://issues.example/OPS-582
Dashboard: https://metrics.example/d/checkout-slo
```

When a group has many alerts, display the count and key scopes first. If listing individual alerts, cap the initial lines and link to a detail page for the rest.

## 6. Distinguishing Page, Warning, and Resolved

Status must be communicated explicitly in words, not just color or icons:

| Status | How to express | Meaning to recipient |
|---|---|---|
| Page / critical firing | `[PAGE]` or `IMMEDIATE RESPONSE REQUIRED` | Acknowledge and act per on-call procedure |
| Warning firing | `[WARNING]` or `MONITORING NEEDED` | Investigate or create work within SLA |
| Ticket created/updated | `[TICKET]` | Task assigned with owner and due date |
| Resolved | `[RESOLVED]` or `RECOVERED` | Alert condition cleared; check incident status if post-incident tasks remain |
| Silenced / inhibited | Display in alert management UI if needed | Notification is temporarily muted or suppressed by an inhibition rule |

Never send a resolved notification with the exact same wording as firing without stating clearly that the service recovered. If an alert resolves while an incident remains open, content must distinguish metric state from incident state.

## 7. Templates for Alertmanager

Alertmanager passes notification group data to templates. Common fields include `.Status`, `.CommonLabels`, `.CommonAnnotations`, `.Alerts.Firing`, `.Alerts.Resolved`, `.GroupLabels`, and each alert's timestamps. Templates must match the receiver and how that receiver renders content.

Example plain-text template for chat notifications:

```gotemplate
{{ define "ops.chat.message" -}}
{{- if eq .Status "firing" -}}
[FIRING]
{{- else -}}
[RESOLVED]
{{- end }} {{ .CommonLabels.alertname }}

Service: {{ .CommonLabels.service }}
Environment: {{ .CommonLabels.environment }}
Severity: {{ .CommonLabels.severity }}
{{- if .CommonLabels.region }}
Region: {{ .CommonLabels.region }}
{{- end }}

{{- if .CommonAnnotations.summary }}
Summary: {{ .CommonAnnotations.summary }}
{{- end }}
{{- if .CommonAnnotations.description }}
Details: {{ .CommonAnnotations.description }}
{{- end }}
{{- if .CommonAnnotations.runbook }}
Runbook: {{ .CommonAnnotations.runbook }}
{{- end }}

Firing: {{ len .Alerts.Firing }} | Resolved: {{ len .Alerts.Resolved }}
{{- range .Alerts.Firing }}
- Started: {{ .StartsAt }}
  {{- if .Annotations.summary }} {{ .Annotations.summary }}{{ end }}
{{- end }}
{{- end }}
```

This example assumes the notification group contains alerts sharing `service`, `environment`, and `severity`; if a group contains differing values, those fields will not appear in `.CommonLabels`. Configure `group_by` appropriately or iterate over each alert to display individual labels. Template functions and fields must be checked against your running Alertmanager version.

Specific receivers may require a `title`, `text`, `message`, or custom JSON payload field. Separating content templates from receiver configuration lets you reuse the same semantics across chat and plain text while formatting appropriately for each integration.

## 8. Keeping Grouped Notifications Readable

Alertmanager grouping combines multiple alerts from the same incident into one notification group. Templates should distinguish shared group data from per-alert data:

- `.CommonLabels` and `.CommonAnnotations` hold only values identical across every alert in the group.
- `.GroupLabels` describes the labels used to form the group.
- `.Alerts.Firing` contains alerts currently firing in the group.
- `.Alerts.Resolved` contains resolved alerts included in the notification.

For example, if `group_by` is `[alertname, service, region]`, one notification can summarize multiple instances/pods within the same service and region. If `region` is omitted, a notification may span multiple regions; the template must list the region per alert so impact scope is not hidden.

Do not repeat the entire shared summary for every alert. Put shared context at the top, then list differentiating alerts such as route, instance, or error class. If the group is very large, display the total count, a few representative items, and a link to the detailed alert view.

## 9. Using Clear Time and Timezones

Notifications must help the on-call engineer determine when the incident started and how long it has lasted. Standardize display formatting:

- Use timestamps with an offset or explicitly state the timezone, e.g. `10:24 ICT (UTC+7)`.
- If on-call teams span multiple countries, prefer ISO 8601 or display both UTC and local schedule time.
- Distinguish alert `startsAt` from the time the notification was sent.
- When showing durations, include clear units such as `12 minutes` or `1 hour 5 minutes`.
- Avoid putting current time into labels; timestamps belong in content or timestamp fields.

Do not assume all recipients are in the same timezone. If the paging tool can display times in each user's timezone, preserve the original timestamp with its offset so the system converts accurately.

## 10. Placing Links in the Right Spot with the Right Scope

A good notification does not need to embed all investigation data. It needs to take recipients to the right sources:

- **Runbook:** first verification and mitigation steps.
- **SLI/SLO dashboard:** metrics, error budget, traffic, and latency over the right time range.
- **Log/trace query:** pre-filtered by service, region, route group, and time.
- **Incident or ticket:** where owner, updates, and decisions are recorded.
- **On-call schedule:** identify the currently responsible team/person if policy permits.

Links should open the exact service, region, and time window of the alert. Avoid generic links to the monitoring homepage that force on-call engineers to re-select filters. Never include tokens, passwords, or credentials in URLs. Respect recipient permissions; an inaccessible link slows down response.

## 11. Safe Content and Data Protection

Notifications are frequently forwarded, archived in chat, or displayed on lock screens. Send only the data necessary for action:

- Do not send access tokens, API keys, passwords, cookies, or authorization headers.
- Do not include request payloads, payment details, or personal data in push/chat.
- Do not put full stack traces or error messages containing dynamic IDs into titles.
- Use a stable `error_class` instead of free-form exception messages.
- Use links to access-controlled logs/traces when detailed investigation is needed.
- Verify whether external receivers store notification content in compliance with organizational data policies.

If sensitive information must be scrubbed, do it at the source or notification processing layer before dispatching to channels. Do not rely on recipients not forwarding messages.

## 12. Readability, Accessibility, and Localization

Notifications must be readable on small screens and independent of any single app's rendering quirks:

- Use short titles, clear field labels, and active sentences.
- Do not rely on red/yellow/green color as the sole signal; explicitly write `PAGE`, `WARNING`, or `RESOLVED`.
- Emoji are only secondary cues; content must still be understandable if emoji fail to render.
- Avoid all-caps text and unexplained acronym chains.
- Use consistent terminology for service, region, error budget, burn rate, and runbook across every channel.
- Keep natural language clear, while leaving metric names, labels, or alertnames untranslated when needed for technical lookup.
- Check fonts, diacritics, line wrapping, and links on mobile apps.

If an organization has multilingual on-call teams, localized notification variants can be generated, while machine-readable fields such as `alertname`, `service`, `severity`, and routing labels retain standard values.

## 13. Preventing Repeated Notifications from Drowning Signal

Good content still causes fatigue if the same incident sends too many times. Pair content with grouping and delivery cadence configuration:

- Use `group_by` to aggregate alerts sharing the same operational scope and cause.
- Choose `group_wait` long enough for related alerts to coalesce into the first notification without delaying pages excessively.
- Use `group_interval` to send updates when group membership changes.
- Use `repeat_interval` to remind about still-firing alerts per policy.
- Use narrowly scoped inhibition to suppress secondary notifications when a higher-level alert already explains the issue.
- Use time-bounded silences with owners; notifications or dashboards should indicate when alerts are silenced if that affects on-call decisions.

Do not use shorter text to hide alert spam. If a group contains hundreds of alert instances, review label identity, grouping, and rule quality. Notifications should summarize scale accurately rather than repeating the same sentence hundreds of times.

## 14. Example Channel-Based Route Configuration

Example Alertmanager routes separating pages and follow-up alerts:

```yaml
route:
  receiver: chat-default
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: mobile-oncall
      group_wait: 10s
      repeat_interval: 30m
    - matchers:
        - severity="warning"
      receiver: chat-operations
      repeat_interval: 8h
```

`mobile-oncall`, `chat-operations`, and `chat-default` are illustrative receiver names; each receiver must be configured with real integrations. Repeat policies must align with the paging tool and acknowledgment workflow. Not every receiver supports the same fields or content formatting.

If an alert needs to go to multiple channels simultaneously, routing configuration or orchestration must ensure the same alert does not create duplicate incidents. Define which channel is for waking people up, which is for preserving context, and which is for investigation coordination.

## 15. Testing Notifications on Real Devices and Channels

Testing templates in an editor is not enough. Send test notifications through staging receivers to the actual devices and channels the on-call team uses.

Minimum test cases:

1. Page with a long title: severity and service still appear when truncated.
2. Accented characters (e.g., Vietnamese): push, SMS, and chat render fonts, diacritics, and line breaks cleanly.
3. SMS exceeding length limit: check segmentation, encoding, and delivery cost.
4. Alert group spanning multiple regions: notification clearly identifies each alert's region.
5. Resolved alert: recovery status is clear and not confused with a closed incident.
6. Notification group missing a common label: template does not show wrong values or confusing blank fields.
7. Runbook/dashboard links: open with correct filters and recipient permissions.
8. Lock screen: does not expose request payloads, sensitive IDs, or credentials.
9. Chat channel lacking block/formatting support: plain-text fallback remains readable.
10. Receiver failure or timeout: retries, delivery status, and notification failure alerts are observable.
11. Repeated alert or group change: recipients can distinguish new pages, updates, and reminders.
12. On-call acknowledgment: alert/incident can be acknowledged properly with an audit trail.

Save screenshots or recordings of test notifications to review with on-call engineers. Check both iOS and Android if the organization uses multiple device types, as preview lengths and rendering vary.

## 16. Pre-Release Template Checklist

For every notification channel, verify:

- Does the title state status, severity, and service/symptom?
- Does the preview carry enough info for the recipient to decide on action?
- Is service, environment, region, or route group scope clear?
- Does impact include measured value, threshold, window, and appropriate unit?
- Do pages include first action, owner, and runbook?
- Do tickets include owner, priority, due date, and issue link?
- Is resolved clearly distinguished from a closed incident?
- Do grouped notifications distinguish common fields from per-alert details?
- Do timestamps include timezones; do links match scope and contain no secrets?
- Does content protect data, read cleanly on mobile, and have a plain-text fallback?
- Has the template been tested through real receivers and devices?
- Do repeat, grouping, inhibition, and acknowledgment behave as expected?

Designing notification templates suited for mobile and chat channels helps on-call engineers grasp incidents in the first few seconds, understand scope, and know the next action. When content is prioritized, properly tailored per channel, preserves group context, and protects sensitive data, notifications become a reliable part of the incident response workflow.

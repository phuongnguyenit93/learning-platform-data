# Preventing Sensitive Data from Appearing in Labels and Notifications

Operational alerts often traverse multiple systems: applications emit metrics, Prometheus or Grafana evaluates rules, Alertmanager or notification policies route them, and content is sent to chat, email, pagers, ticketing, and archival history systems. A label or annotation seemingly meant only for investigation can be copied into time series, alert history, webhook payloads, email subjects, tickets, delivery logs, and third-party vendor storage.

Therefore, labels and notifications must never be treated as safe places for raw data. User emails, phone numbers, access tokens, session cookies, authorization headers, request bodies, payment details, or customer identifiers must not appear in metric labels, alert labels, annotations, or notification templates. Alerting guidance should provide enough context to act while keeping sensitive data inside systems with appropriate access controls and retention periods.

## Learning Objectives

After this lesson, learners will be able to:

- Identify sensitive data that can leak into metric labels, alert labels, annotations, and notification payloads.
- Distinguish labels used for identity/routing from annotations used for investigation context.
- Design label schemas using allowlists, normalized values, and bounded cardinality.
- Author Prometheus/Grafana alert rules and templates that keep sensitive data out of outbound messages.
- Protect URLs, runbook links, dashboard variables, webhooks, and credentials.
- Apply data minimization, source redaction, access control, and retention.
- Automate testing to catch secrets, PII, and forbidden fields before releasing rules.
- Respond to incidents where sensitive data has already appeared in alerts or notifications.

## 1. Trace the Full Path of Alerting Data

A sensitive value can enter at any step in the pipeline:

```text
Request / event / exception
          |
          v
Instrumentation and exporter
          |
          v
Metric labels / log fields / trace attributes
          |
          v
Prometheus or Grafana query and alert rule
          |
          v
Alert labels + annotations
          |
          v
Alertmanager / Grafana notification policy
          |
          v
Template + webhook/email/chat/pager payload
          |
          v
Ticket, incident history, audit log, archive, vendor system
```

Controlling only at the template step is too late if data was already written to the time-series database or alert history. Conversely, scrubbing metrics at the source is not enough if notification templates attach URLs, labels, or exception text containing sensitive data.

Identify all storage and replication points: scrape endpoints, remote write, federation, rule evaluation logs, alert state history, notification retries, dead-letter queues, chat exports, email archives, ticket attachments, and vendor systems. Each point may have different access controls, storage locations, and retention periods.

## 2. Classify Data Before Designing Alerts

Apply your organization's data classification. The following table is a reference framework; classification names and examples should be adapted to internal policy.

| Data category | Examples | Handling in alerts |
|---|---|---|
| Public | Published product names, public service status | Usable if it does not reveal additional internal details |
| Internal | Service name, environment, region, cluster alias, team owner | Include only where recipients are appropriate; normalize values |
| Confidential business/infra | Strategic customer names, internal hostnames, detailed topology, account/project IDs | Restrict per operational need; prefer normalized service or region codes |
| Personal data | Emails, phone numbers, names, personal IP addresses, linkable user IDs | Do not put in labels or routine notifications; look up in controlled systems |
| Highly sensitive data | Health, financial, payment details, government IDs, private content | Never put in alert payloads; access only via approved workflows and systems |
| Authentication secrets | Passwords, API keys, bearer tokens, cookies, private keys, webhook URLs with tokens | Strictly never write to labels, annotations, URLs, or messages; use a secret store |

A value that is not a person's name can still be sensitive data. Tenant IDs, customer IDs, IPs, transaction IDs, or hostnames can link to an organization or individual when combined with other data. Hashing an identifier does not automatically make it anonymous; a stable hash can still track the same subject over time.

When unsure whether a field is permitted in an alert, exclude it by default and use a non-sensitive event reference to look up details in an access-controlled system.

## 3. Distinguish Metric Labels, Alert Labels, and Annotations

Three concepts are often conflated:

| Component | Role | Data risk |
|---|---|---|
| Metric labels | Distinguish time series and enable querying/aggregation | Values are stored with the series, can propagate via remote write/federation, and increase cardinality |
| Alert labels | Identify alert instances, grouping, routing, inhibition, and severity | Can be copied into alert history, group keys, and notification payloads |
| Annotations | Summary, description, runbook links, and context for on-call | Can be forwarded verbatim into emails, chat, tickets, or webhooks |

Labels are not a dumping ground for investigation data. Keep only operational dimensions with controlled value sets, such as `service`, `environment`, `region`, `team`, and `severity`. Annotations can hold helpful context, yet must still obey data classification because they are commonly sent outside the rule evaluation engine.

Do not assume annotations are more private than labels. A template may render both; an integration may store the entire payload. Always inspect the actual payload sent to each receiver.

## 4. Fields That Must Never Enter Alerts

Never place the following into metric labels, alert labels, annotations, or notification bodies unless an explicit, approved exception workflow exists:

- Passwords, API keys, OAuth access/refresh tokens, bearer tokens, session IDs, or cookies.
- Authorization headers, signed URLs, private keys, database connection strings, or webhook URLs containing credentials.
- Emails, phone numbers, full names, street addresses, dates of birth, and personal identifiers.
- Payment card numbers, CVVs, bank accounts, or transaction data capable of identifying customers.
- Request/response bodies, form submissions, query strings, or exceptions containing user data.
- Raw SQL with sensitive literals, command lines containing secrets, or file paths containing usernames.
- Request IDs, trace baggage, or transaction IDs if they allow linkage to personal data or secrets in other systems.

Even if a notification only goes to an internal channel, messages can be exported, forwarded, stored in tickets, or accessed by bots and third-party apps. "Internal" does not mean "permitted to contain any data."

## 5. Designing Labels with an Allowlist

A label should answer operational questions like which service, which environment, which region, and which team owns it. Define an allowed schema rather than accepting arbitrary attributes from requests or events.

Example allowed label schema:

```yaml
allowed_alert_labels:
  - alertname
  - service
  - environment
  - region
  - cluster
  - team
  - severity
```

Values should be normalized to finite vocabularies:

| Label | Illustrative valid values | Unacceptable |
|---|---|---|
| `service` | `checkout`, `identity`, `catalog` | Full URLs, endpoints, or customer names |
| `environment` | `production`, `staging`, `development` | Cloud account names containing sensitive identifiers |
| `region` | `ap-southeast-1`, `eu-west-1` | IPs or user location coordinates |
| `team` | `payments`, `platform`, `data` | Personal emails or employee names |
| `severity` | `page`, `warning`, `info` | Free-form values from requests |
| `operation` | `create_order`, `authorize_payment` | URLs with query strings or raw payloads |

Avoid dynamic labels such as `user_id`, `email`, `phone`, `session_id`, `request_id`, `order_id`, `customer_name`, `raw_path`, `query`, `exception_message`, and `authorization`. These fields both risk data leakage and create huge cardinality.

If per-customer/tenant analysis is needed, prefer aggregation in a controlled data layer or use an approved grouping bucket. Do not put stable tenant IDs on every metric; pseudonymous codes can still identify specific customers.

## 6. Keeping Labels Stable and Cardinality Bounded

Every label combination creates a separate time series. Putting `request_id` or `user_id` into labels can grow series counts roughly linearly with requests or users. This increases memory, storage cost, and query load while multiplying where sensitive data is stored.

Unsafe example:

```promql
http_requests_total{
  service="checkout",
  user_id="user-92831",
  email="person@example.com",
  request_id="req-7fa2..."
}
```

Safer design example:

```promql
sum by (service, environment, region, operation, code_class) (
  rate(http_requests_total[5m])
)
```

In the second example, data is aggregated by operational dimensions. `operation` and `code_class` must come from a finite vocabulary normalized during instrumentation. Never use raw URLs or status messages as labels.

Do not rely on `label_replace()` as a general security control. It can rename or extract labels, yet does not understand what PII or secrets look like and can leave sensitive parts in the output. Sanitize at the source and enforce allowlists before metrics are exported.

## 7. Designing Safe Alert Labels and Annotations

Alert labels should serve identity, grouping, and routing. Annotations should provide symptoms, scope, and next actions without repeating request data.

Example Prometheus rule:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{service="checkout", code=~"5.."}[5m])
          )
          /
          sum by (service, environment, region) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 0.05
        for: 5m
        labels:
          service: checkout
          environment: production
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio is elevated"
          description: "The 5xx ratio is above the configured threshold for 5 minutes in {{ $labels.region }}. Review the service dashboard and runbook."
          runbook_url: "https://runbooks.example.invalid/checkout-errors"
```

The example puts only normalized service, environment, team, severity, and region into the alert. It does not concatenate `email`, `user_id`, request bodies, or exception text into summary/description. The `.invalid` domain is a documentation placeholder; replace it with an approved internal runbook URL before deploying.

In real rules, ensure the expression preserves the labels referenced in annotations (such as `region`). If an aggregation drops that label, the annotation may render empty. Label retention must balance routing, investigation, and cardinality.

## 8. Notification Templates Should Render Only Approved Fields

Templates are an important security boundary. Avoid automatically rendering all labels or annotations if they might include unreviewed fields.

Example allowlist-based Alertmanager template:

```gotemplate
{{ define "safe.alert.title" -}}
[{{ .CommonLabels.severity }}] {{ .CommonLabels.alertname }} — {{ .CommonLabels.service }}
{{- end }}

{{ define "safe.alert.body" -}}
Environment: {{ .CommonLabels.environment }}
Team: {{ .CommonLabels.team }}
{{ range .Alerts }}
- Region: {{ .Labels.region }}
  Summary: {{ .Annotations.summary }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- end }}
```

This is an illustrative template example. Verify group data structures and how your integration invokes templates in your Alertmanager version. Render only fields covered by a data contract; avoid looping over all `.Labels` or `.Annotations` without schema enforcement.

With Grafana Cloud Alerting, apply the same principle to notification templates and contact points: select only permitted labels/annotations; never append full payloads or raw query data into messages. Test template previews with dummy data containing canary markers to confirm forbidden fields do not appear.

## 9. Keeping Sensitive Data Out of URLs and Dashboard Links

URLs in annotations are frequently copied into chat, email, tickets, and logs. Never place sensitive data in:

- Query parameters, such as `?email=...`, `?user_id=...`, `?token=...`.
- Path segments containing customer names, account numbers, or identifiable transaction IDs.
- Signed URLs granting temporary access.
- Fragments or redirect parameters containing session/authentication state.

Prefer links to dashboards or runbooks filtered by service, environment, region, and time range. Responders authenticate through the platform's auth mechanism and inspect details in an RBAC-protected system. If linking to a specific event is necessary, use a random, short-lived correlation reference that confers no access solely from knowing the URL.

Never treat an unguessable URL as access control. Dashboards, log explorers, and ticketing systems must still enforce authentication, authorization, and auditing.

## 10. Secret Management for Receivers and Integrations

Chat webhook URLs, API tokens, SMTP passwords, and incident platform credentials are authentication secrets. Never put them in:

- Alert labels or annotations.
- Notification bodies, titles, or runbook URLs.
- Git repositories, rule files, dashboard variables, or provisioning files in plaintext.
- Shell commands, debug logs, exception messages, or CI output.
- Screenshots, ticket attachments, or documentation examples with real values.

Use a secret manager, vault, or platform-supported secret reference mechanism. For example, config can reference a secret file instead of inlining the value:

```yaml
receivers:
  - name: platform-oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/platform_webhook_url
        channel: '#platform-oncall'
        send_resolved: true
```

File paths are examples; verify your integration and version support that field. Protect secret files with filesystem permissions, dedicated mounts, rotation, and auditing. Never print secret contents while debugging. For Grafana Cloud, use contact point secure settings/secret management or supported provisioning mechanisms; never commit tokens into provisioning YAML.

## 11. Perform Redaction as Early as Possible

Redaction in notification templates is only the last line of defense. Prevent sensitive data from entering telemetry right at instrumentation:

1. **In the application:** never attach raw requests, user identities, tokens, or exception messages to metric labels.
2. **In instrumentation/SDKs:** define attribute allowlists; strip unauthorized headers, query parameters, and payloads.
3. **In collectors/agents:** apply appropriate drop/transform processors for logs and traces; verify processor ordering so sensitive data is dropped before export.
4. **In rules:** aggregate only by safe labels; write annotations with controlled phrasing.
5. **In templates:** render only approved fields; escape untrusted data appropriately for the display context.
6. **In receivers:** validate payload schemas and strip out-of-contract fields before forwarding.

Do not rely solely on regex to catch all PII or secrets. Regex can miss encodings, format variations, fragmented data, or non-patterned secrets. Use schema allowlists as the primary control; scanners and redaction patterns are supplemental layers.

## 12. Where Should Diagnostic Data Live?

Responders still need deep investigation capabilities. The safe approach is keeping alerts lean and linking to protected diagnostic sources.

| Investigation need | Appropriate location | Protection requirements |
|---|---|---|
| Specific request | Log/trace store | RBAC, audit, appropriately short retention, and masking |
| Transaction data | Approved business system | Role-based access and access auditing |
| Detailed exceptions | Error tracking/log platform | Scrub PII/secrets before ingest; restrict viewers |
| Correlation between alert and trace | Opaque correlation ID or trace reference | Embed no PII; never turn the reference into a bearer credential |
| Runbook | Internal knowledge base | Authentication and team-based permissions |
| Dashboard | Monitoring platform | RBAC, tenant isolation, and filtering on safe dimensions |

A notification can say: "Elevated 5xx in checkout, region ap-southeast-1; see dashboard and inspect traces for the time window." Do not dump request bodies, customer emails, or tokens just to save one lookup step.

If using pseudonymous identifiers or HMAC to correlate events, evaluate re-identification risk, linkage scope, retention duration, access permissions, and key rotation. A stable HMAC can still track the same subject; never label data anonymous merely because the original identifier is hidden.

## 13. Controlling Logs, Traces, and Query Errors

An alert may not directly contain PII, yet a link to a dashboard might open a log panel showing raw payloads. Check what data becomes visible after a recipient opens the link.

- Scrub `Authorization`, `Cookie`, `Set-Cookie`, API keys, and credentials before logging.
- Drop or mask emails, phone numbers, addresses, account, and transaction fields per data policy.
- Do not log full request/response bodies by default.
- Avoid putting verbatim exception messages into annotations; exceptions can contain SQL parameters or user input.
- Inspect trace baggage and span attributes because they can propagate into trace search or exemplars.
- Check dashboard variables and URL queries so identifiers do not land in browser history, proxy logs, or referrers.
- Use sample/redacted events in runbooks and test fixtures.

A `DatabaseQueryFailed` alert should state the error category and affected service. Raw SQL, bind parameters, and connection strings belong in protected logging systems, not notifications.

## 14. Access Control, Retention, and Third-Party Sharing

Alert payloads are often copied across multiple systems with different policies. Before adding a receiver, establish:

- Who can view the channel, email list, ticket project, or incident workspace?
- Which bots, app integrations, and vendors receive the payload?
- Under what terms may payloads be indexed for search, exported, or used to train third-party features?
- How long are alert history, notification logs, tickets, and chat archives retained?
- Is there tenant isolation between environments/customers?
- Is data in transit and at rest protected per organizational policy?
- Do audit logs record who views or exports sensitive data?

Send only the minimum required fields to receivers. Do not post customer details into a broad channel just because the on-call team has access to that channel. If a receiver is a third party, use organization-approved integrations and approved data classes.

Retention for alerts and notifications should suffice for operations, investigations, and organizational obligations without keeping personal data longer than needed. Apply retention policies at each target system; deleting a chat message does not necessarily delete tickets, archives, or webhook logs.

## 15. Examples of Unsafe and Safe Notifications

**Unsafe:**

```text
ALERT: PaymentFailed
Customer: Nguyen Van A
Email: person@example.com
Card: 4111 1111 1111 1111
Authorization: Bearer eyJ...
Request: POST /pay?email=person@example.com&token=...
Exception: charge failed for account 123456789
```

The message above contains personal data, payment data, credentials, and request details. It must not be sent to chat or pagers; if it already appeared, handle it as a data exposure incident per organizational procedure.

**Safer:**

```text
[PAGE] PaymentAuthorizationFailureRateHigh
Service: payments
Environment: production
Region: ap-southeast-1
Failure rate: 7.2% over 5m
Affected operation: authorize_payment
Runbook: https://runbooks.example.invalid/payment-authorization
Dashboard: https://grafana.example.invalid/d/payments?var-environment=production
Correlation reference: evt-8f2c1a
```

The second notification contains only service, environment, region, operation type, aggregate metric, and a reference that does not directly identify a customer. URLs must still point to authenticated systems and contain no tokens or sensitive identifiers. The `.invalid` domains are placeholders.

## 16. Testing with Canaries and Payload Inspection

Do not rely solely on previewing a normal alert. Create test fixtures with synthetic markers to catch fields leaking through labels, annotations, or templates.

Example non-real markers:

```text
PII_CANARY_EMAIL_9f31@example.invalid
SECRET_CANARY_TOKEN_DO_NOT_USE_7c2a
```

A testing workflow:

1. Create synthetic metric/log/alert fixtures; never use production PII or secrets.
2. Inject canary markers into forbidden input fields in a test environment.
3. Run rule evaluation and generate notification previews or send to a mock receiver.
4. Capture final payloads at the destination, covering both firing and resolved.
5. Scan payloads to verify markers do not appear in labels, annotations, titles, bodies, URLs, or attachments.
6. Verify allowlisting: only approved fields are rendered.
7. Test template escaping and special characters to prevent Markdown/HTML injection.
8. Confirm logs/debug output and retry queues do not persist forbidden values either.

Never send canary strings shaped like real credentials to production systems; use synthetic values in staging and ensure they cannot accidentally be treated as active secrets.

## 17. Automating Policy Gates in CI

You can combine multiple verification layers:

- Schema allowlists for metric/alert labels.
- Denylist of risky field names such as `email`, `phone`, `token`, `password`, `cookie`, `authorization`, `user_id`, and `request_id`.
- Secret scanners across rule files, provisioning, templates, and test fixtures.
- PII pattern scanners across annotations and static template content.
- Template tests using mock payloads and output assertions.
- Rule linting to detect high-cardinality dynamic labels or references to unapproved fields.
- URL checks forbidding sensitive query parameters and signed URLs.

Illustrative policy description:

```yaml
alert_payload_policy:
  allowed_labels:
    - alertname
    - service
    - environment
    - region
    - cluster
    - team
    - severity
  forbidden_label_names:
    - email
    - phone
    - user_id
    - customer_id
    - session_id
    - request_id
    - token
    - password
    - authorization
    - cookie
  require_review_for:
    - tenant
    - account
    - transaction
    - hostname
```

This is an illustrative policy. Allowlists should be centrally managed and tailored to data classification. Field-name scanners alone are insufficient because sensitive data can appear under other names; inspect values, generation sources, and template outputs as well.

CI should block merges when confirmed secrets or forbidden fields are detected. For suspicious findings, require owner/security review rather than auto-ignoring. Never print detected secret values into CI logs; report only file, line, violation type, and a safe fingerprint.

## 18. Responding When Sensitive Data Leaks into Alerts

If PII or secrets are discovered in alerts, notifications, or metric labels:

1. **Stop further spread:** fix the rule/template or narrowly pause the route per incident procedure; ensure other critical alerts still deliver.
2. **Identify data type:** authentication secret, personal data, payment data, or infrastructure info; do not copy real values into incident tickets.
3. **Determine scope:** alert history, receivers, chat, email, tickets, webhook logs, remote write, archives, and exports.
4. **Revoke/rotate secrets:** if a credential leaked, revoke or rotate per procedure; do not merely delete the message.
5. **Restrict access and clean up copies:** coordinate with each system owner to delete/redact per retention, legal hold, and audit policies.
6. **Assess impact:** determine who may have accessed it, exposure duration, and potential data misuse.
7. **Report through proper channels:** escalate to security/privacy owners per organizational procedure.
8. **Prevent recurrence:** add schema gates, scanners, canary tests, and update instrumentation/templates.

Do not unilaterally delete logs/audits required for investigation. Secret revocation and copy cleanup must be coordinated with system owners. If personal or regulated data is involved, let authorized teams assess notification and remediation obligations.

## 19. Common Mistakes

- **Assuming internal channels are safe:** messages can be exported, forwarded, or read by third-party apps. Minimize data at the source.
- **Putting email/user ID in labels to debug:** creates sensitive time series and huge cardinality. Use aggregates and controlled lookups.
- **Putting verbatim exceptions into annotations:** exceptions can carry requests, SQL parameters, or tokens. Use normalized error classes/codes.
- **Printing all labels in templates:** new fields automatically leak into notifications. Render an allowlist.
- **Redacting only in notifications:** data is already stored in TSDB or alert history. Stop it at instrumentation and collectors.
- **Hashing an identifier and calling it anonymous:** stable hashes still correlate the same subject. Evaluate pseudonymization and re-identification risk.
- **Putting tokens in dashboard URLs:** URLs land in browser history, proxy logs, referrers, and notification archives. Use login and secret stores.
- **Using regex as the sole defense:** patterns can be bypassed or missed. Use schema allowlists and payload testing.
- **Testing firing only, skipping resolved/retries:** sensitive data may appear only in other templates or state branches. Test all notification types.
- **Deleting messages while forgetting copies:** tickets, archives, and webhook logs may retain the data. Reconcile all destinations/stores.

## 20. Checklist Before Releasing an Alert Rule or Template

- [ ] Data has been classified per organizational policy.
- [ ] Metric labels contain only allowlisted operational dimensions with bounded cardinality.
- [ ] No PII, secrets, tokens, cookies, request bodies, or raw exceptions in labels.
- [ ] Alert labels serve only identity, grouping, and routing.
- [ ] Annotations contain only summaries, scope, aggregate metrics, and safe guidance.
- [ ] Templates render allowlisted fields only, never dumping all labels/annotations.
- [ ] URLs contain no credentials, signed tokens, or sensitive identifiers.
- [ ] Runbooks/dashboards require authentication and appropriate RBAC.
- [ ] Receivers and vendors are approved for the data classification received.
- [ ] Secrets are managed via a secret store or secure settings, never in rules/templates/Git.
- [ ] Redaction occurs at source and collectors before export.
- [ ] Logs, traces, tickets, and alert history have appropriate access controls and retention.
- [ ] Canary tests confirm forbidden data does not appear in firing/resolved payloads.
- [ ] CI enforces schema gates, secret scanning, and template/URL checks.
- [ ] Incident response and credential rotation procedures exist for data leaks.

### Practice Exercise

An alert `PaymentAuthorizationFailureRateHigh` is sent to an on-call channel. The current template puts `customer_email`, `transaction_id`, raw exception, and a dashboard URL with query parameter `account_id` into the message. During one failure, the exception included `Authorization: Bearer ...`. Operations wants to preserve the ability to locate the exact transaction for investigation.

Answer:

1. Which fields must be removed from labels/annotations/notifications?
2. What information can be kept so responders can scope the incident?
3. How can transactions be looked up without putting identifiers into the channel?
4. What should be tested before releasing the new template?
5. If the notification was already sent to chat and ticketing, how should you respond?

**Suggested answer:** Remove email, transaction/account ID, raw exception, and bearer token from payloads; remove account ID from the URL. Keep `alertname`, `service`, `environment`, `region`, `operation`, `severity`, normalized error class/code, aggregate error rate, time window, and an approved opaque correlation reference. Responders log into the RBAC-protected transaction/log system and look up by reference; the reference must not itself grant access. Use canaries in staging to scan firing/resolved payloads, URLs, attachments, retry logs, and ticket integrations; run template allowlist and secret scanner checks. If already sent, stop further spread, rotate/revoke the token, coordinate with chat/ticket owners to clean up copies per policy, assess exposure scope, and report to security/privacy owners.

## Conclusion

Alerts need enough information to identify the service, scope, severity, and next action; they do not need raw user data or authentication secrets. Design labels via allowlists, keep cardinality finite, write controlled annotations, and render only approved fields in templates. Clean data at instrumentation, protect logs/traces and dashboards behind links, manage secrets via secret stores, and restrict access and retention across every receiver. Finally, test firing/resolved payloads with canaries and policy gates to catch leaks before rules ship.

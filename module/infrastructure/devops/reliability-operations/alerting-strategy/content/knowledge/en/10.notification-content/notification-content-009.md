# Stripping Secrets, Personally Identifiable Information, and Sensitive Content

Alert notifications often pass through many systems: Prometheus, Alertmanager, paging platforms, email, chat, webhooks, and incident management systems. Each hop can create additional copies in notification history, integration logs, retry queues, or recipient devices. If an alert contains an API key, session token, customer email, transaction payload, or sensitive internal details, an operational alert can become a data leak vector.

Designing safe notifications starts with collecting and transmitting only the minimum information needed for the on-call engineer to understand impact and start responding. Prevent sensitive data from entering metric labels, alert labels, and annotations at the source; apply structured filtering and redaction before dispatch; inspect templates and links; and verify every receiving channel. Hiding content only in the final template is not enough if the data has already been stored in time series, the alert API, or intermediate logs.

After this lesson, you can:

- Identify secrets, personal data, and sensitive internal information at risk of appearing in notifications.
- Pinpoint places where data can leak from instrumentation through to alerting receivers.
- Design data minimization, allowlist, and field-level redaction rules.
- Distinguish redaction, masking, and pseudonymization when correlation is required.
- Write labels, annotations, and templates that carry only safe operational context.
- Audit URLs, dynamic content, Markdown/HTML formatting, and webhook payloads.
- Test for leaks using synthetic canary data and respond properly if a notification has exposed sensitive data.

## 1. Why Notifications Are a Data Leak Surface

An alert can pass through many components before reaching the on-call engineer:

~~~mermaid
flowchart LR
    A["Application and exporters"] --> B["Metrics, logs, traces"]
    B --> C["Prometheus alert rule"]
    C --> D["Alertmanager"]
    D --> E["Templates and receivers"]
    E --> F["Pager, email, chat, webhook"]
    F --> G["History, tickets, and copies"]
~~~

At each stage, data can be logged, displayed, or forwarded. For example, an exception message might contain a full URL with an access token; an exporter puts that message into a label; Prometheus stores the string; Alertmanager puts the label into a notification; the chat integration saves the text in channel history. Removing the token in the template does not erase copies stored at earlier stages.

Locations to audit include:

- Metric labels and metric values.
- Alert labels, annotations, and external labels.
- Logs, trace attributes, exemplars, and linked debug info.
- Templates in Alertmanager or paging platforms.
- Dashboard URLs, query parameters, and deep links.
- Email subjects, chat messages, webhook bodies, and attachments.
- Webhook receiver logs, retry queues, dead-letter queues, and delivery history.
- Incident tickets, exports, screenshots, or forwarded copies.

Exposure risk depends on each system's configuration and access controls. Treat every field capable of appearing in a notification as data that may be copied outside the monitoring system's boundary.

## 2. Classifying Data Before Writing Alerts

Not all internal information carries the same risk. Organizations should establish a data classification policy and an allowlist of fields permitted per channel. The table below is a technical starting guide; specific rules must follow your organization's security and privacy policies.

| Data category | Examples | Handling in notifications |
|---|---|---|
| Authentication secrets | Passwords, API keys, access tokens, refresh tokens, session cookies, private keys, client secrets. | Never include in metrics, alerts, annotations, or notifications. Revoke/rotate if exposed. |
| Connection info with credentials | Database DSN with user/password, connection strings, signed URLs, Authorization headers. | Strip credentials and query tokens; use only dependency names or standardized error codes. |
| Personally identifiable information | Full names, emails, phone numbers, addresses, account IDs, customer IDs, device IDs. | Do not broadcast in general alerts; use aggregated counts or controlled reference IDs only if truly needed. |
| Transaction data | Card numbers, payment codes, orders, invoice contents, account details. | Never include transaction payloads or values in notifications; report only status and aggregated counts. |
| Domain-sensitive data | Health info, biometrics, financial data, or specially protected categories. | Do not send via standard on-call channels; use separately approved workflows and systems if required. |
| User-supplied content | Search queries, comments, filenames, form inputs, error strings containing input. | Never include verbatim in alerts; normalize into error types or event categories. |
| Internal infrastructure details | Admin addresses, network diagrams, sensitive hostnames, topology, vulnerability details. | Display only to the extent needed by authorized teams; link to access-controlled internal systems. |

IP addresses, device identifiers, or account identifiers may count as personal data depending on context and policy. Never assume a field is harmless just because it omits a person's name.

### Secrets and Personal Data Require Different Handling

Authentication secrets grant access. If exposed, prioritize revoking or rotating credentials, checking for unauthorized use, and invalidating related sessions.

Personal data may not grant direct access yet still creates privacy, misuse, or policy violation risks. Minimize recipient scope, restrict retention, and use only aggregated data or approved references.

Do not treat moving data into a private chat channel as a substitute for data minimization. Private channels still have members, copies, history, and retention policies that must be governed.

## 3. Data Minimization Principles

A good notification answers operational questions without exposing raw data:

1. Which service or dependency is having an issue?
2. What is the environment and impact scope?
3. What are the symptom, severity, and observed duration?
4. Which dashboard or runbook should the on-call engineer open?
5. Is there a safe reference ID to look up details in an access-controlled system?

Prefer:

- Standardized service, component, environment, and severity names.
- Region or cluster when needed to scope remediation.
- Bounded error codes or failure categories, without free-form messages.
- Aggregated counts, ratios, percentiles, or trends.
- Standard-formatted timestamps without personal data.
- Static or verified dashboard/runbook links without tokens.
- Random correlation IDs or internal incident IDs if policy permits.

Never include full requests, responses, headers, query strings, stack traces, SQL statements, payloads, or customer records in notifications. When on-call needs details, notifications should point to investigation systems with access control and auditing.

### Minimum Necessity Rule

For every field you intend to include in an alert, ask:

- Does this field help the recipient decide or act?
- Can it be replaced by an error category, aggregated count, or reference ID?
- Is the receiving channel authorized to view this field?
- Could this field hold user-controlled values?
- Does the value change continuously, increasing cardinality or alert churn?

If there is no clear answer regarding necessity and authorization, leave the field out of the notification.

## 4. Preventing Sensitive Data at the Source

The most effective measure is keeping sensitive data out of telemetry from the start.

### Designing Safe Metric Labels

Labels should be bounded, stable values used for analysis:

- `service`: checkout, payment, identity.
- `env`: production, staging.
- `region`: standardized region code.
- `status_class`: 2xx, 4xx, 5xx.
- `error_type`: timeout, dependency_unavailable, validation_failed.
- `team`: owning team.

Never use labels for:

- Email, name, phone number, or customer ID.
- Request body, query string, or exception messages.
- Authorization headers, cookies, API keys, or URLs with tokens.
- Per-request order IDs, session IDs, or UUIDs.

Metric labels are stored in time series and can appear in query APIs, dashboards, or alerts. Beyond data exposure risk, dynamic labels cause severe cardinality spikes.

### Normalizing Errors Before Emitting Telemetry

Instead of recording raw exceptions:

~~~text
Payment failed for customer@example.com using token=eyJ...
~~~

emit a standardized error category:

~~~text
error_type="payment_provider_timeout"
service="checkout"
dependency="payment-provider"
~~~

Detailed data needed for investigation can live in separately protected logs after stripping credentials and unneeded fields. Alerts should carry only the error type, occurrence count, and a link to access-restricted queries.

### Redaction at Instrumentation and Collector

Apply schema-based filtering where data is generated or ingested:

- Do not collect authentication headers, cookies, or payload fields unnecessary for observability.
- Strip query parameters that may contain tokens, auth codes, or personal data from URLs before logging.
- Normalize exceptions and error messages into cataloged error codes.
- Apply processor/redaction rules to logs and traces before exporting to external systems.
- Verify that exporters and libraries do not automatically attach user attributes or request context to metric labels.

Regex can help for some known formats, but it is not a complete solution. Credentials can appear under many field names, encodings, or nested structures. Prefer schema allowlists and structure-aware filters; test with representative data and update when schemas change.

## 5. Redaction, Masking, and Pseudonymization

These three techniques are not equivalent:

| Technique | How it works | When appropriate | Limitations |
|---|---|---|---|
| Redaction | Completely removes the value or replaces it with a deleted marker. | Credentials, free-form text, unnecessary fields. | Value cannot be recovered from the notification; retain separate evidence if investigations require it. |
| Masking | Hides part of the value, e.g., showing only the last few characters. | Cases where policy permits partial info for differentiation. | Remaining portion can still identify individuals or leak data; never use for authentication secrets. |
| Pseudonymization | Replaces identifiers with stable pseudonyms mappable via a separate mechanism. | Needing to link multiple events without displaying original identifiers. | Pseudonyms can still be re-linked; keys or mapping tables must be protected and access-restricted. |

For example, email masking turns an address into `a***@example.com`. This can still reveal information and is unsuitable for every channel. For general alerts, it is better to send only the total count of affected accounts.

If stable correlation is required, use a random reference ID or a token generated via keyed HMAC with a protected key. Never assume unkeyed hashes of emails, phone numbers, or small-space IDs are anonymous; others can run dictionary attacks and match them. Pseudonyms must still be treated as linkable data under security policies.

Never partially mask an API key, password, bearer token, or session cookie and send it in a notification. For secrets, the only safe option is excluding them from notifications altogether.

## 6. Designing Safe Labels and Annotations

Labels are used for identity, grouping, routing, and inhibition. They frequently appear in UIs, APIs, and templates. Therefore, enforce an allowlist for labels permitted to propagate into notifications.

Example of safe labels:

~~~yaml
labels:
  service: checkout
  team: checkout
  env: production
  region: ap-southeast-1
  severity: page
  error_type: payment_provider_timeout
~~~

Example of annotations containing only operational info:

~~~yaml
annotations:
  summary: "Checkout failing to complete payments on time"
  description: "Payment provider timeout rate exceeded threshold over 5 minutes in production."
  dashboard_url: "https://grafana.example.internal/d/checkout-health"
  runbook_url: "https://runbooks.example.internal/checkout/payment-timeout"
~~~

The addresses in the example are illustrative internal URLs. When deploying, use real approved links and verify access permissions. URLs must not contain access tokens, signed query parameters, or customer data.

Avoid labels such as:

~~~yaml
labels:
  customer_email: "customer@example.com"
  authorization: "Bearer example-secret"
  request_body: "..."
  exception_message: "..."
~~~

Even if the template does not render these fields, they still exist in alert data and can be queried via APIs or other receivers. Keep them out of alert labels.

### Annotations Must Also Be Filtered

Annotations do not determine fingerprints like labels do, yet they are usually displayed verbatim in notifications. Therefore, never put stack traces, full request URLs, user input, or payloads into annotations.

When using template variables like `$labels` or `$value`, determine exactly which labels are preserved and what data they can hold. A label considered safe on one metric may not be safe on another. Apply allowlists per alert class rather than printing all labels.

## 7. Templates and Dynamic Content

Templates can combine alert labels, annotations, and receiver data. Dynamic content must be treated as untrusted input, especially when sourced from applications or users.

Common risks:

- User-supplied strings injecting Markdown or HTML that break notification formatting.
- Filenames or URLs containing newlines that forge extra log lines.
- Strings containing `@channel`, `@here`, or mention syntax waking people unnecessarily.
- URLs with query tokens getting recorded in chat history or email.
- Templates dumping all labels, annotations, or stack traces without an allowlist.

Do:

- Use standardized fields instead of free-form text.
- Escape data according to HTML, Markdown, JSON, or log format context.
- Never concatenate user strings into URLs or template expressions without validation.
- Restrict mentions to an approved list of receivers.
- Keep templates structured, length-bounded, and equipped with fallbacks for missing fields.
- Never print the entire label set or entire payload just for debugging convenience.

Escaping prevents some formatting bugs and injections, but it does not replace redaction. An HTML-escaped token is still a leaked token.

## 8. Safe Investigation Links

Notifications should point to dashboards, runbooks, or queries that help the on-call engineer pinpoint the cause. Links must be designed not to carry secrets.

Never include in URLs:

- Access tokens, API keys, or session identifiers.
- Time-limited signed URLs or access signatures.
- Emails, customer IDs, or order IDs unless approved.
- Query strings containing search terms or user data.
- Exception text or request bodies.

Prefer static dashboard URLs with filter variables restricted to standardized labels. If a specific incident or trace must be opened, use a random reference ID and let the target system enforce access control before displaying details.

Never embed credentials in URLs assuming the link is only sent in a private channel. URLs can appear in browser history, proxy logs, analytics, referrer headers, and notification archives.

## 9. Controlling Receiving Channels and Access Permissions

Once content is sanitized, protect the delivery path and storage destinations:

- Use organization-approved receivers and integrations.
- Restrict channel membership based on role and operational need.
- Use dedicated, least-privilege webhook secrets with rotation mechanisms.
- Transmit data over TLS and protect integration secrets in a secret manager.
- Never log request headers or webhook credentials in application logs.
- Set retention policies on notification history, tickets, and delivery logs per policy.
- Audit export, forwarding, download, and device access permissions.
- Review memberships and receivers when teams change or integrations are decommissioned.

Do not share one webhook secret across multiple services if permissions can be separated. If an integration is compromised, revocation scope is smaller when credentials are isolated.

## 10. Testing for Leaks Before Deployment

Testing must verify the actual content reaching receiving channels, not just inspect template config. Use synthetic data—never real credentials or customer data—for testing.

### Creating Synthetic Canary Data

Prepare test values that carry no real access:

~~~text
CANARY_API_TOKEN_DO_NOT_USE_7F3A
fake.user@example.invalid
FAKE_SESSION_COOKIE_12345
FAKE_PAYMENT_REFERENCE_98765
~~~

Inject synthetic values into test inputs in staging or a test receiver, then verify they do not appear in:

- Alert labels and annotations.
- Prometheus/Alertmanager alert API or UI.
- Email, chat, and pager message bodies.
- Webhook payloads, receiver logs, and retry queues.
- Dashboard links, query parameters, and incident tickets.

If using secret scanning or DLP tools, configure them to detect canaries and sensitive patterns in test payloads. Never treat a lack of regex matches as absolute proof that no sensitive data is present.

### Test Matrix

| Scenario | Expected result |
|---|---|
| Exception contains token-like string | Alert shows only standardized `error_type`. |
| Request includes email or phone number | Notification contains no identifying values. |
| Input URL has query token | Link is stripped or normalized; no token in query. |
| User input contains Markdown/HTML/mention | Content is escaped or stripped; no unintended mentions triggered. |
| Annotation has field outside allowlist | Template does not render that field. |
| Alert has many labels | Only permitted labels appear in the notification. |
| Webhook fails and retries | Payloads and retry logs still contain no secrets or PII. |
| Unauthorized user opens notification | System denies access to restricted details. |
| Canary appears in test log source | Redaction pipeline blocks canary from reaching notification channels. |

### Testing After Changes

Whenever adding a label, annotation, receiver, template, or dashboard link, rerun the test suite. Instrumentation changes can also accidentally inject new fields into labels or trace attributes. Add schema checks and secret scanning to CI if the pipeline supports them.

## 11. Responding When a Notification Leaks Data

If a credential or sensitive data is found to have been dispatched:

1. **Identify data type and scope:** which field leaked, which alert, when, and which channels received it.
2. **Contain spread:** pause the offending rule or integration if necessary; restrict access to the notification and its copies.
3. **Revoke secrets:** rotate exposed API keys, passwords, or webhook secrets, or invalidate exposed sessions/tokens per procedure.
4. **Audit unauthorized usage:** review audit logs and related activity during the exposure window.
5. **Handle copies:** delete or restrict notifications, tickets, logs, and exports according to each system's capabilities and retention policy.
6. **Assess privacy impact:** escalate to security or privacy leads per internal procedure if personal data was involved.
7. **Fix the source:** remove the field from instrumentation, labels, annotations, templates, or URLs.
8. **Retest:** emit synthetic canaries and confirm no leaks remain across the entire pipeline.

Never copy an exposed secret into a ticket or report “for evidence”. Record the field name, credential type, scope, and timestamp; store sensitive evidence in approved, access-controlled systems.

## 12. Common Mistakes

- Hiding data only in templates while secrets still exist in metric labels or the alert API.
- Putting full exception messages, stack traces, or request payloads into annotations.
- Assuming data is safe because the chat channel is private.
- Partially masking an API key or token and sending it to the on-call engineer.
- Unkeyed hashing of emails or phone numbers and treating them as anonymized.
- Putting tokens into dashboard URL query strings.
- Printing all labels without an allowlist.
- Relying on simple regexes as the sole protection for all data formats.
- Failing to escape user-controlled content before placing it into Markdown, HTML, or logs.
- Testing templates without testing webhook retries, tickets, and notification history.
- Failing to rotate credentials after confirming a secret was sent to an inappropriate channel.

## 13. Pre-Enablement Notification Checklist

- [ ] Data classification and allowlists exist for labels, annotations, and templates.
- [ ] No passwords, API keys, tokens, cookies, private keys, or connection strings in telemetry and alerts.
- [ ] No unnecessary emails, phone numbers, names, account IDs, or personal payloads.
- [ ] Error text is normalized into error codes or failure categories.
- [ ] Dynamic and untrusted data is never printed directly into notifications.
- [ ] Variable or diagnostic values reside in filtered annotations.
- [ ] Dashboard and runbook URLs contain no credentials, signed queries, or personal data.
- [ ] Templates escape content for the target output format and restrict mentions.
- [ ] Receivers, webhook secrets, TLS, channel membership, and retention are controlled.
- [ ] Synthetic canaries tested across alert API, email, chat, pager, webhook, and tickets.
- [ ] Retry queues, delivery logs, and notification copies audited.
- [ ] Procedures exist for secret revocation and data exposure response.
- [ ] Any schema, rule, template, or receiver change triggers retesting.

## Conclusion

Notifications should carry only the minimum data needed for the on-call engineer to assess impact and begin handling. Prevent secrets and personal data at instrumentation, use stable allowlisted labels, keep dynamic content in filtered annotations, escape by context, and link to access-controlled investigation systems. Testing the entire pipeline with synthetic canaries catches leaks across the alert API, templates, webhooks, retries, and message history. If a secret is ever exposed, revoke or rotate it and audit all copies per security procedures.

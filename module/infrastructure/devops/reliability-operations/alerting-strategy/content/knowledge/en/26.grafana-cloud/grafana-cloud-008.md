# Connecting Alerts from Multiple Tools Through a Unified Receiver

In DEVOPS_ALERTING_STRATEGY, alerts can originate from Prometheus, Grafana, cloud platforms, CI/CD tools, database platforms, security systems, or external services. Each tool typically uses different naming conventions, payload schemas, severities, and delivery mechanisms. If every source dispatches directly to a separate group of recipients, on-call responders must watch multiple channels, struggle to recognize alerts sharing a root cause, and easily miss failures when one source changes configuration.

A unified receiver establishes a shared contract to ingest, normalize, route, and track alert states. Grafana Cloud can serve as the central observability and alerting hub in this architecture, paired with Alertmanager or an Alert Gateway layer to bridge sources that speak different protocols. The goal is to give on-call teams unified incident context, deliver notifications through the right channels, and maintain traceability back to the originating source.

## 1. Understanding Unified Receiver Architecture

A unified receiver is an entry point with an explicit contract for multiple alert sources. It receives events, authenticates senders, normalizes fields, assigns stable identifiers, suppresses duplicates, groups related signals, and forwards them to the right handler.

A reference architecture:

~~~mermaid
flowchart LR
    A[Prometheus / Alertmanager] --> G[Alert Gateway]
    B[Grafana Cloud alerts] --> G
    C[Cloud provider] --> G
    D[CI/CD and database tools] --> G
    E[Security and SaaS tools] --> G
    G --> N[Normalization, auth, dedup]
    N --> Q[Routing and correlation]
    Q --> H[Grafana Cloud / incident hub]
    H --> P[On-call / ticket / chat / email]
    H --> V[Dashboards and incident history]
~~~

The Alert Gateway in this diagram can be an internal webhook service, a central Alertmanager, or a managed integration endpoint supported by your platform. Choose an ingestion point aligned with the actual capabilities of your Grafana Cloud tenant and source tools. Never assume every Grafana contact point is an inbound webhook endpoint: contact points in Grafana Alerting primarily define outbound notification destinations. When external tools need to push alerts in, use a supported ingress/integration or place a gateway/adapter in front.

### 1.1. Separating Roles

| Component | Primary Role | Responsibilities |
|---|---|---|
| Source tool | Detects anomalous conditions | Evaluates metrics, logs, traces, events, or resource states. |
| Source Alertmanager | Manages alerts from Prometheus | Groups, deduplicates, inhibits, and routes alerts. |
| Alert Gateway / adapter | Ingests multiple protocols | Authenticates, validates schemas, normalizes, prevents duplicates, and forwards. |
| Grafana Cloud Alerting | Manages Grafana rules and notifications | Evaluates Grafana-configured rules and applies policies and contact points. |
| Incident/on-call hub | Coordinates human responders | Opens or updates incidents, identifies on-call shifts, tracks acknowledgments and resolution. |
| Contact point | Notification delivery channel | Delivers messages to chat, email, paging, or destination webhooks. |

A single system may combine several roles, but you must clearly define which system is the source of truth for alert state, which is the source of truth for incidents, and which is responsible for notification delivery. Otherwise, the same alert can be acknowledged in one place while continuing to page from another.

## 2. Choosing the Right Integration Model

Not every organization needs a custom-built gateway. Choose a model based on source count, protocol compatibility, security requirements, and desired control.

| Model | When Appropriate | Considerations |
|---|---|---|
| Grafana Cloud as central alert manager | Most rules already live in Grafana Cloud and remaining sources have supported integrations | Verify how each source ingests; contact points are outbound. |
| Central Alertmanager | Multiple Prometheus-compatible sources can send alerts via Alertmanager API/format | Manage tenancy, authentication, HA, retention, and API limits. |
| Alert Gateway in front of Grafana Cloud or incident hub | Sources have disparate webhooks/APIs or need schema normalization and security controls | The gateway becomes critical infrastructure requiring HA, queues, observability, and operations. |
| Direct source-to-receiver connections | Few sources, stable native integrations, and simple routing policies | Prone to duplicated rules and drift as source count grows. |

Before choosing, inventory all alert sources and confirm actual protocols: Prometheus Alertmanager webhooks, custom JSON webhooks, APIs, emails, or vendor integrations. Document payload limits, authentication, retries, resolved-state support, and delivery checks. Never design around an assumed generic endpoint for every service.

## 3. Building a Common Alert Contract

Different tools use different field names, so the gateway should translate them into a stable internal schema. The contract should separate identifying metadata from descriptive content.

| Standard Field | Meaning | Rule |
|---|---|---|
| `source` | Originating alerting tool | Bounded enum such as `prometheus`, `grafana`, `cloud-monitor`, `ci`. |
| `source_instance` | Source cluster or workspace | Use a stable identifier, never a request ID. |
| `alert_name` | Alert condition name | Standardize against a controlled catalog. |
| `status` | State | Normalize to `firing` or `resolved`; map other states with explicit rules. |
| `severity` | Response level | Map to a common set such as `critical`, `warning`, `info`. |
| `service` | Affected service | Pull from the service catalog or managed mapping. |
| `team` | Owning team | Use standardized team codes, never inferred from free text. |
| `environment` | Environment | Normalize to `production`, `staging`, `development`, or internal standard. |
| `cluster` / `region` | Infrastructure scope | Include when meaningful for routing or blast radius. |
| `fingerprint` | Stable alert identifier | Preserve from trusted sources or compute from stable fields. |
| `starts_at` / `ends_at` | Start/end timestamps | Use timezone-aware timestamps, normalized to UTC at rest. |
| `summary` / `description` | Human-facing details | Brief, describing impact and signal; never use as dedup key. |
| `runbook_url` | Remediation guide | Controlled link matching responder permissions. |
| `generator_url` | Link back to origin | Preserve link to original dashboard or event when available. |
| `labels` / `annotations` | Additional attributes | Bounded, stable labels; variable details in annotations. |

Illustrative normalized payload:

~~~json
{
  "schema_version": "1",
  "source": "prometheus",
  "source_instance": "prod-monitoring-a",
  "alert_name": "CheckoutHighErrorRate",
  "status": "firing",
  "severity": "critical",
  "fingerprint": "checkout-prod-a-high-error-rate",
  "starts_at": "2026-12-01T10:15:00Z",
  "ends_at": null,
  "labels": {
    "service": "checkout",
    "team": "commerce",
    "environment": "production",
    "cluster": "prod-a",
    "region": "ap-southeast-1"
  },
  "annotations": {
    "summary": "Checkout error rate exceeded SLO",
    "description": "5xx ratio breached threshold within the evaluation window.",
    "runbook_url": "https://runbooks.example.invalid/checkout/errors"
  },
  "generator_url": "https://monitoring.example.invalid/graph"
}
~~~

This is an illustrative schema, not a default Grafana Cloud payload. The gateway should validate `schema_version`, required fields, data types, and label vocabularies before accepting events. Never embed tokens, passwords, personal data, or sensitive request bodies in alert payloads.

### 3.1. Normalizing Severity and Status

Tools use varying levels: `P1`, `SEV1`, `page`, `critical`, `error`, `warning`, or `info`. Maintain an owned, versioned mapping table.

| Source Value | Normalized Level | Default Action |
|---|---|---|
| `SEV1`, `P1`, `page`, `critical` | `critical` | Page on-call team; open or update incident. |
| `SEV2`, `P2`, `high`, `warning` | `warning` | Ticket or scheduled notification per policy; page only if SLO and scope require. |
| `P3`, `low`, `info` | `info` | Store history or send digest; do not page by default. |
| `resolved`, `ok`, `recovered` | `resolved` | Update state for the previously opened matching fingerprint. |

Never map every HTTP error or every `error`-level event to `critical`. Severity must reflect urgency of response; incident priority may also consider blast radius, SLO burn, duration, and user count.

### 3.2. Keeping Fingerprints Stable

A fingerprint or dedup key must represent a single condition within a stable scope. It can be built from `source`, `alert_name`, `service`, `environment`, `cluster`, and `region`, depending on handling granularity. Add `instance` or `resource_id` only when responders genuinely manage each resource independently.

Never include the following in dedup keys: timestamps, current metric values, request IDs, trace IDs, descriptive text, URLs with dynamic query parameters, or webhook delivery IDs. Those values change on every evaluation and cause one incident to spawn many alerts.

If the source provides a stable fingerprint, retain it alongside source metadata for traceability. If generating a new fingerprint, version the algorithm and avoid changing it while incidents are open. An incompatible fingerprint change prevents incoming `resolved` alerts from matching earlier `firing` alerts.

## 4. Connecting Prometheus and Alertmanager

Prometheus typically dispatches alerts to Alertmanager. Alertmanager handles grouping, inhibition, silencing, and routing before delivering notifications to receivers. To consolidate multiple Prometheus deployments, use a central Alertmanager or a gateway accepting webhooks from each source Alertmanager.

Example webhook receiver sending alert groups to an internal gateway:

~~~yaml
route:
  receiver: unified-alert-gateway
  group_by:
    - alertname
    - cluster
    - environment
    - service
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: unified-alert-gateway
    webhook_configs:
      - url: https://alerts-gateway.example.invalid/v1/alertmanager
        send_resolved: true
~~~

The URL is a placeholder for an organization-operated endpoint. In production, configure TLS and authentication supported by your Alertmanager version, manage secrets via a secret store, restrict network access, and verify certificates. Setting `send_resolved: true` ensures the gateway receives resolution events to update state. Test real payloads because Alertmanager webhooks use a specific structure containing fields such as `receiver`, `status`, `groupLabels`, `commonLabels`, `commonAnnotations`, `externalURL`, and the `alerts` array.

The gateway must handle multi-alert groups. Never assume one HTTP request equals one alert instance. Unpack each alert by fingerprint, preserve group context, map `firing`/`resolved`, and ensure partial processing failure does not silently drop the rest of the group.

If running a central Alertmanager, clarify tenant or cluster ownership and prevent different sources from overwriting identifying labels. Enforce per-source authorization and never expose an unauthenticated alert-ingestion API on the public Internet.

## 5. Connecting Grafana Cloud and Other Tools

Grafana Cloud offers observability, alerting, notification policies, contact points, and integrations depending on your workspace plan and enabled features. Verify exact capabilities active in your tenant and API/UI version before choosing an ingestion path.

Common integration paths:

- **Grafana Cloud-managed rules:** metrics or logs are ingested into Grafana Cloud; rules evaluate in Grafana Alerting; notification policies select contact points to notify on-call teams.
- **External Prometheus/Alertmanager:** keep Alertmanager as a webhook sender or use a supported compatible endpoint; a gateway normalizes and forwards events to the coordination hub.
- **Cloud providers and SaaS services:** use official integrations when available; where payloads differ, adapters normalize them into the common schema.
- **CI/CD, database, and security tooling:** alert only on actionable conditions; map `service`, `team`, `environment`, and `severity` before sending to the unified receiver.
- **Webhooks from internal apps:** use authenticated endpoints with schema versioning and rate limits; prevent applications from injecting arbitrary uncontrolled labels or severities.

Contact points in Grafana Alerting configure outbound notification targets such as email, chat, paging, or webhooks. They sit on the outbound path from Grafana to recipients. If an external tool wants to push events into Grafana Cloud, check which inbound integrations/ingresses Grafana Cloud actually offers for your product tier; if none fit, use an Alert Gateway or incident-management integration as the bridge. Never treat an outbound contact point URL as an inbound alert API.

### 5.1. Notification Policies and Contact Points

Notification policies determine which contact point receives an alert based on labels, grouping, and policy structure. Design policies around owning teams and urgency, for example:

| Normalized Condition | Policy Branch | Contact Point |
|---|---|---|
| `severity=critical`, `team=commerce` | Commerce critical | Commerce on-call |
| `severity=critical`, `team=platform` | Platform critical | Platform on-call |
| `severity=warning`, `environment=production` | Production warning | Scheduled ticket/chat |
| `severity=info` | Informational | Digest or archive |

Keep `team`, `service`, `environment`, and `severity` consistent across all sources so policies evaluate uniformly. Provide a fallback route for alerts missing mandatory labels; route fallbacks to a shared triage group and emit a data-quality signal rather than silently dropping alerts.

Do not create a separate contact point per service when multiple services share the same receiving team. Align contact points with teams or on-call channels; let notification policies map conditions to destinations. This lets you swap notification channels without editing every source rule.

## 6. Deduplication and Incident Correlation

A database outage can trigger alerts simultaneously from Prometheus, the cloud provider, database monitoring, and the application. The unified receiver must distinguish:

- **Alert deduplication:** the same alert re-sent by retries or repeated evaluations; update the existing record by fingerprint.
- **Event correlation:** different alerts sharing a root cause linked into one incident.
- **Notification grouping:** multiple alerts presented in a single notification to reduce interruptions.
- **Incident deduplication:** multiple signals from different tools attached to one open incident.

Never merge all alerts for a service into one incident indefinitely. Correlation must account for time, scope, dependencies, root cause, and incident status. An independent failure in a second region may need its own incident despite sharing the same service.

When an alert resolves, the gateway must locate the open fingerprint/incident to update. If none is found, log an orphaned resolve event to investigate schema mismatches or delivery ordering. Late events must never accidentally reopen a closed incident; use timestamps, sequence/version numbers, or source state to enforce ordering.

## 7. Security and Reliability of the Ingestion Path

A centralized receiver becomes critical operational infrastructure. Design must protect both data and delivery guarantees.

| Risk | Control |
|---|---|
| Spoofed alerts from unauthorized senders | TLS, per-source tokens or HMAC signatures; rotate secrets and revoke access when sources retire. |
| Malformed or oversized payloads | Schema validation, size caps, max alerts per group, and strict rejection of invalid inputs. |
| Sensitive data exposure | Field allowlisting, redaction, and banning tokens/user data from labels or annotations. |
| Duplicates during retries | Idempotency keys by fingerprint and state; return consistent responses for already-processed requests. |
| Gateway or downstream outage | Durable queue, retries with exponential backoff and jitter, and dead-letter queue for unprocessable payloads. |
| Bursts overwhelming endpoints | Per-source/tenant rate limits, quotas, sensible batching, and backpressure. |
| Noisy neighbor starving other sources | Tenant isolation, separate quotas, and per-source error tracking. |
| Webhook loops | Tag source/origin, enforce hop counts, and never forward an event back to its originating endpoint. |

Never return HTTP 2xx before an event is durably persisted if the gateway cannot recover from process crashes. If processing asynchronously, acknowledge only after successful enqueueing; downstream workers can retry and deduplicate. For failing payloads, store redacted diagnostic metadata and route to a dead-letter queue to fix mappings.

## 8. Measuring Integration Quality

Do not measure only ingested alert counts. Measure the full path from source detection to responder receipt.

| Metric | Meaning |
|---|---|
| Ingest success rate by source | Percentage of valid requests accepted by the gateway. |
| Ingest-to-route latency | Time from receipt to routing decision. |
| Notification delivery latency | Time from alert firing to destination channel confirmation. |
| Retry and dead-letter count | Sources or payloads causing delivery failures. |
| Duplicate rate | Percentage of redeliveries deduplicated. |
| Unknown service/team rate | Health of metadata mapping and service catalog coverage. |
| Missing resolved rate | Firing alerts lacking a corresponding resolve within expected windows. |
| Notification failure rate | Failures at destination contact points or providers. |
| Alert-to-incident correlation rate | Effectiveness at grouping related signals into the right incident. |

Alert on the delivery pipeline itself: gateway receiving zero traffic, growing queues, worker errors, Grafana/incident hub rejections, failing contact points, or delivery latency breaching targets. Monitor the gateway via an independent channel so outages remain visible even if the main alerting path breaks.

## 9. Runbook When a Source Fails to Reach the Unified Receiver

1. **Identify source and scope.** Record `source`, workspace/cluster, alert name, start time, and fingerprint.
2. **Check the source side.** Confirm the rule is firing, Alertmanager routes to the right receiver, webhooks are firing, and no unintended silences or inhibitions exist.
3. **Check the gateway.** Inspect authentication, schema validation, HTTP status codes, request IDs, rate limits, and redacted logs.
4. **Check queues and adapters.** Verify requests were enqueued, workers are processing, retries are running, and inspect the dead-letter queue for failed payloads.
5. **Check the destination.** Confirm Grafana Cloud integrations or incident endpoints are healthy; inspect notification policies, contact points, credentials, and delivery errors.
6. **Check mapping.** Validate `service`, `team`, `environment`, `severity`, and `status`; alerts missing labels should land in an intentional fallback route.
7. **Recover safely.** Fix config or credentials, replay queued/DLQ payloads by fingerprint, and confirm no duplicate incidents are created.
8. **Close the lifecycle.** Send or process `resolved` states, verify incident updates, and record pipeline downtime.

Never bulk-replay payloads without verifying idempotency. Replaying can spawn duplicate incidents if fingerprints changed or resolved events were lost. During prolonged outages, notify on-call teams which sources are degraded and activate approved backup channels.

## 10. End-to-End Testing Before Scaling Up

Test every integration with redacted real payloads and verify outcomes at both the unified receiver and destination channels.

| Scenario | Expected Outcome |
|---|---|
| Firing alert from Prometheus Alertmanager | Gateway authenticates, splits alert group, and creates/updates alert with the right fingerprint. |
| Resolved alert from the same source | Matching alert/incident resolves; no new incident created. |
| Two sources report the same incident | Correlated/deduplicated per rules; links retained to both sources. |
| Missing `team` or `service` | Routes to fallback triage while logging a mapping error. |
| Unrecognized severity value | Mapped via safe rules or quarantined; never auto-escalated to `critical`. |
| Invalid schema or oversized payload | Rejected with safe logging or sent to DLQ; source receives actionable status. |
| Gateway timeout after enqueueing | Source retries, and idempotency blocks duplicate records. |
| Grafana/incident hub temporarily down | Queue holds events, retries with backoff, and pipeline alert fires. |
| Notification contact point fails | Delivery failure recorded and fallback policy applies. |
| Webhook loop | Gateway detects origin/hop count and breaks the loop. |
| One source sends a massive burst | Rate limits/quotas protect other sources and tenants. |

A test passes only when four checkpoints are confirmed: the alert entered the unified receiver, metadata normalized cleanly, routing picked the right team, and the notification/incident updated all the way to `resolved`. Seeing HTTP 200 on the sender does not prove an on-call responder received the notification.

## 11. Example: Connecting Alerts from Three Tools

An organization operates three sources: Prometheus detects API error rates, the cloud provider detects high database CPU, and CI/CD detects deployment failures. All three send to an Alert Gateway via appropriate integrations. The gateway maps:

- Prometheus: `service=checkout`, `team=commerce`, `environment=production`, `severity=critical`.
- Cloud provider: database resource mapped to `service=checkout`, `team=commerce`, `environment=production`, `severity=warning`.
- CI/CD: deployment pipeline mapped to the same service and team, with severity following deployment policy.

Grafana Cloud displays the signals on dashboards and uses notification policies/contact points to route normalized alerts to the commerce team. The incident hub can correlate alerts within the same timeframe once causality is confirmed. Responders see API errors, database saturation, and the failed deployment in one shared context while keeping links back to each source.

When the failed deployment is rolled back, CI/CD sends `resolved` for its fingerprint. When the database recovers, the database alert resolves independently. The API error-rate alert closes only when the API SLI/SLO returns within target. A `resolved` event from one source does not automatically close every alert on that service.

## 12. Unified Receiver Design Checklist

- [ ] Cataloged all sources, protocols, owners, and delivery paths.
- [ ] Clearly chosen ingestion point, alert-state store, and incident-management system.
- [ ] Verified actual Grafana Cloud inbound ingresses/integrations; avoided treating outbound contact points as inbound APIs.
- [ ] Standardized schema, versioning, validation, and severity/status mapping tables exist.
- [ ] `service`, `team`, `environment`, `cluster`, and `region` use controlled vocabularies.
- [ ] Fingerprints exclude timestamps, metric values, and delivery IDs.
- [ ] Supports `firing` and `resolved`, multi-element alert groups, and delayed events.
- [ ] Per-source auth, TLS, secret rotation, quotas, and tenant isolation are enforced.
- [ ] Idempotency, retries, backoff, durable queues, and dead-letter queues are implemented.
- [ ] Notification policies include a fallback for missing metadata and route to owning teams.
- [ ] Monitoring covers ingest, routing, delivery, duplicates, resolutions, and mapping errors.
- [ ] End-to-end tested from source to recipient, including destination outage scenarios.

A unified receiver only delivers value when it preserves alert context and state across tools. Standardized schemas, stable identifiers, ownership-based routing, and testing across both firing and resolved lifecycles turn Grafana Cloud and connected tools into a cohesive, observable, and traceable operational workflow.

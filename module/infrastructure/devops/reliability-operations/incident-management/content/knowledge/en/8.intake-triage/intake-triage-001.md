# Alert Intake and Suspected Service Identification

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Intake and Triage

A service incident often starts with incomplete signals: the error rate increases, a synthetic check fails, users report being unable to check out, or the observability system loses data. The on-call responder's job is to **take in the signal, quickly assess the impact, and identify which service to investigate first**. At this step, there is no need to prove the root cause.

This lesson belongs to the service incident management path: from detection and impact classification, Incident Command coordination, investigation and mitigation, and recovery verification, to emergency communications, blameless postmortems, and runbook improvement. Proper intake and triage ensure that subsequent steps are built on the same situational picture.

## 1. Learning Outcomes

After completing this lesson, learners can:

1. Distinguish between **alert**, **symptom**, **incident**, **affected service**, **suspected service**, and **root cause**.
2. Take in alerts from observability systems or users, verify reliability, group related signals, and record timestamps.
3. Make a preliminary quantification of impact scope by user journey, environment, region, error rate, latency, and duration.
4. Use alert labels, dependency maps, metrics, logs, traces, and recent changes to build an evidence-backed list of suspected services.
5. Hand over a sufficiently clear triage record to the assigned handler or Incident Commander, even when the cause is still unknown.

## 2. Understanding What Is Being Detected

| Term | Meaning | Example |
|---|---|---|
| **Signal** | An observation that may relate to service health | HTTP 5xx count increases over 5 minutes |
| **Alert** | A signal routed into the response workflow by a system or human | `High5xxRate` transitions to firing |
| **Symptom** | An observable manifestation, without confirming the cause | The `checkout` API returns 502 |
| **Incident** | A disruption or degradation requiring coordination under organizational process | Multiple customers cannot complete payment |
| **Affected service** | The service, feature, or journey exhibiting degradation | `checkout-api` |
| **Suspected service** | A candidate requiring investigation based on current evidence | `payment-adapter` |
| **Root cause** | A verified explanation established after investigation | A configuration change causes connection exhaustion |

**An alert indicates where a symptom is detected, not necessarily where the fault originates.** An API gateway returning 502 could be caused by the gateway itself, a downstream service, internal DNS, or an external payment system. The label `service=edge-gateway` is initial routing metadata, not a conclusion that the gateway caused the incident.

Triage should answer three questions in a practical order: **What is happening? Who or which function is affected? Where should we investigate first?** The question "why did it happen?" is pursued in the investigation phase.

## 3. Minimum Data at Alert Intake

A useful alert needs enough context for another recipient to understand it without asking everything from scratch.

| Data Group | What to Record | Why It Is Needed |
|---|---|---|
| Identity | Alert ID, source, rule name, dashboard or ticket URL | Trace the original record, prevent missed or duplicate items |
| Timing | `first_seen`, time received, latest observation, timezone | Distinguish new, ongoing, or ended incidents |
| Location | Environment, cluster, namespace, region, tenant if applicable | Avoid confusing staging with production and bound the scope |
| Resource | Service label, workload, endpoint, pod/host, upstream | Provide a starting point to look up topology |
| Symptom | Metric/query, measured value, threshold, time window, related log/trace | Verify severity and consistency |
| Impact | User journey, request/customer count, error type, region | Prioritize actions by real impact |
| Responsibility | Who acknowledged, coordination channel, next investigator | Prevent alerts from being "seen" without an owner |
| Status | New, acknowledged, investigating, linked, resolved per team convention | Support handoff and avoid duplicate investigation |

When an alert lacks sufficient labels, **record `unknown` and then gather more evidence**. Do not fill in service names or impact levels by guessing as if they were confirmed facts. Do not put tokens, personal data, payment details, or sensitive payloads into tickets or incident channels.

### Common Signal Sources

- **SLI/SLO and metrics:** error rate, latency, availability, error budget burn rate.
- **Synthetic monitoring:** checks for login, search, and checkout from external locations.
- **Logs and distributed traces:** application errors, timeouts, and the path of a request across multiple services.
- **Infrastructure and platform:** pod restarts, node pressure, saturation, abnormal traffic, missing scrapes.
- **Human reports:** support tickets, customer feedback, or reports from business teams.

A user report may arrive before automated alerts. Conversely, a high-CPU alert may not yet affect users. Both must be triaged using evidence.

## 4. Intake and Triage Workflow

### Step 1 — Receive, Acknowledge, and Preserve the Trail

The on-call responder acknowledges the alert in the on-call tool, opens the source link, and records the timestamp. Save the firing/resolved state at the time of inspection; save the ID and query path so teammates can reproduce the observation. If multiple alerts share the same time window, region, and affected journey, link them into one case according to organizational rules. **Do not assume every alert is a separate incident**, nor automatically merge two incidents just because they appear in the same minute.

If someone else has already taken coordination ownership, add evidence to the same record and notify the coordination channel rather than opening a competing response thread.

### Step 2 — Check Whether the Signal Is Reliable

Cross-check at least one independent observation source when possible:

- Is the alert still firing or has it self-recovered? Does the current metric have fresh data?
- Is the traffic denominator large enough? One error out of two requests is not equivalent to a 50% error rate across millions of requests.
- Is the dashboard missing scrapes, mislabeled, or experiencing time skew?
- Are synthetic checks failing simultaneously across multiple regions? Are real users reporting the same symptom?
- Is there an announced maintenance window or an alert-routing change that altered how measurements work?

**Telemetry loss is also an event to handle**: no data does not mean the service is healthy. If it cannot be verified, mark the status as `unverified` and state the reason clearly, instead of closing the alert as a false positive.

### Step 3 — Determine Impact and Provisional Priority

Start from the user journey: login, product browsing, checkout, order creation, data reads. Then identify the environment, geographic region, customer segment, failed request rate, latency, start time, and spread trend.

The **Four Golden Signals** can serve as an observation framework: latency, traffic, errors, and saturation. Read them over the same time window to avoid drawing conclusions from a single graph.

Initial severity is a **provisional assessment based on the organization's severity matrix**. For example, a blocked production checkout journey may require mobilization even before the faulting service is identified. If impact is unclear but potentially large, proactively escalate per the runbook, record `severity: provisional`, and update it once figures are available.

### Step 4 — Trace from the Observation Point to the Dependency Chain

Find the entry point of the failing journey and trace the request path or dependency map. For example:

```mermaid
flowchart LR
    U[User] --> E[edge-gateway]
    E --> C[checkout-api]
    C --> P[payment-adapter]
    P --> X[Payment provider]
    C --> O[order-db]
```

When the gateway returns 502, check which branch the failing traces traverse. If requests reach `checkout-api` and are processed, but the span calling `payment-adapter` times out, the top candidate may shift from the gateway to the adapter or its upstream. When multiple services degrade together, check shared dependencies such as databases, message brokers, internal DNS, networking, secrets/certificates, or the authentication system.

A dependency diagram is a **structural hypothesis**; cross-check it against actual routing, service discovery, and traces at the time of the incident, because the deployed topology may have changed.

### Step 5 — Rank Suspected Services Using Evidence

Each candidate should have at least one supporting indicator and one next check to verify. Cross-check layers of information:

| Observed Indicator | Priority Investigation Direction | What Must Not Be Concluded Yet |
|---|---|---|
| Gateway 502s increase while backend logs show timeouts | Backend or an upstream called by the backend | That the gateway itself is the cause |
| One route fails while other routes on the same gateway remain healthy | Service/path responsible for the failing route | That the entire gateway is down |
| Multiple services see latency increase simultaneously | Shared dependency or shared infrastructure | That all services independently developed separate bugs |
| Errors start right after deploying a service | The recently deployed change and related changes | That the deploy definitely caused the errors |
| External synthetics fail while internal SLIs stay stable | DNS, CDN, edge, auth, network path, or measurement perspective difference | That there is no real user impact |
| Alerts go silent and many targets stop scraping | Observability system and potential telemetry loss | That the service has recovered |

A simple way to record **confidence**:

- **Low:** only an alert label or temporal correlation.
- **Medium:** multiple independent sources point to the same candidate, though alternative explanations remain.
- **High:** traces, logs, and metrics are consistent; the error path and dependency boundary have been verified. Still does not mean root cause is proven.

Example: `payment-adapter — medium confidence; multiple checkout traces fail on the adapter call, need to check provider and connection pool`. You can keep **multiple candidates**; priority order changes as new evidence emerges.

### Step 6 — Route, Mobilize, and Hand Off

Send the triage record to the owner per the service catalog/on-call rotation; if the owner cannot be identified, follow the escalation rules of the system on call. When impact is large enough or multiple teams must coordinate, notify the Incident Commander per procedure, clearly stating impact and what is unknown. The Incident Commander coordinates people, priorities, decisions, and update cadence; the triage responder continues supplying evidence rather than taking on every responsibility alone.

During a high-impact incident, **do not wait to prove the cause before mobilizing**. Perform mitigation (rollback, traffic shift, feature toggle, etc.) only within the authority, runbook, and risk assessment of the handling team; this lesson focuses on intake and identifying ownership.

### Step 7 — Update as Hypotheses Change

Record each milestone using the structure "time — observation — evidence — decision — actor." Distinguish **fact**, **hypothesis**, and **next check**. When the adapter stops timing out but checkout still fails, update the suspected list and inform the coordinator; do not cling to an old conclusion just because it was written in the initial ticket.

## 5. Decision Flowchart for the First Few Minutes

```mermaid
flowchart TD
    A["Receive alert or user report"] --> B["Acknowledge ownership; record ID and time"]
    B --> C{"Is the signal verifiable?"}
    C -- "Not yet" --> D["Mark unverified; check telemetry and independent sources"]
    C -- "Yes" --> E["Measure user impact and scope"]
    D --> E
    E --> F{"Large impact or risk of spreading?"}
    F -- "Yes" --> G["Escalate and mobilize per runbook"]
    F -- "Unclear/No" --> H["Continue triage with an owner"]
    G --> I["Trace entry point, traces, and dependency map"]
    H --> I
    I --> J["Rank candidates by evidence and confidence"]
    J --> K["Record ticket, owner, next check, and update time"]
    K --> L["Investigate/mitigate and continuously update hypotheses"]
```

There is no universal rule that every incident must be isolated within a fixed number of minutes. The on-call team should apply alert acknowledgment targets, escalation timing, and update cadence according to its own operational policy.

## 6. Initial Investigation Toolkit

The following examples illustrate **read-only operations**. Metric names, labels, namespaces, and services must be replaced with actual values; verify access permissions before use.

**PromQL — observe HTTP 5xx error rate by service** (assuming `http_requests_total` has `service` and `status` labels):

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)
```

This ratio should be read alongside total traffic volume and window width: a small denominator makes the ratio swing sharply. Some systems use `http_server_requests_seconds_count`, `code`, or `status_code` instead of this example.

**PromQL — p95 latency** (applicable only if the service exposes the corresponding histogram buckets):

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Kubernetes — inspect workload state and events**, with confirmed context/namespace:

```bash
kubectl --context prod-context -n commerce get deploy,pods -l app=payment-adapter
kubectl --context prod-context -n commerce get events --sort-by=.lastTimestamp
```

A pod being `Running` does not prove business requests are succeeding; conversely, pod restarts may be an effect of increased load or a symptom of another fault. Use traces and request metrics to put these findings in context.

When searching logs/traces, prioritize `trace_id`, request route, timestamp, error code, downstream call spans, and duration. Use correlation IDs to connect multiple services; avoid searching by user payload contents. For tracing, the OpenTelemetry resource attribute `service.name` helps identify which service emitted a span, but both upstream and downstream should be followed thoroughly.

## 7. Walkthrough Example: Errors at Checkout, Suspected payment-adapter

Suppose an e-commerce system consists of `edge-gateway`, `checkout-api`, `payment-adapter`, and an external payment provider. The following figures are **purely hypothetical** to illustrate triage.

| Time (ICT, UTC+7) | Observation | Action / Inference |
|---|---|---|
| 14:02 | `High5xxRate` alert fires at `edge-gateway` for the checkout route | Acknowledge alert, save ID and graph, open record |
| 14:04 | Synthetic checkout fails at two probe locations; search routes remain healthy | Impact currently appears concentrated on checkout |
| 14:06 | Checkout error rate jumps from near 0% to ~18% across significant traffic | Confirm user-facing degradation; assign provisional severity |
| 14:07 | Many failing traces go from `checkout-api` to `payment-adapter` and end in timeout | Rank adapter and external dependency as top candidates |
| 14:09 | Adapter p95 latency rises sharply; no evidence yet of provider outage | Increase confidence in adapter investigation track, do not lock in root cause |
| 14:11 | Adapter owner takes over investigation; Incident Commander notified based on impact | Hand over evidence, assign connection pool and provider checks |

**What is known:** a significant share of checkout requests are failing; symptom is verified by synthetics and metrics; failing traces typically stop at the adapter call.

**What is unknown:** whether the fault is in the adapter, network connectivity, or the external provider; whether all regions and customer groups are affected; whether any configuration change is involved.

Example of a complete triage record:

```yaml
incident_id: INC-EXAMPLE-001
state: investigating
first_seen: "14:02 ICT"
environment: production
affected_journey: checkout
observed_symptom: "HTTP 502/timed out requests, ~18% in 5-minute window"
confirmed_scope: "Checkout route at two synthetic locations; customer scope still to be measured"
severity: "provisional; apply internal matrix"
suspected_services:
  - name: payment-adapter
    confidence: medium
    evidence: "Trace timeouts on downstream call; adapter p95 increased"
  - name: external-payment-provider
    confidence: low
    evidence: "Dependency of adapter; provider status not yet verified"
known_unknowns:
  - "Scope by region and tenant"
  - "Whether adapter or provider is causing timeout"
next_checks:
  - "Inspect adapter connection pool and error logs"
  - "Compare timeouts by region; check provider status"
owner: "payment-adapter on-call"
communications: "Incident Commander notified per procedure"
evidence_links: "Alert, dashboard, and trace links must be filled in the real ticket"
next_update: "Per incident update cadence"
```

Placing `payment-adapter` in the suspected list does not mean the adapter team is at fault. The purpose is to bring people with domain expertise and evidence to the place needing the fastest verification; the later postmortem must analyze systems and contributing conditions, not blame individuals.

## 8. Short Handoff Template for the Incident Commander or Receiving Team

In urgent communications, use short sentences and prioritize actionable information:

```text
[Time / timezone] [Incident ID] [Status]
Impact: which journey, production/staging, region, error rate/latency.
Evidence: alert, metric, synthetic, trace ID, and related links.
Suspected services: name + confidence + reason.
Unknowns: hypotheses or data gaps.
Actions taken: acknowledgment, alert linking, escalation, or safety checks.
Request: owner/team needed for support, next verification check.
Next update: timestamp or cadence per runbook.
```

Example: "14:11 ICT, INC-EXAMPLE-001: production checkout failing ~18% over 5 minutes, synthetics failing in two locations. Traces show many timeouts on the `payment-adapter` call; medium suspicion on adapter, provider status unknown. Transferred to adapter owner, requesting connection pool and provider latency check. Will update per incident cadence."

Whoever communicates more broadly to customers or stakeholders follows the communication role and cadence set by Incident Command; do not release unverified technical hypotheses externally as the official cause.

## 9. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Better Practice |
|---|---|---|
| Treating the alert's `service` label as root cause | Wrong team or component investigated | Trace the request path and gather supporting evidence |
| Looking only at error rate without the denominator | Overestimating or underestimating impact | Record rate, request count, and time window together |
| Treating "no errors on dashboard" as healthy | Missing monitoring failures or user perspective | Cross-check freshness and synthetic/user reports |
| Waiting for RCA before declaring an incident | Delayed mobilization and remediation | Escalate based on impact and provisional risk |
| Merging all alerts from the same time window | Masks multiple independent causes | Check symptom relationship, topology, and scope |
| Recording only inferences without links and timestamps | Teammates cannot reproduce observations | Save facts, evidence, hypotheses, and next checks |
| Leaving no owner after acknowledging | Alert gets forgotten | Explicitly name who owns the next step |
| Declaring "recovered" when the alert goes silent | Premature closure while customers still fail | Verify recovery via SLIs and real user journeys |

## 10. Self-Check Scenarios

**Scenario A.** The dashboard shows `api-gateway` 5xx increasing, while at the same time three other services also time out calling `auth-service`. Which service should be investigated first?  
**Suggested answer:** `auth-service` or its shared dependency is the priority candidate because multiple sources point to the same branch; the gateway remains where the symptom is visible. Inspect tracing, error logs, and auth health, then update confidence.

**Scenario B.** An endpoint's 5xx rate is 50%, but there were only two requests in 10 minutes; synthetics in two locations still succeed. Should a major incident be declared?  
**Suggested answer:** Not enough data yet. Check normal traffic patterns, sampling window, type of failing requests, actual impact, and independent signals; if it is a critical business endpoint with almost no traffic, investigate more proactively rather than assuming it is safe.

**Scenario C.** The metrics system stops updating right when users report they cannot log in. Should the alert be closed because the 5xx series disappeared?  
**Suggested answer:** No. Explicitly note that telemetry is unreliable, verify via logs, synthetics, user reports, and independent measurement systems; also consider an observability incident.

## 11. Triage Completion Checklist

- [ ] Someone has acknowledged ownership and linked the record/ticket to the original alert.
- [ ] Timestamps, timezone, environment, region, and symptom are recorded.
- [ ] Data freshness and reliability of observability sources have been checked.
- [ ] User impact scope is recorded or unknowns are explicitly stated.
- [ ] A **provisional** priority/severity has been assigned per team process.
- [ ] The alerting service is distinguished from the suspected service(s).
- [ ] A list of candidates, confidence levels, evidence, and next checks is documented.
- [ ] An owner, escalation decision, and update schedule are in place.
- [ ] Metrics/logs/traces links are shared with proper access controls and no sensitive data exposed.

**The most important output of the intake step:** a shared, verifiable, and owned record that lets the response team start investigating or mitigating without rebuilding context from scratch. Root cause and recovery verification are handled in later stages of the incident management process.

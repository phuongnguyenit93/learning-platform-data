# Verifying the End-to-End Alerting Chain With Signals and an Independent Notification Path

## 1. A System With `up=1` Where Nobody Gets Paged for Outages

An organization uses Prometheus to scrape applications, evaluate PromQL alerting rules, send alerts to Alertmanager, and dispatch notifications via webhook, email, or an on-call service. The "Prometheus healthy" dashboard stays green:

~~~promql
up{job="prometheus"} == 1
~~~

Yet during a real application outage, the on-call engineer receives no message. The break could lie at any link in the chain:

- The metric stopped being collected, or labels changed after a deployment.
- The rule was removed from config, returns an empty vector, or failed evaluation.
- The alert stayed in `PENDING` and never cleared `for`.
- Prometheus failed to deliver the alert to Alertmanager.
- Alertmanager received the alert, yet routed to the wrong team, silenced/inhibited it, or misread labels.
- The webhook/email/pager failed, hit rate limits, lost credentials, or stalled in a queue.
- The notification service reported success, yet the on-call responder never received or acknowledged it.
- **Both Prometheus and Alertmanager went down together**, leaving no component to alert on the loss of monitoring itself.

**Lesson goal:** prove end-to-end that when a meaningful incident happens, the full path **signal -> evaluation -> alert dispatch -> routing -> delivery -> receipt/ACK** works. Simultaneously, maintain an **independent observation path** that detects whenever the primary alerting path stops reporting.

This lesson belongs to the **Self-Monitoring** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, building on scraping/discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. Here we verify **the detection and alerting capability of the monitoring system itself** rather than simply writing another application rule.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Map the full data, control, and notification pipeline of an alert.
2. Distinguish a Prometheus health probe, synthetic alert, Watchdog, and external dead-man's-switch.
3. Design an **always-FIRING** heartbeat alert alongside a canary alert triggered from a **real scraped signal**.
4. Explain why a Watchdog sharing Prometheus/Alertmanager failure domains is **insufficient** without an external checker outside that fault domain.
5. Calculate minimum detection windows and approximate latency bounds across scrape, evaluation, `for`, grouping, transport, and ACK.
6. Read `/api/v1/rules`, `/api/v1/alerts`, and the Alertmanager API to locate breakages without mistaking FIRING alerts for human-acknowledged notifications.
7. Test the notification path under label mismatches, silences, inhibitions, webhook failures, single HA replica loss, and full collector loss.
8. Build a fully isolated Docker Compose lab disconnected from production pagers.
9. Define alerting-path SLIs/SLOs, guardrails, operational permissions, and auditing.
10. Complete rollout workflows, drills, acceptance evidence, and recovery runbooks.

### 1.2. Scope and Assumptions

Examples use standard Prometheus and Alertmanager HTTP APIs and common configurations. Metric names, fields, and features vary by version; consult your running version's documentation before deploying to production. The lab uses **zero real data** and **never triggers real email, SMS, or on-call pagers**. The assigned `SPECIAL_NOTE` is empty; no exceptional overrides apply.

## 2. Defining "End-to-End" Before Writing Checks

### 2.1. Observation Points Along the Alerting Pipeline

~~~mermaid
flowchart LR
    APP["App / exporter"] -->|"GET /metrics"| SCR["Prometheus scrape"]
    SCR --> TSDB[("Prometheus TSDB")]
    TSDB --> RULE["PromQL rule evaluation"]
    RULE -->|"PENDING → FIRING"| SEND["Prometheus notifier"]
    SEND --> AM["Alertmanager"]
    AM --> ROUTE["Group / route / inhibit / silence"]
    ROUTE --> HOOK["Webhook / email / on-call API"]
    HOOK --> DEL["Delivery system"]
    DEL --> HUMAN["On-call / ACK"]
    EXT["External independent checker"] -. "detects missing heartbeat" .-> HOOK
~~~

Each observation point answers a **different question**:

| Stage | Positive Signal | Still Unproven |
| --- | --- | --- |
| Scrape | `up=1`, samples have recent timestamps | Rule correctness, notification delivery |
| Rule | `/rules` shows rule health OK | Whether expression fires when expected |
| Alert FIRING | `/alerts` shows alert instance | Whether Alertmanager received it |
| Prometheus send | Zero recent notifier errors | Whether Alertmanager routed properly |
| Alertmanager receipt | Alert visible in Alertmanager UI/API | Webhook/email delivered cleanly |
| Receiver HTTP 2xx | Endpoint accepted HTTP payload | Message reached right human / was ACKed |
| Delivery provider accepted | Provider accepted payload | End device displayed or human ACKed |
| On-call ACK | Assigned responder acknowledged | Underlying incident resolved |

Stopping at `/api/v1/alerts` verifies only **Prometheus alert state**, not end-to-end alerting.

### 2.2. What Does an "Independent Path" Mean?

A monitoring channel only helps when it **does not depend entirely on the components** being verified. For example:

~~~text
PRIMARY:
  Cluster A → Prometheus A → Alertmanager A → Chat/Pager provider

INDEPENDENT:
  External monitor in separate region/provider
       → detects missing heartbeat
       → alerts via separate route / service account / provider
       → on-call
~~~

If an external checker runs in the same Kubernetes cluster, shares DNS/egress, depends on the same Alertmanager, or notifies via the same sole provider, a shared outage takes both paths down. **Independence is a property of fault domains, not just running another process name.**

### 2.3. Three Distinct Testing Levels

| Level | Check | What It Proves |
| --- | --- | --- |
| **Liveness** | Scrape `up`, `/-/ready`, process alive, Alertmanager health | Individual components respond |
| **Synthetic pipeline** | Trigger synthetic scraped value -> rule fires -> receiver captures event | Primary alert chain works during the drill |
| **Independent absence detection** | External monitor expects scheduled heartbeat; absence pages via separate path | Failure detection survives silence of primary pipeline |

None replaces the others. A synthetic canary through the main pipeline **goes silent if the main pipeline dies**; an external absence checker complements it specifically to catch silence.

### 2.4. Application Alerts Are Not Monitoring-System Alerts

An alert:

~~~promql
up{job="checkout-api"} == 0
~~~

tracks whether a target inside the scrape pool failed scraping. When **Prometheus itself crashes**, rules stop evaluating; nothing guarantees Prometheus sends a "Prometheus died" alert.

An alert:

~~~promql
absent_over_time(up{job="checkout-api"}[10m])
~~~

detects metric disappearance **while the rule engine remains alive**. Once the rule engine stops, `absent_over_time` stops too; you must observe from **outside the collector**.

## 3. Separating Failure Domains: Don't Share Single Points of Failure

### 3.1. Failure Matrix

| Failure | Detected by Primary Prometheus? | External Checker Useful? | Notes |
| --- | --- | --- | --- |
| Single exporter DOWN | Usually yes via `up=0` while discovered | Indirectly | Needs target inventory if target vanishes |
| Target dropped from discovery | Only with coverage/presence rules | Yes via synthetic business probes | `up==0` stays silent if target disappears |
| Prometheus process DOWN | That process **cannot** alert on itself | **Yes** | External scrape/probe + missing heartbeat |
| Rule disabled / deselected | Missing rule cannot self-alert | **Yes** if testing canary/heartbeat | Needs expected rule inventory |
| Alertmanager process DOWN | Prometheus logs notifier errors | **Yes** if checker/route bypasses AM | Alerts about AM DOWN still need delivery |
| Receiver webhook failing | Alertmanager retries and updates self-metrics | **Yes** if checker watches another path | Must inspect delivery and ACK |
| Alert silenced/inhibited | Alertmanager intentionally suppresses route | Yes, via missing heartbeat | Protect Watchdog governance |
| Shared DNS/egress outage | Primary cannot notify | Yes if checker sits outside network/fault domain | Backup notification path must also isolate |
| Pager provider outage | Primary pages fail to land | Only if checker uses a second provider | Avoid single-provider lock-in |
| One HA replica DOWN | Surviving replica continues | Confirms pipeline remains operational | HA labels/dedup must align |
| Whole HA pair or shard lost | That shard's engine disappears | **Yes** from external domain | Other query tiers may miss missing populations |

The aim is not one magic alert covering every failure. The aim is ensuring **every critical failure has at least one observer outside that failure's blast radius**.

### 3.2. Map Dependency Graphs Instead of Checking an "HA" Box

A cluster labeled "2 Prometheus + 2 Alertmanager" may still share dependencies:

~~~text
2× Prometheus ─┐
               ├─ same Kubernetes cluster/node pool
2× Alertmanager┘
    ↓
same egress firewall / DNS / secret
    ↓
same notification provider
~~~

A single node pool outage, NetworkPolicy typo, expired certificate, or provider incident wipes out the whole path. Evaluate independence across **power, network, cluster/zone, IAM, DNS, secret rotation, notification providers, and on-call schedules**.

### 3.3. End-to-End Coverage Spans App and Infrastructure

A `Watchdog` with `expr: vector(1)` tests **rule engine evaluation** and heartbeat transport, not exporter scraping. Combine:

- **Watchdog heartbeat:** verifies rule engine -> Alertmanager -> external receiver.
- **Synthetic scrape target:** verifies discovery -> scrape -> TSDB -> rule -> Alertmanager -> receiver.
- **Independent business probe:** externally tests app endpoints against SLIs beyond telemetry alone.
- **External checker:** catches absent Watchdogs/receipts and alerts over an isolated backup provider.

Not every canary must touch every storage tier; cover **the exact risk chain** and document what each check leaves untested.

## 4. Alert State Machine and Sources of Latency

### 4.1. Alert Lifecycle in Prometheus

~~~text
INACTIVE
    │ expr yields a vector element matching the condition
    ▼
PENDING ─── condition persists uninterrupted for duration `for` ───► FIRING
    │                                                                 │
    └──── expr empties / stops matching ───► INACTIVE ◄───────────────┘
                                               (optionally delayed by `keep_firing_for`)
~~~

With `for: 0m` (or omitted), alerts move straight to `FIRING` on the first matching evaluation. With `for: 1m`, the condition must hold across consecutive evaluations spanning a full minute. `keep_firing_for`, where supported, keeps alerts firing after recovery, complicating "exact resolution time" metrics.

### 4.2. Time From Incident to Notification

An approximate model:

\[
T_{\mathrm{notify}}
\approx
T_{\mathrm{scrape\ wait}}
+T_{\mathrm{eval\ wait}}
+T_{\mathrm{for}}
+T_{\mathrm{AM\ group}}
+T_{\mathrm{transport}}
+T_{\mathrm{provider}}.
\]

Delays depend on scrape/eval schedules, jitter, Alertmanager `group_wait`/`group_interval`, retries, rate limits, and provider latency. This is **not** a hard SLA upper bound; measure percentiles with live end-to-end canaries.

Example config:

~~~text
scrape_interval         = 15s
evaluation_interval     = 30s
alert for               = 2m
Alertmanager group_wait = 30s
provider p95            = 20s (assumed measured)
~~~

In an ideal case, delay hovers around `2m + waits` depending on phase alignment. Yet if an exporter stops reporting or an alert selector mismatches, firing time is **never** regardless of short `for`. Never promise latency guarantees by adding constants without measuring.

### 4.3. Time From Notification to Human Action

Separate:

- `T_detect`: true fault start until rule evaluation sees it.
- `T_fire`: until Prometheus marks `FIRING`.
- `T_route`: until Alertmanager picks a receiver and dispatches.
- `T_deliver`: until provider/endpoint **confirms receipt**.
- `T_notify_human`: until on-call's device reliably alerts them.
- `T_ack`: until a human **acknowledges** ownership.

Webhook HTTP 200 proves **HTTP ingress accepted the payload**, not `T_notify_human` or `T_ack`. When the business goal is waking an engineer, verify via on-call provider APIs or scheduled ACK drills—not Prometheus self-metrics alone.

### 4.4. "Resolved" Notifications Differ From "Pipeline Healthy"

Alertmanager can send a **resolved** notification when conditions clear. Yet if Alertmanager crashes, it cannot send resolved alerts either. In labs:

1. Verify initial firing delivery.
2. Verify resolved delivery upon recovery **while the pipeline stays alive**.
3. Break the pipeline independently of canary state; the external checker must flag **missing heartbeats**, not wait for resolved messages.

Never interpret a missing resolved alert as proof the app is still down—the alerting transport itself might be broken.

## 5. Watchdog: An Always-Firing Heartbeat Proving the Alert Path Lives

### 5.1. Dead-Man's-Switch Concept

Mechanically, a dead-man's-switch trips when an operator **stops supplying an active hold signal**. In Prometheus:

~~~text
Prometheus rule manager → Watchdog always firing
    ↓ (to Alertmanager)
Dedicated Alertmanager route → External heartbeat receiver
    ↓
External checker records last receipt timestamp
    ↓ expected window elapses with no receipt?
ALARM via independent channel → On-call
~~~

Watchdog deliveries must arrive on a steady schedule matching checker expectations. Because Alertmanager sends Watchdog at intervals controlled by `repeat_interval`, the checker must not expect webhooks every 15s simply because `scrape_interval` is 15s.

### 5.2. Sample Watchdog Alert Rule

~~~yaml
groups:
  - name: monitoring.watchdog
    interval: 30s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
          purpose: deadman
          monitor_cluster: prod-observability
        annotations:
          summary: "Watchdog heartbeat for external dead-man's-switch"
          description: "Always-firing heartbeat; never pages humans directly when healthy"
~~~

`vector(1)` always returns an instant-vector element while the rule engine operates, keeping the alert **FIRING** across evaluations and flowing through notifiers to Alertmanager. It **does not test app health**. If the rule group fails to load, the rule engine crashes, or routing breaks, heartbeats stop arriving externally.

**Critical warning:** setting `severity: none` does **not** automatically prevent Alertmanager from paging humans. Always define explicit Alertmanager **routes and receivers** so Watchdog goes exclusively to the external dead-man's-switch. Never enable `vector(1)` connected to production pagers before verifying routing.

### 5.3. Routing Watchdog Differently From Application Alerts

Alertmanager example:

~~~yaml
route:
  receiver: default-oncall
  group_by: [cluster, alertname]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: watchdog-external
      matchers:
        - alertname="Watchdog"
      group_by: [cluster, alertname]
      group_wait: 0s
      group_interval: 1m
      repeat_interval: 5m

receivers:
  - name: default-oncall
    webhook_configs:
      - url: https://oncall.example.invalid/api/alerts
        send_resolved: true
  - name: watchdog-external
    webhook_configs:
      - url: https://deadman.example.invalid/heartbeat
        send_resolved: false
~~~

**Illustrative configuration only.** `.invalid` hostnames are intentionally non-functional placeholders; replace with verified endpoints guarded by TLS/auth. **Do not deploy verbatim**, as missing auth/TLS/network policies or matcher mistakes can misroute alerts to production pagers. In production, place the Watchdog receiver **outside the primary fault domain**.

### 5.4. Tuning Absence Thresholds to Actual Cadence

With Alertmanager `repeat_interval: 5m`, firing a missing-heartbeat alarm after 45s guarantees false positives. Illustrative sizing:

~~~text
Expected Alertmanager Watchdog repeat: 5m
Expected receiver / transport jitter: tens of seconds (measure empirically)
External absence threshold: 15m (3 intervals, illustrative)
~~~

Primary-outage detection delay equals the absence threshold plus external notification latency. If tighter RTO is needed, consider a **direct high-cadence heartbeat** outside Alertmanager `repeat_interval`—remembering that direct heartbeats test a **different** path than Alertmanager routing, so pair both when warranted.

### 5.5. Heartbeat Identity Labels

Monitors may identify via:

~~~text
monitor_cluster="prod"
replica="a" or "b"
shard="0"
alertname="Watchdog"
~~~

Decide whether the checker validates **per replica**, **per shard**, or **one logical service**. If you expect per-replica heartbeats yet Alertmanager deduplicates replicas into one group, individual replica visibility vanishes at the webhook. Conversely, divergent replica labels spawning duplicate notifications require the checker to distinguish expected copies without duplicate false alarms.

**Recommended contract:** define tracked clusters/regions/shards, specify whether HA replicas deduplicate, record expected source counts externally, and update on topology shifts. Never trust a single global `Watchdog` to represent every shard/region.

### 5.6. Silences and Inhibitions Can Kill Heartbeats

An overly broad silence such as:

~~~text
severity=none
~~~

or a misfiring inhibition rule can block Watchdog deliveries. Protect the heartbeat by:

- Isolating a dedicated, tested Watchdog route away from default pagers.
- Restricting permissions to create broad silences or edit routes.
- Monitoring Watchdog presence and external heartbeat age.
- Auditing all route matchers after Helm chart upgrades.
- Requiring time-bounded, approved maintenance workflows rather than "quiet is OK" defaults.

If someone silences Watchdog, the external checker must treat **absence as a failure** and alert over its isolated channel—never automatically inherit primary Alertmanager silences.

## 6. Synthetic Canary: Exercising Scrape -> Rule -> Alertmanager Live

### 6.1. Difference Between Watchdog and Synthetic Incidents

| Signal | Source | Steps Tested | Blind Spot |
| --- | --- | --- | --- |
| `Watchdog` with `vector(1)` | Rule manager | Rule evaluation -> notifier -> AM -> receiver | Ignores exporters, scraping, TSDB apps |
| Canary metric flipped to failure | Exporter -> scrape | Exporter -> scrape -> TSDB -> rule -> AM -> receiver | Does not confirm human ACK by itself |
| Direct Alertmanager API injection | Caller -> AM | AM API -> route -> receiver | Skips Prometheus, scraping, and rules |
| External synthetic business probe | Independent monitor | End-user endpoint journey | Does not verify Prometheus alerting path |
| External absence checker | Out-of-domain system | Catches primary silence/death | Relies on external notifier and access |

A **thorough verification suite** combines Watchdog + external absence checks with periodic scrape-based synthetic canaries, plus **test receipts/ACKs** if human confirmation is part of the SLO.

### 6.2. Designing a Non-Disruptive Canary

You never need to break production apps to simulate incidents. Run an isolated synthetic exporter emitting:

~~~text
canary_dependency_ready{service="alert-lab",domain="sandbox"} 1
~~~

During a drill, toggle only the **synthetic exporter** from `1` to `0`. Prometheus scrapes `0`, triggering:

~~~promql
canary_dependency_ready{job="canary-signal",domain="sandbox"} == 0
~~~

driving the full primary pipeline cleanly without breaking real app `up` series or causing real 5xx responses on production ingress.

### 6.3. Sample Canary Rule

~~~yaml
groups:
  - name: monitoring.synthetic
    interval: 15s
    rules:
      - alert: SyntheticAlertPathBroken
        expr: |
          canary_dependency_ready{
            job="canary-signal",domain="sandbox"
          } == 0
        for: 30s
        labels:
          severity: info
          test_only: "true"
          owner: observability
        annotations:
          summary: "Synthetic canary failed to verify alerting path"
          description: "Not a real application outage"
~~~

**Note:** `test_only=true` is merely a metadata label and **does not inherently block paging**. Ensure production Alertmanager explicitly routes `test_only="true"` to a **test-only receiver** approved by platform owners before firing any synthetic test alerts.

### 6.4. Three Transitions When Toggling the Canary

~~~text
T0: canary_dependency_ready=1
    → empty expr vector → no active alert

T1: canary_dependency_ready=0
    → scrape succeeds, rule eval sees 0 → PENDING
    → persists past for=30s → FIRING
    → Prometheus notifier → Alertmanager → receiver

T2: canary_dependency_ready=1
    → alert INACTIVE / RESOLVED (subject to for / keep_firing_for)
    → Alertmanager sends resolved notification if enabled on receiver
~~~

Never expect `FIRING` at `T_toggle + 30s` sharp: scrape schedules, rule evaluation phases, and notifier cycles add latency.

### 6.5. When the Canary Disappears Completely

Suppose the synthetic exporter stops exposing metrics altogether instead of emitting `0`:

~~~promql
canary_dependency_ready{job="canary-signal"} == 0
~~~

**Never fires** on an empty vector. Catch disappearance separately:

~~~promql
absent_over_time(
  canary_dependency_ready{job="canary-signal"}[2m]
)
~~~

That expression flags **zero matching samples** in the window while the rule engine stays up. With multiple canary targets under one job, losing one target won't fire `absent_over_time`; use expected inventory checks for per-target coverage.

### 6.6. Do Not Over-Rely on Direct Alert Injection

Alertmanager exposes `POST /api/v2/alerts` for authorized senders. Using it exercises Alertmanager routing and receivers, **yet leaves untested**:

- Whether Prometheus scrapes cleanly.
- Whether rule/recording groups are loaded.
- Whether PromQL conditions trigger accurately.
- Whether Prometheus notifiers can still reach Alertmanager.

Document exactly which hops each test covers. Direct injection belongs only in an **Alertmanager sandbox** or approved test mode since live endpoints can page real humans.

## 7. Building an External Checker Outside the Fault Domain

### 7.1. Choosing Where to Host the Checker

Clean separation:

~~~text
Primary:
  Kubernetes cluster A, region A, cloud provider A
  Prometheus → Alertmanager → primary on-call provider

Checker:
  Region B or cloud provider B
  Independent auth/network/DNS/secret lifecycle
  Receives Watchdog or polls protected external receipt endpoint
  Alerts via backup on-call provider / voice / separate route
~~~

**Outside the cluster yet sharing IAM, VPC, or provider** still leaves common-mode risk. Measure true independence against the failure scenarios your organization must survive, not merely region labels.

### 7.2. Heartbeat State Model

Track at least:

~~~text
monitor_id         = cluster/region/shard logical ID
last_valid_at      = timestamp of last valid heartbeat receipt
expected_interval  = per chosen repeat/heartbeat cadence
max_age            = maximum tolerated gap
current_state      = healthy / missing / unknown / maintenance
~~~

When `now - last_valid_at > max_age`, transition to `MISSING` and fire the independent backup channel. Use **monotonic clocks** in-process for elapsed age where possible alongside UTC timestamps for audits, checking clock skew and delivery latency.

**Common bug:** Watchdog repeats every 5 minutes while the checker times out at 30 seconds. Heartbeat expectations must match the **receiver/checker contract**, not Prometheus `evaluation_interval`.

### 7.3. Guarding Against False Alarms

A robust checker handles:

- Occasional jitter or transient retries across multiple intervals per SLO.
- Duplicate webhook deliveries from Alertmanager HA/retries.
- Resolved/cancelled payloads: never count `resolved` as a healthy firing heartbeat.
- Distinct identity labels across replicas/shards.
- Replayed or stale payloads via sender authentication and nonce/timestamp validation.
- Approved maintenance windows with strict TTL, explicit scope, and audits.
- Outages of the checker's own receiver via peer health probes or provider checks.

Never log "healthy" solely because an HTTP `/healthz` check passed—that proves the receiver process is up, **not** that fresh heartbeats are arriving.

### 7.4. Token Hygiene and Spoof Prevention

If any caller can send `POST /heartbeat` claiming `monitor_id="prod"`, forged heartbeats can mask a dead production stack. Require:

1. Authenticated TLS/mTLS or HMAC/bearer tokens.
2. Server-side mapping of authenticated sender identity -> `monitor_id`.
3. Never trust unauthenticated self-reported `cluster`/`shard` fields.
4. Replay protection (nonce/timestamp windows) where needed.
5. Rate limiting and logging of rejected/suspicious requests.
6. Staggered secret rotation so all clusters never lose heartbeat auth simultaneously.

Authentic Watchdogs originate from the monitored Alertmanager; never reuse one broad shared secret across unrelated clusters.

### 7.5. Independent Checkers Must Use a Separate Notification Route

Suppose primary alerts go to chat provider A. If the external checker spots a missing heartbeat and routes its alarm back through **the same Alertmanager in cluster A**, there is no failover. If both primary and checker rely solely on provider A, a provider outage silences both.

Clean pattern:

~~~text
Primary notification: Alertmanager A → on-call provider A
Deadman notification: External monitor B → independent provider B
~~~

Accept a controlled detection buffer to cut false positives while setting explicit SLOs for backup detection and delivery.

### 7.6. Verifying Receivers and Human Responders

An external checker may only observe webhook HTTP 2xx. To verify **humans** receive pages:

- Run periodic test notifications with **explicit test labels** and opt-in policies.
- Query the on-call provider API (where authorized) to verify event creation, dedup keys, routing, assignment, and ACK.
- Hold scheduled on-call drills rather than unexpected off-hours wakeups.
- Log receipt, delivery/ACK latencies, and incidents surfaced by missed heartbeats.
- Keep independent monitors isolated from the tested notification stack.

Even "provider accepted" does not prove a human woke up and accepted ownership. Define the final verification point per **business SLA**.

## 8. SLIs and SLOs of the Alerting Pipeline Itself

### 8.1. Defining Alerting-Path Success

Every synthetic drill carries a stable ID and timestamp log:

~~~text
Expected:
  T0  tester triggers synthetic incident
  T1  Prometheus scrapes metric
  T2  rule transitions FIRING
  T3  Alertmanager receives alert
  T4  receiver logs notification
  T5  on-call provider confirms delivery
  T6  on-call human ACKs (if included in drill)
~~~

One SLI definition:

\[
\mathrm{DeliverySLI}
=\frac{\text{drills with confirmed delivery within deadline}}
{\text{valid drills initiated}}.
\]

Never use **notifications received** as the denominator, since complete failures disappear and artificially inflate scores. Record **expected drills** outside the tested alerting pipeline in an audited store.

### 8.2. Separating Monitoring-Path Latency From App SLOs

Key metrics:

- Synthetic incident detection latency P50/P95/P99.
- Rule FIRING latency.
- Alertmanager routing/receiver latency.
- End-to-end notification delivery latency.
- External Watchdog missing detection latency.
- On-call ACK latency.
- Drill pass rate and coverage per cluster/shard/route.

An app running at 99.99% availability **does not imply** your alerting system runs at 99.99%—nor does a healthy alert pipeline guarantee healthy apps.

### 8.3. Canary Delivery Error Budget Example

In a month with 720 valid canary drills, 711 succeed within the 2-minute receiver deadline:

\[
\mathrm{DeliverySLI}=\frac{711}{720}
=98{,}75\%.
\]

Against a 99% delivery SLO, allowed failures over 720 drills:

\[
720\times(1-0{,}99)=7{,}2.
\]

Because failures are integers, at most **7** failed drills keep attainment at >=99% (`713/720 ≈ 99.03%`). With **9 failures** (711 passes), the 99% SLO **breaches**. Never round 7.2 up to allow 8 failures.

This is a **math example**, not a universal target. Base drill frequency, deadlines, tester isolation, and severity weights on organizational RTO and risk.

### 8.4. When the External Checker Sees a Missing Heartbeat

An out-of-band gauge might report:

~~~text
deadman_heartbeat_age_seconds{monitor="prod-observability"} 970
~~~

With a 900s (15m) deadline, the heartbeat is overdue. This metric **must be collected outside the primary fault domain** and alerted by a service external to the primary stack. Scraping it solely back into the monitored Prometheus means **no rule evaluates it when primary dies**.

### 8.5. Avoiding Survivor/Denominator Bias

Example:

~~~text
5 canary drills initiated
4 triggered Alertmanager notifications
3 reached the provider
2 received on-call ACK
~~~

Do not report 3/4 as **end-to-end ACK** success; under this definition it is 2/5. Only exclude drills canceled for approved maintenance with an audited **exclusion reason**—never quietly omit failures from the denominator.

### 8.6. Matching Verification Endpoints to Severity

| Severity | Test Scope | Final Verification Point |
| --- | --- | --- |
| Info/test | Receiver accepted | Receipt at test webhook |
| Warning | Provider accepted | Provider acknowledgement |
| Critical | On-call paged + ACK/escalation | End-to-end on-call workflow |

Never page critical production rotations simply to pad test metrics. Separate automated test-receiver drills from scheduled human-ACK exercises.

## 9. Watching Prometheus and Alertmanager: Useful Self-Metrics Aren't Enough

### 9.1. Three Self-Monitoring Questions

A thorough design separates:

1. **Collector/evaluator running?** Are Prometheus scraping, rules, and storage healthy?
2. **Dispatch path working?** Can Prometheus reach Alertmanager, and can Alertmanager send to receivers?
3. **Humans receiving pages?** Is there evidence of receiver/provider ACKs or external heartbeat continuity?

Self-metrics answer #1 and part of #2, **never #3**.

### 9.2. Prometheus Server Health

~~~promql
# Prometheus target scraped by a separate collector.
up{job="prometheus"}

# Process startup timestamp.
process_start_time_seconds{job="prometheus"}

# Local head active series.
prometheus_tsdb_head_series

# Rule-group evaluation duration (verify exact names/labels per version).
prometheus_rule_group_last_duration_seconds

# Rule evaluation failures, if exposed by runtime.
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

An **external** scraper detects Prometheus DOWN while listed in inventory. If that external monitor only notifies through the **primary Alertmanager**, alerts can still drop—use an **external notification channel**.

### 9.3. Target Coverage and No Data

~~~promql
# Targets present but failing scrapes.
up{job="canary-signal"} == 0

# Zero samples for identified canary target.
absent_over_time(up{job="canary-signal"}[2m])

# Canary metric completely absent.
absent_over_time(
  canary_dependency_ready{job="canary-signal"}[2m]
)
~~~

If 1 of 10 targets vanishes while 9 stay present, job-wide `absent_over_time` stays silent. Compare against a trusted **expected target inventory**—Prometheus cannot know how many Pods "ought to exist" once discovery drops them.

### 9.4. Alertmanager Connectivity and Notifier Queues

Prometheus exposes notifier metrics such as:

~~~promql
# Available in various Prometheus releases:
prometheus_notifications_alertmanagers_discovered

rate(prometheus_notifications_errors_total[5m])

prometheus_notifications_queue_length

rate(prometheus_notifications_dropped_total[5m])
~~~

**Verify exact metric names and labels in `/metrics` on your running version.** Releases vary notifier metric names and feature flags; never deploy unverified queries as production alerts.

Interpretation:

- Discovered Alertmanagers = 0 when expected > 0 signals discovery/config breakage.
- Notification errors/drops indicate alerts being lost in transit.
- Growing queues indicate notifier saturation or unreachable Alertmanagers.
- Zero error counters **do not prove** final delivery reached humans.

### 9.5. Alertmanager Self-Metrics

Typical Alertmanager metrics:

~~~promql
# Examples; verify /metrics prior to deployment.
alertmanager_notifications_total

rate(alertmanager_notifications_failed_total[5m])

alertmanager_alerts

alertmanager_config_last_reload_successful
~~~

Inspect `integration`, `receiver`, or status labels where supported to pinpoint failures. Rising `alertmanager_notifications_total` reflects instrumented dispatch attempts, **not** human ACKs. Retries happen on webhook errors, and receiver HTTP 2xx confirms only HTTP receipt.

### 9.6. `ALERTS` Series Is Not Independent Verification

Prometheus tracks active alert instances in `ALERTS`:

~~~promql
ALERTS{alertname="Watchdog",alertstate="firing"}
~~~

Useful while the rule engine lives, yet:

- If Prometheus dies, `ALERTS` becomes unqueryable there.
- If the rule is deleted, `Watchdog` disappears from instant queries.
- Stale TSDB reads mislead timestamps.
- It proves nothing about Alertmanager or webhook delivery.

**Treat it purely as an internal telemetry point**, never an independent dead-man's-switch.

### 9.7. Version Hygiene and Series Accuracy

Rule and notifier metrics differ by Prometheus/Alertmanager version and topology:

1. Query live `/metrics` and APIs in staging.
2. Confirm metric types, labels, and units.
3. Always put `rate()` before `sum()` on Counters.
4. Check No Data behavior and label cardinality.
5. Assign owners to recording/alerting rules.
6. Confirm HA replicas aren't double-counted.
7. Run an external checker for collector or full-stack outages.

Never cite self-metrics as proof of end-to-end health when the external receiver reports zero fresh receipts.

## 10. Lab Architecture: Testing the Alert Pipeline in Isolated Docker Compose

### 10.1. Permitted Scope and What the Lab Does Not Prove

Lab architecture:

~~~text
Synthetic signal (Python) → Prometheus scrape
                                   ↓
                       Alerting rules: Watchdog
                       + CanaryProbeFailed
                       + CanaryExporterDown
                                   ↓
                            Alertmanager
                                   ↓
                         Python webhook receiver
                                   ↓
                      Local host test / receipt checker
~~~

Everything runs locally on a test machine—never touching production Alertmanager, email/SMS/pagers, or live customer metrics. Host ports bind **strictly to loopback**. No Kubernetes or external dependencies beyond Docker/Python containers are required.

**Limitation:** Because the webhook receiver and local checker share **the same Docker host** as Prometheus, this is **not fault-domain independent**. It validates receipt contracts and simulates "missing heartbeats". Production independence requires hosting the checker and backup notifier outside the primary cluster, region, and provider.

### 10.2. Five-File Directory Layout

~~~text
alert-path-lab/
  compose.yaml
  prometheus.yml
  alert-rules.yml
  alertmanager.yml
  lab_server.py
~~~

All snippets below are **lesson materials**, not files pre-written on your workspace. Save them in a fresh **sandbox folder** when practicing.

### 10.3. `prometheus.yml`

~~~yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  evaluation_interval: 5s
  external_labels:
    monitor_cluster: alert-lab

rule_files:
  - /etc/prometheus/alert-rules.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: canary-signal
    static_configs:
      - targets:
          - signal:8081
        labels:
          lab: self-monitoring-010
~~~

`scrape_timeout` stays below `scrape_interval`; adjust timeouts for real exporters' latencies. `external_labels.monitor_cluster` tags outbound alerts and is not an ACL nor automatically present on local raw queries. Prometheus dispatches alerts to `alerting.alertmanagers` whenever rules fire.

### 10.4. `alert-rules.yml`

~~~yaml
groups:
  - name: monitoring.lab.watchdog
    interval: 5s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
          purpose: deadman
        annotations:
          summary: "Lab Watchdog stays firing while rule manager lives"

  - name: monitoring.lab.synthetic
    interval: 5s
    rules:
      - alert: CanaryProbeFailed
        expr: |
          canary_dependency_ready{
            job="canary-signal",
            domain="sandbox"
          } == 0
        for: 15s
        labels:
          severity: info
          test_only: "true"
        annotations:
          summary: "Synthetic canary intentionally toggled to failing"
          description: "Not a real application outage"

      - alert: CanaryExporterDown
        expr: up{job="canary-signal"} == 0
        for: 15s
        labels:
          severity: info
          test_only: "true"
        annotations:
          summary: "Synthetic exporter unreachable"
~~~

In the lab:

- `Watchdog` always returns a vector element on group evaluation and stays **FIRING**.
- `CanaryProbeFailed` appears only when the metric equals **0**.
- `CanaryExporterDown` fires only while the target **stays in the scrape pool** with `up=0`, unlike targets dropped from discovery.

Alerts flow strictly to the **lab webhook**, never real engineers. `for: 15s` sets minimum condition persistence across evaluations, not an end-to-end delivery guarantee.

### 10.5. `alertmanager.yml`

~~~yaml
global:
  resolve_timeout: 1m

route:
  receiver: lab-webhook
  group_by:
    - alertname
  group_wait: 0s
  group_interval: 15s
  repeat_interval: 1m

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://receiver:8082/webhook
        send_resolved: true
~~~

Sharing one receiver is valid **strictly for this lab**. In production, route Watchdog strictly to the external dead-man's-switch and business alerts to team receivers; mixing them floods responders with continuous Watchdog noise.

`repeat_interval: 1m` speeds up missing-heartbeat drills, while `group_interval: 15s` and `group_wait: 0s` show fast lab feedback; production routes should tune grouping around SLOs, noise, and Alertmanager best practices.

### 10.6. `lab_server.py`: Dual Signal/Receiver Roles

~~~python
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ROLE = os.environ.get("ROLE", "signal")
PORT = int(os.environ.get("PORT", "8081"))
LOCK = threading.Lock()
STATE = {"healthy": True, "events": []}
MAX_EVENTS = 200


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload, content_type="application/json"):
        if isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/healthz":
            return self.reply(200, {"role": ROLE, "ok": True})

        if ROLE == "signal" and route == "/metrics":
            with LOCK:
                value = 1 if STATE["healthy"] else 0
            body = (
                "# HELP canary_dependency_ready Synthetic canary health.\n"
                "# TYPE canary_dependency_ready gauge\n"
                f'canary_dependency_ready{{service="alert-lab",domain="sandbox"}} {value}\n'
            )
            return self.reply(200, body, "text/plain; version=0.0.4")

        if ROLE == "receiver" and route == "/events":
            with LOCK:
                events = list(STATE["events"])
            return self.reply(200, {"events": events, "count": len(events)})

        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        route = urlsplit(self.path)

        if ROLE == "signal" and route.path == "/toggle":
            value = parse_qs(route.query).get("state", [""])[0]
            if value not in ("healthy", "broken"):
                return self.reply(400, {"error": "state must be healthy or broken"})
            with LOCK:
                STATE["healthy"] = (value == "healthy")
            return self.reply(200, {"healthy": value == "healthy"})

        if ROLE == "receiver" and route.path == "/webhook":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 131072:
                    return self.reply(413, {"error": "payload size invalid"})
                raw = self.rfile.read(size)
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    return self.reply(400, {"error": "object expected"})
                alerts = payload.get("alerts", [])
                if not isinstance(alerts, list):
                    return self.reply(400, {"error": "alerts must be list"})
                event = {
                    "received_at": time.time(),
                    "status": payload.get("status"),
                    "receiver": payload.get("receiver"),
                    "groupKey": payload.get("groupKey"),
                    "alerts": [
                        {
                            "status": item.get("status"),
                            "alertname": item.get("labels", {}).get("alertname"),
                            "severity": item.get("labels", {}).get("severity"),
                            "monitor_cluster": item.get("labels", {}).get("monitor_cluster"),
                        }
                        for item in alerts
                        if isinstance(item, dict)
                    ],
                }
            except (ValueError, TypeError, KeyError, AttributeError):
                return self.reply(400, {"error": "invalid JSON payload"})
            with LOCK:
                STATE["events"].append(event)
                STATE["events"] = STATE["events"][-MAX_EVENTS:]
            print(json.dumps(event), flush=True)
            return self.reply(200, {"ok": True})

        return self.reply(404, {"error": "not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Starting lab role={ROLE} port={PORT}", flush=True)
    server.serve_forever()
~~~

This is a **demo server** lacking TLS/AuthN, identity scoping, and persistent storage. Never run this code as a production Watchdog receiver. Bind only to host `127.0.0.1` over an isolated Docker network and never send sensitive payloads to `/webhook`.

`MAX_EVENTS` rotates older entries in RAM; production receipt checkers must **persist last-seen timestamps per monitor identity**, authenticate senders against spoofing, and log audit/retry states.

### 10.7. `compose.yaml`

~~~yaml
services:
  signal:
    image: python:3.12-alpine
    command: ["python", "/app/lab_server.py"]
    environment:
      ROLE: signal
      PORT: "8081"
    volumes:
      - ./lab_server.py:/app/lab_server.py:ro
    ports:
      - "127.0.0.1:18081:8081"

  receiver:
    image: python:3.12-alpine
    command: ["python", "/app/lab_server.py"]
    environment:
      ROLE: receiver
      PORT: "8082"
    volumes:
      - ./lab_server.py:/app/lab_server.py:ro
    ports:
      - "127.0.0.1:18082:8082"

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./alert-rules.yml:/etc/prometheus/alert-rules.yml:ro
      - prometheus-lab-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - signal
      - alertmanager

  alertmanager:
    image: prom/alertmanager:latest
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-lab-data:/alertmanager
    ports:
      - "127.0.0.1:19093:9093"
    depends_on:
      - receiver

volumes:
  prometheus-lab-data: {}
  alertmanager-lab-data: {}
~~~

**Four containers**: signal, receiver, prometheus, alertmanager. **Two dedicated volumes**: Prometheus TSDB and Alertmanager state. On a default Compose project network, containers communicate internally while host ports bind solely to loopback for learner inspection.

**Important:** `latest` suits conceptual lab demos only; pin reviewed digests/tags in production. `depends_on` orders container creation only and **does not wait for service readiness**.

### 10.8. Static Validation Before Startup

Inside the lab folder:

~~~bash
docker compose config

# Validate rules and configs with tools inside the images:
docker compose run --rm --no-deps --entrypoint promtool \
  prometheus check rules /etc/prometheus/alert-rules.yml

docker compose run --rm --no-deps --entrypoint promtool \
  prometheus check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps --entrypoint amtool \
  alertmanager check-config /etc/alertmanager/alertmanager.yml
~~~

Run `promtool`/`amtool` matching your pinned image release. Static validation confirms **syntax/config only**, not live event delivery.

### 10.9. Start the Sandbox

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=80 prometheus
docker compose logs --tail=80 alertmanager
docker compose logs --tail=80 receiver
~~~

Endpoints:

| Component | Host URL | Purpose |
| --- | --- | --- |
| Synthetic signal | `http://127.0.0.1:18081` | `/metrics`, `/toggle` |
| Prometheus | `http://127.0.0.1:19090` | `/rules`, `/alerts`, HTTP API |
| Alertmanager | `http://127.0.0.1:19093` | Alert state and routes |
| Webhook receiver | `http://127.0.0.1:18082` | `/events`, `/healthz` |

**Never expose lab URLs publicly.** Demo services lack auth, and `/toggle` must remain private. On Docker Desktop for Windows/Mac, verify loopback bindings per runtime behavior.

### 10.10. Step A — Confirm Synthetic Exporter Scrapes Cleanly

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:18081/metrics'
~~~

Expected:

~~~text
# HELP canary_dependency_ready Synthetic canary health.
# TYPE canary_dependency_ready gauge
canary_dependency_ready{service="alert-lab",domain="sandbox"} 1
~~~

Prometheus queries:

~~~promql
up{job="canary-signal"}

canary_dependency_ready{job="canary-signal",domain="sandbox"}
~~~

Expect `up=1` and gauge value **1** after scraping. If `up=0`, stop and inspect networking, container logs, URL, metrics syntax, and `/targets` before proceeding.

### 10.11. Step B — Watchdog Must Be FIRING and Visible on Webhook

On Prometheus:

~~~promql
ALERTS{alertname="Watchdog",alertstate="firing"}
~~~

Or via API:

~~~bash
curl --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode \
  'query=ALERTS{alertname="Watchdog",alertstate="firing"}'
~~~

Expect one Watchdog instance once evaluated. Verify **actual receiver delivery**:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:18082/events'
~~~

Expected JSON shape:

~~~json
{
  "count": 1,
  "events": [
    {
      "status": "firing",
      "alerts": [
        {
          "status": "firing",
          "alertname": "Watchdog"
        }
      ]
    }
  ]
}
~~~

This is an **illustrative structural excerpt**, not exact verbatim output: the lab receiver also records `received_at`, `receiver`, `groupKey`, `severity`, and `monitor_cluster`, and `count` increments across deliveries. Alertmanager may take a brief startup delay before sending the first webhook.

### 10.12. Step C — Toggle Canary to Failing and Observe Transitions

Lab only:

~~~bash
curl --silent --show-error \
  --request POST \
  'http://127.0.0.1:18081/toggle?state=broken'
~~~

Expected JSON:

~~~json
{"healthy": false}
~~~

After the next scrape:

~~~promql
canary_dependency_ready{job="canary-signal"} == 0
~~~

Returns one vector element (value **0**, since comparison without `bool` preserves values). The alert advances:

~~~text
INACTIVE → PENDING → FIRING
~~~

Check alerts:

~~~promql
ALERTS{alertname="CanaryProbeFailed",alertstate="pending"}

ALERTS{alertname="CanaryProbeFailed",alertstate="firing"}
~~~

Showing only `pending` does not prove Alertmanager received `firing`. Wait through `for: 15s` and rule evaluation—never shorten `for` in production simply to speed up tests.

### 10.13. Step D — Verify Receiver Got the Canary Alert

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:18082/events'
~~~

Look for an event matching:

~~~text
status: firing
alerts[*].alertname: CanaryProbeFailed
alerts[*].status: firing
~~~

This proves:

~~~text
synthetic exporter → Prometheus scrape → rule FIRE
→ notifier → Alertmanager grouping/route → webhook HTTP receipt
~~~

This **does not yet** prove SMS/email dispatch or human ACK, since the lab includes no live external pager provider.

### 10.14. Step E — Toggle Signal Healthy and Observe Resolved

~~~bash
curl --silent --show-error \
  --request POST \
  'http://127.0.0.1:18081/toggle?state=healthy'
~~~

Expect `canary_dependency_ready` to return to **1**, the alert to exit `FIRING` after evaluation, and the receiver to capture a `resolved` event per Alertmanager timing and `send_resolved: true`. Newly restarted receivers or grouping intervals can delay resolved events briefly; avoid prematurely flagging failure over short windows.

### 10.15. Step F — Distinguish Exporter DOWN From Failing App Canary

In the lab:

~~~bash
docker compose stop signal
~~~

Because `signal:8081` remains in `static_configs`, the next scrape yields:

~~~promql
up{job="canary-signal"} == 0
~~~

returning `0`. Past `for: 15s`, `CanaryExporterDown` fires; meanwhile `CanaryProbeFailed` does not fire on exporter loss alone because no new gauge sample equal to `0` is written.

Restore:

~~~bash
docker compose start signal
~~~

Python `STATE` reinitializes `healthy=True`, restoring `up=1` and gauge `1`. Pair `up`/presence rules as **complements** to canary value rules rather than expecting one to cover both.

### 10.16. Step G — Inspect Alertmanager API (Read-Only)

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:19093/api/v2/alerts'
~~~

Returns active alerts tracked by Alertmanager (subject to timestamps, expiry/resolution, and query filters). Cross-check Prometheus `/api/v1/alerts`, Alertmanager `/api/v2/alerts`, and receiver `/events` to isolate exactly where alerts stop.

**Never** call `POST /api/v2/alerts` in production to test deliveries—it bypasses Prometheus and can page real responders.

### 10.17. Step H — Clean Up the Lab

Toggle the synthetic signal healthy while running, then:

~~~bash
docker compose down
~~~

This preserves named volumes by default. Delete disposable volumes only after verifying the Compose project name and confirming zero needed data—never carry volume deletion commands into production.

### 10.18. Lab Result Sheet

| Check | Expected |
| --- | --- |
| Initial `/metrics` | `canary_dependency_ready=1` |
| `up{job="canary-signal"}` | 1 while exporter lives |
| Watchdog rule | FIRING while Prometheus rule manager lives |
| Watchdog on receiver | Firing notification for `alertname="Watchdog"` |
| Toggle broken | Exporter gauge flips to 0 |
| Canary rule | `PENDING`, then `FIRING` past `for` |
| Canary webhook | Receiver stores `CanaryProbeFailed` firing event |
| Toggle healthy | Gauge 1, alert resolves per timing |
| Stop signal | `up=0`, `CanaryExporterDown` past `for` |
| No production pager configured | Zero production alerts sent |
| Independent fault domain | **Not achieved inside Docker Compose** |

True technical verification is not "I saw Watchdog in Grafana", but **confirming synthetic events reached the target receiver within deadline with audited timestamps, and ensuring an external out-of-domain checker detects missing heartbeats in production**.

## 11. Writing an External Receipt Checker: Don't Confuse "Receiver Up" With "Heartbeat Arriving"

### 11.1. Goal of a One-Shot Checker

The lab receiver exposes `GET /events` holding up to the latest 200 webhooks. Run a **one-shot host script** inspecting the newest `Watchdog` FIRING receipt timestamp. Without sending pagers, it exits with:

~~~text
0 = HEALTHY: fresh Watchdog firing receipt present
2 = MISSING: no Watchdog receipt or past max age
3 = UNKNOWN: unable to reach or parse receipt endpoint
~~~

Remember: exit code 3 **is not healthy**. In production, an external monitor must raise an incident over another channel whenever the receipt endpoint fails or data is untrustworthy.

### 11.2. Optional `check_receipt.py` Example (Python Standard Library)

~~~python
import json
import os
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

URL = os.environ.get(
    "LAB_RECEIPT_URL",
    "http://127.0.0.1:18082/events",
)
MAX_AGE_SECONDS = float(os.environ.get("LAB_MAX_AGE_SECONDS", "150"))

try:
    with urlopen(URL, timeout=3) as resp:
        data = json.loads(resp.read(131072))
    events = data["events"]
    if not isinstance(events, list):
        raise ValueError("events must be an array")
except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
    print("UNKNOWN: receipt endpoint unavailable or malformed:", exc)
    sys.exit(3)

valid_times = []
for event in events:
    if not isinstance(event, dict) or event.get("status") != "firing":
        continue
    stamp = event.get("received_at")
    if not isinstance(stamp, (int, float)):
        continue
    for alert in event.get("alerts", []):
        if not isinstance(alert, dict):
            continue
        if (
            alert.get("alertname") == "Watchdog"
            and alert.get("status") == "firing"
        ):
            valid_times.append(stamp)
            break

if not valid_times:
    print("MISSING: no FIRING Watchdog receipt found")
    sys.exit(2)

age = max(0.0, time.time() - max(valid_times))
if age > MAX_AGE_SECONDS:
    print(f"MISSING: last Watchdog is {age:.0f}s old")
    sys.exit(2)

print(f"HEALTHY: last Watchdog received {age:.0f}s ago")
sys.exit(0)
~~~

**Educational script only.** It lacks spoof protection, replay checks, skew tolerance, durable state, and outbound paging. Production requires authenticated identity/transport, monitor inventories, durable state, retries, monotonic age checks, and a real **backup notification provider**.

### 11.3. Running the Check on the Lab Host

Once Watchdog shows in `/events`:

~~~bash
# Runs from host able to query receiver on loopback.
python3 check_receipt.py
~~~

Expect `HEALTHY` (exit code 0) with fresh Watchdogs. With `repeat_interval: 1m` and a 150s threshold, delayed notifications under heavy load can trip the threshold; size thresholds from observed cadence and jitter.

### 11.4. Simulating Prometheus Loss

After confirming Watchdog receipts:

~~~bash
docker compose stop prometheus
~~~

Past the threshold, no fresh Watchdog FIRING alerts leave Prometheus. Alertmanager may send resolved notices or replay cached alerts until expiry, while our checker **counts only Watchdog firing receipts**.

**Note on detection latency:** Alertmanager may continue repeating the last received Watchdog **until expiry or resolution** per notifier/Alertmanager timing. Hence several cached Watchdog webhooks may reach the receiver after Prometheus dies before stopping. Never assume `MISSING` fires at `death_time + MAX_AGE_SECONDS` sharp—measure expiry timing empirically against RTO targets. For very tight deadlines, pair with an authenticated out-of-band direct heartbeat while remembering direct heartbeats verify a **different** path than Alertmanager routing.

~~~bash
python3 check_receipt.py
~~~

Eventually returns `MISSING` (exit 2) while the receiver stays up and nothing spoofs Watchdogs. **Never poll this script every second** as a fake daemon; production uses scheduled external checkers alerting over isolated providers.

Restart Prometheus:

~~~bash
docker compose start prometheus
~~~

Once Prometheus reloads rules, fires Watchdog, and Alertmanager dispatches it, the checker returns `HEALTHY`. Otherwise inspect `/rules`, `/alerts`, Alertmanager, and the receiver.

### 11.5. Simulating Alertmanager Loss

~~~bash
docker compose stop alertmanager
~~~

Prometheus still lists Watchdog **FIRING** under `/alerts`, yet outbound delivery stops. Past threshold, the checker reports **MISSING**, proving:

> **Watchdog FIRING inside Prometheus is not enough to prove alerts are reaching receivers.**

Restore:

~~~bash
docker compose start alertmanager
~~~

Confirm Watchdog receipts resume rather than assuming Container `Running` equals recovered alerting.

### 11.6. Simulating Receiver Loss

~~~bash
docker compose stop receiver
~~~

Alertmanager logs webhook retries and delivery errors. Querying `/events` fails and exits **UNKNOWN / code 3**, never `HEALTHY`. Production checkers must escalate inability-to-verify onto backup alarms rather than ignoring it.

~~~bash
docker compose start receiver
~~~

Because the lab receiver stores events **in RAM**, restarting clears history—do not expect pre-restart receipts afterward. Production receivers need durable last-seen state per monitor identity.

### 11.7. What Keeps This Lab Short of Full Independence?

In this lab, the script runs on **the same host** as the containers. Host power loss kills both the lab and the checker. Shared providers or networks create the same blind spot.

To harden for production:

1. Move the checker into an isolated failure domain.
2. Secure the heartbeat/receipt endpoint with anti-spoof auth and durable storage.
3. Configure a second notification provider independent of primary Alertmanager.
4. Monitor the external checker's own health.
5. Maintain expected heartbeat inventories externally.
6. Run **real network/cluster cut drills** in staging/chaos sandboxes to verify backup pages arrive.
7. Log human receipt/ACK evidence if included in your SLO.

Never call a Grafana query hitting the same Prometheus an "independent alerting path", no matter how clever the PromQL.

## 12. Controlled Failure-Injection Drill Matrix

### 12.1. Test Every Layer and Record Where Signals Stop First

| Sandbox Fault | Canary `up` | Prometheus Rule | Alertmanager | Webhook Event | External Receipt Checker |
| --- | --- | --- | --- | --- | --- |
| Normal | 1 | Watchdog FIRING, canary inactive | Receives Watchdog | Firing Watchdog present | Healthy |
| Synthetic gauge flips to 0 | 1 | Canary PENDING -> FIRING | Receives canary | `CanaryProbeFailed` present | Watchdog stays healthy |
| Synthetic exporter DOWN | 0 | `CanaryExporterDown` past `for` | Receives alert if path works | Exporter-down event present | Watchdog stays healthy |
| Rule removed / Prometheus stopped | Unqueryable if Prom stopped | Stops eval | No fresh alerts | No fresh Watchdog | Missing past threshold |
| Alertmanager DOWN | May stay 1 | Watchdog stays FIRING | Stops processing | No new notifications | Missing past threshold |
| Webhook receiver DOWN | May stay 1 | Rules evaluate | Delivery errors/retries | Endpoint unreachable | Unknown -> backup alarm |
| Watchdog silenced at AM | May stay 1 | Watchdog stays FIRING | Notifications suppressed | No fresh Watchdog | Missing |
| Primary network egress lost | May stay 1 | Rules evaluate | Depends on outage boundary | Usually no receipts | Out-of-domain checker pages |
| One HA replica DOWN | Surviving peer continues | Surviving peer evaluates | Continues if routed properly | Receipts arrive from survivor | Healthy per logical monitor contract |
| Both HA replicas / cluster DOWN | Unqueryable locally | Stops eval | No fresh alerts | No fresh Watchdog | Missing |

Never trigger all these faults directly in production. Config/silence/routing chaos drills belong in **dedicated isolated environments** with clear dependencies and rollback plans.

### 12.2. Why One API "Test Alert" Does Not Test the Full Pipeline

Injecting directly into Alertmanager `POST /api/v2/alerts` **skips exporters, scraping, TSDB, rule evaluation, and Prometheus notifiers**. Label test scopes explicitly:

~~~text
Test A: External direct alert → AM → receiver
        Coverage: routing + delivery only

Test B: Synthetic exporter failure value → scrape → PromQL rule
        → notifier → AM → receiver
        Coverage: data pipeline + routing + receipt

Test C: Watchdog → AM → external checker misses it when path dies
        Coverage: silence detection + independent notification
~~~

Never collapse these tests into one API ping and declare full pipeline coverage.

### 12.3. Testing Silences and Inhibitions Separately

Suppose someone accidentally creates a silence matching `alertname=Watchdog`. Prometheus still shows:

~~~promql
ALERTS{alertname="Watchdog",alertstate="firing"}
~~~

Alertmanager lists it as silenced/suppressed in its UI/API, and webhooks stop arriving at the receiver. The independent checker must detect missing receipts.

Verify in an **Alertmanager sandbox** with a short-lived silence and clean removal; in production, protect Watchdog with change controls and never intentionally silence production heartbeats.

### 12.4. Label Routing Breakage After Chart Upgrades

Suppose a route requires:

~~~yaml
matchers:
  - severity="none"
  - monitor_cluster="prod-observability"
~~~

yet a Helm refactor renames `monitor_cluster` to `cluster`. The rule still fires and Alertmanager receives it, yet the Watchdog route **misses** and falls into the default receiver—causing:

- Always-firing Watchdog spam hitting human responders.
- Missing heartbeats causing external checker alarms simultaneously.

After every label or route edit, test **sample alert payloads and routing output** in a sandbox or with `amtool` rather than running YAML syntax checks alone.

### 12.5. Fault Injection in HA: Aiming for Logical Service Continuity

With HA replicas A and B running identical scrapes and rules, a single process crash should **not** break alerting:

1. Confirm both A and B evaluate Watchdog (or per-replica per contract).
2. Confirm the external monitor receives clean logical heartbeats.
3. Stop A in the sandbox; B continues sending.
4. Confirm the external checker does **not** report a full alerting outage under a logical-service contract.
5. Verify a secondary alert still reports **replica A DOWN** if required.
6. Stop B; verify the checker detects missing logical heartbeat.
7. Restore A and B and confirm zero runaway duplicates or false resolutions.

Alertmanager identity deduplication differs from TSDB metric deduplication. Never run `sum without(replica)` at the query layer expecting Alertmanager-style deduplication.

### 12.6. Faults Never to Induce in Production for Testing

- Never shut down primary Prometheus/Alertmanager serving live workloads.
- Never delete production `PrometheusRule` or receiver routes just to see who calls.
- Never create unbounded wildcard silences.
- Never deliberately corrupt production secrets or TLS certs.
- Never block cluster-wide DNS or egress without chaos approval and rollback.
- Never send synthetic test alerts into live human pagers outside scheduled drills.
- Never enable admin/lifecycle APIs solely for convenience testing.

The objective is **measuring and strengthening alerting**, never causing a second outage.

## 13. Kubernetes Deployment With Prometheus Operator

### 13.1. `PrometheusRule` for Watchdog

Under Prometheus Operator, declare rules via `PrometheusRule` CRDs instead of hand-editing files inside Pods:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: monitoring-watchdog
  namespace: observability
  labels:
    release: observability-stack
    observability-owner: platform
spec:
  groups:
    - name: monitoring.watchdog
      interval: 30s
      rules:
        - alert: Watchdog
          expr: vector(1)
          labels:
            severity: none
            purpose: deadman
            monitor_cluster: production
          annotations:
            summary: "Always-firing Watchdog heartbeat"
~~~

**Match the `release` label to your live selector** instead of guessing Helm release names. Applying a `PrometheusRule` to Kubernetes **does not guarantee** Prometheus loads it. Verify:

1. `Prometheus.spec.ruleNamespaceSelector` matches the CR's namespace.
2. `Prometheus.spec.ruleSelector` matches `metadata.labels`.
3. Operator RBAC and watch permissions cover the namespace.
4. Generated rules appear in `/rules` with health OK.
5. `/alerts` lists `Watchdog` FIRING.
6. The external receipt checker receives fresh heartbeats.

### 13.2. `ruleSelector` vs `ruleNamespaceSelector`

| Prometheus CR Field | Selects | Notes |
| --- | --- | --- |
| `ruleSelector` | `PrometheusRule` objects by `metadata.labels` | `null` selects nothing per standard Operator semantics; `{}` selects all objects in selected namespaces |
| `ruleNamespaceSelector` | Namespaces containing `PrometheusRule`s | `null` usually restricts to Prometheus's own namespace; `{}` selects all namespaces watched by Operator |

Verify exact behavior against your deployed Prometheus Operator CRD/API docs. Never set both selectors to `{}` in production just because Watchdog went missing—that can pull untrusted rules across all namespaces, flooding alerts and CPU.

### 13.3. Watchdog vs External Canary in Kubernetes

A synthetic exporter in a sandbox namespace uses a `Service` + `ServiceMonitor`:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: alert-path-canary
  namespace: observability-test
  labels:
    release: observability-stack
spec:
  namespaceSelector:
    matchNames:
      - observability-test
  selector:
    matchLabels:
      app: alert-path-canary
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

You still need a **Kubernetes `Service`** matching `app=alert-path-canary` exposing a port **named `metrics`** targeting the exporter, plus matching `serviceMonitorNamespaceSelector` / `serviceMonitorSelector`, NetworkPolicies, and RBAC.

If the `ServiceMonitor` isn't selected, the canary rule may still load while `canary_dependency_ready` stays **empty**. Check `/targets` and `/service-discovery` before tuning `for`.

### 13.4. Sending Watchdog From Each Shard or Replica

In multi-shard topologies:

~~~text
shard0: replica a + replica b
shard1: replica a + replica b
~~~

Decide upfront:

- Monitor **each replica** or logical shard health?
- Require heartbeats from **each region**?
- Does Alertmanager/HA deduplication merge identical `alertname=Watchdog` alerts?
- Where does the external checker pull expected shard counts during autoscaling/rebalancing?

If a checker expects two regions yet receives one merged global Watchdog, losing one region completely still looks falsely green. Use stable `cluster`/`region`/`shard` identity labels independent of ephemeral `pod_uid` values.

### 13.5. Keep the Checker Out of Shared Outage Domains

Running a Watchdog receiver inside the same cluster/namespace helps verify routing during labs, yet provides zero protection against full-cluster failure. Host production checkers outside analyzed primary fault domains covering DNS, egress, IAM/secret rotation, and Alertmanager failures.

### 13.6. `kube-prometheus-stack` and Built-In Watchdogs

Many `kube-prometheus-stack` / Operator setups ship a default `Watchdog` alert. Still:

- Never assume chart upgrades preserve exact names, labels, or routes.
- Confirm the rule is selected and visible on `/rules`.
- Inspect live Alertmanager config to verify Watchdog routing and absence of silences.
- Avoid accidentally deploying **two** competing Watchdogs sharing one identity.
- Re-audit label contracts and routing on every chart upgrade.

Even with a built-in Watchdog rule, pairing with an external receipt checker and backup channel is what turns it into a working dead-man's-switch.

### 13.7. RBAC and NetworkPolicy for Test Paths

- Restrict canary/Watchdog `PrometheusRule` edits to GitOps service accounts and monitoring owners.
- Keep canary testers isolated from Prometheus admin flags and live production receivers.
- Enforce source allowlists and **AuthN/mTLS** on production webhook receivers.
- Allowlist and audit egress to external dead-man endpoints.
- Grant on-call read access without opening arbitrary mutation endpoints.
- Separate `pods/portforward` / `pods/exec` permissions from HTTP API query permissions.

Never rely on `test_only=true` labels as access control—without enforced policies, labels alone block nothing.

## 14. Alertmanager Routing, HA, and Delivery Semantics

### 14.1. Alertmanager Does Not Dispatch One Webhook per Evaluation

Prometheus may evaluate `Watchdog` every 30s, while Alertmanager:

1. Receives alerts from Prometheus notifiers.
2. Groups by configured labels / group key.
3. Applies silences, inhibitions, and mute/active time intervals.
4. Dispatches first notifications after `group_wait`.
5. Dispatches group updates at `group_interval` when state shifts.
6. Repeats notifications while still firing per `repeat_interval` and active windows.

**Never assume "30s rule interval equals a webhook every 30s".** Tune checkers against measured **receiver delivery intervals**.

### 14.2. Mis-Matched Watchdog Route

Notice this **excerpt inside `route.routes`** (not a standalone Alertmanager config):

~~~yaml
routes:
  - receiver: watchdog-external
    matchers:
      - alertname="Watchdog"
      - monitor_cluster="prod"
~~~

If the live alert carries `monitor_cluster="production"`, this route **never matches**. The alert leaks into the default on-call pager while the external checker flags missing heartbeats.

Verify live labels in Alertmanager API/UI, check syntax with `amtool check-config`, and validate routing where tooling supports it. **Passing YAML syntax does not prove routes match live alerts.**

### 14.3. Alertmanager HA Dedup Differs From TSDB Data Dedup

Two Prometheus replicas send alerts bearing **identical logical labels** to an HA Alertmanager cluster. Alertmanager deduplicates notifications by alert fingerprint and group; configure `external_labels` / `alert_relabel_configs` carefully so extraneous labels like `replica=a/b` do not split one logical alert into duplicate pages.

At the same time:

- Preserve **cluster/shard/region** labels when checkers monitor individual zones.
- Remember Alertmanager HA does not deduplicate TSDB metrics in Grafana or global PromQL.
- When one replica dies, logical-cluster checkers stay healthy as long as the peer survives.
- Spread Alertmanager cluster peers across fault domains and test network partitions.

### 14.4. Alertmanager HTTP 2xx Is Not On-Call ACK

Webhook HTTP 200 proves the endpoint received the request. Downstream queues, provider APIs, rotation lookups, human alerting, and escalations still follow. Track provider/ACK events explicitly when human response is part of the SLO, backed by an independent channel.

### 14.5. Resolved Notifications Have Caveats Too

`send_resolved: true` dispatches resolution notices when Alertmanager sees alerts end. If Alertmanager dies, Prometheus stops evaluating, or alerts expire/get silenced, resolved messages never arrive promptly. Monitor **firing delivery** and **resolution delivery** separately when required.

### 14.6. Silence Permissions Control Alerting Power

Anyone holding Alertmanager write permissions can silence `Watchdog` or critical alerts unless guarded:

- Audit user, matchers, start/end timestamps, owners, and tickets on every silence.
- Block unreviewed wildcard or indefinite silences and inhibitions targeting Watchdog.
- Keep external checkers decoupled from primary Alertmanager silence state.
- Re-test canary routing after every `alertmanager.yml` / `AlertmanagerConfig` edit.
- Restrict mutation APIs strictly to authorized identities.

### 14.7. Retries, Grouping, and SLI Denominators

Retries can deliver multiple HTTP payloads for one logical alert. Never count raw HTTP requests as independent drills; deduplicate by **test ID / logical alert**:

~~~text
Logical alert event:      CanaryProbeFailed test #42
HTTP attempts:            3 (2 failed, 1 accepted)
Successful deliveries:    1
Human acknowledgements:   0 or 1
~~~

Conversely, one webhook may bundle **multiple alerts inside a single group**. Measure success/failure at the intended drill ID, alert instance, or receipt granularity rather than equating HTTP calls with alerts.

## 15. Security and Integrity of the Independent Verification Path

### 15.1. Prevent Anyone From Spoofing "Monitoring Healthy"

An unauthenticated dead-man's-switch can be bypassed if untrusted callers post fake Watchdogs:

~~~text
Untrusted actor → POST /heartbeat monitor_cluster=production
                → checker HEALTHY (false)
~~~

Mitigate via:

- TLS/mTLS or managed HMAC signatures.
- Binding authenticated **sender identity -> server-side `monitor_id`**.
- Timestamp/replay validation and threat-modeled rate limits.
- Secure secret rotation without ever logging tokens.
- Auditing valid/invalid receipts and alerting on anomalous sources.
- Durable persistence for last-seen timestamps and expected monitor inventories.

### 15.2. Webhook Receivers Must Require Auth and Limits

An open webhook endpoint risks payload DoS, disk exhaustion, or spoofed heartbeats. Enforce network allowlists, authentication, schema validation, payload size/rate limits, and log redaction. Lab Python code does **not** meet production security standards.

### 15.3. Sensitive Metadata Inside Alert Annotations

Alerts often carry labels like:

~~~text
cluster=prod-eu
namespace=payments
service=checkout
route=/orders/{id}
~~~

These represent sensitive internal topology. Never embed tokens, passwords, customer emails/IDs, or secret-bearing URLs inside metric labels or annotations. Webhooks, logs, and paging providers store copies outside TSDB—apply retention and access controls everywhere.

### 15.4. Separating Test Trigger Privileges From Live Pager Controls

| Principal | Needed Permissions | Never Grant |
| --- | --- | --- |
| Synthetic tester | Toggle **sandbox canary** | Edit production alerts or receivers |
| Prometheus process | Scrape canary, send alerts to approved AM | Cluster-admin / TSDB admin |
| Alertmanager process | Send Watchdog to external checker | Arbitrary external datastore writes |
| External checker | Receive/store heartbeats; call backup notifier | Read raw TSDB across unrelated teams |
| On-call viewer | View events and ACK assigned pages | Wildcard silences or unmanaged secret edits |
| GitOps owner | Reviewed/rollback-capable rule and route edits | Unaudited global write privileges |

A `severity=info` test label does **not** make production routing safe if matchers drift. Segregate test receivers and credentials completely.

### 15.5. Monitor the Availability of the External Checker Too

External checkers can fail too. Depending on scale:

- Host on an SLA-backed service or separate provider with independent health checks.
- Pair with a peer checker or watcher in a distinct zone.
- Persist missed-heartbeat states durably and alert via fallback channels on notification errors.
- Maintain status dashboards covering both primary stack and external checkers.
- Periodically drill **checker missing alarm -> backup notification**.

Avoid infinite regress ("who watches the watcher watching the watcher"); define an explicit **trusted stopping boundary** and document residual risks.

### 15.6. Audit Trails and Evidence Preservation

Whenever a drill fails, capture:

~~~text
drill_id / monitor_id / cluster / rule_group
expected_start_utc / expected_deadline_utc
exporter_metric_time / last_scrape_time
rule_pending_at / rule_firing_at
prometheus_notifier_state
alertmanager_received_at / groupKey / route
webhook_accepted_at / provider_delivery_at
human_ack_at (if applicable)
observed_failure_stage / owner / ticket
~~~

Redact authorization headers, personal contacts, and secret payloads from timestamp audit logs. Synchronize system clocks or measure clock skew so event ordering stays accurate.

## 16. Separating Intentional Silences, Data Loss, and Pipeline Breakage

### 16.1. Four States Never to Collapse Into "OK"

| State | Signal | Meaning |
| --- | --- | --- |
| **HEALTHY** | Fresh Watchdog receipts from valid source & route | Heartbeat path meets contract |
| **MISSING** | Zero new Watchdogs past deadline | Primary path likely down or blocked |
| **UNKNOWN** | Checker cannot read receipt store or clock broken | Blind state requiring backup escalation |
| **MAINTENANCE** | Time-bounded approved change window | Supervised risk acceptance, not automatically HEALTHY |

**Never** auto-convert `UNKNOWN -> HEALTHY`. A blind checker is loss of observability, not proof of stability.

### 16.2. Silent Failures Without Infrastructure Crashing

Watchdog receipts can vanish even with running servers when:

- Route matchers mismatch labels.
- Accidental silences or inhibitions match Watchdog.
- Timezone mismatches shift mute intervals.
- Alertmanager config reloads fail silently.
- Webhook credentials expire.
- Providers rate-limit with HTTP 429.
- Receivers return HTTP 2xx without persisting state.
- Checkers misconfigure `repeat_interval` expectations.
- Helm upgrades alter identity labels.
- Dedup logic mistakenly merges separate regions/shards.

Never reflexively restart Prometheus when a checker flags `MISSING`; trace backward from the receipt store step by step.

### 16.3. Do Not Rely on `up==0` for Targets Missing From Discovery

~~~promql
up{job="alertmanager"} == 0
~~~

only tracks targets currently inside the scrape pool. Removing a `ServiceMonitor` drops `up` without creating `up=0`. Pair external expected inventories / blackbox checks with `absent_over_time`—remembering **when the rule engine dies, `absent` rules stop running**.

### 16.4. Maintenance Window Mutes Need Dedicated Guardrails

Clusters occasionally require hour-long maintenance where Watchdogs are expected to stop. Maintenance modes must enforce:

- Named owner and ticket rationale.
- Absolute start/end timestamps with finite TTL.
- Scoped `monitor_id` list—never org-wide wildcards.
- At least one external escalation path staying active.
- Automatic escalation if **maintenance expires with no restored heartbeat**.
- Full audit trails and post-maintenance verification.

Never store the checker's maintenance flags **inside the same cluster being maintained**—store them in the independent external platform.

### 16.5. Raising Thresholds to "Fix" Noise Hides Real Outages

If Alertmanager queueing delays Watchdogs, raising the absence deadline from 5 minutes to 1 hour cuts false pages while **blinding outage detection**. Before relaxing thresholds:

1. Measure the distribution of intervals between receipts.
2. Fix root bottlenecks in queues, grouping, retries, or networking.
3. Explicitly balance false-positive rates against detection RTO.
4. Check on-call impact and backup routes.
5. Re-test in sandbox after tuning.

A system that stays quiet solely by waiting too long is unreliable.

## 17. Troubleshooting: Tracing Back From Missing Pages to Signal Origin

### 17.1. Symptom Diagnosis Table

| Symptom | Possible Causes | First Check |
| --- | --- | --- |
| Prometheus `/rules` lacks Watchdog | Rule file/`PrometheusRule` deselected | Runtime rule config, selectors, Operator logs |
| Watchdog in `/rules` with Error health | PromQL/group runtime failure | `/api/v1/rules` health/`lastError` |
| Watchdog loaded, not FIRING | Unexpected expr/label/engine behavior | Query `vector(1)`, `/api/v1/alerts` |
| Watchdog FIRING, AM lacks it | Notifier, SD, network, or TLS error | Prometheus notifier self-metrics/logs |
| AM has Watchdog, receiver empty | Route, silence, inhibition, or mute window | Alertmanager matchers, silences, routes |
| AM gets webhook 4xx/5xx | Receiver auth, schema, or availability | Receiver and Alertmanager logs |
| AM gets webhook 2xx, checker stays MISSING | Receiver didn't persist or wrong `monitor_id` | `received_at`/`monitor_id`/last-seen store |
| Checker cannot reach receipt endpoint | DNS/TLS/network or receiver down | Independent probe and backup route |
| Checker HEALTHY while Prometheus dead | Spoofed/stale replay or wrong Watchdog source | Sender identity, fresh timestamp, `monitor_id` |
| Checker false-pages every minute | `repeat_interval` longer than timeout | Measured receipt cadence and jitter |
| Watchdog hits default pager | Route matcher/label drift | Alert payload vs route ordering |
| Single replica lost, checker flags full outage | Checker expects per-replica over logical HA | Identity contract / dedup alignment |
| One shard dies while shared Watchdog stays healthy | Missing per-shard inventory | Expected monitors per shard |
| Synthetic gauge = 0, no alert fires | Metric name/job/label mismatch | Raw metric query and `/targets` |
| Canary stays PENDING, never FIRING | Insufficient `for` duration or flapping condition | Group interval and alert `activeAt` |
| Canary FIRING, zero webhooks | Notifier / AM routing / delivery failure | AM API and receiver events |
| Synthetic exporter DOWN, canary value alert quiet | Missing series != value 0 | `up==0` and no-data alerts |
| Exporter drops out of discovery | Zero `up` target series | SD inventory and `absent` checks |
| Alertmanager restarted, receipts wiped | Volatile receiver RAM store | Persistent store / boot timestamp |
| Drills fail while Grafana stays green | Dashboard tracks components, not end-to-end | Drill ID, receipt, and ACK logs |
| Receiver receives both firing & resolved | `send_resolved: true` | Filter status properly |
| Duplicate webhooks delivered | Retries, HA grouping, `repeat_interval` | Fingerprint / `groupKey` / dedup |
| AM API injection passes, scrape canary fails | Bypassed Prometheus | Run scrape-based synthetic canary |
| No on-call ACK despite webhook 200 | Provider, schedule, or device delivery failure | Provider accepted/delivered/ACK logs |
| Self-metrics clean, checker flags MISSING | Silent downstream failure | External receipt path and provider |
| Metadata/PII leaks into webhook logs | Unreviewed labels/annotations | Label/schema policy and log retention |
| Alerts vanish after chart upgrade | Selectors, rules, or route labels changed | Rendered Helm vs live runtime rules/config |
| Alertmanager API publicly reachable | Missing network ACL / AuthN | Endpoint inventory and ACLs |

### 17.2. Scenario A — Watchdog Missing From Prometheus

**Observation:** `/rules` lacks the Watchdog group/alert.

Check:

1. Does the rule file or `PrometheusRule` exist in source control?
2. Under Operator, do `ruleSelector` and `ruleNamespaceSelector` match?
3. Are Operator rejection events or parse errors logged?
4. Do Prometheus config/reload logs report errors?
5. Are you inspecting the **exact target Prometheus instance/shard**?

Never touch Alertmanager receivers while Watchdog hasn't even loaded into Prometheus.

### 17.3. Scenario B — Watchdog FIRING, Yet Alertmanager Has Zero Alerts

**Observation:** `ALERTS{alertname="Watchdog",alertstate="firing"}` returns series; Alertmanager shows nothing.

Inspect:

~~~text
Prometheus → alerting.alertmanagers service discovery
           → notifier queue/errors/dropped
           → network/DNS/TLS/auth
           → Alertmanager API receiver health
~~~

If Prometheus discovers zero Alertmanager targets, alerting never dispatches. If discovered yet failing, inspect logs, self-metrics, and NetworkPolicies. Remember `up{job="alertmanager"}=1` does not prove notifier delivery—scraping and alert pushing use **separate connections**.

### 17.4. Scenario C — Alertmanager Has Alert, Yet External Checker Receives Nothing

Check:

1. Alertmanager state: active, silenced, or inhibited?
2. Matching routes: do `alertname`/`cluster`/`monitor_cluster`/`shard` align?
3. Grouping timing (`group_wait`, `group_interval`, `repeat_interval`)?
4. Did receiver URLs, TLS certs, or credentials change or expire?
5. Any AM HTTP notification failure logs/metrics?
6. Did the webhook server receive, persist cleanly, and respond 2xx?
7. Is the checker querying the right `monitor_id` and time range?
8. Is the checker suffering clock skew or mismatched expected intervals?

If the receiver shows fresh firing events while the checker says `MISSING`, fix state mapping, clocks, or the checker—never blindly restart Prometheus.

### 17.5. Scenario D — Alertmanager Routes Watchdog to the Wrong On-Call Pager

**Observation:** Watchdog floods production pagers every few minutes.

Likely causes:

- Watchdog route matcher misses live labels.
- Route ordering / default receiver catches it before the Watchdog sub-route.
- Receiver configs diverged during chart upgrades.
- `continue: true` on nested routes duplicates alerts down multiple paths.

Fix in GitOps config, validate with test payloads against a canary receiver **before** production rollout. Because always-firing alerts spam quickly under short repeat intervals, always pre-verify routing.

### 17.6. Scenario E — Synthetic Alert Stays Quiet Despite Exporter Failure

If toggling produces `canary_dependency_ready=0` with no alert:

~~~promql
canary_dependency_ready{job="canary-signal",domain="sandbox"}
~~~

- Empty vector -> verify metric name, exporter health, target discovery, label filters.
- Value `1` -> toggle failed or hitting wrong instance.
- Value `0` -> inspect alert expression, rule group health, and `for`.
- If the exporter died outright, gauge series go stale/empty; rely on `up==0` and separate no-data alerts.

### 17.7. Scenario F — Checker Stays Falsely Healthy Too Long After Primary Dies

A **dangerous false negative**. Inspect:

- Did another **cluster** accidentally share the same `monitor_id` and update `last_seen`?
- Did HA Alertmanager fail over to a surviving replica while the checker mis-assessed full-cluster health?
- Is someone spoofing or replaying heartbeats?
- Did the checker update `last_seen` on `resolved` or non-firing payloads?
- Is wall-clock skew hiding elapsed age, or did reboots reset state?
- Is the checker reading a stale cache?

Fix via authenticated sender identities, distinct per-monitor IDs, validated receipt timestamps, strict `status=firing` filtering, and transparent expiry rules.

### 17.8. Scenario G — Receiver HTTP 200 While External Provider Fails to Dispatch

A webhook server often queues payloads before forwarding. Separate **ingress acceptance** from **final delivery**:

~~~text
Alertmanager delivery success
   → webhook receipt accepted
   → internal queue processed
   → provider API accepted
   → message delivered / ACKed
~~~

Instrument and alert on each stage per SLO. Measure human ACKs via provider APIs or incident state, never extrapolating from Prometheus `ALERTS`.

### 17.9. Scenario H — Entire Stack Crashes Without External Alerting

**Observation:** Both Prometheus and Alertmanager die together with zero outbound alarms because the checker also lived in the same cluster/zone.

This is a **failure-domain design flaw**. Do not patch it by adding `absent` inside the dead Prometheus; relocate the checker and backup notification channel into an isolated environment holding external on-call schedules.

## 18. Rollout Runbook and Recurring Drill Schedule

### 18.1. Twelve Steps Before Enabling Production Dead-Man's-Switches

1. **Identify risks:** Which outages must still page when the primary alerting stack dies?
2. **Define scope:** Expect heartbeats per cluster, region, shard, replica, or logical service?
3. **Ensure independence:** Place external checker and backup provider outside critical shared failures.
4. **Pick signals:** Always-firing Watchdog + synthetic scrape canary + source coverage checks.
5. **Tune cadence:** Match rule interval, AM repeat interval, absence threshold, and jitter against RTO.
6. **Design routing:** Isolate Watchdog to external receivers, tests to sandbox receivers, and apps to team receivers.
7. **Harden receiver:** AuthN/mTLS, server identity binding, replay/size/rate caps, durable state.
8. **Static checks:** `promtool` rules, `amtool` config, Operator selectors, and route payload validation.
9. **Sandbox canary:** Zero real pagers; trace scrape -> rule -> AM -> receiver and confirm resolved.
10. **Negative tests:** Stop Prometheus, Alertmanager, and receiver; silence routes; kill HA peers/network.
11. **Controlled prod canary:** Low cadence, opt-in responders, peer approval, and rollback plan.
12. **Sign-off:** Logged timestamps/SLIs/ACK evidence, clear owners, runbooks, and secret rotation schedule.

### 18.2. Recurring Drill Cadence

Illustrative schedule (adapt to organization):

| Suggested Cadence | Check | Recorded Evidence |
| --- | --- | --- |
| Continuous | External checker tracks Watchdog age | Last-seen and missingness state |
| Daily | Test-only synthetic receipt canary on authorized route | Start -> firing -> receipt latency |
| Weekly | Audit alert routes, silences, and receivers | Routing diffs and silence review |
| Monthly | Scheduled human-ACK drill with on-call | Provider acceptance and ACK latency |
| After major edits | Test routing, labels, secrets, HA failover | Regression log |
| Quarterly | Staging chaos drill: kill one replica or whole primary stack | Backup channel delivery proven |

Balance cadence against noise budget, cost, and fatigue. Accidental always-firing tests in production erode responder trust; protect every change with clear rollbacks.

### 18.3. Tracking Drill Start and Completion

Sample record:

~~~yaml
drill_id: alertpath-2026-001
monitor_id: production-region-a
scenario: synthetic-exporter-failure
expected_stage: webhook-receipt
deadline_seconds: 180
started_at_utc: "2026-12-01T10:00:00Z"
test_receiver_only: true
owner: platform-oncall
status: planned
~~~

**Illustrative template**, not a live drill log. With `test_receiver_only: true`, `webhook-receipt` is the right endpoint. Upgrading to `human-ack` demands an authorized human drill with permission to page live responders. Mismatching endpoints corrupts SLO accuracy even when pipelines work cleanly.

### 18.4. Procedure When the Dead-Man Alarm Trips

On-call or automated backup workflows should:

1. Verify the alarm comes from the trusted external checker with exact `monitor_id`.
2. Check active approved maintenance windows—**never dismiss automatically** merely because a ticket exists.
3. Probe Prometheus and Alertmanager endpoints from **outside the failure domain**.
4. Inspect provider/receiver health, DNS/TLS/network, secrets, and Watchdog routing.
5. Check HA replica/shard states and expected coverage.
6. If the primary stack is down, coordinate incident response over the backup channel.
7. Restore from GitOps/backups per runbook without hacking live TSDB files.
8. Confirm fresh Watchdog firing receipts and passing synthetic canary delivery.
9. Verify application alert rules and routes operate normally—do not stop at fixing Watchdog alone.
10. Write a postmortem covering root cause, detection latency, false negatives, recipients, and preventions.

### 18.5. Safe Rollback If a Test Spams Real Pagers

If a synthetic alert leaks into production paging:

- Halt the **sandbox synthetic trigger**, never shutting down production Prometheus.
- Notify incident commander / owners with exact timestamps and alert labels.
- Restore routing via GitOps/approved rollback instead of leaving broad indefinite silences behind.
- Confirm the Watchdog external route stayed intact.
- Confirm real application alerts still route properly.
- Add regression tests blocking the bad route matcher change.

Never hand-edit production Alertmanager routes outside change control, where removing a rule risks muting critical production alerts.

### 18.6. Criteria to Close "Alerting Chain Verified" Tickets

Close only after confirming:

- Rules, metrics, and receiver identities are explicitly defined.
- Watchdogs reach the external checker within healthy age thresholds.
- Synthetic canary flows scrape -> rule -> AM -> webhook with logged drill ID and latency.
- Negative drill stopping primary triggers `MISSING` on the checker and delivers via the backup provider.
- Zero unauthorized test noise leaks onto live production pagers.
- Zero HA double-paging or blind-spot false greens when one shard fails.
- Expected drill records live independently with synchronized timestamps and audit trails.
- Owners, thresholds, runbooks, rollback procedures, and recurring drills are scheduled.

Green dashboards, Ready Pods, or FIRING `/alerts` without receiver evidence **fail** end-to-end acceptance.

## 19. End-to-End Alerting Chain Acceptance Checklist

### 19.1. Trust Boundaries and Independence

- [ ] Primary failure domains listed: node, cluster, region, network, DNS, IAM, secrets, and providers.
- [ ] External checker deployed outside protected primary failure domains.
- [ ] Backup notification channel isolated from primary Alertmanager.
- [ ] Backup receiver and on-call ownership explicitly assigned.
- [ ] External checker monitored for its own availability rather than assumed always-on.
- [ ] Heartbeat senders authenticated so arbitrary clients cannot spoof healthy production Watchdogs.
- [ ] Replay protection, identity mapping, and monitor inventory verified.
- [ ] Durable last-seen state and audit trails implemented instead of volatile Pod logs.
- [ ] Secrets/TLS rotation tested to ensure Watchdogs never drop fleet-wide at once.
- [ ] Residual common-mode risks documented instead of claiming "total independence".

### 19.2. Scrape / Prometheus / Rules

- [ ] Test-only synthetic exporter conforms to schema without impacting live apps.
- [ ] Prometheus scrapes the canary target (`up=1`) with matching label filters.
- [ ] Dedicated alerts cover exporter DOWN and total series disappearance where needed.
- [ ] Watchdog rule loads across intended Prometheus instances, shards, and regions.
- [ ] Watchdog remains always-FIRING whenever rule managers operate.
- [ ] `PrometheusRule` selectors/namespace selectors, Operator reconciliation, and rule health verified.
- [ ] Rule evaluation intervals, `for`, and `keep_firing_for` accounted for in detection latency budgets.
- [ ] Expected target and rule inventories maintained outside current series.
- [ ] Rule evaluation failures and notifier errors/queues/drops alerted per runtime metrics.
- [ ] External monitor detects **Prometheus itself** going silent.

### 19.3. Alertmanager / Receivers

- [ ] Prometheus discovers and reaches Alertmanager endpoints cleanly.
- [ ] AM displays Watchdog and CANARY firing alerts with expected labels/identities.
- [ ] Watchdog routes strictly to the isolated external dead-man receiver.
- [ ] Synthetic test alerts **never** leak to production pagers without approval.
- [ ] `group_wait`, `group_interval`, `repeat_interval`, and external absence limits align empirically.
- [ ] Silences, inhibitions, and mute windows do not disable Watchdog outside policy.
- [ ] Webhook receiver enforces TLS/AuthN, size/rate caps, and durable persistence.
- [ ] Webhook errors/retries, expired credentials, and network timeouts tested.
- [ ] Alertmanager/Prometheus HA avoids unintended duplicate alerts.
- [ ] Receiver receipts include timestamps and monitor/drill IDs for correlation.
- [ ] HTTP 2xx, provider delivery, and human ACK are tracked distinctly.

### 19.4. SLIs and Live Testing

- [ ] **Expected drills** stored in an independent audited source, never derived from delivered alerts.
- [ ] Target success stages and deadlines defined per severity.
- [ ] Stage latency breakdown recorded across trigger/scrape/firing/AM/receiver/provider/ACK.
- [ ] Success rates use true denominators without silently omitting failures.
- [ ] `HEALTHY`, `MISSING`, `UNKNOWN`, and `MAINTENANCE` states clearly separated.
- [ ] Positive sandbox tests verify canary firing and resolution.
- [ ] Negative tests verify stopping Prometheus, Alertmanager, and receiver in authorized labs.
- [ ] HA single-replica outage vs full-service outage both tested.
- [ ] Stale/replayed/spoofed heartbeats and version label drifts tested.
- [ ] End-to-end check proves external checker alerts on-call over the backup provider.
- [ ] Sandbox webhook receipt is never mislabeled as "human acknowledged".
- [ ] Per-shard/region coverage verified with No Data never painted healthy.

### 19.5. Operations and Change Control

- [ ] Rules, routes, and test configs managed via GitOps / change control.
- [ ] CI checks rule syntax, Alertmanager config, plus semantic/routing behavior.
- [ ] Admin/Lifecycle APIs stay disabled rather than opened merely for canary triggers.
- [ ] Labels, annotations, and webhook logs contain zero PII or secrets.
- [ ] Maintenance windows require owners, finite TTLs, audits, and auto-expiry checks.
- [ ] On-call runbooks cover primary stack recovery without depending on the primary stack.
- [ ] Canary regression suites pass after every Prometheus, Alertmanager, or Operator upgrade.
- [ ] Drill frequency respects noise budgets without triggering pager fatigue.
- [ ] Rollback procedures tested, including post-rollback alert delivery.
- [ ] Recurring schedule set to audit provider, quota, secret, and domain dependencies.

## 20. Self-Check Questions and Exercises

### 20.1. Sixty Questions Checking Pipeline Understanding

1. Why does `up{job="prometheus"}==1` not prove responders receive alerts?
2. List the stages in order from application metric to human ACK.
3. Does Prometheus rule FIRING prove Alertmanager received the alert?
4. Does Alertmanager holding an alert prove webhook/email delivery succeeded?
5. Does HTTP 200 from a webhook prove human ACK?
6. How does an "independent path" differ from "running another checker Pod in the same namespace"?
7. Does a checker inside the same Kubernetes cluster survive whole-cluster outages?
8. What fails if the checker routes alarms back through primary Alertmanager?
9. Why does an external checker need a second notification provider to survive provider outages?
10. Distinguish a health probe, synthetic canary, and dead-man's-switch.
11. Does `Watchdog` with `expr: vector(1)` test exporter scraping?
12. Why must Watchdog route to an external receipt service?
13. How does `for: 0m` differ from `for: 2m` in alert states?
14. Can `keep_firing_for` affect resolved latency measurements?
15. With `scrape_interval=15s`, `eval_interval=30s`, and `for=2m`, will responders get paged at exactly 2 minutes?
16. Which stages add latency after a rule hits FIRING?
17. What do `group_wait` and `repeat_interval` control?
18. Why does a 30s rule evaluation interval not produce webhooks every 30s?
19. If AM repeats Watchdog every 5m while the checker times out at 45s, what breaks?
20. With a 15m threshold and 5m repeat heartbeat, are outages guaranteed to be caught in 5m?
21. Does `severity=none` automatically keep Watchdog out of production pagers?
22. What should silencing Watchdog trigger on the external checker?
23. Does `ALERTS{alertname="Watchdog",alertstate="firing"}` self-alert when Prometheus crashes?
24. Does `absent_over_time(up{job="app"}[10m])` keep running once the rule engine dies?
25. Does `up==0` detect targets that disappeared from discovery?
26. Which extra hops does flipping a synthetic metric from 1 to 0 test compared to Watchdog?
27. If the synthetic exporter stops emitting metrics altogether, does `metric==0` emit an alert?
28. What does `POST /api/v2/alerts` verify, and what does it skip?
29. In the lab, what initial value does `canary_dependency_ready` emit?
30. In the lab, what state does toggling `broken` return, and which PromQL selector matches?
31. In the lab, how long is the canary's `for` duration?
32. In the lab, which endpoint receives Alertmanager webhooks?
33. In the lab, what illustrative `repeat_interval` drives Watchdog?
34. When stopping `signal`, what happens to `up{job="canary-signal"}`?
35. When stopping `prometheus`, what happens to Watchdog evaluation?
36. When stopping `alertmanager`, can Watchdog still appear FIRING inside Prometheus?
37. When stopping `receiver`, what state does `check_receipt.py` return?
38. Why isn't the demo `check_receipt.py` script truly fault-domain independent?
39. When restarting the lab receiver wipes RAM history, can you conclude Watchdog never fired?
40. Should a `resolved` event update `last_valid_watchdog_at`?
41. Why assign distinct `monitor_id`s per cluster, region, and shard?
42. If the checker receives Watchdogs from surviving replica A, does that prove replica B is up?
43. How does Alertmanager HA dedup differ from TSDB metric dedup?
44. Does `sum without(replica)` deduplicate metric values from two replicas?
45. How many successful logical drills should retried duplicate Watchdogs count as?
46. Can one HTTP webhook contain multiple alert instances?
47. Out of 720 drills with 711 passing within 2 minutes, what is the success rate?
48. For a 99% target over 720 drills, what is the maximum integer failure budget?
49. If your denominator counts only the 711 delivered notifications, what error occurs?
50. What problems do Prometheus notifier self-metrics surface?
51. Why aren't zero Prometheus notifier errors proof of final provider delivery?
52. Do Alertmanager silences require owners, expiration times, and audit logs?
53. If a chart upgrade changes `monitor_cluster=prod` to `production` while routes match `prod`, what happens?
54. Why do heartbeat webhook receivers need authentication and replay protection?
55. Should alert labels embed tokens or responder emails for tracing?
56. Should a Watchdog checker reporting `UNKNOWN` due to a downed receipt endpoint be treated as `HEALTHY`?
57. Should maintenance modes ever lack expiration limits?
58. On Prometheus Operator, which two selectors control whether a `PrometheusRule` loads?
59. Describe a solid negative drill for losing the **entire** primary alerting stack.
60. State minimum sign-off requirements before closing an "end-to-end alerting verified" ticket.

### 20.2. Short Answers and Explanations

- **1–5.** (1) `up` shows only scrape target reachability. (2) Exporter -> scrape -> TSDB -> rule -> notifier -> AM -> route -> receiver -> provider -> human/ACK. (3) No. (4) No. (5) No.
- **6–10.** (6) Independence isolates common-mode failures, not just process names. (7) No, cluster outages kill both. (8) Backup alarms die alongside primary AM. (9) So provider A outages don't block backup alerts. (10) Component liveness vs synthetic E2E traversal vs absence detection.
- **11–15.** (11) No; `vector(1)` ignores scraped targets. (12) To catch silence when the primary path dies. (13) `0m` fires immediately upon match; `2m` requires sustained duration. (14) Yes, it extends firing after recovery. (15) No; scrape/eval/group/transport latencies add overhead.
- **16–20.** (16) Notifier, AM grouping/queues, receiver, provider, human ACK. (17) Initial group delay and recurring notification cadence. (18) AM sends based on grouping/repeat policies, not per eval. (19) Checker timeout is shorter than expected delivery cadence. (20) No—detection can take up to 15m plus backup notification latency.
- **21–25.** (21) No; explicit routing rules are mandatory. (22) `MISSING` past deadline. (23) No; crashed engines stop evaluating. (24) No. (25) No when targets drop out of `up` entirely.
- **26–30.** (26) Exporter, scraping, TSDB, and PromQL evaluation. (27) No, empty vectors stay silent without no-data checks. (28) Tests AM -> route -> receiver, skipping scrape/rules/notifier. (29) 1. (30) `healthy=false`, gauge 0, and `==0` yields an element.
- **31–35.** (31) 15s in lab YAML plus scheduling overhead. (32) `http://receiver:8082/webhook`. (33) `repeat_interval: 1m`. (34) `up=0` after scraping. (35) Rule evaluations and new Watchdogs stop from that process.
- **36–40.** (36) Yes, though notifier deliveries fail. (37) `UNKNOWN` / exit 3 due to unreadable `/events`. (38) Shares Docker host, power, and network. (39) No; volatile history vanished on restart. (40) No; count only valid Watchdog `FIRING` events.
- **41–45.** (41) To track expected monitors/coverage and prevent one source masking another. (42) No, only logical service continuity survives. (43) Alert notification dedup differs from TSDB metric/query dedup. (44) No. (45) One logical drill; retries never inflate counts.
- **46–50.** (46) Yes, grouped webhooks bundle alerts. (47) \(711/720=98.75\%\). (48) 7. (49) Omits failed/missing expected drills, biasing success upward. (50) Discovered AMs, dropped/errors, queue growth.
- **51–55.** (51) Downstream provider/human stages can still fail past notifiers. (52) Yes. (53) Route misses, checker flags `MISSING`, and default receivers risk Watchdog spam. (54) Prevent forged/stale heartbeats from hiding outages. (55) No; annotations/logs replicate to downstream systems.
- **56–60.** (56) No; escalate via backup/unknown alerts. (57) No; enforce TTL, owner, and audit trails. (58) `ruleSelector` and `ruleNamespaceSelector`. (59) Stop primary stack in a sandbox and confirm the independent checker alerts via provider B. (60) Staged receipt/ACK logs, negative drills, monitor IDs, measured latency/SLIs, zero pager leaks, audit/rollback/ownership.

### 20.3. Exercise 1 — Designing Watchdogs Across Three Regions

An org operates `region=ap-southeast`, `region=eu-central`, and `region=us-east`, each running Prometheus HA pairs and Alertmanager HA, with one external checker hosted outside all three regions. Design:

1. The `monitor_id` contract and expected heartbeat inventory source.
2. Logical-region vs per-replica Watchdog selection.
3. Grouping/dedup settings so a single replica failure never triggers a region-wide outage alarm.
4. Detection of a full-region failure and backup notification routing.
5. Tests covering region loss, route mismatch, spoofed heartbeats, label drift, and clock skew.

**Pass criteria:** Losing any single region triggers detection even while peers keep sending Watchdogs; losing one replica inside healthy HA stays absorbed without false full-region alarms.

### 20.4. Exercise 2 — Calculating an End-to-End Deadline

A team sets scrape interval = 15s, evaluation interval = 30s, `for=90s`, Alertmanager `group_wait=30s`, and provider p95 = 20s. Build an **approximate time budget**, note where empirical measurement is required, and separate pre-scrape triggers from human-ACK time. If the business target requires human ACK within 3 minutes, what must change across alerting design, routing, and on-call workflows?

**Pass criteria:** Never guarantee a hard upper bound solely by adding theory constants; spot how `90s` `for` plus waits consumes most of 180s and how human ACK sits outside provider-accepted metrics.

### 20.5. Exercise 3 — Investigating a False Healthy

The external checker stays `HEALTHY` even while the entire production Kubernetes cluster is dead. Investigate:

- Did another cluster share the same `monitor_id`?
- Did someone send spoofed or replayed heartbeats?
- Did the receiver update `last_seen` on a `resolved` event?
- Any clock skew, TTL, or cache staleness?
- Does the checker maintain expected monitors per shard/region?
- Were independent processes and real backup routes ever tested?

**Pass criteria:** Authenticated source/timestamp proof, accurate per-monitor state, and a live drill killing primary that triggers the external checker's backup alarm.

## 21. Official Documentation and Summary

### 21.1. References

Verify against **your deployed versions of Prometheus, Alertmanager, Prometheus Operator, and Helm charts**; self-metric names and config fields vary across releases:

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `alert`, `expr`, `for`, `keep_firing_for`, labels, annotations, and alert lifecycle.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule groups, evaluation intervals/order, rule checks.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `alerting.alertmanagers`, scrape configs, external labels, durations, TLS/auth, relabeling.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, lookback/staleness, vector semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `absent_over_time`, `rate`, and no-data handling.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — comparisons, vector matching, `bool`, and aggregations.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/rules`, `/api/v1/alerts`, and query APIs.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `promtool check rules` and config/rule tests.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — API trust boundaries, query/data exposure, admin/lifecycle, webhooks.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, deduplication, routing, silences, inhibitions, and HA.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/) — `route`, `receivers`, `webhook_configs`, `group_wait`, `group_interval`, `repeat_interval`, `send_resolved`.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — `PrometheusRule`, `Prometheus.spec.ruleSelector`, and `ruleNamespaceSelector`.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — rejected CRs, Operator reconciliation, unloaded rules.
- [Prometheus Community — kube-prometheus-stack Helm chart](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) — default rules, values, labels, and receivers by chart version.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress trust boundaries and CNI enforcement.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — permissions over CRDs, Secrets, and Pod subresources.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — SLO-based alerting and detection latency vs false-alert tradeoffs.
- [Google SRE Workbook — Monitoring](https://sre.google/workbook/monitoring/) — reliable monitoring design and measuring observation paths.

### 21.2. One-Page Cheat Sheet for On-Call

| Question | Required Verification |
| --- | --- |
| Is Prometheus server alive? | External health/scrape probe, not self-query alone |
| Is the canary metric scraping? | `up`, source metric, and freshness |
| Are rules loaded and evaluating? | `/api/v1/rules`, group health |
| Did the condition fire? | `/api/v1/alerts` or `ALERTS{alertstate="firing"}` |
| Does AM see the alert? | Alertmanager `/api/v2/alerts` |
| Right route/receiver? | Alert labels + route config + silences/inhibitions |
| Did the webhook actually receive it? | Receiver receipt ID and timestamp |
| Was on-call paged? | Provider delivery and ACK evidence |
| If primary dies, who alerts? | External Watchdog absence checker + backup channel |
| Is a missing shard caught? | Per-shard/region inventory and coverage |
| Do retries distort KPIs? | Deduplicate by logical drill/alert identity |
| Any test noise hitting live pagers? | Test-only receivers, sandbox canaries, approvals |

### 21.3. Conclusions Never to Jump To

- "`up=1` so Alertmanager must be healthy" — **False**: target scraping and alert dispatch are separate paths.
- "Watchdog is FIRING so on-call gets alerts" — **False**: silences, misroutes, or receiver failures still break delivery.
- "Webhook returned 200 so humans ACKed" — **False**: provider queues, devices, and human ACK come afterward.
- "We added an `absent` rule so Prometheus self-alerts when DOWN" — **False**: dead engines evaluate zero rules.
- "An external checker Pod in the same cluster is independent" — **False** when cluster outages kill both.
- "`group_wait=0s` sends webhooks every evaluation" — **False**: repeat/grouping and retry settings govern cadence.
- "One global Watchdog covers every shard" — **False** if single regions/shards go blind underneath.
- "Alertmanager HA dedup also dedups TSDB metrics" — **False**: two unrelated mechanisms.
- "Testing Alertmanager API injection verifies the whole pipeline" — **False**: it skips scrape, rules, and notifiers.
- "Zero notifications means zero incidents" — **False** when the alerting pipeline itself fell silent.

**Conclusion:** A Prometheus alerting pipeline is trustworthy only once **verified end-to-end with real signals traversing the true path**: exporter/synthetic signal -> scrape -> PromQL rule -> `PENDING`/`FIRING` -> Prometheus notifier -> Alertmanager grouping/routing -> receiver -> provider -> human/ACK per contract. An **always-FIRING Watchdog** exercises heartbeat generation from rule managers through Alertmanager, yet requires an **external dead-man's-switch** hosted **outside shared fault domains** with an **isolated backup notification path** to escalate when primary falls silent. Complement it with a scrape-based synthetic canary covering exporter ingestion, and rely on health/self-metrics to isolate breakages. Time every hop with drill IDs, align thresholds with measured `repeat_interval` and jitter, compute SLIs across **all expected drills** rather than survivors only, lock down heartbeats against spoofing, and drill every link in a sandbox. **Silence never equals stability; only an independently audited alerting chain removes that blind spot.**

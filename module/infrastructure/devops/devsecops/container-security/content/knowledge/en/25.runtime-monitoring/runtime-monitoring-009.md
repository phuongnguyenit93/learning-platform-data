# Alert Tuning, Noise Control, and Protecting Log Data

> **Chapter:** Runtime Monitoring  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security spans images, vulnerability scanning, SBOMs, registries, secrets, Linux privileges, Pod/Kubernetes policies, and runtime behavior. However, a monitoring system can fail in two opposite ways: **too many unactionable alerts**, or **overly aggressive filtering that causes real attack indicators to vanish**. Alert tuning must simultaneously preserve incident detection capability, reduce on-call burden, and protect sensitive data inside log records.

## Learning Objectives

After this lesson, learners can:

1. Explain **signal**, **noise**, false positive, false negative, detection coverage, precision, recall, alert fatigue, and their impact on time to detect and respond.
2. Distinguish events, log records, detection findings, alerts, and incidents, and know when to trigger immediate paging, create a ticket, or retain only evidence.
3. Design alerting pipelines for application, container/CRI, kubelet/runtime, Linux host/LSM, Kubernetes Events, and API audit with appropriate **fields and trusted sources**.
4. Tune thresholds, windows, group keys, deduplication, correlation, allowlists/exceptions, severity, and routing without creating blind spots that hide dangerous behavior.
5. Write detection scenarios for privileged Pods, hostPath, Secret API access, RBAC/PSA changes, `pods/exec`, anomalous runtime processes/egress, crash loops, and collector health.
6. Understand how **data minimization**, redaction/tokenization, RBAC, encryption, retention, access auditing, and separation of duties protect log/alert metadata.
7. Practice unit tests with synthetic JSONL data; simulate duplicates/noise/denied API access; directly inspect container logs and admission denials on a `kind` sandbox if tools are available.
8. Use measurement results and checklists to roll out detections in phases, verify false positives/coverage gaps, and improve runbooks and incident operations.

**Safety Scope:** This lesson includes offline labs requiring no cluster, alongside Docker/`kind` labs in an isolated environment. Do not attempt to access real Kubernetes Secrets, do not run privileged containers, do not mount host sockets/hostPath, do not put credentials/PII into logs, and do not modify audit policies or security tools in production. "Suspicious" records in the labs are **synthetically generated** to test filters, never misrepresenting an actual attack.

## 1. The Right Goal Is Not "Zero Alerts"

A useful alerting pipeline must answer three questions:

- **What risk occurred?** Which signals reflect anomalous behavior in the threat model?
- **What is the certainty and impact?** Does this event merit waking on-call, opening a ticket, or merely enriching a timeline?
- **Who did what and when?** Does the alert include an owner, evidence, runbook, escalation path, and clear resolution criteria?

For example, an authorized scanner sending 10,000 HTTP 404s/minute may turn a dashboard red without necessarily being a security incident. Conversely, just **one** unauthorized `patch clusterrolebindings` operation granting administrative rights may require immediate investigation.

### 1.1. Distinguishing Processing Units

| Concept | Practical Definition | Example |
| --- | --- | --- |
| **Raw event** | An individual behavior/observation from a source | API audit `get secrets` → 403 |
| **Log record** | A line/record ingested from app/CRI/node/audit | JSON `event=login_failed` |
| **Finding** | An event or group of events matching detection conditions | 6x 403s from the same KSA within 5 minutes |
| **Alert** | A finding routed into a handling/notification system | "Suspicious secret API enumeration" |
| **Incident** | An issue triaged as requiring response | Abused credential, Pod isolation/token rotation |
| **Noise** | Events/alerts lacking new information or needing no action per goals | Every retry of the same upstream error paging individually |
| **Coverage gap** | A source/condition the system is not observing or monitoring | API audit disabled, log agent lost heartbeat |

Not every ERROR log is an alert; not every alert is an incident; and **no alerts does not mean safe** if collection/detection is broken.

### 1.2. Alert Tuning Is a Controlled Learning Loop

~~~mermaid
flowchart LR
    T["Threat model + risk scenarios"] --> D["Detection logic + evidence contract"]
    D --> P["Pipeline + routing"]
    P --> A["Alert / queue / incident"]
    A --> R["Analyst disposition + feedback"]
    R --> M["Metrics: precision, misses, delay"]
    M --> C["Tune threshold, dedup, enrich, coverage"]
    C --> V["Regression tests + peer review"]
    V --> D
~~~

Every modification to thresholds, exemptions, grouping, or parsers can change **false-positive rates** and **miss risks**. Therefore, version control, positive/negative test suites, owner approval, and rollback paths are required.

## 2. Classifying Runtime Sources and Evidence Limits

### 2.1. Six Irreplaceable Sources

| Source | Events Suitable for Alerting | What the Source **Does Not** Guarantee |
| --- | --- | --- |
| Application logs/traces | Auth failures, business transactions, HTTP 5xx, unexpected commands | Does not reliably capture kernel operations or API actors |
| Container stdout/stderr, CRI logs | App stack traces, container-specific logs, repeated startup failures | Not a substitute for runtime daemon logs or API audit |
| Kubelet/containerd/CRI-O | FailedCreatePodSandBox, image pull, restarts, CRI/runtime errors | Does not understand business-layer user identities |
| Host/kernel/LSM/eBPF/auditd | OOM, denied syscalls/file access, unexpected processes, network/socket behaviors | Visibility loss inside guest/microVM sandboxes can occur |
| Kubernetes Events/Pod status | BackOff, FailedScheduling, Pulling, Eviction, conditions/restarts | Events have TTL/aggregation, not a durable audit trail |
| Kubernetes API audit | Principal, verb, resource, stage, response code, permission/namespace policy changes | Does not store full `kubectl exec` sessions or container output |

**Choosing a source by question:** To know *who granted cluster-admin*, prioritize API audit and GitOps/IAM. To know *which process tried to open a host socket*, prioritize runtime/host sensors and PodSpec; audit only helps trace who created the Pod if recorded. To know *whether the app returned API 503*, prioritize app metrics/logs/traces.

### 2.2. Do Not Infer from Absence

- Seeing no `kubectl logs` can be due to an unstarted Pod, log rotation, unavailable node, or RBAC—not that the app emitted no logs.
- Seeing no Kubernetes Events can be due to TTL, aggregation, missing permissions, or disabled exporters.
- Seeing no `secrets` audit records may be because the API audit policy does not capture that request type, backend failure, or queries missing stage/time window.
- A healthy host sensor does not mean it observes guest processes inside a microVM sandbox.
- Zero findings after adding a broad allowlist can indicate **lost detection coverage**, not reduced risk.

### 2.3. Minimum Schema for a Normalized Event

~~~json
{
  "event_time": "2026-12-14T04:10:00Z",
  "ingest_time": "2026-12-14T04:10:02Z",
  "source_type": "kubernetes_api_audit",
  "cluster_id": "training-cluster",
  "namespace": "security-sandbox",
  "pod_uid": null,
  "principal": "system:serviceaccount:security-sandbox:reader",
  "action": "list",
  "resource": "secrets",
  "result": "denied",
  "status_code": 403,
  "audit_id": "demo-audit-004",
  "detection_key": "k8s-secret-enumeration",
  "rule_version": "1.2.0",
  "provenance": "synthetic-training"
}
~~~

This is **synthetic** data, not the native Kubernetes audit schema. A pipeline must safely retain raw records (when permitted) and map normalized schemas with a **provenance field** per source. Never trust `cluster_id` or `principal` values self-printed by an app on par with API-server-authenticated metadata.

### 2.4. Reliable vs. Noisy Identifier Keys

| Need | Preferred Key | Should Not Use Alone |
| --- | --- | --- |
| Identify Pod lifecycle | Cluster ID + namespace + Pod UID | Pod name, Pod IP |
| Identify container restart | Pod UID + container ID/name + restart attempt | Container name alone |
| Identify API operation | API audit `auditID` + stage/verb/objectRef | Pod name or userAgent |
| Group request retries | **Provenance-verified** request/trace ID + error code | Full URL containing query tokens |
| Group detector by actor | Authenticated principal + cluster + namespace + action | NATed/proxied `sourceIPs` |
| Prevent replay/duplicates | Event UUID/producer sequence + collector offset if available | Timestamp as unique ID |

Audit `user.username` could be a compromised ServiceAccount token, not definitively proving the human operator. `sourceIPs` can be a proxy; `userAgent` can be spoofed. App `request_id`/`trace_id` can also be attacker-controlled input; use it for correlation, not authentication proof.

## 3. Detection Engineering: From Hypothesis to Actionable Alert

### 3.1. Workflow for Writing a Detection

1. **Describe adversary and behavior:** who can do what with which permissions? E.g., a compromised SA trying to list multiple Secrets.
2. **Select primary source:** API audit `verb`, `objectRef.resource`, `responseStatus.code`, `user.username`; evaluate whether audit policy captures them.
3. **Define base signal:** a denied request is evidence, though insufficient alone to conclude maliciousness.
4. **Define grouping conditions:** same cluster/namespace/principal within a meaningful timeframe; avoid grouping on random request IDs.
5. **Define severity and routing:** on a valid group, when should it alert SRE, Security, or only open a ticket?
6. **Specify explicit exclusions:** owner, expiration, test/migration states; do not add unreviewed wildcard exemptions.
7. **Author evidence/next actions:** alert must include source link/query, UTC time, principal/Pod UID if available, detector version, and runbook.
8. **Run positive/negative tests:** synthetic events covering true cases, benign cases, duplicates, delays, failing data sources, and zero-credential-leak tests.
9. **Roll out in phases:** shadow/observe → review analyst feedback → route/ticket → page upon meeting quality gates.
10. **Measure and tune regularly:** alert volume, verified FP/TP, missed incidents, data completeness, latency, and owner acknowledgement.

### 3.2. Contract of an Alert

| Field | Purpose |
| --- | --- |
| Rule ID + semantic version | Identify which detector fired, support rollback |
| Specific title and behavior | Avoid generic titles like "Security issue" |
| Entity/identity | Cluster, namespace, workload, actor/SA, node, and Pod UID if available |
| First/last seen UTC | Enable investigating the exact window |
| Event count/unique count | Distinguish 1 event replayed 100 times from 100 independent actions |
| Evidence link/query | Allow on-call to view sources with appropriate retention |
| Confidence/severity | Reflect certainty and business impact, not just event count |
| Routing/owner | Reach the right on-call/team without paging the whole company |
| Runbook | 3–5 initial triage steps; what evidence triggers escalation |
| Privacy classification | Who may view the alert and which fields are redacted |
| Suppression reason/expiry | Transparency into why a rule does not page under specific conditions |

### 3.3. Do Not Let Detectors Replace Authorization

Admission policies (e.g., PSA Restricted) should **block upfront** before a privileged Pod is created. Detection/alerting helps reveal attempts, exception misuse, or drift; it is **not** the final authorizer gate. Similarly, alerting on Secret access does not replace RBAC, ServiceAccount audience/TTL, workload IAM, NetworkPolicy, and log redaction.

## 4. Precisely Defining "Noise," False Positives, and Coverage

### 4.1. Four Quadrants Requiring Ground Truth

| Reality / Detection | Detector Fires Alert | Detector Does Not Fire Alert |
| --- | --- | --- |
| Target behavior / real risk | True Positive (**TP**) | False Negative (**FN**) |
| Legitimate / out-of-scope behavior | False Positive (**FP**) | True Negative (**TN**) |

Classifying TP/FP/FN/TN requires analyst disposition or labeled ground-truth tests. **Untriaged** does not equal FP; **no alert** does not equal TN. For undetected incidents, FN is often hard to measure exhaustively.

### 4.2. Precision, Recall, and Useful Alert Rate

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Example **synthetic data**: out of 60 analyst-confirmed alerts, 15 are TP and 45 are FP. Precision is `15/60 = 25%`. If during the same period 20 total target incidents were identified by independent sources, 15 of which were caught by the rule, then **estimated recall** is `15/20 = 75%`. Without a way to confirm the 5 missed incidents, you **must not** report 75% recall as an exact measurement.

A detector change reducing alerts from 60 to 10 is **not sufficient** proof of improvement. It might have removed 45 FPs while also suppressing 12 TPs. Comparing quality requires the same ground-truth set or labeled test corpus and tracking missed incidents post-rollout.

### 4.3. Operational Metrics to Track

| Metric | Meaning | Careful Interpretation |
| --- | --- | --- |
| Alerts/day/rule/owner | Volume received by on-call | Must separate unique findings from duplicates |
| Alert-to-incident conversion | Rate of alerts becoming verified incidents | Low does not always mean FP if the rule is an early warning |
| Precision (labeled) | Rate of confirmed accurate alerts | Record sample size and sampling bias |
| Missed detections | Incidents discovered only via hunting/IR | FNs require independent ground truth |
| MTTD/MTTA/MTTR | Detect/ack/resolve delays | Must define milestones and use valid cases only |
| Ingestion delay p95/p99 | How late logs reach the SIEM | Source vs. collector clock skew can distort readings |
| Dropped/parse-error counts | Pipeline blind spots | Absence of records does not prove absence of behavior |
| Suppression hit count | How many events/alerts were suppressed | Monitor to catch rules losing visibility |
| Unowned alerts | No triage owner | Governance gap, not just a tuning issue |

### 4.4. Base Rate and Reliability

In a system with millions of benign events, a generically "99% accurate" detector can still generate a flood of false alerts. Never promote accuracy numbers without defining ground truth, windows, and datasets. When tuning, prioritize **contextual signals, actor rarity, consequence**, and **actionable runbooks**, rather than simply raising thresholds until the dashboard goes quiet.

## 5. Alert Tuning Knobs and Their Side Effects

### 5.1. Thresholds

For example, "`>= 5` `403 get/list secrets` within 5 minutes for the same actor+namespace" reduces noise from a single misconfigured RBAC check. However, an attacker only needs **one successful GET** to read a sensitive Secret. Therefore, not every event type belongs behind a frequency threshold:

- **High-impact single event:** unexpected cluster-admin grant, PSA downgrade, or successful Secret access to a critical asset → can alert immediately after enrichment.
- **Repetitive behavior:** repeated denied API calls, failed login bursts, probing/CrashLoops → thresholds/windows make sense.
- **Baseline-dependent:** HTTP 5xx, syscall frequency, and egress traffic → compare against SLO/workload profile rather than using one threshold across all services.

### 5.2. Time Windows and Late Arrivals

- **Sliding window:** continuous event grouping over a rolling frame; responds quickly but risks firing multiple overlapping alerts.
- **Tumbling window:** non-overlapping fixed intervals; easy to aggregate, though events near boundaries can be split.
- **Session window:** groups events separated by inactivity gaps; useful for activity bursts, requires state management.
- **Event time vs. ingest time:** collector lag and node clock skew delay events; watermarks/late-data handling depend on the engine.

Security detectors must not go silent simply because logs arrive late. Monitor ingestion lag and define replay/backfill, dedup, and attribution rules.

### 5.3. Grouping Keys and Deduplication

Choose grouping based on the **triage question**:

| Signal | Group By | Avoid Grouping By |
| --- | --- | --- |
| Repeated API Secret denies | Cluster + authenticated principal + namespace + verb/resource | Per-request `AuditID` |
| Repeated container crashes | Cluster + Pod UID + container name + reason | Pod name across multiple Pod lifecycles |
| HTTP 5xx outage | Service/version + route pattern + error_code | Raw URL containing query/cookie |
| Same admission deny loop | Controller UID/owner + policy ID + reason | Randomly generated Pod names |
| Runtime host denial | Node + workload/Pod UID + rule ID + redacted path class | Full sensitive path or raw command line |

Deduplication must never erase original evidence: **retain counts, first/last seen, appropriately permissioned representative samples, and unique actor/target counts**. An incident may fold 5,000 events into one ticket, yet hunters still need to know whether it involved 1 or 500 principals.

### 5.4. Severity and Routing

Severity must account for:

1. **Impact** if true: credential read, cluster permissions, host escape, service outage, tenant data.
2. **Likelihood/quality** of evidence: single noisy anomaly vs. multi-source correlation.
3. **Context**: trust tier, production/staging, sensitive namespace, business criticality.
4. **Time sensitivity**: immediate isolation required, or business-hours review.
5. **Operational action**: is there an actual owner who can act?

Do not default to "severity = WARN/ERROR from app log"; a single `WARN` about an RBAC downgrade can be far more severe than 100 `ERROR` logs from request timeouts.

### 5.5. Dynamic Baselines, Allowlists, and Maintenance Windows

Dynamic baselines adapt to hourly/daily traffic, but attackers can "train" a baseline through prolonged activity. Enforce hard guardrails for high-impact operations, set bounds, and verify anomalies per tenant/actor.

Allowlists/exceptions must specify **principal, resource, namespace, action, timeframe, ticket, and approver**. Never use "all ServiceAccounts in `kube-system`" or "all internal IP activity is good" as wildcard suppressions, because attackers can abuse legitimate accounts/platforms.

## 6. Noise-Reduction Techniques That Preserve Audit Trails

### 6.1. Dedup, Aggregation, Correlation, and Suppression Are Four Distinct Operations

| Technique | Goal | Must Preserve | Risk |
| --- | --- | --- | --- |
| **Dedup** | Merge duplicate copies of the same record/finding | Event ID/offset, count, first/last seen | Treating 100 distinct actions as 1 event |
| **Aggregation** | Summarize multiple events of the same type | Count, unique actors/targets, distribution | Losing rare single-occurrence anomalies |
| **Correlation** | Link related multi-source evidence | IDs/provenance/clock uncertainty | Falsely linking coincidental events |
| **Suppression** | Mute notifications under approved conditions | Reason, scope, owner, TTL, hit count | Hiding genuinely dangerous behavior |
| **Routing** | Send alerts to the right team/queue | Severity, priority, owner, evidence links | Pager storms from alerting every team on everything |
| **Notification rate limit** | Cap page frequency during bursts | Original findings, count, escalation path | Missing severe subsequent findings |

**Good pattern:** When a controller repeatedly creates Pods failing PSA, retain all denied API responses per retention policy, but page the owner team once with the count, affected scope, policy ID, and first/last seen. If an unauthorized `clusterrolebindings` request occurs simultaneously, ensure no "all alerts in namespace" suppression hides it.

### 6.2. An On-Call "Noise Budget" System

There is no single optimal alerts/day number for every team. Estimate:

~~~text
daily_alert_burden_minutes
  = sum(for each alert class:
          alerts_per_day * average_triage_minutes_per_alert)

effective_pages_per_shift
  = unique_page_notifications after dedup/grouping

unresolved_high_risk_alerts
  = high-severity alerts without owner/disposition within target window
~~~

Synthetic example: 120 alerts/day requiring 4 minutes of verification each creates roughly **480 triage minutes/day**. If 100 are duplicates of 10 known failures, grouping by root cause reduces load. Yet if the remaining 10 findings are 10 distinct principals probing Secrets, collapsing them without a unique actor count hides the attack's scope.

### 6.3. Should You Disable a Noisy Rule?

Before disabling a rule:

1. Check if the match logic has a bug/parser error, or if runtime/Kubernetes versions recently changed.
2. Read at least a sample of alerts labeled TP/FP and their disposition reasons.
3. Check whether expected operations (backup, maintenance, image scans, deployments) carry approved **identity/version/window** metadata.
4. Try enriching, routing to tickets, or adjusting group keys/windows before adding an allowlist.
5. Write a regression test for the original attack behavior so the rule does not lose all coverage.
6. If disabling is still necessary, record **owner, rationale, expiration, and alternative detection**, and re-verify once the release finishes.

Never respond with "pager fatigue → disable all runtime detections" or create broad wildcard exemptions for shared service accounts.

### 6.4. Tuning at the Right Layer

- **App logger:** avoid printing heartbeats every second at `ERROR` severity; use structured logs, sample trace/debug, and preserve security-relevant events per policy.
- **CRI/log collector:** handle multiline/partial logs, duplicate retries, ingestion lag, and field normalization; avoid dropping all `stderr`.
- **Rule engine:** thresholds, windows, context, allowlists, dedup, scoring.
- **Alert manager:** grouping, TTL silences, escalation, notification frequency, sensible inhibit rules.
- **On-call/runbook:** clear ownership, actionability, and post-incident feedback.

Reducing log volume at the app can save significant cost, but **do not drop mandatory audit events** or evidence required for incident response without a risk/compliance review.

## 7. Monitoring Scenarios and Impact-Based Alerting Levels

### 7.1. Threat Detection Matrix

| Signal | Suitable Source | Suggested Rule/Logic | What to Check Before Escalating Severity |
| --- | --- | --- | --- |
| Privileged/hostPath Pod denied by PSA | API admission response/audit + GitOps | Group by actor/controller/policy over 5 min | Misconfigured deployment or deliberate bypass attempt? |
| Privileged Pod **created successfully** | Live PodSpec + audit + admission inventory | Single high-risk event outside exceptions | Was namespace policy lowered; which SA deployed? |
| Secret get/list/watch denied repeatedly | API audit metadata | Count by principal/namespace/resource | Broken RBAC rollout or token misuse? |
| Unusual successful Secret read | API audit metadata + secret ownership | Baseline by actor/target/classification | Authorized operator action or anomalous activity? |
| ClusterRoleBinding/PSA policy change | API audit + GitOps diff | High-impact single change outside approved window | Who approved; which principals/roles are affected? |
| `pods/exec` in production | API audit request + identity | Unexpected principal/time/namespace | Break-glass ticket; do not assume a transcript exists |
| Container spawns off-baseline shell | Runtime/eBPF/LSM detector | Process tree + image + workload context | Init script, SRE debug, or untrusted code? |
| Connection to unusual endpoint | Network flow + egress policy + runtime metadata | New destination/sensitive port/large transfer | Service dependency change, NAT/DNS |
| Spike in runtime container creation failures | Kubelet/CRI/Events | Count by node/runtimeClass reason | Image pull/CNI/handler, pool rollout |
| OOM/restart spike | Pod metrics/status, kernel/kubelet | Rate threshold by service/version | Planned load test, memory regression, node pressure |
| Log agent stopped or loss rate rising | Collector health metrics + heartbeat | Missing telemetry across nodes | Ticketed maintenance or agent config drift |
| Audit policy/alert rule disabled | API audit/GitOps + rule version control | High-confidence change alert | Approved break-glass with expiration? |

**Do not assert high confidence from a single weak source.** For example, "shell process in container" in a CI job is routine, whereas in a minimal web server image it may be anomalous; allowlist by workload class and image provenance rather than halting monitoring altogether.

### 7.2. Why Secret Access Needs Two-Tier Detection

**Tier 1 — denied enumeration:** Many `403` responses may indicate probing or app misconfiguration. Group and threshold to prevent pager storms.

**Tier 2 — out-of-profile successful access:** Even **one** successful `get secrets` by a principal that has never read a sensitive service's secrets may warrant investigation. This requires resource owner inventories and RBAC policies rather than high-frequency thresholds.

Do not use audit `RequestResponse` to store Secret values in the SIEM; `Metadata` records usually suffice for questions regarding user/verb/objectRef/status. Protect credentials inside `requestURI`, audit annotations, and log enrichments.

### 7.3. Distinguishing Admission Denials from Runtime Events

A Pod rejected by PSA at admission may **never** be seen by the scheduler or kubelet; lacking runtime logs for that Pod is normal. A Pod successfully created via the API that fails to start due to an image pull error generates Events/CRI logs, not PSA denial evidence.

For detecting "attempts to create a privileged Pod," rely on **API audit or policy webhook metrics** as the right source. Never use `kubectl get pods` alone, because rejected objects do not exist.

### 7.4. Signs of Losing the Security Baseline

Changing a namespace to `pod-security.kubernetes.io/enforce=privileged` or adding broad admission exceptions can drop denied Pod counts to zero while **risk increases**. Alert tuning must therefore monitor **coverage configuration drift**:

- Namespace labels, exclusions, webhook/VAP/Kyverno/Gatekeeper health.
- RBAC governing who can edit security policies/namespaces.
- Agent DaemonSet deployment, node coverage, excluded namespaces.
- Whether log source collectors and audit policies are still emitting data.
- RuntimeClass/Node provisioning changes on sensitive node pools.

**A "violations down to 0" chart must be cross-checked against "policy/sensor healthy"** before declaring success.

## 8. Pipeline: Data Quality Matters as Much as Detection Logic

### 8.1. Steps from Collection to Alert

~~~mermaid
flowchart LR
    A["App/CRI logs"] --> C["Collector"]
    H["Host/LSM sensor"] --> C
    K["K8s Events/metadata"] --> C
    U["K8s API audit backend"] --> C
    C --> N["Normalize + provenance + redact"]
    N --> Q["Durable queue / buffer"]
    Q --> D["Detection rules"]
    D --> G["Group / dedup / suppress with TTL"]
    G --> R["Owner routing + runbook"]
    R --> O["Analyst disposition / incident"]
    C --> M["Health: lag/drops/coverage"]
    Q --> M
    D --> M
~~~

This diagram shows an architectural pattern. Not every environment has full host/LSM data or direct API audit access. Managed control planes use provider-specific audit sinks; Kubernetes Events are objects with TTLs. Collectors must enrich using trusted metadata.

### 8.2. Quality Checks Before Generating Alerts

| Check | Verification Method | Action on Failure |
| --- | --- | --- |
| Schema validity | JSON parsing, required fields, types | Quarantine parse errors; track rate, never drop silently |
| Source provenance | Verify source cluster/collector/trust tier | Restrict untrusted fields from actor attribution |
| Time correctness | UTC event vs. ingest time, clock offset | Annotate lag/uncertainty, preserve original |
| Duplicate delivery | Unique record ID/offset/deterministic fingerprint | Deduplicate appropriately, preserve originals/evidence |
| Gap/heartbeat | Is every Node/sensor/control plane emitting telemetry? | Coverage alarm; never default to "no threats" |
| Volume/rotation | CRI F/P records, collector restarts, log rotation | Checkpoint/replay, capture dropped counts |
| Sensitive fields | Scanner/redactor, schema allowlist | Quarantine or redact, rotate if credentials leaked |
| Entity mapping | Pod UID, container ID, namespace, workload owner | Flag unknown/ambiguous; avoid misattribution |
| Policy drift | Rule versions/configs/suppressions and TTL | Review and roll back if coverage dropped |

### 8.3. Differences Between Event Time and Ingest Time

Suppose an API audit event occurs at `10:00:00Z`, but the webhook queue delivers it at `10:03:00Z`. A 5-minute rule evaluated on **ingest time** may misgroup events that happened far apart at the source. A rule evaluated on **event time** must handle late arrivals/backfills and may fire delayed alerts. Document window semantics clearly and never hide ingestion delay.

In incident response, retain **source time, collection time, and backend ingest time** when available; ensure clock synchronization and explain uncertainty when correlating with host kernel/Pod logs.

### 8.4. At-Least-Once Delivery, Replays, and Rate Limits

Collectors/SIEMs commonly use retries, buffering, or at-least-once delivery, meaning a single event can arrive multiple times. Counting every raw copy directly could cause a `>=5 attempts` alert to fire from **one attempt delivered five times**. Select a source-provided event identity when available (such as audit ID+stage) and track raw counts separately from deduplicated counts.

Rate limits on notifications must remain separate from rate limits on **telemetry capture**. "Stop paging" should never mean "stop collecting logs"; collector data loss is a reliability/security incident requiring its own alert.

## 9. Log Data Is a Sensitive Asset

### 9.1. Classify Before Storing and Sharing

| Data | Examples | Risk | Appropriate Design |
| --- | --- | --- | --- |
| Credentials/secrets | Bearer JWT, API keys, private keys, DB passwords | Reuse, downstream system compromise | Do not log raw, mask at source, incident rotation |
| Personal data | Emails, identifying IPs, ID numbers, addresses | Privacy/compliance, identity linkage | Minimize, pseudonymize, access controls |
| Business data | Order IDs, payment references, transaction payloads | Customer/business-secret exposure | Store safe IDs only, exclude request bodies |
| Infrastructure details | Node IPs, internal paths, Secret names, cluster IDs | Aids recon/lateral movement | Restrict access by role, reduce excess detail |
| Runtime evidence | Command lines, environment, process args | May contain tokens, passwords, source code | Redact/sanitize before indexing and alerts |
| API audit bodies | `Request`/`RequestResponse` payloads | May hold Secret values, SA tokens, PII | Use `Metadata` for sensitive resources |
| Alert metadata | Principal, namespace, error snippets, evidence links | Alert notifications can leak sensitive info | Redact notifications, viewer ACL by source |

### 9.2. Exposure Points Beyond the Log Body

Risks are not limited to the `message` field:

- `requestURI` and HTTP URL query strings can hold tokens if apps are poorly designed.
- User-supplied labels, annotations, `userAgent`, or image tags can embed private data.
- Stack traces, process command lines, and environment dumps can contain credentials.
- Log exports via email, chat webhooks, or incident tickets may have weaker ACLs than the SIEM.
- Screenshots, debug bundles, archives/backups, or CSV downloads can duplicate sensitive data.
- SIEM search query/report caches and alert enrichments may outlive raw log retention.

**Default:** Never send raw events containing tokens/PII to Slack/email/pagers. Notifications should contain only a summary, severity, generic resource ID, and an **access-controlled link** to evidence.

### 9.3. Data Minimization and Schema Allowlists

Define an "allowed to store" schema instead of trying to blocklist every secret pattern that might appear:

~~~json
{
  "timestamp": "2026-12-14T04:11:00Z",
  "level": "WARN",
  "service": "checkout-api",
  "event": "upstream_timeout",
  "route": "/api/orders/{id}",
  "http_status": 504,
  "duration_ms": 1200,
  "request_id": "req-training-08"
}
~~~

Do not store `Authorization`, `Cookie`, request/response bodies, raw query strings, or full SQL with user input unless evaluated and protected under a dedicated policy.

### 9.4. Masking, Tokenization, and Hashing Are Not the Same

- **Redaction:** removing or replacing secret fields with `[REDACTED]`; safest when the value is not needed.
- **Masking:** hiding part of a value; revealing too many characters can still cause exposure.
- **Pseudonymization/tokenization:** replacing identifiers with surrogates for correlation; requires protecting the mapping and access rights.
- **Plain hash:** vulnerable to brute-force for low-entropy emails/IDs; must not be treated as absolute anonymization.
- **Keyed HMAC:** enables correlating IDs without directly exposing raw values; remains linkable data requiring key management/rotation, policy, and privacy impact assessment.

Do not assume a simple regex catches every secret; combine **schema allowlists + sanitizers + credential scanning + unit tests**, evaluating both the log pipeline and alert outputs. For highly sensitive payloads, the best approach is **not collecting them in the first place**.

## 10. Access Control, Retention, and Log Lifecycle

### 10.1. Separation of Access by Role

| Role | Should Be Permitted | Should Not Have by Default |
| --- | --- | --- |
| Application developer | View redacted logs for authorized services/namespaces | Read all audit records, host journals, raw Secrets |
| SRE/on-call | Triage service/node health, dashboards, collector status | Alter audit policies or disable security rules indefinitely |
| Security analyst/IR | View API audit, runtime alerts, scoped incident evidence | Read arbitrary PII/credential bodies without need |
| Logging platform operator | Manage collectors/sinks, rotation/recovery/metrics | Default unapproved access to decrypted customer payloads |
| Compliance/legal | Retention/export per record and approved authority | Download all raw logs to share over public email |

Kubernetes `get pods/log` grants reading Pod output, which **can expose secrets if the app logs poorly**. Permission `create pods/exec` carries a different risk: opening a session inside the container; do not substitute one for the other. Restrict RBAC and audit these operations; avoid granting users direct Secret read access merely to debug logs.

### 10.2. End-to-End Protection

1. **Before emission:** app loggers omit raw HTTP bodies, cookies, Authorization headers, and env dumps; use schema-compliant structured logging.
2. **On the node:** CRI rotation/quotas, avoid overly privileged collectors, mount RO where supported, avoid reading unnecessary host paths.
3. **In transit:** TLS and distinct identities, restrict egress/collector credentials, rotate keys.
4. **At ingestion:** parse/schema validation, policy-based redaction/dropping, tamper/log-injection checks; provenance-tagged metadata.
5. **At indexing/storage:** encryption at rest, namespace/tenant ACLs, audit all queries/exports/modifications, tamper-evident archives where required.
6. **In alerts:** never copy sensitive payloads into pagers, chat, or tickets; link to an authorized viewer.
7. **At expiration:** purge logs, indices, snapshots/exports/caches per retention policy; enforce legal holds properly.
8. **Upon data exposure:** handle as a credential/privacy incident, not just a regex tweak.

### 10.3. Retention Is a Security, Cost, and Legal Decision

No single "keep 90 days" number fits every system. Retention must align with sensitivity, threat detection horizons, investigation timelines, laws/contracts, and evidence recovery needs.

Illustrative model, **not a default prescription**:

| Tier | Purpose | Decisions Required |
| --- | --- | --- |
| Node CRI/daemon | Near-real-time diagnostics and collector tailing | File/size rotation, ephemeral storage, offsets/restarts |
| Hot searchable SIEM | Rapid triage/hunting | Retention days, ACLs, latency, index cost |
| Cold encrypted archive | Forensics/compliance/historical trends | Retention, tamper evidence, restoration/access reviews |
| Incident evidence vault | Case-specific legal hold | Chain of custody, owner, restricted access, deletion approval |

**Illustrative calculation:** If apps produce 20 GiB/day, runtime/host 5 GiB/day, and audit 3 GiB/day, raw total is 28 GiB/day. Over 14 days of hot retention, theoretical uncompressed raw volume is `28 × 14 = 392 GiB`. This is **not a storage cost forecast**: indexing, compression, replicas, metadata, object copies, hot/cold tiers, overhead, and query volume all affect actual cost. Measure real figures rather than guessing a compression ratio.

### 10.4. How Do You Know Data Was Actually Deleted?

Deleting from a search UI does not prove copies in archives, backups, query exports, or alert tickets are gone. Retention/deletion design must map all sinks and verify deletion effectiveness. Under legal hold, deletion must obey formal records; never delete evidence under active investigation.

### 10.5. If Credentials Already Leaked into Logs

1. Identify the credential type, scope, appearance window, and every place the record was copied.
2. **Rotate/revoke** affected credentials, sessions, or cloud/Kubernetes permissions; assess whether abuse occurred.
3. Restrict access to affected records, exports, and distributed alerts.
4. Redact/purge per privacy/security procedures while keeping forensic metadata free of raw credentials.
5. Fix the app/schema/log source and add unit tests, CI scanning, and alert notification checks.

Never consider it "fixed" merely by deleting one line from the SIEM; the token may have been copied while valid.

## 11. Alerts Must Have Runbooks, Dispositions, and Change Governance

### 11.1. Classifying Analyst Dispositions

| Disposition | Meaning | Next Step |
| --- | --- | --- |
| True positive — incident | Target behavior requiring response | Create/merge case, triage scope, contain |
| True positive — expected | Genuine behavior, but authorized | Review routing, narrow exception/maintenance schedule |
| False positive | Rule matched, but not target behavior | Fix parser/context, add negative test |
| Benign but suspicious | Anomaly present, insufficient to confirm incident | Enrich, watch, review baseline with owner |
| Needs more evidence | Missing logs/ground truth | Record coverage gap, gather authorized sources |
| Duplicate of incident | New event belongs to an open case | Group/append counts, avoid repeated paging |
| Data quality failure | Broken schema/time/identity/collector | File incident/ticket for logging platform, fix ingestion |

"Closed" is not a quality label: a reason and evidence are required. An alert auto-closed after 24 hours **must not be counted as a false positive**.

### 11.2. Minimum Runbook for a Secret API Deny Burst

> **Trigger:** One principal executes multiple `get/list/watch secrets` calls returning `403` within a defined window and outside any time-bounded exception.

1. Verify the alert comes from **Kubernetes API audit** recorded by the backend, with the proper stage/`responseStatus`, not duplicate ingestion.
2. Check cluster/namespace/principal, first/last seen, unique `auditID`s, and affected Secret resource names if available.
3. Identify whether the principal is a human/KSA/impersonated identity; inspect Pod UID and token audience/lifecycle if authorized.
4. Cross-check GitOps, maintenance/change windows, and post-deploy RBAC misconfigurations.
5. Look for subsequent successful requests or anomalous calls to IAM/cloud/network; do not assume the token is harmless just because some requests returned 403.
6. If credential compromise is suspected, escalate to Security and reduce permissions/rotate tokens/isolate the workload **per approved runbook**.
7. Record TP/FP/unknown disposition, evidence, FP cause, and rule improvements.

Never place Secret values, JWTs, raw `Authorization` headers, or terminal captures containing tokens into alerts/tickets.

### 11.3. Not Every Alert Should Wake On-Call

A suggested tiering model:

- **Immediate page:** evidenced host-level privilege compromise, out-of-policy critical cluster permission changes, confirmed active credential misuse, lost sensor coverage in critical zones.
- **Ticket/queue with SLA:** repeated denied API attempts without successful access, frequently restarting app workload, recoverable disk pressure.
- **Dashboard/trend:** baseline HTTP 404s, single harmless owner-backed LSM denial, warnings from an approved canary deployment.

These examples are not a rigid severity table. Organizations must tailor routing to impact, asset classification, environment, and business hours/on-call capacity.

### 11.4. Separating Rule Management from Rule Disabling Authority

An actor with permission to alter rules/thresholds/suppressions could conceal malicious activity. Enforce:

- Policy-as-code in Git with independent code reviews for critical rules;
- Versioning, changelogs, and regression suites before merging;
- Restricted permissions for creating global silences, auditing actors/actions on the alert manager;
- Exceptions with owner/ticket/TTL that auto-expire as appropriate;
- Monitoring for disabled rules, parser/collector config edits, and lost audit coverage;
- Audited break-glass and rollback workflows.

For many organizations, a security rule "silently disabled without notice" is a coverage incident equal to sensor data loss.

## 12. Rolling Out Detections from Shadow to Production

### 12.1. Recommended Rollout Phases

| Phase | Action | Exit Criterion |
| --- | --- | --- |
| Threat review | Define adversary/assets/questions to detect | Approved detection hypothesis + log source contract |
| Data readiness | Check API audit/CRI/host/collector fields, rights, time, retention | Reliable samples, health SLO, and known gaps |
| Unit tests | Synthetic TP/FP/duplicates/late data/privacy | All expected cases pass |
| Shadow mode | Rule computes findings without paging | Analysts classify samples against ground truth |
| Canary routing | Route one initial namespace/cluster/owner | Actionable alerts, acceptable noise budget |
| Active production | Page/ticket per severity/runbook | Clear on-call owner/escalation, loss alerts enabled |
| Continuous tuning | Feedback, regressions, drift, and coverage monitoring | No unapproved drop in recall/protective config |

### 12.2. GO/NO-GO Criteria

**GO** when: Reliable, actively reporting data sources exist; positive/negative tests PASS; identity mapping suffices for response; zero secret leaks; owner/runbook/routing are clear; false-alert burden is acceptable; rollback path exists.

**NO-GO** when: Rule relies on a source losing logs; audit policy hides the action; parser is broken; exceptions are overly broad; data redaction fails; alerts have no owner; or positive security tests are suppressed.

### 12.3. Defining a Test Matrix Before Changing Thresholds

| Test | Input Events | Expectation |
| --- | --- | --- |
| TP1 | 4 independent Secret API denials from same SA in 5 min | 1 grouped alert, count 4 |
| N1 | 1 Secret API denial from a normal SA | No pager burst; raw record still retained |
| N2 | 2 copies sharing the same `auditID`/stage | Counted as 1 request, not doubled |
| N3 | 4 normal HTTP INFO heartbeats | Does not match security rule |
| TP2 | `ClusterRoleBinding` permission grant outside change window | Fires high-impact single-event alert |
| N4 | API/collector emits no data | Coverage alert, never reports zero threats |
| N5 | Synthetic token in raw log | Sanitized output contains no token |
| N6 | Suppression TTL expires | Detector resumes routing per policy |
| TP3 | Denials split across multiple namespaces | Grouped accurately by namespace/actor |

Never treat "rule did not fire" as PASS when the parser did not run or the data source is empty. Unit tests must verify **root-cause content**, output schema, counts, grouping, and zero leakage of sensitive values.

### 12.4. Canary and Rollback

If a new rule triggers a pager storm, temporarily reroute to tickets or apply a **short-lived scoped silence** under the incident process while preserving raw events and detector evaluation metrics. Roll back the rule version when regression tests prove the prior configuration is safer. **Never** turn off cluster-wide auditing or runtime agents to handle noise.

### 12.5. Rule Change Record Template

~~~text
Rule: K8S_SECRET_DENIED_BURST
Change ticket: DET-TRAINING-009
Owner: Security Detection Engineering
Source: Kubernetes API audit Metadata, ResponseComplete
Match: verb in get/list/watch, resource secrets, code 403
Window: 5 minutes by event_time
Group by: cluster_id, principal, namespace
Threshold: >= 3 distinct audit IDs
Prior behavior: >= 1 deny → page
New routing: >= 3 deny → ticket or page per environment/trust tier
High-impact fallback: success on sensitive Secret or RBAC escalation is separate rule
Exceptions: explicit service account + namespace + expiry only
Positive tests: TP1, TP2, TP3
Negative tests: N1-N6
Privacy: Metadata only; no requestObject/responseObject in alerts
Rollback: restore reviewed previous rule version, preserve source logs
Review date: explicit change window and owner approval
~~~

Parameters shown are **learning examples**, not production rules; actual thresholds/routing must be calibrated using ground truth, incident likelihood, and real system SLOs.

## 13. Lab A — Unit Testing a Secret API Alert with Synthetic Audit JSONL

**Objective:** Test a rule requiring "at least three denied GET/LIST/WATCH Secrets requests within 5 minutes from the same principal+namespace," handle duplicate audit records, separate a different actor, and catch a high-impact RBAC change. This lab **never calls the Kubernetes API** and uses no real tokens.

**Prerequisites:** Bash, `jq` supporting `fromdateiso8601`, write access to `/tmp` on a Linux/WSL lab host. Data uses the `training` marker and `example.invalid` domain; all values are synthetic.

### Step 1. Create an Isolated Working Directory

~~~bash
set -euo pipefail
command -v jq
LAB_DIR="$(mktemp -d /tmp/runtime-alert-lab.XXXXXX)"
cd "$LAB_DIR"
printf 'Lab directory: %s\n' "$LAB_DIR"
~~~

Do not place synthetic files inside production audit directories or repos holding Secrets. Never send synthetic records into a real SIEM or represent them as real incidents.

### Step 2. Create the Synthetic Event File

~~~bash
cat > audit.jsonl <<'JSONL'
{"source":"k8s_audit","cluster":"training","auditID":"den-1","stage":"ResponseComplete","event_time":"2026-12-14T04:00:00Z","user":"system:serviceaccount:demo:untrusted","verb":"list","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-2","stage":"ResponseComplete","event_time":"2026-12-14T04:00:45Z","user":"system:serviceaccount:demo:untrusted","verb":"get","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-2","stage":"ResponseComplete","event_time":"2026-12-14T04:00:45Z","user":"system:serviceaccount:demo:untrusted","verb":"get","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-3","stage":"ResponseComplete","event_time":"2026-12-14T04:01:30Z","user":"system:serviceaccount:demo:untrusted","verb":"list","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-4","stage":"ResponseComplete","event_time":"2026-12-14T04:02:10Z","user":"system:serviceaccount:demo:untrusted","verb":"watch","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"other-1","stage":"ResponseComplete","event_time":"2026-12-14T04:02:15Z","user":"operator@example.invalid","verb":"get","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"ok-1","stage":"ResponseComplete","event_time":"2026-12-14T04:03:00Z","user":"system:serviceaccount:demo:approved","verb":"get","namespace":"demo","resource":"secrets","status_code":200}
{"source":"k8s_audit","cluster":"training","auditID":"rbac-1","stage":"ResponseComplete","event_time":"2026-12-14T04:03:30Z","user":"operator@example.invalid","verb":"patch","namespace":"","resource":"clusterrolebindings","status_code":200}
{"source":"app_log","cluster":"training","event_time":"2026-12-14T04:03:45Z","user":"anonymous","event":"heartbeat","level":"INFO"}
JSONL

jq -e . audit.jsonl >/dev/null
echo "PASS: synthetic JSONL parses"
~~~

Note: The schema here is **normalized for learning**, not raw Kubernetes API audit JSON. Raw records use `user.username`, `objectRef`, `responseStatus`, and audit API timestamps; ingestion-side mapping must undergo provenance checks.

### Step 3. Observe Duplicates from Ingestion Retries

~~~bash
jq -sc '{
  raw_den2_copies: (map(select(.auditID == "den-2")) | length),
  unique_den2: (map(select(.auditID == "den-2")) |
                unique_by([.auditID, .stage]) | length)
}' audit.jsonl
~~~

**Expectation:** `raw_den2_copies: 2` and `unique_den2: 1`. A re-delivered API audit record must not count as two attempts if it shares the same `auditID` and `stage`. In production, consider multiple stages of the **same** request and dedup-key stability across audit backends.

### Step 4. Compute a Grouped Alert by Event Time

~~~bash
ALERTS="$(
  jq -sc '
    map(select(
      .source == "k8s_audit"
      and .stage == "ResponseComplete"
      and .resource == "secrets"
      and (.verb == "get" or .verb == "list" or .verb == "watch")
      and .status_code == 403
    ))
    | unique_by([.auditID, .stage])
    | map(. + {epoch: (.event_time | fromdateiso8601)})
    | group_by([.cluster, .namespace, .user])
    | map(
        sort_by(.epoch)
        | select((length >= 3) and
                 ((.[-1].epoch - .[0].epoch) <= 300))
        | {
            rule: "K8S_SECRET_DENIED_BURST",
            cluster: .[0].cluster,
            namespace: .[0].namespace,
            principal: .[0].user,
            distinct_attempts: length,
            first_seen: .[0].event_time,
            last_seen: .[-1].event_time
          }
      )
    | .[]
  ' audit.jsonl
)"

printf '%s\n' "$ALERTS" | jq .
~~~

**Expectation:** Exactly **one** grouped alert for `system:serviceaccount:demo:untrusted`, `distinct_attempts: 4`, `first_seen` 04:00:00, and `last_seen` 04:02:10. Actor `operator@example.invalid` only had one denial so it does not match the **burst** rule, yet the record remains retained as evidence. `approved` 200 does not match the deny burst, which does not mean every successful Secret access is safe.

**Intentional limitation:** This script evaluates a small dataset already known to fall **within 5 minutes**. It does not implement a general sliding-window aggregator: over longer datasets, a group of 10 events spanning 10 minutes could contain a 3-event cluster within 5 minutes that simple first/last logic would miss. Production requires event-time windowing engines handling late arrivals, state expiry, and data loss.

### Step 5. Positive/Negative Assertions

~~~bash
test "$(printf '%s\n' "$ALERTS" | jq -sc 'length')" -eq 1

printf '%s\n' "$ALERTS" | jq -e '
  select(
    .rule == "K8S_SECRET_DENIED_BURST"
    and .principal == "system:serviceaccount:demo:untrusted"
    and .distinct_attempts == 4
  )
' >/dev/null

if printf '%s\n' "$ALERTS" | grep -Fq "operator@example.invalid"; then
  echo "FAIL: single benign actor produced a burst alert" >&2
  exit 1
fi

echo "PASS: 4 distinct denies grouped once; benign single deny excluded"
~~~

Here **negative** means the detector did not fire a **burst alert** when conditions were unmet, not that the operator's activity was proven harmless. Unusual cases may still require other detectors.

### Step 6. A High-Impact Action Requiring a Separate Rule

~~~bash
jq -c '
  select(
    .source == "k8s_audit"
    and .resource == "clusterrolebindings"
    and (.verb == "patch" or .verb == "update")
    and .status_code >= 200 and .status_code < 300
  )
  | {
      review_type: "RBAC_CHANGE_REQUIRES_APPROVAL_CHECK",
      principal: .user,
      auditID: .auditID,
      event_time: .event_time
    }
' audit.jsonl
~~~

**Expectation:** One `rbac-1` record for **change approval review**; `200` means the patch succeeded at the API layer, **not yet proving** it escalated privileges. Inspect diffs, role subjects, GitOps changes/tickets, and production scope before attributing intent. Never let the 3-denied-Secret-requests threshold hide this RBAC operation.

### Step 7. Clean Up Strictly Within Scope

~~~bash
# Delete only lab files when LAB_DIR was created via mktemp.
printf 'Lab scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/audit.jsonl"
cd /tmp
rmdir "$LAB_DIR"
~~~

Never run `rm -rf /tmp`, and never delete real log stores. If shell variables are no longer set, verify the exact scratch name/path before cleaning up.

**PASS Lab A** when JSONL parses, duplicates do not inflate the count to 5, exactly one alert fires with 4 unique attempts, the single benign denial does not fire a burst, and the high-impact RBAC action is surfaced independently for review. If `jq` fails to parse, never report "no alerts = PASS."

## 14. Lab B — Protecting Log Data with Schema Allowlisting

**Objective:** Test synthetic sensitive data and deduplicate records without touching real systems.

**Prerequisites:** Bash, `jq`, permission to create a local scratch directory. The string `DEMO_INVALID_NOT_A_SECRET` and email `example.invalid` are synthetic data; never substitute real credentials.

### Step 1. Create Three Synthetic Records

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/runtime-privacy-lab.XXXXXX)"
cd "$LAB_DIR"

cat > raw-app.jsonl <<'JSONL'
{"event_id":"evt-001","timestamp":"2026-12-14T05:00:00Z","service":"checkout-api","level":"WARN","event":"authentication_failed","request_id":"req-demo-1","error_code":"AUTH_DENIED","authorization":"Bearer DEMO_INVALID_NOT_A_SECRET","customer_email":"user@example.invalid","raw_body":"fake request payload"}
{"event_id":"evt-001","timestamp":"2026-12-14T05:00:00Z","service":"checkout-api","level":"WARN","event":"authentication_failed","request_id":"req-demo-1","error_code":"AUTH_DENIED","authorization":"Bearer DEMO_INVALID_NOT_A_SECRET","customer_email":"user@example.invalid","raw_body":"fake request payload"}
{"event_id":"evt-002","timestamp":"2026-12-14T05:00:30Z","service":"checkout-api","level":"INFO","event":"request_completed","request_id":"req-demo-2","error_code":null,"authorization":"Bearer DEMO_INVALID_NOT_A_SECRET","customer_email":"user@example.invalid","raw_body":"fake request payload"}
JSONL

jq -e . raw-app.jsonl >/dev/null
echo "PASS: synthetic JSONL parses"
~~~

### Step 2. Select Allowed Fields Without Copying Excess Payloads

~~~bash
jq -sc '
  unique_by(.event_id)
  | .[]
  | {timestamp, service, level, event, request_id, error_code}
' raw-app.jsonl > safe-app.jsonl

cat safe-app.jsonl
~~~

**Expectation:** Two records remain; `authorization`, `customer_email`, and `raw_body` are omitted from the processed file. `unique_by(.event_id)` is illustrative only when IDs are truly stable and provenance-verified; if an app/attacker controls the ID, filters must rely on additional trusted fields.

### Step 3. Positive and Negative Tests

~~~bash
test "$(wc -l < safe-app.jsonl | tr -d ' ')" -eq 2
test "$(jq -sc 'map(select(.event == "authentication_failed")) | length' \
  safe-app.jsonl)" -eq 1

if grep -Eiq 'DEMO_INVALID_NOT_A_SECRET|user@example\.invalid|authorization|raw_body|customer_email' \
  safe-app.jsonl; then
  echo "FAIL: output contains a sensitive test field" >&2
  exit 1
fi

if ! grep -Fq 'DEMO_INVALID_NOT_A_SECRET' raw-app.jsonl; then
  echo "FAIL: negative test setup contains no synthetic secret" >&2
  exit 1
fi
echo "PASS: safe output retains useful events without fake credentials"
~~~

**Expectation:** The raw file contains the fake token so the negative check is meaningful; the safe output retains one auth failure and one request completed without token/email/body. Production use requires **JSON schema validation for all records**, field lengths, type constraints, and tests against untrusted values injected into `request_id`/`event`.

### Step 4. Discuss Privacy Limitations

Sanitizing at the collector only protects **sinks downstream of the collector**; it does not automatically erase data in `stdout`, CRI log files, buffers, debug exports, or backups. Applications should **never emit secrets in the first place**. Against log injection using newlines/control characters, structured logging must escape inputs and collectors must separate kubelet/API metadata from app-supplied fields.

### Step 5. Cleanup

~~~bash
printf 'Scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/raw-app.jsonl" "$LAB_DIR/safe-app.jsonl"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS Lab B:** Two records post-dedup, zero test tokens/emails/raw bodies, schema still sufficient for triage. Never pull real data to make tests "more realistic."

## 15. Lab C — Docker: Grouping Heartbeat Noise While Preserving Synthetic Alerts

**Objective:** Observe that 20 INFO heartbeats outnumber 4 WARN logs yet should not page more often. Create a non-root container with no network and no host mounts, emit harmless JSON lines, then filter, count, and group them into a single finding.

**Prerequisites:** Docker Engine/CLI on an authorized sandbox host, Bash, `jq`, permission to pull `busybox:1.36`. Production requires pinning verified digests; tags here are solely for lab convenience. **Verify Docker context first** because the CLI may point to a remote daemon.

### Step 1. Confirm Context

~~~bash
docker context show
docker version
command -v jq

# PROCEED ONLY if the daemon belongs to a machine/sandbox you own.
docker pull busybox:1.36
LAB_CONTAINER="runtime-noise-training-$(date +%s)"
SCRATCH="$(mktemp -d /tmp/docker-noise-lab.XXXXXX)"
~~~

Never use a production Docker daemon, change the daemon's logging driver, mount the container runtime socket, or enable privileged mode.

### Step 2. Run a Controlled Logging Process

~~~bash
docker create \
  --name "$LAB_CONTAINER" \
  --network none \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 sh -ec '
    i=0
    while [ "$i" -lt 20 ]; do
      printf "{\"level\":\"INFO\",\"event\":\"heartbeat\",\"seq\":%s}\n" "$i"
      i=$((i + 1))
    done

    j=1
    while [ "$j" -le 4 ]; do
      printf "{\"level\":\"WARN\",\"event\":\"synthetic_denied\",\"seq\":%s}\n" "$j"
      j=$((j + 1))
    done
  '

docker start -a "$LAB_CONTAINER"
test "$(docker inspect "$LAB_CONTAINER" --format '{{.State.ExitCode}}')" = "0"
docker logs "$LAB_CONTAINER" > "$SCRATCH/app.jsonl"
~~~

**Expectation:** One container exited with exit code 0; logs show 20 INFO heartbeats and 4 **self-emitted** WARN lines. `synthetic_denied` is **not** a Kubernetes RBAC/PSA denial or host security alert; it is a parser test string.

### Step 3. Count Volume and Identify Signals

~~~bash
jq -e . "$SCRATCH/app.jsonl" >/dev/null

jq -sc '
  group_by(.event)
  | map({event: .[0].event, records: length})
' "$SCRATCH/app.jsonl"

test "$(jq -sc 'map(select(.event == "heartbeat")) | length' \
  "$SCRATCH/app.jsonl")" -eq 20
test "$(jq -sc 'map(select(.event == "synthetic_denied")) | length' \
  "$SCRATCH/app.jsonl")" -eq 4
~~~

**Expectation:** Exactly 24 records (20 heartbeats and 4 synthetic denials). If app/driver rotation drops logs or prevents `docker logs` from reading the stream, **do not** conclude the filter eliminated noise—that is a delivery issue to investigate.

### Step 4. Group Four Events into One Finding

~~~bash
FINDING="$(
  jq -sc '
    map(select(.event == "synthetic_denied"))
    | if length >= 3 then
        {
          rule: "TRAINING_SYNTHETIC_DENY_BURST",
          count: length,
          severity: "TEST_ONLY",
          source: "application_stdout"
        }
      else
        empty
      end
  ' "$SCRATCH/app.jsonl"
)"

printf '%s\n' "$FINDING" | jq .
printf '%s\n' "$FINDING" | jq -e '
  select(
    .rule == "TRAINING_SYNTHETIC_DENY_BURST"
    and .count == 4
    and .source == "application_stdout"
  )
' >/dev/null

echo "PASS: 4 synthetic WARN events -> 1 grouped finding"
~~~

**Meaning:** 20 heartbeats generate no page; 4 synthetic events fold into one finding while preserving the **raw event count**. In production, a **Secret API access** detector must read from **real API audit**, never trusting an app merely printing `synthetic_denied` or `"status_code":403`.

### Step 5. Observe Lifecycle (Optional)

~~~bash
docker inspect "$LAB_CONTAINER" \
  --format 'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}}'
~~~

Docker lifecycle/events and app stdout are two separate sources. `docker inspect` shows status/exit code rather than authenticating app messages. `docker logs` depends on logging drivers and retention; never treat it as a historical SIEM.

### Step 6. Clean Up Only Lab-Created Resources

~~~bash
docker rm "$LAB_CONTAINER"
rm -f "$SCRATCH/app.jsonl"
rmdir "$SCRATCH"
~~~

Never run `docker system prune`, remove unrelated containers/images, or alter Docker daemon configuration.

**PASS Lab C:** Hardened container runs without network or host mounts; stdout reads cleanly; counts are 20/4; rule outputs one `TEST_ONLY` finding. Never route that finding into production incident channels.

## 16. Lab D — kind: Comparing Admission Denials, Pod Events, and Actual Logs

**Objective:** Verify that a baseline-compliant Pod is accepted, `privileged` and `hostPath` manifests are **rejected by PSA Restricted during server-side dry-run**, and distinguish client-side responses from actual backend audit data. Never create a privileged Pod.

**Prerequisites:** `kind`, a kind-supported Docker/container engine, `kubectl`, Bash/WSL/Linux, permission to create a local cluster. Never target a production Kubernetes context or modify control-plane audit policies/webhooks on a real cluster.

### Step 1. Create an Isolated Sandbox Cluster

~~~bash
set -euo pipefail
LAB_CLUSTER="alert-tuning-lesson"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: kind cluster already exists; choose another name" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Rule:** `kind create cluster` can switch kubeconfig's current context. Keep `--context "$CTX"` on **every** subsequent Kubernetes command. If nodes are not Ready or API connectivity fails, stop and investigate before evaluating deny tests.

### Step 2. Enable Pod Security Admission Restricted on the Lab Namespace

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: alert-tuning-sandbox
  labels:
    owner: alert-tuning-lesson
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace alert-tuning-sandbox --show-labels
~~~

This change applies **strictly inside the local kind cluster**. In production, editing `pod-security.kubernetes.io/enforce` requires RBAC, change approval, and deployment impact checks.

### Step 3. Positive Test: Valid Least-Privilege Pod

~~~bash
cat > allowed.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: safe-logger
  namespace: alert-tuning-sandbox
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: logger
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          echo '{"source":"app","event":"started","level":"INFO"}'
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f allowed.yaml
kubectl --context "$CTX" apply -f allowed.yaml
kubectl --context "$CTX" -n alert-tuning-sandbox wait \
  --for=condition=Ready pod/safe-logger --timeout=180s
kubectl --context "$CTX" -n alert-tuning-sandbox logs \
  safe-logger -c logger --tail=20
~~~

**Expectation:** Server dry-run accepts, Pod becomes Ready, and app log `started` appears if image pull and runtime succeed. Missing logs due to image pull failure **do not** prove PSA blocked it; use Pod Events/CRI diagnostics to separate causes.

### Step 4. Negative Test: Privileged Pod, Server-Side Dry-Run Only

~~~bash
cat > forbidden-privileged.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: alert-tuning-sandbox
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f forbidden-privileged.yaml 2>&1)"; then
  echo "FAIL: server accepted forbidden privileged configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'PodSecurity.*privileged'; then
    echo "PASS: admission denied privileged Pod for expected reason"
  else
    echo "FAIL: rejection did not show expected PSA violation" >&2
    exit 1
  fi
fi
~~~

**Exact PASS condition:** The API server received the request and returned a **PodSecurity privileged violation**. RBAC, context, network, YAML parse errors, or apiserver lack of dry-run support **do not count** as a security deny PASS. Never run a regular `kubectl apply -f forbidden-privileged.yaml`.

### Step 5. Negative Test: hostPath Even When Mounted Read-Only

~~~bash
cat > forbidden-hostpath.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-hostpath
  namespace: alert-tuning-sandbox
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: hostlogs
          mountPath: /hostlogs
          readOnly: true
  volumes:
    - name: hostlogs
      hostPath:
        path: /var/log
        type: Directory
YAML

# DO NOT apply for real; server-side dry-run only:
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f forbidden-hostpath.yaml 2>&1)"; then
  echo "FAIL: server accepted hostPath configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'PodSecurity.*hostPath'; then
    echo "PASS: PSA rejected hostPath even when mount readOnly=true"
  else
    echo "FAIL: missing expected hostPath policy reason" >&2
    exit 1
  fi
fi
~~~

**Meaning:** PSS Baseline/Restricted restricts `hostPath`; `readOnly: true` is no exception. A real log collector may require host logs via an approved platform mechanism, while apps should normally never mount `hostPath`.

### Step 6. Reconciling Evidence Sources

~~~bash
kubectl --context "$CTX" -n alert-tuning-sandbox get pods -o wide
kubectl --context "$CTX" -n alert-tuning-sandbox get events \
  --sort-by=.lastTimestamp
kubectl --context "$CTX" -n alert-tuning-sandbox describe pod safe-logger
~~~

**What is proven:**

- App output from `safe-logger` appears in `kubectl logs`.
- Pod Events can describe scheduling/pulling/starting of the valid Pod (if within TTL).
- **Admission denied** evidence for the two risky manifests resides in the **dry-run API response**.
- The two rejected Pods **do not exist** for kubelet to spawn processes; missing app logs/Events for them is normal.

**What is NOT proven:** That this kind cluster has enabled/persisted Kubernetes API audit logs or that a real SIEM alert fired. The PSA `audit` namespace label **does not automatically create** a durable audit backend. End-to-end testing requires the platform to provide an enabled audit backend/sink, collector health, and viewer permissions—outside this lab.

### Step 7. Delete the Cluster by Exact Name

~~~bash
kind delete cluster --name alert-tuning-lesson
~~~

Never run `kubectl delete pods --all -A`, never delete audit policies on other clusters, and never run `docker system prune`.

**PASS Lab D:** Positive Pod is accepted, both negative dry-runs are rejected for the **exact expected reasons**, app/Events/admission-response evidence are distinguished, and no false claim is made of testing the SIEM end-to-end.

## 17. Lab E — Read-Only Monitoring Coverage Audit on an Authorized Kubernetes Environment

**Objective:** Produce a "what is visible / what is unknown" table in an assigned namespace, verify read permissions for Pods/logs/Events, Pod status, restarts, and verify that **on-call responders have real evidence sources**. Never alter audit policies, run DaemonSet agents, or read Secrets.

**Prerequisites:** A platform-owner-approved Kubernetes context, `kubectl`, and `jq`. If you only have namespace-level permissions, never use `-A` or request `cluster-admin` just to inspect.

### Step 1. Confirm Context and RBAC

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"

kubectl auth can-i list pods -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i get secrets -n "$NS"
~~~

`no` for `get secrets` or `pods/exec` may be **intended under least privilege**. If list/get returns `no`, record the limitation and **do not** escalate your privileges.

### Step 2. Observe Pods/Events Within Authorized Scope

~~~bash
kubectl get pods -n "$NS" -o wide
kubectl get events -n "$NS" --sort-by=.lastTimestamp

# Choose only a Pod inside the approved namespace:
POD="APPROVED_POD_NAME"
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    namespace: .metadata.namespace,
    name: .metadata.name,
    uid: .metadata.uid,
    node: .spec.nodeName,
    phase: .status.phase,
    containerStatuses: [
      .status.containerStatuses[]? |
      {name, containerID, restartCount, state, lastState}
    ]
  }'
~~~

`Pod UID` distinguishes Pod lifecycles across recreations; `restartCount`/`lastState` help spot crashes, but they do not record business reasons for every request and do not replace host kernel logs.

### Step 3. Inspect Logs Without Exposing Tokens

~~~bash
CONTAINER="APPROVED_CONTAINER"
kubectl logs -n "$NS" "$POD" -c "$CONTAINER" \
  --since=10m --tail=50 --timestamps
~~~

Run this only when you hold `get pods/log` and know logs do not contain data requiring special handling. If tokens/PII appear in output, **never copy them into public chat/tickets**; follow the incident privacy/credential procedure.

### Step 4. Assess API Audit via Governed Channels

Kubernetes audits typically reside in a **control-plane backend/SIEM/cloud logging sink** that namespace users cannot read directly. There is no universal `kubectl get auditlogs` command. Request evidence from platform/Security:

1. Is API audit enabled for the cluster, and which resources/stages does the policy record?
2. Does the audit backend hold recent records, and what is current ingestion lag?
3. Is a metadata record present for a known, authorized API test request?
4. Do redacted logs retain principal, verb, `objectRef`, status/`auditID`?
5. Are alerts configured for loss/lag/disabled audit sinks or policy drift?

If permissions are lacking or auditing is disabled, mark **NOT VERIFIED / COVERAGE GAP**, never forging synthetic records or concluding the source has no anomalous activity.

### Step 5. Evidence Matrix

| Source | View Permitted? | Records Seen in Window? | Coverage Gap / Next Action |
| --- | --- | --- | --- |
| App/container stdout | yes/no | yes/no/not tested | Pod UID, container, retention |
| Kubernetes Events | yes/no | yes/no/not tested | TTL, reason, watch/export |
| Pod status/restarts | yes/no | yes/no/not tested | Node, lastState, owner |
| Runtime/kubelet logs | Per platform | yes/no/not tested | Node-agent access, retention |
| Host/kernel/LSM | Per platform | yes/no/not tested | Sensor coverage/guest visibility |
| API audit | Per Security/platform | yes/no/not tested | Policy levels/stages, sink health |
| SIEM detection alerts | Per on-call role | yes/no/not tested | Rule version/owner/suppression |

**PASS Lab E:** Produce a table of sources and visibility limits; make zero cluster edits; read zero Secrets; clearly distinguish seeing no records from a source being **unauthorized or unconfigured**.

## 18. Three Incident Scenarios: True Tuning Preserves Responsiveness

### 18.1. Scenario A — Thousands of Secret-Denied Alerts After a Deploy

**Synthetic timeline:**

~~~text
04:00  GitOps deploy service release 2.1
04:01  API audit: SA billing-reader get/list secrets -> 403 (repeated)
04:01  Alert manager: 120 pages in first 2 minutes
04:02  Application logs: cannot load optional Secret for feature flag
04:03  Dashboard: HTTP 200 rate normal, no user-visible outage
04:04  On-call creates incident ticket and checks RBAC change history
~~~

**Triage approach:**

1. Confirm records come from API audit rather than forged app log strings; verify unique `auditID`s, resource, principal, and `responseStatus`.
2. Check service owner, image digest, deployment version, Secret references, and RBAC/ServiceAccount; look for post-release misconfiguration.
3. Check the number of Secret targets attempted, number of principals, whether any **2xx** requests succeeded, or any off-app signs.
4. Collapse 120 pages into **one incident/grouped finding** with count, first/last seen, and unique targets; prevent 120 pages for one root cause.
5. Fix missing permissions under least privilege **if the workload genuinely needs the Secret**; never grant namespace-wide `list secrets` just to silence 403s.
6. Post-remediation, run regression tests proving the rule still catches another abused SA, and verify exception expiry.

**Do not:** Suppress all Secret API denials in the namespace or enable `RequestResponse` to capture tokens. **Remaining open conclusion:** A misconfigured deployment can cause noise, yet you must still inspect for successful access/other actors before declaring no security incident.

### 18.2. Scenario B — Dashboard Suddenly Goes "Clean" After Collector Upgrade

**Synthetic timeline:**

~~~text
08:00  Node agent rollout v3 begins
08:02  Security findings drop from 50/hour to 0/hour
08:04  SIEM parser errors increase; queue flush lag 12 minutes
08:06  Kubernetes Events still show running Pods and new rollouts
08:10  No API audit records indexed for 8 minutes on one cluster
~~~

**Risk:** Looking at the dashboard, someone might assume the system has lower risk, when in reality several sources are dropping out. Required actions:

- Check heartbeats for every source cluster/node, collector queue sizes/drops, parse failure rate, and sink auth/network/certificates.
- Check pipeline version and schema changes; test-query a known authorized event.
- Trigger a **coverage alert**, mark the timeframe `unknown`, and consider reducing risk temporarily via existing enforcement/admission policies.
- Roll back the collector/parser under change control and check ingestion/backfill if supported by the backend.
- Never fabricate historical data to "fill" the gap and report coverage as PASS.

**Accurate conclusion:** Telemetry is missing. Until sources are checked and reconciled, it is **unknown** what activity occurred inside the blind spot.

### 18.3. Scenario C — Logs Contain Tokens, Alert Sent to Chat

**Synthetic scenario:** An application prints `Authorization: Bearer ...` into exception logs; a SIEM rule copies the raw log body into a public channel and ticket.

**Actions:**

1. Treat the credential as potentially exposed to everyone with access to the channel/ticket/sink, not just the app owner.
2. Revoke/rotate the credential and downstream sessions via the owner/IAM, determining how long the token remained valid.
3. Restrict access to the logs/notifications, investigate exports/archives, and redact/purge per procedure.
4. Fix the app logger so it omits headers, replace the rule output with **allowlisted metadata**, and add CI/unit tests catching synthetic sample tokens.
5. Inspect other log sources/buffers and verify no new raw credentials appear post-fix.

**Do not:** Merely delete the chat message and treat the Secret as safe; never put real tokens into regression tests.

### 18.4. Scenario D — Privileged Pod Appears Just as PSA Denials Drop

**Synthetic scenario:** A namespace switches from `enforce=restricted` to `enforce=privileged`, denied Pods drop sharply, and a new Pod is created with `hostPath`.

**Links to prove:**

- API audit and GitOps diff showing actor/time/approval of the namespace change.
- Live PodSpec proving the privileged/`hostPath` Pod and Node placement.
- Host/runtime evidence and identity/CSI/Secrets to scope blast radius.
- Admission policy drift and whether the privileged-Pod detector fired.

**Response:** Follow Security/SRE runbooks to consider isolating the workload/node and revoking permissions, restore namespace enforcement, patch the controller template, and investigate activity during the loosened policy window. Do not merely raise the PSA deny detector threshold to reduce noise.

## 19. Maintaining Alert Quality in Daily Operations

### 19.1. Every Alert Needs Three Links

1. **To the source:** Raw/sanitized evidence with provenance, timestamps, query/filters, and ingestion lag.
2. **To the owner:** App/platform/Security team, runbook, escalation contact, and time-to-ack target.
3. **To the decision:** Disposition (TP/FP/unknown/duplicate), remediation/exception ticket, and rule changes when needed.

An alert lacking a source evidence link or owner should be tracked as **detection engineering debt**, never inflating severity just to attract attention.

### 19.2. Sample Data-Minimized Alert Payload

~~~json
{
  "rule_id": "K8S_SECRET_DENIED_BURST",
  "rule_version": "1.2.0",
  "severity": "MEDIUM",
  "confidence": "requires-triage",
  "cluster_id": "training",
  "namespace": "demo",
  "principal": "system:serviceaccount:demo:untrusted",
  "distinct_attempts": 4,
  "first_seen": "2026-12-14T04:00:00Z",
  "last_seen": "2026-12-14T04:02:10Z",
  "source_type": "kubernetes_api_audit",
  "runbook_id": "IR-K8S-SECRET-DENY",
  "details": "Open restricted SIEM case viewer; no credentials embedded.",
  "evidence_classification": "internal-restricted",
  "synthetic": true
}
~~~

This is an illustrative payload, not real data. Do not add `requestObject`/`responseObject`, tokens, customer emails, full headers, or command lines containing secrets. In real systems, the evidence URI can be passed via a permissioned viewer link; never embed bearer tokens inside the link URL.

### 19.3. Evaluating Alert Quality Per Shift

| Signal | Question On-Call Must Answer |
| --- | --- |
| Sudden spike in alerts for one rule | Real campaign, deploy regression, duplicate ingestion, or parser bug? |
| Alerts drop near 0 | Better security, or failing sensor/routing/source? |
| One principal appears across multiple namespaces | Role change, copied token, expected controller, or miscorrelation? |
| One namespace has 100 denials | 100 unique API requests, or one request replayed 100 times? |
| Same error code across different Pod UIDs | Rollout spawning new Pods, shared regression, or multiple incidents? |
| Pager storm during maintenance | Approved window/owner/expiry present, or wildcard suppression missing/abused? |
| Alerts reaching unrelated teams | Wrong entity ownership mapping, escalation policy, or source metadata? |
| Feedback almost entirely "unknown" | Missing data source/runbook, or overly vague detector? |

### 19.4. Handling Rule Regressions

When a rule change lowers TP, raises FP, or exposes sensitive fields:

1. Roll back to the peer-reviewed rule version under change control.
2. Preserve necessary event streams per retention; never delete evidence to make dashboards look normal.
3. Add the failing input (sanitized) to the synthetic/golden test suite.
4. Check all clusters/namespaces/tenants using the same rule; shared policy edits can have broad scope.
5. Update owner, runbook, false-negative hypotheses, and monitoring of the detection pipeline itself.

## 20. Acceptance Checklist for Alerting and Log Data Protection

| Category | PASS Condition | Evidence |
| --- | --- | --- |
| Threat model | Rule defines actor, action, risk, and assets | Approved detection spec |
| Data source | Audit/CRI/host/LSM/Events fit the question | Schema/provenance inventory |
| Audit coverage | Policy/backend actually captures resource, stage, and retention | Verified control-plane evidence |
| Identity | Principal/Pod UID/container ID mapped accurately | Enriched samples + source agreement |
| Time | UTC event/ingest timestamps, clock skew/late arrivals handled | Pipeline timing tests |
| Schema | Required fields/types validated, parse errors alerted | Unit tests + error-rate dashboard |
| Dedup | Same `auditID`/stage does not double-count requests | Replay regression test |
| Aggregation | Counts, unique actors/targets, and first/last seen preserved | Grouping test |
| Threshold | Risk-appropriate, does not mask high-impact single events | Positive/negative test matrix |
| Windows | Clear sliding/tumbling semantics, late-data/edge handling | Boundary test, replay |
| Baseline | Owner/context assigned, protected against drift and poisoning | Versioned config/review |
| Exceptions | Narrow scope, approved, TTL, and hit count | Suppression inventory |
| Severity | Driven by impact/confidence/time sensitivity | Routing table, cases |
| Runbook | Sufficient questions/evidence/next actions | Tabletop/on-call drill |
| Precision | TP/FP classified based on real samples | Analyst feedback sample count |
| Missed incidents | Hunting/IR path exists to uncover FNs | Postmortems and regression cases |
| Health alerts | Alerts on collector/sink lag, drops, parser errors, gaps | Synthetic heartbeat/health alarms |
| Sensitive values | No raw tokens/passwords/bodies/PII violating policy | Redaction/secret scanning tests |
| SIEM access | Log readers cannot read Secrets/cluster-admin by default | RBAC/ABAC reviews |
| Notifications | Credential-bearing log bodies not copied to chat/email | Alert template review |
| Storage | Encryption, retention, deletion, archive/legal hold | Policies + access/deletion audit |
| Provenance | Audit change log and evidence collection provenance | Case metadata + source refs |
| Policy controls | Rule disables/silences/changes audited and approved | GitOps/alert-manager access review |
| Runtime enforcement | Admission/RBAC/network/security contexts stay enforced | Policy negative tests |
| Response | Isolate/rotate/restore/escalation documented in playbooks | Incident drill/report |

**Lesson PASS Criteria:** Learners can explain why optimization cannot target alert volume alone; build at least one detector with positive/negative tests, distinguish duplicates from unique actions, ensure processed log data contains no synthetic tokens, and articulate coverage limits of runtime/API audit sources.

## 21. Self-Assessment Questions and Scenario Exercises

### 21.1. Knowledge Questions

**Q1.** Why is reducing from 500 alerts/day to 10 alerts/day not guaranteed to be an improvement?

**Q2.** Distinguish **event**, **finding**, **alert**, and **incident** using an example of a ServiceAccount denied access to a Secret.

**Q3.** How are `precision` and `recall` calculated? Why must recall not be reported without knowing missed incidents?

**Q4.** A Kubernetes API request is ingested five times due to collector retries. Should that count as five `get secrets` attempts?

**Q5.** What is an appropriate group key for repeated Secret API denials from one principal?

**Q6.** Why can grouping by `auditID` create one alert per request instead of collapsing a burst?

**Q7.** When selecting a 5-minute window, how does event time differ from ingest time?

**Q8.** When a Pod is in `CrashLoopBackOff`, can application logs replace API audit?

**Q9.** Why is a `pods/exec` API audit record not a transcript of shell commands typed inside?

**Q10.** Does a `BackOff` Kubernetes Event prove which actor just modified a RoleBinding?

**Q11.** Which events need detectors triggered by a **single change** rather than counting dozens of occurrences?

**Q12.** Why do `readOnlyRootFilesystem: true` and PSA not replace log redaction?

**Q13.** A service owner wants to turn off the Secret deny detector for an entire namespace due to 20,000 alerts. What is a lower-risk approach?

**Q14.** When the security dashboard drops to 0 after a collector upgrade, what must be checked before concluding there are no attacks?

**Q15.** Why can `RequestResponse` in Kubernetes audit be dangerous for Secret objects?

**Q16.** Can granting `get pods/log` indirectly expose Secrets?

**Q17.** Is a plain hash of an email sufficient for absolute anonymization?

**Q18.** How should a real JWT appearing in logs and notifications be handled?

**Q19.** Is a rule checking only `stderr contains ERROR` sufficient to detect Kubernetes RBAC escalation?

**Q20.** Why does enabling `pod-security.kubernetes.io/audit=restricted` alone not prove the audit backend is working?

**Q21.** Does Docker stdout logging carry the same evidentiary weight as Kubernetes API audit?

**Q22.** When a container exits with code 137, can you conclude with certainty it was an OOM kill?

**Q23.** Why is a notification containing an access-controlled evidence link usually better than pasting raw logs into chat?

**Q24.** What does a suppression with `expires_at` help prevent, and what still needs checking?

**Q25.** With simultaneous app logs and host LSM logs, which identity keys determine whether they refer to the same Pod?

**Q26.** Why must a good alert detector be paired with a **data source health alert**?

### 21.2. Guiding Answers

1. It may have suppressed true positives or lost a log source. You must compare TP/FP, missed detections, coverage, and on-call burden.
2. API request `get secrets` → 403 is an event; 4 denials by the same SA in 5 minutes form a finding; routing the finding produces an alert; analyst confirming token compromise opens an incident.
3. `Precision=TP/(TP+FP)`, `Recall=TP/(TP+FN)`. FNs are hard to know without independent ground truth.
4. **No.** Dedup by `auditID` + stage or appropriate source identity while tracking raw ingestion count separately.
5. Cluster + authenticated principal + namespace + action/resource, adding target class when needed.
6. `auditID` usually differs per API request; grouping by it creates one group per request.
7. Event time is when the API/action occurred; ingest time is when the collector/SIEM received it. Late events can fall into the wrong window if unhandled.
8. App logs help find process causes; Pod Events/CRI/kubelet/cgroup metrics help; API audit finds API actors/changes if recorded; no source wholly replaces another.
9. Audit records the request opening the subresource, not automatically capturing every interactive command typed inside the session.
10. No. Kubernetes Events describe operational state; RoleBinding changes require API audit/RBAC/GitOps evidence.
11. RBAC privilege grants, PSA downgrades, creating privileged Pods outside exceptions, changing audit policies, or disabling sensors on critical zones.
12. Those two controls govern execution/admission; apps can still inadvertently print tokens/PII to stdout, which collectors distribute.
13. Separate duplicates from unique attempts, isolate the exact SA/namespace/action/maintenance, fold notifications, fix RBAC/app, keep the rule active for other actors, and use TTL exceptions.
14. Check collector heartbeats, queues/drops, parsers, sink auth, audit policies, a test record, query permissions, and ingestion delay.
15. It can store raw request/response object bodies containing Secret/token values, turning SIEM/archives into credential stores.
16. Yes. Apps might log tokens by mistake; readers of `pods/log` can read that output even without `get secrets`.
17. No. Low-entropy emails/IDs are vulnerable to dictionary attacks; keyed HMAC/tokenization still needs policy and protection of mappings/keys.
18. Treat as credential exposure, rotate/revoke, audit accesses/copies/archives/exports, restrict viewing, fix source/sink/alert templates, and add tests.
19. No. API actor/RoleBinding changes live in API audit/GitOps, not proven by app stderr.
20. PSA audit mode attaches annotations/violations via admission; you need a functioning audit policy/backend/sink and viewing permissions to obtain records.
21. No. Docker stdout is self-printed process text, whereas API audit is metadata recorded by the API server per audit policy.
22. No. 137 usually reflects SIGKILL, requiring checks of `OOMKilled`/`lastState`, cgroup/node/kubelet evidence.
23. Reduces credential/PII leakage, preserves access controls, and allows SIEM auditing of viewers.
24. Prevents exceptions from lasting forever; still requires approval, narrow scope, hit counts, owner, expiry reviews, and regression tests.
25. Pod UID + container ID/cgroup metadata from collector/kubelet, cluster/node provenance, and timestamps. Pod name/IP alone are weak.
26. If a source drops out, the detector goes silent even while risk remains; health alerts expose blind spots.

### 21.3. Open-Ended Scenario Exercise

An operations team submits the following report:

~~~text
Context: cluster payment-prod, namespace billing
03:00:00  GitOps rollout updated deployment image
03:00:10  Kubelet: Pod billing-api-... Ready
03:01:00  App logs: auth header accidentally printed in exception
03:02:00  Security alert: 75 denied Secret API requests
03:02:01  SIEM pipeline: one audit record replayed 50 times
03:03:00  Alert manager: broad silence on all namespace=billing
03:04:00  API audit: another principal patched a clusterrolebinding -> 200
03:05:00  Collector health: one Node has 7-minute lag
03:06:00  Dashboard: zero active security alerts
~~~

Respond with an incident note:

1. How many **unique API requests** were genuinely denied? What information is missing to compute the exact figure?
2. Which event at 03:04 does the broad silence risk hiding?
3. What does the HTTP 200 response on the RBAC patch prove, and what else must be checked to tell if privileges escalated?
4. At 03:06, can the situation be declared safe?
5. Which source represents an app privacy incident, and what actions are required beyond tuning?
6. Name 3 rule/pipeline changes that reduce noise **without** losing high-impact coverage.
7. Clearly separate observed/inferred/unknown and propose owners for each task.

**Guiding answer:** 75 alerts do not equal 75 API actions; `auditID`/stage and provenance are needed to deduplicate, and you cannot deduce the unique count solely from "one record replayed 50 times" without knowing whether the remaining records also duplicated. The broad silence risks hiding the `clusterrolebinding` change; inspect the audit diff/approval rather than automatically assuming maliciousness from HTTP 200. An empty dashboard under a broad silence and source lag represents **coverage uncertainty**, not safety. The app leaking an auth header requires credential rotation/privacy handling, not just detector edits. Options include grouping by actor+namespace, deduping `auditID`+stage, scoping silences narrowly with expiry, separating high-impact RBAC rules, and alerting on collector lag. App owners, SRE/log platform, and Security/IAM each require distinct tasks.

## 22. References and Extending Practice

### Kubernetes Audit, Events, and Container Logging

- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): CRI stdout/stderr, node-level logging, kubelet log access/rotation, and log collection.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit levels, stages, policy, log/webhook backends, request data sensitivity.
- [Kubernetes — Audit Configuration API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/): schema of `audit.k8s.io/v1` Policy/Event and fields.
- [Kubernetes — Event API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/): event metadata, reason, reporting source, and API characteristics.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): Pod logs, status, Events, and diagnostic layering.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): container states, restart policy, and Pod conditions.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `pods/log`, `pods/exec`, Secrets, and API resource permissions.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit and namespace policy labels.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): protecting containers and restricting hostPath/privileged.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): avoiding credential exposure via logs or mounted resources.
- [kubectl logs — Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/): timestamps, previous, tail, since, and container selection.

### Docker, Observability, and Detection Engineering

- [Docker — Container Logging](https://docs.docker.com/engine/logging/): Docker stdout/stderr, logging drivers, dual logging, and rotation.
- [Docker — Container logs CLI](https://docs.docker.com/reference/cli/docker/container/logs/): querying container logs by log driver.
- [Docker — System events CLI](https://docs.docker.com/reference/cli/docker/system/events/): lifecycle events, distinct from container output.
- [Docker — Daemon Logs](https://docs.docker.com/engine/daemon/logs/): Docker Engine service logs.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): event/observed timestamps, attributes, severity, trace linkage.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): consistent metadata naming for service/runtime/logs.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, deduplication, silences, and inhibition.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): rule configuration, `for` duration, and labels/annotations.
- [Falco — Runtime Security](https://falco.org/docs/): runtime behavioral detection model and sensor source caveats.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging security events, logging threats, sanitization, and data not to log.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle and response when credentials are exposed.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): logging management and operational processes.
- [jq — Manual](https://jqlang.org/manual/): JSONL parsing, filtering, grouping, and date conversion in labs.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): local clusters for testing PSA without affecting production.

### When Deploying on a Specific Platform

Before applying rules or commands from this lesson to a real environment:

1. Verify Kubernetes/CRI/Docker/log collector/SIEM versions and available fields. Managed cluster API audit configs and sinks may be controlled by the cloud provider.
2. Verify the **source**: what generates the event, how fields were normalized, and whether retention/rotation and ingestion loss are measured.
3. Review data protection laws, contractual retention, incident response policies, and organizational SIEM permissions. Never adopt a global retention duration solely from a lesson.
4. Write golden tests from sanitized incidents and synthetic negatives; never commit real tokens/PII to repositories.
5. Keep detection policies and security enforcement separated by role: admission/RBAC block behavior, alerts detect/clarify/respond, and log protection secures the observational data itself.

---

**Core takeaway:** Alert tuning is not "turning down noise at all costs." A strong runtime monitoring system needs **reliable data sources**, threat-model-driven rules, accurate identity dedup and grouping, risk-aligned thresholds/windows, owner-backed TTL exceptions, coverage-health alerts, and positive/negative regression tests. At the same time, **logs and notifications are sensitive data**: record only genuinely needed fields, omit unnecessary Secrets/tokens/PII, enforce RBAC, encrypt, and govern retention/exports. The optimal outcome is **fewer unnecessary notifications while still catching dangerous behavior and preserving evidence for response**, not a dashboard permanently reading zero.

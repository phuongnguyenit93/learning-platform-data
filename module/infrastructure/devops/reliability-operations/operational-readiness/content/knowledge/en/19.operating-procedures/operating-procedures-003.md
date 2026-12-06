# Providing Symptom- and Evidence-Based Diagnostic Steps

When a production service exhibits abnormal behavior, on-call engineers usually start from a symptom: request timeouts, rising error rates, growing queue backlogs, repeated pod restarts, or users failing to complete transactions. A symptom shows what is happening to the service; it does not prove the cause. If a runbook only lists generic commands or jumps straight to remediation actions, responders may miss the blast radius, lose evidence, or alter the system before understanding the problem.

A good diagnostic procedure guides the operator from a symptom to verifiable evidence, and then forms and tests hypotheses step by step. Each step must state what to observe, where to pull the data, which results support or refute the hypothesis, and when to escalate. The procedure must help responders assess impact, preserve investigative data, and select the next action based on evidence.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, providing symptom- and evidence-based diagnostic steps is part of operational handover. The module focuses on assessing production readiness from ownership, SLI/SLO, and system capacity to alerting, runbooks, and incident response; therefore, every diagnostic procedure must connect to the service owner, observability signals, impact criteria, and incident update practices. Operational Readiness Review (ORR) must confirm that on-call staff can use the runbook to reproduce a sound diagnostic path without relying on the author's memory.

## 1. Principles of Symptom-Based Diagnostics

### 1.1. Distinguishing Symptoms, Causes, and Actions

- **Symptom:** an observable manifestation, such as increased p95 latency, rising HTTP 5xx responses, or a group of users unable to log in.
- **Hypothesis:** an explanation that needs testing, such as database connection pool exhaustion or DNS lookup failure.
- **Evidence:** observable data with a clear source, timestamp, and scope, such as connection pool utilization reaching 100% at the same time request timeouts spiked.
- **Root cause:** a factor confirmed to have a causal relationship with the incident after appropriate investigation.
- **Action:** a diagnostic, mitigation, or remediation step chosen based on evidence and risk level.

Do not record "database error" merely because the application returns 500. Determine which requests are failing, at what time, whether the database accepts connections, whether queries are slow, and which services are also affected. While an incident is active, the root cause may remain unknown; clearly label open hypotheses instead of presenting speculation as fact.

### 1.2. Starting from User Impact and Service Objectives

Before inspecting individual pods or hosts, identify what users are experiencing and which service objectives are affected. For example:

- Unable to log in or place orders.
- Requests succeed but are slower than the SLO.
- A group of tenants or a region cannot access the service.
- Data appears stale or transaction states are inconsistent.
- Background tasks fail to complete before their deadline.

Symptoms must be evaluated against defined SLIs/SLOs. A 2% error rate may be critical for a payment API while carrying a different meaning for a non-essential reporting endpoint. Priority must be based on impact, scope, and service commitments.

### 1.3. Gathering Evidence Before Making Changes

When safe and appropriate, capture initial state before restarting, scaling, rolling back, or changing configuration. Remediation actions can destroy traces such as process memory, connection states, ephemeral pod logs, or queue states. In situations requiring immediate damage mitigation, prioritize service safety under incident command; document the reason and preserve whatever data can still be collected afterward.

### 1.4. One Step, One Question

Each diagnostic step should answer one clear question. For example:

| Question | Evidence to Look For |
|---|---|
| Is the issue currently happening? | SLI, alerts, request samples, and timestamps |
| What scope is affected? | Route, region, tenant group, version, and dependency |
| When did it start? | Timeline, deployment/config changes, and metric trends |
| Which layer is failing? | Trace spans, gateway status, application logs, network, and dependency signals |
| Are there signs of resource exhaustion? | CPU, memory, connections, queues, disk, and throttling |
| Is the hypothesis supported? | One or more independent signals sharing the same timestamp |

## 2. Classifying Symptoms and Impact Severity

### 2.1. Common Symptom Categories

| Category | Typical Symptoms | Initial Signals |
|---|---|---|
| Availability | Service unreachable, health checks failing | Uptime, success rate, probes, load balancer target health |
| Errors | HTTP 5xx, exceptions, or failed business operations | Error rate by route/version, exception category |
| Latency | Slow requests, timeouts, rising p95/p99 | Latency histogram, trace duration, queue wait |
| Saturation | CPU, memory, disk, threads, or connections exhausted | Resource utilization, throttling, pool usage, pressure |
| Dependency | Database, cache, broker, or external API failing | Dependency latency, connection errors, provider status |
| Data correctness | Missing, duplicated, skewed, or delayed data | Reconciliation, invariants, duplicate/conflict counts |
| Asynchronous work | Rising backlog, oldest message age, or DLQ growth | Queue depth, consumer lag, retries, and processing rate |
| Security/access | Abnormal logins, permission denied, or secret exposure | IAM audits, authentication events, security alerts |
| Capacity trend | Load growth exceeding forecasts, exhausted quotas | Traffic trends, headroom, quotas, and saturation forecasts |

### 2.2. Assessing Severity and Scope

Record at minimum:

- Affected service, environment, region/zone, and components.
- Affected user groups, tenants, or business flows.
- Failure rate of requests/transactions and estimated volume.
- Start time, trajectory, and duration.
- Violated or at-risk SLIs/SLOs.
- Any impact on data, security, finances, or external obligations.
- Whether a safe workaround exists for users or support teams.

Do not extrapolate a single failing request into a service-wide outage. Equally, do not underestimate an incident just because the aggregate error rate is small if an important user group is completely blocked.

### 2.3. Prioritizing Diagnostics

Prioritize questions that quickly determine severity and prevent escalating damage: Is the service still serving traffic? Is there a risk of data loss? Is an active security incident underway? Is the issue propagating to other dependencies? Only then dive into a specific component or single request.

If there is a risk of data loss, unauthorized access, or spreading impact, trigger the corresponding incident/security procedure immediately. Do not wait to finish the entire diagnostic tree before notifying accountable owners.

## 3. Preparing Verifiable Evidence

### 3.1. Metrics

Metrics show trends and rates of change over time. Commonly needed signals include:

- Request rate, success/error rate, and p50/p95/p99 latency.
- CPU, memory, disk, network, and thread pool saturation.
- Connection pool usage, queue wait, and timeout counts.
- Queue depth, oldest message age, consumer lag, and DLQ counts.
- Dependency latency/error rate and retry rate.
- SLI/SLO burn rate or error budget consumption.

When comparing, use matching time windows and resolutions. Inspect the pre-incident baseline, start time, and post-change progression. A single instantaneous value is rarely sufficient to establish a cause.

### 3.2. Logs

Logs provide detailed event records. Search by timestamp, service, version, severity, error code, and correlation ID. Prefer structured messages and standardized error codes.

Before copying logs into tickets or sharing them, check for sensitive data. Do not include passwords, tokens, cookies, private keys, payment data, or unnecessary personal payloads in reports. Record the query or filters used and the search window so others can reproduce the findings.

### 3.3. Traces

Distributed traces help pinpoint which service or dependency consumes time. Inspect:

- Trace ID and correlated request/operation.
- Span duration and dependency call sequence.
- Error status, retries, and timeouts on each span.
- Queue publish/consume delays, if applicable.
- Differences between successful and failing requests.

Do not conclude a dependency is the root cause merely because its span is long. Check parent/child relationships, retries, connection acquisition, and wait times prior to invoking the dependency.

### 3.4. Events and Changes Near the Incident Time

Correlate the timeline with:

- Deployments, rollouts, rollbacks, and restarts.
- Config, feature flag, secret, or certificate rotations.
- IAM/policy, network rule, and DNS changes.
- Database migrations, index changes, or batch jobs.
- Traffic shifts, autoscaling, quotas, or provider maintenance.
- Changes in dependent systems or third-party providers.

A change near the incident time is a clue, not automatically the cause. Compare it against the affected components, versions, and scope.

### 3.5. Recording Sources and Evidence Reliability

Every key piece of evidence must include source, timestamp/timezone, scope, filters, and collector. Distinguish direct system data from the reporter's interpretation. If a dashboard uses sampling, aggregation, or has ingestion delay, note those limitations.

A simple evidence table:

| ID | Timestamp | Source | Observation | Scope | Current Interpretation |
|---|---|---|---|---|---|
| E1 | 10:05 UTC | API SLI dashboard | 5xx rose from 0.2% to 8% | `/orders` production | Confirms symptom |
| E2 | 10:06 UTC | Trace search | DB connection acquisition dominates latency | `order-api`, `region-a` | Supports pool/DB wait hypothesis |
| E3 | 10:07 UTC | Deployment events | New revision rolled out at 10:02 | `region-a` | Clue to correlate |

The values in the table are illustrative examples only. Actual incident reports must use timestamps and sources from the system under investigation.

## 4. Standard Diagnostic Procedure

### Step 1: Confirm the Symptom

Open the relevant SLI dashboard or query. Check whether the alert is actively firing, data is fresh, and metric scope matches the target service/environment. If the alert is no longer firing, determine whether the issue recovered or the signal dropped.

**Output to record:** symptom, timestamp, relevant SLI, current value, and baseline.

### Step 2: Determine Blast Radius

Slice by route, region, tenant group, deployment version, request type, and dependency. Check whether a single component or partition is isolatedly affected.

**Output to record:** affected components/user groups, healthy components, and undetermined scope.

### Step 3: Build a Timeline

Correlate when the symptom began with deployments, configs, traffic shifts, provider events, and maintenance. Pick one standard clock and convert all timezones consistently.

**Output to record:** estimated start time, nearby changes, and degree of correlation.

### Step 4: Check High-Level Signals

Observe availability, errors, latency, and saturation. If multiple signals changed together, determine the order in which they appeared. For instance, CPU rising before latency suggests saturation; latency rising before CPU points toward dependency waits or queueing.

**Output to record:** abnormal signals, normal signals, and missing data.

### Step 5: Trace a Representative Request or Task

Select a sanitized request/operation. Use traces to measure time spent across gateway, application, database, broker, and dependencies. Compare against a successful request of the same type if available.

**Output to record:** slow/failing spans or steps, retries, timeouts, and involved dependencies.

### Step 6: Formulate a Testable Hypothesis

Write the hypothesis in the form: "If the cause is X, we expect to observe Y in source Z over time window T." Every hypothesis needs a check that distinguishes it from other possibilities.

Example: "If the connection pool is exhausted, active connections will be near max, pending acquisitions will rise, and traces will show connection wait time."

### Step 7: Test the Hypothesis with Independent Data

Check metrics, logs, traces, or events from another source. A hypothesis is supported when multiple signals agree and no strong evidence contradicts it. If results do not match, lower confidence and move to another hypothesis.

### Step 8: Choose Action or Escalate

Distinguish observation steps, mitigation steps, and state-changing steps. Risky actions require owner/Incident Commander approval per the runbook. If evidence is insufficient, actions exceed authorization, or there is risk of worsening the situation, stop and escalate.

### Step 9: Verify Outcomes

After taking action, re-measure the same SLIs and scope, check business flows, dependencies, and data. An alert turning green does not prove the incident is over if queue backlogs, data mismatches, or retries are still climbing.

### Step 10: Document and Hand Off

Record the timeline, evidence IDs, tested hypotheses, outcomes, actions, decision makers, and open tasks. At shift handoff, the incoming responder must know current symptoms, scope, what has been ruled out, and next steps.

## 5. Diagnostics by Symptom Category

### 5.1. Reduced Availability or Service Unreachable

**Symptoms:** failing health checks, targets removed from load balancers, connection refused, or users unable to connect.

**Diagnostic steps:**

1. Check service-level success rate and probes from multiple locations.
2. Determine whether failures occur at DNS, TLS, gateway, load balancer, or application.
3. Check target health, replica/pod readiness, and deployment state.
4. Correlate restarts, crashes, OOMs, node pressure, and recent rollouts.
5. Check required dependencies and network paths.

**Required evidence:** probe results, DNS/TLS errors, gateway status, target health, pod/process state, restart reasons, and application startup logs.

**Escalate when:** multiple regions/zones lose access simultaneously, data loss is possible, the control plane is unavailable, or fault boundaries cannot be determined.

### 5.2. Increasing Error Rate

**Symptoms:** rising HTTP 5xx responses, exceptions, or failed business operations.

**Diagnostic steps:**

1. Break down errors by route, status class, service version, and dependency.
2. Determine whether errors affect all requests or only specific payloads/operations.
3. Look up error codes and exception categories within the same time window.
4. Use traces to determine whether errors originate in the current service or a dependency.
5. Correlate deployment/config/schema changes and retry patterns.

**Required evidence:** error rate by route/version, sample traces, error categories, dependency responses, and change timeline.

**Escalate when:** errors affect financial transactions/critical data, security indicators appear, or error budget burn exceeds incident thresholds.

### 5.3. Increasing Latency or Timeouts

**Symptoms:** rising p95/p99, request timeouts, or long queue wait times.

**Diagnostic steps:**

1. Confirm whether latency is end-to-end or isolated to a single span.
2. Compare p50, p95, and p99 to see if all traffic is slow or only tail latency.
3. Check wait times on threads, connection pools, locks, and queues.
4. Analyze traces to identify which dependency or internal step consumes time.
5. Check retry amplification, request sizes, and traffic mix.

**Required evidence:** histograms, trace waterfalls, pool wait times, queue ages, timeout counts, and dependency latency.

**Escalate when:** latency risks widespread SLO breaches, queued requests cause saturation, or cascading timeouts threaten stability.

### 5.4. Saturation or Resource Exhaustion

**Symptoms:** CPU throttling, memory pressure, OOMs, full disks, or exhausted connection/thread pools.

**Diagnostic steps:**

1. Inspect utilization alongside limits/requests and historical growth.
2. Identify which workloads or processes consume the resources.
3. Correlate traffic, batch jobs, GC, memory allocation, and restarts.
4. Check disk/inodes, file descriptors, connections, and queues.
5. Determine whether the bottleneck is on one instance, one node, or the whole service.

**Required evidence:** resource metrics, container/process state, OOM/restart events, GC or runtime metrics, and workload changes.

**Escalate when:** nodes/control planes become unstable, disk exhaustion risks data corruption, or capacity cannot sustain essential workloads.

### 5.5. Dependency Failures

**Symptoms:** a dependent service returns errors, responds slowly, or cannot be reached.

**Diagnostic steps:**

1. Identify the exact dependency from traces or client errors.
2. Compare errors across multiple callers to distinguish local from widespread issues.
3. Check DNS, routing, TLS/certificates, authentication, and connection pools.
4. Check provider status, quotas, rate limits, and maintenance events.
5. Verify whether retries, circuit breakers, and fallbacks operate as designed.

**Required evidence:** dependency spans, connection errors, provider status, certificate expiry, quota/429 responses, and circuit breaker states.

**Escalate when:** the dependency is a system of record or handles payments/identity, data inconsistency is possible, or vendor coordination is required.

### 5.6. Queue Backlogs or Delayed Background Work

**Symptoms:** rising queue depth/consumer lag, oldest message age exceeding targets, growing DLQs.

**Diagnostic steps:**

1. Compare publish rate against processing rate.
2. Check oldest eligible message age and distribution across partitions/queues.
3. Check consumer counts, worker health, concurrency, and restarts.
4. Classify retries, poison messages, throttling, and dependency waits.
5. Check for hot ordering keys or a stuck partition.

**Required evidence:** queue depth, lag, age, publish/consume rates, retry/DLQ counts, and consumer logs.

**Escalate when:** tasks miss deadlines, transactions are dropped, backlogs cannot drain within allowed windows, or redriving could cause duplicate side effects.

### 5.7. Data Skew or Inconsistency

**Symptoms:** mismatches across systems, duplicated/missing records, or invalid business states.

**Diagnostic steps:**

1. Identify the system of record and affected time range/partitions.
2. Inspect operation IDs, event IDs, versions, retries, and checkpoints.
3. Compare counts, key sets, aggregates, and business invariants.
4. Check event outboxes, consumer lag, dead letters, and external side effects.
5. Determine which operations committed and which outcomes are unknown.

**Required evidence:** reconciliation reports, audit trails, source/target references, versions, and message processing states.

**Escalate when:** financial transactions are involved, data loss occurred, changes are irreversible, or business owner compensation decisions are required.

## 6. Hypothesis and Verification Matrix

Runbooks can pre-define common hypotheses so responders do not start from scratch. The table below is a guide; final conclusions must rely on actual data.

| Hypothesis | Supporting Signals | Refuting Signals | Next Check |
|---|---|---|---|
| Connection pool exhausted | Active near max, rising pending acquisitions, traces waiting for connections | Pool has plenty of free slots and fast acquisition | Check for leaks, query duration, and concurrency |
| Slow database | Query latency/lock waits rising across multiple callers | Only one route fails, DB metrics normal | Inspect query fingerprints, locks, and database events |
| Deployment regression | Errors concentrated on new revision, began after rollout | Old and new revisions fail identically | Compare configs, traffic splits, and application errors |
| DNS/TLS issue | Lookup/handshake failures, multiple services sharing dependency fail | Connections to other endpoints work normally | Check resolvers, certificate chains, and network paths |
| Under-provisioned queue consumers | Publish rate > consume rate, worker saturation | Consumers healthy with sufficient processing rate | Check partition skew, dependency latency, and worker counts |
| Poison message | One message/partition retries repeatedly, DLQ grows | Errors distributed evenly across all messages | Check error categories and sanitized message schemas |
| Memory leak or pressure | Memory climbs over time, repeated OOM/restarts | Memory flat and errors occur only when dependency slows | Inspect heap/runtime profiles via approved procedure |
| Quota/rate limit | 429/throttling or quota exhaustion at matching timestamp | Provider reports no throttling, usage below quota | Check quota scope, bursts, and client retries |

A hypothesis may be partially true. For instance, slow database responses might be a consequence of an application retry storm. Trace event sequences over time to separate initial triggers from amplifying factors.

## 7. Initial Diagnostic Decision Tree

```mermaid
flowchart TD
    A[Receive symptom or alert] --> B{Is production impact ongoing?}
    B -- Unclear --> C[Verify SLI, probes, and timestamps]
    C --> B
    B -- Yes --> D{Risk of data loss or security incident?}
    D -- Yes --> E[Activate incident/security lead and preserve evidence]
    D -- No --> F[Determine scope: route, region, version, tenant]
    E --> F
    F --> G{Availability, errors, latency, or saturation?}
    G -- Availability --> H[Check DNS, TLS, gateway, targets, and processes]
    G -- Errors --> I[Classify status/exceptions and trace requests]
    G -- Latency --> J[Analyze spans, queue waits, pools, and dependencies]
    G -- Saturation --> K[Check CPU, memory, disk, connections, and capacity]
    G -- Queue/data --> L[Check lag, retries, DLQs, and reconciliation]
    H --> M[Formulate hypothesis]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N{Sufficient evidence and action in runbook?}
    N -- Yes --> O[Execute with controls and verify SLI]
    N -- No --> P[Gather more evidence or escalate]
    O --> Q[Record timeline, outcome, and hand off]
    P --> Q
```

## 8. Safe Diagnostic Command Examples

The commands below are read-only examples. Replace placeholders with actual namespaces, pods, services, or time windows. Run only in authorized environments with granted permissions. Output may contain sensitive data; inspect before sharing. Do not run state-changing commands merely because a runbook includes examples.

### 8.1. Kubernetes

```bash
# View pods and overall status in the specified namespace
kubectl get pods -n <namespace> -o wide

# Inspect pod events for restarts, scheduling, or probe failures
kubectl describe pod <pod-name> -n <namespace>

# View recent logs; bound time window and line count
kubectl logs <pod-name> -n <namespace> --since=15m --tail=300

# View resource utilization if the metrics API is enabled
kubectl top pods -n <namespace>

# View latest events in the namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

If a pod has restarted, check previous container logs when needed and authorized. Do not dump full secrets, environment variables, or volumes containing sensitive data for routine diagnostics.

### 8.2. Linux/systemd

```bash
# Service status
systemctl status <service-name>

# Logs within a defined time window
journalctl -u <service-name> --since "15 minutes ago" --no-pager

# Filesystem disk space
df -h

# Inode usage
df -i

# Open socket summary (read-only)
ss -s
```

Commands may reveal hostnames, paths, or internal identifiers. Keep output inside approved operational channels and share only what is necessary.

### 8.3. HTTP Endpoints

```bash
# Measure response time without printing the body to the terminal
curl -sS -o /dev/null \
  -w 'http_code=%{http_code} total_seconds=%{time_total}\n' \
  https://<approved-health-endpoint>
```

Check only approved endpoints. Do not send test requests to endpoints that create transactions or trigger side effects. If authentication is required, use an organization-approved secure credential mechanism; do not place tokens directly into command history.

### 8.4. Database

```sql
-- Read-only aggregation query example; adjust to actual schema and permissions.
SELECT status, COUNT(*) AS record_count
FROM <approved_read_view>
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY status
ORDER BY record_count DESC;
```

Prefer read replicas or operational views when appropriate. Specify time ranges and limit data; avoid full table scans on hot tables during an incident. Do not run `UPDATE`/`DELETE` or modify data during diagnostic steps.

## 9. Layer-by-Layer Request Analysis

A production request traverses multiple layers. Diagnostic procedures should follow the path in order, though you can start at the layer showing the strongest evidence.

| Layer | Question | Typical Evidence |
|---|---|---|
| Client | Is only one client failing or many users? | Client errors, region, SDK/version, and request timing |
| DNS | Does the domain resolve accurately and consistently? | Lookup results, resolver errors, TTL, and DNS changes |
| Network | Are there routing issues, packet loss, or connection resets? | Network telemetry, flow logs, and connection metrics |
| TLS/Identity | Are handshakes, certificates, or authentication failing? | TLS errors, certificate expiry, auth status, and IAM audits |
| Gateway/Ingress | Do requests reach the backend and the right target? | Filtered access logs, upstream status, target health |
| Application | Is a route, thread, runtime, or code path failing? | Application metrics, error categories, traces, and deployments |
| Data layer | Are queries, locks, pools, or replication experiencing issues? | DB metrics, query fingerprints, lock waits, and replica lag |
| Messaging | Are publish/consume, ordering, or retries failing? | Queue lag, message age, retries/DLQ, and consumer state |
| External dependency | Is an external provider, quota, or API abnormal? | Dependency traces, provider status, and rate-limit responses |

If traces show requests stopping before reaching the application, do not start by restarting application workers. If the gateway returns 502 while the application sees no corresponding requests, inspect gateway-to-backend connectivity before concluding there is a code bug.

## 10. Preserving and Sharing Evidence

### 10.1. Unified Timeline

Record milestones: alert fired, user reports, deployment/config changes, mitigation actions, recovery, and verification. Use UTC or explicitly label timezones; do not mix timestamps from different sources without conversion.

### 10.2. Correlation IDs and Sensitive Data

Correlation IDs, trace IDs, and request IDs connect logs with traces. However, never use tokens, session cookies, email addresses, or direct PII as correlation keys. If a business identifier is needed, use a protected reference per data policy.

### 10.3. Preserving Evidence

For severe or security-related incidents, follow incident/security lead instructions on snapshots, log exports, audits, and chain of custody. Do not alter originals or delete data just to make dashboards look clean. Record who collected the evidence, when, from which source, and where it is stored.

### 10.4. Need-to-Know Sharing

Tickets and incident channels should contain conclusions, evidence references, queries/filters, and sanitized excerpts. Do not paste full logs, database rows, or customer payloads into wide-audience channels. Ensure recipients have proper access to the underlying evidence source if deeper review is needed.

## 11. When to Stop and Escalate

Escalate according to the runbook or incident command when:

- Impact crosses service boundaries or affects multiple regions/tenants.
- There is risk of data loss, transaction skew, or business invariant violations.
- Signs of unauthorized access, credential exposure, or unauthorized audit changes appear.
- Special permissions, destructive operations, or undocumented changes are required.
- Evidence is insufficient to choose a safe action.
- A dependency or vendor requires coordination beyond the on-call team's authority.
- SLI/SLO burn rate or outage duration exceeds escalation thresholds.
- Experimental actions could widen blast radius or destroy evidence.

When escalating, provide symptoms, scope, timeline, evidence, hypotheses tested, outcomes, and the decision needed. Do not simply send "service is down, please help."

## 12. Practical Example: Order API 5xx and Latency Spike

Suppose dashboards show Order API HTTP 5xx rising from a 0.2% baseline to 7%, and p95 latency climbing from 250 ms to 2.4 seconds in `region-a`. `region-b` remains largely normal. The alert fired at 10:05 UTC; a new rollout completed at 10:02 UTC.

### 12.1. Confirm and Scope

On-call checks SLIs by region and route. Errors concentrate on `POST /orders` in `region-a`; `GET /orders` and `region-b` are near normal. This narrows scope to the write path in one region, though it does not yet prove the rollout is the cause.

### 12.2. Trace Requests

Traces of failing requests show most time spent acquiring a database connection; subsequent query spans are very short. Metrics show active connections near the limit, rising pending acquisitions, and timeouts occurring simultaneously. This evidence supports the hypothesis of connection pool exhaustion or long-held connections.

### 12.3. Correlate Changes

The deployment diff shows the new revision added a code branch calling the database inside a longer transaction. However, connection counts, transaction duration, and lock waits must be checked to distinguish a pool leak, long transactions, or database slowdown.

### 12.4. Test the Hypothesis

The responder compares old and new revisions, inspecting connection acquisition time, active/idle/pending counts, and transaction duration. If only the new revision shows high pending acquisitions while database query latency is normal, the code change hypothesis is strengthened. If all revisions slow down and database lock waits rise, investigation must expand to the database.

### 12.5. Act and Verify

The Incident Commander and service owner decide on mitigation per the deployment runbook. Afterward, the responder monitors the same SLIs by region/route, connection pool metrics, error rate, and p95/p99. They also verify successful requests, order states, and downstream queues/events to confirm no missing or duplicate transactions occurred.

### 12.6. Hand Off

The incident update clearly states: symptoms, scope, timeline, evidence E1–E3, supported hypothesis, actions taken, SLI results, and remaining investigation items. Close the incident only once the service remains stable for the required observation window, data is verified, and owners accept remaining follow-ups.

## 13. Symptom-Based Diagnostic Runbook Template

The template below standardizes a diagnostic branch. Replace placeholders with service data and verify every command before production use.

```yaml
diagnostic_runbook:
  id: <runbook-id>
  service: <service-name>
  symptom: <observable-symptom>
  severity_guidance: <impact-based-guidance>
  owner: <service-owner>
  signals:
    sli: <dashboard-or-query>
    alerts: <alert-rules>
    baseline_window: <comparison-window>
  scope_checks:
    - <route-region-version-tenant-scope>
  evidence_steps:
    - id: E1
      question: <what-this-step-proves>
      source: <metric-log-trace-event>
      query_or_command: <approved-read-only-reference>
      expected_observation: <supporting-or-refuting-signal>
      interpretation: <how-to-interpret-result>
  hypotheses:
    - name: <hypothesis>
      supporting_evidence: <evidence-ids>
      refuting_evidence: <evidence-ids>
      next_check: <next-step>
  stop_conditions:
    - <data-loss-security-or-blast-radius-condition>
  escalation:
    role: <incident-commander-or-domain-owner>
    when: <threshold-or-condition>
  verification:
    sli_recovery: <success-and-latency-criteria>
    business_invariant: <post-check>
  handoff:
    required_fields: [timeline, scope, evidence, hypotheses, actions, open_questions]
```

A complete runbook should include direct links to dashboards, verified queries, and appropriate contacts/ownership. Do not place secrets, passwords, or sensitive production data inside the runbook file.

## 14. Evidence for Operational Readiness Review

| Item | Evidence to Prepare | Verification Method |
|---|---|---|
| Symptom catalog | List of critical symptoms per service | Pick a symptom and locate the matching runbook branch |
| SLI/SLO | Dashboards, alerts, baselines, and escalation thresholds | Drill alerts and confirm scope/impact |
| Evidence sources | Metrics, logs, traces, events, and change history | Verify on-call access and query execution |
| Diagnostic steps | Questions, data sources, expected results, and interpretations | Another responder executes without author guidance |
| Hypothesis testing | Hypothesis matrix with supporting/refuting evidence | Tabletop with at least two causes showing similar symptoms |
| Safe commands | Reviewed read-only commands, scope, and output handling | Test in a representative environment and verify zero side effects |
| Escalation | Roles, contact paths, stop conditions, and severity mapping | Simulate escalation and inspect handoff information |
| Evidence handling | Redaction rules, retention, access, and incident evidence | Check sample reports contain no secrets or sensitive payloads |
| Recovery verification | SLI recovery, business invariants, and dependency checks | Rehearse after a mitigation action |
| Ownership | Service owner, runbook owner, and review schedule | Confirm primary and backup owners |

### 14.1. Readiness Criteria

Diagnostic procedures may be considered ready when:

- Critical symptoms and impact levels are defined.
- Every branch specifies questions, evidence sources, and result interpretations.
- Scope and timeline steps precede root-cause conclusions.
- Metrics, logs, traces, and change events are sufficient to test primary hypotheses.
- Diagnostic commands are reviewed, explicitly scoped, and produce no unintended side effects.
- Stop conditions and escalation paths exist for data/security/blast-radius risks.
- Evidence includes source, timestamp, scope, and sensitive-data handling.
- Post-action verification criteria rely on SLIs and business invariants.
- Another responder can follow the runbook in a tabletop or drill.
- The runbook has an owner, version, and review schedule.

If a runbook only lists commands without stating what results to look for or what to do next when results differ from expectations, the procedure is not ready for independent handover.

## 15. Pre-Handover Checklist

### Content and Scope

- [ ] Symptoms are described using observable manifestations.
- [ ] Guidance exists for assessing user impact and SLI/SLO.
- [ ] Methods exist to slice by route, region, version, and dependency.
- [ ] Timeframes and baselines are provided for comparison.

### Evidence and Hypotheses

- [ ] Links point to metrics, logs, traces, events, and change history.
- [ ] Every step states the question, data source, and interpretation.
- [ ] Common hypotheses include supporting/refuting evidence.
- [ ] Caveats cover sampling, ingestion delay, and observability limits.
- [ ] Evidence captures source, timestamp, scope, and correlation references.

### Safety and Escalation

- [ ] Commands are reviewed and read-only when used for diagnosis.
- [ ] Sharing secrets or sensitive payloads is not required.
- [ ] Stop conditions cover data loss, security, and blast radius.
- [ ] Roles/contacts and required handoff details are specified for escalation.
- [ ] State-changing actions are separated from observation steps and follow approval policies.

### Verification and Governance

- [ ] Recovery criteria cover SLIs/SLOs and business invariants.
- [ ] Templates exist for timelines, incident updates, and handoffs.
- [ ] Owner, version, and review schedule are defined.
- [ ] Rehearsed by someone other than the author.
- [ ] ORR evidence and follow-ups are stored in an approved location.

## 16. Common Mistakes

**Treating an alert as the cause.** An alert only indicates a signal crossed a condition. Confirm symptoms, scope, and evidence before concluding.

**Looking at only one dashboard or one point in time.** Data may be delayed, aggregated, or reflect a single region. Compare baselines, multiple sources, and matching time windows.

**Restarting before collecting evidence.** Restarts can wipe process state or ephemeral logs. Collect safe evidence first unless doing so delays critical mitigation.

**Jumping to root cause too early.** A change near the incident start may be coincidental. Form hypotheses and test them with independent signals.

**Running commands with unknown impact.** Commands can alter resources, delete data, or increase load. Classify read-only vs. state-changing commands and review them before adding to runbooks.

**Collecting excessive logs.** Payloads or credentials can accidentally be copied into tickets. Use filters, correlation IDs, and redaction.

**Ignoring user scope.** Low aggregate error rates can mask a total outage for a single tenant or region. Slice by meaningful groups with controlled cardinality.

**Not verifying after remediation.** A green alert does not prove data and downstream systems are consistent. Check SLIs, business flows, queues, and reconciliation.

**Handing off with "checked."** The incoming responder cannot tell what was tested or what remains unknown. Record evidence, hypotheses, results, and open questions.

## 17. Maintaining Diagnostic Procedure Quality

Runbooks must be updated when architecture, SLIs/SLOs, dashboards, alerts, dependencies, access permissions, or operational tools change. After each incident, review which steps helped, which lacked data, which commands were outdated, and which hypotheses were missed. Update based on evidence and re-test with another responder.

Periodically drill high-impact symptoms: availability loss, latency spikes, dependency outages, queue backlogs, data inconsistencies, and security/access issues. Tabletops should reveal partial evidence over time so responders must choose diagnostic checks, interpret results, and decide when to escalate.

The service owner is responsible for defining impact and SLI/SLO criteria; developers maintain telemetry and component knowledge; platform/observability owners ensure dashboards, logs, traces, and access permissions; operations teams maintain runbooks and handoff practices; the Incident Commander coordinates when incident thresholds are crossed. These roles must be recorded in the service profile so responders know who holds decision authority.

A good diagnostic procedure enables operators to answer: what is happening, who is affected, which evidence supports the assessment, which hypotheses have been ruled out, what is the next safe action, and who needs to be involved. When each step has a clear purpose, data source, and interpretation criterion, incident handling becomes consistent, auditable, and cleanly handoff-ready across shifts.

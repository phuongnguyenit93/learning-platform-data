# Security Signals in Metrics: Observing Security Risk Without Creating New Attack Surface

## 1. Opening Scenario: Alerts Spike, Yet You Do Not Know Whether the System Is Safer or in Danger

A multi-tenant SaaS receives 10,000 login requests in 5 minutes. The dashboard shows:

~~~text
auth_login_failed_total rising rapidly
HTTP 403 up 400%
API latency nearly unchanged
CPU and memory still normal
~~~

The operations team might conclude the system is under a brute-force attack. Yet other hypotheses exist: a buggy mobile app release sending expired tokens, a misconfigured SSO setup for one tenant, a newly enabled WAF rule, or an actual bot probing accounts. **A single metric cannot reliably distinguish these cases.**

Conversely, if an attacker exploits a BOLA flaw to read another tenant's records and the API still returns `200 OK` with low latency, the CPU/latency dashboard may look completely "green." The system **looks healthy from an SRE standpoint while failing its security objectives**.

**Security signals in metrics** means turning events and states tied to **security invariants** into aggregated measurements with clear semantics, proper protection, and enough power to detect deviations so teams can observe, investigate, and respond.

In this lesson, a "signal" does not mean any arbitrary number on a dashboard. A useful signal must answer:

1. **Which invariant or risk does it reflect?**
2. **Who or what component emits the measurement; is it trustworthy?**
3. **What do spikes, drops, zero values, or disappearance mean?**
4. **Are logs, traces, audits, or business states needed to interpret it?**
5. **If a threshold is crossed, who receives the alert and what do they do?**
6. **Could the signal accidentally expose PII, tenant information, or credentials?**

This lesson belongs to the **Observability** chapter in the **Secure Design Principles** module, service code `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module objective is applying **least privilege, secure by default, defense in depth, fail-secure error handling**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment. `SPECIAL_NOTE` was provided empty; there are no additional academic constraints.

### Learning Objectives

After this lesson, learners can:

- Distinguish **security metrics, logs, traces, audit evidence, alerts, and detections**.
- Derive metrics from **threat models, security invariants, and enforcement points** rather than counting generic HTTP errors.
- Select appropriate **counters, gauges, histograms**, labels, and aggregations for login, authorization, tenant isolation, KMS, egress, and configuration-change signals.
- Design metrics that never turn **emails, tokens, IPs, user IDs, document IDs, or sensitive tenant IDs** into high-cardinality labels.
- Configure alerts with baselines/denominators, sustained durations, thresholds, and actionable runbooks, recognizing when a number is **insufficient evidence**.
- Protect the telemetry pipeline from data loss, tampering, untrusted sources, and failure modes that blind visibility.
- Test **positive signals, negative signals, silent failures, alert routing, and privacy** under contention/incident conditions.

## 2. How Security Observability Differs from Performance Observability

Observability is commonly introduced through **metrics, logs, and traces**. All three remain important, but security adds **trust-boundary semantics, policy context, and action outcomes**.

| Data Type | Questions It Can Answer | What Must Not Be Assumed |
|---|---|---|
| **Metric** | How many times, at what rate, what trend, what latency? | Who the attacker definitely is; what an individual request did |
| **Log** | Which event occurred, with which allowed parameters and outcomes? | That logs are completely truthful or tamper-proof |
| **Trace** | Which services and dependencies did a request traverse? | That all requests were sampled or every span is safe |
| **Audit record** | How was an accountable action (actor/action/resource/result) recorded? | That audits are complete, immutable, or non-repudiable unless designed so |
| **Alert** | A rule or detection judged a signal worthy of attention | That it is definitely an attack or confirmed incident |
| **Incident evidence** | Which sources corroborate a conclusion? | That one aggregate metric suffices to attribute individual responsibility |

Metrics excel at **spotting trends and choosing where to investigate**; audits/logs are usually needed to **reconstruct accountable actions**. Never replace role-change audit records with a `role_grant_total++` counter.

### 2.1. System Correctness Is More Than HTTP 2xx

An API returning `200` for a cross-tenant read query is a **security failure** regardless of good latency. Metrics need visibility into decision points:

~~~text
request authenticated?
  -> actor identified?
  -> tenant/resource lookup scoped properly?
  -> action policy ALLOW/DENY?
  -> data projection accurate?
  -> mutation actually COMMITTED?
  -> external side effect sent to right recipient?
~~~

Not every question requires a public per-resource metric. Seek **useful aggregated outcomes** at enforcement points and keep **detailed context in access-controlled audits/logs**.

### 2.2. Metrics Only Measure What Is Instrumented

If a legacy endpoint bypasses authorization middleware, `authorization_denied_total` may **drop to 0**, looking like good news while the system is being bypassed. Security observability must therefore track **coverage**:

- Which paths **must invoke policy**?
- Which paths emit no signals?
- Can the system detect **absence of instrumentation**?
- When the app fails open, does the deny counter fall or rise?
- If an attacker compromises a service, can that service stop emitting metrics?

**No alerts does not mean no attacks.** A system can go silent because the pipeline broke, a rule is wrong, or a control was bypassed.

## 3. From Threat Models and Security Invariants to Signals

Before building dashboards, list high-consequence security decisions.

### 3.1. Reasoning Chain

~~~mermaid
flowchart TD
    A["Security objective / trust boundary"] --> B["Threat scenario and invariant"]
    B --> C["Enforcement point"]
    C --> D["Observable event / state"]
    D --> E["Metric definition + labels"]
    E --> F["Baseline / alert rule"]
    F --> G["Triage / runbook"]
    G --> H["Evidence review and response"]
    H --> I["Test + improve detection"]
~~~

Example:

~~~text
Objective:
  Tenant A must not read Tenant B data.

Threat:
  BOLA, missing tenant predicate, or worker routing to wrong account.

Invariant:
  Every read/export verifies owner/grant and exact tenant scope.

Enforcement point:
  Resource authorization decision + scoped repository query.

Metric:
  security_policy_decisions_total{
    action_class="read",
    resource_class="customer",
    decision="deny",
    reason_class="cross_scope"
  }

Interpretation:
  A sudden spike may indicate probing or a client sending wrong IDs.
  Dropping to 0 may mean strong protection, zero traffic,
  or bypassed middleware -> requires coverage signal.

Runbook:
  Check releases, request volume, policy coverage,
  safe audits/traces, and cross-tenant negative tests.
~~~

**Note:** a deny metric proves **policy denied some requests**, not that all requests passed through policy or that no improper allows occurred.

### 3.2. Translating Invariants into Signals

| Invariant | Events or States to Measure | Alerts to Consider |
|---|---|---|
| Prevent brute force beyond threshold | Login failures by class, rate limits applied | Failure rate / credential abuse rising after ruling out deploy bugs |
| Every action must be authorized | Policy decisions + enforcement coverage | Coverage drop or policy errors causing fail-open |
| No cross-tenant access | Scope denies, cross-scope policy tests, routing anomalies | Rising cross-scope attempts, target account mismatches |
| Never send secrets off-policy | Egress denies, destination classes, outbound contract failures | SSRF-like egress attempts or egress drift |
| KMS failure must not store plaintext | Encryption failures, rejected writes, unencrypted-artifact checks | Any confirmed plaintext fallback is high severity |
| No unapproved admin roles | Privileged actions attempted/committed/denied + approval integrity | Grants outside maintenance/approval policy |
| Never skip mandatory audits | Audit outbox lag, gaps, coverage | Missing committed audits or silent pipeline |
| Limit API abuse | Quota/rate-limiter decisions + ratios | Threshold exceeding per-operation baseline |
| Never run unapproved images/artifacts | Attestation verification pass/fail, deployment policies | Bypasses or signature failures |
| Recover securely | Backup validation, restore drills, key availability | Overdue missing backup/restore evidence |

### 3.3. Not Every Invariant Is Measured Directly by Metrics

"Never lose plaintext customer data" cannot be proven by a counter `data_leak_total=0` without comprehensive leak detection across all paths. Some invariants require:

- **Preventive enforcement:** policies, schemas, encryption, constraints.
- **Control effectiveness tests:** synthetic probes, negative tests in authorized environments.
- **Metrics:** denied attempts, config state, errors, missing coverage.
- **Evidence:** audits/logs/provider outcomes and configuration checks.

Metrics are **supporting signals**, never absolute proof of unmeasured properties.

## 4. Threat Model of the Telemetry System

Telemetry can become an **attacker target**, not just a defensive tool.

### 4.1. Attacker Capabilities to Consider

1. Flood requests to inflate counters, causing alert fatigue or masking real attacks.
2. Inject arbitrary emails/URLs/IDs into metric labels to cause **cardinality explosion**.
3. Cause tokens, secrets, or PII to appear inside metrics/logs.
4. Call APIs via paths bypassing instrumented middleware.
5. Compromise a workload to stop emitting or falsify metrics.
6. Alter dashboards, recording rules, thresholds, or alert routes.
7. Steal collector/remote-write credentials to read data across all tenants.
8. Probe unauthenticated metrics endpoints to map topology, service names, or workload versions.
9. Exploit missing time/ordering sources to produce misleading conclusions.
10. Generate heavy legitimate traffic to dilute the success ratio of malicious activity.

### 4.2. Telemetry Assets to Protect

- **Integrity:** metrics/rules and signals cannot be arbitrarily altered.
- **Availability:** collection/querying/alerting withstands spikes or dependency failures.
- **Confidentiality:** labels, exemplars, logs, and dashboards never leak sensitive data.
- **Coverage:** critical endpoints/workers/enforcement points emit signals.
- **Provenance:** know which workload/region/build emitted the data.
- **Timeliness:** fast enough to intervene before or during incidents.
- **Accountability:** rule/suppression changes and dashboard access are audited.

A security dashboard can be weaponized if it places **any user-provided string into labels**, or lets unprivileged developers silence production alerts on their own.

### 4.3. Telemetry Trust Boundaries

~~~mermaid
flowchart LR
    U["Untrusted requests"] --> APP["Application + security enforcement"]
    APP --> SDK["Instrumented bounded metrics"]
    SDK --> AGENT["Collector / agent identity"]
    AGENT --> STORE[("Metric backend")]
    STORE --> RULE["Recording/alert rules"]
    RULE --> ONCALL["On-call triage"]
    APP --> AUD[("Protected audit / logs")]
    ONCALL --> AUD
    SEC["Security admin"] --> RULE
~~~

App-emitted counters are trustworthy regarding **what the app reports**, but not necessarily when the app is compromised or enforcement is bypassed. Independent audits and source-of-truth checks increase confidence; read/write policies are still required per branch.

## 5. Metric Types and Measurement Semantics

### 5.1. Counter

A **Counter** only increases during a process/series lifetime, resetting on restart. Well suited for counting events:

- `auth_attempts_total`
- `security_policy_decisions_total`
- `security_token_validation_failures_total`
- `security_egress_denied_total`
- `security_audit_delivery_failures_total`

**Never subtract two raw counter samples without handling resets.** In Prometheus-style systems, use `rate(...)` or `increase(...)` suited to window size and sample count. `denied_total=0` also does not prove zero denies if the exporter is down.

### 5.2. Gauge

A **Gauge** goes up or down with state:

- Active privileged sessions within an authorized scope.
- Pending audit/outbox jobs.
- Age of the latest audit checkpoint.
- Keys/certificates due for rotation by category.
- Control status, e.g., `security_policy_enforcement_enabled{control="object_authz"}` equal to 0/1 if sourced reliably.

Gauges require clear **units, scope, and meaning when a series disappears**. A missing series is not equivalent to 0.

### 5.3. Histogram

A **Histogram** captures distributions:

- `security_policy_decision_duration_seconds`
- `security_kms_operation_duration_seconds`
- `security_audit_delivery_duration_seconds`
- `security_authentication_step_up_duration_seconds`

Latency is not an intrusion indicator on its own, yet shows **controls under overload**, risking timeouts or tempting teams to enable fail-open. Always observe the **safe decision on timeout**, not latency alone.

### 5.4. Summaries and Other Types

Some telemetry systems offer summaries, exemplars, traces, and event-style metrics. Each has aggregation limits and costs. For instance, quantiles from multi-instance summaries usually **cannot be averaged across instances**, whereas histograms aggregate cleanly when buckets are well designed.

Choose types based on the exact question to answer rather than cramming everything into a single "security score."

### 5.5. Metric Contract

Each security metric should document at least:

~~~text
Metric name:
  security_policy_decisions_total

Type/unit:
  counter / decisions

Producer:
  policy enforcement wrapper (server-side)

Labels:
  service, action_class, resource_class, decision, reason_class

Dimensions deliberately excluded:
  user_id, tenant_id raw, email, token, document_id, URL, full IP

Event semantics:
  increment once when a policy decision is evaluated

Not counted:
  requests that bypass the policy wrapper

Coverage companion:
  security_policy_enforcement_coverage_ratio

Owner/runbook:
  IAM service team / link maintained with security team
~~~

**A metric without an owner, scope, limitations, and post-alert actions rarely delivers security value.**

## 6. Naming and Labels: Just Enough Semantics Without Cardinality Explosion

### 6.1. Design Rules

In Prometheus-style systems, use stable names reflecting units and type—e.g., `_total` for counters, `_seconds` for durations. Labels carry a **finite, controlled set of values**.

| Labels to Consider | Normalized Values | Why Useful |
|---|---|---|
| `service` | `auth-api`, `billing-api` | Scopes owner/service |
| `operation` | `login`, `token_refresh` | Distinguishes flows |
| `decision` | `allow`, `deny`, `error` | Shows enforcement outcome |
| `reason_class` | `invalid_credential`, `expired`, `policy_deny` | Triage without leaking raw values |
| `resource_class` | `invoice`, `customer` | Groups by object type |
| `environment` | `production`, `staging` | Separates test from prod metrics |
| `region_class` | Known region set | Investigates regional dependencies |
| `control` | `object_authz`, `audit_outbox` | Tracks coverage and control health |

### 6.2. Dangerous Labels

Avoid or scrutinize strictly:

- `user_id`, `email`, `phone`.
- `session_id`, `request_id`, `trace_id` as metric labels.
- `access_token`, JWTs, cookies, API keys.
- `resource_id`, `invoice_id`, `document_id`.
- `raw_url`, query strings, full paths containing IDs.
- Full `source_ip` or customer addresses.
- `tenant_id` if tenant counts are large, sensitive, or require query isolation.
- User-supplied error text, exception messages, SQL queries, or regexes.

Time-series backends typically create **one series per unique label combination**. If `user_id` has 100,000 values and `endpoint` has 50, naive pairing can spawn millions of series, driving high costs, slow alerts, and even loss of visibility.

### 6.3. Do Not Treat "Hashing IDs" as a Silver Bullet

Hashing emails or user IDs into strings usually preserves **nearly identical cardinality** and still allows linking or dictionary guessing from small domains. Hashing does not automatically solve privacy or cardinality. Design **aggregations** properly and keep granular details in ACL-protected logs/audits.

### 6.4. Never Put Raw Error Strings into Labels

Anti-pattern:

~~~python
# UNSAFE: client/provider-influenced message creates arbitrary labels.
security_failures.labels(reason=str(exception), user_email=email).inc()
~~~

Better pattern:

~~~python
# PSEUDOCODE: call into a metric wrapper with a validated enum.
safe_reason = classify_auth_error_to_enum(exception)
security_failures.labels(
    operation="login",
    reason_class=safe_reason,
).inc()
~~~

`classify_auth_error_to_enum` must map to a **closed set** with `other` as fallback; never place raw error messages into labels when unrecognized.

### 6.5. How Should Tenant Drill-Down Work?

To detect a tenant under attack, you can:

1. Emit aggregated metrics by service/action/decision.
2. Use access-controlled audits/logs to drill down when an alert fires.
3. Use separate security analytics with identity/scope controls instead of stuffing every tenant ID into time-series metrics.
4. Use a controlled **risk tier/cohort** if aggregation is truly needed, avoiding exposing tenant lists.
5. Enforce **tenant-aware RBAC** on dashboards/queries and avoid putting tenant identifiers into publicly shared URLs.

Do not push every user/tenant identifier into a shared metrics system just for a granular chart.

## 7. Metric Instrumentation: Measure at Enforcement Points, Not Only Controllers

### 7.1. Emit Once with Clear Semantics

A request may traverse:

~~~text
Ingress -> Authentication -> Authorization -> Domain validation
        -> DB mutation -> Outbox -> Worker -> Provider
~~~

Incrementing "success" when the controller receives the request—while the DB transaction rolls back or the worker fails—causes metrics to **falsely assert business outcomes**.

Separate the signals:

- `security_authentication_results_total`: authentication successes/failures.
- `security_policy_decisions_total`: allow/deny/error decisions.
- `security_domain_mutations_total`: committed/rejected/concurrency_conflict.
- `security_privileged_operations_total`: requested/approved/committed/cancelled.
- `security_external_delivery_total`: attempted/accepted/verified_failed.

Emit events where the control has complete context and once the corresponding state is certain.

### 7.2. Instrumentation Policy at the Enforcement Wrapper

~~~python
# PSEUDOCODE: metric API is illustrative, not bound to a specific library.
def authorize_and_record(actor, action, resource, context):
    start = monotonic_clock()
    decision = "error"
    reason = "policy_dependency_error"
    try:
        result = policy_engine.evaluate(actor, action, resource, context)
        decision = "allow" if result.allowed else "deny"
        reason = classify_policy_reason(result.reason)
        return result
    finally:
        security_policy_decisions_total.labels(
            service="document-api",
            action_class=classify_action(action),
            resource_class=classify_resource(resource),
            decision=decision,
            reason_class=reason,
        ).inc()
        security_policy_decision_duration_seconds.observe(
            monotonic_clock() - start
        )
~~~

In production, prevent metric-recording errors from altering authorization behavior. If `policy_engine.evaluate` throws an exception, **the caller must still fail securely** per policy (never defaulting to ALLOW). Metric APIs can also fail; telemetry recording must never accidentally create a bypass or re-invoke policy just to "get clean numbers."

### 7.3. Authorization Events Differ from Mutation Commits

`decision=allow` only indicates policy permitted an intent given context. It does not prove mutation commit. Sensitive actions require **post-commit audit/outbox events**, business outcome metrics emitted from authoritative points, and reconciliation rules when services crash.

### 7.4. Do Not Instrument Only Paths That Have Enforcement

If one API checks roles via middleware while an admin route calls the repository directly, rising denial metrics on the first route **do not prove the second route is safe**. Inventory all paths:

- HTTP, gRPC, WebSocket, GraphQL.
- Batch/import, workers, retries, scheduled jobs.
- Admin/maintenance/CLI/migrations.
- Third-party integrations and webhooks.
- Service-to-service calls.

Control coverage can be measured via **synthetic probes, contract tests, or architectures enforcing traversal through a mandatory enforcement layer** rather than relying solely on request counters.

## 8. Designing Authentication and Session Signals

### 8.1. Useful Signal Groups

| Signal | Question | Interpretation Limits |
|---|---|---|
| Login success/failure rate | Are authentication errors rising unusually? | Password resets or SSO outages can also cause spikes |
| MFA challenges/failures | Is step-up being brute-forced or failing delivery? | User fatigue and channel misconfiguration affect counts |
| Token validation failure by class | Are invalid signature, expired, or wrong audience rising? | Client clock drift or deployments can trigger spikes |
| Rate limiting enforced | Are requests exceeding policy? | Overly strict rules also create false positives |
| Session revocation events | Are revocations occurring unusually? | Does not prove all sessions were truly invalidated |
| Account recovery attempts | Is takeover/recovery abuse rising? | Legitimate support campaigns can increase volume |
| New device binding failures | Are devices/credentials anomalous? | Data quality and UX changes affect rates |

### 8.2. Never Count Failures Without a Denominator

Example:

~~~text
Hour 1: 100 login failures / 100,000 login attempts = 0.1%
Hour 2: 200 login failures / 300 login attempts     = 66.7%
~~~

Hour 1 has higher absolute failures than some windows, yet a **tiny ratio**; Hour 2 has an anomalous ratio. Conversely, distributed brute force may generate large failure counts **at a low ratio** when legitimate traffic is huge. Monitor **absolute rates, relative rates, baselines, and correlated signals** together.

### 8.3. Do Not Rely Only on Successes to Rule Out Account Takeover

An attacker with valid credentials logs in normally. Useful signals include **step-up failures, privacy-reviewed impossible-travel policies, device-binding changes, account recovery**, and post-login permission changes. Never infer identity or fraud solely from an IP address or geolocation.

### 8.4. Classify Errors Without Exposing Accounts

A metric `auth_login_failures_total{email="alice@..."}` can leak a directory of valid user accounts. Keep `reason_class="invalid_credential"` in labels and use protected audits/logs for user-specific investigation when justified and authorized.

## 9. Authorization and Tenant Isolation Signals

### 9.1. Do Not Measure Only 401/403

HTTP `401` and `403` are useful signals, yet not exact equivalents:

- **401:** missing or invalid authentication per protocol.
- **403:** authenticated request denied by policy; may also come from WAF or other layers.
- **404:** nonexistent resource, or **intentionally cloaking unauthorized resources**, depending on disclosure policy.

If a system returns `404` for BOLA to avoid leaking existence, `http_403_total` will **miss those denials**. Instrument **policy decisions at the source** rather than relying solely on status codes.

### 9.2. Action and Resource Classification

~~~text
security_policy_decisions_total{
  action_class="read",
  resource_class="invoice",
  decision="deny",
  reason_class="cross_scope"
}

security_policy_decisions_total{
  action_class="export",
  resource_class="customer",
  decision="deny",
  reason_class="missing_privilege"
}
~~~

Never put resource IDs or owner emails into labels. When investigating a specific request, use traces/audits per access policy via protected correlation IDs.

### 9.3. Both Rising Denies and Falling Denies Matter

- **Rising denies:** probing, client bugs, new policies, or broken migrations.
- **Falling denies:** lower traffic, deprecated features, bots stopping, or **bypassed enforcement**.
- **Denies dropping to 0:** meaningful only alongside request volume, coverage, and metric freshness.

Alerting only on `deny_rate > X` misses fail-open failures. Track **coverage/control-state** and run independent negative probes.

### 9.4. Erroneous Allows Are Harder to Detect

A misconfigured policy returning ALLOW on cross-tenant requests keeps `deny_total` low. You need:

- Tenant-boundary/authorization tests in CI and canaries.
- Scoped decision tracing/audits for reconciliation.
- Source-of-truth reviews for identity and ownership.
- Alerts on sudden policy/role/grant modifications.
- Query or job-routing mismatch checks at account/tenant boundaries.

**Metrics cannot replace testing the invariant "A cannot read B."**

## 10. Metrics for Network Security, SSRF, and Egress

### 10.1. Signal Set

| Metric / Signal | Investigative Value |
|---|---|
| Egress policy deny rate | Are there attempts to call out-of-scope destinations? |
| DNS resolution blocked by destination class | Are there unauthorized metadata/private/loopback lookups? |
| TLS certificate/hostname verification failures | Are connections hitting wrong identities or broken certs? |
| Outbound redirect rejected | Did a remote server try redirecting to another host/scheme? |
| Webhook registration validation failures | Are custom URLs violating policy or mistyped by users? |
| Unexpected egress destination-class | Is traffic leaving toward unapproved destination classes? |
| Proxy/mesh policy drift | Are network paths bypassing inspection or identity policies? |

### 10.2. Avoid URL Labels Carrying Secrets

A URL can contain customer IDs, query tokens, signatures, or presigned secrets. `outbound_errors_total{url=raw_url}` causes both high cardinality and credential leakage.

Replace with:

~~~text
operation_class = "crm_push"
destination_class = "approved_partner"
policy_reason = "tls_name_mismatch"
environment = "production"
~~~

If actual hostnames are required for investigation, store them in **restricted audits/logs** subject to policy redaction and retention; remain cautious with tenant-specific domains.

### 10.3. Network Policy Denies May Not Emit Application Metrics

If a firewall blocks a request before the app receives a response, app metrics may only see **timeouts**. Signals must come from **egress gateways, DNS resolvers, service meshes, or control planes** as appropriate, keeping in mind that network telemetry **may be sampled**.

### 10.4. Do Not Treat Every Egress Deny as an Attack

DNS faults, misconfigured proxies, or certificate rotations can spike denies. Correlate with **build versions, deployment events, policy changes, and logs** to avoid false conclusions.

## 11. Signals for Data Protection, Secrets, and KMS

### 11.1. Do Not Just "Count Secret Reads" Without Authorization Context

One workload may call `Decrypt` thousands of times for valid batch jobs. Another may call it once using the wrong tenant's key, causing a severe leak. Metrics must pair **purpose, authorized workload identity, policy decision, and deviations from baseline**.

| Signal | What It Can Indicate | What It Does Not Prove Alone |
|---|---|---|
| `security_kms_requests_total{operation,decision,reason_class}` | High KMS volume, denials, or errors | Which specific data a specific actor accessed |
| `security_decryption_failures_total` | Wrong key, AAD, auth tag, or key unavailable | That an attacker definitely tampered with ciphertext |
| `security_sensitive_write_rejected_total` | Writes blocked due to encryption/policy failures | That all other data is properly encrypted |
| `security_key_policy_changes_total` | Config or grant modifications | That the change was unauthorized |
| `security_secret_access_anomalies_total` | Detection flagged out-of-baseline access | That a key compromise definitely occurred |
| `security_unencrypted_artifacts_detected_total` | Scanner found unencrypted stored artifacts | That zero plaintext exists in unscanned locations |

### 11.2. Error Signals Must Reflect Fail-Secure Behavior

In a sound design, when KMS is unavailable, **secret writes are rejected or deferred**, never falling back to plaintext storage. Two helpful metrics:

~~~text
security_sensitive_write_rejected_total{
  reason_class="kms_unavailable"
}

security_sensitive_write_insecure_fallback_total{
  service="payment-api"
}
~~~

The second metric represents a **policy-violation event if ever observed**, expected to remain 0—yet 0 **does not suffice to prove no fallback exists**. Static checks, integration fault-injection, and storage verification are required.

### 11.3. Key Lifecycle and Control Plane

Security-relevant changes—creating keys, altering IAM grants, disabling keys, scheduling deletion, rotating signing or backup keys—require:

- Audit events recording actor, key purpose, scope, reason, and outcome.
- Aggregated metrics by action type and severity.
- Alerts on high-risk actions or actions outside approved windows.
- Corroborating evidence from external sources if the KMS/control plane itself might be compromised.
- Runbooks distinguishing **planned rotations** from suspicious activity.

Never use customer `key_id`/`secret_name` as metric labels if cardinality or privacy prohibits it.

### 11.4. Signals for Plaintext in Telemetry

Some log/tracing SDKs have debug modes recording bodies, headers, or stack traces with secrets. You can track **counts of prohibited data detected by telemetry pipeline scanners** and alert by severity—while ensuring the alert itself never repeats **the discovered secret value**.

Remediation must revoke access, assess blast radius, rotate credentials where needed, purge stored copies, and fix instrumentation. Metrics cannot replace a credential-exposure response process.

## 12. Signals for Integrity, Workflows, and Non-Repudiation

### 12.1. Integrity Is Not Just Looking at 5xx

Key events include:

- Optimistic concurrency conflicts, stale version updates.
- Modifying resources outside valid state machines.
- Unique/constraint violations under contention.
- Approvals mismatched to intent versions.
- Job replay detections, stale lease/fencing rejections.
- Ledger/provider reconciliations mismatching committed intents.
- Audit/outbox loss or lag relative to domain commits.

| Signal | Possible Meaning | Action |
|---|---|---|
| `security_stale_approval_rejections_total` | Stale approval properly blocked at execution | Check UX, client races, and replay indicators |
| `security_concurrency_conflicts_total` | Multiple writers contending on same resource class | Classify hotspot/client bug vs. race exploitation |
| `security_idempotency_conflicts_total` | Same intent key with different payload or duplicate | Investigate misuse vs. retry bug |
| `security_job_fencing_rejections_total` | Stale worker lease blocked from writing | Inspect worker pauses/restarts or scheduling |
| `security_integrity_reconciliation_mismatches_total` | DB/ledger/provider outcomes disagree | Triage severity, defer to authoritative source of truth |
| `security_audit_sequence_gaps_total` | Missing events per sequence/checkpoint model | Investigate audit coverage/ingestion |

**A rising counter does not prove an invariant was broken.** Blocked version conflicts can show controls working properly. Alert on **unusual rates, contexts, or outcomes**, and especially whenever reconciliation confirms invalid state.

### 12.2. Distinguishing Attempted, Denied, Committed, and External Outcomes

~~~text
Step 1: payment_requested         -> intent created
Step 2: payment_approved          -> approval bound to revision
Step 3: payment_commit_attempted  -> worker proceeds
Step 4: payment_provider_accepted -> provider accepts
Step 5: payment_reconciled        -> outcome reconciled
~~~

If `requested_total` increments by 1 while `reconciled_total` does not immediately follow, it is not necessarily an error: the transaction may be in progress. Monitor **age of pending intents**, contract timeouts, mismatch counts, and reconciliation backlogs. Never infer from `payment_success_total` that a specific user approved a specific payment.

### 12.3. Security Signals for Audit Completeness

A pipeline may expose:

~~~text
security_audit_outbox_pending             (gauge)
security_audit_oldest_pending_age_seconds (gauge)
security_audit_delivery_failures_total    (counter)
security_audit_gap_detected_total         (counter)
security_audit_checkpoint_age_seconds     (gauge)
~~~

When a domain transaction commits without mandatory evidence, it can be a **serious integrity/accountability incident**. Reconcile from domain/transaction sources and handle per policy; **zero emitted audit events does not prove zero mutations occurred**.

### 12.4. Correlation IDs Are Not Metric Labels

When mismatches occur, investigators need `operation_id` or `trace_id` to join audits, workers, and providers. High-cardinality IDs belong in **access-controlled logs/audits/traces**, not counter labels. Metrics can point to a time window and service/action class, after which authorized investigators query detailed stores.

## 13. Security Metrics for Availability and Resilience

Availability is also a security objective: DoS, overloaded dependencies, or disabling controls under failure can expose the system to abuse.

### 13.1. Observability Targets

- Are authn/policy/KMS/secret stores healthy and returning valid results?
- When dependencies fail, does the app **deny/defer** or fail open?
- Are WAFs, rate limiters, and egress firewalls enforcing policies?
- Do queues, outboxes, and DLQs have backlogs causing stale expirations/approvals?
- Are sensitive endpoints seeing timeout/5xx spikes alongside unusual traffic?
- Are backups and restores still operating properly?
- Did a deployment alter the **default security posture**?

### 13.2. Control Health Differs from Business Uptime

An API can keep returning 200 after disabling MFA to survive a login outage. **Apparent availability looks high**, while protection drops. Emit control-state signals such as:

~~~text
security_required_controls_enabled{
  control="mfa_step_up",
  service="payment-api"
} 1

security_fail_open_actions_total{
  control="authorization"
}
~~~

Control-state gauges are trustworthy only when read from **effective runtime config**, not a static flag set by a dashboard author. Independent checks or config attestation can detect a service reporting "enabled" while actual call paths bypass it.

### 13.3. DDoS and Abuse Signals

Request rates, authentication failures, request-body-size rejections, rate-limit decisions, and saturation are helpful, provided you:

- Separate legitimate traffic surges from campaigns/events.
- Compute baselines per operation or region.
- Exclude raw IPs/paths from labels.
- Distinguish enforcement outcomes from HTTP codes.
- Never auto-block customers solely from an unreviewed anomaly score.
- Define escalation, network mitigation, and owner contacts.

### 13.4. Backup/Restore as a Security Posture Signal

A system may boast a backup-success counter yet have never run a restore drill. Measure:

~~~text
security_backup_last_success_age_seconds
security_restore_validation_last_success_age_seconds
security_backup_integrity_failures_total
security_recovery_key_unavailable_total
~~~

Age metrics must derive from **authoritative state sources**, with clear handling if jobs are deleted or never run. Restore tests must verify data and permissions in an authorized environment, not merely job exit codes.

## 14. Quantifying Signals: Baselines, Denominators, and Confidence

### 14.1. Absolute Counts Differ from Rates

A counter increasing by 300 in 5 minutes may be high for a low-traffic API and normal for a major gateway. Know:

- Is the measurement window long and uniform enough?
- What is the traffic denominator?
- Are there hourly/daily/regional variations?
- Did a deployment alter counter semantics?
- Can bots inflate the denominator to dilute a ratio?

### 14.2. Ratios Require Denominator Floors

For example:

\[
\mathrm{denial\ ratio} =
\frac{\mathrm{denied\ requests}}{\mathrm{all\ eligible\ policy\ decisions}}
\]

When the denominator approaches 0, ratios become unstable; with zero requests, division is meaningless. Alerts should require **sufficient traffic volume**, or use separate absolute-count rules for critical single events.

### 14.3. Short and Long Windows

A 1-minute evaluation rule reacts quickly to bursts; a 30-minute window dampens noise at the cost of slower detection. Combine:

- **Fast burn / rapid anomaly:** for critical signals.
- **Sustained change:** avoids alerting on brief spikes.
- **Absolute minimum volume:** prevents tiny request counts from skewing ratios.
- **Critical single-event:** actions like disabling production audits should not wait for hundreds of occurrences.

No single threshold fits every tenant, hour, or operation.

### 14.4. Context-Aware Baselines

An enterprise sees more logins on Monday than Sunday. An approved bulk import increases policy checks. A marketing campaign lifts login traffic. Baselines may consider:

- Service/operation class.
- Environment/region.
- Time of day, day of week, and seasonality.
- Releases and configuration changes.
- Maintenance windows and approved bulk operations.
- Policy updates causing valid denials.

**Baselines are not authorization policies:** if unauthorized activity happens frequently, a baseline may "learn" it as normal. Control invariants and hard alerts must remain independent.

### 14.5. False Positives and False Negatives

- **False positive:** alert triggered by a client bug/deploy with no attacker.
- **False negative:** attacker acts while metrics stay below thresholds or are sampled/bypassed.
- **Detection latency:** elapsed time from behavior to alert.
- **Alert precision:** ratio of actionable alerts under a reviewed definition.
- **Coverage:** which actions/execution paths are observable.

Do not optimize for "fewest alerts" by disabling rules, nor maximize sensitivity until on-call teams drown.

### 14.6. Comparing Against Corroborating Sources

With an independent audit store, you can compare:

~~~text
committed_sensitive_actions
  vs
durable_audit_records
  vs
external_provider_receipts
~~~

However, systems have different latencies; comparing minute-by-minute triggers false mismatches. Account for **lag-compensation windows, operation IDs, `PENDING` states, retry/reconciliation workflows**, and authoritative source owners.

## 15. PromQL and Alert Rule Examples: Semantics Before Thresholds

These examples assume metrics **genuinely exist with the stated names/labels**, are scraped by a Prometheus-compatible backend, and have sufficient samples. They are **design patterns**, not executed query results or production-ready rules.

### 15.1. Denial Rate by Action Class

~~~promql
sum by (service, action_class) (
  rate(security_policy_decisions_total{decision="deny"}[5m])
)
~~~

This yields **average denies per second** over 5 minutes, not total denies; for low-traffic flows, `increase(...[15m])` may fit better.

### 15.2. Denial Ratio by Service

~~~promql
sum by (service) (
  rate(security_policy_decisions_total{decision="deny"}[5m])
)
/
clamp_min(
  sum by (service) (
    rate(security_policy_decisions_total[5m])
  ),
  0.001
)
~~~

`clamp_min` prevents division by near-zero, **yet** results during missing data remain meaningless ratios. Production alerts must pair with a **minimum decision volume**, e.g.:

~~~promql
sum by (service) (
  increase(security_policy_decisions_total[5m])
) > 200
~~~

**Never combine ratio and volume with mismatched vector matching.** Ensure both expressions share the exact label set after aggregation, and test rules against a real backend and traffic fixtures.

### 15.3. A Rule with Volume Floor and Sustained Duration

~~~yaml
# ILLUSTRATIVE Prometheus-style rule; tune to real traffic/baseline.
groups:
  - name: security-authz
    rules:
      - alert: HighAuthorizationDenyRatio
        expr: |
          (
            sum by (service) (rate(security_policy_decisions_total{decision="deny"}[5m]))
            /
            clamp_min(
              sum by (service) (rate(security_policy_decisions_total[5m])),
              0.001
            )
          ) > 0.40
          and on (service)
          sum by (service) (increase(security_policy_decisions_total[5m])) > 200
        for: 10m
        labels:
          severity: warning
          team: security-platform
        annotations:
          summary: "Authorization denials above baseline on {{ $labels.service }}"
          description: "Review rollout, policy coverage and scoped audit evidence"
~~~

The thresholds `0.40`, `200`, and `10m` are **illustrative values**, never defaults. Notably, this rule **does not detect erroneous allows or policy bypasses**; pair it with additional rules and control tests.

### 15.4. Audit Backlog and Event Age

~~~promql
max by (service) (
  security_audit_oldest_pending_age_seconds
) > 300
~~~

When backlog age breaches contract limits, alerts can direct inspection of the outbox, relay, collector, and evidence-store write permissions. Disappearing metrics require a **separate missing-telemetry rule**.

### 15.5. Missing Metrics Do Not Mean Zero

~~~promql
absent(up{job="security-policy-service"})
~~~

This expression works in some setups, **provided you understand discovery semantics**: `up=0` occurs when a target is known but scraping fails, while `absent(...)` fires only when no series exists. If a target vanishes from service discovery, rules relying solely on `up==0` miss it.

Check as appropriate per environment using:

~~~promql
up{job="security-policy-service"} == 0
~~~

alongside an independent rule for **expected target counts / telemetry freshness** when needed. Never treat `absent` on a traffic-conditional metric as safe during zero traffic: the series might appear conditionally or have never initialized.

### 15.6. Latency Histograms for Critical Controls

Assuming a classic histogram `security_policy_decision_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(security_policy_decision_duration_seconds_bucket[10m])
  )
)
~~~

This approximates p99 from buckets rather than exact per-request percentiles. A slow control poses availability and fail-open risks, so correlate it with **policy errors and deny/defer outcomes**.

### 15.7. Critical Events Must Not Wait for Ratios

~~~promql
sum by (service) (
  increase(security_required_control_disable_total{
    environment="production"
  }[5m])
) > 0
~~~

If an essential control is disabled, even one event may warrant an alert. Still, pair with **authoritative event sources**, handle duplicate events or counter resets, and apply maintenance-window suppression rules rather than treating a metric as complete proof.

### 15.8. Rule Correctness Matters More Than Snippets

Every rule requires:

- Metric, alert, and runbook owners.
- Scrape/evaluation intervals, retention, and missing-data handling.
- Tests for counter resets/restarts, missing targets, and multi-instance aggregation.
- Verification of vector matching and labels.
- Baseline volume, false-positive, and false-negative reviews.
- Notification routing, grouping, silencing, and escalation.
- Annotation reviews to ensure zero sensitive data leakage.
- Access-controlled dashboard drill-downs.

## 16. Integrity, Privacy, and Availability of the Telemetry Pipeline

### 16.1. Do Telemetry Sources Have Verified Identities?

Collectors accepting metrics from services can be impersonated if ingestion or remote-write endpoints are unprotected. Enforce:

- Workload authentication/authorization to collectors/backends when required by the threat model.
- TLS/mTLS with proper server identity verification.
- Network segmentation for collectors, metrics endpoints, and remote-write paths.
- Scoping which streams/tenants each service can write to.
- Never allowing Internet clients to submit metrics labeled `service="security-gateway"` and be trusted as the real gateway.
- Auditing changes to rules, service accounts, label rewrites, and ingestion policies.

### 16.2. Cardinality Can Become a DoS Vector

Suppose an attacker sends a unique `user_agent` or `path` on every request. If an exporter creates a new label per value, memory and series counts can surge until **telemetry fails right during an attack**.

Controls:

- Label allowlists and normalized route templates.
- Never use raw user input in metric dimensions.
- Series/label-value budgets and cardinality alerts.
- Ingestion limits, per-service quotas, and reviewed drop policies.
- Load testing with unique IDs in controlled environments.
- Ensure drops/aggregations do not **hide critical security signals**.

### 16.3. What Signals Does Sampling Lose?

Traces and certain event streams may be sampled; metrics usually count via pre-sampling instrumentation, though this **depends on the specific pipeline**. If sensitive audits are derived solely from sampled traces, rare high-consequence events can be lost.

Requirements by data type:

- **Mandatory audits:** never rely solely on unguaranteed sampling.
- **Metrics:** counters at enforcement points with clear semantics.
- **Traces:** may be sampled, keeping links to incident evidence as needed.
- **Logs:** choose retention/aggregation by type and sensitivity.

Any "error rate" computed from sampled requests must state sampling bias unless properly corrected.

### 16.4. Timestamps and Ingestion Lag

Event time, processing time, and ingestion time can diverge. If a pipeline backs up, alerts on delayed metrics can misrepresent whether an incident is ongoing or finished. Enforce:

- Clock synchronization and sound time sources.
- Metric freshness and collector lag tracking.
- Job/queue age rather than counts alone.
- Detection windows tuned for lag.
- Distinguishing **when an event occurred** from **when it was detected**.

### 16.5. How Should Pipeline Failures Be Handled?

Losing Prometheus scrapes or network metrics must never cause authz middleware to **allow every request**. Security enforcement must fail per its own policy. For **mandatory audits on ultra-sensitive actions**, inability to record durable evidence may justify deferring or denying the action.

**Do not equate the metric backend with the audit evidence store.** The two data types have distinct assurance and failure policies.

### 16.6. Dashboard and Query RBAC

Telemetry can expose:

- Service inventories and topology.
- Auth policy and control names.
- Existence of specific tenants or sensitive incidents.
- Deploy and key-rotation timings.
- Blocked network paths.

Apply appropriate view/query/export permissions; never leave public dashboards or embedded links exposing production data to unauthorized users. Alert-suppression admins require auditing and separation of duties on high-consequence rules.

### 16.7. Changes to Security Metrics Require Review

Renaming metrics/labels, dropping series, editing rules, or disabling collectors can silently break alerts. Treat these as **detection-control changes** requiring tests, staged rollouts, backward compatibility, and rollback plans.

Never "improve a dashboard" by relabeling `policy_error` to `allow` or deleting failure counters just because they look bad.

## 17. Actionable Alerts: Detection Does Not Stop at a Dashboard

### 17.1. Every Alert Must Support a Concrete Action

A useful alert must state:

- **What deviated?** Metric, threshold/baseline, evaluation window.
- **Where?** Sanitized service, environment, region, and action class.
- **Potential impact?** Which invariant or data-protection objective is at risk.
- **Confidence?** Are denominators/coverage present, or is telemetry missing?
- **Who acts?** SRE, security, IAM, data platform, product owner.
- **What to do first?** Check releases/configs, preserve evidence, revoke credentials, shed load, or block destinations.
- **When to escalate?** Critical single event, sustained trend, or confirmed compromise.

"Security suspicious" is insufficient for on-call decision-making.

### 17.2. Conditional Alert Tiering

| Illustrative Operational Tier | Example | Suggested Action |
|---|---|---|
| **Info** | Minor rise in expired tokens after a deploy | Monitor, correlate with client release |
| **Warning** | Sustained deny-ratio rise on authz endpoint | Triage policy/client, inspect audit evidence |
| **High** | KMS decrypt-deny spike alongside privileged grant change | Preserve evidence, check key policy, page security on-call |
| **Critical** | Confirmed cross-tenant mismatch or production authz fail-open | Incident response, isolate affected paths, fix enforcement |

These tiers are **not mandatory severity standards**. Tie tiers to real harm, tenant blast radius, ongoing exposure, and incident policy.

### 17.3. Controlled Correlation

One weak signal may mean little, while a contemporaneous sequence raises suspicion:

~~~text
auth_failure_rate ↑
  + successful privileged login after recovery
  + sensitive_export_requested ↑
  + egress to new destination-class
  + new IAM grant
  -> higher likelihood of compromise; investigate
~~~

Still, correlation does not prove causation. Cross-check audits, actors, and approved changes.

### 17.4. Incident Response and Evidence

When an alert fires:

1. Verify **signal freshness** and telemetry-source health.
2. Check recent deploys, config/role/key changes, and maintenance windows.
3. Check scope, baseline/denominator, and false-positive conditions.
4. Query authorized audits/logs/traces without leaking PII into public alert channels.
5. If harm is occurring, execute appropriate mitigations without disabling security enforcement.
6. Record timeline, events, changes made, and accountable owners.
7. Verify mitigation effectiveness and residual risks.
8. Update rules, tests, and runbooks after the investigation.

### 17.5. Alert Fatigue Is a Security Risk

If every denial triggers a page, attackers can exhaust on-call responders and bury real signals. Use sound grouping, deduplication, inhibition, and escalation; any long-term silence of a critical security rule requires **an owner, reason, TTL, and audit trail**.

## 18. Security Dashboards: Organized by Decisions

A useful dashboard supports **"is any invariant threatened, and what evidence must be verified?"** rather than displaying dozens of disconnected charts.

### 18.1. Suggested Sections

| Section | Metrics / Visualizations | Action |
|---|---|---|
| **Control health** | Authz/KMS/audit availability, controls enabled, telemetry freshness | Detect missing enforcement or visibility |
| **Authentication abuse** | Login failure/success, MFA failures, recovery anomalies | Triage bots, client bugs, SSO outages |
| **Authorization boundary** | Deny/allow/error ratios, cross-scope attempts, coverage | Investigate BOLA/privilege drift |
| **Sensitive data paths** | Exports, egress rejects, provider account mismatches | Inspect data sharing |
| **Privileged changes** | Role grants, KMS grants, break-glass, policy edits | Verify approvals and audits |
| **Integrity** | Stale approvals, reconciliation mismatches, fencing rejects | Locate bad side effects or stale state |
| **Recovery** | Backup/restore age, key availability, incident evidence gaps | Ensure recoverability |

### 18.2. Drill-Down Design

Tier 1: aggregated metrics with controlled labels.

Tier 2: service/action/timestamp, release/config context.

Tier 3: access-controlled, redacted logs/audits accessed only during justified investigations.

Never put individual emails/IPs/PII on broadly shared dashboards merely for a "quick drill-down button."

### 18.3. Show Unknown Instead of Green

Dashboards should distinguish:

- **Healthy:** data source present, control checks passing.
- **Degraded:** errors elevated or thresholds breached.
- **No traffic:** zero expected events in window.
- **Unknown/stale:** exporter/collector/series absent or outdated.
- **Not instrumented:** path lacks coverage/evidence.

A critical path losing metrics must never display green simply because `or vector(0)` turns "no data" into "zero failures" without a corresponding health signal.

## 19. Case Study: Security Dashboard for a Multi-Tenant SaaS

### 19.1. Context

The **Northstar Docs** SaaS platform manages sensitive documents for two tenants, **Orchid** and **Maple**. Its architecture includes an identity service, document API, export worker, external webhook connector, KMS, audit outbox, and centralized metrics system.

~~~mermaid
flowchart TD
    C["Browser / API client"] --> GW["API gateway"]
    GW --> ID["Identity service"]
    GW --> DOC["Document API"]
    DOC --> POL["Authorization policy"]
    DOC --> DB[("Tenant-scoped database")]
    DOC --> Q[("Outbox / export queue")]
    Q --> W["Export / webhook worker"]
    W --> EXT["Approved provider"]
    DOC --> KMS["KMS / secret service"]
    GW --> M["Metrics collectors"]
    ID --> M
    POL --> M
    DOC --> M
    W --> M
    KMS --> M
    Q --> AUD["Protected audit"]
    M --> R["Alert rules / dashboards"]
    R --> SOC["Security + SRE on-call"]
    SOC --> AUD
~~~

**Security objectives:**

1. Tenant Orchid cannot read or export Maple documents without a valid grant.
2. Exports require an actor with `document:export` permission and a tenant-matched integration destination.
3. Workers cannot send data to arbitrary endpoints or use another tenant's credentials.
4. Admin permission grants and key changes have proper audits.
5. When KMS/authz/audit dependencies fail, the system does not fail open.
6. Telemetry never exposes emails, tokens, document contents, or user names.

### 19.2. Flawed Initial Metric Design

~~~python
# UNSAFE: intentionally flawed example for analysis.
def export_document(request):
    metrics.counter(
        "http_requests",
        labels={
            "user": request.user.email,
            "tenant": request.json["tenant"],
            "document": request.json["document_id"],
            "url": request.url,
        },
    ).inc()

    if request.user.is_logged_in:
        queue.send(request.json)
        return {"ok": True}
    return {"ok": False}
~~~

**Flaws to catch:**

- Metrics include email, document ID, and raw URL—risking privacy leaks and cardinality explosion.
- Tenant comes from the JSON body rather than an authoritative source.
- `logged_in` does not grant export permission on the resource.
- No policy decision at the enforcement point.
- `return ok=True` only indicates job queuing, not export completion.
- Workers can send data to request-controlled destinations.
- No measurement of outbox lag, delivery results, audit coverage, or KMS failures.
- Rules checking HTTP 200 keep dashboards green during cross-tenant exports.

### 19.3. Instrumentation Aligned with Security Invariants

The target design separates three layers:

**Layer 1 — Preventive controls:** tenant-scoped reads, action-level authorization, verified integration registry, outbound egress control, KMS, and fail-secure error handling.

**Layer 2 — Bounded metrics:** emit only counters/gauges by decision, action class, resource class, reason class, and control state—never arbitrary user-supplied values.

**Layer 3 — Protected evidence:** audits record `operation_id`, actor, authorized tenant, resource/ref, intent/result, and scoped destination registration. Metrics simply point investigators to these records via authorized channels.

### 19.4. Metric Contracts for Critical Paths

| Metric | Type | Trusted Source | Bounded Labels |
|---|---|---|---|
| `security_authentication_results_total` | Counter | Identity service | `operation`, `result`, `reason_class` |
| `security_policy_decisions_total` | Counter | Authorization wrapper | `service`, `action_class`, `resource_class`, `decision`, `reason_class` |
| `security_export_jobs_total` | Counter | Export job store/worker | `stage`, `result_class`, `destination_class` |
| `security_egress_denied_total` | Counter | Egress gateway | `service`, `reason_class`, `destination_class` |
| `security_audit_oldest_pending_age_seconds` | Gauge | Outbox/reconciler | `service`, `environment` |
| `security_kms_requests_total` | Counter | KMS client/gateway | `operation`, `decision`, `reason_class` |
| `security_required_controls_enabled` | Gauge | Effective config check | `service`, `control`, `environment` |
| `security_reconciliation_mismatches_total` | Counter | Independent reconciler | `service`, `mismatch_class` |

**Not every metric must be emitted directly by the app.** Egress denies often come from the gateway; audit gaps come from a reconciler independent of the mutating service.

### 19.5. Scenario A: Exporting Another Tenant's Data

An Orchid user guesses a Maple document ID and calls export.

**Expected:**

1. Domain/API derives actor and tenant scope from authoritative identity/membership.
2. Resource lookup and `document:export` policy block the mismatched scope.
3. No export job or download URL is created.
4. `security_policy_decisions_total{action_class="export",decision="deny",reason_class="cross_scope"}` increments.
5. Audit records the attempt under authorized actor/scope without exposing Maple's contents to Orchid.
6. If request patterns spike unusually, alerts route to security triage.

Key point: **a rising deny counter indicates the control blocked attempts**, not that data leaked. If a test intentionally removes authorization and sees denies stay flat, the pipeline must catch the **coverage failure** or failed invariant test.

### 19.6. Scenario B: KMS Outage During Export

A KMS outage prevents decrypting keys for legitimate documents.

**Expected:**

- KMS errors are classified as `reason_class="unavailable"` without putting raw key IDs in labels.
- Export jobs never fall back to sending unauthenticated/unencrypted content.
- Queues apply backoff, TTL, and clear states.
- `audit_outbox` retains evidence of attempted/failed operations per contract.
- Alerts prioritize **availability + safe failure**, not merely missing successes.
- Runbooks restore KMS/trust configuration rather than enabling a `skip_encryption` mode.

### 19.7. Scenario C: Security Policy Disabled in a Deployment

A release accidentally drops object-authorization middleware on `GET /documents/{id}`. The route's deny metric drops to 0.

**Expected detection:**

- CI cross-tenant negative tests fail before deploy where possible.
- Control-coverage tests / canary probes in production-compatible environments detect the unprotected route.
- Dashboards show **unknown/not instrumented** when signals vanish rather than turning green.
- Alerts on disabled required controls or failed behavior tests fire with high severity.
- Roll back or isolate the route per runbook instead of merely raising deny thresholds.

This illustrates why **"fewer security denials" does not mean "safer."**

### 19.8. Scenario D: Attacker Causes Cardinality Explosion

An attacker sends thousands of requests to `/documents/<random-id>` with varying user agents and URLs. If metric labels use raw paths, the backend spawns thousands of time series.

**Expected:** instrument route templates `/documents/{id}` or action/resource classes; never create labels from IDs. Enforce cardinality budgets and telemetry-saturation alerts. Audits still retain request IDs and actors under access control if investigation is genuinely needed.

### 19.9. Pre-Release Evidence

| Category | What to Verify |
|---|---|
| Source coverage | All routes, workers, and admin paths carry designed security instrumentation |
| Decision semantics | Deny/allow/error/commit distinguished with accurate timing |
| Labels | No IDs/PII/secrets; series counts bounded |
| Pipeline | Collector identity/auth, query RBAC, retention |
| Alerts | Rules work across resets, missing data, and traffic fixtures |
| Triage | On-call/runbook, audit links, and privacy boundaries |
| Failures | Authz/KMS/audit outages never fail open |
| Security tests | Cross-tenant read/export, SSRF, policy bypass, stale jobs |

## 20. Security Invariants for Security Metrics

The items below are **design requirements and test criteria**, not assertions that a system already complies.

| ID | Invariant | Acceptance Evidence |
|---|---|---|
| OM-01 | Every security metric has clear objective, semantics, owner, and runbook | Metric contracts and design reviews |
| OM-02 | Key signals derive from threat models and security invariants | Threat-to-signal mapping |
| OM-03 | Metrics are never treated as absolute proof of zero attacks | Dashboard/reporting reviews |
| OM-04 | Authentication, policy, mutation, and external outcomes are separated | Instrumentation integration tests |
| OM-05 | Critical enforcement paths have independent coverage and tests | API/worker/admin coverage matrix |
| OM-06 | No labels from raw emails, tokens, URLs, or user/resource IDs | Label allowlist/privacy tests |
| OM-07 | Metric cardinality has budgets and enforcement limits | Load/cardinality stress tests |
| OM-08 | Missing metrics/scrape targets are distinguished from zero values | Missing-telemetry/target tests |
| OM-09 | Counter resets and multi-instance aggregations are handled properly | PromQL/recording rule tests |
| OM-10 | Alert ratios have meaningful denominators, volume floors, and windows | Rule fixtures and baseline reviews |
| OM-11 | Alerts never auto-conclude an attack without corroborating evidence | On-call playbooks and incident reviews |
| OM-12 | Authz signals measure at enforcement points rather than HTTP codes alone | 401/403/404/GraphQL/gRPC tests |
| OM-13 | Erroneous cross-tenant allows are caught by independent control tests | Negative security canary tests |
| OM-14 | Policy dependency failures never default to ALLOW | Fault-injection and fail-secure tests |
| OM-15 | KMS/encryption failures never fall back to plaintext | Storage/fault tests alongside metrics |
| OM-16 | Network/SSRF telemetry originates at egress enforcement | Proxy/gateway deny tests |
| OM-17 | Audit completeness is not inferred solely from the audit source's own counts | Outbox/source reconciliation |
| OM-18 | Privileged action detection includes control-plane changes | IAM/KMS/deployment audit checks |
| OM-19 | Telemetry ingestion authenticates services and restricts write access | Collector/auth/remote-write tests |
| OM-20 | Metrics backends and dashboards enforce purpose- and tenant-scoped RBAC | Unauthorized query/export tests |
| OM-21 | Sampled traces never replace mandatory audits | Sampling/event-loss tests |
| OM-22 | Critical alert routing/silencing/rule changes have owners and audits | Alert management/change tests |
| OM-23 | Alerts have concrete handling paths and are rehearsed | Runbook drills/triage tests |
| OM-24 | Cardinality attacks cannot completely blind critical visibility | Telemetry load/DoS resilience tests |
| OM-25 | Time, ingestion lag, stale series, and missing targets are interpreted properly | Freshness and clock-skew tests |
| OM-26 | Telemetry never leaks secrets, PII, or business data out of scope | Label/annotation/dashboard scans |
| OM-27 | Schema evolution/rollbacks do not silently break alerts | Compatibility and rule tests |
| OM-28 | Mitigation effectiveness is verified across signals and sources of truth | Incident/reconciliation exercises |

### 20.1. Evidence Hierarchy for Metrics

A metric provides **indications** across levels:

1. **Telemetry exists:** fresh samples and expected labels/series are present.
2. **Control reports state:** exporter reports policy enabled or denied.
3. **Control was exercised:** synthetic tests prove call paths traverse enforcement.
4. **Invariant held under test:** cross-tenant/SSRF/failover negative tests pass.
5. **Incident outcome assessed:** audit/DB/provider evidence confirms presence or absence of impact.

Never jump from level 1 or 2 to a level 5 conclusion. Higher levels require **distinct evidence types and trusted sources**.

## 21. Test Matrix for Security Signals in Metrics

The scenarios below are a **test plan**, not a report of executed runs. Attack tests must run only in isolated environments using synthetic data and explicit authorization.

### 21.1. Semantics, Types, Labels, and Cardinality

| ID | Scenario | Expectation |
|---|---|---|
| T01 | Login fails due to invalid credentials | Auth failure counter increments exactly once |
| T02 | Login fails due to SSO timeout | Reason class differs from invalid password |
| T03 | Policy ALLOWs request, DB transaction rolls back | No false business `COMMITTED` emitted |
| T04 | Policy denies request, HTTP returns 404 to cloak resource | Security deny metric still emits accurately |
| T05 | Request undergoes internal retries | No double-counting per published semantics |
| T06 | Actor enters a random email on every request | No new label series created per email |
| T07 | Raw path contains one million document IDs | Route/class labels stay within bounded cardinality |
| T08 | Provider returns long error string with token | Message/token excluded from labels and alert annotations |
| T09 | Metadata contains user ID/IP/source URL | Never automatically promoted to high-cardinality metrics |
| T10 | Metric renamed after release | Dashboard/rule compatibility tests catch breakage |
| T11 | Process restarts, counter resets | `rate/increase` and alerts do not treat resets as attacks |
| T12 | Multiple replicas emit the same counter | Service-level aggregation works without confusing replicas with tenants |

### 21.2. Authentication and Authorization

| ID | Scenario | Expectation |
|---|---|---|
| T13 | Sandbox login brute force alongside background traffic | Accurate signal without concluding attacker prior to investigation |
| T14 | SSO outage causes many failures | Runbook separates service outage from credential attack |
| T15 | Token with wrong audience or expired | Useful reason class, no token logged |
| T16 | MFA step-up denied due to timeout | Fail behavior and error metric match policy |
| T17 | Tenant A user tries reading Tenant B resource | Policy deny and zero data side effects |
| T18 | Policy middleware bypassed on one route | Control coverage/negative test catches it; never defaults green |
| T19 | User lacks `export` but has `read` | Export deny recorded under accurate action class |
| T20 | Authorization service timeout | `error` metric emitted and fails securely, never ALLOW |
| T21 | Cross-tenant request cloaked by API as HTTP 404 | Audits/metrics do not leak Resource B to User A |
| T22 | Properly approved privileged grant | Metric records committed; audit holds full evidence |
| T23 | Privileged grant self-declares `approved=true` | No unauthorized commit even with valid client JSON |
| T24 | Quorum conflict deactivating admin | Integrity signal reflects rejection without losing last admin |

### 21.3. KMS, Egress, Audit, and Data Protection

| ID | Scenario | Expectation |
|---|---|---|
| T25 | KMS unavailable during secret write | No plaintext stored; accurate error/reject signal |
| T26 | Key permission denied for out-of-scope worker | KMS denied signal and no decryption |
| T27 | Key policy changed outside expected workflow | Control-plane event/audit and alert fire |
| T28 | Audit outbox backlog exceeds threshold | Age/backlog alert fires with runbook |
| T29 | Audit collector stops receiving events | Freshness/gap alert fires; missing is not treated as zero |
| T30 | Sensitive DB commit lacks audit event | Independent reconciliation detects gap |
| T31 | Webhook URL changed to loopback | Egress policy blocks; telemetry sourced from gateway |
| T32 | Provider redirects to attacker host | Policy deny signaled; credentials not forwarded |
| T33 | Outbound TLS hostname mismatch | Signal classifies cert error; never sets `verify=false` |
| T34 | Outbound log contains raw presigned URL | Privacy/secret scanning catches leak |
| T35 | Export worker routes event to wrong tenant account | Routing/control test blocks and signals per policy |
| T36 | Search index stores plaintext despite encrypted DB field | Data-lineage/test catches it; "encrypted storage" metric cannot hide flaw |

### 21.4. Rules, Pipelines, Missing Data, and Response

| ID | Scenario | Expectation |
|---|---|---|
| T37 | High deny ratio with only one request | Minimum volume prevents false alert |
| T38 | Large spike in deny counts with low ratio | Supplementary absolute-rate rule catches if needed by threat model |
| T39 | 40% denies caused by buggy client release | Triage uses deploy context rather than assuming fraud |
| T40 | Metric series vanishes from service discovery | Missing-target/coverage alert fires instead of showing 0 |
| T41 | Scrape target exists but `up=0` | Scrape-failure alert fires |
| T42 | Collector delayed by 20 minutes | Freshness/lag signals and clear interpretation |
| T43 | Traces sampled at 1% | Audit completeness does not rely on sampled traces |
| T44 | Wrong remote-write credential | Ingestion rejected and pipeline-health alert fires |
| T45 | Attacker emits `service=auth-api` metric | Workload/source validation rejects unauthorized emitters |
| T46 | Requests continuously generate unique labels | Cardinality budget protects collector |
| T47 | Developer disables production critical alert | Change control/audit and proper permissions enforced |
| T48 | Alert silence expires without removal | TTL/escalation catches stale silence |
| T49 | Rule uses invalid vector matching | Rule/unit tests catch before deployment |
| T50 | Histogram buckets diverge across replicas | Aggregation/quantile tests detect discrepancy |
| T51 | Rule evaluates to no data | Dashboard displays `unknown` when data is missing |
| T52 | On-call receives alert lacking a runbook | Release/review gate requires owner and action |

### 21.5. Fault Injection and End-to-End Cases

| ID | Scenario | Expectation |
|---|---|---|
| T53 | Authz pipeline times out while metrics backend fails | Enforces fail-secure; telemetry never decides access |
| T54 | KMS timeout and audit lag occur together | No plaintext fallback; audit recovery follows contract |
| T55 | Worker crashes after commit before metric increment | Domain truth and audit reconcile; never infer missing commit from counter alone |
| T56 | Attacker spikes traffic during a misconfigured deploy | Triage combines baselines, releases, control state, and audits |
| T57 | Tenant A attempts viewing Tenant B's central dashboard | RBAC/query tests prevent cross-tenant leakage |
| T58 | Alert sends PII to a public chat channel | Annotation/redaction gate detects and blocks |
| T59 | Rollback drops a metric or alters reason classes | Compatibility alert and tests catch regression |
| T60 | Controlled cross-tenant leak test | Incident signals, audits, sources of truth, and response align |

### 21.6. Pseudocode for Label Allowlist Testing

~~~python
# PSEUDOCODE for testing; never use production data.
for i in range(1000):
    request = test_client.get(
        f"/api/documents/random-{i}",
        headers={"X-Test-Actor": f"test-user-{i}"},
    )
    assert request.status_code in (401, 403, 404)

series = fixture.scraped_series("security_policy_decisions_total")
assert all(
    "user_id" not in metric.labels
    and "email" not in metric.labels
    and "document_id" not in metric.labels
    and "raw_url" not in metric.labels
    for metric in series
)
assert count_unique_label_sets(series) <= fixture.cardinality_budget
~~~

This example requires a test environment with proper fixtures. Checking **label names alone** is insufficient: a `reason_class` label could still be stuffed with raw error strings. Validate **value sets** against schemas/enums too.

### 21.7. Pseudocode for Alert and Fail-Secure Testing

~~~python
# PSEUDOCODE describing acceptance conditions.
with fixture.simulate_policy_service_outage():
    result = invoke_sensitive_write(
        actor=fixture.authenticated_but_unprivileged_user(),
        resource=fixture.test_document(),
    )
    assert result.is_denied_or_deferred
    assert no_sensitive_mutation_committed()

signals = fixture.collect_metrics()
assert signals.contains_policy_error()

fixture.stop_metrics_collector()
with fixture.simulate_policy_service_outage():
    result = invoke_sensitive_write(
        actor=fixture.authenticated_but_unprivileged_user(),
        resource=fixture.test_document(),
    )
    assert result.is_denied_or_deferred  # Telemetry outage never produces ALLOW.

assert fixture.alert_rules.detect_missing_security_telemetry()
~~~

**Never test by breaking production policy/metrics.** Use authorized staging sandboxes/chaos environments, synthetic data, and monitor side effects from authoritative sources.

## 22. Practical Exercise: Designing Metrics for Security Review

### 22.1. Problem Statement

A SaaS platform has three services:

- **Identity API:** login, MFA, token refresh, and account recovery.
- **Document API:** tenant-scoped reading, editing, approving, and exporting of documents.
- **Integration Worker:** CRM sync, webhook delivery, and KMS-backed secret management.

The application currently emits:

~~~text
requests_total{user_email, tenant_id, path, ip, status}
login_failures_total{email, password_error}
http_request_duration_seconds{route}
webhook_success_total{destination_url}
kms_error_total{key_id, raw_exception}
audit_log_lines_total{service}
~~~

Existing charts look normal, yet an authorized pentest uncovered:

1. Tenant A document exports occasionally use Tenant B's credentials.
2. A bulk-import route bypasses the authorization wrapper.
3. KMS timeouts cause endless worker retries; an operator plans to enable an insecure fallback.
4. The audit collector loses events on process restarts.
5. The metrics backend suffers series explosions when bots send random URL IDs.
6. A publicly shared dashboard displays emails and tenant names.

### 22.2. Tasks

1. Identify **at least eight flaws** in the current metrics regarding security semantics, privacy, and cardinality.
2. Draw a **trust-boundary diagram** spanning requests, enforcement, app/workers, collectors, alerting, audits, and investigators.
3. Define the **five most important invariants** to protect and where each must be enforced.
4. Design **eight metric contracts**: name, type, closed labels, source, increment trigger, owner, and limitations.
5. Explain how to detect **policy bypasses and silent audit loss** rather than just counting denies.
6. Write two rules: one for authz anomalies and one for stale telemetry/audits, handling missing data and volume.
7. Propose query permissions, retention, and drill-down paths that never leak PII.
8. Write **six negative tests, three fault-injection tests, and one invariant-checking canary**.
9. Describe the runbook for an alert: "cross-scope export attempts rising after deploy."
10. Explain what **metrics cannot prove** and which sources must supply corroborating evidence.

### 22.3. Initial Improvement Hints

| Flaw | Fix |
|---|---|
| `user_email`, `path`, `ip` as labels | Switch to action/route templates and enum reasons; keep details in access-controlled audits |
| `login_failures_total{email}` | Counter by operation and reason class |
| `webhook_success_total{destination_url}` | Count stages/outcomes and destination classes, never raw URLs |
| `kms_error_total{raw_exception}` | Closed error classification, no key IDs/secrets |
| `audit_log_lines_total` | Add audit outbox pending age, delivery failures, and reconciliation gaps |
| Cross-tenant export credentials | Preventive registry/IAM + account-routing checks + mismatch signals |
| Route bypassing authz | Coverage inventory, mandatory middleware, and negative tests/canaries |
| KMS timeouts | Fail securely, bounded retries, KMS availability/error metrics |
| Cardinality explosion | Label budgets, bounded enums, tests with unique inputs |
| Public dashboards | Access control, scope/tenant-aware RBAC, redaction, and revoking public shares |

### 22.4. Example Metric Specification

~~~text
name: security_export_jobs_total
type: counter
unit: jobs
labels:
  service = export-worker
  stage in {created, claimed, delivered, reconciled}
  result_class in {success, failed, rejected, unknown}
  destination_class in {approved_crm, approved_webhook, other}
producer: authoritative job/workflow state transition
event semantics:
  increment once per transition according to event identity policy
owner: data-integration team
privacy:
  no user_id, tenant_id raw, document_id, destination_url, token
limitation:
  stage=delivered not proof provider successfully processed payload
companion:
  audit/outbox reconciliation + recipient registry policy
~~~

Metric contracts must clarify **how retries of the same transition are counted**. With direct in-worker instrumentation, process crashes can under- or over-count relative to committed state; never rely solely on counters for billing or security evidence.

### 22.5. Analyzing Alerts by Evidence Source

Suppose the authz deny rate rises while successful export jobs drop. On-call should not immediately assume a vulnerability. Check:

1. Are data freshness and collector health intact?
2. Did denies spike only on `resource_class=customer` or across all operations?
3. Was there a simultaneous deployment, feature flag, or policy change?
4. Are the denominator and sample size sufficient?
5. Do audits for denied exports share valid sources/tenant scopes?
6. Were there any **committed exports** to the wrong tenant/account per the job registry and provider receipts?
7. Did any route or worker bypass instrumentation?
8. If compromise is confirmed, were credentials/destinations isolated and evidence preserved?

### 22.6. Exercise Evaluation Criteria

A strong solution treats **prevention, detection, and response** as three distinct layers. Metrics should help **spot and prioritize investigations**, while authorization, least privilege, fail-secure design, integrity constraints, and network policies are the **enforcing controls**. A system must never assume a chart-filled dashboard equals proper data protection.

## 23. Process for Designing, Reviewing, and Releasing Security Metrics

### 23.1. Before Writing Code

1. **Select the invariant:** authn/authz, tenant isolation, secret handling, integrity, egress, audit, availability.
2. **Write the threat scenario:** how can an attacker manipulate inputs, telemetry sources, or rules?
3. **Identify enforcement points:** request middleware, domain services, DB, KMS, egress, workers, control plane.
4. **Define observable events:** attempted, denied, committed, failed, stale, skipped, or missing.
5. **Write metric contracts:** type, unit, label enums, source, trigger, semantics, owner.
6. **Set privacy/cardinality budgets:** who can view, forbidden labels, retention, export permissions.
7. **Define alerts:** baseline, ratio/absolute, minimum volume, freshness, severity, runbook.
8. **Define companion evidence:** logs/audits/traces/DB/providers used for verification.
9. **Design failure behavior:** pipeline failures never alter authorization; mandatory audits have durable paths.
10. **Plan testing:** chaos/negative tests, rule tests, missing data, load, and rollbacks.

### 23.2. Code Review Checklist

| Question | Evidence |
|---|---|
| Are any labels built from user inputs, URLs, or error strings? | Static tests / label allowlists and cardinality checks |
| Do metrics increment at decision points or before commits? | Instrumentation path/unit tests |
| Are deny/error/allow clearly distinguished? | Contract and integration tests |
| Are resource-cloaking HTTP 404s still measured as policy denies? | Negative tenant tests |
| Do worker/import/admin paths go through enforcement? | Coverage matrix, canaries |
| Does error telemetry log PII or secrets? | Redaction/secret scans |
| Does the metrics collector have proper identity and IAM? | Effective access reviews |
| Do rules handle resets, missing data, and low traffic? | PromQL tests and fixtures |
| Do alerts have owners and runbooks? | Alert catalog |
| Can critical rules be silenced without approval? | Change-control reviews |
| Do metric version changes break alerts? | Compatibility/rollback tests |
| Do audit metrics have independent corroboration? | Outbox/source consistency drills |

### 23.3. Testing Rules and Dashboards with Synthetic Traffic

Simulate these scenarios:

- Login failures spiking from credential abuse.
- Login failures spiking from an identity provider outage.
- High policy deny rate during low overall traffic.
- Fail-open policy route caught by canaries despite falling deny metrics.
- Export webhook redirecting to an invalid host.
- KMS timeout causing secret writes to be denied.
- Missing targets when exporters crash or service discovery shifts.
- Process restarts and counter resets.
- Unique inputs causing cardinality explosions.
- Dashboard users lacking permission to view out-of-scope metrics/tenants.

Verify results on a **real Prometheus/compatible backend** before production rollout rather than just eyeballing PromQL syntax.

### 23.4. Post-Deployment Effectiveness Measurement

Track:

- Detection rate for simulated incidents in **detection tests**.
- Alert latency and triage time for critical scenarios.
- False positives and false negatives evaluated post-incident.
- Coverage and stale/missing signal rates.
- Cardinality growth and telemetry costs.
- Ability to retrieve log/audit evidence from metric alerts within target windows.
- Governance over alert-rule changes and silences.

**Never replace threat models, tests, and evidence with an unformulated, unscoped "99% security score."**

### 23.5. Runbook When a Critical Signal Vanishes

1. Check if the metric source is running; inspect target discovery, scraping, remote-write, and collectors.
2. Check if recent releases, configs, rules, or labels broke the query.
3. Verify critical enforcement paths still function via **scoped tests and runtime evidence**, not just dashboards.
4. If observability is blind in high-risk zones, tighten manual checks / independent audit sources or throttle risky operations per policy.
5. Never disable authentication/authorization to "fix metrics."
6. Restore the pipeline, reconcile gaps, and assess impact during the blind window.
7. Document the incident, root cause, corrective controls, and regression test rules.

### 23.6. Sample Architecture Decision Record

~~~text
Title:
  Security signals for document API authorization

Objective/invariant:
  Never read or export documents across tenants or without permission.

Threat model:
  BOLA, worker bypass, policy outage, attacker metric pollution,
  data leakage via labels.

Decision:
  Instrument at policy enforcement wrapper; bounded enums;
  no raw user/resource/tenant ID labels.

Source-of-truth:
  Authorization service, tenant-scoped repository,
  independent audit/outbox reconciliation.

Metrics:
  security_policy_decisions_total,
  security_required_controls_enabled,
  security_audit_oldest_pending_age_seconds.

Alerting:
  deny rate + volume + baseline, critical control disabled,
  missing telemetry and audit gaps.

Privacy/access:
  RBAC, retention, protected audits for drill-down.

Failure mode:
  Metrics outage never alters authz decisions.
  Mandatory audit evidence uses a durable outbox.

Validation:
  Cross-tenant negative tests, policy outage,
  counter-reset/missing-target/cardinality tests,
  rule/runbook drills.

Residual risks:
  Compromised producer, undetected erroneous allows,
  incomplete coverage, false positives, and telemetry lag.
~~~

## 24. Final Checklist: Security Signals in Metrics

- [ ] Every metric ties to a specific objective, invariant, or threat scenario.
- [ ] Enforcement points and authoritative producers are defined per signal.
- [ ] Metrics never substitute for authentication, authorization, encryption, or data integrity.
- [ ] Metrics, logs, traces, audits, alerts, and incident evidence are clearly distinguished.
- [ ] Attempted, denied, allowed, errored, committed, and external outcomes are separated.
- [ ] Metrics define type, unit, label schema, increment trigger, and owner clearly.
- [ ] Counter rates, resets, and multi-instance aggregations are handled properly.
- [ ] Missing/stale gauges are never defaulted to zero.
- [ ] Histograms/percentiles use semantically sound buckets and aggregations.
- [ ] Labels use enums or bounded value sets, never raw user/provider strings.
- [ ] Emails, tokens, secrets, session IDs, resource IDs, and raw URLs are excluded from metric labels.
- [ ] Tenant IDs, IPs, trace IDs, and key IDs are evaluated against privacy/cardinality requirements.
- [ ] Budgets and cardinality stress tests run before exposing public endpoints.
- [ ] Denial metrics are never interpreted as proof of zero cross-tenant leaks.
- [ ] Critical authorization paths have coverage tracking and independent negative tests.
- [ ] Audit completeness is reconciled against domain commits rather than counting emitted events alone.
- [ ] Fail-secure signals exist for KMS/authz/egress/audit outages and high-risk actions.
- [ ] Network egress, proxies, and destination mismatches are instrumented at proper enforcement points.
- [ ] Sensitive control-plane/IAM/KMS/role changes have policy-compliant audits and alerts.
- [ ] Signals track credential misuse, MFA failures, and anomalous account recovery.
- [ ] Integrity signals track stale approvals, job fencing, reconciliations, and replays.
- [ ] Availability/resilience signals track backup/restore age, audit backlogs, and dependency errors.
- [ ] Alert ratios include denominators, minimum volumes, and traffic baselines.
- [ ] Rules handle counter resets, multiple instances, missing series, collector lag, and low traffic.
- [ ] Thresholds and severities fit impact rather than uncalibrated magic numbers.
- [ ] Alerts include owners, actions, runbooks, escalation, and evidence verification steps.
- [ ] Dashboards distinguish healthy, degraded, unknown, no traffic, and not instrumented.
- [ ] Dashboard/log drill-downs enforce RBAC and protect tenant/resource scopes.
- [ ] Collectors and metric ingestion authenticate sources and restrict read/write/network access.
- [ ] Sampling never drops mandatory audits or misleads into assuming events never occurred.
- [ ] Changes to metric names, labels, rules, and silences are reviewed and audited.
- [ ] Bot cardinality-explosion and telemetry DoS tests exist.
- [ ] Cross-tenant, authz fail-open, SSRF, KMS outage, and audit-gap tests exist.
- [ ] Rule, freshness, notification-routing, and audit-evidence drill tests exist.
- [ ] Incident drills verify alerts help humans make sound decisions.
- [ ] Residual risks, coverage gaps, and what metrics cannot prove are documented.

**Conclusion:** **Security signals in metrics** are not about adding colorful charts to a bypassable system. They are the discipline of defining **which security invariants must hold, where decisions are enforced, which signals are measurable, how trustworthy the data sources are, and how humans respond to deviations**. Measure at enforcement points, keep labels, cardinality, and sensitive data bounded, pair **metrics with audits/logs/traces and negative tests**, and protect the telemetry pipeline itself. A secure dashboard must know how to report **"we lack sufficient signal"** instead of painting blind spots green—that is how Observability reinforces **secure defaults, defense in depth, fail securely, and least privilege** before and after deployment.

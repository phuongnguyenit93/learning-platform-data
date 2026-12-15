# Setting Up Operational Alerts for Password Hashing

Systems that store and verify passwords require continuous monitoring because a minor flaw in the authentication flow can lock users out, exhaust server resources, or weaken credential protection. Operational alerts help teams detect issues early, such as rising verification latency, hash store access errors, memory exhaustion when running Argon2id, pepper issues, or an unusual password-guessing wave.

A good alert fires only on reliable signals indicating someone needs to take action. Alerts must clearly state what is happening, the impact, the affected service, and the first investigative step. Alerting on every mistyped password generates excessive noise and obscures real incidents.

## 1. Defining What Needs Alerting

Start from the risks across the entire authentication flow. Password hashing is computationally expensive; Argon2id also consumes significant memory. Consequently, a shift in traffic or configuration can drive up latency and queues even while endpoints still return success responses.

Main signal groups include:

| Group | What to Monitor | Impact During an Incident |
|---|---|---|
| Service availability | Login success rate, internal errors, timeouts, and latency | Users cannot log in or experience long waits |
| KDF resources | CPU, memory, concurrent verifications, queues, and OOMs | Workers saturate, processes get killed, or other requests suffer |
| Credential store | Hash read/write errors, database timeouts, and connection errors | Unable to load or update hashes to verify passwords |
| Keys and pepper | KMS/HSM access errors, unavailable key versions, pepper decryption errors | Unable to verify or upgrade key-dependent hashes |
| Hash policy | Share of hashes using legacy algorithms/parameters, rehash-on-login errors | Migration to secure configurations stalls |
| Authentication abuse | Abnormal spikes in failed requests, rate limits, and source distributions | Password guessing or credential stuffing may be underway |
| Alerting pipeline | Missing metric data, stopped exporters, undelivered notifications | Incidents can occur without anyone receiving signals |

Clearly distinguish **password mismatches** from **internal verification errors**. A user entering the wrong password is a normal business outcome. Database timeouts, KDF library errors, out-of-memory errors, or unreachable peppers are operational failures. Merging both into one counter makes alerts hard to interpret and causes false alarms.

## 2. Standardizing Metrics and Logs

Before writing rules, agree on metric names and semantics. For example, a service might export the following metrics:

| Illustrative Metric | Data Type | Purpose |
|---|---|---|
| `password_verify_operations_total` | Counter, label `result` | Counts successful verifications, password mismatches, and internal errors |
| `password_verify_duration_seconds` | Histogram | Measures verify function runtime, enabling p50/p95/p99 calculation |
| `password_verify_inflight` | Gauge | Number of currently running verifications |
| `password_verify_queue_depth` | Gauge | Number of requests waiting for KDF workers |
| `password_hash_store_operations_total` | Counter, label `result` | Counts hash record read or write errors |
| `password_pepper_operations_total` | Counter, label `result` | Monitors KMS or HSM key/pepper access errors |
| `password_hash_rehash_operations_total` | Counter, label `result` | Tracks hash upgrade outcomes after successful login |
| `password_hash_records` | Gauge, labels `algorithm` and `policy_version` | Estimates hash counts by algorithm or policy version |
| `password_rate_limit_decisions_total` | Counter, labels `decision` and `scope` | Tracks allowed vs. rate-limited requests |

These names are examples; in production, use your system's actual metric names and keep meanings consistent across service releases. Never add passwords, hashes, emails, usernames, tokens, IPs, or user IDs to metric labels. Those values leak data and create massive cardinality. Use only small-set labels such as `result`, `algorithm`, `policy_version`, `scope`, or `dependency`.

Investigative logs should carry a credential-free correlation ID, timestamp, service version, error category, and relevant dependency. Never log input passwords, full hash strings, peppers, secret keys, or tokens. Log access permissions and retention must match data sensitivity.

## 3. Designing Alert Thresholds and Severities

Do not pick thresholds merely because a number sounds reasonable. Measure baselines under normal traffic, track peak-hour variations, and base thresholds on SLOs, hardware capacity, and user impact. Thresholds need a minimum sustained duration to avoid paging on brief spikes.

Severities can be structured as:

- **Critical:** authentication is largely broken, essential dependencies are broadly unreachable, workers repeatedly OOM, or service availability is at risk. Requires paging on-call and immediate response.
- **Warning:** latency, queues, or error rates are degrading while the service still operates. Requires investigation during shift and trend monitoring.
- **Info:** tracking events such as starting a new hash policy rollout or shifts in legacy hash ratios. Usually shown on dashboards or periodic reports without urgent notifications.

A rule usually needs four parts: condition, time window, severity, and next action. For example, an internal error rate above threshold for 5 minutes with sufficient request volume is far more reliable than a single isolated error. Add a minimum traffic condition to prevent percentages from spiking when denominators are tiny.

## 4. Recommended Alerts

### Password Verification Errors

Track `success`, `mismatch`, and `error` outcomes separately. Alert when the `error` ratio rises over a window with sufficient verification volume. If `mismatch` rises while `error` stays flat, it may reflect shifting login behavior or password guessing; cross-check rate limits and security signals.

Illustrative PromQL for internal error rate:

```promql
sum(rate(password_verify_operations_total{result="error"}[5m]))
/
clamp_min(sum(rate(password_verify_operations_total[5m])), 0.001)
> 0.02
```

In actual rules, combine a request volume check within the window and a `for` clause—for example, alerting only when the error rate stays above 2% for 5 minutes with adequate traffic. The 2% figure is illustrative; calibrate it to your SLO and baseline. If errors concentrate on one dependency, include safe classification labels to isolate the component.

### Rising Verification Latency

Use histograms to monitor p95 and p99 of `password_verify_duration_seconds`. Latency increases can stem from higher Argon2id/bcrypt/scrypt/PBKDF2 cost parameters, CPU contention, memory shortage, garbage collection, or weaker hardware after infrastructure changes.

Illustrative p99 query:

```promql
histogram_quantile(
  0.99,
  sum by (le) (rate(password_verify_duration_seconds_bucket[5m]))
)
```

Compare against SLOs or baselines per host class. Do not apply one latency threshold across all environments if hardware and KDF configurations differ. When latency rises, inspect CPU, memory, active verifications, and queues simultaneously to pinpoint the cause.

### KDF Workers Near Saturation

Alert when concurrent verifications approach worker caps or queues grow continuously. For instance, if a service caps concurrent verifications at 40, utilization above 80% for several minutes can trigger a Warning alert. If queues continue climbing and endpoints begin timing out, escalate severity per service incident criteria.

With Argon2id, monitor memory alongside CPU since each verification consumes substantial configured memory. Raising concurrency without accounting for total memory cost can cause OOMs. Alert on memory pressure, abnormal swap usage, OOM kills, and process restarts.

### Hash Store and Key Dependency Errors

Alert when credential store read/write error rates rise, timeouts exceed SLO, or connections saturate. If the system uses a pepper, alert on KMS/HSM access failures, errors retrieving the active key version, and abnormal response times. Distinguish transient errors resolved by retries from persistent errors causing logins to fail.

Never include pepper values or keys in alert payloads. Alert text should state only the dependency name, region, non-sensitive internal key version identifier, and standardized error code.

### Stalled Hash Upgrade Process

When users log in successfully, the system may check `needs_rehash` and upgrade hashes to the current policy. Track rehash successes/failures, records still using old algorithms/parameters, and decline trends over time.

Do not page urgently just because legacy hashes remain: inactive accounts may not have logged in yet to upgrade. Set conversion targets, monitor progress, and alert when rehash failure rates rise or progress falls behind committed milestones. For long-dormant accounts, use separate workflows such as policy-driven password reset prompts.

### Abnormal Password-Guessing Signals

Monitor failed login rates, rate-limit decisions, source distributions, and targeted accounts within the same window. One source producing many failures may indicate guessing; many accounts targeted across many sources may suggest credential stuffing. Combine multiple signals and behavioral thresholds to cut false alerts from users forgetting passwords or client bugs.

Never send individual alerts for every wrong login. Aggregate over time windows and rely on access-controlled event logs when investigation is needed. Per-account, per-IP, and service-wide limits must be measured together because IP-only checks miss distributed activity, while account-only checks can impact legitimate users.

## 5. Sample Alert Rule Set

The table below provides a starting point for rule design. Replace thresholds with actual service metrics.

| Alert Name | Illustrative Condition | Severity | First Action |
|---|---|---|---|
| `VerifyInternalErrorRateHigh` | Internal error rate > 2% for 5 minutes with sufficient requests | Critical or Warning per SLO | Check deployed version, error logs, and dependencies |
| `VerifyLatencyP99High` | p99 exceeds SLO for 10 minutes | Warning | Cross-check CPU, memory, concurrency, and KDF parameters |
| `KdfQueueGrowing` | Queue growing continuously or worker utilization > 80% for 5 minutes | Warning | Check traffic, concurrency limits, and worker capacity |
| `KdfWorkerOutOfMemory` | OOM kill detected or KDF processes restarting repeatedly | Critical | Protect serving capacity; check memory cost and concurrency |
| `CredentialStoreUnavailable` | Hash store connection/timeout errors exceed SLO continuously | Critical | Inspect database, network, and connection pool |
| `PepperServiceUnavailable` | KMS/HSM unable to provide required key operations | Critical | Check dependency status and key permissions |
| `RehashFailureRateHigh` | Rehash error rate stays elevated | Warning | Check policy, KDF library, and storage |
| `LegacyHashMigrationStalled` | Legacy hash count fails to drop per conversion target | Warning | Review active account counts and upgrade plan |
| `AuthenticationAbuseSpike` | Failure/rate-limit signals spike abnormally across multiple scopes | Warning | Cross-check sources, targeted accounts, and mitigations |
| `MonitoringDataMissing` | Authentication metrics or exporter heartbeat missing | Warning/Critical | Inspect metric pipeline and exporter itself |

Illustrative Prometheus rule configuration for error rate alerting:

```yaml
groups:
  - name: password-hashing
    rules:
      - alert: VerifyInternalErrorRateHigh
        expr: |
          (
            sum(rate(password_verify_operations_total{result="error"}[5m]))
            /
            clamp_min(sum(rate(password_verify_operations_total[5m])), 0.001)
          ) > 0.02
          and
          sum(increase(password_verify_operations_total[5m])) > 100
        for: 5m
        labels:
          severity: warning
          service: authentication
        annotations:
          summary: "Internal error rate during password verification is elevated"
          description: "Check authentication service, KDF workers, and related dependencies."
```

This is illustrative syntax with hypothetical metrics. Verify metrics are exported, rules load cleanly in Prometheus, and Alertmanager routes to the right on-call team before enabling in production.

## 6. Writing Actionable Alert Messages

A notification should answer four questions: what is wrong, where is the impact, when did it start, and what should on-call check first. Example:

```text
Alert: VerifyInternalErrorRateHigh
Severity: warning
Service: authentication
Environment: production
Observed: internal verify error rate 3.4% for 5 minutes
Impact: password verification requests are failing
First checks:
  1. Compare error rate by service version and instance.
  2. Check credential-store and KMS/HSM dependency health.
  3. Inspect sanitized error codes and recent deployments.
Runbook: /runbooks/authentication/password-verification
```

Actual alerts must use environment-accurate runbook paths and service names. Never put user data or secrets into descriptions. If alerts are grouped by service, retain enough context for on-call to determine the affected scope.

Every alert should have an owner, severity, runbook, auto-resolution condition, and review schedule. Alerts that no longer prompt useful action should be tuned or retired after investigating root causes, rather than left active to cause alert fatigue.

## 7. Testing and Operating the Alerting System

Do not wait for a real outage to learn whether rules work. Before deployment, test both trigger conditions and notification routing:

1. **Verify metrics:** send test valid logins, wrong passwords, and simulated errors in a test environment; confirm each outcome increments the right counter.
2. **Test thresholds:** generate time series below and above error-rate, latency, and queue thresholds; verify `for` durations and time windows trigger as designed.
3. **Test recovery:** return metrics to normal and confirm the alert resolves; verify wait times and state-change notifications.
4. **Test routing:** send test alerts to the intended on-call channel and verify recipients, priority, and runbook links.
5. **Test missing data:** stop the exporter or disrupt the metric pipeline in staging; verify `MonitoringDataMissing` detects missing telemetry.
6. **Runbook drills:** have on-call engineers follow investigative steps from the alert text and note missing or outdated steps.
7. **Post-deploy review:** monitor alert volume, false-positive rates, time to detect, and time to resolve; refine rules using operational evidence.

When an alert fires, response should start by identifying scope and onset time, then checking recent deploys, login traffic, KDF latency, CPU/memory, queues, and dependency health. If load shedding is required, adjust concurrency or KDF parameters only via tested procedures; lowering hashing cost arbitrarily weakens resistance to offline password guessing. After an incident, document root cause, impact, detection time, and improvements so future alerts are even more effective.

## 8. Completion Criteria

A password hashing alerting system can be considered ready when:

- Separate metrics exist for successful verifications, password mismatches, and internal errors.
- Latency, concurrency, queues, CPU/memory, and KDF worker OOMs are monitored.
- Alerts cover hash store errors and pepper/key management dependencies where used.
- Hash upgrade progress is tracked and sustained rehash failures trigger alerts.
- Aggregated signals detect abnormal password-guessing activity alongside rate limits.
- Metrics, logs, and alert payloads contain no passwords, full hashes, peppers, secret keys, or unnecessary personal identifiers.
- Every alert has thresholds, severity, an owner, and remediation instructions; rules and routing have been tested.
- Alerts monitor the telemetry pipeline itself for missing metrics or exporter outages.

Review rules after changing algorithms, KDF parameters, hardware, traffic, dependencies, or login policies. A solid alerting suite helps teams catch service degradation early, focus incident response, and maintain secure password verification over time.

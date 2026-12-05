# Designing Alerts Based on Login and Data-Access Impact

An LDAP cluster may answer health-check queries while users still cannot log in. Conversely, a number of failed logins may simply reflect users mistyping passwords while the directory is completely healthy. If alerts rely solely on exception counts or LDAP connection status, operations teams will struggle to distinguish those two situations.

For a Spring Data LDAP application, alerts should start from the business journeys users are executing: logging in, loading profiles, reading groups, checking permissions, or updating attributes. Metrics, logs, traces, and health checks then pinpoint the cause in the application layer, Spring LDAP, connection pool, network, or directory server.

After this lesson, you will be able to:

- Identify critical login and data-access journeys to monitor.
- Distinguish normal business outcomes from LDAP infrastructure errors.
- Design SLIs, SLOs, and metrics with bounded labels that never expose user identities.
- Write Prometheus alerts based on error rates, latency, and real traffic volume.
- Combine health checks, logs, and traces for diagnosis without generating noisy alerts.

## 1. Start from the User Journey

A login request typically passes through several components. Depending on the authentication mechanism, the application may bind with user credentials, search for the entry first and then bind, or authenticate through a dedicated provider. After login, business requests continue using repositories or `LdapTemplate` to search and read entries.

```mermaid
flowchart LR
    U[User] --> API[Login API]
    API --> AUTH[AuthenticationService]
    AUTH --> SPRING[Spring Security / Spring LDAP]
    SPRING --> DIR[(LDAP directory)]
    DIR --> SPRING --> AUTH --> API --> U
```

The data-access path can go through a repository or `LdapTemplate`:

```mermaid
flowchart LR
    U[User] --> API[Data API]
    API --> SVC[Application service]
    SVC --> REPO[LDAP repository / LdapTemplate]
    REPO --> POOL[ContextSource / connection pool]
    POOL --> DIR[(LDAP directory)]
    DIR --> POOL --> REPO --> SVC --> API --> U
```

Each layer has its own failure modes. The API may reject a request for invalid input; application policy may reject an account; Spring LDAP may throw an exception during bind or search; the pool may run out of contexts; the directory may be slow or unreachable. Service-level alerts should reflect the journey's final outcome, while lower-layer metrics locate the root cause.

List the journeys that truly matter. For example:

| Journey | Common LDAP Operations | Impact on Failure |
|---|---|---|
| Login | Bind, search entry, read required attributes | Users cannot enter the application |
| Post-login profile load | Search by identifier, read entry | Home page or profile fails to render |
| Group membership check | Search/read group membership | Access permissions misdetermined or unable to complete |
| Directory lookup | Filtered search | Search feature slow or unusable |
| Attribute update | Modify or rename entry | Changes not saved or ambiguous state |

Not every application needs separate alerts for every operation. Prioritize journeys that affect many users, block login flows, or distort access permissions.

## 2. Classify Outcomes Before Counting Errors

A high exception rate does not automatically mean the directory is experiencing an outage. Normalize outcomes into a small, stable set of values. For example:

| Outcome Group | Suggested Metric Value | Interpretation |
|---|---|---|
| Completed | `success` | LDAP operation completed and the app received a valid result |
| Wrong credentials | `invalid_credentials` | User supplied an incorrect password or credentials |
| Locked account / policy denied | `account_locked`, `policy_denied` | Business decision or security policy |
| Not found | `not_found` | Valid search with no matching entries |
| Denied by directory ACL | `directory_denied` | ACL denied user operation; service-identity permission errors should be classified separately as config errors |
| Timed out | `timeout` | Connection or operation did not finish within the time limit |
| Directory unavailable | `unavailable` | Could not connect, server closed connection, or equivalent service error |
| TLS failure | `tls_error` | TLS handshake, certificate, or server identity verification failed |
| Service account cannot bind | `bind_service_error` | The application's directory access identity failed to authenticate |
| Pool exhausted | `pool_exhausted` | Could not acquire a context within the wait timeout |
| Unclassified error | `error` | Technical error not yet covered by defined groups |

These values form an application dictionary; map actual exceptions from Spring LDAP, JNDI, and pooling libraries into that dictionary at one central point. Never derive dynamic labels from raw exception message strings.

Distinguish these three cases:

1. A user entering a wrong password is an expected authentication outcome. Record it to track user experience and attack signals, but do not fold it directly into LDAP infrastructure error rates.
2. An account lacking permission to read an entry may be a normal policy outcome. Track separately to spot ACL changes or bind-identity misconfiguration.
3. Service account bind failure, TLS failure, or directory timeout are technical failures capable of disrupting many users. These belong in dependency availability metrics.

Never lump every `false`, `null`, empty result, or exception under a single `failure` label. For each flow, clearly define which outcomes are valid business results, which prevent the request from completing, and which require operator intervention.

## 3. Define Impact-Based SLIs and SLOs

An SLI (Service Level Indicator) measures service quality; an SLO (Service Level Objective) sets the target for that indicator over a time window. For Spring Data LDAP, include at least these indicator groups:

| SLI | Conceptual Formula | Meaning |
|---|---|---|
| LDAP-backed login availability | Valid authentications completed / total eligible authentications | Users can log in when supplying valid credentials |
| Data-access availability | Eligible read/write ops completed / total eligible ops | LDAP-dependent features can serve requests |
| Login latency | p95 or p99 completion time of the auth flow | Detects slow experience before requests time out |
| Data-access latency | p95 or p99 by operation group | Distinguishes slow searches from slow logins |
| Technical error ratio | Technical error outcomes / total eligible operations | Measures disruption caused by the dependency |
| Resource utilization | Active contexts, waiting threads, pool wait time, and timeouts | Detects pool contention or overload |

Sample definition for an SLI:

\[
SLI_{availability}=\frac{good\ events}{eligible\ events}\times 100\%
\]

`eligible events` needs clear rules. For login, you can exclude `invalid_credentials`, `account_locked`, and `policy_denied` from the denominator of the LDAP availability SLI, because the directory responded and the application made an authentication decision. For data access, `not_found` or `directory_denied` can be valid business outcomes; track them with separate metrics. If the product treats these cases as experience failures, define a separate business SLI rather than distorting the technical SLI.

SLOs must be grounded in committed service levels and operational data. For instance, a team might target 99.9% of eligible LDAP operations completing over 30 days and a p95 login latency under one second. These are illustrative examples only; never copy thresholds into production without measuring a baseline, agreeing with service owners, and accounting for directory maintenance windows.

Set per-journey SLOs when criticality differs. A bind failure locking all users out of login is usually far more severe than a rarely used directory search. A write operation may carry different consistency and recovery requirements than a retryable read.

## 4. Collect Metrics at the Business Boundary

Spring Data LDAP provides abstractions for directory operations; having a repository or `LdapTemplate` does not automatically emit metrics reflecting impact on your product's logins and data access. The application must measure at the service or adapter wrapping LDAP calls.

Micrometer `MeterRegistry` and `Timer` fit naturally in Spring Boot applications. `Timer` records both duration and invocation count, so it provides both latency and request rate. The example below illustrates a shared recorder:

```java
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class LdapOperationMetrics {

    private final MeterRegistry registry;
    private final LdapFailureClassifier failureClassifier;

    public LdapOperationMetrics(
            MeterRegistry registry,
            LdapFailureClassifier failureClassifier) {
        this.registry = registry;
        this.failureClassifier = failureClassifier;
    }

    public <T> T record(
            String metricName,
            String operation,
            Supplier<T> action) {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException exception) {
            outcome = failureClassifier.classify(exception);
            throw exception;
        } finally {
            sample.stop(registry.timer(
                    metricName,
                    "operation", operation,
                    "outcome", outcome));
        }
    }
}
```

`LdapFailureClassifier` is an application-defined component. It maps exceptions from Spring LDAP/JNDI classes and pooling errors into one of the fixed values defined earlier. For example, user credential failures map to `invalid_credentials`; service-account bind failures map to `error` or a dedicated value like `bind_service_error`; timeouts map to `timeout`. Keep this logic centralized so services do not classify failures inconsistently.

Invoke the recorder at the exact operation boundary:

```java
public Person loadPerson(String uid) {
    return metrics.record(
            "app.ldap.data.duration",
            "search",
            () -> personRepository.findByUid(uid)
                    .orElseThrow(PersonNotFoundException::new));
}
```

In this example, `PersonNotFoundException` is treated as an error of `loadPerson`. If the goal is observing technical LDAP availability, handle missing entries at the business layer or adjust the recorder to classify `not_found` separately. Do not let example code dictate your product's SLI definition.

For login, measure outcomes at the authentication provider or service responsible for authentication. If a library returns a negative result instead of throwing an exception, the recorder must record that rejection explicitly. Otherwise, a failed login could be miscounted as `success` simply because bind/search did not throw.

Example metric names:

| Micrometer Metric | Type | Bounded Tags | Used For |
|---|---|---|---|
| `app.auth.login.duration` | Timer | `operation`, `outcome` | Count and duration of login flows |
| `app.ldap.data.duration` | Timer | `operation`, `outcome` | Count and duration of search/read/write |
| `app.ldap.pool.wait` | Timer | `pool`, `outcome` | Wait time to acquire context if pool supports measuring it |
| `app.ldap.pool.active` | Gauge | `pool` | Number of borrowed contexts |
| `app.ldap.pool.idle` | Gauge | `pool` | Number of idle contexts |

Metric names and tags must stay stable across deployments. For pools, add metrics only if the pooling library provides an appropriate API or binder; never fabricate fake metrics from configuration values. If the pool cannot be measured directly, start with context wait durations and adapter timeouts.

### 4.1. Bound Cardinality and Protect Data

Metric tags create time series. Putting `username`, DN, email address, group DN, raw LDAP filters, request IDs, or exception messages into tags can explode time-series counts with user count and put heavy pressure on the metrics system. Those values can also expose identifying data.

Use dimensions with small value sets:

- `operation`: `bind`, `search`, `read`, `write`, `rename`.
- `outcome`: normalized outcome set.
- `service`: stable service name if not already attached by the metrics platform.
- `environment`: `dev`, `staging`, `prod`.
- `pool`: configured pool name, not connection ID.

Never put DNs, usernames, passwords, full filters, LDAP attribute values, or stack traces into metrics. Logs and traces must apply matching data-scrubbing policies; moving sensitive data from metrics to logs does not make it safe.

### 4.2. Enable Histograms for Latency

To query p95/p99 in Prometheus, enable histograms on the corresponding `Timer` metrics. Example Spring Boot `application.properties`:

```properties
management.metrics.distribution.percentiles-histogram.app.auth.login.duration=true
management.metrics.distribution.percentiles-histogram.app.ldap.data.duration=true
management.endpoints.web.exposure.include=health,prometheus
```

Expose the Prometheus endpoint only on an administrative network or behind proper authentication. Never open metrics endpoints to the public Internet. If your platform uses another exporter or registry, configure histograms per that registry's mechanism.

## 5. Writing Alerts Based on Error Rate and Latency

With the Prometheus registry, a `Timer` named `app.auth.login.duration` is typically exported as time series such as `app_auth_login_duration_seconds_count`, `app_auth_login_duration_seconds_sum`, and `app_auth_login_duration_seconds_bucket` when histograms are enabled. Confirm exact names on the application's `/actuator/prometheus` endpoint.

### 5.1. Alerting on Dependency-Caused Login Failures

The following example rule fires when the technical error ratio in login exceeds a threshold continuously with sufficient traffic. The 2% threshold and 20 events are illustrative numbers only:

```yaml
groups:
  - name: ldap-user-impact
    rules:
      - alert: LdapLoginDependencyErrorsHigh
        expr: |
          (
            sum(rate(app_auth_login_duration_seconds_count{
              outcome=~"timeout|unavailable|tls_error|pool_exhausted|bind_service_error|error"
            }[5m]))
            /
            clamp_min(sum(rate(app_auth_login_duration_seconds_count{
              outcome!~"invalid_credentials|account_locked|policy_denied|directory_denied"
            }[5m])), 0.001)
          ) > 0.02
          and
          sum(increase(app_auth_login_duration_seconds_count{
            outcome!~"invalid_credentials|account_locked|policy_denied|directory_denied"
          }[5m])) > 20
        for: 5m
        labels:
          severity: page
        annotations:
          summary: "Login is impacted by LDAP errors"
          description: "Login technical error ratio exceeded threshold for 5 minutes. Check directory, bind, TLS, and connection pool."
```

Both the denominator and the traffic floor exclude `invalid_credentials`, `account_locked`, `policy_denied`, and `directory_denied` because user-level rejections under ACLs do not prove dependency disruption. If the app uses additional business outcomes, explicitly decide whether to exclude them from the denominator. Service-identity permission failures must be classified as config errors like `bind_service_error` so they still trigger alerts. Outcome filters must match your classifier's actual dictionary.

A minimum traffic floor reduces alerts triggered by a handful of isolated requests. On low-traffic systems, choose thresholds based on normal volume or add synthetic checks for evidence. Never set the minimum floor so high that off-peak outages go unnoticed.

### 5.2. Alerting on Slow Data Access

Added to the same `rules` group as above, this rule alerts when p95 across LDAP data operations exceeds 800 ms while requests are occurring:

```yaml
      - alert: LdapDataAccessLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(app_ldap_data_duration_seconds_bucket[5m])
            )
          ) > 0.8
          and
          sum(rate(app_ldap_data_duration_seconds_count[5m])) > 0.2
        for: 10m
        labels:
          severity: ticket
        annotations:
          summary: "LDAP data access is slow"
          description: "LDAP operation p95 exceeded 800 ms for 10 minutes. Break down by operation and inspect search, pool, network, and directory load."
```

Replace 800 ms and 0.2 requests/second with your system's latency targets and baseline. When operations have distinct latency profiles, compute histograms or rules per `operation` instead of pooling search, bind, and write under one threshold.

### 5.3. Tracking Data-Access Errors

The technical error ratio for data access can be computed similarly:

```promql
sum(rate(app_ldap_data_duration_seconds_count{
  outcome=~"timeout|unavailable|tls_error|bind_service_error|pool_exhausted|error"
}[5m]))
/
clamp_min(sum(rate(app_ldap_data_duration_seconds_count{
  outcome!~"not_found|directory_denied|policy_denied"
}[5m])), 0.001)
```

Use this expression on dashboards or as part of an alert condition. If `directory_denied` is a valid ACL outcome, monitor it separately. A sudden spike in denials warrants an alert to investigate permission changes, though not necessarily paging like an outage.

### 5.4. SLO and Error-Budget Alerting

Once SLOs exist, burn-rate alerts detect how fast the error budget is being consumed. With a 99.9% availability SLO, the period's error budget is 0.1%. Burn rate equals the observed error rate divided by the allowed error rate—for example, a 5% error rate represents a 50x burn rate against that SLO budget.

A practical design pairs short and long windows: a short window catches active severe incidents; a long window confirms sustained errors and avoids paging on brief spikes. Group alerts by service, environment, and journey so multiple instances hitting the same failure do not fire duplicate pages.

Not every threshold breach warrants a page. Tier responses clearly:

- **Page:** widespread login failure, core data-access paths down, or rapid error-budget burn.
- **Ticket:** sustained elevated latency, pool frequently near capacity, or failures in lower-priority features.
- **Dashboard:** mild shifts in `invalid_credentials`, `not_found`, or fluctuations without confirmed impact.

## 6. Combining Health Checks and Synthetic Checks

Health checks answer whether components are healthy; business SLIs answer whether users can complete their tasks. The two signals complement each other.

Spring Boot Actuator provides the health endpoint and liveness/readiness groups. Enable probes in configuration:

```properties
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,prometheus
```

Key principles:

- Liveness should reflect whether the application process is still alive. Never tie liveness directly to LDAP, because a directory outage can cause all pods to restart repeatedly without fixing the root cause.
- Readiness can consider ability to serve LDAP-dependent requests, decided per architecture. If all pods turn unready simultaneously when LDAP blips, the system may lose all serving endpoints. Use short timeouts, bound probe frequency, and evaluate behavior during directory disconnects.
- A dedicated LDAP health indicator gives dashboards visibility into dependency status. It does not replace real login and data-access measurements.
- Probes must never run deep searches, scan the directory tree, or bind using real user accounts. Use a lightweight operation, explicit timeouts, and a least-privilege check identity.

Synthetic checks simulate a small journey using a dedicated test account—for example, periodically authenticating a canary account and reading a prepared test entry. Canary results detect failures when user traffic is low. Manage the canary account's lifecycle, password, and permissions like an operational credential; never use an employee account.

If a synthetic check writes or modifies data, design test data for safe rollback and ensure repeated runs never alter business data. Prefer low-impact read or authentication journeys.

## 7. Using Logs and Traces to Find Root Causes

Metrics signal a problem; logs and traces show which requests traversed which layers and where latency occurred. Emit structured logs with fields such as:

```json
{
  "event": "ldap_operation_completed",
  "operation": "search",
  "outcome": "timeout",
  "duration_ms": 1200,
  "service": "identity-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This is a structural example, not fixed literal values. Logs can carry the trace ID to jump to the corresponding trace. Traces should include spans for authentication, borrowing from the pool, bind, and key search/read calls where instrumentable.

Never write passwords, bind credentials, raw filters containing input values, full DNs, emails, phone numbers, or personal attributes into logs/spans. When correlating events to an entity, use an approved, access-controlled correlation identifier; never place high-cardinality identifiers into metric tags.

When logging errors, store normalized error codes and exception classes at the necessary detail level. LDAP exception messages can contain DNs, filters, or user input. Before logging messages or stack traces, verify how the library formats them and enforce your application's data-scrubbing policy.

## 8. Operator Dashboards

A useful dashboard guides operators from impact to cause. Organize it into rows:

| Dashboard Row | Suggested Panels | Question Answered |
|---|---|---|
| Impact | Eligible login success rate, data-access success rate | Which user journey is impacted? |
| Traffic | Logins and operations per minute | Do errors happen during load spikes or even at low load? |
| Latency | p50/p95/p99 for login, search, read, write | Which journey is slow and when did it start? |
| Outcomes | Success, timeout, unavailable, invalid credentials, denied | Are technical errors or business outcomes rising? |
| Pool | Active, idle, pending/wait, timeouts, and context borrow time | Is the app starved for contexts or is the directory responding slowly? |
| Dependency | Health checks, canaries, connect/TLS, and server errors | Are directory, network, or connection settings showing anomalies? |

Add filters for environment, service, and operation. Panels must use consistent outcome definitions and time windows so on-call engineers do not compare ratios with mismatched denominators.

Never display only raw exception counts. A system may see many `invalid_credentials` early in the workday while remaining healthy; conversely, a small timeout ratio on a high-volume login path can impact hundreds of users. Show ratios, absolute counts, latency, and traffic side by side.

## 9. Incident Response Workflow When an Alert Fires

When a login or data-access alert fires, responders can follow this sequence:

1. **Confirm impact.** Check SLIs, affected request count, start time, and impacted instances/regions. Cross-check synthetic checks if user traffic is low.
2. **Classify outcomes.** Determine whether timeouts, `unavailable`, TLS, pool exhaustion, service-account bind failures, or business outcomes are rising. Verify `invalid_credentials` or `policy_denied` were not misclassified as technical errors.
3. **Locate the slow layer.** Use traces to compare time spent in the API, authentication provider, pool wait, bind, and LDAP search. If only total time exists, add spans or timers at missing boundaries.
4. **Inspect pool and connections.** Check active/idle/pending counts, context wait duration, timeouts, close errors, and new-connection rates. Compare pool sizing against real concurrency.
5. **Check TLS and bind identity.** Review certificate/secret rotation times, truststores, hostname verification, service-account permissions, and recent config changes. Never print secrets to logs to debug.
6. **Check directory and network.** Correlate LDAP server latency/errors, DNS, firewalls, load balancers, referrals, and topology. Check server-side limits or schema/ACL changes if errors hit only one operation group.
7. **Mitigate and verify.** Apply runbook-approved mitigations, confirm SLIs and canaries recover, then document root cause and preventive follow-ups.

Do not retry all LDAP errors identically. Retrying a read operation may be safe in some cases; retrying a bind or write can amplify load, extend request latency, or create ambiguous state if the prior write already succeeded on the server. Base retry policies on operation type, idempotency, total timeout budget, and recoverability.

## 10. Common Alert Design Mistakes

| Poor Design | Consequence | Improvement |
|---|---|---|
| Paging on every failed login | Noisy alerts from user typos or password spraying | Separate `invalid_credentials` from dependency errors; build separate security detections if needed |
| Checking only the LDAP TCP port | Port opens while bind, TLS, or search still fails | Use a lightweight health indicator and synthetic journeys |
| Measuring only total API duration | Cannot tell whether delay is in app, pool, or directory | Add timers/spans at diagnostic boundaries |
| Using username or DN as a tag | Exploding cardinality and data leaks | Use bounded `operation`/`outcome` values |
| Alerting on a single spike | Paging on noise or rare requests | Combine `for`, volume floor, and short/long windows |
| Putting LDAP health inside liveness | Mass pod restarts during a dependency outage | Separate liveness, readiness, and dependency health |
| Using one latency threshold for all operations | Search, bind, and write have different distributions | Set targets per journey or operation |
| Alerts without runbooks | Responders waste time hunting dashboards and owners | Attach dashboards, triage steps, and owning team in annotations |

## 11. Practice Exercise

A Spring Data LDAP application records the following counts over 5 minutes:

| Login Outcome | Count |
|---|---:|
| `success` | 4,700 |
| `invalid_credentials` | 250 |
| `timeout` | 35 |
| `unavailable` | 15 |

And 10,000 data-read operations: 9,850 succeeded, 100 `not_found`, 30 `directory_denied`, and 20 `timeout`.

Complete these tasks:

1. Calculate the login technical error ratio if `invalid_credentials` is excluded from the denominator. State your denominator clearly.
2. Identify which data-access outcomes belong in the technical availability SLI and which should be tracked separately.
3. Write an alert for search timeout ratio exceeding a threshold over 10 minutes, including a minimum traffic condition.
4. Propose two pool metrics that help distinguish a slow directory from an application unable to acquire contexts.
5. Explain why username, DN, or raw filters must not be used as labels.

### Suggested Answers

For login, the eligible denominator is `4,700 + 35 + 15 = 4,750`; technical errors total `50`, giving an error ratio of roughly `1.05%`. `invalid_credentials` is tracked separately because it does not indicate directory unavailability.

For data access, `timeout` is a technical error. `not_found` is normally a valid business outcome; `directory_denied` should be evaluated against ACL policy and can have its own metric. If the product's SLI treats permission denials as service impact, define a separate business SLI.

A search alert should filter `operation="search"`, compute the ratio of `timeout` outcomes over eligible searches, set `for: 10m`, and require a minimum search count in the window. Both threshold and volume floor should reflect SLOs, baselines, and minimum traffic needing protection.

Two helpful pool metrics are borrowed contexts (`active`) and context acquire wait time (`wait`); you can also add idle contexts (`idle`), waiter count, or borrow timeouts. If pool wait time rises while LDAP server latency stays flat, the bottleneck likely sits in the pool or context lifecycle. If the pool has zero wait while search duration climbs, inspect the directory, network, and query filters.

Usernames, DNs, and raw filters have large, constantly changing value sets and can contain sensitive data. They inflate cardinality and create data-exposure risks. Use `operation`, `outcome`, `service`, and `environment` to slice metrics.

## 12. Pre-Production Alerting Checklist

- [ ] Critical login and data-access journeys are identified.
- [ ] Outcome dictionary is aligned across authentication service, Spring LDAP, and dashboards.
- [ ] Credential/policy rejections are separated from technical dependency failures.
- [ ] SLIs, denominators, measurement windows, and SLOs are agreed with service owners.
- [ ] Metrics use bounded tags without usernames, DNs, passwords, or raw filters.
- [ ] Histograms are enabled for timers needing p95/p99, and metrics endpoints are secured.
- [ ] Alerts use baseline-backed thresholds, `for` durations, and appropriate traffic floors.
- [ ] Liveness does not depend directly on LDAP; readiness and dependency health follow clear policies.
- [ ] Safe synthetic checks cover low-traffic or zero-traffic periods.
- [ ] Dashboards show impact, traffic, latency, outcomes, and pool status.
- [ ] Every critical alert links to an owner, runbook, and recovery verification steps.
- [ ] Alerts have been tested in a test environment by simulating timeouts, bind failures, TLS errors, and pool exhaustion.

## Further Reading

- Spring Boot Actuator: Health, liveness/readiness probes, metrics, and Prometheus endpoint.
- Micrometer: `MeterRegistry`, `Timer`, histograms, and registry naming conventions.
- Spring LDAP: `LdapTemplate`, `ContextSource`, and connection pooling configuration.
- Prometheus: histogram quantiles, alerting rules, `rate`, `increase`, and error budgets/burn rates.

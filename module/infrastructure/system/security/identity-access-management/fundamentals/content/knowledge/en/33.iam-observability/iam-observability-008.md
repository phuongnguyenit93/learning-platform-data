# Directory latency

## 1. What is directory latency in IAM?

In IAM, a **directory** is a service that stores and looks up identity data, such as an LDAP directory, an enterprise directory system, or an identity store service accessed by the authentication platform. Directory latency is the time required to complete a defined interaction with that service.

A directory can provide account info, active status, organizational attributes, groups, and data needed for access decisions. Therefore, directory latency can directly affect login times, session issuance, attribute mapping, or authorization checks.

For example, a user enters credentials into an application. The IAM service needs to find the account, verify the credentials, and fetch groups for authorization. If the group-fetching step drags on, the user still experiences a slow login even if the credential-verification step is very fast.

The first key point is defining **which interaction is being measured and from which location**. The search time logged by the directory server and the time the IAM client waits for the result are not the same measurement.

## 2. Latency scopes to distinguish

A single login journey can contain multiple layers of time:

| Measurement scope | Illustrative start and end points | Question answered |
| --- | --- | --- |
| End-to-end login | IAM receives transaction until outcome per flow contract | How long must the user or application wait? |
| Logical identity lookup | Start fetching identity data until sufficient data or error end | How much does the directory dependency contribute to the transaction? |
| Connection pool wait | Request connection until granted or wait timeout | Is the client bottlenecked on connection resources? |
| Connection setup | Start establishing until connection ready per measurement definition | Are DNS, network, or security handshakes adding latency? |
| Client-side directory operation | Send operation until terminal result or timeout | How long does one directory call take from IAM's side? |
| Server-side processing | Server receives operation until processing finishes per server logs | Is the directory processing queries slowly? |

Do not assume a metric named `directory_duration` includes every row in the table. One library may start the timer after acquiring a connection; another may include pool wait time. Document boundaries clearly so readers do not draw wrong conclusions.

A client-side measurement typically includes transmitting the request, waiting for the server, and receiving the response. Client time exceeding server processing time is not enough to conclude the server is reporting inaccurately: the difference may lie on the network, in queues, or on the client side.

### Clocks and timestamps

Measure durations within a single process using a monotonic clock—a clock meant for measuring elapsed intervals that is not shifted like system wall-clock time. Do not subtract absolute timestamps between two machines to compute latency without controlling clock skew.

Distributed traces link steps together; local span durations still need consistent measurement. Time synchronization helps correlate logs, but does not replace defining start and end points properly.

## 3. Separating by operation type and outcome

Directory operations serve different purposes and have different latency distributions.

| Operation type | Role in IAM flow | Points to observe |
| --- | --- | --- |
| Bind or credential verification per integration mechanism | Establish authentication context or verify login credentials | Separate service-account binds from user verifications if possible |
| Account search | Locate identity record and needed attributes | Search scope, filters, attribute count, result count |
| Group or membership search | Collect groups for permission mapping | Nested groups, query counts, expansion limits |
| Attribute modify or update | Support identity lifecycle management | Write latency, write outcome, and sync confirmation |
| Connection keepalive or health check | Support connection pool operations | Separate from business queries to avoid artificially improving figures |

These operation names illustrate possible interaction types. Real systems may use APIs instead of LDAP or have different verification mechanisms. Keep the same observability principle: classify by meaningful intent with a bounded set of values.

A query returning “account not found” can be a normally completed directory operation, even if the login transaction is rejected. Likewise, invalid credentials are a different outcome from lost connectivity or timeouts. Lumping all of them into a single `error` label makes it hard for operations to separate infrastructure failures from expected business outcomes.

An illustrative outcome set could be:

```text
success
not_found
invalid_credentials
timeout
connection_error
server_error
cancelled
```

Do not mechanically apply every outcome to every operation. What matters is recording outcomes accurately and stating clearly which outcomes count as dependency errors in each report.

## 4. One call vs. one complete identity lookup

A single logical identity lookup can trigger multiple physical calls:

```text
Logical identity lookup
  → find account
  → fetch direct groups
  → expand nested groups
  → read next page of results
  → aggregate data to apply policy
```

If you only measure individual directory requests, every request may look relatively fast while the overall journey remains slow due to the high number of requests. For example, one login requires 30 sequential queries at 40 ms each. Query wait time alone is roughly 1.2 seconds, excluding application processing.

For paginated searches, distinguish per-page time from the time to complete the entire needed result set. Returning the first page quickly does not mean the identity-fetching step is finished.

Retries also make a difference. Suppose three attempts take 250 ms, 250 ms, and 200 ms, with two 100 ms backoffs between them. The duration of the logical request is about 900 ms, even though no single attempt exceeded 250 ms.

Therefore, maintain two perspectives:

- **Per attempt:** used to detect connection errors, slow servers, and actual load on the directory.
- **Per logical request:** includes related attempts and wait intervals, used to understand impact on the IAM transaction.

If an operation requests data from multiple sources in parallel, end-to-end time depends on the execution path that determines when sufficient data is available. Do not sum all parallel span durations to infer how long the user waited.

## 5. Reading latency distributions instead of averages alone

Averages can hide a small group of very slow queries. In IAM, that group might include users belonging to many groups, an application with broad filters, or a geographic location far from the directory.

Complementary quantities:

| Quantity | Operational meaning |
| --- | --- |
| Operation count | Shows whether sample size is large enough and traffic changed |
| Average | Shows the mean time cost of the sample set |
| p50 | Describes the middle region of the distribution |
| p95, p99 | Helps observe the slow tail of the distribution |
| Timeouts and connection errors | Shows operations that did not receive normal results |
| In-flight requests | Helps detect queuing or bottlenecks before completion |

An illustrative example has 1,000 operations: 950 take 20 ms, while 50 take 2,000 ms. The average is:

```text
(950 × 20 + 50 × 2,000) / 1,000 = 119 ms
```

The figure 119 ms poorly describes the experience of the 50 slow operations. Distribution charts or tail percentiles reveal that difference. Specific percentile values also depend on calculation or estimation methods, especially when using histograms.

Do not add `p95(pool_wait)` to `p95(search)` to infer `p95(login)`. Samples at the 95th percentile of each step may belong to different transactions. To know the login percentile, measure login duration directly.

When aggregating across instances, do not average p95s. Aggregate compatible distributions first and then compute percentiles, or compute from appropriate transaction data.

## 6. Timeouts, pending operations, and missed errors

Metrics recording only successful queries easily produce misleading dashboards. If the slowest queries all time out and are omitted from the histogram, success p95 can drop while users face more errors.

Record terminal duration by outcome group, including timeouts and cancellations where possible. For timeouts, this duration is how long the client waited until terminating the call; it is not when the directory actually finished server-side processing.

Unfinished operations do not yet appear in completion-duration histograms. When a directory hangs, also watch in-flight operations, pool-pending requests, and current wait age if available. Do not wait for completion histograms to reflect the full outage.

A shorter timeout does not mean a faster directory. It may only make the client wait less before returning an error. Any timeout change must be evaluated alongside success rate, retry counts, and logical request duration.

In IAM flows, decisions when the directory is unresponsive must follow designed authentication and authorization policies. Never treat dependency errors as valid accounts, skip permission checks, or extend access just to improve latency numbers.

## 7. Illustrative metric set and queries

A metric design may include:

```text
iam_directory_operation_duration_seconds
  Histogram of single-call duration, with operation and outcome.

iam_directory_lookup_duration_seconds
  Histogram of logical identity lookup duration, including related attempts.

iam_directory_pool_wait_duration_seconds
  Histogram of time requesting a connection until granted or erroring.

iam_directory_inflight_operations
  Gauge of operations currently executing on the client.

iam_directory_pool_pending_requests
  Gauge of requests waiting for a connection.
```

These are illustrative application-defined names, not default metrics of every IAM product. Keep the `seconds` unit consistent; the UI can convert to ms for readability.

Assuming a classic Prometheus histogram with `_bucket`, `_sum`, and `_count` series, a p95 query by operation type over a 5-minute window can be written as:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(iam_directory_operation_duration_seconds_bucket[5m])
  )
)
```

This query combines outcomes into the same distribution and returns seconds. You can filter to one outcome for investigation, but label the dashboard clearly—such as “successful search p95”—and display errors and timeouts beside it.

Average latency by operation:

```promql
sum by (operation) (
  rate(iam_directory_operation_duration_seconds_sum[5m])
)
/
sum by (operation) (
  rate(iam_directory_operation_duration_seconds_count[5m])
)
```

Proportion of calls ending in timeout:

```promql
sum(rate(iam_directory_operation_duration_seconds_count{
  outcome="timeout"
}[5m]))
/
sum(rate(iam_directory_operation_duration_seconds_count[5m]))
```

Numerator and denominator must share the same application, environment, directory, and operation scope when filters apply. When the denominator is 0, display a no-sample state instead of concluding the rate is 0. When metrics fail to collect, display missing telemetry rather than treating the directory as healthy.

Aggregated instances must use compatible bucket configurations. Histograms need enough bucket resolution around latency levels of interest; overly sparse buckets make percentiles less useful for investigation. Choose windows and minimum sample conditions suited to actual traffic.

### Bounding labels and sensitive data

Useful labels can include environment, pre-configured directory name, operation, and outcome. Value sets should be finite and managed.

Do not place usernames, emails, user distinguished names, full filter strings, transaction IDs, or tokens into metric labels. They create many time series and can expose identity data. Do not log passwords, bind secrets, or credentials in metrics, logs, or traces.

Traces used for reconciliation should use correlation IDs and sanitized operation descriptions. For example, `lookup_user_by_login` is a stable intent name, whereas filters containing actual login values generally should not appear in routine observability data.

## 8. Example analysis of a slow login

A trace records the following sequential execution path. Durations are illustrative only:

| Step | Duration |
| --- | ---: |
| Wait for connection from pool | 180 ms |
| Establish new connection | 120 ms |
| Service account bind | 80 ms |
| Account search | 300 ms |
| Fetch group info | 120 ms |
| Remaining IAM processing | 50 ms |
| Total | 850 ms |

In this example, the total equals 850 ms because steps are assumed to run sequentially without overlap and cover the entire transaction. Do not apply that addition if spans are nested or run in parallel.

If tracking only the 300 ms search, operations misses 300 ms from pool wait and connection setup. If the server reports the search took only 40 ms, correlate the exact request to locate the remaining time: network, response reading, queues, or measurement-boundary differences.

An investigative conclusion should cite concrete evidence, such as: “pool wait time rose concurrently as active connections hit the limit; new connections also rose after deployment.” That is far better than a generic conclusion “directory is slow” before locating where latency occurs.

## 9. Common causes to cross-check

| Symptom | Cause group to check | Additional evidence |
| --- | --- | --- |
| Pool wait rises, pending requests rise | Connections held too long, insufficient capacity, or traffic spike | Active connections, connection hold time, concurrent requests |
| Connection setup rises | Connections recreated frequently, slow DNS, or slow TLS handshake | New-connection rate, connection errors, routing and certificate changes |
| Search for one purpose is slow | Broad search scope, expensive filters, or returned attributes | Server time, result count, page count, sanitized query patterns |
| Logical group fetch slow while individual calls fast | Many calls or sequential group expansion | Calls per transaction, expansion depth, group count |
| Only one deployment region slow | Network distance, routing, or directory endpoint selection | Latency by region, network errors, actual endpoint |
| Logical lookup rises alongside retries | Transient errors or timeouts misaligned with flow budget | Per-attempt outcomes, backoff, total transaction time |
| Success p95 low while timeouts rise | Successful samples do not reflect slow failures | Distribution by outcome, in-flight operation counts |

These symptoms are investigative hypotheses, not automatic conclusions. For example, increasing pool size can lower client wait time while simultaneously pushing more load onto the directory. Identify where the limit sits before making changes.

If using a connection pool with operations that alter a connection's authentication context, ensure connection management preserves the right context per request. Reusing connections must never mix identities or permissions across transactions.

## 10. Latency, caching, and correctness of access decisions

Caching can reduce directory calls, yet metrics must be read across both hits and misses. When hits increase, login latency can drop while directory processing speed remains unchanged. Conversely, a small miss slice can continue experiencing high latency.

For attributes and groups used in authorization, cached data also ties to when a permission change takes effect. A disabled account or revoked group may require cache refresh or invalidation mechanisms aligned with system policy.

Read latency also differs from data replication lag. A directory may respond quickly while a replica serves stale data. In that case, latency metrics look great even though account lifecycle changes have not reached the decision point.

Therefore, directory observability for IAM must ask three independent questions:

1. Did the operation complete within the expected time?
2. Did the operation succeed per business and technical contracts?
3. Is the data used for decisions fresh enough per policy requirements?

Do not optimize the first question by ignoring the other two.

## 11. Setting thresholds based on the IAM flow budget

No single latency threshold fits every directory. Appropriate levels depend on deployment topology, operation type, load, and the caller flow's time budget.

If login has an agreed time budget, the directory portion must be viewed alongside other dependencies like step-up auth, session stores, and token handling. Per-attempt timeouts, retry counts, and backoffs must fit within the transaction's remaining deadline; do not let each layer independently consume the entire budget.

Alerts should combine tail latency, sufficient sample volume, persistence duration, timeouts or errors, and login impact. Cyclical fluctuations such as start-of-business-day peaks should be evaluated against corresponding baselines.

A useful dashboard places p95/p99 by operation beside traffic, timeouts, pool wait, in-flight requests, and end-to-end login time. This layout reveals whether the directory is processing slowly, the client is waiting on resources, or the overall flow is issuing too many calls.

The operational goal is to keep IAM transactions responsive with trustworthy identity data, while pinpointing sources of slowness clearly enough to investigate and remediate.

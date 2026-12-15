# Token issuance latency

## 1. What does token issuance latency reflect?

**Token issuance latency** is the time required to process a token issuance request within a defined measurement boundary. This metric shows how long a user or workload waits to receive credentials for the next step, while helping pinpoint bottlenecks in identity services and dependent components.

In an IAM system, token issuance can occur when an application exchanges an authorization code, uses a refresh token, or when a workload uses a supported grant to obtain an access token. A single processing flow may create an access token and—depending on protocol, grant, and policy—other token types as well. Do not assume every request creates an access token, ID token, and refresh token.

A number like “token issuance took 120 ms” is meaningful only when answering:

- Is it measured from the client side or inside the authorization server?
- Does it start before or after the request waits in a queue?
- Does it end when the token is created, when the response is written, or when the client receives the full response?
- Which grant, client group, and outcomes (success only or including errors) are measured?
- How are timed-out or unfinished requests observed?

Low latency supports user experience and operability, yet does not prove the issued token carries the right permissions. This metric must accompany success rates, errors, permission controls, and telemetry health.

## 2. Distinguishing token issuance from related activities

Do not lump all identity-related activities into a single latency metric.

| Activity | Typical scope | Why separate |
|---|---|---|
| Interactive login | Redirects, credential entry, MFA, federation, and session completion | Includes human interaction wait time |
| Token issuance request processing | Checking request and grant, applying conditions, creating token, returning result | Main scope of this lesson |
| Token verification at resource server | Validating token on a resource access request | Occurs when using already-issued credentials |
| Introspection | Querying a service for token status and attributes | A distinct type of dependency call |
| Token revocation | Processing requests to invalidate credentials per supported mechanism | Different goal and execution path from issuance |
| Verification key fetching | Retrieving public key info to verify signatures | Does not mean a new token was created |

For example, a user spends 25 seconds entering an MFA code, then the application takes 90 ms to exchange the authorization code. Latency of the code-exchange step may be 90 ms; end-to-end login time is much larger. Adding 25 seconds into the token issuance metric distorts the measurement's meaning.

Conversely, if a client takes 2 seconds to receive a token while the authorization server records only 80 ms, look at network, proxies, queues outside the measurement point, or retries. One cannot immediately conclude either side's numbers are wrong.

## 3. Setting clear measurement boundaries

### 3.1. Client perspective vs. server perspective

Two complementary measurements can be maintained:

```text
Client starts a call
    -> network / proxy / queue
    -> server receives request at measurement point
    -> validate request, grant, and issuance conditions
    -> build token payload, sign, or persist required state
    -> build response
    -> network / proxy
Client receives full response or ends with error
```

| Measurement | Illustrative start point | Illustrative end point |
|---|---|---|
| Client attempt duration | Before sending a request | Full response received or call terminates with error |
| Server request duration | Middleware receives request | Framework confirms response handling finished at measurement point |
| Issuance processing duration | Start of token issuance business logic | Processing complete and business result produced |
| Signing duration | Before signing operation | Signing operation completes or errors |

These names are design examples, not mandatory names from any product.

Application middleware typically cannot see time a request spent waiting at a load balancer before entering the app. Similarly, “handler returned” may occur before the response finishes transmitting. Dashboards must state actual boundaries and avoid labeling an internal segment as “end-to-end”.

### 3.2. Attempts vs. operations with retries

A client operation can comprise multiple calls:

```text
Token acquisition operation
    attempt 1: 700 ms -> timeout
    retry backoff: 200 ms
    attempt 2: 100 ms -> success

Operation duration: about 1,000 ms, excluding other overhead
Successful attempt latency: 100 ms
```

Storing only the successful attempt hides the client's actual wait time. Separate per-attempt metrics from client-operation metrics if retries need tracking.

This example only illustrates measurement. Whether retries are safe or permitted depends on grant type, single-use credential properties, and service contracts. Do not apply a single retry policy to all token requests.

### 3.3. Clocks and units

Measure durations within a single process using an appropriate monotonic clock. This avoids measurements being skewed by wall-clock adjustments.

Wall-clock timestamps remain useful for correlating events across systems, yet one should not subtract timestamps from two different machines and assume the difference is exact latency. Clock skew can produce inaccurate or negative results.

Choose a consistent storage unit, such as seconds, and convert to ms on dashboards if desired. Metric names, charts, and alert thresholds must reflect the unit consistently.

## 4. Tracking outcomes alongside duration

A request that finishes quickly because client credentials are invalid cannot be treated as fast, successful token issuance.

An illustrative operational taxonomy:

| Outcome | Meaning at measurement point |
|---|---|
| `success` | Met token issuance conditions and produced a successful response per contract |
| `rejected` | System rejected request or grant by intentional decision |
| `error` | Processing failed due to internal or dependency error |
| `timeout` | Measurement point could determine operation ended due to timeout |
| `cancelled` | Measurement point detected operation cancellation |

These are lesson-defined operational groups to explain observability; they are not a protocol's error-code list. Each implementation must map actual outcomes consistently to operational groups.

Outcome also depends on perspective. A client may time out while the server continues processing and records success. The two measurements describe two different events. Correlate traces or logs during investigation rather than forcing both to always match.

Do not infer success solely from an HTTP code if the contract also requires validating the response. On the client side, reading or decoding the response can fail even if the server issued a token. Server and client metrics must preserve their distinct meanings.

Include at least:

- Duration distribution of successful requests.
- Duration distribution of unsuccessful outcomes at the measurement point.
- Request counts by outcome and arrival rate.
- In-flight or queued request counts, if observable.

If a process terminates before recording completion metrics, that request may be missing from the histogram. Monitoring restarts, started requests, completions, and collection status helps spot such gaps.

## 5. Histograms and percentiles

### 5.1. Why averages are not enough

Suppose 100 successful requests have the distribution:

```text
95 requests: 50 ms each
 5 requests: 2,000 ms each

Average = (95 × 50 + 5 × 2,000) / 100
        = 147.5 ms
```

An average below 150 ms can still coexist with a group of requests waiting 2 seconds. Therefore, inspect the tail of the distribution—typically via p95 or p99—alongside sample counts and histograms.

A p95 percentile describes a mark not exceeded by roughly 95% of observed values under the estimation method used. A percentile is not a guarantee that every user group or every instance experiences that exact proportion.

With few samples, p99 is volatile and sensitive to estimation method. Do not compare p99 from a handful of requests against p99 from millions of requests while ignoring sample-volume differences.

### 5.2. Choosing buckets for operational questions

An illustrative set of bucket boundaries, in seconds:

```text
0.010; 0.025; 0.050; 0.100; 0.200;
0.300; 0.500; 1.000; 2.000; 5.000; +Inf
```

These values are not universal IAM thresholds. Choose them according to expected latency, service targets, and segments of the distribution needing resolution.

If an illustrative target is “complete within 300 ms,” a bucket at 0.300 seconds directly counts observations not exceeding that mark for histograms with matching buckets. If using another histogram mechanism, understand exactly how it represents and estimates thresholds.

Overly sparse buckets make tail analysis difficult. Too many buckets across many label combinations raise storage and ingestion costs.

### 5.3. Aggregating properly across instances

Do not average the p95 or p99 of individual instances and call the result the system-wide percentile. Percentiles do not add or average that way.

To find a system-wide percentile, aggregate compatible distribution data within the same window and scope first, then compute the percentile from the aggregated distribution. For bucketed histograms, bucket boundaries and metric semantics must match.

Similarly, system-wide average duration must be computed from total duration divided by total observations, not an unweighted average of instance averages across uneven traffic.

Retain the ability to inspect individual regions or instance groups. A global percentile can hide an outage affecting only a small traffic slice.

## 6. Designing metrics and labels

A custom histogram might be named:

```text
iam_token_request_duration_seconds{
    environment="production",
    grant_class="client_credentials",
    issuer_group="workforce",
    region="region_a",
    outcome="success"
}
```

This is a custom example. `grant_class` should be mapped from recognized grant types into a bounded value set; requests containing arbitrary or unsupported values must not generate unbounded new labels.

Commonly helpful dimensions are grant type, region, issuer group, client group, and outcome. Add dimensions only when there is a specific operational question to answer, a reliable data source, and clear value bounds.

Do not place the following per-request data into labels:

- Access tokens, refresh tokens, authorization codes, or client secrets.
- Subject ID, email, username, or session ID.
- Trace ID or request ID.
- Full URLs, arbitrary exception messages, or response bodies.
- Individual tenants or clients if the value set is large and highly dynamic.

Client ID may not be a secret, yet still raises cardinality and can reveal system topology. Use controlled client groups or access-controlled detailed investigation methods when appropriate. Hashing an ID does not reduce the number of distinct values.

Trace ID can link an observation to a trace using an appropriate mechanism, such as exemplars, rather than becoming a label dimension across all time series. Linking mechanisms must still respect telemetry access permissions.

## 7. Breaking down the token issuance path

A token issuance request may pass through the following work, depending on implementation:

```text
Ingest / queue
    -> validate syntax and client config
    -> authenticate client if flow requires
    -> verify grant and related state
    -> apply scope, audience, and issuance conditions
    -> fetch attributes needed for claims
    -> build / sign token or persist token state
    -> record state and audit per design
    -> return response
```

Not every system executes steps in this exact linear order. Some steps may run in parallel, be cached, or live in another service.

| Segment to observe | Observable symptom | Direction to check |
|---|---|---|
| Queue or thread pool | Wait time rises as load grows | Queued requests, concurrency limits, CPU |
| Client, grant, or session store | Slow queries or waiting for connections | Query latency, connection pool, locks |
| Identity attribute source | Only certain request groups are slow | Attribute source, caches, calls per request |
| Token signing | Slow signing spans, rising key-service queues | Key service, connections, throughput capacity, key rotation timing |
| Refresh token state store | Slow refresh flow or contention | Atomicity, transactions, indexes, contention |
| Audit or telemetry | Requests slow when write pipeline backs up | Backpressure and mandatory write contracts |
| Response delivery | Server finishes while client still waits | Proxies, connections, response size, and timeouts |

Span durations do not necessarily sum to total request duration. Nested spans will be double-counted if summed mechanically; parallel spans overlap in time. Inspect the execution path and critical wait dictating completion time.

Sampled traces help explain specific slow requests. They do not automatically represent the entire distribution. Complete counting metrics or a measurement method with clear sampling properties are needed to evaluate ratios across all traffic.

## 8. Separating traffic to avoid misinterpretation

### 8.1. Grant types and execution-path characteristics

Authorization code, refresh token, and client credentials can have different processing costs. Comparing them only via one combined chart easily misleads.

For example, the latency of each grant stays constant while the share of a slower flow grows. The system-wide average still rises even though no component suffered a performance regression.

Tracking both overall distributions and grant slices distinguishes traffic-mix shifts from regressions on the same execution path.

### 8.2. Warm-up, caches, and key rotation

After a restart, cold caches or initial connections to a signing service can slow some requests. Key rotations, client config changes, or claims-mapping updates can also affect the execution path.

Annotate deployments and configuration changes on dashboards to aid correlation. Two events occurring at the same time only form a hypothesis; inspect traces, dependency metrics, and affected scope before concluding.

Do not strip all slow startup samples from dashboards just to make charts look better. Even with separate warm-up metrics, understand their impact on real requests.

### 8.3. Token demand and client behavior

A workload requesting a new token for every business request can create heavy issuance load. Many instances starting or refreshing simultaneously can also create traffic spikes.

Observing request rates, active clients by group, and retry ratios helps spot these patterns. If tuning client token reuse or refresh scheduling, adhere to lifetimes, usage contexts, and credential-protection policies.

Do not extend token lifetimes indefinitely, share tokens across prohibited boundaries, or skip permission checks just to reduce issuance load.

## 9. Dashboards and latency targets

A useful dashboard should place signals close together:

| Signal group | Question to answer |
|---|---|
| Request rate by grant | Did traffic shift or concentrate on one flow? |
| Outcomes and success rate | Are clients actually receiving needed results? |
| p50, p95, p99, and histograms | How long are most requests and the tail waiting? |
| Timeouts, cancellations, and retries | Are slow failures being hidden? |
| In-flight requests and queues | Is unfinished work piling up? |
| Dependency latency and resources | Which segment may be limiting throughput? |
| Telemetry collection quality | Is data missing, delayed, or losing sources? |

### 9.1. Example of an SLI for successful completion time

Suppose a service team sets an illustrative target: eligible requests in the chosen scope must issue a token successfully and complete within 300 ms at the published server measurement point.

```text
good = eligible requests that
       issued a token successfully and had duration <= 300 ms

eligible = total classified eligible requests

SLI = good / eligible
```

“Eligible” criteria must be defined upfront: which environment, which flow types, and how valid rejections, technical errors, and timeouts are handled. Do not exclude internal errors from the denominator just because the system failed to complete the request.

In an illustrative window of 10,000 eligible requests:

```text
9,700 succeeded within 300 ms
  200 succeeded but slower than 300 ms
  100 ended in observed error or timeout

SLI = 9,700 / 10,000 = 97%
```

If considering only successful requests, the calculation would be `9,700 / 9,900`, about 97.98%. That number answers a different question and omits failed requests.

The 300 ms threshold and percentages here only illustrate how to define an SLI; they are not universal requirements for all IAM systems.

### 9.2. Hung requests and missing data

Completion histograms usually do not include requests still in progress. If many requests hang for a long time, percentiles of finished requests can actually look better than reality.

Concurrently watch in-flight requests, request age if available, timeouts, and client metrics. Requests that never record completion at the measurement point are a blind spot that measurement design must address.

When there are no observations in a window, display “no data” or “no requests,” depending on supporting evidence. Do not show 0 ms latency and interpret it as instant service response.

### 9.3. Impact-based alerting

An alert can evaluate slow-request ratios, sample counts, persistence duration, and flow impact. Monitoring both short and long windows helps separate brief spikes from sustained degradation.

Do not use an isolated p99 jump on a tiny sample as sole evidence. At the same time, do not ignore administrative flows or critical workloads simply due to low traffic; those groups may need synthetic checks or dedicated event-based alerts.

Success-only metrics remain useful for performance investigation, but must sit beside errors and timeouts to avoid alerting “no longer slow” merely because slow requests turned into failures.

## 10. Workflow for investigating a latency spike

1. **Verify the measurement.** Check units, windows, buckets, start/end points, labels, and instrumentation changes.
2. **Assess impact.** Compare client vs. server latency, successes vs. errors, timeouts, and in-flight counts.
3. **Scope down.** Slice by grant, deployment region, client group, issuer, and service version across controlled dimensions.
4. **Check traffic.** Look at load increases, retries, simultaneous client startups, or flow-mix shifts.
5. **Analyze execution path.** Use traces and dependency metrics to find dominant waits without double-counting spans.
6. **Correlate changes.** Check deployments, key rotations, claims configs, data stores, and related services.
7. **Remediate and re-measure.** Check latency, success rate, timeouts, and security conditions after the change.

For example, server p95 jumps from 80 ms to 500 ms after a deployment. Request rate is unchanged, yet traces show each request calling the attribute source three times instead of once. Token-signing spans remain steady.

A reasonable hypothesis is that the attribute-fetching path recently changed or loops unnecessarily. Inspect deployment changes and attribute-source responses rather than immediately scaling signing service resources. If reducing call counts, preserve the exact required claims set and issuance conditions.

Another scenario: server p95 remains around 80 ms while client p95 hits 2 seconds and retries rise. Investigation shifts to network, proxies, timeouts, queues outside the server measurement point, or differences in the observed request sets.

## 11. Principles for improving performance within IAM boundaries

When bottlenecks are evidenced, actions can include eliminating redundant work, optimizing queries, tuning pools, distributing load, or controlling retries. Every change must preserve authentication and authorization contracts.

- Configuration or attribute caches must have appropriate scope, TTL, and refresh mechanisms; stale permission data can produce wrong decisions.
- Scaling signing capacity must preserve proper key management; do not export private keys or weaken signing mechanisms just for a better number.
- Tuning concurrency must consider data store and key service limits; pushing more requests into an already saturated dependency can increase latency.
- Audit logging changes must respect system requirements; do not silently drop mandatory records when pipelines slow down.
- Changing token lifetimes, scopes, or grant checks is a security and functional change, not a pure latency optimization.

Issuing tokens faster is valuable only if the token still belongs to the right principal, the right client, the right audience, and the authorized scope.

## 12. Data protection and instrumentation verification

Telemetry can expose details about applications, identity sources, and critical dependencies. Dashboards, logs, and traces require need-to-know access controls, with governed retention and export capabilities.

Do not capture request or response bodies containing tokens by default. Redaction must occur before sensitive data enters telemetry storage, not merely masked in the UI. Avoid logging authorization headers, secrets, authorization codes, cookies, and other credentials.

The following scenarios help verify measurement accuracy:

| Scenario | Expected observational result |
|---|---|
| Token issued successfully | Exactly one completion recorded at each defined measurement point |
| Client credential or grant rejected | Rejected outcome separated from success |
| Signing service slow | Request latency and corresponding span reflect wait time |
| State store fails | Error outcome recorded, not merely a missing success sample |
| Client times out while server continues | Both views preserved and correlatable during investigation |
| Operation involves multiple retries | Attempt metrics and operation metrics not mixed |
| Requests still hung | In-flight signal present; completion histogram not mistaken for full reality |
| Process restarts mid-request | Completion gap detectable via related signals |
| No requests in window | Not interpreted as 0 ms latency |
| One instance slow with small traffic | Appropriate slicing still detects it |
| Label or bucket changes | Incompatible distributions not aggregated as the same measurement |
| Logs and traces enabled for investigation | Credentials do not appear in collected data |

Token issuance latency must be interpreted alongside measurement boundaries, outcomes, request volume, and unfinished work. Combining client, server, and dependency views locates slowness accurately while upholding the authentication, authorization, and credential-protection rules of the IAM system.

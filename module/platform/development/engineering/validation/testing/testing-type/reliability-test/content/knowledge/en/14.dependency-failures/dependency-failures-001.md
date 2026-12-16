# Dependency Unavailable, Slow Responses, or Partial Failures

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), an application rarely operates in isolation. Business journeys frequently call databases, payment services, identity systems, partner APIs, message brokers, object storage, or search services. When a dependency becomes unavailable, responds slowly, or completes only part of its work, failures can propagate across layers and degrade the entire journey.

This lesson explains how to identify and test three common failure categories: dependencies that are unreachable or refuse service; dependencies that respond slowly or time out; and dependencies that return missing, malformed, inconsistent, or partially completed data. The focus is on determining actual business outcomes, bounding wait times, classifying errors, controlling retries and fallbacks, protecting resources, and gathering evidence to evaluate SLIs/SLOs and recovery capability.

After this lesson, you will be able to:

- Classify connection errors, protocol errors, HTTP errors, timeouts, and abnormal business responses.
- Distinguish between dependency unavailability, slow responses, and partial failures.
- Design timeouts based on the end-to-end time budget of a journey.
- Determine which errors can be retried, which require fallback, and which require reconciliation.
- Validate returned data for structure, completeness, validity, and consistency.
- Build fault injection and dependency simulation to reproduce failures in a controlled manner.
- Assess impacts on latency, error rate, throughput, backlog, data, and SLIs/SLOs.
- Verify that the system recovers after a dependency returns to normal.

## 1. Role of Dependencies and Failure Scope

A dependency is any component that a service needs to call or receive data from in order to complete a journey. A dependency may reside within the same system or belong to an external provider. A dependency can supply data, perform write operations, authenticate identities, store files, forward events, or handle a business step.

For example, an order placement journey may include:

1. The API receives the request and authenticates the user.
2. The inventory service checks and reserves stock.
3. The payment service requests the payment gateway to process the transaction.
4. The order service records the order.
5. The message broker forwards events to notification and analytics systems.
6. The search service updates lookup data.

Each dependency has different failure modes and criticality levels. If the product recommendation service is unavailable, the application can omit recommendations while still allowing order placement. If the inventory check system cannot confirm stock quantities, the application must not confirm the order. If the payment gateway times out after receiving the request, the outcome may be undetermined and require reconciliation before retrying.

Therefore, you should not apply a single generic failure behavior to every dependency. You must identify which dependencies are mandatory, which can be substituted, which can be processed asynchronously, and which produce side effects that cannot be arbitrarily repeated.

### 1.1 Three Main Scenario Groups

| Scenario Group | Symptoms | Primary Risks |
|---|---|---|
| Unavailable | DNS failure, connection refused, connection reset, HTTP 5xx, service unavailable, open circuit breaker | Requests cannot complete or failures propagate to the caller |
| Slow response | Increasing latency, hanging requests, growing wait queues, client or gateway timeouts | Threads, connections, and requests accumulate; retries amplify load |
| Partial failure | Missing fields, missing records, partial results, stale data, a failing partition, incomplete business state | The caller misinterprets data or confirms an incorrect business outcome |

All three groups can occur simultaneously. A dependency may respond slowly and then time out, or return HTTP 200 with only partial data in the payload. Classification must rely on evidence at both the transport/communication layer and the business layer.

### 1.2 Distinguishing Dependency Failures from Caller Failures

Not every failed request proves that the dependency is at fault. The caller may send invalid data, configure too short a timeout, exhaust its local connection pool, or encounter DNS errors in its own environment.

When investigating, compare:

- the health status and metrics of the dependency;
- errors on the client calling the dependency;
- DNS, TLS, network path, and gateway;
- the number of requests sent, requests received by the dependency, and responses returned;
- logs/traces on both sides if available;
- whether other callers experience the same error;
- whether the error occurs only for a specific route, tenant, or region.

If only one caller experiences timeouts while the dependency and other callers behave normally, inspect the connection pool, network path, timeout configuration, and local load before concluding that the dependency has lost availability.

## 2. Dependency Unavailable

An unavailable dependency means the caller cannot use the dependency at the required time. This situation can occur across multiple layers.

### 2.1 Common Failure Types

- **DNS resolution failure:** unable to resolve the hostname or receiving invalid DNS results.
- **Connection refused:** the target rejects the connection, typically because no listener is active or the port is not accepting connections.
- **Connection reset:** the connection is closed unexpectedly during data exchange.
- **TLS handshake failure:** unable to establish a TLS channel due to certificates, configuration, or protocol issues.
- **Network unreachable:** the network path cannot reach the target.
- **HTTP 5xx:** the server or gateway reports an error while processing the request.
- **HTTP 429:** the dependency is rate-limiting traffic or a quota has been exceeded.
- **Service discovery failure:** the registry or endpoint discovery returns no usable instances.
- **Circuit breaker OPEN:** the caller proactively refuses to call the dependency because historical errors or slowness exceeded thresholds.
- **Credential or authorization failure:** the dependency rejects requests due to invalid credentials or permissions.

These errors do not share the same handling strategy. For example, 429 may require waiting according to `Retry-After`; 401/403 typically require fixing credentials or permissions; 400 usually indicates a request error; 503 may be a transient error; connection refused may recover once the instance restarts, though continuous retries can still increase load.

### 2.2 Testing Handling When a Dependency Loses Connectivity

A test scenario should define in advance:

- which dependency will lose connectivity;
- the impact scope: a single instance, an endpoint, a region, or the entire dependency;
- which journeys use the dependency;
- the background load and load level to sustain;
- the expected behavior of the caller;
- time limits and stop conditions;
- how to verify dependency recovery.

For example, make the Inventory API refuse connections for a period of time. Verify that:

1. The caller detects the error within the configured timeout.
2. Requests do not hold threads or connections indefinitely.
3. Retries are bounded and applied only to selected errors.
4. The circuit breaker opens at the threshold if failures persist.
5. Journeys that do not depend on inventory continue operating.
6. Journeys requiring stock confirmation do not report false success.
7. When the dependency returns, the caller recovers according to policy without creating a load spike.

### 2.3 Behavior by Criticality Level

| Dependency Type | Potentially Appropriate Behavior | What to Protect |
|---|---|---|
| Mandatory for transaction confirmation | Reject or hold in a pending-verification state | Do not confirm business outcomes without required data |
| Replaceable with fallback data | Use fallback source with freshness checks | Do not use stale data beyond allowed limits |
| Secondary capability | Skip in a controlled manner or process later | Primary flow continues meeting its SLO |
| Asynchronous processing | Durably persist work to a queue/outbox | Do not return accepted if work has not been persisted |
| Provider with side effects | Transition to UNKNOWN and reconcile | Do not resend operations that cause duplicate effects |

Fallback is not always better than rejection. If a fallback compromises correctness, causes balance discrepancies, or confirms inaccurate stock, failing with clear information may be the safer behavior.

## 3. Slow-Responding Dependencies

A slow dependency can be more dangerous than a dependency that fails fast. When failing fast, the caller can release resources and return a controlled error. When a dependency holds connections open for a long time, many waiting requests can tie up threads, connections, memory, and queues.

### 3.1 Sources of Slowness

- Saturated CPU or memory on the dependency.
- Slow database queries, lock waits, or high I/O.
- Increased network latency or packet loss causing retransmissions.
- Growing internal queues where workers cannot keep up.
- Another downstream dependency of the dependency is slow.
- Exhausted connection pool or thread pool on the dependency.
- Batch jobs, backups, or compaction tasks competing for resources.
- Large request payloads or queries whose complexity grows with data size.
- Retries across multiple layers generating more physical requests.

You must distinguish wait times at each layer: DNS, connect, TLS, sending the request, waiting for response headers, reading the response body, and data processing. A single total timeout does not reveal which stage is consuming the time.

### 3.2 Timeouts Must Be Based on the End-to-End Journey Budget

A dependency's timeout must fit within the overall journey deadline. If an API has a 2-second deadline, you cannot set three sequential dependencies to a 2-second timeout each and expect the entire journey to finish within 2 seconds.

A budget can be allocated as follows:

| Stage | Illustrative Budget |
|---|---:|
| Authentication and input processing | 150 ms |
| Call Inventory API | 500 ms |
| Call Payment API | 700 ms |
| Persist and complete response | 250 ms |
| Reserve for network/scheduling | 400 ms |
| Total | 2,000 ms |

These numbers are illustrative only. Actual budgets must be based on latency distributions, SLOs, real journeys, and dependency capabilities. If an operation is retried, both the number of attempts and backoff times must be included in the budget.

An important rule is that a dependency timeout must be shorter than the remaining time of the request. If a request is nearly out of deadline, it should not start a new retry that cannot finish within the remaining time.

### 3.3 Timeout Types to Distinguish

- **Connection timeout:** maximum time to establish a connection.
- **Read/response timeout:** time waiting for response data.
- **Request/operation timeout:** total time limit for a single client operation.
- **Pool acquisition timeout:** time waiting to obtain a connection from the pool.
- **Gateway timeout:** limit enforced at the proxy or API gateway.
- **Application deadline:** overall time limit for the business journey.

If a pool acquisition timeout occurs before the request is sent, the dependency may not have received the request. If a read timeout occurs after the request was sent, the dependency may have already executed side effects while the response failed to reach the caller. These two cases require different retry strategies.

### 3.4 Testing Gradual Latency Increases and Timeouts

Do not test only immediate responses or infinite hangs. Create multiple latency levels:

1. Latency below normal thresholds.
2. Latency near target p95/p99.
3. Latency exceeding client timeout.
4. Latency exceeding the overall journey deadline.
5. Latency varying in bursts or affecting only a percentage of requests.

Observe p50/p95/p99, timeout rate, number of waiting requests, pool utilization, and throughput. Verify that the caller does not build an unbounded queue and does not hold resources after the deadline expires.

### 3.5 Deadline Propagation

In a service-to-service call chain, the caller can propagate the deadline or remaining time downstream. A dependency should not continue processing work that is no longer valuable once the caller has timed out, provided the operation can be safely cancelled.

Determine:

- via which header, context, or RPC mechanism the deadline is propagated;
- whether downstream honors the deadline;
- whether local timeouts are longer than the upstream deadline;
- whether cancellation propagates to running tasks;
- how side effects that occurred before cancellation are handled.

Cancellation does not guarantee that the remote operation has stopped. For write or payment operations, the caller must still reconcile the outcome if the request was sent before the timeout.

## 4. Partial Failures and Invalid Responses

A dependency may return HTTP 200 or another success code while the content is insufficient for the caller to complete the business operation. This failure group is easily missed if tests check only the status code.

### 4.1 Types of Partial Failures

- Missing required fields in JSON.
- Missing records in a list.
- Some partitions or shards failing to return data.
- Truncated or unparseable response.
- Incompatible schema version.
- Data values outside the valid domain.
- Response ID mismatch with the request.
- Timestamp too old or sequence number regressed relative to known state.
- Part of the operation succeeds while another part fails.
- The dependency returns HTTP 200 but embeds a business error code in the body.
- Some records have pending or unknown status.
- Total count or checksum mismatches metadata.

### 4.2 Multi-Layer Response Validation

Do not stop at verifying that the response parses. Validate across layers:

1. **Transport:** did the request complete and was the full body received?
2. **Protocol:** are status code, content type, encoding, and headers valid?
3. **Schema:** are required fields, data types, and version correct?
4. **Semantic validation:** do values fall within valid business domains?
5. **Completeness:** are all required records or components present?
6. **Consistency:** do fields and statuses align with one another?
7. **Freshness:** is the data fresh enough for the current decision?
8. **Business outcome:** does the data allow the journey to complete?

For example, the Inventory API returns 200 with a list of 8 products when the request asked for 10 SKUs. The caller must determine whether the API contract allows partial results. If 2 SKUs are missing because they do not exist, the response should represent that clearly. If 2 SKUs are missing because a shard did not respond, the caller must not interpret them as nonexistent products.

### 4.3 Distinguishing "No Data" from "Unable to Retrieve Data"

This is a critical business distinction:

- **Not found:** the dependency confirms the entity does not exist.
- **Empty result:** the query succeeded and the result is genuinely empty.
- **Unavailable:** the data source cannot be accessed.
- **Partial:** part of the result is available while another part could not be retrieved.
- **Stale:** data is available but older than the allowed limit.
- **Unknown:** there is insufficient evidence to conclude.

Do not convert a connectivity failure into an empty result. For example, if an inventory lookup API is unavailable, returning quantity 0 may cause the caller to wrongly reject orders, whereas returning a large default quantity may cause overselling. Preserve the unavailable/unknown state and apply an appropriate policy.

### 4.4 Schema Validation and Contract Testing

Contract tests verify that the caller and dependency agree on structure, data types, required fields, error codes, and response semantics.

Verify:

- required fields are present;
- data types are accurate;
- enums and versions are supported;
- nullable fields follow clear rules;
- the response matches the request ID or correlation ID;
- errors are represented according to the agreed schema;
- new or unknown fields are handled compatibly;
- partial responses include metadata describing missing parts;
- timestamps/versions do not violate freshness or monotonicity if required.

Contract tests do not replace fault injection. Contract tests verify the data contract; fault tests verify behavior when a dependency violates or cannot fulfill the contract.

## 5. Classifying Errors to Choose Handling Strategies

Choose retry, fallback, or rejection based on error type, recoverability, and side effects. Do not retry every exception or every error code.

| Error Type | Example | Behavior to Typically Consider |
|---|---|---|
| Transient connection error | Connection reset, network interruption | Bounded retry if the operation is safe and deadline remains |
| Dependency overload | 429, 503, saturated queue | Backoff, Retry-After, rate limiting, or fail fast |
| Timeout before sending request | Pool acquisition timeout | May retry once caller resources are released |
| Timeout after sending request | Read timeout after upstream received request | Query/reconcile before repeating side effects |
| Request error | 400, schema validation failure | Do not retry if payload has not changed |
| Authorization error | 401, 403 | Do not continuously retry; fix credentials or permissions |
| Not found | Contract-defined 404 | Handle as a determined business outcome |
| Schema-invalid response | Missing field or wrong type | Quarantine response, record contract violation; do not synthesize default data |
| Partial result | Partial shard or record failure | Accept only if permitted by contract and business rules |
| Stale data | Replica lag, outdated cache | Surface freshness or switch source; block sensitive decisions if needed |

### 5.1 Conditional Retry

Retries are appropriate when an error is likely transient, the operation can be safely repeated, and sufficient time remains to try again. Conditions to define:

- list of retryable errors;
- maximum number of attempts;
- backoff and jitter;
- total deadline;
- retry budget per dependency or journey;
- idempotency key for write operations;
- handling of undetermined outcomes.

Retries can amplify load. If multiple layers retry independently, one logical request can generate many physical requests. Explicitly document which layer owns retries and measure attempt counts.

### 5.2 Bounded Fallback

Fallbacks are appropriate when an alternative result remains safe and meaningful to the business. For example, a product page can omit recommendations when the Recommendation API fails. However, do not use stale cache data for balances or inventory if stale data could lead to incorrect decisions.

A fallback must indicate degraded status, data source, and freshness whenever it affects the user or caller. Do not return a default value that looks like a successful result when the dependency failed to provide sufficient evidence.

### 5.3 Fail Fast and Load Shedding

If a dependency is unavailable or overloaded, failing fast can protect caller resources. Return a classifiable error code along with `Retry-After` where appropriate. Do not keep requests waiting indefinitely.

When a dependency is optional, the caller can skip the secondary feature. When a dependency is mandatory to guarantee correctness, the caller must reject or hold a pending state. Decisions must derive from business requirements.

## 6. Coordinating Timeouts, Retries, Circuit Breakers, and Bulkheads

Protection mechanisms must work together. Each mechanism solves a different part of the problem:

- Timeouts bound waiting time.
- Retries handle transient errors that can be safely repeated.
- Circuit breakers prevent continuing to call a failing or slow dependency.
- Bulkheads limit concurrent requests and isolate resources.
- Rate limiters bound the rate at which requests are generated.
- Backpressure signals upstream to slow down when processing capacity is insufficient.

Individual configurations may be valid in isolation yet interact poorly. For example, a 2-second timeout plus three retries and backoff can cause total duration to exceed a 3-second deadline. A retry placed inside a bulkhead can hold a permit throughout the wait period. A circuit breaker placed in an outer layer may count an entire retry sequence as one call, whereas placing it in an inner layer counts each attempt.

Define decorator ordering and test actual runtime behavior.

### 6.1 Testing Question Matrix

| Mechanism | When Dependency Is Unavailable | When Dependency Is Slow | When Response Is Invalid or Partial |
|---|---|---|---|
| Timeout | Failure is detected within bounds | Request does not wait indefinitely | Parsing/validation has a clear deadline |
| Retry | Retry only safe transient errors | Do not retry past the deadline | Retry only if contract indicates error may be transient |
| Circuit breaker | Opens when failures exceed threshold | Can evaluate slow-call rate | Do not treat caller data errors as dependency failures unless policy requires |
| Bulkhead | Limits waiting requests | Prevents threads/connections from being exhausted | Limits processing of abnormally large or malformed responses |
| Rate limiter | Throttles traffic as dependency recovers | Avoids generating additional load | Limits requests causing unnecessary validation load |
| Fallback | Use only safe alternatives | May return fallback data with freshness checks | Do not turn invalid responses into valid data |

### 6.2 Retry Budget and Deadlines

For example, a journey has a 1,500 ms deadline, and a dependency call has a 400 ms timeout with up to two attempts. If the first attempt uses all 400 ms, backoff takes 100 ms, and the second attempt uses 400 ms, the total is already 900 ms before accounting for processing and network overhead. Ensure remaining attempts still fit within the overall deadline.

If remaining time is less than required for a single attempt, stop retrying and return an appropriate status. Do not start a new call only for it to time out immediately afterward.

## 7. Designing Dependency Simulation and Fault Injection

For repeatable testing, use controllable simulated dependencies or fault injection tools. Depending on the scope under test, you can use mock servers, service virtualization, proxy fault injection, or client-layer test doubles.

Dependency simulation should support behaviors such as:

- refusing connections;
- closing connections mid-stream;
- waiting a specified duration before returning a response;
- returning specific HTTP statuses;
- returning malformed JSON or schema-violating bodies;
- returning responses with missing fields;
- returning stale data or regressed sequences;
- returning partial results;
- succeeding after a number of failures;
- executing side effects and then dropping the response;
- rate limiting or returning 429;
- varying behavior by request percentage.

Do not merely mock a method to throw an exception if the goal is to test the HTTP client, connection pool, TLS, serialization, or gateway. Choose the simulation layer corresponding to the hypothesis.

### 7.1 Fault Matrix

| Fault | How to Create | Evidence to Verify |
|---|---|---|
| Dependency down | Stop simulated server or refuse connections | Connection error, timeout, breaker state |
| Connection reset | Close socket while request/response is in flight | Client receives reset and releases resources |
| Latency injection | Delay responses using chosen distribution | p95/p99, timeout rate, queues, and pools |
| HTTP 429 | Return quota exceeded and Retry-After | Caller respects backoff, avoids burst retries |
| HTTP 5xx | Return server errors at configured rate | Retry/circuit breaker operates per policy |
| Invalid JSON | Return unparseable body | Error is classified; no default data synthesized |
| Missing field | Omit required field | Contract validation detects violation |
| Partial result | Return only subset of records or shards | Caller accurately represents partial/unavailable |
| Stale response | Return outdated version or timestamp | Freshness policy is enforced |
| Side effect then timeout | Persist operation then drop response | UNKNOWN/reconciliation, no duplicate effects |

### 7.2 Defining Scope and Stop Conditions

Before injecting faults, define the target, duration, affected request percentage, background load, and stop conditions. Use an isolated test environment or authorized scope. Ensure cleanup mechanisms exist and verify that the dependency returns to normal state.

Abort the test if critical journeys breach safety thresholds, data shows signs of loss or duplication, environment resources hit limits, or the fault injection tool loses the ability to verify state. If fault state is unclear, do not treat the run as valid until reconciled.

## 8. Test Scenario: Unavailable Dependency

Example with Inventory API:

**Hypothesis:** when the Inventory API is unavailable, the system does not confirm orders based on unverified stock; requests do not hold resources indefinitely; features independent of inventory continue operating.

Procedure:

1. Measure baseline: request rate, latency, order confirmation rate, connection pools, and threads.
2. Sustain representative load across order placement and independent features.
3. Make the Inventory API refuse connections or return 503 at a defined rate.
4. Verify the caller receives errors within the timeout.
5. Verify retries are bounded and the circuit breaker transitions state per configuration.
6. Check that bulkheads prevent inventory requests from exhausting threads for other journeys.
7. Verify orders are not confirmed when mandatory inventory conditions are unmet.
8. Restore the dependency and monitor breaker, retries, backlog, and SLIs.
9. Reconcile pending orders to ensure no lost or duplicated operations.

The pass criterion is not that every request succeeds. The criterion is that degradation matches business rules, resources are protected, and the system recovers once the dependency returns.

## 9. Test Scenario: Slow-Responding Dependency

Suppose the Payment API latency increases from normal levels above the client's timeout.

Procedure:

1. Measure latency distribution and deadline for the payment journey.
2. Use a dependency simulator to inject latency below, near, and above the timeout.
3. Sustain steady load and monitor the number of waiting requests.
4. Verify client and gateway timeouts do not conflict.
5. Count physical retries per logical transaction.
6. Check whether the circuit breaker counts slow calls against configured thresholds.
7. Verify threads, connections, and queues do not grow unboundedly.
8. Simulate the dependency processing the transaction while returning the response late or dropping it.
9. Verify UNKNOWN state handling and reconciliation workflow.
10. Reduce latency back to normal and verify the system recovers without creating a retry burst.

For payments, a timeout does not prove the transaction did not occur. Use a transaction reference or idempotency key to query status before resending. Do not mark status as definitively failed simply because the client did not receive a response.

## 10. Test Scenario: Partial Failures and Invalid Responses

Suppose the Search API returns HTTP 200 with missing results, or the Inventory API returns data missing the version field.

Procedure:

1. Record the request, expected dataset, and contract version.
2. Have the simulator return a complete response to verify the normal path.
3. Omit a required field or change a field data type.
4. Return a list missing elements alongside partial metadata.
5. Return stale data or a sequence lower than known state.
6. Verify schema validation and semantic validation detect the anomalies.
7. Check that the caller does not turn errors into empty results or seemingly valid default values.
8. Verify responses accurately indicate partial, stale, unavailable, or unknown as appropriate.
9. Restore valid responses and verify caches/indexes update properly.
10. Reconcile business outcomes to detect missing, duplicate, or incorrect data.

If the contract permits partial results, validate metadata reporting how many parts succeeded, how many failed, and how to re-query missing parts. If the contract requires complete results, the caller must reject incomplete results rather than assuming missing items do not exist.

## 11. Verifying Consistency and Side Effects

A dependency can execute side effects even when the caller receives a timeout or error response. For example, the Payment API records a payment, but the gateway drops the response. The caller retries and may create a second transaction if idempotency is absent.

For write operations, verify:

- idempotency key or business transaction ID;
- durable persistence of external references;
- operation state on timeout;
- mechanism to query final outcome;
- retry rules and key retention period;
- handling of late or duplicate callbacks;
- reconciliation when outcome cannot be determined;
- state correctness after replay.

For read operations, verify version, timestamp, freshness, consistency across replicas, and behavior when data sources are out of sync.

Do not use retries to mask schema-invalid responses. A data-error response may repeat indefinitely; classify it as a contract violation and record evidence for investigation.

## 12. Measuring SLIs/SLOs and Dependency Impact

SLIs must reflect journey quality, not merely dependency health or HTTP codes.

Metrics to track:

| Metric | Meaning | How to Analyze |
|---|---|---|
| Dependency availability | Proportion of dependency calls with valid results | Separate connection errors, 4xx, 5xx, and timeouts |
| Dependency latency | Response time by percentile | Monitor p50/p95/p99 and slow-call rate |
| Timeout rate | Proportion of calls timing out | Distinguish pool acquisition, connect, and read timeouts |
| Valid response rate | Proportion of responses passing schema and semantic validation | Detect HTTP 2xx with invalid data |
| Partial response rate | Proportion of partially incomplete responses | Assess business completion capability |
| Retry amplification | Physical requests per logical operation | Detect retry-induced load increases |
| Caller saturation | Caller threads, connections, queues, and CPU | Identify error propagation to caller |
| Business completion rate | Proportion of journeys completing accurately | Compare against business SLO |
| Unknown outcome rate | Proportion of transactions with undetermined status | Assess reconciliation backlog |
| Recovery time | Time from fault end until SLIs stabilize | Verify recovery capability |

Examples of business-aligned SLOs:

- Proportion of lookup journeys returning valid data within target time.
- Proportion of orders confirmed only when inventory and payment conditions are met.
- 95% of read requests complete within the published deadline.
- UNKNOWN transactions enter reconciliation within the defined time window.
- Zero duplicate side effects from retries during tested timeout scenarios.

Specific numbers must reflect product requirements, load, and actual capacity. A dependency with lower availability than the application's SLO may require fallback or asynchronous design; cumulative availability across sequential dependencies must also be accounted for when calculating end-to-end reliability.

## 13. Observability, Logs, and Traces

To distinguish dependency errors from caller errors, correlate telemetry on both sides using a trace ID, request ID, or correlation ID.

Minimum fields to record:

- dependency name and instance;
- operation or business transaction ID;
- request/response status;
- DNS, connect, TLS, wait, read, and processing durations;
- retry attempt and backoff;
- timeout type;
- circuit breaker state;
- bulkhead rejections and pool wait;
- response validation result;
- partial/stale markers;
- fallback used;
- final business state and reconciliation result.

Do not log tokens, credentials, sensitive personal data, or full secret payloads. You may store fingerprints, reference IDs, and redacted fields to support tracing.

Dashboards should place side by side:

- request rate and dependency response rate;
- latency p50/p95/p99;
- timeout and error rates by type;
- valid response rate;
- retry attempts;
- breaker state;
- thread/connection pool utilization;
- queue depth and oldest age;
- business completion and unknown outcomes.

Looking only at error rates can miss invalid data responses because HTTP remains 200. Looking only at dependency latency can miss caller pool exhaustion occurring before requests even reach the dependency. Monitor both sides.

## 14. Result Analysis and Diagnosis

When a scenario fails, build a timeline from the initial request until the journey ends. Do not conclude root cause from a single log or chart.

An analysis sequence:

1. Identify affected request and operation IDs.
2. Verify whether the request left the caller and reached the dependency.
3. Determine whether failure occurred at DNS, connect, TLS, server processing, response transfer, or validation.
4. Compare timestamps and states at caller, gateway, and dependency.
5. Check timeout budget, retry attempts, and remaining deadline.
6. Inspect resource saturation and queues on the caller.
7. Verify whether the response was valid and complete.
8. Check whether side effects or business states were committed.
9. Verify whether fallback, circuit breaker, or bulkhead behaved properly.
10. Check post-fault recovery and data reconciliation.

Result classification:

- **Valid pass:** fault verified, tooling and observability functioned, system met criteria.
- **Valid fail:** fault verified and system violated business or technical criteria.
- **Invalid test:** load generator, fault injector, or observability failed, making results uninterpretable.
- **Inconclusive:** signs of failure exist, but evidence is insufficient to determine root cause or final state.

Do not mark a run as pass if the dependency simulator did not actually inject the fault or if observability data is missing during the critical window.

## 15. End-to-End Example: Three Failure Modes of Payment API

Suppose the Order service calls the Payment API to process payments.

### Case A: Dependency Unavailable

The Payment API refuses connections. The caller receives a connection error, performs bounded retries if safe, and may open the circuit breaker. The order is not marked payment-confirmed. If the system persisted the request, the operation takes a pending or failed state according to explicit rules.

### Case B: Slow-Responding Dependency

The Payment API receives and processes the request, but the response arrives after the caller's timeout. The caller cannot know with certainty whether the transaction executed. The operation transitions to UNKNOWN, stores the external reference, and awaits reconciliation. The client queries status rather than submitting a new transaction.

### Case C: Dependency Returns Partial or Invalid Response

The Payment API returns HTTP 200, but the transaction ID is missing or the transaction status is not in the supported enum. The caller must not treat the response as a success. The response is flagged as a contract violation, redacted evidence is saved, and the operation transitions to a verification-needed state.

**Expected test outcomes:**

- No order is confirmed when payment has not been verified.
- No duplicate payments occur when responses are dropped and retries happen.
- Timeouts stay within the journey budget.
- Circuit breakers and retries operate according to error classification.
- The caller does not exhaust threads or connections when the dependency is slow.
- Schema-invalid responses are not converted into default success data.
- Reconciliation moves UNKNOWN operations to an evidenced final state.
- End-to-end SLIs and recovery time remain within agreed targets.

## 16. Common Pitfalls

- **Testing only HTTP 5xx:** missing connection failures, timeouts, 429, and invalid response data. Test multiple failure layers.
- **Treating HTTP 200 as valid data:** responses may lack fields or contain partial results. Validate schema, semantics, and completeness.
- **Turning dependency errors into empty results:** misleads the caller into thinking no data exists. Distinguish not found, empty, unavailable, and unknown.
- **Setting timeouts equal to the entire journey deadline:** leaves no time for subsequent steps or response processing. Allocate budgets per stage.
- **Retrying every error:** triggers retry storms and duplicate side effects. Classify exceptions, bound attempts, and use idempotency.
- **Retrying when write outcomes are unclear:** can create duplicate transactions. Reconcile using operation ID or external reference.
- **Falling back to stale data without marking it:** users make decisions on stale data. Expose freshness and limits.
- **Ignoring pools and queues:** slow requests accumulate even when the dependency is not overloaded. Measure caller resources.
- **Testing with a single request:** misses accumulation effects and retry amplification. Sustain controlled load.
- **Skipping post-recovery checks:** breakers may fail to close, backlogs may not drain, or caches may stay out of sync. Monitor until SLIs stabilize.
- **Not reconciling side effects:** timeouts can occur after operations commit. Verify data state and external transactions.
- **Concluding from a single log source:** can mistake caller errors for dependency errors. Correlate multi-side traces and timelines.

## 17. Completion Checklist

Before concluding that the system handles dependency failures properly, confirm:

- [ ] Dependencies and their roles in each journey have been identified.
- [ ] Unavailability, slow responses, and partial failures are distinguished.
- [ ] DNS, connection, TLS, HTTP status, and timeouts are tested within scope.
- [ ] Each dependency's timeout fits within the overall deadline budget.
- [ ] Gradual latency increases, timeouts, and request accumulation are tested.
- [ ] Responses are validated for schema, semantics, completeness, consistency, and freshness.
- [ ] Not found, empty, unavailable, partial, stale, and unknown have distinct semantics.
- [ ] Retries apply only to appropriate errors with backoff, jitter, and bounds.
- [ ] Write operations have idempotency or reconciliation when outcomes are unclear.
- [ ] Circuit breakers, bulkheads, rate limiters, and fallbacks coordinate properly.
- [ ] The caller does not exhaust threads, connections, or memory when dependencies are slow.
- [ ] Side effects are checked before and after timeouts.
- [ ] Metrics, logs, and traces correlate caller with dependency.
- [ ] SLIs/SLOs measure business outcomes and valid response rates.
- [ ] Dependency recovery, backlog drain, and data consistency are verified.
- [ ] Reports clearly document evidence, limitations, and remediation actions.

## Conclusion

Unavailable dependencies, slow responses, and partial errors can all degrade the reliability of a business journey. Testing must separate transport failures from invalid data, keep timeouts within overall budgets, retry only when safe, and use bounded fallbacks. By combining fault injection, contract validation, two-sided observability, and side-effect reconciliation, teams can prove that the system responds appropriately to dependency failures, protects resources, and recovers without corrupting business state.

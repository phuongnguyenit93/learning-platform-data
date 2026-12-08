# Tracking Technical Error Rates and Business Failure Rates

In an MVC application, not every unsuccessful request outcome indicates that the system is broken. A user may submit a form with missing fields, attempt to complete an already cancelled task, or place an order exceeding a quota. These are expected business outcomes and should receive clear feedback. Meanwhile, a lost database connection, a payment service timeout, or an unhandled programming bug can prevent a use case from completing as promised. These are technical errors that need to be monitored as signals of system reliability.

If everything is lumped into a single “error rate” number, dashboards can trigger constant alarms when users enter invalid data, or conversely hide infrastructure failures behind HTTP 200 responses. Outcomes must be classified by their business and technical meaning, with an appropriate denominator defined for each rate, and recorded consistently at the MVC and application service boundaries.

## Distinguishing Technical Errors and Business Rejections

**Business rejections** (business failures) occur when a request is accepted and processed, but the action is not permitted by domain rules. Examples: insufficient balance, task not in a completable state, assignee not belonging to the project, or expired discount code. These cases are usually valid use-case outcomes: the system works properly when rejecting the action.

**Technical errors** occur when the application cannot complete an action because infrastructure, a dependency, or source code encounters a failure. Examples: database unavailable, connection pool exhausted, partner API timeout, message broker refusing connection, unreadable stored data, or unexpected exceptions.

Besides those two groups, operations often need to distinguish input validation errors, security denials, and intentional operational errors. These groups can be classified separately to avoid distorting the technical error rate.

| Outcome Group | Examples | Operational Meaning |
|---|---|---|
| Success | Task created, payment confirmed | Use case completed per contract |
| Business rejection | Insufficient balance, invalid state, quota exceeded | Domain rules enforced; usually not a system incident |
| Invalid input | Missing required field, unparseable date, invalid schema payload | Client must fix data; track separately to improve contract/UX |
| Unauthenticated / forbidden | Expired token, lacking permission on resource | Security event; monitor, but do not fold into technical errors by default |
| Dependency technical error | Database, cache, email provider, or payment gateway failure | May impact availability and requires investigation |
| Unexpected error | Null pointer, mapping bug, broken invariant due to bug | Signal of a software defect requiring priority attention |

An error can only be classified accurately with use-case context. An HTTP status code alone is insufficient to conclude. `409 Conflict` may represent an expected business conflict; `404 Not Found` may be a normal query outcome; `400 Bad Request` is typically bad input; and an API might return HTTP 200 with a body describing a business rejection. Therefore, record the outcome at the application layer, then map it to HTTP in the Controller.

## Why Track Each Rate Separately?

The technical error rate answers: “Out of the times the system attempted to execute a use case or handle an in-scope request, how many failed due to technical issues?” This is a key indicator for reliability and SLOs.

The business rejection rate answers a different question: “Out of the actions evaluated against domain rules, how many were rejected?” This metric can reflect user behavior, policy changes, input data, fraud, or a product anomaly. It does not automatically mean the system is unstable.

For example, a store might have 12% of payment requests declined due to invalid cards or bank refusal. If the payment gateway and application are operating normally, that may be a business rate. However, if 8% of requests time out calling the payment gateway, that is a technical error requiring investigation.

A dashboard should present separate metrics:

- Technical error rate by request and by use case.
- Business rejection rate by use case and reason code.
- Input validation error rate.
- Authentication/authorization denial rate.
- Successful completion rate.
- Attempt count and final outcome count when retries exist.

## Defining the Denominator Before Calculating Rates

A rate is meaningful only when numerator and denominator are clearly defined. Do not use the same denominator for every error category if request groups have different scopes.

### HTTP-Level Technical Error Rate

A common definition is:

\[
\text{HTTP technical error rate} =
\frac{\text{Requests failed due to technical error}}{\text{Requests within measurement scope}}
\times 100\%
\]

The denominator may exclude health checks, client-cancelled requests, or static routes if they are outside the product SLO. Exclusion rules must be documented and applied consistently. Do not treat all 5xx responses as the only errors or all 4xx responses as harmless; classify by cause.

### Use-Case-Level Technical Error Rate

For a use case like `submit_order`, you can calculate:

\[
\text{Use-case technical error rate} =
\frac{\text{Use-case executions ending in technical error}}{\text{Total recorded use-case executions}}
\times 100\%
\]

One HTTP request can invoke multiple use cases, or one use case can be invoked from multiple adapters. Therefore, request-level rate and use-case-level rate are two different measurements; do not substitute or add them together.

### Business Rejection Rate

\[
\text{Business rejection rate} =
\frac{\text{Executions rejected by business rules}}{\text{Executions evaluated against those rules}}
\times 100\%
\]

The denominator should accurately reflect executions that reached rule evaluation. For instance, if measuring payment rejection rate due to insufficient quota, do not include requests blocked at authentication or JSON parsing in the denominator. If the denominator is too broad, the rate becomes hard to interpret.

### Numerical Example

Suppose out of 10,000 order submissions:

| Outcome | Count |
|---|---:|
| Completed successfully | 8,900 |
| Rejected by business rules | 700 |
| Technical error | 250 |
| Invalid input | 100 |
| Authentication/authorization denied | 50 |
| **Total** | **10,000** |

Calculated over all submissions, the technical error rate is 2.5%; the business rejection rate is 7%. The two rates answer two different questions. If telemetry confirms only 9,650 submissions actually reached rule evaluation, the business rejection rate is roughly 7.25% (700 / 9,650). That denominator of 9,650 must come from a counter/event at that exact boundary; do not infer it from total requests without knowing at which stage the technical errors occurred.

## Building an Outcome Classification Model

Normalize outcomes into a small, stable set of values. For example:

```java
public enum ExecutionOutcome {
    SUCCESS,
    BUSINESS_REJECTED,
    INVALID_INPUT,
    UNAUTHENTICATED,
    FORBIDDEN,
    TECHNICAL_ERROR
}
```

Reason codes should be an enum or another stable code, not free-form exception messages:

```java
public enum FailureCode {
    INSUFFICIENT_FUNDS,
    INVALID_TASK_STATE,
    QUOTA_EXCEEDED,
    DATABASE_UNAVAILABLE,
    PAYMENT_PROVIDER_TIMEOUT,
    UNEXPECTED_ERROR
}
```

Not every application needs these exact enums. Define a taxonomy suited to your domain and system conventions. What matters is that outcomes are mutually exclusive at a given measurement boundary, maintain stable meaning across versions, and can be aggregated.

### Do Not Classify Based Solely on Generic Exception Classes

A `RuntimeException` could represent a technical error, a business failure if the application uses exceptions for rejections, or an unexpected bug. Conversely, business failures may be represented by a result type rather than an exception. Therefore, avoid simplistic rules like “every exception is a technical error” or “every HTTP 4xx is a business error”.

Use domain error types with stable codes, infrastructure exceptions normalized by adapters, and a fallback branch for unexpected errors. Classification should occur where the application understands the error's meaning.

## Recording Outcomes at the Application Service Boundary

The application service knows how a use case starts and ends. This is the right place to record business execution outcomes. Controllers can measure HTTP requests; repositories or adapters can measure dependency-specific technical errors; however, multiple layers should not increment the same counter for the same use-case execution.

Example using Micrometer `Counter`:

```java
@Service
public class SubmitOrderService {
    private final OrderRepository orderRepository;
    private final MeterRegistry meterRegistry;

    public SubmitOrderService(
            OrderRepository orderRepository,
            MeterRegistry meterRegistry) {
        this.orderRepository = orderRepository;
        this.meterRegistry = meterRegistry;
    }

    public OrderId submit(SubmitOrderCommand command) {
        String outcome = "success";
        String reason = "none";

        try {
            Order order = Order.submit(command.customerId(), command.lines());
            orderRepository.save(order);
            return order.id();
        } catch (BusinessRuleViolation ex) {
            outcome = "business_rejected";
            reason = ex.code().metricKey();
            throw ex;
        } catch (PersistenceUnavailableException ex) {
            outcome = "technical_error";
            reason = "database";
            throw ex;
        } catch (RuntimeException ex) {
            outcome = "technical_error";
            reason = "unexpected";
            throw ex;
        } finally {
            Counter.builder("mvc.usecase.executions")
                    .tag("use_case", "submit_order")
                    .tag("outcome", outcome)
                    .tag("reason", reason)
                    .register(meterRegistry)
                    .increment();
        }
    }
}
```

This is an illustrative example; `BusinessRuleViolation`, `PersistenceUnavailableException`, `Order`, `OrderRepository`, and `SubmitOrderCommand` are application types to be defined. The persistence adapter should normalize connection or database-unavailability errors into `PersistenceUnavailableException`. Do not mechanically classify every `DataAccessException` as a technical error: unique constraint errors, optimistic-lock conflicts, or constraint violations may need to map to specific business outcomes. `metricKey()` must return a fixed value from an approved code list. Do not use `ex.getMessage()` as a tag. In real applications, centralize exception classification via a shared mapper/policy when there are many use cases to avoid inconsistent `catch` blocks.

The counter above counts each use-case completion exactly once. If the service throws an error up to the Controller, `finally` still records the outcome. Do not increment another “use case failed” counter in `@ControllerAdvice` for the same event; the exception handler can record logs/traces or HTTP metrics at a different boundary with its own name and meaning.

### Using a Result Type Instead of Exceptions

Some applications represent business rejections with explicit result types:

```java
public sealed interface SubmitOrderResult {
    record Accepted(OrderId orderId) implements SubmitOrderResult {}
    record Rejected(FailureCode code) implements SubmitOrderResult {}
}
```

The application service can return `Rejected(INSUFFICIENT_FUNDS)` as a normal outcome, and the metric records `business_rejected`. Database errors or timeouts can still be thrown as technical exceptions or represented by a dedicated error branch. Whether choosing exceptions or Result types, the taxonomy must be consistent and the Controller must not infer business meaning from message text.

## Recording Technical Errors in Adapters and Infrastructure

Adapters know what errors occur when communicating with external systems. For example, a payment adapter can classify timeouts, HTTP 429, HTTP 5xx, credential authentication errors, and bank-declined payments. These categories should not be collapsed into a meaningless `RuntimeException`.

```java
public enum DependencyFailure {
    TIMEOUT,
    UNAVAILABLE,
    RATE_LIMITED,
    AUTHENTICATION_CONFIG,
    INVALID_RESPONSE
}
```

The application service decides how a dependency failure affects the use case. For instance, a notification email can be queued for retry without failing registration; payment authorization may be mandatory for an order to transition state. The same timeout error in two different use cases can produce different final outcomes.

Adapter metrics should track dependency, operation, and failure category separately with finite value sets. For example, `dependency=payment_provider`, `operation=authorize`, `failure=timeout`. Do not use dynamic hostnames, URLs containing tokens, customer IDs, or response contents as tags.

## Do Not Equate HTTP Status with Business Classification

HTTP status codes describe protocol-level outcomes; outcome taxonomy describes use-case outcomes. The Controller or exception handler maps from one to the other according to the API contract.

| Internal Outcome | Possible HTTP Status | Notes |
|---|---|---|
| Success creating a resource | 201 | May return `Location` |
| Success processing synchronously | 200 or 204 | Depending on response contract |
| Invalid input | 400 or 422 | Choose consistently per API contract |
| Unauthenticated | 401 | For APIs, may include `WWW-Authenticate` |
| Insufficient permissions | 403 or 404 per resource-hiding policy | Do not disclose unauthorized data |
| Rejected due to state/resource conflict | 409 | Does not mean the system suffered a technical error |
| Dependency/system unavailable | 503 or 502 in some cases | Choose per application role and protocol |
| Unexpected error | 500 | Do not return stack traces or internal details |

For example, if a user calls `POST /tasks/42/complete` when the task is already cancelled, the Controller can return 409 with code `TASK_STATE_INVALID`. This is a business rejection. If the database loses connection during the same operation, the application can return 503 or 500 per policy while recording a technical error. Both requests fail from the user's perspective, but they must be counted differently.

## Centralized Error Mapping in Spring MVC

`@ControllerAdvice` helps translate application errors into consistent HTTP responses. Use stable error codes and controlled public messages; do not expose internal messages or stack traces directly to the client.

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BusinessRuleViolation.class)
    ResponseEntity<ProblemDetail> handleBusinessRule(
            BusinessRuleViolation ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, ex.publicMessage());
        problem.setTitle("Unable to perform operation");
        problem.setProperty("code", ex.code().name());
        problem.setProperty("category", "business");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    @ExceptionHandler(PersistenceUnavailableException.class)
    ResponseEntity<ProblemDetail> handleStorageFailure() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Service temporarily unavailable. Please try again later.");
        problem.setTitle("Unable to complete request");
        problem.setProperty("code", "DEPENDENCY_UNAVAILABLE");
        problem.setProperty("category", "technical");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(problem);
    }
}
```

This example uses Spring Framework 6+ `ProblemDetail`. Production code needs imports and status adjustments per the system contract. The technical error handler should log the exception server-side with a trace ID, while the response must not contain table names, SQL queries, internal hostnames, or credentials.

Use-case metrics should be recorded in the application service; `@ControllerAdvice` is responsible for protocol mapping and can record HTTP metrics by response outcome. Avoid incrementing the same use-case error counter in both places.

## Designing Metrics for Errors and Rejections

A small set of well-defined metrics is usually more useful than dozens of duplicate counters.

| Suggested Metric | Meaning | Usable Tags |
|---|---|---|
| `mvc.usecase.executions` | Number of use-case completions by outcome | Normalized `use_case`, `outcome`, `reason` |
| `mvc.dependency.failures` | Number of errors calling dependencies | `dependency`, `operation`, `failure` |
| `mvc.validation.rejections` | Number of requests rejected due to validation | Fixed `form` or `endpoint`, normalized `field_group` |
| `mvc.security.denials` | Number of requests denied due to permissions | Fixed `endpoint`/`policy`, normalized `reason` |
| `http.server.requests` | Request count and duration by HTTP | method, URI template, status/outcome per config |

Specific metric names should follow project and backend conventions. Micrometer may transform metric names during export, such as converting dots to underscores and appending counter suffixes depending on the registry. Check the actual exported names on the metrics endpoint before writing dashboards/queries.

### Cardinality and Sensitive Data

Metric tags must have a finite set of values. Suitable tags typically include `outcome=success|business_rejected|technical_error`, `reason=quota_exceeded|invalid_state|database`, and `use_case=submit_order|complete_task`.

Do not use the following values as tags:

- User ID, email, phone number, tenant ID, or customer ID.
- Exception messages, stack traces, or request contents.
- Raw SQL, bind parameters, file names, or URLs with query strings.
- Unique transaction codes or provider request IDs.
- Free-form client-entered values that may have unbounded cardinality.

Such data both causes high cardinality and risks exposing sensitive information. If you need to look up a specific transaction, use logs/traces with controlled access and retention, not metric tags.

## Calculating Rates from Counters

Suppose the Prometheus backend exports Micrometer counters as metrics with the `_total` suffix. The technical error rate of a use case can be calculated with:

```promql
sum(rate(mvc_usecase_executions_total{
  use_case="submit_order",
  outcome="technical_error"
}[5m]))
/
clamp_min(sum(rate(mvc_usecase_executions_total{
  use_case="submit_order"
}[5m])), 1)
```

The illustrative query uses `rate()` to compute counter growth rate over a 5-minute window and `clamp_min` to prevent division by zero. Actual metric names depend on registry/exporter configuration. If you want the rate based on final attempts rather than every attempt, define how retries are recorded before building queries.

The business rejection rate can use the same counter filtered by `outcome="business_rejected"`. Give panels clear titles such as “Technical Error Rate” and “Business Rejection Rate”; avoid labeling them generically as “Error Rate” if viewers cannot tell what the numerator includes.

### Do Not Mix Attempts with Final Outcomes

A request may retry a dependency multiple times. If every retry attempt is counted as a use-case execution, the error rate can be inflated or the denominator skewed. Separate:

- Number of use-case executions.
- Number of dependency calls/attempts.
- Number of retries.
- Final outcome of the use case.
- Number of jobs queued for later processing.

For example, a single `submit_order` call invokes the payment provider three times: two temporary timeouts, and the last one succeeds. The dependency metric records two timeouts and one success; the use-case metric records one success if the use-case contract is a single execution. If the final request fails, the use case records one technical error. Recording rules must be consistent so dashboards do not count one user action as multiple failures.

## Error Rates by Route and by Use Case

An endpoint may invoke multiple use cases, or a use case may be used from multiple endpoints. Keep both perspectives:

- **HTTP route:** helps detect endpoints with rising 5xx, timeouts, or protocol errors.
- **Use case:** helps detect which business action experiences technical errors or abnormal rejections regardless of which adapter invoked it.

For example, `POST /api/orders` and `POST /checkout` may both call `submit_order`. If you only measure routes, operations has to compare two charts to notice the same use case is failing. Use-case metrics expose the shared problem; route metrics remain necessary to see impact per channel.

Do not add route request counts and use-case counts together into a combined rate. A single request may call zero, one, or multiple use cases. Choose the right unit of observation before aggregating.

## Dashboards by Outcome Category

Dashboards should separate technical reliability from business behavior:

| Area | Charts / Metrics | Purpose |
|---|---|---|
| HTTP reliability | Request rate, 5xx rate, timeouts, p95/p99 by route | See direct impact on the web layer |
| Use case | Executions, success rate, technical error rate by use case | Identify affected application actions |
| Business rejection | Rejection rate by reason code and use case | Detect behavioral or policy shifts |
| Validation | Input error count by form/endpoint and field group | Spot confusing contracts or UX friction |
| Security | 401/403, denials by policy, and abnormal trends | Monitor denied access and abuse signals |
| Dependency | Timeouts, 429, 5xx, and latency by provider | Identify failing external services |
| Retry/async | Attempts, retries, queue depth, and final jobs | Detect retry storms or backlogs |

You can display the business rejection rate next to successful action counts so operators understand the context. However, do not treat a high rejection rate as an immediate incident alert if the domain naturally has many normal rejections.

## Alerting on Technical Errors and Business Anomalies

### Technical Alerts

Technical alerts should tie to impact on request completion or SLOs:

- Technical error rate of a critical use case exceeds threshold over a sustained window.
- HTTP 5xx increases simultaneously with p95/p99 latency.
- Database timeouts or connection pool pending counts rise.
- A critical dependency exhibits high timeout/5xx rates.
- Unexpected errors spike abruptly.
- Queue backlog or oldest waiting job age exceeds limits.

With SLOs, error budgets and burn rates can measure how fast the error budget is being consumed. Alerts should link to dashboards, sample traces, logs sharing the trace ID, and runbooks.

### Monitoring Business Anomalies

Business rejections usually do not require paging on-call. However, abnormal shifts can signal a product or integration problem:

- Sudden jump in `INSUFFICIENT_FUNDS` rate due to data or payment flow issues.
- `QUOTA_EXCEEDED` spikes after changing quota configuration.
- `INVALID_TASK_STATE` rises after deploying a new UI.
- Expired coupon rate rises due to caching or clock sync issues.
- Rejection rate for a specific tenant group shifts abnormally.

These alerts can be routed to product, business, or operations teams depending on severity. Before concluding there is a bug, check traffic changes, campaigns, policies, user segments, and input data.

### Avoiding Noisy Alerts

- Do not page every time a user mistypes a field.
- Do not alert simply because a business rejection code has a high count if that is normal behavior.
- Do not merge authentication, validation, and dependency errors into an undefined rate.
- Use baseline-aware thresholds, time windows, and minimum sample counts to avoid small-denominator spikes.
- For low-rate but high-impact failures, track both absolute counts and rates.

## Logs and Traces for Each Error Type

Metrics tell frequency; logs and traces explain individual events. When logging errors, include fields:

- Use case name or route template.
- Outcome and normalized error code.
- Trace ID/correlation ID.
- Related dependency or operation if applicable.
- Timestamp, environment, and instance.
- Retry or attempt status if needed.

For ordinary business rejections, log at `INFO` or rely on metrics without stack traces. Do not log stack traces for every user input error or normal rule violation; that creates noise and increases cost.

For technical errors, log exceptions at an appropriate level and keep stack traces server-side. For unexpected errors, capture enough context to investigate without putting tokens, passwords, session IDs, personal data, or sensitive payloads in logs.

Traces can tag spans by outcome and error type. However, avoid putting messages or user IDs into high-cardinality span attributes. If a business rejection is an expected result, consider representing it as an outcome/attribute rather than marking the entire distributed trace as a system error; marking must remain consistent with the team's tracing conventions.

## Aligning Retries with Error Categories

Not all errors should be retried:

| Error Type | Should Retry? | Reason |
|---|---|---|
| Invalid validation | No | Input data must be corrected |
| Business rule rejection | Usually no | Retrying the same data usually gets rejected again |
| Insufficient permissions | No | Permissions or valid identity must change |
| Timeout / transient network error | Conditionally | Retry only when the operation is safe or idempotent |
| HTTP 429/503 from dependency | Conditionally | Respect `Retry-After`, backoff, and retry limits |
| Configuration/credential error | Do not continuously retry | Configuration or secret needs fixing |
| Unexpected bug | Do not auto-retry by default | May repeat failures, amplify load, and mask root causes |

Retries require exponential backoff, jitter, deadlines, and attempt limits. For write operations such as payment creation, use an idempotency key or duplicate-prevention mechanism. Otherwise, a timeout with an uncertain outcome could cause a request to execute twice.

Track both attempts and final outcomes to catch retry storms. A dependency might show a high final success rate while retry counts surge, driving up load and extending latency.

## Testing Classification and Metrics

Tests should verify that errors are classified accurately, counters increment exactly once, and HTTP responses match the contract.

### Unit Testing Outcome Classification

If using a mapper, test the mapping table:

| Error | Expected Outcome | Expected Reason |
|---|---|---|
| `BusinessRuleViolation(QUOTA_EXCEEDED)` | `business_rejected` | `quota_exceeded` |
| `PersistenceUnavailableException` | `technical_error` | `database` |
| Normalized payment timeout | `technical_error` | `payment_timeout` |
| Validation error | `invalid_input` | `validation` |
| Unexpected error | `technical_error` | `unexpected` |

Do not classify based on message content. Tests should use stable error codes and verify all branches are covered.

### Testing Counters with SimpleMeterRegistry

Micrometer provides `SimpleMeterRegistry` for testing metrics in memory:

```java
class SubmitOrderServiceTest {
    private final SimpleMeterRegistry registry = new SimpleMeterRegistry();
    private final OrderRepository repository = mock(OrderRepository.class);
    private final SubmitOrderService service =
            new SubmitOrderService(repository, registry);

    @Test
    void countsBusinessRejectionOnce() {
        assertThatThrownBy(() -> service.submit(commandExceedingQuota()))
                .isInstanceOf(BusinessRuleViolation.class);

        verifyNoInteractions(repository);

        Counter counter = registry.get("mvc.usecase.executions")
                .tag("use_case", "submit_order")
                .tag("outcome", "business_rejected")
                .tag("reason", "quota_exceeded")
                .counter();

        assertThat(counter.count()).isEqualTo(1.0);
    }
}
```

This is a test sketch; `commandExceedingQuota()` must construct data that causes the Model or policy to reject before persistence. `verifyNoInteractions` verifies the repository was not called after the rule rejected. Do not mock the entity under test; mock only ports or dependencies at the boundary. Also test success, database error, and unexpected error cases.

### Testing HTTP Mapping

With `MockMvc`, send a request triggering a business rejection and verify the `409` response has a stable error code; send a request triggering an infrastructure failure and verify the technical response does not leak a stack trace. Check HTTP metrics and use-case metrics at their proper boundaries, avoiding double-counting the same execution.

### Testing Denominators and Retries

- Verify whether validation-rejected requests are included in the use-case denominator per the chosen definition.
- Health checks and out-of-SLO requests are excluded properly.
- A use case calling a dependency multiple times due to retries still produces only one final outcome on the use-case counter.
- Dependency counters record each attempt according to policy.
- Business rejections do not increment technical error counters.
- Technical errors are not misclassified as business rejections due to message text or HTTP status.

### Testing Dashboards/Queries

With Prometheus or a similar backend, verify queries use the right exported metric names, labels, and time windows. Test cases with no data or a zero denominator so panels do not show `NaN` or false alerts. Check that the sum of outcomes matches total executions as defined.

## Common Mistakes

- **Combining all unsuccessful responses into one error rate:** business rejections pollute technical SLOs. Separate outcomes by meaning.
- **Treating every 4xx as a user error:** some 4xx responses may stem from contract or configuration bugs; classify by cause.
- **Treating every exception as a technical error:** exceptions can be used for business rejections. Use error codes and a clear taxonomy.
- **Treating every business rejection as a bug:** the system may be enforcing rules properly. Monitor anomalies against baselines.
- **Not defining the denominator:** rates change depending on request filtering. Document the unit and denominator inclusion rules.
- **Counting one error across multiple layers:** use-case counter increments in both the service and exception handler. Choose one boundary to own the count.
- **Using exception messages as tags:** high cardinality and risk of exposing sensitive data. Use fixed error codes.
- **Mixing retries with final executions:** rates get inflated. Separate attempts, retries, and final outcomes.
- **Retrying business rejections:** increases load without fixing the cause. Only retry transient errors and safe operations.
- **Looking only at rates without absolute counts:** rates on small sample sizes fluctuate wildly. Show both count and rate.
- **Alerting on every rejection code:** creates noise for on-call. Alert on meaningful anomalies and route to the appropriate team.
- **Returning exception details to clients:** can leak internal structure. Map to public codes and messages.

## Process for Implementing Outcome Tracking

When adding metrics for an MVC feature, follow this order:

1. **Identify the unit of measurement:** HTTP request, use-case execution, dependency attempt, or asynchronous job.
2. **Define the taxonomy:** success, business rejection, validation, security denial, technical error, and other necessary groups.
3. **Define the denominator:** conditions for including a request/use case in the measured set; exclusion rules.
4. **Normalize reason codes:** use enums or stable codes, not free-form messages.
5. **Choose recording boundaries:** use case records final outcome; adapter records dependency failures; web layer records HTTP responses.
6. **Design metrics/tags:** stable names, low cardinality, no IDs or sensitive data.
7. **Map to HTTP:** Controller/exception handler translates internal errors into status and responses per contract.
8. **Define retries:** distinguish transient errors from business rejections, use idempotency when needed.
9. **Build dashboards/alerts:** separate technical reliability from business trends; include both count and rate.
10. **Test:** verify classification, counters, denominators, retries, responses, and dashboard queries.

## Self-Assessment Questions

1. Why is a business rejection not a technical error by default?
2. Under what circumstances can an HTTP 409 be a normal business outcome?
3. How does a request-level technical error rate differ from a use-case-level error rate?
4. At which step should the denominator for the business rejection rate begin?
5. Why can't every exception be classified as a technical error?
6. Which boundary should record the final outcome counter of a use case?
7. How do you separate retry counts from use-case execution counts?
8. Why shouldn't exception messages and user IDs be metric tags?
9. When does an increase in business rejections warrant alerting the product team?
10. What needs to be tested to ensure business rejections do not inflate the technical error rate?

Separately tracking technical errors and business failures helps the development team accurately assess an MVC application's health. The application service records the final use-case outcome; adapters record errors when talking to dependencies; the Controller maps outcomes to HTTP responses. When the taxonomy, denominators, and measurement boundaries are clearly defined, dashboards can reflect technical reliability without confusing it with cases where the system properly rejects actions according to business rules.

# Preparing Base URL, Token, Headers, and Per-Run Data

An API test is reproducible only when every run knows clearly which environment it is calling, which identity it is using, which headers it is sending, and which dataset it is operating on. If these values are scattered across test code, environment variables on personal machines, or shared configuration, results easily depend on execution order and leftover state from previous runs.

A reliable way to organize this is to create an execution context for each test run. That context holds the verified base URL, token source, common headers, run/worker identifiers, and rules for generating isolated data. Tests pull configuration from the context rather than reading secrets or assembling URLs themselves. When a test finishes, the fixture knows which data belongs to the run so it can collect evidence and clean up within the right scope.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, preparing the API and data per run helps control the environment, access permissions, traceability, and test independence. For asynchronous APIs, the context also needs a correlation ID to link a request with events or states processed later.

## 1. A test run needs its own execution context

A test run is an execution with its own identity, scope, build, environment, and result. Tests within the same run may share an API client or token provider if policy allows, but mutable data must be isolated per test or worker.

An API context should contain:

- **Run identity:** run ID, build ID, commit, and test suite revision.
- **Environment:** environment name and verified base URL.
- **Authentication:** how tokens are acquired, required audience/scopes, lifetime, and refresh mechanism.
- **Headers:** Accept, Content-Type, correlation ID, and testing headers supported by the system.
- **Data namespace:** a dedicated test prefix or tenant to identify data created by the run.
- **Timeout/retry policy:** connection, response, polling, and retry limits.
- **Diagnostics:** rules for logging sanitized requests/responses and where artifacts are stored.
- **Cleanup ownership:** which resources are owned by the run, worker, or test.

~~~mermaid
flowchart TD
    A["CI job / local runner"] --> B["Run metadata"]
    B --> C["Resolve environment config"]
    C --> D["Validate base URL"]
    C --> E["Secret provider / token provider"]
    B --> F["Run, worker and test IDs"]
    D --> G["API execution context"]
    E --> G
    F --> G
    G --> H["Build request: URL + token + headers"]
    H --> I["API service"]
    I --> J["Response / event / async result"]
    J --> K["Evidence and test data record"]
    K --> L["Cleanup owned data"]
~~~

The context is created once at the run level, then provides narrower-scoped factories or fixtures. This ensures every request determines the environment and identifies the run consistently, while each test still keeps independent data.

## 2. Distinguish base URL, endpoint path, and resource identifier

The base URL identifies the API root of an environment. The endpoint path identifies a resource or action. The resource identifier is the ID of a specific object created or queried.

| Component | Example | Role |
|---|---|---|
| Base URL | https://staging-api.example.test/ | Server and API root |
| API path | v1/orders | Endpoint collection |
| Resource ID | ord-test-8241 | A specific order |
| Query parameter | status=pending | Query condition |
| Correlation ID | run-241-test-14 | Links processing steps |

Do not embed both the base URL and the endpoint into multiple test cases. Configure the base URL once and let the client resolve relative paths against it. When the API version or gateway prefix changes, the team only needs to update the central configuration.

Resource IDs returned by the server must be stored immediately after successful creation. Do not guess IDs from record order or reuse IDs from a previous run.

## 3. Select base URL by environment

The base URL is typically sourced from CI configuration, environment variables, or test runner properties. Each environment needs an explicit value, such as local, integration, staging, or sandbox.

| Environment | Sample Base URL | Purpose |
|---|---|---|
| local | http://127.0.0.1:8080/ | API running on a local machine or container |
| integration | https://integration-api.example.test/ | Integration verification |
| staging | https://staging-api.example.test/ | Testing close to release configuration |
| sandbox | https://sandbox-api.example.test/ | Connecting to mock services or partner sandboxes |

Domain names are examples only. Do not let tests pick a production endpoint as the default value. If a test suite is not permitted to call production, allowlist hostnames and reject URLs outside the list.

Configuration should separate environment from code:

~~~yaml
test:
  environment: staging
  api:
    base-url: https://staging-api.example.test/
    connect-timeout-ms: 3000
    request-timeout-ms: 10000
    async-timeout-ms: 30000
~~~

Configuration files must not contain tokens or passwords. Secrets are provided through a secret manager or CI injection mechanism with access controls.

## 4. Validate and normalize the base URL before running

Tests should not start when the base URL is empty, uses the wrong scheme, or points to a host outside the permitted environment. Validate configuration in a preflight step.

Conditions to check:

1. The URL must have a scheme and host.
2. Use HTTPS for remote environments according to organizational policy.
3. Allow HTTP only for local loopback or approved isolated test environments.
4. The host must be in the run's allowlist.
5. Do not include username/password in the URL.
6. Do not include query or fragment if they are not part of the configuration contract.
7. Normalize the trailing slash so path resolution is consistent.
8. Record the sanitized base URL in the run metadata.

Java example:

~~~java
import java.net.URI;
import java.util.Set;

public final class ApiEndpoint {
    private final URI baseUri;

    public ApiEndpoint(String configuredUrl, Set<String> allowedHosts) {
        URI parsed = URI.create(configuredUrl.trim());

        if (!parsed.isAbsolute() || parsed.getHost() == null) {
            throw new IllegalArgumentException("API base URL must be absolute");
        }
        if (parsed.getUserInfo() != null || parsed.getQuery() != null
                || parsed.getFragment() != null) {
            throw new IllegalArgumentException("API base URL contains unsupported parts");
        }

        boolean localHttp = "http".equalsIgnoreCase(parsed.getScheme())
                && ("localhost".equalsIgnoreCase(parsed.getHost())
                || "127.0.0.1".equals(parsed.getHost()));
        boolean remoteHttps = "https".equalsIgnoreCase(parsed.getScheme());

        if (!localHttp && !remoteHttps) {
            throw new IllegalArgumentException("API base URL must use approved HTTPS");
        }
        if (!allowedHosts.contains(parsed.getHost())) {
            throw new IllegalArgumentException("API host is not allowlisted");
        }

        String normalized = configuredUrl.trim().endsWith("/")
                ? configuredUrl.trim()
                : configuredUrl.trim() + "/";
        this.baseUri = URI.create(normalized);
    }

    public URI resolve(String relativePath) {
        if (relativePath.startsWith("/")) {
            throw new IllegalArgumentException("Use a relative API path");
        }
        return baseUri.resolve(relativePath);
    }
}
~~~

The allowlist must be configured per environment, not taken from untrusted input. The example above illustrates basic validation; a project may need to check port, path prefix, DNS resolution, and runner egress rules.

When the base URL has a path prefix such as /gateway/, path joining must be verified so it does not accidentally drop the prefix. Use relative paths and clear slash conventions; do not concatenate URL strings ad hoc in individual tests.

## 5. Define configuration sources and precedence order

A parameter can appear in multiple sources: configuration files, environment variables, JVM system properties, Gradle/Maven properties, or CI parameters. Without a precedence rule, the same command can behave differently locally and in CI.

A common order:

1. Values supplied directly to the test run by CI or the runner.
2. Environment variables managed per environment.
3. Default configuration files containing no secrets.
4. Safe defaults dedicated to local execution.

Do not silently fall back to local when staging configuration is missing. If an operator requests staging but the base URL is not provided, preflight must fail early with a message naming the missing variable without printing secret values.

Record the configuration source in metadata, for example `base_url_source=CI_API_BASE_URL`, rather than storing only the value. That way, when local and CI differ, the team can identify where the parameter came from.

Do not log the entire environment or system properties to investigate. Log only an allowlist of non-sensitive configuration names and the presence/absence status of secrets.

## 6. Create a shared API client for a run

The API client should encapsulate base URL, timeouts, common headers, token provider, and diagnostics. Tests should not create a new HTTP client per request if doing so loses connection pooling or produces inconsistent configuration.

A simple structure:

~~~java
public final class ApiRunContext {
    private final ApiEndpoint endpoint;
    private final TokenProvider tokenProvider;
    private final String runId;
    private final String workerId;

    public ApiRunContext(
            ApiEndpoint endpoint,
            TokenProvider tokenProvider,
            String runId,
            String workerId) {
        this.endpoint = endpoint;
        this.tokenProvider = tokenProvider;
        this.runId = runId;
        this.workerId = workerId;
    }

    public ApiEndpoint endpoint() {
        return endpoint;
    }

    public String accessToken() {
        return tokenProvider.currentToken();
    }

    public String runId() {
        return runId;
    }

    public String workerId() {
        return workerId;
    }
}
~~~

`TokenProvider` is a project-defined interface for retrieving or refreshing tokens. Do not store tokens directly in run metadata. For parallel tests, the API client may be shared if the implementation is thread-safe; token caches and mutable headers must have synchronized designs.

Do not modify default headers on a shared client per test if the HTTP library retains mutable state. Create a separate request builder per request so correlation ID, tenant, or idempotency key does not leak to another request.

## 7. Acquire tokens from a managed source

Authentication tokens should be issued through an organization-approved identity provider or secret provider. Do not hardcode tokens in source code, test data, YAML, or command lines.

Credential provisioning options may include:

- CI secret injection scoped to the job.
- Workload identity or service account when supported by the runner.
- OAuth 2.0 client credentials for service-to-service if the API uses this flow.
- Short-lived tokens issued by the test environment.
- Dedicated test accounts by role and tenant.

Tokens must match the audience, scope, tenant, and environment. Staging tokens should not be used for sandbox or production. If tests require multiple roles, provision separate identities per role rather than changing permissions on a shared account during execution.

An illustrative interface:

~~~java
public interface TokenProvider {
    String currentToken();
    void refresh();
}
~~~

Real implementations must handle token expiration, issuance failures, timeouts, and synchronization when multiple workers request a refresh simultaneously. If a token is about to expire, the provider can refresh before sending the request. If a 401 is received, refresh and retry once only when the error is confirmed to be an expired token and the request is safe to resend.

Do not refresh indefinitely when the API returns 401 or 403. A 403 usually indicates insufficient permissions; fetching a new token with the same scopes will not automatically resolve missing permissions.

## 8. Distinguish tokens, API keys, and session cookies

Authentication mechanisms are not interchangeable:

| Mechanism | Typical Delivery | Testing Notes |
|---|---|---|
| Bearer access token | Authorization: Bearer token | Check scope, audience, expiry |
| API key | Header or query per API contract | Avoid placing keys in URLs if avoidable |
| Basic authentication | Authorization: Basic credentials | Use only over TLS with dedicated test credentials |
| Session cookie | Cookie header | Manage session and CSRF per application |
| Mutual TLS | Client certificate | Runner needs securely provisioned certificate/key |

Tests must use the exact mechanism specified by the API. Do not send multiple credentials at once "just to be safe," because the server may pick the wrong principal or mask configuration errors.

API keys in query strings easily appear in access logs, proxy logs, and browser history. Prefer headers per the API contract. If the API mandates a query key, redaction must be enforced across all logging layers.

## 9. Manage token lifecycle and refresh

Tokens can expire in the middle of a long test run. The token provider must store expiry metadata, refresh in a controlled way, and avoid exposing the token value.

Principles:

- Acquire the token right before starting a request or via an expiry-aware cache.
- Cache only within the appropriate run/identity scope.
- Do not share tokens across different roles or tenants.
- Use a small clock skew buffer when determining whether a token is about to expire.
- Synchronize refresh so multiple threads do not call the token endpoint unnecessarily at the same time.
- Do not retry continuously when the token endpoint fails.
- Log token issuer, scope, expiry time, and principal alias if permitted; never log the token value.

If multiple workers share a token, know the identity provider's concurrency limits and rate limits. For tests verifying session isolation or logout, issue a separate token per test/identity.

When a token is revoked or refresh fails, tests depending on that token must transition to a clear setup/authentication error state. Do not misclassify it as a business endpoint assertion failure.

## 10. Common headers and per-request headers

Headers can be divided into two groups:

- **Common headers:** applied to most requests in a run, such as Accept, User-Agent, or run ID if supported by the API gateway.
- **Per-request headers:** vary per test or operation, such as Content-Type, correlation ID, idempotency key, tenant, or locale.

A typical JSON request might use:

~~~http
Accept: application/json
Content-Type: application/json
Authorization: Bearer <access-token>
X-Test-Run-Id: RUN-241
X-Test-Worker-Id: worker-2
X-Correlation-Id: RUN-241-TC-ORDER-014-A02
~~~

`X-Test-Run-Id`, `X-Test-Worker-Id`, and `X-Correlation-Id` are custom examples. Send them only if the API gateway or application supports them and has clear conventions. Do not arbitrarily add headers to third-party APIs if the contract does not permit them.

Accept describes the response format the client expects. Content-Type describes the request body format. Do not send Content-Type on requests without a body if the API/client does not require it.

## 11. Correlation ID, trace ID, and idempotency key

These IDs serve different purposes:

| ID | Purpose | Lifecycle |
|---|---|---|
| Run ID | Identifies the entire test run | Used throughout the run |
| Test/Execution ID | Identifies a test case or execution attempt | Specific to each execution |
| Worker ID | Identifies a parallel worker | Within the run scope |
| Correlation ID | Links requests to related logs/events | Follows a business flow |
| Trace ID | Connects spans across services if tracing is enabled | Follows a trace |
| Idempotency key | Identifies a write operation so the server prevents duplicate creation | Follows a business intent and its retries |

A correlation ID does not automatically provide idempotency. Nor does an idempotency key replace a run ID. Use each ID for its intended purpose so logs remain traceable and write operations can be safely retried when supported by the API.

For order creation requests, the idempotency key should stay the same when retrying the same order-creation intent. When creating a new independent order, a new key is required. Do not generate a new key on every retry of the same request, as that can cause the server to create multiple orders.

If the system supports W3C Trace Context, use `traceparent` in the standard format and let the tracing library manage trace/span IDs. Do not fabricate invalid `traceparent` values.

## 12. Headers by tenant, role, and locale

Some APIs require tenant, account context, or locale headers. These values directly affect returned data and access permissions.

Before sending:

- Verify the tenant belongs to the test environment.
- Ensure the token is issued for the corresponding tenant or audience.
- Use an account alias instead of recording credentials in the test record.
- Do not leave a mutable tenant header on a client shared across tests.
- Check locale/timezone if assertions depend on date, currency, or message formatting.
- Record non-sensitive headers used in the execution metadata.

Do not allow tests to set arbitrary tenant IDs if the API forbids it. Client-sent headers do not replace server-side authorization checks. Negative authorization tests must verify that the server rejects invalid tenants/roles.

## 13. Test data must be created per run

Test data must be identifiable and lifecycle-managed. A common convention is combining run ID, worker ID, test ID, and attempt to form a namespace.

Example:

~~~text
run_id       = RUN-241
worker_id    = worker-2
test_id      = TC-ORDER-014
attempt      = 02
external_ref = qa-RUN-241-worker-2-TC-ORDER-014-A02
~~~

When creating a record, store the response ID and external reference in the execution record. Cleanup can then locate the test's exact data via its ID or namespace.

Do not use real emails, phone numbers, or user names as test data unless necessary. Use synthetic data and values generated according to valid domain rules. If data must look like an email, use a test-designated domain per organizational policy.

For relational data, create according to the dependency graph: customer before order, order before payment, and only then check events or notifications. Record parent/child IDs explicitly so cleanup runs in reverse order and failures mid-setup can be investigated.

## 14. Choose deterministic and reproducible data

Random data helps avoid collisions but can make reproduction harder. Fixed data is easy to compare but can collide when multiple workers run in parallel.

You can combine both:

- Use a stable seed derived from run ID and test ID to generate reproducible data.
- Add worker ID and attempt when needed to avoid collisions.
- Record the seed in execution metadata.
- Store server-returned IDs rather than only storing inputs.
- For retries of the same execution, decide explicitly whether to reuse the record or create a new one.
- Delete old data by namespace before reusing a seed if safe and permitted.

Do not use a standalone timestamp as a unique identifier; two workers can generate duplicate values within the same time resolution. UUIDs or system-issued IDs are generally more suitable.

## 15. Prepare data via API setup

If a test needs to create data through an API, use a helper or fixture with clear responsibilities:

1. Verify the base URL and token.
2. Create required parent data.
3. Store the returned ID immediately after creation.
4. Create child data with a dedicated external reference.
5. Verify the data is ready for the test steps.
6. Return an object containing the IDs and necessary metadata.
7. Register cleanup for each resource after successful creation.

Java example assuming a project API client:

~~~java
public final class OrderTestData implements AutoCloseable {
    private final ApiClient api;
    private final String customerId;
    private final String orderId;

    private OrderTestData(ApiClient api, String customerId, String orderId) {
        this.api = api;
        this.customerId = customerId;
        this.orderId = orderId;
    }

    public static OrderTestData create(ApiClient api, String externalRef) {
        String customerId = api.createCustomer(externalRef + "-customer");
        try {
            String orderId = api.createOrder(customerId, externalRef + "-order");
            return new OrderTestData(api, customerId, orderId);
        } catch (RuntimeException setupFailure) {
            try {
                api.deleteCustomer(customerId);
            } catch (RuntimeException cleanupFailure) {
                setupFailure.addSuppressed(cleanupFailure);
            }
            throw setupFailure;
        }
    }

    public String orderId() {
        return orderId;
    }

    @Override
    public void close() {
        RuntimeException firstFailure = null;
        try {
            api.deleteOrder(orderId);
        } catch (RuntimeException cleanupFailure) {
            firstFailure = cleanupFailure;
        }

        try {
            api.deleteCustomer(customerId);
        } catch (RuntimeException cleanupFailure) {
            if (firstFailure == null) {
                firstFailure = cleanupFailure;
            } else {
                firstFailure.addSuppressed(cleanupFailure);
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
~~~

This is an illustrative example. The `close` method attempts to delete the customer even if deleting the order fails, attaching the second cleanup error to the first. The fixture calls `close` during teardown; if the test already has an original failure, the framework should preserve the test error as primary and record the cleanup failure as secondary. If the delete API has eventual consistency, wait within a time bound for deletion to complete.

## 16. Fixtures and data scoping

Choose the scope of the API client, token, and data based on safe shareability:

| Component | Typically Appropriate Scope | Reason |
|---|---|---|
| Immutable base URL/config | Run | Shared within a single environment |
| HTTP connection pool | Run or worker if thread-safe | Reuse connections |
| Token provider | Run per identity/role | Manage expiry and refresh |
| Individual user token | Test or worker per account | Avoid sharing sessions across wrong identities |
| Correlation ID header | Request | Prevent another test's ID from leaking |
| Mutable dataset | Test or worker namespace | Avoid write contention |
| Shared seeded read-only data | Run | Safe to share if never modified |
| Async subscription/consumer | Test or worker | Avoid receiving wrong events |

A run-scoped fixture can provide the API client; a function-scoped fixture creates data records and cleans up. If a test changes tenant, locale, or token, create a separate request context instead of mutating global default headers.

## 17. Handle asynchronous APIs with correlation IDs

An asynchronous API may return HTTP 202 Accepted along with an operation ID or resource ID. That only confirms the request was accepted, not that the business operation has completed.

Typical flow:

1. The client sends a command with a correlation ID.
2. The API validates and accepts the command.
3. The service puts a message on a queue or creates an operation.
4. A worker processes asynchronously.
5. The operation status transitions from pending to succeeded or failed.
6. The test queries the status or waits for the corresponding event.

~~~mermaid
sequenceDiagram
    participant T as API Test
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Data Store
    T->>A: POST command + correlation ID
    A-->>T: 202 Accepted + operation ID
    A->>Q: Publish command
    Q->>W: Deliver message
    W->>D: Process and persist result
    T->>A: GET operation status
    A-->>T: pending / succeeded / failed
    T->>T: Assert terminal state
~~~

Tests must store the operation ID and correlation ID immediately upon receiving the response. On timeout, use these IDs to query status and search logs. Do not resend the command just because the result is not visible yet; first check whether the initial request was accepted.

## 18. Poll status with a bounded timeout

Do not use a fixed sleep and assume the event has been processed. Processing time can vary with load. Use time-bounded polling, increasing wait intervals, and clear termination conditions.

Java example:

~~~java
import java.time.Duration;
import java.time.Instant;

public final class Await {
    public static OperationStatus untilTerminal(
            OperationClient client,
            String operationId,
            Duration timeout) throws InterruptedException {

        Instant deadline = Instant.now().plus(timeout);
        long delayMs = 200;

        while (true) {
            long remainingMs = Duration.between(Instant.now(), deadline).toMillis();
            if (remainingMs <= 0) {
                break;
            }

            OperationStatus status = client.getStatus(
                operationId, Duration.ofMillis(remainingMs)
            );

            if (status.isTerminal()) {
                return status;
            }

            long waitMs = Math.min(
                delayMs,
                Math.max(1, Duration.between(Instant.now(), deadline).toMillis())
            );
            Thread.sleep(waitMs);
            delayMs = Math.min(delayMs * 2, 2000);
        }

        throw new AssertionError(
            "Operation did not reach terminal state: " + operationId
        );
    }
}
~~~

In this example, `OperationClient` provides a `getStatus` overload taking a request timeout; the HTTP client must enforce that timeout so a single request cannot exceed the overall deadline. In production test code, handle 429/5xx responses per policy, add jitter if multiple workers poll concurrently, and record the final poll result for investigation. Timeouts should be configured based on SLAs or test environment characteristics; do not increase them indefinitely just to make tests green.

If the API returns `Retry-After`, respect that header within the overall timeout limit. The polling endpoint should be a safe read operation that does not create additional commands.

## 19. Wait for events instead of polling when appropriate

Some systems allow tests to subscribe to an event stream, webhook capture, or message broker. In that case, the test can wait for an event carrying the corresponding correlation ID.

Conditions to ensure:

- Subscription is established before sending the command if events can be emitted quickly.
- The consumer receives only events belonging to the run/test namespace.
- Correlation ID is preserved across services.
- The consumer has a timeout and closes the subscription during teardown.
- Events are saved as artifacts if the test fails.
- The test handles duplicate or out-of-order events according to the system contract.

Do not assume an event is delivered exactly once. Many brokers provide at-least-once semantics; consumers/tests can receive duplicates. Assertions should rely on event ID or business key and the system's deduplication rules.

If a subscription receives no events, distinguish between an event not being emitted, an event emitted but not received by the consumer, a wrong correlation ID filter, or the consumer connecting after the event had already arrived.

## 20. Retry, timeout, and idempotency for API requests

Retries should be based on request type and server state:

| Situation | Handling Approach |
|---|---|
| GET fails due to transient network error | May retry with limits and backoff |
| POST creating a resource times out, unclear if server processed | Look up by idempotency key or external reference first |
| POST with server-supported idempotency key | May retry with the same key per API contract |
| PUT/DELETE idempotent by contract | May retry with limits, still verify state |
| HTTP 401 | Check expiry, audience, and refresh token per policy |
| HTTP 403 | Check role/scope/tenant; do not refresh indefinitely |
| HTTP 429 | Respect Retry-After and rate limits |
| HTTP 5xx | Collect response/logs, retry with limits if operation is safe |

Set connect timeout, request timeout, and async operation timeout separately. Connect timeout controls connection establishment time; request timeout limits waiting for an HTTP response; async timeout limits waiting for business completion after the API has accepted the command.

Do not retry all exceptions the same way. Assertion failures, validation errors, or 4xx errors caused by bad data are usually not fixed by retrying. Every retry must log the attempt and maintain correlation/idempotency keys with proper semantics.

## 21. Log requests/responses for investigation while redacting

API diagnostics need enough facts to reproduce a request without exposing tokens or sensitive data.

What can be stored:

- HTTP method and sanitized path.
- Host/base URL and environment.
- Status code and duration.
- Request ID, correlation ID, operation ID.
- Allowlisted headers such as Accept, Content-Type, and test run ID.
- Body with passwords, tokens, emails, or sensitive fields removed.
- Sanitized response body when needed.
- Retry count and timeout category.

Do not log Authorization, Cookie, Set-Cookie, API keys, or raw token endpoint responses. Do not enable full wire logging in CI without a verified masking mechanism.

An illustrative diagnostics record:

~~~json
{
  "run_id": "RUN-241",
  "execution_id": "EXE-TC-ORDER-014-A02",
  "environment": "staging",
  "method": "POST",
  "path": "/v1/orders",
  "status": 202,
  "duration_ms": 184,
  "correlation_id": "RUN-241-TC-ORDER-014-A02",
  "operation_id": "OP-TEST-8841",
  "authorization": "[REDACTED]"
}
~~~

Artifacts must have appropriate access permissions and retention. If raw packets or raw bodies are needed for investigation, store them in a restricted-access area and only after authorization.

## 22. Manage data and cleanup when a test fails

Test data may have been successfully created even if a subsequent assertion fails. Cleanup must run within the fixture lifecycle and store resource IDs as soon as they are received.

Principles:

1. Delete only resources owned by the test/run.
2. Delete by specific ID or namespace, not by broad criteria that could match someone else's data.
3. Clean up in reverse order of data creation dependencies.
4. Make cleanup idempotent and time-bounded.
5. If cleanup fails, record the resource ID and error for a janitor process to handle.
6. Do not delete necessary evidence before collecting diagnostics.
7. Do not roll back or reset shared environment data.

For data with a customer → order → payment relationship, it is usually necessary to handle the payment/test transaction first, then the order, and finally the customer, according to actual APIs and deletion policies. If payments are immutable audit records, they might not be deletable; use a test tenant or synthetic data that the system expires automatically.

## 23. Parallel execution and avoiding data collisions

Multiple workers can share a base URL and API client, but write data must be separated. Common conflicts:

- Two workers create the same external reference.
- One test deletes a record that another test is verifying.
- Multiple tests modify the same account or tenant.
- Reused correlation ID causes one test to receive another test's event.
- A shared token lacks permissions for one role.
- Too-frequent polling triggers API rate limits.

Use an identifier combining run ID, worker ID, test ID, and attempt. If the test framework provides a worker ID, use that value; otherwise, generate a unique ID when the worker initializes and record it in metadata.

Do not use test sequence numbers to generate unique IDs if execution order can vary between runs. Do not assume tests run sequentially just because local execution uses a single worker.

## 24. Verify data before running and after cleanup

Before the test, verify input preconditions via API or fixture:

- Account/tenant exists and has the right role.
- Seeded data has the expected state.
- The external reference is not already in use in the current namespace.
- Dependencies and endpoints are ready.
- The token is valid and has required scopes.
- The test does not depend on data created by another test without declaring it.

After the test, verify cleanup:

- Resource IDs have been deleted or transitioned to an expired state.
- No unexpected pending operations remain.
- Subscriptions/consumers are closed.
- Short-lived tokens have been revoked if required by procedure.
- Artifacts and cleanup summary have been saved.
- Remaining resources have an owner and scheduled janitor handling time.

If a delete API returns 202, that may only mean the deletion request was accepted. Wait for a terminal state or verify the resource no longer exists according to the API contract.

## 25. A sample configuration per test run

Example metadata without secrets:

~~~yaml
run:
  id: RUN-241
  build: 2.8.1-rc3
  environment: staging
  worker: worker-2

api:
  base_url: https://staging-api.example.test/
  connect_timeout_ms: 3000
  request_timeout_ms: 10000
  async_timeout_ms: 30000
  allowed_hosts:
    - staging-api.example.test

auth:
  token_source: ci-secret-provider
  principal_alias: qa-order-writer
  required_scopes:
    - orders.write
    - orders.read

headers:
  accept: application/json
  content_type: application/json
  test_run_id: RUN-241
  worker_id: worker-2

data:
  namespace: qa-RUN-241-worker-2
  synthetic_data_only: true
  cleanup_owner: test-run
~~~

Values in the sample are illustrative. Actual tokens are fetched from the secret provider at runtime and must not be written to the metadata file. Configuration is saved alongside the run so investigators know which endpoint, principal alias, scope, headers, and namespace were used.

## 26. Example of an API test from setup to cleanup

An asynchronous order testing flow can be organized as follows:

1. Run fixture validates the base URL and creates the API client.
2. Token provider fetches a token with `orders.write` and `orders.read` scopes.
3. Test fixture creates a customer with a dedicated external reference.
4. Test sends POST to create an order with a correlation ID and idempotency key.
5. API returns 202 with an operation ID.
6. Test polls operation status within the configured timeout.
7. When the operation succeeds, test performs GET order and checks its status.
8. On error, diagnostics log the status code, operation ID, correlation ID, and sanitized response.
9. Teardown deletes order/customer by resource ID and verifies cleanup.
10. If cleanup fails, save resource IDs to the cleanup summary for later handling.

The test does not resend POST when a response times out without first looking up the operation by idempotency key or external reference. If the operation was already created, the test continues tracking that same operation instead of creating another order.

This flow preserves traceability from run configuration through requests, events, data, and cleanup. Someone else can open the execution record and see which host the test called, which principal alias it used, what correlation ID it sent, and which resources it created.

## 27. Common pitfalls

**Hardcoding base URLs in tests:** every environment requires code changes or risks calling the wrong endpoint. Move base URL into run configuration and validate against an allowlist.

**Falling back to local when staging URL is missing:** tests can silently run against the wrong environment without error. Fail fast when required configuration is missing.

**Ad-hoc string concatenation for URLs:** wrong slashes or path prefixes lead to a different endpoint. Normalize base URL and use a URI/path resolver.

**Storing fixed tokens in the repository:** tokens expire or leak. Use a secret provider and short-lived tokens.

**Using one token for all roles:** permissions and tenants get mixed up. Issue appropriate identities per role and scope.

**Leaving Authorization headers in logs:** artifacts expose credentials. Redact headers and disable unsafe wire logging.

**Putting correlation IDs in mutable default headers:** a later test's request may carry the previous test's ID. Construct headers per request.

**Sharing write data across workers:** tests delete or modify each other's records. Create namespaces per run/worker/test.

**Creating data without saving returned IDs:** cleanup does not know what to delete or has to perform broad searches. Save IDs immediately after each successful creation.

**Retrying POST with a new idempotency key:** the server may create duplicate resources. Keep the same key for retries of the same intent.

**Treating HTTP 202 as complete:** the test finishes before the worker finishes processing. Wait for the operation or event to reach a terminal state.

**Infinite polling:** CI hangs when a service never finishes. Set a deadline and record the final state.

**Deleting data before collecting evidence:** traces of the failure are lost. Collect diagnostics before cleanup.

**Using real data unnecessarily:** increases risk and makes tests harder to share. Use synthetic data and masking.

## 28. Checklist for per-run API and data preparation

**Before running**

- [ ] Run ID, build ID, environment, and suite revision are present.
- [ ] Base URL is supplied from a defined configuration source.
- [ ] URL is valid, host is allowlisted, and scheme is appropriate.
- [ ] No production endpoint is in standard test configuration.
- [ ] Token provider uses the right identity, audience, tenant, and scope.
- [ ] Token is issued from a secret provider, not stored in source or artifacts.
- [ ] Common headers and per-request headers are separated.
- [ ] Correlation ID and idempotency key have dedicated generation rules.
- [ ] Timeouts, retries, and async deadlines are configured.
- [ ] Data namespace is created per run/worker/test.

**During execution**

- [ ] Every request uses base URL and token from the run context.
- [ ] Correlation ID is propagated across requests/events if supported by the system.
- [ ] Resource ID and operation ID are saved immediately upon receiving responses.
- [ ] Authorization, Cookie, or secrets are not logged.
- [ ] Polling has a deadline and causes no side effects.
- [ ] Retries follow idempotency semantics and Retry-After.
- [ ] Mutable data is not shared between unrelated tests.
- [ ] Status, duration, attempt, and sanitized errors are recorded.

**After execution**

- [ ] Collect required responses, operation states, and logs before cleanup.
- [ ] Delete only data owned by the run.
- [ ] Verify deletion state if the API processes asynchronously.
- [ ] Record leftover resources and cleanup failures.
- [ ] Close subscriptions, clients, or dependent resources.
- [ ] Store non-sensitive configuration metadata alongside the test report.
- [ ] Verify no tokens or personal data are present in artifacts.

## 29. Operating principles

Preparing base URLs, tokens, headers, and data per run requires upholding the following principles:

1. **One clear run context:** endpoint, identity, headers, timeouts, and namespace have defined configuration sources.
2. **Fail fast on misconfiguration:** validate base URL, allowlist, and permissions before execution.
3. **Lifecycle-managed credentials:** short-lived tokens with proper scopes that never appear in logs.
4. **Properly scoped headers:** immutable common headers at the run level; correlation and idempotency keys per request.
5. **Owned data:** every record is tagged with run/worker/test and has a resource ID for cleanup.
6. **Correlated async flows:** requests, operations, events, and logs can be linked together.
7. **Bounded polling and retries:** honor timeouts, `Retry-After`, and idempotency semantics.
8. **Properly scoped cleanup:** delete only test-owned data and preserve evidence before deletion.
9. **Safe diagnostics:** log enough to investigate while redacting secrets and sensitive data.
10. **Reproducible:** store build, environment, config source, principal alias, namespace, and attempt in execution metadata.

When every test run has its own API configuration and data, the team can identify precisely which environment requests went to, which permissions they used, which resources they affected, and how far processing progressed. That enables synchronous and asynchronous API tests to run independently, safely in parallel, easily diagnosable, and reproducibly across local and CI runs.
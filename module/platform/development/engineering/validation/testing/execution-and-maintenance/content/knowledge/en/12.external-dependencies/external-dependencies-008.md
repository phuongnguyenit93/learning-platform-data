# Identifying Passing Tests Caused by Simulations That Do Not Reflect Real Contracts

A test can PASS even while the real integrated system still fails. This commonly occurs when a test replaces a dependent service with a mock, stub, or fake whose behavior is simpler than the real provider's. The test confirms the logic of the component under test under simulated conditions, but it does not prove the two systems actually agree on protocol, schema, authentication rules, errors, timeouts, or data semantics.

In test operations, simulation is a valuable tool for creating deterministic conditions, isolating defects, and running fast. Risk arises when a team interprets simulated results as proof of real integration. A mock programmed to return HTTP 200 with expected JSON can make tests pass even after the real API has renamed fields, changed error codes, added required headers, or altered retry rules.

This article explains how to distinguish evidence levels across mocks, stubs, fakes, and sandboxes; recognize signs of false-positive passes; verify consumer–provider contracts; design multi-layered tests; and document limitations so conclusions never outstrip what was actually verified.

## 1. Distinguishing test results from evidence scope

A PASS status only carries meaning within the conditions the test actually exercised. When a dependency is simulated, the test does not call the real provider and cannot prove by itself that the provider honors that simulated behavior.

For example, an order service calls a payment service. The test configures a payment mock to return:

~~~json
{
  "status": "APPROVED",
  "transactionId": "txn-test-001"
}
~~~

It then asserts the service marks the order paid. The PASS result proves the code handles the mock-supplied response properly. It does NOT prove:

- The real provider returns this exact JSON structure.
- The provider uses these exact data types and field names.
- HTTP status, headers, and content type match.
- Authentication and authorization work.
- The provider handles idempotency keys properly.
- Timeouts, retries, rate limits, and network errors are handled properly.
- A transaction was actually recorded in the payment system.

Therefore, reports should explicitly state whether a test verifies internal logic, communication contracts, or live integration.

## 2. How do mocks, stubs, fakes, and virtual services differ?

Terms may vary slightly across teams and frameworks. Standardize naming within the project.

| Type | Purpose | Characteristics | Primary limitation |
|---|---|---|---|
| Stub | Returns predetermined answers | Supplies data for test scenarios | Does not model full provider rules |
| Mock | Sets expectations and verifies interactions | Checks calls, arguments, call counts, or ordering | Can assert implementation details instead of contracts |
| Fake | Simple working implementation | May store data in memory or emulate a repository | Not equivalent to all properties of the real system |
| Simulator | Simulates part of a system's behavior or state | Can support multiple states and scenarios | Simulation scope is bounded |
| Service virtualization | Replaces a dependent service across a network protocol | Consumer calls a simulated endpoint like a service | Only trustworthy within maintained configuration and models |
| Provider sandbox | Vendor-operated test environment | Uses vendor test endpoints, credentials, and rules | May differ from production in data, quotas, config, or availability |

Mocks and stubs typically run inside the test process. Service virtualization typically sits at the network boundary and can simulate HTTP, messaging, or other protocols. A sandbox has a real provider behind it, yet remains a test environment with its own limitations.

Never refer to all of the above as "the real API." Record the exact dependency type used in each test.

## 3. When is simulation the right choice?

Simulation is especially useful when the goal is testing consumer logic under controllable conditions.

Suitable cases:

- Checking consumer handling of success and error responses.
- Generating timeouts, network errors, or abnormal responses hard to reproduce reliably.
- Testing retry, fallback, and circuit breaker logic.
- Decoupling unit tests from the speed or availability of external services.
- Avoiding creating real transactions or affecting external systems.
- Testing rare branches like rate limits, expired tokens, or incomplete provider data.
- Keeping tests fast and deterministic in CI.

Simulations must reflect the contract the consumer is allowed to rely upon. If a mock is written solely to satisfy current code, it can validate a false assumption. For example, if the consumer assumes `customerId` is always present even though the provider contract allows omitting it, a mock that always populates it masks null or optional-field handling bugs.

## 4. Signs of tests passing due to overly permissive simulations

Common warning signs include:

- Mocks return a fixed success response for every request.
- Mocks accept any URL, header, query parameter, or payload.
- Mocks do not check data types, required fields, enums, or formats.
- Mocks bypass authentication, authorization, and tenant boundaries.
- Mocks do not simulate timeouts, `Retry-After`, rate limits, or connection errors.
- Mocks are updated alongside the consumer without independent verification against the provider.
- Tests only verify the mock was called without inspecting request contents.
- Fakes ignore transactions, concurrency, persistence, or event ordering.
- Sandboxes are only tested along a single happy path with one account.
- Contracts or schemas lack an owner and are not updated when the provider changes.

A major warning sign is when a test can only pass because the mock was configured to mirror the test's own expectations. If mock and assertion stem from the same unverified assumption, both can be wrong while remaining mutually consistent.

## 5. Example: mock verifies logic while missing contract mismatch

Suppose a consumer sends a payment creation request. The provider contract requires a JSON field `amountMinor` in minor currency units and an `Idempotency-Key` header.

Instead, the consumer code sends:

~~~json
{
  "amount": 1250,
  "currency": "VND"
}
~~~

A mock test might simply check the endpoint was called and return a success response:

~~~java
when(paymentClient.charge(any()))
    .thenReturn(new PaymentResult("APPROVED", "txn-01"));
~~~

The service test passes because the mock does not inspect the actual request. Yet the provider will reject the request due to missing `amountMinor` or the idempotency header.

An improvement is verifying the request at the consumer boundary:

~~~java
ArgumentCaptor<PaymentRequest> captor =
    ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentClient).charge(captor.capture());

PaymentRequest request = captor.getValue();
assertEquals(1250, request.amountMinor());
assertEquals("VND", request.currency());
assertNotNull(request.idempotencyKey());
~~~

This example inspects the object the consumer passes to the client. If serialization, HTTP headers, or adapters can transform the request, add HTTP-client-layer tests or contract tests to verify what is actually sent over the wire.

## 6. Inspecting the request actually sent

A service-layer mock may only see objects before serialization. Bugs in the HTTP adapter layer can still slip through:

- Wrong path or HTTP method.
- Wrong header name or missing required header.
- Wrong `Content-Type` or `Accept` header.
- Wrong encoding or serialization.
- Wrong query parameter formatting.
- Wrong URL path handling and percent-encoding.
- Wrong timeout or TLS configuration.
- Token attached with wrong audience or scope.

A mock HTTP server such as WireMock or an equivalent tool can receive real requests from the application's HTTP client. The test then inspects method, URL, headers, and body.

Java-style WireMock example:

~~~java
stubFor(post(urlEqualTo("/v1/payments"))
    .withHeader("Content-Type", containing("application/json"))
    .withHeader("Idempotency-Key", matching(".+"))
    .withRequestBody(matchingJsonPath("$.amountMinor", equalTo("1250")))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "status": "APPROVED",
              "transactionId": "txn-test-001"
            }
            """)));
~~~

This is still a simulated server. It checks requests at the HTTP protocol level and how the client handles responses, but does not prove the real provider behaves the same way. Confidence depends on reconciling stubs with official contracts and backing them with provider verification or sandbox tests.

## 7. What does an integration contract include?

A contract describes how consumer and provider communicate. Contracts can take the form of OpenAPI, AsyncAPI, message schemas, protocol specifications, protobuf definitions, or consumer-driven contracts.

A contract typically covers:

- Endpoints, methods, operations, or message topics.
- Request paths, queries, headers, and bodies.
- Data types, required fields, optional fields, and enums.
- Date/time formats, currency, decimal precision, and timezones.
- Authentication, authorization, scopes, and tenants.
- Response statuses, headers, and bodies.
- Error codes and error structures.
- Idempotency, pagination, and ordering rules.
- Timeouts, retries, rate limits, and `Retry-After` where defined.
- Event ordering, delivery guarantees, and schema versions for async systems.
- Compatibility rules for adding, modifying, or removing fields.

An API specification document does not necessarily capture every operational property. For example, OpenAPI may describe responses and status codes without proving real provider rate limits, latency, or availability.

## 8. Consumer-driven contract testing

Consumer-driven contract testing verifies the interactions a consumer actually needs the provider to support. The consumer defines request and response expectations; the contract is stored, and the provider verifies its implementation satisfies those interactions.

High-level flow:

~~~text
Consumer test
     |
     v
Define expected request/response
     |
     v
Publish versioned contract
     |
     v
Provider verification
     |
     v
Compatibility result
     |
     v
Deploy / release decision
~~~

Typical workflow:

1. The consumer writes tests for a required interaction.
2. The contract tool records expected requests and responses.
3. The contract is published with consumer version and provider version or branch.
4. The provider runs verification against its implementation.
5. Results are saved and linked to builds.
6. The pipeline checks compatibility before deployment or release.

Pact is one example of a consumer-driven contract testing ecosystem. The specific tool matters less than ensuring contracts are versioned, providers actually verify them, and pipelines gate on results.

## 9. Provider verification is not the same as running mock tests

Mock tests usually run on the consumer side with simulated responses. Provider verification executes contract interactions against the provider implementation or an appropriate verification environment.

Provider verification should confirm:

- The provider accepts requests structured per the contract.
- The provider returns responses with compatible statuses and bodies.
- Required, optional, and enum fields follow the contract.
- Authentication or provider state is set up appropriately.
- Required data states can be prepared.
- The provider does not break published behavior without updating the contract.

A passing provider verification indicates verified interactions are compatible under verification conditions. It does not automatically prove every production flow, performance target, availability target, or deployment config is correct.

If provider verification uses a test database or downstream stubs, document that boundary clearly. Avoid claiming full end-to-end integration was verified when parts of the dependency graph remained simulated.

## 10. Verifying schemas and serialization independently

One common source of defects is schema drift: consumer and provider no longer agree on data structure or semantics.

Check:

- Field names and data types.
- Required vs. optional fields.
- Nullable vs. absent fields.
- Enum values and handling of unknown values.
- Numeric precision, scale, and units.
- Timestamp formats, timezones, and precision.
- Encoding, escaping, and Unicode.
- Nested objects, arrays, and cardinality.
- Unknown field policies.
- Versioning and backward compatibility.

Simple response schema example:

~~~json
{
  "type": "object",
  "required": ["status", "transactionId"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["APPROVED", "DECLINED", "PENDING"]
    },
    "transactionId": {
      "type": "string",
      "minLength": 1
    },
    "message": {
      "type": ["string", "null"]
    }
  },
  "additionalProperties": true
}
~~~

This illustrative schema shows `message` can be `null` or absent, whereas `status` and `transactionId` are required. Real contracts should further specify formats, semantic constraints, and compatibility behaviors.

Do not validate schemas using only a single successful JSON sample. Include tests for missing fields, wrong types, new enum values, `null`, boundary values, and unknown fields per consumer policy.

## 11. Verifying error codes and error behavior

Simulations often model only success responses. Real providers can return errors differently, causing consumers to mishandle or mis-retry requests.

Scenarios to consider:

- `400` or validation errors.
- `401` on missing or expired tokens.
- `403` on missing permissions or wrong tenant.
- `404` when a resource does not exist.
- `409` on conflicts or misused idempotency keys.
- `422` when a request is syntactically valid but violates business rules.
- `429` when rate limits are exceeded.
- `5xx` when the provider encounters failures.
- Timeouts, connection resets, or malformed responses.
- Empty or unparseable response bodies.

Do not assume every error should be retried. Retrying `400` or `403` rarely resolves the root cause; retrying `429` should honor `Retry-After` if specified by contract; retrying `5xx` requires bounded attempts and backoff. For non-idempotent operations, retries can create duplicate transactions without proper idempotency mechanisms.

Tests should verify status codes, error bodies, retry behavior, and business state impact.

## 12. Verifying authentication and authorization

Mocks often bypass authentication to simplify service tests. That makes sense for unit tests, yet is insufficient to verify integration.

Include appropriate tests for:

- Valid, expired, missing, or invalid-signature tokens.
- Audience, issuer, and scopes.
- Roles and permissions.
- Tenant or account boundaries.
- Credential rotation.
- Mutual TLS or certificates when used.
- Behavior when the provider denies access.

Never store real tokens in fixtures or logs. Use securely managed sandbox credentials or short-lived tokens. Reports should state the identity types and scopes tested without logging secret values.

If a mock always returns `200` regardless of the token, the test only verifies post-response logic. It does not prove the client constructs, attaches, or refreshes credentials properly.

## 13. Verifying timeouts, retries, and rate limits

Service virtualization can simulate latency or network errors, though simulation only proves the consumer handles the configured scenario.

Identify:

- Connect timeout and response read timeout.
- Overall operation deadline.
- Maximum retry count.
- Backoff and jitter.
- Which error codes are retried.
- How `Retry-After` is handled.
- Circuit breakers and half-open states.
- Rate limits per account, endpoint, or tenant.
- Behavior when a response arrives after timeout.
- Request cancellation and connection release.

For example, a request timing out at the consumer does not mean the provider failed to process it. The provider may have completed the transaction while the response was lost. For transaction-creating operations, test idempotency or reconciliation states to prevent duplicate records.

Sandboxes may use lower quotas or different rate-limit models than production. Document this limitation in reports and do not extrapolate production capacity from a handful of sandbox requests.

## 14. Testing asynchronous systems and message brokers

With queues, event buses, or webhooks, the contract goes beyond payload structure. Inspect metadata and delivery semantics as well:

- Topics, queues, or routing keys.
- Message schemas and schema versions.
- Headers, correlation IDs, and causation IDs.
- Delivery semantics: at-most-once, at-least-once, or other guarantees.
- Ordering within partition/key boundaries.
- Duplicate delivery and idempotent consumers.
- Retries, dead-letter queues, and poison messages.
- Acknowledgements and visibility timeouts.
- Eventual consistency and convergence times.

An in-memory fake queue might deliver messages immediately in strict order. A real message broker can redeliver, delay, redistribute, or reorder across partitions. Passing tests on a fake do not prove consumers handle those properties.

Use integration tests with a realistic compatible broker or managed container alongside contract tests for schemas and headers. Verify duplicates, redeliveries, malformed payloads, and dead-letter behavior.

## 15. Provider sandboxes: useful, yet not production

Sandboxes generally allow testing requests/responses against the vendor's API without production impact. This provides stronger evidence of provider communication than mocks, yet still carries limitations.

Sandboxes can differ from production in:

- Service version or configuration.
- Datasets and account states.
- Credentials, scopes, and auth flows.
- Rate limits, quotas, and latency.
- Supported features or transaction types.
- Downstream integrations.
- Maintenance windows and availability.
- Webhook mechanisms and event delivery timing.

Record the environment endpoint, provider version if available, credential type, test account/fixture, timestamps, and known limitations. Never include secrets in reports.

If a sandbox does not support a scenario, mark the test unverified or use simulation with documented limitations. Never report PASS simply because a case could not be executed.

## 16. Designing a multi-layered testing strategy

No single test type can prove all integration behavior. Combine multiple layers, each with a clear purpose.

| Test layer | Dependencies | Objective | Evidence |
|---|---|---|---|
| Unit test | Mocks/stubs/fakes | Consumer logic under deterministic conditions | Assertions and interactions |
| Adapter test | Mock HTTP server or local broker | Serialization, URLs, headers, client protocol | Actual requests/responses on simulated wire |
| Contract test | Versioned contract | Consumer expectations and provider compatibility | Contract artifacts and verification results |
| Provider verification | Provider implementation or verification environment | Provider satisfies published interactions | Provider verification reports |
| Integration test | Real dependencies or compatible containers | Connectivity and behavior across components | Logs, traces, state, and results |
| Sandbox test | Provider sandbox | Communication via vendor test endpoints | Request IDs and sandbox results |
| End-to-end test | Near-production system or approved environment | Business flows spanning multiple systems | Traces and final end-to-end state |

Unit tests are numerous and fast. Integration and sandbox tests are typically fewer, slower, and environment-dependent. Select tests based on risk rather than trying to turn every unit test into an end-to-end test.

## 17. Preventing contract drift between mocks and providers

Contract drift occurs when mocks, schemas, or fixtures no longer match the active contract.

Ways to reduce drift:

1. Use versioned contracts as the reference source.
2. Generate client models or stubs from schemas where appropriate.
3. Validate mock requests/responses against schemas.
4. Run provider verification in the provider's pipeline.
5. Publish contract artifacts and retain history.
6. Check consumer/provider compatibility prior to release.
7. Assign an owner responsible for updating contracts.
8. Track breaking changes and backward compatibility.
9. Avoid updating mocks solely to make tests pass without updating the contract.
10. Record the contract version used in each Run ID.

Code generation from schemas reduces typos but does not verify business semantics. Test rules such as amounts being in minor currency units, timestamps in UTC, or permitted status transitions.

## 18. Consumers and providers evolving independently

In multi-team systems, consumers and providers often release on different schedules. Contract tests help catch incompatible changes prior to integration.

Example:

- A new consumer starts sending a `regionCode` field.
- The old provider does not recognize it but ignores unknown fields.
- A new consumer requires the response to include `settlementStatus`.
- The current provider does not supply that field yet.

The first change may be backward-compatible if the provider tolerates unknown fields; the second change may break the new consumer if a required field is absent.

Determine compatibility direction:

- Will the new provider serve old consumers?
- Will the new consumer work with the currently deployed provider?
- Are new fields optional or required?
- Could a new enum value cause old consumers to fail parsing?
- Do default or semantic changes have impacts that schemas cannot express?

Store the compatibility matrix alongside release plans. Contract verification only checks declared interactions; supplement with integration or exploratory testing for out-of-contract behaviors.

## 19. Provider test state and data

Provider verification or sandbox tests require reproducible data state. If provider state is unstable, the same request can return varying results.

Prepare:

- Test accounts or tenants.
- Owned resource IDs or fixtures.
- Pre-call state.
- Ways to create and reset provider state.
- Distinct idempotency keys per Run ID.
- Data lifetimes and cleanup policies.
- Handling for parallel tests.

Do not let multiple tests share a single mutable transaction or resource if they can alter each other's state. In shared sandboxes, create distinct identifiers per Run ID or test case. If a provider does not support resets, document state dependencies and avoid claiming full test reproducibility.

## 20. Observability and evidence when testing dependencies

To investigate integration failures, correlate information from consumer to provider:

- Run ID and Test Case ID.
- Build/commit and contract version.
- Environment ID and dataset/fixture version.
- Request ID, correlation ID, and trace ID.
- Endpoint, method, or message topic.
- Timestamp and timezone.
- HTTP status or broker acknowledgement.
- Secret-redacted logs.
- Provider responses or event references.
- Cleanup outcomes and data states.

A passing result should link to concrete requests. Do not store full payloads if they contain sensitive data; use synthetic data, masking, or retain only needed fields.

If provider logs are inaccessible, explicitly note that evidence comes solely from the consumer side. Never conclude the provider completed business processing purely from a "request sent" log.

## 21. Classifying results by dependency type

Reports should reflect the actual dependencies used:

| Dependency type | Valid conclusions | What remains unproven |
|---|---|---|
| In-process mock/stub | Consumer handles defined responses | Serialization, network, provider behavior |
| Fake implementation | Consumer works against simplified fake behavior | Full properties of the real system |
| Mock HTTP server | HTTP client builds requests and handles scripted responses | Whether the real provider shares the contract |
| Contract verification | Declared interactions are compatible with verified provider | All flows, performance, and production topology |
| Provider sandbox | Provider test endpoint accepts and processes run scenarios | Whether production config/behavior matches sandbox identically |
| Real dependency integration | Components connect and operate in the tested environment | All production configs, load, and states |
| End-to-end | Selected flows operate across components in tested environment | Out-of-scope flows and all production conditions |

When a suite mixes dependency types, summary reports should break results down by layer. A single aggregate PASS rate can conceal that all integration tests ran solely against mocks.

## 22. Example: payment flow with mocks, contracts, and sandbox

Suppose an ordering system calls a payment provider to create transactions.

**Unit tests with mocks**

- Configure payment client to return `APPROVED`.
- Verify order service updates state per logic.
- Test `DECLINED`, timeout, and error responses.
- Conclusion: consumer logic is verified against defined responses.

**Adapter tests with a mock HTTP server**

- Invoke the application's real HTTP client.
- Verify POST path, headers, body, and serialization.
- Return success and error responses.
- Conclusion: the HTTP adapter sends and receives payloads per the simulated server scenarios.

**Contract tests**

- Consumer records expected requests/responses.
- Contract is versioned and published.
- Provider verification checks the implementation meets interactions.
- Conclusion: declared interactions are compatible in the verification environment.

**Sandbox tests**

- Send requests via the provider's sandbox endpoint.
- Use test credentials and accounts.
- Verify request IDs, transaction states, and callbacks if present.
- Conclusion: executed flows work with the sandbox at test time within documented limits.

Do not merge these four results into one claim that "full payment integration is tested." Each layer answers a distinct question.

## 23. Handling passing mock tests paired with failing integration tests

When mock-based unit tests pass yet integration tests fail, do not assume the integration test is wrong. Compare layers in order:

1. **Request construction:** do internal objects and serialized payloads differ?
2. **Protocol:** are method, URL, headers, content type, and encoding right?
3. **Contract:** are schemas, required fields, enums, and statuses compatible?
4. **Identity:** are tokens, scopes, roles, and tenants valid?
5. **Provider state:** do resource data and preconditions match?
6. **Operational behavior:** do timeouts, retries, rate limits, TLS, or networks interfere?
7. **Downstream dependencies:** did the provider call another service that returned an error?
8. **Test setup:** is the sandbox available and are fixtures still valid?

Capture request IDs, traces, responses, and configurations before altering any mock. If updating mocks to match integration results, update the contract or explain why the old mock was wrong. Never tweak mocks in ways that hide real defects.

## 24. Checklist for evaluating simulated test reliability

~~~markdown
# Mock and external dependency test checklist

## Scope and simulation type
- [ ] Explicitly stated whether mock, stub, fake, simulator, virtual service, or sandbox
- [ ] Identified which parts of the real system actually executed
- [ ] Test objective aligns with dependency type
- [ ] Conclusions do not exceed the verified scope

## Contracts and requests/responses
- [ ] Request method, path, query, and headers are verified
- [ ] Serialization and content type are checked
- [ ] Required, optional, nullable, and enum fields are tested
- [ ] Success and error responses conform to contract
- [ ] Authentication, authorization, and tenants are considered
- [ ] Schemas/contracts have versions and owners

## Error and operational behavior
- [ ] Timeouts, retries, and cancellation are tested
- [ ] Rate limits and Retry-After are handled per contract
- [ ] Idempotency and duplicate requests are considered
- [ ] Network/TLS and connection failures have appropriate scenarios
- [ ] Async events, ordering, and redelivery are considered if applicable

## Evidence and traceability
- [ ] Contract version and provider version are recorded
- [ ] Run ID, request ID, and trace ID are linked
- [ ] Sandbox endpoints and limitations are documented
- [ ] Secrets and sensitive data do not appear in logs
- [ ] Provider verification or integration evidence is accessible
- [ ] Mock results and real dependency results are reported separately
~~~

Adapt this checklist to the dependency type. REST APIs, message brokers, file transfers, and database connectors carry distinct contract risks.

## 25. Sustaining quality in external dependency testing

Mocks, contracts, and integration tests must be maintained alongside consumer/provider changes. When a provider releases a new version, check contract compatibility, update adapters, and rerun relevant tests. When mocks change, include rationale referencing the verified contract or provider behavior.

Metrics to track:

- Ratio of integration tests to mock-only tests for critical flows.
- Contract verification pass/fail counts by provider version.
- Number of schema drifts detected.
- Defects surfacing only in sandbox or integration environments.
- Percentage of mock fixtures with assigned versions and owners.
- Percentage of tests with thorough request/response assertions.
- Failures caused by timeouts, retries, auth, or rate limits.
- Time from a provider change until consumer compatibility is verified.

Periodically audit unused mocks, outdated fixtures, and ownerless contracts. For critical dependencies, maintain at least one verification layer independent of mocks to reduce the risk of simulations validating themselves.

## 26. Principles for drawing conclusions

A passing mock test provides valuable evidence for consumer logic under simulated responses. It does not by itself prove the real provider honors the contract or that the integrated system works properly. Mock HTTP server tests add evidence about client-side serialization and protocol handling; contract verification checks declared interactions; sandbox and integration tests verify real behaviors in specific environments.

Every conclusion must state dependency type, contract version, environment, data, interaction scope, and evidence limits. When mocks and providers disagree, preserve request/response evidence and investigate contract drift before adjusting simulations.

Maintain a clear traceability chain from **test objective → dependency type → contract/schema version → request/response → provider verification or sandbox evidence → Run ID/trace → conclusion limits**. When this chain is transparent, teams can use simulation to accelerate feedback while recognizing any gaps between passing tests and real integration behavior.

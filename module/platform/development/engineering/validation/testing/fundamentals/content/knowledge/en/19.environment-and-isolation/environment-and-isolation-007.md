# Network Dependencies, External Services, and Things Beyond Your Control

**Chapter:** Environment and Isolation  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Identify network dependencies and external services in a system under test.
2. Separate what lies within the team's control from what depends on providers, infrastructure, or network conditions.
3. Choose among test doubles, fakes, mocks, stubs, simulators, sandboxes, contract tests, and real integration testing.
4. Design tests for latency, timeouts, disconnections, DNS, TLS, rate limits, auth failures, and quota limits.
5. Evaluate how the system handles retries, idempotency, circuit breakers, fallbacks, timeouts, and indeterminate states.
6. Test callbacks, webhooks, messages, and async tasks that may arrive late, duplicated, or out of order.
7. Isolate data, credentials, and environments so tests remain stable, safe, and reproducible.
8. Collect logs, metrics, traces, and evidence to separate product defects from dependency or environment errors.
9. State the limits of results when part of a journey relies on services outside the team's control.

## 1. Why Do Network Dependencies Make Testing Harder?

An application may work on a developer's machine yet fail when calling an identity provider, payment gateway, email service, maps, shipping, or partner API. Causes may reside in application code, or stem from DNS, TLS certificates, proxies, firewalls, unstable networks, quotas, authentication configs, or the external service itself.

For instance, a user pays for an order. The app sends a request to the payment gateway. The gateway processes the charge, yet the response is lost in transit. The app sees a timeout and does not know whether payment succeeded. Sending a fresh request without idempotency could charge the customer twice. Marking the order failed immediately could leave order status out of sync with the transaction.

This is a classic distributed-systems problem: one component cannot always know for sure what happened on another component when connectivity breaks.

Testing must examine both application behavior and conditions outside the team's direct control. You cannot force external providers to always respond fast, stay online, or reply at exact moments. You can, however, verify how the application detects, bounds, logs, and recovers when dependencies misbehave.

## 2. Identifying Dependency Boundaries

Before designing tests, list the external systems each journey calls or receives data from.

### 2.1. Common Dependency Types

| Dependency Type | Examples | Testing Risks |
|---|---|---|
| Partner APIs | Payments, identity, credit scoring | Schema changes, timeouts, quotas, auth errors |
| Platform services | Email, SMS, push notifications | Sending limits, delays, bounces, provider outages |
| Network infrastructure | DNS, proxies, firewalls, load balancers | Failed name resolution, dropped connections, misrouting |
| Data services | Search, cache, object storage | Latency, stale data, capacity limits |
| Maps/location services | Geocoding, routing | Quotas, incomplete geo data, latency |
| Identity services | OAuth/OIDC, SSO, identity provider | Expired tokens, key rotation, unavailable issuer |
| Message brokers | Queues, event streaming | Slow consumers, duplicate messages, unguaranteed order |
| Shipping carriers | Label creation, shipment tracking | Delayed status updates, tracking ID not yet active |
| Legacy systems | SOAP, file transfers, external databases | Older protocols, maintenance windows, out-of-sync data |
| Devices or hardware | Printers, scanners, IoT devices | Physical links, firmware, drivers, device state |

### 2.2. Mapping System Boundaries

For each dependency, record:

- Owner and responsible team.
- Protocol, endpoint, and contract version.
- Outbound and inbound data.
- Authentication and authorization methods.
- Timeouts, retries, and rate limits.
- Possible error statuses returned.
- Callback or event mechanisms.
- Available sandbox/test environments.
- How transactions are observed and looked up.
- Fallback behavior when the dependency is down.

~~~mermaid
flowchart LR
    U["User"] --> A["Application"]
    A --> DB[("Internal database")]
    A --> P["Payment gateway"]
    A --> I["Identity provider"]
    A --> N["Email provider"]
    P -. "Webhook" .-> A
    I -. "Token / key" .-> A
    N -. "Delivery status" .-> A
~~~

Diagrams distinguish components the team deploys and observes directly from systems operated by third parties. This boundary shapes test design, failure handling, and the scope of conclusions.

### 2.3. Control Matrix

| Component | Typical Control Level | Testing Direction |
|---|---|---|
| Application code | High | Unit, component, integration, and E2E |
| External client/adapter | High | Unit with test doubles, contract, and integration |
| Endpoint/timeout/retry config | High within deployment rights | Verify configuration and behavior per environment |
| Internal network | Partial | Verify config, fault injection, and observability |
| External providers | Low or indirect | Sandboxes, contracts, simulation, and bounded live checks |
| Public Internet | No direct control | Verify fault tolerance, timeouts, retries, and fallbacks |
| User/partner behavior | Not fully controlled | Input validation, state handling, and audits |

Not everything beyond direct control is untestable. You can test the application's contracts, reactions, and limits even without controlling the live service.

## 3. Understanding Network and Dependency Failure Modes

Useful tests distinguish root causes because each demands different handling.

### 3.1. DNS and Routing

- DNS fails to resolve hostname.
- DNS returns stale or unexpected IP addresses.
- Route or gateway cannot reach destination.
- Proxy blocks or misforwards traffic.
- Firewall blocks port or IP.

Expected behavior may be returning a dependency error without hanging forever, logging with a correlation ID, and avoiding corrupt business state.

### 3.2. Connectivity and TLS

- Connection refused.
- Connection reset.
- TLS handshake failure.
- Expired certificate, hostname mismatch, or invalid trust chain.
- Incompatible protocol version or cipher.

Tests must verify proper handling of connection errors and certificate validation. Never disable certificate verification in tests just to pass, as that masks security bugs.

### 3.3. Latency and Timeouts

A service may respond slowly yet still succeed. Client timeouts can fire before the server's outcome is known.

Distinguish:

- Connect timeout: unable to establish a connection.
- Read timeout: connected/sent request, yet no response arrives within limit.
- Overall deadline: the entire journey exceeds allowed time.
- Business processing timeout: background task does not reach a terminal state within SLA.

### 3.4. Authentication and Authorization Errors

- Expired or wrong credentials.
- Token with mismatched audience/issuer.
- Invalid webhook signature.
- API key missing permissions.
- Secret rotated while client still holds the old value.

Expected behavior is rejecting properly without leaking secrets or proceeding with business logic as if authenticated.

### 3.5. Rate Limits, Quotas, and Service Caps

Providers may return 429, request waiting per `Retry-After`, cap requests per minute, or cap daily transactions. Tests must verify the client honors limits and avoids retry storms.

### 3.6. Application Errors from Dependencies

Not all 4xx or 5xx responses carry the same meaning. For example:

- 400: invalid request, usually requires fixing input.
- 401/403: invalid auth or permissions.
- 404: missing resource or wrong endpoint.
- 409: state conflict or idempotency key mismatch.
- 429: rate limit exceeded.
- 5xx: server-side error, potentially transient or prolonged.

Consult the provider's specific contract. Never assume every 5xx is safe to retry or every 4xx renders identically.

## 4. Choosing How to Test Dependencies

Not every test needs to call the live provider. Pick the approach matching the question being asked.

### 4.1. Stub

A stub returns predefined responses for a call. For instance, a payment adapter receives APPROVED to test order status update logic.

Suited for testing processing branches against known outputs. Stubs do not prove compatibility with the real service.

### 4.2. Mock

A mock simulates a dependency and typically lets tests verify how the app interacted with it: method called, arguments, call count, or ordering.

For example, verifying Order Service sends the right amount and idempotency key to Payment Client. Mocks verify interactions within the test; they do not prove the real gateway accepted or processed the transaction.

### 4.3. Fake

A fake is a simplified working implementation, such as an in-memory repository or a fake message broker with internal queues. Fakes help test rich multi-step behaviors where mocking every call gets verbose.

Fakes can still differ from real systems in transactions, concurrency, durability, or ordering. Do not extrapolate fake results to traits the fake does not model.

### 4.4. Simulator

A simulator models a system or device behavior under defined rules—for example, simulating IoT telemetry or a shipping carrier updating parcel status.

Simulators help when physical devices are scarce or rare cases are needed. Record the simulator's model and limitations.

### 4.5. Sandbox

A sandbox is a test environment supplied by a vendor or organization, usually with dedicated endpoints, accounts, and test data.

Sandboxes help verify:

- Authentication and request dispatch.
- Schemas and status codes.
- Callback or webhook flows.
- Selected success and failure scenarios.

Sandboxes do not necessarily share production's load, data, latency, quotas, or uptime. A passing sandbox transaction supports conclusions only within the tested sandbox scope.

### 4.6. Contract Test

Contract tests verify consumer and provider adhere to an agreed communication contract: endpoints, schemas, data types, required fields, error codes, and interaction rules.

Contract tests run fast and catch breaking changes before full system integration. They do not prove end-to-end business flows, performance, or provider uptime.

### 4.7. Live Integration Testing

Connecting to the real service in an authorized environment tests aspects mocks or sandboxes cannot replicate. Restrict scope, use test accounts, and manage side effects, quotas, and cleanup.

Never run live transactions, email/SMS real customers, or generate heavy provider load without explicit permission and control plans.

## 5. Choosing Strategies by Testing Objective

| Question to Answer | Suitable Approach | Conclusion Limits |
|---|---|---|
| Does app logic handle APPROVED/DECLINED properly? | Unit/component with stubs | Does not verify real communication |
| Does the client send right requests and parse responses? | Mocks, stubs, and contract tests | Does not prove production provider |
| Are both sides' schemas compatible? | Contract tests | Does not prove full end-to-end flow |
| Does the callback flow work in sandbox? | Sandbox integration | Only within sandbox scope |
| How does the app handle timeouts and disconnects? | Fault injection, proxy simulation, or test doubles | Must specify injected faults and injection point |
| Is the live provider working under current conditions? | Bounded live smoke/integration check | Reflects only the moment and conditions tested |
| Does the cross-system user journey complete? | E2E in an integrated environment | Does not cover every branch or provider |

### 5.1. Combining Multiple Evidence Layers

A typical strategy layers:

1. Many fast unit/component tests with simulated dependencies.
2. Contract tests at communication boundaries.
3. Selective integration tests with brokers, databases, or sandboxes.
4. Selected critical E2E journeys in an integrated environment.
5. Safe post-deploy smoke/monitoring.

Do not force every network error case into E2E. Verify granular handling via lower-level fault injection while keeping targeted E2E checks to prove the system coordinates properly.

## 6. Isolating Dependencies for Stable Tests

### 6.1. Why Isolate?

If every unit test calls the Internet or live providers, outcomes depend on:

- Test runner network connectivity.
- Provider uptime.
- Quotas and rate limits.
- Changing external data.
- Credentials and access policies.
- Timing, latency, and maintenance windows.

Tests may FAIL with no code changes, eroding CI trust and causing teams to ignore alerts.

### 6.2. Placing Dependencies Behind Adapters

One clean design creates an explicit boundary between business logic and external clients:

~~~typescript
interface PaymentGateway {
  authorize(input: PaymentRequest): Promise<PaymentResult>;
  lookup(reference: string): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(private gateway: PaymentGateway) {}

  async checkout(order: Order): Promise<CheckoutResult> {
    const result = await this.gateway.authorize({
      orderId: order.id,
      amount: order.total,
      currency: order.currency,
      idempotencyKey: order.paymentKey
    });

    return mapPaymentResult(order, result);
  }
}
~~~

In unit tests, pass a stub or fake for `PaymentGateway`. In integration tests, use the real adapter pointed at a sandbox. This lets test strategies shift without tying business logic directly to a specific SDK or HTTP client.

### 6.3. Preventing Accidental Calls to Production

- Separate endpoint configuration by environment.
- Enforce sandbox hostname allowlists.
- Block outbound calls by default in unit tests where possible.
- Use dedicated test credentials.
- Validate configuration before running integration tests.
- Keep production secrets out of configs and logs.
- Emit clear warnings/errors if tests attempt out-of-scope endpoints.

### 6.4. Isolating Data and Side Effects

For each test run:

- Use unique customers/orders/references.
- Use test mailboxes or notification sinks.
- Use sandbox transactions.
- Attach correlation IDs and test-run IDs.
- Clean up data per sandbox workflows.
- Avoid sharing one payment intent or webhook endpoint if contention can happen.

## 7. Testing Timeouts and Deadlines

Timeouts are part of the operational contract, not arbitrary numbers in code.

### 7.1. Layered Timeouts

| Timeout Type | Meaning | Example |
|---|---|---|
| Connect timeout | Max time to establish connection | Handshake with provider fails |
| Read timeout | Time awaiting response after sending | Provider processes slowly |
| Request timeout | Limit for one single request | Entire request misses deadline |
| Operation deadline | Total cap across multiple steps | Checkout spanning inventory, payment, and order |
| Async completion deadline | Max wait for job/event terminal state | Callback has not updated order within SLA |

### 7.2. Propagating and Budgeting Deadlines

If a whole journey has a 5-second deadline, each sequential dependency cannot get its own 5-second timeout. Budget time across steps, factoring in retries and internal work.

Illustrative example:

- Inventory check: max 500 ms.
- Payment provider call: max 2 seconds.
- Persist order and emit outbox: max 500 ms.
- Remainder reserved for processing, serialization, and margin.

Actual numbers must come from requirements, SLOs, and measurements. Tests should verify real timeouts do not overrun bounds and the system responds cleanly when deadlines expire.

### 7.3. Testing Timeouts at Multiple Points

- Connection fails before request reaches provider.
- Provider receives request without finishing processing.
- Provider processes successfully yet response is lost.
- Client receives response after deadline expired.
- Callback arrives after client already timed out.

These cases mean different things. Specifically, timing out after the provider processed the request cannot be treated as guaranteed failure.

## 8. Retries, Backoff, and Idempotency

### 8.1. Classifying Errors Before Retrying

| Situation | Typical Handling | What to Verify |
|---|---|---|
| Transient connection error | May retry | Max attempts and deadline |
| HTTP 429 | Honor Retry-After / quota | No aggressive retry bursts |
| HTTP 5xx | May retry if operation is safe | Could provider have already processed it? |
| HTTP 400 | Usually fix request | Do not repeat identical bad payload |
| HTTP 401/403 | Inspect credentials/permissions | No infinite retries |
| Ambiguous timeout | Query state first | Prevent duplicate side effects |
| Permanent business error | Return error or branch workflow | No pointless retries |

### 8.2. Exponential Backoff and Jitter

Exponential backoff lengthens wait intervals between retries. Jitter adds controlled randomness so multiple clients do not retry simultaneously.

Illustrative example:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
delay = apply_jitter(delay)
wait(delay)
retry_if_allowed()
~~~

Do not apply this formula blindly to every dependency. Respect `Retry-After`, quotas, operation semantics, and overall deadlines.

### 8.3. Idempotency

An idempotent operation yields equivalent business outcomes when repeated with the same key and contract. For payments, the same idempotency key must never produce an extra successful charge.

Tests should verify:

- Same key, same payload: no duplicate transaction created.
- Same key, different payload: conflict handled per contract.
- Duplicate callbacks: no repeated state updates or notifications.
- Retry after client restart: system can still retrieve prior outcome.
- Processed request with lost response: retry returns or looks up the prior result.

### 8.4. Retry Budgets

Retries consume time, quota, and resources. Cap attempt counts, total duration, and retry ratio to avoid amplifying load on a struggling service.

## 9. Circuit Breakers, Bulkheads, and Fallbacks

These mechanisms protect the system when a dependency becomes unstable.

### 9.1. Circuit Breaker

A circuit breaker tracks dependency errors and halts calls once thresholds are breached. Three common states:

- **Closed:** allows requests through and monitors outcomes.
- **Open:** blocks new requests during a cooldown window.
- **Half-open:** permits limited probe requests to test whether the dependency recovered.

Tests must verify:

- Open threshold triggers accurately.
- Blocked requests return the expected error/fallback.
- Circuit does not remain stuck Open forever after recovery.
- Half-open limits probe volume appropriately.
- Faults in one dependency do not break unrelated dependencies.

### 9.2. Bulkhead

Bulkheads isolate resource pools per dependency or request class. If the email provider hangs, email workers must not exhaust all threads or database connections and take down checkout and login too.

Tests can simulate a slow dependency and verify:

- Concurrent requests are bounded.
- Queues do not grow unboundedly.
- Resources for other critical features remain healthy.
- Excess work rejects or queues per policy.

### 9.3. Fallback

A fallback provides alternative behavior when a dependency is unavailable. Examples:

- Show cached data labeled with last-updated timestamp.
- Accept and queue requests for deferred processing.
- Display “pending confirmation” instead of claiming success.
- Fail over to an approved secondary channel.

Fallbacks must be honest and never corrupt data. Never display payment success simply because the provider failed to answer.

## 10. Testing Webhooks, Callbacks, and Async Messages

External services can proactively push callbacks or webhooks back to your system. This is a different network boundary from standard request/response.

### 10.1. Scenarios to Test

- Valid callback.
- Callback with invalid signature or timestamp.
- Duplicate callback.
- Delayed callback.
- Out-of-order callback.
- Callback arriving after entity was canceled.
- Callback referencing an unknown entity.
- Consumer processes message then crashes before ACK.
- Message routed to dead-letter queue.

### 10.2. Verifying Webhooks

Check:

- Signatures verified using the exact algorithm and secret.
- Timestamps or nonces validated if required by contract.
- Event IDs used to prevent duplicate processing.
- Payloads validated for schema and state.
- Amounts or owners never trusted blindly merely because a callback arrived.
- HTTP responses acknowledge receipt per contract.
- Event receipt and processing are observable.

Never write secrets, tokens, or payloads containing personal data unredacted into logs.

### 10.3. Ordering and Redelivery

Message brokers may guarantee ordering within a partition or key, yet rarely guarantee global ordering. Consumers must handle stale, duplicated, or post-terminal events per business rules.

For example, `OrderPaid` arriving after `OrderCancelled` must not silently flip the order back to PAID if rules forbid it. Reconcile version, timestamp, transaction reference, and current state.

### 10.4. Testing At-Least-Once Delivery

Some systems deliver messages at least once, meaning consumers may receive the same message repeatedly. Tests must prove duplicate delivery produces no duplicate side effects, such as:

- No double refunds.
- No double inventory deductions.
- No extra confirmation emails outside policy.
- No replaying already-completed transitions.

## 11. Testing Contracts and External Service Versioning

A provider may alter schemas, required fields, enums, auth mechanisms, or error codes.

### 11.1. Breaking Changes to Watch For

- Renaming or dropping fields.
- Changing an optional field to required.
- Changing numeric types to strings.
- Adding new enum values unhandled by the client.
- Changing timestamp/timezone representations.
- Altering pagination or default limits.
- Changing webhook signing schemes.
- Altering pagination or sorting semantics.

### 11.2. What Contract Tests Should Verify

- Request schemas and required fields.
- Response schemas and data types.
- Error schemas and status mappings.
- Versions and backward compatibility.
- Webhook payloads.
- Idempotency or correlation rules if defined in the contract.

Contract tests must track authoritative contract docs/versions. Never derive official contract rules from a single ad-hoc observed response.

### 11.3. Consumer-Driven Contracts

Consumer-driven contracts describe the exact portions of an interface the consumer actually relies upon. Providers can verify these contracts before releasing changes. This catches breaking changes early, though it does not replace integration testing or performance assessment.

## 12. Configuration, Credentials, and Secrets

A test may fail due to a wrong endpoint, expired credential, or unloaded secret. These are configuration and operational concerns requiring separate checks.

### 12.1. Per-Environment Configuration Management

Record:

- Allowed base URLs and hostnames.
- API versions.
- Timeouts, retries, and concurrency limits.
- TLS/certificate trust.
- Proxies and DNS.
- Feature flags.
- Credential references and expirations.
- Webhook URLs.
- Known quotas or rate limits.

Never hard-code production endpoints into tests. Never share one config across local, integration, staging, and production when environment purposes differ.

### 12.2. Secret Management

- Use secret stores or environment-approved credential provisioning.
- Test credentials hold least privilege needed.
- Never commit secrets to repositories.
- Never print tokens/API keys into logs, screenshots, or artifacts.
- Maintain credential rotation and revocation processes.
- Test that expired or invalid credentials are handled safely.

### 12.3. Guarding Against Running Against the Wrong Environment

Before running integration tests, verify endpoint, account, tenant, and sandbox mode. Running against production by mistake can trigger live charges, real notifications, or customer data changes.

Add guards in the test harness: restrict hostnames via allowlists, require an explicit sandbox confirmation flag, and abort execution if configurations mismatch.

## 13. Networking, Security, and Data in Transit

Network dependencies are also security boundaries.

### 13.1. Transport Security Checks

- TLS enabled with certificate verification active.
- Hostname matches certificate.
- Credentials never sent in URL query strings unless permitted.
- Secrets omitted from inappropriate headers/logs.
- Untrusted redirects rejected.
- Timeouts and response size caps enforced.

### 13.2. Validating External Inbound Data

- Never trust provider payloads by default.
- Validate schemas, types, sizes, and value domains.
- Verify signatures and origin if mandated by contract.
- Handle Unicode, encodings, and timestamps safely.
- Never pass provider data raw into SQL, HTML, or logs without proper handling.

### 13.3. Bounding Test Data

Do not send real personal data or real secrets to sandboxes without valid justification and authorization. Use synthetic data, test accounts, and sandbox mailboxes. When a provider requires specially formatted test inputs, use the provider's published test values.

## 14. Observing and Diagnosing Dependency Failures

When a request fails, pinpoint whether the fault occurred in the client, network, provider, or post-response handling.

### 14.1. Correlation IDs and Traces

Propagate correlation IDs or trace IDs end-to-end:

1. UI/API request.
2. Business service.
3. External provider adapter.
4. Network request/response.
5. Inbound webhook or event.
6. Consumer processing.
7. Final system state.

Log timestamps, redacted endpoints, statuses, latencies, attempt numbers, and error categories.

### 14.2. Separating Application Bugs from Dependency Errors

| Symptom | Investigation Direction |
|---|---|
| No request leaves the app | Logic, configuration, circuit breaker, or pre-adapter failure |
| DNS lookup failed | DNS, hostname, resolver, network |
| TLS handshake failed | Certificates, hostname, trust store, protocol |
| Connect timeout | Routing, firewall, proxy, provider availability |
| Read timeout after sending | Slow provider or lost response |
| Provider returns 4xx | Request payload, credentials, contract, or permissions |
| Provider returns 429 | Quotas, rate limits, and retry policy |
| Provider returns 5xx | Provider or gateway error; inspect status and request ID |
| Provider succeeds yet internal state is wrong | Response mapping, transaction, event consumer, or race |

Never slap a “third-party bug” label merely because an external call failed. Gather enough evidence to identify the exact failure point and check whether the application fulfilled its own responsibilities.

### 14.3. Metrics to Monitor

- Request success/failure rate per provider.
- p50, p95, and p99 latencies.
- Timeouts and connection errors.
- Retry counts and retry exhaustion.
- Circuit breaker state.
- Queue depth and message age.
- Failed, duplicate, or late callbacks.
- Fallback rate and recovery outcomes.

Metrics reveal trends, though they do not replace transaction-specific logs and traces.

## 15. Practice Example: Testing External Payment Provider Integration

### 15.1. Objective

Verify the application safely creates and reconciles transactions when a payment gateway returns approved, declined, timeout, or duplicate callbacks.

### 15.2. Scenario Matrix

| ID | Provider Condition | Expected Application Behavior |
|---|---|---|
| PAY-01 | APPROVED | One transaction linked; order moves to PAID |
| PAY-02 | DECLINED | Order stays unpaid; clear guidance shown |
| PAY-03 | PENDING | Remain pending; do not confirm prematurely |
| PAY-04 | Connect timeout | No false successful transaction created |
| PAY-05 | Response lost after provider processed | Look up/retry with same key; no double charge |
| PAY-06 | HTTP 429 | Honor limit; no retry storm |
| PAY-07 | HTTP 5xx | Handle per retry policy and deadline |
| PAY-08 | Invalid webhook signature | Reject; do not alter state |
| PAY-09 | Duplicate valid webhook | No duplicate side effects |
| PAY-10 | Prolonged provider outage | Circuit breaker/fallback; transparent status |

### 15.3. Choosing Tools per Test

- Unit: stub APPROVED/DECLINED/PENDING and error mappings.
- Component: fake gateway testing state transitions and idempotency logic.
- Contract: verify request/response/webhook schemas.
- Integration: sandbox verifying auth and callbacks.
- Fault injection: simulate timeouts, connection resets, or response delays.
- E2E: selected critical journeys from checkout to final order state.

### 15.4. Expected Results and Evidence

For PAY-05:

- Prepare order in PENDING_PAYMENT with a unique idempotency key.
- Have sandbox process successfully while simulating a dropped response.
- App does not generate a new payment intent with a different key.
- Safe lookup or retry resolves the transaction.
- Only one successful charge exists.
- Order moves to PAID upon valid confirmation.
- Logs/traces link request, transaction, and callback.

Never intentionally drop responses on live financial transactions. This scenario requires a sandbox or authorized fault-injection environment.

## 16. Integrating Dependency Testing into CI

### 16.1. Layered Execution

~~~mermaid
flowchart TD
    A["Commit"] --> B["Unit/component with test doubles"]
    B --> C["Contract tests"]
    C --> D["Integration with local/sandbox dependencies"]
    D --> E["Selective E2E smoke"]
    E --> F["Report results and evidence"]
    F --> G["Release decision"]
~~~

Unit tests need no Internet access. Contract tests can trigger on adapter or contract changes. Sandbox integration tests run in pipeline jobs configured with managed credentials and quotas. E2E stays focused on critical journeys with isolated data and controlled side effects.

### 16.2. Avoiding Unnecessary Internet Dependency in CI

- Block or simulate outbound calls in unit tests.
- Cache dependency packages securely.
- Cover most cases with contract tests and test doubles.
- Place real integration tests in conditional jobs with managed credentials.
- Separate CI environment failures from product defects.
- Never auto-retry failing tests endlessly and keep only the passing run.

### 16.3. Handling Blocked Tests

If a sandbox is down or credentials expired:

- Record BLOCKED or INCONCLUSIVE as appropriate.
- Save evidence of the environment condition.
- Never mark PASS.
- Never blame the product without evidence.
- Track the coverage gap and the owner responsible for restoring the environment.

## 17. Anti-Patterns When Testing External Services

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Every unit test calls the Internet | Slow, flaky tests | Isolate dependencies with test doubles |
| Passing mocks treated as proving the real provider | Overstates evidence | Add contract/sandbox tests |
| Disabling TLS verification so tests pass | Masks security defects | Use valid test certificates and proper trust config |
| Retrying every error | Amplifies load and duplicate side effects | Classify errors, deadlines, idempotency, and retry budgets |
| Overly long timeouts or missing deadlines | Hung requests and resource exhaustion | Enforce layered timeouts and total deadlines |
| Treating timeout as failed transaction | Double charges or duplicate orders | Query status and handle indeterminate states |
| Treating sandbox like production | Overestimates reliability | State differences and limits clearly |
| Using production credentials in CI | Live transaction and secret exposure risks | Least-privilege test credentials |
| Skipping callback verification | Vulnerable to spoofed or duplicate events | Verify signatures, timestamps, event IDs, and idempotency |
| Not collecting correlation IDs | Hard to link requests to callbacks | Propagate trace/correlation IDs end-to-end |
| Tests sending real emails | Annoys recipients and leaks data | Test mailbox sinks or sandboxes |
| Ignoring 429 and quotas | Retry storms or account suspension | Honor Retry-After and rate limits |

## 18. Practice Exercises

### Exercise 1 — Choosing a Testing Strategy

**Scenario:** An app sends account verification emails via an external provider. Choose testing approaches for three goals: checking email content generation, checking provider API compatibility, and verifying test emails are accepted by the provider sandbox.

**Suggested answer:**

- Email content and generation logic: unit/component with stubs or fakes, checking recipients, templates, and variables.
- API compatibility: contract tests covering request, response, and error schemas.
- Sandbox acceptance: integration test using the provider's test endpoint and test mailbox.

Never use mocked unit tests to claim the real provider actually delivers email.

### Exercise 2 — Handling an Ambiguous Timeout

**Scenario:** Payment gateway times out after receiving a request. The user clicks pay again.

Identify risks and expected behaviors.

**Suggested answer:**

- Risk: the first transaction may have already succeeded; a new request could double-charge.
- Expected: use an idempotency key or look up transaction reference; display reconciling status; ensure only one charge; do not declare failure until outcome is verified.
- Evidence: request ID, idempotency key, transaction ID, order status, and logs/traces.

### Exercise 3 — Classifying Errors

**Scenario:** Client receives HTTP 429 with `Retry-After: 10` seconds. The system immediately retries 20 times.

Identify the problem and how to test it.

**Suggested answer:**

- Problem: client ignores rate limits and risks a retry storm.
- Test: stub/provider simulator returns 429 with `Retry-After`; verify client waits as instructed, caps retries, respects total deadline, and records retry metrics.
- After retries exhaust, display an appropriate status without creating duplicate side effects.

### Exercise 4 — Distinguishing Provider Errors from Application Errors

**Scenario:** Provider returns APPROVED, yet the order remains PENDING_PAYMENT.

List investigation checkpoints.

**Suggested answer:**

- Request/response mapping and transaction reference.
- Whether the callback was sent, received, and signature-verified.
- Whether the consumer processed the message, retried, or dead-lettered it.
- Whether order ID and payment ID match.
- Whether a race condition or prior cancellation occurred.
- Build, schema version, correlation ID, and traces.

Do not blame the provider based solely on final order status.

## 19. Self-Check Questions

**Q1.** Why shouldn't unit tests call external services over the Internet?  
**Answer:** Results depend on network, providers, quotas, and credentials; tests become slow, unreproducible, and hard to isolate.

**Q2.** What does a mock prove?  
**Answer:** It verifies interactions within the test double's boundary, not that the real provider received or processed the request.

**Q3.** Does a sandbox PASS prove production will PASS?  
**Answer:** No. Sandboxes can differ in data, quotas, latency, load, configuration, and provider behavior.

**Q4.** Why do timeouts after sending a payment request pose a risk?  
**Answer:** The provider may have processed the charge while the response was lost; unsafe retries can double-charge.

**Q5.** What is a circuit breaker's purpose?  
**Answer:** Temporarily halt calls to a failing dependency past a threshold, protecting resources and giving systems room to recover.

**Q6.** What must be verified when receiving a webhook?  
**Answer:** Signature, origin, timestamp if present, schema, event ID, current state, and idempotency.

**Q7.** When a sandbox is unavailable, how should tests be reported?  
**Answer:** BLOCKED or INCONCLUSIVE based on evidence; never mark PASS or conclude the product is broken without proof.

## Key Takeaways

Network dependencies and external services introduce conditions beyond a team's full control: DNS, TLS, latency, timeouts, quotas, provider uptime, callbacks, and contract changes. Testing's job is verifying the application handles these conditions safely, within bounds, observably, and resiliently.

Choose test doubles for fast, stable logic checks; contract tests for interface boundaries; controlled sandboxes or live integration for provider verification. Verify timeouts, retries, idempotency, circuit breakers, fallbacks, and duplicate callbacks. Manage endpoints, credentials, data, and side effects per environment. In reports, state whether tests used mocks, sandboxes, or live providers, which network conditions were exercised, and the bounds of evidence. A PASS proves behavior only within the scope actually tested.

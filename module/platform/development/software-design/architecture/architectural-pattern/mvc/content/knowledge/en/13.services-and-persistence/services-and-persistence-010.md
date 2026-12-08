# Integrating External Services Across Clear Boundaries

An MVC application often needs to communicate with systems outside its scope: email services, payment gateways, identity providers, shipping APIs, file storage services, or partner business systems. The Controller can receive requests from users, but should not directly invoke vendor SDKs or handle integration protocols itself. The application service should orchestrate the use case through an application-defined contract; an adapter at the infrastructure boundary handles communication with the external service.

Clear boundaries keep business logic independent of vendor endpoint names, JSON structures, HTTP libraries, or vendor-specific error models. When switching partners, replacing an SDK, or needing a fake service in tests, changes remain largely confined to adapters and integration configuration.

For example, when a user registers an account, the application can save the account and then ask an email service to send a verification email. The registration use case only needs to know a contract such as `VerificationEmailPort`; a concrete adapter translates that request into an API call to the email provider. The Model still manages account rules, while the Controller simply converts the request into a command and chooses a response.

## Why Is an Integration Boundary Needed?

An external service has its own protocol, data formats, authentication scheme, and error behavior. If those details appear directly inside the Controller or Model, business logic becomes coupled to a specific vendor.

For instance, if `RegistrationController` directly initializes an email vendor's SDK, constructs JSON payloads, reads tokens from config, and catches vendor-specific SDK exceptions, the Controller takes on multiple responsibilities:

- receiving HTTP requests and validating input;
- orchestrating the registration use case;
- understanding the email vendor's protocol;
- handling authentication and network errors;
- converting internal data into the partner's proprietary format.

When the vendor renames a field or changes an error code, the Controller—and potentially the Model—must change too. If the same capability is invoked from an API, a background job, and admin workflows, integration logic risks being duplicated.

A solid integration boundary creates a contract in the application's own language. The application service knows only that contract; the adapter translates between the internal contract and the external API.

## Ports and Adapters Architecture

In the Ports and Adapters (Hexagonal) Architecture, a port is a contract exposed or required by the application core; an adapter is the component connecting that contract to a concrete communication mechanism.

For external service integration, the typical flow is:

1. The Controller or an inbound adapter calls the application service.
2. The application service executes use case steps and invokes an outbound port.
3. The adapter implements the port, translating internal data into requests following the vendor's protocol.
4. The adapter sends the request, handles responses or communication failures, and maps results back into internal types.
5. The application service continues the use case based on the port's result.

```mermaid
flowchart LR
    B[Browser / API client] --> C[Controller\nInbound Adapter]
    C --> U[Application Service\nUse Case]
    U --> M[Model / Domain]
    U --> P[External Service Port]
    P -. implemented by .-> A[External API Adapter]
    A --> H[HTTP Client / SDK]
    H --> X[External Provider]
```

Source code dependency arrows should point toward application-owned contracts: the application service depends on `ExternalServicePort`; the external adapter implements that interface. At runtime, dependency injection provides the concrete adapter to the service.

### Ports Should Describe Application Needs

Port names and data types should reflect business meaning rather than copying the vendor's API verbatim.

```java
public interface VerificationEmailPort {
    DeliveryResult sendVerificationMessage(
            EmailAddress recipient,
            VerificationLink verificationLink);
}
```

This port describes what the application needs: sending a verification message to an email address with a verification link. It does not require the application service to know endpoints, JSON field names, template IDs, or vendor SDK structures.

Do not design an overly generic port like `ExternalApiClient.call(String url, Map<String, Object> body)`. Such a contract leaks protocol details into the application layer and fails to express the use case's intent. Creating ports by capability or integration purpose makes testing and replacement easier.

## Adapters Translate Internal Contracts to External APIs

The adapter is responsible for boundary details:

- converting internal types to partner request DTOs or payloads;
- setting URLs, HTTP methods, headers, and content types;
- attaching authentication credentials per security configuration;
- applying timeouts and resource limits;
- decoding responses and mapping back to internal result types;
- classifying network errors, protocol errors, and partner-returned business errors;
- writing necessary technical logs without exposing secrets or personal data.

For example, an adapter can use Spring's `RestClient` to call an email API:

```java
@Component
public class HttpVerificationEmailAdapter implements VerificationEmailPort {
    private final RestClient restClient;
    private final ProviderEmailMapper mapper;

    public HttpVerificationEmailAdapter(
            RestClient emailRestClient,
            ProviderEmailMapper mapper) {
        this.restClient = emailRestClient;
        this.mapper = mapper;
    }

    @Override
    public DeliveryResult sendVerificationMessage(
            EmailAddress recipient,
            VerificationLink verificationLink) {

        ProviderEmailRequest request = mapper.toProviderRequest(
                recipient, verificationLink);

        ProviderEmailResponse response = restClient.post()
                .uri("/v1/messages")
                .body(request)
                .retrieve()
                .body(ProviderEmailResponse.class);

        return mapper.toDeliveryResult(response);
    }
}
```

This is a structural example assuming `RestClient` is preconfigured with base URL, authentication, timeouts, and error handling; `ProviderEmailRequest`, `ProviderEmailResponse`, the mapper, and domain types must be defined. In a real application, the adapter must also handle empty responses, malformed responses, timeouts, and non-success HTTP status codes. Never let HTTP library or SDK exceptions propagate raw into the Model.

### Mapping Data at the Boundary

An external API may use different concepts than your application. For instance, an email provider might return statuses `queued`, `accepted`, or `rejected`, whereas the application only needs `ACCEPTED`, `TEMPORARILY_UNAVAILABLE`, or `PERMANENT_FAILURE`.

The adapter or mapper converts those statuses into internal types. If the vendor renames a field or adds a new status, only the mapping code needs attention. Never let the application service check strings like `"queued"` or import enums from a partner SDK.

```java
public enum DeliveryStatus {
    ACCEPTED,
    TEMPORARILY_UNAVAILABLE,
    PERMANENT_FAILURE
}

public record DeliveryResult(
        DeliveryStatus status,
        String providerMessageId) {
}
```

Include `providerMessageId` in the internal result only if the application genuinely needs the reference for lookup or reconciliation. Never pass the vendor's full response into the Model just to avoid writing a mapper.

## Application Service Orchestrating Integration

The application service invokes the port as one step in a use case. It decides when integration is needed, what data is sent, and how the integration outcome affects the workflow.

```java
@Service
public class RegisterAccountService {
    private final AccountRepository accountRepository;
    private final VerificationEmailPort verificationEmailPort;
    private final VerificationLinkFactory linkFactory;

    public RegisterAccountService(
            AccountRepository accountRepository,
            VerificationEmailPort verificationEmailPort,
            VerificationLinkFactory linkFactory) {
        this.accountRepository = accountRepository;
        this.verificationEmailPort = verificationEmailPort;
        this.linkFactory = linkFactory;
    }

    public RegistrationResult register(RegisterAccountCommand command) {
        Account account = Account.register(
                command.accountId(), command.email(), command.passwordHash());
        accountRepository.save(account);

        VerificationLink link = linkFactory.createFor(account);
        DeliveryResult delivery = verificationEmailPort
                .sendVerificationMessage(account.email(), link);

        return new RegistrationResult(account.id(), delivery.status());
    }
}
```

This example illustrates orchestration, though the ordering of saving the account and sending the email must be decided based on consistency requirements. If the email provider is slow or unavailable, should registration fail or should the account still be created in a pending-verification state? If the database commits and sending the email fails, does the system need to retry? Those questions determine your transaction and asynchronous processing strategy.

The Controller only calls the use case and maps the result. It does not need to know which provider sends the email or what headers the API call uses.

## Synchronous and Asynchronous Communication

There are two common ways to integrate external services:

| Communication Style | Characteristics | Suitable When |
|---|---|---|
| Synchronous | Use case calls the service and waits for a response before continuing | The user needs an immediate outcome and latency is controllable |
| Asynchronous | Use case records a request/event; a worker or consumer processes it later | Effects can complete after response, retries are needed, or requests must not stay open |

Making an HTTP call does not automatically mean asynchronous. A synchronous HTTP call still blocks the thread until a response arrives or times out. Conversely, enqueuing work and returning `202 Accepted` is an asynchronous approach when the system durably accepts and tracks that work.

### When to Call Synchronously?

Synchronous calls fit when the external service's outcome is a prerequisite to completing the use case immediately. For example, an application needs payment authorization before confirming an order is paid. However, bound waiting times and explicitly define how to respond when the provider is unavailable.

Do not call a slow service synchronously just to send a non-critical notification while holding the user's request and database transaction open. That increases latency and holds resources longer than necessary.

### When to Process Asynchronously?

Sending confirmation emails, generating reports, syncing data, or broadcasting notifications can often happen after the main use case is recorded. The application can store an event or job in an outbox/queue, return a response to the client, and have a worker dispatch to the provider.

A `202 Accepted` response should be returned only when the server has accepted the work for deferred processing and provides status tracking if required by contract. Never return `202` after merely spawning an in-memory thread with no recovery mechanism if the process crashes.

## Transactions, Outbox, and Consistency

A database transaction usually cannot span an external API call. The database can roll back internal changes, yet cannot automatically unsend an email or reverse a transaction already confirmed by another system.

### Why Not Hold a Transaction Open While Calling a Provider?

If an application service opens a transaction, updates data, and calls an external API before committing, network wait time prolongs the transaction. This holds connections and locks longer, increasing contention and lowering concurrency. If the provider succeeds but the database commit fails, the two systems become inconsistent.

For integrations that can run asynchronously, the Transactional Outbox is an option:

1. Within one database transaction, save business changes and an outbox record describing the event to dispatch.
2. Commit the transaction. If it rolls back, neither business changes nor the outbox record are persisted.
3. A worker reads unprocessed outbox records and dispatches them to the provider or message broker.
4. On success, the worker marks the record processed; on transient failures, it schedules retries per policy.
5. Consumers or adapters must handle the possibility of duplicate event delivery.

```mermaid
sequenceDiagram
    participant Controller
    participant Service as Application Service
    participant DB as Database
    participant Outbox as Outbox Worker
    participant Provider as External Provider

    Controller->>Service: register(command)
    Service->>DB: BEGIN transaction
    Service->>DB: INSERT account
    Service->>DB: INSERT outbox event
    Service->>DB: COMMIT
    Service-->>Controller: Registration accepted
    Outbox->>DB: Read unprocessed outbox
    DB-->>Outbox: Event
    Outbox->>Provider: Send email / message
    Provider-->>Outbox: Result
    Outbox->>DB: Mark as processed
```

Outbox does not make provider delivery strictly exactly-once. The worker may send successfully and crash before marking the record, causing a redelivery. Therefore, design idempotency or deduplication on the consumer/provider side where possible. Outbox ensures the link between internal changes and event emission intent is not lost; it does not solve all distributed consistency problems by itself.

### Sagas and Multi-Step Operations

If a use case spans multiple independent services, a single database transaction cannot commit all systems together. A Saga breaks the workflow into stateful steps and can define compensating actions when later steps fail.

For instance, booking a service may reserve capacity, charge payment, and confirm. If charging fails after reserving capacity, the system can release the held reservation. A compensating action is not a physical database rollback; it is a new business action bringing the system back to an acceptable state.

Do not implement a Saga for a simple email call. Use it only when multi-step, long-lived workflows genuinely require recovery coordination.

## Timeouts, Retries, and Circuit Breakers

External services can be slow, drop connections, return transient errors, or go down. Adapters must apply appropriate resilience policies instead of waiting indefinitely or retrying endlessly.

### Timeouts

Configure connection timeouts and read/response timeouts. Timeouts must align with the use case's time budget and the total response latency acceptable to users. With sequential calls, total timeout duration must not exceed the request or worker limit.

Do not use huge timeouts to mask a slow provider. Monitor latency and enforce bounds to free threads, connections, and related resources.

### Retries

Retries can help with transient failures such as timeouts, network glitches, or certain `5xx` responses. Yet retrying a write operation can create duplicate side effects if the provider processed the request and only the response was lost.

Before retrying, evaluate:

- whether the operation is idempotent;
- whether the provider supports idempotency keys or request IDs;
- whether the error is likely transient or a permanent/business failure;
- whether max retry attempts and wait times are bounded;
- whether exponential backoff and jitter are applied to avoid thundering herds;
- whether the use case's overall deadline still has sufficient budget.

Never retry infinitely and never retry all `4xx` errors. Authentication errors, invalid payloads, or denied permissions require fixing config/requests rather than resending verbatim.

### Idempotency

An idempotent operation can be executed multiple times while producing the same observable outcome as executing it once. For payment APIs or state-changing requests, pass a unique idempotency key per business intent. The provider or adapter stores the result by key so repeated requests do not create new side effects.

Idempotency keys should be tied to a single logical operation, stored, and checked safely. Never generate a fresh random key on each retry, as the provider will treat every retry as a brand-new request.

### Circuit Breakers and Bulkheads

A circuit breaker temporarily halts calls to a failing provider once error rates cross a threshold, giving the system time to recover and preventing resource exhaustion from calls bound to fail. After an interval, it may allow a few probe requests before closing the circuit again.

A bulkhead isolates resources allocated to an integration, such as concurrency limits or dedicated thread pools. When a provider slows down, it prevents exhausting threads or connections needed by unrelated features.

Configure these mechanisms according to provider characteristics and business needs. An open circuit breaker does not mean data was processed; the application service must decide whether to return an error, queue for later, or fall back.

## Classifying Errors from External Services

Adapters should translate vendor technical errors into application-meaningful results or exceptions. Never let the application service depend directly on `HttpClientErrorException`, SDK exceptions, or vendor-specific error codes.

| Error Category | Example | Typical Handling to Consider |
|---|---|---|
| Integration config/auth error | Expired API key, wrong audience | Alert operations, log error; do not retry continuously |
| Request rejected by provider | Schema mismatch, missing field | Fix mapping or contract; usually do not retry verbatim |
| Rate limiting | HTTP 429 | Respect `Retry-After` if present, back off, and bound retries |
| Transient failure | HTTP 503, network error | Bounded retries if safe/idempotent |
| Ambiguous timeout | Provider may have processed, response lost | Query status by request ID/idempotency key before resending |
| Business rejection from provider | Recipient account locked or transaction declined | Translate into business outcome, not treated as network error |
| Malformed response | JSON missing required fields or unparseable | Record integration failure; never assume success |

The Controller maps the use case outcome into a client response. For example, if the email provider is temporarily unavailable while the account was created and the email queued for retry, the registration response may still succeed per contract. If the provider is a mandatory prerequisite to complete payment, the use case may return a processing state or appropriate failure.

## Security in Integrations

External integrations open another trust boundary. Protect both outbound credentials and inbound data:

- **Secret management:** API keys, client secrets, and private keys must reside in a secret manager or protected environment config; never hardcode in source code, logs, or committed config files.
- **Credential rotation:** support updating and revoking credentials; avoid code edits when tokens change.
- **TLS:** verify certificates and hostnames; never disable TLS verification to work around connection errors.
- **Least privilege:** use credentials with minimal required scopes and separate credentials across dev, staging, and production.
- **Response validation:** treat provider responses as untrusted external data; validate types, sizes, status codes, and required fields before use.
- **Data minimization:** send only data needed for the integration purpose; never send entire entities or unrelated personal data.
- **SSRF protection:** if provider URLs or webhook targets are configurable from user input, restrict hosts/protocols, block internal addresses, and control redirects per policy.
- **Webhooks:** verify signatures or authentication mechanisms, check timestamps/anti-replay, and process duplicate events idempotently.
- **Safe logging:** never log tokens, passwords, sensitive payloads, or full personal data bodies. Use correlation IDs and normalized error codes for investigation.

Do not trust a webhook simply because a request arrives at the expected URL. Authenticate webhooks like any external input, then validate structure and event state before mutating the Model.

## Observability and Operations for Integrations

An adapter working in development can still fail when providers slow down or rate-limit in production. Observe integration behavior with appropriate metrics and logs:

- outbound request volume, success rates, and error rates by category;
- median latency and tail percentiles such as p95/p99;
- retry counts, timeouts, circuit breaker trips, and queue backlogs;
- age of oldest unprocessed outbox event;
- invalid or duplicate webhook counts;
- correlation IDs linking internal requests with provider requests.

Never use emails, account numbers, or tokens as metric labels because they expose sensitive data and create high cardinality. Logs must carry enough context for investigation while scrubbing secrets and PII.

## Testing Integrations Across Boundaries

Ports and adapters enable testing at multiple levels:

### Application Service Unit Tests

Use fake or mock ports to verify the use case calls the integration at the right moment, passes proper data, and handles success/failure outcomes. These unit tests require no network access or real SDKs.

For example, when registering an account, assert the service calls `VerificationEmailPort` with the expected address and link. When policy rejects registration, assert the port is not called.

### Adapter Contract Tests

Verify the adapter constructs requests matching the provider contract: HTTP method, path, headers, payload, status codes, and response parsing. Use a mock HTTP server or protocol simulator to test without hitting production services.

If the provider offers a sandbox or contract spec, supplement with scheduled or pipeline compatibility tests. Unit tests should never hit production APIs regularly.

### Integration Tests with Fake Providers

Simulate scenarios such as:

- success responses;
- `4xx` and `5xx` error responses;
- timeouts and closed connections;
- empty responses or malformed JSON;
- HTTP `429` and `Retry-After`;
- provider returning the same outcome for repeated idempotency keys.

Verify the adapter maps each scenario into the right internal result without leaking library exceptions into the application layer.

### Testing Webhooks and Asynchronous Processing

Test valid/invalid signatures, stale timestamps, duplicate event IDs, out-of-order events, and retries when workers fail. For Outbox, verify records are written inside the business transaction and workers resume processing after process restarts.

## Common Design Mistakes

- **Controller calls SDK directly:** HTTP handlers become tied to the vendor. Move communication into an adapter behind a port.
- **Model imports vendor types:** domain rules depend on external schemas. Map to internal types at the adapter.
- **Port mirrors vendor API verbatim:** the application service knows too many integration details. Design ports around use case needs.
- **Missing timeouts:** requests can hang and exhaust resources. Set connection and response timeouts within time budgets.
- **Retrying every error:** can duplicate payments, emails, or created resources. Retry only eligible errors and use idempotency for side-effecting operations.
- **Calling providers inside long transactions:** holds locks and connections during network waits. Move external side effects outside transactions where business rules permit.
- **Assuming Outbox guarantees exactly-once:** workers can redeliver. Design idempotent consumers/providers.
- **Swallowing integration errors:** the application reports success when critical effects never happened. Represent pending, failed, or retryable states explicitly.
- **Logging payloads/secrets:** exposes credentials and personal data. Scrub logs and use correlation IDs.
- **Testing only with mocks:** misses real HTTP mapping bugs. Add contract tests and integration tests against simulated providers.

## Workflow for Designing a New Integration

When adding an external service, follow these steps:

1. **Identify business purpose:** what capability does the app need from the provider and which use cases use it?
2. **Design the port:** name in application language, defining meaningful inputs, outputs, and errors.
3. **Decide sync vs. async:** does the user need the result immediately; is an Outbox or queue needed?
4. **Design the adapter:** select HTTP client/SDK, mappers, URL config, and credentials.
5. **Set reliability policies:** timeouts, retries, backoff, idempotency, circuit breakers, and concurrency limits.
6. **Define data consistency:** is the provider call outside transactions; on failure, retry, compensate, or mark pending?
7. **Protect the boundary:** TLS, secret management, webhook verification, data minimization, and safe logging.
8. **Test the contract:** use case unit tests, adapter contract tests, network failure integration tests, and webhook tests.
9. **Prepare operations:** metrics, alerts, correlation IDs, dashboards, and runbooks for provider outages.

## Self-Assessment Questions

When reviewing an external service integration, ask:

1. Does the application service depend on an application-defined port?
2. Does the adapter isolate the provider's URLs, SDK, schemas, and error codes?
3. Is data clearly mapped into internal types?
4. Was synchronous vs. asynchronous chosen based on use case needs?
5. Do timeouts, retries, and idempotency match the operation's side effects?
6. Are internal transactions held open during network waits?
7. How are secrets, webhooks, and personal data protected?
8. Can provider failures be tested without calling production systems?
9. Are metrics and correlation IDs in place for operations and incident investigation?

In MVC, the Controller receives requests and invokes use cases; the application service orchestrates business logic across ports; adapters handle communication with external systems and translate data at the boundary. With explicit internal contracts, the application can swap providers, handle network failures, and test integrations without letting external details leak into the Model or View.

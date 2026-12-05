# Masking sensitive event information and payloads

## 1. Why do event payloads need protection?

In a Spring Boot application using **Spring Modulith**, application modules can communicate via application events. For example, the ordering module publishes an `OrderPlaced` event, the payment module proceeds to process payment, and the notification module sends a notification. Events help modules reduce direct dependencies, but an event's payload can travel through more components than an ordinary method call.

An event may be read by multiple listeners, processed asynchronously, recorded in the publication registry, externalized to a broker, or written into logs and traces if a developer logs the entire object for debugging. If the payload contains a name, email, address, account details, access token, or payment data, every copy can widen the access scope and extend retention time.

The risk is not limited to whether a listener has permission to read the event. Data can be copied into:

- Application logs, log agents, and search systems.
- Span attributes, span events, baggage, and tracing backends.
- Exception messages, dead-letter records, and retry metadata.
- Databases storing publication state or event payloads.
- Message brokers, queues, backups, and analytics exports.
- Dashboards, alert notifications, tickets, and support screenshots.

**Masking sensitive data must start when designing the payload and instrumentation.** Redaction at the collector or log backend is only an additional defense layer; if raw data has already been written at the source, that copy may have already left your control boundary.

This lesson belongs to the **Security** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module guides you in using Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application, including the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning objectives

After this lesson, you will be able to:

1. Identify sensitive data in event payloads and telemetry.
2. Design event DTOs containing only the minimal data needed by listeners.
3. Avoid logging payloads, tokens, and exceptions containing personal data into logs/traces.
4. Apply allowlisting, masking, tokenization, or encryption in the right places.
5. Control data flowing through MDC, trace attributes, baggage, and metric tags.
6. Assess risks when events are persisted or externalized.
7. Establish access controls, retention, and data handling procedures.
8. Write tests to detect data leaks through logs, spans, metrics, databases, and brokers.

## 2. Classify data before creating an event

Before defining an event, determine what categories of data the payload contains and which listeners actually need them.

| Data category | Examples | Default handling |
| --- | --- | --- |
| Authentication secrets | Passwords, access tokens, refresh tokens, API keys, private keys, session cookies. | Do not include in events or telemetry. Pass credentials via a secret manager or dedicated authentication mechanism. |
| Personal data | Full name, email, phone number, address, date of birth, identification numbers. | Use only when there is a clear business purpose; prefer references/tokens and restrict recipients. |
| Payment data | PAN, CVV, bank account, payment credentials. | Do not emit sensitive card data; use tokens from the payment provider and comply with payment policies. |
| Sensitive business data | Order value, credit limits, contracts, internal information. | Classify by sensitivity, restrict listeners, and limit retention time. |
| Technical data | Trace ID, span ID, module identifier, event type. | Generally suitable for correlation if it contains no user identifier; still requires access and retention controls. |

Not every identifier is harmless. Customer ID, order ID, or IP address can be linked to an individual when combined with other data. Hashing an email or phone number does not automatically make data anonymous either, especially when the value domain is guessable.

### 2.1. Apply the principle of data minimization

For each field, ask:

- Which listener needs this field?
- Does the listener need the full value, or only existence, type, or status?
- Can an opaque reference be used instead of the original data?
- Does the field need to exist after the listener finishes?
- Will the field be logged, serialized, retried, or sent to a broker?
- Who has permission to read the stored copy and for how long?

For example, a notification listener may only need `orderReference` and `notificationType`. It usually does not need a password, access token, card number, or full billing address. If an email is required to send a notification, fetch it through an access-controlled service at processing time, or use a delivery destination managed separately under policy.

### 2.2. An event payload is a copy of data

Once data is placed into an event, it can outlive the request that created it. Async listeners may process it seconds or hours later; retries can keep an incomplete publication alive; brokers can retain messages per retention policy. Therefore, do not treat an event as a transient object simply because it is published within the same JVM.

If an event must carry a snapshot to preserve semantics at publish time, include only the necessary facts. When a snapshot contains sensitive fields, clearly define where it is stored, encryption, read permissions, and deletion timing. Do not replace a snapshot with a current lookup if doing so breaks the business meaning of the event.

## 3. Designing safe events

### 3.1. Prefer minimal event DTOs

Example event carrying only a reference and required business data:

~~~java
public record OrderPlaced(
    UUID eventId,
    String orderReference,
    Instant occurredAt,
    String salesChannel
) {}
~~~

`orderReference` should be an opaque code that does not reveal personal data and cannot be inferred directly from an email/phone number. `salesChannel` must belong to a bounded set of values. If a listener needs additional details, it uses `orderReference` to call an access-controlled application service.

Example publisher:

~~~java
public class OrderApplicationService {

    private final ApplicationEventPublisher events;

    public OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(Order order) {
        // Persist order and complete required business steps.
        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.publicReference(),
            Instant.now(),
            order.salesChannel().name()
        ));
    }
}
~~~

This example only illustrates structure; timestamps should be supplied via a `Clock` for easier testing. Do not put a full JPA entity into an event because the entity may contain relationships, lazy fields, credentials, or data not intended for consumers.

### 3.2. Do not publish entities or request objects as-is

Avoid payload patterns like:

~~~java
// Avoid: entity may contain sensitive fields and relationships.
events.publishEvent(orderEntity);

// Avoid: request may carry tokens, addresses, and payment details.
events.publishEvent(new OrderCreatedEvent(httpRequest));
~~~

Creating explicit event DTOs helps reviewers see exactly what data leaves the module. If serialization is needed, the DTO schema becomes part of the contract that must be reviewed.

### 3.3. Avoid putting secrets into events and relying on @JsonIgnore

`@JsonIgnore` can affect Jackson serialization in certain configurations, but it does not protect every path. Java record `toString()`, loggers, other serializers, reflection, debuggers, or custom mappers can still expose the field. An annotation is no substitute for removing the data from the payload.

If a secret is not needed by consumers, do not put it in the event. If business logic strictly requires passing a credential, treat it as a separate secret flow with encryption, access control, expiry, and auditing; do not treat the event bus as a secret manager.

## 4. Protecting listeners and module boundaries

Spring Modulith helps organize application modules and event listeners along clear boundaries. However, a module boundary is not automatically a security boundary. Every listener receiving an event must be treated as a consumer permitted to read its payload.

### 4.1. Review the data needs of each listener

Example:

| Listener | Minimal data | Should not receive |
| --- | --- | --- |
| Inventory listener | Order reference, item references, quantities to reserve. | Customer password, payment token, full profile. |
| Notification listener | Order reference, notification type, or destination reference. | Payment credentials, entire order entity. |
| Reporting listener | Event type, timestamp, approved dimensions. | Raw email, address, or unnecessary payload. |
| Payment listener | Order reference, amount/currency if needed, payment intent reference. | Password, session cookie, CVV. |

### 4.2. Example listener using an application service

~~~java
@Component
class OrderNotificationListener {

    private final OrderQueryService orders;
    private final NotificationSender sender;

    OrderNotificationListener(
            OrderQueryService orders,
            NotificationSender sender) {
        this.orders = orders;
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var notification = orders.createNotificationFor(
            event.orderReference()
        );
        sender.send(notification);
    }
}
~~~

In this example, the listener does not need to receive an email or address directly from the event. `OrderQueryService` is responsible for checking permissions and returning a minimal projection. If the listener runs asynchronously, determine whether permissions are evaluated at publish time or consume time; this is a business and security decision that must be documented.

### 4.3. Do not treat all modules in the same application as equally trusted

A module can have bugs or be compromised. Restrict data according to the principle of least privilege:

- Expose only the events needed by consumers.
- Do not use a shared event containing the entire customer/order profile for every module.
- Split events by purpose and data permissions.
- Keep module application services/APIs as access-control enforcement points.
- Review new listeners as a data access change.

The module graph helps identify dependencies, but it does not replace an access-control review. When a new module subscribes to an event, verify whether the data in the event exceeds that module's needs.

## 5. Do not write event payloads to logs

Logs are often the fastest leak vector because developers may add a debug line while troubleshooting an incident.

### 5.1. Avoid logging entire events or entities

Avoid:

~~~java
log.info("Received event: {}", event);
log.debug("Order payload: {}", objectMapper.writeValueAsString(event));
log.error("Failed to process event " + event, exception);
~~~

Auto-generated Java record `toString()` methods can print all components. JSON serialization can also write sensitive fields into logs. Exception messages sometimes contain URLs, query parameters, request bodies, or details returned by upstream services.

Instead, log an allowlist of metadata:

~~~java
log.info(
    "Order event received: eventType={}, orderReference={}, module={}",
    "OrderPlaced",
    event.orderReference(),
    "notification"
);
~~~

Only log `orderReference` if it is an opaque reference approved for log search. If the reference can still be linked to an individual, restrict access and retention or use a separate correlation key.

### 5.2. Allowlist-based structured logging

With structured logging, construct a dedicated log object containing only permitted fields:

~~~java
Map<String, Object> fields = Map.of(
    "event.name", "OrderPlaced",
    "module.name", "notification",
    "order.reference", event.orderReference()
);

log.atInfo()
    .addKeyValue("event.name", fields.get("event.name"))
    .addKeyValue("module.name", fields.get("module.name"))
    .addKeyValue("order.reference", fields.get("order.reference"))
    .log("Application event received");
~~~

This example uses SLF4J's fluent structured logging API. If your logger or encoder does not support it, use a log-safe DTO and matching encoder. Do not serialize the original event and try to strip a few fields afterward.

### 5.3. Masking is an additional defense layer

If the system must handle log records that could contain sensitive data, masking can be added at the logging encoder, appender, or collector. For example:

- Mask emails into a shortened form solely to aid recognition.
- Retain only the last four digits of an identifier if policy permits.
- Strip `Authorization` headers, cookies, and sensitive query parameters.
- Replace payloads with size, content type, or an irreversible checksum per threat model.

Regex-based masking on log strings easily misses nested JSON, varying encodings, new field names, or escaped data. Prefer allowlist-based structured logging at the source; test masking across diverse payload shapes and error cases.

### 5.4. Exception messages are also untrusted input

Do not log raw exception messages if they might contain request or upstream data. You can record the exception class, standardized error code, module, and trace ID; keep stack traces under access policy. When sensitive details are needed for support, use an incident store with restricted permissions and short retention rather than broadcasting them into general logs.

## 6. Protecting traces, span attributes, and baggage

Traces are often widely shared across developers, SREs, and multiple services. A span attribute can be indexed and queried long-term, so do not put business payloads into spans merely for debugging convenience.

### 6.1. Only add useful, approved attributes

Examples of suitable attributes:

- `module.identifier=payment`
- `module.invocation-type=BEAN`
- `event.type=OrderPlaced`
- `payment.outcome=DECLINED`
- `service.name=shop-service`

These values must follow a bounded taxonomy and not disclose sensitive reasons. Do not attach:

- Full event JSON or request/response bodies.
- Access tokens, cookies, API keys, passwords.
- Emails, phone numbers, addresses, or payment credentials.
- SQL queries containing customer data.
- Raw exception messages that may contain payloads.

### 6.2. Example of creating a safe span

~~~java
Span span = tracer.nextSpan().name("order.notification").start();
try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    span.tag("module.identifier", "notification");
    span.tag("event.type", "OrderPlaced");
    span.tag("notification.outcome", "accepted");

    notificationService.sendFor(event.orderReference());
} catch (RuntimeException exception) {
    span.error(exception);
    throw exception;
} finally {
    span.end();
}
~~~

This example uses the Micrometer Tracing API. Check the bridge and conventions of your version; `span.error(exception)` may record exception messages/stacks depending on the implementation. If an exception contains sensitive data, sanitize it at the source or configure exception recording appropriately rather than relying only on custom tags.

### 6.3. Baggage can propagate across multiple services

Baggage is designed to propagate context across service boundaries. Consequently, a sensitive field placed in baggage can spread to downstream services and other instrumentation.

Allow only baggage keys with a clear purpose, non-sensitive values, and small size. Do not propagate emails, tokens, customer profiles, or payment data via baggage. If correlation is needed, use the trace ID or an opaque correlation key with an appropriate access policy.

### 6.4. Control span events and exception recording

Span events can also carry attributes and payloads. Do not call `recordException` mechanically if exception messages can contain sensitive data. Evaluate:

- Is storing the exception message necessary?
- Can a standardized error code be recorded instead?
- Could the stack trace reveal SQL, paths, or inputs?
- Who has permission to read traces and what is the retention period?

Sampling is not a security control. A trace dropped by sampling in one run can still be recorded on the next; sensitive data must be removed before creating/exporting spans.

## 7. Do not put sensitive data into metric tags

Metrics are typically retained long-term, aggregated, and queried by many dashboards. High-cardinality metric labels both increase cost and leak data.

### 7.1. Safe tags with small value domains

Example:

~~~java
Counter.builder("shop.module.event.processed")
    .description("Number of processed application events")
    .tag("module", "notification")
    .tag("event_type", "OrderPlaced")
    .tag("outcome", "success")
    .register(meterRegistry)
    .increment();
~~~

The tags `module`, `event_type`, and `outcome` should come from controlled lists. Do not use direct user-supplied values if they can create unbounded series.

### 7.2. Do not use the following values as metric labels

- `email`, `phone`, `customer_id`, `order_id`.
- `trace_id`, `span_id`, session ID.
- Access tokens, API keys, cookies, or authorization headers.
- Raw URLs, query strings, or exception messages.
- Event contents, arbitrary filenames, or free-form input values.

A hashed value can still create very high cardinality and can be brute-forced if the input domain is small. Hashing does not turn a customer ID into a safe label.

### 7.3. Limit dimensions for event metrics

Spring Modulith event metrics typically use module and event type as observation dimensions. If customizing tags for per-event counters, only add dimensions with small value sets such as channel or standardized outcome. Do not add `customerId`, `orderReference`, or payload fields.

Metrics only need to answer aggregate questions: which events are rising, which module publishes most, which outcomes are failing. To investigate a specific event, use traces/logs with appropriate access controls.

### 7.4. Check cardinality before release

Estimate the maximum number of tag combinations. For example, 8 modules × 6 event types × 4 outcomes = 192 series for one metric. Adding 100,000 customer IDs can push theoretical combinations into the tens of millions. This is why unique IDs must not be placed in metric labels, even if they are not direct PII.

## 8. Event publication persistence and externalization

Spring Modulith event flows can pass through multiple storage and transport mechanisms. Treat each place as a data store or data processor responsible for protecting the payload.

### 8.1. Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners and processing status according to configuration. When using a persistent implementation, verify exactly what publication data is stored, which serializer is used, how long records are retained, and who has database access.

Do not assume every Spring Modulith setup persists the raw event payload the same way. Behavior depends on the version, registry implementation, and serializer. Inspect your project's actual schema/database and verify whether serialized events contain sensitive fields.

If payloads are stored:

- Restrict read access to the database and publication tables.
- Encrypt storage/backups per policy.
- Do not write payloads to SQL logs or debug logs.
- Define retention and cleanup procedures for completed publications.
- Define handling for failed records, retries, and dead letters.

### 8.2. Event externalization and message brokers

If events are externalized to Kafka, RabbitMQ, or another broker, payloads become data crossing process boundaries. You should:

- Externalize only events approved for sharing.
- Use schemas/DTOs with field allowlists.
- Enable TLS and authenticate producers/consumers.
- Apply ACLs per topic/queue and consumer group.
- Encrypt sensitive fields at the payload level if the threat model requires it.
- Control retention, replay, dead-letter queues, and backups.
- Do not log raw messages in broker client logs.

Transport encryption does not prevent an authorized consumer from reading the payload; ACLs do not prevent a legitimate consumer from logging the payload. Combine minimization, authorization, and downstream controls.

### 8.3. Retries and dead letters can extend retention time

A failed event may be retried repeatedly or moved into a dead-letter queue. Include these copies in your data inventory. When updating/deleting data for retention or privacy requirements, define how retried messages, dead letters, backups, and replay archives are handled.

### 8.4. Event metrics do not need payloads

Event publication metrics can track modules and event types without storing business payloads. Do not add raw event content to metric tags or custom metric descriptions. If listener outcomes must be measured, emit counters with standardized, low-cardinality outcomes.

## 9. Masking, pseudonymization, and encryption

These three techniques address different goals. Do not use them as a substitute for data minimization.

| Technique | Goal | Example | Limitations |
| --- | --- | --- | --- |
| Masking | Partially obscure a value when displayed. | Display an email in shortened form or only the last four digits. | The original value may still exist at the source; the remaining part may still be identifying. |
| Pseudonymization/tokenization | Replace direct identifiers with another reference. | Random customer reference or vault-managed token. | Can be re-linked if the mapping exists; must still be protected as identifiable data. |
| Hash/HMAC | Produce derived values for matching/correlation. | HMAC an identifier with a separately managed secret key. | Plain hashes can be guessed if inputs are predictable; HMAC remains pseudonymous data and the key must be protected. |
| Encryption | Protect confidentiality at rest/in transit. | Encrypt payload fields before persisting. | Consumers holding the key can still read it; key management and authorization remain necessary. |

### 9.1. Masking at the source

If a field is not needed by consumers, remove it from the event. If only partial display is needed, create a masked projection before logging or sending it to a support UI. Do not rely on masking in Grafana or a log UI because the raw data may still be queryable via API or export.

For example, an email-masking function should only be used when policy permits partial display:

~~~java
String masked = emailMasker.mask(customerEmail);
log.info("Notification destination selected: {}", masked);
~~~

Do not write a simple regex masker yourself and treat it as a complete privacy control. Use a reviewed library/policy and test Unicode, email formats, malformed inputs, and null cases.

### 9.2. Pseudonymization for correlation

If multiple records for the same customer must be linked without storing email directly, you can use a random reference or keyed HMAC:

~~~java
String correlationKey = hmacService.sign(customerId);
~~~

This value can still link activities of the same user and may constitute pseudonymous personal data under applicable policy. Restrict where it is used, retention duration, and access permissions. Do not use plain SHA-256 on emails/phones as "anonymization"; attackers can run dictionary attacks against common values.

### 9.3. Encryption for genuinely necessary payloads

If an event must contain sensitive data because consumers require an exact snapshot, consider encrypting fields or payloads before persisting/transporting:

- Use envelope encryption or an appropriate key management service.
- Store key encryption material separately from the database/broker holding ciphertext.
- Define which consumers are permitted to decrypt.
- Support key rotation and version metadata.
- Do not write plaintext before or after the encryption step into logs/traces.
- Plan for replay, backups, and key revocation.

Encrypting all events with a single key shared by every module can defeat least privilege. If every consumer holds the same key, one compromised module can decrypt every payload. Separate keys/permissions by data domain and consumer when the threat model demands it.

### 9.4. TLS and encryption at rest

TLS protects data in transit between services, brokers, collectors, and backends. Encryption at rest protects storage/backups against physical or storage-layer access. Neither prevents an authorized user from querying plaintext data through the application.

Therefore, you still must minimize payloads, restrict read permissions, manage keys, audit access, and set retention. Do not treat "TLS is enabled" as sufficient to keep event payloads safe.

## 10. Protecting Actuator and observability backends

Telemetry can reveal system structure, module names, dependency health, business traffic, and error details. Administrative endpoints must be protected as an internal access surface.

### 10.1. Expose only necessary endpoints

Example endpoint restriction configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus,modulith"
  endpoint:
    health:
      show-details: when-authorized
~~~

The list above is an example. Only expose `/actuator/modulith` if operations genuinely need to view module structure via the endpoint. Do not publicly expose endpoints that can reveal environment, configuration, heap, or internal details.

### 10.2. Role-based authorization

A common deployment approach:

- Prometheus scrape account only reads required metrics endpoints.
- Operators have role-based access to health and module information.
- Developers access traces/logs scoped by assigned service/team and environment.
- Security administrators manage credentials, keys, and audit policies.
- Dashboards use service accounts with read permissions to the exact datasource and folder.

Do not share a single admin account across the application, Prometheus, Grafana, and the tracing backend. Use separate service identities, credential rotation, and network policies.

### 10.3. Protect trace/log backends

Configure RBAC by team, service, and environment; restrict exports/downloads; enable audit logging for sensitive queries; set retention per data classification. If the backend supports field-level redaction or tenant isolation, configure it as defense in depth and test with accounts holding different permissions.

### 10.4. Avoid putting payloads in dashboards and alerts

Dashboard/alert notifications may be sent over email, chat, or an incident platform. Include only service, module, event type, outcome, trace link, and approved reference IDs. Do not inject raw exceptions, request bodies, emails, or payloads into alert annotations.

A trace link also requires corresponding access permissions; alert recipients do not automatically have permission to read every span in that trace.

## 11. Retention, deletion, and auditing

Sensitive payloads require a clear lifecycle from publish time until all copies are deleted or expire.

### 11.1. Build a data inventory

Document event types and every place data can appear:

| Storage/transport location | Question to answer |
| --- | --- |
| Application memory | How long does the event live and can it be heap-dumped? |
| Event Publication Registry | What publication payload/metadata is persisted? |
| Database backup | Do backups share the same retention and access policy? |
| Message broker | What are topic/queue retention, replay, and ACLs? |
| Dead-letter/retry | How long are failed messages kept and who can read them? |
| Application logs | Are there sensitive payloads or exceptions? |
| Trace backend | Do attributes/events contain identifying data? |
| Analytics/export | Are there copies in data lakes, reports, or downloaded files? |

### 11.2. Set retention by purpose

Do not keep all telemetry for the same duration. Aggregated metrics without PII can have longer retention; detailed logs and traces usually need shorter retention; persisted event payloads must follow business requirements and data policies. Specify timeframes for primary stores, replicas, backups, dead letters, and exports.

### 11.3. Data deletion and requested rights

If there is a request to delete or correct personal data, identify:

- Which events contain or reference that data.
- Which publication records, retries, and dead letters still exist.
- Whether broker replay/archives and backups may hold copies.
- Whether log/trace backends support deletion or appropriate retention policies.
- Whether token/reference mappings can be deleted without breaking business audits.

Do not promise immediate complete deletion if immutable backups or mandatory retention exist. Document procedures, timelines, and legal exceptions according to organizational policy.

### 11.4. Access auditing

Record who accessed sensitive payloads, when, through which application or backend, and for what valid purpose. Audit logs must themselves be designed not to contain the very secrets/payloads being protected. Do not write tokens or full data into audit records merely to prove access occurred.

## 12. Testing to detect payload leaks

Security policies must be verified with tests. An event can be safe on the happy path yet leak inside exception logs, retries, or dead letters.

### 12.1. Use synthetic sentinel values

Create fake data with easily recognizable strings rather than real customer data:

~~~java
static final String SECRET_SENTINEL =
    "TEST_ONLY_SECRET_7f3c91";
static final String EMAIL_SENTINEL =
    "privacy-test@example.invalid";
~~~

After publishing an event and running the listener, search for sentinels across protected surfaces. If a sentinel appears in unauthorized logs, spans, metric tags, or payloads, the test must fail.

### 12.2. Test that logs contain no secrets

With Logback, you can use `ListAppender` in tests to capture log events:

~~~java
ListAppender<ILoggingEvent> appender = new ListAppender<>();
appender.start();

Logger logger = (Logger) LoggerFactory.getLogger(OrderNotificationListener.class);
logger.addAppender(appender);

try {
    listener.on(safeOrderPlacedEvent);

    String output = appender.list.stream()
        .map(ILoggingEvent::getFormattedMessage)
        .collect(Collectors.joining("\n"));

    assertThat(output).doesNotContain(SECRET_SENTINEL);
    assertThat(output).doesNotContain(EMAIL_SENTINEL);
} finally {
    logger.detachAppender(appender);
    appender.stop();
}
~~~

This is a Logback example; if the application uses another logging implementation, use the corresponding test appender. Check both formatted messages and structured arguments/MDC fields because secrets may sit outside the message text.

### 12.3. Test that spans contain no sensitive payloads

After collecting spans with an in-memory exporter, check:

- Span attributes contain no sensitive keys or values.
- Span events contain no exception messages with sentinels.
- Baggage contains no secrets or PII.
- Resource attributes contain no user/customer identifiers.

Example checking attribute values:

~~~java
SpanData span = exporter.getFinishedSpanItems().get(0);

String attributes = span.getAttributes().asMap().toString();
assertThat(attributes).doesNotContain(SECRET_SENTINEL);
assertThat(attributes).doesNotContain(EMAIL_SENTINEL);
~~~

In a complete test, also iterate over `span.getEvents()` and resource attributes; do not check only the attribute map. Avoid serializing the entire `SpanData` into an assertion failure message if test failures could expose sentinels in CI logs.

### 12.4. Test that metrics have no sensitive tags

~~~java
for (Meter meter : meterRegistry.getMeters()) {
    for (Tag tag : meter.getId().getTags()) {
        assertThat(tag.getValue()).doesNotContain(SECRET_SENTINEL);
        assertThat(tag.getValue()).doesNotContain(EMAIL_SENTINEL);
    }
}
~~~

You can also verify that tag keys belong to an allowlist and that cardinality of business meters does not exceed expected thresholds. You do not need to scan all internal framework meters with a rigid allowlist if they follow their own conventions; focus on application-owned meters.

### 12.5. Test serialized events and publication persistence

Test event serialization:

~~~java
String json = objectMapper.writeValueAsString(event);

assertThat(json).doesNotContain(SECRET_SENTINEL);
assertThat(json).doesNotContain(EMAIL_SENTINEL);
~~~

If the application uses a persistent Event Publication Registry, write integration tests with the actual registry/serializer running to verify what data is actually persisted. Do not test only the default `ObjectMapper` if production uses a different serializer.

### 12.6. Test brokers and dead letters

For externalized events, use a broker test container or fake broker to inspect message bodies, headers, and dead-letter records. Confirm:

- Only permitted fields appear.
- Secrets are not placed into headers or message keys.
- Producer/consumer logs do not record raw messages.
- Retries/dead letters do not generate plaintext copies outside policy.
- ACLs and TLS are verified in an appropriate integration environment.

### 12.7. Test failure paths as well

Create tests for:

- Listeners throwing exceptions whose message contains a sentinel.
- Repeated publication retries.
- Serialization failures.
- Externalization/broker failures.
- Timeouts when calling downstream services.
- Logging in catch blocks and global exception handlers.

A test checking only the happy path is insufficient. Leaks frequently happen when logging errors or dumping payloads for diagnosis.

## 13. Procedure when data exposure is detected

If a sentinel or sensitive data appears in telemetry, follow your organization's incident process:

1. Identify the field, event type, service, module, and start time.
2. Locate every place that received a copy: logs, traces, metrics, registry database, broker, dead letters, backups, and exports.
3. Stop further generation by removing the field from payloads/instrumentation or pausing affected export paths per operational plan.
4. Restrict access to already-emitted records.
5. Assess whether credentials need rotation/revocation if a real secret was exposed.
6. Delete or shorten retention per approved procedures and each backend's capabilities.
7. Record an audit entry and notify owner/privacy/security teams per policy.
8. Add regression tests to prevent recurrence.

Do not merely delete logs in a dashboard and consider the incident closed. Verify whether replicas, backups, archives, dead letters, and downstream exports still hold copies.

## 14. Misconceptions to avoid

**"Events only run in the same JVM so the payload isn't sensitive."** False. Events can be logged, persisted, retried, externalized, or serialized by listeners.

**"Module boundaries are security boundaries."** No. Spring Modulith helps structure modules; event read permissions must be evaluated by listener and data domain.

**"Using `@JsonIgnore` is enough."** No. The annotation only affects certain serializers; `toString()`, loggers, and other serializers can still expose fields.

**"Collector masking solves all risks."** No. Raw data may already exist in application logs, exporter buffers, or transit before reaching the collector.

**"If we hash the customer ID, we can use it as a metric label."** No. Hashes still have high cardinality and can be brute-forced; metric labels are not an identifier store.

**"Trace sampling protects data."** No. Sampling does not guarantee traces containing sensitive data will always be dropped; data must be removed before creating spans.

**"TLS and encryption at rest are enough."** No. Authorized users or consumers with keys can still read plaintext; minimization, RBAC, auditing, and retention are required.

**"Event publication metrics show the payload is safe."** No. Publication metrics only measure instrumented activity; they do not inspect payload contents.

## 15. Pre-release security checklist

1. **Data inventory:** event types and fields are classified by sensitivity.
2. **Minimization:** each listener receives only the fields it genuinely needs.
3. **Event DTOs:** no entities, HTTP requests, or objects containing credentials are published.
4. **Logging:** events/entities are not logged verbatim; exception messages are controlled.
5. **Tracing:** span attributes, events, and baggage contain no secrets/PII.
6. **Metrics:** labels only use low-cardinality dimensions; no unique IDs.
7. **Persistence:** Event Publication Registry, serializers, database, and backups are inspected.
8. **Externalization:** topic/queue ACLs, TLS, schemas, retries, and dead letters are protected.
9. **Masking/tokenization:** performed at the source per policy; pseudonymous data remains protected.
10. **Encryption:** keys separated from ciphertext, rotation enabled, and decrypt permissions scoped per consumer.
11. **Actuator:** only necessary endpoints exposed and protected via network/authentication.
12. **Backend access:** RBAC, tenant isolation, auditing, and retention are configured.
13. **Alerts/dashboards:** no sensitive payloads or exceptions injected into notifications.
14. **Tests:** sentinels do not appear in logs, spans, metrics, databases, or brokers outside allowlists.
15. **Failure paths:** retries, exceptions, dead letters, and serialization failures have been tested.
16. **Incident response:** owners and procedures exist for revocation/rotation/deletion upon leak detection.

## 16. Practice exercises

### Exercise 1 — Design a safe event

Given an initial `OrderPlaced` event containing the full Customer entity, shipping address, email, payment token, and item list, redesign minimal DTOs for inventory, payment, and notification. Explain which fields should be references and which fields must not be placed in the event.

### Exercise 2 — Detect a log leak

Create a test listener receiving an event with sentinel email/token values. Intentionally log the event with `toString()`, run the test with ListAppender, and observe the test fail. Fix the logger to use allowlisted metadata and re-run.

### Exercise 3 — Trace attributes and baggage

Create a span for the notification module. Try adding an email to attributes and baggage in a test, then write assertions to detect the sentinel. Replace it with the event type and an approved opaque correlation reference.

### Exercise 4 — Metric cardinality

Create a counter by module/event type/outcome. Try adding customer ID as a tag and calculate the number of series. Write a test verifying that tag keys/values belong to an allowlist.

### Exercise 5 — Publication persistence

In a test environment, enable the persistent Event Publication Registry per project configuration. Publish an event and inspect the stored/serialized data. Confirm the payload contains no out-of-policy secrets and database read access is restricted.

### Exercise 6 — Externalized events

Externalize a test event to a broker. Inspect the message body, headers, TLS/ACLs, retries, and dead letters. Confirm producer/consumer logs do not write raw messages.

### Exercise 7 — Incident tabletop

Simulate discovering an access token in the log backend. List all copies, how to stop new occurrences, how to revoke credentials, retention-based deletion steps, and regression tests to add.

### Self-check questions

**Question 1.** Why should a full JPA entity not be published as an application event?

**Answer:** An entity may contain data beyond listener needs, lazy relationships, credentials, and sensitive fields. Explicit DTOs restrict the payload and make contract reviews possible.

**Question 2.** Does `@JsonIgnore` guarantee a field will not appear in logs?

**Answer:** No. The annotation only affects certain serializers; `toString()`, loggers, and other serializers can still expose the field.

**Question 3.** Why should emails or customer IDs not be added to metric tags?

**Answer:** They can identify users and create very high cardinality; metrics should use aggregated dimensions with small value domains.

**Question 4.** What risk does baggage carry?

**Answer:** Baggage can propagate across multiple services and instrumentation. A sensitive value can spread beyond the originating service.

**Question 5.** Does collector redaction replace data minimization at the source?

**Answer:** No. Data may already have been written or transmitted before reaching the collector; redaction is only an additional defense layer.

**Question 6.** Does the Event Publication Registry always store the full raw payload?

**Answer:** You cannot assume so. You must check the actual registry implementation, serializer, version, and database schema.

**Question 7.** Does encryption replace authorization?

**Answer:** No. Consumers holding the key can still decrypt; you still need to restrict who holds keys, who can read, and audit access.

## 17. References

- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application events and the Event Publication Registry.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry observations and event metrics.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing management endpoints.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing, propagation, and correlation.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): security considerations when collecting and transmitting telemetry.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): spans, attributes, events, and links.
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/): propagating baggage across services.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to avoid logging and securing logs.
- [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): principles for protecting stored data.

**Key takeaway:** protect event payloads by emitting only the data listeners genuinely need, never logging or attaching payloads to spans/metrics, controlling persistence and externalization, and adding masking, encryption, RBAC, auditing, and retention. With Spring Modulith, the module graph and event listeners help identify who can receive an event; they do not automatically grant permissions or strip sensitive data. Test with sentinels across both happy paths and failure paths to detect leaks before release.

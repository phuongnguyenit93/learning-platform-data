# Configuration Errors

An application event flow can fail even when publisher and listener logic are both correct if the Spring, transaction, persistence, serializer, or message broker configurations do not align. These errors often appear at application startup, when publishing the first event, when a listener receives a payload, or only when running in a specific environment.

Configuration errors must be detected early and distinguished from transient infrastructure errors or data errors on a specific event. If configuration is wrong and the system keeps retrying individual events, the backlog grows while the root cause remains unfixed. With Spring Modulith, check both module boundaries and the Event Publication Registry; if events pass through a broker, also check topology, converters, access permissions, and acknowledgements.

This lesson systematizes common configuration error categories, how to design validated configuration, how to diagnose by boundary, and how to test to catch mismatches before deployment.

## 1. Identifying Configuration Errors in Event Flows

A configuration error is a state where the application or an integration component is declared incorrectly, missing, or incompatible with the runtime environment. For example:

- A listener is not registered because its bean is outside component scan or the active profile.
- A listener requires `AFTER_COMMIT`, but the publisher runs outside a transaction.
- The Event Publication Registry lacks a persistence implementation or the schema has not been created.
- The message converter cannot read the payload due to a content type or type mapping mismatch.
- The producer publishes to the wrong exchange name or a routing key with no binding.
- The consumer lacks permission to read the queue or credentials point to the wrong virtual host.
- The retry policy inadvertently requeues failed messages infinitely.

Not every exception is a configuration error. Distinguish them by their symptoms:

| Error Category | Examples | Primary Handling |
|---|---|---|
| Configuration | Wrong exchange, missing bean, wrong transaction manager | Fix configuration, re-validate, and deploy |
| Transient infrastructure | Broker connection lost, database timeout | Retry with backoff and monitor recovery |
| Data/contract | Invalid payload, unsupported schema version | Quarantine or dead-letter, fix contract/data |
| Business error | Insufficient stock, order already cancelled | Handle per business rules or compensation |
| Implementation bug | Null pointer, bug in listener | Fix code, test, and deploy a new build |

A fixed configuration error usually causes every message in the same flow to fail in the exact same way. Transient errors typically resolve once the dependency recovers. However, do not classify solely by retry count; inspect the exception, broker/database state, and active configuration.

## 2. Spring Configuration and Listener Registration

### 2.1. Listener Bean Not Created

A listener receives events only when its bean is registered in the `ApplicationContext` and the listener method is properly detected. Common causes:

- Class is missing `@Component` or an equivalent stereotype annotation.
- Package lies outside the component scan scope.
- Bean is excluded by `@Profile` or `@ConditionalOnProperty`.
- Test configuration does not load the module containing the listener.
- Multiple beans of the same type exist and dependency injection cannot resolve the right one.

Example listener:

~~~java
@Component
class ReserveInventoryOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Call the Inventory module's application service
    }
}
~~~

If the class is not instantiated, the event publisher may still succeed normally while the listener is never invoked. In a Spring Modulith application, verify the module structure and the listener's package location, then confirm the bean actually exists in the `ApplicationContext`.

Do not widen component scan to the entire root package just to make a listener appear if doing so breaks module boundaries. Place the bean in a properly managed package and declare module dependencies intentionally.

### 2.2. Event Type Mismatch with Listener

Listeners only receive events matching their parameter type and Spring's dispatch mechanism. Common mistakes:

- Publisher emits a new DTO, while the listener still listens for the old class.
- A wrapper/envelope is used, but the listener subscribes to the inner payload type.
- Generic events undergo type erasure or do not resolve as expected.
- An event is serialized and deserialized into a different type than the listener expects.

When changing an event contract, update the publisher, listener, and contract tests together. Avoid taking `Object` as a listener parameter and guessing types at runtime when a concrete event type can be declared.

### 2.3. Profiles and Conditional Configuration

A configuration that works locally may be absent in staging or production due to different active profiles. For example:

~~~java
@Configuration
@Profile("rabbit")
class RabbitEventConfiguration {
    // Declare publisher, listener container, and topology
}
~~~

If production activates the `amqp` profile while the configuration requires `rabbit`, the bean will not be created. Manage profile names centrally, log/verify active profiles at startup, and maintain startup tests for every supported profile combination.

With `@ConditionalOnProperty`, set `matchIfMissing` deliberately. A missing property must not silently switch the application into best-effort mode if the business requires durable event delivery.

## 3. Transactions and Event Processing Phases

### 3.1. `AFTER_COMMIT` Listener Not Triggered

`@TransactionalEventListener` binds by default to an active transaction. If the publisher runs outside a transaction, the listener will not be invoked unless `fallbackExecution` is enabled.

Example of an event source that must be invoked through a transaction proxy:

~~~java
@Service
@RequiredArgsConstructor
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(order.getId()));
        return order.getId();
    }
}
~~~

A common mistake is calling a `@Transactional` method from another method inside the same bean (self-invocation). The internal call can bypass Spring's transaction proxy, so no transaction is started as expected.

Trace the actual call path and verify an active transaction exists at publish time. Do not enable `fallbackExecution` merely to mask a publisher running outside a transaction if the event must strictly be tied to a business commit.

### 3.2. Wrong Transaction Manager

An application may have multiple datasources or multiple transaction managers. If business data uses transaction manager A while the Event Publication Registry or outbox uses transaction manager B, the two writes are no longer committed or rolled back atomically.

Check:

- Which transaction manager is selected for the business service.
- Which transaction manager is used by the publication/outbox repository.
- The actual datasource and connection of each repository.
- `@Transactional(transactionManager = "...")` settings if the application has multiple managers.

Atomicity holds only when operations participate in an appropriate shared transaction resource. Do not assume two repositories targeting the same database server automatically share the same transaction.

### 3.3. Inappropriate Async Executor

Asynchronous listeners depend on executor and thread pool settings. A missing executor, an undersized queue, or an unsuitable rejection policy can prevent events from being processed as intended.

Verify:

- Which executor is assigned to listeners.
- Core/max pool sizes and queue capacity.
- Rejection policy when the queue is full.
- Thread naming for log tracing.
- Shutdown behavior when the application stops.
- Exception handling for asynchronous tasks.

Do not share an executor with unrelated background tasks if one group of tasks can starve listeners of threads. For critical listeners, track metrics for active threads, queue depth, and task rejections.

## 4. Event Publication Registry and Persistence

The Spring Modulith Event Publication Registry tracks publications to each listener. To recover after a restart, the registry needs a properly configured persistent implementation.

### 4.1. Missing Persistence Module or Schema

Common mistakes:

- Missing the corresponding persistence dependency for JDBC, JPA, or MongoDB.
- Schema/tables/collections not created per the documentation for the version in use.
- Migrations not executed in the target deployment environment.
- Application connecting to the wrong database or schema.
- Database user lacking `insert`/`update`/`select` privileges.
- Table names or schema structure incompatible with the library version.

When the registry cannot persist publications, events may fail immediately upon publish or lose recoverability depending on the implementation and configuration. Inspect startup logs, migration history, and database permissions. Do not hand-craft tables by guesswork; use the schema/migrations matching your Spring Modulith version.

### 4.2. Publication Recorded but Not Completed

If a listener throws an exception, the publication can remain incomplete. This may be a business error or a dependency configuration error, such as the listener failing to connect to its target database.

Check in order:

1. Are the event type and listener properly registered?
2. Was the listener invoked?
3. What was the first exception?
4. Did the listener's transaction commit?
5. Did the registry update the completion status?
6. Were there write permission errors or timeouts when updating the registry?

Do not delete incomplete publications just to clear the backlog. Before resubmitting, identify the root cause and ensure the listener is idempotent.

### 4.3. Startup Persistence Verification

For flows requiring high reliability, fail fast when mandatory persistence configuration is missing. You can use a migration tool to govern the schema and a startup check that reads required metadata.

A startup check should not execute a real business event. Only verify connectivity, schema version, minimum required privileges, and bean configuration.

## 5. Event Contract and Serialization Configuration

When events traverse a broker, producer and consumer must agree on format, content type, encoding, and schema version.

### 5.1. Mismatched Content Type and Converter

For example, the producer sends JSON while the content-type header says `application/octet-stream`, or the consumer uses a converter expecting JSON. The consumer may fail to deserialize the message.

Verify:

- `Content-Type` and content encoding.
- Producer-side serializer.
- Consumer-side `MessageConverter`.
- Envelope and payload structure.
- Type mapping and schema version.
- Rules for handling new fields, missing fields, and new enum values.

Example Jackson converter configuration in Spring AMQP:

~~~java
@Configuration
class AmqpMessageConfiguration {

    @Bean
    MessageConverter messageConverter(ObjectMapper objectMapper) {
        return new Jackson2JsonMessageConverter(objectMapper);
    }
}
~~~

Producers and consumers must follow the same convention. Do not require consumers to load internal Java classes from the producer. Contracts should be independent DTOs or versioned schemas.

### 5.2. Trusted Packages and Type Mapping

Some converters restrict which packages may be deserialized to prevent arbitrary object instantiation. If a trusted package is missing, the consumer may reject valid payloads; if opened too wide, the attack surface grows.

Prefer explicit type mapping from event type/schema version to consumer-side DTOs. Allow only the required types. Do not trust all packages just to work around mapping errors.

### 5.3. Schema Version

When a producer adds required fields or changes data types, older consumers may fail. Every integration event should have a schema version or a clearly defined compatibility strategy.

Practical rules:

- Add optional fields with compatible defaults whenever possible.
- Do not change the meaning of existing fields without versioning.
- Do not reuse an event name for a payload with different semantics.
- Test fixtures of older versions.
- Provide adapters/upcasters when historical data needs transformation.

Schema errors typically do not resolve on retry. Dead-letter or quarantine the message, record the version and reason, and then fix the contract or converter.

## 6. RabbitMQ and AMQP Configuration

When using Spring AMQP, misconfiguration can prevent messages from being routed, prevent producers from receiving confirms, or prevent consumers from reading queues.

### 6.1. Exchange, Queue, and Binding

Check these settings:

- Exchange name and exchange type.
- Queue name and durability.
- Binding key or routing key.
- Virtual host.
- Queue arguments, dead-letter exchange, and TTL.
- Whether existing topology matches the application's declarations.

A producer successfully publishing to an exchange does not guarantee the message entered a queue. When routing is mandatory, enable mandatory publishing and handle publisher returns to detect unrouted messages.

### 6.2. Publisher Confirms and Returns

A publisher confirm ACK verifies the broker processed the publish according to broker semantics; it does not prove a consumer processed it. Confirm NACKs or timeouts must be observed and handled.

If mandatory publishing is enabled, an unroutable message may be returned to the producer. Inspect both confirms and returned messages before the relay marks an outbox entry `SENT`.

Spring AMQP property names and callback APIs vary across versions. Check the exact dependency version in use and run integration tests against a real broker rather than copying configuration from another version.

### 6.3. Consumer Acknowledgement and Retry

Listener containers can use `AUTO`, `MANUAL`, or another appropriate acknowledgement mode. Misconfiguring ack timing can lose messages or cause redeliveries.

With database side effects, the consumer must commit the business transaction before acking. If the consumer acks before committing and the process crashes, the message is acknowledged even though the data was not saved.

Retry policies must distinguish transient errors from unrecoverable errors. Immediate unlimited requeues can create hot loops. Dead-letter exchanges/queues must be configured and monitored.

## 7. Broker, Credentials, and Access Permissions

A wrong connection configuration can prevent the application from connecting or connect it to the wrong environment.

Settings to check:

- Host, port, and virtual host.
- Username, password, or authentication mechanism.
- TLS, trust store, and hostname verification.
- Connection timeout, heartbeat, and channel cache.
- Configure, write, and read permissions on exchanges/queues.
- Network policies, firewalls, and DNS.

Do not store secrets in source code, committed configuration files, or logs. Use a secret manager or managed environment variables. When credentials rotate, ensure connection pools are recreated or refreshed using mechanisms supported by the application.

Apply least privilege: producers only need write permissions on required exchanges; consumers only need read access on assigned queues. Do not use an administrator account for every service.

## 8. Retry and Dead-Letter Configuration

Retry policy is part of operational configuration. A bad policy can drop messages, duplicate processing, or create heavy load.

Define:

- Maximum retry attempts.
- Initial delay, multiplier, max delay, and jitter.
- Exception types eligible for retry.
- Exception types that must go straight to dead-letter.
- Requeue behavior.
- Dead-letter destination.
- Retention and replay procedures.
- Alerts when backlog or DLQ grows.

Fixed configuration errors such as a nonexistent exchange or invalid credentials should generally not be retried per event for long periods. Detect them at startup or health checks, halt the affected dispatch stream, and raise clear alerts. Transient broker errors can be retried with backoff.

Do not apply one shared retry policy to every listener if dependencies have different SLAs and semantics. A schema error should not be retried like a database timeout.

## 9. Environment-Specific Configuration Management

Local, test, staging, and production configurations should share the same structure while varying only in values. Avoid hidden differences that cause errors to surface only at deployment.

Example using `@ConfigurationProperties`:

~~~java
@ConfigurationProperties(prefix = "app.events")
@Validated
public record EventProperties(
        @NotBlank String exchange,
        @NotBlank String routingKey,
        @NotBlank String queue,
        @Min(1) int maxAttempts,
        @NotNull Duration initialBackoff
) {}
~~~

`application.yml` can declare values per profile:

~~~yaml
app:
  events:
    exchange: business.events
    routing-key: order.placed
    queue: inventory.order-events
    max-attempts: 5
    initial-backoff: 2s
~~~

The values above are examples only. Production should pull endpoints and secrets from secure configuration sources. Enable startup validation so missing exchanges, queues, or retry limits fail loudly instead of running silently with wrong behavior.

Avoid dangerous defaults. For example, if `publisher-confirms` is omitted, the application must not fall back to fire-and-forget mode when events must not be lost.

## 10. Fail Fast and Configuration Validation

Fail fast means the application detects invalid mandatory configuration at startup or before accepting traffic. Checks you can run include:

- Required properties have valid values.
- Required publisher/listener beans have been created.
- The right transaction manager and persistence implementation are selected.
- Database schema/migrations are consistent.
- Broker connection and minimum permissions work.
- Required exchanges, queues, and bindings exist or declare cleanly.
- Serializer/deserializer can read supported schema fixtures.
- Retry, DLQ, and acknowledgement modes match the flow.

You can use an `ApplicationRunner` or health indicator to verify dependencies, but bound timeouts and distinguish startup checks from transient dependency outages. Do not send fake business messages just to probe the broker.

Health checks should have two levels:

- Liveness: the process is alive and not deadlocked.
- Readiness: mandatory dependencies and required configuration are ready to serve traffic.

Do not fail liveness merely because the broker temporarily disconnects if the application can continue serving internal work backed by a durable outbox; readiness and metrics should reflect outbound delivery capability.

## 11. Boundary-by-Boundary Diagnostics

When events fail to reach their destination, trace boundary by boundary instead of randomly tweaking properties.

| Symptom | First Check | Evidence to Gather |
|---|---|---|
| Listener not invoked | Bean registration, event type, transaction phase | `ApplicationContext`, listener logs, publication record |
| Event skipped without transaction | `@Transactional` call path, proxy, fallback setting | Active transaction state at publish time |
| Publication not persisted | Persistence bean, schema, transaction manager | SQL/DB logs, migration version |
| Publication stuck incomplete | Listener exceptions, listener transaction, registry update | Event ID, listener ID, stack trace |
| Producer cannot connect to broker | Host, port, vhost, credentials, TLS | Connection exception, broker logs |
| Message never reaches queue | Exchange, routing key, binding, mandatory return | Returned message, broker topology |
| Consumer deserialization fails | Content type, converter, type mapping, schema | Message headers, payload version |
| Message continuously redelivered | Ack mode, exception handler, retry/DLX | Redelivery count, consumer logs |
| Outbox backlog growing | Relay health, confirms, permissions, lease | Outbox age, send result, broker metrics |

Include `eventId`, `correlationId`, and `aggregateId` across logs to stitch steps together. Do not log secrets or sensitive payloads.

During investigation, capture the effective runtime configuration (with secrets redacted), active profiles, library versions, and deployment timestamp. This is essential for isolating environment-specific bugs.

## 12. Testing Configuration

Configuration must be tested as part of the application, not merely treated as valid YAML syntax.

### 12.1. Configuration Binding Tests

Verify properties bind to the right types and validation rejects missing or invalid values. Test both default and supported profiles.

### 12.2. Application Context Tests

Boot the context with corresponding configurations to catch:

- Missing or duplicate beans.
- Mismatched conditional configuration.
- Wrong qualifiers/transaction managers.
- Unregistered listeners.
- Incompatible message converters.

You do not need to boot the full system for every unit test; run context tests for critical configurations and representative profiles.

### 12.3. Module Event Tests

Use Spring Modulith test support to verify events are delivered to expected module listeners and module structure complies with dependency rules. Also test publisher transaction rollbacks and listener failures.

Module tests do not replace broker integration tests. They verify internal communication and module boundaries.

### 12.4. Broker Integration Tests

With RabbitMQ or the corresponding broker, test:

- Exchanges/queues/bindings are declared accurately.
- Routing keys deliver messages to the intended queues.
- Publisher confirms and returned messages are handled.
- Consumer acks happen after transaction commit.
- Retries and dead-lettering behave per policy.
- Old/new payloads deserialize properly or are rejected in a controlled manner.
- Least-privilege credentials and permissions suffice for required operations.

Use a broker container or compatible test environment to verify real semantics. Mocking `RabbitTemplate` only checks method calls; it does not prove topology or acknowledgements.

### 12.5. Deployed Configuration Checks

CI can validate config files, yet rendered deployment manifests, environment variables, and secret references must still be verified. Avoid printing secret values in CI logs. Check variable presence and format without exposing contents.

## 13. Safe Configuration Changes

A configuration change can affect every message currently in flight. Have a rollout plan:

1. Identify which properties or topology elements will change and which consumers are affected.
2. Check producer/consumer compatibility during rolling deployments.
3. When changing exchanges, queues, or schemas, create new bindings/consumers before switching producers if needed.
4. Keep rollback capability and never delete queues holding unprocessed messages.
5. Roll out environment by environment, monitoring confirms, backlog, and DLQ.
6. Clean up old topology only after verifying no producers or consumers still use it.

For credential rotation, create new credentials, grant permissions, deploy applications using the new credentials, verify connectivity, and only then revoke the old credentials. For schemas, deploy compatible consumers before producers emit the new version.

Do not change multiple unrelated configuration groups simultaneously unless you can isolate the cause if a rollout fails.

## 14. Common Configuration Pitfalls

**Listener outside component scan.** Bean is not created, so events have no consumer. Check package, stereotype, and profile.

**Wrong event type.** Producer emits a new DTO while listener subscribes to the old type. Check contract and converter.

**Publisher running outside a transaction.** `AFTER_COMMIT` listener is not triggered as expected. Check proxies and transaction boundaries.

**Wrong transaction manager.** Business data and publication/outbox do not commit together. Verify actual datasources and transaction managers.

**Missing registry persistence schema.** Publications are not durably saved or listeners fail updating state. Run migrations matching your version.

**Wrong exchange or binding.** Producer sends, but no queue receives. Check mandatory returns and topology.

**Wrong content type or schema.** Consumer cannot deserialize. Check converters, headers, and schema version.

**Insufficient credential permissions.** Connection succeeds, but publish/consume is denied. Grant least-privilege permissions on the right vhost and resources.

**Infinite retries on configuration errors.** Backlog grows while the root cause never changes. Fail fast or pause the affected flow, fix configuration, then recover cleanly.

**Defaults masking errors.** Application runs in a weaker mode than required. Validate mandatory properties and fail startup if missing.

## 15. Procedure for Resolving an Event Configuration Error

When an event flow stops working, follow this sequence:

1. Identify the `eventId`, publisher, listener/consumer, and environment where the error occurs.
2. Classify the error as configuration, transient infrastructure, data, or business.
3. Check bean registration, event type, and transaction phase.
4. Check Event Publication Registry/outbox persistence if applicable.
5. If traversing a broker, check connection, vhost, permissions, exchange, queue, and binding.
6. Check content type, serializer, schema version, and retry/ack policy.
7. Fix a single well-scoped configuration group, validate, and deploy.
8. Test a representative event through the exact flow.
9. Recover affected publications/outbox/DLQ via controlled retry or replay.
10. Monitor backlog, new errors, and metrics after recovery.

Do not delete publications, outbox records, or DLQ messages before knowing the state of side effects. If unsure whether a consumer already processed an event, check idempotency records or business state before replaying.

Good event configuration must be validated, observable, and tested at the right boundaries. Spring Modulith organizes publishers, listeners, and the publication registry inside the application; adapters and brokers add their own transport configurations. When beans, transactions, persistence, schemas, topology, permissions, and retry policies are verified systematically, configuration errors can be caught before building up a backlog and recovered without losing or duplicating side effects.

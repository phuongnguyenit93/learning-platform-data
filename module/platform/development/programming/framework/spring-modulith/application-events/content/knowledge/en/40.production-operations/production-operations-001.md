# Registry Configuration

*Operating a durable Event Publication Registry for Spring Modulith applications*

The Spring Modulith Event Publication Registry records publications that need to be delivered to transactional listeners or externalization targets. When an event is published inside a business transaction, the registry records the publication to be processed; when the listener finishes, the publication is marked as completed. If the process stops mid-flight or the listener fails, incomplete publications can be located for investigation and recovery.

In production, the registry must be configured as part of critical data infrastructure. If an in-memory-only repository is used, publication state will be lost when the application restarts. If the registry uses a different database from the business transaction, the system may commit business data successfully while failing to persist the corresponding publication. Proper configuration requires ensuring durable storage, shared transaction participation, managed schemas, and clear recovery and retention policies.

## 1. What does the registry store and what does it guarantee?

For a transactional event listener, the registry tracks publications per listener. One event can produce multiple publications if multiple listeners need to receive that event. The publication state reflects whether the listener has completed or is still pending processing.

The registry supports the following goals:

- Recording publications to be delivered within the business transaction boundary.
- Marking publications as completed when the listener succeeds according to the integration mechanism.
- Retaining incomplete publications to detect errors or recover after failures.
- Supporting controlled resubmission once the root cause of an error has been resolved.
- Providing data to observe backlog and publication age.

The registry is not a message broker, does not replace Kafka offsets or RabbitMQ queues, is not an indefinite historical event store, and does not guarantee that listener side effects occur exactly once. If a listener has already committed data but the process stops before the registry records completion, the publication may be redelivered. Consumers must still be idempotent.

## 2. Choosing a durable repository for production

The registry requires an `EventPublicationRepository` with durable storage. Spring Modulith provides built-in persistence options suited to the application's data technology, such as JDBC or JPA depending on the version and dependencies in use.

Selection principles:

- Use a persistent implementation supported by Spring Modulith and compatible with the application's BOM/version.
- Prefer the same database and transaction manager as the business data if publications must be recorded atomically with the source transaction.
- Use a datasource, credentials, and connection pool managed like other production components.
- Avoid in-memory repositories for event flows that require recovery after restart.
- Only write a custom repository when there is a clear persistence or operational requirement that the standard implementation does not satisfy.

Do not create a custom `EventPublicationRepository` bean just to replace auto-configuration without understanding the accompanying registry, serializer, and transaction integration components. When adding the Spring Modulith JDBC/JPA dependency, use the exact artifact matching the project version and let auto-configuration set up the standard components before considering overrides.

## 3. Placing the registry in the same transaction as business data

A critical guarantee is that business changes and publication records commit or roll back together. If an aggregate is written to database A while the publication is written independently to database B, the two operations can diverge when one side fails.

Desired flow:

```mermaid
sequenceDiagram
    participant U as Use case
    participant T as Business transaction
    participant D as Application database
    participant R as Publication registry
    participant L as Event listener
    U->>T: Start transaction
    U->>D: Update aggregate
    U->>R: Write publication record
    alt Transaction commit
        T->>D: Commit business data
        T->>R: Commit publication in same transaction
        R-->>L: Deliver event after commit
        L->>D: Update consumer data
        L-->>R: Mark publication completed
    else Transaction rollback
        T->>D: Rollback
        T->>R: Rollback publication
    end
```

To achieve this, the registry repository and the business repository must participate in the same transaction resource/transaction manager according to the application configuration. With JDBC, ensure the appropriate datasource and transaction manager are used. With JPA, ensure the entity manager and transaction manager manage the related operations in the same transaction. Do not rely solely on both repositories pointing to the same database URL; how they participate in the transaction is what determines atomicity.

If the architecture requires writing publications through a different storage system, a dedicated outbox or coordination process must be designed. Do not claim atomicity across two independent databases without a distributed transaction or corresponding protocol.

## 4. Managing dependencies and auto-configuration

In a Spring Boot application, use Spring Modulith's dependency management/BOM so runtime and persistence integration modules stay on the same version. Add only the implementation required for the application's persistence choice.

Before deploying, verify:

- Spring Modulith core and integration modules are on compatible versions.
- The persistence starter/module matches the JDBC or JPA technology in use.
- Only one repository implementation is selected for the registry, unless intentionally configured otherwise.
- Auto-configuration is not unintentionally excluded.
- The application context starts with the required datasource, transaction manager, and serializer.
- Transactional listeners are properly detected and registered.

Do not copy individual dependency versions from online examples if the project already manages versions via a BOM. Upgrading Spring Modulith should be accompanied by reviewing release notes, schema migrations, and contract tests for already-stored event payloads.

## 5. Configuring the datasource and connection pool

A persistent registry consumes database resources, so it must be accounted for in the application's connection budget and write capacity. Example high-level production datasource configuration:

```yaml
spring:
  datasource:
    url: ${DATABASE_URL}
    username: ${DATABASE_USERNAME}
    password: ${DATABASE_PASSWORD}
    hikari:
      maximum-pool-size: ${DATABASE_POOL_MAX:20}
      minimum-idle: ${DATABASE_POOL_MIN:5}
      connection-timeout: 30000
```

These values are examples and must be tuned based on the total number of instances, allocated database connections, transaction volume, and other workloads. The registry adds writes for creating and completing publications; when listeners process asynchronously, it can also generate additional transactions and status queries.

Do not increase the pool size solely for the registry while ignoring the global database connection limit. The combined pool across all instances must fit within the database budget, including connections reserved for migrations, batch jobs, and operational tasks.

## 6. Managing the registry schema with migrations

The publication repository schema holds operational data that must persist across deployments. Production should manage schema creation and changes using the project's migration tool such as Flyway or Liquibase, following the guidance of the Spring Modulith implementation in use.

Principles:

- Clearly define whether the schema/table is owned by the integration module or application migrations.
- Have only one mechanism responsible for creating/updating the schema in production.
- Do not let multiple instances simultaneously run uncontrolled DDL at startup.
- Migrations must be compatible with running application versions during rolling deployments.
- Back up and verify recovery capabilities before migrations that alter structure or data.
- Preserve incomplete publication data when upgrading the schema.

Table names, columns, data types, and migration scripts depend on the persistence implementation and Spring Modulith version. Do not hardcode internal table names in application code or custom migrations unless the implementation commits to them as a stable schema API. Use the provided schema scripts or version-matched documentation, then incorporate them into a controlled migration workflow.

## 7. Configuring listeners and completion semantics

The registry tracks transactional listeners supported by Spring Modulith. `@ApplicationModuleListener` is commonly used when a listener should run asynchronously after commit in its own transaction.

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceProjectionListener {

    private final InvoiceProjection projection;

    InvoiceProjectionListener(InvoiceProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        projection.apply(event);
    }
}
```

Listeners must let exceptions propagate when processing is incomplete so the transaction rolls back and the registry does not mark the publication as successful. If a listener catches an exception and only logs it, the framework may treat the method as having completed normally. Only catch errors when they are fully handled or when transitioning the event to a trackable error state by design.

Publication completion indicates that the listener/adapter finished according to the integration contract. For externalization, this does not necessarily mean the consumer in the target system has completed business processing. Distinguish the send status from the application from end-to-end processing status.

## 8. Configuring externalization and targets

Events annotated with `@Externalized` carry a target identifier that an adapter translates into an external destination. The registry tracks publications to be delivered to externalization targets according to the integration in use.

Example:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders.completed")
public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
```

The string `orders.completed` is a logical target. The actual exchange, routing key, topic, or queue depends on the adapter and mapping configuration. Do not assume the target is always a literal queue or topic name. Manage mappings in integration configuration, keep targets stable, and test against actual destinations.

When changing a target, plan for incomplete publications created by the previous version. Do not delete those publications or assume they automatically move to the new target. Identify which listener/adapter will pick up old publications and how to handle cases where the old target no longer exists.

## 9. Serialization and readability of existing publications

A persistent registry may store event information needed to recover incomplete publications. Therefore, upgrading event classes or serializers can affect the ability to read data stored by previous versions.

Before changing an event contract:

- Identify what payload or serialization data the repository stores.
- Keep readers compatible with existing event classes/versions.
- Use stable event IDs and schema versions.
- Test reading publications created by the previous application version.
- Do not delete event classes or rename event packages while incomplete publications still need to be deserialized.
- Use an upcaster or conversion adapter if the contract requires incompatible changes.

Do not treat the registry as a long-term historical store. If replaying all events is needed, use a dedicated event store, broker retention, or archive. However, incomplete publications can outlive a single deployment, so schema compatibility must be maintained until they are processed or converted in a controlled manner.

## 10. Retrying and resubmitting incomplete publications

The registry helps identify incomplete publications. Once the root cause of an error is fixed, the application can use the recovery API provided by Spring Modulith for the version in use, or an operational procedure built on supported abstractions.

Before resubmitting:

1. Identify the affected listener/target and event IDs.
2. Inspect the root error: database, broker, serializer, schema, or business logic.
3. Confirm dependencies have recovered and consumers have capacity.
4. Determine whether previous side effects might have already committed.
5. Verify handlers are idempotent or protected by an inbox/deduplication mechanism.
6. Scope the publications to resubmit and apply rate limits.
7. Monitor completed publications, retry counts, and backlog after the operation.

Do not blindly resubmit all incomplete publications. If a handler is failing due to an invalid payload, continuous retries only generate extra load and logs. If a broker has just recovered, ramp up the resubmission rate gradually to avoid overloading it again.

## 11. Running resubmission in a multi-instance environment

In production with multiple application instances, determine which instance or job is responsible for detecting and resubmitting old publications. If multiple instances run the same recovery task without coordination, a single publication can be resubmitted concurrently.

Operational options include:

- Running a dedicated scheduler/worker with leader election or a distributed lock.
- Using a time-bounded job lock/lease so only one instance owns a recovery pass.
- Partitioning the processing scope by listener, target, or partition so two workers do not operate on the same set of publications.
- Limiting batch size and processing rate, with checkpoints for operational jobs.
- Ensuring listeners are idempotent because duplicates can still occur during crash windows or connection drops.

Do not assume the database registry is automatically a distributed scheduler. The registry stores publication state; coordinating resubmission and preventing multiple instances from executing the same task must be designed into the application mechanism.

## 12. Retention and cleaning up completed publications

Incomplete publications are data required for recovery; do not delete them merely because they are old. Completed publications can be cleaned up according to a retention policy to bound table size, taking into account auditing, incident investigation, and resubmission requirements.

A retention policy should define:

- How long completed publications are kept.
- How overdue incomplete publications are handled.
- Whether metadata is archived before deletion.
- Who is authorized to run cleanup and in which environments.
- Batch size, frequency, and database lock duration limits.
- How deleted row counts and cleanup execution duration are monitored.

Do not delete incomplete publications with a generic cleanup statement. Those records may represent undelivered business events. If a permanently failed publication must be abandoned, require a business decision, audit trail, reason, and a procedure to handle the related data.

## 13. Securing registry data

The publication repository may contain metadata, event payloads, or sufficient information to reconstruct messages depending on the implementation. Treat this data as business data and apply corresponding policies:

- Database accounts have only the permissions needed for the application and migrations.
- Encrypt database connections with TLS according to infrastructure policy.
- Protect backups and data replicas with access controls, encryption, and retention policies.
- Do not log full payloads, tokens, or personal information during resubmission.
- Restrict operator read access to detailed publication contents.
- Maintain an audit trail for resubmission, cleanup, or manual status modifications.
- Do not put secrets in event contracts or target identifiers.

If payloads contain sensitive data, consider emitting only minimal fields, tokenizing, or encrypting according to the system's key management. Do not assume the registry table holds only metadata and requires no protection.

## 14. Observing registry health

Monitor the registry as a dedicated production component:

- Number of new publications per listener/target.
- Number of incomplete publications and age of the oldest publication.
- Number of publications completed over a time window.
- Retry/resubmission counts and post-retry success rate.
- Counts of deserialization errors, listener errors, and database/broker connection errors.
- Table size, data growth rate, and cleanup duration.
- Registry query latency and connection pool utilization.

Set alerts when backlog exceeds SLO, publication age climbs continuously, registry queries fail, or table size grows abnormally. Metric tags should only use bounded sets of values such as module, listener, target, and outcome; event IDs belong in controlled logs/traces.

Operational logs should include event ID, listener/target, publication age, attempt count, correlation ID, and error code. Avoid logging sensitive payloads. Dashboards should distinguish incomplete publications from messages already sent where external consumers have not yet finished processing.

## 15. Testing registry configuration before production

Before deploying, verify the following scenarios against the actual persistence implementation and transaction manager:

1. **Commit:** when the business transaction commits, the publication record is durably persisted.
2. **Rollback:** when the business transaction rolls back, the corresponding publication does not exist as committed work.
3. **Listener success:** when the listener completes, the publication is marked completed.
4. **Listener failure:** an exception rolls back the listener transaction and the publication remains detectable.
5. **Restart:** stopping the application after the publisher commits but before the listener finishes; restarting still finds the incomplete publication.
6. **Resubmit:** after fixing the error, the publication can be redelivered and completed.
7. **Duplicate:** side effects are not duplicated if a publication is redelivered after the listener committed but before completion was recorded.
8. **Schema migration:** upgrading versions does not lose or render existing publications unreadable.
9. **Multi-instance:** recovery jobs do not unintentionally process the same publication concurrently.
10. **Retention:** cleanup only deletes eligible completed publications.
11. **Externalization:** targets map correctly and registry state reflects the adapter contract.
12. **Security:** credentials, payloads, and operational actions follow access controls.

Test with a real database or appropriate Testcontainers to verify transactions, locking, and schema. Mock repositories cannot prove that publications survive restarts or that transactions commit atomically.

## 16. Runbook when the registry has a publication backlog

When backlog grows, proceed in order:

1. Identify the affected module, listener/target, and when publications started backing up.
2. Check the age of the oldest publication, completion rate, and error counts by category.
3. Check the registry database: connectivity, pool, transaction timeouts, locks, and disk space.
4. Check the listener or adapter: deserialization errors, business exceptions, broker availability, and destination mappings.
5. Verify whether side effects could have committed before the latest failure.
6. Fix the dependency or payload/schema before retrying.
7. Resubmit in bounded batches and monitor the results.
8. Reconcile the read model or target system to confirm no lost events and no duplicated side effects.
9. Record the root cause, affected publications, and recovery actions.

Do not delete registry tables, truncate publications, or bulk-mark records as completed to make a backlog disappear. Those actions can hide undelivered events and destroy recoverability.

## 17. Key takeaways

- Use a persistent `EventPublicationRepository` for production; in-memory repositories do not protect publications across restarts.
- Place the registry in the same transaction resource as business data so publications and aggregate changes commit/roll back together.
- Manage schemas with controlled migrations compatible with rolling deployments.
- `@ApplicationModuleListener` supports asynchronous post-commit listeners; exceptions must be handled properly so incomplete publications remain observable.
- `@Externalized` uses a logical target; the actual destination is mapped by the adapter/configuration.
- The registry stores publication delivery state, not a broker, distributed scheduler, or unbounded historical event store.
- Resubmission requires idempotency, multi-instance coordination, rate limiting, and backlog observability.
- Clean up only completed publications according to retention; protect payloads, credentials, and operational actions.
- Test commit/rollback, restart, retry, duplicate, schema migration, and multi-instance behavior before production.

When the registry uses durable persistence, participates in the same business transaction, and has schema migrations and clear recovery policies, Spring Modulith can track incomplete publications across restarts and deployments. Combining idempotent listeners, controlled resubmission, retention, and operational observability enables event flows to maintain reliability in production.

# Ordering Custom Callbacks with Auditing Callbacks

Spring Data Neo4j (SDN) lets you register multiple entity callbacks to normalize, populate, or validate an entity right before it is written to Neo4j. When auditing is enabled, SDN also registers an internal callback to populate fields such as creator, creation date, modifier, and modification date. If the application has custom callbacks, the execution order between custom callbacks and the auditing callback determines which callback sees data processed by the previous step.

SDN provides default order constants for auditing callbacks. The imperative auditing callback has `NEO4J_AUDITING_ORDER = 100`; the reactive auditing callback has `NEO4J_REACTIVE_AUDITING_ORDER = 100`. Callbacks with a smaller order value run before the auditing callback; callbacks with a larger order value run after. You can declare order using `@Order` or by implementing `Ordered`.

## 1. Where does the auditing callback sit in the entity save lifecycle?

In SDN, `BeforeBindCallback<T>` is invoked right before an entity is converted into a map record to bind to a write statement. The callback receives the entity and returns the entity that will continue to be used to create persistence data. A callback can return the same modified object or a new instance.

Auditing also participates at this point. When auditing is enabled, SDN uses `AuditingBeforeBindCallback` to populate auditing metadata before the entity is bound. Custom callbacks can run before or after that step depending on their order.

```mermaid
flowchart TD
    A[Repository save entity] --> B[BeforeBindCallback order 90]
    B --> C[AuditingBeforeBindCallback order 100]
    C --> D[BeforeBindCallback order 110]
    D --> E[Entity converted to Map]
    E --> F[Bind parameters and write to Neo4j]
```

In the diagram example:

- Callback at order `90` normalizes business data before auditing runs.
- Auditing callback at order `100` populates `createdBy`, `createdDate`, `lastModifiedBy`, and `lastModifiedDate` based on entity state.
- Callback at order `110` can read metadata just populated by auditing to generate additional derived fields.

`BeforeBindCallback` is not the only callback in SDN. `AfterConvertCallback` runs after data has been read and mapped into an entity. `@Order` does not turn a read-phase callback into a pre-save callback; choose the right lifecycle interface before adjusting order.

## 2. Enabling auditing for entities

SDN supports Spring Data Commons auditing annotations:

- `@CreatedBy`: the creator of the entity.
- `@CreatedDate`: the creation timestamp.
- `@LastModifiedBy`: the most recent modifier.
- `@LastModifiedDate`: the most recent modification timestamp.

Example `Product` entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    private String normalizedName;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    private String auditSummary;

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getNormalizedName() { return normalizedName; }
    public void setNormalizedName(String value) { this.normalizedName = value; }
    public String getCreatedBy() { return createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getAuditSummary() { return auditSummary; }
    public void setAuditSummary(String value) { this.auditSummary = value; }
}
```

Enable auditing with `@EnableNeo4jAuditing` and provide an `AuditorAware`:

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(
    modifyOnCreate = true,
    auditorAwareRef = "auditorProvider"
)
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorProvider() {
        return () -> Optional.of("catalog-service");
    }
}
```

In the example, `catalog-service` is a fixed auditor for illustration. Real applications usually obtain the username or service account from the security context. `modifyOnCreate = true` specifies that modification fields are also populated when a new entity is created; if that behavior is not desired, you can use `false`.

The auditing callback is registered by SDN when auditing is enabled. There is no need to create another `AuditingBeforeBindCallback` manually.

## 3. Callback ordering rules

Spring Data entity callbacks can receive an order via the `@Order` annotation or the `Ordered` interface. Smaller numbers mean the callback is invoked earlier:

| Callback | Order | Timing |
| --- | ---: | --- |
| Custom callback running before auditing | `90` | Before auditing callback |
| SDN's `AuditingBeforeBindCallback` | `100` | Populates auditing metadata |
| Custom callback running after auditing | `110` | After auditing metadata has been populated |

SDN exposes two constants for referencing the auditing order:

```java
AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER
ReactiveAuditingBeforeBindCallback.NEO4J_REACTIVE_AUDITING_ORDER
```

Both have the value `100` in the SDN 8.1.x API documentation. Using the constants clearly expresses the callback's relationship to the auditing callback instead of repeating the literal number `100` in code.

For example, if a normalization callback must run before auditing, use:

```java
@Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER - 10)
```

If a callback needs to read `createdBy` or `lastModifiedAt` just populated by auditing, use:

```java
@Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER + 10)
```

Do not assign the same order as the auditing callback if logic depends on which runs first. When two callbacks share the same order, the application must not rely on relative ordering between them.

## 4. Custom callback running before auditing

A pre-auditing callback is suitable for normalizing business data: trimming strings, normalizing codes, computing search keys, or applying default values. These fields will then be ready when auditing and mapping run.

```java
import java.util.Locale;

import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.AuditingBeforeBindCallback;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
@Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER - 10)
public class NormalizeProductCallback implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        String normalized = product.getName().trim();
        product.setName(normalized);
        product.setNormalizedName(normalized.toLowerCase(Locale.ROOT));
        return product;
    }
}
```

With order `90`, the normalization callback runs before the auditing callback at order `100`. Auditing processes the same `Product` instance after the name has been normalized. The final entity is converted into a map after all callbacks finish.

### Why normalize before auditing?

Auditing focuses on creation/modification metadata. Business callbacks should normalize domain data before metadata is recorded. For example, if the application stores both `name` and `normalizedName`, computing `normalizedName` before the auditing step ensures all subsequent callbacks and mapping see consistent values.

Do not use a pre-auditing callback to manually overwrite `createdBy`, `createdAt`, `lastModifiedBy`, or `lastModifiedAt` if those fields are managed by auditing. Let `AuditorAware` and `DateTimeProvider` supply the authoritative values.

## 5. Custom callback running after auditing

A post-auditing callback can read already-populated metadata to generate derived data. For example, an application builds an `auditSummary` string for an admin view:

```java
import java.time.Instant;

import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.AuditingBeforeBindCallback;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
@Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER + 10)
public class ProductAuditSummaryCallback implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        String actor = product.getLastModifiedBy() != null
            ? product.getLastModifiedBy()
            : product.getCreatedBy();

        Instant changedAt = product.getLastModifiedAt() != null
            ? product.getLastModifiedAt()
            : product.getCreatedAt();

        if (actor != null && changedAt != null) {
            product.setAuditSummary(actor + " @ " + changedAt);
        }

        return product;
    }
}
```

The callback has order `110`, so `createdBy`, `createdAt`, `lastModifiedBy`, and `lastModifiedAt` have already been processed by the auditing callback before `ProductAuditSummaryCallback` runs. If auditing does not supply an auditor or date, the callback needs to handle null cases as shown.

This is derived data. Do not use `auditSummary` as a replacement for structured auditing fields, because it becomes hard to query by creator or modification timestamp. If the summary is only for UI presentation, consider computing it at the read layer rather than storing duplicate data.

## 6. Registering callbacks with `@Component` or `@Bean`

SDN discovers callback beans from the Spring `ApplicationContext`. You can place `@Component` on the callback class as shown above, or declare a bean in a configuration class:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.AuditingBeforeBindCallback;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@Configuration(proxyBeanMethods = false)
public class ProductCallbackConfiguration {

    @Bean
    @Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER - 10)
    BeforeBindCallback<Product> normalizeProduct() {
        return product -> {
            product.setName(product.getName().trim());
            return product;
        };
    }
}
```

You do not need to register callbacks manually with `Neo4jTemplate`. The callback simply needs to be a bean in the application context used by SDN. Avoid registering the same callback twice using both `@Component` and `@Bean`, because it could then execute twice.

### Using `Ordered` instead of `@Order`

You can declare the order directly on the class:

```java
import org.springframework.core.Ordered;
import org.springframework.data.neo4j.core.mapping.callback.AuditingBeforeBindCallback;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

public class NormalizeProductCallback implements BeforeBindCallback<Product>, Ordered {

    @Override
    public Product onBeforeBind(Product product) {
        product.setName(product.getName().trim());
        return product;
    }

    @Override
    public int getOrder() {
        return AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER - 10;
    }
}
```

Pick one approach to define order. `@Order` is convenient when ordering is part of bean configuration; `Ordered` fits when the class owns its ordering rule. Avoid defining both with different values on the same callback, as that creates confusion during maintenance.

## 7. Callback chain when saving an entity

When both custom callbacks are registered, the processing chain can be pictured as follows:

| Order | Component | Change on `Product` |
| ---: | --- | --- |
| 90 | `NormalizeProductCallback` | Normalizes `name`, generates `normalizedName` |
| 100 | `AuditingBeforeBindCallback` | Populates creator/modifier info and timestamps |
| 110 | `ProductAuditSummaryCallback` | Generates `auditSummary` from auditing metadata |
| Last | SDN mapping | Converts the finalized entity into a map and writes to Neo4j |

Critically, the callback returns the entity that gets forwarded to the next callback. If a callback creates a new instance but forgets to copy certain fields, those fields may disappear from the persisted object. With immutable entities, construct a new instance containing all fields that must be preserved.

## 8. Imperative and reactive callbacks are separate types

SDN separates synchronous and reactive callbacks. Imperative repositories invoke `BeforeBindCallback<T>`. Reactive repositories invoke `ReactiveBeforeBindCallback<T>`, whose method returns `Publisher<T>`.

| API used | Custom callback | Internal auditing callback | Auditor provider |
| --- | --- | --- | --- |
| `Neo4jRepository` / `Neo4jTemplate` | `BeforeBindCallback<T>` | `AuditingBeforeBindCallback` | `AuditorAware<T>` |
| `ReactiveNeo4jRepository` / `ReactiveNeo4jTemplate` | `ReactiveBeforeBindCallback<T>` | `ReactiveAuditingBeforeBindCallback` | `ReactiveAuditorAware<T>` |

An imperative callback is not used in place of a reactive callback. When saving with a reactive repository, provide a reactive callback if the same logic is needed. Reactive auditing order uses `ReactiveAuditingBeforeBindCallback.NEO4J_REACTIVE_AUDITING_ORDER`, which also has the value `100` in SDN 8.1.x.

### Example reactive callback running before auditing

```java
import java.util.Locale;

import org.reactivestreams.Publisher;
import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveAuditingBeforeBindCallback;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
@Order(ReactiveAuditingBeforeBindCallback.NEO4J_REACTIVE_AUDITING_ORDER - 10)
public class ReactiveNormalizeProductCallback
        implements ReactiveBeforeBindCallback<Product> {

    @Override
    public Publisher<Product> onBeforeBind(Product product) {
        return Mono.fromSupplier(() -> {
            String normalized = product.getName().trim();
            product.setName(normalized);
            product.setNormalizedName(normalized.toLowerCase(Locale.ROOT));
            return product;
        });
    }
}
```

Reactive auditing is enabled with `@EnableReactiveNeo4jAuditing` and `ReactiveAuditorAware`. Do not use `@EnableNeo4jAuditing` together with `AuditorAware` for a reactive repository and expect SDN to convert them into reactive implementations automatically.

Reactive auditing configuration example:

```java
import reactor.core.publisher.Mono;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.data.neo4j.config.EnableReactiveNeo4jAuditing;

@Configuration
@EnableReactiveNeo4jAuditing(
    modifyOnCreate = true,
    auditorAwareRef = "reactiveAuditorProvider"
)
public class ReactiveAuditingConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveAuditorProvider() {
        return () -> Mono.just("catalog-service");
    }
}
```

## 9. How do auditing and callbacks differ?

Auditing is a built-in feature for populating metadata about who created/modified an entity and when. Custom callbacks are extension points for application-specific logic. The auditing callback is itself implemented as an entity callback, so it can be ordered alongside the corresponding `BeforeBindCallback`.

| Criterion | Auditing | Custom `BeforeBindCallback` |
| --- | --- | --- |
| Purpose | Populates `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, `@LastModifiedDate` | Normalizes or populates data according to business rules |
| Enable/configure | `@EnableNeo4jAuditing` or `@EnableReactiveNeo4jAuditing` | Register a callback bean |
| Data source | `AuditorAware`/`ReactiveAuditorAware`, `DateTimeProvider` | Logic inside the callback or injected beans |
| SDN order | `100` | Determined by `@Order` or `Ordered` |
| Callback type | `AuditingBeforeBindCallback` or reactive counterpart | `BeforeBindCallback<T>` or `ReactiveBeforeBindCallback<T>` |

Do not write custom callbacks to reimplement auditing if the built-in annotations satisfy your requirements. Using auditing keeps new/existing entity handling consistent and avoids multiple callbacks overwriting timestamps or auditors.

## 10. Distinguishing EntityCallback from ApplicationEvent

Spring Data has both store-specific application events and entity callbacks. When you need to modify an entity at a checkpoint in the persistence process, an entity callback is usually more appropriate:

- Entity callbacks have a generic domain type and return the modified entity for the pipeline to continue using.
- Callbacks execute in the order defined by `Ordered` or `@Order`.
- Reactive callbacks return a publisher so entity changes remain inside the reactive flow.
- Application events are a notification mechanism; if the event multicaster runs asynchronously, processing order is no longer synchronized with the entity write step.

Do not use `@Order` on an event listener as a substitute for `BeforeBindCallback` ordering. The ordering of those two mechanisms belongs to two separate pipelines. If the goal is to run before or after `AuditingBeforeBindCallback`, implement the appropriate callback interface and set its order accordingly.

## 11. Design considerations for ordering

**Run before auditing when normalizing data.** For example, trim names, normalize emails, generate slugs, or apply default values before the entity is bound.

**Run after auditing when reading audit metadata.** For example, generate a display field derived from `lastModifiedBy` and `lastModifiedAt`. Do this only when storing the derived field is genuinely required.

**Do not overwrite auditing fields.** If a post-auditing callback manually changes `createdBy` or `lastModifiedAt`, audit data will no longer reflect the configured auditor/date provider.

**Do not rely on order when order values are equal.** Choose distinct values and use SDN's constants to express before/after relationships relative to auditing.

**Use concretely typed callbacks.** A callback class like `BeforeBindCallback<Product>` helps Spring Data filter by domain type. Lambda callbacks do not expose full runtime generic info the way classes/enums do; unordered lambda callbacks are typically processed last and may impact throughput when many entity types exist.

**Keep callbacks short and free of external side effects.** Callbacks run during persistence. Avoid making HTTP calls, sending emails, or publishing messages directly; if the write operation fails or retries, external side effects can fall out of sync with the database.

**With immutable entities, return the new instance.** Never ignore a callback's return value. The newly returned instance is the data SDN continues using for binding.

## 12. Testing callback ordering

You can test ordering explicitly using a trace list in tests, or test the final result after calling the repository. A simple example using a collector in tests:

```java
import java.util.ArrayList;
import java.util.List;

public class CallbackTrace {
    private final List<String> steps = new ArrayList<>();

    public void add(String step) {
        steps.add(step);
    }

    public List<String> steps() {
        return List.copyOf(steps);
    }
}
```

Register the collector in the test context:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class CallbackTestConfiguration {

    @Bean
    CallbackTrace callbackTrace() {
        return new CallbackTrace();
    }
}
```

In the integration test, inject the trace into the two custom callbacks:

```java
@Component
@Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER - 10)
class TraceBeforeAudit implements BeforeBindCallback<Product> {

    private final CallbackTrace trace;

    TraceBeforeAudit(CallbackTrace trace) {
        this.trace = trace;
    }

    @Override
    public Product onBeforeBind(Product product) {
        trace.add("before-audit");
        return product;
    }
}
```

```java
@Component
@Order(AuditingBeforeBindCallback.NEO4J_AUDITING_ORDER + 10)
class TraceAfterAudit implements BeforeBindCallback<Product> {

    private final CallbackTrace trace;

    TraceAfterAudit(CallbackTrace trace) {
        this.trace = trace;
    }

    @Override
    public Product onBeforeBind(Product product) {
        trace.add("after-audit");
        return product;
    }
}
```

After calling `productRepository.save(product)` in the integration test, verify that the trace contains `before-audit` before `after-audit`, and verify that `createdBy`, `createdAt`, `lastModifiedBy`, and `lastModifiedAt` are populated. Since the auditing callback is internal to SDN, you do not need to add it to the trace manually; inspect the resulting entity or re-read data to confirm auditing ran.

In parallel tests, do not share a single mutable trace singleton across tests. Use separate test fixtures or thread-safe collectors to avoid interleaved results.

## 13. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Custom callback runs before `createdBy` is set | Order is smaller than `100` | Increase order above auditing if metadata needs to be read |
| Post-auditing callback does not see timestamps | `modifyOnCreate` is disabled for new entities, or `DateTimeProvider` returns no value | Configure `modifyOnCreate` appropriately and check the date provider |
| Auditing field is overwritten | Custom callback runs after auditing and sets audit fields manually | Let auditing manage those fields; use separate fields for derived data |
| Unstable ordering | Multiple callbacks share the same order | Choose distinct order values |
| Callback is not invoked | Bean is not in `ApplicationContext` or wrong domain type | Register with `@Component`/`@Bean` and use the right generic type |
| Reactive save does not invoke imperative callback | SDN separates callbacks by imperative/reactive API | Implement `ReactiveBeforeBindCallback<T>` |
| Callback runs twice | Same implementation is registered via multiple beans | Register only one bean per callback |
| Entity loses fields after callback | Callback creates a new object without copying all fields | Return a new instance containing all data that must be kept |
| Event listener does not run right before auditing | Using application events to control callback order | Use `BeforeBindCallback` and `@Order` |

## 14. Implementation checklist

1. Entity has auditing annotations matching business requirements.
2. Enable `@EnableNeo4jAuditing` or `@EnableReactiveNeo4jAuditing` matching the API type.
3. Configure `AuditorAware` or `ReactiveAuditorAware` to resolve the actor.
4. Choose the right lifecycle callback: `BeforeBindCallback` or `ReactiveBeforeBindCallback`.
5. Register the callback as a Spring bean.
6. Use `@Order` or `Ordered` with an order smaller than `100` if the callback must run before auditing.
7. Use an order larger than `100` if the callback needs to read auditing metadata already populated.
8. Do not rely on execution order between two callbacks sharing the same order.
9. Do not overwrite audit fields inside custom callbacks.
10. Integration-test ordering and final values persisted in Neo4j.

## Conclusion

In SDN, the auditing callback is an internal `BeforeBindCallback` with order `100`; custom callbacks can run before or after it using `@Order` or `Ordered`. Choose an order smaller than `NEO4J_AUDITING_ORDER` to normalize data before auditing; choose a larger order if you need to read auditing metadata just populated. For reactive repositories, use `ReactiveBeforeBindCallback` and the dedicated `NEO4J_REACTIVE_AUDITING_ORDER` constant. Register callbacks as Spring beans, return the modified entity, avoid overwriting audit fields, and test ordering against a real repository.

## References

- [Spring Data Neo4j 8.1.2 — FAQ: Auditing and custom callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 8.1.2 API — `BeforeBindCallback`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j 8.1.2 API — `AuditingBeforeBindCallback`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AuditingBeforeBindCallback.html)
- [Spring Data Neo4j 8.1.2 API — `ReactiveBeforeBindCallback`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveBeforeBindCallback.html)
- [Spring Data Neo4j 8.1.2 API — `ReactiveAuditingBeforeBindCallback`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveAuditingBeforeBindCallback.html)
- [Spring Data Neo4j 8.1.x API — Constant Field Values](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/constant-values.html)
- [Spring Data Commons 4.2 — Entity Callbacks and Ordering](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)

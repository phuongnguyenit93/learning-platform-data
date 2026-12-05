# Mapping Events and Callbacks by API Version in Spring Data Couchbase

When an application uses Spring Data Couchbase to read or write documents, the framework can publish **mapping events** and invoke **entity callbacks** at specific checkpoints. These two mechanisms have **different** purposes, method signatures, and execution guarantees. A further complication is that interface names, parameter types, and supported hooks have changed across Spring Data Couchbase release lines.

A snippet copied from Spring Data MongoDB documentation might contain `BeforeSaveCallback` and fail to compile in Couchbase. A Couchbase 4.1 example might use a `Document` parameter, whereas Javadoc for Couchbase 4.4, 5.x, or 6.x defines `CouchbaseDocument`. Without identifying the **actual resolved dependency version**, fixing errors by randomly changing imports can result in a callback never being registered.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. The focus is on how to identify, choose, and verify the exact mapping event/callback API for your version across repositories, `CouchbaseTemplate`, SQL++, and reactive flows. This knowledge also helps you use auditing, TTL, CAS, transactions, and multi-collection queries without placing business side effects in the wrong place.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish `CouchbaseMappingEvent`/`AbstractCouchbaseEventListener` from `EntityCallback`.
2. Name the synchronous and reactive callbacks that **your version's mapping event package** actually provides.
3. Locate the Javadoc matching your project's artifact version instead of only opening the “current” page.
4. Implement `BeforeConvertCallback<T>` and `AfterConvertCallback<T>` with the right imports, generics, and signatures.
5. Implement listeners for `BeforeConvertEvent`, `BeforeSaveEvent`, `AfterSaveEvent`, `BeforeDeleteEvent`, and `AfterDeleteEvent`.
6. Explain why asynchronous event listeners are unsafe for mutating entities or guaranteeing exactly-once external non-DB operations.
7. Write tests confirming a callback is registered, invoked in the right phase, and genuinely alters persisted/read data.
8. Identify where the Spring Data pipeline is bypassed: direct Java SDK, SQL++ DML, ETL, server-side expiry.

## 2. Two parallel mechanisms, not two names for the same API

### 2.1. Mapping events: notifications via Spring ApplicationEvent

Couchbase mapping events live in the package:

```java
org.springframework.data.couchbase.core.mapping.event
```

Commonly seen classes:

- `BeforeConvertEvent<E>`;
- `BeforeSaveEvent<E>`;
- `AfterSaveEvent<E>`;
- `BeforeDeleteEvent<E>`;
- `AfterDeleteEvent<E>`.

These events extend `CouchbaseMappingEvent<E>`, which are events in the Spring infrastructure. You can receive them using `AbstractCouchbaseEventListener<E>` or an appropriate listener mechanism.

**Characteristics:** events are notifications; listeners typically return `void`. They have no contract to “return a new entity for the framework to continue saving” like callbacks do. Dispatch behavior is governed by `ApplicationEventMulticaster`, which can be asynchronous if configured that way.

### 2.2. EntityCallback: hooks that transform entities at defined checkpoints

Callbacks are interfaces extending Spring Data Commons `EntityCallback<T>`, integrated into the module's read/write pipeline.

Modern Spring Data Couchbase exposes these callbacks:

```text
BeforeConvertCallback<T>
AfterConvertCallback<T>
ReactiveBeforeConvertCallback<T>
ReactiveAfterConvertCallback<T>
```

**Characteristics:** a callback accepts an entity and **returns an entity** (or `Publisher<T>` in reactive). The framework can use the returned entity for subsequent stages. Callbacks in the same phase can be ordered via `@Order` or `Ordered`.

### 2.3. Comparison table

| Criterion | Mapping event | EntityCallback |
| --- | --- | --- |
| Technical foundation | Spring `ApplicationEvent` | Spring Data `EntityCallback` |
| Typical implementation types | `AbstractCouchbaseEventListener<T>` | `BeforeConvertCallback<T>`, `AfterConvertCallback<T>` |
| Callback return value | `void` | New/existing entity or `Publisher<T>` |
| Deterministic ordered entity mutation | Should not rely on events to guarantee | This is the primary purpose of callbacks |
| Asynchronous processing capability | Depends on `ApplicationEventMulticaster` | Reactive callbacks integrate into the publisher chain |
| Imperative vs. reactive API split | Events depend on which execution path publishes them | Dedicated synchronous and reactive interfaces |
| Typical uses | Logging, metrics, lifecycle observation | Entity normalization, setting technical fields before write, enriching entity after read |
| External non-DB side effects | No transaction/outbox guarantees | Also **no** transaction/outbox guarantees |

Spring Data Commons states a rule: store-specific events may be published **before invoking the corresponding entity callback**, but you should not infer an absolute timeline across all access paths, versions, async listeners, and query forms. If exact ordering on an operation is required, test it against your actual version.

## 3. The lifecycle map you need to verify

High-level view:

```mermaid
flowchart TD
    A["Service calls save / template"] --> B["Select bucket.scope.collection"]
    B --> C["Pre-conversion phase"]
    C --> D["BeforeConvertEvent, BeforeConvertCallback, and applicable auditing hook"]
    D --> E["Converter builds document representation"]
    E --> F["BeforeSaveEvent if API path supports it"]
    F --> G["KV operation: insert/replace/upsert"]
    G --> H{"Succeeded?"}
    H -->|No| I["Error: CAS / permissions / timeout / resource"]
    H -->|Yes| J["AfterSaveEvent if API path supports it"]
    J --> K["Return result to service"]
    L["Repository/Template read"] --> M["KV or SQL++"]
    M --> N["Converter materializes entity"]
    N --> O["AfterConvertCallback; possible auditing hook"]
    O --> P["Return entity or publisher"]
```

The diagram says **“if API path supports it”** because not every CRUD, bulk, SQL++, or SDK command passes through the same set of hooks. Treat the diagram as a test-planning tool, **not** as a promise that every callback and event always fires for every operation.

### Observation points table

| Phase | Available data | API to use when intervening |
| --- | --- | --- |
| Before converting entity for write | Domain entity | `BeforeConvertCallback<T>` |
| After converter creates representation, before write | Entity + `CouchbaseDocument` (in modern event API) | `BeforeSaveEvent`/listener for observation, not callback-style entity replacement |
| After write operation | Entity + metadata per API | `AfterSaveEvent`/listener for logging/metrics |
| Before delete | Depends on API: key or entity/document | `BeforeDeleteEvent`/listener if the delete path publishes events |
| After delete | Event data per API | `AfterDeleteEvent`/listener |
| After materializing read result | Entity + internal document | `AfterConvertCallback<T>` |

Notably, **`AfterConvertEvent` is not listed in the 6.1.0 Javadoc mapping events**; instead of assuming a MongoDB-like event exists, use `AfterConvertCallback` for post-read needs.

## 4. Most important rule: match the API to your dependency version

The “current” documentation may describe a newer or different version from your application. The right workflow starts from the artifact actually resolved by your build.

### 4.1. Identify the version from Maven or Gradle

With Maven using Spring Boot parent or BOM:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
```

The Spring Data Couchbase version may be governed by the BOM rather than written directly on the starter.

In an environment with build access, you can inspect:

```bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-couchbase
```

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-couchbase \
  --configuration runtimeClasspath
```

These commands are **for the learner to run on their own project**; this article does not run Maven/Gradle and does not claim any specific version is your repo's current dependency. When multiple dependencies pull in different Spring Data modules, check the **resolved version**, not just a version declared in one place.

### 4.2. Example matrix based on published Javadoc

| Referenced Javadoc line | Notable APIs | Consequence when copying code |
| --- | --- | --- |
| **4.1.15** | Package lists `BeforeConvertCallback<T>`, `AfterConvertCallback<T>`, `AbstractCouchbaseEventListener`, and save/delete events; `AfterConvertCallback` in older Javadoc uses parameter type `Document`. | Do not copy signatures verbatim from 4.4/5.x/6.x if your project actually runs 4.1. |
| **4.4.16** | Package additionally lists `ReactiveBeforeConvertCallback`, `ReactiveAfterConvertCallback`, and auditing callbacks. `AfterConvertCallback` uses `CouchbaseDocument`. | Code with `onAfterConvert(..., CouchbaseDocument, ...)` matches this line, unlike the 4.1 Javadoc signature. |
| **5.2/5.4** | Package includes the four sync/reactive callbacks and the mapping events described in this lesson. | Check method signatures **in the exact 5.x version**, do not assume all “current” docs compile verbatim. |
| **6.1.0** | Package still lists the four callbacks, `CouchbaseDocument`, `AbstractCouchbaseEventListener`, `AuditingEntityCallback`, and `ReactiveAuditingEntityCallback`. | The main examples in this lesson target this modern API style. |

The table above does **not** claim each feature first appeared in the earliest row where it is noted. These are simply concrete Javadoc reference points to highlight error-prone differences. APIs can also change in minor releases; open the Javadoc **matching your resolved version**.

An important detail: the `AfterConvertCallback` Javadoc page in 4.1.15 shows parameter `Document`, whereas 4.4.16 and 6.1.0 show `CouchbaseDocument`. Do not guess that `Document` from the older version shares the same import as the modern `@Document` annotation. **Follow the type link directly in that version's Javadoc and let the compiler verify**, because simple class names can be misleading.

### 4.3. How to open the right Javadoc

Example path for 6.1.0:

```text
https://docs.spring.io/spring-data/couchbase/docs/current/api/
    org/springframework/data/couchbase/core/mapping/event/package-summary.html
```

Example path for 4.4.16:

```text
https://docs.spring.io/spring-data/couchbase/docs/4.4.16/api/
    org/springframework/data/couchbase/core/mapping/event/package-summary.html
```

When using these, **join the path into a single continuous URL**. Review *Package Summary*, then drill into *Interface/Class*, *Method Summary*, *Method Details*, and *Since*. Verify imports in your IDE/bytecode of the resolved dependency rather than relying solely on class names seen in blog posts.

### 4.4. Do not treat generic Spring Data Commons examples as Couchbase API

Spring Data Commons documentation illustrates a **`BeforeSaveCallback<T>`** interface in a generic sense to explain the mechanism. However, the `org.springframework.data.couchbase.core.mapping.event` package in Javadoc 6.1.0 **does not list** `BeforeSaveCallback<T>` or `AfterSaveCallback<T>`.

Distinguish clearly:

```text
Spring Data Commons example:
  BeforeSaveCallback<T>   // illustrates a store-specific interface

Spring Data Couchbase current:
  BeforeConvertCallback<T>
  AfterConvertCallback<T>
  ReactiveBeforeConvertCallback<T>
  ReactiveAfterConvertCallback<T>
  BeforeSaveEvent<T>      // Event, NOT a Callback
  AfterSaveEvent<T>       // Event, NOT a Callback
```

If the IDE reports `Cannot resolve symbol 'BeforeSaveCallback'` after copying a MongoDB example, the right step is to **check Couchbase's package summary**, not guess package renames.

## 5. A sample entity to test hooks

Suppose bucket `shop`, scope `commerce`, and collection `orders` already exist.

```java
package example.lifecycle;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String status;

    @Version
    private long version;

    @Transient
    private String displayLabel;

    public OrderDocument() {}

    public OrderDocument(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getVersion() { return version; }

    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
```

In this example:

- The entity's `@Document` comes from `org.springframework.data.couchbase.core.mapping`.
- Couchbase's `@Scope` and `@Collection` come from `org.springframework.data.couchbase.repository`.
- `@Transient` marks a field that is not persisted via normal mapping.
- `@Version` ties into optimistic locking/CAS; it is not a business counter incrementing `1, 2, 3`.

Repository:

```java
package example.lifecycle;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

All subsequent examples assume a standard Spring Data Couchbase repository and converter are configured for bucket `shop`.

## 6. BeforeConvertCallback: modifying the entity before conversion

In Couchbase 4.4/5.x/6.x APIs, the signature is:

```java
public interface BeforeConvertCallback<T> extends EntityCallback<T> {
    T onBeforeConvert(T entity, String collection);
}
```

Status normalization example:

```java
package example.lifecycle;

import java.util.Locale;

import org.springframework.core.annotation.Order;
import org.springframework.data.couchbase.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(200)
public class NormalizeOrderCallback
        implements BeforeConvertCallback<OrderDocument> {

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument entity, String collection) {

        String raw = entity.getStatus();

        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("status is required");
        }

        entity.setStatus(raw.trim().toUpperCase(Locale.ROOT));
        return entity;
    }
}
```

When the service saves:

```java
OrderDocument order =
    new OrderDocument("order::1001", " confirmed ");

orderRepository.save(order);
```

the callback can change `status` to `CONFIRMED` **before the converter creates the document**.

### Why return the entity?

The callback contract explicitly states the returned entity can be **the original object or a new instance**. With immutable entities or records/withers, return a new copy instead of trying to mutate an immutable field.

Conceptual example:

```java
// Pseudocode for an immutable entity with a withStatus method:
return entity.withStatus(normalize(entity.status()));
```

Do not copy this snippet into the mutable `OrderDocument` above because the sample class does not define `withStatus`. The goal is to emphasize that **the returned value is the data the framework continues processing**.

### What does the collection parameter mean?

`collection` is the collection name the callback receives from the framework. Do not treat it as a full `bucket.scope.collection` path or as proof the user is authorized for a tenant. If a rule requires tenant/actor information, obtain the authenticated context from the service/security layer rather than inferring everything from the collection name.

**Do not use callbacks for:** authenticating users, sending emails, processing payments, multi-document transactions, or guaranteeing a side effect happens exactly once.

## 7. AfterConvertCallback: enriching the entity after reading

In 4.4/5.x/6.x, the signature is:

```java
public interface AfterConvertCallback<T> extends EntityCallback<T> {
    T onAfterConvert(
        T entity,
        CouchbaseDocument document,
        String collection
    );
}
```

Required imports:

```java
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.AfterConvertCallback;
```

Example creating a transient display field:

```java
package example.lifecycle;

import org.springframework.core.annotation.Order;
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.AfterConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(200)
public class OrderDisplayCallback
        implements AfterConvertCallback<OrderDocument> {

    @Override
    public OrderDocument onAfterConvert(
            OrderDocument entity,
            CouchbaseDocument document,
            String collection) {

        entity.setDisplayLabel(
            entity.getId() + " / " + entity.getStatus()
        );

        return entity;
    }
}
```

When calling `orderRepository.findById(id)` and the result is materialized into `OrderDocument` via Spring Data, the callback can populate `displayLabel`. Because the field is annotated with `@Transient`, it does not need to exist in the stored JSON.

**Limitation:** the after-convert callback **does not automatically write** the `displayLabel` value back to the server; it only modifies the entity in the JVM. A SQL++ projection or DTO selecting only a few fields may follow a different materialization path; test on the exact repository/Template method you use.

### Errors from using the wrong document type

Code copied from older Javadoc:

```java
// Conceptual example of the legacy signature:
onAfterConvert(entity, Document document, collection)
```

should not be pasted directly into a project using `CouchbaseDocument`. Conversely, code using `CouchbaseDocument` will not compile in older versions. Check the exact **parameter type required by the interface in the JAR**, then fix the import and `@Override`, rather than just renaming identifiers.

## 8. Registering callbacks in Spring ApplicationContext

Callbacks are discovered by Spring Data via matching beans in `ApplicationContext`, typically using `@Component` or `@Bean`.

Example registration with `@Bean`:

```java
package example.lifecycle;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.core.mapping.event.BeforeConvertCallback;

@Configuration
public class OrderCallbackConfiguration {

    @Bean
    BeforeConvertCallback<OrderDocument> ensureStatus() {
        return (entity, collection) -> {
            if (entity.getStatus() == null) {
                entity.setStatus("NEW");
            }
            return entity;
        };
    }
}
```

There are two important points:

1. **The bean must belong to the context that creates the repository/Template.** If a test module or multi-bucket setup constructs a Template manually without wiring the entity callbacks, having a `@Component` class in source is not enough to prove the hook runs.
2. With lambda callbacks, Java type information can be difficult to infer when Spring Data performs generic filtering; Spring Data Commons recommends using **concrete classes** to ensure domain-type filtering and predictable performance in complex cases.

For production code, pick a consistent declaration style and avoid accidentally having two callbacks doing the same job, especially when one modifies a field that another also updates.

### @Order and Ordered

`@Order(100)` can make one callback run before `@Order(200)` within the same phase. Lower order values have higher priority in Spring's standard ordering mechanism.

**Do not assume a callback always runs after auditing** just because you gave it `@Order(200)`. `AuditingEntityCallback` in your version has its own order, and callbacks may be implemented differently across versions. If your logic needs to read `createdAt` or `modifiedBy` set by auditing, check `getOrder()` in Javadoc and run an actual integration test.

## 9. Mapping events: writing listeners with the right signature

Spring Data Couchbase provides `AbstractCouchbaseEventListener<E>`. In the modern API line, common methods include:

```text
void onBeforeConvert(E source)
void onBeforeSave(E source, CouchbaseDocument doc)
void onAfterSave(E source, CouchbaseDocument doc)
void onBeforeDelete(Object source, CouchbaseDocument doc)
void onAfterDelete(Object source, CouchbaseDocument doc)
```

These methods **do not return an entity**.

Logging listener example:

```java
package example.lifecycle;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.AbstractCouchbaseEventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderMappingEventLogger
        extends AbstractCouchbaseEventListener<OrderDocument> {

    private static final Logger log =
        LoggerFactory.getLogger(OrderMappingEventLogger.class);

    @Override
    public void onBeforeConvert(OrderDocument source) {
        log.debug("beforeConvert id={}", source.getId());
    }

    @Override
    public void onBeforeSave(
            OrderDocument source, CouchbaseDocument doc) {
        log.debug("beforeSave id={}", source.getId());
    }

    @Override
    public void onAfterSave(
            OrderDocument source, CouchbaseDocument doc) {
        log.debug("afterSave id={}", source.getId());
    }

    @Override
    public void onBeforeDelete(
            Object source, CouchbaseDocument doc) {
        log.debug("beforeDelete sourceType={}",
            source == null ? "null" : source.getClass().getSimpleName());
    }

    @Override
    public void onAfterDelete(
            Object source, CouchbaseDocument doc) {
        log.debug("afterDelete sourceType={}",
            source == null ? "null" : source.getClass().getSimpleName());
    }
}
```

The delete signatures use `Object` instead of `OrderDocument` per modern `AbstractCouchbaseEventListener` Javadoc. **Do not blindly cast source to OrderDocument**: a delete-by-ID command may not materialize an entity the way a save does.

### Observing events with ApplicationListener

Another approach is declaring a listener for a specific event, such as `BeforeSaveEvent<?>`, if appropriate for the application. When using `@EventListener`, check the actual event type and data scope; with runtime generic erasure, do not assume type filtering works like `EntityCallback<OrderDocument>`.

```java
import org.springframework.context.event.EventListener;
import org.springframework.data.couchbase.core.mapping.event.AfterSaveEvent;
import org.springframework.stereotype.Component;

@Component
public class AuditSaveEventObserver {

    @EventListener
    public void observe(AfterSaveEvent<?> event) {
        Object source = event.getSource();
        // Observe metadata / log appropriately, do not trigger payments.
    }
}
```

Do not put event listeners on business paths requiring atomicity without an outbox, transaction, or idempotency mechanism.

## 10. When are BeforeSaveEvent and AfterSaveEvent useful?

| Task | Assessment |
| --- | --- |
| Logging entity type and ID with minimal data | Appropriate if events are observed and logs are properly secured. |
| Incrementing a metric counting hook invocations | Possible, though event count does not necessarily equal successful business transactions. |
| Inspecting `CouchbaseDocument` representation for debugging | Useful in controlled environments; avoid logging full real payloads. |
| Mutating entity before convert by editing `getSource()` | Do not rely on this behavior, especially with async listeners/immutable entities. |
| Sending a guaranteed “paid” message | Insufficient; events do not guarantee outbox or exactly-once semantics. |
| Triggering an update in another collection right inside the listener | Risks recursion, partial failure, and hard-to-control permissions/transactions. |
| Catching server-side automatic expiry events | Not the purpose of Spring Data mapping events. |

For entity modification needs, **callbacks** are clearer because they return the entity used further in mapping. For instrumentation, **events** can be useful when the access path publishes them.

## 11. Asynchronous event multicasting: why it can break code

Suppose the application configures `ApplicationEventMulticaster` with an async `TaskExecutor`. When Spring Data publishes `BeforeConvertEvent`:

1. The event is published.
2. The listener may run on another thread later.
3. The save pipeline may proceed to invoke callbacks/converter.
4. The listener tries to mutate the entity after the mutation has already started or completed.

Therefore, logic like the following is unsafe:

```java
@Override
public void onBeforeConvert(OrderDocument source) {
    // Do not rely on event listeners to modify required data
    // if ApplicationEventMulticaster can process asynchronously.
    source.setStatus("NORMALIZED");
}
```

The alternative is `BeforeConvertCallback`, which has an entity-returning contract. Spring Data Commons draws a sharp distinction: **entity callbacks run at ordered checkpoints**, whereas application events can have unpredictable execution timing when async dispatch is configured.

You should also not promise that `BeforeSaveEvent`/`AfterSaveEvent` always fire in every SQL++ bulk update/delete case. A Query Service statement updating documents in bulk does not materialize each Spring Data entity to trigger all hooks.

## 12. ReactiveBeforeConvertCallback: a dedicated interface

In modern reactive Spring Data Couchbase, the signature is:

```java
public interface ReactiveBeforeConvertCallback<T>
        extends EntityCallback<T> {

    Publisher<T> onBeforeConvert(
        T entity,
        String collection
    );
}
```

Example:

```java
package example.lifecycle;

import java.util.Locale;
import org.springframework.data.couchbase.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveOrderNormalize
        implements ReactiveBeforeConvertCallback<OrderDocument> {

    @Override
    public Mono<OrderDocument> onBeforeConvert(
            OrderDocument entity, String collection) {

        if (entity.getStatus() == null) {
            return Mono.error(new IllegalArgumentException(
                "status is required"
            ));
        }

        entity.setStatus(
            entity.getStatus().trim().toUpperCase(Locale.ROOT)
        );
        return Mono.just(entity);
    }
}
```

`Mono<OrderDocument>` is a valid subtype of `Publisher<OrderDocument>`. Never call `block()` inside a reactive pipeline callback to fetch a value and continue.

**Critical separation:** Spring Data Commons states that synchronous APIs consult synchronous callbacks and reactive APIs consult reactive callbacks. Do not register only `BeforeConvertCallback<T>` and assume it runs for `ReactiveCouchbaseRepository.save(...)`.

## 13. ReactiveAfterConvertCallback: post-materialization in reactive pipelines

Modern signature:

```java
public interface ReactiveAfterConvertCallback<T>
        extends EntityCallback<T> {

    Publisher<T> onAfterConvert(
        T entity,
        CouchbaseDocument document,
        String collection
    );
}
```

Example:

```java
package example.lifecycle;

import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.ReactiveAfterConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveOrderLabel
        implements ReactiveAfterConvertCallback<OrderDocument> {

    @Override
    public Mono<OrderDocument> onAfterConvert(
            OrderDocument entity,
            CouchbaseDocument document,
            String collection) {

        entity.setDisplayLabel(
            entity.getId() + " / " + entity.getStatus()
        );
        return Mono.just(entity);
    }
}
```

The example above does not write the document back to the server. It only mutates the entity before the publisher emits the result to the subscriber.

### Using StepVerifier to trigger execution

```java
import reactor.test.StepVerifier;

StepVerifier.create(
        reactiveOrderRepository.findById("order::1001")
    )
    .assertNext(order -> {
        org.junit.jupiter.api.Assertions.assertNotNull(
            order.getDisplayLabel()
        );
    })
    .verifyComplete();
```

This snippet assumes the fixture has document `order::1001`, the callback bean is registered, and `reactiveOrderRepository` is injected. Creating a `Mono` without subscribing **does not prove** the callback executed.

### Warning about reactive callbacks returning Mono.empty()

A reactive callback needs to emit the entity so the pipeline can continue processing. Arbitrarily returning `Mono.empty()` can leave the stream with no entity to emit; emit `Mono.error(...)` with clear meaning when validation fails.

## 14. Auditing is also part of the version matrix

Auditing is not an “independent event guaranteed to run after all callbacks.” It is integrated into callback/listener mechanisms depending on the version line.

### 14.1. Implementation differences per Javadoc

- **4.1.x** package Javadoc lists `AuditingEventListener` and does not list the newer auditing entity callbacks seen in modern versions.
- **4.4/5.x/6.x** package Javadoc lists `AuditingEntityCallback` and `ReactiveAuditingEntityCallback`.
- In **6.1.0** Javadoc, `AuditingEntityCallback` implements **both** `BeforeConvertCallback<Object>` and `AfterConvertCallback<Object>`, along with `Ordered`.

This last detail is crucial: **do not assume auditing is “just a BeforeConvertCallback” across all versions**. When writing a callback that depends on timestamps, actor, or version, check the implementation and test the ordering on your exact dependency.

### 14.2. Enabling auditing in modern versions

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing
public class CouchbaseAuditingConfig {
}
```

The entity can use:

```java
import java.time.Instant;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;

@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant updatedAt;

@Version
private long version;
```

These fields are additions to your actual entity, not a standalone Java class. When `@CreatedBy` and `@LastModifiedBy` are desired, configure an `AuditorAware<T>` or reactive auditor source matching your setup.

In Couchbase, `@Version` enables reliable new/existing entity detection for auditing in cases where the ID is assigned before saving. `@Version` carries CAS semantics; **do not** increment it manually like a counter.

### 14.3. Auditor must not come from an arbitrary request field

If the auditor is resolved from the security context, use only the authenticated principal. Do not assign `createdBy` from `request.getUserId()` without verification. In reactive applications, the principal is typically propagated via security/Reactor context; you cannot assume an arbitrary `ThreadLocal` remains valid across thread hops.

Auditing timestamps do not replace an audit trail, outbox, or CDC when every business change must be recorded.

## 15. Why @Query and direct Java SDK do not share the same lifecycle

Boundary table:

| Access path | Which mapping/callbacks should you expect? |
| --- | --- |
| `repository.save(entity)` | Passes through Spring Data entity mapping and supported imperative callbacks. |
| `CouchbaseTemplate.upsertById(Entity.class)...one(entity)` | Passes through Spring Data entity mapping; verify exact hooks in your current version. |
| `repository.findById(id)` | Materializes entity; `AfterConvertCallback` can participate. |
| SQL++ finder returning full entity | Can materialize entity via converter; verify with actual query. |
| SQL++ returning DTO/projection | Do not assume all entity callbacks run identically to full entities. |
| `ReactiveCouchbaseRepository.save(entity)` | Passes through the corresponding reactive callback chain when the publisher is consumed. |
| `Couchbase Java SDK collection.upsert(id, json)` | **Does not automatically run** Spring Data entity callbacks/auditing. |
| `Cluster.query("UPDATE ...")` | **Does not automatically invoke** individual Spring Data callbacks for each SQL++-modified document. |
| Import, ETL, XDCR, or server-side expiry | Not part of a running Spring application's lifecycle. |

When an import job bypasses callbacks, the design should not rely on callbacks to enforce security invariants. Critical invariants (tenant permissions, required data validity) must be validated across all ingestion paths or via a shared architecture in the business layer.

### Query finders and type metadata

Spring Data may use entity type-discriminator metadata in generated SQL++. If a fixture was created via the SDK without the metadata the converter expects, a finder might miss the document even though KV `findById` reads the key. Check **keyspace, final query, index, type discriminator, and consistency** before concluding a callback stopped working.

## 16. Workflow for upgrading legacy callbacks/listeners to modern APIs

Suppose an application is on Spring Data Couchbase 4.1 and migrating to a newer line.

### Step 1: lock the version and inventory active hooks

Search for classes implementing or extending:

```text
BeforeConvertCallback
AfterConvertCallback
ReactiveBeforeConvertCallback
ReactiveAfterConvertCallback
AbstractCouchbaseEventListener
AuditingEventListener
AuditingEntityCallback
```

For each hook, record: phase, domain type, side effects, return type, dependency version, and the API invoking that hook.

### Step 2: check each interface signature

In particular, `AfterConvertCallback` changed its document parameter type name between 4.1 and 4.4+ Javadoc. If the IDE reports `Method does not override method from its superclass`, do not remove `@Override` to “work around” the error; fix the signature to match the interface version on your classpath.

### Step 3: review auditing and ordering

If you previously used an event listener to mutate entities, consider migrating to the corresponding `EntityCallback` when supported by your version. If adding a new auditing callback, do not assume callback ordering remained unchanged. Write integration tests verifying actual values written to Couchbase.

### Step 4: separate imperative and reactive

If moving to reactive, write the corresponding reactive callbacks. Never call `block()` inside a hook or use a mutable singleton to hold “current entity”, “current tenant”, or “current principal”.

### Step 5: verify against an independent oracle

Read JSON directly with the Couchbase SDK to confirm pre-convert callbacks truly alter the stored document. Read back via Spring Data to confirm post-convert callbacks only modify the materialized entity. Test both CAS error paths and direct SDK bypasses if relevant.

### Step 6: release only when negative tests pass

Test cases where callback beans are not scanned, APIs use the wrong hook, repositories scan a different configuration, and query finders lack type metadata. These tests often catch issues missed by unit tests calling callbacks manually.

## 17. Unit testing callbacks

Testing a pure callback without needing a cluster:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class NormalizeOrderCallbackTest {

    private final NormalizeOrderCallback callback =
        new NormalizeOrderCallback();

    @Test
    void trimsAndUppercasesStatus() {
        OrderDocument order =
            new OrderDocument("order::1", " confirmed ");

        OrderDocument result =
            callback.onBeforeConvert(order, "orders");

        assertEquals("CONFIRMED", result.getStatus());
    }
}
```

This test proves the normalization logic is **correct**, but does not prove the bean is invoked by Spring Data Couchbase. To verify wiring, write an integration test through the repository/Template.

## 18. Integration tests verifying a callback ran

A solid test needs **two distinct oracles**:

1. Write command via Spring Data.
2. Document inspection via the Java SDK in the exact `bucket.scope.collection`.

Example test skeleton:

```java
import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderLifecycleIT {

    @Autowired
    OrderRepository orderRepository;

    @Autowired
    Cluster sdk;

    @Test
    void callbackMustChangeStoredStatus() {
        String id = "it::order::" +
            java.util.UUID.randomUUID();

        orderRepository.save(
            new OrderDocument(id, " confirmed ")
        );

        var json = sdk.bucket("shop")
            .scope("commerce")
            .collection("orders")
            .get(id)
            .contentAsObject();

        assertEquals("CONFIRMED",
            json.getString("status"));
    }
}
```

This is a **method skeleton** requiring a test context, real bucket/scope/collection, and a prepared `Cluster` bean. The snippet does not run on its own merely because of `@Test`. You also need to account for `@Version` type and insert/update semantics on the entity in your version.

### Testing after-convert

```java
var loaded = orderRepository.findById(id).orElseThrow();

org.junit.jupiter.api.Assertions.assertEquals(
    id + " / CONFIRMED",
    loaded.getDisplayLabel()
);
```

With `@Transient`, also check via SDK that `displayLabel` is absent in JSON. If you read via SDK and construct `OrderDocument` manually, the callback is not triggered automatically.

### Testing event listeners

You can create a test recorder capturing received events. However, when the event multicaster is async, use proper synchronization/await mechanisms and avoid asserting an absolute order between events and callbacks where the framework does not guarantee one.

If a listener is used for metrics, testing event counts only reflects **observed events**, not necessarily completed business transactions.

### Reactive testing

Use `StepVerifier` to subscribe and assert callbacks:

```java
StepVerifier.create(
    reactiveOrderRepository
        .findById(id)
)
.assertNext(order -> {
    org.junit.jupiter.api.Assertions.assertNotNull(
        order.getDisplayLabel()
    );
})
.verifyComplete();
```

In real tests, prepare fixtures and corresponding reactive callback beans. An unsubscribed `Mono` does not prove either the read or the callback executed.

## 19. Reading logs accurately when a hook “doesn't run”

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `Cannot resolve BeforeSaveCallback` | Copied an interface from Commons/another store example; Couchbase does not expose that API. | Check the package summary for your exact Couchbase version. |
| `onAfterConvert(...) does not override` | Mismatch between `Document` and `CouchbaseDocument` or wrong parameter count. | Open the Javadoc of the resolved JAR and fix signature/imports. |
| Callback does not run at runtime even though unit test passes | Bean not scanned, Template wiring lacks callbacks, or API bypasses pipeline. | Inspect Spring context and test real save/find calls. |
| Callback runs sync, does not run reactive | Only synchronous callback was registered. | Implement `ReactiveBeforeConvertCallback`/`ReactiveAfterConvertCallback`. |
| Event listener mutates entity but JSON does not change | Async event multicaster or mutation occurs out of expected order. | Move logic to an entity-returning callback. |
| One callback overwrites a field set by another callback | `@Order`, auditing, or another callback type. | Check `Ordered` and test ordering on your exact dependency. |
| `@CreatedDate` stays empty | Auditing disabled/wrong context, entity state misdetected, or mapping bypassed. | Check `@EnableCouchbaseAuditing`, `@Version`, auditing callback. |
| Direct SDK upsert produces no listener logs | Bypasses Spring Data. | Place validation/audit at ingestion layer or use Spring Data APIs. |
| SQL++ UPDATE alters JSON but callback does not run | DML statement executes on the server. | Do not expect callbacks to run per document. |
| Data returned from SQL++ lacks displayLabel | Projection skips full entity materialization. | Inspect return type, SELECT query, and converter. |
| `findById` sees new doc, SQL++ finder does not | Index/scan consistency lag or different filter, not necessarily a callback error. | Check KV, SQL++, and index readiness. |
| “After save” event runs twice | Retries, multiple publisher subscriptions, or duplicate listener registration. | Inspect execution flow, idempotency, and bean graph. |
| Tenant field modified by callback itself | Wrong security boundary: callbacks do not replace authorization. | Authorize before DB; do not rely on collection name to trust users. |

## 20. Ten self-check questions

**Question 1.** Why use `BeforeConvertCallback` instead of `BeforeConvertEvent` to normalize `status` before writing?

**Answer:** A callback returns the entity for the framework to continue using at a defined checkpoint, whereas event listeners can be dispatched asynchronously and have no entity-returning contract.

**Question 2.** In Couchbase 6.1.0, what document type does `AfterConvertCallback` accept?

**Answer:** `org.springframework.data.couchbase.core.mapping.CouchbaseDocument`; always verify the exact signature against your project version's Javadoc.

**Question 3.** A Spring Data Commons example uses `BeforeSaveCallback`. Can you import that interface from the Couchbase 6.1.0 package?

**Answer:** No, the referenced current Couchbase package does not list that interface. There is `BeforeSaveEvent`, which is a different type (**event**).

**Question 4.** Can `@Order` be used to control callbacks in the same phase?

**Answer:** Yes, per Spring's ordering mechanism. However, account for auditing callbacks and test actual ordering rather than relying on class names.

**Question 5.** A job calls `collection.upsert(id, JsonObject)`. Will Spring Data's `AfterSaveEvent` run automatically?

**Answer:** No. Direct Couchbase SDK calls bypass the Spring Data pipeline.

**Question 6.** Why do reactive callbacks return `Mono<OrderDocument>`?

**Answer:** The reactive interface requires `Publisher<T>`, and `Mono<T>` is a compatible publisher.

**Question 7.** Does creating `Mono<OrderDocument> m = reactiveRepository.findById(id)` without subscribing prove `ReactiveAfterConvertCallback` ran?

**Answer:** No. A subscriber is required, such as `StepVerifier`.

**Question 8.** Does `AuditingEntityCallback` in Javadoc 6.1.0 implement only `BeforeConvertCallback` or also `AfterConvertCallback`?

**Answer:** Both, along with `Ordered`. This is why checking the specific version's API is essential.

**Question 9.** Does `AfterSaveEvent` guarantee an email is sent exactly once right after a mutation?

**Answer:** No. Email is an external side effect outside Couchbase; an idempotency/outbox pattern or another reliable mechanism is needed.

**Question 10.** How do you verify a normalization callback actually changed the JSON in the right collection?

**Answer:** Write the entity through Spring Data, then read the JSON directly with the SDK in the **exact `bucket.scope.collection`**; do not just save and find back through the same repository.

## 21. Checklist when copying or upgrading callbacks

- [ ] Identified the resolved `spring-data-couchbase` version from Maven/Gradle.
- [ ] Opened the package summary/Javadoc of the **same version**, not just `current`.
- [ ] Distinguished the `@Document` annotation, `CouchbaseDocument` type, and legacy `Document` type in old Javadoc.
- [ ] Verified the callback interface actually exists in the Couchbase module.
- [ ] Verified the `onBeforeConvert/onAfterConvert` signature and parameter count.
- [ ] Used `@Override` so the compiler catches API mismatches.
- [ ] Registered the callback bean in the context actually used by the repository/Template.
- [ ] Identified imperative vs. reactive and used the matching callback.
- [ ] Accounted for `@Order`/`Ordered` alongside auditing callbacks.
- [ ] Separated entity-mutating logic from events used for observation.
- [ ] Ensured callbacks do not contain side effects requiring exactly-once execution.
- [ ] Confirmed direct SDK, SQL++ bulk, ETL, and expiry can bypass the lifecycle.
- [ ] Tested with an SDK oracle for actual persisted JSON and tested entity materialization on read.
- [ ] Tested at least one error path (CAS conflict, permissions, or validation).
- [ ] Verified callbacks are not used in place of authorization/tenant scoping.

## Takeaways

**There is no single immutable “lifecycle API” across all Spring Data Couchbase versions.** Mapping events are Spring notifications; EntityCallbacks are entity-returning hooks integrated at checkpoints. Modern Couchbase APIs provide `BeforeConvertCallback`, `AfterConvertCallback`, and two reactive variants; Couchbase's mapping event package **does not automatically include** every callback illustrated in Spring Data Commons or other modules.

When upgrading, start from **resolved dependency → exact-version Javadoc → imports/signatures → bean registration → integration tests**, paying close attention to `Document`/`CouchbaseDocument` changes and auditing callbacks. Avoid using async events to mutate required entity state, avoid using callbacks as transactions/outboxes, and remember that Java SDK calls or SQL++ DML outside Spring Data do not trigger these hooks.

## References

1. [Spring Data Couchbase 6.1.0 — Mapping Event Package](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/package-summary.html): list of modern mapping event, callback, and auditing classes/interfaces.
2. [Spring Data Couchbase 4.1.15 — Mapping Event Package](https://docs.spring.io/spring-data/couchbase/docs/4.1.x/api/org/springframework/data/couchbase/core/mapping/event/package-summary.html): comparison with older version interfaces.
3. [Spring Data Couchbase 4.4.16 — Mapping Event Package](https://docs.spring.io/spring-data/couchbase/docs/4.4.16/api/org/springframework/data/couchbase/core/mapping/event/package-summary.html): four sync/reactive callbacks and auditing callbacks.
4. [Spring Data Couchbase 4.1.15 — AfterConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/4.1.x/api/org/springframework/data/couchbase/core/mapping/event/AfterConvertCallback.html): legacy signature using `Document` parameter.
5. [Spring Data Couchbase 4.4.16 — AfterConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/4.4.16/api/org/springframework/data/couchbase/core/mapping/event/AfterConvertCallback.html): signature using `CouchbaseDocument`.
6. [Spring Data Couchbase 6.1.0 — BeforeConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/BeforeConvertCallback.html): `T onBeforeConvert(T, String)`.
7. [Spring Data Couchbase 6.1.0 — AfterConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/AfterConvertCallback.html): `T onAfterConvert(T, CouchbaseDocument, String)`.
8. [Spring Data Couchbase 6.1.0 — AbstractCouchbaseEventListener Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/AbstractCouchbaseEventListener.html): event listener signatures and `Object` delete parameters.
9. [Spring Data Couchbase 6.1.0 — AuditingEntityCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/AuditingEntityCallback.html): implements both pre- and post-convert callbacks, `Ordered`.
10. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): distinguishing callbacks and application events, ordering, bean registration, synchronous/reactive APIs.
11. [Spring Data Couchbase — MappingCouchbaseConverter Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): converter entity materialization and callback integration.

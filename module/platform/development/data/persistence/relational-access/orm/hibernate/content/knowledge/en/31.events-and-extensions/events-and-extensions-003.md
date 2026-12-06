# Integrator and How to Register Extension Components

Hibernate ORM does not merely map Java classes to relational tables. It also allows libraries and applications to **extend behavior at startup** through a Service Provider Interface (SPI) system. An important SPI is `org.hibernate.integrator.spi.Integrator`.

`Integrator` allows a module to hook its components into the `SessionFactory` creation process, especially **registering Hibernate event listeners**. Those listeners can observe or intervene in events related to loading, persisting, updating, deleting, flushing, and persistent collections. This is how integration modules can participate in Hibernate's runtime without forcing every entity or service to call them directly.

A distinction to make right from the start:

> **Integrator is a bootstrap hook, not a per-entity callback.** When Hibernate builds a `SessionFactory`, it invokes `integrate(...)` on discovered Integrators. The Integrator registers listeners; Hibernate then calls those listeners when events occur.

~~~text
Java application / extension library
                |
                v
Hibernate bootstrap + Metadata
                |
                v
Build SessionFactory
                |
                +── Integrator.integrate(...)
                |        |
                |        +── EventListenerRegistry
                |                 |
                |                 +── Register PostInsertEventListener
                |                 +── Register PreUpdateEventListener
                |
                v
SessionFactory ready
                |
                v
Application persist/update/delete/load
                |
                v
Hibernate event listener invoked
                |
                v
Close SessionFactory
                |
                v
Integrator.disintegrate(...) / cleanup
~~~

This lesson belongs to the **Events and Extensions** chapter in the *Data Persistence Relational Access ORM Hibernate* module. We will build a complete example, compare registration approaches via **Java ServiceLoader**, **BootstrapServiceRegistryBuilder**, **JPA IntegratorProvider**, and **Spring Boot HibernatePropertiesCustomizer**, and then explain listener ordering, duplicate registration, lifecycle, transactions, cross-version compatibility, and how to choose the appropriate SPI.

The examples target Hibernate ORM **6.6 and 7.2**, using `jakarta.persistence`. `Integrator` is a Hibernate-specific API, not a portable Jakarta Persistence API. For Hibernate 5.x or newer major versions, check the Javadocs for the exact version.

## 1. Why Do Applications Need to Extend Hibernate?

A small application can log inside a service:

~~~java
@Transactional
public void createProduct(CreateProductCommand command) {
    Product product =
        new Product(command.sku(), command.name());

    entityManager.persist(product);

    log.info("Create product requested: {}", product.getSku());
}
~~~

If only one service needs logging, an Integrator is unnecessary. However, an auditing/metrics library may want to observe multiple entities across many places, or a reusable module may want to participate in Hibernate automatically when added to the classpath. Repeating logic in every service is unsuitable then.

An extension module can:

1. Write a listener conforming to a Hibernate event contract.
2. Write an Integrator to register the listener for the right `EventType`.
3. Make Hibernate discover the Integrator at bootstrap.
4. Let Hibernate invoke the listener for subsequent events.
5. Clean up module-owned resources when the factory closes.

This mechanism reduces coupling between domain code and a technical plugin, though it carries risks if the listener performs heavy side effects inside a transaction.

## 2. Distinguishing Integrator, Event Listener, and Entity Callback

| Component | Execution Timing | Responsibility |
| --- | --- | --- |
| `Integrator.integrate(...)` | While `SessionFactory` is initializing | Register/participate in integration |
| `PostInsertEventListener.onPostInsert(...)` | When Hibernate has executed entity INSERT in the corresponding flow | Observe an insert event |
| `PreUpdateEventListener.onPreUpdate(...)` | Before the corresponding update operation | Observe or veto per contract |
| JPA `@PostPersist` | Entity lifecycle per Jakarta Persistence | Callback attached to JPA entity/listener |
| `Integrator.disintegrate(...)` | When the factory closes, per version contract | Clean up integration resources |
| Spring `ApplicationEvent` listener | When the application publishes a Spring event | Not inherently tied to Hibernate SPI |

An Integrator may be invoked **once when building a SessionFactory**, whereas a listener registered by it may receive millions of events over the factory's lifetime.

Do not write per-entity business logic inside `integrate(...)`. At this time, the factory is **not yet fully initialized**, and Hibernate Javadocs warn that it is in a fragile state susceptible to inappropriate calls.

## 3. Important Hibernate APIs/SPIs

| Type | Package | Role |
| --- | --- | --- |
| `Integrator` | `org.hibernate.integrator.spi` | Integration lifecycle |
| `Metadata` | `org.hibernate.boot` | Mapping model built during bootstrap |
| `BootstrapContext` | `org.hibernate.boot.spi` | Bootstrap context/config/services |
| `SessionFactoryImplementor` | `org.hibernate.engine.spi` | Factory contract at the SPI layer |
| `SessionFactoryServiceRegistry` | `org.hibernate.service.spi` | Registry bound to the factory |
| `EventListenerRegistry` | `org.hibernate.event.service.spi` | Manages event listener groups |
| `EventType` | `org.hibernate.event.spi` | Identifies each event group |
| `PostInsertEventListener` | `org.hibernate.event.spi` | Contract to receive post-insert events |
| `IntegratorProvider` | `org.hibernate.jpa.boot.spi` | Supplies Integrators during JPA bootstrap |
| `BootstrapServiceRegistryBuilder` | `org.hibernate.boot.registry` | Builds bootstrap registry with manual Integrators |

Most of these classes belong to the SPI, not APIs that should appear throughout business services/repositories.

## 4. `Integrator` Contract in Hibernate 6.6

Main signature:

~~~java
public interface Integrator {

    default void integrate(
            Metadata metadata,
            BootstrapContext bootstrapContext,
            SessionFactoryImplementor sessionFactory) {
        // Register integration.
    }

    void disintegrate(
            SessionFactoryImplementor sessionFactory,
            SessionFactoryServiceRegistry serviceRegistry);
}
~~~

This is a simplified version to understand the contract, not a full copy of Hibernate source.

In Hibernate 6.6 there is also an older overload:

~~~java
integrate(
    Metadata metadata,
    SessionFactoryImplementor sessionFactory,
    SessionFactoryServiceRegistry serviceRegistry
)
~~~

This overload has been marked **deprecated**; use the signature with `BootstrapContext` in modern 6.x code.

Hibernate 7.2 still has `integrate(Metadata, BootstrapContext, SessionFactoryImplementor)`, while `disintegrate(...)` is declared `default` according to 7.2 Javadocs. To make the shutdown hook easy to recognize, examples will override both.

### What Is `Metadata` Used For?

It holds the mapping metadata compiled by Hibernate, such as information about entities and collections. It is not where individual database rows or entity instances belonging to a transaction live.

### What Is `BootstrapContext` Used For?

It provides components present during bootstrap. The Hibernate 6.6 User Guide shows retrieving the registry:

~~~java
EventListenerRegistry registry =
    bootstrapContext.getServiceRegistry()
                    .getService(EventListenerRegistry.class);
~~~

Another approach usable across versions is retrieving it from the factory service registry:

~~~java
EventListenerRegistry registry =
    sessionFactory.getServiceRegistry()
                  .getService(EventListenerRegistry.class);
~~~

In Hibernate 7.x there is a convenience method:

~~~java
EventListenerRegistry registry =
    sessionFactory.getEventListenerRegistry();
~~~

Do not assume `getEventListenerRegistry()` exists in older Hibernate 6.x versions; this is something to check when upgrading.

## 5. Bootstrap Lifecycle: Why Not Open a Session Inside Integrator?

A conceptual order:

~~~mermaid
flowchart TD
    A["ClassLoader / application bootstrap"] --> B["BootstrapServiceRegistry"]
    B --> C["StandardServiceRegistry"]
    C --> D["Build Metadata"]
    D --> E["Create SessionFactory"]
    E --> F["Integrator.integrate"]
    F --> G["Register event listeners"]
    G --> H["SessionFactory ready"]
    H --> I["Runtime Session events"]
    I --> J["SessionFactory.close"]
    J --> K["Integrator.disintegrate"]
~~~

At the moment of `integrate`, Hibernate is midway through building the `SessionFactory`. Do not call:

~~~java
@Override
public void integrate(
        Metadata metadata,
        BootstrapContext context,
        SessionFactoryImplementor factory) {

    // Wrong timing:
    // factory.openSession().createQuery(...).getResultList();
    // factory.openSession().persist(...);
}
~~~

Doing so can hit unready internal services or trigger reentrant bootstrap.

An Integrator should **register listeners and integration metadata**, not execute queries or business transactions.

## 6. Running Use Case: Observing `Product` INSERT Events

Suppose there is an entity:

~~~java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    protected Product() {
    }

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
~~~

Goal: produce a **technical log** when Hibernate completes the SQL INSERT operation for `Product`.

What to avoid: treating this log as a permanently committed business event. The transaction can still roll back after the INSERT.

## 7. Creating `PostInsertEventListener`

Listener:

~~~java
package com.example.catalog.extension;

import com.example.catalog.domain.Product;
import org.hibernate.event.spi.PostInsertEvent;
import org.hibernate.event.spi.PostInsertEventListener;
import org.hibernate.persister.entity.EntityPersister;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class ProductInsertListener
        implements PostInsertEventListener {

    private static final Logger LOG =
        LoggerFactory.getLogger(ProductInsertListener.class);

    @Override
    public void onPostInsert(PostInsertEvent event) {
        if (!(event.getEntity() instanceof Product product)) {
            return;
        }

        LOG.debug(
            "Hibernate INSERT for Product id={}, sku={}",
            event.getId(),
            product.getSku()
        );
    }

    @Override
    public boolean requiresPostCommitHandling(
            EntityPersister persister) {
        return false;
    }
}
~~~

Explanation:

- `onPostInsert` handles a Hibernate event related to INSERT.
- `event.getEntity()` allows checking the entity type.
- `event.getId()` is the identifier in the event.
- `requiresPostCommitHandling(...)` relates to whether Hibernate needs to register an after-transaction hook. For a listener logging at INSERT, use `false`.
- Implementing the last method explicitly keeps the code clear across Hibernate versions that differ in abstract/default methods.

**Logging at `POST_INSERT` is not proof of commit.**

## 8. Creating `CatalogIntegrator`

The Integrator will attach the listener to the event registry:

~~~java
package com.example.catalog.extension;

import org.hibernate.boot.Metadata;
import org.hibernate.boot.spi.BootstrapContext;
import org.hibernate.engine.spi.SessionFactoryImplementor;
import org.hibernate.event.service.spi.EventListenerRegistry;
import org.hibernate.event.spi.EventType;
import org.hibernate.integrator.spi.Integrator;
import org.hibernate.service.spi.SessionFactoryServiceRegistry;

public final class CatalogIntegrator implements Integrator {

    @Override
    public void integrate(
            Metadata metadata,
            BootstrapContext bootstrapContext,
            SessionFactoryImplementor sessionFactory) {

        EventListenerRegistry registry =
            sessionFactory.getServiceRegistry()
                          .getService(EventListenerRegistry.class);

        registry.appendListeners(
            EventType.POST_INSERT,
            new ProductInsertListener()
        );
    }

    @Override
    public void disintegrate(
            SessionFactoryImplementor sessionFactory,
            SessionFactoryServiceRegistry serviceRegistry) {
        // No integration-owned resource to close.
    }
}
~~~

The code uses `SessionFactoryImplementor.getServiceRegistry()` and `EventListenerRegistry` instead of convenience methods present only in certain versions.

`appendListeners(...)` appends the listener to the end of the event group. However, Hibernate must **know about this Integrator** at bootstrap for `integrate(...)` to be invoked.

Below are the registration mechanisms.

## 9. Option 1 — Automatic Registration with Java `ServiceLoader`

This is the approach recommended by Hibernate Javadocs so an integration library can be discovered from the classpath.

Structure:

~~~text
src/main/java/
  com/example/catalog/extension/
    CatalogIntegrator.java
    ProductInsertListener.java

src/main/resources/
  META-INF/
    services/
      org.hibernate.integrator.spi.Integrator
~~~

File content:

~~~text
com.example.catalog.extension.CatalogIntegrator
~~~

**Conditions:**

1. File named exactly `org.hibernate.integrator.spi.Integrator`, with no `.txt` extension.
2. Resource resides in `META-INF/services` on the runtime JAR/classpath.
3. Content is the fully qualified provider class name, one provider per line.
4. Class is concrete, loadable, and has a no-argument constructor suitable for `ServiceLoader`.
5. Classpath has a compatible Hibernate version.
6. Hibernate `ClassLoaderService` sees the resource and class.
7. No packaging/shading errors dropping the service descriptor.

When the app starts and builds `SessionFactory`, Hibernate discovers the provider via Java `ServiceLoader` and invokes `integrate(...)`.

### Why Is Writing the Class Alone Not Enough?

Merely having:

~~~java
public class CatalogIntegrator implements Integrator {
    // ...
}
~~~

does not cause Hibernate to scan every class on the classpath for Integrators. Either a descriptor or another registration mechanism is required.

### Spring `@Component` Alone Is Also Insufficient

~~~java
@Component
public class CatalogIntegrator implements Integrator {
    // ...
}
~~~

Spring may instantiate the bean, but Hibernate does not by default pull all beans implementing `Integrator` from the `ApplicationContext`. `ServiceLoader` and Spring bean scanning are two separate discovery systems.

## 10. ServiceLoader in Library JARs and Shading Issues

A reusable JAR:

~~~text
catalog-hibernate-extension.jar
  com/example/catalog/extension/CatalogIntegrator.class
  com/example/catalog/extension/ProductInsertListener.class
  META-INF/services/org.hibernate.integrator.spi.Integrator
~~~

When an application adds the JAR, the Integrator can be auto-discovered if Hibernate's classloader sees it.

A problem when building executable/fat/uber JARs is **multiple dependencies having service descriptors with the same name**. If a shading plugin overwrites one resource with another, the library's provider entries can be lost.

Check:

- Does the final artifact contain `META-INF/services/org.hibernate.integrator.spi.Integrator`?
- Does the file contain the right FQCN?
- Does the shading plugin merge `ServiceLoader` files?
- Did package relocation happen without rewriting the service descriptor?
- Are there duplicate classes/providers on the classpath?

A library working fine in an IDE does not guarantee `ServiceLoader` is packaged properly in a fat JAR. Runtime integration tests should run against the actual artifact.

## 11. Option 2 — `BootstrapServiceRegistryBuilder.applyIntegrator`

If the application **builds a native SessionFactory manually**, an Integrator instance can be registered directly:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.BootstrapServiceRegistry;
import org.hibernate.boot.registry.BootstrapServiceRegistryBuilder;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

BootstrapServiceRegistry bootstrapRegistry =
    new BootstrapServiceRegistryBuilder()
        .applyIntegrator(new CatalogIntegrator())
        .build();

StandardServiceRegistry standardRegistry =
    new StandardServiceRegistryBuilder(bootstrapRegistry)
        .configure("hibernate.cfg.xml")
        .build();

try {
    try (SessionFactory sessionFactory =
             new MetadataSources(standardRegistry)
                 .addAnnotatedClass(Product.class)
                 .buildMetadata()
                 .buildSessionFactory()) {

        // Use SessionFactory with the registered listener.
    }
} finally {
    StandardServiceRegistryBuilder.destroy(standardRegistry);
}
~~~

The example assumes `hibernate.cfg.xml` and the database are fully configured.

Use this approach when:

- Bootstrapping native Hibernate directly (without Spring).
- Wanting to pass specific dependencies into the Integrator constructor.
- Wanting to toggle extensions in tests or via runtime config.
- Wanting to build a factory with an explicitly specified set of Integrators.

### Note on Method Name

Hibernate 6.x/7.x uses `applyIntegrator(Integrator)` on `BootstrapServiceRegistryBuilder`. Older Hibernate docs may mention `with(Integrator)`; use the exact API of your target version.

Registration must occur **before building SessionFactory**. Once a factory is active, adding an Integrator to another builder has no retroactive effect on the existing factory.

## 12. Option 3 — JPA `IntegratorProvider`

When an application uses Hibernate as its JPA provider, a Hibernate property allows supplying a list of Integrators:

~~~text
hibernate.integrator_provider
~~~

Example:

~~~java
import java.util.List;
import java.util.Map;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import org.hibernate.jpa.boot.spi.IntegratorProvider;
import org.hibernate.jpa.boot.spi.JpaSettings;

Map<String, Object> properties = Map.of(
    JpaSettings.INTEGRATOR_PROVIDER,
    (IntegratorProvider) () ->
        List.of(new CatalogIntegrator())
);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "catalogPersistenceUnit",
        properties
    );

try {
    // Use EntityManager.
} finally {
    emf.close();
}
~~~

`JpaSettings.INTEGRATOR_PROVIDER` is the constant for the `hibernate.integrator_provider` key on supported Hibernate versions. The provider contract returns `List<Integrator>`.

**This is a Hibernate-specific JPA bootstrap property**, not a standard Jakarta Persistence key. Providers other than Hibernate are not required to understand this property.

### Do Not Confuse Text and Instance

A string in `application.properties`:

~~~properties
hibernate.integrator_provider=com.example.CatalogIntegrator
~~~

is not guaranteed to automatically convert into an `IntegratorProvider` object. When a provider needs constructor dependencies or returns multiple integrators, supply the object through bootstrap properties/customizers.

## 13. Option 4 — Spring Boot `HibernatePropertiesCustomizer`

Spring Boot provides a hook to customize Hibernate vendor properties before the auto-configured `EntityManagerFactory` is created.

For **Spring Boot 3.x**:

~~~java
package com.example.catalog.config;

import java.util.List;
import org.hibernate.jpa.boot.spi.IntegratorProvider;
import org.hibernate.jpa.boot.spi.JpaSettings;
import org.springframework.boot.autoconfigure.orm.jpa.HibernatePropertiesCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CatalogHibernateConfiguration {

    @Bean
    HibernatePropertiesCustomizer integratorCustomizer() {
        return properties -> properties.put(
            JpaSettings.INTEGRATOR_PROVIDER,
            (IntegratorProvider) () ->
                List.of(new CatalogIntegrator())
        );
    }
}
~~~

Starting with **Spring Boot 4.x**, the package for `HibernatePropertiesCustomizer` moved due to modular auto-configuration:

~~~java
import org.springframework.boot.hibernate.autoconfigure.HibernatePropertiesCustomizer;
~~~

Do not mistakenly use the Boot 4 import in a Boot 3 project. Dependency versions and the Spring Boot BOM must be compatible with the Hibernate ORM version.

When there are multiple custom `EntityManagerFactory` beans, ensure the customizer applies to the right factory. Do not automatically assume every factory receives the same `IntegratorProvider`.

## 14. Passing Spring Dependencies into a Listener

An Integrator created by `ServiceLoader` typically needs a no-arg constructor, so it does not automatically receive Spring constructor injection.

If a listener needs a metrics service, the Integrator can be created in Java code and dependencies passed in:

~~~java
public interface AuditSink {
    void observed(String entityName, Object entityId);
}

public final class TechnicalInsertListener
        implements PostInsertEventListener {

    private final AuditSink sink;

    public TechnicalInsertListener(AuditSink sink) {
        this.sink = sink;
    }

    @Override
    public void onPostInsert(PostInsertEvent event) {
        sink.observed(
            event.getPersister().getEntityName(),
            event.getId()
        );
    }

    @Override
    public boolean requiresPostCommitHandling(
            EntityPersister persister) {
        return false;
    }
}
~~~

Integrator:

~~~java
public final class AuditIntegrator implements Integrator {

    private final AuditSink sink;

    public AuditIntegrator(AuditSink sink) {
        this.sink = sink;
    }

    @Override
    public void integrate(
            Metadata metadata,
            BootstrapContext context,
            SessionFactoryImplementor factory) {

        EventListenerRegistry registry =
            factory.getServiceRegistry()
                   .getService(EventListenerRegistry.class);

        registry.appendListeners(
            EventType.POST_INSERT,
            new TechnicalInsertListener(sink)
        );
    }

    @Override
    public void disintegrate(
            SessionFactoryImplementor factory,
            SessionFactoryServiceRegistry registry) {
    }
}
~~~

Spring:

~~~java
@Bean
HibernatePropertiesCustomizer auditIntegratorCustomizer(
        AuditSink sink) {

    return properties -> properties.put(
        JpaSettings.INTEGRATOR_PROVIDER,
        (IntegratorProvider) () ->
            List.of(new AuditIntegrator(sink))
    );
}
~~~

Here `AuditSink` must be thread-safe if the listener is shared across multiple Sessions. If it sends HTTP/messages outside the DB, transaction rollback and exactly-once/durable delivery issues must also be handled; see later sections.

### Why Avoid a Static `ApplicationContextHolder`?

An Integrator calling:

~~~java
ApplicationContextHolder.getBean(AuditSink.class)
~~~

during bootstrap creates coupling to Spring global state, increases initialization-order error risks, and makes testing or using the plugin in non-Spring apps difficult. Constructor injection from the provider object is usually much cleaner.

## 15. Three Registration Methods in `EventListenerRegistry`

`EventListenerRegistry` manages event groups by `EventType`.

~~~java
EventListenerRegistry registry =
    factory.getServiceRegistry()
           .getService(EventListenerRegistry.class);
~~~

Operations:

~~~java
registry.appendListeners(
    EventType.POST_INSERT,
    new ProductInsertListener()
);

registry.prependListeners(
    EventType.PRE_UPDATE,
    new CustomPreUpdateListener()
);

registry.setListeners(
    EventType.PERSIST,
    new CompletePersistReplacementListener()
);
~~~

Classes other than `ProductInsertListener` in the snippet above are **placeholders for implementations conforming to the respective listener interfaces**. The three statements are separate illustrations and should not be copied simultaneously.

| API | Effect | When to Use |
| --- | --- | --- |
| `appendListeners(type, ...)` | Appends to end of listener group | Observing/registering additional behavior |
| `prependListeners(type, ...)` | Prepends to front of listener group | Specific ordering requirement |
| `setListeners(type, ...)` | Replaces the entire group | Extremely rare; must know full default contract |
| `addDuplicationStrategy(...)` | Handles duplicate listener registrations | Multiple registration sources |

**Prefer `append`/`prepend` over `setListeners`** if only adding a listener. Replacing existing listeners can drop default handlers essential for Hibernate to function.

## 16. Why Is `setListeners` Dangerous?

Hibernate default event listeners implement or support core logic:

- Entity state transitions.
- Persist, merge, delete, and cascades.
- Flush/action queue.
- Loading and session bookkeeping.
- JPA callbacks.
- Interceptor invocation at the right points.
- Integrations of certain Hibernate modules.

Example of what not to do just for logging:

~~~java
registry.setListeners(
    EventType.PERSIST,
    new MyLoggingPersistListener()
);
~~~

If `MyLoggingPersistListener` does not reproduce default behavior, persist/cascade or other callbacks can break.

Instead, use a listener on an appropriate event:

~~~java
registry.appendListeners(
    EventType.POST_INSERT,
    new ProductInsertListener()
);
~~~

Use `setListeners` only when **actively replacing the original implementation** and understanding the entire contract of the target Hibernate version. Even subclassing/delegating to a default listener must be tested and is not automatically guaranteed to preserve all side effects.

## 17. Duplicate Registration and Duplication Strategy

It can happen that:

~~~text
META-INF/services
    -> CatalogIntegrator
         -> ProductInsertListener

Spring IntegratorProvider
    -> CatalogIntegrator
         -> ProductInsertListener
~~~

If two integration paths are used together, a single INSERT may trigger the listener twice or cause a duplicate registration error depending on `EventListenerRegistry` strategy.

Hibernate supports adding a `DuplicationStrategy`:

~~~java
registry.addDuplicationStrategy(
    new CustomDuplicationStrategy()
);
~~~

`CustomDuplicationStrategy` is an implementation of `org.hibernate.event.service.spi.DuplicationStrategy`. It defines what constitutes a duplicate listener and chooses how to handle it (error, keep original, or replace original per contract).

Not every app needs a custom strategy. Usually the simplest solution is **registering an Integrator via exactly one path**. If a plugin system needs multiple paths, establish an explicit duplicate policy.

### Do Not Use a JVM-Wide Static Flag

Anti-pattern:

~~~java
private static boolean registered;

@Override
public void integrate(...) {
    if (registered) {
        return;
    }
    registered = true;
}
~~~

A single JVM can have multiple `SessionFactory` instances. A static flag can cause the second factory **not to have listeners registered**; there is also a race condition if multiple factories bootstrap concurrently.

Listener registration is scoped to the **factory/registry**, not a global boolean.

## 18. Listener Ordering and Independent Modules

If an event group has:

~~~text
EventType.POST_INSERT
    DefaultListener
    MetricsListener
    AuditListener
~~~

execution order can affect results when listeners depend on one another. `appendListeners` adds at the end, `prependListeners` adds at the front.

However, do not build business rules relying on the discovery order of **multiple independent Integrators from different JARs** without a guaranteed contract.

If `AuditListener` must run before `MetricsListener`, you can:

- Register both in explicit order from one Integrator.
- Create a coordinating composite listener.
- Avoid critical dependencies between two independent plugins.
- Test against the actual version/classpath.
- Avoid having two listeners mutate entity state inconsistently.

Whether a listener sits at the front or end of a group also affects whether it observes state before or after the default handler. Choose the exact `EventType` and timing.

## 19. Commonly Used `EventType`s

| `EventType` | General Meaning |
| --- | --- |
| `PERSIST` | Handles entity persist request |
| `MERGE` | Handles merging entity state |
| `DELETE` | Handles delete request |
| `LOAD` | Handles entity load |
| `PRE_INSERT` | Before SQL INSERT |
| `POST_INSERT` | After SQL INSERT |
| `PRE_UPDATE` | Before SQL UPDATE |
| `POST_UPDATE` | After SQL UPDATE |
| `PRE_DELETE` | Before SQL DELETE |
| `POST_DELETE` | After SQL DELETE |
| `POST_LOAD` | Entity loaded |
| `FLUSH` | Flush processing |
| `AUTO_FLUSH` | Auto-flush decision/processing |
| `PRE_COLLECTION_UPDATE` | Before collection update |
| `POST_COLLECTION_UPDATE` | After collection update |
| `POST_COLLECTION_RECREATE` | After collection creation |
| `POST_COLLECTION_REMOVE` | After collection removal |

Not every Hibernate event corresponds one-to-one with a public `Session` method. A `persist` call may lead to an INSERT later at flush; cascading can also generate additional operations.

Collection events can be important when auditing `ManyToMany` membership, because link changes do not necessarily emit entity `POST_UPDATE` on either side.

## 20. Veto Semantics of `PreInsertEventListener`

An example:

~~~java
import org.hibernate.event.spi.PreInsertEvent;
import org.hibernate.event.spi.PreInsertEventListener;

public final class ProductInsertGuard
        implements PreInsertEventListener {

    @Override
    public boolean onPreInsert(PreInsertEvent event) {
        if (!(event.getEntity() instanceof Product product)) {
            return false;
        }

        if (product.getSku() == null
                || product.getSku().isBlank()) {
            return true;  // veto
        }

        return false;     // do not veto
    }
}
~~~

Can be registered:

~~~java
registry.prependListeners(
    EventType.PRE_INSERT,
    new ProductInsertGuard()
);
~~~

**`true` in `onPreInsert` means veto the INSERT.** Do not confuse it with a boolean meaning "validation passed."

Note: Low-level Hibernate vetoing does not replace service/domain validation or Jakarta Bean Validation. If business logic requires a clear error for users, a validation exception is usually more appropriate than silently vetoing a database operation.

## 21. `POST_INSERT` Is Not After Commit

Simple flow:

~~~text
transaction.begin()
    |
    v
session.persist(product)
    |
    v
flush() / SQL INSERT
    |
    v
POST_INSERT listener
    |
    +── technical log or metric
    |
    v
transaction.commit() or rollback()
~~~

Example:

~~~java
Transaction tx = session.beginTransaction();

Product product = new Product("P-001", "Notebook");
session.persist(product);
session.flush();

tx.rollback();
~~~

The listener may have logged that the SQL INSERT executed, yet the transaction rollback means the row does not exist afterward. With an `IDENTITY` generator, some INSERTs may happen early to obtain the generated ID.

**Do not use a `POST_INSERT` callback as a business event meaning "saved successfully and committed."** Those are two different moments.

## 22. Post-Commit Listeners and Delivery Limits

Hibernate provides post-commit event contracts like `PostCommitInsertEventListener` on supported versions.

Yet even for a callback running after commit:

- If the process dies right after DB commit but before the callback, the message may never be sent.
- If the message is sent and the client misses the acknowledgment, retrying can create duplicates.
- Network errors or broker outages can cause delivery failure.
- There is no automatic cross-system exactly-once guarantee.

For durable events, use a **transactional outbox** or an appropriate transaction/CDC system:

~~~text
Business transaction
    |
    +── INSERT/UPDATE domain rows
    |
    +── INSERT outbox event row
    |
    v
Database COMMIT
    |
    v
Outbox relay/CDC
    |
    v
Message broker
    |
    v
Idempotent consumer
~~~

An Integrator can support instrumentation, but it does not automatically turn Hibernate `POST_INSERT` into a durable event bus.

## 23. Listener Concurrency and Thread-Safety

A listener attached to a factory can be called by multiple Sessions/threads. Because Hibernate `Session` is not thread-safe, listeners must also avoid holding `Session`/entity references across requests.

Anti-pattern:

~~~java
public final class BadListener implements PostInsertEventListener {
    private long count;

    @Override
    public void onPostInsert(PostInsertEvent event) {
        count++; // Race condition.
    }

    @Override
    public boolean requiresPostCommitHandling(
            EntityPersister persister) {
        return false;
    }
}
~~~

Use `LongAdder` or a thread-safe metrics backend if counting events:

~~~java
private final LongAdder count = new LongAdder();

@Override
public void onPostInsert(PostInsertEvent event) {
    count.increment();
}
~~~

Note that this counter counts **`POST_INSERT` events**, not necessarily committed rows after transaction rollbacks.

Do not store `event.getEntity()` objects in a static list/global cache, as it can retain large object graphs and leak data across tenants/requests.

## 24. Avoiding Reentrant Operations in Hibernate Listeners

A listener may run while Hibernate is flushing the action queue. Do not arbitrarily do:

~~~java
@Override
public void onPostInsert(PostInsertEvent event) {
    // Risk:
    // event.getSession().persist(new AuditRecord(...));
    // event.getSession().flush();
}
~~~

These actions can cause:

- Reentrant flush.
- Recursive event calls.
- Action queue modification while being iterated.
- Unexpected cascades.
- Inconsistent session state.
- Prolonged transactions or deadlocks.

If entity auditing is needed, consider Hibernate Envers. If durable domain events are needed, consider service + outbox rather than writing JDBC/network calls inside callbacks.

If state really must be mutated under a pre-event contract, you must understand Hibernate's state array/entity state synchronization, versioning, and listener chain for that exact version.

## 25. Do Bulk Mutations and Native SQL Emit Entity Events?

A bulk HQL statement:

~~~java
int updated = session.createMutationQuery(
    "update Product p " +
    "set p.name = :name " +
    "where p.id = :id"
)
.setParameter("name", "Changed")
.setParameter("id", 42L)
.executeUpdate();
~~~

does not go through entity-by-entity dirty checking like loading `Product`, setting a field, and flushing. Thus **do not assume the `POST_UPDATE` listener runs for each `Product`**.

Native SQL and direct JDBC likewise do not automatically trigger corresponding Hibernate entity lifecycle callbacks.

If the business requirement is to audit **all data changes in the database**, add database audit triggers, CDC, or control all writers, not just Hibernate listeners.

Collection changes also have their own event types, and do not necessarily emit entity updates for all linked entities.

## 26. Integrator vs. JPA `@EntityListeners`

If only simple operations on an entity are needed:

~~~java
@Entity
@EntityListeners(ProductLifecycleListener.class)
public class Product {
    // ...
}
~~~

~~~java
public class ProductLifecycleListener {

    @PrePersist
    public void beforePersist(Product product) {
        // JPA callback.
    }

    @PostPersist
    public void afterPersist(Product product) {
        // JPA callback.
    }
}
~~~

**JPA callbacks** have advantages:

- Portable across JPA providers.
- Easy to attach to specific entities/hierarchies.
- No `ServiceLoader` or `Integrator` needed.
- Suitable for simple normalization/validation.

**Hibernate Integrator/event listeners** are more suitable when:

- An extension needs to operate at the `SessionFactory` level.
- Writing a reusable library decoupled from entity annotations.
- Hibernate-specific event metadata is needed.
- Collection events, listener ordering, or registry access is needed.
- Registering across multiple event types at once.

Do not use low-level SPI just because you can; choose the simplest abstraction that satisfies the use case.

## 27. Integrator vs. `Interceptor`

Hibernate `org.hibernate.Interceptor` provides a set of callbacks related to Session/entity events.

| Criterion | `Integrator` | `Interceptor` | Hibernate Event Listener |
| --- | --- | --- | --- |
| Primary role | Register integration at bootstrap | Hook Session/ORM activity | Handle a specific event type |
| Primary timing | `SessionFactory` construction | Runtime | Runtime |
| Plugin registration | Yes | Not its primary role | Registered by plugin/registry |
| Event data | Metadata/registry | Interceptor callback arguments | Event-specific objects |
| Portable JPA | No | No | No |

If an `Interceptor` hook already meets the need, an `Integrator` may be unnecessary. If multiple listener groups or a self-registering plugin are needed, `Integrator` is the right mechanism.

## 28. Integrator vs. `ServiceContributor` and `TypeContributor`

Hibernate has multiple extension points for **different bootstrap stages**:

| Need | Mechanism to Consider |
| --- | --- |
| Register event listeners at factory startup | `Integrator` |
| Add a service to the registry | `ServiceContributor` / appropriate service initiator |
| Register custom Java/JDBC types | `TypeContributor` |
| Register SQL/HQL functions | `FunctionContributor` |
| Contribute mappings before metadata completion | `AdditionalMappingContributor` or boot mapping SPI |
| Register short-name strategy | `StrategyRegistrationProvider` |
| Handle entity callbacks per JPA | `@EntityListeners` |
| Cross-system communication after commit | Transactional outbox/message relay |

**`Integrator` is not a hook to alter all metadata after it has been compiled.** If the metadata builder needs to see a type/function/mapping, register it at the appropriate earlier stage.

Do not use `Integrator.integrate` to execute DDL, add columns, or replace a migration tool.

## 29. Registries in Hibernate

Conceptually:

~~~text
BootstrapServiceRegistry
  - ClassLoaderService
  - Integrator discovery
  - Strategy selection
          |
          v
StandardServiceRegistry
  - Infrastructure services
  - JDBC services
          |
          v
Metadata / mappings
          |
          v
SessionFactoryServiceRegistry
  - Services attached to SessionFactory
  - EventListenerRegistry
          |
          v
Runtime SessionFactory
~~~

This is a conceptual organizational diagram. Specific service placement may differ by Hibernate version.

Architectural implications:

- Some services must exist **before** metadata building.
- Some components only make sense once `SessionFactory` is created.
- `Integrator` is called while the factory is initializing, not immediately when the application JVM launches.
- Runtime listeners are held by the factory's registry, not by each `EntityManager` independently.

## 30. `disintegrate` and Cleanup

If an Integrator owns its own resources, use the shutdown hook:

~~~java
public final class MetricsIntegrator implements Integrator {

    private MetricsCollector collector;

    @Override
    public void integrate(
            Metadata metadata,
            BootstrapContext context,
            SessionFactoryImplementor factory) {

        collector = new MetricsCollector();

        factory.getServiceRegistry()
               .getService(EventListenerRegistry.class)
               .appendListeners(
                   EventType.POST_INSERT,
                   new MetricsInsertListener(collector)
               );
    }

    @Override
    public void disintegrate(
            SessionFactoryImplementor factory,
            SessionFactoryServiceRegistry registry) {

        if (collector != null) {
            collector.close();
            collector = null;
        }
    }
}
~~~

`MetricsCollector`/`MetricsInsertListener` are illustrative application-defined classes.

**Ownership matters:** if the collector is injected from Spring and shared elsewhere, the Integrator must not close it on its own. If one Integrator instance is shared across multiple factories, a single `collector` field can confuse lifecycles; design per-factory state or avoid mutable state.

Do not retain `SessionFactory` in a static map forever without a cleanup mechanism.

## 31. Integrating Multiple SessionFactories

An application can have:

~~~text
Catalog SessionFactory
  -> Catalog Integrator
  -> Registry A

Reporting SessionFactory
  -> Reporting Integrator
  -> Registry B
~~~

Each factory needs its own listeners. A global `registered` flag can prevent the second factory from being registered.

Furthermore:

- JPA `IntegratorProvider` may need to be applied separately to each factory.
- Spring customizers do not necessarily apply to manually created factories outside auto-config.
- Event listener instances can be invoked concurrently on multiple threads.
- Do not assume shutting down factory A may close a shared service still used by factory B.

Registration and cleanup must be bound to the **exact lifecycle**.

## 32. Toggling Extensions via Configuration

Spring Boot 3.x example using an app-defined configuration object:

~~~java
@Configuration(proxyBeanMethods = false)
public class HibernateExtensionConfiguration {

    @Bean
    HibernatePropertiesCustomizer integratorCustomizer(
            ExtensionSettings settings) {

        return properties -> {
            if (!settings.enabled()) {
                return;
            }

            properties.put(
                JpaSettings.INTEGRATOR_PROVIDER,
                (IntegratorProvider) () ->
                    List.of(new CatalogIntegrator())
            );
        };
    }
}
~~~

`ExtensionSettings` is an illustrative application type. Choosing Integrators happens **before `SessionFactory` is built**; you cannot use the same customizer to toggle a running factory's listeners between requests.

If a runtime feature toggle is needed, the listener can read a thread-safe feature flag, while handling consistency, performance, and business semantics. Do not mutate `EventListenerRegistry` after bootstrap while Sessions are using it.

### Multiple Customizers Writing the Same Key

If two modules both do:

~~~java
properties.put(
    JpaSettings.INTEGRATOR_PROVIDER,
    provider
);
~~~

the map value can be overwritten rather than merged automatically. A complex application should have an aggregator:

~~~java
List<Integrator> integrators = List.of(
    new CatalogIntegrator(),
    new MetricsIntegrator()
);

properties.put(
    JpaSettings.INTEGRATOR_PROVIDER,
    (IntegratorProvider) () -> integrators
);
~~~

`MetricsIntegrator` is an illustrative class. This is clearer than two beans writing the same property key and relying on ordering.

## 33. Classloading and JPMS

`ServiceLoader` discovery depends on classloader visibility.

Environments can vary:

- Java classpath.
- Spring Boot executable JAR.
- Application server modules.
- OSGi.
- Java Platform Module System.
- Custom plugin classloaders.

On the traditional classpath, the `META-INF/services/...` descriptor is common. With explicit Java modules, you may need `provides ... with ...` in `module-info.java`:

~~~java
module com.example.catalog.extension {
    requires org.hibernate.orm.core;

    provides org.hibernate.integrator.spi.Integrator
        with com.example.catalog.extension.CatalogIntegrator;
}
~~~

Exact module names must be confirmed against the Hibernate artifact/version. This snippet illustrates the JPMS `provides` principle, not a universal JPMS config for every app.

If `ServiceLoader` fails to find a provider, check module path/classpath, resource packaging, no-arg constructor, FQCN, and provider visibility.

## 34. Hibernate 5.x, 6.x, and 7.x Do Not Have Identical SPIs

| Aspect | Hibernate 5.x | Hibernate 6.6 | Hibernate 7.2 |
| --- | --- | --- | --- |
| Integrator lifecycle | Yes | Yes | Yes |
| Newer signature with `BootstrapContext` | Depends on minor/version | Yes | Yes |
| Old overload taking service registry | Common in older releases | Deprecated | May change/be removed |
| `sessionFactory.getEventListenerRegistry()` | Not by default | Not an equivalent 7.x method | Yes |
| `disintegrate` abstract/default | Depends on version | Abstract | Default |
| `ServiceLoader` discovery | Yes | Recommended | Recommended |
| Registry/event SPI | Version-specific | 6.x | 7.x |

Do not port Hibernate 5.x code to 7.x merely by changing `javax.persistence` to `jakarta.persistence`. `Integrator`, event contracts, and bootstrap service registries also changed.

An extension library should explicitly state the tested Hibernate version range.

## 35. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `integrate` does not run | Provider not registered | Check `ServiceLoader`, bootstrap builder, or `IntegratorProvider` |
| `@Component` present, but Hibernate does not see it | Spring bean scanning differs from Hibernate SPI discovery | Provide `HibernatePropertiesCustomizer` |
| `ServiceConfigurationError` | Wrong FQCN, class unloadable, missing ctor | Check `META-INF/services` and classpath |
| Works in IDE, fails in packaged JAR | Service descriptors lost during shading | Merge/rewrite service files |
| 5.x code fails to compile on 6.x | Signature deprecated/removed | Check Javadocs |
| `getEventListenerRegistry()` missing | Using convenience API on older version | Retrieve registry from service registry |
| Listener not called on persist | Not flushed yet, wrong `EventType`, or bulk/native SQL | Check lifecycle |
| Event logged twice | Duplicate Provider/Integrator registration | Single primary path or duplication strategy |
| Spring dependency is null | `ServiceLoader` has no DI | Pass dependency via `IntegratorProvider` |
| Persist/merge/cascade broken | `setListeners` wiped default handlers | Switch to append/prepend and test |
| Message sent yet DB rolled back | `POST_INSERT` is not after-commit | Outbox/transaction-aware design |
| `POST_UPDATE` not running for bulk HQL | Bulk mutation bypasses entity callbacks | Audit via another path |
| Listener calling flush causes error | Reentrant event handling | Avoid mutating/flushing inside listeners |
| Fails only on second factory | Static `registered` flag | Registration scoped per factory |
| Memory leak on restart | Retaining `SessionFactory`/listener/classloader reference | Cleanup/`disintegrate` |
| Multiple threads corrupt counter | Non-thread-safe mutable listener state | `Atomic`/`LongAdder` or metrics backend |
| Query in Integrator fails startup | Factory not initialized yet | Only register inside `integrate` |
| Listener network call too slow | Blocking I/O inside transaction event | Outbox/async relay |

## 36. Extension Point Selection Workflow

~~~mermaid
flowchart TD
    A["Need to extend Hibernate"] --> B{"Just service business code?"}
    B -- "Yes" --> C["Use service/domain"]
    B -- "No" --> D{"Are JPA lifecycle callbacks enough?"}
    D -- "Yes" --> E["@PrePersist / @PostUpdate / EntityListeners"]
    D -- "No" --> F{"Need type, function, mapping before metadata?"}
    F -- "Yes" --> G["TypeContributor / FunctionContributor / mapping SPI"]
    F -- "No" --> H{"Need custom service registry?"}
    H -- "Yes" --> I["ServiceContributor or service initiator"]
    H -- "No" --> J{"Need Hibernate event listener?"}
    J -- "Yes" --> K["Listener + Integrator"]
    J -- "No" --> L["Consider Interceptor/other API"]
    K --> M{"Bootstrap method?"}
    M --> N["ServiceLoader"]
    M --> O["JPA IntegratorProvider / Spring"]
    M --> P["BootstrapServiceRegistryBuilder"]
    N --> Q["Test lifecycle/duplicate/transaction"]
    O --> Q
    P --> Q
~~~

## 37. Scenario Exercises

**Exercise 1.** Is `integrate(...)` invoked on every INSERT?

**Answer:** No. It is invoked during `SessionFactory` bootstrap; the `onPostInsert` listener is what gets invoked on insert events.

**Exercise 2.** Which file lets `ServiceLoader` find the Integrator?

**Answer:** `META-INF/services/org.hibernate.integrator.spi.Integrator` containing the FQCN of the implementation.

**Exercise 3.** Is placing `@Component` on `CatalogIntegrator` alone enough?

**Answer:** No. It must be registered with Hibernate, e.g., via `ServiceLoader` or `IntegratorProvider`.

**Exercise 4.** Which method does native Hibernate bootstrap use?

**Answer:** `BootstrapServiceRegistryBuilder.applyIntegrator(integrator)` before building the factory.

**Exercise 5.** What is the JPA bootstrap property for passing a list of Integrators?

**Answer:** `hibernate.integrator_provider`, taking an `IntegratorProvider` compatible with the Hibernate version.

**Exercise 6.** Which customizer import does Spring Boot 3 use?

**Answer:** `org.springframework.boot.autoconfigure.orm.jpa.HibernatePropertiesCustomizer`. With Boot 4, the package moved to `org.springframework.boot.hibernate.autoconfigure`.

**Exercise 7.** To add a logging listener, choose `appendListeners` or `setListeners`?

**Answer:** Typically `appendListeners`; `setListeners` can drop default listeners.

**Exercise 8.** What happens if the same Integrator is registered via both `ServiceLoader` and a Spring provider?

**Answer:** Risk of duplicate listeners; pick one primary path or an explicit duplication policy.

**Exercise 9.** `POST_INSERT` ran, then rollback occurred. Could an audit log still exist?

**Answer:** Yes. The event occurs before commit, so the log does not prove the row committed.

**Exercise 10.** What does `PreInsertEventListener.onPreInsert` returning `true` mean?

**Answer:** Veto the insert, not validation passed.

**Exercise 11.** Should Kafka messages be sent from `PostInsertEventListener` if durable delivery is needed?

**Answer:** No; use a transactional outbox/relay and idempotent consumers.

**Exercise 12.** Does a bulk HQL update emit `POST_UPDATE` per entity?

**Answer:** Not by default. Bulk mutations bypass the entity-by-entity lifecycle.

**Exercise 13.** Is a static boolean `registered` good when the app has multiple factories?

**Answer:** No, because each factory has its own registry.

**Exercise 14.** If a custom SQL function must be registered before metadata compilation, use `Integrator`?

**Answer:** Use `FunctionContributor` or an appropriate boot extension instead of waiting for `integrate`.

**Exercise 15.** Is it safe to open a `Session` inside `integrate` to query application metadata?

**Answer:** No; the factory is not fully initialized yet. Use boot metadata/registries and only register components.

**Exercise 16.** Is a listener incrementing a shared `long count++` safe?

**Answer:** Not when multiple threads invoke it; use a thread-safe counter and name the metric accurately for event semantics.

**Exercise 17.** Why can a listener break Hibernate `persist`?

**Answer:** If `setListeners` replaces the default group, core handlers are removed, altering state transitions/cascades/callbacks.

**Exercise 18.** When closing a factory, should the Integrator close an injected Spring singleton?

**Answer:** No. Only close resources owned by the integration itself; shared dependencies are managed by their own owner.

## 38. Implementation Checklist

Before writing:

- Determine whether the use case needs Hibernate SPI or just a service/JPA callback.
- Choose the right `EventType` and point in time (before SQL, after SQL, after commit).
- Identify entity/collection events and bulk/native SQL exclusions.
- Check callback side effects on transaction rollback.
- Avoid network I/O or reentrant flushing.

When creating the listener:

- Implement the exact listener contract for your Hibernate version.
- Keep the listener thread-safe and concise.
- Do not store managed entities/`Session` references globally.
- Avoid mutating business data without understanding state arrays/action queues.
- Do not use callbacks as a message broker replacement.

When creating the Integrator:

- Use the appropriate `integrate` signature.
- Do not open a `Session`/query during bootstrap.
- Obtain `EventListenerRegistry` properly.
- Prefer `appendListeners`/`prependListeners`.
- Define duplicate behavior.
- Clean up owned resources in `disintegrate` when needed.

When registering:

- Pick one primary mechanism: `ServiceLoader`, native builder, JPA provider, or Spring customizer.
- Verify descriptors and fat JAR resource merging.
- Verify the Spring Boot major package.
- If multiple `EntityManagerFactory` beans exist, configure the provider for the right factory.
- Do not use a static global guard with the wrong scope.

When releasing:

- Test against supported Hibernate versions and the registration path in the real artifact.
- Verify default persist/merge/cascade behavior still works.
- Verify duplicate registration and multi-factory lifecycle.
- Test rollback, concurrency, and external side effects.
- Observe logs/metrics while avoiding leaking sensitive data.

## 39. Summary

**`Integrator` is the SPI integration point when Hibernate builds a `SessionFactory`.** It is not an entity callback and not a place to execute business logic inside a transaction.

Key takeaways:

1. `integrate(Metadata, BootstrapContext, SessionFactoryImplementor)` is used to register integrations, typically via `EventListenerRegistry`.
2. Hibernate 6.6 and 7.2 have minor differences in APIs/overloads; check the exact Javadocs.
3. `appendListeners` adds a listener; `setListeners` replaces the group and can break default persistence behavior.
4. `ServiceLoader` discovery relies on `META-INF/services/org.hibernate.integrator.spi.Integrator`.
5. Native bootstrap has `BootstrapServiceRegistryBuilder.applyIntegrator`.
6. JPA Hibernate bootstrap has `hibernate.integrator_provider` and `IntegratorProvider`.
7. Spring Boot has `HibernatePropertiesCustomizer`, with different packages between Boot 3 and Boot 4.
8. A listener must be thread-safe and have clear lifecycle/transaction semantics.
9. `POST_INSERT` does not equal `COMMIT`, and bulk HQL/native SQL do not go through all entity event hooks.
10. Avoid duplicate registration, static global flags, and side effects that are hard to roll back.
11. If custom types/functions/services/mappings are needed, choose the right stage's extension SPI instead of using `Integrator` for everything.
12. For durable notifications, use an appropriate outbox/relay; `Integrator` does not provide delivery guarantees by itself.

A solid design clarifies **which stage needs extension, which events must be observed, who owns resources, and how the app behaves when transactions roll back or multiple `SessionFactory` instances coexist**. Once those questions are answered, `Integrator` allows packaging flexible Hibernate extensions while preserving core ORM mechanisms.

## References

- [Hibernate ORM 6.6 — Integrator Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/integrator/spi/Integrator.html)
- [Hibernate ORM 7.2 — Integrator Javadocs](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/integrator/spi/Integrator.html)
- [Hibernate ORM 6.6 User Guide — Event listeners](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.2 User Guide — Event listeners](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
- [Hibernate ORM 6.6 — EventListenerRegistry](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/event/service/spi/EventListenerRegistry.html)
- [Hibernate ORM 7.2 — PostInsertEventListener](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/event/spi/PostInsertEventListener.html)
- [Hibernate ORM 6.6 — IntegratorProvider](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/jpa/boot/spi/IntegratorProvider.html)
- [Hibernate ORM Integration Guide](https://docs.hibernate.org/orm/7.2/integrationguide/html_single/)
- [Spring Boot 3.5 — HibernatePropertiesCustomizer](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/orm/jpa/HibernatePropertiesCustomizer.html)
- [Spring Boot 4 — HibernatePropertiesCustomizer](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/hibernate/autoconfigure/HibernatePropertiesCustomizer.html)

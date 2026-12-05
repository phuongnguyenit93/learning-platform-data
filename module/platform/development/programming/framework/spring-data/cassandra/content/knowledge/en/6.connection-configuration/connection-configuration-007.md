# Entity scanning scope and repository activation

In **Spring Data Cassandra**, configuring connectivity to Apache Cassandra only solves half the problem: the application must also discover the right **entities** to map and **repositories** to register as Spring beans. When source code is split across multiple packages or modules, connectivity may work fine while a service still reports a missing repository, or entities fall outside the scope configured for the mapping subsystem.

Therefore, before adding `@Repository`, `@EntityScan`, or `@EnableCassandraRepositories`, you need to understand three distinct mechanisms: Spring component scanning, entity scanning scope, and Spring Data repository activation. The goal of this lesson in the **Connection Configuration** chapter is to configure these three mechanisms with the right scope, recognize when Spring Boot handles them automatically, and diagnose accurately when the application fails to register beans as expected.

## 1. Three scanning scopes that are often confused

| Mechanism | Target discovered | Common controller | Result |
| --- | --- | --- | --- |
| **Component scan** | Classes annotated with `@Component`, `@Service`, `@Configuration`, and matching Spring stereotypes | `@SpringBootApplication` / `@ComponentScan` | Creates ordinary Spring beans, e.g., `AuditService` |
| **Entity scan** | Cassandra-mapped types, typically annotated with `@Table`, along with key and column metadata | Boot package conventions, `@EntityScan`, or mapping context config | Identifies entities for `CassandraMappingContext` to manage metadata |
| **Repository scan** | Spring Data Cassandra repository interfaces | Boot auto-configuration or `@EnableCassandraRepositories` | Registers repository beans via the Spring Data repository factory |

**These three scopes do not substitute for one another.** Putting `@Table` on a class does not turn it into an injectable Spring component. Putting `@Service` on a service does not cause Spring Data to discover a repository outside its scan scope. And discovering an entity does not automatically register its corresponding `CassandraRepository` bean.

```mermaid
flowchart TB
    APP["Spring Boot application"] --> CS["Component scan"]
    APP --> AC["Spring Data Cassandra configuration"]
    CS --> SVC["Service beans"]
    AC --> ES["Entity scan / CassandraMappingContext"]
    AC --> RS["Repository scan / Repository factory"]
    ES --> META["Table, primary key, column metadata"]
    RS --> REPO["Repository proxy beans"]
    SVC --> REPO
    REPO --> OPS["CassandraOperations / CassandraTemplate"]
    META --> OPS
    OPS --> SESSION["CqlSession / Java Driver"]
    SESSION --> DB[("Apache Cassandra")]
```

The diagram shows that repositories use the configured mapping and connectivity to execute entity operations. For specialized CQL queries, services can also use `CassandraTemplate`, `CqlTemplate`, or `CqlSession`, though those alternatives do not fix a package-scanning issue for a repository the application expects.

## 2. The simple case: Spring Boot auto-configuration

In an application using Spring Boot with the appropriate Spring Data Cassandra dependency, auto-configuration normally creates components such as `CqlSession`, `CassandraTemplate`, and repository infrastructure when the required conditions are met. If the startup class sits in the **shared root package**, the project normally does not need extra `@EntityScan` or `@EnableCassandraRepositories` just to access entities and repositories under the same package tree.

Example:

```text
com.example.audit
├── AuditApplication.java
├── service
│   └── AuditService.java
└── cassandra
    ├── model
    │   └── AuditEvent.java
    └── repository
        └── AuditEventRepository.java
```

```java
package com.example.audit;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AuditApplication {
    public static void main(String[] args) {
        SpringApplication.run(AuditApplication.class, args);
    }
}
```

With this layout, subpackages such as `com.example.audit.service` lie within default component-scan scope. Spring Boot also tracks the **auto-configuration base package**, allowing data auto-configuration to locate repositories and entities.

An example connection configuration for **Spring Boot 3.x**:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: audit
```

These are illustrative values: keyspace `audit` must exist, `local-datacenter` must match the cluster's data center, and addresses/credentials must fit the deployment environment. Older Spring Boot versions may use the `spring.data.cassandra.*` property group; always verify against **your project's actual version**. Valid connectivity is only a prerequisite: the application must also register the right mappings and repositories.

**Using Spring Boot does not require manually adding `@EnableCassandraRepositories`.** If Boot already discovers the repositories automatically, adding manual declarations without a clear need can complicate configuration. Explicit declarations become useful when packages sit outside the default scope or when using custom configuration.

## 3. Distinguishing an entity from a Spring bean

Suppose a system reads events by ID. Illustrative Cassandra table:

```sql
CREATE TABLE audit_events_by_id (
    event_id   uuid PRIMARY KEY,
    tenant_id  text,
    event_type text
);
```

Corresponding entity:

```java
package com.example.audit.cassandra.model;

import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("audit_events_by_id")
public class AuditEvent {
    @PrimaryKey("event_id")
    private UUID eventId;

    @Column("tenant_id")
    private String tenantId;

    @Column("event_type")
    private String eventType;

    public AuditEvent() {}

    public AuditEvent(UUID eventId, String tenantId, String eventType) {
        this.eventId = eventId;
        this.tenantId = tenantId;
        this.eventType = eventType;
    }

    public UUID getEventId() { return eventId; }
    public String getTenantId() { return tenantId; }
    public String getEventType() { return eventType; }
}
```

This is a **data object**, not a singleton bean to inject with `@Autowired AuditEvent`. `@Table`, `@PrimaryKey`, and `@Column` provide metadata for Spring Data Cassandra to map Cassandra rows to Java objects.

Repository:

```java
package com.example.audit.cassandra.repository;

import java.util.UUID;
import com.example.audit.cassandra.model.AuditEvent;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface AuditEventRepository
        extends CassandraRepository<AuditEvent, UUID> {
}
```

`CassandraRepository<AuditEvent, UUID>` declares the entity type and ID type matching `event_id uuid PRIMARY KEY`. When the repository package is within activation scope, Spring Data creates a **proxy bean** implementing operations such as `save`, `findById`, and `deleteById`. You do not need to write an `AuditEventRepositoryImpl` class for default CRUD, nor do you need `@Repository` on this interface just for the factory to detect it.

Service using the repository via constructor injection:

```java
package com.example.audit.service;

import java.util.Optional;
import java.util.UUID;
import com.example.audit.cassandra.model.AuditEvent;
import com.example.audit.cassandra.repository.AuditEventRepository;
import org.springframework.stereotype.Service;

@Service
public class AuditService {
    private final AuditEventRepository repository;

    public AuditService(AuditEventRepository repository) {
        this.repository = repository;
    }

    public Optional<AuditEvent> findById(UUID eventId) {
        return repository.findById(eventId);
    }
}
```

The example uses `event_id` as the partition key to focus on scanning configuration. In a multi-tenant system, the service must also enforce access control, or use a table whose key includes the tenant per the query contract. Entity scanning and repository activation **do not replace** designing partition keys, consistency, and paging properly for Apache Cassandra.

## 4. When entities and repositories live outside the root package

This is common when extracting shared code into a separate module:

```text
com.example.audit
├── AuditApplication.java
└── service
    └── AuditService.java

com.example.shared.cassandra
├── model
│   └── AuditEvent.java
└── repository
    └── AuditEventRepository.java
```

`AuditApplication` resides in `com.example.audit`, whereas the entity and repository reside in `com.example.shared.cassandra`, a **sibling package** rather than a subpackage of `com.example.audit`. Therefore, you cannot assume external components and repositories will be discovered automatically.

One explicit configuration approach with Spring Boot:

```java
package com.example.audit;

import com.example.shared.cassandra.model.AuditEvent;
import com.example.shared.cassandra.repository.AuditEventRepository;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.data.cassandra.repository.config.EnableCassandraRepositories;

@SpringBootApplication
@EntityScan(basePackageClasses = AuditEvent.class)
@EnableCassandraRepositories(
        basePackageClasses = AuditEventRepository.class)
public class AuditApplication {
    public static void main(String[] args) {
        SpringApplication.run(AuditApplication.class, args);
    }
}
```

The two annotations address two independent scopes:

- **`@EntityScan(basePackageClasses = AuditEvent.class)`** points Boot's data mapping configuration to the package containing entities. It does not register an `AuditEvent` instance as a Spring bean.
- **`@EnableCassandraRepositories(basePackageClasses = AuditEventRepository.class)`** directs the repository factory to scan the package containing the interface and its subpackages. It creates beans for matching repositories.

`basePackageClasses` uses **classes as package markers**, so when refactoring package names, the IDE and compiler help identify every reference that needs updating. This is generally less error-prone than string literals in `basePackages`.

In particular, notice that this example changes the package of `AuditEvent` and `AuditEventRepository` compared to section 3. If copying the example into a project, update the `package` declaration inside those files to match the new package layout. This configuration assumes `AuditService` still lives under `com.example.audit` and continues to be picked up by default component scanning.

### When there are multiple entity or repository packages

You can specify multiple marker classes:

```java
@EntityScan(basePackageClasses = {
        AuditEvent.class,
        ReportingEntity.class
})
@EnableCassandraRepositories(basePackageClasses = {
        AuditEventRepository.class,
        ReportingRepository.class
})
```

Here `ReportingEntity` and `ReportingRepository` are illustrative types in other packages. In multi-module projects, you can place a dedicated **marker class/interface** in each package to express scope more stably rather than coupling to an entity that might later be deleted.

Strings can also be used:

```java
@EntityScan(basePackages = "com.example.shared.cassandra.model")
@EnableCassandraRepositories(
        basePackages = "com.example.shared.cassandra.repository")
```

String packages are convenient for convention-based setups, though the compiler cannot verify package spelling. Scanning too broadly from a common parent package can pull in repositories from unrelated modules, causing unintended bean registration.

## 5. When is `@ComponentScan` needed?

In the example above, `AuditService` still belongs to `com.example.audit.service`, so component scan needs no adjustment. If a `@Service` or `@Configuration` is also placed in `com.example.shared.service`, configuring entities and repositories **will not make that service appear**.

When genuinely needed, you can expand component scan:

```java
@SpringBootApplication(scanBasePackages = {
        "com.example.audit",
        "com.example.shared.service"
})
```

However, `scanBasePackages` on `@SpringBootApplication` adjusts **component scan**—it is not a reliable substitute for `@EntityScan` or `@EnableCassandraRepositories`. Always configure the exact mechanism for the kind of bean you need to discover.

Do not add `@Component` to an entity to "fix" mapping errors. Each database row maps to its own data object, whereas Spring components normally have container-managed bean lifecycles.

## 6. Relationship with `CassandraMappingContext`, templates, and connectivity

Spring Data Cassandra layers operate along this general flow:

1. **Connection configuration** creates or provides a `CqlSession` via the Java Driver to communicate with the cluster.
2. **Mapping configuration** initializes `CassandraMappingContext` and converters with entity, primary key, column, and type conversion metadata.
3. **`CassandraTemplate`** provides entity-mapped and CQL operations through `CassandraOperations`.
4. **Repository factory** uses the appropriate components to generate proxies for `CassandraRepository` interfaces.
5. **Service beans** inject repositories and invoke use cases.

An important nuance: entity scan scope primarily determines **the set of entities initialized/registered upfront** for the mapping context. Spring Data can discover and map some types on demand when used via a template; hence, a missing entity scan **does not mean every mapping operation will necessarily fail**. Still, explicit configuration matters for upfront metadata registration, schema initialization, and integrations relying on known entity sets.

Conversely, if a repository interface **is not found by repository scanning**, the application will have no repository bean to inject—even if its `@Table` class could be mapped via a template.

| Symptom | Possible scope issue | First check |
| --- | --- | --- |
| Injecting `AuditEventRepository` fails with no bean found | Repository package out of scope or repository auto-config inactive | `@EnableCassandraRepositories`, interface package, dependencies, auto-config conditions |
| Injecting `AuditService` fails with no bean found | Component scan skips the service package | `@SpringBootApplication` location, `scanBasePackages`, `@Service` annotation |
| Repository exists, but mapping/schema behaves unexpectedly | Wrong entity package or key/column mapping annotations | `@EntityScan`, `@Table`, `@PrimaryKey`, converters, and schema config |
| Repository exists, but reads/writes fail with connection error | Wrong cluster, session, or keyspace | Contact points, local datacenter, credentials, network, keyspace |
| Repository bean exists, but CQL is rejected | Incompatible schema/partition key/access pattern | Actual CQL, partition key, clustering columns, consistency |

Connection errors and package-scanning errors can occur simultaneously, yet they are **independent root causes**. A `findById` call can still fail after Spring creates the right repository bean if the cluster is unreachable or the table does not exist.

## 7. Differences between synchronous and reactive repositories

Spring Data Cassandra offers two API styles:

- **Synchronous/imperative:** interfaces extending `CassandraRepository<Entity, Id>`, activated with `@EnableCassandraRepositories`.
- **Reactive:** interfaces extending `ReactiveCassandraRepository<Entity, Id>`, using `Mono`/`Flux` and activated with `@EnableReactiveCassandraRepositories`.

Reactive repository example:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveAuditEventRepository
        extends ReactiveCassandraRepository<AuditEvent, UUID> {
}
```

And configuration when explicit activation is needed:

```java
import org.springframework.data.cassandra.repository.config
        .EnableReactiveCassandraRepositories;

@EnableReactiveCassandraRepositories(
        basePackageClasses = ReactiveAuditEventRepository.class)
```

The second snippet shows the annotation placed on **a `@Configuration` class or application class**, not directly on the repository interface. When using reactive repositories, ensure reactive template/operations configuration and matching dependencies are present. Do not confuse `@EnableCassandraRepositories` with `@EnableReactiveCassandraRepositories`: they activate factories for two distinct repository types.

To avoid accidental registration in a project containing both styles, organize repository packages clearly and verify the auto-configuration behavior of **your Spring Boot version**. Only add reactive mode when your use case and processing chain are genuinely designed around reactive execution.

## 8. Configuring Spring Data Cassandra manually without Boot

In Spring Framework projects not using Boot auto-configuration, a configuration class extending `AbstractCassandraConfiguration` can define the keyspace, connection, and entity scope. Example of **the entity configuration method** in such a class:

```java
@Override
public String[] getEntityBasePackages() {
    return new String[] {
        "com.example.shared.cassandra.model"
    };
}
```

Combined with a `@Configuration` carrying:

```java
@EnableCassandraRepositories(
        basePackages = "com.example.shared.cassandra.repository")
```

Here you must also supply session/keyspace configuration and infrastructure beans matching your Spring Data version—these two snippets alone are not enough for a standalone runnable application. When using Spring Boot, prefer existing auto-configuration and add manual configuration only when you need direct control over those components.

**Do not confuse `getEntityBasePackages()` with repository packages.** The `AbstractCassandraConfiguration` method governs entity mapping; `@EnableCassandraRepositories` governs repository proxy registration.

## 9. Multiple data modules in the same application

An application may use Cassandra alongside JPA, MongoDB, or other Spring Data modules. When multiple repository factories coexist, distinguishing stores and interface scopes becomes even more critical.

Example of intentional package organization:

```text
com.example.persistence
├── cassandra
│   ├── model
│   └── repository
└── jpa
    ├── entity
    └── repository
```

Key considerations:

1. Use the right interface type—for example `CassandraRepository` for Cassandra, `JpaRepository` for JPA. Cassandra's `@Table` annotation is `org.springframework.data.cassandra.core.mapping.Table`, distinct from JPA annotations.
2. Scope `@EnableCassandraRepositories` to the Cassandra package; if using JPA, scope JPA repository scanning to its corresponding package. Avoid scanning a single broad package without reason.
3. Spring Boot's `@EntityScan` can affect entity scope for multiple Boot-supported Spring Data stores. In multi-store applications, verify entity scopes for **all relevant stores** rather than adding an `@EntityScan` pointing only to Cassandra and assuming other stores remain unchanged.
4. When using multiple Cassandra connections/keyspaces and templates, decide which repositories bind to which `CassandraOperations` bean per configuration. **Scanning an interface only registers the bean**; it does not automatically ensure every repository uses the right cluster or keyspace.
5. Overly broad scanning can trigger bean name collisions or load unintended repositories. Prefer narrow, explicit scopes and inspect startup errors rather than widening packages until errors disappear.

## 10. Startup diagnostics

When a service reports a missing repository bean, verify in a systematic order:

### Step 1: Is the repository actually registered?

```java
import org.springframework.context.ApplicationContext;

// context is provided by Spring at application startup.
boolean registered =
        context.getBeansOfType(AuditEventRepository.class).size() > 0;
```

This checks bean registration in `ApplicationContext`; **it does not test whether the cluster executes queries**. For a validly configured repository, this returns `true`. If `false`, recheck packages, dependencies, repository interface type, and auto-configuration conditions.

You can use an integration test with a Spring context, such as `@SpringBootTest`, to verify Spring injects the repository; such a test requires a suitable Cassandra environment or test instance if session startup requires a live connection. Do not write a test that merely reflects on `@EntityScan`; test a meaningful flow: build the context, resolve the bean, and perform a test read/write against the right schema.

### Step 2: Check root package and annotation placement

- Which package contains the `@SpringBootApplication` class?
- Does the repository interface lie under that package or a package specified by `@EnableCassandraRepositories`?
- Does the entity have `@Table`, `@PrimaryKey`, and belong to a configured entity package?
- Is `@EnableCassandraRepositories` placed on a **configuration class actually loaded by Spring**? Annotations on classes excluded from the Spring context have no effect.
- If using `basePackageClasses` marker classes, were any of those marker classes moved during refactoring?

### Step 3: Separate bean registration errors from CQL execution errors

| Timing and symptom | Common cause group | Target resolution |
| --- | --- | --- |
| Startup: no `AuditEventRepository` bean to inject | Wrong repository scan scope, missing dependency/auto-config | Inspect `@EnableCassandraRepositories` or Boot package layout |
| Startup: no service bean | Component scan or service config not loaded | Inspect `@SpringBootApplication`, `@Service`, `@Import` |
| Startup: duplicate repository beans | Overlapping scan ranges or conflicting auto/manual config | Narrow scope and designate a single source of truth |
| Mapping: ID not found or wrong column mapped | Entity annotations and key types mismatch CQL | Check mapping, converters, and Cassandra schema |
| Runtime: cannot connect to node | `CqlSession`, data center, network, authentication | Check connection configuration and cluster health |
| Runtime: query requires a different partition key | Unsuitable table design and CQL | Fix the query contract/key design, not scan scope |

**Do not use "add `@ComponentScan` across all of `com.example`" as a universal fix.** That may load extra services/configurations while still failing to activate the right repository factory—and may even introduce unwanted beans.

## 11. Pre-deployment configuration checklist

1. **Clear connection path:** Boot starter/dependencies, `CqlSession`, keyspace, and data center match the environment.
2. **Proper package separation:** distinguish services/configurations, `@Table` entities, and repository interfaces.
3. **Use defaults when sufficient:** if everything sits under Boot's root package and auto-configuration works, avoid mechanically adding scan annotations.
4. **Expand scope explicitly when needed:** `@EntityScan` for entities, `@EnableCassandraRepositories` for repositories, `@ComponentScan` for components.
5. **Prefer marker classes:** `basePackageClasses` is typically safer than `basePackages` strings during refactoring.
6. **Match imperative vs. reactive:** repository type, activation annotation, and operations must align.
7. **For multiple stores or keyspaces:** separate packages, factories, and templates to prevent misbinding.
8. **Verify context and real queries:** repository beans exist, mapping matches schema, and CQL uses proper partition keys, pagination, and consistency.
9. **Monitor startup logs:** logs around repository discovery, mapping context, and session creation catch misconfigurations early.

## 12. Self-check exercises

**Scenario A.** `AuditApplication` is in `com.acme.app`, `AuditService` is in `com.acme.app.service`, `AuditEvent` is in `com.acme.data.model`, and `AuditEventRepository` is in `com.acme.data.repo`. The service cannot inject the repository. Which annotations should you inspect?

**Hint:** `AuditService` is already covered by default component scanning. Check repository discovery and add `@EnableCassandraRepositories(basePackageClasses = AuditEventRepository.class)` if configuring outside default scan scope. Also verify entity scanning via `@EntityScan(basePackageClasses = AuditEvent.class)`, dependencies, and auto-configuration conditions.

**Scenario B.** A `@Table` class cannot be injected with `@Autowired`, yet a service needs to instantiate a new event to persist. Should you add `@Component` to the entity?

**Hint:** No. Instantiate data objects with a constructor and pass them to repository `save`. `@Table` supplies mapping metadata, not a singleton bean declaration.

**Scenario C.** The repository is registered in the context, yet `findByActorId(...)` fails because the query lacks a valid partition key. Can widening `@EntityScan` fix this?

**Hint:** No. Bean creation already succeeded; you need to adjust the schema or access pattern so the CQL query is valid and efficient on Cassandra.

## Conclusion

In Spring Data Cassandra, **entity scanning scope** establishes data metadata, while **repository activation** registers proxy beans for services to access data. Spring Boot handles most of this via package conventions, but when splitting modules or combining multiple stores you must declare scopes explicitly using `@EntityScan`, `@EnableCassandraRepositories`, and—when necessary—`@ComponentScan`.

Check issues in order: **packages and beans → mapping → connectivity → CQL/partition keys**. Doing so tells you immediately whether Spring failed to find a component, failed to register a repository, or Cassandra rejected the query itself—each requiring a completely different fix.

# Combining Multiple Spring Data Modules and Scoping Repositories

A Spring Boot application may use multiple storage technologies at the same time: JPA for relational business data, Redis for caching or fast-access data, and Spring Data KeyValue with the Map adapter for transient in-memory data. Each Spring Data module provides its own repository abstraction, yet all of them are discovered and registered inside the same Spring `ApplicationContext`.

When combining multiple modules, you must organize packages and configure repository scanning clearly so each repository is bound to the proper store. Entities also need metadata matching their storage module. At the application layer, a service can coordinate multiple repositories, but a transaction on one store does not automatically cover the others.

## 1. Why Scope Repositories?

Suppose an application manages customers, user sessions, and cached entries:

- `Customer` is stored in a relational database via Spring Data JPA.
- Transient `Session` instances are stored in Spring Data KeyValue's Map adapter.
- `CacheEntry` is stored in Redis via Spring Data Redis.

All repositories are Spring beans and can be injected into the same service. However, they differ in mapping, query engines, adapters, and data lifecycles.

If repository scan configuration is overly broad or does not clearly identify each module, the application can run into issues such as:

- A repository being picked up by the wrong store configuration.
- A generic CRUD repository lacking enough metadata to determine its store.
- An entity carrying mismatched annotations or sharing unintended metadata.
- Two repositories colliding on the same bean name.
- Query methods being interpreted differently across modules.
- A service mistakenly assuming one store's transaction protects an entire multi-store operation.

The foundational solution is to separate repository packages by store and restrict scan scopes using module-specific configuration.

## 2. Organizing Packages by Store

A package structure can look like this:

```text
com.example.application
├── customer
│   ├── Customer.java
│   └── CustomerService.java
├── session
│   ├── Session.java
│   └── SessionService.java
├── cache
│   └── CacheEntry.java
└── persistence
    ├── jpa
    │   └── CustomerRepository.java
    ├── keyvalue
    │   └── SessionRepository.java
    └── redis
        └── CacheEntryRepository.java
```

Separating repository packages ensures each configuration scans only the interfaces belonging to its store. Entities can live in their own domain packages; what matters is that repository scanning and mapping metadata are explicitly configured.

An easy-to-maintain rule of thumb is:

- JPA repositories live in package `persistence.jpa`.
- KeyValue repositories live in package `persistence.keyvalue`.
- Redis repositories live in package `persistence.redis`.
- Each entity uses annotations and an ID type suited to its store.
- Services depend on repository interfaces and do not interact directly with adapters unless specifically required.

## 3. Entities for Each Module

### JPA Entity

JPA uses Jakarta Persistence annotations:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String email;
    private String displayName;

    protected Customer() {
    }

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
}
```

### Spring Data KeyValue Entity

A KeyValue entity uses `@KeySpace` to designate the logical region and `@Id` to identify the key inside the keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private Long customerId;
    private String state;

    protected Session() {
    }

    public Session(String id, Long customerId, String state) {
        this.id = id;
        this.customerId = customerId;
        this.state = state;
    }

    public String getId() { return id; }
    public Long getCustomerId() { return customerId; }
    public String getState() { return state; }
}
```

### Spring Data Redis Entity

A Redis repository typically uses `@RedisHash` to specify the storage region for the aggregate:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;

@RedisHash("cache_entries")
public class CacheEntry {

    @Id
    private String id;

    private String payload;

    protected CacheEntry() {
    }

    public CacheEntry(String id, String payload) {
        this.id = id;
        this.payload = payload;
    }

    public String getId() { return id; }
    public String getPayload() { return payload; }
}
```

`@KeySpace`, `@Entity`, and `@RedisHash` serve different mapping contexts. Avoid placing multiple store-specific annotations on the same entity just to reuse one class across every backend. When data needs to be shared across stores, it is usually better to use shared DTOs/domain models with dedicated persistence entities to avoid coupling mappings across modules.

## 4. Declaring Separate Repositories per Store

JPA repository:

```java
package com.example.application.persistence.jpa;

import com.example.application.customer.Customer;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
}
```

KeyValue repository:

```java
package com.example.application.persistence.keyvalue;

import com.example.application.session.Session;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface SessionRepository extends KeyValueRepository<Session, String> {
}
```

Redis repository:

```java
package com.example.application.persistence.redis;

import com.example.application.cache.CacheEntry;
import org.springframework.data.repository.CrudRepository;

public interface CacheEntryRepository extends CrudRepository<CacheEntry, String> {
}
```

`JpaRepository` is JPA's dedicated abstraction; `KeyValueRepository` is Spring Data KeyValue's abstraction. A Redis repository can use `CrudRepository` together with Redis metadata on the domain type and Redis repository scan configuration. In an application with multiple Spring Data modules, help the infrastructure clearly identify which store a repository belongs to instead of relying on a bare generic CRUD interface without markers.

## 5. Scoping Repository Scans with Explicit Configuration

Declare each repository scan with its own package or marker class:

```java
import com.example.application.persistence.keyvalue.SessionRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = SessionRepository.class)
public class KeyValueRepositoryConfiguration {
}
```

```java
import com.example.application.persistence.jpa.CustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(basePackageClasses = CustomerRepository.class)
public class JpaRepositoryConfiguration {
}
```

```java
import com.example.application.persistence.redis.CacheEntryRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.repository.configuration.EnableRedisRepositories;

@Configuration
@EnableRedisRepositories(basePackageClasses = CacheEntryRepository.class)
public class RedisRepositoryConfiguration {
}
```

`basePackageClasses` uses the package containing the specified class as its scan scope. You can use `basePackages` with string package names; marker classes make package refactoring safer because the compiler checks the class reference.

`@EnableMapRepositories` configures repositories for Spring Data KeyValue's Map adapter. If the application uses another KeyValue adapter, use the repository configuration for that adapter/module and consult the documentation for the version in use.

Avoid placing all three repositories in one root package and letting multiple scan configurations scan that entire package. When scans overlap, repositories can be misregistered or trigger infrastructure conflicts.

## 6. Strict Repository Configuration Mode

When multiple Spring Data modules are on the classpath, Spring Data can use strict repository configuration mode to determine which store a repository belongs to. Identification can rely on:

- The repository extending a module-specific interface, such as `JpaRepository` or `KeyValueRepository`.
- The domain type carrying a store-specific annotation, such as `@Entity` or `@RedisHash`.
- The repository scan scope configured for a specific module.

Do not assume an interface extending only `CrudRepository<T, ID>` is always enough for Spring to uniquely identify the store when multiple modules are present. Use a store-specific interface or appropriate domain metadata while scoping scans.

If Spring logs a warning that store assignment could not be determined, check the repository interface, domain annotations, and package scans in order. Do not fix it by arbitrarily adding store annotations onto an entity.

## 7. Avoiding Bean Name and Injection Conflicts

Repositories are registered as Spring beans. If different packages contain repository interfaces with the same simple name, default bean names can collide. Give interfaces clear, semantic names—such as `CustomerJpaRepository`, `SessionRepository`, and `CacheEntryRedisRepository`—or configure bean naming when genuinely needed.

A service can inject each repository by type:

```java
@Service
public class SessionApplicationService {

    private final CustomerRepository customers;
    private final SessionRepository sessions;
    private final CacheEntryRepository cacheEntries;

    public SessionApplicationService(
            CustomerRepository customers,
            SessionRepository sessions,
            CacheEntryRepository cacheEntries) {
        this.customers = customers;
        this.sessions = sessions;
        this.cacheEntries = cacheEntries;
    }
}
```

In this example, interface types are distinct so constructor injection needs no qualifier. If multiple beans of the same type or multiple transaction managers exist, use `@Qualifier` to specify the intended bean rather than relying on initialization order.

## 8. Coordinating Multiple Repositories in the Service Layer

A service can combine stores within a single use case:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;

public record RegistrationResult(Long customerId, String sessionId) {
}

@Service
public class RegistrationService {

    private final CustomerRepository customers;
    private final SessionRepository sessions;
    private final CacheEntryRepository cacheEntries;

    public RegistrationService(
            CustomerRepository customers,
            SessionRepository sessions,
            CacheEntryRepository cacheEntries) {
        this.customers = customers;
        this.sessions = sessions;
        this.cacheEntries = cacheEntries;
    }

    public RegistrationResult register(String email, String name) {
        Customer customer = customers.save(new Customer(email, name));

        String sessionId = UUID.randomUUID().toString();
        sessions.save(new Session(sessionId, customer.getId(), "ACTIVE"));

        cacheEntries.save(new CacheEntry(
            "customer:" + customer.getId(),
            name
        ));

        return new RegistrationResult(customer.getId(), sessionId);
    }
}
```

The service is responsible for orchestrating the use case and passing required data across stores. JPA, KeyValue, and Redis entities retain separate mappings; never pass a persistence entity from one store directly into another store's repository.

The example above illustrates a simple orchestration flow. In a real application, decide how to handle cases where saving `Customer` succeeds while saving `Session` or `CacheEntry` fails. You may need compensating actions for completed steps, idempotent retries, or event publishing via an appropriate durable mechanism.

## 9. Transactions Do Not Automatically Span Multiple Stores

`@Transactional` applies the selected transaction manager to a method. If the method calls a JPA repository, a KeyValue repository, and a Redis repository, that does not mean all three operations automatically join the same transaction.

Example:

```java
@Transactional(transactionManager = "jpaTransactionManager")
public RegistrationResult register(...) {
    // JPA operations can participate in the JPA transaction.
    // Map KeyValue operations do not automatically join that transaction.
    // Redis operations also require their own transaction mechanism if supported.
}
```

Points to determine:

- Which transaction manager is bound to the method?
- Which adapters actually participate in that transaction manager?
- Do the stores support transactions, and what is the transaction scope?
- If the second store fails after the first store commits, how does the application recover?
- Are external side effects such as sending emails or making HTTP calls deferred until after commit?

The in-memory Map adapter does not by default have a transaction manager to roll back changes. Redis transactions also require configuration and carry distinct semantics; do not equate them with JPA transactions. Distributed transactions across multiple resources require dedicated infrastructure and configuration—they do not appear just because repositories share a service method.

For use cases requiring cross-store consistency, consider a saga/compensation design or a transactional outbox on a durable store. Do not store an outbox solely in a Map if the goal is recovering messages after a process stops.

## 10. Query and Mapping Differences Across Modules

Do not assume the same query method or annotation has identical meaning across all stores:

| Aspect | Spring Data JPA | Spring Data KeyValue | Spring Data Redis |
|---|---|---|---|
| Entity metadata | `@Entity`, JPA mapping | `@KeySpace`, `@Id` | `@RedisHash`, `@Id` |
| Common repository | `JpaRepository` | `KeyValueRepository` | `CrudRepository` with Redis mapping |
| Store | Relational database | KeyValue adapter, e.g., Map | Redis |
| Query execution | JPA provider/database | KeyValue query engine/adapter | Redis repository query support |
| Transactions | JPA transaction manager | Depends on adapter | Depends on Redis transaction configuration |
| Durability | Per database | In-JVM Map is typically volatile | Per Redis persistence configuration |

For example, a derived query in JPA is translated to SQL by the provider; a query in KeyValue is processed by the KeyValue query engine and adapter; Redis repositories have their own limits tied to Redis mapping and indexing. Consult each module's documentation when designing complex queries.

## 11. Testing Repository Scans and Store Isolation

An integration test for a multi-store application should confirm that each repository works with its intended backend and is not cross-scanned:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MultiStoreRepositoryIntegrationTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    SessionRepository sessions;

    @Autowired
    CacheEntryRepository cacheEntries;

    @Test
    void repositoriesUseTheirConfiguredStores() {
        Customer customer = customers.save(
            new Customer("test@example.test", "Test User")
        );

        Session session = sessions.save(new Session(
            "session-test-1", customer.getId(), "ACTIVE"
        ));

        CacheEntry entry = cacheEntries.save(new CacheEntry(
            "customer:" + customer.getId(), "Test User"
        ));

        assertThat(customers.findById(customer.getId())).isPresent();
        assertThat(sessions.findById(session.getId())).isPresent();
        assertThat(cacheEntries.findById(entry.getId())).isPresent();
    }
}
```

This test requires test infrastructure for all three backends: relational database, Map adapter, and Redis. If the test environment lacks Redis, substitute a test container or an appropriate integration profile; do not replace it with a mock and conclude that repository scanning and backend mapping are correct.

Additional tests to include:

1. The application context starts without repository assignment errors or bean name conflicts.
2. Each repository writes and reads entities through its proper store.
3. The KeyValue repository uses the expected keyspace and ID.
4. JPA and Redis entities are not mistakenly processed by KeyValue mapping.
5. The right transaction manager is chosen for operations on the corresponding store.
6. A failure in one store is handled according to the defined compensation/retry policy.
7. Test cleanup does not accidentally delete data in another store.

## 12. Common Pitfalls

**Putting every repository in a single shared scan package.** Multiple modules may detect the same repository; restrict scans by package or marker class.

**Using a bare `CrudRepository` for all stores without metadata.** In strict mode, Spring may fail to identify the store. Use store-specific interfaces or appropriate domain annotations.

**Stacking multiple persistence annotations on one entity for reuse.** This makes mapping unpredictable and tightly couples the domain to multiple stores. Separate persistence models when needed.

**Assuming `@Transactional` covers every repository called in the method.** A transaction manager governs only resources enlisted in it.

**Assuming Map KeyValue has database-like durability.** An in-JVM Map adapter typically loses data when the process exits.

**Using identical query methods without checking store semantics.** Query engines and backend capabilities vary.

**Overlooking bean names and transaction managers.** Multiple modules may create beans with colliding names or multiple managers of the same type; use explicit names and qualifiers.

## 13. Multi-Module Spring Data Integration Checklist

- Each store has its own repository package.
- Each module uses its own repository scan configuration with a clear scope.
- Repositories use store-specific abstractions or domain metadata to identify the store.
- Entities use annotations and ID types appropriate to their module.
- Store-specific mapping annotations are not stacked on the same persistence entity without an explicit design.
- Repository beans have distinct names and are injected cleanly.
- Transaction managers are specified explicitly when multiple managers exist.
- Never assume one store's transaction covers another store.
- A strategy exists for partial failures, retries, and compensation.
- Integration tests verify that each repository reads/writes against the right backend.
- Durability and query capabilities are evaluated individually per store.

Combining multiple Spring Data modules works cleanly when repository boundaries, entity mappings, and transaction scopes are explicit in configuration. Separating scan packages per store, choosing appropriate repository abstractions, and letting services orchestrate use cases lets an application leverage multiple backends while staying in control of each module's behavior and limits.

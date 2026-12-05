# Managing Multiple Spring Data Modules in the Same Application

In the **Repository** chapter of **SPRING_DATA_COUCHBASE**, an application does not necessarily use Couchbase alone. Many systems store customer profiles in Couchbase to leverage document mapping, KV access, and SQL++, while storing orders in PostgreSQL with Spring Data JPA, or simultaneously using Spring Data MongoDB, Redis, or Elasticsearch for other needs.

Adding multiple Spring Data modules brings a consistent repository API, yet also raises configuration questions: **which datastore does this repository belong to, which module maps this entity, do repository scanners overlap, and which operations does a transaction cover?**

This lesson explains the principles for managing multiple Spring Data modules in the same Spring Boot application, focusing on the **Spring Data Couchbase + Spring Data JPA** combination. These principles also help manage `CouchbaseTemplate`, bucket/scope/collection, SQL++ queries, indexes, TTL, CAS, and choosing reactive APIs in a multi-datastore architecture.

## 1. Learning Objectives

After this lesson, you can:

- Explain why Spring Data needs **strict repository configuration mode** when multiple Spring Data modules exist on the classpath.
- Use store-specific repository interfaces and domain annotations to identify whether a repository belongs to Couchbase, JPA, or another datastore.
- Organize packages and use `@EnableCouchbaseRepositories`/`@EnableJpaRepositories` when explicit scanning boundaries are needed.
- Distinguish Couchbase `@Document` entities from JPA `@Entity` entities, including `@Id` and `@Version` annotations that share names yet differ in semantics.
- Configure independent connections without confusing a Couchbase collection with a JPA table.
- Understand why `@Transactional` **does not automatically create an atomic transaction across Couchbase and PostgreSQL**.
- Choose outbox, eventual consistency, saga, or reconciliation mechanisms when synchronizing two datastores.
- Test bootstrap, queries, indexes, transaction failures, and scenarios where repositories are misassigned.

## 2. One Application, Multiple Spring Data Modules

Gradle Groovy DSL example:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")
}
```

Projects using Spring Boot typically manage dependency versions via a BOM. This example illustrates only **the two data modules**, omitting web, test, or observability dependencies.

Spring Data Commons provides shared abstractions such as `Repository`, `CrudRepository`, `Pageable`, and derived query conventions. However, the two modules differ substantially in mapping and access:

| Criterion | Spring Data Couchbase | Spring Data JPA |
| --- | --- | --- |
| Data model | JSON document | Row in a relational table |
| Repository | `CouchbaseRepository<T, ID>` | `JpaRepository<T, ID>` |
| Entity mapping | Couchbase `@Document` | Jakarta Persistence `@Entity` |
| Identifier | Document key via Spring Data `@Id` | Primary key via JPA `@Id` |
| Namespace | Bucket / scope / collection | Database / schema / table |
| Read by ID | Typically via KV | Via JPA/ORM and SQL |
| Filter by fields | SQL++ and Couchbase indexes | JPQL/SQL and RDBMS indexes |
| Optimistic writes | CAS/`@Version` from Spring Data Couchbase | JPA optimistic version |
| Expiration | Couchbase TTL | No default equivalent TTL |
| Transactions | Couchbase transactions via supported APIs | Datasource JPA transaction manager |

Identical method names like `save` or `findById` **do not mean identical execution paths, insert/update semantics, transaction scope, or performance**.

## 3. Strict Repository Configuration Mode

When multiple Spring Data modules are present, the framework must determine the right **repository factory** for each interface. Spring Data switches to a stricter identification mode, commonly referred to as *strict repository configuration mode*.

Logs may show a message such as:

```text
Multiple Spring Data modules found,
entering strict repository configuration mode
```

This is an **informational message**, not necessarily an error. Errors occur when Spring Data cannot safely assign a candidate repository to a datastore, or when multiple configurations scan the same repository and produce duplicate beans.

### 3.1. Three Signals for Module Disambiguation

1. **Store-specific repository interfaces:** `CouchbaseRepository`, `JpaRepository`, `MongoRepository`... clearly indicate the intended module.
2. **Store-specific domain annotations:** Couchbase `@Document`, JPA `@Entity`... help identify which store owns the entity.
3. **Repository scanning boundaries:** explicitly configure each module to scan only its own repository package.

Use these signals consistently. A package path alone is not automatic datastore metadata; it takes effect when paired with matching scan configuration.

### 3.2. Example of an Ambiguous Repository

```java
package com.example.shop.shared;

import org.springframework.data.repository.CrudRepository;

public interface AmbiguousRepository
        extends CrudRepository<UnmarkedRecord, String> {
}
```

If `UnmarkedRecord` carries no store-specific annotation and both Couchbase and JPA are on the classpath, Spring Data may lack sufficient evidence to assign the interface to a module. An overly generic interface extending `Repository<...>` carries the same risk.

Instead, declare explicitly:

```java
package com.example.shop.customer.couchbase;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {
}
```

And the JPA repository:

```java
package com.example.shop.order.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {
}
```

## 4. Package Design Along Datastore Boundaries

Recommended structure:

```text
com.example.shop
├── ShopApplication.java
├── config
│   └── RepositoryConfiguration.java
├── customer
│   ├── CustomerService.java
│   └── couchbase
│       ├── CustomerDocument.java
│       └── CustomerRepository.java
├── order
│   ├── OrderService.java
│   └── jpa
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── integration
    └── OrderCustomerSyncService.java
```

This organization ensures:

- Couchbase repositories live under `customer.couchbase`, easy to place within Couchbase scanning scope.
- JPA repositories live under `order.jpa`, easy to place within JPA scanning scope.
- Each persistence entity has its own mapping and lifecycle.
- Services can coordinate multiple repositories, while taking explicit responsibility for consistency.
- When adding MongoDB or Elasticsearch later, separate adapters/packages can be added rather than mixing all repositories in an undifferentiated package.

This is an **architectural convention**, not a mandatory folder layout enforced by Spring.

## 5. The Couchbase Entity and Its Repository

Suppose customer data is stored in bucket `appdata`, scope `sales`, collection `customers`.

```java
package com.example.shop.customer.couchbase;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("customers")
public class CustomerDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String customerCode;

    @Field
    private String displayName;

    @Field
    private String status;

    @Version
    private Long version;

    public CustomerDocument() {
    }

    public CustomerDocument(
            String id, String tenantId,
            String customerCode, String displayName,
            String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Annotations to watch:

- `org.springframework.data.couchbase.core.mapping.Document`: this is a Couchbase document, **not** MongoDB's annotation despite sharing the name `Document`.
- `org.springframework.data.annotation.Id`: marks the **document key**, e.g., `customer::tenant-a::C102`.
- `@Scope` and `@Collection`: specify the storage target inside the bucket; they do not create the scope/collection automatically.
- `org.springframework.data.annotation.Version`: serves CAS-based optimistic locking; it is not JPA's version annotation.

Repository:

```java
package com.example.shop.customer.couchbase;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {

    List<CustomerDocument> findByTenantId(String tenantId);

    List<CustomerDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

`findById` accepts a **complete document key** and typically uses the KV path. Methods like `findByTenantId...` filter by JSON fields and usually execute via SQL++; they require indexes and may be subject to scan consistency.

## 6. JPA Entities Need Independent Mapping

Example order stored in a PostgreSQL table:

```java
package com.example.shop.order.jpa;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String customerKey;
    private String status;

    @Version
    private Long version;

    protected OrderEntity() {
    }

    public OrderEntity(String customerKey, String status) {
        this.customerKey = customerKey;
        this.status = status;
    }

    public Long getId() { return id; }
    public String getCustomerKey() { return customerKey; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Long getVersion() { return version; }
}
```

JPA Repository:

```java
package com.example.shop.order.jpa;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {

    List<OrderEntity> findByCustomerKey(String customerKey);
}
```

Here `OrderEntity.customerKey` merely stores a **business reference** to the customer's document key. PostgreSQL does not enforce a foreign key to a Couchbase document; nor does JPA automatically join SQL with SQL++ like joining two tables in one RDBMS.

**Do not place both JPA `@Entity` and Couchbase `@Document` on the same class** just to share data structure. That blurs module boundaries and creates issues with mapping, lifecycle, versioning, and repository discovery.

If both stores share some properties, share a **persistence-agnostic DTO/domain model**, then convert to `CustomerDocument` or `OrderEntity` at the respective adapter.

## 7. Explicit Repository Scanning Configuration

Explicit configuration example:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableCouchbaseRepositories(
        basePackages = "com.example.shop.customer.couchbase"
)
@EnableJpaRepositories(
        basePackages = "com.example.shop.order.jpa"
)
public class RepositoryConfiguration {
}
```

Meaning:

1. The Couchbase repository scanner scans `customer.couchbase` and its subpackages.
2. The JPA repository scanner scans `order.jpa` and its corresponding subpackages.
3. Each interface is instantiated by the right factory for the right store.
4. Infrastructure beans such as Couchbase operations, datasource, and JPA entity manager must still be properly configured.

In Spring Boot, auto-configuration often scans repositories accurately thanks to specialized interfaces and module detection rules. **Not every multi-module app requires explicit `@Enable...Repositories` annotations.** Explicit configuration is most helpful when package layouts are complex, multiple modules have ambiguous entities, or scans overlap.

Do not mix broad scanners with narrow scanners and assume every bean will be created exactly once. Verify the behavior of your Spring Boot and Spring Data versions.

### Using `basePackageClasses`

In supported versions, you can reference marker classes instead of package strings:

```java
@Configuration(proxyBeanMethods = false)
@EnableCouchbaseRepositories(
        basePackageClasses = CustomerRepository.class
)
@EnableJpaRepositories(
        basePackageClasses = OrderRepository.class
)
public class RepositoryConfiguration {
}
```

This example assumes `CustomerRepository` and `OrderRepository` are imported from their respective packages. If attribute names or behavior vary by version, check the corresponding API reference before applying.

## 8. Connection Configuration Is Each Store's Own Responsibility

Development `application.yml` example:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: couchbase_app
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata

  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: ${POSTGRES_PASSWORD}

  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
```

This is a guiding example, **not a production configuration**. In real environments, use a secret manager, TLS, least-privilege permissions, timeouts, connection pooling, and operational controls. Exact property names should be verified against your project's Spring Boot version.

Distinguish clearly:

- `spring.couchbase`: Couchbase cluster/connection settings.
- `spring.data.couchbase.bucket-name`: bucket for Spring Data Couchbase.
- `@Scope`/`@Collection`: scope and collection in Couchbase; **not** JPA schema/table.
- `spring.datasource`/`spring.jpa`: JDBC datasource and ORM settings.
- `@Table(name = "orders")`: PostgreSQL table; **not** a Couchbase collection.

If an application uses multiple Couchbase buckets/clusters, that is additionally a **multi-Couchbase-operations/template** problem, distinct from adding a JPA module. Separating packages alone is not enough to route to two clusters; configure operations and repositories per target according to your Spring Data version.

## 9. `@Id`, `@Version`, `save`, and Transactions Cannot Be Inferred from Shared Names

Both Couchbase and JPA have `@Id`, `@Version`, `save`, and `findById`, yet their concrete semantics differ.

```java
CustomerDocument customer =
        customerRepository.findById(
                "customer::tenant-a::C102")
            .orElseThrow();

OrderEntity order =
        orderRepository.findById(100L)
            .orElseThrow();
```

| Question | Couchbase | JPA |
| --- | --- | --- |
| Where does the ID locate records? | Document key in a collection | Primary key in a table |
| What does `save` do? | Writes by entity/document state; may involve insert/replace/upsert and CAS | Persist/merge per JPA entity state |
| What is `@Version`? | Metadata/CAS used by Spring Data | ORM optimistic locking version |
| Automatic TTL? | Document expiration can be configured | No default equivalent mechanism |
| Field queries | SQL++ with Couchbase indexes | JPQL/SQL with RDBMS indexes |
| Whose transaction? | Supported Couchbase transaction context | JPA transaction manager |

Do not build a generic service assuming all `CrudRepository` implementations share identical semantics. Common APIs allow sharing *structural patterns*, without erasing datastore-specific characteristics.

## 10. One Service Calling Couchbase and JPA: No Shared Atomic Commit

Example order placement workflow: saving the order in PostgreSQL and updating a status flag on the customer document in Couchbase:

```java
package com.example.shop.integration;

import com.example.shop.customer.couchbase.CustomerDocument;
import com.example.shop.customer.couchbase.CustomerRepository;
import com.example.shop.order.jpa.OrderEntity;
import com.example.shop.order.jpa.OrderRepository;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final OrderRepository orders;
    private final CustomerRepository customers;

    public CheckoutService(
            OrderRepository orders,
            CustomerRepository customers) {
        this.orders = orders;
        this.customers = customers;
    }

    public OrderEntity placeOrder(String customerKey) {
        CustomerDocument customer = customers.findById(customerKey)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Customer does not exist"));

        OrderEntity order =
                orders.save(new OrderEntity(customerKey, "NEW"));

        customer.setStatus("HAS_ORDER");
        customers.save(customer);

        return order;
    }
}
```

This snippet illustrates **consistency risk**, not a production-ready implementation. An error after `orders.save` can leave the order committed in PostgreSQL while the Couchbase customer update fails. Even the commit order can vary depending on actual transaction boundaries.

### Why Is Adding `@Transactional` Not Enough?

`@Transactional` uses the **selected transaction manager** for participating operations. In a multi-datastore application:

- JPA normally uses a transaction manager bound to the relational datasource.
- Couchbase has its own transaction mechanism per the supported API/manager in your version.
- When multiple transaction managers exist, failing to specify one explicitly can cause ambiguity or select the wrong manager.
- **A JPA transaction does not automatically wrap Couchbase mutations**, and a Couchbase transaction does not manage PostgreSQL.
- Two separate transaction managers do not automatically form an ACID distributed transaction.

```mermaid
flowchart TD
    A["CheckoutService"] --> B["orders.save"]
    A --> C["customers.save"]
    B --> D["JPA/PostgreSQL transaction"]
    C --> E["Couchbase mutation or transaction"]
    D --> F["Commit may succeed"]
    E --> G["Commit may fail"]
    F --> H["State of the two stores may diverge"]
    G --> H
    H --> I["Outbox / saga / reconciliation"]
```

A Couchbase transaction only protects Couchbase operations executing **inside the transaction context** via supported APIs. It does not automatically turn a service coordinating JPA + Couchbase into a cross-system transaction.

## 11. Cross-Datastore Consistency Strategies

| Requirement | Usually suitable strategy | Risks to handle |
| --- | --- | --- |
| Aggregate data for reads only | Service calls both repositories | Timeouts, results not from a single snapshot |
| One store is system of record, the other is a read model | Outbox / event-driven update | Eventual consistency, retries, duplicate events |
| Multi-step workflow with intermediate states | Saga / state machine | Compensations, idempotency, prolonged failures |
| Invariant strictly inside Couchbase | Couchbase transaction | All mutations must participate in context |
| Invariant strictly inside RDBMS | JPA transaction | Datasource and transaction manager boundaries |
| Need immediate invariant across both stores | Revisit data boundaries and architecture | Never assume cross-store ACID without a proven mechanism |

### 11.1. Outbox Example When JPA Is the Source of Truth

Viable flow:

```text
Inside a JPA transaction:
  INSERT orders
  INSERT outbox_events
          |
          v
Dispatcher publishes event
          |
          v
Consumer updates Couchbase
          |
          v
Mark processed / reconcile
```

- The outbox event is written in the **same JPA transaction** as the order, preventing lost events when the order commits.
- The Couchbase consumer must use `eventId` or version for **idempotent** processing.
- If an event is delivered twice, the mutation must not double-increment points or corrupt state.
- If Couchbase is temporarily unavailable, the system needs backoff retries, dead-letter/escalation handling, and reconciliation.
- Consistency is **eventual**: the application must tolerate a replication delay for the read model.

Outbox does not magically create exactly-once delivery; it provides the foundation to handle at-least-once delivery safely.

### 11.2. When to Prefer a Single Source of Truth?

If business logic genuinely requires a strict cross-entity constraint at commit time, placing the entities sharing that invariant within one supported transaction boundary is usually simpler than forcing two datastores to commit together. You can keep one store as the source of truth and use the other for read models, search, or access optimization.

## 12. Correct Module Configuration Is Not Enough: Couchbase Still Has Indexes, TTL, and CAS

Once repositories bootstrap cleanly, each Couchbase operation still carries its own operational requirements.

### Reading by Document Key

```java
CustomerDocument customer =
        customerRepository.findById(
                "customer::tenant-a::C102")
            .orElseThrow();
```

`findById` normally accesses KV by key. No SQL++ secondary index is required to locate the key.

### Searching JSON via SQL++

```java
List<CustomerDocument> result =
        customerRepository.findByTenantIdAndStatus(
                "tenant-a", "ACTIVE");
```

This query typically uses SQL++ and requires an appropriate index:

```sql
CREATE INDEX ix_customers_tenant_status
ON `appdata`.`sales`.`customers` (tenantId, status);
```

An index created on a Couchbase collection does not replace JPA's RDBMS indexes. Inspect `EXPLAIN` and the actual query; Spring Data may add entity type discrimination or metadata predicates during mapping.

### TTL and Consistency

Couchbase documents with TTL can expire, causing KV lookups to return empty; JPA tables do not automatically expire via the same mechanism. SQL++ queries can use asynchronously updated indexes, so attribute-based counts or reads may lag behind recent writes under low scan consistency.

### CAS and `@Version`

Couchbase `@Version` protects writes while CAS matches. JPA `@Version` protects relational entities via ORM mechanisms. **These two versions are independent**; Couchbase CAS cannot roll back JPA, nor vice versa.

## 13. When to Use `CouchbaseTemplate`, When to Use Repository?

Repositories are ideal for CRUD, derived queries, and clean interfaces. When you need custom KV operations, write preconditions, explicit TTLs, or advanced queries, the application can use `CouchbaseTemplate`/operations or the appropriate SDK.

```java
package com.example.shop.customer.couchbase;

import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerWriteService {

    private final CouchbaseTemplate template;

    public CustomerWriteService(CouchbaseTemplate template) {
        this.template = template;
    }

    public CustomerDocument createOnly(CustomerDocument customer) {
        return template.insertById(CustomerDocument.class)
                .one(customer);
    }
}
```

`insertById` expresses insert-only intent on the key. Fluent operations APIs and signatures should be verified on your Spring Data Couchbase version.

On the JPA side, `EntityManager` is the ORM API and cannot execute Couchbase SQL++:

```java
import jakarta.persistence.EntityManager;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
```

If multiple `CouchbaseTemplate`/operations beans of the same type exist due to multi-cluster configuration, use proper qualifiers/mappings; `@Primary` is not a root fix for misassigned datastore repositories.

## 14. Common Errors When Enabling Multiple Spring Data Modules

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Log "Multiple Spring Data modules found" | Framework enables strict mode | Often informational only |
| "Could not safely identify store assignment" | Generic repository, entity missing store annotation | Use specialized interface and proper annotation |
| Missing `CustomerRepository` bean | Couchbase package not scanned or missing infrastructure | Check `@EnableCouchbaseRepositories`, logs, and connection |
| Missing `OrderRepository` bean | JPA package outside scan scope or bootstrap error | Check `@EnableJpaRepositories` and entity mapping |
| Duplicate repository bean | Overlapping scanners on the same package/interface | Narrow scan scopes and remove duplicate configs |
| JPA reports "not a managed type" | `@Entity` or entity scan misconfigured | Verify imports and JPA entity scanning |
| Couchbase `findById` returns empty | Wrong key, bucket/scope/collection, or TTL | Check mapping target and full key |
| Couchbase derived query reports missing index | SQL++ lacks matching index | Create index on the right collection; inspect `EXPLAIN` |
| Two transaction managers make `@Transactional` ambiguous | No explicit manager selected | Separate transactions per store |
| JPA commits then Couchbase fails | No cross-store atomic commit | Design outbox/saga/reconciliation |
| Single-module test passes but full app fails startup | Slice test did not cover other configurations | Add multi-module bootstrap integration test |

Do not fix these issues merely by disabling strict mode or sprinkling `@Primary`. Identify **which store each repository belongs to** and **which factory creates it**.

## 15. Testing Multiple Modules Systematically

### 15.1. Testing Each Adapter Separately

Couchbase:

- `@Document`/`@Id`/`@Scope`/`@Collection` map accurately.
- `CouchbaseRepository<CustomerDocument, String>` initializes.
- `findById` uses the right key; SQL++ derived queries have indexes.
- CAS/`@Version` handles concurrent updates; TTL follows policy.

JPA:

- `@Entity`, table, and ID are correct.
- `JpaRepository<OrderEntity, Long>` is scanned and initialized.
- Queries, transactions, optimistic locking, and schema migrations work.

### 15.2. Testing Combined Bootstrap

Example integration test for a test environment running both Couchbase and PostgreSQL:

```java
package com.example.shop;

import com.example.shop.customer.couchbase.CustomerRepository;
import com.example.shop.order.jpa.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
class MultiModuleBootstrapTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    OrderRepository orders;

    @Test
    void repositoriesBelongToConfiguredStores() {
        assertNotNull(customers);
        assertNotNull(orders);
    }
}
```

This test only confirms **both repository beans exist**; it does not prove transactions, namespaces, or queries are accurate. Add real integration tests that write/read both test datastores and compare outcomes. Testcontainers or pre-provisioned test infrastructure can be used.

### 15.3. Testing Cross-Store Failure Modes

Test controlled failure scenarios:

1. PostgreSQL write succeeds; Couchbase is unreachable.
2. Couchbase write succeeds; JPA transaction rolls back.
3. Outbox event is delivered twice after a timeout.
4. Consumer updates Couchbase, then acknowledgment is lost.
5. Couchbase document expires via TTL between two steps.
6. SQL++ has not yet seen a recent mutation due to scan consistency.
7. Couchbase CAS and JPA optimistic locking both raise conflicts in separate requests.

Verify **final state and recovery mechanisms**, not merely whether a method throws or does not throw an exception.

## 16. Reactive Repositories When the Application Also Uses Blocking JPA

Spring Data Couchbase provides `ReactiveCouchbaseRepository` for publisher-based models:

```java
package com.example.shop.customer.couchbase;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<CustomerDocument, String> {

    Flux<CustomerDocument> findByTenantId(String tenantId);
}
```

Reactive repositories must also be **scanned and assigned to the right store**, with matching repository/operations configuration for your version. Enabling imperative repositories does not necessarily configure all reactive repositories automatically.

Meanwhile, traditional JPA normally relies on **blocking** JDBC/ORM. With Spring WebFlux, never call blocking JPA directly on event-loop threads and expect the entire pipeline to stay non-blocking. Establish an appropriate scheduler boundary or separate processing architecture, and remember that reactive Couchbase **does not share a transaction** with JPA.

Avoid calling `block()` arbitrarily inside a reactive pipeline. Index, TTL, scan consistency, CAS, and permission requirements still apply whether methods return `Mono` or `Flux`.

## 17. Practice Exercise

Prepare a test Spring Boot application with Couchbase bucket `appdata`, scope `sales`, collection `customers`, and PostgreSQL database `shop` with table `orders`.

1. Add Couchbase/JPA/PostgreSQL dependencies and manage versions through Spring Boot.
2. Separate `customer.couchbase` and `order.jpa` packages; do not put all repositories into a `shared` package.
3. Create `CustomerDocument` with Couchbase annotations and `OrderEntity` with JPA annotations.
4. Declare `CustomerRepository extends CouchbaseRepository` and `OrderRepository extends JpaRepository`.
5. Boot the app and inspect strict repository mode logs. Ensure there are no store-assignment warnings.
6. If needed, add `@EnableCouchbaseRepositories` and `@EnableJpaRepositories` with non-overlapping packages.
7. Create document key `customer::tenant-a::C102` and a JPA order referencing that key; read both back from their respective repositories.
8. Call derived query `findByTenantId`, design the corresponding SQL++ index, and inspect `EXPLAIN`.
9. Intentionally misconfigure package scanning in the test environment, observe the bootstrap error, and restore it.
10. Simulate a Couchbase failure after JPA save and verify there is **no automatic rollback across both**.
11. Design an outbox event to sync order status to Couchbase, including an event ID and duplicate handling.
12. If using WebFlux, create a reactive Couchbase repository and verify the boundary with blocking JPA.

Never break configurations or delete data in production. Perform all writes/deletes on reproducible test data.

## 18. Self-Assessment Questions

1. When does Spring Data activate strict repository configuration mode? Is that log message always an error?
2. Why can a generic `CrudRepository` become ambiguous when Couchbase and JPA coexist?
3. How do specialized interfaces and package scan boundaries help identify the target store?
4. How do Couchbase `@Document` and MongoDB `@Document` differ?
5. Why should you not annotate the same class with both JPA `@Entity` and Couchbase `@Document` without a special design?
6. Does `@EnableCouchbaseRepositories` automatically create buckets/scopes/collections or secondary indexes?
7. Why do Couchbase `findById` and JPA `findById` share a name yet use different mechanisms?
8. Do JPA `@Version` and Couchbase CAS create a shared data version across the two systems?
9. Does `@Transactional` on a service guarantee PostgreSQL and Couchbase commit or roll back together?
10. What problems do outbox and idempotency solve when synchronizing two datastores?
11. When should you use `CouchbaseTemplate` instead of a repository?
12. What risks arise when combining reactive Couchbase with blocking JPA?

## 19. Key Takeaways

**Managing multiple Spring Data modules is managing datastore boundaries.** Use specialized repository interfaces, properly imported entity annotations, non-overlapping package scanning, and connection infrastructure configured per store. Couchbase has document keys, buckets/scopes/collections, SQL++ queries, indexes, TTL, and CAS; JPA has entities/tables, ORM, and relational datasource transaction managers.

Do not assume `save`, `findById`, and `@Transactional` carry identical semantics across modules. When business logic must update both Couchbase and JPA, design **a clear source of truth, eventual consistency, outbox/saga, idempotency, and reconciliation** instead of assuming a distributed transaction exists. Testing multi-module bootstrap alongside realistic failure modes keeps a Spring Data Couchbase system maintainable, consistent, and safe to operate.

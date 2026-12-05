# Creating Repositories Outside ApplicationContext with an Appropriate Factory

## 1. Repositories Do Not Have to Be Obtained from an ApplicationContext

In a typical Spring application, repositories are discovered, registered as beans, and injected into services. However, that is not the only path for using the repository abstraction.

A standalone Java program can itself:

1. Prepare the data access infrastructure.
2. Create a factory for the store.
3. Ask the factory to create a repository proxy from a concrete interface.
4. Invoke the repository within a resource and transaction lifecycle managed by the program.

This approach is useful for a small data-import utility, a focused experimental program, or an integration scenario that does not boot a Spring ApplicationContext.

Within the **SPRING_DATA_COMMONS** module, distinguish the shared repository creation infrastructure from store-specific integration factories. CRUD contracts, derived queries, pagination, and projections can still be used once the corresponding prerequisites are prepared in full.

Not creating an ApplicationContext does not mean not using Spring libraries. Factories and repositories remain Spring Data components along with their required dependencies.

## 2. From Interface to Repository Proxy

### 2.1. Shared Factory and Store-Specific Factories

Commons provides the base class:

```java
org.springframework.data.repository.core.support.RepositoryFactorySupport
```

This is the abstraction for repository creation. You use a concrete factory capable of working with the chosen store.

| Store or model | Typical factory | Input infrastructure |
| --- | --- | --- |
| JPA | `JpaRepositoryFactory` | `EntityManager` |
| Synchronous MongoDB | `MongoRepositoryFactory` | `MongoOperations`, typically via MongoTemplate |
| Reactive MongoDB | `ReactiveMongoRepositoryFactory` | Corresponding reactive MongoDB infrastructure |

The factories belong to the store's module. Adding spring-data-commons does not provide all of them or establish database connections on its own.

Constructors, options, and support levels must be checked against the version in use. The primary examples in this lesson use the JPA branch with `jakarta.persistence`.

### 2.2. Three Core Lines with JPA

```java
JpaRepositoryFactory factory =
        new JpaRepositoryFactory(entityManager);

ProductRepository products =
        factory.getRepository(ProductRepository.class);
```

Here:

- EntityManager already exists and has appropriate domain mappings.
- ProductRepository is a concrete interface with bound domain and ID types.
- The factory creates a proxy implementing that interface.
- The proxy coordinates the base implementation, query infrastructure, and configured extensions.

You do not call `new ProductRepository()`. An interface is not a class that can be instantiated directly.

### 2.3. What the Factory Does Not Create from Those Three Lines

The snippet does not:

- Create an EntityManagerFactory or connection.
- Declare entity mappings.
- Start a transaction.
- Scan packages for repositories.
- Auto-inject application beans.
- Close resources automatically after use.
- Reproduce every configuration a repository bean might receive inside a Spring application.

Having a repository proxy is an important step, not the entire execution environment.

## 3. Distinguishing RepositoryFactory from FactoryBean

In Spring-container-based configuration, you may encounter a store's FactoryBean, such as JpaRepositoryFactoryBean.

| Component | Role |
| --- | --- |
| Repository factory | Creates repository proxies using supplied store infrastructure |
| Repository FactoryBean | Integrates repository creation into Spring's bean lifecycle and configuration |
| Repository scanning | Discovers interfaces to be registered |
| ApplicationContext | Manages beans and coordinates application components |

When creating repositories standalone, you usually start directly with the store's factory. Do not instantiate a FactoryBean and assume all callbacks, BeanFactory hooks, or post-processors appear automatically.

Activation annotations such as `@EnableJpaRepositories` take effect only when processed by Spring's configuration mechanism. Putting the annotation on a class and running main does not create a context or scan repositories automatically.

## 4. Preparing the Standalone JPA Example

### 4.1. Required Dependencies

An illustrative Maven configuration includes:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>jakarta.persistence</groupId>
        <artifactId>jakarta.persistence-api</artifactId>
    </dependency>

    <dependency>
        <groupId>org.hibernate.orm</groupId>
        <artifactId>hibernate-core</artifactId>
    </dependency>

    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This dependencies snippet assumes the project already has compatible dependency management or adds matching versions for each artifact. Choose compatible versions across Spring Data JPA, Commons, Spring Framework, JPA API, Hibernate, and JDK.

The Spring Data BOM manages Spring Data modules within its scope; do not assume that BOM also manages every provider, driver, and other library in the example.

Spring Boot is not required to invoke a factory. If you use Boot's dependency management for version alignment, that still does not force the program to run SpringApplication or create an ApplicationContext.

### 4.2. Example Structure

```text
src/main/java/example/standalone/
    Product.java
    ProductRepository.java
    StandaloneRepositoryDemo.java

src/main/resources/META-INF/
    persistence.xml
```

Each public type sits in its own file. The snippets below use the package example.standalone.

The configuration uses an in-memory H2 database solely for the experimental program. Do not use this schema create/drop configuration against a database storing real business data.

## 5. Concrete Entity and Repository

### 5.1. Product

```java
package example.standalone;

import java.math.BigDecimal;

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

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    protected Product() {
    }

    public Product(
            String sku,
            String name,
            BigDecimal price,
            boolean active
    ) {
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }
}
```

Field access is selected through the placement of mapping annotations on fields. No setters are needed for the read operations in this example.

### 5.2. ProductRepository

```java
package example.standalone;

import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    Optional<Product> findBySku(String sku);

    List<Product> findByActiveTrueOrderByPriceAscSkuAsc();

    Page<Product> findByActiveTrue(Pageable pageable);
}
```

You do not need `@Repository` on the interface to call `getRepository` directly. You are already passing the exact interface to instantiate to the factory.

The repository must bind a concrete domain type. A generic base annotated with `@NoRepositoryBean` is an intermediate contract; it is not a substitute for ProductRepository in a getRepository call.

`@NoRepositoryBean` primarily participates in repository discovery. In direct creation, the responsibility for picking the right interface belongs to the code calling the factory.

## 6. Declaring the Persistence Unit

Place the following content in META-INF/persistence.xml for the example program:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
        xmlns="https://jakarta.ee/xml/ns/persistence"
        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:schemaLocation="
            https://jakarta.ee/xml/ns/persistence
            https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
        version="3.0">

    <persistence-unit
            name="standalone-repository"
            transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>example.standalone.Product</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property
                    name="jakarta.persistence.jdbc.driver"
                    value="org.h2.Driver"/>
            <property
                    name="jakarta.persistence.jdbc.url"
                    value="jdbc:h2:mem:repository_factory_demo"/>
            <property
                    name="jakarta.persistence.jdbc.user"
                    value="sa"/>
            <property
                    name="jakarta.persistence.jdbc.password"
                    value=""/>

            <property
                    name="hibernate.hbm2ddl.auto"
                    value="create-drop"/>
            <property
                    name="hibernate.show_sql"
                    value="true"/>
            <property
                    name="hibernate.format_sql"
                    value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

The persistence unit name must match the string passed to Persistence.createEntityManagerFactory.

Entities are listed explicitly rather than relying on component scanning. The provider, JDBC driver, and configuration resource must reside on the program's classpath.

Boot properties such as `spring.datasource.*` or `spring.jpa.*` in a Boot configuration file are not automatically processed by this standard JPA bootstrap. Here, Jakarta Persistence and Hibernate properties understood by the respective bootstrap are used.

## 7. Main Program Creating and Using the Repository

The Java snippets in this example use Java 17 or higher and libraries compatible with the chosen Jakarta Persistence branch.

```java
package example.standalone;

import java.math.BigDecimal;
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactory;

public class StandaloneRepositoryDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory(
                        "standalone-repository"
                );

        try {
            EntityManager em = emf.createEntityManager();

            try {
                runExample(em);
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }

    private static void runExample(EntityManager em) {
        JpaRepositoryFactory factory =
                new JpaRepositoryFactory(em);

        ProductRepository products =
                factory.getRepository(ProductRepository.class);

        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            List<Product> saved = products.saveAll(List.of(
                    new Product(
                            "KEY-001",
                            "Mechanical keyboard",
                            new BigDecimal("1200000"),
                            true
                    ),
                    new Product(
                            "MOU-001",
                            "Wireless mouse",
                            new BigDecimal("450000"),
                            true
                    ),
                    new Product(
                            "MON-001",
                            "24-inch monitor",
                            new BigDecimal("3500000"),
                            false
                    )
            ));

            tx.commit();

            System.out.println(
                    "Saved: " + saved.size() + " products"
            );

            em.clear();

            tx.begin();

            List<Product> active =
                    products
                        .findByActiveTrueOrderByPriceAscSkuAsc();

            PageRequest request = PageRequest.of(
                    0,
                    1,
                    Sort.by("price").ascending()
                        .and(Sort.by("sku").ascending())
            );

            Page<Product> firstPage =
                    products.findByActiveTrue(request);

            System.out.println(
                    "Active SKUs: "
                            + active.stream()
                                .map(Product::getSku)
                                .toList()
            );

            System.out.println(
                    "First page: "
                            + firstPage.getContent().stream()
                                .map(Product::getSku)
                                .toList()
            );

            System.out.println(
                    "Total active: "
                            + firstPage.getTotalElements()
            );

            tx.commit();
        } catch (RuntimeException failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }

            throw failure;
        }
    }
}
```

### 7.1. Resource Flow

```text
Create EntityManagerFactory
    |
    +-- Create EntityManager
    |      |
    |      +-- Create JpaRepositoryFactory
    |      |
    |      +-- Obtain ProductRepository proxy
    |      |
    |      +-- Transaction 1: save fixtures, commit
    |      |
    |      +-- Clear persistence context
    |      |
    |      +-- Transaction 2: query, commit
    |      |
    |      +-- Close EntityManager
    |
    +-- Close EntityManagerFactory
```

The repository is used while the EntityManager remains open. The factory does not take ownership of closing the EntityManager you passed in.

The example intentionally uses two transactions: data is committed in the seeding step, then read in the subsequent transaction. If the read step fails, rolling back the read transaction does not undo the already committed seeding transaction.

### 7.2. Expected Output

Aside from startup and SQL logs, the meaningful program output is:

```text
Saved: 3 products
Active SKUs: [MOU-001, KEY-001]
First page: [MOU-001]
Total active: 2
```

Do not hardcode generated IDs or exact SQL strings. Those details can depend on provider, dialect, and version.

The factory still creates derived queries and pagination even without an ApplicationContext. The condition is that domain metadata, store implementation, and required resources already exist.

## 8. Transactions Do Not Appear Automatically from Interface Annotations

### 8.1. Direct Repository Factory and the Bean Path Are Not Identical

In a Spring application, the repository registration infrastructure can attach transaction-related interceptors and post-processors.

When using only:

```java
new JpaRepositoryFactory(em)
        .getRepository(ProductRepository.class);
```

do not assume that the entire transaction-integration chain of a repository bean has been wired up.

The `@Transactional` annotation requires a corresponding processing mechanism. Placing the annotation on an implementation or interface does not automatically start a transaction in a standalone Java program.

The example uses `EntityTransaction` explicitly so write and read boundaries do not rely on that assumption.

### 8.2. Why Can save Report That a Transaction Is Required?

A repository proxy may exist and Java methods may be callable, yet persist, merge, or flush still require an active transaction.

If you invoke a write outside a transaction in this resource-local configuration, you may hit an error requiring a transaction. The fix is to establish proper transaction boundaries, not to add `@Repository` or `@Transactional` and leave them unprocessed.

### 8.3. Can Spring's Transaction Infrastructure Be Used Without a Context?

You can program directly with explicitly instantiated and configured transaction components, such as an appropriate transaction manager and TransactionTemplate.

However, all components must coordinate over the same resource. Do not start a transaction on an EntityManager managed via one mechanism and then call a repository holding a different independent EntityManager assuming they are the same.

This lesson uses direct JPA transactions to avoid mixing two resource management mechanisms. If you choose another mechanism, design clearly how the repository obtains the resource participating in that transaction.

## 9. How Much of the Shared Contract Still Works?

With the simple configuration of the example:

| Capability | Why it can be used |
| --- | --- |
| Standard CRUD | Factory integrates JPA's base implementation |
| Derived queries | Interface and domain metadata suffice to parse and build queries |
| Page, Pageable, Sort | Shared contracts are translated by Spring Data JPA into matching queries |
| Simple default methods | Have a Java body for the proxy to dispatch |
| Store-supported projections | Usable when the query and projection shape fit |
| Repository metadata | Domain type and ID type are inferred from the concrete interface |

However, do not treat this table as a guarantee that every query form or projection runs without additional configuration.

Features referencing beans, extended evaluation contexts, or other application components must be examined separately.

The factory does not read intent from your configuration class names. It only uses what is supplied and the defaults genuinely belonging to that factory path.

## 10. Registering Fragments Explicitly Outside the Container

### 10.1. Custom Need

Suppose you need to retrieve the highest price among active products:

```java
package example.standalone;

import java.math.BigDecimal;

public interface ProductPriceLookup {

    BigDecimal highestActivePrice();
}
```

JPA implementation:

```java
package example.standalone;

import java.math.BigDecimal;

import jakarta.persistence.EntityManager;

public class ProductPriceLookupImpl
        implements ProductPriceLookup {

    private final EntityManager entityManager;

    public ProductPriceLookupImpl(
            EntityManager entityManager
    ) {
        this.entityManager = entityManager;
    }

    @Override
    public BigDecimal highestActivePrice() {
        BigDecimal result = entityManager.createQuery(
                "select max(p.price) from Product p "
                        + "where p.active = true",
                BigDecimal.class
        ).getSingleResult();

        return result == null ? BigDecimal.ZERO : result;
    }
}
```

The concrete repository extends ProductPriceLookup alongside JpaRepository. Keep the existing query methods:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long>,
                ProductPriceLookup {

    // Keep the methods declared in the previous section.
}
```

This declaration is an extended replacement for the earlier interface, not a second ProductRepository with a duplicate name.

### 10.2. Passing the Implementation to the Factory

```java
import org.springframework.data.repository.core.support.RepositoryComposition.RepositoryFragments;

ProductPriceLookup custom =
        new ProductPriceLookupImpl(em);

RepositoryFragments fragments =
        RepositoryFragments.just(custom);

ProductRepository products = factory.getRepository(
        ProductRepository.class,
        fragments
);
```

Put this repository creation in place of the original getRepository call when practicing fragments, then call `highestActivePrice()` inside an appropriate read transaction.

With the fixture data, the highest price of an active product is 1,200,000 VND. Product MON-001 priced at 3,500,000 is excluded because active is false.

### 10.3. Difference from Fragment Discovery via Application Configuration

In this direct creation path, the program instantiates the implementation and supplies it to the factory.

Do not rely on the assumption that naming a class ProductPriceLookupImpl causes a standalone factory to scan packages, instantiate it, and inject EntityManager automatically.

Fragment implementations also use resources you manage. Transaction or injection annotations on an object constructed via new do not take effect without corresponding supporting infrastructure.

## 11. Comparing with MongoRepositoryFactory

### 11.1. MongoDB Domain and Repository

In a separate MongoDB example, suppose the domain is:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("factory_customers")
public class CustomerDocument {

    @Id
    private String id;

    private String email;

    private boolean active;

    public CustomerDocument() {
    }

    public CustomerDocument(
            String id,
            String email,
            boolean active
    ) {
        this.id = id;
        this.email = email;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public boolean isActive() {
        return active;
    }
}
```

```java
import java.util.Optional;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerDocumentRepository
        extends MongoRepository<CustomerDocument, String> {

    Optional<CustomerDocument> findByEmail(String email);
}
```

Each public type still resides in its own file. This is a MongoDB domain, not reusing JPA entity annotations from the previous example.

### 11.2. Creating the Corresponding Infrastructure and Factory

With a compatible synchronous MongoDB driver and Spring Data MongoDB, the following sits inside a program method:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.repository.support.MongoRepositoryFactory;

try (MongoClient client = MongoClients.create(
        "mongodb://localhost:27017"
)) {
    MongoTemplate template = new MongoTemplate(
            client,
            "repository_factory_demo"
    );

    MongoRepositoryFactory factory =
            new MongoRepositoryFactory(template);

    CustomerDocumentRepository customers =
            factory.getRepository(
                    CustomerDocumentRepository.class
            );

    CustomerDocument saved = customers.save(
            new CustomerDocument(
                    "demo-C001",
                    "mai@example.com",
                    true
            )
    );

    System.out.println("Saved: " + saved.getId());

    CustomerDocument found = customers
            .findByEmail("mai@example.com")
            .orElseThrow();

    System.out.println(found.getEmail());
}
```

The example requires a MongoDB server running at the configured address. The factory does not start a server automatically. Use a database and collection dedicated to practice.

Email is a search criterion in the example; it does not automatically carry a uniqueness constraint just because the method returns Optional. Ensure test data contains only one matching result or design indexes/constraints per business rules.

### 11.3. Similarities and Differences

| Aspect | JPA | MongoDB |
| --- | --- | --- |
| Proxy creation API | `getRepository(interface)` | `getRepository(interface)` |
| Primary infrastructure passed to factory | EntityManager | MongoOperations |
| Domain mapping | JPA entity | MongoDB document |
| Self-created resources to manage | EntityManager, EntityManagerFactory | MongoClient and related resources |
| Example transaction | Resource-local EntityTransaction | No automatic multi-operation transaction from factory alone |
| Provider/driver | JPA provider and JDBC driver | MongoDB driver |

The MongoDB snippet does not promise that the save followed by find executes inside a multi-operation transaction. If business logic requires MongoDB transactions, prepare appropriate infrastructure, sessions, and deployment conditions.

Do not pass a MongoRepository to JpaRepositoryFactory expecting Commons to convert EntityManager into MongoTemplate. Shared contracts do not replace store factories and access paths.

## 12. Integrations to Prepare Explicitly Without a Container

### 12.1. Auditing

Annotations like `@CreatedDate` or `@CreatedBy` express metadata roles. Having annotations and a repository proxy alone is not enough to prove auditing is properly activated.

You must prepare the store's auditing mechanism, time or auditor sources when needed, and corresponding callbacks/listeners.

Distinguish this from JPA callbacks defined directly on an entity: the provider can still execute lifecycle callbacks per mapping without an ApplicationContext. However, a listener depending on Spring beans or other Spring infrastructure must be integrated separately.

Do not conclude “without a context, every callback disappears,” nor conclude that every auditing annotation works automatically.

### 12.2. Dependency Injection and Bean References in Expressions

A fragment constructed via new must receive dependencies through code you write. Fields annotated with Autowired are not injected automatically.

A query or expression referencing a bean in the container also requires a corresponding bean-resolution environment. In a program without a BeanFactory, you cannot assume bean names will be resolved automatically.

The examples in this lesson avoid that dependency via constructors and explicitly passed objects.

### 12.3. Exception Translation

Spring's repository registration path may be augmented with exception-translation infrastructure per application configuration.

A direct factory does not guarantee reproducing that entire post-processor setup automatically. Some layers may still translate exceptions through their own mechanisms, but do not assume every JPA/provider exception surfaces identically to a fully configured repository bean.

When handling errors, inspect the actual exception types and causes in your standalone program.

### 12.4. Event Publication and Other Post-Processors

If the application relies on domain event publication, custom interceptors, or container-registered extensions, determine how they attach to the direct factory path.

Identical interfaces do not prove that the proxy and post-processor chain is identical across both environments.

Choose direct creation when integration scope is clear enough to manage. When you need to rebuild many Spring application mechanisms, a small context may be easier to organize.

## 13. Lifecycle Management and Thread Sharing

### 13.1. Factories Do Not Extend Resource Lifetimes

A repository retains a reference to the provided infrastructure. Once EntityManager is closed, do not continue using the repository bound to it to issue queries.

Similarly, closing a program-owned MongoClient prevents operations needing that client from functioning normally.

Keeping a repository reference in a static variable does not bring the underlying resource back to life.

### 13.2. EntityManager Is Not a Freely Shared Resource

A regular EntityManager must not be used concurrently across arbitrary threads. A repository created with that EntityManager inherits the same constraint.

An easy-to-follow pattern for standalone programs is to create an EntityManager per unit of work, create the repository bound to it, complete the transaction, and then close the resource.

EntityManagerFactory usually has a longer lifetime and can serve to create EntityManagers. There is no need to rebuild the entire persistence factory for every record.

Do not assume every repository of every store follows the same thread-sharing rules. With MongoDB, MongoClient and MongoTemplate have different lifecycle models; rely on the contracts of the actual components.

### 13.3. Lazy Data After Closing Resources

In JPA, a lazy entity or association may need an active persistence context to load data. Returning an object and closing EntityManager can cause subsequent access steps to fail.

The Product in this example has only simple properties, so do not use it as evidence that every domain with relationships is safe after closing the context.

If results need to cross resource boundaries, determine which data must be read and map it to a DTO within the appropriate scope.

## 14. Diagnosing Errors by Layer

| Symptom | Layer to inspect |
| --- | --- |
| JpaRepositoryFactory not found | Spring Data JPA dependency and version |
| Persistence unit not found | Resource path, unit name, packaging configuration |
| Provider or driver not found | Runtime dependencies and classpath |
| Domain is not a managed type | Entity mapping and class list in persistence unit |
| Cannot resolve generic domain | Interface passed to getRepository is not concrete or is declared incorrectly |
| Data write reports transaction required | Actual transaction boundaries, not just annotations |
| Fragment has no implementation | Was the implementation instance passed to the factory |
| Derived query reports wrong property | Java property name on domain and method signature |
| Repository fails after closing EntityManager | Repository lifetime exceeds resource lifetime |
| Annotation does not trigger expected behavior | Missing corresponding processor, callback, or post-processor |

Do not solve every issue by mechanically adding an ApplicationContext. Identify what is actually missing first.

Conversely, do not force direct factory usage if real requirements depend heavily on container infrastructure the program does not supply.

## 15. Practice Exercises to Check Understanding

### Exercise 1: Run the Standalone JPA Flow

In an environment with appropriate dependencies prepared, run the program and verify:

- Three products are saved.
- The active query returns MOU-001 then KEY-001.
- The first page of size 1 contains MOU-001.
- Total active products is 2.
- EntityManager and EntityManagerFactory are closed at the end.

This result verifies the specific configuration path of the lesson, not that every Spring Data option is automatically enabled.

### Exercise 2: Observe Transactions

In a separate test variant, try invoking a write operation without starting a transaction.

Explain the error based on JPA resources, then restore explicit transaction boundaries. Do not treat adding an unprocessed annotation as proof of a fix.

### Exercise 3: Add a Fragment

Extend the repository with ProductPriceLookup, pass ProductPriceLookupImpl via RepositoryFragments, and confirm the highest price of active products is 1,200,000 VND.

Explain why simply naming a class ending in Impl is not enough to replace passing the object in this direct flow.

### Exercise 4: Check Resource Ownership

Redraw the creation and closing order of resources. Identify who is responsible for rollback on errors and who owns EntityManager.

If a repository is returned from a method yet EntityManager is closed before the caller uses it, explain why that lifecycle design is inappropriate.

### Exercise 5: Switch Stores

Keep the requirement of reading a domain by property, but switch to the MongoDB example. List what stays the same at the contract level and what must change at the mapping, factory, connection, and transaction levels.

Do not merely swap factory imports while leaving all JPA infrastructure intact.

## 16. Principles to Keep

Creating repositories outside ApplicationContext means using Spring Data infrastructure programmatically: supplying store resources, selecting the right factory, creating proxies for concrete interfaces, and managing remaining integrations explicitly.

Commons supplies the repository creation foundation and shared contracts. The store's factory turns them into a repository capable of accessing data. Transactions, auditing, fragments, exception translation, and resource lifecycles must be prepared according to the execution path you actually choose.

# Choosing the Right Template, Factory, and Transaction Manager for Each Module

## Lesson Objectives

In a multi-store application, properly identifying a repository solves only part of the configuration. The repository must also use the right execution mechanism, the right data source, and the right transaction manager.

A JPA repository can be identified accurately and still connect to the wrong entity manager factory. A MongoTemplate can access the right database yet fail to participate in the transaction expected by a service if the transaction manager uses a different database factory.

This lesson belongs to the **Multiple Stores** chapter of the SPRING_DATA_COMMONS module. After this lesson, you will be able to:

- Distinguish a factory that creates repositories from a factory that provides storage infrastructure.
- Choose the data access API appropriate for the module.
- Bind a JPA repository to a specific entity manager factory and transaction manager.
- Bind a MongoDB repository to a specific MongoTemplate.
- Ensure custom code uses the same infrastructure as the repository.
- Recognize the limits of local transactions and differences between imperative and reactive models.

Commons provides shared abstractions and infrastructure. Connection, mapping, and transaction choices must still follow the mechanisms of each storage module.

## 1. Tracing a Complete Binding Chain

You can analyze a repository along the chain:

~~~text
Repository interface
    -> module repository factory
    -> execution API or template
    -> data source factory/connection
    -> actual database

Transactional service method
    -> selected transaction manager
    -> resource managed by that manager
~~~

Both branches must meet at the right resource if operations are to participate in the expected transaction.

For example:

~~~mermaid
flowchart TD
    A["OrderRepository"] --> B["JPA repository factory"]
    B --> C["EntityManager"]
    C --> D["ordersEntityManagerFactory"]
    D --> E["ordersDataSource"]
    F["ordersTransactionManager"] --> D
    G["AuditRecordRepository"] --> H["MongoDB repository factory"]
    H --> I["auditMongoTemplate"]
    I --> J["auditMongoDatabaseFactory"]
    K["auditMongoTransactionManager"] --> J
~~~

Arrows represent responsibility links. They are not a commitment regarding bean creation order or all internal interceptors.

Clear bean names help human readers trace links, but names alone are not enough. You must verify the referenced object and the data source it actually represents.

## 2. Different Kinds of Factories Exist

| Concept | Example | Responsibility |
| --- | --- | --- |
| Repository creation factory/factory bean | JpaRepositoryFactory, JpaRepositoryFactoryBean | Builds JPA repositories and call-handling mechanisms. |
| Repository creation factory/factory bean | MongoRepositoryFactory, MongoRepositoryFactoryBean | Builds MongoDB repositories. |
| JPA persistence infrastructure | EntityManagerFactory | Creates or supplies EntityManagers for a persistence unit. |
| MongoDB infrastructure | MongoDatabaseFactory | Provides the database and supports resources/sessions under MongoDB mechanisms. |
| Spring FactoryBean building JPA infrastructure | LocalContainerEntityManagerFactoryBean | Integrates EntityManagerFactory construction into the container. |

Even though they share the word "factory," these objects are not interchangeable.

In JPA:

- `entityManagerFactoryRef` points to the EntityManagerFactory product bean.
- `repositoryFactoryBeanClass` selects the factory bean class used to create repositories.
- Those two configurations solve two different needs.

Typically, to point a group of JPA repositories at another datasource, you configure the matching entity manager factory and transaction manager. You do not need to write a new repository factory just because there are multiple databases.

In MongoDB, choosing another template likewise does not mean replacing MongoRepositoryFactoryBean with a custom implementation.

## 3. Choosing the Module's Proper Data Access API

| Module/mechanism | Commonly used API or template | Related resource and transaction |
| --- | --- | --- |
| JPA | EntityManager | EntityManagerFactory; typically JpaTransactionManager for local JPA transactions. |
| Imperative MongoDB | MongoTemplate or MongoOperations | MongoDatabaseFactory; MongoTransactionManager when using compatible MongoDB transactions. |
| Spring Data JDBC | JdbcAggregateTemplate and matching JDBC infrastructure | DataSource; appropriate JDBC transaction manager. |
| R2DBC | R2dbcEntityTemplate or R2dbcEntityOperations | ConnectionFactory; R2dbcTransactionManager. |
| Reactive MongoDB | ReactiveMongoTemplate or ReactiveMongoOperations | ReactiveMongoDatabaseFactory; ReactiveMongoTransactionManager. |

There is no single Commons template that automatically understands every mapping, query, and transaction across all stores.

JPA repositories use EntityManager via JPA mechanisms. There is no need to search for a generic template named like MongoTemplate to configure JPA.

Modules can share Pageable, Sort, projections, or repository metadata, yet that is contract sharing, not interchangeability of the underlying execution objects.

## 4. Preparing the JPA and MongoDB Example

This example contains two pieces of data:

- Orders stored in a relational database.
- Audit records stored in MongoDB.

Package layout:

~~~text
com.example.multistore
    order
        domain
            PurchaseOrder
        repository
            OrderRepository
    audit
        document
            AuditRecord
        repository
            AuditRecordRepository
    config
        OrdersJpaConfiguration
        AuditMongoConfiguration
    service
        OrderService
        AuditService
~~~

Assume the project has a compatible dependency set and two foundational connection beans:

| Prepared bean | Type | Meaning |
| --- | --- | --- |
| ordersDataSource | DataSource | Connection to the orders database. |
| auditMongoDatabaseFactory | MongoDatabaseFactory | Connection and database used for audit data. |

Connection configuration is supplied per environment. The following snippets focus on wiring repositories, resources, and transactions.

The JPA example uses Jakarta Persistence with Hibernate. The order schema is prepared beforehand; the illustrative configuration validates the schema rather than auto-creating data or tables.

### 4.1. Order Entity

File `order/domain/PurchaseOrder.java`:

~~~java
package com.example.multistore.order.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }
}
~~~

The ID generation strategy must match the actual database. This mapping does not automatically become a MongoDB mapping.

### 4.2. Audit Document

File `audit/document/AuditRecord.java`:

~~~java
package com.example.multistore.audit.document;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "audit_records")
public class AuditRecord {

    @Id
    private String id;

    private String orderNumber;

    private String action;

    protected AuditRecord() {
    }

    public AuditRecord(String orderNumber, String action) {
        this.orderNumber = orderNumber;
        this.action = action;
    }

    public String getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public String getAction() {
        return action;
    }
}
~~~

OrderNumber is business data used to link the two sides. Having that same property on both models does not automatically create cross-store joins or transactions.

### 4.3. Two Repositories

File `order/repository/OrderRepository.java`:

~~~java
package com.example.multistore.order.repository;

import com.example.multistore.order.domain.PurchaseOrder;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
~~~

File `audit/repository/AuditRecordRepository.java`:

~~~java
package com.example.multistore.audit.repository;

import com.example.multistore.audit.document.AuditRecord;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface AuditRecordRepository
        extends MongoRepository<AuditRecord, String> {
}
~~~

Both interfaces and mappings properly reflect their modules. The next step is binding them to the right concrete infrastructure.

## 5. Binding JPA Repositories to a Persistence Unit and Transaction Manager

File `config/OrdersJpaConfiguration.java`:

~~~java
package com.example.multistore.config;

import com.example.multistore.order.domain.PurchaseOrder;
import com.example.multistore.order.repository.OrderRepository;
import jakarta.persistence.EntityManagerFactory;
import java.util.Map;
import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.orm.jpa.JpaTransactionManager;
import org.springframework.orm.jpa.LocalContainerEntityManagerFactoryBean;
import org.springframework.orm.jpa.vendor.HibernateJpaVendorAdapter;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
@EnableJpaRepositories(
    basePackageClasses = OrderRepository.class,
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager"
)
public class OrdersJpaConfiguration {

    @Bean(name = "ordersEntityManagerFactory")
    LocalContainerEntityManagerFactoryBean
            ordersEntityManagerFactory(
                    @Qualifier("ordersDataSource")
                    DataSource dataSource) {

        LocalContainerEntityManagerFactoryBean factory =
            new LocalContainerEntityManagerFactoryBean();

        factory.setDataSource(dataSource);
        factory.setPackagesToScan(
            PurchaseOrder.class.getPackageName()
        );
        factory.setPersistenceUnitName("ordersUnit");
        factory.setJpaVendorAdapter(
            new HibernateJpaVendorAdapter()
        );
        factory.setJpaPropertyMap(
            Map.of("hibernate.hbm2ddl.auto", "validate")
        );

        return factory;
    }

    @Bean(name = "ordersTransactionManager")
    JpaTransactionManager ordersTransactionManager(
            @Qualifier("ordersEntityManagerFactory")
            EntityManagerFactory entityManagerFactory) {

        return new JpaTransactionManager(entityManagerFactory);
    }
}
~~~

Key bindings:

1. OrderRepository's package belongs to this JPA repository region.
2. The repository uses the EntityManagerFactory named ordersEntityManagerFactory.
3. That factory manages entities in PurchaseOrder's package.
4. That factory uses ordersDataSource.
5. ordersTransactionManager is built on that exact EntityManagerFactory.

`@EnableTransactionManagement` enables proxy infrastructure for transaction annotations in this example configuration. A Boot application may already configure this part automatically; not every project needs to re-add the annotation.

The bean method returns LocalContainerEntityManagerFactoryBean, while the container supplies the EntityManagerFactory product when a dependency requests that type. The entityManagerFactoryRef reference must point to the persistence factory product, not be replaced with a repository factory name.

Because this example builds EntityManagerFactory manually, provider properties must be configured intentionally. Do not assume all of Boot's `spring.jpa.*` properties automatically apply to a manually constructed factory in every setup.

If there is another JPA datasource, create a matching group of bindings and a separate repository region. Renaming the transaction manager while keeping the wrong EntityManagerFactory will not achieve the desired isolation.

## 6. Binding Mongo Repositories to a Specific Template

File `config/AuditMongoConfiguration.java`:

~~~java
package com.example.multistore.config;

import com.example.multistore.audit.repository.AuditRecordRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(
    basePackageClasses = AuditRecordRepository.class,
    mongoTemplateRef = "auditMongoTemplate"
)
public class AuditMongoConfiguration {

    @Bean(name = "auditMongoTemplate")
    MongoTemplate auditMongoTemplate(
            @Qualifier("auditMongoDatabaseFactory")
            MongoDatabaseFactory databaseFactory) {

        return new MongoTemplate(databaseFactory);
    }

    @Bean(name = "auditMongoTransactionManager")
    MongoTransactionManager auditMongoTransactionManager(
            @Qualifier("auditMongoDatabaseFactory")
            MongoDatabaseFactory databaseFactory) {

        return new MongoTransactionManager(databaseFactory);
    }
}
~~~

Here:

- The MongoDB repository is created with auditMongoTemplate.
- The template uses auditMongoDatabaseFactory.
- The MongoDB transaction manager also uses that exact database factory bean.

Using the same factory is essential so the template participates in the session/transaction mechanism managed by the manager. Two separately constructed factories, even with identical URI settings, are not the same linked resource required by the application.

`mongoTemplateRef` is a link to the template, not a transaction manager name. Do not extrapolate from `@EnableJpaRepositories` attributes and assume an identical `transactionManagerRef` attribute for `@EnableMongoRepositories` in the API used here.

Registering MongoTransactionManager also does not mean every Mongo repository call runs inside a multi-operation transaction by default. Transaction boundaries must be opened using the corresponding mechanism.

The MongoDB server and topology must support the transactions being used; a typical standalone server does not provide the same multi-document transaction capability as an appropriately configured replica set or sharded cluster.

If multi-operation MongoDB transactions are not required, the application can still use templates/repositories with MongoDB's per-operation guarantees. Do not treat always creating a transaction manager as mandatory for every MongoDB access.

## 7. Selecting the Transaction Manager at the Service Boundary

In an application with multiple managers, declaring the name explicitly helps the service express which resource the business logic coordinates.

### 7.1. Order Write Service

~~~java
package com.example.multistore.service;

import com.example.multistore.order.domain.PurchaseOrder;
import com.example.multistore.order.repository.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(
        transactionManager = "ordersTransactionManager"
    )
    public PurchaseOrder create(String orderNumber) {
        return repository.save(
            new PurchaseOrder(orderNumber)
        );
    }
}
~~~

Both the service boundary and the repository configuration point to the order JPA stack.

### 7.2. Audit Write Service

~~~java
package com.example.multistore.service;

import com.example.multistore.audit.document.AuditRecord;
import com.example.multistore.audit.repository.AuditRecordRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditService {

    private final AuditRecordRepository repository;

    public AuditService(AuditRecordRepository repository) {
        this.repository = repository;
    }

    @Transactional(
        transactionManager = "auditMongoTransactionManager"
    )
    public AuditRecord record(
            String orderNumber,
            String action) {

        return repository.save(
            new AuditRecord(orderNumber, action)
        );
    }
}
~~~

Both services use `org.springframework.transaction.annotation.Transactional`. If you use a similarly named annotation from another namespace, check that annotation's API; do not assume it has an equivalent manager-selection attribute.

Transaction annotations take effect according to the configured interception mechanism. With standard proxies, calling an annotated method from another method within the same instance does not pass through the proxy to start a new transaction.

Evaluate transactions on calls that actually pass through the Spring bean, not merely from the presence of an annotation in source code.

## 8. Custom Code Must Use the Same Resource as the Repository

A repository may be wired properly while a custom fragment or adapter injects the default template. Then methods on the same API can unintentionally hit different sources.

### 8.1. Selecting the EntityManager of the Right Persistence Unit

A custom JPA component can use:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class OrderStatistics {

    @PersistenceContext(unitName = "ordersUnit")
    private EntityManager entityManager;

    @Transactional(
        transactionManager = "ordersTransactionManager",
        readOnly = true
    )
    public long countOrders() {
        return entityManager.createQuery(
            "select count(o) from PurchaseOrder o",
            Long.class
        ).getSingleResult();
    }
}
~~~

`ordersUnit` is the persistence unit name set in the factory configuration, not the transaction manager bean name.

Do not swap them arbitrarily:

- ordersEntityManagerFactory: persistence infrastructure bean name.
- ordersUnit: persistence unit name.
- ordersTransactionManager: transaction-coordinating manager name.

### 8.2. Selecting MongoTemplate with a Qualifier

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class AuditQueries {

    private final MongoTemplate template;

    public AuditQueries(
            @Qualifier("auditMongoTemplate")
            MongoTemplate template) {
        this.template = template;
    }
}
~~~

In a fragment, the template selection principle is the same. A fragment does not automatically inherit all injection choices solely because it is composed into a repository that has mongoTemplateRef.

If custom code needs to participate in a MongoDB transaction, it must be invoked within the appropriate boundary and use a template connected to the exact database factory managed by that manager.

## 9. @Primary, @Qualifier, and Ref Attributes Solve Different Tasks

| Mechanism | What it determines |
| --- | --- |
| @Primary | Preferred candidate in relevant default dependency-resolution situations. |
| @Qualifier | Specific bean selected at a matching injection point. |
| entityManagerFactoryRef | Persistence factory used for a JPA repository group. |
| transactionManagerRef in JPA configuration | Manager configured for a JPA repository group. |
| mongoTemplateRef | Template used to create a Mongo repository group. |
| @Transactional(transactionManager = ...) | Manager used to open the transaction boundary of the intercepted call. |

Putting @Primary on a template or manager does not rewrite all configured Ref attributes.

Conversely, a right Ref attribute on a repository does not automatically fix every injection in custom code or every transaction annotation on services.

When a project has multiple beans of the same type, use names and qualifiers deliberately. Do not treat "no more multiple-bean errors" as conclusive proof that the right data source was selected.

A configuration can select a bean of valid type yet wrong resource. That error may not appear at startup.

## 10. When Do You Need to Replace the Repository Factory?

Most multi-store configurations only require:

- Choosing interfaces and mappings matching the module.
- Separating repository regions.
- Wiring the right template or persistence factory.
- Selecting the corresponding transaction manager.

`repositoryFactoryBeanClass` is useful when genuinely extending repository creation mechanisms according to the module's requirements and contracts. It is not a switch that turns a JPA repository into a Mongo repository.

Using a factory bean from another module can make metadata, constructors, mappings, and query strategies incompatible. Commons providing a shared foundation does not make concrete factories arbitrarily swappable components.

Also distinguish replacing a repository factory from replacing a base implementation. A requirement to add shared behavior can use a fragment or suitable base class without rebuilding the entire factory.

When extending, still preserve proper resource bindings. A custom factory does not fix a misselected transaction manager or template on its own.

## 11. One Transaction Manager Does Not Create an Atomic Cross-Store Transaction

Consider a method opened by ordersTransactionManager that internally both saves an order and calls MongoTemplate to write an audit record.

The annotation only selects the JPA manager for that boundary. It does not automatically turn two data stores into a single shared transaction.

Possible outcomes depending on execution path and configuration:

| Situation | Consequence to evaluate |
| --- | --- |
| Mongo writes successfully, then JPA rolls back later. | An audit record exists for an order that was not committed. |
| JPA completed in an earlier boundary, Mongo write fails. | Order exists, yet audit data is missing. |
| Two managers open two local transactions. | Two commit/rollback scopes exist; no global atomic guarantee. |

Moving the second write to REQUIRES_NEW also does not create cross-store atomicity. It changes the boundary of a supported transaction, rather than providing a unified commit mechanism across systems.

If business logic requires coordinating multiple stores, design data consistency and failure handling. Depending on requirements, the application may use a primary source of truth followed by synchronization, an outbox, or an appropriate orchestration mechanism.

The specific choice belongs to system design. Choosing the right manager remains necessary, yet only proves that a local transaction manages its own resource properly.

## 12. Keeping Imperative and Reactive Models Consistent

In the module selection table, reactive managers are not alternative names for imperative managers.

- JPA typically uses synchronous APIs, EntityManager, and corresponding thread-bound transactions.
- R2DBC uses reactive APIs and transactions bound to the reactive context.
- MongoDB has separate templates and transaction managers for both models.

Do not pick R2dbcTransactionManager for a JPA flow solely because both access a relational database.

Similarly, a reactive Mongo repository needs matching reactive infrastructure. Picking an imperative MongoTemplate and expecting a reactive transaction to automatically wrap those operations is an inconsistent configuration.

Calling `block()` to extract a value from a publisher does not make a reactive resource join a JPA transaction. Execution model transitions must be designed, not inferred from shared repository abstractions.

## 13. Analyzing Common Errors

| Symptom | Where to check |
| --- | --- |
| JPA repository reports domain is not managed. | Which EntityManagerFactory is the repository using; does that factory scan the right entities? |
| Default infrastructure bean not found. | Do Ref names match declared bean names? |
| Mongo repository accesses the wrong database. | Which template does mongoTemplateRef point to; which database factory does the template use? |
| Custom code sees different data than CRUD methods. | Did a fragment/adapter inject the wrong template or EntityManager? |
| Multiple transaction managers exist and call's manager is unclear. | Transaction annotations, default configurations, and transactionManagerRef of the repository group. |
| An operation fails to roll back as expected. | Are the resource, manager, proxy call path, and commit boundary right? |
| Mongo transaction does not work. | Do template and manager use the same factory; are server/topology and session suitable? |
| No startup error, yet accesses wrong data. | Bean of right type may point to wrong source; cross-check the actual target. |
| Metadata or query errors after swapping factory. | Does the custom factory match the module and dependency set? |

A manager error may not appear as "transaction manager not found." If the chosen bean exists yet manages a different resource, the call may fail to join the transaction scope you assumed, or some operations may open another scope under the module's mechanisms.

Therefore, trace resource bindings all the way through rather than only checking for a bean with a matching name.

## 14. Configuration Cross-Check Table for the Example

| Component | JPA Orders | MongoDB Audits |
| --- | --- | --- |
| Repository | OrderRepository | AuditRecordRepository |
| Domain | PurchaseOrder | AuditRecord |
| Repository factory | Default JPA mechanism. | Default MongoDB mechanism. |
| Execution API | EntityManager. | auditMongoTemplate. |
| Resource factory | ordersEntityManagerFactory. | auditMongoDatabaseFactory. |
| Connection target | ordersDataSource and its database. | Database supplied by the MongoDB factory. |
| Transaction manager | ordersTransactionManager. | auditMongoTransactionManager when business logic uses MongoDB transactions. |
| Custom code | EntityManager of ordersUnit. | Template qualified with auditMongoTemplate. |

When verifying in a practical application, observe separately:

1. Repositories are registered into the right module.
2. Ref beans exist and point to the right objects.
3. A data operation reaches the right source.
4. A rollback scenario affects the right local resource.
5. Requirements spanning two stores have their own failure-handling policy.

A succeeding call does not automatically test rollback. A rollback in JPA also does not prove MongoDB rolled back alongside it.

## 15. Practice Exercises

### Exercise 1: Finding the Broken Link

OrderRepository is configured to use ordersEntityManagerFactory, yet ordersTransactionManager was created from a reporting store's EntityManagerFactory.

Identify the misaligned binding chain and propose a consistent configuration. Explain why merely renaming the manager bean does not solve the problem.

### Exercise 2: Two MongoTemplates

An application has auditMongoTemplate and archiveMongoTemplate. The audit repository properly picks auditMongoTemplate, yet a fragment injects MongoTemplate without a qualifier.

Identify the information needed at the injection point and the condition for the fragment to participate in the same MongoDB transaction as the rest.

### Exercise 3: Distinguishing Three JPA Names

Explain the distinct roles of:

- ordersEntityManagerFactory.
- ordersUnit.
- ordersTransactionManager.

Indicate which name is used in entityManagerFactoryRef, which in @PersistenceContext, and which in @Transactional.

### Exercise 4: Evaluating a Cross-Store Requirement

A service must save an order and write an audit in MongoDB. The author assumes choosing ordersTransactionManager on the method guarantees both roll back together.

Point out the actual scope of that manager and the inconsistent outcomes that can occur. Then identify the type of data coordination policy the business needs before selecting an implementation solution.

A correct configuration does not just have enough templates, factories, and transaction managers. Those components must be connected into a consistent chain for each module, and services must reflect the exact resource scope each transaction actually manages.
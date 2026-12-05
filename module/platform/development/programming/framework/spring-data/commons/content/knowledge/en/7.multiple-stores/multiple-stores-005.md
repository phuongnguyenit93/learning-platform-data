# Domain Models with Annotations from Multiple Stores and Ambiguity

## 1. One Class with Two Annotations Does Not Automatically Create a Clear Storage Strategy

When an application uses Spring Data JPA and Spring Data MongoDB together, you might want to reuse a single Customer class for both:

```java
@jakarta.persistence.Entity
@org.springframework.data.mongodb.core.mapping.Document("customers")
public class Customer {
    // Common properties.
}
```

Java accepts this declaration. From it, however, you cannot conclude that:

- Each repository is automatically assigned to a single store.
- A save call automatically decides whether to write to SQL or MongoDB based on the data.
- A single save synchronizes both stores.
- Both mapping systems share the same understanding of IDs, versions, and relationships.
- A transaction will automatically span both technologies.

In the **SPRING_DATA_COMMONS** module, repositories are shared abstractions. When multiple store modules exist, the infrastructure still needs to determine which factory is responsible for each concrete repository.

This lesson focuses on one source of ambiguity: **a domain carrying identification signals for multiple stores**, especially when repository scanning scopes overlap.

## 2. Distinguishing Four Independent Decisions

| Decision | Question |
| --- | --- |
| Repository discovery | Which interfaces are repositories to be processed? |
| Repository-to-module assignment | Does the JPA or MongoDB factory create the proxy for that interface? |
| Domain mapping | How are the class and properties mapped to a table/document? |
| Resource selection | Which EntityManagerFactory or MongoTemplate does the repository use? |

A domain annotation can participate in both mapping and store identification. However, it does not replace all four decisions.

For example, separating JPA repositories from MongoDB repositories does not yet prove the JPA repository points to the right EntityManagerFactory when the application has multiple relational data sources.

Similarly, an entity validly recognized by JPA does not automatically make a generic CrudRepository a JPA-only candidate if the domain simultaneously carries signals of another store.

## 3. Why Do Multiple Stores Require Stricter Identification?

### 3.1. Commons Provides Contracts Understood by Multiple Modules

A repository can declare:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

CrudRepository belongs to Commons. This parent interface itself does not say whether data lives in an SQL table or a MongoDB collection.

When multiple store-specific repository infrastructures participate together, Spring Data enters a stricter repository configuration mechanism, commonly called strict repository configuration.

Modules use signals such as:

- The repository extending a module-specific interface.
- The domain having annotations the module uses for identification.
- Active scanning scopes and configuration filters.

Identification details must be read per module and version. What matters is that there is no global rule saying "every CrudRepository belongs to whichever store appears first in dependencies."

### 3.2. Signals Can Match Multiple Modules Simultaneously

With a Customer having both Entity and Document:

```text
CustomerRepository
    |
    +-- CrudRepository<Customer, String>
                    |
                    v
                 Customer
                    |
                    +-- @Entity   -> signal JPA can recognize
                    |
                    +-- @Document -> signal MongoDB can recognize
```

If both scans see CustomerRepository, the same candidate can be accepted by multiple modules.

Adding more annotations does not always make information clearer. In this case, it can cause multiple modules to see sufficient signals to process it.

### 3.3. Annotation Order Implies No Precedence

These two declarations:

```java
@Entity
@Document("customers")
```

and:

```java
@Document("customers")
@Entity
```

do not express a precedence order of "JPA first" or "MongoDB first."

Annotation names, order on a class, and dependency order are not a dynamic store-selection mechanism for individual calls.

## 4. A Complete Illustrative Example of the Ambiguity

### 4.1. A Class Carrying Mappings for Both Stores

```java
package example.customer.shared;

@jakarta.persistence.Entity
@jakarta.persistence.Table(name = "customers")
@org.springframework.data.mongodb.core.mapping.Document("customers")
public class Customer {

    @jakarta.persistence.Id
    @org.springframework.data.annotation.Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

The String ID is application-assigned in this example so as not to mix in questions about ID generators. The two ID annotations come from different sources and serve two different mapping systems.

This is an example for risk analysis, not a recommended starting structure for a multi-store application.

### 4.2. A Repository Based Only on Commons

```java
package example.customer.shared;

import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);
}
```

### 4.3. Both Scans See the Same Interface

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableJpaRepositories(
        basePackages = "example.customer.shared"
)
@EnableMongoRepositories(
        basePackages = "example.customer.shared"
)
public class MixedRepositoryConfiguration {
}
```

This example assumes the required JPA and MongoDB infrastructure is already prepared. It simply highlights that both scans can process the same repository.

The outcome can be a bean registration conflict or related initialization/configuration errors. Do not rely on a fixed message or registration order across all versions.

If configuration allows bean overriding, the application progressing further during startup does not prove the repository was assigned properly. One registration may have shadowed the other.

## 5. Store-Specific Interfaces Help Identification but Are Not Global Exclusions

A common improvement is to use store interfaces:

```java
public interface CustomerJpaRepository
        extends org.springframework.data.jpa.repository.JpaRepository<
                Customer, String> {
}
```

```java
public interface CustomerMongoRepository
        extends org.springframework.data.mongodb.repository.MongoRepository<
                Customer, String> {
}
```

These parent interfaces express intent more clearly than generic CrudRepository. However, do not infer that merely extending JpaRepository always prevents the MongoDB module from recognizing a domain with Document.

### 5.1. Identification Signals Are Not Necessarily Mutually Exclusive

A module can accept a candidate via a store-specific interface **or** via annotations on the domain.

If both scans still overlap and Customer still carries both annotations, domain signals can continue to make another module view the candidate as eligible.

Therefore, your design should combine:

1. An interface expressing the store.
2. A domain with unambiguous mapping.
3. Non-overlapping scanning scopes without unintended overlap.
4. Properly configured store resources.

Do not treat any single one of these four items as an absolute fix for every configuration.

### 5.2. Interface Names Do Not Carry the Same Meaning as Parent Interfaces

The name CustomerJpaRepository is just a Java name if it still extends a Commons contract with no additional configuration.

Similarly, a package name containing mongo does not automatically activate MongoDB if scanning configuration still covers the entire application in an overlapping manner.

Names help human readers understand the design. The configuration and metadata actually used by the infrastructure govern registration.

## 6. Distinguishing Similarly Named Annotations

| Item | JPA | MongoDB |
| --- | --- | --- |
| Typical domain annotation | `jakarta.persistence.Entity` | `org.springframework.data.mongodb.core.mapping.Document` |
| ID annotation | `jakarta.persistence.Id` | `org.springframework.data.annotation.Id` |
| Storage location mapping | Table and relational mappings via JPA | Collection and document mappings |
| Access infrastructure | EntityManager/JPA provider | MongoOperations/MongoDB driver |

A mistaken import can leave a domain missing the mapping expected by a store. Yet fixing an ID import does not automatically solve all repository assignment issues.

Shared auditing annotations such as CreatedDate and LastModifiedDate are also not a unique mechanism determining whether a repository belongs to JPA or MongoDB.

When reading errors, use fully qualified package names to distinguish them. Short names like Id or Document are insufficient to describe which technology is being configured.

## 7. Controllable Design: Separating Business Domain from Storage Models

A clear direction is to separate three roles:

```text
example.customer.domain
    Customer

example.customer.persistence.jpa
    CustomerEntity
    CustomerJpaRepository

example.customer.persistence.mongo
    CustomerReadDocument
    CustomerReadRepository

example.customer.config
    CustomerRepositoryConfiguration
```

The business domain does not need to carry annotations from multiple stores simultaneously. The JPA and MongoDB models can represent the same customer while serving different storage needs.

| Model | Role in the example |
| --- | --- |
| Customer | Business data used for exchange within the application |
| CustomerEntity | Customer state stored in the relational database |
| CustomerReadDocument | Representation serving reads or lookups in MongoDB |

Separating classes does not necessarily force a complex architecture. What needs to be kept clear is each class's mapping ownership.

## 8. Example of Separate Models for Each Store

### 8.1. Domain Without Storage Annotations

Example using Java 17:

```java
package example.customer.domain;

public record Customer(
        String customerCode,
        String email
) {
}
```

CustomerCode is a stable business code linking representations. It does not have to match the persistence ID type of every store.

### 8.2. JPA Entity

```java
package example.customer.persistence.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class CustomerEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
            name = "customer_code",
            nullable = false,
            unique = true
    )
    private String customerCode;

    @Column(nullable = false)
    private String email;

    protected CustomerEntity() {
    }

    public CustomerEntity(
            String customerCode,
            String email
    ) {
        this.customerCode = customerCode;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getEmail() {
        return email;
    }
}
```

The Long ID is assigned by the relational database. CustomerCode has a uniqueness constraint per the JPA mapping in this example; actual schema/constraint creation still needs to be managed according to the environment.

Because the entity has no Document annotation, it exposes no MongoDB mapping signals on this class itself.

### 8.3. JPA Repository

```java
package example.customer.persistence.jpa;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerJpaRepository
        extends JpaRepository<CustomerEntity, Long> {

    Optional<CustomerEntity> findByCustomerCode(
            String customerCode
    );
}
```

The repository's domain type is CustomerEntity. Do not use the business Customer record as an entity just because its name resembles the concept being saved.

### 8.4. MongoDB Document

```java
package example.customer.persistence.mongo;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customer_views")
public class CustomerReadDocument {

    @Id
    private String customerCode;

    private String email;

    public CustomerReadDocument() {
    }

    public CustomerReadDocument(
            String customerCode,
            String email
    ) {
        this.customerCode = customerCode;
        this.email = email;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getEmail() {
        return email;
    }
}
```

In this document, customerCode is the property mapped as the MongoDB identifier. The repository uses String as its ID.

The identifier property name does not have to be `id` when mapped explicitly. Thus `findById` on the MongoDB repository takes a code like C-001, whereas `findById` on the JPA repository takes the Long persistence ID.

### 8.5. MongoDB Repository

```java
package example.customer.persistence.mongo;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerReadRepository
        extends MongoRepository<CustomerReadDocument, String> {
}
```

The two repositories manage two different storage types:

```text
CustomerJpaRepository
    └─ CustomerEntity
         └─ customers table, Long ID

CustomerReadRepository
    └─ CustomerReadDocument
         └─ customer_views collection, String ID
```

No single class has to satisfy two mapping suites at once just to express the same customer.

## 9. Dividing Repository Scanning Scopes

### 9.1. Configuring by Package of Representative Interfaces

```java
package example.customer.config;

import example.customer.persistence.jpa.CustomerJpaRepository;
import example.customer.persistence.mongo.CustomerReadRepository;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableJpaRepositories(
        basePackageClasses = CustomerJpaRepository.class
)
@EnableMongoRepositories(
        basePackageClasses = CustomerReadRepository.class
)
public class CustomerRepositoryConfiguration {
}
```

Configuration assumptions:

- The configuration class is loaded by the application.
- The corresponding JPA and MongoDB infrastructure is already present.
- Entities fall within the appropriate JPA mapping scope.
- Each repository group resides in its own package as shown in the directory tree.

BasePackageClasses selects **the package of the passed class**, not just that single interface. Subpackages must also be organized consistently with the scanning scope.

If CustomerJpaRepository and CustomerReadRepository are placed in the same package and each interface is passed to basePackageClasses, both scopes can still overlap. Changing the parameter from a string to a class does not fix package design on its own.

### 9.2. Component Scan Does Not Replace Repository Scan

Distinguish between:

| Discovery type | Components found |
| --- | --- |
| Component scan | Configurations, services, and application components |
| Repository scan | Repository interfaces to register through Spring Data infrastructure |
| Entity/mapping scan | Types that need to be recognized by the mapping system |

In Boot, these mechanisms have convenient defaults yet retain distinct responsibilities. Changing scanBasePackages on SpringBootApplication should not be understood as having partitioned repositories per store.

If entities reside outside the default scope, configure entity recognition appropriately. Do not use an entity scan configuration as a substitute for specifying which repository belongs to which factory.

### 9.3. Inspect All Effective Scans

A narrow configuration does not reliably offset another broad configuration that remains active.

When investigating, check:

- Loaded repository configuration classes.
- Active profiles.
- Configurations imported from other modules.
- Test configurations that may load only part of the application.
- Which auto-configuration conditions actually take effect.

The goal is to understand overall which interfaces each factory sees, rather than fixing one annotation while ignoring remaining registration paths.

## 10. Selecting the Right Resources After Selecting the Right Store

If each store has one default-named set of infrastructure beans, the previous configuration may suffice in that environment.

If the application has named beans, you can replace the previous configuration with an explicit form:

```java
@Configuration
@EnableJpaRepositories(
        basePackageClasses = CustomerJpaRepository.class,
        entityManagerFactoryRef = "customerEntityManagerFactory",
        transactionManagerRef = "customerJpaTransactionManager"
)
@EnableMongoRepositories(
        basePackageClasses = CustomerReadRepository.class,
        mongoTemplateRef = "customerReadMongoTemplate"
)
public class CustomerRepositoryConfiguration {
}
```

Keep the imports and package of the configuration class from the previous section. The referenced beans must actually exist and be properly configured; this annotation does not create them automatically.

This is a replacement version of the configuration, not a duplicate-named class to load alongside the previous one.

The two levels of selection are:

```text
Which store does a repository belong to?
                |
                v
Which resource set within that store does the repository use?
```

For example, choosing JPA properly while pointing to the wrong EntityManagerFactory can still cause managed-type errors or hit the wrong relational database.

## 11. Converting Data via a Stable Business Code

With separated models, you can write an explicit mapper:

```java
import example.customer.domain.Customer;
import example.customer.persistence.jpa.CustomerEntity;
import example.customer.persistence.mongo.CustomerReadDocument;

public final class CustomerMapping {

    private CustomerMapping() {
    }

    public static Customer toDomain(
            CustomerEntity entity
    ) {
        return new Customer(
                entity.getCustomerCode(),
                entity.getEmail()
        );
    }

    public static CustomerReadDocument toReadDocument(
            Customer customer
    ) {
        return new CustomerReadDocument(
                customer.customerCode(),
                customer.email()
        );
    }
}
```

The mapper does not write data on its own. It only converts representations.

For a customer with code C-001:

| Representation | Identifier or key used for linking |
| --- | --- |
| JPA Entity | Own Long ID; customerCode equals C-001 |
| Domain | customerCode equals C-001 |
| MongoDB Document | String ID from customerCode equals C-001 |

Do not force technical IDs across two stores to have the same type if business logic does not require it. A stable code lets the application link two representations without attaching every mapping to a single class.

When updating an existing JPA entity, preserve its persistence ID and state/version according to design. Do not reconstruct a new entity from the domain and assume `save` will automatically find the right record by customerCode.

## 12. Separating Models Does Not Synchronize Both Stores

Suppose JPA is the primary data source and MongoDB is the read model. That is an architectural decision, not an automatic consequence of annotations.

You must decide:

- Which operations write to the primary source.
- When the read model is updated.
- How failed read-model updates are handled.
- How to deduplicate and handle change ordering if updating via events.
- How to reconcile or rebuild the read model when needed.

You can choose a suitable synchronization mechanism, such as a controlled update workflow or an outbox/event mechanism. Choosing and implementing that lies outside the repository identification mechanism.

Calling CustomerJpaRepository.save does not automatically call CustomerReadRepository.save. Adding a Transactional annotation also does not automatically turn a JPA transaction into an atomic transaction covering MongoDB.

Clearly distinguishing **assigning repositories to the right store** from **synchronizing data across stores** prevents trying to solve one problem with configuration meant for another.

## 13. If You Intentionally Keep One Class for Multiple Stores

Not every multi-annotation design is forbidden by Java. However, sharing one persistence class is a choice that must be explicitly controlled, not a default shortcut to reduce class count.

At a minimum, clarify:

| Issue | Question that must be answered |
| --- | --- |
| Repository binding | Which factory sees each interface, and are overlapping scans permitted? |
| ID | Do both stores share the same ID assignment and representation strategy? |
| Version | Which annotations and state does each store's concurrency control use? |
| Relationships | How are JPA associations represented in documents? |
| Non-persisted fields | Are fields ignored in one store also ignored in the other? |
| Constructors and conversion | Do both mapping systems instantiate and read the object properly? |
| Callbacks and auditing | Which mechanism does each write path trigger? |
| Synchronization | Who is responsible for writing to each store and handling failures? |

Even when scanning scopes are separated cleanly enough to assign repositories unambiguously, mapping differences remain.

For example, a Transient annotation from one system should not be assumed to have the same effect in the other system. A JPA lazy relationship also does not automatically carry the same meaning when converted into a document.

If requirements start pulling the model in two different directions, separating persistence classes usually makes ownership clearer. A shared domain or DTO can still hold store-independent business representations.

## 14. Fixes That Look Reasonable but Do Not Resolve Binding

| Change | Why it is insufficient |
| --- | --- |
| Swapping order of Entity and Document | Annotation order does not express store precedence |
| Renaming to JpaCustomerRepository | Java names do not replace metadata and scanning scopes |
| Changing only parent interface while keeping dual-annotated domain and overlapping scans | Another module can still recognize it via the domain |
| Adding Primary | Mainly affects bean selection during injection, not which factory owns the repository |
| Adding Qualifier on the service | Does not prevent the repository from being registered wrongly or twice beforehand |
| Enabling bean overriding | Can hide conflicts instead of clarifying ownership |
| Putting NoRepositoryBean on a concrete repository | Can eliminate the needed bean; does not pick one store over another |
| Fixing only the Id import | May fix mapping, but does not partition repository scopes by itself |
| Adjusting only component scan | Repository scanning and entity mapping have separate responsibilities |
| Adding Transactional | Does not solve module identification or cross-store synchronization |

The annotations above have their own uses in appropriate contexts. The issue is using them instead of repository assignment decisions.

If the application actually needs only one store, removing or disabling unused infrastructure can simplify the scope. If both are genuinely needed, maintain an intentional multi-store configuration.

## 15. Diagnosis Along the Chain: Interface -> Domain -> Scanner -> Factory -> Resource

### 15.1. Identify the Exact Interface Having Trouble

Record:

- Full name of the repository.
- Parent interfaces, including intermediate generic bases.
- Closed domain type and ID type.
- Inherited query methods.
- Exclusion annotations, if any.

A base with NoRepositoryBean does not choose a store for sub-repositories. Sub-repositories still need to be identified through their own metadata and configuration.

### 15.2. Inspect All Mappings on the Domain

Check fully qualified package names of annotations and active mappings actually in effect.

Distinguish:

- Whether the domain has one store annotation or multiple store annotations.
- Whether the chosen class is actually the intended entity/document.
- Whether the ID type matches the repository contract.
- Whether newly added annotations affect another module's recognition.

Do not merely look at a class name like CustomerEntity and assume it has no Document annotation.

### 15.3. List Which Scanners See the Interface

Cross-check each EnableJpaRepositories, EnableMongoRepositories, and active configuration.

With basePackageClasses, take the package of the marker class and check that scope. With basePackages strings, inspect subpackages as well.

If include/exclude filters are used, examine the exact condition applied. Do not assume an application filter by name or annotation automatically equals default strict rules.

### 15.4. Determine Which Factory Is Actually Registered

Inspect startup logs, bean registration details, and FactoryBean types when needed.

Symptoms can vary:

| Symptom | What to consider |
| --- | --- |
| No repository bean | Excluded from scope, store not identified, or initialization failed |
| Duplicate bean name/definition | Multiple registration paths see the same candidate, or another naming conflict |
| Log cannot safely identify store | Missing sufficiently clear identification signals in the specific configuration |
| Context starts but behavior is wrong | Must verify factory and resources, not only startup status |
| Managed type or mapping error | Domain entered an unintended processing path, or mapping is incomplete |

A dual-annotated domain can allow multiple modules to recognize it simultaneously, so a "cannot identify store" message is not guaranteed to appear. Absence of that message does not prove all bindings are right.

### 15.5. Verify Underlying Resources Last

Once you know a repository belongs to JPA, verify which EntityManagerFactory and transaction manager it uses.

Once you know a repository belongs to MongoDB, verify the corresponding MongoTemplate and database.

A connection or mapping error should not immediately be blamed on strict configuration if the factory and scope are already right. The inspection chain separates layers of causes.

## 16. Integration Tests Must Load Both Sides

### 16.1. Single-Store Tests Can Miss Issues

A JPA slice test may pass because MongoDB infrastructure is absent. A standalone MongoDB test may pass for the same reason.

That does not prove the application assigns repositories properly when both are loaded together.

You need an integration test configuration with both infrastructures and scanning scopes matching the application being verified.

### 16.2. Useful Observations

In an isolated test environment with no unintended automatic synchronization:

1. Context initializes with both stores.
2. CustomerJpaRepository is created via JPA infrastructure.
3. CustomerReadRepository is created via MongoDB infrastructure.
4. Writing a CustomerEntity and reading it back from the relational database works.
5. Confirm that operation does not automatically create a document if no read-model update workflow ran.
6. Writing a CustomerReadDocument and confirming data appears in the right collection works.
7. Verify that the customer code links both representations when the read model is explicitly updated.

You can inspect registered factories or observe actual operations through each store's access tools. Do not check only that the service injects successfully.

Each verification step must account for transactions and commit timing. Reading from another context before commit may not see data even when the repository is assigned properly.

### 16.3. Do Not Use Bean Overriding as a Success Criterion

A test proving only "no more duplicate bean error" is insufficient if that was achieved by letting one registration shadow another.

The criterion must be that repositories are assigned to the right module, right resources, and access the right data.

## 17. Scenario Practice

### Scenario A: Adding Document to an Existing JPA Entity

Initially Customer had only Entity and a CrudRepository. After adding Document, the application adds MongoDB repository infrastructure and begins encountering conflicts.

**Explain:** the class now provides identification signals to multiple modules. Check scans before renaming beans or enabling overriding.

**Design direction:** separate entity and document; or if there is a reason to share a class, set explicit scopes and mapping mechanisms, then verify actual binding.

### Scenario B: Switched to JpaRepository but Errors Remain

The domain still has both Entity and Document. Both configurations still scan the same broad package.

**Explain:** a store-specific interface is not a global exclusion for every module. Domain signals can still cause another module to accept the candidate.

**Design direction:** align interface, domain, and scanning scope together; do not stop at a single `extends` line.

### Scenario C: Using basePackageClasses but Still Overlapping

Both marker interfaces live in the same package.

**Explain:** basePackageClasses selects a package, not only the individual named interface.

**Design direction:** place repositories per store in separate packages or design explicit filters when special requirements apply.

### Scenario D: Models Separated but Data Does Not Automatically Appear in Both Stores

Saving CustomerEntity succeeds, yet MongoDB does not have CustomerReadDocument.

**Explain:** repository assignment configuration is not a data synchronization mechanism.

**Design direction:** determine the source of truth and a read-model update workflow with an appropriate error-handling policy.

### Scenario E: Right Store for Repository, Wrong Data Source

CustomerJpaRepository is created by JPA, yet references an EntityManagerFactory that does not contain the entity or does not point to the expected database.

**Explain:** selecting a store and selecting a resource are two different configuration levels.

**Design direction:** verify entityManagerFactoryRef, transactionManagerRef, and mappings of the corresponding infrastructure stack.

## 18. Key Takeaways

A domain carrying annotations from multiple stores can cause multiple modules to recognize a repository as their candidate. Ambiguity stems from the combination of interface, mapping, and scanning scope, not solely from class names.

A maintainable design separates storage models, declares store-specific repositories, partitions scanning packages, and specifies resources explicitly when needed. Keep shared domains or DTOs at the business level, then convert using a stable linking key.

Spring Data Commons enables reusing repository, CRUD, query, pagination, and metadata contracts. It does not automatically decide ownership across stores and does not automatically synchronize those data stores simply because models describe the same business object.

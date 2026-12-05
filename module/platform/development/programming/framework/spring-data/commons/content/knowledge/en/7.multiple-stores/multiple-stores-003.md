# Classifying by Domain Type Annotations

When multiple Spring Data modules are present, the infrastructure must determine which repository belongs to which module. An interface that extends only `CrudRepository<T, ID>` uses the shared contract from Spring Data Commons, so that inheritance relationship alone does not clarify whether the repository is intended for JPA, MongoDB, or another technology.

An important source of information is **the annotations recognized by a module on the domain type `T`**. For example, JPA entities and MongoDB documents carry different mapping signals, helping the infrastructure evaluate whether a repository matches the module currently processing it.

This lesson belongs to the **Multiple Stores** chapter of the **SPRING_DATA_COMMONS** module. We focus on classification based on domain type annotations, the limits of this signal, and how to design models to avoid ambiguous repository assignment.

## 1. Why Is Classification Necessary When Using Multiple Stores?

Suppose an application uses both:

- Spring Data JPA for storing relational data.
- Spring Data MongoDB for storing documents.
- Shared contracts such as `Repository` and `CrudRepository`.

With the declaration:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

Java knows the domain type is `Customer` and the identifier type is `Long`. However, `CrudRepository` does not select a storage technology on its own.

When multiple repository modules are detected, Spring Data has a stricter configuration mode to determine a repository's fit for each module. Common signals include:

| Signal | Example | Role |
| --- | --- | --- |
| Extended store-specific interface | `JpaRepository`, `MongoRepository` | Expresses a contract relationship with a module |
| Recognized annotation on the domain type | `@Entity`, MongoDB's `@Document` | Expresses mapping information that the module knows how to handle |
| Repository configuration scope | Separate base packages | Bounds the interfaces each configuration inspects |

This lesson goes deeper into the second signal. Do not separate it from scanning scope and the remaining integration requirements.

"Multiple repository modules" also differs from "multiple datasources of the same module." Two JPA data sources both use the same JPA annotation model; annotations do not distinguish those two sources on their own.

## 2. Which Type Is Inspected as the Domain Type?

In:

```java
CrudRepository<CustomerEntity, Long>
```

the domain type is `CustomerEntity`, not the repository interface and not `Long`.

The infrastructure reads repository metadata, resolves generics, and identifies the relevant domain type. Then, the module's configuration can inspect the annotations it recognizes on that type.

This process can still go through an intermediate interface:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

```java
public interface CustomerRepository
        extends BaseRepository<CustomerEntity, Long> {
}
```

For the concrete repository, `T` is resolved to `CustomerEntity`. `@NoRepositoryBean` only prevents direct bean creation for the base interface; it does not specify a store for sub-interfaces on its own.

Points to keep clear:

- Annotations on the domain type serve domain-metadata-based classification.
- Stereotype annotations on the repository do not replace that metadata.
- An interface name containing "Jpa" or "Mongo" is just a name if it carries no corresponding type relationship or configuration.

## 3. Example Signals for JPA and MongoDB

| Illustrative module | Typical domain annotation | Fully qualified annotation type |
| --- | --- | --- |
| Spring Data JPA in a Jakarta Persistence environment | `@Entity` | `jakarta.persistence.Entity` |
| Spring Data MongoDB | `@Document` | `org.springframework.data.mongodb.core.mapping.Document` |

These are representative examples, not an exhaustive list of every annotation across all modules. The recognized signal set is decided by each module and its corresponding version.

### 3.1. Check the Exact Annotation Type, Not Just the Short Name

Two annotations with the same simple name in two different packages are still two distinct Java types.

An annotation named `Document` provided by another technology does not automatically become MongoDB's document annotation. When diagnosing, check the imports and fully qualified names rather than just looking at `@Document` on screen.

Similarly, Jakarta Persistence examples use `jakarta.persistence`. A project needs a compatible version set; do not randomly mix annotations from different persistence generations.

### 3.2. Table or Collection Name Values Do Not Select a Module

In:

```java
@Entity(name = "CustomerRecord")
```

or:

```java
@Document(collection = "customer_records")
```

the entity or collection name has mapping meaning within the respective technology. It is not a repository bean name and not a datasource selection rule.

A module recognizes the annotation type it supports; it does not guess the technology from the string `customer_records`.

## 4. Each Module Evaluates Its Candidates

You can visualize the mechanism by responsibility as follows:

```mermaid
flowchart TD
    A["Interface within repository scan scope"]
    B["Resolve domain type T from metadata"]
    C["JPA module configuration evaluates signals"]
    D["MongoDB module configuration evaluates signals"]
    E["Candidate matching JPA"]
    F["Candidate matching MongoDB"]

    A --> B
    B --> C
    B --> D
    C --> E
    D --> F
```

This is an explanatory model, not a description of a central router that automatically picks one winning store and excludes all others.

In typical strict identification, a module can rely on a store-specific interface **or** a domain annotation it recognizes to evaluate suitability. Other module and configuration conditions may still participate.

An important consequence: **having a signal suitable for JPA does not automatically make all MongoDB signals disappear**. If the same domain type carries annotations recognized by multiple modules and scanning scopes overlap, multiple modules can view the repository as a candidate at the same time.

Do not rely on startup order expecting one module to "claim first" and resolve all ambiguity.

## 5. Practical Model with Distinct Signals for Each Store

This example chooses two separate persistence models for the same customer concept:

```text
example.multistore.jpa.entity.CustomerEntity
example.multistore.mongo.document.CustomerDocument
```

The illustrative snippets use Jakarta Persistence for JPA and the corresponding MongoDB annotations. The environment must have the appropriate modules, provider/client, and connection configuration.

### 5.1. JPA Model

```java
package example.multistore.jpa.entity;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class CustomerEntity {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected CustomerEntity() {
    }

    public CustomerEntity(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Here, `@Entity` is the typical signal for a JPA environment. `@Table` describes the table according to JPA mapping; it does not provide a connection on its own.

### 5.2. MongoDB Model

```java
package example.multistore.mongo.document;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customer_profiles")
public class CustomerDocument {

    @Id
    private String id;

    private String name;

    public CustomerDocument() {
    }

    public CustomerDocument(String name) {
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

`@Document` expresses MongoDB document mapping. The `String` ID type is a choice for this example model, not a rule that every MongoDB repository must use `String`.

### 5.3. Repositories Can Still Use the Shared Contract

```java
package example.multistore.jpa.repository;

import example.multistore.jpa.entity.CustomerEntity;

import org.springframework.data.repository.CrudRepository;

public interface RelationalCustomerRepository
        extends CrudRepository<CustomerEntity, Long> {
}
```

```java
package example.multistore.mongo.repository;

import example.multistore.mongo.document.CustomerDocument;

import org.springframework.data.repository.CrudRepository;

public interface DocumentCustomerRepository
        extends CrudRepository<CustomerDocument, String> {
}
```

Both extend `CrudRepository`, not directly `JpaRepository` or `MongoRepository`.

In this example, annotation information on the domain type is the key classification signal. The names `RelationalCustomerRepository` and `DocumentCustomerRepository` help human readers; names do not replace metadata mechanisms.

## 6. Combining Annotations with Clear Configuration Scopes

An intentional package structure:

```text
example.multistore
  config

example.multistore.jpa
  entity
  repository

example.multistore.mongo
  document
  repository
```

Example configuration in a Spring Boot 3.x application:

```java
package example.multistore.config;

import example.multistore.jpa.entity.CustomerEntity;
import example.multistore.jpa.repository.RelationalCustomerRepository;
import example.multistore.mongo.repository.DocumentCustomerRepository;

import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EntityScan(basePackageClasses = CustomerEntity.class)
@EnableJpaRepositories(
    basePackageClasses = RelationalCustomerRepository.class
)
@EnableMongoRepositories(
    basePackageClasses = DocumentCustomerRepository.class
)
public class CustomerStoreConfiguration {
}
```

The configuration assumes it is loaded into the context and the application has the necessary JPA/MongoDB infrastructure. This is not a complete configuration to automatically create every connection.

Three distinct points:

| Component | Role |
| --- | --- |
| `@EntityScan` | Specifies the entity package in the illustrated Spring Boot environment |
| `@EnableJpaRepositories` | Specifies the repository interface region handled by JPA configuration |
| `@EnableMongoRepositories` | Specifies the repository interface region handled by MongoDB configuration |

Domain annotations and scan packages do not replace one another. Scanning scope decides which interfaces are inspected; domain metadata helps the module recognize suitability and mapping.

When using explicit configuration, you must also control other configurations to avoid overlapping scans. Do not inspect a single configuration class in isolation and conclude the entire application has separated scopes.

## 7. Common Classification Scenarios

The table below assumes a typical JPA/MongoDB multi-module environment, standard identification behavior, and no custom filters or factories altering the rules.

| Domain type | Repository contract | Signal assessment |
| --- | --- | --- |
| Only matching `@Entity` | `CrudRepository` | Has typical domain signal for JPA |
| Only MongoDB `@Document` | `CrudRepository` | Has typical domain signal for MongoDB |
| No matching recognized annotation | `CrudRepository` | Lacks clear information to assign under the two signals considered |
| Has both annotations | `CrudRepository` | May match multiple modules when both evaluate it |
| No valid JPA entity mapping | `JpaRepository` | Has interface signal, but valid JPA mapping is not yet proven |
| Clear domain mapping, but outside scan | Matching contract | Annotations do not make an interface appear inside the scan scope automatically |

The table helps identify what to check. It does not guarantee that every invalid case will throw the same exception or fail at the same moment.

### Identifiable Differs from Usable

A repository may be assigned to a module via a store-specific interface, yet later fail because the domain type is not yet a valid persistence object.

Conversely, a class with a valid `@Entity` does not create a repository on its own if no corresponding interface is registered.

Distinguish between:

1. Signals for a module to recognize a candidate.
2. Valid mapping to perform persistence.
3. Runtime configuration to access the right data store.

## 8. A Domain Type with Multiple Annotations: Why Is It Ambiguous?

Consider the illustrative model:

```java
package example.multistore.shared;

@jakarta.persistence.Entity
@org.springframework.data.mongodb.core.mapping.Document(
    collection = "hybrid_customers"
)
public class HybridCustomer {

    @jakarta.persistence.Id
    @org.springframework.data.annotation.Id
    private String id;

    private String name;
}
```

Shared repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface HybridCustomerRepository
        extends CrudRepository<HybridCustomer, String> {
}
```

This snippet uses fully qualified annotation names to highlight the two mapping systems. It serves to observe signals, not as a complete pattern for sharing persistence across two stores.

If both JPA and MongoDB configurations evaluate this interface:

- The JPA side sees a domain annotation belonging to the JPA ecosystem.
- The MongoDB side sees a domain annotation belonging to the MongoDB ecosystem.
- The shared CRUD contract does not distinguish a single choice.

The outcome can lead to multiple managing candidates, registration conflicts, or integration errors at a later step, depending on configuration. Do not assert that every environment must report a single identical error message.

### Does Switching to JpaRepository Automatically Solve Every Case?

Do not assume a global precedence order where a store-specific interface automatically disables every annotation of another store.

If another module still evaluates the same repository and recognizes its own domain annotation, overlapping signals still require explicit design and configuration handling.

### Is a Class Carrying Multiple Annotations Completely Forbidden?

Java allows a class to carry multiple annotations. A system can intentionally integrate one type with multiple technologies if it thoroughly manages each respective context.

However, that is a choice requiring strict control, not a promise that Spring Data will automatically find the right place to save on every call. For many applications, separating persistence models is easier to follow.

## 9. Annotations That Do Not Choose a Store for You

### 9.1. Shared Identifier Annotation

`org.springframework.data.annotation.Id` describes the identifier role in modules that support it. Do not treat this shared ID annotation as an exclusive MongoDB signal.

For JPA, identifier annotations and entity declarations have their own rules. Merely adding an ID field does not replace a valid JPA model.

In the classification strategy under discussion, look for the annotations a module actually uses for identification, not just any data-related annotation.

### 9.2. @Repository on the Interface

`org.springframework.stereotype.Repository` is a Spring stereotype. It can carry bean registration/naming significance in supporting mechanisms, but it does not declare whether a domain type belongs to JPA or MongoDB.

### 9.3. @RepositoryDefinition

`@RepositoryDefinition` can describe the domain class and ID class instead of extending a marker interface. It does not specify a single storage module by default.

Once the domain class is known, the infrastructure still needs appropriate classification mechanisms and configuration.

### 9.4. @Qualifier and @Primary

Qualifiers and primary markers serve dependency selection in the context according to their respective mechanisms. They do not convert a domain mapping from JPA to MongoDB and do not fix a misbound factory.

Bean names are not mapping annotations either. A bean named `mongoCustomerRepository` does not prove it was created by MongoDB infrastructure.

### 9.5. Application-Defined Annotations

Do not assume a custom annotation like `@StoredInMongo` will be recognized by a module solely because its name is meaningful to readers.

If you want to use composed annotations or custom identification mechanisms, you must verify support for your module and version. For standard configurations, use supported signals with clear scopes.

## 10. Separating Persistence Models When the Same Concept Crosses Stores

"Customer" can be a shared business concept, yet the two storage models have different goals:

| Model | Goal |
| --- | --- |
| `CustomerEntity` | Relational data and constraints according to JPA design |
| `CustomerDocument` | Document structure serving MongoDB needs |
| Business type or application DTO | Contract not necessarily tied to a specific mapping |

Separating models helps ensure:

- Annotations on each type have clear meaning.
- ID types are chosen according to each respective design.
- Relationships, document structures, and conversion rules are not mixed.
- Repositories have domain types reflecting the exact model they persist.
- Mapping changes for one store have a clearer impact scope.

In return, the application must maintain the mapping and decide the authoritative data source. No synchronization mechanism appears automatically just because both models talk about customers.

### A Repository Must Declare the Exact Type It Manages

If a pure business type has no mapping, declaring:

```java
CrudRepository<Customer, Long>
```

does not automatically make the infrastructure route to `CustomerEntity` just because the two classes have similar fields.

An application adapter can convert between the business model and persistence model. The Spring Data repository inside the adapter must manage a type compatible with the mapping, unless the system has intentionally built another integration mechanism.

## 11. Annotation-Based Classification Is Not Dynamic Data Routing

One misconception is that once sufficient annotations are present, each repository call will automatically pick a store based on input values.

The mechanism being studied primarily serves repository identification and configuration. By default, it does not provide the following behaviors:

- `save` automatically writing simultaneously to JPA and MongoDB.
- `findById` trying JPA first and automatically falling back to MongoDB.
- Data automatically synchronizing between entities and documents.
- A shared transaction automatically spanning two stores.
- A domain annotation deciding the tenant or physical database for each request.

If an application needs those behaviors, you must design orchestration, synchronization, routing, or transaction layers based on actual capabilities.

Similarly, two JPA `EntityManagerFactory` instances that both understand `@Entity` cannot be distinguished by this annotation alone. Separate repository scopes and corresponding infrastructure references are required.

Annotations help identify the technology model; they do not replace all data-operations decisions.

## 12. Diagnosing When a Repository Is Skipped or Claimed by Multiple Modules

You can check in this order:

1. **Identify the concrete interface:** do not look only at the generic base interface.
2. **Resolve the domain type:** which class is the repository's actual `T` type?
3. **Check annotation imports:** are you using the exact fully qualified types of the intended module?
4. **Look for overlapping signals:** does the domain type carry annotations recognized by another module?
5. **Check interface relationships:** does the repository extend any module-specific contract?
6. **Inspect scan regions:** which modules are configured to evaluate the interface?
7. **Check mapping and connectivity:** after classification, can the model actually execute persistence?

Diagnostic guide table:

| Symptom | What to examine |
| --- | --- |
| Log cannot safely assign repository to a store | Do the shared contract and domain annotations provide sufficient matching signals? |
| Multiple modules view the repository as a candidate | Do the domain type or scan regions have overlapping signals? |
| Repository is recognized but reports entity is not managed | Are the JPA mapping and persistence scope correct? |
| Name contains Mongo but still not recognized properly | Names are just names; inspect types, annotations, and configuration |
| Added `@Id` but classification is unresolved | Is the identifier annotation a supported store-selection signal? |
| Repository does not appear despite valid entity annotation | Is the interface inside the scan, excluded, or marked `@NoRepositoryBean`? |

Do not fix this by adding annotations from every store onto the domain type simultaneously. That can increase signal overlap.

Nor should you merely rename the bean and consider classification solved. Distinct names may avoid a registration collision, but they do not prove the repository is backed by the right implementation.

## 13. Signal Recognition Exercises

The scenarios below use a typical multi-module configuration and assume the interface lies within the evaluated scope.

### Scenario A: CrudRepository with CustomerEntity Having Only JPA Mapping

**Assessment:** the domain annotation provides a typical signal for JPA. Complete mapping, persistence unit, and valid execution infrastructure are still required.

### Scenario B: CrudRepository with CustomerDocument Having Only MongoDB Mapping

**Assessment:** `@Document` from the right package provides a typical signal for MongoDB. Do not infer that queries, indexes, or transactions are all ready.

### Scenario C: CrudRepository with a Plain Java Customer

**Assessment:** the two generics do not select JPA or MongoDB on their own. You must check whether the model has matching mapping, the contract has a store-specific signal, and the configuration scope is clear.

### Scenario D: A Type Carrying Both Entity and Document

**Assessment:** when multiple modules evaluate it, multiple matching signals can appear. You must separate models or manage contexts explicitly rather than relying on initialization order.

### Scenario E: Renaming the Interface to MongoCustomerRepository

The interface still extends only `CrudRepository`, while the domain type carries only JPA mapping.

**Assessment:** renaming does not change annotations or type relationships. The name can mislead human readers without supplying a corresponding technology signal to the infrastructure.

### Scenario F: Two JPA Sources Both Using CustomerEntity

**Assessment:** both understand the JPA model. Annotations cannot select the desired physical source; repository and infrastructure configuration is needed for each region.

## 14. Key Takeaways

Annotation-based classification relies on **the domain type managed by a repository** and **the annotation set recognized by each module**. It is an important mechanism for using Commons contracts in multi-store applications.

Keep annotations, interface relationships, and scanning scopes consistent. When signals are missing or overlapping, clarify the models and configuration rather than hoping for an automatic store picker. Properly identifying a repository is the first step; mapping, connectivity, and data behavior still must fit each module.
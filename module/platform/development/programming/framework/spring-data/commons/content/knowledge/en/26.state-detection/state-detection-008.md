# PersistentEntity, IsNewStrategy, and Store-Specific Implementations

In the **State Detection** chapter of **SPRING_DATA_COMMONS**, this article explains how infrastructure components coordinate to answer the question: should an object be treated as new?

The focus goes beyond checking for a null ID. We need to know where metadata comes from, which strategy is selected, which repository component consumes the result, and what operation the storage module translates that decision into. Understanding this path helps diagnose cases where an ID is already assigned yet the object is still new, where a version alters the result, or where a customization has no effect.

## 1. Three Layers of Responsibility to Distinguish

| Responsibility Layer | Typical Components | Question Answered |
| --- | --- | --- |
| Persistence model description | `MappingContext`, `PersistentEntity`, `PersistentProperty` | Which properties does the domain type have, and where are the ID and version? |
| State decision | `IsNewStrategy`, `Persistable`, or `EntityInformation` logic | For the current instance, should it be classified as new or not new? |
| Persistence execution | Repository, template, JPA provider, or driver | Using that result, which persistence operation should be executed? |

`PersistentEntity` is metadata for a domain type, not a record sitting in the database. One metadata instance can be used to evaluate many instances of the same type.

`IsNewStrategy` is a contract for an evaluation. Its result is not proof that the system just queried the store and confirmed the record does not yet exist.

`EntityInformation` is an abstraction serving repositories. Depending on the module, it may rely on `PersistentEntity` or another metadata source, such as the JPA metamodel.

Do not assume every repository passes through the same chain of internal classes just because they all extend `CrudRepository`.

## 2. What Information Does PersistentEntity Provide?

Useful APIs for reading state include:

| API | Purpose |
| --- | --- |
| `getType()` | The domain type that the metadata describes |
| `hasIdProperty()`, `getIdProperty()` | Identifies the identifier property |
| `hasVersionProperty()`, `getVersionProperty()` | Identifies the version property |
| `getIdentifierAccessor(bean)` | Reads the instance's identifier |
| `getPropertyAccessor(bean)` | Accesses property values per the mapping model |
| `isNew(bean)` | Evaluates new state per metadata and the corresponding implementation |

These contracts are described in the [PersistentEntity API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentEntity.html).

Metadata and instance data must match each other. Do not take metadata for `Customer` to evaluate an `Order`, even though both have a field named `id`.

Also do not write your own reflection that merely looks for a field named `id`. A module's metadata may identify the identifier via annotations, getters, custom conventions, or a specialized mapping form.

A generic component should receive an explicit domain type or use a context that has already resolved the right domain type. Simply calling `candidate.getClass()` can be unsuitable when the object is a proxy or a runtime-generated subclass.

## 3. IsNewStrategy Is an Evaluation Contract, Not a Global Registration Mechanism

The core API looks like this:

~~~java
package org.springframework.data.support;

public interface IsNewStrategy {

    boolean isNew(Object entity);
}
~~~

The input object must be non-null. This contract is described in the [IsNewStrategy API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/IsNewStrategy.html).

The interface does not itself specify:

- How a strategy is picked from the application context.
- Precedence among beans of the same type.
- How IDs are generated.
- How inserts, updates, or upserts are executed.
- How to check whether a record exists.

Therefore, a bean of type `IsNewStrategy` is just a bean until the responsible component actually uses it.

Conceptual configuration example:

~~~java
// Declaring a bean alone does not prove the repository will use it:
//
// @Bean
// IsNewStrategy customRule() {
//     return entity -> true;
// }
~~~

Beyond lacking an integration point, a rule that always returns `true` can cause already-persisted objects to keep being processed as new. Any customization must address both wiring into the execution path and the lifecycle of state values.

A strategy should evaluate based on the input and determined configuration. Do not store the previous instance's result in a field and reuse it for the next instance.

## 4. The Selection Path in BasicPersistentEntity

`BasicPersistentEntity` is a foundational metadata implementation. It provides the protected extension point `getFallbackIsNewStrategy()`. See the [BasicPersistentEntity API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/model/BasicPersistentEntity.html).

Cross-referencing Commons **4.1.0** source code, the selection path can be interpreted as:

~~~text
PersistentEntity.isNew(candidate)
  → verify candidate is suitable
  → obtain metadata's strategy
      → if domain type implements Persistable:
            delegate to Persistable.isNew()
      → otherwise:
            use fallback strategy
  → evaluate current candidate
~~~

The implementation selects the strategy per domain type and retains that strategy for reuse; it does not retain a single shared boolean representing every instance. See the [BasicPersistentEntity 4.1.0 source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.1.0/src/main/java/org/springframework/data/mapping/model/BasicPersistentEntity.java).

This explains two situations:

- Two instances of the same type can share one strategy yet receive different results.
- Overriding the fallback does not mean replacing the branch already delegated to `Persistable`.

For example, for the same `Delivery` type, instance A has a null version while instance B has an assigned version. Reusing metadata does not cause B to inherit A's new result.

Do not mutate metadata structures shared across many calls just to influence a single save. Metadata should be built through the module's configuration mechanism before serving normal operations.

## 5. Property-Based Fallback: Selecting Version or ID

In the default Commons implementation cross-referenced above, the fallback prioritizes the version property if present; if there is no version, it uses the identifier.

Be sure to understand the word "fallback" accurately:

~~~text
Has a version property?
  Yes → use version as the evaluation value source
  No  → use ID as the evaluation value source
~~~

This is not a rule of "if version is null, try checking the ID too to see whether to change the result." Once version is the chosen source, its value determines the state under that strategy's rules.

Examples for the default metadata branch, not implementing `Persistable`:

| Metadata and Data | Expected Result |
| --- | --- |
| No version, `Long` ID `null` | New |
| No version, `Long` ID `0L` | Not new |
| No version, primitive `long` ID `0` | New |
| `Long` version `null`, ID already assigned | New |
| `Long` version `0L`, ID already assigned | Not new |
| Primitive `long` version `0`, ID already assigned | New |
| `Long` version `3L`, ID `null` | Not new by version; does not prove data is valid |

The last row is an intentional diagnostic case. An instance with a null ID and non-null version may be invalid to save, yet state detection output is not full entity validation.

`PersistentEntityIsNewStrategy` is the internal implementation class name associated with this branch in Commons 4.1.0. The class is package-scoped, so do not write application code that imports it directly or treats internal factories as public API. See the [PersistentEntityIsNewStrategy 4.1.0 source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.1.0/src/main/java/org/springframework/data/mapping/model/PersistentEntityIsNewStrategy.java).

Internal explanations are tagged with the version so class details are not confused with a stable extension contract across all Spring Data versions.

## 6. The Persistable Branch: Metadata Delegates the Decision to the Object

If the domain type implements `Persistable<ID>`, state can be obtained from `isNew()` on the object itself.

`PersistableIsNewStrategy` performs this delegation. The API provides the shared instance `PersistableIsNewStrategy.INSTANCE`. See the [PersistableIsNewStrategy API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/PersistableIsNewStrategy.html).

Contract-level example:

~~~java
import org.springframework.data.domain.Persistable;
import org.springframework.data.support.PersistableIsNewStrategy;

boolean inspectPersistable(Persistable<?> candidate) {
    return PersistableIsNewStrategy.INSTANCE.isNew(candidate);
}
~~~

This snippet does not inspect version to veto the result of `candidate.isNew()`. Therefore, an object with a non-null ID can still return `true` if it actively manages its new state.

State-transition responsibilities must be designed completely:

| Lifecycle Milestone | What to Determine |
| --- | --- |
| Creating a new object with pre-assigned ID | Why does `isNew` return `true`? |
| Save succeeds | Is the object used afterward still treated as new? |
| Reloading from store | How is state restored? |
| Save fails or transaction rolls back | Does it leave the in-memory object with the wrong state? |
| Copying an immutable object | Should the copy preserve or change new state, and for what purpose? |

Do not assume JPA callback annotations work with MongoDB or JDBC. The state-transition path must match the module executing the save.

Do not use `isNew()` to send notifications, increment save counts, or mutate state every time it is queried. Infrastructure may evaluate it multiple times; a check should yield consistent results when data has not changed.

## 7. EntityInformation Is the Bridge on Some Repository Paths

`PersistentEntityInformation<T, ID>` uses `PersistentEntity` to supply information to repositories. In Commons 4.1.0 code, its `isNew(entity)` method forwards to `persistentEntity.isNew(entity)`. See the [PersistentEntityInformation source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.1.0/src/main/java/org/springframework/data/repository/core/support/PersistentEntityInformation.java).

A path you can visualize:

~~~text
Repository
  → EntityInformation.isNew(instance)
  → PersistentEntity.isNew(instance)
  → metadata's strategy
~~~

This path is real in adapters that use shared metadata, though it is not mandatory for every repository implementation.

For example, MongoDB has `MappingMongoEntityInformation`, which extends `PersistentEntityInformation` while adding collection and version information. See the [MappingMongoEntityInformation API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/repository/support/MappingMongoEntityInformation.html).

This separation is helpful when debugging:

- Wrong result right at metadata: inspect properties and strategy.
- Metadata gives the right result yet the repository takes a different path: inspect the actual adapter.
- Adapter gives the right result yet the write operation fails: inspect converters, transactions, version, and store constraints.

Do not alter upper-layer policies just to mask an ID or version passed incorrectly by a mapper.

## 8. Practical Metadata Inspection Example with MongoDB

The following example uses public APIs and a Java record to return diagnostic results. It requires a JDK supporting records and an application with Spring Data MongoDB configured.

### 8.1. Domain Type with Pre-Assigned ID and Nullable Version

~~~java
package com.acme.shipping;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("deliveries")
public final class Delivery {

    @Id
    private final String id;

    @Version
    private final Long version;

    private final String destination;

    public Delivery(
            String id,
            Long version,
            String destination) {
        this.id = id;
        this.version = version;
        this.destination = destination;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getDestination() {
        return destination;
    }
}
~~~

The class does not implement `Persistable`. Thus, the example lets us observe the effect of version via default metadata.

The constructor needs appropriate parameter name metadata to hydrate objects, such as being compiled with `-parameters`. Annotations and property types must match the model actually used by the converter.

### 8.2. Diagnostic Reader Using Commons Abstractions

~~~java
package com.acme.shipping;

import java.util.Objects;

import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public final class StateProbe {

    private StateProbe() {
    }

    public static StateView inspect(
            PersistentEntity<?, ?> metadata,
            Object candidate) {

        Objects.requireNonNull(metadata, "metadata");
        Objects.requireNonNull(candidate, "candidate");

        if (!metadata.getType().isInstance(candidate)) {
            throw new IllegalArgumentException(
                    "Candidate does not match metadata type"
            );
        }

        PersistentProperty<?> idProperty =
                metadata.getRequiredIdProperty();

        PersistentProperty<?> versionProperty =
                metadata.getVersionProperty();

        Object idValue =
                metadata.getIdentifierAccessor(candidate).getIdentifier();

        Object versionValue = versionProperty == null
                ? null
                : metadata.getPropertyAccessor(candidate)
                        .getProperty(versionProperty);

        return new StateView(
                metadata.getType().getName(),
                metadata.getClass().getName(),
                idProperty.getName(),
                idProperty.getType().getName(),
                idValue,
                versionProperty == null ? null : versionProperty.getName(),
                versionProperty == null
                        ? null
                        : versionProperty.getType().getName(),
                versionValue,
                metadata.isNew(candidate)
        );
    }

    public record StateView(
            String domainType,
            String metadataImplementation,
            String idProperty,
            String idType,
            Object idValue,
            String versionProperty,
            String versionType,
            Object versionValue,
            boolean newEntity) {
    }
}
~~~

The probe intentionally calls `getRequiredIdProperty()`: it serves aggregates with an identifier recognized by metadata. Do not interpret a missing-ID error as a default "new entity" result.

The reader returns both property names and declared types. This helps distinguish `Long` from `long`, as well as catch cases where the application is inspecting the wrong metadata.

`newEntity` comes from `metadata.isNew(candidate)`; the probe does not rewrite an `id == null` formula itself and ignore version or `Persistable`.

### 8.3. Obtaining Metadata from the Configured Mapping Context

~~~java
package com.acme.shipping;

import org.springframework.data.mongodb.core.mapping.MongoMappingContext;
import org.springframework.stereotype.Service;

@Service
public class MongoStateInspector {

    private final MongoMappingContext mappingContext;

    public MongoStateInspector(MongoMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public StateProbe.StateView inspect(Delivery candidate) {
        return StateProbe.inspect(
                mappingContext.getRequiredPersistentEntity(Delivery.class),
                candidate
        );
    }
}
~~~

`MongoMappingContext` is MongoDB's mapping context, building metadata by default with Mongo-specific abstractions. See the [MongoMappingContext API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/core/mapping/MongoMappingContext.html).

In an application with multiple MongoDB configurations, select the exact context used by the target converter and repository. If there are multiple beans of the same type, configure an appropriate qualifier.

Do not instantiate a separate `new MongoMappingContext()` inside a service and assume it has all the custom conversions, naming rules, and configuration of the real save path.

### 8.4. Observable Cases

~~~java
Delivery first = new Delivery("D-101", null, "Hanoi");
Delivery stored = new Delivery("D-101", 2L, "Hanoi");

StateProbe.StateView firstView = inspector.inspect(first);
StateProbe.StateView storedView = inspector.inspect(stored);
~~~

With the example's default metadata:

| Object | ID | `Long` Version | Expected `newEntity` |
| --- | --- | --- | --- |
| `first` | `D-101` | `null` | `true` |
| `stored` | `D-101` | `2` | `false` |
| Another instance | `D-101` | `0` | `false` |

These are expectations from the contract and design, not test results included with the article.

The probe only reads metadata and in-memory state. It has not confirmed the document exists, has not performed an insert, and has not proved a save will succeed.

## 9. Stores Add Metadata and Interpret Results in Their Own Way

### 9.1. MongoDB

`BasicMongoPersistentEntity` extends `BasicPersistentEntity` and adds MongoDB metadata such as the collection. See the [BasicMongoPersistentEntity API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/core/mapping/BasicMongoPersistentEntity.html).

When a repository uses `MappingMongoEntityInformation`, state information is connected to metadata via the adapter presented above.

After the state decision, the MongoDB operation still follows the semantics of the save API, ID mapping, version, and optimistic locking. Do not infer that every not-new result equals an update command guaranteed to affect an existing document.

### 9.2. Spring Data JDBC

JDBC uses the aggregate's relational metadata to decide the save path. A new aggregate takes the insert path; a not-new aggregate takes the update path according to JDBC's persistence model. See [Spring Data JDBC Persisting Entities](https://docs.spring.io/spring-data/relational/reference/jdbc/entity-persistence.html).

You do not need to force JDBC paths through `MappingMongoEntityInformation` or a MongoDB-like adapter for them to count as using Commons abstractions.

Explicit template operations like `insert` and `update` may express a different intent than self-classifying `save`. If debugging an explicit insert path, do not assume changing the strategy will alter that operation's intent.

### 9.3. Spring Data JPA

JPA has `JpaMetamodelEntityInformation` based on the JPA metamodel. This is a separate `EntityInformation` implementation, not a requirement that every JPA decision go through a `BasicPersistentEntity` built by the application itself. See the [JpaMetamodelEntityInformation API](https://docs.spring.io/spring-data/jpa/reference/api/java/org/springframework/data/jpa/repository/support/JpaMetamodelEntityInformation.html).

An important difference is primitive versions: JPA does not use them to detect newness the same way primitive version zero works in the Commons branch mentioned above, because zero can be the first version after insert.

Spring Data JPA describes its version/ID strategy, `Persistable`, and choosing `persist` or `merge` in [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

Therefore, do not use probe results obtained from `MongoMappingContext` to prove a JPA repository will make the same decision.

## 10. Extending Strategies: Must Choose the Right Integration Point

Before writing custom infrastructure, determine the real need:

| Need | Direction to Evaluate |
| --- | --- |
| Pre-assigned ID requiring new-lifecycle tracking | `Persistable` with an appropriate state-transition mechanism |
| Optimistic locking needed | Version plus the module's lifecycle rules |
| A use case is always an insert | Explicit insert API if the module supports it |
| Need a state policy for a special group of types | Extension point of metadata or repository factory |
| Just need to understand why current result is wrong | Read metadata and inputs using a probe |

If extending a metadata line inheriting from `BasicPersistentEntity`, the fallback point is one part to consider. However, a complete implementation must also clarify:

1. Custom metadata inherits from the right store metadata type to preserve collection, table, and store-specific details.
2. The real mapping context creates that custom metadata type.
3. Converters, templates, and repositories actually use the configured context.
4. The strategy preserves `Persistable`'s precedence or explicitly documents the intended change.
5. The policy is verified for creation, reloading, updating, and rollback.

That is an integration chain, not just a `@Component` annotation.

With a store context having a metadata-creation factory such as `createPersistentEntity(...)`, check the signature and configuration mechanism of the version in use. Do not copy a subclass from another module while overlooking persistent property types and converter settings.

With JPA, the documentation describes customizing `EntityInformation` through the repository factory. Overriding the fallback of a standalone Commons metadata class does not automatically replace this path.

## 11. Easy Mistakes When Customizing

### 11.1. Delegating in a Loop Back to the Same Metadata

If a metadata fallback strategy calls back to:

~~~java
// Illustrates a design that can cause recursion if installed as
// the fallback of that same metadata:
//
// candidate -> metadata.isNew(candidate)
~~~

then the call path can become:

~~~text
metadata.isNew
  → fallback
  → metadata.isNew
  → fallback
  → ...
~~~

The fallback strategy must execute the required rule or delegate to an independent valid strategy. Do not call back into the exact dispatch point that selected it.

### 11.2. Caching Results Instead of Caching How to Evaluate

A shared field such as `lastWasNew` cannot represent different instances processed concurrently.

Metadata can reuse information about which property to read. The property's value must still be read from the current candidate.

### 11.3. Querying Existence Inside Every isNew Call

A strategy could be written to call `existsById`, yet that adds I/O to state evaluation and does not eliminate races between check time and write time.

If two threads both see that the ID does not exist yet, both can still pick insert. Key constraints and error-handling policies are still required.

A business question like "is creation allowed?" may need a query, yet that does not mean every metadata evaluation should silently execute that query.

### 11.4. Assigning Universal Store Semantics to a Boolean

`isNew = false` does not guarantee the record exists and does not universally mean "execute exactly one UPDATE statement."

Similarly, `isNew = true` does not bypass duplicate keys, converters, validation, or transactions.

If upsert is needed, select the corresponding API and store capability instead of changing the strategy and assuming upsert is now implemented.

## 12. Metadata Must Align with the Object's Lifecycle

A state decision can affect behaviors beyond the write branch, such as how auditing infrastructure distinguishes newly created objects from updated objects.

Therefore, when changing policies, consider:

- The instance before the first save.
- The instance returned after saving.
- The instance reconstructed on reload.
- A copy created from an already-persisted instance.
- The case where a write fails or the transaction rolls back.

With immutable objects, do not assume the input instance was updated in place with an ID or version. Use the instance returned from the save API and preserve state information when creating copies according to business intent.

With an application-managed new flag, do not set the flag to `false` merely because `isNew` was just evaluated. Querying state is not a successful save event.

Correct metadata also does not replace a correct creator or converter. If a mapper drops the version during hydration, the strategy may return `true` strictly by the rules yet on wrong instance data.

This is why a "re-save turns into create-new" bug must be checked in both mapping and state detection.

## 13. Diagnosing Along the Execution Path

An investigation should answer in sequence:

1. Which repository or template executes the operation?
2. Which `EntityInformation` adapter is present, if that path uses an adapter?
3. Which mapping context does metadata come from?
4. What is the actual metadata implementation class name?
5. Which properties does metadata recognize as ID and version?
6. Does the domain type implement `Persistable`?
7. What are the values at evaluation time?
8. Into which operation does the module translate the classification result?

Do not look only at the domain class in source code and assume runtime uses the exact annotation, getter, and context.

In an application with multiple stores, tie every observation to the specific repository and context. A probe that runs cleanly yet uses a different context can still yield wrong conclusions.

Querying via derived queries, Query by Example, pagination, or projections does not itself replace the new-state detection policy. However, if mapped results lack a needed ID or version, the received instance may not be suitable to save back as a complete aggregate.

A sparse display DTO should not be assumed to serve as a complete entity copy to feed back into `save`.

## 14. Verification Plan and Hands-On Exercise

The scenarios below are a plan for learners, not test results included with the article:

| Scenario | What to Confirm |
| --- | --- |
| Same type with null version and assigned version | Shares metadata yet results vary per instance |
| Has ID but null version | Default metadata picks version as expected |
| Has primitive version equal to zero | Distinguishes module rules from JPA |
| Type implementing `Persistable` | Decision is delegated to the right branch |
| Adding a standalone `IsNewStrategy` bean | Do not confuse having a bean with being integrated |
| Changing fallback in custom metadata | Real repository path uses that metadata |
| Reloading after save | ID, version, and new state are restored properly |
| Immutable object saved | Subsequent code uses the latest returned instance |
| Evaluating multiple instances concurrently | No state bleed via fields on the strategy |
| Record deleted out-of-band | Do not confuse in-memory state with store existence |

A unit test of the strategy only proves the strategy's rule. Testing through the mapping context additionally proves property recognition. Only integration testing through the repository confirms the wiring chain and module behavior.

The hands-on exercise is to build a state report for three cases:

1. A MongoDB aggregate with a self-assigned ID and nullable `Long` version.
2. A JDBC aggregate using a store-assigned `Long` ID.
3. A JPA entity with a primitive version to observe the module difference.

For each case, record the metadata source, before/after-save ID/version, detection result, and actual persistence operation. If customization is needed, specify which component selects the strategy and how to prove the repository is using that policy.
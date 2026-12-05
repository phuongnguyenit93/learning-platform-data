# Exposing Only the Methods Required by Business Logic

A repository interface serves both as an integration point with Spring Data and as the set of operations callers are allowed to invoke at the Java type level. Extending an interface with full CRUD just to use a single read method also exposes many write, delete, or unbounded retrieval operations that the current business logic does not yet need.

Spring Data Commons lets you choose a smaller contract: start from the `Repository` marker interface, declare the needed methods, or define a shared base interface with a clear scope. The goal is to make the API reflect actual needs, reduce accidental usage of unintended operations, and make contract changes deliberate.

This lesson belongs to the **Repository Interfaces** chapter, focusing on narrowing the method surface while still leveraging the repository infrastructure of the appropriate Spring Data module. A narrow API is a design tool; access control, transactions, and data constraints still need to be enforced in their respective responsible layers.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why extending a repository interface is also a decision to expose a set of operations.
- Use `Repository<T, ID>` to selectively declare CRUD methods instead of inheriting full CRUD.
- Distinguish base repository methods, derived queries, and operations requiring custom implementations.
- Design a base interface with `@NoRepositoryBean` without unintentionally widening operation access.
- Choose return types and service boundaries according to business read and write requirements.
- Recognize the limits of an interface called a "read-only" repository.

## 2. Start from What Callers Actually Need

Suppose a customer management application has three data consumers:

| Consumer | Needs | Does not need yet |
| --- | --- | --- |
| Lookup screen | Find by ID, find by status with pagination | Saving, deleting, or reading all customers without limits |
| Customer import job | Save customers and read back when needed | Deleting all data |
| Customer suspension workflow | Check status, record reason, and update by rules | Letting callers freely edit every property via a general write API |

If all three receive the same full-CRUD repository, the dependency signature cannot express this difference. A class dedicated solely to lookup could still call `deleteAll()` if the injected repository type exposes that method.

Instead of starting with the question "Which interface has the most convenient methods?", list the operations needed for each consumer. Only then choose the appropriate interface and composition approach.

A small API brings concrete benefits:

- Readers recognize the dependency's role faster.
- The IDE suggests only operations within the chosen contract.
- Adding a write or delete operation becomes a deliberate, reviewable change.
- Callers depend less on unused capabilities of the store module.

A small API must still satisfy business requirements cleanly. Do not hide a legitimate method and force the service to reconstruct a complex, inefficient, or concurrency-unsafe operation just to keep the method count low.

## 3. Extending Means Inheriting Exposed Methods

Consider the declaration:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {
}
```

Even though the interface body is empty, the contract is not empty. It inherits the operations of `CrudRepository`, including saving, reading, counting, and deleting per the corresponding API.

Naming the interface `CustomerReadRepository` does not change the inherited methods either. Similarly, writing a comment "for reading only" does not prevent callers from calling write methods present on the Java type.

If you extend a store-specific interface such as `JpaRepository`, the method set may also include technology-specific operations such as flushing or corresponding batch operations. Those methods are useful when needed, yet they also become part of the dependency visible to callers.

In Java, you cannot remove an inherited public method by redeclaring it with narrower visibility. To exclude a method from the contract, change the inheritance relationship or expose a different interface to the consumer.

## 4. Using the `Repository` Marker to Select Methods

### 4.1. `Repository` Identifies the Domain Type and ID Type

`Repository<T, ID>` is the foundational marker interface. It does not declare all CRUD methods itself.

Therefore, you can start from `Repository` and declare only the exact set of methods needed:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.Repository;

public interface CustomerLookupRepository
        extends Repository<Customer, UUID> {

    Optional<Customer> findById(UUID id);
}
```

In this example:

- `Customer` is the domain type appropriately mapped by the module in use.
- `UUID` is the model's identifier type.
- Callers see `findById` without receiving `save` or `deleteAll` from `CrudRepository`.

When the repository is discovered and proxied by the appropriate module, a method whose signature matches a base repository operation is routed to the appropriate implementation. This is a method-selection mechanism, not a requirement that you manually re-implement every CRUD operation.

Commons provides the shared contract; the repository factory, mapping, and execution capability still belong to the store integration module. Simply having the marker interface on the classpath does not create a data store.

### 4.2. Copying Signatures Deliberately

If the customer import workflow needs to save and look up by ID:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.Repository;

public interface CustomerImportRepository
        extends Repository<Customer, UUID> {

    <S extends Customer> S save(S customer);

    Optional<Customer> findById(UUID id);
}
```

The generic signature of `save` reflects the shape of the corresponding CRUD contract. When selecting methods, match the signatures of the Commons interface in use, including generics, parameters, and return types.

There is no need to copy every method "just in case." If `saveAll` is genuinely needed later, add it together with clearly defined requirements, error handling, and operational scope.

For save operations, callers should use the returned value per the contract:

```java
Customer persisted = importRepository.save(customer);
```

Exposing only a single `save` method does not make insert, update, merge, or new-entity detection identical across every store. It narrows the API at the operation level, while specific save semantics still depend on the module.

### 4.3. Do Not Rename a CRUD Method and Assume It Routes the Same Way

Declaring a method with a business name such as:

```java
Customer register(Customer customer);
```

does not automatically make it an alias for `save`. If the method sits on the repository, Spring Data must have a way to resolve the corresponding implementation or query. Without a matching mechanism, repository creation or invocation may fail.

To provide a `register` operation, you can:

- Write a business service that calls the selected repository.
- Provide a repository fragment and implementation using the mechanism supported by the module.
- Use an appropriate query declaration or custom implementation if the operation truly belongs in the repository layer.

Business-meaningful names have value when paired with clearly implemented behavior.

## 5. Combining Base Methods with Needed Derived Queries

Suppose the `Customer` model has properties `id`, `name`, and `status`; `CustomerStatus` represents the status. The lookup screen needs the ID and name:

```java
import java.util.UUID;

public interface CustomerSummary {
    UUID getId();
    String getName();
}
```

The repository can declare:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface CustomerLookupRepository
        extends Repository<Customer, UUID> {

    Optional<Customer> findById(UUID id);

    Page<CustomerSummary> findByStatus(
            CustomerStatus status,
            Pageable pageable);
}
```

This example assumes the module supports the corresponding derived query, projection type, and pagination. The interface now has two kinds of methods:

| Method | How behavior is resolved |
| --- | --- |
| `findById` | Corresponding base repository signature, using identifier metadata |
| `findByStatus` | Derived query on domain property, with a module-supported return type |

`findById` is a reserved method name for the repository's identifier operation. Do not assume it always queries an ordinary property simply named `id`; ID metadata is the basis for the identifier operation.

`findByStatus` relies on query conventions and the domain model. It does not become valid merely because the method compiles in Java. The module must recognize the property, operator, and return type.

### 5.1. Pagination Shapes Access but Requires Input Rules

Choosing `Pageable` instead of exposing an unparameterized `findAll()` expresses the need to read in pages. However, `Pageable` can also represent an unpaged request where the API supports it.

If business rules mandate pagination, the service or API boundary must validate the request, cap page sizes, and restrict allowed sort fields. Do not assume every call will be bounded just because the signature accepts `Pageable`.

Additionally, `Page` provides total count information. If the UI only needs to know whether more data follows, consider `Slice` when the module supports it and the business contract fits.

### 5.2. Projections Narrow Returned Data, Not Access Permissions

`CustomerSummary` lets callers work only with ID and name in the chosen shape. It also avoids exposing the full persistence model to a screen that needs little data.

However, projections do not decide which customers a user is allowed to view. Data scope filters and access control still must be enforced. How well the actual read data volume is optimized also depends on the projection, query, and module.

## 6. Shared Base Interfaces Should Be Small and Stable

If multiple repositories only need lookup by ID, you can define a base interface:

```java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface LookupRepository<T, ID> extends Repository<T, ID> {
    Optional<T> findById(ID id);
}
```

A concrete repository extends it:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CustomerLookupRepository
        extends LookupRepository<Customer, UUID> {

    Page<CustomerSummary> findByStatus(
            CustomerStatus status,
            Pageable pageable);
}
```

`@NoRepositoryBean` tells the infrastructure that this intermediate interface is not a target for creating a repository bean directly. Concrete repositories bind the domain and ID types needed for each case.

A base interface has broad impact. Adding `deleteAll` to a shared base can expose bulk deletion on every child repository, including those meant solely for lookup.

Before adding a method to a base interface, answer:

1. Do all child repositories genuinely need it?
2. Does it have the same meaning across every domain that uses it?
3. Do the relevant store modules support that contract?
4. Does widening the API distort the role of an existing group of repositories?

There is no need for a giant base containing every utility in the system. Keep a small read base, and place write operations or specialized queries on the appropriate repositories.

## 7. Using `@RepositoryDefinition` When Another Declaration Style Is Needed

Spring Data also provides an annotation defining the domain and ID without requiring the interface to directly extend the `Repository` marker:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(domainClass = Customer.class, idClass = UUID.class)
public interface CustomerQueries {
    Optional<Customer> findById(UUID id);
}
```

This approach can be useful when you want to keep the interface's inheritance hierarchy aligned with your own design. The methods still must be interpreted by the repository factory under the corresponding mechanism.

This is a declaration choice, not a way to establish different access permissions from a standard repository. Nor does it automatically provide implementations for arbitrary methods on the interface.

Within a development team, choose a consistent declaration style with clear rationale. Extending the marker typically expresses domain and ID directly via generics; the annotation expresses them via metadata.

## 8. Distinguishing a Narrow Read API from Actual Read-Only Behavior

The phrase "read-only repository" can mean several different things:

| Level | Meaning | Mechanism to examine |
| --- | --- | --- |
| Java API | The interface exposes no write methods | Inheritance hierarchy and declared methods |
| Returned data | Callers do not receive objects whose persistence state can be mutated easily | DTOs, projections, immutable models, and mapping |
| Transaction | Operations join a transaction boundary configured for reading | Module, transaction manager, and transaction attributes |
| Runtime permissions | The principal is not allowed to perform write operations | Application authorization and data-access account privileges |
| Business invariants | No write path violates domain rules | Services, data constraints, and concurrency control |

### 8.1. Absence of `save` Does Not Guarantee No Data Changes

If a method returns an entity managed within a JPA persistence context, modifying the entity inside a suitable transaction can be persisted via dirty checking without a direct `save` call in that layer.

This is behavior of the integrated technology, not a universal property of every store. It shows why merely counting write methods on an interface is not enough to conclude an execution flow cannot modify data.

If a screen only needs display data, suitable DTOs or projections can make the boundary clearer. Evaluate the concrete return type rather than simply renaming the repository.

### 8.2. `readOnly = true` Is Not a Universal Write Prohibition

In technologies that support it, a read-only transaction attribute can affect optimizations or how transactions are managed. It is not a universal guarantee that every write command will be rejected across all stores, drivers, and configurations.

If the requirement is genuinely to forbid writes, select an enforcement mechanism such as application-level authorization or appropriate data-account privileges. A narrow repository contributes to the design but does not replace those mechanisms.

### 8.3. Not Extending CRUD Still Allows Declaring Write Operations

An interface extending only `Repository` can still declare a derived delete or an update query if the module supports it. The marker does not classify the interface as "read-only."

To evaluate an API, inspect declared methods, inherited methods, fragments, and default methods alike. Neither an interface name nor an annotation by itself fully describes all write paths.

## 9. Placing Business Operations in the Right Boundary

### 9.1. `save` Is a General Persistence Operation

A service calling `save(customer)` can persist arbitrary states depending on the object passed in. If business rules only allow "suspending a customer with a reason," handing `save` directly to every caller makes the contract wider than necessary.

You can expose an application interface:

```java
import java.util.UUID;

public interface CustomerSuspension {
    void suspend(UUID customerId, String reason);
}
```

This interface does not extend `Repository` and does not ask Spring Data to infer a `suspend` operation. A service implementation enforces the rules:

```text
Receive suspension request
    -> validate input and principal
    -> read customer within permitted scope
    -> check current state
    -> apply state transition rules and reason
    -> save via internal repository
    -> return result per application contract
```

Transaction boundaries and concurrent update handling must be chosen according to the store and business requirements. Merely giving a method a business name does not create atomicity.

### 9.2. Repository Fragments Are for Persistence Behavior Needing Extension

If a specialized update operation is needed in the persistence layer, use a fragment and appropriate implementation. For example, a version-conditional update or a specialized query may need store APIs that derived queries cannot express.

Distinguish clearly:

- Services orchestrate rules and multiple business operations.
- Repository fragments implement extended data-access behavior.
- Derived queries express convention-based queries supported by the module.

Choosing the right place keeps interfaces clearer. Do not pack an entire workflow, notifications, and external system calls into a repository just so callers have a single method.

## 10. Exposing Only a Narrow View to Readers

Sometimes an internal repository must support both reads and writes, while one group of callers only needs reads. You can define an intermediate interface without creating a separate bean:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface CustomerReadOperations
        extends Repository<Customer, UUID> {

    Optional<Customer> findById(UUID id);
}
```

The concrete repository adds write operations:

```java
public interface CustomerPersistenceRepository
        extends CustomerReadOperations {

    <S extends Customer> S save(S customer);
}
```

A read-only component depends on `CustomerReadOperations`; a component that genuinely needs writes can depend on `CustomerPersistenceRepository`.

This narrows what readers see at the Java type level while the concrete bean retains write capability. It fits when restricting the API per call site is the design objective.

Define repository scanning scope and bean injection clearly. `@NoRepositoryBean` on the intermediate interface avoids requesting a direct bean for it. If multiple beans match the same read type, resolve bean selection according to your application configuration.

Readers should still avoid casting to the wider repository to perform writes. If business logic needs a new operation, update the contract or route through an appropriate service rather than bypassing the chosen boundary.

## 11. Data Scope Is Also Part of the Contract

Narrowing the method list only answers "which operations are permitted." Business logic also must answer "on which data."

For example, a multi-organization system has a `findById` method with no organization parameter in its signature. If lookups must be restricted to the current organization, a scoped query or a service enforcing the condition may be required.

Assuming the model adds an `organizationId` property, a declaration might be:

```java
Optional<CustomerSummary> findByOrganizationIdAndId(
        UUID organizationId,
        UUID id);
```

The module must support the corresponding derived query and projection. Additionally, the application must decide a trusted source for `organizationId`. Accepting an organization UUID from a request without verification does not enforce authorization.

The same applies to soft-delete state, ownership, or archived data. The closer a method aligns with its usage scope, the easier it is to read, while runtime constraints must still be enforced completely.

## 12. Misleading Ways to Narrow an Interface

### 12.1. Extending CRUD and Overriding to Throw Exceptions

A default method throwing `UnsupportedOperationException` for `deleteAll` does not remove the method from the API. Callers still see it and only fail at runtime.

Furthermore, other delete or write paths may still remain inherited. If the goal is not to expose broad CRUD, re-selecting the interface usually expresses intent more clearly.

### 12.2. Hiding HTTP Methods and Treating the Java Method as Gone

When an application uses a mechanism to expose repositories over HTTP, configuring a method not to be exported can alter the HTTP API. It does not remove that method from the repository's Java interface.

Conversely, a narrow interface does not replace authentication, authorization, or HTTP configuration. Evaluate each boundary at the point where it is actually used.

### 12.3. Relying Solely on Package or Interface Names

Good packages and names guide maintainers. Yet a public interface extending `deleteAll` still exposes that method to any code with access to the type.

If you need to control dependencies between application modules, use module structure, visibility modifiers, and service boundaries appropriately. Do not place all of that responsibility on the repository's name.

### 12.4. Creating Too Many Interfaces with No Practical Difference

There is no need to create a separate interface per call site if all share the same consumer group and the same stable contract. Separation is valuable when it reflects distinct roles, scopes, or responsibilities.

If a component genuinely needs full CRUD and that fits the design, extending a CRUD interface is a valid choice. The principle is to expose enough for the identified need.

## 13. Process for Narrowing an Existing Repository

### Step 1: Inventory Consumers and Operations

Record which components call the repository, which methods are actually invoked, and the corresponding business needs. Distinguish display reads, business writes, and administrative data operations.

### Step 2: Choose the Boundary

Choose among these options:

| Need | Suitable approach to consider |
| --- | --- |
| Need only a few standard repository methods | Extend `Repository` and declare selectively |
| Multiple repositories share a small read need | Base interface with `@NoRepositoryBean` |
| One broad persistence bean with different consumer types | Narrow read interface for read-only consumers |
| Operation with state-transition rules | Business service or application interface |
| Specialized data access not available out of the box | Repository fragment and implementation |
| Genuinely need full CRUD | Keep an appropriate CRUD interface |

### Step 3: Preserve Exact Signatures That Need Routing

Match standard methods against the Commons API in use. For derived queries, check domain properties, operators, and return types. For custom methods, supply an implementation or corresponding query mechanism.

### Step 4: Update Consumer Dependencies

A class that only needs reads should accept the read type. A controller performing a business action should accept an appropriate service instead of a general write repository when business logic requires orchestration.

Compilation errors appearing after narrowing point out where callers still depend on removed operations. Review the need at those sites; do not automatically restore full CRUD just to make errors disappear.

### Step 5: Verify Meaningful Behavior

Confirm the module still creates the repository; standard methods route properly; derived queries and projections run correctly on the store; and services preserve required rules and transaction boundaries.

For data scoping, test cases for not-found or out-of-scope data. For conditional writes, test invalid state or conflict cases if business rules require them.

Inspecting only interface structure does not prove queries and mappings work. Conversely, running against the store does not replace reviewing the method surface exposed to callers.

## 14. Practice Scenario

Initially, an application has a `CustomerRepository extends CrudRepository<Customer, UUID>` used directly by the lookup screen, the import job, and the customer suspension service.

Analyze the redesigned layout:

| Component | Contract it should receive | Reason |
| --- | --- | --- |
| Lookup screen | Read interface, or lookup service returning DTOs | Only needs scoped queries and pagination |
| Import job | Repository or adapter with needed save operations | Exposes exact data-import capability |
| Suspension caller | `CustomerSuspension` | Requirement is a rule-driven state transition, not arbitrary entity saving |
| Suspension service implementation | Internal repository with appropriate reads and writes | Has sufficient capability to execute business logic and concurrency checks |

You can use one internal repository with narrow views above it, or split repositories per module configuration if truly appropriate. You do not have to create an independent repository bean per role for the same domain by default.

What matters is which capabilities are exposed to callers, which bean executes the operations, and where rules are enforced. Interface count alone is not the sole measure of design quality.

## 15. Self-Check Questions

### Question 1

An interface named `ReadOnlyCustomerRepository` extends `CrudRepository`. Can callers see `deleteAll`?

**Suggested answer:** Yes. The interface name does not alter the inherited contract. To avoid exposing that method, change the inheritance relationship or present a narrower type.

### Question 2

Does declaring only `Optional<Customer> findById(UUID id)` on an interface extending `Repository` mean you must write the implementation yourself?

**Suggested answer:** Not necessarily. A method with the matching base repository signature can be routed to the module's implementation when the repository is properly configured. Commons alone does not provide a store for execution.

### Question 3

Does adding `Customer register(Customer customer)` to an interface automatically create an alias for `save`?

**Suggested answer:** No. It needs an appropriate query mechanism or implementation. If `register` is a business workflow, a service is usually the boundary to consider.

### Question 4

Why shouldn't `deleteAll` be added to a base interface just because one child repository needs it?

**Suggested answer:** The method would be exposed across every repository extending that base. Place it in the contract that genuinely needs the operation or an appropriate administrative boundary.

### Question 5

A repository without `save` returns a JPA entity. Is that enough basis to conclude the service cannot modify data?

**Suggested answer:** Not enough. The entity may be managed, and changes can be persisted via dirty checking in an appropriate context. Examine the return type, transaction boundaries, and execution mechanism.

### Question 6

Does a method accepting `Pageable` automatically prevent all unbounded reads?

**Suggested answer:** No. You must decide whether unpaged requests are allowed and validate page size at an appropriate boundary. Pagination support also depends on the module and query.

### Question 7

Does marking a method as not exported over HTTP remove that method from the Java repository?

**Suggested answer:** No. HTTP export and the Java method surface are two separate boundaries. Design and control each boundary according to its usage.
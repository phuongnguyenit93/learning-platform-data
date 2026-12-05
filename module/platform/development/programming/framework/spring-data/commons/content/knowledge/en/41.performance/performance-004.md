# Closed Projections, Open Projections, and Optimization Limits

An API that only returns an ID and full name does not necessarily load only the ID and full name from the datastore. The application may have read the entire entity and only afterward converted it into a small object before returning the result. Projections help describe the required read data, yet actual optimization depends on the projection type, query, mapping, and store.

In the **Performance** chapter of the **SPRING_DATA_COMMONS** module, this lesson focuses on closed projections, open projections, and the limits of inferring performance from return types. Repositories, derived queries, pagination, sorting, and projections are abstractions that work together; Spring Data Commons does not provide a uniform execution plan across every datastore.

## 1. Distinguish Data Needed from Data Actually Loaded

Suppose a staff directory list needs:

```text
id
fullName
```

Whereas the `Person` entity also has:

```text
firstName, lastName, tenantId, active, createdAt,
profileNotes, avatar, address, and other properties
```

There are at least four cost layers to distinguish:

1. Which records the store finds: filtering, indexes, joins, and sorting.
2. Which fields the store returns: data width and number of records transferred.
3. Which objects the application builds: entities, tuples, DTOs, or projection proxies.
4. How the application accesses and transforms results: getters, SpEL, relationships, and serialization.

A change that only shrinks the JSON response can improve the final layer without reducing the first three. Conversely, a projection that narrows the select list can reduce transferred data and mapping without making an unindexed filter cheap.

```text
Repository method
       |
       v
Store module analyzes query and result type
       |
       v
Query plan along with selected data
       |
       v
Mapping into entity, DTO, or proxy
       |
       v
Calling accessors, computing, building response
```

To evaluate optimization, you must inspect this entire chain instead of merely counting getters on an interface.

## 2. Closed Projections: Determinable Set of Input Properties

A closed projection is an interface whose accessors map to properties of the target aggregate. For example:

```java
public interface PersonNameView {

    Long getId();

    String getFirstName();

    String getLastName();
}
```

Assuming the `Person` entity indeed has matching `id`, `firstName`, and `lastName` properties, Spring Data can know the dataset required to build this view and the store module can use that information to optimize the query. This optimization opportunity is described in [Spring Data Commons projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.closed).

### 2.1. Repository Example with a Derived Query

Assume the illustration uses Spring Data JPA, with entity mapping and repository infrastructure already configured:

```java
import org.springframework.data.repository.Repository;

import java.util.List;

public interface PersonRepository extends Repository<Person, Long> {

    List<PersonNameView> findNamesByTenantIdAndActiveTrue(Long tenantId);
}
```

Key semantics to keep clear:

- The query predicates are `tenantId` and `active`.
- The returned element type is a closed projection.
- The JPA module decides how to construct the query and corresponding projection.

An expected SQL shape in a simple case is:

```sql
SELECT p.id, p.first_name, p.last_name
FROM person p
WHERE p.tenant_id = ?
  AND p.active = true;
```

This illustrates query shape, not a promise that every provider or every store will generate this exact statement. Mappings, declared queries, versions, and execution techniques can produce differences.

### 2.2. Closed Does Not Mean the Query Only Uses Returned Fields

Fields like `tenantId` or `active` can still participate in filter predicates even without getters on the projection. Columns serving indexes, sorts, or joins can also affect the execution plan.

Limiting returned data and limiting how much work the store must perform are related but distinct tasks.

## 3. Simple Computed Values Can Use Default Methods

If full name is merely concatenated from two properties already present in the projection, you can place a pure-computation `default` method on it:

```java
public interface PersonNameView {

    Long getId();

    String getFirstName();

    String getLastName();

    default String getFullName() {
        return getFirstName() + " " + getLastName();
    }
}
```

The example assumes both name parts are non-null. If the domain allows null or blank strings, define an appropriate formatting rule rather than treating this string concatenation as a universal full-name rule for every application.

The `default` method above relies only on the declared accessors, so it does not require an unspecified entity property. This is an appropriate approach when the logic can be performed entirely from the projection's input set.

However:

- There is no guarantee that repeated getter calls are memoized.
- A `default` method containing CPU-intensive work can still slow down result reading.
- If an accessor returns a complex relationship, accessing that relationship must be evaluated separately.

The benefit comes from keeping the data dependency set explicit and the computation simple, not automatically from the `default` keyword itself.

## 4. Open Projections: SpEL Can Use State Hard to Infer

Open projections use `@Value` expressions to compute results, for instance:

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonDisplayView {

    Long getId();

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getFullName();
}
```

`target` represents the backing source object used to evaluate the projection. The expression looks simple in the example, yet SpEL can also access other properties, traverse relationships, or invoke beans.

Spring Data cannot rely on the accessor set as it does with closed projections to deduce every property an arbitrary expression might need. Therefore, it does not have the same opportunity to automatically narrow fetched data from projection analysis in that way. See [open projections and SpEL](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.open).

### 4.1. What Not to Over-Infer

You should not turn that observation into absolute claims such as:

- Every open projection always runs slower than every closed projection.
- Every open projection forces the exact same `SELECT *` style query.
- Open projections eliminate all index or filter predicate optimizations.

A query can still filter well, use indexes, and have a well-defined set of fields specified by another mechanism. What is constrained here is the ability to infer the required property set solely from a projection containing arbitrary expressions.

If a query or mapping actively selects the input data, the expression must still be compatible with that data. It cannot read an unprovided property simply because an accessor has `@Value`.

### 4.2. Delegating SpEL to a Bean Does Not Restore Automatic Inference

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonLabelView {

    Long getId();

    @Value("#{@personLabelFormatter.format(target)}")
    String getLabel();
}
```

This organizes logic better than a long inline SpEL string, but it does not turn the data dependencies of `format(target)` into a static property set declared by the projection itself.

If the formatter reads additional relationships or calls a repository, evaluating labels can trigger extra I/O per element. Moving code into a bean improves where the logic lives; data access cost must still be measured.

## 5. Comparing Options by Data and Cost

| Option | How Inputs Are Determined | Read-Data Optimization Opportunity | What Still Needs Verification |
| --- | --- | --- | --- |
| Full entity | Entity mapping and query | Depends on mapping, fetch plan, and query | Which entities are materialized, relationships, and dirty tracking |
| Closed interface | Accessor properties | Store can narrow data from known property set | Actual query, nested properties, and module support |
| Closed interface with pure default method | Accessors plus logic using only those accessors | Can preserve opportunities similar to the base property set | CPU, invocation count, and null handling |
| Open interface using SpEL | Expressions that can use target or beans | Cannot infer full dependencies via standard closed analysis | Backing data, induced I/O, and evaluation cost |
| DTO or record projection | Constructor and matching query | Can select a concrete field set per store | Constructor, column types, query, and mapping |
| Map entity to DTO after reading | Application logic post-query | Cannot recover data cost already loaded beforehand | Initial fetch plan and extra objects created |

None of these options eliminates the need to define record counts, predicates, and result size bounds.

### 5.1. An Estimate Only to Identify Reducible Cost

Illustrative assumptions, not benchmark results:

```text
1,000 records

Average transferred data if wide load: about 4 KiB/record
Average transferred data if fetching only needed fields: about 128 bytes/record

Corresponding record data portion:
- About 3.9 MiB
- About 0.12 MiB
```

This estimate only illustrates the impact of data width. It excludes protocol overhead, encoding, compression, index scans, object memory, and query execution time. Do not use it to claim an API will speed up by that exact ratio.

## 6. DTOs and Explicit Queries When Field Control Is Needed

A record-style DTO can express inputs explicitly:

```java
package com.example.readmodel;

public record PersonNameDto(
        Long id,
        String firstName,
        String lastName) {

    public String fullName() {
        return firstName + " " + lastName;
    }
}
```

With Spring Data JPA, an explicit constructor expression can be used:

```java
import com.example.readmodel.PersonNameDto;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface PersonReadRepository extends Repository<Person, Long> {

    @Query("""
        select new com.example.readmodel.PersonNameDto(
            p.id, p.firstName, p.lastName)
        from Person p
        where p.tenantId = :tenantId
          and p.active = true
        """)
    List<PersonNameDto> findNameDtos(@Param("tenantId") Long tenantId);
}
```

The example assumes a JPA entity named `Person` with the corresponding properties. This is chosen for a JPA example, not a shared query syntax across MongoDB, JDBC, R2DBC, or every other module.

DTOs do not use interface proxies through the same mechanism as projection interfaces and do not automatically provide recursive projection interfaces. The constructor must match the data returned by the query; DTOs with multiple constructors need appropriate guidance per API and module.

### 6.1. Interface Projection with Explicit Select and Aliases

Another JPA option:

```java
@Query("""
    select p.id as id,
           p.firstName as firstName,
           p.lastName as lastName
    from Person p
    where p.tenantId = :tenantId
      and p.active = true
    """)
List<PersonNameView> findExplicitNames(@Param("tenantId") Long tenantId);
```

This snippet sits inside a repository with the corresponding JPA `Query` and `Param` imports. Aliases must map accurately to the interface accessors.

Do not copy aliases meant for an interface projection verbatim into a constructor expression and assume syntax and mapping remain identical. Details on how JPA builds tuples, DTOs, and query rewriting are described in [projections with Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa).

Nor should you rely on rewriting capabilities in one version to assert that every string-declared query is automatically narrowed for DTOs on every stack. When control is required, read the actual query and verify mapping behavior in the release in use.

## 7. Nested Projections Do Not Automatically Guarantee Loading Only Small Fields

Example:

```java
public interface PersonWithCityView {

    Long getId();

    String getFirstName();

    AddressCityView getAddress();

    interface AddressCityView {
        String getCity();
    }
}
```

Looking at Java, the view only needs one property of `address`. Yet the storage-layer outcome depends on whether `address` is an embedded value, a nested document, or a relationship to another entity.

In JPA, projection narrowing is specifically tied to top-level properties. Nested properties resolved via joins can cause the related entity portion to be materialized more broadly than the getter count suggests. The JPA documentation notes this limitation explicitly; do not treat `getCity()` as firm proof that only a single `city` column of the relationship is loaded.

### 7.1. Also Watch Query Counts After Calling Getters

A measurement that calls the repository and immediately stops can miss I/O occurring when:

- Calling nested getters.
- Evaluating SpEL expressions that traverse relationships.
- A formatter accesses additional data.
- A serializer walks accessors or nested structures.

With N items, if each item triggers an auxiliary query to fetch a relationship, the application can hit an N+1 pattern. Projections do not automatically cure every fetch plan issue.

Not every nested projection causes N+1; a join query or a different mapping strategy may handle it in the same access. Inspect the actual execution path before concluding.

### 7.2. When Needed Data Is Flat, Consider a Flat Query

If a screen only needs ID, full name, and city, a flat DTO with a query selecting those exact components can be easier to evaluate than a chain of nested proxies. In JPA, choosing `left join` versus `inner join` also determines whether records without an address are excluded.

Optimization must preserve semantics. A query that is faster because it accidentally drops people without an address is not a valid improvement for the same contract.

## 8. Limits That Projections Do Not Solve on Their Own

### 8.1. Filter Predicates and Indexes

If a query must scan large amounts of data due to unsuitable predicates or indexes, reducing the number of returned fields may have little noticeable effect on total time. Conversely, an already well-filtered query can benefit substantially from avoiding large fields.

Do not add indexes based merely on projection getter counts. Indexes must be designed around workload, selectivity, predicates, ordering, and store characteristics.

### 8.2. Sorting, Joins, and Total Counts

A narrow projection does not remove sort or join costs. Sorting by a property that is not returned can still heavily influence the execution plan.

A method returning `Page` may need a count query to obtain the total element count. If the count is the most expensive part, switching from an entity to a projection will not eliminate that cost by itself. `Slice` or a result type without a total may fit when the UI contract allows, though that is a separate API decision.

### 8.3. Result Count and Memory

Loading millions of small projections into a `List` can still create memory pressure. You must bound element counts or use store-supported pagination, scrolling, or streaming mechanisms.

Reactive publishers also do not guarantee bounded memory across the entire data pipeline: collecting all elements into a single collection still carries the corresponding cost. Projections are only one part of read-data design.

### 8.4. Caching and Persistence State

Caches can make entity measurements unusually fast, or make a before-and-after comparison run under unequal conditions. If you benchmark a projection on a cold cache and an entity on a warm cache, the conclusion will poorly reflect the projection's isolated impact.

Separate cold-cache and warm-cache conditions according to measurement goals; do not use a context-free number to choose result types for every screen.

### 8.5. Unreturned Fields May Still Have Been Loaded

An interface exposing only ID and label does not prove other fields were never present in memory. If requirements demand restricting data actually read, inspect the store's select or document projection and the entire data access path.

Projections are a tool for modeling read data; row-level or field-level authorization still requires appropriate application and store mechanisms.

## 9. Do Not Optimize by Only Swapping the Wrapper After the Query

Example of a conversion step happening after requesting the entity:

```java
List<PersonNameDto> names = people
        .findByTenantIdAndActiveTrue(tenantId, Person.class)
        .stream()
        .map(person -> new PersonNameDto(
                person.getId(), person.getFirstName(), person.getLastName()))
        .toList();
```

This assumes the repository has a matching dynamic projection method. Small DTO objects can be useful in the application layer, yet the mapping step cannot reclaim the data cost the entity query already loaded beforehand.

Similarly, wrapping an already-materialized entity in a projection proxy only changes how the existing object is viewed; it does not turn back time to fix the query that already ran.

### 9.1. Dynamic Projections Must Be Measured Per Chosen Type

A repository can declare:

```java
<T> List<T> findByTenantIdAndActiveTrue(Long tenantId, Class<T> type);
```

Different invocations:

```java
people.findByTenantIdAndActiveTrue(tenantId, Person.class);
people.findByTenantIdAndActiveTrue(tenantId, PersonNameView.class);
people.findByTenantIdAndActiveTrue(tenantId, PersonDisplayView.class);
people.findByTenantIdAndActiveTrue(tenantId, PersonNameDto.class);
```

Having the same search criteria does not mean the chosen types produce the same materialization or the same cost. Verify module and query support for each result type.

### 9.2. Do Not Force Base CRUD Methods into Projections via Return Type Alone

Base repository methods do not automatically become projection queries simply by redeclaring them with a desired type. Java signatures must still remain compatible, and the base method execution path may still be used.

Define a dedicated query method with clear meaning, or use an explicit query mechanism supported by the module. Do not treat changing the return type of `findById` or a base method as a universally guaranteed optimization.

## 10. Measuring Projections Against the Same Output Contract

A useful comparison must keep the following identical:

- Tenant, filters, dataset, and element count.
- Ordering, page size, and page position.
- Concurrency level and connection configuration.
- Caching, transaction, and fetch policies.
- Output data the caller actually needs.

For example, if a closed interface exposes `firstName`, `lastName`, and `fullName`, while an open interface exposes only `fullName`, serializing the two interfaces directly can produce two different responses. When comparing for the same API, both can be mapped into one standard response:

```java
public record PersonListRow(Long id, String fullName) {
}
```

Include the corresponding conversion step in the measurement path, while also tracking what data was loaded upstream.

### 10.1. Quantities Worth Observing

| Quantity | Question It Helps Answer |
| --- | --- |
| Statements or requests sent to the store | Was the field set narrowed as intended? |
| Number of data accesses | Are auxiliary queries triggered when getters or serializers run? |
| Record count and returned data width | Were transfer and mapping load reduced? |
| Execution plan | Does the main cost lie in scans, joins, or sorts? |
| Allocation and heap | Were large objects or fields avoided? |
| Application-side CPU | Do SpEL, formatters, or serialization take significant time? |
| Latency and percentiles under realistic load | Is the impact still visible under real conditions? |

There is no need to turn every functional test into a benchmark. When you have a specific performance hypothesis, measure the relevant path with sufficiently representative data and repeatable conditions.

### 10.2. A Targeted Experiment Process

1. Pick a frequently executed read query and state the required output data explicitly.
2. Observe the query and all getters actually consumed.
3. Compare entity, closed projection, or DTO under identical conditions.
4. If using an open projection solely for string concatenation, test a pure `default` method or DTO mapping with the same semantics.
5. Inspect the plan and re-measure to identify remaining bottlenecks.
6. Verify correctness: record counts, nulls, tenant isolation, sorting, and paging must remain unchanged.

If a count query or join still dominates latency, the next optimization step must target that cost. Do not keep renaming an interface merely because it is already called a projection.

## 11. Choosing an Implementation Based on Data Needs

| Need | Reasonable Starting Point | What to Confirm |
| --- | --- | --- |
| List needing only a few root attributes | Closed projection or DTO | Whether the module narrows read data |
| Value composed from already-selected fields | Pure default method or DTO mapping | Null handling and computation cost |
| Display logic needing data or beans outside the field set | Consider open projection or a dedicated read-model builder service | Dependencies, I/O, and invocation counts |
| Flat report across multiple relationships | Explicit query and DTO suited to the store | Joins, cardinality, counts, and mapping |
| Need to mutate entity per business rules | Entity and appropriate transaction boundaries | Do not use read projections to replace update semantics |
| Need to drop large fields or over-fetched data | Explicit query field list or verified projection | Data actually returned by the store |

Closed projections create an opportunity to identify the data needed for a view ahead of time. Open projections increase computation flexibility while making dependency inference harder. Ultimate performance must be evaluated through queries, mapping, and how results are consumed on each store; a small Java type is only the starting point for optimization.

# Query optimization limits of open projections

## Lesson objectives

A projection exposing only two getters does not guarantee that the database reads only two fields. With open projections, SpEL expressions can require more data than the interface signature shows, so Spring Data cannot apply the same property-inference optimization as with closed projections.

After this lesson, you will be able to:

- Explain optimization limits stemming from open-projection metadata.
- Distinguish API response size, data fetched by the query, and getter evaluation costs.
- Identify the impact of associations, helper beans, and expression evaluation timing.
- Choose appropriately among closed projections, default methods, DTOs, or explicitly declared queries.
- Determine what evidence to observe when evaluating performance on a specific store.

This lesson belongs to the **Projection interface** chapter of the **SPRING_DATA_COMMONS** module. Commons provides repository and projection abstractions and metadata; the datastore module decides how to generate queries, select fields, and map results. Examples apply only when the module supports the corresponding projection and query forms.

## 1. The limitation lies in inferring input data

Consider a properly mapped aggregate:

```text
Customer
├── id: Long
├── tenantId: String
├── active: boolean
├── givenName: String
├── familyName: String
├── biography: String
└── address: Address
```

A list screen needs the ID and a display name. Assume both name properties are non-null so we can focus on optimization behavior.

### 1.1. Closed projections clearly state which properties must be read

```java
public interface CustomerNameFields {

    Long getId();

    String getGivenName();

    String getFamilyName();
}
```

The accessors match domain properties. The infrastructure knows which values must be supplied to back this interface.

The module can use that information to limit the data fetched. "Can" is not a guarantee that every query, mapping, and store produces the exact same minimal query form.

### 1.2. Open projections describe a computation

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerOpenLabel {

    Long getId();

    @Value("#{target.givenName + ' ' + target.familyName}")
    String getLabel();
}
```

`label` is not an existing domain property. It is computed with SpEL when the projection method is called.

A human reading this expression sees that two name properties are needed. However, the open-projection contract is not a general dependency analyzer for arbitrary SpEL expressions. An expression could also invoke methods, traverse associations, or pass the entire source to a bean.

The Spring Data Commons documentation explicitly notes that open projections do not receive the query optimization derived from knowing the exact set of properties needed for the proxy, because expressions may access any property of the aggregate. See [closed and open projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

### 1.3. Even a simple expression is still an open projection

The following looks like an ordinary getter:

```java
@Value("#{target.givenName}")
String getLabel();
```

Yet it is still a method annotated with `@Value`. Do not rely on the expression being short or mentioning only one property to assume Spring Data will treat it as a closed projection.

Similarly, omitting other getters from the interface does not prove less source data is loaded.

## 2. Inspect metadata instead of counting getters

In Commons, `ProjectionInformation` describes a projection. Two key concepts are:

- `getInputProperties()`: information about recognized input properties.
- `isClosed()`: whether supplying only those input properties is sufficient to build a working proxy.

With open projections, the list of plain accessors does not represent all potential dependencies of expression-backed methods.

You can inspect metadata without running a query:

```java
import org.springframework.data.projection.SpelAwareProxyProjectionFactory;

SpelAwareProxyProjectionFactory factory =
        new SpelAwareProxyProjectionFactory();

boolean closed = factory
        .getProjectionInformation(CustomerNameFields.class)
        .isClosed();

boolean open = factory
        .getProjectionInformation(CustomerOpenLabel.class)
        .isClosed();

System.out.println(closed); // true
System.out.println(open);   // false
```

This code illustrates interface classification; it does not verify SQL statements or actual MongoDB fields returned.

The semantics of `isClosed()` are described in [ProjectionInformation API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/ProjectionInformation.html). Metadata is an input to module decisions; it is not the database execution plan.

## 3. Three datasets commonly conflated into one

For `CustomerOpenLabel`, distinguish:

| Dataset | Example |
| --- | --- |
| Values the expression needs to compute its result | `givenName`, `familyName` |
| Values the query actually fetches and maps | Depends on query, store, and fetch behavior |
| Values in the public API response | May contain only `id`, `label` |

A short JSON response speaks only to the output at the end of the pipeline.

```text
Database/store
    → data returned by query
    → projection source object
    → computed getter
    → DTO or serializer
    → API response
```

Trimming fields at the final step does not retroactively reduce the work done in earlier steps.

### 3.1. Result-width cost model

Suppose, purely for illustration:

- A wide source result carries roughly 6,000 bytes of data per customer.
- A result containing only `id` and the two name components carries roughly 120 bytes.
- Both return 50 customers.

The raw payloads are roughly 300,000 bytes and 6,000 bytes, respectively. This is a hypothetical calculation, not a benchmark or measured figure from a database.

The example shows why trimming fields in the final response may leave source transfer and mapping costs untouched. Still, do not conclude speed scales linearly with byte count: read cost, sorting, network, mapping, caching, and application processing all factor in.

### 3.2. Losing an optimization opportunity does not mean selecting everything always

State both points accurately:

1. You cannot rely on inferring the full set of required properties from an open projection.
2. Actual query behavior is still shaped by query type, mapping, provider, and store configuration.

Do not claim every open projection always loads the entire table, every column, every association, and every binary blob. Those are implementation-specific conclusions that must be verified individually.

Conversely, when a query selects only a few fields because it was written explicitly to do so, do not treat that as proof that an open projection optimized SpEL dependencies on its own.

## 4. Comparing two queries with the same business requirement

In an application with configured repositories:

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface CustomerReadRepository
        extends Repository<Customer, Long> {

    List<CustomerOpenLabel>
    findOpenByTenantIdAndActiveTrueOrderByIdAsc(
            String tenantId,
            Pageable pageable);

    List<CustomerNameFields>
    findNamesByTenantIdAndActiveTrueOrderByIdAsc(
            String tenantId,
            Pageable pageable);
}
```

`Open` and `Names` before `By` are descriptive parts of the method names. Both examples filter by the corresponding tenant and `active = true`, ordered by ascending ID.

Use the same tenant and same page size when comparing:

```java
Pageable firstPage = PageRequest.of(0, 50);

List<CustomerOpenLabel> openRows =
        repository.findOpenByTenantIdAndActiveTrueOrderByIdAsc(
                tenantId, firstPage);

List<CustomerNameFields> nameRows =
        repository.findNamesByTenantIdAndActiveTrueOrderByIdAsc(
                tenantId, firstPage);
```

This call uses `PageRequest` and `Pageable` from `org.springframework.data.domain`. Both methods return a page-limited `List`, without requesting total element counts as a `Page` would.

### 4.1. Variables that must stay constant

A meaningful comparison requires keeping the same:

- Filter criteria and tenant scope.
- Ordering, page size, and page position.
- Equivalent dataset or data state.
- Final output requirements.
- Relevant association configurations and measurement environment.

If one side receives 50 items while the other receives all customers, the results no longer isolate the effect of the projection type.

### 4.2. Compare the full lifecycle of consuming results

Do not time only the return from the repository call. Include building the display name, DTO mapping, and accessing every getter the application actually uses.

If `getLabel()` is invoked after the timer stops, expression evaluation or secondary query costs may be excluded from your measurement.

The goal is comparing two ways of completing the same feature, not merely two timestamps when proxies are handed back.

## 5. Optimizations that can still operate

Open projections do not disable every database optimization.

| Mechanism | How to understand it |
| --- | --- |
| Query filters | Still executed according to query and store |
| Indexes for search predicates | Can still be used per the execution plan |
| Database sorting | Still follows the query and store capabilities |
| Limits or pagination | Can still bound result counts per module contract |
| Explicitly declared select/field list | Remains part of the query; must provide enough data to map |
| Inferring field set from an open projection | Does not have the same basis as a closed projection |

For example, a query by tenant and status can still use an appropriate index. The difference is that each matched item may carry more data or mapping work than someone looking only at the interface might expect.

### 5.1. Fewer fields do not guarantee a covering query

A closed projection can create an opportunity to select fewer fields. It does not create indexes, guarantee an index-only covering scan, or force the database to pick that index.

Consider filter predicates, sort properties, selected values, mapping, and the execution plan together.

### 5.2. Pagination does not turn Java-computed fields into query fields

`@Value` creates `label` on the projection; it does not create a `label` property for derived queries or sort clauses.

Fetching 50 customers and then sorting by `getLabel()` only reorders those 50 customers. It does not produce the true first 50 customers across the entire dataset sorted by that rule.

If filtering or sorting the entire dataset by a derived value is required, express the computation in the query/store or model an appropriate read property.

## 6. Helper beans organize code; they do not restore field optimization

You can move name-formatting logic into a bean:

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerBeanLabel {

    Long getId();

    @Value("#{@customerLabelFormatter.format(target.givenName, target.familyName)}")
    String getLabel();
}
```

Assume the `customerLabelFormatter` bean has a public `format(String, String)` method.

This keeps the expression short and lets you test formatting logic in Java. However, the method still uses `@Value`, so the projection remains open.

A helper could also depend on:

- Preferred-name selection rules.
- Locale or formatting settings.
- Other properties on the source.
- Another data source if the helper is designed that way.

Spring Data does not analyze an entire Java method and every branch it calls to infer a minimal field list.

### 6.1. Computing values and fetching data are two separate problems

Putting name concatenation into a bean solves where logic lives. To control what data the query fetches, you still have to choose an appropriate projection or query.

If the helper only needs two strings, another approach is fetching the two strings with a closed projection and explicitly calling the helper in the service. That makes both data dependencies and where logic runs explicit.

### 6.2. Hidden costs inside getters

If a helper executes extra queries or network calls per customer, a getter can trigger repeated I/O.

Do not assume getter values are memoized simply because parsed expressions may be cached in an infrastructure layer. A mapper and a serializer may invoke the same getter multiple times.

For instance, 50 items where each has its getter called twice and the helper calls an external service per evaluation can produce 100 calls. Design around the helper's actual cost, not just a shorter expression string.

## 7. Nested associations make cost hard to infer from the interface

Suppose `address` is a mapped JPA association and an expression reads the city:

```java
@Value("#{target.address.city}")
String getCity();
```

Even when the result is just a string, obtaining that string can involve the related object and its loading state.

Possibilities to check against the mapping:

- The initial query already loaded the needed data.
- A join increases the amount of data selected or mapped.
- The getter accesses a lazy association and triggers extra queries.
- Access occurs outside the required persistence context scope and fails.

Do not claim every case produces N+1. That pattern only occurs when iterating items triggers corresponding per-item fetches.

The Spring Data JPA documentation also notes that property selection limits apply at the top level and discusses the effect of nested properties causing joins. See [projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa).

### 7.1. Nested closed projections also need inspection

Converting an expression into a nested interface does not guarantee every join selects only a single column on the associated side.

Closed/open is one classification axis. Path depth, fetch plans, and query forms are other axes.

Thus, concluding "it is closed so it definitely fetches only three columns" can still be wrong when a projection includes associations.

### 7.2. Fewer getters does not mean fewer entities in memory

If query execution builds the projection source from managed entities, the persistence context may retain them and their related state.

A small DTO in the response does not undo entity materialization costs that already happened earlier.

Conversely, do not assume every interface projection materializes full managed entities. A tuple result or another mapped structure can behave differently. Identify the exact result representation used by the query.

## 8. Option 1: closed projection with a default method

For logic that only combines known properties, you can extend an input interface:

```java
import java.util.Objects;

public interface CustomerDefaultLabel extends CustomerNameFields {

    default String getLabel() {
        String given =
                Objects.toString(getGivenName(), "").trim();
        String family =
                Objects.toString(getFamilyName(), "").trim();

        String label = (given + " " + family).trim();
        return label.isEmpty() ? "Not updated" : label;
    }
}
```

The default method uses only existing accessors. There is no `@Value` requiring dynamically evaluated dependencies.

When all inherited accessors match the domain, this approach preserves the closed characteristic. It gives the module a basis to recognize `id` and the two name components as the data required for the projection.

### 8.1. What this approach improves

- Data dependencies are stated through explicit getters.
- Simple logic resides in Java, easy to rename and test.
- No SpEL is needed for name concatenation.
- Retains the opportunity to use closed-projection field selection in supporting modules.

### 8.2. What still needs a decision

The `getGivenName()` and `getFamilyName()` getters are also public on the interface. If the API response must contain only `id` and `label`, do not hand the projection directly to a serializer while ignoring the output contract.

You can map it to a DTO:

```java
public record CustomerListItem(Long id, String label) {

    public static CustomerListItem from(CustomerDefaultLabel row) {
        return new CustomerListItem(row.getId(), row.getLabel());
    }
}
```

This record example uses Java 17 language level. The DTO keeps strictly the two API fields, while the internal projection holds the properties required to compute them.

A small DTO constructed **after loading a wide entity** does not retroactively fix query cost. Improvements must start from the queried type and mapping at the source.

## 9. Option 2: explicitly declare `select` in the store query

If you need tight control over returned data, write a query tailored to the module.

The example below is for **Spring Data JPA**, assuming an entity named `Customer` with the properties listed earlier:

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface CustomerQueryRepository
        extends Repository<Customer, Long> {

    @Query("""
            select c.id as id,
                   c.givenName as givenName,
                   c.familyName as familyName
            from Customer c
            where c.tenantId = :tenantId
              and c.active = true
            order by c.id asc
            """)
    List<CustomerNameFields> findActiveNameFields(
            @Param("tenantId") String tenantId,
            Pageable pageable);
}
```

The aliases match the accessors of `CustomerNameFields`. Label computation can happen after reading these values.

This snippet uses a Java 17 text block. It is not a portable query across every store.

### 9.1. Selecting fewer values does not bound all database work

Even when returning only `id` and two name components, the database must still evaluate tenant filters, status filters, and ordering.

A narrower query projection does not mean the number of scanned rows drops proportionally. Indexes and execution plans must still be examined separately.

### 9.2. Do not use an open projection to compensate for a field-missing `select`

Suppose a query selects only `id`, while the projection also uses:

```java
@Value("#{target.givenName + ' ' + target.familyName}")
String getLabel();
```

Do not assume the infrastructure will automatically add the two name fields to the declared query.

Missing dependencies can manifest differently depending on the source and mapping: property-read failures, unexpected values, or conversion errors. The fix is aligning the query and projection, not simply adding a computed getter.

### 9.3. Compute in the database when the requirement belongs to the query

If business logic needs to filter, sort, or group by the derived name, a query computing it in the store may be a better fit.

However, explicitly verify:

- String concatenation functions and null semantics.
- Normalization rules, collation, and locale.
- Aliases, result types, and mapping behavior.
- Backend support for indexes or expression indexes.

A value returned by the database via an alias and a getter using SpEL are two different mechanisms. Do not treat projection SpEL as syntax that Spring Data automatically translates into a database expression.

## 10. Option 3: DTO/query model with explicit inputs

A class-based projection or record can represent the required input dataset:

```java
public record CustomerNameData(
        Long id,
        String givenName,
        String familyName) {
}
```

Modules supporting DTO projections can use constructor metadata to map data; exact query generation still follows the module's contract.

Then a service or mapper constructs `CustomerListItem`. Name concatenation happens explicitly in application code instead of behind a SpEL getter.

### 10.1. DTOs do not automatically make every query efficient

Simply changing the return type does not replace checking:

- Whether the query is written or derived properly for the DTO.
- Whether constructor parameters, types, and names/aliases match.
- Whether the query still loads full entities and converts afterwards.
- Whether extra associations or fields are being loaded alongside.

A well-designed DTO expresses the requirement. Fetching the right data is the combined responsibility of the query, mapping, and module.

### 10.2. When is keeping an open projection still reasonable?

An open projection can make sense when:

- The result set is small and source cost has been verified as acceptable.
- The needed data is already available for the current unit of work.
- The expression or helper provides a convenient read value with predictable cost.
- Its simplicity brings clear value for that feature.

There is no need to rewrite every open projection into another style merely because of the "open" label. Evaluate actual cost and the needs of the read path.

Conversely, for large lists or wide source entities, never use a small getter count as proof that the query is lightweight.

## 11. Differences across stores

| Aspect | Shared abstraction | What must be verified in a specific module |
| --- | --- | --- |
| Interface projection | Proxy providing read methods | Source shape, mapping, and return-type support |
| Open projection | Values computable via expressions | Which data is fetched to populate the source |
| Closed projection | Identifiable set of input properties | How that set becomes a select/field list |
| Nested associations | Can express property paths | Joins, references, embedded documents, and fetch behavior |
| DTO | Input dataset modeled via constructor | Constructor query mechanism and mapping rules |
| Performance | Requires identical business requirements to compare | Indexes, planner, driver, provider, and caches |

With JPA, questions may revolve around select lists, joins, tuples, managed entities, and lazy loading.

With MongoDB, inspect query filters, field projections, returned document data, and mapping behavior. The module documentation covers interface projections and closed/open distinctions in [Spring Data MongoDB projections](https://docs.spring.io/spring-data/mongodb/reference/repositories/projections.html).

Do not take SQL observed in JPA as a conclusion for document stores. Nor assume every module has identical projection support or optimization algorithms.

## 12. What evidence should you use to evaluate performance?

You can break observation into four layers:

| Layer | Useful evidence |
| --- | --- |
| Query | Predicates, select/field list, sort, limit, joins |
| Store | Execution plan, rows/documents scanned, data returned |
| Mapping | Entities/DTOs/proxies instantiated, memory, and managed state |
| Result usage | Getter calls, secondary queries, helper I/O, serialization |

### 12.1. Observing the real usage flow

An evaluation process can include:

1. Prepare data representative of record counts and row widths.
2. Run the exact same filters, sorting, and page size.
3. Invoke every getter that the mapper or API actually uses.
4. Record both the initial query and any subsequent queries triggered.
5. Compare data volume, time, and memory for identical output.
6. Re-verify behavior after changing the projection or query.

This is a practical guide for your application, not measurements executed in this lesson.

### 12.2. Factors that easily skew conclusions

- **Caching:** subsequent runs may be faster due to caches rather than the projection.
- **Count queries:** comparing `Page` against `List` can differ in query count due to metadata needs.
- **Lazy getters:** cost occurs after the repository call returns.
- **Different page sizes:** changes the number of items processed.
- **Different helpers:** one side just concatenates strings while the other calls an external service.
- **Different data scopes:** the two filters no longer enforce the same business criteria.

Do not look at a single timing number and attribute the entire difference to closed vs. open.

### 12.3. Check correctness as well

An option that is faster because it omits a required property is not a valid improvement.

For the customer list feature, still verify:

- No cross-tenant data leakage.
- Correct ordering and page boundaries.
- Display labels follow the exact rules.
- Nulls and legacy data follow policy.
- Response DTO honors the contract.

Optimization must preserve all feature requirements.

## 13. Decision-making example for a customer list

Requirement: each page returns at most 50 active customers of a single tenant; the API returns `id` and a name label. The domain also has a long `biography` field.

### Option A: open projection concatenating names

The advantage is a short interface and callers get the label directly.

The open questions are what the query fetches, how the source is materialized, and whether reading the label triggers extra work. Having only two getters does not prove `biography` is excluded.

### Option B: closed projection with a default method

Input getters declare `id` and the two name components. A default method formats the label; the external DTO keeps only `id` and the label.

This is a straightforward candidate when logic depends only on three source properties. Still verify that the module's query takes advantage of this as expected.

### Option C: query explicitly selecting the fields

The query specifies `id` and the two name components; a mapper builds the DTO.

This makes the selection explicit at the cost of stronger coupling to the store's query syntax. Keep aliases, types, and filters synchronized with the mapping.

### How to choose

If a closed projection already produces an appropriate query, there is no need to add a custom query just to restate the same thing. If the generated query does not meet requirements or store-side computation is needed, an explicit query or dedicated query model may fit better.

Keep an open projection when its usability benefits and observed costs satisfy the feature. Base the decision on the specific flow, not on a blanket claim that one projection label is always good or always bad.

## 14. Self-check questions

### Question 1: Do two getters mean two columns?

An open projection has `getId()` and `getLabel()` using SpEL. Can we claim the query selects only two columns?

**Answer:** No. One getter is a computation, and what source data is fetched depends on the query and module. Getter count is not column count.

### Question 2: An expression reading only one property

Is `@Value("#{target.givenName}")` automatically optimized like a closed-projection accessor?

**Answer:** There is no such contract. It is still an expression-backed method in an open projection.

### Question 3: Do indexes stop working?

Does using an open projection mean the database cannot use indexes for tenant and status?

**Answer:** No. The limitation discussed is inferring projection input data; the database still chooses query plans based on predicates and actual schema structures.

### Question 4: Does a helper bean restore optimization?

Does moving name concatenation into a bean and calling that bean from `@Value` make the projection closed?

**Answer:** No. Where logic lives changes, but the infrastructure still cannot infer all dependencies from an arbitrary Java call.

### Question 5: What is the benefit of a default method?

What advantage does a default method combining only `getGivenName()` and `getFamilyName()` offer over SpEL?

**Answer:** It expresses the logic in Java using known accessors, keeping the closed property when source accessors are valid, so the module has a basis to optimize the input dataset.

### Question 6: Query selects too few fields

The select returns only `id`, but the expression needs first and last names. Can we expect `@Value` to expand the query automatically?

**Answer:** No. The query and projection must agree on the data required.

### Question 7: Does a small DTO fix a wide query?

The application loads a wide entity and then converts it to a two-field DTO. Can we conclude fetch cost was reduced?

**Answer:** No. The DTO conversion step does not erase query and materialization costs that already occurred earlier.

### Question 8: Is timing the repository call enough?

The repository returns quickly, but getters subsequently read associations and call helpers. Do timings around the repository call represent the whole feature?

**Answer:** Not yet. You must include projection consumption, mapping, and any subsequent queries or I/O triggered.

## Key takeaways

- Open projections limit the ability to infer the full set of properties required for a query.
- Fewer getters or fewer JSON fields do not prove less data was read.
- Losing projection optimization does not mean the database loses all optimizations.
- Default methods based on known accessors are a solid choice for simple computations.
- Explicit field-selecting queries or DTOs are options when specific inputs must be expressed cleanly.
- Associations, helper beans, and getter invocation timing can add costs outside the initial query.
- Performance conclusions must be tied to actual queries, a specific store, and identical business output.

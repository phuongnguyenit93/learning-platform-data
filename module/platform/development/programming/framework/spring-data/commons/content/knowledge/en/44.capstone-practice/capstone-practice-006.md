# Creating Closed Projections, DTOs, and Dynamic Projections

## 1. Practice Objectives

In the **Capstone Practice** chapter of **SPRING_DATA_COMMONS**, this lesson builds three ways to read partial order data:

1. Closed interface projection.
2. DTO projection.
3. Dynamic projection selected via `Class<T>`.

The goal is to clearly express the data a use case needs, preserve filters and pagination metadata, and verify how the store module executes the query and mapping.

A projection is not a new aggregate and does not replace the entity used for business operations. It is a read contract shaped to fit a specific purpose.

Examples use Java 17 and a module supporting the illustrated projection/query forms. Explicit queries use JPA for concrete illustration; do not treat JPA syntax as a universal API for all stores.

## 2. Data Model Used in This Lesson

Suppose the `PurchaseOrder` aggregate has these properties:

| Property | Type | Role |
| --- | --- | --- |
| id | UUID | Order identifier |
| customerId | UUID | Customer of the order |
| customerNameSnapshot | String | Customer name captured at order creation |
| status | OrderStatus | `DRAFT`, `CONFIRMED`, or `CANCELLED` |
| totalAmount | BigDecimal | Total amount persisted per chosen policy |
| currency | String | Currency |
| createdAt | Instant | Creation timestamp |
| internalNote | String | Note not needed for list views |
| lines | Collection<OrderLine> | Details owned by the aggregate |

This lesson assumes `totalAmount` is persisted and kept consistent with the order lines. If the system only has a Java getter computing the total from `lines`, do not assume a projection will turn that getter into a store-side aggregation.

To use an aggregated total in list views, choose either a maintained total field, an explicit query/aggregation, or an appropriate read model.

The list screen only needs:

~~~text
id, status, totalAmount, currency, createdAt.
~~~

Line details and `internalNote` do not belong to this screen's requirements.

## 3. Distinguishing the Three Projection Approaches

| Approach | Structure | Primary usage |
| --- | --- | --- |
| Closed projection | Interface with accessors for properties to read | Small read contract backed by framework-generated implementation/proxy |
| DTO | Class or record with a constructor representing output data | Concrete values, easy to pass across application layers |
| Dynamic projection | Generic method accepting `Class<T>` | Same query predicates while choosing the result shape at call time |

Dynamic projection is not a fourth data format. It is a way to select a result type—such as a supported closed interface or DTO.

Do not interpret "closed" as immutable in every sense or as an access-control mechanism. The term refers to the readable properties being statically determined by the projection, rather than arbitrary expressions accessing the target.

## 4. Creating a Closed Projection

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public interface OrderCard {

    UUID getId();

    OrderStatus getStatus();

    BigDecimal getTotalAmount();

    String getCurrency();

    Instant getCreatedAt();

    default String displayTotal() {
        return getTotalAmount().toPlainString() + " " + getCurrency();
    }
}
~~~

Accessors match properties of `PurchaseOrder`. `displayTotal` computes from the existing accessors without requiring `lines` or any out-of-contract field.

The framework can leverage the determined property set to optimize the query when supported by the module. Inspect the actual query/command to confirm which fields are fetched.

Do not assume every projection interface transfers only the exact displayed fields. Query generation, mapping, and nested relationships also affect how much data is loaded.

### Accessor Names Are Part of the Contract

`getTotalAmount` matches `totalAmount` on the domain model. Do not change it to `getTotal_amount` simply because the physical column name is `total_amount`.

Explicit query aliases, storage field names, and Java property names must be distinguished by query type.

### No Entity Annotations Needed on Projections

`OrderCard` is not an entity, has no dedicated write repository, and must not be used to bypass invariants when updating orders.

To confirm or cancel an order, the service must load the appropriate aggregate and invoke business behavior rather than editing a read projection.

## 5. Declaring Queries Returning a Closed Projection

You can declare a method whose name describes the specific query:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderReadRepository
        extends Repository<PurchaseOrder, UUID> {

    Page<OrderCard> findCardByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status,
            Pageable pageable);

    Optional<OrderCard> findCardById(UUID id);
}
~~~

`Card` is the descriptive subject part of the method name. Predicates are parsed from the portion after `By`.

Do not try to change the return type of an inherited CRUD method to a projection if that signature is incompatible or has reserved semantics. A dedicated derived query like `findCardById` clearly expresses the read intent.

### Choosing Page or Slice Based on Product Needs

`Page` fits when the client needs the total count. `Slice` fits when it only needs to know whether more items follow.

Projection and pagination are two separate decisions:

~~~text
Projection: what does each element contain?
Page/Slice: what range and metadata does a single read return?
~~~

Do not choose `Page` simply because you are using a projection. Nor should you fabricate `totalElements` in responses when the query only provides a `Slice`.

## 6. Creating a DTO with a Record

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderCardDto(
        UUID id,
        OrderStatus status,
        BigDecimal totalAmount,
        String currency,
        Instant createdAt) {
}
~~~

A `record` represents a concrete value structure. Its constructor components match the data to be read.

For derived DTO projections, the module must be able to resolve the constructor and input properties according to its supported mechanism. Records have an explicit canonical constructor, though compatible data types and module support are still required.

If using a class with multiple constructors, clarify which creator the projection/mapping infrastructure uses. Annotations or metadata supported by a module cannot automatically fix wrong argument order or mismatched types.

You can add a repository method:

~~~java
Page<OrderCardDto> findDtoByCustomerIdAndStatus(
        UUID customerId,
        OrderStatus status,
        Pageable pageable);
~~~

`Dto` in the subject does not require a `dto` property on the domain. The predicates remain `customerId` and `status`.

### DTOs Do Not Automatically Provide Nested Projection Proxies Like Interfaces

If a DTO needs additional related data, explicitly define the constructor, query, or mapping step. Do not assume nested objects are constructed by the framework using the same mechanism as interface projections.

Nor should you add persistence annotations to a DTO just to make constructor projection work. First confirm what result types your module supports.

## 7. Creating a Dynamic Projection

Add a generic method:

~~~java
<T> Page<T> findByCustomerIdAndStatus(
        UUID customerId,
        OrderStatus status,
        Pageable pageable,
        Class<T> projectionType);
~~~

Example calling the same query with two types:

~~~java
Page<OrderCard> interfacePage =
        repository.findByCustomerIdAndStatus(
                customerId,
                OrderStatus.CONFIRMED,
                request,
                OrderCard.class);

Page<OrderCardDto> dtoPage =
        repository.findByCustomerIdAndStatus(
                customerId,
                OrderStatus.CONFIRMED,
                request,
                OrderCardDto.class);
~~~

`Class<T>` tells the framework which type to materialize for `T`. It does not default to becoming a query filter criterion.

When a `Class` parameter is recognized as a projection selector, do not treat it as an ordinary query parameter in expressions or predicates. If you need a `Class` as a business parameter, design a separate signature according to what the module supports instead of conflating the two roles.

Dynamic projection does not mean every arbitrary `Class` is valid. The chosen type must have a structure that the query and module can supply.

### Keeping Type Selection in the Application Layer

A service can pick `OrderCard` for internal processing or `OrderCardDto` for a specified response.

If HTTP allows selecting a view, accept a contracted view code and map it to supported types. Never expose Java class names as a client dependency.

Do not replace a contracted response with the full entity simply because the generic method can also accept another type.

## 8. Complete Repository Contract for This Lesson

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderReadRepository
        extends Repository<PurchaseOrder, UUID> {

    Optional<OrderCard> findCardById(UUID id);

    Page<OrderCard> findCardByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status,
            Pageable pageable);

    Page<OrderCardDto> findDtoByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status,
            Pageable pageable);

    <T> Page<T> findByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status,
            Pageable pageable,
            Class<T> projectionType);
}
~~~

This repository serves read operations. It can be merged with or separated from the write repository depending on architecture, while keeping projection and aggregate roles distinct.

The fixed and dynamic methods here are for practicing all three approaches. In a production API, you do not need to keep redundant methods if only one contract is needed.

## 9. With JPA: Explicit Queries for Interfaces and DTOs

When you need explicit control over the select list, use module-specific explicit queries.

### Interface Projection with Aliases

Additional example in a JPA repository:

~~~java
@org.springframework.data.jpa.repository.Query(
        value = """
                select o.id as id,
                       o.status as status,
                       o.totalAmount as totalAmount,
                       o.currency as currency,
                       o.createdAt as createdAt
                from PurchaseOrder o
                where o.customerId = :customerId
                  and o.status = :status
                """,
        countQuery = """
                select count(o)
                from PurchaseOrder o
                where o.customerId = :customerId
                  and o.status = :status
                """)
Page<OrderCard> loadCards(
        @org.springframework.data.repository.query.Param("customerId")
        UUID customerId,
        @org.springframework.data.repository.query.Param("status")
        OrderStatus status,
        Pageable pageable);
~~~

Aliases match the accessors of `OrderCard`. The syntax uses JPA entity names and properties, not necessarily table/column names.

The count query must keep the exact same business predicates as the content query. Never omit the `status` filter in `countQuery` and return the count of a different set.

### DTO Projection with Constructor Expression

~~~java
@org.springframework.data.jpa.repository.Query(
        value = """
                select new com.example.orders.api.OrderCardDto(
                    o.id,
                    o.status,
                    o.totalAmount,
                    o.currency,
                    o.createdAt)
                from PurchaseOrder o
                where o.customerId = :customerId
                  and o.status = :status
                """,
        countQuery = """
                select count(o)
                from PurchaseOrder o
                where o.customerId = :customerId
                  and o.status = :status
                """)
Page<OrderCardDto> loadCardDtos(
        @org.springframework.data.repository.query.Param("customerId")
        UUID customerId,
        @org.springframework.data.repository.query.Param("status")
        OrderStatus status,
        Pageable pageable);
~~~

The fully qualified class name must match the DTO's actual package. Argument order and types must match the constructor.

Do not copy aliases like `as totalAmount` inside a constructor expression assuming it works like an interface select list.

Some environments support rewriting queries for DTOs in specific cases. The example here uses an explicit constructor expression so intent is clear; do not rely on every query being rewritten automatically.

### Native Queries and Other Modules

Native queries may require dedicated aliases, result types, and result mappings. Some numeric or temporal types returned by drivers do not automatically match DTO constructors.

For document or other stores, use their corresponding query/projection mechanisms. Do not turn JPQL into another module's query string merely by swapping annotation imports.

## 10. Converting a Projection to a DTO via Page.map

You may want to keep the projection as the persistence contract while the API layer owns the DTO.

~~~java
Page<OrderCard> source =
        repository.findCardByCustomerIdAndStatus(
                customerId,
                OrderStatus.CONFIRMED,
                request);

Page<OrderCardDto> result = source.map(card ->
        new OrderCardDto(
                card.getId(),
                card.getStatus(),
                card.getTotalAmount(),
                card.getCurrency(),
                card.getCreatedAt()));
~~~

`Page.map` converts elements while preserving pagination metadata per the `Page` contract.

Do not extract `content` and construct a new `PageImpl` that drops `Pageable` or `totalElements`. Doing so might return right partial items while corrupting metadata.

This mapping step does not trigger a new query on its own, though invoking getters may have behavior dependent on projection/mapping. For flat projections reading only selected fields, verify that no unexpected relationship loading is triggered.

A repository projection DTO and a paginated response DTO belong to two distinct layers:

~~~text
OrderCardDto: shape of a single element.
PageResponse<OrderCardDto>: HTTP envelope defined by the application.
~~~

Do not assume that because elements are DTOs, the serialized JSON of the outer `Page` object has a guaranteed stable schema.

## 11. Nullability and Derived Values

If a property genuinely permits missing values, a projection interface can use Spring Data-supported wrappers.

Example of another view:

~~~java
import java.util.Optional;
import java.util.UUID;

public interface OrderCustomerLabel {
    UUID getId();
    Optional<String> getCustomerNameSnapshot();
}
~~~

If the business contract requires the name snapshot, do not switch to `Optional` merely to mask bad data. Fix the data or mapping according to policy instead.

With DTOs, types like `Integer` express `null` differently from `int`. With records enforcing invariants in their canonical constructor, invalid data can still be rejected during materialization.

### Default Methods and Open Projections

A `default` method computing solely from selected accessors has clear data requirements.

If using expressions like `@Value` accessing arbitrary targets, the infrastructure may not be able to determine the exact properties needed for closed-projection optimizations. Do not assume every interface with a few getters shares identical optimization traits.

For complex derived values such as line-item totals from a collection, an aggregation query or a clearly maintained total field is usually easier to verify than expecting an expression to solve performance automatically.

## 12. Nested Projections and Relationships Must Be Measured Separately

If you add an accessor fetching `Customer` or `lines`, the query shape can change:

- Joining additional data.
- Materializing related objects more broadly than expected.
- Returning multiple rows and deduplicating/merging them.
- Or issuing additional queries when reading related data, depending on the module.

Never assume a nested projection automatically guarantees reading only one small field of a relation.

In this lesson, using `customerNameSnapshot` directly on the order avoids reading `Customer` just to display the historical name. That is a modeling decision, not merely a column-selection trick.

If a use case requires the customer's current name, declare that as a distinct requirement and design the corresponding query instead of silently altering snapshot semantics.

## 13. Fixtures with Control Data

Pick labels `O1`–`O4` and `C1`–`C2` for description, then assign concrete UUIDs during implementation.

| Order | Customer | Status | Total | Timestamp |
| --- | --- | --- | --- | --- |
| O1 | C1 | CONFIRMED | 100.00 USD | T0 |
| O2 | C1 | CONFIRMED | 200.00 USD | T0 |
| O3 | C1 | DRAFT | 300.00 USD | T1 |
| O4 | C2 | CONFIRMED | 400.00 USD | T0 |

`T1` is after `T0`. Each order also includes `internalNote` and some `lines` to confirm they are not part of card requirements.

Querying `C1, CONFIRMED` must return only `O1` and `O2`.

Two orders sharing `T0` verify tie-broken sorting. For example:

~~~java
PageRequest request = PageRequest.of(
        0,
        1,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id")));
~~~

Choose `O1`'s UUID so it sorts before `O2` under the comparison used by your mapping/store and confirm that in the fixture. Do not assume the label `O1` automatically imposes UUID ordering.

You may use a different ID strategy if the store lacks UUID ordering matching the exercise requirements, provided types and ordering remain consistent in the contract.

## 14. Testing All Three Read Approaches Against a Real Repository

The example test assumes fixtures and UUIDs `C1`, `O1`, `O2` are seeded in a test database. The repository is a real module bean.

~~~java
@Test
void readsTheSameCardThroughFixedAndDynamicProjections() {
    PageRequest request = PageRequest.of(
            0, 1,
            Sort.by(
                    Sort.Order.desc("createdAt"),
                    Sort.Order.asc("id")));

    Page<OrderCard> closed =
            repository.findCardByCustomerIdAndStatus(
                    C1, OrderStatus.CONFIRMED, request);

    Page<OrderCardDto> dto =
            repository.findDtoByCustomerIdAndStatus(
                    C1, OrderStatus.CONFIRMED, request);

    Page<OrderCard> dynamicClosed =
            repository.findByCustomerIdAndStatus(
                    C1, OrderStatus.CONFIRMED, request, OrderCard.class);

    Page<OrderCardDto> dynamicDto =
            repository.findByCustomerIdAndStatus(
                    C1, OrderStatus.CONFIRMED, request, OrderCardDto.class);

    assertThat(closed.getContent()).hasSize(1);
    assertThat(closed.getContent().get(0).getId()).isEqualTo(O1);
    assertThat(closed.getContent().get(0).getTotalAmount())
            .isEqualByComparingTo("100.00");

    assertThat(dto.getContent()).containsExactly(
            new OrderCardDto(
                    O1,
                    OrderStatus.CONFIRMED,
                    new BigDecimal("100.00"),
                    "USD",
                    T0));

    assertThat(dynamicClosed.getContent().get(0).getId())
            .isEqualTo(O1);

    assertThat(dynamicDto.getContent()).isEqualTo(dto.getContent());

    assertThat(closed.getTotalElements()).isEqualTo(2);
    assertThat(closed.getTotalPages()).isEqualTo(2);
    assertThat(dto.getTotalElements()).isEqualTo(2);
    assertThat(dynamicDto.getTotalElements()).isEqualTo(2);

    Page<OrderCardDto> next = repository.findByCustomerIdAndStatus(
            C1,
            OrderStatus.CONFIRMED,
            request.next(),
            OrderCardDto.class);

    assertThat(next.getContent())
            .extracting(OrderCardDto::id)
            .containsExactly(O2);
}
~~~

This test uses JUnit Jupiter and AssertJ. Comparing records with `equals` assumes scale and data representation in the fixture are controlled; when comparing only numeric value, use appropriate `BigDecimal` assertions.

Add cases for:

- No matches.
- Data belonging only to another customer.
- Different statuses for the same customer.
- Partially filled final page.
- `null` in an allowed nullable field.
- Projection with missing or misspelled property name.
- DTO constructor with mismatched types in a dedicated negative test.
- Dynamic type outside the application's supported set.

Do not tie assertions to framework-generated proxy class names. Verify accessor contracts and data instead.

## 15. Verifying Actual Queries and Cost

Tests passing on results do not prove projections reduced transferred data.

Observe:

| Measurement point | What to confirm |
| --- | --- |
| Query/command | Does it select only needed fields per module capabilities? |
| Query count | Are extra count queries or relationship loads triggered? |
| Row/document count | Do joins multiply result rows? |
| Payload size | Are `internalNote` or `lines` payloads loaded unnecessarily? |
| Mapping | Does it materialize the full entity before converting to a view? |
| DTO mapping | Are there unexpected expensive conversions or constructors? |

`Page` may need a count query, though do not assume every call always runs a fixed number of queries. Comparisons must use the same metadata contract.

Run with wide enough data and sufficient records so differences are observable. Measure under identical cache, sort, page size, and workload conditions.

A mock repository returning a pre-built `OrderCardDto` does not verify aliases, constructor projections, or real query select lists.

## 16. Common Practice Errors

| Error | Cause to check | Fix |
| --- | --- | --- |
| Accessor unexpectedly returns `null` | Wrong property/alias or field is actually `null` | Cross-check domain, query, and raw data |
| DTO cannot be constructed | Constructor, argument types, or module support | Fix DTO/query contract |
| `PropertyReferenceException` | Method name or property mismatch | Check predicate and root domain model |
| Dynamic projection picks wrong type | Caller passed inappropriate `Class` | Select type in service per contract |
| Cannot use `Class` in query as expected | It was consumed as the projection selector | Separate parameter roles |
| Wrong `Page` metadata | Manual mapping dropped `Pageable`/total | Use `Page.map` or preserve full metadata |
| Exceptions gone but wrong results | Fixture does not differentiate filter/properties | Add control data |
| Projection does not reduce payload | Query or nested mapping loads broadly | Inspect actual query and adjust |
| List is slow due to total calculation | Expensive count query or aggregation | Re-evaluate actual metadata need |
| Read DTO used for writes | Confusing a view with an aggregate | Separate read contracts from business behavior |

If a query is valid yet the DTO lacks a field needed by the client, that is a read-contract design issue. Do not blindly copy every entity field into the DTO until they become identical.

## 17. Completion Criteria and Deliverables

The learner should present:

1. A closed `OrderCard` with accessors matching domain properties.
2. An `OrderCardDto` with a clear constructor and suitable data types.
3. Fixed methods and a dynamic method using `Class<T>`.
4. Type-safe calls for both the interface and the DTO.
5. Fixtures verifying customer, status, sorting, and pagination accurately.
6. Evidence of mapping/query working on the chosen store module.
7. Converting elements to DTOs while preserving metadata.
8. Limitations of nested projections, nullability, and custom queries.

Deliverables include projection code, repository contracts, mapping/query choices, and corresponding verification results. You do not need to build out an entire sales API to fulfill this objective.

Effective projections start from what the use case truly needs. Closed interfaces, DTOs, and dynamic selection are three ways to organize read contracts; correctness and practical benefits must still be confirmed against actual queries and the specific store.

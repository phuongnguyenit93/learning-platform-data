# Learning Roadmap and End-to-End Customer–Product–Order Example

## 1. Learning Commons through an end-to-end problem

The **SPRING_DATA_COMMONS** module focuses on Spring Data's shared abstractions: repositories, CRUD, derived queries, pagination, sorting, projections, Query by Example, repository extensions, metadata, and auditing. The goal is to understand the shared contracts and then apply them properly within the capabilities of the store module you are using.

The running problem is a small sales system:

- Managing customers and their active status.
- Looking up products by category, price, and commercial status.
- Tracking orders for each customer.
- Displaying paginated lists with trimmed-down data.
- Recording timestamps, creators, and modifiers of data.

The problem is small enough to verify results by inspection, yet includes scenarios that distinguish repository contracts from business rules and data-store capabilities.

The roadmap below orders topics by knowledge dependencies. Each stage reuses the same domain concepts and adds one data-access capability.

## 2. Prerequisites before starting

You should be comfortable with:

- Classes, interfaces, generics, enums, and identifier types in Java.
- Reading `Optional<T>`, collections, and method signatures.
- Constructor injection and the role of the Spring application context.
- Differences between Java objects and persisted data.
- Basic concepts of transactions and data consistency.

For practice, pick **one store module** as your primary environment, such as Spring Data JPA or Spring Data MongoDB. Prepare domain mappings, connections, and repository configuration for that module. You do not need to configure multiple stores simultaneously to learn the shared contracts.

Code snippets in this lesson are pieces meant to fit into an already configured practice environment. Domain classes need constructors and accessors suited to the store's mapping; examples do not establish database connections merely by declaring repository interfaces.

Keep two questions beside every example:

1. Which type is Commons using to describe the request or result?
2. What does the chosen store module support to execute that request?

## 3. Roadmap and outcomes per stage

| Stage | Core Focus | Task on the sales problem | Sign of mastery |
| --- | --- | --- | --- |
| 1 | Domain, aggregates, and identity | Identify customer, product, order, and order line | Explain which data is a reference and which is a snapshot |
| 2 | Repository and CRUD | Save, read by ID, check existence, and delete test data | Distinguish domain type, ID type, and return-value meaning |
| 3 | Derived queries | Find customers by email, filter products, find orders by customer | Read method names as conditions on Java properties |
| 4 | Pagination and sorting | View newest orders, browse lists slice by slice | Choose `Page` or `Slice`, with deterministic ordering |
| 5 | Projections | Return only display columns for the product list | Distinguish result shape from query optimization guarantees |
| 6 | Query by Example | Build a product filter from optional fields | Understand probe, matcher roles, and sample-based limits |
| 7 | Repository extensions and metadata | Add a reporting query unsuitable for a method name | Place contracts, implementations, and mapping metadata properly |
| 8 | Auditing and per-store boundaries | Track who created, who modified, and when changes occurred | Distinguish annotations, enablement config, and actual guarantees |

You do not need to finish every stage before reading data. Already in the CRUD stage you can operate on the small domain. Later stages clarify how to express, structure, and control the behavior of those operations.

## 4. Finalize the domain model before writing repositories

### 4.1. Three main aggregates and one value embedded in orders

```text
Customer
  id
  email
  fullName
  active

Product
  id
  sku
  name
  category
  price
  stock
  active

PurchaseOrder
  id
  customerId
  status
  items: List<OrderLine>
  totalAmount
  createdAt
  lastModifiedAt
  createdBy
  lastModifiedBy

OrderLine
  productId
  productName
  unitPrice
  quantity
```

In this practice model:

- `Customer`, `Product`, and `PurchaseOrder` are aggregate roots accessed through their own repositories.
- `OrderLine` belongs to the contents of an order and has no independent repository.
- `PurchaseOrder.customerId` references the customer.
- `OrderLine.productId` references the product.
- `productName` and `unitPrice` on an order line are snapshots captured when the order is placed.

This is a design choice for the example. A production system may model things differently, yet aggregate boundaries must be defined clearly before reasoning about how to save and update data.

ID references represent business relationships. Commons does not automatically turn them into joins, cascades, foreign keys, or related-object fetches. Mapping and relationship support are determined by the store module and application design.

The Java class name `PurchaseOrder` is used to distinguish the order object from ordering/sorting concepts in APIs. Table or collection names are configured per store.

### 4.2. Consistent data types

| Property | Java Type in Example | Convention |
| --- | --- | --- |
| Aggregate ID | `UUID` | Corresponding repository ID type is also `UUID` |
| `price`, `unitPrice`, `totalAmount` | `BigDecimal` | All monetary values in the example are in VND |
| `quantity` | `int` | Greater than 0 |
| `stock` | `Integer` | Non-negative; can be null on a probe object |
| `active` | `Boolean` | Persisted data has a value; probe can leave it null |
| Timestamps | `Instant` | Exchanged and compared in UTC |
| Order status | `OrderStatus` | Business enum |
| Creator, modifier | `String` | User ID or system actor identifier |

```java
public enum OrderStatus {
    DRAFT,
    PAID,
    CANCELLED
}
```

Constructing `BigDecimal` from strings, such as `new BigDecimal("1200000")`, avoids introducing binary floating-point rounding errors into monetary values. When comparing numeric values, note that `BigDecimal.equals` also checks scale; `compareTo` is suitable when you only need to compare monetary amounts under your chosen convention.

UUIDs must also be supported by the store or converted via appropriate configuration. Assigning UUIDs manually to new objects can affect new-entity detection; inspect the module's state-detection strategy rather than assuming a non-null ID means the record already exists.

### 4.3. Invariants repositories do not enforce on their own

Business conventions of the example:

- Customer email and product SKU must be unique under the chosen normalization rules.
- Prices are non-negative; order quantities are positive.
- Order total equals the sum of `unitPrice × quantity` across its lines.
- Only `DRAFT` orders may transition to `PAID` or `CANCELLED`.
- Discontinued products may still appear in historical orders.
- Returns or refunds for paid orders are outside the scope of this model.

A `findByEmail` method does not create a uniqueness constraint. A `save` call does not automatically verify stock, recompute order totals, or block illegal state transitions.

These requirements must live in domain/service code and be reinforced with appropriate store constraints, transactions, or concurrency controls. In particular, a "read stock then write new value" sequence can fail under concurrent requests without proper control.

## 5. Reference dataset

Codes `C-001`, `P-001`, `O-001` in the tables are human-readable labels. In code, use actual UUIDs and keep a fixed mapping for each label.

Example UUID corresponding to `C-001`:

```java
import java.util.UUID;

UUID customerMaiId =
        UUID.fromString("00000000-0000-0000-0000-000000000101");
```

You can reserve suffixes `101–103` for customers, `201–203` for products, and `301–304` for orders. Short labels in tables do not change the repository's ID type to `String`.

### 5.1. Customers

| Label | Full Name | Email | Active |
| --- | --- | --- | --- |
| C-001 | Nguyễn Mai | mai@example.com | true |
| C-002 | Trần An | an@example.com | true |
| C-003 | Lê Linh | linh@example.com | false |

### 5.2. Products at the current observation point

| Label | SKU | Name | Category | Price VND | Stock | Active |
| --- | --- | --- | --- | ---: | ---: | --- |
| P-001 | KEY-001 | Mechanical Keyboard | PHU_KIEN | 1,200,000 | 12 | true |
| P-002 | MOU-001 | Wireless Mouse | PHU_KIEN | 450,000 | 30 | true |
| P-003 | MON-001 | 24-inch Monitor | MAN_HINH | 3,500,000 | 0 | false |

### 5.3. Orders

| Label | Customer | Status | Lines at placement prices | Total VND | `createdAt` |
| --- | --- | --- | --- | ---: | --- |
| O-001 | C-001 | PAID | P-001 × 1; P-002 × 2 | 2,100,000 | 2026-01-10T08:00:00Z |
| O-002 | C-001 | DRAFT | P-002 × 1 | 450,000 | 2026-01-11T08:00:00Z |
| O-003 | C-002 | PAID | P-003 × 1 | 3,500,000 | 2026-01-12T08:00:00Z |
| O-004 | C-002 | CANCELLED | P-001 × 2 | 2,400,000 | 2026-01-12T08:00:00Z |

P-003 was sold before being discontinued. Therefore O-003 remains valid even though the product's current state is `active = false`.

Cancelled orders retain their total amount and lines for historical tracking. When calculating revenue in this lesson, include only `PAID` orders; do not sum every order with a non-zero `totalAmount`.

Stock figures in the table are a current snapshot, not the initial inventory before all orders. Do not use this table to reverse-engineer an undefined stock-deduction workflow.

### 5.4. Keeping practice data consistent

Load the dataset in a dedicated test environment and reset to the initial state before testing any stage that mutates data. Do not wipe an entire repository on a shared environment for convenience.

For the auditing stage, you can let the auditing mechanism populate timestamps on save instead of fixing the timestamps above. In that case, time-dependent assertions must use timestamps generated during that run. Do not simultaneously expect auto-populated "current" timestamps and expect them to match historical fixture timestamps.

## 6. Stages 1–2: reading the domain and mastering CRUD

### 6.1. Starting from a small contract

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {

    Optional<Customer> findByEmail(String email);
}
```

In `CrudRepository<Customer, UUID>`:

- `Customer` is the aggregate type managed by the repository.
- `UUID` is the identifier type.
- `save`, `findById`, `existsById`, `findAll`, and delete operations belong to the CRUD contract.
- `findByEmail` is an added query method, explored further in the next stage.

`CrudRepository.findAll()` returns `Iterable<Customer>`. Do not cast the result to `List<Customer>` just because the sample dataset is small. If you need a contract returning a list, choose a list-supporting interface or convert explicitly according to the API in use.

```java
Optional<Customer> result = customers.findById(customerMaiId);

Customer customer = result.orElseThrow(
        () -> new IllegalArgumentException("Customer not found")
);
```

This example assumes `customers` is an injected repository bean. Do not call `get()` on `Optional` without handling the empty case.

### 6.2. Write operations and return values

When creating or updating a customer, use the object returned by `save`:

```java
Customer saved = customers.save(customer);
```

Do not assume every store always returns the exact input instance or writes to the data store at the exact same moment. New-object detection, data conversion, and state tracking belong to the store module's integration.

Do not substitute an arbitrary unused UUID for a non-existent ID and infer that `save` is guaranteed to run an insert statement. Explicitly choose and configure the ID and new-entity detection strategy for your practice environment.

### 6.3. Practice tasks and expected results

1. Read C-001 by its corresponding UUID: receive customer Nguyễn Mai.
2. Read a UUID not present in the fixture: receive `Optional.empty()`.
3. Change C-001's display name, save, and read back: verify the new name.
4. Create a test customer with a unique email, take the ID from the saved result, delete it, and read again: no result remains.
5. Restore the fixture before the next stage.

Use a test record not referenced by any order for the delete exercise. Whether a customer with existing orders may be deleted is a separate business decision and storage constraint.

You pass this stage when you can explain both found and not-found cases, and avoid attaching business meaning such as "active customer" to an `existsById` check.

## 7. Stage 3: turning questions into derived queries

### 7.1. Querying by Java properties

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, UUID> {

    List<Product> findByActiveTrueAndCategoryOrderByPriceAsc(
            String category
    );
}
```

Read the method name piece by piece:

| Segment | Meaning |
| --- | --- |
| `findBy` | Begins expressing query conditions |
| `ActiveTrue` | Property `active` equals true |
| `AndCategory` | Combines with equality condition on `category` |
| `OrderByPriceAsc` | Sorts by `price` ascending |

With argument `"PHU_KIEN"`, the sample dataset yields P-002 then P-001.

Method names reference domain properties such as `category` and `price`, not post-mapping storage column or field names. If Java has a `unitPrice` property stored as `unit_price`, derived queries are still declared using the Java property.

Keyword support and matching behavior must be verified per store module. Do not assume all string operations, nested relationships, or expressions are supported identically.

### 7.2. Finding orders by customer and status

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, UUID> {

    List<PurchaseOrder> findByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status
    );
}
```

Expected results:

| Request | Result |
| --- | --- |
| Customer C-001, status PAID | O-001 |
| Customer C-001, status DRAFT | O-002 |
| Customer C-003, status PAID | Empty list |

Here `customerId` is a direct property of `PurchaseOrder`. Do not assume the method joins to `Customer` to filter by email.

The `List` examples suit small fixtures. For collections that can grow large, add limits or pagination instead of loading all records into memory.

### 7.3. Checkpoint

You should be able to answer: "Why is `findByEmail` returning `Optional<Customer>` insufficient to guarantee unique emails?"

The return type expresses an expectation of at most one result. Uniqueness constraints must be designed and enforced at the appropriate layer; multiple actual matches can cause a single-result query to fail.

## 8. Stage 4: verifiable pagination and sorting

### 8.1. Adding pagination requests to queries

Extend `PurchaseOrderRepository` with these methods:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Page<PurchaseOrder> findByCustomerId(
        UUID customerId,
        Pageable pageable
);

Slice<PurchaseOrder> findByStatus(
        OrderStatus status,
        Pageable pageable
);
```

These signatures belong inside the repository interface, not as standalone top-level methods in a Java file.

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable firstPage = PageRequest.of(
        0,
        1,
        Sort.by("createdAt").descending()
            .and(Sort.by("id").descending())
);
```

Page indices start at 0. With size 1, `findByCustomerId(customerMaiId, firstPage)` returns O-002 on the first page and reports 2 total orders for C-001. The next page returns O-001.

The example assumes this paginated query is supported by the store module.

### 8.2. Why include ID in the sort order?

O-003 and O-004 share the same `createdAt`. Sorting only by timestamp does not determine the relative order between them. Adding `id` as a tie-breaker establishes a total order over an unchanging dataset.

Exact UUID comparison ordering depends on representation and data store. What matters is that the store executes the chosen tie-breaker criterion and the application uses that ordering consistently.

A total order still does not create a consistent snapshot across multiple HTTP requests. If a new order is inserted while a user navigates pages, offset-based pagination can still shift. That scenario requires dedicated access strategies and consistency guarantees.

### 8.3. Choosing Page vs. Slice by requirement

| UI Requirement | Suitable contract to consider | What to understand |
| --- | --- | --- |
| Display total order count and total pages | `Page<T>` | May require an additional count operation |
| Only need to know whether more data follows | `Slice<T>` | Provides no total element count contract |
| Small explicitly bounded list | `List<T>` | Carries no pagination metadata |

Do not claim every `Page` return always triggers exactly two queries. Infrastructure may optimize or infer certain details depending on the case; what you must evaluate is the total cost of the actual query.

Commons provides the pagination and sorting types. The store module decides how to translate those requests into data-store operations.

## 9. Stage 5: using projections for the product list

The list screen only needs ID, name, and price. You can express that shape with an interface:

```java
import java.math.BigDecimal;
import java.util.UUID;

public interface ProductSummary {

    UUID getId();

    String getName();

    BigDecimal getPrice();
}
```

Add to `ProductRepository`:

```java
List<ProductSummary> findByActiveTrueOrderByPriceAsc();
```

Against the fixture, the results are:

| Order | Product | Price VND |
| --- | --- | ---: |
| 1 | P-002 — Wireless Mouse | 450,000 |
| 2 | P-001 — Mechanical Keyboard | 1,200,000 |

Getters match domain property names. A projection describes the data the caller wants to receive; it does not create a new aggregate to save through a separate repository.

Points to verify during practice:

- Whether the results contain the exact expected values.
- How the store supports the projection type in use.
- Whether the query actually reduces data read from the store or only reshapes results on the Java side.

Do not conclude from an interface having three getters that every store is guaranteed to read only three fields. Optimizations involving projections, nested properties, or expressions depend on the specific implementation.

## 10. Stage 6: optional filtering with Query by Example

### 10.1. Composing the supporting contract

In this stage, extend the existing `ProductRepository` declaration:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface ProductRepository
        extends CrudRepository<Product, UUID>,
                QueryByExampleExecutor<Product> {

    // Keep the query methods added in the previous stage.
}
```

Adding `QueryByExampleExecutor` is meaningful only when the practice store module supports this mechanism.

### 10.2. Creating the probe and matcher

Assuming `Product` has a no-arg constructor and getters/setters for properties:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Product probe = new Product();
probe.setCategory("PHU_KIEN");
probe.setActive(Boolean.TRUE);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id");

Example<Product> example = Example.of(probe, matcher);

Iterable<Product> matches = products.findAll(example);
```

In this example, unset properties on the probe such as `name`, `sku`, `price`, and `stock` must stay null. Do not initialize defaults like `stock = 0` or `price = BigDecimal.ZERO` in the probe and expect the matcher to treat them as "unfiltered."

If you use primitive `boolean`, its default `false` cannot represent "no filter selected." Using `Boolean` distinguishes null, true, and false on the probe. Primitives can still be used with explicit path-ignore configuration, provided you control which conditions enter the query.

The expected result is the **set** P-001 and P-002. Because the example requests no sorting, do not assert a fixed order between the two products. If ordering is needed, pass a sort request via a supported API.

### 10.3. Knowing where Query by Example stops

A probe with price `500000` does not mean "price greater than 500000." Query by Example fits matching conditions supported by the matcher and store; it does not replace all query expression forms.

If a filter needs price ranges, complex condition groups, or aggregate reports, choose an appropriate derived query, a store-specific query mechanism, or a repository fragment.

You pass this stage when you can pinpoint exactly which properties participate in the condition, rather than treating the probe as a free-form object.

## 11. Stage 7: extending repositories and reading metadata purposefully

### 11.1. A reporting requirement with an explicit contract

New requirement: compute the total value of orders currently in `PAID` status whose `createdAt` falls from `fromInclusive` up to before `toExclusive`.

```java
import java.math.BigDecimal;
import java.time.Instant;

public interface PaidOrderReport {

    BigDecimal sumPaidTotal(
            Instant fromInclusive,
            Instant toExclusive
    );
}
```

Method conventions:

- Time interval is `[fromInclusive, toExclusive)`.
- Sum only `PAID` orders.
- Return `BigDecimal.ZERO` when no matching orders exist.
- Both bounds are non-null and start is earlier than end.
- Result uses the same VND currency unit as the domain.

Make `PurchaseOrderRepository` extend `PaidOrderReport` as well, then provide a fragment implementation suited to the store. Under the fragment infrastructure's default naming convention, the implementation can be named `PaidOrderReportImpl` within the discoverable package scope.

A JPA implementation can use `EntityManager`; a MongoDB implementation can use aggregation via MongoDB infrastructure. There is no single generic aggregation snippet that Commons automatically translates into every query language.

For the interval:

```text
fromInclusive = 2026-01-10T00:00:00Z
toExclusive   = 2026-01-13T00:00:00Z
```

The expected result is:

```text
O-001 + O-003
= 2,100,000 + 3,500,000
= 5,600,000 VND
```

O-002 and O-004 are excluded because they are not in `PAID` status.

This report is based on **order creation time**, not payment time. If the business wants revenue by payment date, the domain needs fields such as `paidAt` and possibly a dedicated payment transaction model.

Writing the contract first surfaces domain gaps earlier than trying to stretch a derived query method name.

### 11.2. Distinguishing three kinds of metadata

| Metadata Type | Example in This Lesson | Purpose |
| --- | --- | --- |
| Repository metadata | Domain type is `PurchaseOrder`, ID type is `UUID` | Infrastructure understands the repository contract structure |
| Mapping metadata | Identifier, table/collection name, UUID or enum conversion | Store maps objects to persisted data |
| Auditing metadata | `createdAt`, `createdBy`, `lastModifiedAt` | Application tracks creation and modification trails |

Commons provides abstractions such as `RepositoryMetadata` and shared mapping infrastructure. Store modules add specific semantics and handling. These components serve different purposes from auditing fields inside business records.

When implementing the extension, pinpoint which metadata the implementation genuinely needs. For instance, summing order values may need the mapping of `totalAmount` and `status`; there is no default reason to write a custom framework inspecting all repository metadata.

### 11.3. Stage completion criteria

You should be able to:

1. Write the reporting contract, including empty-data and time-boundary rules.
2. Compose the fragment into the concrete repository.
3. Choose an implementation tailored to the store.
4. Verify the 5,600,000 VND result against the fixture.
5. Explain why declaring a custom method alone does not produce an implementation.

## 12. Stage 8: auditing and guarantees to verify

### 12.1. Marking tracked fields

Inside `PurchaseOrder`, you can declare:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;

@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant lastModifiedAt;

@CreatedBy
private String createdBy;

@LastModifiedBy
private String lastModifiedBy;
```

These are field declarations inside the domain class, not a standalone Java file.

The annotations express field roles. For the fields to be populated, auditing must be enabled and integrated per store. For instance, JPA needs auditing configuration and appropriate entity listeners; MongoDB has its own auditing integration mechanism.

### 12.2. Providing the actor for the practice environment

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;

@Configuration
public class PracticeAuditorConfiguration {

    @Bean
    public AuditorAware<String> auditorAware() {
        return () -> Optional.of("learner");
    }
}
```

The fixed value `"learner"` lets you observe the mechanism in a practice environment. Production applications must derive identity from an authentication context or appropriate system actor. This bean still needs to be picked up by the store's auditing configuration.

The `AuditorAware<String>` type matches the `String` type of `createdBy` and `lastModifiedBy` in the model.

### 12.3. Verification scenario

1. Create a test order in `DRAFT` status, save via repository, and read it back.
2. Observe `createdAt` and `createdBy`.
3. Modify the order through an update path that supports auditing.
4. Save and read back; inspect `lastModifiedAt` and `lastModifiedBy`.
5. Confirm initial creation fields are preserved according to the configured mechanism.

Whether modification fields are also populated upon initial creation depends on auditing configuration. Do not write assertions based on unverified assumptions.

Auditing is also not a full history of all data versions. It does not automatically record complete before-and-after snapshots. Bulk operations, native statements, or updates bypassing callbacks/listeners may not trigger auditing in the same way.

If two saves occur within the same clock resolution, timestamps can be equal. Do not rely on "later timestamp strictly greater than earlier timestamp" as the sole proof that auditing ran.

### 12.4. Checking store limits

Before taking the problem into a multi-user scenario, clarify:

| Question | Why it matters |
| --- | --- |
| Do order and stock updates share the same atomicity guarantee? | Saving an order does not automatically cover product updates |
| Does the store support optimistic locking as used? | Prevents lost updates under concurrent modifications |
| How far are pagination, QBE, and projections supported? | A shared API does not mean every combination executes identically |
| How are indexes and unique constraints created? | Repository code alone does not prove uniqueness or performance |
| Which update paths trigger auditing? | Updates via other APIs may bypass tracking mechanisms |
| How are ID, money, and timestamp types converted? | Mapping affects actual stored data and comparisons |

These questions tie Commons knowledge to a specific store without conflating shared contracts and storage-system guarantees.

## 13. Organizing practice sessions

You can divide practice into five sessions, adjusting pacing to your current background:

| Session | Focus | Output Artifact |
| --- | --- | --- |
| 1 | Domain, mapping, and CRUD | Three aggregates, fixed fixture, customer read/write |
| 2 | Derived queries | Methods finding customers, products, and orders with verified results |
| 3 | Pagination, sorting, projections | Compact product list and paged order list |
| 4 | Query by Example, fragments, and metadata | Optional product filter, PAID order total report |
| 5 | Auditing and store capabilities | Create/update trail scenario and documented observed limits |

Each session ends with an operation that has clear inputs, outputs, and explanation. When switching stores for further learning, reuse the business requirements and logical fixture, then re-verify mapping, queries, transactions, and auditing in the new environment.

You do not need to rewrite the domain for every feature of a store upfront. Expand the model only when a concrete requirement—such as payment timestamp or concurrency control—genuinely requires additional fields.

## 14. End-of-roadmap synthesis exercise

After restoring the fixture accurately, execute in sequence:

| Request | Expected Reference Result |
| --- | --- |
| Find customer by `mai@example.com` | C-001 |
| Filter active products in PHU_KIEN, price ascending | P-002, P-001 |
| Fetch C-001's orders by creation time descending, page 0, size 1 | O-002; total count is 2 when using `Page` |
| Fetch summary list of active products | P-002 and P-001 with ID, name, price |
| QBE with `category = PHU_KIEN`, `active = true` | Set P-001, P-002 |
| Total value of PAID orders created from Jan 10 up to before Jan 13, 2026 UTC | 5,600,000 VND |
| Create then update a test order with auditing | Read back metadata per auditing configuration |

If a result differs from the table, first check fixture state, filter conditions, data types, and sort order. Then inspect the store's actual mapping and queries. Avoid changing multiple variables at once, as that makes isolating the cause harder.

Explain five more scenarios in your own words:

1. Why can C-003 exist yet have no orders?
2. Why does order O-003 still retain P-003 even though the product is discontinued?
3. Why can returning `Page` cost more than returning `Slice`?
4. Why can `stock = 0` on a probe cause a filter to return unexpected results?
5. Why is having `@CreatedDate` not enough to conclude every write path populates the timestamp?

Answer using API contracts, sample data, and the behavior of the store in use. That tests deeper understanding than memorizing annotation names.

## 15. What to carry forward into later chapters

By the end of the roadmap, you have a consistent customer–product–order model, a verifiable reference dataset, and a progression of hands-on scenarios.

From that foundation, repositories express aggregate access; CRUD handles basic operations; derived queries, pagination, projections, and Query by Example express read needs; fragments add custom query behaviors; and metadata and auditing illuminate infrastructure and change trails.

Each capability belongs within the right store module and business boundary. Maintaining that distinction lets you reuse Commons knowledge while accurately evaluating mapping, performance, consistency, and limits of your chosen data store.

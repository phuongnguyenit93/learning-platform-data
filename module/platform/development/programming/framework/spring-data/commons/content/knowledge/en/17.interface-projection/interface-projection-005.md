# Nested projections and related data scope

In the **Projection interface** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), a projection can return another projection to describe the subset of data to read from a related object. For example, an order screen needs the order number, customer name, and city, without needing the customer's full information.

What must be distinguished is **the data structure the caller sees** versus **the data scope the store actually queries, loads, and retains**. A small interface tree does not by itself guarantee a small query, a single store round trip, or a historical snapshot of the data.

This lesson progresses from Commons' shared proxy contract to repository examples. Join and transaction details are illustrated with Spring Data JPA; the document-store comparison does not assume every module shares the same data-loading mechanism.

## 1. Nested projections represent a path through properties

Suppose the domain model has the following properties:

| Type | Related properties |
| --- | --- |
| `PurchaseOrder` | `id`, `tenantId`, `orderNumber`, `customer`, `lines`. |
| `Customer` | `id`, `tenantId`, `name`, `email`, `address`. |
| `Address` | `city`, `street`, `postalCode`. |
| `OrderLine` | `id`, `productName`, `quantity`, `unitPrice`. |

In the JPA example, `customer` is a single-customer association on the order, `address` is a value embedded in the customer, and `lines` is a collection of order lines. Application mapping and repository configuration are assumed to be in place.

A projection reading only what is needed for an order list:

```java
public interface OrderSummaryView {

    Long getId();

    String getOrderNumber();

    CustomerBrief getCustomer();

    interface CustomerBrief {

        String getName();

        AddressBrief getAddress();
    }

    interface AddressBrief {

        String getCity();
    }
}
```

The caller's access path is:

```text
OrderSummaryView
  ├─ id
  ├─ orderNumber
  └─ customer -> CustomerBrief
       ├─ name
       └─ address -> AddressBrief
            └─ city
```

The names `customer`, `address`, and `city` must match the properties at the right level of the source. Nesting `CustomerBrief` and `AddressBrief` inside the interface is just a way to organize Java types; top-level interfaces in separate files can express the exact same contract.

## 2. Nested proxies are created on property values

With interface projections, Spring generates proxy objects implementing the read interfaces. When an associated getter returns a value requiring projection, that value can in turn be wrapped in a proxy of the child interface.

Conceptually:

```text
orderView.getCustomer()
  -> reads the customer property of the backing source
  -> receives the customer value
  -> represents that value as CustomerBrief

customerView.getAddress()
  -> reads the address property of the backing source
  -> represents it as AddressBrief
```

This is the recursive projection mechanism described in [Spring Data Commons: Interface-based Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

Callers do not need to write a `CustomerBrief` implementation class. However, the proxy does not fabricate missing associations in the source data and does not automatically issue a separate query for each child interface.

In the example, the getters correspond to domain properties, matching a closed-projection declaration. The ability to optimize field selection still belongs to the module executing the query.

Separate the points in time:

- A proxy may be created when a getter is invoked.
- The backing data may have been loaded earlier.
- If the backing source contains an uninitialized association, accessing it may require fetching more data via the store's mechanism.

Do not infer when queries execute solely from when child proxies are observed.

## 3. Repository declaration does not mean only the tree's columns were selected

With a module that supports the corresponding projection, a derived query can declare:

```java
import java.util.List;

import org.springframework.data.repository.Repository;

public interface OrderReadRepository
        extends Repository<PurchaseOrder, Long> {

    List<OrderSummaryView> findByTenantIdOrderByIdAsc(
        String tenantId
    );
}
```

In the JPA example, `PurchaseOrder` is a mapped entity, `Long` is the ID type, and ordering by ID gives results a deterministic order. This is a dedicated query method; do not change the return type of a base CRUD method assuming it will automatically turn into a projection query.

Callers can read:

```java
List<OrderSummaryView> orders =
    repository.findByTenantIdOrderByIdAsc("ACME");

for (OrderSummaryView order : orders) {
    System.out.println(order.getOrderNumber());

    OrderSummaryView.CustomerBrief customer =
        order.getCustomer();

    if (customer != null) {
        System.out.println(customer.getName());
    }
}
```

The snippet demonstrates the type contract at the Java layer. It does not prove that the SQL selects only `id`, `orderNumber`, `name`, and `city`.

According to the derived queries section of [Spring Data JPA: Using Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa), limiting selection applies to top-level properties of the target entity; nested properties requiring joins can cause the entire joined property to be selected and materialized.

Therefore, do not write performance guarantees simply by counting getters in the interface.

## 4. Example with a `Map` to clearly see the proxy structure

You can demonstrate the projection mechanism using a `Map` source, without a repository or database:

```java
import java.util.Map;

import org.springframework.data.projection.ProjectionFactory;
import org.springframework.data.projection.SpelAwareProxyProjectionFactory;

public class NestedProjectionDemo {

    public static void main(String[] args) {
        Map<String, Object> source = Map.of(
            "id", 31L,
            "orderNumber", "PO-0031",
            "customer", Map.of(
                "name", "Lan",
                "email", "lan@example.test",
                "address", Map.of(
                    "city", "Da Nang",
                    "street", "Example Street"
                )
            )
        );

        ProjectionFactory factory =
            new SpelAwareProxyProjectionFactory();

        OrderSummaryView view = factory.createProjection(
            OrderSummaryView.class,
            source
        );

        System.out.println(view.getOrderNumber());
        System.out.println(view.getCustomer().getName());
        System.out.println(
            view.getCustomer().getAddress().getCity()
        );
    }
}
```

Expected output:

```text
PO-0031
Lan
Da Nang
```

The example assumes `OrderSummaryView` is declared in the same package or appropriately imported. It uses `createProjection` from [ProjectionFactory](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/ProjectionFactory.html).

Observations from the example data itself:

- The source still contains `email` and `street`.
- The interface only lets callers access `name` and `city` through the declared getters.
- Creating the proxy does not strip the remaining two fields from the `Map`.
- No SQL or MongoDB query is executed in this example.

This illustrates the difference between narrowing the read interface and narrowing data already in memory. A `Map` source only demonstrates mapping and proxies; it does not verify a repository's fetch plan.

## 5. Null associations and null values must be handled at each level

An order may have no customer yet; a customer may have no address yet. The following line does not represent a null-safe contract:

```java
String city = order.getCustomer()
    .getAddress()
    .getCity();
```

You can express each level explicitly:

```java
OrderSummaryView.CustomerBrief customer =
    order.getCustomer();

OrderSummaryView.AddressBrief address =
    customer == null ? null : customer.getAddress();

String city = address == null ? null : address.getCity();
```

Or use `Optional` at the consuming layer:

```java
import java.util.Optional;

String city = Optional.ofNullable(order.getCustomer())
    .map(OrderSummaryView.CustomerBrief::getAddress)
    .map(OrderSummaryView.AddressBrief::getCity)
    .orElse("(no city)");
```

Spring Data also supports certain nullable wrappers for getters, such as `Optional<String>`. If you choose a wrapper type in the interface, callers must adhere to that contract; do not declare `String` and expect the framework to return `Optional`.

Distinguish between three situations:

| Symptom | What must be determined |
| --- | --- |
| Backing source has `customer = null` | Child getter cannot provide an actual customer. |
| Customer exists, `city = null` | Value is missing at the address level, not the entire customer. |
| Order does not appear in results | May be due to query criteria or joins, not a proxy null issue. |

If a query uses an inner join, a root without a matching association may be filtered out before the projection is even created. A projection does not automatically turn an inner join into a left join to preserve the root.

If a getter lacks an expected value, also inspect property names, aliases, and query mapping. Do not treat null as sole proof that the business data truly does not exist.

## 6. Related data scope involves multiple independent decisions

For a requirement like "fetch orders and summary customer info," there are at least four questions:

| Scope | Example question |
| --- | --- |
| Selected roots | Which orders belong to the tenant and match the criteria? |
| Exposed properties | Can the caller read the email or full street address? |
| Loaded associations | Does the store load `customer`, `address`, or `lines`? |
| Temporal meaning of data | Is this the customer's current address or the address at order placement? |

A projection mainly expresses which data is read through a result type. The remaining decisions must be designed via queries, mapping, and the domain model.

### Root filtering does not automatically filter child collections

Suppose a business requirement selects "orders that have at least one pending line item." An existence condition on a matching line can select the root, but it does not mean `getLines()` automatically returns only pending lines.

If the screen must only receive lines matching the condition, you need a query or assembly step with that exact contract. Changing the element type from an entity to `LineView` only changes which properties are read from each element.

### Current data does not automatically become a historical snapshot

If the projection path is `order.customer.address.city`, the result reflects whatever value the model and query read from the customer.

Suppose the customer changes their address after placing an order. To display the shipping destination at the time the order was placed, the domain may need a `shippingAddress` value stored on the order. Adding a nested interface does not fabricate unpersisted historical data.

### Tenant scope and read permissions belong to queries and business logic

Fewer getter fields do not replace root selection criteria or access control on related data. In a multi-tenant system, the relationship between orders and customers must still respect the application's tenant boundaries.

Omitting `getEmail()` narrows the view's read contract; it does not prove that email was never loaded or that every caller is properly authorized.

## 7. Nested collections multiply both element counts and fetch scope

A detail projection can read a collection:

```java
import java.util.List;

public interface OrderDetailView {

    Long getId();

    String getOrderNumber();

    List<LineView> getLines();

    interface LineView {

        String getProductName();

        Integer getQuantity();
    }
}
```

In Commons' projection mechanism, a collection result can be converted into a collection containing projections of each element. One implementation reference is [ProjectingMethodInterceptor, Spring Data Commons 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/projection/ProjectingMethodInterceptor.java).

However, supporting element-wise conversion does not guarantee every module can optimize a nested-collection query in the same way.

Determine:

- Does the source already hold the whole collection, or will it load when the getter is invoked?
- How many child elements can a single root have at most?
- What determines the collection's order?
- Does the query return the exact child elements the use case needs?

The type `List<LineView>` does not automatically add a row limit on order lines, nor does it automatically request an `ORDER BY` in the store.

For example, consider a page of 20 orders where each order has 1,000 lines: if all collections are loaded, there can be 20,000 child elements even though the root page has only 20 items.

If two independent collections are joined, intermediate row counts can grow combinatorially. An order with 3 lines and 4 tags can produce 12 combinations in a query joining both collections, depending on the query shape.

For list screens, it is usually better to use a summary view, counts, or required aggregates. Collection details can be queried via a separate endpoint or bounded query.

Do not assume paginating the root also paginates each child collection.

## 8. Fetch plans and query counts must be inspected at the store module

### Associations in JPA

A nested projection may read from data already present in a tuple, entity, or another backing object, depending on how the query is executed.

If an association requires extra loading when a getter is invoked, iterating over multiple roots can trigger multiple round trips. A pattern to watch out for is:

```text
1 query selecting the order list
  + accessing customer data per batch or per order
  + accessing lines when reading details
```

Do not claim every nested projection causes N+1, nor claim proxies always eliminate N+1. Caches, fetch plans, specific queries, and association mappings all affect the outcome.

When evaluating JPA, inspect the generated queries and materialized data along the actual usage path, including getters invoked by services or serializers.

### Document stores

In MongoDB, nested objects may be embedded in the same document or represented by references. Those two storage strategies have different costs and read mechanics.

Spring Data MongoDB has its own projection mechanism and query field selection. See [MongoDB: Projections](https://docs.spring.io/spring-data/mongodb/reference/repositories/projections.html) and [Querying Documents](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-query-operations.html).

A nested interface representing `customer.address.city` does not by itself indicate whether that data sits in the same document, is looked up from another collection, or was assembled by the application. Nor does it automatically add a lookup stage or business-meaningful array filtering.

Do not generalize the conclusion "JPA uses joins" into a universal description of all Commons implementations.

## 9. Keep the view tree cleanly bounded

A design that can grow unintentionally is:

```text
OrderView
  -> CustomerView
       -> List<OrderView>
            -> CustomerView
                 -> ...
```

Bidirectional relationships can make sense in the domain model, but a response for a given use case rarely needs to traverse both directions.

You can use distinct types for each position:

```text
OrderDetailView
  -> CustomerBrief
       -> id
       -> name
  -> List<LineBrief>
       -> productName
       -> quantity
```

Here `CustomerBrief` does not declare the customer's orders collection. The result tree terminates at the values the screen needs.

Another mistake is using a projection only at the root while returning an entity on a branch:

```java
public interface WideOrderView {

    Long getId();

    Customer getCustomer();
}
```

Callers receive the `Customer` domain type, so that branch's contract allows accessing far more properties and associations than `CustomerBrief`. If a serializer traverses them, the access scope can keep expanding.

Using child types tailored to the use case makes the intended access paths explicit. Depth is controlled by type design; do not assume the framework automatically enforces a suitable depth limit for your application.

## 10. Read needed data in the service, then build value responses

If the backing object still relies on JPA resources, child getters needing extra loading can fail after the relevant persistence context has closed.

One option is for the service to read the required values within the transaction scope and then construct a proxy-free response:

```java
public record CustomerResponse(
    String name,
    String city
) {}
```

```java
public record OrderResponse(
    Long id,
    String orderNumber,
    CustomerResponse customer
) {}
```

Illustrative service, using Java 17:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final OrderReadRepository repository;

    public OrderQueryService(OrderReadRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<OrderResponse> summaries(String tenantId) {
        return repository
            .findByTenantIdOrderByIdAsc(tenantId)
            .stream()
            .map(this::toResponse)
            .toList();
    }

    private OrderResponse toResponse(OrderSummaryView order) {
        OrderSummaryView.CustomerBrief customer =
            order.getCustomer();

        CustomerResponse customerResponse = null;

        if (customer != null) {
            OrderSummaryView.AddressBrief address =
                customer.getAddress();

            customerResponse = new CustomerResponse(
                customer.getName(),
                address == null ? null : address.getCity()
            );
        }

        return new OrderResponse(
            order.getId(),
            order.getOrderNumber(),
            customerResponse
        );
    }
}
```

Calling `summaries` must pass through the configured bean and transaction proxy; the transaction manager must match the repository. Placing transaction boundaries at the service layer is explained in [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

Once the method returns normally, the values in the response have already been extracted. The response contains no `Customer`, `Address`, or interface proxies that might continue reading associations.

This clarifies the read lifecycle, though it does not by itself solve performance: if getters issued multiple queries inside the service, wrapping them in a transaction does not automatically reduce query count. The example also does not paginate the root list; large use cases must add appropriate limits.

The records above are assembled by the application itself. This is not a claim that class-based repository DTO projections automatically share the same nested proxy mechanism as interface projections.

## 11. When strict selection control is needed, consider flat queries

If a use case only needs a few scalars across a to-one association, an explicitly written query with explicit selection can be easier to evaluate than relying on a proxy tree.

JPA-specific example, with `Customer.address` as an embeddable:

```java
public interface FlatOrderRow {

    Long getOrderId();

    String getOrderNumber();

    String getCustomerName();

    String getCustomerCity();
}
```

```java
import java.util.List;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface FlatOrderReadRepository
        extends Repository<PurchaseOrder, Long> {

    @Query("""
        select
            o.id as orderId,
            o.orderNumber as orderNumber,
            c.name as customerName,
            c.address.city as customerCity
        from PurchaseOrder o
        left join o.customer c
        where o.tenantId = :tenantId
        order by o.id
        """)
    List<FlatOrderRow> findRows(
        @Param("tenantId") String tenantId
    );
}
```

The query explicitly states the returned values and uses a left join for the optional customer. Aliases correspond to the properties of the flat interface.

Do not assume renaming an alias to `customer_name` automatically creates a `CustomerBrief` structure across all query types. Flat result mapping and nested projections are two separate contracts to design intentionally.

The application can assemble `FlatOrderRow` into `OrderResponse`. If you need to distinguish reliably between "no customer" and "customer exists but all read fields are null," also select the customer ID as a discriminator.

Scalar queries do not automatically provide grouped child collections. When multiple child rows are needed, decide on separate queries, grouping, and data limits rather than expecting an alias to magically reconstruct a full object graph.

## 12. Choosing a nested view based on data needs

| Requirement | Organization approach to consider |
| --- | --- |
| Read a few properties of a related object with clear structure | Nested interface projection. |
| Strictly control which scalars are selected across associations | Explicit query and flat result or appropriate DTO. |
| Root list has very large child collections | Separate summary view from bounded detail queries. |
| Response used after leaving persistence scope | Read and assemble value responses inside the service. |
| Display data at a historical point in time | Store or query an explicit snapshot in the domain. |
| Need multiple levels of bidirectional associations | Design finite read trees per use case. |

Nested projections are helpful when the interface tree accurately reflects what the caller needs to read. Adding a branch getter should be treated as expanding the use case's data scope, because it may pull in extra associations, collections, or queries.

Do not use a single overly wide projection across every screen just to reduce interface count when each screen has a different data scope.

## 13. Practice: separating result shape from query behavior

Start with `OrderSummaryView` and the `Map` source from section 4:

1. Read the order number, customer name, and city.
2. Build a source using `HashMap` with `customer = null`, since `Map.of` does not allow null values.
3. Build a source with a customer whose `address` is null.
4. Add `email` to the source while keeping the interface unchanged.
5. Rename `getCity()` to a name that does not match the source property and analyze the mapping issue.

Those scenarios test how projections represent data, not SQL generation or association loading.

Next, in an integration environment with a real store module, analyze further:

| Scenario | What to clarify |
| --- | --- |
| Order list with customers | Which columns or fields are read, and how many store round trips occur? |
| An order without a customer | Does the query keep the root, and how do getters represent the missing association? |
| Adding `lines` | Is the full collection loaded, and where are ordering and limits applied? |
| Filtering only orders with a matching line | Is the returned collection filtered accordingly, or does it still follow the base mapping? |
| Serializer invokes getters after the service returns | Is the data already extracted values, or does it still need a persistence context? |
| Customer changes address | Does the view read the current address or info saved on the order? |

The goal is to describe all three parts: the exposed getter tree, the actual backing data, and the module's query behavior. Once those three parts are clearly established, a nested projection becomes a verifiable read contract for the exact scope of related data.

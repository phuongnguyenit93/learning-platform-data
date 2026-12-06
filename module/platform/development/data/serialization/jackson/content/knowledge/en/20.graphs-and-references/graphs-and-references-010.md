# Avoiding Letting Internal Storage Structure Dictate the Entire Public JSON

A Java system typically stores data as an object graph with many relationships. For example, `Order` references `Customer` and contains multiple `OrderLine` objects; each `OrderLine` references `Product`, while `Product` may reference back to orders or categories. This graph reflects how the application manages data and relationships in memory or the database.

Public JSON serves a different purpose: supplying the exact information a client or integrating system needs to perform a use case. If you return entities directly or serialize the entire object graph with Jackson, internal storage structure can inadvertently become the API contract. The result is often overly deep JSON, duplicated data, circular references, unintended lazy relationship loading, exposure of internal fields, and API changes whenever the persistence schema changes.

A key design principle is to **define JSON boundaries by usage needs, then map from the domain/persistence graph to an intentional output structure**. Jackson provides annotations to handle bidirectional relationships and object identity, but they are formatting/mapping tools. They do not replace designing a public contract independent of the storage model.

## 1. Java object graphs do not resemble a JSON document

An object graph can contain repeated references and cycles. For example:

```text
Customer
   ^
   | customer
   |
Order ---------> OrderLine ---------> Product
   ^                 |                    |
   |                 | order              | category
   +-----------------+                    v
                                      Category
```

In the model above:

- `Order` references `Customer`.
- `Order` contains many `OrderLine` instances.
- Each `OrderLine` references back to `Order`.
- Each order line references `Product`.
- `Product` may reference `Category`, and category may hold a list of products.

JSON represents data as a tree: an object contains properties, properties can contain objects or arrays, and leaf nodes are scalar/null values. JSON has no shared-memory reference syntax to directly represent an object cycle such as `Order -> OrderLine -> Order`.

If the serializer follows every getter without a reference policy, it can loop indefinitely through bidirectional relationships or hit nesting depth errors. Even without cycles, expanding every relationship can produce a massive document repeating the same customer/product multiple times.

## 2. Example of entities with bidirectional relationships

A persistence model using JPA might declare relationships as follows:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
public class OrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String orderNumber;
    private String publicStatus;
    private BigDecimal total;
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerEntity customer;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderLineEntity> lines = new ArrayList<>();

    // Getters/setters and helper methods.
}

@Entity
public class OrderLineEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private OrderEntity order;

    @ManyToOne(fetch = FetchType.LAZY)
    private ProductEntity product;

    private int quantity;
    private BigDecimal unitPrice;

    // Getters/setters.
}
```

`OrderEntity.lines` and `OrderLineEntity.order` are two sides of the same relationship. When Java objects are fully wired, each line holds a reference to its containing order.

If `OrderEntity` is returned directly from a controller, Jackson may traverse `order.getLines()`, then `line.getOrder()`, then `order.getLines()` again... Depending on configuration and modules, the result can be a loop/depth error, duplicated data, or a representation unsuited to clients.

Additionally, entities may contain storage-oriented fields such as technical IDs, internal statuses, audit metadata, authorization info, operational notes, or relationships not meant to be published. Public getters expose those fields as properties Jackson discovers.

## 3. Why does serializing entities directly often create unstable contracts?

When JSON is generated directly from entities, changes in the storage model can alter responses even when the public use case has not changed.

### 3.1. Reference cycles and repeated structures

Bidirectional relationships often create cycles. An `Order` contains `OrderLine`, and each `OrderLine` references back to `Order`. JSON cannot represent that cycle as an ordinary in-memory reference graph.

### 3.2. Expanding relationships beyond need

A response needing only customer name and total amount can pull in addresses, past order lists, payment history, product categories, and many other relationships if the serializer follows all getters.

### 3.3. Data duplication

If multiple orders reference one customer, serializing each entity can repeat the entire customer in multiple places. The document grows larger and clients must infer that those copies represent the same entity.

### 3.4. Lazy loading and unexpected queries

JPA relationships often use `FetchType.LAZY`. When the serializer calls a getter for an unloaded relationship, the ORM can run extra queries. This can cause N+1 queries, unpredictable latency, or `LazyInitializationException` if the persistence context has closed. Results also depend on session state, fetch strategy, proxies, and registered Jackson/Hibernate modules.

### 3.5. Exposing internal data

Entities may have getters for password hashes, internal notes, moderation statuses, tenant IDs, or service-only attributes. An accidental entity change can expand public JSON if the endpoint serializes that object directly.

### 3.6. Coupling the API to the database schema

Renaming columns, splitting tables, or changing entity relationships should not force client APIs to change. If JSON directly mirrors the persistence model, database refactoring can become a breaking change at the public layer.

## 4. Designing responses by use case instead of the entire storage graph

Suppose an order detail screen needs only:

- Order number and public status.
- Customer name.
- List of products, quantities, and unit prices at purchase time.
- Total amount and creation timestamp.

Clients do not need the entire `CustomerEntity`, `ProductEntity`, or back references to `OrderEntity`. Create DTOs reflecting the exact requirements:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderResponse(
        String orderNumber,
        String status,
        String customerName,
        List<OrderLineResponse> lines,
        BigDecimal total,
        Instant createdAt
) {
}

public record OrderLineResponse(
        String productCode,
        String productName,
        int quantity,
        BigDecimal unitPrice
) {
}
```

Public JSON contains only the selected data:

```json
{
  "orderNumber": "ORD-2026-0042",
  "status": "CONFIRMED",
  "customerName": "An Nguyen",
  "lines": [
    {
      "productCode": "KB-01",
      "productName": "Mechanical Keyboard",
      "quantity": 1,
      "unitPrice": 1250000.00
    },
    {
      "productCode": "MS-03",
      "productName": "Wireless Mouse",
      "quantity": 2,
      "unitPrice": 350000.00
    }
  ],
  "total": 1950000.00,
  "createdAt": "2026-11-12T09:00:00Z"
}
```

The DTO has no `line.order` reference, no full customer, no reverse product relationships, and no internal fields. The JSON structure is driven by the order detail use case.

### 4.1. Mapping entities to DTOs explicitly

```java
import java.util.List;

public final class OrderResponseMapper {
    private OrderResponseMapper() {
    }

    public static OrderResponse toResponse(OrderEntity order) {
        List<OrderLineResponse> lines = order.getLines().stream()
                .map(line -> new OrderLineResponse(
                        line.getProduct().getProductCode(),
                        line.getProduct().getName(),
                        line.getQuantity(),
                        line.getUnitPrice()
                ))
                .toList();

        return new OrderResponse(
                order.getOrderNumber(),
                order.getPublicStatus(),
                order.getCustomer().getDisplayName(),
                lines,
                order.getTotal(),
                order.getCreatedAt()
        );
    }
}
```

Explicit mapping shows precisely which relationships are read and which fields are emitted. In this example, `getLines()`, `getProduct()`, and `getCustomer()` may access lazy relationships. Therefore, ensure required data has been loaded via an appropriate query/fetch plan before the mapper runs, usually within the transaction/service scope. Do not let Jackson trigger loading the whole graph while serializing the response.

### 4.2. DTOs can be flatter or deeper than entities

There is no need to mirror the JPA relationship structure in DTOs. One screen might need a flat `customerName`; another screen might need a `customer` object containing `displayName` and `loyaltyTier`; an export might only need `customerCode`.

All of the following shapes can be reasonable for different use cases:

```json
{
  "orderNumber": "ORD-2026-0042",
  "customerName": "An Nguyen"
}
```

```json
{
  "orderNumber": "ORD-2026-0042",
  "customer": {
    "displayName": "An Nguyen",
    "loyaltyTier": "GOLD"
  }
}
```

```json
{
  "orderNumber": "ORD-2026-0042",
  "customerId": "cus-8a91"
}
```

Choose the structure based on how consumers use the data, contract stability, and the amount of information to transfer. Do not let entity relationships dictate nested JSON.

## 5. Choosing between embedded objects, ID references, and resource links

When an object relates to another object, public JSON can represent it in several ways.

### 5.1. Embedding partial related data

Suitable when clients always need a small piece of information that is meaningful in the current context:

```json
{
  "orderNumber": "ORD-2026-0042",
  "customer": {
    "displayName": "An Nguyen"
  }
}
```

Embed only the needed fields. Do not put the entire customer graph into the order response.

### 5.2. Publishing only an ID or business key

Suitable when clients can query the resource separately or do not need related content immediately:

```json
{
  "orderNumber": "ORD-2026-0042",
  "customerId": "cus-8a91"
}
```

Public IDs should be chosen intentionally. You do not necessarily have to expose integer database primary keys if the API has dedicated public/opaque identifiers. When publishing IDs, define stability guarantees and access control when clients use those IDs to call other endpoints.

### 5.3. Publishing links or URIs

Some APIs use links to point to related resources:

```json
{
  "orderNumber": "ORD-2026-0042",
  "customer": {
    "href": "/api/customers/cus-8a91"
  }
}
```

Links decouple representation from internal structure, though they must be stable and enforce proper authorization policies. Never emit internal URLs, private hostnames, or database paths in responses.

### 5.4. Avoiding unbounded embedding

If `order` embeds `customer`, `customer` does not need to embed all of its `orders` back. If `product` appears in a line, `product` does not need to embed a list of every order that purchased it. Define data direction and limit depth by use case.

## 6. DTOs help prevent cycles, though not every DTO is automatically safe

DTOs can still create reference cycles if designed bidirectionally:

```java
class ParentResponse {
    List<ChildResponse> children;
}

class ChildResponse {
    ParentResponse parent;
}
```

Without a clear reason, avoid putting back references in responses. A child typically needs only `parentId`, `parentCode`, or no parent info at all because the parent is already the enclosing array's context.

```java
public record ParentResponse(
        String id,
        List<ChildResponse> children
) {
}

public record ChildResponse(
        String id,
        String name
) {
}
```

In JSON, parent contains children; child does not repeat the whole parent. This is an easy-to-understand tree structure without cycles.

## 7. Jackson tools for handling bidirectional relationships

When a system has a valid reason to serialize an entity or a bounded graph, Jackson provides several annotations to control references. These annotations are useful for specific cases, though you must understand the exact JSON they produce.

### 7.1. `@JsonManagedReference` and `@JsonBackReference`

These two annotations are commonly used for bidirectional parent-child relationships. The parent side is marked with `@JsonManagedReference`; the reverse-pointing child side is marked with `@JsonBackReference`.

```java
import com.fasterxml.jackson.annotation.JsonBackReference;
import com.fasterxml.jackson.annotation.JsonManagedReference;

public class Parent {
    private String id;

    @JsonManagedReference
    private List<Child> children = new ArrayList<>();

    // Getters/setters.
}

public class Child {
    private String id;

    @JsonBackReference
    private Parent parent;

    // Getters/setters.
}
```

When serializing `Parent`, Jackson writes `children` while omitting the `parent` property on each child. The JSON is tree-shaped:

```json
{
  "id": "parent-1",
  "children": [
    {"id": "child-1"},
    {"id": "child-2"}
  ]
}
```

During deserialization, Jackson can set the corresponding back reference on children when reading through the managed reference. This mechanism is designed for directional relationship pairs; the back reference is typically a single property on the child side, not a collection/map/array.

If a class has multiple parent-child relationships, assign distinct reference names using the `value` attribute—for instance `@JsonManagedReference("order-lines")` and `@JsonBackReference("order-lines")`—so Jackson matches the right pair.

**Limitations:** this mechanism fits simple bidirectional relationships. It is not a general solution for arbitrary object graphs with multiple reference paths, multiple parents, or requirements to share the same object across branches. Nor does it decide which fields are allowed to be public beyond omitting the back-reference direction.

### 7.2. `@JsonIdentityInfo`

When object identity and repeated references need to be represented, `@JsonIdentityInfo` can be used. Jackson writes an object in full on its first appearance and uses an ID for subsequent references.

```java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class GraphNode {
    private String id;
    private String name;
    private GraphNode parent;
    private List<GraphNode> children = new ArrayList<>();

    // Getters/setters.
}
```

A representation can contain the full object first and IDs for subsequent references:

```json
{
  "id": "node-1",
  "name": "Root",
  "children": [
    {
      "id": "node-2",
      "name": "Child",
      "parent": "node-1",
      "children": []
    }
  ]
}
```

The exact shape depends on traversal direction and the order the serializer encounters objects. Once an object has been identified, subsequent references can be written as ID values instead of repeating the object.

`@JsonIdentityInfo` can help round-trip graphs with shared references or cycles, but the JSON now carries Jackson-specific object identity semantics. Consumers unfamiliar with Jackson may not understand why a property that is normally an object is sometimes a scalar ID. Thus, use it only if the public JSON contract explicitly accepts ID-based reference conventions.

### 7.3. `@JsonIdentityReference(alwaysAsId = true)`

If a reference property should always be emitted as an ID, you can combine `@JsonIdentityReference(alwaysAsId = true)` with a configured identity mechanism:

```java
@JsonIdentityReference(alwaysAsId = true)
private Customer customer;
```

Then the property can be written as an ID rather than embedding the customer object. Ensure the referenced type has suitable identity metadata and consumers understand that ID. Do not use this annotation as a substitute for choosing public identifiers and designing resource endpoints.

### 7.4. `@JsonIgnore`

If one direction of a reference does not need to be emitted to JSON, you can mark it:

```java
@JsonIgnore
private OrderEntity order;
```

This excludes the property from JSON mapping per annotation rules. It is simple for some models, though it can affect both serialization and deserialization depending on application. If clients need the parent ID, create an explicit DTO field instead of ignoring the relationship and hoping clients infer it.

## 8. Comparing reference annotations

| Mechanism | Representation | Suitable when | Main limitation |
|---|---|---|---|
| Dedicated DTO | Includes only selected fields in JSON tree | Most public APIs | Requires writing mapping. |
| `@JsonManagedReference` / `@JsonBackReference` | Writes forward side, omits back side | Simple bidirectional parent-child relationships | Does not handle arbitrary graphs. |
| `@JsonIdentityInfo` | Full object first time, ID on later references | Need to preserve object identity in graph | Consumers must understand reference semantics. |
| `@JsonIdentityReference(alwaysAsId = true)` | Always writes reference as ID | Related property should be ID-only | Requires identity metadata and stable IDs. |
| `@JsonIgnore` | Does not write ignored property | Relationship not part of JSON contract | Can lose data on read or create contracts missing fields. |
| `@JsonIgnoreProperties` | Ignores a group of properties | Type has some technical properties to exclude | Does not define response structure by use case. |

For public APIs, dedicated DTOs usually establish the cleanest boundary. Reference annotations fit when a Java type genuinely needs graph serialization and JSON identity conventions are accepted.

## 9. Lazy loading: do not let the serializer drive database queries

Suppose a controller returns an entity:

```java
@GetMapping("/{id}")
public OrderEntity getOrder(@PathVariable Long id) {
    return orderRepository.findById(id).orElseThrow();
}
```

Jackson can call getters for `customer`, `lines`, `product`, and other relationships while writing the response. If lazy relationships are unloaded, the ORM may run new queries. When iterating over many orders, accessing a relationship each time can fire extra queries, leading to N+1.

The impact depends on transaction/session state, query plans, Hibernate proxies, Jackson Hibernate modules, and how the framework serializes responses. Some configurations skip lazy properties; others attempt to load them or throw errors when the session closes. Database fetch policies should never depend accidentally on which getters Jackson invokes.

### 9.1. Fetching exact data needed for DTOs

Services/queries should retrieve only the fields needed for the response. You can use:

- JPQL projections or constructor expressions to fetch DTOs directly.
- Spring Data projection interfaces/records tailored to queries.
- `join fetch` or `EntityGraph` to load a defined set of relationships.
- Dedicated summary queries instead of loading the entire entity graph.

JPQL projection example:

```java
public record OrderSummaryRow(
        String orderNumber,
        String customerName,
        BigDecimal total
) {
}
```

```java
@Query("""
       select new com.example.api.OrderSummaryRow(
           o.orderNumber,
           c.displayName,
           o.total
       )
       from OrderEntity o
       join o.customer c
       where o.id = :id
       """)
Optional<OrderSummaryRow> findSummaryById(@Param("id") Long id);
```

The projection fetches only the data needed for the summary. Jackson serializes the DTO/record without traversing the entire entity graph.

### 9.2. Map within the right service boundary

If a DTO mapper reads entity relationships, perform mapping while needed data is available in the persistence context, or use projections that require no lazy traversal. Do not pass entities outside the transaction and let Jackson invoke getters afterward.

A helpful rule is: **the service decides what data to retrieve; the mapper decides which fields go into the DTO; Jackson only serializes the finished DTO**.

## 10. Do not treat Hibernate proxies as part of the public JSON contract

ORM proxies are an implementation detail for lazy loading. Technical properties like `hibernateLazyInitializer` or `handler` are not public data. Some projects use:

```java
@JsonIgnoreProperties({"hibernateLazyInitializer", "handler"})
```

to prevent technical proxy properties from appearing. However, this annotation does not solve:

- Bidirectional relationships and object cycles.
- N+1 queries or lazy access outside the session.
- Sensitive fields in entities.
- Overly deep JSON or duplicated data.
- Coupling between public APIs and persistence schemas.

The Jackson Hibernate module can supply specialized serializers/deserializers for proxies and lazy collections, but that is an ORM integration option. It does not replace DTOs or query projections for public APIs.

## 11. Storage graphs and JSON graphs can have different shapes

An entity graph optimized for business operations and persistence may contain many bidirectional relationships. JSON for each use case can select a different slice of the graph.

For example, the same `OrderEntity`:

### Order list screen

```json
{
  "orderNumber": "ORD-2026-0042",
  "customerName": "An Nguyen",
  "lineCount": 2,
  "total": 1950000.00
}
```

### Order detail screen

```json
{
  "orderNumber": "ORD-2026-0042",
  "customer": {
    "displayName": "An Nguyen"
  },
  "lines": [
    {
      "productCode": "KB-01",
      "productName": "Mechanical Keyboard",
      "quantity": 1
    }
  ],
  "total": 1950000.00
}
```

### Event message

```json
{
  "eventId": "evt-42",
  "eventType": "ORDER_CONFIRMED",
  "orderNumber": "ORD-2026-0042",
  "customerId": "cus-8a91",
  "occurredAt": "2026-11-12T09:00:00Z"
}
```

### Report export

```json
{
  "order_number": "ORD-2026-0042",
  "customer_code": "CUS-00891",
  "line_count": 2,
  "total_amount": 1950000.00,
  "created_date": "2026-11-12"
}
```

Each representation serves a consumer. There is no need to create a single JSON graph and trim it with annotations in each place; separate DTOs are usually clearer and keep contracts independent of persistence structure.

## 12. Choosing aggregate boundaries and limiting depth

When designing responses, decide which object is the root of the use case and which related data should be embedded.

For example, `OrderResponse` can embed `OrderLineResponse`, while each line embeds only a `ProductSummary` rather than the entire product along with its categories, inventory, suppliers, and other orders.

```java
public record ProductSummary(
        String productCode,
        String name
) {
}

public record OrderLineResponse(
        ProductSummary product,
        int quantity,
        BigDecimal unitPrice
) {
}
```

Keep representation direction intentional:

```text
OrderResponse
  ├── CustomerSummary
  └── List<OrderLineResponse>
         └── ProductSummary
```

There is no need for a back-reference path from `ProductSummary` to `OrderResponse`. If clients need full product data, provide a separate endpoint or another use case with its own DTO.

## 13. Public identifiers and database identifiers

Entities often have primary keys for joins and internal management. Public JSON does not necessarily need to expose those primary keys directly.

You can use:

- A business key such as `orderNumber` if it is stable and does not leak unwanted info.
- An opaque ID generated specifically for the API.
- A URI/resource link if the contract is resource-oriented.

If using `@JsonIdentityInfo(generator = PropertyGenerator.class, property = "id")`, keep in mind that the ID becomes part of JSON reference semantics. Choose an ID that is unique within the identity resolver's scope and has stable meaning to consumers. Do not use predictable sequential IDs as an access-control mechanism; authorization must be checked independently on every resource access.

## 14. Separating request DTOs from entities on write

Object graph issues do not occur only on responses. If receiving JSON directly into an entity, clients can supply related properties or internal fields the application does not intend to allow updating.

For instance, do not accept an `OrderEntity` containing `customer`, `lines`, `status`, `createdBy`, and internal relationships directly and merge the entire object graph from JSON. Use a request DTO containing only the choices clients are allowed to provide:

```java
public record CreateOrderRequest(
        String customerId,
        List<CreateOrderLineRequest> lines
) {
}

public record CreateOrderLineRequest(
        String productCode,
        int quantity
) {
}
```

The service validates customer/product, computes prices, establishes entity relationships, and sets status per business rules. Clients must not dictate `createdBy`, `total`, payment status, or persistence relationships simply by sending extra JSON properties.

## 15. Role of other annotations

Several annotations can help adjust JSON at the property level, though they should be used for the right purpose:

| Annotation | Effect | Replaces dedicated DTOs? |
|---|---|---|
| `@JsonIgnore` | Ignores a specific property | No; only removes one property. |
| `@JsonIgnoreProperties` | Ignores a list of properties | No; does not define full public projection. |
| `@JsonManagedReference` / `@JsonBackReference` | Controls parent-child reference pair | No; handles only one kind of bidirectional relationship. |
| `@JsonIdentityInfo` | Uses object IDs for repeated references | No; alters representation with identity semantics. |
| `@JsonView` | Selects property groups by view | No; views still rest on one multi-field class. |
| `@JsonFilter` | Dynamically filters properties | No; filters must be controlled and do not define authorization. |
| `@JsonProperty` | Renames or defines property | No; only adjusts individual properties. |

Annotations are very useful for an intentional JSON type. They become hard to manage if used to turn a single large entity into many different APIs by toggling fields per request.

## 16. Testing JSON contracts and graph boundaries

DTOs help control output, yet tests are needed to verify that entity changes do not leak fields or expand responses unexpectedly.

Response testing example:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class OrderResponseTest {
    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule());

    @Test
    void responseContainsOnlyTheOrderView() throws Exception {
        OrderResponse response = new OrderResponse(
                "ORD-2026-0042",
                "CONFIRMED",
                "An Nguyen",
                List.of(new OrderLineResponse(
                        "KB-01",
                        "Mechanical Keyboard",
                        1,
                        new BigDecimal("1250000.00")
                )),
                new BigDecimal("1250000.00"),
                Instant.parse("2026-11-12T09:00:00Z")
        );

        JsonNode json = mapper.readTree(mapper.writeValueAsString(response));

        assertEquals("ORD-2026-0042", json.path("orderNumber").asText());
        assertEquals("An Nguyen", json.path("customerName").asText());
        assertTrue(json.path("lines").isArray());
        assertFalse(json.has("customerEntity"));
        assertFalse(json.has("passwordHash"));
        assertFalse(json.path("lines").get(0).has("order"));
    }
}
```

For list endpoints, test both response size and query counts under multi-record scenarios. A test that merely confirms JSON parses will not detect N+1 queries or responses accidentally embedding thousands of objects.

Other useful checks:

- Response contains no internal fields or secrets.
- Unneeded relationships do not appear.
- A parent with many children does not create loops.
- JSON obeys depth and element-count limits per contract.
- DTO maintains stable structure when entities add new fields or relationships.
- Query/fetch plan retrieves only needed data and causes no unexpected N+1 queries.
- Authorization accurately governs which DTOs/fields are permitted for emission.

## 17. Workflow for designing JSON from an object graph

When an entity has many relationships, design responses in sequence:

1. **Identify use case and consumer:** list screen, detail screen, event, export, or audit?
2. **Choose response root:** which object is the centerpiece of the JSON document?
3. **List genuinely needed data:** which decision or action does each field serve?
4. **Choose how to represent relationships:** embed summary, ID, link, or omit?
5. **Limit depth:** avoid back references and repeating the entire graph.
6. **Create allowlist DTO:** include only fields allowed to be published.
7. **Design query/fetch plan:** load the exact data needed for DTO mapping, avoiding lazy loading in the serializer.
8. **Choose Jackson annotations if needed:** use reference/identity annotations only when the representation explicitly requires those semantics.
9. **Verify security and performance:** sensitive fields, query count, payload size, and authorization.
10. **Test the contract:** verify output JSON is independent of persistence changes.

## 18. Choosing a technique by situation

| Situation | Preferred approach | Reason |
|---|---|---|
| Public REST API returning data from entities with many relationships | Dedicated DTO per use case | Controls fields and JSON shape. |
| Simple bidirectional parent-child relationship in a model requiring serialization | `@JsonManagedReference` / `@JsonBackReference` | Eliminates back-reference direction. |
| Need to preserve identity and repeated references in JSON graph | `@JsonIdentityInfo` | Represents full objects and ID references. |
| A relationship needs only a public ID | DTO containing ID or link; consider identity reference if contract requires | Avoids embedding entire related object. |
| Need only a summary or selected columns from multiple tables | Query projection/DTO projection | Avoids loading unnecessary entity graphs. |
| Entity has proxies and lazy relationships | Explicit fetch plan, map DTO in service | Keeps Jackson from driving queries. |
| Input JSON could mutate entity graph | Request DTO and mapping/validation | Prevents clients from controlling persistence relationships arbitrarily. |

Internal object graphs are designed for storage and business execution; public JSON is designed to serve consumers. The two structures do not need to match. Create DTOs per use case, explicitly choose which related data is embedded or referenced only by ID/link, and limit depth to prevent loops, duplicated data, or oversized responses. `@JsonManagedReference`, `@JsonBackReference`, and `@JsonIdentityInfo` can solve specific graph cases, yet allowlist DTOs paired with explicit query/fetch plans generally establish a more stable boundary. When Jackson only serializes an intentionally prepared representation, entity and database changes are far less likely to break JSON contracts or trigger unintended queries.
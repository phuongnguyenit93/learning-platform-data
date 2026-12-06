# Distinguishing Resources from Database Tables and Java Objects

## 1. Lesson Objectives

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, this lesson helps you distinguish three things that are often conflated: the resource provided by the API, the data structures used for storage, and the objects inside a Java program.

After this lesson, you will be able to:

- Explain why a resource does not have to correspond to a single table or a single Java object.
- Distinguish a resource from its JSON representation and the DTO used to produce that representation.
- Design an order contract from usage needs instead of copying database structures.
- Identify allowed input data, allowed output data, and internal-only data.
- Organize mappings between the storage model, domain model, and API contract in Java/Spring or equivalent technologies.

## 2. Three Perspectives on the Same Order

A sales system needs to let customers view order `ord_8421`.

From the client's perspective, this is a resource readable over HTTP:

```http
GET /orders/ord_8421 HTTP/1.1
Host: api.example.test
Accept: application/json
```

From the storage perspective, the information may reside across multiple tables:

```text
orders
order_lines
customers
```

From the Java program's perspective, the same data may flow through multiple objects:

```text
Object mapped to storage records
Domain object handling order logic
DTO returned over HTTP
```

These objects are related, but they do not have to share the same field names, counts, or lifecycles.

| Perspective | Core question |
|---|---|
| API resource | Which concept is the client interacting with, and what can it do? |
| Database table | How is data stored, linked, and queried? |
| Java object | How does the program represent data and organize behavior? |

Allowing one perspective to dictate the other two easily introduces unnecessary coupling. For example, renaming a storage column might accidentally drop a field that clients rely on.

## 3. A Resource Is a Concept Identified Through an Interface

### 3.1. A Resource Is Not the JSON String Itself

In a REST API, a resource is an informational concept or object with which the system allows interaction through a defined interface. A URI identifies the resource during HTTP interactions.

Examples:

- `/orders/ord_8421`: a single order.
- `/orders`: a collection of orders per the API contract.
- `/orders/ord_8421/items`: the collection of line items belonging to an order.
- `/reports/daily-revenue?date=2026-11-16`: the revenue report for the requested date, if the API provides this resource.

A resource can change state over time while keeping its identity. Order `ord_8421` may start as `PENDING` and later become `PAID`; it does not become a different order because of that change.

The JSON returned by the server is a **representation** of the resource. If the API supports an XML representation for the same order, the resource remains the same order even though the wire payload has a different shape.

### 3.2. A Resource Does Not Necessarily Have Its Own Data Row

An order collection can be produced by querying multiple rows. A revenue report can be calculated on demand. Inventory information can be aggregated from multiple sources.

Therefore, there is no need to create a table just to legitimize every URI. Nor should you assume a dynamically computed result cannot be a resource.

Conversely, not every internal table needs to be exposed as an API resource. A table tracking sync progress or a table serving search indexes may strictly be implementation details.

### 3.3. A Resource Must Be Meaningful to Consumers

When proposing a resource, clarify:

1. What does it represent in the problem domain?
2. How is it identified?
3. Which clients need to read or modify it?
4. Which operations are allowed per the contract and access permissions?
5. Which data must be exposed to perform those operations?

These questions help avoid the "every table gets a CRUD endpoint" style of design without examining what callers actually need.

## 4. Database Tables Solve Storage Problems

### 4.1. Storage Structures Serve Specific Purposes

Suppose the database uses the following structure. This is an illustrative model, not a requirement for a specific DBMS:

```text
orders
  id                    internal key
  public_id             identifier used in API contract
  customer_id           foreign key to customer
  state_code            internal status code
  total_amount          accepted total amount
  currency              currency unit
  internal_review_note  internal processing note
  row_version           data supporting concurrency control

order_lines
  id
  order_id
  product_public_id
  product_name_at_order
  quantity
  unit_price_at_order

customers
  id
  public_id
  display_name
  email
```

Table design can serve data normalization, integrity constraints, querying, or update efficiency. Those reasons do not require clients to see the same structure.

For example, `order_id` links line items in the database. A client reading order details may only need an `items` list inside the response, without receiving the internal join key on each line.

### 4.2. Internal Keys and Public Identifiers Can Be Separated

In the example, a record can use `id = 42` internally and `public_id = ord_8421` in the API contract. Separating them allows managing public identifiers without forcing clients to depend directly on a specific storage key.

However, this is a design choice, not a mandate that every REST API must use UUIDs or always maintain two key types. An API can use an existing numeric key as the public identifier if that is an intentional choice and managed appropriately.

What must be preserved is the semantics and stability of the identifier for callers. Using hard-to-guess codes also does not replace checking resource access permissions.

### 4.3. Storage Models Can Change

The server can move a column to another table, change how states are represented, or add summary tables. As long as the API contract keeps its promised semantics and data, clients do not necessarily have to change.

That is the benefit of a boundary between public resources and storage structures. It does not guarantee every storage change is harmless; the server must still uphold the behavior published by the API.

## 5. Java Objects Solve In-Program Problems

### 5.1. One Class Does Not Equal One Resource

A Java application may use:

- Entities or data types mapped to storage.
- Domain objects holding rules and behavior.
- DTOs receiving requests or building responses.
- Supporting objects such as filters, paged results, or call contexts.

Not every class needs a URI. A fee calculator is a processing component; an object holding search parameters is not automatically an independent resource.

Conversely, one resource may be assembled from multiple Java objects without having a single class named after the URI.

### 5.2. Resource Identity Differs from In-Memory Object Identity

Two requests reading the same order may instantiate two different Java instances to handle them:

```text
Request A -> first Java instance  -> order ord_8421
Request B -> second Java instance -> order ord_8421
```

The two instances do not need to share the same memory reference to refer to the same resource. Resource identity is maintained through the contract and URI, not by memory addresses or whether an object stays alive in a process.

Methods like `equals` or `hashCode` also do not define how clients identify resources over HTTP. They belong to data-type design inside the program.

### 5.3. DTOs Describe Exchanged Data

A DTO is a data type used to transfer data across a boundary. A response DTO is typically a programmatic way to produce a JSON representation according to the contract.

A DTO is not the entire resource concept. A resource also has identity, HTTP behavior, access permissions, lifecycle, and rules that a set of Java fields cannot fully express on its own.

For example, `OrderResponse` may have a `status` field, yet the policy on who may view an order and when it can be cancelled still must be enforced during server processing.

## 6. No Mandatory One-to-One Relationship

### 6.1. One Resource Can Use Multiple Tables and Objects

`GET /orders/ord_8421` may need data from the order, its line items, and permitted parts of customer information. The server returns a unified representation to the caller.

```mermaid
flowchart LR
    C[Client] -->|GET /orders/ord_8421| H[HTTP adapter]
    H --> S[Service and domain model]
    S --> O[(orders)]
    S --> L[(order_lines)]
    S --> U[(customers)]
    S --> M[Response data mapping]
    M --> R[Order representation]
    R --> C
```

Clients should not have to call one endpoint per table and join data by foreign keys just because the database is normalized that way.

### 6.2. One Table Can Participate in Multiple Resources

Data in `orders` can participate in:

- Detailed representation of an order.
- An order list page with summary fields.
- A total revenue report.
- Statistics on pending orders.

Do not assume all of those representations must return every column of the table. Each case requires a contract with a clear purpose.

### 6.3. Join Tables May or May Not Need Their Own Resource

A technical join table between two tables does not automatically need a public endpoint. However, if the relationship carries its own business meaning, it can be modeled as a resource.

For example, enrolling in a course has its own enrollment date, status, and outcome. "Enrollment" can be a resource even if the underlying data was initially stored in a join table.

The decision rests on the meaning clients need to manipulate, not on whether the database calls the table a primary table or a join table.

### 6.4. A Resource Might Not Read Directly from Any Table

A report can be computed from events or other services. A processing-status resource can be read from a background job system.

In such cases, the API still needs to define the resource's data, freshness, and behavior. Lacking a corresponding table does not make those contract requirements disappear.

## 7. Building an Order Representation from Usage Needs

### 7.1. Identify What the Client Needs

Suppose the customer needs to know:

- Order ID and current status.
- Ordered products, names at order time, and quantities.
- Unit prices accepted at order time.
- Total amount and currency.

A response could be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_8421",
  "status": "PENDING",
  "items": [
    {
      "productId": "P-100",
      "name": "Sổ tay",
      "quantity": 2,
      "unitPrice": 125000
    }
  ],
  "totalAmount": 250000,
  "currency": "VND"
}
```

The example contract defines monetary amounts as integer Vietnamese dong; `name` and `unitPrice` on each line item reflect data recorded for the order, not the current name or price that the product catalog might have changed to since then.

Without clarifying this point, the server could accidentally recalculate old orders using new prices when joining data. Valid JSON structure alone is not enough; the representation must also preserve business meaning.

### 7.2. Choosing What Does Not Belong in the Public Representation

The response above does not need to expose:

- The order's internal numeric key and foreign keys used for table joins.
- Status codes meaningful only in storage.
- Processing notes intended solely for internal staff.
- All personal customer data merely because the query touches the `customers` table.

Some internal data may be used to implement intentional API capabilities. For example, version data can support conditional updates. In that case, define the corresponding contract rather than letting every column leak into JSON automatically.

### 7.3. Summaries and Details Can Have Different Shapes

An order list might only need:

```json
{
  "items": [
    {
      "id": "ord_8421",
      "status": "PENDING",
      "totalAmount": 250000,
      "currency": "VND"
    }
  ]
}
```

This is an illustrative list structure; pagination and other metadata must be added when required by the contract. There is no rule that a list must embed full details of every order or match how an ORM loads relationships.

## 8. Explicit Mapping in Java

### 8.1. DTOs for Public Representations

```java
import java.math.BigDecimal;
import java.util.List;

record OrderItemResponse(
        String productId,
        String name,
        int quantity,
        BigDecimal unitPrice
) {}

record OrderResponse(
        String id,
        String status,
        List<OrderItemResponse> items,
        BigDecimal totalAmount,
        String currency
) {}
```

These types describe the response data in the example. They are not ORM entities, do not authenticate callers on their own, and do not automatically guarantee that unit prices or totals are correct.

### 8.2. A Minimal Mapping for Summary Data

The snippet below illustrates how an internal data type and a public response type can differ. `OrderData` is simplified internal data, not a complete implementation of an entity or domain model.

```java
import java.math.BigDecimal;

record OrderData(
        long internalId,
        String publicId,
        String internalState,
        BigDecimal totalAmount,
        String currency,
        String internalReviewNote,
        long rowVersion
) {}

record OrderSummaryResponse(
        String id,
        String status,
        BigDecimal totalAmount,
        String currency
) {}

final class OrderResponseMapper {
    static OrderSummaryResponse toSummary(OrderData order) {
        String apiStatus;

        switch (order.internalState()) {
            case "N":
                apiStatus = "PENDING";
                break;
            case "P":
                apiStatus = "PAID";
                break;
            case "C":
                apiStatus = "CANCELLED";
                break;
            default:
                throw new IllegalStateException("Unmapped internal state");
        }

        return new OrderSummaryResponse(
                order.publicId(),
                apiStatus,
                order.totalAmount(),
                order.currency()
        );
    }
}
```

In the example's internal convention, `N`, `P`, and `C` are storage codes. The mapper translates them to the committed public semantics. `internalId`, `internalReviewNote`, and `rowVersion` do not appear automatically in the response.

If internal data gains a new state, the mapper must be reviewed rather than silently returning a code not accepted by the contract. How internal errors are handled over HTTP is the application's responsibility; never return raw exception details to clients.

### 8.3. No Need for Mapping Classes Just to Rename Everything

Separating models does not mean every table or operation always requires a fixed number of classes. For a small API, the internal model and representation can be close, or even share a type when that is a controlled decision.

The key is maintaining an intentional public contract. Do not let a serializer decide all exposed data solely because an object exists in Java.

## 9. Requests Should Not Be Arbitrary Client-Editable Records Either

### 9.1. Clients Send Intent, the Server Decides Authoritative Data

An order-creation request could be:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

The server identifies the caller via authentication, verifies permissions, reads authoritative prices, and calculates the total according to business rules. The server also determines the initial status and order identifier per the contract.

This request does not need to let the client fill in every column of `orders`, such as `internal_review_note` or `state_code`.

### 9.2. Risks of Overly Broad Input Mapping

If the server accepts an entity with every attribute directly, a client could try sending extra fields:

```json
{
  "customerId": "cus_other",
  "status": "PAID",
  "totalAmount": 1,
  "internalReviewNote": "Approved"
}
```

Those fields do not become valid simply because a serializer or binding mechanism can read them. If the application copies them into authoritative data without control, clients can alter values outside their authority.

The contract must define which fields are accepted and how out-of-contract fields are handled. A narrow request DTO helps express that scope, though data validation and authorization must still run when executing the operation.

### 9.3. One Request Can Update Multiple Rows

Creating an order typically creates an order record along with multiple line-item rows. In a design using a single database, the application may need a transaction so related changes are committed consistently.

Clients should not have to call "create `orders` row" followed by "create `order_lines` row" just to mirror storage statements. The API interface should provide order creation in the chosen business sense.

If an operation spans multiple systems or involves asynchronous processing, separate consistency mechanisms and processing statuses must be designed. Modeling something as a resource does not automatically solve those problems.

## 10. What Happens When Returning Entities Directly?

### 10.1. Coupling That Can Arise

Returning a storage-mapped object directly can lead to:

| Issue | Example |
|---|---|
| Out-of-contract data exposure | Internal notes appear after adding a getter or attribute |
| Coupling to relationship structure | Clients must understand object nesting driven by ORM links |
| Cyclic object graphs | Order contains customer, customer in turn contains order list |
| Unexpected data loading | Serialization may trigger extra relationship fetches depending on config |
| Storage lifecycle errors | Unloaded relationships may fail to read at response-building time |
| Unintended API changes | Renaming or splitting an entity attribute alters the JSON output |

Concrete consequences depend on the framework, configuration, and design. Not every entity causes every issue above, but these are reasons to explicitly control the representation boundary.

### 10.2. Serialization Annotations Do Not Replace Whole Design

You can configure annotations to ignore a field or break an object cycle. Those measures solve specific technical issues, but they do not answer questions like:

- Does the client need this field?
- Is the caller permitted to see it?
- Does the field's meaning remain stable if storage changes?
- Does what clients are allowed to send differ from what the server is allowed to return?

Designing DTOs and mappings is one way to make those decisions explicit. They must serve the contract, not exist merely to add another layer of classes.

### 10.3. A Resource Does Not Require Exposing Full CRUD

Having an order resource does not mean the API must allow clients to arbitrarily create, edit every field, and physically delete every record.

Some states can only change through business workflows. A report may be read-only. Supported methods must be published in alignment with HTTP semantics and the resource's actual capabilities.

Just because a database supports `UPDATE` or `DELETE` does not automatically grant API callers permission to perform the corresponding operations.

## 11. Approach When Designing a New Resource

### 11.1. Start from Usability

Suppose the requirement is "customers can view orders and staff can process orders". Identify the resources, caller roles, and required data before deciding the response shape.

Then cross-reference the domain and storage models to determine how to provide the right data, instead of turning the database schema into the default API design.

### 11.2. Describe the Contract at the Boundary

For each interaction, define:

1. URI and public identifier.
2. Supported HTTP methods.
3. Media types, schemas, and the meaning of request and response data.
4. Access permissions and business preconditions.
5. Status codes, error structure, and relevant headers.
6. Compatibility rules when internal models change.

OpenAPI can capture the HTTP contract and schemas. Rules such as "unit price is the price locked at order time" must also be expressed in data descriptions, not just in field names.

### 11.3. Test for Independent Changeability

Test hypotheticals when reviewing the design:

- If `state_code` changes in the database, can public status names and meanings still be preserved?
- If one table is split into two, must clients change how they read JSON?
- If storage technology changes, do URIs and public identifiers still make sense?
- If a sensitive internal field is added, does it automatically appear in responses?
- If a client sends extra fields outside its authority, does the server block modifying that data?

These questions help identify the contract's degree of coupling. They do not require API models and storage models to differ in every detail; they help you know which parts are intentionally shared.

## 12. Practice Exercise

### 12.1. From a Learning Database to API Resources

A system has these tables:

```text
students
courses
student_course
  student_id
  course_id
  enrolled_at
  status
  final_score
sync_offsets
```

Clients need to view courses, enroll in courses, and track enrollment status. `sync_offsets` only helps an internal process remember synchronization positions.

Propose resources and explain why every table does not need to be copied into an endpoint.

### 12.2. Design Hints

| Need | Potentially suitable resource | Reason |
|---|---|---|
| View a course | `/courses/{courseId}` | Courses are directly meaningful to learners |
| Create enrollment | `POST /enrollments` | Enrollment has its own data and lifecycle |
| View enrollment status | `/enrollments/{enrollmentId}` | Avoids forcing clients to act directly on table join keys |
| Track internal sync position | Does not necessarily need a public endpoint | This is an implementation need, not a stated client need |

The API needs to choose how to identify an enrollment. A public code can be added or another suitable identification scheme used; the fact that the current table only has two join keys does not uniquely dictate what the URI must look like.

Learners must also not be allowed to submit `final_score` to decide their own grades. The enrollment-creation contract and result-update contract must reflect proper permissions and business responsibilities.

### 12.3. Self-Explaining a Response

Using the order representation in this lesson, point out which data comes from multiple storage rows, which data was translated from internal codes to public semantics, and which internal data was kept out of the response. Then explain why changing a Java class does not necessarily constitute changing an API resource.

Resources define what clients can interact with; database tables organize storage; Java objects organize data and behavior inside the program. Clear mapping between the three perspectives ensures the API contract reflects usage needs and business rules while internal structures can evolve in a controlled way.

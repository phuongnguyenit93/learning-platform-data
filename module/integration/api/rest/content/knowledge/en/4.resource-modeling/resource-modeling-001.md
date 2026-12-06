# Identifying Resources from Business Concepts

## Lesson Objectives

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, this lesson walks through how to move from business requirements to a resource model that is meaningful to API consumers.

After this lesson, you should be able to:

- Identify candidate resources from concrete usage scenarios.
- Distinguish resources from database tables, attributes, relationships, and operations.
- Define the identity, lifecycle, access permissions, and boundaries of a resource.
- Choose data representations without coupling clients to storage structures.
- Map the initial model to URIs and HTTP interactions sufficiently to validate the design.
- Recognize the business logic that must still be protected on the server when implementing with Java/Spring or equivalent technologies.

The running example is a sales system with products, shopping carts, orders, and payments. The goal is not to design a complete e-commerce platform, but to practice making and explaining resource modeling decisions.

## 1. Resources Start from Meaning, Not from Paths

In REST, a **resource** is an identifiable concept that can be interacted with through representations. It can be a business object, a collection, a computed result, or a job that needs to be tracked.

Examples:

- A specific product.
- A specific order.
- The collection of orders a user is permitted to view.
- The stock availability of a product at a warehouse.
- An in-progress report export job.

A resource does not have to be a physical object, nor does it have to correspond to a single row in a database.

For an order:

~~~text
Business concept: an order recorded by the system
Public identifier: ord_204
Illustrative URI: /orders/ord_204
Representation: data the API allows callers to view
Storage: may span multiple tables or internal structures
~~~

Do not start by asking "what should this URL be?". First clarify what objects exist in the domain, what users need to do with them, and what rules must hold true.

### 2.1. Distinguishing Identity, State, and Representation

| Concept | Question | Order example |
|---|---|---|
| Identity | Which object is this, and is it the same object referred to earlier? | Order `ord_204` |
| State | What values and conditions does the object currently hold? | Pending payment, total 250,000 VND |
| Representation | In what form is the caller allowed to exchange data describing the object? | JSON containing ID, status, line items, and total |

An order remains the same order when transitioning from pending payment to confirmed. There is no need to issue a new identifier simply because its state changes.

Conversely, two orders with the same products and the same total can still be two distinct objects.

A resource can also have multiple representations: a summary for a list, a detailed view for the buyer, or a representation in a different media type. A representation is not a mandatory copy of all data stored on the server.

## 3. Starting from Usage Scenarios

Suppose the initial requirement is:

> Buyers browse products, add items to a cart, change quantities, and place an order. When placing an order, the system locks in the price at checkout time, records shipping details, and calculates the total amount. Buyers can track their orders. The system tracks each payment attempt and only allows order cancellation when business conditions are met.

Do not immediately create an endpoint for every verb. First, break the requirement down into scenarios and questions.

| Scenario | What needs to be understood |
|---|---|
| Browse products | Which product descriptions, prices, or stock status do clients need? |
| Add to cart | Does a cart have an identity and persist across multiple requests? |
| Change quantity | How is a cart line item identified, and what quantities are valid? |
| Place order | When is an order considered to exist, and which data is finalized? |
| Track order | Which orders can the caller view, and which statuses must be exposed? |
| Pay | Can there be multiple attempts for one order, and does each attempt need lookup? |
| Cancel order | Is this an order state transition or a request with its own workflow and history? |

The answers can change the model. For instance, if the system must reconcile multiple payment attempts for the same order, "payment" can hardly be represented adequately by a single `paid` boolean field.

### 3.1. Nouns Are Candidates, Not Conclusions

From the requirement, we can extract candidate nouns:

~~~text
buyer
product
cart
cart line item
quantity
order
price
address
total amount
payment
cancellation request
~~~

Not every noun has to become a separate endpoint.

- Quantity is typically an attribute of a line item.
- Total amount is typically a value computed according to the contract.
- Address may be a snapshot value stored inside the order.
- Payment may be a separate resource if it has an identity and lifecycle that need tracking.

This list is an input for analysis, not a list of controllers to build.

### 3.2. Verbs Help Uncover Responsibilities and State Transitions

Verbs such as "place", "confirm", "pay", and "cancel" prompt you to ask:

- Which object changes?
- Which result needs to be identified?
- Are there preconditions before execution?
- Are there side effects on other systems?
- Does the client need to track progress or history?

For example, "place order" may create an order resource. "Export report" may create an export job if the result needs to be tracked later.

Simply renaming `cancelOrder` to the noun `cancellation` without answering the questions above does not constitute complete modeling.

## 4. Question Checklist for Evaluating a Resource Candidate

For each candidate, ask:

1. **Meaning:** What are the user or the system talking about?
2. **Identity:** Does it need to be distinguished from other objects of the same kind?
3. **Lifecycle:** How is it created, changed, and ended?
4. **Interactions:** Is there a need to read, create, or act upon it?
5. **Permissions:** Who can view or perform each operation?
6. **Relationships:** Which objects does it relate to, and whom does it depend on?
7. **Business invariants:** What must always remain true?
8. **Representation:** What data does the client need to receive and send?

This is not a scoring rubric where a candidate must check all eight boxes to qualify as a resource. For example, a computed result set might not have a persisted lifecycle like an order.

The checklist helps uncover missing decisions.

### Example: Order

~~~text
Meaning:
  A purchase commitment recorded by the system.

Identity:
  A stable public ID, e.g., ord_204.

Illustrative lifecycle:
  PENDING_PAYMENT → CONFIRMED → COMPLETED
  PENDING_PAYMENT → CANCELLED

Interactions:
  Create from cart; read details; request cancellation when allowed.

Permissions:
  Buyers can view orders within their scope.
  Staff can perform operations granted by their permissions.

Invariants:
  Line item quantities must be positive.
  Total amount is computed according to system rules.
  Do not confirm an order by accepting an arbitrary status string from the client.
~~~

The lifecycle above is only an assumed contract for the example. A real product may require additional states or different conditions.

## 5. Distinguishing Resources, Values, Relationships, and Operations

### 5.1. Values Do Not Necessarily Need Separate Identities

A monetary amount can be represented as:

~~~json
{
  "amount": 250000,
  "currency": "VND"
}
~~~

In the example, the contract specifies `amount` as an integer amount in VND. Other currencies, calculations, and rounding rules must be defined separately.

If the client only needs to know the order total, there is no default reason to create:

~~~text
/money-values/887
~~~

Here, the monetary amount is a value belonging to the order, not an object with an independent lifecycle that needs to be exposed.

Similarly, display names, quantities, and a snapshot address can be values within a representation.

### 5.2. The Same Concept Can Be Modeled Differently Based on Needs

A shipping address in a buyer's address book can be a resource with an ID for updating and selecting.

An address recorded on an order typically needs to preserve its historical meaning at checkout time. If the buyer edits their address book, old orders should not automatically switch to the new address unless the domain intentionally allows it.

Both can exist simultaneously:

- An address resource in the address book.
- An address snapshot value inside the order.

Similarly:

- A product's current price can be an attribute.
- A time-bound price list can be a resource.
- A price quote with a code, expiration, and acceptance step can be a separate resource.

The decision comes from identification and interaction needs, not from the name of the data.

### 5.3. A Relationship Is Not Automatically a New Resource

For example, an order relates to a buyer:

~~~json
{
  "id": "ord_204",
  "customerId": "cus_15"
}
~~~

The API can represent relationships via IDs, links, or embedded data according to the contract.

It is not necessary to create a separate endpoint for every foreign key. However, if a relationship has its own attributes and lifecycle, it may warrant explicit modeling.

For instance, "group membership" can carry a role, join date, and status. When that information needs to be managed, membership can be a resource rather than just a pair of IDs.

### 5.4. Business Operations Do Not Mandatory Create a New Data Row

REST does not require turning every verb into a table or permanently storing every request.

If a cancellation request is simply an order state transition, the design can implement it under a contract suited to the order resource.

If a cancellation request needs a reason, approval, handler, and its own status, a cancellation resource can express the problem better.

What matters is that the server has a clear way to handle it and preserves HTTP semantics, not the number of nouns in the URL.

## 6. From Candidates to an Initial Model

Within the sales scope outlined above, an initial choice might be:

| Concept | Modeling decision | Reason |
|---|---|---|
| Product | Resource | Has identity and information for independent lookup |
| Cart | Resource | Needs to hold contents across multiple requests and has a lifecycle |
| Cart line item | Component that can have a sub-URI | Needs specific line identification to change quantity or remove from cart |
| Quantity | Attribute | A value on a line item; does not need an independent lifecycle |
| Order | Resource | Has identity, state, permissions, and business history |
| Order line item | Component of order in initial design | Needs to hold snapshot; no need for independent manipulation yet |
| Total amount | Computed value | Not accepted arbitrarily from the client as the final result |
| Payment | Separate resource | Can have multiple attempts, states, and reconciliation needs |
| Cancellation request | Not separated by default | Only separated when independent tracking and management are needed |
| Inventory | Concept requiring scoped analysis | Not identical to product; may depend on warehouse and variants |

This is an intentional model for the example, not a mandatory formula for every system.

### 6.1. Product and Inventory Are Not the Same Thing

A product can still exist in the catalog even when currently out of stock.

The same product can have:

- Multiple variants.
- Different quantities across warehouses.
- Stock already reserved for orders being processed.
- Pre-order policies or purchase limits.

Collapsing all of this into a single `available` boolean without definition makes it hard for clients to understand what `true` actually guarantees.

You can provide an availability representation suited for buyers while keeping the detailed inventory model for administrative scope. Not every internal resource needs to be exposed in the external API.

### 6.2. Cart and Order Have Different Lifecycles

A cart reflects changing intent. Prices or availability may be rechecked before placing an order.

An order reflects information finalized by the system at a point in time according to the contract. It typically needs to store the price, item name, and shipping details for historical purposes.

If you merely rename a "purchased cart" to an order while still referencing all live data, editing the catalog could inadvertently alter order history.

The resource model must indicate the transition point from mutable selection data to committed data.

## 7. Stable Identifiers and Identification Scope

### 7.1. Distinguishing Public IDs from Storage Locations

A public ID can be a number, UUID, or formatted string. There is no requirement that it match the database primary key.

Things to determine:

- Is the ID stable throughout the resource's lifecycle?
- Is it unique within the required scope?
- Can it be used for long-term references according to the contract?
- Are clients allowed to infer internal structure from the ID?
- When the resource expires or is deleted, how will requests be handled?

There is no need to invent a complex ID scheme solely to obscure storage details. However, you should also avoid accidentally turning an implementation detail that can change into a permanent contract.

### 7.2. Names, Slugs, and Display Codes May Serve Different Roles

Example of a product:

~~~json
{
  "id": "prd_7",
  "slug": "binh-giu-nhiet-500ml",
  "displayName": "Bình giữ nhiệt 500 ml"
}
~~~

A name or slug can change when content is updated. If they are used as identifiers in URIs, the API needs a corresponding policy for renaming and old references.

An order can also have a public technical ID and a display code for staff. Do not assume these two values are always the same thing.

### 7.3. Sub-resources Can Have Parent-Scoped Identifiers

A cart line item can be identified by:

~~~text
/carts/cart_91/items/line_1
~~~

`line_1` can be unique only within cart `cart_91`. There is no need to issue a globally unique ID if the domain does not require it.

When accessed, the server must still verify that the line actually belongs to the specified cart and that the caller has permission on that cart.

### 7.4. IDs Do Not Replace Authorization

Knowing a URI does not mean the caller is permitted to read the resource.

Unpredictable IDs can reduce guessability, but they do not replace checking ownership, organizational scope, or business permissions.

Similarly, do not accept a client-sent `customerId` and blindly create orders for any customer. You must identify the actor and verify the actor's permissions in that scenario.

## 8. Resource Boundaries and Ownership Relationships

An important question is: which components can be managed independently, and which must be kept consistent alongside the parent object?

Example:

~~~text
Cart
  └── Cart line items

Order
  ├── Snapshot line items
  ├── Snapshot shipping details
  └── Finalized total amount

Payment
  └── Order reference
~~~

In this model:

- Cart line items depend on the cart.
- Order line items should not be arbitrarily edited once the order is finalized.
- Payments may need to be looked up and reconciled separately.
- An order may relate to multiple payment attempts, not just a single `paid` flag.

### 8.1. Representation Boundaries Differ from Transaction Boundaries

A response may embed information from multiple sources for client convenience. That does not automatically create an atomic transaction across all sources.

Conversely, an order-creation operation may need to write to multiple tables in a single transaction even though the API exposes only one public resource creation.

Do not assume:

~~~text
1 resource = 1 table = 1 Java entity = 1 transaction = 1 service
~~~

These boundaries serve different purposes and must be designed separately.

### 8.2. Avoid Nesting Just to Mirror Every Relationship

A very deep path such as:

~~~text
/customers/cus_15/carts/cart_91/orders/ord_204/payments/pay_81
~~~

can couple clients to an unnecessary chain of relationships.

If orders and payments have identifiers suitable for independent access, consider:

~~~text
/orders/ord_204
/payments/pay_81
~~~

Relationships are still expressed in representations or related collection endpoints.

Conversely, a sub-URI like `/carts/cart_91/items/line_1` can clarify the scope of a dependent component. There is no rule that all sub-URIs are wrong or that every resource must live at the root.

## 9. Choosing Representations by Contract, Not by Storage Entity

Suppose the client creates an order from an existing cart:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "cartId": "cart_91"
}
~~~

The server obtains caller information from the appropriate authentication mechanism, checks permissions on the cart, validates data, and computes values according to business rules.

The response might be:

~~~http
HTTP/1.1 201 Created
Location: /orders/ord_204
Content-Type: application/json

{
  "id": "ord_204",
  "status": "PENDING_PAYMENT",
  "items": [
    {
      "productId": "prd_7",
      "productName": "Bình giữ nhiệt",
      "quantity": 2,
      "unitPrice": {
        "amount": 125000,
        "currency": "VND"
      }
    }
  ],
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
~~~

The example omits taxes, fees, and discounts to focus on the model.

Key decisions:

- The client sends the intent to create from a cart, rather than setting the final total itself.
- The initial status is determined by the server per the contract.
- Order line items preserve the finalized name and price while still being able to reference the original product.
- The request body is not a copy of the response body.
- Internal fields not needed by the client are kept out of the contract.

### 9.1. Do Not Let Clients Edit Every Visible Field

Just because a field appears in a response does not mean the client is allowed to write to that field.

For example, allowing:

~~~json
{
  "status": "CONFIRMED",
  "total": {
    "amount": 1,
    "currency": "VND"
  }
}
~~~

to pass straight into the order entity bypasses critical checks if the server does not control it.

You must distinguish:

- Input data the client is authorized to request.
- Server-computed values.
- Derived states or states that only transition via validated operations.
- Fields reserved for users with special permissions.

### 9.2. A Contract Needs More Than Field Names

For each field, define its type, requiredness, value domain, units, and the meaning of absence/null.

For operations, define preconditions, outcomes, errors, and permitted side effects.

OpenAPI can describe many parts of the HTTP contract and schemas. However, modeling resources accurately still requires business decisions; merely generating schemas from entities does not make those decisions for you.

## 10. Initial Mapping to HTTP Interactions

Once resources are understood, you can sketch:

| Need | Illustrative interaction | Meaning |
|---|---|---|
| View product list | `GET /products` | Read a resource collection subject to permissions and filters |
| View a product | `GET /products/prd_7` | Read the product's representation |
| View cart | `GET /carts/cart_91` | Read the current cart state |
| Add line to cart | `POST /carts/cart_91/items` | Ask the line collection to process new item data |
| Set line quantity | `PATCH /carts/cart_91/items/line_1` | Modify according to a published patch format and rules |
| Remove line from cart | `DELETE /carts/cart_91/items/line_1` | Delete the component per the contract |
| Create order from cart | `POST /orders` | Create an order resource |
| Track order | `GET /orders/ord_204` | Read allowed status and information |
| Track payment attempt | `GET /payments/pay_81` | Read a specific payment attempt |

This table does not define the entire API. For example, whether adding a product already in the cart merges quantities or creates a new line must be defined separately.

Likewise, writing "PATCH" is not enough to know what the request body means. The API must publish the change contract and how invalid values are handled.

### 10.1. Methods and Status Codes Help Validate the Model

If a read operation using `GET` creates an order, that is a sign read intent is being mixed with write side effects.

If a newly created resource cannot be referenced or tracked even though the business requires it, revisit its identity and representation.

Some illustrative outcomes:

- Order created successfully: `201 Created`.
- Order read successfully: `200 OK`.
- Resource not found per published policy: `404 Not Found`.
- Cart is no longer in a placeable state: `409 Conflict` can be used per the contract.
- Invalid request data: choose appropriate error codes and a consistent error structure.

Do not use a status code table as a substitute for business analysis. Understand the specific cause before choosing a code.

### 10.2. Models Do Not Automatically Guarantee Retry and Concurrency Safety

Two requests to create an order from the same cart may arrive closely together. A client may also retry after a timeout.

You must decide:

- How many orders can be created from one cart in this scenario?
- What rule prevents duplicate creation?
- Is there an idempotency mechanism for order-creation attempts?
- At what point are prices and inventory checked?
- If the cart is modified concurrently, which request is accepted?

These must be implemented on the server. Picking the right noun `orders` does not solve these issues by itself.

## 11. Resources Do Not Have to Be Long-Lived Stored Records

Beyond business objects with history, an API can also represent:

- Search results identified by a URI and parameters.
- Availability computed from current data.
- An aggregation tailored for a UI screen.
- A report export job with a result retention period.

For example, if exporting order history takes a long time and clients need to track it:

~~~text
POST /order-export-jobs
GET  /order-export-jobs/job_81
~~~

The job resource might have states `QUEUED`, `RUNNING`, `SUCCEEDED`, or `FAILED` according to the contract.

There is no need to assume every job is kept forever. However, you must publish its retention period, how to retrieve the result, and behavior once the resource has expired.

Conversely, if a simple calculation returns immediately and needs no tracking, do not create a job just to have another resource.

## 12. Relating to Java/Spring: DTOs Express Public Decisions

An illustrative set of DTOs in Java with `record` support:

~~~java
import java.util.List;

public final class OrderContracts {

    private OrderContracts() {
    }

    public record CreateOrderRequest(String cartId) {
    }

    public record MoneyView(long amount, String currency) {
    }

    public record OrderItemView(
        String productId,
        String productName,
        int quantity,
        MoneyView unitPrice
    ) {
    }

    public record OrderView(
        String id,
        String status,
        List<OrderItemView> items,
        MoneyView total
    ) {
    }
}
~~~

This set of DTOs shows that the create-order request contains only the data needed to express creation intent, while the response carries information determined by the server.

DTOs do not implement validation, pricing calculation, authorization, transactions, or idempotency. Those responsibilities still belong in the appropriate components.

In a Spring application:

- Controllers receive requests and map HTTP interactions.
- The business layer enforces rules for creating and modifying resources.
- The persistence layer stores data in an appropriate structure.
- Mapping components build public representations.
- Configuration and tests verify that responses match the contract.

Do not return persistence entities directly just because they already have getters. Doing so can expose internal fields, unnecessary relationships, or cause database changes to break clients directly.

Conversely, do not create a class for every noun just to make the model look complete. Class count is not a measure of resource model quality.

## 13. Exercise: Document Decisions Instead of Just Drawing Endpoints

For the sales requirements at the beginning of the lesson, build a design table for three objects: cart, order, and payment.

| What to document | Guiding questions |
|---|---|
| Business meaning | What does the object represent and who uses it? |
| Identity | Which value is used, and within what scope is it stable? |
| Lifecycle | What states and transition conditions exist? |
| Components | Which parts are embedded, and which have separate identity or access? |
| Relationships | Which other resources does it relate to? |
| Permissions | Who can read, create, and perform each operation? |
| Request/response | What does the client send, and what does the server decide? |
| Invariants | What must be protected under concurrent requests? |

Then validate the model against these scenarios:

1. A product changes its name after an order has been created.
2. The buyer edits an address in their address book.
3. A checkout request is submitted twice for the same cart.
4. The first payment attempt fails and the buyer retries.
5. Another person learns the order ID.
6. A staff member tries to modify the total amount via a direct request.
7. A report exports slowly and needs tracking.

A good model should explain which data changes, which data is preserved, which resources are created, and which permissions must be checked in each scenario.

You do not need to design every endpoint before answering. These questions may reveal that the initial model needs adjustment.

## 14. Common Mistakes

| Mistake | Consequence |
|---|---|
| One endpoint per table returning raw columns | Public contract depends on storage structure |
| Every noun becomes an independent resource | Overly fragmented API; clients need unnecessary round trips |
| Every verb becomes a URL without finding the affected object | Inconsistent interface and obscured lifecycle |
| Every response field can be written back to the entity | Clients can tamper with state or server-determined values |
| Using live data instead of historical snapshots | Old orders change meaning when catalog or profile changes |
| Using hard-to-guess IDs instead of authorization | Anyone knowing the ID can gain unauthorized access |
| Treating a composite response as a multi-source transaction | Making consistency promises the system does not guarantee |
| Forcing every operation into CRUD | Missing business rules and state transitions |
| Naming URIs and considering the model finished | Missing permissions, contracts, errors, retries, and concurrency conditions |

Valid choices can differ between two systems in the same business domain. What must be maintained is clarity of meaning, responsibility, and contract.

## 15. Self-Check

### Questions

1. Must a resource correspond to one table or one Java entity?
2. Why is "total amount" usually an order value rather than a resource with its own ID?
3. When is an address or price quote worth identifying as a separate resource?
4. Why distinguish a cart from an order even though both contain product line items?
5. Should changing a product's price automatically change the price in a finalized order?
6. Must a cart line item have a globally unique ID across the entire system?
7. Does seeing a `status` field in a response mean the client can PATCH any value into it?
8. If an order URI is hard to guess, can permission checks be skipped?
9. Does a failed payment attempt followed by a retry always only need a `paid` boolean?
10. Does a proper resource model automatically prevent duplicate orders on retry?

### Suggested Answers

1. No. A resource is a public concept for interaction; storage structures and classes are separate implementation decisions.
2. Because in this scenario it is a value computed by order rules, with no need for independent identification and lifecycle management.
3. When it requires its own identity, lookup, update, selection, or lifecycle tracking; meanwhile, a snapshot value can still be used inside another resource.
4. Because a cart reflects mutable intent, while an order reflects information recorded by the system under a different contract and lifecycle.
5. In the illustrative model, no. Prices in an order preserve their meaning at finalization time; changing historical data must follow separate rules if permitted.
6. No. It can be unique only within the cart's scope, provided the URI and relationship checks identify the right line.
7. No. Readable fields and writable fields have different permissions, rules, and conditions.
8. No. IDs do not replace authentication or authorization on a resource.
9. No. If each attempt needs tracking and reconciliation, appropriate detailed information should be modeled instead of keeping only a flag.
10. No. Proper business rules, concurrency control, and idempotency mechanisms are required.

Before finalizing a set of URIs, be able to explain **what the resource represents, how it is identified, what lifecycle it follows, and who can interact with it**. Those decisions form the foundation for clear HTTP design and data contracts in subsequent lessons.

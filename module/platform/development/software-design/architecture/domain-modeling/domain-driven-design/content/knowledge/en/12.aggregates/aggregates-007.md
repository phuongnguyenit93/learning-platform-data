# Distinguishing Object Relationships, Data Relationships, and Lifecycle Ownership

When modeling a business domain with Domain-Driven Design (DDD), we frequently encounter many relationships: an Order has multiple OrderLines, a Customer creates multiple Orders, an Order references Products, and a Shipment is created to deliver an Order. These relationships can appear simultaneously in source code, databases, and business processes, yet they do not share the same meaning.

Three questions must be distinguished:

1. **Object relationships:** how do business objects know about, use, or link to one another in the model?
2. **Data relationships:** how is data stored, referenced, joined, and queried?
3. **Lifecycle ownership:** which component is responsible for creating, modifying, and ending an object's lifecycle?

If these three aspects are conflated, development teams easily design Aggregates around table schemas, create overly tight object coupling, or grant state-mutation authority to the wrong component. A foreign-key relationship does not automatically mean one object owns another. Nor does referencing an object mean it belongs to the same Aggregate. Two objects being stored in the same table or technical transaction does not prove they share a business lifecycle either.

This article uses an e-commerce example to distinguish the three aspects, then shows how to apply them when designing Aggregates, repositories, and persistence models.

## 1. Three Frequently Confused Concepts

### 1.1. Object Relationships: What Does the Business Model Say?

Object relationships describe how business concepts relate to one another. They answer questions such as:

- Which Customer created the Order?
- Which order lines compose the Order?
- Which product was purchased as recorded by the OrderLine?
- Which order does the Shipment deliver?
- Which payment obligation was the Payment made for?

Relationships can carry various meanings: referencing, containing, using, originating from, being responsible for, or depending on. Relationship names should express business meaning rather than merely describing data structure.

For example, saying "Order has Customer" is not clear enough. It can be stated more accurately: "Order records the identifier of the customer who placed the order." That phrasing does not imply Order contains the entire Customer object or has authority to edit the customer profile.

### 1.2. Data Relationships: How Is Information Stored?

Data relationships describe how information is organized and linked in a storage system or read model. They are commonly expressed using:

- Primary keys and foreign keys.
- Identifier reference columns.
- One-to-one, one-to-many, or many-to-many relationships.
- Join tables.
- Joins, projections, and aggregate queries.
- Data copies or point-in-time snapshots.

For example, the orders table has a customer_id column to query the customer who placed the order. That expresses a data relationship. It does not decide whether Order can edit Customer's email or whether Customer has the right to cancel Order.

### 1.3. Lifecycle Ownership: Who Is Responsible for the Object?

Lifecycle ownership is the business responsibility for creating, modifying, transitioning states, and ending an object. Determine:

- Who is permitted to create the object?
- Who decides whether a change is valid?
- Which invariants must be protected?
- Who manages state transitions?
- When the parent object ends, must related objects end with it?
- Can it exist independently after another object is deleted or closed?

For example, Order owns the lifecycle of its order lines: while the order is in Draft status, Order can allow adding or removing OrderLines; once placed, editing lines is restricted by policy. Customer can create many Orders, yet Customer does not own the lifecycle of each Order. A placed order continues to exist even if the customer profile is later deactivated.

### 1.4. Comparing the Three Perspectives

| Perspective | Key Question | Common Signs | Order–Customer Example |
|---|---|---|---|
| Object relationship | How do business concepts relate? | Reference, contain, use, depend | An Order is placed by a Customer |
| Data relationship | How is information stored and joined? | FK, join, link table, snapshot | orders.customer_id references customer |
| Lifecycle ownership | Who manages creation, editing, and termination? | Mutation authority, invariants, state transitions | Ordering manages Order; Customer manages its own profile |

A good design needs consistent answers across all three, without requiring them to take the same shape. The object model may use an ID instead of a direct reference. The database may use a foreign key. Lifecycle ownership can still belong to a separate Aggregate.

## 2. Object Relationships Do Not Imply Ownership

In modeling languages, a relationship may simply indicate that two objects are connected. That relationship does not automatically grant lifecycle control.

### 2.1. Association: Two Objects Are Related

An association is a link between objects. Examples:

- Customer places Order.
- Order references the purchased Product.
- Payment relates to Order.
- Shipment fulfills Order.

Associations can be unidirectional or bidirectional in a model. Choosing reference direction should be based on usage and model boundaries.

If Order only needs CustomerId to record the buyer, Order does not need a full object reference to Customer. Likewise, Customer does not need to hold a list of all Orders as a domain collection just to represent that the customer has made purchases.

### 2.2. Composition: A Part Whose Lifecycle Depends on the Whole

Composition usually expresses a whole–part relationship with lifecycle dependency. In the order example, OrderLine typically makes sense only as a line of a specific Order:

- An order line is created while constructing the order.
- An order line is added, edited, or removed through Order when policy allows.
- An order line is not managed as an independent purchase transaction outside Order.
- When an order is archived or closed per policy, its lines remain part of the order record.

In a DDD model, this can be a child Entity or Value Object inside the Order Aggregate. Composition signals lifecycle dependency, though Aggregate decisions must also weigh invariants and consistency boundaries.

### 2.3. Aggregation: Weaker Lifecycle Coupling

In some modeling styles, aggregation expresses a "has" relationship where parts can still exist independently. For example, a Customer can relate to multiple Orders, yet each Order has its own lifecycle. Customer can be deactivated while older Orders still need to be retained for reconciliation or auditing.

Do not apply the terms aggregation or composition merely because an object holds a collection of another object. Verify the actual lifecycle semantics.

UML notation for association, aggregation, or composition does not automatically define DDD Aggregate boundaries either. An Aggregate must also protect invariants that need to stay consistent together and designate an Aggregate Root as its entry point. A composition relationship can be a clue worth examining, but it does not replace analyzing business rules.

### 2.4. Example Relationships in the Sales Domain

```mermaid
classDiagram
    class Customer {
        CustomerId id
        EmailAddress email
    }
    class Order {
        OrderId id
        CustomerId customerId
        OrderStatus status
    }
    class OrderLine {
        ProductId productId
        int quantity
        Money unitPrice
    }
    class Product {
        ProductId id
        ProductName name
    }
    class Shipment {
        ShipmentId id
        ShipmentStatus status
    }

    Customer "1" --> "0..*" Order : places
    Order "1" *-- "1..*" OrderLine : contains
    OrderLine --> Product : records product
    Order "1" --> "0..*" Shipment : delivered via
```

The diagram shows different kinds of links. Order contains OrderLines. Order relates to Customer and Shipment. OrderLine records the purchased Product. However, this class diagram does not yet fully show who owns each object's lifecycle or whether they belong inside the same Aggregate.

## 3. Data Relationships Do Not Dictate the Domain Model

Relational databases commonly represent relationships using foreign keys. ORMs can turn foreign keys into object references or collections. Those conveniences serve storage and data access, but do not replace business modeling decisions.

### 3.1. Foreign Keys Only Enforce a Data Relationship

Example schema:

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id)
        REFERENCES orders(id)
);
```

This schema states:

- An Order references a Customer through customer_id.
- An OrderLine references an Order through order_id.
- The database can enforce referential integrity.

Yet the schema does not say that Customer is allowed to edit Order, that Order can update Customer's profile, or that OrderLine must be managed by a separate repository. Those are decisions of the domain model and business policy.

### 3.2. One-to-Many in the Database Is Not Necessarily a Domain Collection

ORMs often let you write:

```java
class Customer {
    @OneToMany(mappedBy = "customer")
    private List<OrderEntity> orders;
}
```

This mapping can be convenient for some queries, but pulling the relationship verbatim into the domain can force Customer to load a huge list of orders just to read a customer profile. It also easily creates the impression that Customer owns the lifecycle of every Order.

In the domain, Customer may only need its own information. When order history is needed, a query service can query by CustomerId:

```java
public interface OrderQueries {
    List<OrderSummary> findRecentOrders(
        CustomerId customerId,
        int limit
    );
}
```

This keeps responsibilities clear: Customer is a business model; order history is a query need that can be served by a read model.

### 3.3. Joins Do Not Imply One Aggregate

A report might join Customer, Order, Payment, and Shipment to display the full purchase status. Being able to join data does not mean those four objects belong in one Aggregate.

An Aggregate is defined by invariants and business consistency needs. Queries can combine multiple Aggregates or multiple Bounded Contexts, typically via read models or projections. Do not expand an Aggregate just so a screen can read data via a single object graph.

### 3.4. ORM Cascades Are Not Business Ownership

Options such as CascadeType.PERSIST, CascadeType.REMOVE, or orphanRemoval control how an ORM propagates save and delete operations. They do not themselves define lifecycle relationships in the domain.

For example, configuring cascade delete from Customer to Order could wipe out order history when deleting a customer profile. That may violate document-retention and audit requirements. Conversely, removing an OrderLine when dropping a line from Order can be appropriate if the line exists solely as part of an unfinalized order.

Decide lifecycle ownership from business rules first, then configure cascades accordingly. For historical or business data that must be retained, physical deletion usually needs to be replaced by deactivation, archiving, or a retention policy.

## 4. Lifecycle Ownership in DDD

In DDD, an Aggregate is a business consistency boundary. The Aggregate Root is the external entry point responsible for protecting the Aggregate's invariants. This is a key mechanism for establishing object mutation authority.

### 4.1. The Aggregate Root Controls Objects Inside the Aggregate

For example, Order can contain OrderLines. Callers interact with Order through behaviors:

- addLine(...)
- changeQuantity(...)
- removeLine(...)
- place()

Order checks state and invariants before accepting a change. Callers should not grab an OrderLine and edit it directly while bypassing Order.

```java
public class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(OrderLine line) {
        ensureDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void changeQuantity(
            ProductId productId,
            int newQuantity) {
        ensureDraft();

        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        OrderLine line = findLine(productId);
        line.changeQuantity(newQuantity);
    }

    public void place() {
        ensureDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        status = OrderStatus.PLACED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be changed"
            );
        }
    }

    private OrderLine findLine(ProductId productId) {
        return lines.stream()
            .filter(line -> line.productId().equals(productId))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException("Order line not found")
            );
    }
}
```

This snippet illustrates concentrating mutation authority at the Aggregate Root. In a real system, if an order can contain multiple lines with the same ProductId, a LineId must be used to identify the exact line instead of searching by ProductId. Rules for quantities, prices, and statuses must also be completed according to the business.

### 4.2. The Aggregate Root Does Not Own Every Object It References

Order can reference CustomerId, ProductId, PaymentId, or ShipmentId. Referencing does not mean those objects belong inside the Order Aggregate.

A common guideline:

- Inside an Aggregate, objects can be linked directly to protect invariants together.
- Between Aggregates, prefer referencing by identifier.
- To modify another Aggregate, load it and invoke behavior through its Aggregate Root.
- If a workflow must coordinate multiple Aggregates, an Application Service or Process Manager coordinates via appropriate contracts.

This bounds the object graph, reduces update contention, and clarifies where decision authority lives.

### 4.3. Lifecycle Ownership Differs from Ownership of Referenced Data

Order can store customerId to know who placed the order. Customer is responsible for the customer profile. Ordering is responsible for the order. Deactivating a Customer does not automatically terminate an Order.

Similarly, OrderLine can store productId along with snapshots of name and price. Product Catalog is responsible for current product details; Ordering is responsible for the transaction record that occurred. If the name or price in Catalog changes, older orders do not necessarily change along with it.

This is a critical distinction: an object can **reference** a concept without **owning** its lifecycle.

### 4.4. Business Control Does Not Equal Physical Deletion Authority

When we say the Aggregate Root controls objects inside the Aggregate, we mean business changes must go through the Root so invariants are protected. It does not mean every storage, archival, or physical deletion operation must be executed by the Root itself.

For example, Order can decide whether an OrderLine may be added or removed while the order is Draft. After the order is placed, record-retention policies may require retaining order lines for years. A data-archival job may move old orders to cold storage under a retention policy; that technical operation does not alter the fact that Ordering owns the business rules of Order.

Therefore, when defining ownership, distinguish three responsibilities: who decides valid business behavior, who maintains authoritative data, and which component performs archival or physical deletion. These can sit in different layers or processes, provided contracts and authority are clear.

## 5. Analyzing Typical Relationships in an E-Commerce System

### 5.1. Customer and Order

A Customer creates many Orders, yet each Order has its own lifecycle.

| Aspect | Appropriate Design |
|---|---|
| Object relationship | Order records the buyer's CustomerId |
| Data relationship | orders.customer_id references customers.id |
| Lifecycle ownership | Customer manages customer profiles; Ordering manages Orders |
| Change | Changing Customer's email does not rewrite snapshots on placed orders |
| Query | Order history is queried by CustomerId |

Do not make the Customer Aggregate hold the entire list of Orders merely because of a one-to-many relationship. Orders can be numerous, created frequently, and governed by independent mutation rules.

### 5.2. Order and OrderLine

OrderLine generally depends on Order within the order lifecycle.

| Aspect | Appropriate Design |
|---|---|
| Object relationship | Order contains OrderLines |
| Data relationship | order_lines.order_id references orders.id |
| Lifecycle ownership | Order Root controls adding, editing, and removing lines |
| Change | Line edits allowed only when order status permits |
| Access | Callers modify order lines through Order behaviors |

OrderLine can be a Value Object or a child Entity depending on whether it needs its own identity. Even as a child Entity, it can still belong to the Order Aggregate without a separate repository.

### 5.3. OrderLine and Product

OrderLine relates to the purchased Product, yet usually does not own Product's lifecycle.

| Aspect | Appropriate Design |
|---|---|
| Object relationship | OrderLine records ProductId and required details at purchase time |
| Data relationship | order_lines.product_id can reference the product catalog |
| Lifecycle ownership | Product Catalog manages Product; Ordering manages OrderLine |
| Change | Updating a product description does not rewrite past transaction records |
| Snapshot | Store name, SKU, unit price, or description as required for record-keeping |

You can store an FK to Product for cross-referencing while also storing a snapshot to preserve transaction history. If a product is discontinued, old OrderLines must still retain enough information to explain what was purchased.

### 5.4. Order and Shipment

An Order can be fulfilled through one or more Shipments, especially when split into multiple packages or partial deliveries.

| Aspect | Appropriate Design |
|---|---|
| Object relationship | Shipment fulfills delivery for Order |
| Data relationship | shipments.order_id references Order or stores OrderId |
| Lifecycle ownership | Shipping manages Shipment; Ordering manages business state of Order |
| Change | Shipment updates transit status; Order reflects fulfillment progress per policy |
| Coordination | Events such as ShipmentDispatched or ShipmentDelivered report outcomes |

Order does not need to contain all Shipments as internal Aggregate objects. Shipping needs to manage fulfillment batches independently, potentially receiving many carrier updates. Ordering receives the necessary facts to decide order status.

### 5.5. Order and Payment

An Order can relate to one or more Payment Attempts depending on payment policy. Payment has its own transaction identifier and lifecycle.

| Aspect | Appropriate Design |
|---|---|
| Object relationship | Payment references Order or Order's payment obligation |
| Data relationship | Payment stores orderId or transaction reference |
| Lifecycle ownership | Payment Context manages transactions; Ordering manages Order |
| Change | Payment authorizes, declines, captures, or refunds per its rules |
| Coordination | Ordering reacts to payment outcomes via application workflows or events |

Do not invoke payment.authorize() by directly modifying a Payment object nested inside Order if Payment is a separate Aggregate. The Application can orchestrate commands to Payment Context and receive outcomes via responses or events.

## 6. Relationships Between Aggregates, Repositories, and Databases

These three concepts are related yet serve different purposes.

### 6.1. Repositories Are Typically Defined for Aggregate Roots

A Repository provides a way to load and save an Aggregate as a business unit. Example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

There is no need to create an OrderLineRepository if OrderLine is managed solely inside Order. When the application wants to edit a line, it loads Order, invokes behavior on the Root, and saves Order.

Creating a dedicated repository for a child Entity can allow updates that bypass Aggregate invariants. Only separate when the model and lifecycle genuinely show that the object is an independent Aggregate Root.

### 6.2. An Aggregate Does Not Have to Map 1-to-1 to a Table

One Aggregate can be stored across multiple tables. A single table can also store data serving multiple models or read models. Aggregate boundaries are determined by invariants, not table counts.

For example, Order and OrderLine can live in two relational tables yet still form one Aggregate. Conversely, Customer and Order may live in the same database yet remain two independent Aggregates.

### 6.3. Database Transactions and Business Transactions

A database transaction can update multiple tables at once. However, do not group objects into the same Aggregate merely because the database can perform a single transaction.

An Aggregate usually defines the business consistency boundary to protect within one operation. Cross-Aggregate coordination is typically implemented using application workflows, Domain Events, Integration Events, Process Managers, or Sagas depending on requirements.

For example, placing an order, reserving stock, and authorizing payment may be three operations across three Aggregates or Bounded Contexts. If one step fails, the system may need to release reservations or issue refunds. That is a business workflow with states and compensating actions, not a giant Aggregate.

### 6.4. Avoid Letting the ORM Dictate the Aggregate

If an ORM automatically loads an entire object graph through EAGER relationships or cascades, the application can inadvertently create massive data coupling. Choose data loading strategies based on use cases and Aggregate boundaries.

Practical guidelines:

- Load the Aggregate Root along with components needed to protect invariants.
- Avoid loading massive collections merely because a one-to-many relationship exists in the database.
- Use IDs to reference other Aggregates.
- Use dedicated queries for screens, reports, and searches.
- Configure cascades according to established lifecycle ownership.
- Prevent persistence operations from bypassing the Root's behaviors and rules.

## 7. Process for Determining Relationships and Ownership

When encountering two related concepts, analyze them in the following sequence.

### Step 1: Describe the Relationship with a Business Sentence

Avoid merely writing "A has B." Write sentences with concrete verbs and meaning:

- Order is placed by Customer.
- Order consists of OrderLines.
- OrderLine records the purchased Product.
- Shipment fulfills part or all of an Order.
- Payment settles an Order's payment obligation.

Descriptive sentences help uncover whether a relationship is a reference, a component, or a coordinated workflow.

### Step 2: Identify Each Object's Identity

Ask whether the two objects need to be distinguished independently. If one object changes, is the other still the same entity? Do we need to reference one object across multiple changes?

If both have independent identity and lifecycles, they may be two separate Entities or Aggregates even when closely related.

### Step 3: Determine Who Owns Each Decision

For each change, ask:

- Who decides whether the change is valid?
- Which rules must be checked?
- Which object has enough information to protect the rules?
- Which objects must stay consistent together with the change?

The object responsible for protecting invariants is likely the appropriate Aggregate Root. Do not pick a Root simply because its name looks like a "parent object" in a data diagram.

### Step 4: Check Lifecycle Dependencies

If A ends, must B necessarily end too? Can B be created or managed independently? Does B have value outside its relationship with A?

If B only has meaning inside A, it can be a component of A. If B has an independent lifecycle and responsibility, it may need its own Aggregate.

### Step 5: Design Referencing in the Model

- Use object references inside an Aggregate when invariants must be protected together.
- Use IDs to reference other Aggregates in most cases.
- Use snapshots when point-in-time transaction facts must be preserved.
- Use Domain Events or Integration Events to announce changes across scopes.

There is no rule saying every relationship in a domain must be an ID. What matters is avoiding object graphs that cross consistency boundaries and avoiding exposing direct mutation of internal objects.

### Step 6: Design Data Relationships After Understanding the Model

Choose FKs, link tables, snapshots, indexes, and query patterns to support the model and use cases. Define cascades, soft deletes, and retention based on business lifecycle. Do not let database structure force meaningless relationships onto the domain.

### Step 7: Validate with Change and Exception Scenarios

Test scenarios:

- Customer is deactivated after placing an order.
- Product is discontinued, yet old Orders still need to display.
- Order is cancelled after a Reservation has been created.
- Shipment delivers partially and then fails.
- Payment is refunded after Order has completed.
- An Order has hundreds of lines and multi-batch delivery history.

If the model cannot tell who is responsible or needs to directly mutate data across multiple objects, revisit the boundaries.

## 8. Common Mistakes

**Equating foreign-key relationships with ownership.** orders.customer_id only indicates the order references a customer. It does not grant Customer permission to edit or delete Order.

**Turning every one-to-many relationship into a bidirectional collection.** ORMs may support collections, yet the domain does not need to load all related objects. This easily creates huge object graphs and hard-to-control circular references.

**Bundling every related object into one Aggregate.** Order, Payment, Inventory, and Shipment participate in one workflow yet have distinct rules and lifecycles. Grouping them all into one Aggregate creates an oversized boundary.

**Creating repositories for every table or child Entity.** Repositories should serve Aggregate Roots. Child Entities should change through the Root if they belong to the Aggregate.

**Configuring cascades purely for ORM convenience.** Cascade remove can wipe out data meant to be retained. Persistence settings must reflect defined lifecycle policies.

**Letting one context edit data owned by another context.** Ordering should not write inventory counts itself if Inventory owns stock levels. Send requests and handle outcomes from the owner.

**Treating snapshots as replicas requiring continuous sync.** Price and name snapshots inside Order exist to preserve the transaction at purchase time. They should not update every time Catalog changes.

**Using a technical transaction to justify a large Aggregate.** Databases can update multiple tables atomically, yet consistency boundaries must rest on business rules and independent changeability.

**Confusing creator with lifecycle owner.** Customer may initiate creating an Order, yet Ordering still owns Order's rules and lifecycle. The initiating actor is not necessarily the entity managing the object afterward.

## 9. Checklist for Reviewing a Relationship in the Model

For each A–B relationship, check:

**Object Relationship**

- Is the relationship expressed with a clear business verb?
- Does A reference, contain, use, or depend on B?
- Is a bidirectional reference actually necessary?
- Can an identifier replace an object reference?

**Data Relationship**

- Do FKs or link tables accurately reflect data purpose?
- Is a snapshot needed to retain point-in-time business facts?
- Do queries avoid loading an entire object graph unnecessarily?
- Do cascades and deletions align with retention policies?

**Lifecycle Ownership**

- Who creates and modifies A and B?
- Who protects each object's invariants?
- Can B exist independently when A ends?
- Does A have authority to mutate B, or only send requests?
- Does B belong to the same Aggregate or an independent Aggregate?

**Aggregate and Integration**

- Are Aggregate boundaries grounded in invariants?
- Can callers reach child Entities while bypassing the Root?
- Are other Aggregates referenced using appropriate identifiers?
- Do multi-Aggregate coordination workflows have clear states and error handling?

## 10. Conclusion

Object relationships, data relationships, and lifecycle ownership are three distinct perspectives. Object relationships express business meaning among concepts. Data relationships show how information is stored and linked. Lifecycle ownership determines who is responsible for creating, modifying, protecting, and ending an object.

In DDD, the Aggregate Root controls changes inside the Aggregate to protect invariants. Other Aggregates can link via identifiers and coordinate through use cases or events. Databases and ORMs implement persistence fitting the model, rather than making business modeling decisions on its behalf.

When designing a relationship, ask three separate questions: what do these two concepts mean to each other, how must data link together, and who truly owns each object's lifecycle? Answering these three questions clearly keeps Aggregate boundaries sound, avoids cross-dependencies, and keeps decision authority in the right place in the domain.

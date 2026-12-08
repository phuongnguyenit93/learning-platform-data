# Avoiding Turning Every Business Noun into an Entity

When learning a business domain, development teams often start by jotting down the nouns they hear from experts: Customer, Order, Product, Address, Payment, Discount, Shipment, Contract... This list is very useful for exploring the domain, yet not every noun should become an **Entity** in the model.

In Domain-Driven Design (DDD), an Entity is an object identified by **identity throughout its lifecycle**. Two Entities with identical attributes can still be two different objects; one Entity remains itself when its name, address, or status changes. Conversely, a Value Object is defined by its constituent values and is generally compared by value.

If every noun is turned into an Entity, the model ends up with too many objects carrying unnecessary identifiers, relationships, and lifecycles. The team has to manage extra state, repositories, foreign keys, and update rules without clarifying business meaning any further. A better approach is to treat nouns as **candidates to investigate**, then decide whether each is genuinely an Entity, a Value Object, or another concept.

## 1. Nouns Are Only a Starting Point for Domain Exploration

Suppose an expert describes a sales flow with the sentence:

> A customer selects products, enters a shipping address, applies a discount code, places an order, and pays.

We can underline the nouns: Customer, Product, Address, Coupon, Order, and Payment. Yet this sentence does not tell us the modeling nature of each concept.

- Customer may be an Entity because the business needs to recognize the same customer across multiple purchases and track the account lifecycle.
- Product in Product Catalog may be an Entity because it has a product code, publication status, and change history.
- Address can usually be a Value Object because its meaning lies in the address components; when the address changes, we replace the address value attached to the customer.
- Coupon can be an Entity if each code or campaign has its own lifecycle, status, and usage rules; a simple discount code representing only a value can also be a Value Object.
- Order is usually an Entity because it has an identifier and a lifecycle from creation to completion or cancellation.
- Payment is usually an Entity in the Payment Context because a transaction has its own identifier, status, and processing history.

The same noun can be modeled differently across different Bounded Contexts. Therefore, you cannot decide solely based on wording or names.

### 1.1. Entity Is Not Synonymous with Every Noun in Requirements

A requirement may contain words like "approval", "delivery", "discount", "report", or "search". Some words express actions, policies, roles, or read results, rather than objects with identity.

| Noun or Phrase | Possible Suitable Interpretation | Why Not Necessarily an Entity |
|---|---|---|
| Address | Value Object | An address value is usually defined by its components |
| Money | Value Object | Amount and currency determine the value |
| OrderPlaced | Domain Event | Records a fact that has occurred |
| PlaceOrder | Command / action | Expresses the intent to perform an action |
| DiscountPolicy | Policy or Domain Service | Expresses rules for calculating or applying discounts |
| SearchResult | Read Model / query result | Presentation data for a read need |
| Customer Support | Business capability or scope | Name of an activity or domain area |
| Delivery | Process or behavior | Need to check whether an object has its own lifecycle or is just a process |
| Premium | Tier or classification | May just be a classification value on a customer |
| OrderLine | Value Object or child Entity | Depends on whether the line has its own identity and lifecycle in the model |

The table above is not a fixed classification rule. It serves as a reminder that one word in conversation can represent many different kinds of concepts. Ask domain experts about its meaning and how the business uses it.

## 2. When Does a Concept Genuinely Need to Be an Entity?

An Entity candidate typically exhibits several of the following characteristics:

- **Has its own identity:** the business needs to distinguish it from other objects, even when attributes match.
- **Identity persists over time:** the object is still recognized as the same object when state or attributes change.
- **Has a business lifecycle:** it is created, modified, transitions states, ends, or leaves historical records according to rules.
- **Referenced in multiple situations:** other processes need to refer to that exact object by identifier.
- **Has behaviors or decisions tied to its identity:** its changes carry distinct meaning in the domain.

A candidate does not have to display every sign. What matters is whether its identity has business meaning or was only created for storage convenience.

### 2.1. Identity Distinguishes Two Objects with Identical Values

Suppose there are two customers with the same name, same address, and same phone number. The business still needs to distinguish them because each person has their own account, purchase history, and obligations.

Java example:

```java
public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value);
    }
}

public class Customer {
    private final CustomerId id;
    private String fullName;
    private EmailAddress email;

    public Customer(
            CustomerId id,
            String fullName,
            EmailAddress email) {
        this.id = Objects.requireNonNull(id);
        this.fullName = Objects.requireNonNull(fullName);
        this.email = Objects.requireNonNull(email);
    }

    public void changeEmail(EmailAddress newEmail) {
        this.email = Objects.requireNonNull(newEmail);
    }

    public CustomerId id() {
        return id;
    }

    public String fullName() {
        return fullName;
    }

    public EmailAddress email() {
        return email;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Customer customer)) return false;
        return id.equals(customer.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

Two Customers with the same name and email are still two different Entities if their `CustomerId` values differ. When a customer changes email, identity does not change. That is the core difference between an Entity and a Value Object.

In a real model, how identity is determined must follow the rules of the Bounded Context. An email may be mutable contact information; it should only be used as an identifier if the business truly guarantees uniqueness and suitable change rules.

### 2.2. Identity Is a Domain Concept, Not Just a Database Key

A row in a table with an `id` column does not automatically become an Entity in the domain. A primary key may only serve storage or technical synchronization.

Conversely, an Entity can have a business identity even before being saved to a database. For example, an order object being constructed in memory can already have an `OrderId` and a business lifecycle.

Distinguish:

- **Domain identity:** how the business recognizes an object.
- **Persistence identity:** the key used to store and retrieve a record.
- **Technical identifier:** a code serving tracing, correlation, or technical synchronization.

The three types of codes may coincide in a simple design, yet should not be assumed to always share the same meaning.

### 2.3. Entities Can Change, Yet Not Every Mutable Piece of Data Is an Entity

An Entity typically has state that changes over its lifecycle. However, the fact that a value changes is not enough to conclude it is an Entity.

For example, a customer's shipping address can change. If the address is merely a set of values for street, district, city, and postal code, it can still be a Value Object. The customer keeps their identity; the old address is replaced by a new address value.

The question to ask is: does the business need to identify and manage that exact address as an independent object, or only store the current value? If the business manages each delivery address as a dossier with an identifier, verification status, validity period, and usage history, Address might become an Entity in a suitable context.

## 3. Distinguishing Entities from Value Objects

A Value Object is an object defined by its constituent values. Two Value Objects are equal when their values are equal according to domain rules. They are usually immutable: when change is needed, create a new value.

For example:

```java
public record Address(
    String street,
    String district,
    String city,
    String postalCode
) {
    public Address {
        Objects.requireNonNull(street);
        Objects.requireNonNull(city);
        Objects.requireNonNull(postalCode);
    }
}

public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Amount cannot be negative"
            );
        }
    }
}
```

Two `Address` instances with the same components are considered equal under record rules. Two `Money` instances have the same value only if both amount and currency match. In a real financial domain, rules for negative numbers, rounding, and precision must be defined per business requirements; the example only illustrates Value Object structure.

| Criterion | Entity | Value Object |
|---|---|---|
| Means of identification | Identity | Constituent values |
| Equality comparison | By identifier in the model | By values |
| Lifecycle | Has identity throughout lifecycle | Usually has no independent lifecycle |
| Changes | Can change state while keeping identity | Usually replaced by a new value |
| Examples | Customer, Order, Payment | Money, Address, EmailAddress |

### 3.1. Quick Litmus Questions

When undecided between Entity and Value Object, ask:

1. If two objects have all identical attributes, does the domain need to distinguish them?
2. If an attribute changes, does the business consider it still the same object?
3. Does any process need to reference that exact object later?
4. Does the object have state, a lifecycle, or its own history that needs management?
5. Would dropping the identifier lose an important business distinction?

If the answer to the first question is "no", and the constituent values suffice to define meaning, a Value Object is usually the natural choice. If identity is meaningful across a lifecycle, an Entity is worth considering.

Do not use these questions as a mechanical scoring rubric. Confirm answers with domain experts and situate the concept within the right Bounded Context.

## 4. Identifying Nouns That Belong to Other Concept Types

A noun may need to be modeled, yet not necessarily as an Entity or Value Object. Below are common cases.

### 4.1. Actions and Commands

Words like "order placement", "cancellation", "approval", or "reservation" express actions. In the model, they can become methods on an Entity/Aggregate or Commands sent to a use case.

For example:

- `PlaceOrder` is the intent requesting to place an order.
- `Order.place()` is behavior on the Aggregate.
- `OrderPlaced` is the event confirming the order was placed.

There is no need to create an `OrderPlacement` Entity merely because documentation contains the noun "placement". Only create an identified object if the placement process itself genuinely needs to be managed as a separate dossier with its own state and lifecycle.

### 4.2. Domain Events

Terms like `PaymentAuthorized`, `OrderCancelled`, or `ShipmentDispatched` record facts that occurred. They are Domain Events, not Entities merely because they are saved in a table or message broker.

Some systems may store event history with technical identifiers or metadata. That does not change the conceptual role of an event in the model. An event describes a fact at a point in time; an Entity describes an object with identity across a lifecycle.

### 4.3. Policies and Rules

Concepts such as Discount Policy, Pricing Rule, Eligibility Rule, or Credit Policy usually express policies governing behavior. Depending on the domain, they can be:

- A Value Object holding policy parameters.
- A Domain Service executing a calculation or decision.
- An Entity if the policy has its own code, version, effective status, approver, and change history.

For example, the rule "orders from 500,000 VND receive free shipping" can be represented by a policy object. If the business manages multiple promotional campaigns, each with duration, release status, and modification rules, Promotion Campaign may be an Entity. Distinguish **calculation rules** from **managed campaign records**.

### 4.4. Roles and Capacities

Words like Buyer, Recipient, Approver, or Account Owner can be roles a person assumes in a relationship, rather than separate Entities.

For example, a Customer can be both buyer and recipient. If the two roles are merely two positions in a transaction, they can be represented by `buyerId` and `recipientAddress` or a Value Object holding role details. If the recipient is an independent individual with their own profile and lifecycle in the context, the recipient can be an Entity.

Do not create a `Buyer` Entity merely because the business uses the phrase "buyer". Ask whether this role has its own identity and responsibilities or merely describes how a person participates in a transaction.

### 4.5. Query Results and Read Models

Nouns like Order Summary, Customer Dashboard, Search Result, or Sales Report are usually read models created to serve querying and display.

A Read Model can aggregate data from multiple Entities or contexts. It does not necessarily have domain identity or lifecycle. For instance, `OrderSummary` on screen might contain order number, customer name, total amount, and delivery status; this is presentation data at query time.

If a report is saved and managed as a business record with an owner, approval status, and publication history, its model may differ. Distinguish temporary read results from business-managed objects.

### 4.6. Categories, Types, and Attributes

Words like Category, Type, Status, Priority, or Segment can be enums, Value Objects, Entities, or simple attributes depending on management depth.

- `OrderStatus` is usually an enum or value type.
- `Priority` may be a fixed level in a workflow.
- `ProductCategory` may be a simple classification value.
- `ProductCategory` can also be an Entity if the business manages a category tree, identifiers, statuses, parent-child relationships, and change history.

Names do not decide model kinds. The degree of lifecycle independence and management rules is the basis.

### 4.7. Capabilities, Processes, and Bounded Contexts

Words like Sales, Billing, Customer Support, Fulfillment, or Returns can refer to capabilities, processes, or Bounded Contexts. They help divide the business domain and define responsibility scopes, and are not necessarily objects inside the domain model.

An Order Fulfillment process can coordinate multiple Entities like Order, Reservation, and Shipment. There is no need to create a `Fulfillment` Entity unless the business genuinely manages a fulfillment dossier with its own identity, state, and lifecycle.

## 5. The Same Noun Can Be an Entity in One Context and a Value Object in Another

DDD emphasizes Bounded Contexts because a concept's meaning depends on the model using it.

Consider Product:

| Bounded Context | Possible Suitable Modeling | Reason |
|---|---|---|
| Product Catalog | Entity `Product` | Has product code, published content, status, and catalog lifecycle |
| Ordering | `ProductReference` or `OrderLine` snapshot | Order needs to record product and price at order time |
| Inventory | `StockItem` / `SKU` Entity | Manages quantity, warehouse location, and reservations |
| Analytics | `ProductDimension` or analytical data | Serves aggregation and reporting |

Ordering does not necessarily need Catalog's entire `Product` Entity. It can store `ProductId`, name, and price at transaction time. Inventory can use SKU as the identity of an item in stock. Analytics can represent the product as a data dimension.

Similarly, Customer in Sales can be an Entity serving purchasing relationships. In Billing, the system might need `BillingAccount` or `BillToParty` with its own identifier and rules. In a report, customer info might only be a read snapshot.

This does not mean a context can classify arbitrarily. Each model must have clear reasons based on the language, rules, data, and responsibilities of that context.

## 6. Easy-to-Confuse Case: Is OrderLine an Entity or a Value Object?

`OrderLine` is a good example showing that a concept has no fixed type across every system.

### 6.1. When OrderLine Is a Value Object

If a line item merely represents product, quantity, and unit price at order time, with no separate lifecycle or identity, it can be a Value Object:

```java
public record OrderLine(
    ProductId productId,
    int quantity,
    Money unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}
```

Two lines with the same `ProductId`, `quantity`, and `unitPrice` can be equal by value. When changing quantity, create a new `OrderLine` and replace the old value inside `Order`.

### 6.2. When OrderLine Is a Child Entity

In another domain, each line item might have an identifier because users or staff need to reference a specific line to edit, approve, apply a separate status, or track history.

For example, a B2B order may contain lines approved independently, with stable line codes and budget allocation details. In that case, `OrderLine` can be a child Entity inside the `Order` Aggregate.

Even as a child Entity, `OrderLine` does not automatically become an Aggregate Root. External code may still have to modify it through `Order` so the Aggregate protects invariants for the whole order.

### 6.3. How to Decide

Ask:

- Is there a need to distinguish two line items with the same product and values?
- Does any process reference a specific line after the order is created?
- Does a line item have its own state or history?
- Are there rules requiring line item identification throughout processing?
- Are line item edits always managed as part of `Order`?

If a line item is simply a constituent value of the order, a Value Object is usually simpler. If the line item has its own identity and lifecycle, a child Entity may fit. The decision should rest on business behavior rather than whether the database has an `order_line` table with an `id` column.

## 7. Process for Classifying Nouns into Appropriate Models

You can use the following process when turning domain exploration notes into a model.

### Step 1: Record Terms in Usage Context

Do not just write down a standalone noun. Record the sentence or scenario in which the expert used it.

For example: "Staff can change the shipping address before the order is packed." This sentence indicates Address is attached to Order, has conditions for change, and can be a value within the order lifecycle.

### Step 2: Clarify Meaning and Responsibility

Ask what the concept represents, who manages it, and which decisions involve it. Distinguish business objects from roles, actions, rules, and read results.

### Step 3: Check Identity and Lifecycle

Ask whether the business needs to recognize that exact object across multiple changes. If it has no separate identity yet carries meaning through values, consider a Value Object.

### Step 4: Check Behavior and Invariants

Look for rules that need protection. If the concept has behavior tied to identity and state, it may be an Entity. If it only validates a set of values, a Value Object may fit better.

### Step 5: Check Bounded Context Scope

Place the concept in a specific context. The same word can mean something different elsewhere. Do not force contexts to share one class just to avoid duplicate names.

### Step 6: Choose the Simplest Model That Preserves Business Meaning

You can choose:

- Entity if identity and lifecycle are meaningful.
- Value Object if constituent values determine meaning.
- Command or method if it is an action.
- Domain Event if it is a fact that has occurred.
- Domain Service or Policy if it is a rule or behavior not naturally belonging to one Entity.
- Read Model if it is data serving queries.
- Enum or attribute if it is merely simple classification.
- Bounded Context or Subdomain if it is a business scope.

### Step 7: Verify with Examples and Scenarios

Present two objects with identical values, an object changing attributes, an object ending its lifecycle, or a workflow needing to reference the object again. Ask experts whether those cases refer to the same object.

If the answer is still unclear, keep the classification as a hypothesis and continue exploring. There is no need to force creating an Entity right away just to finish a class diagram.

## 8. Example Analyzing a Noun List in a Sales System

Suppose the development team receives the list: Customer, Product, Address, Order, OrderLine, Payment, Discount, Shipment, Delivery, Invoice, Report.

An initial analysis table can be constructed as follows:

| Concept | Hypothesis Classification | Questions to Confirm |
|---|---|---|
| Customer | Entity in Sales | Across which transactions does the business need to identify the customer? |
| Product | Entity in Product Catalog | Does a product have its own code and publication lifecycle? |
| Address | Value Object in Order | Is the address managed as an independent dossier or just a delivery value? |
| Order | Entity and usually Aggregate Root | What lifecycle and invariants must the order protect? |
| OrderLine | Value Object or child Entity | Are separate identity and status needed for each line? |
| Payment | Entity in Payment Context | Does each transaction have its own identifier, status, and history? |
| Discount | Policy, Value Object, or Campaign Entity | Is this a calculation, parameters, or a campaign with a lifecycle? |
| Shipment | Entity in Shipping Context | Does a shipment have a tracking code and its own lifecycle? |
| Delivery | Behavior, process, or Entity | Does the business manage each delivery attempt as a separate dossier? |
| Invoice | Entity in Billing Context | Does an invoice have a number, issuance status, and separate legal rules? |
| Report | Read Model or business document | Is the report merely a query result or an issued, managed record? |

This is a hypothesis table, not a final model. One business might manage `DeliveryAttempt` as an Entity because each attempt has a timestamp, courier, outcome, and failure reason. In another business, delivery details might just be part of `Shipment` state.

Similarly, `Discount` can be a Value Object holding a rate and calculation conditions. Yet `PromotionCampaign` can be an Entity because it has a campaign code, validity period, approval status, budget, and change history. Do not merge the two concepts merely because both relate to discounts.

## 9. Common Mistakes When Modeling Entities

**Turning every noun into an Entity.** The class list bloats, and many objects lack clear lifecycles or responsibilities. Treat nouns as candidates and check identity first.

**Treating every database table as an Entity.** Storage structure serves persistence, not determines domain nature. A table can store Value Objects or projections; an Entity can map across multiple tables.

**Using an ID just to make a class look like an Entity.** A UUID field does not create identity meaning. You need to know who uses the ID, to distinguish what, and for how long.

**Comparing Entities by all attributes.** If `equals()` uses all fields, when name or email changes, the object may be treated as a different object. Entities must compare by identity according to model rules.

**Making every Value Object an Entity because it needs updating.** An `Address` can change without needing its own identity. Distinguish replacing a value from changing the lifecycle of an independent object.

**Creating Entities for actions or events.** `PlaceOrder` is a behavior/command, `OrderPlaced` is an event. Only create an identified object if the business genuinely manages a separate dossier for that action or process.

**Promoting child Entities to Aggregate Roots too early.** An Entity can live inside an Aggregate and be accessed through the Root. Not every child Entity needs a repository.

**Sharing one Entity across Bounded Contexts.** The same name does not guarantee the same meaning. Communicate using appropriate identifiers and contracts, keeping internal models separate when responsibilities differ.

**Classifying by ORM framework.** The `@Entity` annotation is a JPA persistence concept. It does not replace the Entity decision in the domain. Both entity kinds can coincide in a design, yet do not always need to.

## 10. Checklist Before Creating an Entity

Before adding an Entity class to the model, check:

- Does this concept have clear business meaning in the current Bounded Context?
- Does the business need to distinguish it from another object with identical attributes?
- Is the identity stable when attributes change?
- Is there a business lifecycle or state that needs management?
- Are there behaviors or invariants attached to this exact object?
- Do workflows need to reference that exact object again?
- If modeled as a Value Object, would important identity information be lost?
- Is it actually an action, event, policy, role, or Read Model?
- Is it an Aggregate Root or only a child Entity inside another Aggregate?
- Has this decision been verified with examples with domain experts?

If the key questions about identity and lifecycle cannot be answered yet, continue exploring before creating the Entity.

## 11. Conclusion

Business nouns help the team discover concepts that need understanding, yet do not dictate object kinds in the model. An Entity is only appropriate when identity is meaningful across a lifecycle and needs independent distinction. If meaning is determined by values, a Value Object is usually simpler and more accurate. Other nouns may represent actions, events, policies, roles, read data, or business scopes.

Start from real stories and processes, ask what the business needs to identify, what is merely a value, and what is behavior. Then verify the classification using cases with identical attributes, state changes, and references over time. A good model is not the one with the most Entities; it is the one that preserves the distinctions the business genuinely needs.

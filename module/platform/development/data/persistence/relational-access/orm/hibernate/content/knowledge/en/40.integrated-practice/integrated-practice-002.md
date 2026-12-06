# Mapping Identity, Value Objects, Associations, and Constraints

## 1. Comprehensive problem: modeling an order with Hibernate

When designing a persistence model, we do not just put `@Entity` on every class and create relationships matching the object graph shape. First, we must understand the domain:

- Which objects have their own identity and exist independently?
- Which objects are merely values belonging to another object?
- Which relationships are mandatory and which are optional?
- Which table owns the foreign key?
- Who is responsible for creating, updating, and deleting child objects?
- Which data must be unique or non-null?
- What should be protected in Java, and what must be protected by the database?

This practice builds an order management model consisting of `Customer`, `Product`, `PurchaseOrder`, `OrderLine`, `Address`, and `Money`. Through it, we combine four groups of concepts:

1. **Identity:** distinguishing entities by persistent identity.
2. **Value object:** describing a value without an independent lifecycle.
3. **Association:** mapping links between entities and collections.
4. **Constraints:** protecting validity in both the application and database.

The examples use Jakarta Persistence with Hibernate ORM 6+ and Spring Boot 3+. Some annotations are standard JPA; parts explicitly noted as Hibernate-specific depend on Hibernate.

## 2. Start from the domain, not from annotations

Simple business model:

```text
Customer
  id
  email
  name
  address

Product
  id
  sku
  name
  currentPrice

PurchaseOrder
  id
  orderNumber
  customer
  status
  billingAddress
  shippingAddress
  total
  tags
  lines

OrderLine
  id
  order
  product
  quantity
  unitPriceAtPurchase
```

Domain decisions:

- `Customer`, `Product`, and `PurchaseOrder` have their own identity. They are entities.
- `Address` is a set of address values that do not need to be queried or updated independently. It is a value object.
- `Money` consists of amount and currency. It is compared by value, not by ID. It is a value object.
- `OrderLine` belongs to the `PurchaseOrder` lifecycle, but in this example needs its own row, links to `Product`, and may be audited. We map it as a child entity.
- `Product` is referenced by many `OrderLine`s. A product is not deleted when an order is deleted.
- `OrderLine` stores the unit price at the time of purchase so historical prices do not change when `Product` updates its current price.

Do not assume one Java class corresponds to one table. Entities, embeddables, element collections, and DTOs serve different purposes.

## 3. How do Entity and Value Object differ?

| Characteristic | Entity | Value Object |
|---|---|---|
| Identity | Has stable identity | No independent identity |
| Equality | By identity/domain identity | By constituent values |
| Lifecycle | Can span multiple transactions | Usually belongs to another entity |
| Mutability | State can change over lifecycle | Should be immutable or replaced with a new value |
| Querying | Can be looked up directly by ID | Usually read via owner |
| JPA mapping | `@Entity` | `@Embeddable`, `@Embedded`, `@ElementCollection` |

Example of two identical addresses:

```text
Address A:
  street = "12 Example Street"
  city = "Da Nang"
  postalCode = "550000"

Address B:
  street = "12 Example Street"
  city = "Da Nang"
  postalCode = "550000"
```

If `Address` is a value object, A and B can be equal because all their values are the same. We do not need to ask which ID Address A has.

Conversely, two `Customer`s with the same name and address can still be two different customers. Name and address do not define the identity of a `Customer`.

## 4. Choosing an identifier key for an entity

An entity usually has a surrogate primary key:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
```

The primary key's job is to identify a row stably. It does not necessarily carry business meaning.

### Surrogate key

For example `customer.id = 101`, `product.id = 9001`, and `purchase_order.id = 70001`.

Advantages:

- Compact and stable.
- Independent of name/email/business values that can change.
- Easy to create foreign keys.
- Business codes can change without changing the primary key.

### Natural/business key

Some domains have business keys:

- SKU of a `Product`.
- External order reference within a tenant scope.
- Country code or standardized business identifier.

A natural key can be used as a unique constraint or Hibernate `@NaturalId`, but should only serve as the primary key/equality key when it is truly stable and has clear semantics.

A Customer's email is usually not an immutable key because users can change their email.

### Tenant-scoped unique key

If order numbers are only unique per tenant:

```sql
UNIQUE (tenant_id, order_number)
```

Do not put `UNIQUE(order_number)` if the domain allows two tenants to use the same code.

## 5. Mapping auto-generated IDs

Example using a sequence:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "customer_seq"
    )
    @SequenceGenerator(
        name = "customer_seq",
        sequenceName = "customer_seq",
        allocationSize = 50
    )
    private Long id;

    protected Customer() {
    }
}
```

With PostgreSQL, the corresponding sequence can be created in a migration. `allocationSize` needs to stay aligned with the sequence increment/schema strategy that Hibernate expects.

### Common ID strategies

| Strategy | How it works | Notes |
|---|---|---|
| SEQUENCE | Fetches IDs from a sequence | Can allocate IDs before INSERT; suits DBs with sequence support |
| IDENTITY | Database assigns ID on INSERT | Usually requires early INSERT to know the ID; can limit insert batching |
| TABLE | Uses a table as an ID allocator | Can create contention; usually less attractive than sequences |
| AUTO | Provider chooses strategy | Result depends on dialect/provider |

Do not choose an ID strategy just because the annotation is short. Consider DB vendor, batching, throughput, and schema migrations.

## 6. Composite identity when one column is not enough

A join or child table may use multiple columns as its primary key. For example, an order line identified by `order_id` and `line_number`.

### Using @EmbeddedId

```java
@Embeddable
public class OrderLineId implements Serializable {

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_number")
    private Integer lineNumber;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNumber() {
        return lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderLineId that)) {
            return false;
        }
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

Entity using the key:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    protected OrderLine() {
    }
}
```

A key class needs consistent `equals`/`hashCode` across all key components. The components should be set before the key is used in a Set/Map and must not change after the entity is persistent.

### @IdClass

JPA also supports `@IdClass`: the ID fields live on the entity, while a key class declares the same field names/types and implements `Serializable`, `equals`/`hashCode`.

Choose `@EmbeddedId` when you want to group the key into a value object. Choose `@IdClass` when the codebase prefers accessing each ID field directly. Do not use both on the same entity.

## 7. Money value object with @Embeddable

`Money` does not need its own table in this example. We store `amount` and `currency` directly in the owner table.

```java
@Embeddable
public class Money {

    @Column(name = "amount", nullable = false,
            precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "currency", nullable = false, length = 3)
    private String currency;

    protected Money() {
    }

    public Money(BigDecimal amount, String currency) {
        if (amount == null) {
            throw new IllegalArgumentException("amount is required");
        }
        if (currency == null || currency.length() != 3) {
            throw new IllegalArgumentException("ISO currency code is required");
        }
        this.amount = amount;
        this.currency = currency.toUpperCase(Locale.ROOT);
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Money that)) {
            return false;
        }
        return amount.compareTo(that.amount) == 0
            && currency.equals(that.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount.stripTrailingZeros(), currency);
    }
}
```

In a real financial application, currency should be validated against an ISO 4217 code list or a dedicated type; checking only for three characters is insufficient. Scale/rounding must follow currency and business policies.

### Why does BigDecimal require attention?

`new BigDecimal("10.0").equals(new BigDecimal("10.00"))` returns false because the scales differ, whereas `compareTo()` returns 0. If `Money` equality treats these two amounts as the same value, `hashCode` must normalize scale accordingly. Another approach is to normalize scale when constructing the value object according to currency/domain rules.

## 8. Reusing the same @Embeddable multiple times with @AttributeOverrides

`PurchaseOrder` may have `total`, `billingAddress`, and `shippingAddress`. Two `Money` or `Address` fields cannot both write to the same default set of column names.

Example:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(name = "total_amount",
                         nullable = false,
                         precision = 19, scale = 4)
    ),
    @AttributeOverride(
        name = "currency",
        column = @Column(name = "total_currency",
                         nullable = false, length = 3)
    )
})
private Money total;
```

`@AttributeOverride` renames the column for an embedded attribute. When using multiple embedded values of the same type, override each field to avoid collisions and keep the schema readable.

## 9. Address value object

```java
@Embeddable
public class Address {

    @Column(name = "street", nullable = false, length = 180)
    private String street;

    @Column(name = "city", nullable = false, length = 100)
    private String city;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    @Column(name = "country_code", nullable = false, length = 2)
    private String countryCode;

    protected Address() {
    }

    public Address(
            String street,
            String city,
            String postalCode,
            String countryCode) {
        this.street = requireText(street, "street");
        this.city = requireText(city, "city");
        this.postalCode = postalCode;
        this.countryCode = requireText(countryCode, "countryCode")
            .toUpperCase(Locale.ROOT);
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value.trim();
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
    public String getCountryCode() { return countryCode; }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Address that)) {
            return false;
        }
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(postalCode, that.postalCode)
            && Objects.equals(countryCode, that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode, countryCode);
    }
}
```

Value objects should be replaced with a new instance when values change:

```java
customer.changeAddress(
    new Address("25 New Street", "Hue", "530000", "VN")
);
```

Rather than mutating individual fields inside an `Address` shared across multiple owners. An immutable design prevents a `Customer` from accidentally altering the address of a historical `Order`.

## 10. How do @Embedded and @Embeddable differ?

| Annotation | Placed on | Meaning |
|---|---|---|
| `@Embeddable` | Value object class | Declares a class that can be embedded into an entity or another embeddable |
| `@Embedded` | Owner field/property | Embeds the state of the embeddable into the owner table |
| `@AttributeOverride` | Owner field/property | Overrides column mapping of an embedded attribute |
| `@AssociationOverride` | Owner field/property | Overrides association mapping inside an embeddable when needed |

`@Embeddable` does not create a standalone entity/table by default. Its columns live in the enclosing table.

## 11. @ElementCollection for collections of value objects

If an Order has simple tags that do not need their own identity:

```java
@ElementCollection
@CollectionTable(
    name = "purchase_order_tags",
    joinColumns = @JoinColumn(name = "order_id")
)
@Column(name = "tag", nullable = false, length = 40)
private Set<String> tags = new HashSet<>();
```

Hibernate stores the collection in an auxiliary table with a foreign key back to `PurchaseOrder`. Each tag is not a separate entity and has no JPA ID.

### ElementCollection with embeddables

You can store a list of value objects:

```java
@Embeddable
public class DeliveryWindow {

    @Column(name = "start_time", nullable = false)
    private LocalTime start;

    @Column(name = "end_time", nullable = false)
    private LocalTime end;

    protected DeliveryWindow() {
    }

    public DeliveryWindow(LocalTime start, LocalTime end) {
        if (start == null || end == null || !start.isBefore(end)) {
            throw new IllegalArgumentException("Invalid delivery window");
        }
        this.start = start;
        this.end = end;
    }
}
```

```java
@ElementCollection
@CollectionTable(
    name = "customer_delivery_windows",
    joinColumns = @JoinColumn(name = "customer_id")
)
private List<DeliveryWindow> deliveryWindows = new ArrayList<>();
```

### When not to use ElementCollection?

If an element has its own identity, is referenced from elsewhere, has an independent lifecycle, needs separate auditing/versioning, or requires independent repository/query access, consider an entity.

`ElementCollection` fits values owned by and changed together with the owner. Updating large collections can cause Hibernate to delete/reinsert many rows depending on mapping/provider; measure SQL when collections grow large.

## 12. Mapping the Customer entity

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_customers_email",
            columnNames = "email"
        )
    }
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "customer_seq")
    @SequenceGenerator(
        name = "customer_seq",
        sequenceName = "customer_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 254)
    private String email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    @Embedded
    private Address address;

    @Version
    private long version;

    protected Customer() {
    }

    public Customer(String email, String displayName, Address address) {
        this.email = requireEmail(email);
        this.displayName = requireName(displayName);
        this.address = Objects.requireNonNull(address);
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
    public Address getAddress() { return address; }
    public long getVersion() { return version; }

    public void rename(String newName) {
        this.displayName = requireName(newName);
    }

    public void changeAddress(Address newAddress) {
        this.address = Objects.requireNonNull(newAddress);
    }

    private static String requireEmail(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("email is required");
        }
        return value.trim().toLowerCase(Locale.ROOT);
    }

    private static String requireName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        return value.trim();
    }
}
```

This is an illustrative model. Lowercasing email must follow the system's identity policy; not every email local-part has case-insensitive semantics under all standards. In real systems, define normalization and uniqueness semantics explicitly.

## 13. Mapping the Product entity and current price

```java
@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_sku",
        columnNames = "sku"
    )
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "product_seq")
    @SequenceGenerator(
        name = "product_seq",
        sequenceName = "product_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 50, updatable = false)
    private String sku;

    @Column(nullable = false, length = 160)
    private String name;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(name = "price_amount",
                             nullable = false,
                             precision = 19, scale = 4)
        ),
        @AttributeOverride(
            name = "currency",
            column = @Column(name = "price_currency",
                             nullable = false, length = 3)
        )
    })
    private Money currentPrice;

    @Column(nullable = false)
    private boolean active = true;

    @Version
    private long version;

    protected Product() {
    }

    public Product(String sku, String name, Money currentPrice) {
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
        this.currentPrice = Objects.requireNonNull(currentPrice);
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public Money getCurrentPrice() { return currentPrice; }
    public boolean isActive() { return active; }

    public void changePrice(Money newPrice) {
        this.currentPrice = Objects.requireNonNull(newPrice);
    }
}
```

`Product.currentPrice` is the current price. When creating an `OrderLine`, we copy the price into `unitPriceAtPurchase` to preserve transaction history.

## 14. Mapping OrderLine: child entity associated with Product

```java
@Entity
@Table(
    name = "order_lines",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_line_number",
        columnNames = {"order_id", "line_number"}
    )
)
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "order_line_seq")
    @SequenceGenerator(
        name = "order_line_seq",
        sequenceName = "order_line_seq",
        allocationSize = 50
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "line_number", nullable = false)
    private int lineNumber;

    @Column(nullable = false)
    private int quantity;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(name = "unit_price_amount",
                             nullable = false,
                             precision = 19, scale = 4)
        ),
        @AttributeOverride(
            name = "currency",
            column = @Column(name = "unit_price_currency",
                             nullable = false, length = 3)
        )
    })
    private Money unitPriceAtPurchase;

    protected OrderLine() {
    }

    OrderLine(
            Product product,
            int lineNumber,
            int quantity,
            Money unitPriceAtPurchase) {
        this.product = Objects.requireNonNull(product);
        this.lineNumber = lineNumber;
        changeQuantity(quantity);
        this.unitPriceAtPurchase =
            Objects.requireNonNull(unitPriceAtPurchase);
    }

    void attachTo(PurchaseOrder order) {
        this.order = Objects.requireNonNull(order);
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getLineNumber() { return lineNumber; }
    public int getQuantity() { return quantity; }
    public Money getUnitPriceAtPurchase() { return unitPriceAtPurchase; }

    public void changeQuantity(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.quantity = quantity;
    }

    public Money subtotal() {
        BigDecimal amount = unitPriceAtPurchase.getAmount()
            .multiply(BigDecimal.valueOf(quantity));
        return new Money(amount, unitPriceAtPurchase.getCurrency());
    }
}
```

`order` is the owning side because this field carries `@JoinColumn` and determines the `order_id` foreign key value. The `PurchaseOrder` side will use `mappedBy = "order"`.

## 15. Mapping the PurchaseOrder aggregate root

```java
@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_purchase_orders_order_number",
        columnNames = "order_number"
    ),
    indexes = {
        @Index(
            name = "ix_purchase_orders_customer_created",
            columnList = "customer_id, created_at"
        )
    }
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "purchase_order_seq")
    @SequenceGenerator(
        name = "purchase_order_seq",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "order_number", nullable = false,
            length = 40, updatable = false)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "billing_street",
                             nullable = false, length = 180)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "billing_city",
                             nullable = false, length = 100)
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "billing_postal_code", length = 20)
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "billing_country_code",
                             nullable = false, length = 2)
        )
    })
    private Address billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "shipping_street",
                             nullable = false, length = 180)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city",
                             nullable = false, length = 100)
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "shipping_postal_code", length = 20)
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "shipping_country_code",
                             nullable = false, length = 2)
        )
    })
    private Address shippingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(name = "total_amount",
                             nullable = false,
                             precision = 19, scale = 4)
        ),
        @AttributeOverride(
            name = "currency",
            column = @Column(name = "total_currency",
                             nullable = false, length = 3)
        )
    })
    private Money total;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE},
        orphanRemoval = true
    )
    @OrderBy("lineNumber ASC")
    private List<OrderLine> lines = new ArrayList<>();

    @ElementCollection
    @CollectionTable(
        name = "purchase_order_tags",
        joinColumns = @JoinColumn(name = "order_id")
    )
    @Column(name = "tag", nullable = false, length = 40)
    private Set<String> tags = new HashSet<>();

    @Version
    private long version;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            String orderNumber,
            Customer customer,
            Address billingAddress,
            Address shippingAddress) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.customer = Objects.requireNonNull(customer);
        this.billingAddress = Objects.requireNonNull(billingAddress);
        this.shippingAddress = Objects.requireNonNull(shippingAddress);
        this.status = OrderStatus.NEW;
        this.createdAt = Instant.now();
        this.total = new Money(BigDecimal.ZERO, "VND");
    }

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public Money getTotal() { return total; }
    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
    public long getVersion() { return version; }

    public void addLine(
            Product product,
            int quantity,
            Money unitPriceAtPurchase) {
        int nextLineNumber = lines.size() + 1;
        OrderLine line = new OrderLine(
            product,
            nextLineNumber,
            quantity,
            unitPriceAtPurchase
        );
        line.attachTo(this);
        lines.add(line);
        recalculateTotal();
    }

    public void removeLine(Long lineId) {
        OrderLine line = lines.stream()
            .filter(item -> Objects.equals(item.getId(), lineId))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException("Line not found"));

        lines.remove(line);
        line.detachFromOrder();
        recalculateTotal();
    }

    public void changeShippingAddress(Address address) {
        this.shippingAddress = Objects.requireNonNull(address);
    }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException("Only a new order can be paid");
        }
        status = OrderStatus.PAID;
    }

    private void recalculateTotal() {
        BigDecimal amount = lines.stream()
            .map(line -> line.subtotal().getAmount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        this.total = new Money(amount, "VND");
    }
}
```

Enum:

```java
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
```

This is a modeling example, not a complete implementation for every currency system. If an order can contain multiple currencies, currency conversion/validation rules are needed rather than summing all amounts directly.

## 16. Owning side and inverse side

In a bidirectional relationship, JPA defines an owning side. The owning side usually contains the foreign key mapping.

In the example:

```java
// Owning side: OrderLine
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private PurchaseOrder order;

// Inverse side: PurchaseOrder
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

`mappedBy = "order"` points to the **Java property name** on `OrderLine`, not the column name `order_id`.

### Why must both sides be updated?

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.attachTo(this);
}
```

Calling only `lines.add(line)` without setting `line.order` may not update the foreign key because `OrderLine` is the owning side.

Helper methods keep the object graph consistent and reduce errors during persist/flush.

## 17. @ManyToOne: usually the owning side

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Meaning:

- Many Orders can belong to one Customer.
- `customer_id` resides on the `purchase_orders` table.
- `optional = false` describes that the association must not be missing at the mapping level.
- `nullable = false` requires a non-null column in schema generated from the mapping.
- The actual foreign key must still exist in the database schema.

Do not use `cascade = REMOVE` from Order to Customer: deleting an order does not mean deleting the customer.

## 18. @OneToMany: child collection owned by the owner

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

`orphanRemoval = true` is appropriate when an `OrderLine` belongs to only one `PurchaseOrder` and removing a line from the aggregate means deleting the line row.

### Cascade and orphan removal are different

| Configuration | Meaning |
|---|---|
| `CascadeType.PERSIST` | Persisting parent can cascade persist to child |
| `CascadeType.MERGE` | Merging parent can cascade merge state to child |
| `CascadeType.REMOVE` | Removing parent can cascade remove to child |
| `orphanRemoval = true` | A child removed from the owner's association can be deleted on flush |
| `CascadeType.ALL` | Includes all standard cascade operations |

Do not choose `ALL` out of habit. Only cascade the lifecycle operations that domain ownership actually requires.

## 19. @OneToOne and shared primary key

An example where Customer has a dedicated Profile that does not exist independently:

```java
@Entity
public class CustomerProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @Column(name = "preferred_language", length = 10)
    private String preferredLanguage;

    protected CustomerProfile() {
    }
}
```

`@MapsId` indicates that Profile's primary key is derived from the Customer association. DDL usually has `customer_id` as both the primary key and foreign key.

### When to choose a shared key?

- Profile has the same identity as Customer.
- Profile has no independent lifecycle.
- Each Customer has at most one Profile.

If the two objects have independent identities or complex optional associations, a separate generated ID and a unique foreign key can be clearer.

## 20. @ManyToMany: use when the relationship has no attributes of its own

Simple user and role example:

```java
@ManyToMany
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id"),
    uniqueConstraints = @UniqueConstraint(
        name = "uk_user_role",
        columnNames = {"user_id", "role_id"}
    )
)
private Set<Role> roles = new HashSet<>();
```

If the relationship has its own attributes such as `assignedAt`, `assignedBy`, `quantity`, `status`, or ordering sequence, model the join table as an entity:

```text
User 1 --- * UserRole * --- 1 Role

UserRole:
  user_id
  role_id
  assigned_at
  assigned_by
```

An association entity makes lifecycle management, auditing, constraints, and concurrency clearer.

Avoid `cascade REMOVE` across `@ManyToMany` if both ends can be shared by multiple owners.

## 21. FetchType.LAZY and EAGER

Fetch strategy determines when an association is loaded.

| Mapping | Common JPA default | Design recommendation |
|---|---|---|
| `@ManyToOne` | EAGER | Declare LAZY and fetch per use case |
| `@OneToOne` | EAGER | Consider LAZY and verify provider behavior |
| `@OneToMany` | LAZY | Usually keep LAZY |
| `@ManyToMany` | LAZY | Usually keep LAZY |

Example:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
private Customer customer;
```

Do not switch all associations to EAGER to avoid `LazyInitializationException`. EAGER can load huge graphs, issue extra queries, or create N+1 along access paths.

### Fetch per use case

JPQL fetch join:

```java
select o
from PurchaseOrder o
join fetch o.customer
where o.id = :id
```

EntityGraph:

```java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("customer");

PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    id,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

Fetch plans should be based on API responses and query shapes. Do not fetch every collection at once; multiple to-many joins can severely multiply rows.

## 22. Constraints in Java and constraints in the database

The two layers of protection have different roles:

| Layer | Example | Role |
|---|---|---|
| Domain constructor/method | `quantity > 0` | Keep objects valid inside business flows |
| Bean Validation | `@NotBlank`, `@Positive` | Validate input/objects before writing |
| JPA mapping | `nullable = false`, `length` | Describe mapping/schema generation |
| Database constraint | `NOT NULL`, `UNIQUE`, `FK`, `CHECK` | Protect data across all writers/transactions |

Do not treat Bean Validation as a replacement for database constraints. Multiple application instances, SQL scripts, batch jobs, or other services may write to the same database.

## 23. Bean Validation on entities and value objects

Example:

```java
@Entity
public class Product {

    @NotBlank
    @Size(max = 50)
    @Column(nullable = false, length = 50)
    private String sku;

    @NotBlank
    @Size(max = 160)
    @Column(nullable = false, length = 160)
    private String name;
}
```

OrderLine:

```java
@Positive
@Column(nullable = false)
private int quantity;
```

Value object:

```java
@Embeddable
public class Money {

    @NotNull
    @Digits(integer = 15, fraction = 4)
    @Column(nullable = false, precision = 19, scale = 4)
    private BigDecimal amount;

    @NotBlank
    @Size(min = 3, max = 3)
    @Column(nullable = false, length = 3)
    private String currency;
}
```

For validation on embedded value objects to be applied from the owner, `@Valid` can be used:

```java
@Embedded
@Valid
private Money total;
```

Validation on persist/update depends on the Bean Validation provider and JPA integration/configuration. To guarantee protection across all write paths, still create corresponding DB constraints.

## 24. NOT NULL, UNIQUE, and FOREIGN KEY

### NOT NULL

```sql
display_name VARCHAR(120) NOT NULL
```

Ensures every row has a value. `@Column(nullable = false)` describes the mapping, but an actual migration is needed to create the constraint.

### UNIQUE

```sql
ALTER TABLE products
ADD CONSTRAINT uk_products_sku UNIQUE (sku);
```

Ensures SKUs do not collide within the table. With multi-tenancy, the unique key may need `(tenant_id, sku)`.

### FOREIGN KEY

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_purchase_orders_customer
FOREIGN KEY (customer_id) REFERENCES customers(id);
```

Ensures an order references an existing customer.

### CHECK

```sql
ALTER TABLE order_lines
ADD CONSTRAINT ck_order_lines_quantity_positive
CHECK (quantity > 0);
```

Ensures quantity is always positive even when rows are written by SQL outside Hibernate.

## 25. Constraints in JPA mappings and DDL migrations

A mapping:

```java
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_sku",
        columnNames = "sku"
    ),
    indexes = @Index(
        name = "ix_products_active_name",
        columnList = "active, name"
    )
)
```

Annotations can assist schema generation, but production schemas should normally be managed by a migration tool such as Flyway/Liquibase.

Example migration:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(160) NOT NULL,
    price_amount NUMERIC(19, 4) NOT NULL,
    price_currency VARCHAR(3) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uk_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_price_nonnegative
        CHECK (price_amount >= 0)
);

CREATE INDEX ix_products_active_name
    ON products(active, name);
```

Column names, data types, defaults, checks, and indexes must match the mapping/DB dialect. Do not use `ddl-auto=update` as a production schema migration strategy.

## 26. Unique constraints and race conditions

A service may check beforehand:

```java
if (repository.existsBySku(sku)) {
    throw new DuplicateSkuException(sku);
}
repository.save(product);
```

However, two concurrent transactions can both observe that the SKU does not exist yet and both insert. Only a database unique constraint protects the invariant in this race.

Handling:

1. Check early to return a friendly error.
2. Still create the unique constraint in the DB.
3. Catch and translate the unique violation into an appropriate domain/API error.
4. Do not continue using a transaction that has been marked rollback-only after a constraint failure.

Pre-checking is for user experience; the constraint is for data protection.

## 27. @Version and optimistic locking

An entity can be updated by multiple transactions. Add a version:

```java
@Version
private long version;
```

Hibernate uses the version in UPDATE to detect stale writes. The SQL pattern is typically similar to:

```sql
UPDATE purchase_orders
SET status = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If the row count is 0 because the version changed, the provider detects an optimistic locking conflict.

Version does not replace unique/FK/check constraints. It protects concurrent updates of a single entity, not all cross-table invariants.

## 28. Cascade is an ownership decision, not a code-saving convenience

For example, `PurchaseOrder` owns `OrderLine`:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines;
```

You can cascade persist/merge to lines because they belong to the Order's lifecycle.

However, `Customer` and `Product` are shared:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@ManyToOne(fetch = FetchType.LAZY)
private Product product;
```

Do not cascade REMOVE from `OrderLine` to `Product` or from `Order` to `Customer`. Deleting an order must not delete customers/products used by other orders.

### Reference decision table

| Association | Persist cascade | Remove cascade | Orphan removal |
|---|---:|---:|---:|
| Order → exclusively owned OrderLine | Possible | Possible | Usually appropriate |
| OrderLine → shared Product | Usually no | No | No |
| Order → shared Customer | Usually no | No | No |
| Customer → embedded Address | No cascade needed | No | No |

With embedded values, there is no separate entity lifecycle to cascade.

## 29. Entity deletion and database ON DELETE

`orphanRemoval = true` is semantics on the association owner: a child removed from the relationship can be deleted at flush.

`ON DELETE CASCADE` is database behavior when a parent row is deleted.

The two mechanisms are not identical:

- JPA orphan removal depends on entity relationship state.
- DB `ON DELETE CASCADE` can delete children without Hibernate directly managing each entity.
- An open Persistence Context can hold stale state after a database-side cascade.
- Audit/entity callbacks may not run as they would for a managed per-child remove.

Choose a clear strategy and test both SQL/database state and cache/persistence-context effects.

## 30. Many-to-many with a join entity when metadata is needed

Suppose an Order has coupons. If it is purely a link between two entities with no attributes, `@ManyToMany` might suffice.

However, if you need to store when the coupon was applied, discount amount, who applied it, or coupon status, create an `OrderCoupon` entity:

```java
@Entity
@Table(
    name = "order_coupons",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_coupon",
        columnNames = {"order_id", "coupon_id"}
    )
)
public class OrderCoupon {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "coupon_id", nullable = false)
    private Coupon coupon;

    @Column(name = "applied_at", nullable = false)
    private Instant appliedAt;

    @Embedded
    private Money discount;
}
```

A join entity turns the relationship into a domain concept that can be validated, audited, versioned, and queried independently.

## 31. @MapsId when a foreign key is also part of the primary key

Another case is `OrderLine` using a composite key containing the order ID:

```java
@Embeddable
public class OrderLineKey implements Serializable {

    private Long orderId;
    private Integer lineNumber;

    // no-arg constructor, getters, equals and hashCode
}
```

Entity:

```java
@Entity
public class OrderLine {

    @EmbeddedId
    private OrderLineKey id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;
}
```

`@MapsId("orderId")` links the `orderId` attribute of the embedded key to the association's primary key. This is a useful mapping when a child's key depends on the parent's identity.

Because a composite key may be completed once the parent has an ID, control when the key is created and do not mutate it after the entity is persistent or placed in a hash collection.

## 32. Business constraints related to totals

`PurchaseOrder.total` can be computed from `OrderLine`:

```java
private void recalculateTotal() {
    BigDecimal amount = lines.stream()
        .map(line -> line.subtotal().getAmount())
        .reduce(BigDecimal.ZERO, BigDecimal::add);
    this.total = new Money(amount, "VND");
}
```

However, if the database allows SQL outside the application to update `OrderLine`, `total` can drift out of sync.

Options:

1. Do not store total; calculate it when querying/reporting.
2. Store total and only update through the aggregate service/transaction.
3. Use a DB trigger/generated column when semantics fit.
4. Use an asynchronous projection/read model and accept controlled eventual consistency.

Do not automatically treat `@Formula` as a persisted writable column. Hibernate `@Formula` is a Hibernate-specific read expression, not an ordinary persisted field.

## 33. Null semantics and optional associations

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "sales_rep_id", nullable = true)
private SalesRepresentative salesRep;
```

If an association is optional:

- The mapping should reflect optionality.
- The column must allow null.
- Business logic must handle having no sales rep.
- Queries must pick INNER or LEFT join according to semantics.

Do not use `optional=false` when the schema allows null or the domain permits no association. Inconsistency causes failures in both validation and query results.

## 34. Fetch joins and duplicate rows with to-many relationships

Query:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

This can retrieve Order and Lines in one query. However, fetching multiple collections at the same time can multiply SQL rows by the product of collection sizes.

With pagination on a to-many fetch join, database pagination may not correspond to the number of root entities. You should:

- Page IDs first.
- Fetch the graph for that set of IDs afterward.
- Use batch fetching or DTO projections.
- Inspect SQL and result rows.

Do not turn all associations EAGER just to avoid queries.

## 35. Designing the corresponding schema migration

A condensed DDL for the model:

```sql
CREATE SEQUENCE customer_seq START WITH 1 INCREMENT BY 50;
CREATE SEQUENCE product_seq START WITH 1 INCREMENT BY 50;
CREATE SEQUENCE purchase_order_seq START WITH 1 INCREMENT BY 50;
CREATE SEQUENCE order_line_seq START WITH 1 INCREMENT BY 50;

CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    street VARCHAR(180) NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20),
    country_code VARCHAR(2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uk_customers_email UNIQUE(email)
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(160) NOT NULL,
    price_amount NUMERIC(19, 4) NOT NULL,
    price_currency VARCHAR(3) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uk_products_sku UNIQUE(sku),
    CONSTRAINT ck_products_price_nonnegative
        CHECK(price_amount >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    billing_street VARCHAR(180) NOT NULL,
    billing_city VARCHAR(100) NOT NULL,
    billing_postal_code VARCHAR(20),
    billing_country_code VARCHAR(2) NOT NULL,
    shipping_street VARCHAR(180) NOT NULL,
    shipping_city VARCHAR(100) NOT NULL,
    shipping_postal_code VARCHAR(20),
    shipping_country_code VARCHAR(2) NOT NULL,
    total_amount NUMERIC(19, 4) NOT NULL,
    total_currency VARCHAR(3) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uk_purchase_orders_order_number UNIQUE(order_number),
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY(customer_id) REFERENCES customers(id),
    CONSTRAINT ck_purchase_orders_status
        CHECK(status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED')),
    CONSTRAINT ck_purchase_orders_total_nonnegative
        CHECK(total_amount >= 0)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_amount NUMERIC(19, 4) NOT NULL,
    unit_price_currency VARCHAR(3) NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY(order_id) REFERENCES purchase_orders(id),
    CONSTRAINT fk_order_lines_product
        FOREIGN KEY(product_id) REFERENCES products(id),
    CONSTRAINT uk_order_line_number UNIQUE(order_id, line_number),
    CONSTRAINT ck_order_lines_quantity_positive CHECK(quantity > 0),
    CONSTRAINT ck_order_lines_price_nonnegative
        CHECK(unit_price_amount >= 0)
);

CREATE TABLE purchase_order_tags (
    order_id BIGINT NOT NULL,
    tag VARCHAR(40) NOT NULL,
    CONSTRAINT fk_order_tags_order
        FOREIGN KEY(order_id) REFERENCES purchase_orders(id),
    CONSTRAINT uk_order_tag UNIQUE(order_id, tag)
);

CREATE INDEX ix_purchase_orders_customer_created
    ON purchase_orders(customer_id, created_at);

CREATE INDEX ix_order_lines_product
    ON order_lines(product_id);
```

This DDL is an example for PostgreSQL and must be adapted to naming strategies, sequence allocation, timestamp types, schema versions, and actual fields. If `allocationSize = 50`, the sequence increment must be compatible with how Hibernate allocates IDs and the generator configuration.

## 36. Mapping annotations do not manage the production schema

In local environments, `spring.jpa.hibernate.ddl-auto=create` or `update` can be convenient for experimentation.

Production should:

- Manage DDL with versioned migrations.
- Review constraints/indexes like code.
- Deploy migrations in an order compatible with the application.
- Inspect existing data before adding NOT NULL/UNIQUE.
- Have a backfill and rollback/forward-fix plan.

For example, adding a unique constraint when old data has duplicates will fail. Resolve duplicates before the migration.

## 37. Repositories and services: where to place the transaction boundary

Repositories focus on data access:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByOrderNumber(String orderNumber);
}
```

Services execute use cases:

```java
@Service
public class PlaceOrderService {

    private final CustomerRepository customers;
    private final ProductRepository products;
    private final PurchaseOrderRepository orders;

    public PlaceOrderService(
            CustomerRepository customers,
            ProductRepository products,
            PurchaseOrderRepository orders) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public Long place(PlaceOrderCommand command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(() -> new CustomerNotFoundException(
                command.customerId()
            ));

        PurchaseOrder order = new PurchaseOrder(
            command.orderNumber(),
            customer,
            command.billingAddress(),
            command.shippingAddress()
        );

        for (PlaceOrderLine line : command.lines()) {
            Product product = products.findById(line.productId())
                .orElseThrow(() -> new ProductNotFoundException(
                    line.productId()
                ));

            if (!product.isActive()) {
                throw new InactiveProductException(product.getSku());
            }

            order.addLine(
                product,
                line.quantity(),
                product.getCurrentPrice()
            );
        }

        orders.save(order);
        return order.getId();
    }
}
```

This is a use-case skeleton: command constructors/exceptions/repositories must be defined in the project. Cascade PERSIST from `PurchaseOrder` to `OrderLine` allows saving children; `Customer` and `Product` are loaded as managed and referenced, not cascade-removed.

Do not call `save()` for every field update on a managed entity. Inside a transaction, dirty checking writes changes on flush/commit.

## 38. Validation before creating an aggregate

Command:

```java
public record PlaceOrderLine(
    @NotNull Long productId,
    @Positive int quantity
) {}

public record PlaceOrderCommand(
    @NotBlank String orderNumber,
    @NotNull Long customerId,
    @NotEmpty List<@Valid PlaceOrderLine> lines,
    @NotNull @Valid Address billingAddress,
    @NotNull @Valid Address shippingAddress
) {}
```

Validation at the API boundary provides early feedback. Domain methods still need to protect important invariants so internal use cases cannot construct invalid objects.

Database constraints protect data against all writers. The three layers have distinct purposes and complement one another.

## 39. Testing mappings with @DataJpaTest

Tests should verify that entities/value objects/relationships are saved and reloaded accurately:

```java
@DataJpaTest
class PurchaseOrderMappingTest {

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void persistsEmbeddedValuesAndRelationships() {
        Customer customer = new Customer(
            "buyer@example.test",
            "Buyer",
            new Address("12 Main Street", "Da Nang", "550000", "VN")
        );
        Product product = new Product(
            "SKU-100",
            "Keyboard",
            new Money(new BigDecimal("500000"), "VND")
        );

        entityManager.persist(customer);
        entityManager.persist(product);

        PurchaseOrder order = new PurchaseOrder(
            "ORD-2026-001",
            customer,
            customer.getAddress(),
            new Address("25 New Street", "Hue", "530000", "VN")
        );

        order.addLine(
            product,
            2,
            product.getCurrentPrice()
        );

        entityManager.persist(order);
        entityManager.flush();

        Long orderId = order.getId();
        entityManager.clear();

        PurchaseOrder actual =
            entityManager.find(PurchaseOrder.class, orderId);

        assertThat(actual.getOrderNumber()).isEqualTo("ORD-2026-001");
        assertThat(actual.getCustomer().getEmail())
            .isEqualTo("buyer@example.test");
        assertThat(actual.getLines()).hasSize(1);
        assertThat(actual.getLines().get(0).getQuantity()).isEqualTo(2);
        assertThat(actual.getTotal().getAmount())
            .isEqualByComparingTo("1000000");
    }
}
```

In real tests, `getLines()` may be lazy and requires the test transaction to still be open. `@DataJpaTest` usually wraps tests in a transaction and rolls back at the end; flush/clear helps verify a round-trip within that transaction.

## 40. Testing orphan removal

```java
@Test
void removingOrderLineDeletesOwnedChild() {
    // Persist customer, product, order and one line first.
    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();
    Long lineId = order.getLines().get(0).getId();

    order.removeLine(lineId);
    entityManager.flush();
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertThat(reloaded.getLines())
        .noneMatch(line -> line.getId().equals(lineId));
}
```

The test needs complete fixtures and actual helper methods. A JDBC count query can be added to verify that the child row was deleted within the current transaction.

## 41. Testing unique constraints and foreign keys

Bean Validation or service pre-checks are not enough to test DB constraints. An integration test can intentionally insert a duplicate SKU or a non-existent foreign key and flush:

```java
entityManager.persist(new Product(
    "SKU-DUP",
    "First",
    new Money(new BigDecimal("10"), "VND")
));
entityManager.flush();

entityManager.persist(new Product(
    "SKU-DUP",
    "Second",
    new Money(new BigDecimal("20"), "VND")
));

assertThatThrownBy(entityManager::flush)
    .isInstanceOf(RuntimeException.class);
```

The actual exception may be wrapped by Hibernate/Spring. After a constraint failure, the transaction may be rollback-only; isolate failure scenarios in separate tests and do not continue using the context normally.

## 42. Testing optimistic locking

A concurrency test needs two separate Persistence Contexts/transactions:

```text
Transaction A loads version 3
Transaction B loads version 3

A changes status and commits -> version 4
B changes status and tries to commit using version 3

B receives optimistic locking conflict
```

Do not simulate two transactions using two references within the same Persistence Context, because the first-level identity map will return the same managed object.

## 43. Testing equals/hashCode for entities and value objects

Entities and value objects have different equality semantics:

- Entity: by persistent identity or immutable natural key.
- Value object: by all constituent values.

Address example:

```java
Address first =
    new Address("12 Main Street", "Da Nang", "550000", "VN");
Address second =
    new Address("12 Main Street", "Da Nang", "550000", "VN");

assertThat(first).isEqualTo(second);
assertThat(first.hashCode()).isEqualTo(second.hashCode());
```

For entities with generated IDs, do not let `hashCode` change when the ID is assigned if the entity might already be inside a `HashSet`. Proxy equality should be tested according to your Hibernate version/hierarchy strategy.

## 44. Testing enum mapping and avoiding ordinal

Use:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

String mapping stores enum names, which are readable and independent of declaration order. However, renaming an enum still requires a schema/data migration.

Avoid `EnumType.ORDINAL` for long-lived business statuses because adding/inserting enum constants can alter the meaning of old data.

If you need a stable DB-stored code separate from the enum name, use an `AttributeConverter`.

## 45. Testing fetch strategy and query count

A correct mapping does not automatically mean efficient queries.

Test these use cases:

- Load Order header only.
- Load Order detail with Customer.
- Load Order detail with Lines and Product.
- Search page needing only DTO fields.

Use SQL logging/Hibernate Statistics to observe query counts, but do not assert verbatim SQL unless the test genuinely requires a SQL contract. Measure query plans on the target DB vendor for performance tests.

## 46. Verifying schema migrations against mappings

Common types of drift:

- Column is nullable in the DB while the mapping considers it required.
- Money precision/scale mismatch.
- Unique constraint missing tenant scope.
- Missing foreign key or referencing the wrong column.
- Enum column length is insufficient.
- Sequence increment does not match allocation size.
- Missing indexes on frequently used foreign keys/filters.
- Check constraint does not reflect the domain.

Review migration DDL and mappings together. `ddl-auto=validate` in an appropriate environment can catch some schema differences, but does not replace verifying all constraints/indexes/behaviors.

## 47. Decisions that commonly cause errors

| Mistaken decision | Consequence |
|---|---|
| Using `@Entity` for every class | Creates unnecessary tables/identities |
| Using mutable email as primary/equality key | Updating email causes identity/collection issues |
| Using `@Embedded` without overriding columns when embedded twice | Column collision or confusing schema |
| Using `ElementCollection` for objects with independent lifecycles | Hard to reference/audit/version separately |
| Using `ManyToMany` when the join has metadata | Nowhere to put association state |
| Putting cascade REMOVE on shared Customer/Product | Can delete data referenced by multiple orders |
| Updating only the inverse collection | Owning-side foreign key does not change |
| Fetching every association EAGER | Large graphs, N+1, or heavy queries |
| No FK/unique/check in the DB | Other writers can create invalid data |
| Using Bean Validation only | Does not protect write paths outside the application |
| Omitting `@Version` when optimistic locking is needed | Lost updates can go undetected |
| Using `BigDecimal.equals` without considering scale | Money 10.0 and 10.00 treated as unequal |
| Changing hash key while entity is in a Set | `contains`/`remove` can fail |
| Using `ddl-auto=update` as production migration | Uncontrolled schema changes |

## 48. Process for designing a persistence model

```mermaid
flowchart TD
    A["Read use cases and domain rules"] --> B["Identify Entities and identity"]
    B --> C["Identify Value Objects"]
    C --> D["Design associations and ownership"]
    D --> E["Choose cascade, orphan removal, and fetch"]
    E --> F["Define validation and DB constraints"]
    F --> G["Write mappings and migration DDL"]
    G --> H["Write repository/service transactions"]
    H --> I["Test persist, reload, update, delete"]
    I --> J["Test constraints and concurrency"]
    J --> K["Observe SQL/fetch plans on target DB"]
```

This sequence ensures annotations reflect the domain instead of letting the database schema dictate the business model backward.

## 49. Practice exercise 1: designing the Order domain

Create the classes `Customer`, `Product`, `PurchaseOrder`, `OrderLine`, `Address`, and `Money`.

Requirements:

1. Identify which classes are entities.
2. Identify which classes are value objects.
3. Choose generated ID or natural key for each entity.
4. Map `Address` and `Money` with `@Embeddable`.
5. Map Product/Customer associations with `@ManyToOne`.
6. Map Order → OrderLine with `@OneToMany`.
7. Write helper methods `addLine`/`removeLine` updating both sides.
8. Store the unit price snapshot at the time of purchase.

## 50. Practice exercise 2: mapping multiple embedded values

1. Embed `Address` into `Customer`.
2. Embed `billingAddress` and `shippingAddress` into `PurchaseOrder`.
3. Embed `Money` into `Product.currentPrice`.
4. Embed `Money` into `PurchaseOrder.total`.
5. Use `@AttributeOverrides` to name columns.
6. Create the corresponding migration DDL.
7. Persist/flush/clear/reload and assert every field.

## 51. Practice exercise 3: relationships and ownership

1. Map `PurchaseOrder.customer`.
2. Map `OrderLine.order` and `OrderLine.product`.
3. Map `PurchaseOrder.lines` with `mappedBy`.
4. Write add/remove helpers.
5. Choose cascade PERSIST/MERGE.
6. Enable `orphanRemoval` if lines belong exclusively to the order.
7. Test the owning side using a JDBC query on the foreign key.
8. Remove a line and confirm the child row is deleted.

## 52. Practice exercise 4: constraints

Create the constraints:

- Unique customer email.
- Unique product SKU.
- Unique order number globally or per tenant.
- OrderLine `quantity > 0`.
- Non-negative Money amount if required by the domain.
- FK Order → Customer.
- FK OrderLine → Order/Product.
- Unique `(order_id, line_number)`.

Test:

1. Duplicate SKU.
2. Duplicate order number.
3. Quantity equal to 0.
4. Non-existent foreign key.
5. Concurrent insert with the same unique key.

## 53. Practice exercise 5: cascade and orphan removal

1. Persist an Order with two Lines.
2. Confirm cascade persist.
3. Remove one Line via the aggregate method.
4. Flush/clear/reload.
5. Confirm the Line was deleted.
6. Delete the Order and confirm Lines are handled according to the chosen lifecycle.
7. Confirm Product and Customer still exist.

## 54. Practice exercise 6: fetch plans

Write three queries:

1. Order header fetching only scalar fields.
2. Order detail fetching Customer and Lines.
3. Search page using DTO projection.

Compare SQL statements, rows returned, memory, and pagination behavior. Do not fetch two large collections in the same query if unnecessary.

## 55. Practice exercise 7: optimistic locking

1. Add `@Version` to `PurchaseOrder`.
2. Open two transactions.
3. Load the same Order in both transactions.
4. Update and commit the first transaction.
5. Update/commit the second transaction.
6. Confirm an optimistic locking conflict.
7. Design how to report the conflict to the client.

## 56. Practice exercise 8: mappings and schema migrations

1. Write migrations creating sequences/tables.
2. Create NOT NULL/UNIQUE/FK/CHECK constraints.
3. Create indexes for query paths.
4. Run Hibernate schema validation.
5. Run Testcontainers with the same DB vendor.
6. Persist/reload/update/delete fixtures.
7. Verify DDL does not drift from mappings.

## 57. Self-check questions

1. How does an Entity differ from a Value Object in identity?
2. Why should `Customer` and `Address` not be modeled the same way?
3. When is a natural key suitable as an identity?
4. Why is email usually not an immutable key?
5. How does SEQUENCE differ from IDENTITY in when IDs are assigned?
6. When do you use `@EmbeddedId`?
7. Why does a composite key need `equals`/`hashCode`?
8. How does `@Embeddable` differ from `@Embedded`?
9. What problem does `@AttributeOverride` solve?
10. When do you use `@ElementCollection`?
11. When should a value object become an entity?
12. Why can `OrderLine` be a child entity?
13. What is the owning side?
14. What name does `mappedBy` point to?
15. Why must both sides of a bidirectional relationship be updated?
16. Which table usually holds the foreign key for `@ManyToOne`?
17. When is `orphanRemoval` appropriate?
18. Why is cascade REMOVE dangerous for `Product`/`Customer`?
19. When do you use `@MapsId`?
20. When should a join entity be used instead of `ManyToMany`?
21. Why is LAZY usually a good choice for associations?
22. Why does EAGER not completely solve N+1?
23. How does Bean Validation differ from database constraints?
24. Why does an `exists` pre-check not replace `UNIQUE`?
25. What does a `CHECK` constraint protect?
26. What kind of error does `@Version` detect?
27. Why does version not replace foreign key/unique constraints?
28. Why do we need to snapshot the price at the time of purchase?
29. How does `BigDecimal.equals` differ from `compareTo`?
30. Why is testing flush/clear/reload useful?
31. Why does `@DataJpaTest` rollback not prove commit visibility?
32. Why is a migration tool needed in production?

**Hints:** (1) entities have identity, value objects are by value; (2) Customer exists independently, Address belongs to owner; (3) unique and immutable; (4) users change emails; (5) sequence can allocate before insert, identity needs insert; (6) multi-field key; (7) key value semantics; (8) type vs usage; (9) override column mapping; (10) collection of values belonging to owner; (11) needs independent identity/lifecycle/reference/audit; (12) has its own row, Product association, and lifecycle; (13) side that writes the FK; (14) Java field on the other side; (15) keep graph and FK consistent; (16) the many-to-one table; (17) child belongs exclusively to owner; (18) deletes shared entities; (19) PK depends on association; (20) association has metadata; (21) load only when needed; (22) can emit extra queries; (23) app validation vs protecting all writers; (24) race condition; (25) column-level invariants; (26) stale concurrent update; (27) protects different invariants; (28) price history; (29) scale; (30) avoid L1 cache masking state; (31) transaction still rolls back; (32) versioned/reviewed schema changes.

## 58. Principles to remember

1. **Entities have identity; value objects have equality by value.** Do not create an entity/table for every Java class.
2. **Choose a stable surrogate key for an entity when natural keys can change.** A natural key must be unique, meaningful, and immutable per the domain.
3. **Composite keys need a key class with consistent `equals`/`hashCode`.** Do not change key components once persistent.
4. **`@Embeddable` describes a value type; `@Embedded` places that value into the owner.** Use `@AttributeOverride` when embedding multiple fields of the same type.
5. **`@ElementCollection` fits values owned by the owner.** If elements need independent identity/lifecycle/references/auditing, consider an entity.
6. **The owning side determines the foreign key.** `mappedBy` references the Java field/property of the owning side.
7. **Helper methods should update both sides of a bidirectional association.**
8. **Cascades reflect ownership.** Do not cascade REMOVE to shared `Customer`/`Product`.
9. **`orphanRemoval` fits children owned exclusively by an aggregate owner.** It differs from database `ON DELETE CASCADE`.
10. **LAZY and per-use-case fetch plans help control the graph.** Do not use global EAGER to dodge session errors.
11. **Bean Validation and domain methods protect the application; database constraints protect against all writers.**
12. **Pre-checks do not replace UNIQUE/FK/CHECK constraints** because race conditions still exist.
13. **`@Version` detects stale updates**, but does not replace other constraints.
14. **Snapshot prices/addresses when business history requires it** instead of always reading current values from related entities.
15. **Manage the schema with versioned migrations.** Mapping annotations do not replace reviewing production DDL.
16. **Test persist, flush, clear, reload, update, delete, cascade, constraints, and concurrency** on an appropriate database.

A good persistence model starts from the identity and lifecycle of objects in the domain. Entities are mapped by primary keys; value objects are embedded or stored in auxiliary collections; associations make the owning side and ownership clear; constraints protect invariants in the database. When these four parts align, Hibernate can manage the object graph and synchronize data without creating unexpected side effects. Use the Order practice exercise as a template, then adapt identity, relationships, fetch plans, and constraints to your application's actual business rules.

### Official References

- [Hibernate ORM User Guide — Mapping entities](https://docs.hibernate.org/orm/current/userguide/html_single/)
- [Hibernate ORM User Guide — Embeddables and collections](https://docs.hibernate.org/orm/current/userguide/html_single/)
- [Hibernate ORM User Guide — Associations](https://docs.hibernate.org/orm/current/userguide/html_single/)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — Entity](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/entity)
- [Jakarta Persistence API — Embeddable](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/embeddable)
- [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/)
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/)
- [Flyway Documentation](https://documentation.red-gate.com/flyway)
- [Testcontainers for Java](https://java.testcontainers.org/)

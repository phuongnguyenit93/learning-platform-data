# Handling Nested Classes and Enclosing Instance Requirements

When designing Java models for Jackson to read JSON, you must distinguish a **static nested class** from a **non-static member inner class**. Both declarations may look similar in source code, yet they differ in how objects are instantiated. A static nested class can be instantiated independently; a non-static inner class is always bound to a specific instance of its enclosing class.

This distinction matters during deserialization. Jackson databind usually constructs target objects via a constructor or creator it can invoke. For a non-static inner class, the bytecode constructor requires a reference to the enclosing instance. Nested JSON only describes data structure; it does not supply that Java reference. As a result, Jackson cannot generally construct an inner object as a standalone POJO in all cases.

For DTOs used with JSON, the simplest and most maintainable choice is usually a top-level class or a `static` nested class. If you must work with a legacy inner class requiring an enclosing instance, the application must create the outer instance first and provide an explicit way to instantiate the inner object, such as updating an existing instance or writing a custom deserializer.

## 1. Distinguishing Types of Nested Classes in Java

Java allows declaring a class inside another class. However, not every class written inside another class has the same semantics.

| Kind | Characteristics | Needs Enclosing Instance to Create Object? |
|---|---|---|
| Top-level class | Declared directly in a package. | No. |
| Static nested class | Declared inside another class with the `static` keyword. | No. |
| Non-static member inner class | Declared inside another class without `static`. | Yes. |
| Local class | Declared inside a method or block. | May capture local variables/context; unsuitable as a public DTO. |
| Anonymous class | Unnamed class, usually instantiated in an expression. | Depends on creation context; unsuitable as a JSON exchange type. |

Example:

```java
public class Order {
    private String orderId;

    // Static nested class: does not need an Order instance to instantiate.
    public static class LineItem {
        private String sku;
        private int quantity;
    }

    // Non-static inner class: requires a specific Order instance.
    public class AuditInfo {
        private String createdBy;
    }
}
```

The two instantiation styles differ:

```java
Order.LineItem line = new Order.LineItem();

Order order = new Order();
Order.AuditInfo audit = order.new AuditInfo();
```

For `LineItem`, the outer class name is merely part of the type name. A `LineItem` object does not need a specific `Order` object. For `AuditInfo`, the `order.new AuditInfo()` syntax explicitly indicates the enclosing instance to which the inner object is attached.

### 1.1. Static Nested Classes Resemble Top-Level Classes

A static nested class has no implicit `this` reference to an instance of the outer class. It can access static members of the enclosing class, but to use instance state it must receive an explicit reference.

```java
public class Customer {
    private String customerCode;

    public static class Address {
        private String city;
        private String country;
    }
}
```

Jackson can instantiate `Customer.Address` under standard POJO rules, provided constructor, visibility, and properties are configured appropriately. No `Customer` instance is needed just to create `Address`.

### 1.2. Non-Static Inner Classes Hold an Enclosing Instance

A non-static inner class can directly access instance members of the outer class:

```java
public class Order {
    private final String orderId;

    public Order(String orderId) {
        this.orderId = orderId;
    }

    public class AuditInfo {
        public String orderReference() {
            return orderId;
        }
    }
}
```

`AuditInfo` can read `orderId` without taking it as a method parameter because Java binds it to the `Order` that created it. This is convenient for certain domain models, yet it prevents `AuditInfo` from being an independent object constructible solely from JSON fields.

## 2. Why Does Jackson Need an Enclosing Object?

When compiling a non-static inner class, the Java compiler encodes the enclosing instance reference in the class structure. At the bytecode level, the inner class constructor includes an implicit parameter of the enclosing class type.

Source example:

```java
public class Envelope {
    public class Payload {
        private String value;

        public Payload() {
        }
    }
}
```

Conceptually, the compiled constructor takes a form similar to:

```text
Envelope$Payload(Envelope enclosingInstance)
```

This parameter is compiler-managed, not a developer-declared parameter matching a JSON property. To create `Payload`, the JVM must have an `Envelope` instance to attach it to.

Meanwhile, a standard databinding call:

```java
Envelope.Payload payload = mapper.readValue(
    json,
    Envelope.Payload.class
);
```

only supplies the target type `Envelope.Payload`. The JSON does not tell Jackson which `Envelope` instance to use, and `ObjectMapper` cannot invent an enclosing instance with valid business state on its own. Thus, the default POJO construction mechanism lacks the information needed to instantiate the inner object.

The exact error message depends on the Jackson version and mapping path, but it is typically a definition or instantiation error, such as `InvalidDefinitionException` noting that a non-static inner class cannot be instantiated in the usual way. Do not rely on exact exception wording; diagnose the root cause from the class and constructor structure.

### 2.1. Nested JSON Does Not Mean a Java Inner Class

JSON can represent nested objects:

```json
{
  "orderId": "O-100",
  "audit": {
    "createdBy": "system"
  }
}
```

This is purely a data relationship: the outer object has an `audit` property whose value is a JSON object. JSON has no concept of an enclosing instance, `this$0`, or a reference to an existing Java object.

Accordingly, a nested JSON object maps naturally to a static nested class or a top-level class. It does not by itself satisfy the requirement to construct a non-static inner class.

### 2.2. Having a No-Arg Constructor in Source Is Not Enough

In the earlier example, `Payload()` looks like a no-arg constructor. Yet in bytecode, it still takes the enclosing instance. Jackson cannot invoke it as an independent POJO's no-arg constructor.

Adding setters, changing field visibility, adding `@JsonProperty`, or enabling field visibility does not remove the enclosing instance parameter. Those annotations configure property mapping; they do not manufacture the required outer object.

### 2.3. `@JsonCreator` Does Not Supply an Enclosing Instance Automatically

`@JsonCreator` helps Jackson pick a constructor or factory method to create an object and bind parameters to JSON data. It works well for immutable classes, but it does not locate or synthesize an enclosing instance for a non-static inner class.

If the model truly requires an enclosing instance, that instance must be supplied via an explicit instantiation mechanism. For most DTOs, switching to a static nested class or top-level class is simpler and less version-dependent.

## 3. Preferred Option: Convert DTOs to Static Nested Classes

If a nested class only groups request/response types related to an outer class, declare it as `static`.

```java
public class OrderDto {
    private String orderId;
    private List<LineDto> lines;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public List<LineDto> getLines() {
        return lines;
    }

    public void setLines(List<LineDto> lines) {
        this.lines = lines;
    }

    public static class LineDto {
        private String sku;
        private int quantity;

        public String getSku() {
            return sku;
        }

        public void setSku(String sku) {
            this.sku = sku;
        }

        public int getQuantity() {
            return quantity;
        }

        public void setQuantity(int quantity) {
            this.quantity = quantity;
        }
    }
}
```

Corresponding JSON:

```json
{
  "orderId": "O-100",
  "lines": [
    { "sku": "BOOK-01", "quantity": 2 },
    { "sku": "PEN-02", "quantity": 5 }
  ]
}
```

Deserialization:

```java
ObjectMapper mapper = new ObjectMapper();
OrderDto order = mapper.readValue(json, OrderDto.class);

OrderDto.LineDto firstLine = order.getLines().get(0);
System.out.println(firstLine.getSku());
```

Jackson can instantiate `OrderDto` and each `LineDto` via standard databinding. The nesting relationship is expressed by the `lines` property without a hidden enclosing instance inside each `LineDto`.

### 3.1. When to Use Top-Level DTOs

A static nested class works well when the type is meaningful mainly within a group of DTOs. A top-level class works better when the type is reused widely across multiple services, modules, or APIs. Both avoid an implicit enclosing instance.

| Criterion | Static Nested DTO | Top-Level DTO |
|---|---|---|
| Scope of use | Tied primarily to a request/response group. | Used across multiple areas. |
| Source organization | Groups related types in one file/class. | Each type has its own name and file. |
| Jackson instantiation | No enclosing instance needed. | No enclosing instance needed. |
| Reusability | Reusable, though type name is scoped to enclosing class. | Easy to import and reuse independently. |

### 3.2. Nested Records

A member record declared inside a class is implicitly static in Java. Therefore, nested records do not retain an enclosing instance like ordinary member inner classes.

```java
public class OrderDtos {
    public record Line(String sku, int quantity) {
    }

    public record Order(String orderId, List<Line> lines) {
    }
}
```

A suitable Jackson version can support records through the corresponding creator mechanism. Ensure your project's JDK and Jackson versions support records; being static does not automatically satisfy other constructor or module requirements.

## 4. Using `@JsonCreator` for Immutable Static Nested Classes

Not every DTO needs a no-arg constructor and setters. A static nested class can be immutable, using `final` fields and `@JsonCreator`:

```java
public class ApiModels {
    public static class Address {
        private final String city;
        private final String country;

        @JsonCreator
        public Address(
            @JsonProperty("city") String city,
            @JsonProperty("country") String country
        ) {
            this.city = city;
            this.country = country;
        }

        public String getCity() {
            return city;
        }

        public String getCountry() {
            return country;
        }
    }
}
```

Jackson can read JSON field names, invoke the creator, and construct `ApiModels.Address` without an `ApiModels` instance. This is suitable when grouping types by namespace while retaining standalone object creation.

`@JsonCreator` must be paired with parameters clearly bound to property names. In Jackson 2.x, `@JsonProperty` on parameters is explicit and readable. Parameter-name modules or compiler metadata can also participate in appropriate setups, though implicit metadata should not be relied upon when contracts need stability.

## 5. If You Must Keep a Non-Static Inner Class

Some legacy models or domain objects intentionally use inner classes because the inner object needs access to the outer object's state. In such cases, distinguish two situations:

1. The application already has the outer instance and only needs to populate an inner instance created from that outer object.
2. Jackson must create the inner instance while deserializing a nested property; in that case, supply the enclosing instance through a custom mechanism.

Do not expect `ObjectMapper` to guess the outer instance from the JSON structure.

### 5.1. Create the Inner Instance First, Then Update with `readerForUpdating`

If the inner class has updatable setters or fields, the application can instantiate it using Java syntax and ask Jackson to update that instance:

```java
public class Invoice {
    private final String invoiceId;

    public Invoice(String invoiceId) {
        this.invoiceId = invoiceId;
    }

    public class Note {
        private String text;

        public void setText(String text) {
            this.text = text;
        }

        public String getText() {
            return text;
        }

        public String invoiceReference() {
            return invoiceId;
        }
    }
}
```

Create the instance with its proper enclosing object:

```java
Invoice invoice = new Invoice("INV-2026-001");
Invoice.Note note = invoice.new Note();

ObjectReader updater = mapper.readerForUpdating(note);
updater.readValue("""
    { "text": "Payment received" }
    """);

System.out.println(note.invoiceReference());
System.out.println(note.getText());
```

`readerForUpdating(note)` accepts an existing object as its target, so Jackson does not need to call the inner class constructor to create a new root object. This works well when the application controls the lifecycle of both outer and inner instances.

Limitations to understand:

- The inner object must be updatable via a property-access mechanism Jackson recognizes.
- This updates an existing root object. It does not automatically enable instantiating new deeply nested inner-class properties inside another object.
- Do not share a mutable target object concurrently across multiple requests.
- `readerForUpdating` may preserve properties omitted from JSON because its goal is updating the existing object; test this semantics if missing data is meaningful.

### 5.2. Create the Inner Object in Business Code and Attach It to the Outer Object

If JSON is input for a domain object, it is usually easier to control by deserializing into standalone DTOs and then mapping to the domain model:

```java
public class InvoiceRequest {
    private String invoiceId;
    private NoteRequest note;

    public static class NoteRequest {
        private String text;
        // getter/setter
    }
}
```

After Jackson builds the DTO, the service creates the domain object and inner object using the right outer instance:

```java
InvoiceRequest request = mapper.readValue(json, InvoiceRequest.class);

Invoice invoice = new Invoice(request.getInvoiceId());
Invoice.Note note = invoice.new Note();
note.setText(request.getNote().getText());
invoice.setNote(note);
```

This separates responsibilities: Jackson maps the external format into DTOs, while the domain layer enforces invariants and object relationships. It also prevents a custom deserializer from having to know how to build a stateful domain object.

## 6. Custom Deserializer When an Outer Instance Must Be Provided

If the contract requires Jackson to deserialize a non-static inner class directly, you can write a custom deserializer. The deserializer must know which outer instance will own the inner object.

One per-operation way to pass that information is using Jackson 2.x's `InjectableValues`. The deserializer retrieves the owner from `DeserializationContext`, instantiates the inner object via `owner.new Detail()`, and populates JSON fields.

### 6.1. Declaring the Domain Class

```java
public class Order {
    private final String orderId;
    private Detail detail;

    public Order(String orderId) {
        this.orderId = orderId;
    }

    public Detail newDetail() {
        return new Detail();
    }

    public void setDetail(Detail detail) {
        this.detail = detail;
    }

    public Detail getDetail() {
        return detail;
    }

    public class Detail {
        private String note;

        public void setNote(String note) {
            this.note = note;
        }

        public String getNote() {
            return note;
        }

        public String getOrderId() {
            return orderId;
        }
    }
}
```

### 6.2. Writing the Deserializer

```java
public final class DetailDeserializer
        extends StdDeserializer<Order.Detail> {

    public DetailDeserializer() {
        super(Order.Detail.class);
    }

    @Override
    public Order.Detail deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        Order owner = (Order) context.findInjectableValue(
            "orderOwner", null, null);

        JsonNode node = parser.getCodec().readTree(parser);

        Order.Detail detail = owner.newDetail();
        detail.setNote(node.path("note").asText(null));
        return detail;
    }
}
```

The deserializer does not store the owner in a field. It pulls the owner from the current read's context, allowing the same deserializer definition to work for many `Order` instances without binding inner objects to a shared outer object.

### 6.3. Registering the Module and Creating a Reader per Owner

```java
ObjectMapper mapper = new ObjectMapper();

SimpleModule module = new SimpleModule();
module.addDeserializer(Order.Detail.class, new DetailDeserializer());
mapper.registerModule(module);

Order order = new Order("O-100");

InjectableValues injectables = new InjectableValues.Std()
    .addValue("orderOwner", order);

ObjectReader detailReader = mapper
    .readerFor(Order.Detail.class)
    .with(injectables);

Order.Detail detail = detailReader.readValue("""
    { "note": "Handle with care" }
    """);

order.setDetail(detail);
```

`ObjectReader.with(InjectableValues)` creates a reader carrying injected values for that read. Here, `orderOwner` is supplied to the custom deserializer so it creates the `Order.Detail` belonging to `order`.

This example illustrates the mechanism. In an application, handle missing or wrong-type injectable values, check the JSON shape, and validate content. A reader holding a specific owner should only be used for that operation or owner; do not retain it as an application-wide singleton if each request has a different outer instance.

### 6.4. Why Not Store the Outer Instance in a Singleton Deserializer?

A deserializer registered in a mapper is typically reused. If a deserializer constructor accepts an outer object and stores it in a field, all subsequent deserializations will bind inner objects to that same outer instance. This leads to wrong associations, cross-request data leaks, and race conditions.

If using an owner-specific deserializer, scope the mapper/module strictly to that owner and do not share it beyond that scope. Injecting via reader/context makes it clearer that the owner belongs to a single operation. Still, standalone DTOs remain simpler and less risky.

## 7. Handling an Inner-Class Property Nested Inside an Outer Object

A harder case is deserializing both the outer object and an inner-class property in one call:

```json
{
  "orderId": "O-100",
  "detail": {
    "note": "Handle with care"
  }
}
```

Model:

```java
public class Order {
    private String orderId;
    private Detail detail;

    public class Detail {
        private String note;
    }
}
```

When Jackson deserializes the `detail` property, `Detail`'s deserializer needs the newly created `Order` instance as its owner. Standard bean-property handling does not automatically pass the parent bean currently being deserialized as the enclosing-instance argument to an inner class constructor. Having a nested JSON property does not generate that Java link.

Design options to consider:

1. **Change `Detail` to a static nested class** if it is simply child data.
2. **Use separate DTOs** and map to domain objects after deserialization.
3. **Write a custom deserializer for `Order`** that reads the JSON object, instantiates `Order` first, then calls `order.new Detail()` and assigns fields.
4. **Use a custom setter/factory in the domain layer** if the application controls creating and attaching the detail.

If choosing a custom deserializer for the whole `Order`, the logic must manage read order, missing/null fields, unknown fields, and all remaining properties. Simple example:

```java
public final class OrderDeserializer extends StdDeserializer<Order> {
    public OrderDeserializer() {
        super(Order.class);
    }

    @Override
    public Order deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        JsonNode root = parser.getCodec().readTree(parser);
        String orderId = root.path("orderId").asText();

        Order order = new Order(orderId);
        JsonNode detailNode = root.path("detail");

        if (!detailNode.isMissingNode() && !detailNode.isNull()) {
            Order.Detail detail = order.newDetail();
            detail.setNote(detailNode.path("note").asText(null));
            order.setDetail(detail);
        }

        return order;
    }
}
```

This is a controlled approach: the custom deserializer creates the outer object first and then creates the inner object through it. In production code, register the deserializer and map all necessary fields. For complex models, use standalone DTOs to avoid turning a deserializer into a duplicate of all domain mapping and validation logic.

## 8. Asymmetric Serialization and Deserialization

An existing inner object can be serialized because Jackson receives a concrete instance. The serializer can read visible properties of that instance. When deserializing, Jackson must instantiate a new object and therefore needs the enclosing object.

Consequently, an inner class can serialize to JSON successfully yet fail when deserialized back. That is why a test calling only `writeValueAsString` does not prove a model can round-trip.

Furthermore, an inner class holds an implicit reference to its outer object. Under default visibility settings, the compiler-generated synthetic reference is normally not a public JSON property an application wants to exchange. However, if broad field visibility, mix-ins, or custom introspection is enabled, take care not to accidentally serialize the enclosing reference, which could cause infinite loops or expose internal structure.

If JSON must stably represent a domain object, explicitly define DTOs and allowed output fields. Do not rely on Jackson happening to ignore a synthetic field under one configuration.

## 9. Annotations That Do Not Solve the Enclosing Instance Problem

Several fixes are often attempted without addressing the root cause:

| Attempted Fix | Why It Is Not Enough |
|---|---|
| Adding a no-arg constructor in the inner class | The bytecode constructor still requires the enclosing instance. |
| Adding setters for all fields | Setters only assign values after the object is created. |
| Adding `@JsonProperty` | The annotation configures field-name mapping, not outer object creation. |
| Adding `@JsonCreator` | The creator still needs all arguments to instantiate the inner class; the outer reference does not appear out of JSON. |
| Enabling `ANY` field visibility | Being able to access fields does not mean a constructor can be called without the outer instance. |
| Disabling `FAIL_ON_UNKNOWN_PROPERTIES` | This feature handles unknown JSON fields, unrelated to inner class constructors. |
| Adding `@JsonIgnoreProperties` | May ignore properties, but cannot supply the enclosing instance to instantiate the inner object. |

If a stack trace reports failure instantiating a non-static inner class, inspect the class declaration and object-creation mechanism before tweaking unrelated mapping features.

## 10. Testing Nested Object Creation

Write dedicated tests for static nested DTOs as well as legacy inner classes if the application must support them.

### 10.1. Testing a Static Nested Class

```java
class OrderDtoTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsStaticNestedLine() throws Exception {
        String json = """
            {
              "orderId": "O-100",
              "line": { "sku": "BOOK-01", "quantity": 2 }
            }
            """;

        OrderWithLine order = mapper.readValue(json, OrderWithLine.class);

        assertEquals("O-100", order.getOrderId());
        assertEquals("BOOK-01", order.getLine().getSku());
        assertEquals(2, order.getLine().getQuantity());
    }

    public static class OrderWithLine {
        private String orderId;
        private Line line;

        public String getOrderId() { return orderId; }
        public void setOrderId(String value) { orderId = value; }
        public Line getLine() { return line; }
        public void setLine(Line value) { line = value; }

        public static class Line {
            private String sku;
            private int quantity;

            public String getSku() { return sku; }
            public void setSku(String value) { sku = value; }
            public int getQuantity() { return quantity; }
            public void setQuantity(int value) { quantity = value; }
        }
    }
}
```

This test confirms Jackson instantiates both the outer object and the child object via standard POJO mechanics.

### 10.2. Testing Updating an Existing Inner Instance

```java
@Test
void updatesExistingInnerInstance() throws Exception {
    Invoice invoice = new Invoice("INV-1");
    Invoice.Note note = invoice.new Note();

    mapper.readerForUpdating(note).readValue("""
        { "text": "Paid" }
        """);

    assertEquals("INV-1", note.invoiceReference());
    assertEquals("Paid", note.getText());
}
```

This test covers the scenario where the application already has the enclosing instance and created the inner object prior to Jackson updating it. It does not prove Jackson can deserialize a brand-new nested inner property inside a parent JSON object.

### 10.3. Testing Default Inner Class Instantiation Limitations

To document the limitation of the active Jackson version, you can write a test confirming the default POJO deserialization path does not handle non-static inner classes. Avoid asserting exact exception message text, as wording and wrapper exceptions can vary across versions.

```java
@Test
void documentsDefaultConstructionLimitation() {
    String json = "{\"value\":\"x\"}";

    assertThrows(JsonProcessingException.class, () ->
        mapper.readValue(json, Envelope.Payload.class)
    );
}
```

Specific tests should align with the project's Jackson version and class structure. If a version provides special support for a particular inner-class form, verify that behavior directly in tests without generalizing to all inner classes.

## 11. Design Decisions by Scenario

| Scenario | Suitable Approach |
|---|---|
| Child type merely groups data for a parent DTO | Use a `static` nested class. |
| Child type is shared across multiple modules | Use a top-level DTO. |
| Immutable model with explicit constructor | Static nested class or top-level class with `@JsonCreator`/record. |
| Domain inner class needs access to outer state | Deserialize into standalone DTOs, then construct domain inner objects in a service. |
| Outer and inner instances already exist; only fields need populating | `readerForUpdating(existingInner)` if the object is updatable. |
| Direct deserialization of inner class is mandatory | Custom deserializer receiving the enclosing instance via context/injection or a clearly scoped dedicated mapper. |
| Must deserialize outer containing a new inner property | DTO/static nested class, or a custom deserializer for outer that creates inner after outer exists. |

Before opting for a custom deserializer, ask whether the inner class genuinely needs access to outer state or was merely nested for source organization. If it was just for grouping in one file, changing it to a static nested class usually removes substantial complexity.

## 12. Key Takeaways

- Static nested classes need no enclosing instance; non-static member inner classes are always tied to a specific outer object.
- The compiler adds an enclosing-instance reference to inner-class structure; a source-level no-arg constructor is still not standalone.
- Nested JSON objects represent data structure, not a Java `this` reference to an outer object.
- Standard Jackson databind cannot infer an outer instance to construct a new inner object.
- `@JsonProperty`, `@JsonCreator`, setters, and field visibility do not supply an enclosing instance.
- Prefer top-level DTOs, static nested DTOs, or nested records for JSON data.
- For legacy inner classes, create an instance via `outer.new Inner()` and use `readerForUpdating`, or pass the outer instance via a custom deserializer/injectable value.
- If deserializing both outer and inner properties together, a custom deserializer must create outer before creating inner; separate DTOs are generally easier to maintain.
- Successful serialization does not guarantee successful deserialization; test both directions against the contract.
- Owner-specific readers/deserializers must not be shared carelessly across outer instances or concurrent requests.

When Java models reflect how Jackson constructs objects, mapping becomes much more predictable. Use static nested classes for ordinary nested JSON structures; keep non-static inner classes only when the enclosing-object relationship is a genuine domain requirement and the application supplies that instance explicitly.

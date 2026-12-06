# Testing Polymorphism, Cycles, and Object Identity References

Jackson can serialize and deserialize complex object graphs in which a property is declared as a base type while the runtime object belongs to a subtype, multiple properties point to the same instance, or objects contain circular references to one another. These structures cannot be verified thoroughly with a single assertion checking that the JSON contains an expected field. A test suite must verify **JSON shape**, **instantiated subtypes**, **object identity relationships after deserialization**, and **proper rejection of invalid inputs**.

Three common mechanisms are polymorphic type metadata with `@JsonTypeInfo`, object identity with `@JsonIdentityInfo`/`@JsonIdentityReference`, and `@JsonManagedReference`/`@JsonBackReference` pairs for bidirectional parent-child relationships. Because they solve different problems, tests must target the specific contract of each mechanism.

This lesson builds a testing strategy using JUnit and Jackson Databind: verifying subtypes, missing or unknown discriminators, cyclic object graphs, shared objects, ID-only references, unresolved IDs, and managed/back references. It also covers using JSON trees for stable assertions, preserving compatible fixtures, and avoiding common mistakes when testing values while overlooking identity.

## 1. Three Behaviors to Test Independently

| Mechanism | Question to verify | Evidence in JSON |
|---|---|---|
| Polymorphism | Which subtype is instantiated for a base-type property? | Discriminator such as `"type": "card"` |
| Object identity | Do multiple references point to the exact same object? | Full object on first occurrence, ID on subsequent references |
| Managed/back reference | How is a bidirectional link represented unidirectionally? | Back-reference side omitted from JSON |

A thorough test typically verifies multiple layers:

1. Serialize the object graph.
2. Inspect the JSON structure and type/reference tokens.
3. Deserialize back into the declared type.
4. Verify the concrete subtype and subtype-specific fields.
5. Verify object identity using `assertSame` when the contract requires the same instance.
6. Test invalid inputs such as unknown type IDs, missing IDs, or unresolved references.

Do not rely on a single JSON string comparison to prove all of these behaviors.

## 2. Test Setup and Shared ObjectMapper

The examples below use JUnit 5 and Jackson Databind. You can instantiate the mapper once in the test class:

~~~java
class PolymorphicIdentityTest {
    private final ObjectMapper mapper = JsonMapper.builder().build();
}
~~~

If the production mapper uses modules, mix-ins, naming strategies, visibility rules, or custom handlers, tests must use that same configuration. A default test mapper might pass while the production mapper behaves differently.

You can centralize configuration in a shared factory:

~~~java
public final class ApplicationJson {
    private ApplicationJson() {
    }

    public static ObjectMapper createMapper() {
        return JsonMapper.builder()
                // Register exact production modules and policies here.
                .build();
    }
}
~~~

Test initialization:

~~~java
private final ObjectMapper mapper = ApplicationJson.createMapper();
~~~

`ObjectMapper` should be fully configured before use. Do not mutate modules or features between tests sharing the same mapper.

## 3. Testing Polymorphism with Logical Type IDs

Polymorphism typically arises when a property is declared with an interface or abstract class type, yet JSON must instantiate a concrete implementation.

Example base type:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer")
})
public abstract class Payment {
    private BigDecimal amount;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
~~~

First subtype:

~~~java
public class CardPayment extends Payment {
    private String lastFourDigits;

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}
~~~

Second subtype:

~~~java
public class BankTransferPayment extends Payment {
    private String bankCode;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }
}
~~~

DTO holding the base type:

~~~java
public class PaymentRequest {
    private String requestId;
    private Payment payment;

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }

    public Payment getPayment() {
        return payment;
    }

    public void setPayment(Payment payment) {
        this.payment = payment;
    }
}
~~~

Sample JSON:

~~~json
{
  "requestId": "REQ-100",
  "payment": {
    "type": "card",
    "amount": 125.50,
    "lastFourDigits": "4242"
  }
}
~~~

### 3.1. Testing Deserialization Selects the Right Subtype

~~~java
@Test
void shouldDeserializeCardPaymentSubtype() throws Exception {
    String json = """
            {
              "requestId": "REQ-100",
              "payment": {
                "type": "card",
                "amount": 125.50,
                "lastFourDigits": "4242"
              }
            }
            """;

    PaymentRequest request = mapper.readValue(json, PaymentRequest.class);

    assertInstanceOf(CardPayment.class, request.getPayment());

    CardPayment payment = (CardPayment) request.getPayment();
    assertEquals(new BigDecimal("125.50"), payment.getAmount());
    assertEquals("4242", payment.getLastFourDigits());
}
~~~

This test verifies two distinct facts: Jackson instantiates the right subtype class, and subtype-specific properties are bound. Checking `getAmount()` alone is insufficient because both subtypes have `amount`.

### 3.2. Testing the Second Subtype

~~~java
@Test
void shouldDeserializeBankTransferSubtype() throws Exception {
    String json = """
            {
              "requestId": "REQ-101",
              "payment": {
                "type": "bank_transfer",
                "amount": 800.00,
                "bankCode": "VCB"
              }
            }
            """;

    PaymentRequest request = mapper.readValue(json, PaymentRequest.class);

    assertInstanceOf(
            BankTransferPayment.class,
            request.getPayment()
    );

    BankTransferPayment payment =
            (BankTransferPayment) request.getPayment();

    assertEquals("VCB", payment.getBankCode());
    assertEquals(new BigDecimal("800.00"), payment.getAmount());
}
~~~

Two separate tests catch missing subtype registrations or mismatched logical names.

## 4. Testing Discriminator Serialization

Passing deserialization tests does not prove the serializer emits the right discriminator. Test the write direction independently.

~~~java
@Test
void shouldWriteLogicalTypeNameForCardPayment() throws Exception {
    CardPayment payment = new CardPayment();
    payment.setAmount(new BigDecimal("125.50"));
    payment.setLastFourDigits("4242");

    PaymentRequest request = new PaymentRequest();
    request.setRequestId("REQ-100");
    request.setPayment(payment);

    JsonNode json = mapper.readTree(
            mapper.writeValueAsString(request)
    );

    assertEquals("card", json.path("payment").path("type").asText());
    assertEquals(
            "4242",
            json.path("payment").path("lastFourDigits").asText()
    );
}
~~~

Using `JsonNode` keeps tests focused on structural contracts. It is insensitive to whitespace, property order, or escape formatting that does not alter JSON semantics.

If type metadata is part of the API contract, assert the exact logical type ID. Do not assert only that the `type` property exists.

### 4.1. Writing Through the Declared Base Type

When serializing a root object, test using a writer with an explicit static type:

~~~java
String json = mapper.writerFor(Payment.class)
        .writeValueAsString(payment);
~~~

This makes clear the contract that the value is written in a position declared as `Payment`. In nested DTOs, the property type is already declared. For root values, `writerFor(baseType)` exercises the exact polymorphic root-type path that needs support.

## 5. Testing Polymorphic Round-Trip

Round-trip tests confirm that subtypes and fields survive both directions:

~~~java
@Test
void shouldRoundTripPolymorphicPayment() throws Exception {
    CardPayment original = new CardPayment();
    original.setAmount(new BigDecimal("125.50"));
    original.setLastFourDigits("4242");

    String json = mapper.writerFor(Payment.class)
            .writeValueAsString(original);

    Payment restored = mapper.readerFor(Payment.class)
            .readValue(json);

    assertInstanceOf(CardPayment.class, restored);

    CardPayment card = (CardPayment) restored;
    assertEquals(original.getAmount(), card.getAmount());
    assertEquals(original.getLastFourDigits(), card.getLastFourDigits());
}
~~~

Do not deserialize to `Payment` and assert only non-null. If Jackson instantiates the wrong subtype or falls back to a default implementation, a weak test can miss it.

When using logical type names, tests should also retain JSON fixtures with stable discriminators. This catches accidental type-ID renames when refactoring classes.

## 6. Testing Missing or Unknown Discriminators

A polymorphic contract usually needs explicit behavior when the discriminator is missing or unknown.

JSON with an unregistered type ID:

~~~json
{
  "type": "crypto_wallet",
  "amount": 50
}
~~~

Without a default implementation or custom fallback, Jackson normally rejects unknown type IDs with `InvalidTypeIdException`.

~~~java
@Test
void shouldRejectUnknownTypeId() {
    String json = """
            {
              "type": "crypto_wallet",
              "amount": 50
            }
            """;

    assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, Payment.class)
    );
}
~~~

Missing discriminator:

~~~java
@Test
void shouldRejectMissingTypeId() {
    String json = """
            {
              "amount": 50
            }
            """;

    assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, Payment.class)
    );
}
~~~

Test these two cases separately because missing and unknown discriminators can be handled differently if the application configures `defaultImpl`, a custom type resolver, or `requireTypeIdForSubtypes` depending on the Jackson version.

If the contract permits a fallback, tests must verify the exact fallback class and how data is preserved. Do not catch `Exception.class`; use the appropriate Jackson exception or `JsonMappingException` if behavior varies across supported versions.

### 6.1. Unknown Types Should Not Silently Become Arbitrary Subtypes

Do not guess subtypes by inspecting which fields happen to appear in JSON. Discriminators should be an application-managed allowlist of logical names. To support a new type, update the registry and write explicit tests.

For untrusted inputs, avoid class-name type IDs and permissive default typing. Logical IDs such as `card` or `bank_transfer` decouple contracts from Java package names.

## 7. Testing Discriminators Inside Collections

Polymorphism frequently appears in lists:

~~~java
public class BatchRequest {
    private List<Payment> payments;

    public List<Payment> getPayments() {
        return payments;
    }

    public void setPayments(List<Payment> payments) {
        this.payments = payments;
    }
}
~~~

JSON:

~~~json
{
  "payments": [
    {
      "type": "card",
      "amount": 10,
      "lastFourDigits": "1111"
    },
    {
      "type": "bank_transfer",
      "amount": 20,
      "bankCode": "VCB"
    }
  ]
}
~~~

Test:

~~~java
@Test
void shouldDeserializeDifferentSubtypesInOneCollection() throws Exception {
    String json = """
            {
              "payments": [
                {
                  "type": "card",
                  "amount": 10,
                  "lastFourDigits": "1111"
                },
                {
                  "type": "bank_transfer",
                  "amount": 20,
                  "bankCode": "VCB"
                }
              ]
            }
            """;

    BatchRequest batch = mapper.readValue(json, BatchRequest.class);

    assertEquals(2, batch.getPayments().size());
    assertInstanceOf(CardPayment.class, batch.getPayments().get(0));
    assertInstanceOf(
            BankTransferPayment.class,
            batch.getPayments().get(1)
    );
}
~~~

Collection tests should check element ordering if ordering matters. Include an element with an invalid type ID in the middle of a batch to confirm whether the application rejects the whole batch or processes records independently per contract.

## 8. Polymorphism and Generic Wrappers

When a base type sits inside a generic wrapper, tests must supply the exact generic type:

~~~java
public class ApiEnvelope<T> {
    private String version;
    private T data;

    public String getVersion() {
        return version;
    }

    public void setVersion(String version) {
        this.version = version;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }
}
~~~

Reading an envelope containing `Payment`:

~~~java
ApiEnvelope<Payment> envelope = mapper.readValue(
        json,
        new TypeReference<ApiEnvelope<Payment>>() {}
);
~~~

Tests must assert the concrete subtype inside `data`. Passing only raw `ApiEnvelope.class` loses generic type information and prevents `data` from deserializing as `Payment`.

## 9. Object Identity: Shared References and Cycles Are Different

An object graph can have the same object referenced from multiple properties—for instance, two orders pointing to the same `Customer`. That is a shared reference.

A graph has a cycle when an object has a path of references leading back to itself, directly or indirectly—for instance, `Node A` pointing to `Node B` and `Node B` pointing back to `Node A`.

~~~text
Shared reference:

        +------> Customer <------+
        |                        |
      Order A                  Order B


Cycle:

      +-------------------------+
      |                         |
      v                         |
     Node A ------> Node B -----+
~~~

When serialized purely as nested objects, shared references get duplicated and cycles cause infinite recursion. `@JsonIdentityInfo` gives Jackson an identity mechanism to recognize previously seen objects and emit references by ID.

Tests must distinguish:

- Two objects with equal values that are two distinct instances.
- Two properties pointing to the same instance.
- An object graph containing a cycle back to the original instance.

## 10. Declaring Object Identity with PropertyGenerator

Example node with a stable ID:

~~~java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class GraphNode {
    private String id;
    private String label;
    private GraphNode next;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getLabel() {
        return label;
    }

    public void setLabel(String label) {
        this.label = label;
    }

    public GraphNode getNext() {
        return next;
    }

    public void setNext(GraphNode next) {
        this.next = next;
    }
}
~~~

The `id` property serves as the object identity. Every object must have a valid, unique ID within the graph's scope. If an ID is null, missing, or duplicated, tests must catch it because references may not be created or resolved as intended.

### 10.1. Testing a Cyclic Graph

Create two mutually referencing nodes:

~~~java
GraphNode first = new GraphNode();
first.setId("N-1");
first.setLabel("first");

GraphNode second = new GraphNode();
second.setId("N-2");
second.setLabel("second");

first.setNext(second);
second.setNext(first);
~~~

Serialize and deserialize test:

~~~java
@Test
void shouldRoundTripCyclicGraph() throws Exception {
    GraphNode first = node("N-1", "first");
    GraphNode second = node("N-2", "second");

    first.setNext(second);
    second.setNext(first);

    String json = mapper.writeValueAsString(first);

    GraphNode restored = mapper.readValue(json, GraphNode.class);

    assertEquals("N-1", restored.getId());
    assertEquals("N-2", restored.getNext().getId());

    assertSame(
            restored,
            restored.getNext().getNext()
    );
}
~~~

The final assertion is crucial. It confirms `second.next` points to the exact deserialized root instance, not merely another object with the same ID or field values.

Helper:

~~~java
private static GraphNode node(String id, String label) {
    GraphNode node = new GraphNode();
    node.setId(id);
    node.setLabel(label);
    return node;
}
~~~

### 10.2. Verifying JSON Contains the ID Reference

Do not check only that deserialization succeeds. Verify that the back-reference to an already seen node is serialized as an ID:

~~~java
@Test
void shouldWriteObjectIdForRepeatedNode() throws Exception {
    GraphNode first = node("N-1", "first");
    GraphNode second = node("N-2", "second");

    first.setNext(second);
    second.setNext(first);

    JsonNode json = mapper.readTree(
            mapper.writeValueAsString(first)
    );

    assertEquals("N-1", json.path("id").asText());
    assertEquals("N-2", json.path("next").path("id").asText());
    assertEquals("N-1", json.path("next").path("next").asText());
    assertTrue(json.path("next").path("next").isValueNode());
}
~~~

The exact shape of the ID reference depends on the identity configuration and serializer. With `PropertyGenerator` and default settings, the reference is typically a scalar ID. If the contract mandates a specific shape, assert that exact shape using the JSON tree.

## 11. Testing Shared References with assertSame

Shared references do not require cycles. Create two properties pointing to one `Customer`:

~~~java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Wrapper:

~~~java
public class CustomerPair {
    private Customer primary;
    private Customer secondary;

    public Customer getPrimary() {
        return primary;
    }

    public void setPrimary(Customer primary) {
        this.primary = primary;
    }

    public Customer getSecondary() {
        return secondary;
    }

    public void setSecondary(Customer secondary) {
        this.secondary = secondary;
    }
}
~~~

Test:

~~~java
@Test
void shouldPreserveSharedObjectIdentity() throws Exception {
    Customer shared = customer("C-1", "An");

    CustomerPair original = new CustomerPair();
    original.setPrimary(shared);
    original.setSecondary(shared);

    String json = mapper.writeValueAsString(original);
    CustomerPair restored = mapper.readValue(json, CustomerPair.class);

    assertEquals("C-1", restored.getPrimary().getId());
    assertEquals("C-1", restored.getSecondary().getId());
    assertSame(restored.getPrimary(), restored.getSecondary());
}
~~~

The two `assertEquals` calls verify values. `assertSame` verifies object identity. If you only use `assertEquals`, two separate instances with the same ID and name would still pass even though graph identity semantics were lost.

Helper:

~~~java
private static Customer customer(String id, String name) {
    Customer customer = new Customer();
    customer.setId(id);
    customer.setName(name);
    return customer;
}
~~~

## 12. Distinguishing a Shared Instance from Two Equal Objects

This is an important negative case. Create two `Customer` instances with identical field values that are not the same object:

~~~java
Customer first = customer("C-1", "An");
Customer second = customer("C-1", "An");

assertNotSame(first, second);
~~~

When identity is keyed by property ID, two distinct instances sharing the same ID inside a graph can cause conflicts or be collapsed into a single identity. Do not construct graphs with two distinct objects sharing an ID if that ID serves as the identity key.

Domain tests should enforce ID uniqueness before serialization or construct valid graphs with distinct IDs:

~~~java
CustomerPair pair = new CustomerPair();
pair.setPrimary(customer("C-1", "An"));
pair.setSecondary(customer("C-2", "An"));
~~~

If duplicate IDs across separate objects can arrive from databases or imports, test how the application behaves and reject invalid graphs at the domain layer. Do not rely on the serializer to resolve ID conflicts.

## 13. @JsonIdentityReference(alwaysAsId = true)

By default, `@JsonIdentityInfo` may write the full object on its first occurrence and its ID on later references. When a property must always serialize as an ID, use:

~~~java
@JsonIdentityReference(alwaysAsId = true)
private Customer customer;
~~~

Example:

~~~java
public class Order {
    private String id;

    @JsonIdentityReference(alwaysAsId = true)
    private Customer customer;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }
}
~~~

Test that the property outputs a scalar ID:

~~~java
@Test
void shouldAlwaysWriteCustomerReferenceAsId() throws Exception {
    Order order = new Order();
    order.setId("O-1");
    order.setCustomer(customer("C-1", "An"));

    JsonNode json = mapper.readTree(
            mapper.writeValueAsString(order)
    );

    assertTrue(json.path("customer").isTextual());
    assertEquals("C-1", json.path("customer").asText());
}
~~~

Because `alwaysAsId` emits an ID even when the full object has not appeared elsewhere, consumers need a way to resolve that ID. JSON containing only `"customer": "C-1"` does not carry the `Customer` name or attributes.

## 14. Testing ID-Only References Resolved Within the Same Graph

If the full object appears in another property of the same document, subsequent references can be linked back to that instance.

Envelope:

~~~java
// Ensure the Customer object is written before ID references in orders.
@JsonPropertyOrder({"customer", "orders"})
public class OrderEnvelope {
    private Customer customer;
    private List<Order> orders;

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }

    public List<Order> getOrders() {
        return orders;
    }

    public void setOrders(List<Order> orders) {
        this.orders = orders;
    }
}
~~~

`Customer` has `@JsonIdentityInfo`; `Order` has `@JsonIdentityReference(alwaysAsId = true)` on the `customer` property.

Test:

~~~java
@Test
void shouldResolveIdOnlyReferenceFromSameDocument() throws Exception {
    Customer shared = customer("C-1", "An");

    Order first = new Order();
    first.setId("O-1");
    first.setCustomer(shared);

    Order second = new Order();
    second.setId("O-2");
    second.setCustomer(shared);

    OrderEnvelope original = new OrderEnvelope();
    original.setCustomer(shared);
    original.setOrders(List.of(first, second));

    String json = mapper.writeValueAsString(original);

    JsonNode tree = mapper.readTree(json);
    assertTrue(tree.path("customer").isObject());
    assertEquals(
            "C-1",
            tree.path("orders").get(0).path("customer").asText()
    );

    OrderEnvelope restored =
            mapper.readValue(json, OrderEnvelope.class);

    assertSame(
            restored.getCustomer(),
            restored.getOrders().get(0).getCustomer()
    );
    assertSame(
            restored.getCustomer(),
            restored.getOrders().get(1).getCustomer()
    );
}
~~~

This test verifies both the wire shape and post-deserialization graph identity. If the full object appears after the reference or the graph uses special creators/properties, forward-reference behavior can differ; test the actual property order and DTO types used.

## 15. Testing Unresolved Object IDs

An ID reference with no object definition inside the document requires a configured resolver or lookup mechanism. By default, Jackson does not query a database to find entities.

JSON containing only a reference:

~~~json
{
  "id": "O-1",
  "customer": "C-404"
}
~~~

If `Customer` uses object identity and has not appeared in the graph, deserialization typically fails with an unresolved object ID error.

~~~java
@Test
void shouldRejectUnresolvedCustomerId() {
    String json = """
            {
              "id": "O-1",
              "customer": "C-404"
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Order.class)
    );
}
~~~

Use `JsonMappingException` as a general type if your codebase supports multiple Jackson versions or wrapper exceptions. If tests target a specific version, you can assert a subtype such as `UnresolvedForwardReference` after confirming the actual exception thrown by that configuration.

### 15.1. References Across Separate Documents Do Not Share Cache by Default

Suppose one read parses a full `Customer`:

~~~json
{"id":"C-1","name":"An"}
~~~

Another independent read parses only:

~~~json
{"id":"O-1","customer":"C-1"}
~~~

Two independent `readValue()` calls do not share an object ID registry by default. An object registered in the first document's context does not automatically appear in the second document's context.

If an API accepts an ID from a client to link a database entity, it is usually better to deserialize into a DTO with `customerId` and let the service perform lookup and authorization. If a custom resolver is genuinely required, test resolver lifecycle, scoping, cache isolation, and missing-ID behavior.

## 16. Testing Missing, Null, and Duplicate IDs

With `ObjectIdGenerators.PropertyGenerator`, the ID property is the identity source. Test:

- Objects with valid IDs.
- `null` IDs.
- Missing IDs during deserialization.
- Two distinct objects with the same ID.
- IDs with mismatched JSON types.
- References pointing to unregistered IDs.

Do not assume all of these cases throw the exact same exception. Outcomes depend on generator, property visibility, creators, Jackson version, and when the ID is read.

Example test for null ID per domain policy:

~~~java
@Test
void shouldRejectNodeWithoutIdentityBeforeSerialization() {
    GraphNode node = node(null, "missing-id");

    assertThrows(
            IllegalArgumentException.class,
            () -> validateIdentity(node)
    );
}
~~~

Here `validateIdentity` is application validation, not a Jackson API. Checking identity before serialization produces clearer domain errors and avoids relying on internal exceptions.

For duplicate IDs, check uniqueness when constructing the graph or at the domain boundary. Tests must prove the application rejects two distinct entities with the same ID before passing the graph to the serializer.

## 17. @JsonManagedReference and @JsonBackReference

This pair solves a common bidirectional relationship: a parent holds a list of children, and each child points back to its parent.

~~~java
public class Parent {
    private String id;

    @JsonManagedReference
    private List<Child> children;

    // Getters and setters
}

public class Child {
    private String id;

    @JsonBackReference
    private Parent parent;

    // Getters and setters
}
~~~

When serializing `Parent`, Jackson writes `children` while omitting the `parent` property on each child. When deserializing, Jackson restores the back-reference link.

JSON:

~~~json
{
  "id": "P-1",
  "children": [
    {
      "id": "C-1"
    }
  ]
}
~~~

### 17.1. Testing That JSON Omits the Back-Reference

~~~java
@Test
void shouldOmitBackReferenceFromJson() throws Exception {
    Parent parent = new Parent();
    parent.setId("P-1");

    Child child = new Child();
    child.setId("C-1");
    child.setParent(parent);

    parent.setChildren(List.of(child));

    JsonNode json = mapper.readTree(
            mapper.writeValueAsString(parent)
    );

    assertTrue(json.path("children").get(0).isObject());
    assertFalse(json.path("children").get(0).has("parent"));
}
~~~

This test verifies the serialization direction. Checking only the deserialized object is not enough because a serializer could accidentally emit the back-reference while the graph test still passes.

### 17.2. Testing That the Relationship Is Restored After Deserialization

~~~java
@Test
void shouldRestoreManagedBackReference() throws Exception {
    String json = """
            {
              "id": "P-1",
              "children": [
                {"id": "C-1"}
              ]
            }
            """;

    Parent restored = mapper.readValue(json, Parent.class);

    assertEquals(1, restored.getChildren().size());
    assertSame(
            restored,
            restored.getChildren().get(0).getParent()
    );
}
~~~

Here `assertSame` confirms `child.parent` points to the exact newly created root `Parent`.

### 17.3. Named References for Multiple Relationships

If a class has multiple independent parent-child pairs, name each reference accordingly:

~~~java
@JsonManagedReference("orders")
private List<Order> orders;

@JsonBackReference("orders")
private Customer customer;
~~~

Names on both sides must match. Tests should cover all relationship pairs to catch mismatched names or annotations placed on the wrong properties.

## 18. Distinguishing Object Identity from Managed/Back References

These two mechanisms are not interchangeable in every situation.

| Criterion | `@JsonIdentityInfo` | Managed/back reference |
|---|---|---|
| Representation | Full object plus ID references | Writes managed side, omits back side |
| Preserves shared object identity | Yes | Not its primary purpose |
| Represents cycles | Via IDs | Drops the declared back-reference edge |
| JSON contains scalar IDs | Yes, especially with `alwaysAsId` | No |
| Fits multi-path reference graphs | Yes | Mainly pairwise parent-child relationships |
| Consumer must understand IDs | Yes when references appear | No ID references required |

If the contract has multiple properties pointing to the same object and must preserve identity, test `@JsonIdentityInfo`. If you only need to break a parent back-edge so JSON forms a tree, test managed/back references.

Do not attach both mechanisms arbitrarily on the same relationship. Define the desired wire format and test serialization and deserialization separately.

## 19. Checking JSON with Trees Instead of String Comparison

Comparing whole JSON strings is brittle because property order, whitespace, and escaping can vary without changing semantics.

Example not to use as a sole assertion:

~~~java
assertEquals(
        "{\"type\":\"card\",\"amount\":125.5}",
        json
);
~~~

Instead:

~~~java
JsonNode tree = mapper.readTree(json);

assertEquals("card", tree.path("type").asText());
assertEquals(
        new BigDecimal("125.50"),
        tree.path("amount").decimalValue()
);
~~~

For object identity, explicitly check whether a node is an object or a scalar:

~~~java
assertTrue(tree.path("customer").isTextual());
assertEquals("C-1", tree.path("customer").asText());
~~~

For managed/back references, check that the omitted property is absent:

~~~java
assertFalse(tree.path("children").get(0).has("parent"));
~~~

Assert exact textual output only when textual formatting itself is the contract, such as a snapshot file where consumers demand fixed ordering and layout.

## 20. Checking Graphs Using Identity and Equality

Java has two different concepts:

- `equals()`: whether two objects are equivalent according to class logic.
- `==`/`assertSame()`: whether two references point to the exact same instance.

In object graph tests:

~~~java
assertEquals(expected.getId(), actual.getId());
assertSame(actual, actual.getNext().getNext());
~~~

The first assertion checks value. The second checks the cycle back to the root.

If a class does not override `equals`/`hashCode`, `assertEquals` typically falls back to reference identity; however, never rely on that implementation detail. Use `assertSame` when the contract requires the same instance and `assertNotSame` when proving two instances are distinct.

## 21. Testing Property Paths When Errors Occur in Subtypes or References

When a subtype field has the wrong type, the exception can carry a path through the base-type property—for example, `payment.amount` receiving an invalid string.

~~~java
@Test
void shouldExposePathForInvalidSubtypeProperty() {
    String json = """
            {
              "requestId": "REQ-1",
              "payment": {
                "type": "card",
                "amount": "not-a-number",
                "lastFourDigits": "4242"
              }
            }
            """;

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, PaymentRequest.class)
    );

    List<String> fields = exception.getPath().stream()
            .map(JsonMappingException.Reference::getFieldName)
            .filter(Objects::nonNull)
            .toList();

    assertTrue(fields.contains("payment"));
    assertTrue(fields.contains("amount"));
}
~~~

The path identifies which subtype property failed. However, invalid type IDs may fail before Jackson instantiates the subtype, producing a different path. Test unknown discriminators separately rather than expecting the same path assertion as invalid fields.

For unresolved object IDs, exceptions may also include the path to the reference property. When returning API errors to clients, normalize paths rather than exposing raw exception messages or internal class names.

## 22. Test Fixtures for Polymorphism and Identity

Store representative fixtures for critical contracts:

~~~text
src/test/resources/
  jackson/
    polymorphism/
      card-payment-v1.json
      bank-transfer-v1.json
      unknown-payment-type.json
      missing-payment-type.json
    identity/
      cyclic-nodes-v1.json
      shared-customer-v1.json
      unresolved-customer-id.json
    references/
      parent-children-v1.json
~~~

Fixtures help verify published payloads without depending solely on the current serializer.

Example reading a fixture:

~~~java
@Test
void shouldReadPublishedCardPaymentFixture() throws Exception {
    try (InputStream input = getClass()
            .getResourceAsStream(
                    "/jackson/polymorphism/card-payment-v1.json"
            )) {
        assertNotNull(input);

        Payment payment = mapper.readValue(input, Payment.class);

        assertInstanceOf(CardPayment.class, payment);
    }
}
~~~

Do not generate input fixtures using the mapper under test inside consumer test setup. Doing so allows both producer and consumer to pass despite sharing the same contract bug.

## 23. Compatibility When Changing Subtypes

When adding or renaming subtypes, treat type IDs as part of the data contract.

Example:

- `card` is a published logical ID.
- The Java class is refactored from `CardPayment` to `StoredCardPayment`.
- Old JSON must still deserialize into the new class.

Using `JsonTypeInfo.Id.NAME` keeps the logical ID `card` stable even if the Java class name changes. Old-fixture tests verify this behavior.

~~~java
@Test
void shouldKeepPublishedLogicalTypeIdStable() throws Exception {
    String fixture = """
            {
              "type": "card",
              "amount": 125.50,
              "lastFourDigits": "4242"
            }
            """;

    Payment payment = mapper.readValue(fixture, Payment.class);

    assertInstanceOf(CardPayment.class, payment);
}
~~~

When replacing subtype implementations, preserve old type IDs or supply deliberate migration mappings. Never change a logical name simply because the class name changed.

## 24. Testing Default Typing and Validators if Legacy Systems Use Them

Some legacy systems use default typing or `JsonTypeInfo.Id.CLASS`. In such cases, tests must verify that the validator rejects classes outside the allowlist.

Do not test only valid subtypes. Include a negative test with a class outside the permitted hierarchy, confirming the mapper rejects it before binding data into that class.

Whenever possible, migrate the contract toward logical type names and an explicit subtype registry. Security tests must use the exact production mapper, because a test mapper lacking the validator creates a false sense of security.

Do not use `LaissezFaireSubTypeValidator` in tests to make class-name payloads deserialize successfully and treat that as acceptable behavior for untrusted inputs.

## 25. Parameterized Tests for Multiple Subtypes

When many subtypes exist, JUnit 5 parameterized tests help verify registry consistency:

~~~java
@ParameterizedTest
@CsvSource({
        "card, CardPayment",
        "bank_transfer, BankTransferPayment"
})
void shouldResolveRegisteredSubtype(
        String typeId,
        String expectedSimpleName
) throws Exception {
    String json = """
            {
              "type": "%s",
              "amount": 10
            }
            """.formatted(typeId);

    Payment payment = mapper.readValue(json, Payment.class);

    assertEquals(
            expectedSimpleName,
            payment.getClass().getSimpleName()
    );
}
~~~

If subtypes have distinct required properties, add dedicated tests for each subtype in addition to the general registry test. Do not let one generic test using an `amount` field create the false impression that every subtype binds completely.

## 26. Testing Multiple Cycles and Multiple Shared References

A complex graph can contain:

- `A` pointing to `B` and `C`.
- `B` pointing to `C`.
- `C` pointing back to `A`.
- A collection holding another reference to `A`.
- A map holding a reference to `B`.

Tests should assert identity on each significant edge. Example:

~~~java
assertSame(root, restored.getChild().getParent());
assertSame(restored.getShared(), restored.getLeft().getShared());
assertSame(restored.getShared(), restored.getRight().getShared());
~~~

Do not check only the root ID and element counts. A graph can preserve all values while losing shared identity, leading to bugs when the application mutates an object via one reference path and expects another path to observe the change.

If the domain does not require object identity after deserialization, checking value semantics may suffice. State expectations explicitly instead of requiring `assertSame` everywhere indiscriminately.

## 27. Common Testing Mistakes

**Asserting only that JSON has a discriminator property.** Verify the exact logical type ID and the actual instantiated subtype after deserialization.

**Asserting only that the base type is non-null.** This does not prove the right subtype was created. Use `assertInstanceOf` and inspect subtype-specific fields.

**Checking only `equals` for shared references.** Two distinct instances can be value-equal. Use `assertSame` when identity is part of the contract.

**Skipping the serialization direction.** Passing deserialization does not prove serialization emits the right type ID or reference shape.

**Omitting missing and unknown discriminators.** These are critical negative cases, especially when adding new subtypes.

**Using a default implementation without testing fallback behavior.** Fallbacks can mask type-ID bugs and cause consumers to misclassify data.

**Assuming ID-only references automatically query a database.** Jackson resolves only objects already registered in the graph or via a configured resolver.

**Not testing unresolved IDs.** Payloads lacking an object definition can fail at the end of deserialization.

**Reusing the same ID across two distinct instances.** Identity registries cannot tell them apart under the contract. Enforce uniqueness in the domain layer.

**Confusing managed/back references with object identity.** One omits the back-edge; the other emits object IDs.

**Comparing full JSON strings when ordering is not part of the contract.** Use `JsonNode` to check structure and values.

**Generating fixtures with the mapper under test.** Producer and consumer can both fail identically and still pass. Keep independent, versioned fixtures.

**Testing with a mapper different from production.** Missing modules, mix-ins, subtype registries, or validators yield unrepresentative results.

**Catching `Exception.class` in every negative test.** Assert specific Jackson exceptions when contracts are version-bound, or an appropriate superclass while checking cause/path.

## 28. Recommended Testing Matrix

| Group | Valid cases | Invalid cases |
|---|---|---|
| Polymorphism | Each registered subtype; subtypes in lists; round-trip | Missing type ID, unknown type ID, mistyped subtype field |
| Type contract | Logical ID stable across refactors | Disallowed class names, incompatible subtypes |
| Object identity | First occurrence and subsequent references | Null ID, duplicate ID, unresolved ID |
| Cycles | `A -> B -> A`; multi-node graphs | Cycles without identity handling |
| Shared references | Two properties referencing the same instance | Two distinct instances with the same ID |
| `alwaysAsId` | ID-only property backed by an in-document definition | ID-only reference lacking a definition |
| Managed/back references | Back-reference omitted and restored | Wrong reference name, misconfigured multiple pairs |
| Compatibility | Old-version fixtures read cleanly | Logical type ID altered or subtype removed |
| Error reporting | Path to offending property | Invalid type ID before subtype instantiation |

Not every project needs every case, yet every behavior active in production should have at least one positive test and one appropriate negative test.

## 29. Systematic Test Authoring Workflow

When adding polymorphism or object identity to a model:

1. Identify the declared base type and the list of valid subtypes.
2. Finalize logical discriminators and JSON shapes.
3. Test serializing each subtype through the declared base type.
4. Test deserializing each subtype and its subtype-specific properties.
5. Test missing discriminators, unknown discriminators, and mistyped subtype fields.
6. Determine whether the graph has shared objects, cycles, or pure parent-child links.
7. Choose identity annotations or managed/back references according to the contract.
8. Test JSON shapes for object definitions and references.
9. Deserialize and use `assertSame` for edges that must preserve identity.
10. Test unresolved IDs and ID uniqueness.
11. Save independent, versioned fixtures.
12. Run tests with the production mapper containing all modules, mix-ins, and validators.
13. Re-run all compatibility/security tests whenever changing Jackson versions or subtype registries.

## 30. Conclusion

Testing polymorphism, cycles, and identity references requires verifying both data values and object-graph structure. For polymorphism, check logical discriminators, instantiated subtypes, subtype-specific fields, and missing/unknown type IDs. For object identity, check ID references in JSON and use `assertSame` after deserialization to confirm edges point to the exact same instance. For managed/back references, confirm the back property is omitted from JSON and the reverse link is restored.

Round-trip tests are helpful but insufficient if the mapper generates its own fixtures. Combine structural assertions via `JsonNode`, independent versioned fixtures, positive and negative cases, and the actual production mapper. In particular, distinguish shared references from two value-equal objects, and distinguish in-document ID references from IDs requiring database lookups. These tests ensure changes to subtypes, annotations, or Jackson versions never silently break application contracts or object graphs.

## References

- [Jackson Annotations — JsonTypeInfo API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonTypeInfo.html)
- [Jackson Annotations — JsonSubTypes API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonSubTypes.html)
- [Jackson Annotations — JsonIdentityInfo API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonIdentityInfo.html)
- [Jackson Annotations — JsonIdentityReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonIdentityReference.html)
- [Jackson Annotations — JsonManagedReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonManagedReference.html)
- [Jackson Annotations — JsonBackReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonBackReference.html)
- [Jackson Databind — InvalidTypeIdException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/exc/InvalidTypeIdException.html)
- [Jackson Databind — UnresolvedForwardReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/deser/UnresolvedForwardReference.html)

# minOccurs, maxOccurs, and Modeling Lists

In the **SPRING_WEB_SERVICES** module, SOAP contracts are designed **contract-first**: the XSD defines the XML structure before Spring Web Services (Spring-WS) accepts payloads into an endpoint or a SOAP client builds requests using JAXB. One decision that heavily shapes the contract is **how many times each element is allowed to appear**. Two XSD attributes—`minOccurs` and `maxOccurs`—express that rule and determine how **required fields, optional fields, and lists** are modeled.

If cardinality is chosen carelessly, a client may produce XML that seems valid from its perspective yet gets rejected by the server; JAXB may generate unexpected types; and when upgrading contract versions, seemingly minor edits can break integrations with Java, .NET, or other platforms. This lesson progresses from XSD concepts to design patterns, JAXB, validation, SOAP Faults, XML security, and compatibility testing.

## Learning Outcomes

After this lesson, you will be able to:

1. Explain occurrence ranges `minOccurs..maxOccurs`, default values, and valid declaration positions.
2. Design lists with repeating `item` elements inside an enclosing `items` wrapper, and distinguish required, optional, and empty-allowed lists.
3. Distinguish **absent**, **present but empty**, **`xsi:nil="true"`**, and **repeating elements**.
4. Understand the effects of `xs:sequence`, `xs:choice`, QNames/namespaces, and element types on valid XML.
5. Predict how JAXB represents lists; organize request/response validation and error handling in Spring-WS.
6. Build a boundary-value test matrix and assess compatibility risks when modifying XSDs.

## 1. Cardinality: How Many Times Can an Element Repeat?

In XSD, each **particle** (a content model component such as a child element declaration or group) has a valid occurrence range. For a child element:

~~~xml
<xs:element name="item" type="ord:OrderItemType"
            minOccurs="1" maxOccurs="100"/>
~~~

this means that when the parent element appears, it must contain between **1 and 100** `item` elements at the position permitted by the content model.

- `minOccurs`: minimum number of occurrences, a non-negative integer.
- `maxOccurs`: maximum number of occurrences, a non-negative integer not less than `minOccurs`, or the keyword `unbounded`.
- When both attributes are **omitted** in positions where they are permitted, XSD defaults to `minOccurs="1"` and `maxOccurs="1"`: the element appears **exactly once**.
- `minOccurs="0"` permits absence; it does not mean the element can carry arbitrary values when present.
- `maxOccurs="unbounded"` allows unlimited repetition **at the schema level**; runtime environments still need size and resource limits.

### 1.1. Common Occurrence Ranges

| Declaration on a Child Element | Valid Range | Practical Interpretation |
| --- | --- | --- |
| Neither `minOccurs` nor `maxOccurs` | 1..1 | Required, exactly one element |
| `minOccurs="0"` | 0..1 | Optional field, appears at most once |
| `minOccurs="0" maxOccurs="unbounded"` | 0..∞ | List that may have zero elements |
| `minOccurs="1" maxOccurs="unbounded"` | 1..∞ | Required list with at least one element |
| `minOccurs="1" maxOccurs="100"` | 1..100 | Non-empty list with a maximum bound |
| `minOccurs="2" maxOccurs="5"` | 2..5 | Requires at least two elements |

The `∞` symbol in the table is explanatory notation for `unbounded`, not a literal value written in XSD.

A common misconception: `maxOccurs="unbounded"` does not automatically make an element **optional**. If `minOccurs` is omitted, it still defaults to 1. To allow zero elements, you must explicitly write `minOccurs="0"`.

### 1.2. Where `minOccurs` and `maxOccurs` Can Be Placed

These two attributes are used on **local element declarations inside a content model** and on certain groups such as `xs:sequence`, `xs:choice`, and `xs:group ref` where allowed by the schema. They are not attributes to place arbitrarily on a **global element** at schema level.

Example:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <!-- Global element: do not place minOccurs/maxOccurs here. -->
  <xs:element name="Catalog">
    <xs:complexType>
      <xs:sequence>
        <!-- Local element: cardinality may be declared here. -->
        <xs:element name="code" type="xs:string"
                    minOccurs="1" maxOccurs="1"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

A global element is one eligible to serve as an XML document root, such as a SOAP Body payload `SubmitOrderRequest`; whether a root payload is required when invoking an operation is a WSDL/protocol and message-design concern. Cardinality for fields inside the root lives in the XSD content model.

## 2. Running Scenario: Item Lists in a SOAP Request

Suppose a client sends `SubmitOrderRequest` to a Spring-WS endpoint. Business requirements:

- `requestId` is required, used for tracking and duplicate-submission detection.
- `items` is required; inside it there must be **at least 1 and at most 100** `item` lines.
- Each `item` has exactly one `sku` and one `quantity`; quantity is between 1 and 999.
- `tag` is an optional business label, allowed **0 to 10** times.
- `requestedDeliveryDate` is the desired delivery date and may be omitted.
- The response returns `orderId`, `acceptedItemCount`, and `status`. Server acceptance does not imply the order has already shipped.

Expected valid XML shape:

~~~xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-2026-0001</ord:requestId>
  <ord:items>
    <ord:item>
      <ord:sku>SKU-01</ord:sku>
      <ord:quantity>2</ord:quantity>
    </ord:item>
    <ord:item>
      <ord:sku>SKU-02</ord:sku>
      <ord:quantity>1</ord:quantity>
    </ord:item>
  </ord:items>
  <ord:tag>priority</ord:tag>
  <ord:tag>gift</ord:tag>
  <ord:requestedDeliveryDate>2026-12-05</ord:requestedDeliveryDate>
</ord:SubmitOrderRequest>
~~~

There are three levels to distinguish:

1. **Request root** element: `SubmitOrderRequest` appearing as the payload inside a SOAP Body.
2. Wrapper element **`items`**: in this example, appears exactly once in the request.
3. Child element **`item`**: repeats 1 to 100 times **inside one `items`**.

Putting `maxOccurs` on `item` versus on `items` produces two different contracts. Here we choose a single wrapper holding repeating line elements.

## 3. Complete XSD for Request and Response

The illustrative file `orders.xsd` below uses XSD 1.0 and a single contract namespace.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="999"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="OrderItemType">
    <xs:sequence>
      <xs:element name="sku" type="xs:string"/>
      <xs:element name="quantity" type="ord:QuantityType"/>
    </xs:sequence>
  </xs:complexType>

  <!-- An items collection containing 1 to 100 item elements. -->
  <xs:complexType name="OrderItemsType">
    <xs:sequence>
      <xs:element name="item" type="ord:OrderItemType"
                  minOccurs="1" maxOccurs="100"/>
    </xs:sequence>
  </xs:complexType>

  <!-- Request payload: global element -->
  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>

        <xs:element name="items" type="ord:OrderItemsType"
                    minOccurs="1" maxOccurs="1"/>

        <xs:element name="tag" type="xs:string"
                    minOccurs="0" maxOccurs="10"/>

        <xs:element name="requestedDeliveryDate" type="xs:date"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <!-- Response payload: global element -->
  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="acceptedItemCount"
                    type="xs:nonNegativeInteger"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

The XSD above defines **structure and certain value-domain limits**; it is not the entire business contract. For example, `requestId` and `sku` are `xs:string`, so the XSD does not yet forbid empty strings, check whether a `sku` exists, or detect duplicate orders. `acceptedItemCount` is only constrained to be non-negative; XSD 1.0 in this example does not assert that it equals the number of `item` elements sent in a separate message. Those require separate business rules and tests.

### 3.1. Why Have Both `items` and `item`?

The `items` wrapper provides a stable container grouping the order lines:

~~~text
SubmitOrderRequest
├── requestId               1..1
├── items                   1..1
│   └── item                1..100
│       ├── sku             1..1
│       └── quantity        1..1
├── tag                     0..10
└── requestedDeliveryDate   0..1
~~~

This is tree notation for illustration, not XSD syntax. Occurrence counts are **local to the parent element**. An `item` only makes sense inside its enclosing `items`; `item` does not by itself become a SOAP operation or root message.

Benefits of a wrapper:

- SOAP clients/JAXB and human readers see clear list boundaries.
- Provides a natural place to add metadata applying to **the whole list** later, if versioning allows.
- Avoids mixing line items with other repeating sibling elements such as `tag`.
- Makes counting total line items in one clear container straightforward.

However, the wrapper is also part of the contract: switching from `<item>...` directly under the request to `<items><item>...</item></items>` alters XML structure and can break existing clients.

### 3.2. Namespace and Order Must Still Be Exact

`elementFormDefault="qualified"` ensures local elements `items`, `item`, `sku`, and `quantity` also belong to `urn:example:orders:v1`. Prefix `ord` can change, but namespace URI and local names must match.

`xs:sequence` enforces the group order: `requestId` → `items` → `tag` elements (if any) → `requestedDeliveryDate` (if present). Inside `items`, all `item` elements appear consecutively; inside `item`, `sku` precedes `quantity`. A request placing `quantity` before `sku` is schema-invalid, even though both fields are present.

## 4. How Many Elements Count as Valid?

### 4.1. Valid Examples

**A single line** with no optional elements:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-1</ord:requestId>
  <ord:items>
    <ord:item>
      <ord:sku>A</ord:sku>
      <ord:quantity>1</ord:quantity>
    </ord:item>
  </ord:items>
</ord:SubmitOrderRequest>
~~~

**Two line items, three tags, with delivery date**:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-2</ord:requestId>
  <ord:items>
    <ord:item><ord:sku>A</ord:sku><ord:quantity>3</ord:quantity></ord:item>
    <ord:item><ord:sku>B</ord:sku><ord:quantity>5</ord:quantity></ord:item>
  </ord:items>
  <ord:tag>new-customer</ord:tag>
  <ord:tag>promotion</ord:tag>
  <ord:tag>gift</ord:tag>
  <ord:requestedDeliveryDate>2026-12-05</ord:requestedDeliveryDate>
</ord:SubmitOrderRequest>
~~~

**Zero `tag` elements** is valid because `tag` has `minOccurs=0`. **Omitting the delivery date** is also valid. However, `items` and at least one `item` must always be present.

### 4.2. Invalid Examples

**Missing `items` wrapper**:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-3</ord:requestId>
</ord:SubmitOrderRequest>
~~~

**Wrapper present without any `item`**:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-4</ord:requestId>
  <ord:items/>
</ord:SubmitOrderRequest>
~~~

**`item` directly under request, skipping the wrapper**:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-5</ord:requestId>
  <ord:item><ord:sku>A</ord:sku><ord:quantity>1</ord:quantity></ord:item>
</ord:SubmitOrderRequest>
~~~

In addition, **101** `item` elements, **11** `tag` elements, `quantity=0`, or a missing `sku` all violate the schema. These errors differ from business errors like "SKU does not exist": XSD validates counts and declared types; the business system checks whether the product code is real and active.

### 4.3. Four Common List Modeling Variants

Suppose a document has a single `items` region; how child elements are declared affects whether an empty list is allowed:

| Pattern | Wrapper Declaration | Inner Item Declaration | Meaning |
| --- | --- | --- | --- |
| A: Required, non-empty | `items 1..1` | `item 1..100` | Always has wrapper and at least one item |
| B: Optional wrapper, non-empty when present | `items 0..1` | `item 1..100` | Wrapper may be omitted; if present, at least one item |
| C: Required wrapper, empty list allowed | `items 1..1` | `item 0..100` | Wrapper always present; `<items/>` is valid |
| D: Optional wrapper and empty allowed | `items 0..1` | `item 0..unbounded` | Wrapper may be omitted or present and empty |

**Do not choose B, C, or D purely by coding preference.** Ask the business: does "list omitted" differ from "an intentionally sent empty list"? If the server treats those two states differently (for instance, PATCH-like semantics in a mutating operation), the contract must express that explicitly.

## 5. Distinguishing Absent, Empty, and `xsi:nil` Elements

This is a frequent source of integration bugs when XML crosses Java/JAXB boundaries.

### 5.1. Absent Does Not Mean Empty Element

For an optional `clientNote` element:

~~~xml
<xs:element name="clientNote" type="xs:string" minOccurs="0"/>
~~~

Both cases:

~~~xml
<!-- 1: no clientNote element -->
<!-- 2: clientNote element present with empty string -->
<ord:clientNote xmlns:ord="urn:example:orders:v1"/>
~~~

are valid against the schema above. Yet their **business semantics** may differ: "no note provided" versus "an empty note provided." With `xs:string`, an empty element is a zero-length string; to forbid empty strings, add an appropriate `xs:minLength`.

### 5.2. `minOccurs=0` Does Not Automatically Allow `xsi:nil`

~~~xml
<xs:element name="clientNote" type="xs:string"
            minOccurs="0" nillable="true"/>
~~~

With this declaration, the field may be **absent** or appear with `xsi:nil="true"`:

~~~xml
<ord:clientNote
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

If `nillable="true"` is omitted, it defaults to `false`, and `xsi:nil="true"` violates the schema. In other words:

- `minOccurs` controls **element count**;
- `nillable` controls **whether a present element may carry nil state**;
- **Empty values** are governed further by the XSD type and constraints.

Do not turn on `nillable` on every field out of convenience: JAXB and cross-platform clients handle `null`, absent nodes, and `nil` differently; require a clear business reason and explicit tests.

### 5.3. An Empty List Differs from a Repeating Nil Element

Under Pattern C in Section 4, `<ord:items/>` means the wrapper is present and the list contains **0 items**. If `item` allowed `nillable="true"`, `<ord:item xsi:nil="true"/>` would still **count as one occurrence** of `item` despite containing no item data. Business-wise, a "nil order line" rarely makes sense; in the ordering example, do not enable `nillable` on `item`.

### 5.4. `maxOccurs` Limits Node Count, Not Content Size

`maxOccurs="100"` caps `item` elements inside the wrapper at 100, but does not cap the string length of `sku`, total document size, or nesting depth elsewhere. Combine:

- `xs:maxLength`/`xs:pattern` for codes.
- `xs:minInclusive`/`xs:maxInclusive` for numbers.
- Finite `maxOccurs` on collections appropriate to business bounds.
- Infrastructure limits on SOAP request body size, XML parser node/depth limits, timeouts, and memory.

Setting `maxOccurs` to `unbounded` is not "loosening limits for safety"; when processing untrusted XML, it introduces resource-exhaustion risk.

## 6. Ways to Model Lists: Which One to Choose?

### 6.1. List with Wrapper and Repeating Elements

~~~xml
<xs:element name="items">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="item" type="ord:OrderItemType"
                  minOccurs="1" maxOccurs="100"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
~~~

This is the primary choice for lists of complex objects in SOAP. XML forms `<items><item>...</item></items>`, which works smoothly with XSD validation and JAXB.

### 6.2. Unwrapped List

~~~xml
<xs:sequence>
  <xs:element name="requestId" type="xs:string"/>
  <xs:element name="item" type="ord:OrderItemType"
              minOccurs="1" maxOccurs="100"/>
</xs:sequence>
~~~

Valid XML:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-6</ord:requestId>
  <ord:item><ord:sku>A</ord:sku><ord:quantity>2</ord:quantity></ord:item>
  <ord:item><ord:sku>B</ord:sku><ord:quantity>4</ord:quantity></ord:item>
</ord:SubmitOrderRequest>
~~~

The XSD snippet at the start of this subsection is an **illustrative alternative content model** for the Section 3 request, not to be combined simultaneously with the `items` wrapper in the same declaration. An unwrapped style suits compact XML or pre-existing contracts, though if list-level metadata is later needed, structural migration and compatibility testing will be required.

### 6.3. `xs:list` Is Not an XML Element List

XSD also provides `xs:list`:

~~~xml
<xs:simpleType name="CodesType">
  <xs:list itemType="xs:token"/>
</xs:simpleType>

<xs:element name="codes" type="ord:CodesType"/>
~~~

Its XML value looks like:

~~~xml
<ord:codes xmlns:ord="urn:example:orders:v1">A B C</ord:codes>
~~~

This is a **single element** holding a whitespace-delimited lexical list; it is completely different from three elements `<ord:code>A</ord:code>`, `<ord:code>B</ord:code>`, `<ord:code>C</ord:code>`. Never use `xs:list` for lists of complex objects like order items. If you choose `xs:list`, make sure you understand whitespace rules, simple item types, JAXB binding, and partner parsing limits.

### 6.4. `xs:choice` and Repeating Groups

Sometimes each slot in a list can be one of several alternatives:

~~~xml
<xs:choice minOccurs="1" maxOccurs="3">
  <xs:element name="email" type="xs:string"/>
  <xs:element name="phone" type="xs:string"/>
</xs:choice>
~~~

This content model requires **1 to 3 total selections**, each picking `email` **or** `phone`. It does **not** mean "up to three emails and up to three phones separately"; the `choice` group itself repeats. JAXB may generate different types and collections than an `xs:sequence` with individual repeating fields; test code generation and inspect the actual wire XML.

Another mistake: writing `<xs:sequence minOccurs="0" maxOccurs="unbounded">...` repeats the entire **group**, so element counts depend on group repetitions. Place cardinality right where it represents the business rule, and avoid ambiguous structures so different validators and clients behave consistently.

## 7. From XSD to JAXB: Why Do Collections Take That Shape?

Contract-first Spring-WS usually generates JAXB classes from XSD (via XJC or a build plugin) and uses `Jaxb2Marshaller` in endpoints and clients. For any declaration with `maxOccurs > 1` or `unbounded`, JAXB typically generates a `List<T>` property.

Typical Java code generated from `OrderItemsType` (annotations and generator boilerplate omitted):

~~~java
public class OrderItemsType {
    protected List<OrderItemType> item;

    public List<OrderItemType> getItem() {
        if (item == null) {
            item = new ArrayList<>();
        }
        return this.item;
    }
}
~~~

This is an **illustrative pattern**, not a guarantee that every XJC version, binding file, or plugin configuration generates identical code. Many JAXB-generated classes expose a **live list** through the getter without generating `setItem(List<...>)`.

Adding line items:

~~~java
OrderItemsType items = new OrderItemsType();

OrderItemType first = new OrderItemType();
first.setSku("SKU-01");
// Actual Java type of quantity depends on JAXB binding.
first.setQuantity(BigInteger.valueOf(2));

items.getItem().add(first);

SubmitOrderRequest request = new SubmitOrderRequest();
request.setRequestId("REQ-2026-0001");
request.setItems(items);
~~~

`BigInteger` in the example reflects how JAXB commonly maps `xs:positiveInteger`; check your actual generated type. Class/getter/setter names here follow the example XSD for explanation and are not a promise of exact output from a specific generator/version.

### 7.1. `null`, Empty Collections, and Schema Mismatches

Several scenarios:

| Java State | XML Produced | Section 3 Contract |
| --- | --- | --- |
| `request.setItems(null)` | No `items` element | **Invalid**: wrapper is 1..1 |
| `request.setItems(new OrderItemsType())` with empty list | `<items/>` | **Invalid**: `item` is 1..100 |
| `items.getItem().add(first)` | One `item` | Valid if other fields match |
| Adding 101 elements to the list | 101 `item` tags | **Invalid**: exceeds `maxOccurs=100` |
| Setting quantity to 0 | `<quantity>0</quantity>` | **Invalid**: violates `QuantityType` |

**Key point:** successful JAXB marshaling/unmarshaling does not prove the data satisfies all XSD constraints. When contract validation is required, configure schema validation on the payload or JAXB marshaler/unmarshaler appropriately and test error cases. Even though Java exposes no list-size cap on the setter, the XSD still enforces `maxOccurs` on exchanged XML.

### 7.2. Optional Fields and Repeating Lists Cause Java/.NET Differences

A non-repeating `minOccurs=0` element usually maps to a nullable reference or an explicit presence mechanism depending on the tool. For primitive types, some generators emit a value + `"specified"` flag pair to distinguish absence. For `maxOccurs>1`, Java usually uses `List<T>`, while partners may use arrays or other collections.

Therefore **the authoritative contract is the XSD/WSDL and actual XML**, not Java field definitions. When generating clients from WSDL, verify missing wrappers, empty lists, exact upper bounds (100 items), nil elements, and `xs:sequence` order before signing off on integration.

## 8. Where Does Spring-WS Check Occurrences?

A SOAP endpoint can route by the QName of the Body root element:

~~~java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        // Assumes JAXB types were generated from orders.xsd.
        // Validate buyer permissions, SKU existence, idempotency in business layer.
        return new SubmitOrderResponse();
    }
}
~~~

This shows the endpoint signature: a runnable implementation needs business logic, a schema-valid response, JAXB configuration, and an exception resolver. **`@PayloadRoot` only handles QName routing; it does not verify that `items` contains 1..100 items.**

To validate request XML at the boundary, Spring-WS provides `PayloadValidatingInterceptor`. Example interceptor configuration (assuming Spring-WS is configured and `orders.xsd` is on the classpath):

~~~java
@Configuration
@EnableWs
public class OrderValidationConfig implements WsConfigurer {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("orders.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor payloadValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        return interceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(payloadValidator(ordersSchema()));
    }
}
~~~

This snippet omits imports and servlet/dependency setup to focus on the validation flow. Standard `@Configuration` uses Spring's proxy mechanism to resolve bean method calls; if you prefer not to rely on that or use a different style, wire the interceptor bean through another suitable configuration pattern.

Key points to remember:

1. The XSD must accurately describe the XML payload; the validator runs on the request before business code receives it, per configuration.
2. Requests with 0 or 101 `item` elements are rejected **during validation** when the interceptor is enabled; if disabled, the endpoint must still ensure valid input via appropriate checks.
3. Spring-WS uses validation error handling and `EndpointExceptionResolver` to produce SOAP Faults per scenario. Never assume every failure yields the exact same fault code/detail; test and configure the fault contract.
4. Response validation can also be enabled, which is especially valuable to catch server bugs emitting schema-invalid XML during tests. Never put sensitive debug details into SOAP Faults.

In integration, a SOAP client using `WebServiceTemplate` marshals requests with JAXB. If a client sends an oversized list, failure may come from client-side validation **if configured**, or from the server-side validator. The mere fact that `marshalSendAndReceive` starts sending does not prove the request is schema-valid.

### 8.1. Cardinality Errors and SOAP Faults

Consider a request containing `<items/>` under the Section 3 schema. The XSD reports a missing `item` element; the server can return a client-side SOAP Fault. In SOAP 1.1, request errors normally map to `Client`; SOAP 1.2 uses `Sender` and a different Fault structure. Clients should handle SOAP Faults through Spring-WS's fault pipeline rather than expecting `SubmitOrderResponse`.

Business errors like `SKU_NOT_FOUND` or `DUPLICATE_REQUEST_ID` still need dedicated exception/fault-detail mappings. Valid XML syntax and structure do not prove an order is eligible to be placed.

## 9. Compatibility When Changing `minOccurs`/`maxOccurs`

Schemas are shared contracts across independently deployed and released systems. Changing cardinality can cause active clients to be rejected or misinterpret data.

| XSD Change | Typical Consequence | What to Check |
| --- | --- | --- |
| `minOccurs=1` → `0` on a field | New server accepts missing field; existing code may assume a value is always present | `null` logic, business rules, schema-generated clients |
| `minOccurs=0` → `1` | Old requests omitting the field become invalid | All legacy clients |
| `maxOccurs=100` → `200` | New clients may send >100 items, rejected by older servers | Both client/server directions and infrastructure limits |
| `maxOccurs=unbounded` → `100` | Existing callers sending >100 items get rejected | Production traffic logs, pagination/batching options |
| `maxOccurs=1` → `unbounded` | JAXB may turn a single field into `List<T>` | Generated client/server code, serialization, WSDL |
| Adding an `items` wrapper around `item` | XML path and JAXB classes change | Legacy clients and payload mappings |
| Enabling `nillable=true` | May emit nil values unhandled by older clients | All platforms and null-handling paths |
| Adding an optional element inside `xs:sequence` | Validators using the old schema may reject new XML | Test old clients receiving new responses |
| Changing namespace URI | QNames of elements may change | Endpoint mappings, JAXB/WSDL, XPath, security policies |

Do not assume "loosening a schema is always backward-compatible": if an existing client validates against a pinned XSD, it may reject new XML; if generated code changes from a scalar field to a list, Java code may also break.

To upgrade safely, identify **who produces XML, who validates it, and who consumes it** in each direction. Test at least two combinations:

- **Old client → new server**: does old XML remain valid and preserve meaning?
- **New client → old server**: does new XML cause the old server to reject or misread it?

If a change breaks the existing contract, consider publishing a new namespace/version/operation with clear migration rules and deprecation timelines.

## 10. Cardinality and XML Security

Capping element counts is one small part of secure XML design:

- **Collection bounds:** capping `items` at 100 lines prevents oversized requests in this list, though it does not bound all XML branches.
- **Infrastructure bounds:** servers and SOAP clients must configure HTTP body limits, XML parser node/depth limits, timeouts, and memory caps to defend against oversized or pathological XML.
- **XXE defense:** configure parsers securely, disable/restrict DTD and external entities, and never feed untrusted XML to unhardened default parsers.
- **WS-Security:** XML signatures, timestamps, tokens, and encryption must be verified by a dedicated component such as WSS4J integration; counting elements with XPath does not verify signature validity.
- **TLS/Certificates:** validate trust chains, hostnames, and certificate validity for SOAP over HTTPS; TLS protects transport while WS-Security (when applied) protects message-level security per policy.
- **SOAP Faults:** return clear error codes to clients without leaking stack traces, tokens, private keys, or full XML payloads containing sensitive data into faults or logs.

A dangerous vulnerability arises when a security component verifies one XML node while the endpoint processes a different node sharing the same local name. When designing XSDs and validation, ensure QNames, parent/child structure, and the validated elements match what business logic actually consumes. Avoid overly broad XPath selectors like `//*[local-name()='item']`.

## 11. Boundary-Value Test Matrix

The `SubmitOrderRequest` contract in this lesson defines `items 1..1`, `item 1..100`, `tag 0..10`, and `requestedDeliveryDate 0..1`.

| Test Case | XSD Expectation | Explanation |
| --- | --- | --- |
| 1 `items` with 1 `item` | Valid | Lower boundary |
| 1 `items` with 100 `item`s | Valid | Upper boundary |
| `<items/>` with 0 `item`s | Invalid | Missing 1 required `item` |
| 1 `items` with 101 `item`s | Invalid | Exceeds `maxOccurs=100` |
| Missing `items` | Invalid | Wrapper is required |
| 2 `items` wrappers | Invalid | Wrapper is 1..1 |
| 0 `tag`s | Valid | 0 is permitted |
| 10 `tag`s | Valid | Exact upper bound |
| 11 `tag`s | Invalid | Exceeds upper bound |
| Missing `requestedDeliveryDate` | Valid | 0..1 field |
| 2 `requestedDeliveryDate`s | Invalid | Exceeds bound |
| `quantity=0` | Invalid | Violates `xs:positiveInteger` |
| `quantity=1000` | Invalid | Exceeds `maxInclusive=999` |
| `item` missing `sku` | Invalid | Child defaults to 1..1 |
| `tag` before `items` | Invalid | Violates `xs:sequence` order |
| Prefix changed from `ord`, same namespace URI | Valid if structure holds | Prefixes do not alter QNames |
| Namespace URI changed or omitted on `item` | Invalid | Wrong QName per schema |

These test **structural validity**. Add business tests too: SKU existence, buyer authorization, `requestId` idempotency, and inventory checks. If WS-Security is used, add tests for invalid signatures, expired timestamps, and untrusted certificates.

### 11.1. Testing Before and After Writing the Endpoint

Before building the endpoint, save XML fixtures, run XSD validation, and test JAXB client generation from the XSD/WSDL. Once Spring-WS is implemented:

- Use `MockWebServiceClient` to send XML requests to the endpoint; verify 0 and 101 items are rejected when schema validation is enabled.
- Use `MockWebServiceServer` to mock the server and inspect the actual XML sent by the SOAP client—especially wrapper structure, namespaces, element order, and SOAP Fault handling.
- Validate JAXB-marshaled responses against the XSD and verify `acceptedItemCount` matches the accepted item count per business logic.
- Test interoperability with clients generated from the WSDL on partner stacks rather than asserting Java objects in unit tests alone.

### 11.2. Practice Exercises

**Exercise 1.** Write an XSD content model for an optional `attachments` wrapper that, **when present, must contain 1 to 5** `attachment` elements. Hint: wrapper 0..1, child element 1..5. List three valid and invalid XML examples.

**Exercise 2.** If `items` must always be present, yet an empty list is allowed to mean "clear all," which exact `minOccurs` line do you change? Why not simply change `minOccurs` on the wrapper?

**Exercise 3.** You change `quantity` from a single number to a repeating list of `quantity` tiers. What changes in JAXB and business semantics? Is this a backward-compatible change?

**Exercise 4.** A client sends 150 `item`s in one request while the server caps the list at 100. How should you handle this in XSD validation, SOAP Faults, and retry documentation? Should the server silently split it into two orders?

**Exercise 5.** Given `xs:choice minOccurs="1" maxOccurs="3"` containing `email` and `phone`, can XML with two `email`s and one `phone` be valid? If the business rule requires "exactly one email, at most two phones," how should it be remodeled?

**Key takeaway:** `minOccurs` and `maxOccurs` describe **the occurrence count of a particle within its parent context**, not directly a "Java list." Designing wrappers and repeating elements properly—alongside QNames, `xs:sequence`, nullability, XSD validation, JAXB, and SOAP testing—keeps Spring-WS contracts clear and stable across integrated systems.

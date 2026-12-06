# Mapping Element Names, Attributes, and Root Elements

When using Jackson to convert XML, Java class names and property names do not necessarily match element or attribute names in XML. A system may require the root element to be `<order>`, the order ID in an XML attribute `id`, the customer name as an element `<customer-name>`, and the line-item list wrapped by `<lines>` with each item as `<line>`.

The Jackson XML module provides `XmlMapper` along with specialized annotations to describe these rules. The three most important annotations are:

- `@JacksonXmlRootElement`: sets the name and namespace for a type's root element.
- `@JacksonXmlProperty`: sets the name/namespace for a property and specifies whether the property is an XML attribute.
- `@JacksonXmlElementWrapper`: controls the wrapper element surrounding a collection.

In addition, `@JacksonXmlText` maps a property to the direct text content of an element. When designing models, clearly distinguish elements, attributes, wrappers, and roots because they produce different XML structures even though they are all represented as Java properties.

The examples use Jackson 2.x with `jackson-dataformat-xml`. Use the same version for `jackson-core`, `jackson-databind`, `jackson-annotations`, and the XML module, preferably via the project's BOM.

## 1. Installing and Creating `XmlMapper`

To use XML, the project needs the `jackson-dataformat-xml` dependency:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-xml</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

`jackson.version` should be managed centrally using the Jackson BOM or existing dependency management so module versions do not drift.

Creating the mapper:

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();
```

`XmlMapper` is the dedicated mapper for XML. It uses Jackson Databind to map objects and the Jackson XML module to read/write XML via StAX. Do not use the default JSON `ObjectMapper` to read XML; use `XmlMapper` or a mapper configured with `XmlFactory`.

Serialization and deserialization example:

```java
String xml = xmlMapper.writeValueAsString(order);
Order restored = xmlMapper.readValue(xml, Order.class);
```

The result depends on annotations on the model and mapper configuration. If no explicit name is declared, Jackson XML infers names from metadata/properties according to default rules; for public XML contracts, declare the required local names explicitly to avoid depending on class or accessor names.

## 2. Distinguishing Root Elements, Child Elements, and Attributes

XML has a different structure from a JSON object. An element can contain attributes, child elements, and text content:

```xml
<order id="ORD-100" status="created">
    <customer-name>An Nguyen</customer-name>
    <total currency="VND">150000</total>
</order>
```

In the example:

- `order` is the document's **root element**.
- `id` and `status` are **XML attributes** of the root.
- `customer-name` is a **child element**.
- `total` is a child element with a `currency` attribute and text content `150000`.

A Java model can represent these parts with separate properties, while annotations decide where they are written in XML.

| XML Part | Common Jackson XML Annotation |
|---|---|
| Root element name | `@JacksonXmlRootElement` |
| Child element name | `@JacksonXmlProperty(localName = "...")` |
| XML attribute name | `@JacksonXmlProperty(isAttribute = true, localName = "...")` |
| Collection wrapper | `@JacksonXmlElementWrapper(localName = "...")` |
| Unwrapped collection | `@JacksonXmlElementWrapper(useWrapping = false)` |
| Direct text inside an element | `@JacksonXmlText` |

Do not confuse an XML attribute with a child element. For example, `id="ORD-100"` differs from `<id>ORD-100</id>`, even though both can map to a Java property named `id`.

## 3. Naming the Root Element with `@JacksonXmlRootElement`

By default, the root element name may be inferred from the Java type. If the XML contract requires a specific root name, declare `@JacksonXmlRootElement` on the class:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "order")
public class Order {
    private String id;
    private String customerName;

    // constructors, getters, and setters
}
```

Serialize:

```java
Order order = new Order();
order.setId("ORD-100");
order.setCustomerName("An Nguyen");

String xml = xmlMapper.writeValueAsString(order);
```

The root element is written with the name `order`:

```xml
<order>
    <id>ORD-100</id>
    <customerName>An Nguyen</customerName>
</order>
```

`localName` is the local part of the QName. If the XML uses a namespace, you can also declare `namespace`:

```java
@JacksonXmlRootElement(
        localName = "order",
        namespace = "urn:example:orders"
)
public class Order {
    // ...
}
```

When writing XML, Jackson can generate appropriate namespace declarations and prefixes. Prefixes like `ns1` or `ord` are document aliases; the namespace URI is the meaningful identifier. When checking XML, compare the namespace URI and local name instead of relying on a specific prefix.

### 3.1. The Root Element Is Not a Regular Property

`@JacksonXmlRootElement` applies to the element wrapping the object at the document level. It does not rename a field inside the object.

Example:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    @JacksonXmlProperty(localName = "order-number")
    private String id;
}
```

XML looks like:

```xml
<order>
    <order-number>ORD-100</order-number>
</order>
```

The root is `order`; the child element is `order-number`. The two names are configured in two separate annotations.

### 3.2. Reading the Root Element

Reading XML into a Java type:

```java
Order order = xmlMapper.readValue(xml, Order.class);
```

Jackson XML reads the root element as the wrapper for the object and maps the inner attributes/child elements to properties. `@JacksonXmlRootElement` is where the desired root name of the type is declared, which is especially important when serializing.

If the contract strictly requires the root to match an exact QName, verify that with integration tests and/or check with a StAX reader before binding. Do not assume that merely passing `Order.class` replaces all root-name validation across every configuration and version. A root name is not a Java property that can be validated with `@NotBlank`.

## 4. Renaming Child Elements with `@JacksonXmlProperty`

Java property names usually follow camelCase, whereas an XML contract might use kebab-case, snake_case, or legacy names. Use `localName` to set the element name:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;

public class Order {
    private String id;

    @JacksonXmlProperty(localName = "customer-name")
    private String customerName;

    // getters and setters
}
```

XML:

```xml
<order>
    <id>ORD-100</id>
    <customer-name>An Nguyen</customer-name>
</order>
```

`@JacksonXmlProperty(localName = "customer-name")` renames the property to a child element with local name `customer-name`. It does not alter the Java field name or method names.

You can place the annotation on the field, getter, or setter according to how Jackson discovers properties. Within a model, choose a consistent placement to avoid conflicting metadata between fields and accessors.

### 4.1. Explicit Property Names vs. Naming Strategies

Jackson Databind has naming strategies like `SNAKE_CASE`, but XML contracts often require exact element names. Use `@JacksonXmlProperty(localName = "...")` when the wire name must be fixed.

Example:

```java
@JacksonXmlProperty(localName = "customer-name")
private String customerName;
```

If you rely solely on a naming strategy, names may be transformed by general rules and may not match the XML schema. Test the actual names written by `XmlMapper`.

### 4.2. Setting Element Names on Getters or Setters

Annotations can be placed on accessors:

```java
public class Customer {
    private String displayName;

    @JacksonXmlProperty(localName = "display-name")
    public String getDisplayName() {
        return displayName;
    }

    @JacksonXmlProperty(localName = "display-name")
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Jackson merges field/getter/setter into a logical property according to introspection rules. If different members carry different annotations, the result can be confusing. A maintainable approach is to place the annotation in one clear location or keep metadata consistent across related accessors.

## 5. Mapping XML Attributes with `isAttribute = true`

To write a Java property as an XML attribute, use `@JacksonXmlProperty(isAttribute = true)`:

```java
public class Order {
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String orderId;

    @JacksonXmlProperty(isAttribute = true, localName = "status")
    private String state;

    @JacksonXmlProperty(localName = "customer-name")
    private String customerName;

    // getters and setters
}
```

XML:

```xml
<order id="ORD-100" status="created">
    <customer-name>An Nguyen</customer-name>
</order>
```

Key points to remember:

- `isAttribute = true` makes the property an XML attribute of the current element.
- `localName` sets the attribute name.
- Properties without `isAttribute = true` are usually represented as child elements per XML module rules.
- Attributes are scalar values; do not use an attribute to represent child objects or complex collections.

### 5.1. Reading Attributes into Java Properties

With the annotations above, XML input:

```xml
<order id="ORD-100" status="created">
    <customer-name>An Nguyen</customer-name>
</order>
```

can be read as:

```java
Order order = xmlMapper.readValue(xml, Order.class);

assertEquals("ORD-100", order.getOrderId());
assertEquals("created", order.getState());
assertEquals("An Nguyen", order.getCustomerName());
```

XML attributes are typically parsed as text before conversion to Java types. If the property is `int`, `boolean`, enum, or a date type, Jackson continues applying the corresponding deserializer. A malformed attribute value can still cause a mapping exception even if the XML syntax is valid.

### 5.2. Attributes and Elements with the Same Name

XML allows an attribute and a child element to share the same local name within the same element:

```xml
<item code="A-1">
    <code>display-code</code>
</item>
```

In the model, distinguish the two properties with appropriate annotations and accessors. However, avoid designing an ambiguous contract if distinct names can be chosen, such as `code` for the attribute and `display-code` for the child element.

### 5.3. Attributes Have No Nested Structure

Do not declare a complex object as an attribute:

```java
@JacksonXmlProperty(isAttribute = true)
private Address address;
```

An XML attribute only holds a single text value and cannot carry nested structure like an element. Represent `Address` using a child element:

```xml
<customer>
    <address>
        <city>Hanoi</city>
        <street>Example Street</street>
    </address>
</customer>
```

## 6. Combining Root, Attributes, and Child Elements in One Model

Complete example:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "order")
public class Order {
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String orderId;

    @JacksonXmlProperty(isAttribute = true, localName = "status")
    private String status;

    @JacksonXmlProperty(localName = "customer-name")
    private String customerName;

    public Order() {
    }

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }
}
```

Create and serialize:

```java
XmlMapper mapper = new XmlMapper();

Order order = new Order();
order.setOrderId("ORD-100");
order.setStatus("created");
order.setCustomerName("An Nguyen");

String xml = mapper.writeValueAsString(order);
```

The XML has an equivalent structure:

```xml
<order id="ORD-100" status="created">
  <customer-name>An Nguyen</customer-name>
</order>
```

Deserialize:

```java
Order restored = mapper.readValue(xml, Order.class);

assertEquals("ORD-100", restored.getOrderId());
assertEquals("created", restored.getStatus());
assertEquals("An Nguyen", restored.getCustomerName());
```

XML serializers may choose different line breaks, indentation, or attribute ordering. If the contract does not require byte-for-byte formatting, check structure and values instead of comparing whole strings.

## 7. Mapping Collections with a Wrapper Element

An XML list often has a wrapper element containing the items:

```xml
<order>
    <lines>
        <line sku="KB-01">
            <quantity>2</quantity>
        </line>
        <line sku="MS-02">
            <quantity>1</quantity>
        </line>
    </lines>
</order>
```

Here:

- `lines` is the collection's wrapper element.
- Each `line` is an item element.
- `sku` is an attribute of the item.
- `quantity` is a child element of the item.

Declaration:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlElementWrapper;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;

public class Order {
    @JacksonXmlElementWrapper(localName = "lines")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> lines;

    // getters and setters
}
```

Item:

```java
public class OrderLine {
    @JacksonXmlProperty(isAttribute = true, localName = "sku")
    private String sku;

    @JacksonXmlProperty(localName = "quantity")
    private int quantity;

    // getters and setters
}
```

`@JacksonXmlElementWrapper(localName = "lines")` names the element enclosing the collection. `@JacksonXmlProperty(localName = "line")` names each element inside the collection.

### 7.1. Why Declare Both Wrapper and Item Names?

Wrapper and item are two different levels. If you only rename the wrapper, the item name may still be inferred from the property name or element type according to default rules. To keep the XML contract clear, declare both when the schema requires specific names.

Example:

```java
@JacksonXmlElementWrapper(localName = "order-lines")
@JacksonXmlProperty(localName = "order-line")
private List<OrderLine> lines;
```

XML:

```xml
<order-lines>
    <order-line>...</order-line>
    <order-line>...</order-line>
</order-lines>
```

## 8. Unwrapped Collections Using `useWrapping = false`

Some XML schemas require items to repeat directly under the root without a surrounding element:

```xml
<order>
    <line sku="KB-01">
        <quantity>2</quantity>
    </line>
    <line sku="MS-02">
        <quantity>1</quantity>
    </line>
</order>
```

Use:

```java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "line")
private List<OrderLine> lines;
```

`useWrapping = false` instructs Jackson not to create a separate wrapper for the collection. Each element is written as a repeated child element.

Reading XML of the same structure into `List<OrderLine>` also uses the annotation on the property. If the XML has a wrapper while the model declares `useWrapping = false`, the structure may not match; align the annotation with the XSD or actual contract.

### 8.1. Comparing the Two Collection Styles

| Structure | Annotation |
|---|---|
| `<lines><line/> <line/></lines>` | `@JacksonXmlElementWrapper(localName = "lines")` + `@JacksonXmlProperty(localName = "line")` |
| `<line/> <line/>` directly under root | `@JacksonXmlElementWrapper(useWrapping = false)` + `@JacksonXmlProperty(localName = "line")` |

Do not confuse the wrapper element with the item element. When reading an XML schema with complex names, identify precisely which element represents the collection and which represents each record.

## 9. Element Names in Collections and Scalar Types

Collections do not only hold objects; they can also hold scalars like strings or integers.

Example XML:

```xml
<customer>
    <phone>0900000001</phone>
    <phone>0900000002</phone>
</customer>
```

Model:

```java
public class Customer {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "phone")
    private List<String> phones;

    // getter and setter
}
```

Each `phone` element maps to a string in the list. If the schema has a wrapper:

```xml
<customer>
    <phones>
        <phone>0900000001</phone>
        <phone>0900000002</phone>
    </phones>
</customer>
```

then declare the `phones` wrapper and `phone` item accordingly.

For scalar collections, test the cases of an empty list, missing wrapper, single item, and multiple items. Some schemas distinguish an absent wrapper from an empty wrapper; a `List<T>` model may not preserve all of this distinction without using an additional representation type.

## 10. Mapping Text Content with `@JacksonXmlText`

An XML element can contain text directly alongside attributes:

```xml
<price currency="VND">150000</price>
```

The `currency` property is an attribute; the value `150000` is the text content of the `price` element, not inside a child element named `value`.

Model:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlText;

public class Price {
    @JacksonXmlProperty(isAttribute = true, localName = "currency")
    private String currency;

    @JacksonXmlText
    private BigDecimal amount;

    // getters and setters
}
```

`@JacksonXmlText` marks the property that holds the direct text content of the element. It is typically used for scalar types or simple content, combined with attributes.

Avoid using `@JacksonXmlText` for multiple independent text properties within the same element. An XML element has a single text content region, which may interleave with child elements in mixed content; a plain POJO cannot automatically represent arbitrary interleaved ordering.

## 11. Namespaces for Root and Child Elements

XML namespaces distinguish elements by namespace URI and local name. Example:

```xml
<ord:order xmlns:ord="urn:example:orders" id="ORD-100">
    <ord:customer-name>An Nguyen</ord:customer-name>
</ord:order>
```

The prefix `ord` is bound to the namespace URI `urn:example:orders`. The prefix is merely an alias; an equivalent document can use a different prefix or a default namespace:

```xml
<order xmlns="urn:example:orders" id="ORD-100">
    <customer-name>An Nguyen</customer-name>
</order>
```

Declaring namespaces in annotations:

```java
@JacksonXmlRootElement(
        localName = "order",
        namespace = "urn:example:orders"
)
public class Order {
    @JacksonXmlProperty(
            localName = "customer-name",
            namespace = "urn:example:orders"
    )
    private String customerName;
}
```

`namespace` is a URI, not a prefix. Do not write `namespace = "ord"` just because the XML uses the `ord` prefix.

### 11.1. Attribute Namespaces Have Different Rules from Elements

In XML Namespaces, a default namespace applies to unprefixed elements, but it does not automatically apply to unprefixed attributes. For example, in:

```xml
<order xmlns="urn:example:orders" id="ORD-100"/>
```

the `order` element belongs to the `urn:example:orders` namespace, whereas the `id` attribute belongs to no namespace.

If an attribute needs a namespace, declare the appropriate namespace and verify that the written XML has the prefix/namespace declaration matching the schema. Do not infer that an attribute automatically inherits the element's default namespace.

### 11.2. Testing Namespaces with QName

Do not just check the string `<ord:order>` because the prefix can change while the namespace remains the same. When testing with StAX or DOM, compare:

- `localPart`: the local name, e.g., `order`.
- `namespaceURI`: the namespace URI, e.g., `urn:example:orders`.

That is the complete identifier of an element in namespace-aware XML.

## 12. XML Root Name and `@JsonRootName`

Jackson Databind has `@JsonRootName`, while Jackson XML provides `@JacksonXmlRootElement`. When working with XML, use the dedicated XML annotation to clearly express intent regarding the root element and namespace.

Example:

```java
@JacksonXmlRootElement(localName = "customer")
public class Customer {
    // ...
}
```

Do not confuse JSON's `SerializationFeature.WRAP_ROOT_VALUE` with the XML root element mechanism. XML always has a single document element per document structure; `XmlMapper` handles the root element according to XML format rules. If an application shares a model for JSON and XML, test both mappers because annotation/root behavior can differ by format.

## 13. Controlling Root Name and Wrapper Types When Serializing

When serializing an object directly, `@JacksonXmlRootElement` dictates the root name. If serializing a collection or needing a root wrapper with a dedicated structure, create an explicit wrapper model instead of relying on collection names or a root-level list.

Example:

```java
@JacksonXmlRootElement(localName = "orders")
public class OrdersDocument {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "order")
    private List<Order> orders;

    // getters and setters
}
```

XML:

```xml
<orders>
    <order id="ORD-100">...</order>
    <order id="ORD-101">...</order>
</orders>
```

A wrapper class stabilizes the root name and clearly describes the document contract. It is also the appropriate place to add metadata such as `generatedAt`, `schemaVersion`, or source system.

## 14. Distinguishing Missing Properties, Null, and Empty Elements

XML has multiple ways to represent the absence of data:

```xml
<customer/>
```

```xml
<customer><name/></customer>
```

```xml
<customer><name></name></customer>
```

```xml
<customer><name xsi:nil="true" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/></customer>
```

These cases are not necessarily equivalent in schema or binding. An absent element, an empty element, and an element with `xsi:nil` may be handled differently depending on the Java type, annotations, and module configuration.

If the contract needs to distinguish these states, write specific tests with real XML. Do not assume all empty forms become `null` or an empty string. For collections, a missing wrapper and an empty wrapper can also carry different meanings.

## 15. Checking the Root Name Before Binding When the Contract Is Strict

`XmlMapper.readValue(xml, Order.class)` maps XML content into `Order`. If the system needs to verify the exact root QName, it can inspect it using StAX before Databind.

Illustrative example:

```java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();
inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
inputFactory.setProperty("javax.xml.stream.isSupportingExternalEntities", false);

try (StringReader input = new StringReader(xml)) {
    XMLStreamReader reader = inputFactory.createXMLStreamReader(input);

    while (reader.hasNext()
            && reader.getEventType() != XMLStreamConstants.START_ELEMENT) {
        reader.next();
    }

    QName rootName = reader.getName();
    if (!"order".equals(rootName.getLocalPart())
            || !"urn:example:orders".equals(rootName.getNamespaceURI())) {
        throw new InvalidXmlRootException("Unexpected XML root element");
    }

    reader.close();
}

Order order = xmlMapper.readValue(xml, Order.class);
```

This illustrative snippet uses `XMLInputFactory` and the StAX API; production code needs to close the reader in `finally`/try-with-resources appropriately for the actual API. The example also shows disabling DTDs and external entities on the StAX factory to prevent XML external entity (XXE) issues if the parser provider supports these properties. Confirm the security configuration on the running provider.

To avoid parsing XML twice, you can build a pipeline using the same StAX reader/`XmlFactory` for validation and binding. That requires configuring reader ownership properly and checking the Jackson XML version. For small payloads, parsing the root first and binding again may be simple, though it adds overhead.

## 16. Reading and Writing XML with a Complete Example

Model:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String id;

    @JacksonXmlProperty(localName = "customer-name")
    private String customerName;

    @JacksonXmlElementWrapper(localName = "lines")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> lines;

    public Order() {
    }

    // getters and setters
}

public class OrderLine {
    @JacksonXmlProperty(isAttribute = true, localName = "sku")
    private String sku;

    @JacksonXmlProperty(localName = "quantity")
    private int quantity;

    public OrderLine() {
    }

    // getters and setters
}
```

Write:

```java
XmlMapper mapper = new XmlMapper();

Order order = new Order();
order.setId("ORD-100");
order.setCustomerName("An Nguyen");
order.setLines(List.of(
        new OrderLine("KB-01", 2),
        new OrderLine("MS-02", 1)
));

String xml = mapper.writeValueAsString(order);
```

Structurally expected XML:

```xml
<order id="ORD-100">
  <customer-name>An Nguyen</customer-name>
  <lines>
    <line sku="KB-01">
      <quantity>2</quantity>
    </line>
    <line sku="MS-02">
      <quantity>1</quantity>
    </line>
  </lines>
</order>
```

Read:

```java
Order restored = mapper.readValue(xml, Order.class);

assertEquals("ORD-100", restored.getId());
assertEquals("An Nguyen", restored.getCustomerName());
assertEquals(2, restored.getLines().size());
assertEquals("KB-01", restored.getLines().get(0).getSku());
```

When writing real code, add the appropriate constructors, getters/setters, or creators that Jackson needs. The example above focuses on annotations shaping the XML.

## 17. Testing XML Structurally Instead of Fragile String Comparison

XML serializers can change indentation, quote style, namespace prefixes, or attribute order without changing the XML meaning. Therefore, tests should inspect structure with an XML-aware parser or XPath when the contract does not require byte-for-byte matching.

Example using DOM:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(new InputSource(new StringReader(xml)));

Element root = document.getDocumentElement();
assertEquals("order", root.getLocalName() == null
        ? root.getNodeName()
        : root.getLocalName());
assertEquals("ORD-100", root.getAttribute("id"));
```

For XML with namespaces, enable `namespaceAware` and check `getLocalName()` along with `getNamespaceURI()`. If tests only use `getNodeName()`, prefixes may make assertions dependent on how the serializer picks prefixes.

In tests using an XML parser on untrusted data, configure DTD/external entities safely as discussed earlier; do not use an unsafe test parser and copy that configuration into production.

### 17.1. Testing XML Output

```java
@Test
void writesRootAttributeAndNamedElement() throws Exception {
    Order order = new Order();
    order.setId("ORD-100");
    order.setCustomerName("An Nguyen");

    String xml = mapper.writeValueAsString(order);
    Document document = parseSecurely(xml);
    Element root = document.getDocumentElement();

    assertEquals("order", root.getLocalName());
    assertEquals("ORD-100", root.getAttribute("id"));
    assertEquals("An Nguyen",
            root.getElementsByTagName("customer-name")
                    .item(0).getTextContent());
}
```

`parseSecurely()` is a test helper that must be configured as namespace-aware and with DTD/external entities disabled. If the XML has namespaces, use `getElementsByTagNameNS(namespaceUri, localName)` instead of searching by non-namespaced names.

### 17.2. Testing Deserialization

```java
@Test
void readsAttributeAndElementIntoProperties() throws Exception {
    String xml = """
            <order id="ORD-100">
                <customer-name>An Nguyen</customer-name>
            </order>
            """;

    Order order = mapper.readValue(xml, Order.class);

    assertEquals("ORD-100", order.getId());
    assertEquals("An Nguyen", order.getCustomerName());
}
```

Testing serialization and deserialization separately helps pinpoint which direction an annotation affects. Add round-trip tests when ensuring the application's XML output can be read back into the same data.

## 18. When XML Schema Has Element Names Different from Java Types

Some schemas use plural names for wrappers, singular names for items, and abbreviations for fields. There is no need to rename Java classes or fields to match the schema.

Example:

```java
@JacksonXmlRootElement(localName = "invoice-document")
public class Invoice {
    @JacksonXmlProperty(isAttribute = true, localName = "invoice-no")
    private String number;

    @JacksonXmlProperty(localName = "bill-to")
    private Customer customer;

    @JacksonXmlElementWrapper(localName = "invoice-lines")
    @JacksonXmlProperty(localName = "invoice-line")
    private List<InvoiceLine> lines;
}
```

Java names can remain `Invoice`, `number`, `customer`, `lines`; annotations keep the wire format faithful to the schema. This keeps the domain model from being forced to adopt a specific XML partner's naming convention.

If multiple systems have different schemas, consider separate DTOs per integration or mix-ins. Avoid overloading a single model with too many annotations and conditions to serve unrelated schemas.

## 19. XML Namespaces and Multiple Schemas with the Same Local Name

Two elements with the same local name but different namespaces are two different QNames:

```xml
<a:status xmlns:a="urn:system-a">active</a:status>
```

```xml
<b:status xmlns:b="urn:system-b">active</b:status>
```

If a model only configures `localName = "status"` while omitting the namespace in a multi-vocabulary integration, it may map the wrong element or fail to match the schema.

Declaring the namespace:

```java
@JacksonXmlProperty(
        localName = "status",
        namespace = "urn:system-a"
)
private String status;
```

Specify the URI explicitly in annotations when namespaces are part of the contract. When testing, compare the URI rather than the prefix. XML prefixes can change without altering the QName.

## 20. Differences Between XML Attributes and Elements in Schemas

An XSD may specify a field as an attribute:

```xml
<xs:complexType name="OrderType">
    <xs:sequence>
        <xs:element name="customer-name" type="xs:string"/>
    </xs:sequence>
    <xs:attribute name="id" type="xs:string" use="required"/>
</xs:complexType>
```

In the Jackson model:

```java
@JacksonXmlProperty(isAttribute = true, localName = "id")
private String id;

@JacksonXmlProperty(localName = "customer-name")
private String customerName;
```

Jackson XML annotations control mapping; they do not automatically perform full XSD validation. If you need to verify that `id` is required, element ordering, occurrences, restrictions, namespaces, or patterns per XSD, run separate XML Schema validation using JAXP or a suitable schema tool.

Successful deserialization does not prove the document complies with the entire XSD. Jackson XML is data binding, not a replacement for a schema validator.

## 21. Limitations When Mapping Mixed Content

XML can interleave text and child elements:

```xml
<description>
    This product supports <em>fast</em> charging.
</description>
```

This is mixed content. A simple POJO with a `String text` property and a `List<Emphasis> emphasis` property will not necessarily preserve the interleaved text/element order during round-trips.

`@JacksonXmlText` is suitable for simple text content, often combined with attributes, but it is not a general solution for reconstructing arbitrary mixed-content documents. If content ordering matters, consider:

- Using DOM/StAX to process the event sequence directly.
- Storing content in a specialized node structure.
- Using a separate XML model instead of forcing it into a standard POJO.
- Writing a custom serializer/deserializer if the schema is stable and logic is controllable.

## 22. Common Mistakes

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Root element uses class name instead of schema name | `@JacksonXmlRootElement` not declared | Set `localName` explicitly on the class |
| Field written as element when schema requires attribute | Missing `isAttribute = true` | Use `@JacksonXmlProperty(isAttribute = true)` |
| XML has `<lines><line/></lines>` but model reads incorrectly | Wrapper and item names mismatch | Declare `@JacksonXmlElementWrapper` and `@JacksonXmlProperty` |
| XML requires items repeated directly but output has wrapper | Collection uses default wrapping | Set `@JacksonXmlElementWrapper(useWrapping = false)` |
| Element name violates convention | Relying on Java name or naming strategy | Set `localName` per the XML contract |
| Namespace mismatch | Confusing prefix with URI or omitting namespace | Declare URI and test QName |
| Attribute does not belong to expected namespace | Thinking default namespace applies to unprefixed attributes | Declare attribute namespace explicitly if schema requires |
| Text content placed inside a child element | Missing `@JacksonXmlText` | Map text directly when model fits |
| Mixed-content round-trip loses order | POJO does not retain mixed-content event order | Use StAX/DOM or specialized XML model |
| Deserialization succeeds but violates XSD | Jackson binding does not replace schema validation | Run a separate XSD validator |
| Tests fail due to prefix/indentation | Comparing raw XML strings | Parse XML and assert QName/attributes/elements |

## 23. Workflow for Mapping an XML Contract

When receiving a schema or XML sample from a partner, follow this sequence:

1. Identify the root element and namespace URI.
2. List the root's attributes and direct child elements.
3. For each collection, determine whether it has a wrapper and the item element name.
4. Classify each property as an attribute, element, or text content.
5. Create Java DTOs independent of XML naming conventions.
6. Use `@JacksonXmlRootElement` for the root and `@JacksonXmlProperty` for properties.
7. Use `@JacksonXmlElementWrapper` to describe wrappers/list items.
8. Use `@JacksonXmlText` only when content is truly direct text.
9. Declare namespace URIs on the proper elements/attributes.
10. Test missing, empty, nil, single-item, and multi-item cases.
11. Test serialization and deserialization separately; test QNames instead of prefixes.
12. If XSD is a mandatory contract, run independent schema validation.

## 24. Key Takeaways

In Jackson XML, `@JacksonXmlRootElement` names the root element; `@JacksonXmlProperty(localName = ...)` names child elements; `@JacksonXmlProperty(isAttribute = true)` maps properties to XML attributes; `@JacksonXmlElementWrapper` controls collection wrappers; and `@JacksonXmlText` maps direct text content.

Read the XML schema according to its actual root, attribute, child element, collection wrapper, and namespace structure before designing the model. Java names can follow application conventions while annotations ensure XML names match the contract. Verify with `XmlMapper` in both directions, compare QNames/structure rather than relying on prefixes or indentation, and use a separate XSD validator when full schema compliance verification is needed.

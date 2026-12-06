# Mapping Collections With or Without a Wrapper Element

XML represents collections differently from JSON. In JSON, a list is typically an array under a property. In XML, a list can be represented by a wrapper element containing child elements, or by multiple same-named elements placed directly under the parent element.

Jackson XML supports both representations through **`@JacksonXmlElementWrapper`**. This annotation specifies whether the collection is enclosed in a wrapper element. Combined with **`@JacksonXmlProperty`**, an application can control the wrapper name and the name of each item.

Two common XML shapes:

```xml
<order>
  <lines>
    <line>...</line>
    <line>...</line>
  </lines>
</order>
```

and:

```xml
<order>
  <line>...</line>
  <line>...</line>
</order>
```

The first form has the `lines` wrapper; the second has no wrapper and repeats `line` elements directly inside `order`. Choosing the right mapping is essential so serialization and deserialization match the external system's XML contract.

## 1. Jackson XML and XmlMapper

Jackson XML resides in the `jackson-dataformat-xml` module. The primary class for reading/writing XML is `XmlMapper`, a mapper extending Databind to work with an XML parser/generator.

Add the dependency aligned with the version train of the application's remaining Jackson modules.

**Maven:**

```xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-xml</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

**Gradle:**

```groovy
implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml:${jacksonVersion}")
```

If the project uses the Jackson BOM or framework dependency management, let the BOM manage versions rather than setting a separate version that might drift from `jackson-core` and `jackson-databind`.

Create the mapper:

```java
XmlMapper xmlMapper = new XmlMapper();
```

Or use the builder if the project uses the corresponding version's builder API:

```java
XmlMapper xmlMapper = XmlMapper.builder().build();
```

Commonly used XML annotations belong to the package:

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlElementWrapper;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;
```

Jackson XML uses dedicated annotations because the concepts of elements, attributes, and wrappers are not completely equivalent to JSON properties.

## 2. Wrapped Collections

Suppose an order has multiple order lines:

```java
public class OrderLine {
    private String sku;
    private int quantity;

    public OrderLine() {
    }

    public OrderLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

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
```

Order DTO:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    private String id;

    @JacksonXmlElementWrapper(localName = "lines")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> lines;

    public Order() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void setLines(List<OrderLine> lines) {
        this.lines = lines;
    }
}
```

The two annotations on the collection have different responsibilities:

- `@JacksonXmlElementWrapper(localName = "lines")` creates an enclosing element named `lines`.
- `@JacksonXmlProperty(localName = "line")` names each item inside the collection as `line`.

The resulting XML looks like:

```xml
<order>
  <id>ORD-100</id>
  <lines>
    <line>
      <sku>BOOK-01</sku>
      <quantity>2</quantity>
    </line>
    <line>
      <sku>PEN-02</sku>
      <quantity>5</quantity>
    </line>
  </lines>
</order>
```

The wrapper is a separate element surrounding the items. The items remain repeated elements with the same name.

### 2.1. Default Wrapper Behavior

Jackson XML uses a wrapper for collections by default in standard configuration. Without annotations, the wrapper name and item name may be inferred from the property name according to the mapper's introspection rules.

For example, a `lines` property could produce a structure like:

```xml
<lines>
  <lines>...</lines>
  <lines>...</lines>
</lines>
```

When an XML contract requires different wrapper and item names, explicitly declare both `@JacksonXmlElementWrapper` and `@JacksonXmlProperty`. This avoids relying on default names and makes the structure easier to read.

### 2.2. Renaming the Wrapper

The wrapper name is set via `localName`:

```java
@JacksonXmlElementWrapper(localName = "orderLines")
@JacksonXmlProperty(localName = "line")
private List<OrderLine> lines;
```

XML:

```xml
<orderLines>
  <line>...</line>
</orderLines>
```

The Java property name remains `lines`; only the XML element name changes. Use this approach when an XML contract already exists and does not match Java naming conventions.

## 3. Unwrapped Collections

Some XML contracts do not use a container element. Items appear directly under the parent element:

```xml
<order>
  <id>ORD-100</id>
  <line>
    <sku>BOOK-01</sku>
    <quantity>2</quantity>
  </line>
  <line>
    <sku>PEN-02</sku>
    <quantity>5</quantity>
  </line>
</order>
```

To produce this structure, use `useWrapping = false`:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    private String id;

    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> lines;

    // Getters and setters
}
```

`@JacksonXmlElementWrapper(useWrapping = false)` instructs Jackson not to create an enclosing element for the collection. Each element in the list is written directly as a `line` element at the level of `order`.

### 3.1. Why Is JacksonXmlProperty Still Needed?

When omitting the wrapper, `@JacksonXmlElementWrapper` only decides that the collection has no container. Each item's name is controlled by `@JacksonXmlProperty`:

```java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "product")
private List<OrderLine> lines;
```

The result is multiple `<product>` elements directly under `<order>`. The Java field name `lines` does not have to match the XML item name.

Do not merely set `useWrapping = false` and assume Jackson will pick the exact item name expected by an external schema. If element names matter in the contract, declare `localName` explicitly.

### 3.2. When Is the Unwrapped Form Appropriate?

Use an unwrapped collection when:

- The external system's XML repeats the same element directly under the parent.
- The XSD schema declares an element with `maxOccurs` greater than 1 without a separate container.
- Compatibility with a legacy XML format lacking a wrapper is required.
- The parent element is already the semantic container and does not need an extra XML level.

If you have control over designing a new schema, wrappers often make collection boundaries clearer, especially when representing empty collection states. However, the actual format of the integrated system is always the deciding factor.

## 4. Comparing Wrapped and Unwrapped

Both representations hold the same Java data yet produce different XML:

| Characteristic | Wrapped | Unwrapped |
|---|---|---|
| Wrapper element | Yes | No |
| Item element | Nested inside wrapper | Directly under parent |
| Annotation | `@JacksonXmlElementWrapper(localName = "lines")` | `@JacksonXmlElementWrapper(useWrapping = false)` |
| Item name | `@JacksonXmlProperty(localName = "line")` | `@JacksonXmlProperty(localName = "line")` |
| Empty collection | Can be represented by an empty wrapper | No items, so usually no distinct marker distinguishing empty from absent |
| XSD contract | Usually a container element holding repeated items | Usually repeated items directly under parent |

Choose based on the XML schema or actual sample payloads, not solely on the Java `List` structure.

## 5. Reading Wrapped Collection XML

When a property is configured with a wrapper, Jackson expects an enclosing element containing the items. Example:

```xml
<order>
  <id>ORD-100</id>
  <lines>
    <line>
      <sku>BOOK-01</sku>
      <quantity>2</quantity>
    </line>
    <line>
      <sku>PEN-02</sku>
      <quantity>5</quantity>
    </line>
  </lines>
</order>
```

Deserialize:

```java
XmlMapper mapper = new XmlMapper();
Order order = mapper.readValue(xml, Order.class);

System.out.println(order.getLines().size());
System.out.println(order.getLines().get(0).getSku());
```

Jackson enters the `lines` wrapper, reads the `line` elements inside, and constructs `List<OrderLine>`.

Wrapper and item names must match the configuration. If the source XML uses `<items>` and `<item>`, the annotations must reflect those exact two names.

## 6. Reading Unwrapped Collection XML

With `useWrapping = false`, items appear directly under the parent:

```xml
<order>
  <id>ORD-100</id>
  <line>
    <sku>BOOK-01</sku>
    <quantity>2</quantity>
  </line>
  <line>
    <sku>PEN-02</sku>
    <quantity>5</quantity>
  </line>
</order>
```

Deserialize using the same unwrapped DTO:

```java
Order order = mapper.readValue(xml, Order.class);

for (OrderLine line : order.getLines()) {
    System.out.println(line.getSku());
}
```

Jackson gathers repeated `line` elements into a collection. No manual XML traversal with DOM or StAX is needed for normal bean mapping cases.

If `useWrapping = false` is omitted from the DTO while the XML lacks a wrapper, the XML structure and mapping metadata no longer match. Configure explicitly and test against actual partner payloads.

## 7. Configuring the Default Wrapper on JacksonXmlModule

In addition to per-property annotations, Jackson XML lets you set a collection wrapper default via `JacksonXmlModule`:

```java
JacksonXmlModule xmlModule = new JacksonXmlModule();
xmlModule.setDefaultUseWrapper(false);

XmlMapper mapper = new XmlMapper(xmlModule);
```

With this configuration, collections without a specific annotation default to unwrapped.

If you want to keep the wrapper default, you can omit calling `setDefaultUseWrapper(false)` or set `true` explicitly:

```java
JacksonXmlModule xmlModule = new JacksonXmlModule();
xmlModule.setDefaultUseWrapper(true);

XmlMapper mapper = new XmlMapper(xmlModule);
```

### 7.1. When Should You Change the Mapper-Wide Default?

A global default is useful when an XML schema uses the same convention for most collections. For example, a legacy system always represents lists as unwrapped sibling elements.

However, a DTO may contain multiple collections with different schemas. In that case, per-property annotations express exceptions clearly:

```java
public class Catalog {
    @JacksonXmlElementWrapper(useWrapping = true, localName = "products")
    @JacksonXmlProperty(localName = "product")
    private List<Product> products;

    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "category")
    private List<Category> categories;
}
```

One mapper can handle both wrapped and unwrapped collections. There is no need to create separate mappers just because one DTO has two collection styles.

### 7.2. Configure the Mapper Before Use

Configure `JacksonXmlModule`, register modules, and construct `XmlMapper` during startup initialization. The mapper should be reused once configured. Do not change the global wrapper policy per request on a shared mapper.

If endpoints have significantly different XML contracts, create separate mappers per contract, configuring each once and injecting it where needed.

## 8. Distinguishing Wrapper Name and Item Name

This is an easy point of confusion when using `@JacksonXmlElementWrapper` together with `@JacksonXmlProperty`.

```java
@JacksonXmlElementWrapper(localName = "entries")
@JacksonXmlProperty(localName = "entry")
private List<Entry> values;
```

Mapping:

```xml
<entries>
  <entry>...</entry>
  <entry>...</entry>
</entries>
```

- `entries` is the wrapper element.
- `entry` is the name of each item.
- `values` is the Java property name.

All three names can be different. What matters is that the XML contract specifies the right names and the mapper is configured accordingly.

### 8.1. Changing Only the Wrapper Name

```java
@JacksonXmlElementWrapper(localName = "records")
private List<Record> records;
```

The wrapper is named `records`. The item element name follows the property/type introspection default; if the schema requires a specific name, also declare `@JacksonXmlProperty(localName = "record")`.

### 8.2. Changing Only the Item Name in an Unwrapped Collection

```java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "record")
private List<Record> records;
```

No wrapper. Each item is a `record` element directly under the parent.

### 8.3. Avoid Identical Wrapper and Item Names Unless Required by the Schema

XML allows the same element name at nested levels:

```xml
<items>
  <items>first</items>
  <items>second</items>
</items>
```

Jackson can map this shape with appropriate metadata, but readers find it hard to distinguish container from item. If you can define the contract, use distinct names such as `items` and `item`.

## 9. Collections of Scalar Values

`@JacksonXmlElementWrapper` is not limited to lists of POJOs. It also applies to lists of scalars such as `String`, `Integer`, or enums.

Wrapped list:

```java
public class SearchResult {
    @JacksonXmlElementWrapper(localName = "tags")
    @JacksonXmlProperty(localName = "tag")
    private List<String> tags;
}
```

XML:

```xml
<searchResult>
  <tags>
    <tag>java</tag>
    <tag>jackson</tag>
  </tags>
</searchResult>
```

Unwrapped list:

```java
public class SearchResult {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "tag")
    private List<String> tags;
}
```

XML:

```xml
<searchResult>
  <tag>java</tag>
  <tag>jackson</tag>
</searchResult>
```

Each `tag` element holds a text node instead of a child object. Jackson still collects the values into `List<String>`.

## 10. Nested Collections and Generic Types

A collection can hold POJOs that themselves contain other collections:

```java
public class Department {
    private String name;

    @JacksonXmlElementWrapper(localName = "employees")
    @JacksonXmlProperty(localName = "employee")
    private List<Employee> employees;
}

public class Company {
    @JacksonXmlElementWrapper(localName = "departments")
    @JacksonXmlProperty(localName = "department")
    private List<Department> departments;
}
```

XML:

```xml
<company>
  <departments>
    <department>
      <name>Engineering</name>
      <employees>
        <employee>
          <name>An</name>
        </employee>
        <employee>
          <name>Binh</name>
        </employee>
      </employees>
    </department>
  </departments>
</company>
```

Each collection is configured independently on its own property. The outer wrapper does not automatically dictate the inner wrapper.

If multiple levels of nested collections are needed, declare each wrapper and item name explicitly. Do not rely solely on default names because multiple levels can produce hard-to-distinguish elements.

## 11. Collections in XML Namespaces

An XML contract may use namespaces for wrappers or items. Both `@JacksonXmlElementWrapper` and `@JacksonXmlProperty` support namespaces:

```java
public class Order {
    @JacksonXmlElementWrapper(
        localName = "lines",
        namespace = "urn:example:orders"
    )
    @JacksonXmlProperty(
        localName = "line",
        namespace = "urn:example:orders"
    )
    private List<OrderLine> lines;
}
```

The namespace URI is the namespace identifier; prefixes shown in XML are chosen by the writer and should not be treated as part of identity. Different prefixes can still represent the same namespace URI.

If the wrapper and items belong to different namespaces, declare separate namespaces on each annotation per the XSD. During deserialization, Jackson must receive the matching namespace URI, not just the matching local name.

### 11.1. Root Element and Namespaces

You can set the root element:

```java
@JacksonXmlRootElement(
    localName = "order",
    namespace = "urn:example:orders"
)
public class Order {
    // Properties
}
```

Root element, wrapper, and item are three independent levels. If the XML contract uses namespaces, verify all three levels instead of placing a namespace only on the root class.

## 12. Attributes Alongside Collections

XML allows attributes on enclosing or parent elements. `@JacksonXmlProperty(isAttribute = true)` maps a property as an attribute.

Example:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String id;

    @JacksonXmlElementWrapper(localName = "lines")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> lines;
}
```

XML:

```xml
<order id="ORD-100">
  <lines>
    <line>...</line>
  </lines>
</order>
```

The collection wrapper remains an element; the `id` attribute belongs to the `order` root. Do not confuse `@JacksonXmlElementWrapper` with the annotation controlling attributes.

If the XML schema places attributes on the wrapper element itself rather than the parent, model the wrapper as a dedicated Java type to represent both its attributes and its list of items. `@JacksonXmlElementWrapper` primarily controls the container element and is not a full wrapper DTO capable of carrying arbitrary metadata.

## 13. Empty Collections, Null, and Missing Properties

One of the most important differences between wrapped and unwrapped collections is the ability to represent a collection with zero elements.

### 13.1. Empty Wrapped Collection

A wrapper can appear even when there are no items:

```xml
<order>
  <lines/>
</order>
```

or:

```xml
<order>
  <lines></lines>
</order>
```

An empty wrapper provides a structural signal indicating that the `lines` property is present but contains no items. During deserialization, Jackson can usually map it to an empty collection; the exact result also depends on property type, initializer value, and mapper configuration.

### 13.2. Empty Unwrapped Collection

With an unwrapped collection, when there are no items, the XML becomes just:

```xml
<order>
  <id>ORD-100</id>
</order>
```

There is no `line` element. This can look identical to a missing property in XML. Without a separate wrapper, the format offers no clear signal distinguishing an "empty collection" from an "unsent property".

If the contract needs to distinguish the two states, a wrapper is usually more appropriate, or a separate status field/attribute is needed.

### 13.3. Null Differs from Empty Collection

In Java:

- `lines == null`: no collection value or represents null.
- `lines.isEmpty()`: collection exists but has zero elements.
- `lines` has items: collection contains data.

XML does not always express these three states clearly in the same way. Serialization output of null, empty, and absent is influenced by null serializers, `@JsonInclude`, initializer values, and Jackson XML configuration.

If clear semantics are required, define the contract and test them separately:

| Java State | Question to Confirm in XML Contract |
|---|---|
| `null` | Omit wrapper, write empty element, or use `xsi:nil`? |
| Empty list | Write empty wrapper or write no element? |
| Single-item list | Write one item inside wrapper or one sibling element? |
| Multi-item list | What are the name and position of each item? |
| Property absent in XML | Keep initializer, receive null, or use default? |

Do not infer null semantics solely from using `useWrapping = false`. Write round-trip tests for the actual mapper.

### 13.4. Initializing Collections in DTOs

If you want a property to always have an empty collection when XML provides no items, you can initialize it:

```java
public class Order {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> lines = new ArrayList<>();

    public List<OrderLine> getLines() {
        return lines;
    }

    public void setLines(List<OrderLine> lines) {
        this.lines = lines;
    }
}
```

However, the setter might still be called with `null` depending on input/configuration. If an invariant requires the list to never be null, enforce that in the setter, constructor, or factory, while defining the semantics of an incoming `null`.

## 14. Single Item vs. Multiple Items

An XML collection can typically hold 0, 1, or more items. With one item:

Wrapped:

```xml
<lines>
  <line>
    <sku>BOOK-01</sku>
  </line>
</lines>
```

Unwrapped:

```xml
<line>
  <sku>BOOK-01</sku>
</line>
```

Jackson can still map a single item to a one-element list when the property is declared as `List<OrderLine>`. There is no need to change the Java type to `OrderLine` just because one specific payload has only one element.

Note that an XML contract may allow one or many same-named elements (`minOccurs`/`maxOccurs` in XSD). The DTO should use a collection if the contract actually permits repetition. If the schema allows strictly one element, using a scalar property expresses it more accurately.

Do not enable accepting scalars as collections merely to hide schema-invalid XML. Distinguish a valid single-element collection item from a scalar property with a different structure.

## 15. Collection Item Names and Root Element

A POJO's root name can be declared with `@JacksonXmlRootElement`:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    // Collection properties
}
```

The root name differs from the wrapper name and item name. Example:

```java
@JacksonXmlRootElement(localName = "order")
public class Order {
    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    private List<OrderLine> lines;
}
```

XML:

```xml
<order>
  <items>
    <item>...</item>
  </items>
</order>
```

If the XML root needs to be `<orders>` containing multiple `<order>` elements, a wrapper DTO can be used:

```java
@JacksonXmlRootElement(localName = "orders")
public class OrdersDocument {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "order")
    private List<Order> orders;
}
```

A wrapper DTO clarifies the document root and collection items, while providing a place for document-level metadata or version attributes when needed.

## 16. Compatibility with XSD and XML from External Systems

When XML is defined by an XSD, inspect the corresponding element declaration to see whether the collection has a wrapper or not.

Example schema with a wrapper:

```xml
<xs:element name="lines">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="line" type="LineType" minOccurs="0" maxOccurs="unbounded"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
```

Corresponding mapping:

```java
@JacksonXmlElementWrapper(localName = "lines")
@JacksonXmlProperty(localName = "line")
private List<OrderLine> lines;
```

If the schema declares items repeating directly under the parent without a surrounding `lines` element, use:

```java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "line")
private List<OrderLine> lines;
```

### 16.1. Jackson Mapping Does Not Automatically Replace XSD Validation

`XmlMapper` can bind XML into DTOs, yet it does not automatically validate every XSD constraint such as cardinality, restrictions, patterns, choices, or identity constraints. If the contract requires XSD validation, integrate a separate XML validation step (e.g., JAXP `SchemaFactory`/`Validator`) before or within the XML reading pipeline.

An XML document can deserialize into a DTO while still violating the XSD. For instance, the schema might require `line` at least once, yet the DTO could receive an empty list if the mapper does not validate against the schema.

### 16.2. Checking Namespaces with Identical Local Names

An XSD may define a default namespace or individual namespaces per element. Two elements with the same local name but different namespace URIs are two distinct XML names. Declare the proper namespaces on the wrapper and items, then test with real payloads.

## 17. Combining Collection Annotations with Other Properties

A DTO can mix scalars, attributes, wrapped lists, and unwrapped lists:

```java
@JacksonXmlRootElement(localName = "catalog")
public class Catalog {
    @JacksonXmlProperty(isAttribute = true, localName = "version")
    private String version;

    @JacksonXmlElementWrapper(localName = "products")
    @JacksonXmlProperty(localName = "product")
    private List<Product> products;

    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "category")
    private List<Category> categories;

    private String generatedAt;
}
```

The XML might look like:

```xml
<catalog version="2">
  <products>
    <product>...</product>
    <product>...</product>
  </products>
  <category>...</category>
  <category>...</category>
  <generatedAt>2026-11-12T10:00:00Z</generatedAt>
</catalog>
```

Each property is mapped independently according to its annotations. Output element ordering can be affected by property order and mapper configuration; if ordering is required by the schema/consumer, declare the order explicitly and verify the output.

## 18. Testing Serialization and Deserialization

Because wrapped and unwrapped collections produce different XML, test both output and round-trips.

### 18.1. Testing a Wrapped Collection

```java
class WrappedOrderXmlTest {
    private final XmlMapper mapper = new XmlMapper();

    @Test
    void writesItemsInsideWrapper() throws Exception {
        Order order = new Order();
        order.setId("ORD-100");
        order.setLines(List.of(
            new OrderLine("BOOK-01", 2),
            new OrderLine("PEN-02", 5)
        ));

        String xml = mapper.writeValueAsString(order);

        assertTrue(xml.contains("<lines>"));
        assertTrue(xml.contains("<line>"));
    }

    @Test
    void readsItemsFromWrapper() throws Exception {
        String xml = """
            <order>
              <id>ORD-100</id>
              <lines>
                <line><sku>BOOK-01</sku><quantity>2</quantity></line>
                <line><sku>PEN-02</sku><quantity>5</quantity></line>
              </lines>
            </order>
            """;

        Order order = mapper.readValue(xml, Order.class);

        assertEquals(2, order.getLines().size());
        assertEquals("PEN-02", order.getLines().get(1).getSku());
    }
}
```

The test uses a DTO annotated for the wrapped format. When testing exact XML strings, account for whitespace/indentation and XML declarations; comparing XML structure is generally more resilient than raw string comparison.

### 18.2. Testing an Unwrapped Collection

```java
class UnwrappedOrderXmlTest {
    private final XmlMapper mapper = new XmlMapper();

    @Test
    void writesRepeatedSiblingElementsWithoutWrapper() throws Exception {
        UnwrappedOrder order = new UnwrappedOrder();
        order.setId("ORD-100");
        order.setLines(List.of(
            new OrderLine("BOOK-01", 2),
            new OrderLine("PEN-02", 5)
        ));

        String xml = mapper.writeValueAsString(order);

        assertFalse(xml.contains("<lines>"));
        assertEquals(2, countOccurrences(xml, "<line>"));
    }

    @Test
    void readsRepeatedSiblingElementsIntoList() throws Exception {
        String xml = """
            <order>
              <id>ORD-100</id>
              <line><sku>BOOK-01</sku><quantity>2</quantity></line>
              <line><sku>PEN-02</sku><quantity>5</quantity></line>
            </order>
            """;

        UnwrappedOrder order = mapper.readValue(xml, UnwrappedOrder.class);

        assertEquals(2, order.getLines().size());
        assertEquals("BOOK-01", order.getLines().get(0).getSku());
    }
}
```

In this test, `UnwrappedOrder` is a separate DTO with `@JacksonXmlElementWrapper(useWrapping = false)` on `lines`. Do not use the same DTO for two different schemas unless the mapper/configuration is explicitly designed to support both.

### 18.3. Testing Empty, Null, and Missing

Include separate tests for:

- Wrapped `<lines/>`.
- XML without `lines`.
- Unwrapped XML without `line`.
- Empty Java list when serializing.
- Null Java list when serializing.
- One item and multiple items.

These cases easily differ based on initializer values, setters, `@JsonInclude`, and Jackson XML version. Tests must verify the semantics the application intends to preserve, not just check the item count when the list has data.

## 19. Common Mistakes

**Forgetting `useWrapping = false` when XML contains sibling elements.** The default mapper may expect a wrapper. Declare unwrapped collections explicitly.

**Confusing the wrapper name with the item name.** `@JacksonXmlElementWrapper` controls the container; `@JacksonXmlProperty` controls the property/item element. Declare both when XML names must be exact.

**Changing only the wrapper's `localName` and expecting the item name to change too.** The item name must be specified separately if the schema requires it.

**Using `useWrapping = false` for a collection while forgetting the item name.** The item name may default to the property name. Use `@JacksonXmlProperty(localName = "...")` for clarity.

**Applying the wrapper annotation to a scalar property.** The annotation is for collection-like properties; scalar elements do not need a collection wrapper.

**Using one DTO for two structurally different XML contracts.** Wrapped and unwrapped are not equivalent. Use separate DTOs, mix-ins, or separate configurations if both formats must be supported.

**Assuming empty, null, and absent are identical.** Especially with unwrapped collections, zero items produce no empty wrapper. Define the contract and test each state.

**Omitting namespaces for wrappers/items.** Having the right local name with the wrong namespace URI can still cause the XML not to match the schema.

**Assuming XmlMapper validates XSD automatically.** Data binding and schema validation are two separate steps. Use JAXP or an appropriate validator if the contract requires XSD.

**Setting a global default wrapper without checking exceptions.** One mapper can have both wrapped and unwrapped collections. Use per-property annotations for exceptions.

**Not inspecting actual XML from the partner.** Real XML has specific namespaces, attributes, wrappers, and item names. Use real fixtures or XSDs to verify mapping.

## 20. Workflow for Mapping Collections

1. Determine whether the XML contract has a dedicated enclosing element for the collection or items repeating directly under the parent.
2. Read the XSD or sample payloads to confirm wrapper name, item name, namespace, and cardinality.
3. Create the Java property using `List<T>`, `Set<T>`, or an array according to domain needs.
4. If there is a wrapper, use `@JacksonXmlElementWrapper(localName = "...")`.
5. If there is no wrapper, use `@JacksonXmlElementWrapper(useWrapping = false)`.
6. Use `@JacksonXmlProperty(localName = "...")` to set the item name.
7. Declare separate namespaces for wrapper/item when required by the schema.
8. Only change the global default of `JacksonXmlModule` if the convention applies to most collections.
9. Define semantics for null, empty, missing, single item, and multiple items.
10. Serialize and deserialize using the actually configured `XmlMapper`.
11. Validate XSD separately if the contract requires full schema checking.
12. Use representative XML fixtures to ensure compatibility with the integrated system.

## Conclusion

Jackson XML maps collections in two forms: wrapped collections with an enclosing element containing the items, and unwrapped collections with items repeating directly under the parent element. `@JacksonXmlElementWrapper(localName = "...")` specifies the wrapper; `@JacksonXmlElementWrapper(useWrapping = false)` removes the wrapper; `@JacksonXmlProperty(localName = "...")` specifies each item's name. You can set a mapper-wide default via `JacksonXmlModule.setDefaultUseWrapper()`, though per-property annotations work well when one DTO mixes different collection contracts. Confirm root, wrapper, item, namespace, and cardinality against actual XSDs/payloads, and separately test empty, null, absent, single-item, and multi-item collections.

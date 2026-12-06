# Combining Jackson Annotations with XML-Module-Specific Annotations

## 1. Why Are Two Groups of Annotations Needed?

Jackson Databind provides general annotations to describe how a Java property is read and written, such as property names, access rules, default values, or ignore policies. These annotations are not tied solely to JSON; they describe property metadata that Jackson can use across multiple formats.

When working with XML, the `jackson-dataformat-xml` module adds annotations to describe XML-specific structures:

- Root elements.
- Elements and attributes.
- Namespaces.
- Collection wrappers.
- Text content and CDATA.

Consequently, a DTO can combine both groups:

- General Jackson annotations control logical names, inclusion, creators, aliases, or ignoring.
- XML annotations control how a property is represented as an element, attribute, wrapper, or text.

A common goal is using a single Java model to exchange both JSON and XML without maintaining two completely separate sets of DTOs. However, JSON objects and XML documents have different structures; not every shape can share a single class without deliberate decisions.

## 2. XmlMapper Understands Both Jackson and XML Annotations

The XML module provides `XmlMapper`, a mapper built on Jackson Databind capable of reading and writing XML:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();
~~~

For JSON, you can use `ObjectMapper` or `JsonMapper`:

~~~java
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper jsonMapper = JsonMapper.builder().build();
~~~

`XmlMapper` recognizes most standard Jackson annotations while also understanding XML-module-specific annotations. For example:

| Annotation | Group | Purpose |
|---|---|---|
| `JsonProperty` | General Jackson | Sets property name and controls read/write access |
| `JsonIgnore` | General Jackson | Ignores a property in standard binding |
| `JsonInclude` | General Jackson | Specifies which properties are serialized |
| `JsonCreator` | General Jackson | Selects constructor or factory method to instantiate objects |
| `JsonAlias` | General Jackson | Accepts alternative names when deserializing |
| `JsonFormat` | General Jackson | Controls formatting for certain value types |
| `JsonSetter` | General Jackson | Controls property assignment and null policies |
| `JacksonXmlRootElement` | XML-specific | Sets name and namespace of the root element |
| `JacksonXmlProperty` | XML-specific | Sets name, namespace, and marks XML attributes |
| `JacksonXmlElementWrapper` | XML-specific | Sets collection wrapper or disables wrapping |
| `JacksonXmlText` | XML-specific | Maps a property to an element's text content |
| `JacksonXmlCData` | XML-specific | Requests writing text content as CDATA |
| `JacksonXmlTransient` | XML-specific | Excludes a property from XML mapping |

General Jackson annotations are typically applied by `XmlMapper` alongside XML annotations. XML-specific annotations are ignored by normal `JsonMapper`/`ObjectMapper` instances because they do not govern JSON structure.

## 3. Using JsonProperty Alongside JacksonXmlProperty

`JsonProperty` can set the property name per the JSON contract. `JacksonXmlProperty` lets you set a separate XML name, choose a namespace, or turn the property into an attribute.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;

public class Customer {
    @JsonProperty("customerId")
    @JacksonXmlProperty(localName = "id", isAttribute = true)
    private String id;

    @JsonProperty("displayName")
    @JacksonXmlProperty(localName = "display-name")
    private String name;

    public Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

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

With `JsonMapper`, the properties are named `customerId` and `displayName`:

~~~json
{
  "customerId": "C-100",
  "displayName": "Lan"
}
~~~

With `XmlMapper`, the `id` property is an attribute and `name` is a child element:

~~~xml
<Customer id="C-100">
  <display-name>Lan</display-name>
</Customer>
~~~

The root name in the example remains the default class name. You can set the root element using `JacksonXmlRootElement` in the next section.

Key idea:

- `JsonProperty` describes the property name per general Jackson conventions, especially useful for JSON.
- `JacksonXmlProperty` describes how that property appears in XML.
- `localName` is the specific XML name when XML needs a different naming style from JSON.
- `isAttribute = true` turns the property into an XML attribute instead of an element.

If both annotations appear together, specify canonical names clearly for each format. Avoid declaring conflicting names across the field, getter, and setter of the same property because Jackson merges metadata from all those members.

## 4. Naming the Root Element with JacksonXmlRootElement

An XML document has a single root element. `JacksonXmlRootElement` lets you set the name and namespace for the root:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(
        localName = "customer",
        namespace = "urn:example:customer"
)
public class Customer {
    // properties
}
~~~

`XmlMapper` can write the root with the specified `customer` name and namespace. The XML prefix used to represent the namespace may be chosen by the StAX writer; the contract should rely on namespace URI and local name rather than depending on a specific prefix unless explicitly required.

`JacksonXmlRootElement` is an XML annotation. `JsonMapper` does not use this annotation to rename a JSON root. If JSON also needs root wrapping, consider `JsonRootName` along with Jackson's `WRAP_ROOT_VALUE`/`UNWRAP_ROOT_VALUE` settings.

## 5. Distinguishing XML Elements and Attributes

XML has two common ways of representing data:

~~~xml
<customer id="C-100">
  <name>Lan</name>
</customer>
~~~

Here:

- `id` is an attribute of `customer`.
- `name` is a child element.

`JacksonXmlProperty` controls both:

~~~java
public class Customer {
    @JacksonXmlProperty(
            localName = "id",
            isAttribute = true
    )
    private String id;

    @JacksonXmlProperty(localName = "name")
    private String name;
}
~~~

By default, a property is represented as an element. Only set `isAttribute = true` when the XML schema requires an attribute.

Attributes fit short metadata like IDs, type codes, or simple flags. Elements generally fit structured data, long content, collections, or values that may require their own namespaces.

A complex object cannot be arbitrarily represented as an XML attribute with nested child fields. If the property is an object or collection, use elements and wrappers per the schema.

## 6. Naming Collection Wrappers and Items

In XML, a collection can be represented in two forms:

### Wrapped

~~~xml
<order>
  <lineItems>
    <line>
      <sku>KB-01</sku>
      <quantity>2</quantity>
    </line>
    <line>
      <sku>MS-02</sku>
      <quantity>1</quantity>
    </line>
  </lineItems>
</order>
~~~

### Unwrapped

~~~xml
<order>
  <line>
    <sku>KB-01</sku>
    <quantity>2</quantity>
  </line>
  <line>
    <sku>MS-02</sku>
    <quantity>1</quantity>
  </line>
</order>
~~~

`JacksonXmlElementWrapper` controls the wrapper; `JacksonXmlProperty` controls each item's name:

~~~java
public class Order {
    @JsonProperty("items")
    @JacksonXmlElementWrapper(localName = "lineItems")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> items;

    // getters/setters
}
~~~

If the schema requires items to repeat directly under the root with no container:

~~~java
public class Order {
    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> items;

    // getters/setters
}
~~~

In JSON, the collection remains an array under the `items` property. The wrapper annotation only changes how `XmlMapper` arranges the XML elements.

Do not confuse the wrapper element with the item element. The wrapper encloses the entire collection; the item element represents each element.

## 7. Combining JsonProperty with XML Collections

A DTO can use a JSON property name along with two distinct XML names for wrapper/item:

~~~java
public class Order {
    @JsonProperty("orderId")
    @JacksonXmlProperty(localName = "id", isAttribute = true)
    private String id;

    @JsonProperty("items")
    @JacksonXmlElementWrapper(localName = "lineItems")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> items;

    // getters/setters
}
~~~

JSON:

~~~json
{
  "orderId": "O-200",
  "items": [
    {"sku": "KB-01", "quantity": 2},
    {"sku": "MS-02", "quantity": 1}
  ]
}
~~~

XML:

~~~xml
<order id="O-200">
  <lineItems>
    <line>
      <sku>KB-01</sku>
      <quantity>2</quantity>
    </line>
    <line>
      <sku>MS-02</sku>
      <quantity>1</quantity>
    </line>
  </lineItems>
</order>
~~~

This example illustrates how to organize annotations; in a real class, `Order` should have `JacksonXmlRootElement(localName = "order")` to ensure the root matches the XML schema.

## 8. Mapping a Property as Text Content

An XML element can contain text directly instead of a child element:

~~~xml
<description>Wireless keyboard</description>
~~~

`JacksonXmlText` marks a property to be written as the element's text content:

~~~java
public class Description {
    @JacksonXmlText
    private String value;

    public Description() {
    }

    public Description(String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }

    public void setValue(String value) {
        this.value = value;
    }
}
~~~

If sharing the same DTO with JSON, you can place `JsonProperty` on the `value` property:

~~~java
public class Description {
    @JsonProperty("value")
    @JacksonXmlText
    private String value;
}
~~~

JSON will represent `value` as a regular property; XML represents it as the element's text content. Do not use `JacksonXmlText` on multiple properties within the same type without a specific schema and dedicated tests.

XML mixed content can interleave text and child elements in order. Standard bean models cannot always preserve complex mixed-content ordering. If the schema depends on interleaved order, evaluate the XML module's capabilities or use StAX directly to control XML events.

## 9. Writing CDATA with JacksonXmlCData

CDATA is a notation for writing text content in XML:

~~~xml
<message><![CDATA[<hello>& welcome]]></message>
~~~

`JacksonXmlCData` instructs `XmlMapper` to write a text property as CDATA:

~~~java
public class Message {
    @JacksonXmlText
    @JacksonXmlCData
    private String content;

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }
}
~~~

CDATA does not create a distinct data type in the XML data model. When a parser reads XML, CDATA content and escaped text normally become the exact same string value. Therefore, do not expect deserialization to determine whether the original string was written as CDATA or plain text.

CDATA also has specific rules for strings containing the CDATA closing sequence. Test content with special characters and do not rely on CDATA as an encoding or security mechanism.

## 10. Namespaces on Root, Elements, and Attributes

XML namespaces distinguish names by namespace URI and local name. Two elements with the same local name but different namespace URIs are two distinct XML names.

You can declare a namespace at the root:

~~~java
@JacksonXmlRootElement(
        localName = "customer",
        namespace = "urn:example:customer"
)
public class Customer {
    @JacksonXmlProperty(
            localName = "name",
            namespace = "urn:example:customer"
    )
    private String name;
}
~~~

`JacksonXmlProperty` has a `namespace` attribute to bind a property to a namespace URI. Inspect the target XML schema, because default namespaces apply to elements yet do not automatically apply to unprefixed attributes per XML namespace rules.

Conceptual example:

~~~xml
<customer xmlns="urn:example:customer">
  <name>Lan</name>
</customer>
~~~

If an attribute needs a namespace, declare it explicitly and verify prefixes/namespaces in the output XML. Do not compare XML against hardcoded prefix strings if prefixes are not a mandatory part of the contract; check namespace URI and local name with an XML-aware parser.

## 11. Combining JsonIgnore and JacksonXmlTransient

These two annotations have different scopes:

- `JsonIgnore` is a general Jackson annotation; the property is ignored in mappers that understand this annotation, including both JSON and XML.
- `JacksonXmlTransient` is an XML-specific annotation; it excludes the property from XML mapping while allowing it to participate in JSON mapping.

Example of an internal value omitted from both formats:

~~~java
public class Customer {
    private String name;

    @JsonIgnore
    private String internalToken;
}
~~~

Example of a property used only in JSON:

~~~java
public class Customer {
    private String name;

    @JacksonXmlTransient
    private String jsonOnlyMetadata;
}
~~~

With the second class, `JsonMapper` can serialize/deserialize `jsonOnlyMetadata` per general Jackson visibility and metadata; `XmlMapper` skips that property due to the XML-specific annotation.

If the goal is an XML-only property, check whether `JsonProperty.Access` or visibility settings express that policy more clearly. Do not assume `JacksonXmlTransient` automatically creates an XML-only property under all configurations.

## 12. Combining JsonInclude with Null/Empty Values

`JsonInclude` is a general annotation controlling which properties are included in output:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class Customer {
    private String name;
    private String phone;
}
~~~

`XmlMapper` can also apply this inclusion rule when serializing. If `phone` is null, the property can be omitted from the XML per the `NON_NULL` policy.

This differs from writing an element with empty content:

~~~xml
<phone/>
~~~

and differs from an element with text:

~~~xml
<phone></phone>
~~~

XML has no single null value equivalent to JSON `null`. Representation can depend on schema, annotations, null serializers, and module settings. If the contract requires `xsi:nil`, empty elements, or omitted elements, test and configure specifically rather than inferring from JSON behavior.

On the read side, `JsonSetter(nulls = ...)` is a general Jackson annotation and can affect null handling when `XmlMapper` binds properties. However, the XML parser may emit different states for missing elements, empty elements, and `xsi:nil` elements; inspect the schema clearly and test each case.

## 13. JsonCreator and Constructor Binding in XML

Jackson's creator annotations can be used with `XmlMapper`:

~~~java
public class ProductCode {
    private final String value;

    @JsonCreator
    public ProductCode(
            @JsonProperty("value") String value
    ) {
        this.value = value;
    }

    @JsonProperty("value")
    public String getValue() {
        return value;
    }
}
~~~

`JsonCreator` and `JsonProperty` describe how to construct the object and bind parameters. `XmlMapper` can use this metadata when binding XML to the same Java type.

However, XML has elements and attributes, while creators normally receive parameters by property name. If a constructor must bind an attribute or an element with a distinct `localName`, test the exact XML configuration rather than relying solely on JSON tests.

With immutable DTOs, records, or multi-parameter constructors, verify parameter names, aliases, namespaces, and null policies. If the XML schema has a shape markedly different from JSON, a separate XML DTO may be simpler and safer than overloading one class with too many annotations.

## 14. JsonAlias and Legacy XML Names

`JsonAlias` is a general Jackson annotation for accepting alternative names during deserialization. It can be helpful when reading older JSON payloads or legacy property names.

Example:

~~~java
public class Customer {
    @JsonProperty("displayName")
    @JsonAlias("name")
    private String displayName;
}
~~~

For XML, aliases may interact with local names provided by XML annotations and how the XML introspector builds properties. Do not assume JSON aliases automatically resolve every legacy XML name or namespace variant.

If two different XML element names must be supported during a transition period, write tests with `XmlMapper` for each actual name. For complex schema migrations, a legacy XML DTO or adapter converting to the canonical model can be used.

Do not allow both old and new names to write to the same property without a conflict rule. If a payload contains both, reject it or define a clear precedence rule.

## 15. XML Annotations and Property Ordering/Metadata

Jackson merges a property's metadata from its field, getter, setter, and creator parameters. If members of the same property carry different annotations, results can become unpredictable.

Confusing example:

~~~java
public class Customer {
    @JsonProperty("displayName")
    private String name;

    @JacksonXmlProperty(localName = "full-name")
    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

In this case, JSON and XML metadata are placed on two different members of the same property. Jackson has an annotation-merging mechanism, yet if naming or access rules conflict, understanding the outcome from a single annotation alone becomes difficult.

Best practices:

- Choose one consistent location for annotations, usually fields or getters/setters per project convention.
- If using field annotations, check visibility and access strategies.
- If using creators, put `JsonProperty` on parameters and align names with properties.
- Place XML `localName`/`namespace` on the exact property controlling XML.
- Write separate tests for JSON and XML to verify the resulting metadata.

## 16. How Is Annotation Introspection Configured on XmlMapper?

`XmlMapper` is configured by the XML module to understand both standard Jackson annotations and XML-specific annotations. In normal applications, there is no need to manually replace the annotation introspector just to use `JacksonXmlProperty` or `JacksonXmlRootElement`.

If the application replaces `AnnotationIntrospector` with a custom implementation, be careful: replacing the entire introspector can strip support for annotations the mapper already relies on. For advanced configurations, combine appropriate introspectors using `AnnotationIntrospectorPair` and set primary/secondary precedence intentionally.

Do not replace the introspector merely to fix one property. First check whether annotations are placed on the right member, whether field/getter annotations conflict, and whether `XmlMapper` is created from the right module/version.

## 17. Example of a Shared DTO for JSON and XML

Comprehensive example:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlElementWrapper;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlTransient;

import java.util.List;

@JsonInclude(JsonInclude.Include.NON_NULL)
@JacksonXmlRootElement(
        localName = "order",
        namespace = "urn:example:orders"
)
public class Order {
    @JsonProperty("orderId")
    @JacksonXmlProperty(localName = "id", isAttribute = true)
    private String id;

    @JsonProperty("customerName")
    @JacksonXmlProperty(localName = "customer-name")
    private String customerName;

    @JsonProperty("items")
    @JacksonXmlElementWrapper(localName = "lineItems")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLine> items;

    @JsonProperty("internalNote")
    @JacksonXmlTransient
    private String internalNote;

    // getters/setters
}
~~~

The `OrderLine` class can use standard Jackson annotations:

~~~java
public class OrderLine {
    @JsonProperty("sku")
    private String sku;

    @JsonProperty("quantity")
    private Integer quantity;

    // getters/setters
}
~~~

JSON looks like:

~~~json
{
  "orderId": "O-200",
  "customerName": "Lan",
  "items": [
    {"sku": "KB-01", "quantity": 2}
  ],
  "internalNote": "warehouse-only"
}
~~~

XML has the shape:

~~~xml
<order xmlns="urn:example:orders" id="O-200">
  <customer-name>Lan</customer-name>
  <lineItems>
    <line>
      <sku>KB-01</sku>
      <quantity>2</quantity>
    </line>
  </lineItems>
</order>
~~~

`internalNote` can appear in JSON per `JsonProperty`, yet is omitted from XML due to `JacksonXmlTransient`. `JsonInclude(NON_NULL)` applies to both mappers per general policy.

## 18. Creating Mappers and Aligning Dependencies

To use the XML module, you need the `jackson-dataformat-xml` dependency on the same version train as Jackson Core and Databind:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-xml</artifactId>
</dependency>
~~~

Use the Jackson BOM or framework dependency management to align versions. Mixing versions of the XML module, Databind, and Core can cause binary linkage errors or incompatible behavior.

Creating mappers:

~~~java
ObjectMapper jsonMapper = JsonMapper.builder()
        .build();

XmlMapper xmlMapper = XmlMapper.builder()
        .build();
~~~

If extra modules like `JavaTimeModule` are needed, register them consistently on both mappers:

~~~java
ObjectMapper jsonMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();

XmlMapper xmlMapper = XmlMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
~~~

Whether date/time values serialize as strings or another form also depends on features and serializers. Test JSON and XML formatting separately rather than assuming both formats share the same syntax.

## 19. Testing the Same DTO Across Two Mappers

A shared DTO must be tested in both directions and in both formats:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.dataformat.xml.XmlMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CustomerFormatTest {
    private final ObjectMapper jsonMapper = JsonMapper.builder().build();
    private final XmlMapper xmlMapper = XmlMapper.builder().build();

    @Test
    void jsonUsesJacksonPropertyNames() throws Exception {
        Customer customer = new Customer("C-100", "Lan");

        String json = jsonMapper.writeValueAsString(customer);
        JsonNode tree = jsonMapper.readTree(json);

        assertEquals("C-100", tree.path("customerId").asText());
        assertEquals("Lan", tree.path("displayName").asText());
    }

    @Test
    void xmlUsesXmlSpecificNamesAndAttribute() throws Exception {
        Customer customer = new Customer("C-100", "Lan");

        String xml = xmlMapper.writeValueAsString(customer);

        assertTrue(xml.contains("id=\"C-100\""));
        assertTrue(xml.contains("<display-name>Lan</display-name>"));
    }

    @Test
    void xmlCanReadItsOwnRepresentation() throws Exception {
        String xml = """
                <Customer id="C-100">
                  <display-name>Lan</display-name>
                </Customer>
                """;

        Customer customer = xmlMapper.readValue(xml, Customer.class);

        assertEquals("C-100", customer.getId());
        assertEquals("Lan", customer.getName());
    }
}
~~~

These tests are illustrative skeletons; if the `Customer` class uses `JacksonXmlRootElement` or a namespace, the XML fixture must reflect that root and namespace. For XML, use an XML-aware parser to verify namespace URI, local name, attributes, and structure instead of comparing whole strings.

Additional cases to test:

- Root element and namespace.
- Attributes vs. child elements.
- Wrapped and unwrapped collections.
- Null, empty strings, and empty collections.
- Text content and CDATA.
- Properties ignored in one format yet present in the other.
- Creator/record binding.
- Aliases or legacy XML names.
- Date/time types and enums.

## 20. When Should You Use a Dedicated XML DTO?

Sharing a DTO is convenient when JSON and XML represent virtually the same domain structure. However, the two formats have different models:

- XML has attributes, namespaces, mixed content, and wrappers.
- JSON has object members and arrays, but no attributes or namespaces.
- XML schemas may mandate specific element ordering or wrappers.
- Some legacy XML systems have element names unlike Java or JSON field names.

If a DTO accumulates too many conflicting XML and JSON annotations, consider separating them:

~~~text
JSON payload ---> JSON DTO ---\
                               \
                                ---> Domain model
                               /
XML payload ----> XML DTO ----/
~~~

Adapters convert format-specific DTOs to the shared domain model. The domain model does not need to know about XML wrappers, attributes, or namespaces.

Dedicated DTOs are generally suitable when:

- The XML schema is governed independently and has many special rules.
- The JSON API follows an entirely different naming convention.
- XML requires mixed content or significant element ordering.
- The same field carries different semantics across the two protocols.
- One format requires separate compatibility aliases or legacy mappings.

Do not force a single class to represent both contracts if doing so makes annotations confusing or causes a change in one format to accidentally break the other.

## 21. Common Mistakes

### Thinking JsonProperty Suffices to Describe an XML Schema

`JsonProperty` sets general property names, yet does not fully describe attributes, namespaces, roots, or collection wrappers. Use XML annotations for those characteristics.

### Using JacksonXmlProperty Expecting JSON Names to Change

`JsonMapper` ignores XML-specific annotations. If a different JSON name is needed, use `JsonProperty`.

### Confusing Wrapper with Item Element

`JacksonXmlElementWrapper` names the container; `JacksonXmlProperty` names each item. Declare both properly when the schema requires it.

### Using JsonIgnore When Only Excluding from XML

`JsonIgnore` affects both JSON and XML. Use `JacksonXmlTransient` if a property only needs to be excluded from XML.

### Assuming CDATA Is a Different Data Type

CDATA is only a notation for text in XML. When parsed, content typically becomes the same string as escaped text.

### Comparing XML by Prefixes or Raw Strings

Namespace prefixes can differ while namespace URIs and local names remain identical. Use an XML-aware parser to check structure.

### Placing Conflicting Annotations on Fields and Getters

Jackson merges property metadata. Inconsistent annotations can produce unpredictable results; pick one convention and test both mappers.

### Testing Only JSON Because the DTO Is Shared

The XML module has its own root, wrapper, attribute, and namespace rules. Test `XmlMapper` independently.

## 22. Workflow for Designing Annotations on a Multi-Format DTO

When a DTO must support both JSON and XML:

1. Identify canonical property names in Java/domain.
2. Specify JSON names for each property using general Jackson annotations when needed.
3. Identify root, elements, attributes, namespaces, and wrappers per XML schema.
4. Apply `JacksonXmlRootElement`, `JacksonXmlProperty`, and `JacksonXmlElementWrapper` on the proper properties.
5. Choose `JsonIgnore` or `JacksonXmlTransient` according to the format exclusion scope.
6. Define null, empty, and collection semantics separately for XML.
7. Verify annotations on fields/getters/creators do not conflict.
8. Create configured `JsonMapper` and `XmlMapper` instances.
9. Write independent JSON and XML fixtures, testing both serialization and deserialization.
10. If the two contracts differ too much, split DTOs and convert via the domain model.

## 23. Conclusion

You can combine general Jackson annotations with XML-module-specific annotations so a single DTO supports both JSON and XML. `JsonProperty`, `JsonIgnore`, `JsonInclude`, `JsonCreator`, and other Databind annotations describe shared property metadata; `JacksonXmlRootElement`, `JacksonXmlProperty`, `JacksonXmlElementWrapper`, `JacksonXmlText`, `JacksonXmlCData`, and `JacksonXmlTransient` describe XML shape. Use `JsonProperty` for JSON names and `JacksonXmlProperty` for XML elements/attributes when the two contracts need different names. Wrappers and items must be declared properly, namespaces verified by URI, and CDATA treated as text notation. `XmlMapper` understands both annotation groups; `JsonMapper` ignores XML-specific annotations. Keep metadata consistent per property, test both formats separately, and split DTOs if XML/JSON structures diverge too far.

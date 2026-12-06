# Role of the XML Module and XmlMapper

Jackson is commonly used to read and write JSON, but its architecture is not limited to a single format. Jackson separates Java data processing from the reading/writing of each format. For XML, the library provides the **jackson-dataformat-xml** artifact and the **XmlMapper** class. XmlMapper preserves Jackson's familiar databinding approach while using an XML parser/generator to convert between XML and Java objects.

This allows an application to use the same DTOs, some of the annotations, and many familiar Databind mechanisms for both JSON and XML. However, XML has concepts that JSON lacks, such as elements, attributes, namespaces, text content, and repeated element lists. Therefore, the XML module adds dedicated annotations to accurately describe the wire structure.

## 1. Where Does the XML Module Fit in the Jackson Ecosystem?

The main components have distinct roles:

| Component | Role |
|---|---|
| jackson-core | Low-level streaming API, parser, and generator |
| jackson-annotations | Annotations describing properties, creators, formats, and metadata |
| jackson-databind | Mapping between JSON/XML tokens and Java types via ObjectMapper |
| jackson-dataformat-xml | XML parser/generator, XmlFactory, XmlMapper, and XML annotations |
| StAX implementation | Streaming XML processor used underneath |

Jackson Core provides the abstraction for reading and writing tokens. Databind uses that abstraction to construct Java objects. The XML module adds an XmlFactory and an XML-aware parser/generator, then connects them to the Databind mechanism.

Therefore, XmlMapper is not a completely independent mapping library. It inherits the ObjectMapper usage model and adds XML handling.

## 2. Adding the jackson-dataformat-xml Dependency

The application needs the jackson-dataformat-xml dependency:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-xml</artifactId>
</dependency>
~~~

With Gradle:

~~~groovy
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml")
}
~~~

If the project manages Jackson versions with a BOM, let the BOM select compatible versions for jackson-core, jackson-annotations, jackson-databind, and jackson-dataformat-xml. Avoid mixing Jackson artifacts of incompatible versions.

The XML module uses the StAX API to read and write XML. The JDK includes a StAX implementation; an application can also use another provider such as Woodstox. If the project adds its own provider, manage that provider's version and configuration consistently.

## 3. What Is XmlMapper?

XmlMapper resides in the `com.fasterxml.jackson.dataformat.xml` package. It is the mapper dedicated to XML and provides familiar APIs:

- readValue() reads XML into a POJO, record, or other Java type.
- writeValueAsString() writes a Java object as an XML string.
- writeValue() writes XML to an OutputStream, Writer, or suitable target.
- readerFor() creates an ObjectReader for a specific target type and read configuration.
- writerFor() creates an ObjectWriter for a specific source type and write configuration.
- registerModule() registers additional Databind modules.

Example:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();

OrderXml order = xmlMapper.readValue(xml, OrderXml.class);

String output = xmlMapper.writeValueAsString(order);
~~~

Usage is nearly identical to ObjectMapper. The difference is that the underlying parser and generator work with XML instead of JSON.

Do not use `new ObjectMapper()` to read normal XML. ObjectMapper uses a JSON factory by default; to process XML, use XmlMapper or an ObjectMapper built with the corresponding XmlFactory.

## 4. XmlFactory Connects XmlMapper to the XML Parser/Generator

XmlMapper uses XmlFactory to create the XML parser and generator. In normal cases, you only need:

~~~java
XmlMapper xmlMapper = new XmlMapper();
~~~

If you need to control the StAX provider or configure XML input/output, you can create a separate XmlFactory and pass it to the mapper:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlFactory;
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XMLInputFactory inputFactory = XMLInputFactory.newFactory();
XMLOutputFactory outputFactory = XMLOutputFactory.newFactory();

XmlFactory xmlFactory =
    new XmlFactory(inputFactory, outputFactory);

XmlMapper xmlMapper = new XmlMapper(xmlFactory);
~~~

This is useful when you need to configure the XML parser, control the provider, or integrate with a system that already has StAX factories. The constructor/builder API may differ across jackson-dataformat-xml versions; verify the initialization approach corresponding to the dependency in use.

Usually, there is no need to manually create an XmlFactory if the application only reads and writes XML with default settings. Only provide a custom factory when there are explicit requirements regarding the provider, security, or parsing behavior.

## 5. Differences Between JSON and XML Affect Mapping

JSON objects typically consist of name/value pairs. XML has a richer structure:

~~~xml
<order id="ORD-100">
    <customer>
        <name>Linh</name>
    </customer>
    <items>
        <item>
            <sku>BOOK-01</sku>
            <quantity>2</quantity>
        </item>
    </items>
</order>
~~~

In this example, there are:

- order is the root element.
- id is an XML attribute.
- customer, name, items, and item are elements.
- Linh, BOOK-01, and 2 are element text content.
- item can repeat multiple times within the same parent.

XML also has namespaces, mixed content, CDATA, and coexisting attributes and elements. A Java property can be represented as an element or an attribute; therefore, relying solely on the Java property name is not enough to describe the wire format.

XML also does not have scalar types like JSON numbers/booleans in the same way. Element and attribute content are typically read as text and then converted to Java types according to Databind rules.

## 6. Naming the Root Element with @JacksonXmlRootElement

A Java class can be mapped as a root element. Use `@JacksonXmlRootElement` to explicitly specify the XML name:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "order")
public class OrderXml {
    public String id;
    public String status;
}
~~~

With an object:

~~~java
OrderXml order = new OrderXml();
order.id = "ORD-100";
order.status = "NEW";

String xml = xmlMapper.writeValueAsString(order);
~~~

The root element is named `order`. If the annotation is omitted, the root name may be inferred from the Java type or the mapper's default rules. For a public wire contract, declare it explicitly so that renaming the class does not accidentally change the XML.

`@JacksonXmlRootElement` has properties such as `localName` and `namespace`. When working with namespaces, specify the namespace URI according to the contract instead of relying on the prefix chosen by the serializer.

## 7. Naming Elements and Attributes with @JacksonXmlProperty

`@JacksonXmlProperty` controls how a Java property is represented in XML. It can specify the local name, namespace, and whether the property is an attribute or an element.

Example Order class:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "order")
public class OrderXml {

    @JacksonXmlProperty(isAttribute = true, localName = "id")
    public String orderId;

    @JacksonXmlProperty(localName = "status")
    public String status;
}
~~~

The corresponding XML looks like:

~~~xml
<order id="ORD-100">
    <status>NEW</status>
</order>
~~~

`orderId` remains the Java property name, while the wire name is the `id` attribute. `status` is written as a child element.

Key points to remember:

- `isAttribute = true` instructs writing the property as an XML attribute.
- By default, a property is typically written as an element.
- `localName` specifies the XML name.
- `namespace` specifies the namespace URI for the property.
- This annotation does not change the Java accessor name.

Use explicit XML names when the contract requires a name different from the Java name or when distinguishing between attributes and elements is necessary.

## 8. Representing Text Content with @JacksonXmlText

An XML element can contain text directly instead of a named child element. `@JacksonXmlText` marks the property used as the element's text content.

Example:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlText;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "note")
public class NoteXml {

    @JacksonXmlProperty(isAttribute = true, localName = "lang")
    public String language;

    @JacksonXmlText
    public String text;
}
~~~

XML:

~~~xml
<note lang="vi">Xin chào</note>
~~~

Here `language` is an attribute and `text` is the direct content inside the element. Without `@JacksonXmlText`, the `text` property could be represented as a child element under default rules.

An XML element usually has one main text region mapped this way. Complex mixed-content structures, such as text interleaved with multiple child elements, do not always map naturally to a simple POJO.

## 9. Using CDATA When the XML Contract Requires It

CDATA allows containing text where the XML parser does not interpret characters like angle brackets or ampersands as normal markup syntax.

Jackson XML has the `@JacksonXmlCData` annotation to request writing a text property as CDATA:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlCData;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlText;

public class ScriptXml {

    @JacksonXmlText
    @JacksonXmlCData
    public String content;
}
~~~

The content can be written as:

~~~xml
<script><![CDATA[if (a < b && b > 0) { run(); }]]></script>
~~~

CDATA is still text content in the XML model. When reading, the application receives the character value; do not rely on CDATA and plain text remaining distinct after a round-trip.

CDATA is neither a binary encoding mechanism nor a security measure. The XML writer must still follow XML rules, and content containing the CDATA closing sequence must be handled properly according to the standard.

## 10. Mapping Collections with @JacksonXmlElementWrapper

JSON arrays have square brackets. XML typically represents a collection with a wrapper element containing multiple repeated child elements.

Example:

~~~xml
<order>
    <items>
        <item>
            <sku>BOOK-01</sku>
            <quantity>2</quantity>
        </item>
        <item>
            <sku>PEN-02</sku>
            <quantity>3</quantity>
        </item>
    </items>
</order>
~~~

DTO:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlElementWrapper;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;

public class OrderXml {

    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    public List<ItemXml> items;
}
~~~

`@JacksonXmlElementWrapper` specifies the element wrapping the collection. `@JacksonXmlProperty` specifies the name of each element inside.

Declare both the wrapper and item name explicitly when the XML contract is published. If left for the mapper to infer, element names may depend on the Java property or default rules.

## 11. Collections Without a Wrapper Element

Some XML schemas require items to repeat directly under the parent, with no enclosing element:

~~~xml
<order>
    <item>
        <sku>BOOK-01</sku>
    </item>
    <item>
        <sku>PEN-02</sku>
    </item>
</order>
~~~

You can use `useWrapping = false`:

~~~java
public class OrderXml {

    @JacksonXmlElementWrapper(useWrapping = false)
    @JacksonXmlProperty(localName = "item")
    public List<ItemXml> items;
}
~~~

This is an important difference compared to serializing a List by default. A wrapper can be a required part of the schema or forbidden by the contract.

Do not confuse the Java property name `items` with the repeated element name `item`. The two names can differ and need to be declared separately.

If the collection is empty or null, the XML output may vary depending on the inclusion policy and wrapper configuration. Test the cases where the collection is missing, null, empty, and populated.

## 12. Namespaces: Use URIs Instead of Relying on Prefixes

XML namespaces distinguish names using a namespace URI and a local name. A prefix is just an alias within an XML document.

Example:

~~~xml
<ord:order xmlns:ord="urn:example:orders" ord:id="ORD-100">
    <ord:status>NEW</ord:status>
</ord:order>
~~~

You can declare the namespace in annotations:

~~~java
@JacksonXmlRootElement(
    localName = "order",
    namespace = "urn:example:orders"
)
public class OrderXml {

    @JacksonXmlProperty(
        isAttribute = true,
        localName = "id",
        namespace = "urn:example:orders"
    )
    public String id;

    @JacksonXmlProperty(
        localName = "status",
        namespace = "urn:example:orders"
    )
    public String status;
}
~~~

The serializer or StAX provider might choose a different prefix, such as `ns2`, but the namespace URI remains the essential part of the XML expanded name.

When testing, verify the namespace URI and local name rather than hardcoding comparisons against the full prefix. Also keep in mind that attribute namespace rules differ from elements: a default namespace does not automatically apply to an unprefixed attribute. If an attribute belongs to a namespace, declare the namespace explicitly and inspect the actual XML.

## 13. Complete Example: Order XML with Attributes, Elements, and Lists

A DTO can describe an order structure:

~~~java
@JacksonXmlRootElement(localName = "order")
public class OrderXml {

    @JacksonXmlProperty(isAttribute = true, localName = "id")
    public String id;

    @JacksonXmlProperty(localName = "customer")
    public CustomerXml customer;

    @JacksonXmlElementWrapper(localName = "items")
    @JacksonXmlProperty(localName = "item")
    public List<ItemXml> items;
}

public class CustomerXml {
    @JacksonXmlProperty(localName = "name")
    public String name;
}

public class ItemXml {
    @JacksonXmlProperty(localName = "sku")
    public String sku;

    @JacksonXmlProperty(localName = "quantity")
    public int quantity;
}
~~~

Creating data:

~~~java
OrderXml order = new OrderXml();
order.id = "ORD-100";

order.customer = new CustomerXml();
order.customer.name = "Linh";

ItemXml first = new ItemXml();
first.sku = "BOOK-01";
first.quantity = 2;

ItemXml second = new ItemXml();
second.sku = "PEN-02";
second.quantity = 3;

order.items = List.of(first, second);

XmlMapper mapper = new XmlMapper();
String xml = mapper.writeValueAsString(order);
~~~

The XML has an equivalent structure:

~~~xml
<order id="ORD-100">
    <customer>
        <name>Linh</name>
    </customer>
    <items>
        <item>
            <sku>BOOK-01</sku>
            <quantity>2</quantity>
        </item>
        <item>
            <sku>PEN-02</sku>
            <quantity>3</quantity>
        </item>
    </items>
</order>
~~~

Reading it back:

~~~java
OrderXml restored = mapper.readValue(xml, OrderXml.class);
~~~

This is a mutable POJO example to clarify the mapping. You can use records or immutable DTOs on Jackson versions with suitable support, but test constructor binding against the actual XML structure.

## 14. Which JSON Annotations Can Be Shared?

XmlMapper inherits much of ObjectMapper's Databind capability, so many common Jackson annotations still apply:

- `@JsonIgnore` ignores a property.
- `@JsonProperty` provides property name or metadata.
- `@JsonAlias` accepts alternative input names.
- `@JsonFormat` formats values appropriately.
- `@JsonInclude` controls inclusion.
- `@JsonCreator` describes how to instantiate an object.
- `@JsonIgnoreProperties` ignores specified properties.

However, specialized XML annotations explicitly express concepts like attributes, element wrappers, root elements, and text content:

| XML Requirement | XML Annotation |
|---|---|
| Root element | `@JacksonXmlRootElement` |
| Element or attribute | `@JacksonXmlProperty` |
| Collection wrapper | `@JacksonXmlElementWrapper` |
| Text content | `@JacksonXmlText` |
| Write text as CDATA | `@JacksonXmlCData` |

Do not assume a JSON annotation can describe every XML structure. For example, `@JsonProperty("id")` can affect the property name, but asserting that it is an XML attribute requires `@JacksonXmlProperty(isAttribute = true)`.

## 15. Using the Same DTO for JSON and XML

An application sometimes needs one Java model exchanged as both JSON and XML. Common annotations and XML annotations can be combined:

~~~java
public class CustomerDto {

    @JsonProperty("customer_id")
    @JacksonXmlProperty(isAttribute = true, localName = "id")
    public String id;

    @JsonProperty("display_name")
    @JacksonXmlProperty(localName = "name")
    public String displayName;
}
~~~

The JSON mapper can use `customer_id` and `display_name`; `XmlMapper` can use the `id` attribute and `name` element.

This is convenient when the two wire contracts are relatively close, but it can cause the DTO to carry a lot of format metadata. If JSON and XML differ significantly in structure, consider using separate DTOs and separate mappers/adapters for each format.

Do not force a single class to serve both formats if doing so makes field names, null semantics, collection wrappers, or nested structures hard to understand.

## 16. Registering Additional Databind Modules with XmlMapper

XmlMapper is a specialized ObjectMapper for XML, so it can also accept Databind modules such as Java Time or custom modules.

Example registering `JavaTimeModule`:

~~~java
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper mapper = new XmlMapper();
mapper.registerModule(new JavaTimeModule());
~~~

This module helps Databind handle `java.time` types according to the configured policy. If a specific date/time format is needed in XML, specify the format using the corresponding annotation or serializer and inspect the XML output.

A custom serializer/deserializer registered for a type can also be used by XmlMapper, but the serializer must emit tokens compatible with the XML generator. A serializer written specifically for JSON that assumes the root is always a JSON object may not behave as expected when running on XML.

Test each module with the exact target mapper. Registering `JavaTimeModule` or a custom module on a JSON ObjectMapper does not automatically register it on a separate XmlMapper.

## 17. Not All JSON Features Have the Same Meaning in XML

Some Databind features work on both mappers, but the format representation differs.

For example:
- `FAIL_ON_UNKNOWN_PROPERTIES` still applies to unmapped properties.
- `@JsonInclude` can still decide to omit null or empty values.
- `@JsonFormat` can format scalars appropriately.
- `@JsonPropertyOrder` can affect the order in which properties are written, though XML attribute order does not convey meaning the way element order does.
- JSON arrays and XML repeated elements have different structural rules.
- JSON `null` and XML empty elements or `xsi:nil` are not strictly equivalent.

Do not copy a JSON configuration verbatim and assume the XML contract will behave identically. Inspect the actual XML output and input, especially for null, empty, collections, and namespaces.

## 18. Empty Elements, Null, and Missing Elements

XML can represent certain states in multiple ways:

~~~xml
<customer/>
~~~

~~~xml
<customer></customer>
~~~

~~~xml
<customer xsi:nil="true" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>
~~~

~~~xml
<!-- No customer element -->
~~~

The first two forms are generally equivalent regarding empty XML content. `xsi:nil` indicates nil per XML Schema Instance if the schema and parser handle that convention. The absence of the element represents a missing property state.

Do not assume these forms always map identically to Java `null` or an empty object. The behavior depends on the XML module, annotations, features, and DTO structure.

If the contract distinguishes missing, empty, and nil, write tests for each XML form and verify that the XmlMapper version in use produces the expected Java value. If XSD compliance is required, use a separate schema validation step rather than relying solely on databinding.

## 19. Limitations of XML Mapping and Mixed Content

Jackson XML is very useful for common XML structures, but not every XML document maps naturally to POJOs.

Cases requiring careful consideration:

- Mixed content: text interleaved with child elements.
- Deeply nested namespaces and complex prefix rules.
- XML Schema with substitution groups, choices, or complex type derivation.
- Elements with the same name whose meaning depends on context.
- Attributes and elements with similar names in different namespaces.
- XML requiring preservation of exact node ordering or whitespace.
- Documents requiring round-trip without altering structure or formatting.

Example of mixed content:

~~~xml
<p>Hello <b>world</b>, welcome back.</p>
~~~

A String field cannot fully represent the interleaved order between the text `Hello `, the `b` element, and the text `, welcome back.`. For such content, DOM, direct StAX, or a specialized custom deserializer/serializer may be needed.

If XSD validation is needed, perform schema validation using an XML validation API or suitable library. XmlMapper focuses on mapping between XML and Java; successfully instantiating a DTO does not prove the document satisfies all XSD constraints.

## 20. Security When Reading XML: DTD and External Entities

XML parsers can support DTDs and external entities. If an application reads untrusted XML, improper parser configuration can lead to unexpected external resource access or XML entity expansion attacks.

When creating XmlMapper with a custom StAX factory, you can configure it to disable DTDs and external entities:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();

inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
inputFactory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities",
    false
);

XMLOutputFactory outputFactory = XMLOutputFactory.newFactory();

XmlFactory xmlFactory =
    new XmlFactory(inputFactory, outputFactory);

XmlMapper secureMapper = new XmlMapper(xmlFactory);
~~~

Property support depends on the StAX provider. Verify that the provider actually enforces these settings; if the provider does not support a required security setting, do not silently ignore it and proceed to read untrusted XML.

Beyond DTD/external entities, you still need to limit body size, timeouts, and processing resources. Secure parser configuration does not replace request limits or data validation.

Do not use a default-configured XML parser without understanding its DTD/XXE policy when reading data from clients, file uploads, or external partners.

## 21. Distinguishing Well-Formed XML, Successful Mapping, and Schema Validity

There are three different levels of checking:

| Level | What Is Verified |
|---|---|
| Well-formed XML | Valid XML syntax: opening/closing tags, nesting, attributes, and encoding |
| Jackson databinding | XML can be mapped into the target Java type per mapper configuration |
| XSD/business validation | Document satisfies the application's schema or business rules |

An XML document can be well-formed while missing a required element. XmlMapper might create an object with a null field if configuration permits. That does not mean the XML is valid against an XSD.

If XSD is required, you can validate before or after mapping using the corresponding `SchemaFactory` and `Validator`. Choose where to validate based on security requirements, performance, and how the framework receives XML.

Business checks such as whether an order ID exists, quantity is positive, or delivery date is valid still need to be performed after binding.

## 22. Testing XmlMapper with Round-Trips

Tests should verify XML output and readability back into Java, not merely the absence of exceptions.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.dataformat.xml.XmlMapper;
import org.junit.jupiter.api.Test;

class XmlMapperTest {

    @Test
    void writesAndReadsOrderXml() throws Exception {
        XmlMapper mapper = new XmlMapper();

        OrderXml order = new OrderXml();
        order.id = "ORD-100";
        order.status = "NEW";

        String xml = mapper.writeValueAsString(order);

        assertTrue(xml.contains("<order"));
        assertTrue(xml.contains("id=\"ORD-100\""));
        assertTrue(xml.contains("<status>NEW</status>"));

        OrderXml restored = mapper.readValue(xml, OrderXml.class);

        assertEquals("ORD-100", restored.id);
        assertEquals("NEW", restored.status);
    }
}
~~~

In real tests, the corresponding DTOs must be declared/imported. If XML output might vary in namespace prefixes or whitespace depending on the StAX provider, parse the XML and compare local names, namespace URIs, attributes, and text instead of comparing raw strings.

Add tests for:
- Root element name.
- Attributes and child elements.
- Wrapped and unwrapped collections.
- Empty, null, and missing collections.
- Namespace URIs.
- Text content and CDATA.
- Date/time and custom modules.
- Malformed XML.
- DTD/external entities rejected per policy.
- Well-formed XML that violates schema or lacks business data.

## 23. Choosing XmlMapper or ObjectMapper?

| Need | Tool |
|---|---|
| Read/write JSON | ObjectMapper |
| Read/write XML | XmlMapper |
| Control XML parser/generator | XmlFactory and StAX |
| Map attributes, elements, wrappers, text | `jackson-dataformat-xml` annotations |
| Shared custom Databind logic | Serializer/deserializer or Module |
| Handle complex XML mixed content | DOM, direct StAX, or custom XML processing |
| Validate against XSD | XML Schema validation API |
| Preserve XML verbatim or node-level processing | DOM/StAX or specialized XML model |

If the application only needs JSON, there is no need to add the XML module. If XML exchange is required, XmlMapper allows reusing many familiar Databind mechanisms while still requiring explicit description of the specific XML shape.

## 24. Workflow for Integrating XML into an Application

When adding XML support, follow this sequence:

1. Add `jackson-dataformat-xml` with a version aligned with Jackson Databind.
2. Identify the StAX provider and security configuration for untrusted input.
3. Create a dedicated XmlMapper for XML.
4. Define the root element using `@JacksonXmlRootElement`.
5. Mark attributes and elements using `@JacksonXmlProperty`.
6. Declare wrapper and item names for collections.
7. Use `@JacksonXmlText` or CDATA when required by the wire contract.
8. Declare namespace URIs explicitly.
9. Register additional Databind modules on the XmlMapper itself.
10. Test serialization/deserialization with real XML fixtures.
11. Validate XSD and business rules if required by the contract.
12. Enforce body size limits, timeouts, and DTD/external entity policies.

## Conclusion

jackson-dataformat-xml adds XML reading and writing capabilities to the Jackson ecosystem. XmlMapper provides the familiar databinding API of ObjectMapper, while XmlFactory connects the mapper to a StAX-based XML parser/generator. Annotations such as `@JacksonXmlRootElement`, `@JacksonXmlProperty`, `@JacksonXmlElementWrapper`, and `@JacksonXmlText` describe roots, attributes, elements, collections, and text content.

Use a dedicated XmlMapper for XML, declare the wire structure explicitly, and register needed Databind modules on the appropriate mapper. XML has namespaces, mixed content, empty/nil semantics, and its own schema rules, so you cannot assume every JSON configuration translates intact to XML. For untrusted data, configure StAX to restrict DTDs/external entities, enforce resource limits, and test both XML well-formedness and contract/schema compliance before passing data to business logic.

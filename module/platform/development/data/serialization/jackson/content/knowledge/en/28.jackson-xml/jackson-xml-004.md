# Managing Namespaces in XML Data

XML namespaces are a mechanism for distinguishing elements and attributes that share the same local name but belong to different vocabularies. In system integration, a single document may combine namespaces for orders, customers, addresses, and partner metadata. Looking only at names like `id`, `name`, or `status` can cause completely different elements to be confused with one another.

Jackson XML supports namespace mapping via annotations such as `@JacksonXmlRootElement`, `@JacksonXmlProperty`, and `@JacksonXmlElementWrapper`. When working with namespaces, it is essential to understand namespace URIs, prefixes, default namespaces, and their scopes. A prefix is merely an alias within the XML text; the true identifier is the pair of namespace URI and local name.

This lesson presents how to design DTOs for namespaced XML, how to configure roots/elements/attributes/collections, how to inspect XML with namespace-aware parsers, and what limitations to keep in mind when using `XmlMapper` in integration contracts.

## 1. What Problem Do Namespaces Solve?

Suppose an XML document contains both order information and customer information. Both vocabularies might have an `id` element:

~~~xml
<order>
  <id>ORD-1001</id>
  <customer>
    <id>CUS-88</id>
  </customer>
</order>
~~~

Looking at local names, `order/id` and `customer/id` seem clear in a small example. However, when multiple schemas are combined into a large document, colliding names can cause ambiguity. Namespaces help identify them by vocabulary:

~~~xml
<o:order xmlns:o="urn:acme:order:v1"
         xmlns:c="urn:acme:customer:v1">
  <o:id>ORD-1001</o:id>
  <c:customer>
    <c:id>CUS-88</c:id>
  </c:customer>
</o:order>
~~~

Here:

- `o` is a prefix bound to the namespace `urn:acme:order:v1`.
- `c` is a prefix bound to the namespace `urn:acme:customer:v1`.
- `order`, `id`, and `customer` are local names.
- An element name is identified by the namespace URI together with the local name, commonly called an expanded name or QName.

Two elements with the same local name but different namespace URIs are two different XML names. Conversely, the same URI and local name still represent the same element name even if the prefixes differ.

## 2. Namespace URIs and Prefixes Are Not the Same

A common misconception is treating the prefix as a fixed part of the element name. In reality, a prefix is just an alias declared within the XML scope.

The following two documents are equivalent with respect to element namespaces:

~~~xml
<a:order xmlns:a="urn:acme:order:v1">
  <a:id>ORD-1001</a:id>
</a:order>
~~~

~~~xml
<order xmlns="urn:acme:order:v1">
  <id>ORD-1001</id>
</order>
~~~

The first document uses the `a` prefix; the second uses a default namespace. Both identify the `order` and `id` elements by the URI `urn:acme:order:v1`.

Another document might use the `ord` prefix:

~~~xml
<ord:order xmlns:ord="urn:acme:order:v1">
  <ord:id>ORD-1001</ord:id>
</ord:order>
~~~

If the application needs to process by namespace, focus on the URI and local name. Do not write code that depends on prefix strings like `ord:` or `a:`. Prefixes can be changed without altering the namespace meaning.

A namespace URI is an identifier, not necessarily a web address to fetch. It is compared as a URI string according to XML namespace rules; content is not automatically downloaded from that URI.

## 3. Declaring Namespaces in XML

Namespaces are declared using a special attribute:

~~~xml
xmlns="urn:acme:order:v1"
~~~

This is the default namespace. It applies to unprefixed elements within the declaration scope.

Dedicated prefixes can be declared:

~~~xml
xmlns:o="urn:acme:order:v1"
xmlns:c="urn:acme:customer:v1"
~~~

A declaration applies from the element where it is placed down to its descendant elements, unless a descendant redeclares the same prefix or sets a different default namespace.

For example, a namespace can be switched in a branch:

~~~xml
<root xmlns="urn:acme:common">
  <item>common item</item>
  <external xmlns="urn:partner:external">
    <item>partner item</item>
  </external>
</root>
~~~

`root` and the first `item` belong to `urn:acme:common`; `external` and the `item` inside it belong to `urn:partner:external`.

To bring a non-namespaced element back inside a scope that currently has a default namespace, XML can use `xmlns=""`:

~~~xml
<root xmlns="urn:acme:common">
  <unqualified xmlns="">plain element</unqualified>
</root>
~~~

This is important when integrating with schemas that contain both qualified and unqualified elements.

## 4. Default Namespaces Do Not Apply to Unprefixed Attributes

A very important XML namespace rule: a default namespace applies to unprefixed element names, but does not automatically apply to unprefixed attributes.

Example:

~~~xml
<order xmlns="urn:acme:order:v1" version="1">
  <id>ORD-1001</id>
</order>
~~~

In the document above:

- `order` belongs to namespace `urn:acme:order:v1`.
- `id` belongs to namespace `urn:acme:order:v1`.
- The `version` attribute belongs to no namespace because it has no prefix.

If an attribute needs a namespace, it must be prefixed:

~~~xml
<order xmlns="urn:acme:order:v1"
       xmlns:m="urn:acme:metadata:v1"
       m:version="1">
  <id>ORD-1001</id>
</order>
~~~

`m:version` belongs to `urn:acme:metadata:v1`, while the `order` and `id` elements belong to `urn:acme:order:v1`.

When mapping XML with Jackson, explicitly declare which properties are attributes and which namespace applies. Do not infer an attribute's namespace from the default namespace of its containing element.

## 5. Jackson XML and Namespace Annotations

Jackson XML is provided via the `jackson-dataformat-xml` artifact. The main mapper type is `XmlMapper`, which extends Databind capabilities to read and write XML via StAX.

Commonly used annotations:

| Annotation | Role |
|---|---|
| `@JacksonXmlRootElement` | Sets local name and namespace for a type's root element |
| `@JacksonXmlProperty` | Sets local name, namespace, and chooses element or attribute for a property |
| `@JacksonXmlElementWrapper` | Configures a collection's wrapper |
| `@JacksonXmlText` | Maps a property to an element's text content |
| `@JacksonXmlCData` | Requests writing text content as CDATA in supported cases |

Namespaces are declared using URIs, not prefixes. The annotations do not provide a stable prefix property to force every document to use one exact alias. Prefixes are decided by the XML writer/StAX implementation and how namespaces are declared when writing.

## 6. Adding the Dependency and Creating XmlMapper

With Gradle, declare the XML module aligned with the Jackson version train managed by the project:

~~~gradle
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml")
}
~~~

If the project does not use a BOM or dependency management, specify a version compatible with the other Jackson artifacts. Avoid mixing different versions of `jackson-core`, `jackson-annotations`, `jackson-databind`, and `jackson-dataformat-xml`.

Creating the mapper:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();
~~~

Or using the builder:

~~~java
XmlMapper xmlMapper = XmlMapper.builder()
    .build();
~~~

`XmlMapper` uses an XML parser/writer underneath via StAX. In real applications, configure the mapper once at startup and reuse it after configuration is complete.

## 7. Setting a Namespace on the Root Element

Use `@JacksonXmlRootElement` to specify the root's name and namespace:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(
    localName = "order",
    namespace = OrderXml.ORDER_NS
)
public class OrderXml {
    public static final String ORDER_NS = "urn:acme:order:v1";

    private String id;

    // Getter and setter.
}
~~~

When serializing an `OrderXml` at the root, Jackson uses local name `order` and namespace URI `urn:acme:order:v1`.

Do not put a prefix into `localName`:

~~~java
// Avoid: localName is only the local name.
@JacksonXmlRootElement(localName = "o:order")
~~~

Declare the namespace URI separately. The prefix is a presentation detail of the XML writer.

If `@JacksonXmlRootElement` is omitted, the root name may be inferred from the class name per Jackson XML rules. For integration contracts, declare it explicitly to prevent a Java class name from accidentally becoming the public root name.

## 8. Setting Namespaces on Element Properties

Use `@JacksonXmlProperty` to specify the local name and namespace of a property:

~~~java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;

@JacksonXmlRootElement(
    localName = "order",
    namespace = OrderXml.ORDER_NS
)
public class OrderXml {
    public static final String ORDER_NS = "urn:acme:order:v1";
    public static final String CUSTOMER_NS = "urn:acme:customer:v1";

    @JacksonXmlProperty(
        localName = "id",
        namespace = ORDER_NS
    )
    private String orderId;

    @JacksonXmlProperty(
        localName = "customerName",
        namespace = CUSTOMER_NS
    )
    private String customerName;

    // Getter and setter.
}
~~~

Meaning:

- Java property `orderId` is written/read under XML name `id` in the order namespace.
- Java property `customerName` is written/read under XML name `customerName` in the customer namespace.
- Java names and XML names do not need to match.

Namespace-equivalent XML might look like:

~~~xml
<order xmlns="urn:acme:order:v1"
       xmlns:c="urn:acme:customer:v1">
  <id>ORD-1001</id>
  <c:customerName>Lan</c:customerName>
</order>
~~~

The `c` prefix is just an example. The writer might choose another prefix or use a default namespace where appropriate.

## 9. A DTO Combining Multiple Namespaces

A document often combines multiple vocabularies. For example, orders use their own namespace, customer details use the customer namespace, and currency uses a common namespace:

~~~xml
<order xmlns="urn:acme:order:v1"
       xmlns:c="urn:acme:customer:v1"
       xmlns:cm="urn:acme:common:v1">
  <id>ORD-1001</id>
  <c:customer>
    <c:id>CUS-88</c:id>
    <c:name>Lan</c:name>
  </c:customer>
  <cm:currency>VND</cm:currency>
</order>
~~~

This can be modeled with nested DTOs:

~~~java
public final class XmlNamespaces {
    private XmlNamespaces() {
    }

    public static final String ORDER = "urn:acme:order:v1";
    public static final String CUSTOMER = "urn:acme:customer:v1";
    public static final String COMMON = "urn:acme:common:v1";
}

@JacksonXmlRootElement(
    localName = "order",
    namespace = XmlNamespaces.ORDER
)
public class OrderDocument {
    @JacksonXmlProperty(
        localName = "id",
        namespace = XmlNamespaces.ORDER
    )
    private String id;

    @JacksonXmlProperty(
        localName = "customer",
        namespace = XmlNamespaces.CUSTOMER
    )
    private CustomerDocument customer;

    @JacksonXmlProperty(
        localName = "currency",
        namespace = XmlNamespaces.COMMON
    )
    private String currency;

    // Getter and setter.
}

public class CustomerDocument {
    @JacksonXmlProperty(
        localName = "id",
        namespace = XmlNamespaces.CUSTOMER
    )
    private String id;

    @JacksonXmlProperty(
        localName = "name",
        namespace = XmlNamespaces.CUSTOMER
    )
    private String name;

    // Getter and setter.
}
~~~

URIs are placed in a constants class to avoid typos and allow multiple DTOs to share one definition. Values used in annotations must be compile-time constants such as `public static final String` initialized directly with literals.

If a vocabulary has multiple versions, check whether the namespace URI is a versioned contract. Changing the URI can be equivalent to changing the schema identity, even if the local names remain unchanged.

## 10. Mapping Namespaced Attributes

`@JacksonXmlProperty` has an `isAttribute` property to write a property as an XML attribute instead of a child element.

Attribute without a namespace:

~~~java
@JacksonXmlProperty(
    isAttribute = true,
    localName = "version"
)
private String version;
~~~

XML:

~~~xml
<order xmlns="urn:acme:order:v1" version="1">
  <id>ORD-1001</id>
</order>
~~~

Here `version` does not belong to the default namespace, per XML rules.

If an attribute belongs to a metadata namespace:

~~~java
@JacksonXmlProperty(
    isAttribute = true,
    localName = "source",
    namespace = XmlNamespaces.COMMON
)
private String source;
~~~

XML may be written similarly to:

~~~xml
<order xmlns="urn:acme:order:v1"
       xmlns:cm="urn:acme:common:v1"
       cm:source="partner-a">
  <id>ORD-1001</id>
</order>
~~~

When testing a namespaced attribute, check both the attribute's namespace URI and local name using a namespace-aware parser. Do not merely check whether the XML string contains `source=` because the displayed name also depends on the prefix.

## 11. Namespaces of Collection Wrappers and Child Elements

Collections in XML can be represented in two forms.

### 11.1. Wrapped

~~~xml
<order xmlns="urn:acme:order:v1">
  <lines>
    <line>
      <sku>BOOK-1</sku>
      <quantity>2</quantity>
    </line>
    <line>
      <sku>BOOK-2</sku>
      <quantity>1</quantity>
    </line>
  </lines>
</order>
~~~

Mapping:

~~~java
@JacksonXmlElementWrapper(
    localName = "lines",
    namespace = XmlNamespaces.ORDER
)
@JacksonXmlProperty(
    localName = "line",
    namespace = XmlNamespaces.ORDER
)
private List<OrderLineXml> lines;
~~~

`@JacksonXmlElementWrapper` describes the element wrapping the collection; `@JacksonXmlProperty` describes the name and namespace of each element inside the collection. The two namespaces can be configured independently if the schema requires the wrapper and items to belong to different vocabularies.

### 11.2. Unwrapped

Another schema may require `line` elements to repeat directly under `order`:

~~~xml
<order xmlns="urn:acme:order:v1">
  <id>ORD-1001</id>
  <line>
    <sku>BOOK-1</sku>
    <quantity>2</quantity>
  </line>
  <line>
    <sku>BOOK-2</sku>
    <quantity>1</quantity>
  </line>
</order>
~~~

Declaration:

~~~java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(
    localName = "line",
    namespace = XmlNamespaces.ORDER
)
private List<OrderLineXml> lines;
~~~

Do not confuse the wrapper's namespace with the item's namespace. When integrating a partner's schema, verify both levels against the XSD or sample documents.

## 12. Default Namespaces in DTOs

If most elements of a document belong to the same namespace, the XML writer can represent that namespace using a default namespace:

~~~xml
<order xmlns="urn:acme:order:v1">
  <id>ORD-1001</id>
  <status>CONFIRMED</status>
</order>
~~~

The DTO should still declare the namespace URI on the root and on properties that need to belong to that namespace. Do not rely on child elements "inheriting" the namespace from the root in Java code; a namespace is a property of the expanded name, whereas a default namespace is simply an XML syntax for assigning a URI to unprefixed names.

If a property needs no namespace, or needs a different namespace, configure it explicitly and check the output XML. In particular, when transitioning from a default namespace into a differently namespaced branch, the XML writer may emit prefixes or new namespace declarations on child elements.

## 13. Reading XML with a Different Prefix Than When Writing

A consumer should accept the same namespace URI even if the document uses a different prefix. For example, the DTO is defined with URI `urn:acme:order:v1`, while the input could be:

~~~xml
<x:order xmlns:x="urn:acme:order:v1">
  <x:id>ORD-1001</x:id>
</x:order>
~~~

or:

~~~xml
<order xmlns="urn:acme:order:v1">
  <id>ORD-1001</id>
</order>
~~~

Do not write input checks by searching for the string `<o:order`. A prefix is not a stable identifier.

Jackson XML uses StAX to read XML. A namespace-aware parser provides the namespace URI and local name separately. However, the extent of namespace checking during property matching can depend on the Jackson XML version and how mappings are configured; do not assume strict unknown-property mode always verifies every namespace URI thoroughly. If namespaces are a security boundary or critical contract, inspect the QName with StAX or validate the document against an XSD before binding to DTOs.

## 14. Inspecting Namespaces with StAX

You can use `XMLInputFactory` and `XMLStreamReader` to check element names by namespace URI and local name:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
XMLStreamReader reader = factory.createXMLStreamReader(
    new StringReader(xml)
);

while (reader.hasNext()) {
    int event = reader.next();

    if (event == XMLStreamConstants.START_ELEMENT) {
        QName name = reader.getName();

        System.out.println("namespace = " + name.getNamespaceURI());
        System.out.println("localName = " + name.getLocalPart());
        break;
    }
}

reader.close();
~~~

`QName` separates the namespace URI, local part, and prefix. When comparing against a contract, prefer URI and local part:

~~~java
assertEquals(
    "urn:acme:order:v1",
    reader.getName().getNamespaceURI()
);
assertEquals("order", reader.getLocalName());
~~~

Do not assert prefixes like `o` or `ord` unless the contract mandates a specific prefix. If checking a prefix is required by a partner due to a non-compliant legacy tool, treat it as a special compatibility constraint and control the writer separately.

## 15. Reading and Writing with XmlMapper

Example reading XML:

~~~java
XmlMapper mapper = new XmlMapper();

OrderDocument order = mapper.readValue(xml, OrderDocument.class);
~~~

Writing XML:

~~~java
String xml = mapper.writeValueAsString(order);
~~~

If you want to write to a file or stream, use the corresponding overload of `writeValue`. Ensure the document's charset and encoding match the contract. An XML declaration may contain an encoding; when writing to a `Writer`, the actual charset is managed by the writer, whereas when writing to a byte stream, Jackson/StAX may generate the declaration based on output configuration.

Do not concatenate XML strings manually to add `xmlns` after serialization. That easily creates duplicate declarations, wrong scoping, or invalid XML. Let namespaces be managed by annotations and the StAX writer, or use a dedicated XML writer when advanced namespace structure control is needed.

## 16. Round-Trip Testing by Namespace, Not by Prefix

A good test should verify both directions:

~~~java
@Test
void serializesAndDeserializesOrderNamespace() throws Exception {
    XmlMapper mapper = new XmlMapper();

    OrderDocument order = new OrderDocument();
    order.setId("ORD-1001");
    order.setCurrency("VND");

    String xml = mapper.writeValueAsString(order);

    XMLInputFactory factory = XMLInputFactory.newFactory();
    XMLStreamReader reader = factory.createXMLStreamReader(
        new StringReader(xml)
    );

    while (reader.hasNext()
            && reader.next() != XMLStreamConstants.START_ELEMENT) {
        // Advance to root element.
    }

    assertEquals("order", reader.getLocalName());
    assertEquals(XmlNamespaces.ORDER, reader.getNamespaceURI());
    reader.close();

    OrderDocument restored = mapper.readValue(xml, OrderDocument.class);
    assertEquals("ORD-1001", restored.getId());
    assertEquals("VND", restored.getCurrency());
}
~~~

In real tests, add cases for:

- Input using a different prefix than the one generated during serialization.
- Input using a default namespace.
- Properties belonging to a namespace different from the root.
- Non-namespaced attributes and namespaced attributes.
- Collection wrappers and items with distinct namespaces.
- Wrong or missing namespace URIs.
- Elements with the same local name belonging to different namespaces.
- Non-namespaced elements inside a default namespace scope.
- Round-trips without losing data or creating duplicate elements.

To inspect the QName of child elements, continue advancing `XMLStreamReader` to the corresponding `START_ELEMENT` and compare `getName()`. Do not rely solely on `String.contains()` because prefixes and namespace declaration order can change.

## 17. Validating XML with XSD When Namespaces Are Part of the Contract

`XmlMapper` focuses on data binding. It does not replace full verification of whether a document complies with an XML Schema.

If a partner provides an XSD, you can validate with JAXP before binding:

~~~java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

Schema schema = schemaFactory.newSchema(xsdSource);
Validator validator = schema.newValidator();

validator.validate(new StreamSource(new StringReader(xml)));

OrderDocument order = xmlMapper.readValue(xml, OrderDocument.class);
~~~

XSD can check:

- The schema's target namespace.
- Allowed elements and attributes.
- Data types and patterns.
- Element order per sequence.
- Cardinality such as `minOccurs`/`maxOccurs`.
- Relationships between types and elements.
- Rules for importing/including schemas from other namespaces.

For schemas with multiple namespaces, declare appropriate imports/includes and a resolver. Do not load arbitrary XSDs from URLs supplied by payloads. Manage trusted schemas inside the application or use an allowlisted resolver.

## 18. Prefixes Generated by the StAX Writer

Jackson XML annotations declare namespace URIs, not an arbitrary prefix to be used stably. The writer may generate prefixes such as `wstxns1`, use a default namespace, or choose another declaration style depending on the StAX provider and context.

For example, two outputs may differ in syntax yet carry the same expanded names:

~~~xml
<o:order xmlns:o="urn:acme:order:v1">
  <o:id>ORD-1001</o:id>
</o:order>
~~~

~~~xml
<order xmlns="urn:acme:order:v1">
  <id>ORD-1001</id>
</order>
~~~

If the receiving XML system is namespace-compliant, both have the same namespace meaning. Do not treat writer-generated prefixes as part of the contract unless the integration specification explicitly dictates it.

When specific prefix control is needed, you may have to configure the underlying `XMLOutputFactory`/`XMLStreamWriter`, namespace repairing, and how the writer declares prefixes. Exact configuration depends on the StAX provider and Jackson XML version. Check the API of the version in use, and test against the exact provider running in production.

Avoid using regex to replace prefixes after writing XML. Regex does not understand declaration scopes, prefix shadowing, attribute namespaces, or namespace resets via `xmlns=""`.

## 19. Namespaces in Attributes and Elements with Colliding Local Names

XML allows an attribute and a child element to have the same local name because they belong to two different node types:

~~~xml
<item xmlns="urn:acme:catalog"
      id="A-1">
  <id>legacy-id</id>
</item>
~~~

Here:

- The `item` element belongs to `urn:acme:catalog`.
- The `id` attribute has no namespace.
- The `id` child element belongs to `urn:acme:catalog`.

If a DTO has two properties that must map to the attribute and element, declare `isAttribute = true` for the attribute property and set clear names/namespaces. If two Java properties map to an indistinguishable XML name, mapping may conflict or fail to express the schema; adjust the DTO or use a custom deserializer.

## 20. Namespaces Are Not Normal Data Properties

Do not create a Java field named `xmlns` just to try writing a namespace:

~~~java
// Do not model namespace declarations as business fields.
private String xmlns;
~~~

A namespace declaration is XML element metadata and is managed by the XML writer. It is not business data of the object.

Declare URIs in annotations or manage the StAX writer when advanced namespace control is needed. If you need to preserve all XML information, including prefixes, namespace declarations, comments, or processing instructions, `XmlMapper` may not be the right verbatim preservation tool; consider StAX, DOM, or storing the raw payload.

## 21. Jackson XML Limitations to Know

Jackson XML is a data binding module, not a toolkit for every XML feature. Some situations to consider carefully:

- Prefixes are not directly controlled as part of namespace annotations.
- XML with complex mixed content (text interleaved with multiple child elements) can be hard to map into simple beans.
- XML attributes and elements have different namespace rules.
- Namespace declarations should not be modeled as ordinary properties.
- Certain namespace matching behaviors during deserialization should be verified on the specific module version.
- XML schema validation must be performed separately if the contract requires XSD.
- XML round-trips through an object model do not guarantee preserving original whitespace, prefixes, namespace declaration order, or lexical form.

If the requirement is reading/writing business XML with a stable structure, `XmlMapper` is very convenient. If the requirement is editing XML while preserving every node and namespace declaration verbatim, use a dedicated XML API.

## 22. Protecting the Input XML Parser

Namespaces do not replace XML parser protections. When reading XML from untrusted sources, consider DTDs and external entities (XXE), document size, nesting depth, and processing time limits.

Jackson XML uses a StAX provider. You can configure the underlying `XMLInputFactory` to disable DTDs and external entities via properties supported by the provider, such as `XMLInputFactory.SUPPORT_DTD` and `javax.xml.stream.isSupportingExternalEntities`. Confirm that the properties are accepted by the provider and write tests proving the parser does not access unintended resources.

Additionally:

- Limit request size before parsing.
- Limit nesting depth and text length.
- Do not load schemas or DTDs from client-supplied addresses.
- Manage trusted XSDs within the application.
- Do not log full XML if it contains personal data or secrets.
- Test with the actual StAX provider packaged in the application.

## 23. Common Mistakes

### Using a Prefix as Part of localName

Setting `localName = "o:order"` makes the mapping depend on the prefix. Use `localName = "order"` and declare the namespace URI separately.

### Declaring a Namespace Only on the Root

Having a namespace on the root does not mean every property in the DTO automatically gets declared with the intended namespace. Attach URIs explicitly to properties per the schema and inspect the actual XML.

### Assuming the Default Namespace Applies to Attributes

Unprefixed attributes do not belong to the default namespace. If an attribute needs a namespace, map its namespace separately and check its QName.

### Checking Only the XML String

Prefixes and namespace declaration order can vary. Use a namespace-aware parser and compare URIs/local names.

### Using @JsonIgnoreProperties to Handle Namespace Mismatches

Unknown-property policy and namespace identity are two different issues. If namespaces matter, validate QNames or XSD.

### Concatenating xmlns with Strings After Serialization

This can produce incorrectly scoped declarations or invalid XML. Use annotations/StAX writers.

### Assuming XmlMapper Validates XSD

Data binding is not schema validation. Use a JAXP Validator when XSD contract checking is needed.

### Not Controlling the StAX Provider

Prefix generation, namespace repairing, and some XML writing details depend on the writer. Test with the exact production provider if compatibility constraints apply.

### Using XmlMapper to Preserve XML Verbatim

Object binding typically normalizes how XML is written. If you must preserve prefixes, comments, whitespace, or lexical representation, store the original payload or use an appropriate XML API.

## 24. Workflow for Designing Namespaces in XML Integration

1. Collect sample XML and XSDs from the producer/consumer.
2. List namespace URIs, local names, sample prefixes, and target namespaces of each schema.
3. Distinguish element namespaces from attribute namespaces.
4. Identify default namespaces, sub-namespaces, and places with `xmlns=""`.
5. Define shared URI constants in DTOs.
6. Annotate the root with `@JacksonXmlRootElement`.
7. Annotate elements and attributes with `@JacksonXmlProperty`.
8. Use `@JacksonXmlElementWrapper` and `@JacksonXmlProperty` to describe collection wrappers/items.
9. Use `XmlMapper` configured with necessary modules for reading/writing.
10. Test with StAX by namespace URI and local name, independent of prefixes.
11. Validate XSD separately if namespaces/schemas are a contract boundary.
12. Test cases of wrong namespace, missing namespace, default namespace, and attributes.
13. Control DTD/XXE, size, and depth for untrusted XML.
14. If fixed prefixes or verbatim preservation are needed, evaluate StAX/DOM instead of relying on annotations.
15. Document namespace URIs and versioning rules as part of the integration contract.

## 25. Cheat Sheet

| Need | Approach |
|---|---|
| Declare namespace for root | `@JacksonXmlRootElement(localName, namespace)` |
| Declare namespace for property | `@JacksonXmlProperty(localName, namespace)` |
| Write property as attribute | `@JacksonXmlProperty(isAttribute = true, ...)` |
| Configure collection wrapper namespace | `@JacksonXmlElementWrapper(localName, namespace)` |
| Configure item namespace | `@JacksonXmlProperty(localName, namespace)` |
| Omit wrapper for collection | `@JacksonXmlElementWrapper(useWrapping = false)` |
| Read/write XML | `XmlMapper` |
| Check XML name | StAX `QName`: namespace URI + local part |
| Verify schema | JAXP `SchemaFactory` and `Validator` |
| Control specific prefixes | Configure StAX writer/provider and test in practice |
| Preserve XML verbatim | StAX/DOM or store original payload |
| Protect parser | Disable DTD/external entities and limit resources |

## 26. Conclusion

Proper namespace management begins with understanding that the namespace URI is the true identifier, while a prefix is merely an alias in the XML text. Default namespaces apply to unprefixed elements but do not apply to unprefixed attributes. When using Jackson XML, declare roots with `@JacksonXmlRootElement`, properties with `@JacksonXmlProperty`, and separate collection wrapper namespaces from item namespaces when needed.

Test XML by QName using a namespace-aware parser instead of comparing prefixes or raw XML strings. If namespaces are an important part of the contract, validate XSD separately and verify behavior on the exact Jackson/StAX provider running in production. `XmlMapper` fits structured XML data binding well; when absolute prefix control or verbatim preservation of every XML detail is required, use StAX/DOM or retain the original payload.

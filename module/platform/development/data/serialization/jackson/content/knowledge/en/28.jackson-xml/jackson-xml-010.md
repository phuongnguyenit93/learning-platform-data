# Testing Compatibility Instead of Assuming Changing Mappers Preserves Semantics

In a Jackson-based application, switching from `ObjectMapper` to `XmlMapper`, adding modules, changing naming strategies, or upgrading library versions can alter the data read and written. Two mappers can accept the same Java class yet not necessarily produce the same wire format structure. A single successful deserialization also does not prove the data preserved its meaning.

With XML, differences are even easier to miss because the same piece of information can be represented by an element, attribute, namespace, wrapper, text node, or `xsi:nil`. JSON has no exact equivalents for these concepts. Jackson XML tries to map XML into a familiar Java model, yet does not turn XML and JSON into formats with identical semantics.

The reliable approach is to define the data contract first, keep representative payloads as fixtures, and run compatibility tests when changing mappers or configurations. This lesson focuses on how to test actual semantics when switching between JSON/XML mappers or altering Jackson settings, rather than assuming the same DTO preserves behavior.

## 1. A Mapper Is an Execution Mechanism, Not a Data Contract

Jackson Databind's `ObjectMapper` normally uses a JSON factory to read/write JSON. `XmlMapper` belongs to the `jackson-dataformat-xml` module, inheriting the Databind API while using an XML factory/parser/generator and XML mapping rules.

Example:

```java
ObjectMapper jsonMapper = new ObjectMapper();
XmlMapper xmlMapper = new XmlMapper();
```

Both can deserialize into the same Java type:

```java
Customer customer = jsonMapper.readValue(json, Customer.class);

Customer customerFromXml =
    xmlMapper.readValue(xml, Customer.class);
```

Yet returning `Customer` in both cases does not prove both payloads share the same contract. JSON objects have property names and values; XML has elements, attributes, namespaces, text nodes, and node order. The mapper decides how to translate those structures into Java properties.

Changes that can alter semantics include:

- A JSON property mapped as an XML element instead of an attribute.
- A list having a wrapper element or repeating child elements directly.
- A namespace URI changing even when prefixes look similar.
- An empty element read as an empty string or `null` depending on configuration.
- A missing property differing from `xsi:nil`.
- Enums or dates/times written as text in a different format.
- Unknown elements ignored or causing errors.
- A new module changing which serializer/deserializer is selected.

Therefore, do not treat swapping mapper classes as a purely technical change with no data impact. Test inputs and outputs against each format's contract.

## 2. Distinguishing Compatibility Testing from Round-Trip Testing

A round-trip test usually looks like:

```java
T value = mapper.readValue(input, T.class);
String output = mapper.writeValueAsString(value);
T restored = mapper.readValue(output, T.class);
```

This test is useful, but has a limitation: the serializer and deserializer can share the same bug. If both rename `customer_id` to something else, an internal round-trip can still succeed while external clients can no longer read the data.

Compatibility testing must compare against an independent contract:

1. Read a fixture that was published or captured from a real system.
2. Verify the Java object has the right business meaning.
3. Write the object to the wire format.
4. Compare the output against the schema or contract fixture.
5. Verify old consumers can still read new payloads.
6. Verify the new mapper can read old payloads.

| Test Type | Question Answered |
| --- | --- |
| Mapper unit test | How is a class serialized/deserialized? |
| Round-trip test | Can the mapper read back its own output? |
| Contract test | Does JSON/XML match the published names, types, namespaces, and structure? |
| Compatibility test | Do both sides handle old and new version payloads properly? |
| Schema validation | Does XML satisfy the XSD or JSON satisfy the defined schema? |

A solid test suite combines these test types. Do not use round-trip tests as a substitute for contract tests.

## 3. Same DTO Does Not Mean Same Wire Format

Suppose the Java model is:

```java
public class Customer {
    private String id;
    private String displayName;
    private List<String> tags;

    public Customer() {
    }

    public Customer(String id, String displayName, List<String> tags) {
        this.id = id;
        this.displayName = displayName;
        this.tags = tags;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

JSON might be:

```json
{
  "id": "cus-1042",
  "displayName": "Nguyen An",
  "tags": ["premium", "newsletter"]
}
```

XML might be:

```xml
<Customer>
  <id>cus-1042</id>
  <displayName>Nguyen An</displayName>
  <tags>
    <tags>premium</tags>
    <tags>newsletter</tags>
  </tags>
</Customer>
```

Both can bind into `Customer`, yet their structures differ. If the XML contract requires:

```xml
<customer id="cus-1042">
  <display-name>Nguyen An</display-name>
  <tag>premium</tag>
  <tag>newsletter</tag>
</customer>
```

then explicit XML annotations or a separate wire DTO are needed. You cannot infer the desired XML structure solely from Java property names.

## 4. Declaring Public XML Structure with Dedicated Annotations

Jackson XML provides annotations in the `com.fasterxml.jackson.dataformat.xml.annotation` package:

- `@JacksonXmlRootElement`: sets name and namespace for the root element.
- `@JacksonXmlProperty`: sets name, namespace, or marks a property as an attribute.
- `@JacksonXmlElementWrapper`: controls a collection's wrapper.
- `@JacksonXmlText`: maps a property to an element's text content.

Example XML DTO:

```java
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlElementWrapper;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlProperty;
import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "customer")
public class CustomerXml {

    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String id;

    @JacksonXmlProperty(localName = "display-name")
    private String displayName;

    @JacksonXmlElementWrapper(localName = "tags")
    @JacksonXmlProperty(localName = "tag")
    private List<String> tags;

    public CustomerXml() {
    }

    // Getters and setters
}
```

The resulting XML has the shape:

```xml
<customer id="cus-1042">
  <display-name>Nguyen An</display-name>
  <tags>
    <tag>premium</tag>
    <tag>newsletter</tag>
  </tags>
</customer>
```

This is an intentionally declared wire contract. It does not depend on the Java property name `displayName` or how the domain model is organized.

If the same data needs both JSON and XML, you can use separate DTOs per format or a single model combining general annotations with XML annotations. Separate DTOs are usually easier to control when the two formats differ substantially in structure.

## 5. Elements and Attributes Are Two Different Structures

JSON has no attribute concept. In XML, the following two forms are not structurally equivalent:

```xml
<customer id="cus-1042">
  <name>Nguyen An</name>
</customer>
```

```xml
<customer>
  <id>cus-1042</id>
  <name>Nguyen An</name>
</customer>
```

Both can express the same business information, yet XPath, XSD, or legacy consumers may require one exact form.

With Jackson XML:

```java
@JacksonXmlProperty(isAttribute = true, localName = "id")
private String id;
```

maps `id` to an attribute.

Whereas:

```java
@JacksonXmlProperty(localName = "id")
private String id;
```

maps to a child element according to the mapper's XML rules.

When changing annotations or mappers, verify data placement. A test checking only that `customer.getId()` has the right value might miss that an attribute turned into an element.

## 6. Collection Wrappers Can Change the Contract

A list can be represented in two ways:

Wrapped:

```xml
<customer>
  <tags>
    <tag>premium</tag>
    <tag>newsletter</tag>
  </tags>
</customer>
```

Unwrapped:

```xml
<customer>
  <tag>premium</tag>
  <tag>newsletter</tag>
</customer>
```

Jackson XML can use `@JacksonXmlElementWrapper` to describe the wrapper and `useWrapping = false` to repeat elements directly:

```java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "tag")
private List<String> tags;
```

When using an explicit wrapper:

```java
@JacksonXmlElementWrapper(localName = "tags")
@JacksonXmlProperty(localName = "tag")
private List<String> tags;
```

Besides annotations, `JacksonXmlModule` has a default wrapper configuration. If you change the module or `defaultUseWrapper`, output for collections without specific annotations may change.

Test three cases separately:

- Populated collection with multiple items.
- Empty collection.
- `null` collection.

An empty list may be written as an empty wrapper, no elements at all, or another representation depending on configuration. Do not assume those forms are equivalent to the consumer.

## 7. Namespaces Must Be Checked by URI, Not Just Prefix

XML namespaces are identified by URI. A prefix is merely an alias inside the XML document.

The following two documents can have the same namespace URI and same semantics:

```xml
<customer xmlns="urn:example:customer">
  <name>Nguyen An</name>
</customer>
```

```xml
<c:customer xmlns:c="urn:example:customer">
  <c:name>Nguyen An</c:name>
</c:customer>
```

Prefix `c` and the default namespace differ, yet the namespace URI is `urn:example:customer`.

Conversely, the same prefix with different URIs represents two different namespaces:

```xml
<c:customer xmlns:c="urn:old:customer"/>
```

```xml
<c:customer xmlns:c="urn:new:customer"/>
```

When testing compatibility:

- Compare namespace URI and local name.
- Do not compare only prefix strings.
- Check namespaces of the root and child elements.
- Check attribute namespaces separately; an element's default namespace does not automatically apply to unprefixed attributes.
- Verify which namespaces the consumer's schema/XPath uses.

XML annotations can declare namespaces:

```java
@JacksonXmlRootElement(
    localName = "customer",
    namespace = "urn:example:customer"
)
public class CustomerXml {
    @JacksonXmlProperty(
        localName = "display-name",
        namespace = "urn:example:customer"
    )
    private String displayName;
}
```

Prefixes picked by the generator are not necessarily part of the contract, unless an external system has a non-standard requirement depending on prefixes. The URI is the namespace identifier that must remain stable.

## 8. Empty Elements, Null, and Missing Elements

XML has multiple ways to represent absent data:

```xml
<customer/>
```

```xml
<customer>
  <nickname/>
</customer>
```

```xml
<customer>
  <nickname></nickname>
</customer>
```

```xml
<customer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <nickname xsi:nil="true"/>
</customer>
```

```xml
<customer></customer>
```

These cases do not necessarily map to the same Java value:

- A missing child element may leave the property unassigned.
- An empty element may be read as an empty string or null depending on parser features and target type.
- `xsi:nil="true"` is a null signal per XML Schema Instance.
- An element with whitespace text may differ from an empty element after content handling.

Jackson XML has `FromXmlParser` features such as `EMPTY_ELEMENT_AS_NULL` and `PROCESS_XSI_NIL`. Exact behavior must be verified on the module version in use.

Example configuring parser features:

```java
XmlMapper mapper = new XmlMapper();

mapper.configure(
    FromXmlParser.Feature.EMPTY_ELEMENT_AS_NULL,
    true
);

mapper.configure(
    FromXmlParser.Feature.PROCESS_XSI_NIL,
    true
);
```

This is a contract decision. If the consumer uses empty strings to indicate an empty value and `xsi:nil` to indicate null, test both forms separately. Do not lump them into a single "nickname has no value" test.

## 9. Data Types and Coercion Must Be Tested

XML element content is fundamentally text. Jackson converts text into target Java types per deserializer/coercion policy.

Example:

```xml
<order>
  <quantity>12</quantity>
  <active>true</active>
  <price>19.95</price>
</order>
```

The Java model can use:

```java
public class OrderXml {
    private int quantity;
    private boolean active;
    private BigDecimal price;

    // Getters and setters
}
```

However, edge cases must be tested:

- Missing `quantity`.
- Empty `quantity`.
- Non-numeric text in `quantity`.
- Different casing for `active`.
- `price` with a comma decimal separator instead of a dot.
- `price` with larger scale than expected.
- Numeric text with leading/trailing whitespace.

One mapper might accept certain coercions while another mapper/configuration rejects them. Do not rely on implicit coercion as a public contract. Specify formats and test both valid and invalid inputs.

## 10. Dates/Times and Enums Also Need Independent Fixtures

XML dates/times are typically represented as text:

```xml
<created-at>2026-04-18T09:30:00Z</created-at>
```

When using `java.time`, register `JavaTimeModule` and configure formats explicitly if required by the contract:

```java
XmlMapper mapper = new XmlMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Check:

- Whether timezone/offset is present.
- Fractional seconds precision.
- UTC `Z` vs. explicit offset.
- Date-only values without time.
- Behavior when timezone is missing.

Enums also need stable wire codes. Do not assume Java constant names are always the XML codes expected by consumers. You can use string DTOs, `@JsonValue`/`@JsonCreator`, or custom serializers/deserializers, while testing both directions and unknown values.

## 11. XML Declaration, Encoding, and Formatting

An XML document may start with a declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

Jackson XML has features to write XML declarations, such as `ToXmlGenerator.Feature.WRITE_XML_DECLARATION`:

```java
XmlMapper mapper = new XmlMapper();

mapper.configure(
    ToXmlGenerator.Feature.WRITE_XML_DECLARATION,
    true
);
```

The following differences usually do not change XML semantics:

- Line breaks and indentation.
- Whitespace between elements.
- Single quotes vs. double quotes on attributes.
- Attribute ordering.
- Different namespace prefixes with the same URI.

However, weak consumers or legacy systems occasionally perform raw string matching instead of parsing XML. In that case, formatting can become an actual compatibility requirement. Determine whether the consumer processes XML via a parser or string matching before deciding on tests.

Do not use exact string comparison for all XML output if formatting is not part of the contract. Conversely, if a system requires a specific declaration or encoding, test that requirement separately.

## 12. Element Ordering and Mixed Content

XML has ordered child nodes. For some schemas, element order is part of the contract:

```xml
<person>
  <first-name>An</first-name>
  <last-name>Nguyen</last-name>
</person>
```

An XSD may require `first-name` before `last-name`. If the mapper writes them in reverse order, the document may be invalid even though both fields exist.

Property order can be controlled with `@JsonPropertyOrder`:

```java
@JsonPropertyOrder({"firstName", "lastName"})
public class PersonXml {
    private String firstName;
    private String lastName;

    // Getters and setters
}
```

However, inspect the actual output and validate against XSD if order matters.

Mixed content is when an element contains interleaved text and child elements:

```xml
<p>
  Read <em>this</em> carefully.
</p>
```

This is not a standard bean structure. Jackson XML has limitations with mixed content and should not be assumed to accurately preserve interleaved positions of text/elements. For documents with complex mixed content, consider StAX, DOM, or a specialized XML model, and write concrete fixture tests.

## 13. Root Element and Root Name Are Also Part of the Contract

JSON objects do not have a root element name the way XML does. XML mandates a single document element.

Jackson XML may use the class name or default root name configuration if not explicitly declared. That can change when classes are renamed or mapper config changes.

Use:

```java
@JacksonXmlRootElement(localName = "customer")
public class CustomerXml {
    // ...
}
```

If the contract requires the `customer` root, test both the root local name and namespace. Do not only check child properties after deserialization, because the mapper might accept various root names without failing object-level tests.

## 14. Unknown Elements and Strictness

JSON mappers commonly have `FAIL_ON_UNKNOWN_PROPERTIES`. Jackson XML also uses Databind behavior for unrecognized properties, though XML structure has nodes and namespaces to consider.

You can configure:

```java
XmlMapper mapper = new XmlMapper();

mapper.enable(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);
```

Or allow ignoring unknown properties on a DTO when the contract needs forward compatibility:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class CustomerXml {
    // Known contract properties
}
```

Choose the policy per consumer:

- Strict input helps catch typos or schema-noncompliant XML.
- Lenient readers can let older clients skip new elements.
- XML-forwarding systems may need to preserve unknown content rather than drop it.

If extension elements must be preserved, merely enabling ignore-unknown is not enough; design an extension point or use DOM/StAX to retain unknown data. Test reading and re-writing to verify whether unknown elements are lost.

## 15. Polymorphism and Discriminators in XML

If a property has multiple subtypes, JSON normally uses a discriminator field. XML can use an attribute or an element:

```xml
<notification type="email">
  <recipient>an@example.com</recipient>
  <subject>Welcome</subject>
</notification>
```

or:

```xml
<notification>
  <type>email</type>
  <recipient>an@example.com</recipient>
  <subject>Welcome</subject>
</notification>
```

These are two different wire shapes. `@JsonTypeInfo` and subtype mappings must be tested on the actual `XmlMapper`; do not assume JSON discriminator representation automatically translates into the desired XML attribute/element.

Permit only explicitly listed subtypes. Do not use class names or package names from XML input as an arbitrary class-instantiation mechanism.

For legacy XML contracts, separate DTOs or a custom type resolver may be needed to preserve discriminator placement.

## 16. Mapper Settings That Can Change Semantics

When comparing two mappers or two configurations, note relevant differences:

| Component | Possible Impact |
| --- | --- |
| `JsonFactory` / `XmlFactory` | Parser/generator and format-handling rules |
| `JacksonXmlModule` | Default wrapper and XML module behavior |
| `JavaTimeModule` | Date/time formatting |
| Naming strategy | Property names |
| `SerializationFeature` | Inclusion, date output, ordering |
| `DeserializationFeature` | Unknown properties, related coercions |
| `FromXmlParser.Feature` | Empty elements, `xsi:nil`, and XML parsing behavior |
| `ToXmlGenerator.Feature` | XML declaration and XML writing behavior |
| Mix-in/annotations | Names, visibility, and mapping |
| Custom serializer/deserializer | Value and structure transformations |

Do not track only the version of `jackson-databind`. `jackson-dataformat-xml`, `jackson-core`, `jackson-annotations`, and datatype modules must also align. Use the Jackson BOM or suitable dependency management to prevent artifacts from drifting across release trains.

## 17. Storing Representative Contract Fixtures

Fixtures are sample payloads stored alongside tests. Fixtures should come from published contracts, real producer systems, or consumer-confirmed examples.

Example test resources layout:

```text
src/test/resources/contracts/
  customer/
    customer-v1.xml
    customer-v1-empty-tags.xml
    customer-v1-nil-nickname.xml
    customer-v1-namespaced.xml
    customer-v1-invalid.xml
```

Include fixtures for:

- Minimal valid payload.
- Fully populated payload.
- Multi-item collection.
- Empty and null collections.
- Missing element, empty element, and `xsi:nil`.
- Default namespace and prefixed namespace.
- Boundary values for numbers/dates/enums.
- Unknown elements if permitted by the contract.
- Invalid payloads that must be rejected.

Do not generate fixtures solely from the output of the mapper under test and treat them as the sole truth. If the mapper already writes the wrong structure, self-generated fixtures will freeze that bug in place.

## 18. Testing Serialization by XML Structure, Not Blind String Comparison

Example test with XMLUnit:

```java
import org.junit.jupiter.api.Test;
import org.xmlunit.builder.DiffBuilder;
import org.xmlunit.diff.Diff;

import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void writesCustomerXmlContract() throws Exception {
    CustomerXml customer = new CustomerXml();
    customer.setId("cus-1042");
    customer.setDisplayName("Nguyen An");
    customer.setTags(List.of("premium", "newsletter"));

    String actual = xmlMapper.writeValueAsString(customer);

    String expected = """
        <customer id="cus-1042">
          <display-name>Nguyen An</display-name>
          <tags>
            <tag>premium</tag>
            <tag>newsletter</tag>
          </tags>
        </customer>
        """;

    Diff diff = DiffBuilder.compare(expected)
        .withTest(actual)
        .ignoreWhitespace()
        .checkForSimilar()
        .build();

    assertFalse(diff.hasDifferences(), diff.toString());
}
```

XMLUnit compares XML structure, avoiding fragility to indentation or attribute order unlike string equality. Still, understand your test's comparison policy:

- Namespace URIs should be compared.
- Child element order can carry meaning and should be checked.
- Text content must be preserved.
- Attributes must be in attribute positions.
- Wrappers and child elements must have the right names.
- If XML declaration/encoding is required, test it separately.

For certain contracts, XPath assertions produce clearer failure messages:

```java
// Pseudocode: parse XML namespace-aware, then assert:
assertEquals("customer", root.getLocalName());
assertEquals("cus-1042", root.getAttribute("id"));
assertEquals("Nguyen An", displayNameElement.getTextContent());
```

If using DOM/XPath, enable namespace awareness and verify URIs, not just prefixes.

## 19. Testing Fixture Deserialization into Business Meaning

Inspect the object after reading a fixture:

```java
@Test
void readsCustomerXmlFixture() throws Exception {
    CustomerXml customer = xmlMapper.readValue(
        resource("contracts/customer/customer-v1.xml"),
        CustomerXml.class
    );

    assertEquals("cus-1042", customer.getId());
    assertEquals("Nguyen An", customer.getDisplayName());
    assertEquals(
        List.of("premium", "newsletter"),
        customer.getTags()
    );
}
```

This test proves the mapper understands the fixture. It should accompany output contract tests so you do not verify object mapping while overlooking wire shape.

For empty/null, test each state individually:

```java
@Test
void distinguishesMissingEmptyAndNilNickname() throws Exception {
    CustomerXml missing = readFixture("customer-missing-nickname.xml");
    CustomerXml empty = readFixture("customer-empty-nickname.xml");
    CustomerXml nil = readFixture("customer-nil-nickname.xml");

    // Assert the exact contract semantics for this application.
}
```

Assertions should reflect the chosen contract. Do not default to expecting all three values to turn into null.

## 20. Validating XML with XSD When Schemas Are Defined

XML contracts often include an XSD. Jackson Databind maps XML to Java; XSD validation is an independent step to verify XML structure against the schema.

You can use JAXP:

```java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

Schema schema = schemaFactory.newSchema(xsdFile);

Validator validator = schema.newValidator();
validator.validate(new StreamSource(new StringReader(xml)));
```

Test output in two steps:

1. Serialize the object to XML.
2. Validate the XML output against the XSD.

Similarly, input fixtures can be validated before deserialization to separate schema errors from mapping errors.

If the XSD imports/includes other schemas, configure resolvers and schema sources in a controlled manner. Do not allow untrusted documents to arbitrarily fetch external files or URLs during schema resolution.

## 21. Compatibility Testing When Swapping Mappers or Upgrading Versions

When changing `XmlMapper`, modules, or Jackson versions, run the same fixture suite across both old and new configurations.

A basic matrix:

| Test | Old Mapper/Config | New Mapper/Config | Goal |
| --- | --- | --- | --- |
| Read old XML fixture | Reads successfully | Reads successfully | Backward compatibility |
| Write sample object | Output matches contract | Output matches contract | No unintended wire shape change |
| Empty/null fixture | Old semantics | Verified new semantics | No silent meaning shift |
| Namespace fixture | Correct URI | Correct URI | Preserve namespace contract |
| Collection fixture | Correct wrapper/order | Correct wrapper/order | Preserve list structure |
| Invalid fixture | Rejected properly | Rejected properly | No unintended validation loosening |
| Unknown element | Defined policy | Defined policy | Preserve strict/lenient behavior |

New output does not necessarily have to match old output byte-for-byte. If namespace prefixes or indentation change while the XML infoset and contract remain equivalent, that may be a non-breaking change for consumers. However, if a consumer compares raw text or computes digital signatures over bytes, byte-level compatibility can be a real requirement requiring dedicated tests.

## 22. Testing Both Directions When JSON and XML Share a Domain

If a system serves the same data via JSON and XML, define an independent domain expectation:

```java
Customer expected = new Customer(
    "cus-1042",
    "Nguyen An",
    List.of("premium", "newsletter")
);
```

Then read each fixture into the corresponding DTO/domain and compare meaningful values:

```java
Customer fromJson = jsonMapper.readValue(jsonFixture, Customer.class);
Customer fromXml = xmlMapper.readValue(xmlFixture, Customer.class);

assertEquals(expected.getId(), fromJson.getId());
assertEquals(expected.getId(), fromXml.getId());

assertEquals(expected.getDisplayName(), fromJson.getDisplayName());
assertEquals(expected.getDisplayName(), fromXml.getDisplayName());

assertEquals(expected.getTags(), fromJson.getTags());
assertEquals(expected.getTags(), fromXml.getTags());
```

This is a semantic equivalence test: two formats may have different structures yet express the same business data.

Do not compare a JSON string to an XML string. Also do not use one mapper to generate both fixtures and treat them as two independent sources. Fixtures must be verified against each contract.

## 23. Checking XML Parser Security

XML has features like DTDs and external entities. When reading XML from untrusted sources, inspect the StAX/XML parser configuration used by `XmlFactory`.

Risks to prevent:

- External entities can request reading files or accessing external resources.
- DTD/entity expansion can exhaust resources.
- Schema resolvers can fetch documents from unintended locations.
- Large or deeply nested payloads still require size and depth limits.

Do not assume using `XmlMapper` automatically solves every XML parser security policy. Configure the XML input factory per the StAX version and provider in use, then write tests confirming DTDs/external entities are rejected per application policy.

These security tests must run on the actual runtime because different StAX providers support different features.

## 24. Common Mistakes When Changing Mappers

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Java object reads fine yet XML output has wrong shape | Only JSON annotations used; XML root/attribute/wrapper omitted | Compare XML against contract fixture |
| Collection adds unintended wrapper | `JacksonXmlModule` default wrapper or annotation changed | Test multiple items, empty, and null |
| Attribute turns into element | Missing or changed `isAttribute = true` | Assert node type and position in XML |
| Different namespace prefix | Generator chose a different prefix | Compare namespace URI and local name |
| Syntactically valid XML rejected by consumer | Wrong namespace, order, wrapper, or XSD | Validate against XSD and test consumer contract |
| Empty element becomes null | `FromXmlParser.Feature` or coercion policy | Separate fixtures for empty and `xsi:nil` |
| Date/time changes format | Missing `JavaTimeModule` or different timestamp config | Assert lexical format and timezone |
| Unknown element is lost | Ignore-unknown enabled without extension storage | Test deserialize then re-serialize |
| Round-trip passes even though contract is wrong | Serializer and deserializer share the same wrong rule | Compare against independent fixture |
| Jackson upgrade alters output | Module/config/defaults differ across versions | Run compatibility matrix over fixtures |
| Tests fail due to whitespace/prefix | Overly strict raw string comparison | XML-aware comparison; keep assertions on meaningful parts |
| Tests pass despite wrong child order | Comparison policy ignores order | Assert sequence or validate XSD |

## 25. Compatibility Testing Workflow

When changing mappers, modules, or Jackson versions:

1. Identify current JSON/XML contracts and actual consumers.
2. Save independent fixtures for key payloads.
3. Record versions of Core, Databind, XML module, and datatype modules.
4. Configure the new mapper explicitly for root, namespaces, attributes, wrappers, nulls, and dates/times.
5. Run old fixtures through the new mapper to verify reading.
6. Serialize standard objects and compare against contract fixtures/schemas.
7. Test empty, missing, null, collections, unknown elements, and invalid inputs.
8. Validate XML with XSD if the contract includes a schema.
9. Compare semantic objects across JSON/XML when both formats express the domain.
10. Run the compatibility matrix before and after the change.
11. Accept differing output only when an explicit contract decision exists.
12. Update fixtures/schemas/documentation simultaneously with approved breaking changes.

## 26. Comprehensive Lab Exercise

Create a Customer model and two wire formats.

### Part A — JSON Contract

1. Create a JSON fixture with `id`, `displayName`, and `tags`.
2. Read using `ObjectMapper`.
3. Assert business values.
4. Re-serialize and compare with the JSON contract via JSON tree, independent of whitespace.

### Part B — XML Contract

1. Create `CustomerXml` with `@JacksonXmlRootElement`.
2. Map `id` to an attribute.
3. Map `displayName` to element `display-name`.
4. Configure the collection with wrapper `tags` and item `tag`.
5. Read the XML fixture using `XmlMapper`.
6. Re-serialize and compare structure with XMLUnit.
7. Assert namespace URI, root name, attributes, wrapper, and child ordering if required by the contract.

### Part C — Edge States

Create fixtures for:

1. Missing element.
2. Empty element.
3. `xsi:nil`.
4. Empty collection.
5. Null collection.
6. Unknown element.
7. Incorrect namespace URI.
8. Malformed number/date values.

Write explicit assertions matching the chosen semantics.

### Part D — Compatibility When Switching Mappers

1. Keep the old mapper/configuration in a migration test if possible.
2. Run the same fixtures through the new mapper.
3. Compare object/domain values.
4. Compare output against contract fixtures.
5. Validate XSD.
6. Document every intentional difference and update contract documentation.
7. Never accept a difference solely because a new round-trip succeeds.

The exercise is complete when you can prove the new mapper reads old data, writes the exact wire contract, and preserves business meaning across critical edge cases.

## 27. Key Principles to Remember

- `ObjectMapper` and `XmlMapper` use different format backends; sharing a DTO does not guarantee identical wire semantics.
- XML has elements, attributes, namespaces, roots, wrappers, text nodes, and child ordering; JSON has no direct structural equivalents.
- Use XML annotations to define roots, attributes, elements, namespaces, and collection wrappers.
- Verify whether collections have wrappers or repeat directly; test multi-item, empty, and null cases.
- Namespace URIs matter more than prefixes; attributes do not automatically receive an element's default namespace.
- Missing, empty elements, and `xsi:nil` are states that must be tested separately.
- Coercion of numbers, booleans, dates/times, and enums must be specified, not left to implicit defaults.
- Root element, child order, XML declaration, and encoding can be consumer requirements.
- Round-trips only prove a mapper can read its own output; independent contract fixtures verify wire format.
- Use XML-aware comparison and XSD validation where appropriate; avoid raw string comparison if whitespace/prefixes are outside the contract.
- When the same domain has JSON and XML, compare semantic objects against an independent expectation.
- Upgrading Jackson or swapping modules requires running a compatibility matrix across old and new fixtures.
- Check DTD/external entity configuration and resource limits when reading untrusted XML.

When changing mappers or Jackson settings, test data as an independent contract. Keep representative fixtures, verify actual XML/JSON structures, and compare business meaning; only when those checks prove compatibility can you conclude that a mapper change preserves the behavior consumers rely on.

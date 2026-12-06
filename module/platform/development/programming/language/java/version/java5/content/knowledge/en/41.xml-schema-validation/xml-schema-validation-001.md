# Role of Schemas in XML Validation

## 1. Well-formed XML and valid XML

An XML document is *well-formed* when it conforms to XML syntax: it has exactly one root element, opening and closing tags match, attributes are enclosed in quotes, and nesting structure is valid. A well-formed document can still contain invalid data relative to the contract that the application expects.

XML Schema (XSD) describes the structure and data types that a group of XML documents is allowed to use. When validating a document against a schema, the application can detect missing elements, extra elements, wrong order, missing required attributes, values with wrong types, or values outside the allowed domain.

In Java, the standard JAXP API provides the `javax.xml.validation` package since Java 5. The three core classes are:

- `SchemaFactory`: creates a schema from one or more schema sources.
- `Schema`: represents a compiled schema that can be reused.
- `Validator`: validates an XML document against a schema.

These APIs are still used in modern JDKs. This lesson focuses on XSD, how to integrate validation into a Java application, error diagnostics, and secure configuration when processing untrusted XML.

After this lesson, you will be able to:

1. Distinguish well-formedness from schema validity.
2. Understand the role of XSD in XML data contracts.
3. Create a SchemaFactory, compile a Schema, and run a Validator.
4. Describe elements, attributes, namespaces, types, and basic facets.
5. Validate XML from a file, stream, or DOM.
6. Read validation errors by location and cause.
7. Safely reuse a Schema in multi-threaded applications.
8. Restrict access to external DTD/schema and control schema import/include.
9. Combine schema validation with business validation at the application layer.

## 2. Role of XML Schema in data contracts

XSD defines a set of rules that an XML document must follow. A schema can specify:

- The root element name and namespace of the document.
- Allowed child elements and their order of appearance.
- The number of times an element can appear.
- Required, optional, or fixed-value attributes.
- Data types such as string, integer, decimal, date, and boolean.
- Value limits, length limits, patterns, or sets of allowed values.
- Key and reference relationships between elements.

For example, a system receiving order messages may require the order code to be a non-empty string, the product quantity to be a positive integer, and the monetary amount to be a non-negative decimal. XSD helps verify conditions that can be expressed at the structural and data-type level before business logic processes the message.

A schema is also part of the contract between systems. The sender can use the schema to produce data; the receiver uses the same schema version to validate the input. When the contract changes, schema versioning and compatibility between producer/consumer must be managed.

XSD does not replace all business checks. For example, a schema can verify that a date has the right type and a required field is present, but it does not necessarily determine whether the customer is authorized to place an order or whether the product is in stock in the database.

## 3. Well-formedness, validity, and business validation

Three validation layers should be distinguished:

| Layer | Question | Example |
| --- | --- | --- |
| XML well-formedness | Does the document follow XML syntax? | Matching closing tags, quoted attributes |
| Schema validation | Does the document conform to the structure and types defined by the XSD? | quantity is a positive integer |
| Business validation | Is the data valid according to current state and business rules? | Account is active, inventory is sufficient |

The XML parser detects syntax errors while reading the document. The validator checks the XML tree or stream against the XSD. The application continues to check business rules that XSD cannot express or should not be responsible for.

Do not treat successful validation as proof that the data is completely safe. A document valid according to an XSD can still contain malicious content in text fields, URLs, or data that will be forwarded to another system. Each layer consuming the data still needs to validate according to its context.

## 4. Basic XSD: element, type, and occurrence

XSD commonly uses the standard namespace `http://www.w3.org/2001/XMLSchema` with the conventional prefix `xs`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:ord="urn:example:orders"
           elementFormDefault="qualified">

    <xs:element name="order">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="quantity" type="xs:positiveInteger"/>
                <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Some important components:

- `xs:schema` is the root of the schema document.
- `targetNamespace` specifies the namespace of global components declared in the schema.
- `xs:element` declares an element.
- `xs:complexType` describes an element that has child structure or attributes.
- `xs:sequence` requires child elements to appear in the declared order.
- `type` references a built-in data type or a type defined by the schema.
- `minOccurs` and `maxOccurs` control how many times an element appears.

If not declared, `minOccurs` and `maxOccurs` default to 1. To allow an optional element, use `minOccurs="0"`. To allow multiple elements, `maxOccurs="unbounded"` can be set.

### 4.1. Simple type and complex type

A simple type describes a value with no child elements, such as a string, number, date, or a type restricted from a base type. A complex type describes an element with child structure, attributes, or mixed content.

```xml
<xs:element name="quantity" type="xs:positiveInteger"/>

<xs:element name="customer">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="name" type="xs:string"/>
            <xs:element name="email" type="xs:string"/>
        </xs:sequence>
        <xs:attribute name="id" type="xs:string" use="required"/>
    </xs:complexType>
</xs:element>
```

Choose types according to data semantics. Use numeric types for quantities, decimal for decimal values, and the corresponding date/time types instead of storing everything as strings and parsing manually in many places.

## 5. Namespaces in schema and XML instances

When a schema has a `targetNamespace`, the XML instance document must use the correct namespace for elements according to the schema rules.

For example, the schema in the previous section declares the namespace `urn:example:orders` and `elementFormDefault="qualified"`. A corresponding XML instance can be:

```xml
<order xmlns="urn:example:orders">
    <orderId>ORD-1001</orderId>
    <quantity>2</quantity>
    <total>149.50</total>
</order>
```

If the root or child elements belong to a different namespace, the validator may report that the declaration cannot be found or the element is invalid.

`elementFormDefault="qualified"` specifies that local element declarations by default require instance elements to belong to the target namespace. The default value of this attribute is `unqualified`, so it is necessary to clearly understand which configuration the schema uses.

An unprefixed attribute by default does not belong to the XML default namespace. `attributeFormDefault` controls the qualification rule for local attribute declarations. Do not infer an attribute's namespace from its parent element's namespace.

When the schema and XML are developed independently, agree on target namespace, element form, and attribute form in the contract. Namespace URIs must match exactly; prefixes may differ.

## 6. Facets: restricting values and data shapes

XSD allows restricting a simple type using facets. Common facets:

| Facet | Role | Example |
| --- | --- | --- |
| `minInclusive` / `maxInclusive` | Inclusive range limits at both ends | Age from 0 to 150 |
| `minExclusive` / `maxExclusive` | Exclusive endpoint limits | Price greater than 0 |
| `minLength` / `maxLength` | Length limits | Code 1–40 characters long |
| `length` | Exact length | Fixed-length code |
| `pattern` | Pattern constraint | Code matching a predefined grammar |
| `enumeration` | Set of allowed values | DRAFT, PAID, CANCELLED |
| `totalDigits` | Maximum number of digits | Decimal number with a digit limit |
| `fractionDigits` | Maximum number of fractional digits | Money with at most two decimal digits |

Example order code type:

```xml
<xs:simpleType name="OrderCode">
    <xs:restriction base="xs:string">
        <xs:minLength value="1"/>
        <xs:maxLength value="40"/>
        <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
</xs:simpleType>
```

Example status type:

```xml
<xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
        <xs:enumeration value="DRAFT"/>
        <xs:enumeration value="PAID"/>
        <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
</xs:simpleType>
```

Patterns in XSD have their own XML Schema regex rules; do not assume they are completely identical to Java Pattern. Expressions should be tested on the target schema processor.

## 7. Relational constraints: unique, key, and keyref

In addition to types and structure, XSD supports constraints between values within a declared scope:

- `xs:unique` requires the values of the selected field set to be unique if present.
- `xs:key` requires the values to exist and be unique.
- `xs:keyref` requires the referencing value to match a declared key or unique constraint.

Example schema with a product list:

```xml
<xs:element name="catalog">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="product" maxOccurs="unbounded">
                <xs:complexType>
                    <xs:attribute name="id" type="xs:ID" use="required"/>
                </xs:complexType>
            </xs:element>
        </xs:sequence>
    </xs:complexType>
    <xs:key name="productKey">
        <xs:selector xpath="product"/>
        <xs:field xpath="@id"/>
    </xs:key>
</xs:element>
```

These constraints are useful for the internal consistency of an XML document. They do not replace foreign keys or transactions in a database, nor do they check the state of data outside the document being validated.

## 8. JAXP validation API in Java

The standard API is located in the `javax.xml.validation` package:

| Class | Responsibility |
| --- | --- |
| `SchemaFactory` | Creates a Schema from an XSD or a set of schema sources |
| `Schema` | Compiled schema that can create multiple Validators |
| `Validator` | Performs validation for a Source |

To create a factory for W3C XML Schema:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
```

The URI `XMLConstants.W3C_XML_SCHEMA_NS_URI` identifies the W3C XML Schema language. Do not pass the application's namespace into this position; this is the URI identifying the schema language.

`SchemaFactory.newInstance(...)` uses the JAXP provider mechanism. If a deployment requires a specific processor, the provider can be configured via the mechanism supported by JAXP, but dependencies and versions should be controlled rather than relying on a random provider on the classpath.

## 9. Compiling XSD into Schema

Example of compiling an XSD file:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

File xsdFile = new File("schemas/order.xsd");

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

StreamSource xsdSource =
        new StreamSource(xsdFile);

xsdSource.setSystemId(xsdFile.toURI().toString());

Schema schema = factory.newSchema(xsdSource);
```

`newSchema(Source)` reads and compiles the schema. After compiling successfully, the application can create a Validator from the Schema to validate multiple documents.

Setting the system ID for the schema source is important when the XSD uses relative URIs in `xs:include` or `xs:import`. The base URI allows the processor to determine relative locations. In production, use only trusted schema sources and control referenced dependencies.

Do not recompile the same schema for every request if the schema does not change. You can compile at startup, verify successful configuration, and then reuse the Schema.

## 10. Performing validation with Validator

After obtaining a Schema, create a Validator and pass in the XML:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Validator;

File xmlFile = new File("messages/order.xml");

Validator validator = schema.newValidator();
validator.validate(new StreamSource(xmlFile));
```

If validation completes without throwing an exception, the document has passed the applied XSD constraints. If the XML has syntax errors, an I/O read error, or does not conform to the schema, validation will fail via the appropriate exception.

An example using a stream and closing resources compatible with Java syntax prior to try-with-resources:

```java
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.IOException;
import javax.xml.transform.stream.StreamSource;

InputStream xmlInput = new FileInputStream(xmlFile);
try {
    StreamSource xmlSource = new StreamSource(xmlInput);
    xmlSource.setSystemId(xmlFile.toURI().toString());

    Validator validator = schema.newValidator();
    validator.validate(xmlSource);
} finally {
    try {
        xmlInput.close();
    } catch (IOException closeError) {
        // Ghi nhận lỗi đóng stream theo logging policy của ứng dụng.
    }
}
```

In modern production code, try-with-resources can be used to manage streams clearly. The example above keeps syntax close to the Java 5 baseline to highlight resource lifecycle.

## 11. Commonly used Source types

`Validator.validate(Source)` works with the `Source` abstraction. Some common types:

| Source | Use case |
| --- | --- |
| `StreamSource` | Read XML from an InputStream, Reader, or system ID |
| `SAXSource` | Use a configured SAX InputSource/XMLReader |
| `DOMSource` | Validate an already-parsed DOM tree |
| `StAXSource` | Combine with StAX streams in modern JAXP |

Example using DOM:

```java
import javax.xml.transform.dom.DOMSource;

DOMSource source = new DOMSource(document);
Validator validator = schema.newValidator();
validator.validate(source);
```

If the XML has already been parsed into a DOM beforehand, the parser must be securely configured right at the parsing step. Validator cannot undo the fact that a previous parser already loaded an external entity or accessed a disallowed resource.

For large data, stream-based validation can avoid holding the entire DOM in memory. Choose Source according to document size, random-access requirements, and processing architecture.

## 12. Diagnosing errors with SAXParseException and ErrorHandler

When validation fails, the exception usually contains location information in the document. `SAXParseException` provides:

- `getLineNumber()`: line number.
- `getColumnNumber()`: column number.
- `getPublicId()` and `getSystemId()`: source identifiers if available.
- `getMessage()`: error description from the parser/validator.

Errors can be caught to return useful messages:

```java
import org.xml.sax.SAXParseException;
import org.xml.sax.SAXException;

try {
    validator.validate(xmlSource);
} catch (SAXParseException ex) {
    System.err.println(
            "Invalid XML at line " + ex.getLineNumber()
            + ", column " + ex.getColumnNumber()
            + ": " + ex.getMessage());
    throw ex;
} catch (SAXException ex) {
    System.err.println("XML validation failed: " + ex.getMessage());
    throw ex;
}
```

For pipelines that need to collect structured errors, configure an `ErrorHandler`. The following example stops immediately when an error or fatal error occurs:

```java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

validator.setErrorHandler(new ErrorHandler() {
    public void warning(SAXParseException exception)
            throws SAXException {
        // Có thể ghi warning theo chính sách của ứng dụng.
    }

    public void error(SAXParseException exception)
            throws SAXException {
        throw exception;
    }

    public void fatalError(SAXParseException exception)
            throws SAXException {
        throw exception;
    }
});
```

If you want to collect multiple errors in a single validation pass, the ErrorHandler can record errors and continue when the processor allows. It should be clearly designed whether warnings cause validation to fail or are only logged. Do not include the entire XML or sensitive values in error logs.

## 13. Reusing Schema and thread management

`Schema` is a compiled, immutable, and thread-safe object according to the JAXP contract. An application can create one Schema shared across multiple requests.

`Validator` is a mutable and non-thread-safe object; do not reuse it concurrently across multiple requests. Create a new Validator for each validation or each independent task:

```java
Schema schema = loadOrderSchemaOnce();

Validator validator = schema.newValidator();
validator.validate(source);
```

`SchemaFactory` is also not designed to be shared arbitrarily between threads during configuration or compilation. Usually, create the factory during initialization, compile the schema, and keep the created Schema.

Clearly separate lifecycles:

| Object | Strategy |
| --- | --- |
| SchemaFactory | Use during initialization/compilation |
| Schema | Reuse, can be shared across threads |
| Validator | Create separately for each validation; do not share concurrently |
| Source/InputStream | Belongs to a single read/validation, manage lifecycle separately |

## 14. Protecting schemas and XML from external resource access

XML and XSD can reference external resources via DTDs, external entities, `xs:include`, `xs:import`, or schema location hints. If the default resolver is allowed to load arbitrary resources, input can cause the application to access unexpected files or networks.

When processing untrusted data, both stages must be controlled:

1. Compile trusted schemas.
2. Parse and validate XML instances.

On modern JDKs, secure processing can be enabled and external access restricted:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Sau khi compile Schema:
Validator validator = schema.newValidator();
validator.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

An empty string for the external access properties means no external protocols are allowed. This is a strict configuration suitable when schemas are packaged or managed locally and do not need to load arbitrary dependencies.

These properties must be supported by the target JAXP provider. If an important security setting is not recognized or supported by the provider, the application should fail closed and not silently continue validation with a weaker configuration.

### 14.1. Protecting the parser if the application builds a DOM beforehand

If the application parses XML into a DOM first and then uses `DOMSource`, `DocumentBuilderFactory` must be configured separately: enable namespace awareness when needed, enable secure processing, and block external DTD/schema and external entities according to deployment policy.

`setExpandEntityReferences(false)` alone is not sufficient to prevent XXE. Allowing DOCTYPE, external general/parameter entities, and access to external resources must be controlled.

If using `StreamSource` directly with Validator, configure external access on the Validator and test the provider's behavior. If using `SAXSource`, ensure the XMLReader is securely configured; do not let an external parser bypass the defined policy.

## 15. Schema import/include and trusted resolvers

A schema can be split into multiple files via `xs:include` or combine another namespace via `xs:import`. In that case, blocking external schema access needs to be coordinated with a mechanism to provide trusted dependencies.

`LSResourceResolver` allows the application to decide which schema resource is provided when the processor needs to resolve a reference. A secure policy typically:

- Maps known namespace URIs and system IDs to resources packaged within the application.
- Returns content only from a reviewed schema allowlist.
- Rejects or does not resolve unrecognized URIs.
- Does not load arbitrary URLs supplied by untrusted XML instances or XSDs.
- Sets an appropriate system ID for the returned resource so relative references are handled intentionally.

A resolver can be attached during the compilation stage:

```java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setResourceResolver(trustedSchemaResolver);

Schema schema = factory.newSchema(trustedRootSchema);
```

If the validator needs to resolve resources during validation, configure the resolver on the `Validator` itself using `setResourceResolver`. The resolver should look up an internal catalog; do not fall back to the network for unknown identifiers.

Do not trust `xsi:schemaLocation` supplied by the XML sender as a URL to be downloaded. In a data-receiving service, trusted schemas should be selected from the application's configuration or from a registered contract version.

## 16. Managing schema versions and compatibility

A schema is part of the data interface. Changing an XSD can cause old producers to no longer send valid documents or new consumers to reject previous data.

When changing a schema, evaluate:

- Whether adding an optional element is compatible with old consumers.
- Whether adding a required element causes old producers to fail.
- Whether changing the namespace URI creates a new contract.
- Whether narrowing a pattern or enumeration rejects data currently being sent.
- Whether changing a numeric type or limits loses the ability to represent old data.
- Whether changing `xs:sequence` order affects generated documents.

Schemas can be versioned by namespace, resource name, or contract metadata. The versioning approach must be consistent with how producers and consumers select schemas. Avoid modifying schema content at the same URL in a way that leaves running instances unaware of which version they used.

A contract test suite should exist for each XSD version: valid XML must continue to be accepted under its corresponding version; invalid XML must be rejected with understandable diagnostics.

## 17. Limitations of XSD and choosing a schema language

Standard JAXP identifies the W3C XML Schema language via `XMLConstants.W3C_XML_SCHEMA_NS_URI`. XSD 1.0 is the common choice and is supported by the standard processor bundled with modern JDKs.

XSD 1.1 adds several capabilities such as XPath-based assertions, but it should not be assumed that the default JAXP provider in every JDK supports XSD 1.1. If a contract requires 1.1 features, choose a schema processor with explicit support, check license/version, and test with the exact deployment runtime.

Do not use XSD to replace business rules that depend on the database, access permissions, system state, or external services. Those rules belong to the application/domain layer after the data has passed structural validation.

## 18. Testing validation

A good test suite includes both valid XML and XML that fails each group of constraints.

Example validation helper:

```java
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;
import java.io.StringReader;

public static boolean isValid(Schema schema, String xml) {
    Validator validator = schema.newValidator();
    try {
        validator.validate(
                new StreamSource(new StringReader(xml)));
        return true;
    } catch (Exception ex) {
        return false;
    }
}
```

The helper snippet illustrates the idea; production tests should catch the expected specific exceptions, record validation errors, and not swallow configuration errors or programming errors as an "invalid XML" result.

Test groups should include:

- Well-formed XML conforming to the schema.
- XML with syntax errors.
- Missing required element or wrong `xs:sequence` order.
- Wrong data type or wrong facet.
- Mismatched namespace URI.
- Missing required attribute.
- Duplicate `xs:unique`/`xs:key` value or unmatched `xs:keyref` reference.
- Schema import/include outside the allowlist.
- XML containing DOCTYPE or external entities.
- Documents that are too large or nested too deeply according to system limits.
- Multiple concurrent validation requests sharing a Schema but using separate Validators.

Do not just assert that an exception occurred. When appropriate, check the error type, line/column location, and that the application does not access the network/files outside policy.

## 19. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Parsing XML only without validating XSD | Wrong structure still gets processed | Use Schema and Validator |
| Confusing well-formed with valid | Contract errors get skipped | Separate parser check, schema validation, and business validation |
| Using `DocumentBuilderFactory.setValidating(true)` as modern XSD configuration | Confusing validating parser/DTD mechanism with XSD API | Use `SchemaFactory` and `Validator` |
| Inconsistent targetNamespace | Elements are not recognized | Match namespace URI and form of schema/instance |
| Not setting systemId for a schema with relative include/import | Cannot resolve dependencies | Set systemId and use a trusted resolver |
| Compiling schema on every request | Wastes CPU and increases latency | Compile at startup, reuse Schema |
| Sharing Validator across multiple threads | Mutable state can conflict | Create a separate Validator each time |
| Trusting schemaLocation sent by client | May load unintended schemas | Select schemas from a trusted registry/configuration |
| Allowing arbitrary external DTD/schema | XXE, SSRF, or external file read | Secure processing and restrict external access |
| Configuring only Validator while parsing DOM beforehand with an insecure parser | XXE occurs before validation | Harden parser at the DOM parsing step |
| Swallowing all exceptions and returning "invalid" | Hides I/O errors or configuration errors | Distinguish SAXException, IOException, and setup errors |
| Thinking XSD replaces business validation | Dynamic business rules are still missed | Perform domain validation after schema validation |
| Assuming every JDK supports XSD 1.1 | Schema fails to compile on another runtime | Choose a committed provider and test the exact version |

## 20. XML Schema validation implementation checklist

1. Is the XSD managed by version and trusted source?
2. Is XML checked for well-formedness during validation?
3. Does SchemaFactory use the correct W3C XML Schema language URI?
4. Are targetNamespace, elementFormDefault, and attributeFormDefault consistent?
5. Do types, occurrences, and facets reflect the real contract?
6. Is the Schema compiled once and reused?
7. Is a separate Validator created for each validation?
8. Is systemId set for schema sources when relative include/import resolution is needed?
9. Are external DTD and schema access restricted according to policy?
10. Does the schema resolver only provide dependencies in the allowlist?
11. Is the parser hardened if DOM/SAX parsing happens before validation?
12. Does ErrorHandler record locations and classify errors appropriately?
13. Are there limits on XML size, depth, and processing resources?
14. Is business validation performed after schema validation?
15. Do tests cover valid XML, malformed structure, namespaces, facets, key/keyref, and XXE?
16. Are the provider and XSD 1.0/1.1 level verified on the deployment runtime?

## 21. References

- [Java SE 26 API — javax.xml.validation](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/package-summary.html): SchemaFactory, Schema, and Validator.
- [Java SE 26 API — SchemaFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): creating and configuring the schema processor.
- [Java SE 26 API — Validator](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/Validator.html): validating Source, ErrorHandler, ResourceResolver, and external access properties.
- [W3C XML Schema 1.0 Structures](https://www.w3.org/TR/xmlschema-1/): schema structure, elements, complex types, and constraints.
- [W3C XML Schema 1.0 Datatypes](https://www.w3.org/TR/xmlschema-2/): data types and facets.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): protecting parsers when processing untrusted XML.

**Remember:** Well-formed XML is only syntactically correct; valid XML must also conform to the XSD. In Java, use SchemaFactory to compile the schema, reuse Schema, and create a separate Validator for each check. Manage namespaces, diagnose errors, restrict external resources, and continue business validation after the schema is valid.

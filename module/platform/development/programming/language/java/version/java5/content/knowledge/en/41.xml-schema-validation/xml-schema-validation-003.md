# Compiling XSD Documents into Schema Objects

## 1. Why compile XSD?

XML Schema Definition (XSD) describes the structure and valid data rules of an XML document: allowed elements, order and number of occurrences, data types, required attributes, namespaces, restrictions, and extensions.

In Java, JAXP provides a standard API to compile one or more XSD sources into a `Schema` object. This object holds the parsed rule model and can create a `Validator` to validate multiple XML documents.

The workflow has two stages:

1. **Compile schema:** read the XSD, resolve `include`/`import`, verify schema validity, and create a `Schema`.
2. **Validate instance:** use `Schema` to create a `Validator`, then check each XML document against the compiled rules.

Compiling the XSD once and reusing the `Schema` is usually more efficient than recompiling the XSD for every XML. Syntax or reference errors in the XSD belong to the compilation stage; XML content errors that violate the XSD belong to the validation stage.

## 2. Main components of JAXP

| Component | Role |
| --- | --- |
| `SchemaFactory` | Creates a compiler for a schema language, such as W3C XML Schema |
| `Source` | Supplies XSD or XML input, e.g., `StreamSource`, `SAXSource`, `DOMSource` |
| `Schema` | Represents the compiled schema |
| `Validator` | Checks an XML document based on `Schema` |
| `ErrorHandler` | Receives warnings, errors, and fatal errors with error locations |
| `LSResourceResolver` | Controls resolving XSD resources referenced via import/include |

These APIs reside in the `java.xml` module in module-aware JDKs. `SchemaFactory`, `Schema`, and `Validator` are standard JAXP APIs, not tied to a specific vendor's XML library.

## 3. Selecting a schema language

To compile W3C XML Schema, use the constant `XMLConstants.W3C_XML_SCHEMA_NS_URI`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
```

This URI string identifies the schema language that the factory needs to support. Do not pass the XSD file path into `newInstance()`; the file path is supplied afterward via `Source` to `newSchema()`.

JAXP locates the `SchemaFactory` provider via a provider lookup mechanism. In common JDKs, the default provider supports W3C XML Schema 1.0. If the application requires XSD 1.1, a provider supporting XSD 1.1 must be explicitly selected; do not assume every JDK supports it just because the API is JAXP.

## 4. Simple XSD example

Suppose an application receives order documents containing an order number, creation date, and item list. The XSD can define types and constraints as follows:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:ord="urn:example:orders"
           elementFormDefault="qualified">
    <xs:element name="order">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderNumber" type="xs:string"/>
                <xs:element name="createdAt" type="xs:dateTime"/>
                <xs:element name="item" minOccurs="1" maxOccurs="unbounded">
                    <xs:complexType>
                        <xs:sequence>
                            <xs:element name="sku" type="xs:string"/>
                            <xs:element name="quantity" type="xs:positiveInteger"/>
                        </xs:sequence>
                    </xs:complexType>
                </xs:element>
            </xs:sequence>
            <xs:attribute name="source" type="xs:string" use="required"/>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The schema stipulates that `order` has child elements in the exact order, at least one `item`, `quantity` must be a positive integer, and the `source` attribute is required. Because `elementFormDefault="qualified"`, local elements in the instance must belong to the target namespace.

Corresponding valid XML document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:order xmlns:ord="urn:example:orders" source="web">
    <ord:orderNumber>ORD-1001</ord:orderNumber>
    <ord:createdAt>2026-12-05T09:30:00Z</ord:createdAt>
    <ord:item>
        <ord:sku>BK-100</ord:sku>
        <ord:quantity>2</ord:quantity>
    </ord:item>
</ord:order>
```

## 5. Compiling XSD from a file into a Schema

Basic example:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;

File xsdFile = new File("schemas/order.xsd");
StreamSource xsdSource = new StreamSource(xsdFile);
xsdSource.setSystemId(xsdFile.toURI().toString());

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema = factory.newSchema(xsdSource);
```

`newSchema(Source)` reads and compiles the XSD, with parse errors or source-reading errors reported via `SAXException` (often `SAXParseException` with location information). If the schema is invalid or an import/include cannot be resolved, compilation fails.

Setting `systemId` to the absolute URI of the XSD file gives the processor a base URI to resolve relative paths in `xs:include` and `xs:import`. If the source is only a byte stream missing a system ID, relative references may not resolve properly.

There is no need to build a DOM for an XSD just to compile it. `StreamSource` is suitable when the XSD is read from a file or stream; `DOMSource` and `SAXSource` are useful when the application already has a DOM tree or a SAX pipeline.

## 6. Distinguishing schema compilation and XML validation

After obtaining a `Schema`, create a `Validator` to validate documents:

```java
import java.io.File;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;

File xmlFile = new File("input/order.xml");
Validator validator = schema.newValidator();

StreamSource xmlSource = new StreamSource(xmlFile);
xmlSource.setSystemId(xmlFile.toURI().toString());

validator.validate(xmlSource);
```

If `validate()` completes without throwing a validation error, the document satisfies the schema according to the provider and configuration in use. If the XML is missing required elements, has wrong order, wrong types, or wrong namespace, the validator reports an error.

Do not compile the XSD on every `validate()` call. Keep the compiled `Schema` and create a separate `Validator` for each validation pass.

## 7. Schema can be reused

`Schema` is an immutable object designed to be shared across multiple threads. It can be compiled once at application startup or when schema configuration changes:

```java
final class OrderXmlSchemas {
    private final Schema schema;

    OrderXmlSchemas(Schema schema) {
        this.schema = schema;
    }

    Validator newValidator() {
        return schema.newValidator();
    }
}
```

Each validation task creates a separate `Validator`. Distinguish shareability:

| Object | Should it be shared concurrently? | Reason |
| --- | --- | --- |
| `Schema` | Yes | Thread-safe per API contract |
| `Validator` | No | Not thread-safe; holds state, resolver, handler, and configuration of the validation pass |
| `SchemaFactory` | No | Not thread-safe and not reentrant |

Do not store a single `Validator` in a singleton and have multiple requests call `validate()` concurrently. Create a new one per request or manage a separate lifecycle suited to the workload.

## 8. Compiling multiple XSDs and import/include relationships

A schema can be split into multiple files:

- `xs:include` combines schemas with the same target namespace or schemas without a declared target namespace following chameleon include rules.
- `xs:import` references components belonging to a different namespace.

Example:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:common="urn:example:common">
    <xs:import namespace="urn:example:common"
               schemaLocation="common-types.xsd"/>
    <!-- Khai báo phần tử sử dụng kiểu của namespace common -->
</xs:schema>
```

A relative `schemaLocation` is resolved based on the base URI of the schema containing the reference. Therefore, when creating a `StreamSource`, always set a meaningful system ID.

Multiple schema sources can be compiled at once using `newSchema(Source[])` when they are root schemas suited to the same validation set. Do not combine files arbitrarily: target namespaces, include/import, and relationships between global components must be understood.

## 9. Controlling import/include with LSResourceResolver

If an XSD references other schemas, the processor needs to resolve those resources. By default, `schemaLocation` can cause the provider to access external files or URLs. For schemas from untrusted sources, this is an attack surface and can also make build/runtime dependent on the network.

`LSResourceResolver` lets the application control resolution:

```java
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public final class AllowlistedSchemaResolver
        implements LSResourceResolver {

    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {

        // Tra systemId/namespaceURI trong catalog schema tin cậy.
        // Chỉ trả LSInput được tạo từ tài nguyên đã allowlist.
        // Nếu không được phép, fail closed; không trả null để
        // processor tự thử tải tài nguyên không được duyệt.
        return trustedCatalogLookup(namespaceURI, systemId, baseURI);
    }

    private LSInput trustedCatalogLookup(
            String namespaceURI, String systemId, String baseURI) {
        // Phần tra catalog và tạo LSInput phụ thuộc ứng dụng.
        throw new UnsupportedOperationException(
                "Implement with the application's trusted schema catalog");
    }
}
```

The code snippet shows the integration point; `trustedCatalogLookup` must be implemented using a catalog controlled by the application and return an `LSInput` with an appropriate byte stream, encoding, and system ID. Do not take arbitrary URLs from XML and open connections.

Attach the resolver before compiling:

```java
factory.setResourceResolver(new AllowlistedSchemaResolver());
Schema schema = factory.newSchema(xsdSource);
```

The resolver should only serve schemas that are packaged or located in an approved directory/catalog. Reject namespaces, URIs, or paths not in the allowlist.

## 10. Security configuration when compiling XSD

XSD and XML can reference external resources. For untrusted data, enable secure processing and block external access according to policy:

```java
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

`ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` belong to the JAXP security properties available in modern JDKs (JAXP 1.5 / Java 7 and later). Use empty strings to disallow external access protocols via the default mechanism.

If the schema needs to import/include internal resources, configure an allowlist resolver to return trusted sources. Do not widen `ACCESS_EXTERNAL_SCHEMA` to `all` just to make an import work.

Security settings may not be supported by the provider or may be misconfigured. For applications processing untrusted data, do not silently ignore errors when setting features/properties; fail startup or reject processing if the required security policy cannot be achieved.

When validating XML, apply external access restrictions to `Validator` as well:

```java
Validator validator = schema.newValidator();
validator.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

`SchemaFactory` protects the XSD compilation stage; `Validator` protects the XML instance processing stage. Configuring one stage does not replace configuring the other stage.

## 11. Collecting compilation and validation errors

`ErrorHandler` receives three levels:

| Callback | Meaning |
| --- | --- |
| `warning()` | Warning; depending on policy, may be logged and continued |
| `error()` | Recoverable error per SAX; applications usually treat as invalid schema/XML |
| `fatalError()` | Fatal error; the parser cannot safely continue |

A handler can be created to stop immediately when encountering an error/fatal error:

```java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

public final class StrictErrorHandler implements ErrorHandler {
    public void warning(SAXParseException exception)
            throws SAXException {
        // Ghi log warning theo chính sách ứng dụng.
    }

    public void error(SAXParseException exception)
            throws SAXException {
        throw exception;
    }

    public void fatalError(SAXParseException exception)
            throws SAXException {
        throw exception;
    }
}
```

Attach the handler to the factory to receive XSD errors:

```java
factory.setErrorHandler(new StrictErrorHandler());
Schema schema = factory.newSchema(xsdSource);
```

And attach the handler to the validator to receive XML instance errors:

```java
Validator validator = schema.newValidator();
validator.setErrorHandler(new StrictErrorHandler());
validator.validate(xmlSource);
```

`SAXParseException` usually provides `getSystemId()`, `getLineNumber()`, and `getColumnNumber()`. Record this information along with the error type so operators know whether the error lies in the XSD or the input XML.

## 12. Example of compiling and validating with secure configuration

The example below compiles an XSD from a file, configures external access, and then validates an XML file. It assumes the XSD has no external import/include; if it does, add an allowlist resolver before calling `newSchema()`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;

static Schema compileSchema(Path xsdPath)
        throws Exception {
    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setErrorHandler(new StrictErrorHandler());

    StreamSource xsdSource = new StreamSource(xsdPath.toFile());
    xsdSource.setSystemId(xsdPath.toUri().toString());
    return factory.newSchema(xsdSource);
}

static void validateXml(Schema schema, Path xmlPath)
        throws Exception {
    Validator validator = schema.newValidator();
    validator.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    validator.setErrorHandler(new StrictErrorHandler());

    try (InputStream input = Files.newInputStream(xmlPath)) {
        StreamSource xmlSource = new StreamSource(input);
        xmlSource.setSystemId(xmlPath.toUri().toString());
        validator.validate(xmlSource);
    }
}
```

In production code, specific exceptions should be declared instead of `throws Exception`, distinguishing provider configuration errors, file read errors, and validation errors. `Path`/`Files` and try-with-resources are from Java 7; the `SchemaFactory`, `Schema`, and `Validator` classes are standard JAXP APIs from Java 5.

## 13. Usable Source types

`SchemaFactory.newSchema()` and `Validator.validate()` accept implementations of `Source`:

| Source | Suitable case |
| --- | --- |
| `StreamSource` | File, InputStream, or Reader; simple for large files and data streams |
| `SAXSource` | Already have a SAX XMLReader or need to control a SAX pipeline |
| `DOMSource` | Document has already been parsed into a DOM |
| `StAXSource` | Integrate with StAX streams when supported by the provider |

When using streams, manage stream lifecycle clearly. When using a source with relative references, set the system ID/base URI accurately. When using an already-parsed DOM, ensure the prior parser was configured securely and namespace-aware if the application needs to work with namespaces.

## 14. XSD 1.0 and XSD 1.1

W3C XML Schema 1.0 is widely supported by common JAXP providers. XSD 1.1 adds capabilities such as assertions and conditional type assignment, but not every default provider supports them.

If an XSD uses 1.1 features:

- Choose a provider that advertises XSD 1.1 support.
- Check the provider/version in the deployment environment.
- Run tests with real schemas and valid/invalid instances.
- Do not silently downgrade the schema to 1.0 or ignore assertions.
- Place the provider and version under controlled dependency/runtime management.

Do not conclude a schema is valid just because `SchemaFactory.newInstance()` creates a factory. Language and feature support are only confirmed when compiling an actual schema.

## 15. Performance and lifecycle management

A common deployment model:

1. Load and compile XSD at startup or when the schema version changes.
2. Store `Schema` by schema version or document type.
3. For each request/job, create a new `Validator`.
4. Attach the appropriate `ErrorHandler`/resolver for the validation pass.
5. Validate the stream and close input resources.

Do not recompile the XSD for every XML. Compilation is usually more expensive than creating a validator from an existing `Schema`.

If there are multiple schema versions, cache by a clear configuration key (for example, schema ID + version + digest of the trusted source). When the schema changes, create a new `Schema` and swap the reference using a safe mechanism; do not mutate a `Schema` object currently in use.

For very large XMLs, consider `StreamSource` or a SAX pipeline instead of parsing everything into a DOM if business logic does not need random access. Measure memory and time with representative data before choosing a pipeline.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `newInstance()` with a file path instead of a language URI | Cannot select schema language | Use `XMLConstants.W3C_XML_SCHEMA_NS_URI` |
| Confusing XSD compilation with XML validation | Hard to identify the stage causing the error | Separate `newSchema()` and `Validator.validate()` |
| Compiling XSD for every XML | Increases CPU and latency | Reuse `Schema` |
| Sharing a Validator across multiple threads | Race conditions and unstable results | Create a separate Validator for each validation pass |
| Not setting systemId for XSD stream | Relative import/include does not resolve properly | Set an absolute base URI |
| Allowing arbitrary schemaLocation downloads | Can access unintended files/network | Block external access and use an allowlist resolver |
| Hardening only SchemaFactory | XML instances can still trigger external access | Configure Validator separately |
| Resolver returning `null` for untrusted resources | Provider may try default resolution mechanism | Fail closed and only return trusted LSInput |
| Ignoring security property configuration errors | Application runs with weaker policy than expected | Fail startup if provider does not support required policy |
| Not setting an ErrorHandler | Logs lack location or messages are hard to control | Attach handler for both compile and validate |
| Thinking every provider supports XSD 1.1 | Compilation fails or assertions are missing | Explicitly choose and test an XSD 1.1 provider |
| Not closing XML stream | File descriptor leak | Use try-with-resources or close in finally |

## 17. Self-check exercises

### Exercise 1: Two stages

What two tasks do `SchemaFactory.newSchema()` and `Validator.validate()` perform?

**Answer:** `newSchema()` compiles the XSD into a `Schema`; `validate()` checks a specific XML document against the compiled schema.

### Exercise 2: Reuse

Can one `Schema` be shared across multiple concurrent requests?

**Answer:** Yes. `Schema` is thread-safe. Each request should create its own `Validator` because `Validator` is not thread-safe.

### Exercise 3: systemId

Why is it necessary to set the system ID when compiling an XSD from a stream?

**Answer:** The processor uses the base URI to resolve `xs:include` and `xs:import` that have relative paths.

### Exercise 4: Namespace

What is `XMLConstants.W3C_XML_SCHEMA_NS_URI` used for?

**Answer:** To select the W3C XML Schema language when creating a `SchemaFactory`.

### Exercise 5: Resolver

Why should `null` not be returned for a schemaLocation that is not in the allowlist?

**Answer:** `null` may allow the processor to continue with the default resolution mechanism. The resolver should fail closed and only return trusted resources.

### Exercise 6: ErrorHandler

How can you tell which line of XML an error is on?

**Answer:** Catch `SAXParseException` and read `getSystemId()`, `getLineNumber()`, and `getColumnNumber()`.

### Exercise 7: XSD 1.1

Is the default JAXP provider guaranteed to support all XSD 1.1 features?

**Answer:** No. You must choose a provider supporting XSD 1.1 and test real schemas.

### Exercise 8: Security

Is setting `ACCESS_EXTERNAL_SCHEMA` on `SchemaFactory` alone enough for both compile and validate?

**Answer:** No. Configure `Validator` separately to control external access during XML instance processing.

## 18. Reference documentation

- [Java SE 25 API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): creating factories, compiling schemas, resolvers, and error handlers.
- [Java SE 25 API — Schema](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Schema.html): compiled schemas and creating validators.
- [Java SE 25 API — Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html): validating Sources, configuring properties, and error handlers.
- [Java SE 25 API — LSResourceResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/w3c/dom/ls/LSResourceResolver.html): controlling schema resource resolution.
- [Java SE 25 API — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html): schema language URI and JAXP security properties.
- [W3C XML Schema](https://www.w3.org/XML/Schema): XML Schema specifications and versions.

**Remember:** Compile the XSD once into a `Schema`, then create a separate `Validator` for each document. Set the system ID so relative import/include works properly; use `ErrorHandler` to get error locations; control external access and resolvers at both compilation and validation stages. Verify the specific provider if XSD 1.1 is required.

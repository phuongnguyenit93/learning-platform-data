# Designing Tests for Valid, Malformed, and External-Entity XML

XML Schema testing must distinguish three classes of issues: whether the XML document is syntactically valid, whether structure and values satisfy the XSD, and whether schema/document reading accesses external resources according to permitted policy. A test that only checks "validate does not throw an exception" often misses important bugs such as wrong namespaces, wrong element order, invalid data types, missing `xs:include`, or XML attempting to fetch an external DTD.

In modern Java, JAXP provides `SchemaFactory`, `Schema`, `Validator`, and SAX APIs to compile XSDs, validate XML, and control how parsers access resources. A good test suite needs valid data, invalid data per rule, permitted auxiliary resources, rejected resources, and verification that no unexpected outbound connections occur.

This lesson belongs to the **XML Schema Validation** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations that remain practical in modern Java; this lesson focuses on designing repeatable tests, controlling namespaces and external resources, collecting diagnostics, and protecting applications when processing untrusted XML.

## 1. Three classes to test separately

An XML/XSD test suite should classify outcomes into three classes:

| Class | Question | Error examples |
| --- | --- | --- |
| Well-formed XML | Can the parser read the XML syntax? | Unclosed tag, duplicate attribute, invalid character |
| XSD validity | Does the document conform to the chosen schema? | Missing required element, wrong order, wrong type, or wrong namespace |
| Resource/security policy | Do the parser and schema loader access only permitted resources? | Loading DTD from external URL, including schema from untrusted location |

Malformed XML is not well-formed yet schema-invalid XML. Both cases often lead to `SAXException`, but must be distinguished in tests and reports to know whether the error belongs to the parser or the validator.

## 2. XSD processing flow in Java

The workflow typically consists of:

1. Load the root XSD and dependent schemas.
2. Use `SchemaFactory` to compile into a `Schema`.
3. Create a `Validator` from `Schema`.
4. Load the XML document via `Source`.
5. Call `Validator.validate(source)`.
6. Collect errors, warnings, and location information if needed.

`Schema` is a compiled object that can be reused. `Validator` holds state for a single validation pass and should not be shared concurrently across multiple threads; create a new validator for each check or manage a pool with explicit reset.

`SchemaFactory`, `Schema`, and `Validator` belong to JAXP 1.3, introduced in Java 5. This is a foundation suited to the module's topic and still used in modern Java.

## 3. Small XSD example for a test dataset

Suppose an application receives an order having an ID, customer, and list of items:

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
        <xs:element name="customer" type="xs:string"/>
        <xs:element name="items">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="item" minOccurs="1" maxOccurs="unbounded">
                <xs:complexType>
                  <xs:sequence>
                    <xs:element name="sku" type="xs:string"/>
                    <xs:element name="quantity" type="xs:positiveInteger"/>
                  </xs:sequence>
                </xs:complexType>
              </xs:element>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
      <xs:attribute name="currency" type="xs:string" use="required"/>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The schema uses namespace `urn:example:orders`, requires order `orderId`, `customer`, `items`, at least one `item`, `quantity` as a positive integer, and a required `currency` attribute.

## 4. Valid XML document

A valid document must declare the right namespace and follow element order:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:orders" currency="VND">
  <orderId>ORD-1001</orderId>
  <customer>Nguyen Van A</customer>
  <items>
    <item>
      <sku>SKU-01</sku>
      <quantity>2</quantity>
    </item>
  </items>
</order>
```

This is the basic positive fixture. Add boundary valid fixtures: multiple items, empty strings if allowed by schema, Unicode values, maximum numeric values in the business domain, and optional attributes.

## 5. Example compiling Schema with SchemaFactory

`SchemaFactory` creates a schema for the XSD language:

```java
SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

StreamSource xsdSource = new StreamSource(xsdInputStream);
xsdSource.setSystemId(xsdSystemId);
Schema schema = factory.newSchema(xsdSource);
```

`XMLConstants.W3C_XML_SCHEMA_NS_URI` selects XML Schema 1.0 per the JAXP provider. If the application needs XSD 1.1 features, select a provider with explicit support; do not assume every default JAXP provider supports XSD 1.1.

Set system ID/base URI on the root XSD so relative references in `xs:include` or `xs:import` have a deterministic resolution basis. In tests, prefer base URIs belonging to internal fixtures or a resolver catalog instead of arbitrary URLs.

Compile the schema once at initialization or under a cache with explicit keys, then reuse `Schema`. When the XSD or dependent schemas change, recreate `Schema` to avoid using stale compiled versions.

## 6. Validating an XML document

From `Schema`, create a `Validator` and validate an XML source:

```java
static void validate(Schema schema, String xml) throws SAXException, IOException {
    Validator validator = schema.newValidator();
    validator.validate(new StreamSource(new StringReader(xml)));
}
```

If XML is valid, the method completes normally. If XML is not well-formed or fails the XSD, validator usually throws `SAXException`. In tests, do not catch exceptions and ignore them; explicitly assert which fixtures must succeed and which fixtures must fail.

This helper illustrates the basic flow. With untrusted XML or XML capable of referencing external DTDs/schemas, security configurations must be applied to both schema compilation and XML parsing as shown in later sections.

## 7. Positive test: valid XML must be accepted

A positive test should verify that a valid document is accepted:

```java
@Test
void acceptsValidOrder() throws Exception {
    String xml = """
        <order xmlns="urn:example:orders" currency="VND">
          <orderId>ORD-1001</orderId>
          <customer>Nguyen Van A</customer>
          <items>
            <item><sku>SKU-01</sku><quantity>2</quantity></item>
          </items>
        </order>
        """;

    assertDoesNotThrow(() -> validate(schema, xml));
}
```

Text blocks have existed since Java 15. If the project uses a lower source level, use concatenated `String` lines or XML fixtures in test resources. Test content does not depend on text block syntax.

`assertDoesNotThrow` is a JUnit Jupiter (JUnit 5) assertion; with other test frameworks, use an equivalent assertion.

Positive tests must prove the schema permits valid data, not just that the validator initializes. Create multiple valid fixtures representing optional branches and cardinalities of the XSD.

## 8. Malformed XML test: invalid syntax

Example missing a closing tag:

```xml
<order xmlns="urn:example:orders" currency="VND">
  <orderId>ORD-1001</orderId>
  <customer>Nguyen Van A</customer>
```

This is non-well-formed XML. The parser cannot construct a complete document structure, so the test should assert a parse error. Do not label this error as an "XSD violation", because the validator never received a valid XML tree to check schema constraints fully.

## 9. Schema-invalid test: missing required element

The document below is well-formed yet missing `customer`:

```xml
<order xmlns="urn:example:orders" currency="VND">
  <orderId>ORD-1001</orderId>
  <items>
    <item><sku>SKU-01</sku><quantity>2</quantity></item>
  </items>
</order>
```

This is a negative fixture for cardinality/required elements. The test needs to verify the validator reports a schema error, and diagnostics can indicate the missing element or content location failing the sequence.

## 10. Wrong element order test

With `xs:sequence`, element order matters. A document containing all fields yet with swapped positions:

```xml
<order xmlns="urn:example:orders" currency="VND">
  <customer>Nguyen Van A</customer>
  <orderId>ORD-1001</orderId>
  <items>
    <item><sku>SKU-01</sku><quantity>2</quantity></item>
  </items>
</order>
```

The document is well-formed yet violates the sequence. Test this case separately to catch mapping bugs or ordering changes when serializers produce XML.

## 11. Wrong data type and facet tests

`quantity` has type `xs:positiveInteger`. Fixtures to test:

| Value | Expectation |
| --- | --- |
| `1` | Valid |
| `25` | Valid |
| `0` | Invalid |
| `-1` | Invalid |
| `two` | Invalid |
| `1.5` | Invalid |

Beyond data types, XSD can apply `minLength`, `maxLength`, `pattern`, `enumeration`, `minInclusive`, `maxInclusive`, `totalDigits`, and `fractionDigits`. Each important facet should have valid tests, exact-boundary tests, and out-of-bounds tests.

## 12. Namespace and qualified element tests

Namespace is part of an element's expanded name. Two elements with the same local name yet different namespaces are not the same element to XSD.

Fixtures should include:

- Correct namespace `urn:example:orders`.
- No namespace when schema requires a target namespace.
- Wrong namespace yet same local name.
- Different namespace prefix with same URI (must be accepted).
- Default namespace and explicit prefix both pointing to the valid URI.

Do not test namespaces by comparing prefixes as strings. Prefixes are only aliases; the namespace URI determines element/attribute identity.

## 13. Required, optional, and default attribute tests

A schema may require the `currency` attribute, allow optional attributes, or supply `default`/`fixed`. Design tests for:

- Missing `use="required"` attribute.
- Attribute value of wrong type.
- Value outside `enumeration`.
- Omitted optional attribute.
- Value differing from `fixed`.
- Value defaulted by the schema per exact validator semantics.

Note: validator applying default/fixed to validation information does not mean every input `Source` is re-serialized with added attributes or elements. If the application needs augmented XML, check the specific API/schema processing instead of assuming `validate()` mutates the original text.

## 14. Cardinality and empty content tests

`minOccurs` and `maxOccurs` constraints need tests right at boundaries:

| Constraint | Recommended tests |
| --- | --- |
| `minOccurs="0"` | Absent element and one element |
| `minOccurs="1"` | Missing element and exactly one element |
| `maxOccurs="1"` | One element and two elements |
| `maxOccurs="unbounded"` | One, many, and a large count within test limits |

Distinguish an absent element, an element present yet empty, and an element containing whitespace. These states can differ by XSD type, `nillable`, `minLength`, and facets.

## 15. Schemas with xs:include and xs:import

An XSD can be split across multiple files:

- `xs:include` brings in schemas with the same target namespace or schemas without a declared target namespace under chameleon include rules.
- `xs:import` references schemas from another namespace.

Schema compilation tests need:

1. Root schema with all valid includes/imports.
2. Missing include file.
3. Mismatched import namespace.
4. Syntactically invalid dependent schema.
5. Circular references or unexpected dependency chains.
6. Dependent resources mapped properly by the resolver.

Do not test only XML instances. If a schema fails to compile due to dependencies, tests must classify the error at the `SchemaFactory.newSchema()` stage instead of misreporting it as an invalid XML instance.

## 16. Distinguishing schema resources and XML instance resources

There are two moments when resources can be accessed:

| Moment | Resources that can be referenced |
| --- | --- |
| XSD compilation | `xs:include`, `xs:import`, `xs:redefine`, schema locations in XSD |
| XML parse/validate | External DTD, external entities, XInclude, and hints like `xsi:schemaLocation` depending on config/provider |

Security policies must apply to both stages. Blocking external DTDs when parsing instances does not automatically prove the schema compiler does not load XSDs from external URLs.

## 17. Disabling external access by default

For untrusted XML/XSD, enable secure processing and restrict external access. Example schema factory configuration:

```java
SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

An empty string means no external protocols are permitted via JAXP's external resource access mechanism. If the application needs dependent schemas, supply them via a controlled resolver instead of widening access to all URLs or all files.

Security properties may not be supported identically across providers. If required policy cannot be configured, fail closed or choose a supporting provider; do not silently ignore configuration errors.

`XMLConstants.ACCESS_EXTERNAL_DTD` and `XMLConstants.ACCESS_EXTERNAL_SCHEMA` are JAXP external-access properties added in Java 7. Therefore, security examples using these properties require a modern runtime; if supporting older runtimes, a parser/provider with equivalent protective settings is required and must be explicitly tested.

## 18. Configuring SAX parser for untrusted XML

If wanting explicit control over the parser reading XML instances, create an `XMLReader` and pass it into `SAXSource`:

```java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
parserFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
parserFactory.setXIncludeAware(false);

XMLReader reader = parserFactory.newSAXParser().getXMLReader();
reader.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
reader.setFeature("http://xml.org/sax/features/external-general-entities", false);
reader.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new SAXSource(reader, new InputSource(xmlInputStream)));
```

This is defense-in-depth configuration: enabling secure processing, disallowing DOCTYPE, disabling external general/parameter entities, disabling XInclude, and restricting external access on both parser and validator. Some feature URIs may depend on the parser provider; applications must confirm configuration is accepted at startup and fail closed if required policy cannot be set.

If business logic needs internal DTDs or XInclude, do not re-enable them broadly. Define the exact resource types needed, use an allowlist resolver/catalog, and test behavior on the actual provider.

## 19. Testing XXE and external DTDs

XML can declare external entities pointing to files or network endpoints. If the parser automatically resolves entities, local data or internal services can be read unintentionally.

Example test payload:

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY external SYSTEM "file:///path-that-must-not-be-read">
]>
<order xmlns="urn:example:orders" currency="VND">
  <orderId>&external;</orderId>
  <customer>Test</customer>
  <items><item><sku>A</sku><quantity>1</quantity></item></items>
</order>
```

In tests, use a harmless test-controlled canary resource instead of sensitive files. The expectation is that the parser rejects DOCTYPE or rejects external entities; the test must not read the canary content. For external DTDs over HTTP, use a test-local HTTP server to count requests and verify the parser sends zero requests when policy blocks it.

Do not use real service addresses or sensitive data to test XXE. The goal is confirming no unexpected access occurs, not attempting to read system resources.

## 20. Testing external schemas and schemaLocation

External resources do not appear only in DTDs. XSDs can reference other schemas via `xs:include` or `xs:import`; XML instances can also contain `xsi:schemaLocation`.

Design dedicated tests for:

- XSD including a schema from an external URL.
- XSD importing a namespace with an external schemaLocation.
- Dependent schema supplied via allowlist resolver.
- Dependent schema not in the allowlist.
- XML instance declaring `xsi:schemaLocation` pointing to a disallowed host.
- XML instance having `DOCTYPE` and external entities.

For a precompiled schema passed directly to `Validator`, tests confirm the validator uses the supplied schema and does not auto-fetch external schemas from instance hints. Exact behavior needs verification with the deployed JAXP provider; keep `ACCESS_EXTERNAL_SCHEMA` restricted to guard secondary access paths.

## 21. Resolver and XML Catalog for valid dependent schemas

There are cases where an application needs `xs:include`/`xs:import` yet does not want to allow arbitrary URL access. Then use `LSResourceResolver` or XML Catalog to map known system IDs/namespaces to controlled internal resources.

The resolver should:

1. Accept only namespaces and system IDs declared in the allowlist.
2. Return schema content from classpath, trusted config directory, or internal catalog.
3. Reject unknown references.
4. Never fall back to arbitrary network downloads.
5. Record resolved resource IDs so tests can inspect them.

Attach the resolver at the schema compilation step:

```java
RecordingResolver resolver = new RecordingResolver();
factory.setResourceResolver(resolver);
Schema schema = factory.newSchema(xsdSource);
```

The resolver is invoked when the schema compiler needs to handle dependencies. If the schema references no auxiliary resources, the resolver might not be called.

Important note: with `LSResourceResolver`, returning `null` usually tells the parser to continue with the default resolution mechanism. If the goal is to deny unknown resources, do not return `null` hoping the parser rejects it; use a resolver/catalog with controlled fallback behavior verified by tests.

The standard XML Catalog API `javax.xml.catalog` has existed since Java 9. With other runtimes or providers, a compatible resolver can be used while maintaining the same allowlist principles and rejecting unexpected fallbacks.

## 22. Verifying resolvers with tests

A test resolver can record every resource request to confirm the right dependent schemas are used:

```java
final class RecordingResolver implements LSResourceResolver {
    private final List<String> requested = new ArrayList<>();

    @Override
    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {
        requested.add(namespaceURI + "|" + systemId);
        return resolveFromAllowlist(namespaceURI, systemId);
    }

    List<String> requestedResources() {
        return new ArrayList<>(requested);
    }
}
```

`resolveFromAllowlist()` here represents an internal helper returning `LSInput` from packaged schemas. In tests, assert that requested resources are in the expected list and unpermitted resources cause schema compilation to fail. Do not implement production resolvers by opening arbitrary URLs from `systemId`.

## 23. Collecting errors and line/column locations

Default error messages can differ by provider, version, or locale. If tests need clear error classification, attach an `ErrorHandler` to collect `SAXParseException` instances:

```java
List<SAXParseException> errors = new ArrayList<>();
validator.setErrorHandler(new ErrorHandler() {
    @Override
    public void warning(SAXParseException e) {
        // Ghi warning nếu bài toán cần theo dõi.
    }

    @Override
    public void error(SAXParseException e) {
        errors.add(e);
    }

    @Override
    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
});

validator.validate(source);
assertFalse(errors.isEmpty());
```

`SAXParseException` provides line number, column number, public ID, and system ID. Use these fields to build structured diagnostics. Avoid asserting verbatim error message wording because text often depends on provider and language.

If `ErrorHandler.error()` does not throw an exception, the validator can continue collecting multiple errors. For fatal errors, it is usually best to rethrow to stop parsing because the document can no longer be processed safely.

## 24. Separating schema compile errors from instance validation errors

Schema compilation and instance validation are two independent stages:

| Stage | Input | Expected error |
| --- | --- | --- |
| `SchemaFactory.newSchema()` | Malformed XSD or unresolved dependency | Schema compilation error |
| `Validator.validate()` | Malformed XML | XML parsing error |
| `Validator.validate()` | Well-formed XML violating XSD | Schema validation error |
| Resolver | system ID outside allowlist | Resource resolution rejection |

Organizing tests by stage keeps errors from collapsing into one generic exception. For example, an XSD missing an include must fail when creating `Schema`, before any XML instance is validated.

## 25. Suggested test matrix

A test suite can use the following matrix as a checklist:

| Group | Fixture | Expectation |
| --- | --- | --- |
| Positive | XML with valid structure, namespace, and types | Accepted |
| Positive boundary | Cardinality/facets at valid boundaries | Accepted |
| Malformed | Missing closing tag, XML syntax error | Parse failure |
| Required | Missing required element/attribute | Validation failure |
| Sequence | Elements in wrong order | Validation failure |
| Type | Negative number, letters in positiveInteger | Validation failure |
| Namespace | Wrong URI or missing namespace | Validation failure |
| Cardinality | Too few/too many elements | Validation failure |
| Facet | Wrong pattern, enumeration, length, or range | Validation failure |
| Schema dependency | Valid include/import from catalog | Compiles successfully |
| Schema dependency | Disallowed include/import | Compile failure, no external fetch |
| XXE/DTD | DOCTYPE or external entity | Rejected per policy |
| External hint | `xsi:schemaLocation` outside allowlist | No external access |
| Resolver | Valid resource and invalid resource | Resolve properly / deny |
| Diagnostics | Invalid XML with line/column | Diagnostic has location |

Not every application needs all rows in the table. Choose tests according to the XSD, input XML types, resource policy, and actual application risks.

## 26. Testing stability and network independence

Schema tests should not depend on the public Internet. If XSDs or fixtures reference public URLs, tests can fail due to DNS, proxies, firewalls, or remote content changing.

For repeatable tests:

- Package XSDs and permitted dependencies in test resources.
- Use catalogs or resolvers mapping logical identifiers to fixed fixtures.
- Use test-managed loopback servers to observe blocked requests.
- Set timeouts on tests involving local network components.
- Explicitly document which resources are permitted to be accessed.
- Run tests in an environment without external network access when appropriate.

A test passing with no Internet is useful evidence that schema compilation and validation do not accidentally depend on external services.

## 27. Schema reuse and multithreaded safety

`Schema` is a compiled object designed for reuse. `Validator` is neither thread-safe nor reentrant; do not share the same validator across multiple concurrent requests.

```java
final class OrderXmlValidator {
    private final Schema schema;

    OrderXmlValidator(Schema schema) {
        this.schema = schema;
    }

    void validate(String xml) throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(new StreamSource(new StringReader(xml)));
    }
}
```

Each invocation creates a separate validator, so requests do not overwrite each other's error handler or resolver state. If using a custom resolver, attach the corresponding resolver to the factory when compiling the schema; if the resolver has per-request state, separately design its scope and thread-safety.

## 28. Security configuration tests must fail closed

Do not write security configuration helpers that catch exceptions and ignore them:

```java
try {
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
} catch (SAXNotRecognizedException | SAXNotSupportedException ignored) {
    // Không làm như vậy.
}
```

If a required property is unrecognized or unsupported, tests must fail and the application should not proceed to process untrusted XML as though it were safe. Record the provider, property/feature, and reason configuration failed for investigation.

Vendor-specific features also need testing against the real provider. Do not assume one parser's feature URI is supported by every other parser.

## 29. Testing XSD changes and regressions

When an XSD changes, do not rerun only one positive fixture. A small change to `minOccurs`, namespace, type, or facet can accidentally reject old valid data or accept invalid data.

A regression suite should retain:

- Positive fixtures representing anonymized production data.
- Negative fixtures for each important constraint.
- Boundary fixtures for min/max, length, range, and enumeration.
- Fixtures with different namespace prefixes yet valid URIs.
- Fixtures for include/import and catalogs.
- Attack fixtures for DTD/entity/schema location.
- Snapshots or structured assertions for important diagnostics.

When the schema version changes, document which tests changed expectations and the business reason. Do not update fixtures just to make tests pass without confirming the new XML contract.

## 30. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Merging malformed XML and schema-invalid | Hard to identify the layer causing the error | Separate parse and validation tests |
| Testing only one valid XML | Misses sequence, namespace, facet, and cardinality | Use a positive/negative matrix |
| Comparing prefixes instead of namespace URIs | Rejects valid XML with different prefixes | Compare expanded names |
| Locking external access only on Validator | SchemaFactory can still fetch external dependencies | Lock both schema compilation and instance parsing |
| Resolver returning null for unknown resources | Parser may fall back to default access | Reject unknown resources and test |
| Catching security config exceptions and ignoring them | Application runs with weaker policy than expected | Fail closed |
| Using public URLs in tests | Tests depend on network and remote content | Use fixtures/catalogs/loopback servers |
| Asserting verbatim error message text | Tests are brittle across providers/locales | Assert error type and structured location |
| Sharing Validator across multiple threads | Race conditions and nondeterministic results | Create a new Validator for each check |
| Assuming validate() mutates input XML | Application reads unaugmented data unexpectedly | Check semantics of Source/Result/API |

## 31. Practice exercises

### Exercise 1: Error classification

An XML document is missing a closing tag. Is this a well-formedness error or an XSD error?

**Answer:** XML syntax error. The parser cannot create a well-formed document to validate the schema completely.

### Exercise 2: Missing required element

XML has valid syntax yet is missing `customer` per `xs:sequence`.

**Answer:** Well-formed yet schema-invalid XML.

### Exercise 3: Namespace prefix

Two documents use prefixes `ord` and `o`, yet both map to the same URI `urn:example:orders`.

**Answer:** Both use the same namespace; different prefixes do not change element identity.

### Exercise 4: External schema

An XSD imports a schema via a URL not in the allowlist.

**Answer:** Schema compilation must reject the resource; tests verify the resolver does not fall back to the network.

### Exercise 5: Multithreaded Validator

A singleton stores a `Validator` and shares it across multiple requests.

**Answer:** Unsafe because Validator is not thread-safe. Keep a shared Schema and create a new Validator for each check.

### Exercise 6: Security test

The `ACCESS_EXTERNAL_DTD` property is unsupported by the parser provider.

**Answer:** If that property belongs to mandatory policy, initialization/tests must fail or switch to a provider meeting the requirement; do not ignore the exception.

## 32. Rules for modern Java

1. Separate testing for well-formed XML, XSD validity, and resource/security policy.
2. Compile schemas separately, validate instances separately, and classify errors by stage.
3. Use positive fixtures, negative fixtures, and exact-boundary tests for each XSD constraint.
4. Check namespaces by URI, not by prefix.
5. Test `xs:include`, `xs:import`, external DTDs, entities, and `xsi:schemaLocation` according to resource policy.
6. Enable secure processing and restrict `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` on relevant components.
7. Use an allowlist resolver or XML Catalog for necessary dependent schemas; reject unknown resources.
8. Do not let resolvers fall back by default to external networks when resources are disallowed.
9. Check line/column and error types instead of relying on full provider messages.
10. Use reusable Schema, create a new Validator for each check.
11. Make tests network-independent and verify zero unexpected requests.
12. When XSD changes, run regression suites and verify data contract changes.

Good XML Schema test design must prove that valid data is accepted, invalid data is rejected, and processing accesses only permitted resources. Combining per-constraint XSD tests, secure JAXP configuration, allowlist resolvers, and network-independent fixtures helps Java applications control both validity and risks when receiving XML from other systems.

## API References

- [SchemaFactory — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Validator — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html)
- [XMLConstants — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html)
- [LSResourceResolver — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/w3c/dom/ls/LSResourceResolver.html)
- [XML Catalog API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/catalog/package-summary.html)

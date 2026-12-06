# Validating and Querying XML Safely with XPath and Schema

## 1. Capstone Objectives

A Java application commonly receives XML from configuration files, integration systems, message brokers, or external services. Before using the data, the application needs to verify whether the document matches expected structure, data types, and required business rules. XPath queries nodes inside XML; XML Schema (XSD) describes structure and data constraints.

Neither API makes XML safe by itself. A parser can still be exploited via external entities, DTDs, XInclude, entity expansion, or unintended resource access. XPath can be vulnerable to injection if user input is concatenated directly into expressions. Schemas can also fetch external resources if the application permits uncontrolled imports/includes.

The capstone builds a pipeline applicable in modern Java:

1. Load trusted XSDs from the application or an audited schema repository.
2. Compile schemas with external resource access restricted.
3. Create a namespace-aware parser with protections against XML external entities enabled.
4. Parse and validate XML against the chosen schema.
5. Run XPath only after validation succeeds.
6. Use a namespace context and XPath variables for safe querying.
7. Handle errors, bound input sizes, and test attack scenarios.

The JAXP APIs for Schema and XPath have existed since Java 5 and remain the standard foundation in modern JDKs. The external-access blocking properties in the examples require JDK 7 or newer; the module system applies from JDK 9. XML-provider-dependent features are marked separately.

## 2. Roles of Parser, Schema, and XPath

Three components address different layers of concern:

| Component | Responsibility | Does Not Replace |
| --- | --- | --- |
| XML parser | Reads bytes/characters and builds XML structure | Does not decide whether data is valid business-wise |
| XML Schema | Validates elements, attributes, namespaces, types, and constraints | Does not verify access rights or all business rules |
| XPath | Selects nodes or values from parsed XML | Not a validation or sanitization mechanism |

The parser determines how XML is interpreted. The schema confirms the document matches the structural contract. XPath locates the data portions the application needs. The proper order is: configure a safe parser, validate against a trusted schema, and then query.

Never use XPath as a substitute for validation. A query returning a node does not prove the entire document is valid. Likewise, an XSD-valid document can still contain values disallowed by business policy, such as a non-existent customer code or a total exceeding limits.

## 3. Risks When Processing Untrusted XML

XML supports many referencing and expansion features. If a parser is allowed to access external resources or expand entities without limits, input data can cause:

- XXE (XML External Entity): parser reads local files or accesses external URIs via entity declarations.
- SSRF: parser is abused to issue requests to internal addresses or metadata services.
- Entity expansion: nested entity definitions exhaust CPU and memory, e.g., Billion Laughs.
- XInclude: parser includes external content into the document.
- Uncontrolled schema resolution: importing/including schemas from untrusted files or networks.
- Resource exhaustion: oversized, overly deep, or node/attribute-bloated XML.
- XPath injection: input alters the meaning of XPath expressions.

Never assume XML from partners is completely trustworthy. A transport-valid message can still carry malicious XML. Every XML source outside trust boundaries requires parser policies and resource bounds.

## 4. JAXP APIs Still Applicable in Modern Java

Commonly used standard APIs:

- `DocumentBuilderFactory` and `DocumentBuilder`: configure DOM parser and build node trees.
- `SchemaFactory` and `Schema`: compile and retain audited schemas.
- `Validator`: validate a Source against a Schema.
- `XPathFactory`, `XPath`, and `XPathExpression`: compile and evaluate XPath.
- `NamespaceContext`: map prefixes in XPath expressions to namespace URIs.
- `XPathVariableResolver`: supply variable values to XPath expressions.
- `XMLConstants`: standard URIs and properties for XML/JAXP.

Packages like `javax.xml.parsers`, `javax.xml.validation`, and `javax.xml.xpath` are Java SE APIs. Since JDK 9, they belong to module `java.xml`. There is no need to rely on internal JDK classes or discouraged legacy parser APIs to build this pipeline.

## 5. Selecting Trusted Schemas from Application Configuration

The application should decide which schema to use based on message type or an application-verified contract version. Never let untrusted XML choose arbitrary schema files via `xsi:schemaLocation`.

For example, an order endpoint only uses schemas packaged in the application artifact:

~~~text
schemas/
  order-v1.xsd
  order-v2.xsd
~~~

Schemas can be managed alongside source code or versioned artifacts, reviewed and released through controlled processes. If partners require distinct schemas, map each partner to a schema ID in an allowlist; never concatenate request-supplied filenames or URLs to open arbitrary resources.

When schemas evolve, version contracts, run compatibility tests, and roll out cleanly. Never automatically download new schemas from URLs declared inside incoming XML.

## 6. Example XML and XSD Contract

Suppose a system receives an order list. The XML document uses a default namespace:

~~~xml
<orders xmlns="urn:example:orders">
  <order id="A-100">
    <status>PAID</status>
    <total>125.50</total>
  </order>
  <order id="A-101">
    <status>PENDING</status>
    <total>80.00</total>
  </order>
</orders>
~~~

Corresponding XSD 1.0 schema:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:o="urn:example:orders"
           elementFormDefault="qualified">
  <xs:element name="orders">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="order" minOccurs="0" maxOccurs="unbounded">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="status" type="xs:string"/>
              <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
            <xs:attribute name="id" type="xs:string" use="required"/>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

The schema requires root orders in the defined namespace, each order having status and total in sequence, plus a required id attribute. The decimal type allows the parser/validator to verify numeric formatting; rules such as total greater than zero or order ID existence still belong to business validation.

The example omits schemaLocation from the XML. The application selects the trusted XSD from its own configuration.

## 7. Compiling SchemaFactory with External Access Blocked

`SchemaFactory` creates a `Schema` object from an XSD. Schemas should be compiled from trusted sources and reused once created.

The example below uses JAXP external-access properties available since JDK 7:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

public static Schema loadTrustedSchema(InputStream xsd)
        throws Exception {

    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    StreamSource source = new StreamSource(xsd);
    return factory.newSchema(source);
}
~~~

An empty string forbids access via any corresponding external protocol. If the provider does not recognize or support a required property, schema initialization must fail per policy; never catch the exception and proceed with a weaker configuration.

`XMLConstants.FEATURE_SECURE_PROCESSING` is an extra safeguard, not a replacement for blocking external DTD/schema access. JAXP providers can differ; test configuration on the exact target JDK and provider.

## 8. Restricting Schema Imports and Includes

An XSD can use `xs:include` or `xs:import` to reference other schemas. When blocking external schemas via an empty property, external references outside permitted resources are rejected.

If modular schemas are required, use `LSResourceResolver` to map known namespaces/system IDs to audited local resources. The resolver must:

- Accept only namespaces or system IDs present in an allowlist.
- Read resources from the classpath or an audited internal schema store.
- Reject all undeclared URIs.
- Never open URLs provided by XML documents or requests.
- Keep external-access restrictions enabled so the provider never falls back to network/files.

Never grant broad access to the resolver just to make a failing import work. Log the selected schema ID and contract version, never sensitive payload contents.

## 9. Hardening the DOM Parser

Standard JAXP XPath typically evaluates over DOM. Before parsing, configure the factory so the parser is namespace-aware, disables XInclude, and restricts external access:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;

public static DocumentBuilderFactory secureFactory(Schema schema)
        throws Exception {

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);

    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    factory.setSchema(schema);
    factory.setValidating(false);

    return factory;
}
~~~

The `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` attributes in the example require JDK 7+. `setSchema` uses the compiled schema for XSD validation; `setValidating(false)` does not disable this schema validation, since the schema is attached via `setSchema` rather than legacy DTD validation mode.

`setExpandEntityReferences(false)` is not a complete XXE defense. External access and DOCTYPE handling must be configured explicitly. Never ignore errors when a provider does not support a required security setting.

## 10. Rejecting DOCTYPE When DTDs Are Unneeded

If the contract does not use DTDs, the safe policy is usually rejecting DOCTYPE completely. The Xerces feature below was set in `secureFactory` earlier:

~~~java
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true);
~~~

This feature is Xerces/provider-dependent, not a portable constant every XML parser is required to support. Because `secureFactory` treats it as mandatory, an unsupported parser provider causes initialization to fail. If your policy requires rejecting all DOCTYPEs, verify the provider supports this feature in the target environment; otherwise choose a capable provider or configure a tested equivalent.

Never replace this feature by merely disabling external general entities and assuming all DTD risks are gone. Internal entity declarations remain part of DTDs. Secure processing and entity limits are additional defense layers, not substitutes for disallowing DTDs when unneeded.

## 11. Parsing and Validating in the Same Pipeline

Once a trusted Schema is ready, attach it to DocumentBuilderFactory so the parser builds DOM and validates against XSD during parsing:

~~~java
import java.io.InputStream;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import javax.xml.validation.Schema;

public static Document parseValidated(
        InputStream xml, Schema schema) throws Exception {

    DocumentBuilderFactory factory = secureFactory(schema);
    DocumentBuilder builder = factory.newDocumentBuilder();

    builder.setErrorHandler(new ErrorHandler() {
        public void warning(SAXParseException e)
                throws SAXException {
            // Policy này không coi warning là validation failure.
        }

        public void error(SAXParseException e)
                throws SAXException {
            throw e;
        }

        public void fatalError(SAXParseException e)
                throws SAXException {
            throw e;
        }
    });

    return builder.parse(xml);
}
~~~

The example does not treat warnings as validation failures, while validation errors and fatal errors fail parsing. Applications may log warnings in sanitized form or choose stricter policies, yet must stay consistent and never proceed with processing when validation fails.

The InputStream must be managed by the caller and closed in finally. Cap input byte size before parsing; never read arbitrary-sized XML into memory simply because the parser can accept it.

## 12. Setting Limits on Input Data

A hardened parser still needs application-layer resource limits. Important limits include:

- Maximum byte size of a message or file.
- Maximum duration allotted for receiving and parsing data.
- Maximum element depth per contract.
- Reasonable caps on node, attribute, and text sizes.
- Maximum number of orders/records in a document.
- Maximum schema size and permitted schema imports.
- Concurrency caps when parsing large documents.

Byte limits can be enforced at HTTP request, message consumer, or file ingestion boundaries before passing an InputStream to JAXP. Some JDKs/providers offer additional JAXP processing-limit properties capping entity expansions, element depth, or attribute counts; names, defaults, and support depend on runtime. Consult documentation for the deployed JDK/provider and treat these as defense-in-depth.

## 13. Using Byte Streams So the Parser Detects Encoding

When receiving XML, prefer passing a byte stream to the parser rather than decoding with a default charset into a String. XML can declare encoding in its prolog; the parser needs to read raw bytes/BOM and declarations per XML rules.

Avoid this pattern:

~~~java
String xml = new String(bytes);
Document document = builder.parse(
        new InputSource(new StringReader(xml)));
~~~

The String constructor without a charset uses the runtime's default charset. That can corrupt contents before the parser inspects the XML declaration.

Instead, keep data as bytes and pass a size-limited InputStream to the parser. If an application necessarily receives a String from an upstream layer, encoding must have been verified and decoded properly before that boundary.

## 14. Namespaces Are Part of XML Names

Element names in namespaced XML are not just local names. Two elements with the same local name and different namespace URIs are different names. XPath must use prefixes to reference namespaces; XPath prefixes do not have to match prefixes in the document.

In the sample XML, root has default namespace urn:example:orders. XPath cannot write /orders/order expecting to match that element as an unnamespaced element. You must map the prefix used by the XPath expression to the URI.

Use NamespaceContext instead of relying on arbitrary prefixes chosen by the sender. Changing a prefix in XML while preserving the namespace URI should never break application queries.

## 15. Configuring NamespaceContext for XPath

Example mapping prefix o to the order namespace:

~~~java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class OrderNamespaces implements NamespaceContext {
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix is null");
        }

        if ("o".equals(prefix)) {
            return "urn:example:orders";
        }

        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }

        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:example:orders".equals(namespaceURI)) {
            return "o";
        }

        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }

        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);

        if (prefix == null) {
            return Collections.EMPTY_LIST.iterator();
        }

        return Collections.singletonList(prefix).iterator();
    }
}
~~~

The example uses Java 5 syntax, as NamespaceContext has existed since JAXP 1.5. For XML with multiple namespaces, extend the mapping for the application's URIs and prefixes. Never take a namespace URI from untrusted input and automatically trust it as a business identity.

## 16. Querying XPath with Fixed Expressions

After the document is parsed and validated, create XPath and compile expressions:

~~~java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new OrderNamespaces());

XPathExpression statusExpression = xpath.compile(
        "/o:orders/o:order[@id='A-100']/o:status/text()");

String status = (String) statusExpression.evaluate(
        document, XPathConstants.STRING);
~~~

The expression uses prefix o mapped by NamespaceContext. Absolute paths express expected structure clearly and are usually easier to control than broad searches starting from arbitrary nodes.

For values that can vary per request, never concatenate input into XPath strings. Use an XPath variable resolver to pass values separately, as shown next.

## 17. Preventing XPath Injection with Variables

Never build expressions like:

~~~java
String expression =
        "/o:orders/o:order[@id='" + userSuppliedId + "']";
XPathExpression compiled = xpath.compile(expression);
~~~

If the input contains quotes or XPath syntax, the expression's semantics can be altered. Instead, keep the expression fixed and use variables:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;

final String requestedId = userSuppliedId;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new OrderNamespaces());
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if (name.getNamespaceURI().length() == 0
                && "id".equals(name.getLocalPart())) {
            return requestedId;
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/o:orders/o:order[@id=$id]/o:status/text()");

String status = (String) expression.evaluate(
        document, XPathConstants.STRING);
~~~

`requestedId` is passed as a variable value, never becoming part of XPath syntax. The resolver only supplies permitted variables; never expose arbitrary request fields for every QName. If a variable is missing or invalid, treat it as a query error and never fall back to string-concatenated expressions.

## 18. Selecting the Appropriate XPath Return Type

JAXP provides standard return types:

| Constant | Returned Java Type | Use Case |
| --- | --- | --- |
| `XPathConstants.STRING` | String | Retrieve text or string value |
| `XPathConstants.NUMBER` | Double | Numeric evaluation in XPath 1.0 |
| `XPathConstants.BOOLEAN` | Boolean | Check existence conditions |
| `XPathConstants.NODE` | Node | Retrieve a single node |
| `XPathConstants.NODESET` | NodeList | Retrieve multiple nodes |

Example retrieving order list:

~~~java
import org.w3c.dom.NodeList;

NodeList orders = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < orders.getLength(); i++) {
    System.out.println(orders.item(i).getNodeName());
}
~~~

The cast type must match the chosen XPathConstants constant. Casting wrongly can throw ClassCastException. Check whether nodes exist and handle empty results before reading attributes or text.

## 19. XPath 1.0 and Standard API Limitations

Standard JAXP XPath in Java SE describes XPath 1.0. It suffices for node selection, predicates, reading strings/numbers/booleans, and common application XML queries.

If XPath 2.0 or 3.1, schema-aware queries, or extended functions are required, an external compliant engine is needed. That is a provider/library choice, not a default capability every JDK must ship.

Never import internal classes like `com.sun.org.apache.xpath.internal.*` or rely on JDK implementation classes. Internal classes are not stable Java SE APIs and can be blocked by module encapsulation. Stay on `javax.xml.xpath` if requirements only need portable XPath 1.0.

## 20. Schema Validation Does Not Replace Business Validation

XSD can define:

- Required elements and element ordering.
- Required or optional attributes.
- Data types like string, decimal, date, and boolean.
- Min/max occurrences.
- Enumerations, patterns, lengths, and numeric facets.
- Namespaces and nested structures.

However, schemas do not automatically check all business rules. For instance, status may be a valid string yet illegal to transition from CANCELLED to PAID; customerId may match a pattern yet not exist in the database.

Once XML is valid, map data to application models and validate domain rules in the service layer. Never use XSD as an authorization policy or proof that the sender is permitted to perform an action.

## 21. Using Validator When Validating an Existing Source

In addition to attaching Schema to DocumentBuilderFactory, you can use `Validator` to validate an already safely parsed DOM:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Validator;

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

validator.validate(new DOMSource(document));
~~~

The external-access properties in this example require JDK 7+. This is a separate validation step. If the document was already parsed by a parser with an attached schema, validating a second time is unnecessary unless the architecture has an explicit reason. When using a standalone Validator, ensure the parser that built the DOM was already hardened; post-parse validation cannot undo external entity accesses that happened earlier.

Create a separate Validator per request or thread. Never share one mutable Validator across concurrent requests.

## 22. Handling Parse and Validation Errors

Errors typically appear as `SAXParseException`, `SAXException`, `ParserConfigurationException`, `IOException`, or exceptions when a provider lacks support for a feature/property.

When reporting errors to callers:

- Distinguish malformed XML, schema validation failures, and insecure parser configuration.
- Record line/column numbers and error codes if needed for investigation.
- Never return raw stack traces or entire XML payloads to external clients.
- Never log passwords, tokens, or XML contents containing personal data.
- Never proceed to XPath if parsing/validation failed.
- Never fall back to an unhardened parser when secure settings are rejected.

Security configuration errors are startup failures or observable processing failures. Failing closed prevents deployments from silently dropping protection levels.

## 23. When Is DOM Unsuitable?

DOM loads the entire XML into an in-memory object tree. This is convenient for XPath yet carries memory overhead well above input byte size; every element, attribute, text node, and reference allocates runtime structures.

For very large XML or continuous streams, consider SAX or StAX for sequential processing. If XSD validation is needed in a SAX pipeline, `Schema.newValidatorHandler()` can attach to the SAX event pipeline without constructing a full DOM just to validate against schema.

Standard JAXP XPath generally requires a node tree for querying. If the application needs streaming queries, design event-based processing or pick a suitable streaming library; never build huge DOMs solely for XPath convenience.

## 24. Lifecycle Management and Thread Safety

JAXP objects do not share identical concurrency contracts:

- `Schema` is designed to be reusable and thread-safe per the JAXP contract.
- `SchemaFactory` and `Validator` must not be shared concurrently.
- `DocumentBuilderFactory` and `DocumentBuilder` are not thread-safe.
- `XPath` is neither thread-safe nor reentrant.
- `XPathExpression` should be scoped to a single request/thread unless the provider explicitly guarantees thread safety.

A simple approach is compiling Schema once at startup, then creating per-request or thread-confined parser/validator/XPath instances. Cache compiled expressions only with thread-safe instance management and bounded caches.

Do not hold DOM documents longer than necessary if they contain sensitive data or consume significant heap. After mapping to business models, drop DOM references promptly.

## 25. Schema Resolvers and Internal Resources

A schema can import another namespace. When modular schemas are needed, build an explicit catalog mapping namespaces/system IDs to packaged resources.

Example policy:

| Resource | Handling |
| --- | --- |
| Configured main schema | Allow reading from trusted classpath |
| Imported namespace in catalog | Resolver returns the matching local resource |
| Any HTTP/HTTPS URL | Reject |
| Request-supplied file path | Reject |
| Untrusted XML SchemaLocation | Ignore; use application-selected schema |

The resolver should never open network connections inside callbacks. If external schemas must be supported, fetch and audit them offline through a separate workflow, verify provenance and version, and place them in the trusted local store.

## 26. Testing Security and Correctness

A test suite must verify both valid data and malicious payloads:

1. XSD-valid XML is accepted.
2. Missing required elements are rejected.
3. Invalid decimal/date types are rejected.
4. Wrong namespace URIs do not match the schema.
5. Malformed XML is rejected.
6. DOCTYPE is rejected per policy when provider-specific features are enabled.
7. External general entities cannot read local files.
8. External DTDs cannot initiate network requests.
9. XInclude cannot load external resources.
10. Entity expansion cannot exhaust parser resources unboundedly.
11. Schema imports outside the allowlist are rejected.
12. Oversized or overly deep XML is bounded.
13. XPath inputs containing quotes or special syntax do not alter expressions.
14. Changing XPath namespace prefixes while keeping namespace URIs still queries properly.
15. XPath finding no nodes yields empty results per policy.
16. Providers lacking required security properties cause tests/deployments to fail explicitly.
17. Validation errors prevent the application from processing partial documents.
18. Sensitive XML data never appears in logs.

For XXE/SSRF tests, use sentinel files or test-controlled HTTP endpoints to confirm the parser never accesses them. Never use real internal endpoints or secret data as test payloads.

## 27. Capstone Scenario: Receiving and Processing Order XML

A service receives order XML from partners. It must validate structure against a registered schema, look up an order by ID, and verify status before executing business logic.

Proposed pipeline:

~~~mermaid
flowchart TD
    A[Receive bounded XML bytes] --> B[Select trusted schema by contract version]
    B --> C[Compile or reuse secure Schema]
    C --> D[Create hardened namespace-aware parser]
    D --> E[Parse and validate XSD]
    E --> F{XML valid?}
    F -->|No| X[Reject and record sanitized error]
    F -->|Yes| G[Create request-scoped XPath]
    G --> H[Resolve namespace and XPath variables]
    H --> I[Extract order fields]
    I --> J[Validate domain rules and authorization]
    J --> K[Execute business operation]
~~~

For example, querying order status must use a fixed expression with variable $id. After extracting ID, status, and total, the service layer checks whether the order belongs to the authenticated partner, whether status permits transitions, and whether the total meets policy.

Never let XPath return data and proceed straight to payment while skipping authorization/domain validation. XML Schema only confirms shape and data types.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling secure processing alone | Lacks explicit external-access policy | Block external DTD/schema and verify provider |
| Only disabling expand entity references | Insufficient against XXE | Fully harden parser, disallow DTD when unneeded |
| Trusting `xsi:schemaLocation` from requests | Can load unintended schemas | Select schema from application allowlist |
| Concatenating input into XPath | XPath injection | Use XPathVariableResolver |
| Omitting namespaces in XPath | Fails to find elements or matches wrong nodes | Use NamespaceContext |
| Assuming XSD validates business logic | Accepts domain-invalid data | Run domain validation after schema validation |
| Ignoring parser feature errors | Parser runs with weakened settings | Fail closed |
| Using DOM for huge files | High heap usage and GC | SAX/StAX or streaming pipelines |
| Sharing DocumentBuilder/XPath across threads | Race conditions or undefined results | Per-request instances or thread confinement |
| Allowing resolvers to hit arbitrary URLs | SSRF/schema poisoning | Allowlist resolver and empty external access |
| Logging full XML on errors | Leaks sensitive data | Log error code, line/column, and correlation ID |
| Using internal JDK XPath classes | Implementation coupling | Use public JAXP APIs |

## 29. Version Milestones and Compatibility

Milestones to note when deploying:

| API / Feature | Version Milestone | Notes |
| --- | --- | --- |
| JAXP SchemaFactory/Validator | Java 5 | Standard API for XML Schema validation |
| JAXP XPath API | Java 5 | XPath 1.0 in standard API |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Java 5 | Enables secure processing; still needs external-access policy |
| `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` | JDK 7+ | Standard properties blocking external protocols |
| Module `java.xml` | JDK 9+ | Houses XML/JAXP APIs in the module system |
| `disallow-doctype-decl` feature | Xerces/provider dependent | Not a portable feature across all parsers |
| XSD 1.1 | Provider dependent | Do not assume default JDK provider supports it |
| XPath 2.0/3.1 | External engine | Not part of standard JAXP XPath 1.0 |

In named modules from JDK 9, a module using JAXP can declare:

~~~java
module example.xmlapp {
    requires java.xml;
}
~~~

If the application runs on the classpath, no module descriptor is needed solely to use JAXP. When upgrading JDKs or changing XML providers, re-run security tests to confirm features/properties remain supported and effective.

## 30. Practical Exercise and Guided Solution

**Exercise:** Build a function taking an order XML InputStream and returning the order ID and status. The function must validate using a trusted XSD, parse safely, and query via XPath. Disallow XML from selecting schemas via URLs and never concatenate ID into XPath expressions.

**Requirements:**

1. Compile the schema from a trusted resource.
2. Block external DTD and external schemas.
3. Disable XInclude.
4. Reject DOCTYPE if the target provider supports the feature.
5. Limit input bytes prior to parsing.
6. Validate the entire XML before processing.
7. Use application-defined namespace prefixes.
8. Use an XPath variable for the order ID.
9. Handle the case where no matching order exists.
10. Verify domain rules and authorization after XPath.
11. Never log raw XML.
12. Write tests for XXE, XPath injection, and schema mismatches.

**Guided Solution:**

- SchemaFactory compiles trusted XSD with secure processing and empty external-access properties.
- DocumentBuilderFactory is namespace-aware, XInclude disabled, external DTD/schema blocked, and the chosen Schema attached.
- If the parser/provider lacks support for mandatory security settings, fail startup or reject processing.
- Parse bounded byte stream; ErrorHandler fails on validation errors.
- XPath uses NamespaceContext and a fixed expression with variable $id.
- Missing node is a business result to handle explicitly, never assumed present.
- Authorization and domain validation happen after data is XSD-valid.

## 31. Production Readiness Checklist

Before deploying, confirm:

1. **Schema source:** Is the XSD chosen from a trusted allowlist?
2. **Schema version:** Is the contract version defined and partner-compatible?
3. **External access:** Do SchemaFactory and parser block external DTD/schema?
4. **DOCTYPE:** Does policy reject DTDs when unneeded?
5. **XInclude:** Is XInclude disabled?
6. **Provider:** Are mandatory features/properties verified on the target JDK/provider?
7. **Input limits:** Are byte size, depth, node count, and timeouts bounded?
8. **Encoding:** Does the parser receive a byte stream and handle XML declarations properly?
9. **Namespace:** Does XPath use NamespaceContext keyed by stable URIs?
10. **Injection:** Does input flow through XPathVariableResolver rather than expression concatenation?
11. **Validation:** Does XPath run only after parsing and schema validation succeed?
12. **Business rules:** Are domain validation and authorization enforced separately?
13. **Thread safety:** Are builder, validator, and XPath state isolated from concurrent sharing?
14. **Memory:** Is DOM used only when document sizes fit?
15. **Resolver:** Do imports/includes only load from the catalog?
16. **Errors:** Do errors report line/column and correlation ID without leaking XML?
17. **Tests:** Are XXE, SSRF, entity expansion, schema mismatch, and XPath injection tested?
18. **Version:** Are JDK, XML provider, JAXP properties, and module dependencies documented?

Safe XML validation requires coordinating parser, schema, and XPath in their proper roles. Use trusted XSDs, block external access, bound resources, parse and validate before querying, and pass XPath inputs through variables instead of string concatenation. JAXP Schema and XPath remain standard APIs in modern Java; JDK 7+ security properties, JDK 9+ modules, and provider-dependent features must be verified on the actual runtime. Even after validation, applications must still enforce domain rules and authorization before executing business actions.

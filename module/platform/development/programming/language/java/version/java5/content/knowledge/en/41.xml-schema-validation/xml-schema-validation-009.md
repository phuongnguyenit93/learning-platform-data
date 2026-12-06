# ValidatorHandler in SAX Processing Pipelines

javax.xml.validation.ValidatorHandler is the JAXP component used to validate XML against an XML Schema within a SAX event stream. It receives callbacks such as startElement(), characters(), and endElement() from a SAX parser, checks them against a compiled Schema, and can forward events to the next ContentHandler.

Typical processing pipeline:

```text
XML bytes / InputSource
        |
        v
     XMLReader
   (SAX parser)
        |
        | ContentHandler events
        v
  ValidatorHandler
   (XSD validation)
        |
        | validated SAX events
        v
  Application ContentHandler
```

ValidatorHandler has existed since Java 5, alongside the JAXP Validation API. This approach fits when an application wants to validate and process XML in a stream without building an entire DOM. This lesson focuses on standard APIs still usable today and explicitly notes resource-protection properties available only from Java 7 onward.

## 1. What does ValidatorHandler solve?

A SAX parser checks XML syntax and emits events as it reads the document. Using only a SAX parser, an application knows the document is well-formed, but cannot be sure the content conforms to the structure, data types, and constraints of an XSD.

ValidatorHandler inserts the validation step between the parser and the business handler:

- The parser reads XML and emits SAX events.
- ValidatorHandler receives the events and checks them against the compiled schema.
- If valid, events are forwarded to the downstream ContentHandler.
- If the schema is violated, the validator reports errors via ErrorHandler.

ValidatorHandler does not read bytes or open XML files by itself. Nor does it build a DOM itself. It is a SAX ContentHandler sitting inside the pipeline.

## 2. Distinguishing well-formedness and schema validity

XML must pass two different verification layers:

| Layer | Processing component | Error examples |
| --- | --- | --- |
| Well-formedness | SAX parser / XMLReader | Unclosed opening tag, duplicate attribute, invalid XML syntax |
| Schema validity | ValidatorHandler | Missing required element, wrong order, wrong numeric type, min/max or pattern violation |

A document can be well-formed yet invalid against an XSD:

```xml
<order>
  <id>ORD-10</id>
  <quantity>many</quantity>
</order>
```

If the schema requires quantity to be xs:positiveInteger, the XML above still has valid syntax, but the value many is invalid according to the schema.

Therefore, ErrorHandlers should be set on both XMLReader and ValidatorHandler. The parser's ErrorHandler receives syntax parsing errors; ValidatorHandler's ErrorHandler receives validation errors. The same strict implementation can be used for both.

## 3. Creating a Schema from XSD

SchemaFactory compiles an XSD into a Schema object. Schema is a compiled schema model that can be reused across multiple validation passes:

```java
import java.io.StringReader;

import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

import org.xml.sax.SAXException;

static Schema createOrderSchema() throws SAXException {
    String xsd =
            "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'>" +
            "  <xs:element name='order'>" +
            "    <xs:complexType>" +
            "      <xs:sequence>" +
            "        <xs:element name='id' type='xs:string'/>" +
            "        <xs:element name='quantity' " +
            "                    type='xs:positiveInteger'/>" +
            "      </xs:sequence>" +
            "      <xs:attribute name='status' type='xs:string' " +
            "                     default='new'/>" +
            "    </xs:complexType>" +
            "  </xs:element>" +
            "</xs:schema>";

    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    return factory.newSchema(
            new StreamSource(new StringReader(xsd)));
}
```

XMLConstants.W3C_XML_SCHEMA_NS_URI identifies the XML Schema language. FEATURE_SECURE_PROCESSING requests the provider to apply safe processing limits. The example XSD resides in an internal string and does not import/include external schemas.

SchemaFactory belongs to JAXP since Java 5. When a schema has import/include, resolving those resources must be controlled using appropriate resolvers and external access properties; do not let URIs in an XSD arbitrarily decide which resources the server will load.

## 4. Creating ValidatorHandler and chaining ContentHandler

After obtaining a Schema, call newValidatorHandler() to create a validator for a SAX stream:

```java
Schema schema = createOrderSchema();
ValidatorHandler validatorHandler =
        schema.newValidatorHandler();

validatorHandler.setContentHandler(
        new DefaultHandler() {
            public void startElement(
                    String uri,
                    String localName,
                    String qName,
                    Attributes attributes) {
                System.out.println("Element: " + qName);
            }
        });
```

setContentHandler() sets the handler receiving events forwarded by the validator. If no downstream handler is set, the application can still use ValidatorHandler for checking, though it will not receive output events through a business handler.

The downstream handler receives only SAX events; it does not receive a Document object. If a DOM is needed, use a different pipeline or build a DOM from events using an appropriate component.

## 5. Chaining XMLReader → ValidatorHandler → ContentHandler

To feed XML into the validator, set ValidatorHandler as the XMLReader's ContentHandler. Then set the business handler as ValidatorHandler's ContentHandler:

```java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);

XMLReader reader = parserFactory
        .newSAXParser()
        .getXMLReader();

ValidatorHandler validatorHandler =
        schema.newValidatorHandler();
validatorHandler.setContentHandler(applicationHandler);

reader.setContentHandler(validatorHandler);
reader.parse(inputSource);
```

Chaining direction is critical:

- reader.setContentHandler(validatorHandler): parser sends events into the validator.
- validatorHandler.setContentHandler(applicationHandler): validator sends checked events down to the application.

If applicationHandler is placed directly on reader, the application receives parser events before the validator processes them; the business handler could then operate on unvalidated data.

## 6. Complete example: validating an order with SAX

The following example uses Java 5 APIs, an internal XSD, and a SAX pipeline. It disallows DOCTYPE/external entities in the parser, throws errors when schema validation fails, and reports success only after parsing completes normally:

```java
import java.io.IOException;
import java.io.StringReader;

import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.ValidatorHandler;

import org.xml.sax.Attributes;
import org.xml.sax.EntityResolver;
import org.xml.sax.ErrorHandler;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SaxValidationExample {

    private SaxValidationExample() {
    }

    private static final ErrorHandler STRICT_ERRORS =
            new ErrorHandler() {
                public void warning(SAXParseException e)
                        throws SAXException {
                    System.err.println("XML warning: " + e.getMessage());
                }

                public void error(SAXParseException e)
                        throws SAXException {
                    throw e;
                }

                public void fatalError(SAXParseException e)
                        throws SAXException {
                    throw e;
                }
            };

    private static final EntityResolver DENY_EXTERNAL =
            new EntityResolver() {
                public InputSource resolveEntity(
                        String publicId, String systemId)
                        throws SAXException, IOException {
                    throw new SAXException(
                            "External entity resolution is disabled");
                }
            };

    private static Schema createSchema() throws SAXException {
        String xsd =
                "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'>" +
                "  <xs:element name='order'>" +
                "    <xs:complexType>" +
                "      <xs:sequence>" +
                "        <xs:element name='id' type='xs:string'/>" +
                "        <xs:element name='quantity' " +
                "                    type='xs:positiveInteger'/>" +
                "      </xs:sequence>" +
                "      <xs:attribute name='status' type='xs:string' " +
                "                     default='new'/>" +
                "    </xs:complexType>" +
                "  </xs:element>" +
                "</xs:schema>";

        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        return factory.newSchema(
                new StreamSource(new StringReader(xsd)));
    }

    public static void validate(String xml) throws Exception {
        Schema schema = createSchema();
        ValidatorHandler validator = schema.newValidatorHandler();
        validator.setErrorHandler(STRICT_ERRORS);

        validator.setContentHandler(new DefaultHandler() {
            public void startElement(
                    String uri,
                    String localName,
                    String qName,
                    Attributes attributes) {
                System.out.println("Validated event: " + qName);
                if ("order".equals(localName)) {
                    System.out.println(
                            "status=" + attributes.getValue("status"));
                }
            }
        });

        SAXParserFactory parserFactory =
                SAXParserFactory.newInstance();
        parserFactory.setNamespaceAware(true);
        parserFactory.setXIncludeAware(false);
        parserFactory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        parserFactory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        parserFactory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        parserFactory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        parserFactory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

        XMLReader reader = parserFactory.newSAXParser().getXMLReader();
        reader.setEntityResolver(DENY_EXTERNAL);
        reader.setErrorHandler(STRICT_ERRORS);
        reader.setContentHandler(validator);

        reader.parse(new InputSource(new StringReader(xml)));
        System.out.println("Document is well-formed and schema-valid.");
    }

    public static void main(String[] args) throws Exception {
        String validXml =
                "<order>" +
                "  <id>ORD-10</id>" +
                "  <quantity>2</quantity>" +
                "</order>";

        validate(validXml);
    }
}
```

The feature URIs in the example are common features of Xerces/JDK providers, not mandatory for every SAX provider to support. If an important feature is unsupported, initialization must fail according to a fail-closed policy; do not ignore the error and parse untrusted XML with default configuration.

The example illustrates that XSD's default status attribute can be injected into the Attributes forwarded by the validator. If the application depends on default attributes, test the actual provider and schema. Do not use the presence/absence of this attribute as an authorization mechanism.

## 7. ErrorHandlers of parser and ValidatorHandler

There are two places where errors arise:

| Where ErrorHandler is attached | Error group |
| --- | --- |
| XMLReader.setErrorHandler() | Malformed XML, source read errors, parser errors |
| ValidatorHandler.setErrorHandler() | XSD violations as validator processes events |

If ErrorHandler is attached only to XMLReader, do not assume all schema errors will be handled through that handler. Attach it explicitly to ValidatorHandler.

An ErrorHandler can:

- Record warnings to observe data.
- Throw an exception in error() to stop immediately on schema violations.
- Throw an exception in fatalError() when the parser cannot continue.

If the application wants to collect multiple validation errors, ErrorHandler can append errors to a list and not throw immediately in error(). In that case, an error flag or error list must be used to mark the result invalid after endDocument; normal parse completion must not be treated as sole proof if the handler chose to continue.

## 8. Streaming can forward events before knowing the final outcome

ValidatorHandler processes in a stream. An initial part of the document may be valid and already forwarded to the downstream ContentHandler before the parser hits an invalid element near the end.

Example:

```xml
<order>
  <id>ORD-10</id>
  <quantity>2</quantity>
  <unexpected>invalid</unexpected>
</order>
```

The handler may already have received the order, id, and quantity events before the validator detects that the unexpected element is not in the schema.

Therefore:

- Do not commit transactions or issue irreversible commands in the first callbacks.
- Write data into staging/buffers first.
- Commit only when reader.parse() completes normally and there are no validation errors.
- If an error occurs, discard staging and handle the exception.

This is an important operational difference between streaming validation and validating an entire data tree beforehand before business processing.

## 9. Namespaces in SAX validation

If the XSD and XML use namespaces, the parser must be namespace-aware to emit proper namespace URIs, local names, and prefix mappings:

```xml
<o:order xmlns:o="urn:example:orders">
  <o:id>ORD-10</o:id>
  <o:quantity>2</o:quantity>
</o:order>
```

The corresponding schema needs to declare targetNamespace="urn:example:orders" and configure elementFormDefault appropriately. When using namespaces:

- Call SAXParserFactory.setNamespaceAware(true).
- The XSD must declare the correct target namespace.
- ContentHandler should use uri and localName to identify elements.
- Do not rely solely on qName, because prefixes are aliases that can change.

In startElement(uri, localName, qName, attributes), uri is the namespace URI; localName is the local part. Use uri + localName to identify elements consistently across different prefixes.

## 10. TypeInfoProvider in callbacks

ValidatorHandler can provide XSD type information via TypeInfoProvider:

```java
ValidatorHandler validator = schema.newValidatorHandler();
final TypeInfoProvider typeInfo =
        validator.getTypeInfoProvider();

validator.setContentHandler(new DefaultHandler() {
    public void startElement(
            String uri,
            String localName,
            String qName,
            Attributes attributes) {
        TypeInfo elementType = typeInfo.getElementTypeInfo();
        System.out.println(
                "Element type: " + elementType.getTypeName());

        for (int i = 0; i < attributes.getLength(); i++) {
            if (typeInfo.isIdAttribute(i)) {
                System.out.println(
                        "ID attribute: " + attributes.getQName(i));
            }
        }
    }
});
```

Necessary imports include org.w3c.dom.TypeInfo and javax.xml.validation.TypeInfoProvider.

Methods of TypeInfoProvider are valid only within the corresponding callback being emitted by ValidatorHandler. For example, element type information is queried inside startElement/endElement callbacks; attribute information is queried inside startElement. Do not call the provider after the callback returns or from another thread.

TypeInfoProvider is useful when the handler needs to know the type determined by the schema or which attribute is designated as an ID. If only valid/invalid verification is needed, retrieving type info is unnecessary.

## 11. ResourceResolver and schema import/include

A schema can reference other resources using xs:include or xs:import. If SchemaFactory automatically fetches every system ID in an XSD, the schema source can trigger unintended file or network access.

Set a resolver on SchemaFactory before compiling the schema:

```java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setResourceResolver(new LSResourceResolver() {
    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {
        if ("https://schemas.example.test/common.xsd"
                .equals(systemId)) {
            return loadBundledCommonSchema();
        }
        throw new IllegalArgumentException(
                "Schema resource is not allowlisted");
    }
});
```

The illustration needs imports for org.w3c.dom.ls.LSInput and org.w3c.dom.ls.LSResourceResolver. In real code, loadBundledCommonSchema() must return an LSInput reading from a trusted packaged resource. Comparing only absolute systemId is a simple example; a real allowlist should check namespace, base URI, and resource identity.

If the resolver returns null, the provider may continue the default resolution mechanism. With a policy rejecting unknown URIs, throw an error or return a controlled LSInput per provider contract, rather than returning null by default and allowing network download fallback.

On Java 7 and later, external protocols can be restricted when compiling schemas:

```java
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

These two properties belong to JAXP 1.5/Java 7+. Java 5/6 require tested resolvers and providers; do not use properties absent from the Java 5 source baseline.

## 12. How do ValidatorHandler and Validator differ?

JAXP provides both Validator and ValidatorHandler:

| Component | How to use | Suitable when |
| --- | --- | --- |
| Validator | Call validate(Source) or its overload | Want to validate a complete Source with a concise API |
| ValidatorHandler | Chain into a SAX ContentHandler pipeline | Want streaming event processing or inserting validation between SAX handlers |

Validator can accept StreamSource, SAXSource, or DOMSource. ValidatorHandler has no method to parse a Source; another parser must send SAX events into it.

If events need to be forwarded to a business handler, filtered, counted, or streamed to output, ValidatorHandler is better suited. If only a valid/invalid answer is needed for a source, Validator.validate() is usually simpler.

## 13. Lifecycle and concurrent usage

A compiled Schema is immutable and thread-safe and can be shared across requests. SchemaFactory, Validator, and ValidatorHandler should not be used concurrently or reentered across multiple threads.

Practices:

- Compile Schema once at application startup if schemas are stable.
- Create a new ValidatorHandler for each parse or independent processing flow.
- Do not store a shared ValidatorHandler in a singleton serving concurrent requests.
- Install ContentHandler, ErrorHandler, and ResourceResolver on each handler before parsing.
- After parsing finishes, discard the handler; do not reuse unless a reset lifecycle is explicitly specified.

Separating Schema from ValidatorHandler enables schema reuse while avoiding sharing validation state across documents.

## 14. Resource limits and parser security

ValidatorHandler checks the schema, but does not replace input parser protections. XMLReader can still parse DTDs/entities or XInclude if configured to allow them.

For untrusted XML:

- Disable external general entities and external parameter entities.
- Disable loading external DTDs.
- Disallow DOCTYPE if the application does not need DTDs.
- Disable XInclude if not required.
- Install an EntityResolver that rejects or allowlists resources.
- Use FEATURE_SECURE_PROCESSING and limits on size/depth/time.
- On Java 7+, restrict ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA.

Do not treat FEATURE_SECURE_PROCESSING as the sole measure. Parser feature URIs can depend on the provider; if an important setting is unsupported, fail initialization and do not parse with weaker defaults.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Attaching application handler directly on XMLReader | Handler receives events before the validation step | Chain XMLReader → ValidatorHandler → application handler |
| Thinking ValidatorHandler reads XML files itself | No parser sending events into validator | Use XMLReader/SAX parser to parse and emit events |
| Attaching ErrorHandler only to parser | Schema errors are not handled per desired policy | Attach a separate ErrorHandler on ValidatorHandler |
| Treating normal parse completion as always valid | ErrorHandler may have chosen to ignore validation errors | Use a strict handler or check error list |
| Committing data in startElement | Document may fail near the end after side effects occurred | Stage and commit after parse/validation completes |
| Reusing ValidatorHandler across requests | Callback and resolver state may contend | Create a new handler for each parse |
| Using qName instead of namespace URI/localName | Different prefixes break identification logic | Use uri + localName |
| Letting SchemaFactory fetch every import/include | Schema can access external resources | Allowlist resolver and ACCESS_EXTERNAL |
| Hardening only ValidatorHandler, skipping XMLReader | Parser can still process external entities before validator | Harden input parser separately |
| Using ACCESS_EXTERNAL in Java 5 source | Incompatible with baseline | Use only on Java 7+; Java 5/6 use tested resolver/provider |
| Sharing one ValidatorHandler across multiple threads | Race conditions or nondeterministic validation results | Share Schema, create separate handlers |

## 16. Practice exercises

### Exercise 1 — Role of ValidatorHandler

Does ValidatorHandler receive XML data as bytes or what?

**Answer:** it receives SAX events via ContentHandler; XMLReader reads the source and emits the events.

### Exercise 2 — Pipeline order

What is the correct order so the business handler receives events only after validation?

**Answer:** XMLReader.setContentHandler(validatorHandler), then validatorHandler.setContentHandler(applicationHandler).

### Exercise 3 — Two types of errors

Does an unclosed XML tag belong to parser errors or XSD errors?

**Answer:** a parser well-formedness error. A quantity value containing letters when XSD requires positiveInteger is a validation error.

### Exercise 4 — ErrorHandler

Why should ErrorHandler be attached to both XMLReader and ValidatorHandler?

**Answer:** the two components report different error groups; the parser reports syntax/source-read errors, the validator reports schema violations.

### Exercise 5 — Streaming side effects

Why should you not write to the database immediately inside startElement?

**Answer:** the beginning of the document may already be forwarded before a schema error appears near the end. Stage and commit after parsing finishes validly.

### Exercise 6 — TypeInfoProvider

Can TypeInfoProvider be called after the startElement callback returns?

**Answer:** no. Type information is valid only within the corresponding callback of ValidatorHandler.

### Exercise 7 — Sharing across threads

Which object can be shared across requests: Schema or ValidatorHandler?

**Answer:** immutable/thread-safe Schema can be shared; create a separate ValidatorHandler for each processing pass.

### Exercise 8 — Java version

Is ACCESS_EXTERNAL_SCHEMA available in Java 5?

**Answer:** no. This JAXP 1.5 property is available from Java 7 onward; Java 5/6 require tested resolvers and providers.

## Takeaways

- ValidatorHandler is a SAX ContentHandler used to validate an event stream against Schema; it does not parse bytes itself and does not build a DOM.
- The correct pipeline is XMLReader → ValidatorHandler → application ContentHandler.
- XMLReader checks well-formedness; ValidatorHandler checks XSD constraints. Attach ErrorHandler in both places.
- ValidatorHandler has existed since Java 5; SchemaFactory, Schema, and JAXP Validation API belong to the Java 5 platform.
- Streaming can forward events before an error appears at the end of the document; stage and commit only after parse/validation completes.
- Use TypeInfoProvider within the corresponding callback if reading element types, ID attributes, or specified status is needed.
- Schema can be shared; create a separate ValidatorHandler for each parse and do not use one handler concurrently.
- Harden XMLReader and SchemaFactory separately; allowlist resolvers and ACCESS_EXTERNAL from Java 7 control schema imports/includes.
- Use Validator.validate(Source) for simple validation flows; use ValidatorHandler when chaining validation into a SAX pipeline.

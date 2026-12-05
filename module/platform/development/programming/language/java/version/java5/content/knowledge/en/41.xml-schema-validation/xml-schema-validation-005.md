# Source Inputs and Result Outputs

## 1. Source and Result in the XML Schema validation workflow

In JAXP, `Source` and `Result` are two abstractions describing XML data flows:

- `Source` represents the input XML that `Validator` will check.
- `Result` represents the destination receiving the output XML document after validation completes.
- `Validator.validate(Source, Result)` connects both sides and performs validation against the compiled `Schema`.

A common workflow:

1. Create a `SchemaFactory` for XML Schema.
2. Read the XSD through a `Source`.
3. Create a `Schema` object.
4. Create a `Validator` from the Schema.
5. Choose a `Source` for the XML document to validate.
6. Choose a compatible `Result` if receiving output XML is needed.
7. Call `validate(source, result)`.
8. Handle errors via `ErrorHandler` and release stream resources.

Two goals should be distinguished:

- **Only verify that XML is valid:** pass `null` for Result or call `validate(source)`.
- **Validate and receive an output document that may be augmented with validation information:** pass a compatible Result.

`Result` is not an object containing an error list. Errors and warnings are sent to `ErrorHandler`; Result is the output XML data channel.

This lesson belongs to the **XML Schema Validation** chapter of module `JAVA_VERSION_JAVA5`. `javax.xml.validation`, `Source`, and `Result` are standard APIs available since Java 5 and remain valuable in modern Java. The content prioritizes Stream, SAX, and DOM types available in Java 5; StAX types added in Java 6 are marked separately to distinguish version milestones.

## 2. What is Source?

`Source` belongs to the `javax.xml.transform` package. It is an interface describing an XML source for JAXP APIs such as Transformer and Validator.

A Source typically provides one of these data forms:

- A byte stream so the parser automatically detects encoding from the BOM or XML declaration.
- A character reader already decoded into characters.
- An already-parsed DOM node.
- A SAX event stream supplied by an XMLReader.
- A system identifier (URI) for the implementation to open the data source.

Source is not already-validated XML content. It only describes where and how to read the input XML.

### 2.1. Common Source types

| Type | Package | How XML is supplied | Use case |
| --- | --- | --- | --- |
| `StreamSource` | `javax.xml.transform.stream` | File, InputStream, Reader, or systemId | Reading XML from file, stream, or text |
| `SAXSource` | `javax.xml.transform.sax` | XMLReader and InputSource | Controlling the parser or processing with SAX |
| `DOMSource` | `javax.xml.transform.dom` | DOM Node | XML already parsed and in tree form |
| `StAXSource` | `javax.xml.transform.stax` | StAX reader | Integrating XML streaming pull API |

`StreamSource`, `SAXSource`, and `DOMSource` are foundational types suited for Java 5 examples. `StAXSource` was added in JAXP 1.4/Java 6; do not use it in code requiring compilation on Java 5.

### 2.2. StreamSource

`StreamSource` is suitable when XML is in a file, InputStream, or Reader:

```java
StreamSource fromFile = new StreamSource(
        new File("/srv/xml/order.xml")
);

StreamSource fromStream = new StreamSource(
        inputStream
);

StreamSource fromReader = new StreamSource(
        new StringReader(xmlText)
);
```

Constructors taking a File usually set systemId from the file. With manually created InputStream or Reader instances, the application should set systemId if the document may reference relative resources or schema import/include.

`StreamSource` does not parse XML immediately when created. Reading and parsing take place when Validator processes the Source.

### 2.3. SAXSource

`SAXSource` combines an `XMLReader` with an `InputSource`. It is useful when the application needs to control the parser, features, entity resolver, or SAX stream.

```java
InputSource input = new InputSource(
        new FileInputStream("/srv/xml/order.xml")
);

input.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);

SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
XMLReader reader = parserFactory.newSAXParser().getXMLReader();

SAXSource source = new SAXSource(reader, input);
```

This example uses SAX APIs available since early Java versions and still applicable today. In applications processing untrusted XML, the XMLReader must be configured to restrict external entities and external resource access before passing it into SAXSource.

If parser customization is not needed, StreamSource is usually more concise.

### 2.4. DOMSource

`DOMSource` uses a DOM node as the XML input:

```java
Document document = documentBuilder.parse(
        new File("/srv/xml/order.xml")
);

DOMSource source = new DOMSource(document);
```

Use DOMSource when the application has already parsed XML and wants to validate a Document or Element without rereading from file.

DOMSource does not protect the application from parser errors that already occurred during DOM creation. Anti-XXE configuration must be applied to DocumentBuilderFactory/DocumentBuilder before parsing.

### 2.5. SystemId and base URI

`Source.setSystemId(String)` provides the system identifier for the source. This value can be used as the base URI to resolve relative paths in XML, XSD import/include, or external resources.

Example:

```java
StreamSource source = new StreamSource(
        new FileInputStream("/srv/xml/order.xml")
);

source.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);
```

If XML Schema has:

```xml
<xs:include schemaLocation="common-types.xsd"/>
```

then the base URI helps the provider determine the relative location of `common-types.xsd`. When a Source only has a stream without a systemId, the provider may not know the base directory to resolve relative resources.

Do not take systemId directly from user input if it could cause the parser to access files or URLs outside permitted scope. Use validated URIs and an allowlist resolver.

## 3. What is Result?

`Result` belongs to the `javax.xml.transform` package. It describes the destination receiving XML output from a JAXP operation.

In validation, Result receives the XML document, which may have information added by the validator based on the Schema. Specific additions depend on the Result type and implementation; do not assume Result is always a byte-for-byte copy of Source.

Common Result types:

| Type | Package | Where XML goes | Use case |
| --- | --- | --- | --- |
| `StreamResult` | `javax.xml.transform.stream` | OutputStream, Writer, or systemId | Writing XML to file, stream, or string |
| `SAXResult` | `javax.xml.transform.sax` | ContentHandler | Pushing SAX events to the next component |
| `DOMResult` | `javax.xml.transform.dom` | DOM Node | Receiving XML as a DOM tree |
| `StAXResult` | `javax.xml.transform.stax` | StAX writer | Writing via XML streaming pull API |

`StreamResult`, `SAXResult`, and `DOMResult` are within the scope of Java 5 examples. `StAXResult` was added in Java 6.

### 3.1. StreamResult

`StreamResult` is suitable when writing results to an OutputStream, Writer, or URI:

```java
FileOutputStream output =
        new FileOutputStream("/srv/xml/validated-order.xml");

StreamResult result = new StreamResult(output);
```

Or writing to memory:

```java
StringWriter writer = new StringWriter();

StreamResult result = new StreamResult(writer);
```

After validation completes, the application reads content from the Writer or closes the stream according to established resource ownership.

`StreamResult` is not a validator report. It is the destination of the output XML document.

### 3.2. DOMResult

`DOMResult` receives the result in DOM form:

```java
DOMResult result = new DOMResult();

validator.validate(source, result);

Node validatedNode = result.getNode();
```

The resulting Node can be a Document or a node appropriate to the generated content. When Source is also a DOMSource, the validator may reuse the source node, copy the tree, or modify the supplied node. Do not assume DOMResult is always an independent tree.

If the application needs to preserve the input DOM unchanged, clone/import the node into another document before validation with DOM output, or avoid passing DOMResult when only checking validity.

### 3.3. SAXResult

`SAXResult` forwards results through a `ContentHandler`:

```java
ContentHandler handler = new DefaultHandler();

SAXResult result = new SAXResult(handler);

validator.validate(saxSource, result);
```

This approach fits when downstream components already work with SAX events. The application can implement ContentHandler to handle startElement, characters, and endElement events.

When using SAXResult, the Source/Result pair must be compatible according to Validator's contract. For example, SAXSource with SAXResult is a supported pair.

## 4. Pairing Source and Result when calling Validator

`Validator.validate(Source, Result)` defines accepted Source and Result types by pair. For foundational types, the following table is an important rule:

| Input Source | Result = null | StreamResult | SAXResult | DOMResult |
| --- | --- | --- | --- | --- |
| `StreamSource` | Supported | Supported | Not directly supported | Not directly supported |
| `SAXSource` | Supported | Not directly supported | Supported | Not directly supported |
| `DOMSource` | Supported | Not directly supported | Not directly supported | Supported |

Starting from Java 6, JAXP added StAXSource and StAXResult; the StAXSource and StAXResult pair is supported on corresponding implementations.

If a Result incompatible with Source is passed, Validator may throw `IllegalArgumentException`. Do not assume any Source can write to any Result just because both implement JAXP interfaces.

### 4.1. Why are pairs restricted?

Each pair has a different read/write mechanism:

- StreamSource is read as a stream; StreamResult writes as a stream.
- SAXSource provides SAX events; SAXResult receives SAX events.
- DOMSource provides a DOM tree; DOMResult receives a DOM tree.

Same-model pairs allow Validator to implement the appropriate validation flow. If conversion between different models is needed, add a separate controlled transformation step instead of assuming Validator converts every type automatically.

### 4.2. Converting between different Source and Result types

JAXP's Identity Transformer can convert data between Source/Result representations. This is a data transformation step; an identity transformation by itself does not validate XML Schema and does not replace Validator.

A clear workflow can be:

1. Use an identity Transformer to convert XML into the needed intermediate form if required by the pipeline.
2. Create an appropriate Source from the intermediate form.
3. Call Validator to check content against the Schema.
4. If output in another model is needed, transform the post-validation document using Transformer and clearly document which step is validation and which step is serialization/conversion.

Do not simply invoke an identity transform and conclude the XML is valid against XSD. Only a Validator configured with a Schema performs the validation step.

## 5. validate(Source) and validate(Source, Result)

`Validator` has two ways to be called:

```java
validator.validate(source);
```

and:

```java
validator.validate(source, result);
```

`validate(source)` is a convenience method equivalent to `validate(source, null)`. It is suitable when the application only needs to check the document and does not care about output XML.

### 5.1. Validating only

```java
validator.validate(new StreamSource(
        new File("/srv/xml/order.xml")
));
```

There is no need to create a Result. When validation detects errors, results are reported according to Validator's ErrorHandler and exception contract.

### 5.2. Validating and receiving output

```java
StreamSource source = new StreamSource(
        new File("/srv/xml/order.xml")
);

StreamResult result = new StreamResult(
        new File("/srv/xml/validated-order.xml")
);

validator.validate(source, result);
```

Result receives the output XML, which may be augmented with validation information. Treat this as a provider-generated output document; do not rely on whitespace formatting, attribute order, or byte encoding matching the input.

### 5.3. Result does not contain valid/invalid status

Do not check something like `result.isValid()` because Result has no such method. Result is merely the destination receiving XML.

To determine whether validation had errors:

- Use ErrorHandler to receive warning, error, and fatalError.
- Define which errors cause the task to fail.
- Handle `SAXException` and `IOException` from validate.
- Declare the document valid only when both the ErrorHandler policy and exceptions confirm it.

If ErrorHandler records an error without throwing an exception, Validator may complete normally when there is no fatal error. Therefore, validate not throwing an exception is not enough to conclude valid if a custom ErrorHandler ignored errors.

## 6. Creating Schema and Validator

`Source` and `Result` are used at the validation step; prior to that, the application needs a Schema.

Example creating a Schema from XSD:

```java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI
);

StreamSource xsdSource = new StreamSource(
        new File("/srv/schema/order.xsd")
);

Schema schema = schemaFactory.newSchema(xsdSource);
Validator validator = schema.newValidator();
```

`SchemaFactory`, `Schema`, and `Validator` belong to `javax.xml.validation`, introduced in Java 5.

### 6.1. XSD is also a Source

The XSD input of `SchemaFactory.newSchema(Source)` is also represented by Source. The example above uses StreamSource because the XSD is in a file.

DOMSource or SAXSource can be used if the schema is already parsed or supplied by an appropriate SAX pipeline. Set systemId for the schema source if the XSD has import/include using relative paths.

### 6.2. Schema and Validator have different lifecycles

`Schema` represents a compiled schema and can be used to create multiple Validators. `Validator` holds processing configuration for one validation pass and should not be shared concurrently across multiple threads.

A common organization pattern:

- Cache compiled Schema if the schema is used repeatedly and policy permits.
- Create a new Validator for each task or each independent validation pass.
- Set ErrorHandler and LSResourceResolver per Validator.
- Do not change Validator configuration while validation is running.

## 7. StreamSource: byte stream, character stream, and encoding

When creating StreamSource, it is necessary to understand the difference between a byte stream and a Reader.

### 7.1. Byte stream

```java
InputStream input = new FileInputStream(
        "/srv/xml/order.xml"
);

StreamSource source = new StreamSource(input);
source.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);
```

The parser reads bytes and can use the BOM or XML declaration to determine encoding. This is usually the right choice when wanting the parser to handle encoding automatically per the XML document.

### 7.2. Character stream

```java
Reader reader = new InputStreamReader(
        new FileInputStream("/srv/xml/order.xml"),
        "UTF-8"
);

StreamSource source = new StreamSource(reader);
```

When providing a Reader, the application has already decided how bytes are decoded into characters. The XML declaration no longer determines how that Reader source is decoded.

Do not use a Reader with the machine's default charset if the document has a defined encoding. Choose an explicit charset so results do not depend on the environment.

### 7.3. Setting systemId for streams

If a Source is created from an InputStream or Reader, set systemId when a base URI is needed:

```java
StreamSource source = new StreamSource(input);
source.setSystemId(
        new File("/srv/xml/incoming/order.xml").toURI().toString()
);
```

SystemId does not replace stream content; it supplies the source identifier. Do not pass an untrusted URI that could cause the resolver or parser to access unexpected resources.

## 8. SAXSource: controlling XMLReader

`SAXSource` allows the application to supply a specific parser. This is useful when needing to configure namespaces, entity resolver, error handler, or security features of the SAX parser.

Example:

```java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
XMLReader reader = parserFactory.newSAXParser().getXMLReader();

InputSource input = new InputSource(
        new FileInputStream("/srv/xml/order.xml")
);

input.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);

SAXSource source = new SAXSource(reader, input);
```

If creating an XMLReader manually, the application is responsible for configuring the parser. Do not assume Validator automatically fixes the security configuration of a supplied XMLReader.

### 8.1. Namespace-aware

For XML with namespaces, the parser must emit appropriate namespace information. Configure namespace-aware before creating SAXSource or DOMSource.

Prefixed element names should not be compared as plain strings ignoring namespace URIs. XSD also distinguishes namespaces of elements, attributes, and types.

### 8.2. ErrorHandler on parser and Validator

Errors can occur at the parser step reading XML and at the Validator step checking structure against XSD. Distinguish error sources:

- Parser detects malformed XML or read errors.
- Validator detects well-formed content that violates the schema.
- ErrorHandler receives diagnostics per configured callbacks.

Do not merge both groups into a generic conclusion "schema invalid" when the true cause is unparseable XML.

## 9. DOMSource and DOMResult: watch out for DOM tree sharing

DOMSource helps reuse an already-parsed Document:

```java
DOMSource source = new DOMSource(document);
DOMResult result = new DOMResult();

validator.validate(source, result);

Node outputNode = result.getNode();
```

When Source is DOMSource and Result is DOMResult, Validator can:

- Reuse the source DOM node.
- Copy the DOM tree.
- Mutate the supplied node.

Therefore, do not rely on the assumption that output is always an independent copy. If input data must be preserved untouched for auditing or further processing, clone/import the node into another Document before passing it into a pipeline that may modify the DOM.

### 9.1. Empty DOMResult

When creating `new DOMResult()` without specifying a node, Validator can create and assign the result node. After validation, read `getNode()` to obtain the node.

If an existing node is passed into DOMResult, the provider may write or append to that node. Clearly choose Document ownership and lifecycle.

### 9.2. Do not use DOM for overly large documents if unnecessary

DOM holds the entire XML tree in memory. For large documents, StreamSource or SAXSource is usually more suitable if the pipeline does not need random-access operations across the whole tree.

The choice of Source affects the memory profile and how the application controls the parser; it does not change the XSD rules used for validation.

## 10. ErrorHandler and validation results

`Validator.setErrorHandler(ErrorHandler)` configures where diagnostics are delivered during validation.

SAX ErrorHandler has three callbacks:

- `warning(SAXParseException)`: warning.
- `error(SAXParseException)`: recoverable error.
- `fatalError(SAXParseException)`: fatal error; the parser/validator cannot continue normally.

Example strict ErrorHandler:

```java
ErrorHandler strictHandler = new ErrorHandler() {
    public void warning(SAXParseException e)
            throws SAXException {
        System.err.println("Warning: " + e.getMessage());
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

validator.setErrorHandler(strictHandler);
```

This example treats warnings as diagnostics, while errors and fatal errors fail validation by throwing SAXException.

### 10.1. Recording error locations

`SAXParseException` provides:

- `getLineNumber()`.
- `getColumnNumber()`.
- `getSystemId()`.
- `getPublicId()`.
- `getMessage()`.

Use these fields to build traceable diagnostics. Do not depend on exact verbatim message wording to classify errors because text can differ across providers or JDK versions.

### 10.2. Returning normally does not always mean valid

If a custom ErrorHandler only logs and returns from `error()`, Validator can continue and return normally when there is no fatal error. Therefore:

- If every schema error must fail the task, ErrorHandler must throw SAXException in error.
- If business logic wants to collect multiple errors, store them in a collection and check the collection after validate.
- Consider the document valid only when diagnostic policy shows no errors making it invalid.

XML output in Result and validation status are two different things.

## 11. Source/Result and resource handling

Source/Result can hold references to streams created by the application. The application needs to clearly define who opens and who closes streams.

### 11.1. Closing streams opened by the application

Java 5 does not yet have try-with-resources. Use try/finally:

```java
InputStream input = null;
OutputStream output = null;

try {
    input = new FileInputStream("/srv/xml/order.xml");
    output = new FileOutputStream(
            "/srv/xml/validated-order.xml"
    );

    StreamSource source = new StreamSource(input);
    source.setSystemId(
            new File("/srv/xml/order.xml").toURI().toString()
    );

    StreamResult result = new StreamResult(output);

    validator.validate(source, result);
} finally {
    if (output != null) {
        try {
            output.close();
        } catch (IOException ignored) {
            // Ghi nhận nếu chính sách ứng dụng yêu cầu.
        }
    }

    if (input != null) {
        try {
            input.close();
        } catch (IOException ignored) {
            // Ghi nhận nếu chính sách ứng dụng yêu cầu.
        }
    }
}
```

If source/result is created from a File or systemId, the implementation may open resources by URI itself. For streams opened and passed in by the application, the application should manage closing the streams explicitly.

### 11.2. Do not close streams before validating

StreamSource holds a reference to the stream; Validator can only read when validating. Do not close the InputStream or Reader before calling validate.

Because StreamSource holds an InputStream or Reader internally, do not reuse the same instance after the stream has been read to EOF or closed. Create a new Source for each independent validation pass.

Similarly, the OutputStream or Writer must remain open for the entire duration that Validator writes Result.

### 11.3. Do not overwrite input without a safe strategy

If the same file is used as both Source and Result, opening output may truncate the file before Validator finishes reading input. Write to a temporary file or another destination file, verify the result, and then replace according to a safe storage procedure.

## 12. Security when creating Source and Result

Source can cause the parser to access files, the network, or external entities. Result can write data to sensitive locations. Therefore, control both reading sources and writing destinations.

### 12.1. Secure processing

Enable secure processing on SchemaFactory:

```java
schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true
);
```

This feature has existed in the JAXP API since Java 5. However, the application still needs to explicitly configure external DTD/schema access permissions and resolvers per deployment policy.

### 12.2. Restricting external resource access on newer JDKs

The properties `XMLConstants.ACCESS_EXTERNAL_DTD` and `XMLConstants.ACCESS_EXTERNAL_SCHEMA` were standardized in Java 7/JAXP 1.5. On modern JDKs, external resource access can be restricted:

```java
schemaFactory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
);

schemaFactory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
);

validator.setProperty(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
);

validator.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
);
```

These calls may throw SAXNotRecognizedException or SAXNotSupportedException depending on the provider. Configure and test on the actual JAXP implementation.

This is a Java 7+ configuration section; do not put it into examples that must compile on Java 5. For Java 5 runtimes, use secure processing, parser features, and appropriate resolvers supported by the provider, and verify in practice that external entity and external schema access are restricted.

### 12.3. Resolver and schema allowlist

When XSD uses include/import, `LSResourceResolver` can control how dependent schemas are loaded. Allow only managed schemas or URIs in an allowlist.

Do not let user-submitted XML or XSD freely reference internal files, cloud metadata, or arbitrary URLs. systemId is data that affects resource resolution and needs to be controlled.

### 12.4. Result is also a data-writing boundary

- Only write into permitted directories.
- Do not take output paths directly from unvalidated input.
- Use temporary files and size limits when needed.
- Avoid returning XML content containing sensitive data in logs.
- Define permissions of the application process on destination files.

## 13. Complete example: StreamSource and StreamResult

The example below creates a Schema from an in-memory XSD, validates input XML, and writes the result to a StringWriter. Source and Result both belong to the Stream family.

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXException;

public class SourceResultValidationDemo {

    public static void main(String[] args) throws Exception {
        String xsd =
                "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'>"
                + "<xs:element name='order'>"
                + "<xs:complexType>"
                + "<xs:sequence>"
                + "<xs:element name='id' type='xs:string'/>"
                + "<xs:element name='quantity' type='xs:positiveInteger'/>"
                + "</xs:sequence>"
                + "</xs:complexType>"
                + "</xs:element>"
                + "</xs:schema>";

        String xml =
                "<order>"
                + "<id>ORD-1001</id>"
                + "<quantity>3</quantity>"
                + "</order>";

        SchemaFactory schemaFactory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        StreamSource schemaSource = new StreamSource(
                new StringReader(xsd)
        );

        Schema schema = schemaFactory.newSchema(schemaSource);
        Validator validator = schema.newValidator();

        StreamSource source = new StreamSource(
                new StringReader(xml)
        );

        StringWriter outputWriter = new StringWriter();
        StreamResult result = new StreamResult(outputWriter);

        validator.validate(source, result);

        System.out.println("Validation completed.");
        System.out.println(outputWriter.toString());
    }
}
```

The example focuses on the Source/Result contract. In real applications, add a strict ErrorHandler, systemId if the XSD has import/include, secure parser configuration for untrusted XML, and input/output size limits.

### 13.1. Validation only, no output needed

If no output document is needed:

```java
StreamSource source = new StreamSource(
        new StringReader(xml)
);

validator.validate(source);
```

This call is equivalent to `validator.validate(source, null)`. Do not create a StringWriter or StreamResult when the application only needs validity checking.

### 13.2. Validation from DOM and receiving DOM

When a Document is already available:

```java
DOMSource source = new DOMSource(document);
DOMResult result = new DOMResult();

validator.validate(source, result);

Node validated = result.getNode();
```

This is a DOMSource/DOMResult pair. If the original DOM needs to be preserved, protect or clone the tree before validation produces output.

## 14. Handling errors by stage

| Stage | Exception/diagnostic | Meaning |
| --- | --- | --- |
| Create SchemaFactory | `SchemaFactoryConfigurationError` | No suitable provider found |
| Read/compile XSD | `SAXException`, `IOException` | Invalid schema or source read error |
| Create Source | Exception from opening file/stream | Could not create input |
| Call validate | `SAXException` | XML invalid per ErrorHandler or has a fatal error |
| Call validate | `IOException` | I/O error while processing Source |
| Mismatched Source/Result types | `IllegalArgumentException` | Pair not supported by Validator |
| Null Source | `NullPointerException` | No XML input |
| Write Result | `IOException` or SAX error depending on pipeline | Output destination cannot be written |

Do not lump every exception into "XSD invalid". For example, permission denied when writing StreamResult is an output error; malformed XML is a parse error; well-formed XML with an invalid positiveInteger type is a schema validation error.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking Source is already-validated XML | Skipping the Validator step | Source only describes input |
| Thinking Result holds valid/invalid status | Misusing the API | Use ErrorHandler and exceptions |
| Passing StreamSource with DOMResult | Validator may throw IllegalArgumentException | Use same-type pairs or convert separately |
| Thinking validate(Source) produces output | Output document is not received | Pass a compatible Result |
| Treating normal return as always valid | ErrorHandler might have ignored errors | Throw or record errors per policy |
| Not setting systemId for stream | Relative include/import cannot resolve | Set an appropriate base URI |
| Using Reader while expecting XML declaration to choose encoding | Encoding was already decided before creating Reader | Use byte stream or Reader with explicit charset |
| Closing stream before validate | Validator cannot read/write data | Keep stream open until validate finishes |
| Writing input and output to the same file immediately | Can truncate source | Write to a temporary file or different file |
| Assuming DOMResult is always independent from DOMSource | Can mutate input DOM tree | Clone/import when original must be kept |
| Passing unhardened XMLReader into SAXSource | XXE risk | Configure parser before use |
| Allowing arbitrary external schemas | Can read files or access network unexpectedly | Resolver and allowlist |
| Using StAXSource in Java 5 code | Does not compile on Java 5 | Use only on Java 6 and later |
| Using ACCESS_EXTERNAL_* in Java 5 code | Does not compile on Java 5 baseline | Mark Java 7+ and configure per runtime |

## 16. Checklist before calling validate(Source, Result)

- Has the Schema been compiled from a trusted XSD?
- Is Source a valid XML document or suitable element?
- Does the Source type match how data is provided?
- Is the Result type in the same family as Source per Validator's contract?
- If only checking validity, was null passed or validate(Source) used?
- Does systemId have the correct base URI when the schema uses import/include?
- Were byte stream and Reader chosen according to encoding policy?
- Do streams opened by the application stay open throughout validate?
- Does ErrorHandler have clear policies for warning, error, and fatalError?
- Is returning normally distinguished from validation being valid?
- Can DOMSource/DOMResult share or mutate the same DOM tree?
- Are parser/SchemaFactory/Validator configured to restrict external resources?
- Does Result write to the correct directory without unintentionally overwriting input?
- Are parse errors, schema errors, I/O errors, and pairing errors distinguished?
- Are XML size and processing time bounded?

## 17. Self-check exercises

1. What does Source in JAXP represent?
2. What does Result in Validator represent?
3. What are the three foundational Source types available in Java 5?
4. What are the three foundational Result types available in Java 5?
5. When should StreamSource be used?
6. When should SAXSource be used?
7. When should DOMSource be used?
8. What role does systemId play when XSD uses include/import?
9. Why do byte streams and Readers have different encoding rules?
10. Which Source/Result pairs are supported for Stream, SAX, and DOM?
11. What happens if StreamSource is paired with DOMResult?
12. What call is validate(Source) equivalent to?
13. Does Result contain a valid boolean?
14. Through what mechanism are validation errors delivered?
15. Why does returning normally not necessarily mean valid when using a custom ErrorHandler?
16. Why can DOMResult modify the source DOM tree?
17. Why should output not be written to the same input file right upon opening?
18. Since which Java version have StAXSource and StAXResult existed?
19. Since which Java version were ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA standardized?
20. Does an Identity Transformer replace the validation step?

**Answer hints:**

1. Describes the XML input source.
2. Describes the destination receiving output XML that may be augmented after validation.
3. StreamSource, SAXSource, and DOMSource.
4. StreamResult, SAXResult, and DOMResult.
5. When XML comes from a file, InputStream, Reader, or systemId.
6. When needing to control XMLReader and the SAX pipeline.
7. When XML is already in a DOM tree.
8. Serves as the base URI to resolve relative paths.
9. Reader already decoded bytes into characters; byte stream lets the parser handle encoding from XML.
10. StreamSource/StreamResult, SAXSource/SAXResult, DOMSource/DOMResult; null Result is accepted for these Sources.
11. Validator may throw IllegalArgumentException because the pair is incompatible.
12. validate(source, null).
13. No. Result is XML output, not validation status.
14. ErrorHandler and exceptions from validate.
15. Because the handler may record but not throw exceptions for non-fatal errors.
16. Validator may reuse, copy, or modify DOM nodes.
17. Opening output can truncate input before reading.
18. Java 6.
19. Java 7/JAXP 1.5.
20. No. Identity Transformer only converts representations; Validator still must validate against Schema.

## 18. References

- [Java SE API — Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html): validate(Source), validate(Source, Result), supported type pairs, and ErrorHandler.
- [Java SE API — Source](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/Source.html): input abstraction and systemId.
- [Java SE API — Result](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/Result.html): output abstraction and systemId.
- [Java SE API — StreamSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/stream/StreamSource.html): byte stream, Reader, and system identifier.
- [Java SE API — StreamResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/stream/StreamResult.html): OutputStream, Writer, and system identifier.
- [Java SE API — SAXSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/sax/SAXSource.html): XMLReader and InputSource.
- [Java SE API — DOMSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/dom/DOMSource.html): DOM node as XML source.
- [Java SE API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): creating Schema and configuring providers.

**Remember:** Source describes XML input; Result receives XML output that may be augmented by the validator. Validator requires same-model pairs such as StreamSource/StreamResult, SAXSource/SAXResult, and DOMSource/DOMResult; pass a null Result when only validation is needed. Use ErrorHandler to decide which errors fail the task, set systemId when a base URI is needed, manage streams clearly, and configure parsers/resolvers securely.

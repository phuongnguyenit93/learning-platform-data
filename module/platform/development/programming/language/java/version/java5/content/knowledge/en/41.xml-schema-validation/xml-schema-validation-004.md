# Creating Validator Instances Safely per Validation

## 1. Separating the compiled schema from each validation pass

The JAXP XML Validation API provides three central classes:

- `SchemaFactory`: creates a schema from XSD.
- `Schema`: represents the compiled schema.
- `Validator`: checks an XML source against a schema.

The design should separate two stages. The initialization stage reads and compiles the XSD into a `Schema`; the document processing stage creates a new `Validator` from that schema and then performs validation.

`Schema` can be reused across threads. `Validator` holds mutable state during execution and is not guaranteed to be thread-safe or reentrant. Therefore, do not share one Validator across multiple concurrent requests; creating a separate Validator for each check is a clear way to manage its lifecycle.

## 2. Roles of SchemaFactory, Schema, and Validator

| Component | Responsibility | Appropriate lifecycle |
| --- | --- | --- |
| `SchemaFactory` | Reads and compiles XSD | Use during configuration loading; do not share concurrently without synchronization |
| `Schema` | Holds compiled schema | Long-lived reuse, including across threads |
| `Validator` | Checks an XML document | Create a new instance for each validation |

Example flow:

~~~text
XSD files
   |
   v
SchemaFactory
   |
   v
Schema (compiled, reusable)
   |
   +---- newValidator() --> Validator A --> XML request A
   |
   +---- newValidator() --> Validator B --> XML request B
   |
   +---- newValidator() --> Validator C --> XML request C
~~~

Do not recompile the same XSD for every request if the schema does not change. Compilation is usually more expensive than creating a Validator; reusing Schema avoids repeating that work.

## 3. XML Validation API available since Java 5

The types `javax.xml.validation.SchemaFactory`, `Schema`, and `Validator` belong to JAXP and have existed since Java 5. They remain the standard APIs used in modern Java.

Example initializing a factory for W3C XML Schema:

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
~~~

The constant `W3C_XML_SCHEMA_NS_URI` selects the XML Schema 1.0 language according to the JAXP provider. Do not confuse it with the target namespace of a specific XSD; this namespace URI identifies the schema language that the factory processes.

Having a standard JAXP API does not mean every provider has the same extended features. When depending on provider features or properties, verify the provider on the target runtime.

The code snippets focus on the API part being illustrated. When assembling into a complete class, add the corresponding imports, typically including `javax.xml.validation.*`, `javax.xml.XMLConstants`, `javax.xml.transform.*`, `javax.xml.transform.stream.StreamSource`, `org.xml.sax.*`, `org.xml.sax.helpers.*`, `javax.xml.parsers.*`, and `java.io.*`.

## 4. Compiling XSD once into a Schema

Example loading XSD from a file:

~~~java
File xsdFile = new File("schemas/order.xsd");
InputStream xsdInput = new FileInputStream(xsdFile);

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema;
try {
    StreamSource xsdSource = new StreamSource(xsdInput);
    xsdSource.setSystemId(xsdFile.toURI().toString());
    schema = factory.newSchema(xsdSource);
} finally {
    xsdInput.close();
}
~~~

`newSchema` parses and compiles the schema. If the XSD has syntax errors, structural errors, or cannot resolve required imports/includes, this process may fail with a `SAXException`.

After creating the Schema successfully, it can be stored in a shared service or configuration component. If the XSD changes, create a new Schema and replace the active version through a controlled deployment mechanism.

## 5. Creating a new Validator for each check

The `Schema.newValidator()` method creates a Validator bound to the compiled schema:

~~~java
Validator validator = schema.newValidator();
validator.validate(new StreamSource(xmlInputStream));
~~~

Each invocation should have a local Validator variable:

~~~java
public void validate(Schema schema, Source xml)
        throws SAXException, IOException {
    Validator validator = schema.newValidator();
    validator.validate(xml);
}
~~~

When the next request arrives, call `schema.newValidator()` again. Each Validator can maintain its own ErrorHandler, ResourceResolver, features/properties, and processing state for that check.

Do not store a Validator in a singleton field and use it for all requests. That can cause one request's state to affect another request and create races when multiple threads call it concurrently.

## 6. Why not share a Validator?

Validator has mutable configuration points:

- ErrorHandler receiving warning/error/fatal error.
- ResourceResolver handling external schema resources.
- Features and properties set on the instance.
- Execution state while validating a Source.

JAXP does not guarantee Validator to be thread-safe or reentrant. One validation might be reading a Source while another thread changes the handler or starts another validation on the same object.

Consequences can include flaky errors, diagnostics attached to the wrong request, or provider-dependent behavior. Creating a separate Validator eliminates this kind of shared state at the application layer.

## 7. Schema can be reused concurrently

Schema is a compiled object designed to be shared across multiple validations. A service can hold an immutable Schema in a final field:

~~~java
public final class OrderXmlValidator {
    private final Schema schema;

    public OrderXmlValidator(Schema schema) {
        if (schema == null) {
            throw new IllegalArgumentException("schema is null");
        }
        this.schema = schema;
    }

    public void validate(Source source)
            throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.validate(source);
    }
}
~~~

Each call to `validate` creates a new Validator, while all requests share the Schema.

Schema should only be replaced when the application actively loads a new schema version. Do not mutate the schema object per request; if schema configuration changes, create a new instance and publish it as a new configuration version.

## 8. SchemaFactory is also not an object to share arbitrarily

SchemaFactory can have mutable configuration such as ErrorHandler, ResourceResolver, and features/properties. The API does not guarantee SchemaFactory to be thread-safe or reentrant.

A simple workflow is to create the factory during initialization, configure and compile the schema on one thread, and then share only the created Schema. If multiple schemas must be compiled concurrently, create a separate factory per workflow or synchronize factory usage per provider.

Do not keep a singleton SchemaFactory and swap ResourceResolver per tenant while other threads are compiling schemas. One tenant's resolver can affect another tenant's compilation if state is shared.

## 9. Configuring a separate ErrorHandler for each Validator

ErrorHandler receives events:

- `warning`: warning, usually does not cause validation to fail.
- `error`: recoverable validation error.
- `fatalError`: critical error that prevents the parser/validator from continuing.

A fail-fast handler can rethrow error/fatal errors:

~~~java
final class FailFastErrorHandler implements ErrorHandler {
    public void warning(SAXParseException e) {
        // Ghi nhận cảnh báo theo policy.
    }

    public void error(SAXParseException e) throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
}
~~~

Attach the handler to the newly created Validator:

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(new FailFastErrorHandler());
validator.validate(source);
~~~

If the handler does not throw an exception in the error callback, the validator may continue and finish while the application must still check the collected error list. Do not rely solely on `validate` not throwing an exception if your handler chooses collect-all mode.

## 10. Collecting multiple errors or fail-fast?

There are two common policies:

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| Fail-fast | Throws exception immediately on error/fatalError | Request needs a quick valid/invalid decision |
| Collect-all | Records multiple errors then returns aggregated result | Document checkers, reporting errors to editors |

With collect-all, the handler stores `SAXParseException` instances in a collection dedicated to that validation pass. After validation, the application decides the document is valid when no error/fatal error has been recorded.

Do not share a mutable error list across Validators. Each check must have its own error list to avoid mixing diagnostics from multiple documents.

## 11. Per-validation ResourceResolver

`LSResourceResolver` lets you control how schema resources like import/include are resolved. A resolver can be configured on SchemaFactory during compilation and on Validator for references arising during validation.

~~~java
validator.setResourceResolver(resourceResolver);
~~~

The resolver should return only resources permitted by the application, such as schemas in a trusted directory or internal registry. Do not download arbitrary URLs supplied by external XML or XSD.

If each tenant has different schema imports, the resolver must be created or configured per tenant for the corresponding validation pass. A new Validator helps avoid having the previous request's resolver remain attached.

## 12. validate(Source) and Source types

`Validator.validate` accepts a `Source` object. Common forms:

| Source | Data |
| --- | --- |
| `StreamSource` | File, InputStream, Reader, or systemId |
| `SAXSource` | XMLReader and InputSource |
| `DOMSource` | Already-parsed DOM Node |
| `StAXSource` | StAX XMLStreamReader or XMLEventReader; available since Java 6 |

Example with StreamSource:

~~~java
StreamSource source = new StreamSource(xmlInputStream);
source.setSystemId("file:/input/order.xml");

Validator validator = schema.newValidator();
validator.validate(source);
~~~

SystemId provides a useful base URI for diagnostics and resolving relative resources. Do not set systemId from untrusted input if the resolver/parser could use it to access unexpected files or networks.

## 13. Managing ownership of Source and InputStream

Validator reads data from the Source, but the lifecycle of input streams must be defined at the calling layer. If the application opens an InputStream, the application should close it in finally or try-with-resources when targeting a Java 7+ baseline.

Java 5-compatible example:

~~~java
InputStream input = new FileInputStream(xmlFile);
try {
    StreamSource source = new StreamSource(input);
    source.setSystemId(xmlFile.toURI().toString());

    Validator validator = schema.newValidator();
    validator.validate(source);
} finally {
    input.close();
}
~~~

Do not rely on Validator to automatically close every stream provided by the caller. Closing a stream too early before validation completes will cause an IOException; failing to close it afterward will leak file descriptors or connections.

For streams taken from an HTTP request, clearly define which layer is responsible for closing the body stream to avoid double-closing or leaving resources open.

## 14. A new Validator does not automatically make the XML parser secure

Creating a separate Validator isolates validation state, but does not automatically prevent XXE or external resource access. If XML comes from users, the parser and resolver must be controlled.

One option is to create a SAXSource with a hardened XMLReader, then pass the source to Validator:

~~~java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
parserFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
parserFactory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
parserFactory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
parserFactory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

XMLReader reader = parserFactory.newSAXParser().getXMLReader();
InputSource input = new InputSource(xmlInputStream);
SAXSource source = new SAXSource(reader, input);

Validator validator = schema.newValidator();
validator.validate(source);
~~~

Features may depend on the parser provider. If a required security feature is unsupported, do not silently ignore the error and process untrusted XML. Fail closed or use a verified parser.

## 15. Blocking external DTD and schema access

Since Java 7, JAXP provides the properties `XMLConstants.ACCESS_EXTERNAL_DTD` and `XMLConstants.ACCESS_EXTERNAL_SCHEMA` to restrict external protocols. An empty string can be set to block external access by default:

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Validator also has a `setProperty` API; configure the corresponding properties on Validator when policy requires controlling resources during validation:

~~~java
Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

If an XSD needs valid imports/includes, instead of opening all external protocols, use `LSResourceResolver` to provide allow-listed resources. Test on the actual provider because property support can vary.

## 16. Security configuration when compiling schemas

SchemaFactory also needs to be configured before reading untrusted XSDs:

- Enable `XMLConstants.FEATURE_SECURE_PROCESSING`.
- Block external DTD/schema according to runtime capability.
- Provide an allow-list resolver for permitted imports/includes.
- Limit schema sources and document sizes.
- Do not let user-supplied XSDs arbitrarily read internal files or URLs.

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Java 7+:
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(xsdSource);
~~~

If the application only uses XSDs packaged with the program, they can be loaded from the classpath or a trusted deployment directory. If the schema has imports/includes, the resolver needs to map the allowed namespaces/locations accurately instead of enabling arbitrary network access.

## 17. Schema errors and XML instance errors differ

The two stages produce two groups of errors:

| Stage | Example | Result |
| --- | --- | --- |
| Compile XSD | Malformed XSD, invalid type/reference | Cannot create Schema |
| Validate XML | Missing element, wrong order, wrong attribute type | Document is invalid against Schema |

Compile example:

~~~java
Schema schema = factory.newSchema(xsdSource);
~~~

Validate example:

~~~java
Validator validator = schema.newValidator();
validator.validate(xmlSource);
~~~

Compiling the XSD successfully only proves the schema can be compiled. It does not prove every XML instance is valid. Conversely, XML being parseable does not mean it conforms to the XSD.

Keep schema compile errors in the configuration/deployment stage; keep instance validation errors in the document or request processing layer.

## 18. Validator.validate and exceptions

The `validate(Source)` method can throw:

- `SAXException`: XML/schema validation error or error from ErrorHandler.
- `IOException`: unable to read data from Source.

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(new FailFastErrorHandler());

try {
    validator.validate(xmlSource);
    return true;
} catch (SAXException e) {
    return false;
} catch (IOException e) {
    throw new IllegalStateException("Cannot read XML input", e);
}
~~~

The example above illustrates the fail-fast policy; in a real application, preserve diagnostics/causes to return appropriate errors. Do not turn every IOException into "invalid XML": the source may lose connection or a file may be unreadable, which is an I/O error distinct from content errors.

If ErrorHandler chooses collect-all instead of throwing, inspect the collection after validation to decide whether it is valid.

## 19. Do not share mutable ErrorHandlers or resolvers

Even when creating a new Validator, stateful handlers/resolvers can still be shared accidentally:

~~~java
// Tránh dùng chung một mutable collection giữa nhiều request.
final List errors = new ArrayList();
~~~

If requests share an error list, diagnostics will mix and races can arise. Create a new ErrorHandler along with a new collection for each Validator.

Resolvers also need to be designed with request/tenant scope. If a resolver is immutable and thread-safe, it can be reused; if it holds per-request state or access permissions, create a separate instance or synchronize explicitly.

Do not store user information or sensitive data in shared objects just because Schema can be shared.

## 20. Should Validator be reused via reset or pooling?

JAXP provides `Validator.reset()` to restore the Validator to its initial state per the implementation's contract. However, reset does not make Validator thread-safe and does not allow two validations to run concurrently on the same instance.

Creating a new Validator for each check is the easy-to-understand default choice and reduces the risk of configuration leaks across requests. If the system has very high throughput and pooling is desired:

- Each Validator may only be borrowed by one thread at a time.
- Reset or reconfigure per an explicit contract before returning it to the pool.
- Do not retain the previous request's ErrorHandler, resolver, or properties.
- Test with the real provider and workload.
- Measure performance before adding a pool; do not optimize based on assumptions.

Do not share a Validator in a pool without an exclusive lease. A pool only manages sequential reuse; it does not make the object concurrent-safe.

## 21. Service pattern using a shared Schema and per-validation Validator

Example of a service holding an immutable Schema, creating a new Validator and a separate ErrorHandler for each request:

~~~java
public final class XmlValidationService {
    private final Schema schema;

    public XmlValidationService(Schema schema) {
        if (schema == null) {
            throw new IllegalArgumentException("schema is null");
        }
        this.schema = schema;
    }

    public void validate(InputStream xml, String systemId)
            throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.setErrorHandler(new FailFastErrorHandler());

        StreamSource source = new StreamSource(xml);
        source.setSystemId(systemId);

        validator.validate(source);
    }
}
~~~

The service can be used concurrently if Schema has been safely published and any other shared dependencies are also thread-safe. Each call creates a local Validator, so no validation state is shared.

The caller remains responsible for closing the InputStream. If strong XXE protection is needed, replace StreamSource with a SAXSource containing a hardened XMLReader or use a safely parsed DOM.

## 22. API version milestones to remember

| API/feature | Java version |
| --- | --- |
| `javax.xml.validation.SchemaFactory`, `Schema`, `Validator` | Java 5 |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Java 5 |
| `StAXSource` | Java 6 |
| `XMLConstants.ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` | Java 7 |
| try-with-resources and `StandardCharsets` | Java 7 |

If a module requires code to run on Java 5, do not use StAXSource, ACCESS_EXTERNAL_*, or try-with-resources in compatible snippets. You can use SAXSource with a configured parser, close streams with finally, and use an allow-list resolver using available APIs.

For modern Java applications, prefer JAXP's external-access properties and verify the actual parser/provider. Clearly document the JDK baseline in the build to avoid accidentally using APIs absent in the deployment runtime.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Compiling XSD per request | Repeated overhead | Compile once and reuse Schema |
| Sharing Validator across threads | Races and mixed state | Create a new Validator for each check |
| Thinking Schema is also not thread-safe | Unnecessary schema recreation | Reuse Schema per JAXP contract |
| Sharing mutable SchemaFactory | Resolver/features from one compile affect another | Create separate factory or synchronize during compile |
| Not configuring ErrorHandler | Missed or inconsistent error handling | Set an explicit handler for each Validator |
| Sharing an error list across requests | Mixed diagnostics and races | Create a separate collection for each validation |
| Not closing InputStream | File descriptor/connection leak | Define caller stream ownership and closing |
| Thinking a new Validator automatically prevents XXE | Parser can still access external resources | Harden parser and resolver |
| Opening external schema to all URLs | SSRF or unintended file read | Block external access and use an allow-list |
| Confusing XSD compile errors with XML instance errors | Wrong layer reported and hard to operate | Separate the two stages and two error types |
| Pooling Validator without exclusive lease | Multiple requests still share object concurrently | Only one borrower per instance at a time |
| Using Java 7 APIs in Java 5 code | Fails to compile on older baseline | Document version milestones and choose compatible APIs |

## 24. Practice exercises

**Exercise 1 — Compile once.** Load an XSD into a Schema during service initialization. Call validate multiple times and verify the schema is not recompiled for each XML.

**Exercise 2 — Separate Validator.** Write a service holding a final Schema. Each request calls newValidator(), attaches a separate ErrorHandler, and validates a Source.

**Exercise 3 — Concurrent execution.** Send multiple valid/invalid XMLs through the service from multiple threads. Verify each request has its own Validator and error list.

**Exercise 4 — ErrorHandler.** Write a fail-fast handler and a collect-all handler. Compare the number of recorded errors and semantics when validation finishes.

**Exercise 5 — Resolver.** Create an XSD with include/import. Write an LSResourceResolver that only allows namespaces/locations in an allow-list; reject external URLs.

**Exercise 6 — Source ownership.** Validate from File, InputStream, SAXSource, and DOMSource. Clearly document who opens and who closes resources in each case.

**Exercise 7 — XXE.** Create XML referencing an external entity. Harden XMLReader and verify the parser does not read external files or URLs.

**Exercise 8 — Version compatibility.** Compile the example against a Java 5 baseline and compare with a Java 7+ configuration using ACCESS_EXTERNAL_DTD/SCHEMA. Note which features are absent in the older baseline.

**Exercise 9 — Pool evaluation.** Measure the cost of creating a new Validator versus an exclusive pool. Choose a pool only if metrics and tests prove reset/configuration do not leak state.

## 25. Takeaways

- Compile XSD into Schema once during configuration; reuse Schema across many checks.
- Create a new Validator for each validation to isolate ErrorHandler, ResourceResolver, and processing state.
- Schema can be shared concurrently; Validator is neither thread-safe nor reentrant.
- SchemaFactory is also not guaranteed to be thread-safe; avoid changing resolver/features on a factory in concurrent use.
- Set an explicit ErrorHandler to choose fail-fast or collect-all; each request gets its own diagnostics.
- `validate(Source)` can throw SAXException and IOException; distinguish invalid XML from source read errors.
- StreamSource, SAXSource, and DOMSource are input options; StAXSource has existed since Java 6.
- The caller must manage the lifecycle of any InputStream/Reader it opens.
- Creating a new Validator does not replace XXE protection; harden the parser, control resolvers, and block external access per policy.
- FEATURE_SECURE_PROCESSING has existed since Java 5; ACCESS_EXTERNAL_DTD/SCHEMA since Java 7.
- Pooling Validators is only appropriate when each instance is borrowed exclusively, properly reset/reconfigured, and benchmarked to prove benefit.
- Separate schema compilation errors from instance validation errors for accurate operations and diagnostics.

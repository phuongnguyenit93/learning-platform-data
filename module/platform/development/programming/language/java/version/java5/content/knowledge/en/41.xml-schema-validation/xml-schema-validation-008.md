# Thread-Safe Schema Sharing vs. Non-Thread-Safe Validator

## 1. Context and objectives

When an application validates many XML documents against the same set of XSD rules, compiling the schema repeatedly for every document wastes time and resources. JAXP separates this process into two stages:

1. Use `SchemaFactory` to compile one or more XSD sources into a `Schema` object.
2. Create a `Validator` from `Schema` to check each XML document.

Sharing boundaries are critical in multi-threaded applications:

- `Schema` is an immutable and thread-safe object; it can be compiled once and shared across many threads.
- `Validator` is neither thread-safe nor reentrant; do not share a single instance concurrently across multiple validation passes.
- `SchemaFactory` is not guaranteed to be thread-safe; use it during initialization or synchronize schema compilation.

Therefore, the common pattern is to keep a shared `Schema` and call `schema.newValidator()` to create a separate `Validator` for each check. This is the `javax.xml.validation` API available since Java 5 and remains the appropriate organization in modern Java applications.

After this lesson, you will be able to:

- Distinguish the roles of `SchemaFactory`, `Schema`, and `Validator`.
- Compile an XSD once and reuse `Schema`.
- Safely share `Schema` across multiple threads.
- Avoid sharing `Validator` or `SchemaFactory` concurrently.
- Configure `ErrorHandler` and resolvers per validation pass.
- Handle XSD imports/includes along with system IDs and base URIs.
- Choose an appropriate `Source` and design resource lifecycles.
- Establish protections when schemas or XML come from untrusted sources.

## 2. Three objects with different lifecycles

| Object | Role | How to manage |
| --- | --- | --- |
| `SchemaFactory` | Reads and compiles XSD. | Use during schema creation/update; do not share concurrently without synchronization. |
| `Schema` | Holds compiled rule set. | Immutable, thread-safe; can be shared across requests. |
| `Validator` | Checks a document against Schema. | Holds configuration and processing state; create separately per validation or only reuse sequentially under control. |

This can be visualized as:

~~~text
XSD files
   |
   v
SchemaFactory -- compile once --> Schema (shared, immutable)
                                  |       |       |
                                  v       v       v
                              Validator Validator Validator
                                  |       |       |
                               XML A   XML B   XML C
~~~

`Schema` describes the compiled set of rules and does not hold result state for individual documents. `Validator` performs a single check and can take its own `ErrorHandler`, `LSResourceResolver`, and properties. Therefore, one request's state should not affect another request by sharing a Validator.

## 3. Compiling Schema once

For XML Schema 1.0, create a factory using the standard schema language URI:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import org.xml.sax.SAXException;

public static Schema loadSchema(File xsdFile)
        throws SAXException, IOException {
    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    InputStream input = new FileInputStream(xsdFile);
    try {
        StreamSource source = new StreamSource(input);
        source.setSystemId(xsdFile.toURI().toString());

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        return factory.newSchema(source);
    } finally {
        input.close();
    }
}
~~~

`newSchema(Source)` reads and compiles the XSD; if the schema is invalid or unprocessable, the operation can throw `SAXException`. Compilation should happen at application startup or when the schema version is updated, not repeated on every request.

`setSystemId()` supplies the base URI for the XSD source. This is important if the schema has `xs:include` or `xs:import` using a relative `schemaLocation`. Omitting system ID can prevent the provider from locating relative auxiliary schemas.

The example above uses APIs available since Java 5. In production code, declare specific exceptions that can occur, manage XSD sources from trusted configuration, and do not catch overly broad `Exception`.

### 3.1. Schemas with multiple include/import files

An XSD can reference other schemas:

~~~xml
<xs:include schemaLocation="common-types.xsd"/>
<xs:import namespace="urn:catalog" schemaLocation="catalog-types.xsd"/>
~~~

- `xs:include` combines schemas with the same target namespace according to XML Schema rules.
- `xs:import` references a schema belonging to a different namespace.
- A relative `schemaLocation` is resolved based on the base URI of the source schema.

Setting the exact system ID on each `StreamSource` helps the provider locate related resources. If schemas are packaged in the classpath or loaded from a document repository, provide an appropriate system ID and a resolver with an explicit policy.

Do not assume every import resides on the current filesystem. An application may need an `LSResourceResolver` to map namespaces/locations to approved resources. The resolver for compilation is configured on `SchemaFactory`:

~~~java
factory.setResourceResolver(trustedSchemaResolver);
Schema schema = factory.newSchema(rootSchemaSource);
~~~

Allow only known dependent schemas. Do not automatically fetch arbitrary URLs sent by documents or requests.

### 3.2. Compiling multiple schema sources

JAXP allows passing a `Source` array into `newSchema(Source[])` when compiling a set of related schemas. Sources need appropriate system IDs to handle include/import relationships. Multiple sources belonging to the same schema set must follow XML Schema namespace and composition rules; do not arbitrarily combine incompatible XSDs.

For simple schemas, `newSchema(Source)` is usually easier to understand. Use the multi-source overload when the schema model and document distribution explicitly require it.

## 4. Schema can be shared across multiple threads

After successful compilation, `Schema` offers no operations to mutate the rule set. The API documentation specifies `Schema` as immutable and thread-safe; multiple threads can concurrently call `newValidator()` on a single instance.

Example of a service holding a schema in a final field:

~~~java
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.Source;
import java.io.IOException;
import org.xml.sax.SAXException;

public final class XmlValidationService {
    private final Schema schema;

    public XmlValidationService(Schema schema) {
        if (schema == null) {
            throw new IllegalArgumentException("schema is required");
        }
        this.schema = schema;
    }

    public void validate(Source xml)
            throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.validate(xml);
    }
}
~~~

Each call to `validate()` creates a new Validator. Multiple threads can call this method concurrently because they only read the `schema` field and each pass gets its own Validator instance.

There is no need to recompile the XSD inside `validate()`. If the schema does not change, keep the same `Schema` instance for the service's lifetime.

## 5. Validator is neither thread-safe nor reentrant

`Validator` has state such as `ErrorHandler`, `LSResourceResolver`, features, and properties. The API does not guarantee a Validator can be used concurrently by multiple threads; it is also not designed for nested calls on the same instance.

Dangerous example:

~~~java
// Không dùng chung instance này cho nhiều thread.
private final Validator sharedValidator = schema.newValidator();

public void validate(Source xml) throws Exception {
    sharedValidator.validate(xml);
}
~~~

If two requests call the method concurrently, both can operate on the same Validator. Internal state and handlers/resolvers can conflict; outcomes can be nondeterministic or produce timing-dependent errors.

### 5.1. Correct approach: create a Validator for each check

~~~java
public void validate(Source xml) throws SAXException, IOException {
    Validator validator = schema.newValidator();
    validator.validate(xml);
}
~~~

This is the preferred default option. Creating a Validator from a compiled Schema is usually much cheaper than recompiling the XSD, while keeping clear state boundaries.

If each validation needs its own ErrorHandler, configure it on the new instance before calling validate:

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(requestErrorHandler);
validator.validate(xml);
~~~

Do not swap the handler on a shared Validator while another request is validating.

### 5.2. Do not call validate nestedly on the same Validator

Do not use callbacks or ErrorHandlers to call `validate()` again on the very Validator currently processing the current document. A Validator is not reentrant; nested calls can corrupt processing state.

If a callback needs to validate another XML document, create a new Validator from the same Schema and manage its lifecycle separately. This also avoids mixing error state between the two documents.

## 6. SchemaFactory also requires separate management

`SchemaFactory` is a factory holding configuration and state during compilation. The API does not guarantee thread-safety. Do not share a mutable factory across multiple threads concurrently to call `newSchema()`, `setFeature()`, or `setResourceResolver()`.

Simple model:

- Create SchemaFactory during schema initialization.
- Configure features, properties, and resolvers before compiling.
- Compile the Schema.
- Keep the Schema for reuse.
- Do not keep SchemaFactory as a singleton used concurrently by requests.

If the system needs to recompile schemas by version, create a separate factory for the reload task or synchronize all usage of the factory. Do not let normal requests alter factory configuration themselves.

## 7. ErrorHandler and validation outcomes

`Validator.validate()` can throw `SAXException` if the XML is invalid against the schema or encounters XML processing errors, and `IOException` when reading the source hits an I/O error. To record errors per request, install an `ErrorHandler` on the separate Validator:

~~~java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

public final class FailFastErrorHandler implements ErrorHandler {
    public void warning(SAXParseException e) throws SAXException {
        // Có thể ghi nhận warning theo chính sách ứng dụng.
    }

    public void error(SAXParseException e) throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
}
~~~

Usage example:

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(new FailFastErrorHandler());
validator.validate(xmlSource);
~~~

The handler above fails fast on errors/fatal errors. Another application may collect multiple errors instead of throwing immediately, but it must clearly define when a document is considered invalid. Do not treat `validate()` finishing without an exception as sufficient if a custom handler swallowed validation errors.

ErrorHandler should be a separate instance per validation pass, or immutable/thread-safe if intentionally shared. Do not write request error state into a shared collection without synchronization.

## 8. ResourceResolver and dependent schema resources

`LSResourceResolver` is used to resolve schema resources. Two stages must be distinguished:

- When compiling XSD, configure the resolver on `SchemaFactory` to handle import/include.
- When validating, a resolver can be configured on `Validator` if validation needs to resolve external resources per the provider and schema contract.

The resolver must enforce an allowlist of namespaces, system IDs, or known internal resources. Do not fetch arbitrary resources from URLs in untrusted XML; doing so can enable SSRF, local file reads, or loading unauthorized schemas.

If all XSDs are packaged in the application, known system IDs can be mapped to classpath resources or an internal repository. Returning `null` usually lets the provider use the default resolution mechanism; do so only when that fallback has been evaluated and permitted. For resources outside the allowlist, reject explicitly rather than silently allowing external access.

## 9. Choosing Source and stream lifecycles

`Validator.validate(Source)` accepts common Source forms:

| Source | When suitable |
| --- | --- |
| `StreamSource` | Having an InputStream, Reader, or system ID. |
| `SAXSource` | Application needs to configure SAX parser and event pipeline. |
| `DOMSource` | XML has already been parsed into a DOM. |

With `StreamSource`, pass an InputStream/Reader managed by the application and close it at the right time. If the source has include/import or relative paths, set the system ID. With `DOMSource`, the DOM document should be created using a namespace-aware parser:

~~~java
DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
~~~

For XML with namespaces, parsing a DOM without namespace awareness can lose namespace information needed for validation. Do not reuse a DOM being mutated by another thread during validation.

Stream validation example:

~~~java
StreamSource xmlSource = new StreamSource(xmlInputStream);
xmlSource.setSystemId(documentUri);

Validator validator = schema.newValidator();
validator.validate(xmlSource);
~~~

Clearly define who owns and closes `xmlInputStream`. `Validator` does not replace the application's stream lifecycle management.

## 10. Security when compiling and validating

A shared Schema does not mean every schema or XML is trustworthy. Points to control:

- Only compile XSDs from approved sources.
- Enable `XMLConstants.FEATURE_SECURE_PROCESSING` when supported by the provider and check for configuration errors.
- Use an allowlist resolver for import/include.
- Configure the XML parser against external entity and external DTD access per system requirements.
- Limit document size, depth, and processing resources according to parser/provider capabilities.
- Do not let arbitrary input XML decide external schemas that the validator is permitted to load.

`XMLConstants.FEATURE_SECURE_PROCESSING` belongs to JAXP and has existed since Java 5. The JAXP properties `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` were added in JAXP 1.5/Java 7; do not include them in code requiring Java 5 execution. On modern runtimes, configure these external-access properties to an allowlist or empty string if the application needs no external access, and verify provider support.

Do not ignore exceptions when enabling security features. If the environment requires restricting external access yet the provider does not support the necessary configuration, fail closed or use a supported parser/provider; do not silently continue with a weaker configuration.

## 11. Sequential Validator reuse and pooling

Creating a new Validator for each validation is usually the easiest option to control. If measurements show Validator creation cost is significant, pooling Validators can be considered, provided each instance is exclusively leased by one thread for the duration of the validation and returned afterward.

A pool must:

- Never grant the same Validator to two concurrent requests.
- Handle exceptions and error state before returning an instance.
- Reset or reconfigure handlers/resolvers/properties per request.
- Not return an instance if its post-error state cannot be determined.
- Have bounded pool size and a clear wait policy.

`Validator.reset()` can restore configuration to the implementation's initial state, but one should not assume it preserves custom handlers/resolvers. If using a pool, read the target runtime's API contract and reconfigure everything needed after reset. Do not pool merely on the assumption that creating a Validator is slow.

Do not use `ThreadLocal<Validator>` as a default way to avoid sharing. Thread-locals can retain resources for a long time, cause state leaks between sequential requests on the same thread, and be hard to manage when the application uses thread pools. If reuse is genuinely needed, a pool with exclusive leases usually clarifies the lifecycle better.

## 12. Updating Schema versions

A compiled Schema is immutable. When the XSD changes, create a new Schema and publish the new version for subsequent requests; do not attempt to mutate the old Schema.

A service can hold a reference to the current Schema and swap the reference after successful compilation. Publish the new schema only after compilation and testing complete; in-flight requests can continue using the old instance while new requests use the new instance. If multiple business versions coexist, manage Schemas by version key and do not accidentally overwrite the cache.

Do not delete or close a Schema currently in use by requests; Schema does not have a close lifecycle like a stream. Reclaiming relies on references and garbage collection once no requests hold the object.

## 13. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| Both Schema and Validator can be shared concurrently. | Schema is thread-safe; Validator is neither thread-safe nor reentrant. |
| Each XML requires recompiling the XSD. | Compile Schema once then create a new Validator for each check. |
| SchemaFactory is thread-safe because it is a factory. | Not guaranteed by API; do not share a mutable factory concurrently. |
| ErrorHandler can be swapped per request on a shared Validator. | Handler state can conflict; create a separate Validator. |
| Calling validate nestedly on the same Validator is safe. | Validator is not reentrant; create another instance for nested checks. |
| Schema import/include always finds relative files. | Needs appropriate base URI/system ID and resolver. |
| A shared Schema automatically protects against malicious XSD. | Schema source, external access, and resolver still must be controlled. |
| Resolvers do not affect security. | Resolvers can open file/network access; use allowlists and configure parsers. |
| Validator automatically closes every InputStream provided by the application. | The application must define and enforce stream ownership/closing. |
| Pooling Validators is always faster. | Consider only after measurement; requires exclusive leases, reset, and reconfiguration. |
| ACCESS_EXTERNAL_SCHEMA is available in Java 5. | Belongs to JAXP 1.5/Java 7; clearly note version boundaries. |

## 14. Self-check exercises

**Question 1.** Which object should be compiled once and shared across multiple threads?

**Answer:** `Schema`, because this object is immutable and thread-safe.

**Question 2.** Why should a single Validator not be shared across multiple concurrent requests?

**Answer:** Validator is not thread-safe; processing state, handlers, and resolvers can conflict.

**Question 3.** Should SchemaFactory be shared as a singleton to compile XSDs in parallel?

**Answer:** Not by default. SchemaFactory is not guaranteed to be thread-safe; create separate instances or synchronize compilation.

**Question 4.** Why must a system ID be set on an XSD StreamSource?

**Answer:** So the provider has a base URI to resolve relative schemaLocations in xs:include and xs:import.

**Question 5.** When is a separate ErrorHandler needed for each Validator?

**Answer:** When needing to collect or transform errors per request; configuring the handler on a separate Validator avoids state leakage.

**Question 6.** Should Validators be pooled?

**Answer:** Only after benchmarks prove a benefit; each instance must be leased exclusively and properly reset/reconfigured.

**Question 7.** Can ACCESS_EXTERNAL_SCHEMA be used in Java 5?

**Answer:** No. It belongs to JAXP 1.5/Java 7; Java 5 needs other compatible protections and an appropriate provider.

## Key takeaways

Compile the XSD using SchemaFactory once into a Schema and then share Schema across threads. Schema is immutable and thread-safe; Validator is neither thread-safe nor reentrant, so create a separate Validator for each validation. SchemaFactory is also not guaranteed to be thread-safe and should be confined to initialization/reload phases. Configure ErrorHandler, resolver, and Source per task; set system ID for schemas with import/include; control external resources and parsers according to JAXP version. Pool Validators only after measurement and ensuring exclusive leases.

### References

- [Java SE API — Schema](https://docs.oracle.com/javase/8/docs/api/javax/xml/validation/Schema.html): immutability, thread-safety, and creating Validators.
- [Java SE API — Validator](https://docs.oracle.com/javase/8/docs/api/javax/xml/validation/Validator.html): thread-safety/reentrancy limits, validate, resolver, and reset.
- [Java SE API — SchemaFactory](https://docs.oracle.com/javase/8/docs/api/javax/xml/validation/SchemaFactory.html): schema compilation, features, properties, and resource resolver.
- [Java SE API — XMLConstants](https://docs.oracle.com/javase/8/docs/api/javax/xml/XMLConstants.html): namespace URI, secure processing, and external-access properties.
- [W3C XML Schema](https://www.w3.org/XML/Schema): XML Schema specification and include/import relationships.

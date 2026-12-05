# SchemaFactory and Selecting a Schema Language

## 1. What problem does SchemaFactory solve?

Parsing XML only confirms that a document has well-formed XML syntax. A document can still parse successfully yet miss required elements, use wrong data types, or violate published business constraints.

JAXP provides `javax.xml.validation.SchemaFactory` to select a schema language and compile a schema into a `Schema` object. From a Schema, the application creates a `Validator` to check individual XML documents.

Common workflow:

1. Choose a language identifier suitable for the data contract.
2. Create a SchemaFactory for that language.
3. Configure provider, security, resolver, and error handler.
4. Compile one or more schema sources into a Schema.
5. Create a Validator and validate XML instances.

The `javax.xml.validation` API was introduced in Java 5 and remains the standard API in modern Java. This lesson focuses on selecting a schema language and provider, without assuming every engine supports the same standard.

## 2. Distinguishing parser, SchemaFactory, Schema, and Validator

| Component | Responsibility |
|---|---|
| XML parser | Reads XML and checks well-formedness |
| `SchemaFactory` | Selects provider/language and compiles schema |
| `Schema` | Represents compiled schema, creates Validator |
| `Validator` | Checks an XML source against Schema |
| `LSResourceResolver` | Controls import/include and schema resources |
| `ErrorHandler` | Receives warnings/errors during compilation or validation |

XML can be well-formed yet invalid according to an XSD. For example, closing tags match, but a monetary amount element contains letters while the schema requires decimal.

SchemaFactory does not automatically scan directories to find all files with the .xsd extension. The application must choose a language identifier and provide an explicit schema source, or intentionally use schema location hints with an appropriate trust policy.

## 3. Language identifier for W3C XML Schema

For W3C XML Schema, JAXP defines the language identifier as the constant `XMLConstants.W3C_XML_SCHEMA_NS_URI`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
```

The value of the constant is:

```text
http://www.w3.org/2001/XMLSchema
```

This is a URI identifying the schema language, not a URL to download an XSD or a path to a schema file.

Three types of URIs must be distinguished:

- Language identifier selects the language for SchemaFactory.
- Target namespace in an XSD identifies the XML vocabulary that the schema describes.
- System ID of a Source specifies the base URI for resolving relative import/include references.

Confusing these three URI types often leads to provider discovery errors or failure to resolve schema dependencies.

## 4. Creating a SchemaFactory for XML Schema

Minimal example:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema = factory.newSchema(new File("schema.xsd"));
```

`newSchema(File)` is a convenient way when the XSD is in a file. A `Source` can be passed to compile a schema from a file, stream, or DOM.

If no provider is found supporting the language identifier, `newInstance` may throw `IllegalArgumentException`. Do not catch this error and silently skip validation; it is a deployment configuration error that should be detected early.

## 5. Selecting a schema language according to the data contract

SchemaFactory is designed around a provider mechanism. The default JDK does not support every schema language.

| Language | Commonly used language identifier | Support capability |
|---|---|---|
| W3C XML Schema | `http://www.w3.org/2001/XMLSchema` | JDK's JAXP provider supports XSD 1.0 |
| RELAX NG XML syntax | `http://relaxng.org/ns/structure/1.0` | Requires a provider supporting RELAX NG |
| Schematron | No default support in JDK's SchemaFactory | Requires a separate engine |
| JSON Schema | Not an XML schema language | Use a separate JSON Schema validator |

Passing a URI to `newInstance` does not mean the default JDK supports the corresponding language. The provider must be installed and registered properly.

If a product uses only XSD, explicitly choose XSD and verify the provider at startup. If RELAX NG or another language is needed, confirm the provider and version across all environments.

## 6. Do not select a schema language based on file extension

File extensions are only a naming convention. A file with the .xsd extension can still have syntax errors or use features unsupported by the provider. A file with a different name can still contain a valid schema.

Do not infer the language solely from the file name. Let application configuration determine the language identifier, while the provider validates the content during compilation.

This keeps deployments independent of extensions and avoids automatically picking the wrong validator when the system supports multiple schema types.

## 7. Distinguishing XSD 1.0 and XSD 1.1

XSD 1.0 and XSD 1.1 use the same W3C XML Schema language identifier. The URI passed to `SchemaFactory.newInstance` is not enough to request XSD 1.1.

The JAXP provider built into the JDK supports XML Schema 1.0. If a schema uses XSD 1.1 features such as assertions, an external provider supporting XSD 1.1 is required and the specific version/edition must be verified.

Do not infer that upgrading Java to a newer version automatically makes the default provider support XSD 1.1. Language capability depends on the implementation/provider.

When multiple teams provide schemas, publish the permitted XSD version and validate schemas in the build/deployment pipeline.

## 8. Provider discovery and deployment environments

`SchemaFactory.newInstance(language)` uses the JAXP provider lookup mechanism. The provider can come from runtime configuration, service provider configuration, or the platform's default implementation.

This is important when running the same application across multiple environments:

- The classpath or module path may contain additional providers.
- ClassLoader can affect which provider is found.
- External providers may support different languages/versions.
- The production runtime may differ from development machines if dependencies are not packaged consistently.

Do not assume the provider is always the same if the classpath or runtime image changes. You can log the selected factory class name and verify schema capabilities at startup.

## 9. Specifying a specific provider when needed

JAXP has an overload that allows specifying the provider class name and ClassLoader:

```java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI,
        "com.example.xml.CustomSchemaFactory",
        Thread.currentThread().getContextClassLoader());
```

The class name in the example is a placeholder for a real provider deployed with the application. The provider must be present and JAXP-compatible.

This overload was added after Java 5. Code that must run on Java 5 should only use `newInstance(String)` and the runtime's corresponding provider mechanism.

Pin a provider only when there is a reason regarding version, features, or reproducibility. Check license, security update schedule, and compatibility before bringing an external provider into production.

## 10. Checking whether a language identifier has provider support

Support can be checked before compiling:

```java
String language = XMLConstants.W3C_XML_SCHEMA_NS_URI;

if (!SchemaFactory.isSchemaLanguageSupported(language)) {
    throw new IllegalStateException(
            "XML Schema provider is not available");
}

SchemaFactory factory = SchemaFactory.newInstance(language);
```

This check confirms there is a provider supporting the language identifier. It does not prove a specific schema is valid, nor that the provider supports every feature or XSD version the application requires.

To confirm the version, compile a representative schema using that version's features and run tests against the exact production provider.

## 11. Compiling a schema from Source

When a schema comes from multiple sources or needs a system ID attached, use `Source`:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;

StreamSource source = new StreamSource(
        new File("schema/order.xsd"));

Schema schema = factory.newSchema(source);
```

`StreamSource(File)` sets the system ID from the file so relative import/include paths have a base URI.

If creating a StreamSource from a Reader or InputStream, explicitly set the system ID when the schema has relative dependencies:

```java
StreamSource source = new StreamSource(reader);
source.setSystemId(
        "file:/opt/app/schema/order.xsd");

Schema schema = factory.newSchema(source);
```

In real code, manage closing the Reader/InputStream with try-with-resources (Java 7+) or finally according to the target Java level. The source must remain available while the provider reads and compiles the schema.

## 12. Multiple schema sources and schema composition

Multiple Sources can be passed to `newSchema(Source[])` when the schemas form a valid set:

```java
import java.io.File;
import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamSource;

Source[] sources = {
    new StreamSource(new File("schema/common.xsd")),
    new StreamSource(new File("schema/order.xsd")),
    new StreamSource(new File("schema/customer.xsd"))
};

Schema schema = factory.newSchema(sources);
```

Passing multiple Sources does not replace XSD target namespace and include/import rules.

With XSD, `xs:include` usually combines schemas with the same target namespace (or chameleon include), while `xs:import` brings in a schema from a different namespace. Maintain proper dependency structure instead of grouping files arbitrarily.

## 13. Resolving xs:include and xs:import

When compiling an XSD, the provider may need to load resources referenced via include/import. `LSResourceResolver` lets the application control finding and supplying those resources.

Common scenarios:

- The main schema imports a shared schema's namespace.
- The schema includes a file in the same directory.
- The schema is packaged in the classpath or an archive.
- The application only allows schemas from an approved registry or directory.

Do not let untrusted schemas freely request external URLs. The resolver can map namespace/system IDs to controlled resources, reject resources outside the allowlist, and return clear errors.

If external schemas are not needed, configure blocking external access and do not provide a resolver that permits arbitrary access.

## 14. Configuring LSResourceResolver

`SchemaFactory.setResourceResolver` accepts an `LSResourceResolver`. Example of a resolver rejecting external resources by throwing an error instead of letting the provider resolve them automatically:

```java
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSException;
import org.w3c.dom.ls.LSResourceResolver;

factory.setResourceResolver(new LSResourceResolver() {
    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {
        throw new LSException(
                LSException.PARSE_ERR,
                "External schema resource is not allowed");
    }
});
```

In the DOM LS API, returning `null` usually lets the default resolution mechanism continue. Therefore, do not return null when policy requires blocking external resources.

Production resolvers typically map systemId/namespaceURI to validated local resources, check paths against traversal, and disallow arbitrary URLs. Combine with external access restrictions for defense in depth.

## 15. ErrorHandler during schema compilation

`SchemaFactory.setErrorHandler` lets the application control warnings and errors when reading/compiling a schema:

```java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

factory.setErrorHandler(new ErrorHandler() {
    public void warning(SAXParseException e) throws SAXException {
        System.err.println("Schema warning: " + e.getMessage());
    }

    public void error(SAXParseException e) throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
});
```

`SAXParseException` can provide the system ID, line number, and column number to locate the error. Do not just log a generic "schema invalid" message if pipeline diagnostics are needed.

Distinguish warnings from errors according to policy. If warnings must also fail the build, apply that policy explicitly in the handler.

## 16. Compiling a Schema and creating a Validator

Once SchemaFactory creates a Schema, use the Schema to create a Validator:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

Schema schema = factory.newSchema(new File("schema/order.xsd"));

Validator validator = schema.newValidator();
validator.validate(new StreamSource(new File("order.xml")));
```

If the XML is invalid against the schema, validation typically throws `SAXException`. Errors reading the source may throw `IOException`. Do not turn both into a generic message: IOException may be due to an unreadable file, while SAXException may be due to invalid data or a parser/provider error.

A Schema can be used to create multiple Validators for different documents.

## 17. SchemaFactory, Schema, and Validator have different thread-safety

Do not assume every object in the validation API has the same thread-safety:

| Object | Usage |
|---|---|
| SchemaFactory | Do not share concurrently; create separately when compiling/configuring |
| Schema | Thread-safe; can be shared to create Validators |
| Validator | Not thread-safe; create a separate instance for each validation or worker |

A common pattern is to compile the schema once at startup, keep a shared Schema, and create a new Validator for each validation.

Do not keep a singleton Validator to validate multiple requests concurrently. The resolver, error handler, and properties attached to the Validator also need to be configured appropriately for that use.

## 18. Distinguishing language selection, compilation, and validation errors

| Stage | Error example | How to handle |
|---|---|---|
| Provider/language selection | No provider found supporting the URI | Check dependencies, discovery, and language identifier |
| Schema compilation | Malformed XSD, unresolved import, unsupported version | Check schema, system ID, resolver, and provider |
| Instance validation | XML fails content model, type, or constraint | Return validation error for input data |
| Reading source | Missing file permissions, stream error | Handle IOException and data source |

Do not retry with a different language identifier just to bypass an error. Choosing the wrong language can cause the document to be checked against completely different rules.

## 19. XML instances should not decide the trusted schema

XML can contain `xsi:schemaLocation` and `xsi:noNamespaceSchemaLocation` to suggest schema locations. These are hints in the document, not a trusted source for the application to automatically download arbitrary URLs.

In systems with security boundaries, the application should select schemas from controlled configuration or a registry. Do not let input data decide which schema is loaded and used to validate itself.

The zero-argument `SchemaFactory.newSchema()` can create a Schema using schema location hints from an instance per the JAXP mechanism. Use this approach only when trust policy and resource resolution are clearly designed; services should usually compile an explicitly configured schema and then validate instances with that Schema.

## 20. Protecting schema compilation

Schemas can contain include/import and external references. When compiling untrusted schemas, enable secure processing and restrict external access:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5+ (Java 7+): chặn truy cập ngoài mặc định.
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

The `ACCESS_EXTERNAL_*` properties belong to JAXP 1.5 and are not present in Java 5/6. For applications that must run on Java 5/6, use the corresponding provider features and a controlled resolver; test security settings on the actual provider.

If the schema needs internal import/include, do not open all network protocols. Use an allowlist resolver providing packaged or approved resources.

## 21. Protecting the parser reading XML instances as well

Securing SchemaFactory does not automatically secure every parser reading XML instances. If Validator receives a StreamSource, the provider may create its own parser; if the application passes a SAXSource or DOMSource, the parser/DOM may have been created beforehand.

For untrusted XML, control the parser and input source:

- Disable DTD/external entities according to policy.
- Disable XInclude if not needed.
- Enable secure processing.
- Limit input size, depth, and resources according to parser capabilities.
- Prevent external entities from accessing files or the network.
- Test XXE/entity expansion payloads on the production provider.

If building a DOM yourself, configure DocumentBuilderFactory securely before parsing. If using SAXSource, create an XMLReader with corresponding security features and pass it into the Source. Schema validation and parser hardening are two separate configuration layers.

## 22. Creating a shared Schema in an application

Because Schema can be shared, a suitable pattern is compiling during service initialization:

```java
import java.io.File;
import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXException;

public final class XmlValidationService {
    private final Schema schema;

    public XmlValidationService(File xsdFile)
            throws SAXException {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        this.schema = factory.newSchema(xsdFile);
    }

    public void validate(File xmlFile)
            throws IOException, SAXException {
        Validator validator = schema.newValidator();
        validator.validate(new StreamSource(xmlFile));
    }
}
```

Each call to validate creates a separate Validator. If an error handler, resource resolver, or external access restriction is needed for each Validator, configure the new instance before validating.

In high-request systems, Schemas can be cached by schema version or tenant policy. Do not cache a Validator shared across threads.

## 23. Schema versioning and data compatibility

Choosing a schema language is only the first step; schemas also change across versions. Applications need to define:

- Which schema versions are accepted for each API/event.
- How to select the schema according to the contract version.
- How long old schemas are supported during migration.
- Backward/forward compatibility rules.
- How to handle documents that have not declared a version.
- How to pin the provider and language version in build/deployment.

Do not use a single shared Schema to validate all versions if content models differ. Use a registry or map from version → compiled Schema, bound the cache, and allow only published versions.

When changing a schema, run compatibility tests against real data and consumers before rollout.

## 24. Benchmarking and selecting a provider

Performance depends on schema size, number of imports/includes, XML size, provider, and workload. Do not conclude which provider is faster from a single small microbenchmark.

Measure separately:

- Discovery and SchemaFactory creation time.
- Schema compilation time.
- Validation time for a document.
- Cost of creating a Validator.
- Memory holding the Schema and cache.
- Throughput when validating in parallel with separate Validators.
- Behavior when a schema is invalid or import dependencies are slow.

Compiling a schema is usually more expensive than creating a Validator, so caching Schemas by configuration/version is a common choice. Caches must have bounds and invalidation when schema or provider config changes.

## 25. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Passing a file path instead of a language URI | Provider not found | Use `XMLConstants.W3C_XML_SCHEMA_NS_URI` |
| Confusing target namespace with language identifier | Wrong schema language selected | Distinguish language URI and business namespace |
| Selecting schema by .xsd extension | Wrong assumptions about content/version | Select language from config and compile schema |
| Assuming default JDK supports RELAX NG | newInstance fails | Install the corresponding provider |
| Assuming URI distinguishes XSD 1.0 and 1.1 | Using a provider that lacks feature support | Check provider version |
| Letting XML instance choose trusted schema | Unintended external schema download | Select schema from registry/config |
| Not setting system ID for stream schema | Relative import/include does not resolve | Set a stable system ID |
| Opening external schema access broadly | SSRF or external resource read | Secure processing, access restriction, and allowlist resolver |
| Sharing SchemaFactory or Validator concurrently | Non-thread-safe behavior | Separate factory for compile, separate Validator for validate |
| Compiling schema on every request | Wastes CPU and adds latency | Cache Schema by version/config |
| Ignoring ErrorHandler | Hard to diagnose invalid schema location | Log system ID, line, and column |
| Treating XML parsing as schema validation | Structurally invalid XML still gets accepted | Run Validator |
| Treating SchemaFactory security as parser security | XML instances can still suffer XXE | Harden the instance-reading parser separately |
| Using XSD 1.1 with a 1.0-only provider | Compile error or missing assertions | Choose an XSD 1.1 provider and test thoroughly |

## 26. Practice exercises

**Context:** A service receives XML orders from multiple partners. Each partner publishes a schema and may upgrade versions per contract.

### Exercise A — Selecting the language identifier

1. Create a SchemaFactory with `XMLConstants.W3C_XML_SCHEMA_NS_URI`.
2. Confirm the provider selected in the runtime environment.
3. Try an unsupported language identifier.
4. Explain why .xsd is not a language identifier.
5. Distinguish language URI, target namespace, and system ID.

### Exercise B — Compiling and validating

1. Compile an XSD into a Schema.
2. Create a Validator from the Schema.
3. Validate a valid XML document.
4. Validate XML with wrong data types or missing required elements.
5. Distinguish SAXException and IOException.

### Exercise C — XSD version and provider

1. Determine whether the provider supports XSD 1.0 or 1.1.
2. Try a schema with an XSD 1.1 assertion if the provider allows it.
3. Confirm the same language URI does not auto-select the version.
4. Pin a provider when the environment needs a specific implementation.
5. Record the provider/version in deployment.

### Exercise D — Import/include and security

1. Create a main schema importing a common schema.
2. Set the system ID to resolve relatively.
3. Configure an allowlist LSResourceResolver.
4. Enable secure processing and restrict external access.
5. Test a schema referencing an external URL and verify it is blocked.

### Exercise E — Reuse and concurrency

1. Compile the Schema once at service startup.
2. Validate multiple XMLs using separate Validators.
3. Run multiple concurrent requests.
4. Do not share a Validator across threads.
5. Measure compilation time, Validator creation time, and validation time.

**Completion criteria:** select the right language identifier/provider, distinguish XSD versions, compile schemas properly, resolve dependencies under control, validate with separate Validators, and protect both schemas and XML instances.

## 27. Key takeaways

- `SchemaFactory` selects the schema provider/language and compiles a schema into a `Schema`.
- W3C XML Schema uses the language identifier `XMLConstants.W3C_XML_SCHEMA_NS_URI`.
- Language identifier differs from target namespace and Source system ID.
- The .xsd extension does not determine language or version on its own.
- The built-in JDK provider supports XSD 1.0; XSD 1.1 requires a provider with explicit support.
- RELAX NG requires an appropriate provider; Schematron and JSON Schema are not supported by default by the built-in SchemaFactory.
- Use `SchemaFactory.newInstance(String)` for provider discovery; pin the provider when deployment requires a fixed implementation.
- Set the system ID on Source if the schema has relative include/import references.
- Use `LSResourceResolver` to control schema dependencies; do not let untrusted documents load arbitrary URLs.
- `Schema` can be shared; create a separate `Validator` for each validation/thread.
- Distinguish provider/language errors, schema compilation errors, instance validation errors, and I/O errors.
- Enable secure processing and restrict external access; hardening the XML instance parser is a separate configuration layer.
- Cache Schema by version/configuration, do not cache a shared Validator.
- `javax.xml.validation` has been an API since Java 5 and still applies in modern Java.

### Standard references

- [Java SE API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Java SE API — Schema](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Schema.html)
- [Java SE API — Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html)
- [Java SE API — LSResourceResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/w3c/dom/ls/LSResourceResolver.html)
- [Java SE API — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html)
- [W3C — XML Schema 1.0](https://www.w3.org/TR/xmlschema-1/)
- [W3C — XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/)
- [JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html)

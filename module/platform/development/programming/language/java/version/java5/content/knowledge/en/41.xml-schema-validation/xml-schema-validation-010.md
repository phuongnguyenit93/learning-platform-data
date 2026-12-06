# Restricting External DTDs and Schemas for Secure Validation

## 1. Security boundaries when processing XML

XML parsers, XSD compilers, and validators can access external resources if configuration allows. An untrusted XML or XSD document can contain references to local files, internal URLs, DTDs, external entities, or schema imports/includes.

Common risks:

- XXE (XML External Entity): the parser reads unexpected external entities.
- SSRF: the parser accesses HTTP endpoints or internal services at data-controlled URIs.
- Local file disclosure: local file contents leak into output or error messages.
- Entity expansion: DTDs create huge expanded entity strings, exhausting CPU/memory.
- External schema loading: the document requests loading an XSD from a caller-controlled URL or location.
- XInclude or other reference mechanisms: the parser opens additional resources outside the input data scope.

Three separate stages must be protected: parsing XML instances, compiling schemas, and validating instances. Securing one stage does not automatically configure safety for the remaining stages.

The code snippets focus on the configuration being explained. When assembling into a complete class, add appropriate imports from `javax.xml.*`, `javax.xml.parsers.*`, `javax.xml.stream.*`, `javax.xml.validation.*`, `javax.xml.transform.*`, `org.xml.sax.*`, `org.w3c.dom.*`, `org.w3c.dom.ls.*`, and `java.io.*`.

## 2. How do external DTD, entity, and external schema differ?

| Component | Role | Risk if uncontrolled |
| --- | --- | --- |
| DTD | Declares XML structure and entities | External subsets, external entities, and entity expansion |
| General entity | Substitutes content within the document | File/URL reads or data expansion |
| Parameter entity | Entity used inside a DTD | Loads additional DTDs or creates expansion chains |
| XSD import/include | Loads other schema definitions | External URL/file access during compile or validate |
| xsi:schemaLocation | Hints schema location from XML instance | Can cause processor to search schemas from untrusted data |
| XInclude | Merges other XML resources into the document | External resource access if enabled |

XML Schema does not require the application to allow DTDs. For many modern APIs, the appropriate policy is to disallow DOCTYPE, block external entities, and use only schemas preselected and trusted by the application.

## 3. Deny-by-default principle

For user-supplied XML, by default you should:

1. Disallow DOCTYPE if business logic does not need DTDs.
2. Block external general entities and external parameter entities.
3. Block access to external DTDs and external schemas via protocols.
4. Do not trust schemaLocation sent by the document.
5. Allow schema imports/includes only from an internal allow-list.
6. Bound input size, processing time, and entity expansion limits.
7. If a required security setting is not supported by the provider, stop processing.

Do not re-enable external access just to make a failing document pass validation. If the system genuinely needs an auxiliary DTD or XSD, map it to a managed trusted resource.

## 4. FEATURE_SECURE_PROCESSING does not replace all controls

JAXP has the `XMLConstants.FEATURE_SECURE_PROCESSING` feature to request that the implementation apply secure processing limits. This feature has existed since Java 5.

Example:

~~~java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
~~~

Secure processing is useful to enable restricted processing mode per the implementation. However, it should not be treated as an absolute block on all external DTDs/schemas. Also configure external-access properties, parser features, and appropriate resolvers.

Specific limits such as entity expansion count, entity size, or document depth can depend on the JDK/provider. Test on the exact deployment runtime rather than assuming every provider uses the same thresholds.

## 5. ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA

JAXP provides two properties to restrict permitted access protocols:

- `XMLConstants.ACCESS_EXTERNAL_DTD`: controls external DTD and external entity protocols.
- `XMLConstants.ACCESS_EXTERNAL_SCHEMA`: controls external schemas, such as schema import/include or schemas referenced from instances.

An empty string `""` means no external protocols are allowed under that property. Protocols such as `file`, `http`, or `https` can be specified, but broad protocol allow-lists can still grant excessive access; prefer resolvers mapping to specific resources.

These two properties belong to JAXP 1.5 and exist in Java 7 and later. Do not use them in code that must compile on Java 5/6; on older baselines, rely on verified parser features/providers and resolvers.

## 6. Configuring SchemaFactory when compiling XSD

SchemaFactory can read DTDs or schemas referenced by an XSD via import/include. Policy must be set before calling `newSchema`:

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5: Java 7+
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(trustedXsdSource);
~~~

If the XSD has valid imports/includes, configure an allow-list resolver and supply trusted schema content through the resolver. Empty external access properties prevent the processor from opening resources by protocol itself; resources supplied by the resolver need to be checked under a separate policy.

Do not call the zero-argument `newSchema()` with untrusted XML instances if you do not want the processor to auto-discover schemas from `xsi:schemaLocation` hints. Compile an application-selected schema beforehand and pass that Schema into the validation flow.

## 7. Configuring Validator when validating instances

Validator can also process external DTDs or schemas depending on the Source and provider. Configure policy on each newly created Validator:

~~~java
Validator validator = schema.newValidator();

validator.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5: Java 7+
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

validator.validate(xmlSource);
~~~

Do not assume properties on SchemaFactory automatically apply to Validator, or properties on Validator automatically configure an already-created parser. Each object at each stage has its own configuration boundary.

If XML was parsed into a DOM beforehand, the parser creating the DOM needs to be hardened independently. If Validator receives a SAXSource or StAXSource, the reader inside the source also needs a security policy.

## 8. Hardening DocumentBuilderFactory for DOM

When using DOM, configure DocumentBuilderFactory before creating DocumentBuilder and parsing data:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

// JAXP 1.5: Java 7+
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(untrustedInput);
~~~

The `disallow-doctype-decl` feature is a common Xerces feature and not mandatory for every parser provider to support. If policy requires disallowing DOCTYPE yet the provider does not support this feature, do not ignore the configuration error and continue parsing.

`setXIncludeAware(false)` may also be unsupported by some providers; if policy requires XInclude to be disabled, handle configuration failure as a security initialization error and do not proceed with an unknown configuration.

`setExpandEntityReferences(false)` does not replace blocking external entities. It affects how DOM represents entity references; the parser still needs to be configured not to access external resources.

## 9. Hardening SAX XMLReader

When using SAXSource, configure XMLReader first and then pass the hardened reader into Source:

~~~java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
parserFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

XMLReader reader = parserFactory.newSAXParser().getXMLReader();
reader.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
reader.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
reader.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
reader.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

// JAXP 1.5: Java 7+
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

SAXSource source = new SAXSource(reader, inputSource);
Validator validator = schema.newValidator();
validator.validate(source);
~~~

If XMLReader does not accept a required feature/property, configuration must fail clearly. Do not catch and ignore `SAXNotRecognizedException` or `SAXNotSupportedException` while still processing untrusted XML.

Using SAXSource is useful when wanting to control the parser instead of letting Validator parse a StreamSource itself.

## 10. Controlling StAX XMLInputFactory

If using StAXSource, configure XMLInputFactory before creating the reader:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();
inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
inputFactory.setProperty(
        "javax.xml.stream.isSupportingExternalEntities",
        Boolean.FALSE);
inputFactory.setXMLResolver(new XMLResolver() {
    public Object resolveEntity(String publicId,
                                String systemId,
                                String baseURI,
                                String namespace)
            throws XMLStreamException {
        throw new XMLStreamException("External XML resources are disabled");
    }
});

XMLStreamReader streamReader =
        inputFactory.createXMLStreamReader(untrustedInput);
StAXSource source = new StAXSource(streamReader);

Validator validator = schema.newValidator();
validator.validate(source);
~~~

StAX uses its own properties to disable DTDs and external entities. The external entities property name is widely used by StAX providers; verify the actual provider and fail closed if policy requires it yet the property is unsupported.

Disabling entity replacement is not synonymous with blocking opening external resources. DTDs/external entities must be disabled and XMLResolver controlled if a resolver is registered.

## 11. XMLResolver and LSResourceResolver

Resolvers appear at different layers:

| Resolver | API | Job |
| --- | --- | --- |
| `EntityResolver` / `EntityResolver2` | SAX | Resolves external entities/DTDs |
| `XMLResolver` | StAX | Resolves external XML resources |
| `LSResourceResolver` | DOM Load/Save and JAXP validation | Resolves XSD import/include or schema resources |

A resolver is not an automatically safe filter. The callback body needs to check namespace, publicId, systemId, baseURI, and resource type against an allow-list.

Return only application-managed resources. Do not download arbitrary URLs simply because XML or XSD supplied a syntactically valid systemId.

## 12. Why returning null from a resolver can be unsafe?

In many XML resolver contracts, returning `null` means the resolver did not handle the resource and the parser can continue with the default resolution mechanism. That can allow file or network access to the original systemId.

Therefore, if policy is to reject non-allow-listed resources:

- Do not use `return null` as a way to represent deny.
- Return allow-listed content from a trusted source.
- For rejected resources, throw an appropriate error per the resolver API or return a controlled empty source per a tested contract.
- Test that the provider does not fall back to network/file access when the resolver rejects.

For example, with SAX EntityResolver, a SAXException can be thrown:

~~~java
public InputSource resolveEntity(String publicId, String systemId)
        throws SAXException, IOException {
    InputStream approved = lookupApprovedDtd(systemId);
    if (approved == null) {
        throw new SAXException("External DTD is not allowed");
    }

    InputSource source = new InputSource(approved);
    source.setPublicId(publicId);
    source.setSystemId(systemId);
    return source;
}
~~~

This is an allow-list illustration. The `lookupApprovedDtd` method must only read from a defined registry or internal resource; it must not open a caller-supplied systemId.

If policy forbids all DOCTYPEs, enable the feature disallowing DOCTYPE on the parser; the resolver above is an additional control layer when an input format is permitted to use allow-listed DTDs. The resolver does not replace the feature disallowing DOCTYPE.

## 13. Allow-listing XSD import/include

An XSD can reference other schemas using `xs:include` or `xs:import`. If these schemas are valid dependencies, there is no need to enable access to all URLs.

Known namespace/systemId pairs can be mapped to packaged resources:

~~~java
public LSInput resolveResource(
        String type,
        String namespaceURI,
        String publicId,
        String systemId,
        String baseURI) {
    if ("urn:orders:common".equals(namespaceURI)
            && "common.xsd".equals(lastPathSegment(systemId))) {
        return loadClasspathSchema("/xsd/common.xsd", publicId,
                systemId, baseURI);
    }

    throw new LSException(
            LSException.PARSE_ERR,
            "Schema resource is not allow-listed");
}
~~~

`loadClasspathSchema` is an application helper returning an LSInput with appropriate byte stream, publicId, systemId, and baseURI. The example requires imports from `org.w3c.dom.ls` and handling resource loading errors.

Register the same immutable resolver on the factory during compilation and on Validator for the check pass:

~~~java
LSResourceResolver resolver = new AllowListSchemaResolver(schemaRegistry);
factory.setResourceResolver(resolver);
Schema schema = factory.newSchema(trustedXsdSource);

Validator validator = schema.newValidator();
validator.setResourceResolver(resolver);
~~~

If the resolver holds per-request or per-tenant state, create a separate instance for that scope. Do not share a mutable resolver across concurrent requests if it is not thread-safe.

Do not check only a suffix like `common.xsd` if multiple paths can share the same name. The allow-list should rely on normalized trusted resource identifiers, namespace URIs, and an application-managed mapping. Do not concatenate baseURI with systemId and open an arbitrary URL.

## 14. External schema location supplied by XML instance

XML can contain:

~~~xml
<order
    xmlns="urn:orders"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="urn:orders https://example.invalid/order.xsd">
  ...
</order>
~~~

`xsi:schemaLocation` is a schema location hint. If the application lets the processor select schemas based on instance hints, untrusted documents can control which resources are downloaded.

Safer approach:

1. The application selects a trusted schema by document type/endpoint.
2. Compile that schema beforehand.
3. Create a Validator from the selected Schema.
4. Block external schema access by default.
5. Supply only necessary schema imports/includes via an allow-list resolver.

Do not take a schema URL from an XML instance and download it directly without checking permissions, protocol, host, and content.

## 15. XInclude is also a resource access path

XInclude allows XML to reference and merge content from other resources. If the application does not need XInclude, disable it on DocumentBuilderFactory:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setXIncludeAware(false);
~~~

Do not assume blocking external DTDs automatically disables XInclude. This is a separate parser feature requiring its own policy.

If business logic needs XInclude, allow only controlled sources via resolvers and restrict protocols/paths. Test with both file URIs and HTTP URIs to confirm no access outside the allow-list.

## 16. Entity expansion and resource limits

Even when external access is blocked, internal DTD/entity expansion can still exhaust resources if the parser allows it. A small document can produce a very large amount of expanded content.

Measures:

- Disallow DOCTYPE if DTDs are not needed.
- Enable secure processing.
- Use entity expansion and entity size limits supported by the JDK/provider.
- Limit input bytes before parsing.
- Limit processing time and concurrent requests.
- Limit structural depth or size if the parser provides corresponding properties.

Processing limit property names can vary by JDK/provider. Record the runtime version and test limits on the exact deployment environment; do not treat a single configuration figure as a portable guarantee across all parsers.

## 17. SchemaFactory, Validator, and parser need the same policy

The following table shows configuration points per layer:

| Class | Main controls |
| --- | --- |
| DocumentBuilderFactory | DTD, entities, XInclude, external access when parsing DOM |
| SAXParserFactory/XMLReader | DTD, external entities, external access when parsing SAX |
| XMLInputFactory | DTD and external entities when parsing StAX |
| SchemaFactory | External DTD/schema when compiling XSD |
| Validator | External DTD/schema and resolver when validating |

An application may use DOMSource, StreamSource, SAXSource, or StAXSource. Regardless of the path, know which parser actually reads bytes/characters and which object performs external resolution.

Do not configure a DocumentBuilderFactory and assume a Validator receiving a StreamSource automatically uses that factory. If wanting to control a specific parser, pass a safely parsed DOMSource or a SAXSource/StAXSource with a configured reader.

## 18. Handling configuration errors by the fail-closed principle

Security APIs can report errors when a provider does not recognize a feature/property:

- `ParserConfigurationException` when creating a parser that does not support required settings.
- `SAXNotRecognizedException` or `SAXNotSupportedException` when XMLReader does not support a feature/property.
- `SAXException` when parsing or a resolver rejects a resource.
- `SAXNotSupportedException`/corresponding config exception when SchemaFactory does not support a feature/property.
- `IllegalArgumentException` or provider configuration exception when an attribute/property is not recognized.

If a security requirement is mandatory, do not catch and ignore it. Log the specific provider and failed property, and do not pass the XML to further processing.

Environment/configuration errors can be distinguished from invalid XML to return appropriate messages, yet neither may lead to processing data when the security policy has not been applied.

## 19. Java versions and compatibility

| API/feature | Version milestone |
| --- | --- |
| JAXP `SchemaFactory`, `Schema`, `Validator` | Java 5 |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Java 5 |
| Common DOM/SAX parser features | Provider-dependent; check on runtime |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | Java 7 |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | Java 7 |
| `StAXSource` and StAX API in JAXP | Java 6 |
| `DocumentBuilderFactory.setAttribute` for JAXP external-access properties | Java 7+ |

On a Java 5/6 baseline, do not call ACCESS_EXTERNAL_* because these constants do not exist yet. Use parsers/providers with features blocking DOCTYPE/external entities, allow-list resolvers, and fail-closed testing.

With modern Java, still configure explicit policy rather than relying on per-JDK/provider defaults. Upgrading the JDK does not replace defining which XML resources are permitted to be accessed.

## 20. Required security test suite

A regression test suite should have dedicated fixtures:

| Fixture | Expectation |
| --- | --- |
| Valid XML, no DTD | Parses/validates successfully |
| XML with DOCTYPE | Rejected if policy forbids DTD |
| External general entity pointing to file | Does not read file |
| External entity pointing to HTTP | Makes no outbound request |
| External parameter entity | Blocked |
| Billion Laughs/entity expansion | Rejected or resource-limited |
| XSD import from allow-list | Compiles successfully |
| XSD import URL outside allow-list | Rejected, no fallback |
| xsi:schemaLocation pointing to arbitrary URL | Does not auto-load external schema |
| XInclude pointing to file/HTTP | Disabled or blocked by resolver policy |
| Very deep/very large XML | Bounded per resource policy |
| Provider lacking support for required property | Initialization fails clearly |

Do not check only for exceptions. For SSRF tests, use a mock HTTP server or request counter to verify the parser makes no connection. For local files, use a non-sensitive fixture and verify its contents do not appear in results/logs.

## 21. Safe logging and error responses

XML error messages can contain systemId, URLs, filenames, line/column, or snippets of input data. Do not return stack traces or internal paths to clients.

Internal logs should include:

- Document type code and request ID.
- Failing stage: parser, schema compile, or validation.
- Provider/JDK version when needed for diagnostics.
- Resolver resource code allow-listed or rejected.
- Line/column and error type, if containing no sensitive data.

Do not log the entire XML, tokens, referenced file contents, or URLs with query strings containing credentials. Redact systemId and sensitive information before logging.

## 22. Secure deployment workflow

An XML Schema validation pipeline can be organized as follows:

1. Load XSD from a trusted resource.
2. Configure SchemaFactory with secure processing, external access policy, and an allow-list resolver.
3. Compile XSD into Schema.
4. When receiving a request, bound input size.
5. Parse with a hardened parser or create Source from a hardened reader.
6. Create a new Validator from Schema.
7. Configure external access, resolver, and ErrorHandler for Validator.
8. Validate XML.
9. Map validation errors into business results; configuration/security errors must be recorded separately.
10. Close streams and resources per proper ownership.

Schema can be reused; stateful Validators and parsers should be created per appropriate usage scope. Do not share mutable objects across requests if the API/provider does not guarantee thread-safety.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling only FEATURE_SECURE_PROCESSING | External access may still need its own policy | Set ACCESS_EXTERNAL_* and harden parser |
| Hardening only DocumentBuilderFactory yet validating StreamSource | Validator may parse via a different path | Configure Validator or pass a hardened Source |
| Configuring only SchemaFactory | XML instances can still reference external resources | Configure Validator and parser |
| Resolver returning null on rejection | Provider may fall back to default resolution | Throw error or return tested deny source |
| Trusting xsi:schemaLocation | Client controls which schema gets loaded | Select Schema from trusted configuration |
| Allowing all HTTP/HTTPS schemas | SSRF and loading external content | Block by default, allow-list specific resources |
| Using setExpandEntityReferences(false) as sole measure | External entities can still be accessed | Disable DOCTYPE/entities and external access |
| Not disabling XInclude | Parser can load external resources via another path | Disable or use allow-list resolver |
| Ignoring setFeature/setProperty errors | Runtime continues with weaker policy than expected | Fail closed |
| Not limiting entity expansion/size | DoS via CPU or memory | Processing limits and input quotas |
| Logging raw XML or systemId | Leaks data, file paths, credentials | Redact and log resource codes |
| Using ACCESS_EXTERNAL_* in Java 5 | Does not compile | Mark Java 7+; older baselines use provider features/resolvers |

## 24. Practice exercises

**Exercise 1 — Disable DOCTYPE.** Configure a DOM parser to reject documents containing DOCTYPE. Test both valid XML without DTD and XML with external entities.

**Exercise 2 — Block external DTD.** Create XML referencing an external DTD via file URI and HTTP URI. Verify the parser does not read the file or issue an HTTP request.

**Exercise 3 — Protect XSD compilation.** Set ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA on SchemaFactory on Java 7+. Try an XSD importing a URL outside the allow-list.

**Exercise 4 — Allow-list resolver.** Create a main XSD importing an internal schema. Write an LSResourceResolver returning only packaged resources; when encountering another systemId, throw an error instead of returning null.

**Exercise 5 — Protect Validator.** Create a new Validator and set external-access properties. Compare validating from StreamSource with SAXSource having a hardened XMLReader.

**Exercise 6 — StAX.** Disable SUPPORT_DTD and external entities on XMLInputFactory. Verify provider behavior when properties are unsupported.

**Exercise 7 — Entity expansion.** Use an entity expansion fixture in an isolated test environment. Verify the parser rejects DOCTYPE or applies resource limits before consuming excessive resources.

**Exercise 8 — Schema location.** Send XML with xsi:schemaLocation pointing to a dummy URL. Verify the application still uses the preselected Schema and does not access that URL.

**Exercise 9 — Fail closed.** Simulate a provider not supporting a required security feature. Ensure the application does not continue parsing/validating with a weaker configuration.

**Exercise 10 — SSRF regression.** Use a local HTTP listener in tests and an external entity pointing to the listener. Assertions must verify the listener receives zero requests.

## 25. Takeaways

- XML parser, SchemaFactory, and Validator are three boundaries needing separate security configuration.
- FEATURE_SECURE_PROCESSING is helpful but does not replace external-access policies and resolvers.
- ACCESS_EXTERNAL_DTD blocks external DTD/entity protocols; ACCESS_EXTERNAL_SCHEMA controls external schemas. These two properties have existed since Java 7.
- Disallow DOCTYPE if business logic does not need DTDs; disable external general/parameter entities and XInclude per policy.
- setExpandEntityReferences(false) does not automatically prevent parsers from accessing external entities.
- Schema imports/includes require allow-listing specific resources; a resolver returning null can allow default fallback.
- Do not trust xsi:schemaLocation sent by XML instances; select Schema from trusted configuration.
- Hardening must be applied to whichever parser actually reads data: DOM, SAX, or StAX.
- Bound input size, entity expansion, depth, and processing time to reduce DoS risks.
- If a required feature/property is unsupported, fail closed instead of ignoring exceptions.
- Test file access, HTTP SSRF, external DTD/schema, entity expansion, XInclude, and resolver behavior.
- For Java 5/6, use verified provider features and resolvers; do not call ACCESS_EXTERNAL_* which only exist from Java 7 onward.

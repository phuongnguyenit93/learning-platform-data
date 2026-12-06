# LSResourceResolver and External Resource Resolution

## 1. Why control resources when validating XML Schema?

An XML Schema can reference other schemas using xs:import or xs:include. An order schema might import shared types from another namespace, or include a file defining types in the same namespace. When compiling a schema, the processor needs to locate and read the referenced resources.

If the processor is left to automatically access every schemaLocation, the application can become network-dependent, load the wrong schema version, or access unexpected resources. Untrusted schemas can also request reading URLs or paths that the application did not intend to allow.

Java provides LSResourceResolver in the org.w3c.dom.ls package. JAXP allows attaching a resolver to SchemaFactory and Validator so the application controls how XML resources are found and supplied. This API has existed since Java 5 and remains useful in modern Java.

This lesson focuses on:

- The role of LSResourceResolver when handling import/include.
- The meanings of type, namespaceURI, publicId, systemId, and baseURI.
- How to return an LSInput with a byte stream or character stream.
- Building an allowlist catalog instead of downloading arbitrary URLs.
- Distinguishing returning null from rejecting a resource.
- Attaching a resolver to SchemaFactory and Validator.
- Combining the resolver with external resource access restrictions.
- Stream management, error handling, thread safety, and testing.

## 2. Import and include in XML Schema

A schema can split definitions for reuse:

- xs:include brings another schema into the same target namespace, or uses a schema without a declared target namespace under chameleon include rules.
- xs:import references schema components belonging to a different namespace.
- The schemaLocation attribute usually indicates the system identifier of the schema to load.

Example of an order schema importing a shared namespace:

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:c="urn:example:common"
    targetNamespace="urn:example:orders"
    xmlns:o="urn:example:orders"
    elementFormDefault="qualified">

  <xs:import
      namespace="urn:example:common"
      schemaLocation="common.xsd"/>

  <xs:element name="order">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="customerId" type="c:CustomerId"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

The imported schema can declare a type:

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:common"
    xmlns:c="urn:example:common">

  <xs:simpleType name="CustomerId">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
    </xs:restriction>
  </xs:simpleType>
</xs:schema>
~~~

When compiling the order schema, the provider needs to locate common.xsd. The resolver lets the application map that reference to a controlled resource, such as a file on the classpath or an internal catalog.

## 3. What does LSResourceResolver do?

LSResourceResolver is a callback that the XML processor invokes when it needs a resource external to the current document. The interface has one method:

~~~java
public LSInput resolveResource(
        String type,
        String namespaceURI,
        String publicId,
        String systemId,
        String baseURI);
~~~

The parameters provide context about the requested resource. The resolver can return an LSInput containing the resource content. If it returns null, the processor is allowed to continue with the default resolution mechanism.

The resolver does not validate the schema itself and does not replace SchemaFactory. It only decides what content is used when the processor needs to read a referenced resource.

## 4. Meaning of the five parameters

| Parameter | Meaning | Common usage |
| --- | --- | --- |
| type | Type of resource to resolve | Identify XML Schema resources |
| namespaceURI | Namespace URI of the resource | Map namespace to an internal schema |
| publicId | Public identifier if any | Preserve metadata when creating LSInput |
| systemId | Referenced system identifier | Look up catalog entry by identifier |
| baseURI | Base URI of the resource containing the reference | Understand context of a relative systemId |

For XML Schema, type is typically the XML Schema namespace URI: http://www.w3.org/2001/XMLSchema.

namespaceURI is usually helpful when handling import. For include, the namespace value may reflect the referenced schema's namespace or may not suffice to distinguish every case; therefore, do not rely solely on namespace if the catalog has multiple schemas.

systemId can be a relative URI such as common.xsd, or an absolute URI. baseURI indicates which resource contains the reference, helping understand how a relative URI is interpreted.

Do not assume every parameter is always non-null. The resolver must check before calling equals(), parsing URIs, or building catalog keys.

## 5. systemId and baseURI are not the same value

Suppose the root schema has the system identifier:

https://schemas.example.test/orders/orders.xsd

and imports:

common.xsd

The processor may call the resolver with systemId as common.xsd and baseURI as the root schema's URI. This pair of values indicates where the relative reference originated.

If the resolver returns the shared schema, assign a stable system identifier to LSInput, for example:

https://schemas.example.test/orders/common.xsd

The system identifier of the returned resource gives nested references in that schema an appropriate base URI. If only a byte stream is returned without setting systemId, subsequent imports/includes may not resolve as expected.

A secure catalog should map allowed references to known canonical identifiers. Do not concatenate baseURI + systemId as strings and open an arbitrary URL.

## 6. Returning LSInput

LSInput describes the data source that the XML processor will read. The interface supports multiple ways of providing content:

| Property | Role |
| --- | --- |
| byteStream | Provides data as bytes via InputStream |
| characterStream | Provides characters via Reader |
| stringData | Provides XML content as a String |
| systemId | System identifier of the resource |
| publicId | Public identifier |
| baseURI | Base URI used to resolve relative systemIds |
| encoding | Encoding of the byte/character source |
| certifiedText | Informational flag per the DOM LS contract |

In applications, byteStream is usually appropriate when schemas live in the classpath or a resource repository. Open a fresh stream for each callback; do not keep an already-read or closed InputStream and reuse it.

A characterStream can be returned if content has already been decoded into characters. If using a byte stream, let the XML parser read the BOM/XML declaration or set the proper encoding when the source lacks reliable encoding information.

## 7. Why is an allowlist catalog safer than loading arbitrary URLs?

A resolver can be written in two ways:

- Map a set of known namespaces/systemIds to internal resources.
- Open whatever systemId the schema requests.

The second approach creates a large attack surface. An untrusted schema can reference internal addresses, local files, or metadata services that the process has permission to access.

An allowlist catalog permits only an approved set of resources. For example, namespace urn:example:common is mapped only to a schema packaged in the application. Any systemId not in the catalog is rejected.

Do not use new URL(systemId).openStream() as the default behavior. If business requirements genuinely require fetching remote schemas, separate policies for protocol, host, path, timeout, size, redirects, and content verification are required.

## 8. Distinguishing returning null from rejecting a resource

The LSResourceResolver contract specifies:

- Return LSInput: the resolver supplied the resource.
- Return null: let the processor try the default resolution mechanism.

Therefore, null does not mean "deny". If the application wants a strict allowlist, returning null for an unknown URI can accidentally allow the provider to access the network or filesystem.

With a fail-closed policy, throw LSException when a request is not in the catalog. The provider may wrap callback errors in another exception, so tests need to verify that schema compilation actually fails and no access outside the catalog occurs.

Return null only when the application intentionally allows fallback for a specific group of resources and has configured corresponding external access restrictions.

## 9. Example resolver by namespace and systemId

The resolver below permits only the schema common.xsd belonging to namespace urn:example:common. The resource is read from the classpath instead of a URL supplied by the XML document.

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.URISyntaxException;
import org.w3c.dom.ls.LSException;
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public class CatalogResourceResolver
        implements LSResourceResolver {

    private static final String XSD_TYPE =
            "http://www.w3.org/2001/XMLSchema";

    private static final String COMMON_NAMESPACE =
            "urn:example:common";

    private static final String COMMON_SYSTEM_ID =
            "https://schemas.example.test/orders/common.xsd";

    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {

        boolean isSchema = XSD_TYPE.equals(type);
        boolean isCommonNamespace =
                COMMON_NAMESPACE.equals(namespaceURI);

        boolean isKnownLocation =
                isKnownLocation(systemId, baseURI);

        if (isSchema && isCommonNamespace && isKnownLocation) {
            InputStream stream =
                    getClass().getResourceAsStream(
                            "/schemas/common.xsd");

            if (stream == null) {
                throw new LSException(
                        LSException.PARSE_ERR,
                        "Catalog resource is missing");
            }

            CatalogLSInput input = new CatalogLSInput();
            input.setByteStream(stream);
            input.setPublicId(publicId);
            input.setSystemId(COMMON_SYSTEM_ID);
            return input;
        }

        throw new LSException(
                LSException.PARSE_ERR,
                "External schema resource is not in the catalog");
    }

    private boolean isKnownLocation(
            String systemId, String baseURI) {

        if (COMMON_SYSTEM_ID.equals(systemId)) {
            return true;
        }

        if (systemId == null || baseURI == null) {
            return false;
        }

        try {
            URI base = new URI(baseURI);
            URI reference = new URI(systemId);
            URI resolved = base.resolve(reference).normalize();
            return COMMON_SYSTEM_ID.equals(resolved.toString());
        } catch (URISyntaxException e) {
            return false;
        }
    }
}
~~~

The example checks resource type, namespace, and systemId. It does not open URLs supplied by XML. If the catalog has many entries, extract the lookup logic into an immutable data structure with clear keys.

## 10. Minimal LSInput implementation using a byte stream

LSInput is an interface, so the application needs to provide an implementation or obtain an instance from a DOM Load and Save implementation. A small implementation can hold the byte stream and metadata:

~~~java
import java.io.InputStream;
import java.io.Reader;
import org.w3c.dom.ls.LSInput;

public class CatalogLSInput implements LSInput {
    private Reader characterStream;
    private InputStream byteStream;
    private String stringData;
    private String systemId;
    private String publicId;
    private String baseURI;
    private String encoding;
    private boolean certifiedText;

    public Reader getCharacterStream() {
        return characterStream;
    }

    public void setCharacterStream(Reader value) {
        characterStream = value;
    }

    public InputStream getByteStream() {
        return byteStream;
    }

    public void setByteStream(InputStream value) {
        byteStream = value;
    }

    public String getStringData() {
        return stringData;
    }

    public void setStringData(String value) {
        stringData = value;
    }

    public String getSystemId() {
        return systemId;
    }

    public void setSystemId(String value) {
        systemId = value;
    }

    public String getPublicId() {
        return publicId;
    }

    public void setPublicId(String value) {
        publicId = value;
    }

    public String getBaseURI() {
        return baseURI;
    }

    public void setBaseURI(String value) {
        baseURI = value;
    }

    public String getEncoding() {
        return encoding;
    }

    public void setEncoding(String value) {
        encoding = value;
    }

    public boolean getCertifiedText() {
        return certifiedText;
    }

    public void setCertifiedText(boolean value) {
        certifiedText = value;
    }
}
~~~

The implementation only holds data; it does not close the stream itself. Stream reading/closing lifecycle is managed by the XML processor and application/provider according to contract. Do not reuse the same CatalogLSInput or the same stream across multiple resolve calls.

## 11. Why set systemId on LSInput?

Suppose common.xsd in turn includes address.xsd. If the resolver returns a stream for common.xsd without setting a stable systemId, the processor may not know the base URI to resolve subsequent relative references.

Set a canonical systemId:

~~~java
input.setSystemId(
        "https://schemas.example.test/orders/common.xsd");
~~~

When the resolver is called for address.xsd, baseURI can reflect the system identifier of the common schema. The resolver can use the baseURI/systemId pair to look up the next catalog entry.

Canonical systemId is resource metadata; it does not mean the processor must download that URL from the network when the resolver already provided a byte stream. However, if the resolver returns null for the next reference, the provider may try the default mechanism. Therefore, a strict catalog must handle every permitted import/include and reject every unrecognized entry.

## 12. Mapping catalogs with canonical URIs

For larger catalogs, an immutable map from normalized identifiers to classpath resources can be built:

~~~java
Map<String, String> catalog =
        new HashMap<String, String>();

catalog.put(
        "https://schemas.example.test/orders/common.xsd",
        "/schemas/common.xsd");

catalog.put(
        "https://schemas.example.test/address/address.xsd",
        "/schemas/address.xsd");

Map<String, String> fixedCatalog =
        Collections.unmodifiableMap(catalog);
~~~

When initializing the catalog, populate all entries and then publish an unmodifiable map. The resolver looks up the validated systemId; if a reference is relative, it must be processed according to URI semantics and allowlisted base URIs before looking up the map.

Do not normalize URIs by arbitrary string slicing. Differences in percent-encoding, dot segments, scheme, host, port, and case can cause two URIs to be interpreted differently. If using java.net.URI, parse and resolve per URI rules and then compare against the configured canonical list.

For the fixed catalog example in the previous section, exact string comparison is sufficient because the set of references is known in advance.

## 13. Controlled handling of relative systemId

When systemId is a relative URI, baseURI provides the context to resolve:

~~~java
URI base = new URI(baseURI);
URI reference = new URI(systemId);
URI resolved = base.resolve(reference).normalize();

String canonical = resolved.toString();
~~~

This is only the step to produce a canonical URI; it does not make the URI safe by itself. After resolving, scheme, host, port, and path still must be checked against the allowed catalog.

Do not call openStream() on the newly resolved URI without an allowlist. normalize() handles dot segments per URI syntax but does not replace checks on file permissions, symlinks, or network policy.

If baseURI or systemId is null or syntactically invalid, reject the request or handle it through a dedicated designed catalog branch. Do not guess a default base URI that could expand access privileges.

## 14. Attaching the resolver to SchemaFactory

SchemaFactory compiles schemas into Schema objects. Attach the resolver before calling newSchema() so imports/includes are resolved through the catalog:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

CatalogResourceResolver resolver =
        new CatalogResourceResolver();

factory.setResourceResolver(resolver);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

InputStream rootStream =
        SchemaLoader.class.getResourceAsStream(
                "/schemas/orders.xsd");

if (rootStream == null) {
    throw new IllegalStateException(
            "Root schema is missing");
}

StreamSource rootSource = new StreamSource(rootStream);
rootSource.setSystemId(
        "https://schemas.example.test/orders/orders.xsd");

Schema schema = factory.newSchema(rootSource);
~~~

The root schema's systemId establishes the base URI for relative references such as common.xsd. The resolver is installed before compilation so the provider can invoke the callback when encountering import/include.

The example assumes the classpath contains /schemas/orders.xsd and /schemas/common.xsd. In real applications, close the root schema stream after compiling per the appropriate lifecycle and handle specific checked exceptions.

## 15. Attaching the resolver to Validator when resolution is needed during validation

After compiling, Schema creates a Validator to validate XML instances. A resolver can be attached to the validator if validation needs to resolve resources referenced from the instance or provider:

~~~java
import java.io.InputStream;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

Validator validator = schema.newValidator();
validator.setResourceResolver(resolver);

InputStream xmlStream =
        XmlValidation.class.getResourceAsStream(
                "/data/order.xml");

if (xmlStream == null) {
    throw new IllegalStateException("XML input is missing");
}

StreamSource xmlSource = new StreamSource(xmlStream);
validator.validate(xmlSource);
~~~

Schema import/include is usually processed when SchemaFactory.newSchema() compiles the schema. Validator.setResourceResolver() is useful for resources the validator needs to resolve during the validation stage, such as schema locations referenced from the XML instance depending on usage and provider.

Do not assume attaching a resolver to only one object automatically configures every stage. Determine whether resources are referenced at compile time or validate time and place the resolver on the right component.

## 16. Combining the resolver with external access restrictions

An allowlist resolver must be paired with configuration blocking external access. FEATURE_SECURE_PROCESSING has existed in JAXP since early Java versions and can be enabled on SchemaFactory:

~~~java
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
~~~

On modern JDKs with JAXP 1.5 (Java 7 and later), external protocols for schemas and DTDs can be restricted:

~~~java
// JAXP 1.5+; không thuộc baseline compile Java 5:
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

An empty string means no external protocols are allowed through the default access mechanism. The resolver can still supply content from the catalog if the provider honors the corresponding JAXP mechanism. Test against the actual deployed provider.

Corresponding properties can be configured on Validator if the validator may process external references during validation. If the provider does not support a required property, do not silently ignore it; treat it as a security configuration error.

The ACCESS_EXTERNAL_* properties were added after Java 5. Keep them in deployment configuration on modern JDKs or isolate them via capability checks if the application must run on older runtimes. Do not place these constants in source sets that must compile directly with Java 5.

## 17. Resolver does not replace parser security configuration

LSResourceResolver only controls resources that the XML processor requests via callback. It does not automatically disable all external entities in XML instances, nor does it replace DOM/SAX parser configurations used elsewhere.

Distinguish:

- LSResourceResolver: supplies or rejects resources requested by JAXP.
- ACCESS_EXTERNAL_SCHEMA: restricts external protocols when processing schemas.
- ACCESS_EXTERNAL_DTD: restricts external protocols when processing DTDs.
- FEATURE_SECURE_PROCESSING: enables secure processing mode per provider.
- Parser features against external general/parameter entities: control specific parser behavior.

If the application parses XML instances into DOM beforehand before validating, the DocumentBuilderFactory of that parse step must be configured separately. Do not assume SchemaFactory configuration protects an independent DOM parser.

## 18. Policy for rejecting resources not in the catalog

A strict resolver needs clear behavior when receiving an unknown reference:

~~~java
if (knownResource) {
    return loadFromCatalog(resourcePath, canonicalSystemId);
}

throw new LSException(
        LSException.PARSE_ERR,
        "Resource is not approved");
~~~

Do not log raw sensitive URLs or query strings that might contain tokens. You can log the namespace, catalog entry code, or sanitized error type.

Depending on the provider, LSException may be wrapped in SAXException or another exception at the compile/validate layer. The key is that the process must fail clearly and never fall back to unintended network/file resolution.

If the system has certain public resources permitted for fallback, explicitly list those cases. Do not use return null as the default branch for all lookup failures.

## 19. Managing streams and resources

Each time the resolver returns an LSInput, a fresh and valid source must be provided:

- Open a new stream for each callback.
- If a resource is not found in the classpath, reject clearly.
- Set a canonical systemId so nested references have a stable base URI.
- Do not keep a shared stream in a static field.
- Do not return a stream that has been fully read or closed.
- Do not load entire schemas into memory if resources are large without good reason.
- Validate resource sizes and origins when the catalog is loaded.

If managing streams manually, clearly determine which component closes the stream after the parser finishes reading. Do not close the stream immediately after returning LSInput, because the provider may not have read it yet at the moment the callback returns.

## 20. Thread safety and resolver lifecycle

SchemaFactory is neither thread-safe nor reentrant. Validator is also neither thread-safe nor reentrant. Create a separate factory when compiling schemas and a separate validator for each validation or worker thread.

Once created, Schema is immutable and thread-safe, so a compiled schema can be shared across multiple validators. This is the proper reuse pattern: cache Schema, do not share an active Validator across requests.

Application-written resolvers also need their own thread-safety contract. A resolver that only reads an immutable catalog and opens a fresh stream per callback can be shared if it holds no per-request mutable state. If the resolver updates a cache or stores current systemId in a field, synchronize it or create separate instances.

Do not use a lastResolvedResource field to temporarily store callback data if the resolver can be invoked concurrently.

## 21. Distinguishing catalog errors from schema errors

Errors can occur at multiple stages:

| Stage | Symptom | Cause |
| --- | --- | --- |
| Catalog lookup | Resolver rejects | systemId/namespace not permitted |
| Open resource | LSException or internal error | Classpath resource missing or unreadable |
| Compile schema | SAXException | Malformed XSD, unresolved import/include |
| Validate instance | SAXException | XML invalid against schema or resource error |
| JAXP configuration | SAXNotRecognizedException / SAXNotSupportedException | Provider does not support feature/property |

Do not turn every error into "schema invalid". Categorizing errors helps distinguish missing catalog configuration, disallowed resources, invalid schemas, and invalid XML instances.

Do not catch exceptions and return null from the resolver to continue. That turns a resolution error into an uncontrolled fallback.

## 22. Testing the resolver

Tests should verify both schema compilation outcomes and resource access behavior:

1. Importing a schema present in the catalog succeeds.
2. Including a valid schema with correct canonical systemId succeeds.
3. Schemas with nested imports resolve using the parent resource's baseURI.
4. Matching namespace with wrong systemId is rejected.
5. Matching systemId with wrong namespace is rejected if the catalog requires both.
6. A systemId not in the catalog is not fetched from the network or filesystem.
7. A nonexistent classpath resource causes compilation to fail clearly.
8. A new stream is opened for each resolution.
9. Valid XML instances validate successfully.
10. Structurally or type-invalid XML instances are rejected by the validator.
11. External DTD/schema references obey access restrictions.
12. A stateless resolver handles concurrent callbacks without mixing resources.
13. The actual provider supports configured security features/properties.
14. No sensitive URLs or secrets appear in logs.

Use a mock test server or blocked network to prove the resolver does not accidentally access outside the catalog. Checking only that resolveResource() was called is insufficient; the final compile/validate outcome must be verified.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning null when catalog entry is not found | Provider may fetch the resource itself | Fail-closed with LSException when using an allowlist |
| Checking only namespaceURI | Picking the wrong schema with the same namespace | Also check systemId/canonical key |
| Concatenating baseURI and systemId as strings | Malformed URI or out-of-scope path | Use URI resolution then check allowlist |
| Opening arbitrary URLs in resolver | SSRF or unintended file read | Load only approved classpath/catalog resources |
| Not setting systemId on LSInput | Nested imports lose base URI | Set canonical systemId |
| Reusing InputStream | Later resolution gets a read/closed stream | Open a new stream per callback |
| Thinking resolver stops all XXE | Independent DTD parser can still access external resources | Configure parser and ACCESS_EXTERNAL_DTD |
| Attaching resolver only to SchemaFactory | Missing resources at the Validator stage | Attach on the component handling the relevant stage |
| Sharing a Validator across threads | Race conditions and unstable results | Separate Validator for each validation pass |
| Treating SchemaFactory as thread-safe | Concurrent access is not guaranteed | Separate factory when compiling |
| Logging raw unfiltered systemId | Leaks query parameters or sensitive data | Log sanitized catalog key |
| Ignoring security property errors | Runtime may run with a weaker policy | Fail when provider does not support required config |

## 24. Practice exercises

A system receives order XML from multiple sources. The root schema imports namespace urn:example:common using common.xsd. The application only allows schemas packaged in the classpath and must not access the network during compilation or validation.

**Questions:**

1. Which method does LSResourceResolver have and which parameters does it take?
2. How do namespaceURI and systemId help distinguish resources?
3. What role does baseURI play when systemId is a relative URI?
4. Through which stream types can LSInput provide content?
5. Why should the resolver set a canonical systemId on LSInput?
6. Does returning null mean rejecting the resource?
7. How do you fail-closed when a schema references a resource not in the catalog?
8. Why should you not open arbitrary URLs from systemId?
9. When should the resolver be attached to SchemaFactory?
10. When is it necessary to attach the resolver to Validator?
11. Why configure ACCESS_EXTERNAL_SCHEMA and ACCESS_EXTERNAL_DTD on modern JDKs?
12. Do the ACCESS_EXTERNAL_* properties belong to the Java 5 baseline?
13. Why does a resolver not replace anti-XXE parser configuration?
14. Which object can be shared across multiple threads: SchemaFactory, Validator, or Schema?
15. What should be tested to prove there is no network fallback?

### Guided answers

1. resolveResource(type, namespaceURI, publicId, systemId, baseURI).
2. Namespace indicates the schema's namespace domain; systemId identifies the referenced location/resource.
3. Base URI provides context to resolve a relative systemId.
4. InputStream, Reader, or stringData.
5. So the resource has a stable identifier and nested imports/includes have a correct base URI.
6. No. null lets the processor try default resolution.
7. Throw LSException and verify compile/validate fails.
8. It can lead to SSRF, local file access, or loading untrusted content.
9. Before calling SchemaFactory.newSchema().
10. When the validator needs to resolve resources during the validation stage.
11. To restrict external protocols; the resolver supplies only allowlisted resources.
12. No. These are JAXP 1.5 properties, available on JDK 7+.
13. The resolver only handles resource callbacks; an independent parser can still process DTDs/external entities.
14. Schema is immutable/thread-safe; factory and validator are not thread-safe.
15. Block network in tests, use a URI outside the catalog, and verify the resolver rejects it without making any network request.

## 25. LSResourceResolver implementation checklist

Before deploying a resolver to production, verify:

1. **Scope:** which schema imports/includes is the resolver serving?
2. **Identity:** are type, namespaceURI, and systemId checked?
3. **Base URI:** are relative systemIds resolved against the right base URI?
4. **Catalog:** are only approved resources returned?
5. **Fallback:** do unknown cases fail-closed?
6. **LSInput:** are byte/character stream, encoding, and systemId correct?
7. **Nested resources:** do nested imports/includes have a stable base URI?
8. **Streams:** does each resolution have a fresh stream and clear lifecycle?
9. **Factory:** is the resolver attached before compiling the schema?
10. **Validator:** is a resolver present at the validation stage if needed?
11. **External access:** have modern JDKs restricted ACCESS_EXTERNAL_SCHEMA/DTD?
12. **Parser:** are separately parsed XML instances configured against external entities?
13. **Concurrency:** is the resolver stateless or protecting mutable state?
14. **Lifecycle:** is Schema shared and Validator created per task?
15. **Tests:** do tests cover unknown URIs, nested imports, invalid XML, and network fallback?
16. **Logging:** do logs avoid leaking sensitive URLs and secrets?

LSResourceResolver allows the application to control the resources JAXP needs when compiling or validating XML Schemas. Map namespaces and systemIds into an allowlist catalog, return LSInput with a fresh stream and canonical systemId, and explicitly reject unlisted resources. Combine the resolver with external access restrictions, appropriate parser configuration, and a thread-safe lifecycle for SchemaFactory/Validator. This remains a practical way to manage XML Schema imports/includes in modern Java.

# Java SE Packages Like javax.xml.transform Keep Their Old Names

When upgrading a Java application from the Java EE generation to Jakarta EE, one of the most confusing changes is the namespace shift from `javax.*` to `jakarta.*`. Many enterprise packages were renamed, yet **not every package starting with `javax` changed**. APIs belonging to Java SE, including JAXP such as `javax.xml.transform`, still use the `javax.xml.*` namespace on modern JDKs.

This point is critical for SOAP integration applications. A Spring-WS project can simultaneously use Jakarta Servlet, Jakarta JAXB, Java SE JAXP, DOM, SAX, and StAX. Within the same source file, imports from `jakarta.xml.bind.*` and `javax.xml.transform.*` can both be completely valid and necessary. Trying to bulk-replace every `javax` with `jakarta` produces nonexistent imports, mismatched API types, and compilation errors.

The lesson **"Java SE Packages Like javax.xml.transform Keep Their Old Names"** belongs to the **Upgrades and Migration** chapter of the `SPRING_WEB_SERVICES` module. The module teaches contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for enterprise integrations.

This lesson helps upgraders distinguish Java SE APIs from Jakarta EE APIs, identify XML API groups that retain their namespace, know which packages need migration, handle dependencies/classpaths, and diagnose compile/runtime errors accurately. Examples cover Spring-WS 4.x, Spring Framework 6.x, Jakarta Servlet, and Jakarta JAXB; exact versions must be cross-checked against the JDK, Spring Boot BOM, and active dependencies. `SPECIAL_NOTE` for this lesson is empty.

## 1. Why Can't Every javax Be Replaced with jakarta?

Jakarta EE 9 changed the namespace of many APIs formerly belonging to Java EE from `javax.*` to `jakarta.*`. This is a package/API change affecting source and binary compatibility: a class compiled referencing `javax.servlet.Servlet` is not the same type as `jakarta.servlet.Servlet`, even though the simple class names look identical without the prefix.

However, `javax` is also a long-standing Java SE namespace. Oracle/JDK did not rename all Java SE APIs to `jakarta.*`. Standard APIs belonging to the Java SE platform keep their existing names, for example:

~~~java
import javax.xml.transform.Source;
import javax.xml.transform.Result;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
~~~

These are JAXP types within Java SE. When an application uses Jakarta JAXB:

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;
~~~

having both groups of imports coexist is normal. There is no conflict simply because one group begins with `javax` and the other begins with `jakarta`.

### 1.1. The Important Boundary Is API Ownership, Not Prefix

Classify by origin and specification:

| API Group | Example Packages | After Jakarta EE 9 Transition |
| --- | --- | --- |
| Java SE / JAXP | `javax.xml.transform`, `javax.xml.parsers`, `javax.xml.validation` | **Keep `javax.*`** |
| Java SE / XML processing | `org.w3c.dom`, `org.xml.sax`, `javax.xml.stream` | **Keep unchanged** |
| Jakarta XML Binding (JAXB) | Formerly `javax.xml.bind` | Moves to `jakarta.xml.bind` |
| Jakarta XML Web Services (JAX-WS) | Formerly `javax.xml.ws` | Moves to `jakarta.xml.ws` |
| Jakarta Servlet | Formerly `javax.servlet` | Moves to `jakarta.servlet` |
| Jakarta Annotation | Formerly `javax.annotation` (enterprise API portion) | Corresponding Jakarta APIs use `jakarta.annotation` |
| Java SE / other annotations or APIs | `javax` packages belonging to the JDK | Do not change automatically; verify the specific API |

Do not build rules based on prefix strings. Identify whether a class belongs to Java SE, Jakarta EE, or a third-party library before editing imports.

### 1.2. Two Classes with the Same Simple Name Are Not the Same Type

Take `Source` as an example:

~~~java
javax.xml.transform.Source
~~~

is a Java SE JAXP type. `JAXBContext` in Jakarta JAXB can operate via XML processing APIs belonging to Java SE, and Spring OXM/Spring-WS also uses JAXP abstractions. When migrating JAXB from `javax.xml.bind` to `jakarta.xml.bind`, `Source` does not change into `jakarta.xml.transform.Source` because that package is not a renamed Jakarta EE API.

This is a core principle: **an API can be migrated while types at its boundaries still reference a Java SE API that kept its old name**.

## 2. XML Package Groups to Identify

### 2.1. JAXP: Still javax.xml.*

Java API for XML Processing (JAXP) is the Java SE API suite for parsing, transforming, and validating XML. Common packages:

| Package | Representative Types | Purpose |
| --- | --- | --- |
| `javax.xml.transform` | `Source`, `Result`, `Transformer`, `TransformerFactory` | XML transformation, XSLT, and transform sources/results. |
| `javax.xml.transform.dom` | `DOMSource`, `DOMResult` | Use a DOM tree as source/result. |
| `javax.xml.transform.sax` | `SAXSource`, `SAXResult` | Connect SAX events with transforms. |
| `javax.xml.transform.stream` | `StreamSource`, `StreamResult` | Read/write XML from streams, readers, writers, or system IDs. |
| `javax.xml.parsers` | `DocumentBuilder`, `SAXParser`, factories | Create DOM/SAX parsers. |
| `javax.xml.validation` | `Schema`, `SchemaFactory`, `Validator` | Validate XML against XSD. |
| `javax.xml.xpath` | `XPath`, `XPathExpression` | Query XML using XPath. |
| `javax.xml.namespace` | `QName`, `NamespaceContext` | Represent namespace-qualified XML names. |
| `javax.xml.stream` | `XMLInputFactory`, `XMLStreamReader`, `XMLStreamWriter` | Streaming XML with StAX. |
| `javax.xml.datatype` | `XMLGregorianCalendar`, `DatatypeFactory` | Datatypes mapped between XML Schema and Java. |
| `javax.xml.crypto` | XML Signature/Crypto interfaces | Cryptographic XML processing APIs in Java SE. |
| `org.w3c.dom` | `Document`, `Element`, `Node` | Standard DOM model. |
| `org.xml.sax` | `XMLReader`, `InputSource`, handlers | SAX parser/events. |

While not every package behaves identically across every JDK distribution, they belong to Java SE XML/JAXP APIs and retain their standard namespaces. Do not modify them with a global replace.

### 2.2. JAXB and JAX-WS Moved

Several APIs commonly appearing in SOAP projects must be distinguished:

| Old API in Legacy Java EE/JAXB/JAX-WS | Corresponding Jakarta Generation API | Notes |
| --- | --- | --- |
| `javax.xml.bind.JAXBContext` | `jakarta.xml.bind.JAXBContext` | JAXB API moved namespaces. |
| `javax.xml.bind.annotation.XmlRootElement` | `jakarta.xml.bind.annotation.XmlRootElement` | Generated JAXB sources must match the runtime API. |
| `javax.xml.bind.JAXBException` | `jakarta.xml.bind.JAXBException` | Do not mix exception types. |
| `javax.xml.ws.Service` | `jakarta.xml.ws.Service` | JAX-WS API moved; not synonymous with Spring-WS. |
| `javax.jws.WebService` | `jakarta.jws.WebService` | Corresponding Jakarta Web Services Metadata API. |
| `javax.servlet.Servlet` | `jakarta.servlet.Servlet` | Spring Framework 6 / Boot 3 uses Jakarta Servlet. |
| `javax.activation.DataHandler` (legacy Java EE/JAF) | `jakarta.activation.DataHandler` | Activation API was decoupled from the JDK and moved to Jakarta. |

Spring-WS is not JAX-WS. Spring-WS is built on message dispatchers, endpoint mappings, OXM/JAXB, and `WebServiceTemplate`; using JAXB does not turn a Spring-WS endpoint into a JAX-WS service. During migration, verify the exact stack and do not add the JAX-WS API merely because the project uses SOAP.

### 2.3. DOM, SAX, and StAX Do Not Change Namespaces Just Because JAXB Changes

Foundational XML APIs often sit right on the integration path:

~~~java
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Source;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.namespace.QName;

import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;
~~~

This is a valid set of imports in an application using Jakarta JAXB. DOM/SAX/StAX and JAXP are Java SE XML processing foundations; the JAXB API uses them or interacts with them via bridges/adapters.

### 2.4. javax.activation and javax.annotation Require Separate Evaluation

Some packages were once distributed with Java EE or included in older JDKs but are no longer part of modern JDKs. That does not mean every `javax.*` became `jakarta.*` under the same rule.

- The Activation API has the `jakarta.activation` namespace in the corresponding Jakarta generation; a matching dependency is required if code uses `DataHandler`, `DataSource`, or MTOM.
- Annotation packages have different histories: `javax.annotation` included both a Java SE compiler API (`javax.annotation.processing`) and Common Annotations/Java EE. `javax.annotation.processing` belongs to Java SE and keeps its name; `jakarta.annotation` is the Jakarta API for enterprise annotations.
- `javax.transaction`/`jakarta.transaction`, persistence, and validation must also be classified by specification; do not infer from the `javax` string.

**Sharing a prefix does not mean sharing a lifecycle or artifact.** Check the package-level API owner and JDK/module before migrating.

## 3. Java/Jakarta Packages: Classification by API

### 3.1. JDK 8, JDK 11, and Modern JDKs Do Not Package XML APIs Identically

Another source of confusion is the packaging history of APIs in the JDK:

- JDK 8 bundled several Java EE/XML APIs such as JAXB, JAX-WS, SAAJ, and Activation in the runtime distribution.
- Starting with JDK 11, Java EE/CORBA modules were removed from the JDK; applications need explicit dependencies if they use JAXB, JAX-WS, SAAJ, or Activation.
- JAXP, DOM, SAX, StAX, XPath, XML validation, and `javax.xml.transform` remain in Java SE and are provided by the JDK.
- Needing to add a JAXB dependency after upgrading the JDK does not mean JAXP packages also move to Jakarta.

| API | Built into Modern JDKs? | Namespace to Consider |
| --- | --- | --- |
| JAXP / `javax.xml.transform` | Yes, part of Java SE | Keep `javax.xml.transform`. |
| DOM / `org.w3c.dom` | Yes, part of Java SE | Keep `org.w3c.dom`. |
| SAX / `org.xml.sax` | Yes, part of Java SE | Keep `org.xml.sax`. |
| StAX / `javax.xml.stream` | Yes, part of Java SE | Keep `javax.xml.stream`. |
| JAXB | Not bundled like JDK 8 | Choose `javax.xml.bind` (JAXB 2.x) or `jakarta.xml.bind` (Jakarta JAXB 3/4), per stack. |
| JAX-WS | Not bundled like JDK 8 | Choose compatible `javax` or `jakarta` API/runtime. |
| SAAJ | Not bundled like JDK 8 | Choose `javax.xml.soap` or `jakarta.xml.soap` per generation. |
| Jakarta Servlet | Not a Java SE API | Use the servlet API matching container/framework; Boot 3 / Spring 6 uses `jakarta.servlet`. |

Do not rely on a class's presence in JDK 8 to conclude it belongs to Java SE. Identify the module/specification owner.

### 3.2. javax.xml.soap Is Not Like javax.xml.transform

The package names look similar, yet their lifecycles differ:

~~~java
javax.xml.transform.Source
javax.xml.soap.SOAPMessage
javax.xml.bind.JAXBContext
~~~

- `javax.xml.transform.Source`: JAXP / Java SE, keeps its namespace.
- `javax.xml.soap.SOAPMessage`: SAAJ API, formerly Java EE; the Jakarta generation uses `jakarta.xml.soap.SOAPMessage`.
- `javax.xml.bind.JAXBContext`: Legacy JAXB API; Jakarta JAXB uses `jakarta.xml.bind.JAXBContext`.

You cannot infer from `javax.xml` that every type underneath belongs to JAXP. Inspect each subpackage and specification. In particular, `javax.xml.soap` and `javax.xml.bind` are frequent culprits behind missing dependencies or mixed API generations during migration.

### 3.3. Spring-WS Differs from JAX-WS

Both technologies handle SOAP, but they have different programming models:

| Topic | Spring Web Services | JAX-WS |
| --- | --- | --- |
| Endpoint programming | `@Endpoint`, `@PayloadRoot`, message handling | `@WebService`, generated/service endpoint APIs |
| Client | `WebServiceTemplate` | `Service` / generated port |
| JAXB | Commonly used via Spring OXM | Standard binding model in many JAX-WS stacks |
| Servlet integration | Spring-WS `MessageDispatcherServlet` | Container/JAX-WS runtime-specific |
| API migration | Spring-WS/Spring Framework version and OXM dependency | JAX-WS API/runtime package generation (`javax` or `jakarta`) |

A Spring-WS project does not need to import `jakarta.xml.ws.Service` just to build a SOAP client. If the code genuinely uses JAX-WS generated stubs, that is a separate dependency to verify.

## 4. Code Can Use Jakarta JAXB and Java SE JAXP Together

### 4.1. Example of Source and DOMSource

A method can accept a JAXP XML source:

~~~java
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;

import org.w3c.dom.Document;

public final class XmlSources {

    private XmlSources() {
    }

    public static Source fromDocument(Document document) {
        return new DOMSource(document);
    }

    public static Source fromReader(java.io.Reader reader) {
        return new StreamSource(reader);
    }
}
~~~

No Jakarta API is missing here. `Source`, `DOMSource`, and `StreamSource` continue to belong to JAXP. If another method uses Jakarta JAXB to marshal an object into a `Result`, the `Result` type remains `javax.xml.transform.Result`.

### 4.2. Example of Modern JAXBContext and JAXP Source

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;

import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamSource;

import java.io.Reader;

public final class OrderXmlReader {

    private final JAXBContext context;

    public OrderXmlReader(JAXBContext context) {
        this.context = context;
    }

    public Object read(Reader reader) throws Exception {
        Unmarshaller unmarshaller =
            context.createUnmarshaller();

        Source source = new StreamSource(reader);
        return unmarshaller.unmarshal(source);
    }
}
~~~

This illustrates a project using a compatible Jakarta JAXB runtime. `Source` is provided by Java SE; `JAXBContext` and `Unmarshaller` belong to Jakarta JAXB. These APIs coexist because they have different owners. In production applications, use typed JAXB objects or `JAXBElement<T>` rather than returning `Object`, and configure appropriate schema validation/security.

### 4.3. Spring-WS WebServiceMessage and Transformer

Spring-WS/OXM exposes APIs working with `Source` and `Result`. When reading code or upgrading dependencies, a method accepting `javax.xml.transform.Source` is not a sign that the project still uses legacy JAXB.

~~~java
import javax.xml.transform.Source;
import javax.xml.transform.Result;

public interface XmlExchange {
    void writeResponse(Result target);
    Source readRequest();
}
~~~

This is a JAXP boundary. An implementation can use Jakarta JAXB underneath to marshal/unmarshal while still accepting/returning `javax.xml.transform` types. Do not invent a fake `jakarta.xml.transform.Source` to "align namespaces."

### 4.4. Package Imports Alone Do Not Tell You the Runtime Implementation

JAXP APIs are invoked through factory abstractions such as `TransformerFactory`, `DocumentBuilderFactory`, `SchemaFactory`, and `XMLInputFactory`. The runtime implementation may come from the JDK or an added provider selected via provider discovery/configuration. Thus, two environments can compile identically yet exhibit different transform/validation behavior if the provider differs.

During migration, check:

- Which module/JDK loads the API classes.
- Which concrete provider implementation `Factory.newInstance()` returns.
- Whether system properties/service provider configurations changed.
- Whether XML parser secure-processing/XXE settings are preserved.
- Whether XSLT extension functions or external document access depend on the provider.
- Whether schema resolvers/catalogs still resolve imports as before.

Upgrading the JAXB version does not automatically upgrade the JAXP provider, and upgrading Spring does not guarantee identical parser behavior.

## 5. Dependency Graph and Classpath: Avoiding Mixed API Generations

### 5.1. Do Not Put Both Legacy JAXB and Jakarta JAXB on the Same Processing Path

These two APIs have similar class names but different type identities:

~~~java
javax.xml.bind.JAXBContext
jakarta.xml.bind.JAXBContext
~~~

You cannot pass a `javax.xml.bind.JAXBContext` to a method expecting `jakarta.xml.bind.JAXBContext`. Code generated by JAXB 2.x (importing `javax.xml.bind.annotation.*`) will not run against a JAXB 3/4 runtime simply by adding a dependency; the package mismatch remains.

| Component | Legacy JAXB | Jakarta JAXB |
| --- | --- | --- |
| API import | `javax.xml.bind.*` | `jakarta.xml.bind.*` |
| Generated annotations | `javax.xml.bind.annotation.*` | `jakarta.xml.bind.annotation.*` |
| Runtime implementation | JAXB 2.x-compatible | Jakarta JAXB 3.x/4.x-compatible |
| XJC/codegen | Toolchain emitting `javax` | Toolchain emitting `jakarta` |
| Spring OXM | Spring version compatible with legacy stack | Spring Framework 6+ / Jakarta-compatible OXM version |

Do not just bump the runtime jar and expect generated code to switch namespaces. Pick a matching generator/binding tool and regenerate from the same WSDL/XSD contract if you decide to migrate the JAXB namespace.

### 5.2. Avoid Pulling Two API Generations via Transitive Dependencies

An older library can pull in JAXB 2.x while the main application uses Jakarta JAXB. Inspect the dependency tree and determine:

- What provides the `javax.xml.bind` API?
- What provides the `jakarta.xml.bind` API?
- Are there multiple versions of activation/istack/SAAJ/JAX-WS?
- Is any code generated by a different tool version?
- Does any library use reflection with old class names?
- Which implementation is the runtime provider/service loader selecting?

Both namespaces can exist in the same JVM, but coexistence does not make them compatible with each other. Avoid letting a message enter a pipeline using a different JAXB API generation without an explicit adapter.

### 5.3. Inspecting Jar Contents and Class Origins

For an unclear type error, inspect the artifacts:

~~~text
javax/xml/transform/Source.class
javax/xml/bind/JAXBContext.class
jakarta/xml/bind/JAXBContext.class
~~~

`javax/xml/transform/Source.class` typically comes from the Java SE `java.xml` module, not a JAXB dependency. Meanwhile, `javax.xml.bind` may be absent from modern JDKs and require a JAXB 2.x artifact; `jakarta.xml.bind` requires a matching Jakarta API.

At runtime you can inspect the class origin:

~~~java
System.out.println(
    javax.xml.transform.Source.class
        .getProtectionDomain()
        .getCodeSource());

System.out.println(
    jakarta.xml.bind.JAXBContext.class
        .getProtectionDomain()
        .getCodeSource());
~~~

`CodeSource` can be `null` for classes loaded from modules/bootstrap. This is diagnostic information, not the sole condition for concluding the classpath is valid.

### 5.4. JPMS and Module Ownership

Under the Java Platform Module System, JAXP APIs belong to the `java.xml` module. Importing `javax.xml.transform` in source code requires no external dependency when compiling with a suitable JDK. A modular application might declare:

~~~java
module com.example.orders.soap {
    requires java.xml;
    requires jakarta.xml.bind;
}
~~~

This is a conceptual example: actual module names depend on the chosen JAXB API/runtime, and typical Spring Boot/classpath projects may not use `module-info.java`. Do not copy module declarations verbatim if your dependency module names differ.

### 5.5. A Legacy Dependency Providing an XML Parser Does Not Mean Immediate Removal

An application might include Xerces, Xalan, or another XML provider to support specific behaviors/features. Before removing it:

- Identify which provider is currently selected.
- Run regression tests with XML, XSLT, XSD, and signature fixtures.
- Verify external entity, secure processing, and resolver configuration.
- Confirm the provider version supports the target JDK.
- Remove duplicate parsers only after proving no consumer still relies on them.

Do not add a new XML parser implementation just because you see `javax.xml.*` in imports.

## 6. Handling Imports When Upgrading Spring Framework and Spring-WS

### 6.1. Spring Framework 6 Moves to Jakarta EE APIs

Spring Framework 6 moves Servlet/JAXB/Jakarta API integrations to the compatible Jakarta generation and requires a newer JDK baseline than Spring Framework 5. In a Spring Boot 2 -> 3 migration, imports related to Servlet, JAXB, Validation, Persistence, or Jakarta Annotations may need updating.

However, Java SE JAXP imports do not need to change:

~~~java
// Jakarta APIs on the new stack
import jakarta.servlet.http.HttpServletRequest;
import jakarta.xml.bind.JAXBContext;

// Java SE XML APIs, keeping their namespace
import javax.xml.transform.Source;
import javax.xml.transform.TransformerFactory;
import javax.xml.validation.Schema;
import javax.xml.parsers.DocumentBuilderFactory;
~~~

A source file containing both `jakarta.*` and `javax.xml.*` can be the exact right post-migration state. Do not use the remaining count of `javax` occurrences as a metric for migration completion.

### 6.2. Spring-WS Endpoint/Servlet and the JAXP Boundary

With Spring-WS on a Jakarta Servlet stack, a servlet configuration might use:

~~~java
import jakarta.servlet.ServletContext;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

public final class SoapServletSetup {

    public void register(ServletContext servletContext) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();

        var registration = servletContext.addServlet(
            "messageDispatcher", servlet);

        registration.setLoadOnStartup(1);
        registration.addMapping("/ws/*");
    }
}
~~~

`ServletContext` is Jakarta Servlet. If the same project processes XML with `Transformer`/`Source`, those types remain in `javax.xml.transform`. Servlet migration and JAXP migration are not the same task.

### 6.3. Treat JAXB Generated Sources as Versioned Artifacts

If generated classes were built from schemas using JAXB 2.x, files may contain:

~~~java
import javax.xml.bind.annotation.XmlType;
import javax.xml.bind.annotation.XmlElement;
~~~

When the project moves to Jakarta JAXB, the generator must emit:

~~~java
import jakarta.xml.bind.annotation.XmlType;
import jakarta.xml.bind.annotation.XmlElement;
~~~

That does not require editing `javax.xml.transform` imports in XML-handling code. Nor should you search-and-replace across the generated directory without regenerating from the actual XSD and toolchain.

### 6.4. A Useful Migration Rule for Code Reviews

For every modified import, the PR should state:

1. Which API/specification does the import belong to?
2. Did that API change packages in Jakarta EE 9+?
3. Which API version does the code use, and what runtime supplies it?
4. Was generated code regenerated from XSD/WSDL?
5. Did any public method/signature change type in a way that affects consumers?
6. Which tests prove the JAXP/JAXB/Servlet boundary still works?

If the only answer is "the package name starts with javax," that change is unsubstantiated.

## 7. XML Security and Provider Behavior During Upgrades

Keeping the `javax.xml.transform` namespace does not mean all XML behaviors stay identical across JDKs/providers. JAXP APIs can be backed by different providers; parser defaults, XSLT capabilities, entity resolution, and secure-processing behavior can change by JDK or implementation.

### 7.1. Secure Parser Configuration Remains Critical After Migration

Example of creating a DOM parser configured to restrict external entities:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

public final class SecureXmlFactories {

    private SecureXmlFactories() {
    }

    public static DocumentBuilderFactory newDocumentBuilderFactory()
            throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false);
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        return factory;
    }
}
~~~

This is an illustrative configuration for parsers/providers supporting those features. If a provider does not support a feature, enabling it may throw an exception; fail closed according to policy and test on the production runtime. Turning off only a single feature does not guarantee full XXE/XML bomb protection.

### 7.2. External Access Restrictions for JAXP

Some JAXP factories/validators support external access properties:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory schemaFactory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Depending on the use case, valid schema imports may require an allowlisted catalog or custom resolver. Do not enable unrestricted external schema/DTD fetching just to make tests pass; pin schema dependencies and grant access only to approved sources.

### 7.3. TransformerFactory and XSLT

If the system uses XSLT, review whether stylesheets are allowed external access:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory factory =
    TransformerFactory.newInstance();

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
~~~

Providers may vary in property/feature support. If internal stylesheet includes/imports are needed, use an allowlisted resolver instead of opening external access globally. Regression tests should cover valid stylesheets, approved imports, and payloads containing DOCTYPE/external entities.

### 7.4. JAXP Provider Selection Is Part of Runtime Compatibility

When upgrading the JDK or changing parser dependencies:

- Record the class names of `DocumentBuilderFactory`, `TransformerFactory`, `SchemaFactory`, and `XMLInputFactory`.
- Run tests on the exact JDK/container image being deployed.
- Check service provider files and module/classloader order.
- Verify XML catalogs/resolvers, XSLT extensions, and schema imports.
- Check secure-processing flags and external-access properties.
- Do not infer parser behavior solely from source imports.

The JAXP namespace remains `javax`, while the implementation/provider can change. This is why behavior testing is required rather than simply searching imports.

## 8. Migration Recipe: Upgrading Spring-WS Without Mis-Changing JAXP

### 8.1. Capture the Dependency Baseline

Before making edits, record:

- Active JDK source/target/release.
- Spring Boot and Spring Framework versions.
- Spring-WS and Spring OXM versions.
- JAXB API/runtime/XJC versions and generated source namespace.
- Servlet container and Servlet API generation.
- SAAJ/JAX-WS/Activation usage if any.
- XML parser/transformer providers and overrides.
- Contract WSDL/XSD versions, imports, and security policy.

Do not add a dependency solely because `javax` appears in source. First identify which API produced the compile or runtime error.

### 8.2. Classify Imports Using a Migration Table

| Current Import | Action When Moving Spring 5/Boot 2 to Spring 6/Boot 3 |
| --- | --- |
| `javax.servlet.*` | Consider migrating to `jakarta.servlet.*`. |
| `javax.xml.bind.*` | Move to `jakarta.xml.bind.*` if the target stack uses Jakarta JAXB; regenerate bindings. |
| `javax.xml.ws.*` | Move JAX-WS API/runtime to Jakarta generation if still using JAX-WS. |
| `javax.xml.soap.*` | Move SAAJ to a compatible Jakarta generation if the stack uses SAAJ. |
| `javax.activation.*` | Consider `jakarta.activation.*` based on dependencies/runtime and MTOM usage. |
| `javax.xml.transform.*` | **Keep unchanged. This is Java SE JAXP.** |
| `javax.xml.parsers.*` | **Keep unchanged. This is Java SE JAXP.** |
| `javax.xml.validation.*` | **Keep unchanged. This is Java SE JAXP.** |
| `javax.xml.xpath.*` | **Keep unchanged. This is Java SE.** |
| `javax.xml.stream.*` | **Keep unchanged. This is Java SE StAX.** |
| `javax.xml.namespace.*` | **Keep unchanged. This is Java SE.** |
| `org.w3c.dom.*`, `org.xml.sax.*` | **Keep unchanged. These are XML processing APIs.** |
| `javax.annotation.processing.*` | **Keep unchanged. This is a Java SE compiler API.** |
| `javax.annotation.*` | Evaluate case by case: enterprise Common Annotations have a Jakarta counterpart; do not apply global replacement. |

This table is a classification guide, not an automated replacement list. Some libraries provide compatibility bridges or separate versions; the final decision must follow what the target framework actually supports.

### 8.3. Recommended Migration Order

1. Upgrade the build JDK/toolchain and establish source compatibility.
2. Upgrade Spring Boot/Spring Framework along a compatible release train.
3. Upgrade Spring-WS/OXM per the corresponding matrix.
4. Decide on the JAXB namespace/runtime (JAXB 2 `javax` or Jakarta JAXB 3/4).
5. Run XJC/codegen using the namespace-matched toolchain and regenerate sources.
6. Migrate required Jakarta EE imports such as Servlet/JAXB/SAAJ/Activation.
7. Retain Java SE JAXP/DOM/SAX/StAX imports.
8. Remove duplicate/incompatible dependencies after inspecting the dependency graph.
9. Run compilation, marshal/unmarshal, XSD validation, and SOAP integration tests.
10. Deploy to staging, observe parser/provider/security behavior, and only then promote to production.

Do not lump every step into one unreviewable change. Separating build/runtime migration, generated-code migration, and application source migration pinpoints failures more accurately.

### 8.4. Spring-WS Endpoint/Servlet and the JAXP Boundary

With Spring-WS on a Jakarta Servlet stack, a servlet configuration might use:

~~~java
import jakarta.servlet.ServletContext;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

public final class SoapServletSetup {

    public void register(ServletContext servletContext) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();

        var registration = servletContext.addServlet(
            "messageDispatcher", servlet);

        registration.setLoadOnStartup(1);
        registration.addMapping("/ws/*");
    }
}
~~~

`ServletContext` is Jakarta Servlet. If the same project processes XML with `Transformer`/`Source`, those types remain in `javax.xml.transform`. Servlet migration and JAXP migration are not the same task.

### 8.5. Treat JAXB Generated Sources as Versioned Artifacts

If generated classes were built from schemas using JAXB 2.x, files may contain:

~~~java
import javax.xml.bind.annotation.XmlType;
import javax.xml.bind.annotation.XmlElement;
~~~

When the project moves to Jakarta JAXB, the generator must emit:

~~~java
import jakarta.xml.bind.annotation.XmlType;
import jakarta.xml.bind.annotation.XmlElement;
~~~

That does not require editing `javax.xml.transform` imports in XML-handling code. Nor should you search-and-replace across the generated directory without regenerating from the actual XSD and toolchain.

### 8.6. A Useful Migration Rule for Code Reviews

For every modified import, the PR should state:

1. Which API/specification does the import belong to?
2. Did that API change packages in Jakarta EE 9+?
3. Which API version does the code use, and what runtime supplies it?
4. Was generated code regenerated from XSD/WSDL?
5. Did any public method/signature change type in a way that affects consumers?
6. Which tests prove the JAXP/JAXB/Servlet boundary still works?

If the only answer is "the package name starts with javax," that change is unsubstantiated.

## 9. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Proper Fix |
| --- | --- | --- |
| Package `jakarta.xml.transform` does not exist | JAXP imports were altered by global replacement. | Restore imports to `javax.xml.transform`. |
| Package `javax.xml.bind` does not exist on modern JDK | JAXB is no longer bundled in the JDK. | Add the needed JAXB API/runtime generation or migrate to Jakarta JAXB. |
| `ClassCastException` between two JAXB types | Mixed `javax` generated code and `jakarta` runtime or vice versa. | Align generator, API, runtime, and generated packages. |
| `NoClassDefFoundError: jakarta/xml/bind` | Jakarta JAXB API/runtime missing or version mismatch. | Check dependency graph and OXM compatibility. |
| `NoSuchMethodError` in JAXB provider | Mismatched API/runtime/provider versions or duplicate jars. | Keep a single compatible dependency set. |
| Servlet initialization type error | Spring 6 expects Jakarta Servlet while container/adapter is still on `javax`. | Upgrade container and servlet dependencies in sync. |
| SOAP attachment `DataHandler` error | Mismatched Activation API namespace/runtime. | Pick matching Activation API/runtime generation and test MTOM. |
| XSD validation suddenly produces different results | JAXP provider/JDK/schema resolver changed. | Inspect factory implementation, resolver, schema closure, and fixtures. |
| XSLT external stylesheet blocked | Secure processing/external access restrictions or new provider. | Allowlist valid resolvers/imports and test secure configuration; do not open unconditionally. |
| Compiles cleanly but endpoint fails to run | Runtime classloader/provider or servlet generation differs from compile classpath. | Inspect packaged artifact and actual runtime environment. |
| Generated JAXB sources still import `javax` | Legacy XJC is still being invoked. | Select Jakarta codegen and regenerate from the contract. |
| Search-and-replace altered `javax.xml.transform` | Migration relied on prefix rather than API ownership. | Revert the JAXP changes and classify by specification. |

Type errors at the Spring layer are not necessarily related to JAXP. Read the full package names in compiler/runtime errors, identify the classloader and artifact supplying the class, and only then apply a fix.

## 10. Migration Test Matrix

An upgrade is complete only when build and runtime both use the right API generation. The test suite should cover:

| Test | Expected Evidence |
| --- | --- |
| Compile main source | `javax.xml.transform`, DOM/SAX/StAX imports still resolve from the JDK. |
| Compile Jakarta integration | Servlet/JAXB/SAAJ imports resolve to the right API generation. |
| Generated code | JAXB annotations/packages match the selected JAXB runtime. |
| JAXB marshal/unmarshal | Request/response fixtures serialize and parse with correct namespaces/schemas. |
| JAXP transform | `Source`, `Result`, XSLT transforms work on the target provider. |
| XSD validation | Valid/invalid fixtures produce contract-expected outcomes. |
| Parser security | DOCTYPE/external entities handled per policy; valid schema imports work via allowlisted resolver. |
| SOAP endpoint | Spring-WS dispatcher/endpoints initialize on the Jakarta Servlet container. |
| SOAP client | `WebServiceTemplate` sends/receives messages properly; fault mapping has no regressions. |
| MTOM/SAAJ | Attachment paths use the matching Activation/SAAJ generation if used by the project. |
| Runtime packaging | No missing APIs/providers; no wrong version loaded in container. |
| Regression | WSDL/XSD contracts and SOAP wire behavior unchanged unless intentionally modified. |

### 10.1. Simple Test Confirming JAXP Still Comes from Java SE

A smoke test can instantiate `TransformerFactory` and run an in-memory transform with source/result:

~~~java
import java.io.StringReader;
import java.io.StringWriter;

import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

public final class JaxpSmokeTest {

    public static void main(String[] args) throws Exception {
        String xml = "<order><id>42</id></order>";

        Transformer transformer =
            TransformerFactory.newInstance().newTransformer();

        StringWriter output = new StringWriter();
        transformer.transform(
            new StreamSource(new StringReader(xml)),
            new StreamResult(output));

        if (!output.toString().contains("<id>42</id>")) {
            throw new IllegalStateException("Unexpected XML output");
        }
    }
}
~~~

This test does not prove full XML security or SOAP integration, but it confirms core JAXP APIs still function after dependency/framework changes.

### 10.2. Testing Class Availability and Separated Namespaces

You can assert API types load:

~~~java
import javax.xml.transform.Source;
import javax.xml.parsers.DocumentBuilderFactory;

import jakarta.xml.bind.JAXBContext;
import jakarta.servlet.Servlet;

public final class ApiNamespaceSmokeTest {

    public static void main(String[] args) throws Exception {
        Class.forName(Source.class.getName());
        Class.forName(DocumentBuilderFactory.class.getName());
        Class.forName(JAXBContext.class.getName());
        Class.forName(Servlet.class.getName());
    }
}
~~~

This test fits applications that have chosen the Jakarta JAXB/Servlet stack. If a project intentionally keeps legacy JAXB/Servlet, use class names/runtime for that generation. The key point to confirm is that JAXP classes stay in Java SE in both cases.

### 10.3. Running in a Realistic Deployment Environment

- Test with a JDK distribution/container image matching production.
- Run the packaged application, not just the IDE classpath.
- Verify embedded servlet containers and external application servers if applicable.
- Check XML factory providers on the runtime classloader.
- Inspect startup logs for duplicate APIs or changed provider selection.
- Run SOAP integration tests against live endpoints and confirm the WSDL/XSD contract.

## 11. Migration Review Checklist

| Question | Passing Criterion |
| --- | --- |
| Has API ownership been identified? | Every package classified as Java SE, Jakarta EE, or third-party. |
| Was JAXP mistakenly altered? | `javax.xml.transform`, parsers, validation, XPath, StAX preserved. |
| Is JAXB generation consistent? | API/runtime/XJC/generated annotations share the same generation. |
| Do Servlet/Jakarta APIs align? | Spring Framework, Boot, container, and servlet API share the same generation. |
| Are SAAJ/Activation used? | Dependency/runtime namespaces correct if the app actually needs them. |
| Is the dependency graph clean? | No unintended duplicate/incompatible APIs or providers. |
| Are JDK module assumptions accurate? | JAXP comes from `java.xml`; JAXB/JAX-WS are not assumed bundled in modern JDKs. |
| Were XML providers checked? | Runtime transformer/parser/schema factories match expectations. |
| Is XML security preserved? | XXE, external access, XSLT, and resolver policies tested. |
| Is the SOAP contract preserved? | WSDL/XSD, `QName`, `SOAPAction`, Faults, and WS-Security unchanged unless intended. |
| Do tests pass on packaged runtime? | Compile, JAXB, JAXP, endpoint, client, and MTOM tests pass. |
| Does the PR explain import changes? | Each namespace replacement justified by API/specification. |

## 12. References and Application Principles

- **Oracle Java SE API — [javax.xml.transform package](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/transform/package-summary.html)**: JAXP transform API belonging to the `java.xml` module.
- **Oracle Java SE API — [java.xml module](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/module-summary.html)**: DOM, SAX, StAX, JAXP, XPath, validation, and XML processing packages in Java SE.
- **Oracle Java SE API — [javax.xml.parsers](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/parsers/package-summary.html)** and **[javax.xml.validation](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/validation/package-summary.html)**: parser and schema validation APIs.
- **Jakarta EE — [Jakarta EE 9 Release](https://jakarta.ee/specifications/platform/9/)**: namespace transition and Jakarta EE specifications.
- **Jakarta XML Binding — [Jakarta XML Binding 4.0](https://jakarta.ee/specifications/xml-binding/4.0/)**: JAXB API under the `jakarta.xml.bind` namespace.
- **Spring Framework — [Spring Framework 6.x migration guide](https://github.com/spring-projects/spring-framework/wiki/What's-New-in-Spring-Framework-6.x)**: Java/Jakarta baseline and package migration.
- **Spring Web Services — [Reference Documentation 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: Spring-WS endpoints, OXM, message processing, and integration.
- **OWASP — [XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)**: parser configuration and XXE prevention.

API documentation must be verified against the actual JDK/framework versions in use. The mappings in this lesson describe specification boundaries; your application's BOM and dependency management determine exact artifact versions. Do not use JAXB 4 docs to infer JAXB 2 behavior or Spring 6 docs to configure Spring 5.

### Key Takeaways

- **Not every `javax.*` moves to `jakarta.*`.** A prefix does not determine API ownership.
- JAXP packages such as `javax.xml.transform`, `javax.xml.parsers`, `javax.xml.validation`, `javax.xml.xpath`, `javax.xml.stream`, `javax.xml.namespace`, along with DOM/SAX, are Java SE XML processing APIs and keep their namespaces.
- JAXB, JAX-WS, SAAJ, Servlet, and corresponding Jakarta enterprise APIs have distinct namespaces/versions; align API, runtime, generator, and container together.
- `javax.xml.soap` is not `javax.xml.transform`. Classify by subpackage/specification, not by similar-looking prefixes.
- Generated JAXB sources from JAXB 2 typically reference `javax.xml.bind`; Jakarta JAXB 3/4 uses `jakarta.xml.bind`. Regenerate with the matching toolchain instead of global replace.
- The JAXP namespace may stay unchanged while provider/parser behavior changes by JDK or classpath. Check `TransformerFactory`, parsers, schema resolvers, and XML security.
- Migration is complete when compile, runtime, SOAP endpoint/client, JAXB, JAXP, MTOM, and security tests all pass in the target deployment environment.

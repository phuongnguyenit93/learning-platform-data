# Verifying Security Configuration Against the Exact Implementation in Use

> **Chapter:** XML Processing Security  
> **Module:** SPRING_WEB_SERVICES — building contract-first SOAP services with Spring Web Services (Spring-WS), designing XSD/WSDL, JAXB/OXM, endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing in enterprise integrations.

## 1. Why "Configured" XML Security Settings Are Still Not Enough

A Java application might contain:

~~~java
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
~~~

and assume the entire SOAP service is safe against XML External Entity (XXE), XML entity expansion, or external schema loading. That conclusion is **unfounded**. A flag on **one factory** does not automatically protect every parser, transformer, validator, XML marshaller, or SOAP message factory in the same application. Furthermore, how a flag is supported, applied, and potentially overridden depends on the **implementation, library version, JDK, provider, and actual execution path**.

This lesson focuses on **verifying that protections actually work**, not merely listing configuration properties.

### After This Lesson, You Should Be Able To

- Identify the **actual implementation/provider running** for DOM, SAX, StAX, `SchemaFactory`, `TransformerFactory`, JAXB/OXM, and Spring-WS's SOAP message factory.
- Understand differences between **JAXP API** settings, implementation-specific features, and actual parser behavior.
- Enforce policies disallowing DTDs, external entities, XInclude, external schemas, and external stylesheets when unneeded.
- **Fail closed** whenever mandatory security properties are unsupported rather than swallowing exceptions.
- Design negative tests with resource observation proving parsers **never read local files or open HTTP requests** on untrusted XML input.
- Explain when an **XML Catalog/resource resolver allowlist** is needed for contract-first XSD/WSDL without enabling arbitrary network access.
- Verify settings in Spring Web Services at the **actual SOAP ingress point**, not only on a `DocumentBuilderFactory` in business code.
- Distinguish XML parser hardening from **SOAP XSD validation, WS-Security signatures, mTLS, authorization**, and resource limits.

**Principle:** "The setter did not throw" is only step one, not proof that the configuration takes effect on real SOAP requests. Verify **provider → properties → data path → negative tests → packaged runtime**.

## 2. Threat Model for a SOAP Service

SOAP is XML, so a service touches XML across multiple layers before business logic receives Java DTOs:

~~~mermaid
flowchart TD
    A["HTTP SOAP / MTOM request"] --> B["SOAP MessageFactory"]
    B --> C["Envelope/Body parser"]
    C --> D["WS-Security: decrypt / verify"]
    D --> E["XSD Validator"]
    E --> F["JAXB/OXM / DOM / XPath endpoint"]
    F --> G["Business service"]
    G --> H["Marshaller + XSLT / Transformer"]
    H --> I["SOAP response"]
    X["WSDL/XSD imports & includes"] --> E
    Y["External URI/file resources"] -. "must block or allowlist" .-> B
    Y -. "must block or allowlist" .-> E
    Y -. "must block or allowlist" .-> H
~~~

This is a **responsibility diagram**, not a mandatory order for every Spring-WS/WS-SecurityPolicy stack. Some stacks parse SOAP before calling interceptors; decryption and verification follow policy-specific orderings. The core rule: if an early parser already resolved an external entity, a downstream `PayloadValidatingInterceptor` **cannot undo** the unauthorized access.

### 2.1. Attack Classes to Address

| Attack / Failure Vector | Input or Component | Possible Consequence |
|---|---|---|
| XXE via external general entity | XML with DTD/`ENTITY` pointing to file/URL | File read, SSRF, data disclosure |
| External parameter entity/DTD | External subset or parameter entity | External resource access, entity expansion |
| Entity expansion / Billion Laughs | Internal DTD with nested entities | CPU/memory exhaustion |
| XInclude | Parser/DOM with XInclude enabled | Pulls external XML/files into document |
| External XSD/import/include | `SchemaFactory`, `xs:import`, `xs:include`, `xsi:schemaLocation` | Loads untrusted schemas, SSRF, contract swap |
| XSLT `document()`, import/include | `TransformerFactory` | Reads URLs/files or processes external data |
| XPath/XSLT extension functions | Provider exposes extensions | Unintended side effects if stylesheet/expression untrusted |
| Oversized/deep XML document | XML/MTOM payload | Heap, stack, CPU, temp disk exhaustion |
| XML Signature Wrapping | Signed nodes differ from business-parsed nodes | Integrity bypass under flawed security policy |
| Namespace spoofing | Prefix/QName/non-namespace-aware parser | Wrong endpoint mapping or validation |
| SOAP payload leaked via logging | Interceptor/logger serializes full message | Exposes PII, tokens, certificates, attachments |

None of these are **solved by a single flag**. For instance, blocking external DTDs still does not cap a 100 MiB XML body, and XSD validation does not replace WS-Security or authorization.

### 2.2. Three Input Boundaries

- **Untrusted XML instances:** SOAP Body/Header, XML uploads, callback payloads supplied by clients/partners.
- **Trusted contract assets:** XSD/WSDL/XSLT packaged, reviewed, signed, or version-pinned; still require bounded dependency resolution.
- **Untrusted references:** URLs inside XML/DTDs, XSD location hints, XSLT document URIs, or attachment paths; never treat as trustworthy merely because they appear inside an XML document.

An application may permit `xs:include` between two **reviewed internal** XSDs while blocking external schemas suggested by a SOAP caller. Both "ban all XML imports" and "allow all URLs" are wrong without distinguishing **reference source** and **policy**.

## 3. Know the Exact Implementation: API Is Not Provider

`DocumentBuilderFactory`, `SAXParserFactory`, `XMLInputFactory`, `TransformerFactory`, and `SchemaFactory` are abstract factory interfaces/classes. Calling `newInstance()` picks an **actual provider**, influenced by:

- Classpath/module path and service-provider declarations.
- JAXP configuration and system properties.
- Java runtime distribution/version and JDK-bundled providers.
- Dependencies pulled in via Spring Boot BOM, SOAP libraries, JAXB, or XML security.
- Custom class loaders, application servers, plugin containers, or test runners.
- XML message factories or marshallers that **instantiate a different provider internally**.

**Printing a class name once in a utility does not prove every XML path in the application uses that provider.** Check every factory creation site or run end-to-end behavioral tests.

### 3.1. Printing the Actual Providers of JAXP Factories

Java 17 example:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.transform.TransformerFactory;
import javax.xml.validation.SchemaFactory;
import javax.xml.stream.XMLInputFactory;
import javax.xml.xpath.XPathFactory;

public final class XmlProviderInventory {
    public static void main(String[] args) {
        print("DOM", DocumentBuilderFactory.newInstance());
        print("SAX", SAXParserFactory.newInstance());
        print("StAX", XMLInputFactory.newFactory());
        print("XSLT", TransformerFactory.newInstance());
        print("Schema", SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI));
        print("XPath", XPathFactory.newInstance());
    }

    private static void print(String name, Object provider) {
        Class<?> type = provider.getClass();
        System.out.println(name + " provider=" + type.getName()
                + " loader=" + type.getClassLoader());
    }
}
~~~

Example output **(illustrative only)**:

~~~text
DOM provider=com.some.xml.DomBuilderFactory
SAX provider=com.some.xml.SaxParserFactory
StAX provider=com.some.xml.StaxInputFactory
Schema provider=com.some.xml.SchemaFactory
...
~~~

Never hardcode illustrative provider names for assertions. In real systems, log an inventory in startup/test diagnostics recording **class names, artifact/versions, and Java runtime**, without logging configuration secrets or XML contents.

### 3.2. `newInstance()` Is Not `newDefaultInstance()`

Modern JAXP factories offer APIs selecting the **system-default implementation**, bypassing classpath service-provider lookup. Picking the JDK default **should not be a silent trick hiding dependency conflicts**: if Spring-WS/SAAJ/JAXB uses a different provider, your helper tests can pass while real SOAP requests remain unprotected.

Verify all four:

1. The provider used by **test fixtures**.
2. The provider used by the **production application**.
3. The provider used by **Spring-WS message factories, marshallers, and validators**.
4. The provider inside the final **WAR/application server** or executable JAR/container.

### 3.3. Checking "Setter Accepted" Is Insufficient

Example:

~~~java
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true);
~~~

This is a **feature URI tied to implementations like Xerces**; not every parser supports it. Some throw `ParserConfigurationException`, some behave differently, and another XML path may use an unconfigured factory. You must:

- Never swallow errors when a **mandatory** guard is unsupported.
- Test with real XML containing DOCTYPE/external references.
- Verify requests pass through the exact parser you configured.
- Record provider/version to catch changes on dependency or JDK upgrades.

## 4. Define Testable Verification Criteria

Before choosing APIs, write **acceptance criteria** for untrusted XML data.

| Criterion | Expected Outcome |
|---|---|
| Simple valid XML | Parses/validates successfully |
| XML with DOCTYPE when forbidden by policy | Rejected **before** any entity is used |
| External entity pointing to test file | File not read; request rejected |
| External entity pointing to HTTP test receiver | Zero outbound HTTP requests |
| External parameter entity/DTD | Rejected or never resolved |
| XInclude pointing to file/URL | Resource not included |
| External XSLT stylesheet/document | Unapproved resource not fetched |
| External XSD hint in XML instance | Does not alter trusted XSD set |
| Internal XSD with approved include/import | Compiles/validates via allowlist resolver |
| Oversized/overly deep XML | Rejected within designed limits |
| Wrong SOAP Header/Body namespace | Never falsely accepted |
| Provider lacks mandatory security flag | **Fails startup/config**, never silently continues |
| Invalid client WS-Security signature | Rejected per security policy regardless of well-formed XML |
| Servlet/gateway/MTOM exceeds quota | Never reaches business layer |

### 4.1. Use Small, Controlled Fixtures

You do not need a giant "Billion Laughs" payload to verify risk controls. Use a **small DTD** that must be rejected plus a URL pointing to a **test-team-owned receiver** to verify zero outbound requests.

Never probe real secret files, real cloud metadata services, or production hosts. Place a **temporary sentinel file** in a test sandbox with dummy content and verify access fails. For HTTP egress tests, use a mock server or traffic spy in an isolated test network.

### 4.2. "No Secret Leaked in Output" Is Insufficient

An XXE attack may **have read a file** or called HTTP without echoing the data into the SOAP response. Asserting only "output string does not contain secret" does not prove zero external resolution occurred.

Tests must observe:

- Whether the parser rejected DOCTYPE/ENTITY.
- Whether the test receiver received any HTTP GET/POST.
- Whether resource resolvers were invoked with unapproved URIs.
- Whether CPU/memory/time quotas enforced bounds.
- Whether errors map to SOAP Faults/HTTP failures **without leaking input contents**.

## 5. DOM `DocumentBuilderFactory`: Configuration and Fail-Closed Design

For untrusted XML that must be parsed to DOM, construct the factory under an **explicit policy**. The example below uses JAXP APIs and features common in Xerces-compatible parsers, yet **must be verified on your real provider**.

### 5.1. Hardened Input Factory Pattern

~~~java
package com.example.soap.xml;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

public final class SecureDomFactory {
    private SecureDomFactory() {}

    public static DocumentBuilderFactory create() {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);

        try {
            factory.setFeature(
                    XMLConstants.FEATURE_SECURE_PROCESSING, true);

            // This policy rejects all DOCTYPE declarations.
            factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);

            // Defense in depth if supported by the provider.
            factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
            factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
            factory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);

            factory.setAttribute(
                    XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(
                    XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        } catch (ParserConfigurationException
                 | IllegalArgumentException
                 | UnsupportedOperationException ex) {
            throw new IllegalStateException(
                "Required XML parser security unavailable: "
                    + factory.getClass().getName(), ex);
        }

        return factory;
    }
}
~~~

On providers that do not support `setXIncludeAware`, `UnsupportedOperationException` may be thrown. Production configurations enforcing **strict fail-closed behavior** must handle this (and corresponding runtime errors) **explicitly**, or switch to a tested provider—never continue parsing untrusted XML after critical hardening fails.

**Two points to remember:**

1. `setExpandEntityReferences(false)` is **not** a standalone XXE mitigation; block DTDs/external entities and external access.
2. `FEATURE_SECURE_PROCESSING` does not guarantee all external references are blocked across every JAXP provider/version. Explicitly set `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` and features, then test behavior.

### 5.2. Parse XML Without Adding External Access

~~~java
import java.io.InputStream;
import org.w3c.dom.Document;

public Document parseUntrustedXml(InputStream input)
        throws Exception {
    var factory = SecureDomFactory.create();
    var builder = factory.newDocumentBuilder();

    // Do not install an EntityResolver that fetches arbitrary URLs.
    return builder.parse(input);
}
~~~

This pattern assumes the caller **bounds input bytes**, enforces HTTP timeouts, and closes streams per ownership policy. Because `DocumentBuilder` must not be shared across threads, create builders per request or use a controlled pool rather than making a mutable instance a singleton.

### 5.3. Why Creating a Response DOM Differs from Parsing Input

Calling:

~~~java
Document document = DocumentBuilderFactory.newInstance()
        .newDocumentBuilder()
        .newDocument();
~~~

only **creates an empty document**, parsing no external data. Its risk profile differs from `parse(InputStream)` on client data. Still, if the application later runs a `Transformer` or marshals structures with external references, protect **each stage** that can perform I/O.

### 5.4. Never Fall Back to a Weaker Parser

Counter-example:

~~~java
try {
    configureSecureFeatures(factory);
} catch (Exception ignored) {
    // Dangerous: keeps using an unhardened factory.
}
~~~

If a mandatory security setting is unavailable, the right response is **failing startup/config or blocking the untrusted XML path**, logging a controlled internal error, and fixing the provider/config. Never catch exceptions and parse with the default factory as a "compatibility mode".

## 6. SAX and `XMLReader`: Protect Event-Based Parsers Too

SAX processes XML via events, generally avoiding full DOM trees in heap, yet is **not automatically immune to XXE**. `SAXParserFactory` may resolve a different provider, and `XMLReader` has reader-level features/properties to verify.

### 6.1. SAX Configuration Pattern

~~~java
package com.example.soap.xml;

import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;

public final class SecureSaxFactory {
    private SecureSaxFactory() {}

    public static XMLReader createReader() {
        try {
            SAXParserFactory factory =
                    SAXParserFactory.newInstance();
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
            factory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

            SAXParser saxParser = factory.newSAXParser();
            XMLReader reader = saxParser.getXMLReader();

            reader.setProperty(
                    XMLConstants.ACCESS_EXTERNAL_DTD, "");
            reader.setProperty(
                    XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

            reader.setEntityResolver((publicId, systemId) -> {
                throw new SAXException(
                        "External XML entity resolution denied");
            });

            return reader;
        } catch (Exception ex) {
            throw new IllegalStateException(
                    "Required SAX parser security unavailable", ex);
        }
    }
}
~~~

**Verification scope:** `XMLReader#setProperty(...)` may reject a property on some providers, and `SAXParserFactory#setFeature(...)` may reject Xerces URIs. This example intentionally **fails closed**: if configuration fails, that reader is never used to process requests.

In production, catch expected exceptions with clear provider diagnostics and keep stack traces **internal**; never return raw exception details to clients. If a parser lacks a mandatory property, replace the parser or enforce an equivalently verified guard—never swallow exceptions and claim security.

### 6.2. `SAXParser` and `XMLReader` Are Two Separate Configuration Points

Some codebases harden `SAXParserFactory` while a library calls `XMLReaderFactory`, constructs its own reader, or passes a caller-provided reader inside `SAXSource`. Always verify the **exact instance performing the parse**, not just a factory declared in your own helper.

With JAXB `Unmarshaller.unmarshal(SAXSource)`, `SAXSource` holds an `XMLReader` and `InputSource`. Construct a hardened reader and test with real XML input. Never let callers pass arbitrary `SAXSource`/`XMLReader` instances bypassing application policy.

### 6.3. Large Payloads Still Need Quotas

SAX avoids building a tree, yet does not stop an XML message with millions of elements, giant text strings, excessive depth, or unbounded HTTP streams. Add:

- Byte caps at gateway/HTTP and SOAP message layers.
- XML depth, total node/attribute, and string length limits where supported.
- Timeouts, concurrency limits, and CPU budgets.
- XSD validation and contract business limits.
- Tests using payloads just past thresholds rather than destructive gigabyte payloads.

Never use "streaming" as an excuse to omit resource limits.

## 7. StAX `XMLInputFactory`: Two Properties Commonly Forgotten

StAX fits XML streaming, yet `XMLInputFactory` configures DTDs and external entities **independently** of DOM and SAX. If Spring-WS/JAXB or another library creates a StAX reader elsewhere, DOM settings have zero effect on it.

### 7.1. StAX Pattern Rejecting DTDs

~~~java
package com.example.soap.xml;

import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SecureStax {
    private SecureStax() {}

    public static XMLInputFactory factory() {
        XMLInputFactory f = XMLInputFactory.newFactory();

        try {
            f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
            f.setProperty(
                    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                    false);
            // Some providers support JAXP external access properties;
            // require support when mandated by application policy.
            f.setProperty(
                    javax.xml.XMLConstants.ACCESS_EXTERNAL_DTD,
                    "");
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                    "StAX provider cannot enforce XML policy: "
                            + f.getClass().getName(), ex);
        }

        return f;
    }

    public static void consumeSafely(InputStream input)
            throws XMLStreamException {
        XMLStreamReader reader =
                factory().createXMLStreamReader(input);

        try {
            while (reader.hasNext()) {
                if (reader.next() == XMLStreamConstants.DTD) {
                    throw new XMLStreamException(
                            "DOCTYPE prohibited by XML policy");
                }
                // Process streaming XML per contract.
            }
        } finally {
            reader.close();
        }
    }
}
~~~

This illustrates the **read loop and DTD policy**, not a full SOAP parser. The caller's `InputStream` must be closed by the stream owner; `XMLStreamReader#close` does not promise every provider closes the underlying stream. Note `ACCESS_EXTERNAL_DTD` on `XMLInputFactory` may be unsupported on some providers: failing closed is an intentional design choice—never assume every StAX implementation accepts that property.

### 7.2. Why Behavioral Testing Is Still Essential

A provider may:

- Throw immediately upon encountering DOCTYPE.
- Skip DTD processing yet emit a `DTD` event.
- Allow internal DTDs even when external entities are off.
- Change defaults on version upgrades.
- Let a custom `XMLResolver` fetch resources if misconfigured.

When **policy mandates banning DOCTYPE completely**, tests must prove XML with DOCTYPE is rejected, not merely that "external entity wasn't opened". Where needed, install an `XMLResolver` **rejecting all external resolution** alongside disabling DTDs and external access. A resolver returning streams from caller-supplied URLs breaks policy even if `SUPPORT_DTD` is false in another factory.

### 7.3. APIs That Do Not Retroactively "Fix" StAX

- An `XMLStreamReader` created by another library before calling JAXB is not retroactively altered by your new factory.
- `StAXSource` merely wraps a reader; XML may already be partially parsed or its resolver may have fetched resources.
- `WebServiceTemplate` with a StAX-using marshaller may configure its own internal provider.
- `XMLInputFactory` and `XMLOutputFactory` have separate duties: an outbound writer is not an inbound reader.

Therefore test from a **real HTTP SOAP request** through to the endpoint, not just `newFactory()` in a unit test.

## 8. `TransformerFactory` and XSLT: Blocking External Documents/Stylesheets

Transformers may copy XML, convert `Source` to `Result`, write SOAP Headers, render payloads, or execute XSLT stylesheets. If a stylesheet comes from an untrusted party, it can reference **external documents**, `xsl:import`, or `xsl:include`.

### 8.1. `TransformerFactory` Pattern with External Access Disabled

~~~java
package com.example.soap.xml;

import javax.xml.XMLConstants;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;

public final class SecureXsltFactory {
    private SecureXsltFactory() {}

    public static TransformerFactory create() {
        TransformerFactory f = TransformerFactory.newInstance();

        try {
            f.setFeature(
                    XMLConstants.FEATURE_SECURE_PROCESSING, true);
            f.setAttribute(
                    XMLConstants.ACCESS_EXTERNAL_DTD, "");
            f.setAttribute(
                    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

            f.setURIResolver((href, base) -> {
                throw new TransformerException(
                    "External XSLT resolution prohibited");
            });
        } catch (Exception ex) {
            throw new IllegalStateException(
                    "Required XSLT security unavailable: "
                            + f.getClass().getName(), ex);
        }

        return f;
    }
}
~~~

A `TransformerFactory` rejecting an unsupported property typically throws `IllegalArgumentException`. This example chooses fail-closed. Never relax properties after creating `Templates`/`Transformer` assuming already-created instances update magically.

### 8.2. What This Configuration Does and Does Not Guarantee

- Restricts external references honored by the **implementation** during transformation/stylesheet compilation.
- Supplies a default `URIResolver` rejecting external resources.
- Does not bound all CPU/memory costs of a giant XSLT.
- Does not retroactively sanitize a `DOMSource` parsed earlier by an insecure XML parser.
- Does not change internal `TransformerFactory` instances created by other libraries.
- Does not protect `JAXBUnmarshaller`/`SchemaFactory` if they have separate resolvers.
- Does not guarantee an arbitrary transformer provider blocks dangerous extension functions differently; audit extension support and run **trusted XSLT only**.

### 8.3. When Internal XSLT Must Import Dependent Stylesheets

An organization-reviewed stylesheet might use `xsl:include href="shared.xsl"`. Disabling all external stylesheet references can break compilation. That does not mean opening `http,file` globally:

1. Store main XSLTs and dependencies in the approved classpath/library.
2. Supply an **allowlisted `URIResolver`** mapping logical names → trusted resources; never let inputs choose URIs.
3. Preserve a proper base URI on `StreamSource` so the resolver can identify resources.
4. Reject path traversal, unknown absolute URLs, and disallowed protocols.
5. Test that internal XSLT imports **succeed** while remote/untrusted XSLTs fail with zero egress.

Granting broad `file` access to the transformer just to resolve `shared.xsl` lets it read **files outside the contract directory** whenever source/stylesheet inputs are influenced. Use a stricter resolver instead.

## 9. `SchemaFactory`, `Validator`, and XSD `import`/`include`

Contract-first Spring-WS commonly needs `xs:import`, `xs:include`, JAXB-generated models, and request/response validators. This is a **common conflict point**: internal XSDs must load without letting SOAP clients control schema sources.

### 9.1. Distinguish Trusted Schemas from XML Location Hints

Suppose a payload instance carries:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      urn:example:orders:v1
      https://untrusted.example/schema.xsd">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

`xsi:schemaLocation` is an **XML instance hint**, not an authoritative source for a contract-first server to fetch a new XSD. The server must validate using its registered, approved schema rather than downloading a caller-provided URL.

A trusted schema tree may look like:

~~~text
classpath:/xsd/orders/orders.xsd
    ├── xs:include → order-types.xsd
    └── xs:import  → ../common/common.xsd
                              └── xs:include → common-types.xsd
~~~

These imports/includes are **trusted contract dependencies**, completely distinct from external URLs supplied by SOAP callers.

### 9.2. Configuring JAXP `SchemaFactory`

~~~java
package com.example.soap.xml;

import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

public final class SecureSchemaFactory {
    private SecureSchemaFactory() {}

    public static SchemaFactory create() {
        SchemaFactory f = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        try {
            f.setFeature(
                    XMLConstants.FEATURE_SECURE_PROCESSING, true);
            f.setProperty(
                    XMLConstants.ACCESS_EXTERNAL_DTD, "");
            f.setProperty(
                    XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        } catch (Exception ex) {
            throw new IllegalStateException(
                    "Required XSD security unavailable: "
                            + f.getClass().getName(), ex);
        }

        return f;
    }
}
~~~

Resolve internal XSD dependencies through an **approved catalog/resource resolver** or pass trusted sources into schema compilation per provider capabilities. When using `LSResourceResolver`, restrict mappings to reviewed resources; never open input-controlled `file:` or `https:` targets.

### 9.3. `Schema` and `Validator`: Different Lifecycles

~~~java
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

// Compile trusted XSD sources with an approved resolver.
Schema schema = schemaFactory.newSchema(trustedSources);

// Create a fresh Validator per validation; never share
// one mutable Validator across threads.
Validator validator = schema.newValidator();
validator.setProperty(
        javax.xml.XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(
        javax.xml.XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(xmlSource);
~~~

`trustedSources` and `xmlSource` are illustrative variables built from the **exact approved schema** and **target XML payload**. Setting `ACCESS_EXTERNAL_*` on the validator adds defense-in-depth, though providers vary in property support or resolver interaction; test and fail closed when mandatory.

Note: a compiled `Schema` can be reused per API, whereas `Validator` holds mutable state and **must not be shared across request threads**.

### 9.4. Pass Only the Intended Input Root to the Validator

If an XSD defines `ord:GetOrderRequest`, a validator checks the **XML payload** rather than the full SOAP Envelope unless the schema defines Envelope too. In Spring-WS, `PayloadValidatingInterceptor` targets the payload after the message factory parsed the SOAP message.

Thus, a passing `SchemaFactory` test on an XML string does not prove `SoapMessageFactory` is safe. Likewise, `PayloadValidatingInterceptor` catching schema errors does not prove external DTDs were blocked **earlier**.

### 9.5. Failures When Blocking External Schemas Too Broadly

If `ACCESS_EXTERNAL_SCHEMA=""` is set while `orders.xsd` references `../common/common.xsd` via default relative resolution, compilation can fail. The fix is **not** enabling full network access.

Check instead:

- The base URI/`systemId` of the root `StreamSource`.
- Actual resources inside the classpath / executable JAR.
- Resolver/catalog mappings for namespaces and system IDs.
- No duplicate global types across the XSD collection or nested includes/imports.
- Whether the provider invokes the resolver before applying restrictions.
- Whether tests pass completely **without internet access**.

If a narrow local `file` permission is ever required by a provider, tightly scope policy with a local allowlist/resolver and test that files outside the list cannot be read. This is a security design choice, not "silencing a warning" with wildcard permissions.

## 10. JAXB/OXM: Safe Model Classes Do Not Guarantee a Safe Parser

In Spring Web Services, JAXB/OXM converts between Java objects and XML payloads. However, **XSD-generated JAXB models** do not automatically enforce DTD policies, do not imply schema validation is enabled, and do not govern every parser spawned at the input layer.

### 10.1. Unmarshallers Can Receive Many `Source` Types

Common paths:

| Input | What Must Be Verified |
|---|---|
| `DOMSource` | DOM was already parsed earlier; did the initial DOM parser block XXE? |
| `SAXSource` | Is the inner `XMLReader` configured against DTDs/external entities? |
| `StAXSource` | Which provider created the `XMLStreamReader`/`XMLEventReader`? Is DTD disabled? |
| `StreamSource` | The JAXB provider may spin up its own parser; what is its internal config/parser? |
| SOAP Body from Spring-WS | How did the message factory parse it—did it read DTDs/entities before JAXB? |

Example passing a `SAXSource` backed by an application-created reader:

~~~java
import java.io.InputStream;
import javax.xml.transform.sax.SAXSource;
import org.xml.sax.InputSource;

// springUnmarshaller is org.springframework.oxm.Unmarshaller,
// configured for the JAXB model matching the schema.
InputSource input = new InputSource(untrustedXmlStream);
SAXSource source = new SAXSource(
        SecureSaxFactory.createReader(), input);

Object value = springUnmarshaller.unmarshal(source);
~~~

`springUnmarshaller` and `untrustedXmlStream` are application-provided. Verify Spring OXM implementation/version, exception behavior, schema validation, stream ownership, and XML limits. This pattern **does not replace** SOAP `MessageFactory` protection if the first stage already parsed the Envelope.

### 10.2. Namespaces and Jakarta JAXB

Jakarta-era Spring-WS/Spring Boot uses JAXB APIs under `jakarta.xml.bind`; older stacks use `javax.xml.bind`. By contrast, JAXP classes like `javax.xml.parsers.DocumentBuilderFactory`, `javax.xml.transform.Source`, and `javax.xml.validation.SchemaFactory` **remain in `javax.xml` in Java SE**.

Do not bulk-replace `javax.xml.parsers` with `jakarta.xml.parsers` just because a project uses Spring Boot 3+. Verify actual dependencies and APIs.

### 10.3. JAXB-Generated DTOs Do Not Replace XSD Validation

If an XSD specifies:

~~~xml
<xs:element name="quantity" type="xs:positiveInteger"/>
~~~

having an integer property on a Java object does not automatically prove the XML request passed `xs:positiveInteger` and all schema facets. Run a properly configured XSD validator such as Spring-WS `PayloadValidatingInterceptor` **after** XML input has been safely parsed.

At the same time, an XSD-valid request can still fail due to an invalid WS-Security signature or missing caller authorization. Never mistake XML validation for authentication.

## 11. Spring-WS SOAP `MessageFactory`: The Most Easily Overlooked Link

### 11.1. Why Hardening JAXP DOM Inside an Endpoint Is Not Enough

Consider an endpoint:

~~~java
@Endpoint
public class OrdersEndpoint {
    @PayloadRoot(namespace = "urn:example:orders:v1",
                 localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        // ...
    }
}
~~~

Before this Java method runs, Spring-WS has already processed the HTTP SOAP message, inspected the payload QName, and potentially used a SOAP message factory/parser to build an Envelope/Header/Body representation. An external entity can execute **at that early stage** if implementation/config is insecure.

A hardened `DocumentBuilderFactory` created inside a business service **does not automatically replace the parser** used inside SAAJ, Axiom, message factories, or SOAP clients.

### 11.2. Inspecting the Real SOAP Message Factory Bean

Components to check inside **your actual application context**:

- The `org.springframework.ws.WebServiceMessageFactory` bean or message factory wired into the servlet/template.
- The actual implementation, such as `SaajSoapMessageFactory` when that stack is selected; older apps/versions may use alternatives.
- The underlying SAAJ provider (APIs/packages differ between Jakarta and Java EE) and its internal XML parser/streaming engine.
- Exact Spring-WS version, JDK runtime, JAXB provider, and Apache HttpClient/HTTP sender if used.
- Any customizations on `MessageDispatcherServlet`, message receivers, interceptors, or payload mappings.
- How the SOAP Body is handed to `Source`/JAXB: DOM, SAX, StAX, or implementation-specific structures.

**Never** assume all Spring-WS releases share the same default message factory. Re-measure behavior especially after upgrading Spring-WS, Jakarta, or SAAJ providers.

### 11.3. Startup Inventory on the Spring Application Context

Example Java bean inspecting the class of the **actually injected** message factory:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.WebServiceMessageFactory;

@Configuration
public class SoapRuntimeInventory {

    private static final Logger log =
            LoggerFactory.getLogger(SoapRuntimeInventory.class);

    @Bean
    public ApplicationRunner soapFactoryReport(
            WebServiceMessageFactory soapMessageFactory) {
        return args -> log.info(
                "soap_message_factory={}",
                soapMessageFactory.getClass().getName());
    }
}
~~~

This snippet assumes **one** matching bean or qualified DI. If multiple message factories or templates exist, inventory each bean and its real servlet/client wiring. The class name proves only the **outer factory type**, not whether its internal SAX/DOM/StAX provider blocks DTDs.

### 11.4. How to Verify the Real Inbound Path

Tests must send SOAP requests **through the real HTTP endpoint** in a test environment configured like production:

~~~text
HTTP request
  → MessageDispatcherServlet / message receiver
  → SOAP MessageFactory
  → WS-Security / interceptors / endpoint mapping
  → JAXB / endpoint
~~~

Key assertions:

1. Valid SOAP requests matching Envelope/QName still succeed.
2. Requests containing forbidden DOCTYPEs are rejected per policy.
3. The external-entity test listener receives zero HTTP requests.
4. Endpoints/business services never execute when XML is rejected.
5. Parser errors never echo raw XML or file contents in HTTP responses or SOAP Faults.
6. Tests execute against the **final JAR/WAR/container artifact** with exact production providers and classpath.
7. SOAP client response parsing is verified with the same rigor.

Early XML rejections do not have to produce a clean `SoapFaultClientException`: when blocked prior to dispatch, transport/message factories may emit HTTP errors or SOAP Faults. What matters is **safe denial**, zero side effects, and zero data leakage.

### 11.5. Spring-WS Interceptors Are Not the First Gate

`PayloadValidatingInterceptor`, `ClientInterceptor`, WS-Security interceptors, and custom `EndpointInterceptor`s typically run **after part of SOAP message creation**. Never rely solely on an interceptor for XXE defense when parsing already occurred earlier.

Conversely, to harden an **outgoing** SOAP client, verify response parsing across `WebServiceTemplate`, JAXB unmarshalling, and HTTP message senders. Pre-parse XML hardening does not replace TLS certificate/hostname verification; that is a separate control.

## 12. Verification by Testing: From Unit Tests to Live Connections

### 12.1. DOM Test: Valid Input Accepted

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.StringReader;
import org.junit.jupiter.api.Test;
import org.xml.sax.InputSource;

class SecureDomFactoryTest {

    @Test
    void parsesSimpleDocument() throws Exception {
        String xml =
                "<request xmlns='urn:example:orders:v1'>OK</request>";

        var builder =
                SecureDomFactory.create().newDocumentBuilder();

        var doc = builder.parse(
                new InputSource(new StringReader(xml)));

        assertEquals("request",
                doc.getDocumentElement().getLocalName());
        assertEquals("urn:example:orders:v1",
                doc.getDocumentElement().getNamespaceURI());
    }
}
~~~

This positive test confirms security policy does not break valid XML in this parser; it does **not** prove DOCTYPE is rejected.

### 12.2. DOM Test: Even Small DOCTYPEs Must Be Rejected

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.StringReader;
import org.junit.jupiter.api.Test;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

class DomDoctypeRejectionTest {

    @Test
    void rejectsEvenSmallInternalDoctype() throws Exception {
        String xml = """
            <!DOCTYPE request [
              <!ENTITY synthetic "TEST_VALUE">
            ]>
            <request>&synthetic;</request>
            """;

        var builder =
                SecureDomFactory.create().newDocumentBuilder();

        assertThrows(SAXException.class,
                () -> builder.parse(
                    new InputSource(new StringReader(xml))));
    }
}
~~~

Because the policy **bans DOCTYPE completely**, the entity here needs no real file read or massive expansion. If this test fails because the provider rejects security flags at factory creation, that is valuable feedback: the application fails closed, and you must fix the provider/config before production.

### 12.3. Test That External Entities Open Zero HTTP Connections

A small fixture to verify **zero egress** in a test sandbox:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE request [
  <!ENTITY synthetic SYSTEM
      "http://127.0.0.1:18081/xml-sentinel">
]>
<request>&synthetic;</request>
~~~

In a developer-owned integration test, start a local HTTP listener counting hits. Then:

1. Construct the parser using the **exact factory/provider in use**.
2. Parse the XML above (or send a SOAP request with DOCTYPE to the test server).
3. Assert processing is rejected per policy.
4. Assert **the listener request count is 0**.
5. Assert zero listener content appears in outputs, logs, or Faults.
6. Re-run on production-like JDK/container and SOAP message factory.

**Never** probe real metadata services or real secret files. `127.0.0.1` here points solely to an **isolated test listener**.

### 12.4. Testing Other XML Paths

| XML Path | Positive Test | Required Negative Test |
|---|---|---|
| DOM | Parses DTD-free XML | Blocks DOCTYPE and external entities |
| SAX | Reads namespace-aware XML | Blocks DOCTYPE/parameter entities |
| StAX | Iterates valid XML stream | Rejects DTD events or errors; zero external fetches |
| `SchemaFactory` | Compiles **approved** imports/includes | Rejects unknown external schemas |
| `Validator` | Passes XSD-valid payloads | Rejects bad types/order/QNames; ignores external hints |
| `TransformerFactory` | Runs trusted XSLT | Rejects `document()` and external stylesheets |
| JAXB/OXM | Binds valid JAXB root contracts | `StreamSource`/`SAXSource` never introduce unhardened parsers |
| Spring-WS SOAP inbound | Routes valid request to endpoint | Rejects DTD XML before business logic; zero egress |
| Spring-WS SOAP outbound | Marshals safe JAXB responses | Partner XML responses trigger zero external resolution in client |
| SOAP security | Verifies valid signed requests | Rejects tampered body/header |
| HTTP/MTOM | Accepts SOAP/attachments within quota | Rejects over-size/depth/time inputs |

A mocked SOAP unit test is **insufficient** if it skips the real HTTP parser/message factory. Conversely, a passing HTTP integration test does not prove a separate XSLT compiler is safe if XSLT was never exercised.

### 12.5. "Setter Accepted" and "Behavior Denied" Are Two Separate Gates

Distinguish two verification gates:

**Configuration gate**

~~~text
Security feature/property mandatory?
  ├─ set/get/provider contract supported → proceed to behavior test
  └─ Unsupported/unknown → FAIL startup/test
~~~

**Behavior gate**

~~~text
Real untrusted XML traverses exact code path?
  ├─ DTD/external resource blocked, listener 0 requests → PASS
  └─ External access occurs, policy-violating parse succeeds, bypass → FAIL
~~~

`getFeature`/`getProperty` helps introspection where supported, yet **read-back values do not replace behavioral tests**. Implementations can accept a property while the live execution path uses another instance.

## 13. Java XML Processing Limits: Preventing Resource Exhaustion

Blocking XXE alone does not stop valid but giant XML payloads, deep nesting, huge attribute counts, or attachments exhausting heap or temp disk. The JDK exposes **JAXP processing limits** as properties/system properties such as:

~~~text
jdk.xml.entityExpansionLimit
jdk.xml.totalEntitySizeLimit
jdk.xml.maxGeneralEntitySizeLimit
jdk.xml.maxElementDepth
jdk.xml.elementAttributeLimit
jdk.xml.maxOccurLimit
~~~

**Do not treat all of these as universal APIs:** they are JDK/provider-specific settings whose names and enforcement can differ in third-party XML parsers outside the JDK. Read your exact JDK documentation and verify with runtime tests.

### 13.1. Resource Limit Mapping Table

| Resource | Where to Enforce? |
|---|---|
| Raw HTTP request bytes | Reverse proxy, servlet container, HTTP message sender |
| SOAP Envelope/XML bytes | SOAP message factory and application-specific parsers |
| XML depth, element count, attributes | Parser limits + validation/business limits |
| Entity expansion and total entity size | JAXP provider limits; **ban DTDs whenever possible** |
| XSD regex/complexity | Trusted schema reviews, validator policies, timeouts |
| JAXB object graph size | Payload contracts, request quotas, memory bounds |
| MTOM/MIME attachment count/bytes | Multipart parser/transport/attachment layer |
| XSLT processing time/output size | Trusted stylesheets, time/resource budgets |
| Concurrent SOAP requests | Gateway rate limits, servlet threads, application admission |
| Temporary file space | Container disk quotas and cleanup policies |

### 13.2. Verify Limits at the Actual Data Ingestion Point

If a reverse proxy caps bodies at 10 MiB while an internal unproxied path on the SOAP server accepts 100 MiB, the overall defense is incomplete. If a 200 MiB MTOM binary rides inside a tiny XML envelope, an "XML text bytes" quota will not catch the binary.

Test **realistic inputs**, including both inline Base64 SOAP Bodies and MIME attachments, while measuring heap, disk, and CPU under target concurrency. Never run a giant "Billion Laughs" payload on shared test or production environments; use small controlled payloads and parser limits to prove enforcement.

## 14. Verify on the Deployed Artifact, Not Only in the IDE

A Maven/Gradle dependency change, Spring Boot upgrade, JDK image swap, or application server can silently select a **different provider**. Unit tests on a laptop can pass while the packaged JAR/container runs a different parser with weaker defaults.

### 14.1. Build an Implementation and Security Policy Inventory

| Component | Details to Keep in Build/Test Reports | Why |
|---|---|---|
| JVM | Version, vendor, image digest, JAXP properties | Defaults/limits may differ |
| Spring-WS | Version and actual `WebServiceMessageFactory` | SOAP parsing path |
| SAAJ/SOAP provider | Class/version/class loader | SOAP Envelope parsing |
| DOM/SAX/StAX | Provider class, property support, negative tests | DTD/external entity policy |
| `TransformerFactory` | Provider, access restrictions, `URIResolver` | XSLT/`document()` and imports |
| `SchemaFactory` | Provider, resolver, external schema policy | XSD imports and validation |
| JAXB runtime | Version, `Source` types, parser path | Unmarshalling may create its own parser |
| WSS4J | Version, signature/reference policy | Integrity, wrapping, header checks |
| HTTP/MTOM | Sender/parser, input/attachment quotas | Resource exhaustion |
| Contract assets | XSD/WSDL/XSLT/catalog versions and base URIs | Offline, reproducible resolution |

Record class names/versions in controlled **startup diagnostics or CI artifacts**; never dump SOAP payloads, secrets, or all Java system properties (which may hold credentials).

### 14.2. A Single SOAP Service May Run Multiple Parsers

~~~text
Custom XML utility
  └── DocumentBuilderFactory provider A

SOAP message factory
  └── SAAJ provider B
       └── XML parser/stream reader C

JAXB/OXM unmarshal
  └── JAXB provider D
       └── XML input provider E

XSD validation
  └── SchemaFactory provider F

XSLT transformation
  └── TransformerFactory provider G
~~~

Even when A and C both use JAXP, they are not necessarily the same instance, factory, or flag configuration.

### 14.3. Environments Where Tests Must Re-Run

- Executable Spring Boot JARs with nested JAR dependency loading.
- WARs inside application servers supplying server-provided XML/SAAJ providers.
- Containers using a different JRE/JDK than the build machine.
- CI test classpaths differing from runtime classpaths.
- Custom class loaders, module paths, or native images (where supported).
- New providers pulled transitively by plugins, SOAP clients, or dependencies.
- Changes to JDK security properties, XML processing limits, or schema resolvers.

When production selects a different provider, never fix it blindly by forcing an unreviewed global system property. Identify which component instantiates which parser and apply scoped configuration.

### 14.4. Regression Gates After Dependency Upgrades

Whenever upgrading JDK, Spring Boot, Spring-WS, JAXB, SAAJ, WSS4J, the HTTP stack, or schema assets, re-run:

1. Provider inventory and **fail-on-unsupported-security-setting** tests.
2. DOM/SAX/StAX DOCTYPE rejection.
3. External entity/file/HTTP sentinel tests with **0 outbound accesses**.
4. **Internal** XSD imports/includes compiling cleanly; external locations blocked.
5. Trusted XSLT transforms passing; external `document()`/stylesheets blocked.
6. Valid HTTP SOAP requests reaching endpoints and unmarshalling via JAXB.
7. Malicious SOAP requests never entering business layers or leaking data.
8. WS-Security signed/unsigned/tampered cases and attachment/MTOM limits.
9. Compare results **inside the final packaged artifact/container** against the approved baseline.

Never compare provider class names by string equality alone and assume nothing changed; the same class name can change behavior across patches.

## 15. Combining XML Security with Contract-First SOAP and WS-Security

### 15.1. Internal XSD/WSDL Must Resolve Without Internet Dependency

An application schema tree may look like:

~~~text
xsd/orders/orders.xsd
  ├── xs:include → order-types.xsd
  └── xs:import  → ../common/common.xsd
                        └── xs:include → common-types.xsd
~~~

When `SchemaFactory` blocks external schema access while internal files must still load, provide a resolver/catalog **mapping approved system IDs** to classpath resources. Ensure `Source` base URIs are complete and block path traversal.

Never set `ACCESS_EXTERNAL_SCHEMA="all"` to "fix import errors". Test both directions: **trusted dependencies succeed** and **unapproved references fail**.

Keep two scenarios distinct:

- **Server parsing SOAP requests:** never trust client-supplied `xsi:schemaLocation` or external DTDs.
- **Client fetching WSDL from an approved partner:** governed by separate HTTPS and XML resource policies allowing only vetted endpoints, certificates, and trust anchors.

### 15.2. WS-Security Does Not Replace Parser Hardening

WSS4J/WS-Security verifies SOAP signatures, tokens, timestamps, and encryption, yet if the parser accesses external entities **before signature verification**, XXE already occurred.

Conversely, an XML parser with DTDs disabled does not prevent **XML Signature Wrapping**. Ensure business handlers consume the exact elements covered by signed references/security policy, never a same-named sibling.

- XSD validation is not authentication.
- SOAP `@PayloadRoot` matching a QName does not prove caller authorization.
- TLS certificate/hostname checks do not replace WS-Security message signatures.
- Presence of a `wsse:Security` Header does not prove the signature was verified.
- Never mutate signed DOM nodes between verification and business use.
- Never log decrypted SOAP payloads, tokens, private keys, raw signatures, or attachments.

### 15.3. Handle Errors at the Right Layer Without Leaking Information

| Failure Point | Expected Behavior |
|---|---|
| Parser rejects DOCTYPE/external entity | Zero resource access; controlled HTTP/SOAP error |
| XSD fails to compile at startup | **Fail startup**, never serve as if validated |
| Payload violates XSD | Contract Fault without dumping raw XML |
| Wrong SOAP version/Envelope | Protocol rejection before business logic |
| Invalid WS-Security signature | Reject message, never invoke endpoint |
| XSLT external URI blocked | Never fall back to unrestricted transformer |
| MIME/MTOM exceeds limits | Reject, clean up temp files, no OOM |
| Provider lacks mandatory hardening | **Fail closed**, fix config/provider |

Some failures occur **before** `EndpointExceptionResolver` and `EndpointInterceptor`. Never assume all of them emit detailed SOAP Faults. What matters is zero side effects, zero network egress, and zero leakage on invalid inputs.

### 15.4. Safe Observability

Log controlled metadata:

~~~text
service=orders
stage=xml_parse
failure_class=DOCTYPE_REJECTED
provider_id=approved-jaxp-runtime
result=denied
~~~

Never put raw XML, caller-supplied external URIs, certificate secrets, sensitive file paths, or input-containing exception messages into logs or metric labels. Internal stack traces for debugging belong in protected storage with redaction and retention policies.

## 16. Case Study: DOM Tests Pass, Yet the SOAP Server Calls an External URL

### 16.1. Symptom

A team builds a `SecureDomFactory` blocking DOCTYPEs, and its unit tests pass. However, a sandbox HTTP integration test sends a SOAP request containing an external entity pointing to a **test listener**; the listener logs an inbound HTTP request from the application.

What does this contradiction prove?

- The unit test proves only the behavior of the **factory invoked inside the unit test**.
- The SOAP integration test proves **at least one component along the live request path** allowed external resolution.
- From those two results alone, you cannot yet pinpoint whether the culprit is SAAJ, JAXB, an interceptor, XSLT, or `SchemaFactory`.

### 16.2. Possible Root Causes

1. The SOAP message factory uses a different parser, not `SecureDomFactory`.
2. A SOAP Header logger/interceptor re-parses raw XML using a default DOM/SAX provider.
3. The JAXB runtime receives a `StreamSource` and spawns an unhardened internal parser.
4. The XSD validator uses a resource resolver fetching URLs from schema or instance hints.
5. An XSLT transformation runs `document()` against an external URI.
6. A custom entity/URI resolver bypasses security policy.
7. The container/classpath swapped the StAX/SAAJ/JAXP provider relative to the test runner.
8. A parser was configured **after** the instance was created and started parsing.

### 16.3. Evidence-Based Resolution Workflow

~~~mermaid
flowchart TD
    A["HTTP SOAP request with sentinel reference"] --> B{"Did test listener see outbound call?"}
    B -->|No| C["Verify parser rejected + endpoint did not run"]
    B -->|Yes| D["Inventory SOAP factory/JAXB/JAXP providers"]
    D --> E["Isolate component issuing external resolution"]
    E --> F["Configure/select proper provider and resolver"]
    F --> G["Fail closed if security setting unsupported"]
    G --> H["Re-run test inside packaged artifact"]
    H --> I["Regressions: valid SOAP, XSD, WSS, MTOM"]
~~~

In a test environment, isolate components progressively to pinpoint **which one opens the outbound connection**. Never disable WS-Security or XSD validation in production just to troubleshoot faster. Once fixed, re-test valid XML and trusted XSD imports so "fixing XXE" does not break the SOAP contract.

### 16.4. Incident Closure Criteria

| Criterion | Evidence |
|---|---|
| XML DOCTYPE rejected | Parser/HTTP integration test |
| Zero SSRF/external resolution | Test listener received 0 requests |
| Actual providers identified | Runtime inventory and dependency versions |
| Valid XML still works | Positive SOAP endpoint/JAXB/XSD tests |
| Internal XSD imports/includes intact | Offline schema compilation test |
| Signed SOAP messages verify | WS-Security valid/tampered tests |
| Faults/logs leak no secrets/URLs | Synthetic-secret test |
| Verified on deployed artifact | CI job running exact production JDK/container image |

**Lesson:** "hardening one parser" does not mean "hardening the entire application". XML security is an **end-to-end** property of the real data path.

## 17. Practice Exercises with Answers

### Exercise 1 — Enabling Only `FEATURE_SECURE_PROCESSING`

A developer sets only `FEATURE_SECURE_PROCESSING=true` and declares DOM, StAX, XSLT, and SOAP immune to XXE. Is that valid?

**Answer:** No. Each provider/factory has its own policies; block DTDs/external resources explicitly, check real support, and run negative tests on the actual execution path. FSP does not replace all dedicated limits and properties.

### Exercise 2 — Unsupported Security Setter

`DocumentBuilderFactory` throws `ParserConfigurationException` when setting `disallow-doctype-decl`. Can we catch and ignore it to keep serving SOAP?

**Answer:** Not if banning DTDs is mandatory. Fail closed, swap the provider/config or supply an equivalently verified control, and test that DOCTYPEs are actually rejected.

### Exercise 3 — Entity Content Absent from Response

When sending XML with an external entity, the response omits the sentinel content. Does that prove the server never read the external resource?

**Answer:** No. You must prove **zero outbound connections or file reads** occurred—e.g., 0 hits on the test listener and parser rejection before business logic. Absence from the response is insufficient.

### Exercise 4 — Internal XSD Fails to Load

After setting `ACCESS_EXTERNAL_SCHEMA=""`, `orders.xsd` cannot resolve `../common/common.xsd`. Should we enable `http,file` for all URIs?

**Answer:** No. Implement an allowlisted XML Catalog/`LSResourceResolver`, preserve base URIs/`systemId`s, and load only approved schema resources. Test both positive local imports and negative remote references.

### Exercise 5 — JAXB and StAX

`Jaxb2Marshaller` receives a `StAXSource`, yet you only hardened `DocumentBuilderFactory`. Why is that insufficient?

**Answer:** `StAXSource` wraps a reader created by `XMLInputFactory`/another provider. Verify `SUPPORT_DTD`, external entity policy, the actual reader, and behavior along the real client/endpoint path.

### Exercise 6 — XSLT `document()`

The input XML parser blocks DOCTYPEs; a client-supplied stylesheet calls `document()` on an external URL. Is the service safe?

**Answer:** No. `TransformerFactory`/`URIResolver` must restrict external documents/stylesheets and accept only trusted stylesheets; a safe DOM parser does not stop XSLT behaviors.

### Exercise 7 — SOAP Parser Fails Before Endpoint

An integration test sends SOAP with a DOCTYPE and receives an HTTP error instead of an `EndpointExceptionResolver`-generated SOAP Fault. Is that necessarily a security failure?

**Answer:** No. Parsers can reject ahead of dispatch. Verify safe denial, zero egress, zero side effects, and zero leaks; exact SOAP Fault requirements depend on binding and contract.

### Exercise 8 — JAXB Successfully Builds a DTO

A SOAP request unmarshals into a `GetOrderRequest` object. Can we conclude XSD facets and WS-Security signatures are valid?

**Answer:** No. JAXB, XSD validation, WS-Security, and business authorization are separate controls. Configure and test each layer.

### Exercise 9 — Provider Changes After JDK Upgrade

CI runs an older JDK build, while the production container runs a newer JRE and a new StAX provider. Why must XML security tests re-run?

**Answer:** Service loading, defaults, supported features/properties, and parser behavior can change. Verify actual providers and re-run positive/negative tests on the packaged runtime.

### Exercise 10 — Huge MTOM Attachment

The SOAP XML Body is 5 KiB, yet the MTOM attachment is 500 MiB. The XML parser blocks DTDs and limits depth—is that enough?

**Answer:** No. Enforce MIME/attachment counts, decoded bytes, streaming/spooling, temp disk, timeouts, concurrency, and cleanup limits. XML parser flags do not govern binary attachments.

### Exercise 11 — XML Signature Wrapping

The SOAP Body has two same-named elements where one is signed; business code reads the other via overly broad XPath. DTDs are disabled. Does risk remain?

**Answer:** Yes. Code may consume a node **different from the signature/reference-verified node**. Use a WS-Security library and policy binding verification strictly to the exact data consumed by business logic; DTD policy does not stop signature wrapping.

### Exercise 12 — Logging Exceptions

The parser rejects an external DTD carrying an attacker-supplied URL. Logging writes the raw exception and XML into metric labels. What are the risks?

**Answer:** Information disclosure, log injection, metric cardinality explosion, and long-term retention of attacker-controlled data. Emit only allowlisted error categories/operation codes with redaction and retention controls.

## 18. Checklist for Verifying Security on the Real Implementation

### 18.1. Inventory and Ownership

- [ ] Identified exact Java runtime/vendor/version and final container artifact.
- [ ] Identified Spring-WS version, `WebServiceMessageFactory`, and real SAAJ provider.
- [ ] Inventoried DOM/SAX/StAX/`TransformerFactory`/`SchemaFactory` providers.
- [ ] Identified JAXB `Source` paths and the parser actually used by the unmarshaller.
- [ ] Mapped **which layer, which instance, and whether before or after parsing** each XML security control runs.
- [ ] Verified factory/provider classes and mandatory property support at startup/testing.
- [ ] Ensured every unsupported mandatory security setting **fails closed**.
- [ ] Eliminated unrestricted fallbacks and catch-and-ignore hardening code.
- [ ] Ensured mutable factories/`Validator`s are never shared improperly across request threads.

### 18.2. XML Parsers and Resource Access

- [ ] DOM parser disallows DOCTYPE per policy.
- [ ] SAX/`XMLReader` blocks external general/parameter entities and external DTDs.
- [ ] StAX `XMLInputFactory` disables DTDs/external entities per policy, behavior tested.
- [ ] XInclude disabled unless explicitly required.
- [ ] `TransformerFactory` restricts external DTDs and XSLT stylesheets/documents.
- [ ] `SchemaFactory`/`Validator` never load unapproved external schemas.
- [ ] Internal XSD imports/includes and XSLT resolve only via allowlisted resources/catalogs.
- [ ] Never rely on SOAP caller `xsi:schemaLocation` as the server contract.
- [ ] Verified via **behavioral tests**, not just feature getters.
- [ ] Added network/file sentinel tests confirming **0 external resource accesses**.
- [ ] Added positive tests for valid XML/XSD/XSLT so hardening never breaks legitimate traffic.

### 18.3. SOAP, JAXB, Security, and Limits

- [ ] HTTP SOAP integration tests exercise the application's actual message factory.
- [ ] Rejected inputs never reach `@Endpoint`/business services.
- [ ] SOAP Body/Header namespaces and QNames are handled accurately by the parser.
- [ ] XSD validation is enabled explicitly rather than inferred from JAXB model existence.
- [ ] WS-Security signing/encryption/verification and certificate trust are tested separately.
- [ ] Protected against signed-node confusion / XML Signature Wrapping per policy.
- [ ] SOAP Faults/logs exclude raw XML, tokens, file contents, private keys, and PII.
- [ ] Enforced HTTP body limits, XML depth/entity/attribute limits, concurrency caps, and timeouts.
- [ ] Bounded MTOM/XOP/MIME part counts, decoded bytes, disk usage, and streams.
- [ ] Avoided logging full SOAP messages in interceptors solely for debugging.
- [ ] Prevented runtime from opening external URLs supplied by input XML or unvetted resolvers.

### 18.4. CI, Deployment, and Interoperability

- [ ] Re-run tests after JDK/Spring-WS/SAAJ/JAXB/WSS4J/provider upgrades.
- [ ] Run tests against the actual deployed executable JAR/WAR/container image.
- [ ] Included **offline** tests proving trusted XSD/WSDL dependencies still resolve.
- [ ] Included **negative egress** tests for DOCTYPE, external entities, XSLT, and schemas.
- [ ] Included regression tests for document/literal SOAP, SOAP Faults, and JAXB round trips.
- [ ] Included MTOM and independent client compatibility tests where required by contract.
- [ ] Enforced policy review for changes to external access properties, XML catalogs, or resource resolvers.
- [ ] Stored test results with clear provider/version/environment fingerprints.
- [ ] Configured monitoring/alerting for parser rejections and quota violations without capturing raw payloads.
- [ ] Distinguished technical completion from security audit/QA and production readiness testing.

### 18.5. Quick Verification Reference Table

| To Verify… | Inspect |
|---|---|
| XML string parsed to DOM | `DocumentBuilderFactory` and actual input parse |
| Event-based SAX XML | `SAXParserFactory`, `XMLReader`, and resolver |
| Streaming XML | `XMLInputFactory`, `XMLStreamReader`, actual provider |
| XSLT | `TransformerFactory`, `URIResolver`, external access properties |
| XSD imports/validation | `SchemaFactory`, `Validator`, `LSResourceResolver` |
| JAXB objects | `Source` origin, pre-JAXB parser, XSD validation |
| SOAP inbound | `WebServiceMessageFactory`, SAAJ provider, servlet integration |
| SOAP WS-Security | WSS4J/security policy and exact signed elements |
| HTTPS/certificates | TLS message sender, truststore, hostname verification |
| XXE/SSRF truly blocked | End-to-end sentinel test with **zero outbound access** |
| Safe upgrade | Re-test on **packaged production-like runtime** |

**Remember:** XML security configuration only matters when the **exact implementation in use actually enforces it on the data path requiring protection**. In Spring Web Services, inventory real providers, apply fail-closed security properties, test DOCTYPE/external entities/external schemas/XSLT with controlled fixtures, and verify end-to-end SOAP requests never open unauthorized resources. At the same time, keep XSD/WSDL/JAXB working with approved resources, test WS-Security and resource limits, and re-run tests whenever the JDK, message factory, or dependencies change.

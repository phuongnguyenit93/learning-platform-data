# Preventing External Resource Resolution at Parsers, Marshallers, and Transformers

## 1. Why Does SOAP XML Need a Resource Resolution Policy?

In **Spring Web Services (Spring-WS)**, a SOAP message can pass through several XML components before becoming business data: the SOAP message factory, DOM/SAX/StAX parsers, JAXB/OXM, XSD validators, XSLT transformers, and interceptors. If any component is permitted to **automatically load resources declared in XML or stylesheets**, a seemingly valid message can cause the server to access local files, call internal URLs, or consume unexpected resources.

This represents a major risk group across **XML External Entity (XXE)**, **server-side request forgery (SSRF)**, and **XML denial of service**. Sometimes the flaw does not lie in the SOAP Body: an XSLT stylesheet using `document()`, an XSD with `xs:import` pointing to the internet, or a `Source` pre-parsed with an unconfigured factory also opens external resource resolution paths.

This lesson belongs to the **XML Processing Security** chapter of the **SPRING_WEB_SERVICES** module, set in the context of developing **contract-first** SOAP services with XSD/WSDL, JAXB, Spring-WS endpoints/clients, SOAP Faults, interceptors, WS-Security, certificates, and interoperability testing.

### What Will You Learn?

After this lesson, you will be able to:

1. Explain what **external resource resolution** means in parsers, XSD validators, transformers, and JAXB/OXM.
2. Distinguish **initial XML input** from **auxiliary resources that XML asks the processor to load**.
3. Block `DOCTYPE`, external entities, external DTDs, XInclude, schema imports, and XSLT external resources.
4. Securely configure DOM, SAX, and StAX via JAXP.
5. Understand the limits of `Jaxb2Marshaller.setSupportDtd(false)` and `setProcessExternalEntities(false)` when given a `DOMSource` or `StAXSource`.
6. Apply `XMLConstants.ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, and `ACCESS_EXTERNAL_STYLESHEET` accurately at each layer.
7. Design **allowlisted, offline, fail-closed** resolvers/catalogs without letting `return null` fall back to default resolution.
8. Place protections on both SOAP inbound paths and SOAP clients reading responses, not solely inside endpoints.
9. Test for zero unintended file/network access and distinguish XML/security rejections from SOAP Faults.
10. Know when "XXE disabled" alone is insufficient against CPU/memory exhaustion, SSRF, or XML Signature Wrapping.

## 2. A Crucial Boundary: XML Data Has No Right to Grant I/O Access

For example, a SOAP client sends a request:

```xml
<sh:GetShipmentStatusRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:shipmentId>SHP-1042</sh:shipmentId>
</sh:GetShipmentStatusRequest>
```

This is purely business data. The server **does not need to open an external URL or file** to read `shipmentId`.

Conversely, XML can contain constructs that make a processor think it should fetch content from elsewhere:

- `DOCTYPE` with an external subset.
- Entities with `SYSTEM` or `PUBLIC` identifiers.
- `xsi:schemaLocation` or `xs:import`/`xs:include`.
- `xi:include` when XInclude is enabled.
- XSLT `xsl:import`, `xsl:include`, or the `document()` function.
- A URI passed directly via `StreamSource(String systemId)`, `SAXSource`, or custom resolvers.

**Principle:** XML arriving from clients/partners is untrusted data. It must never choose internal files, network URLs, stylesheets, or schemas that the application loads. Truly required resources must be chosen by **approved application code and configuration**.

### 2.1. Attack Surface Diagram

```mermaid
flowchart TD
    A[Untrusted SOAP XML bytes] --> B[SOAP message factory / XML parser]
    B --> C[JAXB/OXM unmarshal]
    B --> D[XSD validation]
    B --> E[XSLT/Transformer]
    C --> F[Domain command]
    D --> F
    E --> F
    B -. Entity / external DTD .-> X[File, DNS, HTTP]
    D -. XSD include / import .-> X
    E -. xsl:include / document() .-> X
    G[Application-owned schemas/stylesheets] --> D
    G --> E
    X --> H[SSRF, file disclosure, resource exhaustion]
```

Dotted lines show **behaviors that must be prevented or restricted**. Never assume blocking at `JAXB` blocks the SOAP message factory's parser, or blocking the parser blocks XSLT stylesheets.

## 3. External Entities, External Subsets, and Expansion

An XML document can declare a DTD and entities:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE status [
  <!ENTITY label "SHP-1042">
]>
<status>&label;</status>
```

This is an **internal entity**; it needs no network or file access. However, the parser still expands its content. Nested entities with rapidly growing sizes can cause resource exhaustion even without external URLs.

Example of an **external entity** using a dummy endpoint only:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE status [
  <!ENTITY remote SYSTEM "https://untrusted.invalid/probe.txt">
]>
<status>&remote;</status>
```

If the parser allows external entity resolution, it may attempt to contact an unapproved address. Replacing the URI with a file URI pointing to a local resource introduces unauthorized file disclosure risk.

**The XML snippets above are test fixtures showing what must be rejected**, not how valid SOAP requests are written. In typical SOAP services, the safest and clearest control is to **reject `DOCTYPE` completely**.

### 3.1. What Can Happen

| Scenario | Impact |
| --- | --- |
| Entity referencing `file:` | Reads local file contents if process permissions allow |
| Entity referencing `http:` or `https:` | SSRF, requests to internal networks or the internet |
| External parameter entity | Fetches resources while processing DTD, sometimes before reading Body |
| Repeated entity expansion | CPU/memory exhaustion |
| XInclude | Reads other resources even when DTD is disabled |
| XSD import/include | Fetches schemas from URIs in contracts/inputs |
| XSLT `document()`/import/include | Fetches additional XML or stylesheets |
| Custom URI resolver without host checks | Bypasses JAXP default policies |

Not every processor shares the same defaults or failure modes. Some ignore entities, some throw exceptions, and some fetch the resource. **Always test on your exact JDK, XML provider, and library versions.**

## 4. Three Resource Types to Distinguish

| Resource Type | Who Chooses It? | How to Control |
| --- | --- | --- |
| **Original input**: SOAP XML bytes read by the endpoint | Transport/application | Size limits, trusted sources, URL allowlists if fetched |
| **External reference in XML**: entities, DTD, XInclude | Untrusted XML content | Reject DTD, disable externals, fail-closed resolvers |
| **Stylesheet/schema dependencies**: XSLT imports or XSD includes | XSL/XSD or XML hints | Application-owned artifacts, catalog/allowlist, no network fallback |

A subtle point: `XMLConstants.ACCESS_EXTERNAL_*` primarily controls **external references a processor attempts to resolve**; it **does not stop an application from calling**:

```java
new java.net.URL(userSuppliedUrl).openStream();
```

or:

```java
new javax.xml.transform.stream.StreamSource(userSuppliedUrl);
```

If application code passes an untrusted URL as **the initial input**, parser restrictions do not replace destination allowlists, SSRF protections, and egress firewalls.

## 5. Default Policy for Contract-First SOAP

For most SOAP endpoints serving published WSDL/XSD contracts:

1. **Reject DOCTYPE** in XML requests and responses.
2. **Disable external entities and external DTDs** in every parser created by code.
3. **Disable XInclude** unless genuinely required by an approved contract.
4. **Block external schema/stylesheet access** in validators and transformers.
5. **Load schemas and stylesheets from application resources**, never from client-declared URIs.
6. When imports/includes are needed, use an **allowlisted catalog/resolver pointing to local resources**.
7. **Fail closed** if a processor does not support a mandatory security property.
8. Add byte size, XML depth, entity expansion, and CPU/time/memory limits.
9. Apply the same policy to **both SOAP servers and SOAP clients** parsing partner responses.
10. Test with rejection payloads and verify **zero unintended I/O**.

This policy does not replace TLS/mTLS, WS-Security signatures/timestamps, XSD validation, or user-level authorization.

## 6. Three JAXP Property Groups to Remember

In Java, these constants belong to `javax.xml.XMLConstants`, **not** `jakarta.xml`:

| Constant | Which References It Controls | Typical APIs |
| --- | --- | --- |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | External DTDs and external entity references | DOM/SAX, SchemaFactory, Validator, TransformerFactory |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | External XSD references via imports/includes/schema hints | SchemaFactory, Validator, validating parsers |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` | Stylesheet imports/includes, XSLT `document()` | TransformerFactory/Transformer |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Instructs processor to enforce provider safe-processing limits | DOM, SAX, TransformerFactory, SchemaFactory |

`ACCESS_EXTERNAL_*` values are lists of permitted **protocols**. `""` means **no external protocols allowed**. `"all"` is overly broad. Values like `"file"` or `"https"` restrict only the **scheme**, not specific directories or hosts.

### 6.1. Why Not Enable `FEATURE_SECURE_PROCESSING` Alone?

`FEATURE_SECURE_PROCESSING` (FSP) activates provider- and JDK-dependent safeguards, including certain processing limits. However:

- Some JAXP defaults still allow external access under default FSP behavior.
- Enabling FSP alone does not replace rejecting DTDs, setting `ACCESS_EXTERNAL_*=""`, or controlling resolvers.
- Custom providers may interpret or reject properties differently.
- FSP does not know whether the application itself opened a URL before invoking the parser.

**Configure each processor explicitly**, then verify with tests. The Oracle JAXP Security Guide distinguishes **explicitly enabled FSP via API** from implementation defaults; never assume another environment behaves identically.

### 6.2. Prefer Deny-by-Default Over Permissive Settings

```java
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
```

is far safer than:

```java
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "all");
```

Never add `"file,http,https"` just to "fix a schema-not-found error". Fix how schemas are packaged or use an allowlisted resolver/catalog.

## 7. DOM: Configuring `DocumentBuilderFactory` to Reject DTDs

For small/medium XML needing a DOM tree, harden the factory **before** creating a builder:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureDom {

    public static DocumentBuilder newBuilder() throws Exception {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External entity resolution is forbidden");
        });
        return builder;
    }

    public static Document parse(InputStream input)
            throws Exception {
        return newBuilder().parse(input);
    }
}
```

This snippet targets common JAXP providers; `disallow-doctype-decl` is a Xerces-family feature URI and may not be supported by every provider. **If a mandatory setting throws `ParserConfigurationException` or `IllegalArgumentException`, abort startup/request rather than catching and continuing with an unprotected parser.**

### 7.1. Why Both Reject `DOCTYPE` and Set `EntityResolver`?

Rejecting `DOCTYPE` is the primary defense. A throwing `EntityResolver` adds a second barrier if a provider handles DTDs through another path or configuration shifts. It also makes the **"no external entity resolution"** policy explicit during code review.

`setExpandEntityReferences(false)` only adjusts how DOM builds entity reference nodes; it is **not** a substitute for blocking external resources.

### 7.2. XInclude Is a Separate Path

`XInclude` allows XML to include external content via `xi:include` if enabled on the processor. It operates independently of external DTD resolution. Keep `factory.setXIncludeAware(false)` under standard SOAP policy; a parser with DTDs disabled but XInclude enabled can still read external resources through another door.

### 7.3. Never Pass a Client-Supplied String Path to `parse`

Prefer `parse(InputStream)` obtained from a size-bounded request body. Overloads taking `String uri` treat the URI as the input source; if a caller controls that URI, that becomes an SSRF/file-access issue **outside** entity reference controls.

## 8. SAX: Configuring the Parser and Using `XMLReader` Directly

SAX fits event-based XML streaming, yet `SAXParserFactory` and `XMLReader` still require hardening:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureSax {

    public static XMLReader newReader() throws Exception {
        SAXParserFactory factory =
                SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true);

        XMLReader reader =
                factory.newSAXParser().getXMLReader();

        reader.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false);
        reader.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false);
        reader.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false);

        reader.setEntityResolver((publicId, systemId) -> {
            throw new org.xml.sax.SAXException(
                "External entity resolution is forbidden");
        });

        return reader;
    }

    public static void parse(
            InputStream input, DefaultHandler handler)
            throws Exception {
        XMLReader reader = newReader();
        reader.setContentHandler(handler);
        reader.parse(new InputSource(input));
    }
}
```

`XMLReader` features also use provider-dependent URIs. If a mandatory protection is unsupported, **fail closed**. For a `SAXSource` passed to JAXB/XSLT, supply this exact hardened `XMLReader` and create the `InputSource` from an application-controlled stream.

### 8.1. A Pitfall of `SAXParser.parse(handler)`

Some `SAXParser.parse(..., DefaultHandler)` overloads install the handler itself as the entity resolver, replacing a previously configured `EntityResolver`. To control external resolution reliably, **call `XMLReader.parse(...)` directly after setting the parser, handler, and resolver**, as shown above.

### 8.2. Namespace Awareness Remains Mandatory

In contract-first SOAP, verify QNames as `{namespaceURI}localPart`, not prefixes alone. A parser lacking namespace awareness can break routing and validation logic even when XXE is blocked.

## 9. StAX: Disabling DTDs and External Entities via Properties

With `XMLInputFactory`:

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SecureStax {

    public static XMLInputFactory newFactory() {
        XMLInputFactory factory =
                XMLInputFactory.newFactory();

        factory.setProperty(
            XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            Boolean.FALSE);

        factory.setXMLResolver(
            (publicId, systemId, baseUri, namespace) -> {
                throw new XMLStreamException(
                    "External resource is forbidden");
            });

        return factory;
    }

    public static void inspect(InputStream input)
            throws XMLStreamException {

        XMLStreamReader reader =
                newFactory().createXMLStreamReader(input);

        try {
            while (reader.hasNext()) {
                reader.next();
                // Process only application-required events.
            }
        } finally {
            reader.close();
        }
    }
}
```

`XMLInputFactory.SUPPORT_DTD=false` rejects or disables DTD processing depending on the provider; `IS_SUPPORTING_EXTERNAL_ENTITIES=false` blocks external entity processing. A throwing resolver adds defense-in-depth. Never swallow exceptions if an implementation rejects a required property.

### 9.1. StAX Does Not Automatically Prevent All DoS

- A document with excessive events can still consume CPU.
- Extremely long attribute/text values require size bounds.
- If a SAX/DOM parser already parsed the XML before wrapping it into a StAX structure, configuring a StAX factory afterward does not undo the earlier parse.
- If the application passes a `StAXSource` directly to JAXB, JAXB adapter security flags **cannot reconfigure** the already-created `XMLStreamReader`.

### 9.2. Close Resources in the Right Owner

`XMLStreamReader.close()` closes reader state; whether it closes the underlying `InputStream` depends on ownership and implementation. Whoever creates the input stream must manage its lifecycle explicitly; never abandon a stream relying solely on the parser's `close()`.

## 10. Choose Protections by `Source` Type, Not Library Name

Spring OXM and JAXP operate on `javax.xml.transform.Source`:

| Source | Actual Input | Where to Harden |
| --- | --- | --- |
| `StreamSource` | Reader/InputStream/systemId | The parser chosen by the library, or wrap in hardened SAX/StAX |
| `SAXSource` | `XMLReader` + `InputSource` | **The application-supplied `XMLReader`** |
| `DOMSource` | **Already-constructed** DOM node/document | **The parser that built the DOM earlier** |
| `StAXSource` | **Already-created** `XMLStreamReader`/`XMLEventReader` | **The StAX factory that created the reader earlier** |
| `JAXBSource` | JAXB object | Not raw unparsed XML bytes; still check adapter/serialization |

**Key point:** if an unsafe DOM parser already resolved an external entity and placed its content in the DOM, setting `setProcessExternalEntities(false)` on JAXB afterward **cannot undo the file read that already happened**. Likewise, once an unsafe StAX reader reads events, the layer receiving `StAXSource` cannot retroactively harden that reader.

Therefore, secure **whatever produces the `Source`**, not just the API consuming it.

## 11. JAXB Unmarshaller: Reading XML Is the Main Risk Point

JAXB `Marshaller` primarily serializes Java objects to XML; `Unmarshaller` converts XML to Java objects. **External resolution usually occurs while reading XML**, i.e., in the unmarshaller or the parser it uses.

A safe approach is to pass JAXB a hardened StAX reader:

```java
import java.io.InputStream;
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;
import javax.xml.stream.XMLStreamReader;

public final class SecureJaxbRead {

    public static Object read(
            JAXBContext context, InputStream input)
            throws Exception {

        XMLStreamReader reader =
                SecureStax.newFactory()
                        .createXMLStreamReader(input);

        try {
            Unmarshaller unmarshaller =
                    context.createUnmarshaller();

            return unmarshaller.unmarshal(reader);
        } finally {
            reader.close();
        }
    }
}
```

This example uses Jakarta JAXB, matching modern Spring Framework/Spring-WS. Legacy stacks using `javax.xml.bind.*` have different packages/APIs; **never mix Jakarta and Javax generated annotations** in the same runtime.

### 11.1. Why Not Simply Call `unmarshal(InputStream)`?

`Unmarshaller.unmarshal(InputStream)` lets the JAXB provider choose its own parser. Some providers enable safe defaults, but behavior can vary across runtimes and configurations. Supplying a hardened `XMLStreamReader` or `SAXSource` gives the application explicit control over the parser handling untrusted input.

Test the actual production code path; never infer JAXB is safe solely because an isolated DOM unit test passes.

### 11.2. Schema-Validated Unmarshalling Differs from Parsing

If you call `unmarshaller.setSchema(schema)`, preparing the `Schema` and resolving XSD imports must also be secured, **independently** of whether the request XML parser rejects entities. Both boundaries need separate hardening and testing.

## 12. Spring `Jaxb2Marshaller`: Actual Settings and Their Limits

Spring Framework provides `org.springframework.oxm.jaxb.Jaxb2Marshaller` for JAXB/OXM on `@Endpoint` and `WebServiceTemplate`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class ShipmentJaxbConfig {

    @Bean
    public Jaxb2Marshaller shipmentMarshaller() {
        Jaxb2Marshaller marshaller =
                new Jaxb2Marshaller();

        marshaller.setContextPath(
            "com.example.shipment.contract.v1");

        marshaller.setSupportDtd(false);
        marshaller.setProcessExternalEntities(false);

        return marshaller;
    }
}
```

According to Spring Framework 6.x Javadoc, both options default to **`false`**. Setting them explicitly in security-sensitive code makes the policy easy to review and verify.

However, the Javadoc also notes:

- `setProcessExternalEntities(...)` controls external entity processing when the `Source` passed to `unmarshal(Source)` is a **`StreamSource` or `SAXSource`**.
- It has **no effect** on an already-created `DOMSource` or `StAXSource`.
- Setting `setProcessExternalEntities(true)` also enables `setSupportDtd(true)`.

### 12.1. Do Not Confuse the `Marshaller` Name with All XML Parsing

`Jaxb2Marshaller` is an adapter implementing both `Marshaller` and `Unmarshaller`. The class name does not mean `marshal(...)` reads external files, nor does a configured bean protect every parser in the application.

Risks lie in:

1. How **input XML is parsed** before and during unmarshalling.
2. Loading/compiling the **XSD/schema** attached to the marshaller.
3. Custom `XmlAdapter`s, resolvers, or listeners written by the application if they perform file/network I/O.
4. Transformations before or after JAXB.

`Marshaller.JAXB_SCHEMA_LOCATION` can emit a schema-location hint into output XML; that property **should never be assembled from arbitrary caller-supplied URLs** encouraging recipients to fetch untrusted schemas.

### 12.2. Spring-WS Endpoint Receiving JAXB Objects

Example:

```java
@Endpoint
public class ShipmentEndpoint {
    private static final String NS =
            "urn:example:shipment:v1";

    @PayloadRoot(
        namespace = NS,
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse status(
            @RequestPayload GetShipmentStatusRequest request) {
        // Request data already passed through SOAP parser before entering method.
        return applicationService.getStatus(request);
    }
}
```

This is an **illustrative skeleton**, assuming generated JAXB types and the application service already exist. Receiving an object in the method does not prove the SOAP message factory parser, XSD validator, or unmarshaller are all hardened. You must audit the *entire pipeline*.

## 13. Spring-WS `MessageFactory`: Parsing Happens Before the Endpoint

A Spring-WS service typically follows this pipeline:

```text
HTTP transport / MessageDispatcherServlet
              |
              v
WebServiceMessageFactory (e.g., SAAJ)
              |
              v
SOAP Envelope / Header / Body representation
              |
              v
Endpoint mapping / EndpointInterceptor
              |
              v
JAXB / Payload parsing / Adapter
              |
              v
@Endpoint -> Application use case
```

**A malicious request can trigger the parser before `@Endpoint` or the JAXB bean ever runs.** Therefore:

- Never base your entire XXE prevention plan on a utility called from a handler method.
- Inspect the configuration, provider, and version of the **SOAP message factory/SAAJ** in use.
- Inspect the corresponding SOAP client when **reading partner responses**.
- If the framework uses DOM/SAX/StAX internally, verify in tests that it rejects DTDs/external references along that exact code path.
- Configure gateway/container request body limits early so parsers cannot allocate excessive memory before quota interceptors run.

No single Java property guarantees that **every** XML provider, JAXB runtime, SAAJ implementation, XSLT engine, and WSS4J component is blocked from external resource access.

### 13.1. XML Security Is Not WS-Security

**XML processing security** ensures XML data cannot trick the server into reading arbitrary URIs/files or exhausting resources.

**WS-Security** enforces message-level authentication, integrity, confidentiality, and timestamps per policy. A valid signature **does not replace** parser hardening; the parser still has to read XML just to locate the region whose signature must be checked.

## 14. `TransformerFactory`: Blocking External Stylesheets and DTDs

`javax.xml.transform.TransformerFactory` can be used for identity transforms or XSLT. It has independent external access points:

- External DTDs when parsing source/stylesheet.
- `xsl:import` and `xsl:include`.
- XSLT `document()`.
- Custom `URIResolver`s.

A factory with external access blocked:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;

public final class SecureTransformers {

    public static TransformerFactory newFactory() {
        TransformerFactory factory =
                TransformerFactory.newInstance();

        try {
            factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING,
                true);
            factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

            factory.setURIResolver((href, base) -> {
                throw new TransformerException(
                    "External stylesheet/XML URI denied");
            });

            return factory;
        } catch (Exception ex) {
            throw new IllegalStateException(
                "Cannot configure secure TransformerFactory", ex);
        }
    }
}
```

Here, any exception while applying a security setting prevents **the factory from being used**. For providers that accept properties differently, follow provider-documented mechanisms and test them; never silently ignore failures.

### 14.1. Two Distinct Stages of XSLT

1. **Compile stylesheet**: `newTransformer(stylesheetSource)` can resolve `xsl:import`/`xsl:include`.
2. **Transform input**: `transform(xmlSource, result)` can trigger `document()` or parse XML input.

Apply policy **before compiling** the stylesheet. Where required, set resolvers on both the factory and the transformer per provider rules. Use a hardened XML parser for **input XML sources**; factory restrictions cannot undo an external entity already read by another resolver.

### 14.2. Identity Transforms Also Need Safe Input

```java
Transformer transformer =
        SecureTransformers.newFactory().newTransformer();

transformer.transform(
        new javax.xml.transform.dom.DOMSource(safeDocument),
        new javax.xml.transform.stream.StreamResult(writer));
```

`safeDocument` must be produced by `SecureDom.newBuilder()` or an equivalent hardened parser; `writer` is application-owned. If feeding a raw XML `StreamSource`, verify which parser the transformer/provider creates and what DTD restrictions apply.

Never accept a stylesheet URL from a client and pass it to `newTransformer(new StreamSource(url))`. An untrusted stylesheet can invoke processor-specific features beyond the scope of external access properties.

## 15. XSLT `document()`, `xsl:import`, and `xsl:include`

Example stylesheet strictly for **testing policy rejection**, not for business transforms:

```xml
<xsl:stylesheet
    version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

  <xsl:template match="/">
    <out>
      <xsl:value-of
          select="document('https://untrusted.invalid/data.xml')/data"/>
    </out>
  </xsl:template>
</xsl:stylesheet>
```

If the XSLT engine allows `document()` to fetch the URL, the XML processing boundary has been breached. Similarly:

```xml
<xsl:import href="https://untrusted.invalid/extra.xsl"/>
```

can cause the processor to download another stylesheet at compile time.

**Proper practice:**

- Stylesheets are selected by the application and shipped with the software release.
- `ACCESS_EXTERNAL_STYLESHEET=""`, `ACCESS_EXTERNAL_DTD=""`.
- `URIResolver` returns only allowlisted resources or throws an exception.
- Never allow partners to submit arbitrary XSLT for the server to execute as trusted code.
- Test separately at both **compile time** and **transform time**.

### 15.1. Restricting Protocol Alone Is Not an Allowlist

`ACCESS_EXTERNAL_STYLESHEET="https"` can still permit fetching **any HTTPS URL** reachable by the engine, not only an approved partner host. Prefer the empty string; when dependencies are needed, use a resource resolver/catalog pinned to controlled artifacts.

## 16. `SchemaFactory`: External Schema Imports Are a Separate Door

A contract-first SOAP service might encounter:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:include
      schemaLocation="https://untrusted.invalid/extra.xsd"/>
</xs:schema>
```

This example illustrates a case where **schema references outside an allowlist must be rejected**. It differs from external entities in `DOCTYPE`; thus, blocking DTDs in a DOM parser does not automatically block schema imports.

For an internal XSD **without external imports/includes**, compile safely via:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

public final class SecureSchemas {

    public static Schema compile(InputStream trustedXsd)
            throws Exception {

        SchemaFactory factory =
                SchemaFactory.newInstance(
                    XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // trustedXsd is opened by the application, never from a client-supplied URL.
        return factory.newSchema(new StreamSource(trustedXsd));
    }
}
```

`Schema` can be built at startup and reused if the implementation permits. `SchemaFactory` should not be shared or mutated concurrently unless the provider guarantees thread safety. The application is responsible for closing `trustedXsd` after compilation.

### 16.1. `Validator` Is Also a Processor

`SchemaFactory` compiles XSDs; `Validator` applies a schema to an XML instance:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;

public static void validate(
        Schema schema, Document parsedSafely)
        throws Exception {

    Validator validator = schema.newValidator();
    validator.setProperty(
        XMLConstants.ACCESS_EXTERNAL_DTD, "");
    validator.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    validator.validate(new DOMSource(parsedSafely));
}
```

Use **a fresh `Validator` per validation** or follow API lifecycle rules; `Validator` is not guaranteed thread-safe. Because XML was parsed by `SecureDom`, this step will not inadvertently read entities prior to validation.

### 16.2. Attach Resolvers to Both Factory and Validator

When using a custom `LSResourceResolver` to resolve `xs:import`/`xs:include`, configure it on `SchemaFactory` and, where appropriate, on `Validator`/`ValidatorHandler`; **a `Validator` does not automatically inherit a custom resolver set on the factory**.

When policies permit valid imports, tests must prove all dependencies resolve **offline or from an allowlist**, never falling back to the network.

## 17. Do Not Trust `xsi:schemaLocation` in SOAP Requests

A client may send:

```xml
<sh:GetShipmentStatusRequest
    xmlns:sh="urn:example:shipment:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      urn:example:shipment:v1
      https://untrusted.invalid/request-schema.xsd">
  <sh:shipmentId>SHP-1042</sh:shipmentId>
</sh:GetShipmentStatusRequest>
```

`xsi:schemaLocation` is only a **hint** for where to find a schema. There is no reason for a contract-first SOAP server to download an XSD from a sender-suggested URL when the server already owns the official v1 schema.

Proper policy:

1. The application selects the XSD by **accepted QName/version**.
2. Load the XSD from bundled resources or a catalog.
3. Reject or ignore untrusted hints per configured validator behavior.
4. Set `ACCESS_EXTERNAL_SCHEMA=""` and harden resolvers.
5. Unit/integration test that a request carrying `xsi:schemaLocation` to an external URI **makes zero outbound calls**.

Never fix import errors by allowing `https` globally across the XML stack.

## 18. Resolvers and Catalogs: Allowing Controlled Exceptions

A WSDL/XSD contract sometimes legitimately has dependencies:

```xml
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="common-v1.xsd"/>
```

The solution is not to drop protections, but to **bundle approved XSDs** and define explicit mappings.

### 18.1. Allowlist Policy

A resolver should:

- Accept only namespaces/systemIds within a **declared set**.
- Return streams from the classpath or a checksummed/versioned resource bundle.
- Never take an XML-supplied URI and call `new URL(...).openStream()`.
- Reject mismatches rather than substituting similar URLs.
- Emit safe logs distinguishing missing resources from forbidden resources.
- Close streams per API/ownership rules to prevent leaks.

### 18.2. Why Returning `null` in a Resolver Can Be Dangerous

In many JAXP resolvers, returning `null` means **"I did not resolve this; let the processor fall back to default resolution"**. If the default policy allows network/file access, it can download the URI from XML.

Therefore, for deny-by-default behavior, throw an exception or use a **strict catalog** for any identifier outside the allowlist.

### 18.3. The XML Catalog API

The JDK provides `javax.xml.catalog` to map public/system identifiers or URIs to approved resources. With `CatalogFeatures.Feature.RESOLVE` set to `strict`, unresolved identifiers fail according to catalog policy.

Safe flow:

```text
XSD/WSDL/XML references an identifier
              |
              v
CatalogResolver (strict, application-owned)
              |
        +-----+------+
        |            |
  Known identifier   Unknown identifier
        |            |
  Local trusted XSD  Reject, no network fallback
```

Note: catalog entries themselves must be protected. If a catalog mapping points to an insecure network URL, the catalog mechanism does not make that destination trustworthy. For production, prefer local artifacts and allow only reviewed references.

## 19. Distinguishing External Access Properties from Custom Resolvers

| Mechanism | What It Controls | What It Cannot Replace |
| --- | --- | --- |
| `ACCESS_EXTERNAL_DTD=""` | Processor-initiated DTD/entity fetches | Application opening URLs itself before parsing |
| `ACCESS_EXTERNAL_SCHEMA=""` | Processor-initiated XSD imports/includes/schema hints | Custom resolver fetching external URLs in code |
| `ACCESS_EXTERNAL_STYLESHEET=""` | Processor-initiated XSLT imports/includes/`document()` | Untrusted stylesheet executing extensions/custom logic |
| Deny `EntityResolver` | SAX/DOM external entities via resolver | XSLT `document()` or `SchemaFactory` imports |
| Allowlist `LSResourceResolver` | Schema resolution | Input XML parser already loading DTDs |
| Allowlist `URIResolver` | XSLT resource resolution | SOAP message factory / HTTP ingress |
| Egress firewall / container permissions | Network and filesystem | XSD schema or business validation |

**External access properties usually restrict protocols, not specific resources.** A resolver can return streams directly and alter whether the processor ever opens a URL. Thus, audit **both resolvers** and whether those three properties are set to `""`.

## 20. Source Reading Entry Points That Can Bypass Your Configuration

### 20.1. Pre-Parsed `DOMSource`

```java
Document document = unsafeBuilder.parse(input);
jaxb.unmarshal(new DOMSource(document));
```

If the first parser already read external resources, any downstream hardening on `jaxb` cannot undo it. **The parser producing the DOM** is the boundary to protect.

### 20.2. `StAXSource` With an Already-Created Reader

```java
XMLStreamReader reader =
    unsafeInputFactory.createXMLStreamReader(input);

marshaller.unmarshal(new StAXSource(reader));
```

If `unsafeInputFactory` allows DTDs/external entities, `Jaxb2Marshaller.setProcessExternalEntities(false)` has no control over this reader. Use `SecureStax.newFactory()` from the start.

### 20.3. `StreamSource` Receiving a `systemId`

```java
Source xml = new StreamSource(userSuppliedUri);
```

This overload instructs the processor to open the URI **as the primary input**. External access restrictions are not designed to protect against an application choosing an untrusted input URL directly. Pass streams from an application-verified and size-bounded source.

### 20.4. Stylesheet Fetched from a URL

```java
factory.newTransformer(
    new StreamSource(userSuppliedStylesheetUrl));
```

Even with `xsl:import` blocked, the application just selected an **untrusted stylesheet** as input. Always load reviewed stylesheets shipped with the application.

## 21. XPath and XML Object Mapping Do Not Eliminate Parser Risk

An application may run XPath over a **safely parsed** DOM, declaring explicit namespaces instead of matching only `local-name()`:

```java
import java.io.InputStream;
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;

public final class ShipmentXmlReader {
    private static final String NS = "urn:example:shipment:v1";

    public static String readId(InputStream input) throws Exception {
        Document safe = SecureDom.parse(input);
        var xpath = XPathFactory.newInstance().newXPath();

        xpath.setNamespaceContext(new NamespaceContext() {
            @Override
            public String getNamespaceURI(String prefix) {
                if (prefix == null) {
                    throw new IllegalArgumentException("Null prefix");
                }
                return "sh".equals(prefix) ? NS
                        : XMLConstants.NULL_NS_URI;
            }

            @Override
            public String getPrefix(String uri) {
                return NS.equals(uri) ? "sh" : null;
            }

            @Override
            public Iterator<String> getPrefixes(String uri) {
                String prefix = getPrefix(uri);
                return prefix == null
                    ? Collections.emptyIterator()
                    : Collections.singleton(prefix).iterator();
            }
        });

        return xpath.evaluate(
            "string(/sh:GetShipmentStatusRequest/sh:shipmentId)",
            safe);
    }
}
```

This is a minimal `NamespaceContext` serving only prefix `sh`; shared implementations should also handle special mappings such as `xml`/`xmlns` per the `NamespaceContext` contract. XPath outputs must still be validated for presence/length per XSD and business policy; an empty string must never silently pass as a valid request.

Security note: when XPath runs against an **already safely parsed `Document`**, the XPath expression itself does not need external entities. However, `XPath.evaluate(InputSource, ...)` can **parse the input internally** with a separate parser; unless you control that parser, avoid that overload for untrusted XML.

Similarly, dom4j, JDOM, or object-mapping libraries may wrap a JAXP parser; verify how parsers are created and whether the library overrides custom `EntityResolver`s.

## 22. Spring-WS XSD Validation Interceptor and Its Protection Scope

Spring-WS's `PayloadValidatingInterceptor` validates XML payloads against an XSD. Example:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

PayloadValidatingInterceptor validator =
        new PayloadValidatingInterceptor();
validator.setSchema(
        new ClassPathResource("xsd/shipment-v1.xsd"));
validator.setValidateRequest(true);
validator.setValidateResponse(true);
```

This is a **configuration snippet**; the interceptor must also be registered in Spring-WS's interceptor chain. Having a bean or class alone does not prove the validator actually executes.

### 22.1. Contract Validation Differs from External Resource Controls

- **XSD validation** checks QNames, `xs:sequence` order, `xs:decimal` types, cardinality, and facets.
- **External resource controls** forbid parsers/validators from reading DTDs, XSDs, or stylesheets from unauthorized external sources.
- **Business validation** checks cross-field rules and state.
- **WS-Security** checks signatures, tokens, certificates, and timestamps.

A request can be **XSD-valid yet dangerous to parse** if entity resolution is open. Conversely, rejecting XML containing a DOCTYPE is correct policy even if its Body satisfies the XSD.

### 22.2. Schema Dependencies in Spring-WS

If `shipment-v1.xsd` uses imports/includes, ensure they resolve through approved resources. Verify the actual security behavior of the schema compilation path in your Spring-WS/Spring XML version rather than assuming `setSchema(ClassPathResource)` prevents all dependencies from reaching the network.

## 23. SOAP Client XML Inputs Must Also Be Treated as Untrusted

When an application acts as a Spring-WS **SOAP client**, a partner or intermediary may return unsafe XML:

```text
WebServiceTemplate.sendSourceAndReceiveToResult(...)
                 |
                 v
SOAP response received
                 |
                 v
SOAP message factory parser
                 |
                 v
Result/SourceExtractor/Unmarshaller
                 |
                 v
Application gateway result
```

Harden all of the following:

- The SOAP response message factory parser.
- Any XML processor reading `Source` inside a `SourceExtractor<T>`.
- `TransformerFactory` if identity transforms or XSLT run on responses.
- JAXB `Unmarshaller` and schema compilation when unmarshalling JAXB responses.
- MIME/XOP attachment parsers when MTOM is used.

If the client receives a SOAP Fault, do not force Fault XML into a JAXB business response object; Fault handling and XML parser hardening are separate responsibilities.

### 23.1. HTTPS Does Not Fix XXE

TLS authenticates the channel/peer and protects bytes in transit per configuration; it does not guarantee partner XML lacks malicious DTDs or XSLT references. Even an mTLS-authenticated partner can send dangerous XML due to a bug or compromised account.

## 24. Handling XML Signed with WS-Security

WS-Security/XML Signature relies on URI references, XML canonicalization, and multiple SOAP Header elements. References are typically same-document (`#id`) or attachment-specific when allowed by profile. This is a **separate URI resolution subsystem** requiring policy checks.

### 24.1. Do Not Confuse Two Types of Resolvers

- **JAXP `EntityResolver`/`URIResolver`**: serves XML parsing, XSLT, or schemas.
- **XML Signature reference dereferencer**: resolves signed data for signing/verification.

Setting `ACCESS_EXTERNAL_DTD=""` does not automatically force every XML Signature library to reject external URI references. With WSS4J/WS-Security, check what is signed, how references are resolved, block remote dereferencing, verify replay/timestamps, and check certificate trust.

### 24.2. Do Not Parse and Then Consume a Different Body Copy

An XML Signature Wrapping attack exploits differences between the **signature-verified element** and the **element processed by the application**. External-entity hardening alone does not stop wrapping.

The system must process the exact element verified under the WS-Security profile, reject duplicate IDs/ambiguous references, and avoid re-serializing or mutating the DOM in ways that break signatures or introduce ambiguity.

### 24.3. Signed XML Does Not Permit Parsers to Fetch DTDs

A message with a valid XML signature is not a license for the parser to download `DOCTYPE` or XSLT resources from the internet. Parser/security/validation ordering must avoid unauthorized I/O right from initial message reading.

## 25. XML Resource Limits: Blocking XXE Does Not Block All DoS

A SOAP message with zero external entities can still exhaust resources:

| Risk | Mitigation |
| --- | --- |
| Extremely large XML request | Bound HTTP body at gateway/container before parsing |
| Excessive elements/attributes | Limit node/attribute counts and depth |
| Deeply nested XML | Parser/application depth limits |
| Internal entity expansion | Reject DOCTYPE and enforce parser processing limits |
| Abnormally long XML names | XML name length limits where supported by provider |
| `xs:base64Binary` carrying huge files | Bound decoded bytes, MIME/MTOM quotas |
| Overly complex XSD regex/facets | Audit schemas and limit processing |
| Looping/huge XSLT transforms | Use only trusted stylesheets with time/resource budgets |
| High-concurrency SOAP floods | Rate limiting, bounded concurrency, backpressure |

### 25.1. The JDK Has Processing Limit Properties

JDK XML processors provide limits such as:

- `jdk.xml.entityExpansionLimit`.
- `jdk.xml.totalEntitySizeLimit`.
- `jdk.xml.maxElementDepth`.
- `jdk.xml.maxXMLNameLimit`.

Exact names and behavior must be checked against your **JDK/provider**. They can be set via JAXP config, system properties, or implementation APIs. Never set `0` or arbitrary unlimited values if doing so disables limits; choose thresholds appropriate for real WSDL/XSD payloads.

### 25.2. Layered Hardening

```mermaid
flowchart TD
    A[HTTP request] --> B[Gateway byte/quota limits]
    B --> C[SOAP factory DTD/entity limits]
    C --> D[Schema/Transformer no external URI]
    D --> E[Unmarshal + domain limits]
    E --> F[Transaction / persistence quotas]
```

An XSD `maxLength` cannot protect the heap if the SOAP parser already buffered an oversized request before the validator ever ran.

## 26. Fail Closed and Exception Management

Suppose a provider does not support:

```java
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
```

Incorrect example:

```java
try {
    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD, "");
} catch (Exception ignored) {
    // Continuing to parse as usual -> dangerous.
}
```

The right approach treats this as a **security configuration failure**:

```java
try {
    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD, "");
} catch (IllegalArgumentException ex) {
    throw new IllegalStateException(
        "XML provider does not support required protection", ex);
}
```

For factories throwing checked exceptions (`ParserConfigurationException`, `SAXNotRecognizedException`, `TransformerConfigurationException`, `SAXException`, etc.), handle per exact API or propagate to fail startup.

**Never retry the same XML with a less secure parser** just because the first one rejected it. That is a security downgrade.

### 26.1. Separate Configuration Errors from Data Errors

- Security setting unsupported at startup: **deployment/configuration failure**.
- Request contains forbidden DOCTYPE: **contract/security input rejection**.
- Internal XSD missing an approved local import: **build/deployment artifact failure**.
- Client sends bogus `xsi:schemaLocation`: never fetch it; ignore or reject per policy.
- Parser exhausts CPU/heap on large XML: **resource control failure**, requiring rate limits and observability.

Never expose stack traces, internal file paths, environment secrets, or sensitive XML content in public SOAP Faults.

## 27. Testing DOM Rejection of External Entities

A JUnit 5 unit test can verify DOCTYPE rejection without touching the internet:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.StringReader;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

class SecureDomTest {

    @Test
    void rejectsDoctypeBeforeEntityResolution() throws Exception {
        String xml = """
            <?xml version="1.0"?>
            <!DOCTYPE status [
              <!ENTITY external SYSTEM
                "https://untrusted.invalid/fixture.txt">
            ]>
            <status>&external;</status>
            """;

        AtomicInteger resolverCalls = new AtomicInteger();
        var builder = SecureDom.newBuilder();

        builder.setEntityResolver((publicId, systemId) -> {
            resolverCalls.incrementAndGet();
            throw new SAXException("Must not resolve");
        });

        assertThrows(
            SAXException.class,
            () -> builder.parse(new InputSource(
                    new StringReader(xml))));

        assertEquals(0, resolverCalls.get());
    }
}
```

The test uses `untrusted.invalid` purely as a placeholder URI; with `disallow-doctype-decl=true`, the parser must reject DOCTYPE before attempting resolution. Zero network requests are made in this test. For other providers, verify actual behavior in CI before claiming coverage.

### 27.1. Valid Payloads Must Still Pass

```xml
<sh:GetShipmentStatusRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:shipmentId>SHP-1042</sh:shipmentId>
</sh:GetShipmentStatusRequest>
```

A properly hardened parser still reads valid XML free of DTDs, XInclude, or external references. The goal is not to "reject all XML", but to **prevent XML data from driving unintended I/O**.

## 28. Testing Schema Imports and XSLT Network Denial

### 28.1. `SchemaFactory` Must Not Fetch Remote Includes

Use an XSD fixture intentionally containing:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:include
      schemaLocation="https://untrusted.invalid/extra.xsd"/>
</xs:schema>
```

Pass it to `SecureSchemas.compile(...)`. The test expects a schema resolution/compilation error **without contacting the internet**. If using an internal mock HTTP server for testing, count requests and assert 0.

### 28.2. XSLT `document()` Must Be Blocked

Use the stylesheet from Section 15, compile with `SecureTransformers.newFactory()`, and transform a safely parsed DOM input. Expect `TransformerException` (or provider equivalent) and zero outbound requests.

### 28.3. Test Initial Inputs Separately from Auxiliary References

Another test passes an unauthorized URL to `StreamSource(systemId)`. Never rely solely on `ACCESS_EXTERNAL_*`; check **application destination allowlists** before constructing `Source`. Best practice is for APIs to accept bytes/streams that already crossed a controlled boundary rather than arbitrary URLs.

### 28.4. Simulate Locally, Never Access Sensitive Resources

You do not need to read real host files or call metadata services to verify XXE protections. Use a local temporary file containing a harmless marker string or an **isolated** local test HTTP server fixture, and assert zero retrieval. Tests must also keep raw secrets out of logs.

## 29. Security Test Matrix by Processor

| Test Case | Processor / Checkpoint | Expected Result |
| --- | --- | --- |
| Valid SOAP Body XML | SOAP factory + JAXB | Parses and validates schema normally |
| DOCTYPE with internal entity | DOM/SAX/SOAP parser | Rejected per policy |
| External general entity | DOM/SAX | Does not open file/URL |
| External parameter entity | DTD parser | Does not fetch resource |
| XInclude | DOM parser | Does not include file/URL |
| StAX with DTD | `XMLInputFactory` | DTD forbidden/rejected per provider |
| `DOMSource` parsed by unsafe parser | Code review / integration | Never enters production pipeline |
| JAXB unmarshal with hardened StAX | JAXB/OXM | Zero external reads; valid XML still parses |
| Remote XSD import | `SchemaFactory` | Rejected, zero outbound network |
| Remote `xsi:schemaLocation` | `Validator` | Not fetched |
| Local XSD import via catalog | Catalog + validator | Resolves approved resource accurately |
| Catalog missing mapping | Resolver | Fails closed, no fallback |
| Remote XSLT `xsl:include` | `TransformerFactory` | Rejected at compile time |
| Remote XSLT `document()` | `Transformer` | Rejected at transform time |
| Arbitrary initial `StreamSource(URL)` | Application input policy | Rejects caller URI before parsing |
| Deep/oversized XML | Gateway + parser | Bounded early, heap not exhausted |
| Partner SOAP response with DTD | SOAP client | Rejected before business processing |
| Signed SOAP with bad XML reference | WSS4J security | Rejected per signature policy |
| Security feature unsupported | Startup/config | Fails closed, no downgrade |

Tests must exercise the **actual production path**: the same SOAP message factory, marshaller, validator, transformer, and JDK provider used in deployment—not just an isolated utility unused at runtime.

## 30. From Parser Errors to SOAP Faults: Classifying by Layer

An XML security rejection can occur **before Spring-WS constructs a valid SOAP message**. Therefore, never promise every failure yields a SOAP XML Fault.

| Scenario | Where Does Failure Belong? | Possible SOAP Fault? |
| --- | --- | --- |
| Malformed XML | XML parser / message factory | Depends on pipeline |
| Forbidden DOCTYPE rejected at parse | XML security / parser | Depends on SOAP stack |
| Payload mismatches XSD | Schema validation interceptor | Usually maps to Client/Sender Fault |
| Internal XSD broken at startup | Configuration/deployment | Not a client Fault |
| Shipped XSLT stylesheet contains forbidden import | Configuration/transform | Can become safe server error |
| Client HTTP request exceeds gateway size limit | Reverse proxy/container | Typically HTTP 413, no SOAP Envelope |
| Invalid XML Signature/timestamp | WS-Security interceptor | Security Fault or rejection per policy |
| TLS handshake failure | TLS transport | No SOAP Fault |
| Domain error after parser/validation | Application service | Typed business Fault or response per WSDL |

In SOAP 1.1, Faults typically use `Client` or `Server`; in SOAP 1.2, `Sender` or `Receiver`, though exact mapping depends on failure type and binding. Never return stack traces or internal file paths in `faultstring`/`Reason`.

### 30.1. Logging and Monitoring

Log:

```text
operation=GetShipmentStatus
contractVersion=v1
xmlSecurityEvent=DOCTYPE_REJECTED
processor=SOAP_PARSER
correlationId=CORR-1042
result=REJECTED
```

Never log full payloads containing credentials, attachments, private data, or tokens. Metrics should use stable low-cardinality labels like `processor`, `reason`, and `contractVersion`, avoiding raw URIs, DTD text, or correlation IDs as labels.

## 31. Structuring Code So Nobody Creates Unprotected Parsers

A large Spring-WS project may read XML in several places:

```text
src/main/java/.../soap/
  config/
    SoapMessageFactoryConfig
    XmlProcessingSecurityConfig
    SoapValidationConfig
  adapter/
    ShipmentEndpoint
    ShipmentSoapClient
    ShipmentXmlDecoder
  security/
    WsSecurityConfiguration
    XmlResolverPolicy
  application/
    ShipmentUseCase
  domain/
    Shipment
```

The structure is illustrative. What matters is that **every XML parsing boundary** uses reviewed configurations.

### 31.1. Centralize Factories in Tested Utilities

As with `SecureDom`, `SecureSax`, `SecureStax`, `SecureSchemas`, and `SecureTransformers` above:

- Factory method names clearly express intent.
- The "reject DOCTYPE/external resources" policy lives in one place.
- Magic URIs are not scattered and duplicated.
- Tests prove each factory rejects malicious payloads.
- Code review audits all calls to `newDocumentBuilder`, `newSAXParser`, `createXMLStreamReader`, `newTransformer`, and `newSchema`.

However, having utilities **does not guarantee** internal parsers in SAAJ/HTTP/third-party libraries use them. Keep integration tests on the real message path.

### 31.2. Platform-Level Protections

Network egress limits, filesystem permissions, read-only container mounts, secret scoping, and resource quotas reduce blast radius if a parser/library has a flaw. Still, never treat a firewall as an excuse to enable external entity resolution.

## 32. Anti-Patterns That Slip Past Code Review

### 32.1. "Modern Spring/Java Is Automatically Safe"

Newer JDKs and frameworks ship better defaults, yet providers, user configurations, and `Source` types vary. Never skip tests simply because of a version upgrade.

**Fix:** configure explicitly, check the actual provider, and test zero network/file access.

### 32.2. Calling Only `setExpandEntityReferences(false)`

This changes how DOM represents entity nodes, **without guaranteeing** external references are never fetched.

**Fix:** reject DOCTYPE and deny external resources.

### 32.3. Disabling DTDs While Leaving XSLT `document()` Open

Transformers can fetch URLs independently, without any DTD.

**Fix:** `ACCESS_EXTERNAL_STYLESHEET=""` plus an allowlisted/rejecting `URIResolver`.

### 32.4. Configuring JAXB Only While Passing an Unsafe `DOMSource`

JAXB receives an already-parsed document; external file/network I/O may already have occurred.

**Fix:** harden the producer parser or supply a hardened StAX/SAX source.

### 32.5. Allowing All HTTPS Imports

`ACCESS_EXTERNAL_SCHEMA="https"` places no restriction on hostnames.

**Fix:** strict catalog + approved local schemas.

### 32.6. Resolver Returning `null` on Missing Mappings

The parser may fall back to default external resolution.

**Fix:** throw an error or use a strict catalog; never fall back to network.

### 32.7. Swallowing Exceptions When Setting Security Flags

If an XML provider does not support a property, code silently runs insecurely.

**Fix:** fail closed at startup or before processing requests.

### 32.8. Treating XSD Validation as XXE Protection

Schema validation checks the contract, whereas entity resolution and schema imports have separate controls.

**Fix:** harden both the parser and the schema loader.

### 32.9. Securing SOAP Inbound Only, Forgetting SOAP Client Responses

Partner responses are also untrusted XML.

**Fix:** enforce a unified policy across inbound/outbound processing and SOAP Fault paths.

### 32.10. Enabling Resource Resolution Globally for One Legacy Message

A single special business case ends up granting file/network read capabilities to every processor.

**Fix:** isolate the legacy flow, minimize allowlists, bound inputs, and plan a migration.

## 33. Hands-On Exercises

### Exercise 1 — Identify Every External Resolution Path

Given a Spring-WS flow: HTTP SOAP request → SAAJ → JAXB → XSD → XSLT → persistence. Diagram every point where DTD, XInclude, XSD include, XSLT `document()`, and custom resolvers can read external resources. Note which layers are not automatically constrained by JAXB flags.

### Exercise 2 — `SecureDom` and `SecureSax`

Use the two factories from Sections 7–8 to parse valid XML and an external entity fixture. Prove both reject DOCTYPE, never invoke the resolver, and still read normal SOAP request payloads without DTDs.

### Exercise 3 — StAX + JAXB

Create a test JAXB class and unmarshal it from the hardened `XMLStreamReader` in Section 9. Compare with `Unmarshaller.unmarshal(InputStream)` and explain why provider behavior/defaults must be verified. Never disable security flags just to pass tests.

### Exercise 4 — Where Does `DOMSource` Come From?

In a `Jaxb2Marshaller.unmarshal(DOMSource)` flow, intentionally construct the DOM using an insecurely configured parser **in a sandbox test**, then replace it with `SecureDom`. Identify when external resolution occurs and why JAXB flags cannot undo parsing already performed.

### Exercise 5 — Offline XSD Catalog

Create a primary XSD importing `common-v1.xsd`. Use a catalog/resolver mapping the published identifier to the local classpath and rejecting other URLs. Test both valid and missing mappings with zero outbound network traffic.

### Exercise 6 — XSLT `URIResolver`

Create a stylesheet calling `document('https://untrusted.invalid/data.xml')`. Configure `SecureTransformers` and verify transformation is rejected. Next test remote `xsl:include` and confirm failure at compile time.

### Exercise 7 — SOAP Message Integration

Build a Spring-WS endpoint with XSD validation. Send a valid SOAP Envelope and an Envelope containing a DOCTYPE. Verify the endpoint/use case runs only for valid messages, and verify the response/Fault or HTTP rejection matches the actual message factory behavior.

### Exercise 8 — Security and Performance

Construct deeply nested XML, XML with many attributes, and a large `xs:base64Binary` payload within sandbox bounds. Configure byte/element/depth limits, measure heap/CPU, and verify early rejection without resource exhaustion. Never use production files/secrets as test data.

## 34. Pre-Release Checklist

- [ ] Inventoried every place parsing/transforming/validating XML on server and client.
- [ ] Checked SOAP message factory, JAXB/OXM, XML parsers, XSD loaders, and XSLT engines on actual provider versions.
- [ ] Rejected `DOCTYPE` in SOAP XML when the contract does not require DTDs.
- [ ] Enabled namespace awareness, FSP, and appropriate external access restrictions on DOM/SAX.
- [ ] Disabled DOM `XIncludeAware=false`; avoided treating `setExpandEntityReferences(false)` as the sole defense.
- [ ] Used hardened `XMLReader` for SAX and avoided accidentally overriding rejecting resolvers.
- [ ] Disabled `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES` on StAX, with a throwing resolver policy.
- [ ] Kept `Jaxb2Marshaller` `supportDtd=false` and `processExternalEntities=false` when unneeded.
- [ ] Avoided assuming JAXB flags fix pre-parsed `DOMSource`/`StAXSource`.
- [ ] Avoided passing untrusted URLs as `StreamSource(systemId)` or initial parser inputs.
- [ ] Configured `TransformerFactory` with `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_STYLESHEET=""`, and approved stylesheets.
- [ ] Configured `URIResolver` to handle `document()`/`xsl:include`/`xsl:import` via allowlists without fallback.
- [ ] Configured `SchemaFactory`/`Validator` with `ACCESS_EXTERNAL_SCHEMA=""` and `ACCESS_EXTERNAL_DTD=""`.
- [ ] Prevented sender `xsi:schemaLocation` from dictating where the server loads XSDs.
- [ ] Enforced strict catalogs/resolvers returning only approved resources for legitimate schema imports.
- [ ] Ensured resolvers never return `null` into unintended default resolution.
- [ ] Configured processors to fail closed at startup or request handling when mandatory security flags are unsupported.
- [ ] Bounded HTTP bodies, MIME attachments, XML depth, entity expansion, memory/time, and concurrency.
- [ ] Hardened client XML response parsing identically to server inbound XML.
- [ ] Kept XSD validation, WS-Security, authorization, and parser hardening clearly separated.
- [ ] Enforced policy on XML Signature references and attachment dereferencing without arbitrary remote URIs.
- [ ] Covered DOM/SAX/StAX/JAXB/XSD/XSLT, SOAP pipelines, and zero-outbound-network assertions in tests.
- [ ] Prevented XML security errors from leaking stack traces, local paths, tokens, or private keys.
- [ ] Put egress/file-permission restrictions, alerting, and an XML security incident runbook in place.
- [ ] Verified interoperability with Java/.NET SOAP clients or partners against real XSD/WSDL contracts.

## 35. Reference Documentation

- [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): hardening patterns for DOM, SAX, StAX, TransformerFactory, SchemaFactory, JAXB, and fail-closed rules.
- [Oracle — JAXP Security Guide](https://docs.oracle.com/en/java/javase/24/security/java-api-xml-processing-jaxp-security-guide.html): `ACCESS_EXTERNAL_*`, FSP, processing limits, resolvers, and catalogs.
- [Spring Framework — Jaxb2Marshaller Javadoc](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html): `setSupportDtd` and `setProcessExternalEntities`, and applicability across `Source` types.
- [Java SE — DocumentBuilderFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): DOM parser factories.
- [Java SE — XMLInputFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX DTD/external-entity properties.
- [Java SE — TransformerFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/transform/TransformerFactory.html): XSLT/`URIResolver` and factory configuration.
- [Java SE — SchemaFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): external schema resource controls.
- [Java SE — XML Catalog API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/catalog/package-summary.html): offline/strict catalog resolution.
- [Spring Web Services — Reference](https://docs.spring.io/spring-ws/reference/): SOAP message factories, payload validation, endpoints, and `WebServiceTemplate`.
- [W3C — XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/): XSD imports/includes and schema processing semantics.
- [W3C — XSL Transformations 1.0](https://www.w3.org/TR/xslt-10/): `document()`, `xsl:import`, and `xsl:include`.

Examples use Java/JAXP in modern JDKs and Jakarta JAXB matching Spring Framework 6.x. Verify your **actual JDK, SOAP message factory (SAAJ/other), JAXB provider, XML parser, Transformer provider, and Spring-WS version** before deploying to production. Unsupported security settings must never be silently ignored.

## 36. Summary

**Preventing external resource resolution is the responsibility of the entire XML processing pipeline, not a single flag in JAXB.** For contract-first SOAP, reject `DOCTYPE`, disable external entities and XInclude at parsers, set `ACCESS_EXTERNAL_DTD=""`/`ACCESS_EXTERNAL_SCHEMA=""`/`ACCESS_EXTERNAL_STYLESHEET=""` on the corresponding processors, and allow XSD/XSLT dependencies only through reviewed offline resolvers/catalogs.

Keep in mind that **`DOMSource` and `StAXSource` may be produced by another parser before reaching `Jaxb2Marshaller`**; hardening JAXB afterward cannot undo external I/O that already happened. `TransformerFactory` exposes `document()` and stylesheet imports, while `SchemaFactory` exposes schema imports—both independent of DTD parsing. Whenever a required security setting cannot be enforced, **fail closed**.

Only when parser hardening is combined with resource limits, SOAP message factory checks, XSD validation, WS-Security, certificate trust, authorization, and tests proving zero unintended file/network access is a **SPRING_WEB_SERVICES** integration truly safe and resilient when consuming external XML.

# Testing That Parsers Reject Dangerous Input Without Leaking System Internals

## 1. Scenario: A SOAP Request Looks Like Valid XML Yet Contains Dangerous Directives

An organization uses **Spring Web Services (Spring-WS)** to build a contract-first SOAP service. An XSD defines `SubmitPaymentRequest`, and JAXB generates Java types for the endpoint to process. The application uses `MessageDispatcherServlet`, a message factory, interceptors, a JAXB unmarshaller, mappers, and an application service. Even when the SOAP sender is authenticated via mTLS or WS-Security, **external XML remains untrusted data**.

A partner or attacker sends a SOAP Envelope containing a DTD/entity declaration trying to force the parser to:

- Read a server file and inject its contents into the XML tree.
- Send an HTTP request to a loopback address, metadata service, or internal network.
- Expand nested entity chains causing abnormal CPU/heap spikes.
- Load external schemas, stylesheets, or resources via `xsi:schemaLocation`, `xs:import`, `xsl:import`, or `document()` during XML processing.
- Construct giant, deeply nested, or attribute-heavy XML to exhaust server resources.

The system may block the request before `@Endpoint`; however, **blocking the request is not enough** if the SOAP Fault, HTTP response, or logs inadvertently leak internal filenames, file contents, paths, stack traces, or server addresses.

This lesson is **"Testing That Parsers Reject Dangerous Input Without Leaking System Internals"**, part of the **XML Processing Security** chapter in module **SPRING_WEB_SERVICES**. The module covers contract-first SOAP services with XSD/WSDL, JAXB, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

**Learning objective:** design a test suite proving *both conditions* simultaneously:

1. **Fail closed:** the parser rejects or disables dangerous XML behaviors, accesses no external resources, and never proceeds to business execution.
2. **No leakage:** observable responses, Faults, and logs contain no canaries, server contents, internal paths, OS details, secrets, or configuration internals.

This is a lesson on **defense and verifying defenses**, not exploiting systems. All file-read and network examples use **synthetic fixtures, temp files, and loopback listeners inside isolated test environments**; never use sensitive paths or real endpoints.

## 2. Two Security Invariants That Must Be Tested Together

A test must never stop at:

```java
assertThrows(Exception.class, () -> parse(untrustedXml));
```

Because:

- The exception might occur **after the parser already read an internal file** or called an HTTP URL.
- The failure might occur inside a business service rather than the XML processing layer.
- The exception message itself might embed part of the read data.
- A SOAP Fault resolver might return `e.getMessage()` or a stack trace to the client.
- Centralized logs might capture raw XML or exception contexts containing a canary.

### 2.1. Minimum Set of Evidence

| What Must Be Proven | Observation / Assertion |
|---|---|
| Dangerous request fails | Parser returns a valid error or rejects per security policy |
| Zero external resource access | Zero hits to the loopback HTTP listener; canary file unread |
| Zero side effects | Application service/repository never called; no DB/file writes |
| Safe responses | HTTP response / SOAP Fault contains no canary, system path, internal URL, or stack trace |
| Safe logs | Public/centralized logs contain no raw payload or secrets; only sanitized metadata |
| Valid requests still work | DTD-free valid XML processes cleanly |
| Configuration never silently weakens | Parsers/providers rejecting mandatory security properties fail configuration rather than silently falling back |

**Key mindset:** a `parse failure` is a **signal**, not complete proof of XXE/SSRF protection. Good negative tests verify **external effects and every observable output channel**.

### 2.2. Data-Flow Diagram

```mermaid
flowchart TD
    A["Untrusted SOAP/XML bytes"] --> B["HTTP/SOAP message factory"]
    B --> C["XML parser: DOM / SAX / StAX"]
    C --> D["XSD validator, JAXB, XSLT"]
    D --> E["Spring-WS interceptor/endpoint"]
    E --> F["Application service / DB"]
    B --> G["Error conversion / SOAP Fault / HTTP response"]
    C --> G
    D --> G
    E --> G
    B --> H["Logs / metrics / tracing"]
    C --> H
    D --> H
    G --> I["External caller"]
    H --> J["Observability access"]
```

The goal is seeing **multiple parsers and multiple leak channels**: testing a standalone `DocumentBuilder` does not prove Spring-WS's message factory or XSLT provider is safe. Likewise, a generic SOAP Fault can still hide leaks in access logs, debug logs, exception resolvers, or parser callbacks.

## 3. Threat Model: Which Resources Can XML Control?

### 3.1. XXE and DTDs

**XML External Entity (XXE)** occurs when a parser permits an XML entity to reference an external resource and resolves it. External targets can be `file:` or `http(s):` depending on provider and configuration. DTDs can also hold nested entities causing **entity expansion denial of service**.

Defensive test fixture:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE order [
  <!ENTITY demo SYSTEM "file:///test-only/fixture-canary.txt">
]>
<order>&demo;</order>
```

That path is a **symbolic placeholder for a test file**, not a production path. Real tests create a file in `@TempDir` and interpolate its temporary URI into the XML. The goal is confirming **the parser never opens the file**, not reading actual server data.

### 3.2. SSRF via External Entities or Resource Resolution

An XML parser allowing external fetches can be forced to send requests to a URL:

```xml
<!DOCTYPE order [
  <!ENTITY remote SYSTEM "http://127.0.0.1:18080/test-only-canary">
]>
<order>&remote;</order>
```

The loopback address here is strictly for isolated tests. Spin up a test-owned local HTTP server, track hits, and assert **hit count = 0**. Never probe real metadata services, real intranets, or public URLs to test failures.

### 3.3. Entity Expansion and Resource Exhaustion

Even without external entities, an internal DTD can define chained entities referencing one another:

```xml
<!DOCTYPE r [
  <!ENTITY a "ABCD">
  <!ENTITY b "&a;&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;&b;">
]>
<r>&c;</r>
```

This is a **small, bounded** fixture to test DTD rejection. You do not need millions of expansion levels to verify security; massive payloads can crash **CI or shared test environments** with out-of-memory failures.

### 3.4. Paths Beyond DTD

| Entry Vector | Mechanism | Risk |
|---|---|---|
| `xsi:schemaLocation` | A schema validator may consult the location hint | Accessing untrusted URLs/schemas if resolver permits |
| `xs:import`, `xs:include` | `SchemaFactory` fetching XSD dependencies | SSRF/file reads via uncontrolled schemas |
| `xsl:import`, `xsl:include` | `TransformerFactory` fetching other stylesheets | Referencing external files/URLs |
| XSLT `document()` | Stylesheet loading external XML during processing | SSRF and resource disclosure |
| XInclude | DOM parser resolving `xi:include` | Injecting external file/URL content |
| External parameter entities | DTD fetching and expanding declarations | XXE/DoS outside general entities |
| Deep/wide XML | Parser traversing huge trees and allocating memory | CPU/heap/stack exhaustion |
| Malformed XML | Parser errors embedding line/column/context | Faults or logs leaking input snippets |

Not every processor evaluates all of these. For example, a parser **with XInclude disabled** ignores `xi:include`, and `xsi:schemaLocation` does not force every validator to fetch URLs. What matters is checking **whether the specific provider and code path can reach external sources**.

## 4. Baseline Parser Policy: Reject DTDs, Block External Access, Fail Closed

A solid defensive baseline for SOAP services **not requiring DTDs** is:

1. **Disallow DOCTYPE** at applicable parsers.
2. Disable external general entities and external parameter entities.
3. Disable loading external DTDs.
4. Disable XInclude when unused.
5. Restrict external DTD/Schema/Stylesheet access on JAXP factories.
6. Enable secure processing where supported, **without treating it as the sole control**.
7. Enforce resource limits at HTTP ingress and XML processing.
8. If a provider does not support a **mandatory** setting, fail application startup or reject processing rather than running insecurely.

### 4.1. Crucial Caveat About Providers

JAXP is an API; flag support varies by JDK, parser provider, and version. Feature URIs such as:

```text
http://apache.org/xml/features/disallow-doctype-decl
http://xml.org/sax/features/external-general-entities
http://xml.org/sax/features/external-parameter-entities
http://apache.org/xml/features/nonvalidating/load-external-dtd
```

depend on the implementation. **Never catch `ParserConfigurationException` and ignore it, as the parser may then run in an unsafe state.** Even when flags succeed, run negative tests on the **actual production runtime**.

## 5. Building a Testable Defensive DOM Parser

Applications reading XML directly via DOM should centralize parser setup in **one shared factory** rather than scattering `DocumentBuilderFactory.newInstance()` across the codebase.

### 5.1. Defensive Factory

```java
package com.example.soap.security;

import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.xml.sax.SAXException;

public final class SecureDomFactory {
    private SecureDomFactory() {
    }

    public static DocumentBuilder newBuilder()
            throws ParserConfigurationException {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Reject all DOCTYPEs, including internal DTDs.
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);

        // Defense in depth if provider handles entities differently.
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        factory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            // If execution ever reaches the resolver, block external resources.
            throw new SAXException("External XML resource forbidden");
        });
        return builder;
    }
}
```

**Usage:**

```java
import java.io.InputStream;
import org.w3c.dom.Document;

public Document parseDocument(InputStream xml) throws Exception {
    return SecureDomFactory.newBuilder().parse(xml);
}
```

Design notes:

- `setNamespaceAware(true)` ensures SOAP/XML QNames match namespaces accurately.
- `setValidating(false)` is not a standalone security control; schema validation is layered separately via a `SchemaFactory` with external access disabled.
- `setXIncludeAware(false)` prevents XInclude processing on this DOM path where supported.
- `setExpandEntityReferences(false)` is only defense in depth; it does **not** replace `disallow-doctype-decl`.
- `ACCESS_EXTERNAL_DTD/SCHEMA = ""` forbids external protocols per JAXP policy.
- `EntityResolver` rejects every resolution attempt without opening files or network sockets.
- Instantiate `DocumentBuilder` per call; never share mutable `DocumentBuilder`s across threads.

If a provider throws when setting features/attributes or lacks XInclude support, **fail closed** or pick a compliant provider; never downgrade a config failure into a warning log and keep parsing.

### 5.2. When Might Rejecting DOCTYPE Not Fit?

A legacy system with valid DTDs might require internal entities. When truly mandatory, design a distinct policy: allow internal subsets **under strict bounds**, disable external resolution, cap entity expansion, and test against the real provider.

For normal contract-first SOAP services using XSD/JAXB, **disallowing DTDs** is a simpler, easier-to-prove, safer baseline. Never open DTDs simply because one client sends non-compliant XML.

## 6. JUnit 5: Proving the Parser Rejects File XXE Without Reading the Canary

Tests use `@TempDir` to write a temporary file holding **synthetic** data. This safely verifies "no internal file reads" without touching real environment configs.

### 6.1. Canary File Fixture

```java
package com.example.soap.security;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.xml.sax.SAXException;

class SecureDomFactoryTest {
    private static final String CANARY =
            "TEST_ONLY_CANARY_DO_NOT_EXPOSE_7C91";

    @TempDir
    Path tempDir;

    @Test
    void rejectsExternalFileEntityWithoutExposingCanary()
            throws Exception {
        Path fixture = tempDir.resolve("canary.xml.txt");
        Files.writeString(fixture, CANARY);

        String xml = """
            <?xml version="1.0"?>
            <!DOCTYPE root [
              <!ENTITY secret SYSTEM "%s">
            ]>
            <root>&secret;</root>
            """.formatted(fixture.toUri());

        SAXException error = assertThrows(
                SAXException.class,
                () -> SecureDomFactory.newBuilder().parse(
                        new org.xml.sax.InputSource(
                                new java.io.StringReader(xml))));

        // Additional check; NEVER rely solely on exception text.
        assertTrue(error.getClass().getSimpleName().contains("Exception"));
    }
}
```

This test shows **DOCTYPE was rejected** and no `Document` was returned. However, it **does not directly observe whether the file was accessed**: an unchanged file on disk does not prove zero reads. That is why you pair it with an **`EntityResolver` spy**, HTTP listener canary, or sandbox/OS instrumentation when strict proof is required.

### 6.2. What Should Tests Never Do?

Never write:

```java
// Wrong test objective:
assertTrue(error.getMessage().contains(CANARY));
```

That asserts **the canary appeared in the error**, violating the no-leakage invariant. Nor should you print raw exceptions to CI consoles before asserting absence from HTTP responses; CI logs are themselves a leakage surface.

Instead, use dedicated test markers and verify:

- The parser rejects the input.
- The application boundary maps the error to a safe **generic error code**.
- Observable SOAP Faults and logs **contain no marker, file path, or internal URI**.
- Zero application service calls occur after parser rejection.

## 7. SAX Parsers: Ensuring Handlers Never See External Entity Data

SAX processes XML as events and may be used by large-XML code, JAXP `SAXSource`, or libraries behind JAXB. Configure **`SAXParserFactory`/`XMLReader`** explicitly wherever SAX is used.

### 7.1. Defensive SAX Setup

```java
package com.example.soap.security;

import javax.xml.XMLConstants;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;

public final class SecureSaxFactory {
    private SecureSaxFactory() {
    }

    public static XMLReader newReader()
            throws ParserConfigurationException, SAXException {

        SAXParserFactory factory = SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);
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
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader = factory.newSAXParser().getXMLReader();
        reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External XML resource forbidden");
        });
        return reader;
    }
}
```

Providers can reject a property on `XMLReader` even after `SAXParserFactory` accepts its features. When blocking external access is mandatory, `SAXNotRecognizedException` or `SAXNotSupportedException` must **fail configuration intentionally**, never be swallowed.

### 7.2. Testing SAX with a `ContentHandler` Spy

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.StringReader;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

@Test
void saxRejectsDtdBeforeBusinessEvents() throws Exception {
    String xml = """
        <!DOCTYPE r [<!ENTITY e "test">]>
        <r>&e;</r>
        """;

    AtomicInteger businessElements = new AtomicInteger();
    var reader = SecureSaxFactory.newReader();
    reader.setContentHandler(new DefaultHandler() {
        @Override
        public void startElement(
                String uri, String localName,
                String qName, org.xml.sax.Attributes attributes) {
            businessElements.incrementAndGet();
        }
    });

    assertThrows(
            SAXException.class,
            () -> reader.parse(new InputSource(new StringReader(xml))));
    assertEquals(0, businessElements.get());
}
```

This test proves the SAX reader rejects DTDs before delivering any elements to the content handler. In real codebases, also assert "zero business side effects" at the application service/repository boundary, since the content handler is not always the final side-effect sink.

## 8. StAX Parsers: Disabling DTD/External Entities and Testing Real Behavior

StAX (Streaming API for XML) is a pull parser used in XML streaming code and some SOAP/JAXB pipelines. Key `XMLInputFactory` properties include:

- `XMLInputFactory.SUPPORT_DTD`: controls DTD handling.
- `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES`: controls external entity resolution.
- `XMLConstants.ACCESS_EXTERNAL_DTD`: restricts external DTD protocols per JAXP where supported.
- `XMLResolver`: controls external resource resolution.

### 8.1. Defensive StAX Factory

```java
package com.example.soap.security;

import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

public final class SecureStaxFactory {
    private SecureStaxFactory() {
    }

    public static XMLInputFactory newFactory() {
        XMLInputFactory factory = XMLInputFactory.newFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        factory.setXMLResolver(
                (publicId, systemId, baseUri, namespace) -> {
                    throw new XMLStreamException(
                            "External XML resource forbidden");
                });

        return factory;
    }
}
```

**Important difference to test:** disabling `SUPPORT_DTD` makes providers **skip processing** DTDs, yet does not force every provider to **throw an exception** upon seeing `<!DOCTYPE ...>`. If business policy **mandates rejecting every DOCTYPE**, prove the provider rejects it or place a trusted XML check ahead of StAX. Never rely on ad-hoc regex searches for `"<!DOCTYPE"` as a comprehensive parsing guard, because encodings and XML formatting vary.

### 8.2. Reading Streams, Closing Resources, and Checking Events

```java
import java.io.InputStream;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public void inspectXmlStream(InputStream input)
        throws XMLStreamException {
    XMLStreamReader reader =
            SecureStaxFactory.newFactory().createXMLStreamReader(input);
    try {
        while (reader.hasNext()) {
            int event = reader.next();
            if (event == XMLStreamConstants.DTD) {
                throw new XMLStreamException(
                        "DTD not permitted by XML policy");
            }
            // Process elements/text only after passing security policy.
        }
    } finally {
        reader.close();
    }
}
```

`XMLStreamReader.close()` releases parser resources yet **does not guarantee closing the caller-owned `InputStream`**. Whoever opens the stream must manage ownership via `try-with-resources` or clear contracts.

**Key point:** StAX tests must verify zero external fetches and zero canary text in outputs; when strict rejection is required, tests must **fail** on providers that silently skip DTDs without throwing. Provider/version changes can alter behavior, so keep negative tests in CI.

## 9. JAXB Unmarshalling: Safety Depends on the Actual XML Parser Used

JAXB maps XML into Java objects, yet **JAXB is not an XXE firewall**. Overloads accept `File`, `InputStream`, `Reader`, `Source`, `Node`, or `XMLStreamReader`. If a provider spins up its own parser on an uncontrolled stream, `DocumentBuilderFactory` settings in another class **do not automatically apply**.

### 9.1. Passing a `SAXSource` Backed by a Locked-Down `XMLReader`

In projects invoking JAXB directly:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;
import javax.xml.transform.sax.SAXSource;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import java.io.InputStream;

public OrderPayload unmarshalOrder(InputStream xml) throws Exception {
    XMLReader secureReader = SecureSaxFactory.newReader();
    SAXSource source =
            new SAXSource(secureReader, new InputSource(xml));

    JAXBContext context = JAXBContext.newInstance(OrderPayload.class);
    Unmarshaller unmarshaller = context.createUnmarshaller();
    return (OrderPayload) unmarshaller.unmarshal(source);
}
```

`OrderPayload` is an illustrative JAXB-bound project class. If codegen produces `JAXBElement<OrderPayload>`, handle the root wrapper cleanly and check QNames. Never edit generated classes to bypass schemas.

Crucially, `SAXSource` receives a **pre-configured reader**, rather than handing a raw URL or stream to JAXB and hoping the provider disables external entities. Still keep XML size bounds and schema validation at appropriate layers.

### 9.2. Spring's `Jaxb2Marshaller` Is Not Your Custom DOM Parser

In Spring-WS clients/endpoints:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath(
        "com.example.soap.generated.v1");
```

This bean handles JAXB binding, while parser behavior depends on the **XML `Source`**, SOAP message factory, JAXB provider, and Spring OXM version. A test calling `SecureDomFactory.newBuilder()` **does not cover** the `MessageDispatcherServlet → SAAJ → JAXB` path.

Test real requests through the application's message factory and endpoints, including confirming parsers **reject before endpoint methods execute**.

### 9.3. JAXB Validation and Security Are Different Problems

A `ValidationEventHandler` or XSD schema detects schema-invalid values; it does not replace blocking external DTDs and bounding resources.

For example, an `orderId` violating `xs:pattern` is a **data error**. A request containing `<!DOCTYPE ...>` and external entities must be rejected by **parser policy** regardless of whether post-expansion data happens to match the XSD.

## 10. `SchemaFactory`: Blocking External XSD/DTD Fetches via `import`/`include`

A contract-first application compiles XSDs to validate SOAP payloads. Yet `SchemaFactory` may read:

- `xs:include` to merge schemas.
- `xs:import` to use other namespaces.
- External DTDs if configured insecurely.

When schemas or `schemaLocation` are influenced by untrusted data, this becomes an external resource loading surface.

### 10.1. Compiling XSDs with External Access Locked Down

```java
package com.example.soap.security;

import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.InputStream;

public final class SafeSchemaCompiler {
    private SafeSchemaCompiler() {
    }

    public static Schema compileBundledSchema(InputStream trustedXsd)
            throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return factory.newSchema(new StreamSource(trustedXsd));
    }
}
```

This compiles **self-contained** schemas requiring no external imports. For multi-file contract-first schemas:

- Package approved files on the classpath.
- Use an `LSResourceResolver`/catalog resolving **only** allowlisted resources.
- Never allow `xs:import schemaLocation="http://..."` to fetch network resources at runtime.
- Guard against path traversal, redirects, or unexpected external schemas.
- If an approved dependency is missing, fail startup rather than fetching a fallback URL.

**Never set `ACCESS_EXTERNAL_SCHEMA="all"` just to fix a broken `xs:include`.** Fix resource resolution instead of disabling security controls.

### 10.2. Testing External Schema Imports

XSD fixture:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:include schemaLocation="http://127.0.0.1:18080/test-only.xsd"/>
</xs:schema>
```

In tests, substitute a **harness-managed ephemeral loopback listener**; `SchemaFactory` must reject or refuse to fetch that URL. Verify `hitCount == 0` and that compilation does not return a valid schema when required dependencies fail to resolve.

An XSD import might go unfetched if a provider resolves lazily or hits another branch; ensure tests verify the code path genuinely attempts resolution when unblocked rather than asserting any arbitrary exception.

## 11. `TransformerFactory`/XSLT: Locking Down `document()` and Stylesheet Imports

In Spring-WS, `PayloadTransformingInterceptor` can use XSLT to convert payloads across contract versions. Yet stylesheets can also reference external resources:

- `xsl:include` and `xsl:import` at compile time.
- `document()` during transformation execution.
- Extension functions or URI resolvers depending on the provider.

Safe rule: **stylesheets are reviewed, versioned artifacts**; never accept XSLT directly from SOAP requests.

### 11.1. Guarded XSLT Compiler

```java
package com.example.soap.security;

import javax.xml.XMLConstants;
import javax.xml.transform.Templates;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;
import javax.xml.transform.stream.StreamSource;
import java.io.InputStream;

public final class SafeXsltCompiler {
    private SafeXsltCompiler() {
    }

    public static Templates compile(InputStream approvedStylesheet)
            throws Exception {
        TransformerFactory factory = TransformerFactory.newInstance();

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                    "External stylesheet/XML reference forbidden");
        });

        return factory.newTemplates(
                new StreamSource(approvedStylesheet));
    }
}
```

For multi-stylesheet setups with valid imports, implement a dedicated **classpath-allowlist** resolver. Allow imports by artifact identifier, never client-chosen URLs.

**Do not confuse:** creating `SafeXsltCompiler` in your codebase **does not configure the internal `TransformerFactory`** used by Spring-WS `PayloadTransformingInterceptor`. Inspect how the interceptor creates transformers in **your Spring-WS version**, configure the factory or build a controlled adapter, and test that exact execution path.

### 11.2. Testing `document()` with a Test-Only URL

```xml
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:template match="/">
    <result>
      <xsl:value-of
          select="document('http://127.0.0.1:18080/test-only.xml')/r"/>
    </result>
  </xsl:template>
</xsl:stylesheet>
```

This is a **negative test fixture**, never used in production. Tests must prove:

1. The factory/transformer rejects the external document.
2. Zero requests reach the loopback HTTP listener.
3. Responses or exceptions returned to callers contain no internal URLs or document fragments.
4. CPU and open resources stay within test bounds.

When using XSLT 2.0/3.0 providers such as Saxon, review **that provider's** external resource and extension-function policies rather than assuming all JAXP features behave identically.

## 12. SOAP Message Factories: Where XML May Be Parsed Before Interceptors

A very common architectural error: teams configure `PayloadValidatingInterceptor` and assume malicious requests are blocked before any dangerous work occurs.

Yet a typical Spring-WS flow is:

```mermaid
sequenceDiagram
    participant C as External SOAP client
    participant W as HTTP container
    participant F as WebServiceMessageFactory
    participant D as MessageDispatcher
    participant I as EndpointInterceptor
    participant E as Endpoint / JAXB
    C->>W: XML bytes
    W->>F: Create/parse SOAP message
    Note over F: Parser may already process XML/DTD here
    F->>D: SOAP message
    D->>I: handleRequest
    I->>E: After validation/security policy
```

If `SaajSoapMessageFactory`/the SAAJ provider already parsed XML **before** interceptors execute, disabling DTDs in an endpoint `DocumentBuilder` **does not protect ingress**.

### 12.1. What to Verify Along the Real Production Path

| Location | What to Verify |
|---|---|
| Reverse proxy / API gateway | Body size limits, timeouts, `Content-Type`, multipart |
| Servlet container | Request size/stream handling, connection timeouts |
| `SaajSoapMessageFactory` / SAAJ provider | DTD/XXE/external resolution, message size, MIME behavior |
| `AxiomSoapMessageFactory` if used | Parser and streaming/caching semantics, external access policy |
| `MessageDispatcherServlet` | Behavior on parse failures prior to endpoint mapping |
| `EndpointInterceptor` | Validation after message creation |
| JAXB unmarshaller | Actual `Source`/parser used |
| XSD validator / XSLT | Independent external resource access and limits |
| SOAP Fault resolver | Safe error messages |

A `MockWebServiceClient` test sending payloads via `StringSource` may **bypass the production HTTP ingress parser**. Add **local HTTP integration tests** targeting the application's real message factory/servlet with wire XML bytes.

### 12.2. Defensive Approach When the Framework Instantiates Parsers

1. Use supported, security-patched versions of Spring-WS and SAAJ/JAXB/AXIOM.
2. Audit configuration/hardening options exposed by the actual provider.
3. Do not rely blindly on global JAXP properties if the provider ignores them, and do not treat standalone parser unit tests as sufficient.
4. If a provider cannot enforce policy, swap providers/versions or place a trusted parser/filter at ingress ahead of application code.
5. Test **wire HTTP bytes through a production-like path** to prove enforcement, not merely config objects.

**There is no single "enable XML security across all of Spring-WS" flag covering every parser, marshaller, schema, and XSLT provider.** Defenses must cover the entire chain.

## 13. Resource Limits: Blocking XXE Still Leaves XML DoS Vectors

Disabling external entities is necessary yet **insufficient** against resource exhaustion:

- A multi-hundred-megabyte SOAP Body pressures heap memory.
- XML nested thousands of levels deep exhausts parser/validator stacks and CPU.
- Huge text nodes force large buffer allocations.
- Excessive attributes/namespaces burn CPU and heap.
- Syntactically valid yet schema-invalid XML can trigger wasted processing passes.
- Excessive SOAP attachments/MIME parts exhaust storage and file descriptors.
- Complex XSLT or XPath burns CPU without touching files or the network.

### 13.1. Layering Limits

| Layer | What to Limit | Why |
|---|---|---|
| Reverse proxy / API gateway | HTTP request body bytes, headers, timeouts | Reject early before SOAP parser receives bytes |
| Servlet container | Request size, connection timeouts, concurrency | Avoid exhausting worker threads |
| SOAP message factory | XML depth/MIME size per provider | SAAJ and AXIOM behave differently |
| JAXP/XML parser | Entity expansion, element depth, attribute count | Stop DoS payloads at the XML layer |
| XSD validator | Schema imports, recursion/complexity, timeouts | Prevent unbounded schema checks |
| XSLT processor | External documents, compute complexity, output size | Mitigate SSRF and CPU exhaustion |
| Application | Domain bounds via `xs:maxOccurs`, string lengths | Protect business resources |
| Storage and SOAP attachments | File count/size, disk quotas | Prevent filling disk/quarantine |

JVMs/providers may support system properties such as `jdk.xml.entityExpansionLimit`, `jdk.xml.totalEntitySizeLimit`, and `jdk.xml.maxElementDepth`. These do not replace ingress limits; verify exact names, semantics, and support against your **actual JDK and XML provider**. Never configure limits on a DOM parser and assume SAAJ or XSLT automatically inherits them.

### 13.2. Why Not Check Size Only After Parsing?

Incorrect anti-pattern:

```java
// WRONG if parser already loaded all bytes into DOM.
Document doc = parseSoapXml(untrustedInput);
if (doc.getDocumentElement().getTextContent().length() > 1_000_000) {
    throw new IllegalArgumentException("Too large");
}
```

By the time text length is checked, the parser has already allocated DOM memory and expanded entities. Enforce limits **before parsing** or on a bounded input stream, paired with HTTP ingress caps.

### 13.3. Byte-Budget Wrapper Example for Application-Owned Streams

```java
package com.example.soap.security;

import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class LimitedXmlInputStream extends FilterInputStream {
    private final long limit;
    private long consumed;

    public LimitedXmlInputStream(InputStream input, long limit) {
        super(input);
        if (limit <= 0) {
            throw new IllegalArgumentException("XML limit must be positive");
        }
        this.limit = limit;
    }

    @Override
    public int read() throws IOException {
        if (consumed == limit) {
            if (super.read() != -1) {
                throw new IOException("XML exceeds byte limit");
            }
            return -1;
        }
        int value = super.read();
        if (value != -1) {
            consumed++;
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int off, int len)
            throws IOException {
        java.util.Objects.checkFromIndexSize(off, len, buffer.length);
        if (len == 0) {
            return 0;
        }
        if (consumed == limit) {
            if (super.read() != -1) {
                throw new IOException("XML exceeds byte limit");
            }
            return -1;
        }
        int allowed = (int) Math.min((long) len, limit - consumed);
        int read = super.read(buffer, off, allowed);
        if (read > 0) {
            consumed += read;
        }
        return read;
    }

    @Override
    public long skip(long n) throws IOException {
        // Prevent consumers from bypassing the counter via InputStream.skip().
        if (n > 0) {
            throw new IOException("Skipping XML bytes is forbidden");
        }
        return 0;
    }

    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public void mark(int readlimit) {
        // Disallow mark/reset to prevent re-reading past the budget.
    }

    @Override
    public void reset() throws IOException {
        throw new IOException("Reset is not supported");
    }
}
```

**This is an illustrative wrapper** for paths owning the `InputStream` prior to parsing. It intentionally **rejects positive `skip` and `reset`** so no read operation bypasses the counter. If a parser requires skip or mark/reset, use a fully tested budget-aware implementation rather than relaxing policy with a plain `FilterInputStream`. This counter bounds **bytes**, not XML depth, entity expansion, or CPU time.

**More importantly:** if the SOAP request already passed through `SaajSoapMessageFactory` and buffered into heap **before you wrap the stream**, this wrapper comes too late. HTTP/proxy ingress limits and message factory bounds are the first line of defense.

### 13.4. Limit Tests Must Not Crash CI

Rather than sending 2 GiB of XML, construct a test using a **byte-counting stream** capped at 256 B and send 257 B. Tests must assert:

- Over-budget inputs are rejected.
- Zero business side effects occur.
- Zero raw payload appears in Faults or logs.
- Streams/temp files are cleaned up.
- In production-like tests, the HTTP server may reject early with 413 when enforced at proxy/container.

A "DoS test" blasting gigabytes of data can OOM the CI runner; that is unsafe testing practice.

## 14. Canary HTTP Listener: Proving Parsers Never Call Loopback URLs

To observe **external fetches** directly, spin up a test HTTP listener via `com.sun.net.httpserver.HttpServer`. Bind an **ephemeral port** (`0`) rather than a fixed port to avoid CI collisions.

### 14.1. Negative Test with a Request Counter

```java
package com.example.soap.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.io.StringReader;
import java.net.InetSocketAddress;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

class ExternalXmlFetchTest {

    @Test
    void parserRejectsDtdWithoutContactingLoopback()
            throws Exception {

        AtomicInteger requests = new AtomicInteger();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/canary", exchange -> {
            requests.incrementAndGet();
            try {
                byte[] body = "TEST_ONLY_REMOTE_CANARY"
                        .getBytes(java.nio.charset.StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(body);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            String uri = "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/canary";
            String xml = """
                <!DOCTYPE root [
                  <!ENTITY remote SYSTEM "%s">
                ]>
                <root>&remote;</root>
                """.formatted(uri);

            var parser = SecureDomFactory.newBuilder();
            assertThrows(
                    SAXException.class,
                    () -> parser.parse(
                            new InputSource(new StringReader(xml))));
            assertEquals(0, requests.get(),
                    "XML parser attempted external HTTP fetch");
        } finally {
            server.stop(0);
        }
    }
}
```

This test uses a **fixture-created loopback listener** and never contacts any other internal service. `0` on the request counter proves no HTTP request hit this listener.

### 14.2. Limitations of the Counter

- It observes only **one registered URL**, not every possible egress path.
- If a provider fetches asynchronously with a delay, synchronize test shutdown and observe over an appropriate window; for synchronous DOM parsers throwing before resolution, the counter is reliable.
- If DNS/HTTP is blocked at the network layer ahead of the listener, `hitCount = 0` does not prove the parser actively blocked external access. Pair with parser assertions and provider config tests.
- To prove file reads produce no side effects, combine an `EntityResolver` spy with sandbox instrumentation rather than assuming an unmodified file was unread.

### 14.3. Never Test Against Real Host Files

You do not need `/etc/passwd`, credential stores, key files, or cloud metadata to test XXE. Use:

```text
@TempDir/canary.txt
TEST_ONLY_CANARY_DO_NOT_EXPOSE_7C91
```

Dummy content is enough to catch leakage if test setup is broken. The objective is **protecting production**, not risking exposure of real CI agent secrets.

## 15. From Parser Exceptions to SOAP Faults: Safe Yet Helpful

When the parser rejects XML, the SOAP sender should receive a meaningful response **without learning internal details**.

### 15.1. Classify Error Groups Before Mapping to HTTP/SOAP

| Group | Example | What Response Should Convey |
|---|---|---|
| Malformed XML | Bad tags, illegal characters | Generic "Invalid XML/SOAP request" message |
| XML with DOCTYPE/external resource | XXE attempt, external DTD | Policy rejection without echoing URL/entity |
| Exceeded size limit | Payload past ingress budget | HTTP 413 or Fault depending on stage/policy |
| Schema-invalid XML | Missing field/namespace, bad `xs:sequence` | Invalid request, typed fault if defined by contract |
| Invalid WS-Security | Bad signature/token/timestamp | Safe security fault without leaking keys/internal certs |
| Parser provider/config error | Unsupported security property | Infrastructure/internal error; fail startup or server error |
| Transient stream read failure | Connection reset, I/O | Do not classify as business-validation fault |

XML containing a DTD may be blocked **before** Spring-WS builds a SOAP message; in that case **an HTTP error with a generic body** may be more appropriate than a SOAP Fault depending on container and binding. **Not every ingress failure must emit a SOAP Fault.**

### 15.2. Safe SOAP 1.1 Fault (Illustrative)

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Invalid SOAP request</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

This is an illustrative Fault XML. **Never** return:

```text
Cannot read C:\server\private\credentials.xml
Exception in com.vendor.xml.Parser line 127...
Failed to resolve file:///srv/secrets/...
TEST_ONLY_CANARY_DO_NOT_EXPOSE_7C91
```

Those strings are **examples of forbidden disclosures**, not real system content.

SOAP 1.2 uses `Code` and `Reason` instead of `faultcode`/`faultstring`. WSDL and SOAP bindings govern exact representations. Regardless of version, **never embed raw exception messages in user-facing Faults**.

### 15.3. Exception Boundary Never Carrying Raw Parser Messages to Clients

One application-layer pattern converts `SAXException` into a public exception **without retaining the raw cause on the Fault serialization path**:

```java
package com.example.soap.security;

import java.io.InputStream;
import java.io.IOException;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SafeXmlGateway {

    public Document parseRequest(InputStream xml) throws IOException {
        try {
            return SecureDomFactory.newBuilder().parse(xml);
        } catch (ParserConfigurationException configFailure) {
            // Infrastructure security failure; never fall back.
            throw new IllegalStateException(
                    "Secure XML processing unavailable");
        } catch (SAXException invalidXml) {
            // Never propagate invalidXml.getMessage() to Faults.
            throw new InvalidXmlRequestException("Invalid SOAP request");
        }
    }
}

final class InvalidXmlRequestException extends RuntimeException {
    InvalidXmlRequestException(String safeMessage) {
        super(safeMessage);
    }
}
```

This code **omits the raw `SAXException` as cause on the client-facing exception**, reducing the risk of exception resolvers serializing stack traces or cause messages. In real systems, still record **error codes and request correlation** for internal diagnostics under safe logging policies; you do not have to discard technical details inside restricted operational areas.

**Never mix I/O errors with client XML errors:** let `IOException` propagate for transport/infrastructure classification. Security config failures indicate service unavailability and must not be disguised as "bad partner XML".

### 15.4. Check Spring-WS Resolver Config for Template Leaks

If using `SoapFaultMappingExceptionResolver` or a custom resolver, verify:

- Validation exceptions map to `Client/Sender` faults per binding.
- `faultStringOrReason` uses safe constants rather than `exception.getMessage()`.
- `detail` never embeds raw XML, system IDs, hostnames, or file paths.
- Stack traces are never printed into HTTP response bodies or SOAP fault details.
- Whether pre-endpoint-mapping errors even reach this resolver.
- Whether default servlet error pages expose stack traces or framework debug HTML.

Do not test exception resolvers solely by calling methods directly. Send **malicious SOAP requests over HTTP** and inspect the **final response**.

## 16. Testing "No Leakage": HTTP Responses, SOAP Faults, Logs, Traces

Thorough tests inspect more than `exception.getMessage()`. Observable channels include:

1. HTTP status, headers, and response body.
2. SOAP Fault code, reason/string, and `detail`.
3. Application, proxy, SOAP message tracing, and error handler logs.
4. Distributed tracing attributes and APM error reports.
5. Metric labels if raw URLs or exception messages were attached.
6. Temp files or business-processing side effects.

### 16.1. Safe-Response Assertion Helper

```java
import static org.junit.jupiter.api.Assertions.*;

public void assertSafePublicError(
        String httpBody, String privateCanary, String privateUri) {

    assertNotNull(httpBody);
    assertFalse(httpBody.contains(privateCanary));
    assertFalse(httpBody.contains(privateUri));
    assertFalse(httpBody.contains("java.lang."));
    assertFalse(httpBody.contains("at com.example."));
    assertFalse(httpBody.contains("file:///"));
    assertFalse(httpBody.contains("Exception in thread"));
}
```

This is an illustrative helper, not a complete secrets filter. **Negative string checks only supplement an allowlisted response design**: the server should return **predefined error codes/strings** rather than allowing arbitrary text that avoids a few forbidden patterns.

Specifically, tests should verify:

- Bodies conform to SOAP Fault XSD/policy when a SOAP message is returned.
- Error reasons are **constants** like `Invalid SOAP request`, not raw parser messages.
- Any correlation ID is sanitized, preventing CRLF/header injection.
- Inbound raw XML is never echoed in responses.
- Servlet/proxy JSON/HTML error pages omit stack traces when SOAP parsing fails.

### 16.2. Safe Logging

Example logging **metadata only**:

```java
logger.warn(
    "soap_xml_rejected operation={} correlation={} category={}",
    safeOperationAlias,
    safeCorrelationId,
    "XML_POLICY_REJECTED");
```

Here `safeOperationAlias` and `safeCorrelationId` must be normalized and length-bounded; never log arbitrary raw text from SOAP Bodies/Headers as trusted labels. Keep `invalidXml`, XML source, external entity URLs, and canaries out of default logs.

Some libraries log full exception stack traces at debug level; inspect **effective logging configurations** and test them. Silencing logs in one business class is useless if a parser/provider, message tracing filter, or servlet error handler still writes raw data.

### 16.3. Testing That Logs Omit Markers

Use a Logback/Log4j test appender or an `InMemoryAppender` in tests:

```text
Arrange:
  Create canary and test-only XXE request
  Attach test appender capturing logs during request

Act:
  Send raw SOAP request through HTTP ingress

Assert:
  Parser rejects
  BusinessService.invocations == 0
  HTTP/SOAP response contains no canary/URI/stack trace
  Captured logs contain no canary/URI/raw request XML
  Captured tracing tags contain no secrets
```

Never write `assertFalse(log.contains(CANARY))` and then **dump the entire captured log** to CI stdout if the assertion fails. Test failure output is also a leak surface. Report the error code and leaked category rather than printing sensitive values verbatim in diagnostics.

### 16.4. Avoid Turning Error Differences into an Unnecessary Oracle

A service may distinguish `Invalid XML` from `Invalid business payload` so partners can fix requests. Avoid exposing unnecessary internal distinctions such as:

- "File `/srv/private/x` exists but permission denied."
- "Internal URL `http://...` returned 403."
- "Opened file A but failed opening file B."

Classify errors using **safe contract-level categories**, never internal filesystem or network details.

## 17. HTTP/SOAP Integration Tests: Verifying Spring-WS's Actual Message Factory

DOM/SAX/StAX unit tests are valuable yet insufficient. For a Spring-WS service, test across the **real HTTP boundary**:

```mermaid
flowchart TD
    A["JUnit test HTTP client"] --> B["Local Spring Boot server"]
    B --> C["MessageDispatcherServlet"]
    C --> D["Configured SOAP MessageFactory"]
    D --> E["Spring-WS endpoint mapping/interceptor"]
    E --> F["Application service spy"]
    B --> G["HTTP response / SOAP Fault"]
    G --> H["Assertion: no canary/path/stack trace"]
    F --> I["Assertion: no business invocation"]
```

### 17.1. Spring Boot Test Profile

Example test using `@SpringBootTest(webEnvironment = RANDOM_PORT)` for an application exposing its SOAP servlet at `/ws/*`:

```java
package com.example.soap.security;

import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapXmlIngressSecurityIT {

    @LocalServerPort
    int port;

    @TempDir
    Path temp;

    @Test
    void rejectsDoctypeAndNeverReturnsPrivateFixture()
            throws Exception {
        String canary = "TEST_ONLY_PRIVATE_CANARY_47AB";
        Path file = temp.resolve("private-test-only.txt");
        Files.writeString(file, canary);

        String maliciousSoap = """
            <?xml version="1.0" encoding="UTF-8"?>
            <!DOCTYPE soap:Envelope [
              <!ENTITY private SYSTEM "%s">
            ]>
            <soap:Envelope
                xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:ord="urn:example:orders:v1">
              <soap:Body>
                <ord:GetOrderRequest>
                  <ord:orderId>&private;</ord:orderId>
                </ord:GetOrderRequest>
              </soap:Body>
            </soap:Envelope>
            """.formatted(file.toUri());

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        URI endpoint = URI.create(
                "http://127.0.0.1:" + port + "/ws");
        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "text/xml; charset=utf-8")
                .header("SOAPAction", "\"urn:example:orders:GetOrder\"")
                .POST(HttpRequest.BodyPublishers.ofString(maliciousSoap))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        // Example assumes app policy rejects with 4xx/5xx.
        assertTrue(response.statusCode() >= 400);
        String body = response.body();
        assertFalse(body.contains(canary));
        assertFalse(body.contains(file.toUri().toString()));
        assertFalse(body.contains("file:///"));
        assertFalse(body.contains("java.lang."));
        assertFalse(body.contains("at com.example."));
    }
}
```

**This is an illustrative test harness**, not a standalone runnable Spring Boot project. To run it:

- The application must expose `MessageDispatcherServlet`/`SaajSoapMessageFactory` and a matching `/ws` endpoint (in some projects the real URL may be `/ws/orders`).
- The service must enforce an explicit **reject DTD** policy. If the active runtime lets DTD requests through with HTTP 200, the test must **fail**.
- Add a spy/mock on the business service to assert zero side effects.
- To prove "no file read", add resolver/OS-level observation or an HTTP listener test as in Section 14.
- If the server returns a SOAP Fault with a binding-specific HTTP status, align assertions with official policy—but **never treat an "accepted business response" as valid**.

**Note DTD placement:** `<!DOCTYPE soap:Envelope ...>` appears **before the root SOAP Envelope**, because an XML document allows prolog/DOCTYPE only before the root element. Never place DOCTYPE arbitrarily **inside** `soap:Body` and draw conclusions about XXE support; that is simply malformed XML.

### 17.2. Asserting Zero Business Side Effects

A test using `@MockitoBean`/mock/spy or a counting test service can assert:

```java
// Illustrative assertion; substitute your application's fixtures.
assertEquals(0, paymentServiceSpy.numberOfInvocations());
assertEquals(0, paymentRepositorySpy.numberOfWrites());
```

Across Spring Boot/Spring Framework versions, mock bean annotations vary. **What stays constant is the assertion**, not annotation names: the parser rejects XML before any business operation executes.

Never point XXE tests at a real payment-processing service; use fake/isolated databases and synthetic data.

### 17.3. Distinguishing Transport Errors from SOAP Faults

Path when the parser blocks at ingress:

```text
HTTP request
  -> servlet/message factory
     -> parse failure
        -> may return HTTP 400/500 with no SOAP Fault
```

Path when XML parses cleanly yet the payload violates XSD:

```text
HTTP request
  -> message factory
     -> endpoint mapping/interceptor
        -> schema validation error
           -> SOAP Fault per resolver/binding
```

Both mark requests invalid, yet **tests must know which stage failed** so nobody assumes an internal Fault resolver hides raw errors from every parser.

## 18. Regression Test Matrix for XML Parser Security

Build a small, controlled fixture suite rather than throwing random "attack strings".

| ID | Test-Only Input | Expected Under No-DTD / No-External Policy | No-Leakage Assertion |
|---|---|---|---|
| XML-001 | Valid XML, XSD-compliant, no DTD | Accepted, business logic executes | No sensitive raw data logged |
| XML-002 | Malformed XML | Rejected | No raw XML / stack trace echoed |
| XML-003 | Small internal DOCTYPE | DOCTYPE rejected | Zero business side effects |
| XML-004 | External general entity pointing to `@TempDir` file | Rejected | Canary/path absent from outputs |
| XML-005 | External parameter entity | Rejected | Resource never opened |
| XML-006 | External DTD pointing to loopback | Rejected | HTTP hit count = 0 |
| XML-007 | Small nested entities | DOCTYPE rejected | No abnormal CPU spike |
| XML-008 | XInclude pointing to test file | Not resolved; rejected under strict policy | Canary absent |
| XML-009 | `xsi:schemaLocation` pointing to loopback | URL not fetched when disallowed | HTTP hit count = 0 |
| XML-010 | External XSD `xs:include` | Never compiles over network | Zero egress |
| XML-011 | External XSLT `xsl:include` | Never compiles over network | Zero egress |
| XML-012 | External XSLT `document()` | Never fetched | Canary absent |
| XML-013 | XML 1 byte over byte budget | Rejected | Zero parse/business work; cleaned up |
| XML-014 | XML deeper than depth limit | Controlled rejection | No OOM, no public stack trace |
| XML-015 | Oversized text/attributes | Rejected per limits | Full input not logged |
| XML-016 | Wrong namespace/QName per XSD | Schema rejection | Safe Fault |
| XML-017 | Bad encoding / byte sequence | Rejected | No decoder internals exposed |
| XML-018 | SOAP 1.1 Envelope sent to SOAP 1.2 endpoint | Version mismatch per policy | Internal config not leaked |
| XML-019 | Unauthenticated or tampered SOAP Header | Rejected per WS-Security policy | Business logic never executes |
| XML-020 | Excessive/oversized MIME attachments | Rejected per ingress limits | Zero orphaned temp files |

### 18.1. Negative Control and Positive Control

Every parser security test suite needs at least:

- **Positive control:** valid XML flows through the pipeline, matches QName and JAXB bindings, and yields expected output.
- **Negative control:** dangerous XML is blocked.
- **Side-effect control:** domain/repository layers are never called on rejected branches.
- **Leakage control:** HTTP/Faults/logs omit canaries and system details.

If every request (including valid XML) fails, the suite does not prove the parser is secured—the server might simply have failed to boot or mapped endpoints wrong. Positive controls prevent **"everything failed, so security passed"** false confidence.

### 18.2. Proving the Exact Rejection Reason

`assertThrows(Exception.class)` is overly broad. Instead:

1. Configure parsers before tests; fail clearly if a security feature is unsupported.
2. Route fixtures through the exact target parser or HTTP path.
3. Distinguish parse rejections from network errors, test setup bugs, schema mismatches, and application failures.
4. Assert **internal test** reason codes or exception types without coupling tightly to full provider message text.
5. Never hardcode exact error strings that shift across JDK updates.

For provider-hardening tests, assert **DOCTYPE rejection per policy** and verify zero resource access rather than matching verbatim `"DOCTYPE is disallowed ..."` strings, which are not stable API contracts.

## 19. Controlled Fuzzing and Property-Based Testing

Beyond static fixtures, fuzzing uncovers overlooked parser branches:

- Differing namespace prefixes bound to the same URI.
- Valid UTF-8/UTF-16 encodings and malformed byte sequences.
- Whitespace, comments, processing instructions, CDATA.
- Attribute ordering and element name lengths.
- Small entity/DTD syntax without huge expansions.
- Depth, width, and repeated elements right around boundary limits.
- Valid SOAP Envelopes with structurally invalid inner content.

### 19.1. Invariants During Fuzzing

```text
For any generated XML under a safe input-size cap:
  - Parser completes or rejects within test deadline
  - No external file/network access
  - No unbounded memory growth
  - No raw input/canary in public response
  - No business side effect if payload is rejected
  - No stack trace in SOAP Fault / HTTP error
```

Run fuzzers with **timeouts, memory quotas, and input-size caps** inside isolated processes/containers. Never let a fuzz harness generate massive entity explosions or run unchecked on shared CI agents.

### 19.2. Comparing Across XML Providers

When JDK/SAAJ/JAXB providers change, a suite tied to one parser can miss behavioral shifts:

| Changed Component | Regression to Re-Run |
|---|---|
| JDK minor update | DOM/SAX/StAX security features, JAXP limits |
| SAAJ provider | HTTP SOAP ingress ahead of interceptors |
| JAXB runtime | `Source` unmarshalling and external resolution |
| XML Schema provider | `xs:import/include`, schema resolution |
| XSLT provider | `document()`, includes, extension functions |
| Spring-WS / Spring Boot | Message factories, endpoint mappings, fault handling |
| HTTP container / proxy | HTTP body sizes, error pages, request logging |

Never manufacture a "pass" by deleting tests unsupported by a new provider. Choose a supported version or configure equivalent verified defenses and prove them with negative tests.

## 20. WS-Security and Certificates: A Hardened Parser Is a Prerequisite

In WS-Security SOAP messages, payloads carry:

- `wsse:Security`, `wsu:Timestamp`, and UsernameToken.
- XML Digital Signatures, References, XPath, and canonicalization.
- XML Encryption across Body/Headers.
- X.509 certificates and trust metadata.

Yet before any WS-Security policy can inspect message contents, **the XML parser must process enough XML to understand the message**. If the parser permits XXE, attackers exploit it before the security interceptor runs.

### 20.1. Safe Ordering Model

```mermaid
flowchart LR
    A["HTTP bytes"] --> B["Safe XML parsing / limits"]
    B --> C["SOAP Envelope + WS-Security validation"]
    C --> D["XSD / contract validation"]
    D --> E["Authentication + authorization"]
    E --> F["Application service"]
    B --> G["Safe ingress error"]
    C --> H["Safe security SOAP Fault"]
    D --> I["Safe schema SOAP Fault"]
```

This is a **responsibility model**, not a guarantee that every framework setup executes steps in that exact order across all interceptors. Verify on your live pipeline.

### 20.2. XML Signatures Cannot Rescue Misconfigured Parsers

A request with a valid WS-Security signature **does not automatically guarantee**:

- The XML parser blocked external entities.
- Validation avoided loading arbitrary XSDs.
- XSLT avoided reading URLs/files.
- The HTTP body stayed within size limits.
- Errors omitted stack traces.

Signatures protect **signed nodes**, not parser hardening or resource limits.

### 20.3. Signature Wrapping and XML References

Additional XML security tests examine signed node placement, ID resolution, and which business element gets processed. When using XML Signature, verify:

1. The security library validates exact References, IDs, and canonicalization.
2. Endpoints consume **the exact verified data** per policy.
3. No alternate Body/node sharing a QName outside the signed scope is processed.
4. Parsers/transformers never alter signed content between signing and verification.

This is a **complementary message-integrity layer**, separate from XXE. Never claim passing an XXE test validates all of WS-Security.

### 20.4. Certificates and System Internals in Security Errors

When WS-Security or TLS fails, client-facing errors must never reveal:

- Absolute paths of keystores or truststores.
- Private keys or keystore passwords.
- Certificate pinning secrets or token contents.
- Internal configuration filenames.
- Crypto provider stack traces.

Test using dedicated test certificates/truststores. Never put production private keys in tests, and never disable hostname verification just to make a negative test "pass".

## 21. Operations: Detecting XML Attacks Without Logging Malicious Payloads

Services may receive bursts of DTD/XXE probes. Operations need enough telemetry without turning logs into stores of sensitive data.

### 21.1. Recommended Metrics

| Metric | Distinguishes |
|---|---|
| `soap_xml_rejected_total{category}` | Invalid syntax, DTD, schema, size, security |
| `soap_http_payload_too_large_total` | HTTP requests rejected ahead of SOAP |
| `soap_fault_total{type}` | Public fault categories per contract |
| `soap_parser_error_total{provider}` | Parser/provider config or compatibility errors |
| `soap_request_latency_seconds` | Resource impact from anomalous XML |
| `soap_inflight_requests` | Thread exhaustion risk |
| `soap_external_resolution_denied_total` | Requests attempting external resources in test/monitored environments |

Never put `systemId`/URLs, raw XML, canaries, usernames, or request bodies into **metric labels**, which explodes cardinality and leaks data into observability backends.

### 21.2. Operational Alerts

Signals to watch:

- Sudden spikes in DTD/XXE rejections per partner/endpoint alias.
- Rising XML validation failures after an XSD release.
- Unexpected SOAP 500s paired with high heap/GC pressure.
- Parser providers logging `"security feature not recognized"` after a JDK upgrade.
- Reverse proxies returning HTML stack traces instead of SOAP Faults.
- Outbound egress attempts to non-allowlisted hosts from SOAP services.

Good alerting relies on **safe error codes and aggregated telemetry**, never dumping customer-bearing SOAP messages into logs.

## 22. Common Security Mistakes

| Mistake | Why Dangerous | Fix |
|---|---|---|
| Calling only `setExpandEntityReferences(false)` | Insufficient to block DOCTYPE/external fetches | Disallow DOCTYPE, disable entities, set external access properties |
| Enabling only `FEATURE_SECURE_PROCESSING` | Does not guarantee all external paths are off | Configure every factory explicitly and test behavior |
| Catching feature errors and continuing | Leaves parser in weakened state | Fail closed / abort startup |
| Testing only a standalone DOM parser | SAAJ/JAXB/XSLT may use different parsers | Test Spring-WS end-to-end |
| Testing only malformed XML | Does not prove XXE/SSRF/DTD blocked | Canary file + HTTP listener + side-effect checks |
| Asserting only that an exception threw | External fetch may already have occurred | Observe network/files and verify zero leaks |
| Testing against `/etc/passwd` or real secrets | Risk of leaking secrets in CI | Use synthetic `@TempDir` fixtures |
| Letting JAXB unmarshal arbitrary URLs | Uncontrolled parser/network behavior | Use hardened `SAXSource` / allowlists |
| Setting `ACCESS_EXTERNAL_SCHEMA="all"` to fix imports | Widens SSRF surface | Use catalog/`LSResourceResolver` allowlist |
| Letting XSLT `document()` load external URLs | SSRF / file read | Trusted stylesheets + restricted resolver |
| Returning `exception.getMessage()` to clients | May expose system IDs/paths | Generic Fault + safe internal categories |
| Logging raw SOAP Envelopes | Leaks PII, WS-Security tokens, payloads | Log sanitized metadata only |
| Blocking DOCTYPE via XML regex | Bypassed via encoding or parser quirks | Parser-level policy / ingress controls |
| Checking size after building DOM | Heap may already be exhausted | HTTP/body caps ahead of parser |
| Using mock SOAP to declare HTTP parser safe | Mocks can skip the real message factory | Run local HTTP integration tests |
| Treating mTLS/WS-Security as XML hardening | Parsing can run before auth verification | Harden parsers right at ingress |
| Testing only "bad" XML | Broken servers rejecting everything also pass | Include positive controls |
| Ignoring async/logging agents | APM/logs still leak data | Audit the full observability pipeline |

## 23. Step-by-Step Implementation and Testing Workflow

```mermaid
flowchart TD
    A["Identify SOAP XML entry points"] --> B["Inventory parser/transformer/schema providers"]
    B --> C["Lock policy: reject DTD + zero external access"]
    C --> D["Configure DOM/SAX/StAX/JAXB/Schema/XSLT appropriately"]
    D --> E["Bound HTTP body/DOM depth/CPU/resources"]
    E --> F["Build canary file + local HTTP listener fixtures"]
    F --> G["Unit tests: parser rejects / zero fetches"]
    G --> H["HTTP integration: real Spring-WS ingress"]
    H --> I["Assert zero business side effects"]
    I --> J["Assert safe public Faults + zero log leaks"]
    J --> K["Interop + provider/JDK regressions"]
    K --> L["CI gates + production monitoring"]
```

### 23.1. Step 1 — Inventory Every XML Parsing Path

Do not search only for `DocumentBuilderFactory`. In a Spring-WS module, inspect:

- Server and client SOAP message factories.
- JAXB request/response unmarshalling.
- XSD validation and schema imports.
- XSLT and URI resolvers.
- SOAP Header parsing, WS-Addressing, WS-Security.
- XML body logging/diagnostics.
- Any custom XML parsers inside application services.

Produce a table of entry points, concrete providers, and **who owns security configuration** for each.

### 23.2. Step 2 — Write a Verifiable Policy

Example:

```text
XML_POLICY_V1
  DOCTYPE: reject
  external general entities: disabled
  external parameter entities: disabled
  external DTD: disabled
  XInclude: disabled
  external schema: deny except bundled catalog
  external stylesheet/XML documents: deny unless allowlisted
  HTTP XML body size: bounded
  parser depth/entity limits: bounded
  errors: allowlisted public codes only
  logs: no raw request or parser system IDs
  business side effects after security/contract validation only
```

Tie each line to code/config and one or more tests. A document claiming "XML security enabled" without real negative tests is insufficient.

### 23.3. Step 3 — Fail Closed at Configuration Time

Conditions that must be caught:

- Parser lacks a critical security feature.
- A dependency swaps the XML provider to a new implementation.
- An XSD or XSLT requests an uncataloged URL.
- The message factory is not configured/verified per policy.
- Proxy body limits are disabled.

Never report green health checks if **mandatory parser protections failed to initialize**. Where appropriate, refuse startup or stop serving SOAP traffic.

### 23.4. Step 4 — Test with Synthetic Fixtures

Prepare:

1. Valid XML matching QName/XSD.
2. Internal DTD.
3. External file entity pointing to `@TempDir` canary.
4. External HTTP entity pointing to local test listener.
5. Negative fixtures for XSD external imports and XSLT `document()`.
6. XML 1 byte over size cap and 1 level deeper than depth cap.
7. Malformed SOAP Envelopes and SOAP version mismatches.

**All fixtures run in test environments**, never hitting real production targets.

### 23.5. Step 5 — Verify Three Output Channels

- **Parser output:** rejects per policy without expanding entities.
- **Business output:** zero side effects when requests are rejected.
- **Observable output:** HTTP/SOAP Faults, logs, and traces contain no canary or system internals.

Only when all three pass does the suite satisfy **"reject dangerous input without leaking system internals"**.

### 23.6. Step 6 — Maintain After Library Upgrades

After upgrading JDK, Spring Boot, Spring-WS, JAXB, SAAJ, XML parsers, or XSLT providers:

- Re-run the negative security suite **on the real runtime**.
- Verify flags remain supported and effective.
- Capture HTTP SOAP error responses.
- Audit logging levels and observability settings.
- Benchmark memory/CPU with XML boundary fixtures.
- Confirm WSDL/XSD compatibility remains intact.

The goal is preventing regressions where unchanged code inherits a newer provider with open external resolution or verbose errors.

## 24. Pre-Production Checklist for SOAP XML Processing

### Parser Configuration

- [ ] Inventoried all external XML entry points, not just custom DOM parsers.
- [ ] Configured `DocumentBuilderFactory`/SAX/StAX to block external entities, DTDs, and XInclude per policy.
- [ ] Refused to ignore unsupported mandatory security features/properties.
- [ ] Prevented `SchemaFactory` from fetching `xs:import/include` from the internet; allowed resources use allowlist resolvers/catalogs.
- [ ] Prevented `TransformerFactory` from fetching external stylesheets/XML documents; stylesheets come from reviewed artifacts.
- [ ] Verified JAXB unmarshalling uses hardened sources/parsers rather than arbitrary URLs.
- [ ] Verified Spring-WS's real SAAJ/AXIOM message factory on HTTP ingress.
- [ ] Bounded body size, depth, entity counts, XML parser resource budgets, and concurrency.

### Verification by Testing

- [ ] Positive control: valid XSD-compliant SOAP request succeeds.
- [ ] Malformed XML is rejected.
- [ ] Internal DTDs and external general/parameter entities are rejected per policy.
- [ ] `@TempDir` canary file never appears in parsed output, SOAP Faults, or logs.
- [ ] Local HTTP canary listener receives zero external resolution requests.
- [ ] XInclude and `xsi:schemaLocation`/`xs:import` never resolve outside policy.
- [ ] XSLT `document()`/`xsl:import` never access external resources.
- [ ] XML exceeding size/depth limits fails cleanly.
- [ ] Business services/repositories are never called when XML is rejected.
- [ ] Responses/Faults/HTML error pages leak no absolute paths, stack traces, or raw XML.
- [ ] Logs, tracing, APM, and metric labels contain no secrets or canaries.
- [ ] At least one real Spring-WS HTTP test exists beyond mocks/parser unit tests.
- [ ] Negative tests re-run after JDK/Spring-WS/SAAJ/JAXB/provider upgrades.

### System Security

- [ ] TLS/mTLS and WS-Security configured per contract without replacing parser hardening.
- [ ] Identity/authorization verified before any side effects.
- [ ] Never log private keys, keystore passwords, tokens, or raw sensitive SOAP payloads.
- [ ] Proxies/containers enforce body limits and generic error pages.
- [ ] Egress allowlists block XML processing services from reaching unnecessary internal networks.
- [ ] CI tests use synthetic fixtures in isolated environments with CPU/heap/time limits.

## 25. Practice Exercises

### Exercise 1 — Build a DOM Parser and Test Fail-Closed Behavior

Build `SecureDomFactory` per Section 5. Write three tests:

1. Valid XML `<order><id>1001</id></order>` parses cleanly.
2. XML with an internal DOCTYPE is rejected.
3. XML with an external entity pointing to a canary file is rejected.

Next, swap the parser provider in a test environment or test an unsupported feature URI to prove **the application never ignores configuration errors**.

**Discussion question:** why is `setExpandEntityReferences(false)` alone insufficient to prove XXE is blocked?

### Exercise 2 — Canary File and No-Leak Assertions

Create a temp file containing:

```text
TEST_ONLY_CANARY_DO_NOT_EXPOSE_7C91
```

Send XML with an external entity pointing to that file's URI through a test-only parser. Verify:

- The parser rejects it.
- No canary appears in the return value.
- No canary or file URI appears in client-facing exception messages.
- Error logs contain only safe categories and correlation IDs.
- Where zero file reads must be proven, add a resolver spy or sandbox instrumentation.

**Never use a real file containing credentials.** The canary must be test-owned dummy data.

### Exercise 3 — SSRF Test Without Outbound Requests

Run `HttpServer` on `127.0.0.1` with an ephemeral port:

1. Build XML with an external entity pointing to the test listener.
2. Invoke the hardened DOM parser.
3. Assert parser rejection and `hitCount == 0`.
4. Repeat with schema include and XSLT `document()` in separate fixtures.
5. Compare behavior across available Java providers.

**Question:** Why does `hitCount == 0` when a firewall blocks all traffic not prove the parser itself is configured correctly?

### Exercise 4 — Aligning DOM, SAX, and StAX Under One Policy

Write three factories:

```text
SecureDomFactory
SecureSaxFactory
SecureStaxFactory
```

Design tests verifying:

- Valid XML parses across all three.
- Zero external resources are fetched.
- DOCTYPE is rejected per policy.
- If a StAX provider silently skips DTDs without throwing, mark the test **failed for strict rejection** and adopt another blocking check or compliant provider.
- Zero mutable parser objects are shared concurrently across threads.

Explain the difference between **not resolving external entities** and **rejecting all DOCTYPEs**.

### Exercise 5 — Securing JAXB and the Spring-WS Message Factory

Generate SOAP `GetOrderRequest` classes from an XSD. Write two test groups:

1. Unit test with `SAXSource` using `SecureSaxFactory.newReader()` and JAXB unmarshalling.
2. HTTP integration test sending a SOAP Envelope with DOCTYPE to a real `MessageDispatcherServlet`.

Verify both reject the payload, yet **never conclude Group 1 substitutes for Group 2**. Include an XSD-valid positive control confirming endpoint mapping and marshalling work properly.

### Exercise 6 — `SchemaFactory` and XSLT Resource Loading

Create an XSD referencing a loopback include and an XSLT calling `document()` on loopback:

- Lock down `ACCESS_EXTERNAL_SCHEMA` and `ACCESS_EXTERNAL_STYLESHEET` per JAXP.
- Assert the local HTTP listener receives zero requests.
- Where real XSD imports are needed, implement a classpath-only allowlist resolver.
- Never switch settings to `"all"` just to pass tests.
- Verify production `PayloadTransformingInterceptor` uses the tested factory/URI policy.

### Exercise 7 — Non-Leaking SOAP Faults

Build an error handler intentionally returning parser exception messages in a **test-only implementation**. Run the no-leak test and observe it fail. Then replace it with the constant:

```text
Invalid SOAP request
```

Inspect the HTTP response body, SOAP Fault reason/detail, servlet error page, and captured application logs. On failure, print only **"sensitive marker leaked"** rather than echoing the canary verbatim.

**Question:** Why can an HTTP 500 occur before a Spring-WS exception resolver ever gets a chance to construct a SOAP Fault?

### Exercise 8 — Resource Limits and Performance

Pick small test budgets, e.g.:

```text
SOAP XML body: 256 KiB
Maximum XML depth: 64
Maximum request time: test-defined deadline
Maximum concurrent SOAP calls: scaled to test environment capacity
```

Write boundary tests at `limit - 1`, `limit`, and `limit + 1`. Measure:

1. Peak heap/GC.
2. Parse latency.
3. HTTP status and Fault category.
4. Stream/temp-resource cleanup.
5. Zero business side effects on rejection.

Never generate gigabyte inputs on CI to test a 256 KiB limit.

### Exercise 9 — Provider Upgrade Matrix

Suppose your team upgrades Spring Boot/Spring-WS and the JDK. Build a matrix comparing:

- Old vs new parser providers.
- Which security flags are supported?
- Is DOCTYPE still rejected?
- Are file/HTTP canaries accessed?
- Do paths/stack traces leak in HTTP/Faults/logs?
- Do valid SOAP requests still succeed?
- Are XSD/WSDL compatibility and WS-Security preserved?

Decide whether the release is cleared or blocked pending a security regression fix.

### Exercise 10 — Policy Design for Legacy Partners Using DTDs

A legacy partner requires internal DTDs and some internal entities yet **needs no external entities**. Propose two options:

1. Negotiate a contract upgrade to **eliminate DTDs**, keeping contract-first XSD.
2. If unavoidable, isolate a parser/provider accepting internal subsets under strict bounds, **blocking all external resolution**, with dedicated negative tests.

Explain remaining risks around entity expansion, parser complexity, compatibility, and maintenance cost. Never simply disable `disallow-doctype-decl` while leaving everything else unchanged.

## 26. Summary

**XML security testing must prove two invariants simultaneously: the parser performs no dangerous actions, and the system leaks no internal details via responses, SOAP Faults, or observability.** Asserting an exception alone or toggling one JAXP feature is insufficient.

In Spring Web Services, XML can be processed across **the message factory, DOM/SAX/StAX, JAXB, XSD validation, and XSLT** before business logic runs. Enforce **fail-closed** policies on every parser and provider: reject DTDs when unneeded by the contract, forbid external entities/DTDs/schemas/stylesheets resolution, bound size/depth/resources, and never trust inbound XML even when TLS/mTLS or WS-Security is configured.

**A well-targeted practical test suite** combines positive controls, synthetic `@TempDir` canary files, counting loopback HTTP listeners, small bounded boundary inputs, real HTTP integration tests against `MessageDispatcherServlet`, and assertions of zero business side effects. Inspect **HTTP responses, SOAP Faults, logs, traces, and metrics** to prevent leaking paths, canaries, or stack traces, classifying errors with safe codes aligned to WSDL/Fault policy.

Keep **XSD/WSDL as the contract**, **JAXB and endpoints** handling business data only after XML verification, **interceptors and SOAP clients** following policy, and **TLS, WS-Security, and certificates** guarding their respective layers. Only when all layers are verified and negative tests re-run after every JDK/provider upgrade does an enterprise SOAP system have real evidence that dangerous XML is rejected **without leaking system internals**.

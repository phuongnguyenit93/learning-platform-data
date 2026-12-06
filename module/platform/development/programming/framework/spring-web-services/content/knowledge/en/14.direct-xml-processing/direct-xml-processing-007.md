# Applying XSLT to Transform Data Between Contract Formats

## 1. Problem: Two SOAP Contracts for the Same Business Logic with Different XML Structures

An enterprise deploys an order-intake service with **Spring Web Services (Spring-WS)** using a **contract-first** approach. The new system publishes XSD/WSDL v2 with operation `SubmitOrder`, while a long-standing partner still sends messages conforming to contract v1 with operation `PlaceOrder`. Both messages express the same business intent yet have **different QNames, element names, and data groupings**.

For example, the legacy partner sends `PlaceOrderRequest`:

```xml
<old:PlaceOrderRequest xmlns:old="urn:example:orders:legacy:v1">
  <old:orderReference>EXT-1001</old:orderReference>
  <old:items>
    <old:item>
      <old:productId>SKU-01</old:productId>
      <old:qty>2</old:qty>
    </old:item>
    <old:item>
      <old:productId>SKU-02</old:productId>
      <old:qty>1</old:qty>
    </old:item>
  </old:items>
</old:PlaceOrderRequest>
```

The new application standardizes on the canonical payload `SubmitOrderRequest`:

```xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:canonical:v2">
  <ord:externalOrderRef>EXT-1001</ord:externalOrderRef>
  <ord:lines>
    <ord:line>
      <ord:productCode>SKU-01</ord:productCode>
      <ord:quantity>2</ord:quantity>
    </ord:line>
    <ord:line>
      <ord:productCode>SKU-02</ord:productCode>
      <ord:quantity>1</ord:quantity>
    </ord:line>
  </ord:lines>
</ord:SubmitOrderRequest>
```

Rather than forcing the partner to rewrite its client immediately or writing verbose manual DOM traversal, we can use **XSLT (Extensible Stylesheet Language Transformations)** to convert legacy contract XML into the canonical form, then process it with the same application service. On the way back, another XSLT transforms the canonical response into the structure expected by the legacy client.

In the **SPRING_WEB_SERVICES** module, this lesson belongs to the **Direct XML Processing** chapter. It connects XSLT with XSD/WSDL design, JAXB, SOAP endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. Focus stays on **transforming XML document structure**, never treating XSLT as a replacement for domain logic, authorization, or business transactions.

**After this lesson, you will be able to:**

1. Decide when to use XSLT instead of a JAXB mapper or Java DOM/SAX/StAX.
2. Write XSLT 1.0 stylesheets to rename elements, restructure lists, and switch contract namespaces.
3. Use JAXP `TransformerFactory`, `Templates`, `Transformer`, `Source`, and `Result` in Java/Spring-WS.
4. Build a request/response translation boundary while still publishing the right WSDL and SOAP Faults per version.
5. Control `document()`, external DTDs, `xsl:include/import`, XML parsers, memory usage, and data-loss risks.
6. Build test suites verifying XSD compliance before/after transformation and SOAP interoperability.

## 2. What Is XSLT and Which SOAP Layer Does It Transform?

XSLT is a declarative XML-based language. A **stylesheet** describes rules that select input nodes using **XPath** and construct a new output tree. XSLT can copy, rename, sort, filter, or aggregate parts of an XML document, depending on the XSLT version and processor capabilities.

In Spring-WS, we usually want to transform **the payload inside the SOAP Body**, not rebuild the entire Envelope manually. Spring-WS and the message factory manage the SOAP protocol; XSD/WSDL define payload shapes and operations.

```mermaid
flowchart LR
    A["SOAP client v1"] --> B["Spring-WS: Envelope / Header / Body"]
    B --> C["Verify security and validate v1"]
    C --> D["XSLT v1 → canonical XML v2"]
    D --> E["Validate v2; map to application command"]
    E --> F["Application service"]
    F --> G["Generate canonical XML response v2"]
    G --> H["XSLT v2 → response v1"]
    H --> I["Validate response v1"]
    I --> J["Spring-WS: SOAP response / Fault v1"]
```

Key architectural points:

- **Contract v1** keeps its legacy request/response QNames and WSDL binding for legacy clients.
- **Contract v2** defines canonical QNames/schemas for the internal system.
- **XSLT** converts XML between two agreed representations; it does not create authorization, idempotency, or consistency on its own.
- **SOAP Headers** may carry WS-Security, correlation IDs, or WS-Addressing. When transforming only the payload, never tamper with Headers arbitrarily; check signature and policy constraints at the SOAP layer.
- **SOAP Envelope version** (SOAP 1.1 vs. 1.2) belongs to the message factory/WSDL binding, not changing XML prefixes inside XSLT.

### 2.1. XSLT Compared to Other Transformation Approaches

| Approach | Best Suited When | Trade-Offs to Consider |
|---|---|---|
| **XSLT** | Input/output XML have well-defined structure, many rename/grouping/branching rules, and mapping should be versioned independently of Java | Easy to get XPath/namespaces wrong; stylesheets can access external resources unless locked down; debugging requires golden XML |
| **JAXB + Java mapper** | Domain objects, business validation, and complex currency/date/enum semantics are needed | Generates many DTOs per schema; requires writing and maintaining mapper code |
| **DOM** | Adjusting a few nodes, random access, and low-level Java logic | Traversal/mutation code gets verbose; high memory footprint |
| **SAX/StAX** | Very large XML streams requiring sequential reads or near-streaming transforms | Hard to reorganize data spanning multiple branches; must verify stream and framework limits |
| **XSLT 2.0/3.0** | Grouping, richer functions, complex text/date handling | Not guaranteed out of the box by standard JAXP/JDK; requires choosing and testing a processor (e.g., Saxon) |

**Rule of thumb:** if you only need to convert `xs:dateTime` to `Instant` or combine amount and currency into a `Money` domain object, a Java mapper is usually clearer. If you need to restructure dozens of elements between two XML contracts, XSLT eliminates substantial boilerplate. Never turn an authorization or payment workflow into a chain of XSLT templates.

## 3. Foundations: XSLT, XPath, Namespaces, and QNames

An XSLT 1.0 stylesheet takes this form:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:old="urn:example:orders:legacy:v1"
    xmlns:ord="urn:example:orders:canonical:v2"
    exclude-result-prefixes="old">

  <xsl:output method="xml" encoding="UTF-8" indent="yes"/>

  <xsl:template match="/">
    <!-- Select input root, then build output structure. -->
  </xsl:template>
</xsl:stylesheet>
```

Key elements to remember:

| Element | Purpose |
|---|---|
| `xsl:stylesheet` / `xsl:transform` | Root element of the stylesheet and XSLT version |
| `xmlns:xsl` | Reserved namespace for XSLT instructions |
| `xmlns:old` | Prefix used in XPath to reference the **input namespace URI** |
| `xmlns:ord` | Prefix used when emitting **output elements in namespace v2** |
| `xsl:template match="/"` | Rule starting at the document root |
| `xsl:value-of select="..."` | Extracts string value of a node and XML-escapes text output |
| `xsl:for-each` | Loops over a node-set selected by XPath |
| `xsl:choose` / `xsl:when` | Conditional XML output branching |
| `exclude-result-prefixes` | Suppresses emitting XPath-only namespace declarations unnecessarily |

### 3.1. XML Prefixes Are Not Element Identity

These two elements have the exact same QName:

```xml
<a:PlaceOrderRequest xmlns:a="urn:example:orders:legacy:v1"/>
<legacy:PlaceOrderRequest xmlns:legacy="urn:example:orders:legacy:v1"/>
```

XPath `old:PlaceOrderRequest` in the stylesheet still matches because `old` is bound to the same **namespace URI**, regardless of whether input uses `a` or `legacy`.

**Common trap:** `select="PlaceOrderRequest/items/item"` selects elements with **no namespace** under standard XPath 1.0 rules, so it fails to match XML in namespace v1. Declare a prefix and write `old:PlaceOrderRequest/old:items/old:item`.

### 3.2. Default Namespaces in Stylesheets

If a literal result element is placed in namespace v2, it carries the v2 QName; using `xmlns:ord` vs. a default namespace declaration is purely syntactic and does not change the URI. However, **unprefixed names in XPath 1.0 do not inherit the stylesheet's default namespace**. To prevent confusion, examples in this lesson use explicit prefixes `old` for input and `ord` for output.

### 3.3. Choosing an XSLT Version Based on Processor

XSLT processors bundled with standard JAXP/JDK implementations support **XSLT 1.0**. Features like `xsl:for-each-group`, `format-dateTime`, sequences, and XPath 2.0/3.x require a **supporting processor**; you cannot just write `version="3.0"` and expect every JVM's `TransformerFactory.newInstance()` to understand it.

For enterprise integrations, document in deployment specs: XSLT version, approved processor, library version, security options, test results, and how stylesheets are compiled. Avoid letting `classpath` order pick a random provider.

## 4. Establishing a Mapping Table Before Writing XSLT

Draft a field-by-field mapping between v1 and v2:

| Contract v1 Field | Contract v2 Field | Rule |
|---|---|---|
| `old:PlaceOrderRequest` | `ord:SubmitOrderRequest` | Change root QName; preserve order-submission intent |
| `old:orderReference` | `ord:externalOrderRef` | Copy reference verbatim; do not coerce to number |
| `old:items/old:item` | `ord:lines/ord:line` | Each v1 item creates exactly one v2 line |
| `old:productId` | `ord:productCode` | Copy SKU without performing lookup translation |
| `old:qty` | `ord:quantity` | Copy positive integer per XSD |
| `ord:SubmitOrderResponse` | `old:PlaceOrderResponse` | Map receipt code and status per agreed vocabulary |

**Academic assumption of this example:** both contracts share the same semantics for product codes and quantities, and response states in v1 and v2 share values such as `RECEIVED`. If real systems use differently defined states, document a state-mapping table including unmappable cases instead of copying blindly.

Rules you **must not invent in a stylesheet without agreement**:

- Generating a fresh `clientRequestId` per retry, breaking command idempotency.
- Hardcoding `currency=USD` when the legacy contract does not guarantee currency.
- Converting offset-less timestamps to UTC using the server's local timezone.
- Truncating numbers, rounding `BigDecimal`, or dropping invalid lines to turn a bad request into a passing one.
- Relying on `orderReference` for authorization: identity must come from authentication/authorization.

If a new required field in v2 has no source data in v1, that is a **contract design issue**, not an XSLT trick. Resolve it via authenticated application metadata, a documented business default, or asking the partner to upgrade versions.

## 5. XSLT 1.0 Converting a v1 Request to Canonical XML v2

Assume `legacy-to-canonical-order.xsl` lives on the application classpath. Below is a full example that changes the root, restructures line items, and preserves namespaces:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:old="urn:example:orders:legacy:v1"
    xmlns:ord="urn:example:orders:canonical:v2"
    exclude-result-prefixes="old">

  <xsl:output method="xml" encoding="UTF-8"
              omit-xml-declaration="yes" indent="yes"/>

  <xsl:template match="/">
    <xsl:choose>
      <xsl:when test="old:PlaceOrderRequest">
        <ord:SubmitOrderRequest>
          <ord:externalOrderRef>
            <xsl:value-of
                select="old:PlaceOrderRequest/old:orderReference"/>
          </ord:externalOrderRef>
          <ord:lines>
            <xsl:for-each
                select="old:PlaceOrderRequest/old:items/old:item">
              <ord:line>
                <ord:productCode>
                  <xsl:value-of select="old:productId"/>
                </ord:productCode>
                <ord:quantity>
                  <xsl:value-of select="old:qty"/>
                </ord:quantity>
              </ord:line>
            </xsl:for-each>
          </ord:lines>
        </ord:SubmitOrderRequest>
      </xsl:when>
      <xsl:otherwise>
        <xsl:message terminate="yes">
          Unexpected contract root
        </xsl:message>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
</xsl:stylesheet>
```

Explanation:

1. `test="old:PlaceOrderRequest"` verifies the document root matches the v1 QName. If an unexpected root arrives, `xsl:message terminate="yes"` aborts transformation instead of producing an empty document that looks successful.
2. `xsl:value-of` extracts text and XML-escapes special characters when writing output. It **does not check lengths or numeric ranges**; XSD or application logic must do that.
3. `xsl:for-each` generates one `ord:line` per `old:item`, preserving input node order unless sorted otherwise.
4. `ord:*` elements sit in namespace v2; XSLT does not touch the SOAP Envelope because the input is designed as a **payload fragment**.
5. If `old:items` has zero items, the stylesheet emits `<ord:lines/>`; that may be **XSD-invalid** if v2 requires at least one line. Always validate v1 before transforming and v2 afterward.

### 5.1. Expected Output

The input from Section 1 becomes:

```xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:canonical:v2">
  <ord:externalOrderRef>EXT-1001</ord:externalOrderRef>
  <ord:lines>
    <ord:line>
      <ord:productCode>SKU-01</ord:productCode>
      <ord:quantity>2</ord:quantity>
    </ord:line>
    <ord:line>
      <ord:productCode>SKU-02</ord:productCode>
      <ord:quantity>1</ord:quantity>
    </ord:line>
  </ord:lines>
</ord:SubmitOrderRequest>
```

Depending on the processor, output whitespace and namespace declaration placement may vary while preserving QNames. In tests, compare **XML values and structure** rather than exact character strings.

### 5.2. Preventing Built-in Template Rules from Swallowing Data Errors

XSLT defines *built-in template rules* that traverse nodes and emit text even when no explicit template matches. In contract transformations, if an unexpected root produces just raw text nodes or an empty document, bugs become hard to spot.

Therefore:

- Assert the expected root QName.
- Validate against schemas before and after transformation.
- Test XML with wrong roots, namespaces, and cardinalities.
- Never treat `transform(...)` finishing without an exception as proof that the output is contract-valid.

## 6. Converting a v2 Response Back to Legacy v1 Format

A backward-compatible endpoint must return **responses conforming to the legacy contract**. If internal processing produces canonical `SubmitOrderResponse` v2, a reverse stylesheet converts the response.

Suppose the canonical response is:

```xml
<ord:SubmitOrderResponse xmlns:ord="urn:example:orders:canonical:v2">
  <ord:orderId>ORD-9001</ord:orderId>
  <ord:state>RECEIVED</ord:state>
</ord:SubmitOrderResponse>
```

And the v1 client expects:

```xml
<old:PlaceOrderResponse xmlns:old="urn:example:orders:legacy:v1">
  <old:receiptCode>ORD-9001</old:receiptCode>
  <old:processingState>RECEIVED</old:processingState>
</old:PlaceOrderResponse>
```

Stylesheet `canonical-to-legacy-response.xsl`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:ord="urn:example:orders:canonical:v2"
    xmlns:old="urn:example:orders:legacy:v1"
    exclude-result-prefixes="ord">

  <xsl:output method="xml" encoding="UTF-8"
              omit-xml-declaration="yes"/>

  <xsl:template match="/">
    <xsl:choose>
      <xsl:when test="ord:SubmitOrderResponse">
        <old:PlaceOrderResponse>
          <old:receiptCode>
            <xsl:value-of select="ord:SubmitOrderResponse/ord:orderId"/>
          </old:receiptCode>
          <old:processingState>
            <xsl:value-of select="ord:SubmitOrderResponse/ord:state"/>
          </old:processingState>
        </old:PlaceOrderResponse>
      </xsl:when>
      <xsl:otherwise>
        <xsl:message terminate="yes">Unexpected response root</xsl:message>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
</xsl:stylesheet>
```

**Business constraint:** this example is valid only if `old:processingState` and `ord:state` share compatible vocabularies and meanings. If v1 does not recognize a new value like `CANCELLATION_PENDING`, copying blindly breaks legacy clients. Define an explicit mapping table and test every state, or version the contract when semantics cannot be preserved.

**Never assume transformations are automatically "round-trip invertible".** Request v1 → v2 and response v2 → v1 are two independent stylesheets with distinct rule sets. XSLT has no automatic mathematical inverse: dropped, aggregated, or normalized fields cannot be magically recovered.

## 7. JAXP: `TransformerFactory`, `Templates`, and `Transformer`

In Java, the standard JAXP API for XSLT lives in `javax.xml.transform.*`. These interfaces remain in `javax.xml.transform` on modern JDKs even when Spring-WS/JAXB use `jakarta.*` namespaces.

| JAXP Type | Responsibility | Recommended Lifecycle |
|---|---|---|
| `TransformerFactory` | Selects processor, configures policy, compiles stylesheets | Create/configure at startup |
| `Templates` | Compiled stylesheet used to spawn transformers | Cache and reuse across requests |
| `Transformer` | Executes one transform; holds per-invocation parameters and state | **Create fresh per request**; never share across threads |
| `Source` | Transform input: `DOMSource`, `SAXSource`, `StreamSource` | Depends on origin and stream lifecycle |
| `Result` | Output target: `DOMResult`, `SAXResult`, `StreamResult` | Chosen by downstream consumer |
| `URIResolver` | Customizes URI resolution in stylesheets/`document()` | Use only with a trusted resource allowlist |

A compiled `Templates` instance is designed to be thread-safe for concurrent reuse, whereas `Transformer` is stateful: `setParameter`, output properties, and error listeners can vary per request. Never store a singleton `Transformer` and invoke it concurrently from multiple endpoints.

### 7.1. Choosing `Source` and `Result`

| Pair | When Suitable | Trade-Offs |
|---|---|---|
| `StreamSource → StreamResult` | Transforming from/to XML streams or writers | Input stream is single-use; processor may still buffer internally |
| `DOMSource → DOMResult` | Need to inspect result nodes, validate, unmarshal, or pass to Spring-WS | Materializes result tree in memory |
| `SAXSource → SAXResult` | Configured SAX parser/handler pipeline avoiding some DOM copies | XSLT processor is not guaranteed to stream record-by-record |
| Spring-WS `Source` payload → `DOMResult` | Endpoint transforms payload directly before JAXB or response | Ensure payload `Source` is consumed only once |

`StreamSource` or `SAXSource` does not guarantee full streaming XSLT execution: the processor may still build an internal tree due to global XPath queries, sorting, or multi-branch references. Benchmark real memory usage for large payloads.

## 8. Writing a Safe, Reusable XSLT Transformation Service

In real applications, **compile stylesheets from the classpath at startup**, block external resource access, cache `Templates`, and spawn a fresh `Transformer` per call.

The example below demonstrates a dedicated Spring service for both transformation directions:

```java
package com.example.orders.soap.transform;

import java.io.IOException;
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.Source;
import javax.xml.transform.Templates;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerConfigurationException;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;
import org.w3c.dom.Document;
import org.w3c.dom.Node;

@Component
public final class OrderContractXslt {
    private final Templates requestStylesheet;
    private final Templates responseStylesheet;

    public OrderContractXslt() {
        this.requestStylesheet = compile(
                "xslt/legacy-to-canonical-order.xsl");
        this.responseStylesheet = compile(
                "xslt/canonical-to-legacy-response.xsl");
    }

    private static Templates compile(String classpathLocation) {
        TransformerFactory factory = TransformerFactory.newInstance();
        try {
            factory.setFeature(
                    XMLConstants.FEATURE_SECURE_PROCESSING, true);
            // Reject external DTDs, xsl:include/import, and external stylesheets.
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        } catch (TransformerConfigurationException
                 | IllegalArgumentException ex) {
            // If the provider cannot enforce policy, refuse to run unprotected.
            throw new IllegalStateException(
                    "XSLT provider does not support required security", ex);
        }

        var resource = new ClassPathResource(classpathLocation);
        try (InputStream input = resource.getInputStream()) {
            StreamSource stylesheet = new StreamSource(input);
            return factory.newTemplates(stylesheet);
        } catch (IOException | TransformerConfigurationException ex) {
            throw new IllegalStateException(
                    "Cannot compile approved XSLT: " + classpathLocation, ex);
        }
    }

    public DOMSource legacyToCanonical(Source legacyPayload) {
        return transform(requestStylesheet, legacyPayload);
    }

    public DOMSource canonicalToLegacyResponse(Source canonicalPayload) {
        return transform(responseStylesheet, canonicalPayload);
    }

    private static DOMSource transform(Templates stylesheet, Source input) {
        try {
            Transformer transformer = stylesheet.newTransformer();
            DOMResult result = new DOMResult();
            transformer.transform(input, result);

            Node node = result.getNode();
            if (!(node instanceof Document document)
                    || document.getDocumentElement() == null) {
                throw new IllegalStateException(
                        "XSLT did not create a document element");
            }
            return new DOMSource(document.getDocumentElement());
        } catch (TransformerException ex) {
            throw new ContractTransformationException(
                    "Contract XML conversion failed", ex);
        }
    }
}
```

The application must define `ContractTransformationException` (for example, a dedicated runtime exception) and map it via an exception resolver. The code uses **`DOMResult`**, which suits small/medium messages; for heavy payloads, profile memory or choose another architecture.

**Runtime assumptions:** the class expects both stylesheets on the classpath with no `xsl:include/import` or `document()`. If including other files is genuinely necessary, use a resolver restricted to signed/vetted resources—never simply remove `ACCESS_EXTERNAL_STYLESHEET` to permit arbitrary URLs.

### 8.1. Why Compile Once at Startup and Create a Transformer per Request?

- `newTemplates(...)` parses and compiles the stylesheet—avoid repeating that on every SOAP request.
- `Templates` can be safely shared across requests/threads.
- `newTransformer()` creates an isolated execution instance so mutable parameters, context, and output state never leak.
- If a stylesheet is broken or the provider lacks security features, startup fails immediately instead of serving requests unprotected.

### 8.2. Never Use a Singleton `Transformer`

Anti-pattern:

```java
// DO NOT DO THIS in a singleton Spring component:
private Transformer sharedTransformer;

public Source transform(Source input) {
    sharedTransformer.setParameter("tenant", currentTenant);
    // Another request could overwrite parameter right before transform().
    ...
}
```

A `Transformer` can be configured with per-call parameters, yet must never be shared without proper isolation. The clean pattern: cache `Templates`, spawn a local `Transformer` per invocation.

## 9. Integrating XSLT at a Spring-WS Endpoint

Spring-WS lets endpoints process payloads directly via `javax.xml.transform.Source`, rather than unmarshalling every request directly into generated JAXB classes. This makes sense when **XML must be reshaped before Java mapping**.

### 9.1. Legacy-Contract Endpoint

Architectural sketch for the legacy `PlaceOrder` operation:

```java
package com.example.orders.soap.endpoint;

import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class LegacyOrderEndpoint {
    private static final String NS =
            "urn:example:orders:legacy:v1";

    private final OrderContractXslt xslt;
    private final CanonicalOrderRequestReader requestReader;
    private final OrderApplicationService orderService;
    private final CanonicalOrderResponseWriter responseWriter;

    public LegacyOrderEndpoint(
            OrderContractXslt xslt,
            CanonicalOrderRequestReader requestReader,
            OrderApplicationService orderService,
            CanonicalOrderResponseWriter responseWriter) {
        this.xslt = xslt;
        this.requestReader = requestReader;
        this.orderService = orderService;
        this.responseWriter = responseWriter;
    }

    @PayloadRoot(namespace = NS, localPart = "PlaceOrderRequest")
    @ResponsePayload
    public Source placeOrder(@RequestPayload Source legacyPayload) {
        Source canonicalRequest = xslt.legacyToCanonical(legacyPayload);
        SubmitOrderCommand command = requestReader.read(canonicalRequest);
        OrderReceipt receipt = orderService.submit(command);
        Source canonicalResponse = responseWriter.write(receipt);
        return xslt.canonicalToLegacyResponse(canonicalResponse);
    }
}
```

This is an **architectural skeleton**; `CanonicalOrderRequestReader`, `OrderApplicationService`, `CanonicalOrderResponseWriter`, `SubmitOrderCommand`, and `OrderReceipt` are defined by the project. In a real implementation:

1. An interceptor/validator checks `PlaceOrderRequest` against **legacy XSD v1** and security policies upfront.
2. `OrderContractXslt` converts the request into canonical `SubmitOrderRequest` v2.
3. `CanonicalOrderRequestReader` validates the output against **canonical XSD v2**, then unmarshals via JAXB and maps to the domain command.
4. `OrderApplicationService` enforces authorization, idempotency, and business rules (never inside the stylesheet).
5. `CanonicalOrderResponseWriter` emits schema-valid `SubmitOrderResponse` v2 XML.
6. XSLT transforms the canonical response back to `PlaceOrderResponse` v1; validate the final response against the **legacy XSD** before returning it.

**Warning:** write only the XML payload into `@ResponsePayload Source`. Never emit `<soap:Envelope>` in XSLT, or you risk nesting an Envelope inside the Body. The Spring-WS message factory builds the Envelope, HTTP `Content-Type`, and SOAP Faults per the configured SOAP version.

### 9.2. When Should You Still Use JAXB Directly?

A pure v2 endpoint keeps the clean signature:

```java
@PayloadRoot(
    namespace = "urn:example:orders:canonical:v2",
    localPart = "SubmitOrderRequest")
@ResponsePayload
public SubmitOrderResponse submit(
        @RequestPayload SubmitOrderRequest request) {
    // Map JAXB DTO to domain, call application service,
    // return JAXB response per the same XSD v2.
}
```

New partners pay zero legacy-XSLT overhead. Both endpoints (v1 and v2) can share the same application service while isolating XML contract rules and mapping at the boundary.

**One module does not have to host both endpoints.** You can place a compatibility gateway/adapter in front of the core application, provided contract ownership, retries, correlation, and security across both tiers are explicitly defined.

### 9.3. XSLT in a SOAP Client

A Java application consuming SOAP from a legacy system can also apply XSLT in its **outbound adapter**:

```mermaid
flowchart LR
    A["Canonical application command"] --> B["Build canonical XML"]
    B --> C["XSLT → partner request"]
    C --> D["WebServiceTemplate / SOAP client"]
    D --> E["Partner legacy SOAP"]
    E --> F["Legacy SOAP response"]
    F --> G["XSLT → canonical response"]
    G --> H["Validate, JAXB/domain mapper"]
```

When a client sends `Source` instead of a JAXB object, use Spring-WS `Source` send APIs or message callbacks as appropriate. `WebServiceTemplate` still requires endpoint URL, binding `SOAPAction`, SOAP 1.1/1.2, TLS/truststore, WS-Security, and Fault handling. XSLT only produces a compatible payload—**it does not send HTTP requests**.

If both contracts allow generating JAXB from WSDL, a Java mapper between the two DTO models can be easier to maintain for small payloads. Base the choice on rule volume and contract stability, not simply avoiding Java code.

## 10. XSD Validation Before and After Transformation

A stylesheet can emit **well-formed** XML that is still **XSD-invalid**. Examples:

- Input has `old:qty=0` where XSD v1 requires a positive integer.
- XSLT builds `ord:line` missing `ord:productCode`.
- Output has the right QName but reverses `xs:sequence` element order.
- Response v2 returns `RETRYING`, which is absent from v1's enum.
- A new required field in v2 does not exist in v1.

Therefore, the pipeline needs two explicit checks:

```text
SOAP v1 body
  → validate with legacy-order-v1.xsd
  → XSLT legacy-to-canonical-order.xsl
  → validate with canonical-order-v2.xsd
  → JAXB / application service

canonical response
  → validate with canonical-order-v2.xsd
  → XSLT canonical-to-legacy-response.xsl
  → validate with legacy-order-v1.xsd
  → SOAP response v1
```

### 10.1. Separating XML Validation from Business Validation

| Check | Example | Where Is It Enforced? |
|---|---|---|
| Syntax and namespaces | Request QName matches v1/v2 | Parser and XSD validation |
| Structure and value types | At least one line; positive `quantity` | XSD and facets |
| Lossless mapping | One `old:item` yields exactly one `ord:line` | Unit / golden XML tests for XSLT |
| Partner authorization | Partner A cannot view Partner B's order | Application / security context |
| Idempotency | Re-sending the same request does not create duplicate orders | Business service and persistence |
| Money/time precision | No silent unit, rounding, or timezone shifts | Contract, mapper/domain, and boundary tests |

XSLT does not replace authorization. Even after XML transforms and validates cleanly, the server must authenticate and check whether the actor may run that operation on that data.

### 10.2. JAXP `SchemaFactory` and Trusted XSD Sources

When validating output XML in Java, use `javax.xml.validation.SchemaFactory` and disable external resource access:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.springframework.core.io.ClassPathResource;

public final class CanonicalSchemaValidation {
    private final Schema schema;

    public CanonicalSchemaValidation() throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        try (InputStream xsd = new ClassPathResource(
                "contracts/orders/v2/canonical-order.xsd").getInputStream()) {
            schema = factory.newSchema(new StreamSource(xsd));
        }
    }

    public void validate(Source payload) throws Exception {
        Validator validator = schema.newValidator();
        validator.validate(payload);
    }
}
```

`Schema` can be reused; `Validator` is stateful so create a fresh instance per check. This snippet assumes the XSD has no external `xs:include/import`. With multi-file schemas, use controlled resource resolution rather than opening general network access.

**Single-consumption `Source`:** if `Source` is a `StreamSource` or forward-only SAX stream, calling `validate(payload)` followed by `unmarshal(payload)` can fail with empty data. For multi-pass pipelines, use a suitable representation such as a memory-bounded `DOMSource`, or design a pipeline that constructs fresh sources from safe data.

## 11. XSLT Security: Stylesheets Are Executable Code with Resource Access

XSLT does more than "rename tags". Many processors can access external resources via:

- `document('https://...')` or URIs supplied from input.
- `xsl:include` / `xsl:import` loading external stylesheets.
- DTDs/external entities inside XML or stylesheets.
- Processor extension functions, sometimes capable of calling Java or accessing the filesystem/network.
- Unrestricted URI resolvers/catalogs.

Allowing clients to supply stylesheets—or letting stylesheets dereference URIs from untrusted payloads—exposes the app to **SSRF, local file disclosure, data exfiltration, and denial of service**.

### 11.1. Defensive Principles

1. **Run only organization-approved stylesheets packaged with the application.** Never accept arbitrary XSLT from SOAP requests or partner URLs without dedicated sandboxing and security review.
2. **Enable secure processing** and restrict `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_STYLESHEET` on `TransformerFactory`.
3. **Disallow remote includes/`document()`** when only internal mapping is needed. If includes are legitimate, enforce an allowlist/catalog pointing strictly to approved resources.
4. **Disable or restrict extension functions** using processor-specific controls where supported; JAXP secure processing does not guarantee disabling every extension in every engine.
5. **Harden inbound XML parsers**: block unnecessary DTDs/external entities and cap payload size, nesting depth, timeouts, node counts, and request rates.
6. **Protect secrets and SOAP content**: never pass private keys, tokens, or sensitive certificate data as XSLT parameters; log only diagnostic metadata.
7. **Test fail-closed behavior**: if a provider lacks a required security property, abort startup or switch to a verified processor—never swallow exceptions and run unprotected.

### 11.2. An Input `StreamSource` Does Not Automatically Block XXE

Passing a `StreamSource` built from untrusted XML lets the transformer pick its default underlying parser. Simply calling `new StreamSource(inputStream)` does not prove the parser blocks DTDs/external entities.

When parsing untrusted XML prior to XSLT, wrap a `SAXSource` with an `XMLReader` configured against external entities:

```java
import java.io.InputStream;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.transform.sax.SAXSource;

public final class SafeXmlSource {
    private SafeXmlSource() {}

    public static SAXSource fromUntrustedStream(InputStream input)
            throws Exception {
        SAXParserFactory factory = SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);

        XMLReader reader = factory.newSAXParser().getXMLReader();
        return new SAXSource(reader, new InputSource(input));
    }
}
```

**Portability note:** some feature URIs may be unsupported by certain parsers/providers. Under strict security policies, **fail closed** and test with DTD/external-entity payloads instead of catching and ignoring feature errors. Manage `InputStream` closing at the caller layer and cap message size before parsing.

For Spring-WS `@RequestPayload Source`, the message factory often already parsed the XML before reaching the endpoint. Security hardening must therefore start at **HTTP ingress / SOAP message factory / parser**—you cannot "patch XXE too late" solely inside endpoint XSLT code.

### 11.3. XSLT and WS-Security / XML Signatures

WS-Security signatures protect canonicalized XML in the SOAP Body and/or Headers. **Transforming the Body via XSLT alters signed nodes**, breaking signature verification if performed in the wrong order.

Proper inbound order:

```text
Receive SOAP
  → verify TLS/mTLS, WS-Security signature/timestamp per policy
  → verify request authorization
  → transform payload with XSLT
  → validate canonical XSD
  → execute business logic
```

On outbound messages, finish mapping and marshalling the payload **before** signing per WS-Security policy. Never modify signed content or trust unsigned data outside the signed region. Proper XML escaping via `xsl:value-of` **never replaces** signatures, authentication, or replay protection.

When handling SOAP Headers such as WS-Addressing `Action`, correlation IDs, or tenant IDs, use Spring-WS Header APIs/interceptors independently of payload XSLT. If a specialized gateway must transform the entire Envelope, design dedicated message-level security and test every policy.

## 12. XSLT Errors, SOAP Faults, and Handling Policies

Three error categories that are easy to conflate:

| Situation | Detection Layer | Recommended Response |
|---|---|---|
| Input XML violates schema v1 | Pre-transform XSD validation | Contract v1 invalid-request SOAP Fault |
| Root QName is not `PlaceOrderRequest` | Endpoint mapping or template root check | Reject; do not emit fake request/response |
| XSLT fails due to invalid input data | Converter/validation | Stable caller-error Fault if caller-caused |
| Broken/missing stylesheet or compile error | Application startup | Fail startup/deployment; accept no traffic |
| XSLT emits output violating schema v2 | Post-transform validation | Internal integration error; log redacted details, return server fault |
| v2 response state has no legacy mapping | Business compatibility policy | Never return a wrong state; apply published rule or proper Fault |
| Unauthorized or WS-Security failure | Security/authorization | Reject before any business side effect |
| DB/queue failure after valid conversion | Application/infrastructure | Appropriate SOAP Fault without leaking internals |

**Do not turn every `TransformerException` into "client sent bad XML".** It can stem from a misconfigured stylesheet, invalid input, or resource exhaustion; classify based on prior validation and failure stage.

Spring-WS provides `SoapFaultMappingExceptionResolver` and custom exception resolvers to map exceptions into SOAP Faults. If partners expect typed fault details, publish the fault XSD/WSDL on the binding and test with generated clients.

### 12.1. Never Emit SOAP Faults as Raw XML Strings from XSLT

Never use XSLT to generate:

```xml
<soap:Envelope>...<soap:Fault>...</soap:Fault></soap:Envelope>
```

and return it as `@ResponsePayload Source`. Spring-WS already manages the Envelope; doing so risks **nesting an Envelope inside the SOAP Body**. Let Spring-WS exception resolvers generate Faults matching SOAP 1.1/1.2 and your agreed policy.

## 13. Data Integrity, Timestamps, Currency, and Versioning

XSLT suits **semantics-preserving XML structural transformations**; monitor these sensitive data types closely:

### 13.1. Numbers and Currency

- `xs:decimal` represents exact decimal numbers. XSLT 1.0 uses floating-point numbers for many numeric operations; avoid arbitrary `number()` math on precision-sensitive currency.
- Simply renaming `<old:amount>149.50</old:amount>` to `<new:amount>149.50</new:amount>` with `xsl:value-of` preserves the lexical string cleanly; validate with XSD afterward.
- Currency conversions, tax rates, or rounding belong in `BigDecimal`/domain services using approved business rules (or a verified decimal-capable XSLT engine)—never assume XSLT 1.0 gives exact financial math.
- `149.5` and `149.50` are numerically equal yet lexically distinct; specify in the contract whether formatting or numeric value alone must be preserved.

### 13.2. Dates, Times, and Timezones

- `xs:date` is a calendar date, not an automatic UTC instant.
- `xs:dateTime` may omit offsets in XSD 1.0; only convert to `Instant` when the contract mandates offsets/`Z` or a documented timezone policy exists.
- Never turn `2026-11-27T09:30:00+07:00` into `2026-11-27T09:30:00Z` via string replacement; those values differ by 7 hours.
- XSLT 1.0 lacks XSLT 2.0/3.0 date/timezone functions; keep business date arithmetic in domain mappers.

### 13.3. Contract Evolution Can Break Stylesheets

If v2 adds a required `currency` field or a new status enum, older v1→v2 or v2→v1 stylesheets become incomplete. Treat XSLT as a **contract-versioned artifact**, not a generic "utility script".

Example layout:

```text
xslt/
  orders/
    legacy-v1-to-canonical-v2.xsl
    canonical-v2-to-legacy-v1-response.xsl
  payments/
    partner-a-v1-to-internal-v3.xsl
```

Version schemas, golden XMLs, and stylesheets together in source control; any XSD edit must trigger tests on affected mappings. Never patch production stylesheets without checking legacy consumers.

## 14. Performance and Operations: XSLT Is Not Automatically Streaming

Under high load, transformation CPU and memory can become significant:

| Cost | Cause | Optimization Direction |
|---|---|---|
| Compiling stylesheet per request | Repeated XSLT parse/compile | Cache `Templates` at startup |
| Concurrent shared `Transformer` | Shared mutable state/parameters | Create a fresh `Transformer` per invocation |
| SOAP/SAAJ tree and `DOMResult` | Many heap nodes and objects | Cap payload size, measure allocation, avoid long-lived copies |
| Multi-node XPath scans | Repeated tree traversals or global `//` | Use specific paths, profile on realistic data |
| XSLT sorting/grouping | Processor buffers data | Evaluate engine or paginate/batch the API |
| Chained XSLTs | Multiple intermediate trees/serializations | Consider merging steps while preserving tests and boundaries |
| Pre/post validation | Extra parse/traversal passes | Necessary for correctness; size capacity rather than blindly disabling |
| WS-Security canonicalization/signing | Extra hashing/transforms | Benchmark end-to-end on representative payloads |

**Distinguish throughput and latency:** 1 MB of raw XML does not occupy only 1 MB of heap after passing through SAAJ, XSLT, `DOMResult`, JAXB, and application DTOs. Never size concurrency from raw XML file size alone; benchmark heap/GC and enforce HTTP limits.

### 14.1. Never Build an Unbounded XSLT Cache

If supporting thousands of partners, never dynamically cache arbitrary stylesheets keyed by request-supplied IDs. That risks memory leaks or letting callers pick unauthorized stylesheets.

Maintain an explicit, reviewed mapping registry:

| Mapping Key | Stylesheet on Classpath | Contract |
|---|---|---|
| `orders:legacy-v1:request` | `legacy-to-canonical-order.xsl` | v1 request → v2 canonical |
| `orders:legacy-v1:response` | `canonical-to-legacy-response.xsl` | v2 canonical response → v1 |

Clients must never pass paths like `../../secrets.xml` or external URIs to pick a stylesheet. Any partner-specific customization must be server-configured and authenticated.

## 15. Testing XSLT and XML Contracts

### 15.1. Three Mandatory Test Levels

1. **XSLT unit tests:** feed concrete XML inputs to `Templates.newTransformer()`, asserting output root QName, field values, and cardinality.
2. **Schema/mapper integration tests:** validate input with XSD v1, output with XSD v2, unmarshal via real JAXB, and assert domain semantics.
3. **Spring-WS/interoperability tests:** send full SOAP Envelopes through the dispatcher, testing authentication, operation mapping, SOAP responses/Faults, WSDL, and cross-stack clients.

### 15.2. JUnit Example Testing Request Conversion

Assuming `OrderContractXslt` from Section 8 and a unit test supplying direct XML payloads:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.io.StringReader;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Element;

class OrderContractXsltTest {

    @Test
    void convertsLegacyOrderIntoCanonicalRequest() {
        String oldXml = """
            <old:PlaceOrderRequest
                xmlns:old="urn:example:orders:legacy:v1">
              <old:orderReference>EXT-1001</old:orderReference>
              <old:items>
                <old:item>
                  <old:productId>SKU-01</old:productId>
                  <old:qty>2</old:qty>
                </old:item>
              </old:items>
            </old:PlaceOrderRequest>
            """;

        OrderContractXslt xslt = new OrderContractXslt();
        DOMSource converted = xslt.legacyToCanonical(
                new StreamSource(new StringReader(oldXml)));
        Element root = (Element) converted.getNode();

        assertEquals("SubmitOrderRequest", root.getLocalName());
        assertEquals("urn:example:orders:canonical:v2",
                root.getNamespaceURI());
        assertEquals(1, root.getElementsByTagNameNS(
                "urn:example:orders:canonical:v2", "line").getLength());
        assertEquals("EXT-1001",
                root.getElementsByTagNameNS(
                    "urn:example:orders:canonical:v2",
                    "externalOrderRef").item(0).getTextContent().trim());
    }
}
```

This example uses Java text blocks (Java 15+) and standalone JAXB/XML testing. **Passing a transform test does not automatically prove XSD compliance**; add schema validation and multi-line/data assertions.

### 15.3. Golden XML and Negative Test Matrix

| Case | Input | What to Verify |
|---|---|---|
| Single-line happy path | `PlaceOrderRequest` with one `item` | Accurate v2 QName, reference, and quantity |
| Multi-line happy path | Two or more items | No dropped lines or unintended reordering |
| Different prefix | `old:` vs. `a:` with same namespace URI | XSLT produces equivalent output |
| Wrong namespace | Matching local name with wrong URI | Does not match the contract |
| Unexpected root | `CancelOrderRequest` fed to order stylesheet | Aborts transformation instead of returning empty XML |
| Missing `orderReference` | Invalid per XSD v1 | Rejected before business logic |
| Quantity `0` / negative | Violates XSD facets | Never silently coerced to `1` |
| SKU with `&amp;` / special chars | `SKU&amp;NEW` | Output stays well-formed; no XML injection |
| Unknown response state | `CANCELLATION_PENDING` absent in v1 | Mapped per policy or Fault; never copied wrongly |
| XSLT with `document()` | External URI | External access blocked per policy |
| XML with DTD/external entity | Untrusted payload | Parser/transport rejects safely |
| Signed SOAP Header | Signed Body | Verified before transform; new response signed per policy |
| Real v1 SOAP client | v1 WSDL and legacy payload | Client handles response/Fault without knowing canonical XML |

### 15.4. XML Tests Should Assert Structure Instead of Prefixes

Never write tests brittlely expecting:

```text
<ord:SubmitOrderRequest ...>
```

because another processor might serialize:

```text
<ns1:SubmitOrderRequest xmlns:ns1="urn:example:orders:canonical:v2">
```

Both share the exact same QName. Use XML-aware assertions (namespace URI + local name + values, plus schema validity). For documents requiring XML Signatures, verify signatures using a proper security library—never substitute text comparison for canonicalization.

## 16. Common Production Issues and Remedies

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| XSLT returns empty output | XPath missing namespace or template missed root | Check namespace URIs, add root check and negative tests |
| Output text right, QName wrong | Literal result element lacks v2 namespace | Use `ord:` bound to canonical URI and validate XSD |
| Server fails `@PayloadRoot` after transform | XSLT ran before/after mapping differently than expected | Mapping routes inbound v1 QName; transform at the proper boundary |
| JAXB fails to unmarshal output | Wrong root element, element order, or values | Validate XSD v2 and compare generated JAXB package |
| Legacy client fails to parse returned state | New enum copied without mapping | Review semantics, version, and test golden v1 responses |
| XSLT 2.0 fails on default JDK | Bundled processor supports only XSLT 1.0 | Stick to XSLT 1.0 or integrate a verified 2.0/3.0 engine |
| `TransformerException` after deploy | Stylesheet imports remote file or provider changed | Package static XSLT, pin engine, fail fast on startup |
| XXE / SSRF vulnerability | `document()`, external DTD, or untrusted stylesheet | Block external access, harden parsers, reject arbitrary XSLT |
| XML Signature invalid after transform | Signed Body was modified | Verify before transform; sign after building outbound payload |
| OutOfMemoryError | Multiple DOM trees, JAXB, and XSLT on huge payloads | Cap size/concurrency, benchmark, consider pagination |
| XSLT compiled on every request | `Templates` not cached | Compile at startup; spawn `Transformer` per request |
| XPath mishandles `&amp;` | Manual XML string concatenation/escaping | Use `xsl:value-of`/JAXP `Result`, never string markup assembly |
| XSD v2 changed without updating XSLT | Contract changes untested | Run contract tests in CI across all affected mappings |
| SOAP Fault nested inside Body | XSLT generated a full SOAP Envelope | Let Spring-WS exception resolvers manage Faults |
| XSLT succeeds yet business logic fails | Treating transform success as business validation | Call domain service with full auth, idempotency, and invariants |

## 17. Rollout Workflow in a Spring-WS Project

```mermaid
flowchart TD
    A["Approved v1/v2 contracts"] --> B["Draft mapping table and check semantics"]
    B --> C{"Can all fields map without losing meaning?"}
    C -->|No| D["Negotiate contract/explicit defaults or new version"]
    C -->|Yes| E["Write namespaced request/response XSLTs"]
    E --> F["Compile Templates + lock down external access"]
    F --> G["Validate input/output XSDs"]
    G --> H["Spring-WS adapter: Source ↔ JAXB/domain"]
    H --> I["Enforce identity, auth, idempotency, Faults"]
    I --> J["Unit/golden XML + SOAP interop + security tests"]
    J --> K["Benchmark, release, and version"]
```

Practical rollout plan:

1. **Lock both contracts:** maintain versioned v1 and v2 XSD/WSDL files, defining operations and SOAP Faults.
2. **Document mapping table:** root QNames, field paths, cardinality, enums, precision, timezones, null/nil, and unmappable values.
3. **Pick the right tool:** XSLT 1.0 for straightforward structural reshaping; stronger engines or Java mappers for complex numeric/date logic.
4. **Write independently testable stylesheets:** namespace-aware XPath, explicit handling for unexpected roots, zero external fetches.
5. **Build the transformation service:** compile `Templates` at startup, create per-request `Transformer`s, restrict stylesheet origins.
6. **Place transforms at the SOAP boundary:** `@RequestPayload Source` for legacy, map into JAXB/domain, return legacy payload via `@ResponsePayload Source`.
7. **Validation and security:** validate input/output against their respective schemas, verify WS-Security before altering the Body, and keep HTTPS/certs and application authorization intact.
8. **Test negative cases:** unexpected roots, wrong namespaces, DTDs, external URIs, unsupported states, oversized payloads, and SOAP Faults.
9. **Test interoperability:** verify both v1 and v2 clients handle WSDL, URLs, SOAP bindings, responses, and typed faults.
10. **Observe and version:** monitor mapping failures, schema rejections, latency, and heap; never alter XSLT without contract review.

### Production Readiness Checklist

- [ ] Input and output XSD/WSDLs are versioned separately and agreed with clients.
- [ ] Field-level mapping docs and rules for unmappable values exist.
- [ ] XSLT transforms only the required payload without inadvertently modifying SOAP Envelope or Headers.
- [ ] XPath uses exact namespace URIs, independent of producer prefixes.
- [ ] `TransformerFactory` restricts external DTDs/stylesheets and processor extensions.
- [ ] Inbound XML parsers block DTDs/external entities/XXE per policy, with size limits and timeouts.
- [ ] `Templates` is compiled/cached properly; `Transformer` is instantiated per call.
- [ ] Both pre-transform and post-transform XML are validated against their XSDs.
- [ ] Domain layer still enforces authorization, idempotency, decimal precision, and timezones.
- [ ] Safe SOAP Fault mapping and properly ordered WS-Security signature verification are in place.
- [ ] Golden XML tests, partner tests, benchmarks, and versioning plans are complete.

## 18. Practice Exercises

### Exercise A — Converting a v1 Request to v2

Using the input XML from Section 1 and the stylesheet from Section 5:

1. Run the transformation with JAXP `TransformerFactory` and verify the v2 root QName.
2. Add three line items; confirm none are dropped and quantities stay intact.
3. Change the input prefix from `old` to `abc` while keeping the namespace URI; prove the semantic output is unchanged.
4. Change the input namespace URI to another value; verify the transformation rejects it.
5. Add XSD validation ensuring both v1 input and v2 output are valid.

### Exercise B — Handling Response States

Suppose v1 accepts only `RECEIVED`, `CONFIRMED`, and `REJECTED`, while v2 adds `CANCELLATION_PENDING`. Draft a complete mapping table specifying when to map to a legacy state and when to return an explicit error. Why could arbitrarily mapping it to `CONFIRMED` cause severe business consequences?

### Exercise C — Designing a Compatibility Endpoint

Create `LegacyOrderEndpoint` accepting `@RequestPayload Source` for the v1 QName. Keep the application service receiving JAXB-independent commands. Apply v1→v2 XSLT on requests and v2→v1 XSLT on responses. Test:

- Valid v1 request → valid v1 response.
- Schema/namespace-invalid request → contract-compliant Fault.
- Unauthenticated partner → application service does not run.
- Command retry after timeout → handled by application-defined idempotency.

### Exercise D — Hardening XSLT

Write a test stylesheet containing `document('file:///...')` or an external URL in an isolated test environment **with no real secrets**. Verify the external-access policy blocks the fetch. Configure a SAX parser to reject DTDs/external entities and prove that when a provider lacks a required feature, the app fails closed rather than silently running unprotected.

### Exercise E — Benchmarking and Architectural Decisions

Generate payloads with 100, 1,000, and 10,000 line items. Compare latency and heap across:

- XSLT with `DOMResult` + JAXB.
- Direct Java mapper from v1 generated DTOs to v2 commands.
- A streaming approach where applicable.

Explain the costs of stylesheet compilation, validation, SAAJ trees, XML Signatures, and concurrency. Propose batching/pagination if messages grow too large—never conclude XSLT is streaming merely because the input is a `StreamSource`.

---

**Key takeaway:** XSLT is valuable for **transforming XML structure between two contract formats** in a contract-first SOAP system, especially when maintaining legacy partner compatibility. Yet a stylesheet solves only data mapping: **XSD/WSDL** still define the contract, **JAXB/mappers** bring XML into Java, **endpoints/application services** enforce business logic, and **SOAP Faults, interceptors, XML/WS-Security, certificates, and transport** protect the integration. Version mappings, validate QNames and schemas in both directions, lock down external resource access, and benchmark on realistic messages before deploying to production.

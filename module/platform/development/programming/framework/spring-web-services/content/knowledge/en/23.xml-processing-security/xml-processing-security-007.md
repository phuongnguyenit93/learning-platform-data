# Avoiding Dynamic XPath or XSLT Construction from Untrusted Data

A SOAP endpoint may use JAXB to convert XML into Java objects, then query an internal XML document with XPath or transform XML into another format with XSLT. If developer code **concatenates client-supplied values directly into an XPath expression or XSLT stylesheet source**, input data can be **interpreted as query or transformation instructions** rather than mere values. The consequences include accessing the wrong documents, bypassing filter predicates, data leakage, outbound external resource calls, or server resource exhaustion.

This lesson belongs to the **XML Processing Security** chapter of module **SPRING_WEB_SERVICES**. In **contract-first** SOAP development with Spring Web Services (Spring-WS), we design XSD/WSDL, bind JAXB, build endpoints and SOAP clients, and handle SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Here, the focus is on protecting **the points where the application itself executes XPath or XSLT**, avoiding the misconception that once XML is parsed, XSD-validated, or signature-verified, every downstream query or transformation is automatically safe.

Core takeaway:

> **Untrusted data must be passed as data — never turned into XPath/XSLT syntax via string concatenation.** Expressions, stylesheets, resource names, and external access permissions must remain under application control.

Examples use Java 17+, Java SE JAXP (`javax.xml.xpath`, `javax.xml.transform`, `javax.xml.parsers`), Jakarta-era Spring-WS, and SOAP 1.1 when illustrating Envelopes. The `example.org` URIs, order IDs, and XML snippets are purely illustrative. Secure examples include safeguards for parsers, external resources, and size bounds; **no single measure replaces a defense-in-depth model**.

## 1. Where Do XPath and XSLT Appear in a SOAP Application?

**XPath** selects nodes or computes values from an XML document—for example, finding an order with ID `ORD-1001`.

**XSLT** is a stylesheet-driven XML transformation language that can embed XPath inside `select`/`match` attributes or instruction expressions—for example, generating an XML or HTML summary from an order document.

```mermaid
flowchart LR
    C["SOAP client: FindOrderRequest"] --> P["Spring-WS parses SOAP"]
    P --> X["XSD + JAXB mapping"]
    X --> E["@Endpoint: business logic"]
    E --> Q["XPath query on XML data"]
    E --> T["XSLT transform if needed"]
    Q --> R["Document read / access control"]
    T --> O["Response XML/HTML"]
    R --> O
    O --> S["SOAP Response / Fault"]
```

| Component | Role | Does It Prevent XPath/XSLT Injection? |
| --- | --- | --- |
| SOAP parser/message factory | Reads Envelope/Body/Header per SOAP syntax | **No**, because injection can occur after parsing |
| `PayloadValidatingInterceptor` | Validates SOAP Body against XSD when configured | **No**, because XSD-valid strings can still hold XPath metacharacters |
| JAXB / Spring OXM | Maps XML ↔ Java | **No**, because a `String` can be concatenated into code downstream |
| `@Endpoint`/business service | Uses inputs, enforces permissions and operations | **Responsible** for never constructing expressions/stylesheets from input |
| JAXP XPath API | Compiles/evaluates XPath expressions | Safer when expressions are fixed and values pass through a variable resolver |
| JAXP XSLT API | Compiles/executes stylesheets | Safer with fixed stylesheets, `xsl:param`/`Transformer#setParameter`, and blocked external access |
| WS-Security / TLS | Verifies messages, signatures, tokens, certificates/channels | **Does not** replace query and transformation syntax controls |

An attack can arrive in a **completely XSD-valid SOAP Body**; the flaw happens when Java code turns a field value into part of an XPath/XSLT expression. Thus, you cannot conclude "XSD validation is enabled, so injection is impossible".

### 1.1. Distinguishing Three XML Risk Groups

| Risk | Input Source | What Can Happen | Primary Defense |
| --- | --- | --- | --- |
| **XPath injection** | Client strings concatenated into XPath expressions | Altering filter conditions, selecting other nodes, bypassing query controls | Fixed expressions + `XPathVariableResolver`, structural name allowlists |
| **XSLT injection** | Client strings concatenated into stylesheet source, `select`, `match`, or template code | Running unintended transforms, selecting wrong data, invoking extensions/external resources depending on engine | Fixed trusted stylesheets + `xsl:param`/`Transformer#setParameter` |
| **XXE / external resource access** | XML documents, DTDs, entities, stylesheet `document()`/`xsl:include`/`xsl:import` | Reading internal files, SSRF, entity expansion, or external fetches | Hardened parsers, JAXP external-access restrictions, controlled resolvers, resource limits |

These three can combine: a dynamic stylesheet containing unsafe XPath may also run on an engine permitting `document()` to fetch a client-controlled URL. **Defend both syntax construction and external resource access.**

## 2. Example of How XPath Injection Occurs

Suppose an internal XML store holds:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<o:Orders xmlns:o="https://example.org/orders/v1">
    <o:Order>
        <o:orderId>ORD-1001</o:orderId>
        <o:owner>alice</o:owner>
        <o:status>PAID</o:status>
    </o:Order>
    <o:Order>
        <o:orderId>ORD-2002</o:orderId>
        <o:owner>bob</o:owner>
        <o:status>CONFIDENTIAL</o:status>
    </o:Order>
</o:Orders>
```

A SOAP lookup operation receives:

```xml
<o:FindOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
</o:FindOrderRequest>
```

### 2.1. Unsafe Pattern: Concatenating Values into Expressions

```java
// WRONG: orderId comes from an untrusted request.
String xpathText =
        "/o:Orders/o:Order[o:orderId='" + orderId + "']";

XPathExpression expression = xpath.compile(xpathText);
NodeList matches = (NodeList) expression.evaluate(
        xmlDocument, XPathConstants.NODESET);
```

For clarity, assume `xpath` already maps prefix `o`, `xmlDocument` is a DOM `Document`, and `javax.xml.xpath.*` / `org.w3c.dom.*` imports are present.

For `orderId = ORD-1001`, the expression becomes:

```xpath
/o:Orders/o:Order[o:orderId='ORD-1001']
```

However, an attacker can send:

```text
ORD-1001' or '1'='1
```

The resulting expression is:

```xpath
/o:Orders/o:Order[o:orderId='ORD-1001' or '1'='1']
```

In XPath 1.0, `'1'='1'` evaluates to true, so the predicate can match **both orders**, including someone else's. This **alters query logic**; the XML request need not be syntactically invalid to trigger the bug.

### 2.2. Why This Is Not Just About Single Quotes

XPath also includes:

- Logical operators `and`, `or`; comparisons and arithmetic.
- Axes and path steps `//`, `..`, `@attribute`.
- Node-set union operator `|`.
- Functions such as `contains()`, `starts-with()`, `string()`, or engine-registered extension functions.
- Coercion semantics across XPath 1.0 data types (string, number, boolean, node-set).

Attacks can abuse many characters and type coercions. **Replacing `'`, stripping `or`, or "escaping a few special characters" is not a reliable general strategy.**

### 2.3. A Worse Case: Using XPath as an Authorization Check

Suppose an application builds:

```java
// Anti-pattern: selecting data and deciding authorization
// via untrusted string concatenation.
String query = "/o:Orders/o:Order[" +
        "o:orderId='" + orderId + "' and " +
        "o:owner='" + claimedUsername + "']";
```

Even after fixing injection, **`claimedUsername` taken from the SOAP Body must never be treated as a trusted principal**. Access decisions must use the identity verified by authentication/WS-Security and business authorization. XPath syntax safety is a **necessary condition**, not an entire access-control policy.

## 3. The XPath Solution: Fixed Expressions, Data Passed via Variables

JAXP provides `javax.xml.xpath.XPathVariableResolver`. Rather than concatenating `orderId` into the expression, compile a developer-controlled **constant XPath string**:

```xpath
/o:Orders/o:Order[o:orderId = $requestedOrderId]
```

Then supply `$requestedOrderId` via the resolver at evaluation time. The input is treated strictly as an **XPath value**, never re-parsed into `or`, `|`, `//`, or quotes.

### 3.1. Illustrative `NamespaceContext` Class

When querying namespaced XML, XPath requires explicit prefix mappings. **Prefixes in the XPath expression do not have to match prefixes in the XML document**, as long as the namespace URIs and local names match.

```java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class OrdersNamespaces implements NamespaceContext {
    public static final String ORDERS_NS =
            "https://example.org/orders/v1";

    @Override
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix is required");
        }
        return switch (prefix) {
            case "o" -> ORDERS_NS;
            case "xml" -> XMLConstants.XML_NS_URI;
            case "xmlns" -> XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
            default -> XMLConstants.NULL_NS_URI;
        };
    }

    @Override
    public String getPrefix(String namespaceURI) {
        if (ORDERS_NS.equals(namespaceURI)) {
            return "o";
        }
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return "xml";
        }
        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return "xmlns";
        }
        return null;
    }

    @Override
    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        return prefix == null
                ? Collections.emptyIterator()
                : Collections.singleton(prefix).iterator();
    }
}
```

This is a standalone Java class. Avoid peppering sensitive queries with `local-name()` to "ignore namespaces", since two elements sharing a local name under different namespace URIs can carry different security meanings.

### 3.2. Safe Order Selector

```java
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathExpressionException;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class SafeOrderXPath {
    private static final String EXPRESSION =
            "/o:Orders/o:Order[o:orderId = $requestedOrderId]";

    private SafeOrderXPath() { }

    public static NodeList findById(
            Document orders, String requestedOrderId)
            throws XPathExpressionException {

        if (requestedOrderId == null
                || requestedOrderId.isBlank()
                || requestedOrderId.length() > 64) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        // Create XPath per call: never share stateful resolvers
        // across requests.
        XPath xpath = XPathFactory.newInstance().newXPath();
        xpath.setNamespaceContext(new OrdersNamespaces());

        final QName variableName =
                new QName(XMLConstants.NULL_NS_URI, "requestedOrderId");
        xpath.setXPathVariableResolver(name -> {
            if (variableName.equals(name)) {
                return requestedOrderId;
            }
            throw new IllegalArgumentException(
                    "Unknown XPath variable");
        });

        XPathExpression compiled = xpath.compile(EXPRESSION);
        return (NodeList) compiled.evaluate(
                orders, XPathConstants.NODESET);
    }
}
```

Given `ORD-1001' or '1'='1`, the resolver returns **a literal string**. The fixed expression compares `o:orderId` against that string; it never becomes an `or` operator and cannot select other orders. Unless an actual order ID literally equals that attack string, the result is empty.

Design points:

1. `EXPRESSION` is a reviewed constant in source code, never taken from SOAP Body/Headers.
2. Prefix `o` maps to the exact namespace URI.
3. `XPathVariableResolver` supplies a **value**, never an XPath fragment.
4. Each call constructs an `XPath` with a per-request resolver, avoiding cross-request state leaks.
5. Null/length checks guard business rules and resources; they are **complementary**, not the primary anti-injection control.
6. If the parsed document comes from an external source, **the DOM parser must also be hardened** (Section 7).

**Limit of parameterization:** if a fixed expression passes a variable as a **resource URI** into a dangerous function or calls an arbitrary extension function, proper variable binding alone is still unsafe. Permit only reviewed functions/paths, block external resource access, and strictly define variable semantics.

### 3.3. Match Data Types to Expressions

XPath 1.0 defines coercion rules across string, number, boolean, and node-set. For `orderId`, passing `String` performs string equality. For numeric filters:

```xpath
/o:Orders/o:Order[o:quantity > $minimumQuantity]
```

Validate `minimumQuantity` as a finite, business-valid number and bind the numeric type. **Never pass arbitrary client-controlled `Object` values** and leave coercion to the engine; for complex business rules, filtering in Java domain models or using dedicated repository/query APIs is clearer.

## 4. When Dynamic Paths or Fields Are Needed: Allowlist, Never Concatenate

`XPathVariableResolver` works well for **values** inside expressions. It cannot parameterize **XPath structure** such as element names, function names, or entire client-written paths.

For example, suppose a SOAP API allows sorting by specific fields:

```text
sortBy = "orderId" | "status" | "owner"
```

**Do not do:**

```java
// WRONG: user controls a structural XPath segment.
String expression = "/o:Orders/o:Order/o:" + sortBy;
```

Instead, select from a fixed set of expressions:

```java
public enum OrderField {
    ORDER_ID,
    STATUS,
    OWNER
}

public final class AllowedPaths {
    private AllowedPaths() { }

    public static String expressionFor(OrderField field) {
        return switch (field) {
            case ORDER_ID ->
                    "/o:Orders/o:Order/o:orderId";
            case STATUS ->
                    "/o:Orders/o:Order/o:status";
            case OWNER ->
                    "/o:Orders/o:Order/o:owner";
        };
    }
}
```

These two `public` types belong in **two separate Java files**. If the API receives `sortBy` as a string, map it to the enum through a strict allowlist before picking the expression. Have no default branch returning all nodes or accepting user-supplied expressions.

### 4.1. When Not to Use XPath for Business Filtering

If JAXB already mapped data into Java lists and you only need to look up by ID, using collections or repositories is simpler. If data lives in a SQL database, use **prepared queries / ORM parameter binding** rather than exporting the database to XML and querying via XPath for access control. Use XPath when XML structure traversal is genuinely needed.

### 4.2. Is Escaping XPath Literals Enough?

XPath 1.0 has no backslash quote-escaping syntax like Java or JavaScript. You can build literals containing both `'` and `"` using `concat()`, yet hand-rolled escapers are error-prone and still fail when input sits in a **structural position**. Therefore:

- **Prefer `XPathVariableResolver`**.
- Use constant expressions or allowlists when structure varies.
- Only if a library lacks parameter binding should you redesign or use a thoroughly tested literal encoder; never treat ad-hoc escaping as the default.

## 5. XSLT Injection: Dangerous When Data Becomes Stylesheet Code

XSLT uses instructions such as `xsl:template`, `xsl:value-of`, `xsl:for-each`, and XPath expressions inside `select`, `match`, or `test` attributes. Concatenating untrusted input into **stylesheet source code** creates a new trust boundary.

### 5.1. Unsafe String-Concatenation Example

```java
// Anti-pattern: never build a stylesheet from a user ID.
String untrustedId = command.orderId();
String xslt = """
        <xsl:stylesheet
            xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
            xmlns:o="https://example.org/orders/v1"
            version="1.0">
          <xsl:template match="/">
            <out>
              <xsl:value-of select="/o:Orders/o:Order[o:orderId='%s']/o:status"/>
            </out>
          </xsl:template>
        </xsl:stylesheet>
        """.formatted(untrustedId);

Transformer transformer = transformerFactory.newTransformer(
        new StreamSource(new StringReader(xslt)));
```

This is an **anti-pattern**, assuming `transformerFactory` and JAXP imports exist. Problems:

- Quotes in input break `select` semantics, forging different XPath.
- XML metacharacters in input break stylesheet syntax.
- If a user controls **a larger portion of the stylesheet**, they can inject instructions, templates, or functions depending on engine and permissions.
- `newTransformer(Source)` **compiles a stylesheet from `Source`**, not merely escaping a value.
- If the engine permits external resources or extension functions, impact can go well beyond node selection.

XPath injection inside `select` is only **one subset** of letting users control stylesheet code.

### 5.2. Do Not Treat XML Escaping as a Complete Fix

Suppose you replace `&` with `&amp;` and `<` with `&lt;` before concatenating into a stylesheet. That may preserve XML well-formedness, yet **does not preserve XPath safety** inside `select`; quotes and operators still alter the expression once the XML parser decodes attributes.

Likewise, escaping meant for HTML, JSON, or SQL does not secure XPath/XSLT. **The right fix is never generating code from untrusted data.**

## 6. Safe XSLT: Fixed Stylesheet + `xsl:param`

Rather than building stylesheets with string concatenation, keep **an application-managed XSLT file**, compile it once, and pass dynamic values via XSLT parameters.

Example stylesheet `xslt/order-summary.xsl` **packaged on the application classpath**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:o="https://example.org/orders/v1">

    <xsl:output method="xml" encoding="UTF-8" indent="yes"/>
    <xsl:param name="requestedOrderId"/>

    <xsl:template match="/">
        <OrderSummaries>
            <xsl:for-each select="/o:Orders/o:Order[
                    o:orderId = $requestedOrderId]">
                <OrderSummary>
                    <id>
                        <xsl:value-of select="o:orderId"/>
                    </id>
                    <status>
                        <xsl:value-of select="o:status"/>
                    </status>
                </OrderSummary>
            </xsl:for-each>
        </OrderSummaries>
    </xsl:template>
</xsl:stylesheet>
```

The defense is that **`select` and the XSLT structure never change** with client input. `$requestedOrderId` is bound via `Transformer#setParameter(...)`:

```java
Transformer transformer = trustedTemplates.newTransformer();
transformer.setParameter("requestedOrderId", requestedOrderId);
transformer.transform(
        new DOMSource(securelyParsedDocument),
        new StreamResult(outputWriter));
```

Here `trustedTemplates`, `securelyParsedDocument`, and `outputWriter` are securely constructed objects; Section 8 shows full setup. A string like `ORD-1001' or '1'='1` is compared purely as **a string value**, never recompiled into `select`.

### 6.1. Parameter Passing Does Not Make Arbitrary Stylesheets Safe

`setParameter` only protects **how values are passed**. If a trusted stylesheet contains:

```xml
<!-- Avoid this design with untrusted URIs. -->
<xsl:param name="userUri"/>
<xsl:copy-of select="document($userUri)"/>
```

then `userUri` still controls **the target resource fetched** if the engine permits external access. Although the parameter prevents XPath syntax injection, it can still enable **SSRF or file reads**. Therefore, **lock down external access**, use parameters only in reviewed expressions, and never feed free-form input into URI dereferencing.

### 6.2. Bound Output Content

`xsl:value-of` emits text and lets the XML serializer escape appropriately; however, do not assume every output format is automatically safe. When transforming XML to **HTML, JavaScript, CSS, URLs, or SQL**, each output context has distinct encoding rules.

- Never enable `disable-output-escaping="yes"` on untrusted input.
- Never emit dynamic markup/scripts from input without context-aware encoding.
- Never treat an XSLT transform as an HTML sanitizer or XML file scrubber.
- If output embeds into a SOAP Body, it must still satisfy the response schema and preserve signed content boundaries.
- If XSLT has extension functions, restrict privileges and block arbitrary file, network, or command-execution functions.

A **fixed yet dangerous** stylesheet can still cause harm. Fixing the stylesheet source is step one; pair it with policies for functions, external resources, and outputs.

## 7. Parsing Untrusted XML with Hardened DOM

Before evaluating XPath or running XSLT, XML must usually be parsed. If the parser allows DTDs/external entities, an attacker can exploit **XXE**, entity expansion, or file reads even when XPath expressions are completely static.

Example using JAXP `DocumentBuilderFactory` with standard security settings:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SecureXmlDocuments {
    private SecureXmlDocuments() { }

    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0
                || xml.length > 1024 * 1024) {
            throw new IllegalArgumentException(
                    "XML size is outside allowed range");
        }

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Disallow DOCTYPE, external entities, and XInclude.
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
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return factory.newDocumentBuilder().parse(
                new ByteArrayInputStream(xml));
    }
}
```

**Implementation notes:**

1. Several feature URIs depend on the parser/provider. **Never catch configuration errors and keep parsing with unsafe defaults**. If a required guard is unsupported, fail startup or reject input until configured with a compliant provider.
2. `FEATURE_SECURE_PROCESSING` is **one defense layer**, not a replacement for size caps, external-access properties, and explicit XML policies.
3. The **1 MiB input byte cap** is illustrative; base real limits on contracts/payloads and enforce them at the HTTP gateway, parser, and CPU/time/heap layers.
4. Even with entity expansion off, bound depth, node count, and XPath/XSLT cost on large XML; a large well-formed XML file can still cause DoS.
5. If XSD validation is required, run it via a securely configured validator with trusted schemas; parsing XML to DOM does not automatically validate against XSD.

**Namespaces:** DOM requires `setNamespaceAware(true)` so `/o:Orders/o:Order` matches QNames properly. Disabling namespace awareness breaks queries or tempts developers into overly broad `local-name()` hacks.

### 7.1. `DOMSource` vs `StreamSource`: Beware the Second Parser

When passing `DOMSource(document)` to XSLT or XPath, the application explicitly parsed XML with safe settings. Substituting:

```java
new StreamSource(untrustedInputStream)
```

can cause the transform engine to **create a different parser internally**. Settings applied earlier to `DocumentBuilderFactory` **do not automatically carry over to every parser**. Therefore:

- For untrusted XML sources, prefer parsing/validating once through a hardened parser and passing DOM or a controlled `SAXSource`/`StAXSource`.
- If passing `StreamSource` directly, verify the JAXP policies enforced by the provider/transformer on that path.
- `StreamSource`/`StAXSource` may be one-shot readable; never reuse a stream already consumed by a validator or transformer.
- DOM holds memory proportional to document size; for large files, consider safe streaming pipelines and resource budgets.

### 7.2. XSD Validation and XPath Injection Are Separate Concerns

Illustrative XSD:

```xml
<xs:element name="FindOrderRequest"
            xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

The value `ORD-1001' or '1'='1` is **a valid string under this XSD**. You can tighten ID formats with `xs:pattern`/`maxLength` per contract, yet **regex never replaces XPath variable binding**. Moreover, other operations legitimately accept free-form strings (customer names, addresses, descriptions) where banning quotes is impossible.

## 8. Compiling Trusted XSLT with `TransformerFactory`

JAXP distinguishes:

- `TransformerFactory`: creates `Transformer`s or compiles stylesheets.
- `Templates`: **compiled stylesheet**, generally thread-safe to reuse for creating transformers.
- `Transformer`: execution object holding **mutable parameters, output properties, and state**; must never be shared across threads.

The class below loads only a bundled stylesheet and disables external resource access:

```java
import java.io.InputStream;
import java.io.StringWriter;
import javax.xml.XMLConstants;
import javax.xml.transform.Templates;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.URIResolver;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import org.w3c.dom.Document;

public final class SafeOrderXsltRenderer {
    private final Templates templates;

    private static final URIResolver DENY_EXTERNAL =
            (href, base) -> {
                throw new TransformerException(
                        "External XSLT resource access is disabled");
            };

    public SafeOrderXsltRenderer() throws Exception {
        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        factory.setURIResolver(DENY_EXTERNAL);

        try (InputStream trusted =
                SafeOrderXsltRenderer.class.getResourceAsStream(
                        "/xslt/order-summary.xsl")) {
            if (trusted == null) {
                throw new IllegalStateException(
                        "Trusted XSLT not found");
            }
            // Compile trusted stylesheet once.
            templates = factory.newTemplates(
                    new StreamSource(trusted));
        }
    }

    public String render(
            Document document, String requestedOrderId)
            throws TransformerException {
        if (requestedOrderId == null
                || requestedOrderId.length() > 64) {
            throw new IllegalArgumentException(
                    "Invalid order ID");
        }

        // Create a fresh mutable Transformer per render call.
        Transformer transformer = templates.newTransformer();
        transformer.setURIResolver(DENY_EXTERNAL);
        transformer.setParameter(
                "requestedOrderId", requestedOrderId);

        StringWriter result = new StringWriter();
        transformer.transform(
                new DOMSource(document),
                new StreamResult(result));
        return result.toString();
    }
}
```

**Scope of example:** processes only XML from a safely parsed `Document` (Section 7) with the trusted `order-summary.xsl` from Section 6 packaged under `src/main/resources/xslt/`. Never construct stylesheets from SOAP inputs. For large outputs, avoid unbounded `StringWriter`; use a bounded, application-owned writer/stream.

### 8.1. Why Use Both `ACCESS_EXTERNAL_*` and `URIResolver`?

| Mechanism | Purpose |
| --- | --- |
| `FEATURE_SECURE_PROCESSING` | Enables JAXP provider security mode and limits |
| `ACCESS_EXTERNAL_DTD=""` | Blocks transformer access to external DTDs via JAXP controls |
| `ACCESS_EXTERNAL_STYLESHEET=""` | Blocks external stylesheet/resource access where supported by the JAXP provider |
| Rejecting `URIResolver` | Blocks resolving `href`/base URIs along XSLT resolver paths |
| Fixed bundled stylesheet | Prevents clients from dictating instructions, templates, or stylesheet paths |
| Compiled-once `Templates` | Avoids reparsing stylesheets per request |

**Never assume every XSLT provider shares the same extension functions or defaults.** Verify your runtime provider and explicitly test `document()`, `xsl:include`, and `xsl:import`; if required properties/features are unsupported, **fail closed** or pick a controllable provider. Never catch `setAttribute` exceptions and "keep running anyway".

### 8.2. Reuse `Templates`, Instantiate `Transformer` Per Call

`Templates` is built to reuse compiled stylesheets. `Transformer` carries mutable state such as `setParameter`, `setOutputProperty`, and `setURIResolver`. Never share **one singleton `Transformer`** across concurrent requests because:

- Request A can overwrite request B's parameters.
- One request can swap another request's output target or URI resolver.
- Customer/tenant data can leak into another output if state mixes.

Create `templates.newTransformer()` per render call, set per-request parameters, execute, and discard. Likewise, `XPath` holds a per-request variable resolver, so Section 3's example creates a fresh instance each call.

### 8.3. External Resources in XSLT

What to audit in stylesheets:

- `xsl:include` and `xsl:import` can pull in extra stylesheets.
- XPath/XSLT `document()` can read XML documents from external URIs.
- Provider-supported extension functions can broaden environment access.
- Newer XSLT versions/engines may add instructions that create files or read the network; **never assume every engine supports only XSLT 1.0**.
- Custom resource resolvers can inadvertently permit HTTP, `file:`, or unchecked classpath reads.

For fixed stylesheets with **intentionally approved** includes/imports, replace the deny-all resolver with an **allowlist resolver** mapping approved resource names to classpath entries. Never accept arbitrary client-supplied URIs. Resolvers must distinguish trusted compile-time sources from runtime inputs and never hit external hosts just because an include was "missing".

## 9. A Common Anti-Pattern: Letting Clients Submit XSLT to "Customize Reports"

An endpoint might naively accept:

```xml
<r:GenerateReportRequest xmlns:r="https://example.org/reports/v1">
    <r:stylesheet><![CDATA[
      <xsl:stylesheet ...>...</xsl:stylesheet>
    ]]></r:stylesheet>
</r:GenerateReportRequest>
```

followed by:

```java
// WRONG: user controls the stylesheet being compiled.
Transformer transformer = TransformerFactory.newInstance()
        .newTransformer(
                new StreamSource(
                        new StringReader(request.getStylesheet())));
```

This design is **unsuitable for untrusted client input**. Enabling `FEATURE_SECURE_PROCESSING` and blocking network access reduces certain extension/resource risks, yet **does not turn an arbitrary XSLT program into safe business input**: it can still traverse undisclosed XML data, craft unexpected outputs, or burn excessive CPU/memory.

### 9.1. Redesign as Selecting Approved Templates

```java
public enum ReportTemplate {
    ORDER_SUMMARY,
    ORDER_STATUS
}

public final class ReportTemplates {
    private ReportTemplates() { }

    public static String trustedResource(ReportTemplate template) {
        return switch (template) {
            case ORDER_SUMMARY -> "/xslt/order-summary.xsl";
            case ORDER_STATUS -> "/xslt/order-status.xsl";
        };
    }
}
```

These two `public` types belong in **two separate Java files**. Inside the service:

1. Accept a template identifier from an **enum/allowlist**, never raw XSLT source.
2. Verify the caller is authorized to view that report type.
3. Retrieve precompiled `Templates` from classpath/trusted registry.
4. Bind parameters such as order ID, date range, and locale via API.
5. Feed only authorized data to the transform.
6. Bound record counts, CPU, timeouts, and output size.

Never map user input directly into a file path like `"/xslt/" + userTemplate + ".xsl"` without allowlist/canonical-path enforcement. Choosing from a fixed template set simplifies versioning, security review, and compatibility testing.

### 9.2. If Business Requirements Truly Demand Custom Expressions

In reporting systems genuinely requiring customizable expressions, build a **constrained DSL** or structured query builder with an allowlist of fields and operators. Never take raw user-submitted XPath/XSLT and run it inside the application server JVM.

If untrusted transformation programs must execute, use a **sandboxed/isolated service** with strict resource, filesystem, network, process, identity, and timeout bounds under dedicated security review—a completely different architecture from normal SOAP request handling.

## 10. Integrating with a Contract-First Spring-WS Endpoint

Suppose the WSDL/XSD defines:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/service/v1"
           elementFormDefault="qualified">
    <xs:element name="FindOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
    <xs:element name="FindOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

**Two independent namespaces**: business SOAP requests live in `https://example.org/orders/service/v1`, while the internal XML order store uses `https://example.org/orders/v1`. XPath in `SafeOrderXPath` must use the namespace of **the document being queried**, not inferred from the SOAP Body.

Endpoint skeleton example:

```java
import javax.xml.xpath.XPathExpressionException;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

@Endpoint
public final class FindOrderEndpoint {
    private static final String SOAP_NS =
            "https://example.org/orders/service/v1";

    private final OrderXmlStore store;

    public FindOrderEndpoint(OrderXmlStore store) {
        this.store = store;
    }

    @PayloadRoot(namespace = SOAP_NS, localPart = "FindOrderRequest")
    @ResponsePayload
    public FindOrderResponse find(
            @RequestPayload FindOrderRequest request)
            throws XPathExpressionException {

        // Store returns only safely parsed XML scoped to
        // what the caller is authorized to read.
        Document orders = store.authorizedSnapshot();
        NodeList matches = SafeOrderXPath.findById(
                orders, request.getOrderId());

        FindOrderResponse response = new FindOrderResponse();
        if (matches.getLength() == 1) {
            response.setStatus("FOUND");
        }
        return response;
    }
}
```

`FindOrderRequest`/`FindOrderResponse` are JAXB-generated types from the service XSD; `OrderXmlStore` is an illustrative application interface:

```java
import org.w3c.dom.Document;

public interface OrderXmlStore {
    Document authorizedSnapshot();
}
```

`authorizedSnapshot()` conveys the intent: **provide only the dataset the authenticated principal is permitted to read**. In real systems, pass an explicit security context/tenant rather than relying implicitly on global state. This endpoint is not a complete application; it requires WSDL, JAXB mappings, bean wiring, business error mappings, and tests.

### 10.1. Layering Rules Inside a SOAP Endpoint

```text
SOAP Envelope/WS-Security
    │
    ├── Parse + verify signature/token/role
    ├── Validate Body XSD (if required by contract)
    ├── JAXB unmarshal → FindOrderRequest
    ├── Authorization → accessible dataset scope
    ├── Fixed XPath expression + bind orderId
    ├── Business response
    └── JAXB marshal → SOAP Response
```

This diagram shows **logical responsibilities**; actual ordering across interceptors, security adapters, and endpoints must be verified on your Spring-WS version and config. A signature-verified XML document guarantees integrity only for elements covered by the signature policy; never let business code select a separate unverified same-named element.

### 10.2. XSD Reduces Bad Input, Not Bad XPath Code

You can constrain `orderId` in XSD:

```xml
<xs:simpleType name="OrderIdType"
               xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:restriction base="xs:string">
        <xs:minLength value="1"/>
        <xs:maxLength value="64"/>
    </xs:restriction>
</xs:simpleType>
```

This is **complementary input validation**, helpful for resource caps and contracts. However, customer names or descriptions can legitimately contain quotes; never rely on banning characters instead of variable binding. Nor can XSD prevent XSLT `document()` from fetching external resources if stylesheets and transformers are unguarded.

## 11. SOAP Faults: Never Leak Expressions, Paths, or Document Contents

A failing XPath or XSLT call can throw `XPathExpressionException`, `TransformerException`, or provider-specific exceptions. Those exceptions sometimes include **expressions**, stylesheet URIs, stack traces, class names, or snippets of offending XML.

Classification:

| Scenario | Where Detected | Appropriate Public Response |
| --- | --- | --- |
| SOAP Body violates XSD | Validation interceptor | Request/Client/Sender Fault per contract |
| Order ID violates format policy | Business/input validation | `INVALID_REQUEST` with safe message |
| Caller unauthorized for document | Authorization layer | `ACCESS_DENIED` or existence-hiding fault per policy |
| **Fixed** XPath expression has syntax bug | Server code/configuration | Generic Server/internal Fault; controlled internal logging |
| Trusted XSLT missing resource or compile failure | Startup/configuration | Fail startup or safe server error |
| Stylesheet attempts forbidden resource read | Security guard/XSLT runtime | Reject without exposing internal URI/file |
| Intentional DOCTYPE/XXE XML | Hardened parser | Invalid request; do not resolve entity or reflect secrets |
| Transform exceeds quota/time limit | Resource policy | Timeout/processing Fault per contract |
| Invalid WS-Security signature | Security interceptor | Security Fault without leaking keys/tokens/certs |

**Never write:**

```java
// Anti-pattern: returning raw parser/XPath/XSLT errors to clients.
throw new SoapFaultException(exception.getMessage());
```

`SoapFaultException` here is merely a placeholder illustrating the anti-pattern, **not a claim that it is a standard Spring-WS class**. In real Spring-WS services, configure exception resolvers/Fault mappings to return a **standardized public error catalog** and correlation ID, keeping technical root causes in protected internal logs/traces.

Failures at the message factory, parser, security interceptor, or gateway can occur **before** endpoint exception resolvers run. Test all layers, including non-SOAP HTTP error responses.

## 12. Performance Management and Denial-of-Service Prevention

Even static XPath expressions and controlled stylesheets can consume heavy resources on massive XML. Therefore, aim not only to block injection but also to **bound work triggered by external inputs**.

| Cost Source | Risk | Control Direction |
| --- | --- | --- |
| DOM parsing huge XML | High RAM/GC | Cap bytes/depth/nodes; consider safe SAX/StAX |
| XPath using `//` on huge trees | Traversing excessive nodes | Use specific paths; restrict authorized dataset |
| Recompiling XPath expressions | CPU | Cache fixed expressions if thread safety/variable binding is sound |
| Shared mutable `XPath`/resolver | Cross-request data bleed | Per-call instances; no mutable singletons |
| Compiling XSLT per request | High CPU/latency | Precompile trusted `Templates` once |
| Singleton mutable `Transformer` | Races and parameter leaks | `templates.newTransformer()` per call |
| Unbounded XSLT output | Huge heap/disk/response | Cap records, output bytes, timeouts |
| `document()`/external include | Network/file/SSRF, timeouts | External access properties and resolvers |
| Transformer extensions | Unintended privileges | Disable/audit extension functions; sandbox if needed |
| Re-reading `Source`/streams | EOF or duplicate parses | Manage stream lifecycles and deliberate buffering |

### 12.1. Should You Cache `XPathExpression`?

`XPathExpression` can be precompiled from fixed expressions to save overhead. However, binding variables via `XPathVariableResolver` and **thread safety of the underlying XPath engine/provider** can be subtle; never blindly share an expression with a request-stateful resolver across threads. For small/medium endpoints, **creating a new `XPath` and compiling short expressions per request** is simpler to verify. When optimizing, benchmark on the real provider and test concurrency thoroughly.

### 12.2. Time Limits Go Beyond `FEATURE_SECURE_PROCESSING`

JAXP enforces some provider-dependent XML processing limits, yet **not every API provides a hard per-transform timeout or strict CPU cap**. For complex XSLT or large inputs:

- Enforce request deadlines at gateway and service layers.
- Bound XML input/output sizes and processed element counts.
- Never allow client-supplied stylesheets.
- Bound concurrency, queues, and memory.
- If untrusted programs must execute, isolate them in separate processes/containers with independent resource budgets.

An HTTP timeout does not automatically halt running work inside an XSLT engine if threads are not interrupted or the engine ignores cancellation. Design resource isolation for high-risk workloads.

## 13. Testing XPath Injection

Unit tests should prove two behaviors: **valid inputs select the right nodes** and **inputs containing injection operators remain literal strings**.

JUnit 5 example:

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

import static org.junit.jupiter.api.Assertions.*;

class SafeOrderXPathTest {
    private static final String ORDERS_XML = """
            <o:Orders xmlns:o="https://example.org/orders/v1">
              <o:Order>
                <o:orderId>ORD-1001</o:orderId>
                <o:status>PAID</o:status>
              </o:Order>
              <o:Order>
                <o:orderId>ORD-2002</o:orderId>
                <o:status>CONFIDENTIAL</o:status>
              </o:Order>
            </o:Orders>
            """;

    @Test
    void ordinaryIdSelectsExactlyOneOrder() throws Exception {
        Document doc = SecureXmlDocuments.parse(
                ORDERS_XML.getBytes(StandardCharsets.UTF_8));

        NodeList nodes = SafeOrderXPath.findById(
                doc, "ORD-1001");
        assertEquals(1, nodes.getLength());
    }

    @Test
    void xpathOperatorsRemainLiteralData() throws Exception {
        Document doc = SecureXmlDocuments.parse(
                ORDERS_XML.getBytes(StandardCharsets.UTF_8));

        String attackerValue = "ORD-1001' or '1'='1";
        NodeList nodes = SafeOrderXPath.findById(
                doc, attackerValue);

        assertEquals(0, nodes.getLength());
    }
}
```

This test uses the hardened parser and selector from earlier sections. It verifies behavior on the test environment's real XPath provider, **not just input regex checks**. Add tests for:

- Strings containing single quotes, double quotes, and `|` operators.
- Unicode/whitespace strings allowed by contract.
- Null, empty, and oversized fields.
- XML with a different namespace URI sharing the same local name.
- XML datasets with duplicate IDs or other tenants.
- Concurrent requests passing distinct variable values.

Even if business validation rejects malformed order IDs before XPath, keep tests proving that **any string reaching the selector cannot turn into syntax**.

## 14. Testing XSLT Injection and External Resources

### 14.1. Test That Attack Strings Do Not Alter the Stylesheet

Using Section 6's stylesheet and Section 8's renderer:

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

import static org.junit.jupiter.api.Assertions.*;

class SafeOrderXsltRendererTest {
    @Test
    void injectedXPathTextIsOnlyAParameter() throws Exception {
        String xml = """
                <o:Orders xmlns:o="https://example.org/orders/v1">
                  <o:Order>
                    <o:orderId>ORD-1001</o:orderId>
                    <o:status>PAID</o:status>
                  </o:Order>
                  <o:Order>
                    <o:orderId>ORD-2002</o:orderId>
                    <o:status>SECRET</o:status>
                  </o:Order>
                </o:Orders>
                """;

        Document doc = SecureXmlDocuments.parse(
                xml.getBytes(StandardCharsets.UTF_8));
        SafeOrderXsltRenderer renderer =
                new SafeOrderXsltRenderer();

        String result = renderer.render(
                doc, "ORD-1001' or '1'='1");

        assertFalse(result.contains("<status>PAID</status>"));
        assertFalse(result.contains("SECRET"));
        assertTrue(result.contains("OrderSummaries"));
    }
}
```

The test passes the parameter as a **literal string**; output must not accidentally include both orders. Keep this as a regression test when upgrading processors or stylesheets.

### 14.2. Test Blocking DTDs, `include`/`import`, and `document()`

Do not just check that properties were called; **attempt forbidden accesses** in a test environment using harmless fixtures.

| Test Case | Test Input | Expectation |
| --- | --- | --- |
| XML with `<!DOCTYPE ... SYSTEM "file:...">` | Test XML with external DTD | Parser rejects, never opens file |
| XML with entity expansion | Harmless entity test string | Does not expand; parser rejects or policy blocks |
| Stylesheet with `xsl:include href="http://..."` | Intentionally untrusted test stylesheet | Factory/`URIResolver` rejects |
| Stylesheet with `xsl:import href="file:..."` | Test XSLT referencing file | File never read |
| Stylesheet calling `document("http://...")` | Test XSLT using external URI | Zero network fetches |
| Template receiving attacker parameter | Order ID with XPath operators | Does not alter node selection |
| Source with wrong namespace | Altered XML QName | Does not falsely match |
| Oversized output | Many nodes or huge strings | Bounded by quota/timeout per policy |
| Concurrent requests | Each request sets its own `requestedOrderId` | Zero cross-request parameter/response bleed |

**Use only controlled test endpoints/fixtures**, never live external URLs or sensitive files to "test" read capability. Some providers throw `TransformerConfigurationException` at compile time while others throw `TransformerException` at execution time; tests should assert **access is denied** rather than coupling strictly to one exception class.

### 14.3. Security Testing Under a Real SOAP Pipeline

In Spring-WS:

- `MockWebServiceClient` tests endpoints receiving valid/schema-invalid Bodies and verifies payloads containing injection strings **never expose unauthorized data**.
- `MockWebServiceServer` tests SOAP clients marshalling payloads safely; raw strings with quotes serialize as valid XML text rather than forming XPath.
- Integration tests verify SOAP Fault codes/details never leak XPath/XSLT sources, file paths, stack traces, or raw WS-Security tokens.
- Verify the real message factory/JAXB provider and TLS/WS-Security setup whenever those layers sit in the request path.

Mock tests **do not** replace security tests on the deployed XSLT engine/provider. If tests use a different provider than production, `document()` or extension-function restrictions can differ.

## 15. XSLT and WS-Security Signatures: Which Content Is Actually Protected?

This is often overlooked when combining XML transformations with SOAP security:

1. WS-Security can sign the SOAP Body, SOAP Headers, or designated elements.
2. The application parses/transforms XML upon receiving the message.
3. An XPath selecting a **different node than the signature-verified node** causes logic flaws or XML Signature wrapping risks.
4. An XSLT modifying data after verification produces content distinct from what was signed; assess this under security policy.
5. When signing responses, transforming/serializing **after signing** alters canonicalization or signed content and invalidates the signature.

**Never write custom XPath claiming "this is the signed XML element"** based solely on local name or unverified IDs. Rely on the security framework's verification result (e.g., WSS4J) and signed-parts/ID-reference policies, paired with strict XML parsing and schema validation.

### 15.1. Avoid Turning Transformations into Hidden Trust Boundaries

If an interceptor validates data **before XSLT**, while the endpoint consumes output transformed **after validation**, ask:

- Does the output still conform to the XSD and business contract?
- Can the transform introduce new elements or alter the meaning of verified fields?
- Which data sources can the stylesheet read or merge in?
- Who enforces authorization on the merged data?
- If the response is signed, which representation gets signed?

Validating input does not guarantee every stylesheet output is safe. Whenever transforms produce new documents crossing trust boundaries, consider validating **the output** against schemas and business rules.

## 16. Troubleshooting: Root Causes and Fixes

| Symptom | Possible Cause | Investigation / Fix |
| --- | --- | --- |
| Input `' or '1'='1` returns multiple orders | Request string concatenated into XPath predicate | Switch to `XPathVariableResolver`, add injection tests |
| XPath returns empty even though XML contains order | Wrong namespace / `NamespaceContext` | Match namespace URIs, not prefix strings |
| XPath queries another tenant's order | Principal taken from SOAP Body or query lacks authorization | Enforce verified identity and dataset scoping |
| Client-supplied field name runs unexpected XPath | Dynamic query structure concatenation | Allowlist fields/operators and use constant expressions |
| XSLT fails to compile on `&` or quotes in input | Input concatenated into stylesheet source | Use `xsl:param` and `Transformer#setParameter` |
| XSLT unexpectedly reads files/HTTP | `document()`, include/import, `URIResolver`, or open JAXP external access | Lock `ACCESS_EXTERNAL_*`/resolvers, audit stylesheets |
| `TransformerFactory` rejects required feature | Different provider or JAXP version | Fail closed; select controllable runtime/provider |
| Parser still processes DTD/XXE | XML parser features unset or different parser used | Locate real parse entry point; harden DOM/SAX/StAX/SAAJ |
| One request returns another request's data | Shared mutable `XPath` resolver or `Transformer` | Create per-call instances; avoid global request state |
| Slow XSLT due to per-request compilation | Calling `newTransformer(Source)` every time | Precompile trusted `Templates` at initialization |
| Heap spikes on large XML reports | Unbounded DOM/`StringWriter` output | Enforce input/output quotas, streaming/limits |
| XML signature breaks after transform | Signed data mutated or re-serialized | Audit verify/transform/sign ordering and signed parts |
| SOAP Fault exposes XPath source or file URI | Raw parser/transformer exception returned | Use public Fault catalog, redaction, internal logs |
| Local tests pass, production fetches external URLs | Different JAXP provider or `URIResolver` | Run security tests on deployment runtime |

An effective diagnostic sequence: **locate untrusted input entry point → trace where XPath/XSLT source is built → check variables/allowlists → identify actual parser/transformer → verify external access blocks → test Faults and outputs**. Never start by disabling XSD or WS-Security just because an XPath query failed.

## 17. Checklist for Protecting XPath/XSLT in Spring-WS

1. **Never concatenate SOAP Body/Header values into XPath/XSLT source** using `+`, `String.format`, `formatted`, template literals, or string replacement.
2. **Use fixed XPath queries + `XPathVariableResolver`** to bind request values.
3. **Dynamic node names, paths, functions, and sort keys must come from an allowlist**; never use a "parameter" for whole client-sent expressions.
4. **XSLT sources must be trusted and versioned**; users select only from approved template lists.
5. **Pass data via `xsl:param`/`Transformer#setParameter`**, never concatenating into `select`/`match`/instructions.
6. **Audit even fixed stylesheets**: avoid `document()` with arbitrary URIs, uncontrolled extension functions, and wrong-context output escaping.
7. **XML parsers must disable DTDs/external entities when unneeded**, bound size/depth/nodes, and fail closed if security features are rejected.
8. **`TransformerFactory` must enable secure processing and external resource blocks**; `URIResolver` must be controlled and never fetch arbitrary URIs.
9. **Reuse `Templates`, create `Transformer` per request**; avoid request state in mutable singletons or resolvers.
10. **XSD/JAXB do not replace XPath/XSLT injection controls**; business authorization still requires a verified identity.
11. **WS-Security must verify the exact signed parts**; XPath does not grant trust to an arbitrary DOM node.
12. **Public SOAP Faults must never leak expressions, stylesheet paths, tokens, or stack traces**.
13. **Test injection strings, XXE, external resources, concurrency, and DoS** on the actual deployed provider/runtime, not just happy-path requests.

## 18. Self-Check Exercises

**Q1.** A SOAP request passes XSD validation yet contains `ORD-1001' or '1'='1`. Is XPath injection still possible?

**Answer:** Yes. XSD only checks input structure/types. If the application concatenates that value into an XPath predicate, those characters alter query syntax. Use XPath variables to separate code from data.

**Q2.** Does `XPathVariableResolver` let you safely swap client-chosen element names?

**Answer:** Resolvers bind **values**, not client-chosen path structures. For dynamic element/field names, use an enum/allowlist to pick a constant expression.

**Q3.** Why is replacing every `'` with a space not a valid solution?

**Answer:** It corrupts legitimate data, misses other syntax positions/data types, and fails when users control broader expression structure. Passing data via XPath/XSLT variables/parameters is the right principle.

**Q4.** A fixed stylesheet uses `document($url)`, where `$url` is passed via `setParameter`. Is SSRF definitely impossible?

**Answer:** No. Parameter binding prevents syntax injection, yet input data still chooses which URI gets dereferenced. Block or allowlist external resource access and never feed arbitrary URIs to `document()`.

**Q5.** Is it safe to take an XSLT string from the SOAP Body and call `newTransformer(new StreamSource(...))` as long as secure processing is enabled?

**Answer:** No for untrusted input. Secure processing is a secondary guard and does not stop an arbitrary XSLT program from reading unauthorized XML data or causing DoS. Use fixed trusted stylesheets and parameters.

**Q6.** When `Templates` is a singleton bean, should you also keep a singleton `Transformer` and call `setParameter` per request?

**Answer:** No. `Transformer` holds mutable state and is unsafe for concurrent sharing across threads. Reuse `Templates` and create a new `Transformer` per call.

**Q7.** Why is `DocumentBuilderFactory#setExpandEntityReferences(false)` alone insufficient against XXE?

**Answer:** Entity resolution behavior varies across parsers/providers; disable DOCTYPE and external general/parameter entities, restrict external DTDs/schemas, enable secure processing, and bound input sizes. Never keep parsing if safe configuration is unsupported.

**Q8.** XPath uses `/o:Orders`, while wire XML uses prefix `x` bound to the same namespace URI. Must the query change to `/x:Orders`?

**Answer:** No. XPath `NamespaceContext` maps `o` to the **namespace URI**; document prefixes may vary as long as the URI and local name match.

**Q9.** A SOAP Header contains `userId=admin` and the request has a valid XML Body signature. Can `userId` be used for authorization when the SOAP Header is outside signed parts?

**Answer:** No. You need an authenticated identity and policy protecting trusted metadata; signing the Body does not protect unsigned Headers. XPath parameterization also does not replace authorization.

**Q10.** XSLT uses `xsl:value-of` instead of concatenation, so is every HTML output automatically XSS-safe?

**Answer:** No. XML/HTML serialization escapes text in certain contexts, yet JavaScript, CSS, URLs, and dynamic attributes require different encoding rules. Control stylesheets and output contexts explicitly.

**Q11.** Why can `StreamSource` over an uncontrolled `InputStream` still be dangerous even if another DOM parser was hardened?

**Answer:** The transformer can spin up a separate parser for that stream rather than inheriting the DOM parser's settings. Secure every parse entry point or pass safely pre-parsed documents.

**Q12.** If an XPath lookup fails in production, should `XPathExpressionException#getMessage()` be returned directly in a SOAP Fault to help clients debug?

**Answer:** No. Exceptions can expose expressions, paths, or runtime internals. Return a safe public error code/message with a correlation ID, keeping full causes in controlled internal logs.

## Key Takeaways

- **XPath injection occurs when client data becomes expression syntax**, usually via string concatenation. Keep expressions constant and bind values with `XPathVariableResolver`.
- **XSLT injection occurs when client data controls stylesheets or expressions inside them**. Use only controlled stylesheets and pass values via `xsl:param`/`Transformer#setParameter`.
- **Parameterization does not automatically prevent SSRF/XXE** if fixed expressions pass variables as URIs or engines retain file/network access. Lock down `document()`, includes/imports, DTD/external entities, and extension functions per policy.
- **Reuse `Templates`, create `Transformer` per call; keep per-request `XPath` and resolvers free of shared mutable state.**
- **XSD, JAXB, and WS-Security are separate layers.** Contract-valid, signed XML does not make a hand-built XPath/XSLT safe or imply authorization.
- **Test injection payloads, namespaces, external resources, concurrency, output limits, and SOAP Faults**, prioritizing verification on the actual deployed XML/XSLT provider.

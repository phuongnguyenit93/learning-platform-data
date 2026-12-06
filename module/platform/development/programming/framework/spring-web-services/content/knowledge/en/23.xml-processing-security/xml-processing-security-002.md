# DTDs, External Entities, and Conditions Leading to XXE

## 1. Why Must SOAP Clients and Servers Care About XXE?

In the **SPRING_WEB_SERVICES** module, we build **contract-first** SOAP services with XSD/WSDL, JAXB mappings, Spring-WS `@Endpoint` and `WebServiceTemplate`, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. Because XML is the central format of SOAP, **how XML is parsed** is a security boundary just as critical as business logic.

A SOAP message can pass through multiple XML processors:

- The SOAP message factory reads the Envelope, Header, and Body.
- Spring-WS routes endpoints based on payload QName or action.
- JAXB/OXM unmarshals/marshals Java objects.
- DOM/SAX/StAX/Transformer handle direct XML processing.
- The XSD validator reads payloads and compiles schema imports/includes.
- WSDL/XSD generation components and SOAP clients read contract documents.
- WS-Security uses XML Signature/Encryption and processes the relevant XML nodes.

If a parser accepts external input while **allowing DTDs and unrestricted external entity resolution**, an XML document can cause the application to open local files, access the network, or consume excessive resources. This attack class is called **XML External Entity injection (XXE)**. Another disruptive variant is **entity expansion/resource exhaustion**, which can occur even when entities do not point to external resources.

This lesson belongs to the **XML Processing Security** chapter and focuses on **"DTDs, External Entities, and Conditions Leading to XXE"**. It covers **causes, attack surface, defenses, and verification**, not instructions for exploiting XXE to extract data from other systems.

### After This Lesson, You Will Be Able To

1. Explain the roles of `DOCTYPE`, DTD internal/external subsets, and XML entities.
2. Distinguish internal entities, external entities, parameter entities, character references, and predefined entities.
3. Identify the conditions under which untrusted XML leads to XXE, SSRF, file disclosure, or denial of service.
4. Distinguish **DTD parsing**, **schema validation**, **XInclude**, **XSLT**, and **WS-Security**.
5. Configure JAXP DOM, SAX, StAX, TransformerFactory, and SchemaFactory to block external access.
6. Understand why configuring a single `Jaxb2Marshaller` does not necessarily protect all SOAP ingress paths.
7. Design fail-closed policies, local XML catalogs, and schema resolvers when DTD/XSD dependencies are needed.
8. Write negative tests for SOAP endpoints, SOAP clients, WSDL/XSD loading, and direct XML paths.
9. Observe parser violations safely without exposing sensitive information in SOAP Faults or logs.

## 2. What Components Make Up an XML Document and DTD?

XML allows a `DOCTYPE` declaration to associate a document with a **Document Type Definition (DTD)**. A DTD can describe element types, attributes, entities, and certain structural constraints.

A self-contained example requiring no external resources:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
    <!ELEMENT greeting (#PCDATA)>
    <!ENTITY company "Example Company">
]>
<greeting>Hello, &company;!</greeting>
~~~

If the parser supports DTDs and entity replacement, the post-expansion text value may become equivalent to:

~~~xml
<greeting>Hello, Example Company!</greeting>
~~~

Key takeaway: entities are a **substitution mechanism during XML processing**, not business fields explicitly defined by the application's XSD. Substitution can occur **before** Java code receives a DOM tree, JAXB object, or payload validation result.

### 2.1. DOCTYPE and the Root Element

`DOCTYPE` is a declaration in the **prolog of an XML document**, preceding the document element:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE GetOrderRequest [
    <!ENTITY reference "ORD-2048">
]>
<GetOrderRequest>&reference;</GetOrderRequest>
~~~

It is **not** an arbitrary child tag placed inside `soap:Body`. When parsing a SOAP Envelope as an XML document, `DOCTYPE` (if permitted) appears before the `Envelope` element.

If a system extracts an XML payload into a new document and re-parses it, that payload can carry its own prolog/DOCTYPE depending on how the wrapper builds the data. Therefore, you must protect **every parser receiving XML from untrusted sources**, not just the first layer reading the SOAP Envelope.

### 2.2. Internal Subset

The DTD section inside square brackets:

~~~xml
<!DOCTYPE order [
    <!ENTITY region "VN">
]>
~~~

is called the **internal subset**. It does not require fetching another DTD file to define `region`, yet it can still contain declarations leading to external entities or create resource-exhausting expansion chains.

### 2.3. External Subset

XML can also reference an external DTD via a system identifier:

~~~xml
<!DOCTYPE order SYSTEM "https://schemas.example.test/order.dtd">
<order>...</order>
~~~

On a parser with external DTD loading enabled, reading the DTD can trigger a network request. If the XML comes from an untrusted client, **never let the client decide which hosts the parser contacts**.

An external subset may be used in certain valid XML standards or legacy contracts. Thus, the defensive approach is to **evaluate whether DTDs are needed**; if not, forbid DOCTYPE completely. If needed, allow resolution only through approved and controlled resources.

### 2.4. SYSTEM and PUBLIC

Besides `SYSTEM`, a DTD can use `PUBLIC` with a public identifier and a system identifier:

~~~xml
<!DOCTYPE order
    PUBLIC "-//EXAMPLE//DTD Orders 1.0//EN"
           "https://schemas.example.test/order.dtd">
~~~

A public identifier **does not make the resource trustworthy**. The XML processor/entity resolver must control where content is actually fetched from. A local XML catalog can map permitted identifiers to controlled documents instead of downloading URLs from the internet.

## 3. What Types of Entities Exist?

An entity is a named reference in XML. Not all entity types carry the same risk.

| Type | Example | Risk / Notes |
|---|---|---|
| Predefined entity | `&amp;`, `&lt;` | Built into XML; requires no external DTD |
| Numeric character reference | `&#65;`, `&#x41;` | Represents a character by code point; not an external entity |
| Internal general entity | `<!ENTITY x "abc">`, used via `&x;` | Can amplify content causing resource exhaustion |
| External general entity | `<!ENTITY x SYSTEM "...">` | Can cause the parser to read files/URLs if permitted |
| Internal parameter entity | `<!ENTITY % p "...">`, used via `%p;` in DTD | Substituted within DTD, enabling complex declarations |
| External parameter entity | `<!ENTITY % p SYSTEM "...">` | Can cause the parser to fetch external resources while processing DTD |
| External DTD subset | `<!DOCTYPE r SYSTEM "...">` | Can fetch an external DTD document |
| Unparsed external entity | Declaration with `NDATA` | Differs from parsed entities; still requires URI/access review |

### 3.1. Predefined Entities Are Not a Reason to Enable DTDs

XML uses predefined entities such as:

~~~xml
<note>Tom &amp; Jerry</note>
<comparison>2 &lt; 3</comparison>
~~~

A parser that blocks DOCTYPE still handles predefined entities and numeric character references per the XML specification. Never enable DTDs simply because a SOAP payload contains `&amp;` or `&lt;`.

### 3.2. General Entities and Parameter Entities Differ

- **General entities** are referenced in XML content using `&name;`.
- **Parameter entities** are referenced inside a DTD using `%name;`.

Some defensive configurations block external general entities but forget external parameter entities, or disable external DTD loading while still letting internal DTD subsets declare complex entities. Therefore, when DTDs are unnecessary, **blocking DOCTYPE entirely** is simpler and clearer than disabling only a subset.

### 3.3. Not Every `&` Is a Valid Entity

A literal `&` in XML text must be escaped unless it opens a valid entity reference:

~~~xml
<!-- Valid XML -->
<name>R&amp;D</name>
~~~

Do not try to "fix" invalid XML data by enabling external entity resolution. XML escaping is a serialization responsibility; DTD and schema validation belong to separate layers.

## 4. What Is XXE and Where Does It Arise?

**XML External Entity injection (XXE)** occurs when an XML processor resolves external entities or DTD references based on content an attacker can influence, triggering unintended application-side behavior.

Potential impacts include:

- Reading local resources accessible to the process.
- Issuing HTTP requests or other URI schemes supported by the XML resolver.
- Accessing internal network resources (a form of server-side request forgery).
- Information disclosure via responses/logs/errors if resolved content or outcomes are exposed.
- Denial of service from entity expansion, remote DTD loading, oversized processing, or parser workload variants.

Not every XML document containing `DOCTYPE` is XXE. However, a parser that **allows DOCTYPE and external resolution on untrusted input** creates an attack surface.

### 4.1. Illustrative Example Using a Harmless Test File

This is a fixture for understanding risk; **never use it on servers you are not authorized to test**. `/tmp/xxe-demo-only.txt` is purely a hypothetical file containing a public test string:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
    <!ENTITY externalLabel
        SYSTEM "file:///tmp/xxe-demo-only.txt">
]>
<order>&externalLabel;</order>
~~~

If the parser is configured to allow reading external file entities, `&externalLabel;` can be replaced with data from the file. If the file does not exist, the parser may raise an I/O error; **even attempting to read the file signals a boundary failure** in a system where external entities are disallowed.

In production, never test with files containing real secrets. A negative test should verify that the parser **rejects DOCTYPE immediately** or blocks external access, rather than attempting to prove a secret can be read.

### 4.2. Well-Formed XML Does Not Mean Safe

A document containing an external DTD entity can be syntactically valid XML. Successful parsing or JAXB unmarshalling into a Java object does not mean the XML is safe.

Conversely, XSD validation may report that `orderId` fails a pattern **after** the parser already attempted to read the external entity. Relying solely on an XSD validator to "prevent XXE" reverses the order of responsibilities.

### 4.3. XXE Is a Parser/Resolver Flaw, Not a SOAP Operation Flaw

A SOAP service may expose only `GetOrderRequest` and `GetOrderResponse` and still be vulnerable to XXE if the underlying XML parser resolves external entities. The vulnerability need not reside in `getOrder(...)`; it can lie in the message factory, a DTO converter, an XSLT transformer, or wherever an auxiliary XML document is read.

## 5. Necessary Conditions for XXE to Occur

A minimal analysis model:

~~~mermaid
flowchart TD
    A["XML input from controllable source"] --> B{"Does parser accept DTD/entity declarations?"}
    B -->|"No"| X["XXE path via DTD blocked"]
    B -->|"Yes"| C{"Is external entity / subset resolution permitted?"}
    C -->|"No"| Y["External reference not executed"]
    C -->|"Yes"| D{"Can resolver/transport reach target?"}
    D -->|"No"| Z["Blocked by resolver, permissions, or network"]
    D -->|"Yes"| E["Parser reads external resource"]
    E --> F{"Can content or side effect cause harm?"}
    F -->|"Yes"| G["XXE impact: file, network, or resource abuse"]
    F -->|"No"| H["Still an uncontrolled surface to restrict"]
~~~

Distinguish between **exposed surface** and **actual impact**:

1. Untrusted or attacker-influenced XML enters the system.
2. It reaches an XML processor that handles DTDs/external references.
3. The XML processor and entity resolver are permitted to access the specified resource type.
4. The process has permissions to read the corresponding file or network target.
5. There is an observable consequence: network access, injected content in XML, exceptions/logs, resource consumption, etc.

Lacking one condition may prevent a specific XXE variant, yet firewall rules or file permissions should never be **the sole control**. Defense-in-depth combines parser policy, runtime permissions, network egress controls, validation, and tests.

### 5.1. XXE Does Not Require Secrets to Appear in the SOAP Response

A parser can attempt to send a request to an internal endpoint or generate unwanted traffic even if the application never echoes entity contents into the SOAP Body. Therefore, negative tests should observe **parser rejection and network attempts** (using an authorized fake resolver/server), not merely check that the response omits secrets.

### 5.2. Internal Entity Expansion Requires No External Network

An XML document can declare nested internal entities:

~~~xml
<!DOCTYPE sample [
    <!ENTITY a "x">
    <!ENTITY b "&a;&a;">
    <!ENTITY c "&b;&b;">
]>
<sample>&c;</sample>
~~~

This small example is intentionally benign. As declaration scale and reference counts grow, entity expansion can exhaust CPU and memory. Thus, blocking external networks **does not automatically prevent** entity-based denial of service; when DTDs are unnecessary, blocking DOCTYPE is the clearest way to reduce the surface.

### 5.3. "Billion Laughs" and Quadratic Blowup Are Resource Exhaustion Classes

"Billion Laughs" typically refers to exponential entity expansion; quadratic blowup repeats a large block many times. You do not need to reproduce massive payloads to understand the mechanism: a short XML snippet can make a parser allocate vastly larger text or DOM nodes.

Defenses must include:

- Rejecting DTDs when the business contract does not require them.
- XML parser resource limits / secure processing.
- Bounding request body size and processing time.
- Limiting memory and concurrency at the service boundary.
- Testing with small, controlled fixtures rather than payloads that exhaust shared environment resources.

## 6. Which Resources Can External Entities Reach?

Depending on the XML parser/provider, resource resolver, runtime permissions, and network:

| Resource | Risk Surface | Policy Example |
|---|---|---|
| Local file scheme | Reading files accessible to the application process | Forbid `file:` for untrusted XML |
| HTTP/HTTPS URL | SSRF, fetching DTDs from untrusted networks | Forbid external fetch; use local resources |
| File shares or special schemes | Unintended resource access | Strictly allowlist protocols if needed |
| Remote DTD/XSD | Supply-chain/reproducibility, network outages | Pin/bundle dependencies on classpath |
| Large expansion | CPU/RAM and queue pressure | DTD off, resource limits |
| XInclude, XSLT imports | Separate XML transformation/inclusion mechanisms | Configure explicitly; do not only block entities |

### 6.1. Parser Authority Is Process Authority, Not SOAP Caller Authority

An attacker may have no direct access to container files, yet if the SOAP service runs under a privileged identity, the parser can read files **on behalf of the service process**. This makes XXE a form of confused-deputy vulnerability: external input triggers higher server privileges.

### 6.2. XML Network Access Can Bypass Standard HTTP Client Controls

An application might configure `WebServiceTemplate` to call only allowlisted partner URLs. Yet a separate XML parser allowed to load external DTDs can initiate network access **outside the `WebServiceMessageSender` path**. Securing only the HTTP client does not replace parser hardening.

### 6.3. Do Not Rely Solely on Container Network Policy

Egress allowlists, internet-disabled containers, or filesystem permissions are good defense-in-depth. However, infrastructure policies can change, developer tests run on different networks, or the parser can access local files without network connectivity. **Never omit anti-XXE flags just because the container currently blocks outbound internet access.**

## 7. XXE Surfaces in Contract-First Spring-WS

A SOAP service has the following XML ingress/processing points:

~~~mermaid
flowchart TD
    A["Untrusted SOAP request"] --> B["HTTP / MessageDispatcherServlet"]
    B --> C["SOAP message factory parses Envelope"]
    C --> D["SOAP Header/security processing"]
    D --> E["Payload XML Source"]
    E --> F["JAXB / DOM / SAX / StAX"]
    F --> G["XSD validation and endpoint"]
    G --> H["Domain logic"]
    I["WSDL / XSD / XML from partner"] --> J["Contract parser/schema compiler"]
    K["SOAP response from partner"] --> L["Client SOAP message factory"]
    L --> F
    J --> G
~~~

Key points:

- The **SOAP Envelope parser** may already process a DTD before Spring-WS selects an endpoint.
- An endpoint accepting `@RequestPayload Element` and then instantiating its own `DocumentBuilderFactory` can parse **a second time** from an XML string.
- `Jaxb2Marshaller` can be invoked on a `Source` created by the framework or application; that source may come from another parser.
- `SchemaFactory` can load external schemas via `xs:import`/`xs:include` if permitted.
- A SOAP client reading untrusted XML responses from partners also needs hardening; clients are not exempt from parser security.
- WS-Security signature validation does not replace preventing DTD/entity loading at the parser layer.

### 7.1. Protect at the Earliest XML Entry Point

If an `EndpointInterceptor` checks for `<!DOCTYPE` text after the SOAP message factory has already parsed the XML, it may be **too late**: the external entity has already been resolved. XXE controls must live in the **XML processor before side effects occur**, or at an earlier XML ingress boundary capable of rejecting the input.

### 7.2. XSD Validation Is a Separate Concern

Spring-WS `PayloadValidatingInterceptor` validates the **business XML payload against an XSD**; it does not configure DTD/external entity resolution for the entire SOAP parser.

A request can violate the XSD and still trigger an external read before the validator sees the elements. Therefore you need:

~~~text
Secure parsing / external access policy
    -> SOAP interpretation / security
    -> XSD validation
    -> Domain authorization and business logic
~~~

Exact interceptor ordering depends on the stack, but the conceptual security boundary must be resolved before trusting XML data.

## 8. Is an XSD Contract Safe If XML DOCTYPE Is Still Allowed?

Suppose the XSD for `GetOrderRequest` is:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId"
                            type="ord:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

A SOAP document is a complete XML document:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

The XSD validator checks the business payload root `GetOrderRequest`, namespace, and pattern. **Rejecting `DOCTYPE`** is an XML parser/SOAP stack security decision, not an automatic consequence of `xs:pattern`.

### 8.1. DTDs Are Not Required to Use XSD

XSD validation can run on XML without a DOCTYPE. A modern contract-first service can typically:

- Disallow DTDs in SOAP input.
- Package trusted XSDs inside application resources.
- Never load `schemaLocation` from client-supplied XML documents.
- Use precompiled schemas / local resolvers.
- Validate element QNames and facets against the XSD.

That is a simpler design than "allow all DTDs and try to filter via validation".

### 8.2. xsi:schemaLocation Is Not an Invitation to Fetch from the Internet

XML may contain:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        urn:example:orders:v1
        https://untrusted.example.test/orders.xsd">
    <ord:orderId>ORD-2048</ord:orderId>
</ord:GetOrderRequest>
~~~

In a contract-first SOAP server, **never trust a request's `xsi:schemaLocation` URL as the schema source for validation**. Configure the validator with the XSD version published and trusted by the service so clients cannot dictate schema sources or validation rules.

This is an **external schema loading** issue, related to XML parser external access yet distinct from DTD entity mechanisms. Configure `SchemaFactory` and `Validator` accordingly.

## 9. Primary Defense: Disallow DTDs When Unneeded

In modern SOAP/XSD services, a strong default is to **reject every XML document containing a DOCTYPE** at parsers receiving untrusted input.

Benefits:

- Blocks DTD-declared general and parameter entities.
- Prevents fetching external DTD subsets.
- Mitigates DTD-based entity expansion attacks.
- Provides a clear policy: "No DTDs in SOAP input."
- Negative tests can assert immediate parser rejection prior to domain services.

Caveats to keep in mind:

- Parser configurations may use **implementation-specific** feature/property names.
- If a security feature is unsupported by the parser, **never silently proceed with an unprotected parser**.
- You still need limits on XML body size, entity-independent XML depth, timeouts, and concurrency.
- XInclude, XSLT, and external schema loading require separate configuration when used.

### 9.1. Fail Closed When a Feature Is Unsupported

A configuration snippet like this is **unsafe** if it only logs a warning and continues:

~~~java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (ParserConfigurationException unsupported) {
    log.warn("Could not enable XXE protection", unsupported);

    // Dangerous: application keeps accepting untrusted XML.
}
~~~

If system policy requires forbidding DOCTYPE, fail startup or reject the affected processing path whenever enforcement cannot be guaranteed.

### 9.2. Do Not Rely on Raw String Searches for `"<!DOCTYPE"`

Some systems attempt to block XXE by doing:

~~~java
if (xmlString.contains("<!DOCTYPE")) {
    reject();
}
~~~

This is **not** a reliable security control: XML encoding, parser behavior, input splitting, and multiple parser entry points can cause raw string checks to diverge from parser policy. Configure the **XML processor** properly and test that DTD interpretation is impossible.

## 10. Secure XML Processing Is Defense-in-Depth

Multiple defense layers combined:

| Layer | Recommended Policy |
|---|---|
| XML parser | Forbid DOCTYPE if unneeded; block general/parameter external entities |
| JAXP external access | `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_SCHEMA=""` where applicable |
| Schema compiler | Compile only trusted XSDs and resolve imports/includes locally |
| XSLT/Transformer | Block external DTDs/stylesheets and custom URIResolvers as needed |
| Filesystem | Least-privilege process, no read access to unnecessary secrets |
| Network | Egress allowlist, block metadata/internal services |
| HTTP ingress | Request size limits, timeouts, content-type policy |
| Resource limits | XML nesting/attribute/element limits, CPU/memory constraints |
| SOAP framework | Audit message factory and all XML parsing entry points |
| WS-Security | Signatures, timestamps, trust, and authorization per policy |
| Tests | DTD negative fixtures, network observations, parser reuse, upgrade regressions |

**No single checkbox protects the entire XML pipeline.** For instance, blocking external entities in `DocumentBuilderFactory` does not control a separate `TransformerFactory` loading stylesheets from URLs, and WS-Security does not automatically block external `schemaLocation`.

## 11. Configuring DOM `DocumentBuilderFactory` Against XXE

If the application reads XML from SOAP attachments, file imports, or partner strings to build a DOM, configure `DocumentBuilderFactory` **before parsing**.

A helper enforcing a **no-DOCTYPE** policy:

~~~java
package com.example.soap.xml;

import java.io.InputStream;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureXml {

    private SecureXml() {}

    public static Document parse(InputStream xml)
            throws Exception {

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        // Crucial for SOAP QNames/namespaces.
        factory.setNamespaceAware(true);

        // Constrain XML processing costs.
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        // Primary policy: reject every DOCTYPE.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense-in-depth for providers supporting these features.
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );

        // Disable XInclude and automatic entity ref expansion.
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Block external resource access via JAXP.
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        // If the provider still attempts resolution, reject immediately.
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External XML entity is forbidden"
            );
        });

        // Pass InputStream whose lifecycle is managed by the caller.
        return builder.parse(xml);
    }
}
~~~

This snippet assumes a Java/JAXP provider supporting those features/attributes. The `http://apache.org/xml/features/...` URIs are **provider-specific features**, not universal mandatory methods across every XML parser. If a parser does not support the no-DOCTYPE policy, `setFeature(...)` can throw an exception; the example **lets the exception propagate** rather than silently continuing with a weaker configuration.

In real applications, use typed exceptions, safe logging, and verify the parser provider at startup. `DocumentBuilder` and mutable DOM structures **should not be shared concurrently across threads**.

### 11.1. Why Set Multiple Flags?

| Flag | Purpose |
|---|---|
| `disallow-doctype-decl=true` | Blocks DOCTYPE in general, including internal subsets |
| `external-general-entities=false` | Disables resolving external general entities |
| `external-parameter-entities=false` | Disables resolving external parameter entities |
| `load-external-dtd=false` | Prevents non-validating parsers from loading external DTDs |
| `ACCESS_EXTERNAL_DTD=""` | Disallows external protocols for DTD/entity access at the JAXP layer |
| `ACCESS_EXTERNAL_SCHEMA=""` | Restricts external schema access in related processing paths |
| `setXIncludeAware(false)` | Disables XInclude processing |
| `FEATURE_SECURE_PROCESSING=true` | Enables processor safety limits; does not replace other flags |
| `setExpandEntityReferences(false)` | Limits DOM expansion behavior; **insufficient alone against XXE** |

Some flags overlap defensively when `DOCTYPE` is already disallowed. Layering them reduces risk across provider code paths and clarifies intent; however, you must **test on the actual parser**.

### 11.2. Do Not Catch `UnsupportedOperationException` and Ignore It

`setXIncludeAware(false)` may be unsupported by a provider. If your policy requires XInclude to be disabled and the provider cannot confirm it, choose a different provider or reject processing. Do not write:

~~~java
try {
    factory.setXIncludeAware(false);
} catch (UnsupportedOperationException ignore) {
    // Wrong: continuing without knowing whether the provider processes XInclude.
}
~~~

If your organization has verified through tests that a parser never supports XInclude in any scenario, that policy can be documented via tests. Silently ignoring configuration errors without verification is a weak choice.

### 11.3. Why `setExpandEntityReferences(false)` Is Not Enough

Some implementations may still fetch or resolve an external entity before the DOM builder decides whether to insert a replacement node. Disabling entity reference expansion alone does not guarantee **zero I/O**; you must block DOCTYPE and external resolution at the parser.

### 11.4. Bound Size Before Parsing

Even XML without a DTD can contain millions of elements or huge text values. Restrict HTTP request body size, attachment sizes, and accepted XML formats **before constructing a DOM**. DOM construction incurs memory cost proportional to the full document.

## 12. SAX and `XMLReader`: Blocking External Resolution in Streaming Parsers

SAX processes XML via event callbacks, yet it remains vulnerable to DTD/external entities if unconfigured.

An example:

~~~java
import java.io.InputStream;

import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;

import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;
import org.xml.sax.SAXException;

public final class SecureSaxReader {

    public static void parse(
            InputStream input,
            DefaultHandler handler) throws Exception {

        SAXParserFactory factory = SAXParserFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );

        factory.setXIncludeAware(false);

        SAXParser parser = factory.newSAXParser();
        XMLReader reader = parser.getXMLReader();

        reader.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );

        reader.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        reader.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External entity is forbidden"
            );
        });

        reader.setContentHandler(handler);
        reader.parse(new InputSource(input));
    }
}
~~~

SAX/JAXP features/properties may be unsupported on a given provider; **fail closed** when mandatory security requirements cannot be applied. `DefaultHandler` handles application events, while the parser must reject DTDs before the handler receives expanded data.

### 12.1. SAX Streaming Does Not Automatically Prevent XXE

SAX streams XML and typically uses less memory than DOM, but that does not mean it ignores DTDs. Parser configuration is the deciding factor, not whether the API is named `SAX` or `DOM`.

### 12.2. `EntityResolver` Does Not Replace Disallowing DOCTYPE

If an application needs legacy DTDs, `EntityResolver` or `EntityResolver2` can route identifiers to trusted local documents. When DTDs are unneeded, rejecting all DOCTYPEs is simpler.

A resolver that merely returns an empty `InputSource` can allow parsing to succeed while silently altering semantics. Under a policy blocking external entities, **throwing an explicit error** is generally easier to test and observe.

## 13. StAX `XMLInputFactory` and `XMLStreamReader`

StAX is often used for streaming SOAP/XML processing or JAXB unmarshalling from an `XMLStreamReader`. It has its own flags:

~~~java
import java.io.InputStream;

import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SecureStaxReader {

    public static void process(InputStream input)
            throws XMLStreamException {

        XMLInputFactory factory = XMLInputFactory.newFactory();

        factory.setProperty(
            XMLInputFactory.SUPPORT_DTD,
            Boolean.FALSE
        );

        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            Boolean.FALSE
        );

        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );

        factory.setXMLResolver(
            (publicId, systemId, baseUri, namespace) -> {
                throw new XMLStreamException(
                    "External XML resolution forbidden"
                );
            }
        );

        XMLStreamReader reader =
            factory.createXMLStreamReader(input);

        try {
            while (reader.hasNext()) {
                int event = reader.next();
                // Process allowed XML events here.
            }
        } finally {
            reader.close();
        }
    }
}
~~~

In Java, `XMLStreamReader.close()` closes internal reader resources per implementation, **and must not be assumed to always close the caller-supplied `InputStream`**. Callers should manage the input stream using `try-with-resources` or the transport's lifecycle management.

### 13.1. Version/Provider Details to Verify

- `SUPPORT_DTD=false` may reject DOCTYPE or handle it differently across StAX providers; write negative tests.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false` disables entity resolution.
- `XMLConstants.ACCESS_EXTERNAL_DTD` may be rejected by some providers via `setProperty`; evaluate alternative protections or pick a suitable provider.
- An `XMLResolver` that explicitly blocks resolution attempts serves as an extra guard.
- `XMLStreamReader` instances created **before** the factory was configured do not inherit later settings; configure before creating readers.

### 13.2. StAX + JAXB Unmarshaller

One pattern for direct XML sources is to create a safe stream reader first, then pass it to the JAXB unmarshaller:

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;

import javax.xml.stream.XMLStreamReader;

// reader was created by an XMLInputFactory with a secure policy.
JAXBContext context = JAXBContext.newInstance(
    com.example.contract.orders.v1.ObjectFactory.class
);

Unmarshaller unmarshaller =
    context.createUnmarshaller();

Object result = unmarshaller.unmarshal(reader);
~~~

This pattern **does not configure the reader automatically**; the caller must ensure `reader` came from a secure factory as shown above. Never pass an `XMLStreamReader` created by another library into JAXB and assume `JAXBContext` blocked DTDs on its own.

`JAXBContext` can generally be shared, whereas `Unmarshaller` is mutable and **should not be shared unsynchronized across threads**.

## 14. JAXB and `Jaxb2Marshaller` in Spring-WS

In Spring OXM, `Jaxb2Marshaller` provides options related to DTD/external entity support in certain versions:

~~~java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath(
    "com.example.contract.orders.v1"
);

// Policy: no DTD needed for SOAP payloads.
marshaller.setSupportDtd(false);
marshaller.setProcessExternalEntities(false);
~~~

Setter availability and defaults can vary across Spring Framework/Spring-WS lines. **Check the exact API of your dependency** before relying on them. If a setting is absent or cannot be enforced, feed only pre-parsed safe XML sources or use a processing path proven safe.

### 14.1. JAXB Is Not Responsible for Securing All XML Input

A JAXB unmarshaller may receive:

- A `StreamSource` or `InputStream` not yet processed by a hardened parser.
- A `SAXSource` holding an application-created `XMLReader`.
- A `DOMSource` already built by another DOM parser.
- A `StAXSource`/`XMLStreamReader` created by another provider.

If a DOM document **already** contains expanded external entity data, passing that DOM to a "safe" marshaller/unmarshaller **cannot undo file/network access that already occurred**.

This is especially important when a Spring-WS endpoint uses custom adapters:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
@ResponsePayload
public GetOrderResponse handle(
        @RequestPayload GetOrderRequest request) {
    // XML already passed through SOAP parser/unmarshaller before this method.
}
~~~

Inside the method, checking business DTOs or XSD is too late to prevent an external fetch performed by the SOAP message factory. Security must be evaluated **at the ingress parser stack**.

### 14.2. JAXB XSD Validation Differs from XXE Protection

`marshaller.setSchema(...)` checks whether XML conforms to an XSD, but does not replace `setSupportDtd(false)` or parser external access policies. When schemas use imports/includes, the compiler must also be secured.

Never argue that because XSD rejects malformed `orderId` patterns, entity loading cannot happen: the parser can resolve entities **before** facets are applied.

### 14.3. Keep JAXB Context Paths Fixed to Contract Versions

In contract-first Spring-WS, compile JAXB classes from versioned, trusted XSDs. Never download a caller-supplied `xsi:schemaLocation` as a "new schema version" to generate or accept bindings at runtime.

A safe pipeline:

~~~text
Trusted XSD/WSDL v1
    -> Build-time XJC
    -> JAXB package v1
    -> Secure SOAP parsing
    -> XSD validation (trusted resources)
    -> @Endpoint
~~~

When the contract evolves to v2, manage versioning and interoperability deliberately. Never let partner XML requests dictate where the schema compiler fetches XSDs.

## 15. `SchemaFactory` and `Validator`: Blocking External Schema Access

XML Schema differs from DTD, yet XSD can use `xs:include`, `xs:import`, or `xs:redefine` depending on schema version to load external documents. With untrusted `schemaLocation` or unrestricted network resolvers, the schema compiler can be abused or become non-reproducible.

A helper validating against a **single XSD packaged on the classpath**:

~~~java
import java.io.InputStream;

import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

import org.springframework.core.io.ClassPathResource;
import org.w3c.dom.Document;

public final class OrdersXsdValidator {

    private final Schema schema;

    public OrdersXsdValidator() throws Exception {
        SchemaFactory factory =
            SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI
            );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        ClassPathResource resource =
            new ClassPathResource("xsd/orders-v1.xsd");

        // This XSD must be a trusted resource without external
        // includes/imports, or paired with an appropriate local resolver.
        schema = factory.newSchema(resource.getURL());
    }

    public void validate(InputStream xml)
            throws Exception {

        // Reject DOCTYPE before XSD validation.
        Document safeDom = SecureXml.parse(xml);

        Validator validator = schema.newValidator();
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        validator.validate(new DOMSource(safeDom));
    }
}
~~~

In this example, `SecureXml.parse` is the helper from Section 11. `Schema` can be shared across threads when the implementation obeys JAXP thread-safety rules; `Validator` is mutable and **must not be shared concurrently** across threads. If multiple XSD files with imports/includes are required, configure a **controlled local resolver/catalog** rather than lifting restrictions to fetch over the internet.

### 15.1. XSD Resource Paths Still Carry a Base URI

`schemaFactory.newSchema(resource.getURL())` can use the resource URL as the base URI for relative imports/includes. When `ACCESS_EXTERNAL_SCHEMA=""`, a dependency referenced via an external URL will be blocked (as intended by policy). If the contract spans multiple schemas, supply **corresponding trusted local sources** to the compiler.

Never "fix" startup errors by setting:

~~~java
factory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA,
    "all"
);
~~~

just to make imports work. That opens unrestricted external access without verifying that dependencies are trustworthy.

### 15.2. XML Catalogs and `LSResourceResolver`

A strategy for XSD dependencies:

- Package all approved v1/v2 XSDs inside the JAR/WAR.
- Map namespaces/system IDs in a local catalog.
- Use `LSResourceResolver` or a framework resolver to return only approved resources.
- Fail if an import points to an unknown namespace/system ID.
- Test schema compilation in CI and at startup.
- Never rely on DNS or external HTTPS to build `Schema` per request.

Note: in some JAXP implementations, a trusted custom resolver can supply resources even when `ACCESS_EXTERNAL_SCHEMA` is restricted. Therefore, the resolver itself must enforce an allowlist; do not rely solely on the property to constrain custom code.

### 15.3. Never Fetch XSDs from Client-Sent URLs

A SOAP client may add `xsi:schemaLocation` to a payload, but the application must validate using **schemas configured from its contract**, never fetching an XSD from a client-chosen hostname. This matters for both security and interoperability.

## 16. `TransformerFactory` and XSLT Also Need External-Access Policies

If an application uses XSLT or `TransformerFactory` to transform SOAP payloads, it encounters additional document-loading mechanisms such as stylesheet imports/includes, XSLT `document()`, or custom resolvers.

A restrictive configuration:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;

TransformerFactory factory =
    TransformerFactory.newInstance();

factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);

factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_DTD, ""
);

factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
);

Transformer transformer =
    factory.newTransformer();
~~~

For an untrusted XML `StreamSource`, **do not assume** transformer attributes alone block all parser paths. Pre-parse with a secure DOM/SAX parser and pass a `DOMSource`/`SAXSource`, while also bounding output/result size.

### 16.1. `ACCESS_EXTERNAL_STYLESHEET` Differs from `ACCESS_EXTERNAL_SCHEMA`

- `ACCESS_EXTERNAL_DTD` restricts external DTD/entity access.
- `ACCESS_EXTERNAL_SCHEMA` restricts schema access in validation infrastructure.
- `ACCESS_EXTERNAL_STYLESHEET` restricts stylesheet/document access in XSLT/Transformer.

They apply to **different XML processors**. An application not using XSLT may not configure `TransformerFactory`, but if it uses XSLT, it cannot rely on settings from an adjacent `DocumentBuilderFactory`.

### 16.2. Custom `URIResolver`s Are a Notable Risk Surface

If `TransformerFactory`/`Transformer` uses a custom `URIResolver`, application code itself may fetch HTTP/file resources. The resolver must enforce an allowlist and local resource mapping, never dereferencing arbitrary URLs from stylesheets or external input.

### 16.3. XInclude Is Separate from DTD External Entities

XInclude is a distinct inclusion mechanism (`http://www.w3.org/2001/XInclude`). Disabling external general entities does not prove XInclude is disabled if another processor handles XInclude. On DOM factories, call `setXIncludeAware(false)` when unneeded and test the actual provider.

## 17. SOAP Message Factories and the Pre-Endpoint Parse Boundary

Spring-WS can use SAAJ or other XML message factories depending on version and dependencies. A `SaajSoapMessageFactory` wraps a SOAP provider; its underlying XML parser lives in the provider/runtime and does not automatically inherit settings from a separate `DocumentBuilderFactory` bean defined elsewhere.

Example:

~~~text
HTTP POST /ws
    -> MessageDispatcherServlet
    -> WebServiceMessageFactory creates SoapMessage
    -> SOAP Envelope parsed
    -> WS-Security/EndpointInterceptor
    -> @PayloadRoot / @RequestPayload
    -> @Endpoint method
~~~

If the parser at "SOAP Envelope parsed" already accessed an external resource, a subsequent interceptor inspecting XML is **too late** to stop the side effect. Therefore, evaluate the specific XML parser used by the message factory/runtime.

### 17.1. There Is No Universal Setter Across All SOAP Providers

Do not invent a call like:

~~~java
soapMessageFactory.setDisallowDoctype(true);
~~~

and treat it as a universal Spring-WS API without verification. Depending on the message factory, XML provider, and Spring-WS major version, DTD/entity restrictions may reside in:

- The XML parser/transport handler configuration used by the framework.
- The XML provider (SAAJ, Axiom, or equivalent).
- A custom transform's factory/resource resolver.
- An upstream XML ingress filter that handles encoding/streams properly.
- An updated XML library that already blocks DTDs by default, verified by tests.

Thus the concrete action is to **verify the actual parser** and write SOAP integration tests, rather than inventing non-existent setters.

### 17.2. SOAP Clients Also Handle Untrusted XML Paths

`WebServiceTemplate` receives responses from remote servers and the SOAP factory parses them. Even over HTTPS, an application needs defense-in-depth in case a response is malformed or a remote server is compromised. A client that only configures `Jaxb2Marshaller` without checking its SOAP provider's parsing behavior has not proven its full response path is XXE-safe.

### 17.3. XML Attachments and Multipart

If a service supports SOAP with Attachments or MTOM, attachment contents may be read and parsed separately as XML. That becomes **a second XML parser ingress**, which does not automatically inherit Envelope parser protections. Enforce attachment size limits, content types, XML feature restrictions, and external access blocks independently.

## 18. XSD Validation, SOAP Faults, and XML Parser Protection Are Three Distinct Layers

Suppose a client sends a payload with `orderId=ABC`, failing `ORD-[0-9]+`. `PayloadValidatingInterceptor` can generate a validation error and SOAP Fault per policy.

If the XML has a DOCTYPE containing an external entity, the parser should **reject the DOCTYPE at a lower layer**. Expecting the exact same Fault type as an XSD error is unnecessary; this may surface as a SOAP message creation or XML parse error.

If a WS-Security signature in the SOAP Header is invalid, failure must follow WS-Security policy. Do not lump everything together as "Schema invalid".

| Scenario | Detection Layer | Expected Behavior |
|---|---|---|
| Malformed XML | XML parser | Reject early, do not run domain logic |
| XML with forbidden DOCTYPE | Secure XML parser | Reject early, zero external I/O |
| XML external DTD URL | Parser/resolver | No network access from untrusted XML |
| XSD pattern mismatch | Schema validator | SOAP validation Fault/error per policy |
| Invalid SOAP Header signature | WS-Security | Reject, do not process business logic |
| JAXB class mapping failure | OXM/unmarshaller | Contract/mapping error |
| User lacks permission to view order | Authentication/authorization | Domain/security rejection |

### 18.1. Do Not Expose Parser Internals in SOAP Faults

If a parser throws an exception containing an absolute path or URL of an external entity, **never copy the raw error message** into a SOAP Fault returned to an untrusted client. Public Faults can return a safe error code like `INVALID_XML_REQUEST`, a correlation ID, and a generic message; internal logs must apply masking per policy.

### 18.2. Payload Validation Does Not Replace Authentication/Authorization

XML that is XSD-valid and free of DOCTYPE can still request an unauthorized operation. Conversely, a valid WS-Security signature does not permit the parser to fetch external entities. Security layers must work together rather than substitute for one another.

## 19. Distinguishing XXE, XML Signature Wrapping, and XPath Injection

All relate to XML, yet their conditions and defenses differ:

| Vulnerability Class | Focus | Primary Defense |
|---|---|---|
| XXE | External entities/DTD cause parser to access resources | Forbid DTD, external access restrictions, safe resolver |
| Entity expansion DoS | Internal entities amplify content excessively | DTD off, parser resource limits |
| XML Signature Wrapping | Mismatch between signed XML region and business-processed node | Verify WS-Security nodes/IDs, schema/profile |
| XPath injection | Untrusted input concatenated into XPath expressions | Proper parameterization/escaping and query limits |
| XSLT external document access | Stylesheets fetch external resources | `ACCESS_EXTERNAL_STYLESHEET`, URIResolver allowlist |
| XInclude SSRF/file access | Including external XML via URI | Disable XInclude or policy-enforced resolver |
| Oversized XML / Deep XML | Huge or deeply nested XML causing CPU/RAM pressure | Request size, depth/time/concurrency limits |

A service can defend properly against XXE and still suffer XML Signature Wrapping if signature verification passes while business code processes the wrong DOM node. Never mark a service "XML secure" simply because one negative XXE test passes.

### 19.1. Well-Formed vs Valid vs Authenticated vs Authorized

- **Well-formed**: syntactically valid XML.
- **Schema-valid**: payload conforms to a trusted XSD.
- **Authenticated**: identity of source/endpoint verified.
- **Integrity-protected**: content within signature scope has not been altered.
- **Authorized**: source is permitted to perform the business operation.
- **Safe-to-process**: parser/input/resource limits satisfy policy.

A message can satisfy the first four and still cause DoS via oversized XML, or be XSD-valid while the sender lacks permission.

## 20. What If Legacy DTDs Are Truly Required?

Some legacy XML protocols or documents require DTDs. In those cases, you cannot "unconditionally forbid DOCTYPE" without breaking the contract. Instead of opening unrestricted external entity resolution:

1. **Classify the data**: which document types require DTDs, from whom, and with which identifiers?
2. **Bundle trusted DTDs** in the classpath or a local catalog.
3. **Allowlist resolver** mapping only approved public/system IDs.
4. **Zero network access** to system IDs chosen by XML input.
5. **Bound entity expansion and resources**.
6. **Never share the permissive parser** with external SOAP data that does not need DTDs.
7. **Write dedicated security tests** for internal/external DTDs and dependency references.
8. **Document a migration plan** toward XSD/no-DTD where feasible.

### 20.1. `EntityResolver` Allowlist Logic

Pseudocode:

~~~java
// PSEUDOCODE: policy logic, not a complete implementation.
resolveEntity(publicId, systemId):
    if (publicId, systemId) == approvedLegacyCatalogKey:
        return trustedClasspathDtd()
    else:
        throw XmlPolicyViolation(
            "Unknown external entity identifier"
        )
~~~

A resolver can return an `InputSource` backed by a controlled DTD. Never simply return `new URL(systemId).openStream()` for arbitrary requests: that hands destination control to the caller's XML input.

### 20.2. Local Catalogs Do Not Exempt Content Review

Bundled DTD files must be reviewed and versioned. If a DTD defines parameter entities or imports pointing to the network, the resolver must still block unauthorized nested external accesses. Test all dependency paths and fail when the catalog is incomplete.

### 20.3. Separate Parser Profiles

A sound architecture:

~~~text
Public SOAP ingress:
    DTD prohibited
    External access prohibited
    Size/depth limits

Trusted legacy XML import:
    DTD allowed only via local catalog
    External network prohibited
    Expansion/resource limits
    Isolated permissions and separate tests
~~~

Never let one legacy use case weaken all SOAP endpoints and SOAP client responses.

## 21. Testing XXE: Prove Zero External I/O

A parser policy is trustworthy only when verified on the **exact XML provider and entry point** running in production.

Goals of security tests:

1. Normal XML is processed accurately.
2. XML containing DOCTYPE is rejected when required by policy.
3. External entities referencing a harmless file are not read.
4. External DTD/network access does not occur.
5. Internal expansion cannot bypass parser policy.
6. XSD validation still works on valid XML, without substituting for DTD blocking.
7. SOAP endpoints do not execute domain logic when requests are rejected.
8. SOAP clients reject responses containing DTDs/external entities.
9. Schema/Transformer imports resolve only to permitted sources.
10. Parser factory/security settings remain intact across JDK/Spring-WS/XML provider upgrades.

### 21.1. Positive Fixture: XML Without DTD

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
</ord:GetOrderRequest>
~~~

This fixture conforms to `orders-v1.xsd` when the contract defines matching elements and namespace. Parser tests should parse it, read the root QName with namespace, and extract the right `orderId`.

### 21.2. Negative Fixture: Internal DTD, No External Fetch

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE GetOrderRequest [
    <!ENTITY orderId "ORD-2048">
]>
<GetOrderRequest>&orderId;</GetOrderRequest>
~~~

When parser policy is **forbid all DOCTYPEs**, this fixture must be rejected **even though the entity is internal and harmless**. This checks policy consistency, not merely blocking one external URL.

### 21.3. Negative Fixture: SOAP Envelope with DOCTYPE

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE Envelope [
    <!ENTITY demo "ORD-2048">
]>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>&demo;</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

An actual SOAP ingress test must ensure the message factory rejects the document before XML entity replacements are used. Do not merely assert that payload validation produces a SOAP Fault and assume external access was prevented.

### 21.4. Negative Fixture: External Entity Pointing to a Dummy File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE Envelope [
    <!ENTITY externalText SYSTEM "file:///tmp/xxe-demo-only.txt">
]>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>&externalText;</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

Never place real secrets at this path. When the parser policy rejects DOCTYPE, the test expects the parser to **fail early** with no attempt to open the file. You can use a custom `EntityResolver` that records any attempt and throws an error; note that the parser may reject DOCTYPE before the resolver is even invoked, which is also safe behavior.

### 21.5. Do Not Use Huge DoS Payloads in Shared CI

To test entity expansion/resource limits, use small, size-controlled fixtures with appropriate test timeouts and memory limits. Never launch an actual "billion laughs" payload on shared CI or operational hosts just to prove exhaustion.

## 22. Unit Testing `SecureXml.parse`

A minimal JUnit 5 test for the DOM helper from Section 11:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

class SecureXmlTest {

    private static ByteArrayInputStream bytes(String xml) {
        return new ByteArrayInputStream(
            xml.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void acceptsNormalXmlWithoutDtd() throws Exception {
        String xml = """
            <order><id>ORD-2048</id></order>
            """;

        Document dom = SecureXml.parse(bytes(xml));

        assertEquals(
            "order",
            dom.getDocumentElement().getNodeName()
        );

        assertEquals(
            "ORD-2048",
            dom.getDocumentElement()
                .getElementsByTagName("id")
                .item(0)
                .getTextContent()
        );
    }

    @Test
    void rejectsEvenInternalDoctype() {
        String xml = """
            <!DOCTYPE order [
                <!ENTITY value "ORD-2048">
            ]>
            <order>&value;</order>
            """;

        assertThrows(
            SAXException.class,
            () -> SecureXml.parse(bytes(xml))
        );
    }
}
~~~

This test verifies the **DOM parser helper**, not that another Spring-WS SOAP provider uses that helper. Add integration tests for real SOAP requests/responses.

If a parser implementation throws a different error due to API/provider setup, investigate the exact root cause rather than loosening the test to `assertThrows(Exception.class, ...)` and assuming protection works.

### 22.1. Test Fail-Closed Behavior at Startup

A parser provider may not support `disallow-doctype-decl`. If that provider is selected, policy requires **refusing to start the unsafe XML processing path**.

Tests should cover factory creation, applying all flags, and parsing a DTD fixture. Asserting only that `setFeature(...)` methods do not throw does not prove the provider enforces them as documented.

### 22.2. Verify Escaped Values Are Not Broken

A safe parser must still handle valid XML such as:

~~~xml
<note>R&amp;D &lt;production&gt;</note>
~~~

DTDs are not needed to decode `&amp;`/`&lt;`. If a system "prevents XXE" by rejecting every `&` character, it breaks valid XML and is no substitute for proper XML parser policy.

### 22.3. Negative Tests Must Not Produce External Side Effects

For external URLs, use an **authorized local HTTP test server**, count inbound requests, and assert **zero external fetches**; or use an entity resolver that logs attempts while blocking I/O. Never point XXE tests at arbitrary internet endpoints, internal services, or real infrastructure metadata services.

## 23. Spring-WS Server Integration Tests vs Parser Unit Tests

An XML string without a DTD passed directly to `MockWebServiceClient` can traverse a different code path than raw HTTP bytes parsed by `MessageDispatcherServlet`/the SOAP provider.

Thus there are multiple test layers:

| Layer | Tool | What It Proves |
|---|---|---|
| Parser unit | `SecureXml.parse`, SAX/StAX helpers | Application-created parsers block DTD/external access |
| Endpoint unit | `MockWebServiceClient`/Spring-WS test | Endpoint mapping, SOAP Faults, domain side effects |
| HTTP integration | SOAP POST to embedded servlet test server | Whether message factory/transport parser handling raw XML is safe |
| Client transport integration | Fake HTTP SOAP server returning XML with DOCTYPE | Whether actual SOAP response parser/JAXB blocks it |
| Contract test | Trusted XSD/JAXB/XML fixtures | QNames, schema facets, WSDL binding |
| Security integration | WSS4J/TLS test configuration | Signatures, tokens, certificates, replay policy |

**Strength of HTTP integration tests:** they send raw XML requests containing `DOCTYPE` right at the start of the document and observe SOAP message factory behavior before any endpoint runs.

### 23.1. Expectations for Requests Containing DOCTYPE

A thorough test should assert:

1. The response is rejected per the runtime's HTTP/SOAP error policy.
2. Domain service mocks are never invoked.
3. No database writes or queue publishes occur.
4. The parser does not access external files/networks.
5. Raw XML or system paths are not logged.
6. Metrics classify the rejection as `XML_POLICY_REJECTED`/`INVALID_XML`, not miscounted as a business error.

Do not assume every Spring-WS version returns the exact same SOAP Fault code or HTTP status when parsing fails **before** endpoint mapping. Some parser failures may not even produce a valid SOAP Envelope response. Align tests with the deployed policy.

### 23.2. Expectations for SOAP Clients Receiving Dangerous Responses

If a partner returns a SOAP response with a forbidden DOCTYPE, the client must not:

- Read the external entity.
- Unmarshal the message as a valid response.
- Mark the operation successful.
- Retry endlessly if the response violates XML security policy.

The client should surface the error to integration/contract handling and observe it safely. `ClientInterceptor.handleFault` will not necessarily run, because parser failures can occur **before a SOAP Fault object exists**.

### 23.3. Re-Verify on Runtime Upgrades

After upgrading Spring Boot/Spring-WS, Java/Jakarta XML Bind, SAAJ provider, Xerces, StAX provider, or WSS4J, re-run at least:

- DOM/SAX/StAX DTD rejection.
- SOAP Envelope DTD rejection.
- SOAP client response DTD rejection.
- Local XSD imports/includes.
- XSLT external access restrictions if XSLT is used.
- SOAP 1.1 and SOAP 1.2 conformance.
- WS-Security signatures and Fault handling.

Never infer from release notes alone that all XML parsers are secure by default.

## 24. Observability, Logging, and Handling XML Policy Violations

A blocked DTD event can be logged as:

~~~text
event=xml_policy_rejected
service=orders-soap
operation=GetOrder
stage=soap_message_parse
policy=doctype_forbidden
partner_alias=partner-a
correlation_id=<approved-safe-id>
outcome=rejected
~~~

This illustrates format only, not a requirement to log fields before they are verified. If parsing fails before WS-Addressing headers are read, do not extract Action/MessageID from untrusted XML and present them as verified.

### 24.1. Never Output External Resource Content in Logs

If a parser error includes paths or URLs, never place the raw error stack in a public SOAP Fault. For internal logs, apply data minimization and masking, especially since system IDs can be attacker-controlled.

### 24.2. Metric Labels Should Have Bounded Cardinality

Good labels:

~~~text
parser=dom
policy=doctype_forbidden
channel=soap_inbound
result=rejected
~~~

Avoid using arbitrary external entity URIs, raw XML bodies, request UUIDs, file paths, or full error messages as metric labels. They have high cardinality and can leak sensitive data.

### 24.3. Alert on Trends, Not Just Single Events

Isolated XML policy violations can come from buggy clients or tests; bursts of blocked requests can indicate probing. Monitor rates, authorized source dimensions, failure phases, and resource impact. Never automatically log raw payloads for "security analysis" if they contain sensitive data.

## 25. Common Configuration Mistakes

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Parser still opens external URLs | External entities/DTD loading not disabled at actual entry point | Factory/provider, resolver, integration test |
| DOM helper is safe but SOAP service still vulnerable to XXE | SOAP message factory parses before helper | Raw HTTP SOAP test, SOAP provider |
| Only `setExpandEntityReferences(false)` disabled | Does not reliably block I/O or external entity resolution | Forbid DOCTYPE, access restrictions |
| Only `FEATURE_SECURE_PROCESSING` enabled | May not block all external access | Explicit access properties and tests |
| Unsupported feature ignored and service still runs | Exception caught and swallowed | Fail closed, pick compliant parser |
| SAX uses reader from different factory | Settings not applied to actual `XMLReader` | Inspect reader/provider |
| StAX still processes DTD | Provider ignores `SUPPORT_DTD` as expected | External resolver + negative tests |
| JAXB `setSchema` set but external entity still read | XSD validation does not replace parser security | Secure Source and OXM config |
| XSD compilation fails after hardening | `xs:import` needs resources | Local catalog/`LSResourceResolver` |
| XSLT loads external documents | Transformer/`URIResolver` unrestricted | `ACCESS_EXTERNAL_STYLESHEET` |
| DOCTYPE placed inside SOAP Body | Malformed XML | Remember DOCTYPE belongs in document prolog |
| Request protected but response unprotected | Client SOAP factory uses different parser | Client transport integration |
| Endpoint sees no request yet file/network I/O occurs | Parsing happens before endpoint mapping | Control message factory |
| XML without DTD still causes DoS | Oversized/deep body or expensive XSLT | Size/depth/time/concurrency limits |
| Changing parser config breaks WS-Security signature | XML normalization/transform altered message | Signature coverage/canonicalization tests |

### 25.1. Investigation Workflow for Suspected XXE

1. Identify the actual **XML entry point**: HTTP SOAP request, client response, file import, attachment, WSDL/XSD parser, or XSLT.
2. Identify the parser/provider and where the factory is instantiated.
3. Check whether the XML contains DOCTYPE or external references via safe logs or test fixtures.
4. Verify security flags and resolvers are actually applied to the object performing the parse.
5. Check for secondary XML parsing paths (DOM→StreamSource→JAXB).
6. Check runtime network/file access using legitimate, controlled monitoring.
7. Audit library/provider versions and defaults rather than assuming "a newer JDK is already safe".
8. Write a regression test producing zero external side effects.
9. Configure fail-closed behavior, restrict filesystem/network permissions, and bound resources.
10. Verify legitimate SOAP operations still parse and validate after hardening.

Never disable security flags just to make a legacy DTD import work; resolve resources through a trusted catalog instead.

## 26. Hands-On Exercise: Hardening the `GetOrder` SOAP Service

Suppose a Spring-WS service has:

~~~text
POST /ws/orders
  -> SOAP 1.1 Envelope
  -> GetOrderRequest / GetOrderResponse
  -> JAXB generated classes
  -> PayloadValidatingInterceptor
  -> OrdersEndpoint
~~~

The application also has a legacy partner XML import feature using DTDs and exports XML reports via XSLT.

### Tasks

1. Diagram **all XML entry points and parsers**: SOAP factory, JAXB, DOM/SAX/StAX, XSD, XSLT.
2. Classify which XML sources are **untrusted** and which are trusted resources.
3. Write an XSD defining `GetOrderRequest` and a constraint for `orderId`.
4. Write a valid SOAP request without DTD and verify the endpoint receives the right QName.
5. Build `SecureXml.parse` forbidding DOCTYPE and external access; test with simple XML.
6. Test that a harmless internal DOCTYPE is rejected.
7. Test that an external entity referencing a **dummy local file** is not read.
8. Test that an external DTD referencing a **fake HTTP server** generates zero requests.
9. Test malformed XML separately from parser-policy violations.
10. Test a SOAP HTTP POST with DOCTYPE is blocked before the domain service.
11. Test a SOAP client receiving a response with DOCTYPE rejects it without accessing external resources.
12. Test `SchemaFactory`/`Validator` with trusted XSDs, blocking unknown schema URLs.
13. If the XSD uses include/import, implement an `LSResourceResolver` returning only cataloged resources.
14. Configure `TransformerFactory` to block external DTD/stylesheet access and test it.
15. For the legacy DTD import, create a separate parser profile using only a local catalog and strict resource limits.
16. Run regressions for SOAP 1.1/1.2 and JAXB nil/namespace semantics.
17. Verify WS-Security signatures/timestamps are not inadvertently altered by hardening.
18. Measure XML body sizes, CPU/memory, latency, and policy-blocked request counts.
19. Ensure SOAP Faults/logs never leak file paths, external URLs, or secrets.
20. Document the fail-closed policy when a provider does not support a protection feature.

**Acceptance criteria:** Normal SOAP requests/responses still follow the contract; all DOCTYPEs are blocked on untrusted SOAP inputs; zero external file/network accesses occur via entities; legacy DTDs work only through a trusted catalog; resource limits and security tests are repeatable on the target runtime.

### 26.1. Scenario Question A

A development team enables `PayloadValidatingInterceptor` and confirms requests with invalid `orderId` patterns return a SOAP Fault. They conclude the service cannot be vulnerable to XXE. Where does this reasoning fail? Point out which parser can read external entities **before** the validator, and describe a negative test proving external I/O is blocked.

### 26.2. Scenario Question B

An XSD uses `xs:import` from a shared namespace. After setting `ACCESS_EXTERNAL_SCHEMA=""`, schema compilation fails because the import cannot be found. Should `ACCESS_EXTERNAL_SCHEMA="all"` be set to make it run again? Propose how to package XSDs with a local resolver/catalog while keeping external access restricted.

## 27. Pre-Release Checklist for a SOAP Service with Secure XML Processing

- [ ] Identified all XML entry points and parser implementations.
- [ ] Disallowed DOCTYPE from untrusted SOAP XML when the contract does not require DTDs.
- [ ] Blocked external general entities, external parameter entities, and external DTD loading.
- [ ] Configured `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` on applicable JAXP processors.
- [ ] Enabled `FEATURE_SECURE_PROCESSING` without treating it as a replacement for other controls.
- [ ] Disabled XInclude when unneeded.
- [ ] Avoided relying solely on `setExpandEntityReferences(false)` or raw XML string scanning.
- [ ] Ensured parsers fail closed per policy when security features are unsupported.
- [ ] Verified SOAP message factory and JAXB/OXM on the actual runtime, not just isolated DOM helpers.
- [ ] Hardened client SOAP response parsing as well.
- [ ] Configured XSD compilation with trusted resources/resolvers, never fetching client-chosen URLs.
- [ ] Restricted XSLT/Transformer external access if used.
- [ ] Isolated legacy DTDs into a separate profile resolving only from a local catalog allowlist.
- [ ] Bounded request body size, attachment size, XML depth, entity limits, timeouts, and concurrency.
- [ ] Tested XML parser policy with benign DTD and external entity fixtures.
- [ ] Verified via SOAP HTTP integration tests that domain services are not called when parsing rejects input.
- [ ] Added tests confirming zero external file/network accesses occur.
- [ ] Ensured SOAP Faults/logs/metrics do not leak secrets, file paths, or sensitive raw XML.
- [ ] Verified WS-Security, SOAP 1.1/1.2, JAXB, and WSDL/XSD interoperability still pass.
- [ ] Re-ran XXE/resource-limit tests after every JDK, Spring-WS, JAXB, or parser provider upgrade.

## 28. Key Takeaways

- **DTDs** can declare entities in internal or external subsets; `DOCTYPE` sits before the root element of an XML document.
- **External entities** can cause XML processors to access files or networks when permitted by the parser/resolver; impact depends on process privileges and how data is used.
- **XXE requires untrusted input reaching a parser capable of resolving external references**, not merely XML containing something that looks like an entity.
- **Entity expansion DoS** can occur with internal entities without any external network access.
- **Disallowing DOCTYPE when DTDs are unneeded** is simple and clear; pair it with external access restrictions, resource limits, and fail-closed behavior.
- **DOM/SAX/StAX/JAXB, `SchemaFactory`, and `TransformerFactory` have separate configuration points**; hardening one factory does not automatically protect all entry points.
- **XSD validation does not replace XXE prevention**, and WS-Security signatures do not replace XML parser hardening.
- **Spring-WS message factories can parse XML before endpoints/interceptors**, so security must be checked at the actual XML ingress boundary.
- **Legacy DTDs must go through a trusted local catalog**, never arbitrary URLs/system IDs.
- **Negative tests must prove zero external I/O**, while keeping positive SOAP/XSD/JAXB tests passing.

**Self-check question:** A Spring-WS application receives SOAP requests via `MessageDispatcherServlet` and uses `PayloadValidatingInterceptor` for XSD checks. A developer also has a separate `DocumentBuilderFactory` in a domain service with `setExpandEntityReferences(false)` set, claiming the system is completely immune to XXE. Analyze why those two measures are insufficient, state the **conditions leading to XXE**, where parsing can occur before the endpoint, the protections needed for DOM/SAX/StAX/JAXB, and design three negative tests proving SOAP input cannot read files or reach external URLs.

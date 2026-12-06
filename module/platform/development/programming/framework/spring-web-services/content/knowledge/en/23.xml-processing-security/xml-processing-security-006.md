# Using Trusted Schemas, Local Resolution, and Contract Resource Controls

A **contract-first** SOAP service relies on XSD/WSDL so parties exchange clearly structured XML. However, a SOAP request carrying `xsi:schemaLocation` or a WSDL containing `xs:import` **never grants** a sender authority to tell the server to fetch schemas, DTDs, or referenced documents over the network. When an XML parser or schema compiler accesses uncontrolled URLs, the system faces **XXE**, **SSRF**, data leakage, external network dependencies, unintended contract changes, and resource exhaustion.

In module **SPRING_WEB_SERVICES**, applications build contract-first SOAP services: designing XSD/WSDL, generating JAXB bindings, building `@Endpoint` and `WebServiceTemplate`, and handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. This lesson belongs to the **XML Processing Security** chapter and focuses on three tightly coupled principles:

1. **Use trusted schemas:** schemas must come from application-managed, approved contract versions and never be controlled by input data.
2. **Resolve locally:** `xs:include`, `xs:import`, `wsdl:import`, and other references must go through an allowlist/catalog, never fetching arbitrary HTTP/file/UNC URLs.
3. **Control contract resources:** XML validation is not just structural checking; it also requires bounding bytes, node counts, depth, entity expansion, schema compilation, processing time, memory, MIME attachments, and concurrency.

> **Core principle:** use only released, version-pinned XSDs/WSDLs resolved from trusted sources; block external resource access by default; enforce resource limits before/during parsing; and treat XSD validation, XML parser hardening, and WS-Security as **distinct layers**, never substitutes for one another.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **managed schemas**, **sender-supplied `schemaLocation` hints**, and **published WSDLs**.
- Explain the relationships among `targetNamespace`, `xs:include`, `xs:import`, `schemaLocation`, and `QName` during schema resolution.
- Design a **local resource catalog/allowlist** and an `LSResourceResolver` that serves only approved XSDs.
- Use JAXP `SchemaFactory`, `Schema`, and `Validator` with `XMLConstants.FEATURE_SECURE_PROCESSING` and `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA`.
- Configure XML parsers (DOM, SAX, StAX) to **reject DTDs/external entities** and handle support differences across providers.
- Integrate schema validation into Spring-WS via `PayloadValidatingInterceptor`, `Jaxb2Marshaller`, and client tests.
- Recognize **XXE**, **SSRF**, **billion laughs/entity expansion**, deeply nested XML, overly complex schemas, CPU-heavy regex facets, and oversized MIME/MTOM payloads.
- Classify errors across XML parsing, schema resolution, contract violations, SOAP Faults, HTTP/transport, and WS-Security.
- Design positive/negative tests proving **zero external resource fetches**, zero reliance on client-supplied schemas, and resilience against oversized requests.

## 2. Trust Boundaries in XML Processing

An XML request arriving from a partner over the internet or an internal network must still be treated as **untrusted data**, even when the HTTP connection uses HTTPS or mTLS. TLS protects the transport channel and can authenticate the partner; it **does not guarantee** every XML value matches the contract or is safe for the parser.

```mermaid
flowchart TD
    A["SOAP request from network / partner"] --> B["HTTP body size + timeout"]
    B --> C["Hardened XML/MIME parser"]
    C --> D["SOAP Envelope + QName dispatch"]
    D --> E["Approved XSD from classpath / catalog"]
    E --> F["XSD validation / JAXB OXM"]
    F --> G["WS-Security + authentication / authorization"]
    G --> H["Business logic"]
    A -. "xsi:schemaLocation / DOCTYPE / URL" .-> X["Never auto-fetch input-controlled URIs"]
    E --> Y["Local-only resolver + schema allowlist"]
```

This diagram is a **responsibility model**, not a fixed interceptor execution order for every Spring-WS configuration. Some security checks may run before validation; HTTP/TLS may reject before the parser; endpoint mapping may fail before `PayloadValidatingInterceptor`. Regardless of order, **never use uncontrolled input to choose the trusted schema source**.

### 2.1. Four Content Categories Commonly Confused

| Input / Resource | Who Controls It? | Policy |
|---|---|---|
| SOAP request XML and `xsi:schemaLocation` | Caller/partner | **Do not trust**; treat as data only, never as a directive to fetch schemas |
| Bundled XSD/WSDL in the application | Contract release team | **Trusted source**, versioned/hashed/QA-checked with change control |
| XSD/WSDL imports from verified dependencies | Build/release pipeline | Permitted via fixed list and clear provenance |
| Dynamic URLs, file paths, or catalog entries from requests | Potentially attacker-controlled | **Must not** be fed to parsers/compilers via default paths |

Even a syntactically **valid** XSD schema may not be trustworthy: it could loosen validation rules, import extra types, or consume excessive CPU. "Parseable" differs from "approved".

## 3. Which Attack Classes Must Be Defended Against?

| Threat | Exploited Point | Consequence |
|---|---|---|
| XXE (XML External Entity) | External DTD/entities in XML parser | File read, HTTP calls, data leakage, or parse errors |
| SSRF | Parser/compiler fetching schemas, DTDs, external resources | Connections to internal hosts, metadata endpoints, or internet |
| Schema poisoning | Picking XSD from untrusted `xsi:schemaLocation` | Validator checks against wrong/fake contract |
| Supply-chain schema drift | Fetching schemas from URLs that change over time | Same build/runtime version behaves with altered contract |
| Entity expansion bomb | Internal/external entities with repeated expansion | Sharp CPU/heap spikes, denial of service |
| Deep/wide XML | DOM/SAX/StAX/validator | Stack, CPU, memory, parser limits |
| Overly complex XSD | Schema compilation, model groups, recursion | High startup CPU/heap and init time |
| CPU-heavy regex facets | `xs:pattern`/schema validator | Abnormal validation latency |
| Oversized auxiliary resources | `xs:import`, `xs:include`, WSDL imports | Increased network/disk/memory usage and latency |
| Large MTOM/multipart | MIME decoder, attachment streams | Connection/heap/disk exhaustion, temp file explosion |
| Error-message leakage | SOAP Faults/logs with raw parser errors | Exposing internal paths, raw XML, PII |
| Signature wrapping/mismatch | WS-Security + parser/QName assumptions | Processing an unsigned element by mistake |

No single configuration flag prevents all of these. **`ACCESS_EXTERNAL_SCHEMA`** covers one class of external access; **`FEATURE_SECURE_PROCESSING`** applies provider limits/policies; **size/depth/concurrency** must be enforced separately at gateway and parser layers; and **WS-Security** handles authentication and integrity.

## 4. Sample Contract: Two XSDs with Separate Namespaces

Consider a SOAP service accepting authenticated payment orders. It uses one business XSD and one shared-types XSD:

```text
xsd/
  orders-v1.xsd
  common-types-v1.xsd
```

Business namespace:

```text
urn:example:orders:v1
```

Common namespace:

```text
urn:example:common:v1
```

### 4.1. `common-types-v1.xsd` (Shipped with the Application)

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:common:v1"
    xmlns:com="urn:example:common:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="RequestIdType">
        <xs:restriction base="xs:token">
            <xs:pattern value="REQ-[0-9]{4}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="MoneyType">
        <xs:restriction base="xs:decimal">
            <xs:totalDigits value="12"/>
            <xs:fractionDigits value="2"/>
            <xs:minInclusive value="0"/>
        </xs:restriction>
    </xs:simpleType>
</xs:schema>
```

### 4.2. `orders-v1.xsd` Referencing Types from Another Namespace

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:import
        namespace="urn:example:common:v1"
        schemaLocation="common-types-v1.xsd"/>

    <xs:element name="SubmitOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="com:RequestIdType"/>
                <xs:element name="orderId"
                            type="xs:string"/>
                <xs:element name="amount"
                            type="com:MoneyType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="com:RequestIdType"/>
                <xs:element name="accepted"
                            type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

These are two **complete illustrative XSDs** for the types and elements used in this lesson. `xs:import` is needed because `MoneyType` and `RequestIdType` belong to a **different** namespace than orders. `schemaLocation="common-types-v1.xsd"` is a reference inside an **application-managed trusted XSD**, yet the parser **should still never blindly open relative or HTTP paths** without a resolver/allowlist.

### 4.3. Contract-Compliant SOAP Request

```xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1">
    <ord:requestId>REQ-0001</ord:requestId>
    <ord:orderId>ORD-101</ord:orderId>
    <ord:amount>150.50</ord:amount>
</ord:SubmitOrderRequest>
```

**Common mistake:** `requestId` has *type* `com:RequestIdType`, yet the **element** `requestId` still belongs to namespace `urn:example:orders:v1` because `elementFormDefault="qualified"` is set in `orders-v1.xsd`. A type's namespace **does not move child elements into that namespace**.

XML using `com:requestId` fails schema validation unless the contract declares that element with that QName.

## 5. `xs:include` vs `xs:import`: Different Semantics

| Mechanism | Namespace Relationship | Role | Risk If Resolved Permissively |
|---|---|---|---|
| `xs:include` | Same target namespace or chameleon include without `targetNamespace` | Merges additional schema components | Can lead to out-of-scope files, schema version drift |
| `xs:import` | Different target namespace | References components from another namespace | Fetches external schemas, alters approved types or constraints |
| `xs:redefine` | XSD 1.0 mechanism altering definitions under specific rules | Customizes components | Very hard to control compatibility and complexity |
| `xs:override` | XSD 1.1 mechanism if supported by provider | Replaces components per 1.1 rules | Not enabled by default in JAXP/XMLSchema 1.0 |

**Never handle `xs:include` by trusting arbitrary `schemaLocation` values.** Even within the same namespace, an unauthorized XSD edit could point to `../../other-contract.xsd` or an external URL.

### 5.1. A Namespace URI Is Not a Required Fetch URL

`urn:example:common:v1` is a namespace name, not a download address for an XSD. In XML Namespaces, URIs identify QNames. Even when a namespace looks like `https://schemas.example.org/common/v1`, it **does not ask the parser to send an HTTP GET** to that URI.

XSD `schemaLocation` is the hint indicating where the schema document lives; in production, you can **replace hints with local catalog mappings** and make zero network calls.

### 5.2. Verify Consistency When Cataloging Imports

An import:

```xml
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="common-types-v1.xsd"/>
```

must map only to a local schema whose `targetNamespace="urn:example:common:v1"`. If an operator accidentally points it to `common-types-v2.xsd` with another `targetNamespace`, the compiler must fail rather than silently loading a "close match".

## 6. `xsi:schemaLocation` in Client XML Is Only a Hint

A SOAP payload may include:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="urn:example:orders:v1
                        https://untrusted.example/schema/orders.xsd">
    <ord:requestId>REQ-0001</ord:requestId>
    <ord:orderId>ORD-101</ord:orderId>
    <ord:amount>150.50</ord:amount>
</ord:SubmitOrderRequest>
```

`xsi:schemaLocation` holds **namespace URI + location hint** pairs. It **does not prove the schema at that URL is authoritative**, nor grant permission to fetch schemas from it.

In contract-first clients/servers:

1. Determine the contract version from the approved endpoint/binding/QName.
2. Obtain the compiled `Schema` from a **trusted classpath/resource catalog**.
3. Validate the incoming payload against that schema.
4. Never call `SchemaFactory.newSchema()` with no explicit schema and rely on input hints.
5. Never take URLs from `xsi:schemaLocation`, `xsi:noNamespaceSchemaLocation`, or client HTTP headers to pick runtime schemas.
6. If XML includes a hint, **ignore** or reject it per policy; **never fetch it**.

**Distinguish clearly:** `xsi:type` and `xsi:nil` also live in the XML Schema Instance namespace, yet carry data semantics rather than XSD download locations. Schema validation still checks runtime types and nillable elements per contract.

## 7. What Does "Trusted Schema" Mean in the Release Process?

A file `orders-v1.xsd` on the classpath is not automatically safe merely because it sits in a JAR. You need a contract management lifecycle:

- **Controlled source:** XSDs/WSDLs pass code review, testing, and versioning.
- **Version pinning:** the `v1` schema cannot silently change due to dependency bumps or external host edits.
- **Build reproducibility:** package approved schemas into the artifact or a read-only store instead of fetching from the internet on startup.
- **Integrity/provenance:** record checksums/hashes or sign releases to detect unexpected tampering.
- **Namespace compatibility:** QName mappings and import graphs match the contract; test old clients against new servers.
- **Least privilege:** runtime accounts cannot overwrite schemas and need no outbound internet access for schema validation.
- **Audit trail:** record who changed contracts, why, when, and which interoperability tests ran.
- **Schema complexity review:** audit `pattern`s, type recursion, `maxOccurs`, and extension points for validation cost.

Remember that **"trusted schema"** means *controlled source and reviewed content*, not that the validator can drop resource limits because "the XSD is ours". A valid yet overly complex schema can still cause performance issues under adversarial inputs.

## 8. JAXP: Blocking External Access Right at `SchemaFactory`

JAXP provides controls for schema compilation and validation. In modern Java, default setups should reject external DTD/XSD access:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

public final class SecureSchemaFactories {

    public static SchemaFactory newLockedDownFactory()
            throws Exception {

        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );

        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA,
            ""
        );

        return factory;
    }
}
```

Meaning:

- `FEATURE_SECURE_PROCESSING`: enables safe-processing guards and limits in the JAXP provider. Do **not** treat it as the entire XXE/DoS policy.
- `ACCESS_EXTERNAL_DTD=""`: forbids external access protocols for DTDs within the property's scope.
- `ACCESS_EXTERNAL_SCHEMA=""`: forbids external access protocols for schema references within the property's scope.
- Empty string **differs** from `"all"`: `"all"` permits broad access and is inappropriate for untrusted inputs.
- If the provider does not support a required feature/property, configuration code must **fail closed** rather than catching and continuing with an unhardened processor.

These properties are **controls inside the JAXP provider**, not controls over network calls made by an application-written `LSResourceResolver`. If a custom resolver explicitly runs `new URL(systemId).openStream()`, the resolver itself opens a new SSRF vector. **Resolvers must enforce an allowlist before accessing any resource.**

### Never Compile Caller-Supplied Schemas

Anti-pattern:

```java
// DO NOT DO THIS with partner-sent requestXml:
String untrustedUrl = readSchemaLocationFromRequest(requestXml);

Schema schema = SchemaFactory
    .newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI)
    .newSchema(new java.net.URL(untrustedUrl));
```

This demonstrates **unsafe** behavior, not a recommended pattern. It lets untrusted XML initiate outbound network connections and choose which schema the validator enforces.

## 9. Local-Only Catalog Using `LSResourceResolver`

For XSDs with `xs:import`, we still need to resolve approved local resources. An `LSResourceResolver` used by `SchemaFactory` can map **approved namespace + `systemId` pairs** to classpath bytes instead of opening URLs.

Example allowlist table:

| Requested Namespace | Accepted `systemId` | Permitted Source |
|---|---|---|
| `urn:example:common:v1` | `common-types-v1.xsd` | `/xsd/common-types-v1.xsd` |
| Any other value | Any | **Reject** |
| `urn:example:common:v1` | `https://.../common.xsd` | **Reject** |
| `urn:example:common:v1` | `../../common.xsd` | **Reject** |

Never build classpath paths by concatenating `"/xsd/" + systemId` from arbitrary input. For larger import sets, use an **application-managed static catalog** with complete mappings; never traverse directories with `../`.

### 9.1. Resolver Pattern for a Single Approved Import

The example below uses `DOMImplementationLS` to build an `LSInput` backed by classpath bytes. This illustrates the **core configuration**, including fail-closed checks and size caps:

```java
package org.example.orders.xml;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;

import org.w3c.dom.DOMImplementation;
import org.w3c.dom.ls.DOMImplementationLS;
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public final class LocalOrderSchema {

    private static final String COMMON_NS =
        "urn:example:common:v1";
    private static final String COMMON_LOCATION =
        "common-types-v1.xsd";

    // Dedicated size limit for catalog-imported XSDs.
    private static final int MAX_IMPORTED_XSD_BYTES =
        256 * 1024;

    private LocalOrderSchema() {}

    public static Schema compile() throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DOMImplementation implementation =
            DocumentBuilderFactory.newInstance()
                .newDocumentBuilder()
                .getDOMImplementation();

        Object feature =
            implementation.getFeature("LS", "3.0");

        if (!(feature instanceof DOMImplementationLS domLS)) {
            throw new IllegalStateException(
                "DOM Level 3 Load/Save is unavailable"
            );
        }

        LSResourceResolver resolver =
            (type, namespaceURI, publicId, systemId, baseURI) -> {

            // Only the known XSD import may be resolved.
            if (!COMMON_NS.equals(namespaceURI)
                    || !COMMON_LOCATION.equals(systemId)) {
                throw new IllegalArgumentException(
                    "Disallowed schema import"
                );
            }

            try {
                byte[] bytes = readBoundedResource(
                    "/xsd/common-types-v1.xsd",
                    MAX_IMPORTED_XSD_BYTES
                );

                LSInput input = domLS.createLSInput();
                input.setByteStream(
                    new ByteArrayInputStream(bytes)
                );
                input.setSystemId(
                    "urn:local:xsd:common-types-v1.xsd"
                );
                return input;
            } catch (IOException e) {
                throw new UncheckedIOException(
                    "Approved schema unavailable", e
                );
            }
        };

        factory.setResourceResolver(resolver);

        try (InputStream root = LocalOrderSchema.class
                .getResourceAsStream("/xsd/orders-v1.xsd")) {

            if (root == null) {
                throw new IllegalStateException(
                    "Approved root XSD not packaged"
                );
            }

            StreamSource source = new StreamSource(root);
            source.setSystemId(
                "urn:local:xsd:orders-v1.xsd"
            );

            return factory.newSchema(source);
        }
    }

    private static byte[] readBoundedResource(
            String trustedPath, int maxBytes)
            throws IOException {

        try (InputStream in = LocalOrderSchema.class
                .getResourceAsStream(trustedPath)) {

            if (in == null) {
                throw new IOException(
                    "Approved XSD missing in application"
                );
            }

            byte[] bytes = in.readNBytes(maxBytes + 1);
            if (bytes.length > maxBytes) {
                throw new IOException(
                    "Approved XSD exceeds size budget"
                );
            }

            return bytes;
        }
    }
}
```

**Assumptions:** Java 17+, a JAXP provider supporting `DOMImplementationLS`, and resources packaged on the classpath as in Section 4. Exact arguments passed to `LSResourceResolver` depend on the compiler/provider; integration-test `namespaceURI` and `systemId` against your real XSD imports.

### 9.2. Key Takeaways from the Example

1. **Schema compilation runs from the local root XSD**; zero HTTP fetches occur.
2. `ACCESS_EXTERNAL_SCHEMA=""` blocks provider default external lookups.
3. The resolver **rejects** every `namespaceURI`/`systemId` outside the single allowed pair.
4. The resolver **never uses `systemId` to build a file path**, preventing path traversal.
5. `LSInput` wraps bytes read from a fixed resource, never an HTTP URL.
6. `readNBytes(maxBytes + 1)` detects oversized files without unbounded reading.
7. `StreamSource.setSystemId("urn:local:...")` supplies an identifying base URI without authorizing external `urn:` fetches.
8. If a resource is missing or the provider lacks support, compilation **fails** rather than widening access.
9. Compile **at startup or contract upgrade**, never per request.

**Important:** this example resolver allows **only one import**. If your XSD has additional valid includes/imports, expand a **controlled catalog list** rather than changing unknown cases to `return null` and letting default resolution search. Even though `ACCESS_EXTERNAL_SCHEMA=""` blocks external URLs at the provider, rejecting directly inside the resolver surfaces policy violations cleanly.

### 9.3. What Else Still Needs Checking Outside the Resolver?

- Application code might open URLs directly before calling `newSchema`. External access properties do not stop explicit application HTTP calls.
- The root XSD resource itself needs size/integrity checks if loaded from any mutable location.
- WSDL imports use different resolvers/loaders than XSD imports.
- JAXB/OXM, XSLT transformers, and SAX/DOM/StAX parsers may use separate providers/settings.
- MIME/MTOM parsers handle attachments differently and are not fully governed by `LSResourceResolver`.
- `ACCESS_EXTERNAL_SCHEMA` does not replace network egress policies at container/Kubernetes/firewall layers.

## 10. Special Notes for Same-Namespace `xs:include`

In many real schemas, root `orders-v1.xsd` may contain:

```xml
<xs:include
    schemaLocation="order-items-v1.xsd"/>
```

`xs:include` does not specify a foreign namespace pair like `xs:import`; the `namespaceURI` argument passed to the resolver can vary by case and provider. Therefore, do not blindly copy:

```java
if (!COMMON_NS.equals(namespaceURI)) {
    throw new IllegalArgumentException();
}
```

to handle **all** `xs:include`s—it may reject valid includes.

Proper design:

- Maintain a **dedicated catalog entry** for `order-items-v1.xsd`.
- Verify the target schema's namespace conforms to include/chameleon-include rules.
- Match `systemId` or the canonical catalog key **against the exact released string**.
- Bound import/include nesting depth and byte size per resource.
- Never normalize input paths via directory traversal from client-supplied schemas.
- If an include is absent from the catalog, **fail closed** and flag a contract deployment error.

A shared catalog can use standard XML Catalog formats supported by many XML libraries; what matters most is **the approved resource list and deterministic resolution**, not the file format.

## 11. Do Not Use `EntityResolver` Instead of `LSResourceResolver`

The Java XML ecosystem has several resolver interfaces:

| API | Primary Purpose | Notes |
|---|---|---|
| `org.xml.sax.EntityResolver` | SAX parser resolving external entities/DTDs | Not a complete API for resolving XSD imports in `SchemaFactory` |
| `org.w3c.dom.ls.LSResourceResolver` | `SchemaFactory`/schema loaders resolving schema resources | Used for XSD catalogs when supported by provider |
| `javax.xml.transform.URIResolver` | XSLT `xsl:include`/`xsl:import`, `document()` | Does not automatically govern SAX DTDs or XSD imports |
| XML Catalog API | Mapping URI/public/system IDs via catalog rules | Must be wired separately to each parser/compiler |
| Spring `Resource`/`ResourceResolver` | Reading classpath/file/URL resources via Spring APIs | Does not automatically force `SchemaFactory` to use a catalog |
| HTTP/WSDL resolvers | `wsdl:import` and WSDL loader dependencies | Requires dedicated WSDL policy |

An application locking down only `EntityResolver` while leaving `SchemaFactory` free to fetch external `schemaLocation`s still risks SSRF. Conversely, a safe `LSResourceResolver` does not stop an unhardened SAX parser from reading DTDs in requests.

**Implementation rule:** inventory **every API capable of external resource access**, enforce policy on each, and verify zero network/file access outside the allowlist.

## 12. Parser Hardening: DOM, SAX, and StAX Differ

A SOAP message can cross multiple XML layers: SAAJ/message factory, JAXB, DOM/SAX/StAX, XSLT, security engines, or custom interceptors. Never assume configuring one `SchemaFactory` propagates to all parsers.

### 12.1. DOM `DocumentBuilderFactory`

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

public static DocumentBuilderFactory hardenedDomFactory()
        throws Exception {

    DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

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

    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
    );
    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
    );

    return factory;
}
```

This is a **strict configuration for untrusted input** in a supporting JAXP environment. Several feature URIs originate from Xerces and may not work across every parser provider. Whenever a mandatory security setting is unsupported, **fail closed**, log startup diagnostics, and pick a compliant provider—never swallow exceptions and parse untrusted XML anyway.

Create a fresh `DocumentBuilder` per execution flow; never share mutable builder instances across threads. When a full DOM tree is unnecessary, consider streaming to cut heap usage, remembering streaming **does not replace** XML limits.

### 12.2. SAX `SAXParserFactory`

```java
import javax.xml.parsers.SAXParserFactory;

public static SAXParserFactory hardenedSaxFactory()
        throws Exception {

    SAXParserFactory factory =
        SAXParserFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setValidating(false);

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
    factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false
    );

    return factory;
}
```

With SAX parsers, attach an `EntityResolver` that **rejects** external entities per policy. Still, `EntityResolver` does not replace `LSResourceResolver` on the schema compiler and does not cap element count or depth.

### 12.3. StAX `XMLInputFactory`

```java
import javax.xml.stream.XMLInputFactory;

public static XMLInputFactory hardenedStaxFactory() {

    XMLInputFactory factory =
        XMLInputFactory.newFactory();

    factory.setProperty(
        XMLInputFactory.SUPPORT_DTD,
        false
    );
    factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
        false
    );

    return factory;
}
```

Verify the provider honors both properties and test actual behavior; if unsupported for untrusted XML, **do not proceed as if secure**. In StAX, many XML structures are processed lazily as code advances the cursor—bound event count, depth, and value sizes inside the loop.

### 12.4. No Single Setting Covers the Whole SOAP Stack

| Layer | What to Verify |
|---|---|
| `MessageFactory` (SAAJ/Axiom/transport) | How the parser reads SOAP Envelopes/attachments and enforces DTD/external access |
| `Jaxb2Marshaller` | JAXB provider, unmarshaller schema, adapters/resource access |
| `PayloadValidatingInterceptor` | XSD source, schema imports, response validation |
| Custom `@Endpoint` DOM/SAX/StAX | Parser hardening, input size/depth limits |
| XSLT/Transformer | `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_STYLESHEET`, `URIResolver` |
| WSS4J/XML Signature | Parser and signed element selection, signature policy |
| MTOM/MIME decoder | Body/part counts/sizes, `Content-ID` consistency, stream lifecycle |

Also enable `XMLConstants.FEATURE_SECURE_PROCESSING` on `TransformerFactory` where used, along with `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_STYLESHEET=""`. If XSLT loads untrusted inputs or uses `document()`/`xsl:include`, enforce a dedicated policy/`URIResolver` instead of assuming the schema catalog locked all network access.

## 13. Validating Requests with a Compiled `Schema` and Safe SAX Parser

A `Schema` compiled from a trusted XSD can be reused across requests. For each payload, create a new `Validator` and a hardened SAX parser to avoid reading DTDs or entities from XML.

Example:

```java
package org.example.orders.xml;

import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.transform.sax.SAXSource;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;

public final class SafeOrderPayloadValidator {

    private final Schema approvedSchema;

    public SafeOrderPayloadValidator(Schema approvedSchema) {
        this.approvedSchema = approvedSchema;
    }

    public void validate(InputStream untrustedXml)
            throws Exception {

        SAXParserFactory parserFactory =
            SAXParserFactory.newInstance();

        parserFactory.setNamespaceAware(true);

        parserFactory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        parserFactory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        parserFactory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        parserFactory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );

        XMLReader xmlReader =
            parserFactory.newSAXParser().getXMLReader();

        Validator validator = approvedSchema.newValidator();
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        validator.validate(new SAXSource(
            xmlReader,
            new InputSource(untrustedXml)
        ));
    }
}
```

**Assumptions:** Java/JAXP provider supports the features/properties above; `approvedSchema` was compiled from classpath/catalog per Sections 8–10. This is core validation logic and **does not enforce input byte/depth/time limits itself**—apply those at HTTP/gateway/stream-wrapping and parser event handlers per policy.

### Key Safety Points to Grasp

- Call `newValidator()` **per request** because `Validator` is not designed for concurrent shared mutable state.
- `Schema` can be shared across threads once compiled and unmutated.
- `SAXSource` lets you pass a hardened `XMLReader` rather than letting the implementation pick an unchecked default parser.
- `XMLConstants.ACCESS_EXTERNAL_*` on `Validator` is defense-in-depth, not a replacement for parser configuration.
- `InputStream` ownership stays with the caller, which must close its stream per lifecycle rules.
- Never validate a `StreamSource` already consumed by another parser expecting it to be re-readable.
- When supporting multiple XSD versions, pick `Schema` by **trusted contract version**, never from the XML's `xsi:schemaLocation`.

### 13.1. Why `Validator.validate(new StreamSource(...))` Is Not the Whole Answer

```java
Validator validator = approvedSchema.newValidator();
validator.validate(
    new javax.xml.transform.stream.StreamSource(untrustedXml)
);
```

This may work and `ACCESS_EXTERNAL_*` on the validator still applies, yet the underlying parser used for `StreamSource` is chosen by the implementation. When policy requires **rejecting all DOCTYPEs and external entities** consistently, passing a **`SAXSource` with an explicitly configured `XMLReader`** (or an equivalently verified parser factory) establishes a clear boundary.

Even then, do not pass a `SAXSource` through one parse and try re-reading the `InputStream` from the start unless reliable replay exists; **streaming sources may be readable only once**.

## 14. Cache `Schema`, Never Reuse Mutable `Validator` Instances

**Compiling XSDs** can be CPU-intensive, especially when the root schema has many imports/includes, complex types, and patterns. Calling `SchemaFactory.newSchema(...)` on **every SOAP request** creates a bottleneck and widens DoS exposure even with safe classpath schemas.

Recommended pattern:

```mermaid
flowchart LR
    A["Application startup"] --> B["Local catalog + allowlist"]
    B --> C["SchemaFactory + secure properties"]
    C --> D["Compile Schema v1 once"]
    D --> E["Shared immutable Schema"]
    E --> F["Request A: newValidator()"]
    E --> G["Request B: newValidator()"]
    E --> H["Request C: newValidator()"]
    F --> I["Validate payload A"]
    G --> J["Validate payload B"]
    H --> K["Validate payload C"]
```

Spring Bean example:

```java
import javax.xml.validation.Schema;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SchemaConfiguration {

    @Bean
    public Schema approvedOrderSchema()
            throws Exception {

        // Load schema from local catalog and compile at startup.
        return LocalOrderSchema.compile();
    }

    @Bean
    public SafeOrderPayloadValidator orderValidator(
            Schema approvedOrderSchema) {

        return new SafeOrderPayloadValidator(
            approvedOrderSchema
        );
    }
}
```

Benefits:

- Fails fast if root/imported XSDs are missing or tampered with.
- Network requests cannot trigger `SchemaFactory` to fetch new XSDs.
- Validation runs against a deterministic contract version.
- Validation latency metrics exclude redundant compilation overhead.
- Mutable `Validator`, `DocumentBuilder`, `XMLReader`, or `Transformer` instances are never shared across threads.

For multiple contract versions, maintain a **release-fixed** `version/namespace → Schema` map; never use an unbounded concurrent map keyed by caller-supplied URLs. Version discovery can rely on routes, SOAP Body QNames, or approved bindings, always checked against an allowlist before picking a schema.

## 15. Controlling Resources: Which Layer Enforces Which Limit?

No parser flag alone replaces **bounding request size and cost**. Well-formed, DTD-free, XSD-valid XML can still carry massive element counts or text if permitted by the contract.

```mermaid
flowchart TD
    A["Ingress HTTP/TLS"] --> B["Max total request bytes"]
    B --> C["MIME parser: parts, bytes, headers"]
    C --> D["SOAP XML parser: DTD off, depth, nodes"]
    D --> E["XSD Validator: facets, occurs, complexity"]
    E --> F["Security: signature, token, replay"]
    F --> G["Business quotas and concurrency"]
    G --> H["Storage / database / outbound calls"]
```

| Layer | Policy-Recommended Limits | What It Does Not Replace |
|---|---|---|
| Reverse proxy/gateway | Request bytes, read timeouts, concurrent requests, rate limits | Checking XSD QNames or field values |
| Servlet/transport | `Content-Length`/actual body bytes, request deadlines, thread limits | MIME part counts or XML depth |
| MIME/MTOM | Total part count, per-part size, total bytes, header length, `Content-ID` | SOAP Body XML structure |
| DOM/SAX/StAX | DTD/external access off, depth, element count, attribute count, text length | Business authorization |
| Schema compiler | Trusted XSD sources, import allowlist, max schema bytes, compile once | Input XML size/resource limits |
| XSD Validator | `minOccurs/maxOccurs`, patterns, enums, decimal facets, QNames | Caller permissions, file malware checks |
| WS-Security | Signatures/signed parts, timestamps, replay, algorithm policy | XML contract validation or input sizing |
| Service/business | Tenant quotas, idempotency, transaction limits, storage budgets | DTD blocking / XXE prevention |

### 15.1. Why XSD `maxOccurs="unbounded"` Deserves Scrutiny

A contract:

```xml
<xs:element name="line"
            type="ord:OrderLineType"
            minOccurs="0"
            maxOccurs="unbounded"/>
```

remains XSD-valid when a request carries huge numbers of `line` elements. Yet if the endpoint constructs a Java `List` of millions of entries to price or persist, processing exceeds budgets. Do not just throw more JVM memory at it:

- Constrain `maxOccurs` in contract design whenever business has a real upper bound.
- Enforce byte/node/line limits at ingress/application independently of XSD.
- Use batching, pagination, or file-processing workflows for bulk data instead of one giant SOAP message.
- Bound concurrent heavy requests so servlet threads and connection pools stay healthy.
- Reject arbitrary extensions via `xs:any processContents="skip"` unless governed by an explicit extension policy.

### 15.2. Bounding Depth and Node Counts

DTD-free XML can still nest thousands of elements:

```xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
    <!-- conceptual example: deep nesting absent from XSD -->
    <ord:a><ord:b><ord:c>...</ord:c></ord:b></ord:a>
</ord:SubmitOrderRequest>
```

This illustrates the risk; it is **not a valid request** for Section 4's schema. The parser can burn resources **before** the validator rejects the content model. Therefore, enforce depth/node limits **during parsing**, not only after building a full DOM tree.

In custom SAX/StAX parsers, track depth on `startElement/endElement` or `START_ELEMENT/END_ELEMENT` and abort when thresholds are exceeded. On Spring-WS message factories, configuration depends on the provider; enforce gateway size caps and parser hardening together.

## 16. Differences Between XSD Constraints and Resource Budgets

There are at least three limit tiers:

1. **Semantic constraints:** XSD describes valid business data, such as `amount > 0` or `requestId` format.
2. **Operational budgets:** the server processes at most fixed bytes, nodes, depth, and time regardless of whether XSD permits more.
3. **Security policy:** inputs must avoid external entities, stay within parser bounds, never trigger external schema fetches, and satisfy authentication/signature rules.

For instance, a schema typing `description` as `xs:string` may omit length limits. A client sending an 80 MiB string without any DTD can trigger OOM when JAXB allocates a Java `String`. When text must be bounded, combine:

```xml
<xs:simpleType name="ShortDescriptionType">
    <xs:restriction base="xs:string">
        <xs:maxLength value="1024"/>
    </xs:restriction>
</xs:simpleType>
```

with **HTTP request body limits** and parser event text limits.

### Regex Patterns and Normalization

Complex `xs:pattern` facets can make validation CPU-expensive. For long text fields:

- Keep patterns simple, preferring built-in datatypes/facets where possible.
- Enforce max length before heavy checks, even alongside schema `maxLength`.
- Stress-test behavior on your actual JAXB/provider/schema engine.
- Never copy full Java regexes into XSD without accounting for XML Schema regex syntax differences.
- Never allow senders to supply custom patterns or new XSD versions.
- When CPU spikes, inspect schema compilation/validation metrics rather than assuming network issues.

**A business-approved contract still needs performance review** when patterns, recursion, wildcards, or repeating elements change.

## 17. DTDs, Entity Expansion, and Recognizing Unsafe Processing

An XML document can declare `DOCTYPE` and internal/external entities. A few legacy XML use cases require DTDs, yet **typical SOAP business payloads need no caller-supplied DTD**. The simplest, most verifiable policy is rejecting DOCTYPE on untrusted XML.

Example input **used to test whether a parser rejects DTDs**, never sent to real services:

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
    <!ENTITY demo "blocked-by-policy">
]>
<note>&demo;</note>
```

With parser hardening per Sections 12–13, this request must be rejected at XML parsing per policy, **even though the DTD uses only a benign internal entity**. This enforces consistent control: if DTDs play no role in the SOAP contract, leave no hard-to-audit exceptions open.

With **external entities**, attackers can make parsers attempt file reads or HTTP URIs; with **repeated entity expansion**, internal entities can dramatically inflate character counts. You do not need a giant "bomb payload" in CI: test a small DTD to confirm DOCTYPE rejection, and run bounded stress tests for budgets.

### Why `setExpandEntityReferences(false)` Is Not Enough

In DOM `DocumentBuilderFactory`, this flag controls how DOM represents entity references; it **does not replace** rejecting DOCTYPE, disabling external entity resolution, and bounding resources. Combine multiple controls verified against the actual provider.

### When a System Truly Must Read DTDs

If a legacy standard **requires DTDs**, isolate its path and risks:

- Approved DTDs must reside in a **local** catalog containing zero unapproved URLs.
- Parsers enforce entity expansion, byte, and time limits.
- Resource resolvers serve only allowlisted IDs.
- Never accept arbitrary caller-chosen DTDs.
- Explicitly test XXE/SSRF alongside agreed limits.
- If conditions cannot be met, reject or isolate the service rather than disabling parser security globally.

This is a controlled exception, not an excuse to drop default SOAP stack hardening.

## 18. Applying to Spring-WS: `PayloadValidatingInterceptor`

Spring Web Services provides `PayloadValidatingInterceptor` to validate SOAP Body payloads against XSDs. Skeleton configuration:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapPayloadValidationConfiguration
        implements WsConfigurer {

    private final XsdSchema approvedSchema;

    public SoapPayloadValidationConfiguration(
            XsdSchema approvedSchema) {
        this.approvedSchema = approvedSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(approvedSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
```

You can declare `XsdSchema` from a local resource:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersXsdResourceConfiguration {

    @Bean
    public XsdSchema ordersXsd() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );
    }
}
```

**Critical warning:** this `SimpleXsdSchema` example shows **loading the XSD from the classpath**; **it does not prove** transitive `xs:import` statements are resolved through an allowlist. For schemas with imports like Section 4, verify how your exact Spring-XML/Spring-WS version compiles/imports XSDs. If that configuration does not enforce your local catalog policy:

- Use **controlled schema compilation/catalogs** in an independent validation layer, or
- Supply a consolidated XSD / local-only references supported by Spring-XML, or
- Customize the validation/schema resolution component with a tested solution.

**Never** configure `ClassPathResource` and assume all imports are locked down; for example, the `LSResourceResolver` from Section 9 **is not automatically attached** to Spring-created `SimpleXsdSchema` beans.

### 18.1. Limitations of `PayloadValidatingInterceptor`

- Focuses on the **SOAP Body payload**; does not automatically validate all SOAP Headers or custom MIME parts.
- May run **only after endpoint mapping succeeds**; wrong root QNames may take another error path.
- XSD validation does not verify tokens, signatures, or tenant authorization.
- Response validation helps catch server-generated contract errors at added cost.
- Does not intercept malformed XML ahead of the message factory.
- Does not enforce HTTP request size, XML depth/element limits, or attachment part limits in place of gateways/parsers.
- Does not guarantee default SOAP Fault details match your published business fault schema.

### 18.2. Verify the Interceptor Actually Executes

A request with a valid root QName but wrong child namespace or `amount=ABC` must be rejected when validation is enabled. If invalid requests still reach the business service, the interceptor may be unregistered, pointing to a different schema, or ordered incorrectly against mapping/validation. **Never use successful WSDL publication as proof runtime payload validation is active.**

## 19. `Jaxb2Marshaller` and Schema Validation on Client/Server

Spring OXM `Jaxb2Marshaller` maps XML ↔ JAXB and can validate during marshalling/unmarshalling when configured:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderOxmConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller m = new Jaxb2Marshaller();

        m.setContextPath(
            "org.example.orders.contract"
        );

        m.setSchema(
            new ClassPathResource(
                "xsd/orders-v1.xsd"
            )
        );

        return m;
    }
}
```

Check these details:

- `@XmlRootElement`/`JAXBElement<T>` match QNames, namespaces, and XSD v1.
- Generated code matches `jakarta.xml.bind` (Boot 3/Spring-WS 4) or legacy `javax.xml.bind`.
- `setSchema(...)` does not mean JAXB hardens all underlying parsers or bounds resources.
- `@XmlElement(required=true)` does not replace runtime schema validation: Java objects can still hold nulls or out-of-facet values.
- If schemas use imports/includes, **enforce resolution policy** on the path actually used by the JAXB provider.
- Compile only approved schemas/versions, never relying on partner-sent `xsi:schemaLocation`.

### 19.1. Should You Validate Twice?

Enabling validation on both `PayloadValidatingInterceptor` **and** `Jaxb2Marshaller` catches errors at multiple points but adds parse/validate overhead and produces different wrapper exceptions. Pick goals deliberately:

| Where to Validate | Benefit | Limitation |
|---|---|---|
| Server interceptor | Rejects XSD-invalid payloads early in chain | May not run if endpoint mapping fails |
| OXM unmarshaller | Validates right at XML ↔ JAXB boundary | Requires checking schema resources/imports, cost, and provider |
| OXM marshaller | Catches XSD-invalid XML generated by app | Does not replace business validation |
| Client inbound | Avoids blindly trusting partner responses | Needs separate SOAP Fault/transport/security handling |
| Standalone JAXP | Tests specific contracts and security policies | Does not automatically emit server SOAP Faults |
| WSDL/codegen CI | Catches uncompilable/unbindable contracts | Does not prove runtime validation runs |

A production service may choose one primary validation point plus CI tests. **Never skip validation just because Java classes compiled.**

## 20. WSDL Publication and Resolvers Are Also a Trust Surface

Contract-first SOAP servers commonly publish WSDLs via `?wsdl` or a dedicated endpoint. WSDLs can embed XSDs inside `wsdl:types` or reference `wsdl:import`/`xs:import`. Those URLs serve two distinct functions:

1. **Publishing the contract to clients:** external clients download documents from server-served URLs.
2. **Runtime schema validation:** the server selects a trusted `Schema` to validate SOAP payloads.

These two flows **do not have to share a resolver**, and URLs published to clients **should never** become URLs the server fetches per request.

WSDL snippet example:

```xml
<wsdl:types
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:schema>
        <xs:import
            namespace="urn:example:orders:v1"
            schemaLocation="orders-v1.xsd"/>
    </xs:schema>
</wsdl:types>
```

This is an illustrative WSDL fragment, omitting `wsdl:definitions`/`portType`/`binding`/`service`. Partners can fetch `orders-v1.xsd` from the published URL. Yet **the server runtime** should still compile its local XSD bundled in the application. Never extract a `schemaLocation` from a request and pass it to the XML schema loader.

### 20.1. Avoid Network-Dependent Schema Versions

If deployment A downloads `https://schemas.example.org/orders-v1.xsd` at startup while deployment B downloads an unexpectedly edited copy, both can interpret the same SOAP QName differently. That is dangerous **schema drift**.

Instead use:

- Immutable contract artifacts with version and checksum.
- Local resources bundled with the application or read-only repositories verified at deploy time.
- Document publication decoupled from runtime validation compilation.
- Versioned XSD caches/catalogs never invalidated by arbitrary external HTTP cache headers.
- Interoperability tests ensuring published and runtime schemas stay consistent.

### 20.2. Fetch WSDLs Only from Approved Sources in Build Tools

Tools generating JAXB/clients from WSDL/XSD can automatically resolve `wsdl:import` or `xs:import` over the internet. Even when **runtime** is hardened, the **build pipeline** still needs catalog/integrity pinning and network restrictions. Build agents hold credentials and artifacts; never let an untrusted WSDL drive arbitrary downloads.

## 21. How Does Schema Trust Relate to WS-Security and XML Signature?

**Schema validation** answers: "Does this XML conform to the XSD contract?" **WS-Security Signature** answers: "Which nodes/bytes were signed, and is the signature valid under key/trust policy?" Those are two different questions.

A SOAP message can be:

- XSD-valid yet carry a **forged or missing signature**.
- Validly signed on one header while the SOAP Body carries **unsigned** data.
- Signed over a valid Body while the caller **lacks authorization** to place orders for the claimed tenant.
- Crafted with unusual namespaces/prefixes causing custom parsers to pick a different element than the one WSS4J verified.
- Structured with XML comments, ID attributes, duplicate references, or "wrapping" nodes handled differently if libraries disagree on the XML model.

### 21.1. Never Verify a Signature on One Node and Process Another

When using WS-Security, ensure the **business element actually processed by the endpoint** is the exact element verified under policy. Never run custom XPath matching only local name `SubmitOrderRequest` while ignoring namespaces and signed regions.

Risk diagram:

```text
Signature verification:
    signed element A
Business XML extraction:
    selects element B with same local name
Result:
    business code trusts data that signature did not cover
```

Defenses:

- Use WSS4J/Spring-WS Security with policy-aligned signed parts, XPath/QName, and ID handling.
- Never hand-roll simplified XML Signature verification.
- Block/validate anomalous SOAP Header/Body structures per SOAP model and XSD.
- Never allow arbitrary `xsi:type` or element substitution to instantiate unintended business objects outside binding/security policy.
- Layer schema validation and signature verification as complementary checks.
- Test both forged/corrupted signatures and valid namespace variations.

**Never claim** running the validator before or after WSS4J is universally safe across every stack; verify actual order, decryption/verification flow, and node semantics.

## 22. Keep SOAP Faults and Schema Resolution Errors Separate

When returning Faults on schema validation failures, classify by failure origin:

| Error Type | Origin Layer | Return Internal Details? |
|---|---|---|
| Malformed XML / rejected DTD | Parser / message factory | **No**, return only generic invalid-request message |
| Wrong client root QName | SOAP endpoint mapping / contract | **No**, do not leak internal routing config |
| `amount` invalid datatype/sequence | XSD validation | Return safe field/code if permitted by contract |
| Missing classpath XSD resource | Startup / schema compilation | **Server config error**, not a client fault |
| XSD import blocked by resolver | Schema compiler / catalog | If part of server's own XSD: **deployment error**, do not blame client |
| Remote WSDL fetched by build tool fails | Build / integration setup | Fail build/config, do not emit SOAP business Fault |
| Invalid WS-Security signature | Security interceptor | Security Fault/rejection per policy; never log tokens |
| HTTP request exceeds size limit | Proxy / transport | Often HTTP 413 with no SOAP Fault |
| Database timeout after validation | Business / server | SOAP Server/Receiver or transport per binding |

### 22.1. A Safe SOAP Fault for Data Errors

SOAP 1.1 example for a contract defining a **dedicated** `InvalidOrderFault` in XSD/WSDL:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:orders:fault:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order payload</faultstring>
            <detail>
                <err:InvalidOrderFault>
                    <err:code>INVALID_ORDER_XML</err:code>
                    <err:field>amount</err:field>
                </err:InvalidOrderFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

`InvalidOrderFault` **is not defined in Section 4's two example XSDs**; it illustrates a custom SOAP Fault shape. To use it in practice, declare a global `err:InvalidOrderFault` element in a fault schema, wire `wsdl:fault`, and implement a resolver/interceptor producing that detail.

**Never return raw `SAXParseException` messages** exposing filesystem paths, schema catalog locations, sensitive internal element names, or XML snippets with customer data. Never blindly copy `ex.getMessage()` into `faultstring`.

### 22.2. SOAP Faults Do Not Cover Every Failure Path

A 100 MiB request blocked at the gateway, a failed TLS handshake, or a SOAP Envelope rejected by the parser before mapping may **never** produce an endpoint SOAP Fault. Measure **transport errors**, **parser rejects**, **schema validation faults**, **security rejects**, and **business faults** at their proper layers.

## 23. Security Testing: Prove Zero External Fetches

Security tests cannot simply assert "invalid payload throws an exception". They must verify **zero unintended network or file resolution** even when XML supplies hints or DTDs.

### 23.1. Core XSD/JAXP Test Suite

| ID | Input / Condition | Expectation |
|---|---|---|
| P01 | Root XSD and common import from classpath | Compiles to `Schema` cleanly |
| P02 | XML request with right QName/sequence/amount | XSD validation passes |
| P03 | Prefix changed, namespace URI unchanged | Validation still passes |
| P04 | Two threads create separate `Validator`s from same `Schema` | Zero state bleed, accurate results |
| P05 | `xsi:schemaLocation` points to untrusted URL while schema is fixed | No fetch; validates against trusted schema when values are valid |
| N01 | Import `schemaLocation="http://..."` outside catalog | Compilation rejected |
| N02 | Import containing `../` | Resolver rejects, zero path traversal |
| N03 | Valid import namespace yet non-allowlisted `systemId` | Resolver rejects |
| N04 | Valid `systemId` yet wrong namespace | Resolver rejects |
| N05 | Allowlisted resource missing from bundle | Fails fast at startup |
| N06 | XSD resource exceeds size budget | Compilation rejected |
| N07 | XML contains DOCTYPE/internal entity | Parser rejects |
| N08 | XML contains external entity | Parser rejects, zero file/network access |
| N09 | Oversized XML | Blocked at body/stream size limit |
| N10 | Deeply nested / high-node-count XML | Blocked within parser budget |
| N11 | XML `amount=ABC` | Datatype validation fails |
| N12 | XML `amount=-1` | `MoneyType` `minInclusive=0` fails |
| N13 | XML uses child with wrong namespace | XSD validation fails |
| N14 | XML missing `orderId` or out-of-order sequence | XSD validation fails |
| N15 | JAXB returns object when schema validation is off | Test reminds that unmarshal success ≠ XSD-valid |
| N16 | Parser provider lacks required security feature | Startup fails closed, zero silent fallback |

Among these, **N01–N06** test **schema compilation/deployment**, while **N07–N15** test **XML request runtime**. Never conflate them or return SOAP Client Faults for server config errors.

### 23.2. Testing Resolvers with Malicious Input Without Real Network Traffic

A unit test can invoke `LSResourceResolver.resolveResource(...)` directly with:

```text
namespaceURI = urn:example:common:v1
systemId     = common-types-v1.xsd
expected     = local LSInput

namespaceURI = urn:example:common:v1
systemId     = https://untrusted.example/xsd/common.xsd
expected     = reject

namespaceURI = urn:example:common:v1
systemId     = ../../private.xsd
expected     = reject

namespaceURI = urn:example:other:v1
systemId     = common-types-v1.xsd
expected     = reject
```

If the resolver implementation hides inside a lambda in `compile()`, extract a unit-testable helper or test via XSD fixtures. A test does not need to **actually call an external URL** to prove the allowlist rejects it.

### 23.3. Testing Fail-Closed Behavior

Do not test only the "safe setup passes" case; deliberately test with a parser provider missing a mandatory security property in an isolated test environment and assert the application **refuses to serve untrusted XML** under that setup.

**Never write**:

```java
try {
    factory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
    );
} catch (Exception ignored) {
    // Continue as if nothing happened.
}
```

That is an **anti-pattern**. It turns a security configuration failure into silently ignored behavior and causes production to diverge from tests under identical code.

## 24. Testing Spring-WS Endpoints and SOAP Clients

### 24.1. Server Testing with `MockWebServiceClient`

`MockWebServiceClient` dispatches payloads into the Spring-WS application context. It verifies `PayloadValidatingInterceptor` is registered and endpoints are not called on schema-invalid payloads.

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource validPayload = new StringSource("""
    <ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:requestId>REQ-0001</ord:requestId>
        <ord:orderId>ORD-101</ord:orderId>
        <ord:amount>150.50</ord:amount>
    </ord:SubmitOrderRequest>
    """);

client.sendRequest(withPayload(validPayload))
      .andExpect(noFault());
```

This is a **test fragment**, requiring a Spring test context, endpoint, JAXB adapter, XSD bean, and business service. `noFault()` does not replace checking response QName/XSD—a test can pass even if the server emits a contract-invalid response unless content is asserted.

For negative cases, send a payload with the valid root yet `amount=ABC`, assert the configured validator Fault **and** assert the business service never received the request. If the root namespace is wrong enough that no endpoint matches, endpoint-scoped validation interceptors may not run; that tests **endpoint mapping**, not necessarily the same Fault.

### 24.2. Client Testing with `MockWebServiceServer`

`MockWebServiceServer` tests `WebServiceTemplate` clients: valid response XML unmarshals via JAXB, while wrong QName/sequence responses are rejected by client policy. However, in-memory buffered mock messages do not verify:

- TLS/HTTP transport hardening.
- Zero external network/file access in the real parser.
- MIME/MTOM resource limits on the wire.
- Behavior when sockets/response streams truncate mid-flight.
- Gateway timeouts, HTTP 401/403/413, and proxy HTML error pages.

Therefore, **mock tests complement but do not replace HTTP/TLS integration tests** running the real production message factory and XML parser.

## 25. Integration Testing Resource Limits

Create a SOAP test server returning requests/responses of varying sizes and structures **in an isolated environment**, using synthetic data and zero production credentials or files.

| ID | Scenario | Assertion |
|---|---|---|
| I01 | Small contract-valid XML | Correct response, zero network schema fetches |
| I02 | Small XML with DTD | Rejected per parser policy |
| I03 | XML near max request bytes | Accepted/rejected cleanly at published threshold |
| I04 | XML exceeding max request bytes | Rejected before consuming excess heap/CPU |
| I05 | Overly deep nested XML | Rejected in parser without stack overflow |
| I06 | Many repeating elements | Quotas/`maxOccurs` enforced properly |
| I07 | Heavy concurrent requests | Backpressure/rate limits hold, threads not exhausted |
| I08 | Request `xsi:schemaLocation` pointing to external URL | URL not called; validates with bundled v1 schema |
| I09 | Published WSDL imports from catalog | Client codegen from pinned artifacts works |
| I10 | Local XSD import missing at startup | Service fails startup/deployment cleanly |
| I11 | SOAP 1.1 HTTP 500 carrying Fault | Client classifies SOAP Fault accurately |
| I12 | HTTP 413 from gateway with HTML body | Does not attempt to unmarshal as SOAP response |
| I13 | Invalid WS-Security Signature | Rejected, business logic never executes |
| I14 | MTOM attachment exceeds budget | Rejected with temp/stream cleanup |
| I15 | Parse/validate exception | Connection leases and parser resources released |
| I16 | Server generates XSD-invalid response | Contract test catches server bug |
| I17 | Schema v2 intentionally added | v1 keeps working or reports version mismatch per policy |
| I18 | Load test measuring 99th percentile latency | Validation fits SLO without schema-compile bottlenecks |

**Never run unbounded stress cases** in CI; use compact payloads just past test thresholds and bound job CPU/memory/time. The goal is proving policy enforcement, not crashing shared environments.

## 26. Diagnosing Namespace, Schema Import, and Parser Errors

| Symptom | Likely Cause | How to Verify |
|---|---|---|
| `src-resolve` / imported type not found | Unresolved XSD import, wrong namespace, or wrong catalog key | Check `targetNamespace`/import and allowlist |
| `schema_reference.4` or XSD load error | Disallowed/missing resource, external access blocked | Check classpath/catalog; never enable `http` blindly |
| Valid root yet missing child error | XSD `xs:sequence/minOccurs` violated | Check XML payload QNames and content model |
| SOAP response diverges from schema after deploy | Runtime schema version differs from published WSDL | Compare contract artifact hashes/versions |
| "DOCTYPE is disallowed" | Parser hardening rejecting DTD | Expected policy if SOAP needs no DTD |
| "External entity access denied" | XXE/DTD/resource policy rejected | Inspect request security; do not weaken flags |
| Client sends `xsi:schemaLocation` to internet | Untrusted client hint | Ignore; verify zero network fetches |
| High CPU at startup | Complex XSD import graph or repeated compilation | Compile once; audit schema complexity |
| High CPU on large requests | XML nodes, patterns, or JAXB allocations | Measure parse/validate metrics; enforce size/depth caps |
| Malformed XML fails before interceptor | Message factory/parser rejects ahead of endpoint | Observe safely at parser/transport layer |
| Large MTOM causes OOM | Binary buffered in `byte[]`/DOM/logs, missing part limits | Enforce streaming/storage and MIME limits |
| SOAP Fault exposes XSD paths | Raw parser exception returned to client | Use stable Fault codes and sanitize errors |
| Fails only under multi-threading | Shared mutable `Validator`/parser | Share `Schema`, create `Validator` per request |
| Fails after JVM/JAXB provider change | Different feature/property support or behavior | Run fail-closed config tests on real runtime |

### Layered Debugging Workflow

1. Verify whether the HTTP request passed TLS/authentication and body-size gates.
2. Check SOAP Envelope version; if malformed/DOCTYPE was rejected, do not jump to editing endpoints.
3. Compare expanded QName of the Body root against `@PayloadRoot`/WSDL elements.
4. Confirm which **runtime compiled schema** version/hash/artifact is active.
5. Inspect `xs:import`/`xs:include` and catalog mappings by namespace/`systemId`.
6. Never use `xsi:schemaLocation` URLs to "fix" validation.
7. Verify parser hardening along the real execution path: SAAJ/DOM/SAX/StAX/JAXB/validator.
8. Verify input budgets: bytes/depth/nodes/attachments/concurrency.
9. Verify WS-Security signed parts and authentication/authorization rather than inferring them from XSD validity.
10. Classify Faults/errors and verify responses/logs contain no paths or raw payloads.
11. Reproduce with a minimal test isolating one fault at a time.
12. Add regression tests before changing schema catalogs or timeout limits.

## 27. Practice Exercise: Building a Trusted XML Validation Pipeline

**Scenario:** A company exposes a SOAP operation `SubmitOrder`. Payloads must conform to the two XSDs in Section 4. Two partners integrate—one using a generated JAXB client, another hand-crafting SOAP XML. The system sits behind a gateway requiring mTLS and WS-Security Signatures for critical operations. The team discovers `orders-v1.xsd` uses `xs:import`, clients send varying `xsi:schemaLocation` values, and large XML occasionally spikes application server CPU.

### 27.1. Tasks

1. Bundle `orders-v1.xsd` and `common-types-v1.xsd` on the classpath with versioning.
2. Define a namespace + exact `systemId` allowlist for imports.
3. Compile `Schema` at startup with `FEATURE_SECURE_PROCESSING` and empty `ACCESS_EXTERNAL_DTD/SCHEMA`.
4. Install an `LSResourceResolver` reading only classpath resources matching the allowlist.
5. Test a request containing `xsi:schemaLocation` pointing to an external URL and assert **zero fetches**.
6. Configure the parser reading SOAP Bodies to disallow DTDs/external entity access.
7. Cap HTTP body size, MIME parts, XML depth/nodes, and processing time.
8. Configure `PayloadValidatingInterceptor` or OXM validation, verifying the actual import/catalog path.
9. Enforce the same logical v1 XSD for request/response validation per contract.
10. Add JAXB tests covering `JAXBElement`, altered namespace prefixes, wrong QNames, and bad datatypes.
11. Configure TLS/mTLS and WS-Security signed parts/authorization independently of schema validation.
12. Design a safe `INVALID_ORDER_XML` business Fault without leaking schema paths.
13. Test malformed XML/DOCTYPE is blocked before the endpoint with zero business service calls.
14. Test missing import resources cause **startup failure** rather than turning into "client errors".
15. Measure P95/P99 validation latency and pool/thread utilization under bounded load.
16. Wire negative tests N01–N16 and HTTP integration I01–I18 into CI, prioritizing deployed paths.

### 27.2. Self-Check Questions

1. Is a client-sent `xsi:schemaLocation` a trusted source for the server to download XSDs?
2. Do `xs:import` and `xs:include` behave identically regarding target namespaces?
3. Why doesn't a URL-shaped namespace force the parser to fetch it?
4. If `SchemaFactory` sets `ACCESS_EXTERNAL_SCHEMA=""`, can a custom resolver still call `new URL(systemId).openStream()`?
5. Does `FEATURE_SECURE_PROCESSING` replace HTTP body and MIME part limits?
6. Why can `Schema` be cached while `Validator` should be instantiated per request?
7. Does `@XmlElement(required=true)` guarantee JAXB never produces a Java object with missing fields?
8. If request XML has a DOCTYPE referencing neither files nor network, should a production SOAP parser accept it?
9. If `orders-v1.xsd` lacks `common-types-v1.xsd` due to a deployment bug, should all requests receive a SOAP Client Fault or should startup fail?
10. Does an XSD-valid SOAP message automatically satisfy WS-Security Signature and authorization checks?
11. If an XSD permits `maxOccurs=unbounded`, should the server process infinite elements by default?
12. If a raw HTTP body is MTOM multipart, can you feed all raw bytes straight into a DOM XML parser?
13. If the SOAP Body passes validation yet the SOAP Header contains a spoofed credential, is the request safe?
14. Why are `MockWebServiceClient` tests insufficient to prove HTTP body-size limits?
15. If a parser provider does not support a required external-DTD blocking feature, should configuration errors be caught and ignored?

### 27.3. Answers and Explanations

| Question | Answer |
|---|---|
| 1 | **No.** Use only server-managed trusted schemas. |
| 2 | **No.** Include targets same/chameleon namespaces; import targets different namespaces. |
| 3 | Namespace URIs identify QNames, not resource fetch instructions. |
| 4 | **No.** A resolver opening network connections introduces an SSRF path outside EAP policy. |
| 5 | **No.** Secure processing does not replace input/resource budgets. |
| 6 | `Schema` is a reusable compiled representation; `Validator` holds mutable per-call state. |
| 7 | **No.** Binding annotations do not replace runtime schema validation. |
| 8 | When SOAP policy needs no DTDs, consistently **reject DOCTYPE**. |
| 9 | **Fail fast** as a config/release contract error; never blame clients. |
| 10 | No; XSD, identity, signature, and authorization are distinct concerns. |
| 11 | No; operational limits are independent of XSD occurrence bounds. |
| 12 | No; decode MIME/MTOM/XOP first and then process the logical SOAP XML. |
| 13 | No; security and authorization must be enforced at their proper layers. |
| 14 | Mocks do not exercise wire-level HTTP/proxy/MIME behavior. |
| 15 | No; **fail closed** and switch to a compliant provider. |

### 27.4. Advanced Challenge

Suppose the project releases `orders-v2.xsd` adding namespace `urn:example:shipping:v1`. Design **catalog v2**:

- Pin exact root, imported schemas, and hashes for every resource.
- Add an allowlist entry for the shipping namespace and exact resource ID.
- Ensure v1 requests still validate under catalog v1 without accidentally accepting v2 types.
- Test import cycles and unknown resources fail cleanly.
- Test old clients against the new server, including SOAP Fault details and WSDL published imports.
- Update one `schemaLocation` to an external URL in a test fixture and verify zero egress occurs.
- Benchmark v2 schema compilation time and validation latency against v1.
- Verify deployment rollback cleanly restores the prior contract artifact.

## 28. Production Deployment Checklist

- [ ] XSD/WSDL files are version-pinned, reviewed, and packaged from trusted sources.
- [ ] All `xs:include`/`xs:import`/`wsdl:import` entries are governed by a resolver/catalog policy.
- [ ] Runtime never uses request `xsi:schemaLocation` as an XSD source.
- [ ] `SchemaFactory` enables secure processing and sets empty external DTD/schema access.
- [ ] Custom `LSResourceResolver` never opens caller-supplied URLs/paths; allowlists exact IDs only.
- [ ] Unknown schema imports are rejected without silent network fallback.
- [ ] SAAJ/DOM/SAX/StAX parsers and JAXB/OXM are verified to block DTDs/external entities.
- [ ] Startup fails closed whenever mandatory security features/properties are unsupported.
- [ ] `Schema` is compiled once per version; fresh `Validator` instances are created per request.
- [ ] Root QName/child namespaces, sequence, datatype facets, and occurrences have contract tests.
- [ ] HTTP request size, XML depth/nodes/text lengths, and MIME part sizes/counts are bounded.
- [ ] Timeouts, concurrency limits, rate limiting, and backpressure are tested.
- [ ] Never compile XSDs or fetch remote WSDLs per request.
- [ ] Public WSDL and runtime schemas match the same version/contract with hash/integrity verification.
- [ ] WS-Security signed parts, Timestamps, replay, TLS/mTLS, and authorization are configured separately.
- [ ] Client-side responses also enforce validation/security policies rather than trusting HTTP 200.
- [ ] SOAP Faults/logs exclude raw XML, tokens, stack traces, and filesystem paths.
- [ ] MTOM/MIME attachments enforce size limits and streaming/storage cleanup.
- [ ] Negative tests cover `DOCTYPE`, external schema URLs, unknown imports, oversize payloads, and bad QNames.
- [ ] HTTP/TLS integration tests run against the real message factory and validator.
- [ ] Build/codegen pipelines use trusted schema artifacts and cached catalogs.
- [ ] Metrics track parser rejects, schema failures, CPU/heap, P95/P99 latency, and HTTP 413.
- [ ] Upgrade/rollback procedures exist for XSD versions with old-client/new-server tests.

## 29. Summary

A **contract-first** SOAP system is only as trustworthy as **the contract used to validate it**. XSDs/WSDLs must be released and version-pinned; `xs:import`/`xs:include` must resolve from a **local allowlisted catalog**; and partner-supplied `xsi:schemaLocation` URLs **must never become schema authority**. In Java/JAXP, combine `FEATURE_SECURE_PROCESSING`, `ACCESS_EXTERNAL_DTD/SCHEMA=""`, an `LSResourceResolver` rejecting external resources, hardened DOM/SAX/StAX parsers, cached `Schema` instances, and per-request `Validator`s.

That alone is insufficient without **resource controls**. DTD-free XML can still be huge or deeply nested; valid XSDs can still permit `unbounded` collections; MTOM can carry massive files; and SOAP Faults or validator logs can leak internals. Therefore enforce byte/depth/node/time/concurrency budgets from gateway through parsers, schema validators, JAXB, and storage, while independently enforcing TLS/WS-Security, business authorization, and positive/negative tests over real networks.

When **schema trust, local resolution, and resource budgets** work together, a Spring Web Services application validates XML accurately against its contract, prevents unintended external resource access, resists denial of service, and preserves stable interoperability across enterprise systems.

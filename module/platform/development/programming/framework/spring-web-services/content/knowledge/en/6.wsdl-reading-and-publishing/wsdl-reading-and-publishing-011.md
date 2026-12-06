# Verifying WSDL Downloads Along with All Imported XSDs

In **contract-first** SOAP service development with Spring Web Services (Spring-WS), WSDL is the contract telling other systems what operations the service exposes, what messages it uses, and where to call it. WSDL typically contains or references **XML Schemas (XSDs)** that declare the data types and elements used in the SOAP Body. If a client downloads `orders.wsdl` yet fails to fetch `orders.xsd`, `common-types.xsd`, or a deeper-level schema, JAXB code generation, SOAP client creation, and interoperability testing can still fail.

This lesson belongs to the **Reading and Publishing WSDL** chapter and focuses on how to **prove a published WSDL can be downloaded and its entire XSD dependency graph resolved**. This is an independent verification step required before concluding a Spring-WS endpoint is integration-ready. The steps below align with XSD/WSDL design, JAXB mapping, SOAP endpoint/client implementation, SOAP Fault testing, interceptors, and security policies such as TLS or WS-Security.

## 1. What Does "WSDL and All XSDs Are Downloadable" Mean?

Opening a WSDL URL in a browser and seeing HTTP `200 OK` is **not enough**. For example, a server may return an HTML login page with status 200, or a valid WSDL containing a broken import path.

A complete verification must answer in order:

1. **HTTP/HTTPS:** From the partner's environment, is the WSDL URL reachable across DNS, network, TLS, reverse proxy, and expected authentication?
2. **Content:** Is the response XML WSDL of the right version/namespace—not HTML, an error page, or a stale cached WSDL?
3. **Links:** Does every `wsdl:import`, `xs:import`, `xs:include`, and reachable schema reference resolve accurately relative to the **base URI** of the referring document?
4. **Validity:** Are fetched documents well-formed XML; do namespaces and QNames align; does the XSD set **compile into a schema**?
5. **Usability:** Can an independent tool read the WSDL, resolve dependent files, and generate a client or JAXB model; do sample requests/responses validate against the XSD?
6. **Service invocation path:** Do `soap:address` and bindings advertise the exact endpoint and protocol partners actually use? This is a follow-up step once the contract is readable.

Report three states separately: **resource download succeeded**, **contract resolution/compilation succeeded**, and **SOAP endpoint call succeeded**. Succeeding at one does not imply the other two.

| Observed Result | What Can Be Confirmed | What Cannot Yet Be Confirmed |
| --- | --- | --- |
| HTTP GET WSDL returns 200 and valid XML | Root WSDL is reachable with well-formed XML | All levels of XSD imports can be fetched |
| Every dependent URL returns XML | No dependent resource appears missing | Whether XSDs are valid and QNames match |
| Schema compiles cleanly | Schema graph and XSD components satisfy the compiler | Whether WSDL operations/bindings and SOAP runtime work |
| Client generated from published WSDL | Contract is consistent enough for that tool | Whether WS-Security, business data, and live endpoint work |
| Test SOAP request succeeds | One runtime scenario works | All contract resources and other client scenarios are compatible |

## 2. Correctly Identifying Links to Trace

A SOAP system typically publishes **WSDL 1.1**. Links within the document differ in meaning:

| Construct | Location Attribute | Target Document | What to Check |
| --- | --- | --- | --- |
| `wsdl:import` | `location` | Another WSDL | Declared namespace, actual URL, and child WSDL imports |
| `xs:import` | `schemaLocation` (if present) | XSD in another namespace | Whether XSD downloads and `targetNamespace` matches |
| `xs:include` | `schemaLocation` | XSD in same namespace; chameleon exception exists | Location and include namespace rules |
| `xs:redefine` in XSD 1.0 | `schemaLocation` | Redefined XSD | Reference and redefine rules; verify with compiler |
| `xs:override` in XSD 1.1 | `schemaLocation` | Overridden XSD | Whether processor supports XSD 1.1 |
| `soap:address` | `location` | SOAP endpoint | Service invocation URL; **not** an XSD to import |

In SOAP 1.1, WSDL uses namespace `http://schemas.xmlsoap.org/wsdl/`, while SOAP binding declarations typically use `http://schemas.xmlsoap.org/wsdl/soap/`. XSD uses namespace `http://www.w3.org/2001/XMLSchema`. Verifiers should match **namespace URIs** instead of relying on prefixes `wsdl`, `xs`, or `soap`: prefixes can vary across XML files.

**Common pitfall:** `xs:import namespace="..."` may omit `schemaLocation` per XML Schema. In that case, to process imported components, the compiler must be supplied the corresponding schema from another source (such as an XML Catalog, schema source, or resolver). Therefore, "no URL to download" does not automatically mean the import is invalid; however, **you cannot conclude the published bundle is self-contained** without proving how clients resolve that import.

### Relationship Between Namespace and URL

In the declaration:

```xml
<xs:import namespace="https://example.com/schema/common/v1"
           schemaLocation="../common/common.xsd"/>
```

`namespace` identifies the **group of XSD definitions**, whereas `schemaLocation` hints **where to find the file**. Namespace URIs look like URLs but do not imply fetching that URI with GET. The two values do not need to match.

Similarly, QName `com:MoneyType` in XSD is resolved via `xmlns:com="https://example.com/schema/common/v1"`. Merely downloading `common.xsd` is not enough: `MoneyType` must be defined with the exact QName and recognized by the schema compiler.

## 3. Example of a WSDL Contract Referencing Multi-Layer XSDs

Suppose an integration gateway exposes an order lookup service at:

```text
https://api.example.com/ws/orders.wsdl
```

The contract bundle is expected to be served from three URLs:

```text
https://api.example.com/ws/orders.wsdl
https://api.example.com/ws/xsd/orders.xsd
https://api.example.com/ws/common/common.xsd
```

The `example.com` addresses are illustrative only; they are **not live endpoints to call**. The three sample documents below clarify how clients must trace them.

### 3.1. Shared XSD: `/ws/common/common.xsd`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:com="https://example.com/schema/common/v1"
           targetNamespace="https://example.com/schema/common/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="CurrencyCode">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="MoneyType">
        <xs:sequence>
            <xs:element name="amount" type="xs:decimal"/>
            <xs:element name="currency" type="com:CurrencyCode"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
```

### 3.2. Business XSD: `/ws/xsd/orders.xsd`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/schema/orders/v1"
           xmlns:com="https://example.com/schema/common/v1"
           targetNamespace="https://example.com/schema/orders/v1"
           elementFormDefault="qualified">

    <xs:import namespace="https://example.com/schema/common/v1"
               schemaLocation="../common/common.xsd"/>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
                <xs:element name="total" type="com:MoneyType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

### 3.3. WSDL 1.1: `/ws/orders.wsdl`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.com/services/orders/v1"
    xmlns:ord="https://example.com/schema/orders/v1"
    targetNamespace="https://example.com/services/orders/v1"
    name="OrdersService">

    <wsdl:types>
        <xs:schema targetNamespace="https://example.com/services/orders/v1">
            <xs:import namespace="https://example.com/schema/orders/v1"
                       schemaLocation="xsd/orders.xsd"/>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetOrderInput">
        <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
    </wsdl:message>
    <wsdl:message name="GetOrderOutput">
        <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
    </wsdl:message>

    <wsdl:portType name="OrdersPortType">
        <wsdl:operation name="GetOrder">
            <wsdl:input message="tns:GetOrderInput"/>
            <wsdl:output message="tns:GetOrderOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrdersSoapBinding" type="tns:OrdersPortType">
        <soap:binding style="document"
                      transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetOrder">
            <soap:operation soapAction="https://example.com/services/orders/v1/GetOrder"/>
            <wsdl:input><soap:body use="literal"/></wsdl:input>
            <wsdl:output><soap:body use="literal"/></wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrdersService">
        <wsdl:port name="OrdersSoapPort" binding="tns:OrdersSoapBinding">
            <soap:address location="https://api.example.com/ws"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

In this example, the **WSDL namespace** (`services/orders/v1`) differs from the **business element namespace** (`schema/orders/v1`). That is completely valid. `wsdl:part` references global elements in the business XSD; `xs:import` inside `wsdl:types` tells tools where to fetch the schema; the business schema in turn imports the currency schema.

```mermaid
flowchart TD
    W["GET /ws/orders.wsdl<br/>WSDL 1.1"] -->|"xs:import xsd/orders.xsd"| O["GET /ws/xsd/orders.xsd<br/>GetOrderRequest / Response"]
    O -->|"xs:import ../common/common.xsd"| C["GET /ws/common/common.xsd<br/>MoneyType / CurrencyCode"]
    W -. "soap:address" .-> E["POST /ws<br/>SOAP endpoint"]
    O --> J["JAXB/XJC and schema validation"]
    C --> J
```

To prove this WSDL is usable externally, you must verify at least all **three documents**: the root WSDL, the orders XSD, and the common XSD. If the common schema in turn includes another XSD, verification must continue across the entire graph.

## 4. Computing Absolute URLs from Each Base URI, Not Guessing from Project Folders

Relative paths resolve relative to the **URI of the document containing the reference**, not `targetNamespace` or `soap:address`. In the example above:

| Referring Document | Relative Value | Resolved Target URL |
| --- | --- | --- |
| `https://api.example.com/ws/orders.wsdl` | `xsd/orders.xsd` | `https://api.example.com/ws/xsd/orders.xsd` |
| `https://api.example.com/ws/xsd/orders.xsd` | `../common/common.xsd` | `https://api.example.com/ws/common/common.xsd` |
| `https://api.example.com/ws/orders.wsdl` | `/schemas/global.xsd` | `https://api.example.com/schemas/global.xsd` |
| `https://api.example.com/ws/orders.wsdl` | `https://schema.partner.example/api/types.xsd` | Keeps that absolute URL |

A leading `/` in `schemaLocation` resolves from the **host root**, not the `/ws/` directory. When documents move behind proxies, change hostnames, or add context paths, the same relative reference can point somewhere else.

For example, the WSDL is accessed at public URL `https://gateway.example.com/partners/ws/orders.wsdl`, while the internal server uses `http://localhost:8080/ws/orders.wsdl`. If the WSDL returns:

```xml
<xs:import namespace="https://example.com/schema/orders/v1"
           schemaLocation="http://localhost:8080/ws/xsd/orders.xsd"/>
```

external clients will try to hit **the client's own localhost**. You cannot conclude the system works merely because the file downloads inside the server. Partner-facing paths must be published and tested from the partner network or an environment with an equivalent network path.

### Redirects, Query Strings, and Caching

- HTTP redirects such as `301` or `302` can be valid if they lead to a readable final contract resource; inspect the **final URL** and validate at every hop.
- If a URL has a query string like `/ws/orders?wsdl`, clients/resolvers must use the **actual URL and base URI**, rather than assuming schemas live next to an `orders.wsdl` file.
- CDN, browser, and proxy caches can serve a stale WSDL even after a new XSD is deployed. Compare artifact versions/hashes or inspect cache headers when behavior differs across environments.
- `schemaLocation` or `location` may resolve using `xml:base` when tools support XML Base appropriately; for contracts needing broad interoperability, avoid relying on base URI behaviors not verified by partner tools.

## 5. Verifying Public Resources with Live HTTP GET

Test from an **independent client machine or pipeline** using the exact DNS, proxy, credentials, and CA trust used by integration partners. The `curl` commands below serve as a reference for environments with `curl`:

```bash
curl -fSL --max-time 20 -D wsdl-headers.txt \
     -o orders.wsdl \
     "https://api.example.com/ws/orders.wsdl"
```

Then verify each resolved XSD URL:

```bash
curl -fSL --max-time 20 -o orders.xsd \
     "https://api.example.com/ws/xsd/orders.xsd"

curl -fSL --max-time 20 -o common.xsd \
     "https://api.example.com/ws/common/common.xsd"
```

`-f` makes `curl` fail on many HTTP error responses; `-L` follows redirects; `-D` saves headers, `-o` saves the body, and `--max-time` bounds duration. Some apps return **HTTP 200 with an error page**, so always inspect the **received XML content**, not just the exit code. On Windows PowerShell, use `curl.exe` to invoke the real curl binary and avoid older PowerShell aliases.

Sending only HTTP `HEAD` (`curl -I`) **does not replace GET**: some servers handle HEAD differently from GET, or HEAD succeeds even when the XML body has errors.

Check XML syntax with an available tool such as `xmllint`:

```bash
xmllint --noout orders.wsdl
xmllint --noout orders.xsd
xmllint --noout common.xsd
```

`--noout` here only checks **well-formedness**; it does not prove the WSDL/XSD is semantically right or that the schema compiles. Nor should you rely on `Content-Type` alone: the body must be checked for the right namespaces and root elements. Some servers validly return WSDL XML under `text/xml` or `application/xml` depending on configuration and clients.

### What Evidence Should Be Collected?

Each document in the dependency graph should have at least:

| Info | Example to Record |
| --- | --- |
| Initial URL and final URL after redirects | `/ws/orders.wsdl` → same URL |
| HTTP status, timing, and auth/TLS | `200`, valid TLS connection |
| Actual content type/root | Root `wsdl:definitions` or `xs:schema` |
| Declared namespaces | WSDL `targetNamespace`, XSD `targetNamespace` |
| Parent document and edge type | WSDL `xs:import` → `orders.xsd` |
| Compilation/test results | XSD compile PASS, client generation PASS |

This distinguishes publishing-server errors from client network errors and contract errors when collaborating across teams.

## 6. Traversing the **Entire Graph** of Imports/Includes Instead of Only the First XSD

A WSDL may import other WSDLs; each WSDL may embed one or more XSDs; each XSD may import or include further XSDs. Traverse **recursively** with a `visited` set to avoid re-reading or infinite loops on circular references.

Algorithmic workflow:

```text
queue := [publicWsdlUrl]
visited := {}
edges := []

while queue is not empty:
    url := queue.pop()
    if url in visited: continue

    response := HTTP GET url (record redirects, status, TLS/auth errors)
    confirm response is XML matching expected document kind
    parse XML with secure configuration
    visited.add(effectiveDocumentUrl)

    for each external reference in document:
        - wsdl:import @location
        - xs:include / xs:redefine / xs:override @schemaLocation
        - xs:import @schemaLocation if declared
        resolvedUrl := resolve(reference, effectiveDocumentBaseUri)
        edges.add(document -> resolvedUrl)
        queue.push(resolvedUrl)

    if xs:import has no schemaLocation:
        record dependency requiring resolver/schema source for verification

check each namespace/QName and compile schemas with processor
test WSDL reader/client generator against public URL
only PASS when all required resources resolve cleanly
```

This is **illustrative pseudocode**, not a complete tool. A real verifier must also track base URIs/redirects accurately, `xml:base` if supported, nested imports, normalized URLs for cycle detection, namespace metadata, parser errors, and network access policies. Track `visited` by normalized URI while keeping parent path breadcrumbs so you can report clearly: "WSDL A → XSD B → XSD C failed".

When reading `xs:import`, verify the loaded schema's `targetNamespace` **matches the import namespace**. For `xs:include`, the included schema must normally share the target namespace of the including schema; schemas with no target namespace may be *chameleon* schemas. Delegate these checks to an **XML Schema compiler** instead of manually interpreting subtle rules.

**Important:** A URL crawler proves resources are *reachable*; only **schema compilation** and testing WSDL tools prove type definitions, QNames, messages, and bindings are usable. If an XSD import omits location and relies on a resolver/catalog, explicitly document the catalog and settings used when marking PASS.

## 7. Compiling XSDs from Downloaded Copies and Validating Sample XML

To avoid relying on the live site during schema checks, download the files from the example into a local directory **preserving relative structure**:

```text
public-copy/
└── ws/
    ├── orders.wsdl
    ├── xsd/
    │   └── orders.xsd
    └── common/
        └── common.xsd
```

With this copy, from `public-copy/ws/xsd/orders.xsd`, the import `../common/common.xsd` still resolves cleanly. If `orders.xsd` and `common.xsd` were dumped into the same folder without updating the import, compilation would report a missing dependency even though the origin server is completely fine.

### Java JAXP Example Compiling the Schema

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;

public final class CheckPublishedSchema {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: CheckPublishedSchema <orders.xsd> <sample.xml>");
        }

        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        // Sample schema set is downloaded and managed as local resources.
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");

        // Use File so the parser has a base URI to resolve relative imports.
        Schema schema = factory.newSchema(new File(args[0]));
        System.out.println("XSD graph: COMPILED");

        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");
        validator.validate(new StreamSource(new File(args[1])));
        System.out.println("XML instance: VALID");
    }
}
```

Schema compilation in `newSchema(...)` catches many errors in imports, namespaces, missing types, or XSD structure. `Validator.validate(...)` runs only after compilation succeeds; it validates the XML instance against constraints such as `xs:sequence`, numeric types, and enums. This example runs on a trusted local XSD set; with third-party schemas, design an appropriate resolver and access restrictions.

A sample XML response for testing:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:GetOrderResponse xmlns:ord="https://example.com/schema/orders/v1"
                      xmlns:com="https://example.com/schema/common/v1">
    <ord:status>PAID</ord:status>
    <ord:total>
        <com:amount>125.50</com:amount>
        <com:currency>USD</com:currency>
    </ord:total>
</ord:GetOrderResponse>
```

Assuming it is saved as `sample-response.xml`, reference commands:

```text
javac CheckPublishedSchema.java
java CheckPublishedSchema public-copy/ws/xsd/orders.xsd sample-response.xml
```

Changing `USD` to `EUR` lets the schema still compile while making the XML instance invalid against the `CurrencyCode` enum. Deleting `common.xsd` causes compilation to fail before response validation begins.

**Limitation to note:** JAXP `SchemaFactory` checks the XSDs in the example; it **does not validate the full WSDL definition**. Furthermore, many default JAXP implementations support XSD 1.0; if using XSD 1.1, select a compatible processor.

## 8. Using Client Generation Tools to Truly Test the WSDL Contract

Once URLs and the schema graph pass the steps above, test an **independent tool** reading the WSDL from its published URL. For instance, Apache CXF provides `wsdl2java`; exact flags may vary by installed version:

```bash
wsdl2java -validate -d generated-src \
          "https://api.example.com/ws/orders.wsdl"
```

This command is illustrative and requires Apache CXF tooling installed. The goal is having the tool resolve the WSDL, related imports, and generate classes/clients from **the exact contract external consumers see**. Checks include namespace errors, import errors, message/binding structure, code generation success, and compiling the generated code in the target project.

You do not need JAX-WS to run a Spring-WS application; CXF serves solely as an **interoperability verifier** here. Spring-WS clients can use `WebServiceTemplate` and `Jaxb2Marshaller` with XSD-generated JAXB classes. If using `wsimport` from JAX-WS RI, note it is not bundled in every modern JDK (especially JDK 11 and later).

Successful client generation on **one** toolkit does not guarantee compatibility across all toolkits. For .NET/JAX-WS partners or integrations using WS-SecurityPolicy/WS-Addressing, test with the tools and profiles agreed upon by both sides.

## 9. Publishing WSDL in Spring-WS: Static Files and Dynamic WSDL

Spring-WS can publish WSDL 1.1 contracts in different ways. Configuring the WSDL bean is one step; testing **URLs and imports from outside** still needs to be done separately.

### 9.1. Static WSDL

When partners have locked down a well-structured WSDL, keep the static artifact and publish it via `SimpleWsdl11Definition`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.WsdlDefinition;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Configuration
public class OrdersWsdlConfig {
    @Bean(name = "orders")
    public WsdlDefinition ordersWsdl() {
        return new SimpleWsdl11Definition(
                new ClassPathResource("wsdl/orders.wsdl"));
    }
}
```

With `MessageDispatcherServlet` and appropriate mappings, bean `orders` is typically exposed at a path like `/ws/orders.wsdl`. This is an abbreviated example: servlet configuration and serving **separate XSD files** must be wired together. Merely placing `orders.xsd` on the classpath does not automatically serve it at `/ws/xsd/orders.xsd`.

If the static WSDL references relative paths, ensure the app or gateway actually **serves** every XSD at its corresponding URL; verify URIs via GET after deployment.

### 9.2. Dynamic WSDL Generated from XSD

`DefaultWsdl11Definition` can generate WSDL 1.1 from an XSD and settings like port type, target namespace, and endpoint path:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class GeneratedOrdersWsdlConfig {
    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("wsdl/xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition = new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setTargetNamespace("https://example.com/services/orders/v1");
        definition.setLocationUri("/ws");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
```

This snippet illustrates WSDL generation and assumes the Spring-WS servlet is already configured. For **complex schemas with multiple includes/imports**, check your Spring-WS version and consider an appropriate `XsdSchemaCollection`; do not assume a single `SimpleXsdSchema` will process or publish every dependent schema in the exact way clients expect.

Dynamic WSDL may present schemas inline or as linked dependencies depending on config and version. Hence, verification must start from the **actual WSDL retrieved via GET**, never guessing structure from bean names or source XSD files.

### 9.3. Endpoint Address Behind a Reverse Proxy

`MessageDispatcherServlet` supports `transformWsdlLocations` to adjust published service addresses per request. However, rewriting `soap:address` **does not automatically fix broken URLs across all XSD imports**. An app behind a reverse proxy still needs proper forwarded headers, context path, and resource publishing configuration.

Check separately at minimum:

- The WSDL URL downloaded by clients is `https://...` as expected;
- XSD import paths are all reachable from the client's network;
- `soap:address` points to the public endpoint rather than `localhost` or an internal hostname;
- The endpoint accepts the right SOAP version, payload namespace, and auth/security policy.

## 10. Security, Authentication, and External Resources

A WSDL served over HTTPS might contain an `xs:import` pointing to unencrypted HTTP or another host. Common risks to inspect:

- **TLS and trust chains:** Can clients verify server certificates at every required URL? The WSDL host's certificate does not vouch for a different schema host's certificate.
- **Access permissions:** WSDL allows GET, yet XSD returns `401/403` because the path is omitted from an allowlist or cookies/tokens are not forwarded. Client generation tools also need appropriate auth mechanisms.
- **Internal URLs:** Imports point to `localhost`, private IPs, or container service names unresolvable by partners.
- **Untrusted external references:** Parsers or build tools may inadvertently fetch URLs supplied in external documents. Restrict hosts/protocols and use controlled schemas or an explicitly configured XML Catalog/resolver.
- **XXE and XML processing:** Harden parsers, restrict external DTDs/entities, and apply environment-appropriate resource limits. Never disable all XML limits just to "make XSDs load".

An XML Catalog lets you map a published URL to a controlled internal schema copy. Yet a catalog only takes effect when the WSDL/XSD tool itself uses that resolver; it **does not prove external partners can fetch the public XSD URL**. Distinguish local schema strategies during builds from third-party contract publishing requirements.

WS-Security in the SOAP Header (signatures, certificates, tokens, timestamps) primarily concerns **SOAP messages calling the endpoint**, not WSDL/XSD syntax checks. Some contracts also advertise WS-Policy/WS-SecurityPolicy; in that case, confirm client tools understand the policy and any documents/identifiers referenced per the integration profile.

## 11. Diagnosing When WSDL Loads Yet XSD Import Fails

| Symptom | Common Cause | First Investigation Step |
| --- | --- | --- |
| WSDL URL returns `200` yet parser says `Content is not allowed in prolog` | Returns login HTML or error page | Inspect response body, redirects, and Content-Type |
| `404` on `xsd/orders.xsd` | Relative path resolved wrongly or missing resource mapping | Compute absolute URL from WSDL base and GET directly |
| `401/403` only on XSD | ACL/filter allows GET only on WSDL | Check auth/routes across the full resource tree |
| TLS handshake fails on schema host | Wrong certificate/truststore/hostname | Verify certificate chain with a properly configured client |
| WSDL reads fine on server yet fails from Internet | URL uses internal hostname, proxy, or unpublished port | Capture final URL from client network |
| `Cannot resolve QName com:MoneyType` | Missing import, wrong namespace, common file failed to download | Inspect `xs:import` and target file's `targetNamespace` |
| `xs:include` reports namespace mismatch | Included file belongs to a different namespace | Compare `targetNamespace` and pick include vs. import |
| Client generates code from old WSDL despite new deploy | Caching, wrong environment URL, un-updated artifact | Compare downloaded copy against release and cache headers |
| `soap:address` is HTTP/localhost | Wrong base URL/proxy/transform location config | Inspect public WSDL and servlet/gateway |
| XJC/JAXB works locally yet `wsdl2java` fails on public URL | Local classpath is complete while public XSD URL is missing | Compare import graphs of local vs. public artifacts |
| SOAP request returns Fault despite valid WSDL/XSD | Wrong SOAP version, wrong payload, or business/security error | Inspect request, interceptors, and Fault details |

A top-level import failure can trigger cascading errors such as `src-resolve` or missing JAXB classes. **Fix the first broken resource in the graph** and recompile before changing business definitions.

### Path-Based Diagnostic Example

Client receives:

```text
Failed to read schema document at xsd/orders.xsd
```

The deployment team traces:

1. Record the **actual** WSDL URL the client fetched, e.g., `https://api.example.com/ws/orders.wsdl`.
2. From `xsd/orders.xsd`, compute `https://api.example.com/ws/xsd/orders.xsd`.
3. GET that URL directly, checking HTTP status, redirects, and XML body.
4. If it returns `404`, inspect static resource/gateway mappings for `/ws/xsd/`.
5. If it returns XML, verify `targetNamespace` and proceed to fetch `../common/common.xsd`.
6. Compile the entire schema before testing client generation.

Do not replace `xs:import` by copying all shared types into `orders.xsd` to dodge a URL error; that creates duplicate definitions and causes contracts across services to diverge.

## 12. WSDL/XSD Publication Test Matrix

Run these tests after every change to Spring-WS config, servlet paths, reverse proxies, schema files, or contract versions.

| Case | Scenario | Expected Result |
| --- | --- | --- |
| P01 | GET WSDL from public URL with valid certificate | HTTP succeeds; body is exact versioned WSDL |
| P02 | GET WSDL without required access permissions | Clear auth error; does not return login HTML disguised as WSDL |
| P03 | GET `xsd/orders.xsd` via URL resolved from WSDL | XSD reachable, root is `xs:schema` |
| P04 | GET `../common/common.xsd` from `orders.xsd` | Common XSD reachable, right namespace |
| P05 | Intentionally omit/rename common XSD in test build | Graph checker reports the exact missing resource |
| P06 | Change common schema `targetNamespace` | Schema compiler reports import/QName mismatch |
| P07 | Replace `xsd/orders.xsd` with HTML returning `200` | XML/root checker catches invalid content |
| P08 | Point XSD import to an internal URL | Check from client network reports unreachable |
| P09 | WSDL imports a sub-WSDL with dependent XSDs | Crawler fetches sub-WSDL and all downstream XSDs |
| P10 | Test an `xs:import` without `schemaLocation` | Document required resolver/schema source; do not claim self-contained if missing |
| P11 | Compile schema and validate valid sample response | XSD COMPILED, XML VALID |
| P12 | Validate response with `currency=EUR` | XSD compile PASS, instance validation FAIL |
| P13 | Generate client from the live public WSDL URL | Independent tool resolves contract and generates code cleanly |
| P14 | WSDL publishes `soap:address=localhost` behind proxy | Endpoint URL check catches wrong address |
| P15 | Test same URL across new release with stale cache | Detects version/hash mismatch and resolves cache |
| P16 | Send valid SOAP request under matching policy | Endpoint returns valid response or structured business SOAP Fault |

For each case, record HTTP status, final URL, TLS/auth errors, document name, parser/schema compiler output, and client tool results. Especially if sample requests/responses exist for testing SOAP Faults or WS-Security, run them right after the WSDL/XSD step to detect drift between the **published contract** and **deployed runtime**.

## 13. Suggested CI/CD Pipeline and Acceptance Criteria

A contract-first pipeline can execute in this sequence:

```mermaid
flowchart TD
    A["Build XSD/WSDL artifacts"] --> B["Check XML well-formedness"]
    B --> C["Compile all XSDs + validate samples"]
    C --> D["Start test environment with Spring-WS"]
    D --> E["GET public/test WSDL URL"]
    E --> F["Traverse all wsdl:import, xs:import/include"]
    F --> G["Compile schemas from published copies"]
    G --> H["Generate independent client from WSDL URL"]
    H --> I["Call SOAP endpoint + check Fault/WS-Security if present"]
```

To avoid testing only source files and forgetting post-deploy URLs, the pipeline should use **two verification layers**:

**Pre-deploy:** test local XSDs, static WSDL structure, JAXB generation, and sample XMLs; structural contract errors must fail here.

**Post-deploy in test/staging:** GET the WSDL using **the address partners use**, traverse every XSD/WSDL import, compile schemas from the downloaded copies, run trial client generation, verify the endpoint address, and send a sample SOAP request. If this stage fails, do not publish the contract version to partners.

Suggested PASS criteria:

1. A clear **entry WSDL URL** exists and is successfully reachable via GET from a client-equivalent environment.
2. Every `wsdl:import`, located `xs:import`, `xs:include`, and related schema reference is recorded and resolved; locationless dependencies have a confirmed resolver/schema source.
3. No disguised HTML responses, DNS/TLS/auth errors, `404`s, or unacceptable redirects appear along the import chain.
4. Namespaces/QNames are accurate; **all XSDs compile**; sample XML requests/responses validate cleanly.
5. At least one independent client tool reads the live WSDL and resolves imports.
6. `soap:address`, SOAP binding, policies, Spring-WS endpoints, and sample data reflect the exact same contract version.
7. Results are archived with deployment timestamp, URL, version, and artifact checksums/fingerprints for troubleshooting.

## 14. Handover Checklist for Integration Partners

Before announcing "WSDL is ready", the development team should hand over to integration partners:

- **Official WSDL URLs** per environment, authentication/TLS details, and SOAP endpoint URLs;
- **Versioned contract bundle**, including WSDL, all dependent XSDs, or corresponding access/schema catalog policies;
- **List of namespaces, operations, SOAP version**, and SOAPAction/WS-Addressing conventions if used;
- **XSD-compliant request/response and SOAP Fault examples**, plus WS-Security/certificate requirements if message security is used;
- **Verification evidence** of GET + import graph + schema validation + client generation performed from the test environment;
- **Versioning change rules**, so adding/editing XSDs or moving URLs does not silently break older clients.

**Conclusion:** WSDL is the entry point of a **contract graph**, not just a standalone XML file. In Spring-WS, successfully publishing `orders.wsdl` is only the first step; a contract is truly usable only when all imported/included XSDs are reachable, QName links are accurate, schemas compile, clients generate cleanly, and the public endpoint works. Verifying the entire graph from the integrator's perspective catches URL, import, packaging, and compatibility issues early before taking a SOAP service live.

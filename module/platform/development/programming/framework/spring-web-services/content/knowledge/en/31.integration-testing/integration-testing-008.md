# Interoperating with Non-Java Clients and Differences in Generated Code

## 1. Why Test SOAP with Non-Java Clients?

**Spring Web Services (Spring-WS)** focuses on contract-first SOAP development: XSD describes XML structure, WSDL describes services/operations/messages/bindings, and Java and Spring-WS are just one implementation of that contract. In enterprise environments, Spring-WS services are frequently called by .NET, Python, PHP, other Java SOAP stacks, ESBs, or legacy integration platforms.

A contract may be valid XSD yet still trigger interoperability errors because each toolchain generates client code under different rules. For instance, JAXB may represent an optional element with `JAXBElement<T>` or null state; .NET `svcutil` may generate a `Specified` flag for value types; Python Zeep may represent optional/nil via sentinels or object wrappers. These differences belong to code generation. What governs compatibility is the XML sent and received on the wire.

This lesson focuses on designing and testing SOAP interoperability between Spring-WS and non-Java clients. The goal is to clarify WSDL/XSD, SOAP bindings, data type mappings, message verification, and generating clients from WSDL using non-Java toolchains.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why generated Java classes should not serve as the definition of the SOAP contract.
2. Read WSDL bindings, SOAP versions, operation style/use, endpoint addresses, and XSD imports.
3. Compare JAXB/XJC with .NET `dotnet-svcutil`/`svcutil` and Python Zeep at the XML mapping level.
4. Identify differences in optional, nillable, choice, sequence, enums, decimals, date/time, QNames, and arrays.
5. Design document/literal contracts and stable namespaces for multi-platform clients.
6. Test requests from non-Java clients against a Spring-WS endpoint and Spring-WS responses in those clients.
7. Check `SOAPAction`, SOAP Headers, Fault details, WS-Addressing, WS-Security, and MTOM when required.
8. Use raw SOAP fixtures and wire-level traces to diagnose code generation errors.
9. Build a compatibility test matrix and versioning criteria.

## 2. The Wire Contract Is the Intersection Between Platforms

A SOAP exchange consists of elements observable on the wire:

1. Transport endpoint and protocol (e.g., HTTPS).
2. SOAP version and Envelope namespace.
3. SOAP Header blocks, action/WS-Addressing metadata.
4. SOAP Body payload XML.
5. Fault code/reason/detail when an operation fails.
6. Attachments/MIME parts if the service supports MTOM/SOAP with Attachments.
7. Message-level security tokens, signatures, encryption, and timestamps if WS-Security is used.

Java, C#, or Python clients do not need identical class names, method names, or package names. They need to produce and understand the same messages per the contract.

For example, the WSDL declares operation `SubmitOrder` and the XSD declares global element `SubmitOrderRequest`. A Java generator may produce `SubmitOrderRequest`, `SubmitOrderResponse`, and `ObjectFactory`; a .NET generator may produce `OrdersPortTypeClient` alongside classes with `XmlSerializer` attributes; Python Zeep typically provides a service proxy and dynamic type objects from the WSDL. All of these representations are compatible if they serialize the same XML contract.

### 2.1. Interoperability Diagram

```mermaid
flowchart TB
    X["WSDL + XSD contract"] --> J["Java / Spring-WS client"]
    X --> N[".NET svcutil / WCF client"]
    X --> P["Python Zeep client"]
    X --> O["Other SOAP stack"]
    J --> E["HTTPS + SOAP Envelope"]
    N --> E
    P --> E
    O --> E
    E --> S["Spring-WS MessageDispatcher"]
    S --> D["Endpoint + application service"]
    D --> R["SOAP response / Fault"]
    R --> J
    R --> N
    R --> P
    R --> O
```

Contract-first reduces coupling between schema and implementation, yet **does not automatically guarantee interoperability**. You must test real generated clients because toolchains differ in support for WSDL extensions, XSD features, WS-* policies, SOAP versions, and binding metadata.

## 3. What to Inspect in a WSDL Before Generating a Client

When receiving a WSDL from a Spring-WS service, inspect the main sections:

| WSDL Component | Meaning | Interoperability Questions |
|---|---|---|
| `types` | XSD schema definitions | Are imports/includes reachable? Are types portable? |
| `message` | Message parts | Do parts point to elements or types? |
| `portType` | Abstract operations | Are operation names and input/output/faults clear? |
| `binding` | SOAP protocol/style/use/action | SOAP 1.1 or 1.2? Document/literal? Which action? |
| `service` | Service collection | Are service/port names stable? |
| `port` | Binding + endpoint address | Does the address match the environment/deployment? |

A client generator may succeed when reading the WSDL yet still fail at runtime because an XSD import URL returns 404/requires auth; WSDL `soap:address` points to an internal endpoint; a SOAP 1.1 binding is used while the client is configured for SOAP 1.2; `SOAPAction` differs; a WSDL extension/policy was ignored by the generator; or the TLS trust chain is invalid.

### 3.1. Document/Literal Is the Common Interoperable Choice

For new SOAP services, document/literal (commonly wrapped document/literal) is the standard choice because the Body carries an XML element described by XSD. This enables independent toolchains to understand the contract without relying on a Java object graph or RPC/encoded conventions.

Spring-WS recommends focusing on the XML contract; document/literal aligns with that philosophy and WS-I Basic Profile. Avoid letting generated classes or Java collections dictate the wire representation.

### 3.2. WSDL and XSD Imports/Includes

A WSDL may import schemas from multiple files or URIs. Client generators need access to the entire dependency graph.

```text
contracts/
  orders.wsdl
  xsd/
    common-types.xsd
    order-types.xsd
    order-service.xsd
```

Principles:

- Use stable namespace URIs for each schema.
- Use relative imports/includes resolvable within the contract bundle where appropriate.
- Never leave schema imports pointing to a developer's local filesystem path.
- Package the WSDL and all XSD dependencies for offline partner download if needed.
- Ensure `schemaLocation` and WSDL import URLs remain valid when exposed via HTTPS/reverse proxy.
- Verify the generated client was built from the released artifact, not a different local WSDL.

### 3.3. Static WSDL and Contract Drift

If the server generates WSDL dynamically from XSD, output may vary with framework versions/configuration. Once a contract is published, save a snapshot of the released WSDL/XSD and review intentional changes. Spring-WS supports exposing static WSDLs; this gives stronger contract stability when a service requires long-term interoperability.

Even with a static WSDL, the endpoint implementation must adhere to that contract. Add contract tests to serialize schema fixtures, validate requests/responses, and check endpoint mappings.

## 4. Namespaces and QNames: The Most Frequent Source of Errors

An XML namespace is identified by its URI, not its prefix. The following two documents express the exact same QName for the root element:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/orders/v1">
</ord:SubmitOrderRequest>
```

```xml
<o:SubmitOrderRequest
    xmlns:o="https://example.org/orders/v1">
</o:SubmitOrderRequest>
```

Both have the same namespace URI and local name. Prefixes may differ. If a test checks XML strings via an exact prefix snapshot, it may fail even though the QNames are compatible.

Conversely, the next two XML snippets have **different QNames** despite identical local names:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/orders/v1"/>
```

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.net/orders/v1"/>
```

Spring-WS annotations like `@PayloadRoot(namespace = ..., localPart = ...)` route by QName. Non-Java clients must send the exact published namespace URI.

### 4.1. elementFormDefault and Qualified Local Elements

An XSD may declare:

```xml
<xs:schema
    targetNamespace="https://example.org/orders/v1"
    elementFormDefault="qualified"
    xmlns:xs="http://www.w3.org/2001/XMLSchema">
```

`elementFormDefault="qualified"` requires local elements to be namespace-qualified under the target namespace (unless specified otherwise). If a client generator produces XML with unqualified local elements or a different namespace, the server may fail to bind/unmarshal them.

Do not work around this by stripping namespaces on the server if namespaces are part of the contract. Inspect the actual request bytes and XSD.

### 4.2. Namespace Mapping in Generated Code

Generators map namespace URIs to language packages/namespaces differently:

- XJC/JAXB: Java packages can be configured via binding files, package annotations, or CLI options.
- .NET: XML namespaces are stored in attributes/schema metadata; C# namespaces can change independently.
- Zeep: type/element QNames are managed from the WSDL/XSD, and the object API reflects namespaces and type definitions.

C# namespace names or Python module names mean nothing to Spring-WS; the XML QName sent on the wire is what matters.

## 5. Differences in Mapping XSD to Java, C#, and Python

Code generators translate XSD types into language types. Those types make development convenient, but they may represent multiple distinct XML states. When designing a contract, think about XML states before generated class names.

### 5.1. Optional Differs from Nil

XSD distinguishes:

- `minOccurs="0"`: the element may be absent.
- `nillable="true"`: the element may appear with `xsi:nil="true"`.
- Required and non-nillable element: must appear with valid content.

Example:

```xml
<xs:element name="middleName"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
```

Three possible states:

```xml
<!-- element absent -->
<ord:Customer/>

<!-- element present, empty -->
<ord:Customer>
    <ord:middleName/>
</ord:Customer>

<!-- element present, nil -->
<ord:Customer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <ord:middleName xsi:nil="true"/>
</ord:Customer>
```

Do not assume these three cases carry the same business meaning. For example, absent might mean "do not update"; empty might mean "clear value"; nil might mean "value currently unknown". Semantics must be defined by the business contract; XSD itself does not assign business meaning.

| XSD State | JAXB Representation | .NET Representation | Wire Check |
|---|---|---|---|
| Optional absent | `null`, `JAXBElement`, or presence state depending on binding | Nullable reference, `Specified` flag, or wrapper | Element does not appear |
| Present empty | Empty `String`/object | Empty `String`/object | Tag present, no text |
| Present nil | `JAXBElement` nil/nillable handling depending on binding | `IsNullable`/nullable serialization | `xsi:nil="true"` |

Do not infer XML solely from a property's value after deserialization; generators/runtimes may collapse states. Create fixtures for all three forms and test actual serialization/deserialization.

### 5.2. Java Primitives and .NET Value Types

An XSD `xs:int` can become Java `int`, `Integer`, `JAXBElement<Integer>`, or another wrapper depending on binding. In C#, it can become `int` plus `PropertyNameSpecified`, or `int?` if the generator/options support nullable mapping.

Example C# generated class pattern:

```csharp
public int Quantity { get; set; }
[System.Xml.Serialization.XmlIgnore]
public bool QuantitySpecified { get; set; }
```

If `QuantitySpecified` is `false`, the serializer may omit the element from XML; if `true`, it serializes the value (including zero). If a developer sets `Quantity = 0` but forgets `QuantitySpecified = true`, the server may receive an absent element instead of zero.

Never treat `0`, `false`, empty string, and an absent element as the same state.

### 5.3. xs:sequence, xs:all, and xs:choice

| XSD Compositor | Semantics | Interoperability Risk |
|---|---|---|
| `xs:sequence` | Elements in declared order | Serializers must respect order |
| `xs:all` | Elements may appear in any order within schema constraints | Generators may still serialize a fixed order |
| `xs:choice` | Select one branch (or count per min/maxOccurs) | Generated choice wrappers/identifiers vary |

Choice example:

```xml
<xs:choice>
    <xs:element name="cardPayment" type="tns:CardPayment"/>
    <xs:element name="bankTransfer" type="tns:BankTransfer"/>
</xs:choice>
```

JAXB may generate a shared property, `JAXBElement` variants, or annotations for alternatives; .NET may generate a choice identifier enum alongside multiple properties; Zeep may require an object matching the chosen element. Do not expect identical model classes. Verify that the XML contains only the valid choice and does not serialize both alternatives.

### 5.4. Repeating Elements and Arrays/Lists

XSD:

```xml
<xs:element name="line"
            type="tns:OrderLine"
            minOccurs="0"
            maxOccurs="unbounded"/>
```

can produce `List<OrderLine>` in Java, a collection/array in C#, and a list in Python object models. Agree on whether zero items means an absent or empty container; order of repeated elements; whether duplicates are permitted; `maxOccurs`; and pagination/chunking for large lists.

Do not confuse repeated sibling elements with a wrapper element. These two XML shapes have different schemas:

```xml
<ord:lines>
    <ord:line>...</ord:line>
    <ord:line>...</ord:line>
</ord:lines>
```

```xml
<ord:line>...</ord:line>
<ord:line>...</ord:line>
```

### 5.5. Enums and Unknown Values

An XSD enumeration may generate a Java enum, C# enum, or string/dynamic value in Python. Divergence occurs when the server adds a new enum value that older generated clients do not yet recognize.

Decide whether enums are closed or open; whether older clients encountering an unknown value reject, preserve the raw string, or map a fallback; whether versioned schemas/operations are needed for breaking changes; and whether the contract defines an `UNKNOWN`/`OTHER` value.

If consumers must be forward-compatible, consider `string` + validation/documentation or a contract-supported extension pattern rather than assuming every generator handles unknown enums the same way.

### 5.6. xs:date, xs:dateTime, Timezone, and Duration

This is a very common cross-platform pitfall:

| XSD Type | Meaning | Common Language Types |
|---|---|---|
| `xs:date` | Calendar date, no time-of-day | `LocalDate`, `DateOnly`, Python `date` |
| `xs:time` | Time of day | `LocalTime`, `TimeOnly`, Python `time` |
| `xs:dateTime` | Date + time, timezone optional or present | `XMLGregorianCalendar`, `DateTime`/`DateTimeOffset`, Python `datetime` |
| `xs:duration` | Time duration per XML Schema | `Duration`/custom wrapper |

Do not map `xs:date` to `Instant` if the contract specifies only a calendar date. `Instant` represents a UTC point in time; calendar dates have no timezone. For `xs:dateTime`, specify whether timezone is required or optional and define UTC normalization rules. Never let the server interpret offsetless timestamps using the JVM/OS default timezone.

XML examples:

```xml
<!-- Date only -->
<ord:deliveryDate>2026-11-27</ord:deliveryDate>

<!-- Date-time with UTC offset -->
<ord:createdAt>2026-11-27T09:30:00Z</ord:createdAt>

<!-- Date-time with explicit offset -->
<ord:createdAt>2026-11-27T16:30:00+07:00</ord:createdAt>
```

Representations with equivalent offsets can refer to the same instant, yet they cannot substitute for date-only semantics. Test leap days, midnight, offsets, and timezone transitions relevant to the system.

### 5.7. Decimal, Precision, and Rounding

`xs:decimal` is an exact decimal number in lexical form, not binary floating-point. Java `BigDecimal`, .NET `decimal`, and Python `Decimal` are typically much better suited than `double`/`float` for monetary values.

```xml
<xs:simpleType name="Money">
  <xs:restriction base="xs:decimal">
    <xs:totalDigits value="12"/>
    <xs:fractionDigits value="2"/>
    <xs:minInclusive value="0.00"/>
  </xs:restriction>
</xs:simpleType>
```

Tests must verify digit/fraction limits, negative numbers, rounding, and lexical formats. Do not use `double` and expect serialization/decoding to preserve exact decimals. Rounding rules belong to the business contract; XSD facets only constrain lexical/value spaces.

### 5.8. QName, any, and Wildcard Schemas

XSD `xs:QName` is a value carrying a namespace URI and local name, written with a prefix in XML lexical form. The prefix must be declared; generated code may represent `QName` via `javax.xml.namespace.QName` or an equivalent type in .NET/Python.

With `xs:any` or `xs:anyAttribute`, the schema permits extension content. Generators may map open content to DOM `Element`, `XmlElement`, `XmlAnyElement`, `lxml` elements, or objects depending on the stack. Interoperability tests must verify:

- The namespace of extension elements is preserved.
- Unknown content is not silently dropped when a client parses and re-serializes.
- Wildcard `processContents`/namespace constraints are honored.
- The server handles unknown extensions per the published policy.

Use wildcards intentionally and bound namespaces/sizes. Overly permissive schemas leave clients unsure how to validate or authorize extensions.

### 5.9. Binary, Base64, and Attachments

XSD `xs:base64Binary` can be mapped to `byte[]`, `byte[]`, `bytes`, or streams/wrappers. When using inline base64, the XML payload contains a Base64 string; when using MTOM/XOP, the SOAP package may reference an external MIME part.

These are two distinct wire representations. The client must support the exact mechanism published by the server. Verify byte content, media type, content ID, size limits, and cleanup; do not merely assert that the generated property is non-null.

## 6. Non-Java Client Generation Toolchains

Generate clients from the **released WSDL artifact**. Record toolchain versions and options so client generation is reproducible.

### 6.1. Java JAXB/XJC

XJC generates Java models from XSD; JAXB annotations and binding files control package/type mapping. With the same schema, changing package mappings or JAXB versions can alter generated sources without changing the XML contract.

Calling a service from a Spring-WS client does not require a WSDL-generated SOAP stack: the application can use JAXB-generated classes with `WebServiceTemplate`, `SOAPActionCallback`, and a `WebServiceMessageSender`. Spring-WS focuses on document-driven SOAP messaging; generated JAX-WS proxies are not required.

### 6.2. .NET and dotnet-svcutil

.NET projects can use `dotnet-svcutil` to generate proxy/client code from WSDL metadata. The tool generates operation methods, request/response types, serializer attributes, and binding/endpoint configuration. Some legacy projects use `svcutil.exe` with WCF tooling.

General workflow example:

```powershell
dotnet tool install --global dotnet-svcutil
dotnet-svcutil https://partner.example.org/orders.wsdl
```

Exact commands/options depend on the SDK and target framework. After generating code, inspect the generated configuration/bindings: SOAP version, message encoding, security mode, endpoint URI, and `SOAPAction`. Never commit dev endpoint URLs or secrets in generated configs.

A .NET generated client may use `XmlSerializer` or `DataContractSerializer` depending on tool/options. Inspect attributes and serialization output; a C# class does not automatically guarantee accurate serialization of every schema construct.

### 6.3. Python Zeep

Zeep consumes WSDL/XSD and builds a service proxy/dynamic types. Example:

```python
from zeep import Client
from zeep.transports import Transport
from requests import Session

session = Session()
# Configure a test-only CA bundle or client certificate as required.
transport = Transport(session=session, timeout=15)

client = Client(
    "https://partner.example.org/orders.wsdl",
    transport=transport,
)

service = client.service
result = service.SubmitOrder(
    requestId="REQ-1001",
    customerId="C-42",
)
print(result)
```

This is a skeleton illustrating a WSDL-driven client. Exact operation names/argument shapes are governed by WSDL binding/type definitions. Never disable TLS verification for convenience; configure appropriate CA/test certificates. Zeep can introspect services/types to inspect signatures created from the WSDL.

### 6.4. SoapUI and Raw SOAP Clients

SoapUI or an equivalent SOAP-capable tool is useful for importing a WSDL, generating sample requests, editing Headers, and saving raw requests/responses. Use them to test the contract independently of generated code; if SoapUI succeeds while a generated .NET client fails, compare the raw wire XML and transport/security configuration.

Raw HTTP/SOAP fixtures are also useful in CI, provided `Content-Type`, `SOAPAction`, and Envelope version match the binding. Do not send a bare XML Body when the endpoint expects a SOAP Envelope.

### 6.5. Generator Version Is a Dependency

Record in integration test documentation:

- WSDL/XSD artifact hash/version.
- Java/JDK and JAXB/XJC versions.
- .NET SDK/`dotnet-svcutil` version or WCF package versions.
- Python/Zeep versions and transport dependencies.
- Code generation options/binding files.
- SOAP version, endpoint URI profile, and WS-* requirements.

When upgrading a generator, diff both the generated source and the raw serialized XML. Do not accept behavioral shifts just because the source diff looks like a refactor.

## 7. Testing the Spring-WS Server with Requests from Non-Java Clients

The most reliable way to verify interoperability is taking raw requests produced by a real client (or real generator) and sending them to the Spring-WS server. Three complementary test layers exist:

1. **Generated-client tests:** use the WSDL-generated client to call a test/staging endpoint.
2. **Wire fixture tests:** store real SOAP requests/responses and replay them in integration tests.
3. **Cross-stack round-trip tests:** non-Java client sends a request, Spring-WS returns a response, and the client deserializes and asserts the business result.

### 7.1. Illustrative Spring-WS Endpoint

Suppose the contract has the request:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/orders/v1">
    <ord:requestId>REQ-1001</ord:requestId>
    <ord:customerId>C-42</ord:customerId>
    <ord:quantity>2</ord:quantity>
</ord:SubmitOrderRequest>
```

The endpoint can process it using JAXB-generated classes:

```java
@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";
    private final OrderApplicationService service;

    public OrdersEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        OrderResult result = service.submit(request);
        SubmitOrderResponse response = new SubmitOrderResponse();
        response.setOrderId(result.orderId());
        response.setStatus(result.status());
        return response;
    }
}
```

The illustrative request/response classes are types generated from the XSD or models with matching XML bindings. The endpoint receives XML already parsed/unmarshalled by Spring-WS; non-Java clients need no knowledge of Java class names, constructors, or packages.

### 7.2. Server-Side Contract Tests

`MockWebServiceClient` can test the message pipeline inside the JVM, but it does not emulate every wire request from a .NET/Python serializer. Store several SOAP envelopes captured from external clients and validate/replay them against the server.

Tests should assert Body root QName/namespace; element presence/absence/nil/order; numeric/date/time values; headers/`SOAPAction` if required by the binding; response payload/Fault detail; and that the domain service runs only when the message is valid.

### 7.3. HTTP Endpoint Smoke Test

A real request requires full HTTP headers matching the binding:

```http
POST /soap/orders HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:orders:SubmitOrder"

<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Body>
    <ord:SubmitOrderRequest>
      <ord:requestId>REQ-1001</ord:requestId>
      <ord:customerId>C-42</ord:customerId>
      <ord:quantity>2</ord:quantity>
    </ord:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
```

This is a SOAP 1.1 over HTTP example. For SOAP 1.2, the Envelope namespace and HTTP `Content-Type`/`action` parameter differ. Do not copy SOAP 1.1 headers onto a SOAP 1.2 binding.

### 7.4. CI Pipeline for Generated Clients

1. Download the WSDL and all XSD imports from a fixed build artifact/version.
2. Run the .NET/Python/Java generator with pinned versions and options.
3. Build the generated client.
4. Invoke the integration environment endpoint.
5. Verify response objects and error mapping.
6. Store sanitized raw SOAP exchanges as fixture/diagnostic artifacts.
7. Compare contract hashes/diffs if WSDL/XSD changed.

Do not stop at generating code and confirming compilation. Code can compile while serializing XML with the wrong namespace/order/action.

## 8. Testing Non-Java Clients with .NET

A .NET client generated from WSDL typically provides proxy methods; generated request/response classes carry attributes governing XML serialization. C# property and class names do not have to match the JAXB model.

### 8.1. Generating a Service Reference

With a .NET toolchain supporting WCF clients, `dotnet-svcutil` can generate a service client from a WSDL or metadata endpoint:

```powershell
dotnet tool install --global dotnet-svcutil
dotnet-svcutil https://partner.example.org/orders.wsdl
```

You can use Visual Studio Connected Services or metadata tooling appropriate for the target framework. For legacy .NET Framework, `svcutil.exe` is the common tool.

When generating, check the tool output and configuration:

- Does the SOAP 1.1/1.2 binding match the service?
- Is message encoding text XML or MTOM?
- Is the endpoint address accurate for the environment?
- Do security mode/credentials match the contract?
- Are `SOAPAction`/operation actions right?
- Do WSDL/XSD imports resolve from the network/build agent?

### 8.2. Invoking the Generated .NET Client

Exact code depends on proxy and method names created by the generator; general WCF-style pattern:

```csharp
var binding = new BasicHttpBinding(BasicHttpSecurityMode.Transport);
var endpoint = new EndpointAddress(
    "https://api.example.org/soap/orders");

var client = new OrdersPortTypeClient(binding, endpoint);

var request = new SubmitOrderRequest
{
    RequestId = "REQ-1001",
    CustomerId = "C-42",
    Quantity = 2
};

var response = await client.SubmitOrderAsync(request);

if (response.Status != "ACCEPTED")
{
    throw new InvalidOperationException("Unexpected order status");
}
```

This illustrates a WCF-style proxy; constructors, async methods, binding names, and generated property names depend on the WSDL/generator. Do not copy verbatim if your generated client source has a different API.

### 8.3. Inspecting Raw XML When a .NET Client Fails

When a .NET proxy fails calling Spring-WS:

- Enable message logging/tracing in the test environment with masking.
- Read the actual outbound SOAP Envelope.
- Compare namespace URIs, element order, absent/nil fields, and `SOAPAction`.
- Check `Specified` flags or serializer attributes.
- Check binding version and `Content-Type`.
- Inspect the Fault detail/body returned by the server.
- Verify the client is not using a dev/internal endpoint address from the WSDL.

Do not hand-edit generated code as a permanent fix if the issue stems from WSDL mapping. Prefer adjusting the contract or generator customizations/binding options, then regenerate so changes remain reproducible.

## 9. Testing Python Zeep Clients

Zeep reads WSDL/XSD to construct a service proxy and dynamic types. This provides a Java-independent way to verify the contract. Zeep documentation describes support for SOAP 1.1/1.2; WS-Addressing, WS-Security, and attachments have specific support levels that must be checked for the pinned version.

### 9.1. Inspect the WSDL Before Calling

```bash
python -mzeep https://api.example.org/soap/orders.wsdl
```

This introspection command shows services, ports, bindings, operations, and type signatures recognized by Zeep. If the expected operation is missing, check WSDL service/port and binding before changing request code.

### 9.2. Invoking an Operation

```python
from zeep import Client
from zeep.transports import Transport
from requests import Session

session = Session()
session.verify = "/etc/ssl/certs/partner-ca.pem"

transport = Transport(
    session=session,
    timeout=20,
    operation_timeout=30,
)

client = Client(
    "https://api.example.org/soap/orders.wsdl",
    transport=transport,
)

response = client.service.SubmitOrder(
    requestId="REQ-1001",
    customerId="C-42",
    quantity=2,
)

assert response.status == "ACCEPTED"
```

This example uses the Zeep service proxy; exact argument names and nested object structures are defined by the WSDL. Transport timeout for WSDL/XSD loading differs from operation timeout. Keep session TLS verification enabled; supply a managed CA bundle if the endpoint uses a private CA.

### 9.3. Optional Values and xsd:choice in Zeep

Zeep provides sentinel/value helpers for special cases such as omitting an optional element, and helpers for `xsd:choice`. Consult the datastructures guide for your pinned version instead of passing `None` for every state.

Test these variations: omitting an optional element; sending a nil element if allowed by XSD; sending an empty string; picking the exact `xs:choice` branch; zero/one/many repeated elements; and unknown enums or wildcard values if allowed by schema.

For tests needing raw request XML, use Zeep's history/plugin or `Client.create_message()` to build the XML message unsent, then compare against contract fixtures. Never capture logs containing credentials or PII into CI artifacts.

### 9.4. Zeep Strict Mode and XML Security

Zeep settings include strict mode and XML parsing options. Do not disable strict mode or allow DTDs/external entities merely to get a non-standard service working. First pinpoint where the WSDL/XSD is invalid and fix the contract/service if under your control; if a compatibility setting is unavoidable, scope it strictly to that client with an explicit regression test.

Preserve XML external entity protections; fetch WSDL/XSD only from trusted sources; bound XML size/depth and timeouts. WSDL/XSD caching helps performance, though caches must be keyed to contract versions to avoid silently running clients against stale schemas.

## 10. Direct Comparison of Generated Data Types

The table below describes **common** mappings, not guarantees across all generators. Exact mappings depend on XSD facets, binding files, CLI options, serializers, and runtime versions.

| XSD/XML | Common Java JAXB | Common .NET | Common Python Zeep | What to Check |
|---|---|---|---|---|
| `xs:string` | `String` | `string` | `str` | Encoding, empty/absent |
| `xs:boolean` | `boolean`/`Boolean` | `bool`/`bool?` | `bool` | `true`/`false` lexical form and absent |
| `xs:int` | `int`/`Integer` | `int`/`int?` + `Specified` | `int` | Range and presence |
| `xs:long` | `long`/`Long` | `long`/`long?` | `int` | 64-bit range |
| `xs:decimal` | `BigDecimal` | `decimal` | `Decimal` | Precision/`fractionDigits` |
| `xs:date` | `XMLGregorianCalendar` or custom binding | `DateOnly`/`DateTime` depending on tool | `date` | Do not attach timezone |
| `xs:dateTime` | `XMLGregorianCalendar`/calendar type | `DateTime`/`DateTimeOffset` depending on tool | `datetime` | Offset/UTC/naive timestamp |
| `xs:base64Binary` | `byte[]` | `byte[]` | `bytes` | Binary vs. MTOM |
| `xs:QName` | `javax.xml.namespace.QName` | `XmlQualifiedName` | QName object | Namespace URI/local name |
| `xs:enum` restriction | Java enum or string | enum/string | `str`/dynamic type | Unknown values |
| `xs:choice` | `JAXBElement`/choice binding | choice identifier/alternative fields | compound/choice helper | Only one valid branch |
| `xs:any` | DOM/`Element`/custom type | `XmlElement`/Any | `lxml`/object | Namespace wildcard policy |
| repeated element | `List<T>` | collection/array | `list` | Empty vs. absent, order |

### 10.1. Different Generated Code Does Not Mean a Different Contract

For example, Java may expose `getDeliveryDate()` returning `XMLGregorianCalendar`; .NET exposes property `DeliveryDate`; Python Zeep returns a `date`/`datetime` object. All three can serialize into compatible lexical XML.

Do not write tests requiring field/method names to match across languages. Test wire XML and business semantics.

### 10.2. Binding Customizations Can Shift Behavior

JAXB external binding files, XJC plugins, .NET serializer options, or Zeep custom settings can alter generated code behavior. Store customizations in source control and test raw serialization. If one platform requires a manual mapping layer to preserve schema semantics, keep that mapping at the adapter/service boundary rather than leaking it into the domain model.

## 11. SOAPAction, SOAP Version, and HTTP Binding

`SOAPAction` is where non-Java clients often hit mismatches due to differing WSDL/binding/runtime conventions.

### 11.1. SOAP 1.1

SOAP 1.1 over HTTP typically passes `SOAPAction` in an HTTP header. The binding may declare an action per operation; generated clients send that value on invocation. If the header is missing or wrong and server mapping relies on `SOAPAction`, the dispatcher may fail to select the right operation even with a valid Body XML.

### 11.2. SOAP 1.2

SOAP 1.2 uses content type `application/soap+xml`; action can be represented as a content type parameter per the SOAP 1.2 HTTP binding. Do not assume SOAP 1.1's `SOAPAction` header is always present.

### 11.3. Checking Both Body and Action

A compatibility test must verify that the SOAP Envelope namespace matches the version; HTTP `Content-Type` matches the binding; `SOAPAction`/`action` parameter matches the WSDL binding; Body root QName matches the operation message; response content type and SOAP version align; and Fault status/body are parsed properly by the client.

If server mapping uses the payload root QName, a wrong `SOAPAction` might not break endpoint selection yet still violates the contract/interoperability with other partners. Verify action whenever defined by the WSDL, not merely whether the endpoint was invoked.

## 12. SOAP Headers, WS-Addressing, and Out-of-Body Metadata

Not all data in a SOAP message lives in the Body. Non-Java clients may add header blocks such as correlation IDs, WS-Addressing `Action`/`To`/`MessageID`, tenant metadata, or security tokens. Spring-WS endpoints/interceptors can read these headers.

### 12.1. SOAP Headers Are XML with QName and Role

Example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Header>
    <wsa:Action>urn:orders:SubmitOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:12345678-1234-1234-1234-123456789abc</wsa:MessageID>
    <ord:CorrelationId>corr-1001</ord:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:SubmitOrderRequest>...</ord:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
```

A Header QName consists of namespace URI + local name. Prefixes may vary. SOAP `role`/`actor` and `mustUnderstand` semantics also matter; a header block targeted at a receiver may be mandatory to understand.

### 12.2. WS-Addressing Is Not SOAPAction

WS-Addressing is a set of SOAP header properties such as `Action`, `To`, `MessageID`, `RelatesTo`, and `ReplyTo`. `SOAPAction` in the binding/HTTP may relate to the operation action, yet does not automatically substitute for full WS-Addressing.

Both sides must agree on:

- Whether WS-Addressing is used and which version.
- Action URI per operation.
- Whether the `To` endpoint URI is validated.
- `ReplyTo`/anonymous addressing behavior.
- `MessageID` and `RelatesTo` correlation semantics.
- Fault mapping if actions/headers are invalid.

A client might send a valid Body yet the wrong WS-Addressing `Action`, causing endpoint mapping or an interceptor to reject the request.

### 12.3. Inspecting Headers via Raw XML and APIs

With generated clients, inspect actual headers rather than only checking proxy method arguments. .NET/WCF can use message inspectors/operation contexts; Zeep has SOAP headers/WSA helpers/plugins; Java Spring-WS clients have callbacks/interceptors and SOAP message APIs.

If the server mandates a header, test absent, malformed, unsupported role, and `mustUnderstand`. If correlation metadata arrives via a header, verify it reaches the right business/audit context and the response carries the corresponding `RelatesTo`/correlation per contract.

## 13. SOAP Fault Interoperability and Exception Mapping

Different SOAP stacks translate the same Fault into different exception classes. Do not require Java/.NET/Python to throw the exact same exception type. Compare the Fault XML and business outcome.

A SOAP 1.1 Fault typically contains `faultcode`, `faultstring`, `faultactor` (optional), and `detail`. A SOAP 1.2 Fault has `Code`, `Reason`, optional `Node`/`Role`, and `Detail`.

### 13.1. Fault Detail Must Be Part of the Contract

Example XSD definition:

```xml
<xs:element name="OrderFault">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="message" type="xs:string"/>
      <xs:element name="retryable" type="xs:boolean"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
```

The Spring-WS server should map application errors to a SOAP Fault detail with a stable namespace and fields. .NET/Python/Java clients read the detail and map it to exceptions/domain results per their own implementation.

Never put Java class names or Java stack traces inside the detail schema. Details should expose only information partners need to handle errors, such as error code, correlation ID, field violations, and retryability if defined by the contract.

### 13.2. Testing Faults from Both Sides

| Test Origin | Error Source | What to Verify |
|---|---|---|
| Spring-WS server | Endpoint/exception resolver returns Fault | External client parses code/reason/detail |
| Non-Java client | Sends malformed request or business-rejected request | Spring-WS returns Fault per contract |
| Mock partner service | Returns Fault envelope fixture | Java client classifies/rethrows properly |
| HTTP gateway | Returns non-SOAP status/error page | Client distinguishes transport error from SOAP Fault |

An HTTP 502/503 HTML page is not a valid SOAP Fault, even though a client stack may throw a generic exception. If the client retries by fault code, ensure transport errors are classified separately.

### 13.3. Fault Code Alone Does Not Dictate Retries

A SOAP Server/Receiver Fault may be transient or a business failure; a Client/Sender Fault usually indicates an invalid request, yet you must inspect the contract detail. Retries must rely on code/detail policy, idempotency keys, operation semantics, and bounded attempts.

Test both recognized Fault Details and unrecognized Details so clients have a safe fallback. Never retry indefinitely when a partner continuously returns a Server Fault.

## 14. WS-Security and Certificates Across SOAP Stacks

WS-Security message-level security is language-independent. XML Signature, XML Encryption, tokens, and timestamps must be serialized/verified under agreed profiles and canonicalization rules.

### 14.1. Common Differences

- `UsernameToken` password text/digest and nonce/created handling.
- X.509 token inclusion mode (`BinarySecurityToken`, issuer/serial, thumbprint).
- Signature algorithms, digest algorithms, and canonicalization.
- Signed parts: Body, Timestamp, To/Action/custom headers.
- Encryption target/algorithm/key transport.
- Timestamp TTL, clock skew, and replay cache.
- Trust chain, certificate alias, and key identifier.
- SOAP 1.1/1.2 namespaces and WS-Security policy assertions.

A Java client validly signing a message with a certificate does not automatically prove a .NET/WCF client shares the same token/algorithm/parts configuration. Cross-stack tests with test credentials and message fixtures are required.

### 14.2. TLS Broker/HTTPS Differs from WS-Security

HTTPS protects the transport hop between client and endpoint (or reverse proxy). WS-Security protects SOAP message-level content and can preserve integrity/confidentiality across intermediaries per policy. TLS does not replace message signatures when end-to-end proof is needed; message signatures do not replace hostname validation/TLS.

### 14.3. Security Test Matrix

- Client lacks credentials → server rejects.
- `UsernameToken` wrong password → rejected before business service.
- X.509 certificate untrusted/expired → rejected.
- Signature modified after signing → rejected.
- Body signed while routing header unsigned → test threat model; sign business-affecting headers if required by policy.
- Timestamp expired/future beyond threshold → rejected per clock-skew policy.
- Replay of same signed request → replay cache/idempotency policy blocks duplicates.
- Wrong TLS CA/hostname → handshake/connection fails before SOAP parsing.

Never use production private keys in tests or fixtures. Manage separate test certificates/keystores, restrict permissions, rotate them, and never log sensitive security headers/tokens/signature material.

## 15. MTOM/SOAP with Attachments Across Platforms

XSD `xs:base64Binary` can be transmitted inline in the Body or optimized with MTOM/XOP. When MTOM is enabled, the SOAP Envelope may reference a MIME part via `xop:Include` and `Content-ID`.

### 15.1. Wire Representation

Inline:

```xml
<doc:content>SGVsbG8gV29ybGQ=</doc:content>
```

MTOM/XOP:

```xml
<doc:content>
    <xop:Include
        xmlns:xop="http://www.w3.org/2004/08/xop/include"
        href="cid:attachment-1"/>
</doc:content>
```

A MIME part accompanies the message with a matching `Content-ID`. Do not treat the two transfer forms as identical at the transport layer even though they restore the same binary value in the object model.

### 15.2. Attachment Compatibility Checklist

- Is MTOM/attachment support enabled on the client?
- Are SOAP version and `Content-Type: multipart/related` accurate?
- Does `xop:Include` `href` point to the right `Content-ID`?
- Are content type and file name metadata stable?
- Is the binary payload accidentally Base64 decoded/encoded twice?
- Are payload size limits aligned across client, gateway, server, and proxy?
- Does streaming/temp-file lifecycle avoid holding whole files in memory?
- Does the signature/encryption policy protect attachment contents as required?

### 15.3. Testing with Real Files

Create binary file fixtures with known checksums. Send from .NET/Python/Java clients and verify the server receives the exact byte length/hash; generate response attachments in reverse and verify on the client. Cover empty files, small files, near-limit files, varying MIME types, and invalid content IDs.

Do not test only a tiny text string; encoding/caching and buffering behavior can differ significantly with large files.

## 16. Spring-WS Client Calling a Non-Java Partner Service

Spring-WS does not need a generated JAX-WS proxy to invoke SOAP. `WebServiceTemplate` can send an XML `Source` directly or marshal JAXB objects, preserving a contract-centric approach.

### 16.1. Client Using Generated JAXB Types

```java
@Configuration
public class PartnerSoapConfiguration {

    @Bean
    Jaxb2Marshaller partnerMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.partner.orders");
        return marshaller;
    }

    @Bean
    WebServiceTemplate partnerWebServiceTemplate(
            Jaxb2Marshaller partnerMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(partnerMarshaller);
        template.setUnmarshaller(partnerMarshaller);
        template.setDefaultUri("https://partner.example.org/soap/orders");
        template.setMessageSender(new HttpUrlConnectionMessageSender());
        return template;
    }
}
```

The package context is the JAXB package generated from the partner's XSD. In production, select an appropriate sender for TLS, authentication, pooling, and timeouts. The example only illustrates template + marshaller; never hardcode credentials or private keys in source.

Calling the service:

```java
public SubmitOrderResponse submitOrder(
        WebServiceTemplate template,
        SubmitOrderRequest request) {

    return (SubmitOrderResponse) template.marshalSendAndReceive(
        request,
        new SoapActionCallback("urn:partner:SubmitOrder"));
}
```

`SoapActionCallback` fits when the binding requires `SOAPAction`. If the partner uses SOAP 1.2, WS-Addressing actions, or custom headers, configure them according to the WSDL/policy; do not assume a SOAP 1.1 callback covers every action/header.

### 16.2. Client Sending an XML Source Directly

If you do not want generated JAXB classes dictating the model, you can send an XML `Source`:

```java
Source request = new StringSource("""
    <ord:GetOrderStatusRequest
        xmlns:ord="https://partner.example.org/orders/v1">
        <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderStatusRequest>
    """);

Source response = template.sendSourceAndReceive(
    "https://partner.example.org/soap/orders",
    request,
    new SoapActionCallback("urn:partner:GetOrderStatus"),
    responseMessage -> responseMessage.getPayloadSource());
```

This helps for contract-centric integration or XML structures that do not map cleanly to a Java object model. However, the application must explicitly manage XML construction/parsing/validation. Never concatenate user input into XML strings; use a marshaller/XML writer for proper escaping and validation.

### 16.3. Testing Outgoing Java Clients with MockWebServiceServer

`MockWebServiceServer` verifies requests sent by a Spring-WS client and supplies simulated responses. It is useful for unit/in-process tests, yet does not replace calling a real non-Java endpoint. For interoperability acceptance, run generated clients on real runtimes/platforms and verify raw exchanges.

## 17. Cross-Platform Test Matrix

An integration plan should test producer/consumer pairs rather than testing only one stack on one side.

| Producer | Consumer | Goal |
|---|---|---|
| Spring-WS Java client | Spring-WS server | Same-stack baseline |
| .NET generated client | Spring-WS server | External client request interoperability |
| Python Zeep | Spring-WS server | Independent WSDL/XSD interpretation |
| Spring-WS client | .NET/WCF service | External server response/Fault compatibility |
| Spring-WS client | Python SOAP service | Cross-stack response parsing |
| Raw SOAP fixture/SoapUI | Spring-WS server | Wire-level contract independent of generators |

### 17.1. Coverage by Operation and Message Shape

For each operation, verify at minimum:

- A typical success request/response.
- Required/optional/nillable element variants.
- Repeated values and empty collections.
- Decimal precision, date/time/timezone.
- Namespace and QName accuracy.
- `SOAPAction`/WS-Addressing if applicable.
- Business Faults and protocol Faults.
- Invalid XML/schema and unknown enum/choice.
- Valid/invalid security if the service enables WS-Security.
- Attachments/MTOM if the operation carries binary data.

Not every operation needs every single case; prioritize by contract risk and usage. Complex schema constructs such as `choice`, substitution groups, wildcards, and imports should be tested early.

### 17.2. Compatibility by Version

Build a client generation/runtime version matrix:

| Contract | Java Generator/Runtime | .NET Generator/Runtime | Python Zeep | Result |
|---|---|---|---|---|
| v1.0 | Pinned baseline | Pinned baseline | Pinned baseline | Pass/Fail + notes |
| v1.1 compatible | Regenerate/old client | Old/new generated client | Pinned/new | Backward compatibility |
| v2.0 breaking | New client | New client | New client | Migration test |

Test at least two directions: old client calling new server (backward compatibility) and new client calling old server (forward compatibility) if committed by the organization. Never assume schema additions are automatically safe; required fields, enums, choice branches, and unknown elements can break old clients.

## 18. Backward Compatibility and Contract Versioning

Evaluate WSDL/XSD changes by consumer impact:

| Change | Risk | Recommendation |
|---|---|---|
| Add optional element | Usually compatible if unknown elements are handled properly | Test old/new generated clients |
| Add required element | Breaking for old clients omitting the field | Version operation/schema or staged rollout |
| Remove element | Breaking if consumers expect it | Deprecate first, version later |
| Change namespace URI | Usually broadly breaking | Namespace versioning/migration |
| Change type/facets | May narrow value space | Compatibility review and boundary tests |
| Add enum value | Old generated clients may reject | Unknown-value strategy/version |
| Add choice branch | Old client generators may not recognize it | Test old clients; version if needed |
| Change `SOAPAction` | Client proxies may still send old action | Version binding/operation and generated code |
| Switch SOAP 1.1 to 1.2 | Binding/`Content-Type`/Fault semantics change | Expose new port/binding or migration profile |
| Add mandatory SOAP Header | Old clients may not send it | Optional rollout, enforce later |

### 18.1. Additive Changes Are Not Automatically Safe

A new optional XSD element might be ignored by a client XML parser, yet JAXB/.NET serializers may reject or fail to preserve unknown elements depending on configuration. Adding an enum value can trigger deserialization errors on closed enums. Therefore, "just adding a field" requires compatibility tests rather than assuming it passes.

### 18.2. Schema Namespace Versioning

A common strategy is versioned namespaces:

```xml
targetNamespace="https://example.org/orders/v1"
```

When a breaking contract occurs, publish a new namespace/port and maintain v1 throughout a migration window. Never change a namespace mid-flight on the same endpoint and expect generated clients to adapt automatically.

### 18.3. Deprecation and Rollout

- Announce deprecation/removal dates for old operations/versions.
- Track consumer identity/version via trusted metadata.
- Run compatibility tests against real client packages.
- Roll out the server before shipping new clients for backward-compatible changes.
- For breaking changes, deploy new ports/namespaces in parallel.
- Maintain a rollback path and version-controlled schema artifacts.

## 19. Diagnosing Interoperability Failures

| Symptom | Common Cause | How to Verify |
|---|---|---|
| Server reports `NoEndpointFound` | Wrong Body root QName/namespace | Raw SOAP Body and endpoint mapping |
| JAXB `UnmarshalException` | Element order/type/nillable mismatch | XSD validation and generated binding |
| .NET omits zero/false fields | `Specified` flag unset | Raw serialized XML and generated class |
| Optional field becomes `xsi:nil` | Generator/runtime mapping | Compare absent/empty/nil fixtures |
| Zeep cannot find operation | WSDL service/port/binding selection | `python -mzeep` and binding QName |
| `SOAPAction` mismatch | SOAP 1.1 action/binding differs from client setting | HTTP headers + WSDL `soapAction` |
| SOAP 1.2 media type error | Wrong `Content-Type`/Envelope version | HTTP request/response headers |
| Unknown enum parse failure | Closed client-generated enum | Raw XML and deserializer exception |
| `DateTime` shifted by hours | Local/offset/UTC handling | Raw lexical value, timezone mapping |
| Decimal rounding error | `float`/`double` used | Serialize exact decimal; facets |
| Missing vs. nil conflated | Generated type drops presence | Presence flags/`JAXBElement`/wire fixtures |
| Fault detail lost | Client framework omits detail by default | Raw Fault Envelope, inspect SOAP fault object |
| HTTP 500 treated as SOAP Fault | Gateway returned HTML/non-SOAP | `Content-Type`/body and transport exception |
| Signature invalid | Canonicalization/algorithm/parts/cert mismatch | WS-Security policy and signed XML |
| Attachment empty | MTOM disabled or `Content-ID` mismatch | MIME boundary/`Content-ID`/XOP |
| WSDL loads yet calls fail | `soap:address` points to wrong endpoint | Inspect binding/service/port and resolved URL |
| Request works only from Java | Java-specific type/serialization assumptions | External generated-client round-trip |

### 19.1. Ordered Investigation Workflow

1. Preserve masked raw requests/responses; do not inspect only generated objects.
2. Check HTTP status, `Content-Type`, SOAP version, and endpoint address.
3. Verify WSDL binding, operation, action, and namespace.
4. Parse XML and check QName/order/nillable/choice against the XSD.
5. Validate the message against the versioned XSD artifact.
6. Inspect the generated client serializer/deserializer and binding options.
7. Check SOAP Headers, WS-Addressing, and security policy.
8. Inspect Fault detail or HTTP gateway body.
9. Reproduce using an independent client (SoapUI/Zeep/.NET) to isolate stack issues.
10. Fix contract/configuration/custom bindings, regenerate clients, and re-run the matrix.

Never send unmasked production SOAP logs containing personal data, credentials, tokens, or payment information to external tools/vendors.

## 20. Hands-On Exercise: Spring-WS Orders Service with .NET and Python Clients

The objective is to prove a Spring-WS endpoint accepts requests from two clients on different platforms and both clients process responses/Faults per contract.

### Phase A — Standardize the Contract

1. Create namespace `https://example.org/orders/v1`.
2. Define XSDs for `SubmitOrderRequest`/`Response`, `OrderLine`, `Money`, and `OrderFault`.
3. Define required/optional/nillable fields.
4. Define ordering via `xs:sequence` and alternatives via `xs:choice` as needed.
5. Define date/dateTime/timezone, decimal facets, enums, and repeated elements.
6. Create a document/literal WSDL with explicit SOAP version and actions.
7. Package WSDL/XSD imports and verify every URI/`schemaLocation`.
8. Store versioned/hashed contract artifacts.

### Phase B — Spring-WS Server

9. Generate JAXB classes from XSD or use XML payload mapping.
10. Create `OrdersEndpoint` with `@PayloadRoot` and application service.
11. Configure `MessageDispatcherServlet`, message factory, OXM, validation, and interceptors.
12. Configure Fault mapping with stable fault codes/details.
13. Expose WSDL/endpoint addresses matching the test environment.
14. Write `MockWebServiceClient` tests for QName, schema, validation, and business Faults.
15. Write HTTP integration smoke tests for URLs, SOAP version, `SOAPAction`, and TLS.

### Phase C — .NET Client

16. Generate a client from the WSDL artifact using `dotnet-svcutil` or Connected Services for your target.
17. Record SDK/tool versions and generated files.
18. Inspect generated bindings/endpoint configuration.
19. Invoke `SubmitOrder` and verify the response object.
20. Capture raw SOAP requests/responses in the test environment.
21. Test optional absent, nil, quantity zero, decimal boundaries, and `dateTime` offsets.
22. Test Fault details and invalid requests.
23. Test MTOM if the operation includes binary attachments.

### Phase D — Python Zeep Client

24. Run `python -mzeep` to inspect WSDL services/ports/operations.
25. Pin Zeep and dependencies.
26. Build a `Client` with TLS verification and operation timeout.
27. Invoke `SubmitOrder` and verify the response.
28. Test optional/nil, choice, repeated values, and enum handling.
29. Capture raw messages via plugin/history or `create_message`.
30. Test SOAP Faults and response details.
31. If needed, test WSSE/WS-Addressing/MTOM per Zeep version support.

### Phase E — Cross-Platform Acceptance

32. Send equivalent fixture semantics from .NET and Python; compare QNames, fields, and values after deserialization.
33. Send requests with the wrong namespace; the server must reject/map errors consistently.
34. Send optional absent/nil/empty; verify semantics are not unintentionally collapsed.
35. Send decimal/dateTime boundary cases.
36. Test both SOAP 1.1 and 1.2 if the service publishes both.
37. Test WS-Addressing `Action`/`MessageID`/`ReplyTo` if required by profile.
38. Test signatures/certificates/time skew and replay per security policy.
39. Test HTTP gateway non-SOAP errors and distinguish them from SOAP Faults.
40. Run the compatibility suite with old and new generated clients when releasing new contract versions.
41. Archive sanitized fixtures, generator versions, and result reports.

### Self-Check Questions

1. Why is the XML wire contract more important than generated class names?
2. What roles do WSDL `types`/`message`/`portType`/`binding`/`service`/`port` play?
3. Why is document/literal generally preferred for interoperability?
4. Is an XML prefix part of a QName?
5. What is the difference between `minOccurs="0"` and `nillable="true"`?
6. Which states can JAXB `JAXBElement` and the .NET `Specified` flag preserve?
7. How does `xs:sequence` differ from `xs:choice`?
8. Why should `xs:date` not map directly to `Instant`?
9. When should `BigDecimal`/`decimal`/`Decimal` be used instead of `double`/`float`?
10. How can an unknown enum value break compatibility?
11. How should WSDL imports be packaged for build agents?
12. How does SOAP 1.1 `SOAPAction` differ from SOAP 1.2's `action` parameter?
13. Does WS-Addressing `Action` replace `SOAPAction`?
14. How should SOAP Fault `Detail` be designed for cross-platform use?
15. Why is an HTTP 502 HTML response not a SOAP Fault?
16. Which two boundaries do TLS and WS-Security protect?
17. How does MTOM/XOP differ from inline Base64 on the wire?
18. How do toolchain versions impact generated clients?
19. How do you prove a non-Java client can truly call Spring-WS?
20. Why test both old client → new server and new client → old server?

## 21. Definition of Done — External SOAP Client Interoperability

A service is considered ready for non-Java client integration when:

### Contract

- [ ] WSDL/XSD are versioned, stable artifacts with a complete dependency graph.
- [ ] Binding style/use, SOAP version, actions, endpoint URI, and fault contract are published.
- [ ] Namespace/QName, `elementFormDefault`, and imports/includes are verified.
- [ ] Optional, nillable, sequence, choice, repeated values, and enum semantics are documented.
- [ ] Date/time/timezone, decimal precision, and binary/MTOM representations are specified.
- [ ] Contract does not rely on Java class names, `Map`/`Set` semantics, or proprietary object graphs.

### Generated Clients

- [ ] Java/JAXB client is generated/built from the released WSDL/XSD.
- [ ] .NET client is generated/built from the released WSDL/XSD if partners use .NET.
- [ ] Python Zeep or another client stack inspects the WSDL and invokes required operations.
- [ ] Generator/runtime versions and customization options are pinned/documented.
- [ ] Raw SOAP requests from each client match QName, namespace, body structure, and action.
- [ ] Generated sources can be regenerated without manual edits outside documented processes.

### Runtime Interoperability

- [ ] Spring-WS accepts requests from non-Java clients in an HTTP integration environment.
- [ ] Non-Java clients deserialize responses per contract.
- [ ] Clients parse Fault code/reason/detail.
- [ ] Headers, WS-Addressing, and `SOAPAction` are verified if used.
- [ ] SOAP 1.1/1.2 are tested per binding if the service publishes both.
- [ ] WS-Security token/signature/certificate/time policies are cross-tested.
- [ ] MTOM/attachments are tested with MIME integration if operations support them.
- [ ] Transport errors and SOAP Faults are classified separately.

### Versioning and Operations

- [ ] Compatibility matrix covers old/new clients against new/old servers as committed.
- [ ] Breaking changes have a migration/versioning plan.
- [ ] Sanitized raw-message fixtures and contract regression tests run in CI.
- [ ] Safe logging/tracing redacts PII, credentials, tokens, and binary payloads.
- [ ] Payload/XML depth/timeout limits, TLS validation, and external schema access policies are enforced.
- [ ] Runbook covers comparing WSDLs, regenerating clients, capturing wire messages, and classifying Fault/transport errors.

**Remember:** Non-Java clients do not need to resemble generated Java models; they need to exchange the exact XML/SOAP contract. Inspect the published WSDL/XSD, generated-client behavior, and raw wire messages from each stack. When errors arise, cross-check QName, presence/nil, ordering, data types, binding/action, Fault details, headers, and security policies before altering business code.

## 22. References

- [Spring Web Services 4.1.4 — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): contract-first, supported standards, XML marshalling, client API, server API, and WS-Security.
- [Spring-WS 4.1.x — WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/core/WebServiceTemplate.html): SOAP client execution, send/receive, callbacks, and transport abstraction.
- [Microsoft Learn — Generating a WCF Client from Service Metadata](https://learn.microsoft.com/en-us/dotnet/framework/wcf/feature-details/generating-a-wcf-client-from-service-metadata): `svcutil` generating clients from WSDL/service metadata and options for generated clients.
- [Microsoft Learn — dotnet-svcutil tool](https://learn.microsoft.com/en-us/dotnet/core/additional-tools/dotnet-svcutil-guide): WCF client generation for .NET projects.
- [Zeep — Python SOAP client documentation](https://docs.python-zeep.org/en/latest/): WSDL-driven service proxy, SOAP 1.1/1.2, transport, data structures, attachments, WS-Addressing, and WS-Security.
- [Zeep — Client object](https://docs.python-zeep.org/en/stable/client.html): service/port binding, WSDL/XSD caching, custom service address, and raw XML creation.
- [Zeep — Transports](https://docs.python-zeep.org/en/stable/transport.html): TLS verification, timeouts, session/proxy, and caching.
- [Zeep — Settings](https://docs.python-zeep.org/en/latest/settings.html): strict mode, XML parsing settings, and external entity controls.
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/): SOAP Envelope, Header, Body, Fault, and HTTP binding.
- [W3C — SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): SOAP 1.2 processing model, envelope, roles, `mustUnderstand`, and Fault.
- [W3C — SOAP 1.2 Part 2](https://www.w3.org/TR/soap12-part2/): SOAP 1.2 HTTP binding and `action` parameter.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): WSDL `types`, `message`, `portType`, `binding`, `service`, and `port`.
- [W3C — XML Schema 1.1 Part 1](https://www.w3.org/TR/xmlschema11-1/): schema type system, facets, occurrence, nillable, choice, and sequence.
- [W3C — MTOM](https://www.w3.org/TR/soap12-mtom/): SOAP Message Transmission Optimization Mechanism.
- [OASIS — WS-Security SOAP Message Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): SOAP tokens, XML Signature, and Encryption.

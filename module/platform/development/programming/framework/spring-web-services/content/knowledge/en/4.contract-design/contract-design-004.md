# Document/Literal Wrapped vs. Bare: Message Structure and Choice

> **Chapter:** Contract Design  
> **Scope:** Designing XSD/WSDL for SOAP using contract-first with Spring Web Services (Spring-WS), understanding how JAX-WS and Apache CXF map messages to Java, and protecting compatibility in enterprise system integration.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **document/literal** from **document/literal wrapped** and **document/literal bare**.
2. Read WSDL 1.1 to determine what XML actually goes inside the SOAP Body, instead of guessing from Java method names.
3. Design XSD, `wsdl:message`, `wsdl:portType`, and `wsdl:binding` for both approaches.
4. Explain why Spring-WS routes by payload element, while JAX-WS/CXF clients can present interfaces as Java parameters.
5. Choose a sensible contract style and test compatibility, SOAP Faults, validation, and WS-Security before integrating.

An overarching premise: **WSDL/XSD and the XML exchanged over the wire are the contract between two systems.** Java classes, JAXB models, method names, endpoint adapters, or proxies are only implementations of that contract.

## 2. Three Concepts Often Confused at the Same Level

In WSDL 1.1, the SOAP binding specifies `style` and `use`; **wrapped/bare are ways of organizing documents and a mapping convention**, not two different values of `soap:binding/@style`.

| Concept | Meaning | Representation in WSDL/SOAP |
|---|---|---|
| **Document style** | SOAP Body contains XML elements representing a document; the contract is defined via schema elements | `<soap:binding style="document">` |
| **Literal use** | SOAP content is serialized according to XML Schema, without legacy SOAP encoding | `<soap:body use="literal">` |
| **Document/literal wrapped** | A *wrapper* element in the Body represents the operation; child elements often map to parameters | XML root usually shares the operation's local name; response usually has a `Response` suffix |
| **Document/literal bare** | A business document element directly serves as the Body payload, without adding an operation-wrapped element | XML root is usually `GetOrderStatusRequest` or a dedicated business message name |

Mental model:

~~~mermaid
flowchart TD
    A["WSDL 1.1 SOAP binding"] --> B["style = document"]
    B --> C["use = literal"]
    C --> D{"Shape of XML element in Body"}
    D --> E["Wrapped: getOrderStatus → orderId"]
    D --> F["Bare: GetOrderStatusRequest → orderId"]
    E --> G["Both are document/literal"]
    F --> G
~~~

Never confuse the **SOAP Envelope** with an **operation wrapper**. Every SOAP request has an `Envelope` and a `Body`; the word *wrapped* here refers to the XML element **inside** the Body, not the existence of the Envelope.

Example for the same order-status query for `ORD-1001`:

~~~text
SOAP Envelope
└── SOAP Body
    └── getOrderStatus                  ← wrapped: operation name
        └── orderId = ORD-1001
~~~

~~~text
SOAP Envelope
└── SOAP Body
    └── GetOrderStatusRequest          ← bare: business document name
        └── orderId = ORD-1001
~~~

Both designs can serve the same use case, yet **have different payload QNames**; a client sending requests under one design is not automatically compatible with an endpoint expecting the other.

## 3. WSDL Components That Determine Message Shape

To understand the wire format, read the contract in order:

1. **`wsdl:types` / XSD**: declares global XML elements, namespaces, types, and field order.
2. **`wsdl:message`**: defines `wsdl:part` elements for input/output; with standard, highly interoperable document/literal, each SOAP Body has **one part** referencing a **global element** via the `element` attribute.
3. **`wsdl:portType`**: declares operation names and pairs input/output messages (along with any faults).
4. **`wsdl:binding`**: selects SOAP binding, `style="document"`, `use="literal"`, `soapAction`, and related binding declarations.
5. **`wsdl:service` / `wsdl:port`**: binds the binding to a concrete endpoint address.

In particular:

~~~xml
<wsdl:message name="GetOrderStatusInput">
  <wsdl:part name="parameters" element="tns:getOrderStatus"/>
</wsdl:message>
~~~

This snippet says that **the SOAP Body will contain the element `tns:getOrderStatus`** defined in the XSD. You cannot deduce the full Body structure solely from `GetOrderStatusInput` or the operation name in `portType`. Nor should you read `part name="parameters"` as an XML tag `<parameters>`: that is a WSDL model part name, not a wire XML element.

> **Quick-reading rule:** first inspect `wsdl:part/@element` on input/output, then follow it to the global element in the XSD. That is far more reliable than guessing from Java code.

## 4. Designing Document/Literal Wrapped from the Contract

Consider a service returning order status. We choose an operation `getOrderStatus` with `orderId` as input and `status` as the result.

### 4.1. Complete Illustrative WSDL 1.1

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:demo:orders:v1"
    targetNamespace="urn:demo:orders:v1"
    name="OrderStatusWrappedService">

  <wsdl:types>
    <xs:schema targetNamespace="urn:demo:orders:v1"
               elementFormDefault="qualified">
      <xs:element name="getOrderStatus">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>

      <xs:element name="getOrderStatusResponse">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="status" type="xs:string"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>
    </xs:schema>
  </wsdl:types>

  <wsdl:message name="GetOrderStatusInput">
    <wsdl:part name="parameters" element="tns:getOrderStatus"/>
  </wsdl:message>
  <wsdl:message name="GetOrderStatusOutput">
    <wsdl:part name="parameters" element="tns:getOrderStatusResponse"/>
  </wsdl:message>

  <wsdl:portType name="OrderStatusPortType">
    <wsdl:operation name="getOrderStatus">
      <wsdl:input message="tns:GetOrderStatusInput"/>
      <wsdl:output message="tns:GetOrderStatusOutput"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding name="OrderStatusBinding"
                type="tns:OrderStatusPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="getOrderStatus">
      <soap:operation
          soapAction="urn:demo:orders:v1/getOrderStatus"/>
      <wsdl:input>
        <soap:body use="literal"/>
      </wsdl:input>
      <wsdl:output>
        <soap:body use="literal"/>
      </wsdl:output>
    </wsdl:operation>
  </wsdl:binding>

  <wsdl:service name="OrderStatusWrappedService">
    <wsdl:port name="OrderStatusPort"
               binding="tns:OrderStatusBinding">
      <soap:address location="https://api.example.test/soap/orders"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
~~~

This is an **independent contract** illustrating wrapped style. `example.test` is a hypothetical host; running it for real requires implementing a matching endpoint, declaring dependencies, and configuring the runtime. In real systems, the XSD can live in a separate file imported/included with the proper namespace; inline schema here makes it easy to trace the relationship between schema and messages.

What makes up the wrapped convention:

- Operation name is `getOrderStatus`; the input global element is also `getOrderStatus`.
- Output uses the global element `getOrderStatusResponse`.
- Each message has a single part named `parameters`, pointing to the wrapper element via `element`.
- The wrapper has an `xs:complexType` containing an `xs:sequence` of fields; JAX-WS tools can often interpret these fields as parameters.
- The SOAP binding is still **document + literal**; there is no `wrapped` attribute value in `soap:binding`.

Some JAX-WS tools apply additional specific rules before recognizing wrapped style, such as naming conventions, global elements, and complex type structure. Do not assume every WSDL that looks wrapped will be unwrapped identically by every code generator.

### 4.2. Actual SOAP Request and Response

SOAP 1.1 Request:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:getOrderStatus>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:getOrderStatus>
  </soapenv:Body>
</soapenv:Envelope>
~~~

SOAP 1.1 Response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Body>
    <ord:getOrderStatusResponse>
      <ord:status>PROCESSING</ord:status>
    </ord:getOrderStatusResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

The body root QNames are `{urn:demo:orders:v1}getOrderStatus` and `{urn:demo:orders:v1}getOrderStatusResponse`, respectively. The prefix `ord` is only a changeable alias; **namespace URI plus local name** defines the QName.

A JAX-WS client in wrapped mode might be generated as a call resembling:

~~~java
// Illustrative client signature; exact names depend on WSDL + codegen tool.
String status = port.getOrderStatus("ORD-1001");
~~~

However, **the Java signature is not the wire format**. At runtime, it still constructs the `getOrderStatus` / `getOrderStatusResponse` XML per the contract. Under other binding options, tools may retain the wrapper object instead of flattening into a `String` argument.

## 5. Designing Document/Literal Bare from the Contract

Still for the same order-status lookup, this time the XML root is a **request/response document independent** of the Java operation name. This is a useful choice when the contract centers on business messages or is consumed across diverse systems and languages.

### 5.1. Complete Illustrative WSDL 1.1

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:demo:orders:v1"
    targetNamespace="urn:demo:orders:v1"
    name="OrderStatusBareService">

  <wsdl:types>
    <xs:schema targetNamespace="urn:demo:orders:v1"
               elementFormDefault="qualified">
      <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>

      <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="status" type="xs:string"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>
    </xs:schema>
  </wsdl:types>

  <wsdl:message name="GetOrderStatusInput">
    <wsdl:part name="parameters" element="tns:GetOrderStatusRequest"/>
  </wsdl:message>
  <wsdl:message name="GetOrderStatusOutput">
    <wsdl:part name="parameters" element="tns:GetOrderStatusResponse"/>
  </wsdl:message>

  <wsdl:portType name="OrderStatusBarePortType">
    <wsdl:operation name="getOrderStatus">
      <wsdl:input message="tns:GetOrderStatusInput"/>
      <wsdl:output message="tns:GetOrderStatusOutput"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding name="OrderStatusBareBinding"
                type="tns:OrderStatusBarePortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="getOrderStatus">
      <soap:operation
          soapAction="urn:demo:orders:v1/getOrderStatus"/>
      <wsdl:input>
        <soap:body use="literal"/>
      </wsdl:input>
      <wsdl:output>
        <soap:body use="literal"/>
      </wsdl:output>
    </wsdl:operation>
  </wsdl:binding>

  <wsdl:service name="OrderStatusBareService">
    <wsdl:port name="OrderStatusBarePort"
               binding="tns:OrderStatusBareBinding">
      <soap:address location="https://api.example.test/soap/orders"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
~~~

This is an **independent alternative** to the wrapped example, not a recommendation to put both WSDLs into the same service/endpoint. Observe that:

- The operation is still named `getOrderStatus`.
- The input root becomes `GetOrderStatusRequest`; the output root is `GetOrderStatusResponse`.
- `wsdl:message` still has **one part referencing a global element**.
- Binding still states `style="document"` and `use="literal"`.
- `GetOrderStatusRequest` itself still contains an `xs:sequence` and fields; *bare* does **not** mean it cannot use complex types or hold multiple fields.

### 5.2. Actual SOAP Request and Response

Request:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Body>
    <ord:GetOrderStatusRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Body>
    <ord:GetOrderStatusResponse>
      <ord:status>PROCESSING</ord:status>
    </ord:GetOrderStatusResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

With a JAX-WS/CXF client using bare mode, you typically see a signature preserving the request/response objects:

~~~java
// Illustrative signature; does not replace the actual tool-generated SEI.
GetOrderStatusResponse response =
        port.getOrderStatus(new GetOrderStatusRequest("ORD-1001"));
~~~

The constructor taking a `String` above is only illustrative if such a DTO constructor exists; JAXB-generated classes commonly use a no-arg constructor and setters. Matching the generated JAXB model, the call usually looks like:

~~~java
GetOrderStatusRequest request = new GetOrderStatusRequest();
request.setOrderId("ORD-1001");
GetOrderStatusResponse response = port.getOrderStatus(request);
~~~

In a real project, inspect the interface generated by `wsdl2java`/`wsimport`: packages, signatures, and method names depend on the WSDL, customizations, and runtime version.

## 6. Exact Comparison on the Wire

| Feature | Document/literal wrapped | Document/literal bare |
|---|---|---|
| `soap:binding/@style` | `document` | `document` |
| `soap:body/@use` | `literal` | `literal` |
| `wsdl:operation` name in example | `getOrderStatus` | `getOrderStatus` |
| Input global element | `getOrderStatus` | `GetOrderStatusRequest` |
| Output global element | `getOrderStatusResponse` | `GetOrderStatusResponse` |
| Input message part | `element="tns:getOrderStatus"` | `element="tns:GetOrderStatusRequest"` |
| First XML element in SOAP Body | `<ord:getOrderStatus>` | `<ord:GetOrderStatusRequest>` |
| Typical client shape | Java parameters may be *unwrapped* | Request/response DTOs are typically preserved |
| Strength | Friendly operation/method-style interface | Clearly expresses business documents and dedicated schemas |
| Watch out for | Wrapper name tied tightly to operation name; tooling unwrap rules | Generated signatures may feel less "Java method-like" |

**Both are document/literal.** You cannot look at `<soap:binding style="document">` alone to conclude wrapped vs. bare. Nor should you rely on `SOAPAction`: the `SOAPAction` HTTP header indicates action intent in SOAP 1.1 depending on binding, not the root XML element. SOAP 1.2 has a different binding and media type; the WSDL examples here use the **WSDL 1.1 SOAP 1.1 HTTP binding**.

### A Note on "Wrapping" in Bare Style

If a bare request looks like:

~~~xml
<ord:GetOrderStatusRequest>
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:includeHistory>false</ord:includeHistory>
</ord:GetOrderStatusRequest>
~~~

then `GetOrderStatusRequest` is still an element containing multiple child elements. It is simply **not a wrapper established by the operation-wrapped convention**. Do not count XML nesting levels to decide wrapped vs. bare; inspect the relationship among operation, `wsdl:part`, element, and mapping rules.

## 7. Distinguishing Wrapped from Bare Given Only a WSDL

Workflow for inspecting a partner's contract:

1. Open `wsdl:binding` and confirm `style="document"`; open `wsdl:input/wsdl:output` to verify `soap:body use="literal"`.
2. From `wsdl:binding/wsdl:operation`, trace back to `wsdl:portType/wsdl:operation` and check `wsdl:input/@message` and `wsdl:output/@message`.
3. Inside those `wsdl:message` blocks, find the `wsdl:part` placed in the SOAP Body; follow `element="prefix:LocalName"` to the global element in the target namespace.
4. Compare the input element's local name with the operation name and output with `OperationNameResponse`; check whether the wrapper is a complex type structured per your tooling's conventions.
5. Run a test client/SEI generation with the target tool and **inspect the actual wire XML** via request capture/tests; do not rely solely on method parameter count.

**Wrapped is a convention with recognition criteria**, not a distinct normative attribute in WSDL 1.1. A bare service could coincidentally name its global element the same as the operation; classification must consider schema structure and tooling rules, not just a string match.

For strong cross-platform interoperability, document/literal contracts should favor **one body part referencing one global XSD element per input/output**. WSDLs with multiple body parts or complex bindings can behave inconsistently across code generators; test against the relevant WS-I Basic Profile and partner requirements.

## 8. Boundary in Spring Web Services: Payload Root Is the Entry Point

In Spring-WS, `MessageDispatcherServlet` forwards SOAP requests to `MessageDispatcher` and endpoint mappings. When using `@PayloadRoot`, the primary matching key is the **QName of the root element inside the SOAP Body**; the framework does not automatically "unwrap" into method parameters like some JAX-WS clients.

### 8.1. Endpoint for Wrapped

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class WrappedOrderEndpoint {
    private static final String NS = "urn:demo:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "getOrderStatus")
    @ResponsePayload
    public GetOrderStatusResponse handle(
            @RequestPayload GetOrderStatus request) {
        GetOrderStatusResponse response = new GetOrderStatusResponse();
        response.setStatus("PROCESSING");
        return response;
    }
}
~~~

Here `GetOrderStatus` is the JAXB model for the **global element `getOrderStatus`** of the wrapped design; it holds `orderId`. Naming the method `handle` is still valid because dispatch uses the annotation, not `handle`. JAXB model imports and packages depend on code generation.

### 8.2. Endpoint for Bare

~~~java
@Endpoint
public class BareOrderEndpoint {
    private static final String NS = "urn:demo:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderStatusRequest")
    @ResponsePayload
    public GetOrderStatusResponse handle(
            @RequestPayload GetOrderStatusRequest request) {
        GetOrderStatusResponse response = new GetOrderStatusResponse();
        response.setStatus("PROCESSING");
        return response;
    }
}
~~~

The dispatch difference lies in `localPart`, while the XML → JAXB → business service → JAXB → XML pipeline is similar. The example assumes the JAXB class has `@XmlRootElement` or is resolved by an adapter; some generated code uses `JAXBElement` and needs matching signatures/adapters. **Do not paste both examples into one application and claim they share the same contract**: they illustrate two independent wire-contract options.

On the Spring-WS client side, `WebServiceTemplate` sends a **payload object** via marshalling:

~~~java
// Template is already configured with JAXB marshaller/unmarshaller and transport.
GetOrderStatusRequest req = new GetOrderStatusRequest();
req.setOrderId("ORD-1001");

GetOrderStatusResponse res = (GetOrderStatusResponse)
        template.marshalSendAndReceive(
                "https://api.example.test/soap/orders", req);
~~~

This client snippet matches **bare**. For wrapped, the payload needs to be the wrapper model `GetOrderStatus` corresponding to `getOrderStatus`; changing the client object without matching the wire contract causes QName or schema mismatches. If JAXB generates `ObjectFactory` and `JAXBElement`, pass the proper JAXB root object to the marshaller.

### Do You Need CXF/JAX-WS When Using Spring-WS?

Not required. Spring-WS has its own dispatcher, endpoint adapters, `WebServiceTemplate`, JAXB integration, validation, and SOAP fault resolvers. JAX-WS is a service/port programming API; Apache CXF is a runtime implementing JAX-WS alongside WSDL-first tooling. A CXF/JAX-WS client **can still call** a Spring-WS server when both sides agree on the WSDL, SOAP messages, transport, and security policies. This is how contract-first enables multi-stack integration.

## 9. Java Binding in JAX-WS/CXF: What Does Wrapped/Bare Affect?

JAX-WS interfaces expose a parameter style concept:

~~~java
import jakarta.jws.WebService;
import jakarta.jws.soap.SOAPBinding;

// Separate annotation examples illustrating code-first options.
// Not guaranteed to generate WSDLs identical to the two contracts above.
@WebService(targetNamespace = "urn:demo:orders:v1")
@SOAPBinding(parameterStyle = SOAPBinding.ParameterStyle.WRAPPED)
public interface WrappedOrdersPort {
    String getOrderStatus(String orderId);
}
~~~

~~~java
@WebService(targetNamespace = "urn:demo:orders:v1")
@SOAPBinding(parameterStyle = SOAPBinding.ParameterStyle.BARE)
public interface BareOrdersPort {
    GetOrderStatusResponse getOrderStatus(GetOrderStatusRequest request);
}
~~~

This is a **conceptual illustration**: real code-first requires `@WebMethod`, `@WebParam`, `@WebResult`, and potentially `@RequestWrapper`/`@ResponseWrapper` with data binding to control exact QNames and schemas. Do not treat the two interfaces above as specifications in place of an official WSDL.

In a **WSDL-first** project, the cleaner flow is:

~~~text
Agreed canonical WSDL/XSD
       ↓
CXF wsdl2java / compatible JAX-WS tooling
       ↓
Service Endpoint Interface (SEI) + JAXB models + client proxy
       ↓
Server implementation / client implementation
       ↓
Verify actual SOAP against original contract
~~~

When the tool detects wrapped mode, Java signatures **may** flatten wrapper fields into parameters; in bare mode, signatures usually take a single request/response object. Yet code generation varies with tooling, binding options, element names, return types, and JAXB/JAX-WS versions. Pay special attention to the `javax.*` vs. `jakarta.*` package ecosystems: pick dependencies and CXF/runtime from the same generation, never mixing across eras.

## 10. Schema Design: What Breaks Easily?

In contract-first SOAP, stability depends not only on wrapped vs. bare, but also on XSD constraints.

### 10.1. Namespaces, QNames, and Ordering

These two elements are **not equivalent**, even though both write `getOrderStatus`:

~~~xml
<a:getOrderStatus xmlns:a="urn:demo:orders:v1"/>
<b:getOrderStatus xmlns:b="urn:demo:orders:v2"/>
~~~

Likewise, changing `elementFormDefault="qualified"` can change the namespace of child elements in the payload. With `xs:sequence`, field order matters for validation; XML with all required fields in the wrong order can still be rejected.

### 10.2. Optionality and Null Values

The following declarations express different things:

~~~xml
<xs:element name="note" type="xs:string" minOccurs="0"/>
<xs:element name="comment" type="xs:string" nillable="true"/>
~~~

- `minOccurs="0"` allows **omitting the element completely**.
- `nillable="true"` allows the element to carry `xsi:nil="true"` when schema rules are met.
- An empty element `<note/>` is a distinct XML case from both **absent** and **nil**.

Changing these constraints can affect both JAXB-generated models and .NET clients. Before adding optional fields, verify contract versioning, existing client tolerance, and actual schema validation rather than assuming "adding a field is compatible."

### 10.3. Naming Conventions

- Wrapped typically ties the request root to the **operation name**. Renaming the operation can force renaming the wrapper QName, causing a breaking change.
- Bare keeps the **business document** name stable independently of method/operation names, though renaming a global element is still a breaking change.
- Do not name elements `Request`/`Response` and assume you have bare style: check message parts + schema + tooling rules.

## 11. SOAP Faults, Interceptors, and Security Do Not Disappear When Switching Styles

A **SOAP Fault** is a SOAP-level error message. WSDL can declare faults using `wsdl:fault`, corresponding error messages/elements, and fault bindings. Whether the contract uses wrapped or bare, errors need an agreed, stable fault structure; never return Java stack traces as a public interface.

In Spring-WS:

- `PayloadValidatingInterceptor` validates request/response payloads against XSD; successful JAXB unmarshalling **does not replace** full schema validation.
- `EndpointInterceptor` supports cross-cutting concerns; `SoapFaultMappingExceptionResolver` or custom resolvers map exceptions to SOAP Faults.
- Spring-WS Security integrates WSS4J to handle XML signatures, timestamps, and tokens according to configuration.

In Apache CXF, interceptors, WSS4J, and policy enforcement are **runtime** responsibilities rather than being auto-generated from JAX-WS `@SOAPBinding` annotations.

A practical caveat: **switching wrapped → bare changes the signed content** if a signature covers the SOAP Body, because the root element name and XML bytes change. TLS protects the transport channel, but does not replace message-level signatures required by WS-Security. In enterprise integrations, test QNames, canonicalization, signature references, certificates, timestamps, truststores, and policies alongside business logic.

## 12. When to Choose Wrapped vs. When to Choose Bare?

| Real-World Context | Lean Toward | Reason |
|---|---|---|
| New SOAP design, many small operations, Java/.NET clients wanting method-like interfaces | **Wrapped** | Operation wrapper convention supports friendly parameter mapping |
| Contract treats business XML documents as the integration unit with independently managed schemas | **Bare** | Payloads are messages/documents with explicit business names |
| Partner already provided WSDL/XSD and clients are running in production | **Follow existing contract** | Switching wrapped/bare changes payload QNames, breaking compatibility |
| Using Spring-WS contract-first with payload-based endpoint mapping | **Either is viable** | `@PayloadRoot` maps cleanly to the XML root of either choice |
| Using CXF/JAX-WS and wanting smooth code generation | **Test tooling against real WSDL** | Ergonomics depend on wrapped-detection rules and binding tools |
| Contract has complex WS-SecurityPolicy, faults, and headers | **Choose per contract/policy** | Wrapped/bare alone does not solve security or operational needs |

There is no rule that "wrapped is always better than bare" or vice versa. In enterprise integration, **the contract already agreed upon by all parties** is usually the biggest constraint. For greenfield designs, weigh XML schema stability, WSDL client generation needs, operation naming, and versioning strategy.

### Decision Scenario

A payment system receives `<pay:PaymentStatusRequest>` from a bank in namespace `urn:bank:payments:v3`. Your Java method is named `getStatus`. Because the operation and global element names differ, **do not unilaterally change the SOAP Body to `<pay:getStatus>`** just to "look wrapped." Design the Spring-WS endpoint around root `PaymentStatusRequest` and generate clients matching the bank's WSDL.

## 13. Pre-Handoff Verification Checklist

1. **Contract check:** lock WSDL/XSD versions; verify namespaces, global elements, input/output parts, bindings, and endpoints.
2. **XML request/response check:** capture real SOAP messages for both success and fault cases; verify the first child of Body matches the QName declared by `wsdl:part/@element`.
3. **Schema check:** validate required fields, `minOccurs`, `nillable`, `xs:sequence` order, and data limits.
4. **Code-generation check:** generate an independent client (CXF/JAX-WS or .NET) and compare wire formats, not just Java signatures.
5. **Binding check:** verify SOAP 1.1/1.2 matches contract, HTTP `Content-Type`, `SOAPAction` if required, endpoint URI, and reverse proxy behavior.
6. **Fault check:** verify SOAP Fault codes, reasons/details, modeled faults, and HTTP status behavior against the partner profile.
7. **Security check:** verify HTTPS, WS-Security headers, signature/encryption, certificates, clock skew/timestamps, replay protection, and XML parser hardening to mitigate XXE.
8. **Upgrade compatibility check:** compare published WSDL and sample XML before/after upgrading runtime, JAXB, CXF, or Spring-WS.

In particular, when switching wrapped ↔ bare on a live service, treat it as a **breaking contract change**. A safe path is usually to publish a new operation/namespace/endpoint version, maintain support for legacy clients per agreement, and execute a tested migration.

## 14. Practice Exercises with Suggested Answers

### Exercise 1. Identifying the Wire Contract

Given this WSDL snippet:

~~~xml
<wsdl:operation name="submitInvoice">
  <wsdl:input message="tns:SubmitInvoiceMessage"/>
</wsdl:operation>

<wsdl:message name="SubmitInvoiceMessage">
  <wsdl:part name="parameters" element="tns:InvoiceSubmission"/>
</wsdl:message>
~~~

Assume the SOAP binding is document/literal and `InvoiceSubmission` is a valid global element. Question: must the SOAP Body request contain `<tns:submitInvoice>`?

**Hint:** No. The part points to `tns:InvoiceSubmission`; that is the payload root to check in the XSD. The operation name `submitInvoice` does not automatically wrap an extra element on the wire.

### Exercise 2. Impact Analysis

The server team renames the global element from `getOrderStatus` to `GetOrderStatusRequest`, while keeping `wsdl:operation name="getOrderStatus"` and `soapAction` unchanged. Will existing clients definitely continue working?

**Hint:** No. The QName of the element in the SOAP Body changed. Endpoint mappings, JAXB, generated proxies, and SOAP signatures can all be affected.

### Exercise 3. Choosing the Model and Endpoint

You receive a partner WSDL whose input root is `{urn:partner:inventory:v2}InventoryLookup`. Write `@PayloadRoot` for Spring-WS:

~~~java
@PayloadRoot(
    namespace = "urn:partner:inventory:v2",
    localPart = "InventoryLookup")
@ResponsePayload
public InventoryLookupResponse lookup(
        @RequestPayload InventoryLookup request) {
    // Call business service and build XML response matching XSD.
    return ...;
}
~~~

**Hint:** The Java method name `lookup` does not need to match the local part. JAXB class names, imports, and adapters must match the models generated from the schema.

### Exercise 4. Self-Explanation

Why do both illustrative WSDLs in this lesson specify `soap:binding style="document"` and `soap:body use="literal"`, yet produce different SOAP Bodies?

**Answer:** Because `style`/`use` describe the SOAP binding style and literal XML serialization; the XML root is determined by the **global element referenced by the message part**. Wrapped/bare are element-organization and operation-mapping conventions, not different `style`/`use` attribute values.

---

**Key takeaway:** When designing contract-first SOAP in Spring Web Services, start from **XSD global element → WSDL message part → SOAP Body QName → endpoint mapping**, and only then look at Java methods, JAXB models, and SOAP clients. Document/literal wrapped and bare can both be right; the right choice is the one expressed consistently in the contract, produced/parsed accurately by clients, and verified against interoperability tests and enterprise security policies.

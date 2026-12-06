# Document/Literal, RPC, and the Meaning of Binding Styles in WSDL

In **contract-first** SOAP service development, WSDL is the contract describing how systems invoke a service and exchange data. Two services may both use SOAP and both accept an order ID, yet require **different SOAP Body structures** due to the WSDL's binding style. One sends an XML document representing a business request; the other sends an operation call with parameters. If a client knows only the operation name and ignores the binding, the message may be syntactically valid XML and still be rejected by the server.

This lesson belongs to the **SOAP Protocol** chapter, within the scope of **SPRING_WEB_SERVICES**: XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients with Spring Web Services (Spring-WS), SOAP Fault handling, interceptors, XML security/WS-Security, digital certificates, and interoperability testing for enterprise integration. Examples use **WSDL 1.1 and SOAP 1.1** unless explicitly stated otherwise; SOAP 1.2 and WSDL 2.0 have their own binding rules.

## 1. WSDL Separates the Abstract Contract from the SOAP Transport Representation

A WSDL 1.1 document typically consists of the following components:

| Component | Question Answered | Role in Contract-First Design |
| --- | --- | --- |
| `wsdl:types` | What structures and types does the data have? | Embeds or imports XSDs, defining business types and elements |
| `wsdl:message` | Which `part`s make up a logical message? | Links message parts to an `xs:element` or `xs:type` |
| `wsdl:portType` | What operations does the service have, and what are their inputs/outputs? | Abstract interface, without specifying SOAP packaging |
| `wsdl:binding` | How are operations represented and transmitted? | Selects the SOAP binding, `style`, `use`, action, headers, and body |
| `wsdl:service` / `wsdl:port` | At what address and via which binding is the service called? | Ties a binding to a concrete endpoint via `soap:address` |

```mermaid
flowchart TD
    X["XSD: types and elements"] --> M["WSDL message: part"]
    M --> P["WSDL portType: operation"]
    P --> B["WSDL binding: SOAP style/use"]
    B --> S["WSDL service/port: address"]
    B --> W["SOAP Envelope / Body on the wire"]
```

For instance, `portType` has an operation `GetInvoice` accepting message `GetInvoiceInput`. That piece of information alone is **not enough to conclude** whether the SOAP Body must be `<GetInvoice>` or must contain `<invoiceId>` parameter elements. You must inspect `wsdl:message`, `wsdl:binding`, `soap:binding`, and `soap:body`.

In WSDL 1.1, the namespace for the SOAP 1.1 binding extension is:

```xml
xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
```

That namespace is for **declaring bindings inside WSDL**, distinct from the SOAP 1.1 Envelope namespace on the wire (`http://schemas.xmlsoap.org/soap/envelope/`). Do not confuse `wsdl:binding` with dependency injection configuration or Java data binding.

## 2. Two Independent Axes: `style` and `use`

To read common names such as **document/literal** or **rpc/literal**, understand that they combine **two separate choices**.

### 2.1. `soap:binding style="document|rpc"`

`style` governs how the SOAP Body content is structured:

- **`document`:** The SOAP Body carries one or more elements representing an XML document/message. In WS-I-interoperable practice, the message part sent in the Body is referenced via a global XSD element; the root element name is determined by the data contract.
- **`rpc`:** The SOAP Body represents an operation call; it has a wrapper element named after the operation containing parameter elements corresponding to `wsdl:message/wsdl:part`. The wrapper structure follows SOAP/WSDL RPC rules.

Example SOAP 1.1 binding declaring document style:

```xml
<soap:binding xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              style="document"
              transport="http://schemas.xmlsoap.org/soap/http"/>
```

The `transport` attribute here selects SOAP over HTTP; it **does not specify document or RPC**. Under WSDL 1.1, `style` on `soap:binding` defaults to `document` when omitted, though declaring it explicitly improves readability and prevents mistakes. `soap:operation` can declare its own `style` to override the shared style per operation.

### 2.2. `soap:body use="literal|encoded"`

`use` specifies how `message part`s are represented on the wire:

- **`literal`:** Content is represented directly according to the corresponding schema/definition in WSDL/XSD and SOAP binding rules; SOAP Encoding rules are not applied to that data.
- **`encoded`:** Applies encoding rules specified by `encodingStyle`, typically legacy SOAP Encoding, using representations such as multi-reference types and encoded arrays.

Example:

```xml
<soap:body xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
           use="literal"/>
```

**`literal` does not mean raw plain text.** The payload is still XML with namespaces, data types, and structure. Similarly, **`document` does not mean SOAP 1.2**: SOAP version, HTTP transport, `style`, and `use` are independent dimensions.

| Combination | Typical Structure | Usage Standing |
| --- | --- | --- |
| **Document/literal** | Body contains an XML element describing a business message | Preferred choice for contract-first SOAP and strong interoperability |
| **RPC/literal** | Body has an operation wrapper and parameters in literal form | Valid in SOAP/WSDL 1.1, usable when required by a contract |
| **RPC/encoded** | RPC wrapper combined with SOAP Encoding | Found in legacy systems; non-compliant with WS-I Basic Profile, prone to tooling divergence |
| **Document/encoded** | Document-style message using encoding | Describable in WSDL 1.1 yet non-compliant with WS-I Basic Profile; rarely chosen for new contracts |

**WS-I Basic Profile** supports interoperability for document/literal and rpc/literal configurations with additional constraints. Thus, claiming "RPC is always non-standard" is inaccurate; the real task is understanding and implementing the chosen contract correctly. Most modern enterprise SOAP contracts pick document/literal because it places the entire payload cleanly under XSD and makes business message testing straightforward.

## 3. Document/Literal: The XML Message Is Defined by XSD

Suppose an invoicing service has a `GetInvoice` operation. The XSD defines two global elements `GetInvoice` and `GetInvoiceResponse` with ordered fields:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/invoice/v1"
           xmlns:tns="https://example.org/invoice/v1"
           elementFormDefault="qualified">
    <xs:element name="GetInvoice">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="invoiceId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetInvoiceResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="total" type="xs:decimal"/>
                <xs:element name="currency" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

### 3.1. Complete Document/Literal WSDL 1.1

The illustrative WSDL below embeds the XSD inside `wsdl:types`. In real projects, the schema may live in a separate `.xsd` file imported into the WSDL:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/invoice/v1"
    targetNamespace="https://example.org/invoice/v1"
    name="InvoiceService">

    <wsdl:types>
        <xs:schema targetNamespace="https://example.org/invoice/v1"
                   elementFormDefault="qualified">
            <xs:element name="GetInvoice">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="invoiceId" type="xs:string"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>
            <xs:element name="GetInvoiceResponse">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="total" type="xs:decimal"/>
                        <xs:element name="currency" type="xs:string"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetInvoiceInput">
        <wsdl:part name="parameters" element="tns:GetInvoice"/>
    </wsdl:message>
    <wsdl:message name="GetInvoiceOutput">
        <wsdl:part name="parameters" element="tns:GetInvoiceResponse"/>
    </wsdl:message>

    <wsdl:portType name="InvoicePortType">
        <wsdl:operation name="GetInvoice">
            <wsdl:input message="tns:GetInvoiceInput"/>
            <wsdl:output message="tns:GetInvoiceOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="InvoiceSoap11Binding" type="tns:InvoicePortType">
        <soap:binding style="document"
                      transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetInvoice">
            <soap:operation
                soapAction="https://example.org/invoice/v1/GetInvoice"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="InvoiceService">
        <wsdl:port name="InvoicePort" binding="tns:InvoiceSoap11Binding">
            <soap:address location="https://api.example.org/soap/invoices"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

Identify four key points:

1. `wsdl:message/wsdl:part` uses **`element="tns:GetInvoice"`** and **`element="tns:GetInvoiceResponse"`**, pointing to global elements in the XSD.
2. `soap:binding` sets **`style="document"`**.
3. Both input and output use **`soap:body use="literal"`**.
4. The SOAP Body does not synthesize an extra RPC wrapper from the operation name; the payload root element is the element referenced by the message part.

SOAP 1.1 request matching the WSDL:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:i="https://example.org/invoice/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <i:GetInvoice>
            <i:invoiceId>INV-100</i:invoiceId>
        </i:GetInvoice>
    </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:i="https://example.org/invoice/v1">
    <soapenv:Body>
        <i:GetInvoiceResponse>
            <i:total>125000.00</i:total>
            <i:currency>VND</i:currency>
        </i:GetInvoiceResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

The payload can be validated directly against the `tns:GetInvoice` element in the XSD. `xs:sequence` rules still enforce field order; `style="document"` does not weaken XSD constraints.

### 3.2. Document/Literal **Wrapped** and **Bare**

These two terms describe **structural conventions**, not a third value for the `style` attribute. Both use `style="document"` and `use="literal"`.

**Document/literal wrapped** typically uses a global element matching the operation name (`GetInvoice`) containing the request fields, along with a response element following the pattern `GetInvoiceResponse`. The wrapper element *is explicitly declared in XSD*; WSDL input/output typically has a single `wsdl:part` referencing that element. Code-generation tools can leverage the wrapper convention to generate convenient method signatures, though exact recognition criteria vary across frameworks.

**Document/literal bare** also uses a global business element, yet it does not have to share the WSDL operation name. For example, an abstract operation named `RetrieveInvoice` might have the request body:

```xml
<i:InvoiceQuery xmlns:i="https://example.org/invoice/v1">
    <i:invoiceId>INV-100</i:invoiceId>
</i:InvoiceQuery>
```

In that case, `wsdl:part element="tns:InvoiceQuery"` and the XSD must declare `InvoiceQuery` accordingly. Even though the WSDL operation is `RetrieveInvoice`, the SOAP Body starts with `InvoiceQuery`. Check Spring-WS routing configuration against the payload QName rather than guessing QNames from operation names.

| Comparison Point | Document/Literal Wrapped | Document/Literal Bare |
| --- | --- | --- |
| `soap:binding style` | `document` | `document` |
| `soap:body use` | `literal` | `literal` |
| Root element inside Body | Global element following operation-naming convention | Global business element specified by XSD/WSDL |
| Relationship to operation | Request name usually matches operation name | Does not have to match |
| Implementation implication | Friendly to wrapper-based code generation | Emphasizes a document/message independent of operation names |

In broadly interoperable document/literal practice, define payloads using **one explicit global element** and keep XSD as the source of truth. Splitting into wrapped or bare **does not alter** `literal` semantics or SOAP Fault semantics.

## 4. RPC/Literal: A Wrapper Representing an Operation Call

Consider a `GetPrice` operation with parameter `sku` and result `amount`. In RPC/literal, `wsdl:message` typically declares `part`s using **`type`** instead of referencing a global XSD root element:

```xml
<wsdl:message xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:xs="http://www.w3.org/2001/XMLSchema"
              name="GetPriceInput">
    <wsdl:part name="sku" type="xs:string"/>
</wsdl:message>
```

### 4.1. Complete RPC/Literal WSDL 1.1

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/pricing/v1"
    targetNamespace="https://example.org/pricing/v1"
    name="PricingService">

    <wsdl:message name="GetPriceInput">
        <wsdl:part name="sku" type="xs:string"/>
    </wsdl:message>
    <wsdl:message name="GetPriceOutput">
        <wsdl:part name="amount" type="xs:decimal"/>
    </wsdl:message>

    <wsdl:portType name="PricingPortType">
        <wsdl:operation name="GetPrice">
            <wsdl:input message="tns:GetPriceInput"/>
            <wsdl:output message="tns:GetPriceOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="PricingSoap11Binding" type="tns:PricingPortType">
        <soap:binding style="rpc"
                      transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetPrice">
            <soap:operation
                soapAction="https://example.org/pricing/v1/GetPrice"/>
            <wsdl:input>
                <soap:body use="literal"
                           namespace="https://example.org/pricing/v1"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"
                           namespace="https://example.org/pricing/v1"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="PricingService">
        <wsdl:port name="PricingPort" binding="tns:PricingSoap11Binding">
            <soap:address location="https://api.example.org/soap/prices"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

Message on the wire:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:p="https://example.org/pricing/v1">
    <soapenv:Body>
        <p:GetPrice>
            <sku>BOOK-001</sku>
        </p:GetPrice>
    </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:p="https://example.org/pricing/v1">
    <soapenv:Body>
        <p:GetPriceResponse>
            <amount>199.50</amount>
        </p:GetPriceResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

Under the WSDL/SOAP 1.1 RPC rules illustrated here:

- `GetPrice` and `GetPriceResponse` are **RPC call/response wrappers** directly under SOAP Body, taking their namespace from the binding.
- `sku` and `amount` are **parameter accessors** named after `wsdl:part`; the example uses unqualified names for accessors as is standard in RPC/literal.
- The `sku` and `amount` values have types `xs:string` and `xs:decimal`, and because `use="literal"`, they are **not encoded with SOAP Encoding**.
- The RPC wrapper is synthesized by SOAP binding rules; it **does not automatically correspond** to a global `xs:element name="GetPrice"` in XSD.

That last point explains why an RPC/literal SOAP Body can *look* similar to document/literal wrapped while WSDL interprets them via different rules. You cannot determine the binding style merely by looking at a payload containing a `GetPrice` tag.

### 4.2. RPC/Literal Differs from RPC/Encoded

RPC is the **call organization style**; encoded is the **data representation rule**. In RPC/encoded, `soap:body` typically has `use="encoded"` and `encodingStyle` pointing to SOAP Encoding, for example:

```xml
<soap:body xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
           use="encoded"
           namespace="https://example.org/pricing/v1"
           encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"/>
```

In that setup, clients may need to support SOAP Encoding, encoded array types, or multi-reference nodes depending on the contract. This legacy category frequently causes interoperability issues across SOAP libraries. Merely changing `use="encoded"` to `literal` in the WSDL **is not enough to migrate a service**: you must review the data model, message parts, wire format, and processing code on both sides.

## 5. Why Does Binding Style Directly Affect Client and Server?

### 5.1. Comparing Payload Shapes Under Both Bindings

A **document/literal** example has a global XSD element representing the invoice request:

```xml
<i:GetInvoice xmlns:i="https://example.org/invoice/v1">
    <i:invoiceId>INV-100</i:invoiceId>
</i:GetInvoice>
```

An **RPC/literal** example has an operation wrapper and parameter accessor:

```xml
<p:GetPrice xmlns:p="https://example.org/pricing/v1">
    <sku>BOOK-001</sku>
</p:GetPrice>
```

Both contain a wrapper and child element, yet the origin and meaning of the wrapper differ:

| Aspect | Document/Literal | RPC/Literal |
| --- | --- | --- |
| Root element under Body | Global XSD element referenced by `wsdl:part element=...` | Operation wrapper per RPC binding rules |
| Common `wsdl:part` | References a global `element` | References a parameter `type` |
| How payload is validated | Validated directly against the global XSD element | Requires accounting for wrapper rules and part/type definitions; no default global XSD element for the wrapper |
| JAXB / code generation | Straightforward generation of request/response classes from XSD | Requires tooling/mapping that understands RPC bindings and parameter parts |
| Renaming a WSDL operation | Does not necessarily change the business element QName in bare style | Can rename the RPC call wrapper and alter the wire format |
| Choice for new contracts | Generally preferred | Considered when conforming to an existing RPC contract |

**Do not impose** one binding's rules onto the other. Specifically, seeing a tag matching the operation name inside the SOAP Body **does not prove** it is RPC: document/literal wrapped frequently has the same shape.

### 5.2. Spring-WS Routes by XML Payload

Spring Web Services centers on XML messages and XSD contracts. For the document/literal example, an illustrative endpoint is:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class InvoiceEndpoint {
    private static final String NAMESPACE =
            "https://example.org/invoice/v1";

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetInvoice")
    @ResponsePayload
    public GetInvoiceResponse getInvoice(
            @RequestPayload GetInvoice request) {

        GetInvoiceResponse response = new GetInvoiceResponse();
        response.setTotal(new java.math.BigDecimal("125000.00"));
        response.setCurrency("VND");
        return response;
    }
}
```

`GetInvoice` and `GetInvoiceResponse` are **illustrative class names**; actual generated classes depend on XSD, JAXB version, and code-generation options. The example assumes Spring-WS has compatible marshaller/unmarshaller beans configured. `@PayloadRoot` matches the **QName of the payload root element**, without directly reading `wsdl:portType/wsdl:operation` names.

Consequences:

- With **document/literal wrapped**, the root element usually shares the operation name, making it easy to confuse the two concepts.
- With **document/literal bare**, the operation might be named `RetrieveInvoice`, yet `@PayloadRoot` needs `localPart="InvoiceQuery"` if that is the actual payload.
- With **RPC/literal**, the payload root element is the RPC wrapper; while XML routing can see that wrapper, generating JAXB solely from global XSD elements may not fully represent RPC `message part`s. Check whether your client/endpoint tooling supports the received binding style.

Spring-WS does not turn an RPC WSDL into a document/literal contract simply by annotating `@Endpoint`. When integrating with existing RPC/literal or RPC/encoded services, test WSDL/code-generation compatibility on your SOAP stack; an adapter or another client tool supporting that binding may be needed.

### 5.3. SOAP Clients Must Send the Exact Wire Format

In Spring-WS, `WebServiceTemplate` can marshal a JAXB object into a SOAP payload per the configured model:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class InvoiceClient {
    private final WebServiceTemplate template;

    public InvoiceClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetInvoiceResponse load(String invoiceId) {
        GetInvoice request = new GetInvoice();
        request.setInvoiceId(invoiceId);

        return (GetInvoiceResponse) template.marshalSendAndReceive(
            "https://api.example.org/soap/invoices",
            request,
            new SoapActionCallback(
                "https://example.org/invoice/v1/GetInvoice"));
    }
}
```

This snippet assumes `WebServiceTemplate` is configured with a `Jaxb2Marshaller` matching the JAXB classes. `SoapActionCallback` supplies the `SOAPAction` required by the illustrative SOAP 1.1 HTTP contract, yet **`SOAPAction` does not determine** `style` or `use`. A client sending the right `SOAPAction` with the wrong root element or wrong namespace will still fail.

Do not convert XML content into a JSON string, manually construct RPC wrappers, or alter prefixes/namespaces merely because a WSDL operation name matches a Java method name.

### 5.4. XSD Validation, Interceptors, and SOAP Faults

In Spring-WS, interceptors such as `PayloadValidatingInterceptor` can validate payloads against XSD. For document/literal with global elements, validating the Body content directly is straightforward. For RPC/literal, the RPC wrapper may not be defined as a global element in XSD; thus, binding-aware validation is required rather than blindly feeding the wrapper through a document/literal schema.

When errors occur:

1. XML may be **well-formed** yet fail QName or schema matching.
2. The marshaller/unmarshaller may fail because JAXB classes do not match the contract version.
3. The endpoint may reject structurally valid data that violates business rules.
4. Spring-WS may emit a SOAP Fault per configured interceptors and exception resolvers.

For SOAP 1.1, distinguish **Client** faults (problem with sender message, depending on case) from **Server** faults (processing-side error); SOAP 1.2 uses **Sender** and **Receiver**. You cannot deduce exact Fault codes solely from `style/use` because error mapping also depends on endpoints and frameworks.

### 5.5. WS-Security Does Not Depend on Document vs. RPC

XML Signatures, message encryption, certificates, and WS-Security policies can apply to SOAP messages across different binding styles. However, the position of signed elements and their actual QNames matter during processing:

- Identify the exact SOAP Envelope, Header, Body, and elements needing security verification.
- Never alter element ordering or signed content during a "style conversion."
- Verify signatures, trust chains/certificates, and WS-Security rules **separately** from XSD validation.

A message with a valid signature is not guaranteed to match document/literal or RPC/literal; conversely, matching WSDL does not guarantee valid signatures or certificates.

## 6. Reading WSDL Systematically Before Integration

When receiving a WSDL from a partner, inspect it in this order:

1. **WSDL version and SOAP version.** Check the `wsdl:definitions` namespace, SOAP binding extension (`soap`/`soap12`), Envelope, and HTTP `Content-Type`.
2. **Locate the actual service, port, and binding.** One WSDL can publish multiple bindings or endpoints for the same `portType`.
3. **Read `soap:binding style` and check for overrides on `soap:operation`.** Do not look only at the operation name.
4. **Read `soap:body use` on both input and output.** Note `parts`, `namespace`, and `encodingStyle` if present.
5. **Trace `wsdl:message/wsdl:part`.** Check whether `element` or `type` is used and which schema element/type is referenced.
6. **Inspect XSD and WSDL imports.** Determine namespaces, element order, occurrence constraints, nullability, data types, and schema version.
7. **Check SOAPAction, headers, and fault bindings.** These can constrain calls even when the SOAP Body is valid.
8. **Generate or configure a compatible client**, send real requests to a test environment, and compare wire XML against the contract.

> Quick reading tip: find `soap:binding style`, then `soap:body use`, then trace `wsdl:part` back to `xs:element`/`xs:type`. Those three checks explain most differences between document/literal and RPC/literal.

### Interoperability Test Checklist

| Test Case | Expectation |
| --- | --- |
| Document/literal request matching global XSD element | Client/server match the payload QName and pass validation |
| Document payload with matching root name yet wrong namespace URI | Caught as contract mismatch or fails routing |
| Sending `<GetInvoice>` when bare WSDL expects `<InvoiceQuery>` | Wrong root element is detected |
| RPC/literal with operation wrapper and valid parameter parts | Server processes parameter values properly |
| RPC/literal missing a required parameter or wrong type | Contract-aligned validation/mapping error occurs |
| Sending RPC/encoded XML to an RPC/literal endpoint | Undeclared encoding style is rejected |
| Response matching binding yet violating XSD element order | Schema validation catches ordering violations if XSD enforces sequence |
| Client sends SOAP 1.2 Envelope with SOAP 1.1 binding | Protocol version mismatch is detected |
| SOAPAction differs from contract/system requirement | Observe server/gateway enforcement |
| SOAP Fault on invalid request or processing failure | Client decodes Fault code and description per protocol |
| Payload with WS-Security signature | Signature/certificate verified on real wire message |
| Regenerate client after WSDL/XSD updates | Verify wire format and version compatibility |

For testing Spring-WS, use `MockWebServiceClient` for endpoints, `MockWebServiceServer` for `WebServiceTemplate`, and contract tests using the published XSD/WSDL. If integrating with a legacy RPC service, run a real end-to-end test between both stacks rather than relying solely on Java classes compiling cleanly.

## 7. Common Misconceptions and How to Fix Them

**Misconception 1: "If there is a tag named after the operation in the SOAP Body, it must be RPC."** False. Document/literal wrapped also commonly uses an XSD element named after the operation. Check `soap:binding style` and `wsdl:part` to confirm.

**Misconception 2: "`literal` means no XSD is needed."** On the contrary, literal messages are constrained by element/type definitions, even though runtime validation must be explicitly enabled.

**Misconception 3: "`wsdl:portType` is enough to construct a request."** `portType` is only the logical interface; you must read the binding, message parts, XSD, and SOAP rules to produce valid wire XML.

**Misconception 4: "RPC/literal is the same as RPC/encoded."** No. Both use an RPC wrapper, yet they differ in `use` and data encoding; switching between them can break contracts and payloads.

**Misconception 5: "Renaming a Java method automatically changes the SOAP operation."** You cannot assume that in contract-first Spring-WS. Routing depends on payload QName, while the operation name comes from WSDL; those two names can differ in document/literal bare.

**Misconception 6: "Sending the right SOAPAction is all that matters."** SOAPAction is only one binding/HTTP hint; Body, namespaces, headers, data types, and security policies must all still match.

**Misconception 7: "If the XML parses cleanly, it matches the WSDL."** A well-formed message can still violate schemas, wrappers, namespaces, SOAP versions, or security policies.

## 8. Contract Reading Exercises

### Exercise 1: Identify the Binding Style

Given the WSDL snippet:

```xml
<soap:binding xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              style="rpc"
              transport="http://schemas.xmlsoap.org/soap/http"/>
<!-- Inside wsdl:input: -->
<soap:body xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
           use="literal"
           namespace="https://example.org/catalog/v1"/>
```

**Answer:** RPC/literal. Operation wrapper follows the RPC binding; parameters use literal representation. It must not be called RPC/encoded because `use` is not `encoded`.

### Exercise 2: Distinguish Operation Name from Payload

A WSDL defines `wsdl:operation name="LookupCustomer"`, an input message with one part `element="tns:CustomerLookupRequest"`, and a binding with `style="document"` and `use="literal"`. Which element must the SOAP Body start with?

**Answer:** `tns:CustomerLookupRequest` per XSD, not automatically `tns:LookupCustomer`. This is likely document/literal bare.

### Exercise 3: Spot Insufficient Evidence

A request has the form:

```xml
<m:SubmitOrder xmlns:m="https://example.org/order/v1">
    <m:orderId>ORD-100</m:orderId>
</m:SubmitOrder>
```

Can you conclude this is RPC/literal from this snippet alone?

**Answer:** No. It could be document/literal wrapped if `SubmitOrder` is a global XSD element, or an RPC representation under specific rules. You need the WSDL binding and message parts, as well as checking the namespaces of parameter accessors.

### Exercise 4: Migrating Away from RPC/Encoded

A partner asks to change `use="encoded"` to `use="literal"` to run on a literal-only client. Can you simply edit that one WSDL attribute and deploy?

**Answer:** No. You must analyze request/response structures, message parts, array and reference types, marshalling/unmarshalling logic, and run end-to-end tests. The new attribute must reflect a wire format the server actually supports.

### Exercise 5: Security Impact

A gateway successfully verifies a WS-Security signature, then transforms the SOAP Body from an RPC wrapper into a document element before forwarding. Why must you be careful?

**Answer:** The gateway is mutating the message structure between two potentially different contracts; you must examine exactly what was signed, the trust chain, and the security policy. Altering signed elements/content invalidates the original signature over that data; the transformation must also satisfy the target's schema and binding.

## 9. Key Takeaways

- In WSDL 1.1, **`soap:binding style`** governs whether the SOAP Body is structured as a document or an RPC call; **`soap:body use`** governs literal vs. encoded representation.
- **Document/literal** relies on business elements defined in XSD. **Wrapped** and **bare** are conventions within document/literal, not two distinct values of `style`.
- **RPC/literal** uses an operation wrapper and parameter parts while keeping literal data. **RPC/encoded** is a legacy contract with higher interoperability risk.
- To read the true wire format, combine **`wsdl:message` + `wsdl:portType` + `wsdl:binding` + XSD**, never relying on operation names alone.
- In contract-first Spring-WS, align `@PayloadRoot` payload QNames, JAXB code, WSDL/XSD definitions, and actual wire messages. XSD validation, SOAP Faults, and WS-Security must be tested independently of the `style/use` choice.

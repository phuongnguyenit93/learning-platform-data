# Reading a Complete SOAP Request and Response from Actual Wire Data

In enterprise integrations with **Spring Web Services (Spring-WS)**, a SOAP request is not merely a Java method call: the client transmits an **HTTP request** containing a **SOAP Envelope** as bytes, and the server parses the XML, validates against the XSD/WSDL contract, processes SOAP headers, and maps data via JAXB before the endpoint executes. The response follows a similar structure, carrying either a success payload or a **SOAP Fault**.

This lesson walks through reading a complete request–response pair at the HTTP and XML levels—from the request line, `Content-Type`, `SOAPAction`, namespaces, `Header`, and `Body`, down to individual business fields in the response. Through this, you will learn how to reconcile actual wire data against a **contract-first** specification, distinguish transport errors, SOAP errors, validation errors, and endpoint errors, while accounting for interceptors, XML security, and WS-Security.

> **Data source in this lesson:** This is a **simulated HTTP/1.1 + SOAP 1.1 wire capture** designed for hands-on practice reading raw requests and responses. `api.example.test` and the order IDs are dummy data, not a capture from a live system. `Content-Length` is calculated from the **UTF-8 byte** count of the XML body below, assuming XML uses LF line endings with **no trailing newline after the closing `Envelope` tag**; HTTP headers use CRLF per protocol. When reading real logs, always check the raw bytes and how your viewer displays line endings.

## 1. What Does a SOAP Exchange over HTTP(S) Look Like?

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant T as HTTP(S)
    participant S as Spring-WS endpoint
    C->>T: POST /ws/orders + SOAP Envelope
    T->>S: HTTP headers and XML body
    Note over S: SOAP Header, XSD, JAXB, business logic
    S-->>T: HTTP status + SOAP response / Fault
    T-->>C: HTTP headers and XML body
    Note over C: Parse SOAP, JAXB unmarshal
```

| Layer | Parts to Read | Key Questions |
| --- | --- | --- |
| HTTP(S) | URL, HTTP method, hostname, status | Did the request reach the right destination, and what HTTP status did the server return? |
| HTTP headers | `Content-Type`, `SOAPAction`, `Content-Length` | Are the SOAP type and character encoding correct? |
| SOAP Envelope | `Envelope` namespace, `Header`, `Body` | Is this a SOAP 1.1 or 1.2 message? |
| SOAP Header | Correlation ID, WS-Addressing, WS-Security if present | Which metadata must be processed? |
| XML Payload | QName of the element inside `Body` | Does it match the XSD request/response element? |
| Application | Order data, JAXB, endpoint | What did business logic do and what result did it return? |

**HTTP data inside HTTPS is encrypted by TLS on the network.** Passive packet captures may show only TLS records without plaintext SOAP; you need client-side tooling, logs at the TLS termination point, or a test environment authorized to inspect plaintext. Never deduce SOAP content solely from TCP/TLS metadata.

## 2. Example Contract: Operation and XML Elements to Look For

Suppose the SOAP service exposes the following details in its WSDL/XSD:

| Contract Element | Example Value |
| --- | --- |
| Endpoint | `https://api.example.test/ws/orders` |
| SOAP binding | SOAP 1.1, `document/literal` |
| Operation | `CreateOrder` |
| Target namespace | `urn:example:orders:v1` |
| Input element | `{urn:example:orders:v1}CreateOrderRequest` |
| Output element | `{urn:example:orders:v1}CreateOrderResponse` |
| SOAP action | `urn:example:orders:v1/CreateOrder` |

An illustrative WSDL *binding* excerpt (assuming the parent document declares `wsdl`, `soap`, `tns`, and the `message`/`portType` definitions):

```xml
<wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPortType">
  <soap:binding style="document"
                transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="CreateOrder">
    <soap:operation soapAction="urn:example:orders:v1/CreateOrder"/>
    <wsdl:input><soap:body use="literal"/></wsdl:input>
    <wsdl:output><soap:body use="literal"/></wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

This is only an **excerpt**, not a complete WSDL; `wsdl:message`, `portType`, `service`, and schema declarations must exist in the real contract. When inspecting a partner's SOAP message, start from the **published WSDL/XSD**, rather than guessing element names from Java classes or HTTP paths.

## 3. Request: HTTP Data on the Wire

Here is the request sent by the SOAP client to the endpoint:

```http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
Accept: text/xml
Content-Length: 710
Connection: close

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="urn:example:orders:v1">
  <soapenv:Header>
    <ord:TraceContext soapenv:mustUnderstand="0">
      <ord:correlationId>trc-20261127-0042</ord:correlationId>
    </ord:TraceContext>
  </soapenv:Header>
  <soapenv:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:customerName>Nguyễn Thị Hà</ord:customerName>
      <ord:amount currency="VND">1250000</ord:amount>
      <ord:note>Giao sau 17:00 &amp; gọi trước khi đến</ord:note>
    </ord:CreateOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

In real HTTP/1.1, every HTTP header line ends with CRLF, followed by a blank CRLF line before the XML body. `Content-Length` counts **body bytes**, excluding the POST line and HTTP headers. In the XML shown here, line endings are LF and the final byte is the `>` of `</soapenv:Envelope>`; adding a trailing newline or BOM to a file changes `Content-Length`. Vietnamese text often takes more UTF-8 bytes than the number of displayed characters.

### 3.1. Analyzing the HTTP Part

| Component | Meaning When Reading the Message | What to Check on Failure |
| --- | --- | --- |
| `POST /ws/orders HTTP/1.1` | Client sends the request to the service path via POST. | Are URL, proxy, and servlet mapping correct? |
| `Host: api.example.test` | Target virtual host in HTTP/1.1. | Did a proxy rewrite the host incorrectly? |
| `Content-Type: text/xml; charset=utf-8` | Standard media type for SOAP 1.1 with UTF-8 charset. | Are raw bytes really UTF-8? Was SOAP 1.2 confused with 1.1? |
| `SOAPAction: "urn:example:orders:v1/CreateOrder"` | Published HTTP action for the SOAP 1.1 operation. | Does it match `soapAction` in the WSDL and partner requirements? |
| `Accept: text/xml` | Client accepts an XML response. | Does a gateway expect something else? |
| `Content-Length: 710` | Total byte count of the illustrative XML body. | Was it mistakenly computed from Java character count? |
| `Connection: close` | Example closes the connection after the HTTP/1.1 exchange. | Not a SOAP business-processing mechanism. |

SOAP 1.1's `SOAPAction` may be used for routing or validation at a gateway/receiver. It does not replace checking the payload QName and does not prove the XML conforms to the XSD. The action value and quoting must match partner requirements; some valid bindings use an empty action.

### 3.2. `Envelope` Identifies the SOAP Version

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="urn:example:orders:v1">
```

The root element `Envelope` belongs to the namespace `http://schemas.xmlsoap.org/soap/envelope/`, making this SOAP **1.1**. The prefix `soapenv` is merely a namespace alias; using `soap` or `env` bound to the **exact same URI** identifies an equivalent SOAP element.

`xmlns:ord` declares the namespace of the business elements. In XML, the identifier to compare is the **QName = namespace URI + local name**, not the literal prefix written in the file. For instance, `ord:CreateOrderRequest` and `x:CreateOrderRequest` are equivalent if both `ord` and `x` map to `urn:example:orders:v1`.

A SOAP Envelope has a required `Body` and an optional `Header`; if `Header` is present, it precedes `Body`.

### 3.3. `Header` Carries Information Outside the Main Payload

```xml
<soapenv:Header>
  <ord:TraceContext soapenv:mustUnderstand="0">
    <ord:correlationId>trc-20261127-0042</ord:correlationId>
  </ord:TraceContext>
</soapenv:Header>
```

The `ord:TraceContext` header block is **custom to this example**; it is not a built-in required component of SOAP or Spring-WS. `correlationId` helps pair requests and responses in logs when many threads run concurrently. The application must explicitly read and, if desired, copy the correlation ID into the response; Spring-WS does not automatically echo arbitrary custom headers.

`soapenv:mustUnderstand="0"` in SOAP 1.1 indicates this header is not mandatory to process under the `mustUnderstand` mechanism. Conversely, a header with `mustUnderstand="1"` sent to a target SOAP node must be understood and processed by that node; otherwise, the node must emit an appropriate SOAP Fault. SOAP 1.1 also defines the `actor` attribute to designate the header-processing role.

**Do not confuse SOAP Headers with HTTP headers.** `SOAPAction` sits outside the XML, whereas `TraceContext` is part of the `Envelope`. Security headers like `wsse:Security`, when present, also live inside the SOAP Header.

### 3.4. `Body` Contains the XSD-Defined Input

```xml
<soapenv:Body>
  <ord:CreateOrderRequest>
    <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
    <ord:customerName>Nguyễn Thị Hà</ord:customerName>
    <ord:amount currency="VND">1250000</ord:amount>
    <ord:note>Giao sau 17:00 &amp; gọi trước khi đến</ord:note>
  </ord:CreateOrderRequest>
</soapenv:Body>
```

The payload element has QName `{urn:example:orders:v1}CreateOrderRequest`. Decoded values after the XML parser reads them:

| Field in Body | Decoded Value | What to Verify |
| --- | --- | --- |
| `ord:clientOrderId` | `WEB-20261127-0042` | Client-supplied order ID; is it required or unique? |
| `ord:customerName` | `Nguyễn Thị Hà` | Are Vietnamese Unicode/UTF-8 characters intact without mojibake? |
| `ord:amount` | `1250000` | Is the XSD type `xs:decimal`, and what are min/max bounds? |
| `ord:amount/@currency` | `VND` | Is the attribute allowed and typed accurately in XSD? |
| `ord:note` | `Giao sau 17:00 & gọi trước khi đến` | `&amp;` is XML escaping, decoded on parse into a single `&` character. |

`currency` has no prefix and, under XML namespace rules, **does not automatically inherit its element's namespace**. The XSD may allow this unqualified attribute or require it in a different namespace; check the schema to be certain.

A body with matching opening/closing tags and valid character escapes is **well-formed**; that does not automatically make it **XSD-valid**. For example, omitting `clientOrderId`, reordering elements, changing the namespace URI, or passing an invalid `xs:decimal` value can still fail contract validation. An XML parser and an XSD validator perform two distinct jobs.

**Do not double-escape:** In Java/JAXB keep `String note = "Giao sau 17:00 & gọi trước khi đến"`. The marshaller produces `&amp;` in XML; if you manually replace `&` with `&amp;` before marshalling, JAXB may emit `&amp;amp;` and the receiver will read the wrong value.

## 4. Response: Reading the Returned Result

Suppose the endpoint accepts order creation and returns the following response:

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8
Content-Length: 613
Connection: close

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="urn:example:orders:v1">
  <soapenv:Header>
    <ord:TraceContext soapenv:mustUnderstand="0">
      <ord:correlationId>trc-20261127-0042</ord:correlationId>
    </ord:TraceContext>
  </soapenv:Header>
  <soapenv:Body>
    <ord:CreateOrderResponse>
      <ord:orderId>ORD-000184</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
      <ord:acceptedAmount currency="VND">1250000</ord:acceptedAmount>
    </ord:CreateOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

In this response, `Content-Length` is likewise computed from the exact UTF-8 body printed in the example, with LF line endings and no trailing newline.

### 4.1. What Is HTTP 200 vs. Business Status?

- `HTTP/1.1 200 OK` is an HTTP outcome code; by itself it does not prove business order creation succeeded.
- The response payload is the `{urn:example:orders:v1}CreateOrderResponse` element, which must be defined as the matching output in WSDL/XSD.
- `orderId=ORD-000184` is the server-assigned ID. It differs from `clientOrderId=WEB-20261127-0042` in the request.
- `status=ACCEPTED` is a **hypothetical business status** in the contract. Its exact meaning (created immediately vs. queued for processing) depends on the service specification.
- `acceptedAmount=1250000`, `currency=VND` gives the client data to cross-check consistency against the request.
- The `correlationId` header in the response matches the request because **example application logic** explicitly echoed it back; the SOAP protocol does not automatically copy custom headers.

| Data to Reconcile | Request | Response | Meaning |
| --- | --- | --- | --- |
| SOAP version | SOAP 1.1 namespace | SOAP 1.1 namespace | Both messages use the same version. |
| Payload QName | `CreateOrderRequest` | `CreateOrderResponse` | Correct input/output roles. |
| Correlation ID | `trc-20261127-0042` | `trc-20261127-0042` | Ties messages together in logs. |
| Order ID | `WEB-20261127-0042` (client) | `ORD-000184` (server) | Each side can maintain its own identifier. |
| Currency / amount | `1250000 VND` | `1250000 VND` | Verifies response consistency. |
| Business outcome | Order creation request | `ACCEPTED` | Interpreted per contract, not HTTP 200 alone. |

When multiple requests run concurrently or clients retry, log order alone is insufficient to correlate requests and responses. Combine correlation ID, timestamps, transaction IDs, and HTTP context; watch out for multiple submissions of the same order due to retries.

## 5. When the Response Fails: Reading a SOAP Fault

An error HTTP response may contain a SOAP Fault. Example illustrating a request missing `clientOrderId`, where the validation or application layer is configured to return the Fault below:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8
Connection: close

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>clientOrderId is required</faultstring>
      <detail>
        <ord:ValidationFault>
          <ord:code>ORDER_VALIDATION_ERROR</ord:code>
          <ord:field>clientOrderId</ord:field>
        </ord:ValidationFault>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

This Fault sample relies on connection termination (`Connection: close`) to frame the HTTP/1.1 body length and omits `Content-Length`. Real servers may also send `Content-Length` or `Transfer-Encoding: chunked`. Status `500` here aligns with how the SOAP 1.1 HTTP binding normally represents SOAP faults; actual status codes depend on where the error was raised and the stack.

| SOAP 1.1 Fault Element | How to Read It |
| --- | --- |
| `soapenv:Fault` | Sits inside `Body`, replacing a success payload. |
| `faultcode=soapenv:Client` | Sender-side fault category represented in SOAP 1.1. |
| `faultstring` | Human-readable description; do not parse as a stable machine error code. |
| `detail/ord:ValidationFault` | Application-defined business error detail payload. |
| `ord:code=ORDER_VALIDATION_ERROR` | Illustrative error code used for structured handling. |

**An HTTP error does not equate to a SOAP Fault.** `401` from gateway auth, `404` from a wrong URL, or `502/503` from a proxy or timeout may return HTML/JSON or an empty body. Check status and `Content-Type` before attempting to unmarshal a response into a SOAP object.

In Spring-WS, SOAP Faults may be generated by `SoapFaultMappingExceptionResolver` or another configured exception resolver/interceptor. XML parsing, schema, or WS-Security errors can occur before the endpoint runs, so not every error produces a stack trace inside a business method.

## 6. Comparing SOAP 1.1 and SOAP 1.2 When Reading Wire Data

A reliable way to identify version is the **`Envelope` namespace**, combined with HTTP media type and WSDL binding.

| Feature | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| `Envelope` namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP `Content-Type` | `text/xml` | `application/soap+xml` |
| HTTP Action | `SOAPAction` header | Typically uses the `action` parameter of `application/soap+xml` |
| Fault | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` |
| `mustUnderstand` | `0` or `1` | `false`/`true` or `0`/`1` |
| Fault / HTTP status | SOAP 1.1 HTTP binding typically uses HTTP `500` | Under SOAP 1.2 HTTP binding, HTTP status also depends on fault type. |

The following SOAP 1.2 excerpt is **not a complete message**; it only illustrates the identifying markers:

```http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/CreateOrder"
```

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="urn:example:orders:v1">
  <env:Body>
    <ord:CreateOrderRequest>...</ord:CreateOrderRequest>
  </env:Body>
</env:Envelope>
```

When switching versions, synchronize client, message factory, server, and WSDL binding configurations together. Changing `Content-Type` alone does not turn SOAP 1.1 XML into SOAP 1.2.

## 7. Tracing the Message Back to XSD, JAXB, and the Spring-WS Endpoint

### 7.1. Finding the Right Payload in the Contract

In a contract-first workflow, read the WSDL and XSD alongside the actual request:

1. Locate `wsdl:binding`, SOAP version, `style=document`, and `use=literal`.
2. Locate the `wsdl:operation` for `CreateOrder`, `soapAction`, `input`, and `output`.
3. From `wsdl:message`, identify the global XSD elements for request and response.
4. Compare the QName of the first element inside `soapenv:Body` against the element name, **not against literal prefixes**.
5. Check `xs:sequence`, `minOccurs`, `maxOccurs`, attributes, `xs:decimal` types, enums, and other constraints.
6. Cross-check the schema against JAXB-generated classes; update the contract or regenerate code if the XSD changed.

For instance, `<ord:amount currency="VND">1250000</ord:amount>` looks reasonable, yet is only XSD-valid if the schema actually permits the `currency` attribute and `amount` value. Never infer definitive JAXB structure from sample XML without the contract.

### 7.2. Which Requests Does a Spring-WS Handler Accept?

Example endpoint routed by payload QName (assuming JAXB classes have matching `@XmlRootElement` annotations):

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NAMESPACE = "urn:example:orders:v1";

    @PayloadRoot(namespace = NAMESPACE, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {

        CreateOrderResponse response = new CreateOrderResponse();
        response.setOrderId("ORD-000184");
        response.setStatus("ACCEPTED");
        return response;
    }
}
```

This snippet illustrates the routing mechanism and is **not a complete business implementation**; the response example in section 4 also includes `acceptedAmount`. Depending on JAXB code generation, request/response types may require `JAXBElement`/`ObjectFactory` instead of `@XmlRootElement`-annotated classes.

- `@PayloadRoot` maps the **payload element QName**, not the HTTP path or the `ord` prefix string.
- `@RequestPayload` typically maps the XML payload to a JAXB object; it **does not automatically extract arbitrary SOAP Headers**.
- `@ResponsePayload` produces response body data in coordination with the marshaller.
- `Jaxb2Marshaller` converts JAXB objects ↔ XML; `WebServiceTemplate` supports SOAP clients.
- SOAP headers, HTTP headers, tracing, schema validation, and security can be handled in interceptors or separate message/transport layers.

### 7.3. Does Data Received in Java Match Raw XML Text Verbatim?

| XML on the Wire | After JAXB Unmarshalling, You May Receive |
| --- | --- |
| `<ord:customerName>Nguyễn Thị Hà</ord:customerName>` | `String customerName = "Nguyễn Thị Hà"` |
| `<ord:note>... &amp; ...</ord:note>` | `String note = "... & ..."` |
| `<ord:amount currency="VND">1250000</ord:amount>` | A JAXB type holding a `BigDecimal` value and `currency` attribute, **if defined that way in XSD**. |
| `<ord:status>ACCEPTED</ord:status>` | `String` or enum, depending on XSD and JAXB config. |

The actual Java type is governed by the schema and class generation settings. `&amp;` is decoded by the parser back into `&`; this is XML escaping, independent of UTF-8 byte encoding.

## 8. Capturing and Inspecting Real Wire Data in a Controlled Manner

In an authorized test environment, save only the XML `Envelope` from section 3 into a `request.xml` file (without putting HTTP headers into the file) and send it via an HTTP tool. Windows PowerShell example using `curl.exe`, where backticks are PowerShell line-continuation characters:

```powershell
curl.exe --http1.1 --include --request POST `
  --header 'Content-Type: text/xml; charset=utf-8' `
  --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' `
  --data-binary '@request.xml' `
  'https://api.example.test/ws/orders'
```

This is sample syntax; the `example.test` hostname does not point to a real service. `--data-binary` preserves exact file bytes when sending; `curl.exe` calculates HTTP `Content-Length` from actual bytes (adding a trailing newline or BOM alters it relative to the example). `--include` displays response headers alongside the body, and `--verbose` can be added to inspect request headers. For sensitive data, never leak tokens, cookies, user PII, or WS-Security passwords/signatures in shared logs.

Workflow for reading a real request–response capture:

1. **Verify the full message is captured:** method, URL, HTTP status, headers, body; recognize cases where a capture holds only TLS ciphertext or a proxy error page.
2. **Read HTTP metadata:** `Content-Type`, charset, `SOAPAction`/`action`, framing, `Content-Length`; avoid assuming every response is XML.
3. **Decode and parse XML:** verify UTF-8 bytes, XML declaration, entity escaping, namespaces, and SOAP Envelope structure.
4. **Read SOAP headers:** correlation ID, `mustUnderstand`, WS-Addressing or WS-Security, and the nodes/roles required to process them.
5. **Read payload/Fault:** determine QName, compare against XSD/WSDL; if Fault, inspect code/reason/detail.
6. **Reconcile data bidirectionally:** input/output IDs, business status, amounts, timestamps, retries, and idempotency.
7. **Isolate the failure layer:** transport/gateway → XML parser → SOAP processor/security → XSD/JAXB → endpoint/business logic.

### 8.1. What Needs Attention in SOAP Messages with WS-Security?

`wsse:Security` can carry timestamps, tokens, XML Signatures, and authentication data. Headers with `mustUnderstand="1"` must be processed appropriately by the targeted SOAP node. XML signatures depend on the signed data and canonicalization; modifying namespaces, text, significant whitespace, timestamps, or tokens can cause signature verification to fail. TLS certificates protect the channel; WS-Security message protection depends on its own configuration. Never treat a valid certificate as proof that the XML/XSD is valid.

XML parsers handling untrusted payloads should restrict DTDs/external entities and entity expansion to prevent XXE. Mask or replace identifiers, secrets, tokens, private keys, and customer data in any test captures before sharing.

### 8.2. Mapping Symptoms to the Investigation Layer

| Symptom | Read First | Resolution Direction |
| --- | --- | --- |
| HTTP `404` | URL, method, path, and reverse proxy | Request may not be reaching the right SOAP service. |
| HTTP `415` | `Content-Type` and SOAP version | Media type rejected or binding mismatch. |
| HTTP `500` with `Fault` | SOAP `faultcode`/`faultstring`/`detail` | Inspect parser, schema, security, resolver, and business logic. |
| HTTP `502/503` with HTML | Gateway/upstream | Do not parse HTML with JAXB as if it were SOAP. |
| `Invalid byte ... UTF-8` | Raw bytes, BOM, charset, declaration | Align encoding between file and HTTP headers. |
| `The prefix ... is not bound` | Namespace declarations | An undeclared prefix appears in the XML. |
| Never hits `@PayloadRoot` | Payload QName, endpoint mapping, WSDL | Wrong namespace URI/local name or binding. |
| JAXB unmarshalling error | SOAP Body, XSD, and JAXB model | Element/attribute/type/namespace mismatch. |
| SOAP `MustUnderstand` Fault | Header block, actor/role, and SOAP version | Missing handler for a mandatory header. |
| WS-Security signature invalid | Timestamp, signed references, canonicalization, certificate | Check clock skew, signed content, trust chain, and config. |

Exact exceptions vary across Spring-WS/SAAJ, XML parsers, proxies, and exception resolvers; do not attribute a single root cause solely from a truncated error string.

## 9. Practice Exercise: Interpreting Request and Response Data

Using the sample request in section 3, successful response in section 4, and Fault sample in section 5, answer the following:

| Question | Answer Based on Illustrative Messages |
| --- | --- |
| What is the SOAP version? | SOAP 1.1, based on the `Envelope` namespace. |
| Which HTTP method/path was sent? | `POST /ws/orders`. |
| Which action was declared? | `urn:example:orders:v1/CreateOrder` in `SOAPAction`. |
| What is the request payload QName? | `{urn:example:orders:v1}CreateOrderRequest`. |
| What is the decoded value of `note`? | `Giao sau 17:00 & gọi trước khi đến`. |
| Which value pairs request and response? | `trc-20261127-0042`, a custom SOAP header. |
| Which order ID did the server return? | `ORD-000184`. |
| What HTTP status accompanied the successful response? | `200 OK`. |
| Where does the SOAP 1.1 error live? | `soapenv:Body/soapenv:Fault`. |
| Can XSD validity be proven from standalone XML? | No, you must have the XSD contract and run validation. |

Bonus practice: introduce **one change at a time** to the request (unescaped `&` in `note`; wrong namespace; mismatched `SOAPAction`; missing `clientOrderId`; sending a SOAP 1.2 Envelope to a SOAP 1.1 endpoint). Record the HTTP status, response media type, Fault (if any), and the layer that raised the error. Do not assume every configuration returns the same HTTP status; what matters is explaining **why** based on that system's binding, interceptors, and gateway.

### Key Takeaways

- Read **HTTP first**, then **SOAP Envelope → Header → Body → payload QName → business values**.
- Reconcile **WSDL/XSD ↔ actual HTTP/bytes ↔ JAXB/endpoint** before blaming a Java method.
- **SOAP Fault, HTTP error, and business error** are distinct concepts; `200 OK` does not guarantee business processing succeeded.
- Compare **namespace URI + local name**, never literal prefixes; verify `SOAPAction` against the binding.
- `Content-Length` counts **body bytes**; `&amp;` parses into `&`; character encoding and XML escaping solve two different problems.
- When interceptors, SOAP Headers, XML security, WS-Security, or certificates are involved, inspect the exact responsible layer and protect trace data.

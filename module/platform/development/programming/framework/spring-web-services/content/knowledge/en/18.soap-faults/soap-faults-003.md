# Fault Code, Reason, Detail, Actor, Role, and Subcode

In a **contract-first** **Spring Web Services (Spring-WS)** service, a SOAP error is more than a Java exception or an HTTP status. Errors are represented by a **SOAP Fault**—an XML element inside the SOAP Envelope with a specific structure so the client can identify the error category, read operator-facing text, and, when permitted by the contract, decode strongly typed business error details.

The differences between **SOAP 1.1** and **SOAP 1.2** are significant. SOAP 1.1 uses `faultcode`, `faultstring`, `faultactor`, and `detail`. SOAP 1.2 uses `Code`, `Reason`, `Node`, `Role`, and `Detail`, and also supports **nested `Subcode` chains**. You cannot rename tags casually or reuse the exact same Fault XML across both versions.

This lesson belongs to the **SOAP Fault** chapter of the `SPRING_WEB_SERVICES` module. We connect Fault structure with XSD/WSDL, JAXB/OXM, `@Endpoint`, `EndpointExceptionResolver`, SOAP clients, interceptors, XML security, WS-Security, certificates, and interoperability testing. One guiding principle runs throughout: **fault code is the protocol classification, fault reason is the human-readable explanation, detail is the contracted error data; actor/node/role describe the SOAP node context; subcode refines classification in SOAP 1.2.**

## Learning Objectives

After this lesson, you will be able to:

1. Read a SOAP Fault and distinguish fault code, reason/string, detail, actor, node, role, and subcode.
2. State the required elements, optional elements, and ordering of a SOAP 1.1 Fault versus a SOAP 1.2 Fault.
3. Explain QNames in fault codes/subcodes and why you should not compare XML prefix strings.
4. Distinguish the **originating source** (actor/node) from the **active processing role** (role).
5. Choose the right classification among `Client/Sender`, `Server/Receiver`, `VersionMismatch`, and `MustUnderstand` in the right context.
6. Create and read SOAP Faults using Spring-WS `SoapBody`, `SoapFault`, `Soap12Fault`, and `SoapFaultDetail`.
7. Design fault details with XSD/WSDL, map business errors, and control what is disclosed to clients.
8. Test both SOAP 1.1/1.2, fault codes/subcodes, multilingual reasons, WS-Security, and retry policies.

## 1. Context: `SubmitOrder` Cannot Complete

The SOAP contract defines a `SubmitOrder` operation with root payload:

~~~text
{urn:example:orders:v1}SubmitOrderRequest
~~~

A request can fail in several ways:

- `quantity=0` even though XSD requires a positive integer → **schema/request** error.
- `requestId` already used with different content → **business/idempotency conflict** error.
- Database temporarily unreachable → **server/infrastructure** error.
- `mustUnderstand` Header targeted at the node is not understood → **SOAP protocol** error.
- Invalid WS-Security signature → **security** error, which may be converted into a fault by a security interceptor.

The client needs at least two levels of information: whether the error **relates to the sender or receiver**, and which business code helps decide whether to **fix data, re-authenticate, retry safely, or contact support**. SOAP Faults carry those levels of information, though each SOAP version shapes them differently.

### 1.1. A SOAP Fault Is Not a Normal Business Response

~~~mermaid
flowchart TD
    A["SOAP request SubmitOrderRequest"] --> B{"Can it be processed?"}
    B -- "Yes" --> C["SOAP Body: SubmitOrderResponse"]
    B -- "No" --> D["SOAP Body: Fault"]
    D --> E["SOAP fault code + reason"]
    D --> F["Fault detail: public error model if applicable"]
    D --> G["Actor/Node/Role + Subcode per SOAP version"]
~~~

In SOAP 1.2, `Fault` is the **sole child element** of `Body` when carrying a SOAP error. Therefore, never emit a successful `SubmitOrderResponse` **alongside** a `Fault`. In SOAP 1.1, Fault is a standard-defined body entry; application designs should likewise emit a clear Fault rather than mixing success payloads with errors.

## 2. SOAP 1.1 Structure: `faultcode`, `faultstring`, `faultactor`, `detail`

SOAP 1.1 Envelope namespace:

~~~text
http://schemas.xmlsoap.org/soap/envelope/
~~~

Example where the server encounters a business validation error:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:fault:v1">
  <env:Body>
    <env:Fault>
      <faultcode>env:Client</faultcode>
      <faultstring>Invalid order request</faultstring>
      <faultactor>urn:example:orders:gateway</faultactor>
      <detail>
        <ord:OrderFault>
          <ord:code>INVALID_QUANTITY</ord:code>
          <ord:message>Quantity must be greater than 0</ord:message>
          <ord:correlationId>corr-1052</ord:correlationId>
        </ord:OrderFault>
      </detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

This example depicts **a gateway node generating the Fault** and identifying itself with the URI `urn:example:orders:gateway`. If the backend is the ultimate destination raising the fault, `faultactor` may be omitted. The URI value here is **a SOAP node identifier along the message path**, not automatically a callable endpoint URL or the user who caused the error.

An easily missed XML detail: in SOAP 1.1, the child elements `faultcode`, `faultstring`, `faultactor`, and `detail` above **do not carry the `env` prefix**; they are unlike SOAP 1.2's `env:Code`/`env:Reason`. Standard templates use these element names per the SOAP 1.1 specification rather than copying SOAP 1.2's form.

### 2.1. Meaning of the Four Components

| SOAP 1.1 Component | Required? | Meaning | Should NOT be used to |
| --- | --- | --- | --- |
| `faultcode` | **Yes** | QName classifying the error; for programmatic use | Put raw Java exception names |
| `faultstring` | **Yes** | Human-readable explanation string | Drive business flow via text matching |
| `faultactor` | Situational | URI of the faulting SOAP node; intermediaries other than the ultimate destination **must** provide it | Substitute a username or trace ID |
| `detail` | Conditional | Application details related to **SOAP Body** processing; per SOAP 1.1, must be present when Body content failed processing | Hold **Header** errors or stack traces |

Per SOAP 1.1, `detail` **must not be used to carry errors pertaining to Header entries**; detailed Header error information must follow Header rules. **Absence of `detail`** means the error is unrelated to Body processing. This is specific to SOAP 1.1 and **must not be applied as the same interpretation for SOAP 1.2's `Detail`**.

### 2.2. Four Standard Codes of SOAP 1.1

| Standard fault code | General meaning | Example |
| --- | --- | --- |
| `env:VersionMismatch` | Envelope does not match a SOAP version supported by the node | Wrong SOAP namespace |
| `env:MustUnderstand` | Node did not understand a Header marked mandatory for it | Unsupported new header extension |
| `env:Client` | Message/request does not meet conditions for processing | XSD-invalid XML, missing required information |
| `env:Server` | Processing failure not solely caused by message content | Database/backend infrastructure unavailable |

The QName of `faultcode` consists of namespace and local name. `env:Client` is not a magic literal string starting with `env:`: the `env` prefix is bound to the SOAP 1.1 namespace. When a client parses XML, check the **full QName**, not just `"env:Client"`.

SOAP 1.1 can use extended codes per ecosystem conventions, yet it **lacks SOAP 1.2's standard hierarchical `Code/Subcode` structure**. In contract-first applications, it is usually more stable to keep top-level standard SOAP codes and place namespaced business error codes inside `detail`; if custom fault codes are used, align carefully with partners.

## 3. SOAP 1.2 Structure: `Code`, `Reason`, `Node`, `Role`, `Detail`

SOAP 1.2 Envelope namespace:

~~~text
http://www.w3.org/2003/05/soap-envelope
~~~

Example of the same `INVALID_QUANTITY` error, now with **Subcode**, **multilingual Reason**, **Node**, and **Role**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:fault:v1">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
        <env:Subcode>
          <env:Value>ord:InvalidOrder</env:Value>
          <env:Subcode>
            <env:Value>ord:InvalidQuantity</env:Value>
          </env:Subcode>
        </env:Subcode>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="vi">Yêu cầu đặt hàng không hợp lệ</env:Text>
        <env:Text xml:lang="en">Invalid order request</env:Text>
      </env:Reason>
      <env:Node>urn:example:orders:gateway</env:Node>
      <env:Role>http://www.w3.org/2003/05/soap-envelope/role/next</env:Role>
      <env:Detail>
        <ord:OrderFault>
          <ord:code>INVALID_QUANTITY</ord:code>
          <ord:message>Quantity must be greater than 0</ord:message>
          <ord:correlationId>corr-1052</ord:correlationId>
        </ord:OrderFault>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

Assume the gateway node in this example actually processed the message in the SOAP `next` role; `Role` **must** be a role that the node was acting in at the time of the fault. Without a clear business/protocol reason to specify a role, do not invent arbitrary URIs for `Role`. `Node` and `Role` are **optional** for an ultimate receiver under standard rules; an intermediary node generating a fault must declare `Node`.

### 3.1. Element Order and Requiredness

SOAP 1.2 specifies the direct children of `env:Fault` **in exact order**:

1. `env:Code` — **required**, contains `env:Value` and optional `env:Subcode`.
2. `env:Reason` — **required**, has at least one `env:Text` with `xml:lang`.
3. `env:Node` — **optional**, URI of the SOAP node **that generated the fault**; non-ultimate nodes must state `Node`.
4. `env:Role` — **optional**, URI of the role the node was performing when the fault occurred.
5. `env:Detail` — **optional**, contains application details if applicable.

This order comes from the **SOAP 1.2 message construct**, not arbitrary serializer naming. `Code` and `Reason` belong to the Envelope namespace; application detail entries typically belong to the business contract's namespace.

### 3.2. Standard SOAP 1.2 Fault Codes

| `env:Code/env:Value` | Interpretation | Scenario |
| --- | --- | --- |
| `env:VersionMismatch` | Incompatible Envelope version | Sender sends SOAP 1.1 to a 1.2-only node |
| `env:MustUnderstand` | Mandatory Header not understood/processed | Node receives an unknown header with `mustUnderstand` |
| `env:DataEncodingUnknown` | Node does not recognize specified encoding | Content uses an unsupported `encodingStyle` |
| `env:Sender` | Request/message contains an error or lacks required info | Invalid XML, auth/request issue |
| `env:Receiver` | Node failed due to receiver/infrastructure condition | Backend unavailable |

`Sender` is not synonymous with HTTP 400 in every environment; `Receiver` does not promise a retry will succeed. Clients must combine **defined fault detail, operation idempotency, timeouts, and business state**, rather than looking at a single fault QName.

### 3.3. QName Is the Identity for Code/Subcode

`env:Code/env:Value` uses a QName from the **standard SOAP fault group**. `env:Subcode/env:Value` uses `xs:QName` for detailed classification, usually within a feature/application namespace. These two values:

~~~xml
<env:Value xmlns:a="urn:example:orders:fault:v1">a:InvalidQuantity</env:Value>
~~~

and

~~~xml
<env:Value xmlns:b="urn:example:orders:fault:v1">b:InvalidQuantity</env:Value>
~~~

are **the same QName**, even though prefixes `a` and `b` differ. Conversely, the same local name `InvalidQuantity` in namespace v1 vs v2 represents two distinct codes.

## 4. Actor, Node, and Role: Three Easily Confused Concepts

### 4.1. `faultactor` in SOAP 1.1

`faultactor` identifies by URI the **SOAP node that generated the fault** along the message path. A SOAP intermediary such as a gateway may forward messages, process headers, or log traffic, and can be the fault source. In SOAP 1.1, an intermediary node **other than the ultimate destination** must supply `faultactor` when generating a Fault. The ultimate destination **may** supply it, though it is not required.

`faultactor` **is not**:

- A user, a UML actor, or a business role name.
- A `correlationId` or `requestId`.
- An `@Endpoint` method name.
- A `SOAPAction` value.
- Necessarily the server's public URL.

Its value should only be published if the URI identifier aligns with the system's architecture and topology disclosure policy.

### 4.2. SOAP 1.2 Splits into `Node` and `Role`

SOAP 1.2 clarifies two distinct concepts:

| Field | Question it answers | Condition |
| --- | --- | --- |
| `env:Node` | **Which SOAP node** generated the Fault? | URI of the SOAP node; required for non-ultimate receivers |
| `env:Role` | Which **SOAP role** was that node acting in when the fault occurred? | Role URI from the set of roles the node assumed |
| `env:Code` | Which **category** does the error belong to? | Standard QName `Sender`/`Receiver`/... |
| `env:Subcode` | Which **subcategory** under Code? | Hierarchical QName, optional |
| `env:Detail` | What **application error data** is appropriate for the client? | Contract/public disclosure policy |

`Role` relates to SOAP Header targeting rules via role URIs, yet it **is not the `env:role` attribute on a Header**: it is **a child element of Fault** describing the role the node held when the fault arose. `Node` and `Role` also **do not authenticate identity** or certificates on their own; they are claims emitted by the Fault sender and are only trustworthy within the bounds of the corresponding security mechanisms.

### 4.3. Example with Gateway and Backend

~~~mermaid
flowchart LR
    A["SOAP Client"] --> B["SOAP Gateway<br/>Node A"]
    B --> C["Orders Backend<br/>Node B"]
    B -. "Unrecognized Header<br/>MustUnderstand Fault" .-> A
    C -. "Business rule Fault<br/>or Receiver Fault" .-> B
    B -. "Forwards Fault per contract" .-> A
~~~

If the **gateway** raises a Fault because it does not understand a mandatory Header, the source URI should point to the gateway (per policy). If the **backend** raises a Fault after processing the Body, the backend may be the faulting Node; the gateway should not rewrite the source in a misleading way. If the gateway synthesizes a brand-new Fault from a backend error, that is a design decision affecting Node/Role and Detail and must be reviewed.

## 5. Subcode: Error Hierarchy in SOAP 1.2

SOAP 1.2 allows `Code` to contain a `Subcode`; each `Subcode` can contain another `Subcode`. Deeper values **refine** the preceding code.

~~~text
env:Sender                         ← top-level Code
  └── ord:InvalidOrder            ← Subcode #1
        └── ord:InvalidQuantity   ← Subcode #2
~~~

Corresponding XML:

~~~xml
<env:Code xmlns:env="http://www.w3.org/2003/05/soap-envelope"
          xmlns:ord="urn:example:orders:fault:v1">
  <env:Value>env:Sender</env:Value>
  <env:Subcode>
    <env:Value>ord:InvalidOrder</env:Value>
    <env:Subcode>
      <env:Value>ord:InvalidQuantity</env:Value>
    </env:Subcode>
  </env:Subcode>
</env:Code>
~~~

### 5.1. When Should Subcode Be Used?

Suitable when all parties use SOAP 1.2 and want a **namespaced, hierarchical error taxonomy**:

- `Sender → InvalidOrder → InvalidQuantity`.
- `Sender → SecurityPolicy → TokenExpired`, if the security profile permits disclosing it.
- `Receiver → DependencyUnavailable`, if you want clients to receive a meaningful infrastructure error group.

Not every internal error should be pushed into a subcode. Subcode is **on-the-wire information**: clients/gateways may branch on it, and it can expose system structure. Only publish approved codes with a versioning policy.

### 5.2. Why Subcode Does Not Replace Detail

| Goal | Subcode | Detail |
| --- | --- | --- |
| Identify error classification | Very suitable | Can also hold a code |
| Convey IDs/correlation ID | Unsuitable | Can carry schema-defined fields |
| Convey multiple field violations | Unsuitable | Fits a structured error model |
| Client branching by code | Can use Subcode QName | Can use `code` inside detail |
| Carry multi-field business data | No | Yes |
| Available in SOAP 1.1? | **No standard Subcode structure** | Has `detail` |

In systems that must support **both SOAP 1.1 and 1.2**, it is usually sensible to **keep the public business error code inside `detail`/`Detail`**, and use SOAP 1.2 Subcode as an additional classification layer. That way, SOAP 1.1 clients do not miss critical application codes.

### 5.3. Compatibility Considerations

When a client does not recognize `ord:InvalidQuantity`, it can still understand `env:Sender` if handled under an agreed contract. However, SOAP 1.2 specifies that a node must understand the fault codes in the chain to interpret `Detail` in the right context. Therefore:

- Publish the list of subcodes clients are expected to understand.
- Define a policy for handling new/unrecognized subcodes instead of silently treating all errors identically.
- Do not introduce new mandatory subcodes into a live contract without testing older clients.
- Keep the top-level `Code` in the accurate fault category.
- Use QName-aware XML handling, never matching the literal string `ord:InvalidQuantity`.

## 6. `Reason` and `faultstring` Are Not Machine-Readable Codes

In SOAP 1.1, `faultstring` is a single required explanation string. In SOAP 1.2, `Reason` contains **at least one** `Text` element, each with a required `xml:lang` attribute; multiple `Text` elements can supply different languages.

SOAP 1.2 example:

~~~xml
<env:Reason xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Text xml:lang="vi">Đơn hàng không hợp lệ</env:Text>
  <env:Text xml:lang="en">Invalid order request</env:Text>
</env:Reason>
~~~

`Reason`/**`faultstring`** is meant for human readers, **not for algorithmic branching**. Never write client code like:

~~~java
// DO NOT DO THIS: changing language or wording breaks logic.
if (fault.getFaultStringOrReason().contains("invalid")) {
    retryWithDifferentData();
}
~~~

Instead, use the fault `Code`/`Subcode` or the application code in `detail`, according to the level guaranteed by the contract.

### 6.1. Rules for Writing Publishable Messages

A good reason is:

- Concise, sufficient for an operator to identify the **error category**.
- Free of stack traces, SQL, internal addresses, private keys, tokens, or PII.
- Does not echo unvetted raw XML validation messages.
- Follows a localization policy; clients **never** depend on wording.

A safe reason for a server fault might be "Service is temporarily unable to process the request". Internal logs (access-controlled) store detailed diagnostics and correlation IDs for tracing—not the public Fault.

### 6.2. SOAP 1.1 and Languages

SOAP 1.1 `faultstring` does not have SOAP 1.2's multilingual `Reason/Text` structure. Applications may adopt language conventions or interoperable attribute choices, yet **must not assume** SOAP 1.1 clients understand SOAP 1.2's multi-translation layout. If strict multilingual support is required, define language selection in the contract and test with real clients.

## 7. `Detail`: Structured Business Error Information

`detail` in SOAP 1.1 and `env:Detail` in SOAP 1.2 hold **contracted application error elements**, such as error codes, invalid fields, and correlation IDs. Once defined in XSD/WSDL, clients can decode error details via JAXB or another SOAP stack instead of parsing text from `faultstring` or `Reason`.

### 7.1. Illustrative XSD for Fault Detail

An Orders service can agree on a global element:

~~~xml
<ord:OrderFault xmlns:ord="urn:example:orders:fault:v1">
  <ord:code>INVALID_QUANTITY</ord:code>
  <ord:message>Quantity must be greater than 0</ord:message>
  <ord:correlationId>corr-1052</ord:correlationId>
</ord:OrderFault>
~~~

In SOAP 1.1, the element sits inside `<detail>`; in SOAP 1.2, inside `<env:Detail>`. **The QName of `OrderFault` does not change** between the two versions. XSD for this fragment:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:fault:v1"
    targetNamespace="urn:example:orders:fault:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="PublicFaultCodeType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="INVALID_QUANTITY"/>
      <xs:enumeration value="REQUEST_ID_CONFLICT"/>
      <xs:enumeration value="ORDER_NOT_AVAILABLE"/>
      <xs:enumeration value="DEPENDENCY_UNAVAILABLE"/>
      <xs:enumeration value="UNEXPECTED_ERROR"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="OrderFault">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="code" type="ord:PublicFaultCodeType"/>
        <xs:element name="message" type="xs:string"/>
        <xs:element name="correlationId" type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

In production, bound the length of `message`/`correlationId`, control which codes are permitted for publication, and maintain a backward-compatible enum extension policy. This example shows a **public fault model**, not a place to store full internal debug dumps.

### 7.2. Detail Is Not an "Exception Dump"

An internal exception might contain:

~~~text
org.hibernate.exception.ConstraintViolationException:
unique index orders_buyer_request failed at db-internal-03
~~~

Do not marshal that string into a SOAP Fault. If the error has a defined business meaning, map it to `REQUEST_ID_CONFLICT` with an approved public message. If unclassified, use a generic code such as `UNEXPECTED_ERROR`, store (masked) diagnostics in protected telemetry, and return a correlation ID.

**Key distinction:** SOAP 1.1 ties `detail` rules to Body processing; per spec, `detail` must be present when Body contents failed processing and must not be used for Header errors. In SOAP 1.2, `Detail` is optional and **its presence or absence says nothing about which parts of the message were processed**. Never infer transaction status from the presence of `Detail`.

### 7.3. Detail vs. Header

A SOAP Header can carry `wsse:Security`, `wsa:Action`, or `CorrelationId`, while `Detail` resides under SOAP Fault inside the **Body**. For WS-Security errors, never publish raw tokens, certificate private material, or parser diagnostics just to "explain the detail". Respect the security policy and Header processing rules of the active SOAP version.

## 8. Publishing WSDL Faults in Contract-First Design

Having `OrderFault` in XSD **does not automatically make the server emit faults using that element**. If partners need typed faults, WSDL 1.1 can declare:

~~~xml
<!-- Fragment: wsdl, soap, tns, ord have proper namespaces declared. -->
<wsdl:message name="OrderFaultMessage">
  <wsdl:part name="fault" element="ord:OrderFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
  <wsdl:operation name="SubmitOrder">
    <wsdl:input message="tns:SubmitOrderInput"/>
    <wsdl:output message="tns:SubmitOrderOutput"/>
    <wsdl:fault name="OrderFault"
                message="tns:OrderFaultMessage"/>
  </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPortType">
  <!-- soap:binding and input/output bindings omitted. -->
  <wsdl:operation name="SubmitOrder">
    <wsdl:fault name="OrderFault">
      <soap:fault name="OrderFault" use="literal"/>
    </wsdl:fault>
  </wsdl:operation>
</wsdl:binding>
~~~

This is a fragment, **not a complete WSDL**. When deploying, you must include `wsdl:definitions`, `wsdl:types`/`xs:import` for the fault namespace, request/response messages, SOAP binding, and the corresponding service port.

| Component | Job | Does NOT automatically |
| --- | --- | --- |
| XSD `OrderFault` | Describes QName and XML type in Detail | Catch Java exceptions |
| `wsdl:fault` / `soap:fault` | Publishes the fault in interface/binding | Generate Faults at runtime |
| `InvalidOrderException` | Represents error at the application layer | Decide the SOAP code |
| `EndpointExceptionResolver` | Maps exceptions to SOAP Faults | Needs customization to produce typed Detail |
| `SoapFaultDetail` + JAXB | Writes schema-compliant XML detail | Decide retry/security policies |

For SOAP 1.2 in WSDL 1.1, binding extensions use SOAP 1.2's `soap12:binding`/`soap12:fault` rather than copying a SOAP 1.1 binding verbatim and merely swapping the Envelope at runtime.

### 8.1. Static WSDL vs. Dynamically Generated WSDL

`DefaultWsdl11Definition` can infer operations from global elements ending in `Request`/`Response`. Adding `OrderFault` to XSD **does not guarantee** the framework generates every `wsdl:fault` and `soap:fault` according to your business exception policy. Once a contract is approved by partners, consider a static WSDL or automated tests on generated WSDL output to catch unexpected changes across upgrades.

### 8.2. Versioning the Fault Contract

Changes that can break existing clients: changing the namespace or local name of `OrderFault`, renaming public code `INVALID_QUANTITY`, making an optional field required, changing SOAP fault classification, or adding a `Subcode` that clients do not yet support. Test **old client → new server** and new client → old server per your compatibility policy.

## 9. Spring-WS API: Creating and Reading Faults by SOAP Version

Spring-WS provides these abstractions:

| API | Responsibility |
| --- | --- |
| `SoapMessage.getSoapBody()` | Retrieve SOAP Body |
| `SoapBody.hasFault()` / `getFault()` | Check/retrieve existing Fault |
| `SoapBody.addClientOrSenderFault(reason, locale)` | Create `Client` (1.1) or `Sender` (1.2) |
| `SoapBody.addServerOrReceiverFault(reason, locale)` | Create `Server` (1.1) or `Receiver` (1.2) |
| `SoapBody.addMustUnderstandFault(...)` | Create `MustUnderstand` fault |
| `SoapBody.addVersionMismatchFault(...)` | Create `VersionMismatch` fault |
| `SoapFault.getFaultCode()` | Top-level fault code QName |
| `SoapFault.getFaultStringOrReason()` | 1.1 string or default 1.2 reason |
| `SoapFault.getFaultActorOrRole()` | 1.1 Actor or 1.2 Role |
| `SoapFault.setFaultActorOrRole(uri)` | Set Actor or Role per version |
| `SoapFault.getFaultDetail()` / `addFaultDetail()` | Read/create Detail |
| `Soap12Fault.addFaultSubcode(QName)` | Add a SOAP 1.2 Subcode |
| `Soap12Fault.getFaultSubcodes()` | Subcodes in top-down order |
| `Soap12Fault.setFaultNode(uri)` | Set SOAP 1.2 Node |
| `Soap12Fault.setFaultReasonText(locale, text)` | Add/update a Reason/Text for a locale |

`Soap12Fault` extends `SoapFault` with APIs for Node and Subcode. `Soap11Fault` does not have those SOAP 1.2 fields. In Java, `QName` remains in `javax.xml.namespace.QName` even when Spring Boot 3+ uses `jakarta.xml.bind` for JAXB APIs.

### 9.1. Example: Creating a Fault with `SoapBody`

Assuming `response` is a `SoapMessage` without a success payload yet:

~~~java
import java.util.Locale;
import javax.xml.namespace.QName;

import org.springframework.ws.soap.SoapBody;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.soap12.Soap12Fault;

public final class OrderFaultWriter {

    private static final String FAULT_NS =
        "urn:example:orders:fault:v1";

    public static SoapFault createInvalidOrderFault(
            SoapMessage response) {
        SoapBody body = response.getSoapBody();

        if (body.hasFault()) {
            throw new IllegalStateException("Fault already exists");
        }

        SoapFault fault = body.addClientOrSenderFault(
            "Yêu cầu đặt hàng không hợp lệ",
            Locale.forLanguageTag("vi"));

        if (fault instanceof Soap12Fault soap12) {
            soap12.addFaultSubcode(
                new QName(FAULT_NS, "InvalidOrder"));
            soap12.addFaultSubcode(
                new QName(FAULT_NS, "InvalidQuantity"));

            soap12.setFaultReasonText(
                Locale.ENGLISH, "Invalid order request");

            // Set only when the node URI and SOAP role are known accurately.
            // soap12.setFaultNode("urn:example:orders:gateway");
            // soap12.setFaultActorOrRole(
            //   "http://www.w3.org/2003/05/soap-envelope/role/next");
        }
        return fault;
    }
}
~~~

`addClientOrSenderFault` picks the standard fault code for the active SOAP version. Calling `addFaultSubcode` twice applies only when the actual instance is `Soap12Fault`, expressing a fault hierarchy; inspect the actual XML since providers may choose different prefixes.

This example illustrates **the direct fault-creation API**, not a recommendation for every business endpoint to build Faults manually. In contract-first `@Endpoint`s, endpoints normally return a JAXB response or throw an exception, letting the exception resolver/interceptor layer build the fault.

### 9.2. Writing Detail with JAXB/OXM

Assuming `OrderFault` is a JAXB root class (or `JAXBElement<OrderFaultType>`) matching the XSD in section 7:

~~~java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;

public void writeDetail(
        SoapFault fault,
        Object orderFaultRoot,
        Jaxb2Marshaller marshaller) {

    SoapFaultDetail detail = fault.addFaultDetail();

    // Marshal root {urn:example:orders:fault:v1}OrderFault
    // into SOAP 1.1 detail / SOAP 1.2 Detail content.
    marshaller.marshal(orderFaultRoot, detail.getResult());
}
~~~

`orderFaultRoot` must be known to the JAXB context and have the schema-matching QName. Never marshal a SOAP Envelope into `Detail`. Another option is `SoapFaultDetail.addFaultDetailElement(QName)` and writing content into `SoapFaultDetailElement`. **Choose a single way to create the root element**: avoid creating `OrderFault` first and then marshalling another `OrderFault` nested inside it.

### 9.3. Reading a Fault via the Common API

~~~java
import java.util.Iterator;
import java.util.Locale;
import javax.xml.namespace.QName;

import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.SoapFaultDetailElement;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.soap12.Soap12Fault;

public void inspectFault(SoapMessage message) {
    if (!message.getSoapBody().hasFault()) {
        return;
    }

    SoapFault fault = message.getSoapBody().getFault();

    QName mainCode = fault.getFaultCode();
    String reason = fault.getFaultStringOrReason();
    String actorOrRole = fault.getFaultActorOrRole();

    if (fault instanceof Soap12Fault soap12) {
        String nodeUri = soap12.getFaultNode();
        String enReason = soap12.getFaultReasonText(Locale.ENGLISH);

        Iterator<QName> subcodes = soap12.getFaultSubcodes();
        while (subcodes.hasNext()) {
            QName subcode = subcodes.next();
            // Compare QName by URI + localPart, not prefix.
        }
    }

    SoapFaultDetail detail = fault.getFaultDetail();
    if (detail != null) {
        Iterator<SoapFaultDetailElement> entries =
            detail.getDetailEntries();

        while (entries.hasNext()) {
            SoapFaultDetailElement entry = entries.next();
            QName detailRoot = entry.getName();
            // Unmarshal entry.getSource() when QName matches contract.
        }
    }

    // mainCode, reason, actorOrRole support error policy/tracing.
}
~~~

In SOAP 1.2, `getFaultCode()` returns the **top-level `Code/Value`**, while Subcodes are read via `getFaultSubcodes()`. In SOAP 1.2, `getFaultStringOrReason()` returns the reason for the default locale; use `getFaultReasonText(Locale)` to access a specific translation.

### 9.4. Using `SoapFaultMappingExceptionResolver`

Instead of building Faults manually in handlers, business exceptions can be mapped:

~~~java
import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class FaultResolutionConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver faultResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
            InvalidOrderException.class.getName(),
            "CLIENT,Invalid order request");
        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason(
            "Service is temporarily unable to process the request");
        resolver.setDefaultFault(fallback);

        return resolver;
    }
}
~~~

`InvalidOrderException` is an application custom exception. `CLIENT`/`SERVER` in the mapping will be rendered according to the SOAP version; verify the serialized fault XML. This resolver does not automatically add `OrderFault` to `Detail`. When you need to add detail, subcodes, or Node/Role per policy, subclass the resolver and override `customizeFault(Object endpoint, Exception ex, SoapFault fault)` from `AbstractSoapFaultDefinitionExceptionResolver`.

A system can have **multiple Fault sources**: `PayloadValidatingInterceptor` emits faults for XSD-invalid requests, `Wss4jSecurityInterceptor` emits security faults, `EndpointExceptionResolver` handles business exceptions, or a gateway rejects requests before Spring-WS endpoint mapping. **Not every error passes through the same resolver.** Define a fault policy for each branch and avoid exposing raw parser/WS-Security diagnostics.


## 10. SOAP Client: Receiving a Fault Differs from Receiving a Success Response

A SOAP client using `WebServiceTemplate` normally expects to unmarshal `SubmitOrderResponse` on success. When the server returns a SOAP Fault, the execution path **diverges** and, depending on configuration, typically throws `SoapFaultClientException`.

~~~java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.client.SoapFaultClientException;

public SubmitOrderResult submitSafely(SubmitOrderRequest request) {
    try {
        Object rawResponse =
            webServiceTemplate.marshalSendAndReceive(request);
        return mapSuccessfulResponse(rawResponse);

    } catch (SoapFaultClientException ex) {
        QName code = ex.getFaultCode();
        String reason = ex.getFaultStringOrReason();

        // Inspect ex.getSoapFault().getFaultDetail() if present,
        // verify QName {urn:example:orders:fault:v1}OrderFault,
        // then unmarshal with JAXB per schema/binding.
        throw mapToIntegrationException(code, reason, ex);
    }
}
~~~

`SubmitOrderResult`, `mapSuccessfulResponse`, and `mapToIntegrationException` are application types/methods to implement yourself; the snippet is an integration skeleton, not a standalone compilable example. If XJC generates `JAXBElement<T>` rather than `@XmlRootElement`, adjust the request/response wrapper accordingly.

**Do not** coerce a SOAP Fault into `SubmitOrderResponse(status="ERROR")` if XSD/WSDL defines Fault as a separate error flow. Also never branch on `reason.contains("Invalid")` because language and phrasing can change.

### 10.1. SOAP Errors and Network Errors Need Different Policies

| Client observation | Typical information present | Action to take |
| --- | --- | --- |
| `Client`/`Sender` Fault | Message/client-side fault category | Fix request/call policy; inspect public fault code |
| `Server`/`Receiver` Fault | Receiver-side processing fault category | Controlled retry if operation is safe |
| Business `OrderFault.code` | Contracted application code | Act according to error catalog |
| SOAP 1.2 `Subcode` | QName-based detailed classification | Rely only on defined codes |
| Timeout/connection reset | **No trustworthy SOAP outcome** | Query status, retry using idempotency |
| TLS/certificate handshake failure | Transport/trust failure | Fix certificate/trust policy; do not expect a SOAP Fault |

`Receiver` does not prove the DB rolled back. A `SubmitOrder` call might commit and then hit a marshalling or network failure, leaving the client with only a Fault or timeout. For commands with side effects, provide a `requestId`/idempotency key and a contracted status lookup operation. **Never generate a new `requestId` simply because of a timeout.**

### 10.2. Client Handling Unrecognized Subcodes

A SOAP 1.2 client receiving `Sender → InvalidOrder → NewBusinessRule` that only knows `InvalidOrder` needs a clear policy:

- If `NewBusinessRule` is a code that must be understood to interpret the detail, upgrade the client or report an unsupported subcode per contract.
- If the contract permits falling back to the known error category, handle it **without dangerous automatic retries**, and log a trace for support.
- Do not ignore namespaces: `InvalidOrder` in v1 and v2 may carry different meanings.

Adding a subcode is a **wire contract** change; test backward compatibility before releasing.

## 11. Faults, XML Security, and WS-Security

SOAP Faults can become an information-leak channel if the application copies raw Java exceptions, XML parser diagnostics, or authentication details back to clients. Review **every field**:

| Fault location | Safe to publish | Avoid |
| --- | --- | --- |
| Top-level fault code | Version-accurate standard SOAP code | Ambiguous errors or uncontracted custom codes |
| `Subcode` | Published/versioned classification QName | Internal Java package/class names |
| `faultstring`/`Reason` | Generic, non-sensitive message | `exception.getMessage()`, SQL, stack trace |
| `detail`/`Detail` | Public code, whitelisted fields, correlation ID | Tokens, payment data, PII, raw SOAP |
| `faultactor`/`Node` | Policy-approved node identifier URI | Unnecessary internal hostnames/IPs |
| `Role` | Actual SOAP role URI being performed | "admin", "buyer", or app privileges |
| Internal telemetry | Masked diagnostics, access-controlled, retention-managed | Raw private keys or credentials |

### 11.1. XSD Validation Is Not Authentication

An XSD-valid SOAP Body can still carry a forged signature, expired timestamp, or invalid token. `Wss4jSecurityInterceptor` and WS-Security components must verify signatures, tokens, timestamps, and encryption policies; never assume seeing `wsse:Security` or `Signature` in XML means the request is authenticated.

When XML Signature is used, **the node whose signature was verified must be the exact node processed by JAXB/endpoint**. Avoid overly broad XPaths like `//*[local-name()='SubmitOrderRequest']` that increase signature wrapping risks and namespace confusion.

### 11.2. Do Not Leak Raw Validation Diagnostics

`PayloadValidatingInterceptor` can attach validation error details with parser messages depending on configuration. For partner-facing SOAP APIs, consider `setAddValidationErrorDetail(false)` so raw `SAXParseException` messages are not emitted. If clients need field-level violations, produce whitelisted errors bounded in count and length, and serialize them into a schema-defined fault detail.

For SOAP 1.1 remember `detail` has rules tying it to Body processing errors; for SOAP 1.2 `Detail` is optional and does not prove whether the Body was processed.

### 11.3. TLS/mTLS, Parser, and Pre-Endpoint Errors

- **TLS/mTLS:** certificate chains, hostnames, client certificates, truststores, and rotation belong to transport. TLS handshake failures can occur **before any SOAP message exists**, leaving no SOAP Fault.
- **XML parser:** disable DTDs/external entities per provider, prevent XXE, and bound size/depth/time to avoid DoS before validation.
- **SOAP Header `mustUnderstand`:** SOAP infrastructure can raise protocol faults before entering the business endpoint; in SOAP 1.1 do not stuff Header-specific diagnostics into Body `detail`.
- **Authorization:** rely on the authenticated principal and resource policy, never on SOAP `Role`, `Node`, or caller-asserted business fields.

`EndpointInterceptor` typically runs **after endpoint mapping resolves an endpoint**. Requests failing transport/parsing or lacking a mapping may bypass interceptors and business exception resolvers entirely. Configure gateways/filters/transport independently and test every fault branch.

## 12. Testing SOAP Faults and Interoperability

### 12.1. Test Matrix

| Scenario | SOAP 1.1 | SOAP 1.2 | What to verify |
| --- | --- | --- | --- |
| XSD-invalid request | `Client` | `Sender` | Business service not invoked |
| Backend unavailable | `Server` | `Receiver` | Generic reason, no SQL leaked |
| Mandatory header not understood | `MustUnderstand` | `MustUnderstand` | SOAP protocol fault |
| Wrong SOAP Envelope version | `VersionMismatch` if Fault creatable | `VersionMismatch` if Fault creatable | Not confused with XSD error |
| Business `INVALID_QUANTITY` | `detail/OrderFault` | `Detail/OrderFault` | Detail QName matches XSD |
| Subcode `InvalidOrder` | No 1.2-style Subcode | `Subcode/Value` | Do not pretend 1.1 supports it |
| Nested Subcode `InvalidQuantity` | Not applicable | `Subcode/Subcode/Value` | Hierarchy ordering |
| Vietnamese/English Reason | `faultstring` per policy | `Text xml:lang` | Locale/encoding |
| Gateway raises Fault | `faultactor` per policy | `Node` and `Role` if applicable | Source and role |
| Ultimate receiver raises Fault | Actor may be absent | Node/Role may be absent | Optionality |
| Detail leaks token, SQL, internals | Must not occur | Must not occur | Disclosure/security |
| Change XML prefix, keep QName | Still parsed properly | Still parsed properly | Namespace-aware |
| Client uses wrong SOAP binding | Fault/transport per runtime | Fault/transport per runtime | Interoperability |
| DB commits but response lost | Client may time out | Same | Idempotent retry |
| Java and .NET clients from WSDL | Reads business detail | Reads per 1.2 binding if supported | Contract consistency |

### 12.2. Mocking Server Dispatch with `MockWebServiceClient`

Spring-WS Test provides `clientOrSenderFault(...)` and `serverOrReceiverFault(...)` response matchers to verify fault categories without hardcoding SOAP 1.1 or 1.2:

~~~java
// Test skeleton: static imports/JUnit/Spring-WS Test omitted.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(invalidSubmitOrderPayload)))
      .andExpect(
        clientOrSenderFault("Invalid order request"));
~~~

`invalidSubmitOrderPayload` is the **XML payload root**, not the full SOAP Envelope when using `withPayload`. Endpoint mapping, validators/resolvers, and the message factory must be configured in the test context. This matcher is **insufficient** to verify `Subcode`, `Role`, `Node`, multilingual `Reason`, or `Detail`; add SOAP-aware assertions on the returned message.

### 12.3. Compare QNames, Not Prefixes in Raw Text

Avoid:

~~~java
// Fragile if the serializer changes prefix ord to ns2.
assertTrue(xml.contains("<env:Value>ord:InvalidQuantity</env:Value>"));
~~~

Parse XML with a hardened parser, use namespace-aware DOM/XPath, and assert:

1. `Fault` is inside **the proper SOAP Body**; SOAP 1.2 has no sibling success response body entry.
2. `faultcode` or `Code/Value` resolves to a QName in the right SOAP namespace.
3. SOAP 1.2 `Subcode/Value` has the exact QName and proper parent/child nesting order.
4. `Reason/Text` carries `xml:lang` when using SOAP 1.2.
5. `Node`/`Role` appear only when policy dictates, with meaningful URIs.
6. `Detail/OrderFault` has the exact global element QName and XSD-compliant data.
7. No Java stack traces, database hostnames, passwords, tokens, private keys, or raw XML containing PII appear.

### 12.4. Testing Clients with `MockWebServiceServer`

Mock the SOAP server for `WebServiceTemplate` across these cases:

- SOAP 1.1 Client/Server faults and SOAP 1.2 Sender/Receiver faults matching the message factory.
- Faults with and without Detail; the client must not crash when optional detail is absent.
- SOAP 1.2 with nested Subcode and two Reason languages.
- Detail carrying an unrecognized error code; client falls back per policy.
- Transport timeout without a SOAP Fault.
- Command with an idempotency key resent after a lost response.

The client must handle `SoapFaultClientException`/its fault handler separately instead of attempting to JAXB-unmarshal a Fault into a success response.

### 12.5. Cross-Platform Tooling Tests

Fetch the WSDL from the actual published URL, inspect `wsdl:fault`/`wsdl:message`/`soap:fault` or `soap12:fault`, and generate both Java and .NET clients. For the same business fault, compare **wire XML**, not just internal exception types.

Not every client generator maps SOAP 1.2 Subcodes into the same Java/.NET structures. If Subcode is required for client behavior, verify against the exact client stack and version in use.

## 13. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Copying SOAP 1.1 Fault into a 1.2 Envelope | Broken structure/namespaces | Use version-accurate Code/Reason/Node/Role/Detail |
| Treating `faultactor` = `Role` | Confuses faulting node with processing role | SOAP 1.2 separates Node and Role |
| Setting `Role` to a business user role | Violates SOAP semantics | Use the SOAP role URI the node actually holds |
| Client parses `faultstring` to retry | Breaks when text/locale changes | Use public error codes/QNames |
| Using SOAP 1.2 Subcodes in SOAP 1.1 | No standard equivalent structure | Use public codes inside `detail` |
| Hardcoding `ord`/`env` prefixes | False failures when prefixes vary | Compare expanded QNames |
| Exposing `exception.getMessage()` in Faults | Can leak SQL/stacks/PII | Public error catalog + redaction |
| Generating detail root twice via JAXB | Malformed nested XML | Single owner of the root element |
| Assuming XSD `OrderFault` auto-generates Faults | WSDL/runtime drift | Resolver + serializer + tests |
| Assuming `Receiver` means DB rolled back | Failure may occur after commit | Idempotency/status lookup |
| Not checking `getFaultDetail()==null` | Client-side NullPointerException | Handle optional detail safely |
| Assuming `wsse:Security` presence means authenticated | Can be forged | WSS4J/WS-Security policy verification |
| Exposing internal node hostnames | Leaks topology | Safe published URIs |
| Testing only Java exception classes | Misses binding/wire semantics | SOAP-aware + interoperability tests |

## 14. Checklist for Designing a SOAP Fault

~~~mermaid
flowchart TD
    A["Enumerate failure modes"] --> B["Classify Sender/Client or Receiver/Server"]
    B --> C["Choose SOAP 1.1 or 1.2 binding"]
    C --> D["Define Reason and public error codes"]
    D --> E{"Need typed fault detail?"}
    E -- "Yes" --> F["XSD OrderFault + WSDL fault"]
    E -- "No" --> G["Safe, minimal message"]
    F --> H["Exception resolver / security / validator policy"]
    G --> H
    H --> I["SOAP 1.2 Subcode, Node, Role when appropriate"]
    I --> J["Security disclosure review"]
    J --> K["Wire tests, client compatibility, retry rules"]
~~~

Before releasing, answer every question:

1. Is each endpoint's SOAP binding 1.1 or 1.2? Are there two separate bindings?
2. Do errors emit top-level codes in the right category and right version?
3. Is `faultstring`/`Reason` safe to disclose to every caller group?
4. Which business codes does the client need inside `OrderFault` detail?
5. Which SOAP 1.2 Subcodes must be understood to interpret detail in context?
6. Are Node/Role/faultactor genuinely needed? Do their URIs leak topology?
7. Can WS-Security/validation/transport produce Faults outside the exception resolver?
8. Does the WSDL declare the typed fault and import schemas with accurate namespaces?
9. Do tests verify absent details, multiple languages, QNames, and SOAP versions?
10. Does the client have an idempotency strategy when a commit succeeds but the response is lost?

### Self-Check Exercises

**Exercise 1.** What does SOAP 1.1's `faultactor` represent? Why must you never put `buyerId` in its place?

**Exercise 2.** In SOAP 1.2, how do `Node` and `Role` differ? Can every server unconditionally set `Role=role/next`?

**Exercise 3.** Why are `Code` and `Reason` required? If SOAP 1.2 `Detail` is absent, can you conclude the Body was never processed?

**Exercise 4.** Write XML for `Sender → InvalidOrder → InvalidQuantity`. Why is `Subcode` nested instead of placing two siblings next to `Code`?

**Exercise 5.** A SOAP 1.1 client wants to know `INVALID_QUANTITY`, while the server uses SOAP 1.2 Subcodes. How do you design fault details to support both?

**Exercise 6.** Why should you not use `Reason/Text` to branch retries, and why does `getFaultCode()` not return all Subcodes?

**Exercise 7.** A response contains `QName {urn:example:orders:fault:v1}InvalidOrder` with prefix `a` instead of `ord`. Did the error code change?

**Exercise 8.** If `SQLException.getMessage()` contains an internal hostname, how do you publish a safe error while still supporting troubleshooting?

**Exercise 9.** A `SubmitOrder` request committed, yet the client only saw a timeout. Should it retry with a new `requestId` to avoid a Fault?

**Exercise 10.** Describe tests to verify that `Role` is an actual SOAP role, `Node` holds the right source URI, and `Detail` conforms to XSD.

## References

- [W3C — SOAP 1.1, Section 4.4 SOAP Fault](https://www.w3.org/TR/soap11/): faultcode, faultstring, faultactor, detail, and standard codes.
- [W3C — SOAP 1.2 Part 1, Section 5.4 SOAP Fault](https://www.w3.org/TR/soap12/): Code, Reason, Node, Role, Detail, Subcode, and QNames.
- [Spring-WS API — SoapFault](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapFault.html): fault code, reason, actor/role, and detail.
- [Spring-WS API — Soap12Fault](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/soap12/Soap12Fault.html): Subcode, Node, and localized Reason.
- [Spring-WS API — SoapBody](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapBody.html): creating Client/Sender, Server/Receiver, VersionMismatch, and MustUnderstand faults.
- [Spring-WS API — SoapFaultDetail](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapFaultDetail.html): detail entries and Result for marshalling.
- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): exception resolvers, interceptors, and web service testing.

**Takeaway:** **A SOAP Fault is a structured protocol message, not a Java exception string.** SOAP 1.1 uses `faultcode/faultstring/faultactor/detail`, whereas SOAP 1.2 uses `Code/Reason/Node/Role/Detail` and hierarchical `Subcode`s. In Spring-WS, use the version-appropriate APIs, keep `Detail` aligned with XSD/WSDL, match QNames rather than prefixes, leak zero internal data, and test both SOAP faults and transport failures.

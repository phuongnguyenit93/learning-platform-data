# Testing Headers, mustUnderstand, and SOAP Fault Types

## 1. Scenario: valid SOAP Body yet the server must still reject the request

A partner invokes a Spring Web Services (Spring-WS) endpoint to retrieve order details. The SOAP Body has the right QName, passes XSD validation, and unmarshals via JAXB. However, the request also carries SOAP Headers:

- `wsa:Action` to identify the operation.
- `wsse:Security` to carry security credentials/tokens.
- `ord:TenantContext` to specify the tenant.
- `trace:RequestContext` to propagate a correlation ID.

One day, the partner sends a new header `sec:NewPolicy` marked `mustUnderstand="1"`. The server does not support this header yet. If the server silently ignores it, both sides may have conflicting assumptions about security policy. If the server returns a Fault with the wrong version/code or without identifying the offending header, the client also struggles to diagnose and handle it.

This is where testing **SOAP Headers, `mustUnderstand`, and SOAP Faults** becomes essential. An endpoint does not merely accept an XML payload; it must enforce message processing rules, header targeting, protocol versions, security, and error reporting.

This lesson belongs to the **Server Testing** chapter in the `SPRING_WEB_SERVICES` module, focusing on contract-first SOAP services with Spring-WS, XSD/WSDL, JAXB, endpoints, interceptors, SOAP Faults, XML security, WS-Security, and interoperability testing.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish SOAP Envelope, Header, Body, and Fault.
2. Explain `mustUnderstand` in SOAP 1.1 and SOAP 1.2, including differences in lexical values and fault codes.
3. Understand header role/actor: a node only has to process headers targeted at a role it assumes.
4. Distinguish an understood header, a processed header, a validly ignored header, and a mandatory header that is not understood.
5. Inspect headers with Spring-WS SOAP APIs/interceptors without coupling business logic to HTTP.
6. Distinguish SOAP 1.1 Client/Server Faults from SOAP 1.2 Sender/Receiver, VersionMismatch, MustUnderstand, and DataEncodingUnknown.
7. Write tests for valid, missing, wrong-namespace, wrong-role, and `mustUnderstand` headers as well as Fault Details.
8. Ensure Faults never leak stack traces, authentication credentials, or sensitive content.

## 2. Place of headers in a SOAP message

A SOAP Envelope contains an optional Header and a mandatory Body. The Header holds control, routing, or security metadata; the Body holds the operation payload and may carry a Fault.

### 2.1. SOAP 1.1 envelope

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:trace="urn:example:trace:v1">
    <soap:Header>
        <wsa:Action>urn:example:orders:GetOrder</wsa:Action>
        <trace:RequestId>req-100</trace:RequestId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

### 2.2. Header and Body serve different roles

| Component | Purpose | Example |
| --- | --- | --- |
| Envelope | Frames SOAP version and namespaces | SOAP 1.1/1.2 Envelope |
| Header | Metadata for routing, security, context, extensions | WS-Addressing, WS-Security |
| Body | Application payload or SOAP Fault | `GetOrderRequest` |
| Fault | Describes SOAP error at protocol/application level | Sender/Receiver, Detail |

Do not push all metadata into the Body. Headers carry role, processing, and `mustUnderstand` semantics; XSD payloads carry business semantics. Placing metadata in the wrong section can prevent interceptors or endpoint mappings from handling it properly.

### 2.3. Header elements are identified by QName

A header element must be identified by **namespace URI + local name**, never by prefix:

```xml
<a:TenantContext xmlns:a="urn:example:tenant:v1">
    tenant-42
</a:TenantContext>

<b:TenantContext xmlns:b="urn:example:tenant:v1">
    tenant-42
</b:TenantContext>
```

Both headers share the same QName `{urn:example:tenant:v1}TenantContext` despite having different prefixes. Tests should never compare raw XML strings or require the prefix to be `a`.

Conversely, a `TenantContext` in a different namespace is a different QName even if the local name matches:

```xml
<x:TenantContext xmlns:x="urn:other:tenant:v1">
    tenant-42
</x:TenantContext>
```

### 2.4. A header does not automatically become a verified identity

Headers like `TenantContext`, `PartnerId`, or `UserRole` can be self-asserted by the client. The server may only use them for access control decisions after verifying their provenance per policy—such as via a WS-Security signature, mTLS principal, or protected gateway identity. **Well-formed XML does not equal trusted identity.**

## 3. mustUnderstand: meaning and SOAP node responsibility

`mustUnderstand` indicates that a header block is mandatory and must be understood/processed by the SOAP node it targets. It prevents an intermediary or ultimate receiver from silently ignoring critical semantics.

### 3.1. SOAP 1.1

SOAP 1.1 uses the attribute:

```xml
<sec:Policy
    xmlns:sec="urn:example:security:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:mustUnderstand="1">
    Strict
</sec:Policy>
```

Valid lexical values for SOAP 1.1 `mustUnderstand` are `"0"` or `"1"`. `"1"` means mandatory; `"0"` or omitting the attribute means optional. Never substitute `true`/`false` strings when building a SOAP 1.1 message.

### 3.2. SOAP 1.2

SOAP 1.2 uses a different Envelope namespace:

```xml
<sec:Policy
    xmlns:sec="urn:example:security:v1"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:mustUnderstand="true">
    Strict
</sec:Policy>
```

SOAP 1.2 uses a boolean lexical type with values `true`/`false` (other valid XML Schema boolean lexical forms must also be considered per spec). Never copy SOAP 1.1 lexical forms into a SOAP 1.2 test or vice versa.

### 3.3. What happens when a node does not understand a mandatory header?

Suppose the client sends:

```xml
<env:Header
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ext="urn:example:future-extension">
    <ext:NewPolicy env:mustUnderstand="true">
        enabled
    </ext:NewPolicy>
</env:Header>
```

If a SOAP node is the recipient of the header block and does not understand a header marked `mustUnderstand=true`, it must generate a SOAP MustUnderstand Fault under SOAP 1.2. The server must not silently ignore a mandatory extension targeting a role the node plays.

### 3.4. Not every unknown header is a MustUnderstand fault

| Header block | Targeted role | `mustUnderstand` | Node understands? | Conceptual outcome |
| --- | --- | --- | --- | --- |
| Header A | Current node | false | No | May be ignored |
| Header B | Current node | true | Yes | Must process per semantics |
| Header C | Current node | true | No | MustUnderstand Fault |
| Header D | Another role | true | No | Current node is not responsible for processing that header |
| Header E | Current node | Not declared | No | Not mandatory via `mustUnderstand`; extension policy may still apply |

Key point: **"unknown QName" and "unable to process a mandatory header targeted at oneself" are two distinct conditions.** Returning a MustUnderstand fault for every unknown element blindly is incorrect.

## 4. Role/actor: who is the header addressed to?

A SOAP message can traverse multiple nodes: sender, intermediaries, and ultimate receiver. A header block can target a specific SOAP role/actor.

### 4.1. SOAP 1.1 uses actor

A SOAP 1.1 header block can specify `soap:actor` using a URI. When omitted, the header targets the ultimate destination/receiver under SOAP 1.1 rules.

```xml
<trace:Audit
    xmlns:trace="urn:example:audit:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:actor="urn:example:gateway"
    soap:mustUnderstand="1">
    route-a
</trace:Audit>
```

A node not acting in the `urn:example:gateway` role should not process this header as targeted at itself. The gateway node is responsible for processing it, and may then forward the message according to SOAP intermediary semantics.

### 4.2. SOAP 1.2 uses role

SOAP 1.2 uses `env:role`:

```xml
<trace:Audit
    xmlns:trace="urn:example:audit:v1"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:role="urn:example:gateway"
    env:mustUnderstand="true">
    route-a
</trace:Audit>
```

SOAP 1.2 defines standard role URIs including `next`, `none`, and `ultimateReceiver`. Custom roles may be agreed upon by applications and intermediaries. Align role URIs across sender, intermediaries, and receiver; never invent roles assuming every node recognizes them.

### 4.3. Special semantics of none and next

- `next`: targets the next node in the SOAP message path.
- `ultimateReceiver`: targets the SOAP ultimate receiver.
- `none`: no node should process the header block under this role.

The `none` role is not a workaround to bypass `mustUnderstand` and smuggle arbitrary metadata to the application. It carries specific SOAP semantics and must be handled per specification.

### 4.4. Testing role alongside mustUnderstand

A thorough test suite distinguishes:

1. Header without a role: the ultimate receiver handles it under default targeting.
2. Header targeting the server's role: the server must evaluate `mustUnderstand`.
3. Header targeting another intermediary's role: the ultimate receiver does not treat it as targeted at itself.
4. Header with role `none` in SOAP 1.2: no node processes the block under that role.

Do not merely assert that an unknown header returns a Fault; verify that **targeting** behaves properly.

## 5. Spring-WS server reading and inspecting SOAP Headers

Spring-WS represents SOAP messages via `SoapMessage`, `SoapHeader`, and `SoapHeaderElement`. Endpoints and interceptors can read parsed headers, check QNames, and enforce policies.

### 5.1. Reading a header by QName

Example helper inspecting a `RequestId` header:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class SoapHeaderReader {

    private static final QName REQUEST_ID =
        new QName("urn:example:trace:v1", "RequestId");

    private SoapHeaderReader() {}

    public static String readRequestId(SoapMessage message) {
        SoapHeader header = message.getSoapHeader();
        Iterator<SoapHeaderElement> elements =
            header.examineAllHeaderElements();

        while (elements.hasNext()) {
            SoapHeaderElement element = elements.next();
            if (REQUEST_ID.equals(element.getName())) {
                return element.getText();
            }
        }
        return null;
    }
}
```

The example uses `javax.xml.namespace.QName` because `QName` belongs to Java SE and remains in the `javax` package even in Jakarta EE applications. Do not confuse it with `javax.xml.bind`, which belongs to the older JAXB namespace.

`examineAllHeaderElements()` simply iterates over header elements. For repeated headers, this helper returns the first match; contracts should specify whether a header is singleton or repeatable, and code must reject duplicates when only one instance is allowed.

### 5.2. Checking `mustUnderstand` and role

`SoapHeaderElement` exposes metadata such as header name, actor/role, and `mustUnderstand` depending on SOAP version/provider. A policy check step can be modeled as:

```java
public record HeaderPolicy(
    QName name,
    String expectedRole,
    boolean required,
    boolean mustBeUnderstood
) {}
```

Application policy should define:

- Which header QNames are accepted.
- Whether each header is required.
- Which role/actor each header targets.
- Whether duplicates are allowed.
- Who is responsible for validating its contents.
- Whether it may be forwarded or must be stripped after processing.

Never write logic relying solely on prefix, XML header position, or raw text while ignoring QName/role.

### 5.3. Do not re-implement the entire SOAP processor

An application that manually loops over headers and ignores `mustUnderstand` protocol processing can conflict with Spring-WS/SAAJ/Axiom's SOAP engine. Distinguish:

1. **SOAP runtime processing:** parser/message implementation and dispatcher enforcing protocol behavior.
2. **Application header policy:** code/interceptors checking headers relevant to the business service.
3. **Security processing:** WS-Security verifier checking signatures, timestamps, tokens, and signed parts.

Custom header interceptors should never claim to replace the SOAP engine's MustUnderstand processing unless they genuinely implement full role/actor/version semantics.

### 5.4. How Spring-WS actually handles mustUnderstand

In Spring-WS 4.1.4, `SoapMessageDispatcher` checks headers targeted at the endpoint invocation chain's actor/role. For mandatory headers, the dispatcher checks interceptors implementing `SoapEndpointInterceptor` and invokes `understands(SoapHeaderElement)` to determine which interceptor understands the header. If no matching interceptor exists, the dispatcher creates a MustUnderstand Fault and halts dispatch.

This introduces a crucial distinction:

- A plain `EndpointInterceptor` can read/inspect requests in `handleRequest`.
- `SoapEndpointInterceptor` adds `understands` to declare which SOAP header QNames the interceptor supports.
- `SoapMessageDispatcher` uses this capability during `mustUnderstand` processing.

Therefore, `RequestIdInterceptor` in the later example is an interceptor checking application metadata; **it does not automatically declare understanding of a mandatory SOAP header**. For headers carrying `mustUnderstand`, you need a SOAP-specific interceptor or properly configured SOAP interceptor mechanism.

Example interceptor supporting `TenantContext`:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.server.SoapEndpointInterceptor;

public final class TenantContextSoapInterceptor
        implements SoapEndpointInterceptor {

    private static final QName TENANT_CONTEXT =
        new QName("urn:example:tenant:v1", "TenantContext");

    @Override
    public boolean understands(SoapHeaderElement header) {
        return TENANT_CONTEXT.equals(header.getName());
    }

    @Override
    public boolean handleRequest(
            MessageContext context,
            Object endpoint) throws Exception {

        if (!(context.getRequest() instanceof SoapMessage soap)) {
            return true;
        }

        SoapHeader header = soap.getSoapHeader();
        Iterator<SoapHeaderElement> values =
            header.examineHeaderElements(TENANT_CONTEXT);

        if (!values.hasNext()) {
            return true; // Optional in this example.
        }

        SoapHeaderElement element = values.next();
        String tenant = element.getText();
        if (tenant == null || tenant.isBlank()) {
            throw new IllegalArgumentException(
                "TenantContext must not be blank"
            );
        }

        // Store only after caller/header identity has been verified
        // per the application's actual security policy.
        context.setProperty("tenantContext", tenant);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context,
            Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context,
            Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {
        // Never log raw credentials or SOAP body.
    }
}
```

`understands` only declares that the interceptor supports the QName's semantics. It does **not** validate the header's contents. `handleRequest` must still validate values, verify trust/authorization, and reject invalid inputs. Also ensure this interceptor is attached to the invocation chain/endpoint mapping actually selected.

### 5.5. Interceptor checking an application header

A server-side `EndpointInterceptor` can inspect metadata already parsed by the SOAP layer:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class RequestIdInterceptor
        implements EndpointInterceptor {

    private static final QName REQUEST_ID =
        new QName("urn:example:trace:v1", "RequestId");

    @Override
    public boolean handleRequest(
            MessageContext context,
            Object endpoint) throws Exception {

        if (!(context.getRequest() instanceof SoapMessage soap)) {
            return true;
        }

        SoapHeader header = soap.getSoapHeader();
        Iterator<SoapHeaderElement> iterator =
            header.examineHeaderElements(REQUEST_ID);

        if (!iterator.hasNext()) {
            // Example: RequestId is optional in this contract.
            return true;
        }

        SoapHeaderElement element = iterator.next();
        String requestId = element.getText();
        if (requestId == null || requestId.isBlank()) {
            // Policy example: flag an application error.
            throw new IllegalArgumentException(
                "RequestId must not be blank"
            );
        }

        context.setProperty("requestId", requestId);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context,
            Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context,
            Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {
        // Never log SOAP body/secrets; record only filtered correlation metadata.
    }
}
```

This example checks an **optional application header**, not a general `mustUnderstand` implementation. When a header is required by contract, check both presence and content per policy, then raise an application error with a clear Fault mapping. `mustUnderstand` protocol semantics remain the SOAP runtime's responsibility.

### 5.6. Registering the interceptor on the right endpoint mapping

You can register interceptors in Spring-WS configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurerAdapter;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.config.annotation.EnableWs;

import java.util.List;

@Configuration
@EnableWs
public class SoapServerConfiguration extends WsConfigurerAdapter {

    @Bean
    public RequestIdInterceptor requestIdInterceptor() {
        return new RequestIdInterceptor();
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(requestIdInterceptor());
    }
}
```

This shows classic Spring-WS configuration; newer Spring-WS/framework versions may offer alternative configuration styles. Ensure the interceptor is added to the **exact endpoint mapping** serving the test requests, not merely declared as an unused bean.

### 5.7. Distinguishing absent, empty, duplicate, and nil

For a `RequestId` header, the following cases can carry distinct meanings:

```xml
<!-- absent: no RequestId header -->

<trace:RequestId xmlns:trace="urn:example:trace:v1"/>

<trace:RequestId xmlns:trace="urn:example:trace:v1"></trace:RequestId>

<trace:RequestId
    xmlns:trace="urn:example:trace:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>

<trace:RequestId xmlns:trace="urn:example:trace:v1">req-1</trace:RequestId>
<trace:RequestId xmlns:trace="urn:example:trace:v1">req-2</trace:RequestId>
```

Never use a single `getText().isEmpty()` check to infer absent, nil, and duplicate cases. For headers backed by an XSD contract, validate against the schema; if Headers sit outside the JAXB payload schema, implement explicit policies for cardinality and nil semantics.

### 5.8. Do not consume headers before the security verifier needs them

If `wsse:Security` or WS-Addressing headers must be verified by an interceptor, never strip or consume them with custom logic before security processing finishes. Headers may be needed for signature reference validation or downstream endpoint adapters.

In particular, never read `TenantContext` as an authenticated tenant before signature or identity provenance verification completes.

## 6. Header targeting and processing in Spring-WS

### 6.1. A header with a different role does not target the current endpoint

If a header targets an intermediary, the ultimate receiver should not arbitrarily interpret it as its own policy. This is especially important along SOAP message paths involving gateways, routing nodes, or security intermediaries.

### 6.2. An understood header must have its semantics enforced

If the server supports `TenantContext` and the header carries `mustUnderstand=true`, the server must not merely mark it "recognized". It must execute the agreed semantics, such as:

- Parsing the tenant identifier per schema.
- Verifying the trusted source of the tenant identity.
- Enforcing tenant isolation policy.
- Rejecting the request if the context is invalid.

Never ignore the tenant value while marking the header understood simply because code matched the QName.

### 6.3. Unknown optional headers

An extension header not targeting the current node or without `mustUnderstand` enabled can be ignored per SOAP semantics. Nevertheless, a service may enforce a stricter profile via contract, allowlist, or gateway policy; in that case, map violations to an appropriate Fault rather than pretending it is a protocol MustUnderstand fault.

### 6.4. Header forwarding at an intermediary

A SOAP intermediary may process headers targeted at itself and forward other header blocks per the SOAP processing model. When forwarding:

- Do not drop headers that must be forwarded.
- Do not forward headers already processed under semantics requiring removal/consumption.
- Do not alter signed parts in ways that invalidate signatures.
- If modifying the SOAP Envelope, account for WS-Security and WS-Addressing consequences.
- Preserve correlation/trace headers when required by contract.

An ordinary application endpoint should never act as a SOAP intermediary if it does not perform a forwarding role.

## 7. SOAP Fault types and error structure

A SOAP Fault lives inside the SOAP Body and represents errors at the SOAP or application layer. A Fault is neither an HTTP status code, nor a Java exception, nor synonymous with a TLS error.

### 7.1. SOAP 1.1 Fault structure

A SOAP 1.1 Fault has familiar child elements:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order identifier</faultstring>
            <faultactor>https://api.example.org/orders</faultactor>
            <detail>
                <ord:OrderError>
                    <ord:code>INVALID_ORDER_ID</ord:code>
                    <ord:requestId>req-100</ord:requestId>
                </ord:OrderError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

`faultcode` is a QName; `faultstring` is human-readable text; `faultactor` identifies the node that raised the Fault when applicable; `detail` carries application-specific error data. Never place stack traces or credentials inside `detail`.

### 7.2. Standard SOAP 1.1 fault codes

| Fault code local name | General meaning |
| --- | --- |
| `VersionMismatch` | Unsupported Envelope namespace/version |
| `MustUnderstand` | Mandatory header targeted at the node was not understood |
| `Client` | Sender-side request/message error; resending the identical message usually will not succeed |
| `Server` | Server-side processing error; retry only if operation and idempotency policy allow |

SOAP 1.1 permits application-defined QNames as `faultcode` for finer classification (e.g., `ord:OrderNotFound`) by mutual contract. `detail` still carries structured application error XML. Never replace `VersionMismatch` or `MustUnderstand` with an arbitrary custom fault code.

### 7.3. SOAP 1.2 Fault structure

SOAP 1.2 changes the Fault structure:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
                <env:Subcode>
                    <env:Value>ord:InvalidOrderId</env:Value>
                </env:Subcode>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">
                    Invalid order identifier
                </env:Text>
                <env:Text xml:lang="vi">
                    Mã đơn hàng không hợp lệ
                </env:Text>
            </env:Reason>
            <env:Node>https://api.example.org/orders</env:Node>
            <env:Role>http://www.w3.org/2003/05/soap-envelope/role/ultimateReceiver</env:Role>
            <env:Detail>
                <ord:OrderError>
                    <ord:code>INVALID_ORDER_ID</ord:code>
                    <ord:requestId>req-100</ord:requestId>
                </ord:OrderError>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Code/Value`, optional `Subcode`, multilingual `Reason/Text`, `Node`, `Role`, and `Detail`. QName values must carry valid namespace bindings; never match solely on prefixes like `env` or `ord`.

### 7.4. SOAP 1.2 top-level fault codes

| Code | Meaning | Handling guidance |
| --- | --- | --- |
| `VersionMismatch` | Unsupported Envelope version | Client must fix SOAP 1.1/1.2 protocol |
| `MustUnderstand` | Mandatory header block not understood | Support header/profile or omit header only if contract permits |
| `DataEncodingUnknown` | Unsupported encoding style | Align encoding/serialization profile |
| `Sender` | Error originating from sender's request | Fix payload/header/auth/profile before retrying |
| `Receiver` | Processing error on receiver side | May be transient, but check idempotency/outcome before retrying |

SOAP 1.2 allows application-defined Subcodes for granular classification, such as `ord:OrderNotFound` under `env:Sender`. Do not turn every business failure into `Receiver` merely because it occurred in server code.

### 7.5. Error classification across layers

| Layer | Example | Is there a SOAP Fault? |
| --- | --- | --- |
| Network/TLS | DNS, timeout, handshake, certificate validation | Usually no SOAP message yet |
| HTTP transport | 404/401/502, proxy error | May not have a valid SOAP Fault |
| SOAP protocol | `VersionMismatch`, `MustUnderstand` | Yes |
| WS-Security | Signature/token/timestamp validation | Usually a security Fault if a reply is generated |
| Payload/schema | XSD violation, unsupported QName | Can be mapped to a SOAP Fault per implementation/policy |
| Application | `OrderNotFound`, `InvalidState` | Can be mapped to a custom Fault |
| Internal server | Database/service unavailable | Can be mapped to a `Receiver`/`Server` Fault |

Do not turn certificate failures or HTML HTTP 502 responses into fake Fault Details; the client may never receive a SOAP Envelope.

## 8. MustUnderstand Faults in detail

### 8.1. SOAP 1.1 MustUnderstand

Example SOAP 1.1 Fault body:

```xml
<soap:Fault
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <faultcode>soap:MustUnderstand</faultcode>
    <faultstring>
        A mandatory header block was not understood
    </faultstring>
</soap:Fault>
```

Clients should check the Fault code QName and correlation ID if present; avoid coupling to exact `faultstring` wording since text can be localized or changed.

### 8.2. SOAP 1.2 MustUnderstand and NotUnderstood

A SOAP 1.2 MustUnderstand Fault has Code `env:MustUnderstand`. The Envelope may also include an `env:NotUnderstood` header block identifying the unhandled QName:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ext="urn:example:future-extension">
    <env:Header>
        <env:NotUnderstood qname="ext:NewPolicy"/>
    </env:Header>
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:MustUnderstand</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">
                    Mandatory header was not understood
                </env:Text>
            </env:Reason>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

This illustrates SOAP 1.2 `NotUnderstood`; the `qname` attribute holds a QName value with an in-scope prefix binding. Do not manually craft an ad-hoc `NotUnderstood` header if the SOAP runtime already generates the Fault header.

### 8.3. Positive and negative tests for mustUnderstand

| Case | Expected outcome |
| --- | --- |
| Supported header, targeted at server, `mustUnderstand=true` | Server executes semantics and continues if valid |
| Unsupported header, targeted at server, `mustUnderstand=true` | MustUnderstand Fault |
| Unsupported header, targeted at server, `mustUnderstand=false` | May continue per SOAP semantics/policy |
| `mustUnderstand=true` header targeted at another intermediary | Current server does not fault simply for not understanding it |
| Header with matching local name but different namespace | Treated as a different QName; not confused with supported header |
| Duplicate header when contract requires singleton | Explicitly rejected by application/contract policy |

### 8.4. MustUnderstand does not replace business validation

A `TenantContext` header may be understood at the protocol level yet contain an invalid `tenant-unknown` value. That is an application/security validation failure, not a MustUnderstand Fault. Conversely, a `NewPolicy` header with completely valid syntax whose QName the node does not understand—and which is marked mandatory—must trigger MustUnderstand.

## 9. Mapping exceptions to SOAP Faults in Spring-WS

Spring-WS decouples endpoint exceptions from the SOAP Fault sent to clients via `EndpointExceptionResolver`. Thus, implementation exceptions need not become the wire contract.

### 9.1. SOAP Fault definition resolver

`SoapFaultMappingExceptionResolver` maps exception classes to `SoapFaultDefinition`s. Example configuration:

```java
import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class SoapFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver faultResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
            "com.example.orders.InvalidOrderException",
            "CLIENT,Invalid order"
        );
        mappings.setProperty(
            "com.example.orders.OrderServiceUnavailableException",
            "SERVER,Order service temporarily unavailable"
        );

        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason(
            "The server could not process the request"
        );
        resolver.setDefaultFault(fallback);
        resolver.setOrder(1);
        return resolver;
    }
}
```

This shows classic Spring-WS resolver configuration; verify `SoapFaultDefinition` constants and mapping syntax against your exact version. The SOAP version determines the wire representation (SOAP 1.1 `Client`/`Server` or SOAP 1.2 `Sender`/`Receiver`). Do not rely on the string `CLIENT` assuming every SOAP runtime serializes the exact same QName.

### 9.2. Never expose exception messages directly

Avoid:

```java
fault.setFaultStringOrReason(exception.getMessage());
```

`exception.getMessage()` may leak SQL, table names, filesystem paths, internal hostnames, tokens, or PII. Emit a stable public message and controlled details:

```text
Public fault:
  code = ORDER_SERVICE_UNAVAILABLE
  reason = "The order service is temporarily unavailable"
  requestId = req-100

Internal log:
  exception class + stack trace (access controlled)
  partner/request correlation + diagnostic metadata
```

### 9.3. Fault Detail is its own contract

If consumers need machine-readable codes, define an XSD for the Fault Detail, e.g.:

```xml
<xs:element name="OrderError">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="code" type="xs:string"/>
            <xs:element name="requestId" type="xs:string"
                        minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

Never parse `faultstring` to drive business decisions. Text can change language or wording; the Fault QName and Detail schema are the stable contract.

### 9.4. Creating a Fault Detail

When custom details are needed, you can build them via a specialized resolver/exception resolver. Conceptual sketch:

```java
QName detailName =
    new QName("urn:example:orders:fault:v1", "OrderError");

SoapFaultDetail detail =
    soapFault.addFaultDetail();

SoapFaultDetailElement element =
    detail.addFaultDetailElement(detailName);

element.addText("ORDER_NOT_FOUND");
```

This is a **sketch using the Spring-WS SOAP Fault detail API**; adapt it to your concrete SOAP implementation and real detail XSD structure. For details containing multiple child elements or attributes, marshal a JAXB Fault Detail object or build a schema-compliant DOM instead of stuffing in an unstructured string.

### 9.5. Header errors and operation errors should be classified separately

| Error | Example Fault category |
| --- | --- |
| Unsupported SOAP version | `VersionMismatch` |
| Unrecognized mandatory header | `MustUnderstand` |
| Request XML/payload violates contract | `Sender`/`Client` or protocol error per SOAP version/policy |
| Missing/invalid application header | `Sender`/`Client` or custom subcode + Detail |
| Unauthorized caller | Security/policy Fault per security profile |
| Business record not found | Custom application Fault |
| Downstream service unavailable | `Receiver`/`Server` |
| Unexpected programming error | `Receiver`/`Server` with generic public reason |

Never return a MustUnderstand Fault for an understood header containing an invalid tenant. Never return `VersionMismatch` for a wrong SOAP Body QName.

### 9.6. Resolvers do not replace SOAP runtime MustUnderstand processing

The SOAP implementation may detect MustUnderstand before invoking endpoints and business resolvers. Do not expect `SoapFaultMappingExceptionResolver` to handle every mandatory header on its own. Protocol-level Faults can be produced at the SOAP layer; application resolvers primarily handle exceptions raised during endpoint dispatch/processing according to configured order.

## 10. Spring-WS server tests with MockWebServiceClient

`MockWebServiceClient` tests endpoint mappings, adapters, interceptors, and SOAP responses without opening a real HTTP port. It is the right tool for writing protocol and business Fault tests at the Spring-WS server layer.

### 10.1. Testing request payload and SOAP response

```java
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

class OrdersEndpointTest {

    private final ApplicationContext context =
        TestContextFactory.ordersServerContext();

    @Test
    void returnsOrderPayload() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        StringSource request = new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-100</ord:orderId>
            </ord:GetOrderRequest>
            """);

        StringSource expected = new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-100</ord:orderId>
                <ord:status>SHIPPED</ord:status>
            </ord:GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
```

`TestContextFactory` is an illustrative helper; the application context must load the right endpoints, mappings, adapters, marshallers/unmarshallers, and business fixtures. Payload matchers are usually better than string comparison because prefixes and formatting can vary while QNames and contents remain equivalent.

### 10.2. Testing header elements by QName

`ResponseMatchers.soapHeader(QName)` verifies that a response SOAP Header contains an element with the given QName. Example:

```java
QName requestIdName =
    new QName("urn:example:trace:v1", "RequestId");

client.sendRequest(withPayload(request))
      .andExpect(soapHeader(requestIdName));
```

This matcher verifies header presence; to inspect text/values, use XPath or a custom `ResponseMatcher` on the SOAP response. In Spring-WS 4.1.4, `soapHeader` is published with a single `QName` parameter.

### 10.3. Testing Client/Sender Faults

Spring-WS test support provides response matchers like `clientOrSenderFault()` and `serverOrReceiverFault()` to distinguish Fault categories across SOAP versions. Example:

```java
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

client.sendRequest(withPayload(invalidRequest))
      .andExpect(clientOrSenderFault());
```

Category matchers verify the Fault class, yet strong contract tests also assert code/subcode QNames and Details. Never assert only a boolean "Fault present".

### 10.4. Testing Fault Reason and Detail

You can use `faultStringOrReason(...)` to verify reason text, though reason wording should only be asserted when the contract/UX guarantees stability. For Details, consider:

- Extracting the SOAP Fault from the response message in a custom matcher.
- Asserting the detail root QName.
- Validating the detail subtree against the Fault Detail XSD.
- Asserting public error codes and request IDs.
- Asserting no stack traces or secrets are present.

Do not compare the entire Fault XML via string equality if namespace prefixes, localized text, or indentation can change without changing semantics.

### 10.5. Testing Faults produce no side effects

When a request carries an unknown mandatory header or an invalid application header, the server should reject it before business processing in the proper security/validation order.

Example assertion:

```java
client.sendRequest(withPayload(requestWithUnknownMandatoryHeader))
      .andExpect(clientOrSenderFault());

verify(orderService, never()).getOrder(anyString());
```

This illustrates a Mockito assertion pattern; ensure the request fixture actually carries a valid `mustUnderstand` header for the right SOAP version. When the implementation processes MustUnderstand in the SOAP runtime before the endpoint, the endpoint and service are never invoked.

### 10.6. Tests must distinguish protocol Faults from application Faults

Create two fixtures:

1. An unknown mandatory header targeting the server.
2. A recognized `TenantContext` header carrying a non-existent tenant.

Expected outcomes:

- Case 1: MustUnderstand Fault.
- Case 2: application/security Fault per contract (e.g., `Sender`/`Client` + custom detail).

If both cases return the same generic error, debugging and compatibility suffer.

### 10.7. Testing mustUnderstand with a full SOAP Envelope

`withPayload(...)` only supplies the payload and lets the message factory construct the Envelope and Body. To test SOAP Headers with `mustUnderstand`, use `RequestCreators.withSoapEnvelope(...)`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withSoapEnvelope;
import static org.springframework.ws.test.server.ResponseMatchers.mustUnderstandFault;

class MustUnderstandServerTest {

    private final ApplicationContext context =
        TestContextFactory.ordersServerContext();

    @Test
    void rejectsUnknownMandatoryHeaderForUltimateReceiver() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        StringSource envelope = new StringSource("""
            <soap:Envelope
                xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:ord="urn:example:orders:v1"
                xmlns:ext="urn:example:future-extension">
                <soap:Header>
                    <ext:NewPolicy soap:mustUnderstand="1">
                        enabled
                    </ext:NewPolicy>
                </soap:Header>
                <soap:Body>
                    <ord:GetOrderRequest>
                        <ord:orderId>ORD-100</ord:orderId>
                    </ord:GetOrderRequest>
                </soap:Body>
            </soap:Envelope>
            """);

        client.sendRequest(withSoapEnvelope(envelope))
              .andExpect(mustUnderstandFault());
    }
}
```

The test context must use a SOAP 1.1 message factory and real endpoint mapping/dispatcher. No `SoapEndpointInterceptor` declaring understanding of `NewPolicy` is registered; the request targets the ultimate receiver, so the dispatcher must return a MustUnderstand Fault. For SOAP 1.2, update the Envelope namespace and lexical `mustUnderstand` to a valid boolean value and run the matching test.

### 10.8. Testing that supported headers do not raise MustUnderstand Faults

Register `TenantContextSoapInterceptor` (section 5.4) in the endpoint mapping's invocation chain. Send a SOAP Envelope containing:

```xml
<soap:Header>
    <ten:TenantContext
        xmlns:ten="urn:example:tenant:v1"
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
        soap:mustUnderstand="1">
        tenant-42
    </ten:TenantContext>
</soap:Header>
```

Expected behavior:

- `SoapMessageDispatcher` queries the `SoapEndpointInterceptor` instances in the chain.
- `TenantContextSoapInterceptor.understands(...)` returns `true` for the exact QName.
- `handleRequest(...)` validates/verifies the value per policy.
- The endpoint runs only when header processing succeeds.
- The response is not a MustUnderstand Fault.

The test must prove **semantics were actually enforced**—for example, tenant identity verified and the service receiving the right context. Asserting `noFault()` alone is insufficient if the header was recognized yet ignored.

### 10.9. Testing other roles and lookalike namespaces

Add positive/negative tests:

- A mandatory header targeting another intermediary's role does not cause the ultimate receiver to raise a MustUnderstand Fault merely because it does not process it.
- A header with the same local name in a foreign namespace is not falsely claimed by `understands(...)`.
- Duplicate headers are rejected under singleton policy.
- A header with the right QName but invalid contents produces an application/security Fault, not a MustUnderstand Fault.

## 11. Integration testing over HTTP and SOAP versions

The mock client tests the endpoint dispatcher and SOAP message processing; it does not replace network integration tests. On a real server, verify servlet/container wiring, HTTP status codes, content types, SOAP actions, and transport behavior.

### 11.1. SOAP 1.1 and SOAP 1.2 require matching message factory/endpoint support

A server may support one or both SOAP versions. Test separately:

| Check | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical Content-Type | `text/xml` | `application/soap+xml` |
| `mustUnderstand` true | `1` | `true` |
| Sender Fault category | `Client` | `Sender` |
| Receiver Fault category | `Server` | `Receiver` |
| Fault details structure | `faultcode`/`faultstring`/`detail` | `Code`/`Reason`/`Detail` |

Do not change only the XML namespace in a test request while leaving HTTP `Content-Type` or action headers mismatched during real transport tests. Message factory, HTTP sender/receiver, and WSDL binding configurations must align.

### 11.2. MustUnderstand over HTTP has no single fixed status code

HTTP transport carries SOAP Faults with status codes determined by SOAP version, binding, and implementation. SOAP 1.1 typically returns HTTP 500 for Faults per the SOAP 1.1 HTTP binding; the SOAP 1.2 HTTP binding defines its own status/Fault mapping. Inspect simultaneously:

- HTTP status and response headers.
- SOAP Envelope namespace.
- Fault code/subcode and Detail.
- Correlation/request ID.

Never infer Fault category from HTTP 500 alone.

### 11.3. Testing wrong SOAP version

Send a SOAP 1.2 Envelope to an endpoint configured only for SOAP 1.1 (or vice versa). Expect `VersionMismatch`/protocol handling rather than normal endpoint body processing. Use `ResponseMatchers.versionMismatchFault()` when the mock SOAP runtime emits that Fault.

### 11.4. Testing requests without a SOAP Envelope

Send plain XML or HTML to a SOAP endpoint over HTTP. This is a malformed/non-SOAP request; errors may occur in the message factory or protocol layer before any endpoint. Never assume a standard SOAP Fault will always be produced if the parser/transport cannot construct a SOAP message.

## 12. Processing order of headers, WS-Security, and validation

A SOAP server runs multiple interceptors. Execution order directly determines whether a header is trusted, understood, and permitted.

### 12.1. A conceptual pipeline

```mermaid
flowchart TD
    A["HTTP request / SOAP bytes"] --> B["SOAP message factory"]
    B --> C["SOAP version / envelope processing"]
    C --> D["Endpoint mapping"]
    D --> E["SoapMessageDispatcher: role + mustUnderstand"]
    E --> F["SoapEndpointInterceptor / WS-Security"]
    F --> G["Application header validation"]
    G --> H["Payload validation / endpoint adapter"]
    H --> I["@Endpoint + JAXB"]
    I --> J["Business service"]
    J --> K["Response / SOAP Fault"]
```

This is a logical separation-of-concerns diagram, not a guarantee that every interceptor/framework version executes in this exact sequence. Spring-WS dispatch, endpoint mappings, interceptor ordering, and the SOAP message factory determine exact runtime behavior—verify it in your real runtime.

### 12.2. WS-Security needs headers before business logic trusts them

If `wsse:Security` contains an XML Signature referencing the SOAP Body or a header, the server must verify the signature over **the exact XML parts consumed by business logic**. If a custom interceptor reads `TenantContext` before security verification and treats it as an authenticated tenant, a forged header can hijack tenant selection.

A typical safe ordering:

1. SOAP runtime parses Envelope/Headers and enforces mandatory header rules.
2. WS-Security verifier validates timestamps, signatures, tokens, and signed parts per policy.
3. Application header policy extracts verified identity/context and validates contents.
4. XSD/JAXB mapping and endpoint adapter process the payload.
5. Business service enforces authorization and state transitions.

Actual ordering must be explicitly configured and tested, especially when endpoint mappings/interceptors use custom orderings or WS-Addressing.

### 12.3. Signatures must cover critical headers/body

If the system derives tenant context from `TenantContext`, WS-Security policy must require that header to be signed or bound to an equivalent trusted authentication mechanism. Verifying a signature on the SOAP Body alone does not protect an unsigned tenant header.

Test cases:

- Mutate `TenantContext` after signing: signature verification must fail when the header is in signed parts.
- Keep a valid signature yet change the header namespace/QName: mapping must reject or avoid confusing it with another header.
- Add a duplicate header: reject per policy.
- Send an unsigned header when the contract requires a signed one: security Fault and zero business service calls.

### 12.4. Never log raw SOAP messages to debug headers

SOAP Headers may contain `UsernameToken`, `BinarySecurityToken`, certificate references, WS-Addressing metadata, partner identifiers, and PII. Log filtered structured metadata instead:

```text
event=SOAP_HEADER_REJECTED
operation=GetOrder
headerQName={urn:example:tenant:v1}TenantContext
reason=UNTRUSTED_SOURCE
soapVersion=1.2
requestId=req-100
faultCategory=Sender
```

Never log tokens, passwords, raw signatures, private keys, full Bodies, or sensitive header values. `faultstring` returned to clients must stay concise and free of exception internals.

## 13. Designing a header test suite

### 13.1. Header contract matrix

| Test case | Header input | Expected outcome |
| --- | --- | --- |
| H-01 | Optional `RequestId` absent | Endpoint processes if allowed by contract |
| H-02 | `RequestId` with right QName and valid value | Interceptor extracts properly |
| H-03 | Different prefix, same namespace/local name | Recognized by QName |
| H-04 | Same local name, different namespace | Not misrecognized |
| H-05 | Blank `RequestId` | Rejected per application policy |
| H-06 | Duplicate `RequestId` | Rejected if singleton |
| H-07 | Header with `xsi:nil=true` | Handled per nillability/schema/policy |
| H-08 | Required header absent | Fault/application validation error per contract |
| H-09 | Unknown optional header targeting server | Ignored if SOAP/app policy permits |
| H-10 | Unknown mandatory header targeting server | MustUnderstand Fault |
| H-11 | Known mandatory header with supporting interceptor | Semantics actually execute; no Fault |
| H-12 | Unknown mandatory header targeting another role | Current node does not raise MustUnderstand fault for it |
| H-13 | Wrong `mustUnderstand` lexical value for SOAP version | SOAP parsing/protocol error |
| H-14 | SOAP 1.1 request to SOAP 1.2-only endpoint | `VersionMismatch`/protocol handling |
| H-15 | SOAP 1.2 request to SOAP 1.1-only endpoint | `VersionMismatch`/protocol handling |

### 13.2. Positive tests must verify the header's effect

A passing header test should not assert response status alone. For `TenantContext=tenant-42`:

- Context is verified by the security layer.
- Interceptor propagates the verified context to the endpoint/request scope.
- Service queries only records belonging to that tenant.
- Another tenant cannot retrieve the same order.
- A tampered header cannot alter a valid tenant context.

### 13.3. Negative tests must assert no side effects

For MustUnderstand, WS-Security, invalid tenant, or duplicate headers:

- Business service is never invoked.
- No database writes or success business audit events occur.
- No downstream messages are published.
- Public Fault category/code matches the contract.
- Internal logs contain the correlation ID without secrets.

## 14. Testing SOAP Faults as part of the contract

### 14.1. Fault codes and Details are API surface consumed by clients

A strong test verifies:

1. SOAP 1.1 or SOAP 1.2 Envelope namespace.
2. Fault code QName or `Code`/`Value`/`Subcode`.
3. Presence of `Reason`/`faultstring` without driving business logic from text.
4. Detail root QName and XSD compliance.
5. Stable public code inside Detail.
6. Absence of stack traces, passwords, or tokens.
7. Correlation/request ID present if mandated by contract.

### 14.2. Fault category matrix

| Scenario | SOAP 1.1 | SOAP 1.2 | Should not blindly retry? |
| --- | --- | --- | --- |
| Wrong Envelope namespace | `VersionMismatch` | `VersionMismatch` | Yes |
| Unknown mandatory header | `MustUnderstand` | `MustUnderstand` | Yes; fix header/capability |
| Invalid request/payload | `Client` | `Sender` | Yes; fix request |
| Unsupported encoding | Per protocol/error handling | `DataEncodingUnknown` | Yes; fix profile |
| Downstream outage | `Server` | `Receiver` | Possibly, after checking operation outcome |
| Unexpected internal exception | `Server` | `Receiver` | Only per idempotency/retry policy |
| Order not found | Custom QName/detail or `Client`/`Sender` per contract | Custom subcode/detail or `Sender` per contract | Usually not |

Never assign a business `OrderNotFound` to reserved protocol Fault codes like `MustUnderstand` or `VersionMismatch`. Use contract-defined custom details/subcodes while keeping the top-level classification accurate.

### 14.3. Testing the right MustUnderstand matcher

Spring-WS 4.1.4 `ResponseMatchers` provides `mustUnderstandFault()` to assert Fault category without brittle fault-text matching, alongside `clientOrSenderFault()`, `serverOrReceiverFault()`, and `versionMismatchFault()`.

Example:

```java
client.sendRequest(withSoapEnvelope(unknownMandatoryHeader))
      .andExpect(mustUnderstandFault());

client.sendRequest(withSoapEnvelope(wrongVersionEnvelope))
      .andExpect(versionMismatchFault());
```

If an application Fault uses a custom QName/Detail, write a custom matcher or inspect the Fault/Detail object and validate it against XSD. `serverOrReceiverFault()` only checks the Fault category, not every semantic field inside.

### 14.4. SOAP Faults and HTTP status must be tested together

In HTTP integration tests, inspect response status, content type, and SOAP body together. For MustUnderstand or Sender/Client faults, clients may receive an HTTP error status alongside a valid SOAP Fault. Never use HTTP status as the sole signal to classify protocol or business failures.

### 14.5. Fault Detail schema

Manage the Fault Detail XSD as part of the contract:

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:err="urn:example:orders:fault:v1"
    targetNamespace="urn:example:orders:fault:v1"
    elementFormDefault="qualified">
    <xs:element name="OrderError">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="requestId" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

When adding new fault codes or detail fields, test compatibility with Fault consumers separately. Consumers often generate their own JAXB models for Fault Details, which are equally sensitive to enum, header, and schema evolution.

## 15. Troubleshooting headers and SOAP Faults

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Header has `mustUnderstand=1` yet server proceeds | Header does not target current role, or interceptor is outside active invocation chain/dispatcher | Actor/role, endpoint mapping, `SoapEndpointInterceptor.understands(...)` |
| Valid header triggers MustUnderstand Fault | No `SoapEndpointInterceptor` claims the QName; wrong role mapping; unregistered interceptor | QName URI/local name, `SoapEndpointInvocationChain`, bean/interceptor registration |
| `EndpointInterceptor` reads header yet dispatcher faults | Plain interceptor does not implement `SoapEndpointInterceptor.understands` | Use a SOAP-specific interceptor for mandatory headers |
| Header with same local name matched by mistake | Matching local name/prefix instead of QName | Compare namespace URI + local part |
| Header targeting gateway causes MustUnderstand at ultimate receiver | Misunderstood role/actor or routing path | SOAP 1.1 actor, SOAP 1.2 role, intermediary behavior |
| SOAP 1.1 `mustUnderstand=true` fails to parse as expected | Wrong lexical value for SOAP version | SOAP 1.1 uses `0`/`1`; SOAP 1.2 uses boolean lexical values |
| SOAP 1.2 request reports `VersionMismatch` | Server/message factory does not support SOAP 1.2 | Envelope namespace, factory configuration, WSDL binding |
| SOAP 1.1 `Client` Fault confused with SOAP 1.2 `Sender` Fault | String/code check ignores SOAP version | Inspect QName/Code value in the respective version |
| Client receives HTTP 500 without SOAP Fault | HTTP/proxy/server error outside SOAP layer | Response Content-Type/body, proxy logs, transport trace |
| MustUnderstand Fault lacks application detail | Protocol fault generated by SOAP dispatcher | Expected behavior; do not demand app detail if SOAP spec doesn't require it |
| `faultstring` language change breaks tests | Test coupled to unstable wording | Assert QName/category/Detail; assert text only when required |
| SOAP Fault leaks stack trace | Resolver copies exception message/stack into reason/detail | Public fault mapping, redaction, generic reasons |
| Custom Detail fails to unmarshal | QName/schema/package/JAXB context mismatch | Detail XSD, namespace, elementForm, generated JAXB model |
| `SoapHeaderElement` not found despite visible XML | Different header namespace URI, parser/message factory mismatch | Full QName, SOAP version, namespace declarations |
| Duplicate headers silently read first element only | Helper returns first match | Count elements and enforce cardinality |
| Nil header treated as empty string | Not distinguishing `xsi:nil`, absent, and empty | XSD nillability, SOAP DOM/JAXB mapping, app policy |
| MustUnderstand test via `withPayload` never triggers | Request creator only populates Body, omitting desired Header | Use `withSoapEnvelope(Source)` |
| Response header test fails to compile | Wrong `soapHeader` overload | Spring-WS 4.1.4 API `soapHeader(QName)` |
| Security signature passes yet tenant changed | Tenant header excluded from signed parts / identity binding | WSS4J signed parts, signature coverage, security ordering |
| Invalid tenant returns MustUnderstand Fault | Confused an understood header with an unknown mandatory header | Return application/security Fault for invalid content |
| Fault resolver misses exception | Exception thrown before endpoint/resolver, or wrong resolver order/context | Dispatcher logs, resolver registration/order, SOAP runtime layer |
| MustUnderstand bypasses `SoapFaultMappingExceptionResolver` | SOAP dispatcher raises protocol fault before endpoint exception resolver | Test response matcher directly; don't assume resolver handles it |
| Fault Detail missing after endpoint exception | Resolver only populates top-level code/reason | Custom resolver or JAXB detail mapper |
| `MockWebServiceClient` passes yet HTTP endpoint fails | Mock bypasses servlet/container/proxy/TLS | HTTP integration test against running server |

### 15.1. Layered investigation workflow

```text
1. Was the expected SOAP Envelope received?
   -> check SOAP 1.1/1.2 namespace and message factory.

2. Did the Header parse with the right QName and attributes?
   -> check namespace URI, local name, mustUnderstand lexical value.

3. Which role/actor does the Header target?
   -> check endpoint invocation chain and SOAP node role.

4. Does a SoapEndpointInterceptor understand the header?
   -> check understands(QName) and interceptor registration.

5. Were security and header semantics actually enforced?
   -> check WSS4J, signature coverage, business context.

6. Did the Fault originate in protocol, security, payload, or business logic?
   -> check Fault QName/Code/Detail and safe logs.

7. Were there any side effects before the Fault?
   -> check endpoint/service invocations, transactions, and outbox.
```

### 15.2. Distinguishing protocol errors from application errors

**Protocol MustUnderstand:** the node cannot process a mandatory header block targeted at itself. The SOAP dispatcher can return a Fault before any endpoint runs.

**Application validation:** the node understands the header, yet its value is invalid, unauthorized, or missing. This is an application/security policy failure requiring the corresponding Fault category/detail.

**Transport failure:** no valid SOAP message/response exists. This is not a SOAP Fault, even if HTTP status is 500.

## 16. Hands-on exercises with answers

### Exercise 1. Does an unknown header always cause a MustUnderstand Fault?

A request carries `trace:NewContext`, which the server does not recognize.

**Answer:** No. You must check whether `mustUnderstand` is enabled and whether it targets the current node's role/actor. Unknown optional headers may be ignored per policy.

### Exercise 2. Which values does SOAP 1.1 use for mustUnderstand?

**Answer:** `0` or `1`. `1` is mandatory; `0` or omitted is optional. Never send SOAP 1.2-style `true/false`.

### Exercise 3. Which values does SOAP 1.2 use?

**Answer:** Boolean lexical values such as `true/false` (and valid XML Schema boolean forms). Use the matching SOAP 1.2 Envelope namespace and message factory.

### Exercise 4. A `mustUnderstand=true` header targets another intermediary

The ultimate receiver does not assume that role and does not understand the header.

**Answer:** It must not emit a MustUnderstand Fault simply for not understanding it. Check role/actor targeting; the current node is not the recipient of that block.

### Exercise 5. Same local name, different namespace

`a:TenantContext` and `b:TenantContext` share the same local name but have different namespace URIs.

**Answer:** Two distinct QNames. Never match headers by local name or prefix; use `QName(namespace URI, local part)`.

### Exercise 6. Is EndpointInterceptor enough to mark a header as understood?

**Answer:** Not automatically. In Spring-WS SOAP dispatching, `SoapMessageDispatcher` inspects `SoapEndpointInterceptor` instances and calls `understands(SoapHeaderElement)` to evaluate mandatory headers. A plain interceptor can read headers, yet does not declare supported semantics through that mechanism.

### Exercise 7. Does `understands(...)` returning true mean the header is valid?

**Answer:** No. It only declares that the interceptor understands the QName/semantics. `handleRequest` must still validate contents, verify trust/authorization, cardinality, and policy.

### Exercise 8. SOAP 1.1 Fault codes Client and Server

**Answer:** `Client` indicates a sender/request error that must be fixed before retrying. `Server` indicates a server-side processing error; retry only when operation, outcome, and idempotency policies permit.

### Exercise 9. SOAP 1.2 Sender and Receiver

**Answer:** `Sender` corresponds to a sender-side message/request error; `Receiver` is a receiver-side processing error. They are standard SOAP 1.2 top-level `Code` values, not arbitrary text.

### Exercise 10. When does a VersionMismatch Fault occur?

**Answer:** When the Envelope SOAP version/namespace is unsupported by the processing node. This differs from a wrong payload QName inside the SOAP Body.

### Exercise 11. What is DataEncodingUnknown?

**Answer:** A SOAP 1.2 Fault code raised when the encoding style is unrecognized or unsupported. Align the encoding profile; never map it to a business `OrderNotFound`.

### Exercise 12. Is a SOAP Fault the same as HTTP status 500?

**Answer:** No. A SOAP Fault is an error structure inside the SOAP Body; HTTP status is transport behavior. You may receive HTTP 500 alongside a SOAP Fault, yet an HTTP 500 from a proxy may contain no SOAP Envelope at all.

### Exercise 13. Should `faultstring` be used as a business error code?

**Answer:** No. Text can change language or wording. Use Fault QNames/`Code`/`Subcode` and a versioned, machine-readable Detail.

### Exercise 14. Why never put raw exception messages into `faultstring`?

**Answer:** It can leak SQL, hostnames, file paths, tokens, PII, or internal details. Use a stable public reason; log stack traces to access-controlled internal channels.

### Exercise 15. How does an unknown mandatory header differ from an invalid tenant value?

**Answer:** An unrecognized mandatory header QName triggers a MustUnderstand Fault. A recognized header QName with an invalid tenant triggers an application/security Fault.

### Exercise 16. Why must MustUnderstand tests use a full SOAP Envelope?

**Answer:** `withPayload` supplies only the Body; `mustUnderstand` lives in the SOAP Header. Use `RequestCreators.withSoapEnvelope(Source)` to test headers, roles, and SOAP versions accurately.

### Exercise 17. What parameter does `ResponseMatchers.soapHeader` take in Spring-WS 4.1.4?

**Answer:** `soapHeader(QName)` checks header presence by QName. To assert values, use XPath or a custom `ResponseMatcher`.

### Exercise 18. Which test matcher asserts a MustUnderstand Fault?

**Answer:** `ResponseMatchers.mustUnderstandFault()`. Never rely solely on `faultstring`, since wording and language can change.

### Exercise 19. Why does Fault Detail need an XSD?

**Answer:** Detail is a machine-readable contract between provider and consumer. XSD stabilizes QNames, fields, and types, and supports generated JAXB clients.

### Exercise 20. Should a non-existent tenant return a MustUnderstand Fault?

**Answer:** No. The server understands the header, yet its value/identity is invalid; return an application/security Fault per contract.

### Exercise 21. WS-Security signs the Body but does not sign `TenantContext`

**Answer:** The tenant header can be tampered with while the Body signature stays valid. If business logic derives tenant context from this header, security policy must sign it or bind it to a trusted identity.

### Exercise 22. An interceptor deletes a header before WSS4J verifies it

**Answer:** This can break signature reference verification or create a bypass. Never consume or mutate headers before security processing if the verifier or downstream components still need them.

### Exercise 23. Mock tests pass yet real HTTP requests fail

**Answer:** `MockWebServiceClient` tests the Spring-WS message/endpoint flow, not servlet/container/network/TLS integration. Test against a real HTTP server and inspect status codes, content types, and SOAP envelopes/faults.

### Exercise 24. An unknown mandatory header is rejected by the dispatcher; should the endpoint service be called?

**Answer:** No. `SoapMessageDispatcher` checks targeted mandatory headers prior to endpoint invocation; tests must verify the business service is never called and produces no side effects.

## 17. Server acceptance checklist

| Category | Check |
| --- | --- |
| SOAP version | Does the server support SOAP 1.1, SOAP 1.2, or both? Do message factory and WSDL binding match? |
| Envelope | Is the Envelope namespace right; does the parser reject mismatched versions? |
| Header QName | Matched by namespace URI + local name, never prefix? |
| Header cardinality | Singleton vs repeatable defined; duplicates tested? |
| Optional/required | Absent, empty, nil, and malformed distinguished? |
| `mustUnderstand` | SOAP 1.1 uses `0`/`1`; SOAP 1.2 uses valid boolean lexical values? |
| Role/actor | Default role, `next`, `none`, `ultimateReceiver`, and custom roles handled properly? |
| Dispatcher | Using real SOAP dispatcher; does endpoint mapping build the chain with the right role? |
| `SoapEndpointInterceptor` | Mandatory headers matched by `understands(...)` on exact QName? |
| Header semantics | Does `handleRequest` actually enforce semantics rather than just claiming understood? |
| Security order | Does WSS4J verify before the app trusts tenant/partner context? |
| Signature coverage | Headers/Body used in authorization/routing signed when required by policy? |
| Schema validation | Payloads and Fault Details validated against the exact XSD version? |
| Exception mapping | `Sender`/`Client`, `Receiver`/`Server`, and custom Fault mappings stable? |
| Fault code | SOAP 1.1/1.2 code/subcode accurate; tested by QName/value? |
| Fault reason | Public text concise without leaking internal exceptions? |
| Fault Detail | QName/schema/code/`requestId` consistent, free of secrets and stack traces? |
| Security rejection | Invalid signatures/tokens/tenants never invoke the business service? |
| Side effects | MustUnderstand/validation Faults never write data or publish bad events? |
| Mock tests | `MockWebServiceClient` tests full Envelopes for headers and Faults? |
| Integration tests | Real HTTP server tests content type, status, SOAP version, and TLS? |
| Compatibility | Existing consumers handle Fault QNames/Details per contract? |
| Observability | Fault category, request ID, and header QName logged safely? |
| Privacy | Never log SOAP Bodies, header credentials, signatures, tokens, or raw PII? |
| Documentation | WSDL, Header/Fault Detail XSDs, and partner profiles versioned? |

### 17.1. Minimum pre-release test matrix template

```text
SOAP 1.1:
  known optional header                 -> normal response
  known mandatory header + understands  -> normal response
  unknown mandatory to server           -> MustUnderstand Fault
  unknown optional to server            -> ignore or contract policy
  mandatory header for other actor      -> no local MU fault
  wrong envelope version                -> VersionMismatch
  bad application header value          -> application Fault

SOAP 1.2:
  repeat the applicable cases using SOAP 1.2 envelope,
  role, boolean lexical value and Fault structure.

Security:
  valid signature / signed header       -> accept
  tampered signed header                -> security Fault
  unsigned protected header             -> reject
  wrong tenant                          -> application/security Fault

Side effects:
  every rejected message                -> no business commit
```

### 17.2. Sample Fault contract inventory

```text
Operation: GetOrder
SOAP versions: 1.1 / 1.2

Protocol faults:
  VersionMismatch
  MustUnderstand

Application faults:
  {urn:example:orders:fault:v1}OrderNotFound
  {urn:example:orders:fault:v1}InvalidTenant

Server faults:
  Receiver/Server for unexpected/internal failure

Fault Detail:
  XSD version: ...
  root QName: ...
  public code: ...
  requestId: optional

Sensitive data excluded:
  stack traces, SQL, tokens, passwords, private key material
```

## 18. Summary

SOAP server testing must verify both the payload and the **message processing contract**:

- SOAP Headers are identified by QName and governed by role/actor, `mustUnderstand`, and cardinality rules.
- SOAP 1.1 uses `actor` and lexical `0`/`1` for `mustUnderstand`; SOAP 1.2 uses `role` and boolean lexical values.
- A mandatory header only needs to be processed by nodes targeted by that header block.
- Spring-WS `SoapMessageDispatcher` evaluates mandatory headers for the endpoint's role; `SoapEndpointInterceptor.understands(...)` declares which header QNames an interceptor supports.
- `understands(...)` does not replace content validation or origin authentication; application and security processing must still execute properly.
- SOAP 1.1 Faults use `faultcode`/`faultstring`/`faultactor`/`detail`; SOAP 1.2 uses `Code`/`Value`/`Subcode`, `Reason`/`Text`, `Node`, `Role`, and `Detail`.
- `MustUnderstand`, `VersionMismatch`, `Sender`/`Client`, `Receiver`/`Server`, and `DataEncodingUnknown` are distinct protocol categories; application Faults need contract-defined custom QNames/details.
- A SOAP Fault is not synonymous with an HTTP status code or transport/TLS error.
- `MockWebServiceClient` with `withSoapEnvelope(...)` is well suited for testing server headers and Faults; HTTP integration tests are still required to prove real transport behavior.
- Never allow invalid headers or security contexts to cause side effects; never leak stack traces or secrets in Faults or logs.

### Processing model to remember

```text
Incoming SOAP bytes
      |
      v
Parse Envelope + SOAP version
      |
      v
Resolve endpoint invocation chain and roles
      |
      v
Process targeted mustUnderstand headers
      |
      +--> no SoapEndpointInterceptor understands
      |        -> MustUnderstand Fault
      |
      v
WS-Security validation / signed-parts
      |
      v
Application header validation
      |
      v
XSD / JAXB / endpoint / business authorization
      |
      +--> protocol / security / application exception
      |        -> SOAP Fault with correct code/detail
      |
      v
Response + response security
```

**Practical rule:** a header is only truly "understood" when the right SOAP node takes responsibility for it and its application semantics are actually enforced. A Fault is only helpful when it uses the right SOAP version, stable code/details, and leaks no internal information.

### References

- [Spring Web Services 4.1.4 — Reference Documentation, Server-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/).
- [Spring-WS 4.1.4 — SoapMessageDispatcher API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/SoapMessageDispatcher.html).
- [Spring-WS 4.1.4 — SoapEndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/SoapEndpointInterceptor.html).
- [Spring-WS 4.1.4 — ResponseMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatchers.html).
- [Spring-WS 4.1.4 — RequestCreators API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/RequestCreators.html).
- [Spring-WS 4.1.4 — SoapFaultMappingExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html).
- [W3C — SOAP 1.1: Header and Fault](https://www.w3.org/TR/soap11/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12/).
- [W3C — SOAP 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).

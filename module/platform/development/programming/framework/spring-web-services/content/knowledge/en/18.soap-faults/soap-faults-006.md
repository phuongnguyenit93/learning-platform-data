# `SimpleSoapExceptionResolver` and Controlling Disclosed Information

## 1. The Problem: How Internal Errors Leak Through SOAP Faults

In a **contract-first** SOAP service built with **Spring Web Services (Spring-WS)**, a client sends `GetOrderRequest` to read an order status. An error may stem from bad input data, a nonexistent order, missing permissions, a dropped database connection, or a programming bug. The server must return a response that lets the client handle the failure properly, yet **must never disclose details meant strictly for internal systems**.

Suppose a repository throws an exception containing:

```text
SQLState 28000: authentication failed for user orders_prod
on jdbc:postgresql://db-internal:5432/orders
```

If `exception.getMessage()` accidentally becomes the `faultstring` of the SOAP response, partners can see internal hostnames, database usernames, and implementation details. When errors carry personal data, tokens, SQL queries, or file paths, the impact is even worse.

Spring-WS provides **`SimpleSoapExceptionResolver`** as a basic mechanism for turning exceptions into SOAP Faults. That very simplicity makes it useful for learning error flows or serving as a controlled fallback, yet requires caution before using it as the **default internet-facing error publisher**.

This lesson belongs to the **SOAP Fault** chapter of the `SPRING_WEB_SERVICES` module. The goal is to understand `SimpleSoapExceptionResolver`, responsibilities for controlling **fault code, reason/faultstring, detail, HTTP response, and logs**, and how to combine resolvers to protect XSD/WSDL contracts and SOAP client interoperability.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish SOAP Faults from HTTP errors and internal Java exceptions.
2. Explain the role of `SimpleSoapExceptionResolver` inside the Spring-WS pipeline.
3. Identify sensitive data at risk of leaking through fault text or fault detail.
4. Design **client-visible** error disclosure rules distinct from internal diagnostic data.
5. Configure known errors via `SoapFaultMappingExceptionResolver` or equivalent, and build a **safe fallback** for unclassified errors.
6. Distinguish SOAP 1.1 `Client/Server` from SOAP 1.2 `Sender/Receiver`.
7. Write internal logs linked via correlation ID without exposing stack traces, SQL, or secrets to partners.
8. Write tests verifying real SOAP Faults rather than only checking Java exceptions.

## 2. Three Error Layers That Must Not Be Equated

```mermaid
flowchart TD
    C["SOAP client"] --> T["HTTP(S) / TLS / reverse proxy"]
    T --> S["MessageDispatcherServlet"]
    S --> M["SOAP message factory"]
    M --> D["MessageDispatcher + EndpointMapping"]
    D --> I["EndpointInterceptor / JAXB adapter"]
    I --> E["@Endpoint + OrderService"]
    E --> X{"Exception?"}
    X -->|"No"| R["Normal SOAP response"]
    X -->|"Yes, within resolver scope"| ER["EndpointExceptionResolver chain"]
    ER --> F["SOAP Fault if resolved"]
    T -->|"Blocked before SOAP"| H["HTTP/transport error, not necessarily SOAP"]
    X -->|"Unresolved"| U["Unresolved error / transport handling"]
```

| Layer | Example | What the client may receive |
| --- | --- | --- |
| **Transport/HTTP** | TLS handshake failure, proxy returns 502, HTTP 401 from filter | HTTP error, connection exception, or non-SOAP body |
| **SOAP protocol** | Wrong Envelope version, unhandled `mustUnderstand` | Protocol SOAP Fault when the node can produce one |
| **Application/endpoint** | Order not found, validation or service throws exception | Contracted SOAP Fault if handled by resolver/interceptor |

Not every `RuntimeException` passes through `SimpleSoapExceptionResolver`. Exceptions can arise **before endpoint mapping** or outside the dispatcher—such as TLS failures, servlet routing, HTTP authentication, and certain XML parsing errors. When troubleshooting, identify **which layer** threw the error before tuning fault resolvers.

### 2.1. A Java Exception Is Not a SOAP Fault

```text
OrderRepository.findById(...)
   -> SQLException / DataAccessException
   -> Exception in service/endpoint
   -> Handled by EndpointExceptionResolver?
         yes -> SoapFault in SOAP response
         no  -> error propagates per server configuration
```

An exception is an event inside the Java process. A SOAP Fault is a **SOAP-specification XML message** sent to the caller. Translating an exception into a Fault is a **contract, security, and operational decision**, not merely "serialize the exception to XML".

### 2.2. HTTP Status Alone Does Not Prove a SOAP Fault

A SOAP 1.1 Fault over HTTP typically accompanies `500 Internal Server Error` per the SOAP 1.1 HTTP binding. However, HTTP 500 can also come from a gateway, container, or application failure that produced no SOAP Envelope:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/html

<html><body>Gateway error</body></html>
```

This is **not** a SOAP Fault. Clients must inspect HTTP status, `Content-Type`, and XML Envelope/Fault; servers must log transport errors separately from SOAP application errors.

## 3. What Can a SOAP 1.1 Fault Disclose?

A SOAP Fault is an element inside the SOAP Body. SOAP 1.1 example for an invalid request:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid request</faultstring>
            <detail>
                <err:OrderError
                    xmlns:err="urn:example:orders:fault:v1">
                    <err:code>INVALID_ORDER_ID</err:code>
                    <err:requestId>req-42</err:requestId>
                </err:OrderError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In SOAP 1.1:

| Component | Role | Risk if misused |
| --- | --- | --- |
| `faultcode` | SOAP-level error classification, e.g., `Client`, `Server` | Misclassification triggers improper client retries |
| `faultstring` | Human/app-readable description at an appropriate level | **Leaks exception messages**, hostnames, file paths, SQL queries |
| `faultactor` | Optional, identifies SOAP node raising Fault | Exposes unnecessary internal topology/identifiers |
| `detail` | Optional, holds contracted application fault details | Leaks PII/secrets or internal structures |

Never put Java exception classes, Java stack traces, SQL statements, or raw request payloads inside `detail`. If clients need structured error codes, **design an XSD for fault details** so only approved fields are published.

### 3.1. `Client` and `Server` in SOAP 1.1

- `soap:Client` usually points to an issue with the sent message or contract conformance—such as missing required fields, bad payloads, or parameters the client must fix.
- `soap:Server` usually indicates the node could not finish processing due to server-side conditions, such as transient infrastructure outages.

These are **SOAP-level classifications**, not replacements for specific business error codes. Depending on API policy, `OrderNotFound` might be modeled as a Client Fault or another documented business code; consistency is key for clients.

**Avoid guessing:** a Client Fault does not prove zero partial processing occurred; a Server Fault does not prove retrying is safe. For side-effecting operations, retry safety depends on idempotency and transaction state.

### 3.2. SOAP 1.2 Uses a Different Fault Structure

SOAP 1.2 uses the Envelope namespace:

```text
http://www.w3.org/2003/05/soap-envelope
```

A corresponding Fault looks like:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:err="urn:example:orders:fault:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Invalid request</env:Text>
            </env:Reason>
            <env:Detail>
                <err:OrderError>
                    <err:code>INVALID_ORDER_ID</err:code>
                    <err:requestId>req-42</err:requestId>
                </err:OrderError>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Sender`/`Receiver` instead of SOAP 1.1's `Client`/`Server`; `Code`/`Reason`/`Detail` also differ from `faultcode`/`faultstring`/`detail`. Never combine a SOAP 1.2 Fault body with a SOAP 1.1 Envelope or media type.

| Aspect | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common Fault codes | `Client` / `Server` | `Sender` / `Receiver` |
| Description | `faultstring` | `Reason/Text` with `xml:lang` |
| Application details | `detail` | `Detail` |
| Typical HTTP `Content-Type` | `text/xml` | `application/soap+xml` |

`SimpleSoapExceptionResolver` and Spring-WS resolvers operate through **SOAP abstractions**; generating Faults matching the right SOAP version depends on the message factory/transport and stack configuration. Always test against the exact SOAP version published in the WSDL.

## 4. What Is `SimpleSoapExceptionResolver`?

Spring-WS provides the class:

```java
org.springframework.ws.soap.server.endpoint.SimpleSoapExceptionResolver
```

It is a simple `EndpointExceptionResolver`: it handles exceptions passed to resolvers by the dispatcher by generating a SOAP Fault—typically with a **Server/Receiver** fault code and using the **exception message** as the Fault description per default implementation behavior.

Points requiring special attention:

1. It does not automatically classify business exceptions into distinct error codes.
2. It does not understand your XSD/WSDL fault detail contract simply from an exception.
3. If the exception message holds sensitive details, copying it into fault text **discloses internal info to clients**.
4. It does not convert TLS/proxy/servlet errors outside the SOAP dispatcher into Faults.
5. As a broad resolver, if evaluated before specialized resolvers, it can consume exceptions too early and prevent detailed mappings from running.

**Do not interpret "Simple" as "automatically safe".** It simply streamlines converting exceptions into Faults; content disclosure policy remains the application's responsibility.

### 4.1. Illustrative Basic Configuration

The example below suits learning environments or systems where exception messages are already strictly controlled:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.ws.soap.server.endpoint.SimpleSoapExceptionResolver;

@Configuration
public class SimpleFaultConfiguration {

    @Bean
    public SimpleSoapExceptionResolver simpleSoapExceptionResolver() {
        SimpleSoapExceptionResolver resolver =
            new SimpleSoapExceptionResolver();

        resolver.setOrder(Ordered.LOWEST_PRECEDENCE);
        return resolver;
    }
}
```

Giving it lowest order in the resolver chain **yields priority** to higher-precedence specialized resolvers, provided they are registered. Still, if an earlier resolver sets a broad default Fault handling every exception, a trailing `SimpleSoapExceptionResolver` may never run.

**Production warning:** this example **does not redact `faultstring`**. Do not deploy it to the internet simply because it compiles. Review exception messages, resolver order, security, and fault contracts before using.

### 4.2. Fault-Creation Flow from Exceptions

```mermaid
flowchart TD
    A["@Endpoint / adapter: exception"] --> B["MessageDispatcher error handling"]
    B --> C{"Handled by earlier EndpointExceptionResolver?"}
    C -->|"Yes"| D["SOAP Fault built by specialized resolver"]
    C -->|"No"| E["SimpleSoapExceptionResolver"]
    E --> F["SOAP Fault from exception"]
    F --> G["SOAP response sent over transport to client"]
    D --> G
```

This is a logical model for **the branch where resolvers are invoked**. Not every pre-mapping failure or interceptor exception follows this exact chain; verify the error paths of your actual Spring-WS version.

### 4.3. Risk of Exposing Exception Messages Directly

Suppose code writes:

```java
throw new IllegalStateException(
    "DB connection to db-internal:5432 failed; " +
    "user=orders_prod; orderId=ORD-100"
);
```

If the resolver returns `ex.getMessage()` to the client, partners may receive:

```xml
<soap:Fault
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <faultcode>soap:Server</faultcode>
    <faultstring>
        DB connection to db-internal:5432 failed;
        user=orders_prod; orderId=ORD-100
    </faultstring>
</soap:Fault>
```

This is an **illustrative example of the consequence**, not a claim about byte-for-byte serialization across all resolver versions. In practice, Fault sits inside SOAP Body/Envelope and whitespace/namespaces may vary. The issue here is **error content**, not XML prefixes.

### 4.4. Changing Exception Messages Alone Does Not Make a Good Error Contract

A team might avoid leaking hostnames by changing every exception message to "Error". That reduces leaks yet fails to solve:

- Clients needing to distinguish bad input from transient server glitches.
- Clients needing stable business error codes for branching.
- Fault details needing to conform to published XSD/WSDL contracts.
- Internal logs needing root causes for debugging.
- Side-effecting operations needing retry/idempotency rules.

Good design separates the **public error contract** from **internal exception diagnostics**, rather than ad hoc tweaking of exception strings.

## 5. Disclosure Rules: Public Faults vs. Internal Diagnostics

For reliable enterprise integration, each error should have **two representations**:

- **Public representation:** short description, stable error code, and only the data clients genuinely need to fix requests or contact support.
- **Internal representation:** exception class, stack trace, root cause, query context, dependency calls, timings, and technical metadata for operations, protected by access controls on logs/tracing.

Example:

| Information | Send in partner SOAP Fault? | Keep in internal logs/tracing? |
| --- | --- | --- |
| `errorCode=ORDER_NOT_FOUND` | Yes, if contract permits | Yes |
| `requestId=req-42` | Yes, if it carries no secret data | Yes |
| "Order not found" | Yes, unless it creates a policy-disallowed enumeration leak | Yes |
| Exception class `DataAccessResourceFailureException` | No | Yes |
| Database host `db-internal:5432` | No | Yes when needed, in protected logs |
| Full SQL statement | No | Only if policy allows and after redaction |
| Passwords, bearer tokens, private keys | **No** | **Never log** |
| Java stack trace | No | Yes in controlled internal error logs |
| Raw SOAP Body with PII | No | Do not log by default; capture only per security policy |
| Transaction/idempotency status | Minimal code/status per contract if applicable | Safe detailed record |

### 5.1. Useful Public Fields

A controlled Fault contract might publish:

```text
faultCode     = soap:Server or soap:Client
faultString   = "Unable to process request"
detail.code   = INTERNAL_ERROR
detail.requestId = req-42
```

For a clearly classified error:

```text
faultCode     = soap:Client
faultString   = "Invalid request"
detail.code   = INVALID_ORDER_ID
detail.requestId = req-43
```

Clients can route handling on **stable `detail.code`**; `faultstring`/`Reason` should stay descriptive for humans/diagnostics, never acting as a logic key since languages and wording can change.

### 5.2. Do Not Treat `requestId` as a Password or Token

`requestId` helps support teams correlate logs, yet it is not a credential and must never grant access to sensitive data on its own. Make sure to:

- Generate collision-resistant IDs using appropriate rules.
- Bound length, characters, and trust when accepting client-supplied IDs.
- Never embed private identifiers or PII inside IDs.
- Protect logs and lookup APIs behind authentication/authorization.

### 5.3. Use Stable Error Codes Instead of Java Exception Names

**Avoid:**

```xml
<err:code>org.springframework.dao.DataIntegrityViolationException</err:code>
```

That is an implementation detail that can change during refactoring or framework upgrades.

**Use** contracted codes instead:

```xml
<err:code>ORDER_CONFLICT</err:code>
```

Then define a mapping table in the service between business exception categories and public codes. One internal exception can still have multiple underlying causes the client never needs to see.

### 5.4. Should Every Error Return the Same Message?

Not every error should say "Internal error". A request missing `orderId` can safely return `INVALID_ORDER_ID` without exposing secrets. Conversely, database, filesystem, configuration, or library failures should return a generic Fault to avoid disclosing topology and secrets.

Reasonable classification policy:

| Category | Suggested public Fault | Why? |
| --- | --- | --- |
| XSD-invalid XML | `INVALID_REQUEST` | Client fixes formatting |
| Missing required field | `MISSING_FIELD` or `INVALID_REQUEST` | Client fixes data |
| Order does not exist | `ORDER_NOT_FOUND` if policy permits | Client can adjust request |
| Unauthorized order access | `ACCESS_DENIED` or generic message per policy | Avoids revealing another tenant's resource |
| Order in state disallowing cancel | `ORDER_CONFLICT` | Client handles business state |
| Transient database/queue failure | `SERVICE_UNAVAILABLE` or `INTERNAL_ERROR` | Hides infrastructure; client follows retry policy |
| `NullPointerException`/code bug | `INTERNAL_ERROR` | Avoids leaking classes, stack traces |
| Invalid XML security/WS-Security | Security Fault per profile/contract | Avoids leaking sensitive auth internals |

These codes are **illustrative API-defined codes**, not standard SOAP Fault codes. They can live inside `detail` if contracted; they never replace `soap:Client`/`soap:Server` or `env:Sender`/`env:Receiver`.

## 6. Contract-First: Defining Fault Detail in XSD/WSDL

SOAP Fault carries protocol metadata, while **business Fault detail** should be designed in XSD so clients can handle it reliably.

### 6.1. Sample XSD for `OrderError`

Suppose `src/main/resources/xsd/order-errors.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:err="urn:example:orders:fault:v1"
    targetNamespace="urn:example:orders:fault:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderErrorCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="INVALID_REQUEST"/>
            <xs:enumeration value="ORDER_NOT_FOUND"/>
            <xs:enumeration value="ORDER_CONFLICT"/>
            <xs:enumeration value="ACCESS_DENIED"/>
            <xs:enumeration value="INTERNAL_ERROR"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="OrderErrorType">
        <xs:sequence>
            <xs:element name="code"
                        type="err:OrderErrorCodeType"/>
            <xs:element name="requestId"
                        type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="OrderError"
                type="err:OrderErrorType"/>
</xs:schema>
```

In this example, `OrderError` has **global element QName `{urn:example:orders:fault:v1}OrderError`**. It describes an **application fault detail**, not a replacement for `soap:Fault`/`env:Fault`.

Notice there are no `stackTrace`, `sql`, `internalHostname`, or `exceptionClass` fields. That is deliberate: those belong to internal diagnostics, not the public contract.

### 6.2. WSDL 1.1 Excerpt Describing the Fault

Example where a `GetOrder` operation publishes a Fault message:

```xml
<!-- Excerpt; assumes wsdl/soap/tns/err prefixes are declared
     and the OrderError XSD is imported in wsdl:types. -->

<wsdl:message name="GetOrderFault">
    <wsdl:part name="detail" element="err:OrderError"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault name="OrderFault"
                    message="tns:GetOrderFault"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
        <wsdl:fault name="OrderFault">
            <soap:fault name="OrderFault" use="literal"/>
        </wsdl:fault>
    </wsdl:operation>
</wsdl:binding>
```

This is a **WSDL excerpt**, lacking `definitions`, `types`, XSD imports, `service`, and other input/output messages required to run standalone. The `soap:operation/@soapAction` value is also illustrative; partners must read the value from the live WSDL.

### 6.3. Declaring a Fault in WSDL Does Not Auto-Emit Accurate Runtime Detail

Merely publishing `wsdl:fault` and XSD does not make Spring-WS automatically turn every Java exception into `OrderError`. The application still needs to:

1. Classify exceptions into public error codes.
2. Create a SOAP Fault matching the SOAP version.
3. Attach `OrderError` inside `detail` when contracted.
4. Ensure namespaces, element order, and data conform to the XSD.
5. Test with WSDL-generated clients and independent clients.

`SimpleSoapExceptionResolver` is great for demonstrating the Fault mechanism, yet **never builds `OrderError` from WSDL on its own**. Structured fault details require a custom resolver, appropriate mapping mechanism, or dedicated Fault-building logic.

### 6.4. Compatibility When Changing Error Codes

If the XSD uses an enum `OrderErrorCodeType`, adding `PAYMENT_PENDING` can prevent older JAXB clients from unmarshalling or cause unexpected handling depending on runtime. Error-code versioning must therefore be managed just like request/response schemas.

Changing the Fault detail QName, namespace, or required fields can break clients. Never test only happy-path requests while ignoring error payloads.

## 7. Classify Exceptions Before Choosing a Resolver

Separate **expected business exceptions** from **unexpected technical failures**.

Domain exception examples:

```java
public final class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException() {
        super("Order not found"); // Minimal internal description.
    }
}

public final class InvalidOrderRequestException
        extends RuntimeException {
    public InvalidOrderRequestException() {
        super("Invalid order request");
    }
}
```

These are separate classes; in real Java projects place each public top-level class in its own file. When calling services, technical failures can wrap the cause:

```java
try {
    return repository.findOrder(orderId);
} catch (DataAccessException e) {
    throw new OrderStorageException(
        "Order storage is unavailable", e
    );
}
```

The second snippet is an **application code fragment**, assuming `repository`, `DataAccessException`, and `OrderStorageException` are properly defined/imported. The root cause `e` can go into secure logs, **never serialized raw into a SOAP Fault**.

### 7.1. An Exception Can Carry Public Metadata Alongside an Internal Cause

Conceptual example:

```java
public final class PublicOrderFaultException
        extends RuntimeException {

    private final String errorCode;

    public PublicOrderFaultException(
            String errorCode,
            String publicMessage,
            Throwable cause) {
        super(publicMessage, cause);
        this.errorCode = errorCode;
    }

    public String getErrorCode() {
        return errorCode;
    }
}
```

With this model:

- `errorCode` and `publicMessage` must come from a reviewed public catalog.
- `cause` is strictly for internal logging/tracing.
- `SimpleSoapExceptionResolver` will not automatically read `getErrorCode()` to build `detail`; a dedicated resolver/mechanism is needed.
- Prevent constructing this exception directly from unsanitized client-controlled strings.

### 7.2. Why Not Catch Everything and Return `ex.toString()`?

`ex.toString()` usually includes both the class name and message. `Throwable.getStackTrace()` can expose source paths, methods, and library structure. That data:

- Is unstable for clients.
- Does not belong to the XSD/WSDL contract.
- Can reveal system paths and architecture.
- Can leak sensitive info via exception messages/causes.

It belongs in **controlled internal logs**, not in `faultstring` or public `detail`.

## 8. Resolver Strategy: Known Errors and a Safe Fallback

A clean architecture:

```mermaid
flowchart TD
    A["Exception in endpoint/adapter"] --> M{"Reviewed exception mapping exists?"}
    M -->|"Yes"| K["Stable SOAP Fault code/message"]
    M -->|"No"| U["Safe fallback"]
    K --> D["Schema-compliant public Fault detail if needed"]
    U --> G["Generic Fault INTERNAL_ERROR + requestId"]
    K --> L["Write correlated internal log"]
    U --> L
    D --> R["SOAP Fault response"]
    G --> R
```

### 8.1. Using `SoapFaultMappingExceptionResolver` for Known Errors

Spring-WS provides `SoapFaultMappingExceptionResolver` to map exception classes to `SoapFaultDefinition` via configuration. An illustrative setup with **static, vetted messages**:

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class PublicFaultMappingConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver publicFaultResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
            OrderNotFoundException.class.getName(),
            "CLIENT,Order not found"
        );
        mappings.setProperty(
            InvalidOrderRequestException.class.getName(),
            "CLIENT,Invalid request"
        );

        resolver.setExceptionMappings(mappings);
        resolver.setOrder(0);
        return resolver;
    }
}
```

Mapping strings like `"CLIENT,..."` follow `SoapFaultDefinition`'s standard parser syntax in Spring-WS; verify against docs and test with your **actual Spring-WS version**, especially regarding SOAP version and locale. More important than syntax is that **every client-visible message is intentional**, never copied from raw exceptions.

These mappings only build Fault-level messages; if XSD `OrderError` is needed in `detail`, add controlled detail-generation/resolver logic. This configuration also leaves unmapped exceptions unhandled unless an appropriate fallback resolver exists.

### 8.2. Generic Default Fault Inside the Mapping Resolver

If you want one mapping resolver to handle unclassified errors as well, configure a default `SoapFaultDefinition`:

```java
SoapFaultDefinition fallback = new SoapFaultDefinition();
fallback.setFaultCode(SoapFaultDefinition.SERVER);
fallback.setFaultStringOrReason(
    "Unable to process request. Please provide the transaction ID to support."
);

resolver.setDefaultFault(fallback);
```

This snippet attaches to **the corresponding resolver bean**, not a standalone Java class. If this default Fault catches every exception, a trailing `SimpleSoapExceptionResolver` in the chain may **never execute**. That is desirable when avoiding accidental raw message exposure from the simple resolver.

If you need to include a `requestId` inside XSD fault detail, you need a resolver that builds `detail`; the `SoapFaultDefinition` snippet above does not auto-populate `requestId`.

### 8.3. Never Give the Simple Resolver Higher Precedence Than Specialized Mappings

Suppose you have:

```text
SimpleSoapExceptionResolver order=0
SoapFaultMappingExceptionResolver order=10
```

If the Simple resolver handles the exception first, specialized mappings never get a chance to apply public codes/messages. Configuration should enforce a **precedence policy**:

```text
Specific mapping / typed fault policy
             |
         Safe fallback
             |
      Response to client
```

**Note:** Spring-WS orders resolvers according to registration; lower `order` numbers normally run first among `Ordered` resolvers. Check runtime beans/auto-configuration to avoid duplicate resolvers or unexpected default ordering.

### 8.4. When Is the Simple Resolver Unnecessary in Production?

If you already have `SoapFaultMappingExceptionResolver` with a controlled default Fault or a custom safe fallback handling all desired errors, there is **no need** to register `SimpleSoapExceptionResolver` just to "be sure a Fault is emitted". A second broad fallback makes error policies harder to reason about.

Reserve the Simple resolver mainly for learning, evaluated legacy compatibility, or cases where exception messages are strictly guaranteed safe. For public endpoints, prove via tests that clients **can never receive raw internal messages**.

## 9. Building a Safe Fallback Resolver Instead of Exposing Raw Exceptions

When an application needs strict control over unclassified failures, a custom resolver can **create a Fault with fixed text** while logging the root cause internally. This enforces the "public response vs. internal diagnostics" boundary.

### 9.1. `AbstractEndpointExceptionResolver` Example

The Java snippet below targets **exceptions lacking a specialized mapping**:

```java
import java.util.Locale;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.AbstractEndpointExceptionResolver;
import org.springframework.ws.soap.SoapBody;
import org.springframework.ws.soap.SoapMessage;

public final class SafeFallbackExceptionResolver
        extends AbstractEndpointExceptionResolver {

    private static final Logger log =
        LoggerFactory.getLogger(SafeFallbackExceptionResolver.class);

    public SafeFallbackExceptionResolver() {
        setOrder(Ordered.LOWEST_PRECEDENCE);
    }

    @Override
    protected boolean resolveExceptionInternal(
            MessageContext context,
            Object endpoint,
            Exception exception) {

        Object requestIdValue =
            context.getProperty("orders.requestId");
        String requestId =
            requestIdValue instanceof String id
                ? id
                : "unavailable";

        // Internal log; never copy exception or stack trace
        // into the SOAP Fault response.
        log.error(
            "SOAP request failed; requestId={}",
            requestId,
            exception
        );

        WebServiceMessage response = context.getResponse();
        if (!(response instanceof SoapMessage soap)) {
            return false;
        }

        SoapBody body = soap.getSoapBody();
        if (body.hasFault()) {
            return true; // Do not add a second Fault.
        }

        body.addServerOrReceiverFault(
            "Unable to process request. Please contact support.",
            Locale.ENGLISH
        );

        return true;
    }
}
```

This is a **fallback-principle example** to combine with real configuration, tests, and error policies. It uses Java pattern matching for `instanceof`. On your specific Spring-WS version, verify `AbstractEndpointExceptionResolver`, `SoapBody`, and response-creation APIs.

Several non-negotiable points:

- `log.error(..., exception)` targets **an access-controlled, redacted internal log sink**, not public stdout. Exception messages may still contain secrets, so logging policies must govern root-cause data too.
- `requestId` must be generated or validated/truncated before entering `MessageContext`. Never accept an unbounded client-sent string and log it verbatim.
- `context.getResponse()` and the message factory must support an appropriate SOAP response. If response is not a `SoapMessage`, return `false` so remaining error handling can run.
- If the SOAP Body already has a Fault, this example avoids overwriting it. In production, specify clearly whether existing Faults are preserved and test those paths.
- This snippet does not write XSD `OrderError`. If the contract requires detail, add a safe, schema-compliant detail-writing step.

### 9.2. Registering the Bean and Controlling Order

If the mapping resolver handles known errors **without a default fault**, place the custom fallback at the end:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration
public class FallbackFaultConfiguration {

    @Bean
    public SafeFallbackExceptionResolver safeFallbackResolver() {
        return new SafeFallbackExceptionResolver();
    }
}
```

`SafeFallbackExceptionResolver` sets lowest precedence in its constructor. Ensure other resolvers configure higher precedence, e.g., `order=0` for specialized mappings.

Never register **both** `SimpleSoapExceptionResolver` and a safe fallback at the same catch-all priority expecting deterministic behavior. Pick a single fallback owner, inspect runtime resolver beans, and run regression tests.

### 9.3. Another Safe Option Without a Custom Fallback

If `SoapFaultMappingExceptionResolver.setDefaultFault(...)` suffices and complex details are unnecessary, a single resolver can handle it:

```text
OrderNotFoundException       -> CLIENT / "Order not found"
InvalidOrderRequestException -> CLIENT / "Invalid request"
All remaining exceptions     -> SERVER / "Unable to process request"
```

The upside is less code; the downside is that business metadata in `detail` and correlation IDs require additional handling. Also ensure exceptions are still logged internally without affecting the Fault response.

### 9.4. Avoiding "Leaky Fallback" When Mapper Rules Miss an Exception

A design with a specialized resolver followed by the Simple resolver at the end might look safe, yet whenever the specialized one maps only a few classes, **every remaining exception still reaches the Simple resolver and leaks its message**. That is precisely why you need a **safe fallback**, not just a specialized resolver.

During review, deliberately throw `NullPointerException`, `IllegalStateException`, `DataAccessException`, and an exception containing a sentinel string like `SECRET_DO_NOT_EXPOSE`. If that string appears in the SOAP response, the policy is broken.

## 10. Creating Structured `detail` Without Leaking Root Causes

For enterprise clients, a generic `faultstring` may not suffice. The contract may require:

```xml
<detail>
    <err:OrderError xmlns:err="urn:example:orders:fault:v1">
        <err:code>INTERNAL_ERROR</err:code>
        <err:requestId>req-42</err:requestId>
    </err:OrderError>
</detail>
```

### 10.1. Data Allowed Inside Detail

`OrderError` from section 6's XSD contains only:

- `code`: an enum value from the public error catalog.
- `requestId`: a valid, non-sensitive tracking ID.

**Do NOT** add:

```xml
<!-- Anti-pattern: never publish these fields -->
<err:exceptionClass>java.sql.SQLException</err:exceptionClass>
<err:sql>SELECT * FROM orders WHERE ...</err:sql>
<err:databaseUrl>jdbc:postgresql://db-internal</err:databaseUrl>
<err:stackTrace>at org.example.orders...</err:stackTrace>
```

Just because XSD **allows** adding fields does not make disclosing them **safe**. When designing Fault schemas, include only the minimal data clients are permitted to use.

### 10.2. Sketching the Detail-Creation Mechanism

Inside an appropriate resolver or SOAP Fault handler:

```text
1. Determine publicErrorCode from reviewed exception category
2. Retrieve generated/validated requestId from MessageContext
3. Create SoapFault with public code + reason
4. Add SoapFaultDetail using global element:
   {urn:example:orders:fault:v1}OrderError
5. Write both child elements in the right namespace:
   {urn:example:orders:fault:v1}code
   {urn:example:orders:fault:v1}requestId
6. Validate Fault XML (or schema-test) before release
7. Keep raw exception/cause strictly in internal logs
```

Spring-WS provides abstractions like `SoapFault` and `SoapFaultDetail`; populate detail using XML APIs or JAXB objects generated from the XSD. With JAXB, ensure the **exact root QName** via `ObjectFactory`/`JAXBElement` or an appropriately annotated `@XmlRootElement` class.

Specifically, SOAP 1.1 `<detail>` and SOAP 1.2 `<env:Detail>` are **SOAP envelope structures**, whereas `err:OrderError` is the **application element**. Never emit an unnamespaced `<OrderError>` and expect clients to accept it under the XSD.

### 10.3. Should You Put `exception.getCause()` into Detail?

No. The cause may be a large object holding secret references or infrastructure details, lacking any stable XML contract. To trace failures:

```text
Client receives:
  code=INTERNAL_ERROR
  requestId=req-42

Server log:
  requestId=req-42
  exception=DataAccessResourceFailureException
  cause=...
  stackTrace=...
```

Operators look up logs by `requestId` after authenticating with proper permissions. Clients never receive stack traces.

## 11. Interacting with `@SoapFault` and Annotation-Based Resolvers

Another Spring-WS mechanism is placing `@SoapFault` on exception classes, processed by a resolver such as `SoapFaultAnnotationExceptionResolver`.

Conceptual example:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid request"
)
public final class InvalidOrderRequestException
        extends RuntimeException {
}
```

This declares a **static, intentional** message on the exception type. To take effect, an annotation-supporting resolver must be registered with appropriate precedence in the chain; the annotation alone does not handle Faults in every setup.

### 11.1. Comparing the Mechanisms

| Mechanism | Strengths | Risks / limitations |
| --- | --- | --- |
| `SimpleSoapExceptionResolver` | Simple setup; demonstrates turning exceptions into SOAP Faults | Can leak raw exception messages; no detailed mapping/detail contract |
| `SoapFaultMappingExceptionResolver` | Configurable exception → Fault definitions, static public strings | Must manage mappings/default fault/order; detail needs custom logic |
| `SoapFaultAnnotationExceptionResolver` | Fault metadata lives right on exception types | Requires registered resolver; risks coupling domain layer to SOAP |
| Custom `EndpointExceptionResolver` | Full control over Fault, detail, logging, and redaction | More branches to test and maintain carefully |

You do not need all of them. When a module has multiple endpoints, pick one **consistent error strategy** and combine multiple resolvers only with clear justification and documented ordering.

### 11.2. Should SOAP Annotations Live in the Domain Model?

An application serving both REST and SOAP usually should not make domain exceptions depend on `org.springframework.ws`. Instead:

- Domain layer throws transport-independent business exceptions.
- SOAP adapter/resolver maps exceptions → SOAP Faults.
- REST adapter/handler maps exceptions → HTTP/JSON errors.

This separation lets a single `OrderService` serve both contracts without leaking SOAP annotations throughout business logic.

## 12. Fault Resolvers with `EndpointInterceptor` and JAXB

### 12.1. Which Errors Are Blocked Before Entering the Endpoint?

A `PayloadValidatingInterceptor` can reject XSD-noncompliant XML **before** the adapter unmarshals it, if configured properly. `Wss4jSecurityInterceptor` can reject invalid SOAP Header tokens/signatures before business logic.

```text
HTTP POST + SOAP Envelope
    -> EndpointMapping
    -> Security/validation interceptors
         -> Request rejected? Fault/policy handled here
    -> EndpointAdapter + JAXB
    -> @Endpoint
         -> Business exception?
    -> EndpointExceptionResolver if error branch is in scope
    -> SOAP response/Fault
```

Not every Fault comes from `SimpleSoapExceptionResolver`:

- XSD validation interceptors can write their own Faults.
- Security interceptors/WS-Security stacks can emit security Faults.
- The SOAP processor can emit `MustUnderstand`/`VersionMismatch` Faults.
- Endpoint exception resolvers build Faults from matching Java exceptions.

Your disclosure policy must **cover every Fault-producing path**, not just swapping one resolver.

### 12.2. Distinguishing `return false` from Throwing an Exception in Interceptors

`EndpointInterceptor.handleRequest` returns `false` to halt the request chain; it **does not by itself define Fault text, code, or detail**. The interceptor may have already written a Fault or response before returning `false`. If an interceptor throws an exception, verify how resolvers cover it on your runtime.

Never assume the Simple resolver automatically covers errors in every callback, especially failures outside the dispatcher or prior to endpoint mapping. Write integration tests for those exact branches.

### 12.3. JAXB Failures Differ from Schema Validation Failures

Suppose a client sends `GetOrderRequest` with the right QName but missing `orderId`. Behavior varies depending on whether:

- `PayloadValidatingInterceptor` has XSD validation enabled.
- The JAXB runtime/adapter rejects it or builds a Java object with a null field.
- The business layer checks the field itself.

A deliberately caught schema failure should map to public `INVALID_REQUEST`, exposing zero JAXB class names, internal property paths, or stack traces.

### 12.4. When a Resolver Emits a Fault, Response/Fault Interceptors May Fire

A SOAP Fault created during exception resolution can flow through `EndpointInterceptor.handleFault` on eligible interceptors in that exchange. Still, exact callback behavior differs when errors occur in request interceptors, adapters, or pre-mapping phases; test every branch.

Never rely on `afterCompletion(ex == null)` as proof the client received a successful response: an exception resolved into a Fault may no longer propagate as an unresolved exception.

### 12.5. Avoid Modifying Signed SOAP Responses

In WS-Security setups, if Faults are signed or Headers/Bodies are protected, a downstream interceptor modifying XML can invalidate the signature. Order response/fault interceptors according to actual execution direction and test interoperability with partner clients.

## 13. Where Does Sensitive Data Leak Into Exception Messages?

### 13.1. Infrastructure and Configuration

Examples:

```text
Connection refused to internal-db-01:5432
Could not load /opt/app/secrets/partner-prod.p12
No such file: C:\company\certs\client-key.pem
Key alias 'prod-signing-key' not found
```

Even without passwords, hostnames, file paths, key aliases, and service names are internal system details that should not be disclosed.

### 13.2. Client-Supplied Data

An exception may accidentally embed raw input in its message:

```java
throw new IllegalArgumentException(
    "Invalid customerId=" + customerId
);
```

If `customerId` is PII or carries control characters/log injection payloads, echoing raw messages in Faults creates risk. Never reflect request body/header fragments directly in `faultstring`.

### 13.3. Data from Downstream Dependencies

An external SOAP/REST client or database driver can throw exceptions containing:

- Internal tenant/endpoint URLs;
- Auth codes or partial tokens;
- Upstream response bodies holding user data;
- HTTP headers;
- Library versions and configuration details.

Never assume third-party library exceptions are "clean". That is why fallbacks should **emit static messages**, never serializing dependency messages directly.

### 13.4. Fault Detail Can Leak Data Even When `faultstring` Is Safe

Suppose `faultstring` says "Internal error", yet `detail` carries:

```xml
<err:debugData>SELECT * FROM credit_cards...</err:debugData>
```

That is still a severe leak. Disclosure controls must cover **the entire SOAP Envelope**, including Header, Body, Fault Detail, and any extension fields—not just `faultstring`.

## 14. How Does the SOAP Client Receive and Classify Faults?

On the Spring-WS client side, `WebServiceTemplate` typically runs:

```text
Java request
   -> Jaxb2Marshaller
   -> SOAP Envelope
   -> HTTP message sender
   -> server SOAP response/Fault
   -> WebServiceTemplate fault/response handling
   -> Java object or client exception
```

On a Fault, clients typically receive `SoapFaultClientException` or a transport/client handler exception depending on `WebServiceTemplate` version and configuration.

### 14.1. `SoapFaultClientException` Is Not the Server's Original Exception

What the partner observes:

```java
import org.springframework.ws.soap.client.SoapFaultClientException;

try {
    Object response =
        webServiceTemplate.marshalSendAndReceive(
            endpointUrl, requestRoot
        );
} catch (SoapFaultClientException fault) {
    // Classify Fault by fault code and public contract.
    // Never infer the server's internal Java exception class.
}
```

This is an illustrative client snippet assuming `webServiceTemplate`, `endpointUrl`, and `requestRoot` are already configured. Clients should never expect the server to ship Java exception objects or stack traces unless the service is badly designed.

### 14.2. Client-Side Classification

| Scenario | Client handling suggestion |
| --- | --- |
| HTTP connection timeout before response | Query operation status; never retry blindly with side effects |
| Untrusted TLS certificate | Fix trust/certificate; do not retry infinitely |
| `Sender/Client` SOAP Fault from bad input | Fix payload; do not resend identical request |
| `Receiver/Server` SOAP Fault with `INTERNAL_ERROR` | Log correlation ID; retry with backoff/idempotency policy if appropriate |
| `ORDER_NOT_FOUND` SOAP Fault | Handle business state per contract |
| HTTP 500 with HTML body | Classify as gateway/transport error; do not parse as SOAP Fault |
| HTTP 200 yet JAXB fails to unmarshal response | Check QName/namespace, WSDL/XSD version, and JAXB model |

**Never decide retries solely from HTTP status or a `faultstring` phrase.** A server might return a Fault even after partially executing side effects; idempotency and transaction boundaries determine whether retrying is safe.

### 14.3. XSD Fault Detail Is the Contract Clients Actually Need

Example client branching on `OrderError.code`:

```text
INVALID_REQUEST  -> ask caller to fix payload
ORDER_NOT_FOUND  -> report order unavailable under user permissions
ORDER_CONFLICT   -> reload state before another action
ACCESS_DENIED    -> do not auto-retry; verify permissions
INTERNAL_ERROR   -> use requestId when contacting support
```

Clients never need to know whether the server threw `SQLException` or `NullPointerException`. Keeping internals in server logs allows the server to swap databases, Java packages, or repositories **without breaking the public SOAP fault contract**.

## 15. Logging, Tracing, and Correlation on Failures

### 15.1. One Request Should Share the Same ID Across Layers

In a valid SOAP flow, a correlation ID can be generated at the gateway or server and stored in `MessageContext`:

```java
messageContext.setProperty(
    "orders.requestId", "req-42"
);
```

Inside the resolver:

```java
String requestId = (String)
    messageContext.getProperty("orders.requestId");
```

This is a **Spring-WS `MessageContext` property**; it does not automatically become a SOAP Header or Fault Detail. If clients need to see the ID, the resolver or response interceptor must explicitly publish it per the designed XSD/WSDL.

### 15.2. Internal Log Example

```text
time=2026-11-27T02:00:00Z
requestId=req-42
operation=GetOrder
payloadQName={urn:example:orders:v1}GetOrderRequest
publicErrorCode=INTERNAL_ERROR
errorCategory=DEPENDENCY_UNAVAILABLE
exception=DataAccessResourceFailureException
durationMs=76
```

This is an **illustrative log format**, not automatically emitted with all fields by Spring-WS. Full exception stacks may reside in internal error logs under strict access controls, retention limits, masking, and security policies. Never log passwords, private keys, WS-Security tokens, or raw SOAP Bodies containing PII.

### 15.3. Why Not Use Public Fault Text as the Primary Log?

Public Fault text is intentionally terse and generic: "Unable to process request". Good for clients, useless for debugging. Internal logs need structured root causes per policy.

Conversely, an internal log like "SQL connection refused…" is unsuitable for partners. The two representations serve different audiences, requiring clear **separation of concerns**.

### 15.4. Never Blindly Trust Client-Sent Request IDs

If a client sends:

```xml
<meta:CorrelationId xmlns:meta="urn:example:meta:v1">
    corr-42
</meta:CorrelationId>
```

the server should validate QName, bound length/characters, and prevent spoofing collisions. A malicious client could send forged IDs or control characters for log injection. Never use client-supplied IDs for authentication or authorization.

### 15.5. Avoid Additional Leaks in HTTP Headers

Some servers or proxies inject response headers carrying stack traces or internal hostnames when debug/error pages are enabled. Audit all of:

- SOAP Envelope/Fault XML;
- HTTP response statuses and headers;
- HTML/JSON error bodies when SOAP fails;
- Public tracing headers;
- Reverse proxy error pages.

Redacting raw exceptions in `SimpleSoapExceptionResolver` accomplishes little if the exact same data leaks through an HTTP error page.

## 16. Testing SOAP Faults on the Server Side

Good tests **verify the response the client actually receives**, rather than merely asserting a Java method throws an exception.

### 16.1. A Purpose-Built Test Endpoint

Suppose endpoint `GetOrder` and `OrderService`:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS =
        "urn:example:orders:v1";

    private final OrderService orders;

    public OrdersEndpoint(OrderService orders) {
        this.orders = orders;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    public void getOrder(
            @RequestPayload javax.xml.transform.Source request) {

        // Lesson example: OrderService throws
        // OrderNotFoundException or technical error per test fixture.
        orders.getOrderForTest();
    }
}
```

This is an **illustrative endpoint skeleton**, not a full production contract. The method returns no payload and omits JAXB here to focus on the exception path; `OrderService.getOrderForTest()` is a hypothetical test fixture.

### 16.2. Testing Faults with `MockWebServiceClient`

Spring-WS provides `MockWebServiceClient` to send SOAP messages through the dispatcher without opening real HTTP sockets. Test structure example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.serverOrReceiverFault;

@SpringBootTest
class OrdersFaultTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void unexpectedFailureReturnsServerFault() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(serverOrReceiverFault());
    }
}
```

This is a **test skeleton**: it requires `spring-ws-test`, JUnit, Spring test context, endpoint/resolver beans, and an `OrderService` fixture throwing controlled exceptions. The test above verifies only the **Server/Receiver fault code level**; it **does not yet check whether `faultstring` leaks sensitive info**.

On Spring-WS versions supporting fault-string matchers, assert the reason as well. Otherwise inspect the SOAP Fault inside `WebServiceMessage` using QNames and the response body XML.

### 16.3. "Zero-Leakage" Tests Are Mandatory

Have the server intentionally throw an exception containing:

```text
SECRET_DO_NOT_EXPOSE db-internal:5432 user=orders_prod
```

Then send a SOAP request and assert:

```text
Response:
  SOAP Fault has appropriate code
  faultstring/Reason = defined public message
  detail contains only valid code and requestId
  does NOT contain SECRET_DO_NOT_EXPOSE
  does NOT contain db-internal
  does NOT contain orders_prod
  does NOT contain java.lang / org.postgresql / stack trace

Server log:
  contains requestId
  contains enough cause for diagnostics per policy
  logs zero credentials/secrets
```

Do not just assert the absence of one substring: verify responses are built from an **allowlist of fields**, because unknown leak shapes can arise. Add regression tests on fault behavior whenever introducing new error classes.

### 16.4. Comparing Simple Resolver vs. Safe Fallback

| Test | Default `SimpleSoapExceptionResolver` only | Controlled safe fallback |
| --- | --- | --- |
| Endpoint throws exception with sensitive message | Risk of raw message in `faultstring` | Fault text is a fixed public string |
| Mapped business exception | If Simple runs first, it shadows the mapping | Specialized mapping handles per precedence |
| Unclassified exception | May expose technical message | Returns `INTERNAL_ERROR` or generic Server Fault |
| XSD Fault Detail | Does not auto-generate contract detail | Can construct from allowlist |
| Cause logging | Needs separate app-side logging | Internal log linked via request ID |
| Leak risk after dependency upgrade | New library messages may leak | Fallback never copies exception messages |

Run these tests in a sandbox with synthetic data. Never put real passwords or tokens into exceptions to "test leakage".

### 16.5. Testing Resolver Ordering

Create two exceptions:

```text
OrderNotFoundException
    -> expect CLIENT / "Order not found"

UnexpectedDataAccessException
    -> expect SERVER / "Unable to process request"
```

Then verify:

1. Both reach the resolver chain through the dispatcher.
2. The business exception is handled first by the mapping/annotation resolver.
3. The technical exception is handled by the safe fallback.
4. Only **one SOAP Fault** is created and visible to the client.
5. Internal messages never appear in the response.
6. Resolver ordering does not shift unexpectedly after framework upgrades.

If a catch-all resolver outranks mappings, the business-exception test catches it immediately because the Fault code/text fails expectations.

## 17. End-to-End HTTP and Independent SOAP Client Testing

`MockWebServiceClient` validates dispatcher/endpoint/resolver behavior, yet does not verify HTTP servlet mappings, TLS, proxies, `Content-Type`, or out-of-container SOAP versions.

### 17.1. Sending a SOAP Request Over HTTP

Save `get-order.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Assuming the app runs at `localhost:8080` with SOAP path `/ws`:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

This URL and action are **hypothetical**; in real integrations read `soap:address` and `soap:operation/@soapAction` from the published WSDL. On Windows PowerShell, use `curl.exe` and appropriate line continuation.

With a fixture that triggers a fault, check:

1. HTTP status, `Content-Type`.
2. SOAP Envelope namespace and Fault XML.
3. Fault code.
4. Fault string or `Reason/Text`.
5. Fault detail QName and values per XSD.
6. Absence of any sensitive data.
7. Matching `requestId` in internal logs.

### 17.2. Testing SOAP 1.2 Separately

If WSDL/stack supports SOAP 1.2, use:

```http
Content-Type: application/soap+xml; charset=utf-8
```

and Envelope namespace:

```text
http://www.w3.org/2003/05/soap-envelope
```

Verify `Sender/Receiver` Faults, `Reason` with `xml:lang`, `Detail`, HTTP binding, and client parsing. **Never** change only SOAP 1.1's `Content-Type` and consider that a valid SOAP 1.2 test.

### 17.3. Serving WSDL Does Not Prove Runtime Faults Are Valid

A successful `GET /ws/orders.wsdl` only confirms metadata publishing. To prove the Fault contract works, send a **fault-triggering SOAP POST** and inspect the actual `detail`. If the WSDL declares `OrderError` yet the response emits a different QName or generic text only, WSDL-generated JAXB clients may fail to handle it as expected.

### 17.4. Faults Through Proxies and Downstream Services

If a client receives HTTP `502 Bad Gateway` with HTML from a reverse proxy, the SOAP server may never have processed the request or the response was intercepted on return. Never report "`SimpleSoapExceptionResolver` returned a Server error" when the proxy itself failed.

For side-effecting operations, a gateway timeout does not prove the server failed to commit. Clients need idempotency, status lookup, and transaction correlation before retrying.

## 18. Troubleshooting Table for SOAP Faults and Information Leakage

| Symptom | Possible cause | Remediation step |
| --- | --- | --- |
| Fault text includes database hostname | Raw exception message disclosed | Use static public Fault text and safe fallback |
| Fault includes Java exception class | `ex.toString()` or internal serializer used | Exclude exception class from public contract |
| Fault detail includes stack trace | Custom resolver appends `getStackTrace()` | Restrict to XSD allowlist fields only |
| All business errors become Server Faults | Simple resolver runs ahead of mappings | Fix resolver precedence |
| Exception not converted to SOAP Fault | Outside dispatcher/resolver or unmatched resolver | Identify which layer threw the error |
| SOAP 1.1 Fault rejected by SOAP 1.2 client | Inconsistent SOAP version/media type | Check message factory and WSDL binding |
| Wrong Fault detail QName | XML root uses wrong namespace | Compare expanded QName with XSD global element |
| Old client cannot read new error code | Changed XSD enumeration | Versioning and compatibility tests |
| HTTP 500 HTML without SOAP Body | Proxy/servlet/transport error | Inspect gateway and HTTP logs |
| Client sees generic Fault, server lacks cause log | Resolver hid content without logging | Log internal root cause with request ID |
| Client sees internal path even though message is generic | Leaked via detail or HTTP header | Audit entire response Envelope/headers |
| Validator returns sensitive XSD details | Interceptor/resolver echoes parser diagnostics | Sanitize validation errors, bound detail |
| WS-Security Fault leaks auth internals | Security handler emits overly detailed reason | Enforce safe policy/security faults |
| Client error missing from resolver logs | TLS/HTTP filter/mapping blocked before resolver | End-to-end tracing across layers |
| Duplicate SOAP Fault emitted | Multiple handlers/resolvers wrote Faults | Assign single owner and check `hasFault()` |
| Server returns generic Fault and client retries repeatedly | Retry policy triggers on Server Fault ignoring idempotency | Design error codes, backoff, and transaction state |

## 19. Practice Exercises with Answers

### Exercise 1. Identifying Potential Leaks

A SOAP endpoint throws:

```java
throw new IllegalStateException(
    "Could not connect to jdbc:postgresql://db-prod:5432/orders"
);
```

The application only registers `SimpleSoapExceptionResolver` with basic configuration.

**Question:** What risk must be checked before deploying to the internet?

**Answer:** `SimpleSoapExceptionResolver` may use the exception message for the SOAP Fault text, exposing hostname `db-prod` and the database URL in the response. Inspect real responses, replace with safe Fault text, apply a safe fallback or controlled mapping, and keep root causes in access-controlled internal logs.

### Exercise 2. SOAP Fault or HTTP Error?

The client receives:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/html

<html><body>Upstream connection failed</body></html>
```

**Question:** Can you conclude `SimpleSoapExceptionResolver` created a Server Fault?

**Answer:** No. This is an HTTP error with an HTML body, not a SOAP Envelope containing `soap:Fault`. Inspect the proxy, servlet container, and logs; the request may never have entered the Spring-WS dispatcher.

### Exercise 3. SOAP 1.1 and 1.2

A SOAP 1.1 Fault uses `soap:Client` and `faultstring`. The partner switches to SOAP 1.2.

**Answer:** SOAP 1.2 uses a different Envelope namespace, `Code/Value=env:Sender`, `Reason/Text` with language, and `Detail` in the new structure. Do not just change `Client` to `Sender` inside an old SOAP 1.1 Envelope; align the SOAP message factory, WSDL binding, and HTTP `Content-Type`.

### Exercise 4. One Error, Two Representations

Service failure:

```text
DataAccessResourceFailureException:
connection refused to internal-db-01:5432
```

**Question:** What should the client receive, and what should internal logs store?

**Answer:** The client should receive a `Server/Receiver` Fault with a generic public message, `INTERNAL_ERROR` code, and request ID if contracted. Internal logs record request ID, exception type, necessary stack/cause per policy, and mask secrets. Never put hostnames or stack traces in the SOAP Fault.

### Exercise 5. Which Resolver Runs First?

Configuration:

```text
SimpleSoapExceptionResolver order=0
SoapFaultMappingExceptionResolver order=10
```

The endpoint throws `OrderNotFoundException`, which has a dedicated mapping.

**Answer:** Lower order values normally run first. If the Simple resolver handles the exception, the specialized mapping never runs, emitting a Server Fault or raw exception message instead of public `ORDER_NOT_FOUND`. Always order specialized resolvers ahead of fallbacks and test at runtime.

### Exercise 6. Mapping Default Fault vs. Simple Fallback

`SoapFaultMappingExceptionResolver` configures `setDefaultFault(...)` for all unmatched errors. `SimpleSoapExceptionResolver` sits after it.

**Question:** Must the Simple resolver still run?

**Answer:** No. Once the mapping resolver handles every exception in scope, the trailing Simple resolver will never run. That can be intentional to prevent leaking raw messages. Keep **one clear owner** for the fallback.

### Exercise 7. Does Fault Detail Need an XSD?

The WSDL publishes a Fault with `OrderError` containing `code` and `requestId`. The server returns only `faultstring="Order not found"`.

**Answer:** It does not fulfill the fault detail contract if clients expect `OrderError`. `SimpleSoapExceptionResolver` does not build detail from WSDL automatically. Add logic generating `detail` with the right QName/schema, then run codegen/interop client tests.

### Exercise 8. Is a New Error Enum Compatible?

Older clients generated an enum containing only `INVALID_REQUEST`, `ORDER_NOT_FOUND`, and `INTERNAL_ERROR`. The server adds `ORDER_CONFLICT`.

**Answer:** Older JAXB clients may be unable to represent the new code or behave unexpectedly. Evaluate XSD enumeration changes, contract versioning, and compatibility tests rather than assuming adding error codes is always backward compatible.

### Exercise 9. Validation Error Before Endpoint

`PayloadValidatingInterceptor` rejects a request missing `orderId` before calling the method. No business exception is thrown.

**Question:** Can you claim `SimpleSoapExceptionResolver` created the Fault?

**Answer:** No. The validation interceptor may emit its own Fault or use configuration-specific error handling. Inspect logs, Fault code/detail, and actual callbacks. Information-disclosure rules must cover the validation path too.

### Exercise 10. Does `return false` Automatically Create a Fault?

An `EndpointInterceptor` fails signature verification and runs:

```java
return false;
```

**Answer:** It does not guarantee a complete SOAP Fault. `return false` controls continuing the interceptor/endpoint chain; the interceptor or security stack/resolver must build an appropriate error response. Test real SOAP responses and confirm the endpoint does not execute.

### Exercise 11. `requestId` in `MessageContext`

Code:

```java
context.setProperty("orders.requestId", "req-42");
```

**Question:** Will the client automatically see `req-42` in Fault detail?

**Answer:** No. A `MessageContext` property is server-side processing metadata. To disclose it, a resolver must explicitly write it into the SOAP Fault Detail or Header per the contract after ensuring the value is safe.

### Exercise 12. Safe Fault Text Yet Leaky Detail

`faultstring` only says "Internal error". `detail` contains `<err:sql>SELECT * FROM customers...</err:sql>`.

**Answer:** Still an information-disclosure flaw. Disclosure control applies to **the entire SOAP response**, not just Fault text. XSD details should stick strictly to public fields like code and request ID.

### Exercise 13. Should You Send Java Stack Traces in Faults?

The dev team suggests adding `<err:stackTrace>` so partners can debug on their own.

**Answer:** Do not do this. Stack traces expose source paths, class/library names, and application structure, while being unstable as a contract. Give partners a request ID and keep stack traces in access-controlled internal logs for support staff.

### Exercise 14. Retry Safety for `CancelOrder`

A client sends `CancelOrderRequest`. The server commits the cancellation, then fails while marshalling the SOAP response and returns a Server Fault.

**Question:** Should the client retry immediately just because the Fault is `Server`?

**Answer:** No. The transaction may have succeeded despite the response failure. Require an idempotency key or status lookup by operation/transaction ID before retrying. Fault classification never replaces transaction semantics.

### Exercise 15. SOAP Faults and Java Exception Classes

Client writes:

```text
if faultstring contains "DataAccessException"
   then retry();
```

**Answer:** This couples to implementation details and incentivizes leaking internal data. Clients must use contracted public error codes and published retry policies alongside idempotency. Never treat Java class names or free-form `faultstring` text as API behavior.

### Exercise 16. Null Exception Message

A `NullPointerException` has a `null` message on a server using the simple resolver.

**Answer:** You cannot expect the Fault string to explain anything meaningful. A safe fallback must supply a fixed public message while still logging the root cause internally. Test both `null`/empty exception messages and messages containing sentinel secrets.

### Exercise 17. Pre-Endpoint WS-Security Error

A client includes a `wsse:Security` SOAP Header with an invalid signature; the security interceptor rejects the request.

**Answer:** Never let the request reach business logic. Emit a Fault aligned with the security profile/policy, disclosing no private keys, tokens, or overly granular verification reasons. `SimpleSoapExceptionResolver` is not the default handler for all WS-Security failures; test the security path separately.

### Exercise 18. Sharing `OrderService` Across REST and SOAP

`OrderService` throws `OrderNotFoundException`. The REST adapter returns a JSON error; the SOAP adapter returns a SOAP Fault.

**Answer:** This is sound architecture when domain exceptions stay transport-independent and each adapter maintains its own error mapping. Never attach `@SoapFault` to domain classes if the domain serves multiple protocols. Both public contracts must still govern disclosed fields.

### Exercise 19. New Exception from a Dependency

After upgrading a database driver, the same connection failure produces a new message containing a private host and credential alias. Happy-path business tests still pass.

**Answer:** If the fallback emits raw exception messages, the new details leak immediately. A safe fallback with static messages eliminates this risk. Add regression tests throwing unknown exceptions and assert the SOAP Envelope never contains sentinel secrets.

### Exercise 20. Distinguishing Service Faults from Gateway Errors

A SOAP client alternately receives two outcomes:

```text
A. HTTP 500 + text/xml + SOAP Fault
B. HTTP 502 + text/html + gateway message
```

**Answer:** A is a Fault from SOAP processing (inspect code/reason/detail); B is an HTTP/gateway error (no SOAP Fault present in observed payload). Diagnose by layer alongside tracing rather than lumping both into "Java exception resolver failure".

## 20. Pre-Production Deployment Checklist

| Area | Questions to verify |
| --- | --- |
| Resolver ownership | Which `EndpointExceptionResolver`s exist, in what order, and are there duplicate catch-alls? |
| Simple resolver | If used, can exception messages leak into `faultstring`? Do tests prove safety? |
| Known exceptions | Is there a stable mapping from domain errors to public SOAP Fault codes/messages? |
| Unknown exceptions | Is there a safe static fallback that never echoes raw causes? |
| WSDL/XSD | Are Fault detail QNames, error codes, and public fields documented and versioned? |
| SOAP version | Are SOAP 1.1 vs. SOAP 1.2 Fault codes and Reason structures verified? |
| HTTP | Are HTTP filter/proxy errors distinguished from SOAP Faults? |
| Fault Detail | Is there a field allowlist? Zero stack traces, SQL, internal hostnames, or secrets? |
| Logging | Are root causes logged internally with access control, redaction, and retention policies? |
| Correlation | Are Request IDs validated/generated, logged, and disclosed minimally per contract? |
| Security | Do WS-Security, TLS, mTLS, and authorization errors have safe dedicated policies? |
| Validation | Are XSD/JAXB errors translated to contracted public errors without leaking parse diagnostics? |
| Interceptors | Do request/response/fault interceptors modify or accidentally expose errors? |
| Transactions | Do side-effecting operations have idempotency and status lookup? |
| Client behavior | Do clients rely on structured error codes rather than parsing Java exception names or free-form `faultstring`? |
| Compatibility | Can older clients handle new error codes, schemas, and Fault details? |
| Tests | Are there message-level mocks and end-to-end HTTP tests for known/unknown/security/validation errors? |
| Non-disclosure | Are there tests with `SECRET_DO_NOT_EXPOSE` and synthetic sensitive fields? |
| Observability | Do logs and metrics categorize Faults by error code without leaking messages? |
| Deployment | Are public WSDL, reverse proxy, forwarded headers, SOAP version, and live certificates accurate? |

## 21. Summary: Simple Is a Starting Point, Not a Complete Security Policy

- `SimpleSoapExceptionResolver` offers a simple way to turn exceptions into SOAP Faults, yet **you must control the risk of disclosing exception messages**.
- A SOAP Fault is an XML contract; Java exceptions and HTTP errors are not automatically SOAP Faults.
- SOAP 1.1 `faultcode`, `faultstring`, and `detail` have distinct roles; SOAP 1.2 uses `Code`, `Reason`, and `Detail`.
- **Client-visible data must be chosen intentionally:** stable error codes, generic descriptions, and safe request IDs. Never put hostnames, SQL, tokens, credentials, or stack traces into public responses.
- Specialized resolvers like `SoapFaultMappingExceptionResolver` or `SoapFaultAnnotationExceptionResolver` can manage known errors. A **safe fallback** handles unexpected errors without copying raw exceptions.
- Resolver ordering matters greatly. A catch-all Simple resolver placed too early shadows specialized mappings; an earlier resolver's default Fault prevents a trailing Simple resolver from running.
- WSDL/XSD can publish a fault detail contract, yet **the runtime must emit the accurate detail QName and data**.
- Validation/security interceptors can emit Faults on separate paths, so anti-leakage policies must cover **every error-handling path**.
- Internal logs retain policy-compliant root causes linked via correlation IDs; SOAP clients receive only **public descriptions and stable error codes**.
- Testing must cover unknown exceptions, Fault structure, leak sentinel strings, HTTP proxy errors, client codegen, and retry safety for side-effecting operations.

Decision model:

```text
Exception or error capable of producing a SOAP Fault
  |
  +-- Known, classified error
  |      -> Reviewed Fault code/message
  |      -> XSD-compliant Detail if contracted
  |
  +-- Unclassified error
         -> Generic Server/Receiver Fault
         -> Never expose exception.getMessage()/stackTrace
         -> Log internal root cause + requestId
  |
  v
Client receives consistent SOAP Fault containing zero secrets
```

**Practical conclusion:** never let a resolver's simplicity become an excuse to skip error design. A strong enterprise SOAP service is **helpful to clients**, **safe in what it discloses**, and **deeply diagnosable inside the system**.

### References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [Spring Framework — Ordering](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP Version 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP Version 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).

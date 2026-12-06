# Validation During Mapping and Classifying XML Conversion Errors

In a **contract-first** SOAP service, the system receives XML from another application, converts it into Java objects for business processing, and converts Java results back into XML. This cycle is **unmarshalling** and **marshalling**. Without controlling mapping and validation, a contract-violating request can slip into the business layer; conversely, the server can return an XSD-invalid response that partner clients cannot read.

This lesson belongs to the **Marshalling and OXM** chapter in Spring Web Services (Spring-WS). Its focus is **validation during mapping** and **classifying XML conversion errors**: distinguishing syntax, SOAP protocol, schema, JAXB/OXM, business, and security errors; configuring `Jaxb2Marshaller` and interceptors; designing SOAP Faults; and validating both request and response directions. These topics connect directly to XSD/WSDL, JAXB, SOAP endpoints/clients, XML security, WS-Security, and enterprise interoperability testing.

## 1. Marshalling, Unmarshalling, and Validation Are Different Tasks

**Marshalling** converts a Java model (such as `SubmitOrderResponse`) into an XML document or element. **Unmarshalling** reads XML and creates a Java model (such as `SubmitOrderRequest`). **OXM** (*Object/XML Mapping*) is the abstraction layer supporting both conversion directions, with Spring OXM providing the `Marshaller` and `Unmarshaller` interfaces and the `Jaxb2Marshaller` implementation.

Validation evaluates data against a set of rules. There are at least four layers:

| Check Layer | What Is Checked | Typical Failure |
| --- | --- | --- |
| **Well-formed XML** | Valid XML syntax, matching open/close tags, namespace declarations | Missing closing tag, unescaped `&` |
| **SOAP structure/protocol** | Envelope/Body matches SOAP version and protocol structure | Wrong Envelope namespace, invalid Body |
| **XSD/schema validation** | Payload matches QNames, element order, required fields, data types, and schema facets | Missing `orderId`, negative `amount`, invalid enum |
| **Business validation** | Does structurally valid data satisfy business rules and system state? | Non-existent order, payment exceeds limit |

Additionally, a service may enforce **security validation**: TLS, token authentication, XML signatures, timestamps, certificates, and authorization. XSD-valid XML does not automatically pass WS-Security, nor does a valid signature prove the data satisfies type or business constraints.

For instance, `<ord:amount>-10</ord:amount>` is well-formed XML; JAXB can unmarshal it into `BigDecimal(-10)`; yet an XSD declaring `minExclusive=0` must reject it. Some data-type errors can surface directly when JAXB converts values, but **never treat successful unmarshalling as proof of full XSD validation**.

## 2. Where Errors Occur in the Spring-WS Flow

For a Spring-WS endpoint using JAXB, the typical processing flow is:

```mermaid
flowchart TD
    A["SOAP client sends XML over HTTP(S)"] --> B["Transport and SOAP message factory"]
    B --> C["SOAP Envelope / Header / Body"]
    C --> D["Security / endpoint interceptors per config"]
    D --> E["Payload schema validation if enabled"]
    E --> F["JAXB unmarshalling: XML -> Java"]
    F --> G["Endpoint and application service"]
    G --> H["JAXB marshalling: Java -> XML"]
    H --> I["Response schema validation if enabled"]
    I --> J["SOAP response or Fault"]
    B -. "Parse/protocol error" .-> K["Error classification"]
    E -. "Invalid XSD" .-> K
    F -. "Binding/conversion" .-> K
    G -. "Business" .-> K
    H -. "Cannot emit XML" .-> K
    I -. "Response violates XSD" .-> K
```

This diagram is a conceptual model: **actual execution order depends on interceptors, endpoint adapters, and security configuration**. For example, a `PayloadValidatingInterceptor` checking requests can run before the endpoint method is invoked; a marshaller configured with a `Schema` can also raise errors during unmarshalling/marshalling. A structurally broken SOAP message can fail as soon as the message factory reads the stream, before the XML payload ever reaches JAXB.

In contract-first development:

1. **XSD** defines permitted payloads.
2. **WSDL** uses XSD elements in messages/operations and publishes SOAP bindings.
3. **JAXB/XJC** generates Java types and mapping metadata from the XSD.
4. **Spring-WS** handles SOAP transport, endpoint routing, payload conversion, and replies.
5. **Validation and error mapping** keep wire messages contract-compliant while giving partners actionable errors.

## 3. Sample XSD: Constraints That Bare JAXB Can Miss

Suppose a SOAP service accepts order submission requests. The contract uses namespace `https://example.com/orders/v1` and specifies:

- `orderId` matching `ORD-` followed by four digits.
- `amount` as a decimal **greater than 0**.
- `currency` restricted to `VND` or `USD`.
- `customerNote` optional; if present, a string, with `xsi:nil` disallowed.

The `orders.xsd` file can be designed as:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{4}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="PositiveAmount">
        <xs:restriction base="xs:decimal">
            <xs:minExclusive value="0"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="CurrencyCode">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="SubmitOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
                <xs:element name="amount" type="ord:PositiveAmount"/>
                <xs:element name="currency" type="ord:CurrencyCode"/>
                <xs:element name="customerNote"
                            type="xs:string" minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="confirmationId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Valid XML request:

```xml
<ord:SubmitOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-0027</ord:orderId>
    <ord:amount>125.50</ord:amount>
    <ord:currency>USD</ord:currency>
</ord:SubmitOrderRequest>
```

The following variants are **invalid per the XSD**, even though many remain well-formed:

| Data | Violated Constraint |
| --- | --- |
| `<ord:orderId>27</ord:orderId>` | Fails `xs:pattern` |
| `<ord:amount>-1</ord:amount>` | Violates `xs:minExclusive` |
| `<ord:amount>abc</ord:amount>` | Invalid lexical value for `xs:decimal` |
| `<ord:currency>EUR</ord:currency>` | Outside `xs:enumeration` |
| Omitting `ord:currency` | `minOccurs` defaults to 1 |
| Placing `ord:currency` before `ord:amount` | Violates `xs:sequence` |
| `<ord:customerNote xsi:nil="true"/>` | `nillable` defaults to `false` |
| Using `<other:amount>` instead of `<ord:amount>` | QName/namespace mismatch |

This example separates **schema errors** from **mapping errors**: for `amount=-1`, JAXB can parse it into `BigDecimal` before realizing it violates `minExclusive`; for `amount=abc`, an unmarshaller may raise a type-conversion failure even without schema validation. Consequently, the thrown exception class does not always directly equal the underlying data-error category.

## 4. Validation on Unmarshalling and Marshalling

An application can validate in both directions:

**Inbound — XML → Java**

1. Read HTTP and SOAP Envelope.
2. Parse XML safely.
3. Validate payload against the XSD.
4. Unmarshal into a request object.
5. Check business preconditions and invoke the service.

**Outbound — Java → XML**

1. Application service creates a response object.
2. Marshal to XML with JAXB.
3. Validate XML response against the XSD.
4. Package the SOAP response and return to the client.

Both checkpoints do not have to use **the exact same mechanism**. For instance, one team enables schema validation directly on JAXB while another uses Spring-WS's `PayloadValidatingInterceptor`. You can combine both, but define each one's purpose clearly to avoid redundant validation overhead that adds no extra safety.

| Question | Request Validation | Response Validation |
| --- | --- | --- |
| Who controls the data source? | External client, lower trust level | Server code and business output |
| Primary goal | Block contract-invalid data from entering the service | Avoid sending contract-invalid data to partners |
| Common errors | Missing fields, wrong types, wrong namespaces | Missing required fields, out-of-sync enums, invalid nulls |
| External handling | Fault indicating invalid request | Server fault or controlled internal error |
| Priority | Very high at the API boundary | High when publishing a contract to multiple clients |

**Note on defaults and nil:** XSDs may use `minOccurs=0`, `default`, and `nillable`. When an element is absent, a schema validator does not fabricate a missing element simply because the element defines a `default`. JAXB mapping can also collapse `absent` and `xsi:nil` into the same Java `null`, depending on bindings. If business logic must distinguish them, design the model accordingly and test actual unmarshalling behavior.

## 5. Configuring `Jaxb2Marshaller` with Schema Validation

In Spring OXM, `Jaxb2Marshaller` adapts JAXB. It discovers classes via `contextPath`, `classesToBeBound`, or other supported configs. To instruct JAXB to check payloads against an XSD during conversion, provide the appropriate **schema resource**.

Spring configuration example (assuming JAXB classes were generated from `orders.xsd` into `com.acme.orders.ws`):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrdersOxmConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.acme.orders.ws");

        // Enable JAXB XSD validation during unmarshalling/marshalling
        // through this marshaller.
        marshaller.setSchema(
                new ClassPathResource("xsd/orders.xsd"));

        return marshaller;
    }
}
```

Place the schema file at `src/main/resources/xsd/orders.xsd` so it is packaged on the classpath. `ClassPathResource` lets Spring read the resource even inside an executable JAR; avoid calling `resource.getFile()` if the application runs from a packaged JAR.

**Crucial condition:** This example only shows bean configuration. For it to take effect, the SOAP client or endpoint adapter must **actually use** the `ordersMarshaller` bean. If another execution path constructs its own `JAXBContext` or `Unmarshaller` without attaching the schema, that path will not validate.

### When the XSD Uses `xs:include` or `xs:import`

If `orders.xsd` references `common-types.xsd`, schema loading must resolve both paths and namespaces. Keep relative resource structures intact or configure an appropriate `LSResourceResolver`/XML Catalog. `Jaxb2Marshaller` provides schema resource and resource resolver properties depending on library version; test import resolution inside the **packaged artifact**, not solely inside an IDE.

Avoid passing an arbitrary list of XSDs into `setSchemas(...)` just to "hack around" reference failures. If an entry XSD already imports another schema and schemas get loaded twice or collide, errors can become even harder to diagnose. Compile the entrypoint schema cleanly and configure the marshaller with a consistent XSD graph.

### JAXB Validation Event Handler

JAXB provides `ValidationEventHandler` to decide whether to halt or proceed when a validation event occurs. Example choosing a **fail-on-error** policy (conceptual code for Jakarta JAXB):

```java
import jakarta.xml.bind.ValidationEvent;
import jakarta.xml.bind.ValidationEventHandler;

ValidationEventHandler strictHandler = event -> {
    // Optionally log warnings with sensitive data filtered out.
    if (event.getSeverity() == ValidationEvent.WARNING) {
        return true;
    }
    // ERROR or FATAL_ERROR: abort conversion.
    return false;
};

marshaller.setValidationEventHandler(strictHandler);
```

In the snippet above, `marshaller` is the `Jaxb2Marshaller` from the Spring config example; both belong in the corresponding bean configuration context. This is an **illustrative policy**: some warnings may still warrant rejection depending on business rules. Never install a handler that always returns `true` just to "ignore XSD errors," because the resulting Java object may violate the contract.

An event handler does not replace schema validation. To enforce `minExclusive`, `pattern`, `xs:sequence`, and enums per the XSD, the marshaller/unmarshaller must have a schema attached or an independent validator step must run.

## 6. Validating Payloads with a Spring-WS Interceptor

Spring-WS provides `PayloadValidatingInterceptor` to validate SOAP message payloads against an XSD. This validates at the **message boundary**, independent of whether the endpoint subsequently maps the payload with JAXB or handles `Source` manually.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
public class OrdersValidationBeans {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor payloadValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();
        validator.setXsdSchema(ordersSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        return validator;
    }
}
```

For the interceptor to run on the message flow, **register** it in Spring-WS's endpoint interceptor chain, typically via `WsConfigurer#addInterceptors`:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@EnableWs
@Configuration
public class OrdersWsConfig implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    public OrdersWsConfig(PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
```

When configured properly, XSD-invalid requests can be blocked **before** reaching the business endpoint. Response validation catches bugs when the server accidentally produces non-compliant XML. Test how the interceptor constructs SOAP Faults and logs errors in your specific Spring-WS version.

### Choosing Where to Validate

| Approach | Strength | Watch Out For |
| --- | --- | --- |
| JAXB with `Schema` attached | Catches errors along marshal/unmarshal paths going through JAXB | Misses other XML handling paths not using this bean |
| `PayloadValidatingInterceptor` | Covers SOAP payloads at the endpoint boundary, decoupled from Java bindings | Must be registered as an interceptor and resolve XSDs cleanly |
| Standalone JAXP `SchemaFactory` + `Validator` | Validates contracts and XML samples independently, great for CI | Must configure base URI and safe parser settings |
| Bean Validation on Java objects | Checks app/business constraints like `@NotNull`, `@Positive` | Does not replace XSD QNames, element ordering, or `xsi:nil` |

For services accepting external input, **boundary XSD validation** guarantees contract compliance regardless of JAXB mapping changes. You can add validation on the marshaller to catch errors on other conversion paths or on the client. If enabling both, monitor performance and error handling so you do not log duplicates or turn a single validation failure into two different SOAP Faults.

## 7. Classifying XML Errors by Root Cause Instead of a Single Exception Name

An exception such as `UnmarshallingFailureException` only tells you **the unmarshal step failed**. The underlying cause could be malformed XML, a wrong QName, an unparseable value, or XSD validation failure. Always record both the **pipeline stage** and the **root cause**.

| Error Group | Typically Detected At | Possible Signals / Exceptions | Handling Strategy |
| --- | --- | --- | --- |
| **Transport/HTTP** | HTTP client/server, TLS, proxy | Timeouts, connection refused, TLS handshake failure | Handle at transport layer; do not blindly convert into a SOAP Fault |
| **XML syntax** | XML parser/SOAP message factory | `SAXParseException`, `XMLStreamException`, or parser exceptions | Reject unreadable message; never invoke business logic |
| **SOAP protocol** | SOAP message factory/dispatcher | Wrong Envelope namespace, invalid Body, version mismatch | Classify as SOAP/protocol error; return Fault where possible |
| **Schema compilation** | Loading XSD, `SchemaFactory`, marshaller init | Missing import, bad type QName, invalid XSD | Configuration/deployment bug; catch at startup/CI |
| **Instance XSD validation** | Validator, schema-enabled JAXB, interceptor | Missing field, wrong `xs:sequence`, `minExclusive`, enum | Client/request fault for bad requests; server error for bad responses |
| **Unmarshal/mapping** | JAXB → Spring OXM | `UnmarshallingFailureException`, JAXB `UnmarshalException` | Inspect events/causes, bindings, and QNames; never guess it is user error |
| **Marshal/mapping** | Java → JAXB → XML | `MarshallingFailureException`, JAXB `MarshalException` | Check response model, root element, `JAXBElement`, annotations |
| **Java object validation** | Bean Validation/application service | `ConstraintViolationException` or domain exceptions | Distinguish business errors from contract errors |
| **Security** | TLS/WS-Security interceptor | Bad signature, untrusted certificate, expired timestamp | Handle per security policy without leaking sensitive details |
| **Response contract** | Outbound validator | Java response missing field when marshalled, XML violates XSD | Fix server; never blame a valid request |

**There is no strict one-to-one mapping between an error and a single exception class.** Spring OXM translates JAXB exceptions into `XmlMappingException` and subclasses like `UnmarshallingFailureException`/`MarshallingFailureException`, yet an XML error might already be caught earlier by the SOAP parser. Library versions and adapters can throw or wrap exceptions differently.

### Why Walk the Cause Chain?

Suppose logs show:

```text
org.springframework.oxm.UnmarshallingFailureException:
    JAXB unmarshalling exception
Caused by: jakarta.xml.bind.UnmarshalException
Caused by: org.xml.sax.SAXParseException:
    cvc-minExclusive-valid: Value '-10' is not facet-valid
```

This log snippet is **illustrative**, not an exact string guaranteed by every JAXB implementation. Someone catching only `UnmarshallingFailureException` might misdiagnose it as a JAXB annotation bug, whereas the nested `SAXParseException` reveals that the payload violated a schema facet.

Capture enough diagnostic context:

1. **Operation and payload QName** (namespace URI + local name), not just Java class names.
2. **Failed stage**: SOAP parse, validate, unmarshal, business logic, marshal, response validation.
3. **Exception class and root cause**, with messages sanitized of sensitive data.
4. **XML location** (line/column if supplied by the parser) and field path when available.
5. **Active contract/schema version** and request correlation ID.

Never log entire SOAP Bodies containing personal data, tokens, signatures, or payment details just to troubleshoot an XML conversion error.

## 8. Common JAXB Conversion Errors

### 8.1. Incorrect Root Element or Missing Annotation

If the schema defines a global element `SubmitOrderRequest`, yet code marshals an object lacking a matching `@XmlRootElement`, JAXB may not know the root QName. Use the XJC-generated factory method/`JAXBElement` when required by the binding:

```java
// Illustrative example; exact API depends on generated JAXB model.
SubmitOrderRequest request = new SubmitOrderRequest();
request.setOrderId("ORD-0027");
request.setAmount(new java.math.BigDecimal("125.50"));

// When ObjectFactory exposes the matching factory method:
ObjectFactory factory = new ObjectFactory();
JAXBElement<SubmitOrderRequest> root =
        factory.createSubmitOrderRequest(request);
```

This code illustrates the **case where `ObjectFactory` returns a `JAXBElement`**. For global elements with anonymous complex types, XJC may generate a class annotated with `@XmlRootElement` allowing direct marshalling; for global elements referencing named complex types, `JAXBElement` is typically needed. Inspect the actual generated classes and annotations—never alter the XSD solely to work around a root marshalling error.

### 8.2. Namespace or Element Name Mismatch

```xml
<!-- Wrong business namespace despite identical local name -->
<ord:SubmitOrderRequest
    xmlns:ord="https://example.com/orders/v2">
    ...
</ord:SubmitOrderRequest>
```

If an endpoint uses `@PayloadRoot(namespace="https://example.com/orders/v1", localPart="SubmitOrderRequest")`, a `v2` payload may fail endpoint routing **before JAXB even runs**. In other cases it reaches unmarshalling and fails as an unexpected element. Compare the SOAP Body QName, published WSDL/XSD, and the client's schema.

### 8.3. String Cannot Be Converted to the Java Type

In XML, element content is character text; JAXB must map `xs:decimal` into a Java type like `BigDecimal`. The value `abc` is not a valid decimal. Depending on how the JAXB runtime handles validation events, unmarshalling may throw an exception or fail to populate the expected value. Always inspect both the XSD and the resulting object if you allow processing to continue on events.

### 8.4. Missing vs. Nil vs. Empty

A `minOccurs="0"` field can be **absent**; a `nillable="true"` element can carry `xsi:nil="true"`; for `xs:string`, an empty tag can mean `""`. JAXB maps these differently depending on codegen and `JAXBElement`.

A Java `String` equal to `null` **cannot always tell** whether the client omitted the field or sent nil. If an update operation must distinguish "leave unchanged" from "clear value," the schema and binding must preserve presence metadata. Validation cannot recover state already lost during mapping.

## 9. SOAP Faults: Accurate Error Classification Helps Partners Recover

Do not turn every XML conversion failure into a generic "Internal Server Error." Services should follow clear fault conventions matching the SOAP version and error nature:

| Scenario | Fault Direction | Reason |
| --- | --- | --- |
| Malformed/syntactically broken SOAP request | Sender/client fault if a SOAP response can still be formed | Client must fix its message |
| Request violates XSD | SOAP 1.1 `Client`, SOAP 1.2 `Sender` per policy | Request breaks the contract |
| Valid XML violating business rules | Explicit business fault defined in XSD/WSDL when appropriate | Client can handle by business error code |
| Server response fails marshalling or violates XSD | SOAP 1.1 `Server`, SOAP 1.2 `Receiver`, or server error | Bug in server implementation |
| WS-Security validation fails | Fault/challenge per security policy and integration profile | Avoid leaking signature/key details |
| Connection drop or timeout before receiving SOAP response | HTTP/transport error; there may be no SOAP Fault | Cannot assume whether server produced an XML response |

SOAP 1.1 Fault example for a schema-violating request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.com/orders/faults/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request violates XML contract</faultstring>
            <detail>
                <err:ValidationFault>
                    <err:code>INVALID_AMOUNT</err:code>
                    <err:field>amount</err:field>
                </err:ValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

`err:ValidationFault` is an **illustrative element**, which must be declared in the XSD and, when required by the contract, exposed via `wsdl:fault`. SOAP 1.2 uses a different Fault structure with `Code`, `Reason`, and `Detail`; never reuse a SOAP 1.1 fault fragment for SOAP 1.2 merely by swapping the Envelope namespace.

In Spring-WS, use `EndpointExceptionResolver`, `SoapFaultMappingExceptionResolver`, or `SoapFaultAnnotationExceptionResolver` depending on policy and version. **Do not catch every exception and label it a Client Fault**: response marshalling errors, missing schemas, or server bugs belong to server faults.

A request XSD error caught by `PayloadValidatingInterceptor` usually triggers before the endpoint; exact fault generation depends on interceptor/endpoint configuration. If combining multiple validation layers, test the actual Fault returned rather than assuming all exceptions pass through the same exception resolver.

## 10. Designing Error Classification in Code

At the application layer, separate **contract errors** from **business errors** using meaningful exception types or error codes:

```java
public final class InvalidOrderException extends RuntimeException {
    private final String code;

    public InvalidOrderException(String code, String message) {
        super(message);
        this.code = code;
    }

    public String getCode() {
        return code;
    }
}
```

Inside a service, assuming `SubmitOrderRequest` already passed schema validation:

```java
public SubmitOrderResponse submitOrder(SubmitOrderRequest request) {
    // Business validation that XSD cannot express.
    if (!customerService.isActive(request.getOrderId())) {
        throw new InvalidOrderException(
                "ORDER_NOT_ALLOWED",
                "Order is not eligible for processing");
    }

    return orderService.submit(request);
}
```

Both snippets are **conceptual code**, assuming `customerService`, `orderService`, and corresponding JAXB classes exist. Real checks must use the application's actual domain objects and identifiers.

For errors raised inside OXM, preserve context to translate them into the right Fault. Conceptual classification flow:

```text
if SOAP Envelope cannot be parsed/built:
    classify as parser/protocol error; return SOAP Fault if transport permits
if payload violates XSD:
    request -> Client/Sender fault; response -> Server/Receiver fault
if JAXB fails:
    inspect root cause, QName, schema, and conversion direction
    never assume every JAXB exception is the client's fault
if business rules reject:
    return contract-defined business fault
if WS-Security rejects:
    return fault/challenge per security policy
if network drops:
    surface transport error; server execution state may be unknown
```

This is a decision flow, **not boilerplate catch logic to copy-paste mechanically**. Whether to return a WSDL-declared Fault or a protocol Fault depends on the contract, SOAP binding, and framework.

### Client-Facing Error Messages vs. Server Logs Must Differ

Clients should receive stable error codes, enough detail to fix their request, and—where allowed—the offending field name. Servers can log stack traces, root causes, and schema versions internally for diagnostics. Never expose class names, filesystem paths, keystore details, private keys, stack traces, or payloads containing sensitive data inside `faultstring`/`detail`.

## 11. Low-Level Schema Checks with JAXP to Isolate Bugs

When diagnosing XSD bugs independently of Spring-WS and JAXB, use JAXP's `SchemaFactory` and `Validator`. This cleanly separates:

- **Schema compilation fails:** broken XSD syntax, broken import/include, unresolved type.
- **Schema compilation succeeds, XML validation fails:** instance violates the XSD.
- **Both succeed, JAXB fails:** likely a binding, `JAXBContext`, annotation, or runtime difference issue.

Java example accepting trusted local XSD and XML files:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXParseException;

public final class ValidateOrderXml {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: ValidateOrderXml <orders.xsd> <order.xml>");
        }

        File xsdFile = new File(args[0]);
        File xmlFile = new File(args[1]);
        if (!xsdFile.isFile() || !xmlFile.isFile()) {
            throw new IllegalArgumentException("Missing XSD or XML file");
        }

        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        // Allow only controlled local schema imports.
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");

        try {
            Schema schema = factory.newSchema(xsdFile);
            System.out.println("Schema compilation: PASS");

            Validator validator = schema.newValidator();
            validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");
            validator.validate(new StreamSource(xmlFile));
            System.out.println("Instance validation: PASS");
        } catch (SAXParseException ex) {
            System.err.printf("XML/XSD error at %s:%d:%d%n",
                    ex.getSystemId(),
                    ex.getLineNumber(),
                    ex.getColumnNumber());
            System.err.println(ex.getMessage());
            throw ex;
        }
    }
}
```

Reference commands to run manually:

```text
javac ValidateOrderXml.java
java ValidateOrderXml orders.xsd request.xml
```

This illustrative program **has not been executed within this article**. In multi-file XSD projects, import paths must resolve relative to `orders.xsd`'s base URI or via a configured resolver/catalog. Default JAXP in most JDKs supports XSD 1.0; XSD 1.1 features like `xs:assert` require a dedicated XSD 1.1–capable processor.

Note that `javax.xml.validation` and `javax.xml.XMLConstants` belong to **JAXP in Java SE**, not legacy `javax.xml.bind`. A Jakarta XML Binding 4 project still uses these standard Java SE JAXP classes for XSD validation.

## 12. XML Security During Mapping

When accepting SOAP from untrusted or semi-trusted clients, validation addresses only part of the risk. XML parsers and resource resolvers face threats from external entities (XXE), external DTDs/schemas, oversized inputs, and excessive structural complexity. Implement layered defenses:

1. **Lock down schema sources:** use version-controlled XSDs; restrict network access during runtime schema compilation.
2. **Harden parsers:** enable secure processing where appropriate; block unintended external entities/DTDs; enforce parser/framework resource limits.
3. **Never trust client-supplied `schemaLocation`:** validate solely against server-controlled schemas, never fetching arbitrary URLs from SOAP payloads.
4. **Enforce size and time bounds:** HTTP body limits, request timeouts, element counts/data sizes, and XML complexity guards.
5. **Authenticate and protect integrity:** HTTPS/TLS secures the channel; WS-Security protects SOAP contents with signatures, encryption, and tokens; neither replaces XSD validation.
6. **Verify the exact signed data:** with XML Signature, prevent authenticating one node while processing another via SOAP structure manipulation; enforce WS-Security policy and guard against XML signature wrapping.

Never parse SOAP Bodies with regex or concatenate strings to patch invalid XML before handing it to JAXB. That can corrupt QNames, break XML signatures, or make post-validation data differ from what the application processes.

## 13. Testing Requests and Responses Across All Three Layers

Testing can be split into **schema unit tests**, **JAXB/OXM unit tests**, and **Spring-WS message tests**.

**Layer 1 — Standalone XSD:** pass an XML fragment or complete instance to a schema compiler/validator independently of JAXB. Separate well-formed XML tests from schema-valid XML tests.

**Layer 2 — JAXB/OXM:** use a schema-configured `Jaxb2Marshaller` to marshal/unmarshal sample XML, checking Java values, QNames, enums, `BigDecimal`, absent/nil states, and root elements. Also test invalid outbound response marshalling.

**Layer 3 — Spring-WS:** use `MockWebServiceClient` to test endpoints/interceptors/responses and `MockWebServiceServer` to test clients. Send payloads inside SOAP messages through real adapters; verify Fault codes, details, and that business logic never runs on invalid requests.

### Illustrative Test Matrix

| Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| V01 | Valid request from section 3 | XSD PASS, unmarshal PASS, business service invoked |
| V02 | Missing closing tag `</ord:amount>` | Rejected by XML parser |
| V03 | SOAP 1.2 Envelope sent to a SOAP 1.1–only endpoint | Appropriate protocol/version error |
| V04 | `orderId=ORD-27` | XSD FAIL due to pattern |
| V05 | `amount=-10` | XSD FAIL due to `minExclusive` |
| V06 | `amount=abc` | Invalid XML type; validation/conversion raises error |
| V07 | `currency=EUR` | XSD FAIL due to enum |
| V08 | Omitting `currency` | XSD FAIL due to required field |
| V09 | Swapping `currency` and `amount` order | XSD FAIL due to sequence |
| V10 | `customerNote` absent | Valid because `minOccurs=0` |
| V11 | `customerNote xsi:nil=true` | XSD FAIL because not nillable |
| V12 | Payload root has right local name, wrong namespace | Fails contract/endpoint mapping |
| V13 | Imported XSD missing after packaging | Schema compilation/configuration error |
| V14 | Java response missing `confirmationId` | Response validation FAIL if emitted XML lacks required field |
| V15 | Marshalling object without root mapping | JAXB marshalling error or needs `JAXBElement` |
| V16 | XSD-valid request, ineligible order | Business fault, not misclassified as an XML error |
| V17 | XSD-valid SOAP body with invalid WS-Security signature | Rejected by security validation |
| V18 | Valid response marshalled and unmarshalled | Round-trip preserves values, QNames, and types |
| V19 | Unmarshaller with event handler always returning true | Test exposes risk of accepting invalid payloads |
| V20 | Client calls wrong URL or fails TLS trust | Transport error; do not expect a SOAP Fault from endpoint |

For cases V04–V11, send **complete SOAP requests** keeping `orderId` and other required fields valid aside from the single attribute under test. For V14, catching bugs before responses leave the server requires enabling response validation on the appropriate marshaller/interceptor. For V18, compare XML using namespace-aware comparison rather than treating a prefix change from `ord` to `ns2` as a contract break when URI and local name are unchanged.

### What Must Tests Assert?

Do not merely check that an exception was thrown. A strong test verifies:

- The failure is caught at the **right layer**—for example, schema validation rather than a `NullPointerException` inside a service.
- On invalid requests, **business logic does not execute** when the validator sits in front of the endpoint.
- On invalid responses, the server does not return a seemingly valid SOAP success that breaks the contract.
- SOAP Faults emit **stable contract codes/details** without leaking internal details.
- Upgrading JAXB/Spring-WS versions does not silently disable schema validation or alter wire messages unexpectedly.

## 14. Diagnostic Scenario: Misleading "JAXB Conversion Failed" Error

Suppose a partner sends:

```xml
<ord:SubmitOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-0027</ord:orderId>
    <ord:amount>-10</ord:amount>
    <ord:currency>USD</ord:currency>
</ord:SubmitOrderRequest>
```

Server logs report "JAXB unmarshalling exception," yet the root cause is `amount=-10` violating `minExclusive=0`.

Investigation steps:

1. **Check well-formed XML:** tags and namespaces are intact; no syntax error.
2. **Identify schema/version:** request carries QName `{https://example.com/orders/v1}SubmitOrderRequest`; match it against the exact XSD used by the server.
3. **Validate independently:** against `orders.xsd`, `amount` fails the positive-value facet; this is a request schema violation.
4. **Inspect OXM setup:** does the marshaller have a schema attached? Is the endpoint protected by an interceptor? Does the validation event handler continue on `ERROR`?
5. **Classify the Fault:** for SOAP 1.1 per service policy, respond with a client/schema fault (e.g., `soap:Client`) and code `INVALID_AMOUNT` without exposing internals.
6. **Regression test:** resend `amount=10` to confirm unmarshalling and business flow work; send `amount=abc` to confirm type errors are also blocked.

After fixing this, if you still hit "JAXB conversion failed" on `SubmitOrderResponse`, shift investigation to **outbound marshalling**: response JAXB class lacking `@XmlRootElement`, Java response missing required data, wrong `ObjectFactory` usage, or mismatched response schema. Never blame every server-side JAXB error on the client.

## 15. Pre-Release Checklist for SOAP Services

1. **XSD/WSDL and JAXB models share the same version**, including namespaces, element names, enums, ordering, and response structure.
2. **Well-formed XML, SOAP protocol, XSD-valid, and business-valid** are clearly distinguished in docs and logs.
3. **Marshaller/unmarshaller actually uses the schema** if validating at the JAXB layer, with a controlled `ValidationEventHandler`.
4. **Interceptor is registered** if using `PayloadValidatingInterceptor`, validating requests and responses as needed.
5. **Schema imports/includes resolve after packaging**, with no reliance on local developer filesystem paths.
6. **Parsers are hardened**, enforcing external entity/DTD/schema restrictions and resource limits.
7. **JAXB roots, `ObjectFactory`, and `JAXBElement` are handled properly**, preventing QName marshal/unmarshal bugs.
8. **Exceptions are classified by root cause and direction**, not by a single exception class name.
9. **SOAP Faults carry clear semantics**, distinguishing request faults from response/server faults and publishing fault details per contract.
10. **Sensitive data is never logged or echoed** inside SOAP bodies, Faults, or exceptions across XML and WS-Security handling.
11. **Separate tests exist for XSD-invalid XML and business faults**, proving endpoints do not run when validators block requests.
12. **Client and server interoperability tests pass**, covering SOAP version, WSDL/XSD, certificates, WS-Security policies, and boundary data cases.

**Conclusion:** A `Jaxb2Marshaller` converting XML cleanly does not mean the payload is XSD-valid or business-valid. In Spring-WS, place schema validation at the proper checkpoint, distinguish parser, SOAP, schema, JAXB, business, and security errors, and return Faults aligned with the error source. When both marshalling and unmarshalling are tested against the XSD/WSDL contract, contract-first SOAP services stay reliable and easy to integrate.

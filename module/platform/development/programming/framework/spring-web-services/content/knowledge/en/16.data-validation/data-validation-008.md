# Validation in OXM and Avoiding Unnecessary Duplicate Processing

A SOAP request can **parse as XML** and **unmarshal into a Java object**, yet still **violate the XSD**: missing a required element, using the wrong namespace, breaking `xs:sequence` order, or sending a negative number for `xs:positiveInteger`. Conversely, an XSD-valid request is not automatically business-valid: the order ID might not exist, the customer might not be permitted to buy, or credit limits may be exceeded. Validating at the wrong layer lets bad data slip through; enabling the identical check across too many layers wastes CPU, memory, and redundant XML parsing passes without meaningfully increasing reliability.

This lesson belongs to the **Data Validation** chapter of the **SPRING_WEB_SERVICES** module. In **contract-first** SOAP development with Spring Web Services (Spring-WS), you design XSD/WSDL first, use JAXB and Spring OXM to map XML–Java, implement endpoints and SOAP clients, and organize validation, SOAP Faults, interceptors, XML security, WS-Security, and compatibility testing. Here the focus is on **validation in `Jaxb2Marshaller`**, **SOAP-boundary validation via interceptors**, and **how to avoid redundant validation, parsing, and marshalling/unmarshalling**.

Examples target Jakarta-generation Spring-WS/Spring Framework, modern Java, and WSDL 1.1 document/literal with SOAP 1.1 over HTTP. Code snippets illustrate a Spring Boot/Spring-WS application that already has servlet configuration, endpoints, and compatible libraries; supply missing pieces if used standalone.

## 1. "Validation" Encompasses Multiple Distinct Checks

You cannot lump every check into one generic `validate()` call.

| Check Layer | Question Answered | Example | Typical Component |
| --- | --- | --- | --- |
| **XML well-formedness** | Is the XML syntactically valid? | Missing closing tag, undeclared prefix | XML parser / SOAP message factory |
| **SOAP protocol** | Are Envelope and version right? | SOAP 1.2 sent to SOAP 1.1-only endpoint | Spring-WS, SOAP message factory |
| **XSD schema validation** | Does payload match QNames, types, order, occurrences? | `quantity=-2`, missing `orderId` | `PayloadValidatingInterceptor`, schema-enabled JAXB, or JAXP `Validator` |
| **JAXB/OXM mapping** | Can XML map to typed Java objects? | Missing root element, adapter mismatch | `Jaxb2Marshaller` |
| **Bean/business validation** | Are values valid for the application? | Unregistered customer ID, total exceeds limit | Business service, Jakarta Bean Validation where appropriate |
| **Authorization** | Can the principal invoke this operation? | Calling order API for another tenant | Security/authorization layer |
| **WS-Security** | Are signatures, tokens, timestamps, signed parts trustworthy? | Invalid XML Signature, expired timestamp | WSS4J/Spring-WS Security |
| **TLS/transport** | Are connection certificates and peer identity trusted? | Hostname mismatches certificate | HTTP/TLS stack |

**XSD-valid does not mean business-valid; successful JAXB unmarshalling does not mean XSD-valid; a valid signature does not replace XSD checks.** Use this principle to position checks intentionally rather than "turning everything on everywhere" or "relying on JAXB alone".

```mermaid
flowchart TD
    A["HTTP SOAP request"] --> B["SOAP parse & protocol"]
    B --> C["WS-Security / trust, if applicable"]
    C --> D["XSD validation at chosen boundary"]
    D --> E["JAXB / Spring OXM unmarshal"]
    E --> F["Business validation & authorization"]
    F --> G["Execute business logic"]
    G --> H["JAXB marshal response"]
    H --> I["Response XSD validation if required by policy"]
    I --> J["SOAP response / Fault"]
```

This diagram shows **layered responsibilities**, not an invariant callback order across every Spring-WS setup. Exact ordering of signature verification, validation, dispatch, and unmarshalling depends on Spring-WS infrastructure, interceptors, and policies; test against your concrete runtime configuration. Especially with signed XML, never transform data in a way that causes business logic to process content different from what was verified.

## 2. The XSD Contract as the Validation Standard

Assume a `CreateOrder` service accepting order ID, quantity, and unit price. The contract contains:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:o="https://example.org/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{4,12}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="o:OrderIdType"/>
                <xs:element name="quantity"
                            type="xs:positiveInteger"/>
                <xs:element name="unitPrice"
                            type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="o:OrderIdType"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Saved illustratively at `src/main/resources/xsd/orders-v1.xsd`. In document/literal WSDL, `wsdl:message` references the two **global elements** `CreateOrderRequest` and `CreateOrderResponse` in this namespace.

### 2.1. Valid Request

```xml
<o:CreateOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
    <o:quantity>2</o:quantity>
    <o:unitPrice>125000.00</o:unitPrice>
</o:CreateOrderRequest>
```

Over SOAP, this element sits inside `soap:Body`; the full `soap:Envelope` is not bound as the JAXB root object.

### 2.2. Schema Errors to Catch

| Input XML | Why It Fails XSD |
| --- | --- |
| Missing `orderId` | Default `minOccurs` is 1 |
| `quantity` is `0` or `-1` | Violates `xs:positiveInteger` |
| `orderId` is `ORDER-1` | Violates pattern `ORD-[0-9]{4,12}` |
| `unitPrice` before `quantity` | Violates `xs:sequence` |
| Unqualified `<orderId>` child | Violates `elementFormDefault="qualified"` |
| Extra `<promoCode>` at end | Element absent from XSD, no wildcard |
| `unitPrice` is `not-a-number` | Invalid `xs:decimal` representation |

**The XSD cannot determine** whether `orderId` exists in the database, `unitPrice` matches the catalog, or the caller is authorized to order. Those checks belong in the business and security layers.

### 2.3. Java Types Mapped by JAXB

When generating Jakarta JAXB classes from the schema, common mappings are:

| XSD | Typical Java Type | Note |
| --- | --- | --- |
| `xs:string` / `OrderIdType` | `String` | JAXB does not enforce patterns by default unless validation is enabled |
| `xs:positiveInteger` | `BigInteger` | Do not assume positivity is checked without XSD validation |
| `xs:decimal` | `BigDecimal` | Avoids precision loss for monetary values |
| `xs:boolean` | `boolean` or `Boolean` | Depends on generated binding and occurrence/nillability |

Never arbitrarily edit Java types and assume the XSD changes with them. In contract-first development, **the schema is the contract source**; when changing the schema, regenerate classes/bindings and test existing consumers.

## 3. Marshalling, Unmarshalling, and Validation in OXM

**Spring OXM** provides `org.springframework.oxm.Marshaller` and `Unmarshaller` to convert objects ↔ XML via `javax.xml.transform.Result`/`Source` (JAXP/Java SE types). `Jaxb2Marshaller` is the implementation using Jakarta JAXB on Jakarta-era Spring Framework.

Two operations:

```text
Client Java object
    │
    ├── marshalling: Java → XML payload
    ▼
SOAP Body XML
    │
    └── unmarshalling: XML payload → Java
            ▼
        Server Java object
```

**By default, JAXB mapping does not necessarily perform full XSD validation.** Objects with `null` fields marked `required` in the schema can still be instantiated or unmarshalled in some configurations; never treat `@XmlElement(required=true)` as a "catch-all filter for bad data".

### 3.1. JAXB API and Runtime Provider Are Two Separate Things

A Spring Boot/Spring-WS application using Jakarta JAXB typically requires:

```text
jakarta.xml.bind:jakarta.xml.bind-api       (JAXB API)
org.glassfish.jaxb:jaxb-runtime            (JAXB provider)
org.springframework:spring-oxm             (Spring OXM)
org.springframework.ws:spring-ws-core      (Spring-WS)
```

These dependencies may already be pulled in by starters/BOMs; inspect your **runtime dependency graph** rather than declaring duplicates or overriding incompatible versions. Spring-WS uses SAAJ or the configured message factory to handle the SOAP Envelope—the JAXB marshaller does not construct the Envelope.

### 3.2. When Does JAXB Perform Schema Validation?

At low-level JAXB, you can create a `Schema` and attach it to `Marshaller`/`Unmarshaller` via `setSchema(...)`. Spring OXM wraps this via configuration on `Jaxb2Marshaller`:

```java
marshaller.setSchema(
        new ClassPathResource("xsd/orders-v1.xsd"));
```

When a schema is configured, Spring OXM/JAXB validates during **marshalling/unmarshalling calls** routed through that marshaller. Exact error conditions and details depend on the provider, `ValidationEventHandler`, and XML source type; verify on your actual runtime.

Distinctions:

- **Validation during unmarshalling:** does incoming external XML match the schema when read into objects?
- **Validation during marshalling:** does the outbound Java object serialize into schema-compliant XML?
- **Validation across full SOAP request/response:** performed at the message boundary via a dedicated interceptor if configured.

A schema-configured `Jaxb2Marshaller` bean **does not automatically enable** validation across the entire Spring-WS server if server endpoints/adapters do not use that bean. Conversely, a server XSD interceptor does not automatically validate marshalling inside a separate SOAP client.

## 4. Configuring `Jaxb2Marshaller` with an XSD

Assume `CreateOrderRequest` and `CreateOrderResponse` are generated from the XSD. Spring OXM bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderOxmConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(
                CreateOrderRequest.class,
                CreateOrderResponse.class);
        marshaller.setSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));

        // Payloads do not need DTDs or external entities.
        marshaller.setSupportDtd(false);
        marshaller.setProcessExternalEntities(false);
        return marshaller;
    }
}
```

Under Spring IoC, the container initializes the bean and manages its lifecycle. If instantiating `Jaxb2Marshaller` with `new` inside a unit test, configure all properties and invoke `afterPropertiesSet()` before use.

**Prerequisites for this example to work:**

1. Both classes are generated/mapped from the matching schema, namespace, and Jakarta JAXB version.
2. `xsd/orders-v1.xsd` is present on the classpath.
3. `JAXBContext` recognizes the root elements to marshal/unmarshal; generated models may use `ObjectFactory` and `JAXBElement<?>` instead of `@XmlRootElement`.
4. JAXB API and runtime provider share a compatible generation/version.
5. If the schema imports multiple XSDs, configure the full schema graph and a trusted secondary-document resolution mechanism.

### 4.1. Why Reuse a Single Marshaller Bean?

Building a `JAXBContext` incurs metadata-scanning cost. `Jaxb2Marshaller` is a reusable Spring component that manages creating low-level `Marshaller`/`Unmarshaller` instances per invocation. **Never create a new `JAXBContext`/`Jaxb2Marshaller` on every HTTP request** just to enable schema validation.

Never share a single mutable `jakarta.xml.bind.Marshaller` or `Unmarshaller` instance across threads. `JAXBContext` and Spring-managed `Jaxb2Marshaller` have different thread-safety guarantees than low-level objects with mutable properties.

### 4.2. XSD `import`/`include` and Schema Source Locations

Schemas often use `xs:include`/`xs:import`:

```xml
<xs:include xmlns:xs="http://www.w3.org/2001/XMLSchema"
            schemaLocation="order-types.xsd"/>
```

Relative paths resolve against the root schema's base URI and how `SchemaFactory`/Spring supplies resources. To lock production down from external network access, package XSDs on the classpath or use a controlled resolver/allowlist.

**Never enable unrestricted URL/file access** just so schemas load. Separate two moments:

- **Loading schemas from trusted sources:** resolve approved XSD imports/includes.
- **Validating untrusted runtime data:** forbid DTDs, external entities, and unapproved external resources.

A schema referencing an unreachable URL can cause **bean initialization to fail**; that is a server configuration error, not a client XML error.

## 5. Validating at the SOAP Boundary with `PayloadValidatingInterceptor`

Spring-WS supports validating SOAP request/response payloads at the endpoint pipeline using `PayloadValidatingInterceptor`, instead of forcing every endpoint to parse and validate XML manually.

Example configuring schema and interceptor beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderValidationBeans {

    @Bean
    public XsdSchema ordersXsdSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor orderPayloadValidator(
            XsdSchema ordersXsdSchema) {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersXsdSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
```

To make the interceptor run, **it must be registered** in the pipeline:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class OrderValidationConfigurer implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    public OrderValidationConfigurer(
            PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
```

These two `public` classes belong in **separate Java files**. Separating bean definitions from the configurer clarifies lifecycle dependencies and avoids injecting a bean defined inside the `@Configuration` currently being constructed. In applications with multiple interceptors, verify `addInterceptors` order against real security and policy requirements.

### 5.1. What Does the Interceptor Validate?

`PayloadValidatingInterceptor` primarily validates the **XML payload**, i.e., the business element inside the SOAP Body. It **does not automatically validate the entire SOAP Envelope, HTTP headers, or arbitrary SOAP Headers**. Custom headers like `RequestContext` need dedicated header processing/validation. For `wsse:Security`, XSD validation also **does not replace** verifying signatures, tokens, timestamps, or certificate trust.

Example server input:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.org/orders/v1">
    <s:Header/>
    <s:Body>
        <o:CreateOrderRequest>
            <o:quantity>2</o:quantity>
            <o:orderId>ORD-1001</o:orderId>
            <o:unitPrice>125000.00</o:unitPrice>
        </o:CreateOrderRequest>
    </s:Body>
</s:Envelope>
```

The SOAP Envelope parses cleanly, yet the Body violates `xs:sequence` ordering. An interceptor configured with the right XSD rejects the request per its validation error handling. **The endpoint does not need to query a database to catch this error.**

### 5.2. Request Validation and Response Validation

| `validateRequest` | `validateResponse` | Meaning |
| --- | --- | --- |
| true | false | Validates inbound requests at ingress; does not validate outbound XML |
| false | true | Validates outbound output; does not replace protecting against external requests |
| true | true | Validates both directions at the endpoint boundary |
| false | false | Performs no XSD validation via this interceptor |

Pick settings based on risk and where other checks run; **never disable request validation simply because business validation exists**. For response validation, failures usually indicate a **server bug or contract drift**; logging/exception mapping and whether a clean SOAP Fault can be emitted depend on response lifecycle and framework configuration.

If an application exposes multiple operations, a single schema may not fit every payload. Scope interceptors properly or configure a schema set covering the operations, then test requests for every operation.

## 6. Should You Validate in Both OXM and the Interceptor?

There is no universal "always enable both" or "only use one layer" rule. Evaluate **data sources**, **trust boundaries**, **which components actually invoke the marshaller**, and **what a second pass buys you**.

### 6.1. Model A: Validate SOAP Body at Ingress/Egress

```text
SOAP Request
  → PayloadValidatingInterceptor (XSD request)
  → JAXB unmarshal (mapping, without re-enabling schema)
  → Business validation / authorization
  → Service
  → JAXB marshal response
  → PayloadValidatingInterceptor (XSD response)
  → SOAP Response
```

Appropriate when:

- All endpoint requests are validated at the SOAP boundary.
- The endpoint adapter maps payloads to Java objects without needing duplicate schema checks inside the same pipeline.
- You want one consistent place to raise contract request errors.
- You want to verify outbound responses conform to the XSD.

In this model, the server's `Jaxb2Marshaller` **may omit `setSchema(...)`** once you verify the interceptor runs and covers the payloads. **Never remove the schema from a marshaller shared with other flows** (e.g., clients or offline XML jobs) without checking those flows' trust boundaries.

### 6.2. Model B: Validate Directly in OXM

```text
Non-SOAP XML source / client XML response
  → Jaxb2Marshaller.unmarshal(Source) + Schema
  → Business validation
  → Java object

Java object ready for XML output
  → Jaxb2Marshaller.marshal(... ) + Schema
  → XML output
```

Appropriate when:

- The same marshaller is invoked directly by batch jobs, message consumers, SOAP clients, or paths lacking `PayloadValidatingInterceptor`.
- You want an invariant that "any XML passing through this OXM component must match the schema".
- You need to catch XSD-invalid Java objects before emitting them externally.

**Limitation:** a schema on a client marshaller does not protect **server** endpoints. Verify every bean, adapter, and data path independently.

### 6.3. Model C: Intentional Two-Pass Validation

There are legitimate cases for validating again:

1. SOAP ingress validates XSD to return standard errors to partners.
2. The application transforms data or mutates objects per business logic.
3. Before publishing to a **different contract** or crossing a **different trust boundary**, validate the newly produced XML.

Here the two passes **do not duplicate work**, because the data or trust boundary changed. Likewise, response validation checks **newly generated output**, not the original request.

Conversely, running identical schema validation on the **exact same unchanged payload** right before JAXB unmarshalling and then again inside JAXB unmarshalling—with no intervening logic or trust-boundary change—simply wastes resources.

### 6.4. Decision Matrix

| Context | Primary XSD Validation Point | Second Pass Needed? |
| --- | --- | --- |
| Contract-first SOAP server with clear ingress | `PayloadValidatingInterceptor` request | Do not re-enable schema on identical XML in JAXB by default |
| SOAP server guaranteeing contract-compliant responses | Interceptor response **or** schema-enabled OXM marshal | Pick one primary point; add another only with reason |
| SOAP client receiving untrusted partner responses | Schema-enabled OXM unmarshal or dedicated client boundary validation | Client protection needed; server endpoint interceptor does not cover it |
| Batch job reading XML from partner files | JAXB/JAXP validator right at ingestion | No SOAP interceptor exists |
| Validated XML subsequently transformed | Validate output at new boundary | Yes, because the data changed |
| Business service accepting Java objects from many sources | Business validation, authorization | XSD validation only on XML sources needing contract enforcement |
| Custom SOAP Header needing its own schema | Header marshaller/validator | Body-focused `PayloadValidatingInterceptor` is not enough |
| Signed WS-Security messages | Security interceptor with signed-part policy | XSD validation still needed if data must conform to schema |

This is a **decision framework**, not a mandatory Spring-WS default. When compliance rules apply, document checkpoints and test evidence; performance tuning must never trade away required security controls.

## 7. Avoiding Duplicate Parsing and `Source` Consumption Bugs

Validation costs more than CPU: depending on representation, **re-reading XML** can break the pipeline.

### 7.1. `StreamSource` and `StAXSource` Are Typically Single-Use

```java
// ERROR-PRONE PATTERN if Source wraps a single-use Reader/InputStream.
Source payload = new StreamSource(inputReader);
schemaValidator.validate(payload);
Object request = jaxbMarshaller.unmarshal(payload); // May hit EOF!
```

A `StreamSource` wrapping a `Reader` or `InputStream` does not automatically buffer a re-readable copy. `StAXSource` relies on a stateful cursor/event reader. After the validator reads to the end, the subsequent unmarshal call may encounter EOF or a mispositioned cursor.

If two independent passes are required, reopen the source:

```java
String xml = /* Size-checked XML intentionally buffered */;
try (StringReader r1 = new StringReader(xml);
     StringReader r2 = new StringReader(xml)) {
    validator.validate(new StreamSource(r1));
    Object request = marshaller.unmarshal(new StreamSource(r2));
}
```

This snippet assumes `validator` is a JAXP `javax.xml.validation.Validator`, `marshaller` is Spring OXM, and imports are present. This **reads twice** and is not a default optimization: use it only when genuinely needed or when APIs cannot share results. For large XML payloads, avoid buffering unbounded raw `String`s or logging full payloads for "convenience".

### 7.2. DOM Can Be Re-Read, Yet Holds the Tree in RAM

When multiple checks or lookups target a small-to-medium document, parse DOM safely once, create `DOMSource`s, and reuse the tree:

```java
Document document = /* DOM parsed with a hardened parser */;
Source sourceForValidation = new DOMSource(document);
Source sourceForMapping = new DOMSource(document);

validator.validate(sourceForValidation);
Object request = marshaller.unmarshal(sourceForMapping);
```

DOM avoids re-parsing the byte stream, yet **does not eliminate schema traversal or JAXB costs**; each consumer still processes the tree for its own job. Never share mutable DOM trees across requests or mutate them after signature verification without strict control.

### 7.3. Spring-WS Message Factories and Interceptors May Buffer

In live SOAP pipelines, `SaajSoapMessageFactory` or similar providers may already hold the message in an in-memory tree; interceptors and JAXB can read the payload from that representation. Thus "enabling interceptor + JAXB" **does not always mean parsing raw HTTP bytes twice**. However, multiple XML tree traversals, temporary objects, or canonicalization passes can still occur.

**Measure the real pipeline** before drawing conclusions:

- CPU with request/response validation in one place versus two places.
- Memory/GC under XML with many elements.
- Number of conversions among `Source`, `Result`, DOM, and JAXB objects.
- Cost of WS-Security signature verification and schema imports.
- P95/P99 latency on representative payloads.

Never claim `StAXSource` is always faster than DOM or `StreamSource` always saves RAM; a downstream consumer may materialize the entire document anyway.

## 8. Avoiding Recreating Schemas and `JAXBContext`

Validation incurs two kinds of cost:

1. **Setup cost:** reading/compiling XSDs, resolving imports/includes, building JAXB metadata.
2. **Per-request cost:** parser reading XML, validator checking content, JAXB instantiating objects or serializing output.

Never call `SchemaFactory.newSchema(...)` or `JAXBContext.newInstance(...)` on every endpoint invocation when schemas/models are static.

### 8.1. Manage Schemas Across the Application Lifecycle

In Spring, registering `XsdSchema` or `Jaxb2Marshaller` as beans avoids per-request reconfiguration. In plain JAXP:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

public Schema loadTrustedSchema(File xsd) throws Exception {
    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    return factory.newSchema(xsd);
}
```

`File` must point to a **packaged, controlled trusted XSD**, never a client-supplied path. This example blocks external schemas outright; if a schema uses valid imports/includes, configure a controlled resolver rather than opening external access broadly.

A JAXP `Schema` can be compiled once and used to spawn many validators. However, **`Validator` must not be shared concurrently across threads**:

```java
Schema sharedSchema = /* compiled at application startup */;

public void validateOne(
        Source xml, Schema sharedSchema) throws Exception {
    javax.xml.validation.Validator validator =
            sharedSchema.newValidator();
    validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    validator.validate(xml);
}
```

This snippet assumes `Source`, `Schema`, and `XMLConstants` are imported; the point is separating **one-time schema compilation** from **per-invocation `Validator`**. Never mutate configuration on a `Validator` shared across concurrent requests.

### 8.2. Never Build Validators Inside Endpoints

Poor pattern:

```java
@PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
@ResponsePayload
public CreateOrderResponse create(
        @RequestPayload CreateOrderRequest request) {
    // Avoid: reading XSD and compiling Schema on every request
    // while an interceptor already validates the same payload.
    Schema schema = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI).newSchema(schemaFile);
    // ...
    return orderService.create(request);
}
```

This wastes XSD compilation time and does not even validate `request` cleanly if you only hold the Java object without the corresponding XML `Source`. Place validation at a clear boundary, manage reusable beans, and keep endpoints focused on business coordination.

## 9. Bean Validation and Business Validation Are Not XSD Validation

Java provides object validation tools like **Jakarta Bean Validation** (`jakarta.validation.Validator`) using `@NotNull`, `@Size`, and `@Positive`. This is **not** JAXP `javax.xml.validation.Validator`.

Example internal DTO:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import java.math.BigInteger;

public record CreateOrderCommand(
        @NotBlank String orderId,
        @Positive BigInteger quantity) {
}
```

This is a command type for the business layer, not necessarily a JAXB-generated DTO. Map `CreateOrderRequest` to the command, then call:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

Set<ConstraintViolation<CreateOrderCommand>> errors =
        beanValidator.validate(command);
if (!errors.isEmpty()) {
    throw new InvalidOrderCommandException("Invalid order command");
}
```

This snippet assumes `beanValidator`, `command`, `Set`, and the application exception are defined. Bean Validation requires a provider (typically via the Spring Boot validation starter); adding annotations alone does not run validation automatically.

When the XSD specifies `xs:positiveInteger` and the command specifies `@Positive`, it may look like "checking twice", yet **distinct targets and boundaries** can justify both: XSD guards the wire contract, while Bean Validation guards a Java command fed from multiple entry points. If the command is constructed solely from schema-validated XML with no transformation, you may skip redundant checks **only after proving** no other entry paths exist and no separate policy mandates them.

### 9.1. Business Rules Live Outside the XSD

For example:

- `quantity > 0` can live in the XSD.
- `quantity <= inventoryAvailable` depends on live inventory state.
- Whether `orderId` already exists is a business data invariant.
- Whether the caller may access the tenant or place orders is an authorization rule.
- Whether `unitPrice` matches the current catalog price is a business check; never trust client XML prices blindly.

Never force all these conditions into the XSD or marshal objects back to XML just to reuse an XSD validator.

## 10. SOAP Faults and Reporting Validation Errors

A key principle is **distinguishing consumer contract violations** from **server misconfigurations or invalid server outputs**.

| Error Source | Example | Common Classification |
| --- | --- | --- |
| Wrong SOAP Envelope version | SOAP 1.2 sent to SOAP 1.1 endpoint | Protocol/VersionMismatch |
| XSD-invalid request | `quantity=-1` | `Client`/`Sender` fault per SOAP version |
| Policy-invalid Header structure | `RequestContext` missing correlation ID | Appropriate request/policy fault |
| Invalid token or signature | WS-Security verification failure | Security fault/rejection per policy |
| Violated business rule | Out of stock | Contract-defined business fault/response |
| JAXB mapping failure from server model/schema drift | Unable to marshal response | Server-side fault and log |
| XSD-invalid response | Server omits `accepted` | Server bug; do not blame client |
| XSD fails to load due to dead import URL | Schema configuration failure | Server infrastructure/startup error |

With `PayloadValidatingInterceptor`, how SOAP Faults are built for request validation errors and how response validation errors are handled depend on interceptor hooks and configuration. With `Jaxb2Marshaller`, errors may be wrapped in `XmlMappingException` or a more specific subtype. **Never assume both always produce the exact same SOAP Fault code and detail.**

In Spring-WS, exception resolvers like `SoapFaultMappingExceptionResolver` map application exceptions into client-consumable Faults. However, failures in the message parser, WS-Security, or pre-mapping stages may take a different path; test the entire pipeline.

**Never include stack traces, internal XSD paths, tokens, certificate details, or raw sensitive payloads in Faults.** You may return safe error codes and approved field paths to help consumers while logging normalized correlation IDs server-side.

### 10.1. Example SOAP 1.1 Fault for a Contract-Invalid Request

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
    <s:Body>
        <s:Fault>
            <faultcode>s:Client</faultcode>
            <faultstring>Request does not match the XML contract</faultstring>
            <detail>
                <e:ValidationError
                    xmlns:e="https://example.org/orders/errors/v1">
                    <e:code>INVALID_REQUEST</e:code>
                </e:ValidationError>
            </detail>
        </s:Fault>
    </s:Body>
</s:Envelope>
```

This illustrates a **contract-selectable Fault format**, not fixed default output from `PayloadValidatingInterceptor`. Producing a custom `detail` structure requires matching schema/fault bindings and a corresponding exception resolver or fault writer. SOAP 1.2 uses a different Fault layout; never copy SOAP 1.1 `faultcode`/`faultstring` verbatim.

## 11. XML Security: Optimization Must Not Create Vulnerabilities

Eliminating redundant validation **never means disabling XML protections**. Distinct security controls must remain intact:

1. **Resource limits** at HTTP/message parsers: request size, XML depth/node counts, timeouts, and attachment limits.
2. **DTD/external entity policies** across parsers, JAXB, DOM/StAX/transformers: prevent XXE, SSRF, and arbitrary file reads.
3. **XSD validation** where external untrusted data enters, as required by contract.
4. **WS-Security verification** on incoming SOAP messages: signatures, tokens, timestamps, signed parts, and certificates.
5. **Business authorization** after identity is verified.

Example hardened JAXB configuration:

```java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setSupportDtd(false);
marshaller.setProcessExternalEntities(false);
// Continue configuring JAXB classes and appropriate schema.
```

This configures only one component; if another interceptor or transformer parses XML separately, **its parser must also be hardened**. Never assume `setSchema(...)` prevents all XXE attacks, because entity and schema import resolution can happen before or outside validation.

### 11.1. Trusted Schema Imports

Multi-file XSDs may require local imports/includes. Package schemas locally and control base URIs and resolvers/allowlists where needed. Never set `ACCESS_EXTERNAL_SCHEMA="all"` for untrusted data just to work around missing-schema errors. When a schema bundle fails to resolve, fix **contract paths/packaging**, never weaken production security policies.

### 11.2. Signed XML and Validating the Exact Verified Content

A WS-Security signed SOAP message may be processed by validators/JAXB via its parsed representation. If any component **mutates or swaps** the Body/Header between signature verification and business logic, you risk executing content different from what was signed. Therefore:

- Rely on the security framework's verification outcome for the exact signed elements.
- Never look up nodes solely by local name and ignore signed-part references.
- Never substitute XSD validation for signature verification: XSD checks schema only.
- Never arbitrarily re-serialize signed XML just to "re-validate to be sure" without understanding signature/canonicalization consequences.

Adding another XSD pass cannot fix broken signature verification; placing security at the right layer matters far more than extra parse passes.

## 12. Testing XSD Validation and Performance in OXM

Tests should prove **correct data handling**, **right rejection point**, **right error reporting**, and **no unnecessary duplicate work**.

### 12.1. Unit Test for Schema-Enabled `Jaxb2Marshaller`

Example test rejecting XML that violates `xs:positiveInteger`:

```java
import java.io.StringReader;
import javax.xml.transform.stream.StreamSource;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.XmlMappingException;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderOxmValidationTest {
    @Test
    void invalidQuantityIsRejected() throws Exception {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setClassesToBeBound(
                CreateOrderRequest.class,
                CreateOrderResponse.class);
        oxm.setSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
        oxm.setSupportDtd(false);
        oxm.setProcessExternalEntities(false);
        oxm.afterPropertiesSet();

        String xml = """
                <o:CreateOrderRequest
                    xmlns:o="https://example.org/orders/v1">
                    <o:orderId>ORD-1001</o:orderId>
                    <o:quantity>-1</o:quantity>
                    <o:unitPrice>125000.00</o:unitPrice>
                </o:CreateOrderRequest>
                """;

        assertThrows(XmlMappingException.class,
                () -> oxm.unmarshal(
                        new StreamSource(new StringReader(xml))));
    }
}
```

This test uses Java text blocks (Java 15+) and assumes compatible generated JAXB classes and provider. The exact validation exception may be a subtype of `XmlMappingException`; if your provider or app customizes `ValidationEventHandler`, verify its exception policy before writing assertions.

A happy-path test should also assert QNames/namespaces, valid values, and marshalling of `accepted` and `orderId` in the response. **Java → XML → Java round-tripping** does not prove XSD compliance if both sides share a schema-drifted model.

### 12.2. Unit Testing Business Logic

No XML marshalling/unmarshalling is needed to test:

- Preventing orders exceeding available stock.
- Preventing order creation for unauthorized tenants.
- Rejecting unit prices deviating from the price list.

These tests accept Java commands/value objects and exercise pure business services; keep XML tests at boundaries where contracts must be verified.

### 12.3. Testing the SOAP Boundary

With `MockWebServiceClient`:

- Send a valid SOAP payload through the endpoint and assert no Fault.
- Send XML with wrong `xs:sequence` or `quantity=-1`; assert the endpoint skips business execution and returns the expected error.
- Send a wrong-namespace payload; verify endpoint mapping/validation behavior.
- Mock an XSD-invalid response in a test case; confirm server-side detection works as configured.

With `MockWebServiceServer` for `WebServiceTemplate`:

- Verify outbound request XML marshalling.
- Verify valid response unmarshalling.
- Verify SOAP Faults, `SOAPAction`, and client-side schema validation errors when the marshaller has a schema.

Mock tests do not replace end-to-end tests for HTTP, SOAP versions, TLS, proxies, WS-Security, and runtime providers.

### 12.4. Test Matrix

| Case | Objective |
| --- | --- |
| Well-formed XML with wrong `xs:sequence` | XSD validator rejects |
| XML missing `orderId` | Do not trust bare `required` annotation alone |
| `quantity=0` or negative | Enforces `positiveInteger` facet |
| Wrong XML namespace URI | Identifies QName/contract error |
| Non-`xs:decimal` `unitPrice` | Catches datatype mismatch |
| XML with `xs:import` from trusted source | Schema resolver obeys policy |
| XSD import pointing to disallowed URL | Never opens external network connections |
| JAXB mapping with schema disabled | Proves unmarshal success ≠ XSD-valid |
| JAXB mapping with schema enabled | Contract-violating XML rejected |
| Request interceptor with XSD | Endpoint never executes on invalid requests |
| Response interceptor with XSD | Invalid output flagged/blocked per policy |
| Schema enabled on both OXM and interceptor | Measure cost relative to single-layer validation |
| Reused XML `StreamSource` | Catches single-use source exhaustion bug |
| Concurrent requests | Avoids unsafe sharing of mutable `Validator` or `Unmarshaller` |
| Schema-invalid SOAP Header `RequestContext` | Dedicated header validator where needed |
| Valid XSD with invalid WS-Security signature | Security layer still rejects |
| Valid XSD with violated business rule | Business validation still rejects |
| Client/server SOAP Faults | Codes and details leak no internal data |

### 12.5. Meaningful Benchmarking

To evaluate duplicate processing, set up at least three configurations:

| Configuration | XSD Check Point |
| --- | --- |
| A | Only interceptor at SOAP ingress |
| B | Only schema-enabled OXM unmarshal |
| C | Both interceptor and OXM on the same inbound payload |

Measure requests/sec, P50/P95/P99 latency, CPU, memory/GC, and error rates. Keep **payloads, SOAP version, message factory, WS-Security policy, and representative data identical**; exclude JIT warmup and one-time schema compilation when measuring per-request steady-state cost.

**Configurations A and B are not necessarily identical in protection scope**, because an interceptor can cover every request reaching endpoints while OXM only runs when a specific adapter is invoked. Benchmarks should only compare **configurations offering equivalent security and coverage guarantees**, never serve as an excuse to drop required validation.

## 13. Common Misconceptions

**"If unmarshalling throws no error, the request is XSD-valid."** False. JAXB mapping and XSD validation are distinct behaviors; configure a schema or dedicated validator to enforce the contract.

**"`@XmlElement(required=true)` always blocks missing fields at runtime."** Insufficient. The annotation serves JAXB metadata and schema generation; runtime enforcement depends on enabled validation and the provider.

**"One schema-configured `Jaxb2Marshaller` bean protects every SOAP endpoint."** Not guaranteed. Verify which endpoint adapters use that bean; other pipelines may use different marshallers or raw XML.

**"`PayloadValidatingInterceptor` validates all SOAP Headers, WS-Security, and HTTP headers."** False. It targets payload XSD; headers, security, and transport need dedicated components.

**"Enabling schemas on both the interceptor and marshaller is always twice as safe."** Not necessarily. It may simply scan the exact same XML twice; added value requires a distinct data transformation, trust boundary, or policy.

**"Using `StreamSource` always eliminates memory cost."** False. Readers are single-use, and downstream consumers may still materialize a full DOM or large object graph.

**"Sharing one `javax.xml.validation.Validator` across all threads is faster."** Never share a mutable validator across threads. Reuse the compiled `Schema` and instantiate a `Validator` per pass.

**"Schema validation replaces Bean Validation and authorization."** No. XSD enforces the wire contract; business rules and access control belong to separate layers.

**"Every SOAP Fault indicates bad client input."** False. Faults can stem from invalid server responses, providers, XSD configuration errors, security, and protocol mismatches. Classify accurately.

## 14. Self-Check Exercises

**Question 1.** A `CreateOrder` endpoint receives a JAXB-created `CreateOrderRequest`, yet `quantity=-1` still enters business logic. Is this definitely an `@XmlRootElement` bug?

**Answer:** No. Most likely JAXB unmarshalling has no schema validation attached, or the XSD interceptor is unregistered or does not cover the request. Inspect boundary validation and the active XSD.

**Question 2.** When should you enable a schema on `Jaxb2Marshaller` instead of relying solely on `PayloadValidatingInterceptor`?

**Answer:** When XML enters OXM from paths unprotected by a SOAP server interceptor—such as SOAP client responses, batch jobs, or direct XML feeds—or when ensuring the OXM component itself only accepts/emits contract-compliant XML.

**Question 3.** An interceptor has already validated the request XML, and no payload transformation occurs afterward. What definite benefit does re-validating during JAXB unmarshalling provide?

**Answer:** None, if the exact same schema, representation, and trust boundary are already covered. It adds overhead; measure and verify whether any paths bypass the interceptor before removing the second pass.

**Question 4.** Why should the same `StreamSource` not be passed sequentially to `Validator` and then `Unmarshaller`?

**Answer:** It may wrap a reader/stream already exhausted by the validation pass. Use a re-openable source, a unified processing pipeline, or a representation like DOM when intentionally needed.

**Question 5.** Should you call `SchemaFactory.newSchema(...)` on every request for extra safety?

**Answer:** No, if the schema is a controlled immutable resource. Compiling the XSD once and creating a validator per pass is standard; parser hardening and schema resolver policies must still be configured.

**Question 6.** Should `JAXBContext` and `javax.xml.validation.Validator` be shared across threads in the same way?

**Answer:** No. `JAXBContext` is thread-safe for reuse, whereas JAXP `Validator` holds mutable state and must not be shared across concurrent validations.

**Question 7.** XML is XSD-valid, yet `orderId` was already created earlier. Can the system still reject it?

**Answer:** Yes—that is business validation / data consistency enforcement. XSD cannot inspect order state in a database.

**Question 8.** Can a message with a valid WS-Security signature skip XSD validation?

**Answer:** Not by default. A signature proves integrity/origin per policy, while XSD verifies contract format. Both requirements must be decided and tested separately.

**Question 9.** On a SOAP server, why does response validation matter even when requests are already validated?

**Answer:** The response is freshly constructed XML from the server, which can still violate the schema due to mapping bugs or application logic errors. Outbound checks catch defects absent from requests.

**Question 10.** Latency rises after enabling validation in OXM. Should you immediately disable all validation?

**Answer:** No. Identify paths already validated at an equivalent boundary, remove proven duplicates, reuse schemas/contexts, profile XML parsing and WS-Security costs, and benchmark. Keep mandatory contract and security checkpoints intact.

## Key Takeaways

- **JAXB/OXM mapping, XSD validation, Bean/business validation, and WS-Security are distinct responsibilities.** Passing one layer does not prove another layer succeeded.
- **`Jaxb2Marshaller#setSchema(...)`** validates XML during that marshaller's marshal/unmarshal operations; **`PayloadValidatingInterceptor`** validates payloads in the SOAP server pipeline once registered.
- **Do not validate unchanged XML twice out of habit.** Pick a primary checkpoint per trust boundary; re-validate only when data, contracts, or trust boundaries change.
- **Reuse compiled schemas and `JAXBContext`**, while handling mutable `Validator` and low-level JAXB objects in a thread-safe manner; never recompile schemas/contexts per request.
- **`StreamSource`/`StAXSource` can be single-use.** Design pipelines deliberately and never reuse exhausted sources blindly.
- **Optimization must preserve XML and protocol security:** XXE protection, proper SOAP Faults, WS-Security, signatures/certificates, business authorization, and compatibility tests remain separate mandatory concerns.

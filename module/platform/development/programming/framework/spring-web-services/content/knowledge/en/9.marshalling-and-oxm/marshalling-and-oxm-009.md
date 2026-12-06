# Mapper Lifecycle, Concurrent Use, and Stateful Dependencies

In **Spring Web Services (Spring-WS)**, the same Java ↔ XML mapper may serve hundreds of SOAP calls concurrently across multiple threads. An outbound `SubmitOrderRequest` must be marshalled with the exact QName and XSD structure; an inbound `SubmitOrderResponse` must be unmarshalled into the corresponding Java type. Mismanaging mapper lifecycles can allow single-request tests to pass while causing intermittent errors, cross-customer data leaks, or degraded throughput under concurrent load.

This lesson belongs to the **Marshalling and OXM** chapter of the **SPRING_WEB_SERVICES** module, situated within **contract-first** SOAP development: defining XSD/WSDL, generating JAXB classes, configuring `Jaxb2Marshaller`, building `@Endpoint` and `WebServiceTemplate`, handling SOAP Faults, interceptors, XML security, and WS-Security. The focus is **lifecycle** and **state**: which components may be shared, which must be created per operation, and what happens when a shared dependency retains state from a prior request.

> Core rule: **safely initialized JAXB metadata can be shared**, whereas JAXB `Marshaller` and `Unmarshaller` instances and per-request stateful helpers must never be shared arbitrarily.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `JAXBContext`, `jakarta.xml.bind.Marshaller`, and `jakarta.xml.bind.Unmarshaller` from Spring OXM's `org.springframework.oxm.Marshaller` interface and `Jaxb2Marshaller`.
- Design a configure-once, reuse-many bean lifecycle while isolating XML state per request.
- Explain why a single JAXB `Marshaller`/`Unmarshaller` instance is unsafe for concurrent calls across threads.
- Identify hazards in `XmlAdapter`, `ValidationEventHandler`, `Marshaller.Listener`, interceptors, callbacks, caches, and stateful business collaborators.
- Configure Spring-WS endpoints and clients to emit QName-accurate SOAP payloads per XSD/WSDL without storing requests in shared fields.
- Separate mapper thread safety from input-data thread safety, transport connection safety, and business-dependency safety.
- Build concurrency, schema-error, and timeout/retry tests to expose state leakage.

## 2. Sketching the Mapping Lifecycle in a Single SOAP Round-Trip

High-level sequence from SOAP to Java objects:

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant T as WebServiceTemplate
    participant M as Spring OXM / JAXB
    participant S as SOAP endpoint
    C->>T: submit(Java request)
    T->>M: marshal(request)
    Note over M: Shared JAXBContext; per-call JAXB Marshaller
    M-->>T: XML payload
    T->>S: SOAP Envelope + payload
    S->>S: unmarshal/validate and execute business logic
    S-->>T: SOAP response or Fault
    T->>M: unmarshal(response)
    Note over M: Shared JAXBContext; per-call JAXB Unmarshaller
    M-->>T: Java response
    T-->>C: result or exception
```

**Note:** this diagram depicts functional responsibilities and does not claim Spring-WS always invokes the exact same `Jaxb2Marshaller` on both sides. Server and client may use distinct beans or endpoint adapters. The core point is that every SOAP call needs its own per-call data and execution state, while contract metadata is loaded once and reused.

Within a Spring application:

| Component | Typical Scope | Shareable? | Risks to Control |
|---|---|---|---|
| Approved XSD/WSDL | Per contract version | Yes, read-only data | Updating a live schema out of sync with clients. |
| `JAXBContext` | Per JAXB class/package set | Yes, designed to be shared | Repeated creation adds cost; class-set changes do not auto-reload. |
| JAXB `Marshaller` | Per marshal operation | **Never share concurrently** | Mutating properties/listeners/schemas on the instance. |
| JAXB `Unmarshaller` | Per unmarshal operation | **Never share concurrently** | Adapters, event handlers, validation, and input state. |
| Spring `Jaxb2Marshaller` | Long-lived config bean | Usually yes, once initialized | Configured helpers may carry shared mutable state. |
| `WebServiceTemplate` | Long-lived client bean | Reusable after configuration | Mutable interceptors, senders, or custom callbacks. |
| `@Endpoint` and services | Spring singleton by default | Yes if stateless or properly synchronized | Fields holding current request/response. |
| SOAP payload / request DTO | Single call | Never share for concurrent mutation | Data corruption or mutation mid-marshal. |
| JAXP `Schema` | Per compiled XSD | Reusable | Schema/import resolution, schema versions. |
| JAXP `Validator` | Single validation check | **Never share concurrently** | Error handlers and validation state. |

This table is a design guide. Actual safety also depends on the **implementation**, configuration, and whether application code mutates objects after setup.

## 3. Distinguishing Two API Families Named `Marshaller`

In Java/Spring there are two easily confused concepts:

**JAXB API:**

```java
jakarta.xml.bind.JAXBContext
jakarta.xml.bind.Marshaller
jakarta.xml.bind.Unmarshaller
```

**Spring OXM API:**

```java
org.springframework.oxm.Marshaller
org.springframework.oxm.Unmarshaller
org.springframework.oxm.jaxb.Jaxb2Marshaller
```

`Jaxb2Marshaller` implements Spring's OXM interfaces and **delegates to JAXB under the hood**. A `Jaxb2Marshaller` bean can be managed by Spring as a singleton, yet that does not mean the application should keep a singleton `jakarta.xml.bind.Marshaller` and invoke it across threads.

Comparison table:

| Aspect | `JAXBContext` | JAXB `Marshaller`/`Unmarshaller` | Spring `Jaxb2Marshaller` |
|---|---|---|---|
| Role | Holds JAXB mapping metadata. | Executes one XML/object conversion. | Spring OXM adapter backed by JAXB. |
| Initialization | Relatively expensive; typically cached/shared. | Created from context. | Managed by Spring as a bean. |
| Thread safety | Safe to share across threads. | Not guaranteed thread-safe for concurrent use. | Standard implementation creates per-call JAXB instances. |
| Configuration | Package/class bindings. | Encoding, schema, listeners, adapters, event handlers. | Context path/classes, schema, properties, conversion options. |
| Common pitfalls | Wrong context path/namespace or missing runtime. | Race conditions and state leaks when sharing one instance. | Sharing mutable collaborators or mutating bean while serving traffic. |

Java examples assume **Spring Boot 3 / Spring-WS 4 / Jakarta JAXB**. Types like `javax.xml.namespace.QName` and `javax.xml.validation.Schema` remain in the JDK, while JAXB uses `jakarta.xml.bind.*`. On older `javax.xml.bind.*` stacks, match imports to your deployed library versions.

## 4. `JAXBContext` Lifecycle: Initialize Once, Reuse Many Times

`JAXBContext` holds the metadata telling JAXB which Java types map to which XML elements and types. Constructing it is relatively expensive because it inspects annotations, `ObjectFactory`, QNames, and packages/classes.

Reasonable usage outside Spring:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBException;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;

public final class OrderXmlCodec {

    // Initialize context once for a known contract class set.
    private final JAXBContext context;

    public OrderXmlCodec() throws JAXBException {
        this.context = JAXBContext.newInstance(
            "org.example.orders.contract"
        );
    }

    public Marshaller newMarshaller() throws JAXBException {
        return context.createMarshaller();
    }

    public Unmarshaller newUnmarshaller() throws JAXBException {
        return context.createUnmarshaller();
    }
}
```

Package `org.example.orders.contract` must exist with proper JAXB metadata—such as `ObjectFactory` or `jaxb.index`—along with a JAXB runtime on the classpath. If XSD codegen spans multiple packages, the context must cover all elements/types actually mapped.

Each `newMarshaller()` or `newUnmarshaller()` call creates a fresh processor object while **reusing the context**. You can use `JAXBContext.newInstance(Class<?>...)` when initializing from explicit classes instead of a context path.

### Initialization Cost and Caching

A classic performance bug:

```java
public String encodeOrder(SubmitOrderRequest request) throws Exception {
    // Inefficient: rebuilds JAXBContext on every request.
    JAXBContext context =
        JAXBContext.newInstance(SubmitOrderRequest.class);
    Marshaller marshaller = context.createMarshaller();

    java.io.StringWriter out = new java.io.StringWriter();
    marshaller.marshal(request, out);
    return out.toString();
}
```

This snippet emits valid XML, yet re-analyzes metadata on every single call. Under high throughput, the cost grows rapidly. The sound pattern is **sharing the context** while creating a marshaller per call.

If caching multiple contexts by tenant or schema version, design explicit cache keys, memory bounds, and eviction policies. Never store request data inside the cache or accidentally pick a context for the wrong namespace/version.

## 5. JAXB `Marshaller` and `Unmarshaller`: Do Not Share Across Threads

JAXB `Marshaller` holds configuration and processing state such as encoding, schema, adapters, listeners, event handlers, and attachment marshallers. `Unmarshaller` holds similar settings and collaborators. Neither guarantees **thread safety** for concurrent invocation across threads.

**Unsafe** example:

```java
public final class UnsafeCodec {
    private final jakarta.xml.bind.Marshaller sharedMarshaller;

    public UnsafeCodec(jakarta.xml.bind.JAXBContext context)
            throws jakarta.xml.bind.JAXBException {
        this.sharedMarshaller = context.createMarshaller();
    }

    public String marshal(Object value) throws Exception {
        java.io.StringWriter out = new java.io.StringWriter();
        // Multiple threads concurrently using the exact same Marshaller.
        sharedMarshaller.marshal(value, out);
        return out.toString();
    }
}
```

The risk goes beyond exceptions: internal processing state can collide. Never assume `Marshaller` leaves internal fields untouched merely because `marshal` sounds like a read-only operation.

Safer approach:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBException;
import jakarta.xml.bind.Marshaller;

public final class OrderXmlWriter {
    private final JAXBContext context;

    public OrderXmlWriter(JAXBContext context) {
        this.context = context;
    }

    public String marshal(Object value) throws JAXBException {
        // Each invocation gets its own Marshaller.
        Marshaller marshaller = context.createMarshaller();
        marshaller.setProperty(
            Marshaller.JAXB_FORMATTED_OUTPUT, Boolean.FALSE
        );

        java.io.StringWriter out = new java.io.StringWriter();
        marshaller.marshal(value, out);
        return out.toString();
    }
}
```

`StringWriter` is a local variable scoped to a single call. Whenever per-request customization is needed, set properties on the **freshly created marshaller** rather than mutating a shared instance.

The same applies to unmarshalling:

```java
public Object unmarshal(
        JAXBContext context,
        javax.xml.transform.Source xmlSource) throws Exception {

    var unmarshaller = context.createUnmarshaller();
    return unmarshaller.unmarshal(xmlSource);
}
```

This is a concurrency design principle and does not replace safe XML parser configuration when reading untrusted input.

### Should You Wrap a Shared Marshaller in `synchronized`?

Synchronizing around the entire marshal call prevents **concurrent execution**, yet creates a serialization bottleneck and requires every caller to acquire the exact same lock. It also fails to guard against other code mutating adapters, schemas, or listeners out of lifecycle order.

In concurrent SOAP services, default to creating a fresh JAXB `Marshaller`/`Unmarshaller` per call from a shared context. Object pools or `ThreadLocal` should only be considered after profiling and with a mechanism that **completely resets state** between uses.

## 6. `Jaxb2Marshaller` Bean Lifecycle in Spring OXM

Typical configuration in Spring:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderXmlConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract");
        return marshaller;
    }
}
```

Spring manages beans in **singleton** scope by default: one OXM configuration is reused across the application. `Jaxb2Marshaller` manages the JAXB context and, in modern Spring versions, creates a fresh JAXB `Marshaller`/`Unmarshaller` per operation and applies the configured settings.

That allows a single OXM bean to serve concurrent requests **provided all configured settings and shared collaborators are concurrency-safe**. Never assume every object plugged into `Jaxb2Marshaller` is automatically thread-safe.

### Initialization and Shutdown Lifecycle

- **Bean definition:** configure context path or classes, namespaces/schemas, and required properties.
- **Spring startup:** configuration is validated and the JAXB context is prepared per version/initialization settings (unless lazy initialization is enabled).
- **Runtime:** multiple threads call `marshal`/`unmarshal` on the configured bean; code never mutates bean configuration between calls.
- **Shutdown:** Spring tears down contexts/beans with the application lifecycle; any per-call writers, readers, streams, or network resources must be closed by their owners.

Do not instantiate `new Jaxb2Marshaller()` and configure it per request when Spring can manage a bean. When supporting multiple contracts (e.g., `order/v1` and `order/v2`), declare **two fixed beans** or an explicit version-to-bean lookup.

### Never Mutate an OXM Bean After Traffic Starts

Anti-pattern example:

```java
public String processForTenant(String tenant, Object request) {
    // Broken design: mutating contextPath on a shared mapper.
    sharedJaxb2Marshaller.setContextPath(
        "org.example." + tenant + ".contract"
    );

    // Another thread may be using the mapper concurrently.
    // ...
    return "unsafe";
}
```

Mutating `contextPath`, schemas, adapters, marshaller properties, or listeners on a bean serving concurrent traffic produces inconsistent output or corrupts initialized state. Select the tenant or contract version **before invoking**, never by reconfiguring a singleton bean at runtime.

A safer design uses an immutable `version → mapper` lookup built at startup, with each mapper owning its own class/schema set:

```java
public final class ContractMapperRegistry {
    private final java.util.Map<String, Jaxb2Marshaller> byVersion;

    public ContractMapperRegistry(
            java.util.Map<String, Jaxb2Marshaller> mappers) {
        this.byVersion = java.util.Map.copyOf(mappers);
    }

    public Jaxb2Marshaller getRequired(String version) {
        Jaxb2Marshaller mapper = byVersion.get(version);
        if (mapper == null) {
            throw new IllegalArgumentException(
                "Unsupported contract version: " + version);
        }
        return mapper;
    }
}
```

This is illustrative: real keys and mappings should align with QNames, WSDL versions, and bean names. `Map.copyOf` only makes the map structure unmodifiable; it **does not automatically make the mappers inside immutable**. Configure every mapper completely before exposing it to request handlers.

## 7. Sharing Boundaries Under Concurrent Requests

Suppose two clients send requests simultaneously:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:requestId>A-001</ord:requestId>
</ord:SubmitOrderRequest>
```

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:requestId>B-002</ord:requestId>
</ord:SubmitOrderRequest>
```

In this example, the payload is abbreviated to highlight data isolation rather than claiming validity against an XSD requiring additional fields.

```mermaid
flowchart LR
    A["Thread A - request A-001"] --> M["Jaxb2Marshaller singleton"]
    B["Thread B - request B-002"] --> M
    M --> J["Shared JAXBContext"]
    M --> X["Per-call JAXB Marshaller/Unmarshaller"]
    X --> R["Per-request XML output / Java object"]
```

**Never share per-request data across threads**, even when sharing the mapper. Thread A must never mutate `requestId` on a `SubmitOrderRequest` instance while Thread B is marshalling it. A thread-safe JAXB bean cannot protect input objects undergoing concurrent mutation.

Objects that belong inside the method or scoped strictly per request:

- JAXB request/response DTOs.
- `StringWriter`, `StringReader`, `Source`/`Result`, and XML `InputStream`/`OutputStream`.
- `JAXBElement<T>` carrying payload QNames.
- `WebServiceMessageCallback` holding per-request details.
- Correlation IDs, idempotency keys, SOAP header values, and per-call credentials.

A singleton bean may depend on singleton services, yet every service must itself be stateless or properly synchronized rather than assuming Spring bean management automatically grants thread safety.

## 8. Stateful Dependencies That Are Easy to Overlook

Even when `Jaxb2Marshaller` creates a fresh JAXB `Marshaller` per call, custom collaborators plugged into it may **remain the exact same shared instance** and hold mutable state. These bugs are notoriously hard to trace because stack traces point to XML binding without revealing which variable was shared.

| Dependency Type | Example Mutable State | Risk When Shared |
|---|---|---|
| `XmlAdapter` | `SimpleDateFormat`, buffer, field caching last converted value | Corrupted dates; data bleeding from one request into another. |
| `ValidationEventHandler` | `List<ValidationEvent>` accumulating errors | Cross-request error leakage; unsynchronized concurrent list writes. |
| `Marshaller.Listener` / `Unmarshaller.Listener` | `currentRequestId`, mutable counters | Callback A overwrites B's state. |
| `AttachmentMarshaller` / `AttachmentUnmarshaller` | Streams, attachment IDs, MIME context | Swapped files/attachments across requests. |
| Spring-WS `ClientInterceptor` | Field holding current SOAP message/header | Mixed tokens and correlation IDs. |
| Custom error handler / SOAP Fault resolver | Reference to last exception | Emitting another request's Fault details. |
| Custom cache | Unsynchronized `HashMap` written concurrently | Race conditions, wrong values, or corrupted structure. |
| `ThreadLocal` | Request object left attached after call completes | Data leaks across thread-pool reuse and memory retention. |

### 8.1. `XmlAdapter` and Non-Thread-Safe Formatters

Adapter **unsafe to share**:

```java
import jakarta.xml.bind.annotation.adapters.XmlAdapter;
import java.text.SimpleDateFormat;
import java.util.Date;

public final class UnsafeDateAdapter
        extends XmlAdapter<String, Date> {

    private final SimpleDateFormat format =
        new SimpleDateFormat("yyyy-MM-dd");

    @Override
    public Date unmarshal(String value) throws Exception {
        return format.parse(value);
    }

    @Override
    public String marshal(Date value) {
        return format.format(value);
    }
}
```

`SimpleDateFormat` holds mutable internal calendar state and is not thread-safe under concurrent calls. If the same adapter instance is registered across JAXB calls, concurrent access corrupts parsed or formatted dates.

Avoid this using Java's modern, immutable, thread-safe time API:

```java
import jakarta.xml.bind.annotation.adapters.XmlAdapter;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

public final class LocalDateAdapter
        extends XmlAdapter<String, LocalDate> {

    private static final DateTimeFormatter ISO =
        DateTimeFormatter.ISO_LOCAL_DATE;

    @Override
    public LocalDate unmarshal(String value) {
        return value == null ? null : LocalDate.parse(value, ISO);
    }

    @Override
    public String marshal(LocalDate value) {
        return value == null ? null : ISO.format(value);
    }
}
```

`DateTimeFormatter.ISO_LOCAL_DATE` is safe to share, and this adapter stores no per-request state. Whenever an XSD defines timezone or lexical rules, pick the contract-accurate type and format rather than switching to `LocalDate` if offsets are required.

**Verify actual instance scope:** JAXB may instantiate adapters per mapping, while Spring OXM can accept shared adapter instances via `setAdapters(...)`. Never rely on an implementation coincidentally creating separate adapter instances to skip thread-safety analysis.

### 8.2. Event Handlers and Listeners

Anti-pattern:

```java
public final class UnsafeValidationHandler
        implements jakarta.xml.bind.ValidationEventHandler {

    private final java.util.List<String> errors =
        new java.util.ArrayList<>();

    @Override
    public boolean handleEvent(
            jakarta.xml.bind.ValidationEvent event) {
        errors.add(event.getMessage());
        return false; // Abort on event.
    }

    public java.util.List<String> getErrors() {
        return errors;
    }
}
```

If the same `UnsafeValidationHandler` instance is attached across multiple unmarshallers, `errors` retains stale errors and concurrent threads mutate `ArrayList` simultaneously. Instead, create a fresh handler per unmarshal call, or make the handler **stateless** so it only logs/forwards events through concurrency-safe sinks with an explicit correlation ID.

To return a list of validation errors for a single request, collect them inside a **request-local** object—for instance a local variable attached to the per-request `Unmarshaller`. Never store `lastError` on a singleton.

### 8.3. Interceptors, Callbacks, and Tokens

A Spring-WS interceptor is normally a shared singleton bean. It may inspect or inject SOAP Headers, yet must never store `currentToken`, `lastMessage`, or `currentTenant` in instance fields across requests.

On the SOAP client, construct a callback capturing per-call data:

```java
String requestId = "REQ-1001";

webServiceTemplate.marshalSendAndReceive(
    endpointUri,
    request,
    message -> {
        // 'message' belongs strictly to this invocation.
        // Write SOAP Header / SOAPAction per contract
        // using local requestId.
    }
);
```

This sketches the extension point; production code must manipulate headers via the proper SOAP API and avoid writing raw uncontrolled XML. `requestId` is captured as effectively final local data—never stash it in a mutable field on a singleton bean just so an interceptor can "see" it.

When using **WS-Security**, verifying signatures, timestamps, `UsernameToken`, and certificates depends on interceptor settings, keystores/truststores, and crypto providers. Ensure callback handlers fetch per-request identities cleanly and never retain plaintext passwords or tokens in shared state.

## 9. Schema Validation and JAXP Statefulness

A contract-first Spring-WS service typically validates XSDs to block malformed structures before business execution.

Key differences across JAXP classes:

- `SchemaFactory` **compiles XSDs into a `Schema`** and should not be shared arbitrarily if threads concurrently mutate settings or compile schemas.
- `Schema` produced from XSDs is thread-safe and shareable across threads.
- `Validator` created via `Schema.newValidator()` holds per-validation state and **must never be shared concurrently**.
- `ValidatorHandler` likewise must never be shared concurrently across invocations.

JAXP example:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class OrderSchemaValidator {

    private final Schema schema;

    public OrderSchemaValidator(java.io.File xsd)
            throws Exception {

        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );
        this.schema = factory.newSchema(xsd);
    }

    public void validate(javax.xml.transform.Source payload)
            throws Exception {
        Validator validator = schema.newValidator();
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );
        validator.validate(payload);
    }
}
```

Each `validate` call creates a fresh `Validator` from the shared `Schema`. For XSDs using `xs:import` or `xs:include`, blocking external schema access requires local resources or a trusted resolver; never relax network permissions indiscriminately just to fix initialization errors.

The settings above focus on JAXP; **SOAP parsers, SAAJ, StAX/SAX/DOM**, and message size limits also need hardening along their respective code paths. Schema validation does not replace WS-Security checks or business authorization.

### Inside `Jaxb2Marshaller`

Spring OXM can be configured with an XSD to validate during marshalling/unmarshalling:

```java
@Bean
public Jaxb2Marshaller orderMarshaller() {
    Jaxb2Marshaller m = new Jaxb2Marshaller();
    m.setContextPath("org.example.orders.contract");
    m.setSchema(
        new org.springframework.core.io.ClassPathResource(
            "xsd/order-v1.xsd"
        )
    );
    return m;
}
```

Ensure the XSD matches the active contract and is packaged on the classpath. When the schema has imports, configure resolvers, paths, and resource permissions appropriately.

On a Spring-WS server, `PayloadValidatingInterceptor` can validate request/response payloads independently. If both the mapper and interceptor validate, decide clearly which is authoritative to avoid redundant validation or emitting inconsistent Faults for the same error. Test the SOAP Fault path explicitly, since unmarshal failures may fire before the endpoint.

## 10. Spring Web Services: Shared Beans, Isolated Request Data

Suppose the system defines `order-v1.xsd` with roots `SubmitOrderRequest`/`SubmitOrderResponse`. An OXM bean configuration for a contract can serve client and server needs:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller m = new Jaxb2Marshaller();
        m.setContextPath("org.example.orders.contract");
        return m;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller orderMarshaller) {

        WebServiceTemplate template =
            new WebServiceTemplate();
        template.setDefaultUri(
            "https://partner.example.org/ws/orders"
        );
        template.setMarshaller(orderMarshaller);
        template.setUnmarshaller(orderMarshaller);
        return template;
    }
}
```

Spring `WebServiceTemplate` is designed for reuse once configured. When multiple threads call the same template, each call must still supply its own request object, callback, and per-call state. If message senders, interceptors, or default URIs are **mutated while serving requests**, sharing is no longer safe.

### Anti-Pattern in `@Endpoint`

Spring `@Endpoint` beans are singletons by default. Never store the incoming request in an instance field:

```java
@Endpoint
public class UnsafeOrderEndpoint {

    private SubmitOrderRequest lastRequest;

    @PayloadRoot(
        namespace = "https://example.org/contracts/order/v1",
        localPart = "SubmitOrderRequest"
    )
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {

        this.lastRequest = request; // Bug: shared mutable field!
        return orderService.submit(this.lastRequest);
    }
}
```

Between those two lines, another thread can overwrite `lastRequest`. Worse, if the request contains sensitive customer data, the field extends the data's lifetime past the end of the request.

Safe approach:

```java
@Endpoint
public class OrderEndpoint {

    private final OrderService orderService;

    public OrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(
        namespace = "https://example.org/contracts/order/v1",
        localPart = "SubmitOrderRequest"
    )
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {

        // Request data is scoped strictly to this call.
        return orderService.submit(request);
    }
}
```

JAXB classes, `OrderService`, and annotation imports are omitted to highlight state handling. `OrderService` must still ensure concurrency safety across business logic, transactions, and repositories; a stateless endpoint does not automatically make the entire system thread-safe.

When correlation IDs are needed for SOAP Faults or logs, pass `requestId` via method arguments, request-scoped context objects, or framework context mechanisms with guaranteed cleanup. Never keep a `currentRequestId` field on a singleton.

## 11. Dependencies Outside JAXB Can Also Hold State

A SOAP request traverses multiple layers:

```text
HTTP/TLS transport
    ↓
SOAP message factory / parser
    ↓
WS-Security interceptor, headers
    ↓
Endpoint mapping, schema validation
    ↓
JAXB unmarshalling
    ↓
Business service / transaction
    ↓
JAXB marshalling
    ↓
SOAP response / Fault
```

If any layer misuses shared state, symptoms can surface in another layer:

- **HTTP connection pooling:** the connection pool must support concurrent use per its library docs; never share a response body or input stream across requests.
- **WS-Security:** crypto configs, truststores, and policies can be shared configuration, yet each message's tokens, nonces, timestamps, and signatures belong to its own request.
- **SOAP attachments/MTOM:** streams and attachment identifiers must match message lifetime, never stored in singleton fields.
- **Interceptors:** read/write SOAP Headers on the call's own `MessageContext`; avoid caching mutable messages directly.
- **SOAP Fault resolvers:** never hold the last exception in a field; construct Fault details freshly from the current exception.
- **Database transactions:** never store a mutable persistence context/transaction in a singleton service field; use request/transaction-lifecycle abstractions.
- **Retries:** use a stable idempotency key for the same operation; never reuse a mutable request object concurrently modified by another thread.
- **Monitoring:** counters can use atomics or metric registries, while per-request data requires proper tagging/correlation.

### `ThreadLocal` Pitfalls in Thread Pools

`ThreadLocal` isolates values **across threads**, not automatically **across consecutive requests on the same thread**. Application servers use thread pools, so one thread serves many clients sequentially.

If using `ThreadLocal` for correlation context, always clear it at the end of the call—even when a SOAP Fault or exception occurs:

```java
try {
    requestContext.set(correlationId);
    processSoapRequest();
} finally {
    requestContext.remove();
}
```

This is a conceptual snippet where `requestContext` is a `ThreadLocal<String>`. Across async calls, `ThreadLocal` does not propagate safely to worker threads; use framework context APIs or pass data explicitly. Never stash passwords, tokens, or sensitive values in `ThreadLocal` carelessly.

## 12. XML Security Under Concurrent Traffic

Concurrency safety only solves **shared-memory corruption**; it does not prevent malicious XML. A service with impeccable mapper lifecycles remains vulnerable if its parser permits unbounded entity expansion or fetches remote DTDs.

Combine these safeguards:

1. **Use trusted schemas** managed by the service; never download `xsi:schemaLocation` from incoming requests and trust it as the contract.
2. **Disable or restrict external entities/DTDs** per parser implementation and integration requirements.
3. **Enforce bounds** on SOAP Body size, XML nesting depth, element counts, and attachments across gateways, message factories, and transport.
4. **Never retain sensitive XML inputs/outputs in singleton caches**; for auditing, mask personal data and credentials.
5. **Verify SOAP signatures and timestamps** per WS-Security before trusting business data, configured consistently with the SOAP binding.
6. **Verify TLS/certificates** at transport; TLS errors can occur before an XML parser or `Unmarshaller` is even created.
7. **Isolate Fault responses:** never share mutable Fault detail objects or leak stack traces to partners.

This lesson does not replace designing a full WS-Security policy. The key intersection with OXM is that a **schema-valid JAXB payload** is not necessarily **authenticated**, and an authenticated request still requires **proper per-request data and state isolation**.

## 13. Testing Mapper Concurrency and Contract Compliance

Concurrency tests cannot prove every production scenario, yet they readily catch shared JAXB instances or stateful collaborators.

### 13.1. Testing Concurrent Marshalling on One OXM Bean

The JUnit 5 example below assumes `SubmitOrderRequest` was generated from XSD with `setRequestId(...)`. The test shares one configured `Jaxb2Marshaller` bean while creating a fresh request object and writer per task:

```java
import java.io.StringWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.xml.transform.stream.StreamResult;

import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ConcurrentMarshallingTest {

    private final Jaxb2Marshaller mapper = createMapper();

    private static Jaxb2Marshaller createMapper() {
        Jaxb2Marshaller m = new Jaxb2Marshaller();
        m.setContextPath("org.example.orders.contract");
        try {
            m.afterPropertiesSet();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        return m;
    }

    @Test
    void concurrentlyMarshalsIndependentRequests() throws Exception {
        int count = 24;
        ExecutorService executor = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Callable<String>> jobs = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            final String id = "REQ-" + i;
            jobs.add(() -> {
                start.await();
                SubmitOrderRequest request =
                    new SubmitOrderRequest();
                request.setRequestId(id);

                // Populate other required fields per actual XSD.

                StringWriter writer = new StringWriter();
                mapper.marshal(request, new StreamResult(writer));
                return writer.toString();
            });
        }

        try {
            List<Future<String>> futures = new ArrayList<>();
            for (Callable<String> job : jobs) {
                futures.add(executor.submit(job));
            }

            start.countDown();
            for (int i = 0; i < count; i++) {
                String xml = futures.get(i).get();
                assertTrue(xml.contains("REQ-" + i));
            }
        } finally {
            executor.shutdownNow();
        }
    }
}
```

This test illustrates **structure** (one shared mapper, per-request objects/writers). To turn it into a real contract test, populate **all XSD-required fields**, parse output XML with a namespace-aware parser, and assert QNames and exact `requestId` values instead of just checking substrings. Also ensure the project's JAXB context path and schema are configured.

A thorough test also verifies **no other request's ID appears** in the output XML—especially when stateful adapters or listeners are present. Asserting only `xml.contains(expectedId)` can miss "leaked extra ID" bugs.

### 13.2. Testing Mixed Error States Concurrently

Combine these workloads in the same concurrent batch:

| Group | Per-Call Input | Expected Outcome |
|---|---|---|
| A | Valid payload with unique `requestId` | XML carries right QName and ID without cross-request leakage. |
| B | Payload missing an XSD-required field | Schema validation rejects that request cleanly. |
| C | XML with wrong namespace URI | Endpoint/unmarshaller rejects rather than accepting as old contract. |
| D | WS-Security failure | Only the invalid-token/signature request fails; valid requests remain unaffected. |
| E | Business SOAP Fault | Fault detail carries that request's exact error code and correlation ID. |
| F | Timeout and retry | No duplicate orders created if contract uses idempotency. |
| G | MTOM/attachments | File/attachment bytes match each message and streams are closed. |

Concurrency tests are a supplementary verification layer. They do not replace validating SOAP message structure, XSD, WSDL, security policies, or real network transport tests.

### 13.3. Direct JAXB Isolation Test for Root-Cause Debugging

If you suspect the OXM mapper, test direct JAXB to pinpoint which layer holds state:

```java
JAXBContext context =
    JAXBContext.newInstance(SubmitOrderRequest.class);

Marshaller marshallerA = context.createMarshaller();
Marshaller marshallerB = context.createMarshaller();

// Two independent marshallers can safely share the same context.
// Input objects and output streams must likewise remain independent.
```

If direct JAXB is clean while the Spring-WS app still leaks data, inspect interceptors, callbacks, listeners/adapters, business services, and transport. If direct JAXB fails when sharing one `Marshaller`, that directly confirms lifecycle misuse.

## 14. Performance: Optimize Only After Measuring

Different JAXB usage patterns carry distinct costs and complexity:

| Strategy | Advantage | Limitation |
|---|---|---|
| Create `JAXBContext` per marshal call | Simple object lifetime | Pays expensive metadata construction repeatedly. |
| Share `JAXBContext`, create `Marshaller` per call | Balances safety and throughput, easy to reason about | Small per-call `Marshaller`/`Unmarshaller` allocation cost. |
| Use configured `Jaxb2Marshaller` bean | Seamless Spring-WS and Spring OXM integration | Must audit mutable collaborators and versions. |
| Pool `Marshaller`/`Unmarshaller` | May reduce allocation in certain workloads | Must reset all properties, adapters, handlers, buffers; state-leak risk. |
| `ThreadLocal<Marshaller>` | Reduces per-thread allocations | Thread pools retain state long-term, hard to clean up, increases memory; not recommended by default. |

Key guidelines:

- **Never optimize by sharing a mutable JAXB `Marshaller` directly** without proven thread safety.
- Benchmark throughput and latency with **realistic payloads**, schema validation, SOAP Headers, WS-Security/MTOM, and target concurrency.
- Compare CPU/heap profiles before and after changes rather than declaring "JAXB is slow" from a single run.
- Avoid converting SOAP/XML to strings solely to log and re-parse unnecessarily; proper stream/transform APIs cut allocations.
- If pooling is ever used, return every object in a `finally` block and reset all state, especially when exceptions occur mid-conversion.

For most enterprise services, caching `JAXBContext` via a single configured `Jaxb2Marshaller` bean is the right starting point. Advanced optimizations should be driven by profiling data and concurrency tests.

## 15. Error Matrix and Troubleshooting Guide

| Symptom | Possible Cause | Check First |
|---|---|---|
| Occasionally request A's XML contains B's ID | Shared DTO, buffer, adapter, or listener misused. | Inspect instance fields in endpoints/interceptors and objects passed to mapper. |
| JAXB errors occur only under concurrent threads | Sharing `Marshaller`/`Unmarshaller` directly. | Create per-call JAXB instances from a shared context. |
| High latency even on small payloads | Rebuilding `JAXBContext` on every request. | Profile initialization; move context to a long-lived singleton lifecycle. |
| Validation reports stale errors from previous request | Handler accumulates errors in a shared list. | Use per-invocation or stateless event handlers. |
| XML has wrong namespace for some tenants | Mutating `contextPath`/schema on a singleton mapper at runtime. | Isolate mappers per contract/namespace version. |
| SOAP client reports `unexpected element` | JAXB mapping QName mismatch or schema differs from WSDL. | Compare namespace URI/local name, `@XmlRootElement`/`@XmlElementDecl`. |
| Missing attachment or swapped files | Shared attachment callback/stream. | Audit per-message ownership and cleanup. |
| Intermittent SOAP Header errors | Interceptor holds token/correlation ID in a field. | Use `MessageContext` and request-local data. |
| Memory leak after heavy load | Unremoved `ThreadLocal`, caches holding DTOs/XML, unclosed streams. | Inspect heap dumps, thread pools, and cache policies. |
| SOAP Fault details mismatch request | Resolver caches last exception/fault detail. | Build Fault details freshly from current exception; test concurrently. |
| XML blocked due to external entities | Missing XML security config or untrusted schema import. | Check parser settings, resolvers, `ACCESS_EXTERNAL_*`, and schema locations. |
| Timeout causes duplicate transactions | Retry generates new ID or service is non-idempotent. | Stable request IDs, deduplication, and transaction boundaries. |

Practical debugging workflow:

1. Capture the **SOAP Body QName**, correlation ID, and contract version.
2. Identify the failure phase: pre-unmarshal, validator, post-business-service, or response marshalling.
3. Check where live data lives: local variable vs. singleton instance field.
4. Distinguish intentionally shared objects from accidentally shared state; audit listeners, adapters, and handlers.
5. Re-run with two concurrent requests carrying distinct IDs and verify zero cross-contamination.
6. Test XML against schemas and SOAP Faults separately instead of merely counting HTTP 200/500 responses.
7. Optimize performance only after correctness and data isolation are verified.

## 16. Hands-On Exercise: Finding and Fixing Stateful Dependencies

Review this snippet (assuming contract/JAXB classes exist):

```java
@Component
public class OrderClient {

    private final JAXBContext context;
    private final StringWriter sharedWriter = new StringWriter();

    public OrderClient() throws JAXBException {
        this.context =
            JAXBContext.newInstance(SubmitOrderRequest.class);
    }

    public String xml(SubmitOrderRequest request)
            throws JAXBException {
        Marshaller m = context.createMarshaller();
        m.marshal(request, sharedWriter);
        return sharedWriter.toString();
    }
}
```

**Questions:**

1. Which component is shared **properly**?
2. Which component risks leaking data across invocations?
3. Is creating `Marshaller` inside the method enough to make the whole method thread-safe?
4. How do you fix it so two concurrent requests get independent XML?
5. If a shared `XmlAdapter` holding a `SimpleDateFormat` instance field is added, what else must be fixed?
6. If a singleton `@Endpoint` holds a `currentRequest` field, how must it be refactored?

**Reference solution:**

- Sharing `JAXBContext` is appropriate.
- `sharedWriter` is mutable, held on a singleton, and never safely reset. Concurrent calls can interleave output or keep appending to prior XML.
- A per-call `Marshaller` is **not sufficient** if the output writer or input request object is shared or mutated concurrently.
- Move the writer inside the method:

```java
public String xml(SubmitOrderRequest request)
        throws JAXBException {
    Marshaller marshaller = context.createMarshaller();
    java.io.StringWriter writer = new java.io.StringWriter();
    marshaller.marshal(request, writer);
    return writer.toString();
}
```

- Replace the adapter with stateless/immutable logic or create a fresh adapter per invocation.
- Turn `currentRequest` into a method parameter/local variable, never a singleton field.

### Bonus Challenge: Bugs Invisible to Sequential Tests

Suppose a `ValidationEventHandler` holds a `List<String> errors` field. Running test 1 then test 2 sequentially, a developer calls `errors.clear()` before each run. That still breaks under two concurrent threads: Thread A may be recording errors just as Thread B clears the list, causing lost or cross-contaminated errors.

The clean design gives **each operation its own error collector**, or avoids storing error lists inside a shared handler. Never use "clear shared state before each request" as a substitute for request isolation in multithreaded systems.

## 17. Summary

In Spring Web Services marshalling and OXM, **mapper lifecycle** determines both throughput and correctness. `JAXBContext` holds shareable metadata; JAXB `Marshaller` and `Unmarshaller` are stateful processors that must never be shared concurrently. Spring OXM's `Jaxb2Marshaller` is typically a configure-once singleton bean that spins up per-call JAXB processors.

True concurrency safety is achieved only when downstream collaborators are managed properly as well: `XmlAdapter`s, listeners, validation handlers, SOAP interceptors, callbacks, streams, DTOs, schema validators, WS-Security contexts, and business services. Under **contract-first** development, always verify QNames/XSD/WSDL and test real SOAP responses and Faults—especially under concurrent traffic, schema errors, timeouts, and retries. Sharing a mapper properly cuts overhead, while per-request data must always remain strictly isolated.

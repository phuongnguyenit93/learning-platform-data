# Dependencies for Server, Client, OXM, Security, and Testing

When initializing a **Spring Web Services (Spring-WS)** project, a common mistake is adding just enough libraries for the program to compile while missing components required at actual SOAP runtime: the SOAP message factory, JAXB runtime, WSDL generation, WS-Security, or testing tools. Conversely, adding every starter at once complicates the dependency tree, introduces version conflicts, and makes it hard to tell which component is responsible for system behavior.

In the **SPRING_WEB_SERVICES** module, the goal is to build **contract-first** SOAP services: designing XSD/WSDL, JAXB mapping, writing endpoints and SOAP clients, handling Faults, interceptors, XML security, WS-Security, and certificates, and verifying cross-system enterprise compatibility. Therefore, choosing dependencies must start from **deployment roles** and the **integration contract**, not merely from a library list.

This lesson guides you through choosing dependencies for the **server**, **client**, **OXM/JAXB**, **security**, and **testing**, along with Maven/Gradle configurations, initialization examples, common dependency pitfalls, and how to verify each layer. The configuration snippets focus on the **Spring Boot 3.x / Spring Framework 6 / Spring-WS 4.x / Java 17+** ecosystem to illustrate Jakarta rules. When working on a different version branch, confirm the compatibility matrix and APIs of your actual versions before copying.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish libraries serving Spring-WS servers, SOAP clients, OXM, JAXB, and transports.
- Know when to use `spring-boot-starter-web-services` and when to use Spring-WS modules directly.
- Explain the relationship between Spring-WS, Spring XML, Spring OXM, JAXB API/runtime, SAAJ, and WSDL4J.
- Select the right libraries for HTTP security, WS-Security, TLS/certificates, and secure XML parsing.
- Configure test dependencies for `MockWebServiceClient`, `MockWebServiceServer`, and Spring Boot/JUnit testing.
- Use BOM/dependency management to avoid mixing incompatible versions of Spring, Jakarta, and Apache WSS4J.
- Verify startup flow, exposed WSDL/XSD, SOAP payload marshalling/unmarshalling, and contract-compliant error reporting.

## 2. Viewing Dependencies by Responsibility Layer

```mermaid
flowchart TD
    A["SOAP Application"] --> S["Spring-WS server / endpoint"]
    A --> C["Spring-WS client / WebServiceTemplate"]
    S --> O["Spring OXM / JAXB"]
    C --> O
    S --> X["XSD / WSDL and SOAP message"]
    C --> X
    S --> P["Security / Interceptor"]
    C --> P
    P --> T["TLS / HTTP Security"]
    P --> W["WS-Security / WSS4J"]
    S --> V["MockWebServiceClient"]
    C --> U["MockWebServiceServer"]
```

Here, the diagram shows **responsibilities**, not an exact Maven transitive dependency graph. One starter often pulls in multiple modules; components may share Spring XML, message factories, and Java XML libraries.

| Group | Commonly Used Component | Primary Responsibility |
|---|---|---|
| SOAP Server | `spring-boot-starter-web-services` or `spring-ws-core` with required web config | Receive SOAP requests, route endpoints, build responses/Faults. |
| SOAP Client | `spring-ws-core`, `WebServiceTemplate` | Build/send SOAP requests, receive responses, map Faults. |
| OXM | `org.springframework:spring-oxm` | Bridge marshalling/unmarshalling object ↔ XML. |
| JAXB API/runtime | Jakarta XML Binding API, `org.glassfish.jaxb:jaxb-runtime` | Execute JAXB mapping, read/write XML from XSD-generated classes. |
| Dynamic WSDL | `wsdl4j:wsdl4j` when using mechanisms requiring WSDL4J | Support WSDL 1.1 generation/processing features. |
| WS-Security | `org.springframework.ws:spring-ws-security`, compatible WSS4J modules | Signatures, encryption, UsernameToken, timestamps, and SOAP-level policies. |
| HTTP access control | `spring-boot-starter-security` if Spring Security is needed | Authentication, authorization, and HTTP-layer filter chains. |
| Spring-WS Testing | `org.springframework.ws:spring-ws-test` | Mock SOAP client/server and XML/Fault matchers. |
| Boot Testing | `spring-boot-starter-test` | JUnit Jupiter, Spring Test, assertions, and mocking support. |
| HTTP security testing | `org.springframework.security:spring-security-test` when needed | Simulate users, test `SecurityFilterChain`. |

You do not need to add every row above to every application. Evaluate each group according to the **module's actual role**. For example, a program acting purely as a SOAP client does not need to expose an HTTP servlet; a service using only TLS does not need WS-Security; a module doing standalone XSD validation can use JDK JAXP without starting Spring-WS.

## 3. Choosing the Version Baseline: Java, Spring Boot, Spring-WS, and Jakarta

Before adding dependencies, pick a **compatible version set**. For examples using Spring Boot 3.x:

- Spring Boot 3.x builds on Spring Framework 6 and Java 17 or higher.
- With the Spring-WS 4.x line compatible with Boot 3.x, Jakarta APIs replace legacy Java EE APIs.
- JAXB annotations/runtime use the Java package namespace `jakarta.xml.bind.*`; the corresponding SOAP API belongs to `jakarta.xml.soap.*`.
- Standard JDK XML classes such as `javax.xml.namespace.QName`, `javax.xml.parsers.DocumentBuilderFactory`, and `javax.xml.validation.SchemaFactory` **keep the `javax.xml` package**; do not mistakenly change them to `jakarta.xml`.
- Starting with Java 11, JAXB is no longer bundled as part of the JDK. If the application needs JAXB, both the API and a suitable runtime must be in the dependency graph.

When using newer or older versions, never arbitrarily mix Java EE-era `javax.xml.bind` with modern Spring/Jakarta `jakarta.xml.bind`. XSD-generated types, marshallers, SOAP libraries, and annotations must belong to the same compatible generation.

### Why Prefer BOM/Dependency Management?

A **Bill of Materials (BOM)** manages a set of library versions tested together. In Spring Boot, the `spring-boot-dependencies` BOM already manages many Spring, Spring-WS, Spring Security, JAXB, and related versions. With Maven you can use `spring-boot-starter-parent` or import the BOM; with Gradle you can use the appropriate dependency management/BOM mechanism.

If your project uses a BOM, you do not need to attach a separate `<version>` to each BOM-managed dependency. Only declare a version when the BOM does not manage that artifact or an upgrade requirement has been verified.

**Rule:** inspect the actual Spring-WS version after resolving dependencies. Do not force Spring-WS, JAXB, SAAJ, or WSS4J onto an arbitrary version just because it is newer; APIs, transitives, and message factory initialization can differ across generations.

## 4. SOAP Server: Spring-WS Starter and Runtime Components

In a Spring Boot application serving SOAP endpoints over HTTP, the usual starting point is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web-services</artifactId>
</dependency>
```

The starter bundles Spring-WS components and web integration aligned with Spring Boot. It reduces manual configuration, but **does not automatically define business logic or XSD/WSDL**. The service still needs endpoints, schemas, and a strategy for exposing the contract.

Common classes encountered when building a server:

| Class / Component | Role |
|---|---|
| `MessageDispatcherServlet` | Entry point receiving SOAP requests via an HTTP servlet. |
| `@Endpoint` | Marks a class handling SOAP payloads. |
| `@PayloadRoot` | Maps a method by namespace URI and local name of the first element in the SOAP Body. |
| `@RequestPayload` / `@ResponsePayload` | Binds the request payload and writes the response payload to the SOAP message. |
| `EndpointInterceptor` | Intercepts request/response/Fault flows as configured. |
| `PayloadValidatingInterceptor` | Validates payloads against an XSD. |
| `DefaultWsdl11Definition` | Can generate WSDL 1.1 from an XSD and operation naming conventions. |
| `SimpleWsdl11Definition` | Exposes a static WSDL maintained by the project. |

You can use `org.springframework.ws:spring-ws-core` directly when an application avoids starters, such as a traditional Spring app or a shared library. In that case, you must manually set up web wiring, transport/message factories, and environment-specific runtime dependencies. For a standard Spring Boot server, the starter is cleaner.

### Dynamic WSDL and Static WSDL Require Different Dependencies

If using `DefaultWsdl11Definition` to generate WSDL 1.1 from schemas, verify that **WSDL4J** is present as required by your running version; the typical artifact is:

```xml
<dependency>
    <groupId>wsdl4j</groupId>
    <artifactId>wsdl4j</artifactId>
</dependency>
```

In some starter/BOM setups, this library may already be pulled in or version-managed. Inspect the dependency tree before adding a duplicate direct declaration. With `SimpleWsdl11Definition` and static WSDL files, library needs for parsing/generating WSDLs can differ. Do not add WSDL4J merely because the project description mentions "WSDL".

For complex contracts with multiple `wsdl:fault` elements or custom binding/operation names, a static WSDL usually gives the team exact control over the partner-signed interface. For small contracts following `Request`/`Response` naming conventions, dynamic WSDL can save authoring effort.

## 5. SOAP Client: WebServiceTemplate and Transport

An application that **only sends SOAP requests to another system** can use core Spring-WS:

```xml
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-core</artifactId>
</dependency>
```

The central API is `WebServiceTemplate`. It coordinates building SOAP messages, invoking transport, handling responses/Faults, and optionally using Spring OXM to convert Java objects to XML payloads.

```java
import org.springframework.ws.client.core.WebServiceTemplate;

public class OrderGateway {
    private final WebServiceTemplate template;

    public OrderGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrderStatus(Object request) {
        return template.marshalSendAndReceive(request);
    }
}
```

This snippet only illustrates template usage: `marshalSendAndReceive` requires configured `Marshaller` and `Unmarshaller`, the request must be a JAXB-marshallable type, and a target URI is needed (default or passed per call). Replace `Object` in the example with concrete contract types and handle results according to the actual response QName.

When a client uses SOAP over HTTP, determine:

- **Endpoint URI**: the actual target URL; do not confuse it with the XSD namespace URI.
- **SOAP version**: SOAP 1.1 vs. SOAP 1.2 must match the binding; it affects Envelope and content type.
- **Timeout**: connection/read timeouts on the message sender aligned with SLAs; do not rely solely on WSDL.
- **TLS**: truststore/keystore when server verification or mutual TLS is needed.
- **SOAPAction/WS-Addressing**: attach only when required by the contract/binding, never infer from Java method names.
- **Fault resolver**: how SOAP Faults become client-side errors; do not confuse timeouts/HTTP errors with business outcomes.

If using a custom HTTP sender such as Apache HttpComponents or a JMS transport, add the **transport support module** along with transport libraries compatible with your Spring-WS generation; do not place two conflicting HttpClient versions on the classpath. For simple SOAP/HTTP, a suitable default message sender is usually enough for initialization.

A **client-only module** does not need `MessageDispatcherServlet`, `@Endpoint`, an embedded web server, or WSDL beans. Adding server components to a client library only increases configuration surface and security exposure without improving SOAP dispatch.

## 6. OXM and JAXB: Mapping Java Objects ↔ XML per XSD

**OXM (Object/XML Mapping)** is the concept of mapping data between objects and XML. Spring OXM provides interfaces such as `Marshaller` and `Unmarshaller` along with the `Jaxb2Marshaller` implementation.

A project using JAXB typically needs:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-oxm</artifactId>
</dependency>

<dependency>
    <groupId>org.glassfish.jaxb</groupId>
    <artifactId>jaxb-runtime</artifactId>
</dependency>
```

If the starter/stack already brings these libraries into the dependency graph, direct declarations can be omitted. In the Maven examples below, they are listed explicitly so learners can see functional boundaries.

- **Spring OXM** provides Spring integration APIs; by itself, it is not a full JAXB implementation.
- **JAXB API** provides annotations and interfaces, such as `jakarta.xml.bind.annotation.XmlRootElement`.
- **JAXB runtime** performs marshalling/unmarshalling; omitting the runtime can fail `JAXBContext` creation or report a missing provider.
- **SAAJ** (SOAP with Attachments API for Java) handles SOAP message/Envelope models; it is a separate layer from JAXB. On modern Java, if not using the starter, verify that the required SAAJ API/implementation is present at runtime.

Example `Jaxb2Marshaller` configuration:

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

Using `setContextPath` requires the JAXB package to contain appropriate JAXB context metadata, such as `ObjectFactory` or `jaxb.index`. If the contract code lacks that structure, use `setClassesToBeBound(...)` with the mapped JAXB classes.

### Where Does JAXB Code Come From?

In contract-first development, **XSD is the source defining XML structure**. The XJC tool or a Jakarta-compatible build plugin generates Java classes, JAXB annotations, and optionally `ObjectFactory`/`JAXBElement<T>`.

```text
src/main/resources/xsd/orders.xsd
              |
              v
     XJC / JAXB build plugin
              |
              v
target/generated-sources/... or build/generated/...
              |
              v
  JAXB classes + ObjectFactory
              |
              v
       Jaxb2Marshaller
              |
              v
    SOAP request / response
```

**XJC is a build-time tool**, distinct from the JAXB runtime used when the application runs. Since Java 11, do not assume the `xjc` command is present in the JDK. Select a code generation plugin matching your JAXB/Jakarta line, bind it to `generate-sources` or the equivalent task, and add generated sources to the compile path.

Do not hand-edit QNames or element ordering in generated JAXB classes assuming the contract will stay in sync. If the XSD changes namespaces, `minOccurs`, `xs:sequence` order, or types, regenerate the code, review API diffs, and run contract tests.

### Distinguishing JAXB Namespace from SOAP Namespace

The XML payload uses the namespace defined by the XSD, for example:

```xml
<ord:GetOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:GetOrderRequest>
```

The SOAP Envelope has its own namespace, e.g., `http://schemas.xmlsoap.org/soap/envelope/` for SOAP 1.1. The payload's JAXB mapping must match QName `{https://example.org/contracts/order/v1}GetOrderRequest`—do not use the Envelope namespace or endpoint URL as the business namespace.

## 7. Security: Separating HTTP Security, TLS, and WS-Security

Three related layers address different concerns:

| Layer | Mechanism | Components / Dependencies |
|---|---|---|
| Connection | HTTPS, TLS, server certificate verification or mTLS | Java TLS stack, web server/client config, truststore/keystore. |
| HTTP | Basic Authentication, OAuth2/resource server, path authorization | Spring Security; optionally OAuth2 starters/modules depending on model. |
| SOAP message | UsernameToken, Timestamp, XML Signature, XML Encryption | Spring-WS Security + WSS4J, SOAP interceptors, and crypto configuration. |

### 7.1. Spring Security at the HTTP Layer

For Spring Boot apps using HTTP authentication/authorization, a common dependency is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
```

It adds HTTP endpoint protection mechanisms, yet **does not automatically enable WS-Security on SOAP Headers**. Adding Spring Security can change default access to `/ws/*` or WSDL/XSD publication paths. Define a `SecurityFilterChain` and test real SOAP client access; never leave all WSDLs or endpoints wide open just to make tests bypass 401/403 errors.

### 7.2. WS-Security on SOAP Headers

To validate and generate tokens, signatures, timestamps, or encryption at the SOAP level, Spring-WS commonly uses:

```xml
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-security</artifactId>
</dependency>
```

Spring-WS Security integrates with **Apache WSS4J** for many WS-Security mechanisms. Depending on version and policy, the project needs compatible WSS4J/crypto modules; before adding them manually, check transitive dependencies and the BOM-managed list.

An architecture using `Wss4jSecurityInterceptor` may require:

- **Validation actions**, such as checking Timestamp, Signature, or UsernameToken.
- **Securement actions** on the sender side, such as signing or encrypting content.
- Crypto/keystore/truststore to verify and create signatures; key passwords must come from a secret manager or secure config.
- Callback handlers when the mechanism needs password lookup or identity matching.
- Clock skew, timestamp expiry, replay protection, and algorithm policies compatible with the partner.

Merely adding the dependency does not validate signatures or produce a valid `wsse:Security` header. Sender and receiver must agree on **WS-SecurityPolicy (if used)**, algorithms, certificates, alias names, token handling, and interceptor ordering. An XSD-valid SOAP message can still be rejected due to an invalid signature or untrusted certificate.

### 7.3. TLS and Certificates

For HTTPS, certificates/trust are usually handled by the **JDK's JSSE and HTTP transport**, requiring no extra "SOAP TLS library". In some cases, a specialized HTTP client library is needed to control SSL contexts, pooling, and timeouts; pick one matching your chosen Spring-WS message sender.

Distinguish:

- **Truststore**: CAs/certificates the application trusts when verifying peers.
- **Keystore**: stores the application's private key and certificate when presenting identity or signing.
- **mTLS**: mutual certificate authentication at the TLS layer.
- **XML Signature/WS-Security**: signing at the SOAP message layer, which can coexist with TLS.

A TLS certificate and a SOAP signing certificate can be kept separate per operational policy. Never hard-code keystore passwords or commit private keys to source code or public test fixtures.

### 7.4. XML Parser Security

XML can contain constructs that exhaust resources or attempt external resource access, such as DTDs/external entities. Plain XSD validation does not replace secure parser configuration.

Enforce request size limits, restrict DTD/entity expansion, block external schema/DTD access unless strictly required, and use server-controlled parsers/schemas. Example with JAXP:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Additional properties may need configuration on `Validator` or other parsers depending on the code path. If schemas use `xs:import`, provide local/trusted resolvers; blocking all external access without provisioning imports can break schema loading. Complete enforcement also depends on the JAXP implementation and message factory setup.

## 8. Testing: Choosing Dependencies Based on What You Mock

### 8.1. Spring-WS Test

Dedicated dependency:

```xml
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-test</artifactId>
    <scope>test</scope>
</dependency>
```

It provides two essential tools:

| Tool | Component Under Test | Simulated Side |
|---|---|---|
| `MockWebServiceClient` | Spring-WS endpoints inside your app | External SOAP client sending requests to the endpoint. |
| `MockWebServiceServer` | Your app's `WebServiceTemplate` / SOAP client | External SOAP server. |

The names are easy to mix up because both contain "Client/Server". Remember: **`MockWebServiceClient` tests your server; `MockWebServiceServer` tests your client**.

Conceptual endpoint test example:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

// Inside a @SpringBootTest with configured endpoint and schema:
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource payload = new StringSource("""
    <ord:GetOrderRequest
        xmlns:ord="https://example.org/contracts/order/v1">
        <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """);

client.sendRequest(withPayload(payload))
      .andExpect(noFault());
```

`applicationContext` must be injected by Spring Test. The example assumes a matching endpoint exists; `noFault()` alone is insufficient to confirm response data accuracy, so real tests should assert payload/XPath content and XSD conformance.

### 8.2. Spring Boot Test

`spring-boot-starter-test` typically supplies JUnit Jupiter, Spring Test, and assertion/mocking libraries in Boot applications:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Appropriate test layers:

- **Business unit tests**: verify order processing independent of SOAP, without starting a Spring context if not needed.
- **Endpoint tests**: use `MockWebServiceClient` to send valid payloads, invalid payloads, wrong namespaces, and test SOAP Faults.
- **Client tests**: use `MockWebServiceServer` to assert XML requests and simulate SOAP responses or SOAP Faults.
- **Integration tests**: start a real HTTP servlet, verifying exposed WSDL/XSD, endpoint URI, SOAP version, timeouts, and TLS.
- **Compatibility tests**: use "golden XML messages" and exposed WSDL/XSD to verify partner clients can still read/write messages.

If using Spring Security at the HTTP layer, add `org.springframework.security:spring-security-test` when verifying authentication/authorization. WS-Security or mTLS tests typically verify SOAP Headers, crypto configs, and test certificates; a test mocking only business services cannot prove signatures/timestamps are verified.

### 8.3. Test Scope and Other Libraries

JDK JAXP can validate XSDs independently of Spring. XMLUnit helps with namespace-aware XML comparisons, while Mockito helps verify business dependencies are not invoked on invalid payloads. Add these libraries only if your test suite actually uses them; there is no need to add a separate "SOAP test engine" just to compare XML strings.

Avoid asserting literal XML strings by prefix or attribute order when the goal is verifying **namespace/QName semantics**. Two messages using different prefixes for the same URI can be contractually equivalent.

## 9. Maven: Sample Dependencies for a Combined SOAP Server and Client App

A Spring Boot project **with an appropriate parent or imported BOM** can declare the following combined dependencies. WS-Security, HTTP Security, and WSDL4J are marked optional so you do not assume every module requires them.

```xml
<dependencies>
    <!-- SOAP server (Spring Boot + Spring-WS) -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>

    <!-- OXM / JAXB for contract-first -->
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-oxm</artifactId>
    </dependency>
    <dependency>
        <groupId>org.glassfish.jaxb</groupId>
        <artifactId>jaxb-runtime</artifactId>
    </dependency>

    <!-- Optional: generate WSDL from XSD -->
    <dependency>
        <groupId>wsdl4j</groupId>
        <artifactId>wsdl4j</artifactId>
    </dependency>

    <!-- Optional: WS-Security -->
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-security</artifactId>
    </dependency>

    <!-- Optional: protect HTTP endpoints -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <!-- Testing -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This snippet is a **`dependencies` block**, not a full `pom.xml`. It assumes the application already configured build plugins and a suitable Spring Boot BOM. If the BOM does not manage an optional library's version, Maven will require a `<version>`; choose a compatible version and inspect the dependency tree. Never pick a random version just to silence Maven errors.

### Why Not Add `spring-ws-core` Directly in This Sample?

`spring-boot-starter-web-services` already brings required Spring-WS modules onto the classpath. Declaring `spring-ws-core` directly can be useful when building a standalone library or when organizational policy mandates explicit direct dependencies; however, with the Boot starter, duplicate declarations are usually unnecessary and overriding the BOM version should be avoided.

### If You Only Need a SOAP Client

Start with a minimal set for a module with Spring dependency management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-oxm</artifactId>
    </dependency>
    <dependency>
        <groupId>org.glassfish.jaxb</groupId>
        <artifactId>jaxb-runtime</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Depending on the selected message factory and transport, a standalone client application may also need a Jakarta SOAP API/SAAJ implementation and HTTP transport dependencies. Inspect the dependency tree and test constructing a real SOAP message; do not assume "having JAXB means having SAAJ".

## 10. Gradle Kotlin DSL: Equivalent Dependency Declarations

If the project already applies the Spring Boot plugin and compatible BOM/dependency management, the `dependencies` block in `build.gradle.kts` can look like:

```kotlin
dependencies {
    // SOAP Server
    implementation("org.springframework.boot:spring-boot-starter-web-services")

    // JAXB / OXM
    implementation("org.springframework:spring-oxm")
    runtimeOnly("org.glassfish.jaxb:jaxb-runtime")

    // Optional: dynamic WSDL from XSD
    implementation("wsdl4j:wsdl4j")

    // Optional: WS-Security and HTTP Security
    implementation("org.springframework.ws:spring-ws-security")
    implementation("org.springframework.boot:spring-boot-starter-security")

    // Tests
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.ws:spring-ws-test")
}
```

Do not copy both Maven and Gradle into the same project. Keep one build tool per repository. A Gradle plugin/Spring Boot version incompatible with the Java toolchain can cause failures even when all artifacts appear correct.

When building a client-only module, use `implementation("org.springframework.ws:spring-ws-core")` instead of the server starter and add only the test/security modules actually required. In Gradle, `runtimeOnly` fits the JAXB runtime when compilation uses existing APIs/mappings; if the module directly references JAXB implementation classes, the dependency scope may differ.

## 11. Example: Initializing a Spring-WS Server from XSD

Suppose a Boot app has `src/main/resources/xsd/orders.xsd` defining two **global elements** `GetOrderRequest` and `GetOrderResponse`, both in namespace `https://example.org/contracts/order/v1`. With `DefaultWsdl11Definition` and the `Request`/`Response` suffix convention, WSDL generation creates the `GetOrder` operation.

Illustrative configuration:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class SoapServerConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd")
        );
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl =
            new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace(
            "https://example.org/contracts/order/v1"
        );
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

Points to verify:

1. The `orders` bean is typically exposed by the servlet at `/ws/orders.wsdl` under this servlet mapping.
2. `setLocationUri("/ws")` specifies the SOAP service address; it is not the WSDL download URL.
3. The XSD file must reside on the classpath at runtime; a wrong path causes schema bean initialization to fail.
4. When using WSDL generation, ensure required dependencies are present, including WSDL4J if demanded by your Spring-WS version.
5. Behind a reverse proxy, the host, scheme, and context path of `soap:address` may require proper proxy header/configuration. Fetch the WSDL from the real public URL to confirm.
6. Declaring the WSDL bean does not automatically create an `@Endpoint` or business logic; without an endpoint, the WSDL may load while SOAP calls still fail to execute.

A minimal XSD example illustrating naming conventions:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/contracts/order/v1"
           xmlns:tns="https://example.org/contracts/order/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In real implementations, define stricter data types, error contracts, versioning rules, and tests before publishing to partners. The XSD here only illustrates the **link between runtime dependencies and publication**.

## 12. Configuring a SOAP Client with a JAXB Marshaller

Assume the XSD generated JAXB Java classes in package `org.example.orders.contract`. A client using `WebServiceTemplate` can be configured as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller jaxb2Marshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
            "org.example.orders.contract"
        );
        return marshaller;
    }

    @Bean
    public WebServiceTemplate orderWebServiceTemplate(
            Jaxb2Marshaller jaxb2Marshaller) {

        WebServiceTemplate template =
            new WebServiceTemplate();
        template.setDefaultUri(
            "https://partner.example.org/ws/orders"
        );
        template.setMarshaller(jaxb2Marshaller);
        template.setUnmarshaller(jaxb2Marshaller);
        return template;
    }
}
```

In production code, externalize URIs and timeouts into environment configuration, add SOAPAction or interceptors if required by the contract, and manage TLS truststores/keystores at the HTTP transport layer. If generated code lacks `@XmlRootElement` on the root class and uses `JAXBElement<T>`, the client must pass a JAXB type understood by the marshaller; never cast results blindly.

A useful initialization check is to **marshal a JAXB request to XML and verify the root QName**. If generated classes emit the wrong namespace, fix the contract/regenerate JAXB before calling endpoints. This is an error that happens before WS-Security or network connections even occur.

## 13. Selecting Dependencies via a Role Matrix

Instead of copying an entire library list, use a decision matrix:

| Scenario | Minimum Typically Required | Add Only When Required |
|---|---|---|
| Boot SOAP server, receiving raw XML payloads | `spring-boot-starter-web-services` | XSD/WSDL generation, OXM/JAXB, security. |
| Contract-first SOAP server + JAXB | Starter, OXM, JAXB runtime | WSDL4J if generating WSDL, WS-Security if signing/authenticating SOAP. |
| Standalone SOAP client using JAXB | Spring-WS core, OXM, JAXB runtime, SOAP/transport runtime | WSS4J, specialized HTTP client, mTLS per binding. |
| SOAP proxy/forwarder between two systems | Server + client, appropriate message/transport | XML transformation, signature handling, auditing. |
| SOAP service secured only via HTTPS/mTLS | Server/client and TLS configuration | Spring Security if HTTP auth exists; no WSS4J needed if policy omits WS-Security. |
| SOAP service with UsernameToken/Signature | Spring-WS Security/WSS4J and crypto config | Security tests, replay protection, certificate validation. |
| Testing Spring-WS endpoints | `spring-ws-test`, Spring Test/Boot test | HTTP integration, XMLUnit, test keystores when needed. |
| Testing `WebServiceTemplate` client | `spring-ws-test`, JUnit | Transport/TLS integration tests. |

**Multi-module setup:** a `contract` library can hold XSD/WSDL or generated JAXB classes; the `server` module depends on contract and the server stack; the `client` module depends on contract and the client stack; an `integration-test` module depends on test libraries. This structure lets systems share contracts without forcing the contract library to drag in embedded servlets or security filter chains.

However, do not treat generated JAXB models as the **single source of truth**. Whenever discrepancies arise between XSD, WSDL, and Java classes, the approved XML contract remains authoritative.

## 14. Verifying Actual Dependencies After Initialization

Declaring dependencies cleanly does not prove the program works properly. Verify sequentially from build to integration:

### Build Verification

1. **Dependency resolution:** Maven/Gradle shows no version conflicts across Spring Framework, Spring-WS, JAXB, Jakarta SOAP, WSS4J, and XML parsers.
2. **Generated JAXB code:** classes are generated from XSD in the right package with `jakarta.xml.bind.*` annotations for the Jakarta stack; generated-sources are included in compilation.
3. **Test runtime:** JUnit Jupiter runs; `spring-ws-test` is on the test classpath.
4. **Scope:** build-time tools like XJC are not forced into runtime unnecessarily; test libraries are not accidentally packaged into production artifacts.

Reference commands in the project directory (not applicable when using the other build tool):

```bash
mvn dependency:tree
mvn test
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew test
```

Commands are illustrative actions learners can run in their environment; pick Maven **or** Gradle according to your project.

### Runtime Verification

1. **Start Boot server:** no missing SOAP/JAXB provider or WSDL4J errors.
2. **WSDL publication:** access `/ws/orders.wsdl` (or configured URL), confirm HTTP success, `soap:address`, and reachable XSD imports.
3. **Successful SOAP request:** send an Envelope with the expected SOAP version, namespace, and QName; server returns an XSD-compliant payload.
4. **Invalid request:** XSD validation or endpoint policy rejects properly without unintended business side effects.
5. **SOAP client:** marshals/unmarshals accurately and handles SOAP Faults per contract.
6. **Security:** verifies HTTP auth, TLS/mTLS, SOAP signatures, and timestamps if required; test rejection cases.
7. **Operability:** timeouts, retry/idempotency, correlation IDs, and logging are properly configured.

## 15. Typical Dependency Errors and How to Diagnose Them

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `ClassNotFoundException` / `NoClassDefFoundError` for JAXB | Missing API/runtime or runtime from mismatched `javax`/`jakarta` generation. | Dependency tree, Boot/Spring-WS version, generated JAXB imports. |
| Unable to create `JAXBContext` | Missing JAXB provider/runtime or context path lacks required metadata. | JAXB runtime, `ObjectFactory`/`jaxb.index`, or `classesToBeBound`. |
| SOAP message factory/provider error | Missing SAAJ implementation or incompatible API/provider. | SOAP/Jakarta stack and message factory dependencies. |
| Dynamic WSDL initialization fails | Missing WSDL4J or invalid XSD/classpath. | `DefaultWsdl11Definition`, WSDL4J, schema resource. |
| `/ws/orders.wsdl` returns 404 | Wrong servlet mapping/bean name or auto-configuration disabled. | `MessageDispatcherServlet`, URL, WSDL bean. |
| WSDL downloads but client codegen fails | Unreachable XSD imports or QName mismatch. | `schemaLocation`, `targetNamespace`, global elements. |
| SOAP sent but no endpoint mapped | Payload QName does not match `@PayloadRoot`. | XML Body root, namespace URI, local part. |
| WS-Security not executing | Missing/unconfigured `Wss4jSecurityInterceptor` or missing crypto/config. | Interceptor chain, policy, WS-Security dependencies. |
| HTTP 401/403 even with valid SOAP body | Spring Security filter chain blocks before the SOAP endpoint. | `SecurityFilterChain`, Basic/OAuth2/mTLS policy. |
| PKIX / TLS handshake error | Untrusted CA/certificate or misconfigured mTLS. | Truststore, keystore, certificate expiration, hostname. |
| SOAP 1.1/1.2 mismatch | Message factory/binding/client picked wrong version. | Envelope namespace, HTTP content type, WSDL binding. |
| SOAP test matcher class not found | Missing `spring-ws-test` in test scope. | `testImplementation` or `<scope>test</scope>`. |
| Unit tests pass but integration fails | Unverified servlet, transport, security, or exposed XSD/WSDL. | Expand integration test coverage, inspect SOAP wire traffic. |
| Dependency fix causes conflict after upgrade | Version override incompatible with BOM. | Remove unnecessary overrides, inspect dependency constraints and regression tests. |

When diagnosing errors, record the **missing artifact**, **resolved version**, **exception-throwing class**, and **failure stage** (build, startup, or runtime). A message like "SOAP doesn't work" reveals nothing until you know whether failure occurred before or after constructing the SOAP Envelope.

## 16. Practice Exercise: Building the Right Configuration per Requirement

Consider the following three scenarios.

**Scenario A — internal SOAP service:** A Spring Boot service receives `GetOrderRequest` and returns `GetOrderResponse` from an approved XSD. WSDL is generated by convention; there is no WS-Security requirement, and the endpoint resides on a private network communicating over HTTPS.

A suitable selection includes `spring-boot-starter-web-services`, OXM/JAXB libraries if endpoints accept/return Java objects, WSDL4J if needed for generation, Boot test, and Spring-WS test. HTTPS uses appropriate TLS configuration. There is no need to add `spring-ws-security` when the contract has no WS-Security.

**Scenario B — partner-integrating SOAP client:** A Java module calls an existing WSDL, uses JAXB, mTLS client certificates, and must sign the SOAP Body using WS-Security.

Requires Spring-WS client, OXM/JAXB runtime, SOAP/HTTP transport, Spring-WS Security/WSS4J, and appropriate private key and truststore configurations. mTLS and SOAP signatures are two layers configured separately; test both certificate errors and signature errors.

**Scenario C — shared contract library:** A team wants to publish an artifact containing XSD, WSDL, and generated JAXB classes for multiple modules to consume. This library neither receives HTTP requests nor sends SOAP messages directly.

The contract library needs the JAXB generation tool at build time and the APIs referenced by generated classes. It does not need Spring-WS starter, embedded servlet, `MessageDispatcherServlet`, or HTTP Security inside the artifact. Server and client modules depend on the contract and add runtime dependencies per their own roles.

### Self-Check Questions

1. Why might adding `spring-oxm` alone be insufficient for JAXB marshalling on Java 17?
2. Which two different layers do `spring-boot-starter-security` and `spring-ws-security` protect?
3. When an application is strictly a SOAP client, why is `MessageDispatcherServlet` unnecessary?
4. In Gradle/Maven, why should you check the BOM before manually assigning versions to WSS4J or JAXB?
5. Which side does `MockWebServiceClient` test, and which side does `MockWebServiceServer` test?
6. Why can a service expose its WSDL successfully yet still fail during client code generation?
7. Moving from Java 8 to 17 and Spring to the Jakarta generation can expose which dependency errors?
8. When using TLS and WS-Security simultaneously, which verification steps do the truststore and private key serve?

**Suggested answers:** (1) JAXB runtime/provider and proper mapping are needed; (2) HTTP filters vs. SOAP Header/message level; (3) it does not serve inbound endpoints; (4) preserves a tested compatible version set; (5) your own server and your own client; (6) unreachable XSD imports or mismatched QNames; (7) missing JAXB/SAAJ provider or mixing `javax.xml.bind` with `jakarta.xml.bind`; (8) authenticating transport peers and/or creating/verifying message signatures per policy.

## 17. Summary

Effective Spring Web Services initialization starts from the **application's role**. Servers need Spring-WS endpoints/transport; clients need `WebServiceTemplate` and message senders; Java/XML mapping needs OXM with JAXB API/runtime; WSDL generation may need WSDL4J; WS-Security needs Spring-WS Security/WSS4J; endpoint/client testing needs `spring-ws-test` alongside Spring Boot testing tools. HTTP Security, TLS, and WS-Security protect distinct layers and must be configured per the contract.

In a **contract-first** workflow, let XSD/WSDL dictate QNames, inputs/outputs, SOAP Faults, and business semantics before choosing marshalling, interceptors, security, or client mechanisms. After declaring dependencies, verify resolved versions, test WSDL/XSD publication, send real SOAP messages, and verify security/compatibility on both sides. A dependency list with "enough classes" is only the starting line; **a stable integrated SOAP system** also requires contract fidelity, proper runtime configuration, and error-path testing.

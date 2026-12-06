# Managing SAAJ, JAXB, and Required Jakarta XML Implementations

Initializing a SOAP project with Spring Web Services (Spring-WS) is not just adding a single "SOAP" dependency. An application typically needs several library layers: **Spring-WS** receives and sends SOAP messages, **SAAJ** provides the SOAP Envelope/Body/Header message model, **JAXB** converts between XML and Java objects, and **JAXP** parses and validates XML against XSDs. Each layer may consist of an **API** and a separate **runtime implementation**. If missing or mismatched in version, the project can compile cleanly yet fail immediately at runtime.

This lesson belongs to the **Project Initialization** chapter of the **SPRING_WEB_SERVICES** module. The goal is to build a stable dependency foundation for **contract-first** SOAP development: designing XSD/WSDL, generating and mapping JAXB, building endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing with enterprise systems. Examples prioritize the **Spring Framework 6 / Spring-WS 4 / Spring Boot 3** line with **Jakarta XML** on Java 17 or higher; projects using a different generation must choose corresponding dependencies rather than copying version numbers blindly.

## 1. Big Picture of the Technology Layers

A typical document/literal SOAP request flows through these layers:

```mermaid
flowchart TD
    A["HTTP SOAP request"] --> B["Spring-WS: MessageDispatcherServlet"]
    B --> C["SAAJ provider: Envelope, Header, Body"]
    C --> D["Spring-WS endpoint / message mapping"]
    D --> E["JAXB API + runtime: XML ↔ Java"]
    E --> F["XSD validation + business logic"]
    F --> G["JAXB marshal response"]
    G --> H["Spring-WS / SAAJ sends SOAP response"]
    I["WS-Security / XML Signature / certificate"] -.-> C
    I -.-> D
```

The diagram depicts responsibilities rather than prescribing an absolute interceptor order; schema validation, signatures, and security processing can run at different stages depending on configuration. Common libraries include:

| Component | Responsibility | Typical API/Package or Artifact |
| --- | --- | --- |
| Spring Web Services | SOAP server/client, endpoint dispatch, interceptors, message factory | `org.springframework.ws:spring-ws-core`, usually via Spring Boot starter |
| SAAJ API | Creates and accesses SOAP Envelope, Header, Body, Attachments | `jakarta.xml.soap:jakarta.xml.soap-api`; package `jakarta.xml.soap` |
| SAAJ implementation | Actually creates `SOAPMessage`, supplies provider/factory | `com.sun.xml.messaging.saaj:saaj-impl` |
| Jakarta XML Binding API (JAXB) | `JAXBContext`, `Marshaller`, `Unmarshaller`, XML mapping annotations | `jakarta.xml.bind:jakarta.xml.bind-api`; package `jakarta.xml.bind` |
| JAXB runtime provider | Executes marshalling/unmarshalling, metadata, and runtime model | `org.glassfish.jaxb:jaxb-runtime` |
| Jakarta Activation | Data types/handlers for content and attachments when required by libraries | `jakarta.activation:jakarta.activation-api` and compatible provider if needed |
| JAXP / DOM / SAX / StAX | Parsers, Transformers, XSD validation in Java SE | `javax.xml.parsers`, `javax.xml.transform`, `javax.xml.validation`, `javax.xml.stream` |
| Spring XML Object Mapping | `Jaxb2Marshaller` for Spring-WS JAXB integration | `org.springframework:spring-oxm` (usually brought in via starter) |
| WS-Security (optional) | Signatures, encryption, tokens, and message-level security policies | `org.springframework.ws:spring-ws-security` with compatible WSS4J artifacts |

**API is not implementation.** The API defines the interface your code calls; the runtime provider contains the execution engine. Having `jakarta.xml.bind.JAXBContext` on the compile classpath does not prove the JVM has a provider to instantiate `JAXBContext` at runtime. Likewise, merely having `jakarta.xml.soap.MessageFactory` does not guarantee `MessageFactory.newInstance()` will find an SAAJ implementation.

Spring Boot starters may already pull in several of these via transitive dependencies. Therefore, this table is a **responsibility map**, not a checklist requiring explicit re-declaration of every row in every project.

## 2. Why Manage Java, Spring, and Jakarta Together?

### 2.1. Java 8 Differs from Java 11 and Higher

In earlier Java environments, many Java EE APIs such as JAXB and SOAP with Attachments API were bundled with the JDK. Starting in **JDK 11**, legacy Java EE/CORBA modules—including JAXB and related SOAP APIs—were removed from the JDK. An application upgrading from Java 8 to Java 17 cannot expect to find `javax.xml.bind.JAXBContext` or `javax.xml.soap.MessageFactory` out of the box simply by upgrading the JDK.

That does not mean the entire `javax.xml.*` namespace vanished. XML APIs belonging to **Java SE**, such as `javax.xml.parsers.DocumentBuilderFactory`, `javax.xml.transform.TransformerFactory`, and `javax.xml.validation.SchemaFactory`, remain supported. Check which platform each package belongs to before changing imports.

### 2.2. Transitioning `javax` to `jakarta`

The modern Jakarta EE ecosystem renamed packages for many Java EE APIs:

| Previous (Java EE / JAXB 2.x era) | Modern Jakarta | Notes |
| --- | --- | --- |
| `javax.xml.bind.JAXBContext` | `jakarta.xml.bind.JAXBContext` | JAXB 3.x+ uses the Jakarta namespace |
| `javax.xml.bind.annotation.XmlRootElement` | `jakarta.xml.bind.annotation.XmlRootElement` | XSD-generated JAXB classes must match runtime |
| `javax.xml.soap.SOAPMessage` | `jakarta.xml.soap.SOAPMessage` | SAAJ/Jakarta SOAP 2.x+ |
| `javax.activation.DataHandler` | `jakarta.activation.DataHandler` | Content/attachment-related dependency |
| `javax.xml.validation.SchemaFactory` | **Remains** `javax.xml.validation.SchemaFactory` | Java SE API; do not switch to Jakarta |
| `javax.xml.namespace.QName` | **Remains** `javax.xml.namespace.QName` | Java SE API |

Choose **one consistent ecosystem** aligned with your framework. With Spring Boot 3 / Spring Framework 6 / Spring-WS 4, JAXB and SAAJ code use `jakarta.xml.bind.*` and `jakarta.xml.soap.*`. For an older Spring project using `javax.*`, adding a newer `jakarta.*` API does not automatically migrate existing classes and providers to Jakarta.

A telltale conflict sign is generated classes carrying `javax.xml.bind.annotation.XmlRootElement` while `Jaxb2Marshaller` runs on Jakarta, or runtime errors reporting no suitable implementation/provider found. **Two annotations in different packages are not the same type** even if their simple class names match. To switch generations, align the framework, libraries, generator, and generated sources together.

### 2.3. Decision Matrix Before Declaring Dependencies

| Project Profile | Direction to Choose |
| --- | --- |
| Spring Boot 3.x + Spring Framework 6 + Spring-WS 4.x | Use compatible Jakarta APIs and runtimes; Java 17 is a common baseline |
| Spring Boot/Spring Framework generation using `javax.*` | Keep aligned `javax` JAXB/SAAJ if there is no full upgrade plan yet |
| Newer Spring Boot release project | Verify BOM, Java baseline, Spring-WS, and Jakarta components supported by that Boot release |
| SOAP client calling legacy RPC/encoded services | Check client stack binding support; adding SAAJ/JAXB alone does not guarantee RPC/encoded compatibility |
| App only needs plain XML/XSD validation | JAXP alone may suffice; full Spring-WS/SAAJ may be unnecessary |

**Do not hardcode a set of "latest" version numbers in multiple places.** Pick the project-supported Spring Boot and Java platform versions, let BOM/dependency management coordinate most versions, and only add targeted overrides with documented justification and compatibility tests.

## 3. Starting from the Spring Boot Starter

For Spring Boot apps using Spring-WS, the typical starting point is:

```text
org.springframework.boot:spring-boot-starter-web-services
```

The starter gathers common dependencies for running a Spring-WS SOAP server/client. However, **do not assume every starter version includes every API, provider, JAXB generator, or WS-Security module**. Inspect the project's actual dependency graph and verify what lands on the **runtime classpath**.

### 3.1. Gradle (Groovy DSL)

The example below assumes the project **already applies the Spring Boot plugin and BOM/dependency management** for the chosen platform version:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web-services'

    // Needed when source code directly uses Jakarta JAXB APIs/annotations.
    implementation 'jakarta.xml.bind:jakarta.xml.bind-api'

    // Runtime provider for JAXB marshalling/unmarshalling.
    runtimeOnly 'org.glassfish.jaxb:jaxb-runtime'

    // Needed when directly using SAAJ APIs or when the starter omits them.
    implementation 'jakarta.xml.soap:jakarta.xml.soap-api'

    // Runtime provider for SOAP MessageFactory.
    runtimeOnly 'com.sun.xml.messaging.saaj:saaj-impl'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The extra lines beyond the starter are **illustrative to clarify roles**, and do not all need to be kept if identical compatible versions already arrive transitively. For example, `runtimeOnly` fits when application code never imports provider implementation classes directly; the implementation jar is needed only at runtime.

Versionless coordinates in this snippet work only when the **BOM manages their versions**. If the BOM does not manage an artifact, Gradle requires an explicit version via version catalog, constraints, or dependency declarations. Never pick an incompatible version merely to silence dependency resolution errors.

If you are only writing a SOAP client with `WebServiceTemplate`, the starter can still fit; there is no need to add a JAX-WS client stack by default.

### 3.2. Maven

Equivalent example for a project **using the Spring Boot parent or importing the Spring Boot BOM**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>

    <dependency>
        <groupId>jakarta.xml.bind</groupId>
        <artifactId>jakarta.xml.bind-api</artifactId>
    </dependency>
    <dependency>
        <groupId>org.glassfish.jaxb</groupId>
        <artifactId>jaxb-runtime</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>jakarta.xml.soap</groupId>
        <artifactId>jakarta.xml.soap-api</artifactId>
    </dependency>
    <dependency>
        <groupId>com.sun.xml.messaging.saaj</groupId>
        <artifactId>saaj-impl</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is a **dependencies snippet**, not a complete `pom.xml`: the project must declare its parent or BOM and configure Java/build plugins. If dependency management does not supply a version for an artifact, Maven will require an appropriate `version` in dependency management. Do not simultaneously manage everything via BOM while pinning arbitrary per-dependency versions on JAXB/SAAJ.

### 3.3. Dependency Scopes Affecting Runtime

| Maven | Typical Gradle Equivalent | When to Use |
| --- | --- | --- |
| `compile` (default) | `implementation` | APIs imported by application code, needed at compile and runtime |
| `runtime` | `runtimeOnly` | Provider implementations discovered dynamically at runtime |
| `test` | `testImplementation` / `testRuntimeOnly` | Mock servers, assertions, testing utilities |
| `provided` | `compileOnly` (depends on packaging) | Container-supplied libraries; verify runtime actually provides them |

Exercise special caution with `provided` or `compileOnly` for SAAJ/JAXB in JDK 17 applications: **the JDK does not supply legacy Java EE providers**. With the wrong scope, `compile` can PASS while SOAP calls or XML marshalling fail at runtime.

## 4. JAXB: API, Runtime, Annotations, and Code Generation Tools

### 4.1. What Does JAXB Do?

Given an XSD contract:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">
    <xs:element name="PingRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="value" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The matching Java class can be generated from the XSD using JAXB/XJC tools or written for illustration:

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(name = "PingRequest",
        namespace = "https://example.org/orders/v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"value"})
public class PingRequest {
    @XmlElement(name = "value",
            namespace = "https://example.org/orders/v1",
            required = true)
    private String value;

    public PingRequest() { }

    public PingRequest(String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }

    public void setValue(String value) {
        this.value = value;
    }
}
```

The example uses `@XmlRootElement`, `@XmlType`, and `@XmlElement` from **Jakarta JAXB** to produce the exact QName and field order. In contract-first projects, keep **XSD as the source of truth** and generate code to reduce drift between Java models and schemas. Actual class names, packages, and annotations depend on the chosen bindings/generator.

Testing JAXB at runtime:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;

import java.io.StringReader;
import java.io.StringWriter;

public class JaxbSmoke {
    public static void main(String[] args) throws Exception {
        JAXBContext context = JAXBContext.newInstance(PingRequest.class);

        Marshaller marshaller = context.createMarshaller();
        marshaller.setProperty(Marshaller.JAXB_FORMATTED_OUTPUT, true);

        StringWriter output = new StringWriter();
        marshaller.marshal(new PingRequest("ready"), output);
        String xml = output.toString();
        System.out.println(xml);

        Unmarshaller unmarshaller = context.createUnmarshaller();
        PingRequest result = (PingRequest) unmarshaller.unmarshal(
                new StringReader(xml));
        System.out.println(result.getValue());
    }
}
```

If the program compiles yet fails at `JAXBContext.newInstance(...)` reporting no JAXB implementation/provider found, inspect `jaxb-runtime` on the runtime classpath and Jakarta JAXB versions. An error caused by QNames/annotations may surface only during marshalling or unmarshalling rather than context creation.

### 4.2. JAXB Code Generation Is a Separate Component

**JAXB runtime** and **XJC code generator** play two distinct roles:

- `jaxb-runtime` is required while the application runs to convert objects/XML.
- XJC or a Maven/Gradle JAXB plugin generates Java source files from XSD **during the build**.

The generation plugin must match the application's namespace generation: JAXB 2.x-era XJC usually emits `javax.xml.bind.*` imports; a Jakarta-compatible generator must emit `jakarta.xml.bind.*`. Never drop a JAXB 2.x plugin into a Spring Boot 3 project and silently pair `javax.*` generated classes with a Jakarta JAXB runtime.

Typical contract-first workflow:

```mermaid
flowchart LR
    X["orders.xsd (source contract)"] --> G["XJC / JAXB build plugin"]
    G --> J["generated Java classes: jakarta.xml.bind"]
    J --> R["JAXB runtime + Spring OXM"]
    R --> W["Spring-WS endpoint / WebServiceTemplate"]
    X --> V["XSD validation"]
    V --> W
```

Configure generated sources inside the build and avoid hand-editing generated code; when schemas change, regenerate and verify request/response compatibility. Generator plugin, API, runtime, and Java baseline versions must be validated together as a group.

### 4.3. Spring OXM: `Jaxb2Marshaller`

Spring-WS typically integrates JAXB via `Jaxb2Marshaller` in Spring OXM. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(PingRequest.class);

        // Disallow DTDs/external entities when unmarshalling untrusted XML;
        // still verify actual parser configuration.
        marshaller.setSupportDtd(false);
        marshaller.setProcessExternalEntities(false);
        return marshaller;
    }

    @Bean
    public WebServiceTemplate webServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        return template;
    }
}
```

`setClassesToBeBound` is convenient for a handful of `@XmlRootElement` classes. For code generated from larger schemas, configure `setContextPath` pointing to the package containing JAXB model metadata (such as `ObjectFactory` or `jaxb.index`). Choose the option matching your class layout; never specify a nonexistent package and assume the provider is missing.

**JAXB mapping is not XSD validation.** Being able to marshal/unmarshal an XML document does not prove it satisfies `minOccurs`, `xs:choice`, `xs:sequence`, or XSD facets. Enable explicit validation at the SOAP boundary or on the marshaller/unmarshaller when the contract requires it.

## 5. SAAJ: API and Implementation for SOAP Envelopes

**SAAJ** (*SOAP with Attachments API for Java*) provides types such as `SOAPMessage`, `SOAPEnvelope`, `SOAPHeader`, `SOAPBody`, `SOAPPart`, and `AttachmentPart`. SAAJ differs from JAXB: JAXB maps application data to XML, whereas SAAJ manipulates complete SOAP messages with Headers and Bodies.

### 5.1. Verifying the Provider with a Smoke Test

```java
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.SOAPBody;
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPMessage;
import jakarta.xml.soap.SOAPPart;

public class SaajSmoke {
    public static void main(String[] args) throws Exception {
        MessageFactory factory = MessageFactory.newInstance();
        SOAPMessage message = factory.createMessage();

        SOAPPart part = message.getSOAPPart();
        SOAPEnvelope envelope = part.getEnvelope();
        SOAPBody body = envelope.getBody();
        body.addBodyElement(envelope.createName("ping", "p",
                "https://example.org/orders/v1"))
            .addTextNode("ready");

        message.saveChanges();
        message.writeTo(System.out);
    }
}
```

If the program fails **immediately at `MessageFactory.newInstance()`**, the usual cause is a missing SAAJ provider or a provider incompatible with the API in use. Check `jakarta.xml.soap-api` and `saaj-impl` at runtime, and confirm no `javax.xml.soap`-only implementation was pulled in accidentally.

For SOAP 1.2, request the matching protocol:

```java
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.SOAPConstants;

MessageFactory soap12Factory =
        MessageFactory.newInstance(SOAPConstants.SOAP_1_2_PROTOCOL);
```

This creates a SOAP 1.2 message factory only if the provider supports it. For client/server communication to succeed, **WSDL binding, SOAP Envelope namespace, HTTP Content-Type, and policy** must all match the SOAP version. Never swap the factory alone while leaving SOAP 1.1 messages unchanged.

### 5.2. SAAJ in Spring-WS

Spring-WS provides `SaajSoapMessageFactory` to use SAAJ as the `WebServiceMessageFactory`. If auto-configuration already creates an appropriate factory, there is no need to define a second bean. When explicit SOAP version control is required:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapMessageConfiguration {
    @Bean
    public SaajSoapMessageFactory soapMessageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

This example illustrates deliberate configuration for SOAP 1.1; which factory Spring-WS uses depends on the application and existing beans. When managed by Spring, the bean lifecycle invokes the factory's initialization steps per contract. Never configure a SOAP version different from the published WSDL.

### 5.3. Attachments, Activation, and Related Implementations

When sending attachments or binary payloads, SAAJ can rely on Jakarta Activation. A dependency may pull `jakarta.activation-api` and a matching implementation transitively. If attachment features require `DataHandler` or content providers, inspect the runtime classpath as well; depending on your framework, you may need to add a compatible Jakarta Activation runtime implementation explicitly.

SOAP attachments use MIME and related standards, which is distinct from embedding Base64 inside an XML element's text. Under WS-Security, signing/encrypting attachments is a separate concern; never assume signing the SOAP Body automatically protects every attachment.

## 6. Distinguishing SAAJ, JAXB, JAXP, and JAX-WS to Avoid Extra Dependencies

These names all mention "XML" or "SOAP", yet they serve different layers:

| Technology | What It Provides | Separately Needed in Spring-WS? |
| --- | --- | --- |
| **SAAJ** | Models and builds SOAP messages, headers/bodies, attachments | Needed when using SAAJ-based message factories; provider must be present |
| **JAXB/Jakarta XML Binding** | Marshals/unmarshals Java objects ↔ XML | Needed when choosing JAXB for payload mapping |
| **JAXP** | DOM/SAX parsers, Transformers, XSD validation | Many APIs are in Java SE; used for XML/schema processing |
| **JAX-WS/Jakarta XML Web Services** | Web service programming APIs like `@WebService` and proxies/stubs | **Not required** for Spring-WS `@Endpoint` or `WebServiceTemplate` |
| **WSS4J / Spring-WS security** | WS-Security headers, signatures, encryption, tokens | Add only when WS-Security is required by contract |

Spring-WS uses `@Endpoint` and routes typically via `@PayloadRoot`; it is not the same annotation model as JAX-WS `@WebService`. Do not add an entire JAX-WS runtime, SOAP client generator, and competing framework just to fix a JAXB provider error, as those libraries can introduce mismatched transitive dependency versions.

## 7. Initializing a Contract-First SOAP Service in a Consistent Flow

Suppose you need a `SubmitOrder` service based on XSD and document/literal WSDL. Your workflow can follow this order:

```mermaid
flowchart TD
    A["Choose JDK + Spring Boot/WS Jakarta"] --> B["Starter + BOM"]
    B --> C["Contract-first XSD/WSDL"]
    C --> D["XJC generates Jakarta JAXB classes"]
    D --> E["Jaxb2Marshaller + SaajSoapMessageFactory"]
    E --> F["Spring-WS @Endpoint / WebServiceTemplate"]
    F --> G["XSD validation + SOAP Fault"]
    G --> H["WS-Security/TLS if contract requires"]
    H --> I["Contract/integration tests"]
```

### 7.1. Execution Steps

1. **Choose framework and Java pair:** determine Spring Boot's Java baseline and supported Spring-WS version. With Boot 3/Spring-WS 4, choose Jakarta code and libraries.
2. **Enable centralized dependency management:** use the Spring Boot parent/BOM or a suitable version catalog; align compile, runtime, and codegen versions.
3. **Add the Web Services starter:** inspect `spring-ws-core` and JAXB/SAAJ API/providers in the runtime graph rather than duplicating declarations by guesswork.
4. **Store XSD/WSDL as contract sources:** define `targetNamespace`, request/response elements, document/literal binding, and appropriate endpoint address.
5. **Generate JAXB classes from XSD:** ensure the code generator emits `jakarta.xml.bind.*` for Jakarta stacks.
6. **Configure JAXB marshaller:** point to generated classes/packages, verify QNames, and set DTD/external entity policies.
7. **Configure SAAJ factory if needed:** match the WSDL's SOAP version; verify the runtime provider.
8. **Implement endpoint and client:** use `@Endpoint`, `@PayloadRoot`, and `WebServiceTemplate`; avoid building SOAP Envelopes manually when the framework manages them.
9. **Add XSD validation and Fault mapping:** handle contract-invalid payloads and business errors with deliberate SOAP Faults.
10. **Add appropriate security:** TLS/certificates for transport, WS-Security for message protection if required; test trust and signatures independently.

In contract-first work, getting the starter to boot is **not enough** to prove WSDL/XSD and JAXB match; verify payloads via round-trips, schema validation, and real client/server tests.

### 7.2. Minimal Spring-WS Endpoint

With `PingRequest` from section 4, an endpoint can accept requests by QName:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class PingEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "PingRequest")
    @ResponsePayload
    public PingResponse ping(@RequestPayload PingRequest request) {
        PingResponse response = new PingResponse();
        response.setResult("ACK:" + request.getValue());
        return response;
    }
}
```

This example **requires adding** a `PingResponse` element to the XSD and generating the corresponding `PingResponse` class to run; `Jaxb2Marshaller` in section 4 must also bind the response class. This illustrates endpoint routing, not a complete standalone service. Servlet mapping, WSDL exposure, schemas, and marshaller setup are still required.

### 7.3. When Do You Need a Separate WS-Security Dependency?

Spring-WS core does not handle all signature or encryption needs via SAAJ/JAXB alone. If the contract requires WS-Security, add the Spring-WS security module and compatible WSS4J libraries (along with keystore/truststore, key config, and policies), for example:

```groovy
dependencies {
    implementation 'org.springframework.ws:spring-ws-security'
}
```

This line also assumes dependency management or a version catalog supplies a compatible version. Adding the module satisfies only the library requirement; you must still configure interceptors, cryptographic providers, certificates, aliases, signing/encryption policies, and run real tests. TLS protects the transport channel, while WS-Security protects parts of the SOAP message at the message layer; the two layers have distinct scopes.

## 8. Diagnosing Dependency Errors at Runtime

Several errors frequently appear during initialization:

| Symptom / Sample Message | Possible Cause | Where to Check |
| --- | --- | --- |
| `ClassNotFoundException: jakarta.xml.bind.JAXBContext` | Jakarta JAXB API missing from appropriate classpath | Inspect API dependency and module/classpath configuration |
| `JAXBException: Implementation of Jakarta XML Binding-API has not been found` | API present but runtime provider missing or undiscoverable | Check `jaxb-runtime`, ServiceLoader, scope, and version |
| `ClassNotFoundException: javax.xml.bind.JAXBContext` | Library or generated code still uses legacy namespace | Align on Jakarta stack or keep legacy stack consistent |
| `SOAPException: Unable to create SAAJ meta-factory` | SAAJ API cannot find provider, wrong generation, or classloader issue | Verify `saaj-impl` at runtime and remove `javax/jakarta` conflicts |
| `NoClassDefFoundError: jakarta/activation/...` | Missing Activation API/provider required by dependencies/attachments | Check dependency tree and add compatible implementation |
| `NoSuchMethodError` / `LinkageError` in JAXB/SAAJ | Incompatible transitive library versions | Inspect resolved versions in Maven/Gradle; avoid arbitrary overrides |
| `IllegalAnnotationsException` or JAXB model errors | Classes/annotations incompatible with JAXB mapping | Inspect annotations, `@XmlRootElement`, default constructor, generated code |
| Unmarshal hits wrong QName or expects missing element | Namespace/XSD/WSDL or generated classes out of sync | Compare `targetNamespace`, `localPart`, `elementFormDefault`, schema |
| Endpoint receives SOAP yet skips payload validation | Validation disabled or pointed at wrong XSD | Check `PayloadValidatingInterceptor` and XSD resource |
| SOAP Fault when sending SOAP 1.2 to SOAP 1.1 endpoint | Mismatched SOAP version and binding | Inspect `MessageFactory`, WSDL, Envelope, and HTTP media type |

Exact error message wording varies with API/provider versions and failure stage. Start diagnosis from the **root cause exception** and the resolved dependency graph rather than stopping at top-level Spring exceptions.

### 8.1. Inspecting with Maven

```bash
mvn dependency:tree
```

Filter specific coordinates to inspect:

```bash
mvn dependency:tree -Dincludes=jakarta.xml.bind:jakarta.xml.bind-api
mvn dependency:tree -Dincludes=org.glassfish.jaxb:jaxb-runtime
mvn dependency:tree -Dincludes=com.sun.xml.messaging.saaj:saaj-impl
```

Across different Maven/dependency plugin versions, filter syntax or path output may differ; run full `mvn dependency:tree` if filtered output hides the relationship you need.

### 8.2. Inspecting with Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jaxb-runtime --configuration runtimeClasspath
./gradlew dependencyInsight --dependency saaj-impl --configuration runtimeClasspath
```

On Windows, replace `./gradlew` with `gradlew.bat` or `.\gradlew.bat` depending on your shell. Inspect **`runtimeClasspath`**, because a provider might exist on `compileClasspath`/`testRuntimeClasspath` yet be missing from the packaged application.

In the output, verify:

- Exactly **one compatible version** of each critical API/provider is selected, with no unexpected version bumps.
- No legacy `javax.xml.bind` or `javax.xml.soap` libraries enter the classpath alongside the Jakarta stack.
- Providers are actually packaged into the runnable JAR/container; `runtimeOnly` and `runtime` mean little if packaging strips them.
- Unnecessary dependencies (e.g., adding two SOAP stacks as a "workaround") are not pulling in conflicting libraries.

### 8.3. Run a Minimal Check Before Writing SOAP Endpoints

Keep three independent smoke tests:

1. **SAAJ smoke:** instantiate `MessageFactory` and `SOAPMessage`; if this fails, fix providers/runtime first.
2. **JAXB smoke:** instantiate `JAXBContext`, marshal/unmarshal an `@XmlRootElement` class; if this fails, fix JAXB API/provider/annotations.
3. **Spring-WS smoke:** boot the context and invoke the endpoint with a valid SOAP payload; if this fails, check beans, servlet mapping, QNames, and validation.

Separating these three steps quickly distinguishes **dependency errors**, **XML schema/binding errors**, and **application/endpoint errors**.

## 9. XML Safety and Compatibility Cannot Be Solved by Dependencies Alone

XML parsers can encounter DTDs, external entities, schema imports/includes, or untrusted payloads. **XXE** occurs when parser configuration resolves external resources unsafely. When processing XML sent by users or partners:

- Configure parsers/JAXB to disallow DTDs and external entities when unneeded; verify actual behavior of your parser provider.
- Enforce message size limits, element counts, XML depth, and environment resource caps; validation alone does not protect against all resource-exhaustion payloads.
- For XSD/WSDL importing external locations, strictly control schema sources and access permissions. Build-time schema loading differs from runtime untrusted payload handling.
- With WS-Security, verify signatures and signed target elements as configured to resist Body/Header wrapping attacks; adding the WSS4J dependency alone is not enough.
- With TLS and certificates, verify hostnames, chains/truststores, and certificate validity; never disable certificate checks just to make tests pass.

**A Java SE namespace does not mean a legacy API to delete.** `javax.xml.validation.SchemaFactory` is valid for XSD validation inside a Jakarta SOAP project; what matters is configuring secure processing features and trusted schema sources.

SOAP interoperability also depends on WSDL bindings (`document/literal`, `rpc/literal`), SOAP version, `SOAPAction`, QNames, element ordering, SOAP Faults, WS-Security policies, certificates, and client message encoding. No dependency combination guarantees compatibility if both parties do not honor the same wire contract.

## 10. Test Matrix for Dependency Configuration

| Test Case | Expected Result |
| --- | --- |
| Build with chosen Java baseline | Compiles cleanly with no unintended `javax`/`jakarta` import mix |
| Instantiate `jakarta.xml.soap.MessageFactory` | SAAJ provider found and creates `SOAPMessage` |
| Instantiate `jakarta.xml.bind.JAXBContext` | JAXB provider found |
| Marshal `PingRequest` | XML has correct QName namespace and element order |
| Unmarshal valid XML | Converts to object with complete values |
| Send XML violating `xs:sequence` | XSD validation rejects as configured |
| SOAP 1.1/1.2 per WSDL | Envelope and Content-Type match version |
| Build deployable JAR/container | Real runtime classpath contains JAXB/SAAJ providers |
| Build client from generated JAXB classes | No namespace or generational API errors |
| Client calls Spring-WS endpoint | Request and response conform to wire format |
| Endpoint receives wrong QName request | Mapping/validation reports appropriate error |
| SOAP Fault | Client receives Fault matching active SOAP version |
| WSDL/XSD version change | Regenerate JAXB and contract tests prove compatibility |
| SOAP attachments if used | MIME/Activation provider works without data corruption |
| WS-Security if used | Signing/verification, encryption/decryption, certificates, and trust succeed |
| Untrusted XML | External entities disallowed outside permitted policy |

With Spring-WS, use `MockWebServiceClient` for endpoints and `MockWebServiceServer` for `WebServiceTemplate`, combined with XSD validation and direct provider smoke tests. Mock-based unit tests **do not replace** real runtime testing inside the target image/container and live SOAP exchanges with partners.

## 11. Common Misconceptions

**"Having `jakarta.xml.bind-api` means JAXB works."** Not necessarily. The API does not contain the full implementation; a compatible runtime provider is required (either explicitly or supplied by the starter).

**"JDK 17 includes SAAJ and JAXB like Java 8 did."** No. Legacy Java EE modules were removed from the JDK in Java 11; dependencies must be explicitly managed.

**"Seeing `javax.xml.validation` means changing it to `jakarta.xml.validation`."** False. JAXP and XML validation belong to Java SE and continue using `javax.xml.*`.

**"Using both `javax` and `jakarta` JAXB in the same generated model adds flexibility."** It usually causes API/annotation incompatibilities. Align the framework, generator, and runtime.

**"If a project has SAAJ, it does not need JAXB."** SAAJ manages SOAP envelopes; JAXB maps payloads. You can handle XML with other APIs, yet SAAJ does not supply JAXB's Java object mapping.

**"Using Spring-WS requires adding a JAX-WS runtime."** No. Spring-WS has its own endpoint and client programming model.

**"Adding `spring-ws-security` turns security on."** Insufficient. You still need interceptors, policies, keys/certificates, and real signature/encryption tests.

**"The BOM always manages every added library."** Not guaranteed. Inspect resolved versions; if an artifact sits outside the BOM, declare a compatible version/constraint centrally.

## 12. Self-Check

**Q1.** A Spring Boot 3 app on Java 17 imports `jakarta.xml.bind.JAXBContext` and compiles cleanly, yet fails at runtime reporting no JAXB implementation found. What do you inspect first?

**Answer:** Check `jaxb-runtime` on the runtime classpath and API/provider versions, then verify JAR/container packaging and ServiceLoader/provider registration. Do not alter the XSD before resolving the provider error.

**Q2.** Why does `javax.xml.parsers.DocumentBuilderFactory` still appear in a Jakarta-based Spring-WS application?

**Answer:** Because JAXP parsers belong to Java SE and retain the `javax.xml.parsers` namespace. The Jakarta XML Binding/SOAP transition did not rename Java SE XML packages.

**Q3.** Generated JAXB classes import `javax.xml.bind.annotation.XmlType`, while the runtime only provides Jakarta JAXB 4. How do you fix this?

**Answer:** Select a compatible Jakarta JAXB codegen tool, regenerate classes from the XSD, and use Jakarta APIs/runtimes consistently. Do not hand-edit one import if generated code uses other legacy annotations and adapters.

**Q4.** A single project uses SAAJ to build Envelopes and JAXB to marshal Bodies. Must you add JAX-WS simply because both involve SOAP?

**Answer:** No. Spring-WS + SAAJ/JAXB suffice for the chosen endpoint and client model; JAX-WS is needed only if business requirements or tooling specifically require the JAX-WS model.

**Q5.** The app runs SOAP requests, yet sending a request with out-of-order elements raises no error. Is this definitely a missing JAXB provider?

**Answer:** No. If JAXB already marshals/unmarshals, you likely need to check **XSD validation** and the configured schema, as unmarshalling does not enforce every XSD constraint by default.

**Q6.** Does adding `spring-ws-security` alone guarantee messages are signed and certificates are verified?

**Answer:** No. You must configure interceptors, key/trust material, signing policies, target signed parts, and verification logic, then test invalid signature/certificate cases.

**Q7.** A SOAP client works in the IDE but throws `ClassNotFoundException` when running the packaged JAR. Where should you look?

**Answer:** Check runtime scopes, the dependency graph, and packaged artifact contents; the provider may exist only on the IDE or test classpath and be omitted during packaging.

## Key Takeaways

- **SAAJ, JAXB, JAXP, and Spring-WS have distinct responsibilities**: SOAP messages, XML/object mapping, XML parsing/validation, and endpoint/client orchestration.
- **APIs do not automatically include runtime providers.** Separately verify `jakarta.xml.soap-api` ↔ `saaj-impl` and `jakarta.xml.bind-api` ↔ `jaxb-runtime`.
- **Stick consistently to either `javax` or `jakarta` per framework version**; Java SE/JAXP packages such as `javax.xml.validation` remain unchanged.
- **The BOM coordinates versions**; inspect the dependency tree and `runtimeClasspath` rather than guessing starter transitive dependencies.
- **XJC code generation and JAXB runtime are two distinct phases.** Generated code, annotations, API, and runtime must share the same generation.
- **Run provider smoke tests first, then test SOAP/XSD/WS-Security** to separate dependency errors from contract and security bugs.

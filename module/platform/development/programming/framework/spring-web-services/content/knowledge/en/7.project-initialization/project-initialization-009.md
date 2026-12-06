# Verifying Startup and Performing a Minimal SOAP Exchange

> **Chapter:** Project Initialization  
> **Context:** Developing **contract-first** SOAP services with Spring Web Services (Spring-WS). This lesson walks from a minimal Spring Boot project, declaring an XSD, exposing a WSDL, and writing an endpoint, through running the application, sending a SOAP request, and inspecting the live response.

## 1. Objectives and Completion Criteria

Successfully starting a Spring Boot application is **not enough** to conclude the SOAP service works. For a trustworthy minimal exchange, you must prove the entire path from contract to network:

1. The Spring Boot application runs and `MessageDispatcherServlet` is bound to the expected path.
2. The XSD defines global elements for request/response; WSDL 1.1 is exposed over HTTP and references those elements.
3. The Spring-WS endpoint matches the **QName** of the first element inside the SOAP Body.
4. Sending a SOAP 1.1 request via HTTP POST returns a SOAP response with the exact expected payload.
5. A request with a wrong QName or invalid data is recognized as an error case rather than treated as a successful operation.
6. You have distinct diagnostic paths for build failures, port binding failures, WSDL load failures, unmapped endpoints, and XML/namespace errors.

The example uses a simulated **user greeting** operation:

- Request: `GetGreetingRequest` containing `name`.
- Response: `GetGreetingResponse` containing `message`.
- Namespace: `urn:example:greeting:v1`.
- SOAP servlet URL: `http://localhost:8080/ws`.
- WSDL URL: `http://localhost:8080/ws/greetings.wsdl`.

Expected successful exchange flow:

~~~mermaid
sequenceDiagram
    participant Caller as SOAP client
    participant Servlet as MessageDispatcherServlet
    participant Dispatch as MessageDispatcher
    participant Endpoint as GreetingEndpoint
    Caller->>Servlet: POST /ws - SOAP Envelope
    Servlet->>Dispatch: XML message
    Dispatch->>Endpoint: PayloadRoot GetGreetingRequest
    Endpoint-->>Dispatch: GetGreetingResponse
    Dispatch-->>Servlet: SOAP response
    Servlet-->>Caller: HTTP 200 + SOAP Envelope
~~~

This is an **initialization smoke test**, not a production system. Once this exchange works, a real project layers on JAXB/XJC, business services, structured SOAP Faults, interceptors, XML security, WS-Security, and certificates.

## 2. Choosing a Consistent Toolset

Examples use **Java 17+ and Spring Boot 3.x**, meaning the modern Spring ecosystem using Jakarta APIs. `Spring Web Services` handles SOAP endpoints; `Spring Boot` handles configuration and HTTP hosting. Use a Spring Boot version supported by your project and ensure dependencies are mutually compatible. The POM below illustrates with Spring Boot 3.5.0; this is a concrete reference point to understand the example, not a mandate to choose this exact release for every system.

Minimum prerequisites on the development machine:

- JDK 17+ installed with `JAVA_HOME` pointing to the right JDK.
- Maven or the project's Maven Wrapper `mvnw`.
- Port 8080 available; if you change the port, update addresses in test commands accordingly.
- An HTTP tool like `curl`; in Windows PowerShell, use `curl.exe` to avoid shell aliases.
- Ability to create and save the sample application source files.

Illustrative directory layout:

~~~text
soap-hello/
├── pom.xml
└── src/main/
    ├── java/com/example/soaphello/
    │   ├── SoapHelloApplication.java
    │   ├── config/WebServiceConfig.java
    │   └── endpoint/GreetingEndpoint.java
    └── resources/
        ├── application.properties
        └── greeting.xsd
~~~

Add `request.xml` in the project root when testing with `curl`. These paths belong to the **sample project**; reading this lesson does not automatically generate an app outside your workspace.

### 2.1. Maven Dependencies

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>soap-hello</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>
    <dependency>
      <groupId>wsdl4j</groupId>
      <artifactId>wsdl4j</artifactId>
      <version>1.6.3</version>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-test</artifactId>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
~~~

`spring-boot-starter-web-services` supplies the Spring-WS foundation over HTTP. `wsdl4j` supports publishing WSDL 1.1 via `DefaultWsdl11Definition` in this example. No JAX-WS runtime/CXF is needed solely for this Spring-WS endpoint. Later, when using JAXB-generated classes, configure a codegen plugin and JAXB runtime/API matching your Jakarta version.

### 2.2. Entry Point and Application Configuration

`src/main/java/com/example/soaphello/SoapHelloApplication.java`:

~~~java
package com.example.soaphello;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SoapHelloApplication {
    public static void main(String[] args) {
        SpringApplication.run(SoapHelloApplication.class, args);
    }
}
~~~

`src/main/resources/application.properties`:

~~~properties
server.port=8080
spring.application.name=soap-hello
~~~

You do not need to enable full SOAP Body logging merely to confirm startup; in real environments, messages may contain sensitive information. When diagnostics are needed, use selective logging and mask data before writing logs.

## 3. Starting with XSD: Defining the Data Contract

Create `src/main/resources/greeting.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:greeting:v1"
           targetNamespace="urn:example:greeting:v1"
           elementFormDefault="qualified">

  <xs:element name="GetGreetingRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="name" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetGreetingResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="message" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

This is minimal contract-first: define the **request/response structure first**, then write the Java endpoint. The XSD currently describes `name` as an XML string without forbidding empty values or defining business error codes. Stricter constraints can be layered on cleanly once the minimal flow runs.

Distinguish clearly:

- `GetGreetingRequest` and `GetGreetingResponse` are **global elements** used as payload roots.
- `name` and `message` are **child elements** belonging to the same namespace because `elementFormDefault="qualified"`.
- XML prefixes like `g` are shorthands; the namespace URI `urn:example:greeting:v1` is what establishes identity.
- XSD contains no HTTP addresses, Java class names, or certificate data.

### Why Use Request/Response Suffixes?

`DefaultWsdl11Definition` can derive operations in WSDL 1.1 from global elements following request/response suffix conventions. With `GetGreetingRequest` and `GetGreetingResponse`, the derived operation is typically `GetGreeting`. This naming keeps the example concise, yet **never replaces inspecting the exposed WSDL**.

## 4. Registering MessageDispatcherServlet and Exposing the WSDL

Create `src/main/java/com/example/soaphello/config/WebServiceConfig.java`:

~~~java
package com.example.soaphello.config;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class WebServiceConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema greetingSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("greeting.xsd"));
    }

    @Bean(name = "greetings")
    public DefaultWsdl11Definition greetingWsdl(XsdSchema greetingSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("GreetingPort");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:greeting:v1");
        definition.setSchema(greetingSchema);
        return definition;
    }
}
~~~

Role of each component:

| Component | Responsibility | How to Verify |
|---|---|---|
| `@EnableWs` | Enables Spring-WS endpoint/message adapter config | Spring context starts with no configuration errors |
| `MessageDispatcherServlet` | Receives HTTP SOAP requests at `/ws/*` | HTTP POST `/ws` is handled by the SOAP stack |
| `greetingSchema` | Loads `greeting.xsd` from classpath | No missing-schema errors on startup |
| `@Bean(name="greetings")` | Exposes WSDL named `greetings` | GET `/ws/greetings.wsdl` returns WSDL XML |
| `setLocationUri("/ws")` | Specifies the SOAP endpoint described in the WSDL | `soap:address` holds the expected address |
| `setTransformWsdlLocations(true)` | Can update exposed address from request URL | Verify actual paths through proxy/TLS |

**Note:** `setTransformWsdlLocations(true)` does not replace reliable reverse proxy configuration. When behind a gateway or HTTPS termination, confirm the exposed WSDL actually advertises a host, scheme, and path reachable by external clients. Never blindly trust forwarding headers from uncontrolled sources.

When Spring Boot starts, the servlet and WSDL definition bean are managed by Spring. The URL `/ws/greetings.wsdl` derives from the servlet mapping and bean name `greetings`; this is a GET endpoint distinct from the SOAP POST endpoint `/ws`.

## 5. Minimal Endpoint: Receiving and Returning XML Payloads

To test the SOAP flow before adding build-time JAXB generation, this first example uses DOM `Element` for requests and JAXP `DOMSource` for responses. This keeps focus on the **XML contract** without depending on XSD-generated DTOs yet; when building real business features, switch to a JAXB model.

Create `src/main/java/com/example/soaphello/endpoint/GreetingEndpoint.java`:

~~~java
package com.example.soaphello.endpoint;

import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

@Endpoint
public class GreetingEndpoint {
    private static final String NS = "urn:example:greeting:v1";

    @PayloadRoot(namespace = NS, localPart = "GetGreetingRequest")
    @ResponsePayload
    public Source greet(@RequestPayload Element request)
            throws ParserConfigurationException {

        NodeList names = request.getElementsByTagNameNS(NS, "name");
        if (names.getLength() != 1) {
            throw new IllegalArgumentException(
                    "GetGreetingRequest must contain exactly one name");
        }

        String name = names.item(0).getTextContent().trim();
        if (name.isEmpty()) {
            throw new IllegalArgumentException("name cannot be blank");
        }

        // Only construct a new DOM response; do not parse untrusted XML here.
        Document doc = DocumentBuilderFactory.newInstance()
                .newDocumentBuilder().newDocument();

        Element root = doc.createElementNS(NS, "g:GetGreetingResponse");
        doc.appendChild(root);

        Element message = doc.createElementNS(NS, "g:message");
        message.setTextContent("Hello, " + name + "!");
        root.appendChild(message);

        return new DOMSource(root);
    }
}
~~~

`@PayloadRoot` routes by the **QName** of the root element in the SOAP Body; the Java method name `greet` is not the SOAP operation dispatch key. `@RequestPayload Element` supplies the DOM payload; `@ResponsePayload Source` returns the XML payload for Spring-WS to wrap inside a SOAP response.

Calling `setTextContent` is safer than manual XML string concatenation: values in `name` containing `&` or `<` are escaped properly by the serializer when writing XML. The `name` checks here prevent meaningless responses; real services need schema validation and contract-defined SOAP Faults rather than relying on default exceptions.

**Do not confuse two import groups:** `javax.xml.parsers.*` and `javax.xml.transform.*` are standard JDK JAXP APIs; they keep the `javax` prefix in Java 17. They differ from legacy JAXB/JAX-WS APIs `javax.xml.bind.*` or `javax.xml.ws.*`, which modern Jakarta replaced with `jakarta.xml.bind.*` and `jakarta.xml.ws.*`.

### Minimal Requirements of the Example

- A Spring-WS endpoint adapter supporting DOM input and `Source` output (per the active Spring-WS stack).
- Servlet mapping `/ws/*` matching `/ws` requests.
- Request namespace and local name matching `@PayloadRoot`.
- Response DOM conforming to `GetGreetingResponse` XSD.
- Business data here is simulated, with no underlying repository or service.

## 6. Starting the Project and Verifying Layers in Order

Run from the `soap-hello` directory (where `pom.xml` lives):

~~~bash
java -version
mvn -version
mvn -q -DskipTests package
mvn spring-boot:run
~~~

The last command keeps the server process running. Open a second terminal to send HTTP requests. If using Maven Wrapper, replace `mvn` with `./mvnw` (Unix) or `mvnw.cmd` (Windows).

### 6.1. What Counts as "Started Successfully"?

Once the Spring context initializes and the web server binds the expected port, logs typically show Tomcat started on port 8080 and Started SoapHelloApplication. That proves **application startup**, not that endpoints accept the right SOAP Body. An app can start yet:

- Fail to expose WSDL due to missing schema or WSDL bean.
- Expose WSDL at an unexpected URL due to a different servlet mapping.
- Expose WSDL while lacking a matching `@PayloadRoot` method.
- Accept requests at the endpoint yet emit XML violating the schema.
- Work on localhost while publishing an internal WSDL address unusable through a gateway.

Therefore verify across three layers:

| Layer | Check | What It Proves |
|---|---|---|
| **Process/startup** | Build and startup logs | Spring context and embedded web server are running |
| **Contract publication** | GET `/ws/greetings.wsdl` | Servlet exposes WSDL with matching contract and endpoint |
| **SOAP exchange** | POST `/ws` with SOAP request | Request reaches endpoint and response XML returns |

HTTP GET to the WSDL URL and HTTP POST to the SOAP URL are **two distinct operations**; never POST requests to `/ws/greetings.wsdl` just because you downloaded the WSDL there.

### 6.2. Inspecting the WSDL via HTTP GET

In the second terminal:

~~~bash
curl -i http://localhost:8080/ws/greetings.wsdl
~~~

In Windows PowerShell:

~~~powershell
curl.exe -i "http://localhost:8080/ws/greetings.wsdl"
~~~

Expected output includes HTTP `200 OK`, XML containing `wsdl:definitions`, and these elements:

- `portType` containing operation `GetGreeting`.
- Input referencing global element `GetGreetingRequest`.
- Output referencing global element `GetGreetingResponse`.
- Document/literal SOAP binding.
- `soap:address location` pointing to the matching `/ws` SOAP URL.

XML prefix names may differ from `wsdl`/`soap`; compare **namespace URIs**, QNames, and operation/element names. On HTTP 404, do not jump to blaming the Java endpoint: first check servlet mapping, bean name `greetings`, and request path.

## 7. Executing a Minimal SOAP 1.1 Exchange

### 7.1. Creating `request.xml`

In the sample project root, create `request.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:g="urn:example:greeting:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <g:GetGreetingRequest>
      <g:name>Lan</g:name>
    </g:GetGreetingRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Structure breakdown:

1. **SOAP 1.1** `Envelope`, identified by namespace `http://schemas.xmlsoap.org/soap/envelope/`.
2. `Header` can be empty; in real SOAP traffic it may hold WS-Security or other metadata.
3. `Body` holds **one** global payload element `GetGreetingRequest` in the contract namespace.
4. `name` also belongs to `urn:example:greeting:v1` because the XSD sets `elementFormDefault="qualified"`.

Changing prefix `g` to `x` while keeping the namespace URI leaves the contract unchanged. Changing the URI to `urn:example:greeting:v2` or local name to `getGreetingRequest` changes the QName so the endpoint will not match.

### 7.2. Sending the Request with `curl`

Use real `curl` to send the body from file (in PowerShell use `curl.exe`):

~~~bash
curl -i -sS \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @request.xml \
  http://localhost:8080/ws
~~~

One-line version for Windows PowerShell:

~~~powershell
curl.exe -i -sS -H "Content-Type: text/xml; charset=utf-8" -H 'SOAPAction: ""' --data-binary "@request.xml" "http://localhost:8080/ws"
~~~

**Why these options?**

- `-i` prints HTTP response headers to distinguish HTTP 200, 404, 415, and 500.
- `Content-Type: text/xml` is the standard media type for SOAP **1.1** over HTTP.
- `SOAPAction: ""` sends an empty SOAPAction for the smoke test; for contracts defining a specific action, send the value required by WSDL.
- `--data-binary @request.xml` sends exact file bytes without shell interpolation or XML mangling.
- The URL is the POST endpoint `/ws`, not the WSDL URL.

With SOAP 1.2, envelope namespace and Content-Type differ (`application/soap+xml`); never mix SOAP 1.2 HTTP headers with a SOAP 1.1 envelope and blame the endpoint.

### 7.3. Expected Response

A successful response returns HTTP status `200 OK` and a SOAP Envelope equivalent to:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <g:GetGreetingResponse xmlns:g="urn:example:greeting:v1">
      <g:message>Hello, Lan!</g:message>
    </g:GetGreetingResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Namespace declaration order, prefixes, and whitespace may vary by serializer. Verify these essentials:

- SOAP version/namespace on `Envelope`.
- QName `{urn:example:greeting:v1}GetGreetingResponse`.
- Child element `{urn:example:greeting:v1}message`.
- Text content `Hello, Lan!`, properly escaped if needed.

**Never assert responses by demanding byte-for-byte identical XML strings.** Namespace- and structure-equivalent XML can use different prefixes, `xmlns` placements, or formatting. In automated tests, compare XML via namespace-aware XPath/XSD or XML-aware matchers.

### 7.4. Recording Smoke Test Results

A concise test log can record:

| Check | Required Evidence |
|---|---|
| Build | Exit code 0, JAR produced |
| Startup | App listening on port 8080, zero exceptions creating context |
| WSDL | GET `/ws/greetings.wsdl` returns HTTP 200 with expected operations/`soap:address` |
| SOAP POST | HTTP 200 with SOAP 1.1 response |
| Payload | `GetGreetingResponse/message = "Hello, Lan!"` |
| Fault path | Tested wrong QName or invalid data and observed a diagnosable error response |

Mark this table PASS only after **actually running** against the sample project; examples in documentation do not prove your deployed app is working.

## 8. Testing Errors to Verify Service Boundaries

One happy-path request is not enough to validate a SOAP pipeline. Test intentional error cases.

### 8.1. Wrong Namespace or Local Name

Change the SOAP Body from:

~~~xml
<g:GetGreetingRequest>
  <g:name>Lan</g:name>
</g:GetGreetingRequest>
~~~

to:

~~~xml
<g:GetGreetingRequest xmlns:g="urn:example:greeting:v2">
  <g:name>Lan</g:name>
</g:GetGreetingRequest>
~~~

The server maps `{urn:example:greeting:v1}GetGreetingRequest`; a `v2` request matches no method. Spring-WS may return a "no endpoint found" SOAP Fault with an error HTTP status. Exact fault text depends on version and exception resolver setup; **never rely on a hardcoded error string** without a fault contract.

### 8.2. Missing or Blank `name`

The sample XSD allows `name` as a string yet **does not allow omitting the element**. The endpoint also explicitly rejects blank text. Two distinct validation layers apply:

- **Schema validation**, if enabled, catches missing `name` per XSD.
- **Endpoint logic**, such as `name.isEmpty()`, rejects blank text after reading XML.

In the current sample project, **the XSD validation interceptor is not enabled automatically**. Never claim the app blocks all schema-invalid requests simply because `greeting.xsd` exists. JAXB also does not enforce all XSD facets automatically during unmarshalling.

### 8.3. Mismatched SOAP Envelope or HTTP Content-Type

Try sending a SOAP 1.2 namespace in the body while keeping SOAP 1.1's `Content-Type: text/xml`. Depending on message factory and policy, the stack may reject the request before reaching the endpoint. That failure occurs in the **SOAP protocol/message factory** layer, distinct from `@PayloadRoot` mapping failures.

### 8.4. Observing Faults Without Leaking Information

In real integrations, translate validation and business exceptions into SOAP Faults with intentional fault codes, reasons, and details, avoiding Java stack traces or internal metadata. For request checks in this sample, the default exception merely illustrates a minimal error path, not a finished SOAP Fault design.

## 9. Diagnosing Common Initialization Errors

| Symptom | Common Cause | First Thing to Check |
|---|---|---|
| Maven build fails | Mismatched JDK/Maven, unresolved dependencies, wrong imports | `java -version`, `mvn -version`, compiler error messages |
| App fails to start | Port 8080 in use, broken bean, missing XSD | First stack trace cause, `server.port`, `resources/greeting.xsd` location |
| WSDL GET returns 404 | Wrong URL, missing WSDL bean or servlet mapping | `@Bean(name="greetings")`, `/ws/*`, `/ws/greetings.wsdl` |
| WSDL loads yet `soap:address` is wrong | Reverse proxy/forwarded headers or `locationUri` misconfigured | WSDL URL seen from client, actual scheme/host/path |
| SOAP POST returns 404 | Wrong POST URL, servlet not mapped at `/ws` | Request URL, context path, servlet mapping |
| SOAP Fault "no endpoint" | Wrong Body request QName or missing `@Endpoint` | Namespace `urn:example:greeting:v1`, `GetGreetingRequest`, component scan |
| SOAP Fault "failed to invoke" | Method threw exception, missing field, wrong adapter/binding | Server stack trace, `@RequestPayload`/`@ResponsePayload` signatures |
| SOAP version mismatch | Wrong SOAP 1.1/1.2 namespace or Content-Type | Envelope namespace and request headers |
| Invalid XML | Missing closing tag, unescaped chars, wrong namespace, wrong order | Inspect raw sent XML verbatim; compare against XSD |
| WSDL fine yet JAXB client fails | Generated code out of sync with schema, wrong namespace/JAXB version | Generated classes, `javax.*` vs `jakarta.*` packages, actual XML |
| HTTP 200 yet wrong response | Endpoint returned wrong payload or test checked only status | Inspect QName, child elements, and text inside SOAP Body |

**Separate three verification milestones:** server *started*, WSDL *published*, and SOAP request *processed*. Diagnosing in that order isolates bugs far faster than tweaking multiple settings at once.

## 10. Sending SOAP from Java with `WebServiceTemplate`

`curl` tests independently of client code. To verify the consuming Spring-WS stack itself, write a minimal Java client using `WebServiceTemplate`. Unlike `curl`, the client passes the **XML payload** to the template, which wraps it in a SOAP Envelope and dispatches it over transport.

Illustrative snippet running while the server is up at `http://localhost:8080/ws`:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.xml.transform.StringResult;
import org.springframework.xml.transform.StringSource;

public class MinimalSoapClient {
    public static void main(String[] args) {
        String payload = """
                <g:GetGreetingRequest
                    xmlns:g="urn:example:greeting:v1">
                  <g:name>Lan</g:name>
                </g:GetGreetingRequest>
                """;

        WebServiceTemplate template = new WebServiceTemplate();
        StringResult result = new StringResult();

        boolean received = template.sendSourceAndReceiveToResult(
                "http://localhost:8080/ws",
                new StringSource(payload),
                result);

        if (!received) {
            throw new IllegalStateException("SOAP response has no payload");
        }

        System.out.println(result);
    }
}
~~~

This snippet requires Spring-WS client dependencies and a working SOAP message factory/transport at runtime; a project using the Spring-WS starter normally supplies them. It illustrates a **payload-based client** only, not production code with timeouts, certificates, fault handling, and logging. Java text blocks require a supporting Java version (Java 17 qualifies).

In larger contract-first services, clients use a **JAXB marshaller/unmarshaller**:

~~~java
// Concept once JAXB models matching XSD are generated and configured:
GetGreetingRequest request = new GetGreetingRequest();
request.setName("Lan");

GetGreetingResponse response = (GetGreetingResponse)
        webServiceTemplate.marshalSendAndReceive(
                "http://localhost:8080/ws", request);
~~~

This is an **illustrative snippet** that cannot run verbatim yet because the initial smoke test uses DOM without JAXB-generated classes. With XJC, some schemas generate `JAXBElement` via `ObjectFactory`; in that case pass the appropriate JAXB root object and configure `Jaxb2Marshaller` with the right packages/classes. Always inspect actual outbound XML rather than relying solely on Java signatures.

### When to Use `curl` vs. a SOAP Client?

| Tool | Purpose |
|---|---|
| `curl` or SOAP testing client | Test HTTP, Envelopes, namespaces, SOAPAction, WSDL, and payloads independently of Java code |
| `WebServiceTemplate` | Test the Spring-WS client side, transport, marshalling, and response/Fault handling |
| WSDL-generated JAX-WS/CXF proxy | Test compatibility with contract-driven clients like a partner integration team |
| Partner tooling (.NET, ESB, etc.) | Stronger proof of true cross-system interoperability |

## 11. Adding Validation and Automated Tests After the Smoke Test

### 11.1. Adding Schema Validation Deliberately

In the minimal setup, having an XSD and WSDL **does not automatically mean** incoming XML payloads are XSD-validated before entering endpoint methods. When the app must reject schema-invalid requests, configure `PayloadValidatingInterceptor` with the schema and register it in Spring-WS configuration, as shown in this core setup snippet:

~~~java
PayloadValidatingInterceptor validator =
        new PayloadValidatingInterceptor();
validator.setXsdSchema(greetingSchema);
validator.setValidateRequest(true);
validator.setValidateResponse(true);

// Register validator in the EndpointInterceptor list
// via the application's WsConfigurer#addInterceptors(...) config.
~~~

This is an illustrative config fragment requiring imports and registration compatible with your Spring-WS version. Enabling response validation catches server bugs emitting schema-invalid XML, though it can also surface existing contract bugs. Before enabling in production, agree on mapping validation failures to SOAP Faults and safe data logging.

For `name`, if the schema must also forbid empty strings, replace `type="xs:string"` with a **simple type restriction** setting `minLength`. Note that `minLength="1"` alone does not forbid whitespace-only strings; add an appropriate pattern constraint or business check. Also assess backward compatibility with existing clients before changing published XSDs.

### 11.2. Testing Endpoints with Spring-WS Test Support

Once live `curl` calls succeed, `MockWebServiceClient` tests endpoint dispatch and response payloads at the application layer without opening an HTTP port on every run. Add `spring-ws-test` in `test` scope aligned with your BOM:

~~~xml
<dependency>
  <groupId>org.springframework.ws</groupId>
  <artifactId>spring-ws-test</artifactId>
  <scope>test</scope>
</dependency>
~~~

Conceptual test example (imports omitted):

~~~java
@SpringBootTest
class GreetingEndpointTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void returnsGreetingPayload() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);

        Source request = new StringSource("""
                <g:GetGreetingRequest xmlns:g="urn:example:greeting:v1">
                  <g:name>Lan</g:name>
                </g:GetGreetingRequest>
                """);

        Source expected = new StringSource("""
                <g:GetGreetingResponse xmlns:g="urn:example:greeting:v1">
                  <g:message>Hello, Lan!</g:message>
                </g:GetGreetingResponse>
                """);

        client.sendRequest(withPayload(request))
                .andExpect(payload(expected));
    }
}
~~~

`withPayload` is a request creator from `org.springframework.ws.test.server.RequestCreators`, and `payload` is a response matcher from `org.springframework.ws.test.server.ResponseMatchers`; real test files require static imports for both plus JUnit/Spring XML/Spring Test imports. This snippet demonstrates testing **one request and one response payload**, not network connections or certificates.

A balanced testing strategy has three layers:

- **Unit/endpoint tests:** verify request handling and expected response structure.
- **Integration tests over real HTTP:** actually POST SOAP to `/ws`, testing servlet mappings, Content-Type, and SOAP faults.
- **Compatibility tests with independent clients:** generate/run clients from the published WSDL to test business rules, schemas, and security policies.

The second and third layers matter because a passing `MockWebServiceClient` test **does not prove** HTTP details, proxies, TLS, or WS-Security work.

## 12. What Is Not Yet Part of a "Minimal SOAP Exchange"

Do not turn the initial smoke test into a full enterprise project on day one, yet know which items must follow:

| Topic | Current Minimal Level | Moving to Enterprise Integration |
|---|---|---|
| **XSD/WSDL** | One small schema and XSD-derived WSDL | Explicit contract versions, managed imports/includes, approved static WSDL |
| **JAXB** | DOM `Element` + `DOMSource` to check wire format | Generated XSD models, `Jaxb2Marshaller`, testing namespaces and nil/optional |
| **Endpoint** | One `@PayloadRoot` method returning a greeting string | Separate business services, validation, authorization, transactions |
| **SOAP client** | `curl` and simple `WebServiceTemplate` client | Timeouts, retries/idempotency, Fault handling, certificate trust |
| **SOAP Fault** | Minimal exception potentially yielding a Fault | Structured fault code/reason/detail stabilized per WSDL |
| **Interceptors** | None required yet | `EndpointInterceptor`, `PayloadValidatingInterceptor`, safe logging |
| **XML security** | No untrusted XML string parsing inside endpoint | Block XXE/external entities; enforce size/depth/resource limits |
| **WS-Security** | Empty SOAP Header | UsernameToken, Timestamp, SOAP signing/encryption when partners require |
| **Certificates/TLS** | Localhost HTTP calls for development | HTTPS, truststores/keystores, certificate chain verification, rotation |
| **Compatibility** | One successful SOAP request/response | XSD validation, polyglot clients, error paths, contract regression |

**TLS and WS-Security do not replace each other.** TLS secures the transport channel; WS-Security protects parts of the SOAP message per policy. A passing localhost HTTP call does not prove partner security requirements are met.

A production SOAP system with an official WSDL/XSD may expose a **static WSDL** instead of dynamically generating one from XSD, guaranteeing service/binding/operation/address match the signed contract. With `DefaultWsdl11Definition`, re-inspect the exposed WSDL and generated client code whenever the XSD changes.

## 13. Iterative Workflow When Integrating a Real Service

After this simple greeting example, replace it with an order workflow in sequence:

1. Lock global elements `GetOrderRequest` and `GetOrderResponse`, namespaces, and data types in XSD.
2. Specify WSDL operations/bindings/ports, addresses, and SOAP version.
3. Generate JAXB models or configure XML mapping ensuring strict schema conformance.
4. Register endpoints by root payload QName and delegate to business layers.
5. Enable schema validation and structured SOAP Fault handling.
6. Build test clients via `WebServiceTemplate` and an independent WSDL-driven client.
7. Add WS-SecurityPolicy, certificates, timeouts, correlation IDs, and retries/idempotency as required.
8. Archive sample requests/responses/faults and run regression checks on every XSD/WSDL edit.

When failures occur, walk back through the layers: **build → startup → WSDL publication → SOAP dispatch → payload validation → business response → security/policy**. This workflow pinpoints the responsible layer instead of randomly editing the application.

## 14. Exercises and Completion Checklist

### Exercise A — Identifying a Namespace Error

You send:

~~~xml
<g:GetGreetingRequest xmlns:g="urn:example:greeting:v2">
  <g:name>Lan</g:name>
</g:GetGreetingRequest>
~~~

while the endpoint uses `@PayloadRoot(namespace="urn:example:greeting:v1", localPart="GetGreetingRequest")`. **Why can the WSDL load fine while the request still fails?**

*Hint:* WSDL is served via GET independently of SOAP POST routing. The body QName uses `v2`, which does not match the `v1` expected by the endpoint.

### Exercise B — Distinguishing Schema Errors from Business Errors

A client sends `<g:GetGreetingRequest/>`. Without `PayloadValidatingInterceptor` enabled, is the SOAP stack guaranteed to reject it for missing `name` per XSD?

*Answer:* Not guaranteed. The XSD is merely exposed, whereas validation must be explicitly configured. In the sample code, the method performs its own check and throws an exception when `name` is missing—a different behavior from deliberately enabled XSD validation.

### Exercise C — Diagnosing HTTP 404

Server logs show port 8080 is listening. GET `/ws/greetings.wsdl` returns 404. What are the first three things to check?

*Answer:* Servlet mapping `/ws/*`, bean name `@Bean(name="greetings")`, and `greeting.xsd` path/`DefaultWsdl11Definition` configuration. If using a context path, include that prefix in the URL.

### Exercise D — Adding a JAXB Client

You want to replace the DOM endpoint with JAXB-generated DTOs and use `marshalSendAndReceive`. What must remain unchanged?

*Answer:* Global element QNames, request/response XSD structure, WSDL, SOAP version, and fault/security contracts. Java mapping is an implementation detail; verify the actual generated XML payload after switching.

### Practice Checklist

- [ ] JDK and Maven match versions; build succeeds.
- [ ] Spring Boot starts cleanly; port 8080 is listening.
- [ ] `greeting.xsd` resides on classpath and exposes the WSDL.
- [ ] GET `/ws/greetings.wsdl` returns HTTP 200 with accurate contract.
- [ ] POST `/ws` sends a SOAP 1.1 Envelope with namespace `urn:example:greeting:v1`.
- [ ] Response contains `GetGreetingResponse/message` with value `Hello, Lan!`.
- [ ] Tested wrong-QName request and confirmed it is not processed as valid.
- [ ] Distinguished XSD validation from business checks and response marshalling.
- [ ] Clear inventory of remaining production items: SOAP Faults, interceptors, XML security, WS-Security, certificates, timeouts, and compatibility tests.

**Key Takeaway:** A Spring Web Services project has completed its **minimal SOAP smoke test** only when you observe a **real HTTP POST carrying a SOAP Envelope**, routed by **payload QName**, returning an XSD/WSDL-compliant XML response. Startup logs and WSDL GET are necessary checks, yet represent only the first two steps in this chain.
